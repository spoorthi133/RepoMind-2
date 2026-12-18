from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    github_token: str = ""  # never log or return secrets
    github_api: str = "https://api.github.com"
    cache_ttl_seconds: int = 600
    max_file_bytes: int = 200_000
    max_files: int = 3000
    min_relevance: float = 0.25
    # LLM: "gemini" (free tier) or "ollama" (local)
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"


@lru_cache
def get_settings() -> Settings:
    return Settings()