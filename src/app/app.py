import logging
import os
import re
import inspect        # NEW
from pathlib import Path
from typing import Optional

import aiohttp
from aiohttp import web
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from azure.eventgrid import EventGridEvent, SystemEventNames
from azure.core.messaging import CloudEvent
from dotenv import load_dotenv

from backend.tools.rag.ai_search import report_grounding_tool, search_tool
from backend.helpers import load_prompt_from_markdown
from backend.rtmt import RTMiddleTier
from backend.azure import get_azure_credentials
from backend.acs import AcsCaller
from backend.tools.supportticket.support_ticket import support_ticket_tool
from backend.tools.human_handover import human_handover_tool


logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("voicerag")

# ---------------------------------------------------------------------
# ⇣  VODAFONE CUSTOMER PROFILES  ⇣
# ---------------------------------------------------------------------
# PROFILES = {
#     "+97451117331": """**Name:** Vlad Radu
# * **Phone:** +974 5111 7331
# * **Tenure:** 1 year with Ooredoo
# * **Nojoom Tier:** Red
# * **Outstanding bill**: Qatari Riyal180 due by the end of the month
# * **Current Services:**

#   * **Postpaid:** Shahry+ Go (15 GB full-speed, then unlimited at 128 Kbps; 500 local mins/SMS; 50 international mins). All internet consumed, 220 local minutes left, 50 international minutes left.
#   * **Prepaid:** Hala Super pack (4 GB daytime + 4 GB night + 1 GB social; 28-day validity). All Consumed.
#   * **Mobile Wallet:** Ooredoo Money Basic (wallet balance Qatari Riyal 250)
# * **Usage Patterns:**

#   * Averages **22 GB** data/month (mainly social apps)
#   * Uses WhatsApp & Instagram heavily in evenings
#   * Rare roaming (<50 MB/month)
# * **Recent Support Tickets:**

#   * Ticket #4721 (2 months ago): “Data top-up not applied” — resolved in 1 hr
# * **Opportunity to Upsell:**

#   * **Upgrade to Shahry+ Super** (Qatari Riyal 200/mo) to get 25 GB full-speed + 20 GB social-apps bonus + 1 free entertainment subscription—perfect for their heavy social usage.
#   * Or **add the All-in-One Social Media Pack** (Qatari Riyal 100/mo) on their existing plan to avoid using up main data when on TikTok/IG/Snap.
#   * In the long run, based on their current usage and costs, it would actually save between 50 and 100 Qatari Riyal monthly.
# """,
# "+97471881000":"""* **Name:**  Masroor Hamid
# * **Phone:** +974 7188 1000

# * **Tenure:** 3 years with Ooredoo
# * **Outstanding bill**: Qatari Riyal1000 due by the end of the month
# * **Nojoom Tier:** Silver
# * **Current Services:**

#   * **Postpaid:** Qatarna+ Pro (unlimited Qatar data, 10 GB roaming, unlimited local calls/SMS, 200 international mins) - Currently consumed 80 percent of roaming internet, and all international minutes.
#   * **Data SIM+:** Super (60 GB full-speed + 65 GB bonus, then unlimited at 128 Kbps) for his home router
#   * **Mobile Wallet:** Ooredoo Money Full Wallet (KYC completed)
# * **Usage Patterns:**

#   * **220 GB** home data/month (video conferencing & streaming)
#   * GCC travel once per month (~3 days each trip)
#   * Makes 50–100 international mins to India/Pakistan monthly
# * **Recent Support Tickets:**

#   * Ticket #8112 (last month): “Activate Roam-Like-Home weekly pack” — confirmed and activated
# * **Opportunity to Upsell:**

#   * **Move up to Qatarna+ Premium** (Qatari Riyal 525/mo) for unlimited GCC roaming (calls/SMS/data) and +30 GB roaming data—ideal given his monthly GCC trips. Given his costs and usage over last year, this could save him more than 500 Qatari Riyal over the next year.
#   * **Add a Multi-SIM** (Qatari Riyal 25/mo) for his smartwatch or tablet so all devices stay connected seamlessly while traveling.""",

