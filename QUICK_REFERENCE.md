# Quick Reference - Real-Time Call Center

> **New here?** Start with [KNOWLEDGE_TRANSFER.md](./KNOWLEDGE_TRANSFER.md) for comprehensive documentation.

## 🚀 Quick Start

```bash
# Deploy a change
cd d:\Code\GitHub\erradimourad\realtime-callcenterv2
$timestamp = Get-Date -Format "yyyyMMddHHmmss"
docker build --no-cache -t cregf5hexqhuzr5.azurecr.io/web:$timestamp -f src/app/Dockerfile src/app
docker push cregf5hexqhuzr5.azurecr.io/web:$timestamp
az containerapp update --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --image cregf5hexqhuzr5.azurecr.io/web:$timestamp --revision-suffix my-change-$timestamp
```

## 📁 Project Structure

```
realtime-callcenterv2/
├── src/app/
│   ├── app.py                          # Main application (HTTP routes, WebSocket)
│   ├── backend/
│   │   ├── rtmt.py                     # OpenAI Realtime API integration
│   │   ├── acs.py                      # Azure Communication Services (phone calls)
│   │   ├── transcript_manager.py       # Transcript storage & broadcasting
│   │   ├── azure.py                    # Azure credentials
│   │   ├── helpers.py                  # Utility functions
│   │   └── tools/                      # AI function tools
│   │       ├── human_handover.py       # Transfer to human agent
│   │       ├── support_ticket.py       # Create support tickets
│   │       └── rag/ai_search.py        # Search knowledge base
│   ├── static/                         # Web UI files
│   │   ├── index.html                  # Main UI
│   │   ├── app.js                      # WebSocket client
│   │   └── transcript.js               # Transcript display
│   ├── system_prompt_vodafone_inbound.md   # AI personality (inbound)
│   ├── system_prompt_vodafone_outbound.md  # AI personality (outbound)
│   ├── requirements.txt                # Python dependencies
│   └── Dockerfile                      # Container definition
├── terraform/                          # Infrastructure as Code
├── scripts/                            # Deployment scripts
└── docs/
    ├── KNOWLEDGE_TRANSFER.md           # 📘 READ THIS FIRST
    └── TRANSCRIPT_REFACTORING.md       # Transcript system details
```

## 🔑 Key Files & Their Purpose

| File | Purpose | Modify When... |
|------|---------|----------------|
| **app.py** (865 lines) | Main app, routes, events | Adding endpoints, changing event handling |
| **rtmt.py** (804 lines) | OpenAI integration | Changing AI behavior, adding tools |
| **acs.py** (504 lines) | Phone call management | Changing call/transfer behavior |
| **transcript_manager.py** (409 lines) | Transcript system | Adding transcript features |
| **human_handover.py** (387 lines) | Agent transfer | Changing transfer logic |
| **system_prompt_*.md** | AI instructions | Changing AI personality/behavior |

## 🎯 Common Tasks

### Change AI Behavior
Edit: `src/app/system_prompt_vodafone_inbound.md`

### Add New AI Tool
1. Create: `src/app/backend/tools/my_tool.py`
2. Register in: `src/app/app.py` (around line 450)

### Enable/Disable Features
Environment variables:
- `ENABLE_TRANSCRIPT=true/false`
- `USE_AZURE_SEARCH=true/false`

### Change Transfer Mode
Edit: `src/app/backend/tools/human_handover.py`
```python
use_warm_transfer=True   # Warm: waits for agent to answer
use_warm_transfer=False  # Blind: immediate transfer
```

## 🐛 Quick Debugging

```bash
# View logs (last 100 lines)
az containerapp logs show --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --tail 100

# Search logs for specific issue
az containerapp logs show --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --tail 300 | Select-String "ERROR|Failed|transfer"

# Check current revision
az containerapp show --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --query "properties.latestRevisionName"

# Restart app
az containerapp revision restart --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02
```

## 📊 System Flow

```
Phone Call → ACS → app.py → rtmt.py → OpenAI → Customer
                      ↓         ↓
                 WebSocket  Transcripts → Web UI
```

## 🔗 Quick Links

- **Comprehensive Guide**: [KNOWLEDGE_TRANSFER.md](./KNOWLEDGE_TRANSFER.md)
- **Transcript Details**: [TRANSCRIPT_REFACTORING.md](./TRANSCRIPT_REFACTORING.md)
- **Azure Portal**: [portal.azure.com](https://portal.azure.com)
- **OpenAI Realtime API Docs**: [platform.openai.com/docs/guides/realtime](https://platform.openai.com/docs/guides/realtime)

## 🎓 Learning Path

1. ✅ Read KNOWLEDGE_TRANSFER.md (30 mins)
2. ✅ Review code structure
3. ✅ Make a test call and watch logs
4. ✅ Make a small change and deploy
5. ✅ Build a feature

## 📞 Need Help?

**Issue** | **Check**
----------|----------
Transfer not working | Search logs for "HANDOVER\|transfer", verify AGENT_PHONE_NUMBER
Transcripts not showing | Check WebSocket connection, verify ENABLE_TRANSCRIPT=true
AI not responding | Check "Silent observer" in logs, verify OpenAI credentials
Call drops immediately | Check MediaStreamingStarted event, verify callback URL

## 💡 Pro Tips

1. **Always check logs** after deploying
2. **Use semantic methods** for transcripts: `add_user_transcript()`, not `_add_to_transcript()`
3. **Test locally first** when possible
4. **Comment your code** - future you will thank you
5. **Small deployments** - easier to debug than big changes

---

**📘 For detailed documentation, see [KNOWLEDGE_TRANSFER.md](./KNOWLEDGE_TRANSFER.md)**
