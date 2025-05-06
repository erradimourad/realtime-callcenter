# backend/tools/sendsms/send_sms.py
"""
Realtime “send_sms” tool — Twilio Programmable SMS
"""

from __future__ import annotations

import os
import json
import re
from typing import Any, Dict

from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
import asyncio
from backend.tools.tools import Tool, ToolResult, ToolResultDirection

# ------------------------------------------------------------------ #
# 1. OpenAI function‑calling schema                                   #
# ------------------------------------------------------------------ #
_sms_schema: Dict[str, Any] = {
    "type": "function",
    "name": "send_sms",
    "description": (
        "Send a text‑message (SMS) via Twilio. The destination phone number "
        "is optional; if omitted the current caller’s number is used."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "body": {
                "type": "string",
                "description": "Message body (max 1600 chars)."
            },
            "to": {
                "type": "string",
                "description": (
                    "Destination number in E.164 (+974XXXXXXXX). "
                    "Omit to inherit the active caller’s number."
                )
            }
        },
        "required": ["body"],
        "additionalProperties": False
    }
}

# ------------------------------------------------------------------ #
# 2. Constants & helpers                                              #
# ------------------------------------------------------------------ #
DEFAULT_FALLBACK_TO = "+97471881000"          # ←‑‑‑‑‑‑ REPLACE ONCE WITH A REAL SAFE NUMBER

_QATAR_RE = re.compile(r"^\+974\d{8}$")


def _normalise_number(raw: str | None) -> str | None:
    """
    Return a clean '+974XXXXXXXX' or None if it can’t be normalised.
    Handles:
      • ACS rawIds: '8:acs:+97455554444'
      • plain country code: '97455554444'
      • correctly formatted '+97455554444'
    """
    if not raw:
        return None
    # strip ACS prefix if present
    if raw.startswith("8:"):
        raw = raw.split(":")[-1]
    raw = raw.strip()
    if raw.startswith("974") and len(raw) == 11:
        raw = "+" + raw
    return raw if _QATAR_RE.fullmatch(raw) else None


# ------------------------------------------------------------------ #
# 3. Tool target                                                      #
# ------------------------------------------------------------------ #
async def _sms_tool(args: Dict[str, Any]) -> ToolResult:
    body: str = args["body"]

    # -> Determine destination
    dest_raw = args.get("to") or os.getenv("SUPPORT_DEFAULT_PHONE_NUMBER") or DEFAULT_FALLBACK_TO
    to_number = _normalise_number(dest_raw)

    if not to_number:
        err = ("Unable to determine a valid destination phone number. "
               "Provide '+974XXXXXXXX', set SUPPORT_DEFAULT_PHONE_NUMBER, "
               "or update DEFAULT_FALLBACK_TO.")
        return ToolResult(json.dumps({"ok": False, "error": err}),
                          ToolResultDirection.TO_SERVER)

    # -> Twilio credentials
    sid   = os.getenv("TWILIO_ACCOUNT_SID", "AC75d5b16737b8c6f48dd2c6642fdbf79f")
    token = os.getenv("TWILIO_AUTH_TOKEN", "a81b217d9c6e6ccf54f9f6d336c81669")
    if not sid or not token:
        raise EnvironmentError("TWILIO_ACCOUNT_SID or TWILIO_AUTH_TOKEN is not set.")

    from_number = os.getenv("TWILIO_FROM_NUMBER", "+13193673624")

    client = Client(sid, token)
    msg = client.messages.create(from_=from_number, body=body, to=to_number)

    payload = {"ok": True, "sid": msg.sid, "to": to_number}
    return ToolResult(json.dumps(payload), ToolResultDirection.TO_SERVER)


# ------------------------------------------------------------------ #
# 4. Factory                                                          #
# ------------------------------------------------------------------ #
def send_sms_tool() -> Tool:
    return Tool(schema=_sms_schema, target=_sms_tool)
