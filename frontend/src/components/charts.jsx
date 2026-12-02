// Gráficos SVG propios. Reglas: marcas finas, extremos redondeados de 4px, rejilla de 1px
// recesiva, textos en tintas de texto (nunca del color de la serie), tooltip al pasar.
import { useEffect, useMemo, useRef, useState } from "react";
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from "d3-force";
import { BIG5, BIG5_HINT, BRASS, CATEGORIES, CAT_SHORT, MID, NEG, NEUTRAL, POS, PREV, B5_COLORS, fmtDate, fmtDateTime } from "../lib.js";
import { useTooltip } from "../ui.jsx";
import { arcPath } from "./Astrolabe.jsx";

/* Ancho real del contenedor: los gráficos se dibujan a su tamaño para que el texto no se encoja */
function useWidth(fallback = 600) {
  const ref = useRef(null);
  const [w, setW] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}
const clip = (t, n) => (t.length > n ? t.slice(0, Math.max(1, n - 1)) + "…" : t);

const GRID = "#2b2650";
const AXIS = "#383263";
const TXT = "#aaa4cd";
const TXT_FAINT = "#7d77a7";
const SURFACE = "#1e1a3a";

/* Barra horizontal con extremo de datos redondeado (4px) y base recta */
function hbarPath(x0, y, w, h, r = 4) {
  if (w <= 0) return "";
  const rr = Math.min(r, w, h / 2);
  return `M${x0},${y} H${x0 + w - rr} Q${x0 + w},${y} ${x0 + w},${y + rr} V${y + h - rr} Q${x0 + w},${y + h} ${x0 + w - rr},${y + h} H${x0} Z`;
}
function hbarPathLeft(x0, y, w, h, r = 4) {
  if (w <= 0) return "";
  const rr = Math.min(r, w, h / 2);
  return `M${x0},${y} H${x0 - w + rr} Q${x0 - w},${y} ${x0 - w},${y + rr} V${y + h - rr} Q${x0 - w},${y + h} ${x0 - w + rr},${y + h} H${x0} Z`;
}

/* ---------------- Radar Big Five ---------------- */
export function Radar({ data, previous, measured }) {
  const { show, hide, node } = useTooltip();
  const [wrap, width] = useWidth(480);
  const fs = width < 460 ? 17 : 13;
  const traits = Object.keys(BIG5);
  const S = 420;
  const c = S / 2;
  const R = 140;
  const ang = (i) => (-90 + (360 / traits.length) * i) * (Math.PI / 180);
  const P = (i, v) => [c + Math.cos(ang(i)) * (R * v) / 100, c + Math.sin(ang(i)) * (R * v) / 100];
  const byT = Object.fromEntries(data.map((d) => [d.trait, d]));
  const poly = (src) => traits.map((t, i) => P(i, src[t] ?? 50).join(",")).join(" ");
  const cur = Object.fromEntries(traits.map((t) => [t, byT[t]?.score ?? 50]));

  return (
    <div className="chart" ref={wrap}>
      <svg viewBox={`-80 -10 ${S + 160} ${S + 20}`} style={{ maxWidth: 560, margin: "0 auto" }} role="img" aria-label="Radar de los cinco grandes rasgos de personalidad">
        {[25, 50, 75, 100].map((v) => (
          <polygon key={v} points={traits.map((_, i) => P(i, v).join(",")).join(" ")} fill="none" stroke={v === 50 ? AXIS : GRID} strokeWidth="1" />
        ))}
        {traits.map((t, i) => {
          const [x, y] = P(i, 100);
          const [lx, ly] = P(i, 124);
          const anchor = Math.abs(lx - c) < 10 ? "middle" : lx > c ? "start" : "end";
          return (
            <g key={t}>
              <line x1={c} y1={c} x2={x} y2={y} stroke={GRID} />
              <text x={lx} y={ly} dy="0.35em" textAnchor={anchor} fill={TXT} fontSize={fs}>{BIG5[t]}</text>
              <text x={lx} y={ly + fs + 4} dy="0.35em" textAnchor={anchor} fill="#efe8d8" fontSize={fs} fontWeight="600">{cur[t]}</text>
            </g>
          );
        })}
        {previous && (
          <polygon points={poly(previous)} fill="none" stroke={PREV} strokeWidth="2" strokeLinejoin="round" opacity=".9" />
        )}
        {measured && (
          <polygon points={poly(measured)} fill="none" stroke={MID} strokeWidth="2" strokeDasharray="6 4" strokeLinejoin="round" />
        )}
        <polygon points={poly(cur)} fill={BRASS} fillOpacity=".12" stroke={BRASS} strokeWidth="2" strokeLinejoin="round" />
        {traits.map((t, i) => {
          const [x, y] = P(i, cur[t]);
          const d = byT[t];
          return (
            <circle key={t} cx={x} cy={y} r="5" fill={BRASS} stroke={SURFACE} strokeWidth="2"
              onMouseMove={(e) => show(e, <><b>{BIG5[t]}: {cur[t]}/100</b>{BIG5_HINT[t]}.{d?.evidence ? ` ${d.evidence}` : ""}<br /><span style={{ color: TXT_FAINT }}>Confianza {d?.confidence}</span></>)}
              onMouseLeave={hide} style={{ cursor: "help" }}>
              <title>{`${BIG5[t]}: ${cur[t]}`}</title>
            </circle>
          );
        })}
      </svg>
      {(previous || measured) && (
        <div className="legend" style={{ justifyContent: "center" }}>
          <span><i className="line" style={{ "--c": BRASS }} />{measured ? "Lo que ve el oráculo" : "Ahora"}</span>
          {previous && <span><i className="line" style={{ "--c": PREV }} />Perfil anterior</span>}
          {measured && <span><i className="line" style={{ "--c": MID }} />Tu test (IPIP-NEO)</span>}
        </div>
      )}
      {node}
    </div>
  );
}

