# ============================================================================
# Rebuild Any Service Script - Always Clears Cache First
# ============================================================================
# This script ensures a clean rebuild by clearing Docker cache before building
# Usage: .\rebuild-service.ps1 <service-name>
# Example: .\rebuild-service.ps1 chat-service
# ============================================================================

param(
    [Parameter(Mandatory=$true)]
    [string]$ServiceName
)

Write-Host "`n============================================" -ForegroundColor Cyan
Write-Host "🔧 REBUILDING $ServiceName (CLEAN BUILD)" -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

# Verify service exists in docker-compose.yml
$composeContent = Get-Content "docker-compose.yml" -Raw
$servicePattern = "\s{2}${ServiceName}:"
if ($composeContent -notmatch $servicePattern) {
    Write-Host "❌ Service '$ServiceName' not found in docker-compose.yml" -ForegroundColor Red
    Write-Host "Available services:" -ForegroundColor Yellow
    $composeContent | Select-String "^\s{2}[a-z-]+:" | ForEach-Object {
        $serviceName = $_.Matches[0].Value.Trim().TrimEnd(':')
        Write-Host "  - $serviceName" -ForegroundColor Cyan
    }
    exit 1
}

# Step 1: Stop the service
Write-Host "📛 Step 1/5: Stopping $ServiceName..." -ForegroundColor Yellow
docker-compose stop $ServiceName
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Service stopped`n" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: Could not stop service (may not be running)`n" -ForegroundColor Yellow
}

# Step 2: Remove the container
Write-Host "🗑️  Step 2/5: Removing old container..." -ForegroundColor Yellow
docker-compose rm -f $ServiceName
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Container removed`n" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: Could not remove container`n" -ForegroundColor Yellow
}

# Step 3: Clear Docker cache
Write-Host "🧹 Step 3/5: Clearing Docker cache..." -ForegroundColor Yellow
Write-Host "⏳ Checking cache size..." -ForegroundColor Gray

$dfOutput = docker system df
Write-Host $dfOutput -ForegroundColor Gray

Write-Host "`nCleaning up unused Docker resources..." -ForegroundColor Yellow
$pruneOutput = docker system prune -f --volumes 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Docker cache cleared`n" -ForegroundColor Green
    
    # Show what was cleaned
    $pruneOutput | ForEach-Object {
        if ($_ -match "Total reclaimed space") {
            Write-Host "  $_" -ForegroundColor Cyan
        }
    }
} else {
    Write-Host "❌ Failed to clear cache`n" -ForegroundColor Red
    exit 1
}

# Step 4: Build with --no-cache flag
Write-Host "`n🏗️  Step 4/5: Building $ServiceName (no cache)..." -ForegroundColor Yellow
Write-Host "⏳ This may take 2-3 minutes depending on the service...`n" -ForegroundColor Gray

$buildStart = Get-Date
docker-compose build --no-cache $ServiceName
$buildEnd = Get-Date
$buildDuration = ($buildEnd - $buildStart).TotalSeconds

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n✅ Build completed in $([math]::Round($buildDuration, 1)) seconds`n" -ForegroundColor Green
} else {
    Write-Host "`n❌ Build failed!`n" -ForegroundColor Red
    exit 1
}

# Step 5: Start the service
Write-Host "🚀 Step 5/5: Starting $ServiceName..." -ForegroundColor Yellow
docker-compose up -d $ServiceName

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Service started`n" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to start service`n" -ForegroundColor Red
    exit 1
}

# Wait a moment for the service to initialize
Write-Host "⏳ Waiting for service to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Check service health
Write-Host "`n📊 Checking service status..." -ForegroundColor Yellow
Write-Host "----------------------------------------" -ForegroundColor Gray
docker-compose ps $ServiceName
Write-Host "----------------------------------------`n" -ForegroundColor Gray

# Show recent logs
Write-Host "📋 Recent logs:" -ForegroundColor Yellow
Write-Host "----------------------------------------" -ForegroundColor Gray
docker-compose logs $ServiceName --tail=20
Write-Host "----------------------------------------`n" -ForegroundColor Gray

Write-Host "============================================" -ForegroundColor Green
Write-Host "✅ REBUILD COMPLETE!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "$ServiceName is running with fresh build" -ForegroundColor Green
Write-Host "All caches cleared`n" -ForegroundColor Green

# Show quick access commands
Write-Host "Quick commands:" -ForegroundColor Yellow
Write-Host "  View logs:    docker-compose logs $ServiceName -f" -ForegroundColor Cyan
Write-Host "  Restart:      docker-compose restart $ServiceName" -ForegroundColor Cyan
Write-Host "  Stop:         docker-compose stop $ServiceName" -ForegroundColor Cyan
Write-Host "  Shell access: docker-compose exec $ServiceName sh`n" -ForegroundColor Cyan