# "+97450073806": """
# * **Name:** Paul Smith
# * **Phone:** +974 5007 3806
# * **Tenure:** 2 years with Ooredoo
# * **Nojoom Tier:** Gold
# * **Outstanding bill**: Qatari Riyal1000 due by the end of the month
# * **Current Services:**

#   * **Family Plan:** Baytna (5 lines; unlimited Qatar data & calls; 1 000 intl mins/line; roam-like-home in 35 countries)
#   * **Home+ Prime Broadband:** 1 Gbps fiber + 40 entertainment credits + Smart Box TV (Merhaba pack)
#   * **Ooredoo TV App:** Access to 250+ channels on mobile/tablet
# * **Usage Patterns:**

#   * Household streams ~600 GB/month (4 users: Netflix, beIN)
#   * Frequent calls to Europe (~100 mins/month)
# * **Recent Support Tickets:**

#   * Ticket #9324 (last week): “Home+ intermittent dropouts” — technician visit scheduled
# * **Opportunity to Upsell:**

#   * **Add Fiber-to-the-Room** for Qatari Riyal 200/mo (first 2 rooms free 4 months) to eliminate dead-spots in her villa—critical now that her family streams everywhere.
#   * **Redeem Nojoom points** toward extra entertainment credits (e.g. Netflix, StarzPlay) so she can keep all four family members happy without raising her monthly bill.

# """
# }

PROFILES = {
    "+97450579433": """**Name:** Mourad ERRADI
* **Phone:** +974 50579433
* **Tenure:** 1 year with Vodafone
* **iPoints Tier:** Bronze
* **Outstanding bill**: Qatari Riyal180 due by the end of the month
* **Current Services:**

  * **Postpaid:** Postpaid+ Essential (15 GB full-speed + 15 GB social; worry-free data at managed speed after cap; 500 local mins/SMS; 50 international mins). All internet consumed, 220 local minutes left, 50 international minutes left.
  * **Prepaid (secondary SIM):** Combo+ 50 pack (5 GB + bonus social/night data; local & a few international minutes; 28-day validity). All consumed.
  * **Mobile Wallet:** iPay Basic (wallet balance Qatari Riyal 250)

* **Usage Patterns:**
  * Averages **22 GB** data/month (mainly social apps)
  * Uses WhatsApp & Instagram heavily in evenings
  * Rare roaming (<50 MB/month)

* **Recent Support Tickets:**
  * Ticket #4721 (2 months ago): “Data top-up not applied” — resolved in 1 hr

* **Opportunity to Upsell:**
  * **Upgrade to Postpaid+ Extra** (≈ Qatari Riyal 175/mo) to get ~40 GB full-speed + extra social data and **unlimited local calls** — fits heavy social usage.
  * Or add a **Social Pass** (~Qatari Riyal 30/mo) on the current plan so TikTok/IG/Snap/WhatsApp won’t eat the main data.
  * Based on usage and recent add-ons, this could **save ~Qatari Riyal 50–100/month** while reducing top-ups.
""",

    "+97471881000": """* **Name:**  Masroor Hamid
* **Phone:** +974 7188 1000
* **Tenure:** 3 years with Vodafone
* **Outstanding bill**: Qatari Riyal1000 due by the end of the month
* **iPoints Tier:** Silver
* **Current Services:**

  * **Postpaid:** Unlimited+ (unlimited local data; unlimited local calls/SMS; 100 international mins; roaming bundle with data & minutes). Currently consumed **80%** of roaming data, and **all international minutes**.
  * **Mobile Wi-Fi:** Unlimited (unlimited data for home hotspot; fair-use speeds after very high threshold)
  * **Mobile Wallet:** iPay Full Wallet (KYC completed)

* **Usage Patterns:**
  * **220 GB** home data/month (video conferencing & streaming)
  * GCC travel once per month (~3 days each trip)
  * Makes 50–100 international mins to India/Pakistan monthly

* **Recent Support Tickets:**
  * Ticket #8112 (last month): “Activate **Weekly Passport** roaming pack” — confirmed and activated

* **Opportunity to Upsell:**
  * **Move up to Unlimited+ Premium** (≈ Qatari Riyal 375/mo) for **larger roaming data** and **broader GCC roaming minutes** — ideal for monthly GCC trips; likely **saves >Qatari Riyal 500/year** versus repeated roaming add-ons.
  * **Add a Multi-SIM** (~Qatari Riyal 50/mo) for smartwatch/tablet so all devices stay connected seamlessly while traveling.
""",

    "+97450073806": """
* **Name:** Masroor Hamid
* **Phone:** +974 5007 3806
* **Tenure:** 2 years with Vodafone
* **iPoints Tier:** Gold
* **Outstanding bill**: Qatari Riyal1000 due by the end of the month
* **Current Services:**

  * **Mobile (Family):** 5 mobile lines on **Unlimited+ Platinum/Premium** (unlimited local data & calls; international minutes per line; enhanced roaming benefits)
  * **GigaHome Premium Broadband:** **1 Gbps** fiber + **OSNtv** included (live channels + on-demand)
  * **OSNtv App:** Access to live TV & on-demand on mobile/tablet

* **Usage Patterns:**
  * Household streams ~**600 GB/month** (4 users: Netflix, beIN)
  * Frequent calls to Europe (~100 mins/month)

* **Recent Support Tickets:**
  * Ticket #9324 (last week): “GigaHome intermittent dropouts” — technician visit scheduled

* **Opportunity to Upsell:**
  * **Add Whole-Home Wi-Fi / FTTR** to eliminate dead-spots in his villa — crucial since the family streams everywhere.
  * **Redeem iPoints** toward extra OSN packs or streaming passes so all four family members get their preferred content without raising the monthly bill.
"""
}


