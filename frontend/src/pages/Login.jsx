import { useEffect, useRef, useState } from "react";
import { Fingerprint } from "lucide-react";
import { api } from "../api.js";
import { appInfo, fingerprintLogin } from "../android.js";
import { Sigil, useToast } from "../ui.jsx";

export default function Login({ onDone, expired }) {
  const [pw, setPw] = useState("");
  const [code, setCode] = useState("");
  const [useRecovery, setUseRecovery] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const app = appInfo();
  const [canFinger, setCanFinger] = useState(!!(app?.deviceId && app?.available));
  const [showPassword, setShowPassword] = useState(!canFinger);
  const tried = useRef(false);

  const finger = async () => {
    setErr("");
    setBusy(true);
    try {
      await fingerprintLogin();
      onDone();
    } catch (ex) {
      if (ex.status !== 499) setErr(ex.message); // 499 = cancelado por ti
      if (!appInfo()?.deviceId) {
        setCanFinger(false);
        setShowPassword(true);
      }
    } finally {
      setBusy(false);
    }
  };

  // En la app, la huella se pide sola al abrir
  useEffect(() => {
    if (canFinger && !tried.current) {
      tried.current = true;
      finger();
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const r = await api.post("/api/auth/login", { password: pw, code });
      if (r.used_recovery_code) {
        toast(`Has usado un código de recuperación. Te quedan ${r.recovery_codes_left}.`, "info", 8000);
      }
      onDone();
    } catch (ex) {
      setErr(ex.message);
      setCode("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <form className="auth-card" onSubmit={submit}>
        <Sigil size={56} />
        <div>
          <h1>Horaculo</h1>
          <p className="muted" style={{ marginTop: 8 }}>
            {expired ? "Tu sesión ha caducado. Vuelve a entrar." : "Tu oráculo personal. Solo tú tienes la llave."}
          </p>
        </div>
        {canFinger && (
          <button type="button" className="btn btn-primary btn-lg" onClick={finger} disabled={busy}>
            <Fingerprint size={20} /> Entrar con huella
          </button>
        )}
        {canFinger && !showPassword && (
          <>
            {err && <p className="error-text" role="alert">{err}</p>}
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowPassword(true)}>Usar contraseña</button>
          </>
        )}
        {showPassword && (<>
        <label className="field">
          Contraseña
          <input className="input" type="password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="current-password" autoFocus={!canFinger} required />
        </label>
        <label className="field">
          {useRecovery ? "Código de recuperación" : "Código 2FA"}
          {useRecovery ? (
            <input className="input" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="XXXXX-XXXXX" autoComplete="off" required />
          ) : (
            <input className="input code-input" inputMode="numeric" autoComplete="one-time-code" maxLength={6}
              value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} required />
          )}
        </label>
        {err && <p className="error-text" role="alert">{err}</p>}
        <button className="btn btn-primary btn-lg" disabled={busy || !pw || (!useRecovery && code.length !== 6)}>
          {busy ? "Comprobando…" : "Entrar"}
        </button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setUseRecovery(!useRecovery); setCode(""); }}>
          {useRecovery ? "Usar el código de la app" : "He perdido el móvil: usar código de recuperación"}
        </button>
        </>)}
      </form>
    </div>
  );
}
