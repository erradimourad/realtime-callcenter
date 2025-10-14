# Update Container App Environment Variables
# This adds all missing environment variables needed for the application

$APP_NAME = "callcenterapp"
$RESOURCE_GROUP = "rg-vodafone-sdbx-001"

Write-Host "🔧 Updating Container App Environment Variables..." -ForegroundColor Cyan
Write-Host ""

# Add the missing environment variables
az containerapp update `
    --name $APP_NAME `
    --resource-group $RESOURCE_GROUP `
    --set-env-vars `
    "AGENT_PHONE_NUMBER=+97450579433" `
    "AZURE_OPENAI_API_KEY=80009cee2e894a639abce7634558cc95" `
    "AZURE_OPENAI_COMPLETION_MODEL=gpt-4o-realtime-preview" `
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-large" `
    "AZURE_OPENAI_EMBEDDING_MODEL=text-embedding-3-large" `
    "AZURE_SEARCH_CONTENT_FIELD=chunk" `
    "AZURE_SEARCH_EMBEDDING_FIELD=text_vector" `
    "AZURE_SEARCH_IDENTIFIER_FIELD=chunk_id" `
    "AZURE_SEARCH_TITLE_FIELD=title" `
    "AZURE_SEARCH_USE_VECTOR_QUERY=true" `
    "AZURE_STORAGE_ACCOUNT=stwgjfgaa3gl3d6" `
    "AZURE_STORAGE_CONTAINER=content" `
    "AZURE_STORAGE_ENDPOINT=https://stwgjfgaa3gl3d6.blob.core.windows.net/" `
    "AZURE_COMMUNICATION_SERVICES_PHONE_NUMBER=+18166294077" `
    "ACS_ENDPOINT=https://acs-wgjfgaa3gl3d6.europe.communication.azure.com" `
    "ACS_SERVICE_NAME=acs-wgjfgaa3gl3d6" `
    "APPLICATIONINSIGHTS_NAME=appi-wgjfgaa3gl3d6" `
    "AZURE_ENV_NAME=vodafone-sdbx-001" `
    "AZURE_LOCATION=swedencentral" `
    "AZURE_AI_SERVICE_LOCATION=swedencentral" `
    "AZURE_RESOURCE_GROUP=rg-vodafone-sdbx-001" `
    "AZURE_SUBSCRIPTION_ID=fa8d09bf-b9b7-469d-ab8c-c3a39266139b" `
    "AZURE_TENANT_ID=be5a65e1-a2ce-45e6-b5b7-31ba7a4e134f" `
    "PRINCIPAL_ID=2df0ef74-cff9-4ee5-b1e9-f0e47589bd52" `
    "USE_AZURE_SEARCH=true"

Write-Host ""
Write-Host "✅ Environment variables updated successfully!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Key variables added:" -ForegroundColor Yellow
Write-Host "  - AGENT_PHONE_NUMBER" -ForegroundColor White
Write-Host "  - AZURE_OPENAI_API_KEY" -ForegroundColor White
Write-Host "  - Azure Search configuration" -ForegroundColor White
Write-Host "  - Azure Storage configuration" -ForegroundColor White
Write-Host "  - Additional Azure resource identifiers" -ForegroundColor White
Write-Host ""
Write-Host "🔄 The Container App will restart with new configuration..." -ForegroundColor Cyan