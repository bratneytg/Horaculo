import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, Eye, FlaskConical, RefreshCw, Swords } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { Balance, Constellation, Evolution, LifeRose, Radar, ScoreBars } from "../components/charts.jsx";
import { TestIcon } from "../components/testviz.jsx";
import { CATEGORIES, MID, NEG, POS, fmtDate } from "../lib.js";
import { DemoBadge, Empty, Spinner, useJobRunner, useToast } from "../ui.jsx";

const ATTACH = { seguro: "Seguro", ansioso: "Ansioso", evitativo: "Evitativo", desorganizado: "Desorganizado", indeterminado: "Sin determinar" };
const FREQ = { rara: "Rara vez", ocasional: "A veces", frecuente: "A menudo", cronica: "Casi siempre" };
const LIVED = { vivido: "Lo vives", declarado: "Solo lo dices", ambos: "Lo dices y lo vives" };
const SKILL_CAT = { tecnica: "Técnica", social: "Social", creativa: "Creativa", fisica: "Física", cognitiva: "Cognitiva", emocional: "Emocional" };

export default function Profile() {
  const { ai } = useApp();
  const [data, setData] = useState(null);
  const [history, setHistory] = useState([]);
  const [ficha, setFicha] = useState([]);
  const toast = useToast();
  const job = useJobRunner();

  const load = useCallback(async () => {
    const [p, h, f] = await Promise.all([api.get("/api/profile"), api.get("/api/profile/history"), api.get("/api/pruebas/ficha").catch(() => ({ items: [] }))]);
    setData(p);
    setHistory(h);
    setFicha(f.items);
    return p;
  }, []);

  useEffect(() => {
    load()
      .then((p) => p.running_job && job.run(p.running_job).then(load).catch((e) => toast(e.message, "error")))
      .catch((e) => toast(e.message, "error"));
  }, [load]); // eslint-disable-line react-hooks/exhaustive-deps

  const regenerate = async () => {
    try {
      const r = await api.post("/api/profile/generate");
      await job.run(r.job_id);
      toast("Perfil actualizado. Las recomendaciones nuevas están en Misiones.", "xp");
      await load();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  if (!data) return <div className="page"><Spinner label="Descifrando tu perfil…" /></div>;

  if (job.running) {
    return (
      <div className="page">
        <div className="empty" style={{ padding: "96px 20px" }}>
          <div className="spinner" style={{ width: 56, height: 56, borderWidth: 3 }} />
          <h2>El oráculo está leyendo toda tu historia</h2>
          <p>{job.progress}</p>
          <p className="small faint" style={{ maxWidth: "50ch" }}>Puedes salir de esta pantalla: el trabajo sigue en tu servidor y te avisará al terminar.</p>
        </div>
      </div>
    );
  }

  const p = data.profile;
  if (!p) {
    return (
      <div className="page">
        <Empty
          title="Todavía no hay perfil"
          action={
            <div className="row">
              <Link className="btn" to="/escribir">Escribir más</Link>
              <Link className="btn" to="/pruebas">Hacer pruebas</Link>
              <button className="btn btn-primary" onClick={regenerate} disabled={!ai?.enabled}>Consultar al oráculo</button>
            </div>
          }
        >
          Necesitas al menos 3 relatos o pruebas que no sean privados. Con 15 o 20 relatos repartidos entre varias áreas y unas cuantas pruebas, el retrato empieza a ser fiable.
        </Empty>
      </div>
    );
  }

  const meta = data.meta;
  const prev = history.length > 1 ? history[history.length - 2].big_five : null;
  const b5test = ficha.find((f) => f.instrument === "bigfive")?.data;
  const measured = b5test ? Object.fromEntries(b5test.domains.map((d) => [d.key, d.pct])) : null;
  const apegoTest = ficha.find((f) => f.instrument === "apego");

  return (
    <div className="page">
      {/* Cabecera: arquetipo */}
      <header className="archetype">
        <svg width="132" height="132" viewBox="0 0 132 132" aria-hidden="true">
          <circle cx="66" cy="66" r="60" fill="none" stroke="#383263" />
          <circle cx="66" cy="66" r="46" fill="none" stroke="#bf954d" strokeWidth="1.5" />
          {Array.from({ length: 24 }).map((_, i) => {
            const a = (i * 15 * Math.PI) / 180;
            const r0 = i % 6 === 0 ? 50 : 55;
            return <line key={i} x1={66 + Math.cos(a) * r0} y1={66 + Math.sin(a) * r0} x2={66 + Math.cos(a) * 60} y2={66 + Math.sin(a) * 60} stroke={i % 6 === 0 ? "#e2bd74" : "#4a4570"} />;
          })}
          <text x="66" y="66" dy="0.36em" textAnchor="middle" fontFamily="Marcellus, serif" fontSize="40" fill="#efe8d8">{(p.archetype.name || "?").trim()[0]}</text>
        </svg>
        <div className="stack-sm">
          <div className="row">
            <span className="muted small">Tu arquetipo</span>
            {p._mock && <DemoBadge />}
          </div>
          <h1 className="archetype-name">{p.archetype.name}</h1>
          <p className="muted" style={{ maxWidth: "60ch", margin: 0 }}>{p.archetype.description}</p>
        </div>
      </header>

      <p className="headline">{p.headline}</p>

      <div className="row-between">
        <span className="muted small">
          Perfil del {fmtDate(meta.created_at)} con {meta.entry_count} relatos. Confianza global: {p.confidence_overall}.
          {meta.new_entries_since > 0 && ` Hay ${meta.new_entries_since} relatos nuevos desde entonces.`}
        </span>
        <button className="btn" onClick={regenerate} disabled={!ai?.enabled}>
          <RefreshCw size={15} /> Volver a consultar
        </button>
      </div>

      {p.risk_note && (
        <div className="banner banner-risk">
          <AlertTriangle size={18} color="#E5625E" />
          <div><b>Esto importa más que el resto.</b> {p.risk_note}</div>
        </div>
      )}

      <section className="plate">
        <h2 style={{ marginBottom: 12 }}>El retrato</h2>
        <div className="prose" style={{ fontSize: "1.0625rem", lineHeight: 1.75 }}>{p.summary}</div>
      </section>

      <section className="grid-2">
        <div className="plate">
          <div className="section-title">
            <div><h2>Los cinco grandes</h2><p>50 es la media de la población. Pasa el ratón por cada punto para ver la evidencia.</p></div>
          </div>
          <Radar data={p.big_five} previous={measured ? null : prev} measured={measured} />
        </div>
        <div className="plate">
          <div className="section-title">
            <div><h2>Dimensiones</h2><p>Lo que más pesa en tu caso concreto</p></div>
          </div>
          <ScoreBars items={p.dimensions.map((d) => ({ label: d.name, value: d.score, tip: <><b>{d.name}: {d.score}</b>{d.description}</> }))} />
        </div>
      </section>

      <section className="plate">
        <div className="section-title">
          <div><h2>La balanza</h2><p>Fortalezas y debilidades ordenadas por el impacto que tienen en tu vida</p></div>
        </div>
        <Balance strengths={p.strengths} weaknesses={p.weaknesses} />
        <div className="grid-2" style={{ marginTop: 20 }}>
          <ul className="list-plain small">
            {p.weaknesses.map((w, i) => (
              <li key={i}><b>{w.label}.</b> <span className="muted">{w.detail}</span>{w.cost && <> <span style={{ color: "var(--neg)" }}>Te cuesta:</span> <span className="muted">{w.cost}</span></>}</li>
            ))}
          </ul>
          <ul className="list-plain small">
            {p.strengths.map((s, i) => (
              <li key={i}><b>{s.label}.</b> <span className="muted">{s.detail}</span></li>
            ))}
          </ul>
        </div>
      </section>

      <section className="plate">
        <div className="section-title">
          <div><h2>Constelación</h2><p>Cómo se alimentan y se frenan entre sí las piezas de tu personalidad</p></div>
        </div>
        <Constellation profile={p} />
      </section>

      <section className="plate stack">
        <div className="section-title">
          <div><h2 className="row"><FlaskConical size={20} /> Lo que dicen las pruebas</h2><p>Cómo te ves en los cuestionarios y juegos frente a cómo te cuentas en tus relatos</p></div>
          <Link className="btn btn-sm" to="/pruebas">{ficha.length ? "Más pruebas" : "Hacer pruebas"}</Link>
        </div>
        {p.test_discrepancies?.length > 0 && (
          <div className="stack-sm">
            {p.test_discrepancies.map((t, i) => (
              <div key={i} className="mirror">
                <div><span>{t.test} dice</span>{t.measured}</div>
                <div><span>Tus relatos muestran</span>{t.observed}</div>
                <div className="interp">{t.reading}</div>
              </div>
            ))}
          </div>
        )}
        {ficha.length > 0 ? (
          <div className="ficha">
            {ficha.map((f) => (
              <Link key={f.instrument} to={`/pruebas/resultado/${f.id}`} className="ficha-card">
                <span className="row small" style={{ gap: 8 }}><TestIcon name={f.icon} size={16} /> {f.name}</span>
                <p className="small" style={{ margin: 0 }}>{f.headline}</p>
              </Link>
            ))}
          </div>
        ) : (
          <p className="muted small" style={{ margin: 0 }}>Aún no has hecho ninguna prueba. Con ellas el oráculo puede contrastar lo que cuentas con lo que mides.</p>
        )}
        {ficha.length > 0 && meta && ficha.some((f) => new Date(f.completed_at) > new Date(meta.created_at)) && (
          <p className="small brass" style={{ margin: 0 }}>Has hecho pruebas después de este perfil: vuelve a consultar al oráculo para que las tenga en cuenta.</p>
        )}
      </section>

      {p.patterns.length > 0 && (
        <section className="engraved stack">
          <h2>Patrones que se repiten</h2>
          {p.patterns.map((pt, i) => (
            <div key={i} className="stack-sm">
              <div className="row"><b>{pt.label}</b><span className="tag">{FREQ[pt.frequency]}</span></div>
              <div className="flow">
                <div><span>Cuando</span>{pt.trigger}</div>
                <ArrowRight size={18} />
                <div><span>Tú</span>{pt.behavior}</div>
                <ArrowRight size={18} />
                <div><span>Y entonces</span>{pt.consequence}</div>
              </div>
            </div>
          ))}
        </section>
      )}

      {(p.contradictions.length > 0 || p.blind_spots.length > 0) && (
        <section className="grid-2">
          <div className="stack">
            <h2>El espejo</h2>
            <p className="muted small" style={{ margin: 0 }}>Lo que dices de ti frente a lo que muestran tus actos</p>
            {p.contradictions.map((c, i) => (
              <div key={i} className="mirror">
                <div><span>Dices</span>{c.said}</div>
                <div><span>Haces</span>{c.did}</div>
                <div className="interp">{c.interpretation}</div>
              </div>
            ))}
          </div>
          <div className="stack">
            <h2 className="row"><Eye size={20} /> Puntos ciegos</h2>
            <ul className="list-plain">
              {p.blind_spots.map((b, i) => (
                <li key={i}><b>{b.label}.</b> <span className="muted small">{b.detail}</span>{b.evidence && <div className="xs faint">Señal: {b.evidence}</div>}</li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <section className="grid-2">
        <div className="plate">
          <div className="section-title"><div><h2>Áreas de vida</h2><p>Cómo de sana está cada una ahora mismo</p></div></div>
          <LifeRose areas={p.life_areas} />
        </div>
        <div className="plate">
          <div className="section-title"><div><h2>Valores</h2><p>Importancia real, y si se notan en lo que haces</p></div></div>
          <ScoreBars
            labelWidth={190}
            items={[...p.values].sort((a, b) => b.weight - a.weight).map((v) => ({
              label: v.label, value: v.weight, color: v.lived === "declarado" ? NEG : v.lived === "vivido" ? POS : MID,
              tip: <><b>{v.label}</b>{LIVED[v.lived]}</>,
            }))}
          />
          <div className="legend">
            <span><i style={{ "--c": POS }} />Lo vives</span>
            <span><i style={{ "--c": MID }} />Lo dices y lo vives</span>
            <span><i style={{ "--c": NEG }} />Solo lo dices</span>
          </div>
        </div>
      </section>

      <section className="grid-3">
        <div className="plate stack-sm">
          <h3>Miedos</h3>
          <ul className="list-plain small">
            {p.fears.map((f, i) => <li key={i}><b>{f.label}.</b> <span className="muted">{f.how_it_shows}</span>{f.root && <div className="xs faint">Origen probable: {f.root}</div>}</li>)}
          </ul>
        </div>
        <div className="plate stack-sm">
          <h3>Cómo decides</h3>
          <p className="small">{p.decision_style.description}</p>
          <p className="small muted"><b>Bajo presión:</b> {p.decision_style.under_pressure}</p>
          {p.decision_style.typical_errors.length > 0 && (
            <ul className="list-plain small">{p.decision_style.typical_errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
          )}
        </div>
        <div className="plate stack-sm">
          <h3>Cómo te vinculas</h3>
          <div className="row"><span className="tag">Apego: {ATTACH[p.attachment_style.tendency]}</span><span className="tag">confianza {p.attachment_style.confidence}</span>
            {apegoTest && <Link className="tag tag-dot" style={{ textDecoration: "none" }} to={`/pruebas/resultado/${apegoTest.id}`}>Test: {{ seguro: "Seguro", preocupado: "Ansioso", evitativo: "Evitativo", temeroso: "Temeroso" }[apegoTest.data?.style] || "ver"}</Link>}</div>
          <p className="small muted">{p.attachment_style.detail}</p>
          <p className="small">{p.relationships_pattern}</p>
        </div>
      </section>

      <section className="grid-2">
        {p.skills.length > 0 && (
          <div className="plate">
            <div className="section-title"><div><h2>Capacidades</h2><p>Nivel estimado a partir de lo que cuentas</p></div></div>
            <ScoreBars items={[...p.skills].sort((a, b) => b.level - a.level).map((s) => ({ label: s.label, value: s.level, tip: <><b>{s.label}</b>{SKILL_CAT[s.category]}</> }))} />
          </div>
        )}
        <div className="plate stack-sm">
          <h2>Sesgos que te afectan</h2>
          <ul className="list-plain small">
            {p.cognitive_biases.map((b, i) => <li key={i}><b>{b.name}.</b> <span className="muted">{b.example}</span></li>)}
          </ul>
        </div>
      </section>

      <section className="grid-2">
        <div className="plate stack">
          <div className="row-between">
            <h2>Qué hacer ahora</h2>
            <Link className="btn btn-sm" to="/misiones"><Swords size={14} /> Ver misiones</Link>
          </div>
          {p.recommendations.map((r, i) => (
            <div key={i} className="stack-sm" style={{ paddingBottom: 12, borderBottom: "1px solid var(--line-soft)" }}>
              <div className="row"><b>{r.title}</b><span className="tag">{CATEGORIES[r.area]}</span><span className="tag">Prioridad {r.priority}</span></div>
              <span className="small muted">{r.why}</span>
              <span className="small">Primer paso: {r.first_step}</span>
            </div>
          ))}
        </div>
        <div className="plate stack">
          <h2>Lo que el oráculo aún no sabe</h2>
          <p className="small muted" style={{ margin: 0 }}>Responder a esto hará el próximo perfil más preciso.</p>
          {p.data_gaps.map((g, i) => (
            <div key={i} className="stack-sm" style={{ paddingBottom: 12, borderBottom: "1px solid var(--line-soft)" }}>
              <b>{g.topic}</b>
              <span className="small muted">{g.why_it_matters}</span>
              <span className="small" style={{ color: "var(--brass)" }}>{g.suggested_question}</span>
            </div>
          ))}
          <Link className="btn btn-sm" style={{ justifySelf: "start" }} to="/escribir?modo=relato">Escribir sobre esto</Link>
        </div>
      </section>

      {history.length > 1 && (
        <section className="plate">
          <div className="section-title"><div><h2>Evolución</h2><p>Cómo ha cambiado tu perfil entre consultas</p></div></div>
          <Evolution history={history} />
        </section>
      )}

      <p className="xs faint" style={{ maxWidth: "80ch" }}>
        Este perfil lo genera una IA a partir de lo que tú cuentas. Es una herramienta de reflexión, no un diagnóstico psicológico:
        si algo te preocupa de verdad, háblalo con un profesional.
      </p>
    </div>
  );
}
