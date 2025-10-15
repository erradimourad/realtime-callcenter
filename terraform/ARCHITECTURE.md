# Azure Realtime Call Center - Terraform Architecture

## 🏗️ Resource Dependency Graph

```
┌─────────────────────────────────────────────────────────────────┐
│                     Azure Subscription                           │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                    Resource Group                           │ │
│  │                  Tags: azd-env-name, app                    │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │           User Assigned Managed Identity              │  │ │
│  │  │         (id-api-agents)                               │  │ │
│  │  │  • Client ID: Used by Container Apps                  │  │ │
│  │  │  • Principal ID: Used for RBAC                        │  │ │
│  │  └────┬──────────────────────────────────────────────────┘  │ │
│  │       │                                                      │ │
│  │       │ (granted access to all services)                    │ │
│  │       │                                                      │ │
│  │  ┌────┴──────────────────────────────────────────────────┐  │ │
│  │  │                 Monitoring Stack                       │  │ │
│  │  │  ┌──────────────────────────────────────────────────┐ │  │ │
│  │  │  │        Log Analytics Workspace                    │ │  │ │
│  │  │  │        (log-{token})                              │ │  │ │
│  │  │  │  • Retention: 30 days                             │ │  │ │
│  │  │  │  • SKU: PerGB2018                                 │ │  │ │
│  │  │  └────┬─────────────────────────────────────────────┘ │  │ │
│  │  │       │                                                 │  │ │
│  │  │  ┌────▼─────────────────────────────────────────────┐ │  │ │
│  │  │  │        Application Insights                       │ │  │ │
│  │  │  │        (appi-{token})                             │ │  │ │
│  │  │  │  • Type: web                                      │ │  │ │
│  │  │  │  • Outputs: Connection String                    │ │  │ │
│  │  │  └──────────────────────────────────────────────────┘ │  │ │
│  │  └────────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │            Container Apps Environment                 │  │ │
│  │  │            (cae-{token})                              │  │ │
│  │  │  • Linked to Log Analytics                           │  │ │
│  │  │  • Optional: Dedicated Workload Profile (D4-D32)     │  │ │
│  │  │  • Scaling: Min 1 - Max 3 instances                  │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │            Container Registry                         │  │ │
│  │  │            (cr{token})                                │  │ │
│  │  │  • SKU: Standard                                      │  │ │
│  │  │  • Admin: Disabled (uses managed identity)           │  │ │
│  │  │  • RBAC: Managed Identity → AcrPull                  │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │           Azure OpenAI Service                        │  │ │
│  │  │           (oai-{token})                               │  │ │
│  │  │  ┌────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Model Deployment 1:                            │  │  │ │
│  │  │  │  gpt-4o-realtime-preview                        │  │  │ │
│  │  │  │  • SKU: GlobalStandard                          │  │  │ │
│  │  │  │  • Capacity: 1                                  │  │  │ │
│  │  │  └────────────────────────────────────────────────┘  │  │ │
│  │  │  ┌────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Model Deployment 2:                            │  │  │ │
│  │  │  │  text-embedding-3-large                         │  │  │ │
│  │  │  │  • SKU: Standard                                │  │  │ │
│  │  │  │  • Capacity: 30                                 │  │  │ │
│  │  │  └────────────────────────────────────────────────┘  │  │ │
│  │  │  • RBAC: Managed Identity → OpenAI User             │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │           Storage Account                             │  │ │
│  │  │           (st{token})                                 │  │ │
│  │  │  • Type: StorageV2                                    │  │ │
│  │  │  • Replication: LRS                                   │  │ │
│  │  │  • Blob Retention: 2 days                            │  │ │
│  │  │  ┌────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Container: content                             │  │  │ │
│  │  │  │  • For RAG documents                            │  │  │ │
│  │  │  └────────────────────────────────────────────────┘  │  │ │
│  │  │  ┌────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Container: prompt                              │  │  │ │
│  │  │  │  • For prompt templates                         │  │  │ │
│  │  │  └────────────────────────────────────────────────┘  │  │ │
│  │  │  • RBAC: Managed Identity → Blob Reader             │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │          Azure AI Search Service                      │  │ │
│  │  │          (srch-{token})                               │  │ │
│  │  │  • SKU: standard (configurable)                       │  │ │
│  │  │  • Replicas: 1                                        │  │ │
│  │  │  • Partitions: 1                                      │  │ │
│  │  │  • Auth: Azure AD (local auth disabled)              │  │ │
│  │  │  • Identity: System-assigned (for storage access)    │  │ │
│  │  │  • RBAC: Managed Identity → Contributor              │  │ │
│  │  │  • RBAC: Search Identity → Storage Blob Reader       │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │     Azure Communication Services                      │  │ │
│  │  │     (acs-{token})                                     │  │ │
│  │  │  • Data Location: United States                       │  │ │
│  │  │  • Resource Type: Global                              │  │ │
│  │  │  • Outputs: Connection String, Endpoint              │  │ │
│  │  │  • Note: Phone number provisioned separately         │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  │                                                              │ │
│  └──────────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────────┘
```

