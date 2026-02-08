# End-to-End Test Script - Testing via Docker
# Simulates Swagger-like testing with curl inside container

$THREAD_ID = "test_thread_$(Get-Date -Format 'yyyyMMddHHmmss')"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "E2E CONVERSATION FLOW TEST" -ForegroundColor Cyan
Write-Host "Thread ID: $THREAD_ID" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# Step 1: Initial request
Write-Host ""
Write-Host "STEP 1: Plan a 3-day trip to Sri Lanka" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload1 = @"
{\"message\": \"Plan a 3-day trip to Sri Lanka\", \"thread_id\": \"$THREAD_ID\"}
"@

$response1 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload1

$json1 = $response1 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json1.response_text.Substring(0, [Math]::Min(200, $json1.response_text.Length)) -ForegroundColor Green
Write-Host "Completion: $($json1.completion_percentage)%" -ForegroundColor Cyan
Start-Sleep -Seconds 2

# Step 2: Ask about June
Write-Host ""
Write-Host "STEP 2: Ask about June timing" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload2 = @"
{\"message\": \"I'm thinking of travelling in June. Is that a good time to visit?\", \"thread_id\": \"$THREAD_ID\"}
"@

$response2 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload2

$json2 = $response2 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json2.response_text.Substring(0, [Math]::Min(200, $json2.response_text.Length)) -ForegroundColor Green
Write-Host "Completion: $($json2.completion_percentage)%" -ForegroundColor Cyan
Start-Sleep -Seconds 2

# Step 3: Ask for date recommendations
Write-Host ""
Write-Host "STEP 3: Ask for flexible date recommendations" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload3 = @"
{\"message\": \"I'm flexible with the dates in June. When would you recommend going?\", \"thread_id\": \"$THREAD_ID\"}
"@

$response3 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload3

$json3 = $response3 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json3.response_text.Substring(0, [Math]::Min(300, $json3.response_text.Length)) -ForegroundColor Green
Write-Host "Completion: $($json3.completion_percentage)%" -ForegroundColor Cyan
Start-Sleep -Seconds 2

# Step 4: CRITICAL TEST - Accept festival-aligned option
Write-Host ""
Write-Host "STEP 4: CRITICAL - Accept Festival-aligned option" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload4 = @"
{\"message\": \"I'll go with your Festival-aligned option\", \"thread_id\": \"$THREAD_ID\"}
"@

$response4 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload4

$json4 = $response4 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json4.response_text -ForegroundColor Green
Write-Host ""
Write-Host "Completion: $($json4.completion_percentage)%" -ForegroundColor Cyan

# Check if dates were extracted
if ($json4.trip_context -match "Jun" -or $json4.trip_context -match "2026-06") {
    Write-Host "✅ SUCCESS: Dates extracted from conversation history!" -ForegroundColor Green
} else {
    Write-Host "❌ FAIL: Dates NOT extracted!" -ForegroundColor Red
}
Start-Sleep -Seconds 2

# Step 5: Provide budget
Write-Host ""
Write-Host "STEP 5: Provide budget" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload5 = @"
{\"message\": \"approximate budget is \$3000\", \"thread_id\": \"$THREAD_ID\"}
"@

$response5 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload5

$json5 = $response5 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json5.response_text.Substring(0, [Math]::Min(200, $json5.response_text.Length)) -ForegroundColor Green
Write-Host "Completion: $($json5.completion_percentage)%" -ForegroundColor Cyan
Start-Sleep -Seconds 2

# Step 6: CRITICAL TEST - Provide interests (should NOT offer planning yet)
Write-Host ""
Write-Host "STEP 6: CRITICAL - Provide interests (should ask for headcount, NOT offer planning)" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload6 = @"
{\"message\": \"I'm mainly focusing on culture and nature\", \"thread_id\": \"$THREAD_ID\"}
"@

$response6 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload6

$json6 = $response6 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json6.response_text -ForegroundColor Green
Write-Host ""
Write-Host "Completion: $($json6.completion_percentage)%" -ForegroundColor Cyan

# Check if AI is offering planning prematurely
if ($json6.response_text -match "shall i create|ready to create|can i create|let me create") {
    Write-Host "❌ FAIL: AI offered planning without headcount!" -ForegroundColor Red
} else {
    Write-Host "✅ SUCCESS: AI correctly asks for missing info!" -ForegroundColor Green
}
Start-Sleep -Seconds 2

# Step 7: Provide headcount (NOW should offer planning)
Write-Host ""
Write-Host "STEP 7: Provide headcount (NOW should offer planning)" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Gray

$payload7 = @"
{\"message\": \"Just 2 of us traveling\", \"thread_id\": \"$THREAD_ID\"}
"@

$response7 = docker exec agent-tech-ai-travel-poc-chat-service-1 curl -s -X POST "http://localhost:8000/message" -H "Content-Type: application/json" -H "Authorization: Bearer test_user" -d $payload7

$json7 = $response7 | ConvertFrom-Json
Write-Host "Response: " -NoNewline -ForegroundColor White
Write-Host $json7.response_text -ForegroundColor Green
Write-Host ""
Write-Host "Completion: $($json7.completion_percentage)%" -ForegroundColor Cyan
Write-Host "Complete: $($json7.trip_context_complete)" -ForegroundColor Cyan

# Check if AI NOW offers planning
if ($json7.response_text -match "shall i create|ready to create|can i create|let me create") {
    Write-Host "✅ SUCCESS: AI correctly offers planning when all info collected!" -ForegroundColor Green
} else {
    Write-Host "⚠️  UNEXPECTED: AI should offer planning now" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "TEST COMPLETED" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
