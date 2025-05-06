

# """
# Realtime “get_flight_status” tool backed by Flightradar24 Flight Summary Light
# ==============================================================================

# * Requires env‑var **FLIGHTRADAR24_API_KEY** (Bearer token)
# * Queries the /flight-summary/light endpoint with a 48‑hour window
# * Accepts a *commercial flight number* (e.g. “EK524”) – no need to know fr24_id
# * Returns JSON identical in shape to the original spec:
#       {
#         "flight": "EK524",
#         "source": "DXB",               # ICAO of origin
#         "destination": "HYD",          # ICAO of destination (actual if diverted)
#         "depart_time": "2025-04-22T11:00:00Z",
#         "arrival_time": "2025-04-22T16:05:00Z",
#         "status": "En route"           # Scheduled · En route · Arrived
#       }
# * Integrated with the existing Tool / RTMiddleTier plumbing
# """

# from __future__ import annotations

# import os
# import json
# from datetime import datetime, timedelta, timezone
# from typing import Any, Dict

# import aiohttp

# from backend.tools.tools import Tool, ToolResult, ToolResultDirection

# # --------------------------------------------------------------------- #
# # 1.  OpenAI‑compatible tool schema                                     #
# # --------------------------------------------------------------------- #
# _flight_tool_schema: Dict[str, Any] = {
#     "type": "function",
#     "name": "get_flight_status",
#     "description": (
#         "Get scheduled / live status for a commercial flight using "
#         "the Flightradar24 Flight Summary Light API."
#     ),
#     "parameters": {
#         "type": "object",
#         "properties": {
#             "flight": {
#                 "type": "string",
#                 "description": "Commercial flight number (e.g. EK524, DL100)"
#             }
#         },
#         "required": ["flight"],
#         "additionalProperties": False
#     }
# }

# # --------------------------------------------------------------------- #
# # 2.  Helper: call Flight Summary Light                                 #
# # --------------------------------------------------------------------- #
# async def _fetch_flight_summary(
#     flight_number: str, api_key: str
# ) -> Dict[str, Any] | None:
#     """
#     Query /api/flight-summary/light for *flight_number* in a 48‑hour window
#     centred on “now”.  Returns the **latest** matching record or None.
#     """
#     base_url = "https://fr24api.flightradar24.com/api/flight-summary/light"

#     # Build a small window that covers yesterday→tomorrow UTC
#     utc_now = datetime.now(timezone.utc)
#     window_start = (utc_now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
#     window_end = (utc_now + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")

#     params = {
#         "flight_datetime_from": window_start,
#         "flight_datetime_to": window_end,
#         "flights": flight_number.upper(),
#         "limit": 1,        # we only need the most recent leg
#         "sort": "desc"     # newest first
#     }

#     headers = {
#         "Authorization": f"Bearer {api_key}",
#         "Accept": "application/json",
#         "Accept-Version": "v1"
#     }

#     async with aiohttp.ClientSession(headers=headers) as session:
#         async with session.get(base_url, params=params, timeout=15) as resp:
#             if resp.status == 404:
#                 # No matches; treat like empty result
#                 return None
#             resp.raise_for_status()
#             data = await resp.json()

#     flights = data.get("data", [])
#     return flights[0] if flights else None


# def _derive_status(summary: Dict[str, Any]) -> str:
#     """
#     Basic inference because Flight Summary Light does not carry a “status”.
#     """
#     if summary["flight_ended"]:
#         return "Arrived"
#     if summary.get("datetime_takeoff") is None:
#         return "Scheduled"
#     return "En route"


# # --------------------------------------------------------------------- #
# # 3.  Tool target                                                       #
# # --------------------------------------------------------------------- #
# async def _flight_status_tool(args: Dict[str, Any]) -> ToolResult:
#     api_key = os.getenv("FLIGHTRADAR24_API_KEY")
#     if not api_key:
#         raise EnvironmentError(
#             "FLIGHTRADAR24_API_KEY environment variable is missing."
#         )

#     flight = args["flight"].strip().upper()
#     summary = await _fetch_flight_summary(flight, api_key)

#     if summary is None:
#         result = {
#             "flight": flight,
#             "status": "Not found",
#             "source": None,
#             "destination": None,
#             "depart_time": None,
#             "arrival_time": None
#         }
#         return ToolResult(json.dumps(result), ToolResultDirection.TO_SERVER)

#     payload = {
#         "flight": flight,
#         "source": summary["origin_icao"],
#         "destination": summary.get("destination_icao_actual") or summary["destination_icao"],
#         "depart_time": summary.get("datetime_takeoff"),  # already UTC ISO‑8601
#         "arrival_time": summary.get("datetime_landed"),
#         "status": _derive_status(summary)
#     }