/* ---------------- Barras 0-100 ---------------- */
export function ScoreBars({ items, color = BRASS, labelWidth: lw = 170 }) {
  const { show, hide, node } = useTooltip();
  const [wrap, W] = useWidth(560);
  const labelWidth = Math.min(lw, Math.round(W * 0.4));
  const maxChars = Math.floor((labelWidth - 14) / 6.6);
  const rowH = 34;
  const barH = 12;
  const x0 = labelWidth;
  const w = W - x0 - 40;
  const H = items.length * rowH + 22;
  return (
    <div className="chart" ref={wrap}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label="Puntuaciones de 0 a 100">
        {[0, 50, 100].map((v) => (
          <g key={v}>
            <line x1={x0 + (w * v) / 100} x2={x0 + (w * v) / 100} y1={0} y2={H - 20} stroke={v === 50 ? AXIS : GRID} />
            <text x={x0 + (w * v) / 100} y={H - 4} textAnchor="middle" fill={TXT_FAINT} fontSize="11">{v}</text>
          </g>
        ))}
        {items.map((it, i) => {
          const y = i * rowH + (rowH - barH) / 2;
          return (
            <g key={it.label + i} onMouseMove={(e) => it.tip && show(e, it.tip)} onMouseLeave={hide}>
              <rect x={0} y={i * rowH} width={W} height={rowH} fill="transparent" />
              <text x={x0 - 12} y={y + barH / 2} dy="0.35em" textAnchor="end" fill={TXT} fontSize="13">{clip(it.label, maxChars)}</text>
              <rect x={x0} y={y} width={w} height={barH} rx="4" fill={GRID} opacity=".55" />
              <path d={hbarPath(x0, y, (w * it.value) / 100, barH)} fill={it.color || color} />
              <text x={x0 + (w * it.value) / 100 + 8} y={y + barH / 2} dy="0.35em" fill="#efe8d8" fontSize="12" fontWeight="600">{it.value}</text>
            </g>
          );
        })}
      </svg>
      {node}
    </div>
  );
}

