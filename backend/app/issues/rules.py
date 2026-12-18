from app.schemas import IssueOut

# rule -> (severity, title, why it is a problem, potential impact, suggested fix, corrected example)
RULES = {
 "py-syntax-error": ("High", "Syntax error", "The file cannot be parsed as Python 3 (it may be Python 2 code or a template).", "The module cannot be imported or run.", "Fix the syntax at the reported line.", None),
 "py-unused-import": ("Low", "Unused import", "The imported name is never used in this file.", "Clutters the code and can slow startup.", "Remove the import (unless it is an intentional re-export).", None),
 "py-bare-except": ("Medium", "Bare 'except:'", "A bare except also catches KeyboardInterrupt and SystemExit and hides the real error.", "Bugs are silently swallowed and the program is hard to stop.", "Catch specific exception types.", "try:\n    risky()\nexcept (ValueError, KeyError) as e:\n    logger.error('failed: %s', e)"),
 "py-swallowed-exception": ("Medium", "Exception silently ignored", "The except block only does 'pass', so failures disappear without a trace.", "Hidden failures and very hard debugging.", "Log the error or handle it explicitly.", "except OSError as e:\n    logger.warning('could not read file: %s', e)"),
 "py-mutable-default": ("Medium", "Mutable default argument", "Default values are created once and shared between calls.", "State leaks between calls, causing surprising bugs.", "Use None and create the object inside the function.", "def add(item, items=None):\n    items = [] if items is None else items\n    items.append(item)\n    return items"),
 "py-eval-exec": ("High", "Use of eval/exec", "eval/exec run arbitrary code built from a string.", "Code injection if any part of the string is user-controlled.", "Use ast.literal_eval for data, or a safe parser.", "import ast\nvalue = ast.literal_eval(text)"),
 "py-shell-true": ("High", "subprocess with shell=True", "The command is run through a shell, so special characters in input are interpreted.", "Command injection.", "Pass a list of arguments and leave shell off.", "subprocess.run(['ls', '-l', path], check=True)"),
 "py-os-system": ("Medium", "os.system call", "os.system runs a shell command string.", "Command injection if input is not fully controlled.", "Use subprocess.run with an argument list.", "subprocess.run(['echo', text], check=True)"),
 "py-unsafe-deserialization": ("Medium", "Unsafe deserialization", "pickle/marshal can execute code while loading data.", "Remote code execution if the data is untrusted.", "Use JSON or another safe format for untrusted data.", "import json\ndata = json.loads(text)"),
 "py-yaml-load": ("High", "yaml.load without a safe loader", "The default loader can construct arbitrary Python objects.", "Code execution from a crafted YAML file.", "Use yaml.safe_load.", "data = yaml.safe_load(text)"),
 "py-weak-hash": ("Low", "Weak hash algorithm (MD5/SHA-1)", "These hashes are broken for security purposes.", "Unsafe if used for passwords, signatures or integrity.", "Use SHA-256 or better (and bcrypt/argon2 for passwords).", "hashlib.sha256(data).hexdigest()"),
 "py-tls-verify-off": ("High", "TLS verification disabled", "verify=False turns off certificate checks.", "Man-in-the-middle attacks.", "Keep verification on; supply a CA bundle if needed.", "requests.get(url, timeout=10)  # verify defaults to True"),
 "py-debug-mode": ("Medium", "Debug mode enabled", "debug=True exposes detailed errors and, in some frameworks, a code console.", "Information leak or remote code execution if deployed.", "Read the flag from configuration and keep it off in production.", "app.run(debug=os.getenv('DEBUG') == '1')"),
 "py-sql-injection": ("High", "SQL built from strings", "The query is assembled with f-strings, % or + instead of parameters.", "SQL injection.", "Use parameterized queries.", "cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))"),
 "py-no-timeout": ("Medium", "HTTP request without timeout", "requests waits forever by default.", "The program can hang indefinitely.", "Always pass a timeout.", "requests.get(url, timeout=10)"),
 "py-complex-function": ("Low", "Complex function", "Many branches make the function hard to read, test and change.", "Higher bug risk and maintenance cost.", "Split it into smaller functions.", None),
 "py-long-function": ("Low", "Very long function", "Long functions usually do several jobs.", "Hard to understand and test.", "Extract helper functions.", None),
 "py-unreachable": ("Low", "Unreachable code", "This statement follows a return/raise/break/continue in the same block, so it never runs.", "Dead code that misleads readers (or a logic mistake).", "Remove it or fix the control flow.", None),
 "secret-known": ("Critical", "Hardcoded secret", "A value matching a known credential format is committed in source.", "Anyone with repo access can use it; it stays in git history.", "Revoke/rotate it now, then load secrets from environment variables.", "API_KEY = os.environ['API_KEY']"),
 "secret-generic": ("High", "Possible hardcoded credential", "A password/key/token-like name is assigned a literal value.", "Credentials leak through the repository.", "Load it from environment or a secrets manager.", "PASSWORD = os.environ['DB_PASSWORD']"),
 "js-eval": ("High", "Use of eval / new Function", "Executes a string as code.", "Code injection.", "Parse data with JSON.parse or use explicit logic.", "const data = JSON.parse(text);"),
 "js-innerhtml": ("Medium", "Raw HTML injection", "Assigning HTML strings to innerHTML / dangerouslySetInnerHTML can run injected scripts.", "Cross-site scripting (XSS).", "Use textContent, or sanitize the HTML first.", "el.textContent = userText;"),
 "js-document-write": ("Medium", "document.write", "Writes raw markup into the page.", "XSS and performance problems.", "Use DOM APIs instead.", None),
 "empty-catch": ("Medium", "Empty catch block", "The error is caught and ignored.", "Failures vanish silently.", "Log or handle the error.", "catch (err) { console.error(err); }"),
 "java-print-stacktrace": ("Low", "printStackTrace()", "Prints to stderr instead of using a logger.", "Errors are lost in production logging.", "Use a logging framework.", None),
 "java-runtime-exec": ("Medium", "Runtime.exec call", "Runs an external command.", "Command injection if input is not controlled.", "Validate input or use ProcessBuilder with fixed arguments.", None),
 "duplicate-code": ("Low", "Duplicated code", "Identical function bodies appear in several places.", "Fixes must be repeated everywhere; copies drift apart.", "Extract the shared logic into one function.", None),
 "circular-import": ("Medium", "Circular dependency", "These files import each other (directly or in a loop).", "Import errors, tight coupling and hard refactoring.", "Move shared code to a third module or invert a dependency.", None),
}
ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Informational": 4}


def make(rule: str, file: str, line: int | None = None, detail: str = "", severity: str | None = None) -> IssueOut:
    sev, title, why, impact, fix, example = RULES[rule]
    return IssueOut(rule=rule, severity=severity or sev, file=file, line=line, title=title,
                    description=why + (f" {detail}" if detail else ""), impact=impact, suggestion=fix, example=example)