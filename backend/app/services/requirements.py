import re
from app.schemas import ProjectInput, Requirements

STOP = set("i want to a an the and or for with that using use build make create of in on my is it be can app project system".split())
LANGS = {"python": "Python", "javascript": "JavaScript", "typescript": "TypeScript", "java": "Java",
         "go": "Go", "golang": "Go", "rust": "Rust", "c++": "C++", "c#": "C#", "php": "PHP", "ruby": "Ruby"}
TECH = ["rag", "langchain", "llamaindex", "fastapi", "flask", "django", "react", "vue", "next.js", "node",
        "postgres", "sqlite", "mongodb", "chromadb", "faiss", "openai", "pdf", "chatbot", "docker",
        "tensorflow", "pytorch", "streamlit", "graphql", "redis", "embeddings", "llm"]
MODULES = {"pdf": "Document ingestion/parsing", "rag": "Retrieval + embeddings + vector store",
           "chatbot": "Chat interface and conversation state", "llm": "LLM orchestration",
           "auth": "Authentication", "api": "REST API layer", "database": "Persistence layer"}


def analyze(p: ProjectInput) -> Requirements:
    """Heuristic analyzer. Swap in an LLM-backed version behind the same signature."""
    text = p.description.lower()
    words = re.findall(r"[a-z0-9+#.]+", text)
    tech = [t for t in TECH if re.search(rf"(?<![a-z]){re.escape(t)}(?![a-z])", text)]
    tech += [t.lower() for t in p.preferences if t.lower() not in tech]
    lang = p.language or next((LANGS[w] for w in words if w in LANGS), None)
    kws = list(dict.fromkeys(tech + [w for w in words if len(w) > 3 and w not in STOP]))[:8]
    mods = [v for k, v in MODULES.items() if k in text or k in tech] or ["Core application logic"]
    cons = [f"Language: {lang}"] if lang else []
    cons += [f"Preference: {x}" for x in p.preferences]
    return Requirements(objective=p.description.strip()[:200], keywords=kws, technologies=tech,
                        language=lang, modules=mods, constraints=cons)
