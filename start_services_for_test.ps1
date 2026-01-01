# PowerShell script to start all services for integration testing
# This script starts services in separate PowerShell windows

$ErrorActionPreference = "Stop"

$projectRoot = "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting Travel Planner Services" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Function to start a service in a new window
function Start-Service {
    param(
        [string]$ServiceName,
        [string]$ServicePath,
        [int]$Port
    )
    
    Write-Host "Starting $ServiceName on port $Port..." -ForegroundColor Green
    
    $fullPath = Join-Path $projectRoot $ServicePath
    
    # Start in a new PowerShell window
    Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
        Set-Location '$fullPath'
        Write-Host '$ServiceName starting on port $Port...' -ForegroundColor Yellow
        python main.py
"@
    
    Write-Host "  -> $ServiceName window opened" -ForegroundColor Gray
    Start-Sleep -Seconds 2
}

# Start services
Write-Host "Note: Each service will open in a separate window" -ForegroundColor Yellow
Write-Host "Press Ctrl+C in each window to stop a service" -ForegroundColor Yellow
Write-Host ""

Start-Service "Travel Planner Service" "travel-planner-service" 8005
Start-Service "Dining Service" "dining-service" 8008
Start-Service "Sightseeing Service" "sightseeing-service" 8007
Start-Service "Transport Service" "transport-service" 8010

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "All services started!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Service URLs:" -ForegroundColor Yellow
Write-Host "  Travel Planner: http://localhost:8005" -ForegroundColor White
Write-Host "  Dining:         http://localhost:8008" -ForegroundColor White
Write-Host "  Sightseeing:    http://localhost:8007" -ForegroundColor White
Write-Host "  Transport:      http://localhost:8010" -ForegroundColor White
Write-Host ""
Write-Host "Wait 10-15 seconds for services to initialize, then run:" -ForegroundColor Yellow
Write-Host "  python test_integration.py" -ForegroundColor Cyan
Write-Host ""
Write-Host "To stop all services, close each window or press Ctrl+C in each." -ForegroundColor Yellow
