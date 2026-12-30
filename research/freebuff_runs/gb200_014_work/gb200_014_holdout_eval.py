#!/usr/bin/env python3
"""GB200-014 NHL F_submarkets: score frozen discovery rules ONCE on holdout.

Reads frozen_rules.json (created by discovery only) and real_distinct_legs.parquet
holdout rows (is_holdout==1: placed/dated 2026-12-28 and 2026-12-29).
No rule is changed here; holdout is read once and only reported.
"""
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
INP = BASE / "inputs"
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_work")


ICC_DISC = 0.049619


def score_stats(p_i, h_i, codes, icc, min_clusters=2):
    p_i = np.asarray(p_i, dtype=float)
    h_i = np.asarray(h_i, dtype=float)
    codes = np.asarray(codes)
    n = len(p_i)
    if n == 0:
        return np.nan, np.nan, np.nan, 0
    G = len(np.unique(codes))
    mean = float(np.mean(h_i - p_i))
    T = float(np.sum(h_i - p_i))
    v = p_i * (1.0 - p_i)
    sum_v_g = np.bincount(codes, weights=v)
    sum_sqrt_g = np.bincount(codes, weights=np.sqrt(np.maximum(v, 0.0)))
    V = float(np.sum(sum_v_g) + icc * np.sum(sum_sqrt_g ** 2 - sum_v_g))
    if V <= 0 or G < min_clusters:
        return mean, np.nan, np.nan, G
    se = math.sqrt(V) / n
    z = T / math.sqrt(V)
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return mean, float(se), float(p), int(G)


def stats(sub):
    n = len(sub)
    if n == 0:
        return {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None, "games": 0,
                "cluster_se": None, "p_two_sided": None}
    hits = int(sub.hit.sum())
    hit = hits / n
    price = float(sub.price.mean())
    edge = hit - price
    codes = pd.factorize(sub.game_key.astype(str))[0]
    mean, se, p, G = score_stats(sub.price.values, sub.hit.values, codes, ICC_DISC)
    return {
        "n": n, "hits": hits, "hit": round(float(hit), 6), "price": round(float(price), 6),
        "edge": round(float(edge), 6), "games": int(G),
        "cluster_se": round(float(se), 6) if np.isfinite(se) else None,
        "p_two_sided": float(p) if np.isfinite(p) else None,
    }


def build_holdout_features(h):
    h = h.copy()
    h["mp"] = h["cal_p"].fillna(h["model_p"])
    h["gap"] = h["mp"] - h["price"]
    h["price_b"] = pd.cut(h["price"], [0.7999, 0.83, 0.86, 0.89, 0.92, 0.9501],
                          labels=["0.80-0.83", "0.83-0.86", "0.86-0.89", "0.89-0.92", "0.92-0.95"]).astype(str)
    h["lead_b"] = pd.cut(h["lead_h"], [-1e9, 0, 1, 3, 8, 1e9],
                         labels=["live", "0-1h", "1-3h", "3-8h", "8h+"]).astype(str)
    h["rest_b"] = h["rest_days"].map(lambda x: "unk" if pd.isna(x) else ("b2b" if x <= 1 else ("2d" if x == 2 else "3d+")))
    h["b2b_s"] = h["b2b"].map(lambda x: "unk" if x is None or (isinstance(x, float) and math.isnan(x)) else ("b2b" if bool(x) else "not_b2b"))
    h["opp_b2b_s"] = h["opp_b2b"].map(lambda x: "unk" if x is None or (isinstance(x, float) and math.isnan(x)) else ("opp_b2b" if bool(x) else "opp_rested"))
    h["ha"] = h["home_away"].fillna("unk")
    suffix = h["market_ticker"].str.extract(r"-([^-]+)$")[0]
    h["suffix"] = suffix
    h["prop_line"] = h.apply(
        lambda r: (str(int(r["suffix"])) if str(r["suffix"]).isdigit() and int(r["suffix"]) <= 2
                   else ("3+" if str(r["suffix"]).isdigit() else "na"))
        if str(r["mtype"]).startswith("prop_") else "na", axis=1)
    h["obscure"] = np.where(h["mtype"].isin(["prop_ast", "prop_goal", "team_total", "spread", "moneyline"]),
                            "obscure", "main")
    h["gap_b"] = pd.cut(h["gap"], [-1e9, -0.05, 0.0, 0.05, 1e9],
                        labels=["<-0.05", "-0.05..0", "0..0.05", "0.05+"]).astype(str)
    h.loc[h["mp"].isna(), "gap_b"] = "no_model"
    return h


def mask_from_conditions(df, cond):
    mask = pd.Series(True, index=df.index)
    for k, v in cond.items():
        if k not in df.columns:
            return pd.Series(False, index=df.index)
        mask &= df[k].astype(str).values == str(v)
    return mask


d = pd.read_parquet(INP / "real_distinct_legs.parquet")
h = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price <= 0.95) & (d.is_holdout == 1)].copy()
h = build_holdout_features(h)
frozen = json.loads((WORK / "frozen_rules.json").read_text())

