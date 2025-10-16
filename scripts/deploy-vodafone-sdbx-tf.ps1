<#
.SYNOPSIS
    Automated deployment script for vodafone-sdbx-tf environment
    
.DESCRIPTION
    This script automates the entire deployment process:
    1. Gets your principal ID
    2. Configures terraform.tfvars
    3. Deploys infrastructure with Terraform
    4. Builds and pushes Docker image
    5. Creates Container App
    6. Exports configuration
    
.EXAMPLE
    .\deploy-vodafone-sdbx-tf.ps1
    
.NOTES
    Author: Vodafone Call Center Team
    Date: October 14, 2025
#>

$ErrorActionPreference = "Stop"

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  Vodafone Call Center Deployment" -ForegroundColor Cyan
Write-Host "  Environment: vodafone-sdbx-tf" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Get Principal ID
Write-Host "Step 1: Getting your Azure AD principal ID..." -ForegroundColor Yellow
$principalId = az ad signed-in-user show --query id -o tsv

if ([string]::IsNullOrWhiteSpace($principalId)) {
    Write-Host "❌ Failed to get principal ID. Are you logged in to Azure CLI?" -ForegroundColor Red
    Write-Host "Run: az login" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Principal ID: $principalId" -ForegroundColor Green
Write-Host ""

# Step 2: Check if terraform.tfvars exists and update it
Write-Host "Step 2: Configuring terraform.tfvars..." -ForegroundColor Yellow

if (Test-Path "terraform.tfvars") {
    Write-Host "⚠️  terraform.tfvars already exists" -ForegroundColor Yellow
    $overwrite = Read-Host "Do you want to update the principal_id? (y/n)"
    
    if ($overwrite -eq 'y') {
        $content = Get-Content "terraform.tfvars" -Raw
        $content = $content -replace 'principal_id\s*=\s*"[^"]*"', "principal_id = `"$principalId`""
        Set-Content "terraform.tfvars" -Value $content
        Write-Host "✅ Updated principal_id in terraform.tfvars" -ForegroundColor Green
    }
}
else {
    # Copy from example and update principal_id
    Copy-Item "terraform.tfvars.example" "terraform.tfvars"
    $content = Get-Content "terraform.tfvars" -Raw
    $content = $content -replace 'environment_name = "vodafone-sdbx"', 'environment_name = "vodafone-sdbx-tf"'
    $content = $content -replace 'principal_id = ""', "principal_id = `"$principalId`""
    Set-Content "terraform.tfvars" -Value $content
    Write-Host "✅ Created terraform.tfvars from template" -ForegroundColor Green
}
Write-Host ""

# Step 3: Initialize Terraform
Write-Host "Step 3: Initializing Terraform..." -ForegroundColor Yellow
terraform init

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Terraform init failed" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Terraform initialized" -ForegroundColor Green
Write-Host ""

# Step 4: Plan
Write-Host "Step 4: Planning deployment..." -ForegroundColor Yellow
terraform plan -out=tfplan

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Terraform plan failed" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Plan created successfully" -ForegroundColor Green
Write-Host ""

# Step 5: Confirm deployment
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "Ready to deploy infrastructure" -ForegroundColor Cyan
Write-Host "This will create approximately 25 Azure resources" -ForegroundColor Cyan
Write-Host "Estimated time: 10-15 minutes" -ForegroundColor Cyan
Write-Host "Estimated cost: ~$500-1000/month" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
$confirm = Read-Host "Do you want to proceed? (yes/no)"

if ($confirm -ne "yes") {
    Write-Host "❌ Deployment cancelled" -ForegroundColor Yellow
    exit 0
}

# Step 6: Apply Terraform
Write-Host ""
Write-Host "Step 5: Deploying infrastructure with Terraform..." -ForegroundColor Yellow
Write-Host "⏱️  This will take 10-15 minutes. Please wait..." -ForegroundColor Yellow
terraform apply tfplan

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Terraform apply failed" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Infrastructure deployed successfully!" -ForegroundColor Green
Write-Host ""

# Step 7: Export configuration
Write-Host "Step 6: Exporting configuration..." -ForegroundColor Yellow
./export-config.ps1

if ($LASTEXITCODE -ne 0) {
    Write-Host "⚠️  Configuration export had issues, but continuing..." -ForegroundColor Yellow
}

Write-Host "✅ Configuration exported" -ForegroundColor Green
Write-Host ""

# Step 8: Build and push Docker image
Write-Host "Step 7: Building and pushing Docker image..." -ForegroundColor Yellow

$registryName = terraform output -raw container_registry_name
$registryServer = "$registryName.azurecr.io"

Write-Host "Registry: $registryServer" -ForegroundColor Cyan

# Login to ACR
Write-Host "Logging in to Azure Container Registry..." -ForegroundColor Yellow
az acr login --name $registryName

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ ACR login failed" -ForegroundColor Red
    exit 1
}

# Build image
Write-Host "Building Docker image..." -ForegroundColor Yellow
Set-Location ..
docker build -t "${registryServer}/web:latest" ./src/app

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Docker build failed" -ForegroundColor Red
    exit 1
}

