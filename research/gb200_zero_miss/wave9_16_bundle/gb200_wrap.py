#!/usr/bin/env python3
"""Tiny wrapper: restore gzip-compressed real_legs_preholdout.jsonl, then run gb200_sweep.py unchanged."""
import gzip, os, runpy, shutil, sys
from pathlib import Path
here = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
for base in [here / "inputs", here]:
    gz = base / "real_legs_preholdout.jsonl.gz"
    dst = base / "real_legs_preholdout.jsonl"
    if gz.exists() and not dst.exists():
        tmp = base / "real_legs_preholdout.jsonl.tmp"
        with gzip.open(gz, "rb") as fi, open(tmp, "wb") as fo:
            shutil.copyfileobj(fi, fo)
        os.replace(tmp, dst)
sys.argv = [str(here / "gb200_sweep.py")] + sys.argv[1:]
runpy.run_path(str(here / "gb200_sweep.py"), run_name="__main__")
