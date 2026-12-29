#!/usr/bin/env python3
"""Compatibility entry point for the updated December 3 ticket grader."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).resolve().parent/'grade_dec03.py'),run_name='__main__')
