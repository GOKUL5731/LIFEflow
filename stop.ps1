# stop.ps1

$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$RuntimeDir = Join-Path $RootDir "runtime"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       Stopping LIFEflow AI" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$StoppedCount = 0

function Stop-StoredProcess {
    param([string]$PidFile, [string]$ServiceName)
    if (Test-Path $PidFile) {
        $pidNum = Get-Content $PidFile
        $proc = Get-Process -Id $pidNum -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "Stopping $ServiceName (PID: $pidNum)..."
            Stop-Process -Id $pidNum -Force
            $script:StoppedCount++
        }
        Remove-Item $PidFile -Force
    }
}

Stop-StoredProcess -PidFile (Join-Path $RuntimeDir "backend.pid") -ServiceName "Backend"
Stop-StoredProcess -PidFile (Join-Path $RuntimeDir "web.pid") -ServiceName "Web"
Stop-StoredProcess -PidFile (Join-Path $RuntimeDir "worker.pid") -ServiceName "Worker"

# Also try to kill stray processes based on port if PID files were lost
$backendPort = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue
if ($backendPort) {
    $proc = Get-Process -Id $backendPort.OwningProcess -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Host "Stopping stray backend on port 8000..."
        Stop-Process -Id $proc.Id -Force
        $script:StoppedCount++
    }
}

$webPort = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue
if ($webPort) {
    $proc = Get-Process -Id $webPort.OwningProcess -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Host "Stopping stray web on port 3000..."
        Stop-Process -Id $proc.Id -Force
        $script:StoppedCount++
    }
}

if ($StoppedCount -eq 0) {
    Write-Host "No LIFEflow processes found running." -ForegroundColor Gray
} else {
    Write-Host "Successfully stopped $StoppedCount processes." -ForegroundColor Green
}