## 🔐 RBAC Role Assignments

```
┌─────────────────────────────────────────────────────────────────┐
│                  Role Based Access Control                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  Managed Identity (id-api-agents) has access to:                │
│  ├─ Container Registry          → AcrPull                       │
│  ├─ Azure OpenAI                → Cognitive Services OpenAI User│
│  ├─ Storage Account             → Storage Blob Data Reader      │
│  ├─ Azure AI Search             → Search Service Contributor    │
│  └─ Azure AI Search             → Search Index Data Contributor │
│                                                                   │
│  Search Service (system identity) has access to:                │
│  └─ Storage Account             → Storage Blob Data Reader      │
│     (enables integrated vectorization)                           │
│                                                                   │
│  User Principal (if provided) has access to:                    │
│  ├─ Azure OpenAI                → Cognitive Services OpenAI User│
│  ├─ Storage Account             → Storage Blob Data Contributor │
│  ├─ Azure AI Search             → Search Service Contributor    │
│  ├─ Azure AI Search             → Search Index Data Reader      │
│  └─ Azure AI Search             → Search Index Data Contributor │
│                                                                   │
└───────────────────────────────────────────────────────────────────┘
```

## 📊 Data Flow Diagram

```
┌──────────────┐         ┌──────────────────────────────────────┐
│   Phone      │  PSTN   │   Azure Communication Services       │
│   Call       ├────────▶│   • Receives phone call              │
└──────────────┘         │   • Streams audio via WebSocket      │
                         └────────┬─────────────────────────────┘
                                  │ Audio Stream (WebSocket)
                                  │
                         ┌────────▼─────────────────────────────┐
                         │   Container App (Python)              │
                         │   • Handles WebSocket connections     │
                         │   • Processes audio streams           │
                         └────┬───────────────────┬──────────────┘
                              │                   │
                    ┌─────────▼──────┐   ┌────────▼──────────┐
                    │  Azure OpenAI  │   │  Azure AI Search  │
                    │  Realtime API  │   │  (RAG)            │
                    │  • STT         │   │  • Vector search  │
                    │  • LLM         │   │  • Semantic       │
                    │  • TTS         │   └───────▲───────────┘
                    └────────────────┘           │
                                                 │
                                        ┌────────┴───────────┐
                                        │  Storage Account   │
                                        │  • PDF documents   │
                                        │  • Embeddings      │
                                        └────────────────────┘

                         ┌─────────────────────────────────────┐
                         │   Application Insights              │
                         │   • Logs all interactions           │
                         │   • Performance metrics             │
                         │   • Error tracking                  │
                         └─────────────────────────────────────┘
```

## 🔢 Resource Count by Category

| Category | Resources | Description |
|----------|-----------|-------------|
| **Identity & Access** | 1 | User-assigned managed identity |
| **Monitoring** | 2 | Log Analytics, App Insights |
| **Compute** | 2 | Container Apps Env, Container Registry |
| **AI Services** | 3 | OpenAI account + 2 model deployments |
| **Storage** | 3 | Storage account + 2 containers |
| **Search** | 1 | Azure AI Search service |
| **Communication** | 1 | Azure Communication Services |
| **RBAC** | 10+ | Role assignments |
| **Data Sources** | 1 | Client config data source |
| **Total** | **25+** | Complete infrastructure |

## 💰 Cost Drivers (Estimated)

