import { useCallback, useEffect, useState } from "react";
import { Check, Play, Plus, RotateCcw, X } from "lucide-react";
import { api } from "../api.js";
import { CATEGORIES } from "../lib.js";
import { Empty, Modal, Spinner, useToast } from "../ui.jsx";

const COLS = [
  { key: "todo", label: "Por hacer" },
  { key: "doing", label: "En marcha" },
  { key: "done", label: "Cumplidas" },
];
const DIFF = { facil: 1, media: 2, dificil: 3 };
const DIFF_LABEL = { facil: "Fácil", media: "Media", dificil: "Difícil" };

export default function Missions() {
  const [items, setItems] = useState(null);
  const [level, setLevel] = useState(null);
  const [adding, setAdding] = useState(false);
  const [mobileCol, setMobileCol] = useState("todo");
  const toast = useToast();

  const load = useCallback(async () => {
    const [m, s] = await Promise.all([api.get("/api/missions"), api.get("/api/stats")]);
    setItems(m);
    setLevel(s.level);
  }, []);
  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load, toast]);

  const move = async (m, status) => {
    try {
      const r = await api.patch(`/api/missions/${m.id}`, { status });
      if (r.xp_gained) toast(`Misión cumplida. +${r.xp_gained} XP`, "xp");
      await load();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  if (!items) return <div className="page"><Spinner label="Cargando misiones…" /></div>;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Misiones</h1>
          <p>Las recomendaciones del oráculo convertidas en acciones. Cumplirlas vale más XP que escribir: el autoconocimiento que no cambia nada se queda en curiosidad.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setAdding(true)}><Plus size={16} /> Nueva misión</button>
      </header>

      {level && (
        <div className="stack-sm" style={{ maxWidth: 560 }}>
          <div className="row-between small">
            <span>Nivel {level.level}: {level.name}, {level.xp} XP</span>
            <span className="muted">{level.next_threshold ? `${level.next_threshold - level.xp} para ${level.next_name}` : "Nivel máximo"}</span>
          </div>
          <div className="xpbar"><div style={{ width: `${level.progress * 100}%` }} /></div>
        </div>
      )}

      {items.length === 0 ? (
        <Empty title="Sin misiones todavía">
          Se crean solas cuando generas tu perfil, o puedes añadirlas tú o desde una simulación.
        </Empty>
      ) : (
        <>
          <div className="seg mobile-only" style={{ display: "none" }}>
            {COLS.map((c) => <button key={c.key} aria-pressed={mobileCol === c.key} onClick={() => setMobileCol(c.key)}>{c.label}</button>)}
          </div>
          <div className="board">
            {COLS.map((c) => {
              const list = items.filter((m) => m.status === c.key);
              return (
                <section key={c.key} className={"board-col" + (mobileCol === c.key ? " current" : "")}>
                  <div className="col-head"><h2 style={{ fontSize: "1.25rem" }}>{c.label}</h2><span className="muted small">{list.length}</span></div>
                  <div className="stack-sm" style={{ gap: 12 }}>
                    {list.length === 0 && <p className="small faint">Nada aquí.</p>}
                    {list.map((m) => (
                      <article key={m.id} className={"mission" + (m.status === "done" ? " done" : "")}>
                        <div className="row-between">
                          <span className="row" style={{ gap: 8 }}>
                            <span className="tag">{CATEGORIES[m.area]}</span>
                            <span className="diff" title={`Dificultad ${DIFF_LABEL[m.difficulty]}`} aria-label={`Dificultad ${DIFF_LABEL[m.difficulty]}`}>
                              {[1, 2, 3].map((i) => <i key={i} className={i <= DIFF[m.difficulty] ? "on" : ""} />)}
                            </span>
                          </span>
                          <span className="xp-chip">+{m.xp} XP</span>
                        </div>
                        <h3>{m.title}</h3>
                        {m.why && <p className="small muted" style={{ margin: 0 }}>{m.why}</p>}
                        {m.first_step && m.status !== "done" && <p className="small" style={{ margin: 0 }}><span className="faint">Primer paso: </span>{m.first_step}</p>}
                        <div className="row" style={{ gap: 6 }}>
                          {m.status === "todo" && <button className="btn btn-sm" onClick={() => move(m, "doing")}><Play size={13} /> Empezar</button>}
                          {m.status !== "done" && <button className="btn btn-sm btn-primary" onClick={() => move(m, "done")}><Check size={13} /> Cumplida</button>}
                          {m.status === "done" && <button className="btn btn-sm btn-ghost" onClick={() => move(m, "todo")}><RotateCcw size={13} /> Reabrir</button>}
                          {m.status !== "done" && <button className="btn btn-sm btn-ghost" onClick={() => move(m, "dismissed")} title="Descartar" aria-label="Descartar"><X size={13} /></button>}
                        </div>
                      </article>
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        </>
      )}

      {adding && <AddMission onClose={() => setAdding(false)} onSaved={() => { setAdding(false); load(); }} />}
    </div>
  );
}

function AddMission({ onClose, onSaved }) {
  const [title, setTitle] = useState("");
  const [firstStep, setFirstStep] = useState("");
  const [area, setArea] = useState("otros");
  const [difficulty, setDifficulty] = useState("media");
  const toast = useToast();
  const save = async () => {
    try {
      await api.post("/api/missions", { title, first_step: firstStep || null, area, difficulty });
      onSaved();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  return (
    <Modal title="Nueva misión" onClose={onClose}>
      <div className="stack">
        <label className="field">Qué vas a hacer<input className="input" value={title} onChange={(e) => setTitle(e.target.value)} autoFocus maxLength={200} /></label>
        <label className="field">Primer paso (opcional)<input className="input" value={firstStep} onChange={(e) => setFirstStep(e.target.value)} maxLength={500} /></label>
        <label className="field">Área
          <select className="select" value={area} onChange={(e) => setArea(e.target.value)}>
            {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <div className="field"><span>Dificultad</span>
          <div className="seg">{Object.entries(DIFF_LABEL).map(([k, v]) => <button key={k} aria-pressed={difficulty === k} onClick={() => setDifficulty(k)}>{v}</button>)}</div>
        </div>
        <div className="row" style={{ justifyContent: "flex-end" }}>
          <button className="btn" onClick={onClose}>Cancelar</button>
          <button className="btn btn-primary" disabled={title.trim().length < 2} onClick={save}>Crear misión</button>
        </div>
      </div>
    </Modal>
  );
}
