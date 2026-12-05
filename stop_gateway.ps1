# Stop the local gateway.
#
#   .\stop_gateway.ps1
#
# Stops only processes whose command line contains both "uvicorn" and
# "apps.gateway.main:create_app" (the uv launcher and the Python server),
# together with their child processes. Nothing else is touched; in
# particular, never anything on port 30000, which belongs to another workload.

param(
    [int]$Port = 8001
)

$ErrorActionPreference = 'Stop'

$targets = @(Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and
    $_.CommandLine -like '*uvicorn*' -and
    $_.CommandLine -like '*apps.gateway.main:create_app*'
})

if ($targets.Count -eq 0) {
    Write-Host 'No gateway process found.'
} else {
    foreach ($p in $targets) {
        # Ending a parent with /T also ends its children, so a later target may
        # already be gone; skip it instead of failing.
        if (-not (Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue)) {
            continue
        }
        Write-Host "Stopping PID $($p.ProcessId): $($p.Name)"
        # Run taskkill through cmd so its stderr is not turned into a
        # terminating PowerShell error under $ErrorActionPreference = 'Stop'.
        & cmd.exe /c "taskkill /PID $($p.ProcessId) /T /F >nul 2>&1"
    }
}

Start-Sleep -Seconds 1
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $owner = $listener | Select-Object -First 1 -ExpandProperty OwningProcess
    Write-Host "Port $Port is still in use by PID $owner, which is not a recognised gateway process. Not stopping it." -ForegroundColor Yellow
    exit 1
}

Write-Host "Gateway stopped; port $Port is free." -ForegroundColor Green
exit 0
