"""
Human handover tool for transferring calls to human agents.
Integrates with the existing tool system and Real-Time API.
"""

import asyncio
import json
import os
import logging
from typing import Any, Dict, Optional

from .tools import Tool, ToolResult, ToolResultDirection

# Create logger for this module
logger = logging.getLogger("human_handover")
logger.setLevel(logging.INFO)

# Global reference to ACS caller - will be set during tool creation
_acs_caller = None


# --------------------------------------------------------------------- #
# 1. OpenAI function-calling schema                                     #
# --------------------------------------------------------------------- #
_human_handover_schema: Dict[str, Any] = {
    "type": "function",
    "name": "talk_to_human",
    "description": (
        "Transfer the customer to a human agent when they request to speak "
        "with a person or when the assistant cannot help further"
    ),
    "parameters": {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False
    }
}


# --------------------------------------------------------------------- #
# 2. Tool target                                                        #
# --------------------------------------------------------------------- #
async def _talk_to_human_tool(args: Dict[str, Any]) -> ToolResult:
    """
    Transfer the customer to a human agent.

    This function:
    1. Plays a handover TTS message
    2. Initiates the call transfer to configured agent phone number
    3. Returns success/failure status

    Args:
        args: Empty dict (no parameters required)

    Returns:
        ToolResult: Result indicating transfer initiation status
    """
    print("HANDOVER_TOOL: talk_to_human tool called")
    logger.info("HANDOVER_TOOL: talk_to_human tool called")
    print(f"HANDOVER_TOOL: args received: {args}")
    logger.info(f"HANDOVER_TOOL: args received: {args}")

    try:
        # Check if ACS caller is available
        if not _acs_caller:
            error_msg = "ACS caller not available for transfer"
            print(f"HANDOVER_TOOL: ERROR - {error_msg}")
            logger.error(f"HANDOVER_TOOL: ERROR - {error_msg}")
            return ToolResult(
                text=json.dumps({
                    "success": False,
                    "error": "Call transfer service not available"
                }),
                destination=ToolResultDirection.TO_SERVER
            )

        # Get current call connection ID from RTMT (via global access)
        # We'll access this through the global ACS caller which should have access to rtmt
        call_connection_id = None
        rtmt_instance = None
        if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
            rtmt_instance = _acs_caller._rtmt_instance
            call_connection_id = rtmt_instance.current_call_connection_id

        # Fallback: try to get it from the environment variable if set by call handlers
        if not call_connection_id:
            call_connection_id = os.getenv("CURRENT_CALL_CONNECTION_ID")

        print(f"\n{'='*80}")
        print(f"HANDOVER_TOOL: [DEBUG] Transfer Initiated from Tool")
        print(f"{'='*80}")
        print(
            f"HANDOVER_TOOL: [DEBUG] Call connection ID from RTMT: {call_connection_id}")
        print(
            f"HANDOVER_TOOL: [DEBUG] RTMT Instance: {type(rtmt_instance).__name__ if rtmt_instance else 'None'}")

        if rtmt_instance and hasattr(rtmt_instance, 'current_call_connection_id'):
            rtmt_call_id = rtmt_instance.current_call_connection_id
            print(
                f"HANDOVER_TOOL: [DEBUG] RTMT current_call_connection_id: {rtmt_call_id}")
            if rtmt_call_id != call_connection_id:
                print(
                    f"HANDOVER_TOOL: [WARNING] Call ID mismatch between param and RTMT!")

        print(f"{'='*80}\n")
        logger.info(
            f"HANDOVER_TOOL: Call connection ID from RTMT: {call_connection_id}")

        if not call_connection_id:
            error_msg = "No active call connection found for transfer"
            print(f"HANDOVER_TOOL: ERROR - {error_msg}")
            logger.error(f"HANDOVER_TOOL: ERROR - {error_msg}")
            return ToolResult(
                text=json.dumps({
                    "success": False,
                    "error": "No active call found to transfer"
                }),
                destination=ToolResultDirection.TO_SERVER
            )

        # Check if this call has already been transferred (prevent duplicate transfers)
        if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
            rtmt = _acs_caller._rtmt_instance
            if hasattr(rtmt, '_transferred_calls') and call_connection_id in rtmt._transferred_calls:
                error_msg = f"Call {call_connection_id} has already been transferred"
                print(f"HANDOVER_TOOL: WARNING - {error_msg}")
                logger.warning(f"HANDOVER_TOOL: WARNING - {error_msg}")
                return ToolResult(
                    text=json.dumps({
                        "success": False,
                        "error": "Call transfer already in progress",
                        "message": "Your call is already being transferred to an agent. Please stay on the line."
                    }),
                    destination=ToolResultDirection.TO_SERVER
                )

        # Additional validation: check if call connection ID looks valid
        if not call_connection_id or len(call_connection_id) < 10:
            error_msg = f"Invalid call connection ID: {call_connection_id}"
            print(f"HANDOVER_TOOL: ERROR - {error_msg}")
            logger.error(f"HANDOVER_TOOL: ERROR - {error_msg}")
            return ToolResult(
                text=json.dumps({
                    "success": False,
                    "error": "Invalid call connection ID for transfer"
                }),
                destination=ToolResultDirection.TO_SERVER
            )

        # Check if this call was already transferred by looking for transfer tracking
        if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
            rtmt = _acs_caller._rtmt_instance
            # Check if we have a transfer tracking mechanism
            if hasattr(rtmt, '_transferred_calls'):
                if call_connection_id in rtmt._transferred_calls:
                    error_msg = f"Call {call_connection_id} transfer is already in progress"
                    print(f"HANDOVER_TOOL: WARNING - {error_msg}")
                    logger.warning(f"HANDOVER_TOOL: WARNING - {error_msg}")
                    return ToolResult(
                        text=json.dumps({
                            "success": False,
                            "error": "A transfer is already in progress for this call. Please wait."
                        }),
                        destination=ToolResultDirection.TO_SERVER
                    )
            else:
                # Initialize transfer tracking
                rtmt._transferred_calls = set()

        # Get agent phone number from environment
        agent_phone_number = os.getenv("AGENT_PHONE_NUMBER", "+97450579433")
        print(
            f"HANDOVER_TOOL: Agent phone number from env: {agent_phone_number}")
        logger.info(
            f"HANDOVER_TOOL: Agent phone number from env: {agent_phone_number}")
        print(
            f"HANDOVER_TOOL: Current call connection ID: {call_connection_id}")
        logger.info(
            f"HANDOVER_TOOL: Current call connection ID: {call_connection_id}")

        if not agent_phone_number:
            error_msg = "No agent phone number configured for transfer"
            print(f"HANDOVER_TOOL: ERROR - {error_msg}")
            logger.error(f"HANDOVER_TOOL: ERROR - {error_msg}")
            return ToolResult(
                text=json.dumps({
                    "success": False,
                    "error": "No agent phone number configured for transfer"
                }),
                destination=ToolResultDirection.TO_SERVER
            )

        # Generate handover message
        handover_message = "I'll connect you to a human agent who can better assist you. Please stay on the line."
        print(f"HANDOVER_TOOL: Playing handover message: {handover_message}")
        logger.info(
            f"HANDOVER_TOOL: Playing handover message: {handover_message}")

        # TODO: TTS functionality temporarily disabled to simplify transfer testing
        # Play the handover message
        # try:
        #     await _acs_caller.play_message(call_connection_id, handover_message, "HandoverMessage")
        #     print("HANDOVER_TOOL: Handover message played successfully")
        #     logger.info("HANDOVER_TOOL: Handover message played successfully")
        # except Exception as e:
        #     print(f"HANDOVER_TOOL: Warning - Failed to play handover message: {e}")
        #     logger.warning(f"HANDOVER_TOOL: Warning - Failed to play handover message: {e}")
        #     # Continue with transfer even if message playing fails

        # Skip TTS delay for now - proceed directly to transfer
        print("HANDOVER_TOOL: Skipping TTS playback - proceeding directly to transfer")
        logger.info(
            "HANDOVER_TOOL: Skipping TTS playback - proceeding directly to transfer")

        # Mark this call as being transferred BEFORE initiating transfer to prevent duplicates
        if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
            rtmt = _acs_caller._rtmt_instance
            if not hasattr(rtmt, '_transferred_calls'):
                rtmt._transferred_calls = set()
            rtmt._transferred_calls.add(call_connection_id)
            print(
                f"HANDOVER_TOOL: Marked call {call_connection_id} as being transferred")
            logger.info(
                f"HANDOVER_TOOL: Marked call {call_connection_id} as being transferred")

        # Perform the actual call transfer with improved strategy
        print(
            f"HANDOVER_TOOL: Initiating transfer to agent: {agent_phone_number}")
        logger.info(
            f"HANDOVER_TOOL: Initiating transfer to agent: {agent_phone_number}")

        # Try warm transfer first for better reliability with busy agents
        # If that fails, fallback to blind transfer
        transfer_result = await _acs_caller.transfer_call_to_participant(
            call_connection_id,
            agent_phone_number,
            use_warm_transfer=True  # Start with warm transfer for better error handling
        )

        print(f"HANDOVER_TOOL: Transfer result: {transfer_result}")
        logger.info(f"HANDOVER_TOOL: Transfer result: {transfer_result}")
        logger.info(f"HANDOVER_TOOL: Transfer result: {transfer_result}")

        if transfer_result.get("success", False):
            # ═══════════════════════════════════════════════════════════════════════
            # ENABLE SILENT OBSERVER MODE after successful transfer
            # ═══════════════════════════════════════════════════════════════════════
            # When transfer succeeds, we activate AI silent observer mode.
            # This means:
            # - AI continues listening to the conversation
            # - AI audio output is filtered (customer doesn't hear AI)
            # - Conversation transcript is captured for context
            # - AI can resume if human agent disconnects
            #
            # This provides:
            # - Redundancy: If agent disconnects, AI takes over
            # - Context preservation: AI understands what was discussed
            # - Seamless experience: No awkward gaps in service
            # ═══════════════════════════════════════════════════════════════════════

            # Mark this call as transferred to prevent duplicate transfers
            if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
                rtmt = _acs_caller._rtmt_instance
                if not hasattr(rtmt, '_transferred_calls'):
                    rtmt._transferred_calls = set()
                rtmt._transferred_calls.add(call_connection_id)
                print(
                    f"HANDOVER_TOOL: Marked call {call_connection_id} as transferred")
                logger.info(
                    f"HANDOVER_TOOL: Marked call {call_connection_id} as transferred")

                # Enable silent observer mode - AI will monitor conversation but not speak
                # This allows AI to build context and resume if human agent disconnects
                print(
                    f"HANDOVER_TOOL: Enabling AI silent observer mode for call {call_connection_id}")
                logger.info(
                    f"HANDOVER_TOOL: Enabling AI silent observer mode for call {call_connection_id}")
                rtmt.enable_silent_observer_mode()
                print(
                    f"HANDOVER_TOOL: Silent observer mode enabled - AI monitoring conversation")
                logger.info(
                    f"HANDOVER_TOOL: Silent observer mode enabled - AI monitoring conversation")

            success_result = {
                "success": True,
                "message": "Transfer to human agent initiated successfully. Please stay on the line.",
                "agent_number": agent_phone_number,
                "call_connection_id": call_connection_id
            }
            return ToolResult(
                text=json.dumps(success_result),
                destination=ToolResultDirection.TO_SERVER
            )
        else:
            error_msg = transfer_result.get("error", "Unknown transfer error")
            print(f"HANDOVER_TOOL: Transfer failed: {error_msg}")
            logger.error(f"HANDOVER_TOOL: Transfer failed: {error_msg}")

            # Provide specific error messages based on common failure scenarios
            if "560486" in str(error_msg):
                user_message = "Our agent is currently on another call. Let me try a different approach to connect you."
            elif "560503" in str(error_msg):
                user_message = "I'm sorry, our agent line is currently unavailable. Please try calling back later or leave a message."
            elif "560504" in str(error_msg) or "560505" in str(error_msg):
                user_message = "I'm experiencing a technical issue connecting you to an agent. Please try again in a moment."
            elif "10129" in str(error_msg):
                user_message = "I'm experiencing a technical issue with the transfer system. Please try again in a moment."
            else:
                user_message = "I'm sorry, I'm unable to transfer you to an agent right now. Please try calling back later."

            # Clear the transfer state since the transfer failed
            if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
                rtmt = _acs_caller._rtmt_instance
                if hasattr(rtmt, '_transferred_calls') and call_connection_id in rtmt._transferred_calls:
                    rtmt._transferred_calls.remove(call_connection_id)
                    print(
                        f"HANDOVER_TOOL: Cleared transfer state for failed call {call_connection_id}")
                    logger.info(
                        f"HANDOVER_TOOL: Cleared transfer state for failed call {call_connection_id}")

            return ToolResult(
                text=json.dumps({
                    "success": False,
                    "error": user_message
                }),
                destination=ToolResultDirection.TO_SERVER
            )

    except Exception as e:
        error_msg = f"Error during human handover: {e}"
        print(f"HANDOVER_TOOL: ERROR - {error_msg}")
        logger.error(f"HANDOVER_TOOL: ERROR - {error_msg}")
        import traceback
        print(f"HANDOVER_TOOL: Traceback: {traceback.format_exc()}")
        logger.error(f"HANDOVER_TOOL: Traceback: {traceback.format_exc()}")

        # Clear the transfer state if an exception occurred
        try:
            if hasattr(_acs_caller, '_rtmt_instance') and _acs_caller._rtmt_instance:
                rtmt = _acs_caller._rtmt_instance
                if hasattr(rtmt, '_transferred_calls'):
                    call_connection_id = rtmt.current_call_connection_id
                    if call_connection_id and call_connection_id in rtmt._transferred_calls:
                        rtmt._transferred_calls.remove(call_connection_id)
                        print(
                            f"HANDOVER_TOOL: Cleared transfer state for exception call {call_connection_id}")
                        logger.info(
                            f"HANDOVER_TOOL: Cleared transfer state for exception call {call_connection_id}")
        except Exception as cleanup_error:
            print(f"HANDOVER_TOOL: Error during cleanup: {cleanup_error}")
            logger.error(
                f"HANDOVER_TOOL: Error during cleanup: {cleanup_error}")

        return ToolResult(
            text=json.dumps({
                "success": False,
                "error": "I'm sorry, I'm unable to transfer you to an agent right now. Please try calling back later."
            }),
            destination=ToolResultDirection.TO_SERVER
        )


