import { getLang, translateText } from "./i18n.js";
import { api, subscribe } from "./api.js";
import {
  badge,
  chip,
  chips,
  codeBlock,
  empty,
  esc,
  formatDate,
  link,
  metrics,
  note,
  renderIntel,
  renderModule,
  sectionTitle,
  statusBadge,
  table,
  warnList,
  bindGraphInteractions,
} from "./render.js";

const ICONS = {
  auto: '<path d="M13 2 4.5 13.5H11l-1 8.5L19.5 10H13l1-8Z"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.7 5.8 3.7 9S14.5 18.3 12 21c-2.5-2.7-3.7-5.8-3.7-9S9.5 5.7 12 3Z"/>',
  id: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="11" r="2"/><path d="M5.5 16c.6-1.7 1.7-2.5 3-2.5s2.4.8 3 2.5M14 9h4M14 12h4M14 15h2.5"/>',
  network: '<circle cx="12" cy="5" r="2.2"/><circle cx="5" cy="18" r="2.2"/><circle cx="19" cy="18" r="2.2"/><path d="M12 7.2v4.3M10.3 12.7 6.4 16M13.7 12.7 17.6 16"/>',
  shield: '<path d="M12 3 5 6v5c0 4.5 2.9 7.9 7 9 4.1-1.1 7-4.5 7-9V6l-7-3Z"/><path d="m9 12 2 2 4-4"/>',
  code: '<path d="m8 9-4 3 4 3M16 9l4 3-4 3M13.5 5 10.5 19"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  pin: '<path d="M12 21s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/>',
  phone: '<path d="M7 3h3l1.5 4-2 2a13 13 0 0 0 5.5 5.5l2-2L21 14v3a2 2 0 0 1-2 2A16 16 0 0 1 5 5a2 2 0 0 1 2-2Z"/>',
  graph: '<circle cx="5" cy="12" r="2.2"/><circle cx="19" cy="6" r="2.2"/><circle cx="19" cy="18" r="2.2"/><path d="M7 11.2 16.8 6.7M7 12.8l9.8 4.5"/>',
  file: '<path d="M6 3h8l4 4v14H6V3Z"/><path d="M14 3v5h5"/>',
  pcap: '<path d="M4 6h16M4 12h10M4 18h13"/><circle cx="19" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  wallet: '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 9h18M16 14h2"/>',
  user: '<circle cx="12" cy="8" r="3.4"/><path d="M5 20c.7-4 3.2-6 7-6s6.3 2 7 6"/>',
  branch: '<circle cx="7" cy="5" r="2.2"/><circle cx="7" cy="19" r="2.2"/><circle cx="17" cy="9" r="2.2"/><path d="M7 7.2v9.6M17 11.2c0 4-3 5.6-7 5.8"/>',
  wrench: '<path d="M14.5 6.5a4 4 0 0 0-5.2 5.2L4 17l3 3 5.3-5.3a4 4 0 0 0 5.2-5.2l-2.8 2.8-2.7-2.7 2.5-3.1Z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7M3 4v5h5"/><path d="M12 7v5l3 2"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.1 2.1-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V22h-3v-.2a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1L6.6 18l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H5v-3h.5a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9L6.6 9l2.1-2.1.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.5V5h3v.8a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1L18.8 9l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.1v3h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
};

const MODULE_DEFS = {
  dns: { group: "Dominio", icon: "globe", targetType: "domain", fields: [{ key: "target", label: "Dominio", placeholder: "ejemplo.com", required: true }] },
  rdap: { group: "Dominio", icon: "id", fields: [{ key: "target", label: "Dominio o IP", placeholder: "ejemplo.com / 1.1.1.1", required: true }] },
  subdomains: { group: "Dominio", icon: "network", targetType: "domain", fields: [{ key: "target", label: "Dominio", placeholder: "ejemplo.com", required: true }, { key: "brute", type: "checkbox", label: "Diccionario DNS", value: true }] },
  typosquat: { group: "Dominio", icon: "search", targetType: "domain", fields: [{ key: "target", label: "Dominio", placeholder: "ejemplo.com", required: true }, { key: "http", type: "checkbox", label: "Analizar HTTP", value: true }] },
  tls: { group: "Dominio", icon: "shield", fields: [{ key: "target", label: "Host", placeholder: "ejemplo.com", required: true }, { key: "port", type: "number", label: "Puerto", value: 443, narrow: true }] },
  http: { group: "Dominio", icon: "code", fields: [{ key: "target", label: "URL o dominio", placeholder: "https://ejemplo.com", required: true }] },
  wayback: { group: "Dominio", icon: "clock", fields: [{ key: "target", label: "Dominio o URL", placeholder: "ejemplo.com", required: true }] },
  ip_intel: { group: "Red", icon: "pin", fields: [{ key: "target", label: "IP o dominio", placeholder: "8.8.8.8 / ejemplo.com", required: true }] },
  host_intel: { group: "Red", icon: "shield", fields: [{ key: "target", label: "IP o dominio", placeholder: "8.8.8.8 / ejemplo.com", required: true }] },
  darkweb: { group: "Red", icon: "graph", targetType: "text", unavailable: true, fields: [{ key: "target", label: "Búsqueda .onion", placeholder: "término, email, dominio o alias", required: true }] },
  email: { group: "Identidad", icon: "mail", targetType: "email", fields: [{ key: "target", label: "Email", placeholder: "usuario@dominio.com", required: true }, { key: "dkim_selector", label: "Selector DKIM (opcional)", placeholder: "google" }] },
  phone: { group: "Identidad", icon: "phone", targetType: "phone", fields: [{ key: "target", label: "Teléfono", placeholder: "+54 9 11 1234-5678", required: true }] },
  crypto: { group: "Identidad", icon: "wallet", targetType: "crypto", unstable: true, fields: [{ key: "target", label: "Dirección crypto", placeholder: "bc1... / 0x...", required: true }] },
  file_intel: { group: "Forense", icon: "file", targetType: "file", upload: "file", fields: [{ key: "target", label: "Ruta del archivo", placeholder: "C:\\ruta\\archivo.pdf", required: true }] },
  pcap_intel: { group: "Forense", icon: "pcap", targetType: "pcap", upload: "pcap", fields: [{ key: "target", label: "Ruta del PCAP", placeholder: "C:\\ruta\\captura.pcap", required: true }] },
  username: { group: "Identidad", icon: "user", targetType: "username", fields: [{ key: "target", label: "Usuario", placeholder: "usuario", required: true }] },
  mentions: { group: "Identidad", icon: "search", targetType: "text", fields: [{ key: "target", label: "Alias o nombre completo", placeholder: "demo_user / John Doe", required: true }] },
  github: { group: "Identidad", icon: "branch", fields: [{ key: "target", label: "Usuario o owner/repo", placeholder: "torvalds / torvalds/linux", required: true }] },
  toolbox: { group: "Utilidades", icon: "wrench", targetType: "text", targetFrom: "input", fields: [{ key: "action", type: "select", label: "Acción", options: [["defang", "Defang"], ["refang", "Refang"], ["base64", "Base64 (auto)"], ["jwt", "Leer JWT"], ["hash", "Hashes"], ["mac", "MAC / OUI"], ["ioc", "Extraer IOCs"], ["extract", "Extraer dominios/IPs/emails"], ["url_normalize", "Normalizar URL"], ["actions", "Ver acciones"]] }, { key: "input", type: "textarea", label: "Texto", placeholder: "Pega aquí el texto, JWT, hash, MAC o URL…", required: true }] },
  dorks: { group: "Utilidades", icon: "search", targetType: "text", fields: [{ key: "target", label: "Dominio o persona", placeholder: "ejemplo.com / nombre apellido", required: true }] },
  paises: { group: "Países", icon: "globe", fields: [] },
};

