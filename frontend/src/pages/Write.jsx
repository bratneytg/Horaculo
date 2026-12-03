import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Lock, Mic, PenLine, RefreshCw, SkipForward, Sparkles, Wand2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import Recorder from "../components/Recorder.jsx";
import { CATEGORIES, DEPTH, PERIODS, VALENCE, cx } from "../lib.js";
import { Spinner, useJobRunner, useJobs, useToast } from "../ui.jsx";

const MODES = [
  { key: "pregunta", label: "Pregunta del oráculo", icon: Sparkles },
  { key: "relato", label: "Relato libre", icon: PenLine },
  { key: "voz", label: "Por voz", icon: Mic },
];

export default function Write() {
  const [params, setParams] = useSearchParams();
  const mode = params.get("modo") || "pregunta";
  const setMode = (m) => setParams((p) => { const n = new URLSearchParams(p); n.set("modo", m); n.delete("voz"); return n; });

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Escribir</h1>
          <p>Cuenta hechos y escenas concretas: lo que pasó, lo que hiciste y lo que sentiste. El oráculo aprende más de un detalle incómodo que de diez opiniones.</p>
        </div>
      </header>
      <div className="seg" role="tablist" aria-label="Tipo de entrada">
        {MODES.map(({ key, label, icon: Icon }) => (
          <button key={key} role="tab" aria-pressed={mode === key} aria-selected={mode === key} onClick={() => setMode(key)}>
            <span className="row" style={{ gap: 6 }}><Icon size={15} /> {label}</span>
          </button>
        ))}
      </div>
      {mode === "pregunta" && <QuestionMode params={params} />}
      {mode === "relato" && <Composer kind="story" initialCategory={params.get("cat")} />}
      {mode === "voz" && <VoiceMode initialCategory={params.get("cat")} clipId={params.get("clip")} />}
    </div>
  );
}

