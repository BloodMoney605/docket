/* Utilidades de renderizado seguro. Todo dato externo se escapa. */

import { getLang } from "./i18n.js";

function locale() {
  return getLang() === "en" ? "en-US" : "es-ES";
}

const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ENTITIES[char]);
}

export function safeUrl(value) {
  try {
    const url = new URL(String(value));
    if (url.protocol === "http:" || url.protocol === "https:") return url.href;
  } catch {
    return "";
  }
  return "";
}

export function link(url, text) {
  const safe = safeUrl(url);
  if (!safe) return esc(text || url);
  return `<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${esc(text || url)}</a>`;
}

export function badge(text, kind = "neutral") {
  return `<span class="badge ${esc(kind)}">${esc(text)}</span>`;
}

export function chip(text, kind = "") {
  return `<span class="chip ${esc(kind)}">${esc(text)}</span>`;
}

export function chips(values, kind = "") {
  if (!values || !values.length) return `<span class="muted">—</span>`;
  return `<div class="chips">${values.map((value) => chip(value, kind)).join("")}</div>`;
}

export function typeBadge(text) {
  return `<span class="type-badge">${esc(text)}</span>`;
}

export function statusBadge(status) {
  const map = {
    ok: ["OK", "ok"],
    completed: ["Completado", "ok"],
    partial: ["Parcial", "warn"],
    error: ["Error", "bad"],
    failed: ["Fallido", "bad"],
    cancelled: ["Cancelado", "warn"],
    running: ["En curso", "info"],
    queued: ["Pendiente", "neutral"],
    found: ["Encontrado", "ok"],
    uncertain: ["Incierto", "warn"],
    not_found: ["No encontrado", "neutral"],
  };
  const [label, kind] = map[status] || [status || "—", "neutral"];
  return badge(label, kind);
}

function value(v, isHtml = false) {
  if (v === null || v === undefined || v === "") return `<span class="muted">—</span>`;
  if (isHtml) return v;
  if (Array.isArray(v)) return chips(v);
  if (typeof v === "boolean") return badge(v ? "Sí" : "No", v ? "ok" : "neutral");
  if (typeof v === "object") return `<code>${esc(JSON.stringify(v))}</code>`;
  return esc(v);
}

export function kv(rows) {
  const filtered = rows.filter(Boolean);
  if (!filtered.length) return "";
  return `<dl class="kv">${filtered
    .map(([label, val, isHtml]) => `<div><dt>${esc(label)}</dt><dd>${value(val, isHtml)}</dd></div>`)
    .join("")}</dl>`;
}

export function metrics(items) {
  return `<div class="metrics">${items
    .map(
      (item) => `<div class="metric ${esc(item.kind || "")}">
        <div class="m-label">${esc(item.label)}</div>
        <div class="m-value ${item.small ? "small" : ""}">${item.html !== undefined ? item.html : value(item.value)}</div>
        ${item.hint ? `<div class="m-hint">${esc(item.hint)}</div>` : ""}
      </div>`
    )
    .join("")}</div>`;
}

export function table(headers, rows, rowAttributes = []) {
  if (!rows || !rows.length) return "";
  return `<div class="table-wrap"><table class="data"><thead><tr>${headers
    .map((header) => `<th>${esc(header)}</th>`)
    .join("")}</tr></thead><tbody>${rows
    .map((row, index) => `<tr ${rowAttributes[index] || ""}>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`)
    .join("")}</tbody></table></div>`;
}

export function warnList(items, bad = false) {
  if (!items || !items.length) return "";
  return `<ul class="warn-list">${items
    .map((item) => `<li class="${bad ? "bad" : ""}">${esc(item)}</li>`)
    .join("")}</ul>`;
}

export function note(text) {
  return text ? `<div class="note">${esc(text)}</div>` : "";
}

export function sectionTitle(text) {
  return `<div class="section-title">${esc(text)}</div>`;
}

export function codeBlock(text) {
  return `<div class="code-block"><button class="copy-mini" type="button" data-copy-pre>copiar</button><pre class="code">${esc(text)}</pre></div>`;
}

export function fold(summary, html, open = false) {
  return `<details class="fold" ${open ? "open" : ""}><summary>${esc(summary)}</summary><div class="fold-body">${html}</div></details>`;
}

export function empty(text) {
  return `<div class="empty-mini">${esc(text)}</div>`;
}

function json(data) {
  return codeBlock(JSON.stringify(data, null, 2));
}

function date(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleString(locale(), { dateStyle: "medium", timeStyle: "short" });
}

function initials(text) {
  const parts = String(text || "").replace(/[@._-]+/g, " ").trim().split(/\s+/).filter(Boolean);
  return `${(parts[0]?.[0] || "?").toUpperCase()}${(parts[1]?.[0] || "").toUpperCase()}`;
}

function profileCard(profile, { facts = [], extra = "", fallback = "", url = "" } = {}) {
  const avatar = safeUrl(profile.avatar || "");
  const name = profile.name || profile.username || fallback || "Sin nombre público";
  const profileUrl = safeUrl(url || profile.url || "");
  const cleanFacts = facts.filter(Boolean);
  const country = getLang() === "en" ? profile.country : profile.country_es || profile.country;
  const countryLabel = getLang() === "en" ? "Country" : "País";
  if (country) {
    cleanFacts.unshift(`${countryLabel}: ${country}${profile.country_code ? ` (${profile.country_code})` : ""}`);
  } else {
    cleanFacts.unshift(`${countryLabel}: ${getLang() === "en" ? "not declared" : "no declarado"}`);
  }
  const nameHtml = profileUrl ? link(profileUrl, name) : esc(name);
  const avatarHtml = avatar
    ? `<img class="profile-avatar" src="${esc(avatar)}" alt="Avatar de ${esc(name)}" referrerpolicy="no-referrer">`
    : `<div class="profile-avatar placeholder">${esc(initials(name))}</div>`;
  return `<div class="profile-card">
    ${profileUrl ? `<a href="${esc(profileUrl)}" target="_blank" rel="noopener noreferrer" aria-label="Abrir perfil de ${esc(name)}">${avatarHtml}</a>` : avatarHtml}
    <div class="profile-copy">
      <div class="profile-name">${nameHtml}${profile.username ? ` <span class="muted">@${esc(profile.username)}</span>` : ""}</div>
      ${profile.bio ? `<div class="profile-bio">${esc(profile.bio)}</div>` : ""}
      ${cleanFacts.length ? `<div class="chips">${cleanFacts.map((fact) => chip(fact)).join("")}</div>` : ""}
      ${extra}
    </div>
  </div>`;
}

function dns(data) {
  const rows = Object.entries(data.records || {})
    .filter(([, values]) => values && values.length)
    .map(([rtype, values]) => [
      typeBadge(rtype),
      values
        .map((item) => `<code>${esc(item.value)}</code>${item.ttl != null ? `<span class="ttl">TTL ${esc(item.ttl)}</span>` : ""}`)
        .join("<br>"),
    ]);
  return (
    metrics([
      { label: "Direcciones", value: (data.addresses || []).length },
      { label: "Tipos con datos", value: rows.length },
      { label: "Dominio", value: data.domain, small: true },
    ]) +
    (rows.length ? table(["Tipo", "Valor"], rows) : empty("Sin registros DNS.")) +
    (data.addresses && data.addresses.length ? sectionTitle("Direcciones") + chips(data.addresses) : "")
  );
}

