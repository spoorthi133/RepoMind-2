import base64
import logging
import time
import httpx
from app.config import get_settings

log = logging.getLogger("repomind.github")


class GitHubError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class GitHubClient:
    """Async GitHub REST client with TTL caching and rate-limit handling."""

    def __init__(self):
        s = get_settings()
        self.s = s
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "RepoMind"}
        if s.github_token:
            headers["Authorization"] = f"Bearer {s.github_token}"
        self.http = httpx.AsyncClient(base_url=s.github_api, headers=headers,
                                    timeout=httpx.Timeout(60.0, connect=15.0), follow_redirects=True)
        self._cache: dict[str, tuple[float, object]] = {}

    async def _get(self, path: str, params: dict | None = None):
        key = path + repr(sorted((params or {}).items()))
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < self.s.cache_ttl_seconds:
            return hit[1]
            r = None
        for attempt in range(2):  # one retry on timeout
            try:
                r = await self.http.get(path, params=params)
                break
            except httpx.TimeoutException:
                if attempt == 1:
                    raise GitHubError(504, "GitHub took too long to respond. Try again, or try a smaller repository.")
            except httpx.HTTPError:
                raise GitHubError(502, "Could not reach GitHub. Check your internet connection.")
        if r.status_code in (403, 429) and r.headers.get("x-ratelimit-remaining") == "0":
            reset = r.headers.get("x-ratelimit-reset", "?")
            raise GitHubError(429, f"GitHub rate limit reached (resets at epoch {reset}). Add a GITHUB_TOKEN.")
        if r.status_code == 404:
            raise GitHubError(404, "Not found, or private without access.")
        if r.status_code >= 400:
            log.warning("GitHub %s on %s", r.status_code, path)
            raise GitHubError(r.status_code, "GitHub request failed.")
        data = r.json()
        self._cache[key] = (time.time(), data)
        return data

    async def search_repos(self, query: str, per_page: int = 15, sort: str | None = "stars") -> list[dict]:
        params = {"q": query, "per_page": per_page}
        if sort:  # sort=None uses GitHub's "best match" ranking
            params.update({"sort": sort, "order": "desc"})
        data = await self._get("/search/repositories", params)
        return data.get("items", [])

    async def get_repo(self, owner: str, name: str) -> dict:
        return await self._get(f"/repos/{owner}/{name}")

    async def get_readme(self, owner: str, name: str) -> str:
        try:
            d = await self._get(f"/repos/{owner}/{name}/readme")
            return base64.b64decode(d["content"]).decode("utf-8", "ignore")
        except GitHubError:
            return ""

    async def get_tree(self, owner: str, name: str, branch: str) -> dict:
        return await self._get(f"/repos/{owner}/{name}/git/trees/{branch}", {"recursive": "1"})

    async def get_file(self, owner: str, name: str, path: str, ref: str) -> str:
        d = await self._get(f"/repos/{owner}/{name}/contents/{path}", {"ref": ref})
        return base64.b64decode(d["content"]).decode("utf-8", "ignore")


_client: GitHubClient | None = None


def get_github() -> GitHubClient:
    global _client
    if _client is None:
        _client = GitHubClient()
    return _client
