import { useEffect, useState } from "react";
import Home from "./components/Home.jsx";
import Recommend from "./components/Recommend.jsx";
import Diagrams from "./components/Diagrams.jsx";
import Chat from "./components/Chat.jsx";
import Issues from "./components/Issues.jsx";
import { Button, Card, PageHeader, field } from "./components/ui.jsx";

const NAV = [
  { id: "home", icon: "🏠", label: "Home" },
  { id: "find", icon: "🔎", label: "Find repos", title: "Find similar repositories", desc: "Describe your idea. RepoMind finds repos that solve a similar problem, in any language." },
  { id: "chat", icon: "💬", label: "Chat", needsRepo: true, title: "Ask about a repository", desc: "Answers are grounded in the code and cite file and line numbers." },
  { id: "diagrams", icon: "🗺️", label: "Diagrams", needsRepo: true, title: "Visual maps", desc: "Call graph, classes and module dependencies. Start with the simplified view." },
  { id: "issues", icon: "🛡️", label: "Issues", needsRepo: true, title: "Potential issues", desc: "Security and quality checks with severity, impact and suggested fixes." },
];
const GH = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/;
const readRecent = () => { try { return JSON.parse(localStorage.getItem("recent") || "[]"); } catch { return []; } };

export default function App() {
  const [tab, setTab] = useState("home");
  const [repoUrl, setRepoUrl] = useState("");
  const [recent, setRecent] = useState(readRecent);
  const [online, setOnline] = useState(null);
  const [dark, setDark] = useState(() => {
    try { return localStorage.getItem("theme") ? localStorage.getItem("theme") === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; }
    catch { return false; }
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch {}
  }, [dark]);

  useEffect(() => {
    const ping = () => fetch("/health").then((r) => setOnline(r.ok)).catch(() => setOnline(false));
    ping();
    const t = setInterval(ping, 15000);
    return () => clearInterval(t);
  }, []);

  function remember(u) {
    if (!GH.test(u)) return;
    const next = [u, ...recent.filter((x) => x !== u)].slice(0, 5);
    setRecent(next);
    try { localStorage.setItem("recent", JSON.stringify(next)); } catch {}
  }
  const useRepo = (u) => { setRepoUrl(u); remember(u); };
  const cur = NAV.find((n) => n.id === tab);
  const name = (u) => u.replace("https://github.com/", "");
  const hidden = (id) => (tab === id ? "" : "hidden");

  const navBtn = (n, mobile) => (
    <button key={n.id} onClick={() => setTab(n.id)}
      className={mobile
        ? `flex flex-1 flex-col items-center py-2 text-[11px] ${tab === n.id ? "text-indigo-700" : "text-slate-500"}`
        : `flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${tab === n.id ? "bg-indigo-100 text-indigo-700" : "text-slate-600 hover:bg-slate-100"}`}>
      <span className={mobile ? "text-lg" : ""}>{n.icon}</span>{n.label}
    </button>
  );

  return (
    <div className="min-h-screen md:grid md:grid-cols-[260px_1fr]">
      <aside className="sticky top-0 hidden h-screen flex-col gap-5 border-r border-slate-200 bg-white/70 p-4 backdrop-blur md:flex">
        <div>
          <div className="flex items-center gap-2 text-lg font-bold text-slate-900">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-linear-to-br from-indigo-600 to-violet-600 text-white">R</span>RepoMind
          </div>
          <p className="mt-1 text-xs text-slate-500">Idea → codebase → understanding</p>
        </div>
        <nav className="space-y-1">{NAV.map((n) => navBtn(n))}</nav>
        <div className="min-h-0 flex-1 overflow-auto">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Recent repos</h3>
          {recent.length === 0 && <p className="text-xs text-slate-400">Repos you open will appear here.</p>}
          {recent.map((u) => (
            <button key={u} onClick={() => setRepoUrl(u)} title={u}
              className={`block w-full truncate rounded-md px-2 py-1 text-left text-xs hover:bg-slate-100 ${u === repoUrl ? "font-semibold text-indigo-700" : "text-slate-600"}`}>{name(u)}</button>
          ))}
        </div>
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${online ? "bg-emerald-500" : online === false ? "bg-red-500" : "bg-slate-400"}`} />
            {online ? "API online" : online === false ? "API offline" : "Checking..."}
          </span>
          <button onClick={() => setDark(!dark)} className="rounded-md border border-slate-300 px-2 py-1 hover:bg-slate-100">{dark ? "☀️ Light" : "🌙 Dark"}</button>
        </div>
      </aside>

      <div className="min-w-0 pb-20 md:pb-0">
        <header className="sticky top-0 z-10 flex items-center gap-2 border-b border-slate-200 bg-white/80 px-4 py-3 backdrop-blur md:px-8">
          <span className="font-bold text-slate-900 md:hidden">RepoMind</span>
          <input className={`${field} flex-1`} value={repoUrl} onChange={(e) => setRepoUrl(e.target.value.trim())}
            onBlur={() => remember(repoUrl)} onKeyDown={(e) => e.key === "Enter" && remember(repoUrl)}
            placeholder="Active repository: https://github.com/owner/name" />
          <button onClick={() => setDark(!dark)} className="rounded-md border border-slate-300 px-2 py-2 text-sm md:hidden">{dark ? "☀️" : "🌙"}</button>
        </header>

        <main className="mx-auto max-w-5xl p-4 md:p-8">
          {online === false && <p className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-700">The API is offline. Start it with <code>uvicorn app.main:app --reload</code> in the backend folder.</p>}
          {cur.title && <PageHeader icon={cur.icon} title={cur.title} desc={cur.desc} />}
          {cur.needsRepo && !repoUrl && (
            <Card className="mb-4 text-sm">
              <b>Choose a repository first.</b> Paste a GitHub URL in the bar above, pick one from <button className="text-indigo-700 underline" onClick={() => setTab("find")}>Find repos</button>, or try
              {["pallets/click", "psf/requests"].map((e) => <Button key={e} variant="ghost" className="ml-2" onClick={() => useRepo(`https://github.com/${e}`)}>{e}</Button>)}
            </Card>
          )}
          {/* all tabs stay mounted so chat history and results survive tab switches */}
          <div className={hidden("home")}><Home go={setTab} useRepo={useRepo} /></div>
          <div className={hidden("find")}><Recommend onUse={(u) => { useRepo(u); setTab("chat"); }} /></div>
          <div className={hidden("chat")}><Chat repoUrl={repoUrl} /></div>
          <div className={hidden("diagrams")}><Diagrams repoUrl={repoUrl} /></div>
          <div className={hidden("issues")}><Issues repoUrl={repoUrl} /></div>
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-slate-200 bg-white/95 backdrop-blur md:hidden">{NAV.map((n) => navBtn(n, true))}</nav>
    </div>
  );
}