import { useEffect, useState } from "react";
import { postStream } from "../api";
import { Button, Card, ErrorBox, Notes, field } from "./ui";

const List = ({ title, items, color }) =>
  items?.length ? (
    <div className="mt-2 text-xs">
      <b className={color}>{title}</b>
      <ul className="list-disc pl-5 text-slate-600">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>
    </div>
  ) : null;

export default function Recommend({ onUse }) {
  const [desc, setDesc] = useState("");
  const [lang, setLang] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [res, setRes] = useState(null);
  const [log, setLog] = useState([]);
  const [secs, setSecs] = useState(0);
  const [showLog, setShowLog] = useState(true);

  useEffect(() => {
    if (!busy) return;
    const t = setInterval(() => setSecs((x) => x + 1), 1000);
    return () => clearInterval(t);
  }, [busy]);

  async function run() {
    setBusy(true); setError(""); setRes(null); setLog([]); setSecs(0); setShowLog(true);
    const start = Date.now();
    let failed = false;
    try {
      await postStream("/recommend/stream", { description: desc, language: lang || null }, (ev) => {
        if (ev.type === "progress") setLog((l) => [...l, { t: Math.round((Date.now() - start) / 1000), msg: ev.message }]);
        else if (ev.type === "result") setRes(ev.data);
        else if (ev.type === "error") { failed = true; setError(ev.message); }
      });
    } catch (e) { failed = true; setError(e.message); }
    setBusy(false);
    if (!failed) setShowLog(false); // collapse when done; stays open if something failed
  }

  return (
    <div className="space-y-4">
      <Card>
        <h2 className="mb-2 font-semibold">Describe the project you want to build</h2>
        <textarea className={field} rows={4} value={desc} onChange={(e) => setDesc(e.target.value)}
          placeholder="I want to build an AI-powered PDF question-answering chatbot using RAG" />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input className={`${field} sm:w-56`} placeholder="Preferred language (optional)" value={lang} onChange={(e) => setLang(e.target.value)} />
          <Button onClick={run} disabled={busy || desc.trim().length < 15}>Find similar repositories</Button>
        </div>
        <p className="mt-1 text-xs text-slate-500">Repos are matched by concept. Language is only a soft preference, not a filter.</p>
      </Card>

      {(busy || log.length > 0) && (
        <Card className="text-sm">
          <button onClick={() => setShowLog(!showLog)} aria-expanded={showLog} className="flex w-full items-center justify-between text-left">
            <b className="flex items-center gap-2">
              <span className={`inline-block text-xs text-slate-400 transition-transform ${showLog ? "rotate-90" : ""}`}>▶</span>
              {busy ? "Working on it..." : "How I searched"}
            </b>
            {busy && <span className="text-xs text-slate-400">{secs}s elapsed</span>}
          </button>
          {!showLog && log.length > 0 && <p className="mt-1 truncate text-xs text-slate-500">{log[log.length - 1].msg}</p>}
          {showLog && (
            <>
              <ul className="mt-2 space-y-1 font-mono text-xs text-slate-600">
                {log.map((l, i) => {
                  const last = busy && i === log.length - 1;
                  return (
                    <li key={i} className="flex gap-2">
                      <span className="w-8 shrink-0 text-slate-400">{l.t}s</span>
                      {last ? <span className="mt-0.5 h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
                            : <span className="text-emerald-600">✓</span>}
                      <span>{l.msg}</span>
                    </li>
                  );
                })}
                {busy && log.length === 0 && <li className="text-slate-400">Starting...</li>}
              </ul>
              {busy && <p className="mt-2 text-xs text-slate-400">Each step appears as it finishes. The AI judging step can take 20-60 seconds.</p>}
            </>
          )}
        </Card>
      )}

      <ErrorBox error={error} />
      {res && (
        <>
          <Card className="text-sm">
            <b>Understood:</b> {res.requirements.objective}
            <div className="mt-1 text-slate-500">Modules: {res.requirements.modules.join(" · ")}</div>
            {res.queries_used?.length > 0 && (
              <details className="mt-1 text-xs text-slate-500">
                <summary className="cursor-pointer">Searches I ran</summary>
                {res.queries_used.join(" · ")}
              </details>
            )}
            <Notes notes={res.notes} />
          </Card>
          {res.message && <ErrorBox error={res.message} />}
          {res.recommendations.map((r) => (
            <Card key={r.full_name}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <a href={r.url} target="_blank" rel="noreferrer" className="font-semibold text-indigo-700 hover:underline">{r.full_name}</a>
                <span className="text-xs text-slate-500">
                  {r.concept_score != null && <b className="mr-2 rounded bg-emerald-100 px-2 py-0.5 text-emerald-800">Concept match {r.concept_score}/10</b>}
                  {r.language} · ★ {r.stars}
                </span>
              </div>
              <p className="mt-1 text-sm text-slate-600">{r.description}</p>
              <p className="mt-2 text-sm"><b>Why it's similar:</b> {r.why_it_helps}</p>
              <List title="You could reuse" items={r.reusable} color="text-emerald-700" />
              <List title="Missing for your idea" items={r.missing} color="text-amber-700" />
              <List title="Limitations" items={r.limitations} color="text-slate-700" />
              <div className="mt-3"><Button onClick={() => onUse(r.url)}>Use this repo</Button></div>
            </Card>
          ))}
        </>
      )}
    </div>
  );
}