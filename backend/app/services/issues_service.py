from collections import Counter
from app.github.client import GitHubClient
from app.issues.engine import scan
from app.issues.rules import ORDER
from app.schemas import IssuesRequest, IssuesResponse
from app.services import rag_service


async def scan_repo(gh: GitHubClient, req: IssuesRequest) -> IssuesResponse:
    idx, _ = await rag_service.get_index(gh, req.url)  # shares the cached index; no extra GitHub calls
    issues = [i for i in scan(idx.sources, idx.analysis) if ORDER[i.severity] <= ORDER[req.min_severity]]
    return IssuesResponse(
        repo=idx.repo, scanned_files=len(idx.sources), total=len(issues),
        counts=dict(Counter(i.severity for i in issues)), issues=issues,
        notes=["Static, pattern-based analysis: it can miss problems and can report false positives. "
               "It does not prove the code is secure or bug-free.",
               "Not covered: undefined variables, null-reference analysis, performance profiling and most non-Python deep checks.",
               "Only the files in the index were scanned (up to 80 source files plus docs/config). Secret values are redacted in results."])