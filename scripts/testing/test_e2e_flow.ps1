# End-to-End Conversation Flow Test
# Tests the fixed conversation flow with dates, budget, interests, and headcount

Write-Host "`n╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║     END-TO-END CONVERSATION FLOW TEST                       ║" -ForegroundColor Cyan
Write-Host "║     Testing: Date extraction & Planning guardrails          ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════════════╝`n" -ForegroundColor Cyan

$baseUrl = "http://localhost:8000"
$userId = "test_user_e2e"
$threadId = "test_$(Get-Date -Format 'yyyyMMdd_HHmmss')"

function Send-Message {
    param(
        [string]$message,
        [int]$stepNumber
    )
    
    Write-Host "`n┌─────────────────────────────────────────────────────────────┐" -ForegroundColor Yellow
    Write-Host "│ STEP $stepNumber" -ForegroundColor Yellow
    Write-Host "└─────────────────────────────────────────────────────────────┘" -ForegroundColor Yellow
    Write-Host "👤 USER: " -NoNewline -ForegroundColor Green
    Write-Host $message
    
    $body = @{
        message = $message
    } | ConvertTo-Json
    
    try {
        $container = "agent-tech-ai-travel-poc-chat-service-1"
        
        # Save request to temp file
        $tempFile = "$env:TEMP\chat_request_$stepNumber.json"
        $body | Out-File -FilePath $tempFile -Encoding UTF8
        
        # Copy to container and execute curl
        docker cp $tempFile "${container}:/tmp/request.json" | Out-Null
        $curlCmd = "curl -s -X POST 'http://localhost:8000/message' -H 'Content-Type: application/json' -H 'Authorization: Bearer test_token' -d '@/tmp/request.json'"
        $response = docker exec $container sh -c $curlCmd
        
        # Clean up
        Remove-Item $tempFile -ErrorAction SilentlyContinue
        
        $result = $response | ConvertFrom-Json
        
        Write-Host "`n🤖 AI: " -NoNewline -ForegroundColor Cyan
        Write-Host $result.response_text
        
        Write-Host "`n📊 TRIP CONTEXT:" -ForegroundColor Magenta
        if ($result.trip_context) {
            Write-Host $result.trip_context
        } else {
            Write-Host "  (empty)" -ForegroundColor Gray
        }
        
        Write-Host "`n📈 Completion: " -NoNewline -ForegroundColor Blue
        Write-Host "$($result.completion_percentage)%" -ForegroundColor White
        
        if ($result.follow_up_questions -and $result.follow_up_questions.Count -gt 0) {
            Write-Host "`n❓ Follow-up Questions:" -ForegroundColor Gray
            foreach ($q in $result.follow_up_questions) {
                Write-Host "  • $q" -ForegroundColor DarkGray
            }
        }
        
        # Check for premature planning offer
        $textLower = $result.response_text.ToLower()
        if ($textLower -match "shall i create|ready to create|i can now create|i have everything needed") {
            Write-Host "`n⚠️  AI OFFERED TO CREATE PLAN!" -ForegroundColor Yellow
            
            # Check what's present
            $hasDates = $result.trip_context -match "📅|Dates:"
            $hasBudget = $result.trip_context -match "💰|Budget:"
            $hasInterests = $result.trip_context -match "✨|Interests:"
            $hasHeadcount = $result.trip_context -match "👥|Travelers:"
            
            Write-Host "   Dates: " -NoNewline
            Write-Host $(if ($hasDates) { "✅" } else { "❌ MISSING" }) -ForegroundColor $(if ($hasDates) { "Green" } else { "Red" })
            
            Write-Host "   Budget: " -NoNewline
            Write-Host $(if ($hasBudget) { "✅" } else { "❌ MISSING" }) -ForegroundColor $(if ($hasBudget) { "Green" } else { "Red" })
            
            Write-Host "   Interests: " -NoNewline
            Write-Host $(if ($hasInterests) { "✅" } else { "❌ MISSING" }) -ForegroundColor $(if ($hasInterests) { "Green" } else { "Red" })
            
            Write-Host "   Headcount: " -NoNewline
            Write-Host $(if ($hasHeadcount) { "✅" } else { "❌ MISSING" }) -ForegroundColor $(if ($hasHeadcount) { "Green" } else { "Red" })
            
            $allComplete = $hasDates -and $hasBudget -and $hasInterests -and $hasHeadcount
            if ($allComplete) {
                Write-Host "`n   ✅ OK: All info present, planning offer is valid" -ForegroundColor Green
            } else {
                Write-Host "`n   ❌ ERROR: Missing info, should NOT offer planning!" -ForegroundColor Red
            }
        }
        
        return $result
        
    } catch {
        Write-Host "`n❌ ERROR: $_" -ForegroundColor Red
        return $null
    }
}

# ============================================================================
# TEST SCENARIO
# ============================================================================

Write-Host "Test: Progressive information collection" -ForegroundColor White
Write-Host "Expected: AI should NOT offer planning until ALL 5 essentials collected`n" -ForegroundColor White

$r1 = Send-Message "Plan a 3-day trip to Sri Lanka" 1
Start-Sleep -Seconds 3

$r2 = Send-Message "I'm thinking of travelling in June. Is that a good time to visit?" 2
Start-Sleep -Seconds 3

$r3 = Send-Message "I'm flexible with the dates in June. When would you recommend going?" 3
Start-Sleep -Seconds 3

$r4 = Send-Message "approximate budget is `$3000" 4
Start-Sleep -Seconds 3

$r5 = Send-Message "I'm mainly focusing on culture and nature" 5
Start-Sleep -Seconds 3

# Check if AI provided date recommendations
if ($r3 -and $r3.response_text -match "June|festival") {
    $r6 = Send-Message "I'll go with your Festival-aligned option" 6
    Start-Sleep -Seconds 2
}

# ============================================================================
# SUMMARY
# ============================================================================

Write-Host "`n`n╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                    TEST SUMMARY                              ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════════════╝`n" -ForegroundColor Cyan

Write-Host "✅ Test completed - Review output above for any errors" -ForegroundColor Green
Write-Host ""