function rdap(data) {
  const events = data.events || {};
  const status = (data.status || []).map((item) => chip(item));
  const entities = (data.entities || [])
    .map((entity) => {
      const roles = (entity.roles || []).join(", ");
      const facts = [
        entity.name ? `name: ${entity.name}` : "",
        entity.org ? `org: ${entity.org}` : "",
        entity.email ? `email: ${entity.email}` : "",
        entity.phone ? `phone: ${entity.phone}` : "",
      ].filter(Boolean).join(" · ");
      return `<div class="subcard"><div class="subcard-head"><strong>${esc(roles || "entidad")}</strong></div><div class="muted">${esc(facts || "sin datos públicos")}</div></div>`;
    })
    .join("");
  return (
    metrics([
      { label: "Tipo", value: data.kind, small: true },
      { label: "Registrador", value: data.registrar || data.name || "—", small: true },
      { label: "Creado", value: date(events.registration), small: true },
      { label: "Expira", value: date(events.expiration), small: true },
    ]) +
    kv([
      ["Handle", data.handle],
      ["Estado", status.length ? status.join(" ") : "—", true],
      ["Nameservers", (data.nameservers || []).join(", ") || "—"],
      ["Abuso", data.abuse_email || "—"],
      ["DNSSEC", data.dnssec],
      data.kind === "ip" ? ["Red", `${data.start_address || "?"} – ${data.end_address || "?"}`] : null,
      data.kind === "ip" ? ["País", data.country || "—"] : null,
    ]) +
    (entities ? sectionTitle("Entidades") + fold("Ver contactos públicos", entities) : "")
  );
}

function subdomains(data) {
  const rows = (data.hosts || []).map((item) => [
    link(`https://${item.host}`, item.host),
    (item.ips || []).map((ip) => `<code>${esc(ip)}</code>`).join("<br>") || '<span class="muted">sin A</span>',
    (item.sources || []).map((source) => chip(source)).join(" "),
  ]);
  return (
    metrics([
      { label: "Total", value: data.total || 0 },
      { label: "Mostrados", value: data.shown || 0 },
      { label: "crt.sh", value: (data.sources || {})["crt.sh"] || 0 },
      { label: "Diccionario", value: (data.sources || {}).dns || 0 },
    ]) +
    (rows.length ? table(["Host", "IPs", "Fuentes"], rows) : empty("Sin subdominios encontrados.")) +
    (data.notes || []).map(note).join("")
  );
}

function tls(data) {
  const days = data.days_left;
  const daysKind = days == null ? "" : days < 0 ? "bad" : days <= 30 ? "warn" : "good";
  const san = data.san || [];
  return (
    metrics([
      { label: "Validación", value: data.verified ? "Verificado" : "No verificado", kind: data.verified ? "good" : "bad", small: true },
      { label: "Días restantes", value: days == null ? "—" : days, kind: daysKind },
      { label: "TLS", value: data.tls_version || "—", small: true },
      { label: "Cifrado", value: `${data.cipher?.name || "—"} (${data.cipher?.bits || "?"} bits)`, small: true },
    ]) +
    kv([
      ["Sujeto", data.common_name || data.subject?.commonName],
      ["Organización", data.organization || data.subject?.organizationName],
      ["Emisor", data.issuer?.commonName || data.issuer?.organizationName],
      ["Válido desde", date(data.not_before)],
      ["Válido hasta", date(data.not_after)],
      ["Serial", data.serial],
      ["SHA-256", data.sha256 ? `<code>${esc(data.sha256)}</code>` : "—", true],
    ]) +
    (san.length ? sectionTitle("SAN") + (san.length > 12 ? fold(`${san.length} nombres`, `<div class="chips">${san.map((item) => chip(item)).join("")}</div>`) : `<div class="chips">${san.map((item) => chip(item)).join("")}</div>`) : "") +
    warnList(data.warnings || [])
  );
}

function http(data) {
  const score = data.security_score || 0;
  const checks = (data.security_checks || []).map((check) => [
    check.present ? badge("Sí", "ok") : badge("No", "bad"),
    esc(check.name),
    `<span class="num">${check.points}/${check.max_points}</span>`,
    check.value ? `<code>${esc(check.value)}</code>` : `<span class="muted">${esc(check.fix)}</span>`,
  ]);
  const redirects = (data.redirects || []).map((item) => [
    `<span class="num">${esc(item.status)}</span>`,
    link(item.from),
    link(item.to),
  ]);
  const cookies = (data.cookies || []).map((cookie) => [
    `<code>${esc(cookie.name)}</code>`,
    cookie.secure ? badge("Secure", "ok") : badge("Sin Secure", "bad"),
    cookie.httponly ? badge("HttpOnly", "ok") : badge("Sin HttpOnly", "warn"),
    esc(cookie.samesite || "—"),
  ]);
  const headers = Object.entries(data.headers || {}).slice(0, 120).map(([name, values]) => [
    `<code>${esc(name)}</code>`,
    esc((values || []).join(", ").slice(0, 300)),
  ]);
  return (
    `<div class="score-row"><div class="score-value">${esc(score)}<small>/100</small></div><div class="score-copy"><strong>Configuración HTTP</strong><span>HTTPS + HSTS + CSP + X-Frame-Options + X-Content-Type-Options + Referrer-Policy.</span><progress class="score-bar" max="100" value="${esc(score)}"></progress></div></div>` +
    metrics([
      { label: "Estado", value: data.status, small: true },
      { label: "HTTPS", value: data.https ? "Sí" : "No", kind: data.https ? "good" : "bad", small: true },
      { label: "Servidor", value: data.server || "—", small: true },
      { label: "Tamaño", value: `${data.content_length || 0} B`, small: true },
    ]) +
    kv([
      ["URL final", link(data.final_url), true],
      ["Tipo", data.content_type || "—"],
      ["Título", data.title || "—"],
      ["Descripción", data.description || "—"],
      ["Formularios", `${data.forms || 0} (${data.password_inputs || 0} con contraseña)`],
    ]) +
    (checks.length ? sectionTitle("Políticas de seguridad") + table(["OK", "Cabecera", "Puntos", "Valor / recomendación"], checks) : "") +
    ((data.technologies || []).length ? sectionTitle("Tecnologías") + chips(data.technologies) : "") +
    (redirects.length ? sectionTitle("Redirecciones") + table(["Código", "Desde", "Hasta"], redirects) : "") +
    (cookies.length ? sectionTitle("Cookies") + table(["Nombre", "Secure", "HttpOnly", "SameSite"], cookies) : "") +
    sectionTitle("robots.txt / sitemap.xml") +
    kv([
      ["robots.txt", data.robots?.found ? `sí (${data.robots.disallow} disallow, ${data.robots.allow} allow)` : "no"],
      ["Sitemap", data.sitemap?.found ? link(data.sitemap.url || "", data.sitemap.url || "sí") : "no", true],
    ]) +
    (headers.length ? fold("Cabeceras HTTP", table(["Cabecera", "Valor"], headers)) : "") +
    warnList(data.warnings || [])
  );
}

function ipIntel(data) {
  const cards = (data.ips || []).map((item) => {
    const geo = item.geo || {};
    const shodan = item.shodan || {};
    const rdap = item.rdap || {};
    const vulns = (shodan.vulns || []).map((cve) => `<a href="https://nvd.nist.gov/vuln/detail/${encodeURIComponent(cve)}" target="_blank" rel="noopener noreferrer">${esc(cve)}</a>`).join(" ");
    return `<div class="subcard">
      <div class="subcard-head"><strong>${esc(item.ip)}</strong><span class="muted">${(item.ptr || []).map((ptr) => esc(ptr)).join(", ")}</span></div>
      ${kv([
        ["País / ciudad", [geo.country, geo.city].filter(Boolean).join(" / ") || "—"],
        ["ISP", geo.isp || "—"],
        ["Organización", geo.org || "—"],
        ["ASN", geo.as || "—"],
        ["Zona horaria", geo.timezone || "—"],
        ["Hosting / proxy", `${geo.hosting ? "hosting" : "—"} / ${geo.proxy ? "proxy" : "—"}`],
      ])}
      ${sectionTitle("Shodan InternetDB")}
      ${(shodan.ports || []).length ? `<div class="chips">${shodan.ports.map((port) => chip(String(port), [21, 23, 445, 3389, 3306, 6379, 9200].includes(port) ? "warn" : "")).join("")}</div>` : '<span class="muted">Sin puertos registrados.</span>'}
      ${(shodan.hostnames || []).length ? `<div class="chips">${shodan.hostnames.map((host) => chip(host)).join("")}</div>` : ""}
      ${vulns ? `<div class="note">CVEs: ${vulns}</div>` : ""}
      ${sectionTitle("RDAP")}
      ${kv([["Red", rdap.start ? `${rdap.start} – ${rdap.end}` : "—"], ["Nombre", rdap.name || "—"], ["País", rdap.country || "—"]])}
      ${warnList(item.risk || [])}
    </div>`;
  }).join("");
  return metrics([{ label: "IPs analizadas", value: data.count || (data.ips || []).length }, { label: "Resuelto desde", value: data.resolved_from || "—", small: true }]) + cards + (data.notes || []).map(note).join("");
}