base_stats = stats(h)
base_stats.update({"games": int(h.game_key.nunique()), "dates": sorted(h.placed_date.unique().tolist())})

out_rows = []
for fr in frozen:
    cond = fr["conditions"]
    if fr["universe"] != "real_distinct_discovery":
        # no holdout rows exist in the Kalshi-universe or historical-sample universes
        row = {
            **fr,
            "hold_n": 0, "hold_hits": 0, "hold_hit": None, "hold_price": None,
            "hold_edge": None, "hold_games": 0, "hold_cluster_se": None, "hold_p": None,
            "verdict": "INCONCLUSIVE",
            "verdict_note": "no holdout rows in this source universe (does not cover 2026-12-28/29)",
        }
        out_rows.append(row)
        continue
    mask = mask_from_conditions(h, cond)
    hs = stats(h[mask])
    # verdict rules, fixed before holdout read:
    disc_bh = bool(fr["bh_global"] or fr["bh_universe"])
    disc_fold = bool(fr["fold_stable"])
    same_sign = (hs["edge"] is not None and np.sign(hs["edge"]) == np.sign(fr["disc_edge"]) and hs["edge"] != 0)
    if hs["n"] == 0 or hs["games"] == 0:
        verdict = "INCONCLUSIVE"
        note = "no holdout rows"
    elif hs["n"] < 10 or hs["games"] < 5:
        verdict = "INCONCLUSIVE"
        note = f"holdout underpowered (n={hs['n']}, games={hs['games']}; require n>=10, games>=5)"
    elif (not disc_bh) or (not disc_fold):
        verdict = "NOT CONFIRMED"
        note = "discovery not BH/Bonferroni-significant or not fold-stable"
    elif not same_sign:
        verdict = "NOT CONFIRMED"
        note = "holdout edge sign does not replicate discovery"
    elif hs["p_two_sided"] is not None and hs["p_two_sided"] > 0.10:
        verdict = "INCONCLUSIVE"
        note = f"holdout same sign but not significant (p={hs['p_two_sided']:.3f})"
    else:
        verdict = "CONFIRMED"
        note = "discovery BH/Bonferroni+fold-stable and holdout same-sign with p<=0.10"
    row = {
        **fr,
        "hold_n": hs["n"], "hold_hits": hs["hits"], "hold_hit": hs["hit"], "hold_price": hs["price"],
        "hold_edge": hs["edge"], "hold_games": hs["games"], "hold_cluster_se": hs["cluster_se"],
        "hold_p": hs["p_two_sided"],
        "verdict": verdict, "verdict_note": note,
    }
    out_rows.append(row)

# Frozen combined policies (defined from discovery-only selected avoid rules)
def freeze_policy_stats(name, flag_fn):
    mask = flag_fn(h)
    res = {
        "name": name,
        "hold_all": base_stats,
        "hold_kept": stats(h[~mask]),
        "hold_dropped": stats(h[mask]),
    }
    return res

# policy 1: drop rows matching any real_distinct frozen rule that is BH(global/universe)+fold-stable and AVOID
avoid_conds_selected = [fr["conditions"] for fr in frozen
                        if fr["universe"] == "real_distinct_discovery"
                        and fr["direction"] == "AVOID" and (fr["bh_global"] or fr["bh_universe"])
                        and fr["fold_stable"]]
# policy 2: drop rows matching prespec avoid cells (discovery edge negative)
avoid_conds_prespec = [fr["conditions"] for fr in frozen
                       if fr["universe"] == "real_distinct_discovery"
                       and fr["direction"] == "AVOID" and fr["tag"].startswith("prespec")]

def flag_by_conds(conds_list):
    def f(df):
        flag = pd.Series(False, index=df.index)
        for cond in conds_list:
            flag |= mask_from_conditions(df, cond)
        return flag
    return f

policies = []
if avoid_conds_selected:
    policies.append(freeze_policy_stats("frozen_selected_avoid_policy", flag_by_conds(avoid_conds_selected)))
if avoid_conds_prespec:
    policies.append(freeze_policy_stats("prespec_avoid_policy", flag_by_conds(avoid_conds_prespec)))

res = {
    "holdout_universe": {
        "sport": "nhl", "price_band": "[0.80, 0.95]", "is_holdout": 1,
        "dates": sorted(h.placed_date.unique().tolist()), "n": int(len(h)),
        "games": int(h.game_key.nunique()), "baseline": base_stats,
    },
    "frozen_rule_count": len(frozen),
    "rules": out_rows,
    "policies": policies,
}
(WORK / "holdout_eval.json").write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({"holdout_baseline": base_stats, "verdict_counts": pd.Series([r["verdict"] for r in out_rows]).value_counts().to_dict(),
                  "policies": policies}, indent=1, default=str))
for r in out_rows:
    hh = "—" if r["hold_hit"] is None else f"{r['hold_hit']:.3f}/{r['hold_price']:.3f}"
    print(f"{r['verdict']:14s} | {r['universe']:24s} | {r['rule'][:52]:52s} | "
          f"disc {r['disc_n']:4d} {r['disc_hit']:.3f}/{r['disc_price']:.3f} | "
          f"hold {r['hold_n']:3d} {hh}")
