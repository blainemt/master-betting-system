#!/usr/bin/env python3
"""Short live verification job for the Agent37 fleet."""
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(37 + int(os.environ["AGENT37_SHARD_INDEX"]))
start = time.monotonic()
iterations = 0
trials = 0
hits = 0
while time.monotonic() - start < 5:
    sample = rng.random((2000, 16))
    hits += int(np.all(sample < 0.95, axis=1).sum())
    trials += len(sample)
    iterations += 1

frame = pd.DataFrame({"sport": ["NBA", "NFL", "NHL"], "value": [1.0, 2.0, 3.0]})
assert float(frame["value"].sum()) == 6.0
assert np.allclose(np.eye(3) @ np.ones(3), np.ones(3))
inputs = Path(os.environ["AGENT37_INPUT_DIR"])
marker = inputs / "smoke_input.json"
if marker.exists():
    assert json.loads(marker.read_text()) == {"check": "agent37-smoke"}

result = {
    "ok": True,
    "python": platform.python_version(),
    "numpy": np.__version__,
    "pandas": pd.__version__,
    "cpu_count": os.cpu_count(),
    "benchmark_seconds": round(time.monotonic() - start, 3),
    "iterations": iterations,
    "trials": trials,
    "hit_rate": hits / trials,
    "input_verified": marker.exists(),
    "args": sys.argv[1:],
}
Path(os.environ["AGENT37_OUTPUT_DIR"], "benchmark.json").write_text(json.dumps(result, indent=2) + chr(10))
print(json.dumps(result))
