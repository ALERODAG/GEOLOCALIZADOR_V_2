$backend = "D:\DESARROLLO_DE_SOFTWARE\SISTEMA_GEOLOCALIZACION\backend"
$port = if ($env:PORT) { $env:PORT } else { "8000" }
Start-Process -FilePath "$backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", $port `
    -WorkingDirectory $backend `
    -WindowStyle Hidden `
    -RedirectStandardOutput "$backend\uvicorn.out.log" `
    -RedirectStandardError "$backend\uvicorn.err.log"
Start-Sleep -Seconds 6
Invoke-RestMethod "http://127.0.0.1:$port/health"
