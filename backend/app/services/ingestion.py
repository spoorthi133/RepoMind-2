import re
from pathlib import PurePosixPath
from app.config import get_settings
from app.github.client import GitHubClient
from app.schemas import FileEntry, IngestResponse, SkippedFile

IGNORED_DIRS = {"node_modules", ".git", "dist", "build", "__pycache__", "venv", ".venv", "vendor", "target", ".next"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".gz", ".exe", ".dll", ".so", ".bin", ".pyc",
              ".woff", ".woff2", ".ttf", ".ico", ".mp4", ".mp3", ".lock", ".min.js", ".pt", ".onnx", ".h5"}
LANG_BY_EXT = {".py": "Python", ".java": "Java", ".c": "C", ".h": "C", ".cpp": "C++", ".js": "JavaScript",
               ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".cs": "C#", ".go": "Go",
               ".php": "PHP", ".rb": "Ruby", ".rs": "Rust"}


def parse_repo_url(url: str) -> tuple[str, str]:
    m = re.match(r"^https?://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url.strip())
    if not m:
        raise ValueError("Expected a URL like https://github.com/owner/name")
    return m.group(1), m.group(2)


def skip_reason(path: str, size: int, max_bytes: int) -> str | None:
    p = PurePosixPath(path)
    if any(part in IGNORED_DIRS for part in p.parts):
        return "ignored folder"
    if p.suffix.lower() in BINARY_EXT or path.endswith(".min.js"):
        return "binary/generated"
    if size > max_bytes:
        return f"too large ({size} bytes)"
    return None


def should_index(path: str, size: int, max_bytes: int) -> bool:
    return skip_reason(path, size, max_bytes) is None


def render_tree(paths: list[str], max_lines: int = 400) -> str:
    lines, seen = [], set()
    for path in sorted(paths):
        parts = path.split("/")
        for i, part in enumerate(parts):
            key = "/".join(parts[: i + 1])
            if key not in seen:
                seen.add(key)
                lines.append("  " * i + part + ("/" if i < len(parts) - 1 else ""))
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"... ({len(lines) - max_lines} more entries)"]
    return "\n".join(lines)


async def ingest(gh: GitHubClient, url: str) -> IngestResponse:
    s = get_settings()
    owner, name = parse_repo_url(url)
    repo = await gh.get_repo(owner, name)
    branch = repo["default_branch"]
    tree = await gh.get_tree(owner, name, branch)
    blobs = [t for t in tree.get("tree", []) if t["type"] == "blob"]
    skipped = []
    kept = []
    for t in blobs:
        why = skip_reason(t["path"], t.get("size", 0), s.max_file_bytes)
        (skipped.append(SkippedFile(path=t["path"], reason=why)) if why else kept.append(t))
    truncated = tree.get("truncated", False) or len(kept) > s.max_files
    kept = kept[: s.max_files]
    files = [FileEntry(path=t["path"], size=t.get("size", 0),
                       language=LANG_BY_EXT.get(PurePosixPath(t["path"]).suffix.lower())) for t in kept]
    return IngestResponse(repo=f"{owner}/{name}", branch=branch, total_files=len(blobs),
                          indexed_files=len(files), skipped=len(blobs) - len(files), skipped_files=skipped[:200],
                          truncated=truncated, tree=render_tree([f.path for f in files]), files=files)