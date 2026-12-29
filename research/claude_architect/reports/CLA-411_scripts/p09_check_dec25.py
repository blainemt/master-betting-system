"""CLA-411 p09: status of the two Dec 25 tickets CLA-317 reported as winners (read-only)."""
import json
ROOT = "/workspace/master-betting/"
D = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
IDS = ("MZNGRATHN", "E2I2NMAUR")
seen = set()
for l in open(D + "nfl_legs.jsonl"):
    r = json.loads(l)
    if r["ticket"][-9:] in IDS and r["ticket"] not in seen:
        seen.add(r["ticket"])
        print("panel", r["ticket"][-9:], r["tag"], r["date"], "legs", r["t_legs"], "miss", r["t_miss"], "void", r["t_void"], "unf", r["t_unf"])
for l in open(ROOT + "data/real_kalshi_combos.jsonl"):
    if not any(i in l for i in IDS):
        continue
    try:
        r = json.loads(l)
    except Exception:
        continue
    print("ledger", r.get("ticker", "")[-9:], r.get("row_type"), r.get("event"), r.get("ticket_result"), r.get("won"), r.get("pnl"),
          r.get("n_miss"), r.get("n_hit"), str(r.get("note", ""))[:160])
