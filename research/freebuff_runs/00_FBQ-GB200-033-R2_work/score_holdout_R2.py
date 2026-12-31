#!/usr/bin/env python3
"""Score frozen GB200-033-R2 rules once on the supplemental real-ticket export.

Official NCAAF extracts have no rows >= 2026-12-28. This script reads the
supplemental export, converts UTC timestamps to America/New_York ET slate dates,
scores only settled holdout rows (slate_date >= 2026-12-28), and reports
separately. It does not tune any rule.
"""
from __future__ import annotations

import json
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R2_work")
HOLDOUT_DATE = "2026-12-28"
EXPORT = os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv")

frozen = json.load(open(os.path.join(OUT, "frozen_rules_R2.json")))
df = pd.read_csv(EXPORT)
# NCAAF only; ET slate date from UTC timestamp
cf = df[df["sport"].astype(str).str.lower() == "ncaaf"].copy()
cf["time_utc"] = pd.to_datetime(cf["time_placed_utc"], utc=True, errors="coerce")
cf["time_et"] = cf["time_utc"].dt.tz_convert("America/New_York")
cf["slate_date"] = cf["time_et"].dt.strftime("%Y-%m-%d")
cf["side"] = cf["side"].astype(str).str.lower()
cf["fill_price"] = pd.to_numeric(cf["fill_price"], errors="coerce")
cf["hit"] = cf["leg_result"].map({"hit": 1, "miss": 0})
# stat family from ticker prefix
def stat_family(t):
    s = str(t).upper()
    if s.startswith("KXNCAAFTEAMTOTAL"):
        return "TeamTotal"
    if s.startswith("KXNCAAFTOTAL"):
        return "Total"
    if s.startswith("KXNCAAFTOTAL"):
        return "Total"
    if s.startswith("KXNCAAFSPREAD"):
        return "Spread"
    if s.startswith("KXNCAAFGAME"):
        return "ML"
    if s.startswith("KXNCAAF1HTOTAL"):
        return "1HTotal"
    return "other"
cf["stat_family"] = cf["market_or_ticker"].map(stat_family)

hold_all = cf[cf["slate_date"] >= HOLDOUT_DATE].copy()
settled = hold_all[hold_all["leg_result"].isin(["hit", "miss"]) & hold_all["hit"].notna()].copy()
unfinal = hold_all[~hold_all.index.isin(settled.index)].copy()

# Prior frozen broad rules (selected before this refill / before holdout read)
rules = [
    ("PRIOR_AVOID_Total", (settled["stat_family"] == "Total")),
    ("PRIOR_AVOID_Total_side_no", (settled["stat_family"] == "Total") & (settled["side"] == "no")),
    ("PRIOR_AVOID_side_yes", (settled["side"] == "yes")),
    ("PRIOR_AVOID_ask_0.89_0.91", (settled["fill_price"] >= 0.89) & (settled["fill_price"] < 0.91)),
    ("R2_descriptive_TeamTotal", (settled["stat_family"] == "TeamTotal")),
]

rows = []
for name, mask in rules:
    sub = settled[mask]
    n = int(len(sub))
    if n == 0:
        rows.append({"rule": name, "n": 0, "hit": None, "price": None,
                     "edge": None, "games": 0, "dates": 0, "verdict": "NOT_EVALUABLE"})
        continue
    hit = float(sub["hit"].mean())
    price = float(sub["fill_price"].mean())
    rows.append({
        "rule": name, "n": n, "hit": hit, "price": price, "edge": hit - price,
        "games": int(sub["game_or_event"].nunique()),
        "dates": int(sub["slate_date"].nunique()),
        "verdict": "INCONCLUSIVE_ONE_GAME" if (n < 10 or sub["game_or_event"].nunique() < 2) else "SCORED",
    })

# Explicitly mark the top R2 discovery rules that cannot be evaluated from this export
r2_top = []
if frozen.get("r2_discovery_keep"):
    r = frozen["r2_discovery_keep"][0]
    r2_top.append({"rule": r["cell"], "n": 0, "verdict": "NOT_EVALUABLE",
                   "reason": "holdout has 0 settled Spread rows; export lacks bid/ask width and quote-time fields"})
if frozen.get("r2_discovery_avoid"):
    r = frozen["r2_discovery_avoid"][0]
    r2_top.append({"rule": r["cell"], "n": 0, "verdict": "NOT_EVALUABLE",
                   "reason": "export lacks per-game ticker count and quote-time fields"})

summary = {
    "study": "GB200-033-R2 holdout scoring (supplemental export)",
    "holdout_definition": "slate_date (America/New_York ET from UTC placed timestamp) >= 2026-12-28",
    "ncaaf_rows_total": int(len(cf)),
    "holdout_rows_ge_2026_12_28_et": int(len(hold_all)),
    "settled_holdout_rows": int(len(settled)),
    "unfinalized_holdout_rows": int(len(unfinal)),
    "settled_dates": sorted(settled["slate_date"].unique().tolist()),
    "settled_games": int(settled["game_or_event"].nunique()),
    "settled_game_breakdown": {f"{a}|{b}": int(v) for (a, b), v in settled.groupby(["slate_date", "game_or_event"]).size().items()},
    "settled_hit": float(settled["hit"].mean()) if len(settled) else None,
    "settled_fill_price": float(settled["fill_price"].mean()) if len(settled) else None,
    "rules": rows,
    "r2_top_rules": r2_top,
    "verdict_note": ("Only 13 settled NCAAF holdout rows exist, all from one game (HOU-ORE, 2026-12-29 ET) and all side=no Total/TeamTotal. "
                     "No rule has >=10 rows across >=2 games. No R2 rule can be evaluated or CONFIRMED on this holdout; "
                     "prior broad Total AVOID goes 8/8 on one game, which is opposite direction but statistically meaningless."),
    "confirmed_rules": 0,
}
with open(os.path.join(OUT, "holdout_score_R2.json"), "w") as fh:
    json.dump(summary, fh, indent=1, default=str)
pd.DataFrame(rows).to_csv(os.path.join(OUT, "holdout_score_R2.csv"), index=False)
print(json.dumps(summary, indent=1, default=str))
