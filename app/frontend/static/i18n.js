/* Docket UI i18n: Spanish is the source language; English is applied on the fly.
 *
 * The dashboard has no build step, so instead of wrapping every renderer in a
 * translation function we translate text nodes and attributes after each
 * render. The source strings stay in Spanish, which keeps the Spanish UI
 * untouched and makes the English layer easy to audit.
 */

const LANG_KEY = "Docket.lang";
const SUPPORTED = new Set(["es", "en"]);

function readLang() {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (SUPPORTED.has(saved)) return saved;
  } catch {
    /* localStorage can be blocked */
  }
  return "es";
}

let current = readLang();

const MONTHS = {
  ene: "Jan",
  feb: "Feb",
  mar: "Mar",
  abr: "Apr",
  may: "May",
  jun: "Jun",
  jul: "Jul",
  ago: "Aug",
  sep: "Sep",
  oct: "Oct",
  nov: "Nov",
  dic: "Dec",
};

const EN = {
  // Brand and shell
  "OSINT local": "Local OSINT",
  "Nueva investigación": "New investigation",
  "detecta el objetivo y encadena módulos": "detects the target and chains modules",
  General: "General",
  "Investigación automática": "Automatic investigation",
  Dominio: "Domain",
  Subdominios: "Subdomains",
  "Typosquatting y phishing": "Typosquatting and phishing",
  "Certificado TLS": "TLS certificate",
  "Análisis HTTP": "HTTP analysis",
  "Wayback Machine": "Wayback Machine",
  Red: "Network",
  "Inteligencia de IP": "IP intelligence",
  "Host Intelligence": "Host Intelligence",
  Identidad: "Identity",
  "Email Intelligence": "Email Intelligence",
  "Username Intelligence": "Username Intelligence",
  "Menciones web y redes": "Web & Social Mentions",
  "Alias o usuario": "Alias or username",
  "Alias o nombre completo": "Alias or full name",
  "Perfiles y menciones públicas": "Public profiles and mentions",
  "Entidades con enlace": "Entities with links",
  "Fuentes de evidencia": "Evidence sources",
  "Relaciones y procedencia": "Relationships and provenance",
  "Buscar en el grafo…": "Search the graph…",
  "Todos los países": "All countries",
  "Todos los estados": "All states",
  Limpiar: "Clear",
  Confirmado: "Confirmed",
  Fijar: "Pin",
  Fijado: "Pinned",
  Peso: "Weight",
  Origen: "Source",
  Relación: "Relationship",
  Destino: "Destination",
  "GraphML": "GraphML",
  "Neo4j JSON": "Neo4j JSON",
  "Abrir": "Open",
  "Buscar en cada red": "Search each network",
  "Consultas preparadas": "Prepared queries",
  Perfiles: "Profiles",
  Menciones: "Mentions",
  Redes: "Networks",
  Extracto: "Snippet",
  Confianza: "Confidence",
  Nota: "Note",
  "Google site": "Google site",
  "Sin coincidencias directas en las APIs públicas. Usá las búsquedas por red.": "No direct matches in public APIs. Use the per-network searches.",
  "Las búsquedas por red y los buscadores se abren en una pestaña nueva. Docket no evita logins ni consulta datos privados.": "Network searches and search engines open in a new tab. Docket does not bypass logins or query private data.",
  "GitHub / Forks": "GitHub / Forks",
  Países: "Countries",
  NUEVO: "NEW",
  Utilidades: "Utilities",
  "Caja de herramientas": "Toolbox",
  "Google Dorks": "Google Dorks",
  "API lista · 20 módulos": "API ready · 20 modules",
  Historial: "History",
  Configuración: "Settings",
  "Tema claro": "Light theme",
  "Tema oscuro": "Dark theme",
  "Fondo off": "Background off",
  Fondo: "Background",
  "100% local": "100% local",
  "20 módulos": "20 modules",
  "OSINT · fuentes abiertas · sin claves obligatorias": "OSINT · open sources · no mandatory keys",
  "Un objetivo.": "One target.",
  "Todas las fuentes.": "All the sources.",
  "Dominios, IPs, emails, usuarios, TLS, HTTP, Wayback y GitHub. El motor elige los módulos, ejecuta en paralelo y muestra cada resultado en vivo.":
    "Domains, IPs, emails, usernames, TLS, HTTP, Wayback and GitHub. The engine picks the modules, runs them in parallel and streams every result live.",
  "Dominios, IPs, emails, teléfonos, usuarios, TLS, HTTP, Wayback y GitHub. El motor elige los módulos, ejecuta en paralelo y muestra cada resultado en vivo.":
    "Domains, IPs, emails, phones, usernames, TLS, HTTP, Wayback and GitHub. The engine picks the modules, runs them in parallel and streams every result live.",
  "Valida un teléfono y obtiene país, región, carrier, zona horaria y tipo de línea con libphonenumber. No busca titulares ni datos privados.":
    "Validates a phone number and returns country, region, carrier, timezone and line type with libphonenumber. It does not look up subscriber or private data.",
  Dorks: "Dorks",
  Completa: "Full",
  Rápida: "Fast",
  Analizar: "Analyze",
  "Probar:": "Try:",
  dominio: "domain",
  usuario: "username",
  "repo + forks": "repo + forks",
  nombre: "name",
  "Escribe un objetivo y Docket elegirá la cadena adecuada.":
    "Type a target and Docket will choose the right chain.",
  "La modalidad completa añade subdominios, Wayback e inteligencia de IP.":
    "Full mode adds subdomains, Wayback and IP intelligence.",
  Módulo: "Module",
  Ejecutar: "Run",
  "Investigaciones guardadas en SQLite, en tu equipo.":
    "Investigations stored in SQLite on your machine.",
  "Vaciar historial": "Clear history",
  "Todos los tipos": "All types",
  Email: "Email",
  Usuario: "Username",
  Repositorio: "Repository",
  Texto: "Text",
  "Todos los módulos": "All modules",
  Desde: "From",
  Hasta: "To",
  Filtrar: "Filter",
  "Cargar más": "Load more",
  "Valores de ejecución. Los secretos se leen solo de variables de entorno.":
    "Runtime values. Secrets are read from environment variables only.",
  "Variables de entorno": "Environment variables",
  "La configuración se define en": "Configuration is defined in",
  "o en el entorno.": "or in the environment.",
  "es opcional y nunca se muestra. El servidor escucha solo en loopback salvo habilitación explícita con token.":
    "is optional and never displayed. The server only listens on loopback unless remote access is explicitly enabled with a token.",
  "Usa únicamente información pública y respeta los términos de cada servicio. Los resultados deben verificarse.":
    "Use public information only and respect each service's terms. Results must be verified.",
  Detalle: "Details",
  "Copiar JSON": "Copy JSON",
  Markdown: "Markdown",
  JSON: "JSON",
  CSV: "CSV",
  PDF: "PDF",
  Cerrar: "Close",
  Inicio: "Home",
  "Navegación principal": "Main navigation",
  "Fondo de mascotas · hasta 30 fotos · cambia cada 15–30 s":
    "Pet background · up to 30 photos · changes every 15–30 s",
  "Fondo opcional": "Optional background",
  "Cambiar a inglés": "Switch to English",
  "Switch to Spanish": "Switch to Spanish",
  "Buscar en historial…": "Search history…",
  "Buscar en historial": "Search history",
  "Dominio, IP, email, usuario, nombre o URL…": "Domain, IP, email, username, name or URL…",
  "Dominio, IP, email, teléfono, usuario, nombre o URL.": "Domain, IP, email, phone, username, name or URL.",
  "Objetivo de la investigación": "Investigation target",
  "Genera Google Dorks automáticamente": "Generate Google Dorks automatically",
  Profundidad: "Depth",
  "Buscar objetivo…": "Search target…",
  "Buscar objetivo": "Search target",
  "Tipo de objetivo": "Target type",
  "ejemplo.com": "example.com",
  "ejemplo.com / 1.1.1.1": "example.com / 1.1.1.1",
  "https://ejemplo.com": "https://example.com",
  "8.8.8.8 / ejemplo.com": "8.8.8.8 / example.com",
  "usuario@dominio.com": "user@domain.com",
  google: "google",
  "torvalds / torvalds/linux": "torvalds / torvalds/linux",
  "Pega aquí el texto, JWT, hash, MAC o URL…": "Paste text, JWT, hash, MAC or URL here…",
  "ejemplo.com / nombre apellido": "example.com / first last",
  "Abrir investigación": "Open investigation",
  "Copiado al portapapeles.": "Copied to clipboard.",
  "No se pudo copiar.": "Could not copy.",
  "No se pudo cargar la lista de módulos.": "Could not load the module list.",
  "Introduce un objetivo.": "Enter a target.",
  "No se pudo iniciar el módulo.": "Could not start the module.",
  "No se pudo iniciar la investigación.": "Could not start the investigation.",
  "No hay módulos compatibles.": "No compatible modules.",
  "No hay módulos compatibles con este objetivo.": "No modules are compatible with this target.",
  "Cancelación solicitada…": "Cancellation requested…",
  "Cancelación solicitada.": "Cancellation requested.",
  "No hay una investigación anterior para comparar.": "There is no previous investigation to compare.",
  "No se pudo comparar.": "Could not compare.",
  "No se pudo cancelar.": "Could not cancel.",
  "No se pudo abrir la investigación.": "Could not open the investigation.",
  "¿Eliminar esta investigación y sus resultados?": "Delete this investigation and its results?",
  "Investigación eliminada.": "Investigation deleted.",
  "No se pudo eliminar.": "Could not delete.",
  "No se pudo generar el diagnóstico.": "Could not generate diagnostics.",
  "¿Detener Docket? Se cierra el servidor y el dashboard deja de funcionar hasta que lo abras de nuevo.":
    "Stop Docket? The server will close and the dashboard will stop working until you start it again.",
  "Docket se está deteniendo. Podés cerrar esta pestaña.": "Docket is stopping. You can close this tab.",
  "No se pudo detener Docket.": "Could not stop Docket.",
  "¿Vaciar todo el historial? Esta acción no se puede deshacer.":
    "Clear the entire history? This cannot be undone.",
  "Historial vaciado.": "History cleared.",
  "No se pudo vaciar.": "Could not clear.",
  "No se pudo conectar con el servidor.": "Could not connect to the server.",
  "Error de API": "API error",
  "Falta el objetivo.": "Missing target.",
  "El objetivo es demasiado largo.": "The target is too long.",
  "El texto está vacío.": "The text is empty.",
  "El puerto debe ser un número.": "The port must be a number.",
  "El puerto debe estar entre 1 y 65535.": "The port must be between 1 and 65535.",

  // Statuses and badges
  Completado: "Completed",
  Parcial: "Partial",
  Fallido: "Failed",
  Cancelado: "Cancelled",
  "En cola": "Queued",
  Ejecutando: "Running",
  Cancelar: "Cancel",
  "Cancelado por el usuario.": "Cancelled by the user.",
  "público": "public",
  "parcial": "partial",
  "pago": "paid",
  "En desarrollo": "In development",
  Próximamente: "Coming soon",
  Ver: "View",
  Eliminar: "Delete",
  "Comparar con anterior": "Compare with previous",
  "Detener Docket": "Stop Docket",
  "Copiar diagnóstico": "Copy diagnostics",
  "No configurado": "Not configured",
  "No habilitado": "Not enabled",
  "sí": "yes",
  "Sí": "Yes",
  "No": "No",
  "OK": "OK",

  // History and summary
  "Investigación": "Investigation",
  "Investigaciones": "Investigations",
  "Investigaciones activas": "Active investigations",
  "Nombre y versión centralizados en branding.": "Name and version centralized in branding.",
  "Loopback por defecto.": "Loopback by default.",
  "Directorio dinámico según el sistema.": "Dynamic directory per operating system.",
  "SQLite con WAL y borrado en cascada.": "SQLite with WAL and cascading deletes.",
  "Módulos simultáneos por investigación.": "Concurrent modules per investigation.",
  "Límite por módulo.": "Per-module limit.",
  "Límite por petición.": "Per-request limit.",
  "Corte de cuerpos y descompresión.": "Body and decompression cap.",
  "GET/HEAD con backoff y Retry-After.": "GET/HEAD with backoff and Retry-After.",
  "Protección de fuentes.": "Source protection.",
  "Solo variable de entorno.": "Environment variable only.",
  "No exponer a Internet.": "Do not expose to the Internet.",
  "Investigaciones guardadas.": "Saved investigations.",
  "En ejecución ahora.": "Running right now.",
  "Aplicación": "Application",
  "Escucha": "Listening",
  "Datos": "Data",
  "Base de datos": "Database",
  "Concurrencia": "Concurrency",
  "Timeout módulo": "Module timeout",
  "Timeout HTTP": "HTTP timeout",
  "Respuesta máxima": "Max response",
  "Reintentos": "Retries",
  "Rate limit": "Rate limit",
  "GitHub token": "GitHub token",
  "Acceso remoto": "Remote access",

  // Render labels
  Direcciones: "Addresses",
  "Tipos con datos": "Types with data",
  Tipo: "Type",
  Registrador: "Registrar",
  Creado: "Created",
  Expira: "Expires",
  Handle: "Handle",
  Nameservers: "Nameservers",
  Abuso: "Abuse",
  DNSSEC: "DNSSEC",
  Validación: "Validation",
  Verificado: "Verified",
  "No verificado": "Not verified",
  "Días restantes": "Days left",
  Cifrado: "Cipher",
  Sujeto: "Subject",
  Organización: "Organization",
  Emisor: "Issuer",
  "Válido desde": "Valid from",
  "Válido hasta": "Valid until",
  Serial: "Serial",
  SAN: "SAN",
  "Configuración HTTP": "HTTP configuration",
  Servidor: "Server",
  Tamaño: "Size",
  "URL final": "Final URL",
  Título: "Title",
  Descripción: "Description",
  Formularios: "Forms",
  "Políticas de seguridad": "Security policies",
  Cabecera: "Header",
  Puntos: "Points",
  "Valor / recomendación": "Value / recommendation",
  Tecnologías: "Technologies",
  Redirecciones: "Redirects",
  Código: "Code",
  "Cabeceras HTTP": "HTTP headers",
  Valor: "Value",
  Total: "Total",
  Mostrados: "Shown",
  Diccionario: "Dictionary",
  Capturas: "Captures",
  Primera: "First",
  Última: "Last",
  Disponible: "Available",
  "IPs analizadas": "Analyzed IPs",
  "Resuelto desde": "Resolved from",
  Objetivo: "Target",
  Entidades: "Entities",
  "Ver contactos públicos": "View public contacts",
  "Sin registros DNS.": "No DNS records.",
  "Sin subdominios encontrados.": "No subdomains found.",
  "Sin capturas.": "No captures.",
  "Sin direcciones.": "No addresses.",
  "País": "Country",
  "no declarado": "not declared",
  "País / ciudad": "Country / city",
  "País / ASN": "Country / ASN",
  "País de residencia": "Country of residence",
  "Fuentes": "Sources",
  "Fuentes por agregar.": "Sources to be added.",
  "Captura más cercana": "Closest capture",
  "Se analizan como máximo 3 direcciones.": "At most 3 addresses are analyzed.",
  "Nombre": "Name",
  "Dirección": "Address",
  "Teléfono": "Phone",
  "Válido": "Valid",
  "Región": "Region",
  "Carrier": "Carrier",
  "Zona horaria": "Timezone",
  "E.164": "E.164",
  "Internacional": "International",
  "Nacional": "National",
  "Inteligencia correlacionada": "Correlated intelligence",
  "Grafo, timeline y reporte": "Graph, timeline and report",
  "Grafo de entidades": "Entity graph",
  "Timeline": "Timeline",
  "Reporte": "Report",
  "Relaciones": "Relationships",
  "Correlaciones": "Correlations",
  "Eventos": "Events",
  "Motor": "Engine",
  "Resultado": "Result",
  "Dominio onion": "Onion domain",
  "Phone Intelligence": "Phone Intelligence",
  "Forense": "Forensics",
  "File Intelligence": "File Intelligence",
  "PCAP Intelligence": "PCAP Intelligence",
  "Crypto Intelligence": "Crypto Intelligence",
  "Ruta del archivo": "File path",
  "Ruta del PCAP": "PCAP path",
  "Arrastrá un archivo acá": "Drop a file here",
  "Arrastrá un PCAP acá": "Drop a PCAP here",
  "o hacé clic para elegirlo desde tu PC": "or click to choose it from your computer",
  "máximo 200 MB · se copia solo a tu equipo": "max 200 MB · copied only to your machine",
  ".pcap clásico · máximo 200 MB · se copia solo a tu equipo": ".pcap classic · max 200 MB · copied only to your machine",
  "Para PCAP elegí un archivo .pcap.": "For PCAP, choose a .pcap file.",
  "Cargando archivo…": "Uploading file…",
  "No se pudo cargar el archivo.": "Could not upload the file.",
  "Dirección crypto": "Crypto address",
  "Riesgo": "Risk",
  "Entropía": "Entropy",
  "Paquetes": "Packets",
  "Protocolos": "Protocols",
  "Truncado": "Truncated",
  "Primer paquete": "First packet",
  "Último paquete": "Last packet",
  "Top sources": "Top sources",
  "Secciones PE": "PE sections",
  "Consulta": "Query",
  "Programa witness": "Witness program",
  "Fecha de inscripción": "Registration date",
  "Estado": "Status",
  "Sitio": "Site",
  "Método": "Method",
  "Incierto": "Uncertain",
  "Postura de cabeceras baja": "Low header posture",
  "Servir todo el sitio sobre HTTPS.": "Serve the whole site over HTTPS.",
  "El sitio final usa HTTP sin cifrar.": "The final site uses unencrypted HTTP.",
  "La cadena de certificado no se pudo verificar.": "The certificate chain could not be verified.",
  "No se encontró un contacto de abuso público.": "No public abuse contact was found.",
  "Añadir HSTS con max-age suficiente.": "Add HSTS with a sufficient max-age.",
  "Definir una CSP restrictiva.": "Define a restrictive CSP.",
  "Añadir DENY o SAMEORIGIN.": "Add DENY or SAMEORIGIN.",
  "Añadir nosniff.": "Add nosniff.",
  "Definir strict-origin-when-cross-origin o similar.": "Set strict-origin-when-cross-origin or similar.",
  "Son consultas de búsqueda; no acceden a información privada por sí mismas.":
    "These are search queries; they do not access private information by themselves.",
  "Sin datos públicos": "No public data",
  "sin datos": "no data",
  "sin A": "no A",
  "Sin MX": "No MX",
  "Sin SPF": "No SPF",
  "Sin DMARC": "No DMARC",
  "Sin DKIM": "No DKIM",
  "Sin Gravatar": "No Gravatar",
  Desechable: "Disposable",
  "Ver perfil Gravatar ↗": "View Gravatar profile ↗",
  "Ver avatar Gravatar ↗": "View Gravatar avatar ↗",
  "Abrir perfil ↗": "Open profile ↗",
  "No se pudo consultar": "Could not query",
  "No disponible": "Not available",
  "No utilizable": "Not usable",
  Inestable: "Unstable",
  "NO DISPONIBLE": "NOT AVAILABLE",
  INESTABLE: "UNSTABLE",
  "Búsqueda .onion": ".onion search",
  "término, email, dominio o alias": "term, email, domain or alias",
  "Este módulo no está disponible en esta versión.":
    "This module is not available in this version.",
  "Este módulo es experimental: las opciones y resultados pueden cambiar.":
    "This module is experimental: options and results may change.",
  "Módulo no utilizable.": "Module not usable.",
  "Dark Web Search no es utilizable en esta versión. No usa Tor ni consulta índices .onion.":
    "Dark Web Search is not usable in this version. It does not use Tor or query .onion indexes.",
  "Módulo inestable: la validación puede cambiar entre versiones.":
    "Unstable module: validation may change between versions.",
  "Módulo visible sólo como referencia. No es utilizable: no usa Tor, no consulta índices .onion y no realiza peticiones de red.":
    "Visible for reference only. Not usable: it does not use Tor, query .onion indexes or make network requests.",
  "Verificar ↗": "Verify ↗",
  "Sólo los perfiles encontrados se incluyen en Fuentes de evidencia. Los inciertos pueden no existir y requieren verificación manual.":
    "Only confirmed profiles are included in Evidence sources. Uncertain profiles may not exist and require manual verification.",
  "Sin datos": "No data",
  "Histórico": "History",
  "Cuentas vinculadas, datos de Google, Gravatar y foto.":
    "Linked accounts, Google data, Gravatar and photo.",
  "foto y nombre": "photo and name",
  "Servicios donde está registrado el email.":
    "Services where the email is registered.",
  "Filtraciones de datos conocidas.": "Known data breaches.",
  "Menciones públicas del email.": "Public mentions of the email.",
  "¿Querés ver foto y nombre?": "Want to see photo and name?",
  "Probalo en Epieos y otras páginas. Docket solo te redirige: el sitio externo procesa el email con sus propios términos.":
    "Try it on Epieos and other pages. Docket only redirects you: the external site processes the email under its own terms.",
  "Externo": "External",
  "Epieos es la opción más directa para buscar cuentas, datos de Google y foto. HIBP busca filtraciones; Google y Bing buscan menciones públicas.":
    "Epieos is the most direct option for accounts, Google data and photo. HIBP looks for breaches; Google and Bing look for public mentions.",

  // Dorks
  "Todo el dominio": "Whole domain",
  "Subdominios (sin www)": "Subdomains (without www)",
  "Documentos PDF": "PDF documents",
  "Hojas de cálculo": "Spreadsheets",
  "Bases de datos y backups": "Databases and backups",
  "Paneles de administración": "Admin panels",
  "Directorios indexados": "Indexed directories",
  "Formularios de login": "Login forms",
  Dashboards: "Dashboards",
  "Posibles credenciales": "Possible credentials",
  "Documentos internos": "Internal documents",
  "Configuración expuesta": "Exposed configuration",
  "Correos mencionados": "Mentioned emails",
  GitHub: "GitHub",
  GitLab: "GitLab",
  Pastebin: "Pastebin",
  Trello: "Trello",
  "Google Docs": "Google Docs",
  LinkedIn: "LinkedIn",
  "Redes sociales": "Social networks",

  // Toolbox
  "Defang, Base64, JWT, hashes, MAC/OUI, IOCs, normalización de URL y extracción.":
    "Defang, Base64, JWT, hashes, MAC/OUI, IOCs, URL normalization and extraction.",
  Acción: "Action",
  Defang: "Defang",
  Refang: "Refang",
  "Base64 (auto)": "Base64 (auto)",
  "Leer JWT": "Decode JWT",
  Hashes: "Hashes",
  "MAC / OUI": "MAC / OUI",
  "Extraer IOCs": "Extract IOCs",
  "Extraer dominios/IPs/emails": "Extract domains/IPs/emails",
  "Normalizar URL": "Normalize URL",
  "Ver acciones": "View actions",

  // Countries module
  "Fuentes OSINT por país. Módulo en desarrollo.": "OSINT sources by country. Module in development.",
  "Módulo en desarrollo": "Module in development",
  "Documento de identidad": "Identity document",
  "Otras fuentes": "Other sources",
  "Hacé clic en cada país para desplegar sus fuentes y ver qué datos podés consultar.":
    "Click each country to expand its sources and see what data you can query.",
  "Todavía no se consultan datos automáticamente: por ahora es un directorio de fuentes. Las fichas y enlaces se irán agregando y verificando en próximas versiones.":
    "Data is not queried automatically yet: for now this is a directory of sources. Cards and links will be added and verified in future versions.",
  "Acá van a estar los diferentes países con sus respectivas páginas de OSINT para consultar datos públicos. Hacé clic en un país para ver las fuentes disponibles, para qué sirve cada una y qué información podés consultar: por ejemplo, SETI AFIP en Argentina para ver monotributo, situación fiscal y domicilio fiscal.":
    "Country-specific OSINT pages will live here. Click a country to see its available sources, what each one is for and what public data you can query — for example, SETI AFIP in Argentina for monotributo, tax status and tax address.",
  "👆 Hacé clic en cada país para desplegar sus fuentes y ver qué datos podés consultar.":
    "👆 Click each country to expand its sources and see what data you can query.",

  // Common module text
  "Registros A, AAAA, MX, NS, TXT, SOA, CNAME y CAA mediante DNS-over-HTTPS.":
    "A, AAAA, MX, NS, TXT, SOA, CNAME and CAA records over DNS-over-HTTPS.",
  "Registrador, fechas, estados, nameservers, contactos y red para dominios e IPs.":
    "Registrar, dates, statuses, nameservers, contacts and network for domains and IPs.",
  "Certificate Transparency (crt.sh) + diccionario DNS + resolución.":
    "Certificate Transparency (crt.sh) + DNS dictionary + resolution.",
  "Permutaciones de dominio, resolución DNS y detección defensiva de páginas clonadas. No clona páginas ni envía formularios.":
    "Domain permutations, DNS resolution and defensive clone detection. It does not clone pages or submit forms.",
  "Emisor, sujeto, validez, SAN, cifrado, versión y fingerprint SHA-256.":
    "Issuer, subject, validity, SAN, cipher, version and SHA-256 fingerprint.",
  "Estado, redirecciones, cabeceras, cookies, tecnologías, robots, sitemap y score.":
    "Status, redirects, headers, cookies, technologies, robots, sitemap and score.",
  "Primera/última captura, cantidad y enlaces al historial de Internet Archive.":
    "First/last capture, count and links to the Internet Archive history.",
  "Geolocalización, ASN/ISP, PTR, RDAP y puertos/CVEs de Shodan InternetDB.":
    "Geolocation, ASN/ISP, PTR, RDAP and Shodan InternetDB ports/CVEs.",
  "DNS, PTR, ASN/geolocalización, RDAP, puertos/CVEs pasivos de Shodan InternetDB y postura HTTP. No escanea puertos.":
    "DNS, PTR, ASN/geolocation, RDAP, passive Shodan InternetDB ports/CVEs and HTTP posture. It does not scan ports.",
  "MX, SPF, DMARC, DKIM, Gravatar, desechables y sugerencias de typos.":
    "MX, SPF, DMARC, DKIM, Gravatar, disposable domains and typo suggestions.",
  "Calificación de seguridad": "Security score",
  "MX + SPF + DMARC + DKIM + dominio no desechable.":
    "MX + SPF + DMARC + DKIM + non-disposable domain.",
  "Entregabilidad": "Deliverability",
  "Registros MX": "MX records",
  "Política DMARC": "DMARC policy",
  "Selectores DKIM": "DKIM selectors",
  "IPs del dominio": "Domain IPs",
  "probable": "likely",
  "dudosa": "doubtful",
  "Gravatar no tiene avatar ni perfil público para este email. Gmail/Outlook no exponen nombre ni foto de forma pública: solo se muestran fuentes OSINT abiertas.":
    "Gravatar has no avatar or public profile for this email. Gmail/Outlook do not expose name or photo publicly: only open OSINT sources are shown.",
  "Registro": "Record",
  "copiar": "copy",
  "DMARC sin reportes (rua).": "DMARC has no reporting address (rua).",
  "Sin MX: el dominio probablemente no reciba correo.":
    "No MX: the domain probably does not receive email.",
  "No se detectó DKIM en los selectores consultados.":
    "No DKIM found in the queried selectors.",
  "Dominio de correo desechable/temporal.": "Disposable/temporary email domain.",
  "Los emails no suelen usar el prefijo www.": "Emails usually do not use the www prefix.",
  "Presencia en más de 50 plataformas; bloqueos y muros de login se marcan inciertos.":
    "Presence on 50+ platforms; blocks and login walls are marked uncertain.",
  "Perfil, repos, organizaciones, actividad, contributors, emails y forks.":
    "Profile, repos, organizations, activity, contributors, emails and forks.",
  "Consultas preparadas para dominios y personas con enlaces a buscadores.":
    "Prepared queries for domains and people with search-engine links.",
  "Dominio o persona": "Domain or person",
  "Dominio o IP": "Domain or IP",
  "Dominio o URL": "Domain or URL",
  "IP o dominio": "IP or domain",
  "Usuario o owner/repo": "Username or owner/repo",
  "Selector DKIM (opcional)": "DKIM selector (optional)",
  "Diccionario DNS": "DNS dictionary",
  "Analizar HTTP": "Analyze HTTP",
  Host: "Host",
  Puerto: "Port",
  "URL o dominio": "URL or domain",

  // Long help / empty states
};

