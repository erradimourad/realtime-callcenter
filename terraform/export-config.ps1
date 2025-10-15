<#
.SYNOPSIS
    Export Terraform outputs to .env file
    
.DESCRIPTION
    This script reads all Terraform outputs and generates a .env file
    that can be used by the application or updateEnvVars.ps1 script
    
.EXAMPLE
    .\export-config.ps1
    
.NOTES
    Author: Vodafone Call Center Team
    Date: October 15, 2025
#>

$ErrorActionPreference = "Stop"

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  Terraform Configuration Exporter" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Check if we're in the terraform directory
if (-not (Test-Path "main.tf")) {
    Write-Host "❌ Please run this script from the terraform directory" -ForegroundColor Red
    exit 1
}

Write-Host "📤 Exporting Terraform outputs to .env file..." -ForegroundColor Yellow
Write-Host ""

# Get all terraform outputs in JSON format
Write-Host "Step 1: Reading Terraform outputs..." -ForegroundColor Cyan
$outputsJson = terraform output -json | ConvertFrom-Json

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Failed to read Terraform outputs" -ForegroundColor Red
    Write-Host "Make sure you have run 'terraform apply' first" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Terraform outputs loaded" -ForegroundColor Green
Write-Host ""

# Build .env content
Write-Host "Step 2: Building .env file content..." -ForegroundColor Cyan
$envContent = @"
# Auto-generated from Terraform outputs
# Generated: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")
# Do not edit manually - run terraform/export-config.ps1 to regenerate

"@

$count = 0

# Map Terraform outputs to environment variable names that the app expects
$outputMapping = @{
    # Azure Core
    "azure_tenant_id"                         = "AZURE_TENANT_ID"
    "azure_subscription_id"                   = "AZURE_SUBSCRIPTION_ID"
    "azure_resource_group"                    = "AZURE_RESOURCE_GROUP"
    "azure_location"                          = "AZURE_LOCATION"
    "azure_client_id"                         = "AZURE_CLIENT_ID"
    "principal_id"                            = "PRINCIPAL_ID"
    
    # OpenAI - IMPORTANT: Map to the variable names the app expects
    "azure_openai_endpoint"                   = "AZURE_OPENAI_ENDPOINT"
    "azure_openai_api_key"                    = "AZURE_OPENAI_API_KEY"
    "azure_openai_completion_deployment_name" = "AZURE_OPENAI_COMPLETION_DEPLOYMENT_NAME"
    "azure_openai_completion_model"           = "AZURE_OPENAI_COMPLETION_MODEL"
    "azure_openai_embedding_deployment"       = "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
    "azure_openai_embedding_model"            = "AZURE_OPENAI_EMBEDDING_MODEL"
    "azure_openai_version"                    = "AZURE_OPENAI_VERSION"
    "openai_api_type"                         = "OPENAI_API_TYPE"
    "azure_ai_service_location"               = "AZURE_AI_SERVICE_LOCATION"
    
    # Azure AI Search
    "azure_search_endpoint"                   = "AZURE_SEARCH_ENDPOINT"
    "azure_search_index"                      = "AZURE_SEARCH_INDEX"
    "azure_search_semantic_configuration"     = "AZURE_SEARCH_SEMANTIC_CONFIGURATION"
    "azure_search_identifier_field"           = "AZURE_SEARCH_IDENTIFIER_FIELD"
    "azure_search_content_field"              = "AZURE_SEARCH_CONTENT_FIELD"
    "azure_search_title_field"                = "AZURE_SEARCH_TITLE_FIELD"
    "azure_search_embedding_field"            = "AZURE_SEARCH_EMBEDDING_FIELD"
    "azure_search_use_vector_query"           = "AZURE_SEARCH_USE_VECTOR_QUERY"
    "use_azure_search"                        = "USE_AZURE_SEARCH"
    
    # Storage
    "azure_storage_account"                   = "AZURE_STORAGE_ACCOUNT"
    "azure_storage_container"                 = "AZURE_STORAGE_CONTAINER"
    "azure_storage_endpoint"                  = "AZURE_STORAGE_ENDPOINT"
    "azure_storage_connection_string"         = "AZURE_STORAGE_CONNECTION_STRING"
    
    # Communication Services
    "acs_endpoint"                            = "ACS_ENDPOINT"
    "acs_connection_string"                   = "ACS_CONNECTION_STRING"
    "acs_service_name"                        = "ACS_SERVICE_NAME"
    
    # Cosmos DB
    "cosmos_db_endpoint"                      = "COSMOS_DB_ENDPOINT"
    "cosmos_db_database_name"                 = "COSMOS_DB_DATABASE_NAME"
    "cosmos_db_container_name"                = "COSMOS_DB_CONTAINER_NAME"
    "cosmos_db_primary_key"                   = "COSMOS_DB_PRIMARY_KEY"
    "cosmos_db_account_name"                  = "COSMOS_DB_ACCOUNT_NAME"
    
    # Application Insights
    "applicationinsights_connection_string"   = "APPLICATIONINSIGHTS_CONNECTION_STRING"
    "applicationinsights_name"                = "APPLICATIONINSIGHTS_NAME"
    
    # Container App
    "container_app_name"                      = "CONTAINER_APP_NAME"
    "container_app_url"                       = "CONTAINER_APP_URL"
    "container_app_fqdn"                      = "CONTAINER_APP_FQDN"
    "azure_container_environment_name"        = "AZURE_CONTAINER_ENVIRONMENT_NAME"
    
    # Container Registry
    "azure_container_registry_endpoint"       = "AZURE_CONTAINER_REGISTRY_ENDPOINT"
    "azure_container_registry_name"           = "AZURE_CONTAINER_REGISTRY_NAME"
    
    # Workload Profile
    "azure_workload_profile_name"             = "AZURE_WORKLOAD_PROFILE_NAME"
}

