Write-Host "LIFEflow Backend:"
Write-Host "http://127.0.0.1:8000"
Write-Host ""
Write-Host "LIFEflow Web:"
Write-Host "http://localhost:3000"
Write-Host ""
Write-Host "API Docs:"
Write-Host "http://127.0.0.1:8000/docs"
Write-Host ""

$backend = Start-Process -FilePath "python" -ArgumentList "-m","uvicorn","app.main:app","--reload","--host","127.0.0.1","--port","8000" -WorkingDirectory "$PSScriptRoot\backend" -WindowStyle Hidden -PassThru
$web = Start-Process -FilePath "npm" -ArgumentList "run","dev" -WorkingDirectory "$PSScriptRoot\web" -WindowStyle Hidden -PassThru

Write-Host "Started backend PID $($backend.Id)"
Write-Host "Started web PID $($web.Id)"
Write-Host "Stop these processes from Task Manager or PowerShell when finished."