const PATTERNS = [
  [/^densidad: (.+)$/, (m) => `density: ${m[1]}`],
  [/^grado medio: (.+)$/, (m) => `average degree: ${m[1]}`],
  [/^componentes: (.+)$/, (m) => `components: ${m[1]}`],
  [/^Investigación #(\d+)$/, (m) => `Investigation #${m[1]}`],
  [/^Comparar con #(\d+)$/, (m) => `Compare with #${m[1]}`],
  [/^(\d+) módulos?$/, (m) => `${m[1]} ${Number(m[1]) === 1 ? "module" : "modules"}`],
  [/^(\d+) módulos? · (\d+) con error · (.+)$/, (m) =>
    `${m[1]} ${Number(m[1]) === 1 ? "module" : "modules"} · ${m[2]} with errors · ${m[3]}`],
  [/^(\d+) módulos? · (.+)$/, (m) =>
    `${m[1]} ${Number(m[1]) === 1 ? "module" : "modules"} · ${m[2]}`],
  [/^(\d+) con error$/, (m) => `${m[1]} with errors`],
  [/^Objetivo detectado: (.+) · (\d+) módulos?$/, (m) =>
    `Target detected: ${m[1]} · ${m[2]} ${Number(m[2]) === 1 ? "module" : "modules"}`],
  [/^API lista · (\d+) módulos?$/, (m) =>
    `API ready · ${m[1]} ${Number(m[1]) === 1 ? "module" : "modules"}`],
  [/^(\d+) módulos simultáneos por investigación\.$/, (m) => `${m[1]} concurrent modules per investigation.`],
  [/^(\d{1,2}) (ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic) (\d{4}), (\d{1,2}:\d{2})$/, (m) =>
    `${MONTHS[m[2]]} ${m[1]}, ${m[3]}, ${m[4]}`],
  [/^(.+) · (\d{1,2}) (ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic) (\d{4}), (\d{1,2}:\d{2})$/, (m) =>
    `${m[1]} · ${MONTHS[m[3]]} ${m[2]}, ${m[4]}, ${m[5]}`],
  [/^sí \((.+)\)$/i, (m) => `yes (${m[1]})`],
  [/^sí$/i, () => "Yes"],
  [/^Fondo de mascotas · (\d+)\/(\d+) fotos · cambia cada 15–30 s$/, (m) =>
    `Pet background · ${m[1]}/${m[2]} photos · changes every 15–30 s`],
  [/^Fondo de mascotas · hasta 30 fotos · cambia cada 15–30 s$/, () =>
    "Pet background · up to 30 photos · changes every 15–30 s"],
  [/^Postura de cabeceras baja \((.+)\)\.$/, (m) => `Low header posture (${m[1]}).`],
  [/^(\d+) módulos · (.+)$/, (m) =>
    `${m[1]} ${Number(m[1]) === 1 ? "module" : "modules"} · ${m[2]}`],
  [/^Dominio inválido: (.+)$/, (m) => `Invalid domain: ${m[1]}`],
  [/^Archivo cargado: (.+)$/, (m) => `File uploaded: ${m[1]}`],
  [/^El diagrama muestra las primeras 20 entidades; la tabla incluye las (\d+)\.$/, (m) =>
    `The diagram shows the first 20 entities; the table includes all ${m[1]}.`],
  [/^IP inválida: (.+)$/, (m) => `Invalid IP: ${m[1]}`],
  [/^URL inválida: (.+)$/, (m) => `Invalid URL: ${m[1]}`],
  [/^Email inválido: (.+)$/, (m) => `Invalid email: ${m[1]}`],
  [/^Usuario inválido(.+)$/, (m) => `Invalid username${m[1]}`],
  [/^Repositorio inválido(.+)$/, (m) => `Invalid repository${m[1]}`],
  [/^El servidor no respondió en (\d+) s\. Revisá la ventana del servidor\.$/, (m) =>
    `The server did not respond in ${m[1]} s. Check the server window.`],
  [/^No se pudo iniciar la investigación\.$/, () => "Could not start the investigation."],
  [/^No se pudo iniciar el módulo\.$/, () => "Could not start the module."],
  [/^HTTPS no disponible \((.+)\); se analizó HTTP\.$/, (m) =>
    `HTTPS unavailable (${translateText(m[1])}); analyzed HTTP.`],
  [/^No se pudo conectar con (.+):(\d+) \(error TLS: (.+)\)\.$/, (m) =>
    `Could not connect to ${m[1]}:${m[2]} (TLS error: ${m[3]}).`],
  [/^HTTP (\d+) \(bloqueado o rate limit\)$/, (m) =>
    `HTTP ${m[1]} (blocked or rate limited)`],
  [/^Calificación del correo · (.+)$/, (m) => `Email score · ${m[1]}`],
  [/^¿Quisiste decir (.+)\?$/, (m) => `Did you mean ${m[1]}?`],
];

const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "CODE", "PRE", "KBD", "SAMP", "TEXTAREA"]);
const SKIP_CLOSEST = ".code-block, .profile-card, .pais-source, .pais-name";
const ATTRS = ["placeholder", "title", "aria-label", "alt"];

