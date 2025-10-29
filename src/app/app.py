import logging
import os
from pathlib import Path
from typing import Optional

import aiohttp
from aiohttp import web
from azure.core.credentials import AzureKeyCredential
from azure.eventgrid import EventGridEvent, SystemEventNames
from azure.core.messaging import CloudEvent
from dotenv import load_dotenv

from backend.helpers import (
    load_openai_config,
    load_acs_config,
    load_azure_search_config,
    load_system_prompts,
    get_system_message,
    get_customer_profile,
    register_tools,
    print_configuration_summary
)
from backend.rtmt import RTMiddleTier
from backend.azure import get_azure_credentials
from backend.acs import AcsCaller


logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("voicerag")


# =====================================================================
#  A P P  F A C T O R Y
# =====================================================================
async def create_app():
    load_dotenv()
    BASE_DIR = Path(__file__).parent

    # -------------  Load Configuration  ----------------------------------
    # Load all configuration from helpers module
    openai_config = load_openai_config()
    acs_config = load_acs_config()
    search_config = await load_azure_search_config()
    prompts = await load_system_prompts(BASE_DIR)

    # -------------  OpenAI / LLM  ------------------------------------
    cred = get_azure_credentials(openai_config["tenant_id"])
    llm_credential = cred if not openai_config["key"] else AzureKeyCredential(
        openai_config["key"])

    # -------------  ACS / PSTN  --------------------------------------
    acs_caller: Optional[AcsCaller] = None
    if acs_config:
        acs_caller = AcsCaller(
            acs_config["source_number"],
            acs_config["connection_string"],
            acs_config["callback_url"],
            acs_config["media_ws"]
        )
    else:
        logger.warning("Azure Communication Services is not fully configured")

    # -------------  System Message Configuration  --------------------
    system_message = get_system_message(search_config, prompts["inbound"])

    # -------------  RTMiddleTier  ------------------------------------
    rtmt = RTMiddleTier(
        openai_config["endpoint"], openai_config["deployment"], llm_credential)
    rtmt.system_message = system_message

    # Store caller instance in rtmt for tools to access
    rtmt.acs_caller = acs_caller

    # Store rtmt reference in caller for reverse access
    if acs_caller:
        acs_caller._rtmt_instance = rtmt

    # -------------  Tool Registration  -------------------------------
    print("HANDOVER: Starting human handover tool configuration")
    logger.info("HANDOVER: Starting human handover tool configuration")

    register_tools(rtmt, search_config, acs_caller)

    # -------------  Configuration Summary  ---------------------------
    print_configuration_summary(rtmt, search_config)

    # =================================================================
    #  H A N D L E R S
    # =================================================================

    async def index(request):
        return web.FileResponse(BASE_DIR / "static" / "index.html")

    # ----------  OUTBOUND CALL ( /call )  ----------------------------
    async def call(request: web.Request):
        body = await request.json()
        target = body.get("number")
        if not (acs_caller and target and acs_config):
            return web.Response(text="Outbound calling is not configured", status=400)

        # Build outbound prompt with customer profile
        profile = get_customer_profile(target)
        rtmt.system_message = profile + "\n" + prompts["outbound"]
        logger.warning(f"[CALL] from={acs_caller.source_number} to={target}")

        # Initiate outbound call
        try:
            await acs_caller.initiate_call(target)
        except Exception as exc:
            logger.error(f"CreateCallFailed: {exc}")
            return web.Response(text="Call failed – see logs", status=500)

        return web.Response(text="Created outbound call")

    # ----------  WEBSOCKET (Monitor) - Phone Call Transcripts Only  --
    async def monitor_websocket_handler(request):
        """
        Handle WebSocket connection for monitoring phone call transcripts only.
        This endpoint ONLY receives transcript broadcasts, doesn't communicate with OpenAI.
        """
        print(f"📡 Monitor WebSocket connection attempt from {request.remote}")
        logger.info(
            f"Monitor WebSocket connection attempt from {request.remote}")

        ws = web.WebSocketResponse()
        await ws.prepare(request)

        print(f"✅ Monitor WebSocket prepared and ready")

        # Register this connection for transcript broadcasting
        rtmt.register_ui_connection(ws)
        active_count = rtmt.transcript_manager.get_active_connection_count(
        ) if rtmt.transcript_manager else 0
        print(
            f"📝 Monitor connection registered - total active: {active_count}")
        logger.info("Monitor connection registered for transcript broadcasting")

        try:
            # Keep connection alive and listen for close
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.CLOSE:
                    break
                # Ignore any messages from client - this is monitor only
        except Exception as e:
            logger.error(f"Monitor WebSocket error: {e}")
        finally:
            # Unregister when connection closes
            rtmt.unregister_ui_connection(ws)
            active_count = rtmt.transcript_manager.get_active_connection_count(
            ) if rtmt.transcript_manager else 0
            print(
                f"❌ Monitor connection unregistered - total active: {active_count}")
            logger.info(
                "Monitor connection unregistered from transcript broadcasting")

        return ws

    # ----------  WEBSOCKET (UI)  -------------------------------------
    async def websocket_handler(request):
        """
        Handle WebSocket connection from web UI clients.
        Registers connection for transcript broadcasting and forwards messages to OpenAI.
        """
        print(f"🌐 WebSocket connection attempt from {request.remote}")
        logger.info(f"WebSocket connection attempt from {request.remote}")

        ws = web.WebSocketResponse()
        await ws.prepare(request)

        print(f"✅ WebSocket prepared and ready")

        # Register this UI connection for transcript broadcasting
        # This allows phone call transcripts to be displayed on this web page
        rtmt.register_ui_connection(ws)
        active_count = rtmt.transcript_manager.get_active_connection_count(
        ) if rtmt.transcript_manager else 0
        print(f"📝 UI connection registered - total active: {active_count}")
        logger.info("Web UI connection registered for transcript broadcasting")

        try:
            rtmt.system_message = prompts["inbound"]
            await rtmt.forward_messages(ws, False)
        finally:
            # Unregister when connection closes
            rtmt.unregister_ui_connection(ws)
            active_count = rtmt.transcript_manager.get_active_connection_count(
            ) if rtmt.transcript_manager else 0
            print(
                f"❌ UI connection unregistered - total active: {active_count}")
            logger.info(
                "Web UI connection unregistered from transcript broadcasting")

        return ws

    # ----------  WEBSOCKET (ACS audio)  ------------------------------
    async def websocket_handler_acs(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await rtmt.forward_messages(ws, True)
        return ws

    # ----------  INBOUND CALL (Event Grid)  --------------------------
    async def incoming_call_handler(request):
        print(f"\n🔵 INCOMING_CALL_HANDLER at /acs/incoming-call CALLED!")
        try:
            request_body = await request.json()
            print(
                f"CALL_TRACKING: Incoming call handler received {len(request_body)} events")
            logger.info(
                f"CALL_TRACKING: Incoming call handler received {len(request_body)} events")

            for raw in request_body:
                ev = EventGridEvent.from_dict(raw)
                print(f"CALL_TRACKING: Processing event type: {ev.event_type}")
                logger.info(
                    f"CALL_TRACKING: Processing event type: {ev.event_type}")

                if ev.event_type == SystemEventNames.EventGridSubscriptionValidationEventName:
                    return web.json_response({"validationResponse": ev.data["validationCode"]})

                if ev.event_type == "Microsoft.Communication.IncomingCall":
                    if not (acs_caller and acs_config):
                        logger.error(
                            "Cannot handle incoming call - ACS not configured")
                        return web.Response(text="ACS not configured", status=500)

                    # Delegate to ACS caller for event processing
                    print(
                        f"CALL_EVENT: [DEBUG] Previous RTMT Call ID: {rtmt.current_call_connection_id}")
                    call_connection_id = await acs_caller.process_incoming_call_event(
                        ev.data,
                        acs_config["callback_url"],
                        get_customer_profile
                    )

                    # Update system message with customer profile
                    profile = get_customer_profile(
                        rtmt.current_caller_number or "")
                    rtmt.system_message = profile + "\n" + prompts["inbound"]

            return web.Response(status=200)
        except Exception as exc:
            logger.error(f"incoming_call_handler: {exc}")
            return web.Response(text=str(exc), status=500)

    # ----------  CALL EVENTS (PSTN life-cycle)  ----------------------
    async def call_event_handler(request):
        print(f"\n🟢 CALL_EVENT_HANDLER at /acs/call-events CALLED!")
        try:
            request_body = await request.json()
            print(
                f"CALL_TRACKING: Call event handler received {len(request_body)} events")
            logger.info(
                f"CALL_TRACKING: Call event handler received {len(request_body)} events")

            for raw in request_body:
                ce = CloudEvent.from_dict(raw)
                print(f"CALL_TRACKING: Processing call event type: {ce.type}")
                logger.info(
                    f"CALL_TRACKING: Processing call event type: {ce.type}")

                if not ce.data:
                    continue

                # Delegate event processing to appropriate modules
                if ce.type == "Microsoft.Communication.CreateCallFailed":
                    logger.error(
                        f"ACS-CreateCallFailed: {ce.data.get('resultInformation')}")

                elif ce.type == "Microsoft.Communication.CallConnected":
                    if acs_caller:
                        await acs_caller.process_call_connected_event(ce.data)

                elif ce.type == "Microsoft.Communication.CallDisconnected":
                    if acs_caller:
                        await acs_caller.process_call_disconnected_event(ce.data)

                elif ce.type == "Microsoft.Communication.CallTransferFailed":
                    if acs_caller:
                        await acs_caller.process_call_transfer_failed_event(ce.data)

                elif ce.type == "Microsoft.Communication.CallTransferAccepted":
                    if acs_caller:
                        await acs_caller.process_call_transfer_accepted_event(ce.data)

                # ═══════════════════════════════════════════════════════════════════════
                # HUMAN AGENT TRANSCRIPT CAPTURE
                # ═══════════════════════════════════════════════════════════════════════
                elif ce.type == "Microsoft.Communication.RecognizeCompleted":
                    await rtmt.process_recognize_completed_event(ce.data)

                elif ce.type == "Microsoft.Communication.RecognizeFailed":
                    await rtmt.process_recognize_failed_event(ce.data)

            return web.Response(status=200)
        except Exception as exc:
            logger.error(f"call_event_handler: {exc}")
            return web.Response(text=str(exc), status=500)

    # =================================================================
    #  A P P  /  R O U T E S
    # =================================================================
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_static(
        "/static/", path=str(BASE_DIR / "static"), name="static")
    app.router.add_post("/call", call)
    app.router.add_get("/ws/monitor", monitor_websocket_handler)
    app.router.add_get("/realtime", websocket_handler)
    app.router.add_get("/realtime-acs", websocket_handler_acs)
    app.router.add_post("/acs/incoming-call", incoming_call_handler)
    app.router.add_post("/acs/call-events",  call_event_handler)
    if acs_caller:
        app.router.add_post("/acs", acs_caller.outbound_call_handler)

    return app


# ---------------------------------------------------------------------
if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0",
                port=int(os.environ.get("PORT", 8000)))
