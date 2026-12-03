// Puente con la app Android (window.HoraculoAndroid). En el navegador normal no existe
// y todo cae a los comportamientos web de siempre.
import { api, ApiError } from "./api.js";

const B = typeof window !== "undefined" ? window.HoraculoAndroid : undefined;
export const inApp = !!B;

const pending = new Map();
if (inApp) {
  // La app llama a esta función cuando termina una operación asíncrona (huella)
  window.__horaculoCallback = (id, json) => {
    const resolve = pending.get(id);
    pending.delete(id);
    resolve?.(JSON.parse(json));
  };
}

const parse = (s) => {
  try {
    return JSON.parse(s);
  } catch {
    return { ok: false, error: "Respuesta no válida de la app" };
  }
};

export const appInfo = () =>
  inApp ? { available: B.isAvailable(), deviceId: B.deviceId() || null, deviceName: B.deviceName() } : null;

function signNonce(nonce) {
  return new Promise((resolve) => {
    const id = Math.random().toString(36).slice(2) + Date.now().toString(36);
    pending.set(id, resolve);
    B.sign(nonce, id);
  });
}

// Entrar con la huella: reto del servidor -> la app lo firma tras la huella -> sesión
export async function fingerprintLogin() {
  const deviceId = B.deviceId();
  if (!deviceId) throw new ApiError(400, "Este móvil no tiene la huella activada.");
  let nonce;
  try {
    ({ nonce } = await api.post("/api/auth/device/challenge", { device_id: deviceId }));
  } catch (e) {
    if (e.status === 401) B.forget(); // el servidor ya no reconoce este móvil
    throw e;
  }
  const r = await signNonce(nonce);
  if (!r.ok) {
    if (r.code === "invalidated") {
      B.forget();
      throw new ApiError(400, "Has cambiado las huellas del móvil. Entra con contraseña y vuelve a activar la huella.");
    }
    throw new ApiError(r.code === "cancelled" ? 499 : 400, r.error || "No se pudo usar la huella.");
  }
  await api.post("/api/auth/device/login", { device_id: deviceId, nonce, signature: r.signature });
}

// Activar la huella: la app genera la clave en el chip seguro y el servidor guarda la pública
export async function enrollFingerprint(password) {
  const k = parse(B.createKey());
  if (!k.ok) throw new ApiError(400, k.error || "No se pudo crear la clave en el móvil.");
  try {
    const { device_id } = await api.post("/api/devices", { name: B.deviceName(), public_key: k.publicKey, password });
    B.saveDevice(device_id);
    return device_id;
  } catch (e) {
    B.forget();
    throw e;
  }
}

export function forgetFingerprint() {
  if (inApp) B.forget();
}

export function changeServer() {
  if (inApp) B.changeServer();
}

// Descargas: en la app se guardan en Descargas/Horaculo; en el navegador, enlace normal
export async function saveBlob(blob, filename) {
  if (inApp) {
    const b64 = await new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result).split(",")[1] || "");
      fr.onerror = reject;
      fr.readAsDataURL(blob);
    });
    const r = parse(B.saveFile(filename, blob.type || "application/octet-stream", b64));
    if (!r.ok) throw new ApiError(500, r.error || "No se pudo guardar el fichero.");
    return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

// ---------- Trabajo en curso (grabar, subir, transcribir) ----------
// En la app Android activa un servicio en primer plano (notificación) para que Android no pare
// la grabación ni la subida al apagar la pantalla o cambiar de app. En el navegador, pide que la
// pantalla no se apague y avisa si cierras la pestaña a medias.
const busy = new Map(); // id -> {label, mic}
let wakeLock = null;

function syncBusy() {
  const tasks = [...busy.values()];
  if (inApp && B.setBusy) {
    B.setBusy(JSON.stringify({ labels: tasks.map((t) => t.label), mic: tasks.some((t) => t.mic) }));
  } else if (typeof navigator !== "undefined" && navigator.wakeLock) {
    if (tasks.length && !wakeLock) {
      navigator.wakeLock.request("screen").then((l) => { wakeLock = l; }).catch(() => {});
    } else if (!tasks.length && wakeLock) {
      wakeLock.release().catch(() => {});
      wakeLock = null;
    }
  }
}

export function busyStart(id, label, { mic = false } = {}) {
  busy.set(id, { label, mic });
  syncBusy();
}

export function busyEnd(id) {
  if (busy.delete(id)) syncBusy();
}

if (typeof window !== "undefined") {
  window.addEventListener("beforeunload", (e) => {
    if (!inApp && busy.size) {
      e.preventDefault();
      e.returnValue = "";
    }
  });
}
