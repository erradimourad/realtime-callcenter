# Deployment Guide: vodafone-sdbx-tf Environment

This guide will walk you through deploying the Vodafone Call Center infrastructure using Terraform with the `vodafone-sdbx-tf` environment name.

## Prerequisites

✅ Azure CLI installed and authenticated
✅ Terraform installed (v1.0+)
✅ PowerShell (for automation scripts)
✅ Docker Desktop running (for container build/push)

## Step 1: Get Your Principal ID

Your principal ID is needed to grant you access to the created resources.

```powershell
# Get your Azure AD user principal ID
$principalId = az ad signed-in-user show --query id -o tsv
Write-Host "Your Principal ID: $principalId"
```

Copy this value - you'll need it in the next step.

## Step 2: Configure terraform.tfvars

The `terraform.tfvars` file has been pre-configured for vodafone-sdbx-tf, but you need to add your principal ID:

```powershell
cd terraform

# Edit the file and add your principal_id
notepad terraform.tfvars
```

Find this line:
```terraform
principal_id = ""  # You need to fill this in
```

Replace it with:
```terraform
principal_id = "YOUR_PRINCIPAL_ID_FROM_STEP_1"
```

Save and close the file.

## Step 3: Initialize Terraform

```powershell
# Initialize Terraform (downloads providers)
terraform init
```

Expected output:
```
Terraform has been successfully initialized!
```

## Step 4: Preview the Deployment

```powershell
# See what will be created (dry run)
terraform plan
```

This will show you all 25+ resources that will be created.

## Step 5: Deploy Infrastructure

```powershell
# Deploy all Azure resources
terraform apply
```

When prompted, type `yes` to confirm.

⏱️ **This will take 10-15 minutes** to complete.

Expected resources to be created:
- ✅ Resource Group: `rg-vodafone-sdbx-tf-001`
- ✅ Container Registry: `crvfsbxtf{random}`
- ✅ Container Apps Environment: `cae-vfsbxtf{random}`
- ✅ Azure OpenAI: `oai-vfsbxtf{random}`
- ✅ Azure AI Search: `srch-vfsbxtf{random}`
- ✅ Communication Services: `acs-vfsbxtf{random}`
- ✅ Storage Account: `stvfsbxtf{random}`
- ✅ Application Insights
- ✅ Log Analytics Workspace
- ✅ 10 RBAC role assignments
- ✅ And more...

## Step 6: Export Configuration

After deployment completes, export all the configuration values needed by the application:

```powershell
# Generate .env file with all configuration
./export-config.ps1
```

This creates:
- ✅ `.env` file with all environment variables
- ✅ `container-app-env-vars.txt` with Container App environment variables

## Step 7: Build and Push Container Image

```powershell
# Return to project root
cd ..

# Get the container registry name from Terraform output
$registryName = terraform -chdir=terraform output -raw container_registry_name
$registryServer = "$registryName.azurecr.io"

Write-Host "Building Docker image for: $registryServer"

# Log in to container registry
az acr login --name $registryName

# Build and push the image
docker build -t ${registryServer}/web:latest ./src/app
docker push ${registryServer}/web:latest

Write-Host "✅ Image pushed successfully!"
```

## Step 8: Create Container App

```powershell
# Get resource names from Terraform outputs
cd terraform
$resourceGroup = terraform output -raw resource_group_name
$containerApp = terraform output -raw container_app_name
$registryServer = terraform output -raw container_registry_login_server
$managedIdentityId = terraform output -raw managed_identity_id

# Create the Container App with environment variables
az containerapp create `
  --name $containerApp `
  --resource-group $resourceGroup `
  --environment (terraform output -raw container_apps_environment_name) `
  --image "${registryServer}/web:latest" `
  --target-port 8080 `
  --ingress external `
  --registry-server $registryServer `
  --registry-identity $managedIdentityId `
  --user-assigned $managedIdentityId `
  --min-replicas 1 `
  --max-replicas 10 `
  --cpu 2.0 `
  --memory 4.0Gi `
  --env-vars-file container-app-env-vars.txt

Write-Host "✅ Container App created successfully!"
```

## Step 9: Get Application URL

