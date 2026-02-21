# Check Root Directory for Documentation Files
# Run this before committing to ensure documentation is properly organized

Write-Host "`n🔍 Checking root directory for .md files..." -ForegroundColor Cyan

# Get all .md files in root (excluding README.md)
$rootMdFiles = Get-ChildItem -Path . -Filter "*.md" -File | 
    Where-Object { $_.Name -ne "README.md" }

if ($rootMdFiles) {
    Write-Host "`n❌ ERROR: Found .md files in root directory:" -ForegroundColor Red
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Red
    
    foreach ($file in $rootMdFiles) {
        Write-Host "  ⚠️  $($file.Name)" -ForegroundColor Yellow
    }
    
    Write-Host "`n📁 Please move them to appropriate docs/ subdirectories:" -ForegroundColor Yellow
    Write-Host "  → docs/architecture/  - Architecture and design docs" -ForegroundColor Gray
    Write-Host "  → docs/features/      - Feature implementations" -ForegroundColor Gray
    Write-Host "  → docs/fixes/         - Bug fixes and issues" -ForegroundColor Gray
    Write-Host "  → docs/guides/        - User guides and how-tos" -ForegroundColor Gray
    Write-Host "  → docs/setup/         - Setup and configuration" -ForegroundColor Gray
    Write-Host "  → docs/optimization/  - Performance optimizations" -ForegroundColor Gray
    Write-Host "  → docs/testing/       - Testing documentation" -ForegroundColor Gray
    Write-Host "  → docs/services/      - Service-specific docs" -ForegroundColor Gray
    Write-Host "  → docs/legacy/        - Historical documentation" -ForegroundColor Gray
    
    Write-Host "`n💡 Example commands to move files:" -ForegroundColor Cyan
    Write-Host "  Move-Item 'FEATURE.md' 'docs/features/'" -ForegroundColor Gray
    Write-Host "  Move-Item 'FIX.md' 'docs/fixes/'" -ForegroundColor Gray
    Write-Host "  Move-Item 'GUIDE.md' 'docs/guides/'" -ForegroundColor Gray
    
    Write-Host "`n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Red
    exit 1
} else {
    Write-Host "✅ Root directory clean (only README.md found)" -ForegroundColor Green
    Write-Host "✓ All documentation properly organized in docs/" -ForegroundColor Gray
    exit 0
}
