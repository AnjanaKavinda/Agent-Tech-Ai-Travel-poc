# Cleanup Unused Files Script
# ===========================
# This script safely removes unused files identified in the audit
# Created: January 4, 2026

Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║           UNUSED FILES CLEANUP SCRIPT                     ║" -ForegroundColor Yellow
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""
Write-Host "⚠️  WARNING: This will delete 5 unused files from the project" -ForegroundColor Red
Write-Host ""

# Confirm before proceeding
$confirmation = Read-Host "Do you want to proceed? (yes/no)"
if ($confirmation -ne "yes") {
    Write-Host "❌ Cleanup cancelled" -ForegroundColor Yellow
    exit 0
}

Write-Host ""
Write-Host "Starting cleanup..." -ForegroundColor Cyan
Write-Host ""

# Step 1: Create backup directory
Write-Host "1️⃣  Creating backup directory..." -ForegroundColor Yellow
$backupDir = "backup_unused_files_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
Write-Host "   ✅ Backup directory created: $backupDir" -ForegroundColor Green

# Step 2: Backup files before deletion
Write-Host ""
Write-Host "2️⃣  Backing up files..." -ForegroundColor Yellow

$filesToDelete = @(
    "chat-service\ids.py",
    "transport-service\restaurant_enrichment.py",
    "memory-service\_connect_inspect_chrome.py",
    "final_itinerary (1).json",
    "transport-service\test.json"
)

$backupCount = 0
foreach ($file in $filesToDelete) {
    if (Test-Path $file) {
        $fileName = Split-Path $file -Leaf
        Copy-Item $file "$backupDir\$fileName" -Force
        Write-Host "   ✅ Backed up: $file" -ForegroundColor Green
        $backupCount++
    } else {
        Write-Host "   ⚠️  File not found: $file" -ForegroundColor Yellow
    }
}

Write-Host "   📦 Total files backed up: $backupCount" -ForegroundColor Cyan

# Step 3: Delete unused files
Write-Host ""
Write-Host "3️⃣  Deleting unused files..." -ForegroundColor Yellow

$deleteCount = 0
foreach ($file in $filesToDelete) {
    if (Test-Path $file) {
        Remove-Item $file -Force
        Write-Host "   ✅ Deleted: $file" -ForegroundColor Green
        $deleteCount++
    }
}

Write-Host "   🗑️  Total files deleted: $deleteCount" -ForegroundColor Cyan

# Step 4: Create fixtures directory for test data
Write-Host ""
Write-Host "4️⃣  Creating tests/fixtures directory..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path "tests\fixtures" -Force | Out-Null
Write-Host "   ✅ Fixtures directory created" -ForegroundColor Green

# Step 5: Summary
Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                  CLEANUP COMPLETE                          ║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""
Write-Host "📊 Summary:" -ForegroundColor Yellow
Write-Host "   • Files backed up: $backupCount" -ForegroundColor White
Write-Host "   • Files deleted: $deleteCount" -ForegroundColor White
Write-Host "   • Backup location: $backupDir" -ForegroundColor White
Write-Host ""
Write-Host "📝 Deleted Files:" -ForegroundColor Yellow
Write-Host "   1. chat-service\ids.py" -ForegroundColor Gray
Write-Host "   2. transport-service\restaurant_enrichment.py" -ForegroundColor Gray
Write-Host "   3. memory-service\_connect_inspect_chrome.py" -ForegroundColor Gray
Write-Host "   4. final_itinerary (1).json" -ForegroundColor Gray
Write-Host "   5. transport-service\test.json" -ForegroundColor Gray
Write-Host ""
Write-Host "🔍 Next Steps:" -ForegroundColor Yellow
Write-Host "   1. Test services: python check_services_simple.py" -ForegroundColor White
Write-Host "   2. Run tests: pytest tests/" -ForegroundColor White
Write-Host "   3. If issues occur, restore from: $backupDir" -ForegroundColor White
Write-Host ""
Write-Host "⚠️  To restore a file:" -ForegroundColor Yellow
Write-Host "   Copy-Item `"$backupDir\<filename>`" `"<original-location>`"" -ForegroundColor White
Write-Host ""
Write-Host "✅ Cleanup completed successfully!" -ForegroundColor Green
Write-Host ""
