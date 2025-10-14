# AI Resumption Call Flow Documentation

## Overview

This document describes the enhanced call flow for the Vodafone Qatar AI call center system with AI resumption capabilities. When a customer is transferred to a human agent, the AI enters "silent observer mode" to monitor the conversation. If the human agent disconnects, the AI seamlessly resumes the conversation with the customer.

## Call Flow Phases

### Phase 1: Normal AI Conversation

```mermaid
sequenceDiagram
    participant Customer
    participant ACS as Azure Communication Services
    participant App as Call Center App
    participant AI as OpenAI Realtime API
    
    Customer->>ACS: Incoming call
    ACS->>App: IncomingCall event
    App->>AI: Start WebSocket session
    AI->>Customer: "Hello! How can I assist you today?"
    Customer->>AI: "I need help with my bill"
    AI->>Customer: Provides assistance
```

**State:**
- `is_silent_observer` = False
- `can_resume_conversation` = False
- `human_agent_connected` = False

**Key Components:**
- **RTMiddleTier**: Manages WebSocket connections between customer and OpenAI
- **Call Event Handler**: Tracks call lifecycle events
- **Tools System**: Provides AI capabilities (human handover, customer lookup, etc.)

---

### Phase 2: Human Handover Initiated

```mermaid
sequenceDiagram
    participant Customer
    participant AI as OpenAI Realtime API
    participant App as Call Center App
    participant ACS as Azure Communication Services
    participant Agent as Human Agent
    
    Customer->>AI: "I want to speak to a person"
    AI->>AI: Triggers talk_to_human tool
    App->>ACS: Transfer call to agent phone number
    ACS->>Agent: Call transfer
    App->>AI: Enable silent observer mode
    Note over AI: AI enters silent mode
```

**Tool Execution:**
1. `talk_to_human` tool is called by OpenAI
2. `human_handover.py::_talk_to_human_tool()` executes:
   - Validates call connection
   - Initiates ACS call transfer
   - On success: Calls `rtmt.enable_silent_observer_mode()`

**State Transition:**
- `is_silent_observer` = True ✅
- `can_resume_conversation` = True ✅
- `human_agent_connected` = True ✅
- `_resumption_requested` = False

---

### Phase 3: Silent Observer Mode

```mermaid
sequenceDiagram
    participant Customer
    participant Agent as Human Agent
    participant App as Call Center App
    participant AI as OpenAI Realtime API
    
    Agent->>Customer: "Hello, how can I help?"
    Customer->>Agent: "I have a question about..."
    Note over App: AI filters audio output
    Note over App: AI captures transcript
    App->>App: _add_to_transcript("user", text)
    App->>App: _add_to_transcript("assistant", text)
    Agent->>Customer: Provides assistance
```

**AI Behavior in Silent Mode:**

1. **Audio Filtering** (`rtmt.py::_process_message_to_client()`):
   ```python
   if self.is_silent_observer and message["type"] in ["response.audio.delta", "response.audio_transcript.delta"]:
       # Drop audio messages - AI is silent
       message = None
   ```

2. **Transcript Capture**:
   - User speech is captured via `conversation.item.created` events
   - AI internal responses are captured but not sent to customer
   - Stored in `_conversation_transcript` (max 100 entries)

3. **WebSocket Still Active**:
   - Connection to OpenAI remains open
   - Non-audio messages continue flowing
   - AI continues understanding conversation context

**State:**
- `is_silent_observer` = True
- `can_resume_conversation` = True
- `human_agent_connected` = True
- Transcript actively being built

---

### Phase 4: Human Agent Disconnect Detection

```mermaid
sequenceDiagram
    participant Agent as Human Agent
    participant ACS as Azure Communication Services
    participant App as Call Center App (Event Handler)
    participant RTMT as RTMiddleTier
    
    Agent->>ACS: Hangs up call
    ACS->>App: ParticipantsUpdated event
    App->>App: Check participants list
    App->>App: Agent phone not in list
    Note over App: Agent disconnected!
    App->>RTMT: request_ai_resumption()
    Note over RTMT: Sets _resumption_requested flag
```

**Event Processing** (`app.py::call_event_handler()`):

1. **Receive ParticipantsUpdated Event**:
   ```python
   ce.type == "Microsoft.Communication.ParticipantsUpdated"
   participants = ce.data.get("participants", [])
   ```

2. **Check if in Silent Observer Mode**:
   ```python
   if rtmt.is_silent_observer and rtmt.human_agent_connected:
   ```

