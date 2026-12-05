[English](MODULES.en.md) · [Español](MODULES.md)

# Módulos

Todos los módulos comparten el contrato `run(ctx) -> ModuleResult` y se
registran con `@register_module`. El buscador central y la vista individual usan
el mismo registro.

| Módulo | Tipos | Estado | Fuentes |
|---|---|---|---|
| `dns` | dominio | Implementado | Cloudflare DoH, Google DoH |
| `rdap` | dominio, IP | Implementado | rdap.org, IANA bootstrap |
| `subdomains` | dominio | Implementado | crt.sh, DoH |
| `tls` | dominio, URL | Implementado | conexión TLS directa validada |
| `http` | dominio, URL | Implementado | URL objetivo, robots.txt, sitemap.xml |
| `wayback` | dominio, URL | Implementado | Internet Archive |
| `ip_intel` | dominio, IP | Implementado | ip-api, ipinfo, RDAP, Shodan InternetDB, DoH PTR |
| `email` | email | Implementado | DoH, Gravatar (avatar y perfil) |
| `phone` | teléfono | Implementado | libphonenumber |
| `file_intel` | archivo | Implementado | parser local propio |
| `pcap_intel` | pcap | Implementado | parser PCAP local propio |
| `crypto` | crypto | Implementado (inestable) | validación Base58Check/Bech32/Ethereum |
| `darkweb` | texto | No utilizable | visible sólo como referencia; sin Tor, sin índices .onion y sin red |
| `username` | usuario | Implementado | 48 sitios con reglas por sitio (Instagram, Minecraft y Roblox vía API) |
| `mentions` | usuario | Implementado | APIs públicas de GitHub/GitLab/HN/Stack Overflow/Mastodon + búsquedas por red |
| `github` | usuario, repo | Implementado | API pública de GitHub |
| `toolbox` | texto | Implementado | local + OUI/MAC API opcional |
| `dorks` | dominio, URL, email, teléfono, usuario, repo, texto | Implementado | enlaces a buscadores |
| `paises` | texto | En desarrollo | directorio de fuentes OSINT por país |

## DNS

Registros A, AAAA, MX, NS, TXT, SOA, CNAME y CAA. Consulta DoH con fallback
Cloudflare → Google y conserva TTL. NXDOMAIN es una advertencia, no un fallo.
Devuelve `partial` si una consulta falla y otras responden.

## RDAP

Dominios e IPs. Registrador, fechas, estados, nameservers, entidades, contacto
de abuso, DNSSEC y bloque de red. Si `rdap.org` falla o devuelve HTML, intenta el
bootstrap de IANA y el endpoint del registro.

## Subdominios

Certificate Transparency (`crt.sh`), con respaldo en CertSpotter y HackerTarget,
un diccionario de nombres habituales, resolución A vía DoH, deduplicación y
asociación de IPs. Si una fuente falla, se usan las demás y el resultado se
marca parcial. Un objetivo
`www.dominio.com` o `www2.dominio.com` se enumera como `dominio.com`; se informa
la normalización y se filtran correos/valores no hospedables de crt.sh.

## Typosquatting y phishing

Genera hasta 160 permutaciones del dominio (omisión, repetición, transposición,
teclas cercanas, homóglifos numéricos, guiones, prefijos/sufijos y TLD), resuelve
por DoH y, opcionalmente, analiza la página pública. Detecta formularios con
contraseña, marca en el título, títulos similares y acciones de formulario hacia
otro dominio. Es defensivo: no clona páginas, no crea evil twins y nunca envía
formularios ni credenciales.

## TLS

Conexión al host/puerto con validación de destino público y fijación de IP.
Devuelve sujeto, emisor, validez, días restantes, SAN, versión TLS, cifrado,
serial y fingerprint SHA-256. Si la cadena no valida, reintenta sin verificar
solo para mostrar el certificado y lo marca como no verificado.

## HTTP

Estado, redirecciones, cabeceras, cookies y flags, tecnologías, formularios,
robots.txt, sitemap.xml y score de 0 a 100. El score pondera: HTTPS 10, HSTS 20,
CSP 25, X-Frame-Options 15, X-Content-Type-Options 15 y Referrer-Policy 15. La
respuesta incluye el desglose de cada control.

## Wayback

Disponibilidad más CDX. Devuelve primera/última captura, total, capturas
recientes y enlaces a `web.archive.org`. Si CDX falla pero la API de
disponibilidad responde, el resultado es parcial.

