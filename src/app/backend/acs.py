# backend/acs.py
"""
Async helper around Azure Communication Services Call Automation
for both inbound and outbound PSTN calls with bidirectional
WebSocket media streaming (pcm‑24 kHz, unmixed).
"""

import os
from aiohttp import web
from azure.core.messaging import CloudEvent
from azure.communication.callautomation.aio import CallAutomationClient
from azure.communication.callautomation import (
    PhoneNumberIdentifier,
    MediaStreamingOptions,
    MediaStreamingTransportType,
    MediaStreamingContentType,
    MediaStreamingAudioChannelType,
    AudioFormat,
)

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
        for ev in await request.json():
            event = CloudEvent.from_dict(ev)
            if event.data is None:
                continue
            print(f"{event.type} → {event.data['callConnectionId']}")
        return web.Response(status=200)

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