const GROUPS = ["General", "Dominio", "Red", "Identidad", "Forense", "Países", "Utilidades"];
const TERMINAL = new Set(["completed", "partial", "failed", "cancelled"]);

const state = {
  view: "auto",
  module: null,
  modules: [],
  meta: {},
  config: null,
  health: null,
  investigationId: null,
  scope: "auto",
  stream: null,
  poll: null,
  cards: new Map(),
  lastTarget: "",
  historyOffset: 0,
  historyTotal: 0,
  historyItems: [],
  modalInvestigation: null,
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

function icon(name, cls = "") {
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.auto}</svg>`;
}

function toast(message) {
  const node = $("#toast");
  node.textContent = translateText(String(message));
  node.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.classList.remove("show"), 3200);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copiado al portapapeles.");
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.className = "hidden";
    document.body.appendChild(area);
    area.select();
    try {
      document.execCommand("copy");
      toast("Copiado al portapapeles.");
    } catch {
      toast("No se pudo copiar.");
    } finally {
      area.remove();
    }
  }
}

function locale() {
  return getLang() === "en" ? "en-US" : "es-ES";
}

function formatMs(value) {
  const ms = Number(value || 0);
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toLocaleString(locale(), {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })} s`;
}

function moduleLabel(name) {
  return state.meta[name]?.label || MODULE_DEFS[name]?.label || name;
}

function moduleIcon(name) {
  return MODULE_DEFS[name]?.icon || "code";
}

function activeScope() {
  return state.scope === "module"
    ? { progress: "#module-progress", summary: "#module-summary", feed: "#module-results", empty: null }
    : { progress: "#auto-progress", summary: "#auto-summary", feed: "#auto-results", empty: "#auto-empty" };
}

function stopLive() {
  if (state.stream) {
    state.stream.close();
    state.stream = null;
  }
  if (state.poll) {
    clearInterval(state.poll);
    state.poll = null;
  }
}

