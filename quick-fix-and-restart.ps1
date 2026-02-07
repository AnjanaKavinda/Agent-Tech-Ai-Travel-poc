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
            $rootEnvContent = $rootEnvContent -replace "GOOGLE_API_KEY=your_google_api_key_here", "GOOGLE_API_KEY=$apiKey"
            $rootEnvContent = $rootEnvContent -replace "GOOGLE_API_KEY=.*", "GOOGLE_API_KEY=$apiKey"
            
            # Also add GOOGLE_GEMINI_API_KEY for compatibility
            if ($rootEnvContent -notmatch "GOOGLE_GEMINI_API_KEY=") {
                $rootEnvContent = $rootEnvContent -replace "(GOOGLE_API_KEY=$apiKey)", "`$1`nGOOGLE_GEMINI_API_KEY=$apiKey"
            }
            
            $rootEnvContent | Set-Content $rootEnvPath -NoNewline
            Write-Host "   ✅ Root .env updated" -ForegroundColor Green
        } else {
            Write-Host "   ❌ Root .env not found!" -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host "   ❌ API key not found in chat-service/.env" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "   ❌ chat-service/.env not found!" -ForegroundColor Red
    exit 1
}

# Step 3: Verify model settings in root .env
Write-Host "`n3️⃣  Verifying model configuration..." -ForegroundColor Yellow
$rootContent = Get-Content $rootEnvPath
$modelCheck = $rootContent | Where-Object { $_ -match "CHAT_MODEL_NAME=.*gemini-2.0-flash" }
if ($modelCheck) {
    Write-Host "   ✅ Models configured to use gemini-2.0-flash" -ForegroundColor Green
} else {
    Write-Host "   ⚠️  WARNING: Model names may need verification" -ForegroundColor Yellow
}

# Step 4: Stop services
Write-Host "`n4️⃣  Stopping all services..." -ForegroundColor Yellow
docker-compose down
Write-Host "   ✅ Services stopped" -ForegroundColor Green

# Step 5: Start services
Write-Host "`n5️⃣  Starting services with new configuration..." -ForegroundColor Yellow
Write-Host "   This may take 30-60 seconds..." -ForegroundColor Gray
docker-compose up -d

# Step 6: Wait for services to initialize
Write-Host "`n6️⃣  Waiting for services to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

# Step 7: Check service status
Write-Host "`n7️⃣  Checking service status..." -ForegroundColor Yellow
$services = docker-compose ps --format "{{.Service}}: {{.Status}}"
foreach ($svc in $services) {
    if ($svc -match "healthy") {
        Write-Host "   ✅ $svc" -ForegroundColor Green
    } elseif ($svc -match "Up") {
        Write-Host "   ⚠️  $svc" -ForegroundColor Yellow
    } else {
        Write-Host "   ❌ $svc" -ForegroundColor Red
    }
}

# Step 8: Check chat-service logs for errors
Write-Host "`n8️⃣  Checking chat-service logs..." -ForegroundColor Yellow
$logs = docker-compose logs chat-service --tail=20 2>&1 | Out-String
if ($logs -match "404.*NOT_FOUND" -or $logs -match "gemini-2.0-flash") {
    Write-Host "   ❌ Still seeing model errors in logs" -ForegroundColor Red
    Write-Host "   Showing last 10 lines:" -ForegroundColor Gray
    docker-compose logs chat-service --tail=10
} elseif ($logs -match "Application startup complete") {
    Write-Host "   ✅ Chat service started successfully" -ForegroundColor Green
} else {
    Write-Host "   ⚠️  Check logs manually for issues" -ForegroundColor Yellow
}

Write-Host "`n" + "=" * 80 -ForegroundColor Cyan
Write-Host "✅ Quick fix complete!" -ForegroundColor Green
Write-Host "=" * 80

Write-Host "`n📋 Next Steps:" -ForegroundColor Cyan
Write-Host "   1. Test the chat endpoint:" -ForegroundColor White
Write-Host '      $body = @{user_id="test"; message="Plan a trip to Sri Lanka"} | ConvertTo-Json' -ForegroundColor Gray
Write-Host '      Invoke-RestMethod -Uri http://localhost:8080/api/chat/chat -Method POST -Headers @{"Content-Type"="application/json"} -Body $body' -ForegroundColor Gray
Write-Host "`n   2. Check logs if needed:" -ForegroundColor White
Write-Host "      docker-compose logs chat-service --tail=50" -ForegroundColor Gray
Write-Host "`n   3. View all services:" -ForegroundColor White
Write-Host "      docker-compose ps" -ForegroundColor Gray