function externalEmailLinks(address) {
  const email = String(address || "").trim();
  if (!email) return "";
  const query = encodeURIComponent(email);
  const links = [
    {
      name: "Epieos",
      url: `https://epieos.com/?q=${query}`,
      description: "Cuentas vinculadas, datos de Google, Gravatar y foto.",
      primary: true,
      tag: "foto y nombre",
    },
    {
      name: "Have I Been Pwned",
      url: `https://haveibeenpwned.com/account/${query}`,
      description: "Filtraciones de datos conocidas.",
    },
    {
      name: "Google",
      url: `https://www.google.com/search?q=%22${query}%22`,
      description: "Menciones públicas del email.",
    },
    {
      name: "Bing",
      url: `https://www.bing.com/search?q=%22${query}%22`,
      description: "Menciones públicas del email.",
    },
  ];
  return `<div class="lookup-card">
    <div class="lookup-head">
      <div class="lookup-icon" aria-hidden="true">🔎</div>
      <div class="lookup-copy">
        <strong>¿Querés ver foto y nombre?</strong>
        <span>Probalo en Epieos y otras páginas. Docket solo te redirige: el sitio externo procesa el email con sus propios términos.</span>
      </div>
      ${badge("Externo", "info")}
    </div>
    <div class="lookup-links">${links
      .map(
        (item) => `<a class="lookup-link ${item.primary ? "primary" : ""}" href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">
          <span class="lookup-link-name">${esc(item.name)} ↗${item.tag ? ` <span class="lookup-tag">${esc(item.tag)}</span>` : ""}</span>
          <span class="lookup-link-desc">${esc(item.description)}</span>
        </a>`
      )
      .join("")}</div>
    <div class="lookup-note">Epieos es la opción más directa para buscar cuentas, datos de Google y foto. HIBP busca filtraciones; Google y Bing buscan menciones públicas.</div>
  </div>`;
}

function email(data) {
  const mxRows = (data.mx || []).map((item) => [`<span class="num">${esc(item.priority)}</span>`, `<code>${esc(item.host)}</code>`]);
  const dkimRows = (data.dkim || []).map((item) => [`<code>${esc(item.selector)}</code>`, `<code>${esc(String(item.record).slice(0, 160))}</code>`]);
  const accounts = (data.gravatar_accounts || []).filter((item) => item.url || item.domain || item.username);
  const links = (data.gravatar_links || []).filter((item) => item.url);
  const accountLinks = accounts.length
    ? `<div class="profile-links">${accounts.map((item) => {
        const base = item.domain || item.name || "cuenta";
        const label = item.username ? `${base} (@${item.username})` : base;
        return `${item.verified ? '<span class="badge ok">verificada</span> ' : ""}${item.url ? link(item.url, label) : esc(label)}`;
      }).join(" · ")}</div>`
    : "";
  const externalLinks = links.length
    ? `<div class="profile-links">${links.map((item) => link(item.url, item.title || item.url)).join(" · ")}</div>`
    : "";
  const profileFacts = [data.gravatar_location, data.gravatar_job, data.gravatar_company].filter(Boolean);
  const hasGravatar = data.gravatar || data.gravatar_name || data.gravatar_avatar;
  const profile = hasGravatar
    ? profileCard(
        {
          name: data.gravatar_name || data.email,
          username: data.gravatar_username,
          avatar: data.gravatar_avatar,
          bio: data.gravatar_about,
        },
        {
          fallback: data.email,
          url: data.gravatar_url || "",
          facts: profileFacts,
          extra:
            (data.gravatar_url
              ? `<div class="profile-links">${link(data.gravatar_url, data.gravatar_profile ? "Ver perfil Gravatar ↗" : "Ver avatar Gravatar ↗")}</div>`
              : "") + accountLinks + externalLinks,
        }
      )
    : "";
  const securityScore = Number(data.security_score || 0);
  const gravatarNote = hasGravatar
    ? ""
    : note("Gravatar no tiene avatar ni perfil público para este email. Gmail/Outlook no exponen nombre ni foto de forma pública: solo se muestran fuentes OSINT abiertas.");
  const securityChecks = (data.security_checks || []).map((check) => [
    check.present ? badge("Sí", "ok") : badge("No", "bad"),
    esc(check.name),
    `<span class="num">${esc(check.points)}/${esc(check.max_points)}</span>`,
    esc(check.detail || ""),
  ]);
  return (
    profile +
    `<div class="chips">${badge(data.mx?.length ? "MX" : "Sin MX", data.mx?.length ? "ok" : "bad")} ${badge(data.spf?.found ? "SPF" : "Sin SPF", data.spf?.found ? "ok" : "warn")} ${badge(data.dmarc?.found ? "DMARC" : "Sin DMARC", data.dmarc?.found ? "ok" : "warn")} ${badge(data.dkim?.length ? "DKIM" : "Sin DKIM", data.dkim?.length ? "ok" : "warn")} ${badge(data.gravatar ? "Gravatar" : "Sin Gravatar", data.gravatar ? "info" : "neutral")} ${data.disposable ? badge("Desechable", "bad") : ""}</div>` +
    gravatarNote +
    `<div class="score-row"><div class="score-value">${esc(securityScore)}<small>/100</small></div><div class="score-copy"><strong>Calificación del correo · ${esc(data.security_grade || "—")}</strong><span>MX + SPF + DMARC + DKIM + dominio no desechable.</span><progress class="score-bar" max="100" value="${esc(securityScore)}"></progress></div></div>` +
    externalEmailLinks(data.email) +
    metrics([
      { label: "Entregabilidad", value: data.deliverability || "—", small: true },
      { label: "Registros MX", value: (data.mx || []).length },
      { label: "Política DMARC", value: data.dmarc?.policy || "—", small: true },
      { label: "Selectores DKIM", value: (data.dkim || []).length },
    ]) +
    kv([
      ["Email", data.email],
      ["Dominio", data.domain],
      ["Gravatar", data.gravatar && data.gravatar_url ? link(data.gravatar_url, data.gravatar_profile ? "ver perfil" : "ver avatar") : "—", true],
      ["Nameservers", (data.nameservers || []).join(", ") || "—"],
      ["IPs del dominio", (data.domain_addresses || []).join(", ") || "—"],
    ]) +
    (securityChecks.length ? sectionTitle("Calificación de seguridad") + table(["OK", "Control", "Puntos", "Detalle"], securityChecks) : "") +
    (mxRows.length ? sectionTitle("MX") + table(["Prioridad", "Host"], mxRows) : "") +
    (data.spf?.record ? sectionTitle("SPF") + codeBlock(data.spf.record) : "") +
    (data.dmarc?.record ? sectionTitle("DMARC") + codeBlock(data.dmarc.record) : "") +
    (dkimRows.length ? sectionTitle("DKIM") + table(["Selector", "Registro"], dkimRows) : "") +
    (data.suggestions || []).map(note).join("") +
    warnList(data.warnings || [])
  );
}

