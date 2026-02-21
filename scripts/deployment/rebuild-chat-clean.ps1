# ============================================================================
# Rebuild Chat Service Script - Always Clears Cache First
# ============================================================================
# This script ensures a clean rebuild by clearing Docker cache before building
# Usage: .\rebuild-chat-clean.ps1
# ============================================================================

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host " REBUILDING CHAT SERVICE (CLEAN BUILD)" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Stop the chat service
Write-Host "Step 1/5: Stopping chat-service..." -ForegroundColor Yellow
docker-compose stop chat-service
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Chat service stopped" -ForegroundColor Green
    Write-Host ""
}

# Step 2: Remove the container
Write-Host "Step 2/5: Removing old container..." -ForegroundColor Yellow
docker-compose rm -f chat-service
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Container removed" -ForegroundColor Green
    Write-Host ""
}

# Step 3: Clear Docker cache
Write-Host "Step 3/5: Clearing Docker cache..." -ForegroundColor Yellow
Write-Host "This will free up disk space..." -ForegroundColor Gray

docker system prune -f --volumes
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Docker cache cleared" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "ERROR: Failed to clear cache" -ForegroundColor Red
    exit 1
}

# Step 4: Build with --no-cache flag
Write-Host "Step 4/5: Building chat-service (no cache)..." -ForegroundColor Yellow
Write-Host "This may take 2-3 minutes..." -ForegroundColor Gray
Write-Host ""

$buildStart = Get-Date
docker-compose build --no-cache chat-service
$buildEnd = Get-Date
$buildDuration = ($buildEnd - $buildStart).TotalSeconds

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "SUCCESS: Build completed in $([math]::Round($buildDuration, 1)) seconds" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host ""
    Write-Host "ERROR: Build failed!" -ForegroundColor Red
    exit 1
}

# Step 5: Start the service
Write-Host "Step 5/5: Starting chat-service..." -ForegroundColor Yellow
docker-compose up -d chat-service

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Chat service started" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "ERROR: Failed to start service" -ForegroundColor Red
    exit 1
}

# Wait for service to initialize
Write-Host "Waiting for service to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Check service status
Write-Host ""
Write-Host "Checking service status..." -ForegroundColor Yellow
Write-Host "----------------------------------------" -ForegroundColor Gray
docker-compose ps chat-service
Write-Host "----------------------------------------" -ForegroundColor Gray

# Show recent logs
Write-Host ""
Write-Host "Recent logs:" -ForegroundColor Yellow
Write-Host "----------------------------------------" -ForegroundColor Gray
docker-compose logs chat-service --tail=20
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host " REBUILD COMPLETE!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "Chat service is running with fresh build" -ForegroundColor Green
Write-Host "All caches cleared" -ForegroundColor Green
Write-Host ""
