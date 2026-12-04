# Start the local gateway on port 8001.
#
#   .\start_gateway.ps1              # new window, waits until healthy
#   .\start_gateway.ps1 -Foreground  # run in this terminal (Ctrl+C to stop)
#
# Refuses to start if something is already listening on the port; run
# .\stop_gateway.ps1 first. .env is read at startup, so restart after
# changing it.

param(
    [int]$Port = 8001,
    [switch]$Foreground,
    [int]$TimeoutSeconds = 60
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$uv = Join-Path $root 'uv.exe'
if (-not (Test-Path $uv)) {
    $uv = 'uv'
}

$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $owner = $listener | Select-Object -First 1 -ExpandProperty OwningProcess
    Write-Host "Port $Port is already in use (PID $owner). Run .\stop_gateway.ps1 first." -ForegroundColor Yellow
    exit 1
}

$uvArgs = @('run', 'uvicorn', 'apps.gateway.main:create_app', '--factory', '--port', "$Port")

if ($Foreground) {
    Set-Location $root
    & $uv @uvArgs
    exit $LASTEXITCODE
}

$proc = Start-Process -FilePath $uv -ArgumentList $uvArgs -WorkingDirectory $root -PassThru
Write-Host "Started gateway (PID $($proc.Id)) in a new window; waiting for http://127.0.0.1:$Port ..."

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    if ($proc.HasExited) {
        Write-Host "Gateway exited during startup (exit code $($proc.ExitCode)). Run with -Foreground to see the error." -ForegroundColor Red
        exit 1
    }
    try {
        $ctx = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/debug/runtime-context" -TimeoutSec 2
        $backends = ($ctx.models | ForEach-Object { "$($_.model) -> $($_.backend_model) @ $($_.base_url)" }) -join '; '
        Write-Host "Gateway is up on port $Port. Backend: $backends" -ForegroundColor Green
        exit 0
    } catch {
        Start-Sleep -Seconds 1
    }
}

Write-Host "Gateway did not answer within $TimeoutSeconds s. Check its window for errors." -ForegroundColor Red
exit 1
