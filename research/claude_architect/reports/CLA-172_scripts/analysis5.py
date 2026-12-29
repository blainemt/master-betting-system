#!/usr/bin/env python3
"""CLA-172 analysis part 5: Dec 26 holdout legs built by the parallel brief CLA-171 (dec26_legs.jsonl).
A forward fold: every leg was placed on the slate the GB-145 count table describes, after all panels used elsewhere end."""
import json, collections, math
import pandas as pd, numpy as np
import sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-172_scripts")
import cla172_booster_inventory as inv
R = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-171_scripts/dec26_legs.jsonl")]
print("rows", len(rows), "keys", sorted(rows[0].keys()))
df = pd.DataFrame(rows)
print(df.head(3).to_string())
df = df[df["a"].notna() & df["y"].notna() & (df["a"] < 1)].copy()
df["band"] = np.where((df.a >= 0.80) & (df.a <= 0.98), "80-98", np.where(df.a > 0.98, "99+", "<80"))
df["sub"] = np.where(df.a >= 0.95, "95-98", np.where(df.a >= 0.90, "90-94", np.where(df.a >= 0.80, "80-89", "<80")))
print("priced graded legs", len(df), "unique tickers", df["t"].nunique())
print(df.groupby("band").apply(lambda x: pd.Series(dict(n=len(x), hit=x.y.mean(), ask=x.a.mean(), miss=(1 - x.y).sum(), exp_miss_ask=(1 - x.a).sum()))).round(3).to_string())
b = df[df.band == "80-98"]
print(b.groupby("cl").apply(lambda x: pd.Series(dict(n=len(x), hit=x.y.mean(), ask=x.a.mean(), res=x.y.mean() - x.a.mean(), miss=(1 - x.y).sum(), exp_miss_ask=(1 - x.a).sum()))).round(3).to_string())
print(b.groupby(["cl", "sub"]).apply(lambda x: pd.Series(dict(n=len(x), hit=x.y.mean(), ask=x.a.mean()))).round(3).to_string())
# units: one per player / line family
b = b.assign(unit=[inv.parse(t)["unit"] for t in b["t"]], ladder=[inv.parse(t)["ladder"] for t in b["t"]], game=[inv.parse(t)["game"] for t in b["t"]], sport=[inv.parse(t)["sport"] for t in b["t"]])
print("in-band legs", len(b), "ladders", b["ladder"].nunique(), "units", b["unit"].nunique(), "games", b["game"].nunique(), "by sport", b.groupby("sport").size().to_dict())
u = b.groupby("unit").agg(n=("y", "count"), miss=("y", lambda v: int((1 - v).sum())))
multi = u[u.n > 1]
print("units with 2+ in-band legs:", len(multi), "legs on them:", int(multi.n.sum()), "units with 2+ misses:", int((multi.miss >= 2).sum()), "units with exactly 1 miss:", int((multi.miss == 1).sum()))
# same-unit pairs both-miss vs independence at ask
acc = [0, 0.0, 0.0]
for unit, x in b.groupby("unit"):
    y = x.y.values; a = x.a.values
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            acc[0] += 1; acc[1] += (1 - y[i]) * (1 - y[j]); acc[2] += (1 - a[i]) * (1 - a[j])
print("same-unit pairs", acc[0], "both-miss", acc[1], "expected if independent at ask", round(acc[2], 2))
