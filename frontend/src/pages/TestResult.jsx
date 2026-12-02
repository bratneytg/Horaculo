import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Check, CircleHelp, Info, Lock, LockOpen, PenLine, RotateCcw, Sparkles, Trash2, X } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import {
  BartChart, BigFiveView, DivergingBars, LifeWheel, Quadrant, SpectrumList, TestIcon, TrendLines, ValuesWheel,
} from "../components/testviz.jsx";
import { CATEGORIES, DEPTH, fmtDate } from "../lib.js";
import { DemoBadge, Spinner, useJobRunner, useToast } from "../ui.jsx";

const VERDICT = {
  confirmada: { label: "Confirmada", icon: Check, c: "var(--pos)" },
  matizada: { label: "Matizada", icon: CircleHelp, c: "var(--brass)" },
  refutada: { label: "Refutada", icon: X, c: "var(--neg)" },
  sin_datos: { label: "Sin datos", icon: CircleHelp, c: "var(--faint)" },
};

const TK_LABEL = { comp: "Competir", col: "Colaborar", com: "Negociar", evi: "Evitar", ced: "Ceder" };
const CTX_NAME = { trabajo: "Trabajo", pareja: "Pareja", amigos: "Amigos", familia: "Familia", desconocidos: "Desconocidos" };
const TK_ANCHORS = [
  { label: "Competir", x: 90, y: 10 }, { label: "Colaborar", x: 90, y: 90 }, { label: "Negociar", x: 50, y: 50 },
  { label: "Evitar", x: 10, y: 10 }, { label: "Ceder", x: 10, y: 90 },
];

