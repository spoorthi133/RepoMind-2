"""Generic Tree-sitter analyzer driven by per-language node-type tables."""
from functools import lru_cache
from tree_sitter import Language, Parser
from app.analysis.base import Call, FileAnalysis, Symbol

# language -> (loader, function types, class types, call types, import types)
CONFIG = {
    "JavaScript": ("tree_sitter_javascript", "language", {"function_declaration", "method_definition"},
                   {"class_declaration"}, {"call_expression"}, {"import_statement"}),
    "TypeScript": ("tree_sitter_typescript", "language_typescript", {"function_declaration", "method_definition"},
                   {"class_declaration"}, {"call_expression"}, {"import_statement"}),
    "Java": ("tree_sitter_java", "language", {"method_declaration", "constructor_declaration"},
             {"class_declaration", "interface_declaration"}, {"method_invocation"}, {"import_declaration"}),
    "Go": ("tree_sitter_go", "language", {"function_declaration", "method_declaration"},
           {"type_spec"}, {"call_expression"}, {"import_spec"}),
}
EXT = {".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
       ".java": "Java", ".go": "Go"}


def supported_languages() -> set[str]:
    return {"Python", *CONFIG}


@lru_cache
def _parser(lang: str) -> Parser:
    import importlib
    mod, fn, *_ = CONFIG[lang]
    return Parser(Language(getattr(importlib.import_module(mod), fn)()))


def _text(n, src: bytes) -> str:
    return src[n.start_byte:n.end_byte].decode("utf8", "ignore")


def _callee(n, src: bytes) -> str | None:
    target = n.child_by_field_name("function") or n.child_by_field_name("name")
    if target is None:
        return None
    t = _text(target, src)
    return t.replace("?.", ".").split(".")[-1].strip() or None


def analyze_with_treesitter(path: str, lang: str, source: str) -> FileAnalysis:
    fa = FileAnalysis(file=path, language=lang)
    src = source.encode("utf8")
    _, _, fn_t, cls_t, call_t, imp_t = CONFIG[lang]
    tree = _parser(lang).parse(src)
    if tree.root_node.has_error:
        fa.error = "Tree-sitter reported syntax errors; results may be incomplete"

    def walk(node, scope: list[str]):
        new_scope = scope
        if node.type in fn_t or node.type in cls_t:
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = _text(name_node, src)
                is_cls = node.type in cls_t
                kind = "class" if is_cls else ("method" if scope and scope[-1][:1].isupper() else "function")
                qn = ".".join(scope + [name])
                bases = []
                if is_cls:
                    for c in node.children:
                        if c.type in {"class_heritage", "superclass", "extends_clause"}:
                            bases += [_text(i, src) for i in c.children if i.type in {"identifier", "type_identifier"}]
                fa.symbols.append(Symbol(kind, qn, path, node.start_point[0] + 1, node.end_point[0] + 1, bases))
                new_scope = scope + [name]
        elif node.type in call_t and (c := _callee(node, src)):
            fa.calls.append(Call(".".join(scope) or "<module>", c, node.start_point[0] + 1))
        elif node.type in imp_t:
            fa.imports.append((_text(node, src).strip()[:120], node.start_point[0] + 1))
        for ch in node.children:
            walk(ch, new_scope)

    walk(tree.root_node, [])
    return fa