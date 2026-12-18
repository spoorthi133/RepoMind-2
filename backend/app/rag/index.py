import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from app.analysis.graph import build_graph
from app.rag.chunker import Chunk, chunk_code, chunk_markdown
from app.rag.embeddings import STOP, cosine, embed, tokenize

RRF_K = 60
WEIGHTS = {"keyword": 1.0, "vector": 0.8, "symbol": 1.5}


@dataclass
class Hit:
    chunk: Chunk
    score: float
    via: list[str] = field(default_factory=list)


class RepoIndex:
    def __init__(self, repo: str, chunks: list[Chunk], analysis):
        self.repo, self.analysis = repo, analysis
        self.sources: dict[str, str] = {}
        self.chunks = chunks
        self.tokens = [tokenize(f"{c.name} {c.name} {c.name} {c.file} {c.text}") for c in chunks]
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        for i, toks in enumerate(self.tokens):
            for t in toks:
                self.postings[t][i] = self.postings[t].get(i, 0) + 1
        self.avg_len = sum(map(len, self.tokens)) / max(len(chunks), 1)
        self.vectors = [embed(t) for t in self.tokens]
        self.by_ref = {c.ref: i for i, c in enumerate(chunks) if c.ref}
        self.callees, self.callers = defaultdict(set), defaultdict(set)
        for e in analysis.edges:
            if e.type == "calls" and e.resolved and e.source in self.by_ref and e.target in self.by_ref:
                self.callees[e.source].add(e.target)
                self.callers[e.target].add(e.source)

    def _keyword(self, q: list[str]) -> list[int]:
        n, scores = len(self.chunks), defaultdict(float)
        for t in set(q):
            post = self.postings.get(t, {})
            idf = math.log(1 + (n - len(post) + 0.5) / (len(post) + 0.5))
            for i, tf in post.items():
                L = len(self.tokens[i])
                scores[i] += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * L / self.avg_len))
        return sorted(scores, key=scores.get, reverse=True)[:30]

    def _vector(self, q: list[str]) -> list[int]:
        qv = embed(q)
        sims = {i: cosine(qv, v) for i, v in enumerate(self.vectors)}
        return [i for i in sorted(sims, key=sims.get, reverse=True)[:30] if sims[i] > 0.05]

    def _symbol(self, query: str, q: list[str]) -> list[int]:
        idents = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", query)}
        scores = {}
        for i, c in enumerate(self.chunks):
            if c.kind in {"doc", "code_window", "file_header"}:
                continue
            name = c.name.lower()
            if name in idents or name.split(".")[-1] in idents:
                scores[i] = 2.0
            else:
                nt = set(tokenize(c.name)) - STOP
                if nt and len(nt & set(q)) / len(nt) >= 0.5:
                    scores[i] = 1.0
        return sorted(scores, key=scores.get, reverse=True)[:30]

    def search(self, query: str, top_k: int = 8) -> list[Hit]:
        q = [t for t in tokenize(query) if t not in STOP]
        if not q or not self.chunks:
            return []
        fused: dict[int, float] = defaultdict(float)
        via: dict[int, list[str]] = defaultdict(list)
        for name, ranking in (("keyword", self._keyword(q)), ("vector", self._vector(q)), ("symbol", self._symbol(query, q))):
            for rank, i in enumerate(ranking):
                fused[i] += WEIGHTS[name] / (RRF_K + rank + 1)
                via[i].append(name)
        top = sorted(fused, key=fused.get, reverse=True)[:top_k]
        hits = [Hit(self.chunks[i], round(fused[i], 4), via[i]) for i in top]
        # dependency-aware expansion: pull in callees/callers of the best symbol hits
        seen, extra = set(top), []
        for i in top[:3]:
            ref = self.chunks[i].ref
            for r in sorted(self.callees.get(ref, set()) | self.callers.get(ref, set())):
                j = self.by_ref[r]
                if j not in seen and len(extra) < 4:
                    seen.add(j)
                    extra.append(Hit(self.chunks[j], 0.0, ["dependency"]))
        return hits + extra


def format_context(hits: list[Hit]) -> str:
    """Grounded context block for the LLM stage; every chunk carries file:line citations."""
    blocks = []
    for n, h in enumerate(hits, 1):
        c = h.chunk
        blocks.append(f"[{n}] {c.file}:L{c.line_start}-L{c.line_end} ({c.kind} {c.name})\n```{(c.language or '').lower()}\n{c.text}\n```")
    return "\n\n".join(blocks)


DOC_EXT = {".md", ".rst"}


def build_index(repo: str, code: dict[str, str], other: dict[str, str]) -> RepoIndex:
    analysis = build_graph(repo, code, [])
    chunks: list[Chunk] = []
    for path, src in code.items():
        try:
            chunks += chunk_code(path, src, analysis.symbols)
        except Exception:
            continue  
    for path, src in other.items():
        ext = PurePosixPath(path).suffix.lower()
        try:
            chunks += chunk_markdown(path, src) if ext in DOC_EXT else chunk_code(path, src, [])
        except Exception:
            continue
    idx = RepoIndex(repo, list({c.id: c for c in chunks}.values()), analysis)
    idx.sources = {**other, **code}
    return idx