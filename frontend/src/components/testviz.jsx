// Visualizaciones de los resultados de las pruebas. Mismo lenguaje que charts.jsx:
// marcas finas, latón para el dato, rejilla recesiva y texto en tintas de texto.
import {
  Balloon, BookOpen, Brain, Compass, Dices, FlaskConical, Flame, Gavel, Handshake, Hash, Heart, CircleHelp, Hourglass,
  Moon, Palette, PenLine, ChartPie, Scale, Shield, Sparkles, Sun, Swords, Thermometer, Waves, Zap,
} from "lucide-react";
import { BRASS, MID, NEG, POS, PREV, fmtDate } from "../lib.js";
import { useTooltip } from "../ui.jsx";
import { Radar } from "./charts.jsx";

const GRID = "#2b2650";
const AXIS = "#383263";
const TXT = "#aaa4cd";
const TXT_FAINT = "#7d77a7";
const INK = "#efe8d8";

const ICONS = {
  sparkles: Sparkles, compass: Compass, heart: Heart, moon: Moon, shield: Shield, waves: Waves, flame: Flame, sun: Sun,
  thermometer: Thermometer, pie: ChartPie, dice: Dices, hourglass: Hourglass, handshake: Handshake, balloon: Balloon,
  brain: Brain, palette: Palette, hash: Hash, scale: Scale, swords: Swords, zap: Zap, help: CircleHelp, book: BookOpen,
  pen: PenLine, gavel: Gavel, flask: FlaskConical,
};

export function TestIcon({ name, size = 22 }) {
  const I = ICONS[name] || Sparkles;
  return <I size={size} strokeWidth={1.6} />;
}

function tone(s) {
  if (s.good === "low") return s.pct >= 60 ? NEG : s.pct < 35 ? POS : MID;
  if (s.good === "high") return s.pct < 40 ? NEG : s.pct >= 65 ? POS : MID;
  return BRASS;
}

/* Una escala: etiqueta, valor, banda y barra con su referencia */
export function Spectrum({ s }) {
  const c = tone(s);
  return (
    <div className="spectrum">
      <div className="spectrum-head">
        <span className="spectrum-label">{s.label}</span>
        <span className="spectrum-value">{s.display}</span>
      </div>
      <div className="spectrum-track" role="img" aria-label={`${s.label}: ${s.display}, ${s.band}`}>
        <div className="spectrum-fill" style={{ width: `${Math.max(2, s.pct)}%`, background: c }} />
        {s.ref != null && <div className="spectrum-ref" style={{ left: `${s.ref}%` }} title="Referencia aproximada de la población" />}
      </div>
      <div className="spectrum-foot">
        <span>{s.low || ""}</span>
        <span className="tag tag-dot" style={{ "--c": c }}>{s.band}</span>
        <span>{s.high || ""}</span>
      </div>
      {s.desc && <p className="xs faint" style={{ margin: "4px 0 0" }}>{s.desc}</p>}
    </div>
  );
}

export function SpectrumList({ scales, refLabel = "Referencia aproximada de la población" }) {
  if (!scales?.length) return null;
  const hasRef = scales.some((s) => s.ref != null);
  return (
    <div className="stack">
      <div className="spectrum-grid">
        {scales.map((s) => <Spectrum key={s.key} s={s} />)}
      </div>
      {hasRef && (
        <div className="legend"><span><i className="line" style={{ "--c": INK, height: 10, width: 2 }} />{refLabel}</span></div>
      )}
    </div>
  );
}

/* Cinco grandes: radar + 30 facetas */
export function BigFiveView({ data }) {
  const radar = data.domains.map((d) => ({ trait: d.key, score: d.pct, confidence: "medida directa", evidence: "Medido con el IPIP-NEO-120." }));
  return (
    <div className="stack" style={{ gap: 28 }}>
      <Radar data={radar} />
      <div className="facet-grid">
        {data.domains.map((d) => (
          <div key={d.key} className="facet-col">
            <div className="row-between"><b>{d.label}</b><span className="facet-num">{d.pct}</span></div>
            {data.facets[d.key].map((f) => (
              <div key={f.key} className="facet" title={f.desc}>
                <div className="row-between xs"><span className="muted">{f.label}</span><span>{f.pct}</span></div>
                <div className="facet-bar"><div style={{ width: `${Math.max(2, f.pct)}%` }} /></div>
              </div>
            ))}
          </div>
        ))}
      </div>
      <p className="xs faint" style={{ margin: 0 }}>0-100 es tu posición en la escala de respuesta, no un percentil. Pasa el ratón por cada faceta para ver qué mide.</p>
    </div>
  );
}

