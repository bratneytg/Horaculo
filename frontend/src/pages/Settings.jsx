import { useEffect, useState } from "react";
import { Download, Fingerprint, KeyRound, Server, ShieldAlert, Smartphone, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { appInfo, changeServer, enrollFingerprint, forgetFingerprint, inApp, saveBlob } from "../android.js";
import { useApp } from "../App.jsx";
import { fmtDateTime, fmtNum } from "../lib.js";
import { Modal, useToast } from "../ui.jsx";

const EVENT = { device: "Huella", device_login: "Entrada con huella", login: "Inicio de sesión", setup: "Instalación", password: "Cambio de contraseña", recovery: "Códigos de recuperación", export: "Exportación", wipe: "Borrado total" };

export default function Settings({ onLogout }) {
  const { ai, about, reloadAbout } = useApp();
  return (
    <div className="page" style={{ maxWidth: 980 }}>
      <header className="page-head"><div><h1>Ajustes</h1><p>Tus datos básicos, la IA, la seguridad y el control total sobre tu información.</p></div></header>
      <About about={about} reload={reloadAbout} />
      <AiStatus ai={ai} />
      <Devices />
      <Security onLogout={onLogout} />
      <Data />
    </div>
  );
}

function About({ about, reload }) {
  const [form, setForm] = useState({ name: "", birth_year: "", context: "" });
  const toast = useToast();
  useEffect(() => {
    setForm({ name: about?.name || "", birth_year: about?.birth_year || "", context: about?.context || "" });
  }, [about]);
  const save = async () => {
    try {
      await api.put("/api/settings/about", { name: form.name || null, birth_year: form.birth_year ? Number(form.birth_year) : null, context: form.context || null });
      toast("Guardado.");
      reload();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  return (
    <section className="plate stack">
      <div><h2>Sobre ti</h2><p className="muted small" style={{ margin: "6px 0 0" }}>El oráculo usa esto como contexto en todos sus análisis.</p></div>
      <div className="grid-2">
        <label className="field">Cómo quieres que te llame<input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} maxLength={80} /></label>
        <label className="field">Año de nacimiento<input className="input" inputMode="numeric" value={form.birth_year} onChange={(e) => setForm({ ...form, birth_year: e.target.value.replace(/\D/g, "").slice(0, 4) })} /></label>
      </div>
      <label className="field">Tu situación actual en pocas líneas
        <textarea className="textarea" style={{ minHeight: 100 }} value={form.context} onChange={(e) => setForm({ ...form, context: e.target.value })} maxLength={3000}
          placeholder="Dónde vives, a qué te dedicas, con quién convives, qué te ocupa la cabeza ahora…" />
      </label>
      <button className="btn btn-primary" style={{ justifySelf: "start" }} onClick={save}>Guardar</button>
    </section>
  );
}

function AiStatus({ ai }) {
  const [test, setTest] = useState(null);
  const [testing, setTesting] = useState(false);
  if (!ai) return null;
  const probar = async () => {
    setTesting(true);
    try {
      setTest(await api.post("/api/ai/test"));
    } catch (e) {
      setTest({ ok: false, message: e.message });
    } finally {
      setTesting(false);
    }
  };
  return (
    <section className="plate stack">
      <div className="row-between"><h2>Inteligencia artificial</h2>{ai.mock && <span className="badge-demo">Modo demo</span>}</div>
      <dl className="kv">
        <dt>Estado</dt><dd>{ai.mock ? "Respuestas simuladas (sin API key o HORACULO_AI_MOCK activo)" : ai.enabled ? "Conectada a la API de Claude" : "Apagada"}</dd>
        <dt>Perfil y simulador</dt><dd>{ai.model_deep}</dd>
        <dt>Análisis y preguntas</dt><dd>{ai.model_fast}</dd>
        <dt>Análisis automático</dt><dd>{ai.auto_analyze ? "Sí, al guardar cada entrada" : "No"}</dd>
        <dt>Transcripción</dt><dd>{ai.transcribe ? `Local en tu servidor (Whisper ${ai.whisper_model})` : "Desactivada"}</dd>
        <dt>Audios</dt><dd>{ai.keep_audio ? "Se guardan cifrados" : "Se borran tras transcribir"}</dd>
        <dt>Uso este mes</dt><dd>{fmtNum(ai.month.calls)} llamadas, {fmtNum(ai.month.input_tokens + ai.month.output_tokens)} tokens, unos {ai.month.cost_usd.toFixed(2)} $</dd>
      </dl>
      {ai.enabled && (
        <div className="stack-sm">
          <button className="btn btn-sm" style={{ justifySelf: "start" }} onClick={probar} disabled={testing}>
            {testing ? "Probando…" : "Probar conexión con Claude"}
          </button>
          {test && (
            <div className={"banner " + (test.ok ? "" : "banner-risk")}>
              <div className="small">
                <b>{test.message}</b>
                {test.key_hint && <div className="faint xs">Clave en uso: {test.key_hint}</div>}
                {test.checks?.map((c) => (
                  <div key={c.model} className="xs" style={{ color: c.ok ? "var(--pos)" : "var(--neg)" }}>
                    {c.model}: {c.ok ? "disponible" : c.error}
                  </div>
                ))}
                {!test.ok && <div className="xs muted" style={{ marginTop: 6 }}>Para cambiarla, en el servidor: <code>bash scripts/servidor.sh ia cambiar</code></div>}
              </div>
            </div>
          )}
        </div>
      )}
      <p className="hint" style={{ margin: 0 }}>
        Lo que no marcas como privado se envía a la API de Anthropic para analizarlo. El audio nunca sale de tu servidor:
        solo viaja el texto transcrito. Los modelos se cambian en el fichero .env del servidor.
      </p>
    </section>
  );
}

function Devices() {
  const [list, setList] = useState([]);
  const [info, setInfo] = useState(appInfo());
  const [enrolling, setEnrolling] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const load = () => api.get("/api/devices").then(setList).catch(() => {});
  useEffect(() => {
    load();
  }, []);
  const mine = info?.deviceId && list.some((d) => d.id === info.deviceId);

  const enroll = async () => {
    setBusy(true);
    try {
      await enrollFingerprint(code);
      toast("Huella activada. La próxima vez entrarás con ella.", "xp");
      setEnrolling(false);
      setCode("");
      setInfo(appInfo());
      load();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (d) => {
    try {
      await api.del(`/api/devices/${d.id}`);
      if (d.id === info?.deviceId) {
        forgetFingerprint();
        setInfo(appInfo());
      }
      toast(`Huella quitada de ${d.name}.`);
      load();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <section className="plate stack">
      <div className="row-between">
        <h2 className="row"><Fingerprint size={22} /> Entrar con huella</h2>
        {inApp && <button className="btn btn-sm btn-ghost" onClick={changeServer}><Server size={14} /> Cambiar servidor</button>}
      </div>
      <p className="muted small" style={{ margin: 0 }}>
        La app de Android guarda una clave en el chip seguro del móvil que solo se puede usar con tu huella.
        Si pierdes un móvil, quítalo de aquí y dejará de poder entrar.
      </p>
      {inApp && !mine && (
        info?.available ? (
          <button className="btn btn-primary" style={{ justifySelf: "start" }} onClick={() => setEnrolling(true)}>
            <Fingerprint size={16} /> Activar huella en este móvil
          </button>
        ) : (
          <div className="banner banner-warn"><ShieldAlert size={18} color="#E2BD74" /><span>Este móvil no tiene ninguna huella registrada. Añádela en los ajustes de Android y vuelve aquí.</span></div>
        )
      )}
      {!inApp && list.length === 0 && (
        <p className="small faint" style={{ margin: 0 }}>Instala la app de Android y actívala desde allí, en esta misma pantalla.</p>
      )}
      {list.length > 0 && (
        <table className="table-plain">
          <thead><tr><th>Móvil</th><th>Activada</th><th>Último uso</th><th /></tr></thead>
          <tbody>
            {list.map((d) => (
              <tr key={d.id}>
                <td className="row" style={{ gap: 6 }}><Smartphone size={14} /> {d.name}{d.id === info?.deviceId ? " (este)" : ""}</td>
                <td>{fmtDateTime(d.created_at)}</td>
                <td>{d.last_used ? fmtDateTime(d.last_used) : "Nunca"}</td>
                <td style={{ textAlign: "right" }}><button className="btn btn-sm btn-danger" onClick={() => revoke(d)}>Quitar</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {enrolling && (
        <Modal title="Activar huella" onClose={() => setEnrolling(false)}>
          <div className="stack">
            <p className="muted small" style={{ margin: 0 }}>Confirma con tu código 2FA. A partir de ahora, en este móvil podrás entrar solo con la huella.</p>
            <label className="field">Código 2FA<input className="input code-input" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} autoFocus /></label>
            <button className="btn btn-primary" disabled={busy || code.length !== 6} onClick={enroll}>{busy ? "Activando…" : "Activar huella"}</button>
          </div>
        </Modal>
      )}
    </section>
  );
}

function Security({ onLogout }) {
  const [sessions, setSessions] = useState([]);
  const [events, setEvents] = useState([]);
  const [pwModal, setPwModal] = useState(false);
  const [codesModal, setCodesModal] = useState(false);
  const toast = useToast();
  const load = () => {
    api.get("/api/auth/sessions").then(setSessions).catch(() => {});
    api.get("/api/auth/events").then(setEvents).catch(() => {});
  };
  useEffect(load, []);
  const revoke = async () => {
    const r = await api.post("/api/auth/sessions/revoke-others");
    toast(`${r.revoked} sesiones cerradas.`);
    load();
  };
  const alerts = events.filter((e) => e.alert).length;
  const failed = events.filter((e) => !e.ok).length;
  return (
    <section className="plate stack">
      <h2>Seguridad</h2>
      <div className="row">
        <button className="btn" onClick={() => setPwModal(true)}><KeyRound size={15} /> Cambiar contraseña</button>
        <button className="btn" onClick={() => setCodesModal(true)}>Nuevos códigos de recuperación</button>
        <button className="btn" onClick={revoke} disabled={sessions.length < 2}>Cerrar las demás sesiones</button>
        <button className="btn btn-ghost" onClick={onLogout}>Cerrar sesión</button>
      </div>
      <div>
        <h3 style={{ fontSize: "1.05rem", marginBottom: 8 }}>Sesiones abiertas</h3>
        <table className="table-plain">
          <thead><tr><th>Dispositivo</th><th>IP</th><th>Última actividad</th></tr></thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={s.id}><td>{(s.user_agent || "").slice(0, 70)}{s.current ? " (esta sesión)" : ""}</td><td>{s.ip}</td><td>{fmtDateTime(s.last_seen)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div>
        <h3 style={{ fontSize: "1.05rem", marginBottom: 8 }}>Registro de accesos</h3>
        {alerts > 0 ? (
          <div className="banner banner-risk" style={{ marginBottom: 10 }}>
            <ShieldAlert size={18} color="#E5625E" />
            <span>
              <b>{alerts === 1 ? "Alguien acertó tu contraseña" : `${alerts} veces alguien acertó tu contraseña`}</b> y
              le frenó el código 2FA. Si no fuiste tú, cambia la contraseña ya y cierra las demás sesiones.
            </span>
          </div>
        ) : failed > 0 && (
          <p className="small faint" style={{ margin: "0 0 10px" }}>
            {failed} intentos fallidos. Si tu servidor está en internet es normal que haya bots probando: sin tu 2FA no pueden entrar.
          </p>
        )}
        <div style={{ maxHeight: 260, overflow: "auto" }}>
          <table className="table-plain">
            <thead><tr><th>Cuándo</th><th>Evento</th><th>Resultado</th><th>IP</th></tr></thead>
            <tbody>
              {events.map((e, i) => (
                <tr key={i}>
                  <td>{fmtDateTime(e.ts)}</td><td>{EVENT[e.event] || e.event}{e.detail ? ` (${e.detail})` : ""}</td>
                  <td style={{ color: e.ok ? "var(--pos)" : "var(--neg)", fontWeight: e.alert ? 700 : 400 }}>{e.ok ? "Correcto" : e.alert ? "Contraseña acertada" : "Fallido"}</td><td>{e.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {pwModal && <PasswordModal onClose={() => setPwModal(false)} />}
      {codesModal && <CodesModal onClose={() => setCodesModal(false)} />}
    </section>
  );
}

function PasswordModal({ onClose }) {
  const [f, setF] = useState({ current: "", new: "", code: "" });
  const toast = useToast();
  const save = async () => {
    try {
      await api.post("/api/auth/password", f);
      toast("Contraseña cambiada. Las demás sesiones se han cerrado.");
      onClose();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  return (
    <Modal title="Cambiar contraseña" onClose={onClose}>
      <div className="stack">
        <label className="field">Contraseña actual<input type="password" className="input" value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} autoComplete="current-password" /></label>
        <label className="field">Contraseña nueva<input type="password" className="input" value={f.new} onChange={(e) => setF({ ...f, new: e.target.value })} autoComplete="new-password" /></label>
        <label className="field">Código 2FA<input className="input code-input" inputMode="numeric" maxLength={6} value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.replace(/\D/g, "") })} /></label>
        <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn" onClick={onClose}>Cancelar</button><button className="btn btn-primary" onClick={save} disabled={f.code.length !== 6}>Cambiar contraseña</button></div>
      </div>
    </Modal>
  );
}

function CodesModal({ onClose }) {
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState(null);
  const toast = useToast();
  const gen = async () => {
    try {
      setCodes((await api.post("/api/auth/recovery-codes", { code })).recovery_codes);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  return (
    <Modal title="Códigos de recuperación" onClose={onClose}>
      {codes ? (
        <div className="stack">
          <p className="muted small">Los anteriores ya no sirven. Guarda estos en un lugar seguro.</p>
          <div className="codes">{codes.map((c) => <code key={c}>{c}</code>)}</div>
          <button className="btn btn-primary" onClick={onClose}>Hecho</button>
        </div>
      ) : (
        <div className="stack">
          <p className="muted small">Se generarán 10 códigos nuevos y los antiguos dejarán de funcionar.</p>
          <label className="field">Código 2FA<input className="input code-input" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} /></label>
          <button className="btn btn-primary" onClick={gen} disabled={code.length !== 6}>Generar códigos nuevos</button>
        </div>
      )}
    </Modal>
  );
}

function Data() {
  const [mode, setMode] = useState(null); // export | wipe
  const [code, setCode] = useState("");
  const [confirm, setConfirm] = useState("");
  const toast = useToast();

  const doExport = async () => {
    try {
      const res = await api.raw("POST", "/api/export", { code });
      await saveBlob(await res.blob(), `horaculo-${new Date().toISOString().slice(0, 10)}.json`);
      toast("Exportación descargada. Ese fichero no está cifrado: guárdalo con cuidado.", "info", 8000);
      setMode(null);
      setCode("");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const doWipe = async () => {
    try {
      await api.post("/api/wipe", { code, confirm });
      toast("Todo borrado. Tu cuenta sigue activa.");
      setMode(null);
      window.location.href = "/";
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <section className="plate stack">
      <h2>Tus datos</h2>
      <p className="muted small" style={{ margin: 0 }}>
        Todo se guarda cifrado con AES-256 en tu servidor. La clave maestra vive fuera de la carpeta de datos: sin ella, una copia de la base de datos es ilegible.
      </p>
      <div className="row">
        <button className="btn" onClick={() => setMode("export")}><Download size={15} /> Exportar todo (JSON)</button>
        <button className="btn btn-danger" onClick={() => setMode("wipe")}><Trash2 size={15} /> Borrar todos mis datos</button>
      </div>
      {mode === "export" && (
        <Modal title="Exportar tus datos" onClose={() => setMode(null)}>
          <div className="stack">
            <p className="muted small">Descargarás todos tus relatos, perfiles y simulaciones sin cifrar. Confirma con tu código 2FA.</p>
            <label className="field">Código 2FA<input className="input code-input" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} /></label>
            <button className="btn btn-primary" onClick={doExport} disabled={code.length !== 6}>Descargar exportación</button>
          </div>
        </Modal>
      )}
      {mode === "wipe" && (
        <Modal title="Borrar todos tus datos" onClose={() => setMode(null)}>
          <div className="stack">
            <p className="muted small">Se borrarán para siempre todas las entradas, audios, perfiles, simulaciones y misiones. Tu cuenta y tu 2FA se mantienen. No hay forma de recuperarlo.</p>
            <label className="field">Escribe BORRAR TODO<input className="input" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label>
            <label className="field">Código 2FA<input className="input code-input" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} /></label>
            <button className="btn btn-danger" onClick={doWipe} disabled={confirm !== "BORRAR TODO" || code.length !== 6}><Trash2 size={15} /> Borrar todo para siempre</button>
          </div>
        </Modal>
      )}
    </section>
  );
}
