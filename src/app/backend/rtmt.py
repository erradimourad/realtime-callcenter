import aiohttp
import asyncio
import json
import logging
import os
from typing import Any, Optional
from aiohttp import ClientWebSocketResponse, web
from azure.identity import DefaultAzureCredential, AzureDeveloperCliCredential, get_bearer_token_provider
from azure.core.credentials import AzureKeyCredential
from backend.tools.tools import RTToolCall, Tool, ToolResultDirection
from backend.helpers import transform_acs_to_openai_format, transform_openai_to_acs_format
from backend.transcript_manager import TranscriptManager

# Create logger for RTMT
logger = logging.getLogger("rtmt")
logger.setLevel(logging.INFO)


class RTMiddleTier:
    endpoint: str
    deployment: str
    key: Optional[str] = None
    selected_voice: str = "alloy"

    # Tools are server-side only for now, though the case could be made for client-side tools
    # in addition to server-side tools that are invisible to the client
    tools: dict[str, Tool] = {}

    # Server-enforced configuration, if set, these will override the client's configuration
    # Typically at least the model name and system message will be set by the server
    model: Optional[str] = None
    system_message: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    disable_audio: Optional[bool] = None

    # ACS integration
    acs_caller: Optional[Any] = None  # AcsCaller instance
    # Track current active call - use private variable with property for logging
    _current_call_connection_id: Optional[str] = None
    # Phone number of current caller
    _current_caller_number: Optional[str] = None

    @property
    def current_call_connection_id(self) -> Optional[str]:
        """Get the current call connection ID."""
        return self._current_call_connection_id

    @current_call_connection_id.setter
    def current_call_connection_id(self, value: Optional[str]):
        """Set the current call connection ID with logging."""
        import traceback
        print(f"\n{'='*80}")
        print(f"RTMT_CALL_ID: [DEBUG] Call Connection ID Change")
        print(f"{'='*80}")
        print(
            f"RTMT_CALL_ID: [DEBUG] Old Value: {self._current_call_connection_id}")
        print(f"RTMT_CALL_ID: [DEBUG] New Value: {value}")
        print(f"RTMT_CALL_ID: [DEBUG] Set from:")
        # Show last 3 stack frames
        for line in traceback.format_stack()[-4:-1]:
            print(f"  {line.strip()}")
        print(f"{'='*80}\n")
        self._current_call_connection_id = value

    @property
    def current_caller_number(self) -> Optional[str]:
        """Get the current caller's phone number."""
        return self._current_caller_number

    @current_caller_number.setter
    def current_caller_number(self, value: Optional[str]):
        """Set the current caller's phone number."""
        print(f"RTMT_CALLER: Setting caller number: {value}")
        self._current_caller_number = value

    max_tokens: Optional[int] = None
    disable_audio: Optional[bool] = None

    # Human handover and AI resumption
    is_silent_observer: bool = False  # When True, AI monitors but doesn't speak
    # When True, AI can resume if human disconnects
    can_resume_conversation: bool = False
    human_agent_connected: bool = False  # Tracks if human agent is currently in call

    # Transcript Manager - handles all transcript storage and broadcasting
    transcript_manager: Optional[TranscriptManager] = None

    # Flag to trigger resumption in forward_messages loop
    _resumption_requested: bool = False

    _tools_pending: dict[str, RTToolCall] = {}
    _token_provider = None

    def __init__(self, endpoint: str, deployment: str, credentials: AzureKeyCredential | AzureDeveloperCliCredential | DefaultAzureCredential):
        self.endpoint = endpoint
        self.deployment = deployment
        if isinstance(credentials, AzureKeyCredential):
            self.key = credentials.key
        else:
            self._token_provider = get_bearer_token_provider(
                credentials, "https://cognitiveservices.azure.com/.default")
            # Warm up during startup so we have a token cached when the first request arrives
            self._token_provider()

        # Initialize Transcript Manager (can be disabled via environment variable)
        enable_transcript = os.getenv(
            "ENABLE_TRANSCRIPT", "true").lower() == "true"
        self.transcript_manager = TranscriptManager(
            max_entries=100,
            enabled=enable_transcript
        )
        logger.info(
            f"Transcript feature: {'enabled' if enable_transcript else 'disabled'}")

    # ------------------------------------------------------------------ #
    # Human Handover and AI Resumption Control
    # ------------------------------------------------------------------ #

    def enable_silent_observer_mode(self):
        """
        Enable silent observer mode after successful human handover.
        In this mode:
        - AI continues listening to conversation and building transcript
        - AI audio output is filtered (not sent to client)
        - AI can resume conversation if human agent disconnects
        """
        print("RTMT: Enabling silent observer mode - AI will monitor conversation silently")
        logger.info(
            "RTMT: Enabling silent observer mode - AI will monitor conversation silently")

        self.is_silent_observer = True
        self.can_resume_conversation = True
        self.human_agent_connected = True
        self._resumption_requested = False  # Reset flag

        # Clear any pending AI responses since we're going silent
        self._tools_pending.clear()

        print(
            f"RTMT: Silent observer mode enabled - can_resume={self.can_resume_conversation}")
        logger.info(
            f"RTMT: Silent observer mode enabled - can_resume={self.can_resume_conversation}")

    def request_ai_resumption(self):
        """
        Request AI to resume conversation (called from event handler when human disconnects).
        This sets a flag that will be checked in the forward_messages loop.
        """
        if not self.can_resume_conversation:
            print("RTMT: Resumption requested but not allowed")
            logger.warning("RTMT: Resumption requested but not allowed")
            return

        print("RTMT: AI resumption requested - will resume in forward_messages loop")
        logger.info(
            "RTMT: AI resumption requested - will resume in forward_messages loop")

        self._resumption_requested = True
        self.human_agent_connected = False

    def register_ui_connection(self, ws: web.WebSocketResponse):
        """
        Register a web UI WebSocket connection for transcript broadcasting.
        This allows phone call transcripts to be displayed on web pages.

        Args:
            ws: Web UI WebSocket connection
        """
        if self.transcript_manager:
            self.transcript_manager.register_ui_connection(ws)

    def unregister_ui_connection(self, ws: web.WebSocketResponse):
        """
        Unregister a web UI WebSocket connection when it closes.

        Args:
            ws: Web UI WebSocket connection
        """
        if self.transcript_manager:
            self.transcript_manager.unregister_ui_connection(ws)

    async def resume_ai_conversation(self, server_ws: ClientWebSocketResponse):
        """
        Resume AI conversation after human agent disconnects.
        The AI will:
        1. Review the transcript of human-customer conversation
        2. Generate a smooth transition message
        3. Continue assisting the customer

        Args:
            server_ws: OpenAI WebSocket connection to send resume command
        """
        if not self.can_resume_conversation:
            print("RTMT: Cannot resume - resumption not allowed")
            logger.warning("RTMT: Cannot resume - resumption not allowed")
            return

        print("RTMT: Resuming AI conversation after human agent disconnect")
        logger.info(
            "RTMT: Resuming AI conversation after human agent disconnect")

        # Disable silent observer mode
        self.is_silent_observer = False
        self.human_agent_connected = False

        # Prepare context message about the handover and resumption
        transcript_summary = self._get_transcript_summary()
        resumption_context = (
            f"IMPORTANT CONTEXT: You were temporarily in a human handover session. "
            f"The human agent has now disconnected, and you are resuming the conversation with the customer. "
            f"Recent conversation transcript:\n{transcript_summary}\n\n"
            f"Please acknowledge the transition smoothly and continue assisting the customer based on "
            f"what was discussed with the human agent. Be natural and empathetic about the handoff."
        )

        # Send context to OpenAI to help with smooth transition
        await server_ws.send_json({
            "type": "conversation.item.create",
            "item": {
                "type": "message",
                "role": "system",
                "content": [{
                    "type": "text",
                    "text": resumption_context
                }]
            }
        })

        # Trigger AI to respond and re-engage with customer
        await server_ws.send_json({
            "type": "response.create"
        })

        transcript_count = self.transcript_manager.get_transcript_count(
        ) if self.transcript_manager else 0
        print(
            f"RTMT: AI conversation resumed - transcript had {transcript_count} entries")
        logger.info(
            f"RTMT: AI conversation resumed - transcript had {transcript_count} entries")

    def _get_transcript_summary(self, max_entries: int = 10) -> str:
        """
        Get a summary of recent conversation transcript.

        Args:
            max_entries: Maximum number of recent entries to include

        Returns:
            Formatted transcript string
        """
        if not self.transcript_manager:
            return "Transcript feature disabled."

        return self.transcript_manager.get_recent_context(max_entries) or "No recent conversation."

    # ═══════════════════════════════════════════════════════════════════════
    # HIGH-LEVEL TRANSCRIPT METHODS
    # ═══════════════════════════════════════════════════════════════════════
    # These methods provide a clean, semantic interface for transcript operations.
    # They automatically include session_id and caller_number context.
    # All operations are safe no-ops if transcript feature is disabled.
    # ═══════════════════════════════════════════════════════════════════════

    async def add_user_transcript(self, text: str, client_ws: Optional[web.WebSocketResponse] = None):
        """
        Add customer/caller speech to transcript.

        Use this for:
        - Phone call customer speech (recognized from audio)
        - Web chat user messages

        Args:
            text: What the user/customer said
            client_ws: WebSocket connection for web chat (None for phone calls)
        """
        if not self.transcript_manager:
            return

        await self.transcript_manager.add_user_speech(
            text=text,
            session_id=self.current_call_connection_id,
            client_ws=client_ws,
            caller_number=self.current_caller_number
        )

    async def add_ai_transcript(self, text: str, client_ws: Optional[web.WebSocketResponse] = None):
        """
        Add AI assistant speech to transcript.

        Use this for:
        - AI responses during conversation
        - AI responses before handover
        - AI responses after agent disconnects (AI resumption)

        Args:
            text: What the AI assistant said
            client_ws: WebSocket connection for web chat (None for phone calls)
        """
        if not self.transcript_manager:
            return

        await self.transcript_manager.add_ai_speech(
            text=text,
            session_id=self.current_call_connection_id,
            client_ws=client_ws,
            caller_number=self.current_caller_number
        )

    async def add_agent_transcript(self, text: str, client_ws: Optional[web.WebSocketResponse] = None):
        """
        Add human agent speech to transcript.

        Use this for:
        - Capturing human agent speech during handover
        - Silent observer mode transcript capture
        - Agent responses in escalated calls

        Args:
            text: What the human agent said
            client_ws: WebSocket connection (usually None for phone)
        """
        if not self.transcript_manager:
            return

        await self.transcript_manager.add_agent_speech(
            text=text,
            session_id=self.current_call_connection_id,
            client_ws=client_ws,
            caller_number=self.current_caller_number
        )

    async def add_system_transcript(self, text: str, client_ws: Optional[web.WebSocketResponse] = None):
        """
        Add system notification to transcript.

        Use this for:
        - Call transfer notifications
        - Connection status updates
        - Error messages
        - Agent handover notifications

        Args:
            text: System message text
            client_ws: WebSocket connection for web chat (None for phone calls)
        """
        if not self.transcript_manager:
            return

        await self.transcript_manager.add_system_message(
            text=text,
            session_id=self.current_call_connection_id,
            client_ws=client_ws,
            caller_number=self.current_caller_number
        )

    async def _add_to_transcript(self, role: str, text: str, client_ws: Optional[web.WebSocketResponse] = None):
        """
        Add an entry to the conversation transcript and broadcast to connected clients.

        DEPRECATED: Use semantic methods instead:
        - add_user_transcript() for customer/caller speech
        - add_ai_transcript() for AI assistant speech
        - add_agent_transcript() for human agent speech
        - add_system_transcript() for system messages

        Kept for backward compatibility during refactoring.

        Args:
            role: Speaker role (user, assistant, agent, system)
            text: Conversation text
            client_ws: Optional WebSocket connection to send transcript update to client
        """
        if not self.transcript_manager:
            return

        session_id = self.current_call_connection_id if self.current_call_connection_id else None
        caller_number = self.current_caller_number if self.current_caller_number else None
        await self.transcript_manager.add_entry(role, text, session_id, client_ws, caller_number)

    # ═══════════════════════════════════════════════════════════════════════
    # SPEECH RECOGNITION EVENT PROCESSING
    # ═══════════════════════════════════════════════════════════════════════
    async def process_recognize_completed_event(self, event_data: dict) -> None:
        """
        Process speech recognition completed event from ACS.

        Captures human agent speech during silent observer mode for live transcript UI.
        When AI is in silent observer mode (human agent is handling the call):
        1. We receive speech recognition events from ACS
        2. We identify if the speaker is the agent (vs customer)
        3. We send agent transcript to connected web clients in real-time
        4. Transcript is stored and displayed in the live UI

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data.get("callConnectionId", "unknown")
        recognized_text = event_data.get("recognizedText", "")

        # Only process if in silent observer mode (human agent active)
        if self.is_silent_observer and self.human_agent_connected and recognized_text:
            print(
                f"AGENT_SPEECH: Captured agent text: {recognized_text[:100]}...")
            logger.info(
                f"AGENT_SPEECH: Captured agent speech - length: {len(recognized_text)}")

            # Add to transcript using semantic method for agent speech
            # This automatically broadcasts to all connected UI clients
            await self.add_agent_transcript(recognized_text, None)

            print(f"AGENT_SPEECH: Agent transcript stored and broadcast to UI clients")
            logger.info(
                f"AGENT_SPEECH: Agent transcript stored for call {call_id}")

    async def process_recognize_failed_event(self, event_data: dict) -> None:
        """
        Process speech recognition failed event from ACS.

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data.get("callConnectionId", "unknown")
        error_info = event_data.get("resultInformation", {})
        print(
            f"AGENT_SPEECH: Recognition failed for call {call_id}: {error_info}")
        logger.warning(
            f"AGENT_SPEECH: Speech recognition failed - {error_info}")

    async def _send_transcript_to_client(self, client_ws: Optional[web.WebSocketResponse], role: str, text: str, is_typing: bool = False):
        """
        Send transcript update to connected client(s) via WebSocket.
        NON-BLOCKING: This is called via asyncio.create_task to prevent blocking audio.

        Deprecated: This method now delegates to TranscriptManager.
        Kept for backward compatibility.

        Args:
            client_ws: WebSocket connection (web UI or ACS audio, can be None for phone calls)
            role: Speaker role (user, assistant, agent, system)
            text: Message text
            is_typing: True if this is a typing indicator, False for complete message
        """
        if not self.transcript_manager:
            return

        session_id = self.current_call_connection_id if self.current_call_connection_id else None

        if is_typing:
            await self.transcript_manager.send_typing_indicator(role, text, session_id, client_ws)
        else:
            await self.transcript_manager.add_entry(role, text, session_id, client_ws)

    async def _process_message_to_client(self, message: Any, client_ws: web.WebSocketResponse, server_ws: ClientWebSocketResponse, is_acs_audio_stream: bool):
        """
        Process messages from OpenAI Realtime API before sending to client.

        This method handles:
        1. Tool execution (function calls)
        2. Silent observer mode (filtering AI audio during human handover)
        3. Transcript capture for AI resumption context
        4. Message transformation (e.g., for Azure Communication Services)
        5. Message forwarding to client

        Args:
            message: Message from OpenAI Realtime API
            client_ws: WebSocket connection to client (customer)
            server_ws: WebSocket connection to OpenAI
            is_acs_audio_stream: True if client is phone call via ACS
        """
        # This method basically follows a 3-step process:
        # 1. Check if we need to react to the message (e.g. a function call needs to me made)
        # 2. Check if we need to transform the message to a different format (e.g. when we use Azure Communication Services)
        # 3. Send the transformed message to the client (Web App or Phone via ACS), if required

        if message is not None:
            # ═══════════════════════════════════════════════════════════════
            # TRANSCRIPT CAPTURE: Capture transcripts FIRST (before any filtering)
            # ═══════════════════════════════════════════════════════════════

            # Capture USER audio transcript (when Whisper completes transcription)
            if message["type"] == "conversation.item.input_audio_transcription.completed":
                transcript = message.get("transcript", "")
                print(
                    f"🎯 TRANSCRIPT_DEBUG: conversation.item.input_audio_transcription.completed received, transcript length: {len(transcript) if transcript else 0}")
                logger.info(
                    f"🎯 TRANSCRIPT_DEBUG: User audio transcription completed - transcript: {transcript[:50] if transcript else 'EMPTY'}...")
                if transcript:
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: Adding user transcript via add_user_transcript()")
                    # Use semantic method for customer speech
                    await self.add_user_transcript(transcript, None)
                else:
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: No transcript in input_audio_transcription.completed message!")

            # Capture ASSISTANT audio transcript responses (when using audio mode)
            # This happens BEFORE silent observer filtering so transcripts are always captured
            elif message["type"] == "response.audio_transcript.done":
                transcript = message.get("transcript", "")
                print(
                    f"🎯 TRANSCRIPT_DEBUG: response.audio_transcript.done received, transcript length: {len(transcript) if transcript else 0}")
                logger.info(
                    f"🎯 TRANSCRIPT_DEBUG: response.audio_transcript.done - transcript: {transcript[:50] if transcript else 'EMPTY'}...")
                if transcript:
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: Adding AI transcript via add_ai_transcript()")
                    # Use semantic method for AI speech
                    await self.add_ai_transcript(transcript, None)
                else:
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: No transcript in response.audio_transcript.done message!")

            # ═══════════════════════════════════════════════════════════════
            # SILENT OBSERVER MODE: Filter AI audio output but capture transcript
            # ═══════════════════════════════════════════════════════════════
            # When AI is in silent observer mode (during human agent conversation):
            # - AI continues listening and understanding the conversation
            # - AI's audio responses are filtered (not sent to customer)
            # - Transcript is captured for resumption context
            # - This allows seamless AI resumption if human agent disconnects
            if self.is_silent_observer and message["type"] in ["response.audio.delta", "response.audio_transcript.delta"]:
                # Capture transcript for context but don't send audio to client
                if message["type"] == "response.audio_transcript.delta":
                    delta_text = message.get("delta", "")
                    if delta_text:
                        # Accumulate transcript (will be added to storage on complete message)
                        if not hasattr(self, '_current_ai_transcript'):
                            self._current_ai_transcript = ""
                        self._current_ai_transcript += delta_text

                # Drop the audio message - AI is silent
                print(
                    f"RTMT: Silent observer mode - filtering {message['type']} message")
                logger.debug(
                    f"RTMT: Silent observer mode - filtering {message['type']} message")
                message = None

            # Capture complete AI transcripts for resumption context and broadcast to client
            elif message["type"] == "response.audio_transcript.done":
                transcript_text = message.get("transcript", "")
                if transcript_text:
                    # Use semantic method for AI speech (web chat context)
                    await self.add_ai_transcript(transcript_text, client_ws)

                # If in silent observer mode, also drop the done event
                if self.is_silent_observer:
                    message = None

            # Capture assistant text responses (from response.text.done)
            elif message["type"] == "response.text.done":
                text = message.get("text", "")
                print(
                    f"🎯 TRANSCRIPT_DEBUG: response.text.done received, text length: {len(text) if text else 0}")
                logger.info(
                    f"🎯 TRANSCRIPT_DEBUG: response.text.done - text: {text[:50] if text else 'EMPTY'}...")
                if text:
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: Adding AI transcript via add_ai_transcript()")
                    # Use semantic method for AI speech
                    await self.add_ai_transcript(text, None)
                else:
                    print(f"🎯 TRANSCRIPT_DEBUG: No text in response.text.done message!")

            # Capture user input transcripts and broadcast to client
            elif message["type"] == "conversation.item.created":
                print(f"🎯 TRANSCRIPT_DEBUG: conversation.item.created received")
                if "item" in message:
                    item = message["item"]
                    print(
                        f"🎯 TRANSCRIPT_DEBUG: item type={item.get('type')}, role={item.get('role')}")
                    # Capture user speech transcript
                    if item.get("type") == "message" and item.get("role") == "user":
                        content = item.get("content", [])
                        print(
                            f"🎯 TRANSCRIPT_DEBUG: User message content items: {len(content)}")
                        for content_item in content:
                            content_type = content_item.get("type")
                            print(
                                f"🎯 TRANSCRIPT_DEBUG: Content type: {content_type}")
                            # Handle both text and input_audio types (input_audio has transcript field)
                            if content_item.get("type") == "input_text" or content_item.get("type") == "text":
                                text = content_item.get("text", "")
                                if text:
                                    print(
                                        f"🎯 TRANSCRIPT_DEBUG: Adding user text via add_user_transcript(): {text[:30]}")
                                    # Use semantic method for user text
                                    await self.add_user_transcript(text, None)
                            elif content_item.get("type") == "input_audio":
                                # With input_audio_transcription enabled, this contains the transcript
                                transcript = content_item.get("transcript", "")
                                print(
                                    f"🎯 TRANSCRIPT_DEBUG: input_audio transcript: '{transcript[:50] if transcript else 'EMPTY'}'")
                                if transcript:
                                    print(
                                        f"🎯 TRANSCRIPT_DEBUG: Adding user audio transcript via add_user_transcript()")
                                    # Use semantic method for user audio
                                    await self.add_user_transcript(transcript, None)

            match message["type"] if message else None:
                case "session.created":
                    session = message["session"]
                    # Hide the instructions, tools and max tokens from clients, if we ever allow client-side
                    # tools, this will need updating
                    session["instructions"] = ""
                    session["tools"] = []
                    session["tool_choice"] = "none"
                    session["max_response_output_tokens"] = None

                case "session.updated":
                    # Prompt the model to take over the conversation and talk whenever a session was updated
                    # This is also the case, when the client connects for the first time
                    # This ensures, that the model starts the conversation the moment the client connects
                    await server_ws.send_json({
                        "type": "response.create"
                    })

                case "response.output_item.added":
                    if "item" in message and message["item"]["type"] == "function_call":
                        message = None

                case "conversation.item.created":
                    if "item" in message and message["item"]["type"] == "function_call":
                        item = message["item"]
                        if item["call_id"] not in self._tools_pending:
                            self._tools_pending[item["call_id"]] = RTToolCall(
                                item["call_id"], message["previous_item_id"])
                        message = None
                    elif "item" in message and message["item"]["type"] == "function_call_output":
                        message = None

                case "response.function_call_arguments.delta":
                    message = None

                case "response.function_call_arguments.done":
                    message = None

                case "response.output_item.done":
                    if "item" in message and message["item"]["type"] == "function_call":
                        item = message["item"]
                        print(
                            f"RTMT: Function call received - name: {item['name']}, call_id: {item['call_id']}")
                        logger.info(
                            f"RTMT: Function call received - name: {item['name']}, call_id: {item['call_id']}")

                        tool_call = self._tools_pending[message["item"]["call_id"]]

                        if item["name"] not in self.tools:
                            print(
                                f"RTMT: ERROR - Tool '{item['name']}' not found in registry")
                            logger.error(
                                f"RTMT: ERROR - Tool '{item['name']}' not found in registry")
                            print(
                                f"RTMT: Available tools: {list(self.tools.keys())}")
                            logger.error(
                                f"RTMT: Available tools: {list(self.tools.keys())}")
                            message = None
                            return

                        tool = self.tools[item["name"]]
                        args = item["arguments"]
                        print(
                            f"RTMT: Calling tool '{item['name']}' with args: {args}")
                        logger.info(
                            f"RTMT: Calling tool '{item['name']}' with args: {args}")

                        try:
                            result = await tool.target(json.loads(args))
                            print(
                                f"RTMT: Tool '{item['name']}' returned result: {result.to_text()[:200]}...")
                            logger.info(
                                f"RTMT: Tool '{item['name']}' returned result: {result.to_text()[:200]}...")
                        except Exception as e:
                            print(
                                f"RTMT: ERROR - Tool '{item['name']}' failed: {e}")
                            logger.error(
                                f"RTMT: ERROR - Tool '{item['name']}' failed: {e}")
                            import traceback
                            print(f"RTMT: Traceback: {traceback.format_exc()}")
                            logger.error(
                                f"RTMT: Traceback: {traceback.format_exc()}")
                            message = None
                            return

                        await server_ws.send_json({
                            "type": "conversation.item.create",
                            "item": {
                                "type": "function_call_output",
                                "call_id": item["call_id"],
                                "output": result.to_text() if result.destination == ToolResultDirection.TO_SERVER else ""
                            }
                        })

                        if result.destination == ToolResultDirection.TO_CLIENT:
                            # Only send extra messages to clients that are not ACS audio streams
                            if is_acs_audio_stream == False:
                                # TODO: this will break clients that don't know about this extra message, rewrite
                                # this to be a regular text message with a special marker of some sort
                                await client_ws.send_json({
                                    "type": "extension.middle_tier_tool_response",
                                    "previous_item_id": tool_call.previous_id,
                                    "tool_name": item["name"],
                                    "tool_result": result.to_text()
                                })
                        message = None

                case "response.done":
                    if len(self._tools_pending) > 0:
                        # Any chance tool calls could be interleaved across different outstanding responses?
                        self._tools_pending.clear()
                        await server_ws.send_json({
                            "type": "response.create"
                        })

                    if "response" in message:
                        replace = False
                        outputs = message["response"]["output"]
                        for output in reversed(outputs):
                            if output["type"] == "function_call":
                                outputs.remove(output)
                                replace = True
                        if replace:
                            # TODO: This is a hack to make the message a dict again. Find out, what 'replace' does
                            message = json.loads(json.dumps(message))

                # This happens when OpenAI detects, that the user starts speaking and won't continue to speak and send audio.
                # In this case, we don't want to send the unplayed audio buffer to the client anymore.
                # For the web app, we pass this message to the client, so it can clear the audio buffer.
                # For Azure Communication Services, we don't need to do anything here. The transform_openai_to_acs_format function
                # will handle this message and clear the audio buffer.
                case "input_audio_buffer.speech_started":
                    # TODO: Add Truncation
                    # if message["item_id"]:
                    #     await server_ws.send_json({
                    #         "type": "conversation.item.truncate",
                    #         "item_id": message['item_id'],
                    #         "audio_end_ms": ??? # Set this to let the model know, how much audio has been played (https://platform.openai.com/docs/api-reference/realtime-client-events/conversation/item/truncate)
                    #     })
                    pass

        # Transform the message to the Azure Communication Services format,
        # if it comes from the OpenAI realtime stream.
        if is_acs_audio_stream and message is not None:
            message = transform_openai_to_acs_format(message)

        if message is not None:
            await client_ws.send_str(json.dumps(message))

    async def _process_message_to_server(self, data: Any, ws: web.WebSocketResponse, server_ws: ClientWebSocketResponse, is_acs_audio_stream: bool):
        # If the message comes from the Azure Communication Services audio stream, transform it to the OpenAI Realtime API format first
        if (is_acs_audio_stream):
            data = transform_acs_to_openai_format(
                data, self.model, self.tools, self.system_message, self.temperature, self.max_tokens, self.disable_audio, self.selected_voice)

        if data is not None:
            match data["type"]:
                case "session.update":
                    session = data["session"]
                    session["voice"] = self.selected_voice
                    if self.system_message is not None:
                        session["instructions"] = self.system_message
                    if self.temperature is not None:
                        session["temperature"] = self.temperature
                    if self.max_tokens is not None:
                        session["max_response_output_tokens"] = self.max_tokens
                    if self.disable_audio is not None:
                        session["disable_audio"] = self.disable_audio

                    # Enable input audio transcription for real-time transcript display
                    session["input_audio_transcription"] = {
                        "model": "whisper-1"
                    }

                    session["tool_choice"] = "auto" if len(
                        self.tools) > 0 else "none"
                    session["tools"] = [
                        tool.schema for tool in self.tools.values()]
                    data["session"] = session

            await server_ws.send_str(json.dumps(data))

    async def forward_messages(self, ws: web.WebSocketResponse, is_acs_audio_stream: bool):
        async with aiohttp.ClientSession(base_url=self.endpoint) as session:
            params = {"api-version": "2024-10-01-preview",
                      "deployment": self.deployment}

            headers = {}
            if "x-ms-client-request-id" in ws.headers:
                headers["x-ms-client-request-id"] = ws.headers["x-ms-client-request-id"]

            # Setup authentication headers for the OpenAI Realtime API WebSocket connection
            if self.key is not None:
                headers = {"api-key": self.key}
            else:
                if self._token_provider is not None:
                    # NOTE: no async version of token provider, maybe refresh token on a timer?
                    headers = {
                        "Authorization": f"Bearer {self._token_provider()}"}
                else:
                    raise ValueError("No token provider available")

            # Connect to the OpenAI Realtime API WebSocket
            async with session.ws_connect("/openai/realtime", headers=headers, params=params) as target_ws:
                async def from_client_to_server():
                    # Messages from Azure Communication Services or the Web Frontend are forwarded to the OpenAI Realtime API
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            data = json.loads(msg.data)
                            await self._process_message_to_server(data, ws, target_ws, is_acs_audio_stream)
                        else:
                            print("Error: unexpected message type:", msg.type)

                async def from_server_to_client():
                    # Messages from the OpenAI Realtime API are forwarded to the Azure Communication Services or the Web Frontend
                    async for msg in target_ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            data = json.loads(msg.data)
                            await self._process_message_to_client(data, ws, target_ws, is_acs_audio_stream)
                        else:
                            print("Error: unexpected message type:", msg.type)

                async def check_for_resumption():
                    # Periodically check if AI resumption has been requested
                    # This allows event handlers to trigger AI resumption asynchronously
                    while True:
                        await asyncio.sleep(0.5)  # Check twice per second

                        if self._resumption_requested:
                            print(
                                "RTMT: Resumption flag detected - resuming AI conversation")
                            logger.info(
                                "RTMT: Resumption flag detected - resuming AI conversation")

                            # Clear the flag first to avoid multiple resumptions
                            self._resumption_requested = False

                            # Resume AI conversation
                            await self.resume_ai_conversation(target_ws)

                            print("RTMT: AI conversation resumed successfully")
                            logger.info(
                                "RTMT: AI conversation resumed successfully")

                try:
                    await asyncio.gather(
                        from_client_to_server(),
                        from_server_to_client(),
                        check_for_resumption()
                    )
                except ConnectionResetError:
                    # Ignore the errors resulting from the client disconnecting the socket
                    pass
