[English](TEST_REPORT.en.md) · [Español](TEST_REPORT.md)

# Informe de pruebas — Docket 2.0.0

Fecha: 2026-11-29. Entorno principal: Windows 11, Python 3.14.3, Chrome,
Docker 29.9.2, PyInstaller 6.22.3.

## Resumen

| Área | Resultado |
|---|---|
| Suite offline | **242 tests OK**, 4 omitidos (live) |
| Tests live de módulos | **4/4 OK** |
| Tests del servidor MCP | **15/15 OK** |
| Smoke test de las 23 herramientas MCP | **smoke subset OK** |
| API HTTP de punta a punta | **19/19 checks** |
| UI español/inglés | **OK** (toggle y auditoría de textos) |
| Estado Dark Web / Crypto | **OK** (Dark Web no utilizable; Crypto marcado inestable) |
| Docker | **OK** (build, health 200, dashboard 200) |
| `Docket.exe` | **OK** (11,7 MB, `--version`, dashboard 200) |
| Wheel en venv limpio | **OK** (dashboard + MCP) |
| Enlaces locales de documentación | **0 roto** en 30 archivos |
| Scan de secretos y rutas | **OK** |

## Suite offline

```bash
python -m unittest discover -s tests/unit -t .
python scripts/check.py
```

Resultado: 242 pruebas OK, 4 omitidas porque son de red y requieren
`DOCKET_INTEGRATION=1`. `scripts/check.py` también valida compilación y ausencia de
secretos/rutas personales.

Cobertura funcional: motor, concurrencia, cancelación, timeouts, SSRF, base
SQLite, API/SSE, exportadores, parsers de los 21 módulos registrados, configuración,
historial y servidor MCP.

## Tests live

```bash
$env:DOCKET_INTEGRATION="1"
python -m unittest tests.unit -v
```

RDAP, TLS, HTTP e inteligencia de IP contra servicios reales: **4/4 OK**.

## Servidor MCP

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

- 23 herramientas listadas por el protocolo.
- Handshake stdio en inglés y español (`--lang es`).
- Descripciones e instrucciones en el idioma elegido.
- Validación de objetivos, objetivos incompatibles, módulo desconocido,
  timeouts y errores de módulo.
- `investigate` fast/full, concurrencia y estado de error cuando todos los
  módulos fallan.
- Transportes stdio, SSE y streamable HTTP probados.

Smoke test real de las 23 herramientas: **smoke subset OK**. Tiempos observados:

| Herramienta | Tiempo aproximado |
|---|---|
| `dns_lookup` | 1,8 s |
| `whois_lookup` | 0,7 s |
| `tls_certificate` | 0,1 s |
| `http_headers` | 0,8 s |
| `wayback_history` | 10–25 s |
| `ip_intelligence` | 0,8–1,1 s |
| `host_intelligence` | 2–2,7 s |
| `email_security` | 4,8 s |
| `github_lookup` | 2,3 s |
| `typosquatting_scan` | 19,6 s (solo DNS) |
| `subdomain_scan` | 43–57 s (90 hosts) |
| `username_search` | 4,7 s (48 sitios) |
| `investigate` fast | 2,9–3,2 s (4 módulos) |
| `investigate` full | 22,5 s (8 módulos) |

La instalación del wheel en un venv limpio, fuera del repositorio, también se
probó con `docket-mcp`: 23 herramientas y llamadas reales OK.

## API HTTP

Prueba de punta a punta contra un servidor real: health, config, módulos,
detección de dominio/email, creación de investigación, polling, exportación
JSON/Markdown/CSV, vista imprimible, historial, filtros, cancelación y borrado.
**19/19 checks OK.**

## UI bilingüe

- Español por defecto; el botón de la barra lateral cambia a inglés y vuelve a
  español, con persistencia en `localStorage`.
- Se auditaron 548 textos visibles en las vistas de inicio, módulos, historial,
  configuración, resultados y Países. Los únicos textos que quedan en español
  son datos de fuentes (nombres de países, descripciones de organismos) y
  nombres propios, además de mensajes técnicos de módulos que se muestran como
  evidencia.
- Fechas y números cambian de formato según el idioma.
- Capturas: `docs/assets/docket-home.png`, `docket-graph.png`,
  `docket-phone.png`.

## Docker

```bash
docker build -t docket-osint:test .
docker run --rm -d --name Docket-test -p 127.0.0.1:8798:8765 docket-osint:test
```

`/api/health` devolvió 200 y el dashboard sirvió el HTML con `i18n.js`. El
contenedor escucha en `0.0.0.0` solo dentro de la red aislada; el puerto se
publica en `127.0.0.1` del host.

## Ejecutable de Windows

PyInstaller generó `ejecutable/Docket.exe` (11,7 MB) sin incluir las dependencias
del MCP. `--version` devuelve `Docket 2.0.0`; el dashboard responde 200 y sirve
`i18n.js`.

## Wheel

`DOCKET_osint-2.0.0-py3-none-any.whl` incluye `app/frontend/index.html` y
`app/frontend/static/*`. En un venv limpio:

- `docket --version` → `Docket 2.0.0`
- `docket-mcp --version` → `Docket MCP 2.0.0`
- `docket-mcp --lang es --list-tools` → descripciones en español
- dashboard en `/` → 200

## Problemas conocidos

- En este entorno, `example.com` falla la verificación TLS
  (`CERTIFICATE_VERIFY_FAILED`), mientras que `python.org` verifica bien. Es un
  problema de la cadena de confianza del entorno, no de Docket; el MCP devuelve un
  error claro y sugiere probar el dominio sin esquema.
- `crt.sh` puede tardar o no responder; `subdomain_scan` devuelve `partial` con
  los hosts de CertSpotter/HackerTarget y un warning.
- GitHub sin token tiene límite de 60 peticiones/hora; `github_lookup` puede
  devolver `partial`.
- El `.exe` no está firmado; SmartScreen puede avisar.
- Las fichas del módulo Países se muestran en su idioma original.
- El selector de fechas del historial usa el control nativo del navegador, por
  lo que su formato depende del sistema operativo.

## Reproducir

```bash
python -m unittest discover -s tests/unit -t .
DOCKET_INTEGRATION=1 python -m unittest discover -s tests/unit -t .
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
python -m app --check
```
