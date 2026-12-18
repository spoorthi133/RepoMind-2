import asyncio
import json
import pytest
from app.llm.base import LLMError
from app.rag.index import build_index
from app.schemas import CompareRequest, RoadmapRequest
from app.services import compare_service, rag_service, roadmap_service

CODE = "import os\n\ndef load(path):\n    with open(path) as f:\n        return f.read()\n\ndef main():\n    return load('x')\n"
README = "# Tool\n## Installation\npip install tool\n## Usage\nrun it\n" + "text " * 400


def _repo(name, stars, pushed, license_=True):
    return {"full_name": name, "html_url": f"https://github.com/{name}", "description": "pdf rag chatbot", "language": "Python",
            "license": {"spdx_id": "MIT"} if license_ else None, "stargazers_count": stars, "forks_count": 1,
            "pushed_at": pushed, "archived": False, "open_issues_count": 3, "name": name.split("/")[1], "topics": ["rag"]}


class FakeGH:
    def __init__(self, repos, readmes):
        self.repos, self.readmes = repos, readmes

    async def get_repo(self, o, n):
        return self.repos[f"{o}/{n}"]

    async def get_readme(self, o, n):
        return self.readmes[f"{o}/{n}"]


def _patch(monkeypatch, paths_by_repo):
    async def fake(gh, url, refresh=False):
        key = url.split("github.com/")[1]
        paths = paths_by_repo[key]
        return build_index(key, {"src/app.py": CODE}, {"requirements.txt": "flask\nrequests\n"}), {"paths": paths, "truncated_code": False}
    monkeypatch.setattr(rag_service, "get_index", fake)


def test_scores_do_not_depend_on_stars(monkeypatch):
    good = "a/good"
    bad = "b/popular"
    _patch(monkeypatch, {good: ["src/app.py", "tests/test_app.py", ".github/workflows/ci.yml", "README.md", "docs/a.md", "docs/b.md"],
                         bad: ["src/app.py"]})
    gh = FakeGH({good: _repo(good, 5, "2026-12-01T00:00:00Z"), bad: _repo(bad, 90000, "2022-01-01T00:00:00Z", False)},
                {good: README, bad: ""})
    r = asyncio.run(compare_service.compare(gh, CompareRequest(urls=[f"https://github.com/{good}", f"https://github.com/{bad}"],
                                                                project="I want a PDF question answering chatbot using RAG"), None))
    assert r.best == good and r.explanation_source == "rules"
    assert r.items[0].scores.overall > r.items[1].scores.overall
    assert "| OVERALL (0-100) |" in r.table_markdown and "Stars (info only" in r.table_markdown


def test_count_dependencies():
    assert compare_service.count_dependencies({"requirements.txt": "a\n# c\nb\n-r x\n"}) == 2
    assert compare_service.count_dependencies({"package.json": '{"dependencies":{"a":"1"},"devDependencies":{"b":"1"}}'}) == 2
    assert compare_service.count_dependencies({"x.py": ""}) is None


def test_compare_needs_two_distinct_repos(monkeypatch):
    with pytest.raises(ValueError):
        asyncio.run(compare_service.compare(None, CompareRequest(urls=["https://github.com/a/b", "https://github.com/A/B/"]), None))


class FakeLLM:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    async def generate(self, system, messages):
        self.calls += 1
        return self.replies.pop(0)


ROADMAP = {"reuse_directly": [{"text": "Reuse load()", "files": ["src/app.py", "ghost/missing.py"]}],
           "modify": [], "build_from_scratch": [{"text": "Add PDF parsing", "files": []}], "dependencies": ["pypdf"],
           "configuration": [], "api_integrations": [], "database_changes": [], "folder_structure": "src/",
           "steps": [{"title": "Add parser", "details": "x", "files": ["src/app.py"]}], "testing": ["pytest"]}


def test_roadmap_removes_invented_files_and_retries_bad_json(monkeypatch):
    _patch(monkeypatch, {"a/b": ["src/app.py", "requirements.txt"]})
    llm = FakeLLM(["sorry, here you go", "```json\n" + json.dumps(ROADMAP) + "\n```"])
    r = asyncio.run(roadmap_service.make_roadmap(None, llm, RoadmapRequest(url="https://github.com/a/b", project="PDF question answering chatbot with RAG")))
    assert llm.calls == 2
    assert r.reuse_directly[0].files == ["src/app.py"]
    assert any("removed" in n for n in r.notes) and r.dependencies == ["pypdf"]


def test_roadmap_invalid_json_raises(monkeypatch):
    _patch(monkeypatch, {"a/b": ["src/app.py"]})
    with pytest.raises(LLMError):
        asyncio.run(roadmap_service.make_roadmap(None, FakeLLM(["nope", "still nope"]), RoadmapRequest(url="https://github.com/a/b", project="PDF question answering chatbot with RAG")))