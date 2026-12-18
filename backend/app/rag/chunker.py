"""Split source into chunks along function/class boundaries so each chunk keeps its context."""
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from app.services.ingestion import LANG_BY_EXT

MAX_LINES, WINDOW, OVERLAP, HEADER_LINES = 120, 60, 10, 40


@dataclass
class Chunk:
    id: str
    file: str
    language: str | None
    kind: str  # function | method | class | file_header | code_window | doc
    name: str
    line_start: int
    line_end: int
    text: str
    ref: str | None = None  # "file::qualname" for symbol chunks (links to call-graph edges)


def _mk(file, lang, kind, name, a, b, lines, ref=None) -> Chunk | None:
    text = "\n".join(lines[a - 1:b])
    if not text.strip():
        return None
    return Chunk(f"{file}:{a}-{b}:{kind}:{name}", file, lang, kind, name, a, b, text, ref)


def _windows(file, lang, kind, name, a, b, lines, size=WINDOW, overlap=OVERLAP, ref=None):
    out, s = [], a
    while s <= b:
        e = min(b, s + size - 1)
        if c := _mk(file, lang, kind, name, s, e, lines, ref):
            out.append(c)
        if e == b:
            break
        s = e - overlap + 1
    return out


def chunk_code(path: str, source: str, symbols: list) -> list[Chunk]:
    lang = LANG_BY_EXT.get(PurePosixPath(path).suffix.lower())
    lines = source.splitlines()
    syms = [s for s in symbols if s.file == path]
    if not lines:
        return []
    if not syms:
        return _windows(path, lang, "code_window", PurePosixPath(path).name, 1, len(lines), lines)
    out = []
    first = min(s.line_start for s in syms)
    if first > 1 and (c := _mk(path, lang, "file_header", PurePosixPath(path).name, 1, min(first - 1, HEADER_LINES), lines)):
        out.append(c)
    for s in syms:
        ref = f"{s.file}::{s.qualname}"
        a, b = s.line_start, s.line_end
        if s.kind == "class":
            child_starts = [m.line_start for m in syms if m.qualname.startswith(s.qualname + ".")]
            b = min(b, (min(child_starts) - 1) if child_starts else b, a + HEADER_LINES - 1)
        if b - a + 1 > MAX_LINES:
            out += _windows(path, lang, s.kind, s.qualname, a, b, lines, MAX_LINES, OVERLAP, ref)
        elif c := _mk(path, lang, s.kind, s.qualname, a, b, lines, ref):
            out.append(c)
    return out


def chunk_markdown(path: str, text: str) -> list[Chunk]:
    if not text.strip():
        return []  
    lines = text.splitlines()
    heads = [i + 1 for i, l in enumerate(lines) if re.match(r"#{1,4}\s", l)]
    bounds = ([1] if not heads or heads[0] > 1 else []) + heads + [len(lines) + 1]
    out = []
    for a, nxt in zip(bounds, bounds[1:]):
        b = nxt - 1
        title = lines[a - 1].lstrip("# ").strip() if re.match(r"#{1,4}\s", lines[a - 1]) else PurePosixPath(path).name
        out += _windows(path, None, "doc", title[:80] or path, a, b, lines)
    return out