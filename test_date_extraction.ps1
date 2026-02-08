# Test Date Extraction from Conversation History
$THREAD_ID = "test_date_extract_$(Get-Date -Format 'yyyyMMddHHmmss')"
$USER_ID = "test_date_user"

Write-Host "Testing date extraction when user accepts recommendation..." -ForegroundColor Cyan
Write-Host ""

# Step 1: Ask for recommendations
$payload1 = @{
    message = "I want to visit Sri Lanka in June for 3 days. When would you recommend?"
    user_id = $USER_ID
    thread_id = $THREAD_ID
} | ConvertTo-Json

Write-Host "Step 1: Asking for date recommendations..." -ForegroundColor Yellow
$response1 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload1

Write-Host "AI Response:" -ForegroundColor Green
Write-Host $response1.response_text
Write-Host ""

Start-Sleep -Seconds 3

# Step 2: Accept festival-aligned option
$payload2 = @{
    message = "I'll go with your Festival-aligned option"
    user_id = $USER_ID
    thread_id = $THREAD_ID
} | ConvertTo-Json

Write-Host "Step 2: Accepting festival-aligned option..." -ForegroundColor Yellow
$response2 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload2

Write-Host "AI Response:" -ForegroundColor Green
Write-Host $response2.response_text
Write-Host ""

if ($response2.trip_context -match "Jun|06-") {
    Write-Host "✅ DATES EXTRACTED!" -ForegroundColor Green
    Write-Host "Trip Context: $($response2.trip_context)" -ForegroundColor Cyan
} else {
    Write-Host "❌ DATES NOT EXTRACTED" -ForegroundColor Red
    Write-Host "Trip Context: $($response2.trip_context)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Check detailed logs with:" -ForegroundColor Gray
Write-Host "docker-compose logs chat-service --tail=100 | Select-String -Pattern 'RAW EXTRACTED|Processing.*date|DETECTED.*accepting|Conversation history' -Context 1" -ForegroundColor Gray
