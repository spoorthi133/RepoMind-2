import asyncio
import time
from collections import Counter, OrderedDict
from pathlib import PurePosixPath
from app.analysis.ts_analyzer import EXT
from app.github.client import GitHubClient
from app.rag.index import RepoIndex, build_index, format_context
from app.schemas import ChunkHit, RagIndexResponse, SearchRequest, SearchResponse
from app.services.ingestion import ingest, parse_repo_url

TTL, MAX_REPOS = 1800, 5
MAX_CODE, MAX_DOCS, MAX_OTHER, MAX_CONFIG = 80, 10, 20, 8
CONFIG_NAMES = {"requirements.txt", "package.json", "pyproject.toml", "dockerfile", "docker-compose.yml", "go.mod", "pom.xml"}
_CACHE: OrderedDict[str, tuple[float, RepoIndex, dict]] = OrderedDict()


async def _fetch(gh: GitHubClient, owner, name, branch, paths) -> dict[str, str]:
    sem = asyncio.Semaphore(8)

    async def one(p):
        async with sem:
            try:
                return p, await gh.get_file(owner, name, p, branch)
            except Exception:
                return p, None

    return {p: t for p, t in await asyncio.gather(*(one(p) for p in paths)) if t is not None}


async def get_index(gh: GitHubClient, url: str, refresh: bool = False) -> tuple[RepoIndex, dict]:
    owner, name = parse_repo_url(url)
    key = f"{owner}/{name}".lower()
    hit = _CACHE.get(key)
    if hit and not refresh and time.time() - hit[0] < TTL:
        return hit[1], hit[2]
    info = await ingest(gh, url)
    paths = [f.path for f in info.files]
    suffix = lambda p: PurePosixPath(p).suffix.lower()
    code = [p for p in paths if suffix(p) == ".py" or suffix(p) in EXT][:MAX_CODE]
    docs = sorted([p for p in paths if suffix(p) in {".md", ".rst"}], key=lambda p: (p.count("/"), p))[:MAX_DOCS]
    lang = {f.path for f in info.files if f.language}
    other = [p for p in paths if p in lang and p not in code][:MAX_OTHER]
    cfg = [p for p in paths if PurePosixPath(p).name.lower() in CONFIG_NAMES][:MAX_CONFIG]
    texts = await _fetch(gh, owner, name, info.branch, code + docs + other + cfg)
    index = build_index(info.repo, {p: texts[p] for p in code if p in texts},
                        {p: texts[p] for p in docs + other + cfg if p in texts})
    stats = {"files": len(texts), "branch": info.branch,
    "truncated_code": len([p for p in paths if suffix(p) == ".py" or suffix(p) in EXT]) > MAX_CODE,
    "paths": paths}
    _CACHE[key] = (time.time(), index, stats)
    while len(_CACHE) > MAX_REPOS:
        _CACHE.popitem(last=False)
    return index, stats


async def index_repo(gh: GitHubClient, url: str, refresh: bool = False) -> RagIndexResponse:
    idx, stats = await get_index(gh, url, refresh)
    notes = ["Vector search uses a hashed sub-word embedder (no model); keyword and symbol search carry most of the precision.",
             "Index is held in memory and cached for 30 minutes."]
    if stats["truncated_code"]:
        notes.append(f"Only the first {MAX_CODE} source files were indexed.")
    return RagIndexResponse(repo=idx.repo, files_indexed=stats["files"], chunks=len(idx.chunks),
                            by_kind=dict(Counter(c.kind for c in idx.chunks)), notes=notes)


async def search_repo(gh: GitHubClient, req: SearchRequest) -> SearchResponse:
    idx, _ = await get_index(gh, req.url)
    hits = idx.search(req.query, req.top_k)
    return SearchResponse(
        repo=idx.repo, query=req.query, context=format_context(hits),
        hits=[ChunkHit(chunk_id=h.chunk.id, file=h.chunk.file, language=h.chunk.language, kind=h.chunk.kind,
                       name=h.chunk.name, line_start=h.chunk.line_start, line_end=h.chunk.line_end,
                       score=h.score, retrieved_by=h.via, text=h.chunk.text) for h in hits])