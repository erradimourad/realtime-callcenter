import json
import os
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from openai.types.beta.realtime import (
    InputAudioBufferAppendEvent, SessionUpdateEvent)
from openai.types.beta.realtime.session_update_event import Session, SessionTurnDetection
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from backend.tools.tools import Tool

logger = logging.getLogger(__name__)


def transform_acs_to_openai_format(msg_data: Any, model: Optional[str], tools: dict[str, Tool], system_message: Optional[str], temperature: Optional[float], max_tokens: Optional[int], disable_audio: Optional[bool], voice: str) -> InputAudioBufferAppendEvent | SessionUpdateEvent | Any | None:
    """
    Transforms websocket message data from Azure Communication Services (ACS) to the OpenAI Realtime API format.
    Args:
        msg_data_json (str): The JSON string containing the ACS message data.
    Returns:
        Optional[str]: The transformed message in the OpenAI Realtime API format
    This is needed to plug the Azure Communication Services audio stream into the OpenAI Realtime API.
    Both APIs have different message formats, so this function acts as a bridge between them.
    This method decides, if the given message is relevant for the OpenAI Realtime API, and if so, it is transformed to the OpenAI Realtime API format.
    """
    oai_message: Any = None

    # Initial message from Azure Communication Services.
    # Set the initial configuration for the OpenAI Realtime API by sending a session.update message.
    if msg_data["kind"] == "AudioMetadata":
        oai_message = {
            "type": "session.update",
            "session": {
                "voice": voice,
                "tool_choice": "auto" if len(tools) > 0 else "none",
                "tools": [tool.schema for tool in tools.values()],
                "turn_detection": {
                    "type": 'server_vad',
                    "threshold": 0.7,  # Adjust if necessary
                    "prefix_padding_ms": 300,  # Adjust if necessary
                    "silence_duration_ms": 500  # Adjust if necessary
                },
            }
        }

        if system_message is not None:
            oai_message["session"]["instructions"] = system_message
        if temperature is not None:
            oai_message["session"]["temperature"] = temperature
        if max_tokens is not None:
            oai_message["session"]["max_response_output_tokens"] = max_tokens
        if disable_audio is not None:
            oai_message["session"]["disable_audio"] = disable_audio

    # Message from Azure Communication Services with audio data.
    # Transform the message to the OpenAI Realtime API format.
    elif msg_data["kind"] == "AudioData":
        oai_message = {
            "type": "input_audio_buffer.append",
            "audio": msg_data["audioData"]["data"]
        }

    return oai_message


def transform_openai_to_acs_format(msg_data: Any) -> Optional[Any]:
    """
    Transforms websocket message data from the OpenAI Realtime API format into the Azure Communication Services (ACS) format.
    Args:
        msg_data_json (str): The JSON string containing the message data from the OpenAI Realtime API.
    Returns:
        Optional[str]: A JSON string containing the transformed message in ACS format, or None if the message type is not handled.
    This is needed to plug the OpenAI Realtime API audio stream into Azure Communication Services.
    Both APIs have different message formats, so this function acts as a bridge between them.
    This method decides, if the given message is relevant for the ACS, and if so, it is transformed to the ACS format.
    """
    acs_message = None

    # Message from the OpenAI Realtime API with audio data.
    # Transform the message to the Azure Communication Services format.
    if msg_data["type"] == "response.audio.delta":
        acs_message = {
            "kind": "AudioData",
            "audioData": {
                "data": msg_data["delta"]
            }
        }

    # Message from the OpenAI Realtime API detecting, that the user starts speaking and interrupted the AI.
    # In this case, we don't want to send the unplayed audio buffer to the client anymore and clear the buffer audio.
    # Buffered audio is audio data that has been sent to Azure Communication Services, but not yet played by the client.
    if msg_data["type"] == "input_audio_buffer.speech_started":
        acs_message = {
            "kind": "StopAudio",
            "audioData": None,
            "stopAudio": {}
        }

    return acs_message