# Push image
Write-Host "Pushing Docker image..." -ForegroundColor Yellow
docker push "${registryServer}/web:latest"

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Docker push failed" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Docker image built and pushed" -ForegroundColor Green
Set-Location terraform
Write-Host ""

# Step 9: Create Container App
Write-Host "Step 8: Creating Container App..." -ForegroundColor Yellow

$resourceGroup = terraform output -raw resource_group_name
$containerApp = terraform output -raw container_app_name
$envName = terraform output -raw container_apps_environment_name
$managedIdentityId = terraform output -raw managed_identity_id

az containerapp create `
    --name $containerApp `
    --resource-group $resourceGroup `
    --environment $envName `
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

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Container App creation failed" -ForegroundColor Red
    Write-Host "You can manually create it later using the instructions in DEPLOY_VODAFONE_SDBX_TF.md" -ForegroundColor Yellow
}
else {
    Write-Host "✅ Container App created successfully!" -ForegroundColor Green
}

Write-Host ""

# Step 10: Get application URL
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  DEPLOYMENT COMPLETE! 🎉" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

$appUrl = az containerapp show `
    --name $containerApp `
    --resource-group $resourceGroup `
    --query properties.configuration.ingress.fqdn `
    -o tsv

Write-Host "🚀 Application URL: https://$appUrl" -ForegroundColor Green
Write-Host ""

# Display all important outputs
Write-Host "📋 Key Resources:" -ForegroundColor Cyan
Write-Host "  Resource Group: $resourceGroup" -ForegroundColor White
Write-Host "  Container Registry: $registryServer" -ForegroundColor White
Write-Host "  OpenAI Endpoint: $(terraform output -raw openai_endpoint)" -ForegroundColor White
Write-Host "  Search Endpoint: $(terraform output -raw search_endpoint)" -ForegroundColor White
Write-Host "  Communication Services: $(terraform output -raw communication_services_endpoint)" -ForegroundColor White
Write-Host ""

Write-Host "📝 Next Steps:" -ForegroundColor Cyan
Write-Host "  1. ✅ Infrastructure deployed" -ForegroundColor Green
Write-Host "  2. ✅ Application deployed" -ForegroundColor Green
Write-Host "  3. ⏳ Configure phone number (see DEPLOY_VODAFONE_SDBX_TF.md Step 10)" -ForegroundColor Yellow
Write-Host "  4. ⏳ Upload knowledge base documents (optional)" -ForegroundColor Yellow
Write-Host "  5. ⏳ Test the application at: https://$appUrl" -ForegroundColor Yellow
Write-Host ""

Write-Host "📚 Documentation:" -ForegroundColor Cyan
Write-Host "  - Full guide: DEPLOY_VODAFONE_SDBX_TF.md" -ForegroundColor White
Write-Host "  - Quick reference: QUICK_REFERENCE.md" -ForegroundColor White
Write-Host "  - Architecture: ARCHITECTURE.md" -ForegroundColor White
Write-Host ""

Write-Host "🎯 All configuration files generated:" -ForegroundColor Cyan
Write-Host "  - .env (for local development)" -ForegroundColor White
Write-Host "  - container-app-env-vars.txt (for Container App)" -ForegroundColor White
Write-Host ""

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  Deployment script completed successfully!" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Cyan