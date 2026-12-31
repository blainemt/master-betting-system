#!/usr/bin/env python3
"""00_FBQ-GB200-011-R1 refill-3 (new variants only). NHL C_frontier.

NEW families (not tested in GB200-011 / refill1 / refill2):
  A feature_floor_topk : feature-gated pools (rest>=3, b2b, opp_b2b, clean_mkt, lead>3)
                         x price floor x k, rank price, dedup game.
  B feature_adaptive   : feature-gated adaptive-payout (floor 0.85, target 0.80/0.6667).
  C market_specific    : prop_goal-only / total-only pools x floor x k.
  D cap2_per_game      : tolerate at most 2 legs per game (red-team between dedup and nodedup).
  E one_per_market     : force distinct market types per ticket.
  F twosided_band      : two-sided price windows (unlike prior one-sided wide bands).
  G agreement_clean    : price & mp agreement AND clean market set.

Discovery only here; holdout scored once in eval_holdout_r1b.py after freeze.
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1b_work")
WORK.mkdir(parents=True, exist_ok=True)
T0 = time.time()

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nhl") & (legs.is_holdout == 0)]
pg = real_disc[real_disc.live != True].copy()
pg["date"] = pg["placed_date"].astype(str)
pg["game"] = pg["game_key"].astype(str)
pg["mp"] = pg["cal_p"].fillna(pg["model_p"])
pg["price_rank"] = pg["price"].astype(float)
pg["tie"] = pg["market_ticker"].astype(str)
pg["clean_mkt"] = ~pg["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
pg["rest3"] = pg["rest_days"] >= 3
pg["is_b2b"] = pg["b2b"] == True
pg["opp_b2b_flag"] = pg["opp_b2b"] == True
pg["lead_gt3"] = pg["lead_h"] > 3


def fold_of(dt):
    return "F1" if dt < "2026-11-22" else ("F2" if dt < "2026-12-11" else "F3")


def wilson_lo(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def build_tickets(pool, k, dedup="game", cap_per_game=None):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price_rank", "tie"], ascending=[False, True])
        if dedup == "game":
            g = g.drop_duplicates(subset=["game"], keep="first")
        elif dedup == "cap":
            counts = {}
            keep = []
            for idx, r in g.iterrows():
                c = counts.get(r["game"], 0)
                if c < cap_per_game:
                    keep.append(idx)
                    counts[r["game"]] = c + 1
            g = g.loc[keep]
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({
            "date": date,
            "allhit": int(t["hit"].min()),
            "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
            "legs_used": int(len(t)),
        })
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_adaptive(pool, target, min_k=2, max_k=10):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price_rank", "tie"], ascending=[False, True]).drop_duplicates(subset=["game"], keep="first")
        if len(g) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target:
            continue
        rows.append({
            "date": date,
            "allhit": int(min(int(c["hit"]) for c in chosen)),
            "prodp": prodp,
            "legs_used": len(chosen),
        })
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_one_per_market(pool, k):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = g.sort_values(["price_rank", "tie"], ascending=[False, True]).drop_duplicates(subset=["game"], keep="first")
        used_m, chosen = set(), []
        for _, r in g.iterrows():
            m = r["mtype"]
            if m in used_m:
                continue
            used_m.add(m)
            chosen.append(r)
            if len(chosen) == k:
                break
        if len(chosen) < k:
            continue
        rows.append({
            "date": date,
            "allhit": int(min(int(c["hit"]) for c in chosen)),
            "prodp": float(np.prod([float(np.clip(c["price"], 0.01, 0.999)) for c in chosen])),
            "legs_used": len(chosen),
        })
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def fold_stats(t):
    out = {}
    if len(t) == 0:
        return out
    for f in sorted({fold_of(x) for x in t["date"]}):
        x = t[t["date"].map(fold_of) == f]
        if len(x) == 0:
            continue
        p0 = float(x["allhit"].mean())
        imp = float(x["prodp"].mean())
        out[f] = {"n": int(len(x)), "p0": round(p0, 4), "implied": round(imp, 4), "edge": round(p0 - imp, 4)}
    return out


def eval_variant(meta, t):
    row = dict(meta)
    n = len(t)
    row["n_tickets"] = int(n)
    row["n_dates"] = int(t["date"].nunique()) if n else 0
    row["mean_legs"] = round(float(t["legs_used"].mean()), 3) if n else None
    if n:
        hits = int(t["allhit"].sum())
        p0 = hits / n
        implied = float(t["prodp"].mean())
        med_payout = float(np.median(1.0 / t["prodp"].values))
        p_binom = float(binomtest(hits, n, implied, alternative="greater").pvalue)
        d = t["allhit"].values.astype(float) - t["prodp"].values
        if n >= 2:
            mu = float(d.mean()); sd = float(d.std(ddof=1)); se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({
            "hits": hits, "p_zero_miss": round(p0, 5),
            "wilson_lo": round(wilson_lo(hits, n), 5),
            "mean_implied": round(implied, 5),
            "median_payout": round(med_payout, 4),
            "ev_per_dollar": round(float((t["allhit"] / t["prodp"]).mean() - 1), 5),
            "edge": round(p0 - implied, 5),
            "p_binom": round(p_binom, 6),
            "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
            "p_cons": round(p_cons, 6),
        })
    else:
        row.update({
            "hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
            "median_payout": None, "ev_per_dollar": None, "edge": None,
            "p_binom": None, "p_t": None, "p_cons": 1.0,
        })
    f_std = fold_stats(t)
    row["folds_tested"] = len(f_std)
    row["folds_edge_pos"] = sum(1 for v in f_std.values() if v["edge"] > 0)
    row["min_fold_p0"] = min((v["p0"] for v in f_std.values()), default=None)
    row["fold_detail"] = f_std
    return row


gates = {
    "rest3": pg["rest3"],
    "is_b2b": pg["is_b2b"],
    "opp_b2b": pg["opp_b2b_flag"],
    "clean_mkt": pg["clean_mkt"],
    "lead_gt3": pg["lead_gt3"],
}
gate_specs = {
    "rest3": ([0.80, 0.85, 0.90], [2, 3, 4, 5, 6]),
    "opp_b2b": ([0.80, 0.85, 0.90], [2, 3, 4, 5, 6]),
    "is_b2b": ([0.80, 0.85, 0.90], [2, 3, 4, 5, 6]),
    "clean_mkt": ([0.80, 0.85, 0.88, 0.90], [2, 3, 4, 5, 6, 8]),
    "lead_gt3": ([0.80, 0.85, 0.90], [2, 3, 4, 5, 6, 8]),
}

rows = []
def add(meta, t):
    rows.append(eval_variant(meta, t))

# A feature_floor_topk
for gname, (floors, ks) in gate_specs.items():
    mask = gates[gname]
    for fl in floors:
        pool = pg[mask & (pg.price >= fl)]
        for k in ks:
            add(dict(policy="feature_floor_topk", gate=gname, floor=fl, mf=None,
                     market_set=None, target=None, k=k, dedup="game"),
                build_tickets(pool, k, dedup="game"))

# B feature_adaptive
for gname in ["rest3", "opp_b2b", "clean_mkt", "lead_gt3", "is_b2b"]:
    mask = gates[gname]
    for fl in [0.85]:
        pool = pg[mask & (pg.price >= fl)]
        for target in [0.80, 0.6667]:
            add(dict(policy="feature_adaptive", gate=gname, floor=fl, mf=None,
                     market_set=None, target=target, k=None, dedup="game"),
                build_adaptive(pool, target))

# C market_specific
for ms_name, ms in {"prop_goal": ["prop_goal"], "total": ["total"]}.items():
    for fl in [0.85, 0.90]:
        pool = pg[(pg.price >= fl) & (pg.mtype.isin(ms))]
        for k in [2, 3, 4]:
            add(dict(policy="market_specific", gate=None, floor=fl, mf=None,
                     market_set=ms_name, target=None, k=k, dedup="game"),
                build_tickets(pool, k, dedup="game"))

# D cap2_per_game
for fl in [0.80, 0.85, 0.90]:
    pool = pg[pg.price >= fl]
    for k in [3, 4, 5, 6, 8]:
        add(dict(policy="cap2_per_game", gate=None, floor=fl, mf=None,
                 market_set=None, target=None, k=k, dedup="cap2"),
            build_tickets(pool, k, dedup="cap", cap_per_game=2))

# E one_per_market
for fl in [0.80, 0.85, 0.90]:
    pool = pg[pg.price >= fl]
    for k in [2, 3, 4, 5]:
        add(dict(policy="one_per_market", gate=None, floor=fl, mf=None,
                 market_set=None, target=None, k=k, dedup="game"),
            build_one_per_market(pool, k))

# F twosided_band
for lo, hi in [(0.80, 0.92), (0.85, 0.93), (0.82, 0.90)]:
    pool = pg[(pg.price >= lo) & (pg.price <= hi)]
    for k in [2, 3, 4, 5]:
        add(dict(policy="twosided_band", gate=None, floor=lo, ceiling=hi, mf=None,
                 market_set=None, target=None, k=k, dedup="game"),
            build_tickets(pool, k, dedup="game"))

# G agreement_clean (price & mp agreement AND clean market set)
for pf in [0.80, 0.85]:
    for mf in [0.85, 0.90]:
        pool = pg[(pg.price >= pf) & (pg.mp >= mf) & pg.clean_mkt]
        for k in [3, 4, 5]:
            add(dict(policy="agreement_clean", gate="clean_mkt", floor=pf, mf=mf,
                     market_set=None, target=None, k=k, dedup="game"),
                build_tickets(pool, k, dedup="game"))

L = pd.DataFrame(rows)
pvals = L["p_cons"].fillna(1.0).values
N = len(L)
order = np.argsort(pvals)
ranked = pvals[order]
qvals = np.minimum.accumulate((ranked * N / np.arange(1, N + 1))[::-1])[::-1]
qvals = np.minimum(qvals, 1.0)
q_out = np.empty(N)
q_out[order] = qvals
passed = ranked <= 0.10 * np.arange(1, N + 1) / N
kpass = int(np.max(np.where(passed)[0]) + 1) if passed.any() else 0
bh_pass = np.zeros(N, dtype=bool)
if kpass:
    bh_pass[order[:kpass]] = True
alpha_bonf = 0.10 / max(N, 1)
bonf = pvals <= alpha_bonf
cum_family = 270 + 100 + 165 + N
alpha_cum = 0.10 / cum_family
for col, arr in (("q_bh_edge", q_out), ("bh_q10_edge", bh_pass), ("bonf_edge", bonf)):
    L[col] = arr
for i, r in enumerate(rows):
    r["q_bh_edge"] = float(q_out[i])
    r["bh_q10_edge"] = bool(bh_pass[i])
    r["bonf_edge"] = bool(bonf[i])
    r["alpha_bonf"] = alpha_bonf
    r["cum_family"] = cum_family
    r["alpha_cum_bonf"] = alpha_cum

with open(WORK / "r1b_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec) + "\n")
L.to_csv(WORK / "r1b_frontier.csv", index=False)

# select frozen candidates purely on discovery
valid = L[(L.n_tickets >= 10) & (L.folds_tested >= 2) & L.median_payout.notna()].copy()
def pick(df, title):
    if len(df) == 0:
        return None
    d = df.sort_values(["p_zero_miss", "median_payout", "n_tickets"], ascending=[False, False, False])
    r = d.iloc[0].to_dict()
    r["candidate_name"] = title
    return r

frozen = []
for title, cond in [
    ("best_p0_payout_ge_1.25", valid.median_payout >= 1.25),
    ("best_p0_payout_ge_1.50", valid.median_payout >= 1.50),
    ("best_p0_payout_ge_2.00", valid.median_payout >= 2.00),
    ("best_p0_clean_mkt", (valid.policy == "feature_floor_topk") & (valid.gate == "clean_mkt") & (valid.median_payout >= 1.25)),
    ("best_p0_opp_b2b", (valid.policy == "feature_floor_topk") & (valid.gate == "opp_b2b") & (valid.median_payout >= 1.25)),
    ("best_p0_rest3", (valid.policy == "feature_floor_topk") & (valid.gate == "rest3") & (valid.median_payout >= 1.25)),
]:
    c = pick(valid[cond], title)
    if c is not None:
        frozen.append(c)

# also best of each novel family at >=1.25
for pol in ["feature_floor_topk", "feature_adaptive", "market_specific", "cap2_per_game",
            "one_per_market", "twosided_band", "agreement_clean"]:
    c = pick(valid[(valid.policy == pol) & (valid.median_payout >= 1.25)], f"best_{pol}_ge_1.25")
    if c is not None:
        frozen.append(c)

# dedupe by policy/gate/floor/ceiling/mf/market_set/target/k/dedup
seen = set()
uniq = []
for c in frozen:
    key = (c["policy"], c.get("gate"), c.get("floor"), c.get("ceiling"), c.get("mf"),
           c.get("market_set"), c.get("target"), c.get("k"), c.get("dedup"))
    if key not in seen:
        seen.add(key)
        uniq.append(c)

# strip fold detail to keep manifest compact but keep summary
manifest = []
for c in uniq:
    m = {k: (v if k != "fold_detail" else v) for k, v in c.items() if k not in (
        "q_bh_edge", "bh_q10_edge", "bonf_edge", "alpha_bonf", "cum_family", "alpha_cum_bonf")}
    manifest.append(m)
with open(WORK / "frozen_manifest_r1b.json", "w") as f:
    json.dump(manifest, f, indent=2, default=str)

summary = {
    "n_variants": int(N),
    "n_nonempty": int((L.n_tickets > 0).sum()),
    "discovery_legs": int(len(pg)),
    "discovery_dates": int(pg.date.nunique()),
    "discovery_games": int(pg.game.nunique()),
    "bh_pass": int(bh_pass.sum()),
    "bonf_pass": int(bonf.sum()),
    "alpha_bonf": alpha_bonf,
    "cum_family": cum_family,
    "best_by_policy": {},
    "frozen_count": len(manifest),
    "runtime_s": round(time.time() - T0, 2),
}
for pol, g in L.groupby("policy"):
    gv = g[(g.n_tickets >= 10) & g.median_payout.notna()]
    if len(gv):
        b = gv.sort_values(["p_zero_miss", "median_payout"], ascending=[False, False]).iloc[0]
        summary["best_by_policy"][pol] = {
            "gate": b.get("gate"), "floor": b.get("floor"), "ceiling": b.get("ceiling"),
            "mf": b.get("mf"), "market_set": b.get("market_set"), "target": b.get("target"),
            "k": b.get("k"), "n": int(b.n_tickets), "p0": float(b.p_zero_miss),
            "payout": float(b.median_payout), "p_cons": float(b.p_cons),
        }
with open(WORK / "r1b_summary.json", "w") as f:
    json.dump(summary, f, indent=2, default=str)
print(json.dumps({k: v for k, v in summary.items() if k != "best_by_policy"}, indent=2))
for pol, v in summary["best_by_policy"].items():
    print(pol, v)
