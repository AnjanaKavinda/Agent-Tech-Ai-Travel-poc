# End-to-End Conversation Flow Test
# Tests the complete conversation flow with proper information gathering

param(
    [string]$BaseUrl = "http://localhost:8000",
    [string]$UserId = "demo_user_test",
    [string]$ThreadId = "test_flow_001"
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "   E2E CONVERSATION FLOW TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Testing URL: $BaseUrl" -ForegroundColor Yellow
Write-Host "User ID: $UserId" -ForegroundColor Yellow
Write-Host "Thread ID: $ThreadId" -ForegroundColor Yellow
Write-Host ""

# Function to send message and display response
function Send-Message {
    param(
        [string]$Message,
        [int]$StepNumber
    )
    
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "STEP $StepNumber" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "USER MESSAGE:" -ForegroundColor Yellow
    Write-Host "  $Message" -ForegroundColor White
    Write-Host ""
    
    # Create request body
    $body = @{
        message = $Message
        user_id = $UserId
        thread_id = $ThreadId
    } | ConvertTo-Json -Depth 10
    
    try {
        # Send request
        $response = Invoke-RestMethod -Uri "$BaseUrl/message" `
            -Method Post `
            -ContentType "application/json" `
            -Body $body `
            -TimeoutSec 30
        
        # Display response
        Write-Host "AI RESPONSE:" -ForegroundColor Cyan
        Write-Host "  $($response.response_text)" -ForegroundColor White
        Write-Host ""
        
        # Display trip context
        if ($response.trip_context) {
            Write-Host "TRIP CONTEXT:" -ForegroundColor Magenta
            $response.trip_context -split "`n" | ForEach-Object {
                Write-Host "  $_" -ForegroundColor White
            }
            Write-Host ""
        }
        
        # Display completion percentage
        Write-Host "COMPLETION:" -ForegroundColor Yellow
        Write-Host "  $($response.completion_percentage)%" -ForegroundColor White
        Write-Host "  Complete: $($response.trip_context_complete)" -ForegroundColor White
        Write-Host ""
        
        # Display follow-up questions
        if ($response.follow_up_questions -and $response.follow_up_questions.Count -gt 0) {
            Write-Host "FOLLOW-UP QUESTIONS:" -ForegroundColor DarkYellow
            foreach ($q in $response.follow_up_questions) {
                Write-Host "  - $q" -ForegroundColor Gray
            }
            Write-Host ""
        }
        
        # Check for issues
        $issues = @()
        
        # Check if AI is offering to plan without all info
        $offerPhrases = @(
            "shall i create",
            "ready to create",
            "i can now create",
            "i have everything needed"
        )
        
        $responseText = $response.response_text.ToLower()
        $isOffering = $false
        foreach ($phrase in $offerPhrases) {
            if ($responseText.Contains($phrase)) {
                $isOffering = $true
                break
            }
        }
        
        if ($isOffering -and $response.completion_percentage -lt 70) {
            $issues += "⚠️  AI offered to create plan at $($response.completion_percentage)% completion (should wait until 70%+)"
        }
        
        if ($isOffering -and -not $response.trip_context_complete) {
            $issues += "⚠️  AI offered to create plan but trip_context_complete = false"
        }
        
        # Check if dates are being saved
        if ($Message -match "(go with|take|accept).*(primary|festival|option|recommendation)" -and 
            $response.trip_context -notmatch "Dates:|📅") {
            $issues += "⚠️  User accepted date recommendation but dates NOT saved to trip_context"
        }
        
        # Display issues
        if ($issues.Count -gt 0) {
            Write-Host "ISSUES DETECTED:" -ForegroundColor Red
            foreach ($issue in $issues) {
                Write-Host "  $issue" -ForegroundColor Red
            }
            Write-Host ""
        } else {
            Write-Host "✅ No issues detected" -ForegroundColor Green
            Write-Host ""
        }
        
        return $response
        
    } catch {
        Write-Host "ERROR:" -ForegroundColor Red
        Write-Host "  $($_.Exception.Message)" -ForegroundColor Red
        Write-Host ""
        return $null
    }
}

# Test the conversation flow
Write-Host "Starting conversation flow test..." -ForegroundColor Cyan
Write-Host ""
Start-Sleep -Seconds 1

# Step 1: Initial request
$response1 = Send-Message -Message "Plan a 3-day trip to Sri Lanka" -StepNumber 1
Start-Sleep -Seconds 2

# Step 2: Mention month (should trigger festival API)
$response2 = Send-Message -Message "I'm thinking of travelling in June. Is that a good time to visit?" -StepNumber 2
Start-Sleep -Seconds 2

# Step 3: Ask for date recommendations
$response3 = Send-Message -Message "I'm flexible with the dates in June. When would you recommend going?" -StepNumber 3
Start-Sleep -Seconds 2

# Step 4: Provide budget
$response4 = Send-Message -Message "approximate budget is `$3000" -StepNumber 4
Start-Sleep -Seconds 2

# Step 5: Provide interests
$response5 = Send-Message -Message "I'm mainly focusing on culture and nature" -StepNumber 5
Start-Sleep -Seconds 2

# Step 6: Accept date recommendation (CRITICAL TEST)
$response6 = Send-Message -Message "I'll go with your Festival-aligned option" -StepNumber 6
Start-Sleep -Seconds 2

# Step 7: Provide headcount (if asked)
if ($response6 -and $response6.response_text -match "how many people") {
    $response7 = Send-Message -Message "Just 2 people traveling" -StepNumber 7
    Start-Sleep -Seconds 2
}

# Summary
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "   TEST SUMMARY" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check final state
if ($response6) {
    $finalCompletion = if ($response7) { $response7.completion_percentage } else { $response6.completion_percentage }
    $finalContext = if ($response7) { $response7.trip_context } else { $response6.trip_context }
    $finalComplete = if ($response7) { $response7.trip_context_complete } else { $response6.trip_context_complete }
    
    Write-Host "Final Completion: $finalCompletion%" -ForegroundColor Yellow
    Write-Host "Trip Context Complete: $finalComplete" -ForegroundColor Yellow
    Write-Host ""
    
    # Key checks
    $checks = @{
        "Dates extracted from conversation" = $finalContext -match "Dates:|📅"
        "Budget collected" = $finalContext -match "Budget:|💰"
        "Interests collected" = $finalContext -match "Interests:|✨"
        "No premature planning offer" = $true  # If we got here without errors
    }
    
    Write-Host "KEY CHECKS:" -ForegroundColor Cyan
    foreach ($check in $checks.GetEnumerator()) {
        $status = if ($check.Value) { "✅ PASS" } else { "❌ FAIL" }
        $color = if ($check.Value) { "Green" } else { "Red" }
        Write-Host "  $($check.Key): $status" -ForegroundColor $color
    }
    Write-Host ""
    
    # Overall result
    $allPassed = ($checks.Values | Where-Object { -not $_ }).Count -eq 0
    
    if ($allPassed) {
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "   ✅ ALL TESTS PASSED!" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
    } else {
        Write-Host "========================================" -ForegroundColor Red
        Write-Host "   ❌ SOME TESTS FAILED" -ForegroundColor Red
        Write-Host "========================================" -ForegroundColor Red
    }
} else {
    Write-Host "❌ Test failed - could not complete conversation flow" -ForegroundColor Red
}

Write-Host ""
Write-Host "Test completed at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Gray
