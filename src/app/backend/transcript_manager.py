"""
Transcript Manager for Call Center Application

This module provides a modular, easy-to-disable transcript management system.
It handles:
- Storing conversation transcripts (rolling window)
- Broadcasting transcripts to web UI connections
- Managing active WebSocket connections for live transcript display

Supported Roles:
- "user" - The caller/customer (person calling in)
- "assistant" - The AI agent (automated assistant)
- "agent" - The human agent (during handover/escalation)
- "system" - System messages and notifications

To disable transcript feature:
- Set ENABLE_TRANSCRIPT=false in environment variables
- Or simply don't instantiate TranscriptManager in your application
"""

import asyncio
import logging
from typing import Optional, Set, Literal
from aiohttp import web

logger = logging.getLogger(__name__)

# Define supported speaker roles
SpeakerRole = Literal["user", "assistant", "agent", "system"]


class TranscriptManager:
    """
    Manages conversation transcripts and real-time broadcasting to web clients.

    Captures all participants in the conversation:
    - **user**: The caller/customer making the call
    - **assistant**: The AI agent responding to the customer
    - **agent**: The human agent (during handover/escalation)
    - **system**: System messages and notifications

    Features:
    - Stores rolling window of conversation history
    - Broadcasts transcripts to multiple connected web UI clients
    - Manages WebSocket connection lifecycle
    - Thread-safe operation with asyncio
    """

    def __init__(self, max_entries: int = 100, enabled: bool = True):
        """
        Initialize the TranscriptManager.

        Args:
            max_entries: Maximum number of transcript entries to keep (rolling window)
            enabled: Whether transcript feature is enabled
        """
        self.enabled = enabled
        self.max_entries = max_entries

        # Storage for conversation transcript
        self._transcript: list[dict] = []

        # Track all active web UI WebSocket connections for broadcasting
        self._active_ui_connections: Set[web.WebSocketResponse] = set()

        logger.info(
            f"TranscriptManager initialized - enabled={enabled}, max_entries={max_entries}")

    def is_enabled(self) -> bool:
        """Check if transcript feature is enabled."""
        return self.enabled

    def register_ui_connection(self, ws: web.WebSocketResponse):
        """
        Register a web UI WebSocket connection for transcript broadcasting.

        Args:
            ws: Web UI WebSocket connection
        """
        if not self.enabled:
            return

        self._active_ui_connections.add(ws)
        logger.info(
            f"Registered UI connection - total active: {len(self._active_ui_connections)}")

    def unregister_ui_connection(self, ws: web.WebSocketResponse):
        """
        Unregister a web UI WebSocket connection when it closes.

        Args:
            ws: Web UI WebSocket connection
        """
        if not self.enabled:
            return

        self._active_ui_connections.discard(ws)
        logger.info(
            f"Unregistered UI connection - total active: {len(self._active_ui_connections)}")

    def get_active_connection_count(self) -> int:
        """Get number of active UI connections."""
        return len(self._active_ui_connections) if self.enabled else 0

    def clear_transcript(self):
        """Clear all transcript entries."""
        if not self.enabled:
            return

        self._transcript.clear()
        logger.info("Transcript cleared")

    def get_transcript(self, max_entries: Optional[int] = None) -> list[dict]:
        """
        Get conversation transcript.

        Args:
            max_entries: Maximum number of recent entries to return (None = all)

        Returns:
            List of transcript entries (most recent last)
        """
        if not self.enabled or not self._transcript:
            return []

        if max_entries is None:
            return self._transcript.copy()

        return self._transcript[-max_entries:]

    def get_transcript_count(self) -> int:
        """Get number of entries in transcript."""
        return len(self._transcript) if self.enabled else 0

    async def add_entry(
        self,
        role: str,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Add an entry to the conversation transcript and broadcast to connected clients.

        Args:
            role: Speaker role (user, assistant, agent, system)
            text: Conversation text
            session_id: Optional session/call ID for tracking
            client_ws: Optional WebSocket connection for targeted send (web chat)
            caller_number: Phone number of caller (for phone calls)
        """
        if not self.enabled:
            return

        # Maintain rolling window
        if len(self._transcript) >= self.max_entries:
            self._transcript = self._transcript[-self.max_entries + 1:]

        # Add entry with timestamp
        entry = {
            "role": role,
            "text": text,
            "timestamp": asyncio.get_event_loop().time()
        }

        if session_id:
            entry["session_id"] = session_id

        if caller_number:
            entry["caller_number"] = caller_number

        self._transcript.append(entry)

        # Broadcast to clients (non-blocking)
        asyncio.create_task(
            self._broadcast_to_clients(role, text, session_id, client_ws, False, caller_number))

    # ═══════════════════════════════════════════════════════════════════════
    # HIGH-LEVEL SEMANTIC METHODS
    # ═══════════════════════════════════════════════════════════════════════
    # These methods provide clear, semantic interfaces for adding different
    # types of transcript entries. They make the code more readable and
    # self-documenting.
    # ═══════════════════════════════════════════════════════════════════════

    async def add_user_speech(
        self,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Add customer/caller speech to transcript.

        This is used for:
        - Phone call customer speech (captured from audio)
        - Web chat user messages

        Args:
            text: What the user/customer said
            session_id: Session or call ID
            client_ws: WebSocket connection for web chat (None for phone calls)
            caller_number: Phone number for phone calls
        """
        await self.add_entry("user", text, session_id, client_ws, caller_number)

    async def add_ai_speech(
        self,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Add AI assistant speech to transcript.

        This is used for:
        - AI responses during normal conversation
        - AI responses before human handover
        - AI responses after agent disconnects (AI resumption)

        Args:
            text: What the AI assistant said
            session_id: Session or call ID
            client_ws: WebSocket connection for web chat (None for phone calls)
            caller_number: Phone number for phone calls
        """
        await self.add_entry("assistant", text, session_id, client_ws, caller_number)

    async def add_agent_speech(
        self,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Add human agent speech to transcript.

        This is used for:
        - Capturing human agent speech during handover
        - Silent observer mode transcript capture
        - Agent responses in escalated calls

        Args:
            text: What the human agent said
            session_id: Session or call ID
            client_ws: WebSocket connection (usually None for phone)
            caller_number: Phone number for phone calls
        """
        await self.add_entry("agent", text, session_id, client_ws, caller_number)

    async def add_system_message(
        self,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Add system notification to transcript.

        This is used for:
        - Call transfer notifications
        - Connection status updates
        - Error messages
        - Agent handover notifications

        Args:
            text: System message text
            session_id: Session or call ID
            client_ws: WebSocket connection for web chat (None for phone calls)
            caller_number: Phone number for phone calls
        """
        await self.add_entry("system", text, session_id, client_ws, caller_number)

    async def _broadcast_to_clients(
        self,
        role: str,
        text: str,
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        is_typing: bool = False,
        caller_number: Optional[str] = None
    ):
        """
        Broadcast transcript update to connected client(s) via WebSocket.
        NON-BLOCKING: Called via asyncio.create_task to prevent blocking audio.

        For web chat: Sends to specific client_ws connection
        For phone calls: Broadcasts to ALL active UI connections

        Args:
            role: Speaker role (user, assistant, agent, system)
            text: Message text
            session_id: Session/call ID
            client_ws: Specific WebSocket for targeted send (None = broadcast to all)
            is_typing: Whether this is a typing indicator
            caller_number: Phone number of caller (for phone calls)
        """
        if not self.enabled:
            return

        try:
            message = {
                "type": "extension.transcript_update",
                "role": role,
                "text": text,
                "is_typing": is_typing,
                "timestamp": asyncio.get_event_loop().time()
            }

            if session_id:
                message["session_id"] = session_id

            if caller_number:
                message["caller_number"] = caller_number

            # Broadcast mode: Send to all active UI connections
            if client_ws is None and self._active_ui_connections:
                logger.info(
                    f"Broadcasting transcript to {len(self._active_ui_connections)} web clients")

                closed_connections = set()
                for ui_ws in list(self._active_ui_connections):
                    try:
                        if ui_ws.closed or ui_ws._closing:
                            closed_connections.add(ui_ws)
                            continue
                        await ui_ws.send_json(message)
                        logger.debug(
                            f"Sent transcript to web client: role={role}, session={session_id}")
                    except Exception as e:
                        logger.warning(
                            f"Failed to send transcript to web client: {e}")
                        closed_connections.add(ui_ws)

                # Clean up closed connections
                self._active_ui_connections -= closed_connections

            # Targeted mode: Send to specific client
            elif client_ws and not client_ws.closed and not client_ws._closing:
                await client_ws.send_json(message)
                logger.debug(
                    f"Sent transcript to specific client: role={role}, session={session_id}")
            else:
                logger.debug(
                    f"No clients connected - transcript stored but not displayed")

        except Exception as e:
            logger.error(f"Error broadcasting transcript: {e}")

    async def send_typing_indicator(
        self,
        role: str,
        text: str = "...",
        session_id: Optional[str] = None,
        client_ws: Optional[web.WebSocketResponse] = None,
        caller_number: Optional[str] = None
    ):
        """
        Send typing indicator to connected clients (not stored in transcript).

        Args:
            role: Speaker role showing typing indicator
            text: Typing indicator text (default: "...")
            session_id: Session/call ID
            client_ws: Specific WebSocket for targeted send (None = broadcast)
            caller_number: Phone number of caller (for phone calls)
        """
        if not self.enabled:
            return

        await self._broadcast_to_clients(
            role=role,
            text=text,
            session_id=session_id,
            client_ws=client_ws,
            is_typing=True,
            caller_number=caller_number
        )

    def get_recent_context(self, max_entries: int = 10) -> str:
        """
        Get recent transcript entries formatted as context text.
        Useful for AI resumption or context building.

        Args:
            max_entries: Maximum number of recent entries to include

        Returns:
            Formatted string with recent conversation
        """
        if not self.enabled or not self._transcript:
            return ""

        recent = self._transcript[-max_entries:]
        lines = []

        for entry in recent:
            role = entry["role"].upper()
            text = entry["text"]
            lines.append(f"{role}: {text}")

        return "\n".join(lines)

    def get_entries_by_role(self, role: str, max_entries: Optional[int] = None) -> list[dict]:
        """
        Get transcript entries filtered by speaker role.

        Args:
            role: Speaker role to filter by (user, assistant, agent, system)
            max_entries: Maximum number of entries to return (None = all)

        Returns:
            List of transcript entries for the specified role
        """
        if not self.enabled:
            return []

        filtered = [
            entry for entry in self._transcript if entry.get("role") == role]

        if max_entries is None:
            return filtered

        return filtered[-max_entries:]

    def get_participant_summary(self) -> dict[str, int]:
        """
        Get summary of participation by role.

        Returns:
            Dictionary with role counts: {"user": 10, "assistant": 15, "agent": 5}
        """
        if not self.enabled:
            return {}

        summary = {}
        for entry in self._transcript:
            role = entry.get("role", "unknown")
            summary[role] = summary.get(role, 0) + 1

        return summary

    def has_human_agent_participated(self) -> bool:
        """
        Check if a human agent has participated in the conversation.
        Useful for determining if handover occurred.

        Returns:
            True if human agent has spoken, False otherwise
        """
        if not self.enabled:
            return False

        return any(entry.get("role") == "agent" for entry in self._transcript)

    def get_conversation_summary(self) -> str:
        """
        Get a human-readable summary of the conversation.

        Returns:
            Formatted summary with participant statistics and recent messages
        """
        if not self.enabled or not self._transcript:
            return "No conversation recorded."

        summary_lines = []

        # Participant summary
        participants = self.get_participant_summary()
        summary_lines.append("=== Conversation Summary ===")
        summary_lines.append(f"Total Messages: {len(self._transcript)}")
        summary_lines.append(f"Participants:")

        role_names = {
            "user": "Customer/Caller",
            "assistant": "AI Agent",
            "agent": "Human Agent",
            "system": "System"
        }

        for role, count in participants.items():
            role_name = role_names.get(role, role.title())
            summary_lines.append(f"  - {role_name}: {count} messages")

        # Recent messages
        summary_lines.append("\n=== Recent Messages (Last 5) ===")
        recent = self._transcript[-5:]
        for entry in recent:
            role = entry.get("role", "unknown")
            role_name = role_names.get(role, role.title())
            text = entry.get("text", "")
            # Truncate long messages
            display_text = text[:100] + "..." if len(text) > 100 else text
            summary_lines.append(f"{role_name}: {display_text}")

        return "\n".join(summary_lines)

    def __repr__(self) -> str:
        return (
            f"TranscriptManager(enabled={self.enabled}, "
            f"entries={len(self._transcript)}, "
            f"connections={len(self._active_ui_connections)})"
        )
