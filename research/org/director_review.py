#!/usr/bin/env python3
"""Record director review verdicts in telemetry. Run with scan (default) or record --help."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.telemetry.reviews import cli

if __name__ == "__main__":
    cli("director")
