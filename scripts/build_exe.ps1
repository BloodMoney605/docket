$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    python -m PyInstaller --clean --noconfirm --distpath ejecutable Docket.spec
    Write-Host ""
    Write-Host "Ejecutable: $root\ejecutable\Docket.exe"
}
finally {
    Pop-Location
}
