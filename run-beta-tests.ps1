# 🚀 End-to-End Deployment & Test Script
# Beta Release Preparation
# Date: February 6, 2026

param(
    [switch]$SkipBuild,
    [switch]$QuickTest,
    [switch]$FullTest,
    [switch]$StopOnly
)

$ErrorActionPreference = "Continue"

# Colors
function Write-Header { param($text) Write-Host "`n$text" -ForegroundColor Cyan }
function Write-Success { param($text) Write-Host "  ✅ $text" -ForegroundColor Green }
function Write-Error-Custom { param($text) Write-Host "  ❌ $text" -ForegroundColor Red }
function Write-Info { param($text) Write-Host "  ℹ️  $text" -ForegroundColor Yellow }
function Write-Step { param($text) Write-Host "`n📋 $text" -ForegroundColor Yellow }

Write-Host "`n═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "    🚀 AGENT-TECH AI TRAVEL - BETA DEPLOYMENT & TEST" -ForegroundColor Green
Write-Host "═══════════════════════════════════════════════════════════`n" -ForegroundColor Cyan

# ============================================================================
# PHASE 1: PRE-DEPLOYMENT CHECKS
# ============================================================================

Write-Step "PHASE 1: Pre-Deployment Checks"

# Check Docker
Write-Info "Checking Docker installation..."
try {
    $dockerVersion = docker --version
    Write-Success "Docker installed: $dockerVersion"
} catch {
    Write-Error-Custom "Docker not installed or not running!"
    exit 1
}

# Check docker-compose
Write-Info "Checking docker-compose..."
try {
    $composeVersion = docker-compose --version
    Write-Success "docker-compose installed: $composeVersion"
} catch {
    Write-Error-Custom "docker-compose not installed!"
    exit 1
}

# Check .env file
Write-Info "Checking environment configuration..."
if (Test-Path ".env") {
    Write-Success ".env file exists"
    
    # Check critical variables
    $envContent = Get-Content ".env" -Raw
    $criticalVars = @("GOOGLE_API_KEY", "REDIS_HOST", "POSTGRES_HOST", "JWT_SECRET_KEY")
    $missingVars = @()
    
    foreach ($var in $criticalVars) {
        if ($envContent -match "$var=.+") {
            Write-Success "$var is configured"
        } else {
            Write-Error-Custom "$var is NOT configured"
            $missingVars += $var
        }
    }
    
    if ($missingVars.Count -gt 0) {
        Write-Error-Custom "Missing environment variables: $($missingVars -join ', ')"
        Write-Info "Please configure these in .env file before proceeding"
        exit 1
    }
} else {
    Write-Error-Custom ".env file not found!"
    Write-Info "Create .env file from .env.production.template"
    exit 1
}

# Check docker-compose.yml
if (Test-Path "docker-compose.yml") {
    Write-Success "docker-compose.yml exists"
} else {
    Write-Error-Custom "docker-compose.yml not found!"
    exit 1
}

# ============================================================================
# PHASE 2: STOP EXISTING CONTAINERS
# ============================================================================

if ($StopOnly) {
    Write-Step "STOPPING ALL CONTAINERS (Stop-Only Mode)"
    docker-compose down -v
    Write-Success "All containers stopped and volumes removed"
    exit 0
}

Write-Step "PHASE 2: Stopping Existing Containers"
Write-Info "Stopping any running containers..."
docker-compose down 2>$null
Write-Success "Existing containers stopped"

# ============================================================================
# PHASE 3: BUILD DOCKER IMAGES
# ============================================================================

if (-not $SkipBuild) {
    Write-Step "PHASE 3: Building Docker Images"
    Write-Info "Building all services (this may take 5-10 minutes)..."
    Write-Info "Building with --no-cache for fresh build..."
    
    $buildStart = Get-Date
    docker-compose build --no-cache
    $buildEnd = Get-Date
    $buildDuration = ($buildEnd - $buildStart).TotalSeconds
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "All images built successfully in $([math]::Round($buildDuration, 2)) seconds"
    } else {
        Write-Error-Custom "Build failed! Check errors above"
        exit 1
    }
} else {
    Write-Step "PHASE 3: Skipping Build (using existing images)"
}

# ============================================================================
# PHASE 4: START ALL SERVICES
# ============================================================================

Write-Step "PHASE 4: Starting All Services"
Write-Info "Starting containers in detached mode..."

