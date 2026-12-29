import json
import os
import sys
from pathlib import Path

import pandas as pd

root = Path(os.environ["AGENT37_INPUT_DIR"])
for candidate in (root / "fbq404_work", root / "maker_input" / "fbq404_work"):
    if candidate.is_dir():
        root = candidate
        break
sys.path.insert(0, str(root))
import maker_fill_simulator as mfs

df = mfs.standardize_shadow_cache(root / "shadow_sim.parquet")
out = {}
for variant, limit, fill in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
    out[variant] = mfs.cell_stats(df, limit, fill, B=1000, seed=20261227, include_date=True)
Path(os.environ["AGENT37_OUTPUT_DIR"]).mkdir(parents=True, exist_ok=True)
(Path(os.environ["AGENT37_OUTPUT_DIR"]) / "maker_fill_results.json").write_text(json.dumps(out, indent=2))
print(json.dumps({k: v["point"] for k, v in out.items()}, sort_keys=True))