/* ---------------- Balanza: fortalezas vs debilidades ---------------- */
export function Balance({ strengths, weaknesses }) {
  const { show, hide, node } = useTooltip();
  const rows = Math.max(strengths.length, weaknesses.length);
  const [wrap, width] = useWidth(960);
  const W = Math.min(960, width);
  const mid = W / 2;
  const half = mid - 30;
  const fs = W < 520 ? 12 : 13;
  const maxChars = Math.floor((mid - 14) / (fs * 0.52));
  const rowH = 46;
  const barH = 14;
  const H = rows * rowH + 64;
  const s = [...strengths].sort((a, b) => b.impact - a.impact);
  const wk = [...weaknesses].sort((a, b) => b.impact - a.impact);
  const sumS = s.reduce((t, x) => t + x.impact, 0);
  const sumW = wk.reduce((t, x) => t + x.impact, 0);
  const tilt = Math.max(-6, Math.min(6, (sumS - sumW) * 0.6));
  return (
    <div className="chart" ref={wrap}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} style={{ margin: "0 auto" }} role="img" aria-label="Fortalezas frente a debilidades por impacto">
        {/* el lado con más peso baja */}
        <g transform={`rotate(${tilt} ${mid} 14)`}>
          <line x1={mid - Math.min(120, mid - 20)} x2={mid + Math.min(120, mid - 20)} y1={14} y2={14} stroke={BRASS} strokeWidth="2" strokeLinecap="round" />
          <circle cx={mid - Math.min(120, mid - 20)} cy={14} r="4" fill={NEG} />
          <circle cx={mid + Math.min(120, mid - 20)} cy={14} r="4" fill={POS} />
        </g>
        <path d={`M${mid - 8},26 L${mid},10 L${mid + 8},26 Z`} fill={BRASS} />
        <text x={mid - 14} y={44} textAnchor="end" fill={TXT_FAINT} fontSize="11">En tu contra ({sumW})</text>
        <text x={mid + 14} y={44} fill={TXT_FAINT} fontSize="11">A tu favor ({sumS})</text>
        <line x1={mid} x2={mid} y1={50} y2={H} stroke={AXIS} />
        {Array.from({ length: rows }).map((_, i) => {
          const y = 56 + i * rowH;
          const a = wk[i];
          const b = s[i];
          return (
            <g key={i}>
              {a && (
                <g onMouseMove={(e) => show(e, <><b>{a.label}</b>{a.detail}{a.cost ? <><br /><span style={{ color: TXT_FAINT }}>Te cuesta: {a.cost}</span></> : null}</>)} onMouseLeave={hide}>
                  <rect x={0} y={y - 4} width={mid} height={rowH - 4} fill="transparent" />
                  <path d={hbarPathLeft(mid - 2, y + 16, (half * a.impact) / 10, barH)} fill={NEG} />
                  <text x={mid - 10} y={y + 6} textAnchor="end" fill="#efe8d8" fontSize={fs}>{clip(a.label, maxChars)}</text>
                </g>
              )}
              {b && (
                <g onMouseMove={(e) => show(e, <><b>{b.label}</b>{b.detail}</>)} onMouseLeave={hide}>
                  <rect x={mid} y={y - 4} width={mid} height={rowH - 4} fill="transparent" />
                  <path d={hbarPath(mid + 2, y + 16, (half * b.impact) / 10, barH)} fill={POS} />
                  <text x={mid + 10} y={y + 6} fill="#efe8d8" fontSize={fs}>{clip(b.label, maxChars)}</text>
                </g>
              )}
            </g>
          );
        })}
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        <span><i style={{ "--c": NEG }} />Debilidades (impacto 1-10)</span>
        <span><i style={{ "--c": POS }} />Fortalezas (impacto 1-10)</span>
      </div>
      {node}
    </div>
  );
}

/* ---------------- Rosa de áreas de vida ---------------- */
export function LifeRose({ areas }) {
  const { show, hide, node } = useTooltip();
  const [wrap, width] = useWidth(520);
  const fs = width < 460 ? 26 : 15;
  const cats = Object.keys(CATEGORIES).filter((c) => c !== "otros");
  const by = Object.fromEntries(areas.map((a) => [a.area, a]));
  const step = 360 / cats.length;
  const r0 = 50;
  const rMax = 230;
  const TREND = { sube: "va a mejor", baja: "va a peor", estable: "estable", desconocido: "tendencia desconocida" };
  return (
    <div className="chart" ref={wrap} style={{ maxWidth: 520, margin: "0 auto" }}>
      <svg viewBox="-70 -40 740 680" role="img" aria-label="Salud de cada área de vida, de 0 a 100">
        {[25, 50, 75, 100].map((v) => (
          <circle key={v} cx="300" cy="300" r={r0 + ((rMax - r0) * v) / 100} fill="none" stroke={v === 50 ? AXIS : GRID} />
        ))}
        {cats.map((c, i) => {
          const a = by[c];
          const a0 = i * step + 1;
          const a1 = (i + 1) * step - 1;
          const mid = i * step + step / 2;
          const rad = ((mid - 90) * Math.PI) / 180;
          const lx = 300 + Math.cos(rad) * (rMax + 30);
          const ly = 300 + Math.sin(rad) * (rMax + 30);
          const anchor = mid > 8 && mid < 172 ? "start" : mid > 188 && mid < 352 ? "end" : "middle";
          const r = a ? r0 + ((rMax - r0) * a.score) / 100 : r0 + 4;
          const fill = !a ? GRID : a.score >= 60 ? POS : a.score < 40 ? NEG : NEUTRAL;
          return (
            <g key={c} onMouseMove={(e) => show(e, a ? <><b>{CATEGORIES[c]}: {a.score}/100</b>{TREND[a.trend]}. {a.note}</> : <><b>{CATEGORIES[c]}</b>Sin datos suficientes.</>)} onMouseLeave={hide}>
              <path d={arcPath(r0, r, a0, a1)} fill={fill} opacity={a ? 0.9 : 0.6} />
              <path d={arcPath(r0, rMax, a0, a1)} fill="transparent" />
              <text x={lx} y={ly} dy="0.35em" textAnchor={anchor} fill={a ? TXT : TXT_FAINT} fontSize={fs}>{CAT_SHORT[c]}{a ? ` ${a.score}` : ""}</text>
            </g>
          );
        })}
        <circle cx="300" cy="300" r={r0 - 4} fill="#15122b" stroke={AXIS} />
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        <span><i style={{ "--c": POS }} />60 o más</span>
        <span><i style={{ "--c": NEUTRAL }} />40 a 59</span>
        <span><i style={{ "--c": NEG }} />Menos de 40</span>
      </div>
      {node}
    </div>
  );
}

