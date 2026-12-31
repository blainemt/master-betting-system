#!/usr/bin/env python3
"""Score the frozen r1b candidates once on NHL holdout + Kalshi-universe replication."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1b_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
nhl = legs[legs.sport == "nhl"].copy()
hold = nhl[(nhl.is_holdout == 1) & (nhl.live != True)].copy()
hold["date"] = hold["placed_date"].astype(str)
hold["game"] = hold["game_key"].astype(str)
hold["mp"] = hold["cal_p"].fillna(hold["model_p"])
hold["clean_mkt"] = ~hold["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
hold["rest3"] = hold["rest_days"] >= 3
hold["is_b2b"] = hold["b2b"] == True
hold["opp_b2b"] = hold["opp_b2b"] == True
hold["lead_gt3"] = hold["lead_h"] > 3
hold["tie"] = hold["market_ticker"].astype(str)

# Kalshi 85-95 secondary universe (NHL, multi-date, no holdout dates beyond 2026-12-26)
kdf = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
k = kdf[kdf.sport.str.upper() == "NHL"].copy()
k["date"] = k["date"].astype(str)
k["game"] = k["game"].astype(str)
k["price"] = k["ask"].astype(float)
k["hit"] = k["outcome_hit"].astype(int)
k["mtype"] = np.where(k.stat_family == "Total", "total",
             np.where(k.stat_family == "Spread", "spread",
             np.where(k.leg_type.str.startswith("player_yes"), "prop_goal", "prop_pts")))
k["clean_mkt"] = ~k["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
k["mp"] = np.nan
k["tie"] = k["kalshi_ticker"].astype(str)
k["lead_h"] = k["quote_minutes_before_start"].astype(float) / 60.0
k["rest3"] = False
k["is_b2b"] = False
k["opp_b2b"] = False
k["lead_gt3"] = k["lead_h"] > 3


def gate_mask(df, gate):
    if gate is None or (isinstance(gate, float) and math.isnan(gate)):
        return pd.Series(True, index=df.index)
    return {
        "rest3": df["rest3"],
        "is_b2b": df["is_b2b"],
        "opp_b2b": df["opp_b2b"],
        "clean_mkt": df["clean_mkt"],
        "lead_gt3": df["lead_gt3"],
    }[gate]


def apply_pool(df, cand):
    m = pd.Series(True, index=df.index)
    m &= gate_mask(df, cand.get("gate"))
    fl = cand.get("floor")
    if fl is not None and not (isinstance(fl, float) and math.isnan(fl)):
        m &= df["price"] >= float(fl)
    ce = cand.get("ceiling")
    if ce is not None and not (isinstance(ce, float) and math.isnan(ce)):
        m &= df["price"] <= float(ce)
    mf = cand.get("mf")
    if mf is not None and not (isinstance(mf, float) and math.isnan(mf)):
        m &= df["mp"] >= float(mf)
    ms = cand.get("market_set")
    if ms is not None and not (isinstance(ms, float) and math.isnan(ms)):
        ms = str(ms)
        if ms == "prop_goal":
            m &= df["mtype"] == "prop_goal"
        elif ms == "total":
            m &= df["mtype"] == "total"
    return df[m].copy()


def build_fixed(pool, k, dedup):
    rows = []
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price", "tie"], ascending=[False, True])
        if dedup == "game":
            g = g.drop_duplicates(subset=["game"], keep="first")
        elif dedup == "cap2":
            counts = {}
            keep = []
            for idx, r in g.iterrows():
                c = counts.get(r["game"], 0)
                if c < 2:
                    keep.append(idx)
                    counts[r["game"]] = c + 1
            g = g.loc[keep]
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))), "legs_used": len(t)})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_one_per_market(pool, k):
    rows = []
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(subset=["game"], keep="first")
        used, chosen = set(), []
        for _, r in g.iterrows():
            if r["mtype"] in used:
                continue
            used.add(r["mtype"]); chosen.append(r)
            if len(chosen) == k:
                break
        if len(chosen) < k:
            continue
        rows.append({"date": date, "allhit": int(min(int(c["hit"]) for c in chosen)),
                     "prodp": float(np.prod([float(np.clip(c["price"], 0.01, 0.999)) for c in chosen])),
                     "legs_used": len(chosen)})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_adaptive(pool, target, min_k=2, max_k=10):
    rows = []
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(subset=["game"], keep="first")
        if len(g) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g.head(max_k).iterrows():
            chosen.append(r); prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target:
            continue
        rows.append({"date": date, "allhit": int(min(int(c["hit"]) for c in chosen)),
                     "prodp": prodp, "legs_used": len(chosen)})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def leg_metrics(pool):
    n = len(pool)
    if n == 0:
        return {"n": 0, "hit": None, "price": None, "edge": None,
                "dates": 0, "games": 0, "cluster_p": None}
    r = pool["hit"].values.astype(float) - pool["price"].values.astype(float)
    gam = pool["game"].values
    s = pd.Series(r).groupby(gam).sum()
    G = len(s); N = n
    mean = float(r.mean())
    if G > 1:
        var = float((s.values ** 2).sum() / (N ** 2) * (G / (G - 1)))
        se = math.sqrt(max(var, 1e-12))
        cp = float(norm.sf(mean / se))
    else:
        cp = None
    return {"n": int(n), "hit": round(float(pool["hit"].mean()), 4),
            "price": round(float(pool["price"].mean()), 4),
            "edge": round(mean, 5), "dates": int(pool["date"].nunique()),
            "games": int(pool["game"].nunique()), "cluster_p": round(cp, 5) if cp is not None else None}


frozen = json.load(open(WORK / "frozen_manifest_r1b.json"))
out = []
for c in frozen:
    pol = c["policy"]
    hpool = apply_pool(hold, c)
    hm = leg_metrics(hpool)
    if pol == "feature_adaptive":
        t = build_adaptive(hpool, float(c["target"]))
    elif pol == "one_per_market":
        t = build_one_per_market(hpool, int(float(c["k"])))
    elif pol == "cap2_per_game":
        t = build_fixed(hpool, int(float(c["k"])), "cap2")
    else:
        t = build_fixed(hpool, int(float(c["k"])), "game")
    if len(t):
        tickets = {
            "n": int(len(t)), "hits": int(t["allhit"].sum()),
            "p0": round(float(t["allhit"].mean()), 4),
            "mean_implied": round(float(t["prodp"].mean()), 4),
            "median_payout": round(float(np.median(1.0 / t["prodp"])), 4),
            "dates": sorted(t["date"].unique().tolist()),
            "legs_per_ticket": round(float(t["legs_used"].mean()), 2),
        }
    else:
        tickets = {"n": 0, "hits": 0, "p0": None, "mean_implied": None,
                   "median_payout": None, "dates": [], "legs_per_ticket": None}
    # Kalshi-universe replication (only for rules not needing mp/rest/b2b)
    krep = None
    gv = c.get("gate")
    gate_ok = gv is None or (isinstance(gv, float) and math.isnan(gv)) or gv == "clean_mkt"
    mf_ok = c.get("mf") is None or (isinstance(c.get("mf"), float) and math.isnan(c.get("mf")))
    if mf_ok and gate_ok:
        try:
            kp = apply_pool(k, c)
            # restrict to discovery-era start (<= 2026-12-27) all are <= 2026-12-26
            km = leg_metrics(kp)
            if pol == "feature_adaptive":
                kt = build_adaptive(kp, float(c["target"]))
            elif pol == "one_per_market":
                kt = build_one_per_market(kp, int(float(c["k"])))
            elif pol == "cap2_per_game":
                kt = build_fixed(kp, int(float(c["k"])), "cap2")
            else:
                kt = build_fixed(kp, int(float(c["k"])), "game")
            krep = {"legs": km, "ticket_n": int(len(kt)),
                    "ticket_p0": round(float(kt["allhit"].mean()), 4) if len(kt) else None,
                    "ticket_implied": round(float(kt["prodp"].mean()), 4) if len(kt) else None,
                    "ticket_payout": round(float(np.median(1.0 / kt["prodp"])), 4) if len(kt) else None}
        except Exception as e:
            krep = {"error": str(e)}
    rec = {
        "candidate_name": c["candidate_name"], "policy": pol, "gate": c.get("gate"),
        "floor": c.get("floor"), "ceiling": c.get("ceiling"), "mf": c.get("mf"),
        "market_set": c.get("market_set"), "target": c.get("target"), "k": c.get("k"),
        "disc_n": c.get("n_tickets"), "disc_p0": c.get("p_zero_miss"),
        "disc_median_payout": c.get("median_payout"),
        "disc_folds_edge_pos": c.get("folds_edge_pos"),
        "disc_folds_tested": c.get("folds_tested"),
        "disc_min_fold_p0": c.get("min_fold_p0"),
        "disc_p_cons": c.get("p_cons"),
        "holdout_legs": hm, "holdout_tickets": tickets,
        "kalshi_replication": krep,
    }
    out.append(rec)

# descriptive feature-gate leg-level on holdout (all discovery gates)
gate_desc = {}
for gname in ["rest3", "is_b2b", "opp_b2b", "clean_mkt", "lead_gt3"]:
    pool = hold[gate_mask(hold, gname) & (hold.price >= 0.80)]
    gate_desc[gname] = leg_metrics(pool)
gate_desc["price>=0.80_all"] = leg_metrics(hold[hold.price >= 0.80])
gate_desc["price_0.82_0.90"] = leg_metrics(hold[(hold.price >= 0.82) & (hold.price <= 0.90)])
gate_desc["clean_mkt_0.80"] = leg_metrics(hold[(~hold.mtype.isin(["spread","team_total","prop_ast","moneyline"])) & (hold.price >= 0.80)])

with open(WORK / "holdout_r1b_scores.json", "w") as f:
    json.dump({"candidates": out, "gate_descriptive": gate_desc}, f, indent=2, default=str)

print("Holdout pregame legs:", len(hold), "dates:", sorted(hold.date.unique().tolist()))
print("gate descriptive:", json.dumps(gate_desc, indent=2))
for r in out:
    print("\n", r["candidate_name"], r["policy"], r["gate"], r["floor"], r["ceiling"], r["mf"], r["market_set"], r["target"], r["k"])
    print("  disc:", r["disc_n"], r["disc_p0"], r["disc_median_payout"], "p=", r["disc_p_cons"])
    print("  hold legs:", r["holdout_legs"])
    print("  hold tickets:", r["holdout_tickets"])
    if r["kalshi_replication"]:
        print("  kalshi:", r["kalshi_replication"])
