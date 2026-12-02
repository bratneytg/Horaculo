import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import {
  BookOpen, Compass, FlaskConical, GitFork, LogOut, Menu, PenLine, Settings as SettingsIcon, Swords, User, Waves,
} from "lucide-react";
import { api, setUnauthorizedHandler } from "./api.js";
import { JobsProvider, Sigil, Spinner, ToastProvider } from "./ui.jsx";
import Setup from "./pages/Setup.jsx";
import Login from "./pages/Login.jsx";
import Panel from "./pages/Panel.jsx";
import Write from "./pages/Write.jsx";
import Diary from "./pages/Diary.jsx";
import EntryView from "./pages/EntryView.jsx";
import Profile from "./pages/Profile.jsx";
import Simulator from "./pages/Simulator.jsx";
import ScenarioView from "./pages/ScenarioView.jsx";
import Missions from "./pages/Missions.jsx";
import Timeline from "./pages/Timeline.jsx";
import Settings from "./pages/Settings.jsx";
import Tests from "./pages/Tests.jsx";
import TestRun from "./pages/TestRun.jsx";
import TestResult from "./pages/TestResult.jsx";

const AppCtx = createContext(null);
export const useApp = () => useContext(AppCtx);

export default function App() {
  const [auth, setAuth] = useState(null); // {setup_required, authenticated}

  const refreshAuth = useCallback(async () => {
    try {
      setAuth(await api.get("/api/auth/status"));
    } catch (e) {
      setAuth({ error: e.message });
    }
  }, []);

  useEffect(() => {
    refreshAuth();
    setUnauthorizedHandler(() => setAuth((a) => (a?.authenticated ? { ...a, authenticated: false, expired: true } : a)));
  }, [refreshAuth]);

  if (!auth) {
    return (
      <div className="auth">
        <Spinner label="Abriendo el observatorio…" />
      </div>
    );
  }
  if (auth.error) {
    return (
      <div className="auth">
        <div className="auth-card">
          <h1>Sin conexión</h1>
          <p className="muted">No se pudo contactar con el servidor de Horaculo: {auth.error}</p>
          <button className="btn" onClick={refreshAuth}>Reintentar</button>
        </div>
      </div>
    );
  }

  return (
    <ToastProvider>
      <BrowserRouter>
        {auth.setup_required ? (
          <Setup onDone={refreshAuth} />
        ) : !auth.authenticated ? (
          <Login onDone={refreshAuth} expired={auth.expired} />
        ) : (
          <JobsProvider>
            <Shell onLogout={refreshAuth} />
          </JobsProvider>
        )}
      </BrowserRouter>
    </ToastProvider>
  );
}

const NAV = [
  { to: "/", label: "Panel", icon: Compass, end: true },
  { to: "/escribir", label: "Escribir", icon: PenLine },
  { to: "/pruebas", label: "Pruebas", icon: FlaskConical },
  { to: "/diario", label: "Diario", icon: BookOpen },
  { to: "/perfil", label: "Perfil", icon: User },
  { to: "/simulador", label: "Simulador", icon: GitFork },
  { to: "/misiones", label: "Misiones", icon: Swords },
  { to: "/linea-de-vida", label: "Línea de vida", icon: Waves },
  { to: "/ajustes", label: "Ajustes", icon: SettingsIcon },
];

function Shell({ onLogout }) {
  const [ai, setAi] = useState(null);
  const [about, setAbout] = useState({});
  const navigate = useNavigate();

  const loadAi = useCallback(() => api.get("/api/ai/status").then(setAi).catch(() => {}), []);
  const loadAbout = useCallback(() => api.get("/api/settings/about").then(setAbout).catch(() => {}), []);
  useEffect(() => {
    loadAi();
    loadAbout();
  }, [loadAi, loadAbout]);

  const logout = async () => {
    await api.post("/api/auth/logout").catch(() => {});
    navigate("/");
    onLogout();
  };

  return (
    <AppCtx.Provider value={{ ai, about, reloadAbout: loadAbout, reloadAi: loadAi }}>
      <div className="shell">
        <nav className="rail" aria-label="Principal">
          <NavLink to="/" className="brand">
            <Sigil size={34} />
            <span>Horaculo</span>
          </NavLink>
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}>
              <Icon size={18} strokeWidth={1.75} />
              {label}
            </NavLink>
          ))}
          <div className="rail-foot">
            {ai?.mock && <span className="badge-demo">Modo demo</span>}
            <button className="nav-link" style={{ border: 0, background: "none", cursor: "pointer" }} onClick={logout}>
              <LogOut size={18} strokeWidth={1.75} /> Cerrar sesión
            </button>
          </div>
        </nav>

        <main className="main">
          <Routes>
            <Route path="/" element={<Panel />} />
            <Route path="/escribir" element={<Write />} />
            <Route path="/diario" element={<Diary />} />
            <Route path="/diario/:id" element={<EntryView />} />
            <Route path="/perfil" element={<Profile />} />
            <Route path="/simulador" element={<Simulator />} />
            <Route path="/simulador/:id" element={<ScenarioView />} />
            <Route path="/pruebas" element={<Tests />} />
            <Route path="/pruebas/resultado/:sid" element={<TestResult />} />
            <Route path="/pruebas/:iid" element={<TestRun />} />
            <Route path="/misiones" element={<Missions />} />
            <Route path="/linea-de-vida" element={<Timeline />} />
            <Route path="/ajustes" element={<Settings onLogout={logout} />} />
            <Route path="/mas" element={<MoreMenu onLogout={logout} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>

        <nav className="tabbar" aria-label="Principal (móvil)">
          <NavLink to="/" end className={({ isActive }) => "tab" + (isActive ? " active" : "")}>
            <Compass size={20} /> Panel
          </NavLink>
          <NavLink to="/perfil" className={({ isActive }) => "tab" + (isActive ? " active" : "")}>
            <User size={20} /> Perfil
          </NavLink>
          <NavLink to="/escribir" className={({ isActive }) => "tab tab-main" + (isActive ? " active" : "")}>
            <span className="tab-orb"><PenLine size={22} /></span> Escribir
          </NavLink>
          <NavLink to="/simulador" className={({ isActive }) => "tab" + (isActive ? " active" : "")}>
            <GitFork size={20} /> Simular
          </NavLink>
          <NavLink to="/mas" className={({ isActive }) => "tab" + (isActive ? " active" : "")}>
            <Menu size={20} /> Más
          </NavLink>
        </nav>
      </div>
    </AppCtx.Provider>
  );
}

function MoreMenu({ onLogout }) {
  return (
    <div className="page">
      <h1>Más</h1>
      <div className="stack-sm">
        {NAV.filter((n) => !["/", "/escribir", "/perfil", "/simulador"].includes(n.to)).map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} className="nav-link" style={{ fontSize: "1rem", padding: "14px 12px" }}>
            <Icon size={20} /> {label}
          </NavLink>
        ))}
        <button className="nav-link" style={{ border: 0, background: "none", fontSize: "1rem", padding: "14px 12px" }} onClick={onLogout}>
          <LogOut size={20} /> Cerrar sesión
        </button>
      </div>
    </div>
  );
}
