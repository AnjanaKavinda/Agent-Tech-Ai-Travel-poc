# Restart Chat Service Script
# This script kills any running chat-service and starts it fresh with the updated code

Write-Host "🔄 Restarting Chat Service with Updated Model Configuration" -ForegroundColor Cyan
Write-Host "=" * 80

# Step 1: Kill any process using port 8006
Write-Host "`n1️⃣  Checking for processes on port 8006..." -ForegroundColor Yellow
$processes = Get-NetTCPConnection -LocalPort 8006 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique

if ($processes) {
    foreach ($pid in $processes) {
        Write-Host "   Killing process $pid..." -ForegroundColor Red
        Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
    }
    Write-Host "   ✅ Port 8006 cleared" -ForegroundColor Green
} else {
    Write-Host "   ✅ Port 8006 is available" -ForegroundColor Green
}

Start-Sleep -Seconds 2

# Step 2: Clear Python cache
Write-Host "`n2️⃣  Clearing Python cache..." -ForegroundColor Yellow
$chatServicePath = "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\chat-service"
Get-ChildItem -Path $chatServicePath -Include __pycache__ -Recurse -Force | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Get-ChildItem -Path $chatServicePath -Filter "*.pyc" -Recurse -Force | Remove-Item -Force -ErrorAction SilentlyContinue
Write-Host "   ✅ Cache cleared" -ForegroundColor Green

# Step 3: Verify model configuration
Write-Host "`n3️⃣  Verifying updated model configuration..." -ForegroundColor Yellow
$multiAgentsFile = Join-Path $chatServicePath "multi_agents.py"
$content = Get-Content $multiAgentsFile -Raw
if ($content -match "gemini-2.0-flash-exp") {
    Write-Host "   ✅ Model updated to gemini-2.0-flash-exp" -ForegroundColor Green
} else {
    Write-Host "   ❌ WARNING: Model may not be updated!" -ForegroundColor Red
}

# Step 4: Start the service
Write-Host "`n4️⃣  Starting chat-service..." -ForegroundColor Yellow
Write-Host "   Location: $chatServicePath" -ForegroundColor Gray

cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"
& .\.venv\Scripts\Activate.ps1

Write-Host "`n" + "=" * 80 -ForegroundColor Cyan
Write-Host "🚀 Starting Chat Service - Watch for 'gemini-2.0-flash-exp' in logs" -ForegroundColor Cyan
Write-Host "=" * 80 + "`n"

cd chat-service
python main.py
