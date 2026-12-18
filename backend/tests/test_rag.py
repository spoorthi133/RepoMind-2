from app.rag.chunker import chunk_markdown
from app.rag.index import build_index, format_context

AUTH = '''import hashlib

def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def verify_user(name, pw):
    stored = load_record(name)
    return stored == hash_password(pw)

def load_record(name):
    return open(name).read()
'''
PDF = '''class PdfLoader:
    def load(self, path):
        return split_pages(path)

def split_pages(path):
    return path.split(",")
'''
README = "# Demo\nA demo app.\n## Setup\nRun pip install.\n"


def _idx():
    return build_index("t/t", {"auth.py": AUTH, "pdf.py": PDF}, {"README.md": README})


def test_chunks_follow_symbol_boundaries():
    idx = _idx()
    c = next(c for c in idx.chunks if c.name == "hash_password")
    assert (c.file, c.line_start, c.line_end, c.kind) == ("auth.py", 3, 4, "function")
    assert any(c.kind == "file_header" for c in idx.chunks)


def test_exact_symbol_query_ranks_first():
    hits = _idx().search("what does verify_user do", 5)
    assert hits[0].chunk.name == "verify_user" and "symbol" in hits[0].via


def test_dependency_expansion_adds_callees():
    hits = _idx().search("explain verify_user", 3)
    extra = {h.chunk.name for h in hits if h.via == ["dependency"]}
    assert {"hash_password", "load_record"} <= extra


def test_natural_language_query():
    hits = _idx().search("how are PDF pages split", 3)
    assert any(h.chunk.name in {"split_pages", "PdfLoader.load"} for h in hits)


def test_markdown_sections_and_context_citations():
    docs = chunk_markdown("README.md", "# Demo\nA demo.\n## Setup\nRun pip.\n")
    assert [d.name for d in docs] == ["Demo", "Setup"]
    ctx = format_context(_idx().search("verify_user", 2))
    assert "auth.py:L" in ctx


def test_empty_and_nonsense_query():
    assert _idx().search("the a is", 5) == []