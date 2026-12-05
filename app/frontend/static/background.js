/* Fondo Docket: 15 imágenes OSINT locales, rotación constante y sin red. */

const STORAGE_KEY = "docket.background";
const PHOTOS = Array.from(
  { length: 15 },
  (_, index) => `/static/backgrounds/bg-${String(index + 1).padStart(2, "0")}.jpg`
);
const INTERVAL_MS = 9000;
const layers = [...document.querySelectorAll("[data-docket-layer]")];
const toggle = document.querySelector("#bg-toggle");
const label = toggle?.querySelector(".bg-label");

let enabled = true;
let active = 0;
let timer = null;
let index = 0;

try {
  enabled = localStorage.getItem(STORAGE_KEY) !== "off";
} catch {
  enabled = true;
}

function preload(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(url);
    image.onerror = () => reject(new Error("No se pudo cargar el fondo"));
    image.src = url;
  });
}

async function showNext() {
  if (!enabled || document.hidden || !layers.length) return;
  const url = PHOTOS[index % PHOTOS.length];
  index += 1;
  try {
    await preload(url);
  } catch {
    return;
  }
  const next = active === 0 ? 1 : 0;
  const layer = layers[next];
  if (!layer) return;
  layer.src = url;
  layer.classList.add("active");
  layers[active]?.classList.remove("active");
  active = next;
}

function schedule() {
  clearTimeout(timer);
  if (!enabled) return;
  timer = setTimeout(async () => {
    await showNext();
    schedule();
  }, INTERVAL_MS);
}

function applyState(persist = false) {
  document.body.classList.toggle("docket-bg-off", !enabled);
  toggle?.setAttribute("aria-pressed", String(enabled));
  if (label) label.textContent = enabled ? "Fondo" : "Fondo off";
  if (persist) {
    try {
      localStorage.setItem(STORAGE_KEY, enabled ? "on" : "off");
    } catch {
      // localStorage puede estar bloqueado.
    }
  }
  if (!enabled) {
    clearTimeout(timer);
    layers.forEach((layer) => layer.classList.remove("active"));
  } else {
    schedule();
  }
}

toggle?.addEventListener("click", () => {
  enabled = !enabled;
  applyState(true);
  if (enabled) showNext();
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden) clearTimeout(timer);
  else schedule();
});

applyState(false);
showNext();