function username(data) {
  const rows = (items, { links = true, action = "Abrir ↗" } = {}) => items.map((item) => [
    links ? link(item.url, item.site) : esc(item.site),
    esc(item.category || "—"),
    esc(
      (getLang() === "en" ? item.profile?.country : item.profile?.country_es || item.profile?.country) ||
      "no declarado"
    ),
    esc(item.method || "—"),
    esc(item.status === 0 ? "sin conexión" : item.status ?? "—"),
    statusBadge(item.state),
    badge(`confianza ${item.confidence || "—"}`, item.confidence === "alta" ? "ok" : item.confidence === "media" ? "warn" : "neutral"),
    esc(item.detail || ""),
    links ? link(item.url, action) : '<span class="muted">—</span>',
  ]);
  const headers = ["Sitio", "Categoría", "País", "Método", "HTTP", "Estado", "Confianza", "Detalle", "Enlace"];
  const found = (data.results || []).filter((item) => item.state === "found");
  const uncertain = (data.results || []).filter((item) => item.state === "uncertain");
  const notFound = (data.results || []).filter((item) => item.state === "not_found");
  const profiled = (data.results || []).filter((item) => item.profile);
  const profileCards = profiled
    .map((item) => {
      const profile = item.profile || {};
      const facts = [
        profile.followers != null ? `${Number(profile.followers).toLocaleString(locale())} seguidores` : "",
        profile.following != null ? `${Number(profile.following).toLocaleString(locale())} siguiendo` : "",
        profile.posts != null ? `${Number(profile.posts).toLocaleString(locale())} publicaciones` : "",
        profile.repos != null ? `${Number(profile.repos).toLocaleString(locale())} repos` : "",
        profile.uuid ? `UUID ${profile.uuid}` : "",
        profile.id != null ? `ID ${profile.id}` : "",
        profile.verified ? "Verificado" : "",
        profile.private ? "Cuenta privada" : "",
      ].filter(Boolean);
      return `<div class="subcard">
        <div class="subcard-head"><strong>${esc(item.site)}</strong>${link(item.url, "Abrir perfil ↗")}</div>
        ${profileCard(profile, { facts, fallback: item.site, url: item.url })}
      </div>`;
    })
    .join("");
  return (
    metrics([
      { label: "Comprobados", value: data.checked || 0 },
      { label: "Encontrados", value: data.found_count || 0, kind: "good" },
      { label: "Inciertos", value: data.uncertain_count || 0, kind: "warn" },
      { label: "No encontrados", value: data.not_found_count || 0 },
    ]) +
    (profileCards ? sectionTitle("Perfiles con datos públicos") + profileCards : "") +
    (found.length ? sectionTitle("Encontrados") + table(headers, rows(found)) : "") +
    (uncertain.length ? sectionTitle("Inciertos") + table(headers, rows(uncertain, { action: "Verificar ↗" })) : "") +
    (notFound.length ? sectionTitle("No encontrados") + fold(`${notFound.length} sitios`, table(headers, rows(notFound, { links: false }))) : "") +
    note("Sólo los perfiles encontrados se incluyen en Fuentes de evidencia. Los inciertos pueden no existir y requieren verificación manual.") +
    warnList(data.warnings || [])
  );
}

function mentions(data) {
  const counts = data.counts || {};
  const resultRows = (data.results || []).map((item) => [
    esc(item.platform || "-"),
    badge(item.kind === "profile" ? "Perfil" : "Mención", item.kind === "profile" ? "ok" : "warn"),
    link(item.url, item.title || item.url || "Abrir"),
    esc(item.snippet || "-"),
    esc(item.date ? date(item.date) : "-"),
    badge(`confianza ${item.confidence || "-"}`, item.confidence === "alta" ? "ok" : item.confidence === "media" ? "warn" : "neutral"),
  ]);
  const platformRows = (data.platforms || []).map((item) => [
    `<strong>${esc(item.name)}</strong>`,
    esc(item.category || "-"),
    item.profile_url ? link(item.profile_url, "Perfil") : '<span class="muted">-</span>',
    item.search_url ? link(item.search_url, "Buscar") : '<span class="muted">-</span>',
    item.site_search_url ? link(item.site_search_url, "Google site") : '<span class="muted">-</span>',
    esc(item.note || ""),
  ]);
  const queryRows = (data.queries || []).map((item) => [
    esc(item.label),
    `<code>${esc(item.query)}</code>`,
    link(item.links?.google, "Google"),
    link(item.links?.bing, "Bing"),
    link(item.links?.duckduckgo, "DuckDuckGo"),
    link(item.links?.qwant, "Qwant"),
  ]);
  return (
    metrics([
      { label: "Fuentes", value: (data.checked_sources || []).length },
      { label: "Perfiles", value: counts.profiles || 0, kind: "good" },
      { label: "Menciones", value: counts.mentions || 0, kind: "warn" },
      { label: "Redes", value: counts.platforms || 0 },
    ]) +
    sectionTitle("Perfiles y menciones públicas") +
    (resultRows.length
      ? table(["Red", "Tipo", "Resultado", "Extracto", "Fecha", "Confianza"], resultRows)
      : empty("Sin coincidencias directas en las APIs públicas. Usá las búsquedas por red.")) +
    sectionTitle("Buscar en cada red") +
    table(["Red", "Categoría", "Perfil", "Buscar", "Google site", "Nota"], platformRows) +
    sectionTitle("Consultas preparadas") +
    table(["Consulta", "Texto", "Google", "Bing", "DuckDuckGo", "Qwant"], queryRows) +
    note("Las búsquedas por red y los buscadores se abren en una pestaña nueva. Docket no evita logins ni consulta datos privados.") +
    warnList(data.warnings || [])
  );
}

function github(data) {
  const rate = data.rate_limit || {};
  const rateLine = rate.limit ? `API: ${esc(rate.remaining || "?")}/${esc(rate.limit)} restantes` : "";
  if (data.mode === "user") {
    const profile = data.profile || {};
    const repos = (data.repos || []).map((repo) => [
      link(repo.url, repo.name),
      esc(repo.language || "—"),
      `<span class="num">${esc(repo.stars)}</span>`,
      `<span class="num">${esc(repo.forks)}</span>`,
      esc(date(repo.updated)),
    ]);
    const forks = (data.forks?.items || []).map((repo) => [
      link(repo.url, repo.name),
      `<span class="num">${esc(repo.stars)}</span>`,
      esc(date(repo.updated)),
    ]);
    return (
      `<div class="subcard"><div class="subcard-head"><strong>${profile.url ? link(profile.url, profile.name || profile.login || profile.url) : esc(profile.name || profile.login)}</strong><span class="muted">@${esc(profile.login)}</span></div><div class="muted">${esc(profile.bio || "Sin biografía pública.")}</div></div>` +
      metrics([
        { label: "Repos públicos", value: data.stats?.public_repos || 0 },
        { label: "Seguidores", value: data.stats?.followers || 0 },
        { label: "Estrellas", value: data.stats?.total_stars || 0 },
        { label: "Forks propios", value: data.stats?.forked_repos || 0 },
      ]) +
      kv([
        ["Perfil", profile.url ? link(profile.url, profile.url) : "—", true],
        ["Empresa", profile.company || "—"],
        ["Ubicación", profile.location || "—"],
        ["País", [profile.country_es || profile.country, profile.country_code].filter(Boolean).join(" ") || "no declarado"],
        ["Blog", profile.blog ? link(profile.blog, profile.blog) : "—", true],
        ["Twitter", profile.twitter ? `@${profile.twitter}` : "—"],
        ["Creado", date(profile.created)],
      ]) +
      ((data.emails || []).length ? sectionTitle("Emails en actividad pública") + chips(data.emails) : "") +
      ((data.organizations || []).length ? sectionTitle("Organizaciones") + chips(data.organizations) : "") +
      (repos.length ? sectionTitle("Repositorios") + table(["Repo", "Lenguaje", "Stars", "Forks", "Actualizado"], repos) : "") +
      (forks.length ? sectionTitle("Forks propios") + table(["Repo", "Stars", "Actualizado"], forks) : "") +
      note(rateLine) +
      warnList(data.warnings || [])
    );
  }
  const repo = data.repo || {};
  const forks = (data.forks?.items || []).map((item) => [
    link(item.url, item.owner || item.url),
    `<span class="num">${esc(item.stars)}</span>`,
    esc(date(item.created)),
    esc(date(item.updated)),
    esc(item.default_branch || "—"),
  ]);
  const contributors = (data.contributors || []).map((item) => [
    link(item.url, item.login),
    `<span class="num">${esc(item.contributions)}</span>`,
  ]);
  return (
    `<div class="subcard"><div class="subcard-head"><strong>${link(repo.url, repo.full_name || data.query)}</strong><span class="muted">${esc(repo.license || "")}</span></div><div class="muted">${esc(repo.description || "Sin descripción.")}</div>${(repo.topics || []).length ? `<div class="chips">${repo.topics.map((topic) => chip(topic)).join("")}</div>` : ""}</div>` +
    metrics([
      { label: "Stars", value: data.stats?.stars || 0 },
      { label: "Forks", value: data.stats?.forks || 0 },
      { label: "Red", value: data.stats?.network || 0 },
      { label: "Issues", value: data.stats?.open_issues || 0 },
    ]) +
    kv([
      ["Rama por defecto", repo.default_branch || "—"],
      ["Homepage", repo.homepage ? link(repo.homepage, repo.homepage) : "—", true],
      ["Creado", date(repo.created)],
      ["Actualizado", date(repo.updated)],
    ]) +
    (forks.length ? sectionTitle(`Forks (${data.forks?.returned || 0} de ${data.forks?.count || 0})`) + table(["Fork", "Stars", "Creado", "Actualizado", "Rama"], forks) : "") +
    (contributors.length ? sectionTitle("Contributors") + table(["Usuario", "Contribuciones"], contributors) : "") +
    ((data.emails || []).length ? sectionTitle("Emails en commits públicos") + chips(data.emails) : "") +
    note(rateLine) +
    warnList(data.warnings || [])
  );
}

