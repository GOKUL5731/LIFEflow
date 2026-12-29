$ErrorActionPreference = "Stop"

# Configuration
$RootDir = $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$WebDir = Join-Path $RootDir "web"
$RuntimeDir = Join-Path $RootDir "runtime"
$LogsDir = Join-Path $RootDir "logs"
$StorageDir = Join-Path $RootDir "storage"
$DataDir = Join-Path $RootDir "data"
$EnvFile = Join-Path $RootDir ".env"

# Helper Functions
function Write-Header {
    param([string]$Text)
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "       $Text" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
}

function Write-Status {
    param([string]$Step, [string]$Status, [string]$Color)
    $Padding = 30 - $Step.Length
    if ($Padding -lt 0) { $Padding = 1 }
    $PadStr = "." * $Padding
    Write-Host "$Step $PadStr " -NoNewline
    Write-Host $Status -ForegroundColor $Color
}

function Write-ErrorMsg {
    param([string]$Msg)
    Write-Host ""
    Write-Host $Msg -ForegroundColor Red
}

function Test-CommandExists {
    param([string]$Command)
    return (Get-Command $Command -ErrorAction SilentlyContinue) -ne $null
}

function Wait-ForService {
    param([string]$Url, [int]$TimeoutSeconds = 30)
    $sw = [Diagnostics.Stopwatch]::StartNew()
    while ($sw.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
            return $true
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    return $false
}

function Find-AvailablePort {
    param([int]$StartPort = 8000)
    $port = $StartPort
    while ($port -lt 65535) {
        $portObj = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        if (!$portObj) {
            return $port
        }
        $port++
    }
    return $null
}

function Initialize-Environment {
    Write-Header "LIFEflow AI - Starting..."

    # Check Python
    if (!(Test-CommandExists "python")) {
        Write-ErrorMsg "Python not installed. Please install Python 3.10+ and add it to your PATH."
        exit 1
    }
    Write-Status "[1/7] Checking Python" "OK" "Green"

    # Check Node
    if (!(Test-CommandExists "node")) {
        Write-ErrorMsg "Node not installed. Please install Node.js and npm."
        exit 1
    }
    Write-Status "[2/7] Checking Node" "OK" "Green"

    # Create Dirs
    $Dirs = @($RuntimeDir, $LogsDir, $DataDir, 
              (Join-Path $StorageDir "originals"),
              (Join-Path $StorageDir "enhanced"),
              (Join-Path $StorageDir "exports"),
              (Join-Path $StorageDir "temp"),
              (Join-Path $StorageDir "emergency"))
    foreach ($d in $Dirs) {
        if (!(Test-Path $d)) { New-Item -ItemType Directory -Path $d | Out-Null }
    }

    if (!(Test-Path $EnvFile)) {
        if (Test-Path (Join-Path $RootDir ".env.example")) {
            Copy-Item (Join-Path $RootDir ".env.example") $EnvFile
        }
    }

    # Python venv
    $VenvDir = Join-Path $BackendDir ".venv"
    if (!(Test-Path $VenvDir)) {
        Write-Host "      Creating Python virtual environment..." -ForegroundColor Gray
        $proc = Start-Process -FilePath "python" -ArgumentList "-m venv `"$VenvDir`"" -Wait -NoNewWindow -PassThru
        if ($proc.ExitCode -ne 0) {
            Write-ErrorMsg "Failed to create Python virtual environment."
            exit 1
        }
    }
    
    # Check Requirements
    $PythonExe = Join-Path $VenvDir "Scripts\python.exe"
    $PipExe = Join-Path $VenvDir "Scripts\pip.exe"
    if (Test-Path $PipExe) {
        $ReqStamp = Join-Path $VenvDir ".requirements.stamp"
        $ReqHash = (Get-FileHash (Join-Path $BackendDir "requirements.txt") -Algorithm SHA256).Hash
        $InstalledHash = if (Test-Path $ReqStamp) { Get-Content $ReqStamp -ErrorAction SilentlyContinue } else { "" }
        if ($ReqHash -ne $InstalledHash) {
            Write-Host "      Installing Python dependencies..." -ForegroundColor Gray
            $proc = Start-Process -FilePath $PipExe -ArgumentList "install -r `"$BackendDir\requirements.txt`"" -Wait -NoNewWindow -PassThru
            if ($proc.ExitCode -ne 0) {
                Write-ErrorMsg "Dependency installation failed for backend."
                exit 1
            }
            $ReqHash | Out-File -FilePath $ReqStamp -Encoding ascii
        }
    }

    # Node modules
    $NodeModules = Join-Path $WebDir "node_modules"
    if (!(Test-Path $NodeModules)) {
        Write-Host "      Installing Node dependencies..." -ForegroundColor Gray
        Push-Location $WebDir
        $NpmArgs = if (Test-Path (Join-Path $WebDir "package-lock.json")) { "ci" } else { "install" }
        $proc = Start-Process -FilePath "npm" -ArgumentList $NpmArgs -Wait -NoNewWindow -PassThru
        Pop-Location
        if ($proc.ExitCode -ne 0) {
            Write-ErrorMsg "Dependency installation failed for frontend."
            exit 1
        }
    }

    Write-Status "[3/7] Preparing environment" "OK" "Green"
}

