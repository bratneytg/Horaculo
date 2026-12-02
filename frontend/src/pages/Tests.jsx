import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Clock, FlaskConical, Play, RotateCcw, Trash2, WandSparkles } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { TestIcon } from "../components/testviz.jsx";
import { cx, fmtDate } from "../lib.js";
import { Spinner, useJobRunner, useToast } from "../ui.jsx";

export default function Tests() {
  const { ai } = useApp();
  const [cat, setCat] = useState(null);
  const [focus, setFocus] = useState("");
  const toast = useToast();
  const job = useJobRunner();
  const navigate = useNavigate();

  const load = useCallback(() => api.get("/api/pruebas").then(setCat), []);
  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load, toast]);

  const newExperiment = async () => {
    try {
      const r = await api.post("/api/pruebas/experimentos", { focus: focus.trim() || null });
      const j = await job.run(r.job_id);
      toast("El oráculo ha diseñado un experimento para ti.", "xp");
      setFocus("");
      navigate(`/pruebas/${j.result.instrument}`);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const delExperiment = async (iid) => {
    if (!window.confirm("¿Borrar este experimento y sus resultados?")) return;
    await api.del(`/api/pruebas/experimentos/${iid.slice(3)}`);
    load();
  };

  if (!cat) return <div className="page"><Spinner label="Abriendo el gabinete…" /></div>;

  const byId = Object.fromEntries(cat.items.map((i) => [i.id, i]));
  const rec = cat.recommended && byId[cat.recommended];
  const inProgress = cat.items.filter((i) => i.in_progress?.answered > 0);
  const done = cat.items.filter((i) => i.last).sort((a, b) => new Date(b.last.completed_at) - new Date(a.last.completed_at));
  const pct = Math.round((cat.done_count / cat.total) * 100);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Pruebas</h1>
          <p>Cuestionarios científicos, juegos de decisión, dilemas y preguntas sobre tu vida. Cada prueba le da al oráculo un ángulo
            distinto, y lo más valioso aparece cuando lo que dicen las pruebas no coincide con lo que cuentas.</p>
        </div>
        <div className="tests-progress">
          <svg viewBox="0 0 44 44" width="64" height="64" aria-hidden="true">
            <circle cx="22" cy="22" r="18" fill="none" stroke="#2b2650" strokeWidth="4" />
            <circle cx="22" cy="22" r="18" fill="none" stroke="#bf954d" strokeWidth="4" strokeLinecap="round"
              strokeDasharray={`${(pct / 100) * 113.1} 113.1`} transform="rotate(-90 22 22)" />
          </svg>
          <div><b>{cat.done_count} de {cat.total}</b><span className="xs muted">pruebas hechas · {cat.xp} XP</span></div>
        </div>
      </header>

      {(rec || inProgress.length > 0) && (
        <section className="grid-2">
          {rec && (
            <Link to={`/pruebas/${rec.id}`} className="rec-card">
              <span className="muted small">{rec.runs ? "Toca repetir" : cat.done_count ? "Siguiente recomendada" : "Empieza por aquí"}</span>
              <div className="row" style={{ gap: 14, flexWrap: "nowrap" }}>
                <span className="test-hero-icon"><TestIcon name={rec.icon} size={26} /></span>
                <div className="stack-sm">
                  <h2>{rec.name}</h2>
                  <span className="muted small">{rec.tagline}</span>
                </div>
              </div>
              <span className="btn btn-primary" style={{ justifySelf: "start" }}><Play size={15} /> Empezar · {rec.minutes} min</span>
            </Link>
          )}
          {inProgress.length > 0 && (
            <div className="plate stack-sm">
              <h3>A medias</h3>
              {inProgress.map((i) => (
                <Link key={i.id} to={`/pruebas/${i.id}`} className="progress-row">
                  <TestIcon name={i.icon} size={18} />
                  <span>{i.name}</span>
                  <div className="xpbar" style={{ flex: 1 }}><div style={{ width: `${(i.in_progress.answered / i.in_progress.total) * 100}%` }} /></div>
                  <span className="xs faint">{i.in_progress.answered}/{i.in_progress.total}</span>
                </Link>
              ))}
            </div>
          )}
        </section>
      )}

      {done.length > 0 && (
        <section className="stack">
          <div className="section-title"><div><h2>Tu ficha</h2><p>El último resultado de cada prueba</p></div></div>
          <div className="ficha">
            {done.map((i) => (
              <Link key={i.id} to={`/pruebas/resultado/${i.last.id}`} className="ficha-card">
                <div className="row-between"><span className="row small" style={{ gap: 8 }}><TestIcon name={i.icon} size={16} /> {i.name}</span>
                  <span className="xs faint">{fmtDate(i.last.completed_at)}</span></div>
                <p className="small" style={{ margin: 0 }}>{i.last.headline}</p>
                {i.last.has_reading && <span className="xs brass">Con lectura del oráculo</span>}
              </Link>
            ))}
          </div>
        </section>
      )}

      {cat.groups.map((g) => {
        const items = cat.items.filter((i) => i.group === g.key);
        if (g.key === "experimentos") {
          return (
            <section key={g.key} className="engraved stack">
              <div className="section-title"><div><h2 className="row"><FlaskConical size={20} /> {g.name}</h2><p>{g.desc}</p></div></div>
              <div className="plate stack">
                <p className="muted" style={{ margin: 0 }}>
                  El oráculo revisa tu perfil, tus pruebas y tus relatos, elige las hipótesis sobre ti de las que está menos seguro y diseña
                  un experimento a medida para confirmarlas o tumbarlas.
                </p>
                <div className="row">
                  <input className="input" style={{ flex: 1, minWidth: 220 }} value={focus} maxLength={500} onChange={(e) => setFocus(e.target.value)}
                    placeholder="Opcional: ¿sobre qué? (p. ej. «por qué dejo los proyectos», «mi relación con el dinero»)" />
                  <button className="btn btn-primary" onClick={newExperiment} disabled={job.running || !ai?.enabled} title={!ai?.enabled ? "La IA no está configurada" : ""}>
                    <WandSparkles size={16} /> {job.running ? job.progress : "Diseñar un experimento"}
                  </button>
                </div>
              </div>
              {items.length > 0 && <div className="test-grid">{items.map((i) => <TestCard key={i.id} i={i} onDelete={() => delExperiment(i.id)} />)}</div>}
            </section>
          );
        }
        return (
          <section key={g.key} className="engraved stack">
            <div className="section-title"><div><h2>{g.name}</h2><p>{g.desc}</p></div>
              <span className="xs faint">{items.filter((i) => i.runs).length}/{items.length}</span></div>
            <div className="test-grid">{items.map((i) => <TestCard key={i.id} i={i} />)}</div>
          </section>
        );
      })}

      <p className="xs faint" style={{ maxWidth: "80ch" }}>
        Los cuestionarios son instrumentos validados de uso libre (la fuente aparece en cada uno), traducidos para Horaculo. Las puntuaciones
        se calculan en tu servidor; solo si no marcas «solo para mí», el resultado se usa para construir tu perfil con la IA.
        Nada de esto es un diagnóstico.
      </p>
    </div>
  );
}

