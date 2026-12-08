<div align="center">

<img src="https://raw.githubusercontent.com/BloodMoney605/docket/main/docs/assets/logo.svg" width="72" alt="Logo de Docket">

# Docket

**OSINT local, iluminado.**

Investigá dominios, IPs, emails, usuarios y GitHub desde un dashboard local,
o dejá que tu agente de IA lo haga a través del servidor MCP incluido.

[![tests](https://img.shields.io/badge/tests-242%20passing-42e0b0)](https://github.com/BloodMoney605/docket/blob/main/docs/TEST_REPORT.md)
[![license](https://img.shields.io/badge/license-MIT-42e0b0.svg)](https://github.com/BloodMoney605/docket/blob/main/LICENSE)
[![python](https://img.shields.io/badge/python-3.10%2B-3775a9.svg)](https://github.com/BloodMoney605/docket/blob/main/pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-server-42e0b0.svg)](https://github.com/BloodMoney605/docket/blob/main/docs/MCP.es.md)

[English](README.md) · [Español](README.es.md)

</div>

![Demo de Docket](https://raw.githubusercontent.com/BloodMoney605/docket/main/docs/assets/demo.gif)

## ¿Por qué Docket?

- **Local-first de verdad.** Solo loopback, SQLite en tu equipo, sin telemetría,
  sin cuentas y sin claves API obligatorias.
- **20 módulos OSINT utilizables, más uno de referencia desactivado.** DNS,
  RDAP/WHOIS, subdominios, typosquatting, TLS, postura HTTP, Wayback,
  inteligencia de IP, seguridad de email, teléfono, archivos, PCAP, crypto,
  usuarios, menciones web y sociales, GitHub, dorks y caja de herramientas.
  Dark Web Search sigue visible pero marcado explícitamente como no utilizable.
- **Inteligencia correlacionada.** Cada investigación arma un grafo de entidades,
  una timeline y un reporte ejecutivo con evidencia y pivotes.
- **Servidor MCP para agentes de IA.** Claude, Cursor, VS Code, Windsurf y
  cualquier cliente MCP pueden usar los módulos como herramientas. 23
  herramientas (22 utilizables, más `darkweb_search`, que informa que Dark Web no
  está disponible), instrucciones en español o inglés (`DOCKET_MCP_LANG`).
- **Dashboard bilingüe.** Español por defecto y un botón con banderas para pasar
  a inglés en la barra lateral. Fechas, números, estados y errores siguen el
  idioma elegido.
- **Un comando para arrancar.** `pipx install docket-osint`, `docker compose up`,
  un binario de Windows o `python -m app`.
- **Identidad visual propia.** 15 fotografías reales de Argentina y Malvinas que
  rotan y un guiño a Argentina / Malvinas Argentinas en la barra lateral.
- **Perfiles más útiles.** País explícito cuando la fuente lo publica, foto y
  nombre clickeables hacia el perfil original.
- **Seguro por diseño.** Cliente HTTP anti-SSRF, bloqueo de redes privadas,
  protección contra DNS rebinding, validación estricta y límites de tamaño y
  tiempo.
- **Pensado para humanos.** Resultados en vivo por SSE, historial, comparación
  con la investigación anterior y exportación a JSON, Markdown, CSV y PDF.

## Inicio rápido

### 1. pipx (recomendado)

```bash
pipx install docket-osint
Docket
```

Abrí <http://127.0.0.1:8765/>. El dashboard se sirve localmente; no se sube nada.

> Hasta que la primera release esté en PyPI, instalá directo desde GitHub:
> `pipx install "git+https://github.com/BloodMoney605/docket.git"`
> O desde un clon: `git clone https://github.com/BloodMoney605/docket.git && cd docket && python -m pip install -e .`

### 2. Docker

```bash
docker compose up --build
# http://127.0.0.1:8765
```

O sin Compose:

```bash
docker run --rm -p 127.0.0.1:8765:8765 -v docket-data:/data docket-osint
```

El puerto se publica solo en `127.0.0.1` a propósito: el dashboard no tiene login
y no está pensado para exponerse a Internet. Ver [Seguridad](#seguridad).

### 3. Binarios precompilados

Descargá el ZIP portable desde
[Releases](https://github.com/BloodMoney605/docket/releases). Dentro del ZIP,
`Docket.exe` está en la raíz: descomprimilo y ejecutalo. No hace falta Python.
Los binarios de Linux y macOS (`Docket-linux`, `Docket-macos`) se publican como
assets sueltos, y un `Docket-<version>-all.zip` junta los tres binarios en la
raíz. En Linux y macOS, ejecutá `chmod +x Docket-linux` (o `Docket-macos`)
primero. No están firmados, así que SmartScreen puede avisar la primera vez; ver
[docs/CODE_SIGNING.md](docs/CODE_SIGNING.md).

### 4. Desde el código

```bash
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m app
```

Solo hace falta Python 3.10 o superior. No requiere Node, npm, Docker ni base de
datos externa.

## Usarlo con agentes de IA (MCP)

Docket incluye un servidor [Model Context Protocol](https://modelcontextprotocol.io/)
que expone los mismos módulos como herramientas y corre por stdio: los datos no
salen de tu equipo.

```bash
pipx install "docket-osint[mcp]"
```

Claude Desktop — agregá esto a `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp",
      "env": { "DOCKET_MCP_LANG": "es" }
    }
  }
}
```

Cursor — agregá esto a `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp",
      "env": { "DOCKET_MCP_LANG": "es" }
    }
  }
}
```

El servidor viene en inglés por defecto. Usá `DOCKET_MCP_LANG=es` o `--lang es`
para instrucciones, descripciones y ayudas de error en español.

Después pedile a tu agente:

> Usá Docket para investigar example.com. Empezá con `detect_target`, después
> ejecutá DNS, RDAP, TLS y HTTP. Resumí los hallazgos, citá las fuentes y listá
> lo que haya que verificar.

Herramientas disponibles: `detect_target`, `dns_lookup`, `whois_lookup`,
`subdomain_scan`, `typosquatting_scan`, `tls_certificate`, `http_headers`,
`wayback_history`, `ip_intelligence`, `host_intelligence`, `email_security`,
`phone_intelligence`, `file_intelligence`, `pcap_intelligence`,
`crypto_intelligence`, `username_search`, `web_mentions`, `github_lookup`, `toolbox`,
`google_dorks`, `investigate` y `list_modules`.

Configuración completa para Windows, Cursor, VS Code y Windsurf:
[docs/MCP.md](docs/MCP.es.md).

## Módulos

| Módulo | Entrada | Qué hace |
|---|---|---|
| **DNS** | dominio | A, AAAA, MX, NS, TXT, SOA, CNAME y CAA vía DoH, con TTL |
| **WHOIS / RDAP** | dominio, IP | Registrador, fechas, estados, nameservers, contactos, abuso y DNSSEC |
| **Subdominios** | dominio | crt.sh + CertSpotter + HackerTarget + diccionario y DNS |
| **Typosquatting** | dominio | Permutaciones, DNS y detección defensiva de clones/login |
| **TLS** | dominio, URL | Emisor, sujeto, validez, días restantes, SAN, cifrado, TLS y SHA-256 |
| **HTTP** | dominio, URL | Estado, redirecciones, cabeceras, cookies, tecnologías, robots, sitemap y score |
| **Wayback** | dominio, URL | Primera/última captura, cantidad y enlaces archivados |
| **Inteligencia de IP** | dominio, IP | Geolocalización, ASN/ISP, PTR, RDAP y puertos/CVEs pasivos de Shodan |
| **Host Intelligence** | dominio, IP | DNS, PTR, ASN, RDAP, puertos/CVEs, CDN y postura HTTP |
| **Email Security** | email | MX, SPF, DMARC, DKIM, Gravatar, desechables y typos |
| **Phone Intelligence** | teléfono | Validación, país, región, carrier, zona horaria y tipo de línea con libphonenumber |
| **File Intelligence** | archivo | Hashes, entropía, strings, IOCs, EXIF, PDF, Office/ZIP y metadatos PE |
| **PCAP Intelligence** | pcap | Paquetes, talkers, DNS, HTTP y TLS SNI de capturas locales |
| **Crypto Intelligence** | crypto | Validación local de direcciones Bitcoin/Ethereum; sin blockchain |
| **Username** | usuario | 48 plataformas con método y confianza; APIs de Instagram, Minecraft y Roblox |
| **Menciones web y redes** | usuario | APIs públicas y búsquedas en LinkedIn, X, Instagram, Reddit y web |
| **GitHub / Forks** | usuario, `owner/repo` | Perfil, repos, organizaciones, actividad, contributors, emails y forks |
| **Caja de herramientas** | texto | Defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs, URL y extracción |
| **Google Dorks** | dominio o persona | Consultas preparadas con enlaces a Google, Bing y DuckDuckGo |
| **Países** | — | Directorio de fuentes OSINT por país (en desarrollo) |

El dashboard detecta el tipo de objetivo y elige un plan `fast` o `full`. El
servidor MCP expone cada módulo por separado y un orquestador `investigate`.

## Capturas

El dashboard es español-first. El botón de la barra lateral cambia a inglés con
un clic; la página se recarga para aplicar el idioma guardado.

| Español (por defecto) | Inglés |
|---|---|
| ![Inicio](docs/assets/docket-home.png) | ![Grafo](docs/assets/docket-graph.png) |
| ![Teléfono](docs/assets/docket-phone.png) | [Documentación MCP](docs/MCP.es.md) |

## Conceptos de logo

Docket usa una marca de **nodo + expediente**: un grafo conectado dentro de un
contenedor de caso. Los tres conceptos originales están en `docs/assets/`:

| Nodo | Expediente | Radar |
|---|---|---|
| ![Logo nodo](docs/assets/logo-docket-node.svg) | ![Logo expediente](docs/assets/logo-docket-dossier.svg) | ![Logo radar](docs/assets/logo-docket-radar.svg) |

El nodo es el icono actual de la app; el expediente y el radar quedan como
alternativas para banners, previews sociales y merchandising.

## Seguridad

- **Loopback por defecto.** El servidor escucha en `127.0.0.1`. Para escuchar
  fuera hace falta `DOCKET_ALLOW_REMOTE=1` y un `DOCKET_API_TOKEN` de 24+ caracteres.
- **Modo contenedor.** `DOCKET_CONTAINER=1` permite escuchar en `0.0.0.0` dentro de
  un contenedor aislado. Publicá el puerto solo en `127.0.0.1` del host, como
  hace el `docker-compose.yml` incluido.
- **Cliente HTTP anti-SSRF.** Se bloquean redes privadas, loopback, link-local,
  metadata cloud y redirecciones hacia ellas; el DNS se fija a la IP resuelta.
- **Validación estricta.** Dominios, IPs, URLs, emails, usuarios y repos se
  normalizan y validan antes de cualquier petición.
- **Sin secretos en logs ni historial.** `GITHUB_TOKEN` y `DOCKET_API_TOKEN` se
  redactan.
- **Solo uso autorizado.** Docket lee información pública. Respetá los términos de
  cada servicio, la ley local y la privacidad del objetivo. No lo uses para
  acosar, doxear ni vigilar personas.

Ver [SECURITY.md](SECURITY.md) para la política completa.

## Arquitectura

```text
app/
├── core/          configuración, rutas, logging, errores, resultados, DoH
├── security/      validadores, objetivos, HTTP anti-SSRF, TLS
├── engine/        registro, planificador, motor, eventos
├── modules/       21 módulos OSINT registrados (20 utilizables)
├── api/           HTTP, SSE, autenticación local
├── database/      esquema y repositorio SQLite
├── exporters/     JSON, Markdown y CSV
├── mcp_server.py  servidor MCP para agentes de IA
└── frontend/      dashboard (HTML/CSS/JS, sin build)
tests/unit/        pruebas sin red
tests/integration/ pruebas reales opt-in
docs/              MCP, API, arquitectura, módulos, seguridad
scripts/check.py   compilación, tests y scan de secretos
```

Más detalle: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[docs/MODULES.md](docs/MODULES.md), [docs/API.md](docs/API.md).

## Desarrollo

```bash
python -m unittest discover -s tests/unit -t .
python scripts/check.py
python -m app --check
```

Pruebas del MCP (requieren el extra opcional):

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

Las 242 pruebas offline cubren motor, cancelación, timeouts, SSRF, base de datos,
API/SSE, exportadores, parsers de módulos y el servidor MCP.

Las pruebas de integración reales son opt-in:

```bash
DOCKET_INTEGRATION=1 python -m unittest discover -s tests/integration -t . -v
```

## Roadmap

- **v2.1** — grafo de investigación interactivo con pivots.
- **v2.2** — gestión de casos, timeline y dossier PDF.
- **v2.3** — interfaz en inglés / i18n.
- **v3.0** — copiloto con LLM local (Ollama) y SDK de plugins.

¿Tenés una idea? Abrí un issue o una discusión.

## Sobre el nombre

Docket es el nombre definitivo del proyecto. El motor
y los módulos son los mismos, pero el nombre anterior era imposible de buscar y
no representaba el alcance. v2.0.0 es el relanzamiento.

## Licencia

MIT. Ver [LICENSE](LICENSE).

Si Docket te ahorra tiempo, una ⭐ ayuda a que más gente lo encuentre.
