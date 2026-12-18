from collections import defaultdict
from app.analysis.base import FileAnalysis
from app.analysis.python_analyzer import analyze_python
from app.analysis.ts_analyzer import CONFIG, EXT, analyze_with_treesitter
from app.schemas import AnalysisResponse, EdgeOut, SymbolOut
from pathlib import PurePosixPath


def analyze_file(path: str, source: str) -> FileAnalysis | None:
    ext = PurePosixPath(path).suffix.lower()
    if ext == ".py":
        return analyze_python(path, source)
    if ext in EXT:
        return analyze_with_treesitter(path, EXT[ext], source)
    return None


def _resolve(file: str, caller: str, callee: str, by_name: dict) -> tuple[list, str]:
    """Nearest-scope resolution: same class, then same file, then whole repo."""
    cands = by_name.get(callee, [])
    cands = [x for x in cands if x.kind != "class"] or cands
    cls = caller.rsplit(".", 1)[0] if "." in caller else None
    if cls:
        near = [x for x in cands if x.file == file and x.qualname.rsplit(".", 1)[0] == cls]
        if near:
            return near, "same class"
    same_file = [x for x in cands if x.file == file]
    if same_file:
        return same_file, "same file"
    return cands, "repo"


def build_graph(repo: str, sources: dict[str, str], unsupported: list[str]) -> AnalysisResponse:
    results = [r for p, s in sources.items() if (r := analyze_file(p, s))]
    by_name: dict[str, list] = defaultdict(list)
    all_syms = []
    for r in results:
        for s in r.symbols:
            by_name[s.qualname.split(".")[-1]].append(s)
            all_syms.append(s)
    edges: list[EdgeOut] = []
    for r in results:
        for c in r.calls:
            callables, scope = _resolve(r.file, c.caller, c.callee, by_name)
            if len(callables) == 1:
                t = callables[0]
                edges.append(EdgeOut(type="calls", source=f"{r.file}::{c.caller}", target=f"{t.file}::{t.qualname}", line=c.line,
                                     note=None if scope == "repo" else f"resolved by {scope} match"))
            elif len(callables) > 1:
                edges.append(EdgeOut(type="calls", source=f"{r.file}::{c.caller}", target=c.callee, line=c.line,
                                     resolved=False, note=f"ambiguous: {len(callables)} definitions match by name"))
            # no match: external/library call, intentionally omitted rather than guessed
        for s in r.symbols:
            for b in s.bases:
                m = [x for x in by_name.get(b, []) if x.kind == "class"]
                edges.append(EdgeOut(type="inherits", source=f"{s.file}::{s.qualname}",
                                     target=f"{m[0].file}::{m[0].qualname}" if len(m) == 1 else b,
                                     line=s.line_start, resolved=len(m) == 1,
                                     note=None if len(m) == 1 else "base class not found uniquely in analyzed files"))
        for mod, line in r.imports:
            edges.append(EdgeOut(type="imports", source=r.file, target=mod, line=line, resolved=False,
                                 note="module string as written; not resolved to a file"))
    return AnalysisResponse(
        repo=repo, analyzed_files=len(results), unsupported_files=unsupported[:100],
        analyzed_paths=[r.file for r in results],
        parse_errors=[f"{r.file}: {r.error}" for r in results if r.error],
        symbols=[SymbolOut(**s.__dict__) for s in all_syms], edges=edges,
        notes=["Static analysis only: calls resolved by name, so dynamic dispatch, reflection and "
               "same-named functions can be missed or flagged ambiguous.",
               f"Languages with analyzers: Python (ast), {', '.join(CONFIG)} (Tree-sitter)."])