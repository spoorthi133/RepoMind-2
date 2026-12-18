import { Fragment } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const CITE = /\[(\d+(?:\s*,\s*\d+)*)\]/g;

// Turns "[1, 11]" in text into small badges that show file and lines on hover.
function cites(children, sources) {
  const byN = Object.fromEntries((sources || []).map((s) => [s.n, s]));
  const walk = (node, key) => {
    if (typeof node !== "string") return node;
    const out = [];
    let last = 0, m;
    CITE.lastIndex = 0;
    while ((m = CITE.exec(node))) {
      if (m.index > last) out.push(node.slice(last, m.index));
      m[1].split(",").forEach((x, i) => {
        const n = Number(x.trim());
        const s = byN[n];
        out.push(
          <sup key={`${m.index}-${i}`} title={s ? `${s.file}:L${s.line_start}-L${s.line_end} (${s.name})` : "source"}
            className="mx-0.5 cursor-help rounded bg-indigo-100 px-1 text-[10px] font-semibold text-indigo-700">{n}</sup>
        );
      });
      last = m.index + m[0].length;
    }
    if (!out.length) return node;
    if (last < node.length) out.push(node.slice(last));
    return <Fragment key={key}>{out}</Fragment>;
  };
  return Array.isArray(children) ? children.map(walk) : walk(children, 0);
}

export default function Answer({ text, sources }) {
  const c = (children) => cites(children, sources);
  const components = {
    h1: (p) => <h2 className="mb-1 mt-4 text-lg font-semibold" {...p} />,
    h2: (p) => <h2 className="mb-1 mt-4 text-base font-semibold" {...p} />,
    h3: (p) => <h3 className="mb-1 mt-3 text-sm font-semibold text-indigo-800" {...p} />,
    h4: (p) => <h4 className="mb-1 mt-2 text-sm font-semibold" {...p} />,
    p: ({ children }) => <p className="my-2 leading-relaxed">{c(children)}</p>,
    ul: (p) => <ul className="my-2 list-disc space-y-1 pl-5" {...p} />,
    ol: (p) => <ol className="my-2 list-decimal space-y-1 pl-5" {...p} />,
    li: ({ children }) => <li className="leading-relaxed">{c(children)}</li>,
    strong: (p) => <strong className="font-semibold text-slate-900" {...p} />,
    a: (p) => <a target="_blank" rel="noreferrer" className="text-indigo-700 underline" {...p} />,
    hr: () => <hr className="my-3 border-slate-200" />,
    blockquote: (p) => <blockquote className="my-2 border-l-4 border-slate-300 pl-3 text-slate-600" {...p} />,
    code: (p) => <code className="rounded bg-slate-100 px-1 py-0.5 text-[0.85em] text-pink-700" {...p} />,
    pre: (p) => <pre className="my-2 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-slate-100" {...p} />,
    table: (p) => <div className="my-2 overflow-auto"><table className="min-w-full border-collapse text-xs" {...p} /></div>,
    th: ({ children }) => <th className="border border-slate-300 bg-slate-100 px-2 py-1 text-left">{c(children)}</th>,
    td: ({ children }) => <td className="border border-slate-300 px-2 py-1">{c(children)}</td>,
  };
  return (
    <div className="text-sm text-slate-800">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>{text}</ReactMarkdown>
    </div>
  );
}