# Google Photos -> Trash

[Descargar ejecutable (Windows .exe)](https://github.com/AxierSangroniz/google-photos-to-trash/blob/main/downloads/google-photos-to-trash.exe?raw=1)

![Google Photos to Trash](assets/google-photos-trash-hero.svg)

Herramienta para mover automaticamente todas las fotos de Google Photos a la papelera.

Importante:
- Solo mueve elementos a la papelera.
- No vacia la papelera.

## Tabla de contenidos

1. [Objetivo](#objetivo)
2. [Requisitos](#requisitos)
3. [Instalacion](#instalacion)
4. [Ejecucion](#ejecucion)
5. [Opciones disponibles](#opciones-disponibles)
6. [Flujo de trabajo](#flujo-de-trabajo)
7. [Solucion de problemas](#solucion-de-problemas)
8. [Generar ejecutable](#generar-ejecutable)
9. [Seguridad](#seguridad)

## Objetivo

Este proyecto automatiza la interfaz web de Google Photos para:

1. Seleccionar grupos de fotos.
2. Moverlos a la papelera por lotes.
3. Repetir el proceso hasta que no haya mas lotes detectables.

No utiliza la API de Google Photos para gestionar toda la biblioteca porque existen restricciones desde el 31 de marzo de 2025.

## Requisitos

- Windows (PowerShell).
- Python 3.10 o superior.
- Google Chrome instalado.

## Instalacion

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

## Ejecucion

### Opcion 1: Doble clic (recomendada para usuarios no tecnicos)

Ejecuta:

- `ABRIR_AQUI_Y_EJECUTAR.bat`

Esto abre PowerShell automaticamente y lanza el script pidiendo:

1. Usuario (correo de Google).
2. Contrasena.
3. Confirmacion `BORRAR TODO` (salvo que uses `--yes`).

### Opcion 2: Terminal

```powershell
python google_photos_wipe.py
```

## Opciones disponibles

```powershell
python google_photos_wipe.py --help
```

Opciones principales:

- `--email`: correo de Google (si no se indica, lo pide por consola).
- `--password`: contrasena de Google (si no se indica, la pide por consola).
- `--visible-password-prompt`: pide contrasena en modo visible.
- `--max-batches`: numero maximo de lotes por ejecucion (default: 500).
- `--timeout-ms`: timeout de navegacion/esperas.
- `--yes`: omite la confirmacion manual `BORRAR TODO`.
- `--headless`: ejecucion sin ventana grafica (no recomendado para 2FA/challenges).
- `--profile-dir`: directorio de perfil persistente del navegador.

Ejemplo:

```powershell
python google_photos_wipe.py --max-batches 1000 --visible-password-prompt
```

## Flujo de trabajo

1. Abre Google Photos en Chrome automatizado.
2. Inicia sesion (automatico cuando es posible).
3. Si aparece challenge/2FA, se completa manualmente.
4. Selecciona lotes de fotos.
5. Mueve cada lote a la papelera.
6. Repite hasta finalizar o alcanzar `--max-batches`.

## Solucion de problemas

- "No puedo escribir la contrasena":
  - En modo oculto no se muestran caracteres.
  - Usa `--visible-password-prompt` si prefieres verla mientras escribes.

- "No se pudo seleccionar ningun grupo":
  - Ejecuta sin `--headless`.
  - Verifica que la sesion este activa y que Google Photos abra la vista principal de fotos.

- "No se encontro Python":
  - Instala Python 3.10+ y vuelve a ejecutar.

## Generar ejecutable

Script incluido:

- `build_exe.ps1`

Manual:

```powershell
pip install pyinstaller
pyinstaller --onefile --name google-photos-to-trash google_photos_wipe.py
```

Salida:

- `dist\google-photos-to-trash.exe`

Nota:
- El `.exe` generado en Windows no funciona en Linux/macOS.
- Para varios sistemas, compila en cada sistema objetivo.

## Seguridad

- No subas credenciales al repositorio.
- `credenciales.txt` esta en `.gitignore`, pero no se usa en el flujo actual.
- Revisa siempre los cambios antes de publicar en GitHub.
