import asyncio
from pathlib import PurePosixPath
from app.analysis.graph import build_graph
from app.analysis.ts_analyzer import EXT
from app.github.client import GitHubClient
from app.schemas import AnalysisResponse
from app.services.ingestion import ingest, parse_repo_url

MAX_ANALYZED = 80


async def analyze_repo(gh: GitHubClient, url: str) -> AnalysisResponse:
    owner, name = parse_repo_url(url)
    info = await ingest(gh, url)
    supported = {".py", *EXT}
    code = [f.path for f in info.files if PurePosixPath(f.path).suffix.lower() in supported]
    other = [f.path for f in info.files if f.language and f.path not in code]
    sem = asyncio.Semaphore(8)

    async def fetch(p):
        async with sem:
            try:
                return p, await gh.get_file(owner, name, p, info.branch)
            except Exception:
                return p, None

    got = await asyncio.gather(*(fetch(p) for p in code[:MAX_ANALYZED]))
    sources = {p: s for p, s in got if s is not None}
    resp = build_graph(info.repo, sources, other)
    if len(code) > MAX_ANALYZED:
        resp.notes.append(f"Only the first {MAX_ANALYZED} of {len(code)} source files were analyzed.")
    return resp