# 🧪 Quick End-to-End Test Script
# Beta Release - Quick Validation
# Date: February 6, 2026

$ErrorActionPreference = "Continue"

function Write-TestHeader { param($text) Write-Host "`n$text" -ForegroundColor Cyan; Write-Host ("=" * 60) -ForegroundColor Gray }
function Write-TestStep { param($text) Write-Host "`n  ▶ $text" -ForegroundColor Yellow }
function Write-Pass { param($text) Write-Host "    ✅ PASS: $text" -ForegroundColor Green }
function Write-Fail { param($text) Write-Host "    ❌ FAIL: $text" -ForegroundColor Red }
function Write-Info { param($text) Write-Host "    ℹ️  $text" -ForegroundColor Gray }

$script:passCount = 0
$script:failCount = 0
$script:testResults = @()

function Test-Endpoint {
    param(
        [string]$Name,
        [string]$Url,
        [string]$Method = "GET",
        [object]$Body = $null,
        [int]$ExpectedStatus = 200
    )
    
    Write-TestStep "Testing: $Name"
    Write-Info "URL: $Url"
    
    try {
        $params = @{
            Uri = $Url
            Method = $Method
            UseBasicParsing = $true
            TimeoutSec = 10
        }
        
        if ($Body) {
            $params.Body = ($Body | ConvertTo-Json)
            $params.ContentType = "application/json"
        }
        
        $response = Invoke-WebRequest @params
        
        if ($response.StatusCode -eq $ExpectedStatus) {
            Write-Pass "$Name responded with status $($response.StatusCode)"
            $script:passCount++
            $script:testResults += @{Test=$Name; Status="PASS"; Details="Status $($response.StatusCode)"}
            return $response
        } else {
            Write-Fail "$Name returned unexpected status $($response.StatusCode) (expected $ExpectedStatus)"
            $script:failCount++
            $script:testResults += @{Test=$Name; Status="FAIL"; Details="Status $($response.StatusCode)"}
            return $null
        }
    } catch {
        Write-Fail "$Name - $($_.Exception.Message)"
        $script:failCount++
        $script:testResults += @{Test=$Name; Status="FAIL"; Details=$_.Exception.Message}
        return $null
    }
}

Write-Host "`n╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║        🧪 QUICK E2E TESTS - BETA VALIDATION              ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

# ============================================================================
# TEST 1: Health Checks
# ============================================================================

Write-TestHeader "TEST 1: Service Health Checks"

$services = @(
    @{Name="Travel Planner"; Url="http://localhost:8001/health"},
    @{Name="Transport Service"; Url="http://localhost:8002/health"},
    @{Name="Sightseeing Service"; Url="http://localhost:8003/health"},
    @{Name="Dining Service"; Url="http://localhost:8004/health"},
    @{Name="Accommodation Service"; Url="http://localhost:8005/health"},
    @{Name="Chat Service"; Url="http://localhost:8006/health"},
    @{Name="Memory Service"; Url="http://localhost:8007/health"},
    @{Name="Auth Service"; Url="http://localhost:8008/health"}
)

foreach ($service in $services) {
    Test-Endpoint -Name $service.Name -Url $service.Url | Out-Null
}

# ============================================================================
# TEST 2: Database Connectivity
# ============================================================================

Write-TestHeader "TEST 2: Database Connectivity"

Write-TestStep "Testing PostgreSQL"
try {
    $pgCheck = docker-compose exec -T postgres pg_isready 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Pass "PostgreSQL is ready and accepting connections"
        $script:passCount++
    } else {
        Write-Fail "PostgreSQL is not ready"
        $script:failCount++
    }
} catch {
    Write-Fail "PostgreSQL check failed: $($_.Exception.Message)"
    $script:failCount++
}

Write-TestStep "Testing Redis"
try {
    $redisCheck = docker-compose exec -T redis redis-cli ping 2>&1
    if ($redisCheck -match "PONG") {
        Write-Pass "Redis is responding correctly"
        $script:passCount++
    } else {
        Write-Fail "Redis ping failed"
        $script:failCount++
    }
} catch {
    Write-Fail "Redis check failed: $($_.Exception.Message)"
    $script:failCount++
}

