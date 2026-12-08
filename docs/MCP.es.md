[English](MCP.md) · [Español](MCP.es.md)

# Servidor MCP de Docket

Docket incluye un servidor [Model Context Protocol](https://modelcontextprotocol.io/)
que expone cada módulo OSINT como una herramienta. Corre localmente por stdio,
así que el cliente de IA y los datos quedan en tu equipo.

- **Nombre del servidor:** `Docket OSINT`
- **Comando:** `docket-mcp`
- **Transporte:** stdio por defecto; también `sse` y `streamable-http`
- **Herramientas:** 23
- **Claves API:** ninguna obligatoria
- **Idiomas:** español e inglés (`DOCKET_MCP_LANG` o `--lang`)

## Idioma

El servidor viene en inglés por defecto. Para instrucciones, descripciones de
herramientas y ayudas de error en español:

```bash
DOCKET_MCP_LANG=es docket-mcp
# o
docket-mcp --lang es
```

En Claude Desktop:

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

En Windows PowerShell:

```powershell
$env:DOCKET_MCP_LANG="es"; docket-mcp
```

Los datos estructurados de los módulos son neutrales al idioma. Los warnings y
descripciones de fuentes públicas pueden aparecer en su idioma original.

## Instalación

```bash
pipx install "docket-osint[mcp]"
```

Si trabajás desde el repositorio:

```bash
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m pip install -e ".[mcp]"
```

Verificá la instalación:

```bash
docket-mcp --version
docket-mcp --list-tools        # 23 herramientas MCP en el idioma elegido
docket-mcp --list-modules      # 21 módulos OSINT (20 utilizables)
```

El servidor MCP necesita el paquete `mcp`. El dashboard principal no.

## Claude Desktop

Editá `claude_desktop_config.json`:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux:** `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

Si `docket-mcp` no está en el PATH de Claude Desktop, usá la ruta absoluta:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "C:\\Users\\<vos>\\.local\\bin\\docket-mcp.exe"
    }
  }
}
```

Con pipx en Windows el script suele estar en
`%USERPROFILE%\.local\bin\docket-mcp.exe`. Ejecutá `pipx ensurepath` y reiniciá el
cliente después de cambiar el PATH.

Si preferís correrlo desde el repositorio sin instalar el comando:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "python",
      "args": ["-m", "app.mcp_server", "--lang", "es"],
      "cwd": "C:\\ruta\\a\\docket-osint"
    }
  }
}
```

Reiniciá Claude Desktop y buscá el icono de herramientas. El servidor debe
aparecer como **Docket OSINT**.

## Cursor

Creá `.cursor/mcp.json` en tu proyecto (o usá la configuración global):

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

Abrí **Settings → MCP** y confirmá que Docket esté conectado.

## VS Code

Agregá el servidor a `.vscode/mcp.json`:

```json
{
  "servers": {
    "Docket": {
      "type": "stdio",
      "command": "docket-mcp",
      "env": { "DOCKET_MCP_LANG": "es" }
    }
  }
}
```

## Windsurf

Agregá el servidor a `~/.codeium/windsurf/mcp_config.json`:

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

## Ejemplos de prompts

```
Usá Docket para investigar example.com. Empezá con detect_target, después ejecutá
DNS, RDAP, TLS y HTTP. Resumí los hallazgos, citá las fuentes y listá lo que
haya que verificar.
```

```
Revisá la seguridad del email de example.com: MX, SPF, DMARC y DKIM. Explicá
cada warning en lenguaje simple.
```

```
Tengo un nombre de usuario. Usá username_search y github_lookup, y listá solo
los perfiles con confianza alta. No adivines.
```

```
Investigá esta IP con ip_intelligence y host_intelligence. Explicá los puertos
pasivos y los CVEs, y decí qué no pudiste verificar.
```

```
Ejecutá investigate en modo full para example.org y producí un resumen
ejecutivo con los riesgos más importantes y la evidencia de cada uno.
```

## Herramientas

| Herramienta | Entrada | Notas |
|---|---|---|
| `detect_target` | `value` | Sin red. Devuelve el valor normalizado y el tipo. |
| `dns_lookup` | `domain` | A, AAAA, MX, NS, TXT, SOA, CNAME y CAA. |
| `whois_lookup` | `target` | RDAP de un dominio o IP. |
| `subdomain_scan` | `domain` | Lento: consulta varias fuentes públicas. |
| `typosquatting_scan` | `domain` | Resuelve muchas permutaciones; con `check_http=True` detecta clones. |
| `tls_certificate` | `host`, `port` | Puerto 443 por defecto. |
| `http_headers` | `url_or_domain` | Incluye robots.txt, sitemap.xml y score 0–100. |
| `wayback_history` | `url_or_domain` | Disponibilidad y CDX de Internet Archive. |
| `ip_intelligence` | `target` | Datos pasivos de Shodan InternetDB; no escanea. |
| `host_intelligence` | `target` | Vista consolidada del host; más pesada. |
| `email_security` | `email` | MX, SPF, DMARC, DKIM, Gravatar y typos. |
| `phone_intelligence` | `phone` | País, región, carrier, zona horaria y tipo de línea. |
| `file_intelligence` | `path` | Hashes, metadatos, strings, IOCs, PDF/Office/PE locales. |
| `pcap_intelligence` | `path` | Paquetes, talkers, DNS, HTTP y TLS SNI locales. |
| `crypto_intelligence` | `address` | Validación local Bitcoin/Ethereum; inestable/experimental; sin blockchain. |
| `darkweb_search` | `query` | No disponible a propósito: sin Tor, sin índices `.onion` y sin acceso a red. |
| `username_search` | `username` | Decenas de plataformas; lento por diseño. |
| `web_mentions` | `username` | APIs públicas y búsquedas en LinkedIn/X/Instagram/Reddit/redes. |
| `github_lookup` | `target` | Usuario o `owner/repo`. |
| `toolbox` | `action`, `input`, `mode` | Utilidades offline. |
| `google_dorks` | `target` | Genera URLs de búsqueda; no scrapea. |
| `investigate` | `target`, `mode` | Barrido paralelo: `fast` o `full`. |
| `list_modules` | — | Capacidades y tipos de objetivo aceptados. |

`darkweb_search` es la única herramienta desactivada: siempre devuelve
`module_unavailable` y nunca contacta Tor ni índices `.onion`.

Cada herramienta devuelve un objeto JSON con `ok`, `module`, `target`,
`target_type`, `status`, `duration_ms`, `data`, `sources`, `warnings` y
`errors`. Si falla, devuelve `ok: false` y un objeto `error` con un código
estable: `invalid_target`, `incompatible_target`, `unknown_module`, `module_unavailable`,
`timeout`, `module_error` o `config_error`.

## Configuración

El servidor MCP lee el mismo entorno que el dashboard. Las variables más útiles:

| Variable | Por defecto | Para qué |
|---|---|---|
| `DOCKET_MCP_LANG` | `en` | Idioma de instrucciones, herramientas y ayudas |
| `GITHUB_TOKEN` | vacío | Sube el límite de GitHub de 60 a 5.000 peticiones/hora |
| `DOCKET_HTTP_TIMEOUT` | `15` | Timeout por petición, en segundos |
| `DOCKET_MODULE_TIMEOUT` | `45` | Presupuesto por módulo |
| `DOCKET_MAX_RESPONSE_BYTES` | `1500000` | Tope de respuesta del cliente HTTP seguro |
| `DOCKET_LOG_LEVEL` | `INFO` | Nivel de logging |

`GITHUB_TOKEN` es opcional y nunca se incluye en los resultados de las
herramientas.

## Transporte HTTP

Para una red local o un cliente propio podés correr el servidor por HTTP:

```bash
docket-mcp --transport streamable-http --host 127.0.0.1 --port 8766
```

El valor por defecto es stdio porque es la opción más simple y segura. No
expongas el transporte HTTP a Internet sin un reverse proxy, autenticación y
TLS: las herramientas hacen peticiones salientes en tu nombre.

## Seguridad

- Cada herramienta reutiliza el cliente HTTP anti-SSRF del dashboard: bloquea
  redes privadas, loopback, link-local, metadata cloud y redirecciones hacia
  ellas; el DNS se fija a la IP resuelta.
- Los objetivos se validan antes de cualquier petición.
- Los secretos se redactan de resultados y logs.
- El servidor no envía telemetría.
- Usalo solo para investigación autorizada y legítima. Los resultados son
  evidencia para verificar, no conclusiones.

## Solución de problemas

| Síntoma | Solución |
|---|---|
| `docket-mcp: command not found` | `pipx ensurepath`, reiniciá el cliente o usá la ruta absoluta |
| `ModuleNotFoundError: mcp` | Instalá el extra: `pipx install "docket-osint[mcp]"` |
| Claude Desktop no muestra Docket | Validá el JSON, reiniciá la app y revisá los logs MCP |
| Una herramienta devuelve `timeout` | Subí `DOCKET_MODULE_TIMEOUT` o usá una herramienta más específica |
| GitHub devuelve `rate_limited` | Configurá `GITHUB_TOKEN` |
| Resultados vacíos o parciales | La fuente pública puede estar caída; revisá `warnings` y `errors` |
| Quiero la interfaz en español | `DOCKET_MCP_LANG=es` o `--lang es` |

## Desarrollo

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

La suite cubre validación de objetivos, adaptadores de módulos, timeouts,
objetivos incompatibles, el orquestador `investigate` y el handshake del
protocolo stdio en inglés y español.