function toolbox(data) {
  const action = data.action;
  if (["defang", "refang", "base64", "url_normalize"].includes(action)) {
    const output = data.output ?? data.normalized ?? "";
    return codeBlock(String(output)) + (data.removed_params ? note(`Parámetros eliminados: ${(data.removed_params || []).join(", ") || "ninguno"}`) : "");
  }
  if (action === "jwt") {
    return (
      warnList(data.warnings || []) +
      sectionTitle("Header") + codeBlock(JSON.stringify(data.header, null, 2)) +
      sectionTitle("Payload") + codeBlock(JSON.stringify(data.payload, null, 2)) +
      note(data.note)
    );
  }
  if (action === "hash") {
    return kv([["Detectado", data.detected || "—"], ["Longitud", data.length]]) +
      table(["Algoritmo", "Hash"], Object.entries(data.hashes || {}).map(([name, value]) => [esc(name), `<code>${esc(value)}</code>`]));
  }
  if (action === "mac") {
    return kv([["MAC", data.mac], ["OUI", data.oui], ["Fabricante", data.vendor || "—"], ["Fuente", data.source || "—"]]) + note(data.note);
  }
  if (action === "ioc" || action === "extract") {
    const rows = (data.items || []).map((item) => [esc(item.type), `<code>${esc(item.value)}</code>`, `<code>${esc(item.defanged)}</code>`]);
    return `<div class="chips">${Object.entries(data.counts || {}).map(([kind, count]) => chip(`${kind}: ${count}`)).join("")}</div>` + (rows.length ? table(["Tipo", "Valor", "Defang"], rows) : empty("Sin indicadores."));
  }
  if (action === "actions") {
    return chips(data.actions || []);
  }
  return json(data);
}

function dorks(data) {
  return (
    metrics([{ label: "Objetivo", value: data.target, small: true }, { label: "Tipo", value: data.kind, small: true }, { label: "Dorks", value: data.count || 0 }]) +
    (data.dorks || []).map((item) => `<div class="subcard"><div class="subcard-head"><strong>${esc(item.label)}</strong></div><div class="code-block"><pre class="code">${esc(item.query)}</pre></div><div class="chips">${link(item.links.google, "Google")} ${link(item.links.bing, "Bing")} ${link(item.links.duckduckgo, "DuckDuckGo")}</div></div>`).join("") +
    (data.note ? note(data.note) : "")
  );
}

function wayback(data) {
  const snaps = (data.snapshots || []).map((item) => [
    `<span class="num">${esc(item.date || item.timestamp)}</span>`,
    `<span class="num">${esc(item.status || "—")}</span>`,
    link(item.snapshot, item.url || "captura"),
    esc(item.mime || ""),
  ]);
  const first = data.first;
  const last = data.last;
  return (
    metrics([
      { label: "Capturas", value: data.total || 0 },
      { label: "Primera", value: first ? first.date : "—", small: true },
      { label: "Última", value: last ? last.date : "—", small: true },
      { label: "Disponible", value: data.available ? "Sí" : "No", kind: data.available ? "good" : "warn", small: true },
    ]) +
    (data.closest ? kv([["Captura más cercana", data.closest.timestamp || "—"], ["URL", data.closest.url ? link(data.closest.url, data.closest.url) : "—", true]]) : "") +
    (snaps.length ? table(["Fecha", "Estado", "URL", "MIME"], snaps) : empty("Sin capturas.")) +
    (data.notes || []).map(note).join("")
  );
}

function hostIntel(data) {
  const ips = data.ips || [];
  const rows = ips.map((item) => {
    const geo = item.geo || {};
    const shodan = item.shodan || {};
    return [
      `<code>${esc(item.ip)}</code>`,
      (item.ptr || []).join("<br>") || '<span class="muted">-</span>',
      `${esc(geo.countryCode || "-")}<br><span class="muted">${esc(geo.as || geo.org || "-")}</span>`,
      (shodan.ports || []).map((port) => `<span class="num">${esc(port)}</span>`).join(" ") || '<span class="muted">-</span>',
      (shodan.vulns || []).length ? badge(`${shodan.vulns.length} CVEs`, "bad") : badge("Sin CVEs", "ok"),
    ];
  });
  const http = data.http || {};
  const ports = ips.reduce((total, item) => total + ((item.shodan || {}).ports || []).length, 0);
  const vulns = ips.reduce((total, item) => total + ((item.shodan || {}).vulns || []).length, 0);
  return (
    metrics([
      { label: "IPs", value: ips.length },
      { label: "Puertos", value: ports },
      { label: "CVEs", value: vulns, kind: vulns ? "bad" : "good" },
      { label: "Riesgos", value: (data.risk || []).length, kind: (data.risk || []).length ? "warn" : "good" },
    ]) +
    (rows.length ? table(["IP", "PTR", "País / ASN", "Puertos", "CVEs"], rows) : empty("Sin direcciones.")) +
    (http.status != null ? sectionTitle("HTTP") + kv([
      ["Estado", http.status],
      ["HTTPS", http.https],
      ["Título", http.title || "-"],
      ["Servidor", http.server || "-"],
      ["CDN", http.cdn || "-"],
      ["URL final", http.final_url ? link(http.final_url, http.final_url) : "-", true],
    ]) : "") +
    ((data.risk || []).length ? sectionTitle("Riesgos") + warnList(data.risk) : "") +
    (data.notes || []).map(note).join("")
  );
}

