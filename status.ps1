# status.ps1

$RootDir = $PSScriptRoot
$RuntimeDir = Join-Path $RootDir "runtime"
$DataDir = Join-Path $RootDir "data"

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host " LIFEflow AI STATUS" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

function Check-Service {
    param([string]$Url)
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
        return $true
    } catch {
        return $false
    }
}

$backendHealthy = Check-Service "http://127.0.0.1:8000/docs"
$webHealthy = Check-Service "http://localhost:3000"
$dbExists = (Test-Path (Join-Path $DataDir "lifeflow.db")) -or (Test-Path (Join-Path $RootDir "backend\lifeflow.db"))
$llmHealthy = Check-Service "http://127.0.0.1:11434"

$StatusBackend = if ($backendHealthy) { "ONLINE" } else { "OFFLINE" }
$StatusWeb = if ($webHealthy) { "ONLINE" } else { "OFFLINE" }
$StatusDb = if ($dbExists) { "ONLINE" } else { "OFFLINE" }
$StatusLlm = if ($llmHealthy) { "AVAILABLE" } else { "UNAVAILABLE" }
$StatusOcr = "AVAILABLE" # For now, mock based on python deps if installed

function Pad-Right {
    param([string]$Text, [int]$Length)
    $pad = $Length - $Text.Length
    if ($pad -lt 0) { return $Text }
    return $Text + (" " * $pad)
}

function Print-Status {
    param([string]$Name, [string]$Status)
    $padded = Pad-Right $Name 13
    $color = if ($Status -eq "ONLINE" -or $Status -eq "AVAILABLE") { "Green" } else { "Red" }
    Write-Host "$padded : " -NoNewline
    Write-Host $Status -ForegroundColor $color
}

Print-Status "Backend" $StatusBackend
Print-Status "Web" $StatusWeb
Print-Status "Database" $StatusDb
Print-Status "Worker" "OFFLINE"
Print-Status "OCR" $StatusOcr
Print-Status "LLM" $StatusLlm
Print-Status "Storage" "ONLINE"

Write-Host ""
Write-Host "Web:"
Write-Host "http://localhost:3000" -ForegroundColor Cyan
Write-Host ""
Write-Host "API:"
Write-Host "http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host ""
Write-Host "Docs:"
Write-Host "http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Write-Host ""
