$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "No se encontro Python en este equipo." -ForegroundColor Red
    Write-Host "Instala Python 3.10+ y vuelve a intentarlo."
    Read-Host "Pulsa Enter para salir"
    exit 1
}

python google_photos_wipe.py --visible-password-prompt

Read-Host "Pulsa Enter para cerrar"