#     return ToolResult(json.dumps(payload), ToolResultDirection.TO_SERVER)


# # --------------------------------------------------------------------- #
# # 4.  Factory                                                           #
# # --------------------------------------------------------------------- #
# def flight_info_tool() -> Tool:
#     """
#     Register with:
#         rtmt.tools["get_flight_status"] = flight_info_tool()
#     """
#     return Tool(schema=_flight_tool_schema, target=_flight_status_tool)

"""
Realtime “get_flight_status” tool — Flightradar24 Flight‑Summary‑Light
"""

from __future__ import annotations

import os
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import aiohttp

from backend.tools.tools import Tool, ToolResult, ToolResultDirection

# ------------------------------------------------------------------ #
# OpenAI function‑calling schema                                      #
# ------------------------------------------------------------------ #
_flight_tool_schema: Dict[str, Any] = {
    "type": "function",
    "name": "get_flight_status",
    "description": (
        "Get scheduled or live status for a commercial flight using "
        "the Flightradar24 Flight Summary Light API."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "flight": {
                "type": "string",
                "description": "Commercial flight number (e.g. EK524, DL100)"
            }
        },
        "required": ["flight"],
        "additionalProperties": False
    }
}

# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #
async def _fetch_flight_summary(
    flight_number: str, api_key: str
) -> Dict[str, Any] | None:
    """
    Query /flight-summary/light for *flight_number* inside
    yesterday→tomorrow UTC.  Returns most‑recent match or None.
    """
    base_url = "https://fr24api.flightradar24.com/api/flight-summary/light"
    now_utc = datetime.now(timezone.utc)
    params = {
        "flight_datetime_from": (now_utc - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
        "flight_datetime_to":   (now_utc + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
        "flights": flight_number.upper(),
        "limit": 1,
        "sort": "desc"
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Accept-Version": "v1"
    }

    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.get(base_url, params=params, timeout=15) as resp:
            if resp.status == 404:
                return None
            resp.raise_for_status()
            data = await resp.json()

    flights = data.get("data", [])
    return flights[0] if flights else None


def _derive_status(summary: Dict[str, Any]) -> str:
    if summary.get("flight_ended"):
        return "Arrived"
    if summary.get("datetime_takeoff") is None:
        return "Scheduled"
    return "En route"


def _safe_get(summary: Dict[str, Any], *keys: str) -> Any | None:
    """Return first existing key (not KeyError)."""
    for k in keys:
        if k in summary:
            return summary[k]
    return None


# ------------------------------------------------------------------ #
# Tool target                                                         #
# ------------------------------------------------------------------ #
async def _flight_status_tool(args: Dict[str, Any]) -> ToolResult:
    # api_key = os.getenv("FLIGHTRADAR24_API_KEY", "01965d2d-2e75-7074-bbcc-e90e34fb8648|K3RCKszoVNNM9otB4CqgDjBljv6k3z7sQY3Yr4oFdbef1036")  ----------------------- MUST CHANGE FOR PRODUCTION
    api_key = "01965d2d-2e75-7074-bbcc-e90e34fb8648|K3RCKszoVNNM9otB4CqgDjBljv6k3z7sQY3Yr4oFdbef1036"

    if not api_key:
        raise EnvironmentError("FLIGHTRADAR24_API_KEY environment variable is missing.")

    # flight_no = args["flight"].strip().upper()
    flight_no = "".join(args["flight"].split()).upper()
    summary = await _fetch_flight_summary(flight_no, api_key)

    if summary is None:
        return ToolResult(
            json.dumps({
                "flight": flight_no,
                "status": "Not found",
                "source": None,
                "destination": None,
                "depart_time": None,
                "arrival_time": None
            }),
            ToolResultDirection.TO_SERVER
        )

    payload = {
        "flight": flight_no,
        "source": _safe_get(summary, "origin_icao", "orig_icao"),
        "destination": _safe_get(summary, "destination_icao", "dest_icao", "destination_icao_actual", "dest_icao_actual"),
        "depart_time": summary.get("datetime_takeoff"),
        "arrival_time": summary.get("datetime_landed"),
        "status": _derive_status(summary)
    }

    return ToolResult(json.dumps(payload), ToolResultDirection.TO_SERVER)


# ------------------------------------------------------------------ #
# Factory                                                             #
# ------------------------------------------------------------------ #
def flight_info_tool() -> Tool:
    return Tool(schema=_flight_tool_schema, target=_flight_status_tool)
