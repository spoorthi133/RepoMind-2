"""Render Mermaid diagrams from an AnalysisResponse. Only verified (resolved) edges are drawn."""
import posixpath
import re
from collections import Counter, defaultdict, deque
from pathlib import PurePosixPath
from app.schemas import AnalysisResponse

MODULE = "module-level code"
Result = tuple[str, list[str], list[str], bool]  # mermaid, explanation, notes, truncated


def _esc(s: str) -> str:
    return s.replace('"', "'").replace("<", "").replace(">", "")


def _split(ref: str) -> tuple[str, str]:
    f, _, q = ref.partition("::")
    return f, (MODULE if q == "<module>" else q)


def _call_label(ref: str) -> str:
    f, q = _split(ref)
    return f"{_esc(q)}<br/>{_esc(PurePosixPath(f).name)}"


def _by_class(ref: str) -> str:
    f, _, q = ref.partition("::")
    return f"{f}::{q.rsplit('.', 1)[0]}" if "." in q else ref


def _by_file(ref: str) -> str:
    return ref.partition("::")[0]


def _file_label(n: str) -> str:
    return _esc("/".join(n.split("/")[-2:]))


def _plural(n: int, word: str) -> str:
    return f" ({n} {word}{'s' if n > 1 else ''})"


def _flowchart(edges, label, focus, max_nodes, verb) -> Result:
    uniq: dict[tuple[str, str], str] = {}
    for s, t, d in edges:
        uniq.setdefault((s, t), d)
    if not uniq:
        return "", [], ["No verified relationships to draw."], False
    nodes = {n for e in uniq for n in e}
    if focus:
        adj = defaultdict(set)
        for s, t in uniq:
            adj[s].add(t); adj[t].add(s)
        seeds = {n for n in nodes if focus.lower() in n.lower()}
        if not seeds:
            return "", [], [f"Nothing matched focus '{focus}'."], False
        seen, dq = set(seeds), deque((n, 0) for n in seeds)
        while dq:
            n, d = dq.popleft()
            if d < 2:
                for m in adj[n] - seen:
                    seen.add(m); dq.append((m, d + 1))
        nodes = seen
    deg = defaultdict(int)
    for s, t in uniq:
        if s in nodes and t in nodes:
            deg[s] += 1; deg[t] += 1
    keep = set(sorted(nodes, key=lambda n: (-deg[n], n))[:max_nodes])
    ids = {n: f"n{i}" for i, n in enumerate(sorted(keep))}
    lines = ["flowchart LR"] + [f'  {i}["{label(n)}"]' for n, i in ids.items()]
    shown = [(s, t) for (s, t) in uniq if s in ids and t in ids]
    lines += [f"  {ids[s]} --> {ids[t]}" for s, t in shown]
    plain = lambda n: label(n).replace("<br/>", " in ")
    expl = [f"{plain(s)} {verb} {plain(t)}{uniq[(s, t)]}" for s, t in shown[:15]]
    if len(shown) > 15:
        expl.append(f"...and {len(shown) - 15} more relationships.")
    return "\n".join(lines), expl, [], len(nodes) > len(keep)


def call_graph(a: AnalysisResponse, focus: str | None, max_nodes: int, simple: bool = False) -> Result:
    calls = [e for e in a.edges if e.type == "calls"]
    resolved = [e for e in calls if e.resolved]
    skipped = sum(1 for e in calls if not e.resolved)
    extra = []
    if simple:
        limit = min(max_nodes, 12)
        for key in (_by_class, _by_file):  # group methods into classes; if still too big, group by file
            counts = Counter((key(e.source), key(e.target)) for e in resolved if key(e.source) != key(e.target))
            if counts and len({n for pair in counts for n in pair}) <= limit:
                break
        edges = [(s, t, _plural(n, "call")) for (s, t), n in counts.items()]
        label = _call_label if key is _by_class else _file_label
        out = _flowchart(edges, label, focus, limit, "calls")
        extra.append("Simplified view: " + ("methods are grouped into their class" if key is _by_class else "calls are grouped by file")
                     + "; arrow labels show how many calls. Untick 'Simplified view' for every function.")
    else:
        edges = [(e.source, e.target, f" (line {e.line})") for e in resolved]
        out = _flowchart(edges, _call_label, focus, max_nodes, "calls")
    notes = out[2] + extra + ([f"{skipped} ambiguous call(s) omitted rather than guessed."] if skipped else [])
    return out[0], out[1], notes, out[3]


