from app.analysis.graph import build_graph
from app.diagrams import mermaid

PY = '''
from .util import helper
class Base:
    def run(self): return helper()
class Child(Base):
    def go(self): self.run()
'''
UTIL = '''
from . import app
def helper(): return 1
'''
FILES = {"pkg/app.py": PY, "pkg/util.py": UTIL}


def _a():
    return build_graph("t", FILES, [])


def test_call_graph():
    code, expl, notes, _ = mermaid.call_graph(_a(), None, 40)
    assert code.startswith("flowchart LR") and "-->" in code
    assert any("Base.run" in e and "helper" in e for e in expl)


def test_class_diagram_inheritance():
    code, expl, _, _ = mermaid.class_diagram(_a(), None, 40)
    assert code.startswith("classDiagram") and "Base <|-- Child" in code
    assert "Child : +go()" in code


def test_module_deps_and_cycle():
    a = build_graph("t", {"pkg/app.py": "from .util import helper\n", "pkg/util.py": "from .app import x\n"}, [])
    code, expl, notes, _ = mermaid.module_deps(a, None, 40)
    assert "pkg/app.py" in code and any("Circular" in n for n in notes)


def test_focus_and_no_match():
    assert mermaid.call_graph(_a(), "nonexistent", 40)[0] == ""
    assert "helper" in mermaid.call_graph(_a(), "helper", 40)[0]