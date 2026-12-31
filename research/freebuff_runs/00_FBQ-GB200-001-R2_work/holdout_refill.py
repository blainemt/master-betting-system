#!/usr/bin/env python3
"""GB200-001 refill pass 2 -- single frozen holdout scoring pass.

Verifies frozen_rules.json SHA-256 from the discovery scan, loads holdout rows once,
scores every frozen new rule and the prior GB200-001 frozen rules/composite.
NO selection or tuning happens here.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

from refill_defs import add_folds, cluster_stats, load_real_band_all

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R2_work")
fpath = WORK / "frozen_rules.json"
sha_now = hashlib.sha256(fpath.read_bytes()).hexdigest()
sha_exp = (WORK / "frozen_rules.sha256").read_text().strip()
assert sha_now == sha_exp, "frozen_rules.json hash mismatch!"
frozen = json.loads(fpath.read_text())

d = load_real_band_all()
disc = d[d.is_holdout == 0].copy()
hold = d[d.is_holdout == 1].copy()
assert disc.placed_date.max() < "2026-12-28"
print("HOLDOUT:", len(hold), "rows,", hold.game_key.nunique(), "games,",
      hold.placed_date.nunique(), "dates:", sorted(hold.placed_date.unique()))


def clause_mask(df, rule):
    if rule.startswith("T3-3:"):
        return ((df.price < 0.85) & (df.base_start_rate_l10 > 0.001) &
                (df.base_start_rate_l10 < 0.5)).values
    m = np.ones(len(df), dtype=bool)
    for part in rule.split(" AND "):
        col, val = part.split("=", 1)
        m &= (df[col].astype(str).values == val)
    return m


# prior GB200-001 frozen rule predicates
def prior_mask(df, key):
    if key == "keep_band92_95_model80_85":
        return ((df.price >= 0.92) & (df.mp >= 0.80) & (df.mp < 0.85)).values
    if key == "keep_band89_92_gap2_5c":
        return ((df.price >= 0.89) & (df.price < 0.92) & (df.gap >= 0.02) & (df.gap < 0.05)).values
    if key == "avoid_prot":
        return df.prot.fillna(False).astype(bool).values
    if key == "avoid_start_rate_sometimes":
        return ((df.base_start_rate_l10 > 0.001) & (df.base_start_rate_l10 < 0.5)).values
    if key == "avoid_live_after_start":
        return df.live.fillna(False).astype(bool).values
    if key == "avoid_model_lt80":
        return (df.mp < 0.80).values
    if key == "avoid_prop_pts_ast":
        return df.mtype.isin(["prop_pts", "prop_ast"]).values
    if key == "avoid_band80_85":
        return (df.price < 0.85).values
    if key == "avoid_model90_95":
        return ((df.mp >= 0.90) & (df.mp < 0.95)).values
    if key == "avoid_spread":
        return (df.mtype == "spread").values
    if key == "keep_totals":
        return df.mtype.isin(["total", "team_total"]).values
    if key == "keep_prop_3pt":
        return (df.mtype == "prop_3pt").values
    if key == "keep_prop_reb":
        return (df.mtype == "prop_reb").values
    if key == "keep_side_no":
        return (df.side == "no").values
    raise KeyError(key)


PRIOR = [
    ("keep_band92_95_model80_85", "keep", "price 0.92-0.95 AND mp 0.80-0.85"),
    ("keep_band89_92_gap2_5c", "keep", "price 0.89-0.92 AND (mp-price) 0.02-0.05"),
    ("avoid_prot", "avoid", "protected (PROT) leg"),
    ("avoid_start_rate_sometimes", "avoid", "started 1-49% of last 10"),
    ("avoid_live_after_start", "avoid", "live leg placed after start"),
    ("avoid_model_lt80", "avoid", "mp < 0.80"),
    ("avoid_prop_pts_ast", "avoid", "market in {prop_pts, prop_ast}"),
    ("avoid_band80_85", "avoid", "price 0.80-0.85"),
    ("avoid_model90_95", "avoid", "mp 0.90-0.95"),
    ("avoid_spread", "avoid", "market = spread"),
    ("keep_totals", "keep", "market in {total, team_total}"),
    ("keep_prop_3pt", "keep", "market = prop_3pt"),
    ("keep_prop_reb", "keep", "market = prop_reb"),
    ("keep_side_no", "keep", "side = no"),
]

out = {
    "study": "GB200-001-R2", "holdout_rows": int(len(hold)),
    "holdout_games": int(hold.game_key.nunique()),
    "holdout_dates": sorted(hold.placed_date.unique()),
    "frozen_sha256": sha_now,
    "baseline_discovery": cluster_stats(disc),
    "baseline_holdout": cluster_stats(hold),
    "new_rules": [], "prior_rules": [], "combined_policy": {},
}


def score_row(df, mask, disc_n, disc_edge, disc_bh, disc_fold, qualified):
    g = df[mask]
    st = cluster_stats(g)
    same = (np.isfinite(st["edge"]) and np.sign(st["edge"]) == np.sign(disc_edge))
    enough = st["n"] >= 10 and st["games"] >= 3
    if disc_n < 20:
        verdict = "INCONCLUSIVE"
    elif not qualified:
        verdict = "NOT CONFIRMED"
    elif not enough:
        verdict = "INCONCLUSIVE"
    elif same:
        verdict = "CONFIRMED"
    else:
        verdict = "NOT CONFIRMED"
    return {"holdout": st, "holdout_same_sign": bool(same), "verdict": verdict}


for rec in frozen["new_real_rules"]:
    rule = rec["rule"]
    mask_d = clause_mask(disc, rule)
    mask_h = clause_mask(hold, rule)
    qualified = bool(rec["bh_pass"] and rec["fold_stable"])
    row = {**rec}
    row.update(score_row(hold, mask_h, rec["n"], rec["edge"], rec["bh_pass"],
                         rec["fold_stable"], qualified))
    out["new_rules"].append(row)

for key, direction, text in PRIOR:
    mask_d = prior_mask(disc, key)
    mask_h = prior_mask(hold, key)
    g_d = disc[mask_d]
    sd = cluster_stats(g_d)
    # prior frozen record for discovery p/fold (from GB200-001 report)
    prior_json = json.loads(Path(
        "/workspace/master-betting/research/freebuff_runs/gb200_001_nba_band_situations_work/frozen_rules.json"
    ).read_text())
    prec = next(r for r in prior_json["rules"] if r["key"] == key)
    qualified = bool(prec["fold_stable"] and prec["discovery"]["p2"] is not None and
                     prec["discovery"]["p2"] < 0.05)
    row = {"key": key, "direction": direction, "text": text,
           "discovery": prec["discovery"], "folds": prec["folds"],
           "fold_stable": prec["fold_stable"], "qualified_prior": qualified}
    row.update(score_row(hold, mask_h, prec["discovery"]["n"], prec["discovery"]["edge"],
                         True, prec["fold_stable"], qualified))
    out["prior_rules"].append(row)

# composite (prior avoid flags)
def avoid_mask(df):
    m = np.zeros(len(df), dtype=bool)
    for key, direction, _ in PRIOR:
        if direction == "avoid":
            m |= prior_mask(df, key)
    return m

ad, ah = avoid_mask(disc), avoid_mask(hold)
out["combined_policy"] = {
    "description": "exclude all legs flagged by any prior frozen avoid rule",
    "discovery_all": cluster_stats(disc), "discovery_kept": cluster_stats(disc[~ad]),
    "discovery_dropped": cluster_stats(disc[ad]),
    "holdout_all": cluster_stats(hold), "holdout_kept": cluster_stats(hold[~ah]),
    "holdout_dropped": cluster_stats(hold[ah]),
    "holdout_kept_n": int((~ah).sum()), "holdout_kept_games": int(hold[~ah].game_key.nunique()),
}

(WORK / "holdout_refill_eval.json").write_text(json.dumps(out, indent=1, default=str))
pd.set_option("display.width", 260)
print("\nHOLDOUT baseline:", out["baseline_holdout"])
print("\nNEW FROZEN RULES (holdout scored once):")
for r in out["new_rules"]:
    h = r["holdout"]
    print(f"{r['direction']:5s} | {r['rule'][:58]:58s} | disc n={r['n']:4d} hit={r['hit']:.3f} "
          f"price={r['price']:.3f} edge={r['edge']:+.4f} p={r['p2_cons']} bh={r['bh_pass']} "
          f"fold={r['fold_stable']} | hold n={h['n']:3d} hit={h['hit']:.3f} price={h['price']:.3f} "
          f"edge={h['edge']:+.4f} games={h['games']} | {r['verdict']}")
print("\nPRIOR FROZEN RULES RE-SCORE:")
for r in out["prior_rules"]:
    h = r["holdout"]; ds = r["discovery"]
    print(f"{r['direction']:5s} | {r['key']:28s} | disc n={ds['n']:4d} edge={ds['edge']:+.4f} "
          f"| hold n={h['n']:3d} hit={h['hit']:.3f} price={h['price']:.3f} edge={h['edge']:+.4f} "
          f"games={h['games']} | {r['verdict']}")
cp = out["combined_policy"]
print("\nCOMBINED kept: disc n=%d edge=%+.4f | hold n=%d edge=%+.4f games=%d" % (
    cp["discovery_kept"]["n"], cp["discovery_kept"]["edge"],
    cp["holdout_kept"]["n"], cp["holdout_kept"]["edge"], cp["holdout_kept_games"]))

verdicts = {}
for r in out["new_rules"]:
    verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
print("NEW RULE VERDICTS:", verdicts)
print("PRIOR RULE VERDICTS:", {v: sum(1 for r in out["prior_rules"] if r["verdict"] == v)
                               for v in set(r["verdict"] for r in out["prior_rules"])})
