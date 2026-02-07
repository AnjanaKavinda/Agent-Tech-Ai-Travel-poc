# Chat Service Database Initialization Script
# Creates the travel_agent_chat database if it doesn't exist

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "Chat Service PostgreSQL Database Setup" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Check if PostgreSQL container is running
Write-Host "Checking PostgreSQL container status..." -ForegroundColor Yellow
$pgContainer = docker-compose ps user-db --quiet

if (-not $pgContainer) {
    Write-Host "❌ ERROR: PostgreSQL container 'user-db' is not running" -ForegroundColor Red
    Write-Host ""
    Write-Host "Start it with:" -ForegroundColor Yellow
    Write-Host "  docker-compose up -d user-db" -ForegroundColor White
    Write-Host ""
    exit 1
}

Write-Host "✅ PostgreSQL container is running" -ForegroundColor Green
Write-Host ""

# Check if database exists
Write-Host "Checking if 'travel_agent_chat' database exists..." -ForegroundColor Yellow
$dbExists = docker exec $pgContainer psql -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='travel_agent_chat'"

if ($dbExists -eq "1") {
    Write-Host "✅ Database 'travel_agent_chat' already exists" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "📦 Creating database 'travel_agent_chat'..." -ForegroundColor Yellow
    
    $createResult = docker exec $pgContainer psql -U postgres -c "CREATE DATABASE travel_agent_chat;"
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Database 'travel_agent_chat' created successfully" -ForegroundColor Green
        Write-Host ""
    } else {
        Write-Host "❌ ERROR: Failed to create database" -ForegroundColor Red
        Write-Host $createResult
        exit 1
    }
}

# Verify connection
Write-Host "Verifying database connection..." -ForegroundColor Yellow
$connectionTest = docker exec $pgContainer psql -U postgres -d travel_agent_chat -c "SELECT 'Connection successful' as status;"

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Successfully connected to 'travel_agent_chat' database" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "❌ ERROR: Could not connect to database" -ForegroundColor Red
    exit 1
}

# Show database info
Write-Host "Database Information:" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
docker exec $pgContainer psql -U postgres -d travel_agent_chat -c "
    SELECT 
        current_database() as database,
        current_user as user,
        version() as postgres_version;
"
Write-Host ""

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "✅ Database setup complete!" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. cd chat-service" -ForegroundColor White
Write-Host "  2. pip install -r requirements.txt --upgrade" -ForegroundColor White
Write-Host "  3. python init_chat_db.py" -ForegroundColor White
Write-Host "  4. python test_chat_db.py" -ForegroundColor White
Write-Host ""
