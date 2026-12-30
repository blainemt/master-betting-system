#!/usr/bin/env python3
"""GB-200 frozen leg filters for 80%+ legs, evaluated on discovery and (once) on holdout. Research only.
Rules frozen at 2026-12-29 ~20:50 PT from discovery (placed <= 2026-12-27) before holdout scoring."""
import json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[d.price >= 0.80].copy()
d["mp"] = d.cal_p.fillna(d.model_p)
d["gap"] = d.mp - d.price
d["band"] = np.where(d.price < 0.95, "80-95", "95+")

def b(x):
    return x.fillna(False).astype(bool)

# (sport, name, tier, fn) tier: avoid = drop, caution = drop only if ticket can still fill, keep = preferred
RULES = [
 ("nba", "live leg (placed after start)", "avoid", lambda x: x.live == True),
 ("nba", "protected (PROT) leg", "avoid", lambda x: x.prot == True),
 ("nba", "unstable starter role: started 1-50% of last 10", "avoid", lambda x: (x.base_start_rate_l10 > 0.01) & (x.base_start_rate_l10 < 0.5)),
 ("nba", "model below 80% (model disagrees with an 80%+ price)", "avoid", lambda x: x.mp < 0.80),
 ("nba", "price 80-85%", "caution", lambda x: x.price < 0.85),
 ("nba", "PRA prop", "caution", lambda x: x.mtype == "prop_pra"),
 ("nba", "placed 8-24h before start", "caution", lambda x: (x.lead_h >= 8) & (x.lead_h < 24)),
 ("nhl", "NHL spread", "avoid", lambda x: x.mtype == "spread"),
 ("nhl", "live leg", "avoid", lambda x: x.live == True),
 ("nhl", "NHL assists prop", "caution", lambda x: x.mtype == "prop_ast"),
 ("cbb", "price 80-85%", "avoid", lambda x: x.price < 0.85),
 ("cbb", "college total", "caution", lambda x: x.mtype == "total"),
 ("cbb", "model exceeds price by 5+ pts", "caution", lambda x: x.gap >= 0.05),
 ("nfl", "protected (PROT) leg", "avoid", lambda x: x.prot == True),
 ("nfl", "price below 90%", "caution", lambda x: x.price < 0.90),
 ("nfl", "YES side", "caution", lambda x: x.side == "yes"),
]
KEEP = [
 ("nba", "price>=90, pregame, not protected", lambda x: (x.price >= 0.90) & (x.live == False) & (x.prot == False)),
 ("nba", "team total or game total", lambda x: x.mtype.isin(["team_total", "total"])),
 ("nba", "3PT or rebounds prop", lambda x: x.mtype.isin(["prop_3pt", "prop_reb"])),
 ("nhl", "price>=90", lambda x: x.price >= 0.90),
 ("nhl", "model>=90", lambda x: x.mp >= 0.90),
 ("cbb", "spread priced >=90", lambda x: (x.mtype == "spread") & (x.price >= 0.90)),
 ("nfl", "price>=90", lambda x: x.price >= 0.90),
]

def wl(k, n, z=1.96):
    if n == 0: return float("nan")
    p = k / n; den = 1 + z*z/n; c = p + z*z/(2*n)
    return (c - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))) / den

def stats(g):
    n = len(g)
    return {"n": n, "hit": round(g.hit.mean(), 4) if n else None, "price": round(g.price.mean(), 4) if n else None,
            "edge": round(g.hit.mean() - g.price.mean(), 4) if n else None,
            "wilson_lo": round(wl(g.hit.sum(), n), 4) if n else None}

res = {"rules": [], "keep": [], "combined": []}
for sport, name, tier, fn in RULES:
    s = d[d.sport == sport]
    row = {"sport": sport, "rule": name, "tier": tier}
    for split, ss in [("disc", s[s.is_holdout == 0]), ("hold", s[s.is_holdout == 1])]:
        sel = b(fn(ss))
        row[split + "_flagged"] = stats(ss[sel])
        row[split + "_rest"] = stats(ss[~sel])
    res["rules"].append(row)
for sport, name, fn in KEEP:
    s = d[d.sport == sport]
    row = {"sport": sport, "rule": name}
    for split, ss in [("disc", s[s.is_holdout == 0]), ("hold", s[s.is_holdout == 1])]:
        sel = b(fn(ss))
        row[split + "_kept"] = stats(ss[sel])
    res["keep"].append(row)

# Combined policy per sport: drop avoid (+ optionally caution), compare with all 80%+ legs
for sport in ["nba", "nhl", "cbb", "nfl"]:
    s = d[d.sport == sport]
    for mode in ["avoid_only", "avoid_plus_caution"]:
        flag = pd.Series(False, index=s.index)
        for sp, name, tier, fn in RULES:
            if sp != sport: continue
            if tier == "avoid" or mode == "avoid_plus_caution":
                flag |= b(fn(s))
        row = {"sport": sport, "mode": mode}
        for split, m in [("disc", s.is_holdout == 0), ("hold", s.is_holdout == 1)]:
            ss = s[m]
            row[split + "_all"] = stats(ss)
            row[split + "_kept"] = stats(ss[~flag[m]])
            row[split + "_dropped"] = stats(ss[flag[m]])
        res["combined"].append(row)
    # stricter: price >= 90 pregame and not flagged by avoid
    flag = pd.Series(False, index=s.index)
    for sp, name, tier, fn in RULES:
        if sp == sport and tier == "avoid":
            flag |= b(fn(s))
    row = {"sport": sport, "mode": "price90_pregame_and_not_avoid"}
    for split, m in [("disc", s.is_holdout == 0), ("hold", s.is_holdout == 1)]:
        ss = s[m]
        keep = (~flag[m]) & (ss.price >= 0.90) & (ss.live != True)
        row[split + "_all"] = stats(ss)
        row[split + "_kept"] = stats(ss[keep])
        row[split + "_dropped"] = stats(ss[~keep])
    res["combined"].append(row)

(BASE / "outputs/leg_filter_eval.json").write_text(json.dumps(res, indent=1, default=str))
for sec in ["rules", "keep", "combined"]:
    print("=====", sec)
    for r in res[sec]:
        print(json.dumps(r, default=str))
