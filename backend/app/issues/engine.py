import hashlib
from collections import defaultdict
from pathlib import PurePosixPath
from app.diagrams.mermaid import _resolve_import
from app.issues.generic_checks import check_lang, check_secrets
from app.issues.python_checks import check_python
from app.issues.rules import ORDER, make
from app.schemas import IssueOut


def _duplicates(sources: dict[str, str], analysis) -> list[IssueOut]:
    groups = defaultdict(list)
    for s in analysis.symbols:
        if s.kind == "class" or s.file not in sources:
            continue
        body = sources[s.file].splitlines()[s.line_start:s.line_end]  # skip the signature line
        norm = [l.strip() for l in body if l.strip() and not l.strip().startswith(("#", "//"))]
        if len(norm) >= 6:
            groups[hashlib.md5("\n".join(norm).encode()).hexdigest()].append(s)
    out = []
    for g in groups.values():
        if len(g) > 1:
            others = ", ".join(f"{x.qualname} ({PurePosixPath(x.file).name}:{x.line_start})" for x in g[1:4])
            out.append(make("duplicate-code", g[0].file, g[0].line_start, f"'{g[0].qualname}' has the same body as: {others}."))
    return out[:20]


def _cycles(analysis) -> list[IssueOut]:
    files = set(analysis.analyzed_paths)
    adj = defaultdict(set)
    for e in analysis.edges:
        if e.type == "imports" and (t := _resolve_import(e.source, e.target, files)) and t != e.source:
            adj[e.source].add(t)
    index, low, on, stack, sccs, counter = {}, {}, set(), [], [], [0]

    def strong(v):
        index[v] = low[v] = counter[0]; counter[0] += 1
        stack.append(v); on.add(v)
        for w in adj[v]:
            if w not in index:
                strong(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                sccs.append(sorted(comp))

    for v in sorted(list(adj)):
        if v not in index:
            strong(v)
    return [make("circular-import", c[0], None, "Files involved: " + ", ".join(c[:6]) + (" ..." if len(c) > 6 else "")) for c in sccs[:10]]


def scan(sources: dict[str, str], analysis) -> list[IssueOut]:
    out: list[IssueOut] = []
    for path, src in sources.items():
        if path.endswith(".py"):
            out += check_python(path, src)
        out += check_secrets(path, src) + check_lang(path, src)
    out += _duplicates(sources, analysis) + _cycles(analysis)
    seen, unique = set(), []
    for i in out:
        k = (i.rule, i.file, i.line, i.description)
        if k not in seen:
            seen.add(k); unique.append(i)
    unique.sort(key=lambda i: (ORDER[i.severity], i.file, i.line or 0))
    return unique[:500]