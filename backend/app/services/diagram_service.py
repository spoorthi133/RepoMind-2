from app.diagrams import mermaid
from app.github.client import GitHubClient
from app.schemas import DiagramRequest, DiagramResponse
from app.services.analysis_service import analyze_repo

RENDERERS = {"call_graph": mermaid.call_graph, "class_diagram": mermaid.class_diagram, "module_deps": mermaid.module_deps}


async def make_diagram(gh: GitHubClient, req: DiagramRequest) -> DiagramResponse:
    analysis = await analyze_repo(gh, req.url)  # GitHub responses are cached by the client
    code, expl, notes, truncated = RENDERERS[req.type](analysis, req.focus, req.max_nodes, req.simple)
    notes = notes + analysis.notes[:1]
    if truncated:
        notes.append("Diagram truncated to the most connected nodes. Use 'focus' to zoom in.")
    return DiagramResponse(type=req.type, mermaid=code, explanation=expl, notes=notes, truncated=truncated)