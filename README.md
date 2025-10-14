# Vodafone Qatar AI Call Center Solution

AI-powered call center solution specifically designed for **Vodafone Qatar** customer service operations. This solution uses Azure OpenAI Realtime API and Azure Communication Services to provide intelligent voice-based customer support through the **"Drop"** AI agent.

![Screenshot](assets/screenshot.png)

#### Features:

- **Vodafone-branded AI Agent "Drop"** for customer interactions
- **Dual personas**: Inbound customer service & outbound sales
- **Personalized customer profiles** with usage patterns and upselling opportunities  
- **Real-time voice conversations** via web interface or telephone
- **Human agent handover** for complex queries with AI resumption capability
- **AI Silent Observer Mode**: AI monitors human-customer conversations and resumes if agent disconnects
- **Support ticket creation** and case management
- **Arabic and English** language support
- **Vodafone product knowledge** (Postpaid+, Unlimited+, GigaHome, etc.)

#### What can customers ask?

The AI agent "Drop" is trained on Vodafone Qatar's complete product portfolio and can help with:

> What Postpaid+ plans do you have and which one fits my usage?

> I'm traveling to Dubai next week, what roaming options do I have?

> My bill is higher than usual this month, can you explain why?

> I want to upgrade my plan, what do you recommend for heavy social media usage?

## Get it running

### Set up the Azure Environment

To run this application, you can provision the resources to your Azure Subscription using the Azure Developer CLI.

From your command line:

```bash
# Login to the Azure Developer CLI
azd auth login

# Provision all the resources with the azure dev cli
# The following values should work:
# location=northeurope
# aiResourceLocation=swedencentral
azd up
```

#### Azure Communication Services

At the moment, the configuration of Azure Communication Services phone number is not automated. So you will need to follow the following steps manually.

