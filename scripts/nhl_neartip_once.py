#!/usr/bin/env python3
"""Run one lock-guarded NHL capture and conditional handoff; never sleep."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import nhl_neartip_capture


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    return nhl_neartip_capture.main([*args, '--once'])


if __name__ == '__main__':
    raise SystemExit(main() or 0)
