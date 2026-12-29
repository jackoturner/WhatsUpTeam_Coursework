"""Claude Code hooks that make agents respect docs/security/cyber-requirements.md.

Usage (wired in .claude/settings.json):
  python cyber_guard.py session-start   SessionStart  -> injects the rules into the agent's context
  python cyber_guard.py pre-tool-use    PreToolUse    -> blocks Write/Edit/MultiEdit that break a rule (exit 2)
  python cyber_guard.py stop            Stop          -> re-checks every changed file before the agent stops

Hook input arrives as JSON on stdin. Standard library only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cyber_rules  # noqa: E402  (local module next to this file)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WRITE_TOOLS = {"Write", "Edit", "MultiEdit"}


def read_payload() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except (OSError, ValueError):
        return {}


def relative_to_project(file_path: str) -> str | None:
    """Repo-relative POSIX path, or None when the file is outside this project."""
    if not file_path:
        return None
    root = str(PROJECT_ROOT)
    candidate = os.path.abspath(file_path)
    try:
        inside = os.path.commonpath([os.path.normcase(root), os.path.normcase(candidate)]) == os.path.normcase(root)
    except ValueError:  # different drives on Windows
        return None
    if not inside:
        return None
    # relpath keeps the original letter case (Dockerfile, ChatScreen.tsx…).
    return os.path.relpath(candidate, root).replace("\\", "/")


def new_text(tool_name: str, tool_input: dict) -> str:
    if tool_name == "Write":
        return tool_input.get("content", "") or ""
    if tool_name == "Edit":
        return tool_input.get("new_string", "") or ""
    if tool_name == "MultiEdit":
        return "\n".join(edit.get("new_string", "") or "" for edit in tool_input.get("edits", []))
    return ""


def session_start() -> int:
    context = (
        "SECURITY RULES FOR THIS REPOSITORY (enforced by hooks).\n"
        f"Before writing or changing code, read `{cyber_rules.REQUIREMENTS_DOC}` — the single source of "
        "security requirements (SR-…) with framework tags [CE] Cyber Essentials v3.3, [CAF] NCSC CAF 4.0, "
        "[WSTG] OWASP Testing Guide v4, [ASVS], [T10].\n"
        "A PreToolUse hook BLOCKS any write to src/, infrastructure/, scripts/, compose files, Dockerfiles, "
        "nginx.conf, package.json or requirements*.txt that breaks a coding rule:\n"
        f"{cyber_rules.rules_summary()}\n"
        "When a rule blocks you: fix the code. Only for a justified exception, add on that line "
        "`cyber-allow: CR-nn <reason>` and mention it to the user. Cite the SR/CR IDs you implement in "
        "commit messages and PR descriptions. Never weaken a test or a check to make it pass."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}))
    return 0


def pre_tool_use(payload: dict) -> int:
    tool_name = payload.get("tool_name", "")
    if tool_name not in WRITE_TOOLS:
        return 0
    tool_input = payload.get("tool_input", {}) or {}
    rel = relative_to_project(tool_input.get("file_path", ""))
    if rel is None or not cyber_rules.in_scope(rel):
        return 0

    text = new_text(tool_name, tool_input)
    # Known gaps are tolerated in old code only: new code may never re-introduce or extend them.
    violations = cyber_rules.scan_text(rel, text, include_known_gaps=True)
    bad_markers = cyber_rules.allow_markers_without_reason(text)
    if not violations and not bad_markers:
        return 0

    lines = [f"BLOCKED by {cyber_rules.REQUIREMENTS_DOC} (coding rules):"]
    lines += [f"  - {violation.describe()}" for violation in violations]
    lines += [f"  - cyber-allow marker without rule ID or reason at line {n}" for n in bad_markers]
    lines.append(
        "Fix the code so it respects the rule. If the exception is truly justified, add on the same line "
        "`cyber-allow: CR-nn <reason>` and tell the user why."
    )
    print("\n".join(lines), file=sys.stderr)
    return 2


def changed_files() -> list:
    try:
        output = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=20, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    files = []
    for line in output.splitlines():
        if len(line) < 4 or line[:2].strip() == "D":
            continue
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        files.append(path.strip().strip('"'))
    return files


def stop(payload: dict) -> int:
    violations = []
    for rel in changed_files():
        if not cyber_rules.in_scope(rel):
            continue
        path = PROJECT_ROOT / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        violations += cyber_rules.scan_text(rel, text)

    if not violations:
        return 0

    summary = "\n".join(f"  - {violation.describe()}" for violation in violations[:20])
    message = (
        f"Changed files break {cyber_rules.REQUIREMENTS_DOC} (coding rules):\n{summary}\n"
        "Fix them (or justify with `cyber-allow: CR-nn <reason>`) before finishing."
    )
    if payload.get("stop_hook_active"):
        # Already asked once in this turn: inform the user instead of looping.
        print(json.dumps({"systemMessage": message}))
    else:
        print(json.dumps({"decision": "block", "reason": message}))
    return 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "session-start":
        return session_start()
    payload = read_payload()
    if mode == "pre-tool-use":
        return pre_tool_use(payload)
    if mode == "stop":
        return stop(payload)
    print(f"cyber_guard.py: unknown mode {mode!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
