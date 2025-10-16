# Update Container App Environment Variables from .env file

$ErrorActionPreference = "Stop"

# Path to .env file (adjust if needed)
$ENV_FILE = "..\.env"

Write-Host "🔧 Updating Container App Environment Variables..." -ForegroundColor Cyan
Write-Host ""

# Check if .env file exists
# if (-not (Test-Path $ENV_FILE)) {
#     Write-Host "❌ .env file not found at: $ENV_FILE" -ForegroundColor Red
#     Write-Host "Please run 'cd terraform && .\export-config.ps1' first" -ForegroundColor Yellow
#     exit 1
# }

Write-Host "📄 Reading .env file from: $ENV_FILE" -ForegroundColor Yellow

# Read .env file and build environment variables array
$envVars = @{}  # Use hashtable to automatically handle duplicates
$content = Get-Content $ENV_FILE

# Variables to extract from .env
$APP_NAME = ""
$RESOURCE_GROUP = ""

foreach ($line in $content) {
    # Skip empty lines and comments
    if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) {
        continue
    }
    
    # Parse KEY=VALUE
    if ($line -match '^([^=]+)=(.*)$') {
        $key = $matches[1].Trim()
        $value = $matches[2].Trim().Trim('"').Trim("'")
        
        # Skip empty values
        if ([string]::IsNullOrWhiteSpace($value)) {
            continue
        }
        
        # Extract resource group and container app name
        if ($key -eq "AZURE_RESOURCE_GROUP") {
            $RESOURCE_GROUP = $value
        }
        elseif ($key -eq "CONTAINER_APP_NAME") {
            $APP_NAME = $value
        }
        
        # Store in hashtable (automatically overwrites duplicates with last value)
        $envVars[$key] = $value
    }
}

Write-Host "✅ Loaded $($envVars.Count) environment variables" -ForegroundColor Green
Write-Host ""

# Verify we have required values
if ([string]::IsNullOrWhiteSpace($RESOURCE_GROUP)) {
    Write-Host "❌ AZURE_RESOURCE_GROUP not found in .env file" -ForegroundColor Red
    exit 1
}

if ([string]::IsNullOrWhiteSpace($APP_NAME)) {
    Write-Host "❌ CONTAINER_APP_NAME not found in .env file" -ForegroundColor Red
    exit 1
}
$APP_NAME = "ca-egf5hexqhuzr5"
Write-Host "📋 Target Configuration:" -ForegroundColor Cyan
Write-Host "  Resource Group: $RESOURCE_GROUP" -ForegroundColor White
Write-Host "  Container App:  $APP_NAME" -ForegroundColor White
Write-Host ""

# Build the set-env-vars array - each variable must be a separate argument
# Format: KEY="VALUE" for values with special characters
$setEnvVarsArray = @()
foreach ($key in $envVars.Keys) {
    $value = $envVars[$key]
    # Escape double quotes in the value and wrap the entire value in double quotes
    $escapedValue = $value -replace '"', '\"'
    $setEnvVarsArray += "$key=`"$escapedValue`""
}

Write-Host "🚀 Updating Container App (this may take 1-2 minutes)..." -ForegroundColor Yellow
Write-Host ""

# Update the container app - pass array elements as separate arguments
az containerapp update `
    --name $APP_NAME `
    --resource-group $RESOURCE_GROUP `
    --set-env-vars @setEnvVarsArray

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "✅ Environment variables updated successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "🔄 The Container App will restart with new configuration..." -ForegroundColor Cyan
}
else {
    Write-Host ""
    Write-Host "❌ Failed to update Container App" -ForegroundColor Red
    exit 1
}