from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class ProjectInput(BaseModel):
    description: str = Field(min_length=15, max_length=4000)
    language: str | None = None
    preferences: list[str] = []


class Requirements(BaseModel):
    objective: str
    keywords: list[str]
    technologies: list[str]
    language: str | None
    modules: list[str]
    constraints: list[str]


class RepoRecommendation(BaseModel):
    full_name: str
    url: str
    description: str | None
    language: str | None
    topics: list[str]
    stars: int
    last_push: str | None
    relevance: float
    matched_keywords: list[str]
    why_it_helps: str
    limitations: list[str]
    concept_score: int | None = None
    reusable: list[str] = []
    missing: list[str] = []


class RecommendResponse(BaseModel):
    requirements: Requirements
    recommendations: list[RepoRecommendation]
    message: str | None = None
    queries_used: list[str] = []
    notes: list[str] = []

class RepoRef(BaseModel):
    url: str = Field(description="https://github.com/owner/name")


class FileEntry(BaseModel):
    path: str
    size: int
    language: str | None


class SkippedFile(BaseModel):
    path: str
    reason: str


class IngestResponse(BaseModel):
    repo: str
    branch: str
    total_files: int
    indexed_files: int
    skipped: int
    skipped_files: list[SkippedFile] = []
    truncated: bool
    tree: str
    files: list[FileEntry]


class SymbolOut(BaseModel):
    kind: str  # function | class | method
    qualname: str
    file: str
    line_start: int
    line_end: int
    bases: list[str] = []


class EdgeOut(BaseModel):
    type: str  # calls | inherits | imports
    source: str
    target: str
    line: int | None = None
    resolved: bool = True
    note: str | None = None


class AnalysisResponse(BaseModel):
    repo: str
    analyzed_files: int
    unsupported_files: list[str]
    parse_errors: list[str]
    symbols: list[SymbolOut]
    edges: list[EdgeOut]
    notes: list[str]
    analyzed_paths: list[str] = []



class DiagramRequest(BaseModel):
    url: str
    type: Literal["call_graph", "class_diagram", "module_deps"]
    focus: str | None = Field(default=None, description="Optional function/class/file name to center on")
    max_nodes: int = Field(default=40, ge=3, le=120)
    simple: bool = False


class DiagramResponse(BaseModel):
    type: str
    mermaid: str
    explanation: list[str]
    notes: list[str]
    truncated: bool



class IndexRequest(BaseModel):
    url: str
    refresh: bool = False


class RagIndexResponse(BaseModel):
    repo: str
    files_indexed: int
    chunks: int
    by_kind: dict[str, int]
    notes: list[str]


class SearchRequest(BaseModel):
    url: str
    query: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=8, ge=1, le=15)


class ChunkHit(BaseModel):
    chunk_id: str
    file: str
    language: str | None
    kind: str
    name: str
    line_start: int
    line_end: int
    score: float
    retrieved_by: list[str]
    text: str


class SearchResponse(BaseModel):
    repo: str
    query: str
    hits: list[ChunkHit]
    context: str



class ChatRequest(BaseModel):
    url: str
    message: str = Field(min_length=2, max_length=2000)
    session_id: str | None = None
    mode: Literal["ask", "execution_flow"] = "ask"


class SourceRef(BaseModel):
    n: int
    file: str
    line_start: int
    line_end: int
    name: str
    kind: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[SourceRef]



class IssueOut(BaseModel):
    rule: str
    severity: Literal["Critical", "High", "Medium", "Low", "Informational"]
    file: str
    line: int | None = None
    title: str
    description: str
    impact: str
    suggestion: str
    example: str | None = None


class IssuesRequest(BaseModel):
    url: str
    min_severity: Literal["Critical", "High", "Medium", "Low", "Informational"] = "Informational"


class IssuesResponse(BaseModel):
    repo: str
    scanned_files: int
    total: int
    counts: dict[str, int]
    issues: list[IssueOut]
    notes: list[str]



class CompareRequest(BaseModel):
    urls: list[str] = Field(min_length=2, max_length=5)
    project: str | None = Field(default=None, min_length=15, max_length=4000)
    language: str | None = None


class RepoFacts(BaseModel):
    full_name: str
    url: str
    description: str | None
    language: str | None
    license: str | None
    stars: int
    forks: int
    last_push_days: int | None
    archived: bool
    open_issues: int
    source_files: int
    symbols: int
    lines_of_code: int
    test_files: int
    has_tests: bool
    has_ci: bool
    doc_files: int
    dependency_count: int | None
    readme_chars: int
    readme_topics: list[str]
    issue_counts: dict[str, int]
    issue_density: float
    relevance: float | None
    matched_keywords: list[str]


class RepoScores(BaseModel):
    relevance: int | None
    maintenance: int
    documentation: int
    code_quality: int
    tests: int
    simplicity: int | None
    overall: int


class CompareItem(BaseModel):
    facts: RepoFacts
    scores: RepoScores


class CompareResponse(BaseModel):
    items: list[CompareItem]
    best: str
    table_markdown: str
    explanation: str
    explanation_source: Literal["llm", "rules"]
    notes: list[str]


class RoadmapRequest(BaseModel):
    url: str
    project: str = Field(min_length=15, max_length=4000)
    language: str | None = None


class RoadmapItem(BaseModel):
    text: str
    files: list[str] = []


class RoadmapStep(BaseModel):
    title: str
    details: str = ""
    files: list[str] = []


class RoadmapResponse(BaseModel):
    repo: str
    requirements: Requirements
    reuse_directly: list[RoadmapItem] = []
    modify: list[RoadmapItem] = []
    build_from_scratch: list[RoadmapItem] = []
    dependencies: list[str] = []
    configuration: list[str] = []
    api_integrations: list[str] = []
    database_changes: list[str] = []
    folder_structure: str = ""
    steps: list[RoadmapStep] = []
    testing: list[str] = []
    notes: list[str] = []