function setView(view, module = null) {
  state.view = view;
  state.module = module;
  $$(".view").forEach((node) => node.classList.remove("active"));
  const target = view === "auto" ? "#view-auto" : view === "history" ? "#view-history" : view === "settings" ? "#view-settings" : "#view-module";
  $(target)?.classList.add("active");
  $$(".nav-btn, .foot-btn").forEach((node) => node.classList.remove("active"));
  if (view === "auto") {
    $('.nav-btn[data-view="auto"]')?.classList.add("active");
    $("#crumb").textContent = "Investigación automática";
    setTimeout(() => $("#auto-input")?.focus(), 60);
  } else if (view === "history") {
    $("#history-link")?.classList.add("active");
    $("#crumb").textContent = "Historial";
    loadHistory(true);
  } else if (view === "settings") {
    $("#settings-link")?.classList.add("active");
    $("#crumb").textContent = "Configuración";
    renderSettings();
  } else if (view === "module" && module) {
    $(`.nav-btn[data-module="${module}"]`)?.classList.add("active");
    $("#crumb").textContent = moduleLabel(module);
    openModule(module);
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderNav() {
  const nav = $("#nav");
  const modules = state.modules.length ? [...state.modules] : Object.keys(MODULE_DEFS).map((name) => ({ name, label: name }));
  const definitionOrder = Object.keys(MODULE_DEFS);
  modules.sort((a, b) => {
    const left = definitionOrder.indexOf(a.name);
    const right = definitionOrder.indexOf(b.name);
    return (left < 0 ? 999 : left) - (right < 0 ? 999 : right);
  });
  const groups = new Map(GROUPS.map((group) => [group, []]));
  modules.forEach((module) => {
    const group = MODULE_DEFS[module.name]?.group || "Utilidades";
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(module);
  });
  const parts = [];
  parts.push(`<div class="nav-group"><div class="nav-label">General</div>
    <button class="nav-btn" type="button" data-view="auto">${icon("auto")} Investigación automática</button>
  </div>`);
  groups.forEach((items, group) => {
    if (group === "General" || !items.length) return;
    parts.push(
      `<div class="nav-group"><div class="nav-label">${esc(group)}</div>${items
        .map(
          (module) => {
            const def = MODULE_DEFS[module.name] || {};
            const unavailable = module.available === false || def.unavailable === true;
            const unstable = module.unstable === true || def.unstable === true;
            const tag = unavailable
              ? ' <span class="nav-tag nav-tag-off">NO DISPONIBLE</span>'
              : unstable
                ? ' <span class="nav-tag nav-tag-warn">INESTABLE</span>'
                : module.name === "paises"
                  ? ' <span class="nav-tag">NUEVO</span>'
                  : "";
            return `<button class="nav-btn" type="button" data-module="${esc(module.name)}">${icon(moduleIcon(module.name))} ${esc(module.label || moduleLabel(module.name))}${tag}</button>`;
          }
        )
        .join("")}</div>`
    );
  });
  nav.innerHTML = parts.join("");
  const select = $("#history-module");
  select.innerHTML = '<option value="">Todos los módulos</option>' + modules
    .map((module) => `<option value="${esc(module.name)}">${esc(module.label || moduleLabel(module.name))}</option>`)
    .join("");
  $("#module-count").textContent = `${modules.length} módulos`;
}

async function loadMeta() {
  try {
    const data = await api.modules();
    state.modules = data.modules || [];
    state.meta = Object.fromEntries(state.modules.map((module) => [module.name, module]));
  } catch (error) {
    state.modules = Object.keys(MODULE_DEFS).map((name) => ({ name, label: name }));
    state.meta = {};
    toast("No se pudo cargar la lista de módulos.");
  }
  renderNav();
}

async function refreshHealth() {
  try {
    const health = await api.health();
    state.health = health;
    $("#health").innerHTML = `<span class="dot"></span><span>API lista · ${health.modules} módulos</span>`;
    $("#version").textContent = `v${health.version}`;
  } catch {
    $("#health").innerHTML = '<span class="dot"></span><span>Sin conexión con la API</span>';
  }
}

function fieldHtml(field) {
  const wrapClass = field.type === "checkbox" ? "field check" : field.narrow ? "field narrow" : field.full || field.type === "textarea" ? "field full" : "field";
  if (field.type === "checkbox") {
    return `<div class="${wrapClass}"><input type="checkbox" name="${esc(field.key)}" id="f-${esc(field.key)}" ${field.value ? "checked" : ""}><label for="f-${esc(field.key)}">${esc(field.label)}</label></div>`;
  }
  if (field.type === "select") {
    return `<div class="${wrapClass}"><label for="f-${esc(field.key)}">${esc(field.label)}</label><select name="${esc(field.key)}" id="f-${esc(field.key)}">${(field.options || []).map(([value, label]) => `<option value="${esc(value)}">${esc(label)}</option>`).join("")}</select></div>`;
  }
  if (field.type === "textarea") {
    return `<div class="${wrapClass}"><label for="f-${esc(field.key)}">${esc(field.label)}</label><textarea name="${esc(field.key)}" id="f-${esc(field.key)}" placeholder="${esc(field.placeholder || "")}" ${field.required ? "required" : ""}></textarea></div>`;
  }
  const type = field.type === "number" ? "number" : "text";
  return `<div class="${wrapClass}"><label for="f-${esc(field.key)}">${esc(field.label)}</label><input type="${type}" name="${esc(field.key)}" id="f-${esc(field.key)}" placeholder="${esc(field.placeholder || "")}" value="${esc(field.value ?? "")}" ${field.required ? "required" : ""}></div>`;
}

const PAISES_INFO = [
  {
    country: "Argentina",
    code: "AR",
    status: "En desarrollo",
    sources: [
      {
        name: "Nosis — Informes comerciales",
        url: "https://informes.nosis.com/",
        description: "Informes comerciales de personas y empresas por DNI, CUIT o CUIL. Tiene consultas gratuitas e informes pagos.",
        access: "parcial",
        data: ["DNI", "CUIT/CUIL", "Domicilio", "Teléfono", "Situación crediticia", "Antecedentes", "Propiedades", "Vehículos"],
      },
      {
        name: "SETI AFIP — Constancia de inscripción",
        url: "https://seti.afip.gob.ar/padron-puc-constancia-internet/ConsultaConstanciaAction.do",
        description: "Consulta la constancia de inscripción y la situación tributaria con el CUIT.",
        access: "público",
        data: ["CUIT", "Constancia de inscripción", "Monotributo", "Actividad", "Domicilio fiscal"],
      },
      {
        name: "AFIP — Monotributo",
        url: "https://www.afip.gob.ar/monotributo/default.asp",
        description: "Información del régimen de monotributo, categorías, vencimientos y constancias.",
        access: "público",
        data: ["Categoría", "Vencimientos", "Constancias", "Credencial de pago"],
      },
      {
        name: "ANSES — Consultas",
        url: "https://www.anses.gob.ar/",
        description: "Consultas de seguridad social, asignaciones y jubilaciones. Algunas requieren CUIL y autenticación.",
        access: "parcial",
        data: ["CUIL", "Asignaciones", "Jubilación", "Prestaciones"],
      },
    ],
  },
  {
    country: "Chile",
    code: "CL",
    status: "En desarrollo",
    sources: [
      {
        name: "SII — Situación tributaria de terceros",
        url: "https://www2.sii.cl/stc/noauthz",
        description: "Consulta la situación tributaria de un contribuyente por RUT.",
        access: "público",
        data: ["RUT", "Razón social", "Inicio de actividades", "Actividades económicas", "Domicilio"],
      },
      {
        name: "Poder Judicial — Consulta de causas",
        url: "https://oficinajudicialvirtual.pjud.cl/includes/sesion-consultaunificada.php",
        description: "Consulta causas judiciales por RUT, nombre o rol.",
        access: "público",
        data: ["RUT", "Nombre", "Rol de causa", "Tribunal", "Estado", "Movimientos"],
      },
      {
        name: "Registro Civil — Certificados",
        url: "https://www.registrocivil.cl/",
        description: "Certificados de nacimiento, matrimonio y defunción. Requiere pago y autenticación.",
        access: "parcial",
        data: ["Nombre", "Fecha de nacimiento", "Filiación", "Estado civil"],
      },
      {
        name: "ChileAtiende — Trámites",
        url: "https://www.chileatiende.gob.cl/",
        description: "Guía de trámites y servicios públicos con enlaces a cada organismo.",
        access: "público",
        data: ["Trámites", "Requisitos", "Organismos", "Enlaces oficiales"],
      },
    ],
  },
  {
    country: "Uruguay",
    code: "UY",
    status: "En desarrollo",
    sources: [
      {
        name: "DGI — Servicios en línea",
        url: "https://servicios.dgi.gub.uy/serviciosenlinea",
        description: "Consulta de datos registrales del contribuyente por RUC.",
        access: "parcial",
        data: ["RUC", "Denominación", "País de residencia", "Fecha de inscripción", "Estado"],
      },
      {
        name: "Poder Judicial — Expedientes",
        url: "https://expedientes.poderjudicial.gub.uy/",
        description: "Consulta de expedientes judiciales por IUE.",
        access: "público",
        data: ["IUE", "Carátula", "Partes", "Tribunal", "Movimientos"],
      },
      {
        name: "IMPO — Diario Oficial",
        url: "https://www.impo.com.uy/diariooficial",
        description: "Diario Oficial en línea: leyes, avisos, edictos y publicaciones.",
        access: "público",
        data: ["Leyes", "Avisos", "Edictos", "Publicaciones"],
      },
      {
        name: "BPS — Consultas",
        url: "https://www.bps.gub.uy/",
        description: "Historia laboral, asignaciones y jubilaciones. Requiere autenticación.",
        access: "parcial",
        data: ["Historia laboral", "Asignaciones", "Jubilación", "Prestaciones"],
      },
    ],
  },
  {
    country: "Brasil",
    code: "BR",
    status: "En desarrollo",
    sources: [
      {
        name: "Receita Federal — CPF",
        url: "https://servicos.receita.fazenda.gov.br/servicos/cpf/consultasituacao/consultapublica.asp",
        description: "Comprobante de situación cadastral del CPF.",
        access: "público",
        data: ["CPF", "Nombre", "Fecha de nacimiento", "Situación cadastral"],
      },
      {
        name: "Receita Federal — CNPJ",
        url: "https://solucoes.receita.fazenda.gov.br/servicos/cnpjreva/cnpjreva_solicitacao.asp",
        description: "Comprobante de inscripción y situación cadastral del CNPJ.",
        access: "público",
        data: ["CNPJ", "Razón social", "Nombre fantasma", "Actividad", "Domicilio", "Situación"],
      },
      {
        name: "Portal da Transparência",
        url: "https://portaldatransparencia.gov.br/",
        description: "Datos públicos de gastos, sanciones, servidores y beneficiarios.",
        access: "público",
        data: ["Sanciones", "Pagos", "Servidores", "Beneficiarios", "Contratos"],
      },
      {
        name: "Imprensa Nacional — DOU",
        url: "https://www.gov.br/imprensanacional/pt-br",
        description: "Diario Oficial de la União: actos, contratos, avisos y publicaciones.",
        access: "público",
        data: ["Actos", "Contratos", "Avisos", "Publicaciones"],
      },
    ],
  },
  {
    country: "España",
    code: "ES",
    status: "En desarrollo",
    sources: [
      {
        name: "Agencia Tributaria",
        url: "https://www.agenciatributaria.gob.es/",
        description: "Consulta de situación censal y datos fiscales. Requiere certificado o Cl@ve.",
        access: "parcial",
        data: ["NIF", "Situación censal", "Domicilio fiscal", "Actividades"],
      },
      {
        name: "Catastro — Sede Electrónica",
        url: "https://www.sedecatastro.gob.es/",
        description: "Consulta y certificación de bienes inmuebles por dirección o referencia catastral.",
        access: "público",
        data: ["Referencia catastral", "Dirección", "Superficie", "Uso", "Año", "Titular (limitado)"],
      },
      {
        name: "BOE — Boletín Oficial del Estado",
        url: "https://www.boe.es/",
        description: "Leyes, nombramientos, anuncios y actos publicados en el BOE.",
        access: "público",
        data: ["Leyes", "Nombramientos", "Anuncios", "Actos"],
      },
      {
        name: "Seguridad Social",
        url: "https://www.seg-social.es/",
        description: "Vida laboral, prestaciones y situación de cotización. Requiere autenticación.",
        access: "parcial",
        data: ["Número de afiliación", "Vida laboral", "Prestaciones", "Cotizaciones"],
      },
    ],
  },
  {
    country: "México",
    code: "MX",
    status: "En desarrollo",
    sources: [
      {
        name: "RENAPO — Consulta de CURP",
        url: "https://www.gob.mx/curp/",
        description: "Consulta la CURP por nombre y datos de nacimiento o por CURP.",
        access: "público",
        data: ["CURP", "Nombre", "Fecha de nacimiento", "Sexo", "Entidad de nacimiento"],
      },
      {
        name: "SAT — Constancia de situación fiscal",
        url: "https://www.sat.gob.mx/portal/public/tramites/constancia-de-situacion-fiscal",
        description: "Constancia con RFC, régimen fiscal y domicilio. Requiere autenticación.",
        access: "parcial",
        data: ["RFC", "Régimen fiscal", "Domicilio fiscal", "Actividades"],
      },
      {
        name: "DOF — Diario Oficial de la Federación",
        url: "https://dof.gob.mx/",
        description: "Leyes, decretos, avisos y nombramientos publicados en el DOF.",
        access: "público",
        data: ["Leyes", "Decretos", "Avisos", "Nombramientos"],
      },
      {
        name: "IMSS — Consultas",
        url: "https://www.imss.gob.mx/",
        description: "Semanas cotizadas, prestaciones y datos laborales. Requiere CURP y autenticación.",
        access: "parcial",
        data: ["NSS", "Semanas cotizadas", "Prestaciones", "Datos laborales"],
      },
    ],
  },
];

function sourceBadge(access) {
  const kind = access === "público" ? "ok" : access === "pago" ? "bad" : "warn";
  return badge(access || "público", kind);
}

function renderPaises() {
  const cards = PAISES_INFO.map((item) => {
    const sourceCard = (source) => `<div class="subcard">
      <div class="subcard-head"><strong data-i18n-ignore>${link(source.url, source.name)}</strong>${sourceBadge(source.access)}</div>
      <div class="muted" data-i18n-ignore>${esc(source.description)}</div>
      ${(source.data || []).length ? `<div class="chips" data-i18n-ignore>${source.data.map((value) => chip(value)).join("")}</div>` : ""}
    </div>`;
    const [identity, ...others] = item.sources;
    const sources = item.sources.length
      ? `${identity ? `<div class="pais-group-label">Documento de identidad</div>${sourceCard(identity)}` : ""}${others.length ? `<div class="pais-group-label">Otras fuentes</div>${others.map(sourceCard).join("")}` : ""}`
      : '<div class="muted">Fuentes por agregar.</div>';
    const statusKind = item.status === "En desarrollo" ? "warn" : "neutral";
    return `<details class="fold pais-fold">
      <summary>
        <span class="pais-name">${esc(item.country)} <span class="muted">(${esc(item.code)})</span></span>
        <span class="pais-summary-right">${badge(item.status, statusKind)}<span class="pais-cta"></span></span>
      </summary>
      <div class="fold-body">${sources}</div>
    </details>`;
  }).join("");
  return (
    `<div class="subcard"><div class="subcard-head"><strong>Módulo en desarrollo</strong>${badge("Próximamente", "warn")}</div><div class="muted">Acá van a estar los diferentes países con sus respectivas páginas de OSINT para consultar datos públicos. Hacé clic en un país para ver las fuentes disponibles, para qué sirve cada una y qué información podés consultar: por ejemplo, SETI AFIP en Argentina para ver monotributo, situación fiscal y domicilio fiscal.</div></div>` +
    `<div class="chips">${badge("público", "ok")} ${badge("parcial", "warn")} ${badge("pago", "bad")}</div>` +
    sectionTitle("Países") +
    `<div class="pais-help">👆 Hacé clic en cada país para desplegar sus fuentes y ver qué datos podés consultar.</div>` +
    cards +
    note("Todavía no se consultan datos automáticamente: por ahora es un directorio de fuentes. Las fichas y enlaces se irán agregando y verificando en próximas versiones.")
  );
}

function openModule(name) {
  const def = MODULE_DEFS[name] || { group: "Utilidades", icon: "code", fields: [{ key: "target", label: "Objetivo", required: true }] };
  const meta = state.meta[name] || {};
  const unavailable = meta.available === false || def.unavailable === true;
  const unstable = meta.unstable === true || def.unstable === true;
  const badges = [
    unavailable ? badge("No utilizable", "bad") : "",
    unstable ? badge("Inestable", "warn") : "",
  ].filter(Boolean).join(" ");
  $("#module-title").textContent = meta.label || name;
  $("#module-desc").innerHTML = `${badges}${badges ? " " : ""}${esc(meta.description || "")}`;
  $("#module-icon").innerHTML = icon(def.icon);
  const form = $("#module-form");
  form.hidden = name === "paises";
  if (name === "paises") {
    form.innerHTML = "";
    $("#module-progress").classList.add("hidden");
    $("#module-summary").classList.add("hidden");
    $("#module-results").innerHTML = renderPaises();
    return;
  }
  const notice = unavailable
    ? `<div class="module-notice bad"><strong>No utilizable</strong><span>${esc(meta.unavailable_reason || "Este módulo no está disponible en esta versión.")}</span></div>`
    : unstable
      ? `<div class="module-notice warn"><strong>Inestable</strong><span>Este módulo es experimental: las opciones y resultados pueden cambiar.</span></div>`
      : "";
  form.innerHTML =
    notice +
    (def.upload ? dropZoneHtml(def.upload) : "") +
    def.fields.map(fieldHtml).join("") +
    `<button class="primary form-submit" type="submit">Ejecutar</button>`;
  const targetField = form.elements.namedItem(def.targetFrom || "target");
  if (targetField && state.lastTarget && !targetField.value && def.targetType !== "text") targetField.value = state.lastTarget;
  if (unavailable) {
    form.querySelectorAll("input, select, textarea, button").forEach((node) => { node.disabled = true; });
    const submit = form.querySelector('button[type="submit"]');
    if (submit) submit.textContent = "No disponible";
    form.onsubmit = (event) => {
      event.preventDefault();
      toast(meta.unavailable_reason || "Módulo no utilizable.");
    };
  } else {
    form.onsubmit = (event) => startModule(event, name, def, form);
    setupDropZone(form, def);
  }
  $("#module-progress").classList.add("hidden");
  $("#module-summary").classList.add("hidden");
  $("#module-results").innerHTML = "";
}

function dropZoneHtml(kind) {
  const pcap = kind === "pcap";
  return `<div class="drop-zone" data-upload-kind="${esc(kind)}" tabindex="0" role="button" aria-label="${pcap ? "Arrastrar un PCAP" : "Arrastrar un archivo"}">
    <input class="drop-input" type="file" ${pcap ? 'accept=".pcap"' : ""} hidden>
    <div class="drop-title">${pcap ? "Arrastrá un PCAP acá" : "Arrastrá un archivo acá"}</div>
    <div class="drop-copy">o hacé clic para elegirlo desde tu PC</div>
    <small>${pcap ? ".pcap clásico · " : ""}máximo 200 MB · se copia solo a tu equipo</small>
    <div class="drop-status" role="status"></div>
  </div>`;
}

function setupDropZone(form, def) {
  const zone = form.querySelector(".drop-zone");
  if (!zone || !def.upload) return;
  const input = zone.querySelector(".drop-input");
  const status = zone.querySelector(".drop-status");
  const openPicker = () => input?.click();
  zone.addEventListener("click", (event) => {
    if (event.target !== input) openPicker();
  });
  zone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openPicker();
    }
  });
  ["dragenter", "dragover"].forEach((type) => {
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      event.stopPropagation();
      zone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((type) => {
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      event.stopPropagation();
      zone.classList.remove("drag-over");
    });
  });
  zone.addEventListener("drop", (event) => {
    const file = event.dataTransfer?.files?.[0];
    if (file) uploadAndStart(form, def, file, zone, status);
  });
  input?.addEventListener("change", () => {
    const file = input.files?.[0];
    if (file) uploadAndStart(form, def, file, zone, status);
  });
}

