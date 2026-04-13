$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

python -m pip install pyinstaller
python -m PyInstaller --onefile --name google-photos-to-trash google_photos_wipe.py

Write-Host "Ejecutable generado en: dist\\google-photos-to-trash.exe"
