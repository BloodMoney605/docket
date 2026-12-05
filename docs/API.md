[English](API.en.md) · [Español](API.md)

# API HTTP

Base: `http://127.0.0.1:8765`. Todos los endpoints devuelven JSON salvo SSE y
exportaciones.

## Autenticación

- Modo loopback (por defecto): sin token.
- Modo remoto explícito (`DOCKET_ALLOW_REMOTE=1`): `Authorization: Bearer
  <DOCKET_API_TOKEN>` obligatorio en `/api/*`. El dashboard no incluye login; el
  acceso remoto está pensado para clientes API.

## Formato

Éxito:

```json
{ "ok": true, "...": "..." }
```

Error:

```json
{ "ok": false, "error": { "code": "validation_error", "message": "..." } }
```

Códigos HTTP: 400 validación/seguridad, 401 auth, 403 host/origen, 404 no
encontrado, 413 cuerpo grande, 429 límite, 500 interno, 502 fuente, 504 timeout.

## Endpoints

### `GET /api/health`

Estado, versión, cantidad de módulos, investigaciones activas, historial y si
GitHub está configurado.

### `GET /api/config`

Configuración pública. Nunca incluye tokens.

### `GET /api/modules`

Lista de módulos con nombre, etiqueta, descripción, tipos compatibles, timeout y
opciones.

### `GET /api/update`

Consulta la última release pública de GitHub (cacheada 6 h) y devuelve
`current`, `latest`, `update_available` y `url`. No instala nada.

### `GET /api/diagnostics`

Devuelve un texto copiable con versión, sistema, rutas, estado de la base y las
últimas líneas de `Docket.log`/`crash.log`. No incluye tokens.

### `POST /api/shutdown`

Detiene el servidor local. Solo acepta peticiones del mismo origen.

### `POST /api/detect`

```json
{ "target": "example.com" }
```

Devuelve el tipo detectado y los planes `fast`/`full`.

### `POST /api/forensics/upload?kind=file|pcap`

Copia un archivo local al directorio temporal de Docket para analizarlo con
File Intelligence o PCAP Intelligence. El dashboard lo usa desde el drop zone,
porque el navegador no puede enviar una ruta local directamente.

- `Content-Type: application/octet-stream`.
- `X-Docket-Filename` con el nombre URL-encoded.
- Cuerpo máximo: 200 MB. Para `kind=pcap` se exige extensión `.pcap` o
  `.pcapng`; PCAPng debe convertirse antes de analizarlo.
- Respuesta `201`: `{ "ok": true, "name", "path", "size", "kind" }`.
- El archivo queda bajo `DOCKET_DATA_DIR/uploads`, con nombre saneado y UUID.
  No se ejecuta. Las cargas de más de 24 h se eliminan al iniciar el servidor.

```bash
curl -X POST 'http://127.0.0.1:8765/api/forensics/upload?kind=file' \
  -H 'Content-Type: application/octet-stream' \
  -H 'X-Docket-Filename: muestra.txt' \
  --data-binary @muestra.txt
```

### `POST /api/investigations`

```json
{
  "target": "example.com",
  "mode": "full",
  "modules": ["dns"],
  "options": {},
  "target_type": "domain",
  "include_dorks": true
}
```

- `modules` y `target_type` son opcionales. Sin `modules` se usa el plan por
  tipo/modalidad. `target_type` permite ejecutar módulos manuales (por ejemplo
  `text` para la caja de herramientas).
- `include_dorks` (por defecto `true`) añade el módulo de dorks automáticos si
  el objetivo es compatible.
- Respuesta `202` con `id`, objetivo, tipo, modo, módulos y rechazados.

### `GET /api/investigations/{id}`

Investigación completa con módulos, fuentes, datos, advertencias y errores.
Incluye `previous_id` si hay una investigación anterior del mismo objetivo.

### `GET /api/investigations/{id}/compare`

Compara la investigación con la anterior y devuelve `changes` con `path`,
`kind`, `old` y `new`.

### `GET /api/investigations/{id}/print`

Vista HTML imprimible para guardar como PDF desde el navegador.

### `GET /api/investigations/{id}/export?format=json|md|csv`

Exporta la investigación en JSON, Markdown o CSV.

### `GET /api/modules`

Lista los módulos registrados. Cada entrada incluye `available`, `unstable` y
`unavailable_reason`; Dark Web aparece con `available: false` y Crypto con
`unstable: true`.

### `GET /api/investigations/{id}/graph?format=graphml|neo4j`

Exporta el grafo como GraphML o como JSON compatible con el importador de
Neo4j. Incluye nodos, relaciones, módulos de procedencia y país cuando existe.

### `GET /api/investigations/{id}/events` (SSE)

`text/event-stream` con eventos:

| Evento | Contenido |
|---|---|
| `investigation.started` | objetivo, tipo, modo, módulos |
| `module.started` | módulo, etiqueta, timeout |
| `module.finished` | módulo, estado, resultado completo |
| `investigation.cancel_requested` | mensaje |
| `investigation.finished` | estado, duración, estados por módulo |
| `investigation.error` | error global |
| `end` | fin del stream |

Cada evento incluye `id` (secuencia) para reconexión con `Last-Event-ID`.

### `POST /api/investigations/{id}/cancel`

Solicita cancelación cooperativa. Devuelve `cancelled: true` si seguía activa.

### `GET /api/investigations`

Filtros: `q`, `type`, `date_from`, `date_to`, `module`, `limit`, `offset`.
Devuelve `items`, `total`, `limit` y `offset`.

### `DELETE /api/investigations/{id}`

Elimina una investigación y sus resultados en cascada.

### `DELETE /api/investigations`

Vacía el historial.

### `GET /api/investigations/{id}/export?format=json|md`

Descarga con `Content-Disposition`. JSON incluye aplicación, fecha, esquema e
investigación. Markdown incluye resumen, fuentes, advertencias, errores y datos.

## Ejemplo con curl

```bash
curl -s http://127.0.0.1:8765/api/health
curl -s -X POST http://127.0.0.1:8765/api/investigations \
  -H 'Content-Type: application/json' \
  -d '{"target":"example.com","mode":"fast"}'
curl -N http://127.0.0.1:8765/api/investigations/1/events
```

## Seguridad

- `Host` debe ser loopback cuando no se habilitó acceso remoto. En modo
  contenedor sin token, también se exige `Host` loopback para impedir que un
  contenedor publicado por error quede abierto a la red.
- `Origin`, si existe, debe coincidir con `Host` en POST/DELETE.
- Cuerpo JSON máximo 1,5 MB; descargas forenses por `/api/forensics/upload`
  máximo 200 MB y `Content-Type: application/octet-stream`.
- Sin CORS abierto; sin cookies de sesión.
- Las exportaciones no incluyen secretos.
