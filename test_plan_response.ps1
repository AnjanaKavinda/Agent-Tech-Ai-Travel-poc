# Test Plan Data in Response

$THREAD_ID = "plan_response_test_$(Get-Date -Format 'yyyyMMddHHmmss')"

Write-Host "Testing Plan Data in API Response..." -ForegroundColor Cyan
Write-Host "Thread ID: $THREAD_ID" -ForegroundColor Gray
Write-Host ""

# Step 1: Provide all info
Write-Host "Step 1: Providing all trip information..." -ForegroundColor Yellow
$payload1 = @{
    message = "I want to travel to Sri Lanka from June 27-30, 2026. Budget is $3000 for 2 travelers, interested in culture and nature"
    user_id = "test_user_plan"
    thread_id = $THREAD_ID
} | ConvertTo-Json

$r1 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" -Method Post -ContentType "application/json" -Body $payload1
Write-Host "  Completion: $($r1.completion_percentage)%" -ForegroundColor Magenta
Write-Host "  Complete: $($r1.trip_context_complete)" -ForegroundColor Magenta
Write-Host ""

# Step 2: Request plan
Write-Host "Step 2: Requesting plan creation..." -ForegroundColor Yellow
Start-Sleep -Seconds 2

$payload2 = @{
    message = "yes create the plan"
    user_id = "test_user_plan"
    thread_id = $THREAD_ID
} | ConvertTo-Json

$r2 = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" -Method Post -ContentType "application/json" -Body $payload2 -TimeoutSec 120
Write-Host ""
Write-Host "AI Response:" -ForegroundColor Cyan
Write-Host $r2.response_text -ForegroundColor Green
Write-Host ""

# Check plan field
Write-Host "Plan Data Check:" -ForegroundColor Cyan
Write-Host "=================" -ForegroundColor Gray

if ($r2.plan -and $r2.plan -ne $null) {
    Write-Host "✅ Plan field is NOT null" -ForegroundColor Green
    
    if ($r2.plan.itinerary) {
        Write-Host "✅ Itinerary exists: $($r2.plan.itinerary.Count) activities" -ForegroundColor Green
        Write-Host ""
        Write-Host "Sample Activities:" -ForegroundColor Yellow
        $r2.plan.itinerary | Select-Object -First 3 | ForEach-Object {
            Write-Host "  • $($_.title)" -ForegroundColor White
        }
    } else {
        Write-Host "⚠️  Itinerary field is missing or empty" -ForegroundColor Yellow
    }
    
    if ($r2.plan.accommodations) {
        Write-Host ""
        Write-Host "✅ Accommodations: $($r2.plan.accommodations.Count) options" -ForegroundColor Green
    }
    
    # Save full plan to file
    Write-Host ""
    $r2.plan | ConvertTo-Json -Depth 10 | Out-File -FilePath "plan_data.json"
    Write-Host "📄 Full plan saved to: plan_data.json" -ForegroundColor Magenta
    
} else {
    Write-Host "❌ Plan field is NULL" -ForegroundColor Red
    Write-Host "Response keys:" -ForegroundColor Yellow
    $r2.PSObject.Properties.Name | ForEach-Object {
        Write-Host "  - $_" -ForegroundColor Gray
    }
}

Write-Host ""
Write-Host "===========================================" -ForegroundColor Cyan
if ($r2.plan) {
    Write-Host "✅ SUCCESS: Plan data is included in response!" -ForegroundColor Green
} else {
    Write-Host "❌ FAILED: Plan data is still null" -ForegroundColor Red
}
Write-Host "===========================================" -ForegroundColor Cyan
