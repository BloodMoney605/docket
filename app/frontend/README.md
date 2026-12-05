[English](#english) · [Español](#español)

# English

Dashboard implemented in HTML, CSS and JavaScript with no build step or CDN.

- `index.html`: structure, views and language toggle.
- `static/styles.css`: dark/light theme and components.
- `static/app.js`: navigation, forms, SSE, history and settings.
- `static/api.js`: API and EventSource client.
- `static/render.js`: escaping and per-module renderers.
- `static/i18n.js`: Spanish/English dictionary and DOM translation layer.
- `static/background.js`: optional background, disabled by default.
- `static/favicon.svg`: icon.

Spanish is the source language. The sidebar toggle switches to English; the
choice is stored in `localStorage` as `Docket.lang`.

Details: [`../../docs/FRONTEND.en.md`](../../docs/FRONTEND.en.md).

# Español

Dashboard implementado en HTML, CSS y JavaScript sin build ni CDN.

- `index.html`: estructura, vistas y botón de idioma.
- `static/styles.css`: tema oscuro/claro y componentes.
- `static/app.js`: navegación, formularios, SSE, historial y configuración.
- `static/api.js`: cliente de API y EventSource.
- `static/render.js`: escape y renderizadores por módulo.
- `static/i18n.js`: diccionario español/inglés y capa de traducción del DOM.
- `static/background.js`: fondo opcional, desactivado por defecto.
- `static/favicon.svg`: icono.

El español es el idioma fuente. El botón de la barra lateral cambia a inglés; la
elección se guarda en `localStorage` como `Docket.lang`.

Detalles: [`../../docs/FRONTEND.md`](../../docs/FRONTEND.md).
