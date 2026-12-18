import { Button, Card } from "./ui";

const FEATURES = [
  ["find", "🔎", "Find similar repos", "Describe your idea; get repos that solve the same problem in any language."],
  ["chat", "💬", "Chat with code", "Ask questions and get answers that cite exact files and lines."],
  ["diagrams", "🗺️", "Visual maps", "Call graphs, class diagrams and module dependencies, simplified by default."],
  ["issues", "🛡️", "Spot problems", "Security and quality checks with severity, impact and a suggested fix."],
];
const STEPS = ["Describe your project", "Pick a similar repository", "Ask how it works", "Check the diagrams", "Review issues, then adapt it"];
const EXAMPLES = ["pallets/click", "tiangolo/fastapi", "psf/requests"];

export default function Home({ go, useRepo }) {
  return (
    <div className="space-y-8">
      <section className="rounded-3xl border border-slate-200 bg-white/70 p-8 shadow-sm backdrop-blur">
        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">AI software engineering companion</p>
        <h1 className="mt-2 max-w-2xl text-4xl font-bold leading-tight tracking-tight text-slate-900">
          From project idea to the right codebase, and how it works.
        </h1>
        <p className="mt-3 max-w-xl text-slate-500">
          RepoMind finds repositories that match your idea, explains their code with real citations, draws how the parts connect and flags potential problems.
        </p>
        <div className="mt-5 flex flex-wrap gap-2">
          <Button onClick={() => go("find")}>Start with my idea</Button>
          <Button variant="ghost" onClick={() => go("chat")}>Analyze a repository</Button>
        </div>
        <p className="mt-4 text-xs text-slate-500">
          No idea yet? Try an example:{" "}
          {EXAMPLES.map((e) => (
            <button key={e} onClick={() => { useRepo(`https://github.com/${e}`); go("chat"); }}
              className="mr-2 rounded-full border border-slate-300 px-2 py-0.5 hover:bg-slate-100">{e}</button>
          ))}
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {FEATURES.map(([id, icon, title, desc]) => (
          <button key={id} onClick={() => go(id)} className="text-left">
            <Card className="h-full transition hover:-translate-y-0.5 hover:border-indigo-400 hover:shadow-md">
              <div className="text-2xl">{icon}</div>
              <h3 className="mt-2 font-semibold text-slate-900">{title}</h3>
              <p className="mt-1 text-sm text-slate-500">{desc}</p>
            </Card>
          </button>
        ))}
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-500">How it works</h2>
        <ol className="grid gap-3 sm:grid-cols-5">
          {STEPS.map((s, i) => (
            <li key={s} className="rounded-xl border border-slate-200 bg-white/80 p-3 text-sm text-slate-700">
              <span className="mb-1 flex h-6 w-6 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">{i + 1}</span>
              {s}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}