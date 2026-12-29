"""CLA-671 s6: placement-time metadata only for combo_fill rows with slate_date >= 2026-12-27.
Prints timestamps, tags, placer and paper/placed flags. Reads NO settlement, leg result or grade fields
(the Dec 27+ results holdout stays sealed)."""
import json

P = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
KEEP = ("tag", "slate_date", "ts_pt", "logged_at_pt", "placed", "paper", "placer", "stake", "live", "n_live_legs", "source", "owner_requested", "blaine_request_id")
for line in open(P):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("event") != "combo_fill":
        continue
    if str(r.get("slate_date")) < "2026-12-27":
        continue
    print({k: r.get(k) for k in KEEP})
