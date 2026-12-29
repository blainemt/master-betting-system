#!/usr/bin/env python3
"""Read-only: build ALL candidate rungs (no safest-rung collapse) for 26DEC28 with model/sharp probs."""
import sys, json, argparse
from pathlib import Path
from datetime import datetime, timedelta
sys.path.insert(0, "/workspace/master-betting")
sys.path.insert(0, "/workspace/master-betting/research/live_snipe")
import prewarm_pool as pw

out = Path("/workspace/master-betting/research/live_snipe/dec28_conv")
now = pw.now_pt()
dates = [datetime.fromisoformat("2026-12-28").date()]
tokens = [pw.date_token(d) for d in dates]
transport = pw.GetOnly(pw.default_req())
scan = pw.scan_markets(transport, tokens, include_ncaab=False, workers=16)
mbs = scan["markets_by_series"]
cands, rejected = pw.build_candidates(mbs, now, min_price=0.55, max_price=0.97, max_spread=0.08, include_ncaab=False)
cands = [l for l in cands if l["sport"] in ("NBA", "NFL", "NHL")]
models = pw.load_models(dates)
for l in cands:
    if l["kind"] == "prot_prop":
        mp = pw.model_prob_for_prop(l, models)
        if mp:
            l.update(mp)
sports = sorted({l["sport"].lower() for l in cands})
payloads, sharp_info = pw.load_sharp_payloads(sports, out / "prewarm" / "odds_cache", max_age_min=30.0, allow_fetch=False)
game_idx = pw.build_sharp_game_index(payloads)
prop_idx = pw.build_sharp_prop_index(payloads)
tnames = pw.team_name_index(mbs)
for l in cands:
    try:
        pw.attach_sharp(l, game_idx, prop_idx, tnames)
    except Exception as e:
        pass
    pw.combine_probs(l)
json.dump({"generated_pt": now.isoformat(), "n": len(cands), "legs": cands}, open(out / "all_rungs.json", "w"))
print("cands", len(cands), "rejected", len(rejected))