async function uploadAndStart(form, def, file, zone, status) {
  if (def.upload === "pcap" && !/\.pcap$/i.test(file.name || "")) {
    toast("Para PCAP elegí un archivo .pcap.");
    return;
  }
  const button = form.querySelector('button[type="submit"]');
  if (button) button.disabled = true;
  zone.classList.add("uploading");
  if (status) status.textContent = "Cargando archivo…";
  try {
    const uploaded = await api.uploadFile(file, def.upload);
    const target = form.elements.namedItem(def.targetFrom || "target");
    if (target) target.value = uploaded.path;
    if (status) status.textContent = `${uploaded.name} listo`;
    toast(`Archivo cargado: ${uploaded.name}`);
    if (typeof form.requestSubmit === "function") form.requestSubmit();
    else form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
  } catch (error) {
    if (status) status.textContent = "";
    toast(error.message || "No se pudo cargar el archivo.");
  } finally {
    zone.classList.remove("uploading");
    if (button) button.disabled = false;
  }
}

function collect(form, def) {
  const targetNode = form.elements.namedItem(def.targetFrom || "target");
  const target = targetNode ? targetNode.value.trim() : "";
  const options = {};
  def.fields.forEach((field) => {
    if (field.key === (def.targetFrom || "target")) return;
    const node = form.elements.namedItem(field.key);
    if (!node) return;
    if (field.type === "checkbox") {
      options[field.key] = node.checked;
    } else if (field.type === "number") {
      if (node.value !== "") options[field.key] = Number(node.value);
    } else if (node.value.trim() !== "") {
      options[field.key] = node.value.trim();
    }
  });
  return { target, options };
}

