"""Replay mandatory_model_gate.check_leg (read-only, no log writes) on distinct Dec 30 placed legs,
and compare the gate's model_p with the leg's recorded model_p / sharp_p, split by prob_source."""
import json, sys, copy, collections
sys.path.insert(0, ".")
from datetime import datetime
from research.live_snipe import mandatory_model_gate as mg
day = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"
placed = {}
for l in open("data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("slate_date") == day and r.get("event") == "combo_fill":
        for L in r["legs"]:
            placed.setdefault((L.get("market_ticker"), L.get("side")), (L, r["ts_pt"]))
agg = collections.defaultdict(collections.Counter)
rows = []
for (k, (L, ts)) in placed.items():
    now = datetime.fromisoformat(ts)
    inj = mg.load_injuries(now)
    tr = mg.load_trades(now, allow_refresh=False)
    v = mg.check_leg(copy.deepcopy(L), floor=0.85, now=now, injuries=inj, trades=tr)
    ps = str(L.get("prob_source"))
    a = agg[ps]
    a["n"] += 1
    a["replay_ok"] += bool(v.get("ok"))
    g = (L.get("model_gate") or {}).get("model_p")
    if v.get("model_p") is not None and g is not None and abs(v["model_p"] - g) < 1e-6:
        a["replay_matches_recorded_gate_p"] += 1
    if L.get("raw_model_p") is None:
        a["raw_model_p_missing"] += 1
    note = v.get("model_note")
    a["note:" + str(note)] += 1
    if ps == "sharp" and v.get("model_p") is not None and L.get("model_p") is not None and v["model_p"] < 0.85 <= 1 and False:
        pass
    rows.append((ps, k, L.get("model_p"), L.get("raw_model_p"), L.get("sharp_p"), g, v.get("model_p"), v.get("model_source"), note, v.get("ok"), v.get("reasons"), L.get("side_ask")))
for ps, a in agg.items():
    print(ps, dict(a))
print()
for row in rows:
    if row[0] == "sharp":
        print(row)
