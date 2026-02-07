# Test Conversation Flow
# Tests the complete conversation flow to verify date extraction and memory fixes

$baseUrl = "http://localhost:8080/chat/message"
$userId = "test_user_" + (Get-Date -Format "yyyyMMdd_HHmmss")
$threadId = "test_thread_" + (Get-Random -Maximum 9999)

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Testing Conversation Flow" -ForegroundColor Cyan
Write-Host "User ID: $userId" -ForegroundColor Yellow
Write-Host "Thread ID: $threadId" -ForegroundColor Yellow
Write-Host "========================================`n" -ForegroundColor Cyan

# Request 1: Plan a 3-day trip to Sri Lanka
Write-Host "`n--- REQUEST 1 ---" -ForegroundColor Green
Write-Host "Message: 'Plan a 3-day trip to Sri Lanka'" -ForegroundColor White

$body1 = @{
    message = "Plan a 3-day trip to Sri Lanka"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response1 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body1 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response1.response_text -ForegroundColor White
    Write-Host "`nTrip Context:" -ForegroundColor Cyan
    Write-Host $response1.trip_context -ForegroundColor White
    Write-Host "`nCompletion: $($response1.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 1: $_" -ForegroundColor Red
    exit
}

Start-Sleep -Seconds 2

# Request 2: I'm thinking of travelling in May
Write-Host "`n`n--- REQUEST 2 ---" -ForegroundColor Green
Write-Host "Message: 'I'm thinking of travelling in May. Is that a good time to visit?'" -ForegroundColor White
Write-Host "Expected: Should NOT extract 2026-05-01 (no specific day mentioned)" -ForegroundColor Magenta

$body2 = @{
    message = "I'm thinking of travelling in May. Is that a good time to visit?"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response2 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body2 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response2.response_text -ForegroundColor White
    Write-Host "`nTrip Context:" -ForegroundColor Cyan
    Write-Host $response2.trip_context -ForegroundColor White
    
    # Check if date was incorrectly extracted
    if ($response2.trip_context -match "2026-05-01") {
        Write-Host "`n❌ FAIL: Extracted 2026-05-01 when it shouldn't have!" -ForegroundColor Red
    } else {
        Write-Host "`n✅ PASS: Did not extract specific date from month-only mention" -ForegroundColor Green
    }
    
    Write-Host "`nCompletion: $($response2.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 2: $_" -ForegroundColor Red
    exit
}

Start-Sleep -Seconds 2

# Request 3: Ask about festivals
Write-Host "`n`n--- REQUEST 3 ---" -ForegroundColor Green
Write-Host "Message: 'Are there any festivals or public holidays in Sri Lanka in May?'" -ForegroundColor White

$body3 = @{
    message = "Are there any festivals or public holidays in Sri Lanka in May that I should be aware of?"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response3 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body3 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response3.response_text -ForegroundColor White
    Write-Host "`nCompletion: $($response3.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 3: $_" -ForegroundColor Red
    exit
}

Start-Sleep -Seconds 2

# Request 4: Flexible with dates
Write-Host "`n`n--- REQUEST 4 ---" -ForegroundColor Green
Write-Host "Message: 'I'm flexible with the dates in May. When would you recommend going?'" -ForegroundColor White
Write-Host "Expected: AI should recommend specific dates (e.g., May 12-15, 2026)" -ForegroundColor Magenta

$body4 = @{
    message = "I'm flexible with the dates in May. When would you recommend going?"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response4 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body4 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response4.response_text -ForegroundColor White
    
    # Extract the recommended dates from the response
    if ($response4.response_text -match "May (\d{1,2})-(\d{1,2}), 2026") {
        $recommendedDates = $matches[0]
        Write-Host "`n✅ AI recommended: $recommendedDates" -ForegroundColor Green
        Write-Host "Storing for next test..." -ForegroundColor Yellow
    } else {
        Write-Host "`n⚠️  Could not find specific date recommendation in response" -ForegroundColor Yellow
        $recommendedDates = "dates from message 4"
    }
    
    Write-Host "`nCompletion: $($response4.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 4: $_" -ForegroundColor Red
    exit
}

Start-Sleep -Seconds 2

# Request 5: Provide budget
Write-Host "`n`n--- REQUEST 5 ---" -ForegroundColor Green
Write-Host "Message: 'approximate budget is `$3000'" -ForegroundColor White

$body5 = @{
    message = "approximate budget is `$3000"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response5 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body5 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response5.response_text -ForegroundColor White
    Write-Host "`nTrip Context:" -ForegroundColor Cyan
    Write-Host $response5.trip_context -ForegroundColor White
    Write-Host "`nCompletion: $($response5.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 5: $_" -ForegroundColor Red
    exit
}

Start-Sleep -Seconds 2

# Request 6: Accept primary recommendation
Write-Host "`n`n--- REQUEST 6 (CRITICAL TEST) ---" -ForegroundColor Green
Write-Host "Message: 'I'll go with your Primary recommendation'" -ForegroundColor White
Write-Host "Expected: AI should repeat the EXACT dates it recommended in message 4" -ForegroundColor Magenta
Write-Host "Expected: Should say '$recommendedDates'" -ForegroundColor Magenta
Write-Host "Expected: Should NOT hallucinate different dates (e.g., April 15-18)" -ForegroundColor Magenta

$body6 = @{
    message = "I'll go with your Primary recommendation"
    user_id = $userId
    thread_id = $threadId
} | ConvertTo-Json

try {
    $response6 = Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body6 -ContentType "application/json"
    Write-Host "`nResponse:" -ForegroundColor Cyan
    Write-Host $response6.response_text -ForegroundColor White
    
    # Check if the AI remembered its own recommendation
    if ($response6.response_text -match "May \d{1,2}-\d{1,2}, 2026") {
        $confirmedDates = $matches[0]
        Write-Host "`n✅ AI confirmed: $confirmedDates" -ForegroundColor Green
        
        if ($recommendedDates -and $response6.response_text -match [regex]::Escape($recommendedDates)) {
            Write-Host "✅ PASS: AI correctly remembered its own recommendation!" -ForegroundColor Green
        } else {
            Write-Host "❌ FAIL: AI changed the dates from its previous recommendation!" -ForegroundColor Red
            Write-Host "   Previous: $recommendedDates" -ForegroundColor Yellow
            Write-Host "   Current:  $confirmedDates" -ForegroundColor Yellow
        }
    } elseif ($response6.response_text -match "April \d{1,2}-\d{1,2}, 2026") {
        Write-Host "`n❌ FAIL: AI hallucinated April dates instead of May!" -ForegroundColor Red
    } else {
        Write-Host "`n⚠️  Could not find specific date confirmation in response" -ForegroundColor Yellow
    }
    
    Write-Host "`nTrip Context:" -ForegroundColor Cyan
    Write-Host $response6.trip_context -ForegroundColor White
    Write-Host "`nCompletion: $($response6.completion_percentage)%" -ForegroundColor Yellow
} catch {
    Write-Host "Error in Request 6: $_" -ForegroundColor Red
    exit
}

Write-Host "`n`n========================================" -ForegroundColor Cyan
Write-Host "Test Complete!" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan
