#!/usr/bin/env python3
"""CLA-172 analysis part 3: small checks (Dec 26 game states, slate miss dispersion, quote lead time)."""
import math
import pandas as pd, numpy as np
S = "/workspace/master-betting/research/claude_architect/reports/CLA-172_scripts/"
df = pd.read_json(S + "panel.jsonl", lines=True, dtype={"g": str})
df["m"] = (df.a + df.b) / 2; df["w"] = df.a - df.b
df["boost"] = (df.a >= 0.80) & (df.a <= 0.98) & (df.w <= 0.0501) & (df.b > 0)
x = df[df.d == "2026-12-26"]
print("Dec 26 tracker games by tip (PT):")
print(x.groupby(["sp", x.tip.str[11:16]])["g"].nunique().to_string())
print("graded on Dec 26:", int(x.y.notna().sum()), "of", len(x))
for lab, lo in [("90-98c", 0.90), ("80-98c", 0.80)]:
    g = df[df.boost & df.y.notna() & (df.a >= lo)].copy()
    for sp, t in g.groupby("sp"):
        rows = []
        for d, z in t.groupby("d"):
            rows.append(dict(n=len(z), miss=(1 - z.y).sum(), e=(1 - z.m).sum(), v=(z.m * (1 - z.m)).sum(), ea=(1 - z.a).sum()))
        sl = pd.DataFrame(rows)
        print(lab, sp, "slates", len(sl), "sides", int(sl.n.sum()), "miss", int(sl.miss.sum()), "E_mid", round(sl.e.sum(), 1), "E_ask", round(sl.ea.sum(), 1),
              "dispersion", round(((sl.miss - sl.e) ** 2).sum() / sl.v.sum(), 2), "misses vs ask-implied", round(sl.miss.sum() / sl.ea.sum() - 1, 3),
              "vs mid-implied", round(sl.miss.sum() / sl.e.sum() - 1, 3))
print("lead minutes of last pre-tip quote, booster sides:")
print(df[df.boost].groupby("sp")["lead"].describe(percentiles=[.25, .5, .75, .9]).round(0).to_string())
