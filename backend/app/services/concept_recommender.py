"""Finds repositories similar to the user's project in CONCEPT (not language): LLM plan -> many concept queries
-> candidate pool -> README-grounded LLM re-ranking. Falls back to keyword matching if no LLM is available."""
import asyncio
import json
import logging
import math
import re
import time
from datetime import datetime, timezone
from app.github.client import GitHubClient, GitHubError
from app.llm.base import LLM, LLMError
from app.rag.embeddings import STOP, tokenize
from app.schemas import ProjectInput, RecommendResponse, RepoRecommendation, Requirements
from app.services import recommender
from app.services.requirements import LANGS
from app.services.roadmap_service import parse_json

log = logging.getLogger("repomind.recommend")
FILTER = "archived:false fork:false stars:>=10"
MIN_CONCEPT = 5
PLAN_SYSTEM = """You turn a project idea into a plan for finding GitHub repositories that are similar in CONCEPT.
Return ONLY JSON: {"objective": "one sentence", "concepts": ["3-6 core ideas, language-agnostic"], "features": ["main functional modules"],
"technologies": ["frameworks/libraries/APIs involved"], "search_queries": ["6 to 8 short GitHub search queries, 2-5 words each, describing the
concept and its synonyms/variations"], "topics": ["up to 3 likely GitHub topic names, lowercase-hyphenated"]}
Do NOT put programming language names or generic words like 'project', 'app', 'system' in search_queries."""
RANK_SYSTEM = """You judge which GitHub repositories are similar to a user's project idea in CONCEPT: the problem solved, the core idea and the
architecture. The programming language is NOT a criterion unless the user explicitly required one; a repo in another language can score 10.
Use ONLY the information given for each candidate (description, topics, README excerpt). If it is not enough to judge, say so and score lower.
Never invent features. concept_score: 0-10 (8+ = same core idea with substantial overlap, 5-7 = partial overlap, below 5 = not similar).
Return ONLY JSON: {"results":[{"id":0,"concept_score":0,"why_similar":"specific to the user's project","reusable":["parts that could be reused"],
"missing":["what the user's idea needs that this repo lacks"],"limitations":["..."]}]} including every candidate id."""


def _strip_lang(q: str) -> str:
    words = [w for w in q.split() if w.lower() not in LANGS]
    return " ".join(words) if len(words) >= 2 else q


def _lst(d: dict, key: str, n: int = 8) -> list[str]:
    v = d.get(key, [])
    return [str(x).strip() for x in v if str(x).strip()][:n] if isinstance(v, list) else []


def _say(progress, msg: str) -> None:
    if progress:
        progress(msg)


async def _ask(llm: LLM, system: str, content: str, secs: float) -> str:
    try:
        return await asyncio.wait_for(llm.generate(system, [{"role": "user", "content": content}]), timeout=secs)
    except asyncio.TimeoutError:
        raise LLMError(504, f"The LLM took longer than {int(secs)}s.")


async def understand(llm: LLM, p: ProjectInput) -> dict:
    msg = f"Project idea: {p.description}" + (f"\nPreferred language (a soft preference only): {p.language}" if p.language else "")
    d = parse_json(await _ask(llm, PLAN_SYSTEM, msg, 40))
    plan = {"objective": str(d.get("objective") or p.description)[:300], "concepts": _lst(d, "concepts"),
            "features": _lst(d, "features"), "technologies": _lst(d, "technologies"),
            "queries": [_strip_lang(q) for q in _lst(d, "search_queries")],
            "topics": [t.lower().replace(" ", "-") for t in _lst(d, "topics", 3)]}
    if len(plan["queries"]) < 2:
        raise ValueError("plan has too few search queries")
    return plan


