[English](RELEASE_NOTES_2.0.0.md) · [Español](RELEASE_NOTES_2.0.0.es.md)

# Docket 2.0.0 — OSINT local, iluminado

Docket es el nombre definitivo del proyecto: 21 módulos (20 utilizables), un dashboard local,
un paquete de Python autocontenido, una imagen de Docker y un servidor MCP para
agentes de IA.

## Destacados

- **Servidor MCP con 23 herramientas.** Claude Desktop, Cursor, VS Code,
  Windsurf y cualquier cliente MCP pueden usar DNS, RDAP, subdominios, TLS, HTTP,
  Wayback, inteligencia de IP, seguridad de email, usuarios, GitHub, la caja de
  herramientas y el orquestador `investigate`. `darkweb_search` sólo informa que
  Dark Web no está disponible. Stdio local, sin claves API.
- **Identidad definitiva.** Docket es el nombre del proyecto. Logo, dashboard, README
  en inglés y español, GIF de demo y social preview nuevos.
- **Paquete autocontenido.** `pipx install docket-osint` instala el dashboard, el
  comando `Docket` y el comando `docket-mcp`. El frontend ahora vive dentro del
  paquete de Python, así que el wheel funciona fuera del repositorio.
- **Docker.** `docker compose up --build` inicia el dashboard con un volumen
  persistente. El puerto se publica solo en `127.0.0.1`.
- **Modo contenedor.** `DOCKET_CONTAINER=1` permite `0.0.0.0` dentro de un
  contenedor aislado sin debilitar el loopback por defecto en el host.
- **UI bilingüe.** Español por defecto; el botón de la barra lateral cambia a
  inglés y se recuerda en `localStorage`.
- **MCP bilingüe.** `DOCKET_MCP_LANG=es` o `--lang es` cambian instrucciones,
  descripciones de herramientas y ayudas de error.
- **242 pruebas offline**, incluyendo el handshake del protocolo MCP, validación
  de objetivos, timeouts, el orquestador y los dos idiomas.
- **CI para el extra MCP.** Un job dedicado instala `.[mcp]` y ejecuta la suite
  MCP en cada push.
- **Estado explícito de módulos.** Dark Web Search queda visible pero no es
  utilizable: nunca usa Tor, índices `.onion` ni red. Crypto Intelligence se
  marca como inestable/experimental.

## Instalación

```bash
# Dashboard
pipx install docket-osint
Docket

# Dashboard + servidor MCP
pipx install "docket-osint[mcp]"
docket-mcp --version
```

Docker:

```bash
docker compose up --build
# http://127.0.0.1:8765
```

Windows: descargá `Docket.exe` desde los assets del release.

## Cambios incompatibles

- El proyecto y el paquete ahora son **Docket** / **docket-osint**.
- El comando es `Docket` (antes `docket`); el comando MCP es `docket-mcp`.
- Las variables de entorno usan el prefijo `DOCKET_*`.
- El directorio de datos y la base son `docket` / `docket.db`.
- No hay migración automática desde el directorio `docket` de un día de vida. Si
  querés reutilizar una base vieja, definí `DOCKET_DATA_DIR` y `DOCKET_DB_PATH`.

## Assets y checksums

| Archivo | SHA-256 |
|---|---|
| `docket_osint-2.0.0-py3-none-any.whl` | `0FB9EB3BF3421F59DEE21726B5078B7D9A797DF0CB32F81413694810B71CBEB5` |
| `docket_osint-2.0.0.tar.gz` | `9C8857D45ECB99E3136218C2FB684AC663437BB32F5F7F1E21B7AA00F8FB1013` |
| `Docket.exe` | `9F0FFED4DC1F2243F43575C7460CA8F74A45AB7B1AA106D9AD143C62FF9D06E7` |
| `Docket-2.0.0-win64.zip` | `CC236ADCA1CB5D6DBDDFD9FD2D281B1B71EDB9090E8F7E3ECD5B56F0260930A8` |

## Problemas conocidos

- La UI es español-first; el inglés se activa con un clic. Las descripciones y
  salidas del MCP están en el idioma elegido.
- El binario de Windows no está firmado. SmartScreen puede avisar la primera vez;
  usá `pipx` o Docker si preferís.
- La inteligencia de IP es pasiva (Shodan InternetDB); no hay escaneo activo de
  puertos.
- Fuentes públicas como crt.sh y Wayback Machine pueden tardar o rate-limitar.
  Los resultados son parciales e incluyen warnings cuando pasa.
- Las fichas del módulo Países se muestran en su idioma original.

## Seguridad

Docket escucha en loopback por defecto, bloquea redes privadas y metadata cloud,
fija DNS, valida cada objetivo y mantiene los secretos fuera de logs e historial.
Usalo solo para investigación autorizada y legítima. Ver
[SECURITY.md](../SECURITY.md).

## Gracias

Gracias a quienes probaron las primeras builds de Docket y reportaron bugs de
parsers y timeouts. Este release es para ustedes.