async function startModule(event, name, def, form) {
  event.preventDefault();
  const meta = state.meta[name] || {};
  if (meta.available === false || def.unavailable === true) {
    toast(meta.unavailable_reason || "Módulo no utilizable.");
    return;
  }
  const { target, options } = collect(form, def);
  if (!target) {
    toast("Introduce un objetivo.");
    return;
  }
  state.scope = "module";
  state.lastTarget = target;
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const created = await api.start({
      target,
      mode: "fast",
      modules: [name],
      options,
      target_type: def.targetType || undefined,
    });
    begin(created, "module");
  } catch (error) {
    toast(error.message || "No se pudo iniciar el módulo.");
  } finally {
    button.disabled = false;
  }
}

async function startAuto(event) {
  event.preventDefault();
  const target = $("#auto-input").value.trim();
  if (!target) {
    toast("Introduce un objetivo.");
    return;
  }
  const button = $("#auto-submit");
  button.disabled = true;
  state.scope = "auto";
  state.lastTarget = target;
  try {
    const detected = await api.detect(target);
    const created = await api.start({
      target,
      mode: $("#auto-mode").value,
      include_dorks: $("#auto-dorks").checked,
    });
    begin(created, "auto");
    toast(`Objetivo detectado: ${detected.target.type} · ${created.modules.length} módulos`);
  } catch (error) {
    toast(error.message || "No se pudo iniciar la investigación.");
  } finally {
    button.disabled = false;
  }
}

function begin(created, scope) {
  stopLive();
  state.scope = scope;
  state.investigationId = created.id;
  state.cards = new Map();
  const refs = activeScope();
  $(refs.feed).innerHTML = "";
  $(refs.summary).classList.add("hidden");
  if (refs.empty) $(refs.empty).classList.add("hidden");

  const progress = $(refs.progress);
  progress.classList.remove("hidden");
  progress.innerHTML = `
    <div class="progress-head">
      <div><strong>Investigación #${esc(created.id)}</strong><span> · ${esc(created.target_type)}</span></div>
      <div class="progress-actions"><button class="ghost-btn" type="button" data-cancel>Cancelar</button></div>
    </div>
    <ol>${(created.modules || []).map((name) => `<li class="step" data-module="${esc(name)}"><span class="step-dot">•</span><span>${esc(moduleLabel(name))}</span><span class="step-time"></span></li>`).join("")}</ol>`;
  progress.querySelector("[data-cancel]")?.addEventListener("click", () => cancelInvestigation(created.id));
  if (!created.modules || !created.modules.length) {
    toast("No hay módulos compatibles.");
    return;
  }
  connect(created.id);
}

