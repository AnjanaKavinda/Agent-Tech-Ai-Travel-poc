# PowerShell Script to Generate Self-Signed SSL Certificate
# For development/testing only. For production, use Let's Encrypt.

Write-Host "🔐 Generating self-signed SSL certificate for development..." -ForegroundColor Cyan

# Check if OpenSSL is available
$opensslPath = Get-Command openssl -ErrorAction SilentlyContinue

if ($null -eq $opensslPath) {
    Write-Host "❌ OpenSSL not found. Please install OpenSSL:" -ForegroundColor Red
    Write-Host "   Option 1: Install Git for Windows (includes OpenSSL)" -ForegroundColor Yellow
    Write-Host "   Option 2: Download from: https://slproweb.com/products/Win32OpenSSL.html" -ForegroundColor Yellow
    exit 1
}

# Generate certificate
$subject = "/C=US/ST=State/L=City/O=Organization/CN=localhost"

& openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
    -keyout "$PSScriptRoot\server.key" `
    -out "$PSScriptRoot\server.crt" `
    -subj $subject

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ SSL certificate generated successfully!" -ForegroundColor Green
    Write-Host "   - Certificate: server.crt" -ForegroundColor White
    Write-Host "   - Private Key: server.key" -ForegroundColor White
    Write-Host "   - Valid for: 365 days" -ForegroundColor White
    Write-Host ""
    Write-Host "⚠️  NOTE: This is a self-signed certificate for DEVELOPMENT ONLY" -ForegroundColor Yellow
    Write-Host "   Browsers will show a security warning." -ForegroundColor Yellow
    Write-Host "   For production, use Let's Encrypt (see README.md)" -ForegroundColor Yellow
} else {
    Write-Host "❌ Failed to generate SSL certificate" -ForegroundColor Red
    exit 1
}
