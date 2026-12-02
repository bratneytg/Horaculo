import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { AlertTriangle, Info, Sparkles, X } from "lucide-react";
import { api, waitJob } from "./api.js";
import { cx } from "./lib.js";

/* ---------------- Toasts ---------------- */
const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((text, kind = "info", ms = 4500) => {
    const id = Math.random().toString(36).slice(2);
    setItems((x) => [...x, { id, text, kind }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), ms);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={cx("toast", t.kind === "error" && "toast-error", t.kind === "xp" && "toast-xp")}>
            {t.kind === "error" ? <AlertTriangle size={18} color="#E5625E" /> : t.kind === "xp" ? <Sparkles size={18} color="#E2BD74" /> : <Info size={18} color="#AAA4CD" />}
            <span>{t.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

/* ---------------- Trabajos en segundo plano ---------------- */
const JobsCtx = createContext({ track: () => {}, active: [] });
export const useJobs = () => useContext(JobsCtx);

const JOB_LABEL = {
  analyze_entry: "Analizando tu entrada",
  profile: "Construyendo tu perfil",
  scenario: "Simulando futuros",
  questions: "Fabricando preguntas",
  transcribe: "Transcribiendo audio",
};

export function JobsProvider({ children }) {
  const [active, setActive] = useState([]);
  const listeners = useRef(new Map());
  const toast = useToast();

  const prevRef = useRef([]);

  const poll = useCallback(async () => {
    let jobs;
    try {
      jobs = await api.get("/api/jobs");
    } catch {
      return; // sin sesión o sin red
    }
    const ids = new Set(jobs.map((j) => j.id));
    const finished = prevRef.current.filter((p) => !ids.has(p.id));
    prevRef.current = jobs;
    setActive(jobs);
    for (const p of finished) {
      try {
        const j = await api.get(`/api/jobs/${p.id}`);
        listeners.current.get(p.id)?.forEach((fn) => fn(j));
        listeners.current.delete(p.id);
        if (j.status === "error") toast(`${JOB_LABEL[j.kind] || "Tarea"}: ${j.error}`, "error", 7000);
      } catch {
        /* ignorado */
      }
    }
  }, [toast]);

  useEffect(() => {
    poll();
    const id = setInterval(poll, active.length ? 2500 : 15000);
    return () => clearInterval(id);
  }, [poll, active.length]);

  const track = useCallback((jobId, onDone) => {
    if (!jobId) return;
    if (onDone) {
      const set = listeners.current.get(jobId) || new Set();
      set.add(onDone);
      listeners.current.set(jobId, set);
    }
    if (!prevRef.current.some((j) => j.id === jobId)) {
      prevRef.current = [...prevRef.current, { id: jobId, kind: "", progress: "En cola…" }];
      setActive(prevRef.current);
    }
  }, []);

  return (
    <JobsCtx.Provider value={{ track, active }}>
      {children}
      {active.length > 0 && (
        <div className="jobs-indicator" role="status" aria-live="polite">
          <div className="spinner" />
          <span>
            {JOB_LABEL[active[0].kind] || "Trabajando"}
            {active[0].progress ? `: ${active[0].progress}` : "…"}
            {active.length > 1 ? ` (+${active.length - 1})` : ""}
          </span>
        </div>
      )}
    </JobsCtx.Provider>
  );
}

// Hook para esperar un trabajo concreto mostrando su progreso dentro de una pantalla.
export function useJobRunner() {
  const [progress, setProgress] = useState(null);
  const [running, setRunning] = useState(false);
  const run = useCallback(async (jobId) => {
    setRunning(true);
    setProgress("En cola…");
    try {
      return await waitJob(jobId, setProgress);
    } finally {
      setRunning(false);
      setProgress(null);
    }
  }, []);
  return { run, running, progress };
}

/* ---------------- Piezas ---------------- */
export function Spinner({ label }) {
  return (
    <div className="row muted small">
      <div className="spinner" />
      {label && <span>{label}</span>}
    </div>
  );
}

export function Modal({ title, children, onClose, width }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={width ? { width } : undefined}>
        <div className="row-between" style={{ marginBottom: 16 }}>
          <h2>{title}</h2>
          {onClose && (
            <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Cerrar">
              <X size={18} />
            </button>
          )}
        </div>
        {children}
      </div>
    </div>
  );
}

export function Empty({ title, children, action }) {
  return (
    <div className="empty">
      <Sigil size={56} />
      <h2>{title}</h2>
      {children && <p style={{ maxWidth: "46ch" }}>{children}</p>}
      {action}
    </div>
  );
}

// Pequeño astrolabio decorativo (marca de la app)
export function Sigil({ size = 32, on = true }) {
  const c = on ? "#E2BD74" : "#4A4570";
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <circle cx="32" cy="32" r="22" fill="none" stroke={c} strokeWidth="2" />
      <circle cx="32" cy="32" r="13" fill="none" stroke={c} strokeWidth="1.2" opacity=".6" />
      <path d="M32 6v8M32 50v8M6 32h8M50 32h8" stroke={c} strokeWidth="2" strokeLinecap="round" />
      <path d="M19 45 45 19" stroke={on ? "#EFE8D8" : c} strokeWidth="2" strokeLinecap="round" />
      <circle cx="32" cy="32" r="3" fill={on ? "#EFE8D8" : c} />
    </svg>
  );
}

// Tooltip que sigue al puntero (para gráficos)
export function useTooltip() {
  const [tip, setTip] = useState(null);
  const show = useCallback((e, content) => {
    const x = Math.min(e.clientX + 14, window.innerWidth - 300);
    const y = e.clientY + 14;
    setTip({ x, y, content });
  }, []);
  const hide = useCallback(() => setTip(null), []);
  const node = tip ? (
    <div className="tooltip" style={{ left: tip.x, top: tip.y }}>
      {tip.content}
    </div>
  ) : null;
  return { show, hide, node };
}

export function DemoBadge() {
  return <span className="badge-demo">Modo demo: respuestas simuladas</span>;
}

/* Campo del código 2FA. Acepta pegar texto con cualquier formato ("123 456", "Código: 123456"…)
   y, si se pega un código de recuperación (XXXXX-XXXXX), avisa con onRecovery. */
export function CodeInput({ value, onChange, onRecovery, autoFocus, ...rest }) {
  const digits = (t) => (t.match(/\d/g) || []).join("").slice(0, 6);
  const onPaste = (e) => {
    const text = (e.clipboardData || window.clipboardData)?.getData("text") || "";
    e.preventDefault();
    const rec = text.toUpperCase().match(/[A-Z2-9]{5}-?[A-Z2-9]{5}/);
    if (onRecovery && rec && /[A-Z]/.test(rec[0])) {
      onRecovery(rec[0].includes("-") ? rec[0] : rec[0].slice(0, 5) + "-" + rec[0].slice(5));
      return;
    }
    const six = text.match(/(?<!\d)\d{3}\s?\d{3}(?!\d)/);
    onChange(six ? digits(six[0]) : digits(text));
  };
  return (
    <input
      className="input code-input"
      type="text"
      inputMode="numeric"
      autoComplete="one-time-code"
      placeholder="123456"
      value={value}
      onChange={(e) => onChange(digits(e.target.value))}
      onPaste={onPaste}
      autoFocus={autoFocus}
      {...rest}
    />
  );
}