1. Go to the [Azure Portal](https://portal.azure.com) and navigate to the Azure Communication Services resource that has been created
1. In the left menu, select **Phone numbers** and then click the **Get** button
1. Select a Country or region and choose **Toll free** as your number type
1. Follow the instructions to purchase a phone number
1. Add an `ACS_SOURCE_NUMBER=+xxx` environment variable to the `.azure/xxx/.env` file with the phone number

   **Note:** The phone number must be in E.164 format, e.g. `+49123456789`. When copying it from the Azure Portal using the copy button, it will be in the right format.

   <img src="assets/copy-number-hint.png" width="400" />

### Deploy the application

To deploy the application, you can use the script provided in the `azd-hooks` folder. This script will build and deploy the user interface and the backend API. Before running the script, make sure you have the Azure CLI and the Azure Communication Services extension installed.

```bash
az extension add --name communication
```

Run the script with the following commands:

```bash
# Get and set the value for AZURE_ENV_NAME
source <(azd env get-values | grep AZURE_ENV_NAME)

# Building and deploying the user interface and the backend API
bash ./azd-hooks/deploy.sh app $AZURE_ENV_NAME
```

When successful, you will see the following output with the URL of the deployed application:

```
Deployment complete. Application URI: <YOUR_APP>.azurecontainerapps.io
```

## Cloud Infrastructure

![Azure Architecture](assets/architecture.png)

## Local Development

Running this application locally, still requires some Azure Services in the cloud, so make sure to [set up the Azure environment](#set-up-the-azure-environment) first.

### Setup the local environment

If you are running this application locally, for the first time, we recommend setting up a Python environment. This only needs to be done once.

```bash
python -m venv .venv
```

Activate the local Python environment.

```bash
source .venv/bin/activate
```

Install the packages

```bash
pip install -r src/app/requirements.txt
```

Set the environment variables.

```bash
source <(azd env get-values)
azd env get-values >> .env
```

### Start the application

Start the ngrok server.

> **Hint:** We use [ngrok](https://ngrok.com/) to tunnel `localhost` to a publically available URL while developing. This is needed, as Azure Communication Services need a URL for the callbacks and to send the voice packages to. This can not be `localhost` and must be reachable from Azure Communication Services. For the first time, you might need to install ngrok and create a free account.

```bash
ngrok http http://localhost:8765
```

Override the callback urls with your ngrok url (Example: `f782-188-92-253-99.ngrok-free.app`)

For Bash:

```bash
export ACS_CALLBACK_PATH="https://<YOUR_NGROK_URL>/acs"
export ACS_MEDIA_STREAMING_WEBSOCKET_PATH="wss://<YOUR_NGROK_URL>/realtime-acs"
```

For PowerShell:

```pwsh
setx ACS_CALLBACK_PATH="https://<YOUR_NGROK_URL>/acs"
setx ACS_MEDIA_STREAMING_WEBSOCKET_PATH="wss://<YOUR_NGROK_URL>/realtime-acs"
```

Start the application

```bash
python src/app/app.py
```

## Customization

You can customize the knowledge base and the system prompt of the bot.

### Knowledge base

The knowledge base is stored in the `data` folder. After running the deployment script, the contents of this folder will be copied to the Azure Storage Account from where it is indexed and vectorized in the Azure AI Search service.

To customize the knowledge base, you can add or remove files from the `data` folder and [re-run the deployment script](#deploy-the-application).

### System prompt

By default, the [hardcoded system prompt](src/app/system_prompt.md) is used. You can customize the system prompt by placing a file named `system_prompt.md` in the `prompt` container of the Azure Storage Account. If this file exists, it will be used instead of the hardcoded system prompt.

---

## AI Resumption Feature

### Overview

This solution includes an advanced **AI resumption capability** that provides seamless customer experience when human handover occurs. When a customer requests to speak with a human agent, the AI doesn't simply disconnect—it enters "silent observer mode" to monitor the conversation and can resume if the agent disconnects.

### How It Works

#### 1. Normal AI Conversation
The AI agent "Drop" handles customer inquiries using natural language processing and Vodafone's knowledge base.

#### 2. Human Handover Request
When the customer requests human assistance or the AI determines it cannot help further, it triggers the `talk_to_human` tool which:
- Transfers the call to a configured human agent phone number
- Plays a handover message to the customer
- Automatically enables **silent observer mode**

#### 3. Silent Observer Mode
During this phase:
- ✅ AI continues listening to the conversation between human agent and customer
- ✅ AI captures full transcript of the conversation
- ✅ AI audio output is filtered (customer only hears the human agent)
- ✅ WebSocket connection to OpenAI remains active
- ✅ AI builds context understanding from human conversation

#### 4. Human Disconnect Detection
The system monitors Azure Communication Services `ParticipantsUpdated` events:
- Tracks all participants in the call
- Detects when human agent phone number leaves the call
- Customer remains connected to the AI system

#### 5. AI Resumption
When agent disconnects, the AI automatically:
- Exits silent observer mode
- Reviews transcript of human conversation (last 10 entries)
- Generates smooth transition message
- Resumes conversation with full context: *"I'm back! I see you discussed [topic] with our agent..."*

### Benefits

- **Seamless Experience**: No awkward handoffs or disconnections
- **Context Preservation**: AI understands what was discussed with human agent
- **Redundancy**: If agent is unavailable or disconnects, customer still gets help
- **Flexibility**: Works for both planned transfers and unexpected disconnections
- **Natural Transitions**: AI acknowledges the handover naturally

### Configuration

Set the human agent phone number in your environment:

```bash
export AGENT_PHONE_NUMBER="+97451117331"  # E.164 format required
```

### Technical Details

For comprehensive technical documentation including flow diagrams, state management, and troubleshooting, see [AI_RESUMPTION_FLOW.md](AI_RESUMPTION_FLOW.md).

**Key Components:**
- **RTMiddleTier** (`src/app/backend/rtmt.py`): Manages silent observer mode and AI resumption
- **Human Handover Tool** (`src/app/backend/tools/human_handover.py`): Initiates transfer and silent mode
- **Call Event Handler** (`src/app/app.py`): Detects participant changes and triggers resumption

---

## Contributors

(alphabetical order)

- [Carlos Raul Garcia](https://www.linkedin.com/in/carlosgarcialalicata/)
- [Sasa Juratovic](https://www.linkedin.com/in/sasajuratovic/)
- [Richard Lagrange](https://www.linkedin.com/in/richard-lagrange/)
- [Sanjay Singh](https://www.linkedin.com/in/san360/)
- [Robin-Manuel Thiel](https://www.linkedin.com/in/robinmanuelthiel/)
- [Yimi Wang](https://www.linkedin.com/in/yimiwang/)

## Related content

Based on this solution accelerator: [on-the-road copilot](https://github.com/Azure-Samples/on-the-road-copilot)

---

**Trademarks:** This project may contain trademarks or logos for projects, products, or services. Authorized use of Microsoft trademarks or logos is subject to and must follow [Microsoft’s Trademark & Brand Guidelines](https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks/usage/general). Use of Microsoft trademarks or logos in modified versions of this project must not cause confusion or imply Microsoft sponsorship. Any use of third-party trademarks or logos are subject to those third-party’s policies.
