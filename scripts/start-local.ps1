# Check if ngrok is running
$ngrokProcess = Get-Process ngrok -ErrorAction SilentlyContinue
if (-not $ngrokProcess) {
    Write-Host "❌ ngrok is not running. Please start ngrok first:" -ForegroundColor Red
    Write-Host "   ngrok http 8000" -ForegroundColor Yellow
    exit 1
}

# Get ngrok URL
try {
    $ngrokUrl = (Invoke-WebRequest -Uri "http://localhost:4040/api/tunnels" -UseBasicParsing | ConvertFrom-Json).tunnels[0].public_url
    Write-Host "✅ ngrok URL detected: $ngrokUrl" -ForegroundColor Green
}
catch {
    Write-Host "❌ Could not detect ngrok URL. Make sure ngrok is running." -ForegroundColor Red
    exit 1
}

# Update environment variables
$env:ACS_CALLBACK_PATH = "$ngrokUrl/acs"
$env:ACS_MEDIA_STREAMING_WEBSOCKET_PATH = $ngrokUrl.Replace("https://", "wss://") + "/realtime-acs"
$env:ACS_SOURCE_NUMBER = "+18166294077"
$env:PORT = "8000"
$env:AGENT_PHONE_NUMBER = "+97450579433"

Write-Host "🚀 Starting Vodafone AI Call Center..." -ForegroundColor Cyan
Write-Host "   Web Interface: http://localhost:8000" -ForegroundColor White
Write-Host "   Phone Number: +1 (816) 629-4077" -ForegroundColor White
Write-Host "   Agent Number: +974 5057 9433" -ForegroundColor White
Write-Host ""

# Activate virtual environment and run
cd src\app
.\venv\Scripts\Activate.ps1
python app.py