function connect(id) {
  state.stream = subscribe(id, (type, payload) => {
    if (type === "module.started") {
      updateStep(payload.module, "running");
    } else if (type === "module.finished") {
      updateStep(payload.result?.module || payload.module, payload.result?.status || "error", payload.result?.duration_ms);
      if (payload.result) appendResult(payload.result);
    } else if (type === "investigation.started") {
      const list = payload.modules || [];
      const steps = list.map((name) => `<li class="step" data-module="${esc(name)}"><span class="step-dot">•</span><span>${esc(moduleLabel(name))}</span><span class="step-time"></span></li>`).join("");
      const ol = $(`${activeScope().progress} ol`);
      if (ol && steps && ol.children.length === 0) ol.innerHTML = steps;
    } else if (type === "investigation.cancel_requested") {
      toast("Cancelación solicitada…");
    } else if (type === "investigation.finished" || type === "investigation.error") {
      refreshInvestigation(id, true);
    } else if (type === "end") {
      stopLive();
    } else if (type === "stream.error") {
      startPolling(id);
    }
  });
}

function startPolling(id) {
  if (state.poll) return;
  const tick = async () => {
    try {
      const data = await api.get(id);
      const investigation = data.investigation;
      applyInvestigation(investigation);
      if (TERMINAL.has(investigation.status)) stopLive();
    } catch {
      stopLive();
    }
  };
  tick();
  state.poll = setInterval(tick, 1500);
}

async function refreshInvestigation(id, terminalHint = false) {
  try {
    const data = await api.get(id);
    applyInvestigation(data.investigation);
    if (terminalHint || TERMINAL.has(data.investigation.status)) {
      setTimeout(stopLive, 50);
    }
  } catch {
    if (terminalHint) stopLive();
  }
}

function applyInvestigation(investigation) {
  (investigation.modules || []).forEach((module) => {
    updateStep(module.module, module.status, module.duration_ms);
    if (module.status !== "queued" && module.status !== "running") appendResult({ ...module, target: investigation.target, target_type: investigation.target_type });
  });
  if (TERMINAL.has(investigation.status)) {
    renderSummary(investigation);
    appendIntel(investigation);
    const refs = activeScope();
    const cancel = $(`${refs.progress} [data-cancel]`);
    if (cancel) cancel.classList.add("hidden");
  }
}

function appendIntel(investigation) {
  const refs = activeScope();
  const feed = $(refs.feed);
  if (!feed) return;
  const existing = feed.querySelector(".intel-card");
  const html = renderIntel(investigation);
  if (!html) {
    existing?.remove();
    return;
  }
  const template = document.createElement("template");
  template.innerHTML = html.trim();
  const card = template.content.firstElementChild;
  if (!card) return;
  if (existing) existing.replaceWith(card);
  else feed.insertBefore(card, feed.firstChild);
  bindGraphInteractions(card);
}

function updateStep(module, status, duration) {
  if (!module) return;
  const step = $(`${activeScope().progress} .step[data-module="${module}"]`);
  if (!step) return;
  step.classList.remove("running", "done", "error", "cancelled");
  if (status === "running") step.classList.add("running");
  else if (status === "ok" || status === "partial") step.classList.add("done");
  else if (status === "error") step.classList.add("error");
  else if (status === "cancelled") step.classList.add("cancelled");
  const time = step.querySelector(".step-time");
  if (time && duration != null) time.textContent = formatMs(duration);
}

function resultCardHtml(result, withCopy = false) {
  const module = result.module || "module";
  const label = moduleLabel(module);
  const body = result.status === "error"
    ? `<div class="error-box">${esc((result.errors || []).map((item) => item.message).join(" · ") || "El módulo falló.")}</div>${result.data && Object.keys(result.data).length ? `<div class="note">${codeBlock(JSON.stringify(result.data, null, 2))}</div>` : ""}`
    : renderModule(module, result.data || {});
  const extraErrors = result.status !== "error" && (result.errors || []).length
    ? warnList(result.errors.map((item) => `${item.code}: ${item.message}`))
    : "";
  const warnings = result.warnings || [];
  const warningHtml = warnings.length && !(result.data && Array.isArray(result.data.warnings))
    ? warnList(warnings)
    : "";
  return `<article class="result-card ${result.status === "error" ? "is-error" : ""}" data-module="${esc(module)}">
    <header class="result-head">
      <div class="result-title"><span class="r-icon">${icon(moduleIcon(module))}</span><div><h3>${esc(label)}</h3><span>${esc(result.target || "")}</span></div></div>
      <div class="result-meta">${statusBadge(result.status || "ok")}<span class="time">${formatMs(result.duration_ms)}</span>${withCopy ? '<button class="icon-btn" type="button" data-copy-json title="Copiar JSON">⧉</button>' : ""}</div>
    </header>
    <div class="result-body">${body}${extraErrors}${warningHtml}</div>
  </article>`;
}

function appendResult(result) {
  const refs = activeScope();
  const feed = $(refs.feed);
  if (!feed) return;
  const template = document.createElement("template");
  template.innerHTML = resultCardHtml(result, true).trim();
  const card = template.content.firstElementChild;
  card.querySelector("[data-copy-json]")?.addEventListener("click", () => copyText(JSON.stringify(result, null, 2)));
  const existing = state.cards.get(result.module);
  if (existing) existing.replaceWith(card);
  else feed.appendChild(card);
  state.cards.set(result.module, card);
}

function renderSummary(investigation) {
  const refs = activeScope();
  const target = $(refs.summary);
  if (!target) return;
  const kind = investigation.status === "completed" ? "good" : investigation.status === "partial" || investigation.status === "cancelled" ? "warn" : "bad";
  const modules = investigation.modules || [];
  const failed = modules.filter((module) => module.status === "error").length;
  const noun = modules.length === 1 ? "módulo" : "módulos";
  target.className = `summary ${kind}`;
  target.innerHTML = `
    <span class="summary-title">${statusBadge(investigation.status)}</span>
    <span class="summary-meta">${modules.length} ${noun} · ${failed} con error · ${formatMs(investigation.duration_ms)}</span>
    <span class="summary-meta">${investigation.id ? `#${esc(investigation.id)}` : ""}</span>
    ${investigation.id ? `<span class="chips"><a class="ghost-btn" href="${api.exportUrl(investigation.id, "md")}" download>Markdown</a><a class="ghost-btn" href="${api.exportUrl(investigation.id, "json")}" download>JSON</a><a class="ghost-btn" href="${api.exportUrl(investigation.id, "csv")}" download>CSV</a><a class="ghost-btn" href="${api.printUrl(investigation.id)}" target="_blank" rel="noopener noreferrer">PDF</a>${investigation.previous_id ? '<button class="ghost-btn" type="button" data-compare>Comparar con anterior</button>' : ""}</span>` : ""}`;
  target.classList.remove("hidden");
  target.querySelector("[data-compare]")?.addEventListener("click", () => compareInvestigation(investigation.id));
}

async function compareInvestigation(id) {
  try {
    const data = await api.compare(id);
    if (!data.previous_id) {
      toast(data.note || "No hay una investigación anterior para comparar.");
      return;
    }
    const rows = (data.changes || []).map((change) => [
      `<code>${esc(change.path)}</code>`,
      badge(change.kind === "added" ? "Añadido" : change.kind === "removed" ? "Quitado" : "Cambiado", change.kind === "added" ? "ok" : change.kind === "removed" ? "bad" : "warn"),
      `<code>${esc(JSON.stringify(change.old))}</code>`,
      `<code>${esc(JSON.stringify(change.new))}</code>`,
    ]);
    const body = rows.length
      ? table(["Campo", "Tipo", "Antes", "Ahora"], rows)
      : empty("Sin cambios en los datos.");
    openModal(`Comparar #${data.previous_id} → #${data.current_id}`, "Historial", body + (data.truncated ? note("La lista se recortó a 200 cambios.") : ""));
  } catch (error) {
    toast(error.message || "No se pudo comparar.");
  }
}

