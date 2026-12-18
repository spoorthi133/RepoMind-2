import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import PurePosixPath
from app.github.client import GitHubClient
from app.issues.engine import scan
from app.llm.base import LLM, LLMError
from app.schemas import CompareItem, CompareRequest, CompareResponse, ProjectInput, RepoFacts, RepoScores
from app.services import rag_service, recommender, requirements
from app.services.ingestion import parse_repo_url

TEST_RX = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.(js|jsx|ts|tsx)$", re.I)
WEIGHTS = {"relevance": 30, "maintenance": 20, "documentation": 15, "code_quality": 15, "tests": 10, "simplicity": 10}
SYSTEM = ("You compare GitHub repositories for a developer. Use ONLY the facts and scores in the JSON given. "
          "Recommend the best starting point (default to the highest overall score; if you choose differently, justify it "
          "with the given facts). Mention the main trade-offs and one thing these heuristic scores cannot tell. "
          "Do not invent features, code details or numbers. Maximum 180 words, beginner-friendly.")


def count_dependencies(sources: dict[str, str]) -> int | None:
    for path in sorted(sources, key=lambda p: p.count("/")):
        name, text = path.rsplit("/", 1)[-1].lower(), sources[path]
        if name == "requirements.txt":
            return sum(1 for l in text.splitlines() if l.strip() and not l.strip().startswith(("#", "-")))
        if name == "package.json":
            try:
                d = json.loads(text)
                return len(d.get("dependencies", {})) + len(d.get("devDependencies", {}))
            except ValueError:
                continue
        if name == "go.mod":
            return sum(1 for l in text.splitlines() if re.match(r"\s+\S+\s+v\d", l))
        if name == "pyproject.toml" and (m := re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, re.S | re.M)):
            return len(re.findall(r"""["'][^"']+["']""", m.group(1)))
    return None


def compute_facts(repo: dict, readme: str, paths: list[str], sources: dict, analysis, issues: list, req) -> RepoFacts:
    pushed = repo.get("pushed_at")
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days if pushed else None
    loc = sum(len(sources[p].splitlines()) for p in analysis.analyzed_paths if p in sources)
    counts = {}
    for i in issues:
        counts[i.severity] = counts.get(i.severity, 0) + 1
    weighted = 5 * counts.get("Critical", 0) + 3 * counts.get("High", 0) + counts.get("Medium", 0)
    heads = " ".join(re.findall(r"^#{1,3}\s+(.+)$", readme, re.M)).lower()
    topics = [t for t, rx in (("install", r"install|setup|getting started"), ("usage", r"usage|example|quick ?start")) if re.search(rx, heads)]
    rel, matched = (None, [])
    if req is not None:
        rel, matched = recommender.score(req, repo, readme)
    return RepoFacts(
        full_name=repo["full_name"], url=repo["html_url"], description=repo.get("description"), language=repo.get("language"),
        license=(repo.get("license") or {}).get("spdx_id"), stars=repo.get("stargazers_count", 0), forks=repo.get("forks_count", 0),
        last_push_days=days, archived=bool(repo.get("archived")), open_issues=repo.get("open_issues_count", 0),
        source_files=len(analysis.analyzed_paths), symbols=len(analysis.symbols), lines_of_code=loc,
        test_files=sum(1 for p in paths if TEST_RX.search(p)), has_tests=any(TEST_RX.search(p) for p in paths),
        has_ci=any(p.startswith(".github/workflows/") for p in paths),
        doc_files=sum(1 for p in paths if PurePosixPath(p).suffix.lower() in {".md", ".rst"}),
        dependency_count=count_dependencies(sources), readme_chars=len(readme), readme_topics=topics,
        issue_counts=counts, issue_density=round(weighted / max(loc / 1000, 1), 2), relevance=rel, matched_keywords=matched)


def compute_scores(f: RepoFacts) -> RepoScores:
    maint = 0
    if f.last_push_days is not None:
        maint += 50 if f.last_push_days <= 90 else 30 if f.last_push_days <= 365 else 10 if f.last_push_days <= 730 else 0
    maint += (0 if f.archived else 20) + (15 if f.has_ci else 0) + (15 if f.has_tests else 0)
    doc = ((30 if f.readme_chars else 0) + (20 if f.readme_chars >= 1500 else 0) + (15 if "install" in f.readme_topics else 0)
           + (15 if "usage" in f.readme_topics else 0) + (10 if f.doc_files >= 3 else 0) + (10 if f.license else 0))
    quality = max(0, round(100 - 5 * f.issue_density))
    tests = (60 if f.has_tests else 0) + min(40, round(400 * f.test_files / max(f.source_files, 1)))
    simp = None if f.dependency_count is None else max(20, 100 - 2 * f.dependency_count)
    rel = None if f.relevance is None else round(f.relevance * 100)
    parts = {"relevance": rel, "maintenance": maint, "documentation": doc, "code_quality": quality, "tests": tests, "simplicity": simp}
    avail = {k: v for k, v in parts.items() if v is not None}
    overall = round(sum(WEIGHTS[k] * v for k, v in avail.items()) / sum(WEIGHTS[k] for k in avail))
    return RepoScores(relevance=rel, maintenance=maint, documentation=doc, code_quality=quality, tests=min(tests, 100),
                      simplicity=simp, overall=overall)


