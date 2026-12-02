// Juegos de las pruebas: el globo (BART), colores traicioneros (Stroop) y memoria de dígitos.
// Cada juego devuelve sus datos en bruto con onDone(trials); el servidor recalcula los resultados.
import { useCallback, useEffect, useRef, useState } from "react";
import { Check, X } from "lucide-react";
import { prefersReducedMotion } from "../lib.js";

const euros = (cents) => (cents / 100).toLocaleString("es-ES", { style: "currency", currency: "EUR" });
const BALLOON_COLORS = ["#e76624", "#338ced", "#00a888", "#d28e05", "#e24d8b", "#9887ef"];

/* ---------------- El globo ---------------- */
export function BartGame({ params, intro, onDone }) {
  const { balloons, max_pumps: maxP, cents, breaks } = params;
  const [idx, setIdx] = useState(0);
  const [pumps, setPumps] = useState(0);
  const [bank, setBank] = useState(0);
  const [phase, setPhase] = useState("intro"); // intro | play | popped | cashed | done
  const trials = useRef([]);
  const busy = phase !== "play";

  const next = useCallback((exploded, p) => {
    trials.current.push({ pumps: p, exploded });
    setTimeout(() => {
      if (trials.current.length >= balloons) {
        setPhase("done");
        onDone(trials.current);
      } else {
        setIdx((i) => i + 1);
        setPumps(0);
        setPhase("play");
      }
    }, exploded ? 1100 : 800);
  }, [balloons, onDone]);

  const pump = useCallback(() => {
    if (busy) return;
    const p = pumps + 1;
    setPumps(p);
    if (p >= breaks[idx] || p >= maxP) {
      setPhase("popped");
      navigator.vibrate?.(60);
      next(true, p);
    }
  }, [busy, pumps, breaks, idx, maxP, next]);

  const cash = useCallback(() => {
    if (busy || pumps === 0) return;
    setBank((b) => b + pumps * cents);
    setPhase("cashed");
    next(false, pumps);
  }, [busy, pumps, cents, next]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.code === "Space") { e.preventDefault(); pump(); }
      if (e.key === "Enter") { e.preventDefault(); cash(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pump, cash]);

  if (phase === "intro") {
    return (
      <div className="game-intro stack">
        <p className="muted">{intro}</p>
        <p className="small faint">Teclado: barra espaciadora para inflar, Intro para cobrar.</p>
        <button className="btn btn-primary btn-lg" onClick={() => setPhase("play")}>Empezar con el primer globo</button>
      </div>
    );
  }

  const r = 34 + (pumps / maxP) * 120;
  const color = BALLOON_COLORS[idx % BALLOON_COLORS.length];
  return (
    <div className="bart">
      <div className="bart-stats">
        <div><span>Globo</span><b>{Math.min(idx + 1, balloons)} / {balloons}</b></div>
        <div><span>En este globo</span><b>{euros(pumps * cents)}</b></div>
        <div><span>Banco</span><b className="brass">{euros(bank)}</b></div>
      </div>
      <svg viewBox="0 0 360 380" className="bart-stage" aria-hidden="true">
        <line x1="180" y1={200 + r} x2="180" y2="372" stroke="#7d77a7" strokeWidth="1.5" />
        {phase === "popped" ? (
          <g className={prefersReducedMotion() ? "" : "pop"}>
            {Array.from({ length: 14 }).map((_, i) => {
              const a = (i / 14) * Math.PI * 2;
              return <path key={i} d={`M${180 + Math.cos(a) * 20},${200 + Math.sin(a) * 20} L${180 + Math.cos(a) * (r + 30)},${200 + Math.sin(a) * (r + 30)}`} stroke={color} strokeWidth="5" strokeLinecap="round" />;
            })}
            <text x="180" y="208" textAnchor="middle" fill="#efe8d8" fontSize="28" fontFamily="Marcellus, serif">¡Pum!</text>
          </g>
        ) : (
          <g className={phase === "cashed" ? "cashed" : ""}>
            <ellipse cx="180" cy="200" rx={r * 0.88} ry={r} fill={color} style={{ transition: "rx .12s, ry .12s" }} />
            <ellipse cx={180 - r * 0.35} cy={200 - r * 0.45} rx={r * 0.16} ry={r * 0.24} fill="#fff" opacity=".25" />
            <path d={`M${172},${200 + r} l8,10 l8,-10 z`} fill={color} />
            {phase === "cashed" && <text x="180" y="60" textAnchor="middle" fill="#e2bd74" fontSize="26" fontWeight="700">+{euros(pumps * cents)}</text>}
          </g>
        )}
      </svg>
      <div className="row" style={{ justifyContent: "center" }}>
        <button className="btn btn-primary btn-lg" onClick={pump} disabled={busy}>Inflar</button>
        <button className="btn btn-lg" onClick={cash} disabled={busy || pumps === 0}>Cobrar {pumps ? euros(pumps * cents) : ""}</button>
      </div>
      <p className="xs faint" style={{ textAlign: "center", margin: 0 }}>Barra espaciadora: inflar · Intro: cobrar</p>
    </div>
  );
}

