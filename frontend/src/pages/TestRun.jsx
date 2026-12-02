import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, Clock, Lock, Mic, Play, RotateCcw } from "lucide-react";
import { api } from "../api.js";
import Recorder from "../components/Recorder.jsx";
import { BartGame, DigitsGame, StroopGame } from "../components/games.jsx";
import { TestIcon } from "../components/testviz.jsx";
import { cx, fmtDate } from "../lib.js";
import { Spinner, useToast } from "../ui.jsx";

/* Convierte la definición en una secuencia de pantallas */
function buildScreens(def) {
  const out = [];
  def.sections.forEach((sec, si) => {
    const t = sec.type || "likert";
    if (sec.intro && t !== "game" && t !== "mpl" && t !== "allocate") out.push({ kind: "info", sec, si });
    if (t === "likert") sec.items.forEach((it) => out.push({ kind: "likert", it, sec, si }));
    else if (t === "mixed") sec.items.forEach((it) => out.push({ kind: it.type || "likert", it, sec, si }));
    else out.push({ kind: t, sec, si });
  });
  out.push({ kind: "end" });
  return out;
}

function answered(sc, A) {
  switch (sc.kind) {
    case "info": case "end": case "text": return true;
    case "mpl": return sc.sec.rows.every((r) => A[r.id]);
    case "allocate": {
      const v = A[sc.sec.key];
      return !!v && Object.values(v).reduce((a, b) => a + b, 0) === sc.sec.budget;
    }
    case "game": return Array.isArray(A[sc.sec.key]);
    default: return A[sc.it.id] !== undefined && A[sc.it.id] !== null && A[sc.it.id] !== "";
  }
}

const hash = (s) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