/* Círculo de valores de Schwartz */
export function ValuesWheel({ values, higher }) {
  const { show, hide, node } = useTooltip();
  const S = 440, c = S / 2, R0 = 70, R1 = 170;
  const n = values.length;
  const r = (v) => R0 + ((Math.max(-2, Math.min(2, v)) + 2) / 4) * (R1 - R0);
  const ang = (i) => ((-90 + (360 / n) * i) * Math.PI) / 180;
  const pts = values.map((v, i) => [c + Math.cos(ang(i)) * r(v.centered), c + Math.sin(ang(i)) * r(v.centered)]);
  return (
    <div className="chart">
      <svg viewBox={`-70 -10 ${S + 140} ${S + 20}`} style={{ maxWidth: 560, margin: "0 auto" }} role="img" aria-label="Círculo de valores">
        {[-2, -1, 0, 1, 2].map((v) => (
          <circle key={v} cx={c} cy={c} r={r(v)} fill="none" stroke={v === 0 ? AXIS : GRID} strokeDasharray={v === 0 ? "4 4" : undefined} />
        ))}
        {values.map((_, i) => (
          <line key={i} x1={c + Math.cos(ang(i)) * R0} y1={c + Math.sin(ang(i)) * R0} x2={c + Math.cos(ang(i)) * R1} y2={c + Math.sin(ang(i)) * R1} stroke={GRID} />
        ))}
        <polygon points={pts.map((p) => p.join(",")).join(" ")} fill={BRASS} fillOpacity=".14" stroke={BRASS} strokeWidth="2" strokeLinejoin="round" />
        {values.map((v, i) => {
          const [x, y] = pts[i];
          const lx = c + Math.cos(ang(i)) * (R1 + 22);
          const ly = c + Math.sin(ang(i)) * (R1 + 22);
          const anchor = Math.abs(lx - c) < 12 ? "middle" : lx > c ? "start" : "end";
          const top = v.centered >= 0.4;
          return (
            <g key={v.key}>
              <circle cx={x} cy={y} r="5" fill={top ? BRASS : "#1e1a3a"} stroke={BRASS} strokeWidth="2" style={{ cursor: "help" }}
                onMouseMove={(e) => show(e, <><b>{v.label}</b>{v.centered >= 0 ? "+" : ""}{v.centered.toFixed(1).replace(".", ",")} sobre tu media</>)} onMouseLeave={hide} />
              <text x={lx} y={ly} dy="0.35em" textAnchor={anchor} fill={top ? INK : TXT} fontSize="14" fontWeight={top ? 600 : 400}>{v.label}</text>
            </g>
          );
        })}
        <text x={c} y={c} dy="0.35em" textAnchor="middle" fill={TXT_FAINT} fontSize="12">tu media</text>
      </svg>
      {higher && (
        <div className="higher">
          {Object.entries(higher).map(([k, v]) => (
            <div key={k}><span className="xs muted">{k}</span><b style={{ color: v >= 0.2 ? BRASS : v <= -0.2 ? TXT_FAINT : TXT }}>{v >= 0 ? "+" : "−"}{Math.abs(v).toFixed(1).replace(".", ",")}</b></div>
          ))}
        </div>
      )}
      {node}
    </div>
  );
}

