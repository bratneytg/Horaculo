// Cliente de la API. Todas las peticiones mutadoras llevan la cabecera X-Horaculo (protección CSRF).

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

async function request(method, url, body, { raw = false, form = false } = {}) {
  const opts = { method, credentials: "same-origin", headers: { "X-Horaculo": "1" } };
  if (body !== undefined) {
    if (form) {
      opts.body = body;
    } else {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    throw new ApiError(0, "No hay conexión con el servidor.");
  }
  if (res.status === 401 && !url.startsWith("/api/auth/")) {
    // la app vuelve sola a la pantalla de entrada; no hay nada más que mostrar
    onUnauthorized();
    return new Promise(() => {});
  }
  if (!res.ok) {
    let msg = `Error ${res.status}`;
    try {
      const j = await res.json();
      if (j.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* respuesta sin JSON */
    }
    throw new ApiError(res.status, msg);
  }
  if (raw) return res;
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

export const api = {
  get: (url) => request("GET", url),
  post: (url, body = {}) => request("POST", url, body),
  put: (url, body) => request("PUT", url, body),
  patch: (url, body) => request("PATCH", url, body),
  del: (url) => request("DELETE", url),
  upload: (url, formData) => request("POST", url, formData, { form: true }),
  raw: (method, url, body) => request(method, url, body, { raw: true }),
};

export function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

// Espera a que termine un trabajo en segundo plano. onProgress recibe el texto de progreso.
export async function waitJob(jobId, onProgress, { interval = 1200, timeout = 15 * 60 * 1000 } = {}) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const j = await api.get(`/api/jobs/${jobId}`);
    if (onProgress) onProgress(j.progress || (j.status === "queued" ? "En cola…" : "Trabajando…"));
    if (j.status === "done") return j;
    if (j.status === "error") throw new ApiError(500, j.error || "La tarea falló.");
    await sleep(interval);
  }
  throw new ApiError(408, "La tarea está tardando demasiado; revisa más tarde.");
}
