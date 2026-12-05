[English](API.en.md) · [Español](API.md)

# HTTP API

Base: `http://127.0.0.1:8765`. All endpoints return JSON except SSE and exports.

## Authentication

- Loopback mode (default): no token.
- Explicit remote mode (`DOCKET_ALLOW_REMOTE=1`): `Authorization: Bearer
  <DOCKET_API_TOKEN>` is required on `/api/*`. The dashboard has no login; remote
  access is intended for API clients.

## Format

Success:

```json
{ "ok": true, "...": "..." }
```

Error:

```json
{ "ok": false, "error": { "code": "validation_error", "message": "..." } }
```

HTTP codes: 400 validation/security, 401 auth, 403 host/origin, 404 not found,
413 body too large, 429 limit, 500 internal, 502 upstream, 504 timeout.

## Endpoints

### `GET /api/health`

Status, version, module count, active investigations, history and whether
GitHub is configured.

### `GET /api/config`

Public configuration. It never includes tokens.

### `GET /api/modules`

Modules with name, label, description, supported target types, timeout and
options.

### `GET /api/update`

Queries the latest public GitHub release (cached for 6 h) and returns `current`,
`latest`, `update_available` and `url`. It installs nothing.

### `GET /api/diagnostics`

Returns copyable text with version, system, paths, database status and the last
lines of `Docket.log`/`crash.log`. It does not include tokens.

### `POST /api/shutdown`

Stops the local server. Only accepts same-origin requests.

### `POST /api/detect`

```json
{ "target": "example.com" }
```

Returns the detected type and the `fast`/`full` plans.

### `POST /api/forensics/upload?kind=file|pcap`

Copies a local file into Docket's temporary directory for File Intelligence or
PCAP Intelligence. The dashboard uses it from the drop zone because the browser
cannot send a local path directly.

- `Content-Type: application/octet-stream`.
- `X-Docket-Filename` with the URL-encoded filename.
- Maximum body: 200 MB. For `kind=pcap`, the filename must end in `.pcap` or
  `.pcapng`; PCAPng must be converted before analysis.
- `201` response: `{ "ok": true, "name", "path", "size", "kind" }`.
- The file is stored under `DOCKET_DATA_DIR/uploads` with a sanitized name and
  UUID. It is never executed. Uploads older than 24 h are removed at startup.

```bash
curl -X POST 'http://127.0.0.1:8765/api/forensics/upload?kind=file' \
  -H 'Content-Type: application/octet-stream' \
  -H 'X-Docket-Filename: sample.txt' \
  --data-binary @sample.txt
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

- `modules` and `target_type` are optional. Without `modules` the plan for the
  type/mode is used. `target_type` allows manual modules (for example `text`
  for the toolbox).
- `include_dorks` (default `true`) adds the automatic dorks module when the
  target is compatible.
- `202` response with `id`, target, type, mode, modules and rejected modules.

### `GET /api/investigations/{id}`

Full investigation with modules, sources, data, warnings and errors. It includes
`previous_id` when there is a previous investigation for the same target.

### `GET /api/investigations/{id}/compare`

Compares the investigation with the previous one and returns `changes` with
`path`, `kind`, `old` and `new`.

### `GET /api/investigations/{id}/print`

Printable HTML view to save as PDF from the browser.

### `GET /api/investigations/{id}/export?format=json|md|csv`

Exports the investigation as JSON, Markdown or CSV.

### `GET /api/modules`

Lists registered modules. Each entry includes `available`, `unstable` and
`unavailable_reason`; Dark Web appears with `available: false` and Crypto with
`unstable: true`.

### `GET /api/investigations/{id}/graph?format=graphml|neo4j`

Exports the graph as GraphML or as JSON compatible with the Neo4j importer. It
includes nodes, relationships, provenance modules and country when available.

### `GET /api/investigations/{id}/events` (SSE)

`text/event-stream` with events:

| Event | Content |
|---|---|
| `investigation.started` | target, type, mode, modules |
| `module.started` | module, label, timeout |
| `module.finished` | module, status, full result |
| `investigation.cancel_requested` | message |
| `investigation.finished` | status, duration, per-module statuses |
| `investigation.error` | global error |
| `end` | end of stream |

Each event includes `id` (sequence) for reconnection with `Last-Event-ID`.

### `POST /api/investigations/{id}/cancel`

Requests cooperative cancellation. Returns `cancelled: true` if it was still
active.

### `GET /api/investigations`

Filters: `q`, `type`, `date_from`, `date_to`, `module`, `limit`, `offset`.
Returns `items`, `total`, `limit` and `offset`.

### `DELETE /api/investigations/{id}`

Deletes an investigation and its results with cascading deletes.

### `DELETE /api/investigations`

Clears the history.

### `GET /api/investigations/{id}/export?format=json|md`

Downloads with `Content-Disposition`. JSON includes application, date, schema
and investigation. Markdown includes summary, sources, warnings, errors and
data.

## curl example

```bash
curl -s http://127.0.0.1:8765/api/health
curl -s -X POST http://127.0.0.1:8765/api/investigations \
  -H 'Content-Type: application/json' \
  -d '{"target":"example.com","mode":"fast"}'
curl -N http://127.0.0.1:8765/api/investigations/1/events
```

## Security

- `Host` must be loopback when remote access is not enabled. In container mode
  without a token, a loopback `Host` is also required so a container published
  by mistake is not open to the network.
- `Origin`, when present, must match `Host` on POST/DELETE.
- JSON body maximum 1.5 MB; forensic uploads through `/api/forensics/upload`
  are capped at 200 MB with `Content-Type: application/octet-stream`.
- No open CORS; no session cookies.
- Exports do not include secrets.