async function cancelInvestigation(id) {
  try {
    const data = await api.cancel(id);
    toast(data.message || "Cancelación solicitada.");
  } catch (error) {
    toast(error.message || "No se pudo cancelar.");
  }
}

/* history */
async function loadHistory(reset = true) {
  if (reset) {
    state.historyOffset = 0;
    state.historyItems = [];
    $("#history-list").innerHTML = '<div class="history-empty">Cargando…</div>';
  }
  const form = $("#history-filters");
  const filters = Object.fromEntries(new FormData(form).entries());
  try {
    const data = await api.list({ ...filters, limit: 50, offset: state.historyOffset });
    state.historyTotal = data.total;
    if (reset) $("#history-list").innerHTML = "";
    if (!data.items.length && reset) {
      $("#history-list").innerHTML = '<div class="history-empty">No hay investigaciones para estos filtros.</div>';
    }
    state.historyItems.push(...data.items);
    data.items.forEach((item) => $("#history-list").append(historyRow(item)));
    const more = $("#history-more");
    more.classList.toggle("hidden", state.historyOffset + data.items.length >= data.total);
  } catch (error) {
    if (reset) $("#history-list").innerHTML = `<div class="history-empty">${esc(error.message)}</div>`;
  }
}

function historyRow(item) {
  const row = document.createElement("div");
  row.className = "history-row";
  const modules = (item.modules || []).join(", ") || "—";
  row.innerHTML = `
    <span class="h-date">${esc(formatDate(item.created_at))}</span>
    <span class="h-type">${badge(item.target_type, "info")}</span>
    <span class="h-target" data-open="${esc(item.id)}" title="Abrir investigación">${esc(item.target)}</span>
    <span class="h-modules">${esc(modules)}</span>
    <span class="h-ms">${formatMs(item.duration_ms)}</span>
    <span class="h-actions">
      <button type="button" data-open="${esc(item.id)}">Ver</button>
      <a href="${api.exportUrl(item.id, "md")}" download>MD</a>
      <a href="${api.exportUrl(item.id, "json")}" download>JSON</a>
      <a href="${api.exportUrl(item.id, "csv")}" download>CSV</a>
      <a href="${api.printUrl(item.id)}" target="_blank" rel="noopener noreferrer">PDF</a>
      <button type="button" data-delete="${esc(item.id)}">Eliminar</button>
    </span>`;
  row.querySelectorAll("[data-open]").forEach((node) => node.addEventListener("click", () => openHistory(item.id)));
  row.querySelector("[data-delete]")?.addEventListener("click", () => deleteHistory(item.id));
  return row;
}

async function openHistory(id) {
  try {
    const data = await api.get(id);
    const investigation = data.investigation;
    const compare = investigation.previous_id
      ? `<div class="chips"><button class="ghost-btn" type="button" id="history-compare">Comparar con #${esc(investigation.previous_id)}</button></div>`
      : "";
    const body = [
      compare,
      renderSummaryHtml(investigation),
      renderIntel(investigation),
      ...(investigation.modules || []).map((module) => resultCardHtml({ ...module, target: investigation.target })),
    ].join("");
    openModal(`Investigación #${investigation.id}`, `${investigation.target_type} · ${formatDate(investigation.created_at)}`, body, investigation);
    bindGraphInteractions(document.querySelector("#modal .intel-card"));
    $("#history-compare")?.addEventListener("click", () => compareInvestigation(investigation.id));
  } catch (error) {
    toast(error.message || "No se pudo abrir la investigación.");
  }
}

function renderSummaryHtml(investigation) {
  const kind = investigation.status === "completed" ? "good" : investigation.status === "partial" || investigation.status === "cancelled" ? "warn" : "bad";
  const modules = investigation.modules || [];
  const noun = modules.length === 1 ? "módulo" : "módulos";
  return `<div class="summary ${kind}"><span class="summary-title">${statusBadge(investigation.status)}</span><span class="summary-meta">${modules.length} ${noun} · ${formatMs(investigation.duration_ms)}</span><span class="summary-meta">${esc(investigation.mode || "")}</span></div>`;
}

async function deleteHistory(id) {
  if (!window.confirm(translateText("¿Eliminar esta investigación y sus resultados?"))) return;
  try {
    await api.remove(id);
    toast("Investigación eliminada.");
    loadHistory(true);
  } catch (error) {
    toast(error.message || "No se pudo eliminar.");
  }
}

