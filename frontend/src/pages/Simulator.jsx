import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { GitFork, Mic, Plus, X } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import Recorder from "../components/Recorder.jsx";
import { HORIZONS, fmtDate } from "../lib.js";
import { useJobRunner, useToast } from "../ui.jsx";

const EXAMPLES = [
  "Dejo mi trabajo actual para dedicarme a tiempo completo a uno de mis proyectos de apps.",
  "Me ofrecen un ascenso con más sueldo pero el doble de responsabilidad y menos tiempo libre.",
  "Vuelvo a mi país de origen el año que viene.",
  "Le digo a una persona cercana algo que llevo tiempo callándome.",
];

export default function Simulator() {
  const { ai } = useApp();
  const [situation, setSituation] = useState("");
  const [options, setOptions] = useState([""]);
  const [horizon, setHorizon] = useState("6m");
  const [context, setContext] = useState("");
  const [history, setHistory] = useState([]);
  const [dictate, setDictate] = useState(false);
  const toast = useToast();
  const navigate = useNavigate();
  const job = useJobRunner();

  useEffect(() => {
    api.get("/api/scenarios").then(setHistory).catch(() => {});
  }, []);

  const run = async () => {
    try {
      const r = await api.post("/api/scenarios", {
        situation, horizon, context: context || null, options: options.map((o) => o.trim()).filter(Boolean),
      });
      await job.run(r.job_id);
      navigate(`/simulador/${r.scenario.id}`);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  if (job.running) {
    return (
      <div className="page">
        <div className="empty" style={{ padding: "96px 20px" }}>
          <svg width="120" height="120" viewBox="0 0 120 120" aria-hidden="true" className="astro-draw" style={{ transformOrigin: "60px 60px" }}>
            <circle cx="20" cy="60" r="7" fill="#e2bd74" />
            {[20, 60, 100].map((y, i) => (
              <g key={y}>
                <path d={`M27,60 C55,60 50,${y} 78,${y}`} fill="none" stroke="#4a4570" strokeWidth="1.5" />
                <circle cx="84" cy={y} r={6 - i} fill={["#00a888", "#338ced", "#e76624"][i]} />
              </g>
            ))}
          </svg>
          <h2>Proyectando futuros posibles</h2>
          <p>{job.progress}</p>
          <p className="small faint" style={{ maxWidth: "50ch" }}>El oráculo cruza la situación con tu perfil y tus relatos. Puedes salir: la simulación quedará en tu historial.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Simulador</h1>
          <p>Plantea una decisión o una situación hipotética. El oráculo usa tu perfil para predecir lo que probablemente harías tú, no lo que haría una persona cualquiera.</p>
        </div>
      </header>

      <div className="sim-layout">
        <div className="stack" style={{ gap: 22 }}>
          <label className="field">
            ¿Qué situación quieres simular?
            <textarea className="textarea" value={situation} onChange={(e) => setSituation(e.target.value)} placeholder="Describe la situación con detalle: qué está en juego, quién está implicado, qué te preocupa…" />
          </label>
          <div className="row">
            <button className="btn btn-sm btn-ghost" onClick={() => setDictate(!dictate)}><Mic size={14} /> {dictate ? "Cerrar micrófono" : "Contarlo por voz"}</button>
            {!situation && EXAMPLES.slice(0, 2).map((ex) => (
              <button key={ex} className="btn btn-sm btn-ghost faint" onClick={() => setSituation(ex)} style={{ maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", display: "inline-block", lineHeight: "34px" }}>
                {ex}
              </button>
            ))}
          </div>
          {dictate && <Recorder onTranscript={(t) => { setSituation((s) => (s ? s + "\n\n" : "") + t); setDictate(false); }} />}

          <div className="field">
            <span>Opciones que estás considerando (opcional)</span>
            <div className="stack-sm">
              {options.map((o, i) => (
                <div key={i} className="option-row">
                  <input className="input" value={o} placeholder={`Opción ${i + 1}`} onChange={(e) => setOptions(options.map((x, k) => (k === i ? e.target.value : x)))} maxLength={300} />
                  {options.length > 1 && (
                    <button className="btn btn-ghost btn-icon" aria-label="Quitar opción" onClick={() => setOptions(options.filter((_, k) => k !== i))}><X size={16} /></button>
                  )}
                </div>
              ))}
              {options.length < 4 && (
                <button className="btn btn-sm btn-ghost" style={{ justifySelf: "start" }} onClick={() => setOptions([...options, ""])}><Plus size={14} /> Añadir opción</button>
              )}
            </div>
            <span className="hint">El oráculo añadirá alguna alternativa que no hayas pensado.</span>
          </div>

          <div className="field">
            <span>Horizonte</span>
            <div className="seg">
              {Object.entries(HORIZONS).map(([k, v]) => (
                <button key={k} aria-pressed={horizon === k} onClick={() => setHorizon(k)}>{v}</button>
              ))}
            </div>
          </div>

          <label className="field">
            Contexto extra (opcional)
            <input className="input" value={context} onChange={(e) => setContext(e.target.value)} placeholder="Ahorros, plazos, personas implicadas…" maxLength={4000} />
          </label>

          <div className="row">
            <button className="btn btn-primary btn-lg" onClick={run} disabled={situation.trim().length < 10 || !ai?.enabled}>
              <GitFork size={18} /> Simular futuros
            </button>
            {!ai?.enabled && <span className="hint">Necesita la API de Claude configurada.</span>}
          </div>
        </div>

        <aside className="plate plate-tight">
          <h3 style={{ marginBottom: 4 }}>Simulaciones anteriores</h3>
          {history.length === 0 ? (
            <p className="small muted">Aquí aparecerán tus simulaciones.</p>
          ) : (
            history.map((h) => (
              <Link key={h.id} to={`/simulador/${h.id}`} className="history-item">
                <b>{h.title}</b>
                <span className="faint xs">
                  {fmtDate(h.created_at)}, {HORIZONS[h.horizon]}
                  {h.status === "error" ? ", falló" : h.status === "pending" ? ", en curso" : h.recommended ? `. Recomendado: ${h.recommended}` : ""}
                </span>
              </Link>
            ))
          )}
        </aside>
      </div>
    </div>
  );
}