function QuestionMode({ params }) {
  const { ai } = useApp();
  const cat = params.get("cat") || "";
  const qid = params.get("q");
  const [items, setItems] = useState(null);
  const [idx, setIdx] = useState(0);
  const [answering, setAnswering] = useState(params.get("q") ? (params.get("voz") ? "voz" : "texto") : null);
  const [filter, setFilter] = useState(cat);
  const toast = useToast();
  const gen = useJobRunner();

  const load = useCallback(async () => {
    const r = await api.get(`/api/questions/next?limit=20${filter ? `&category=${filter}` : ""}`);
    let list = r.items;
    if (qid) {
      const i = list.findIndex((q) => String(q.id) === qid);
      if (i > 0) list = [list[i], ...list.filter((_, k) => k !== i)];
    }
    setItems(list);
    setIdx(0);
  }, [filter, qid]);
  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load, toast]);

  const q = items?.[idx];

  const skip = async () => {
    await api.post(`/api/questions/${q.id}/skip`).catch(() => {});
    setItems((xs) => xs.filter((x) => x.id !== q.id));
    setAnswering(null);
  };

  const generate = async () => {
    try {
      const r = await api.post("/api/questions/generate", { count: 6, category: filter || null });
      await gen.run(r.job_id);
      toast("Preguntas nuevas listas.", "xp");
      await load();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const resetSkipped = async () => {
    await api.post("/api/questions/reset-skipped");
    load();
  };

  if (!items) return <Spinner label="Buscando preguntas…" />;

  return (
    <div className="stack" style={{ gap: 24 }}>
      <div className="row-between">
        <select className="select" style={{ width: "auto", minWidth: 220 }} value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filtrar por área">
          <option value="">Todas las áreas</option>
          {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <div className="row">
          <button className="btn btn-sm btn-ghost" onClick={resetSkipped}>Recuperar saltadas</button>
          <button className="btn btn-sm" onClick={generate} disabled={gen.running || !ai?.enabled} title={!ai?.enabled ? "La IA no está configurada" : ""}>
            <Wand2 size={14} /> {gen.running ? gen.progress : "Fabricar preguntas nuevas"}
          </button>
        </div>
      </div>

      {!q ? (
        <div className="question-card">
          <p className="question-text">No quedan preguntas abiertas{filter ? " en esta área" : ""}.</p>
          <p className="muted">Pide al oráculo que fabrique más a partir de lo que ya sabe de ti, o escribe un relato libre.</p>
        </div>
      ) : (
        <div className="question-card">
          <div className="deck-meta">
            <span className="tag">{CATEGORIES[q.category]}</span>
            <span className="tag">{DEPTH[q.depth]}</span>
            {q.source !== "bank" && <span className="tag tag-dot">{q.source === "followup" ? "Seguimiento" : "Fabricada para ti"}</span>}
            <span className="faint xs" style={{ marginLeft: "auto" }}>{idx + 1} de {items.length}</span>
          </div>
          {q.from_entry && (
            <p className="from-entry" style={{ margin: 0 }}>
              Sobre tu relato <Link to={`/diario/${q.from_entry.id}`}>{q.from_entry.title}</Link>
            </p>
          )}
          <p className="question-text">{q.text}</p>
          {q.rationale && <p className="small faint" style={{ margin: 0 }}>Por qué te lo pregunta: {q.rationale}</p>}
          {!answering && (
            <div className="row">
              <button className="btn btn-primary" onClick={() => setAnswering("texto")}><PenLine size={16} /> Responder escribiendo</button>
              <button className="btn" onClick={() => setAnswering("voz")}><Mic size={16} /> Responder por voz</button>
              <button className="btn btn-ghost btn-icon" aria-label="Otra pregunta" title="Otra pregunta" onClick={() => setIdx((i) => (i + 1) % items.length)}><RefreshCw size={16} /></button>
              <button className="btn btn-ghost btn-icon" aria-label="Saltar" title="Saltar esta pregunta" onClick={skip}><SkipForward size={16} /></button>
            </div>
          )}
        </div>
      )}

      {q && answering && (
        <Composer
          key={q.id + answering}
          kind="question"
          question={q}
          withVoice={answering === "voz"}
          initialCategory={q.category}
          onSaved={() => {
            setItems((xs) => xs.filter((x) => x.id !== q.id));
            setAnswering(null);
          }}
          onCancel={() => setAnswering(null)}
        />
      )}
    </div>
  );
}

function VoiceMode({ initialCategory, clipId }) {
  return (
    <div className="stack" style={{ gap: 24 }}>
      <PendingAudios current={clipId} />
      <Composer key={clipId || "nuevo"} kind="audio" withVoice={!clipId} initialCategory={initialCategory} initialClip={clipId} />
    </div>
  );
}

// Audios que se subieron pero aún no son entrada (por ejemplo, si cerraste la app mientras se transcribían)
function PendingAudios({ current }) {
  const [items, setItems] = useState([]);
  const navigate = useNavigate();
  useEffect(() => {
    let alive = true;
    const load = () => api.get("/api/audio/pending").then((r) => alive && setItems(r)).catch(() => {});
    load();
    const t = setInterval(load, 5000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  // Los de guardado automático solo se muestran aquí si fallaron (para reintentar)
  const list = items.filter((c) => c.id !== current && (!c.auto || c.status === "error"));
  const inFlight = items.filter((c) => c.auto && c.status !== "error");
  if (!list.length && !inFlight.length) return null;
  return (
    <div className="plate plate-tight stack-sm">
      <h3 style={{ fontSize: "1.05rem" }}>Audios pendientes</h3>
      {inFlight.map((c) => (
        <div key={c.id} className="row small muted"><div className="spinner" style={{ width: 14, height: 14 }} /> Transcribiendo un audio; se guardará solo al terminar.</div>
      ))}
      {list.map((c) => (
        <div key={c.id} className="row-between small">
          <span className="muted" style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {c.status === "done" ? `«${(c.transcript || "").slice(0, 90)}»` : c.status === "error" ? `No se pudo transcribir: ${c.error || ""}` : "Transcribiendo…"}
          </span>
          {c.status === "done" && <button className="btn btn-sm" onClick={() => navigate(`/escribir?modo=voz&clip=${c.id}`)}>Revisar y guardar</button>}
          {c.status === "error" && c.has_file && (
            <button className="btn btn-sm" onClick={() => api.post(`/api/audio/${c.id}/retry`).catch(() => {})}>Reintentar</button>
          )}
          <button className="btn btn-sm btn-ghost" aria-label="Descartar" onClick={() => api.del(`/api/audio/${c.id}`).then(() => setItems((x) => x.filter((y) => y.id !== c.id)))}>Descartar</button>
        </div>
      ))}
    </div>
  );
}

export function Composer({ kind, question, withVoice, initialCategory, initialClip, onSaved, onCancel }) {
  const [body, setBody] = useState("");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState(initialCategory && CATEGORIES[initialCategory] ? initialCategory : "otros");
  const [period, setPeriod] = useState(initialCategory === "infancia" ? "infancia" : "presente");
  const [intensity, setIntensity] = useState(3);
  const [valence, setValence] = useState(0);
  const [priv, setPriv] = useState(false);
  const [tags, setTags] = useState("");
  const [audioId, setAudioId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showRecorder, setShowRecorder] = useState(!!withVoice);
  const [autoSave, setAutoSave] = useState(true);
  const toast = useToast();
  const { track } = useJobs();
  const navigate = useNavigate();
  const words = useMemo(() => (body.match(/\S+/g) || []).length, [body]);

  // Retomar un audio que se transcribió mientras no estabas
  useEffect(() => {
    if (!initialClip) return;
    api.get(`/api/audio/${initialClip}`).then((c) => {
      if (c.transcript) {
        setBody(c.transcript);
        setAudioId(c.id);
        if (c.title && kind !== "question") setTitle((t) => t || c.title);
      }
    }).catch(() => {});
  }, [initialClip]);

  const autoEntry = autoSave && !body.trim() ? {
    kind: kind === "question" ? "question" : "audio", category, period, intensity, valence, private: priv,
    title: title.trim() || null, question: question?.text || null, question_id: question?.id || null,
    tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
  } : null;

  const onAutoSaved = (entryId) => {
    toast("Tu audio se ha transcrito y guardado.", "xp");
    if (onSaved) onSaved({ id: entryId });
    else navigate(`/diario/${entryId}`);
  };

  useEffect(() => {
    if (!body) return;
    const warn = (e) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [body]);

  const save = async () => {
    setBusy(true);
    try {
      const r = await api.post("/api/entries", {
        kind: audioId ? (kind === "question" ? "question" : "audio") : kind === "audio" ? "story" : kind,
        category, period, intensity, valence, private: priv,
        title: title.trim() || null,
        question: question?.text || null,
        question_id: question?.id || null,
        audio_id: audioId,
        body,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      toast(`Guardado. +${r.xp_gained} XP`, "xp");
      if (r.job_id) {
        track(r.job_id, (j) => j.status === "done" && toast("Análisis listo. Mira lo que ha visto el oráculo en tu diario.", "info", 6000));
      }
      setBody("");
      if (onSaved) onSaved(r.entry);
      else navigate(`/diario/${r.entry.id}`);
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="composer">
      <div className="stack">
        {showRecorder && (<>
          {!body.trim() && <label className="switch" style={{ justifySelf: "center" }}>
            <input type="checkbox" checked={autoSave} onChange={(e) => setAutoSave(e.target.checked)} />
            <span>Guardar sola al terminar de transcribir (puedes salir de la app)</span>
          </label>}
          <Recorder
            autoEntry={autoEntry}
            onAutoSaved={onAutoSaved}
            hint={autoEntry
              ? "Elige antes el área y los datos de la derecha: se guardará con ellos. Podrás editarla después."
              : question ? "Responde en voz alta. Al terminar, revisa la transcripción antes de guardar." : undefined}
            onTranscript={(text, id, _duration, suggested) => {
              setBody((b) => (b ? b.trimEnd() + "\n\n" : "") + text);
              if (suggested && kind !== "question") setTitle((t) => t || suggested);
              setAudioId(id);
              setShowRecorder(false);
            }}
          />
        </>
        )}
        {kind !== "question" && (
          <label className="field">
            Título (opcional)
            <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="Ej.: El verano que me fui de casa" />
          </label>
        )}
        <label className="field">
          {audioId ? "Transcripción (corrígela si hace falta)" : question ? "Tu respuesta" : "Tu relato"}
          <textarea
            className="textarea textarea-journal"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder={showRecorder ? "Aquí aparecerá la transcripción…" : "Empieza por la escena: dónde estabas, quién había, qué pasó…"}
            autoFocus={!showRecorder}
          />
        </label>
        <div className="row-between">
          <span className="hint">{words} {words === 1 ? "palabra" : "palabras"}</span>
          <div className="row">
            {!showRecorder && (
              <button className="btn btn-sm btn-ghost" onClick={() => setShowRecorder(true)}><Mic size={14} /> Dictar</button>
            )}
            {onCancel && <button className="btn" onClick={onCancel}>Cancelar</button>}
            <button className="btn btn-primary" disabled={busy || !body.trim()} onClick={save}>
              {busy ? "Guardando…" : "Guardar entrada"}
            </button>
          </div>
        </div>
      </div>

      <aside className="composer-side plate plate-tight">
        <label className="field">
          Área de vida
          <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
            {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="field">
          Etapa
          <select className="select" value={period} onChange={(e) => setPeriod(e.target.value)}>
            {Object.entries(PERIODS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <div className="field">
          <span>Carga emocional</span>
          <div className="dots" role="group" aria-label="Carga emocional de 1 a 5">
            {[1, 2, 3, 4, 5].map((n) => (
              <button key={n} aria-pressed={intensity === n} onClick={() => setIntensity(n)}>{n}</button>
            ))}
          </div>
        </div>
        <div className="field">
          <span>Cómo lo vives hoy</span>
          <div className="scale5" role="group" aria-label="Cómo lo vives hoy">
            {[-2, -1, 0, 1, 2].map((v) => (
              <button key={v} aria-pressed={valence === v} onClick={() => setValence(v)}>
                {VALENCE[String(v)]}
              </button>
            ))}
          </div>
        </div>
        <label className="field">
          Etiquetas
          <input className="input" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="separadas por comas" />
        </label>
        <hr className="divider" />
        <label className="switch">
          <input type="checkbox" checked={priv} onChange={(e) => setPriv(e.target.checked)} />
          <span className={cx(priv && "lock")}><Lock size={13} style={{ display: "inline", verticalAlign: -2 }} /> Solo para mí</span>
        </label>
        <p className="hint" style={{ margin: 0 }}>
          {priv
            ? "Esta entrada se guarda cifrada y nunca se envía a la IA. No contará para tu perfil."
            : "Se guarda cifrada en tu servidor. Para analizarla, el texto se envía a la API de Claude."}
        </p>
        {kind === "question" && question && (
          <p className="hint" style={{ margin: 0 }}>Respondiendo: <Link to="/escribir?modo=pregunta">cambiar de pregunta</Link></p>
        )}
      </aside>
    </div>
  );
}
