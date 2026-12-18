export const Card = ({ children, className = "" }) => (
  <div className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm ${className}`}>{children}</div>
);

export const Button = ({ children, ...p }) => (
  <button
    {...p}
    className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
  >
    {children}
  </button>
);

export const Loading = ({ text }) => (
  <p className="animate-pulse text-sm text-slate-500">{text || "Working..."} (the first run on a repo can take up to a minute)</p>
);

export const ErrorBox = ({ error }) =>
  error ? <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p> : null;

export const Notes = ({ notes }) =>
  notes?.length ? (
    <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-500">
      {notes.map((n, i) => <li key={i}>{n}</li>)}
    </ul>
  ) : null;

export const field = "w-full rounded-lg border border-slate-300 bg-white p-2 text-sm focus:border-indigo-500 focus:outline-none";