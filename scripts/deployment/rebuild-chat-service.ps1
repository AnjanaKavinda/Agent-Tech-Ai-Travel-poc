# ============================================================================
# Rebuild Chat Service Script - Always Clears Cache First
# ============================================================================
# This script ensures a clean rebuild by clearing Docker cache before building
# Usage: .\rebuild-chat-service.ps1
# ============================================================================

Write-Host "`n============================================" -ForegroundColor Cyan
Write-Host "🔧 REBUILDING CHAT SERVICE (CLEAN BUILD)" -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

# Step 1: Stop the chat service
Write-Host "📛 Step 1/5: Stopping chat-service..." -ForegroundColor Yellow
docker-compose stop chat-service
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Chat service stopped`n" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: Could not stop chat service (may not be running)`n" -ForegroundColor Yellow
}

# Step 2: Remove the container
Write-Host "🗑️  Step 2/5: Removing old container..." -ForegroundColor Yellow
docker-compose rm -f chat-service
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Container removed`n" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: Could not remove container`n" -ForegroundColor Yellow
}

# Step 3: Clear Docker cache
Write-Host "🧹 Step 3/5: Clearing Docker cache..." -ForegroundColor Yellow
$cacheBefore = docker system df | Select-String "Build Cache" | Out-String
Write-Host "Cache before: $cacheBefore" -ForegroundColor Gray

docker system prune -f --volumes
if ($LASTEXITCODE -eq 0) {
    $cacheAfter = docker system df | Select-String "Build Cache" | Out-String
    Write-Host "✅ Docker cache cleared" -ForegroundColor Green
    Write-Host "Cache after: $cacheAfter`n" -ForegroundColor Gray
} else {
    Write-Host "❌ Failed to clear cache`n" -ForegroundColor Red
    exit 1
}

# Step 4: Build with --no-cache flag
Write-Host "🏗️  Step 4/5: Building chat-service (no cache)..." -ForegroundColor Yellow
Write-Host "⏳ This may take 2-3 minutes...`n" -ForegroundColor Gray

$buildStart = Get-Date
docker-compose build --no-cache chat-service
$buildEnd = Get-Date
$buildDuration = ($buildEnd - $buildStart).TotalSeconds

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n✅ Build completed in $([math]::Round($buildDuration, 1)) seconds`n" -ForegroundColor Green
} else {
    Write-Host "`n❌ Build failed!`n" -ForegroundColor Red
    exit 1
}

# Step 5: Start the service
Write-Host "🚀 Step 5/5: Starting chat-service..." -ForegroundColor Yellow
docker-compose up -d chat-service

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Chat service started`n" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to start service`n" -ForegroundColor Red
    exit 1
}

# Wait a moment for the service to initialize
Write-Host "⏳ Waiting for service to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Check service health
Write-Host "`n📊 Checking service status..." -ForegroundColor Yellow
$containerStatus = docker-compose ps chat-service | Select-String "chat-service"
Write-Host $containerStatus -ForegroundColor Cyan

# Show recent logs
Write-Host "`n📋 Recent logs:" -ForegroundColor Yellow
Write-Host "----------------------------------------" -ForegroundColor Gray
docker-compose logs chat-service --tail=15
Write-Host "----------------------------------------`n" -ForegroundColor Gray

Write-Host "============================================" -ForegroundColor Green
Write-Host "✅ REBUILD COMPLETE!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "Chat service is running with fresh build" -ForegroundColor Green
Write-Host "All caches cleared and environment loaded`n" -ForegroundColor Green
