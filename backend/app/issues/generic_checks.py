import re
from pathlib import PurePosixPath
from app.issues.rules import make
from app.schemas import IssueOut

KNOWN = [
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "Critical"),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "Critical"),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "Critical"),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "High"),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "High"),
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"), "High"),
]
GENERIC = re.compile(r"""(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b\s*[:=]\s*['"]([^'"\s]{8,})['"]""")
PLACEHOLDER = re.compile(r"(?i)example|your|change|placeholder|dummy|sample|xxx|\*\*\*|\.\.\.|[{}$<>]|todo|none|null|env")
ENV_HINT = re.compile(r"os\.environ|getenv|process\.env|System\.getenv|config\(")
TESTY = re.compile(r"(?i)(^|/)(tests?|examples?|samples?|fixtures?|docs?)/|\.md$|\.rst$|\.example$")


def _redact(s: str) -> str:
    return f"{s[:4]}... ({len(s)} chars, redacted)"


def check_secrets(path: str, src: str) -> list[IssueOut]:
    out = []
    low_path = bool(TESTY.search(path))
    for i, line in enumerate(src.splitlines(), 1):
        if len(line) > 500:
            continue
        for label, rx, sev in KNOWN:
            if m := rx.search(line):
                out.append(make("secret-known", path, i, f"Looks like a {label}: {_redact(m.group(0))}.", "High" if low_path and sev == "Critical" else sev))
        if (m := GENERIC.search(line)) and not PLACEHOLDER.search(m.group(2)) and not ENV_HINT.search(line):
            out.append(make("secret-generic", path, i, f"'{m.group(1)}' is set to a literal value ({_redact(m.group(2))})."
                            + (" File looks like a test/example/doc." if low_path else ""), "Low" if low_path else None))
    return out


def _line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


EMPTY_CATCH = re.compile(r"catch\s*(\([^)]*\))?\s*\{\s*\}")


def check_lang(path: str, src: str) -> list[IssueOut]:
    ext, out = PurePosixPath(path).suffix.lower(), []
    pats = []
    if ext in {".js", ".jsx", ".ts", ".tsx"}:
        pats = [("js-eval", r"\beval\s*\(|new\s+Function\s*\("), ("js-innerhtml", r"\.innerHTML\s*=|dangerouslySetInnerHTML"),
                ("js-document-write", r"document\.write\s*\("), ("empty-catch", EMPTY_CATCH.pattern)]
    elif ext == ".java":
        pats = [("empty-catch", EMPTY_CATCH.pattern), ("java-print-stacktrace", r"\.printStackTrace\s*\("),
                ("java-runtime-exec", r"Runtime\.getRuntime\(\)\.exec\s*\(")]
    for rule, rx in pats:
        out += [make(rule, path, _line_of(src, m.start())) for m in re.finditer(rx, src)]
    return out