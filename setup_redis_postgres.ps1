# Quick Setup Script for Redis & PostgreSQL
# ==========================================
# PowerShell script to quickly start Redis and PostgreSQL using Docker

Write-Host "=" -NoNewline; Write-Host ("=" * 59)
Write-Host "REDIS & POSTGRESQL QUICK SETUP"
Write-Host "=" -NoNewline; Write-Host ("=" * 59)
Write-Host ""

# Check if Docker is running
Write-Host "Checking Docker..." -ForegroundColor Cyan
try {
    docker version | Out-Null
    Write-Host "✅ Docker is running" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker is not running or not installed" -ForegroundColor Red
    Write-Host "   Please start Docker Desktop first" -ForegroundColor Yellow
    exit 1
}

Write-Host ""

# Check if docker-compose.yml exists
if (-not (Test-Path "docker-compose.yml")) {
    Write-Host "❌ docker-compose.yml not found" -ForegroundColor Red
    Write-Host "   Please run this script from the project root directory" -ForegroundColor Yellow
    exit 1
}

Write-Host "Starting Redis and PostgreSQL..." -ForegroundColor Cyan
Write-Host ""

# Start Redis
Write-Host "Starting Redis..." -ForegroundColor Yellow
docker-compose up -d redis

# Start PostgreSQL
Write-Host "Starting PostgreSQL..." -ForegroundColor Yellow
docker-compose up -d user-db

Write-Host ""
Write-Host "Waiting for services to be healthy (this may take 10-20 seconds)..." -ForegroundColor Cyan

# Wait for services to be healthy
$maxWait = 30
$waited = 0

while ($waited -lt $maxWait) {
    $redisStatus = docker-compose ps redis --format json | ConvertFrom-Json | Select-Object -ExpandProperty Health
    $dbStatus = docker-compose ps user-db --format json | ConvertFrom-Json | Select-Object -ExpandProperty Health
    
    if ($redisStatus -eq "healthy" -and $dbStatus -eq "healthy") {
        break
    }
    
    Start-Sleep -Seconds 2
    $waited += 2
    Write-Host "." -NoNewline
}

Write-Host ""
Write-Host ""

# Check final status
Write-Host "Checking service status..." -ForegroundColor Cyan
docker-compose ps redis user-db

Write-Host ""

# Test connections
Write-Host "Testing connections..." -ForegroundColor Cyan
Write-Host ""

# Test Redis
Write-Host "Testing Redis..." -ForegroundColor Yellow
try {
    $redisPing = docker exec $(docker-compose ps -q redis) redis-cli ping 2>&1
    if ($redisPing -eq "PONG") {
        Write-Host "✅ Redis is responding" -ForegroundColor Green
    } else {
        Write-Host "⚠️  Redis response unexpected: $redisPing" -ForegroundColor Yellow
    }
} catch {
    Write-Host "❌ Redis connection failed: $_" -ForegroundColor Red
}

# Test PostgreSQL
Write-Host "Testing PostgreSQL..." -ForegroundColor Yellow
try {
    $pgTest = docker exec $(docker-compose ps -q user-db) psql -U app -d travel -c "SELECT 1;" 2>&1
    if ($pgTest -match "1 row") {
        Write-Host "✅ PostgreSQL is responding" -ForegroundColor Green
    } else {
        Write-Host "⚠️  PostgreSQL response unexpected" -ForegroundColor Yellow
    }
} catch {
    Write-Host "❌ PostgreSQL connection failed: $_" -ForegroundColor Red
}

Write-Host ""
Write-Host "=" -NoNewline; Write-Host ("=" * 59)
Write-Host "SETUP COMPLETE"
Write-Host "=" -NoNewline; Write-Host ("=" * 59)
Write-Host ""

Write-Host "Connection Details:" -ForegroundColor Cyan
Write-Host "  Redis:      redis://localhost:6379" -ForegroundColor White
Write-Host "  PostgreSQL: postgresql://app:app@localhost:5432/travel" -ForegroundColor White
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "  1. Run connection test:" -ForegroundColor White
Write-Host "     python test_redis_postgres.py" -ForegroundColor Gray
Write-Host ""
Write-Host "  2. Start your services:" -ForegroundColor White
Write-Host "     docker-compose up -d" -ForegroundColor Gray
Write-Host ""
Write-Host "  3. Check logs:" -ForegroundColor White
Write-Host "     docker-compose logs -f" -ForegroundColor Gray
Write-Host ""

Write-Host "Useful Commands:" -ForegroundColor Cyan
Write-Host "  Stop services:    docker-compose stop redis user-db" -ForegroundColor Gray
Write-Host "  Restart services: docker-compose restart redis user-db" -ForegroundColor Gray
Write-Host "  View logs:        docker-compose logs redis user-db" -ForegroundColor Gray
Write-Host "  Remove services:  docker-compose down" -ForegroundColor Gray
Write-Host ""

Write-Host "Documentation: See REDIS_POSTGRES_SETUP.md for details" -ForegroundColor Yellow
Write-Host ""
