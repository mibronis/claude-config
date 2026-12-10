#!/usr/bin/env python3
"""PostToolUse hook: after an edit that lands in this repo, tell Claude to commit it with a rationale."""
import json, os, sys

REPO = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
try:
    path = json.load(sys.stdin).get("tool_input", {}).get("file_path") or ""
except Exception:
    sys.exit(0)
real = os.path.realpath(os.path.expanduser(path))
if not real.startswith(REPO + os.sep) or real.startswith(os.path.join(REPO, "secrets") + os.sep):
    sys.exit(0)
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
    f"{real} is tracked in the claude-config repo ({REPO}). Once this change is complete, and before ending the turn, "
    f"commit only the files you changed there (git -C {REPO} add <files>; commit) with a short subject plus a line "
    "'Why: <the reason the user wanted this change>', then push. The commit-msg hook rejects messages without 'Why:'."}}))
