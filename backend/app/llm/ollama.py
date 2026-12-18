import httpx
from app.llm.base import LLMError


class OllamaLLM:
    def __init__(self, url: str, model: str):
        self.url, self.model = url.rstrip("/"), model

    async def generate(self, system: str, messages: list[dict]) -> str:
        body = {"model": self.model, "stream": False, "options": {"temperature": 0.2},
                "messages": [{"role": "system", "content": system}, *messages]}
        try:
            async with httpx.AsyncClient(timeout=300) as c:
                r = await c.post(f"{self.url}/api/chat", json=body)
        except httpx.HTTPError:
            raise LLMError(503, f"Ollama is not reachable at {self.url}. Is it running?")
        if r.status_code == 404:
            raise LLMError(503, f"Model '{self.model}' not found. Run: ollama pull {self.model}")
        if r.status_code >= 400:
            raise LLMError(502, f"Ollama error {r.status_code}.")
        return r.json()["message"]["content"].strip()