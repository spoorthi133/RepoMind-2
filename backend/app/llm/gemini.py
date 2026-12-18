import httpx
from app.llm.base import LLMError


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        self.key, self.model = api_key, model

    async def generate(self, system: str, messages: list[dict]) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [{"text": m["content"]}]} for m in messages],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        try:
            async with httpx.AsyncClient(timeout=90) as c:
                r = await c.post(url, json=body, headers={"x-goog-api-key": self.key})
        except httpx.HTTPError:
            raise LLMError(502, "Could not reach the Gemini API.")
        if r.status_code == 429:
            raise LLMError(429, "Gemini free-tier limit reached. Wait a minute and retry, or switch LLM_PROVIDER.")
        if r.status_code in (400, 401, 403, 404):
            try:
                detail = r.json()["error"]["message"]
            except Exception:
                detail = r.text[:200]
            raise LLMError(401, f"Gemini rejected the request ({r.status_code}): {detail}")
        if r.status_code >= 400:
            raise LLMError(502, f"Gemini error {r.status_code}.")
        try:
            parts = r.json()["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts).strip()
        except (KeyError, IndexError):
            raise LLMError(502, "Gemini returned no answer (the response may have been blocked).")