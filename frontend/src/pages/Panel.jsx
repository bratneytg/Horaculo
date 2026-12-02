import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FlaskConical, Mic, PenLine, RefreshCw, SkipForward, Sparkles } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import Astrolabe from "../components/Astrolabe.jsx";
import { TestIcon } from "../components/testviz.jsx";
import { CATEGORIES, DEPTH, fmtDate, fmtNum, greeting } from "../lib.js";
import { Sigil, useJobs, useToast } from "../ui.jsx";

export default function Panel() {
  const { ai, about } = useApp();
  const [stats, setStats] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [qi, setQi] = useState(0);
  const [nextTest, setNextTest] = useState(null);
  const navigate = useNavigate();
  const toast = useToast();
  const { track } = useJobs();

  const load = useCallback(async () => {
    const [s, q, t] = await Promise.all([api.get("/api/stats"), api.get("/api/questions/next?limit=8"), api.get("/api/pruebas").catch(() => null)]);
    setStats(s);
    setQuestions(q.items);
    setQi(0);
    const rec = t?.recommended && t.items.find((i) => i.id === t.recommended);
    setNextTest(rec ? { ...rec, done: t.done_count, total: t.total } : null);
  }, []);
  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load, toast]);

  const q = questions[qi];
  const skip = async () => {
    if (!q) return;
    await api.post(`/api/questions/${q.id}/skip`).catch(() => {});
    setQuestions((qs) => qs.filter((x) => x.id !== q.id));
  };

  const consult = async () => {
    try {
      const r = await api.post("/api/profile/generate");
      track(r.job_id, (j) => j.status === "done" && (toast("Tu perfil está listo.", "xp"), load()));
      toast("El oráculo ha empezado a construir tu perfil. Tardará unos minutos.");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  if (!stats) return <div className="page"><div className="skeleton" style={{ minHeight: 480 }} /></div>;

  const lv = stats.level;
  const darkest = Object.entries(stats.by_category).filter(([c]) => c !== "otros").sort((a, b) => a[1] - b[1])[0]?.[0];

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{greeting(about?.name)}</h1>
          <p>
            {stats.entries === 0
              ? "Tu astrolabio está vacío. Cada relato que escribas o grabes ilumina una parte."
              : `Has contado ${fmtNum(stats.entries)} ${stats.entries === 1 ? "relato" : "relatos"} y ${fmtNum(stats.words)} palabras sobre ti.`}
          </p>
        </div>
        <div className="row">
          <Link className="btn" to="/escribir?modo=voz"><Mic size={16} /> Grabar</Link>
          <Link className="btn btn-primary" to="/escribir?modo=relato"><PenLine size={16} /> Escribir</Link>
        </div>
      </header>

      {ai && !ai.enabled && (
        <div className="banner banner-warn">
          <Sparkles size={18} color="#E2BD74" />
          <span>La IA está apagada: falta <code>ANTHROPIC_API_KEY</code> en el servidor. Puedes escribir, pero no habrá análisis ni simulaciones.</span>
        </div>
      )}

      <section className="hero">
        <div>
          <Astrolabe
            byCategory={stats.by_category}
            activity={stats.activity}
            level={lv}
            onSelect={(c) => navigate(`/escribir?modo=relato&cat=${c}`)}
          />
          {darkest && (
            <p className="muted small" style={{ textAlign: "center", marginTop: 4 }}>
              La aguja apunta a <Link to={`/escribir?modo=pregunta&cat=${darkest}`}>{CATEGORIES[darkest]}</Link>: es donde menos sabe el oráculo de ti.
            </p>
          )}
        </div>

        <div className="stack" style={{ gap: 24 }}>
          {q ? (
            <div className="question-card">
              <div className="row-between">
                <span className="muted small">Hoy el oráculo pregunta</span>
                <span className="row xs faint" style={{ gap: 8 }}>
                  <span className="tag">{CATEGORIES[q.category]}</span>
                  <span className="tag">{DEPTH[q.depth]}</span>
                </span>
              </div>
              {q.from_entry && (
                <p className="from-entry" style={{ margin: 0 }}>
                  Sobre tu relato <Link to={`/diario/${q.from_entry.id}`}>{q.from_entry.title}</Link>
                </p>
              )}
              <p className="question-text">{q.text}</p>
              <div className="row">
                <Link className="btn btn-primary" to={`/escribir?modo=pregunta&q=${q.id}`}><PenLine size={16} /> Responder</Link>
                <Link className="btn" to={`/escribir?modo=pregunta&q=${q.id}&voz=1`}><Mic size={16} /> Por voz</Link>
                <button className="btn btn-ghost btn-icon" title="Otra pregunta" aria-label="Otra pregunta" onClick={() => setQi((i) => (i + 1) % questions.length)}>
                  <RefreshCw size={16} />
                </button>
                <button className="btn btn-ghost btn-icon" title="Saltar esta pregunta" aria-label="Saltar esta pregunta" onClick={skip}>
                  <SkipForward size={16} />
                </button>
              </div>
            </div>
          ) : (
            <div className="question-card">
              <p className="question-text">Has respondido todas las preguntas pendientes.</p>
              <Link className="btn" to="/escribir?modo=pregunta">Fabricar preguntas nuevas</Link>
            </div>
          )}

          <div className="stat-line">
            <div className="stat"><b>{stats.streak}</b><span>{stats.streak === 1 ? "día de racha" : "días de racha"}</span></div>
            <div className="stat"><b>{stats.coverage}/{stats.coverage_total}</b><span>áreas exploradas</span></div>
            <div className="stat"><b>{stats.tests_done}</b><span>pruebas hechas</span></div>
            <div className="stat"><b>{stats.missions_done}</b><span>misiones cumplidas</span></div>
          </div>

          {nextTest && (
            <Link to={`/pruebas/${nextTest.id}`} className="next-test">
              <span className="test-icon"><TestIcon name={nextTest.icon} size={20} /></span>
              <span className="stack-sm" style={{ gap: 2 }}>
                <span className="xs muted row" style={{ gap: 6 }}><FlaskConical size={12} /> {nextTest.runs ? "Toca repetir" : "Prueba recomendada"} · {nextTest.minutes} min</span>
                <b>{nextTest.name}</b>
              </span>
            </Link>
          )}

          <div className="stack-sm">
            <div className="row-between small">
              <span>Nivel {lv.level}: {lv.name}</span>
              <span className="muted">{lv.next_threshold ? `${lv.next_threshold - lv.xp} XP para ${lv.next_name}` : "Nivel máximo"}</span>
            </div>
            <div className="xpbar" role="progressbar" aria-valuenow={Math.round(lv.progress * 100)} aria-valuemin={0} aria-valuemax={100}>
              <div style={{ width: `${lv.progress * 100}%` }} />
            </div>
          </div>
        </div>
      </section>

      <section className="grid-2">
        <div className="plate">
          <div className="section-title">
            <div>
              <h2>Tu reflejo actual</h2>
              <p>{stats.last_profile ? `Perfil del ${fmtDate(stats.last_profile.created_at)}` : "Aún no hay perfil."}</p>
            </div>
          </div>
          {stats.last_profile ? (
            <div className="stack">
              <p className="archetype-name" style={{ fontSize: "2rem" }}>{stats.last_profile.archetype?.name}</p>
              <p className="headline" style={{ fontSize: "1.1rem" }}>{stats.last_profile.headline}</p>
              <div className="row">
                <Link className="btn" to="/perfil">Ver perfil completo</Link>
                {stats.entries_since_profile >= 3 && (
                  <button className="btn btn-ghost" onClick={consult}>
                    Actualizar ({stats.entries_since_profile} relatos nuevos)
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className="stack">
              <p className="muted">
                Con 3 relatos o pruebas el oráculo puede hacer un primer retrato. Cuantos más hagas, más preciso y más incómodo será.
              </p>
              <button className="btn btn-primary" disabled={!stats.profile_ready || !ai?.enabled} onClick={consult}>
                Consultar al oráculo
              </button>
            </div>
          )}
        </div>

        <div className="plate">
          <div className="section-title">
            <div>
              <h2>Lo que va viendo</h2>
              <p>Observaciones de tus últimos relatos</p>
            </div>
          </div>
          {stats.recent_insights.length ? (
            <div className="chips">
              {stats.recent_insights.map((i, k) => (
                <Link key={k} to={`/diario/${i.entry_id}`} className={`tag tag-dot tag-${i.polarity === "positivo" ? "pos" : i.polarity === "negativo" ? "neg" : "neutro"}`} style={{ textDecoration: "none", fontSize: ".85rem", padding: "5px 12px" }}>
                  {i.label}
                </Link>
              ))}
            </div>
          ) : (
            <p className="muted">Escribe tu primer relato y aquí aparecerán las primeras señales.</p>
          )}
          <div className="legend" style={{ marginTop: 16 }}>
            <span><i style={{ "--c": "var(--pos)" }} />Juega a tu favor</span>
            <span><i style={{ "--c": "var(--neg)" }} />Juega en tu contra</span>
            <span><i style={{ "--c": "var(--faint)" }} />Neutro o ambivalente</span>
          </div>
        </div>
      </section>

      <section className="engraved">
        <div className="section-title">
          <h2>Logros</h2>
          <span className="muted small">{stats.achievements.filter((a) => a.unlocked).length} de {stats.achievements.length}</span>
        </div>
        <div className="achievements">
          {stats.achievements.map((a) => (
            <div key={a.key} className={"ach" + (a.unlocked ? " on" : "")} title={a.desc}>
              <Sigil size={28} on={a.unlocked} />
              <div>
                <b>{a.name}</b>
                {a.desc}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