docker-compose up -d

if ($LASTEXITCODE -eq 0) {
    Write-Success "All services started"
} else {
    Write-Error-Custom "Failed to start services!"
    exit 1
}

# Wait for services to initialize
Write-Info "Waiting for services to initialize (30 seconds)..."
Start-Sleep -Seconds 30

# ============================================================================
# PHASE 5: VERIFY SERVICES ARE RUNNING
# ============================================================================

Write-Step "PHASE 5: Verifying Services"

# Check container status
Write-Info "Checking container status..."
$containers = docker-compose ps --format json | ConvertFrom-Json

if ($containers) {
    $runningCount = 0
    $totalCount = 0
    
    foreach ($container in $containers) {
        $totalCount++
        $name = $container.Name
        $state = $container.State
        
        if ($state -eq "running") {
            Write-Success "$name is running"
            $runningCount++
        } else {
            Write-Error-Custom "$name is $state"
        }
    }
    
    Write-Info "Services running: $runningCount / $totalCount"
    
    if ($runningCount -lt $totalCount) {
        Write-Error-Custom "Not all services are running!"
        Write-Info "Check logs with: docker-compose logs"
    }
} else {
    Write-Error-Custom "No containers found!"
    exit 1
}

# ============================================================================
# PHASE 6: HEALTH CHECKS
# ============================================================================

Write-Step "PHASE 6: Health Checks"

$services = @(
    @{Name="Travel Planner"; Port=8001; Path="/health"},
    @{Name="Transport"; Port=8002; Path="/health"},
    @{Name="Sightseeing"; Port=8003; Path="/health"},
    @{Name="Dining"; Port=8004; Path="/health"},
    @{Name="Accommodation"; Port=8005; Path="/health"},
    @{Name="Chat"; Port=8006; Path="/health"},
    @{Name="Memory"; Port=8007; Path="/health"},
    @{Name="Auth"; Port=8008; Path="/health"}
)

Write-Info "Checking service health endpoints..."
$healthyServices = 0

foreach ($service in $services) {
    $url = "http://localhost:$($service.Port)$($service.Path)"
    try {
        $response = Invoke-WebRequest -Uri $url -TimeoutSec 5 -UseBasicParsing
        if ($response.StatusCode -eq 200) {
            Write-Success "$($service.Name) is healthy"
            $healthyServices++
        } else {
            Write-Error-Custom "$($service.Name) returned status $($response.StatusCode)"
        }
    } catch {
        Write-Error-Custom "$($service.Name) health check failed: $($_.Exception.Message)"
    }
}

Write-Info "Healthy services: $healthyServices / $($services.Count)"

# ============================================================================
# PHASE 7: DATABASE CHECKS
# ============================================================================

Write-Step "PHASE 7: Database Checks"

# PostgreSQL
Write-Info "Checking PostgreSQL..."
try {
    $pgCheck = docker-compose exec -T postgres pg_isready 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Success "PostgreSQL is ready"
    } else {
        Write-Error-Custom "PostgreSQL is not ready"
    }
} catch {
    Write-Error-Custom "PostgreSQL check failed"
}

# Redis
Write-Info "Checking Redis..."
try {
    $redisCheck = docker-compose exec -T redis redis-cli ping 2>&1
    if ($redisCheck -match "PONG") {
        Write-Success "Redis is ready"
    } else {
        Write-Error-Custom "Redis is not responding"
    }
} catch {
    Write-Error-Custom "Redis check failed"
}

# ============================================================================
# PHASE 8: RUN TESTS
# ============================================================================

if ($QuickTest -or $FullTest) {
    Write-Step "PHASE 8: Running Tests"
    
    if ($QuickTest) {
        Write-Info "Running quick integration tests..."
        if (Test-Path "tests/integration/test_individual_services.py") {
            python -m pytest tests/integration/test_individual_services.py -v --tb=short
        } else {
            Write-Info "Quick test file not found, skipping..."
        }
    }
    
    if ($FullTest) {
        Write-Info "Running full test suite..."
        if (Test-Path "tests/integration") {
            python -m pytest tests/integration/ -v --tb=short
        } else {
            Write-Info "Integration tests not found, skipping..."
        }
    }
}

# ============================================================================
# PHASE 9: DISPLAY SERVICE INFORMATION
# ============================================================================

Write-Step "PHASE 9: Service Information"