/* ---------------- Colores traicioneros (Stroop) ---------------- */
function makeTrials(colors, n, practice) {
  const keys = colors.map((c) => c.key);
  const pick = (xs) => xs[Math.floor(Math.random() * xs.length)];
  const list = [];
  for (let i = 0; i < n; i++) {
    const ink = pick(keys);
    const congruent = i % 2 === 0;
    const word = congruent ? ink : pick(keys.filter((k) => k !== ink));
    list.push({ word, ink, practice });
  }
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [list[i], list[j]] = [list[j], list[i]];
  }
  return list;
}

export function StroopGame({ params, intro, onDone }) {
  const { colors, trials: N, practice: P } = params;
  const byKey = Object.fromEntries(colors.map((c) => [c.key, c]));
  const [phase, setPhase] = useState("intro"); // intro | practice | ready | run | done
  const [queue, setQueue] = useState([]);
  const [i, setI] = useState(0);
  const [show, setShow] = useState(false);
  const [fb, setFb] = useState(null);
  const shownAt = useRef(0);
  const log = useRef([]);
  const timer = useRef(0);

  const begin = (kind) => {
    setQueue(makeTrials(colors, kind === "practice" ? P : N, kind === "practice"));
    setI(0);
    setPhase(kind);
  };

  // mostrar estímulo tras una cruz de fijación
  useEffect(() => {
    if (phase !== "practice" && phase !== "run") return;
    setShow(false);
    setFb(null);
    const t = setTimeout(() => { setShow(true); shownAt.current = performance.now(); }, 450);
    timer.current = setTimeout(() => respond(null), 450 + 3000);
    return () => { clearTimeout(t); clearTimeout(timer.current); };
  }, [i, phase]); // eslint-disable-line react-hooks/exhaustive-deps

  const respond = useCallback((key) => {
    if (!show && key !== null) return;
    clearTimeout(timer.current);
    const t = queue[i];
    if (!t) return;
    const rt = key ? Math.round(performance.now() - shownAt.current) : null;
    log.current.push({ ...t, resp: key, rt });
    const ok = key === t.ink;
    setShow(false);
    if (phase === "practice" || !ok) setFb(ok ? "ok" : "ko");
    setTimeout(() => {
      if (i + 1 >= queue.length) {
        if (phase === "practice") setPhase("ready");
        else { setPhase("done"); onDone(log.current); }
      } else setI(i + 1);
    }, phase === "practice" || !ok ? 500 : 220);
  }, [show, queue, i, phase, onDone]);

  useEffect(() => {
    const onKey = (e) => {
      const n = Number(e.key);
      if (n >= 1 && n <= colors.length) respond(colors[n - 1].key);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [respond, colors]);

  if (phase === "intro" || phase === "ready") {
    return (
      <div className="game-intro stack">
        {phase === "intro" ? (
          <>
            <p className="muted">{intro}</p>
            <p className="muted">Ejemplo: si ves <b style={{ color: byKey.verde.hex }}>ROJO</b>, la respuesta es <b>verde</b>. También puedes usar las teclas 1 a 4.</p>
            <button className="btn btn-primary btn-lg" onClick={() => begin("practice")}>Practicar ({P})</button>
          </>
        ) : (
          <>
            <p className="muted">Bien. Ahora van {N} de verdad. Rápido, pero sin equivocarte.</p>
            <button className="btn btn-primary btn-lg" onClick={() => begin("run")}>Empezar</button>
          </>
        )}
      </div>
    );
  }
  const t = queue[i];
  return (
    <div className="stroop">
      <div className="xs faint" style={{ textAlign: "center" }}>{phase === "practice" ? "Práctica" : "Prueba"} · {i + 1} / {queue.length}</div>
      <div className="stroop-stage" aria-live="polite">
        {fb === "ok" ? <Check size={44} color="#00a888" /> : fb === "ko" ? <X size={44} color="#e76624" /> :
          show && t ? <span style={{ color: byKey[t.ink].hex }}>{byKey[t.word].label}</span> : <span className="faint">+</span>}
      </div>
      <div className="stroop-keys">
        {colors.map((c, k) => (
          <button key={c.key} className="stroop-key" onClick={() => respond(c.key)}>
            <i style={{ background: c.hex }} />
            <span>{c.key}</span>
            <kbd>{k + 1}</kbd>
          </button>
        ))}
      </div>
    </div>
  );
}

/* ---------------- Memoria de dígitos ---------------- */
function randomSeq(len) {
  let s = "";
  while (s.length < len) {
    const d = String(Math.floor(Math.random() * 10));
    if (d !== s[s.length - 1]) s += d;
  }
  return s;
}

export function DigitsGame({ params, intro, onDone }) {
  const { forward, backward, per_length: per, ms_on: on, ms_off: off } = params;
  const [mode, setMode] = useState("f");
  const [len, setLen] = useState(forward[0]);
  const [attempt, setAttempt] = useState(0);
  const [fails, setFails] = useState(0);
  const [phase, setPhase] = useState("intro"); // intro | show | input | feedback | switch | done
  const [seq, setSeq] = useState("");
  const [shown, setShown] = useState(-1);
  const [resp, setResp] = useState("");
  const [ok, setOk] = useState(null);
  const log = useRef([]);
  const inputRef = useRef(null);

  const play = useCallback((m, L) => {
    const s = randomSeq(L);
    setSeq(s);
    setResp("");
    setShown(-1);
    setPhase("show");
    let k = 0;
    const step = () => {
      if (k >= s.length) { setShown(-1); setPhase("input"); return; }
      setShown(k);
      setTimeout(() => { setShown(-2); setTimeout(() => { k += 1; step(); }, off); }, on);
    };
    setTimeout(step, 600);
  }, [on, off]);

  useEffect(() => { if (phase === "input") inputRef.current?.focus(); }, [phase]);

  const submit = () => {
    const clean = resp.replace(/\D/g, "");
    const good = clean === (mode === "f" ? seq : [...seq].reverse().join(""));
    log.current.push({ mode, seq, resp: clean });
    setOk(good);
    setPhase("feedback");
    const nf = good ? fails : fails + 1;
    setTimeout(() => {
      const range = mode === "f" ? forward : backward;
      if (attempt + 1 < per) {
        setAttempt(attempt + 1);
        setFails(nf);
        play(mode, len);
        return;
      }
      const stop = nf >= per || len >= range[1];
      if (!stop) {
        setLen(len + 1);
        setAttempt(0);
        setFails(0);
        play(mode, len + 1);
      } else if (mode === "f") {
        setPhase("switch");
      } else {
        setPhase("done");
        onDone(log.current);
      }
    }, 700);
  };

  if (phase === "intro" || phase === "switch") {
    return (
      <div className="game-intro stack">
        <p className="muted">
          {phase === "intro"
            ? <>{intro} Empezamos con {forward[0]} dígitos, <b>en el mismo orden</b>.</>
            : <>Segunda parte: ahora escríbelos <b>al revés</b>. Si ves 3 8 1, escribe 1 8 3. Empezamos con {backward[0]}.</>}
        </p>
        <button className="btn btn-primary btn-lg" onClick={() => {
          if (phase === "switch") { setMode("b"); setLen(backward[0]); setAttempt(0); setFails(0); play("b", backward[0]); }
          else play("f", forward[0]);
        }}>{phase === "intro" ? "Empezar" : "Empezar al revés"}</button>
      </div>
    );
  }
  return (
    <div className="digits">
      <div className="xs faint" style={{ textAlign: "center" }}>{mode === "f" ? "En orden" : "Al revés"} · {len} dígitos · intento {attempt + 1} de {per}</div>
      <div className="digits-stage" aria-live="polite">
        {phase === "show" && (shown >= 0 ? <span key={shown} className="digit">{seq[shown]}</span> : <span className="faint">·</span>)}
        {phase === "feedback" && (ok ? <Check size={48} color="#00a888" /> : <X size={48} color="#e76624" />)}
        {phase === "input" && (
          <form className="digits-form" onSubmit={(e) => { e.preventDefault(); if (resp) submit(); }}>
            <input ref={inputRef} className="input code-input" inputMode="numeric" autoComplete="off" value={resp}
              onChange={(e) => setResp(e.target.value.replace(/\D/g, "").slice(0, 14))} aria-label="Escribe los dígitos" placeholder={mode === "f" ? "en orden" : "al revés"} />
            <button className="btn btn-primary" disabled={!resp}>Comprobar</button>
          </form>
        )}
      </div>
    </div>
  );
}
