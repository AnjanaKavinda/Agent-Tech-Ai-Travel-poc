# Complete End-to-End Test - From Initial Query to Plan Creation
# Tests the full conversation flow with headcount validation

$THREAD_ID = "test_full_flow_$(Get-Date -Format 'yyyyMMddHHmmss')"
$USER_ID = "demo_user_full_test"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "COMPLETE E2E TEST: INITIAL QUERY ? PLAN CREATION" -ForegroundColor Cyan
Write-Host "Thread ID: $THREAD_ID" -ForegroundColor Cyan
Write-Host "User ID: $USER_ID" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# Helper function to send message
function Send-Message {
    param(
        [string]$Message,
        [string]$StepName,
        [int]$StepNumber
    )
    
    Write-Host ""
    Write-Host "STEP $StepNumber : $StepName" -ForegroundColor Yellow
    Write-Host "==========================================" -ForegroundColor Gray
    Write-Host "User: $Message" -ForegroundColor White
    
    $payload = @{
        message = $Message
        user_id = $USER_ID
        thread_id = $THREAD_ID
    } | ConvertTo-Json
    
    $response = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
        -Method Post `
        -ContentType "application/json" `
        -Body $payload `
        -ErrorAction SilentlyContinue
    
    if ($response) {
        Write-Host "AI: " -NoNewline -ForegroundColor Cyan
        Write-Host $response.response_text -ForegroundColor Green
        Write-Host ""
        Write-Host "?? Completion: $($response.completion_percentage)%" -ForegroundColor Magenta
        Write-Host "? Complete: $($response.trip_context_complete)" -ForegroundColor Magenta
        
        if ($response.follow_up_questions -and $response.follow_up_questions.Count -gt 0) {
            Write-Host "? Follow-up questions:" -ForegroundColor Yellow
            foreach ($q in $response.follow_up_questions) {
                Write-Host "   ? $q" -ForegroundColor Gray
            }
        }
        
        return $response
    } else {
        Write-Host "? ERROR: Failed to get response" -ForegroundColor Red
        return $null
    }
}

# STEP 1: Initial trip planning request
$response1 = Send-Message -Message "Plan a 3-day trip to Sri Lanka" -StepName "Initial Request" -StepNumber 1
Start-Sleep -Seconds 2

# STEP 2: Ask about June timing
$response2 = Send-Message -Message "I'm thinking of travelling in June. Is that a good time to visit?" -StepName "Ask about June" -StepNumber 2
Start-Sleep -Seconds 2

# STEP 3: Ask for date recommendations with festivals
$response3 = Send-Message -Message "Are there any festivals or public holidays in Sri Lanka in June that I should be aware of?" -StepName "Ask about Festivals" -StepNumber 3
Start-Sleep -Seconds 2

# STEP 4: Ask for flexible date recommendations
$response4 = Send-Message -Message "I'm flexible with the dates in June. When would you recommend going?" -StepName "Request Date Recommendations" -StepNumber 4
Start-Sleep -Seconds 2

# STEP 5: Accept festival-aligned option (CRITICAL - Tests date extraction from conversation history)
$response5 = Send-Message -Message "I'll go with your Festival-aligned option" -StepName "Accept Festival Dates (CRITICAL)" -StepNumber 5
Start-Sleep -Seconds 2

# Check if dates were extracted
if ($response5 -and $response5.trip_context -match "Jun") {
    Write-Host "? VALIDATION PASS: Dates extracted from conversation history!" -ForegroundColor Green
} else {
    Write-Host "? VALIDATION FAIL: Dates NOT extracted!" -ForegroundColor Red
}
Start-Sleep -Seconds 2

# STEP 6: Provide budget
$response6 = Send-Message -Message "approximate budget is dollar 3000" -StepName "Provide Budget" -StepNumber 6
Start-Sleep -Seconds 2

# Check if budget was extracted
if ($response6 -and $response6.trip_context -match "3000|3,000") {
    Write-Host "? VALIDATION PASS: Budget extracted!" -ForegroundColor Green
} else {
    Write-Host "??  VALIDATION WARNING: Budget may not be extracted properly" -ForegroundColor Yellow
}
Start-Sleep -Seconds 2

# STEP 7: Provide interests (CRITICAL - Should NOT offer planning without headcount)
$response7 = Send-Message -Message "I'm mainly focusing on culture and nature" -StepName "Provide Interests (CRITICAL)" -StepNumber 7

# Validate: AI should NOT offer to create plan yet
if ($response7) {
    if ($response7.response_text -match "shall i create|ready to create|can i create|let me create|i have everything|proceed with") {
        Write-Host "? VALIDATION FAIL: AI offered planning WITHOUT headcount!" -ForegroundColor Red
        Write-Host "   Missing: Number of travelers" -ForegroundColor Red
    } elseif ($response7.response_text -match "how many|number of|travelers|people") {
        Write-Host "? VALIDATION PASS: AI correctly asks for headcount!" -ForegroundColor Green
    } else {
        Write-Host "??  VALIDATION UNCLEAR: Response doesn't clearly ask for headcount or offer planning" -ForegroundColor Yellow
    }
}
Start-Sleep -Seconds 2

# STEP 8: Provide headcount (NOW AI should be ready for planning)
$response8 = Send-Message -Message "Just 2 of us traveling" -StepName "Provide Headcount (FINAL INFO)" -StepNumber 8

# Validate: AI SHOULD now offer to create plan
if ($response8) {
    if ($response8.response_text -match "shall i create|ready to create|can i create|let me create|i have everything|proceed with|start planning") {
        Write-Host "? VALIDATION PASS: AI correctly offers planning with all info!" -ForegroundColor Green
    } else {
        Write-Host "??  VALIDATION WARNING: AI should offer planning now" -ForegroundColor Yellow
    }
    
    if ($response8.trip_context_complete -eq $true) {
        Write-Host "? VALIDATION PASS: trip_context_complete = true" -ForegroundColor Green
    } else {
        Write-Host "? VALIDATION FAIL: trip_context_complete should be true" -ForegroundColor Red
    }
}
Start-Sleep -Seconds 2

# STEP 9: Request plan creation
$response9 = Send-Message -Message "yes, create the plan" -StepName "Request Plan Creation" -StepNumber 9

# Check if plan was created successfully
if ($response9) {
    if ($response9.plan) {
        Write-Host "? SUCCESS: Plan created!" -ForegroundColor Green
        Write-Host ""
        Write-Host "?? PLAN SUMMARY:" -ForegroundColor Cyan
        Write-Host "================================" -ForegroundColor Gray
        
        if ($response9.plan.itinerary) {
            Write-Host "Days in itinerary: $($response9.plan.itinerary.Count)" -ForegroundColor White
            foreach ($day in $response9.plan.itinerary) {
                Write-Host "  ? Day $($day.day_number): $($day.activities.Count) activities" -ForegroundColor Gray
            }
        }
        
        if ($response9.plan.total_cost) {
            Write-Host "Total Cost: Dollar $($response9.plan.total_cost)" -ForegroundColor White
        }
    } elseif ($response9.error) {
        Write-Host "? PLAN CREATION ERROR: $($response9.error)" -ForegroundColor Red
    } else {
        Write-Host "??  Plan creation in progress or response unclear" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "TEST SUMMARY" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

$allPassed = $true

# Summary of validations
Write-Host ""
Write-Host "Critical Validation Results:" -ForegroundColor Yellow
Write-Host "----------------------------" -ForegroundColor Gray

# Check 1: Date extraction from conversation
if ($response5 -and $response5.trip_context -match "Jun") {
    Write-Host "? Date Extraction: PASS" -ForegroundColor Green
} else {
    Write-Host "? Date Extraction: FAIL" -ForegroundColor Red
    $allPassed = $false
}

# Check 2: No premature planning offer
if ($response7 -and -not ($response7.response_text -match "shall i create|ready to create|can i create|let me create")) {
    Write-Host "? Headcount Enforcement: PASS" -ForegroundColor Green
} else {
    Write-Host "? Headcount Enforcement: FAIL" -ForegroundColor Red
    $allPassed = $false
}

# Check 3: Planning offer after complete info
if ($response8 -and ($response8.response_text -match "shall i create|ready to create|can i create|let me create|proceed with")) {
    Write-Host "? Planning Trigger: PASS" -ForegroundColor Green
} else {
    Write-Host "? Planning Trigger: FAIL" -ForegroundColor Red
    $allPassed = $false
}

# Check 4: Plan creation
if ($response9 -and $response9.plan) {
    Write-Host "? Plan Creation: PASS" -ForegroundColor Green
} elseif ($response9 -and $response9.error) {
    Write-Host "? Plan Creation: FAIL (Error: $($response9.error))" -ForegroundColor Red
    $allPassed = $false
} else {
    Write-Host "??  Plan Creation: INCOMPLETE" -ForegroundColor Yellow
    $allPassed = $false
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
if ($allPassed) {
    Write-Host "?? ALL TESTS PASSED!" -ForegroundColor Green
} else {
    Write-Host "??  SOME TESTS FAILED - Review above" -ForegroundColor Yellow
}
Write-Host "==========================================" -ForegroundColor Cyan