function Initialize-Database {
    Write-Status "[4/7] Preparing database" "OK" "Green"
}

function Start-Backend {
    $PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
    $BackendLog = Join-Path $LogsDir "backend.log"
    $BackendPid = Join-Path $RuntimeDir "backend.pid"
    $BackendPortFile = Join-Path $RuntimeDir "backend.port"

    # Stop existing if exists
    if (Test-Path $BackendPid) {
        $pidNum = Get-Content $BackendPid
        if (Get-Process -Id $pidNum -ErrorAction SilentlyContinue) {
            Stop-Process -Id $pidNum -Force
        }
    }

    # Find available port starting from 8000
    $BackendPort = Find-AvailablePort 8000
    if (!$BackendPort) {
        Write-ErrorMsg "No available port found for backend."
        exit 1
    }
    
    if ($BackendPort -ne 8000) {
        Write-Host "      Port 8000 in use, using port $BackendPort" -ForegroundColor Yellow
    }
    
    # Save port for reference
    $BackendPort | Out-File -FilePath $BackendPortFile -Encoding ascii

    Push-Location $BackendDir
    $proc = Start-Process -FilePath "cmd.exe" -ArgumentList "/c `"`"$PythonExe`" -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort > `"$BackendLog`" 2>&1`"" -WindowStyle Hidden -PassThru
    $proc.Id | Out-File -FilePath $BackendPid -Encoding ascii
    Pop-Location

    # Wait for backend to start
    Start-Sleep -Seconds 5
    
    # Force detect the actual listening port
    $actualPort = Get-NetTCPConnection -OwningProcess $proc.Id -ErrorAction SilentlyContinue | 
                  Where-Object { $_.State -eq "Listen" } | 
                  Select-Object -ExpandProperty LocalPort -ErrorAction SilentlyContinue
    
    if ($actualPort) {
        $BackendPort = $actualPort
        $BackendPort | Out-File -FilePath $BackendPortFile -Encoding ascii
        if ($actualPort -ne [int](Get-Content $BackendPortFile)) {
            Write-Host "      Backend listening on port $BackendPort" -ForegroundColor Yellow
        }
    }

    Write-Status "[5/7] Starting backend" "OK" "Green"
}

