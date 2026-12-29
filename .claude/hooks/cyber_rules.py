"""Coding rules CR-01 … CR-20 of docs/security/cyber-requirements.md (section "Coding rules").

Used by .claude/hooks/cyber_guard.py: it blocks an agent's write that breaks a rule (PreToolUse)
and re-checks the changed files before the agent stops (Stop). Optional: it only runs for people
who use Claude Code in this repository, and it never replaces the human review of a pull request.

Keep the rule IDs identical to the document.
Standard library only (runs on Windows Python 3.11 and in the test container).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Callable, Optional

REQUIREMENTS_DOC = "docs/security/cyber-requirements.md"

# Folders where the coding rules apply (paths relative to the repository root, POSIX style).
SCOPE_PREFIXES = ("src/", "infrastructure/", "scripts/")
SCOPE_FILES = ("compose.yaml", "compose.override.yaml", "compose.cyber.yaml", "test/compose.test.yaml",
               "test/compose.cyber.test.yaml", "test/Dockerfile")
EXCLUDED_PARTS = ("node_modules/", "dist/", "__pycache__/", ".venv/")
MOCK_DIR = "src/frontend/src/services/mock/"

ALLOW_MARKER = re.compile(r"cyber-allow:\s*(CR-\d{2})\s+(\S.*)")

# Known gaps inherited from code we do not own (B0 scaffold). They are findings to fix in the
# back-end issues, not exceptions: the requirement tests check they are still open and fail
# as soon as they are fixed, so the entry gets removed.
KNOWN_GAPS = {
    ("src/backend/app/main.py", "CR-17"): "SR-AC-05 — FastAPI docs exposed in every target (B0 scaffold; fix in the back-end issues)",
    ("src/backend/app/dev_database.py", "CR-06"): "SR-VAL-03 — dev-only schema helper builds ALTER TABLE from code constants (no user input); replace with migrations (finding for the back-end owner)",
}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    requirement: str
    kinds: frozenset
    pattern: Optional[re.Pattern] = None
    line_check: Optional[Callable[[str], bool]] = None
    exempt_prefixes: tuple = ()

    def matches(self, line: str) -> bool:
        if self.pattern is not None and self.pattern.search(line):
            return True
        return self.line_check is not None and self.line_check(line)


@dataclass(frozen=True)
class Violation:
    rule_id: str
    title: str
    requirement: str
    path: str
    line_no: int
    line: str

    def describe(self) -> str:
        snippet = self.line.strip()
        if len(snippet) > 140:
            snippet = snippet[:137] + "..."
        return f"{self.rule_id} ({self.title}; {self.requirement}) in {self.path}:{self.line_no}: {snippet}"


# ---------------------------------------------------------------------------------------------
# File kinds
# ---------------------------------------------------------------------------------------------

FRONT = "front"          # TS/JS (React front, node scripts)
HTML = "html"
PYTHON = "python"
NGINX = "nginx"
COMPOSE = "compose"
DOCKERFILE = "dockerfile"
PKGJSON = "pkgjson"
PYREQ = "pyreq"
SQL = "sql"
CODE = frozenset({FRONT, HTML, PYTHON, NGINX, COMPOSE, DOCKERFILE, SQL})


def normalise(path: str) -> str:
    rel = path.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def in_scope(rel_path: str) -> bool:
    rel = normalise(rel_path)
    if any(part in rel for part in EXCLUDED_PARTS):
        return False
    if rel in SCOPE_FILES:
        return True
    name = PurePosixPath(rel).name.lower()
    if rel.startswith("test/"):
        return False  # test code is not product code (it contains payload strings on purpose)
    if rel.startswith(SCOPE_PREFIXES):
        return True
    return name.startswith("dockerfile") or name in ("nginx.conf", "package.json") or (
        name.startswith("requirements") and name.endswith(".txt")
    )


def file_kind(rel_path: str) -> Optional[str]:
    rel = normalise(rel_path)
    name = PurePosixPath(rel).name.lower()
    suffix = PurePosixPath(rel).suffix.lower()
    if name == "package.json":
        return PKGJSON
    if name.startswith("requirements") and suffix == ".txt":
        return PYREQ
    if name.startswith("dockerfile"):
        return DOCKERFILE
    if name.startswith("compose") and suffix in (".yaml", ".yml"):
        return COMPOSE
    if suffix == ".conf":
        return NGINX
    if suffix in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"):
        return FRONT
    if suffix == ".html":
        return HTML
    if suffix == ".py":
        return PYTHON
    if suffix == ".sql":
        return SQL
    return None


# ---------------------------------------------------------------------------------------------
# Line checks that need more than one regex
# ---------------------------------------------------------------------------------------------

_LOOSE_NPM = re.compile(r"""^\s*["'](?P<name>[@\w./-]+)["']\s*:\s*["'](\^|~|\*|latest|>=?|<|x\b)""")


def _loose_npm_version(line: str) -> bool:
    match = _LOOSE_NPM.search(line)
    return bool(match) and match.group("name") not in ("node", "npm")  # "engines" ranges are fine


def _loose_pip_requirement(line: str) -> bool:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "-r", "-c", "--", "-e")):
        return False
    return "==" not in stripped


def _r(pattern: str, flags: int = 0) -> re.Pattern:
    return re.compile(pattern, flags)


TSX_LIKE = frozenset({FRONT})

RULES: tuple = (
    Rule("CR-01", "HTML injection sink", "SR-VAL-02, SR-FE-03", frozenset({FRONT, HTML}),
         _r(r"dangerouslySetInnerHTML|\.innerHTML\s*=|\.outerHTML\s*=|insertAdjacentHTML\s*\(|document\.write(ln)?\s*\(")),
    Rule("CR-02", "string executed as code", "SR-FE-02, SR-VAL-05", frozenset({FRONT, HTML}),
         _r(r"(?<![\w.])eval\s*\(|new\s+Function\s*\(|set(Timeout|Interval)\s*\(\s*['\"`]")),
    Rule("CR-02", "string executed as code", "SR-VAL-05", frozenset({PYTHON}),
         _r(r"(?<![\w.])(eval|exec)\s*\(")),
    Rule("CR-03", "web storage in the live front", "SR-FE-01", frozenset({FRONT}),
         _r(r"\b(localStorage|sessionStorage|indexedDB)\b"), exempt_prefixes=(MOCK_DIR,)),
    Rule("CR-04", "inline style or script (CSP)", "SR-FE-02", frozenset({FRONT}),
         _r(r"\bstyle\s*=\s*\{")),
    Rule("CR-04", "inline style or script (CSP)", "SR-FE-02", frozenset({HTML}),
         _r(r"\sstyle\s*=\s*['\"]|<style[\s>]|<script(?![^>]*\bsrc\s*=)[^>]*>", re.I)),
    Rule("CR-05", "code loaded from another origin", "SR-FE-02", frozenset({FRONT, HTML}),
         _r(r"<script[^>]+src\s*=\s*['\"]https?:|\bfrom\s+['\"]https?:|import\(\s*['\"]https?:", re.I)),
    Rule("CR-06", "SQL built from strings", "SR-VAL-03", frozenset({PYTHON}),
         _r(r"(execute|text|exec_driver_sql|executemany)\s*\(\s*f['\"]"
            r"|['\"]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^'\"]*['\"]\s*(\+|%(?!\())"
            r"|(SELECT|INSERT|UPDATE|DELETE)\b[^'\"]*['\"]\s*\.format\(", re.I)),
    Rule("CR-07", "hard-coded secret", "SR-CONF-03, SR-AUTH-07", CODE,
         _r(r"\b(?![\w-]*algorithm)[\w-]*(password|passwd|secret|api[_-]?key|access[_-]?key|token)[\w-]*['\"]?\s*[:=]\s*['\"][^'\"\s$]{8,}['\"]"
            r"|-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I),
         exempt_prefixes=(MOCK_DIR,)),
    Rule("CR-08", "debug or reload enabled in code", "SR-ERR-02", frozenset({PYTHON}),
         _r(r"\bdebug\s*=\s*True\b|\breload\s*=\s*True\b")),
    Rule("CR-09", "wildcard CORS", "SR-AC-01, SR-FE-05", frozenset({PYTHON, NGINX, FRONT}),
         _r(r"allow_origins\s*=\s*\[\s*['\"]\*|Access-Control-Allow-Origin\W+\*", re.I)),
    Rule("CR-10", "TLS verification disabled", "SR-COMM-03", CODE,
         _r(r"\bverify\s*=\s*False\b|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED"
            r"|_create_unverified_context|CERT_NONE")),
    Rule("CR-11", "secret or content written to logs", "SR-LOG-02", frozenset({FRONT, PYTHON}),
         _r(r"(console\.(log|info|debug|warn|error)|\bprint|logger\.\w+|logging\.\w+)\s*\("
            r"[^)]*\b(password|passwd|secret|token|cookie|authorization|message\.body|\.body)\b", re.I)),
    Rule("CR-12", "fast or broken hash", "SR-AUTH-02", frozenset({PYTHON}),
         _r(r"hashlib\.(md5|sha1)\s*\(|hashlib\.new\(\s*['\"](md5|sha1)['\"]", re.I)),
    Rule("CR-12", "fast or broken hash", "SR-AUTH-02", frozenset({FRONT}),
         _r(r"createHash\(\s*['\"](md5|sha1)['\"]", re.I)),
    Rule("CR-13", "shell command from code", "SR-VAL-05", frozenset({PYTHON}),
         _r(r"shell\s*=\s*True|os\.system\s*\(|os\.popen\s*\(|subprocess\.getoutput|subprocess\.getstatusoutput")),
    Rule("CR-13", "shell command from code", "SR-VAL-05", frozenset({FRONT}),
         _r(r"""(require\(\s*|from\s+)['"](node:)?child_process['"]""")),
    Rule("CR-14", "unsafe deserialisation", "SR-VAL-05", frozenset({PYTHON}),
         _r(r"pickle\.loads?\s*\(|marshal\.loads?\s*\(|yaml\.unsafe_load|yaml\.load\s*\((?![^)]*SafeLoader)")),
    Rule("CR-15", "server-side request to a user-supplied URL", "SR-AC-01", frozenset({PYTHON}),
         _r(r"(requests|httpx)\.(get|post|put|patch|delete|request)\s*\(\s*(url|target|request\.|body\.|payload\.)")),
    Rule("CR-16", "weakened container", "SR-CONF-04, SR-CONF-05", frozenset({COMPOSE}),
         _r(r"privileged\s*:\s*true|network_mode\s*:\s*['\"]?host|0\.0\.0\.0:"
            r"|^\s*-\s*['\"]?(\d+|\$\{[^}]+\}):\d+(/tcp|/udp)?['\"]?\s*$", re.I)),
    Rule("CR-16", "weakened container", "SR-CONF-04", frozenset({DOCKERFILE}),
         _r(r"^\s*USER\s+(root|0)\b|^\s*FROM\s+\S+:latest\b", re.I)),
    Rule("CR-17", "framework docs exposed", "SR-AC-05", frozenset({PYTHON}),
         _r(r"\b(docs_url|redoc_url|openapi_url)\s*=\s*['\"]/")),
    Rule("CR-18", "edge or CSP weakened", "SR-CONF-01, SR-CONF-02", frozenset({NGINX, FRONT, HTML, PYTHON}),
         _r(r"unsafe-inline|unsafe-eval|server_tokens\s+on")),
    Rule("CR-19", "absolute URL or cross-site credentials from the front", "SR-FE-05, SR-SESS-05", frozenset({FRONT}),
         _r(r"fetch\(\s*['\"`]https?:|new\s+WebSocket\(\s*['\"`]wss?://|credentials\s*:\s*['\"]include['\"]")),
    Rule("CR-20", "loose dependency version", "SR-DEP-01", frozenset({PKGJSON}), line_check=_loose_npm_version),
    Rule("CR-20", "loose dependency version", "SR-DEP-01", frozenset({PYREQ}), line_check=_loose_pip_requirement),
)

