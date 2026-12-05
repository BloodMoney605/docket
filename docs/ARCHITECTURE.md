[English](ARCHITECTURE.en.md) · [Español](ARCHITECTURE.md)

# Arquitectura

## Capas

```text
app/frontend/        Dashboard HTML/CSS/JS sin build
app/api/             Servidor HTTP, JSON, SSE y estáticos
app/exporters/       JSON, Markdown y CSV
app/modules/         21 módulos OSINT registrados (20 utilizables)
app/engine/          Registro, planificación, ejecución, eventos
app/database/        Esquema y repositorio SQLite
app/security/        Validación, objetivos, HTTP seguro/SSRF, TLS
app/core/            Configuración, rutas, logging, errores, resultados, DoH
app/mcp_server.py    Servidor MCP para agentes de IA
```

Las dependencias apuntan hacia abajo. Un módulo conoce el contexto y el
resultado; no conoce la API ni la interfaz. El motor no conoce detalles de cada
fuente.

## Ciclo de una investigación

1. La API recibe un objetivo y, si se indica, un tipo explícito.
2. `security.targets` normaliza y clasifica (dominio, IP, email, URL, usuario,
   repositorio o texto).
3. `engine.planner` arma la lista de módulos según tipo y modalidad. Si
   `include_dorks` está activo y el tipo es compatible, añade `dorks` al final.
4. `database.Repository` crea la investigación y las filas `queued`.
5. `InvestigationEngine` lanza un hilo coordinador y un hilo por módulo,
   limitado por semáforo (`DOCKET_MAX_WORKERS`).
6. Cada módulo recibe `ModuleContext` con objetivo, opciones, cliente HTTP,
   evento de cancelación y deadline.
7. El resultado se valida con el esquema común, se guarda en SQLite y se publica
   en el bus de eventos.
8. La API sirve el bus por SSE; el frontend actualiza pasos y tarjetas.
9. Al finalizar, la investigación queda `completed`, `partial`, `failed` o
   `cancelled`.

## Estados

- Investigación: `queued`, `running`, `completed`, `partial`, `failed`, `cancelled`.
- Módulo: `queued`, `running`, `ok`, `partial`, `error`, `cancelled`.

`partial` significa que al menos un módulo falló y otro produjo resultado.
`failed` significa que todos fallaron.

## Concurrencia, timeout y cancelación

- Semáforo con `DOCKET_MAX_WORKERS`.
- Timeout por módulo (`DOCKET_MODULE_TIMEOUT` o el `ModuleSpec`).
- Timeout por petición (`DOCKET_HTTP_TIMEOUT`).
- Reintentos con backoff exponencial y jitter para GET/HEAD; se respeta
  `Retry-After` hasta 10 segundos.
- Limitador por host (`DOCKET_RATE_LIMIT_PER_SECOND`).
- Cancelación cooperativa: el coordinador finaliza los módulos pendientes y los
  que están en vuelo se descartan al terminar. Los resultados ya completados se
  conservan. Un socket bloqueado no se puede matar desde Python; el timeout
  acota la espera.

## Eventos y SSE

`engine/events.py` mantiene un canal por investigación con:

- backlog de hasta 1000 eventos con secuencia;
- suscriptores `queue.Queue`;
- cierre con centinela;
- snapshot para diagnóstico.

La API expone `GET /api/investigations/{id}/events` con `text/event-stream` y
chunked transfer. Cada evento tiene `id`, `event` y `data` JSON. El frontend
deduplica por módulo y, si SSE falla, consulta el estado cada 1,5 s.

## Resultado común

```json
{
  "schema_version": 1,
  "module": "dns",
  "target": "example.com",
  "target_type": "domain",
  "status": "ok",
  "started_at": "2026-01-01T00:00:00+00:00",
  "finished_at": "2026-01-01T00:00:01+00:00",
  "duration_ms": 1000,
  "sources": [{"name": "Cloudflare DoH", "url": "...", "retrieved_at": "..."}],
  "data": {},
  "warnings": [],
  "errors": []
}
```

Ningún consumidor necesita lógica específica por módulo para guardar, listar o
exportar.

## Base de datos

- `investigations`: objetivo, tipo, modalidad, estado, fechas, duración y error.
- `module_results`: una fila por módulo, con JSON para fuentes, datos,
  advertencias y errores.
- `PRAGMA journal_mode=WAL`, claves foráneas y borrado en cascada.
- Migraciones por `PRAGMA user_version`.
- Consultas parametrizadas y escape de `LIKE`.

## Seguridad de red

`security/net.py` es el único punto de salida HTTP:

- Normaliza la URL y exige `http`/`https`.
- Resuelve el host; si el resolver del sistema falla, usa DNS-over-HTTPS.
- Rechaza IPs privadas, loopback, link-local, multicast, reservadas o de
  metadata cloud.
- Fija la IP resuelta en la conexión (anti DNS rebinding).
- Revalida cada redirección y elimina cabeceras sensibles al cambiar de host.
- Limita redirecciones, tiempo y tamaño; descomprime con tope.
- Reintenta solo operaciones idempotentes.

`security/tlsprobe.py` usa la misma resolución pública y fija la IP para
inspeccionar certificados.

## API y frontend

- La API valida `Host` en loopback (anti DNS rebinding) y `Origin` en
  POST/DELETE.
- Sirve estáticos solo desde `app/frontend/`, sin traversal.
- Aplica CSP, `X-Content-Type-Options`, `X-Frame-Options` y
  `Referrer-Policy`.
- El frontend usa `esc()` para todo dato externo, `safeUrl()` para enlaces y no
  carga recursos de terceros.

## Rutas y compatibilidad

`core/paths.py` calcula el directorio de datos según el sistema operativo y
permite `DOCKET_DATA_DIR`. En modo fuente, la raíz es el repositorio; en el
ejecutable PyInstaller, `app_root()` apunta a la carpeta del `.exe` (para `.env`)
y `resource_root()` a `_MEIPASS` (para el frontend empaquetado). La base se crea
en el primer arranque.

## Nombre y branding

`app/core/branding.py` centraliza nombre, slug, versión y User-Agent. El proyecto
se llama Docket; cambiarlo allí actualiza el programa.
