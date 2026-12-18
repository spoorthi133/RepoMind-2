import { useState } from "react";
import { post } from "../api";
import { Button, Card, ErrorBox, Loading, Notes, field } from "./ui";

const COLORS = {
  Critical: "bg-red-600", High: "bg-orange-500", Medium: "bg-amber-500", Low: "bg-sky-500", Informational: "bg-slate-400",
};

export default function Issues({ repoUrl }) {
  const [min, setMin] = useState("Low");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [res, setRes] = useState(null);

  async function run() {
    setBusy(true); setError(""); setRes(null);
    try { setRes(await post("/repos/issues", { url: repoUrl, min_severity: min })); }
    catch (e) { setError(e.message); }
    setBusy(false);
  }

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap gap-2">
          <select className={`${field} sm:w-48`} value={min} onChange={(e) => setMin(e.target.value)}>
            {Object.keys(COLORS).map((s) => <option key={s}>{s}</option>)}
          </select>
          <Button onClick={run} disabled={busy || !repoUrl}>Scan for potential issues</Button>
        </div>
        <p className="mt-2 text-xs text-slate-500">Shows this severity and above. Static analysis can miss problems and report false positives.</p>
      </Card>
      {busy && <Loading text="Scanning" />}
      <ErrorBox error={error} />
      {res && (
        <>
          <Card className="flex flex-wrap items-center gap-2 text-sm">
            <b>{res.total} issue(s)</b> in {res.scanned_files} files:
            {Object.entries(res.counts).map(([k, v]) => (
              <span key={k} className={`rounded px-2 py-0.5 text-xs text-white ${COLORS[k]}`}>{k} {v}</span>
            ))}
          </Card>
          {res.issues.map((i, n) => (
            <Card key={n}>
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded px-2 py-0.5 text-xs text-white ${COLORS[i.severity]}`}>{i.severity}</span>
                <b className="text-sm">{i.title}</b>
                <code className="text-xs text-slate-500">{i.file}{i.line ? `:${i.line}` : ""}</code>
              </div>
              <p className="mt-1 text-sm">{i.description}</p>
              <p className="mt-1 text-xs text-slate-600"><b>Impact:</b> {i.impact}</p>
              <p className="mt-1 text-xs text-emerald-700"><b>Fix:</b> {i.suggestion}</p>
              {i.example && <pre className="mt-2 overflow-auto rounded bg-slate-100 p-2 text-xs">{i.example}</pre>}
            </Card>
          ))}
          <Notes notes={res.notes} />
        </>
      )}
    </div>
  );
}