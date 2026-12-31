#!/usr/bin/env python3
"""Dry-run tonight's live board through mandatory_model_gate (floor=0.87) + side_first_gate:
compares MB_PROMOTED_MAINLINE_GATE=0 (base) vs MB_PROMOTED_MAINLINE_GATE=1 (promoted ON). No orders placed."""
import json, os
from datetime import datetime, timezone
from pathlib import Path

from research.live_snipe import mandatory_model_gate as mmg
from research.live_snipe import promoted_mainline_models as pmm

ROOT = Path("/workspace/master-betting")
now = datetime.now(timezone.utc)
injuries = mmg.load_injuries(now)
trades = mmg.load_trades(now, allow_refresh=False)

pool_raw = json.loads((ROOT / "data/prewarm_pool/latest_pool.json").read_text())
pool_legs = pool_raw if isinstance(pool_raw, list) else (pool_raw.get("legs") or pool_raw.get("pool") or [])
ncaab_raw = json.loads((ROOT / "data/prewarm_pool/ncaab_team_legs_separate.json").read_text())
ncaab_legs = ncaab_raw if isinstance(ncaab_raw, list) else (ncaab_raw.get("legs") or ncaab_raw.get("pool") or [])

# Deduplicate by (ticker, side)
seen = set()
all_legs = []
for l in pool_legs + ncaab_legs:
    k = (l.get("ticker") or l.get("market_ticker"), l.get("side"))
    if k not in seen:
        seen.add(k)
        all_legs.append(l)

print(f"Total unique legs on tonight's board: {len(all_legs)}")

for flag_val, label in [("0", "BASE (flag OFF)"), ("1", "PROMOTED (flag ON)")]:
    os.environ[pmm.FLAG_ENV] = flag_val
    pmm.clear_cache()
    mmg._MODEL_CACHE.clear()
    passed = []
    promoted_scored = 0
    ncaab_ml_scored = 0
    nba_prop_scored = 0
    for leg in all_legs:
        res = mmg.check_leg(leg, floor=mmg.DEFAULT_FLOOR, now=now, injuries=injuries, trades=trades)
        src = str(res.get("model_source") or "")
        if "gb209_ncaab_ml_ens_v1" in src:
            promoted_scored += 1
            ncaab_ml_scored += 1
        elif "gb209_nba_props_b22_ens_v1" in src:
            promoted_scored += 1
            nba_prop_scored += 1
        if res.get("ok"):
            passed.append(res)
    by_sp = {}
    for r in passed:
        sp = r.get("sport") or "?"
        by_sp[sp] = by_sp.get(sp, 0) + 1
    avg_mp = sum(r["model_p"] for r in passed) / len(passed) if passed else 0.0
    min_mp = min((r["model_p"] for r in passed), default=0.0)
    print(f"  [{label}] passed_87={len(passed)}/{len(all_legs)} | min_p={min_mp:.4f} avg_p={avg_mp:.4f} | by_sport={by_sp} | promoted_scored={promoted_scored} (ncaab_ml={ncaab_ml_scored}, nba_prop={nba_prop_scored})")