/* ---------------- Evolución (líneas) ---------------- */
export function Evolution({ history }) {
  const { show, hide, node } = useTooltip();
  const traits = Object.keys(BIG5);
  const [wrap, width] = useWidth(1000);
  const W = Math.min(1000, width);
  const H = W < 600 ? 240 : 320;
  const m = { l: 34, r: W < 600 ? 16 : 140, t: 14, b: 32 };
  const iw = W - m.l - m.r;
  const ih = H - m.t - m.b;
  const n = history.length;
  const X = (i) => m.l + (n === 1 ? iw / 2 : (iw * i) / (n - 1));
  const Y = (v) => m.t + ih - (ih * v) / 100;
  const [hover, setHover] = useState(null);
  // etiquetas finales sin solaparse: si dos quedan a menos de 14px, se apoyan en la leyenda
  const ends = traits.map((t) => ({ t, y: Y(history[n - 1].big_five[t] ?? 50) })).sort((a, b) => a.y - b.y);
  const crowded = W < 600 || ends.some((e, i) => i > 0 && e.y - ends[i - 1].y < 14);
  return (
    <div className="chart" ref={wrap}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label="Evolución de los cinco grandes rasgos entre versiones del perfil"
        onMouseLeave={() => { setHover(null); hide(); }}>
        {[0, 25, 50, 75, 100].map((v) => (
          <g key={v}>
            <line x1={m.l} x2={m.l + iw} y1={Y(v)} y2={Y(v)} stroke={v === 50 ? AXIS : GRID} />
            <text x={m.l - 8} y={Y(v)} dy="0.35em" textAnchor="end" fill={TXT_FAINT} fontSize="11">{v}</text>
          </g>
        ))}
        {history.map((h, i) => {
          const sameDay = history.some((o, k) => k !== i && fmtDate(o.created_at) === fmtDate(h.created_at));
          // con muchas versiones solo se rotulan la primera, la última y algunas intermedias
          const every = Math.ceil(n / 8);
          if (i % every !== 0 && i !== n - 1) return null;
          return (
            <text key={h.id} x={X(i)} y={H - 8} textAnchor={n === 1 ? "middle" : i === 0 ? "start" : i === n - 1 ? "end" : "middle"} fill={TXT_FAINT} fontSize="12">
              {sameDay ? fmtDateTime(h.created_at) : fmtDate(h.created_at)}
            </text>
          );
        })}
        {hover !== null && <line x1={X(hover)} x2={X(hover)} y1={m.t} y2={m.t + ih} stroke={AXIS} />}
        {traits.map((t) => (
          <g key={t}>
            <polyline fill="none" stroke={B5_COLORS[t]} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round"
              points={history.map((h, i) => `${X(i)},${Y(h.big_five[t] ?? 50)}`).join(" ")} />
            <circle cx={X(n - 1)} cy={Y(history[n - 1].big_five[t] ?? 50)} r="4" fill={B5_COLORS[t]} stroke={SURFACE} strokeWidth="2" />
            {!crowded && (
              <text x={X(n - 1) + 10} y={Y(history[n - 1].big_five[t] ?? 50)} dy="0.35em" fill={TXT} fontSize="12">{BIG5[t]}</text>
            )}
          </g>
        ))}
        {history.map((h, i) => (
          <rect key={h.id} x={X(i) - iw / Math.max(1, n - 1) / 2} y={m.t} width={iw / Math.max(1, n - 1)} height={ih} fill="transparent"
            onMouseMove={(e) => {
              setHover(i);
              show(e, <><b>{fmtDate(h.created_at)} ({h.entry_count} relatos)</b>{traits.map((t) => <div key={t}>{BIG5[t]}: {h.big_five[t] ?? "—"}</div>)}</>);
            }} />
        ))}
      </svg>
      <div className="legend">
        {traits.map((t) => <span key={t}><i className="line" style={{ "--c": B5_COLORS[t] }} />{BIG5[t]}</span>)}
      </div>
      {node}
    </div>
  );
}

