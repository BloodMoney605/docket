/* Cliente de la API local. */

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message || "Error de API");
    this.status = status;
    this.code = code || "api_error";
    this.details = details;
  }
}

async function request(path, options = {}) {
  const {
    timeout = 120000,
    signal: externalSignal,
    ...fetchOptions
  } = options;
  const headers = { Accept: "application/json", ...(fetchOptions.headers || {}) };
  if (fetchOptions.body) headers["Content-Type"] = "application/json";

  const supportsAbort = typeof AbortController !== "undefined";
  const controller = supportsAbort ? new AbortController() : null;
  let timedOut = false;
  const timer = supportsAbort
    ? setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, timeout)
    : null;
  const forwardAbort = () => controller?.abort();
  if (externalSignal && controller) {
    if (externalSignal.aborted) controller.abort();
    else externalSignal.addEventListener("abort", forwardAbort, { once: true });
  }

  let response;
  let payload = null;
  try {
    response = await fetch(path, {
      ...fetchOptions,
      headers,
      ...(controller ? { signal: controller.signal } : {}),
    });
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  } catch (error) {
    if (timedOut) {
      throw new ApiError(
        0,
        "timeout",
        `El servidor no respondió en ${Math.round(timeout / 1000)} s. Revisá la ventana del servidor.`,
        error
      );
    }
    throw new ApiError(0, "network_error", "No se pudo conectar con el servidor.", error);
  } finally {
    if (timer !== null) clearTimeout(timer);
    if (externalSignal) externalSignal.removeEventListener("abort", forwardAbort);
  }

  if (!response.ok || (payload && payload.ok === false)) {
    const error = payload?.error || {};
    throw new ApiError(
      response.status,
      error.code || "http_error",
      error.message || `HTTP ${response.status}`,
      error.details
    );
  }
  return payload;
}

async function uploadFile(file, kind = "file") {
  if (!file) throw new ApiError(400, "invalid_file", "No se seleccionó un archivo.");
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller
    ? setTimeout(() => controller.abort(), 300000)
    : null;
  try {
    const response = await fetch(`/api/forensics/upload?kind=${encodeURIComponent(kind)}`, {
      method: "POST",
      body: file,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/octet-stream",
        "X-Docket-Filename": encodeURIComponent(file.name || "upload.bin"),
      },
      ...(controller ? { signal: controller.signal } : {}),
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    if (!response.ok || (payload && payload.ok === false)) {
      const error = payload?.error || {};
      throw new ApiError(
        response.status,
        error.code || "upload_error",
        error.message || `No se pudo cargar el archivo (HTTP ${response.status}).`,
        error.details
      );
    }
    return payload;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error?.name === "AbortError") {
      throw new ApiError(0, "upload_timeout", "La carga del archivo tardó demasiado.");
    }
    throw new ApiError(0, "upload_network_error", "No se pudo enviar el archivo al servidor local.");
  } finally {
    if (timer !== null) clearTimeout(timer);
  }
}

function qs(params) {
  const search = new URLSearchParams();
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") search.set(key, value);
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  health: () => request("/api/health", { timeout: 15000 }),
  config: () => request("/api/config", { timeout: 15000 }),
  modules: () => request("/api/modules", { timeout: 15000 }),
  diagnostics: () => request("/api/diagnostics", { timeout: 15000 }),
  update: () => request("/api/update", { timeout: 10000 }),
  shutdown: () => request("/api/shutdown", { method: "POST", timeout: 8000 }),
  detect: (target) =>
    request("/api/detect", {
      method: "POST",
      body: JSON.stringify({ target }),
      timeout: 15000,
    }),
  uploadFile,
  start: (payload) =>
    request("/api/investigations", {
      method: "POST",
      body: JSON.stringify(payload),
      timeout: 30000,
    }),
  get: (id) => request(`/api/investigations/${id}`, { timeout: 20000 }),
  compare: (id) => request(`/api/investigations/${id}/compare`, { timeout: 20000 }),
  list: (params) => request(`/api/investigations${qs(params)}`, { timeout: 20000 }),
  cancel: (id) =>
    request(`/api/investigations/${id}/cancel`, { method: "POST", timeout: 15000 }),
  remove: (id) =>
    request(`/api/investigations/${id}`, { method: "DELETE", timeout: 15000 }),
  clear: () => request("/api/investigations", { method: "DELETE", timeout: 30000 }),
  exportUrl: (id, format = "md") =>
    `/api/investigations/${id}/export?format=${encodeURIComponent(format)}`,
  graphUrl: (id, format = "graphml") =>
    `/api/investigations/${id}/graph?format=${encodeURIComponent(format)}`,
  printUrl: (id) => `/api/investigations/${id}/print`,
};

export function subscribe(id, onEvent) {
  if (typeof EventSource === "undefined") {
    // Navegadores sin SSE usan el polling de respaldo.
    onEvent("stream.error", { reason: "unsupported" });
    return { close: () => {}, source: null };
  }
  let source;
  try {
    source = new EventSource(`/api/investigations/${id}/events`);
  } catch {
    onEvent("stream.error", { reason: "constructor_failed" });
    return { close: () => {}, source: null };
  }
  const types = [
    "investigation.started",
    "investigation.cancel_requested",
    "investigation.finished",
    "investigation.error",
    "module.started",
    "module.finished",
    "end",
  ];
  types.forEach((type) => {
    source.addEventListener(type, (event) => {
      let envelope = {};
      try {
        envelope = JSON.parse(event.data || "{}");
      } catch {
        envelope = {};
      }
      // El servidor envía {seq, type, payload}: desenvolver el sobre para que
      // module.finished entregue {module, status, result} al renderizador.
      const payload =
        envelope && typeof envelope.payload === "object" && envelope.payload !== null
          ? envelope.payload
          : envelope;
      onEvent(type, payload);
      if (type === "end") source.close();
    });
  });
  source.onerror = () => onEvent("stream.error", {});
  return {
    close: () => source.close(),
    source,
  };
}
