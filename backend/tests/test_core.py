import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.schemas import ProjectInput
from app.services import ingestion, recommender, requirements

DESC = "I want to build an AI-powered PDF question-answering chatbot using RAG in Python"


def test_requirements_extracts_tech_and_language():
    r = requirements.analyze(ProjectInput(description=DESC))
    assert "rag" in r.technologies and "pdf" in r.technologies
    assert r.language == "Python"


def test_parse_repo_url():
    assert ingestion.parse_repo_url("https://github.com/a/b.git") == ("a", "b")
    with pytest.raises(ValueError):
        ingestion.parse_repo_url("https://example.com/a/b")


def test_should_index_filters():
    assert not ingestion.should_index("node_modules/x.js", 10, 1000)
    assert not ingestion.should_index("img/a.png", 10, 1000)
    assert not ingestion.should_index("big.py", 5000, 1000)
    assert ingestion.should_index("src/app.py", 100, 1000)


def test_score_not_stars_only():
    req = requirements.analyze(ProjectInput(description=DESC))
    good = {"name": "pdf-rag-chat", "description": "PDF chatbot with RAG", "topics": ["rag"], "language": "Python",
            "stargazers_count": 10, "pushed_at": "2026-10-01T00:00:00Z"}
    bad = {"name": "unrelated", "description": "game engine", "topics": [], "language": "C++",
           "stargazers_count": 90000, "pushed_at": "2026-10-01T00:00:00Z"}
    assert recommender.score(req, good, "")[0] > recommender.score(req, bad, "")[0]


def test_api_validation_and_health():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert c.post("/api/requirements", json={"description": "short"}).status_code == 422
    assert c.post("/api/requirements", json={"description": DESC}).status_code == 200
