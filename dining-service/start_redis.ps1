# Start Redis for Local Development
# This script starts a Redis container for local development

Write-Host "Starting Redis for local development..." -ForegroundColor Green

# Check if Docker is running
$dockerRunning = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Docker is not running. Please start Docker Desktop first." -ForegroundColor Red
    Write-Host "Press any key to exit..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

# Check if redis-local container already exists
$existingContainer = docker ps -a --filter "name=redis-local" --format "{{.Names}}"

if ($existingContainer -eq "redis-local") {
    Write-Host "Redis container already exists. Checking status..." -ForegroundColor Yellow
    
    # Check if it's running
    $runningContainer = docker ps --filter "name=redis-local" --format "{{.Names}}"
    
    if ($runningContainer -eq "redis-local") {
        Write-Host "Redis is already running!" -ForegroundColor Green
        Write-Host "Redis is available at: localhost:6379" -ForegroundColor Cyan
    } else {
        Write-Host "Starting existing Redis container..." -ForegroundColor Yellow
        docker start redis-local
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✓ Redis started successfully!" -ForegroundColor Green
            Write-Host "Redis is available at: localhost:6379" -ForegroundColor Cyan
        } else {
            Write-Host "✗ Failed to start Redis container" -ForegroundColor Red
            exit 1
        }
    }
} else {
    Write-Host "Creating new Redis container..." -ForegroundColor Yellow
    docker run -d --name redis-local -p 6379:6379 redis:latest
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Redis container created and started successfully!" -ForegroundColor Green
        Write-Host "Redis is available at: localhost:6379" -ForegroundColor Cyan
        
        # Wait a moment for Redis to initialize
        Start-Sleep -Seconds 2
    } else {
        Write-Host "✗ Failed to create Redis container" -ForegroundColor Red
        exit 1
    }
}

# Test Redis connection
Write-Host "`nTesting Redis connection..." -ForegroundColor Yellow
$testResult = docker exec redis-local redis-cli ping 2>&1

if ($testResult -eq "PONG") {
    Write-Host "✓ Redis is responding correctly!" -ForegroundColor Green
    Write-Host "`n==================================" -ForegroundColor Cyan
    Write-Host "Redis Setup Complete!" -ForegroundColor Green
    Write-Host "==================================" -ForegroundColor Cyan
    Write-Host "You can now run the dining service." -ForegroundColor White
    Write-Host "`nUseful commands:" -ForegroundColor Yellow
    Write-Host "  Stop Redis:   docker stop redis-local" -ForegroundColor Gray
    Write-Host "  Start Redis:  docker start redis-local" -ForegroundColor Gray
    Write-Host "  View logs:    docker logs redis-local" -ForegroundColor Gray
    Write-Host "  Remove Redis: docker rm -f redis-local" -ForegroundColor Gray
} else {
    Write-Host "⚠ Redis container is running but not responding yet. Give it a few seconds." -ForegroundColor Yellow
}

Write-Host "`nPress any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
