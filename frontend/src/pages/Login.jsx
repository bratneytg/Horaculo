import { useEffect, useRef, useState } from "react";
import { Fingerprint } from "lucide-react";
import { api } from "../api.js";
import { appInfo, fingerprintLogin } from "../android.js";
import { Sigil } from "../ui.jsx";

export default function Login({ onDone, expired }) {
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [fingerBusy, setFingerBusy] = useState(false); // separado: con la huella pendiente se puede usar la contraseña
  const app = appInfo();
  const [canFinger, setCanFinger] = useState(!!(app?.deviceId && app?.available));
  const [showPassword, setShowPassword] = useState(!canFinger);
  const tried = useRef(false);

  const finger = async () => {
    setErr("");
    setFingerBusy(true);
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
      setFingerBusy(false);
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
      await api.post("/api/auth/login", { password: pw });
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
          <h1>Horaculo</h1>
          <p className="muted" style={{ marginTop: 8 }}>
            {expired ? "Tu sesión ha caducado. Vuelve a entrar." : "Tu oráculo personal. Solo tú tienes la llave."}
          </p>
        </div>
        {canFinger && (
          <button type="button" className="btn btn-primary btn-lg" onClick={finger} disabled={fingerBusy}>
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
        {err && <p className="error-text" role="alert">{err}</p>}
        <button type="submit" className="btn btn-primary btn-lg" disabled={busy || !pw}>
          {busy ? "Comprobando…" : "Entrar"}
        </button>
        </>)}
      </form>
    </div>
  );
}