## IP Intelligence

Geolocalización y ASN/ISP (ip-api con fallback ipinfo), reverse DNS por DoH,
bloque RDAP y puertos/hostnames/CVEs de Shodan InternetDB. No realiza escaneos
activos. Las IPs privadas se informan como sin datos públicos.

## Host Intelligence

Vista consolidada por host: resolución A/AAAA, PTR, ASN/ISP, país, RDAP,
puertos y CVEs publicados por Shodan InternetDB, CDN y postura HTTP
(HTTPS/cabeceras). No hace escaneo de puertos; los puertos son datos pasivos de
Shodan. La consulta HTTP es una petición normal al sitio.

## Email

MX, SPF, DMARC, selectores DKIM comunes o uno indicado, Gravatar, dominios
desechables, sugerencias de typos y direcciones del dominio. No envía correos ni
comprueba buzones.

Cuando el email tiene avatar o perfil público en Gravatar, la tarjeta muestra la
foto, el nombre visible, usuario, biografía, ubicación, puesto, empresa, cuentas
verificadas y enlaces públicos. Si solo existe el avatar, se muestra igualmente.

La calificación `security_score` (0-100, grados A-E) resume MX, SPF (con
`-all`/`~all`), DMARC (con `reject`/`quarantine`), DKIM y dominio no desechable.
El detalle por control se devuelve en `security_checks`.

La tarjeta incluye enlaces externos a Epieos, Have I Been Pwned, Google y Bing
para que el usuario consulte el email en esos servicios. Docket no consulta esas
páginas: solo abre el enlace en el navegador. Al abrirlo, el email se envía al
sitio externo, que aplica sus propios términos y límites.

Si el avatar existe y Gravatar publica un perfil, el enlace abre
`profileUrl`; si no hay perfil público, abre el avatar. Si no hay avatar,
no se muestra enlace.

## Phone

Valida un teléfono internacional y devuelve país, región, carrier, zona horaria,
tipo de línea y formatos E.164/nacional/internacional usando libphonenumber. No
identifica al titular ni consulta filtraciones. Acepta el formato internacional
con `+`; también convierte prefijos `00`.

## File Intelligence

Analiza un archivo local sin ejecutarlo: tipo real por magic bytes, MD5/SHA-1/
SHA-256, entropía, strings, IOCs, EXIF, metadatos PDF, Office/ZIP, macros,
enlaces externos y cabeceras/secciones PE. Devuelve flags y riesgo heurístico.

**No es un antivirus:** no desinfecta, no borra el archivo original y no garantiza
detectar malware. Si el archivo vino por arrastre, se guarda una copia temporal
bajo `DOCKET_DATA_DIR/uploads` para leerlo; esa copia se elimina después del
análisis. El navegador sólo recibe metadatos/texto escapado, nunca ejecuta el
archivo.

## PCAP Intelligence

Parsea un PCAP clásico local: cantidad de paquetes, protocolos, top sources/
destinations/ports, consultas DNS, requests HTTP, TLS SNI y eventos. No
reensambla flows completos ni reproduce tráfico. PCAPng debe convertirse.

## Crypto Intelligence

Valida localmente direcciones Bitcoin Base58Check/Bech32 y Ethereum. Devuelve
formato, red y checksum. No consulta balances, transacciones, titularidad ni
listas de sanciones.

**Inestable:** este módulo es experimental. Los formatos soportados, los
detalles de validación y los resultados pueden cambiar entre versiones.

## Dark Web Search

El módulo aparece en el dashboard y en la API para que su estado sea explícito,
pero **no es utilizable**. No usa Tor, no consulta índices `.onion` y no realiza
peticiones de red. La API rechaza su ejecución con `module_unavailable` y el
planificador automático lo excluye. El servidor MCP expone `darkweb_search`
únicamente para devolver ese mismo estado de no disponibilidad.

## Web & Social Mentions

Busca menciones públicas de un alias en dos capas. Primero consulta APIs
públicas que no requieren login (GitHub, GitLab, Hacker News, Stack Overflow y
Mastodon) y devuelve únicamente coincidencias verificables. Después entrega
enlaces de búsqueda por red para LinkedIn, X, Instagram, Facebook, TikTok,
Reddit, Telegram, YouTube, Threads, Bluesky y Pinterest.

