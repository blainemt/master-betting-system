#!/usr/bin/env python3
"""PreToolUse guard for Claude Architect runs.

Reads the hook event JSON on stdin. Allows Write/Edit/MultiEdit/NotebookEdit only when every
target path resolves inside research/claude_architect/reports/. Denies writes anywhere else.
Exit 2 = block the tool call (stderr is shown to Claude). Never prints environment variables.
"""
import json
import os
import sys

REPORTS = os.path.realpath("/workspace/master-betting/research/claude_architect/reports")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def deny(msg):
    sys.stderr.write("claude_architect guard: " + msg + "\n")
    sys.exit(2)


def main():
    try:
        ev = json.load(sys.stdin)
    except Exception:
        deny("unreadable hook input; blocking write")
    tool = ev.get("tool_name", "")
    if tool not in WRITE_TOOLS:
        sys.exit(0)
    ti = ev.get("tool_input") or {}
    paths = [ti.get(k) for k in ("file_path", "notebook_path", "path") if ti.get(k)]
    if not paths:
        deny("write with no target path; blocked")
    cwd = ev.get("cwd") or "/workspace/master-betting"
    for p in paths:
        ap = p if os.path.isabs(p) else os.path.join(cwd, p)
        rp = os.path.realpath(ap)
        if not (rp == REPORTS or rp.startswith(REPORTS + os.sep)):
            deny("writes are allowed only under %s (attempted %s)" % (REPORTS, p))
    sys.exit(0)


if __name__ == "__main__":
    main()