```powershell
# Get the application URL
$appUrl = az containerapp show `
  --name $containerApp `
  --resource-group $resourceGroup `
  --query properties.configuration.ingress.fqdn `
  -o tsv

Write-Host "🚀 Application URL: https://$appUrl"
```

## Step 10: Configure Phone Number

```powershell
# Get the phone number resource ID
$phoneNumberId = terraform output -raw communication_services_phone_number_id

# Get your user ID
$userId = az ad signed-in-user show --query id -o tsv

# Assign yourself access to manage phone numbers
az role assignment create `
  --role "Contributor" `
  --assignee $userId `
  --scope $phoneNumberId

Write-Host "✅ You now have access to manage phone numbers"
Write-Host "Visit Azure Portal to purchase a phone number for the Communication Service"
```

**Manual step required:**
1. Go to Azure Portal
2. Navigate to your Communication Service: `acs-vfsbxtf{random}`
3. Go to "Phone numbers" → "Get" → Purchase a number
4. Update the `AGENT_PHONE_NUMBER` environment variable in Container App

## Step 11: Upload Knowledge Base (Optional)

If using Azure AI Search for RAG:

```powershell
# Get storage account name
$storageAccount = terraform output -raw storage_account_name

# Upload your documents
az storage blob upload-batch `
  --account-name $storageAccount `
  --destination data `
  --source ./data `
  --auth-mode login

Write-Host "✅ Documents uploaded to storage"

# Run the indexing script (if you have one)
# ./scripts/create-search-index.ps1
```

## Step 12: Enable Azure AI Search (Optional)

If you want to use Azure AI Search instead of hardcoded prompts:

```powershell
az containerapp update `
  --name $containerApp `
  --resource-group $resourceGroup `
  --set-env-vars "USE_AZURE_SEARCH=true"

Write-Host "✅ Azure AI Search enabled"
```

## Verification Checklist

After deployment, verify:

- ✅ Open application URL in browser - should load UI
- ✅ Click "Live in-app AI Agent" - should hear AI greeting
- ✅ Check Application Insights - should see telemetry
- ✅ Check Container App logs - should see startup messages
- ✅ Test phone call (after configuring phone number)

## Get All Configuration Values

```powershell
# View all Terraform outputs
terraform output

# View specific values
terraform output container_app_url
terraform output openai_endpoint
terraform output search_endpoint
terraform output communication_services_endpoint
```

## Troubleshooting

### Issue: Principal ID not set
**Error**: `The argument "principal_id" is required`

**Solution**: Edit `terraform.tfvars` and add your principal ID from Step 1

### Issue: Container Registry login fails
**Error**: `unauthorized: authentication required`

**Solution**:
```powershell
az acr login --name $(terraform output -raw container_registry_name)
```

### Issue: Container App creation fails
**Error**: `ImagePullBackOff`

**Solution**: Make sure you pushed the Docker image first (Step 7)

### Issue: Can't hear AI when testing
**Solution**: Check Container App logs:
```powershell
az containerapp logs show `
  --name $(terraform output -raw container_app_name) `
  --resource-group $(terraform output -raw resource_group_name) `
  --follow
```

## Clean Up (Destroy Everything)

⚠️ **WARNING**: This will delete ALL resources and data!

```powershell
cd terraform
terraform destroy
```

Type `yes` to confirm.

## Cost Estimate

Expected monthly costs for vodafone-sdbx-tf:

| Resource | Estimated Cost |
|----------|---------------|
| Container Apps (D4 profile) | $150-300/month |
| Azure OpenAI (GPT-4o Realtime) | $100-500/month |
| Azure AI Search (Standard) | $250/month |
| Communication Services | Pay-per-use |
| Storage Account | $5-10/month |
| Application Insights | $5-20/month |
| **Total** | **$500-1000/month** |

## Support

For issues or questions:
1. Check the main README.md
2. Review QUICK_REFERENCE.md
3. Check ARCHITECTURE.md for design details

## Next Steps

After successful deployment:
1. ✅ Configure your brand-specific prompts
2. ✅ Upload your knowledge base documents
3. ✅ Test with web chat and phone calls
4. ✅ Configure monitoring alerts
5. ✅ Set up CI/CD for automated deployments

🎉 **Congratulations! Your vodafone-sdbx-tf environment is deployed!**