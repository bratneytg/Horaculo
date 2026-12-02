import { useState } from "react";
import { Download, ShieldCheck } from "lucide-react";
import { api } from "../api.js";
import { Sigil } from "../ui.jsx";

function strength(pw) {
  const issues = [];
  if (pw.length < 12) issues.push("12 caracteres o más");
  if (pw.toLowerCase() === pw || pw.toUpperCase() === pw) issues.push("mayúsculas y minúsculas");
  if (!/[\d\W_]/.test(pw)) issues.push("algún número o símbolo");
  return issues;
}

export default function Setup({ onDone }) {
  const [step, setStep] = useState(1);
  const [token, setToken] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [totp, setTotp] = useState(null);
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const issues = strength(pw);

  const start = async (e) => {
    e.preventDefault();
    setErr("");
    if (pw !== pw2) return setErr("Las contraseñas no coinciden.");
    setBusy(true);
    try {
      setTotp(await api.post("/api/auth/setup", { setup_token: token, password: pw }));
      setStep(2);
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  };

  const confirm = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const r = await api.post("/api/auth/setup/confirm", { setup_token: token, code });
      setCodes(r.recovery_codes);
      setStep(3);
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  };

  const download = () => {
    const blob = new Blob(
      ["Códigos de recuperación de Horaculo (cada uno sirve una vez en lugar del código 2FA)\n\n" + codes.join("\n") + "\n"],
      { type: "text/plain" },
    );
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "horaculo-codigos-recuperacion.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  };

  return (
    <div className="auth">
      <div className="auth-card">
        <Sigil size={56} />
        {step === 1 && (
          <form className="stack" onSubmit={start}>
            <div>
              <h1>Instala tu oráculo</h1>
              <p className="muted" style={{ marginTop: 8 }}>
                Horaculo es solo para ti. Crea tu contraseña y protégela con un segundo factor. El token de instalación
                está en el servidor, en <code>secrets/setup_token</code>.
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
            </label>
            <label className="field">
              Repite la contraseña
              <input className="input" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" required />
            </label>
            {err && <p className="error-text">{err}</p>}
            <button className="btn btn-primary btn-lg" disabled={busy || issues.length > 0}>Continuar</button>
          </form>
        )}

        {step === 2 && totp && (
          <form className="stack" onSubmit={confirm}>
            <div>
              <h1>Segundo factor</h1>
              <p className="muted" style={{ marginTop: 8 }}>
                Escanea el código con Google Authenticator, Aegis, 2FAS o similar y escribe el código de 6 cifras que aparece.
              </p>
            </div>
            <img className="qr" alt="Código QR para la app de autenticación" src={"data:image/svg+xml;utf8," + encodeURIComponent(totp.qr_svg)} />
            <div>
              <p className="hint" style={{ marginBottom: 6 }}>¿No puedes escanear? Introduce esta clave a mano:</p>
              <div className="secret">{totp.secret.match(/.{1,4}/g).join(" ")}</div>
            </div>
            <label className="field">
              Código de 6 cifras
              <input className="input code-input" inputMode="numeric" autoComplete="one-time-code" maxLength={6}
                value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} required />
            </label>
            {err && <p className="error-text">{err}</p>}
            <button className="btn btn-primary btn-lg" disabled={busy || code.length !== 6}>Activar 2FA</button>
          </form>
        )}

        {step === 3 && codes && (
          <div className="stack">
            <div>
              <h1>Guarda estos códigos</h1>
              <p className="muted" style={{ marginTop: 8 }}>
                Si pierdes el móvil, cada código te deja entrar una vez en lugar del 2FA. No se volverán a mostrar.
              </p>
            </div>
            <div className="codes">
              {codes.map((c) => (
                <code key={c}>{c}</code>
              ))}
            </div>
            <button className="btn" onClick={download}>
              <Download size={16} /> Descargar como .txt
            </button>
            <button className="btn btn-primary btn-lg" onClick={onDone}>
              <ShieldCheck size={18} /> Ya los he guardado, entrar
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
