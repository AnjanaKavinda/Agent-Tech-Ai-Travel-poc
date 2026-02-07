# Quick Test Script for Travel Agent AI
Write-Host "`n" -NoNewline
Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "   TRAVEL AGENT AI - QUICK TEST SCRIPT         " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan
Write-Host ""

$baseUrl = "http://localhost:8080"

# Test 1: Health Checks
Write-Host "1. Testing Health Endpoints...`n" -ForegroundColor Yellow

$services = @(
    @{name="Chat"; path="chat/health"},
    @{name="Transport"; path="transport/health"},
    @{name="Sightseeing"; path="sightseeing/health"},
    @{name="Dining"; path="dining/health"}
)

foreach($svc in $services) {
    try {
        $response = Invoke-RestMethod -Uri "$baseUrl/$($svc.path)" -Method GET -TimeoutSec 5
        Write-Host "  [OK] $($svc.name) Service: $($response.status)" -ForegroundColor Green
    }
    catch {
        Write-Host "  [FAIL] $($svc.name) Service: Error" -ForegroundColor Red
    }
}

# Test 2: Start New Conversation
Write-Host "`n2. Testing New Conversation...`n" -ForegroundColor Yellow

$userId = "test-user-$(Get-Date -Format 'yyyyMMddHHmmss')"
$threadId = "test-thread-$(Get-Date -Format 'yyyyMMddHHmmss')"

$body = @{
    user_id = $userId
    thread_id = $threadId
    message = "I want to plan a trip to Sri Lanka"
} | ConvertTo-Json

try {
    $result = Invoke-RestMethod -Uri "$baseUrl/chat/chat" -Method POST -Body $body -ContentType "application/json" -TimeoutSec 30
    
    Write-Host "  [OK] Conversation Started" -ForegroundColor Green
    Write-Host "  Agent Response: $($result.response.Substring(0, [Math]::Min(100, $result.response.Length)))..." -ForegroundColor Cyan
    
    if($result.suggested_prompts) {
        Write-Host "`n  Suggested Prompts:" -ForegroundColor Cyan
        $result.suggested_prompts | ForEach-Object { Write-Host "     - $_" }
    }
}
catch {
    Write-Host "  [FAIL] Error: $($_.Exception.Message)" -ForegroundColor Red
}

# Test 3: Provide Trip Details
Write-Host "`n3. Testing Trip Details Extraction...`n" -ForegroundColor Yellow

$body2 = @{
    user_id = $userId
    thread_id = $threadId
    message = "I want to go for 7 days in April 2026. Interested in wildlife and nature. Budget is around 2000 dollars"
} | ConvertTo-Json

try {
    $result2 = Invoke-RestMethod -Uri "$baseUrl/chat/chat" -Method POST -Body $body2 -ContentType "application/json" -TimeoutSec 30
    
    Write-Host "  [OK] Trip Details Processed" -ForegroundColor Green
    Write-Host "  Agent Response: $($result2.response.Substring(0, [Math]::Min(100, $result2.response.Length)))..." -ForegroundColor Cyan
    
    if($result2.trip_context) {
        Write-Host "`n  Trip Context Extracted:" -ForegroundColor Cyan
        Write-Host "     - Destination: $($result2.trip_context.destination)"
        Write-Host "     - Duration: $($result2.trip_context.duration_days) days"
        if($result2.trip_context.start_date) {
            Write-Host "     - Dates: $($result2.trip_context.start_date) to $($result2.trip_context.end_date)"
        }
        if($result2.trip_context.budget) {
            Write-Host "     - Budget: $($result2.trip_context.budget.currency) $($result2.trip_context.budget.total)"
        }
        if($result2.trip_context.interests) {
            Write-Host "     - Interests: $($result2.trip_context.interests -join ', ')"
        }
    }
}
catch {
    Write-Host "  [FAIL] Error: $($_.Exception.Message)" -ForegroundColor Red
}

# Summary
Write-Host "`n" -NoNewline
Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "   TESTING COMPLETE                             " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Full Test Guide: docs\testing\FULL_SYSTEM_TEST_GUIDE.md" -ForegroundColor Yellow
Write-Host "API Gateway: http://localhost:8080" -ForegroundColor Yellow
Write-Host "View Logs: docker-compose logs -f" -ForegroundColor Yellow
Write-Host ""
