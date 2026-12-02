import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Lock, Pencil, RefreshCw, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { CATEGORIES, KIND_ICON_LABEL, PERIODS, VALENCE, fmtDateTime } from "../lib.js";
import { Modal, Spinner, useJobRunner, useToast } from "../ui.jsx";

const TYPE_LABEL = {
  rasgo: "Rasgo", patron: "Patrón", valor: "Valor", miedo: "Miedo", fortaleza: "Fortaleza", debilidad: "Debilidad",
  creencia: "Creencia", habilidad: "Habilidad", relacion: "Relación", contradiccion: "Contradicción", herida: "Herida", deseo: "Deseo",
};
const POL_COLOR = { positivo: "var(--pos)", negativo: "var(--neg)", neutro: "var(--faint)", ambivalente: "var(--prev)" };

export default function EntryView() {
  const { id } = useParams();
  const { ai } = useApp();
  const [e, setE] = useState(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [confirmDel, setConfirmDel] = useState(false);
  const toast = useToast();
  const navigate = useNavigate();
  const job = useJobRunner();

  const load = useCallback(() => api.get(`/api/entries/${id}`).then(setE).catch((err) => toast(err.message, "error")), [id, toast]);
  useEffect(() => {
    load();
  }, [load]);

  // Si la entrada aún se está analizando, refresca hasta que aparezca el análisis.
  useEffect(() => {
    if (!e || e.private || e.analysis || !ai?.enabled) return;
    const created = new Date(e.created_at.endsWith("Z") ? e.created_at : e.created_at + "Z").getTime();
    if (Date.now() - Math.max(created, new Date(e.updated_at + (e.updated_at.endsWith("Z") ? "" : "Z")).getTime()) > 10 * 60 * 1000) return;
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [e, ai, load]);

  const reanalyze = async () => {
    try {
      const r = await api.post(`/api/entries/${id}/analyze`);
      await job.run(r.job_id);
      await load();
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const saveEdit = async () => {
    try {
      const r = await api.patch(`/api/entries/${id}`, { body: draft, reanalyze: !e.private });
      setE({ ...e, ...r.entry });
      setEditing(false);
      toast("Cambios guardados.");
      if (r.job_id) job.run(r.job_id).then(load).catch(() => {});
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const togglePrivate = async () => {
    const r = await api.patch(`/api/entries/${id}`, { private: !e.private });
    setE({ ...e, ...r.entry });
    toast(r.entry.private ? "Ahora es privada: se ha borrado su análisis." : "Ya no es privada. Puedes analizarla.");
  };

  const del = async () => {
    await api.del(`/api/entries/${id}`);
    toast("Entrada borrada.");
    navigate("/diario");
  };

  if (!e) return <div className="page"><Spinner label="Descifrando…" /></div>;
  const a = e.analysis;

  return (
    <div className="page" style={{ maxWidth: 900 }}>
      <Link to="/diario" className="row small" style={{ gap: 6, textDecoration: "none" }}><ArrowLeft size={14} /> Diario</Link>
      <header className="stack-sm">
        <div className="chips">
          <span className="tag">{KIND_ICON_LABEL[e.kind]}</span>
          <span className="tag">{CATEGORIES[e.category]}</span>
          <span className="tag">{PERIODS[e.period]}</span>
          <span className="tag">Carga {e.intensity}/5</span>
          <span className="tag">{VALENCE[String(e.valence)]}</span>
          {e.private && <span className="tag lock"><Lock size={12} /> Solo para ti</span>}
        </div>
        {e.question && <p className="question-text" style={{ color: "var(--brass)" }}>{e.question}</p>}
        {e.title && <h1>{e.title}</h1>}
        <span className="faint small">{fmtDateTime(e.created_at)}, {e.word_count} palabras</span>
      </header>

      {editing ? (
        <div className="stack">
          <textarea className="textarea textarea-journal" value={draft} onChange={(ev) => setDraft(ev.target.value)} />
          <div className="row">
            <button className="btn btn-primary" onClick={saveEdit} disabled={!draft.trim()}>Guardar cambios</button>
            <button className="btn" onClick={() => setEditing(false)}>Cancelar</button>
          </div>
        </div>
      ) : (
        <div className="prose" style={{ fontSize: "1.0625rem", lineHeight: 1.75 }}>{e.body}</div>
      )}

      {e.audio?.has_file && <audio controls src={`/api/audio/${e.audio.id}/file`} style={{ width: "100%" }} />}

      <div className="row">
        <button className="btn btn-sm" onClick={() => { setDraft(e.body); setEditing(true); }}><Pencil size={14} /> Editar</button>
        <button className="btn btn-sm" onClick={togglePrivate}><Lock size={14} /> {e.private ? "Permitir análisis" : "Hacer privada"}</button>
        {!e.private && ai?.enabled && (
          <button className="btn btn-sm" onClick={reanalyze} disabled={job.running}><RefreshCw size={14} /> {job.running ? job.progress : "Volver a analizar"}</button>
        )}
        <button className="btn btn-sm btn-danger" onClick={() => setConfirmDel(true)}><Trash2 size={14} /> Borrar</button>
      </div>

      {!e.private && (
        <section className="engraved stack">
          <div className="section-title">
            <h2>Lo que ve el oráculo</h2>
            {a?._mock && <span className="badge-demo">Demo</span>}
          </div>
          {!a ? (
            ai?.enabled ? <Spinner label="Analizando esta entrada…" /> : <p className="muted">Configura la API de Claude para analizar tus entradas.</p>
          ) : (
            <>
              {a.risk_flag && (
                <div className="banner banner-risk">
                  <AlertTriangle size={18} color="#E5625E" />
                  <div>
                    <b>Señal importante.</b> {a.risk_note} Si estás pasando por un momento muy difícil, habla con alguien de confianza o con un profesional.
                  </div>
                </div>
              )}
              <p className="prose-serif">{a.summary}</p>
              <div className="chips">
                <span className="tag">Tono: {a.emotional_tone}</span>
                {a.themes?.map((t) => <span key={t} className="tag">{t}</span>)}
              </div>
              <div>
                {a.insights.map((i, k) => (
                  <div key={k} className="insight" style={{ "--c": POL_COLOR[i.polarity] }}>
                    <span className="pip" />
                    <div>
                      <div className="row" style={{ gap: 8 }}>
                        <b>{i.label}</b>
                        <span className="tag">{TYPE_LABEL[i.type] || i.type}</span>
                        <span className="faint xs">confianza {i.confidence}</span>
                      </div>
                      <p className="small muted" style={{ margin: "4px 0 0" }}>{i.detail}</p>
                      {i.evidence && <p className="xs faint" style={{ margin: "4px 0 0" }}>«{i.evidence}»</p>}
                    </div>
                  </div>
                ))}
              </div>
              {a.self_narrative_check && (
                <div className="plate plate-tight">
                  <h3 style={{ fontSize: "1.05rem", marginBottom: 6 }}>Cómo te cuentas</h3>
                  <p className="small muted" style={{ margin: 0 }}>{a.self_narrative_check}</p>
                </div>
              )}
              {a.follow_up_questions?.length > 0 && (
                <div className="stack-sm">
                  <h3 style={{ fontSize: "1.05rem" }}>Para tirar del hilo</h3>
                  <p className="small muted" style={{ margin: 0 }}>Estas preguntas se han añadido a tu mazo.</p>
                  <ul className="list-plain small">
                    {a.follow_up_questions.map((f, k) => <li key={k}>{f.text}</li>)}
                  </ul>
                  <Link className="btn btn-sm" style={{ justifySelf: "start" }} to="/escribir?modo=pregunta">Responder preguntas</Link>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {confirmDel && (
        <Modal title="¿Borrar esta entrada?" onClose={() => setConfirmDel(false)}>
          <p className="muted">Se borrará el texto, su análisis y el audio si lo hubiera. No se puede deshacer.</p>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 16 }}>
            <button className="btn" onClick={() => setConfirmDel(false)}>Cancelar</button>
            <button className="btn btn-danger" onClick={del}><Trash2 size={14} /> Borrar entrada</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
