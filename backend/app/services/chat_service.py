import uuid
from collections import OrderedDict
from app.github.client import GitHubClient
from app.llm.base import LLM
from app.rag.embeddings import tokenize
from app.rag.index import format_context
from app.schemas import ChatRequest, ChatResponse, SourceRef
from app.services import rag_service

SYSTEM = """You are RepoMind, a software engineering assistant that explains a GitHub repository to developers and beginners.

Rules you must follow:
1. Answer ONLY from the retrieved code and docs provided in the user message. Never invent files, functions, classes, parameters, or behavior.
2. Cite evidence inline as [n] using the numbers of the retrieved items, and name the file and function, e.g. "`parse_args` in src/app/cli.py [2]".
3. Keep two labelled parts when useful: "Verified from the code:" (what the retrieved code shows) and "Suggestions:" (your own recommendations, clearly marked as not verified).
4. If the retrieved context is not enough to answer, say exactly what is missing and which file or function the user could ask about next. Do not guess.
5. Explain in beginner-friendly language, keeping technical terms but defining them briefly.
6. Everything you say about execution is static analysis of the code shown. You have not run it. Do not claim runtime behavior or outputs you cannot see in the code.
7. Do not draw diagrams here; if the user wants one, tell them to request a call graph, class diagram or dependency diagram.
8. Never claim code is secure or bug-free."""

FLOW_HINT = ("\n\nThe user wants the execution flow. Explain step by step in order: where execution starts, what is "
             "called next, how data is passed, branches and loops, external libraries, and what is returned. "
             "Reference the real file and function for each step. If a step is not visible in the retrieved code, "
             "say so instead of filling the gap.")
NO_CONTEXT = ("I couldn't find code or docs in this repository that match your question, so I won't guess. "
              "Try naming a specific function, class or file, or rephrase with terms used in the project.")
MAX_TURNS, MAX_SESSIONS = 6, 100
_SESSIONS: OrderedDict[str, list[dict]] = OrderedDict()


async def chat(gh: GitHubClient, llm: LLM, req: ChatRequest) -> ChatResponse:
    sid = req.session_id or uuid.uuid4().hex
    history = _SESSIONS.get(sid, [])
    idx, _ = await rag_service.get_index(gh, req.url)
    query = req.message
    if history and len(tokenize(query)) < 5:  # short follow-up: borrow the previous question for retrieval
        query = f"{history[-2]['content']} {query}"
    hits = idx.search(query, 12 if req.mode == "execution_flow" else 8)
    if hits:
        prompt = (f"Repository: {idx.repo}\n\nRetrieved items (cite as [n]):\n\n{format_context(hits)}\n\n"
                  f"Question: {req.message}" + (FLOW_HINT if req.mode == "execution_flow" else ""))
        answer = await llm.generate(SYSTEM, history + [{"role": "user", "content": prompt}])
    else:
        answer = NO_CONTEXT
    _SESSIONS[sid] = (history + [{"role": "user", "content": req.message},
                                 {"role": "assistant", "content": answer}])[-MAX_TURNS * 2:]
    _SESSIONS.move_to_end(sid)
    while len(_SESSIONS) > MAX_SESSIONS:
        _SESSIONS.popitem(last=False)
    sources = [SourceRef(n=n, file=h.chunk.file, line_start=h.chunk.line_start, line_end=h.chunk.line_end,
                         name=h.chunk.name, kind=h.chunk.kind) for n, h in enumerate(hits, 1)]
    return ChatResponse(session_id=sid, answer=answer, sources=sources)