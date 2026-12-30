#!/usr/bin/env python3
"""GB200-001 NBA 80-95 band: freeze discovery-derived rule set, then score holdout once.

Holdout = is_holdout == 1 (placed_date >= 2026-12-28). Rules are frozen before any holdout
outcome is read in this script. Selection used discovery only.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_001_nba_band_situations_work")

d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.sport == "nba") & (d.price >= 0.80) & (d.price < 0.95)].copy()
d["mp"] = d["cal_p"].fillna(d["model_p"])
d["gap"] = d["mp"] - d["price"]
d["y"] = d["hit"].astype(float) - d["price"].astype(float)

# Frozen rule predicates (defined on discovery only; no holdout tuning)
def rule_fn(key):
    if key == "keep_band92_95_model80_85":
        return (d.price >= 0.92) & (d.mp >= 0.80) & (d.mp < 0.85)
    if key == "keep_band89_92_gap2_5c":
        return (d.price >= 0.89) & (d.price < 0.92) & (d.gap >= 0.02) & (d.gap < 0.05)
    if key == "avoid_prot":
        return d.prot.fillna(False).astype(bool)
    if key == "avoid_start_rate_sometimes":
        return (d.base_start_rate_l10 > 0.001) & (d.base_start_rate_l10 < 0.5)
    if key == "avoid_live_after_start":
        return d.live.fillna(False).astype(bool)
    if key == "avoid_model_lt80":
        return d.mp < 0.80
    if key == "avoid_prop_pts_ast":
        return d.mtype.isin(["prop_pts", "prop_ast"])
    if key == "avoid_band80_85":
        return d.price < 0.85
    if key == "avoid_model90_95":
        return (d.mp >= 0.90) & (d.mp < 0.95)
    if key == "keep_totals":
        return d.mtype.isin(["total", "team_total"])
    if key == "keep_prop_3pt":
        return d.mtype == "prop_3pt"
    if key == "keep_prop_reb":
        return d.mtype == "prop_reb"
    if key == "keep_side_no":
        return d.side == "no"
    if key == "avoid_spread":
        return d.mtype == "spread"
    raise KeyError(key)

RULES = [
    # (key, direction, selection_origin, short rule text)
    ("keep_band92_95_model80_85", "keep", "scan_BH_fold", "price 0.92-0.95 AND mp 0.80-0.85"),
    ("keep_band89_92_gap2_5c", "keep", "scan_BH_fold", "price 0.89-0.92 AND (mp-price) 0.02-0.05"),
    ("avoid_prot", "avoid", "prespecified_1way", "protected (PROT) leg"),
    ("avoid_start_rate_sometimes", "avoid", "prespecified_1way", "started 1-49% of last 10 (role unstable)"),
    ("avoid_live_after_start", "avoid", "prespecified_1way", "live leg placed after start"),
    ("avoid_model_lt80", "avoid", "prespecified_1way", "mp < 0.80 (model disagrees with 80%+ price)"),
    ("avoid_prop_pts_ast", "avoid", "prespecified_1way", "market in {prop_pts, prop_ast}"),
    ("avoid_band80_85", "avoid", "prespecified_1way", "price 0.80-0.85 sub-band"),
    ("avoid_model90_95", "avoid", "prespecified_1way", "mp 0.90-0.95"),
    ("avoid_spread", "avoid", "prespecified_1way", "market = spread"),
    ("keep_totals", "keep", "prespecified_1way", "market in {total, team_total}"),
    ("keep_prop_3pt", "keep", "prespecified_1way", "market = prop_3pt"),
    ("keep_prop_reb", "keep", "prespecified_1way", "market = prop_reb"),
    ("keep_side_no", "keep", "prespecified_1way", "side = no"),
]

disc = d[d.is_holdout == 0]
hold = d[d.is_holdout == 1]
dates = sorted(disc.placed_date.unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc = disc.copy()
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))

def cluster_stats(g):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, se=None, p2=None, games=0, wilson_lo=None)
    edge = float((g.hit - g.price).mean())
    grp = g.groupby("game_key")["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = None; p2 = None
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = float(math.sqrt((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)))
        p2 = float(2 * stats.t.sf(abs(edge / se), df=m - 1)) if se > 0 else 0.0
    hit = float(g.hit.mean()); k = int(g.hit.sum())
    z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=k, hit=round(hit, 4), price=round(float(g.price.mean()), 4),
                edge=round(edge, 4), se=round(se, 4) if se is not None else None,
                p2=round(p2, 4) if p2 is not None else None, games=m, wilson_lo=round(wl, 4),
                edge_vs_model=round(float((g.hit - g.mp).mean()), 4) if g.mp.notna().any() else None)

frozen = {"study": "GB200-001", "sport": "nba", "band": "[0.80,0.95)",
          "frozen_at": "2026-12-30", "selection": "discovery only (is_holdout==0)",
          "fold_cuts": {"F1_end_before": str(c1), "F2_end_before": str(c2)},
          "rules": []}
for key, direction, origin, text in RULES:
    m_d = rule_fn(key)[disc.index].values
    g_d = disc[m_d]
    fold_edges = {}
    fold_valid = []
    for f in ["F1", "F2", "F3"]:
        gg = g_d[g_d["fold"] == f]
        fold_edges[f] = {"n": int(len(gg)), "edge": round(float((gg.hit - gg.price).mean()), 4) if len(gg) else None}
        if len(gg) >= 10:
            fold_valid.append(fold_edges[f]["edge"])
    sign = 1 if g_d.y.mean() > 0 else -1
    same = sum((1 if e > 0 else -1) == sign for e in fold_valid)
    fold_stable = bool(len(fold_valid) >= 2 and same == len(fold_valid) and min(abs(e) for e in fold_valid) >= 0.005)
    frozen["rules"].append({"key": key, "direction": direction, "origin": origin, "text": text,
                            "discovery": cluster_stats(g_d), "folds": fold_edges,
                            "folds_valid": len(fold_valid), "folds_same_sign": int(same),
                            "fold_stable": fold_stable})
(WORK / "frozen_rules.json").write_text(json.dumps(frozen, indent=1))

# ---- SINGLE holdout scoring pass ----
out = {"study": "GB200-001", "holdout_rows": int(len(hold)), "holdout_games": int(hold.game_key.nunique()),
       "holdout_dates": sorted(hold.placed_date.unique()), "baseline_discovery": cluster_stats(disc),
       "baseline_holdout": cluster_stats(hold), "rules": []}
for r in frozen["rules"]:
    key = r["key"]
    m_h = rule_fn(key)[hold.index].values
    g_h = hold[m_h]
    hst = cluster_stats(g_h)
    d_st = r["discovery"]
    holds = hst["n"] >= 10 and hst["games"] >= 3
    same_sign = holds and hst["edge"] is not None and np.sign(hst["edge"]) == np.sign(d_st["edge"])
    discovery_ok = bool(r["fold_stable"] and d_st["p2"] is not None and d_st["p2"] < 0.05)
    if not holds:
        verdict = "INCONCLUSIVE"
    elif discovery_ok and same_sign:
        verdict = "CONFIRMED"
    else:
        verdict = "NOT CONFIRMED"
    out["rules"].append({**r, "holdout": hst, "verdict": verdict,
                         "discovery_significant_uncorrected_p05": bool(d_st["p2"] is not None and d_st["p2"] < 0.05)})

# Combined policy: drop all avoid-flagged legs from 80-95 band
avoid_mask_d = np.zeros(len(disc), dtype=bool)
avoid_mask_h = np.zeros(len(hold), dtype=bool)
for key, direction, origin, text in RULES:
    if direction == "avoid":
        avoid_mask_d |= rule_fn(key)[disc.index].values
        avoid_mask_h |= rule_fn(key)[hold.index].values
# add band<85 already in avoid? avoid_band80_85 included above
out["combined_policy"] = {
    "description": "exclude all legs flagged by any frozen avoid rule",
    "discovery_all": cluster_stats(disc), "discovery_kept": cluster_stats(disc[~avoid_mask_d]),
    "discovery_dropped": cluster_stats(disc[avoid_mask_d]),
    "holdout_all": cluster_stats(hold), "holdout_kept": cluster_stats(hold[~avoid_mask_h]),
    "holdout_dropped": cluster_stats(hold[avoid_mask_h]),
}
(WORK / "holdout_eval.json").write_text(json.dumps(out, indent=1))
pd.set_option("display.width", 260)
print("DISCOVERY baseline", out["baseline_discovery"])
print("HOLDOUT baseline", out["baseline_holdout"])
print("\nFROZEN RULE HOLDOUT TABLE:")
for r in out["rules"]:
    d_ = r["discovery"]; h_ = r["holdout"]
    print(f"{r['direction']:5s} | {r['key']:28s} | disc n={d_['n']:4d} hit={d_['hit']} price={d_['price']} edge={d_['edge']:+.4f} p2={d_['p2']} fold={r['folds_same_sign']}/{r['folds_valid']} stable={r['fold_stable']} | hold n={h_['n']:3d} hit={h_['hit']} price={h_['price']} edge={h_['edge']} games={h_['games']} | {r['verdict']}")
print("\nCOMBINED:", json.dumps(out["combined_policy"], indent=1))