def build_table(items: list[CompareItem]) -> str:
    rows = [
        ("Language", lambda i: i.facts.language or "?"),
        ("Stars (info only, not scored)", lambda i: str(i.facts.stars)),
        ("Last push (days ago)", lambda i: str(i.facts.last_push_days)),
        ("License", lambda i: i.facts.license or "none"),
        ("Source files indexed", lambda i: str(i.facts.source_files)),
        ("Tests / CI", lambda i: f"{'yes' if i.facts.has_tests else 'no'} / {'yes' if i.facts.has_ci else 'no'}"),
        ("Declared dependencies", lambda i: str(i.facts.dependency_count) if i.facts.dependency_count is not None else "unknown"),
        ("Issue density (per 1k lines)", lambda i: str(i.facts.issue_density)),
        ("Relevance", lambda i: str(i.scores.relevance) if i.scores.relevance is not None else "n/a"),
        ("Maintenance", lambda i: str(i.scores.maintenance)),
        ("Documentation", lambda i: str(i.scores.documentation)),
        ("Code quality (heuristic)", lambda i: str(i.scores.code_quality)),
        ("Tests", lambda i: str(i.scores.tests)),
        ("Simplicity (deps)", lambda i: str(i.scores.simplicity) if i.scores.simplicity is not None else "n/a"),
        ("OVERALL (0-100)", lambda i: str(i.scores.overall)),
    ]
    head = "| Metric | " + " | ".join(i.facts.full_name for i in items) + " |\n|---|" + "---|" * len(items)
    return head + "\n" + "\n".join(f"| {label} | " + " | ".join(fn(i) for i in items) + " |" for label, fn in rows)


def _fallback(items: list[CompareItem]) -> str:
    ranked = sorted(items, key=lambda i: -i.scores.overall)
    best = ranked[0]
    s = {k: v for k, v in best.scores.model_dump().items() if k != "overall" and v is not None}
    top = sorted(s, key=s.get, reverse=True)[:2]
    weak = min(s, key=s.get)
    text = (f"{best.facts.full_name} has the highest overall score ({best.scores.overall}/100). Its strongest areas are "
            f"{top[0].replace('_', ' ')} and {top[1].replace('_', ' ')}; its weakest is {weak.replace('_', ' ')} ({s[weak]}).")
    if len(ranked) > 1:
        text += f" Runner-up: {ranked[1].facts.full_name} ({ranked[1].scores.overall}/100)."
    return text + " (Rule-based summary: no LLM was used.)"


async def compare(gh: GitHubClient, req: CompareRequest, llm: LLM | None = None) -> CompareResponse:
    urls = list(dict.fromkeys(u.strip().rstrip("/").lower() for u in req.urls))
    if len(urls) < 2:
        raise ValueError("Provide at least two different repositories.")
    reqs = requirements.analyze(ProjectInput(description=req.project, language=req.language)) if req.project else None

    async def one(url: str) -> CompareItem:
        owner, name = parse_repo_url(url)
        repo, readme = await gh.get_repo(owner, name), await gh.get_readme(owner, name)
        idx, stats = await rag_service.get_index(gh, url)
        f = compute_facts(repo, readme, stats.get("paths", []), idx.sources, idx.analysis, scan(idx.sources, idx.analysis), reqs)
        return CompareItem(facts=f, scores=compute_scores(f))

    items = list(await asyncio.gather(*(one(u) for u in urls)))
    best = max(items, key=lambda i: i.scores.overall).facts.full_name
    notes = ["Scores are transparent heuristics from measurable facts (weights: relevance 30, maintenance 20, documentation 15, "
             "code quality 15, tests 10, dependency simplicity 10). Stars are shown but never scored.",
             "Code quality is based on the static issue scan of indexed files only; it is not a full audit.",
             "Scores missing a fact (e.g. relevance without a project description) are left out and the rest re-weighted."]
    explanation, source = _fallback(items), "rules"
    if llm is not None:
        facts = [{"repo": i.facts.full_name, "language": i.facts.language, "scores": i.scores.model_dump(),
                  "last_push_days": i.facts.last_push_days, "has_tests": i.facts.has_tests, "has_ci": i.facts.has_ci,
                  "dependencies": i.facts.dependency_count, "issue_counts": i.facts.issue_counts,
                  "matched_keywords": i.facts.matched_keywords} for i in items]
        try:
            explanation = await llm.generate(SYSTEM, [{"role": "user", "content": json.dumps(
                {"project": req.project, "repositories": facts, "highest_overall": best})}])
            source = "llm"
        except LLMError as e:
            notes.append(f"LLM explanation unavailable ({e.message}); showing a rule-based summary.")
    return CompareResponse(items=items, best=best, table_markdown=build_table(items), explanation=explanation,
                           explanation_source=source, notes=notes)