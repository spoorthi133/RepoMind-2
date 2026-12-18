import ast
from app.analysis.base import Call, FileAnalysis, Symbol


def _name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def analyze_python(path: str, source: str) -> FileAnalysis:
    fa = FileAnalysis(file=path, language="Python")
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        fa.error = f"SyntaxError line {e.lineno}: {e.msg}"
        return fa

    def visit(node, scope: list[str], owner: str):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qn = ".".join(scope + [child.name])
                kind = "method" if scope and scope[-1] and owner == "class" else "function"
                fa.symbols.append(Symbol(kind, qn, path, child.lineno, child.end_lineno or child.lineno))
                visit(child, scope + [child.name], "function")
            elif isinstance(child, ast.ClassDef):
                qn = ".".join(scope + [child.name])
                bases = [b for b in (_name(x) for x in child.bases) if b]
                fa.symbols.append(Symbol("class", qn, path, child.lineno, child.end_lineno or child.lineno, bases))
                visit(child, scope + [child.name], "class")
            else:
                if isinstance(child, ast.Call) and (n := _name(child.func)):
                    fa.calls.append(Call(".".join(scope) or "<module>", n, child.lineno))
                elif isinstance(child, ast.Import):
                    fa.imports += [(a.name, child.lineno) for a in child.names]
                elif isinstance(child, ast.ImportFrom):
                    fa.imports.append(("." * child.level + (child.module or ""), child.lineno))
                visit(child, scope, owner)

    visit(tree, [], "module")
    return fa