#!/usr/bin/env python3
"""GB200-027 C_frontier (NFL only): legs-vs-payout frontier.

Research only. Reads derived research extracts read-only. No DB writes, no bets,
no orders, no git operations.

Universes:
  U1 real_distinct_legs.parquet, sport==nfl, is_holdout==0 (discovery);
     is_holdout==1 scored once on frozen shapes (2026-12-28, 1 game).
  U2 kalshi_legs_85_95.csv.gz, sport==NFL (real Kalshi asks 0.85-0.95,
     2026-09-27..2026-12-26, no holdout rows).

Frontier model (per-leg floor f, leg count K):
  p(f) = discovery hit rate of legs with price/ask >= f
  mu(f) = mean price/ask of those legs
  P_zero_indep = p(f)^K            (independence approximation)
  payout_floor = (1/f)^K           (max gross multiple when legs priced at floor)
  payout_mean = (1/mu(f))^K        (gross multiple at observed mean price)
  break_even_prob = payout^-1
  gross EV multiple at floor / mean price = payout_floor*P_zero - 1 / payout_mean*P_zero - 1
No fees, no ROI/EDGE claim. Real Kalshi prices only (no synthetic asks).

Multiple-testing ledger: every floor test, frontier cell, and red-team rule is
logged and gets one-sided game-cluster bootstrap p (H0: leg edge <= 0), then BH
q=0.10 and Bonferroni 0.05 across the full ledger.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
INP = ROOT / "research/gb200_zero_miss/inputs"
WORK = ROOT / "research/freebuff_runs/gb200_027_nfl_c_frontier_work"
WORK.mkdir(parents=True, exist_ok=True)

SEED = 20261230
B = 10000
FLOORS_U1 = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97]
FLOORS_U2 = [0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95]
K_GRID = list(range(1, 21))
PAYOUT_TARGETS = [1.5, 2.0, 3.0, 5.0, 10.0]

FOLDS_U1 = [
    ("2026-10-29", "2026-11-15"),
    ("2026-11-21", "2026-12-17"),
    ("2026-12-21", "2026-12-27"),
]
FOLDS_U2 = [
    ("2026-09-27", "2026-10-25"),
    ("2026-10-26", "2026-11-22"),
    ("2026-11-23", "2026-12-26"),
]

rng = np.random.default_rng(SEED)


def wilson(hits: int, n: int, z: float = 1.6448536):
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def cluster_boot(df, hit_col, price_col, cluster_col, n_boot=B):
    """Return (p_boot, edge_boot) resampling clusters with replacement."""
    g = (
        df.groupby(cluster_col, dropna=False)
        .agg(nn=(hit_col, "size"), h=(hit_col, "sum"), pr=(price_col, "sum"))
        .to_numpy(dtype=float)
    )
    if len(g) == 0:
        return np.array([]), np.array([])
    idx = rng.integers(0, len(g), size=(n_boot, len(g)))
    bn = g[:, 0][idx].sum(axis=1)
    bh = g[:, 1][idx].sum(axis=1)
    bp = g[:, 2][idx].sum(axis=1)
    pb = bh / bn
    eb = pb - bp / bn
    return pb, eb


def pval_from(boot, threshold, upper_tail=True):
    """One-sided bootstrap p. If upper_tail: P(boot <= threshold) (H0 <=)."""
    if len(boot) == 0:
        return float("nan")
    if upper_tail:
        return float((np.sum(boot <= threshold) + 1) / (len(boot) + 1))
    return float((np.sum(boot >= threshold) + 1) / (len(boot) + 1))


def fold_table(df, mask, date_col, folds):
    rows = []
    for lo, hi in folds:
        d = pd.to_datetime(df[date_col])
        m = mask & (d >= pd.Timestamp(lo)) & (d <= pd.Timestamp(hi))
        z = df[m]
        n = int(len(z))
        if n == 0:
            rows.append(dict(n=0, hits=0, hit=None, price=None, edge=None, games=0, dates=0))
        else:
            hit = float(z["hit"].mean())
            price = float(z["price"].mean())
            rows.append(
                dict(
                    n=n,
                    hits=int(z["hit"].sum()),
                    hit=hit,
                    price=price,
                    edge=hit - price,
                    games=int(z["game_key"].nunique()),
                    dates=int(z[date_col].nunique()),
                )
            )
    tested = [r for r in rows if r["n"] >= 10]
    pos = [r for r in tested if r["edge"] > 0]
    return rows, len(tested), len(pos)


def fold_summary(df, mask, date_col, folds):
    rows, tested, pos = fold_table(df, mask, date_col, folds)
    out = {}
    for i, r in enumerate(rows, 1):
        for k, v in r.items():
            out[f"fold{i}_{k}"] = v
    out["folds_tested"] = tested
    out["folds_same_sign"] = pos
    edges = [r["edge"] for r in rows if r["n"] > 0 and r["edge"] is not None]
    out["min_fold_edge"] = min(edges) if edges else None
    out["max_fold_edge"] = max(edges) if edges else None
    return out


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full_like(p, np.nan, dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return q
    vals = p[ok]
    order = np.argsort(vals)
    ranked = vals[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.minimum(q_sorted, 1.0)
    qq = np.empty_like(vals)
    qq[order] = q_sorted
    q[ok] = qq
    return q


# ---------------------------------------------------------------------------
# Load and define universes (NFL only)
# ---------------------------------------------------------------------------
raw = pd.read_parquet(INP / "real_distinct_legs.parquet")
u1_all = raw[raw["sport"].astype(str).str.lower() == "nfl"].copy()
u1_all["placed_date"] = u1_all["placed_date"].astype(str)
u1_disc = u1_all[u1_all["is_holdout"] == 0].copy()
u1_hold = u1_all[u1_all["is_holdout"] == 1].copy()

kol = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
u2 = kol[kol["sport"].astype(str).str.upper() == "NFL"].copy()
u2 = u2.rename(columns={"outcome_hit": "hit", "ask": "price"})
u2["date"] = u2["date"].astype(str)
# game cluster: use game string (already includes date in NFL naming, keep both)
u2["game_key"] = u2["game"].astype(str) + "|" + u2["date"]

print(
    f"U1 disc={len(u1_disc)} legs, {u1_disc['placed_date'].nunique()} dates, "
    f"{u1_disc['game_key'].nunique()} games; holdout={len(u1_hold)} legs, "
    f"{u1_hold['placed_date'].nunique()} dates, {u1_hold['game_key'].nunique()} games"
)
print(
    f"U2={len(u2)} legs, {u2['date'].nunique()} dates, {u2['game_key'].nunique()} games"
)

ledger = []

# ---------------------------------------------------------------------------
# Floor summaries + floor tests (U1, U2)
# ---------------------------------------------------------------------------
floor_rows = {}
for uni, df, floors, date_col, folds, cluster_col in [
    ("U1", u1_disc, FLOORS_U1, "placed_date", FOLDS_U1, "game_key"),
    ("U2", u2, FLOORS_U2, "date", FOLDS_U2, "game_key"),
]:
    for f in floors:
        mask = df["price"] >= f
        z = df[mask]
        price_col = "price"
        n = int(len(z))
        hits = int(z["hit"].sum())
        hit = float(z["hit"].mean()) if n else None
        price = float(z[price_col].mean()) if n else None
        edge = (hit - price) if n else None
        wlo, whi = wilson(hits, n)
        pb, eb = cluster_boot(z, "hit", price_col, cluster_col)
        p_edge_game = pval_from(eb, 0.0, True)
        p_floor_game = pval_from(pb, f, True)
        # date-cluster p
        _, ebd = cluster_boot(z, "hit", price_col, date_col)
        p_edge_date = pval_from(ebd, 0.0, True)
        fs = fold_summary(df, mask, date_col, folds)
        row = dict(
            universe=uni,
            floor=f,
            n=n,
            hits=hits,
            hit=hit,
            price=price,
            edge=edge,
            wilson_lo=wlo,
            wilson_hi=whi,
            p_edge_game=p_edge_game,
            p_edge_date=p_edge_date,
            p_floor_game=p_floor_game,
            n_games=int(z["game_key"].nunique()),
            n_dates=int(z[date_col].nunique()),
        )
        row.update(fs)
        floor_rows[(uni, f)] = row
        ledger.append(
            dict(
                kind="floor_test",
                universe=uni,
                sport="NFL",
                rule=f"floor>={f:.2f}",
                floor=f,
                K=None,
                n=n,
                hits=hits,
                hit=hit,
                price=price,
                edge=edge,
                P_zero=None,
                payout_floor=None,
                payout_mean=None,
                p_value=p_edge_game,
                p_edge_date=p_edge_date,
                p_floor_game=p_floor_game,
                folds_tested=fs["folds_tested"],
                folds_same_sign=fs["folds_same_sign"],
                min_fold_edge=fs["min_fold_edge"],
                n_games=int(z["game_key"].nunique()),
                n_dates=int(z[date_col].nunique()),
            )
        )

pd.DataFrame([floor_rows[k] for k in sorted(floor_rows, key=lambda x: (x[0], x[1]))]).to_csv(
    WORK / "floor_summary_u1_u2.csv", index=False
)

# ---------------------------------------------------------------------------
# Frontier cells: floor x K (independence approximation)
# ---------------------------------------------------------------------------
frontier_rows = []
for uni, df, floors, date_col, folds, cluster_col in [
    ("U1", u1_disc, FLOORS_U1, "placed_date", FOLDS_U1, "game_key"),
    ("U2", u2, FLOORS_U2, "date", FOLDS_U2, "game_key"),
]:
    price_col = "price"
    for f in floors:
        fr = floor_rows[(uni, f)]
        z = df[df[price_col] >= f]
        pb, eb = cluster_boot(z, "hit", price_col, cluster_col)
        p = fr["hit"]
        mu = fr["price"]
        for K in K_GRID:
            p_zero = p**K
            pz_boot = pb**K
            pz_lo = float(np.quantile(pz_boot, 0.05)) if len(pz_boot) else None
            pz_hi = float(np.quantile(pz_boot, 0.95)) if len(pz_boot) else None
            payout_floor = (1.0 / f) ** K
            payout_mean = (1.0 / mu) ** K
            be_floor = f**K
            be_mean = mu**K
            gross_ev_floor = payout_floor * p_zero - 1.0
            gross_ev_mean = payout_mean * p_zero - 1.0
            row = dict(
                universe=uni,
                floor=f,
                K=K,
                n_legs=fr["n"],
                hits=fr["hits"],
                hit=p,
                price=mu,
                P_zero_indep=p_zero,
                P_zero_lo90=pz_lo,
                P_zero_hi90=pz_hi,
                payout_floor=payout_floor,
                payout_mean=payout_mean,
                break_even_prob_floor=be_floor,
                break_even_prob_mean=be_mean,
                gross_ev_multiple_floor=gross_ev_floor,
                gross_ev_multiple_mean=gross_ev_mean,
                edge_pp_floor=(p_zero - be_floor) * 100.0,
                edge_pp_mean=(p_zero - be_mean) * 100.0,
                p_value=fr["p_edge_game"],
                q_bh=None,
                folds_tested=fr["folds_tested"],
                folds_same_sign=fr["folds_same_sign"],
            )
            frontier_rows.append(row)
            ledger.append(
                dict(
                    kind="frontier_cell",
                    universe=uni,
                    sport="NFL",
                    rule=f"floor>={f:.2f} & K={K}",
                    floor=f,
                    K=K,
                    n=fr["n"],
                    hits=fr["hits"],
                    hit=fr["hit"],
                    price=fr["price"],
                    edge=fr["edge"],
                    P_zero=p_zero,
                    payout_floor=payout_floor,
                    payout_mean=payout_mean,
                    p_value=fr["p_edge_game"],
                    p_edge_date=fr["p_edge_date"],
                    p_floor_game=fr["p_floor_game"],
                    folds_tested=fr["folds_tested"],
                    folds_same_sign=fr["folds_same_sign"],
                    min_fold_edge=fr["min_fold_edge"],
                    n_games=fr["n_games"],
                    n_dates=fr["n_dates"],
                )
            )

frontier_df = pd.DataFrame(frontier_rows)
frontier_df[frontier_df.universe == "U1"].to_csv(WORK / "frontier_u1_discovery.csv", index=False)
frontier_df[frontier_df.universe == "U2"].to_csv(WORK / "frontier_u2_replication.csv", index=False)

# ---------------------------------------------------------------------------
# Red-team / new combination rules (floor x prior-lane filters), U1 only
# ---------------------------------------------------------------------------
def rule_masks(df):
    recyds_no = (df["mtype"] == "prop_recyds") & (df["side"] == "no")
    return {
        "floor>=0.90 & side=no": (df["price"] >= 0.90) & (df["side"] == "no"),
        "floor>=0.94 & side=no": (df["price"] >= 0.94) & (df["side"] == "no"),
        "floor>=0.95 & side=no": (df["price"] >= 0.95) & (df["side"] == "no"),
        "floor>=0.94 & prot=False": (df["price"] >= 0.94) & (df["prot"] == False),  # noqa: E712
        "floor>=0.95 & prot=False": (df["price"] >= 0.95) & (df["prot"] == False),  # noqa: E712
        "floor>=0.88 & prop_recyds_no": (df["price"] >= 0.88) & recyds_no,
        "floor>=0.90 & prop_recyds_no": (df["price"] >= 0.90) & recyds_no,
        "floor>=0.95 & prop_recyds_no": (df["price"] >= 0.95) & recyds_no,
        "floor>=0.90 & not_prop_recyds_no": (df["price"] >= 0.90) & ~recyds_no,
        "floor>=0.95 & not_prop_recyds_no": (df["price"] >= 0.95) & ~recyds_no,
        "floor>=0.94 & model_p_available": (df["price"] >= 0.94) & df["model_p"].notna(),
        "floor>=0.94 & live=False": (df["price"] >= 0.94) & (df["live"] == False),  # noqa: E712
    }


rt_masks_disc = rule_masks(u1_disc)
rt_masks_hold = rule_masks(u1_hold)
redteam_rows = []
for rule, mask in rt_masks_disc.items():
    z = u1_disc[mask]
    n = int(len(z))
    hits = int(z["hit"].sum())
    hit = float(z["hit"].mean()) if n else None
    price = float(z["price"].mean()) if n else None
    edge = (hit - price) if n else None
    pb, eb = cluster_boot(z, "hit", "price", "game_key")
    p_edge_game = pval_from(eb, 0.0, True)
    _, ebd = cluster_boot(z, "hit", "price", "placed_date")
    p_edge_date = pval_from(ebd, 0.0, True)
    fs = fold_summary(u1_disc, mask, "placed_date", FOLDS_U1)
    hz = u1_hold[rt_masks_hold[rule]]
    hn = int(len(hz))
    hhit = float(hz["hit"].mean()) if hn else None
    hprice = float(hz["price"].mean()) if hn else None
    hedge = (hhit - hprice) if hn else None
    # extract floor for frontier implication
    fl = float(rule.split(">=")[1].split(" ")[0])
    row = dict(
        universe="U1",
        rule=rule,
        floor=fl,
        n=n,
        hits=hits,
        hit=hit,
        price=price,
        edge=edge,
        p_edge_game=p_edge_game,
        p_edge_date=p_edge_date,
        fold1_n=fs["fold1_n"],
        fold1_hit=fs["fold1_hit"],
        fold1_price=fs["fold1_price"],
        fold1_edge=fs["fold1_edge"],
        fold2_n=fs["fold2_n"],
        fold2_hit=fs["fold2_hit"],
        fold2_price=fs["fold2_price"],
        fold2_edge=fs["fold2_edge"],
        fold3_n=fs["fold3_n"],
        fold3_hit=fs["fold3_hit"],
        fold3_price=fs["fold3_price"],
        fold3_edge=fs["fold3_edge"],
        folds_tested=fs["folds_tested"],
        folds_same_sign=fs["folds_same_sign"],
        min_fold_edge=fs["min_fold_edge"],
        holdout_n=hn,
        holdout_hit=hhit,
        holdout_price=hprice,
        holdout_edge=hedge,
        holdout_games=int(hz["game_key"].nunique()),
        holdout_dates=int(hz["placed_date"].nunique()),
    )
    redteam_rows.append(row)
    ledger.append(
        dict(
            kind="redteam_rule",
            universe="U1",
            sport="NFL",
            rule=rule,
            floor=fl,
            K=None,
            n=n,
            hits=hits,
            hit=hit,
            price=price,
            edge=edge,
            P_zero=None,
            payout_floor=None,
            payout_mean=None,
            p_value=p_edge_game,
            p_edge_date=p_edge_date,
            p_floor_game=None,
            folds_tested=fs["folds_tested"],
            folds_same_sign=fs["folds_same_sign"],
            min_fold_edge=fs["min_fold_edge"],
            n_games=int(z["game_key"].nunique()),
            n_dates=int(z["placed_date"].nunique()),
        )
    )

redteam_df = pd.DataFrame(redteam_rows)
redteam_df.to_csv(WORK / "redteam_rules.csv", index=False)

# ---------------------------------------------------------------------------
# Apply BH / Bonferroni across full ledger
# ---------------------------------------------------------------------------
ledger_df = pd.DataFrame(ledger)
pvals = ledger_df["p_value"].to_numpy(dtype=float)
qs = bh_q(pvals)
ledger_df["q_bh"] = qs
N = int(np.isfinite(pvals).sum())
ledger_df["bonf_sig"] = np.isfinite(pvals) & (pvals * N <= 0.05)
ledger_df["bh_sig_q10"] = np.isfinite(qs) & (qs <= 0.10)
for idx, row in ledger_df.iterrows():
    if row["kind"] == "frontier_cell":
        m = (frontier_df.universe == row["universe"]) & (frontier_df.floor == row["floor"]) & (
            frontier_df.K == row["K"]
        )
        frontier_df.loc[m, "q_bh"] = row["q_bh"]
frontier_df[frontier_df.universe == "U1"].to_csv(WORK / "frontier_u1_discovery.csv", index=False)
frontier_df[frontier_df.universe == "U2"].to_csv(WORK / "frontier_u2_replication.csv", index=False)

# ---------------------------------------------------------------------------
# Frozen shape selection on discovery only (no holdout tuning)
# ---------------------------------------------------------------------------
def pick_best_shape(uni, target, payout_basis="floor"):
    df = frontier_df[frontier_df.universe == uni].copy()
    date_col = "placed_date" if uni == "U1" else "date"
    floors = sorted(df.floor.unique())
    best = None
    for f in floors:
        fr = floor_rows[(uni, f)]
        if uni == "U1":
            if fr["n"] < 20 or fr["n_dates"] < 5:
                continue
        else:
            if fr["n"] < 100 or fr["n_dates"] < 10:
                continue
        p = fr["hit"]
        mu = fr["price"]
        if payout_basis == "floor":
            K = int(math.ceil(math.log(target) / math.log(1.0 / f)))
            payout = (1.0 / f) ** K
            payout_mean = (1.0 / mu) ** K
        else:
            if mu >= 1.0:
                continue
            K = int(math.ceil(math.log(target) / math.log(1.0 / mu)))
            payout_mean = (1.0 / mu) ** K
            payout = (1.0 / f) ** K
        if K < 1 or K > 60:
            continue
        pz = p**K
        if best is None or pz > best["P_zero_indep"] + 1e-12:
            best = dict(
                universe=uni,
                payout_basis=payout_basis,
                payout_target=target,
                floor=f,
                K=K,
                n_legs=fr["n"],
                hit=p,
                price=mu,
                edge=fr["edge"],
                P_zero_indep=pz,
                payout_floor=payout,
                payout_mean=payout_mean,
                gross_ev_multiple_floor=payout * pz - 1.0,
                gross_ev_multiple_mean=payout_mean * pz - 1.0,
                p_edge_game=fr["p_edge_game"],
                p_edge_date=fr["p_edge_date"],
                folds_tested=fr["folds_tested"],
                folds_same_sign=fr["folds_same_sign"],
                min_fold_edge=fr["min_fold_edge"],
                q_bh_floor=ledger_df[
                    (ledger_df.kind == "floor_test")
                    & (ledger_df.universe == uni)
                    & (ledger_df.floor == f)
                ]["q_bh"].iloc[0],
            )
    return best


candidate_shapes = []
for uni in ["U1", "U2"]:
    for basis in ["floor", "mean"]:
        for target in PAYOUT_TARGETS:
            b = pick_best_shape(uni, target, basis)
            if b is not None:
                candidate_shapes.append(b)

shape_df = pd.DataFrame(candidate_shapes)

# Holdout scoring for every frozen U1 shape candidate (once)
hold_rows = []
for _, r in shape_df[shape_df.universe == "U1"].iterrows():
    f = r["floor"]
    hz = u1_hold[u1_hold["price"] >= f]
    hn = int(len(hz))
    hhit = float(hz["hit"].mean()) if hn else None
    hprice = float(hz["price"].mean()) if hn else None
    hedge = (hhit - hprice) if hn else None
    hgames = int(hz["game_key"].nunique())
    hdates = int(hz["placed_date"].nunique())
    # indicative zero-miss under holdout leg rate (descriptive only)
    hpz = hhit ** int(r["K"]) if hn and hhit is not None else None
    disc_qual = (r["q_bh_floor"] is not None and np.isfinite(r["q_bh_floor"]) and r["q_bh_floor"] <= 0.10) and (
        r["folds_same_sign"] >= 2
    ) and (r["edge"] > 0)
    if not disc_qual:
        verdict = "NOT CONFIRMED"
    elif hn >= 10 and hgames >= 2 and hdates >= 2 and hedge is not None and hedge > 0:
        verdict = "CONFIRMED"
    elif hn >= 10 and hgames >= 2 and hdates >= 2 and hedge is not None and hedge <= 0:
        verdict = "NOT CONFIRMED"
    else:
        verdict = "INCONCLUSIVE"
    hold_rows.append(
        dict(
            universe="U1",
            payout_basis=r["payout_basis"],
            payout_target=r["payout_target"],
            floor=f,
            K=int(r["K"]),
            disc_n=r["n_legs"],
            disc_hit=r["hit"],
            disc_price=r["price"],
            disc_edge=r["edge"],
            P_zero_indep=r["P_zero_indep"],
            payout_floor=r["payout_floor"],
            payout_mean=r["payout_mean"],
            folds_tested=r["folds_tested"],
            folds_same_sign=r["folds_same_sign"],
            q_bh_floor=r["q_bh_floor"],
            holdout_n=hn,
            holdout_hit=hhit,
            holdout_price=hprice,
            holdout_edge=hedge,
            holdout_games=hgames,
            holdout_dates=hdates,
            holdout_P_zero_indep=hpz,
            discovery_qualified=bool(disc_qual),
            verdict=verdict,
        )
    )
hold_df = pd.DataFrame(hold_rows)
hold_df.to_csv(WORK / "frozen_shapes_holdout_u1.csv", index=False)

# Also score the two headline 2x shapes explicitly (first row per basis)
shape_df.to_csv(WORK / "frozen_shape_candidates.csv", index=False)

# ---------------------------------------------------------------------------
# Per-leg table for report (compact pivot of frontier U1 at selected floors/Ks)
# ---------------------------------------------------------------------------
ledger_df.to_json(WORK / "gb200_027_variant_ledger.jsonl", orient="records", lines=True)

# Append one summary record to shared GB-200 multiple-testing ledger (append only)
shared_ledger = ROOT / "research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl"
summary_record = {
    "recorded_pt": "2026-12-30 06:15",
    "lane": "freebuff",
    "key": "GB200-027-R1:NFL_C_frontier",
    "theme": "C_frontier",
    "sport": "NFL",
    "refill_pass": 1,
    "variants_tested": int(len(ledger_df)),
    "variant_breakdown": ledger_df["kind"].value_counts().to_dict(),
    "bh_pass_q10": int(ledger_df["bh_sig_q10"].sum()),
    "bonf_pass": int(ledger_df["bonf_sig"].sum()),
    "holdout_dates": sorted(u1_hold["placed_date"].unique().tolist()),
    "holdout_legs": int(len(u1_hold)),
    "holdout_games": int(u1_hold["game_key"].nunique()),
    "research_only": True,
}
with open(shared_ledger, "a") as fh:
    fh.write(json.dumps(summary_record) + "\n")

# ---------------------------------------------------------------------------
# Summary JSON
# ---------------------------------------------------------------------------
summary = {
    "lane": "GB200-027-R1 C_frontier (NFL only)",
    "generated": "2026-12-30",
    "seed": SEED,
    "bootstrap_resamples": B,
    "universes": {
        "U1_discovery": {
            "legs": int(len(u1_disc)),
            "dates": int(u1_disc["placed_date"].nunique()),
            "games": int(u1_disc["game_key"].nunique()),
            "date_min": u1_disc["placed_date"].min(),
            "date_max": u1_disc["placed_date"].max(),
            "hit": float(u1_disc["hit"].mean()),
            "price": float(u1_disc["price"].mean()),
        },
        "U1_holdout": {
            "legs": int(len(u1_hold)),
            "dates": int(u1_hold["placed_date"].nunique()),
            "games": int(u1_hold["game_key"].nunique()),
            "date_min": u1_hold["placed_date"].min(),
            "date_max": u1_hold["placed_date"].max(),
            "hit": float(u1_hold["hit"].mean()),
            "price": float(u1_hold["price"].mean()),
        },
        "U2": {
            "legs": int(len(u2)),
            "dates": int(u2["date"].nunique()),
            "games": int(u2["game_key"].nunique()),
            "date_min": u2["date"].min(),
            "date_max": u2["date"].max(),
            "hit": float(u2["hit"].mean()),
            "price": float(u2["price"].mean()),
        },
    },
    "variant_count_total": int(len(ledger_df)),
    "variant_breakdown": ledger_df["kind"].value_counts().to_dict(),
    "bh_pass_q10": int(ledger_df["bh_sig_q10"].sum()),
    "bonf_pass": int(ledger_df["bonf_sig"].sum()),
    "min_p_value": float(np.nanmin(pvals)),
    "floor_tests_bh_pass": int(
        ledger_df[(ledger_df.kind == "floor_test") & ledger_df.bh_sig_q10].shape[0]
    ),
    "headline_shapes": shape_df.to_dict(orient="records"),
    "holdout_frozen_results": hold_df.to_dict(orient="records"),
}
with open(WORK / "gb200_027_summary.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=float)

# Concise printed summary
print("variants:", summary["variant_count_total"], summary["variant_breakdown"])
print("BH q10 pass:", summary["bh_pass_q10"], "Bonferroni pass:", summary["bonf_pass"])
print("min p:", summary["min_p_value"])
print("\nHeadline shapes (U1/U2, floor payout):")
print(
    shape_df[shape_df.payout_basis == "floor"][
        ["universe", "payout_target", "floor", "K", "n_legs", "hit", "price", "edge", "P_zero_indep", "payout_floor", "payout_mean", "q_bh_floor"]
    ].to_string(index=False)
)
print("\nHoldout frozen (U1, floor payout):")
print(
    hold_df[hold_df.payout_basis == "floor"][
        ["payout_target", "floor", "K", "holdout_n", "holdout_hit", "holdout_price", "holdout_edge", "holdout_games", "verdict"]
    ].to_string(index=False)
)