def _resolve_import(src: str, spec: str, files: set[str]) -> str | None:
    ext = PurePosixPath(src).suffix.lower()
    base = posixpath.dirname(src)
    if ext == ".py":
        dots = len(spec) - len(spec.lstrip("."))
        mod = spec.lstrip(".").replace(".", "/")
        if dots:
            d = base
            for _ in range(dots - 1):
                d = posixpath.dirname(d)
            cands = [posixpath.normpath(posixpath.join(d, mod)) + s for s in (".py", "/__init__.py")] if mod else []
            return next((c for c in cands if c in files), None)
        for f in files:
            if f.endswith(("/" + mod + ".py", "/" + mod + "/__init__.py")) or f in (mod + ".py", mod + "/__init__.py"):
                return f
        return None
    if ext in {".js", ".jsx", ".ts", ".tsx"}:
        m = re.search(r"""['"]([^'"]+)['"]""", spec)
        if not m or not m.group(1).startswith("."):
            return None
        p = posixpath.normpath(posixpath.join(base, m.group(1)))
        for s in ("", ".js", ".jsx", ".ts", ".tsx", "/index.js", "/index.ts", "/index.tsx"):
            if p + s in files:
                return p + s
        return None
    if ext == ".java":
        name = re.sub(r"^import\s+(static\s+)?|;$", "", spec.strip()).strip()
        if name.endswith("*"):
            return None
        suffix = name.replace(".", "/") + ".java"
        return next((f for f in files if f == suffix or f.endswith("/" + suffix)), None)
    return None


def module_deps(a: AnalysisResponse, focus: str | None, max_nodes: int, simple: bool = False) -> Result:
    files = set(a.analyzed_paths)
    imps = [e for e in a.edges if e.type == "imports"]
    edges = []
    for e in imps:
        t = _resolve_import(e.source, e.target, files)
        if t and t != e.source:
            edges.append((e.source, t, f" (line {e.line})"))
    resolved_edges = list(edges)
    pairs = {(s, t) for s, t, _ in edges}
    extra = []
    if simple:
        folder = lambda p: posixpath.dirname(p) or "(root)"
        counts = Counter((folder(s), folder(t)) for s, t, _ in edges if folder(s) != folder(t))
        if counts:
            edges = [(s, t, _plural(n, "import")) for (s, t), n in counts.items()]
            extra.append("Simplified view: files are grouped by folder; arrow labels show how many imports.")
    out = _flowchart(edges, _esc, focus, min(max_nodes, 12) if simple else max_nodes, "imports")
    cycles = sorted({tuple(sorted((s, t))) for s, t in pairs if (t, s) in pairs})
    notes = out[2] + extra + [f"{len(imps) - len(resolved_edges)} import(s) not drawn (external libraries or unresolved)."]
    notes += [f"Circular dependency: {x} <-> {y}" for x, y in cycles[:5]]
    return out[0], out[1], notes, out[3]


def class_diagram(a: AnalysisResponse, focus: str | None, max_nodes: int, simple: bool = False) -> Result:
    classes = [s for s in a.symbols if s.kind == "class"]
    if focus:
        classes = [c for c in classes if focus.lower() in (c.qualname + c.file).lower()]
    if not classes:
        return "", [], ["No classes found" + (f" matching '{focus}'." if focus else ".")], False
    if simple:  # keep only classes that take part in inheritance, if there are any
        linked = {x for e in a.edges if e.type == "inherits" and e.resolved for x in (e.source, e.target)}
        classes = [c for c in classes if f"{c.file}::{c.qualname}" in linked] or classes
    limit = min(max_nodes, 12 if simple else 15)
    truncated = len(classes) > limit
    classes = classes[:limit]
    base = lambda c: re.sub(r"\W", "_", c.qualname)
    dup = {b for b in (base(c) for c in classes) if sum(base(x) == b for x in classes) > 1}
    ids = {(c.file, c.qualname): base(c) + ("_" + re.sub(r"\W", "_", PurePosixPath(c.file).stem) if base(c) in dup else "")
           for c in classes}
    lines, expl = ["classDiagram"], []
    for c in classes:
        cid = ids[(c.file, c.qualname)]
        lines.append(f'  class {cid}["{_esc(c.qualname)}"]')
        prefix = c.qualname + "."
        methods = [s.qualname[len(prefix):] for s in a.symbols if s.file == c.file and s.kind != "class"
                   and s.qualname.startswith(prefix) and "." not in s.qualname[len(prefix):]]
        if not simple:
            lines += [f"  {cid} : +{re.sub(r'[^A-Za-z0-9_]', '_', m)}()" for m in methods[:12]]
        if len(methods) > 12 and not simple:
            lines.append(f"  {cid} : +... {len(methods) - 12} more")
        expl.append(f"{c.qualname} ({PurePosixPath(c.file).name}, line {c.line_start}) has {len(methods)} method(s).")
    for e in a.edges:
        if e.type != "inherits":
            continue
        child = ids.get(tuple(e.source.split("::", 1)))
        parent = ids.get(tuple(e.target.split("::", 1))) if e.resolved else re.sub(r"\W", "_", e.target)
        if child and parent:
            lines.append(f"  {parent} <|-- {child}")
            expl.append(f"{child} inherits from {parent}" + ("" if e.resolved else " (defined outside analyzed files)") + ".")
    note = ["Simplified view: method lists are hidden and only classes linked by inheritance are shown."] if simple else []
    return "\n".join(lines), expl, note, truncated