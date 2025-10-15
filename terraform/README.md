# Terraform Deployment for Azure Realtime Call Center Solution

This directory contains Terraform templates to deploy the complete infrastructure for the Azure Realtime Call Center solution with AI-powered voice capabilities.

## 📋 Prerequisites

1. **Terraform**: Version 1.5.0 or higher
   ```powershell
   # Install on Windows
   winget install Hashicorp.Terraform
   
   # Verify installation
   terraform version
   ```

2. **Azure CLI**: Authenticated with appropriate permissions
   ```powershell
   az login
   az account set --subscription <subscription-id>
   ```

3. **Permissions Required**:
   - Contributor role on the subscription or resource group
   - User Access Administrator role (for role assignments)

## 🏗️ Architecture

This Terraform template deploys the following Azure resources:

| Resource Type | Purpose |
|--------------|---------|
| **Resource Group** | Container for all resources |
| **Azure OpenAI** | GPT-4o Realtime API for voice conversations |
| **Azure Communication Services** | Phone number and calling capabilities |
| **Container Apps Environment** | Hosting environment for the application |
| **Container Registry** | Docker image storage |
| **Azure AI Search** | Vector search and RAG capabilities |
| **Storage Account** | Document storage and embeddings |
| **Application Insights** | Monitoring and telemetry |
| **Log Analytics** | Centralized logging |
| **Managed Identity** | Secure authentication between services |

## 🚀 Quick Start

### 1. Configure Variables

Copy the example variables file and customize:

```powershell
cd terraform
copy terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` with your values:

```hcl
environment_name = "my-callcenter"
location         = "swedencentral"
principal_id     = "YOUR-USER-PRINCIPAL-ID"  # Get with: az ad signed-in-user show --query id -o tsv
```

### 2. Initialize Terraform

```powershell
terraform init
```

This downloads the required providers:
- `azurerm` - Azure Resource Manager
- `azapi` - Azure API for resources not yet in azurerm
- `random` - Generate unique resource names

### 3. Validate Configuration

```powershell
terraform validate
```

### 4. Preview Changes

```powershell
terraform plan
```

Review the planned changes carefully. You should see ~25-30 resources to be created.

### 5. Deploy Infrastructure

```powershell
terraform apply
```

Type `yes` when prompted to confirm the deployment.

⏱️ **Deployment Time**: Approximately 10-15 minutes

### 6. View Outputs

After deployment, view the configuration values:

```powershell
# View all outputs
terraform output

# View specific sensitive output
terraform output -raw acs_connection_string
terraform output -raw azure_openai_api_key
```

### 7. Save Configuration for Application

Export outputs to a configuration file for the application:

```powershell
# PowerShell script to generate .env file
$outputs = terraform output -json | ConvertFrom-Json

@"
AZURE_OPENAI_ENDPOINT=$(terraform output -raw azure_openai_endpoint)
AZURE_OPENAI_API_KEY=$(terraform output -raw azure_openai_api_key)
AZURE_OPENAI_COMPLETION_DEPLOYMENT_NAME=$(terraform output -raw azure_openai_completion_deployment_name)
AZURE_OPENAI_VERSION=$(terraform output -raw azure_openai_version)
ACS_CONNECTION_STRING=$(terraform output -raw acs_connection_string)
ACS_ENDPOINT=$(terraform output -raw acs_endpoint)
AZURE_SEARCH_ENDPOINT=$(terraform output -raw azure_search_endpoint)
AZURE_STORAGE_ACCOUNT=$(terraform output -raw azure_storage_account)
AZURE_CONTAINER_REGISTRY_ENDPOINT=$(terraform output -raw azure_container_registry_endpoint)
APPLICATIONINSIGHTS_CONNECTION_STRING=$(terraform output -raw applicationinsights_connection_string)
"@ | Out-File -FilePath ../.env -Encoding utf8
```

## 📝 Configuration Options

### Key Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `environment_name` | Environment identifier | `callcenter-env` | ✅ |
| `location` | Primary Azure region | `swedencentral` | ✅ |
| `principal_id` | Your Azure AD user ID | `""` | ⚠️ Recommended |
| `ai_resource_location` | OpenAI location | Same as `location` | ❌ |
| `search_service_sku_name` | AI Search SKU | `standard` | ❌ |
| `enable_dedicated_workload_profiles` | Use dedicated Container Apps | `true` | ❌ |

⚠️ **Important**: Set `principal_id` to grant yourself access to deployed resources. Get it with:
```powershell
az ad signed-in-user show --query id -o tsv
```

### Workload Profile Options

For Container Apps, you can choose different sizes:

| Profile | vCPU | Memory | Use Case |
|---------|------|--------|----------|
| **D4** (default) | 4 | 16 GiB | Development/Small production |
| **D8** | 8 | 32 GiB | Medium production |
| **D16** | 16 | 64 GiB | Large production |
| **D32** | 32 | 128 GiB | Enterprise scale |

Configure in `terraform.tfvars`:
```hcl
workload_profile_type          = "D8"
workload_profile_minimum_count = 2
workload_profile_maximum_count = 5
```

### Azure AI Search SKU Options

| SKU | Use Case | Limits |
|-----|----------|--------|
| `free` | Development only | 50 MB, 3 indexes |
| `basic` | Small production | 2 GB, 15 indexes |
| `standard` | **Recommended** | 25 GB, 50 indexes |
| `standard2` | High scale | 100 GB, 200 indexes |
| `standard3` | Enterprise | 200 GB, 200 indexes |

## 🔐 Security & Access

The template automatically configures:

