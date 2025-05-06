# from __future__ import annotations

# import os
# import json
# from typing import Any, Dict

# import aiohttp

# from backend.tools.tools import Tool, ToolResult, ToolResultDirection

# # --------------------------------------------------------------------- #
# # 1. OpenAI function‑calling schema                                     #
# # --------------------------------------------------------------------- #
# _support_ticket_schema: Dict[str, Any] = {
#     "type": "function",
#     "name": "create_support_ticket",
#     "description": (
#         "Create a support ticket by sending phone number, problem description, "
#         "and severity to the Support Logic App."
#     ),
#     "parameters": {
#         "type": "object",
#         "properties": {
#             "phoneNumber": {
#                 "type": "string",
#                 "description": "User's phone number"
#             },
#             "problem": {
#                 "type": "string",
#                 "description": "Description of the problem"
#             },
#             "severity": {
#                 "type": "string",
#                 "description": "Severity level of the issue"
#             }
#         },
#         "required": ["phoneNumber", "problem", "severity"],
#         "additionalProperties": False
#     }
# }

# # --------------------------------------------------------------------- #
# # 2. Tool target                                                        #
# # --------------------------------------------------------------------- #
# async def _create_support_ticket_tool(args: Dict[str, Any]) -> ToolResult:
#     """
#     args -> {
#       "phoneNumber": "...",
#       "problem": "...",
#       "severity": "..."
#     }
#     """
#     logic_app_url = os.getenv("SUPPORT_LOGIC_APP_URL" or 'https://prod-31.swedencentral.logic.azure.com:443/workflows/91481740666c42eebb1381b7dd474f2f/triggers/When_a_HTTP_request_is_received/paths/invoke?api-version=2016-10-01&sp=%2Ftriggers%2FWhen_a_HTTP_request_is_received%2Frun&sv=1.0&sig=ybp2mqJUZ7xXEaJ1gfjxCOmpkgHTINHsJ7DPy4BpjN0').strip()
#     if not logic_app_url:
#         raise EnvironmentError("SUPPORT_LOGIC_APP_URL environment variable is not set")

#     payload = {
#         "phoneNumber": args["phoneNumber"],
#         "problem": args["problem"],
#         "severity": args["severity"]
#     }

#     async with aiohttp.ClientSession() as session:
#         async with session.post(
#             logic_app_url,
#             json=payload,
#             headers={"Content-Type": "application/json"},
#             timeout=15
#         ) as resp:
#             text = await resp.text()
#             if resp.status >= 400:
#                 # Return an error payload to the model
#                 return ToolResult(
#                     text=json.dumps({
#                         "success": False,
#                         "status_code": resp.status,
#                         "error": text
#                     }),
#                     destination=ToolResultDirection.TO_SERVER
#                 )

#     # On success, return the Logic App's response body
#     return ToolResult(
#         text=json.dumps({
#             "success": True,
#             "status_code": 200,
#             "response": text
#         }),
#         destination=ToolResultDirection.TO_SERVER
#     )

# # --------------------------------------------------------------------- #
# # 3. Factory                                                            #
# # --------------------------------------------------------------------- #
# def support_ticket_tool() -> Tool:
#     """
#     Register with:
#         rtmt.tools["create_support_ticket"] = support_ticket_tool()
#     """
#     return Tool(schema=_support_ticket_schema, target=_create_support_ticket_tool)

from __future__ import annotations

import os
import json
from typing import Any, Dict

import aiohttp

from backend.tools.tools import Tool, ToolResult, ToolResultDirection

# --------------------------------------------------------------------- #
# 1. OpenAI function‑calling schema                                     #
#    Note: phoneNumber is no longer required                            #
# --------------------------------------------------------------------- #
_support_ticket_schema: Dict[str, Any] = {
    "type": "function",
    "name": "create_support_ticket",
    "description": (
        "Create a support ticket by sending phone number, problem description, "
        "and severity to the Support Logic App."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "phoneNumber": {
                "type": "string",
                "description": "User's phone number (optional — will be filled automatically if omitted)"
            },
            "problem": {
                "type": "string",
                "description": "Description of the problem"
            },
            "severity": {
                "type": "string",
                "description": "Severity level of the issue"
            }
        },
        # only problem & severity are now required
        "required": ["problem", "severity"],
        "additionalProperties": False
    }
}

# --------------------------------------------------------------------- #
# 2. Tool target                                                        #
# --------------------------------------------------------------------- #
async def _create_support_ticket_tool(args: Dict[str, Any]) -> ToolResult:
    """
    args -> {
      "phoneNumber": "...",      # may be absent
      "problem": "...",
      "severity": "..."
    }
    """
    # 2.a) Determine the phone to use
    phone = args.get("phoneNumber")
    if not phone:
        # fallback to environment
        phone = os.getenv("SUPPORT_DEFAULT_PHONE_NUMBER")
    if not phone:
        phone = "UNKNOWN"
    fallback_logicapp = r"https://prod-31.swedencentral.logic.azure.com:443/workflows/91481740666c42eebb1381b7dd474f2f/triggers/When_a_HTTP_request_is_received/paths/invoke?api-version=2016-10-01&sp=%2Ftriggers%2FWhen_a_HTTP_request_is_received%2Frun&sv=1.0&sig=ybp2mqJUZ7xXEaJ1gfjxCOmpkgHTINHsJ7DPy4BpjN0"
    # logic_app_url = os.getenv("SUPPORT_LOGIC_APP_URL", fallback_logicapp) ------------------- MUST CHANGE THIS
    logic_app_url = fallback_logicapp
    if not logic_app_url:
        raise EnvironmentError("SUPPORT_LOGIC_APP_URL environment variable is not set")

    payload = {
        "phoneNumber": phone,
        "problem": args["problem"],
        "severity": args["severity"]
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(
            logic_app_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=15
        ) as resp:
            text = await resp.text()
            if resp.status >= 400:
                return ToolResult(
                    text=json.dumps({
                        "success": False,
                        "status_code": resp.status,
                        "error": text
                    }),
                    destination=ToolResultDirection.TO_SERVER
                )

    return ToolResult(
        text=json.dumps({
            "success": True,
            "status_code": 200,
            "response": text
        }),
        destination=ToolResultDirection.TO_SERVER
    )

# --------------------------------------------------------------------- #
# 3. Factory                                                            #
# --------------------------------------------------------------------- #
def support_ticket_tool() -> Tool:
    """
    Register with:
        rtmt.tools["create_support_ticket"] = support_ticket_tool()
    """
    return Tool(schema=_support_ticket_schema, target=_create_support_ticket_tool)