RULE_IDS = tuple(sorted({rule.id for rule in RULES}))

_COMMENT_PREFIXES = {
    FRONT: ("//", "/*", "*"),
    HTML: ("<!--",),
    PYTHON: ("#",),
    NGINX: ("#",),
    COMPOSE: ("#",),
    DOCKERFILE: ("#",),
    PYREQ: ("#",),
    SQL: ("--",),
    PKGJSON: (),
}


def _allowed_rules(line: str) -> set:
    return {match.group(1) for match in ALLOW_MARKER.finditer(line)}


def scan_text(rel_path: str, text: str, include_known_gaps: bool = False) -> list:
    """Return the violations found in `text`, which belongs to `rel_path` (repo-relative)."""
    rel = normalise(rel_path)
    if not in_scope(rel):
        return []
    kind = file_kind(rel)
    if kind is None:
        return []
    comment_prefixes = _COMMENT_PREFIXES.get(kind, ())
    violations = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or (comment_prefixes and stripped.startswith(comment_prefixes)):
            continue
        allowed = _allowed_rules(line)
        for rule in RULES:
            if kind not in rule.kinds or rule.id in allowed:
                continue
            if rule.exempt_prefixes and rel.startswith(rule.exempt_prefixes):
                continue
            if not include_known_gaps and (rel, rule.id) in KNOWN_GAPS:
                continue
            if rule.matches(line):
                violations.append(Violation(rule.id, rule.title, rule.requirement, rel, line_no, line))
    return violations


def allow_markers_without_reason(text: str) -> list:
    """`cyber-allow:` markers must name a rule and give a reason."""
    bad = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if "cyber-allow:" in line and not ALLOW_MARKER.search(line):
            bad.append(line_no)
    return bad


def rules_summary() -> str:
    seen = {}
    for rule in RULES:
        seen.setdefault(rule.id, f"{rule.id} {rule.title} ({rule.requirement})")
    return "\n".join(seen[rule_id] for rule_id in RULE_IDS)