/* Plano de dos ejes con zonas o anclas y un punto */
export function Quadrant({ x, y, min = 0, max = 100, mid, xLabels, yLabels, zones = [], anchors = [], pointLabel = "Tú" }) {
  const S = 360, pad = 44;
  const m = mid ?? (min + max) / 2;
  const X = (v) => pad + ((v - min) / (max - min)) * (S - 2 * pad);
  const Y = (v) => S - pad - ((v - min) / (max - min)) * (S - 2 * pad);
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${S} ${S}`} style={{ maxWidth: 420, margin: "0 auto" }} role="img" aria-label={`Posición: ${pointLabel}`}>
        <rect x={pad} y={pad} width={S - 2 * pad} height={S - 2 * pad} fill="none" stroke={AXIS} rx="6" />
        <line x1={X(m)} x2={X(m)} y1={pad} y2={S - pad} stroke={GRID} strokeDasharray="4 4" />
        <line y1={Y(m)} y2={Y(m)} x1={pad} x2={S - pad} stroke={GRID} strokeDasharray="4 4" />
        {zones.map((z) => (
          <text key={z.label} x={X(z.x)} y={Y(z.y)} textAnchor="middle" fill={z.on ? BRASS : TXT_FAINT} fontSize="13" fontWeight={z.on ? 600 : 400}>{z.label}</text>
        ))}
        {anchors.map((a) => (
          <g key={a.label}>
            <circle cx={X(a.x)} cy={Y(a.y)} r="4" fill="none" stroke={TXT_FAINT} />
            <text x={X(a.x)} y={Y(a.y) + (a.y > m ? -10 : 18)} textAnchor="middle" fill={TXT} fontSize="12">{a.label}</text>
          </g>
        ))}
        <circle cx={X(x)} cy={Y(y)} r="16" fill={BRASS} fillOpacity=".18" />
        <circle cx={X(x)} cy={Y(y)} r="7" fill={BRASS} stroke="#1e1a3a" strokeWidth="2" />
        <text x={X(x)} y={Y(y) - 14} textAnchor="middle" fill={INK} fontSize="12" fontWeight="600">{pointLabel}</text>
        <text x={S / 2} y={S - 12} textAnchor="middle" fill={TXT} fontSize="12">{xLabels[0]} ← → {xLabels[1]}</text>
        <text x={14} y={S / 2} textAnchor="middle" fill={TXT} fontSize="12" transform={`rotate(-90 14 ${S / 2})`}>{yLabels[0]} ← → {yLabels[1]}</text>
      </svg>
    </div>
  );
}

/* Ejes enfrentados (esto o aquello) */
export function DivergingBars({ axes }) {
  return (
    <div className="diverging">
      {axes.map((a) => {
        const w = Math.abs(a.score) / 2;
        return (
          <div key={a.axis} className="div-row">
            <span className={a.score < 0 ? "on" : ""}>{a.left}</span>
            <div className="div-track">
              <div className="div-mid" />
              <div className="div-fill" style={a.score < 0 ? { right: "50%", width: `${w}%` } : { left: "50%", width: `${w}%` }} />
            </div>
            <span className={a.score > 0 ? "on" : ""}>{a.right}</span>
            <span className="xs faint div-rt">{a.rt ? `${(a.rt / 1000).toFixed(1).replace(".", ",")} s` : ""}</span>
          </div>
        );
      })}
      <p className="xs faint" style={{ margin: 0 }}>A la derecha, el tiempo medio que tardaste en ese eje: cuanto más, más conflicto interno.</p>
    </div>
  );
}

/* Rueda de la vida: satisfacción (relleno) frente a importancia (contorno) */
export function LifeWheel({ areas }) {
  const { show, hide, node } = useTooltip();
  const S = 460, c = S / 2, R = 170;
  const n = areas.length;
  const a0 = (i) => ((-90 + (360 / n) * i) * Math.PI) / 180;
  const a1 = (i) => ((-90 + (360 / n) * (i + 1)) * Math.PI) / 180;
  const wedge = (i, r) => {
    const g = 1.5 * (Math.PI / 180);
    const s = a0(i) + g, e = a1(i) - g;
    return `M${c},${c} L${c + Math.cos(s) * r},${c + Math.sin(s) * r} A${r},${r} 0 0 1 ${c + Math.cos(e) * r},${c + Math.sin(e) * r} Z`;
  };
  const arc = (i, r) => {
    const g = 1.5 * (Math.PI / 180);
    const s = a0(i) + g, e = a1(i) - g;
    return `M${c + Math.cos(s) * r},${c + Math.sin(s) * r} A${r},${r} 0 0 1 ${c + Math.cos(e) * r},${c + Math.sin(e) * r}`;
  };
  return (
    <div className="chart">
      <svg viewBox={`-80 -20 ${S + 160} ${S + 40}`} style={{ maxWidth: 600, margin: "0 auto" }} role="img" aria-label="Rueda de la vida">
        {[2, 4, 6, 8, 10].map((v) => <circle key={v} cx={c} cy={c} r={(R * v) / 10} fill="none" stroke={v === 10 ? AXIS : GRID} />)}
        {areas.map((a, i) => {
          const gap = a.imp - a.sat;
          const col = gap >= 4 ? NEG : gap >= 2 ? BRASS : POS;
          const mid = (a0(i) + a1(i)) / 2;
          const lx = c + Math.cos(mid) * (R + 18);
          const ly = c + Math.sin(mid) * (R + 18);
          const anchor = Math.abs(lx - c) < 14 ? "middle" : lx > c ? "start" : "end";
          return (
            <g key={a.key} onMouseMove={(e) => show(e, <><b>{a.label}</b>Satisfacción {a.sat}/10 · Importancia {a.imp}/10</>)} onMouseLeave={hide} style={{ cursor: "help" }}>
              <path d={wedge(i, (R * Math.max(0.3, a.sat)) / 10)} fill={col} fillOpacity=".55" />
              <path d={arc(i, (R * Math.max(0.3, a.imp)) / 10)} fill="none" stroke={INK} strokeWidth="2.5" strokeLinecap="round" />
              <text x={lx} y={ly} dy="0.35em" textAnchor={anchor} fill={TXT} fontSize="13">{a.label}</text>
            </g>
          );
        })}
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        <span><i style={{ "--c": POS }} />En equilibrio</span>
        <span><i style={{ "--c": BRASS }} />Brecha</span>
        <span><i style={{ "--c": NEG }} />Brecha grande</span>
        <span><i className="line" style={{ "--c": INK }} />Lo que te importa</span>
      </div>
      {node}
    </div>
  );
}

/* Globos: inflados por globo, cobrados o explotados, con el óptimo */
export function BartChart({ trials }) {
  const W = 620, H = 220, pad = 28, max = 64;
  const bw = (W - pad * 2) / trials.length;
  const Y = (v) => H - pad - (v / max) * (H - pad * 2);
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Inflados por globo">
        <line x1={pad} x2={W - pad} y1={Y(32)} y2={Y(32)} stroke={INK} strokeDasharray="5 4" opacity=".7" />
        <line x1={pad} x2={W - pad} y1={H - pad} y2={H - pad} stroke={AXIS} />
        {trials.map((t, i) => (
          <g key={i}>
            <rect x={pad + i * bw + 3} y={Y(t.pumps)} width={bw - 6} height={Math.max(1, H - pad - Y(t.pumps))} rx="3" fill={t.exploded ? NEG : POS} opacity={t.exploded ? 0.85 : 1} />
            <text x={pad + i * bw + bw / 2} y={H - 10} textAnchor="middle" fill={TXT_FAINT} fontSize="10">{i + 1}</text>
          </g>
        ))}
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        <span><i style={{ "--c": POS }} />Cobrado</span>
        <span><i style={{ "--c": NEG }} />Explotó</span>
        <span><i className="line" style={{ "--c": INK }} />Óptimo (32 inflados)</span>
      </div>
    </div>
  );
}

/* Evolución de las escalas entre repeticiones */
export function TrendLines({ history, scales }) {
  const keys = scales.slice(0, 4).map((s) => s.key);
  const colors = [BRASS, MID, POS, PREV];
  const W = 620, H = 200, pad = 32;
  const n = history.length;
  const X = (i) => pad + (n === 1 ? 0 : (i / (n - 1)) * (W - pad * 2));
  const Y = (v) => H - pad - (v / 100) * (H - pad * 2);
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Evolución entre repeticiones">
        {[0, 50, 100].map((v) => <line key={v} x1={pad} x2={W - pad} y1={Y(v)} y2={Y(v)} stroke={v === 50 ? AXIS : GRID} />)}
        {keys.map((k, j) => {
          const pts = history.map((h, i) => (h.scales[k] != null ? [X(i), Y(h.scales[k])] : null)).filter(Boolean);
          return (
            <g key={k}>
              <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={colors[j]} strokeWidth="2" strokeLinejoin="round" />
              {pts.map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r="3.5" fill={colors[j]} />)}
            </g>
          );
        })}
        {history.map((h, i) => <text key={h.id} x={X(i)} y={H - 8} textAnchor="middle" fill={TXT_FAINT} fontSize="10">{fmtDate(h.completed_at)}</text>)}
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        {scales.slice(0, 4).map((s, j) => <span key={s.key}><i className="line" style={{ "--c": colors[j] }} />{s.label}</span>)}
      </div>
    </div>
  );
}