3. **Verify Agent Disconnection**:
   - Get agent phone number from environment
   - Iterate through participants
   - Normalize phone numbers (remove +, spaces, dashes)
   - Compare to find if agent still present

4. **Trigger Resumption**:
   ```python
   if not agent_still_connected:
       rtmt.request_ai_resumption()
   ```

**State Transition:**
- `is_silent_observer` = Still True (will be cleared on resumption)
- `can_resume_conversation` = True
- `human_agent_connected` = False ✅
- `_resumption_requested` = True ✅

---

### Phase 5: AI Resumption

```mermaid
sequenceDiagram
    participant RTMT as RTMiddleTier (Resumption Loop)
    participant AI as OpenAI Realtime API
    participant Customer
    
    Note over RTMT: check_for_resumption() detects flag
    RTMT->>RTMT: _resumption_requested = True
    RTMT->>RTMT: resume_ai_conversation(server_ws)
    RTMT->>RTMT: _get_transcript_summary()
    RTMT->>AI: Send context message with transcript
    RTMT->>AI: Send response.create trigger
    AI->>Customer: "I'm back! I see you discussed..."
    AI->>Customer: Continues assisting customer
```

**Resumption Process** (`rtmt.py::resume_ai_conversation()`):

1. **Disable Silent Observer Mode**:
   ```python
   self.is_silent_observer = False
   self.human_agent_connected = False
   ```

2. **Prepare Context Message**:
   - Extract last 10 transcript entries
   - Format as readable conversation summary
   - Create system message with handover context

3. **Send to OpenAI**:
   ```python
   await server_ws.send_json({
       "type": "conversation.item.create",
       "item": {
           "type": "message",
           "role": "system",
           "content": [{"type": "text", "text": resumption_context}]
       }
   })
   ```

4. **Trigger AI Response**:
   ```python
   await server_ws.send_json({"type": "response.create"})
   ```

**State Final:**
- `is_silent_observer` = False ✅ (back to normal)
- `can_resume_conversation` = True (remains true)
- `human_agent_connected` = False
- `_resumption_requested` = False ✅ (cleared)

---

## Complete Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     CALL LIFECYCLE                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐    Customer requests    ┌─────────────────┐  │
│  │              │    human assistance     │                 │  │
│  │   NORMAL AI  │────────────────────────▶│  HUMAN HANDOVER │  │
│  │ CONVERSATION │                         │   IN PROGRESS   │  │
│  │              │                         │                 │  │
│  └──────────────┘                         └────────┬────────┘  │
│         ▲                                          │           │
│         │                                          │           │
│         │                                          ▼           │
│         │                                 ┌─────────────────┐  │
│         │                                 │                 │  │
│         │        Agent disconnects        │  SILENT OBSERVER│  │
│         │◀────────────────────────────────│      MODE       │  │
│         │        (AI Resumes)             │                 │  │
│         │                                 └─────────────────┘  │
│         │                                                       │
│         │                                                       │
│  ┌──────┴────────┐                                             │
│  │               │                                             │
│  │  AI RESUMED   │                                             │
│  │  WITH CONTEXT │                                             │
│  │               │                                             │
│  └───────────────┘                                             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Key Implementation Files

### 1. RTMiddleTier (`src/app/backend/rtmt.py`)

**Responsibilities:**
- Manage WebSocket connections to OpenAI
- Filter audio during silent observer mode
- Capture conversation transcripts
- Resume AI conversation on demand

**Key Methods:**
- `enable_silent_observer_mode()`: Activate silent mode after handover
- `request_ai_resumption()`: Set flag for resumption (called from event handler)
- `resume_ai_conversation(server_ws)`: Perform actual resumption
- `_add_to_transcript(role, text)`: Store conversation for context
- `_get_transcript_summary()`: Format transcript for AI context

**Key Flags:**
- `is_silent_observer`: Controls audio filtering
- `can_resume_conversation`: Enables resumption capability
- `human_agent_connected`: Tracks human presence
- `_resumption_requested`: Signals resumption needed

---

### 2. Human Handover Tool (`src/app/backend/tools/human_handover.py`)

**Responsibilities:**
- Execute call transfer to human agent
- Enable silent observer mode on success
- Handle transfer failures gracefully

**Key Logic:**
```python
if transfer_result.get("success", False):
    # Enable silent observer mode
    rtmt.enable_silent_observer_mode()
```

---

### 3. Call Event Handler (`src/app/app.py`)

**Responsibilities:**
- Process Azure Communication Services events
- Detect participant changes
- Trigger AI resumption when agent disconnects

**Key Event:** `Microsoft.Communication.ParticipantsUpdated`

