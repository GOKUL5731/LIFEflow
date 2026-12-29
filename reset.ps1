# reset.ps1

$RootDir = $PSScriptRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       LIFEflow AI Reset Utility" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "WARNING: This can delete development data and logs." -ForegroundColor Yellow
Write-Host ""
Write-Host "Options:"
Write-Host "1. Reset development database (Deletes user data!)"
Write-Host "2. Clear temporary storage files"
Write-Host "3. Clear logs"
Write-Host "4. Exit"
Write-Host ""

$choice = Read-Host "Select an option"

if ($choice -eq "1") {
    Write-Host ""
    Write-Host "WARNING: This will delete the development database." -ForegroundColor Red
    $confirm = Read-Host "Type 'RESET-LIFEFLOW' to confirm"
    if ($confirm -eq "RESET-LIFEFLOW") {
        $dbPath = Join-Path $RootDir "data\lifeflow.db"
        if (Test-Path $dbPath) {
            Remove-Item $dbPath -Force
            Write-Host "Database deleted." -ForegroundColor Green
        } else {
            Write-Host "Database not found." -ForegroundColor Gray
        }
    } else {
        Write-Host "Aborted." -ForegroundColor Gray
    }
} elseif ($choice -eq "2") {
    $tempDir = Join-Path $RootDir "storage\temp"
    if (Test-Path $tempDir) {
        Remove-Item "$tempDir\*" -Recurse -Force
        Write-Host "Temporary files cleared." -ForegroundColor Green
    }
} elseif ($choice -eq "3") {
    $logsDir = Join-Path $RootDir "logs"
    if (Test-Path $logsDir) {
        Remove-Item "$logsDir\*.log" -Force
        Write-Host "Logs cleared." -ForegroundColor Green
    }
} else {
    Write-Host "Exiting."
}
