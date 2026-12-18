from app.analysis.graph import build_graph

PY = '''
import os
class Base:
    def run(self): return helper()
class Child(Base):
    def go(self): self.run(); print("x")
def helper(): return 1
def main(): Child().go()
'''
JS = '''
import x from "y";
class A { run() { return util(); } }
class B extends A { go() { this.run(); } }
function util() { return 1; }
'''
JAVA = '''
class A { void run() { util(); } void util() {} }
class B extends A { void go() { run(); } }
'''
GO = '''
package main
func helper() int { return 1 }
func main() { helper() }
'''


def _edges(resp, t):
    return {(e.source.split("::")[1], e.target.split("::")[-1]) for e in resp.edges if e.type == t}


def test_python_calls_and_inheritance():
    r = build_graph("t", {"a.py": PY}, [])
    assert ("Base.run", "helper") in _edges(r, "calls")
    assert ("main", "Child.go") in _edges(r, "calls")
    assert ("Child", "Base") in _edges(r, "inherits")
    assert not any(e.target == "print" for e in r.edges)  # external calls are not invented


def test_javascript():
    r = build_graph("t", {"a.js": JS}, [])
    assert ("A.run", "util") in _edges(r, "calls")
    assert ("B", "A") in _edges(r, "inherits")
    assert any(e.type == "imports" for e in r.edges)


def test_java_and_go():
    r = build_graph("t", {"A.java": JAVA, "m.go": GO}, [])
    assert ("B", "A") in _edges(r, "inherits")
    assert ("main", "helper") in _edges(r, "calls")


def test_syntax_error_reported():
    r = build_graph("t", {"bad.py": "def f(:\n"}, [])
    assert r.parse_errors and "SyntaxError" in r.parse_errors[0]



def test_same_name_in_different_files_resolves_locally():
    a = "class Solution { void dfs() {} void run() { dfs(); } }"
    b = "class Solution { void dfs() {} void find() { dfs(); } }"
    r = build_graph("t", {"a/A.java": a, "b/B.java": b}, [])
    calls = {(e.source, e.target, e.resolved) for e in r.edges if e.type == "calls"}
    assert ("a/A.java::Solution.run", "a/A.java::Solution.dfs", True) in calls
    assert ("b/B.java::Solution.find", "b/B.java::Solution.dfs", True) in calls