LinkedIn, X, Instagram, Facebook y TikTok bloquean la búsqueda automática sin
sesión; Docket no evade ese muro, no inicia sesión y no accede a contenido
privado. Los resultados se separan en perfiles, menciones y búsquedas
asistidas, con fuente, confianza y enlace. El grafo sólo incorpora resultados
reales, no los enlaces de búsqueda.

## Username

48 plataformas con URL, categoría, método de comprobación y reglas de no
encontrado. Distingue `found`, `not_found` y `uncertain`. Un HTTP 200 aislado
**no** se considera prueba de existencia: se exige una API pública, un marcador
positivo de perfil o se marca incierto. Los bloqueos anti-bot (403/429), muros
de login y SPA quedan como inciertos con enlace para verificación manual.
**Fuentes de evidencia:** sólo se agregan perfiles `found`; los inciertos y no
encontrados no se incluyen como fuentes del grafo.

Se validan por API GitHub, GitLab, Codeforces, Docker Hub, Keybase, Mastodon,
Hacker News, Codeberg, DEV, Hugging Face, Vimeo, Instagram, Minecraft y Roblox.
LinkedIn se intenta por perfil público, pero suele quedar incierto por el muro
anti-bot. Cafecito, OnlyFans y Patreon se abren como perfiles públicos/manuales.
Instagram usa `web_profile_info` con `X-IG-App-ID`; si la API responde 401/403/429 o un cuerpo
no JSON, se pide la vista HTML que Instagram sirve a rastreadores públicos y se
extrae el objeto `xig_user_by_igid_v2` (nombre, foto, biografía, seguidores,
siguiendo, verificación y visibilidad). Si tampoco hay datos, se intenta el HTML
normal y, si hay muro de login, queda como incierto. Cuando Instagram confirma
el perfil se muestran esos datos en una tarjeta. PyPI y Steam usan marcadores
positivos de perfil. Steam se consulta por su XML público (`?xml=1`), que
incluye nombre, avatar, ubicación y país. GitHub lee `location`; ambos se
normalizan localmente con ISO 3166 (por ejemplo `Russian Federation` → `RU` /
Rusia). Los perfiles sin país explícito muestran **País: no declarado**; no se
inventa país por IP. Cada nombre y avatar de perfil enlaza a su URL original.
Cada fila incluye enlace, método, HTTP, confianza y detalle.

## GitHub

Perfil, repos, organizaciones, gists, actividad pública y emails de eventos.
Para `owner/repo`: forks totales, forks devueltos, top por estrellas, propietario,
fechas, enlace, contributors y emails de commits. Los endpoints opcionales que
GitHub bloquee (por ejemplo, contributors de repos gigantes) generan un
resultado `partial` con el error, sin perder el resto. Token opcional por
entorno; sin token se respeta el límite de 60/h y se informa.

## Caja de herramientas

Defang/refang, Base64, lectura de JWT (sin validación criptográfica), hashes
MD5/SHA-1/SHA-256 e identificación, MAC/OUI (tabla local + API opcional),
extracción de IOCs, normalización de URLs y extracción de dominios/IPs/emails.

## Google Dorks

Consultas para dominio o persona: documentos, subdominios, directorios
indexados, logins, configuraciones, GitHub, Pastebin, redes y prensa. Enlaces a
Google, Bing y DuckDuckGo; no automatiza el acceso a contenido privado.

Se generan automáticamente en las investigaciones del buscador central para
objetivos compatibles, salvo que se desactive el checkbox **Dorks**. También
pueden ejecutarse solos desde su vista.

## Países

Módulo informativo **en desarrollo**. Reúne un directorio de fuentes OSINT
públicas organizadas por país. Cada país se despliega al hacer clic y muestra
sus fuentes con una descripción, el nivel de acceso (público/parcial/pago) y
los datos que se pueden consultar.

Fichas cargadas: Argentina (SETI AFIP, AFIP Monotributo, Dateas y ANSES), Chile
(SII, Poder Judicial, Registro Civil y ChileAtiende), Uruguay (DGI, Poder
Judicial, IMPO y BPS), Brasil (Receita CPF/CNPJ, Portal da Transparência y DOU),
España (Catastro, BOE, Agencia Tributaria y Seguridad Social) y México (CURP,
SAT, DOF e IMSS). Todavía no consulta datos automáticamente; las fichas y
enlaces se irán verificando y ampliando en próximas versiones.

`File Intelligence` y `PCAP Intelligence` leen rutas locales. Usá Docket solo en
una máquina confiable y no expongas la API a Internet; el análisis de archivos es
una capacidad local deliberada.
