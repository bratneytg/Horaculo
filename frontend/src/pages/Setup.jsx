import { useState } from "react";
import { api } from "../api.js";
import { Sigil } from "../ui.jsx";

const MIN = 12;

function strength(pw) {
  const issues = [];
  if (pw.length < MIN) issues.push(`${MIN} caracteres o más`);
  if (pw.toLowerCase() === pw || pw.toUpperCase() === pw) issues.push("mayúsculas y minúsculas");
  if (!/[\d\W_]/.test(pw)) issues.push("algún número o símbolo");
  return issues;
}

export default function Setup({ onDone }) {
  const [token, setToken] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const issues = strength(pw);

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    if (pw !== pw2) return setErr("Las contraseñas no coinciden.");
    setBusy(true);
    try {
      await api.post("/api/auth/setup", { setup_token: token.trim(), password: pw });
      onDone();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <form className="auth-card" onSubmit={submit}>
        <Sigil size={56} />
        <div>
          <h1>Instala tu oráculo</h1>
          <p className="muted" style={{ marginTop: 8 }}>
            Horaculo es solo para ti. Crea una contraseña larga: es lo que protege tu información desde internet.
            El token de instalación está en el servidor: <code>sudo cat secrets/setup_token</code>.
          </p>
        </div>
        <label className="field">
          Token de instalación
          <input className="input" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" required />
        </label>
        <label className="field">
          Contraseña
          <input className="input" type="password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" required />
          {pw && issues.length > 0 && <span className="hint">Te falta: {issues.join(", ")}</span>}
          {!pw && <span className="hint">Una frase vale y se recuerda mejor, por ejemplo «MiPerroComeTortilla-2026».</span>}
        </label>
        <label className="field">
          Repite la contraseña
          <input className="input" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" required />
        </label>
        {err && <p className="error-text" role="alert">{err}</p>}
        <button className="btn btn-primary btn-lg" disabled={busy || issues.length > 0 || !token.trim()}>
          {busy ? "Creando…" : "Crear mi cuenta"}
        </button>
        <p className="hint" style={{ margin: 0 }}>Después, en la app de Android, podrás activar la huella desde Ajustes.</p>
      </form>
    </div>
  );
}
