# Quick Fix Script - Copy API Key and Restart Services
# This copies your API key from chat-service/.env to root .env and restarts

Write-Host "`nQuick Environment Fix & Restart" -ForegroundColor Cyan
Write-Host ("=" * 80)

# Step 1: Extract API key from chat-service/.env
Write-Host "`n[Step 1] Extracting API key from chat-service/.env..." -ForegroundColor Yellow
$chatEnvPath = ".\chat-service\.env"
$rootEnvPath = ".\.env"

if (Test-Path $chatEnvPath) {
    $chatEnvContent = Get-Content $chatEnvPath
    $apiKeyLine = $chatEnvContent | Where-Object { $_ -match "^GOOGLE_GEMINI_API_KEY=" }
    
    if ($apiKeyLine) {
        $apiKey = ($apiKeyLine -split "=", 2)[1].Trim()
        Write-Host "   [OK] Found API key: $($apiKey.Substring(0,20))..." -ForegroundColor Green
        
        # Step 2: Update root .env
        Write-Host "`n[Step 2] Updating root .env file..." -ForegroundColor Yellow
        if (Test-Path $rootEnvPath) {
            $rootEnvContent = Get-Content $rootEnvPath -Raw
            
            # Replace the placeholder
            $rootEnvContent = $rootEnvContent -replace "GOOGLE_API_KEY=your_google_api_key_here", "GOOGLE_API_KEY=$apiKey"
            
            # Also ensure GOOGLE_GEMINI_API_KEY is set
            if ($rootEnvContent -notmatch "GOOGLE_GEMINI_API_KEY=") {
                # Add it after GOOGLE_API_KEY line
                $rootEnvContent = $rootEnvContent -replace "(GOOGLE_API_KEY=$apiKey)", "`$1`nGOOGLE_GEMINI_API_KEY=$apiKey"
            } else {
                $rootEnvContent = $rootEnvContent -replace "GOOGLE_GEMINI_API_KEY=.*", "GOOGLE_GEMINI_API_KEY=$apiKey"
            }
            
            $rootEnvContent | Set-Content $rootEnvPath -NoNewline
            Write-Host "   [OK] Root .env updated with API key" -ForegroundColor Green
        } else {
            Write-Host "   [ERROR] Root .env not found!" -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host "   [ERROR] API key not found in chat-service/.env" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "   [ERROR] chat-service/.env not found!" -ForegroundColor Red
    exit 1
}

# Step 3: Verify model settings
Write-Host "`n[Step 3] Verifying model configuration..." -ForegroundColor Yellow
$rootContent = Get-Content $rootEnvPath
$modelCheck = $rootContent | Where-Object { $_ -match "CHAT_MODEL_NAME=.*gemini-2.0-flash" }
if ($modelCheck) {
    Write-Host "   [OK] Models configured to use gemini-2.0-flash" -ForegroundColor Green
} else {
    Write-Host "   [WARN] Model names may need verification" -ForegroundColor Yellow
}

# Step 4: Stop services
Write-Host "`n[Step 4] Stopping all services..." -ForegroundColor Yellow
docker-compose down
Write-Host "   [OK] Services stopped" -ForegroundColor Green

# Step 5: Start services
Write-Host "`n[Step 5] Starting services with new configuration..." -ForegroundColor Yellow
Write-Host "   This may take 30-60 seconds..." -ForegroundColor Gray
docker-compose up -d

# Step 6: Wait for initialization
Write-Host "`n[Step 6] Waiting for services to initialize (30 seconds)..." -ForegroundColor Yellow
for ($i = 1; $i -le 30; $i++) {
    Write-Progress -Activity "Initializing Services" -Status "$i/30 seconds" -PercentComplete (($i/30)*100)
    Start-Sleep -Seconds 1
}
Write-Progress -Activity "Initializing Services" -Completed

# Step 7: Check service status
Write-Host "`n[Step 7] Checking service status..." -ForegroundColor Yellow
$psOutput = docker-compose ps 2>&1 | Out-String
Write-Host $psOutput -ForegroundColor Gray

# Count healthy services
$healthyCount = ([regex]::Matches($psOutput, "healthy")).Count
$upCount = ([regex]::Matches($psOutput, "Up")).Count
Write-Host "`n   Services: $healthyCount healthy, $upCount running" -ForegroundColor Cyan

# Step 8: Check chat-service logs
Write-Host "`n[Step 8] Checking chat-service logs for errors..." -ForegroundColor Yellow
$logs = docker-compose logs chat-service --tail=30 2>&1 | Out-String

if ($logs -match "404.*NOT_FOUND" -or $logs -match "gemini-2.0-flash") {
    Write-Host "   [ERROR] Still seeing model errors in logs" -ForegroundColor Red
    Write-Host "`nShowing relevant log lines:" -ForegroundColor Gray
    docker-compose logs chat-service --tail=20 | Select-String -Pattern "error|Error|404|NOT_FOUND"
} elseif ($logs -match "Application startup complete") {
    Write-Host "   [OK] Chat service started successfully!" -ForegroundColor Green
} elseif ($logs -match "Uvicorn running") {
    Write-Host "   [OK] Service is running" -ForegroundColor Green
} else {
    Write-Host "   [WARN] Check logs manually if needed" -ForegroundColor Yellow
}

# Final summary
Write-Host "`n" + ("=" * 80) -ForegroundColor Cyan
Write-Host "Fix Complete!" -ForegroundColor Green
Write-Host ("=" * 80)

Write-Host "`nNext Steps:" -ForegroundColor Cyan
Write-Host "  1. Test the chat endpoint:" -ForegroundColor White
Write-Host '     $body = @{user_id="test"; message="Plan a trip to Sri Lanka"} | ConvertTo-Json' -ForegroundColor Gray
Write-Host '     Invoke-RestMethod -Uri http://localhost:8080/api/chat/chat -Method POST -Headers @{"Content-Type"="application/json"} -Body $body' -ForegroundColor Gray
Write-Host "`n  2. Check logs if needed:" -ForegroundColor White
Write-Host "     docker-compose logs chat-service --tail=50" -ForegroundColor Gray
Write-Host "`n  3. View all services:" -ForegroundColor White
Write-Host "     docker-compose ps`n" -ForegroundColor Gray
