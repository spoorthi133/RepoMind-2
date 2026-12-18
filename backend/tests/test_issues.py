from app.analysis.graph import build_graph
from app.issues.engine import scan

BAD = '''import os, json
import requests
import yaml
def risky(items=[]):
    try:
        data = yaml.load(open("x"))
    except:
        pass
    requests.get("http://x", verify=False)
    cur.execute(f"SELECT * FROM t WHERE id={items}")
    eval("1+1")
    return 1
    print("never")
API_KEY = "AKIAABCDEFGHIJKLMNOP"
password = "hunter2hunter2"
'''
CLEAN = '''import os


def load(path):
    with open(path) as f:
        return f.read()


TOKEN = os.environ["TOKEN"]
'''
JS = "function f(){ eval(x); el.innerHTML = y; try { a() } catch (e) { } }"
DUP = "def {n}(a):\n    x = a + 1\n    y = x * 2\n    z = y - 3\n    w = z / 4\n    v = w ** 2\n    return v + a\n"


def _scan(files):
    return scan(files, build_graph("t", files, []))


def _rules(issues):
    return {i.rule for i in issues}


def test_python_issues_detected():
    r = _rules(_scan({"bad.py": BAD}))
    assert {"py-bare-except", "py-swallowed-exception", "py-mutable-default", "py-eval-exec", "py-yaml-load",
            "py-tls-verify-off", "py-sql-injection", "py-no-timeout", "py-unreachable", "py-unused-import",
            "secret-known", "secret-generic"} <= r


def test_clean_code_has_no_issues():
    assert _scan({"ok.py": CLEAN}) == []


def test_secrets_are_redacted_and_sorted_first():
    issues = _scan({"bad.py": BAD})
    assert issues[0].severity == "Critical"
    text = " ".join(i.description for i in issues)
    assert "AKIAABCDEFGHIJKLMNOP" not in text and "hunter2hunter2" not in text


def test_placeholders_ignored():
    assert _scan({"c.py": 'password = "your-password-here"\n'}) == []


def test_js_checks():
    assert {"js-eval", "js-innerhtml", "empty-catch"} <= _rules(_scan({"a.js": JS}))


def test_duplicates_and_cycles():
    files = {"a.py": DUP.format(n="one"), "b.py": DUP.format(n="two"),
             "p/x.py": "from .y import b\n", "p/y.py": "from .x import a\n"}
    assert {"duplicate-code", "circular-import"} <= _rules(_scan(files))


def test_syntax_error_reported():
    assert "py-syntax-error" in _rules(_scan({"s.py": "def f(:\n"}))