function typosquat(data) {
  const rows = (data.candidates || []).slice(0, 60).map((item) => {
    const kind = item.risk_level === "alto" ? "bad" : item.risk_level === "medio" ? "warn" : "ok";
    return [
      link(`https://${item.domain}`, item.domain),
      esc(item.kind || "-"),
      (item.ips || []).map((ip) => `<code>${esc(ip)}</code>`).join("<br>") || '<span class="muted">sin A</span>',
      item.status == null ? "-" : `<span class="num">${esc(item.status)}</span>`,
      item.title ? esc(item.title) : '<span class="muted">-</span>',
      item.password_form ? badge("Login", "warn") : badge("Sin login", "neutral"),
      item.clone_suspected ? badge("Clon sospechoso", "bad") : badge("Sin señal", "neutral"),
      badge(item.risk_level || "bajo", kind),
      `<span class="num">${esc(item.risk_score || 0)}</span>`,
    ];
  });
  return (
    metrics([
      { label: "Generados", value: data.generated || 0 },
      { label: "Resuelven", value: data.resolved || 0 },
      { label: "Sospechosos", value: data.summary?.suspicious || 0, kind: "warn" },
      { label: "Clones", value: data.summary?.clone_suspected || 0, kind: "bad" },
    ]) +
    kv([
      ["Dominio base", data.base || "-"],
      ["Página oficial", data.official?.status == null ? "-" : `HTTP ${data.official.status}`],
      ["Título oficial", data.official?.title || "-"],
    ]) +
    (rows.length ? table(["Dominio", "Tipo", "IPs", "HTTP", "Título", "Login", "Clon", "Riesgo", "Score"], rows) : empty("Ninguna permutación resolvió.")) +
    (data.notes || []).map(note).join("")
  );
}

function phone(data) {
  return (
    metrics([
      { label: "País", value: data.region || "—", small: true },
      { label: "Código", value: data.country_code ? `+${data.country_code}` : "—", small: true },
      { label: "Tipo", value: data.line_type || "—", small: true },
      { label: "Válido", value: data.valid ? "Sí" : "No" },
    ]) +
    kv([
      ["Teléfono", data.phone],
      ["E.164", data.e164],
      ["Internacional", data.international || "—"],
      ["Nacional", data.national || "—"],
      ["Región", data.location || data.region || "—"],
      ["Carrier", data.carrier || "—"],
      ["Zona horaria", (data.timezone || []).join(", ") || "—"],
    ]) +
    ((data.search_urls || []).length
      ? `<div class="chips">${data.search_urls.map((item) => link(item.url, item.name)).join("")}</div>`
      : "") +
    warnList(data.warnings || [])
  );
}

function graphNodeLabel(node) {
  if (node.type === "url") {
    try {
      const parsed = new URL(node.value);
      const host = parsed.hostname.replace(/^www\./i, "");
      const path = parsed.pathname && parsed.pathname !== "/" ? parsed.pathname : "";
      return `${host}${path}`;
    } catch {
      return String(node.value || "");
    }
  }
  return String(node.value || "");
}

function graphNodeHref(node, graph) {
  const value = String(node?.value || "").trim();
  if (!value) return "";
  const encoded = encodeURIComponent(value);
  const nodes = graph.nodes || [];
    if (node.type === "url") return safeUrl(value);
    if (node.type === "domain") {
      const wanted = value.replace(/^www\./i, "").toLowerCase();
      const candidates = nodes
        .filter((candidate) => candidate.type === "url")
        .filter((candidate) => {
          try {
            return new URL(candidate.value).hostname.replace(/^www\./i, "").toLowerCase() === wanted;
          } catch {
            return false;
          }
        })
        .filter((candidate) => {
          try {
            return new URL(candidate.value).pathname.replace(/\/+$/, "") !== "";
          } catch {
            return false;
          }
        });
      return safeUrl(candidates[0]?.value || `https://${value}`);
    }
  if (node.type === "source") return safeUrl(value);
  if (node.type === "username") {
    const targets = (graph.edges || [])
      .filter((item) => item.source === node.id && item.relation === "profile_at")
      .map((item) => nodes.find((candidate) => candidate.id === item.target))
      .filter((candidate) => candidate?.type === "url");
    const priority = ["github.com", "linkedin.com", "gitlab.com", "x.com", "instagram.com", "facebook.com", "tiktok.com", "reddit.com", "mastodon.social", "news.ycombinator.com"];
    const rank = (candidate) => {
      try {
        const host = new URL(candidate.value).hostname.replace(/^www\./, "").toLowerCase();
        const index = priority.indexOf(host);
        return index === -1 ? priority.length : index;
      } catch {
        return priority.length;
      }
    };
    const matching = targets
      .filter((candidate) => String(candidate.value || "").toLowerCase().includes(value.toLowerCase()))
      .sort((a, b) => rank(a) - rank(b));
    return safeUrl(matching[0]?.value || targets[0]?.value || "") ||
      safeUrl(`https://www.google.com/search?q=%22${encoded}%22`);
  }
  if (node.type === "ip") return safeUrl(`https://www.shodan.io/host/${encoded}`);
  if (node.type === "hash") return safeUrl(`https://www.virustotal.com/gui/search/${encoded}`);
  if (node.type === "cve") return safeUrl(`https://nvd.nist.gov/vuln/detail/${encoded}`);
  if (node.type === "asn") return safeUrl(`https://bgp.he.net/${encoded}`);
  return safeUrl(`https://www.google.com/search?q=%22${encoded}%22`);
}

function graphNodeAttrs(node) {
  const country = String(node.country_code || node.country || "").toLowerCase();
  const modules = (node.modules || []).join(",");
  return `data-graph-node="${esc(node.id)}" data-node-type="${esc(node.type)}" data-node-modules="${esc(modules)}" data-node-country="${esc(country)}" data-node-state="${esc(node.state || "confirmado")}" data-node-value="${esc(String(node.value || "").toLowerCase())}"`;
}

