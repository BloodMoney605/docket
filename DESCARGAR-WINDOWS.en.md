[English](DESCARGAR-WINDOWS.en.md) · [Español](DESCARGAR-WINDOWS.md)

# Download Docket for Windows

> **If extracting the ZIP leaves a folder called `docket-main`, you have the
> wrong ZIP.** That is the source code and it does not include `Docket.exe`. The
> correct ZIP is called `Docket-2.0.0-win64.zip`, weighs about 11 MB and extracts
> `Docket.exe` directly, without a `docket-main` folder.

## Option A: portable ZIP (recommended)

1. Open the release:
   <https://github.com/BloodMoney605/docket/releases/latest>
2. Under **Assets**, click **`Docket-2.0.0-win64.zip`**.
   - **Do not use "Code → Download ZIP"**: that ZIP downloads the source and
     **does not include `Docket.exe`**.
3. Save the file in Downloads.
4. Right-click the ZIP → **Extract All…** → **Extract**.
5. Open the extracted folder. You should see:
   - `Docket.exe`
   - `INICIAR-DOCKET.bat`
   - `LEEME.txt`
6. Double-click **`INICIAR-DOCKET.bat`** or **`Docket.exe`**.
   - **The black window is not the app**: it is the server. **Do not type in
     it**; the app runs in the browser at `http://127.0.0.1:8765/`.
   - **Do not close the black window** while using Docket. If you close it, the
     server stops and the browser stops responding.
   - To stop Docket, press `Ctrl+C` in that window.
   - If it closes by itself, open `INICIAR-DOCKET.bat`: the window stays open and
     shows the error. You can also check `%LOCALAPPDATA%\Docket\Docket.log`.
7. If "Windows protected your PC" appears: **More info → Run anyway**.
8. The dashboard opens at <http://127.0.0.1:8765/>.

The dashboard starts in Spanish. Use the globe button in the sidebar to switch
to English.

## If `Docket.exe` does not appear after extracting

It is almost always **Windows Defender**, which quarantines the `.exe` because it
is not signed yet. Solutions:

1. Open **Windows Security → Virus & threat protection → Protection history**.
2. Find `Docket.exe`, select it and choose **Restore** or **Allow**.
3. If it is not there, download **`Docket.exe`** directly from the release assets.
4. To prevent it from happening again, add an exclusion for the Docket folder.

## Option B: direct download

- Portable ZIP:
  <https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket-2.0.0-win64.zip>
- Standalone executable:
  <https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket.exe>

## Option C: PowerShell

```powershell
$dest = "$env:USERPROFILE\Downloads\Docket"
New-Item -ItemType Directory -Force $dest | Out-Null
Invoke-WebRequest "https://github.com/BloodMoney605/docket/releases/download/v2.0.0/Docket-2.0.0-win64.zip" -OutFile "$env:TEMP\Docket.zip"
Expand-Archive "$env:TEMP\Docket.zip" -DestinationPath $dest -Force
Unblock-File "$dest\Docket.exe"
Start-Process "$dest\INICIAR-DOCKET.bat"
```

If Defender deletes the `.exe`, apply the **Protection history** step above.

## Option D: run from source

Only if you have Python 3.10 or newer:

```powershell
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m app
```

The "Code → Download ZIP" ZIP works for this option, but **it does not include
the executable**.
