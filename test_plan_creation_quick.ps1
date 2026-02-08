# Quick test - Plan creation with all details provided
$THREAD_ID = "test_plan_quick_$(Get-Date -Format 'yyyyMMddHHmmss')"
$USER_ID = "test_plan_user"

Write-Host "Testing plan creation with all details provided..." -ForegroundColor Cyan

# Step 1: Initial request with ALL details
$payload1 = @{
    message = "Plan a 3-day trip to Sri Lanka for 2 travelers with $3000 budget, interested in culture and nature, dates June 27-30, 2026"
    user_id = $USER_ID
    thread_id = $THREAD_ID
} | ConvertTo-Json

Write-Host "Step 1: Sending comprehensive request..." -ForegroundColor Yellow
$response1 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload1 `
    -ErrorAction SilentlyContinue

if ($response1) {
    Write-Host "Response 1:" -ForegroundColor Green
    Write-Host $response1.response_text
    Write-Host "Completion: $($response1.completion_percentage)%" -ForegroundColor Magenta
    Write-Host "Complete: $($response1.trip_context_complete)" -ForegroundColor Magenta
}

Start-Sleep -Seconds 3

# Step 2: Request plan creation
$payload2 = @{
    message = "yes, create the plan"
    user_id = $USER_ID
    thread_id = $THREAD_ID
} | ConvertTo-Json

Write-Host "`nStep 2: Requesting plan creation..." -ForegroundColor Yellow
$response2 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload2 `
    -ErrorAction SilentlyContinue

if ($response2) {
    Write-Host "Response 2:" -ForegroundColor Green
    Write-Host $response2.response_text
    Write-Host ""
    Write-Host "Completion: $($response2.completion_percentage)%" -ForegroundColor Magenta
    Write-Host "Complete: $($response2.trip_context_complete)" -ForegroundColor Magenta
    
    if ($response2.response_text -match "plan_creation_failed|Unable to create") {
        Write-Host "`n❌ PLAN CREATION FAILED" -ForegroundColor Red
    } elseif ($response2.response_text -match "Created.*itinerary|✅") {
        Write-Host "`n✅ PLAN CREATION SUCCESSFUL" -ForegroundColor Green
    } else {
        Write-Host "`n⚠️  UNCLEAR RESPONSE" -ForegroundColor Yellow
    }
} else {
    Write-Host "❌ ERROR: No response" -ForegroundColor Red
}

Write-Host "`nCheck logs with: docker-compose logs chat-service --tail=50" -ForegroundColor Gray