# =====================================================================
#  A P P  F A C T O R Y
# =====================================================================
async def create_app():
    load_dotenv()
    BASE_DIR = Path(__file__).parent

    # -------------  OpenAI / LLM  ------------------------------------
    llm_endpoint = os.environ["AZURE_OPENAI_ENDPOINT"]
    llm_deployment = os.environ["AZURE_OPENAI_COMPLETION_DEPLOYMENT_NAME"]
    llm_key = os.environ.get("AZURE_OPENAI_API_KEY")
    cred = get_azure_credentials(os.getenv("AZURE_TENANT_ID"))
    llm_credential = cred if not llm_key else AzureKeyCredential(llm_key)

    # -------------  Azure AI Search (optional)  ----------------------
    # Check if Azure AI Search should be enabled via environment variable
    USE_AZURE_SEARCH = os.getenv("USE_AZURE_SEARCH", "false").lower() == "true"

    search_client: Optional[SearchClient] = None
    se_conf = None
    se_idx = None

    if USE_AZURE_SEARCH:
        print("🔍 Azure AI Search is ENABLED - will use knowledge base for responses")
        logger.info(
            "Azure AI Search is ENABLED - will use knowledge base for responses")

        se_ep = os.environ.get("AZURE_SEARCH_ENDPOINT")
        se_idx = os.environ.get("AZURE_SEARCH_INDEX")
        se_key = os.environ.get("AZURE_SEARCH_API_KEY")
        se_conf = os.environ.get(
            "AZURE_SEARCH_SEMANTIC_CONFIGURATION", "default")

        if all([se_ep, se_idx, se_key]):
            search_client = SearchClient(
                se_ep, se_idx, AzureKeyCredential(se_key), user_agent="RTMiddleTier"
            )
            print(f"✅ Connected to Azure AI Search index: {se_idx}")
            logger.info(f"Connected to Azure AI Search index: {se_idx}")
        else:
            print(
                "⚠️ USE_AZURE_SEARCH is enabled but credentials are missing - falling back to hardcoded prompts")
            logger.warning(
                "Azure AI Search credentials missing - falling back to hardcoded prompts")
    else:
        print("📝 Azure AI Search is DISABLED - using hardcoded system prompts")
        logger.info(
            "Azure AI Search is DISABLED - using hardcoded system prompts")
    # -------------  ACS / PSTN  --------------------------------------
    acs_source_number = os.environ.get("ACS_SOURCE_NUMBER")
    acs_connection_string = os.environ.get("ACS_CONNECTION_STRING")
    acs_callback_url = os.environ.get(
        "ACS_CALLBACK_PATH")              # e.g. https://…/acs
    acs_media_ws = os.environ.get("ACS_MEDIA_STREAMING_WEBSOCKET_PATH")

    caller: Optional[AcsCaller] = None
    if all([acs_source_number, acs_connection_string, acs_callback_url, acs_media_ws]):
        caller = AcsCaller(
            acs_source_number,
            acs_connection_string,
            acs_callback_url,
            acs_media_ws
        )
    else:
        logger.warning("Azure Communication Services is not fully configured")

    # -------------  Prompts  -----------------------------------------
    async def _load(name: str):
        try:
            return await load_prompt_from_markdown(str(BASE_DIR / name))
        except Exception as exc:
            logger.warning(f"Prompt {name} could not be loaded: {exc}")
            return ""

    inbound_prompt = await _load("system_prompt_vodafone_inbound.md")
    outbound_prompt = await _load("system_prompt_vodafone_outbound.md")

    # -------------  System Message Configuration  --------------------
    # Determine which system message to use based on Azure AI Search setting
    if USE_AZURE_SEARCH and search_client:
        print("📚 Loading AI Search-optimized system prompt...")
        logger.info("Loading AI Search-optimized system prompt")
        # Use a generic system prompt that works with knowledge base search
        system_message = """You are a helpful Vodafone Qatar customer service AI assistant with access to a comprehensive knowledge base.

When assisting customers:
1. Use the 'search' tool to find relevant information in the knowledge base about products, services, plans, and policies
2. Always use the 'report_grounding' tool to cite your sources when providing information from the knowledge base
3. Provide accurate, helpful responses based on the search results
4. If you cannot find information in the knowledge base, politely let the customer know and offer to transfer them to a human agent
5. Be professional, friendly, and efficient

Always cite your sources when using information from the knowledge base to ensure transparency and accuracy."""
        print("✅ Using AI Search-optimized system prompt")
        logger.info("Using AI Search-optimized system prompt")
    else:
        print("📝 Loading hardcoded brand-specific system prompt...")
        logger.info("Loading hardcoded brand-specific system prompt")
        # Use the existing hardcoded inbound prompt as default
        system_message = inbound_prompt
        print("✅ Using hardcoded Vodafone inbound prompt")
        logger.info("Using hardcoded Vodafone inbound prompt")

    # -------------  RTMiddleTier  ------------------------------------
    rtmt = RTMiddleTier(llm_endpoint, llm_deployment, llm_credential)
    rtmt.system_message = system_message

    # Store caller instance in rtmt for tools to access
    rtmt.acs_caller = caller

    # Store rtmt reference in caller for reverse access
    if caller:
        caller._rtmt_instance = rtmt

    # -------------  Tool Registration  -------------------------------
    # Register Azure AI Search tools if enabled
    if USE_AZURE_SEARCH and search_client:
        print("🔍 Registering Azure AI Search tools...")
        logger.info("Registering Azure AI Search tools")
        rtmt.tools["search"] = search_tool(search_client, se_conf)
        rtmt.tools["report_grounding"] = report_grounding_tool(search_client)
        print("✅ Registered 'search' and 'report_grounding' tools")
        logger.info("Registered 'search' and 'report_grounding' tools")
    else:
        print("📝 Skipping Azure AI Search tools (disabled or not configured)")
        logger.info("Skipping Azure AI Search tools")

    # Always register support ticket tool
    rtmt.tools["create_support_ticket"] = support_ticket_tool()
    print("✅ Registered 'create_support_ticket' tool")
    logger.info("Registered 'create_support_ticket' tool")

    # rtmt.tools["send_sms"]              = send_sms_tool()

    print("HANDOVER: Starting human handover tool configuration")
    logger.info("HANDOVER: Starting human handover tool configuration")

    # Human handover tool - only add if agent phone number is configured
    agent_phone = os.environ.get("AGENT_PHONE_NUMBER", "+97450579433")
    print(f"HANDOVER: Agent phone configured as: {agent_phone}")
    logger.info(f"HANDOVER: Agent phone configured as: {agent_phone}")

    if agent_phone:
        try:
            # Pass the ACS caller instance to the human handover tool
            handover_tool_instance = human_handover_tool(caller)
            rtmt.tools["talk_to_human"] = handover_tool_instance
            print(
                f"HANDOVER: Human handover tool enabled for agent: {agent_phone}")
            logger.info(
                f"HANDOVER: Human handover tool enabled for agent: {agent_phone}")
            print(
                f"HANDOVER: Tool instance created: {type(handover_tool_instance)}")
            logger.info(
                f"HANDOVER: Tool instance created: {type(handover_tool_instance)}")
        except Exception as e:
            print(f"HANDOVER: Error creating human handover tool: {e}")
            logger.error(f"HANDOVER: Error creating human handover tool: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("HANDOVER: Human handover tool disabled - no AGENT_PHONE_NUMBER configured")
        logger.warning(
            "HANDOVER: Human handover tool disabled - no AGENT_PHONE_NUMBER configured")

    # -------------  Configuration Summary  ---------------------------
    tool_names = list(rtmt.tools.keys())
    print("\n" + "="*60)
    print("🚀 RTMiddleTier Configuration Summary")
    print("="*60)
    print(
        f"📝 Azure AI Search:        {'ENABLED ✅' if USE_AZURE_SEARCH and search_client else 'DISABLED ❌'}")
    if USE_AZURE_SEARCH and search_client:
        print(f"   └─ Index:               {se_idx}")
        print(f"   └─ Semantic Config:     {se_conf or 'default'}")
    print(
        f"📞 Human Handover:         {'ENABLED ✅' if 'talk_to_human' in tool_names else 'DISABLED ❌'}")
    if 'talk_to_human' in tool_names:
        print(f"   └─ Agent Phone:         {agent_phone}")
    print(f"🛠️  Registered Tools:       {len(tool_names)}")
    print(f"   └─ {', '.join(tool_names)}")
    print(
        f"💬 System Message Mode:    {'AI Search' if USE_AZURE_SEARCH and search_client else 'Hardcoded Prompts'}")
    print("="*60 + "\n")
    logger.info(
        f"RTMiddleTier initialized with {len(tool_names)} tools: {', '.join(tool_names)}")

    print(f"HANDOVER: Final tool registry: {list(rtmt.tools.keys())}")
    logger.info(f"HANDOVER: Final tool registry: {list(rtmt.tools.keys())}")

    # =================================================================
    #  H A N D L E R S
    # =================================================================

    async def index(request):
        return web.FileResponse(BASE_DIR / "static" / "index.html")

    # ----------  OUTBOUND CALL ( /call )  ----------------------------
    # async def call(request: web.Request):
    #     body   = await request.json()
    #     target = body.get("number")
    #     if not (caller and target):
    #         return web.Response(text="Outbound calling is not configured", status=400)

    #     # Build outbound prompt
    #     rtmt.system_message = PROFILES.get(target, "") + "\n" + outbound_prompt
    #     logger.warning(f"[CALL] from={caller.source_number} to={target}")

    #     try:
    #         sig = inspect.signature(caller.initiate_call).parameters
    #         if "target_number" in sig:
    #             # Newer, explicit signature
    #             await caller.initiate_call(
    #                 target_number=target,
    #                 callback_url=acs_callback_url,
    #                 media_ws_path=acs_media_ws
    #             )
    #         else:
    #             # Legacy single-arg signature
    #             await caller.initiate_call(target)
    #         return web.Response(text="Created outbound call")
    #     except Exception as exc:
    #         logger.error(f"CreateCallFailed (Python): {exc}")
    #         return web.Response(text="Call failed – see logs", status=500)
    # ----------  OUTBOUND CALL ( /call )  ----------------------------
    async def call(request: web.Request):
        body = await request.json()
        target = body.get("number")
        if not (caller and target):
            return web.Response(text="Outbound calling is not configured", status=400)

        # Build outbound prompt
        rtmt.system_message = PROFILES.get(target, "") + "\n" + outbound_prompt
        logger.warning(f"[CALL] from={caller.source_number} to={target}")

        # <<< robust call >>>
        try:
            # 1️⃣ attempt “new” signature
            await caller.initiate_call(
                target_number=target,
                callback_url=acs_callback_url,
                media_ws_path=acs_media_ws
            )
        except TypeError as te:
            # fallback to legacy signature
            logger.warning(
                f"Init-call TypeError → retry legacy signature: {te}")
            try:
                await caller.initiate_call(target)
            except Exception as exc:          # still failed
                logger.error(f"CreateCallFailed (legacy): {exc}")
                return web.Response(text="Call failed – see logs", status=500)
        except Exception as exc:
            logger.error(f"CreateCallFailed (Python): {exc}")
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
        print(
            f"📝 UI connection registered - total active: {active_count}")
        logger.info("Web UI connection registered for transcript broadcasting")

        try:
            rtmt.system_message = inbound_prompt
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
                    print(f"\n{'='*80}")
                    print(f"CALL_EVENT: [DEBUG] IncomingCall Event Received")
                    print(f"{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] Previous RTMT Call ID: {rtmt.current_call_connection_id}")
                    print(f"CALL_EVENT: [DEBUG] Event Data: {ev.data}")
                    print(f"{'='*80}\n")

                    logger.info(
                        f"CALL_TRACKING: Processing incoming call - previous call ID: {rtmt.current_call_connection_id}")

                    digits = re.sub(r"\D", "", ev.data["from"]["rawId"])[-8:]
                    caller_id = f"+974{digits}"
                    print(f"CALL_TRACKING: Caller ID: {caller_id}")
                    logger.info(f"CALL_TRACKING: Caller ID: {caller_id}")

                    # Store caller number for transcript display
                    rtmt.current_caller_number = caller_id

                    rtmt.system_message = PROFILES.get(
                        caller_id, "") + "\n" + inbound_prompt

                    print(f"\n{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] About to call handle_incoming_call")
                    print(f"{'='*80}\n")

                    call_connection_id = await caller.handle_incoming_call(ev.data, acs_callback_url)

                    print(f"\n{'='*80}")
                    print(f"CALL_EVENT: [DEBUG] handle_incoming_call Returned")
                    print(f"{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] Call Connection ID returned: {call_connection_id}")
                    print(
                        f"CALL_EVENT: [DEBUG] Call Connection ID type: {type(call_connection_id)}")
                    print(f"{'='*80}\n")

                    # Store the call connection ID for tools to access
                    rtmt.current_call_connection_id = call_connection_id

                    print(f"\n{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] RTMT Call ID Updated (IncomingCall)")
                    print(f"{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] RTMT current_call_connection_id: {rtmt.current_call_connection_id}")
                    print(f"{'='*80}\n")

                    logger.info(
                        f"CALL_TRACKING: NEW CALL - Set current call connection ID: {call_connection_id}")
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

                if ce.type == "Microsoft.Communication.CreateCallFailed":
                    logger.error(
                        f"ACS-CreateCallFailed: {ce.data.get('resultInformation')}")
                elif ce.type == "Microsoft.Communication.CallConnected":
                    call_id = ce.data["callConnectionId"]

                    print(f"\n{'='*80}")
                    print(f"CALL_EVENT: [DEBUG] CallConnected Event Received")
                    print(f"{'='*80}")
                    print(f"CALL_EVENT: [DEBUG] Call Connection ID: {call_id}")
                    print(
                        f"CALL_EVENT: [DEBUG] Previous RTMT Call ID: {rtmt.current_call_connection_id}")
                    print(f"CALL_EVENT: [DEBUG] Event Data: {ce.data}")
                    print(f"{'='*80}\n")

                    logger.info(
                        f"CALL_TRACKING: Call connected - ID: {call_id}, Previous ID: {rtmt.current_call_connection_id}")

                    # Update the current call connection ID
                    rtmt.current_call_connection_id = call_id

                    print(f"\n{'='*80}")
                    print(f"CALL_EVENT: [DEBUG] RTMT Call ID Updated")
                    print(f"{'='*80}")
                    print(
                        f"CALL_EVENT: [DEBUG] New RTMT current_call_connection_id: {rtmt.current_call_connection_id}")
                    print(
                        f"CALL_EVENT: [DEBUG] Call is now active and ready for operations")
                    print(f"{'='*80}\n")

                    logger.info(
                        f"CALL_TRACKING: Updated RTMT current call ID to: {call_id}")
                    # TODO: TTS functionality temporarily disabled to simplify transfer testing
                    # await caller.play_message(call_id, "Hello! How can I assist you today?", "ChatContext")
                elif ce.type == "Microsoft.Communication.CallDisconnected":
                    call_id = ce.data.get("callConnectionId", "unknown")
                    print(
                        f"CALL_TRACKING: Call disconnected - ID: {call_id}, Current ID: {rtmt.current_call_connection_id}")
                    logger.info(
                        f"CALL_TRACKING: Call disconnected - ID: {call_id}, Current ID: {rtmt.current_call_connection_id}")
                    # Clear the current call connection ID if this was the active call
                    if rtmt.current_call_connection_id == call_id:
                        rtmt.current_call_connection_id = None
                        rtmt.current_caller_number = None  # Clear caller number

                        # Clear transfer tracking for this call
                        if hasattr(rtmt, '_transferred_calls') and call_id in rtmt._transferred_calls:
                            rtmt._transferred_calls.discard(call_id)
                            print(
                                f"CALL_TRACKING: Cleared transfer tracking for call {call_id}")
                            logger.info(
                                f"CALL_TRACKING: Cleared transfer tracking for call {call_id}")

                        # CRITICAL: Reset silent observer flags when call disconnects
                        # Without this, the next call will inherit the previous call's state
                        # and the AI will be muted from the start!
                        if rtmt.is_silent_observer:
                            print(
                                f"CALL_TRACKING: Resetting silent observer mode flags from call disconnect")
                            logger.info(
                                f"CALL_TRACKING: Resetting silent observer mode flags from call disconnect")
                            rtmt.is_silent_observer = False
                            rtmt.human_agent_connected = False
                            rtmt.can_resume_conversation = False

                        print(
                            f"CALL_TRACKING: Cleared current call ID and reset state")
                        logger.info(
                            f"CALL_TRACKING: Cleared current call ID and reset state")
                    else:
                        print(
                            f"CALL_TRACKING: Not clearing call ID - disconnected call {call_id} does not match current {rtmt.current_call_connection_id}")
                        logger.info(
                            f"CALL_TRACKING: Not clearing call ID - disconnected call {call_id} does not match current {rtmt.current_call_connection_id}")
                elif ce.type == "Microsoft.Communication.CallTransferFailed":
                    call_id = ce.data.get("callConnectionId", "unknown")
                    transfer_error = ce.data.get("resultInformation", {})
                    print(
                        f"CALL_TRACKING: Call transfer failed - ID: {call_id}, Error: {transfer_error}, Current ID: {rtmt.current_call_connection_id}")
                    logger.error(
                        f"CALL_TRACKING: Call transfer failed - ID: {call_id}, Error: {transfer_error}, Current ID: {rtmt.current_call_connection_id}")
                elif ce.type == "Microsoft.Communication.CallTransferAccepted":
                    call_id = ce.data.get("callConnectionId", "unknown")
                    print(
                        f"CALL_TRACKING: Call transfer accepted - ID: {call_id}, Current ID: {rtmt.current_call_connection_id}")
                    logger.info(
                        f"CALL_TRACKING: Call transfer accepted - ID: {call_id}, Current ID: {rtmt.current_call_connection_id}")
                    # After successful transfer, the call might be disconnected
                    print(
                        f"CALL_TRACKING: Transfer successful - call may be handed off")
                    logger.info(
                        f"CALL_TRACKING: Transfer successful - call may be handed off")

                # COMMENTED OUT: This ParticipantsUpdated handler was NOT in working version a2ec560
                # It may be interfering with call transfers by trying to resume AI when participants change
                # elif ce.type == "Microsoft.Communication.ParticipantsUpdated":
                #     # This event is triggered when participants join or leave the call.
                #     call_id = ce.data.get("callConnectionId", "unknown")
                #     participants = ce.data.get("participants", [])
                #     print(f"CALL_TRACKING: ParticipantsUpdated - call ID: {call_id}, participant count: {len(participants)}")
                #     # ... rest of handler commented out for now ...

                # ═══════════════════════════════════════════════════════════════════════
                # HUMAN AGENT TRANSCRIPT CAPTURE
                # ═══════════════════════════════════════════════════════════════════════
                # Capture human agent speech during silent observer mode for live transcript UI.
                #
                # When AI is in silent observer mode (human agent is handling the call):
                # 1. We receive speech recognition events from ACS
                # 2. We identify if the speaker is the agent (vs customer)
                # 3. We send agent transcript to connected web clients in real-time
                # 4. Transcript is stored and displayed in the live UI
                #
                # NOTE: This requires enabling Continuous Speech Recognition in ACS
                # when setting up the call. See backend/acs.py for configuration.
                # ═══════════════════════════════════════════════════════════════════════
                elif ce.type == "Microsoft.Communication.RecognizeCompleted":
                    # Speech recognition completed - contains transcribed text
                    call_id = ce.data.get("callConnectionId", "unknown")
                    recognized_text = ce.data.get("recognizedText", "")

                    # Only process if in silent observer mode (human agent active)
                    if rtmt.is_silent_observer and rtmt.human_agent_connected and recognized_text:
                        print(
                            f"AGENT_SPEECH: Captured agent text: {recognized_text[:100]}...")
                        logger.info(
                            f"AGENT_SPEECH: Captured agent speech - length: {len(recognized_text)}")

                        # Add to transcript using semantic method for agent speech
                        # This automatically broadcasts to all connected UI clients
                        await rtmt.add_agent_transcript(recognized_text, None)

                        print(
                            f"AGENT_SPEECH: Agent transcript stored and broadcast to UI clients")
                        logger.info(
                            f"AGENT_SPEECH: Agent transcript stored for call {call_id}")

                elif ce.type == "Microsoft.Communication.RecognizeFailed":
                    # Speech recognition failed - log for debugging
                    call_id = ce.data.get("callConnectionId", "unknown")
                    error_info = ce.data.get("resultInformation", {})
                    print(
                        f"AGENT_SPEECH: Recognition failed for call {call_id}: {error_info}")
                    logger.warning(
                        f"AGENT_SPEECH: Speech recognition failed - {error_info}")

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
    if caller:
        app.router.add_post("/acs", caller.outbound_call_handler)

    return app


# ---------------------------------------------------------------------
if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0",
                port=int(os.environ.get("PORT", 8000)))
