# backend/acs.py
"""
Async helper around Azure Communication Services Call Automation
for both inbound and outbound PSTN calls with bidirectional
WebSocket media streaming (pcm‑24 kHz, unmixed).
"""

import os
import re
import logging
import time
from datetime import datetime
from aiohttp import web
from azure.core.messaging import CloudEvent
from azure.eventgrid import EventGridEvent, SystemEventNames
from azure.communication.callautomation.aio import CallAutomationClient
from azure.communication.callautomation import (
    PhoneNumberIdentifier,
    MediaStreamingOptions,
    MediaStreamingTransportType,
    MediaStreamingContentType,
    MediaStreamingAudioChannelType,
    AudioFormat,
)

logger = logging.getLogger(__name__)


class AcsCaller:
    def __init__(self,
                 source_number: str,
                 acs_connection_string: str,
                 acs_callback_path: str,
                 acs_media_streaming_websocket_path: str):
        self.source_number = source_number
        self.acs_callback_path = acs_callback_path

        # one async client, reused for every call
        self._client = CallAutomationClient.from_connection_string(
            acs_connection_string)

        self._media_stream_cfg = MediaStreamingOptions(
            transport_url=acs_media_streaming_websocket_path,
            transport_type=MediaStreamingTransportType.WEBSOCKET,
            content_type=MediaStreamingContentType.AUDIO,
            audio_channel_type=MediaStreamingAudioChannelType.UNMIXED,  # ← like TS
            start_media_streaming=True,
            enable_bidirectional=True,
            audio_format=AudioFormat.PCM24_K_MONO,
        )

    # ------------------------------------------------------------------ #
    # Outbound
    # ------------------------------------------------------------------ #
    async def initiate_call(self, target_number: str) -> None:
        await self._client.create_call(
            target_participant=PhoneNumberIdentifier(target_number),
            callback_url=self.acs_callback_path,
            media_streaming=self._media_stream_cfg,
            source_caller_id_number=PhoneNumberIdentifier(self.source_number),
        )

    async def outbound_call_handler(self, request: web.Request) -> web.Response:
        print(f"\n🔴 OUTBOUND_CALL_HANDLER at /acs CALLED!")
        try:
            request_body = await request.json()
            print(f"ACS_EVENTS: Received {len(request_body)} call events")

            for ev in request_body:
                event = CloudEvent.from_dict(ev)
                if event.data is None:
                    continue

                call_id = event.data.get('callConnectionId', 'unknown')
                print(f"ACS_EVENTS: {event.type} → {call_id}")

                # Enhanced event handling with RTMT integration
                if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
                    rtmt = self._rtmt_instance

                    if event.type == "Microsoft.Communication.CallConnected":
                        print(
                            f"ACS_EVENTS: Call connected - updating RTMT call ID from {rtmt.current_call_connection_id} to {call_id}")
                        rtmt.current_call_connection_id = call_id

                    elif event.type == "Microsoft.Communication.CallDisconnected":
                        print(
                            f"ACS_EVENTS: Call disconnected - call ID: {call_id}, current RTMT ID: {rtmt.current_call_connection_id}")
                        # Clear the current call connection ID if this was the active call
                        if rtmt.current_call_connection_id == call_id:
                            rtmt.current_call_connection_id = None
                            print(f"ACS_EVENTS: Cleared RTMT current call ID")

                    elif event.type == "Microsoft.Communication.CallTransferFailed":
                        transfer_error = event.data.get(
                            "resultInformation", {})
                        error_code = transfer_error.get("subCode", "unknown")
                        print(
                            f"ACS_EVENTS: Call transfer failed - ID: {call_id}, Error: {transfer_error}, Current RTMT ID: {rtmt.current_call_connection_id}")

                        # Clear transfer state on failure to allow retries
                        if hasattr(rtmt, '_transferred_calls') and call_id in rtmt._transferred_calls:
                            rtmt._transferred_calls.remove(call_id)
                            print(
                                f"ACS_EVENTS: Cleared transfer state for failed call {call_id}")

                        # Log specific error codes for debugging and provide guidance
                        if error_code == 560486:
                            print(
                                f"ACS_EVENTS: Transfer failed - target number is BUSY (486#560486)")
                            print(
                                f"ACS_EVENTS: Recommendation: Try warm transfer or different agent number")
                        elif error_code == 560503:
                            print(
                                f"ACS_EVENTS: Transfer failed - target number may be unreachable or invalid")
                        elif error_code in [560504, 560505]:
                            print(
                                f"ACS_EVENTS: Transfer failed - network or service issue")
                        else:
                            print(
                                f"ACS_EVENTS: Transfer failed - unknown error code: {error_code}")

                    elif event.type == "Microsoft.Communication.AddParticipantSucceeded":
                        print(
                            f"ACS_EVENTS: Add participant succeeded - ID: {call_id}")
                        # In warm transfer, this means the agent joined successfully
                        # You could now remove the app from the call if desired

                    elif event.type == "Microsoft.Communication.AddParticipantFailed":
                        add_error = event.data.get("resultInformation", {})
                        error_code = add_error.get("subCode", "unknown")
                        print(
                            f"ACS_EVENTS: Add participant failed - ID: {call_id}, Error: {add_error}")

                        # For warm transfer failures, clear transfer state
                        if hasattr(rtmt, '_transferred_calls') and call_id in rtmt._transferred_calls:
                            rtmt._transferred_calls.remove(call_id)
                            print(
                                f"ACS_EVENTS: Cleared transfer state for failed add participant {call_id}")

                        # Log specific error codes
                        if error_code == 560486:
                            print(
                                f"ACS_EVENTS: Add participant failed - target number is BUSY")
                        elif error_code == 560503:
                            print(
                                f"ACS_EVENTS: Add participant failed - target number unreachable")
                        else:
                            print(
                                f"ACS_EVENTS: Add participant failed - error code: {error_code}")

                    elif event.type == "Microsoft.Communication.CallTransferAccepted":
                        print(
                            f"ACS_EVENTS: Call transfer accepted - ID: {call_id}, Current RTMT ID: {rtmt.current_call_connection_id}")
                        # After successful transfer, the call is handed off
                        print(
                            f"ACS_EVENTS: Transfer successful - call handed off, clearing RTMT call ID")
                        if rtmt.current_call_connection_id == call_id:
                            rtmt.current_call_connection_id = None
                            print(
                                f"ACS_EVENTS: Cleared RTMT call ID after successful transfer")
                else:
                    print(f"ACS_EVENTS: No RTMT instance available for call tracking")

            return web.Response(status=200)
        except Exception as exc:
            print(f"ACS_EVENTS: Error handling call events: {exc}")
            import traceback
            traceback.print_exc()
            return web.Response(text=str(exc), status=500)

    # ------------------------------------------------------------------ #
    # Inbound
    # ------------------------------------------------------------------ #
    async def handle_incoming_call(self, event_data: dict, callback_url: str) -> str:
        """
        Answers an incoming call and starts media streaming.
        Returns the callConnectionId so the caller can track it.
        Mirrors the logic in your TypeScript `answerCall` snippet.
        """
        result = await self._client.answer_call(
            incoming_call_context=event_data["incomingCallContext"],
            callback_url=callback_url,
            media_streaming=self._media_stream_cfg,     # ← essential
            # NO cognitiveServicesEndpoint here
        )
        call_id = result.call_connection_id
        print(f"Answered incoming call – connectionId: {call_id}")
        return call_id

    # ------------------------------------------------------------------ #
    # Call Transfer - Updated to handle both blind and warm transfer patterns
    # ------------------------------------------------------------------ #
    async def transfer_call_to_participant(self, call_connection_id: str, target_number: str, use_warm_transfer: bool = False) -> dict:
        """
        Transfer an active call to a human agent using either blind or warm transfer.

        Based on Microsoft docs and best practices:
        - Blind transfer: Fastest, removes app from call, shows original caller ID to agent
        - Warm transfer: Add agent first, then remove app (more reliable for busy agents)

        Args:
            call_connection_id: The ID of the active call to transfer
            target_number: The phone number of the agent to transfer to
            use_warm_transfer: If True, use warm transfer (add participant), if False use blind transfer

        Returns:
            dict: Transfer result with success status and details
        """
        try:
            print(f"\n{'='*80}")
            print(f"ACS_TRANSFER: [DEBUG] Transfer Request Initiated")
            print(f"{'='*80}")
            print(
                f"ACS_TRANSFER: [DEBUG] Call Connection ID: {call_connection_id}")
            print(f"ACS_TRANSFER: [DEBUG] Target Number: {target_number}")
            print(
                f"ACS_TRANSFER: [DEBUG] Transfer Type: {'WARM' if use_warm_transfer else 'BLIND'}")
            print(
                f"ACS_TRANSFER: [DEBUG] Timestamp: {datetime.now().isoformat()}")

            # Check if we have RTMT instance to verify call state
            if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
                rtmt_call_id = self._rtmt_instance.current_call_connection_id
                print(
                    f"ACS_TRANSFER: [DEBUG] RTMT Current Call ID: {rtmt_call_id}")
                if rtmt_call_id != call_connection_id:
                    print(
                        f"ACS_TRANSFER: [WARNING] Call ID mismatch! RTMT={rtmt_call_id}, Transfer={call_connection_id}")
                else:
                    print(
                        f"ACS_TRANSFER: [DEBUG] Call ID matches RTMT - call should be active")
            else:
                print(
                    f"ACS_TRANSFER: [WARNING] No RTMT instance available to verify call state")

            print(f"{'='*80}\n")

            # Validate and format the target phone number in E.164 format
            formatted_number = target_number
            try:
                import phonenumbers

                # Parse and validate the phone number
                parsed_number = phonenumbers.parse(target_number, None)
                if phonenumbers.is_valid_number(parsed_number):
                    # Format in E.164 (international format)
                    formatted_number = phonenumbers.format_number(
                        parsed_number, phonenumbers.PhoneNumberFormat.E164)
                    print(
                        f"ACS_TRANSFER: Phone number validated and formatted from {target_number} to {formatted_number}")
                else:
                    print(
                        f"ACS_TRANSFER: Warning - Phone number may be invalid: {target_number}, using as-is")

            except Exception as phone_error:
                print(
                    f"ACS_TRANSFER: Phone number validation warning: {phone_error}, using number as-is: {target_number}")
                formatted_number = target_number  # Use the original number if validation fails

            # Get the call connection
            print(f"\n{'='*80}")
            print(f"ACS_TRANSFER: [DEBUG] Retrieving Call Connection Object")
            print(f"{'='*80}")
            print(
                f"ACS_TRANSFER: [DEBUG] Using Client: {type(self._client).__name__}")
            print(
                f"ACS_TRANSFER: [DEBUG] Call Connection ID: {call_connection_id}")

            call_connection = self._client.get_call_connection(
                call_connection_id)

            print(
                f"ACS_TRANSFER: [DEBUG] Call Connection Retrieved: {type(call_connection).__name__}")
            print(
                f"ACS_TRANSFER: [DEBUG] Call Connection Object: {call_connection}")

            # Try to get call properties to verify call is still active
            try:
                print(
                    f"ACS_TRANSFER: [DEBUG] Attempting to get call properties...")
                call_properties = call_connection.get_call_properties()
                print(
                    f"ACS_TRANSFER: [DEBUG] ✓ Call Properties Retrieved Successfully")
                print(
                    f"ACS_TRANSFER: [DEBUG] Call State: {getattr(call_properties, 'call_connection_state', 'UNKNOWN')}")
                print(
                    f"ACS_TRANSFER: [DEBUG] Call Source: {getattr(call_properties, 'source', 'UNKNOWN')}")
                print(
                    f"ACS_TRANSFER: [DEBUG] Call Target: {getattr(call_properties, 'targets', 'UNKNOWN')}")
            except Exception as props_error:
                print(
                    f"ACS_TRANSFER: [ERROR] ✗ Failed to get call properties: {props_error}")
                print(
                    f"ACS_TRANSFER: [ERROR] This likely means the call is no longer active!")

            print(f"{'='*80}\n")

            if use_warm_transfer:
                # WARM TRANSFER: Add agent as participant first, then remove app
                return await self._warm_transfer(call_connection, call_connection_id, formatted_number)
            else:
                # BLIND TRANSFER: Direct transfer using official API
                return await self._blind_transfer(call_connection, call_connection_id, formatted_number)

        except Exception as e:
            print(f"ACS_TRANSFER: Transfer failed - {e}")
            import traceback
            print(f"ACS_TRANSFER: Traceback: {traceback.format_exc()}")

            return {
                "success": False,
                "error": str(e),
                "call_connection_id": call_connection_id,
                "target_number": target_number
            }

    async def _blind_transfer(self, call_connection, call_connection_id: str, formatted_number: str) -> dict:
        """
        Perform a blind transfer using the official transfer_call_to_participant API.
        This removes the app from the call once transfer completes.
        """
        print(f"\n{'='*80}")
        print(f"ACS_TRANSFER: [DEBUG] Executing BLIND Transfer")
        print(f"{'='*80}")
        print(
            f"ACS_TRANSFER: [DEBUG] Call Connection ID: {call_connection_id}")
        print(f"ACS_TRANSFER: [DEBUG] Target Number: {formatted_number}")
        print(
            f"ACS_TRANSFER: [DEBUG] Call Connection Object: {call_connection}")
        print(
            f"ACS_TRANSFER: [DEBUG] Operation Context: 'human_handover_blind'")
        print(
            f"ACS_TRANSFER: [DEBUG] About to call transfer_call_to_participant...")
        print(f"{'='*80}\n")

        try:
            # Get the ACS source phone number from environment
            acs_source_number = os.getenv("ACS_SOURCE_NUMBER")
            if not acs_source_number:
                raise ValueError(
                    "ACS_SOURCE_NUMBER environment variable is required for PSTN transfers")

            print(
                f"ACS_TRANSFER: [DEBUG] Source Caller ID: {acs_source_number}")

            # Use the official transfer API
            # Note: sourceCallerId parameter removed - it appears to be automatically derived from the call connection
            transfer_result = await call_connection.transfer_call_to_participant(
                target_participant=PhoneNumberIdentifier(formatted_number),
                operation_context="human_handover_blind"
            )

            print(f"\n{'='*80}")
            print(f"ACS_TRANSFER: [DEBUG] ✓ Blind Transfer Request Succeeded")
            print(f"{'='*80}")
            print(
                f"ACS_TRANSFER: [DEBUG] Transfer result type: {type(transfer_result).__name__}")
            print(f"ACS_TRANSFER: [DEBUG] Transfer result: {transfer_result}")
            print(f"{'='*80}\n")

        except Exception as transfer_error:
            print(f"\n{'='*80}")
            print(f"ACS_TRANSFER: [ERROR] ✗ Blind Transfer Request FAILED")
            print(f"{'='*80}")
            print(
                f"ACS_TRANSFER: [ERROR] Exception Type: {type(transfer_error).__name__}")
            print(f"ACS_TRANSFER: [ERROR] Exception Message: {transfer_error}")
            print(
                f"ACS_TRANSFER: [ERROR] Call Connection ID Used: {call_connection_id}")
            print(
                f"ACS_TRANSFER: [ERROR] Target Number Used: {formatted_number}")
            import traceback
            print(
                f"ACS_TRANSFER: [ERROR] Stack Trace:\n{traceback.format_exc()}")
            print(f"{'='*80}\n")
            raise  # Re-raise to be caught by outer handler

        # Extract operation context safely
        operation_context = None
        try:
            if hasattr(transfer_result, 'operation_context'):
                operation_context = transfer_result.operation_context
        except Exception as ctx_error:
            print(
                f"ACS_TRANSFER: Could not extract operation context: {ctx_error}")

        return {
            "success": True,
            "message": "Blind transfer initiated successfully",
            "call_connection_id": call_connection_id,
            "target_number": formatted_number,
            "transfer_type": "blind",
            "operation_context": operation_context
        }

    async def _warm_transfer(self, call_connection, call_connection_id: str, formatted_number: str) -> dict:
        """
        Perform a warm transfer by adding the agent as a participant first.
        This is more reliable when agents might be busy, as we can detect if they answer.
        """
        print(f"\n{'='*80}")
        print(f"ACS_TRANSFER: [DEBUG] Executing WARM Transfer")
        print(f"{'='*80}")
        print(
            f"ACS_TRANSFER: [DEBUG] Call Connection ID: {call_connection_id}")
        print(f"ACS_TRANSFER: [DEBUG] Target Number: {formatted_number}")
        print(f"ACS_TRANSFER: [DEBUG] Source Caller ID: {self.source_number}")
        print(
            f"ACS_TRANSFER: [DEBUG] Call Connection Object: {call_connection}")
        print(f"{'='*80}\n")

        try:
            # Add the agent as a participant to the call
            # This requires providing our ACS number as caller ID for PSTN participants
            caller_id = PhoneNumberIdentifier(self.source_number)
            agent_participant = PhoneNumberIdentifier(formatted_number)

            print(
                f"ACS_TRANSFER: [DEBUG] Creating PhoneNumberIdentifier objects...")
            print(f"ACS_TRANSFER: [DEBUG] Caller ID Object: {caller_id}")
            print(
                f"ACS_TRANSFER: [DEBUG] Agent Participant Object: {agent_participant}")
            print(
                f"ACS_TRANSFER: [DEBUG] Operation Context: 'human_handover_warm_add'")
            print(f"ACS_TRANSFER: [DEBUG] About to call add_participant...")

            add_result = await call_connection.add_participant(
                target_participant=agent_participant,
                source_caller_id_number=caller_id,
                operation_context="human_handover_warm_add"
            )

            print(f"\n{'='*80}")
            print(f"ACS_TRANSFER: [DEBUG] ✓ Add Participant Request Succeeded")
            print(f"{'='*80}")
            print(
                f"ACS_TRANSFER: [DEBUG] Add result type: {type(add_result).__name__}")
            print(f"ACS_TRANSFER: [DEBUG] Add result: {add_result}")
            print(f"{'='*80}\n")

            print(f"ACS_TRANSFER: Add participant result: {add_result}")

            # Note: In a full implementation, you would:
            # 1. Wait for AddParticipantSucceeded/Failed event
            # 2. If successful, optionally remove the app from the call
            # 3. If failed, inform the customer

            # For now, we'll return success and let the event handlers manage the flow
            return {
                "success": True,
                "message": "Warm transfer initiated - adding agent to call",
                "call_connection_id": call_connection_id,
                "target_number": formatted_number,
                "transfer_type": "warm",
                "add_participant_result": str(add_result)
            }

        except Exception as e:
            print(f"\n{'='*80}")
            print(
                f"ACS_TRANSFER: [ERROR] ✗ Warm Transfer (Add Participant) FAILED")
            print(f"{'='*80}")
            print(f"ACS_TRANSFER: [ERROR] Exception Type: {type(e).__name__}")
            print(f"ACS_TRANSFER: [ERROR] Exception Message: {e}")
            print(
                f"ACS_TRANSFER: [ERROR] Call Connection ID Used: {call_connection_id}")
            print(
                f"ACS_TRANSFER: [ERROR] Target Number Used: {formatted_number}")
            print(
                f"ACS_TRANSFER: [ERROR] Source Caller ID: {self.source_number}")
            import traceback
            print(
                f"ACS_TRANSFER: [ERROR] Stack Trace:\n{traceback.format_exc()}")
            print(f"{'='*80}\n")

            # Fallback to blind transfer if warm transfer fails
            print(f"ACS_TRANSFER: [INFO] Falling back to blind transfer")
            return await self._blind_transfer(call_connection, call_connection_id, formatted_number)

    async def play_message(self, call_connection_id: str, message: str, context: str = "") -> None:
        """
        Play a TTS message to the call participant.

        Args:
            call_connection_id: The ID of the active call
            message: The message to play
            context: Optional context for logging
        """
        try:
            print(
                f"ACS_TTS: Playing message on call {call_connection_id}: '{message}' (context: {context})")

            # Get the call connection
            call_connection = self._client.get_call_connection(
                call_connection_id)

            # Play the TTS message
            # Note: This is a simplified implementation - you may need to adjust based on your TTS setup
            await call_connection.play_media_to_all(
                play_source=message,  # This might need to be adjusted based on your TTS configuration
                operation_context=context
            )

            print(f"ACS_TTS: Message played successfully")

        except Exception as e:
            print(f"ACS_TTS: Failed to play message - {e}")
            import traceback
            print(f"ACS_TTS: Traceback: {traceback.format_exc()}")

    # ------------------------------------------------------------------ #
    # Event Processing Methods
    # ------------------------------------------------------------------ #
    async def process_incoming_call_event(self, event_data: dict, callback_url: str, get_profile_func) -> str:
        """
        Process an incoming call event and answer the call.

        Args:
            event_data: The event data from Event Grid
            callback_url: The callback URL for ACS events
            get_profile_func: Function to get customer profile by phone number

        Returns:
            The call connection ID
        """
        print(f"\n{'='*80}")
        print(f"CALL_EVENT: [DEBUG] IncomingCall Event Received")
        print(f"{'='*80}")
        print(f"CALL_EVENT: [DEBUG] Event Data: {event_data}")
        print(f"{'='*80}\n")

        # Extract caller ID
        digits = re.sub(r"\D", "", event_data["from"]["rawId"])[-8:]
        caller_id = f"+974{digits}"
        print(f"CALL_TRACKING: Caller ID: {caller_id}")
        logger.info(f"CALL_TRACKING: Caller ID: {caller_id}")

        # Store caller number for transcript display
        if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
            self._rtmt_instance.current_caller_number = caller_id

        # Handle incoming call
        call_connection_id = await self.handle_incoming_call(event_data, callback_url)

        print(f"\n{'='*80}")
        print(f"CALL_EVENT: [DEBUG] handle_incoming_call Returned")
        print(f"{'='*80}")
        print(
            f"CALL_EVENT: [DEBUG] Call Connection ID returned: {call_connection_id}")
        print(f"{'='*80}\n")

        # Store the call connection ID for tools to access
        if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
            self._rtmt_instance.current_call_connection_id = call_connection_id
            print(
                f"CALL_EVENT: [DEBUG] RTMT current_call_connection_id: {self._rtmt_instance.current_call_connection_id}")
            logger.info(
                f"CALL_TRACKING: NEW CALL - Set current call connection ID: {call_connection_id}")

        return call_connection_id

    async def process_call_connected_event(self, event_data: dict) -> None:
        """
        Process a call connected event.

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data["callConnectionId"]

        print(f"\n{'='*80}")
        print(f"CALL_EVENT: [DEBUG] CallConnected Event Received")
        print(f"{'='*80}")
        print(f"CALL_EVENT: [DEBUG] Call Connection ID: {call_id}")
        print(f"CALL_EVENT: [DEBUG] Event Data: {event_data}")
        print(f"{'='*80}\n")

        # Update the current call connection ID
        if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
            rtmt = self._rtmt_instance
            print(
                f"CALL_EVENT: [DEBUG] Previous RTMT Call ID: {rtmt.current_call_connection_id}")
            rtmt.current_call_connection_id = call_id
            print(
                f"CALL_EVENT: [DEBUG] New RTMT current_call_connection_id: {rtmt.current_call_connection_id}")
            logger.info(
                f"CALL_TRACKING: Updated RTMT current call ID to: {call_id}")

    async def process_call_disconnected_event(self, event_data: dict) -> None:
        """
        Process a call disconnected event.

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data.get("callConnectionId", "unknown")
        print(f"CALL_TRACKING: Call disconnected - ID: {call_id}")
        logger.info(f"CALL_TRACKING: Call disconnected - ID: {call_id}")

        # Clear the current call connection ID if this was the active call
        if hasattr(self, '_rtmt_instance') and self._rtmt_instance:
            rtmt = self._rtmt_instance

            if rtmt.current_call_connection_id == call_id:
                rtmt.current_call_connection_id = None
                rtmt.current_caller_number = None

                # Clear transfer tracking for this call
                if hasattr(rtmt, '_transferred_calls') and call_id in rtmt._transferred_calls:
                    rtmt._transferred_calls.discard(call_id)
                    print(
                        f"CALL_TRACKING: Cleared transfer tracking for call {call_id}")
                    logger.info(
                        f"CALL_TRACKING: Cleared transfer tracking for call {call_id}")

                # Reset silent observer flags when call disconnects
                if rtmt.is_silent_observer:
                    print(
                        f"CALL_TRACKING: Resetting silent observer mode flags from call disconnect")
                    logger.info(
                        f"CALL_TRACKING: Resetting silent observer mode flags from call disconnect")
                    rtmt.is_silent_observer = False
                    rtmt.human_agent_connected = False
                    rtmt.can_resume_conversation = False

                print(f"CALL_TRACKING: Cleared current call ID and reset state")
                logger.info(
                    f"CALL_TRACKING: Cleared current call ID and reset state")
            else:
                print(
                    f"CALL_TRACKING: Not clearing call ID - disconnected call {call_id} does not match current {rtmt.current_call_connection_id}")
                logger.info(
                    f"CALL_TRACKING: Not clearing call ID - disconnected call {call_id} does not match current {rtmt.current_call_connection_id}")

    async def process_call_transfer_failed_event(self, event_data: dict) -> None:
        """
        Process a call transfer failed event.

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data.get("callConnectionId", "unknown")
        transfer_error = event_data.get("resultInformation", {})
        print(
            f"CALL_TRACKING: Call transfer failed - ID: {call_id}, Error: {transfer_error}")
        logger.error(
            f"CALL_TRACKING: Call transfer failed - ID: {call_id}, Error: {transfer_error}")

    async def process_call_transfer_accepted_event(self, event_data: dict) -> None:
        """
        Process a call transfer accepted event.

        Args:
            event_data: The event data from CloudEvent
        """
        call_id = event_data.get("callConnectionId", "unknown")
        print(f"CALL_TRACKING: Call transfer accepted - ID: {call_id}")
        logger.info(f"CALL_TRACKING: Call transfer accepted - ID: {call_id}")
        print(f"CALL_TRACKING: Transfer successful - call may be handed off")
        logger.info(
            f"CALL_TRACKING: Transfer successful - call may be handed off")
