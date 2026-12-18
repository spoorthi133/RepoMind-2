# RepoMind

AI-powered assistant that takes you from a project idea to the right GitHub repository, then helps you understand how its code works, find problems, visualize it and adapt it to your project.

> Status: working backend (FastAPI) and a first React frontend. Some features are heuristic. See [Limitations](#limitations).

## Features

- **Concept-based repo recommendations**: describe your project; an LLM plans the search, GitHub is searched by concept (not by language), and candidates are re-ranked from their README. Each result explains why it is similar, what you could reuse and what is missing.
- **Repository analysis**: file tree, functions, classes, and call, inheritance and import relationships. Uses Python `ast` and Tree-sitter (JavaScript, TypeScript, Java, Go).
- **Diagrams** (Mermaid): function call graph, class diagram and module dependencies, with a simplified view and circular-import detection.
- **Chat about a repo**: hybrid retrieval (keyword + symbol + vector + dependency expansion) feeds an LLM. Answers cite `file:line` and there is an execution-flow mode.
- **Issue detection**: security and quality checks with severity, explanation, fix and example. Secrets are redacted.
- **Repository comparison** and **customization roadmap** (API ready, UI tabs planned).

## Tech stack

Python 3.11, FastAPI, httpx, Pydantic, Tree-sitter, React 18, Vite, Tailwind CSS 4, Mermaid.js. LLM: Google Gemini free tier, or local Ollama.

## Project structure

```
backend/
  app/
    api/routes.py        all endpoints
    github/client.py     GitHub REST client (cache, rate-limit handling)
    analysis/            Python ast + Tree-sitter analyzers, relationship graph
    diagrams/            Mermaid generators
    issues/              issue detection rules and checks
    rag/                 chunking, hybrid retrieval
    llm/                 Gemini and Ollama providers
    services/            business logic (recommend, chat, compare, roadmap, ...)
  tests/
frontend/
  src/components/        Recommend, Chat, Diagrams, Issues, Answer
```

## Setup

Requirements: Python 3.11+, Node.js 18+, a GitHub token and either a Gemini API key or Ollama.

### 1. Backend (PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then edit .env
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

### 2. Frontend (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (calls to `/api` are proxied to the backend).

### 3. Environment variables (`backend/.env`)

| Variable | Description |
|---|---|
| `GITHUB_TOKEN` | Fine-grained token with public repo read access. Without it GitHub allows only 60 requests/hour. |
| `LLM_PROVIDER` | `gemini` (default) or `ollama` |
| `GEMINI_API_KEY` | Key from https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | Model name, e.g. `gemini-3.5-flash-lite`. Model names get retired, so check the models your key can use if you get a 404. |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Local fallback, e.g. `http://localhost:11434` and `qwen2.5-coder:7b` (run `ollama pull <model>` first) |

Restart uvicorn after changing `.env`. `--reload` does not watch it.

## API overview

| Endpoint | Purpose |
|---|---|
| `POST /api/recommend` | Concept-based repository recommendations |
| `POST /api/repos/ingest` | File tree and skipped-file report |
| `POST /api/repos/analyze` | Symbols and call/inheritance/import edges |
| `POST /api/repos/diagram` | Mermaid diagram (`call_graph`, `class_diagram`, `module_deps`; optional `focus`, `simple`) |
| `POST /api/repos/issues` | Potential issues by severity |
| `POST /api/repos/compare` | Compare 2 to 5 repositories with transparent scores |
| `POST /api/repos/roadmap` | Customization roadmap for your project |
| `POST /api/rag/index`, `/api/rag/search` | Build and query the code index |
| `POST /api/chat` | Grounded Q&A with citations (`ask` or `execution_flow` mode) |
| `POST /api/requirements` | Project requirement extraction |
| `GET /health` | Health check |

## Tests

```powershell
cd backend
pytest
```

Tests run offline with fake GitHub and LLM clients.

## Design principles

- Answers are grounded in retrieved code and cite files and lines. If nothing relevant is found, the assistant says so instead of guessing.
- Only verified relationships are drawn in diagrams. Ambiguous calls are omitted, not guessed.
- Static analysis never claims code is secure or bug-free.
- Repository code is never executed. Secrets found in code are redacted in results.
- API keys stay on the server. Never commit `.env`.

## Limitations

- Static, pattern-based analysis: it can miss problems and produce false positives.
- Parsers cover Python, JavaScript, TypeScript, Java and Go. Other languages are listed as unsupported.
- At most 80 source files per repository are indexed. Imports are resolved only for Python, JS/TS and Java.
- The vector retriever is a lightweight hashed sub-word matcher, not a neural embedding model.
- The index and chat sessions live in memory and are lost on restart.
- Recommendation quality depends on the LLM. Without one, it falls back to keyword matching.
- Large repositories can be slow on first analysis because of GitHub API latency.
- Frontend: no Compare, Roadmap or file-explorer tabs yet, and no saved history.

## Roadmap

Compare and Roadmap tabs, repository file explorer, SQLite persistence, neural embeddings with a vector database, more language analyzers.
