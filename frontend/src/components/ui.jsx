export const Card = ({ children, className = "" }) => (
  <div className={`rounded-2xl border border-slate-200 bg-white/90 p-5 shadow-sm backdrop-blur ${className}`}>{children}</div>
);

export const Button = ({ children, variant = "primary", className = "", ...p }) => (
  <button
    {...p}
    className={`rounded-lg px-4 py-2 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 ${
      variant === "primary"
        ? "bg-linear-to-r from-indigo-600 to-violet-600 text-white shadow hover:brightness-110"
        : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
    } ${className}`}
  >
    {children}
  </button>
);

export const PageHeader = ({ icon, title, desc }) => (
  <div className="mb-5">
    <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900"><span>{icon}</span>{title}</h1>
    <p className="mt-1 text-sm text-slate-500">{desc}</p>
  </div>
);

export const Loading = ({ text }) => (
  <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white/80 p-4 text-sm text-slate-500">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
    <span>{text || "Working..."} <span className="text-slate-400">(the first run on a repo can take up to a minute)</span></span>
  </div>
);

export const ErrorBox = ({ error }) =>
  error ? <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p> : null;

export const Notes = ({ notes }) =>
  notes?.length ? (
    <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-500">
      {notes.map((n, i) => <li key={i}>{n}</li>)}
    </ul>
  ) : null;

export const field =
  "w-full rounded-lg border border-slate-300 bg-white p-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30";