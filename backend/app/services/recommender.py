import math
from datetime import datetime, timezone
from app.config import get_settings
from app.github.client import GitHubClient
from app.schemas import Requirements, RepoRecommendation


def build_queries(req: Requirements) -> list[str]:
    lang = f" language:{req.language}" if req.language else ""
    core = " ".join((req.technologies or req.keywords)[:4])
    broad = " ".join(req.keywords[:3])
    return list(dict.fromkeys([f"{core}{lang} archived:false fork:false", f"{broad}{lang} archived:false fork:false"]))


def score(req: Requirements, repo: dict, readme: str) -> tuple[float, list[str]]:
    text = " ".join([repo["name"], repo.get("description") or "", " ".join(repo.get("topics", [])), readme[:3000]]).lower()
    matched = [k for k in req.keywords if k.lower() in text]
    coverage = len(matched) / max(len(req.keywords), 1)
    lang = 1.0 if not req.language or (repo.get("language") or "").lower() == req.language.lower() else 0.0
    topics = len(set(map(str.lower, repo.get("topics", []))) & set(req.keywords)) / max(len(req.keywords), 1)
    pushed = repo.get("pushed_at")
    fresh = 0.0
    if pushed:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days
        fresh = max(0.0, 1 - age / 730)
    popularity = min(math.log10(repo.get("stargazers_count", 0) + 1) / 5, 1)
    return round(0.55 * coverage + 0.15 * lang + 0.1 * topics + 0.12 * fresh + 0.08 * popularity, 3), matched


def explain(req: Requirements, repo: dict, matched: list[str]) -> tuple[str, list[str]]:
    why = (f"Matches your project on: {', '.join(matched)}." if matched else "Weak keyword overlap.")
    why += f" Written in {repo.get('language') or 'unknown language'}. (Derived from GitHub metadata/README; verify by opening the repo.)"
    limits = []
    if req.language and repo.get("language") != req.language:
        limits.append(f"Primary language is {repo.get('language')}, not {req.language}.")
    missing = [k for k in req.keywords if k not in matched]
    if missing:
        limits.append(f"No evidence in metadata/README for: {', '.join(missing[:4])}.")
    return why, limits


async def recommend(gh: GitHubClient, req: Requirements, limit: int = 5) -> list[RepoRecommendation]:
    seen: dict[str, dict] = {}
    for q in build_queries(req):
        for r in await gh.search_repos(q, sort=None):
            seen.setdefault(r["full_name"], r)
    ranked = []
    for r in list(seen.values())[:20]:
        owner, name = r["full_name"].split("/")
        readme = await gh.get_readme(owner, name)
        s, matched = score(req, r, readme)
        if s >= get_settings().min_relevance:
            ranked.append((s, matched, r))
    ranked.sort(key=lambda x: x[0], reverse=True)
    out = []
    for s, matched, r in ranked[:limit]:
        why, limits = explain(req, r, matched)
        out.append(RepoRecommendation(
            full_name=r["full_name"], url=r["html_url"], description=r.get("description"),
            language=r.get("language"), topics=r.get("topics", []), stars=r["stargazers_count"],
            last_push=r.get("pushed_at"), relevance=s, matched_keywords=matched,
            why_it_helps=why, limitations=limits))
    return out
