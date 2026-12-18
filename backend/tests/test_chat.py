import asyncio
from app.rag.index import build_index
from app.schemas import ChatRequest
from app.services import chat_service, rag_service

AUTH = '''def hash_password(pw):
    return pw[::-1]

def verify_user(name, pw):
    return hash_password(pw) == name
'''


class FakeLLM:
    def __init__(self):
        self.calls = []

    async def generate(self, system, messages):
        self.calls.append((system, messages))
        return "Verified from the code: verify_user calls hash_password [1]."


def _setup(monkeypatch):
    async def fake_get_index(gh, url, refresh=False):
        return build_index("t/t", {"auth.py": AUTH}, {}), {}
    monkeypatch.setattr(rag_service, "get_index", fake_get_index)
    chat_service._SESSIONS.clear()


def _run(llm, **kw):
    return asyncio.run(chat_service.chat(None, llm, ChatRequest(url="https://github.com/t/t", **kw)))


def test_prompt_is_grounded_and_sources_returned(monkeypatch):
    _setup(monkeypatch)
    llm = FakeLLM()
    r = _run(llm, message="what does verify_user do")
    system, msgs = llm.calls[0]
    assert "Never invent" in system
    assert "auth.py:L" in msgs[-1]["content"] and "def verify_user" in msgs[-1]["content"]
    assert r.sources and r.sources[0].file == "auth.py" and "hash_password" in r.answer


def test_no_context_means_no_llm_call(monkeypatch):
    _setup(monkeypatch)
    llm = FakeLLM()
    r = _run(llm, message="zzzqqq xxyyzz")
    assert llm.calls == [] and "won't guess" in r.answer and r.sources == []


def test_session_memory_and_followup_retrieval(monkeypatch):
    _setup(monkeypatch)
    llm = FakeLLM()
    r1 = _run(llm, message="explain verify_user")
    r2 = _run(llm, message="and why?", session_id=r1.session_id)
    assert len(llm.calls) == 2 and len(llm.calls[1][1]) == 3  # 2 history msgs + new prompt
    assert r2.sources  # short follow-up still retrieved code


def test_execution_flow_mode_adds_instruction(monkeypatch):
    _setup(monkeypatch)
    llm = FakeLLM()
    _run(llm, message="explain verify_user", mode="execution_flow")
    assert "execution flow" in llm.calls[0][1][-1]["content"]