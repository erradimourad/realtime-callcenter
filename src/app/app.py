import logging
import os
import re
from pathlib import Path
from typing import Optional
from aiohttp import web
from dotenv import load_dotenv
# from backend.tools.rag.ai_search import report_grounding_tool, search_tool
from backend.helpers import load_prompt_from_markdown
from backend.rtmt import RTMiddleTier
from backend.azure import get_azure_credentials, fetch_prompt_from_azure_storage
from backend.rtmt import RTMiddleTier
from backend.acs import AcsCaller
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from azure.eventgrid import EventGridEvent, SystemEventNames
from azure.core.messaging import CloudEvent          # PATCH A

# from backend.tools.flightinfo.flight_info import flight_info_tool   # NEW flight
from backend.tools.supportticket.support_ticket import support_ticket_tool  # NEW support ticket
# from backend.tools.sendsms.send_sms import send_sms_tool

import uuid

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("voicerag")

async def create_app():
    load_dotenv()

    azure_credentials = get_azure_credentials(os.environ.get("AZURE_TENANT_ID"))
    search_client: Optional[SearchClient] = None
    caller: Optional[AcsCaller] = None

    # Load LLM connection and authentication
    llm_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
    llm_deployment = os.environ.get("AZURE_OPENAI_COMPLETION_DEPLOYMENT_NAME")
    llm_key = os.environ.get("AZURE_OPENAI_API_KEY")
    llm_credential = azure_credentials if not llm_key else AzureKeyCredential(llm_key)
    if not llm_endpoint or not llm_deployment or not llm_credential:
        raise ValueError("LLM connection or authentication error. Check environment variables.")

    # Load Azure AI Search connection and authentication
    search_key = os.environ.get("AZURE_SEARCH_API_KEY")
    search_endpoint=os.environ.get("AZURE_SEARCH_ENDPOINT")
    search_index=os.environ.get("AZURE_SEARCH_INDEX")
    search_semantic_configuration=os.environ.get("AZURE_SEARCH_SEMANTIC_CONFIGURATION")
    if (search_endpoint is not None and search_index is not None and search_key is not None and search_semantic_configuration is not None):
        search_credential = AzureKeyCredential(search_key)
        search_client = SearchClient(search_endpoint, search_index, search_credential, user_agent="RTMiddleTier")
    else:
        logger.warning("Azure AI Search is not configured")

    # Register the Azure Communication Services
    acs_source_number = os.environ.get("ACS_SOURCE_NUMBER")
    acs_connection_string = os.environ.get("ACS_CONNECTION_STRING")
    acs_callback_path = os.environ.get("ACS_CALLBACK_PATH")
    acs_media_streaming_websocket_path = os.environ.get("ACS_MEDIA_STREAMING_WEBSOCKET_PATH")
    if (acs_source_number is not None and
        acs_connection_string is not None and
        acs_callback_path is not None and
        acs_media_streaming_websocket_path is not None):
        caller = AcsCaller(
            acs_source_number,
            acs_connection_string,
            acs_callback_path,
            acs_media_streaming_websocket_path
        )
    else:
        logger.warning("Azure Communication Services is not configured")

    # Create the OpenAI Realtime API handler
    rtmt = RTMiddleTier(llm_endpoint, llm_deployment, llm_credential)

    # Set the system prompt
    system_prompt = None

    # Attempt to fetch from Azure Storage
    try:
        system_prompt = await fetch_prompt_from_azure_storage(
            container_name='prompt',
            file_name='system_prompt.md'
        )
    except Exception as e:
        logger.warning(f"Could not fetch system prompt from Azure Storage: {e}")
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        file_path = os.path.join(BASE_DIR, 'system_prompt.md')  # Ensure the file is in the same folder
        system_prompt = await load_prompt_from_markdown(file_path)

    rtmt.system_message = system_prompt

    # Register the tools for function calling
    # if search_client is not None and search_semantic_configuration is not None:
    #     rtmt.tools["search"] = search_tool(search_client, search_semantic_configuration)
    #     rtmt.tools["report_grounding"] = report_grounding_tool(search_client)

    # rtmt.tools["get_flight_status"] = flight_info_tool()
    rtmt.tools["create_support_ticket"]= support_ticket_tool()
    # rtmt.tools["send_sms"] = send_sms_tool()
    # Define the WebSocket handler for the Web Frontend
    async def websocket_handler(request: web.Request):
        session_id = str(uuid.uuid4())
        os.environ["SUPPORT_DEFAULT_PHONE_NUMBER"] = session_id
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await rtmt.forward_messages(ws, False)
        return ws

    # Define the WebSocket handler for the Azure Communication Services Audio Stream
    async def websocket_handler_acs(request: web.Request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await rtmt.forward_messages(ws, True)
        return ws

    # Serve static files and index.html
    current_directory = Path(__file__).parent  # Points to 'app' directory
    static_directory = current_directory / 'static'
    if not static_directory.exists():
        raise FileNotFoundError("Static directory not found at expected path: {}".format(static_directory))

    # Serve index.html at root
    async def index(request):
        return web.FileResponse(static_directory / 'index.html')
    
    async def update_voice(request):
        data = await request.json()
        rtmt.selected_voice = data.get('voice', 'alloy')
        return web.Response(text="Voice selected successfully")

    async def call(request):
        body = await request.json()
        if (caller is not None):
            await caller.initiate_call(body['number'])
            return web.Response(text="Created outbound call")
        else:
            return web.Response(text="Outbound calling is not configured")

    async def incoming_call_handler(request: web.Request):
        """
        Handles incoming call events from Azure Event Grid.
        """
        try:
            events = await request.json()
            for event_dict in events:
                event = EventGridEvent.from_dict(event_dict)

                # Handle EventGrid subscription validation
                if event.event_type == SystemEventNames.EventGridSubscriptionValidationEventName:
                    validation_code = event.data["validationCode"]
                    return web.json_response({"validationResponse": validation_code})

                # Handle incoming call
                elif event.event_type == "Microsoft.Communication.IncomingCall":
                    event_data = event.data
                    raw_caller_id = event_data['from']['rawId'].strip()
                    # Use regex to extract the desired format
                    match = re.search(r'(\+974\d{8})', raw_caller_id)
                    if match:
                        caller_id = match.group(1)
                    else:
                        # fallback cleanup: remove non-digits, remove leading country code if present,
                        # and extract 8 digits, then prepend +974
                        digits = re.sub(r'\D', '', raw_caller_id)
                        if digits.startswith("974"):
                            digits = digits[3:]
                        caller_id = f"+974{digits[:8].zfill(8)}"
                        print("ISsue with identifying number properly")
                    os.environ["SUPPORT_DEFAULT_PHONE_NUMBER"] = caller_id.strip()
                    print(f"Incoming call from: {caller_id}")

                    # Generate callback URL for the call
                    callback_url = acs_callback_path

                    # callback_url = f"{request.url.origin()}/acs/call-events"
                    # callback_url = f"{request.scheme}://{request.host}/acs/call-events"   # PATCH B
                    call_connection_id = await caller.handle_incoming_call(event_data, callback_url)
                    print(f"Call connection ID: {call_connection_id}")

            return web.Response(status=200)
        except Exception as e:
            print(f"Error handling incoming call: {e}")
            return web.Response(status=500, text=str(e))


    # Add the call event handler
    async def call_event_handler(request: web.Request):
        """
        Handles call lifecycle events from Azure Communication Services.
        """
        try:
            events = await request.json()
            for event_dict in events:
                event = CloudEvent.from_dict(event_dict)
                call_connection_id = event.data['callConnectionId']
                print(f"Event received: {event.type} for call connection ID: {call_connection_id}")

                if event.type == "Microsoft.Communication.CallConnected":
                    # Play a welcome message or start interaction
                    await caller.play_message(call_connection_id, "Hello! How can I assist you today?", "ChatContext")

                elif event.type == "Microsoft.Communication.RecognizeCompleted":
                    # Handle speech recognition results
                    speech_text = event.data.get('speechResult', {}).get('speech', '')
                    print(f"Recognized speech: {speech_text}")
                    if speech_text:
                        # Process the recognized speech and respond
                        response_text = f"You said: {speech_text}. How can I help further?"
                        await caller.play_message(call_connection_id, response_text, "ChatContext")

                elif event.type == "Microsoft.Communication.PlayCompleted":
                    # Handle playback completion
                    print(f"Playback completed for call connection ID: {call_connection_id}")

            return web.Response(status=200)
        except Exception as e:
            print(f"Error handling call event: {e}")
            return web.Response(status=500, text=str(e))

    # Register the routes
    app = web.Application()
    app.router.add_get('/', index)
    app.router.add_static('/static/', path=str(static_directory), name='static')
    app.router.add_post('/call', call)
    app.router.add_get("/realtime", websocket_handler)
    app.router.add_get("/realtime-acs", websocket_handler_acs)
    app.router.add_post('/update-voice', update_voice)
    # new routes   
    app.router.add_post("/acs/incoming-call", incoming_call_handler)
    app.router.add_post("/acs/call-events", call_event_handler)

    if (caller is not None):
        app.router.add_post("/acs", caller.outbound_call_handler)

    return app

if __name__ == "__main__":
    host = os.environ.get("HOST", "localhost")
    port = int(os.environ.get("PORT", 8000)) #changed default from 8765
    web.run_app(create_app(), host=host, port=port, access_log=None)
