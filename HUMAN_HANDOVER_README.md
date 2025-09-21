# Human Handover Implementation

## Overview

This implementation adds call transfer/human handover functionality to your Real-Time call center application. When a customer requests to speak with a human agent, the system can transfer the call to a configured agent phone number.

## Implementation Summary

### 🏗️ Architecture

The implementation follows the same pattern as the reference project with these key components:

1. **Call Utilities** (`src/app/backend/call_utils.py`)
   - Context enumerations for call states
   - Transfer function using Azure Communication Services
   - Hangup and error handling

2. **Event Handlers** (`src/app/backend/call_events.py`)
   - Transfer error callback handling
   - Event processing for ACS webhooks
   - Context-based flow control

3. **Configuration Models** (`src/app/config/models.py`)
   - Pydantic models for configuration validation
   - Agent phone number and bot identity settings

4. **TTS Prompts** (`src/app/backend/prompts.py`)
   - Randomized prompts for transfer scenarios
   - Handover, connection, and failure messages
   - Localized and branded messaging

5. **Human Handover Tool** (`src/app/backend/tools/human_handover.py`)
   - OpenAI function calling integration
   - Real-Time API compatible tool
   - Async transfer execution

6. **Updated ACS Integration** (`src/app/backend/acs.py`)
   - Enhanced with transfer support
   - Event handler integration
   - Tool management

### 🔧 Configuration

Create `config.yaml` based on `config.example.yaml`:

```yaml
conversation:
  agent_phone_number: "+1234567890"  # Agent's phone number
  bot_company: "Vodafone Customer Service"
  bot_name: "Vodafone Assistant"  
  bot_phone_number: "+0987654321"   # Your ACS phone number

acs_connection_string: "endpoint=https://your-acs.communication.azure.com/;accesskey=..."
acs_callback_url: "https://your-app.com/api/calls/events"
acs_media_streaming_url: "wss://your-app.com/api/calls/media"
```

### 🛠️ Integration with Real-Time API

1. **Add Tool Schema** to your Real-Time API configuration:
```json
{
  "type": "function",
  "function": {
    "name": "talk_to_human", 
    "description": "Transfer the customer to a human agent when they request to speak with a person",
    "parameters": {
      "type": "object",
      "properties": {},
      "required": []
    }
  }
}
```

2. **Handle Function Calls** in your Real-Time API handler:
```python
if function_name == "talk_to_human":
    handover_tool = acs_caller.get_handover_tool()
    result = await handover_tool.talk_to_human()
    return {"message": result.text}
```

### 📞 Call Flow

1. **Customer Request**: Customer says "I want to speak to a human"
2. **AI Recognition**: Real-Time API calls `talk_to_human` function
3. **Handover Message**: System plays TTS message like "I'll connect you to an agent"
4. **Transfer**: Call is transferred to configured agent phone number
5. **Error Handling**: If transfer fails, plays failure message and handles gracefully

### 🎯 Key Features

- **Seamless Integration**: Works with existing Real-Time API setup
- **Error Resilience**: Handles transfer failures gracefully
- **Randomized Prompts**: Natural-sounding handover messages
- **Event-Driven**: Responds to ACS transfer events
- **Configurable**: Easy to update agent phone numbers
- **Branded**: Uses your company name in messages

### 🚀 Testing Steps

1. **Local Setup**:
   ```bash
   cp config.example.yaml config.yaml
   # Edit config.yaml with your settings
   python example_human_handover.py  # Test configuration
   ```

2. **Deploy to Azure**:
   - Update your deployment with the new code
   - Ensure webhook URLs are accessible
   - Test with real phone numbers

3. **End-to-End Test**:
   - Call your bot phone number
   - Say "I want to speak to a human"
   - Verify transfer to agent phone number
   - Check logs for any errors

### 📁 Files Created/Modified

**New Files:**
- `src/app/backend/call_utils.py` - Transfer utilities
- `src/app/backend/call_events.py` - Event handlers  
- `src/app/backend/prompts.py` - TTS prompts
- `src/app/backend/tools/human_handover.py` - Main tool
- `src/app/config/models.py` - Configuration models
- `src/app/config/loader.py` - Config loading
- `src/app/config/__init__.py` - Package init
- `config.example.yaml` - Configuration template
- `example_human_handover.py` - Integration example

**Modified Files:**
- `src/app/backend/acs.py` - Enhanced with transfer support

### 🔍 Troubleshooting

**Transfer Not Working:**
- Check agent phone number format (+country code)
- Verify ACS permissions for transfers
- Check webhook URL accessibility

**Events Not Received:**
- Ensure callback URL is publicly accessible
- Check ACS webhook configuration
- Verify event handler registration

**TTS Issues:**
- Check prompts configuration
- Verify TTS service setup
- Test with simple messages first

### 📋 Next Steps

1. Test the configuration loading
2. Deploy to your Azure environment  
3. Test with real phone numbers
4. Monitor logs for any issues
5. Customize prompts for your brand

The implementation is now ready for testing! Let me know when you want to proceed with deployment and testing.
