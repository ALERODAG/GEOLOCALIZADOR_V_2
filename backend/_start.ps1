$backend = "D:\DESARROLLO_DE_SOFTWARE\SISTEMA_GEOLOCALIZACION\backend"
Start-Process -FilePath "$backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $backend `
    -WindowStyle Hidden `
    -RedirectStandardOutput "$backend\uvicorn.out.log" `
    -RedirectStandardError "$backend\uvicorn.err.log"
Start-Sleep -Seconds 6
Invoke-RestMethod "http://127.0.0.1:8000/health"
