#!/usr/bin/env python3
"""CLA-172 analysis part 4: NCAAF tail totals by slate size (CLA-062 gx.jsonl, 2026 season, DraftKings close via ESPN)."""
import sys
import pandas as pd
sys.argv = [sys.argv[0], "none"]          # import tail_test without running sections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-172_scripts")
import analysis2 as a2
R = "/workspace/master-betting/research/claude_architect/reports/"
g = pd.read_json(R + "CLA-062_scripts/gx.jsonl", lines=True, dtype={"d": str})
g = g[(g["c"] == True) & g["t"].notna() & g["tp"].notna()].copy(); g["d"] = g["d"].astype(str).str[:10]
print("NCAAF 2026 lined completed games", len(g), "dates", g["d"].nunique(), g["d"].min(), g["d"].max(), "groups", g["grp"].value_counts().to_dict())
for m in [12, 19, 24]:
    g["y"] = (g["tp"] < g["t"] + m).astype(float)
    a2.tail_test(g, f"NCAAF NO Over close+{m} (2026)", "y", 80, [0, 3, 15, 200], ["1-3", "4-15", "16+"])
