[English](PUBLISHING.md) · [Español](PUBLISHING.es.md)

# Publishing Docket

Everything needed to ship v2.0.0: PyPI, GitHub release, Docker image and
binaries. Run the commands from the repository root.

## 1. Build the package

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
```

Expected artifacts:

```text
dist/DOCKET_osint-2.0.0-py3-none-any.whl
dist/DOCKET_osint-2.0.0.tar.gz
```

Inspect the wheel before publishing:

```bash
python -c "import zipfile; print('\n'.join(n for n in zipfile.ZipFile('dist/DOCKET_osint-2.0.0-py3-none-any.whl').namelist() if 'frontend' in n))"
```

The wheel must include `app/frontend/index.html` and `app/frontend/static/*`,
otherwise the installed dashboard will not load.

## 2. Test in a clean environment

```bash
python -m venv /tmp/docket-venv
/tmp/docket-venv/bin/python -m pip install dist/DOCKET_osint-2.0.0-py3-none-any.whl
/tmp/docket-venv/bin/docket --version
/tmp/docket-venv/bin/docket-mcp --version
/tmp/docket-venv/bin/python -c "from app.api.server import WEB_ROOT; assert (WEB_ROOT / 'index.html').exists(); print(WEB_ROOT)"
```

On Windows, use `%TEMP%\Docket-venv\Scripts\python.exe` and `.exe` scripts.

## 3. PyPI

Create an account at <https://pypi.org> and an API token at
<https://pypi.org/manage/account/token/>.

TestPyPI first (recommended):

```bash
python -m twine upload --repository testpypi dist/*
python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple docket-osint
```

Production:

```bash
# Linux/macOS
TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-... python -m twine upload dist/*

# PowerShell
$env:TWINE_USERNAME="__token__"
$env:TWINE_PASSWORD="pypi-..."
python -m twine upload dist/*
```

The package name is `docket-osint`. The import package remains `app` and the
commands are `Docket` and `docket-mcp`.

### Trusted publishing (optional, recommended)

Configure a trusted publisher on PyPI:

- Owner: `<owner>`
- Repository: `docket`
- Workflow: `publish.yml`
- Environment: `pypi`

Then run the **publish** workflow manually from GitHub Actions. No token is
stored in the repository.

## 4. GitHub release

```bash
git tag -a v2.0.0 -m "Docket 2.0.0"
git push origin v2.0.0

gh release create v2.0.0 \
  dist/DOCKET_osint-2.0.0-py3-none-any.whl \
  dist/DOCKET_osint-2.0.0.tar.gz \
  --title "Docket 2.0.0" \
  --notes-file docs/RELEASE_NOTES_2.0.0.md
```

Add `Docket.exe` and the portable ZIP if you built them:

```bash
gh release upload v2.0.0 ejecutable/Docket.exe dist/Docket-2.0.0-win64.zip --clobber
```

The release page is what the README, PyPI and the launch posts link to. Verify
that every asset downloads.

## 5. Windows binary

PyInstaller must run on Windows; it cannot cross-compile.

```powershell
python -m pip install --upgrade pyinstaller
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

The output is `ejecutable\Docket.exe`. It is not code-signed, so SmartScreen may
warn on first launch. Publish the SHA-256 checksum next to the binary:

```powershell
Get-FileHash .\ejecutable\Docket.exe -Algorithm SHA256
```

Linux users can use `pipx` or Docker; the GitHub Actions `build-binaries`
workflow produces a Linux binary artifact.

## 6. Docker

Build and test locally:

```bash
docker build -t docket-osint:2.0.0 .
docker run --rm -d --name Docket -p 127.0.0.1:8765:8765 docket-osint:2.0.0
curl http://127.0.0.1:8765/api/health
docker stop Docket
```

The tag workflow `.github/workflows/docker.yml` publishes
`ghcr.io/<owner>/docket-osint:2.0.0`, `:2.0` and `:latest` when a `v*` tag is
pushed. It uses the repository `GITHUB_TOKEN`; no extra secret is required.

Manual push:

```bash
echo "$CR_PAT" | docker login ghcr.io -u <owner> --password-stdin
docker tag docket-osint:2.0.0 ghcr.io/<owner>/docket-osint:2.0.0
docker push ghcr.io/<owner>/docket-osint:2.0.0
```

## 7. Post-release verification

- [ ] `pipx install docket-osint` works on a clean machine.
- [ ] `pipx install "docket-osint[mcp]"` and `docket-mcp --version` work.
- [ ] The wheel installs the dashboard and serves `/`.
- [ ] The Docker image responds on `/api/health`.
- [ ] The release has the wheel, sdist, Windows binary and checksums.
- [ ] The README badges resolve (CI, license, Python, MCP).
- [ ] The social preview is uploaded in **Settings → General → Social preview**.
- [ ] The repository description and topics are set.
- [ ] Discussions are enabled.
- [ ] Five good first issues are open.

## 8. Version bump

Update these in one commit:

- `app/core/branding.py` → `APP_VERSION`
- `pyproject.toml` → `[project].version`
- `CHANGELOG.md`
- `docs/RELEASE_NOTES_<version>.md`

The UI reads the version from `/api/config`, so no frontend change is needed.
