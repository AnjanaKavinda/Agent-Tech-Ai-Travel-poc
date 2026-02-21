# Test Headcount Validation Fix
# Tests that AI asks for num_travelers before offering to create plan

$THREAD_ID = "test_headcount_$(Get-Date -Format 'yyyyMMddHHmmss')"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "HEADCOUNT VALIDATION FIX TEST" -ForegroundColor Cyan
Write-Host "Thread ID: $THREAD_ID" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# Step 1: Provide destination, duration, dates, budget, interests (missing headcount)
Write-Host ""
Write-Host "STEP 1: Provide ALL info EXCEPT headcount" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload1 = @"
{\"message\": \"Plan a 3-day trip to Sri Lanka from June 27-30 with USD 3000 budget. I'm interested in culture and nature.\", \"thread_id\": \"$THREAD_ID\"}
"@

$response1 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload1

$json1 = $response1 | ConvertFrom-Json

Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json1.response_text -ForegroundColor Green
Write-Host ""
Write-Host "Completion: $($json1.completion_percentage)%" -ForegroundColor Cyan
Write-Host "Complete: $($json1.trip_context_complete)" -ForegroundColor Cyan

# Validate: AI should NOT offer planning, should ask for headcount
if ($json1.response_text -match "shall i create|ready to create|can i create|let me create|i have everything") {
    Write-Host "❌ FAIL: AI offered planning without headcount!" -ForegroundColor Red
} elseif ($json1.response_text -match "how many|number of|travelers|people") {
    Write-Host "✅ PASS: AI correctly asks for headcount!" -ForegroundColor Green
} else {
    Write-Host "⚠️  UNCLEAR: Response doesn't offer planning or ask for headcount" -ForegroundColor Yellow
}

Start-Sleep -Seconds 2

# Step 2: Provide headcount
Write-Host ""
Write-Host "STEP 2: Provide headcount (NOW should offer planning)" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload2 = @"
{\"message\": \"Just 2 of us traveling\", \"thread_id\": \"$THREAD_ID\"}
"@

$response2 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload2

$json2 = $response2 | ConvertFrom-Json

Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json2.response_text -ForegroundColor Green
Write-Host ""
Write-Host "Completion: $($json2.completion_percentage)%" -ForegroundColor Cyan
Write-Host "Complete: $($json2.trip_context_complete)" -ForegroundColor Cyan

# Validate: AI SHOULD now offer planning
if ($json2.response_text -match "shall i create|ready to create|can i create|let me create|i have everything|proceed with|start planning") {
    Write-Host "✅ PASS: AI correctly offers planning after headcount provided!" -ForegroundColor Green
} else {
    Write-Host "❌ FAIL: AI should offer planning now!" -ForegroundColor Red
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "TEST COMPLETED" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