function TestCard({ i, onDelete }) {
  const status = i.in_progress?.answered > 0 ? { t: `A medias · ${Math.round((i.in_progress.answered / i.in_progress.total) * 100)} %`, c: "var(--brass)" }
    : i.due ? { t: "Toca repetir", c: "var(--brass)" }
      : i.last ? { t: `Hecha · ${fmtDate(i.last.completed_at)}`, c: "var(--pos)" } : null;
  return (
    <div className={cx("test-card-mini", i.last && "done")}>
      <Link to={`/pruebas/${i.id}`} className="test-card-link">
        <div className="row-between" style={{ alignItems: "flex-start" }}>
          <span className="test-icon"><TestIcon name={i.icon} size={20} /></span>
          {status && <span className="tag tag-dot" style={{ "--c": status.c }}>{status.t}</span>}
        </div>
        <h3>{i.name}</h3>
        <p className="small muted" style={{ margin: 0 }}>{i.tagline}</p>
        <span className="row xs faint" style={{ gap: 6, marginTop: "auto" }}>
          <Clock size={12} /> {i.minutes} min · +{i.xp} XP{i.runs > 1 ? ` · ${i.runs} veces` : ""}
          {i.last && !i.in_progress && <><RotateCcw size={12} style={{ marginLeft: 6 }} /> repetible</>}
        </span>
      </Link>
      {onDelete && (
        <button className="btn btn-ghost btn-icon btn-sm test-del" aria-label="Borrar experimento" title="Borrar experimento" onClick={onDelete}><Trash2 size={14} /></button>
      )}
    </div>
  );
}