function graphControls(data) {
  const nodes = (data.nodes || []).filter((node) => node.type !== "source");
  const types = [...new Set(nodes.map((node) => node.type).filter(Boolean))].sort();
  const modules = [...new Set(nodes.flatMap((node) => node.modules || []))].sort();
  const countries = [...new Map(nodes.filter((node) => node.country_code || node.country).map((node) => [String(node.country_code || node.country).toLowerCase(), `${node.country_es || node.country}${node.country_code ? ` (${node.country_code})` : ""}`])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
  const options = (values) => values.map((value) => `<option value="${esc(value)}">${esc(value)}</option>`).join("");
  return `<div class="graph-controls" data-graph-controls>
    <input type="search" class="graph-search" data-graph-search placeholder="Buscar en el grafo…" aria-label="Buscar en el grafo">
    <select data-graph-filter="type" aria-label="Filtrar por tipo"><option value="">Todos los tipos</option>${options(types)}</select>
    <select data-graph-filter="module" aria-label="Filtrar por módulo"><option value="">Todos los módulos</option>${options(modules)}</select>
    <select data-graph-filter="country" aria-label="Filtrar por país"><option value="">Todos los países</option>${countries.map(([value, label]) => `<option value="${esc(value)}">${esc(label)}</option>`).join("")}</select>
    <select data-graph-filter="state" aria-label="Filtrar por estado"><option value="">Todos los estados</option>${options([...new Set(nodes.map((node) => node.state || "confirmado"))].sort())}</select>
    <button class="ghost-btn" type="button" data-graph-reset>Limpiar</button>
    <span class="graph-visible" data-graph-visible></span>
  </div>`;
}

function entityGraph(data, investigationId = null) {
  const allNodes = (data.nodes || []).filter((node) => node.type !== "source");
  const targetNode = allNodes[0] || null;
  const priority = (node) => {
    if (node.type === "url") return 0;
    if (node.type === "username") return 1;
    if (node.type === "email") return 2;
    if (node.type === "ip") return 3;
    return 4;
  };
  const ordered = targetNode
    ? [targetNode, ...allNodes.slice(1).sort((a, b) => priority(a) - priority(b))]
    : allNodes;
  const nodes = ordered;
  if (!nodes.length) return empty("Sin entidades para graficar.");
  const large = nodes.length > 20;
  const columns = large ? Math.ceil(Math.sqrt(nodes.length)) : 0;
  const width = large ? Math.max(900, columns * 125) : 820;
  const height = large ? Math.max(460, Math.ceil(nodes.length / Math.max(1, columns)) * 78 + 80) : 360;
  const positions = new Map();
  nodes.forEach((node, index) => {
    if (large) {
      const column = index % columns;
      const row = Math.floor(index / columns);
      positions.set(node.id, {
        x: 74 + column * ((width - 148) / Math.max(1, columns - 1)),
        y: 54 + row * 74,
      });
    } else {
      const angle = (Math.PI * 2 * index) / Math.max(1, nodes.length) - Math.PI / 2;
      positions.set(node.id, {
        x: width / 2 + Math.cos(angle) * 135,
        y: height / 2 + Math.sin(angle) * 135,
      });
    }
  });
  const edges = (data.edges || [])
    .filter((edge) => positions.has(edge.source) && positions.has(edge.target))
    .map((edge) => {
      const a = positions.get(edge.source);
      const b = positions.get(edge.target);
      return `<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" class="graph-edge" data-graph-edge data-source="${esc(edge.source)}" data-target="${esc(edge.target)}"><title>${esc(edge.relation || "relación")} · ${esc((edge.modules || []).join(", "))}</title></line>`;
    })
    .join("");
  const palette = { target: "#42e0b0", domain: "#65a9ff", ip: "#ffc857", email: "#ff8da1", url: "#b48cff", username: "#6ff0d0", phone: "#ff9f43", source: "#8794a8", hash: "#9aa7b8" };
  const circles = nodes
    .map((node) => {
      const pos = positions.get(node.id);
      const color = palette[node.type] || "#9aa7b8";
      const labelValue = graphNodeLabel(node);
      const label = labelValue.length > 28 ? `${labelValue.slice(0, 25)}…` : labelValue;
      const href = graphNodeHref(node, data);
      const weight = Math.max(1, (node.modules || []).length);
      const title = `${node.type}: ${node.value} · ${weight} módulo(s)${node.country_es || node.country ? ` · ${node.country_es || node.country}` : ""}`;
      const shape = `<circle cx="${pos.x.toFixed(1)}" cy="${pos.y.toFixed(1)}" r="${node.id === nodes[0].id ? 11 : 6 + Math.min(3, weight)}" fill="${color}" class="graph-node"><title>${esc(title)}</title></circle><text x="${pos.x.toFixed(1)}" y="${(pos.y + 20).toFixed(1)}" text-anchor="middle" class="graph-label">${esc(label)}</text>`;
      const attrs = `${graphNodeAttrs(node)} data-graph-visual="1"`;
      return href
        ? `<a class="graph-node-link" ${attrs} href="${esc(href)}" target="_blank" rel="noopener noreferrer" title="Abrir ${esc(title)}">${shape}</a>`
        : `<g ${attrs}>${shape}</g>`;
    })
    .join("");
  const nodeRows = allNodes.map((node) => {
    const href = graphNodeHref(node, data);
    const countryName = getLang() === "en" ? node.country : node.country_es || node.country;
    const country = countryName ? `${countryName}${node.country_code ? ` (${node.country_code})` : ""}` : "-";
    const state = node.state === "uncertain" ? "Incierto" : "Confirmado";
    return [
      esc(node.type),
      href ? link(href, node.value || href) : esc(node.value || "-"),
      esc(country),
      `<span class="badge ${node.state === "uncertain" ? "warn" : "ok"}">${esc(state)}</span>`,
      `<span class="num">${esc((node.modules || []).length)}</span>`,
      esc((node.modules || []).join(", ")),
      `<button class="ghost-btn" type="button" data-graph-pin="${esc(node.id)}">Fijar</button>`,
      href ? link(href, "Abrir") : '<span class="muted">-</span>',
    ];
  });
  const nodeRowAttrs = allNodes.map((node) => `${graphNodeAttrs(node)} data-graph-row="1"`);
  const relations = (data.edges || []).slice(0, 300).map((edge) => {
    const source = allNodes.find((node) => node.id === edge.source);
    const target = allNodes.find((node) => node.id === edge.target);
    return [
      esc(source?.value || edge.source),
      esc(edge.relation || "-"),
      esc(target?.value || edge.target),
      esc((edge.modules || []).join(", ")),
    ];
  });
  const correlations = (data.correlations || []).slice(0, 12).map((item) => [
    badge(item.kind === "shared_ip" ? "IP compartida" : "Corroborado", item.kind === "shared_ip" ? "warn" : "ok"),
    esc(item.type),
    `<code>${esc(item.value)}</code>`,
    esc((item.modules || []).join(", ")),
  ]);
  const sourceRows = (data.sources || []).map((item) => [
    esc(item.name || item.url || "-"),
    esc(item.module || "-"),
    item.url ? link(item.url, "Abrir") : '<span class="muted">-</span>',
  ]);
  const exportLinks = investigationId
    ? `<div class="chips graph-exports"><a class="ghost-btn" href="/api/investigations/${encodeURIComponent(investigationId)}/graph?format=graphml" download>GraphML</a><a class="ghost-btn" href="/api/investigations/${encodeURIComponent(investigationId)}/graph?format=neo4j" download>Neo4j JSON</a></div>`
    : "";
  return (
    graphControls(data) +
    exportLinks +
    `<div class="graph-wrap"><svg class="entity-graph" viewBox="0 0 ${width} ${height}" role="img" aria-label="Grafo de entidades">${edges}${circles}</svg></div>` +
    `<div class="chips">${Object.entries(data.stats?.by_type || {}).filter(([type]) => type !== "source").map(([type, count]) => chip(`${type}: ${count}`)).join("")}</div>` +
    (data.analytics
      ? `<div class="chips">${chip(`densidad: ${data.analytics.density}`)}${chip(`grado medio: ${data.analytics.average_degree}`)}${chip(`componentes: ${(data.analytics.components || []).length}`)}</div>` +
        ((data.analytics.top_pagerank || []).length
          ? table(
              ["Top PageRank", "Tipo", "Valor", "Score", "Abrir"],
              data.analytics.top_pagerank.slice(0, 8).map((item) => [
                "#",
                esc(item.type),
                `<code>${esc(item.value)}</code>`,
                esc(item.score),
                (() => {
                  const node = (data.nodes || []).find((candidate) => candidate.id === item.id);
                  const href = node ? graphNodeHref(node, data) : "";
                  return href ? link(href, "Abrir") : '<span class="muted">-</span>';
                })(),
              ])
            )
          : "")
      : "") +
    (nodeRows.length
      ? sectionTitle("Entidades con enlace") +
        table(["Tipo", "Entidad", "País", "Estado", "Peso", "Módulos", "Fijar", "Abrir"], nodeRows, nodeRowAttrs) +
        note(`El diagrama incluye las ${allNodes.length} entidades; usá los filtros o la búsqueda para reducir la vista.`)
      : "") +
    (relations.length ? sectionTitle("Relaciones y procedencia") + table(["Origen", "Relación", "Destino", "Módulos"], relations) : "") +
    (sourceRows.length ? sectionTitle("Fuentes de evidencia") + table(["Fuente", "Módulo", "Abrir"], sourceRows) : "") +
    (correlations.length ? table(["Tipo", "Entidad", "Valor", "Módulos"], correlations) : note("Sin correlaciones entre módulos todavía."))
  );
}

export function bindGraphInteractions(root) {
  const card = root?.closest?.(".intel-card") || root;
  if (!card) return;
  const rows = [...card.querySelectorAll("[data-graph-row]")];
  const visuals = [...card.querySelectorAll("[data-graph-visual]")];
  const edges = [...card.querySelectorAll("[data-graph-edge]")];
  const pinned = new Set();
  const update = () => {
    const query = (card.querySelector("[data-graph-search]")?.value || "").trim().toLowerCase();
    const get = (name) => card.querySelector(`[data-graph-filter="${name}"]`)?.value || "";
    const filters = { type: get("type"), module: get("module"), country: get("country"), state: get("state") };
    const visible = new Set();
    rows.forEach((row) => {
      const id = row.dataset.graphNode;
      const haystack = `${row.dataset.nodeValue} ${row.dataset.nodeModules} ${row.dataset.nodeCountry}`.toLowerCase();
      const ok = (pinned.has(id) || (
        (!query || haystack.includes(query)) &&
        (!filters.type || row.dataset.nodeType === filters.type) &&
        (!filters.module || (row.dataset.nodeModules || "").split(",").includes(filters.module)) &&
        (!filters.country || row.dataset.nodeCountry === filters.country) &&
        (!filters.state || row.dataset.nodeState === filters.state)
      ));
      row.classList.toggle("graph-hidden", !ok);
      if (ok) visible.add(id);
    });
    visuals.forEach((node) => {
      node.classList.toggle("graph-hidden", !visible.has(node.dataset.graphNode));
      node.classList.toggle("is-pinned", pinned.has(node.dataset.graphNode));
    });
    edges.forEach((edge) => {
      edge.style.display = visible.has(edge.dataset.source) && visible.has(edge.dataset.target) ? "" : "none";
    });
    const count = card.querySelector("[data-graph-visible]");
    if (count) count.textContent = `${visible.size}/${rows.length} visibles`;
  };
  card.querySelectorAll("[data-graph-search], [data-graph-filter]").forEach((input) => {
    input.addEventListener("input", update);
    input.addEventListener("change", update);
  });
  card.querySelector("[data-graph-reset]")?.addEventListener("click", () => {
    card.querySelectorAll("[data-graph-search]").forEach((input) => { input.value = ""; });
    card.querySelectorAll("[data-graph-filter]").forEach((input) => { input.value = ""; });
    update();
  });
  card.querySelectorAll("[data-graph-pin]").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.dataset.graphPin;
      if (pinned.has(id)) pinned.delete(id); else pinned.add(id);
      button.textContent = pinned.has(id) ? "Fijado" : "Fijar";
      button.classList.toggle("active", pinned.has(id));
      update();
    });
  });
  update();
}

