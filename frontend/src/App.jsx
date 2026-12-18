import { useState } from "react";
import Recommend from "./components/Recommend.jsx";
import Diagrams from "./components/Diagrams.jsx";
import Chat from "./components/Chat.jsx";
import Issues from "./components/Issues.jsx";
import { field } from "./components/ui.jsx";

const TABS = ["Find repos", "Chat", "Diagrams", "Issues"];

export default function App() {
  const [tab, setTab] = useState("Find repos");
  const [repoUrl, setRepoUrl] = useState("");

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-4">
      <header>
        <h1 className="text-2xl font-bold">RepoMind</h1>
        <p className="text-sm text-slate-500">From project idea to the right codebase, and how it works.</p>
      </header>
      <input className={field} value={repoUrl} onChange={(e) => setRepoUrl(e.target.value.trim())}
        placeholder="GitHub repository URL, e.g. https://github.com/pallets/click" />
      <nav className="flex gap-1 border-b border-slate-200">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium ${tab === t ? "border-b-2 border-indigo-600 text-indigo-700" : "text-slate-500 hover:text-slate-800"}`}>
            {t}
          </button>
        ))}
      </nav>
      {/* all tabs stay mounted so chat history and results survive tab switches */}
      <div className={tab === "Find repos" ? "" : "hidden"}><Recommend onUse={(u) => { setRepoUrl(u); setTab("Chat"); }} /></div>
      <div className={tab === "Chat" ? "" : "hidden"}><Chat repoUrl={repoUrl} /></div>
      <div className={tab === "Diagrams" ? "" : "hidden"}><Diagrams repoUrl={repoUrl} /></div>
      <div className={tab === "Issues" ? "" : "hidden"}><Issues repoUrl={repoUrl} /></div>
    </div>
  );
}