async def collect(gh: GitHubClient, plan: dict, progress=None) -> dict[str, dict]:
    queries = [f"{q} {FILTER}" for q in plan["queries"][:6]] + [f"topic:{t} {FILTER}" for t in plan["topics"][:2]]
    sem = asyncio.Semaphore(4)

    async def one(q: str):
        async with sem:
            res = await gh.search_repos(q, per_page=10, sort=None)  # best-match ranking, no language filter
            _say(progress, f'Searched GitHub: "{q.replace(" " + FILTER, "")}" -> {len(res)} repos')
            return res

    results = await asyncio.gather(*(one(q) for q in queries), return_exceptions=True)
    pool: dict[str, dict] = {}
    for res in results:
        if isinstance(res, Exception):
            continue
        for r in res:
            pool.setdefault(r["full_name"], {"repo": r, "hits": 0})["hits"] += 1
    if not pool:
        errs = [r for r in results if isinstance(r, Exception)]
        if errs:
            raise errs[0]  # every search failed: surface the real reason (e.g. rate limit)
    return pool


def _pre_score(entry: dict, tokens: set[str]) -> float:
    r = entry["repo"]
    text = set(tokenize(f"{r['name']} {r.get('description') or ''} {' '.join(r.get('topics', []))}"))
    cover = min(len(tokens & text) / max(min(len(tokens), 12), 1), 1.0)
    return 0.5 * cover + 0.3 * min(entry["hits"] / 3, 1.0) + 0.2 * min(math.log10(r.get("stargazers_count", 0) + 1) / 4, 1.0)


def _excerpt(readme: str) -> str:
    lines = [l.strip() for l in readme.splitlines() if l.strip() and not l.lstrip().startswith(("![", "[![", "<", "|"))]
    return " ".join(lines)[:900]


