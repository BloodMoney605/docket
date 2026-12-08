[English](CHANGELOG.en.md) · [Español](CHANGELOG.md)

# Changelog

## [2.0.1] - 2026-12-08

### Publicación y distribución

- Docket se publica en PyPI como `docket-osint`.
- Binarios de Linux y macOS en los releases, además del ZIP portable de Windows.
- CI estable en macOS Intel; los binarios ya no se versionan en el repo.
- Metadatos de PyPI, links del repositorio y documentación de instalación corregidos.

## [2.0.0] - 2026-11-29

### Relanzamiento como Docket

- Nuevo nombre, logo, dashboard, README en inglés y español, GIF de demo y
  social preview.
- Paquete `docket-osint` autocontenido: el frontend vive dentro de `app/` y el
  wheel instala el dashboard, `docket` y `docket-mcp`.
- Dockerfile, `docker-compose.yml` y modo contenedor (`DOCKET_CONTAINER=1`) con
  el puerto publicado solo en `127.0.0.1`.
- UI bilingüe: español por defecto e inglés con un clic; fechas, números,
  estados y errores comunes siguen el idioma elegido.
- MCP bilingüe: `DOCKET_MCP_LANG=es` o `--lang es` para instrucciones,
  descripciones de herramientas y ayudas de error en español.

### MCP

- Servidor MCP con 23 herramientas: `detect_target`, `dns_lookup`,
  `whois_lookup`, `subdomain_scan`, `typosquatting_scan`, `tls_certificate`,
  `http_headers`, `wayback_history`, `ip_intelligence`, `host_intelligence`,
  `email_security`, `phone_intelligence`, `file_intelligence`,
  `pcap_intelligence`, `crypto_intelligence`, `username_search`, `web_mentions`,
  `github_lookup`, `toolbox`, `google_dorks`, `darkweb_search`, `investigate` y
  `list_modules`. `darkweb_search` sólo informa que Dark Web no está disponible.
- **Estado de módulos visible:** Dark Web aparece como no utilizable y Crypto
  como inestable, tanto en el dashboard como en la API y en MCP.
- Transporte stdio por defecto; `sse` y `streamable-http` opcionales.
- Pruebas del protocolo, validación de objetivos, timeouts y orquestador.

### Cambios incompatibles

- Variables de entorno con prefijo `DOCKET_*`.
- Comando `docket` (antes `docket`); comando MCP `docket-mcp`.
- Directorio de datos `docket` y base `docket.db`.

## [1.1.4] - 2026-11-28

### Módulos

- DNS, RDAP, subdominios, TLS, HTTP, Wayback, IP Intelligence, Host
  Intelligence, Email Intelligence, Username Intelligence, GitHub, Países,
  Caja de herramientas y Google Dorks.
- **Email Intelligence:** MX, SPF, DMARC, DKIM, Gravatar, calificación 0-100 y
  enlaces externos a Epieos, HIBP, Google y Bing.
- **Username Intelligence:** 48 plataformas. APIs públicas para GitHub, GitLab,
  Codeforces, Docker Hub, Keybase, Mastodon, Hacker News, Codeberg, DEV,
  Hugging Face, Vimeo, Instagram, Minecraft y Roblox. LinkedIn, Patreon,
  Cafecito y OnlyFans quedan como verificación manual cuando el sitio bloquea.
- **Países:** directorio desplegable por país. Argentina, Chile, Uruguay, Brasil,
  España y México con documento de identidad primero y otras fuentes debajo.

### Aplicación

- Dashboard local con SSE, historial SQLite, exportación JSON/Markdown/CSV y
  vista imprimible para PDF.
- Búsqueda global en historial, tema claro/oscuro, comparación con la
  investigación anterior, auto-actualización y diagnóstico de fallos.
- Instancia única, botón **Detener Docket** y bandeja del sistema en Windows.
- Ejecutables para Windows, Linux y macOS; sin dependencias externas
  obligatorias ni claves API.
