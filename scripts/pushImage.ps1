# 1. Set variables
$ACR_NAME = "cregf5hexqhuzr5"
$APP_NAME = "callcenterapp"
$IMAGE_TAG = "$(Get-Date -Format 'yyyyMMddHHmmss')"

# 2. Login to Azure Container Registry
az acr login --name $ACR_NAME

# 3. Navigate to the app directory
cd src\app

# 4. Build the Docker image with a unique tag
docker build -t "$ACR_NAME.azurecr.io/web:$IMAGE_TAG" -t "$ACR_NAME.azurecr.io/web:latest" . --no-cache

# 5. Push to ACR
docker push "$ACR_NAME.azurecr.io/web:$IMAGE_TAG"
docker push "$ACR_NAME.azurecr.io/web:latest"

# 6. Update Container App with new image
az containerapp update `
    --name "ca-egf5hexqhuzr5" `
    --resource-group rg-vodafone-sdbx-tf02 `
    --image "$ACR_NAME.azurecr.io/web:latest"


# 7. create Container App revision
$revisionSuffix = "jsfix-$(Get-Date -Format 'HHmmss')"; 
Write-Host "Deploying with revision suffix: $revisionSuffix";
az containerapp update --name "ca-egf5hexqhuzr5" --resource-group rg-vodafone-sdbx-tf02 --image "cregf5hexqhuzr5.azurecr.io/web:latest" --revision-suffix $revisionSuffix   

# 8. Go back to project root
cd ..\..

Write-Host ""
Write-Host "✅ Deployment complete!" -ForegroundColor Green
Write-Host "Image: $ACR_NAME.azurecr.io/web:$IMAGE_TAG" -ForegroundColor Cyan
Write-Host "Container App: $APP_NAME" -ForegroundColor Cyan


# $timestamp = Get-Date -Format "yyyyMMddHHmmss";
#  docker build --no-cache -t cregf5hexqhuzr5.azurecr.io/web:$timestamp -f src/app/Dockerfile src/app;
# docker push cregf5hexqhuzr5.azurecr.io/web:$timestamp;
#  az containerapp update --name ca-egf5hexqhuzr5 --resource-group rg-vodafone-sdbx-tf02 --image cregf5hexqhuzr5.azurecr.io/web:$timestamp --revision-suffix phone-transcript-$timestamp