import ast
from app.issues.rules import make
from app.schemas import IssueOut

REQ_FUNCS = {"get", "post", "put", "delete", "patch", "head", "request"}


def _dotted(n) -> str:
    parts = []
    while isinstance(n, ast.Attribute):
        parts.append(n.attr)
        n = n.value
    if isinstance(n, ast.Name):
        parts.append(n.id)
    return ".".join(reversed(parts))


def _complexity(fn) -> int:
    c = 1
    for n in ast.walk(fn):
        if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension)):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
    return c


def _kw(call: ast.Call, name: str):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _is_const(n, value) -> bool:
    return isinstance(n, ast.Constant) and n.value is value


def _dynamic_sql(a) -> bool:
    if isinstance(a, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in a.values)
    if isinstance(a, ast.BinOp):
        if isinstance(a.op, ast.Mod):
            return not isinstance(a.right, ast.Constant)
        if isinstance(a.op, ast.Add):
            return not (isinstance(a.left, ast.Constant) and isinstance(a.right, ast.Constant))
    return isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr == "format" \
        and isinstance(a.func.value, ast.Constant)


def check_python(path: str, src: str) -> list[IssueOut]:
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [make("py-syntax-error", path, e.lineno, f"({e.msg})")]
    out: list[IssueOut] = []
    # unused imports (skip __init__.py: usually re-exports)
    if not path.endswith("__init__.py"):
        imported, exported = {}, set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    imported[(a.asname or a.name).split(".")[0]] = n.lineno
            elif isinstance(n, ast.ImportFrom) and n.module != "__future__":
                for a in n.names:
                    if a.name != "*":
                        imported[a.asname or a.name] = n.lineno
            elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets):
                exported |= {c.value for c in ast.walk(n.value) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | exported
        out += [make("py-unused-import", path, ln, f"'{name}' is never used.") for name, ln in imported.items() if name not in used]
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.args.defaults + [x for x in n.args.kw_defaults if x]:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)) or (isinstance(d, ast.Call) and _dotted(d.func) in {"list", "dict", "set"}):
                    out.append(make("py-mutable-default", path, d.lineno, f"In '{n.name}'."))
            cx, length = _complexity(n), (n.end_lineno or n.lineno) - n.lineno + 1
            if cx > 10:
                out.append(make("py-complex-function", path, n.lineno, f"'{n.name}' has cyclomatic complexity {cx}.", "Medium" if cx > 15 else "Low"))
            if length > 80:
                out.append(make("py-long-function", path, n.lineno, f"'{n.name}' is {length} lines long."))
        elif isinstance(n, ast.ExceptHandler):
            if n.type is None:
                out.append(make("py-bare-except", path, n.lineno))
            if len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                out.append(make("py-swallowed-exception", path, n.lineno))
        elif isinstance(n, ast.Call):
            name, attr = _dotted(n.func), (n.func.attr if isinstance(n.func, ast.Attribute) else _dotted(n.func))
            if name in {"eval", "exec"}:
                out.append(make("py-eval-exec", path, n.lineno, f"'{name}' is called."))
            if name.startswith("subprocess.") and _is_const(_kw(n, "shell"), True):
                out.append(make("py-shell-true", path, n.lineno))
            if name == "os.system":
                out.append(make("py-os-system", path, n.lineno))
            if name in {"pickle.load", "pickle.loads", "marshal.loads", "marshal.load"}:
                out.append(make("py-unsafe-deserialization", path, n.lineno, f"'{name}' is called."))
            if name.endswith("yaml.load") and _kw(n, "Loader") is None:
                out.append(make("py-yaml-load", path, n.lineno))
            if name in {"hashlib.md5", "hashlib.sha1"}:
                out.append(make("py-weak-hash", path, n.lineno, f"'{name}' is used."))
            if _is_const(_kw(n, "verify"), False):
                out.append(make("py-tls-verify-off", path, n.lineno))
            if attr == "run" and _is_const(_kw(n, "debug"), True):
                out.append(make("py-debug-mode", path, n.lineno))
            if attr in {"execute", "executemany"} and n.args and _dynamic_sql(n.args[0]):
                out.append(make("py-sql-injection", path, n.lineno))
            if name.startswith("requests.") and name.split(".")[-1] in REQ_FUNCS and _kw(n, "timeout") is None:
                out.append(make("py-no-timeout", path, n.lineno, f"'{name}' has no timeout."))
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(n, field, None)
            if isinstance(stmts, list):
                for i, s in enumerate(stmts[:-1]):
                    if isinstance(s, (ast.Return, ast.Raise, ast.Continue, ast.Break)):
                        out.append(make("py-unreachable", path, stmts[i + 1].lineno))
                        break
    return out