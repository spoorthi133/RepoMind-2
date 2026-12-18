import { useEffect, useRef, useState } from "react";
import mermaid from "mermaid";
import { post } from "../api";
import { Button, Card, ErrorBox, Loading, Notes, field } from "./ui";

mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "default" });
const TYPES = [["call_graph", "Function call graph"], ["class_diagram", "Class diagram"], ["module_deps", "Module dependencies"]];

export default function Diagrams({ repoUrl }) {
  const [type, setType] = useState("call_graph");
  const [focus, setFocus] = useState("");
  const [simple, setSimple] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [res, setRes] = useState(null);
  const box = useRef(null);

  async function run() {
    setBusy(true); setError(""); setRes(null);
    try { setRes(await post("/repos/diagram", { url: repoUrl, type, focus: focus || null, max_nodes: 30 , simple})); }
    catch (e) { setError(e.message); }
    setBusy(false);
  }

  useEffect(() => {
    if (!res?.mermaid || !box.current) return;
    box.current.innerHTML = "";
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: document.documentElement.classList.contains("dark") ? "dark" : "default",
    });
    mermaid.render("d" + Date.now(), res.mermaid)
      .then(({ svg }) => { box.current.innerHTML = svg; })
      .catch((e) => setError("Mermaid could not draw this diagram: " + (e.message || e)));
  }, [res]);
  
  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap gap-2">
          <select className={`${field} sm:w-56`} value={type} onChange={(e) => setType(e.target.value)}>
            {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <input className={`${field} sm:w-64`} placeholder="Focus on a function, class or file (optional)" value={focus} onChange={(e) => setFocus(e.target.value)} />
          <Button onClick={run} disabled={busy || !repoUrl}>Generate diagram</Button>
        </div>
        <label className="mt-2 flex items-center gap-2 text-xs text-slate-600">
        <input type="checkbox" checked={simple} onChange={(e) => setSimple(e.target.checked)} />
        Simplified view (group methods into classes and files into folders; untick for full detail)
      </label>
        {!repoUrl && <p className="mt-2 text-xs text-slate-500">Enter a repository URL at the top first.</p>}
      </Card>
      {busy && <Loading text="Analyzing repository" />}
      <ErrorBox error={error} />
      {res && (
        <Card>
          {res.mermaid ? <div ref={box} className="overflow-auto" /> : <p className="text-sm text-slate-500">Nothing to draw.</p>}
          {res.explanation.length > 0 && (
            <details className="mt-3 text-sm" open>
              <summary className="cursor-pointer font-medium">Explanation</summary>
              <ul className="mt-1 list-disc space-y-1 pl-5">{res.explanation.map((e, i) => <li key={i}>{e}</li>)}</ul>
            </details>
          )}
          {res.mermaid && (
            <details className="mt-2 text-xs">
              <summary className="cursor-pointer text-slate-500">Mermaid source</summary>
              <pre className="mt-1 overflow-auto rounded bg-slate-100 p-2">{res.mermaid}</pre>
            </details>
          )}
          <Notes notes={res.notes} />
        </Card>
      )}
    </div>
  );
}