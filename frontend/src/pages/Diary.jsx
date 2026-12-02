import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Lock, Mic, PenLine, Search, Sparkles } from "lucide-react";
import { api } from "../api.js";
import { CATEGORIES, KIND_ICON_LABEL, PERIODS } from "../lib.js";
import { Empty, Spinner, useToast } from "../ui.jsx";

const KIND_ICON = { question: Sparkles, story: PenLine, audio: Mic };

export default function Diary() {
  const [data, setData] = useState(null);
  const [cat, setCat] = useState("");
  const [kind, setKind] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const toast = useToast();

  useEffect(() => {
    const id = setTimeout(() => setQuery(q), 300);
    return () => clearTimeout(id);
  }, [q]);

  useEffect(() => {
    const p = new URLSearchParams({ limit: "200" });
    if (cat) p.set("category", cat);
    if (kind) p.set("kind", kind);
    if (query) p.set("q", query);
    api.get(`/api/entries?${p}`).then(setData).catch((e) => toast(e.message, "error"));
  }, [cat, kind, query, toast]);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Diario</h1>
          <p>Todo lo que le has contado al oráculo, cifrado en tu servidor.</p>
        </div>
        <Link className="btn btn-primary" to="/escribir?modo=relato"><PenLine size={16} /> Nueva entrada</Link>
      </header>

      <div className="filters">
        <div style={{ position: "relative" }}>
          <Search size={16} style={{ position: "absolute", left: 12, top: 13, color: "var(--faint)" }} />
          <input className="input" style={{ paddingLeft: 36 }} placeholder="Buscar en tus relatos" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar" />
        </div>
        <select className="select" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Área">
          <option value="">Todas las áreas</option>
          {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select className="select" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Tipo">
          <option value="">Todos los tipos</option>
          {Object.entries(KIND_ICON_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {data && <span className="muted small">{data.total} {data.total === 1 ? "entrada" : "entradas"}</span>}
      </div>

      {!data ? (
        <Spinner label="Descifrando…" />
      ) : data.items.length === 0 ? (
        <Empty
          title={query || cat || kind ? "Nada coincide" : "Tu diario está en blanco"}
          action={!(query || cat || kind) && <Link className="btn btn-primary" to="/escribir">Escribir la primera entrada</Link>}
        >
          {query || cat || kind ? "Prueba con otra búsqueda o quita los filtros." : "Empieza por una pregunta del oráculo: son cortas y van directas."}
        </Empty>
      ) : (
        <div className="entry-list">
          {data.items.map((e) => {
            const Icon = KIND_ICON[e.kind] || PenLine;
            const d = new Date(e.created_at.endsWith("Z") ? e.created_at : e.created_at + "Z");
            return (
              <Link key={e.id} to={`/diario/${e.id}`} className="entry-row">
                <div className="entry-date">
                  <b>{d.getDate()}</b>
                  <span>{d.toLocaleDateString("es-ES", { month: "short", year: "numeric" })}</span>
                </div>
                <div>
                  <h3 className="row" style={{ gap: 8 }}>
                    <Icon size={15} color="var(--brass-mark)" />
                    {e.title || e.question || e.excerpt.slice(0, 80)}
                    {e.private && <Lock size={13} className="lock" aria-label="Privada" />}
                  </h3>
                  <p>{e.summary || e.excerpt}</p>
                  <div className="chips">
                    <span className="tag">{CATEGORIES[e.category]}</span>
                    <span className="tag">{PERIODS[e.period]}</span>
                    {e.insight_labels?.map((i, k) => (
                      <span key={k} className={`tag tag-dot tag-${i.polarity === "positivo" ? "pos" : i.polarity === "negativo" ? "neg" : "neutro"}`}>{i.label}</span>
                    ))}
                    {!e.private && !e.analyzed && <span className="tag faint">Sin analizar</span>}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
