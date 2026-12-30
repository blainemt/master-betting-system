#!/usr/bin/env python3
"""GB-200: stability of candidate 80-95% band leg filters across discovery time folds (research only).
Discovery only (is_holdout == 0). Folds: Oct21-Nov30, Dec1-Dec14, Dec15-Dec27."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.price >= 0.80) & (d.price < 0.95) & (d.is_holdout == 0)].copy()
d["mp"] = d.cal_p.fillna(d.model_p)
d["gap"] = d.mp - d.price
d["fold"] = np.select([d.placed_date <= "2025-11-30", d.placed_date <= "2026-11-30", d.placed_date <= "2026-12-14"],
                      ["F0", "F1", "F2"], "F3")
print(d.fold.value_counts().to_dict())

def m(mask):
    return mask.fillna(False).astype(bool)

C = {
 "nba": {
  "AVOID live/after start": lambda x: x.live == True,
  "AVOID lead 8-24h": lambda x: (x.lead_h >= 8) & (x.lead_h < 24),
  "AVOID protected": lambda x: x.prot == True,
  "AVOID start_rate_l10 sometimes (0<r<0.5)": lambda x: (x.base_start_rate_l10 > 0.01) & (x.base_start_rate_l10 < 0.5),
  "AVOID start_rate_l10 in (0,0.8)": lambda x: (x.base_start_rate_l10 > 0.01) & (x.base_start_rate_l10 < 0.8),
  "AVOID prop_pra": lambda x: x.mtype == "prop_pra",
  "AVOID prop_ast": lambda x: x.mtype == "prop_ast",
  "AVOID prop_pts": lambda x: x.mtype == "prop_pts",
  "AVOID model<80": lambda x: x.mp < 0.80,
  "AVOID model-price>=5pts": lambda x: x.gap >= 0.05,
  "AVOID price 80-85": lambda x: x.price < 0.85,
  "AVOID l5 min 20-25 & price<85": lambda x: (x.base_l5_min >= 20) & (x.base_l5_min < 25) & (x.price < 0.85),
  "KEEP price>=90": lambda x: x.price >= 0.90,
  "KEEP price>=90 & pregame": lambda x: (x.price >= 0.90) & (x.live == False),
  "KEEP price>=90 & pregame & not prot": lambda x: (x.price >= 0.90) & (x.live == False) & (x.prot == False),
  "KEEP team_total/total": lambda x: x.mtype.isin(["team_total", "total"]),
  "KEEP prop_3pt/reb": lambda x: x.mtype.isin(["prop_3pt", "prop_reb"]),
  "KEEP side no": lambda x: x.side == "no",
 },
 "nhl": {
  "AVOID spread": lambda x: x.mtype == "spread",
  "AVOID prop_ast": lambda x: x.mtype == "prop_ast",
  "AVOID live": lambda x: x.live == True,
  "AVOID price 80-85 & gap 2-5": lambda x: (x.price < 0.85) & (x.gap >= 0.02) & (x.gap < 0.05),
  "KEEP price>=90": lambda x: x.price >= 0.90,
  "KEEP price>=90 & rest 3d+": lambda x: (x.price >= 0.90) & (x.rest_days >= 3),
  "KEEP opp b2b": lambda x: x.opp_b2b == True,
  "KEEP model>=90": lambda x: x.mp >= 0.90,
 },
 "cbb": {
  "AVOID price 80-85": lambda x: x.price < 0.85,
  "AVOID total": lambda x: x.mtype == "total",
  "AVOID side yes": lambda x: x.side == "yes",
  "AVOID lead 0-1h": lambda x: (x.lead_h >= 0) & (x.lead_h < 1),
  "AVOID model-price>=5pts": lambda x: x.gap >= 0.05,
  "KEEP spread & price>=90": lambda x: (x.mtype == "spread") & (x.price >= 0.90),
  "KEEP price>=90": lambda x: x.price >= 0.90,
  "KEEP side no": lambda x: x.side == "no",
 },
 "nfl": {
  "AVOID protected": lambda x: x.prot == True,
  "AVOID side yes": lambda x: x.side == "yes",
  "AVOID rush yds": lambda x: x.mtype == "prop_rshyds",
  "AVOID price<90": lambda x: x.price < 0.90,
  "KEEP price>=90": lambda x: x.price >= 0.90,
 },
}
out = []
for sport, rules in C.items():
    s = d[d.sport == sport]
    for name, fn in rules.items():
        sel = m(fn(s))
        row = {"sport": sport, "rule": name, "n": int(sel.sum()), "hit": s[sel].hit.mean(), "price": s[sel].price.mean(),
               "n_comp": int((~sel).sum()), "hit_comp": s[~sel].hit.mean(), "price_comp": s[~sel].price.mean()}
        signs = []
        for f in ["F1", "F2", "F3"]:
            sf = s[s.fold == f]
            sl = m(fn(sf))
            if sl.sum() >= 8 and (~sl).sum() >= 8:
                diff = (sf[sl].hit.mean() - sf[sl].price.mean()) - (sf[~sl].hit.mean() - sf[~sl].price.mean())
                row[f"{f}_n"] = int(sl.sum())
                row[f"{f}_edge_diff"] = round(float(diff), 4)
                signs.append(np.sign(diff))
            else:
                row[f"{f}_n"] = int(sl.sum())
        row["folds_same_sign"] = int(sum(1 for x in signs if x == np.sign(signs[0]))) if signs else 0
        row["folds_tested"] = len(signs)
        out.append(row)
O = pd.DataFrame(out)
pd.set_option("display.width", 250)
print(O.round(3).to_string(index=False))
O.to_csv(BASE / "outputs/leg_filter_stability_discovery.csv", index=False)
