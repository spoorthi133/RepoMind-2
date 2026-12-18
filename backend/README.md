# RepoMind backend (stage 1)
    pip install -r requirements.txt
    cp .env.example .env   # add GITHUB_TOKEN to avoid rate limits
    uvicorn app.main:app --reload
    pytest
Endpoints: POST /api/requirements, /api/recommend, /api/repos/ingest. Docs at /docs.
Next stages: Tree-sitter parsing, RAG index, issue detection, diagrams, React UI.
