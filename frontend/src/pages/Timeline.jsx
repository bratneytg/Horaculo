import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { CATEGORIES, NEG, NEUTRAL, PERIODS, PERIOD_SHORT, POS, VALENCE } from "../lib.js";
import { Empty, Spinner, useToast, useTooltip } from "../ui.jsx";

const ORDER = ["primera_infancia", "infancia", "adolescencia", "juventud", "adultez", "madurez", "presente", "atemporal"];

export default function Timeline() {
  const [rows, setRows] = useState(null);
  const toast = useToast();
  useEffect(() => {
    api.get("/api/timeline").then(setRows).catch((e) => toast(e.message, "error"));
  }, [toast]);

  if (!rows) return <div className="page"><Spinner label="Cargando tu historia…" /></div>;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Línea de vida</h1>
          <p>Tus relatos colocados en la etapa en la que ocurrieron. Arriba lo que hoy vives bien, abajo lo que todavía pesa.</p>
        </div>
      </header>
      {rows.length === 0 ? (
        <Empty title="Aún no hay historia" action={<Link className="btn btn-primary" to="/escribir?modo=pregunta&cat=infancia">Empezar por la infancia</Link>}>
          Cuando escribas relatos de distintas etapas aparecerá aquí el río de tu vida.
        </Empty>
      ) : (
        <>
          <section className="plate"><River rows={rows} /></section>
          <section className="stack" style={{ gap: 28 }}>
            {ORDER.filter((p) => rows.some((r) => r.period === p)).map((p) => (
              <div key={p} className="engraved">
                <h2 style={{ marginBottom: 12 }}>{PERIODS[p]}</h2>
                <div className="entry-list">
                  {rows.filter((r) => r.period === p).map((r) => (
                    <Link key={r.id} to={`/diario/${r.id}`} className="entry-row" style={{ gridTemplateColumns: "14px 1fr" }}>
                      <span style={{ width: 10, height: 10, borderRadius: "50%", marginTop: 7, background: r.valence > 0 ? POS : r.valence < 0 ? NEG : NEUTRAL }} />
                      <div>
                        <h3>{r.title}</h3>
                        {r.summary && <p>{r.summary}</p>}
                        <div className="chips"><span className="tag">{CATEGORIES[r.category]}</span><span className="tag">{VALENCE[String(r.valence)]}</span></div>
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            ))}
          </section>
        </>
      )}
    </div>
  );
}

function River({ rows }) {
  const navigate = useNavigate();
  const { show, hide, node } = useTooltip();
  const periods = ORDER.filter((p) => p !== "atemporal");
  const W = 900;
  const H = 340;
  const m = { l: 70, r: 20, t: 20, b: 40 };
  const colW = (W - m.l - m.r) / periods.length;
  const Y = (v) => m.t + ((2 - v) / 4) * (H - m.t - m.b);

  const pts = useMemo(() => {
    const out = [];
    periods.forEach((p, pi) => {
      const list = rows.filter((r) => r.period === p);
      list.forEach((r, i) => {
        const jitter = list.length === 1 ? 0.5 : (i + 0.5) / list.length;
        out.push({ ...r, x: m.l + pi * colW + colW * (0.15 + 0.7 * jitter), y: Y(r.valence) + ((i % 3) - 1) * 6 });
      });
    });
    return out;
  }, [rows]); // eslint-disable-line react-hooks/exhaustive-deps

  // Curva del "río": media de vivencia por etapa
  const avg = periods.map((p, pi) => {
    const l = rows.filter((r) => r.period === p);
    return l.length ? { x: m.l + pi * colW + colW / 2, y: Y(l.reduce((t, r) => t + r.valence, 0) / l.length) } : null;
  }).filter(Boolean);
  const curve = avg.length > 1
    ? avg.reduce((d, p, i) => {
      if (i === 0) return `M${p.x},${p.y}`;
      const prev = avg[i - 1];
      const cx = (prev.x + p.x) / 2;
      return `${d} C${cx},${prev.y} ${cx},${p.y} ${p.x},${p.y}`;
    }, "")
    : null;

  return (
    <div className="chart" style={{ overflowX: "auto" }}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ minWidth: 640 }} role="img" aria-label="Río de la vida: relatos por etapa y cómo los vives hoy">
        {[-2, -1, 0, 1, 2].map((v) => (
          <g key={v}>
            <line x1={m.l} x2={W - m.r} y1={Y(v)} y2={Y(v)} stroke={v === 0 ? "#383263" : "#2b2650"} />
            <text x={m.l - 10} y={Y(v)} dy="0.35em" textAnchor="end" fill="#7d77a7" fontSize="11">{VALENCE[String(v)]}</text>
          </g>
        ))}
        {periods.map((p, i) => (
          <text key={p} x={m.l + i * colW + colW / 2} y={H - 12} textAnchor="middle" fill="#aaa4cd" fontSize="12">{PERIOD_SHORT[p]}</text>
        ))}
        {curve && <path d={curve} fill="none" stroke="#bf954d" strokeWidth="2" opacity=".7" />}
        {pts.map((pt) => (
          <circle key={pt.id} cx={pt.x} cy={pt.y} r={3 + pt.intensity * 2} fill={pt.valence > 0 ? POS : pt.valence < 0 ? NEG : NEUTRAL}
            stroke="#1e1a3a" strokeWidth="2" style={{ cursor: "pointer" }} fillOpacity=".9"
            onClick={() => navigate(`/diario/${pt.id}`)}
            onMouseMove={(e) => show(e, <><b>{pt.title}</b>{CATEGORIES[pt.category]}, carga {pt.intensity}/5</>)}
            onMouseLeave={hide} />
        ))}
      </svg>
      <div className="legend">
        <span><i style={{ "--c": POS, borderRadius: "50%" }} />Lo vives bien</span>
        <span><i style={{ "--c": NEUTRAL, borderRadius: "50%" }} />Neutro</span>
        <span><i style={{ "--c": NEG, borderRadius: "50%" }} />Todavía pesa</span>
        <span><i className="line" style={{ "--c": "#bf954d" }} />Media por etapa</span>
        <span className="faint">Tamaño: carga emocional</span>
      </div>
      {node}
    </div>
  );
}