/* ---------------- Constelación (grafo de fuerzas) ---------------- */
// Color = a favor / en contra / neutro (3 tonos validados en todos los pares); forma = tipo.
const NODE_STYLE = {
  fortaleza: { color: POS, label: "Fortaleza", shape: "circle" },
  valor: { color: POS, label: "Valor", shape: "square" },
  debilidad: { color: NEG, label: "Debilidad", shape: "circle" },
  miedo: { color: NEG, label: "Miedo", shape: "triangle" },
  patron: { color: MID, label: "Patrón", shape: "diamond" },
};
const REL_LABEL = { alimenta: "alimenta", frena: "frena", compensa: "compensa", nace_de: "nace de", choca_con: "choca con" };

function Shape({ shape, r, fill }) {
  if (shape === "diamond") return <rect x={-r} y={-r} width={r * 2} height={r * 2} transform="rotate(45)" fill={fill} stroke={SURFACE} strokeWidth="2" rx="2" />;
  if (shape === "triangle") return <path d={`M0,${-r * 1.2} L${r * 1.1},${r * 0.8} L${-r * 1.1},${r * 0.8} Z`} fill={fill} stroke={SURFACE} strokeWidth="2" strokeLinejoin="round" />;
  if (shape === "square") return <rect x={-r * 0.85} y={-r * 0.85} width={r * 1.7} height={r * 1.7} rx="3" fill={fill} stroke={SURFACE} strokeWidth="2" />;
  return <circle r={r} fill={fill} stroke={SURFACE} strokeWidth="2" />;
}

