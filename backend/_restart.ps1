$conn = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    $pid8000 = $conn.OwningProcess | Select-Object -First 1
    Stop-Process -Id $pid8000 -Force -ErrorAction SilentlyContinue
    Write-Output "detenido $pid8000"
} else {
    Write-Output "nada en 8000"
}
Start-Sleep -Seconds 2
