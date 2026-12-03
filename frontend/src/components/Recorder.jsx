import { useEffect, useRef, useState } from "react";
import { Mic, Pause, Play, Square, Upload } from "lucide-react";
import { api, sleep, waitJob } from "../api.js";
import { busyEnd, busyStart } from "../android.js";
import { cx } from "../lib.js";

function pickMime() {
  if (typeof MediaRecorder === "undefined") return "";
  for (const m of ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"]) {
    if (MediaRecorder.isTypeSupported?.(m)) return m;
  }
  return "";
}

const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/**
 * Graba audio en el navegador, lo sube cifrado al servidor y devuelve la transcripción
 * (hecha en tu propio servidor con Whisper; el audio no sale de casa).
 */
/**
 * autoEntry: si se pasa, el servidor guarda la entrada solo al terminar la transcripción
 * (con esos datos), así que puedes cerrar la app en cuanto el audio está subido.
 */
export default function Recorder({ onTranscript, hint, autoEntry, onAutoSaved }) {
  const [state, setState] = useState("idle"); // idle | recording | paused | working | error
  const [secs, setSecs] = useState(0);
  const [progress, setProgress] = useState("");
  const [err, setErr] = useState("");
  const rec = useRef(null);
  const chunks = useRef([]);
  const stream = useRef(null);
  const raf = useRef(0);
  const canvas = useRef(null);
  const analyser = useRef(null);
  const timer = useRef(0);
  const fileInput = useRef(null);
  const busyId = useRef("rec-" + Math.random().toString(36).slice(2));
  // Tiempo real (los temporizadores se ralentizan con la pantalla apagada)
  const elapsedMs = useRef(0);
  const resumedAt = useRef(0);

  const canRecord = typeof window !== "undefined" && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

  useEffect(() => () => { cleanup(); busyEnd(busyId.current); }, []);

  function cleanup() {
    cancelAnimationFrame(raf.current);
    clearInterval(timer.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }

  function draw() {
    const cv = canvas.current;
    const an = analyser.current;
    if (!cv || !an) return;
    const ctx = cv.getContext("2d");
    const w = (cv.width = cv.clientWidth * devicePixelRatio);
    const h = (cv.height = cv.clientHeight * devicePixelRatio);
    const data = new Uint8Array(an.frequencyBinCount);
    an.getByteTimeDomainData(data);
    ctx.clearRect(0, 0, w, h);
    const bars = 48;
    const bw = w / bars;
    for (let i = 0; i < bars; i++) {
      let peak = 0;
      const start = Math.floor((i / bars) * data.length);
      const end = Math.floor(((i + 1) / bars) * data.length);
      for (let j = start; j < end; j++) peak = Math.max(peak, Math.abs(data[j] - 128));
      const bh = Math.max(3 * devicePixelRatio, (peak / 128) * h * 1.6);
      ctx.fillStyle = "#e2bd74";
      ctx.globalAlpha = 0.35 + Math.min(0.65, peak / 60);
      const x = i * bw + bw * 0.2;
      const hh = Math.min(h, bh);
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(x, (h - hh) / 2, bw * 0.6, hh, 3 * devicePixelRatio);
      else ctx.rect(x, (h - hh) / 2, bw * 0.6, hh);
      ctx.fill();
    }
    raf.current = requestAnimationFrame(draw);
  }

  async function start() {
    setErr("");
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      stream.current = s;
      const AC = window.AudioContext || window.webkitAudioContext;
      const ac = new AC();
      const src = ac.createMediaStreamSource(s);
      const an = ac.createAnalyser();
      an.fftSize = 1024;
      src.connect(an);
      analyser.current = an;
      const mime = pickMime();
      const r = new MediaRecorder(s, mime ? { mimeType: mime } : undefined);
      chunks.current = [];
      r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      r.onstop = () => {
        ac.close();
        const type = (r.mimeType || mime || "audio/webm").split(";")[0];
        upload(new Blob(chunks.current, { type }), type);
      };
      r.start(1000);
      rec.current = r;
      setSecs(0);
      elapsedMs.current = 0;
      resumedAt.current = Date.now();
      timer.current = setInterval(() => {
        const running = rec.current?.state === "recording" ? Date.now() - resumedAt.current : 0;
        setSecs(Math.floor((elapsedMs.current + running) / 1000));
      }, 500);
      busyStart(busyId.current, "Grabando un audio", { mic: true });
      setState("recording");
      draw();
    } catch (e) {
      setErr(e?.name === "NotAllowedError" ? "Has denegado el micrófono. Permítelo en el navegador para grabar." : "No se pudo abrir el micrófono.");
      setState("error");
      cleanup();
      busyEnd(busyId.current);
    }
  }

  function pause() {
    if (rec.current?.state === "recording") {
      rec.current.pause();
      elapsedMs.current += Date.now() - resumedAt.current;
      setState("paused");
    } else if (rec.current?.state === "paused") {
      rec.current.resume();
      resumedAt.current = Date.now();
      setState("recording");
    }
  }

  function stop() {
    rec.current?.stop();
    cleanup();
  }

  async function upload(blob, type) {
    setState("working");
    setProgress("Subiendo audio cifrado…");
    busyStart(busyId.current, "Subiendo tu audio");
    try {
      const ext = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : type.includes("mpeg") ? "mp3" : type.includes("wav") ? "wav" : "webm";
      let r;
      // Reintentos: al cambiar de wifi a datos la subida puede cortarse
      for (let intento = 1; ; intento++) {
        const fd = new FormData();
        fd.append("file", blob, `grabacion.${ext}`);
        if (autoEntry) fd.append("auto_entry", JSON.stringify(autoEntry));
        try {
          r = await api.upload("/api/audio", fd);
          break;
        } catch (e) {
          if (e.status !== 0 || intento >= 4) throw e;
          setProgress(`Sin conexión; reintentando (${intento}/3)…`);
          await sleep(3000 * intento);
        }
      }
      // A partir de aquí todo ocurre en el servidor: el móvil ya no hace falta
      busyEnd(busyId.current);
      if (autoEntry) setProgress("Subido. Puedes salir de la app: se transcribirá y se guardará solo.");
      const job = await waitJob(r.job_id, (p) => setProgress(autoEntry ? `Subido, puedes salir. ${p}` : p), { interval: 1500 });
      if (job.result?.entry_id) {
        onAutoSaved?.(job.result.entry_id);
      } else {
        const clip = await api.get(`/api/audio/${r.clip.id}`);
        if (!clip.transcript) throw new Error("No se ha reconocido voz en el audio.");
        onTranscript(clip.transcript, clip.id, clip.duration, clip.title);
      }
      setState("idle");
      setSecs(0);
    } catch (e) {
      setErr(e.message);
      setState("error");
    } finally {
      busyEnd(busyId.current);
      setProgress("");
    }
  }

  const onFile = (e) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (f) upload(f, f.type || "audio/mpeg");
  };

  const recording = state === "recording" || state === "paused";

  return (
    <div className="recorder">
      {!canRecord && (
        <p className="small muted" style={{ textAlign: "center", maxWidth: "44ch" }}>
          Para grabar desde el navegador hace falta HTTPS. Mientras tanto puedes subir una nota de voz grabada con el móvil.
        </p>
      )}
      {canRecord && state !== "working" && (
        <button
          className={cx("rec-btn", state === "recording" && "recording")}
          onClick={recording ? stop : start}
          aria-label={recording ? "Detener y transcribir" : "Empezar a grabar"}
        >
          {recording ? <Square size={30} fill="currentColor" /> : <Mic size={34} />}
        </button>
      )}
      {state === "working" && <div className="spinner" style={{ width: 48, height: 48, borderWidth: 3 }} />}
      {recording && <canvas ref={canvas} className="wave" aria-hidden="true" />}
      <div className="rec-time" aria-live="polite">
        {state === "working" ? <span className="small muted" style={{ fontFamily: "var(--font-body)" }}>{progress}</span> : fmt(secs)}
      </div>
      {recording && (
        <div className="row">
          <button className="btn btn-sm" onClick={pause}>{state === "paused" ? <><Play size={14} /> Seguir</> : <><Pause size={14} /> Pausa</>}</button>
          <button className="btn btn-sm btn-primary" onClick={stop}><Square size={14} /> Terminar y transcribir</button>
        </div>
      )}
      {!recording && state !== "working" && (
        <>
          <p className="small muted" style={{ textAlign: "center", maxWidth: "46ch", margin: 0 }}>
            {hint || "Cuéntalo como se lo contarías a alguien de confianza. La transcripción se hace en tu servidor."}
          </p>
          <button className="btn btn-sm btn-ghost" onClick={() => fileInput.current?.click()}>
            <Upload size={14} /> Subir un audio
          </button>
          <input ref={fileInput} type="file" accept="audio/*,video/webm,video/mp4" hidden onChange={onFile} />
        </>
      )}
      {err && <p className="error-text" role="alert">{err}</p>}
    </div>
  );
}
