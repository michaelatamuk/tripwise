$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creating local Python environment..."
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        uv venv
        uv sync
    } else {
        python -m venv .venv
        & $py -m pip install --upgrade pip
        & $py -m pip install -e .
    }
}
Write-Host "Starting TripWise on http://localhost:3025 ..."
& $py main.py
