from app.config import get_settings
from app.llm.base import LLM, LLMError
from app.llm.gemini import GeminiLLM
from app.llm.ollama import OllamaLLM


def get_llm() -> LLM:
    s = get_settings()
    if s.llm_provider == "gemini":
        if not s.gemini_api_key:
            raise LLMError(503, "GEMINI_API_KEY is not set in .env (restart the server after adding it).")
        return GeminiLLM(s.gemini_api_key, s.gemini_model)
    if s.llm_provider == "ollama":
        return OllamaLLM(s.ollama_url, s.ollama_model)
    raise LLMError(503, f"Unknown LLM_PROVIDER '{s.llm_provider}' (use 'gemini' or 'ollama').")