[English](PUBLISHING.md) · [Español](PUBLISHING.es.md)

# Publicar Docket

Todo lo necesario para sacar la v2.0.0: PyPI, release de GitHub, imagen de
Docker y binarios. Ejecutá los comandos desde la raíz del repositorio.

## 1. Construir el paquete

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
```

Artefactos esperados:

```text
dist/DOCKET_osint-2.0.0-py3-none-any.whl
dist/DOCKET_osint-2.0.0.tar.gz
```

Inspeccioná el wheel antes de publicar:

```bash
python -c "import zipfile; print('\n'.join(n for n in zipfile.ZipFile('dist/DOCKET_osint-2.0.0-py3-none-any.whl').namelist() if 'frontend' in n))"
```

El wheel debe incluir `app/frontend/index.html` y `app/frontend/static/*`; si no,
el dashboard instalado no carga.

## 2. Probar en un entorno limpio

```bash
python -m venv /tmp/docket-venv
/tmp/docket-venv/bin/python -m pip install dist/DOCKET_osint-2.0.0-py3-none-any.whl
/tmp/docket-venv/bin/docket --version
/tmp/docket-venv/bin/docket-mcp --version
/tmp/docket-venv/bin/python -c "from app.api.server import WEB_ROOT; assert (WEB_ROOT / 'index.html').exists(); print(WEB_ROOT)"
```

En Windows usá `%TEMP%\Docket-venv\Scripts\python.exe` y los `.exe`.

## 3. PyPI

Creá una cuenta en <https://pypi.org> y un token en
<https://pypi.org/manage/account/token/>.

Primero TestPyPI (recomendado):

```bash
python -m twine upload --repository testpypi dist/*
python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple docket-osint
```

Producción:

```bash
# Linux/macOS
TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-... python -m twine upload dist/*

# PowerShell
$env:TWINE_USERNAME="__token__"
$env:TWINE_PASSWORD="pypi-..."
python -m twine upload dist/*
```

El paquete se llama `docket-osint`. El paquete de importación sigue siendo `app`
y los comandos son `Docket` y `docket-mcp`.

### Trusted publishing (opcional, recomendado)

Configurá un trusted publisher en PyPI:

- Owner: `<owner>`
- Repositorio: `docket-osint`
- Workflow: `publish.yml`
- Entorno: `pypi`

Después ejecutá el workflow **publish** manualmente desde GitHub Actions. No se
guarda ningún token en el repositorio.

## 4. Release de GitHub

```bash
git tag -a v2.0.0 -m "Docket 2.0.0"
git push origin v2.0.0

gh release create v2.0.0 \
  dist/DOCKET_osint-2.0.0-py3-none-any.whl \
  dist/DOCKET_osint-2.0.0.tar.gz \
  --title "Docket 2.0.0" \
  --notes-file docs/RELEASE_NOTES_2.0.0.es.md
```

Agregá `Docket.exe` y el ZIP portable si los construiste:

```bash
gh release upload v2.0.0 ejecutable/Docket.exe dist/Docket-2.0.0-win64.zip --clobber
```

La página del release es a la que apuntan el README, PyPI y los posts de
lanzamiento. Verificá que todos los assets se descarguen.

## 5. Binario de Windows

PyInstaller debe correr en Windows; no compila cruzado.

```powershell
python -m pip install --upgrade pyinstaller
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

La salida es `ejecutable\Docket.exe`. No está firmado, así que SmartScreen puede
avisar la primera vez. Publicá el SHA-256 al lado del binario:

```powershell
Get-FileHash .\ejecutable\Docket.exe -Algorithm SHA256
```

Los usuarios de Linux pueden usar `pipx` o Docker; el workflow
`build-binaries` de GitHub Actions produce un binario de Linux.

## 6. Docker

Construir y probar localmente:

```bash
docker build -t docket-osint:2.0.0 .
docker run --rm -d --name Docket -p 127.0.0.1:8765:8765 docket-osint:2.0.0
curl http://127.0.0.1:8765/api/health
docker stop Docket
```

El workflow de tags `.github/workflows/docker.yml` publica
`ghcr.io/<owner>/docket-osint:2.0.0`, `:2.0` y `:latest` cuando se empuja un
tag `v*`. Usa el `GITHUB_TOKEN` del repositorio; no hace falta otro secreto.

Push manual:

```bash
echo "$CR_PAT" | docker login ghcr.io -u <owner> --password-stdin
docker tag docket-osint:2.0.0 ghcr.io/<owner>/docket-osint:2.0.0
docker push ghcr.io/<owner>/docket-osint:2.0.0
```

## 7. Verificación post-release

- [ ] `pipx install docket-osint` funciona en una máquina limpia.
- [ ] `pipx install "docket-osint[mcp]"` y `docket-mcp --version` funcionan.
- [ ] El wheel instala el dashboard y sirve `/`.
- [ ] La imagen de Docker responde en `/api/health`.
- [ ] El release tiene wheel, sdist, binario de Windows y checksums.
- [ ] Los badges del README resuelven (CI, licencia, Python, MCP).
- [ ] El social preview está subido en **Settings → General → Social preview**.
- [ ] La descripción y los topics del repositorio están configurados.
- [ ] Discussions está habilitado.
- [ ] Hay cinco good first issues abiertos.

## 8. Subir la versión

Actualizá en un solo commit:

- `app/core/branding.py` → `APP_VERSION`
- `pyproject.toml` → `[version]`
- `CHANGELOG.md`
- `docs/RELEASE_NOTES_<version>.md` y `.es.md`

La UI lee la versión desde `/api/config`, así que no hay que tocar el frontend.
