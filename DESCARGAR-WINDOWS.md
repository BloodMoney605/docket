[English](DESCARGAR-WINDOWS.en.md) · [Español](DESCARGAR-WINDOWS.md)

# Descargar Docket para Windows

> **Si al extraer ves una carpeta llamada `Docket-main`, estás en el ZIP
> equivocado.** Ese es el código fuente y no tiene `Docket.exe`. El ZIP correcto
> se llama `Docket-2.0.0-win64.zip`, pesa unos 11 MB y al extraerlo deja
> `Docket.exe` directamente, sin carpeta `Docket-main`.

## Opción A: ZIP portable (recomendado)

1. Abrí la release:
   <https://github.com/BloodMoney605/docket/releases/latest>
2. En la sección **Assets**, hacé clic en **`Docket-2.0.0-win64.zip`**.
   - **No uses “Code → Download ZIP”**: ese ZIP baja el código fuente y **no
     incluye `Docket.exe`**.
3. Guardá el archivo en Descargas.
4. Clic derecho sobre el ZIP → **Extraer todo…** → **Extraer**.
5. Abrí la carpeta extraída. Tenés que ver:
   - `Docket.exe`
   - `INICIAR-DOCKET.bat`
   - `LEEME.txt`
6. Doble clic en **`INICIAR-DOCKET.bat`** o en **`Docket.exe`**.
   - **La ventana negra no es la app**: es el servidor. **No escribas ahí**;
     la app se usa en el navegador, en `http://127.0.0.1:8765/`.
   - **No cierres la ventana negra** mientras usás Docket. Si la cerrás, el
     servidor se apaga y el navegador deja de responder.
   - Para apagar Docket, usá `Ctrl+C` en esa ventana.
   - Si se cierra sola, abrí `INICIAR-DOCKET.bat`: la ventana queda abierta y
     muestra el error. También podés revisar
     `%LOCALAPPDATA%\Docket\Docket.log`.
7. Si aparece “Windows protegió tu PC”: **Más información → Ejecutar de todas
   formas**.
8. Se abre el dashboard en <http://127.0.0.1:8765/>.

## Si no aparece `Docket.exe` después de extraer

Casi siempre es **Windows Defender**, que pone en cuarentena el `.exe` porque
todavía no está firmado. Soluciones:

1. Abrí **Seguridad de Windows → Protección antivirus y contra amenazas →
   Historial de protección**.
2. Buscá `Docket.exe`, seleccionalo y elegí **Restaurar** o **Permitir**.
3. Si no aparece ahí, descargá **`Docket.exe`** directo desde los assets de la
   release.
4. Para evitar que vuelva a pasar, agregá una exclusión para la carpeta de Docket.

## Opción B: descarga directa

- ZIP portable:
  <https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket-2.0.0-win64.zip>
- Ejecutable suelto:
  <https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket.exe>

## Opción C: PowerShell

```powershell
$dest = "$env:USERPROFILE\Downloads\Docket"
New-Item -ItemType Directory -Force $dest | Out-Null
Invoke-WebRequest "https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket-2.0.0-win64.zip" -OutFile "$env:TEMP\Docket.zip"
Expand-Archive "$env:TEMP\Docket.zip" -DestinationPath $dest -Force
Unblock-File "$dest\Docket.exe"
Start-Process "$dest\INICIAR-DOCKET.bat"
```

Si Defender borra el `.exe`, aplicá el paso de **Historial de protección** de
arriba.

## Opción D: ejecutar desde el código fuente

Esto es solo si tenés Python 3.10 o superior:

```powershell
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m app
```

El ZIP de “Code → Download ZIP” sirve para esta opción, pero **no trae el
ejecutable**.