/* settings */
async function renderSettings() {
  const container = $("#settings-content");
  container.innerHTML = '<div class="history-empty">Cargando configuración…</div>';
  try {
    const [configData, health] = await Promise.all([api.config(), api.health()]);
    const config = configData.config;
    const cards = [
      ["Aplicación", `${config.app_name} ${config.version}`, "Nombre y versión centralizados en branding."],
      ["Escucha", `${config.host}:${config.port}`, "Loopback por defecto."],
      ["Datos", config.data_dir, "Directorio dinámico según el sistema."],
      ["Base de datos", config.db_path, "SQLite con WAL y borrado en cascada."],
      ["Concurrencia", String(config.max_workers), "Módulos simultáneos por investigación."],
      ["Timeout módulo", `${config.module_timeout} s`, "Límite por módulo."],
      ["Timeout HTTP", `${config.http_timeout} s`, "Límite por petición."],
      ["Respuesta máxima", `${Number(config.max_response_bytes).toLocaleString(locale())} bytes`, "Corte de cuerpos y descompresión."],
      ["Reintentos", String(config.retries), "GET/HEAD con backoff y Retry-After."],
      ["Rate limit", `${config.rate_limit_per_second}/s por host`, "Protección de fuentes."],
      ["GitHub token", config.github_configured ? "Configurado" : "No configurado", "Solo variable de entorno."],
      ["Acceso remoto", config.auth_required ? "Token requerido" : "No habilitado", "No exponer a Internet."],
      ["Historial", String(health.history_count ?? 0), "Investigaciones guardadas."],
      ["Investigaciones activas", String(health.active_investigations ?? 0), "En ejecución ahora."],
    ];
    container.innerHTML = cards.map(([label, value, hint]) => `<div class="setting-card"><div class="s-label">${esc(label)}</div><div class="s-value" title="${esc(value)}">${esc(value)}</div><div class="s-hint">${esc(hint)}</div></div>`).join("") +
      `<div class="settings-actions">
        <button class="primary" id="copy-diagnostics" type="button">Copiar diagnóstico</button>
        <button class="danger-btn" id="stop-Docket" type="button">Detener Docket</button>
      </div>`;
    $("#copy-diagnostics").addEventListener("click", async () => {
      try {
        const data = await api.diagnostics();
        await copyText(data.text);
      } catch (error) {
        toast(error.message || "No se pudo generar el diagnóstico.");
      }
    });
    $("#stop-Docket").addEventListener("click", async () => {
      if (!window.confirm(translateText("¿Detener Docket? Se cierra el servidor y el dashboard deja de funcionar hasta que lo abras de nuevo."))) return;
      try {
        await api.shutdown();
        toast("Docket se está deteniendo. Podés cerrar esta pestaña.");
      } catch (error) {
        toast(error.message || "No se pudo detener Docket.");
      }
    });
  } catch (error) {
    container.innerHTML = `<div class="history-empty">${esc(error.message)}</div>`;
  }
}

/* modal */
function openModal(title, kicker, body, investigation = null) {
  $("#modal-title").textContent = title;
  $("#modal-kicker").textContent = kicker;
  $("#modal-body").innerHTML = body;
  const md = $("#modal-export-md");
  const json = $("#modal-export-json");
  const csv = $("#modal-export-csv");
  const pdf = $("#modal-export-pdf");
  const copy = $("#modal-copy");
  state.modalInvestigation = investigation;
  if (investigation) {
    md.href = api.exportUrl(investigation.id, "md");
    json.href = api.exportUrl(investigation.id, "json");
    csv.href = api.exportUrl(investigation.id, "csv");
    pdf.href = api.printUrl(investigation.id);
    md.classList.remove("hidden");
    json.classList.remove("hidden");
    csv.classList.remove("hidden");
    pdf.classList.remove("hidden");
    copy?.classList.remove("hidden");
  } else {
    md.classList.add("hidden");
    json.classList.add("hidden");
    csv.classList.add("hidden");
    pdf.classList.add("hidden");
    copy?.classList.add("hidden");
  }
  $("#modal").classList.remove("hidden");
}

function closeModal() {
  $("#modal").classList.add("hidden");
  state.modalInvestigation = null;
}

/* events */
function bind() {
  $("#auto-form").addEventListener("submit", startAuto);
  $$("[data-example]").forEach((button) => {
    button.addEventListener("click", () => {
      $("#auto-input").value = button.dataset.example;
      $("#auto-input").focus();
    });
  });
  $("#new-investigation").addEventListener("click", () => setView("auto"));
  $("#history-link").addEventListener("click", () => setView("history"));
  $("#settings-link").addEventListener("click", () => setView("settings"));
  $("#theme-toggle").addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
  });
  $("#brand").addEventListener("click", (event) => {
    event.preventDefault();
    setView("auto");
  });
  $("#nav").addEventListener("click", (event) => {
    const auto = event.target.closest('[data-view="auto"]');
    if (auto) {
      setView("auto");
      return;
    }
    const button = event.target.closest("[data-module]");
    if (button) setView("module", button.dataset.module);
  });
  $("#history-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    loadHistory(true);
  });
  $("#history-clear").addEventListener("click", async () => {
    if (!window.confirm(translateText("¿Vaciar todo el historial? Esta acción no se puede deshacer."))) return;
    try {
      await api.clear();
      toast("Historial vaciado.");
      loadHistory(true);
    } catch (error) {
      toast(error.message || "No se pudo vaciar.");
    }
  });
  $("#history-more").addEventListener("click", () => {
    state.historyOffset += 50;
    loadHistory(false);
  });
  $("#global-search").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const value = event.target.value.trim();
    if (!value) return;
    event.preventDefault();
    const queryInput = $("#history-filters").elements.namedItem("q");
    if (queryInput) queryInput.value = value;
    setView("history");
    loadHistory(true);
  });
  $("#modal-close").addEventListener("click", closeModal);
  $("#modal-copy").addEventListener("click", () => {
    if (state.modalInvestigation) copyText(JSON.stringify(state.modalInvestigation, null, 2));
  });
  $("#modal").addEventListener("click", (event) => {
    if (event.target === $("#modal")) closeModal();
  });
  document.addEventListener("click", (event) => {
    const copy = event.target.closest("[data-copy-pre]");
    if (copy) {
      const pre = copy.parentElement?.querySelector("pre");
      if (pre) copyText(pre.textContent || "");
      return;
    }

  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeModal();
      return;
    }
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      event.preventDefault();
      if (state.view === "auto") $("#auto-input").focus();
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      $("#global-search").focus();
    }
  });
  window.addEventListener("beforeunload", stopLive);
}

async function checkUpdate() {
  try {
    const data = await api.update();
    if (!data.update_available) return;
    const banner = $("#update-banner");
    banner.innerHTML = `<span>Nueva versión <strong>${esc(data.latest)}</strong> disponible.</span>
      <a href="${esc(data.url)}" target="_blank" rel="noopener noreferrer">Ver release ↗</a>
      <button class="ghost-btn" type="button" aria-label="Cerrar aviso">×</button>`;
    banner.classList.remove("hidden");
    banner.querySelector("button").addEventListener("click", () => banner.classList.add("hidden"));
  } catch {
    // Sin internet o API de GitHub limitada: no molestar.
  }
}

function applyTheme(theme) {
  const light = theme === "light";
  document.documentElement.dataset.theme = light ? "light" : "dark";
  const toggle = $("#theme-toggle");
  if (toggle) {
    toggle.setAttribute("aria-pressed", light ? "true" : "false");
    $("#theme-icon").textContent = light ? "🌙" : "☀";
    $("#theme-label").textContent = light ? "Tema oscuro" : "Tema claro";
  }
  try {
    localStorage.setItem("Docket-theme", light ? "light" : "dark");
  } catch {
    // localStorage bloqueado.
  }
}

async function init() {
  bind();
  let savedTheme = "dark";
  try {
    savedTheme = localStorage.getItem("Docket-theme") || "dark";
  } catch {
    savedTheme = "dark";
  }
  applyTheme(savedTheme);
  await loadMeta();
  refreshHealth();
  checkUpdate();
  setInterval(refreshHealth, 30000);
  setView("auto");
}

document.addEventListener("DOMContentLoaded", init);
