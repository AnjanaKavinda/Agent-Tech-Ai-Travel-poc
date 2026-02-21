# Simple Test Script - Test the Chat Service
Write-Host "`nTesting Chat Service..." -ForegroundColor Cyan
Write-Host ("=" * 80)

# Test payload
$body = @{
    user_id = "demo_user"
    thread_id = "test_$(Get-Date -Format 'HHmmss')"
    message = "Plan a 3-day trip to Sri Lanka"
} | ConvertTo-Json

Write-Host "`nSending request to chat service..." -ForegroundColor Yellow
Write-Host "URL: http://localhost:8080/api/chat/chat" -ForegroundColor Gray
Write-Host "Payload:" -ForegroundColor Gray
Write-Host $body -ForegroundColor Gray

try {
    $response = Invoke-RestMethod -Uri "http://localhost:8080/api/chat/chat" `
        -Method POST `
        -Headers @{"Content-Type"="application/json"} `
        -Body $body `
        -TimeoutSec 60
    
    Write-Host "`n[SUCCESS] Got response!" -ForegroundColor Green
    Write-Host ("=" * 80)
    
    # Display response
    Write-Host "`nResponse Text:" -ForegroundColor Cyan
    Write-Host $response.response_text -ForegroundColor White
    
    Write-Host "`nFollow-up Questions:" -ForegroundColor Cyan
    $response.follow_up_questions | ForEach-Object { Write-Host "  - $_" -ForegroundColor Gray }
    
    Write-Host "`nMeta Information:" -ForegroundColor Cyan
    Write-Host "  Memory Used: $($response.meta.memory_used)" -ForegroundColor Gray
    Write-Host "  LLM Calls: $($response.meta.budget.llm_calls_used)/$($response.meta.budget.max_llm_calls)" -ForegroundColor Gray
    Write-Host "  Completion: $($response.completion_percentage)%" -ForegroundColor Gray
    
    # Check for errors
    if ($response.error) {
        Write-Host "`n[WARNING] Error in response:" -ForegroundColor Yellow
        Write-Host $response.error -ForegroundColor Red
    }
    
    # Check if it's a real travel response or error message
    if ($response.response_text -match "error processing your request") {
        Write-Host "`n[ISSUE] Service returned an error message" -ForegroundColor Red
        Write-Host "Checking logs for details..." -ForegroundColor Yellow
        docker-compose logs chat-service --tail=30 | Select-String -Pattern "error|Error|ERROR|404|NOT_FOUND" | Select-Object -First 10
    } else {
        Write-Host "`n[SUCCESS] Service is working correctly!" -ForegroundColor Green
    }
    
} catch {
    Write-Host "`n[ERROR] Request failed!" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "`nChecking if services are running..." -ForegroundColor Yellow
    docker-compose ps
}

Write-Host "`n" + ("=" * 80) -ForegroundColor Cyan
