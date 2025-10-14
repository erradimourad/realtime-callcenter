# 1. Set variables
$ACR_NAME = "crwgjfgaa3gl3d6"
$APP_NAME = "callcenterapp"
$IMAGE_TAG = "$(Get-Date -Format 'yyyyMMddHHmmss')"

# 2. Login to Azure Container Registry
az acr login --name $ACR_NAME

# 3. Navigate to the app directory
cd src\app

# 4. Build the Docker image with a unique tag
docker build -t "$ACR_NAME.azurecr.io/web:$IMAGE_TAG" -t "$ACR_NAME.azurecr.io/web:latest" .

# 5. Push to ACR
docker push "$ACR_NAME.azurecr.io/web:$IMAGE_TAG"
docker push "$ACR_NAME.azurecr.io/web:latest"

# 6. Update Container App with new image
az containerapp update `
    --name $APP_NAME `
    --resource-group rg-vodafone-sdbx-001 `
    --image "$ACR_NAME.azurecr.io/web:latest"

# 7. Go back to project root
cd ..\..

Write-Host ""
Write-Host "✅ Deployment complete!" -ForegroundColor Green
Write-Host "Image: $ACR_NAME.azurecr.io/web:$IMAGE_TAG" -ForegroundColor Cyan
Write-Host "Container App: $APP_NAME" -ForegroundColor Cyan