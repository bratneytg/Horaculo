import { useEffect, useMemo, useState } from "react";
import { CATEGORIES, CAT_SHORT, prefersReducedMotion } from "../lib.js";
import { useTooltip } from "../ui.jsx";

// Geometría: ángulos en grados, 0 arriba, sentido horario.
const C = 300;
const rad = (deg) => ((deg - 90) * Math.PI) / 180;
const pt = (r, deg) => [C + r * Math.cos(rad(deg)), C + r * Math.sin(rad(deg))];

export function arcPath(r0, r1, a0, a1) {
  const large = a1 - a0 > 180 ? 1 : 0;
  const [x0, y0] = pt(r1, a0);
  const [x1, y1] = pt(r1, a1);
  const [x2, y2] = pt(r0, a1);
  const [x3, y3] = pt(r0, a0);
  return `M${x0},${y0} A${r1},${r1} 0 ${large} 1 ${x1},${y1} L${x2},${y2} A${r0},${r0} 0 ${large} 0 ${x3},${y3} Z`;
}

// Rampa secuencial de latón (un solo tono, de apagado a brillante)
const RAMP = ["#5c4b2c", "#7d6130", "#9d7a3c", "#bf954d", "#e2bd74"];
const bucket = (n) => (n <= 0 ? -1 : n === 1 ? 0 : n <= 3 ? 1 : n <= 6 ? 2 : n <= 10 ? 3 : 4);