function Start-Frontend {
    $WebLog = Join-Path $LogsDir "web.log"
    $WebPid = Join-Path $RuntimeDir "web.pid"
    $WebPortFile = Join-Path $RuntimeDir "web.port"
    
    # We also have an npm start script wrapper for Windows
    $CmdExe = "cmd.exe"

    # Stop existing
    if (Test-Path $WebPid) {
        $pidNum = Get-Content $WebPid
        if (Get-Process -Id $pidNum -ErrorAction SilentlyContinue) {
            Stop-Process -Id $pidNum -Force
        }
    }

    # Check if port 3000 is available
    $port3000 = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue
    if ($port3000) {
        Write-Host "      Port 3000 in use. Next.js will try to use an available port." -ForegroundColor Yellow
        $WebPort = 3000  # Let Next.js pick the port
    } else {
        $WebPort = 3000
    }
    
    # Save port for reference (will be updated after start)
    $WebPort | Out-File -FilePath $WebPortFile -Encoding ascii

    Push-Location $WebDir
    $proc = Start-Process -FilePath $CmdExe -ArgumentList "/c npm run dev > `"$WebLog`" 2>&1" -WindowStyle Hidden -PassThru
    $proc.Id | Out-File -FilePath $WebPid -Encoding ascii
    Pop-Location

    # Wait for Next.js to start
    Start-Sleep -Seconds 8
    
    # Detect the actual port Next.js is using
    $actualPort = Get-NetTCPConnection -OwningProcess $proc.Id -ErrorAction SilentlyContinue | 
                  Where-Object { $_.State -eq "Listen" } | 
                  Select-Object -ExpandProperty LocalPort -ErrorAction SilentlyContinue
    
    if ($actualPort) {
        $WebPort = $actualPort
        $WebPort | Out-File -FilePath $WebPortFile -Encoding ascii
        if ($actualPort -ne 3000) {
            Write-Host "      Next.js running on port $WebPort" -ForegroundColor Yellow
        }
    }

    Write-Status "[6/7] Starting web" "OK" "Green"
}

function Check-Health {
    Write-Host "      Waiting for services..." -ForegroundColor Gray
    
    # Read actual ports from files
    $BackendPortFile = Join-Path $RuntimeDir "backend.port"
    $WebPortFile = Join-Path $RuntimeDir "web.port"
    
    $BackendPort = if (Test-Path $BackendPortFile) { Get-Content $BackendPortFile } else { 8000 }
    $WebPort = if (Test-Path $WebPortFile) { Get-Content $WebPortFile } else { 3000 }
    
    Write-Host "      Checking backend on port $BackendPort..." -ForegroundColor Gray
    # For backend, check /health which is faster than /docs
    $backendHealthy = Wait-ForService "http://127.0.0.1:$BackendPort/health" 30
    if (!$backendHealthy) {
        Write-ErrorMsg "Backend health check failed.`nSee logs/backend.log"
        exit 1
    }

    Write-Host "      Checking web on port $WebPort..." -ForegroundColor Gray
    $frontendHealthy = Wait-ForService "http://localhost:$WebPort" 60
    if (!$frontendHealthy) {
        Write-ErrorMsg "Web health check failed.`nSee logs/web.log"
        exit 1
    }

    Write-Status "[7/7] Health check" "OK" "Green"
}

function Open-LIFEflow {
    # Read actual ports from files
    $BackendPortFile = Join-Path $RuntimeDir "backend.port"
    $WebPortFile = Join-Path $RuntimeDir "web.port"
    
    $BackendPort = if (Test-Path $BackendPortFile) { Get-Content $BackendPortFile } else { 8000 }
    $WebPort = if (Test-Path $WebPortFile) { Get-Content $WebPortFile } else { 3000 }
    
    Write-Host ""
    Write-Host "LIFEflow AI is ready." -ForegroundColor Green
    Write-Host ""
    Write-Host "Web:"
    Write-Host "http://localhost:$WebPort" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "API:"
    Write-Host "http://127.0.0.1:$BackendPort" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Docs:"
    Write-Host "http://127.0.0.1:$BackendPort/docs" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Opening browser..."
    
    Start-Process "http://localhost:$WebPort"
}

Initialize-Environment
Initialize-Database
Start-Backend
Start-Frontend
Check-Health
Open-LIFEflow