async def load_prompt_from_markdown(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        prompt = file.read()
    return prompt


# =====================================================================
#  C U S T O M E R   P R O F I L E S
# =====================================================================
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
  * Ticket #4721 (2 months ago): "Data top-up not applied" — resolved in 1 hr

* **Opportunity to Upsell:**
  * **Upgrade to Postpaid+ Extra** (≈ Qatari Riyal 175/mo) to get ~40 GB full-speed + extra social data and **unlimited local calls** — fits heavy social usage.
  * Or add a **Social Pass** (~Qatari Riyal 30/mo) on the current plan so TikTok/IG/Snap/WhatsApp won't eat the main data.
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
  * Ticket #8112 (last month): "Activate **Weekly Passport** roaming pack" — confirmed and activated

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
  * Ticket #9324 (last week): "GigaHome intermittent dropouts" — technician visit scheduled

* **Opportunity to Upsell:**
  * **Add Whole-Home Wi-Fi / FTTR** to eliminate dead-spots in his villa — crucial since the family streams everywhere.
  * **Redeem iPoints** toward extra OSN packs or streaming passes so all four family members get their preferred content without raising the monthly bill.
"""
}


def get_customer_profile(caller_number: str) -> str:
    """
    Retrieve customer profile by phone number.

    Args:
        caller_number: The phone number to look up

    Returns:
        Customer profile information or empty string if not found
    """
    return PROFILES.get(caller_number, "")


# =====================================================================
#  C O N F I G U R A T I O N   M A N A G E M E N T
# =====================================================================
def load_openai_config() -> Dict[str, Any]:
    """
    Load OpenAI/Azure OpenAI configuration from environment variables.

    Returns:
        Dictionary with endpoint, deployment, and key information
    """
    return {
        "endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "deployment": os.environ["AZURE_OPENAI_COMPLETION_DEPLOYMENT_NAME"],
        "key": os.environ.get("AZURE_OPENAI_API_KEY"),
        "tenant_id": os.getenv("AZURE_TENANT_ID")
    }


def load_acs_config() -> Optional[Dict[str, str]]:
    """
    Load Azure Communication Services configuration from environment variables.

    Returns:
        Dictionary with ACS configuration or None if not fully configured
    """
    acs_source_number = os.environ.get("ACS_SOURCE_NUMBER")
    acs_connection_string = os.environ.get("ACS_CONNECTION_STRING")
    acs_callback_url = os.environ.get("ACS_CALLBACK_PATH")
    acs_media_ws = os.environ.get("ACS_MEDIA_STREAMING_WEBSOCKET_PATH")

    if all([acs_source_number, acs_connection_string, acs_callback_url, acs_media_ws]):
        return {
            "source_number": acs_source_number,
            "connection_string": acs_connection_string,
            "callback_url": acs_callback_url,
            "media_ws": acs_media_ws
        }

    logger.warning("Azure Communication Services is not fully configured")
    return None


async def load_azure_search_config() -> Optional[Dict[str, Any]]:
    """
    Load Azure AI Search configuration and create search client if enabled.

    Returns:
        Dictionary with search client and configuration or None if disabled
    """
    use_search = os.getenv("USE_AZURE_SEARCH", "false").lower() == "true"

    if not use_search:
        print("📝 Azure AI Search is DISABLED - using hardcoded system prompts")
        logger.info(
            "Azure AI Search is DISABLED - using hardcoded system prompts")
        return None

    print("🔍 Azure AI Search is ENABLED - will use knowledge base for responses")
    logger.info(
        "Azure AI Search is ENABLED - will use knowledge base for responses")

    se_ep = os.environ.get("AZURE_SEARCH_ENDPOINT")
    se_idx = os.environ.get("AZURE_SEARCH_INDEX")
    se_key = os.environ.get("AZURE_SEARCH_API_KEY")
    se_conf = os.environ.get("AZURE_SEARCH_SEMANTIC_CONFIGURATION", "default")

    if all([se_ep, se_idx, se_key]):
        search_client = SearchClient(
            se_ep, se_idx, AzureKeyCredential(se_key), user_agent="RTMiddleTier"
        )
        print(f"✅ Connected to Azure AI Search index: {se_idx}")
        logger.info(f"Connected to Azure AI Search index: {se_idx}")

        return {
            "client": search_client,
            "index": se_idx,
            "semantic_config": se_conf,
            "enabled": True
        }

    print("⚠️ USE_AZURE_SEARCH is enabled but credentials are missing - falling back to hardcoded prompts")
    logger.warning(
        "Azure AI Search credentials missing - falling back to hardcoded prompts")
    return None


async def load_system_prompts(base_dir: Path) -> Dict[str, str]:
    """
    Load system prompts from markdown files.

    Args:
        base_dir: Base directory containing prompt files

    Returns:
        Dictionary with inbound and outbound prompts
    """
    async def _load(name: str):
        try:
            return await load_prompt_from_markdown(str(base_dir / name))
        except Exception as exc:
            logger.warning(f"Prompt {name} could not be loaded: {exc}")
            return ""

    return {
        "inbound": await _load("system_prompt_vodafone_inbound.md"),
        "outbound": await _load("system_prompt_vodafone_outbound.md")
    }


def get_system_message(search_config: Optional[Dict[str, Any]], inbound_prompt: str) -> str:
    """
    Determine which system message to use based on Azure AI Search configuration.

    Args:
        search_config: Azure AI Search configuration (None if disabled)
        inbound_prompt: Default inbound prompt to use if search is disabled

    Returns:
        System message string
    """
    if search_config and search_config.get("enabled"):
        print("📚 Loading AI Search-optimized system prompt...")
        logger.info("Loading AI Search-optimized system prompt")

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
        return system_message

    print("📝 Loading hardcoded brand-specific system prompt...")
    logger.info("Loading hardcoded brand-specific system prompt")
    print("✅ Using hardcoded Vodafone inbound prompt")
    logger.info("Using hardcoded Vodafone inbound prompt")
    return inbound_prompt


def get_agent_phone_number() -> str:
    """
    Get the agent phone number for human handover.

    Returns:
        Agent phone number (defaults to +97450579433 if not configured)
    """
    return os.environ.get("AGENT_PHONE_NUMBER", "+97450579433")


# =====================================================================
#  T O O L   R E G I S T R A T I O N
# =====================================================================
def register_tools(rtmt, search_config: Optional[Dict[str, Any]], acs_caller) -> None:
    """
    Register all AI function tools with the RTMiddleTier instance.

    Args:
        rtmt: RTMiddleTier instance
        search_config: Azure AI Search configuration (None if disabled)
        acs_caller: AcsCaller instance for phone operations
    """
    from backend.tools.rag.ai_search import report_grounding_tool, search_tool
    from backend.tools.supportticket.support_ticket import support_ticket_tool
    from backend.tools.human_handover import human_handover_tool

    # Register Azure AI Search tools if enabled
    if search_config and search_config.get("enabled"):
        print("🔍 Registering Azure AI Search tools...")
        logger.info("Registering Azure AI Search tools")
        rtmt.tools["search"] = search_tool(
            search_config["client"], search_config["semantic_config"])
        rtmt.tools["report_grounding"] = report_grounding_tool(
            search_config["client"])
        print("✅ Registered 'search' and 'report_grounding' tools")
        logger.info("Registered 'search' and 'report_grounding' tools")
    else:
        print("📝 Skipping Azure AI Search tools (disabled or not configured)")
        logger.info("Skipping Azure AI Search tools")

    # Always register support ticket tool
    rtmt.tools["create_support_ticket"] = support_ticket_tool()
    print("✅ Registered 'create_support_ticket' tool")
    logger.info("Registered 'create_support_ticket' tool")

    # Human handover tool - only add if agent phone number is configured
    agent_phone = get_agent_phone_number()
    print(f"HANDOVER: Agent phone configured as: {agent_phone}")
    logger.info(f"HANDOVER: Agent phone configured as: {agent_phone}")

    if agent_phone and acs_caller:
        try:
            handover_tool_instance = human_handover_tool(acs_caller)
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


def print_configuration_summary(rtmt, search_config: Optional[Dict[str, Any]]):
    """
    Print a summary of the RTMiddleTier configuration.

    Args:
        rtmt: RTMiddleTier instance
        search_config: Azure AI Search configuration (None if disabled)
    """
    tool_names = list(rtmt.tools.keys())
    agent_phone = get_agent_phone_number()

    print("\n" + "="*60)
    print("🚀 RTMiddleTier Configuration Summary")
    print("="*60)
    print(
        f"📝 Azure AI Search:        {'ENABLED ✅' if search_config and search_config.get('enabled') else 'DISABLED ❌'}")
    if search_config and search_config.get("enabled"):
        print(f"   └─ Index:               {search_config.get('index')}")
        print(
            f"   └─ Semantic Config:     {search_config.get('semantic_config', 'default')}")
    print(
        f"📞 Human Handover:         {'ENABLED ✅' if 'talk_to_human' in tool_names else 'DISABLED ❌'}")
    if 'talk_to_human' in tool_names:
        print(f"   └─ Agent Phone:         {agent_phone}")
    print(f"🛠️  Registered Tools:       {len(tool_names)}")
    print(f"   └─ {', '.join(tool_names)}")
    print(
        f"💬 System Message Mode:    {'AI Search' if search_config and search_config.get('enabled') else 'Hardcoded Prompts'}")
    print("="*60 + "\n")
    logger.info(
        f"RTMiddleTier initialized with {len(tool_names)} tools: {', '.join(tool_names)}")
    print(f"HANDOVER: Final tool registry: {list(rtmt.tools.keys())}")
    logger.info(f"HANDOVER: Final tool registry: {list(rtmt.tools.keys())}")
