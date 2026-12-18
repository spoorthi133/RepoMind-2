import { useState } from "react";
import { post } from "../api";
import { Button, Card, ErrorBox, Loading, Notes, field } from "./ui";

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

  async function run() {
    setBusy(true); setError(""); setRes(null);
    try { setRes(await post("/recommend", { description: desc, language: lang || null })); }
    catch (e) { setError(e.message); }
    setBusy(false);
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
      {busy && <Loading text="Understanding your idea and searching GitHub" />}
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