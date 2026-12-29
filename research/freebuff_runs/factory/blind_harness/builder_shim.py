#!/usr/bin/env python3
"""Isolated shim that loads a builder file and answers ONE scenario payload.

Invoked by run_blind_audit.py in a child process:
  python3 -I builder_shim.py /path/to/builder.py
Stdin  : one JSON line {"task": "...", "input": {...}}
Stdout : one JSON line {"ok": true, "output": {...}} or {"ok": false, "error": "..."}
The sealed scenario path is never passed to this process.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_builder(path: str):
    p = Path(path).resolve()
    if str(p.parent) not in sys.path:
        sys.path.insert(0, str(p.parent))
    spec = importlib.util.spec_from_file_location("blind_builder_module", str(p))
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load builder module")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "solve") or not callable(mod.solve):
        raise RuntimeError("builder must define solve(task, payload)")
    return mod


def main() -> int:
    if len(sys.argv) != 2:
        print(json.dumps({"ok": False, "error": "usage: builder_shim.py <builder.py>"}))
        return 0
    try:
        mod = _load_builder(sys.argv[1])
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "import: %s: %s" % (type(exc).__name__, exc)}))
        return 0
    line = sys.stdin.readline()
    try:
        req = json.loads(line)
        output = mod.solve(req.get("task"), req.get("input") or {})
        if not isinstance(output, dict):
            raise TypeError("solve() must return a dict, got %s" % type(output).__name__)
        print(json.dumps({"ok": True, "output": output}, default=str))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