export default function TestResult() {
  const { sid } = useParams();
  const { ai } = useApp();
  const [d, setD] = useState(null);
  const toast = useToast();
  const job = useJobRunner();
  const navigate = useNavigate();

  const load = useCallback(() => api.get(`/api/pruebas/r/${sid}`).then((r) => { setD(r); return r; }), [sid]);
  useEffect(() => {
    load()
      .then((r) => r.reading_job && job.run(r.reading_job).then(load))
      .catch((e) => toast(e.message, "error"));
  }, [load]); // eslint-disable-line react-hooks/exhaustive-deps

  const askReading = async () => {
    try {
      const r = await api.post(`/api/pruebas/r/${sid}/lectura`);
      await job.run(r.job_id);
      await load();
      toast("El oráculo ha leído tu prueba.", "xp");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const togglePrivate = async () => {
    try {
      await api.patch(`/api/pruebas/r/${sid}`, { private: !d.private });
      await load();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const remove = async () => {
    if (!window.confirm("¿Borrar este resultado? Las respuestas abiertas que se guardaron en tu diario se conservan.")) return;
    await api.del(`/api/pruebas/s/${sid}`);
    navigate("/pruebas");
  };

  if (!d) return <div className="page"><Spinner label="Calculando…" /></div>;
  const { result: r, definition: def, reading } = d;
  const vis = def.visual;
  const data = r.data || {};
  const scales = r.scales || [];

  return (
    <div className="page" style={{ maxWidth: 1040 }}>
      <Link to="/pruebas" className="small"><ArrowLeft size={14} style={{ display: "inline", verticalAlign: -2 }} /> Todas las pruebas</Link>
      <header className="test-hero">
        <span className="test-hero-icon"><TestIcon name={def.icon} size={30} /></span>
        <div className="stack-sm">
          <span className="muted small">{def.name} · {fmtDate(d.completed_at)}{d.private ? " · solo para ti" : ""}</span>
          <p className="headline" style={{ maxWidth: "50ch", margin: 0 }}>{r.headline}</p>
        </div>
      </header>

      {r.flags?.map((f, i) => (
        <div key={i} className={`banner ${f.level === "care" ? "banner-risk" : "banner-warn"}`}>
          {f.level === "care" ? <AlertTriangle size={18} color="#E5625E" /> : <Info size={18} color="#E2BD74" />}
          <span>{f.text}</span>
        </div>
      ))}

      {vis === "bigfive" && <section className="plate"><BigFiveView data={data} /></section>}
      {vis === "values" && <section className="plate"><ValuesWheel values={data.values} higher={data.higher} /></section>}
      {vis === "attachment" && (
        <section className="grid-2">
          <div className="plate">
            <Quadrant x={data.anxiety} y={data.avoidance} min={1} max={7} mid={4} xLabels={["Tranquilo", "Ansioso"]} yLabels={["Cercano", "Distante"]}
              zones={[{ label: "Seguro", x: 2.5, y: 2.5, on: data.style === "seguro" }, { label: "Ansioso", x: 5.5, y: 2.5, on: data.style === "preocupado" },
                { label: "Evitativo", x: 2.5, y: 5.5, on: data.style === "evitativo" }, { label: "Temeroso", x: 5.5, y: 5.5, on: data.style === "temeroso" }]} />
          </div>
          <div className="plate"><SpectrumList scales={scales} /></div>
        </section>
      )}
      {vis === "conflict" && (
        <section className="grid-2">
          <div className="plate">
            <Quadrant x={data.x} y={data.y} xLabels={["Te callas", "Te defiendes"]} yLabels={["Lo tuyo", "Lo de los dos"]} anchors={TK_ANCHORS} />
          </div>
          <div className="plate stack-sm">
            <h3>Según con quién</h3>
            <table className="table-plain">
              <tbody>
                {Object.entries(data.by_ctx || {}).map(([ctx, c]) => {
                  const top = Object.entries(c).sort((a, b) => b[1] - a[1])[0];
                  return <tr key={ctx}><td className="muted">{CTX_NAME[ctx]}</td><td>{TK_LABEL[top[0]]}{top[1] > 1 ? ` (${top[1]})` : ""}</td></tr>;
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {vis === "moral" && (
        <section className="plate">
          <Quadrant x={data.ih} y={data.ib} min={1} max={7} mid={4} xLabels={["No dañar", "El fin justifica"]} yLabels={["Los míos primero", "Todos por igual"]}
            zones={[{ label: "Sentido común", x: 2.5, y: 2.5, on: data.quadrant === "Moral del sentido común" },
              { label: "Pragmático duro", x: 5.5, y: 2.5, on: data.quadrant === "Pragmático duro" },
              { label: "Altruista de principios", x: 2.5, y: 5.6, on: data.quadrant === "Altruista de principios" },
              { label: "Utilitarista", x: 5.5, y: 5.6, on: data.quadrant === "Utilitarista de manual" }]} />
        </section>
      )}
      {vis === "duel" && <section className="plate"><DivergingBars axes={data.axes} /></section>}
      {vis === "wheel" && <section className="plate"><LifeWheel areas={data.areas} /></section>}
      {vis === "bart" && <section className="plate"><BartChart trials={data.trials} /></section>}

      {!["attachment", "open", "duel"].includes(vis) && scales.length > 0 && (
        <section className="plate">
          <div className="section-title"><div><h2>{vis === "bigfive" ? "Los cinco dominios" : "Tus puntuaciones"}</h2></div></div>
          <SpectrumList scales={scales} refLabel={vis === "wheel" ? "Lo que te importa" : undefined} />
        </section>
      )}

      {r.summary?.length > 0 && (
        <section className="engraved stack">
          <h2>Lo que significa</h2>
          <ul className="list-plain">{r.summary.map((s, i) => <li key={i}>{s}</li>)}</ul>
        </section>
      )}

      {r.entries?.length > 0 && (
        <section className="plate stack-sm">
          <h3>Guardado en tu diario</h3>
          {r.entries.map((e) => (
            <Link key={e.id} to={`/diario/${e.id}`} className="history-item">
              <span className="xs faint">{CATEGORIES[e.category]}</span>
              <b>{e.question}</b>
            </Link>
          ))}
        </section>
      )}

      {def.hypotheses?.length > 0 && !reading && (
        <section className="plate stack-sm">
          <h3>Las hipótesis del oráculo</h3>
          <ul className="list-plain small">{def.hypotheses.map((h) => <li key={h.key}>{h.statement}</li>)}</ul>
        </section>
      )}

      <section className="plate reading stack">
        <div className="row-between">
          <h2 className="row"><Sparkles size={20} color="#E2BD74" /> La lectura del oráculo</h2>
          {reading?._mock && <DemoBadge />}
        </div>
        {job.running ? (
          <Spinner label={job.progress || "El oráculo está leyendo…"} />
        ) : reading ? (
          <Reading reading={reading} />
        ) : d.private ? (
          <p className="muted" style={{ margin: 0 }}>Este resultado es solo para ti, así que no se envía a la IA. Si cambias de idea, quítale el candado.</p>
        ) : (
          <div className="stack-sm">
            <p className="muted" style={{ margin: 0 }}>
              Las puntuaciones dicen cómo te ves. El oráculo puede cruzarlas con tus relatos, tu perfil y tus otras pruebas para decirte
              dónde coinciden y, sobre todo, dónde no.
            </p>
            <button className="btn btn-primary" style={{ justifySelf: "start" }} onClick={askReading} disabled={!ai?.enabled}>
              <Sparkles size={16} /> Pedir la lectura
            </button>
          </div>
        )}
      </section>

      {d.history.length > 1 && scales.length > 0 && (
        <section className="plate">
          <div className="section-title"><div><h2>Evolución</h2><p>Cómo han cambiado tus resultados entre repeticiones</p></div></div>
          <TrendLines history={d.history} scales={scales} />
          <div className="stack-sm" style={{ marginTop: 12 }}>
            {[...d.history].reverse().map((h) => (
              <Link key={h.id} to={`/pruebas/resultado/${h.id}`} className="history-item">
                <span className="xs faint">{fmtDate(h.completed_at)}{String(h.id) === String(sid) ? " · este" : ""}</span>
                <b>{h.headline}</b>
              </Link>
            ))}
          </div>
        </section>
      )}

      <div className="row">
        <Link className="btn btn-primary" to={`/pruebas/${d.instrument}`}><RotateCcw size={15} /> Repetir</Link>
        <button className="btn" onClick={togglePrivate}>
          {d.private ? <><LockOpen size={15} /> Dejar que la IA lo use</> : <><Lock size={15} /> Hacerlo solo para mí</>}
        </button>
        <button className="btn btn-ghost btn-danger" onClick={remove}><Trash2 size={15} /> Borrar resultado</button>
      </div>
      <p className="xs faint" style={{ maxWidth: "80ch" }}>Fuente: {def.source} Es una herramienta de autoconocimiento, no un diagnóstico.</p>
    </div>
  );
}

function Reading({ reading }) {
  return (
    <div className="stack">
      {reading.risk_note && (
        <div className="banner banner-risk"><AlertTriangle size={18} color="#E5625E" /><span>{reading.risk_note}</span></div>
      )}
      <div className="prose" style={{ fontSize: "1.0625rem", lineHeight: 1.75 }}>{reading.summary}</div>
      {reading.hypotheses?.length > 0 && (
        <div className="stack-sm">
          <h3>Hipótesis</h3>
          {reading.hypotheses.map((h) => {
            const v = VERDICT[h.verdict] || VERDICT.sin_datos;
            const I = v.icon;
            return (
              <div key={h.key} className="verdict">
                <span className="tag" style={{ color: v.c, borderColor: v.c }}><I size={12} /> {v.label}</span>
                <div><b>{h.statement}</b><div className="small muted">{h.evidence}</div></div>
              </div>
            );
          })}
        </div>
      )}
      {reading.contradicts?.length > 0 && (
        <div className="stack-sm">
          <h3>Donde no encaja</h3>
          {reading.contradicts.map((c, i) => (
            <div key={i} className="mirror">
              <div><span>La prueba dice</span>{c.point}</div>
              <div><span>Tu historia muestra</span>{c.evidence}</div>
              <div className="interp">{c.reading}</div>
            </div>
          ))}
        </div>
      )}
      {reading.confirms?.length > 0 && (
        <div className="stack-sm">
          <h3>Lo que confirma</h3>
          <ul className="list-plain small">{reading.confirms.map((c, i) => <li key={i}><b>{c.point}.</b> <span className="muted">{c.evidence}</span></li>)}</ul>
        </div>
      )}
      {reading.implications?.length > 0 && (
        <div className="stack-sm">
          <h3>Qué implica en tu vida</h3>
          <ul className="list-plain small">{reading.implications.map((x, i) => <li key={i}>{x}</li>)}</ul>
        </div>
      )}
      {reading.follow_up_questions?.length > 0 && (
        <div className="stack-sm">
          <h3>Para aclararlo</h3>
          <p className="small faint" style={{ margin: 0 }}>Estas preguntas ya están en tu lista de «Escribir».</p>
          {reading.follow_up_questions.map((q, i) => (
            <div key={i} className="row-between" style={{ gap: 8 }}>
              <span>{q.text} <span className="tag">{DEPTH[q.depth]}</span></span>
              <Link className="btn btn-sm" to={`/escribir?modo=pregunta&cat=${q.category}`}><PenLine size={13} /> Responder</Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