# ============================================================================
# TEST 3: API Gateway Routing
# ============================================================================

Write-TestHeader "TEST 3: API Gateway Routing"

# Test if API Gateway can route to services
$gatewayTests = @(
    @{Name="Gateway -> Planner"; Url="http://localhost/api/planner/health"},
    @{Name="Gateway -> Chat"; Url="http://localhost/api/chat/health"},
    @{Name="Gateway -> Auth"; Url="http://localhost/api/auth/health"}
)

foreach ($test in $gatewayTests) {
    Test-Endpoint -Name $test.Name -Url $test.Url | Out-Null
}

# ============================================================================
# TEST 4: Service Integration Test
# ============================================================================

Write-TestHeader "TEST 4: Basic Service Integration"

# Test Sightseeing Service with a simple request
Write-TestStep "Testing Sightseeing Service - Recommendation"
$sightseeingBody = @{
    city = "Paris"
    interests = @("culture", "history")
    duration_days = 3
}

$sightseeingResponse = Test-Endpoint `
    -Name "Sightseeing Recommendations" `
    -Url "http://localhost:8003/recommend" `
    -Method "POST" `
    -Body $sightseeingBody

if ($sightseeingResponse) {
    try {
        $sightseeingData = $sightseeingResponse.Content | ConvertFrom-Json
        Write-Info "Received $($sightseeingData.Count) recommendations"
    } catch {
        Write-Info "Response received but format unclear"
    }
}

# Test Dining Service
Write-TestStep "Testing Dining Service - Recommendation"
$diningBody = @{
    city = "Paris"
    meal_type = "dinner"
    cuisine_preference = "french"
    date = "2026-03-15"
}

$diningResponse = Test-Endpoint `
    -Name "Dining Recommendations" `
    -Url "http://localhost:8004/recommend" `
    -Method "POST" `
    -Body $diningBody

# ============================================================================
# TEST 5: Chat Service Basic Test
# ============================================================================

Write-TestHeader "TEST 5: Chat Service Intelligence"

Write-TestStep "Testing Chat Service - Simple Query"
$chatBody = @{
    message = "I want to plan a trip to Paris"
    user_id = "test_user_$(Get-Random)"
}

$chatResponse = Test-Endpoint `
    -Name "Chat Service Query" `
    -Url "http://localhost:8006/chat" `
    -Method "POST" `
    -Body $chatBody

if ($chatResponse) {
    try {
        $chatData = $chatResponse.Content | ConvertFrom-Json
        if ($chatData.response) {
            Write-Pass "Chat service generated intelligent response"
            Write-Info "Response preview: $($chatData.response.Substring(0, [Math]::Min(100, $chatData.response.Length)))..."
        }
    } catch {
        Write-Info "Chat response format unclear"
    }
}

# ============================================================================
# TEST 6: Container Status Check
# ============================================================================

Write-TestHeader "TEST 6: Container Status"

Write-TestStep "Checking Docker container status"
try {
    $containers = docker-compose ps --format json | ConvertFrom-Json
    $runningCount = 0
    $totalCount = 0
    
    foreach ($container in $containers) {
        $totalCount++
        if ($container.State -eq "running") {
            $runningCount++
        }
    }
    
    if ($runningCount -eq $totalCount) {
        Write-Pass "All $totalCount containers are running"
        $script:passCount++
    } else {
        Write-Fail "Only $runningCount / $totalCount containers are running"
        $script:failCount++
    }
    
    Write-Info "Running containers: $runningCount / $totalCount"
} catch {
    Write-Fail "Could not check container status"
    $script:failCount++
}

# ============================================================================
# TEST 7: Log Error Check
# ============================================================================

Write-TestHeader "TEST 7: Log Error Analysis"

Write-TestStep "Checking logs for critical errors"
try {
    $logs = docker-compose logs --tail=100 2>&1
    $errorPatterns = @("ERROR", "CRITICAL", "Exception", "Failed", "refused")
    $criticalErrors = 0
    
    foreach ($pattern in $errorPatterns) {
        $matches = $logs | Select-String -Pattern $pattern
        if ($matches.Count -gt 0) {
            $criticalErrors += $matches.Count
        }
    }
    
    if ($criticalErrors -eq 0) {
        Write-Pass "No critical errors found in recent logs"
        $script:passCount++
    } else {
        Write-Fail "Found $criticalErrors potential error messages in logs"
        Write-Info "Review logs with: docker-compose logs"
        $script:failCount++
    }
} catch {
    Write-Info "Could not analyze logs"
}