function preserveSpace(original, replacement) {
  const leading = original.match(/^\s*/)?.[0] || "";
  const trailing = original.match(/\s*$/)?.[0] || "";
  return leading + replacement + trailing;
}

function translateText(text) {
  if (current !== "en") return text;
  const trimmed = text.trim();
  if (!trimmed) return text;
  const exact = EN[trimmed];
  if (exact !== undefined) return preserveSpace(text, exact);
  for (const [pattern, build] of PATTERNS) {
    const match = trimmed.match(pattern);
    if (match) return preserveSpace(text, build(match));
  }
  return text;
}

function skip(node) {
  let element = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
  // The copy button lives inside a code block, but its label is UI, not code.
  if (element?.closest?.(".copy-mini")) return false;
  while (element) {
    if (SKIP_TAGS.has(element.tagName) || element.hasAttribute("data-i18n-ignore")) return true;
    if (element.matches?.(SKIP_CLOSEST)) return true;
    element = element.parentElement;
  }
  return false;
}

function translateAttributes(element) {
  if (current !== "en") return;
  for (const name of ATTRS) {
    const value = element.getAttribute(name);
    if (!value) continue;
    const next = translateText(value).trim();
    if (next !== value) element.setAttribute(name, next);
  }
}

function translateRoot(root) {
  if (current !== "en" || !root) return;
  if (root.nodeType === Node.TEXT_NODE) {
    if (skip(root)) return;
    const next = translateText(root.nodeValue);
    if (next !== root.nodeValue) root.nodeValue = next;
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE && root.nodeType !== Node.DOCUMENT_NODE) return;
  if (root.nodeType === Node.ELEMENT_NODE) translateAttributes(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let node;
  while ((node = walker.nextNode())) {
    if (node.nodeType === Node.TEXT_NODE) {
      if (skip(node)) continue;
      const next = translateText(node.nodeValue);
      if (next !== node.nodeValue) node.nodeValue = next;
    } else if (node.nodeType === Node.ELEMENT_NODE) {
      translateAttributes(node);
    }
  }
}

let frame = null;
function scheduleTranslate() {
  if (current !== "en" || frame !== null) return;
  frame = requestAnimationFrame(() => {
    frame = null;
    translateRoot(document.body);
  });
}

function initToggle() {
  const button = document.getElementById("lang-toggle");
  document.querySelectorAll("[data-lang-option]").forEach((option) => {
    option.classList.toggle("active", option.dataset.langOption === current);
  });
  if (!button) return;
  button.setAttribute("aria-pressed", String(current === "en"));
  button.title = current === "es" ? "Cambiar a inglés" : "Switch to Spanish";
  button.setAttribute("aria-label", button.title);
  button.addEventListener("click", () => {
    const next = current === "es" ? "en" : "es";
    try {
      localStorage.setItem(LANG_KEY, next);
    } catch {
      /* localStorage can be blocked */
    }
    window.location.reload();
  });
}

function init() {
  document.documentElement.lang = current;
  initToggle();
  if (current !== "en") return;
  translateRoot(document.body);
  const observer = new MutationObserver(scheduleTranslate);
  observer.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
}

export function getLang() {
  return current;
}

export { translateText };

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init, { once: true });
} else {
  init();
}
