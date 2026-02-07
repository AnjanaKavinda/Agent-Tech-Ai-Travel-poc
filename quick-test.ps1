# Quick Test Script for Travel Agent AI
# Run this in PowerShell to test all services

Write-Output "`n╔═══════════════════════════════════════════════════════════╗"
Write-Output "║   🧪 TRAVEL AGENT AI - QUICK TEST SCRIPT                 ║"
Write-Output "╚═══════════════════════════════════════════════════════════╝`n"

$baseUrl = "http://localhost:8080"

# Test 1: Health Checks
Write-Output "1️⃣ Testing Health Endpoints...`n"

$services = @(
    @{name="Chat"; path="chat/health"},
    @{name="Transport"; path="transport/health"},
    @{name="Sightseeing"; path="sightseeing/health"},
    @{name="Dining"; path="dining/health"}
)

foreach($svc in $services) {
    try {
        $response = Invoke-WebRequest -Uri "$baseUrl/$($svc.path)" -Method GET -TimeoutSec 5 -ErrorAction Stop
        $status = ($response.Content | ConvertFrom-Json).status
        Write-Output "  ✅ $($svc.name) Service: $status"
    } catch {
        Write-Output "  ❌ $($svc.name) Service: Error"
    }
}

# Test 2: Start New Conversation
Write-Output "`n2️⃣ Testing New Conversation...`n"

$userId = "test-user-$(Get-Date -Format 'yyyyMMddHHmmss')"
$threadId = "test-thread-$(Get-Date -Format 'yyyyMMddHHmmss')"

$body = @{
    user_id = $userId
    thread_id = $threadId
    message = "I want to plan a trip to Sri Lanka"
} | ConvertTo-Json

try {
    $response = Invoke-WebRequest -Uri "$baseUrl/chat/chat" -Method POST -Body $body -ContentType "application/json" -TimeoutSec 30 -ErrorAction Stop
    $result = $response.Content | ConvertFrom-Json
    
    Write-Output "  ✅ Conversation Started"
    Write-Output "  📝 Agent Response: $($result.response.Substring(0, [Math]::Min(100, $result.response.Length)))..."
    
    if($result.suggested_prompts) {
        Write-Output "`n  💡 Suggested Prompts:"
        $result.suggested_prompts | ForEach-Object { Write-Output "     - $_" }
    }
} catch {
    Write-Output "  ❌ Error: $($_.Exception.Message)"
}

# Test 3: Provide Trip Details
Write-Output "`n3️⃣ Testing Trip Details Extraction...`n"

$body2 = @{
    user_id = $userId
    thread_id = $threadId
    message = "I want to go for 7 days in April 2026. Interested in wildlife and nature. Budget is around $2000"
} | ConvertTo-Json

try {
    $response2 = Invoke-WebRequest -Uri "$baseUrl/chat/chat" -Method POST -Body $body2 -ContentType "application/json" -TimeoutSec 30 -ErrorAction Stop
    $result2 = $response2.Content | ConvertFrom-Json
    
    Write-Output "  ✅ Trip Details Processed"
    Write-Output "  📝 Agent Response: $($result2.response.Substring(0, [Math]::Min(100, $result2.response.Length)))..."
    
    if($result2.trip_context) {
        Write-Output "`n  📊 Trip Context Extracted:"
        Write-Output "     - Destination: $($result2.trip_context.destination)"
        Write-Output "     - Duration: $($result2.trip_context.duration_days) days"
        Write-Output "     - Dates: $($result2.trip_context.start_date) to $($result2.trip_context.end_date)"
        Write-Output "     - Budget: $($result2.trip_context.budget.currency) $($result2.trip_context.budget.total)"
        Write-Output "     - Interests: $($result2.trip_context.interests -join ', ')"
    }
} catch {
    Write-Output "  ❌ Error: $($_.Exception.Message)"
}

# Test 4: Context-Aware Suggestions
Write-Output "`n4️⃣ Testing Context-Aware Suggestions... ⭐ NEW`n"

$userId2 = "test-user-context-$(Get-Date -Format 'yyyyMMddHHmmss')"
$threadId2 = "test-thread-context-$(Get-Date -Format 'yyyyMMddHHmmss')"

$body3 = @{
    user_id = $userId2
    thread_id = $threadId2
    message = "I want to visit Sri Lanka. I'm flexible with dates in April and my budget is $300"
} | ConvertTo-Json

try {
    $response3 = Invoke-WebRequest -Uri "$baseUrl/chat/chat" -Method POST -Body $body3 -ContentType "application/json" -TimeoutSec 30 -ErrorAction Stop
    $result3 = $response3.Content | ConvertFrom-Json
    
    Write-Output "  ✅ Context Provided (April, $300 budget)"
    
    if($result3.suggested_prompts) {
        Write-Output "`n  💡 Suggested Prompts (should NOT ask about dates or budget):"
        $result3.suggested_prompts | ForEach-Object { 
            $prompt = $_
            $redundant = $false
            if($prompt -match "when|november|month|time to visit") { $redundant = $true; Write-Output "     ❌ $_  (REDUNDANT - already provided April!)" }
            elseif($prompt -match "budget|how much|cost") { $redundant = $true; Write-Output "     ❌ $_  (REDUNDANT - already provided $300!)" }
            else { Write-Output "     ✅ $_" }
        }
    }
} catch {
    Write-Output "  ❌ Error: $($_.Exception.Message)"
}

# Summary
Write-Output "`n╔═══════════════════════════════════════════════════════════╗"
Write-Output "║   ✅ TESTING COMPLETE                                     ║"
Write-Output "╚═══════════════════════════════════════════════════════════╝`n"

Write-Output "📖 Full Test Guide: docs/testing/FULL_SYSTEM_TEST_GUIDE.md"
Write-Output "🌐 API Gateway: http://localhost:8080"
Write-Output "📊 View Logs: docker-compose logs -f"
Write-Output ""
