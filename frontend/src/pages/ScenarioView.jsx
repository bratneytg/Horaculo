import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, ChevronDown, CornerDownRight, Hand, Plus, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { HORIZONS, KIND_COLORS, KIND_LABEL, MID, NEG, POS, fmtDate } from "../lib.js";
import { DemoBadge, Modal, Spinner, useJobRunner, useToast, useTooltip } from "../ui.jsx";

const OUT_LABEL = { wellbeing: "Bienestar", money: "Dinero", relationships: "Relaciones", growth: "Crecimiento" };
const DIR_COLOR = { favorable: POS, desfavorable: NEG, mixto: MID };

export default function ScenarioView() {
  const { id } = useParams();
  const [sc, setSc] = useState(null);
  const [open, setOpen] = useState({});
  const [deep, setDeep] = useState(null); // {path, scen}
  const toast = useToast();
  const navigate = useNavigate();
  const job = useJobRunner();

  const load = useCallback(() => api.get(`/api/scenarios/${id}`).then(setSc).catch((e) => toast(e.message, "error")), [id, toast]);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (sc?.status !== "pending") return;
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [sc, load]);

  const addMission = async (title, detail) => {
    try {
      await api.post("/api/missions", { title: title.slice(0, 200), detail, source: "scenario", scenario_id: sc.id, area: "decisiones", difficulty: "media" });
      toast("Añadida a tus misiones.", "xp");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const del = async () => {
    await api.del(`/api/scenarios/${id}`);
    navigate("/simulador");
  };

  if (!sc) return <div className="page"><Spinner label="Cargando simulación…" /></div>;
  if (sc.status === "pending") return <div className="page"><Spinner label="La simulación aún está en marcha…" /></div>;
  if (sc.status === "error" || !sc.result) {
    return (
      <div className="page">
        <h1>La simulación falló</h1>
        <p className="muted">Vuelve a intentarlo desde el simulador.</p>
        <div className="row"><Link className="btn" to="/simulador">Volver</Link><button className="btn btn-danger" onClick={del}>Borrar</button></div>
      </div>
    );
  }

  const r = sc.result;
  const recName = r.recommendation.path_name?.trim().toLowerCase();

  return (
    <div className="page">
      <Link to="/simulador" className="row small" style={{ gap: 6, textDecoration: "none" }}><ArrowLeft size={14} /> Simulador</Link>
      <header className="stack-sm">
        <div className="row">
          <span className="tag">Horizonte: {HORIZONS[sc.horizon]}</span>
          <span className="faint xs">{fmtDate(sc.created_at)}</span>
          {r._mock && <DemoBadge />}
        </div>
        <h1>{r.title || sc.title}</h1>
        <p className="muted prose" style={{ margin: 0 }}>{sc.situation}</p>
        {sc.parent_id && <Link className="small" to={`/simulador/${sc.parent_id}`}>Viene de otra simulación</Link>}
      </header>

      <p className="prose-serif">{r.reading}</p>

      <section className="plate">
        <div className="section-title">
          <div><h2>Árbol de futuros</h2><p>Cada rama es un camino; cada punto, un escenario. El tamaño es su probabilidad.</p></div>
        </div>
        <FutureTree result={r} recName={recName} onPick={(pi, si) => {
          setOpen((o) => ({ ...o, [`${pi}-${si}`]: true }));
          document.getElementById(`scen-${pi}-${si}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
        }} />
      </section>

      {r.key_factors.length > 0 && (
        <section className="engraved">
          <div className="section-title"><div><h2>Qué va a pesar</h2><p>Factores clave por peso (1-10)</p></div></div>
          <div className="stack-sm">
            {[...r.key_factors].sort((a, b) => b.weight - a.weight).map((k, i) => (
              <div key={i} style={{ display: "grid", gridTemplateColumns: "minmax(120px, 240px) 1fr 170px", gap: 14, alignItems: "center" }}>
                <span className="small">{k.factor}</span>
                <div className="xpbar" style={{ height: 10 }}><div style={{ width: `${k.weight * 10}%`, background: DIR_COLOR[k.direction] }} /></div>
                <span className="xs muted row" style={{ gap: 6 }}>
                  {k.direction}{k.controllable && <span title="Depende de ti" className="row" style={{ gap: 3 }}><Hand size={12} /> depende de ti</span>}
                </span>
              </div>
            ))}
          </div>
          <div className="legend" style={{ marginTop: 12 }}>
            <span><i style={{ "--c": POS }} />Favorable</span><span><i style={{ "--c": MID }} />Mixto</span><span><i style={{ "--c": NEG }} />Desfavorable</span>
          </div>
        </section>
      )}

      <section className="stack">
        <h2>Caminos</h2>
        <div className="legend">
          {Object.entries(KIND_LABEL).map(([k, v]) => <span key={k}><i style={{ "--c": KIND_COLORS[k] }} />{v}</span>)}
        </div>
        {r.paths.map((p, pi) => {
          const recommended = p.name.trim().toLowerCase() === recName;
          return (
            <article key={pi} className={"path" + (recommended ? " recommended" : "")}>
              <div className="row-between">
                <div className="stack-sm" style={{ gap: 2 }}>
                  <div className="row">
                    <h3>{p.name}</h3>
                    {recommended && <span className="tag" style={{ borderColor: "var(--brass-mark)", color: "var(--brass)" }}>Recomendado</span>}
                    {!p.from_user && <span className="tag">Alternativa del oráculo</span>}
                  </div>
                  <span className="small muted">{p.action}</span>
                </div>
                <div className="stat" style={{ textAlign: "right" }}><b>{p.score}</b><span>valor esperado</span></div>
              </div>

              <div className="probbar" role="img" aria-label={p.scenarios.map((s) => `${KIND_LABEL[s.kind]} ${s.probability}%`).join(", ")}>
                {p.scenarios.map((s, si) => (
                  <button key={si} style={{ flex: s.probability, background: KIND_COLORS[s.kind] }} title={`${KIND_LABEL[s.kind]}: ${s.probability}%`}
                    onClick={() => setOpen((o) => ({ ...o, [`${pi}-${si}`]: !o[`${pi}-${si}`] }))} aria-label={`${KIND_LABEL[s.kind]} ${s.probability}%`} />
                ))}
              </div>

              <div className="banner" style={{ background: "var(--sunk)" }}>
                <CornerDownRight size={16} color="#E2BD74" />
                <div><b>Lo que probablemente harías tú:</b> {p.likely_you}</div>
              </div>

              <div className="scen-list">
                {p.scenarios.map((s, si) => {
                  const k = `${pi}-${si}`;
                  return (
                    <div key={si} className="scen" id={`scen-${k}`}>
                      <button onClick={() => setOpen((o) => ({ ...o, [k]: !o[k] }))} aria-expanded={!!open[k]}>
                        <span style={{ width: 12, height: 12, borderRadius: 3, background: KIND_COLORS[s.kind] }} />
                        <span><b>{s.title}</b> <span className="faint small">{KIND_LABEL[s.kind]}, {s.probability}%</span></span>
                        <ChevronDown size={16} style={{ transform: open[k] ? "rotate(180deg)" : "none", transition: "transform .2s" }} />
                      </button>
                      {open[k] && (
                        <div className="scen-body">
                          <p style={{ margin: 0 }}>{s.narrative}</p>
                          {s.timeline.length > 0 && (
                            <ol className="timeline-steps">
                              {s.timeline.map((t, ti) => <li key={ti}><b>{t.when}</b>{t.event}</li>)}
                            </ol>
                          )}
                          <OutcomeBars outcome={s.outcome} />
                          {s.signals.length > 0 && (
                            <div>
                              <span className="faint xs">Señales de que vas hacia aquí</span>
                              <ul className="list-plain small" style={{ marginTop: 6 }}>{s.signals.map((x, xi) => <li key={xi}>{x}</li>)}</ul>
                            </div>
                          )}
                          <div className="row">
                            <button className="btn btn-sm" onClick={() => setDeep({ path: p, scen: s })}>Profundizar desde aquí</button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className="grid-2">
                {p.your_traps.length > 0 && (
                  <div>
                    <span className="small" style={{ color: "var(--neg)" }}>Tus trampas en este camino</span>
                    <ul className="list-plain small" style={{ marginTop: 8 }}>{p.your_traps.map((t, i) => <li key={i}>{t}</li>)}</ul>
                  </div>
                )}
                {p.risks.length > 0 && (
                  <div>
                    <span className="small muted">Riesgos</span>
                    <ul className="list-plain small" style={{ marginTop: 8 }}>{p.risks.map((t, i) => <li key={i}>{t}</li>)}</ul>
                  </div>
                )}
              </div>
            </article>
          );
        })}
      </section>

      <section className="grid-2">
        <div className="plate stack">
          <h2>La recomendación</h2>
          <p><b style={{ color: "var(--brass)" }}>{r.recommendation.path_name}.</b> {r.recommendation.why}</p>
          {r.recommendation.conditions && <p className="small muted">Cambiaría si: {r.recommendation.conditions}</p>}
          {r.recommendation.first_steps.length > 0 && (
            <ol className="timeline-steps">
              {r.recommendation.first_steps.map((s, i) => (
                <li key={i} className="row-between" style={{ alignItems: "flex-start" }}>
                  <span className="small">{s}</span>
                  <button className="btn btn-sm btn-ghost" onClick={() => addMission(s, `De la simulación: ${r.title}`)} aria-label="Convertir en misión"><Plus size={14} /> Misión</button>
                </li>
              ))}
            </ol>
          )}
        </div>
        <div className="stack">
          {r.blind_spot_warning && (
            <div className="banner banner-warn">
              <AlertTriangle size={18} color="#E2BD74" />
              <div><b>Lo que probablemente no estás viendo.</b> {r.blind_spot_warning}</div>
            </div>
          )}
          {r.questions_to_reflect.length > 0 && (
            <div className="plate plate-tight">
              <h3 style={{ marginBottom: 8 }}>Para pensarlo</h3>
              <ul className="list-plain small">{r.questions_to_reflect.map((q, i) => <li key={i}>{q}</li>)}</ul>
            </div>
          )}
          {r.assumptions.length > 0 && (
            <div className="plate plate-tight">
              <h3 style={{ marginBottom: 8 }}>Supuestos del oráculo</h3>
              <ul className="list-plain small muted">{r.assumptions.map((q, i) => <li key={i}>{q}</li>)}</ul>
            </div>
          )}
        </div>
      </section>

      {sc.children?.length > 0 && (
        <section className="engraved stack-sm">
          <h2>Profundizaciones</h2>
          {sc.children.map((c) => (
            <Link key={c.id} className="history-item" to={`/simulador/${c.id}`}><b>{c.title}</b><span className="faint xs">{fmtDate(c.created_at)}</span></Link>
          ))}
        </section>
      )}

      <div className="row">
        <button className="btn btn-sm btn-danger" onClick={del}><Trash2 size={14} /> Borrar simulación</button>
      </div>

      {deep && (
        <DeepenModal sc={sc} deep={deep} job={job} onClose={() => setDeep(null)} onDone={(nid) => navigate(`/simulador/${nid}`)} />
      )}
    </div>
  );
}

function DeepenModal({ sc, deep, job, onClose, onDone }) {
  const [q, setQ] = useState("¿Qué pasaría después? ¿Cómo debería reaccionar?");
  const toast = useToast();
  const go = async () => {
    try {
      const r = await api.post("/api/scenarios", {
        situation: `Supón que he elegido «${deep.path.name}» y ha ocurrido el escenario «${deep.scen.title}»: ${deep.scen.narrative}\n\n${q}`,
        horizon: sc.horizon, parent_id: sc.id, options: [],
        context: `${deep.path.name} → ${deep.scen.title}`,
      });
      await job.run(r.job_id);
      onDone(r.scenario.id);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  return (
    <Modal title="Profundizar en este futuro" onClose={job.running ? undefined : onClose}>
      <div className="stack">
        <p className="small muted" style={{ margin: 0 }}>Partimos de <b>{deep.scen.title}</b> en el camino <b>{deep.path.name}</b>. ¿Qué quieres explorar?</p>
        <textarea className="textarea" value={q} onChange={(e) => setQ(e.target.value)} style={{ minHeight: 100 }} />
        {job.running ? <Spinner label={job.progress} /> : (
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <button className="btn" onClick={onClose}>Cancelar</button>
            <button className="btn btn-primary" onClick={go}>Simular</button>
          </div>
        )}
      </div>
    </Modal>
  );
}

function OutcomeBars({ outcome }) {
  return (
    <div style={{ display: "grid", gap: 6, maxWidth: 420 }}>
      {Object.entries(OUT_LABEL).map(([k, label]) => {
        const v = outcome[k] ?? 0;
        return (
          <div key={k} style={{ display: "grid", gridTemplateColumns: "92px 1fr 28px", gap: 10, alignItems: "center" }}>
            <span className="xs muted">{label}</span>
            <div style={{ position: "relative", height: 10, background: "var(--line-soft)", borderRadius: 4 }}>
              <div style={{ position: "absolute", left: "50%", top: -3, bottom: -3, width: 1, background: "var(--line)" }} />
              <div style={{
                position: "absolute", top: 0, bottom: 0, background: v >= 0 ? POS : NEG,
                left: v >= 0 ? "50%" : `${50 + v * 10}%`, width: `${Math.abs(v) * 10}%`,
                borderRadius: v >= 0 ? "0 4px 4px 0" : "4px 0 0 4px",
              }} />
            </div>
            <span className="xs" style={{ textAlign: "right", fontWeight: 600 }}>{v > 0 ? `+${v}` : v}</span>
          </div>
        );
      })}
    </div>
  );
}

function FutureTree({ result, recName, onPick }) {
  const { show, hide, node } = useTooltip();
  const paths = result.paths;
  const leaves = paths.reduce((t, p) => t + p.scenarios.length, 0);
  const W = 780;
  const rowH = 30;
  const H = Math.max(200, leaves * rowH + 30);
  const rootX = 40;
  const pathX = 300;
  const leafX = 600;
  let li = 0;
  const layout = paths.map((p) => {
    const ys = p.scenarios.map(() => 20 + (li++ + 0.5) * rowH);
    return { p, ys, y: (ys[0] + ys[ys.length - 1]) / 2 };
  });
  const rootY = H / 2;
  return (
    <div className="chart" style={{ overflowX: "auto" }}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ minWidth: 560, maxWidth: W, margin: "0 auto" }} role="img" aria-label="Árbol de caminos y escenarios">
        <circle cx={rootX} cy={rootY} r="10" fill="#e2bd74" />
        <text x={rootX} y={rootY + 26} textAnchor="middle" fill="#aaa4cd" fontSize="12">Hoy</text>
        {layout.map(({ p, ys, y }, pi) => {
          const rec = p.name.trim().toLowerCase() === recName;
          return (
            <g key={pi}>
              <path d={`M${rootX + 10},${rootY} C${rootX + 130},${rootY} ${pathX - 130},${y} ${pathX - 10},${y}`} fill="none" stroke={rec ? "#bf954d" : "#4a4570"} strokeWidth={rec ? 2.5 : 1.5} />
              {p.scenarios.map((s, si) => {
                const r = 4 + Math.sqrt(s.probability) * 1.3;
                return (
                  <g key={si} style={{ cursor: "pointer" }} onClick={() => onPick(pi, si)}
                    onMouseMove={(e) => show(e, <><b>{s.title}</b>{KIND_LABEL[s.kind]}, {s.probability}%</>)} onMouseLeave={hide}>
                    <path d={`M${pathX + 10},${y} C${pathX + 120},${y} ${leafX - 120},${ys[si]} ${leafX - r},${ys[si]}`} fill="none" stroke="#383263" strokeWidth={1 + s.probability / 25} />
                    <circle cx={leafX} cy={ys[si]} r={r} fill={KIND_COLORS[s.kind]} stroke="#1e1a3a" strokeWidth="2" />
                    <text x={leafX + 22} y={ys[si]} dy="0.35em" fill="#aaa4cd" fontSize="12">{s.title.length > 26 ? s.title.slice(0, 25) + "…" : s.title}</text>
                    <rect x={pathX + 10} y={ys[si] - rowH / 2} width={W - pathX - 10} height={rowH} fill="transparent" />
                  </g>
                );
              })}
              <circle cx={pathX} cy={y} r={rec ? 11 : 8} fill="#282349" stroke={rec ? "#e2bd74" : "#7d77a7"} strokeWidth="2" />
              <text x={pathX} y={y - 18} textAnchor="middle" fill="#efe8d8" fontSize="13">{p.name.length > 30 ? p.name.slice(0, 29) + "…" : p.name}</text>
              <text x={pathX} y={y + 26} textAnchor="middle" fill="#7d77a7" fontSize="11">valor {p.score}</text>
            </g>
          );
        })}
      </svg>
      {node}
    </div>
  );
}
