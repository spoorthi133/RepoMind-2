import { useState } from "react";
import { post } from "../api";
import Answer from "./Answer";
import { Button, Card, ErrorBox, field } from "./ui";

const SUGGESTED = ["Where does execution start?", "Explain this project like I am a beginner", "How are the main modules connected?"];

export default function Chat({ repoUrl }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [flow, setFlow] = useState(false);
  const [sid, setSid] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(message) {
    if (!message.trim()) return;
    setMsgs((m) => [...m, { role: "user", text: message }]);
    setText(""); setBusy(true); setError("");
    try {
      const r = await post("/chat", { url: repoUrl, message, session_id: sid, mode: flow ? "execution_flow" : "ask" });
      setSid(r.session_id);
      setMsgs((m) => [...m, { role: "assistant", text: r.answer, sources: r.sources }]);
    } catch (e) { setError(e.message); }
    setBusy(false);
  }

  return (
    <div className="space-y-3">
      {!repoUrl && <ErrorBox error="Enter a repository URL at the top first." />}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED.map((q) => (
          <button key={q} disabled={!repoUrl || busy} onClick={() => send(q)}
            className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs hover:bg-slate-100 disabled:opacity-50">{q}</button>
        ))}
      </div>
      <div className="space-y-3">
        {msgs.map((m, i) => (
          <Card key={i} className={m.role === "user" ? "bg-indigo-50" : ""}>
            <div className="mb-1 text-xs font-semibold text-slate-500">{m.role === "user" ? "You" : "RepoMind"}</div>
                    {m.role === "user" ? <div className="whitespace-pre-wrap text-sm">{m.text}</div> : <Answer text={m.text} sources={m.sources} />}
        {m.sources?.length > 0 && (
            <details className="mt-3 border-t border-slate-100 pt-2">
                <summary className="cursor-pointer text-xs font-medium text-slate-500">Sources ({m.sources.length})</summary>
                <ul className="mt-1 space-y-0.5 text-xs text-slate-600">
                  {m.sources.map((s) => (
                    <li key={s.n}><span className="font-semibold text-indigo-700">{s.n}</span> <code>{s.file}:L{s.line_start}-L{s.line_end}</code> <span className="text-slate-400">{s.kind} {s.name}</span></li>
                  ))}
                </ul>
              </details>
            )}
          </Card>
        ))}
        {busy && <p className="animate-pulse text-sm text-slate-500">Thinking... (the first question indexes the repo and can take up to a minute)</p>}
      </div>
      <ErrorBox error={error} />
      <Card>
        <textarea className={field} rows={2} value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(text); } }}
          placeholder="Ask about the repository... (Enter to send)" />
        <div className="mt-2 flex items-center justify-between">
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={flow} onChange={(e) => setFlow(e.target.checked)} /> Explain execution flow step by step
          </label>
          <Button onClick={() => send(text)} disabled={busy || !repoUrl}>Send</Button>
        </div>
      </Card>
    </div>
  );
}