Write-Host "`n╔══════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║              🌐 SERVICE ENDPOINTS                        ║" -ForegroundColor Cyan
Write-Host "╠══════════════════════════════════════════════════════════╣" -ForegroundColor Cyan
Write-Host "║                                                          ║" -ForegroundColor Cyan
Write-Host "║  API Gateway:         http://localhost                  ║" -ForegroundColor White
Write-Host "║  Travel Planner:      http://localhost:8001             ║" -ForegroundColor White
Write-Host "║  Transport:           http://localhost:8002             ║" -ForegroundColor White
Write-Host "║  Sightseeing:         http://localhost:8003             ║" -ForegroundColor White
Write-Host "║  Dining:              http://localhost:8004             ║" -ForegroundColor White
Write-Host "║  Accommodation:       http://localhost:8005             ║" -ForegroundColor White
Write-Host "║  Chat:                http://localhost:8006             ║" -ForegroundColor White
Write-Host "║  Memory:              http://localhost:8007             ║" -ForegroundColor White
Write-Host "║  Auth:                http://localhost:8008             ║" -ForegroundColor White
Write-Host "║                                                          ║" -ForegroundColor Cyan
Write-Host "║  PostgreSQL:          localhost:5432                    ║" -ForegroundColor White
Write-Host "║  Redis:               localhost:6379                    ║" -ForegroundColor White
Write-Host "║                                                          ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

Write-Header "📋 USEFUL COMMANDS"
Write-Host "  View logs:           docker-compose logs -f [service-name]" -ForegroundColor Gray
Write-Host "  View all logs:       docker-compose logs -f" -ForegroundColor Gray
Write-Host "  Check status:        docker-compose ps" -ForegroundColor Gray
Write-Host "  Stop services:       docker-compose down" -ForegroundColor Gray
Write-Host "  Restart service:     docker-compose restart [service-name]" -ForegroundColor Gray
Write-Host "  View service stats:  docker stats" -ForegroundColor Gray

Write-Header "🧪 TEST COMMANDS"
Write-Host "  Quick test:          .\run-beta-tests.ps1 -QuickTest" -ForegroundColor Gray
Write-Host "  Full test:           .\run-beta-tests.ps1 -FullTest" -ForegroundColor Gray
Write-Host "  Integration tests:   pytest tests/integration/ -v" -ForegroundColor Gray
Write-Host "  Service tests:       pytest tests/service-specific/ -v" -ForegroundColor Gray

# ============================================================================
# DEPLOYMENT SUMMARY
# ============================================================================

Write-Host "`n═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "                   ✅ DEPLOYMENT COMPLETE" -ForegroundColor Green
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan

Write-Host "`n📊 DEPLOYMENT SUMMARY:" -ForegroundColor Yellow
Write-Host "  Services Running: $runningCount / $totalCount" -ForegroundColor White
Write-Host "  Healthy Services: $healthyServices / $($services.Count)" -ForegroundColor White
Write-Host "  Database Status: $(if ($pgCheck -match 'accepting') { 'Ready ✅' } else { 'Check Required ⚠️' })" -ForegroundColor White
Write-Host "  Cache Status: $(if ($redisCheck -match 'PONG') { 'Ready ✅' } else { 'Check Required ⚠️' })" -ForegroundColor White

if ($runningCount -eq $totalCount -and $healthyServices -eq $services.Count) {
    Write-Host "`n🎉 ALL SYSTEMS GO! Ready for beta testing!" -ForegroundColor Green
    Write-Host "`n📖 Next Steps:" -ForegroundColor Yellow
    Write-Host "  1. Review the E2E test plan: docs/testing/E2E_BETA_TEST_PLAN.md" -ForegroundColor White
    Write-Host "  2. Run quick tests: .\run-beta-tests.ps1 -QuickTest" -ForegroundColor White
    Write-Host "  3. Start manual testing via API or frontend" -ForegroundColor White
    Write-Host "  4. Monitor logs for any issues" -ForegroundColor White
} else {
    Write-Host "`n⚠️  ATTENTION REQUIRED" -ForegroundColor Yellow
    Write-Host "  Some services may not be fully operational" -ForegroundColor White
    Write-Host "  Check logs: docker-compose logs" -ForegroundColor White
    Write-Host "  Review failed services above" -ForegroundColor White
}

Write-Host "`n═══════════════════════════════════════════════════════════`n" -ForegroundColor Cyan
