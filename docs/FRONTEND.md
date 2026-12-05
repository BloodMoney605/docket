[English](FRONTEND.en.md) · [Español](FRONTEND.md)

# Frontend

Dashboard en HTML, CSS y JavaScript sin build ni CDN. Se sirve desde
`app/frontend/` a través de la API local.

## Vistas

- **Investigación automática:** buscador, modalidad rápida/completa, checkbox
  **Dorks** (activo por defecto), progreso en vivo, cancelación y tarjetas de
  resultados.
- **Módulos:** formulario por módulo, ejecución individual y resultados.
- **Historial:** búsqueda, filtros por tipo/fecha/módulo, detalle, exportación y
  borrado.
- **Configuración:** valores de ejecución y estado del token (sin secretos).
- **Idioma:** español por defecto; el botón de la barra lateral cambia a inglés.
  La elección se guarda en `localStorage` (`Docket.lang`) y se aplica al texto
  estático, a las vistas dinámicas, a fechas, números y al atributo
  `<html lang>`.
- **Fondo opcional:** capa de easter egg detrás de la interfaz, desactivada por
  defecto. En 2.0.0 no hay un botón visible en la barra lateral; el código queda
  aislado y nunca captura clics ni recibe datos de la investigación.

## Enlaces

Los enlaces de resultados se comportan como anchors normales y abren en otra
pestaña. No hay interceptor de clics ni botón de análisis de enlaces.

## Tiempo real

`/static/api.js` abre un `EventSource` contra
`/api/investigations/{id}/events`. El servidor envuelve cada evento en
`{seq, type, payload}`; el cliente desenvuelve `payload` antes de entregarlo a
`app.js`, que actualiza el estado de cada paso y añade las tarjetas al recibir
`module.finished`. Si SSE falla, activa polling cada 1,5 s y detiene al llegar a
un estado terminal. Las llamadas HTTP tienen timeout (15–30 s; 120 s por
defecto) y muestran un error si el servidor no responde.

## Internacionalización

`static/i18n.js` mantiene el español como idioma fuente y aplica inglés
traduciendo nodos de texto y atributos después de cada render. El selector de
idioma muestra las banderas de España y Reino Unido junto a `ES / EN`, y resalta
el idioma activo. Se saltea bloques de código, tarjetas de perfil y las fichas de
fuentes de Países, así que nunca altera datos técnicos. Los patrones cubren cadenas dinámicas como
"8 módulos · 0 con error", fechas, duraciones y resúmenes del historial. El botón
de idioma recarga la página con la preferencia guardada.

## Drag and drop y grafo

File Intelligence y PCAP Intelligence muestran una zona para arrastrar archivos
desde la PC. El navegador no puede revelar rutas locales, así que el archivo se
copia temporalmente al servidor local (`DOCKET_DATA_DIR/uploads`, máximo 200 MB)
y se analiza ahí; nunca se ejecuta. La ruta manual sigue disponible.

Cada nodo del grafo es un enlace a la entidad encontrada. Los nodos de dominio
abren la URL más específica observada para ese host, no el dominio pelado. Las
URLs técnicas de las fuentes no se grafican como entidades: aparecen separadas
en **Fuentes de evidencia**. El diagrama incluye todas las entidades y la tabla
permite buscar, filtrar por tipo/módulo/país/estado, fijar nodos y exportar a
GraphML o Neo4j. El país se muestra cuando el perfil lo declara y los
nombres/avatares de las tarjetas enlazan al perfil original. Dark Web aparece
como **No utilizable** y Crypto como **Inestable**; ambos estados se muestran
también en el menú lateral. Las fuentes de Username Intelligence incluyen sólo
perfiles confirmados; los inciertos se marcan para verificación y los no
encontrados no se enlazan.

## Seguridad

- CSP estricta: `default-src 'self'`, `script-src 'self'`, `style-src 'self'`,
  `frame-ancestors 'none'`. `img-src` y `connect-src` permiten únicamente los
  hosts usados por avatares de módulos y el fondo opcional (Wikimedia Commons,
  Gravatar, GitHub, Instagram, Minecraft y CDNs de Roblox).
- Todo dato de fuentes externas se escapa con `esc()` antes de entrar en HTML.
- Las URLs se validan con `new URL` y solo se enlazan `http`/`https`.
- El fondo no usa `innerHTML`, no captura clics y no recibe datos del objetivo.
- No hay `innerHTML` con datos sin escapar; las plantillas usan valores
  escapados y los enlaces pasan por `safeUrl`.
- El botón de copiar usa la Clipboard API con fallback.

## Archivos

- `index.html`: estructura del dashboard.
- `static/styles.css`: tema oscuro, layout y componentes.
- `static/api.js`: cliente HTTP y SSE.
- `static/render.js`: utilidades de escape y renderizadores por módulo.
- `static/app.js`: navegación, formularios, máquina de estados, historial y
  configuración.
- `static/i18n.js`: diccionario español/inglés y capa de traducción del DOM.
- `static/background.js`: pool opcional, rotación y control de fondo.
- `static/favicon.svg`: icono.

No se requiere npm, bundler ni compilación.
