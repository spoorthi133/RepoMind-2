import asyncio
import json
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from app.github.client import GitHubError, get_github
from app.llm.base import LLMError
from app.llm.factory import get_llm
from app.schemas import (AnalysisResponse, ChatRequest, ChatResponse, CompareRequest, CompareResponse, DiagramRequest,
                         DiagramResponse, IndexRequest, IngestResponse, IssuesRequest, IssuesResponse, ProjectInput,
                         RagIndexResponse, RecommendResponse, Requirements, RepoRef, RoadmapRequest, RoadmapResponse,
                         SearchRequest, SearchResponse)
from app.services import (analysis_service, chat_service, compare_service, concept_recommender, diagram_service,
                          ingestion, issues_service, rag_service, recommender, requirements, roadmap_service)

router = APIRouter(prefix="/api")
log = logging.getLogger("repomind.api")

@router.post("/requirements", response_model=Requirements)
async def analyze_requirements(p: ProjectInput):
    return requirements.analyze(p)


@router.post("/recommend", response_model=RecommendResponse)
async def recommend(p: ProjectInput):
    req = requirements.analyze(p)
    try:
        llm = get_llm()
    except LLMError:
        llm = None  # falls back to keyword matching
    try:
        return await concept_recommender.recommend(get_github(), p, req, llm)
    except GitHubError as e:
        raise HTTPException(e.status, e.message)

@router.post("/repos/ingest", response_model=IngestResponse)
async def ingest_repo(ref: RepoRef):
    try:
        return await ingestion.ingest(get_github(), ref.url)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)


@router.post("/repos/analyze", response_model=AnalysisResponse)
async def analyze_repo(ref: RepoRef):
    try:
        return await analysis_service.analyze_repo(get_github(), ref.url)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)



@router.post("/repos/diagram", response_model=DiagramResponse)
async def repo_diagram(req: DiagramRequest):
    try:
        return await diagram_service.make_diagram(get_github(), req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)



@router.post("/rag/index", response_model=RagIndexResponse)
async def rag_index(req: IndexRequest):
    try:
        return await rag_service.index_repo(get_github(), req.url, req.refresh)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)


@router.post("/rag/search", response_model=SearchResponse)
async def rag_search(req: SearchRequest):
    try:
        return await rag_service.search_repo(get_github(), req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)



@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        return await chat_service.chat(get_github(), get_llm(), req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)
    except LLMError as e:
        raise HTTPException(e.status, e.message)



@router.post("/repos/issues", response_model=IssuesResponse)
async def repo_issues(req: IssuesRequest):
    try:
        return await issues_service.scan_repo(get_github(), req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)



@router.post("/repos/compare", response_model=CompareResponse)
async def compare_repos(req: CompareRequest):
    try:
        llm = get_llm()
    except LLMError:
        llm = None  # comparison still works; the explanation falls back to rules
    try:
        return await compare_service.compare(get_github(), req, llm)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)


@router.post("/repos/roadmap", response_model=RoadmapResponse)
async def repo_roadmap(req: RoadmapRequest):
    try:
        return await roadmap_service.make_roadmap(get_github(), get_llm(), req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except GitHubError as e:
        raise HTTPException(e.status, e.message)
    except LLMError as e:
        raise HTTPException(e.status, e.message)



@router.post("/recommend/stream")
async def recommend_stream(p: ProjectInput):
    """Same as /recommend, but streams live progress as newline-delimited JSON."""
    req = requirements.analyze(p)
    try:
        llm = get_llm()
    except LLMError:
        llm = None
    queue: asyncio.Queue = asyncio.Queue()

    async def work():
        try:
            res = await concept_recommender.recommend(
                get_github(), p, req, llm, progress=lambda m: queue.put_nowait({"type": "progress", "message": m}))
            queue.put_nowait({"type": "result", "data": res.model_dump(mode="json")})
        except GitHubError as e:
            queue.put_nowait({"type": "error", "message": e.message})
        except Exception:
            log.exception("recommend stream failed")
            queue.put_nowait({"type": "error", "message": "Unexpected server error. Check the backend terminal."})
        finally:
            queue.put_nowait(None)

    async def events():
        task = asyncio.create_task(work())
        try:
            while (item := await queue.get()) is not None:
                yield json.dumps(item) + "\n"
        finally:
            task.cancel()  # stop work if the browser disconnects

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})