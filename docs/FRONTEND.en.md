[English](FRONTEND.en.md) · [Español](FRONTEND.md)

# Frontend

Dashboard in HTML, CSS and JavaScript with no build step or CDN. It is served
from `app/frontend/` through the local API.

## Views

- **Automatic investigation:** search, fast/full mode, **Dorks** checkbox
  (enabled by default), live progress, cancellation and result cards.
- **Modules:** per-module form, individual execution and results.
- **History:** search, filters by type/date/module, detail, export and delete.
- **Settings:** runtime values and token status (no secrets).
- **Language:** Spanish by default; the sidebar toggle switches to English. The
  choice is stored in `localStorage` (`Docket.lang`) and applied to static text,
  dynamic views, dates, numbers and the `<html lang>` attribute.
- **Optional background:** an easter egg layer behind the interface, disabled by
  default. In 2.0.0 there is no visible sidebar button; the code is isolated and
  never captures clicks or receives investigation data.

## Links

Result links behave as normal anchors and open in another tab. There is no click
interceptor and no internal link analysis button.

## Real time

`/static/api.js` opens an `EventSource` against
`/api/investigations/{id}/events`. The server wraps each event in
`{seq, type, payload}`; the client unwraps `payload` before handing it to
`app.js`, which updates each step and appends cards on `module.finished`. If SSE
fails, it polls every 1.5 s and stops on a terminal state. HTTP calls have
timeouts (15–30 s; 120 s by default) and show an error if the server does not
respond.

## Internationalization

`static/i18n.js` keeps Spanish as the source language and applies English by
translating text nodes and attributes after each render. The language selector
shows Spain and United Kingdom flags next to `ES / EN` and highlights the active
language. It skips code blocks, profile cards and country source cards, so
technical data is never altered.
Patterns cover dynamic strings such as "8 modules · 0 errors", dates, durations
and history summaries. The language toggle reloads the page with the saved
preference.

## Drag and drop and graph

File Intelligence and PCAP Intelligence show a drop zone for files from the
computer. The browser cannot expose local paths, so the file is temporarily
copied to the local server (`DOCKET_DATA_DIR/uploads`, max 200 MB) and analyzed
there; it is never executed. The manual path field remains available.

Every graph node links to the discovered entity. Domain nodes open the most
specific URL observed for that host, not the bare domain. Technical source URLs
are not graphed as entities: they are listed separately under **Evidence
sources**. The diagram includes every entity and the table supports search,
filters by type/module/country/state, pinning and GraphML/Neo4j export. Country
is shown when the profile declares it and profile-card names/avatars link to the
original profile. Dark Web is shown as **Not usable** and Crypto as
**Unstable**; both states are also visible in the sidebar. Username
Intelligence sources include only confirmed profiles; uncertain profiles are
marked for verification and not-found profiles are not linked.

## Security

- Strict CSP: `default-src 'self'`, `script-src 'self'`, `style-src 'self'`,
  `frame-ancestors 'none'`. `img-src` and `connect-src` allow only the hosts used
  by module avatars and the optional background (Wikimedia Commons, Gravatar,
  GitHub, Instagram, Minecraft and Roblox CDNs).
- Every external data value is escaped with `esc()` before entering HTML.
- URLs are validated with `new URL` and only `http`/`https` are linked.
- The background does not use `innerHTML`, does not capture clicks and receives
  no target data.
- No `innerHTML` with unescaped data; templates use escaped values and links go
  through `safeUrl`.
- The copy button uses the Clipboard API with a fallback.

## Files

- `index.html`: dashboard structure and the language toggle.
- `static/styles.css`: dark/light theme, layout and components.
- `static/api.js`: HTTP and SSE client.
- `static/render.js`: escaping utilities and per-module renderers.
- `static/app.js`: navigation, forms, state machine, history and settings.
- `static/i18n.js`: Spanish/English dictionary and DOM translation layer.
- `static/background.js`: optional background pool, rotation and control.
- `static/favicon.svg`: icon.

No npm, bundler or compilation is required.