**Logic Flow:**
1. Check if in silent observer mode
2. Parse participants list from event data
3. Search for agent phone number in participants
4. If agent not found: Call `rtmt.request_ai_resumption()`

---

## Configuration

### Environment Variables

```bash
# Agent phone number for transfer
AGENT_PHONE_NUMBER=+97451117331

# Azure Communication Services
ACS_CONNECTION_STRING=<your-acs-connection-string>
ACS_PHONE_NUMBER=<your-acs-phone-number>

# Azure OpenAI
AZURE_OPENAI_ENDPOINT=<your-openai-endpoint>
AZURE_OPENAI_DEPLOYMENT=<your-deployment-name>
```

---

## Error Handling

### Scenario 1: Transfer Fails
- Silent observer mode NOT activated
- AI continues normal conversation
- Error logged for troubleshooting

### Scenario 2: Agent Never Joins
- Silent observer mode activated after transfer initiated
- ParticipantsUpdated event will show agent never joined
- AI resumption triggered immediately

### Scenario 3: Multiple ParticipantsUpdated Events
- Only process when `is_silent_observer=True` and `human_agent_connected=True`
- Prevents false resumptions during normal calls

### Scenario 4: WebSocket Disconnection
- Forward_messages loop handles ConnectionResetError
- Resumption loop will terminate gracefully
- New call will start fresh state

---

## Performance Considerations

### Transcript Memory Management
- Maximum 100 entries stored
- Rolling window automatically maintained
- Each entry contains: role, text, timestamp

### Resumption Check Frequency
- Polls every 0.5 seconds (twice per second)
- Minimal CPU overhead
- Quick response time (max 500ms delay)

### Audio Filtering Efficiency
- Simple message type check
- O(1) complexity
- No buffering required

---

## Testing Scenarios

### Test 1: Normal Handover and Resumption
1. Call AI assistant
2. Request human agent
3. Verify AI goes silent
4. Agent handles customer
5. Agent hangs up
6. Verify AI resumes smoothly

### Test 2: Agent Never Answers
1. Transfer initiated
2. Agent phone rings but no answer
3. Verify AI resumes after timeout

### Test 3: Multiple Transfers
1. Transfer to agent
2. Agent transfers back
3. Verify state handling

### Test 4: Transcript Context
1. Long conversation with agent
2. Agent disconnects
3. Verify AI has context from human conversation

---

## Future Enhancements

### Potential Improvements
1. **Configurable Resumption Delay**: Add delay before AI speaks (e.g., 2-3 seconds)
2. **Sentiment Analysis**: Analyze human-customer conversation sentiment
3. **Transfer Reason Tracking**: Capture why customer requested human
4. **Agent Performance Metrics**: Track resolution rates, duration, etc.
5. **Multi-Agent Support**: Handle multiple agents in conference calls
6. **Manual Resumption Control**: Allow agents to signal AI to resume

---

## Troubleshooting

### AI Not Resuming After Agent Disconnect

**Check:**
1. `is_silent_observer` flag set to True after transfer
2. ParticipantsUpdated events being received
3. Agent phone number matches environment variable
4. `_resumption_requested` flag being set
5. `check_for_resumption()` loop running

**Logs to Review:**
- `HANDOVER_TOOL: Enabling AI silent observer mode`
- `CALL_TRACKING: Agent {phone} has disconnected`
- `RTMT: Resumption flag detected`
- `RTMT: AI conversation resumed successfully`

### AI Still Speaking During Human Conversation

**Check:**
1. `enable_silent_observer_mode()` called after transfer
2. Audio filtering logic in `_process_message_to_client()`
3. Message types being filtered correctly

**Logs to Review:**
- `RTMT: Silent observer mode - filtering response.audio.delta message`

### Transcript Not Being Captured

**Check:**
1. `conversation.item.created` events being processed
2. `_add_to_transcript()` being called
3. Transcript size not exceeding 100 entries

**Logs to Review:**
- Check for transcript-related debug logs in `_process_message_to_client()`

---

## Conclusion

This AI resumption feature provides a seamless experience for customers who need human assistance but then want to continue with AI. The implementation is:

- ✅ **Non-intrusive**: Silent observer mode doesn't disrupt human conversation
- ✅ **Context-aware**: AI receives transcript of human conversation
- ✅ **Reliable**: Event-driven architecture ensures prompt resumption
- ✅ **Efficient**: Minimal overhead with smart state management
- ✅ **Scalable**: Works with multiple concurrent calls

The system maintains conversation continuity while leveraging both human expertise and AI efficiency.