export function Constellation({ profile }) {
  const { show, hide, node: tipNode } = useTooltip();
  const [focus, setFocus] = useState(null);
  const [wrap, width] = useWidth(1000);
  const narrow = width < 640;
  const W = narrow ? width : Math.min(1000, width);
  const total = profile.strengths.length + profile.weaknesses.length + profile.patterns.length + profile.fears.length + profile.values.length;
  const H = narrow ? Math.max(640, total * 64) : 600;
  const graph = useMemo(() => {
    const nodes = [];
    const key = (s) => s.trim().toLowerCase();
    const seen = new Map();
    const add = (type, label, size, detail) => {
      if (!label || seen.has(key(label))) return;
      const n = { id: key(label), type, label, size, detail };
      seen.set(n.id, n);
      nodes.push(n);
    };
    profile.strengths.forEach((x) => add("fortaleza", x.label, 6 + x.impact, x.detail));
    profile.weaknesses.forEach((x) => add("debilidad", x.label, 6 + x.impact, x.detail));
    profile.patterns.forEach((x) => add("patron", x.label, 10, `${x.trigger} → ${x.behavior} → ${x.consequence}`));
    profile.fears.forEach((x) => add("miedo", x.label, 10, x.how_it_shows));
    profile.values.forEach((x) => add("valor", x.label, 5 + x.weight / 12, x.lived === "declarado" ? "Valor declarado, poco vivido" : x.lived === "vivido" ? "Valor que se nota en tus actos" : "Declarado y vivido"));
    const links = profile.constellation_links
      .map((l) => ({ source: key(l.from), target: key(l.to), relation: l.relation }))
      .filter((l) => seen.has(l.source) && seen.has(l.target));
    return { nodes, links };
  }, [profile]);

  const [pos, setPos] = useState(null);
  const simRef = useRef(null);
  useEffect(() => {
    const nodes = graph.nodes.map((n) => ({ ...n }));
    const links = graph.links.map((l) => ({ ...l }));
    const sim = forceSimulation(nodes)
      .force("link", forceLink(links).id((d) => d.id).distance(95).strength(0.5))
      .force("charge", forceManyBody().strength(-320))
      .force("center", forceCenter(W / 2, H / 2))
      .force("x", forceX(W / 2).strength(narrow ? 0.12 : 0.05))
      .force("y", forceY(H / 2).strength(narrow ? 0.03 : 0.08))
      // las etiquetas son anchas: el radio de colisión crece con su longitud
      .force("collide", forceCollide().radius((d) => Math.max(d.size + 22, Math.min(narrow ? 18 : 26, d.label.length) * 3.6)).iterations(3))
      .stop();
    for (let i = 0; i < 320; i++) sim.tick();
    nodes.forEach((n) => {
      const pad = narrow ? 60 : 90;
      n.x = Math.max(pad, Math.min(W - pad, n.x));
      n.y = Math.max(30, Math.min(H - 48, n.y));
    });
    simRef.current = sim;
    setPos({ nodes, links });
  }, [graph, W, H]);

  if (!pos) return <div className="chart" ref={wrap} style={{ minHeight: 300 }} />;
  const neighbors = new Set();
  if (focus) {
    neighbors.add(focus);
    pos.links.forEach((l) => {
      if (l.source.id === focus) neighbors.add(l.target.id);
      if (l.target.id === focus) neighbors.add(l.source.id);
    });
  }
  const dim = (id) => focus && !neighbors.has(id);

  return (
    <div className="chart" ref={wrap}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label="Constelación: cómo se conectan tus fortalezas, debilidades, patrones, miedos y valores">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill={TXT_FAINT} />
          </marker>
        </defs>
        {pos.links.map((l, i) => {
          const dx = l.target.x - l.source.x;
          const dy = l.target.y - l.source.y;
          const d = Math.hypot(dx, dy) || 1;
          const pad = l.target.size + 6;
          const x2 = l.target.x - (dx / d) * pad;
          const y2 = l.target.y - (dy / d) * pad;
          const on = focus && (l.source.id === focus || l.target.id === focus);
          return (
            <g key={i} opacity={focus ? (on ? 1 : 0.12) : 0.55}>
              <line x1={l.source.x} y1={l.source.y} x2={x2} y2={y2} stroke={l.relation === "frena" || l.relation === "choca_con" ? "#7a3240" : "#4a4570"} strokeWidth={on ? 2 : 1.25} markerEnd="url(#arrow)" />
              {on && (
                <text x={(l.source.x + l.target.x) / 2} y={(l.source.y + l.target.y) / 2 - 6} textAnchor="middle" fill={TXT} fontSize="11">{REL_LABEL[l.relation]}</text>
              )}
            </g>
          );
        })}
        {pos.nodes.map((n) => {
          const st = NODE_STYLE[n.type];
          return (
            <g key={n.id} transform={`translate(${n.x},${n.y})`} opacity={dim(n.id) ? 0.2 : 1} style={{ cursor: "pointer" }}
              tabIndex={0} role="button" aria-label={`${st.label}: ${n.label}`}
              onClick={() => setFocus(focus === n.id ? null : n.id)}
              onKeyDown={(e) => e.key === "Enter" && setFocus(focus === n.id ? null : n.id)}
              onMouseMove={(e) => show(e, <><b>{n.label}</b><span style={{ color: TXT_FAINT }}>{st.label}</span><br />{n.detail}</>)}
              onMouseLeave={hide}>
              <Shape shape={st.shape} r={n.size} fill={st.color} />
              <text y={n.size + 15} textAnchor="middle" fill="#efe8d8" fontSize="13" stroke={SURFACE} strokeWidth="4" paintOrder="stroke">{clip(n.label, narrow ? 18 : 26)}</text>
            </g>
          );
        })}
      </svg>
      <div className="legend" style={{ justifyContent: "center" }}>
        {Object.values(NODE_STYLE).map((s) => (
          <span key={s.label}><i style={{
            "--c": s.color, borderRadius: s.shape === "circle" ? "50%" : s.shape === "diamond" ? 1 : 2,
            transform: s.shape === "diamond" ? "rotate(45deg) scale(.85)" : undefined,
            clipPath: s.shape === "triangle" ? "polygon(50% 0, 100% 100%, 0 100%)" : undefined,
          }} />{s.label}</span>
        ))}
        <span className="faint">Pulsa un nodo para ver sus conexiones</span>
      </div>
      {tipNode}
    </div>
  );
}
