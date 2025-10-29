# Knowledge Transfer Guide - Real-Time Call Center

## 📋 Table of Contents
1. [System Overview](#system-overview)
2. [Architecture](#architecture)
3. [Key Components](#key-components)
4. [Data Flow](#data-flow)
5. [Common Tasks](#common-tasks)
6. [Troubleshooting](#troubleshooting)
7. [Development Workflow](#development-workflow)

---

## 🎯 System Overview

### What Does This System Do?

This is an **AI-powered call center** that:
- Receives phone calls through Azure Communication Services (ACS)
- Uses OpenAI's Realtime API for natural voice conversations
- Can transfer calls to human agents when needed
- Displays real-time transcripts in a web UI
- Supports both inbound and outbound calls

### Technologies Used

| Technology | Purpose | Why We Use It |
|-----------|---------|---------------|
| **Python 3.12** | Backend language | Async support, good libraries |
| **aiohttp** | Web server | Async HTTP server for real-time |
| **Azure Communication Services** | Phone system | Handles actual phone calls (PSTN) |
| **OpenAI Realtime API** | AI conversation | Natural voice AI responses |
| **WebSocket** | Real-time updates | Live transcript updates to UI |
| **Docker** | Containerization | Easy deployment to Azure |
| **Azure Container Apps** | Hosting | Scalable serverless containers |

---

## 🏗️ Architecture

### High-Level Flow

```
Phone Call → ACS → Container App → OpenAI Realtime API
                         ↓
                    Web UI (Transcripts)
```

### Detailed Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                │
│  static/index.html - Web UI for monitoring transcripts          │
│  static/app.js - WebSocket client, handles UI updates           │
└─────────────────┬───────────────────────────────────────────────┘
                  │
                  │ WebSocket Connection
                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MAIN APPLICATION                            │
│                      src/app/app.py                              │
│                                                                  │
│  HTTP Endpoints:                                                 │
│  ├─ GET  /          → Serve web UI                             │
│  ├─ POST /acs/incoming-call → Handle incoming calls            │
│  ├─ POST /acs/call-events   → Handle call lifecycle events     │
│  └─ POST /acs/outbound-call → Initiate outbound calls          │
│                                                                  │
│  WebSocket Endpoints:                                            │
│  ├─ /ws           → Web chat + transcript display               │
│  └─ /ws/monitor   → Transcript monitoring only                  │
└─────────────────┬───────────────────────────────────────────────┘
                  │
                  │ Uses
                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    BACKEND MODULES                               │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ rtmt.py - RTMiddleTier                                     │ │
│  │ • Manages OpenAI Realtime API connection                   │ │
│  │ • Handles audio streaming bidirectionally                  │ │
│  │ • Processes AI responses and user input                    │ │
│  │ • Manages transcript capture                               │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ acs.py - AcsCaller                                         │ │
│  │ • Manages Azure Communication Services                      │ │
│  │ • Handles phone call connections                           │ │
│  │ • Implements call transfer (warm transfer)                 │ │
│  │ • Manages media streaming                                  │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ transcript_manager.py - TranscriptManager                  │ │
│  │ • Stores conversation history (rolling window)             │ │
│  │ • Broadcasts transcripts to UI clients                     │ │
│  │ • Manages WebSocket connections                            │ │
│  │ • Semantic methods: add_user_speech, add_ai_speech, etc.   │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ tools/ - AI Function Tools                                 │ │
│  │ ├─ human_handover.py - Transfer to human agent            │ │
│  │ ├─ support_ticket.py - Create support tickets             │ │
│  │ └─ rag/ai_search.py  - Search knowledge base              │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ helpers.py - Utility functions                             │ │
│  │ azure.py   - Azure credential management                   │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                  │
                  │ Connects to
                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    EXTERNAL SERVICES                             │
│                                                                  │
│  ┌──────────────────────┐  ┌──────────────────────┐            │
│  │ Azure Communication  │  │  OpenAI Realtime API │            │
│  │ Services (ACS)       │  │                      │            │
│  │ • PSTN phone calls   │  │ • Voice AI           │            │
│  │ • Media streaming    │  │ • Natural language   │            │
│  │ • Call transfer      │  │ • Function calling   │            │
│  └──────────────────────┘  └──────────────────────┘            │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔑 Key Components

### 1. **app.py** - Main Application (865 lines)

**What it does:** Entry point for the entire application

**Key responsibilities:**
- Sets up web server and routes
- Handles incoming call events from ACS
- Manages WebSocket connections for UI
- Processes call lifecycle events (connected, disconnected, transferred)
- Captures agent speech during handover

**Important sections:**
```python
# Line ~550: Incoming call handler - receives calls from ACS
async def incoming_call_handler(request)

# Line ~610: Call event handler - processes call lifecycle
async def call_event_handler(request)

# Line ~440: WebSocket for transcript monitoring
async def ws_monitor_handler(request)

# Line ~485: WebSocket for web chat + transcripts
async def ws_handler(request)
```

**When to modify:**
- Adding new HTTP endpoints
- Changing call event handling
- Adding new WebSocket endpoints
- Modifying call lifecycle behavior

---

### 2. **backend/rtmt.py** - RTMiddleTier (804 lines)

**What it does:** Bridge between OpenAI Realtime API and our application

**Key responsibilities:**
- Manages WebSocket connection to OpenAI
- Streams audio bidirectionally (user ↔ AI)
- Processes AI responses
- Manages transcript capture
- Handles tool calls (function calling)
- Implements "silent observer mode" for agent handover

**Important sections:**
```python
# Line ~109: Initialization with OpenAI credentials
def __init__(self, endpoint, deployment, credentials)

# Line ~187: Main message processing loop
async def _process_messages(client_ws, server_ws)

# Line ~400: Process messages TO client (filtering, transcript capture)
async def _process_message_to_client(message, client_ws, ...)

# Line ~255: High-level transcript methods
async def add_user_transcript(text, client_ws)
async def add_ai_transcript(text, client_ws)
async def add_agent_transcript(text, client_ws)
```

**Key concepts:**
- **Silent Observer Mode**: AI listens but doesn't speak (during agent handover)
- **Audio Streaming**: PCM audio chunks flow through this class
- **Transcript Capture**: Automatically captures all speech

**When to modify:**
- Changing AI behavior
- Adding new tools/functions
- Modifying audio processing
- Changing transcript logic

---

### 3. **backend/acs.py** - AcsCaller (504 lines)

**What it does:** Manages Azure Communication Services for phone calls

**Key responsibilities:**
- Handles incoming calls
- Makes outbound calls
- Transfers calls to human agents (warm transfer)
- Manages media streaming (audio to/from OpenAI)
- Handles call connection lifecycle

**Important sections:**
```python
# Line ~80: Handle incoming call
async def handle_incoming_call(event_data, callback_url)

# Line ~180: Make outbound call
async def make_outbound_call(target_phone, callback_url)

# Line ~240: Transfer call to human agent
async def transfer_call_to_participant(call_connection_id, target_number, use_warm_transfer)

# Line ~314: Warm transfer implementation
async def _warm_transfer(call_connection, call_connection_id, formatted_number)
```

**Key concepts:**
- **Warm Transfer**: Transfer waits for agent to answer
- **Blind Transfer**: Transfer happens immediately
- **Media Streaming**: Audio flows to/from OpenAI via WebSocket

**When to modify:**
- Changing call transfer behavior
- Adding new call features
- Modifying audio streaming
- Changing phone number handling

---

### 4. **backend/transcript_manager.py** - TranscriptManager (409 lines)

**What it does:** Manages conversation transcripts and real-time broadcasting

**Key responsibilities:**
- Stores conversation history (rolling window)
- Broadcasts transcripts to UI via WebSocket
- Manages WebSocket client connections
- Provides semantic methods for different speech types

**Important sections:**
```python
# Line ~47: Initialization
def __init__(self, max_entries=100, enabled=True)

# Line ~131: Add entry to transcript
async def add_entry(role, text, session_id, client_ws, caller_number)

# Line ~177: High-level semantic methods
async def add_user_speech(text, ...)
async def add_ai_speech(text, ...)
async def add_agent_speech(text, ...)
async def add_system_message(text, ...)

# Line ~238: Broadcast to WebSocket clients
async def _broadcast_to_clients(role, text, ...)
```

**Key concepts:**
- **Rolling Window**: Only keeps last 100 entries
- **Broadcasting**: Sends to ALL connected UI clients
- **Safe No-ops**: All methods work even if disabled

**When to modify:**
- Changing transcript storage
- Adding transcript features (export, search)
- Modifying broadcast behavior
- Adding new transcript types

---

### 5. **backend/tools/** - AI Function Tools

**What it does:** Implements tools that AI can call during conversation

**Key tools:**

#### **human_handover.py** - Transfer to Human Agent
```python
# Line ~160: Main tool function
async def talk_to_human() -> dict

# What it does:
# 1. Marks call as "transferred" to prevent duplicates
# 2. Calls ACS transfer API (warm transfer)
# 3. Enables "silent observer mode" (AI listens, doesn't speak)
# 4. Returns success/failure to AI
```

#### **support_ticket.py** - Create Support Tickets
```python
# Creates support tickets in external system
# AI can call this to log customer issues
```

#### **rag/ai_search.py** - Search Knowledge Base
```python
# Searches Azure AI Search for product information
# AI can call this to find accurate answers
```

**When to modify:**
- Adding new AI capabilities
- Changing tool behavior
- Adding new integrations

---

## 📊 Data Flow

### 1. Incoming Phone Call Flow - DETAILED

**Important:** There are **THREE different endpoints** involved in a phone call, each serving a different purpose:

#### Phase 1: Call Setup (EventGrid → `/acs/incoming-call`)

```
┌─────────┐     
│  PSTN   │  Customer dials your number
│  Call   │  
└─────────┘                                        
      ↓
┌─────────────────────┐
│ Azure Communication │  Call arrives at ACS
│ Services (ACS)      │
└──────────┬──────────┘
           │
           │ 1. EventGrid sends HTTP POST
           │    to /acs/incoming-call
           ▼
┌──────────────────────────────────────────────────────────┐
│ app.py → incoming_call_handler()                         │
│                                                          │
│ Purpose: Accept or reject the call                       │
│ Runs: ONCE per call (initial setup)                     │
│                                                          │
│ What it does:                                            │
│ 1. Receives IncomingCall event (EventGrid format)        │
│ 2. Extracts caller phone number from rawId               │
│ 3. Calls acs_caller.process_incoming_call_event()       │
│ 4. Which calls answer_call() with:                       │
│    • callback_url = "/acs/call-events" ←─────────┐      │
│    • media_ws = "wss://.../realtime-acs" ←───┐   │      │
│ 5. Sets customer profile based on caller ID      │   │   │
└──────────────────────────────────────────────────┼───┼───┘
                                                   │   │
                                                   │   │
#### Phase 2: Call Lifecycle Events (CloudEvents → `/acs/call-events`)
                                                   │   │
After answering, ACS sends ALL subsequent events   │   │
to the callback_url specified in answer_call()     │   │
                                                   │   │
                                                   ▼   │
┌──────────────────────────────────────────────────────┐ │
│ app.py → call_event_handler()                       │ │
│                                                      │ │
│ Purpose: Track call lifecycle and events             │ │
│ Runs: MULTIPLE times per call                       │ │
│                                                      │ │
│ Receives CloudEvents like:                           │ │
│ • Microsoft.Communication.CallConnected              │ │
│ • Microsoft.Communication.CallDisconnected           │ │
│ • Microsoft.Communication.RecognizeCompleted         │ │
│   (agent speech during handover)                     │ │
│ • Microsoft.Communication.CallTransferFailed         │ │
│ • Microsoft.Communication.CallTransferAccepted       │ │
│ • Microsoft.Communication.CreateCallFailed           │ │
│                                                      │ │
│ Each event is delegated to:                          │ │
│ • acs_caller.process_call_connected_event()         │ │
│ • acs_caller.process_call_disconnected_event()      │ │
│ • acs_caller.process_call_transfer_*_event()        │ │
│ • rtmt.process_recognize_*_event()                   │ │
│                                                      │ │
│ This endpoint receives events for ENTIRE call        │ │
│ duration until call disconnects                      │ │
└──────────────────────────────────────────────────────┘ │
                                                         │
#### Phase 3: Audio Streaming (WebSocket → `/realtime-acs`)
                                                         │
In parallel with Phase 2, ACS opens WebSocket           │
for bidirectional audio streaming                       │
                                                         │
                                                         ▼
┌──────────────────────────────────────────────────────────┐
│ app.py → websocket_handler_acs()                         │
│                                                          │
│ Purpose: Stream audio between caller and OpenAI         │
│ Runs: Long-lived WebSocket connection for entire call   │
│                                                          │
│ What flows through this WebSocket:                      │
│ • Caller audio → OpenAI Realtime API (input)            │
│ • OpenAI audio → Caller (output)                        │
│ • PCM format, 24kHz, unmixed                            │
│                                                          │
│ This is handled by:                                     │
│ rtmt.forward_messages(ws, is_phone_call=True)           │
│                                                          │
│ The rtmt.py module:                                     │
│ 1. Receives audio chunks from caller                    │
│ 2. Forwards to OpenAI Realtime API                      │
│ 3. Receives AI responses                                │
│ 4. Sends audio back to caller via ACS                   │
│ 5. Captures transcripts for both sides                  │
└──────────────────────────────────────────────────────────┘
                    ↓
         ┌──────────────────────┐
         │ transcript_manager.py│
         │ Broadcasts to UI     │
         └──────────────────────┘
```

#### Summary of Phone Call Endpoints

| Endpoint | Protocol | Event Format | When Called | Purpose | Frequency |
|----------|----------|--------------|-------------|---------|-----------|
| `/acs/incoming-call` | HTTP POST | EventGrid | When call first arrives | Accept/reject call, provide callback URLs | **Once** per call |
| `/acs/call-events` | HTTP POST | CloudEvents | During entire call lifecycle | Receive call status events | **Multiple** times |
| `/realtime-acs` | WebSocket | Binary audio | After call accepted | Stream audio bidirectionally | **Long-lived** connection |

#### Key Configuration

The **callback_url** is configured in your environment variables:

```bash
# From .env
ACS_CALLBACK_PATH="https://ca-egf5hexqhuzr5...azurecontainerapps.io/acs/call-events"
ACS_MEDIA_STREAMING_WEBSOCKET_PATH="wss://ca-egf5hexqhuzr5...azurecontainerapps.io/realtime-acs"
```

These are passed to ACS when answering the call:

```python
# In acs.py, handle_incoming_call()
result = await self._client.answer_call(
    incoming_call_context=event_data["incomingCallContext"],
    callback_url=callback_url,  # ← Points to /acs/call-events
    media_streaming=self._media_stream_cfg,  # ← Points to /realtime-acs
)
```

#### Common Confusion ⚠️

❌ **Wrong assumption:** "All phone events go to `/acs/incoming-call`"

✅ **Correct understanding:**
- `/acs/incoming-call` receives **ONLY** the initial IncomingCall event (EventGrid subscription)
- `/acs/call-events` receives **ALL** subsequent lifecycle events (CloudEvents via callback_url)
- `/realtime-acs` streams audio (WebSocket, separate from events)

#### Code Differences: EventGrid vs CloudEvents

```python
# In incoming_call_handler() - EventGrid Events
for raw in request_body:
    ev = EventGridEvent.from_dict(raw)  # ← EventGrid format
    if ev.event_type == "Microsoft.Communication.IncomingCall":
        # Handle initial call setup

# In call_event_handler() - CloudEvents
for raw in request_body:
    ce = CloudEvent.from_dict(raw)  # ← CloudEvent format
    if ce.type == "Microsoft.Communication.CallConnected":
        # Handle call lifecycle events
```

### 2. Transcript Flow

```
Speech → Whisper (in OpenAI) → Transcript Text → TranscriptManager
                                                         │
                                                         │ Broadcasts
                                                         ▼
                                              ┌──────────────────┐
                                              │ WebSocket Clients│
                                              │ (Web UI)         │
                                              └──────────────────┘
```

### 3. Agent Handover Flow

```
Customer says "I want to speak to an agent"
            │
            ▼
OpenAI Realtime API recognizes intent
            │
            ▼
Calls talk_to_human() function tool
            │
            ▼
┌───────────────────────────────────────────────────────────┐
│ human_handover.py                                         │
│ 1. Mark call as transferred (prevent duplicates)          │
│ 2. Call acs.transfer_call_to_participant()                │
│ 3. Enable silent observer mode (AI listens, doesn't talk) │
└────────────────────────┬──────────────────────────────────┘
                         │
                         ▼
┌───────────────────────────────────────────────────────────┐
│ acs.py - Warm Transfer                                    │
│ 1. Call ACS API to add human agent to call                │
│ 2. Wait for agent to answer                               │
│ 3. When agent answers, customer talks to agent            │
│ 4. AI stays on call in silent observer mode               │
└────────────────────────┬──────────────────────────────────┘
                         │
                         ▼
Agent helps customer → Call ends OR agent disconnects
```

### 4. Understanding Event Types

#### EventGrid Events (to `/acs/incoming-call`)

These are **subscription-based notifications** sent by Azure Event Grid:

**Event Types:**
- `Microsoft.Communication.IncomingCall` - Someone is calling your number
- `Microsoft.EventGrid.SubscriptionValidationEvent` - Event Grid subscription setup validation

**Characteristics:**
- Uses `EventGridEvent` format from `azure.eventgrid`
- Sent to endpoint you configure in Azure Portal (Event Grid subscription)
- Only initial notifications - not call lifecycle events
- Subscription configured via Azure Portal or Event Grid CLI

**When to use:**
- Setting up initial call routing
- Validating Event Grid subscriptions

**Code example:**
```python
from azure.eventgrid import EventGridEvent, SystemEventNames

async def incoming_call_handler(request):
    request_body = await request.json()
    
    for raw in request_body:
        ev = EventGridEvent.from_dict(raw)
        
        # Validation event
        if ev.event_type == SystemEventNames.EventGridSubscriptionValidationEventName:
            return web.json_response({"validationResponse": ev.data["validationCode"]})
        
        # Incoming call event
        if ev.event_type == "Microsoft.Communication.IncomingCall":
            # Answer the call and provide callback URLs
            await acs_caller.process_incoming_call_event(ev.data, callback_url, get_customer_profile)
```

---

#### CloudEvents (to `/acs/call-events`)

These are **call lifecycle events** sent by ACS Call Automation API:

**Event Types:**
- `Microsoft.Communication.CallConnected` - Call successfully connected
- `Microsoft.Communication.CallDisconnected` - Call ended
- `Microsoft.Communication.CreateCallFailed` - Outbound call failed to connect
- `Microsoft.Communication.CallTransferAccepted` - Agent accepted transfer
- `Microsoft.Communication.CallTransferFailed` - Agent transfer failed
- `Microsoft.Communication.RecognizeCompleted` - Speech recognition completed (agent speech during handover)
- `Microsoft.Communication.RecognizeFailed` - Speech recognition failed

**Characteristics:**
- Uses `CloudEvent` format from `azure.core.messaging`
- Sent to callback_url you specify in `answer_call()` or `create_call()`
- Continuous updates during entire call duration
- Configured programmatically when answering/creating calls

**When to use:**
- Tracking call state changes
- Monitoring call quality/issues
- Capturing agent speech during handover
- Implementing call analytics

**Code example:**
```python
from azure.core.messaging import CloudEvent

async def call_event_handler(request):
    request_body = await request.json()
    
    for raw in request_body:
        ce = CloudEvent.from_dict(raw)
        
        # Call connected
        if ce.type == "Microsoft.Communication.CallConnected":
            await acs_caller.process_call_connected_event(ce.data)
        
        # Call ended
        elif ce.type == "Microsoft.Communication.CallDisconnected":
            await acs_caller.process_call_disconnected_event(ce.data)
        
        # Agent speech recognition (during handover)
        elif ce.type == "Microsoft.Communication.RecognizeCompleted":
            await rtmt.process_recognize_completed_event(ce.data)
```

---

#### Event Format Comparison

| Aspect | EventGrid Events | CloudEvents |
|--------|------------------|-------------|
| **Import** | `from azure.eventgrid import EventGridEvent` | `from azure.core.messaging import CloudEvent` |
| **Parse method** | `EventGridEvent.from_dict(raw)` | `CloudEvent.from_dict(raw)` |
| **Event type field** | `ev.event_type` | `ce.type` |
| **Purpose** | Initial notifications | Call lifecycle tracking |
| **Endpoint** | `/acs/incoming-call` | `/acs/call-events` |
| **Configuration** | Azure Portal Event Grid subscription | Programmatic callback_url |
| **Frequency** | Once per call (initial) | Multiple per call (lifecycle) |

---

### 5. Web UI Call Flow (No Phone)

For comparison, when a user chats via the web UI (browser), the flow is completely different:

```
Browser → WebSocket /realtime → rtmt.forward_messages(ws, is_phone_call=False) → OpenAI
          (Direct connection, no ACS involved)
```

**Key differences from phone calls:**
- No ACS involved at all
- Single WebSocket endpoint: `/realtime`
- No EventGrid or CloudEvents
- Direct WebSocket to OpenAI through RTMiddleTier
- Uses `is_phone_call=False` parameter

**Code:**
```python
# In app.py
async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    
    # Register for transcript broadcasting
    rtmt.register_ui_connection(ws)
    
    # Forward messages to OpenAI (NOT a phone call)
    rtmt.system_message = prompts["inbound"]
    await rtmt.forward_messages(ws, is_phone_call=False)  # ← Key difference
    
    return ws
```

---

### 6. Monitoring/Transcript Flow

The monitoring endpoint is for **display-only** purposes:

```
Browser → WebSocket /ws/monitor → Receives transcript broadcasts only
          (Doesn't send to OpenAI, monitor-only connection)
```

**Purpose:** 
- View transcripts from phone calls and web chats
- No interaction with AI
- Read-only connection

**Code:**
```python
# In app.py
async def monitor_websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    
    # Register for receiving transcript broadcasts
    rtmt.register_ui_connection(ws)
    
    # Just listen - don't send messages to OpenAI
    async for msg in ws:
        if msg.type == aiohttp.WSMsgType.CLOSE:
            break
    
    rtmt.unregister_ui_connection(ws)
    return ws
```

---

## 🛠️ Common Tasks

### Task 1: Change AI Behavior

**File:** `system_prompt_vodafone_inbound.md` or `system_prompt_vodafone_outbound.md`

**Steps:**
1. Edit the markdown file with new instructions
2. Rebuild Docker image
3. Deploy

**Example:**
```markdown
You are a helpful customer service agent for Vodafone Qatar.

Your personality:
- Friendly and professional
- Patient with customers
- Clear and concise

Your capabilities:
- Answer questions about products
- Create support tickets
- Transfer to human agents when needed
```

---

### Task 2: Add a New AI Tool/Function

**Files:** 
- `backend/tools/your_tool.py` (new file)
- `app.py` (register tool)

**Steps:**

1. **Create tool file:**
```python
# backend/tools/my_tool.py
from backend.tools.tools import Tool

def my_tool_function():
    """Create a tool for doing something."""
    
    async def execute() -> dict:
        """
        Execute the tool.
        
        Returns:
            dict: Result of the operation
        """
        # Your logic here
        return {
            "success": True,
            "message": "Tool executed successfully"
        }
    
    return Tool(
        target=execute,
        schema={
            "type": "function",
            "name": "my_tool",
            "description": "What this tool does - AI will see this",
            "parameters": {
                "type": "object",
                "properties": {
                    "param1": {
                        "type": "string",
                        "description": "Description of param1"
                    }
                },
                "required": ["param1"]
            }
        }
    )
```

2. **Register tool in app.py:**
```python
# In app.py, around line 450
from backend.tools.my_tool import my_tool_function

# Add to tool registry
rtmt.tools["my_tool"] = my_tool_function()
```

3. **Rebuild and deploy**

---

### Task 3: Change Transfer Behavior

**File:** `backend/acs.py`

**Current:** Warm transfer (waits for agent to answer)
**Alternative:** Blind transfer (immediate transfer)

**To switch to blind transfer:**
```python
# In human_handover.py, line ~227
transfer_result = await _acs_caller.transfer_call_to_participant(
    call_connection_id,
    agent_phone_number,
    use_warm_transfer=False  # Change to False for blind transfer
)
```

---

### Task 4: Add Custom Transcript Processing

**File:** `backend/transcript_manager.py`

**Example: Add profanity filter:**
```python
# In transcript_manager.py, in add_entry() method

def _filter_profanity(text: str) -> str:
    """Remove or replace profanity."""
    bad_words = ["badword1", "badword2"]
    for word in bad_words:
        text = text.replace(word, "***")
    return text

async def add_entry(self, role, text, session_id, client_ws, caller_number):
    if not self.enabled:
        return
    
    # Filter text before adding
    text = self._filter_profanity(text)
    
    # ... rest of method
```

---

### Task 5: Enable/Disable Azure AI Search

**File:** Environment variables

**To enable:**
```bash
USE_AZURE_SEARCH=true
AZURE_SEARCH_ENDPOINT=https://your-search.search.windows.net
AZURE_SEARCH_INDEX=your-index-name
AZURE_SEARCH_API_KEY=your-key
```

**To disable:**
```bash
USE_AZURE_SEARCH=false
```

When enabled, AI can search knowledge base for accurate answers.
When disabled, AI uses hardcoded prompts only.

---

## 🐛 Troubleshooting

### Issue 1: Agent Handover Not Working

**Symptoms:** AI says "I'll transfer you" but call doesn't transfer

**Common causes:**
1. Agent phone number not configured
2. Transfer being called twice (duplicate prevention)
3. ACS source number issues
4. Wrong transfer mode (warm vs blind)

**Debug steps:**
```bash
# Check logs for transfer attempts
az containerapp logs show --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --tail 100 | Select-String "HANDOVER|transfer"

# Look for:
# - "talk_to_human tool called" (should appear once)
# - "Transfer result: success: True" (should succeed)
# - "CallTransferFailed" (shouldn't appear)
```

**Solutions:**
- Verify `AGENT_PHONE_NUMBER` environment variable
- Check `_transferred_calls` set is working
- Verify ACS source number is valid
- Check ParticipantsUpdated handler is commented out

---

### Issue 2: Transcripts Not Showing in UI

**Symptoms:** Web UI doesn't show conversation

**Common causes:**
1. WebSocket not connected
2. Transcript feature disabled
3. Session ID mismatch
4. No UI clients connected

**Debug steps:**
```bash
# Check WebSocket connections
az containerapp logs show --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --tail 100 | Select-String "WebSocket|transcript|Broadcasting"

# Look for:
# - "Registered UI connection" (WebSocket connected)
# - "Broadcasting transcript to X web clients" (X should be > 0)
# - "TRANSCRIPT_DEBUG" messages
```

**Solutions:**
- Verify `ENABLE_TRANSCRIPT=true` in environment
- Check browser console for WebSocket errors
- Hard refresh browser (Ctrl+Shift+R)
- Check `caller_number` is being set correctly

---

### Issue 3: AI Not Responding

**Symptoms:** Call connects but AI is silent

**Common causes:**
1. Silent observer mode stuck on
2. OpenAI API issues
3. Audio streaming broken
4. System message too long

**Debug steps:**
```bash
# Check AI responses
az containerapp logs show --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --tail 100 | Select-String "response.audio|Silent observer"

# Look for:
# - "response.audio_transcript.done" (AI is speaking)
# - "Silent observer mode" (should only be during agent handover)
```

**Solutions:**
- Check `rtmt.is_silent_observer` is False
- Verify OpenAI API key is valid
- Check system message length (< 10,000 chars)
- Restart container app

---

### Issue 4: Call Connects but Drops Immediately

**Symptoms:** Call answers then hangs up right away

**Common causes:**
1. Media streaming not starting
2. OpenAI connection fails
3. Callback URL incorrect
4. ACS configuration issues

**Debug steps:**
```bash
# Check call lifecycle
az containerapp logs show --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --tail 100 | Select-String "CallConnected|CallDisconnected|MediaStreamingStarted"

# Look for sequence:
# 1. "CallConnected"
# 2. "MediaStreamingStarted"
# 3. Should NOT see "CallDisconnected" immediately
```

**Solutions:**
- Verify callback URL is publicly accessible
- Check ACS connection string is valid
- Verify OpenAI endpoint and deployment name
- Check firewall/network rules

---

## 💻 Development Workflow

### 1. Local Development Setup

```bash
# Prerequisites
- Python 3.12
- Docker Desktop
- Azure CLI
- VS Code (recommended)

# Clone repository
git clone <repo-url>
cd realtime-callcenterv2

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
cd src/app
pip install -r requirements.txt

# Set environment variables
# Copy config.example.yaml to config.yaml and fill in values
```

### 2. Running Locally

```bash
# Start the application
cd src/app
python app.py

# Application runs on http://localhost:8080
# Web UI: http://localhost:8080
# WebSocket: ws://localhost:8080/ws
```

**Note:** Local development has limitations:
- Can't receive real phone calls (no public URL)
- Use ngrok or Azure Dev Tunnels for testing with real calls
- Or test in deployed environment

### 3. Build and Deploy

```bash
# Build Docker image
$timestamp = Get-Date -Format "yyyyMMddHHmmss"
docker build --no-cache \
  -t cregf5hexqhuzr5.azurecr.io/web:$timestamp \
  -f src/app/Dockerfile src/app

# Push to Azure Container Registry
docker push cregf5hexqhuzr5.azurecr.io/web:$timestamp

# Deploy to Azure Container Apps
az containerapp update \
  --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --image cregf5hexqhuzr5.azurecr.io/web:$timestamp \
  --revision-suffix your-change-$timestamp
```

### 4. Check Deployment

```bash
# Get latest revision
az containerapp show \
  --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --query "properties.latestRevisionName"

# Check logs
az containerapp logs show \
  --name ca-egf5hexqhuzr5 \
  --resource-group rg-vodafone-sdbx-tf02 \
  --tail 50
```

### 5. Git Workflow

```bash
# Create feature branch
git checkout -b feature/your-feature-name

# Make changes and commit
git add .
git commit -m "Description of changes"

# Push to remote
git push origin feature/your-feature-name

# Create pull request on GitHub
# Merge to vodafone-sdbx branch after review
```

### 6. Testing Changes

**Before deploying:**
1. ✅ Read through your changes
2. ✅ Check for syntax errors
3. ✅ Review logs for obvious issues
4. ✅ Test locally if possible

**After deploying:**
1. ✅ Check deployment succeeded
2. ✅ Review logs for startup errors
3. ✅ Test with a phone call
4. ✅ Check transcripts appear in UI
5. ✅ Test agent handover if you changed it

---

## 📚 Additional Resources

### Important Files Reference

| File | Lines | Purpose | When to Modify |
|------|-------|---------|----------------|
| `app.py` | 865 | Main application, HTTP routes, WebSocket | Add endpoints, change event handling |
| `backend/rtmt.py` | 804 | OpenAI integration, audio streaming | Change AI behavior, add tools |
| `backend/acs.py` | 504 | Phone call management, transfer | Change call behavior, transfer logic |
| `backend/transcript_manager.py` | 409 | Transcript storage, broadcasting | Change transcript features |
| `backend/tools/human_handover.py` | 387 | Agent transfer tool | Change transfer behavior |
| `system_prompt_vodafone_inbound.md` | ~200 | AI personality and instructions | Change AI behavior |

### Environment Variables Reference

```bash
# Required
AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4o-realtime-preview
AZURE_OPENAI_API_KEY=your-key
ACS_CONNECTION_STRING=endpoint=https://...
ACS_SOURCE_NUMBER=+16572159555
AGENT_PHONE_NUMBER=+97450579433

# Optional
ENABLE_TRANSCRIPT=true
USE_AZURE_SEARCH=false
AZURE_SEARCH_ENDPOINT=https://...
AZURE_SEARCH_INDEX=index-name
AZURE_SEARCH_API_KEY=key
```

### Log Patterns to Know

```bash
# Good patterns (everything working):
"CallConnected"
"MediaStreamingStarted"
"Broadcasting transcript to X web clients" (X > 0)
"Transfer result: success: True"

# Bad patterns (something wrong):
"CallTransferFailed"
"ERROR"
"Failed to send transcript"
"Silent observer mode" (when not expected)
"No clients connected"
```

### Quick Command Reference

```bash
# View logs
az containerapp logs show --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --tail 100

# Get current revision
az containerapp revision list --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02

# Restart app
az containerapp revision restart --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02

# Scale app
az containerapp scale --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --min-replicas 1 --max-replicas 3
```

---

## 🎓 Learning Path for New Developers

### Week 1: Understanding
1. Read this entire document
2. Review architecture diagram
3. Read through `app.py` to understand flow
4. Read `TRANSCRIPT_REFACTORING.md`
5. Make a test phone call and watch logs

### Week 2: Small Changes
1. Change AI system prompt
2. Add a simple system message to transcripts
3. Modify an environment variable
4. Deploy your first change

### Week 3: Feature Development
1. Add a new AI tool (simple one)
2. Modify transcript processing
3. Add a new HTTP endpoint
4. Implement a feature request

### Week 4: Complex Features
1. Modify call transfer logic
2. Add agent handover features
3. Implement new integrations
4. Debug production issues

---

## 📞 Support

**Questions?** Check:
1. This document first
2. Code comments in the files
3. Git history for similar changes
4. Azure logs for runtime issues

**Common Questions:**

Q: Why are there two WebSocket endpoints?
A: `/ws` is for web chat + transcripts, `/ws/monitor` is transcript monitoring only

Q: What's "silent observer mode"?
A: AI listens to the call but doesn't speak (during agent handover)

Q: Why warm transfer instead of blind transfer?
A: Better reliability - ensures agent answers before customer is transferred

Q: Can I test locally with phone calls?
A: No, you need a public URL. Deploy to test real phone calls.

---

**Last Updated:** October 16, 2025
**Version:** 1.0
**Maintainer:** Development Team