# --------------------------------------------------------------------- #
# 3. Factory                                                            #
# --------------------------------------------------------------------- #
def human_handover_tool(acs_caller=None) -> Tool:
    """
    Register with:
        rtmt.tools["talk_to_human"] = human_handover_tool(caller)

    Args:
        acs_caller: AcsCaller instance for performing actual transfers
    """
    global _acs_caller
    _acs_caller = acs_caller

    print("HANDOVER_FACTORY: Creating human handover tool instance")
    logger.info("HANDOVER_FACTORY: Creating human handover tool instance")
    print(f"HANDOVER_FACTORY: ACS caller provided: {acs_caller is not None}")
    logger.info(
        f"HANDOVER_FACTORY: ACS caller provided: {acs_caller is not None}")

    tool_instance = Tool(schema=_human_handover_schema,
                         target=_talk_to_human_tool)

    print(
        f"HANDOVER_FACTORY: Tool instance created successfully: {type(tool_instance)}")
    logger.info(
        f"HANDOVER_FACTORY: Tool instance created successfully: {type(tool_instance)}")
    print(f"HANDOVER_FACTORY: Tool schema: {_human_handover_schema}")
    logger.info(f"HANDOVER_FACTORY: Tool schema: {_human_handover_schema}")

    return tool_instance