export default function TestRun() {
  const { iid } = useParams();
  const [info, setInfo] = useState(null);
  const [session, setSession] = useState(null);
  const [A, setA] = useState({});
  const [pos, setPos] = useState(0);
  const [priv, setPriv] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();
  const saveT = useRef(0);
  const screenStart = useRef(performance.now());
  const msRef = useRef(0);

  useEffect(() => {
    setInfo(null);
    setSession(null);
    api.get(`/api/pruebas/i/${iid}`).then(setInfo).catch((e) => toast(e.message, "error"));
  }, [iid, toast]);

  const def = info?.definition;
  const screens = useMemo(() => (def ? buildScreens(def) : []), [def]);

  const persist = useCallback((answers, sid) => {
    clearTimeout(saveT.current);
    saveT.current = setTimeout(() => {
      api.put(`/api/pruebas/s/${sid}`, { answers }).catch(() => {});
    }, 600);
  }, []);

  const start = async (fresh = false) => {
    try {
      const s = await api.post(`/api/pruebas/i/${iid}/start`, { private: priv, fresh });
      setSession(s);
      const a = s.answers || {};
      setA(a);
      msRef.current = a._ms || 0;
      const sc = buildScreens(def);
      const first = sc.findIndex((x) => x.kind !== "info" && x.kind !== "text" && !answered(x, a));
      const hasText = sc.some((x) => x.kind === "text");
      const resume = a._pos ?? (first >= 0 ? first : hasText ? 0 : sc.length - 1);
      setPos(fresh ? 0 : Math.max(0, Math.min(resume, sc.length - 1)));
      screenStart.current = performance.now();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const tick = () => {
    const now = performance.now();
    msRef.current += Math.min(60_000, now - screenStart.current);
    screenStart.current = now;
  };

  const goRef = useRef(() => {});
  const setAnswer = useCallback((id, value, { advance = false } = {}) => {
    setA((prev) => ({ ...prev, [id]: value }));
    if (advance) setTimeout(() => goRef.current(1), 170);
  }, []);

  // guardado automático
  useEffect(() => {
    if (session) persist({ ...A, _pos: pos, _ms: Math.round(msRef.current) }, session.id);
  }, [A, pos, session, persist]);

  const go = useCallback((d) => {
    tick();
    setPos((p) => Math.max(0, Math.min(screens.length - 1, p + d)));
  }, [screens.length]);
  goRef.current = go;

  const finish = async () => {
    clearTimeout(saveT.current);
    setFinishing(true);
    try {
      tick();
      await api.put(`/api/pruebas/s/${session.id}`, { answers: { ...A, _pos: pos, _ms: Math.round(msRef.current) } });
      const r = await api.post(`/api/pruebas/s/${session.id}/complete`);
      toast(`Prueba completada. +${r.xp_gained} XP`, "xp");
      navigate(`/pruebas/resultado/${r.session_id}`, { replace: true });
    } catch (e) {
      toast(e.message, "error");
      const first = screens.findIndex((x) => !answered(x, A));
      if (first >= 0) setPos(first);
    } finally {
      setFinishing(false);
    }
  };

  if (!info) return <div className="page"><Spinner label="Preparando la prueba…" /></div>;

  if (!session) {
    const prog = info.in_progress;
    return (
      <div className="page" style={{ maxWidth: 820 }}>
        <Link to="/pruebas" className="small"><ArrowLeft size={14} style={{ display: "inline", verticalAlign: -2 }} /> Todas las pruebas</Link>
        <header className="test-hero">
          <span className="test-hero-icon"><TestIcon name={def.icon} size={30} /></span>
          <div className="stack-sm">
            <h1>{def.name}</h1>
            <p className="headline" style={{ fontSize: "1.15rem", maxWidth: "52ch" }}>{def.tagline}</p>
          </div>
        </header>
        <div className="plate stack">
          <p style={{ margin: 0 }}>{def.description}</p>
          <div className="row small muted">
            <span className="row" style={{ gap: 6 }}><Clock size={15} /> unos {def.minutes} min</span>
            {def.n_items > 1 && <span>· {def.n_items} {def.open ? "preguntas" : "respuestas"}</span>}
            <span>· +{def.xp} XP</span>
          </div>
          {def.hypotheses && <p className="small faint" style={{ margin: 0 }}>Este experimento pone a prueba {def.hypotheses.length} hipótesis del oráculo sobre ti. Las verás en el resultado, para no influirte.</p>}
          <p className="xs faint" style={{ margin: 0 }}>Fuente: {def.source}</p>
          <hr className="divider" />
          <label className="switch">
            <input type="checkbox" checked={priv} onChange={(e) => setPriv(e.target.checked)} />
            <span className={cx(priv && "lock")}><Lock size={13} style={{ display: "inline", verticalAlign: -2 }} /> Solo para mí</span>
          </label>
          <p className="hint" style={{ margin: 0 }}>
            {priv ? "El resultado se guarda cifrado y nunca se envía a la IA: no contará para tu perfil."
              : "Se guarda cifrado en tu servidor. El resultado (y tus respuestas abiertas) se usan para construir tu perfil con la IA."}
          </p>
          <div className="row">
            {prog ? (
              <>
                <button className="btn btn-primary btn-lg" onClick={() => start(false)}><Play size={16} /> Continuar ({prog.answered}/{prog.total})</button>
                <button className="btn" onClick={() => start(true)}><RotateCcw size={15} /> Empezar de cero</button>
              </>
            ) : (
              <button className="btn btn-primary btn-lg" onClick={() => start(false)}><Play size={16} /> {info.history.length ? "Repetir la prueba" : "Empezar"}</button>
            )}
          </div>
        </div>
        {info.history.length > 0 && (
          <section className="stack-sm">
            <h3>Tus resultados anteriores</h3>
            {info.history.map((h) => (
              <Link key={h.id} to={`/pruebas/resultado/${h.id}`} className="history-item">
                <span className="xs faint">{fmtDate(h.completed_at)}{h.private ? " · solo para ti" : ""}</span>
                <b>{h.headline}</b>
              </Link>
            ))}
          </section>
        )}
      </div>
    );
  }

  const sc = screens[pos];
  const total = screens.length - 1;
  const canNext = answered(sc, A);
  const pct = Math.round((Math.min(pos, total) / total) * 100);
  const secTitle = sc.sec?.title;

  return (
    <div className="page test-run">
      <div className="run-top">
        <button className="btn btn-ghost btn-icon" aria-label="Salir" title="Salir (tu progreso se guarda)" onClick={() => navigate("/pruebas")}><ArrowLeft size={18} /></button>
        <div className="run-progress" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div style={{ width: `${pct}%` }} />
        </div>
        <span className="xs faint run-count">{Math.min(pos + 1, total)} / {total}</span>
      </div>
      <div className="run-meta">
        <span className="tag">{def.name}</span>
        {secTitle && def.sections.length > 1 && <span className="xs faint">{secTitle}</span>}
        {session.private && <span className="tag lock"><Lock size={11} /> Solo para ti</span>}
      </div>

      <Screen key={pos} sc={sc} def={def} A={A} setAnswer={setAnswer} go={go} canNext={canNext} finish={finish} finishing={finishing} screens={screens} />

      {sc.kind !== "end" && sc.kind !== "game" && (
        <div className="run-nav">
          <button className="btn btn-ghost" onClick={() => go(-1)} disabled={pos === 0}><ArrowLeft size={16} /> Atrás</button>
          {!["likert", "choice", "pair"].includes(sc.kind) || A[sc.it?.id] !== undefined ? (
            <NextButton sc={sc} A={A} setAnswer={setAnswer} go={go} canNext={canNext} />
          ) : <span />}
        </div>
      )}
    </div>
  );
}

function NextButton({ sc, A, go, canNext }) {
  const optional = sc.kind === "text" && !A[sc.it.id];
  return (
    <button className={cx("btn", optional ? "" : "btn-primary")} onClick={() => go(1)} disabled={!canNext}>
      {sc.kind === "info" ? "Empezar" : optional ? "Saltar" : "Siguiente"} <ArrowRight size={16} />
    </button>
  );
}

function Screen({ sc, def, A, setAnswer, go, canNext, finish, finishing, screens }) {
  // teclado: números para elegir, Intro para seguir, flecha izquierda para volver
  useEffect(() => {
    const onKey = (e) => {
      if (["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      if (sc.kind === "likert" || sc.kind === "choice") {
        const opts = sc.kind === "likert" ? def.scales[sc.sec.scale] : sc.it.options.map((o) => [o.value, o.text]);
        const n = Number(e.key);
        if (n >= 1 && n <= opts.length) setAnswer(sc.it.id, opts[n - 1][0], { advance: true });
      }
      if (e.key === "Enter" && canNext && sc.kind !== "end" && sc.kind !== "game") go(1);
      if (e.key === "ArrowLeft" && sc.kind !== "pair" && sc.kind !== "game") go(-1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sc, def, setAnswer, go, canNext]);

  switch (sc.kind) {
    case "info": return <InfoScreen sc={sc} def={def} />;
    case "likert": return <LikertScreen sc={sc} def={def} A={A} setAnswer={setAnswer} />;
    case "choice": return <ChoiceScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "number": return <NumberScreen sc={sc} A={A} setAnswer={setAnswer} go={go} />;
    case "text": return <TextScreen sc={sc} A={A} setAnswer={setAnswer} go={go} />;
    case "slider": return <SliderScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "dual": return <DualScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "pair": return <PairScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "mpl": return <MplScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "allocate": return <AllocateScreen sc={sc} A={A} setAnswer={setAnswer} />;
    case "game": return <GameScreen sc={sc} A={A} setAnswer={setAnswer} go={go} />;
    case "end": return <EndScreen def={def} A={A} finish={finish} finishing={finishing} screens={screens} />;
    default: return null;
  }
}

function InfoScreen({ sc, def }) {
  const scale = sc.sec.scale && def.scales[sc.sec.scale];
  return (
    <div className="test-card">
      <h2>{sc.sec.title}</h2>
      <p className="prose" style={{ fontSize: "1.0625rem" }}>{sc.sec.intro}</p>
      {scale && (sc.sec.type || "likert") === "likert" && (
        <p className="small faint" style={{ margin: 0 }}>Responderás de «{scale[0][1]}» a «{scale[scale.length - 1][1]}». Puedes usar las teclas 1 a {scale.length}.</p>
      )}
    </div>
  );
}

function LikertScreen({ sc, def, A, setAnswer }) {
  const scale = def.scales[sc.sec.scale || "agree7"];
  const v = A[sc.it.id];
  return (
    <div className="test-card">
      <p className="test-statement">{sc.it.text}</p>
      <div className={cx("likert", scale.length >= 6 && "likert-wide")}>
        {scale.map(([val, label], k) => (
          <button key={val} aria-pressed={v === val} onClick={() => setAnswer(sc.it.id, val, { advance: true })}>
            <kbd>{k + 1}</kbd><span>{label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function ChoiceScreen({ sc, A, setAnswer }) {
  const v = A[sc.it.id];
  return (
    <div className="test-card">
      <p className="test-statement">{sc.it.text}</p>
      <div className="choices">
        {sc.it.options.map((o, k) => (
          <button key={String(o.value)} aria-pressed={v === o.value} onClick={() => setAnswer(sc.it.id, o.value, { advance: true })}>
            <kbd>{k + 1}</kbd><span>{o.text}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function NumberScreen({ sc, A, setAnswer, go }) {
  const [v, setV] = useState(A[sc.it.id] ?? "");
  const commit = (val) => {
    const n = Number(String(val).replace(",", "."));
    if (String(val).trim() === "" || Number.isNaN(n)) setAnswer(sc.it.id, null);
    else setAnswer(sc.it.id, n);
  };
  return (
    <div className="test-card">
      <p className="test-statement">{sc.it.text}</p>
      <form className="row" onSubmit={(e) => { e.preventDefault(); commit(v); if (String(v).trim()) setTimeout(() => go(1), 50); }}>
        <input className="input" style={{ maxWidth: 200, fontSize: "1.4rem" }} inputMode="decimal" autoFocus value={v}
          onChange={(e) => { setV(e.target.value); commit(e.target.value); }} aria-label="Tu respuesta" />
        {sc.it.unit && <span className="muted">{sc.it.unit}</span>}
      </form>
    </div>
  );
}

function TextScreen({ sc, A, setAnswer, go }) {
  const v = A[sc.it.id] || "";
  const [rec, setRec] = useState(false);
  const words = (v.match(/\S+/g) || []).length;
  if (sc.it.short) {
    return (
      <div className="test-card">
        <p className="test-statement">{sc.it.text}</p>
        <input className="input" style={{ fontSize: "1.15rem" }} autoFocus value={v} maxLength={600}
          onChange={(e) => setAnswer(sc.it.id, e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); go(1); } }}
          placeholder="Lo primero que se te ocurra…" aria-label="Tu respuesta" />
        <p className="hint" style={{ margin: 0 }}>Intro para seguir. Si no te sale nada, salta.</p>
      </div>
    );
  }
  return (
    <div className="test-card">
      <p className="test-statement">{sc.it.text}</p>
      {rec && <Recorder hint="Cuéntalo en voz alta; al terminar podrás corregir la transcripción." onTranscript={(t) => { setAnswer(sc.it.id, (v ? v.trimEnd() + "\n\n" : "") + t); setRec(false); }} />}
      <textarea className="textarea textarea-journal" autoFocus={!rec} value={v} onChange={(e) => setAnswer(sc.it.id, e.target.value)}
        placeholder="Cuenta la escena: dónde, con quién, qué pasó, qué sentiste…" aria-label="Tu respuesta" />
      <div className="row-between">
        <span className="hint">{words} {words === 1 ? "palabra" : "palabras"} · opcional</span>
        {!rec && <button className="btn btn-sm btn-ghost" onClick={() => setRec(true)}><Mic size={14} /> Dictar</button>}
      </div>
    </div>
  );
}

function SliderScreen({ sc, A, setAnswer }) {
  const it = sc.it;
  const v = A[it.id];
  const val = v ?? Math.round(((it.min ?? 0) + (it.max ?? 100)) / 2 / (it.step || 1)) * (it.step || 1);
  useEffect(() => { if (v === undefined) setAnswer(it.id, val); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const marks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(((it.min ?? 0) + f * ((it.max ?? 100) - (it.min ?? 0))) / (it.step || 1)) * (it.step || 1));
  return (
    <div className="test-card">
      <p className="test-statement" style={{ fontSize: "var(--t-lg)" }}>{it.text}</p>
      <div className="slider-value">{val} {it.unit}</div>
      <input type="range" className="range" min={it.min ?? 0} max={it.max ?? 100} step={it.step || 1} value={val}
        onChange={(e) => setAnswer(it.id, Number(e.target.value))} aria-label={it.text} />
      <div className="chips" style={{ justifyContent: "center" }}>
        {marks.map((m) => <button key={m} className={cx("chip", val === m && "on")} onClick={() => setAnswer(it.id, m)}>{m} {it.unit}</button>)}
      </div>
    </div>
  );
}

function DualScreen({ sc, A, setAnswer }) {
  const it = sc.it;
  const v = A[it.id] || { sat: 5, imp: 5 };
  useEffect(() => { if (!A[it.id]) setAnswer(it.id, v); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const set = (k, n) => setAnswer(it.id, { ...v, [k]: n });
  return (
    <div className="test-card">
      <p className="test-statement">{it.text}</p>
      {[["sat", "¿Cómo de satisfecho estás hoy?", "Nada", "Totalmente"], ["imp", "¿Cuánto te importa de verdad?", "Nada", "Muchísimo"]].map(([k, label, lo, hi]) => (
        <div key={k} className="stack-sm">
          <div className="row-between"><span className="muted">{label}</span><b className="dual-num">{v[k]}</b></div>
          <input type="range" className="range" min={0} max={10} step={1} value={v[k]} onChange={(e) => set(k, Number(e.target.value))} aria-label={label} />
          <div className="row-between xs faint"><span>0 · {lo}</span><span>{hi} · 10</span></div>
        </div>
      ))}
    </div>
  );
}

function PairScreen({ sc, A, setAnswer }) {
  const it = sc.it;
  const t0 = useRef(performance.now());
  const swap = hash(it.id) % 2 === 1;
  const left = swap ? "b" : "a";
  const right = swap ? "a" : "b";
  const pick = useCallback((c) => setAnswer(it.id, { c, rt: Math.round(performance.now() - t0.current) }, { advance: true }), [it.id, setAnswer]);
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "ArrowLeft" || e.key === "1") pick(left);
      if (e.key === "ArrowRight" || e.key === "2") pick(right);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pick, left, right]);
  const chosen = A[it.id]?.c;
  return (
    <div className="duel">
      <button className={cx("duel-opt", chosen === left && "on")} onClick={() => pick(left)}>{it[left]}<kbd>←</kbd></button>
      <span className="duel-or">o</span>
      <button className={cx("duel-opt", chosen === right && "on")} onClick={() => pick(right)}>{it[right]}<kbd>→</kbd></button>
    </div>
  );
}

function MplScreen({ sc, A, setAnswer }) {
  const { sec } = sc;
  return (
    <div className="test-card">
      <h2>{sec.title}</h2>
      <p className="muted" style={{ margin: 0 }}>{sec.intro}</p>
      <div className="mpl">
        {sec.rows.map((r, k) => (
          <div key={r.id} className="mpl-row">
            <span className="mpl-n">{k + 1}</span>
            {["a", "b"].map((side) => (
              <button key={side} aria-pressed={A[r.id] === side} onClick={() => setAnswer(r.id, side)}>
                <span className="xs faint">{sec.labels?.[side] || side.toUpperCase()}</span>
                <span>{r[side]}</span>
              </button>
            ))}
          </div>
        ))}
      </div>
      <p className="hint" style={{ margin: 0 }}>{sec.rows.filter((r) => A[r.id]).length} de {sec.rows.length} filas respondidas</p>
    </div>
  );
}

function AllocateScreen({ sc, A, setAnswer }) {
  const { sec } = sc;
  const step = sec.step || 5;
  const v = A[sec.key] || Object.fromEntries(sec.lots.map((l) => [l.id, 0]));
  const used = Object.values(v).reduce((a, b) => a + b, 0);
  const left = sec.budget - used;
  const set = (id, d) => {
    const n = Math.max(0, Math.min((v[id] || 0) + d, (v[id] || 0) + Math.max(0, left)));
    setAnswer(sec.key, { ...v, [id]: d < 0 ? Math.max(0, (v[id] || 0) + d) : n });
  };
  return (
    <div className="test-card">
      <h2>{sec.title}</h2>
      <p className="muted" style={{ margin: 0 }}>{sec.intro}</p>
      <div className={cx("budget", left === 0 && "done")}>{left === 0 ? "Has repartido todas las monedas" : `Te quedan ${left} monedas`}</div>
      <div className="lots">
        {sec.lots.map((l) => (
          <div key={l.id} className="lot">
            <span className="lot-text">{l.text}</span>
            <div className="lot-ctrl">
              <button className="btn btn-icon btn-sm" onClick={() => set(l.id, -step)} disabled={!v[l.id]} aria-label={`Quitar ${step} a ${l.text}`}>−</button>
              <b>{v[l.id] || 0}</b>
              <button className="btn btn-icon btn-sm" onClick={() => set(l.id, step)} disabled={left <= 0} aria-label={`Añadir ${step} a ${l.text}`}>+</button>
            </div>
            <div className="lot-bar"><div style={{ width: `${v[l.id] || 0}%` }} /></div>
          </div>
        ))}
      </div>
    </div>
  );
}

function GameScreen({ sc, A, setAnswer, go }) {
  const { sec } = sc;
  const done = Array.isArray(A[sec.key]);
  const onDone = useCallback((trials) => { setAnswer(sec.key, trials); setTimeout(() => go(1), 400); }, [sec.key, setAnswer, go]);
  const G = { bart: BartGame, stroop: StroopGame, digits: DigitsGame }[sec.game];
  return (
    <div className="test-card">
      <h2>{sec.title}</h2>
      {done ? (
        <div className="stack">
          <p className="muted">Ya has jugado esta parte.</p>
          <div className="row">
            <button className="btn btn-primary" onClick={() => go(1)}>Seguir <ArrowRight size={16} /></button>
            <button className="btn" onClick={() => setAnswer(sec.key, null)}><RotateCcw size={15} /> Volver a jugar</button>
          </div>
        </div>
      ) : <G params={sec.params} intro={sec.intro} onDone={onDone} />}
    </div>
  );
}

function EndScreen({ def, A, finish, finishing, screens }) {
  const missing = screens.filter((x) => x.kind !== "info" && x.kind !== "end" && x.kind !== "text" && !answered(x, A)).length;
  const texts = screens.filter((x) => x.kind === "text" && A[x.it.id]).length;
  const need = def.min_answered || 0;
  return (
    <div className="test-card" style={{ textAlign: "center", justifyItems: "center" }}>
      <TestIcon name={def.icon} size={40} />
      <h2>{missing ? "Casi está" : "¡Hecho!"}</h2>
      <p className="muted" style={{ maxWidth: "46ch" }}>
        {missing ? `Te quedan ${missing} respuestas por completar. Vuelve atrás para terminarlas.`
          : need && texts < need ? `Responde al menos ${need} para terminar (llevas ${texts}).`
            : "Pulsa para ver tu resultado. Se calcula al momento en tu servidor."}
      </p>
      <button className="btn btn-primary btn-lg" onClick={finish} disabled={finishing || !!missing || (need && texts < need)}>
        {finishing ? "Calculando…" : "Ver mi resultado"}
      </button>
    </div>
  );
}
