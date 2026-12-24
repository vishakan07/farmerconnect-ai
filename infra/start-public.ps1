# Starts the local API and a Cloudflare Quick Tunnel, then prints the public URL.
# Usage (from repo root):  .\infra\start-public.ps1
# Stop with:  Get-Process python,cloudflared | Where-Object { $_.Path -like "*farmerconnect*" } | Stop-Process

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$cloudflared = Join-Path $PSScriptRoot "cloudflared.exe"

if (-not (Test-Path $python)) { throw "Python venv not found at $python. Follow README 'Run locally' first." }
if (-not (Test-Path $cloudflared)) {
  Invoke-WebRequest -UseBasicParsing "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cloudflared
}

# Start API if port 8000 is not already listening.
$listening = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
  $apiOut = Join-Path $env:TEMP "fc-uvicorn.log"
  $apiErr = Join-Path $env:TEMP "fc-uvicorn.err.log"
  Start-Process -FilePath $python -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" `
    -WorkingDirectory $backend -WindowStyle Hidden -RedirectStandardOutput $apiOut -RedirectStandardError $apiErr | Out-Null
  Start-Sleep -Seconds 5
}

$health = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8000/health" -TimeoutSec 10
if ($health.StatusCode -ne 200) { throw "API health check failed." }

$tunnelOut = Join-Path $env:TEMP "fc-tunnel.log"
$tunnelErr = Join-Path $env:TEMP "fc-tunnel.err.log"
Remove-Item $tunnelOut, $tunnelErr -ErrorAction SilentlyContinue
Start-Process -FilePath $cloudflared -ArgumentList "tunnel","--url","http://127.0.0.1:8000","--no-autoupdate" `
  -WindowStyle Hidden -RedirectStandardOutput $tunnelOut -RedirectStandardError $tunnelErr | Out-Null

$url = $null
for ($i = 0; $i -lt 20 -and -not $url; $i++) {
  Start-Sleep -Seconds 1
  $text = (Get-Content $tunnelOut -Raw -ErrorAction SilentlyContinue) + "`n" + (Get-Content $tunnelErr -Raw -ErrorAction SilentlyContinue)
  $m = [regex]::Match($text, 'https://[a-zA-Z0-9-]+\.trycloudflare\.com')
  if ($m.Success) { $url = $m.Value }
}
if (-not $url) { throw "Could not read the tunnel URL. Check $tunnelErr." }

Write-Host ""
Write-Host "FarmerConnect AI is publicly reachable at:" -ForegroundColor Green
Write-Host "  $url"
Write-Host ""
Write-Host "This is a temporary Quick Tunnel tied to this machine. See README for Render deployment."