```
┌────────────────────────────────────────────────────────────────┐
│                      Monthly Cost Breakdown                     │
├────────────────────────────────────────────────────────────────┤
│                                                                  │
│  🔴 High Impact (>$100/month):                                  │
│  ├─ Azure OpenAI API Calls         $$$$$                       │
│  │  └─ GPT-4o Realtime: ~$60/1M tokens                         │
│  ├─ Container Apps (Dedicated D4)  $$$                          │
│  │  └─ ~$0.198/hour (~$145/month per instance)                 │
│  └─ Azure AI Search (Standard)     $$                           │
│     └─ ~$250/month base                                         │
│                                                                  │
│  🟡 Medium Impact ($10-$100/month):                             │
│  ├─ Storage Account                $                            │
│  │  └─ Depends on data volume                                  │
│  ├─ Application Insights           $                            │
│  │  └─ Based on ingestion volume                               │
│  └─ Communication Services         $                            │
│     └─ Per-minute calling charges                               │
│                                                                  │
│  🟢 Low Impact (<$10/month):                                    │
│  ├─ Log Analytics                  $                            │
│  ├─ Container Registry             $                            │
│  └─ Managed Identity               FREE                         │
│                                                                  │
│  Total Estimated (Low usage):      $150-300/month               │
│  Total Estimated (Medium usage):   $500-1000/month              │
│  Total Estimated (High usage):     $1500+/month                 │
│                                                                  │
└────────────────────────────────────────────────────────────────┘
```

## 🌐 Regional Deployment

```
Primary Region: {var.location} (e.g., swedencentral)
    ├─ Resource Group
    ├─ Container Apps Environment
    ├─ Container Registry
    ├─ Storage Account
    ├─ Monitoring Stack
    └─ [Optional] Azure AI Search

AI Region: {var.ai_resource_location} (e.g., eastus2)
    └─ Azure OpenAI Service
       ├─ GPT-4o Realtime model
       └─ Text Embedding model

Global Resources:
    └─ Azure Communication Services
       (Data Location: United States)
```

## 📝 Configuration Flow

```
1. terraform.tfvars          2. Terraform Apply
   ┌───────────────┐            ┌──────────────┐
   │ Variables:    │            │ Creates:     │
   │ • env_name    ├───────────▶│ • 25 resources
   │ • location    │            │ • 10 RBACs   │
   │ • principal   │            │ • Outputs    │
   └───────────────┘            └──────┬───────┘
                                       │
3. export-config.ps1                   │
   ┌───────────────┐                   │
   │ Generates:    │◀──────────────────┘
   │ • .env file   │
   │ • env vars    │
   │ • summary     │
   └───────┬───────┘
           │
4. Container App Deployment
   ┌───────────────┐
   │ Uses:         │
   │ • Image       │
   │ • Env vars    │
   │ • Identity    │
   └───────────────┘
```

## 🚀 Deployment Timeline

```
┌─────────────────────────────────────────────────────────────────┐
│                    Deployment Timeline                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  00:00  terraform init          [████████] ~30 sec              │
│  00:30  terraform validate      [████████] ~5 sec               │
│  00:35  terraform plan          [████████] ~30 sec              │
│  01:05  terraform apply         [████████████████████████████]  │
│                                            ~10-15 min            │
│  15:00  export-config.ps1       [████████] ~10 sec              │
│  15:10  ✅ Infrastructure Ready!                                 │
│                                                                   │
│  Post-Deployment (Manual):                                       │
│  • Provision phone number       ~5 min                          │
│  • Upload documents             ~5 min                          │
│  • Create search index          ~10 min                         │
│  • Build & deploy app           ~15 min                         │
│                                                                   │
│  Total Time to Running App:     ~50-60 minutes                  │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

## 🎯 Success Indicators

After successful deployment, verify:

```
✅ Azure Portal:
   ├─ Resource Group created with 15+ resources
   ├─ All resources in "Running" or "Succeeded" state
   ├─ No deployment errors in Activity Log
   └─ Tags applied correctly

✅ Terraform:
   ├─ terraform state list shows 25+ resources
   ├─ terraform output shows all values
   └─ No errors in terraform.log

✅ Access:
   ├─ Can login to Container Registry
   ├─ Can query Azure AI Search (test in portal)
   ├─ Can see telemetry in Application Insights
   └─ Communication Services shows in portal

✅ Configuration:
   ├─ .env file generated with all variables
   ├─ container-app-env-vars.json created
   └─ All sensitive outputs retrievable
```

---

**Architecture Visualization Complete!** 🎨

This diagram provides:
- Resource hierarchy and dependencies
- RBAC role assignments
- Data flow through the system
- Cost breakdown
- Deployment timeline
- Success verification checklist
