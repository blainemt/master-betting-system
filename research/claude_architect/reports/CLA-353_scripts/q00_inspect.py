"""CLA-353 q00: inspect the CLA-258 extracts (read-only). No database is opened."""
import json
import os
import pandas as pd

S = "/workspace/master-betting/research/claude_architect/reports/CLA-258_scripts/out"
df = pd.read_parquet(S + "/qh_starts.parquet")
print(df.shape)
print(list(df.columns))
print(df.head(2).T.to_string())
with open(S + "/kalshi_k_legs_2026.jsonl") as f:
    for i, line in enumerate(f):
        if i < 1:
            print(sorted(json.loads(line).keys()))
            print(line[:1500])
        else:
            break
for p in ["box_starters_2026.parquet", "games_2026.parquet", "kalshi_k_quotes.parquet"]:
    fp = "/workspace/master-betting/research/freebuff_runs/fbq529_work/" + p
    if os.path.exists(fp):
        d = pd.read_parquet(fp)
        print(p, d.shape, list(d.columns))
        print(d.head(2).T.to_string())
print(sorted(os.listdir("/workspace/master-betting/research/freebuff_runs/fbq529_work"))[:80])
