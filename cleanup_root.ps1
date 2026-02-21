# Complete Root Directory Cleanup
# Moves ALL remaining docs and test files to proper locations

Write-Host "Starting comprehensive cleanup..." -ForegroundColor Cyan
Write-Host ""

$rootPath = "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"
$movedCount = 0

# Move ALL .md files (except README.md and PROJECT_ORGANIZATION_COMPLETE.md)
Write-Host "Moving documentation files..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "*.md" | Where-Object {
    $_.Name -notin @("README.md", "PROJECT_ORGANIZATION_COMPLETE.md")
} | ForEach-Object {
    $destFolder = "docs\archived\legacy"
    
    # Categorize by name pattern
    if ($_.Name -like "*OPTIMIZATION*" -or $_.Name -like "*PERFORMANCE*" -or $_.Name -like "*MEMORY*") {
        $destFolder = "docs\optimizations"
    }
    elseif ($_.Name -like "*TEST*" -or $_.Name -like "*E2E*" -or $_.Name -like "*PHASE*") {
        $destFolder = "docs\testing"
    }
    elseif ($_.Name -like "*DEPLOYMENT*" -or $_.Name -like "*SETUP*" -or $_.Name -like "*ENV*" -or $_.Name -like "*DOCKER*") {
        $destFolder = "docs\deployment"
    }
    elseif ($_.Name -like "*FIX*" -or $_.Name -like "*BUG*") {
        $destFolder = "docs\archived\fixes"
    }
    elseif ($_.Name -like "*ACCOMMODATION*" -or $_.Name -like "*CHAT*" -or $_.Name -like "*INTEGRATION*" -or $_.Name -like "*MIGRATION*") {
        $destFolder = "docs\archived\service-integration"
    }
    elseif ($_.Name -like "*SECURITY*" -or $_.Name -like "*AUDIT*") {
        $destFolder = "docs\archived\security"
    }
    elseif ($_.Name -like "*ARCHITECTURE*" -or $_.Name -like "*MODEL*" -or $_.Name -like "*PROJECT*" -or $_.Name -like "*REORG*" -or $_.Name -like "*STRUCTURE*") {
        $destFolder = "docs\archived\architecture"
    }
    
    $destPath = Join-Path $rootPath $destFolder
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Move ALL test Python files
Write-Host "`nMoving Python test files..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "test*.py" | ForEach-Object {
    $destPath = Join-Path $rootPath "scripts\testing"
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Move other Python files (fix scripts, etc)
Write-Host "`nMoving other Python files..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "*.py" | Where-Object {
    $_.Name -notin @("__init__.py")
} | ForEach-Object {
    $destPath = Join-Path $rootPath "scripts\deployment"
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Move ALL PowerShell test scripts
Write-Host "`nMoving PowerShell test scripts..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "*.ps1" | Where-Object {
    $_.Name -like "test*" -or $_.Name -like "*test.ps1" -or $_.Name -like "quick-e2e*" -or $_.Name -like "run-beta*"
} | ForEach-Object {
    $destPath = Join-Path $rootPath "scripts\testing"
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Move ALL other PowerShell scripts (deployment/build scripts)
Write-Host "`nMoving PowerShell deployment scripts..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "*.ps1" | Where-Object {
    $_.Name -notin @("organize_files.ps1", "organize_files_simple.ps1")
} | ForEach-Object {
    $destPath = Join-Path $rootPath "scripts\deployment"
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Move shell scripts
Write-Host "`nMoving shell scripts..." -ForegroundColor Yellow
Get-ChildItem -Path $rootPath -File -Filter "*.sh" | ForEach-Object {
    $destPath = Join-Path $rootPath "scripts\testing"
    if (-not (Test-Path $destPath)) {
        New-Item -ItemType Directory -Path $destPath -Force | Out-Null
    }
    
    try {
        Move-Item -Path $_.FullName -Destination $destPath -Force
        Write-Host "  -> $($_.Name)" -ForegroundColor Gray
        $script:movedCount++
    }
    catch {
        Write-Host "  ERROR: $($_.Name)" -ForegroundColor Red
    }
}

# Clean up organize scripts
Write-Host "`nRemoving temporary organization scripts..." -ForegroundColor Yellow
Remove-Item "$rootPath\organize_files.ps1" -ErrorAction SilentlyContinue
Remove-Item "$rootPath\organize_files_simple.ps1" -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "CLEANUP COMPLETE!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Files moved: $movedCount" -ForegroundColor Cyan
Write-Host ""
Write-Host "Root directory should now only contain:" -ForegroundColor Yellow
Write-Host "  - Core config files (.env, docker-compose.yml, etc.)" -ForegroundColor White
Write-Host "  - README.md" -ForegroundColor White
Write-Host "  - PROJECT_ORGANIZATION_COMPLETE.md" -ForegroundColor White
Write-Host ""
