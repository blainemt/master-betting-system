#!/usr/bin/env python3
"""Holdout eval for 00_FBQ-GB200-011-R1 refill-5. Run AFTER freeze (scan_r1d.py).

Holdout = real_distinct_legs NHL, is_holdout==1, pregame (live != True): 2026-12-28/29.
Scored ONCE on the 8 frozen candidates. Verdict gates are PRE-SET here, before any
holdout row is read:

  CONFIRMED     : bh_q10 (main 67-variant family) AND folds_edge_pos >= 2
                  AND holdout n_tickets >= 10 AND holdout P0 >= discovery P0 - 0.05
  NOT CONFIRMED : (a) holdout leg-pool edge <= -0.03 with n_legs >= 8  OR
                  (b) folds_edge_pos <= 1 (folds_tested >= 2)
  INCONCLUSIVE  : otherwise (incl. all n_tickets < 10)

No tuning on holdout; no re-freeze.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1d_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
hold = legs[(legs.sport == "nhl") & (legs.is_holdout == 1) & (legs.live != True)].copy()
hold["date"] = hold["placed_date"].astype(str)
hold["game"] = hold["game_key"].astype(str)
hold["mp"] = hold["cal_p"].fillna(hold["model_p"])
hold["tie"] = hold["market_ticker"].astype(str)

frozen = json.load(open(WORK / "frozen_manifest_r1d.json"))


def dedup_sort(g, rank_col, ascending=False, tie_col="tie"):
    if tie_col is not None and tie_col in g.columns:
        return g.sort_values([rank_col, tie_col], ascending=[ascending, True]).drop_duplicates(
            subset=["game"], keep="first")
    return g.sort_values(rank_col, ascending=ascending).drop_duplicates(subset=["game"], keep="first")


def _finish(rows):
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def pool_for(c):
    pol = c["policy"]
    if pol == "lead_proximity":
        lo, hi = [float(x) for x in c["window"].strip("()[]").split(",")]
        m = hold["lead_h"].notna() & (hold["lead_h"] > lo) & (hold["lead_h"] <= hi)
        return hold[m & (hold["price"] >= c["floor"])]
    if pol == "away_gate":
        return hold[(hold["home_away"] == c["gate"]) & (hold["price"] >= c["floor"])]
    if pol == "band_away":
        return hold[(hold["price"] >= c["floor"]) & (hold["price"] <= c["ceiling"])
                    & (hold["home_away"] == "away")]
    if pol == "agreement_mag":
        return hold[(hold["price"] >= c["floor"]) & hold["mp"].notna()]
    return hold[hold["price"] >= c["floor"]]


def build_tickets(c, pool):
    pol, k = c["policy"], c.get("k")
    rows = []
    if pol in ("lead_proximity", "proximity_floor"):
        p = pool.copy()
        p["absdiff"] = (p["price"] - c["target"]).abs()
        for date, g in p.groupby("date"):
            g = g.sort_values(["absdiff", "price", "tie"], ascending=[True, False, True])
            g = g.drop_duplicates(subset=["game"], keep="first")
            if len(g) < k:
                continue
            t = g.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "adaptive_new":
        target = float(c["target"]); mode = c["mode"]
        for date, g in pool.groupby("date"):
            g2 = dedup_sort(g, "price", ascending=False)
            if len(g2) < 2:
                continue
            g2 = g2.head(10)
            prices = g2["price"].clip(0.01, 0.999).values
            hits = g2["hit"].values
            prods = np.cumprod(prices)
            if mode == "closest":
                ks = np.arange(2, len(g2) + 1)
                cand = prods[1:]
                j = int(np.argmin(np.abs(cand - target)))
                kstar = int(ks[j])
                rows.append({"date": date, "allhit": int(hits[:kstar].min()),
                             "prodp": float(cand[j]), "legs_used": kstar})
            else:
                chosen_k = None
                for kk in range(2, len(g2) + 1):
                    if prods[kk - 1] <= target:
                        chosen_k = kk
                        break
                if chosen_k is None:
                    continue
                rows.append({"date": date, "allhit": int(hits[:chosen_k].min()),
                             "prodp": float(prods[chosen_k - 1]), "legs_used": int(chosen_k)})
    elif pol == "dispersion_cap":
        w = float(c["w"])
        for date, g in pool.groupby("date"):
            g2 = dedup_sort(g, "price", ascending=False)
            if len(g2) < k:
                continue
            anchor = float(g2["price"].iloc[0])
            keep = g2[g2["price"] >= anchor - w]
            if len(keep) < k:
                continue
            t = keep.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "agreement_mag":
        p = pool.copy()
        p["absdiff"] = (p["mp"] - p["price"]).abs()
        for date, g in p.groupby("date"):
            g = g.sort_values(["absdiff", "price", "tie"], ascending=[True, False, True])
            g = g.drop_duplicates(subset=["game"], keep="first")
            if len(g) < k:
                continue
            t = g.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    else:  # away_gate, band_away
        for date, g in pool.groupby("date"):
            g2 = dedup_sort(g, "price", ascending=False)
            if len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    return _finish(rows)


def cluster_z(df):
    if len(df) == 0:
        return None, None
    g = df.groupby("game").apply(lambda x: float((x["hit"] - x["price"]).mean()), include_groups=False)
    n = len(g)
    if n < 2:
        return None, n
    mu = float(g.mean()); sd = float(g.std(ddof=1))
    if sd == 0:
        return (1.0 if mu <= 0 else 0.0), n
    z = mu / (sd / math.sqrt(n))
    return float(1 - norm.cdf(z)), n


out = []
for c in frozen:
    pool = pool_for(c)
    n_legs = int(len(pool))
    leg_hit = float(pool["hit"].mean()) if n_legs else None
    leg_price = float(pool["price"].mean()) if n_legs else None
    leg_edge = (leg_hit - leg_price) if n_legs else None
    p_cluster, n_games = cluster_z(pool)
    t = build_tickets(c, pool)
    tickets = [{"date": r["date"], "allhit": int(r["allhit"]), "prodp": round(float(r["prodp"]), 4),
                "payout": round(1.0 / float(r["prodp"]), 3), "legs": int(r["legs_used"])}
               for _, r in t.iterrows()]
    ht_n = len(t)
    ht_p0 = float(t["allhit"].mean()) if ht_n else None
    bh = bool(c.get("bh_q10", False))
    folds_pos = int(c.get("folds_edge_pos", 0))
    folds_tested = int(c.get("folds_tested", 0))
    disc_p0 = float(c["p_zero_miss"])
    reasons = []
    verdict = "INCONCLUSIVE"
    if folds_tested >= 2 and folds_pos <= 1:
        verdict = "NOT CONFIRMED"
        reasons.append(f"discovery fold instability ({folds_pos}/{folds_tested} edge+)")
    if n_legs >= 8 and leg_edge is not None and leg_edge <= -0.03:
        verdict = "NOT CONFIRMED"
        reasons.append(f"holdout leg edge {leg_edge:+.3f} on n={n_legs}")
    if verdict != "NOT CONFIRMED":
        if bh and folds_pos >= 2 and ht_n >= 10 and ht_p0 is not None and ht_p0 >= disc_p0 - 0.05:
            verdict = "CONFIRMED"
            reasons.append("BH + folds + holdout n>=10 + P0 within 0.05 of discovery")
        else:
            reasons.append(f"holdout tickets n={ht_n} (<10 gate)" if ht_n < 10
                           else "holdout P0 below discovery-0.05 or BH fail")
    out.append({
        "candidate_name": c["candidate_name"], "policy": c["policy"], "family": c["family"],
        "rule_params": {k: c.get(k) for k in ("window", "floor", "ceiling", "gate", "target",
                                              "w", "mode", "k")},
        "discovery": {"n": c["n_tickets"], "p0": disc_p0, "implied": c.get("mean_implied"),
                      "payout": c.get("median_payout"), "p_cons": c.get("p_cons"),
                      "q": c.get("q_bh"), "bh": bh, "folds_edge_pos": folds_pos,
                      "folds_tested": folds_tested},
        "holdout_legs": {"n": n_legs, "hit": round(leg_hit, 4) if leg_hit is not None else None,
                         "price": round(leg_price, 4) if leg_price is not None else None,
                         "edge": round(leg_edge, 4) if leg_edge is not None else None,
                         "games": n_games, "p_cluster": round(p_cluster, 5) if p_cluster is not None else None},
        "holdout_tickets": {"n": ht_n, "p0": round(ht_p0, 4) if ht_p0 is not None else None,
                            "detail": tickets},
        "verdict": verdict, "verdict_reasons": reasons,
    })

d8095 = hold[(hold.price >= 0.80) & (hold.price < 0.95)]
desc = {
    "holdout_pregame_legs": int(len(hold)),
    "holdout_dates": sorted(hold.date.unique()),
    "holdout_mtypes": {k: int(v) for k, v in hold.mtype.value_counts().items()},
    "holdout_80_95": {"n": int(len(d8095)), "hit": round(float(d8095.hit.mean()), 4),
                      "price": round(float(d8095.price.mean()), 4),
                      "edge": round(float(d8095.hit.mean() - d8095.price.mean()), 4)},
    "holdout_mp_present": int(hold["mp"].notna().sum()),
    "holdout_lead_h_median": float(hold["lead_h"].median()),
    "holdout_home_away": {k: int(v) for k, v in hold.home_away.value_counts(dropna=False).items()},
}

with open(WORK / "holdout_r1d_scores.json", "w") as f:
    json.dump({"candidates": out, "holdout_descriptive": desc}, f, indent=2, default=str)

for r in out:
    hl = r["holdout_legs"]; ht = r["holdout_tickets"]
    print(f"{r['candidate_name']:28s} {r['policy']:16s} disc {r['discovery']['n']:>2}/{r['discovery']['p0']:.3f}"
          f" holdLegs {hl['n']:>2}/{hl['hit']}/{hl['price']} edge {hl['edge']}"
          f" holdTix {ht['n']}/{ht['p0']} -> {r['verdict']} ({'; '.join(r['verdict_reasons'])})")
print(json.dumps(desc, indent=2, default=str))