foreach ($key in $outputMapping.Keys) {
    $envVarName = $outputMapping[$key]
    
    if ($outputsJson.PSObject.Properties.Name -contains $key) {
        $value = $outputsJson.$key.value
        
        # Skip null or empty values
        if ($null -ne $value -and $value -ne "") {
            # Wrap value in double quotes
            $envContent += "`n$envVarName=`"$value`""
            $count++
            Write-Host "  ✓ $envVarName" -ForegroundColor Green
        }
    }
}

# Add some default application settings that aren't in Terraform
$envContent += @"


# Application Settings (configure as needed)
BRAND="vodafone"
IS_INBOUND="true"
VOICE_CHOICE="alloy"
USE_AZURE_SEARCH="false"

# Agent Phone Number (set this to your agent's phone number for human handover)
AGENT_PHONE_NUMBER=""

# ACS Source Number (the phone number customers call to reach the AI agent)
ACS_SOURCE_NUMBER=""

# ACS Callback and Media Streaming paths (set these based on your deployment)
ACS_CALLBACK_PATH=""
ACS_MEDIA_STREAMING_WEBSOCKET_PATH=""

"@

Write-Host ""
Write-Host "📝 Total variables exported: $count" -ForegroundColor Cyan
Write-Host ""

# Write .env file
Write-Host "Step 3: Writing .env file..." -ForegroundColor Cyan
Set-Content -Path ".env" -Value $envContent -Encoding UTF8

Write-Host "✅ .env file created successfully!" -ForegroundColor Green
Write-Host ""

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  Export Complete! 🎉" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📁 File created: .env" -ForegroundColor Yellow
Write-Host ""
Write-Host "🔄 Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Review .env file and update these required values:" -ForegroundColor White
Write-Host "     - AGENT_PHONE_NUMBER (your agent's phone for human handover, e.g., `"+97450579433`")" -ForegroundColor Gray
Write-Host "     - ACS_SOURCE_NUMBER (the phone number customers call, e.g., `"+16573414004`")" -ForegroundColor Gray
Write-Host "     - ACS_CALLBACK_PATH (your public callback URL, e.g., `"https://...`")" -ForegroundColor Gray
Write-Host "     - ACS_MEDIA_STREAMING_WEBSOCKET_PATH (WebSocket path, e.g., `"wss://...`")" -ForegroundColor Gray
Write-Host "  2. Update Container App with environment variables:" -ForegroundColor White
Write-Host "     cd ..\scripts" -ForegroundColor Gray
Write-Host "     .\updateEnvVars.ps1" -ForegroundColor Gray
Write-Host ""