def _days(pushed: str | None) -> int | None:
    return (datetime.now(timezone.utc) - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days if pushed else None


def _fallback_note(llm_note: str) -> list[str]:
    return [f"{llm_note} Used plain keyword matching instead, so results may be less relevant. Language is not used as a filter."]


async def recommend(gh: GitHubClient, p: ProjectInput, req: Requirements, llm: LLM | None, limit: int = 5, progress=None) -> RecommendResponse:
    plan, notes = None, []
    if llm is not None:
        _say(progress, "Understanding your idea with AI (concepts, features, search queries)...")
        try:
            plan = await understand(llm, p)
            _say(progress, f"Plan ready: {len(plan['concepts'])} core concepts, {len(plan['queries'])} search queries")
        except (LLMError, ValueError) as e:
            notes = _fallback_note(f"AI planning failed ({getattr(e, 'message', e)}).")
            _say(progress, "AI planning failed, falling back to keyword search")
    else:
        notes = _fallback_note("No LLM is configured.")
    if plan is None:
        _say(progress, "Searching GitHub with keyword matching...")
        recs = await recommender.recommend(gh, req.model_copy(update={"language": None}), limit)
        msg = None if recs else "No sufficiently relevant repositories found. Try describing the idea with more detail."
        return RecommendResponse(requirements=req, recommendations=recs, message=msg, notes=notes)

    shown = Requirements(objective=plan["objective"], keywords=(plan["concepts"] + plan["technologies"])[:8],
                         technologies=plan["technologies"], language=p.language or req.language,
                         modules=plan["features"] or req.modules, constraints=req.constraints)
    t0 = time.time()
    _say(progress, f"Searching GitHub with {len(plan['queries'][:6]) + len(plan['topics'][:2])} concept queries in parallel (language is not a filter)...")
    pool = await collect(gh, plan, progress)
    _say(progress, f"Found {len(pool)} unique candidate repositories; shortlisting the best 10")
    log.info("search: %d candidates in %.1fs", len(pool), time.time() - t0)
    tokens = set(tokenize(" ".join(plan["queries"] + plan["concepts"] + plan["technologies"]))) - STOP
    top = sorted(pool.values(), key=lambda e: -_pre_score(e, tokens))[:10]
    sem = asyncio.Semaphore(8)

    async def readme(e):
        async with sem:
            try:
                text = _excerpt(await gh.get_readme(*e["repo"]["full_name"].split("/")))
            except Exception:
                text = ""
            _say(progress, f"Read README of {e['repo']['full_name']}")
            return text

    t1 = time.time()
    texts = await asyncio.gather(*(readme(e) for e in top))
    cands = [{**e, "id": i, "readme": t} for i, (e, t) in enumerate(zip(top, texts))]
    log.info("readmes: %d in %.1fs", len(cands), time.time() - t1)
    payload = [{"id": c["id"], "name": c["repo"]["full_name"], "description": c["repo"].get("description"),
                "language": c["repo"].get("language"), "topics": c["repo"].get("topics", []),
                "stars": c["repo"].get("stargazers_count", 0), "readme_excerpt": c["readme"]} for c in cands]
    judged = {}
    try:
        t2 = time.time()
        _say(progress, f"Asking AI to judge how similar each of {len(cands)} repos is to your idea (the slowest step)...")
        raw = await _ask(llm, RANK_SYSTEM,
            f"Project idea: {p.description}\nObjective: {plan['objective']}\nCore concepts: {', '.join(plan['concepts'])}\n\n"
            f"CANDIDATES (JSON):\n{json.dumps(payload)}", 60)
        log.info("rerank: %.1fs", time.time() - t2)
        for r in parse_json(raw).get("results", []):
            if isinstance(r, dict) and isinstance(r.get("id"), int):
                judged[r["id"]] = r
    except (LLMError, ValueError) as e:
        notes.append(f"AI re-ranking failed ({getattr(e, 'message', e)}); ranked by keyword overlap instead.")
        _say(progress, "AI judging failed, ranking by keyword overlap instead")
    recs = []
    for c in cands:
        r = c["repo"]
        j = judged.get(c["id"])
        if judged and j is None:
            continue
        score = max(0, min(10, int(j.get("concept_score", 0)))) if j else None
        if score is not None and score < MIN_CONCEPT:
            continue
        lim = _lst(j or {}, "limitations", 4)
        if p.language and r.get("language") and r["language"].lower() != p.language.lower():
            lim.append(f"Written in {r['language']} (you mentioned {p.language}); the concept transfers but code would need porting.")
        why = (str(j.get("why_similar", "")).strip() + " (Based on the repo description and README excerpt.)") if j else \
            f"Keyword overlap with your idea ({', '.join(plan['concepts'][:3])}); not verified by AI."
        d = _days(r.get("pushed_at"))
        rank = (score or 0) * 10 + (5 if p.language and (r.get("language") or "").lower() == p.language.lower() else 0) \
            + (5 if d is not None and d <= 365 else 2 if d is not None and d <= 730 else 0) \
            + min(3, math.log10(r.get("stargazers_count", 0) + 1) / 2) + (0 if j else _pre_score(c, tokens) * 10)
        recs.append((rank, RepoRecommendation(
            full_name=r["full_name"], url=r["html_url"], description=r.get("description"), language=r.get("language"),
            topics=r.get("topics", []), stars=r.get("stargazers_count", 0), last_push=r.get("pushed_at"),
            relevance=round((score if score is not None else _pre_score(c, tokens) * 10) / 10, 2), matched_keywords=[k for k in plan["concepts"] if k.lower() in (c["readme"] + (r.get("description") or "")).lower()],
            why_it_helps=why, limitations=lim, concept_score=score, reusable=_lst(j or {}, "reusable", 4), missing=_lst(j or {}, "missing", 4))))
    recs = [x for _, x in sorted(recs, key=lambda t: -t[0])][:limit]
    _say(progress, f"Done: {len(recs)} matching repositor{'y' if len(recs) == 1 else 'ies'}")
    msg = None
    if not recs:
        msg = "I couldn't find repositories whose concept closely matches your idea. Try describing what it does in different words."
    elif recs[0].concept_score is not None and recs[0].concept_score < 7:
        msg = "No close matches; these are partial matches that overlap with parts of your idea."
    return RecommendResponse(requirements=shown, recommendations=recs, message=msg, queries_used=plan["queries"], notes=notes)