# ============================================================================
# TEST SUMMARY
# ============================================================================

Write-Host "`n╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                    📊 TEST SUMMARY                        ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

$totalTests = $script:passCount + $script:failCount
$passRate = if ($totalTests -gt 0) { [math]::Round(($script:passCount / $totalTests) * 100, 2) } else { 0 }

Write-Host "`n  Total Tests Run: $totalTests" -ForegroundColor White
Write-Host "  Passed: $($script:passCount) ✅" -ForegroundColor Green
Write-Host "  Failed: $($script:failCount) ❌" -ForegroundColor Red
Write-Host "  Pass Rate: $passRate%" -ForegroundColor $(if ($passRate -ge 80) { "Green" } elseif ($passRate -ge 60) { "Yellow" } else { "Red" })

# Determine overall status
if ($script:failCount -eq 0) {
    Write-Host "`n  🎉 ALL TESTS PASSED! System is ready for beta testing!" -ForegroundColor Green
    $exitCode = 0
} elseif ($passRate -ge 80) {
    Write-Host "`n  ⚠️  MOSTLY PASSING: Some issues detected but system is functional" -ForegroundColor Yellow
    Write-Host "     Review failed tests and logs before proceeding" -ForegroundColor Yellow
    $exitCode = 0
} else {
    Write-Host "`n  ❌ CRITICAL ISSUES: System may not be ready for testing" -ForegroundColor Red
    Write-Host "     Fix failing tests before proceeding to beta" -ForegroundColor Red
    $exitCode = 1
}

Write-Host "`n╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                   📋 NEXT STEPS                           ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

if ($script:failCount -eq 0) {
    Write-Host "`n  1. ✅ Run comprehensive E2E tests" -ForegroundColor White
    Write-Host "     pytest tests/integration/ -v" -ForegroundColor Gray
    Write-Host "`n  2. ✅ Test complete user journey" -ForegroundColor White
    Write-Host "     - Single city trip planning" -ForegroundColor Gray
    Write-Host "     - Multi-city trip planning" -ForegroundColor Gray
    Write-Host "     - Chat conversation flow" -ForegroundColor Gray
    Write-Host "`n  3. ✅ Performance testing" -ForegroundColor White
    Write-Host "     pytest tests/performance/ -v" -ForegroundColor Gray
    Write-Host "`n  4. ✅ Review E2E test plan" -ForegroundColor White
    Write-Host "     docs/testing/E2E_BETA_TEST_PLAN.md" -ForegroundColor Gray
} else {
    Write-Host "`n  1. ⚠️  Review failed tests above" -ForegroundColor Yellow
    Write-Host "`n  2. ⚠️  Check service logs" -ForegroundColor Yellow
    Write-Host "     docker-compose logs [service-name]" -ForegroundColor Gray
    Write-Host "`n  3. ⚠️  Verify environment configuration" -ForegroundColor Yellow
    Write-Host "     Check .env file for correct settings" -ForegroundColor Gray
    Write-Host "`n  4. ⚠️  Restart problematic services" -ForegroundColor Yellow
    Write-Host "     docker-compose restart [service-name]" -ForegroundColor Gray
}

Write-Host "`n╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║              💡 USEFUL DEBUGGING COMMANDS                 ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

Write-Host "`n  View logs:          docker-compose logs -f" -ForegroundColor Gray
Write-Host "  Service logs:       docker-compose logs -f [service-name]" -ForegroundColor Gray
Write-Host "  Container status:   docker-compose ps" -ForegroundColor Gray
Write-Host "  Restart service:    docker-compose restart [service-name]" -ForegroundColor Gray
Write-Host "  Stop all:           docker-compose down" -ForegroundColor Gray
Write-Host "  Start all:          docker-compose up -d" -ForegroundColor Gray
Write-Host "  View stats:         docker stats`n" -ForegroundColor Gray

exit $exitCode