1. **Managed Identity**: All Azure services use managed identity (no keys needed)
2. **RBAC**: Role assignments for secure access between services
3. **Private Access**: Storage and search use Azure AD authentication
4. **Key Vault**: (Optional) Can be added for additional secret management

### Role Assignments Created

- Container Apps → OpenAI: `Cognitive Services OpenAI User`
- Container Apps → Storage: `Storage Blob Data Reader`
- Container Apps → Search: `Search Service Contributor`, `Search Index Data Contributor`
- Container Apps → ACR: `AcrPull`
- Search → Storage: `Storage Blob Data Reader` (for vectorization)
- Your User → All Services: Admin roles (if `principal_id` is set)

## 📦 Post-Deployment Steps

### 1. Get Phone Number

Azure Communication Services doesn't auto-provision phone numbers. Get one:

```powershell
# List available phone numbers
az communication phonenumber list --resource-group $(terraform output -raw azure_resource_group) \
  --communication-services-name $(terraform output -raw acs_service_name)

# Or provision through Azure Portal
```

📌 **Portal Steps**:
1. Go to Azure Portal → Azure Communication Services
2. Select your ACS resource
3. Click "Phone numbers" → "Get"
4. Choose country, number type, and features
5. Complete purchase

### 2. Upload Documents for RAG

Upload PDF documents to the storage container:

```powershell
$storageAccount = terraform output -raw azure_storage_account
$container = terraform output -raw azure_storage_container

az storage blob upload --account-name $storageAccount `
  --container-name $container `
  --file "../data/Vodafone Qatar Products & Services Sales Reference Guide.pdf" `
  --name "vodafone-guide.pdf" `
  --auth-mode login
```

### 3. Create Search Index

The search index needs to be created separately. Use the PowerShell script:

```powershell
cd ../infra/scripts
./setupindex.ps1 `
  -searchServiceName $(terraform output -raw azure_search_service_name) `
  -indexName "voicerag-intvect" `
  -dataSourceContainerName $(terraform output -raw azure_storage_container)
```

### 4. Build and Deploy Container

```powershell
# Get registry login server
$registryServer = terraform output -raw azure_container_registry_endpoint

# Build and push image
cd ../../src/app
az acr build --registry $(terraform output -raw azure_container_registry_name) `
  --image web:latest .

# Deploy to Container Apps
az containerapp create `
  --name callcenterapp `
  --resource-group $(terraform output -raw azure_resource_group) `
  --environment $(terraform output -raw azure_container_environment_name) `
  --image "$registryServer/web:latest" `
  --target-port 8000 `
  --ingress external `
  --user-assigned $(terraform output -raw azure_client_id) `
  --env-vars @env-vars.json
```

## 🧹 Cleanup

To destroy all resources:

```powershell
terraform destroy
```

⚠️ **Warning**: This will permanently delete all resources and data. Make sure to backup any important data first.

## 🔄 Updating Infrastructure

To update existing infrastructure:

1. Modify variables in `terraform.tfvars`
2. Run `terraform plan` to preview changes
3. Run `terraform apply` to apply changes

Terraform will only modify resources that have changed.

## 📊 State Management

### Local State (Default)

By default, Terraform stores state locally in `terraform.tfstate`. This works for single-user scenarios.

⚠️ **Warning**: Do not commit `terraform.tfstate` to git (it's in `.gitignore`)

### Remote State (Recommended for Teams)

For team environments, use Azure Storage for state:

1. Create a storage account for Terraform state:
   ```powershell
   az group create --name rg-terraform-state --location swedencentral
   az storage account create --name stterraformstate123 --resource-group rg-terraform-state --sku Standard_LRS
   az storage container create --name tfstate --account-name stterraformstate123
   ```

2. Add backend configuration to `main.tf`:
   ```hcl
   terraform {
     backend "azurerm" {
       resource_group_name  = "rg-terraform-state"
       storage_account_name = "stterraformstate123"
       container_name       = "tfstate"
       key                  = "callcenter.tfstate"
     }
   }
   ```

3. Initialize with remote backend:
   ```powershell
   terraform init -migrate-state
   ```

## 🆘 Troubleshooting

### Error: Insufficient quota

**Problem**: Azure quota exceeded for specific resources (e.g., vCPU cores)

**Solution**: Request quota increase in Azure Portal → Subscriptions → Usage + quotas

### Error: OpenAI model not available

**Problem**: GPT-4o Realtime Preview not available in selected region

**Solution**: Set `ai_resource_location` to a supported region:
```hcl
ai_resource_location = "eastus2"  # or "swedencentral"
```

### Error: Container Registry authentication failed

**Problem**: Managed identity doesn't have ACR pull permissions

**Solution**: Verify role assignment:
```powershell
az role assignment list --assignee $(terraform output -raw azure_client_id) --scope $(az acr show -n $(terraform output -raw azure_container_registry_name) --query id -o tsv)
```

### Error: Search service SKU not available

**Problem**: Selected SKU not available in region

**Solution**: Use `basic` or `standard` SKU, or change region

## 📚 Additional Resources

- [Azure OpenAI Realtime API Documentation](https://learn.microsoft.com/azure/ai-services/openai/realtime-audio)
- [Azure Communication Services Documentation](https://learn.microsoft.com/azure/communication-services/)
- [Terraform Azure Provider Documentation](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Container Apps Documentation](https://learn.microsoft.com/azure/container-apps/)

## 🤝 Support

For issues specific to:
- **Terraform template**: Open an issue in this repository
- **Azure services**: Contact Azure Support
- **Application code**: See main README.md

## 📄 License

See LICENSE.md in the root directory.