export default function Astrolabe({ byCategory = {}, activity = {}, level, onSelect }) {
  const cats = Object.keys(CATEGORIES).filter((c) => c !== "otros");
  const step = 360 / cats.length;
  const { show, hide, node } = useTooltip();

  // El área con menos relatos es hacia donde apunta la alidada
  const target = useMemo(() => {
    let best = cats[0];
    for (const c of cats) if ((byCategory[c] || 0) < (byCategory[best] || 0)) best = c;
    return best;
  }, [byCategory]); // eslint-disable-line react-hooks/exhaustive-deps
  const targetAngle = cats.indexOf(target) * step + step / 2;
  const [angle, setAngle] = useState(prefersReducedMotion() ? targetAngle : targetAngle - 140);
  useEffect(() => {
    const id = requestAnimationFrame(() => setAngle(targetAngle));
    return () => cancelAnimationFrame(id);
  }, [targetAngle]);

  // Últimos 56 días de actividad
  const days = useMemo(() => {
    const out = [];
    const today = new Date();
    for (let i = 55; i >= 0; i--) {
      const d = new Date(today);
      d.setDate(today.getDate() - i);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      out.push({ key, n: activity[key] || 0, d });
    }
    return out;
  }, [activity]);

  const xpFrac = level?.progress ?? 0;
  const ticks = Array.from({ length: 72 }, (_, i) => i * 5);

  return (
    <div className="astro-wrap">
      <svg viewBox="-110 -60 820 720" role="img" aria-label="Astrolabio: relatos por área de vida, actividad de los últimos 56 días y nivel">
        <defs>
          <radialGradient id="astro-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#2b2550" stopOpacity="1" />
            <stop offset="70%" stopColor="#1e1a3a" stopOpacity=".6" />
            <stop offset="100%" stopColor="#15122b" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx={C} cy={C} r={300} fill="url(#astro-glow)" />

        <g className="astro-draw" style={{ transformOrigin: "300px 300px" }}>
          {/* Limbo graduado */}
          <circle cx={C} cy={C} r={270} fill="none" stroke="#383263" />
          <circle cx={C} cy={C} r={258} fill="none" stroke="#2b2650" />
          {ticks.map((a) => {
            const long = a % 30 === 0;
            const [x0, y0] = pt(long ? 256 : 262, a);
            const [x1, y1] = pt(270, a);
            return <line key={a} x1={x0} y1={y0} x2={x1} y2={y1} stroke={long ? "#bf954d" : "#4a4570"} strokeWidth={long ? 1.5 : 1} />;
          })}

          {/* Anillo de áreas de vida */}
          {cats.map((c, i) => {
            const a0 = i * step + 0.8;
            const a1 = (i + 1) * step - 0.8;
            const n = byCategory[c] || 0;
            const b = bucket(n);
            const mid = i * step + step / 2;
            const [lx, ly] = pt(288, mid);
            const anchor = mid > 8 && mid < 172 ? "start" : mid > 188 && mid < 352 ? "end" : "middle";
            const act = () => onSelect?.(c);
            return (
              <g
                key={c}
                className="astro-sector"
                tabIndex={0}
                role="button"
                aria-label={`${CATEGORIES[c]}: ${n} ${n === 1 ? "relato" : "relatos"}. Escribir sobre esto`}
                onClick={act}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), act())}
                onMouseMove={(e) => show(e, <><b>{CATEGORIES[c]}</b>{n} {n === 1 ? "relato" : "relatos"}. Pulsa para escribir.</>)}
                onMouseLeave={hide}
              >
                <path d={arcPath(196, 246, a0, a1)} fill={b < 0 ? "#1b1834" : RAMP[b]} stroke={b < 0 ? "#383263" : "none"} strokeWidth="1" />
                <text x={lx} y={ly} dy="0.35em" textAnchor={anchor} className="astro-label" style={c === target ? { fill: "#e2bd74" } : undefined}>
                  {CAT_SHORT[c]}
                </text>
              </g>
            );
          })}

          {/* Anillo de actividad (56 días) */}
          <circle cx={C} cy={C} r={150} fill="none" stroke="#2b2650" />
          {days.map((d, i) => {
            const a = (i / days.length) * 360 + 360 / days.length / 2;
            const len = d.n ? Math.min(34, 10 + d.n * 8) : 3;
            const [x0, y0] = pt(152, a);
            const [x1, y1] = pt(152 + len, a);
            return (
              <line key={d.key} x1={x0} y1={y0} x2={x1} y2={y1} stroke={d.n ? "#e2bd74" : "#383263"} strokeWidth={d.n ? 3 : 2} strokeLinecap="round">
                <title>{`${d.d.toLocaleDateString("es-ES", { day: "numeric", month: "short" })}: ${d.n} ${d.n === 1 ? "entrada" : "entradas"}`}</title>
              </line>
            );
          })}

          {/* Nivel: arco de experiencia */}
          <circle cx={C} cy={C} r={122} fill="none" stroke="#2b2650" strokeWidth="6" />
          {xpFrac > 0 && (
            <path
              d={xpFrac >= 0.999
                ? `M${C},${C - 122} A122,122 0 1 1 ${C - 0.01},${C - 122}`
                : `M${pt(122, 0).join(",")} A122,122 0 ${xpFrac > 0.5 ? 1 : 0} 1 ${pt(122, xpFrac * 360).join(",")}`}
              fill="none" stroke="#bf954d" strokeWidth="6" strokeLinecap="round"
            />
          )}
        </g>

        {/* Alidada: apunta al área más oscura */}
        <g className="astro-alidade" style={{ transform: `rotate(${angle}deg)`, transformOrigin: "300px 300px" }} aria-hidden="true">
          <line x1={C} y1={C + 108} x2={C} y2={C - 188} stroke="#efe8d8" strokeWidth="1.5" />
          <path d={`M${C - 7},${C - 180} L${C},${C - 196} L${C + 7},${C - 180} Z`} fill="#efe8d8" />
          <circle cx={C} cy={C + 108} r="4" fill="none" stroke="#efe8d8" strokeWidth="1.5" />
        </g>

        {/* Centro */}
        <circle cx={C} cy={C} r={92} fill="#15122b" stroke="#383263" />
        <text x={C} y={C - 12} textAnchor="middle" className="astro-center-num" fontSize="62">{level?.level ?? 1}</text>
        <text x={C} y={C + 24} textAnchor="middle" fill="#e2bd74" fontSize="17" fontFamily="Marcellus, serif">{level?.name ?? "Neófito"}</text>
        <text x={C} y={C + 48} textAnchor="middle" fill="#7d77a7" fontSize="12">
          {level ? `${level.xp} XP${level.next_threshold ? ` de ${level.next_threshold}` : ""}` : ""}
        </text>
      </svg>
      {node}
    </div>
  );
}

export { CATEGORIES };