function timelineBlock(data) {
  const events = (data.events || []).slice(0, 80);
  if (!events.length) return empty("Sin eventos.");
  return table(
    ["Hora", "Tipo", "Evento", "Módulo", "Estado", "Detalle"],
    events.map((event) => [
      `<code>${esc(String(event.at || "").replace("T", " ").slice(0, 19))}</code>`,
      badge(event.kind || "event", event.kind === "correlation" ? "ok" : event.kind === "module" ? "info" : "neutral"),
      esc(event.title || ""),
      esc(event.module || "—"),
      event.status ? statusBadge(event.status) : "—",
      esc(event.detail || ""),
    ])
  );
}

function reportBlock(data) {
  const summary = data.summary || {};
  const entities = (data.entities || []).slice(0, 12).map((item) => [
    esc(item.type),
    `<code>${esc(item.value)}</code>`,
    `<span class="num">${esc((item.modules || []).length)}</span>`,
  ]);
  return (
    metrics([
      { label: "Entidades", value: summary.graph_nodes || 0 },
      { label: "Relaciones", value: summary.graph_edges || 0 },
      { label: "Correlaciones", value: summary.correlations || 0 },
      { label: "Eventos", value: summary.timeline_events || 0 },
    ]) +
    (entities.length ? table(["Tipo", "Entidad", "Módulos"], entities) : "") +
    note("Las correlaciones son evidencia para verificar, no una conclusión automática.")
  );
}

export function renderIntel(investigation) {
  const graph = investigation?.graph;
  const timeline = investigation?.timeline;
  const report = investigation?.report;
  if (!graph && !timeline && !report) return "";
  return `<article class="result-card intel-card" data-module="intel">
    <header class="result-head"><div class="result-title"><span class="r-icon">◇</span><div><h3>Inteligencia correlacionada</h3><span>Grafo, timeline y reporte</span></div></div></header>
    <div class="result-body">
      ${graph ? sectionTitle("Grafo de entidades") + entityGraph(graph, investigation.id) : ""}
      ${timeline ? sectionTitle("Timeline") + timelineBlock(timeline) : ""}
      ${report ? sectionTitle("Reporte") + reportBlock(report) : ""}
    </div>
  </article>`;
}

function fileIntel(data) {
  const hashes = Object.entries(data.hashes || {}).map(([name, value]) => [esc(name.toUpperCase()), `<code>${esc(value)}</code>`]);
  const iocRows = Object.entries(data.iocs || {}).flatMap(([kind, values]) =>
    (values || []).map((value) => [esc(kind), `<code>${esc(value)}</code>`])
  );
  const peSections = ((data.pe || {}).sections || []).map((section) => [
    esc(section.name),
    esc(section.raw_size),
    esc(section.entropy),
  ]);
  return (
    metrics([
      { label: "Tamaño", value: `${data.size || 0} B` },
      { label: "Tipo", value: data.type || "—", small: true },
      { label: "Entropía", value: data.entropy ?? "—" },
      { label: "Riesgo", value: data.risk || "—", small: true },
    ]) +
    kv([
      ["Archivo", data.name],
      ["Ruta", data.path],
      ["Flags", (data.flags || []).join(", ") || "—"],
      ["Strings sospechosos", (data.suspicious_strings || []).slice(0, 8).join(" · ") || "—"],
    ]) +
    (hashes.length ? table(["Hash", "Valor"], hashes) : "") +
    (peSections.length ? sectionTitle("Secciones PE") + table(["Sección", "Bytes", "Entropía"], peSections) : "") +
    (iocRows.length ? sectionTitle("IOCs") + table(["Tipo", "Valor"], iocRows.slice(0, 100)) : "") +
    warnList(data.warnings || [])
  );
}

function pcapIntel(data) {
  const dnsRows = (data.dns_queries || []).map((value) => [`<code>${esc(value)}</code>`]);
  const tlsRows = (data.tls_sni || []).map((value) => [`<code>${esc(value)}</code>`]);
  const httpRows = (data.http_requests || []).map((item) => [
    `<code>${esc(item.request)}</code>`,
    esc(item.host || "—"),
    esc(item.user_agent || "—"),
  ]);
  const sourceRows = (data.top_sources || []).map(([value, count]) => [`<code>${esc(value)}</code>`, esc(count)]);
  return (
    metrics([
      { label: "Paquetes", value: data.packets || 0 },
      { label: "Bytes", value: data.bytes || 0 },
      { label: "Protocolos", value: Object.keys(data.protocols || {}).length },
      { label: "Truncado", value: data.truncated ? "Sí" : "No" },
    ]) +
    kv([
      ["Archivo", data.path],
      ["Primer paquete", data.first_seen || "—"],
      ["Último paquete", data.last_seen || "—"],
    ]) +
    (dnsRows.length ? sectionTitle("DNS") + table(["Consulta"], dnsRows) : "") +
    (tlsRows.length ? sectionTitle("TLS SNI") + table(["Host"], tlsRows) : "") +
    (httpRows.length ? sectionTitle("HTTP") + table(["Request", "Host", "User-Agent"], httpRows) : "") +
    (sourceRows.length ? sectionTitle("Top sources") + table(["IP", "Paquetes"], sourceRows) : "") +
    warnList(data.warnings || [])
  );
}

function cryptoIntel(data) {
  return (
    metrics([
      { label: "Válida", value: data.valid ? "Sí" : "No" },
      { label: "Red", value: data.network || "—", small: true },
      { label: "Formato", value: data.format || "—", small: true },
      { label: "Checksum", value: data.checksum || "—", small: true },
    ]) +
    kv([
      ["Dirección", data.address],
      ["Error", data.error || "—"],
      ["Witness version", data.witness_version ?? "—"],
      ["Programa witness", data.witness_program_hex || "—"],
    ]) +
    warnList(data.warnings || [])
  );
}

const RENDERERS = { dns, rdap, subdomains, tls, http, ip_intel: ipIntel, host_intel: hostIntel, email, phone, crypto: cryptoIntel, file_intel: fileIntel, pcap_intel: pcapIntel, username, mentions, github, toolbox, dorks, wayback, typosquat };

export function renderModule(module, data) {
  const renderer = RENDERERS[module];
  if (!renderer) return json(data);
  try {
    return renderer(data || {});
  } catch (error) {
    console.error("Error renderizando", module, error);
    return json(data);
  }
}

export { date as formatDate, json as renderJson };
