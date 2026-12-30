#!/usr/bin/env python3
"""GB200-014 NHL F_submarkets discovery only (research only, no bets).

Discovery uses:
  A) real_distinct_legs.parquet, sport==nhl, 0.80<=price<=0.95, is_holdout==0
     (placed_date <= 2026-12-27). Holdout rows are NOT read or used here.
  B) kalshi_legs_85_95.csv.gz, sport==NHL, ask 0.85..0.95 (universe ends 2026-12-26,
     so has no holdout rows).
  C) fs_parlay_legs.parquet, sport==NHL, ask 0.80..0.95 (historical real-vig book
     contracts, mostly 2023-24; supporting evidence only, never pooled with Kalshi).

Outputs in this directory:
  variant_ledger.csv          every unique variant tested (all universes)
  discovery_summary.json      counts, BH/Bonferroni, top candidates
  frozen_rules.json           rules frozen from discovery only (before holdout)
"""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
INP = Path(os.environ.get("AGENT37_INPUT_DIR", str(BASE / "inputs")))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(Path(__file__).resolve().parent)))
OUT.mkdir(parents=True, exist_ok=True)


def bh_pass(p, q=0.10):
    p = np.asarray(p, dtype=float)
    m = len(p)
    out = np.zeros(m, dtype=bool)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    sorted_p = pp[order]
    thresh = q * np.arange(1, len(pp) + 1) / len(pp)
    hits = sorted_p <= thresh
    if hits.any():
        k = np.max(np.where(hits)[0]) + 1
        keep = np.zeros(len(pp), dtype=bool)
        keep[order[:k]] = True
        out[np.where(ok)[0][keep]] = True
    return out


def estimate_icc(df, hit_col, cluster_col):
    """One-way random-effects ICC of the hit indicator by cluster (game)."""
    sub = df[[hit_col, cluster_col]].dropna().copy()
    sub[hit_col] = sub[hit_col].astype(float)
    N = len(sub)
    G = sub[cluster_col].nunique()
    if N <= G or G < 2:
        return 0.0
    grand = sub[hit_col].mean()
    gr = sub.groupby(cluster_col)[hit_col].agg(["mean", "size"])
    msb = ((gr["size"] * (gr["mean"] - grand) ** 2).sum()) / (G - 1)
    ssw = sub.groupby(cluster_col)[hit_col].apply(lambda s: ((s - s.mean()) ** 2).sum()).sum()
    msw = ssw / (N - G)
    m0 = (N - (gr["size"] ** 2).sum() / N) / (G - 1)
    den = msb + (m0 - 1) * msw
    icc = (msb - msw) / den if den > 0 else 0.0
    return float(max(0.0, icc))


def score_stats(p_i, h_i, codes, icc, min_clusters=2):
    """Cluster-adjusted binomial score test of H0: E[hit_i] = price_i.

    Uses null variance p_i(1-p_i) (does not collapse when all legs hit) with an
    exchangeable within-game ICC inflation: Var(T) = sum_g sum v_i + icc *
    sum_g [(sum sqrt(v_i))^2 - sum v_i], where v_i = p_i(1-p_i).
    """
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


def wilson_lo(k, n, z=1.96):
    if n == 0:
        return np.nan
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    return (c - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def add_fold_info(row, mask, df, fold_col, fold_names, min_fold_n=8):
    edges = []
    ns = []
    for f in fold_names:
        fm = mask & (df[fold_col].values == f)
        nf = int(fm.sum())
        ns.append(nf)
        if nf >= min_fold_n:
            sub = df.loc[fm]
            edges.append(float(sub["hit"].mean() - sub["price_col"].mean()))
        else:
            edges.append(np.nan)
    sign0 = np.sign(row["edge"]) if np.isfinite(row["edge"]) else 0
    valid = [e for e in edges if np.isfinite(e)]
    same = int(sum(1 for e in valid if np.sign(e) == sign0 and e != 0))
    row["fold_n"] = ",".join(str(x) for x in ns)
    row["fold_edges"] = ",".join("" if not np.isfinite(e) else f"{e:.4f}" for e in edges)
    row["folds_tested"] = len(valid)
    row["folds_same_sign"] = same
    row["fold_stable"] = bool(len(valid) >= 2 and same == len(valid))
    return row


# ---------------- A) real distinct NHL discovery ----------------
d = pd.read_parquet(INP / "real_distinct_legs.parquet")
d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price <= 0.95)].copy()
disc = d[d.is_holdout == 0].copy()
# do not use holdout anywhere in discovery
disc["price_col"] = disc["price"]
disc["mp"] = disc["cal_p"].fillna(disc["model_p"])
disc["gap"] = disc["mp"] - disc["price"]
disc["price_b"] = pd.cut(disc["price"], [0.7999, 0.83, 0.86, 0.89, 0.92, 0.9501],
                         labels=["0.80-0.83", "0.83-0.86", "0.86-0.89", "0.89-0.92", "0.92-0.95"]).astype(str)
disc["lead_b"] = pd.cut(disc["lead_h"], [-1e9, 0, 1, 3, 8, 1e9],
                        labels=["live", "0-1h", "1-3h", "3-8h", "8h+"]).astype(str)
disc["rest_b"] = disc["rest_days"].map(lambda x: "unk" if pd.isna(x) else ("b2b" if x <= 1 else ("2d" if x == 2 else "3d+")))
disc["b2b_s"] = disc["b2b"].map(lambda x: "unk" if x is None or (isinstance(x, float) and math.isnan(x)) else ("b2b" if bool(x) else "not_b2b"))
disc["opp_b2b_s"] = disc["opp_b2b"].map(lambda x: "unk" if x is None or (isinstance(x, float) and math.isnan(x)) else ("opp_b2b" if bool(x) else "opp_rested"))
disc["ha"] = disc["home_away"].fillna("unk")
disc["suffix"] = disc["market_ticker"].str.extract(r"-([^-]+)$")[0]
disc["prop_line"] = disc.apply(
    lambda r: (str(int(r["suffix"])) if str(r["suffix"]).isdigit() and int(r["suffix"]) <= 2
               else ("3+" if str(r["suffix"]).isdigit() else "na"))
    if str(r["mtype"]).startswith("prop_") else "na", axis=1)
disc["obscure"] = np.where(disc["mtype"].isin(["prop_ast", "prop_goal", "team_total", "spread", "moneyline"]),
                           "obscure", "main")
disc["gap_b"] = pd.cut(disc["gap"], [-1e9, -0.05, 0.0, 0.05, 1e9],
                       labels=["<-0.05", "-0.05..0", "0..0.05", "0.05+"]).astype(str)
disc.loc[disc["mp"].isna(), "gap_b"] = "no_model"
# three discovery time folds by slate date (same cuts as prior NHL lane, discovery only)
disc["fold"] = np.select([disc["placed_date"] <= "2026-11-21", disc["placed_date"] <= "2026-12-08"],
                         ["F1", "F2"], "F3")

A_FEATS = ["mtype", "side", "price_b", "lead_b", "rest_b", "opp_b2b_s", "b2b_s", "ha", "prop_line", "obscure", "gap_b"]
A_PAIRS = [("mtype", "price_b"), ("mtype", "lead_b"), ("mtype", "side"), ("mtype", "prop_line"),
           ("mtype", "obscure"), ("mtype", "gap_b"), ("mtype", "rest_b"), ("mtype", "opp_b2b_s"),
           ("mtype", "ha"), ("price_b", "lead_b"), ("price_b", "side"), ("price_b", "gap_b"),
           ("price_b", "obscure"), ("price_b", "rest_b"), ("price_b", "opp_b2b_s"),
           ("lead_b", "side"), ("lead_b", "obscure"), ("lead_b", "gap_b"), ("lead_b", "rest_b"),
           ("rest_b", "opp_b2b_s"), ("rest_b", "b2b_s"), ("opp_b2b_s", "b2b_s"),
           ("prop_line", "price_b"), ("prop_line", "side"), ("obscure", "price_b"),
           ("obscure", "lead_b"), ("obscure", "gap_b"), ("gap_b", "rest_b"), ("ha", "price_b")]
A_TRIPLES = [("mtype", "price_b", "lead_b"), ("mtype", "price_b", "side"), ("mtype", "prop_line", "price_b"),
             ("obscure", "price_b", "lead_b"), ("mtype", "rest_b", "opp_b2b_s"), ("mtype", "price_b", "gap_b")]

variants = []
seen = set()


def add_variant(universe, rule, mask, df, feat_cols, conditions, icc=0.0, min_n=30, min_clusters=10, extra=None):
    n = int(mask.sum())
    if n < min_n:
        return
    sub = df.loc[mask]
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub["price_col"].mean())
    edge = hit - price
    codes = df["cluster_code"].values[mask]
    p_i = df["price_col"].values[mask]
    h_i = df["hit"].values[mask]
    G = int(len(np.unique(codes)))
    mean, se, p, G = score_stats(p_i, h_i, codes, icc, min_clusters=min_clusters)
    if G < min_clusters or not np.isfinite(p):
        return
    key = hashlib.md5(mask.tobytes()).hexdigest() + "|" + universe
    if key in seen:
        return
    seen.add(key)
    row = {
        "universe": universe,
        "rule": rule,
        "conditions": json.dumps(conditions, sort_keys=True),
        "n": n,
        "hits": hits,
        "hit": round(hit, 6),
        "price": round(price, 6),
        "edge": round(edge, 6),
        "wilson_lo": round(float(wilson_lo(hits, n)), 6),
        "games": G,
        "cluster_se": round(float(se), 6) if np.isfinite(se) else np.nan,
        "z": round(mean / se, 4) if np.isfinite(se) and se > 0 else np.nan,
        "p_two_sided": float(p),
    }
    if extra:
        row.update(extra)
    if "fold" in df.columns:
        row = add_fold_info(row, mask, df, "fold", sorted(df["fold"].dropna().unique()))
    else:
        row.update({"fold_n": "", "fold_edges": "", "folds_tested": 0, "folds_same_sign": 0, "fold_stable": False})
    variants.append(row)


def generate_cells(df, universe, feat_cols, pairs, triples, cluster_col="game_key", icc=0.0):
    df = df.copy()
    cl = df[cluster_col].astype(str)
    df["cluster_code"] = pd.factorize(cl)[0].astype(np.int32)
    df["cluster"] = cl
    for f in feat_cols:
        if f in df.columns:
            df[f + "__s"] = df[f].map(lambda x: str(x))
    skip = ("unk", "na", "nan", "None", "no_model")
    # 1-way
    for f in feat_cols:
        if f not in df.columns:
            continue
        fs = f + "__s"
        for v in sorted(set(df[fs].tolist())):
            if v in skip:
                continue
            mask = (df[fs] == v).values
            add_variant(universe, f"{f}={v}", mask, df, feat_cols, {f: v}, icc=icc)
    # 2-way
    for f1, f2 in pairs:
        if f1 not in df.columns or f2 not in df.columns:
            continue
        a, b = f1 + "__s", f2 + "__s"
        g = df.groupby([a, b], observed=True)
        for (v1, v2), sub in g:
            if any(x in skip for x in (v1, v2)):
                continue
            mask = ((df[a] == v1) & (df[b] == v2)).values
            add_variant(universe, f"{f1}={v1} & {f2}={v2}", mask, df, feat_cols, {f1: v1, f2: v2}, icc=icc)
    # 3-way
    for f1, f2, f3 in triples:
        if f1 not in df.columns or f2 not in df.columns or f3 not in df.columns:
            continue
        a, b, c = f1 + "__s", f2 + "__s", f3 + "__s"
        g = df.groupby([a, b, c], observed=True)
        for (v1, v2, v3), sub in g:
            if any(x in skip for x in (v1, v2, v3)):
                continue
            mask = ((df[a] == v1) & (df[b] == v2) & (df[c] == v3)).values
            add_variant(universe, f"{f1}={v1} & {f2}={v2} & {f3}={v3}", mask, df, feat_cols,
                        {f1: v1, f2: v2, f3: v3}, icc=icc)


A_icc = estimate_icc(disc, "hit", "game_key")
generate_cells(disc, "real_distinct_discovery", A_FEATS, A_PAIRS, A_TRIPLES, icc=A_icc)
A_n = len(variants)
A_base = {
    "n": int(len(disc)), "hits": int(disc.hit.sum()), "hit": round(float(disc.hit.mean()), 6),
    "price": round(float(disc.price.mean()), 6), "edge": round(float(disc.hit.mean() - disc.price.mean()), 6),
    "games": int(disc.game_key.nunique()), "dates": int(disc.placed_date.nunique()),
    "icc": round(A_icc, 6),
}
A_m, A_se, A_p, A_G = score_stats(disc.price.values, disc.hit.values,
                                   pd.factorize(disc.game_key.astype(str))[0], A_icc)
A_base.update({"cluster_se": round(float(A_se), 6), "p_two_sided": float(A_p)})


# ---------------- B) Kalshi NHL 85-95 pregame universe ----------------
k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
kn = k[k.sport == "NHL"].copy()
kn["price_col"] = kn["ask"]
kn["hit"] = kn["outcome_hit"]
kn["ask_b"] = pd.cut(kn["ask"], [0.8499, 0.87, 0.89, 0.91, 0.93, 0.9501],
                     labels=["0.85-0.87", "0.87-0.89", "0.89-0.91", "0.91-0.93", "0.93-0.95"]).astype(str)
width = (kn["ask"] - kn["bid"]).round(3)
kn["width_b"] = np.where(width <= 0.011, "1c", np.where(width <= 0.021, "2c", np.where(width <= 0.031, "3c", "4c+")))
kn["timing_b"] = np.where(kn["quote_minutes_before_start"] <= 30, "<=30m",
                          np.where(kn["quote_minutes_before_start"] <= 120, "30-120m", ">120m"))
kn["cluster"] = kn["game"].astype(str)
# date folds by tertile of unique dates
ud = np.sort(kn["date"].unique())
cuts = [ud[int(len(ud) / 3)], ud[int(2 * len(ud) / 3)]]
kn["fold"] = np.where(kn["date"] <= cuts[0], "F1", np.where(kn["date"] <= cuts[1], "F2", "F3"))
B_FEATS = ["stat_family", "side", "leg_type", "ask_b", "width_b", "timing_b"]
B_FEATS = [c for c in B_FEATS if c in kn.columns]
B_PAIRS = list(itertools.combinations(B_FEATS, 2))
B_icc = estimate_icc(kn, "outcome_hit", "game")
generate_cells(kn, "kalshi_universe_nhl", B_FEATS, B_PAIRS, [], cluster_col="game", icc=B_icc)
B_n = len(variants) - A_n
B_base = {
    "n": int(len(kn)), "hits": int(kn.hit.sum()), "hit": round(float(kn.hit.mean()), 6),
    "ask": round(float(kn.ask.mean()), 6), "edge": round(float(kn.hit.mean() - kn.ask.mean()), 6),
    "games": int(kn.game.nunique()), "dates": int(kn["date"].nunique()), "fold_cuts": [str(c) for c in cuts],
    "icc": round(B_icc, 6),
}
B_m, B_se, B_p, B_G = score_stats(kn.ask.values, kn.outcome_hit.values,
                                   pd.factorize(kn.game.astype(str))[0], B_icc)
B_base.update({"cluster_se": round(float(B_se), 6), "p_two_sided": float(B_p)})


# ---------------- C) Historical real-vig NHL (fs_parlay_legs) ----------------
f = pd.read_parquet(INP / "fs_parlay_legs.parquet")
fn = f[(f.sport == "NHL") & (f.ask >= 0.80) & (f.ask <= 0.95)].copy()
fn["price_col"] = fn["ask"]
fn["hit"] = fn["hit"].astype(float)
fn["ask_b"] = pd.cut(fn["ask"], [0.7999, 0.83, 0.86, 0.89, 0.92, 0.9501],
                     labels=["0.80-0.83", "0.83-0.86", "0.86-0.89", "0.89-0.92", "0.92-0.95"]).astype(str)
fn["line_b"] = np.where(fn["line"] == 1.5, "line=1.5", "line=other")
fn["pp_share_b"] = pd.cut(fn["f_pp_share"], [-0.01, 0.35, 0.50, 1.01], labels=["<0.35", "0.35-0.50", "0.50+"]).astype(str)
fn["pp_toi_b"] = pd.cut(fn["f_pp_toi"], [-0.01, 2.0, 3.0, 20.0], labels=["<2m", "2-3m", "3m+"]).astype(str)
fn["toi_b"] = pd.cut(fn["f_toi"], [-0.01, 16.0, 19.0, 60.0], labels=["<16m", "16-19m", "19m+"]).astype(str)
fn["shifts_b"] = pd.cut(fn["f_shifts"], [-0.01, 21.0, 24.0, 60.0], labels=["<21", "21-24", "24+"]).astype(str)
fn["b2b_s"] = fn["f_b2b"].map({0: "not_b2b", 1: "b2b"}).fillna("unk")
fn["opp_b2b_s"] = fn["f_opp_b2b"].map({0: "opp_rested", 1: "opp_b2b"}).fillna("unk")
fn["close_ml_b"] = pd.cut(fn["f_close_ml"], [-0.01, 0.45, 0.60, 1.01], labels=["<0.45", "0.45-0.60", "0.60+"]).astype(str)
fn["market_s"] = fn["market"].replace({"player_points": "points", "player_shots_on_goal": "sog"})
fn["cluster"] = fn["gid"].astype(str)
fn["date_s"] = fn["date"].astype(str)
# three date folds within the historical sample
ud2 = np.sort(fn["date_s"].unique())
cuts2 = [ud2[int(len(ud2) / 3)], ud2[int(2 * len(ud2) / 3)]]
fn["fold"] = np.where(fn["date_s"] <= cuts2[0], "F1", np.where(fn["date_s"] <= cuts2[1], "F2", "F3"))
C_FEATS = ["market_s", "side", "line_b", "ask_b", "pp_share_b", "pp_toi_b", "toi_b", "shifts_b",
           "b2b_s", "opp_b2b_s", "close_ml_b"]
C_PAIRS = [("ask_b", "pp_share_b"), ("ask_b", "toi_b"), ("ask_b", "pp_toi_b"), ("ask_b", "b2b_s"),
           ("ask_b", "opp_b2b_s"), ("pp_share_b", "pp_toi_b"), ("pp_share_b", "b2b_s"),
           ("toi_b", "shifts_b"), ("pp_share_b", "toi_b"), ("b2b_s", "opp_b2b_s")]
C_icc = estimate_icc(fn, "hit", "gid")
generate_cells(fn, "historical_fs_nhl", C_FEATS, C_PAIRS, [], cluster_col="gid", icc=C_icc)
C_n = len(variants) - A_n - B_n
C_base = {
    "n": int(len(fn)), "hits": int(fn.hit.sum()), "hit": round(float(fn.hit.mean()), 6),
    "ask": round(float(fn.ask.mean()), 6), "fair": round(float(fn.fair.mean()), 6),
    "edge_vs_ask": round(float(fn.hit.mean() - fn.ask.mean()), 6),
    "edge_vs_fair": round(float(fn.hit.mean() - fn.fair.mean()), 6),
    "games": int(fn.gid.nunique()), "dates": int(fn.date_s.nunique()),
    "fold_cuts": [str(c) for c in cuts2],
    "note": "real-vig book_contract, NOT Kalshi; mostly 2023-24",
    "icc": round(C_icc, 6),
}
C_m, C_se, C_p, C_G = score_stats(fn.ask.values, fn.hit.values,
                                   pd.factorize(fn.gid.astype(str))[0], C_icc)
C_base.update({"cluster_se": round(float(C_se), 6), "p_two_sided": float(C_p)})


# ---------------- multiple testing ----------------
L = pd.DataFrame(variants)
L["p_two_sided"] = L["p_two_sided"].astype(float)
M = len(L)
L["bh_q10_global"] = bh_pass(L["p_two_sided"].values, 0.10)
L["bonferroni_global_05"] = L["p_two_sided"].values <= (0.05 / max(M, 1))
for u in L["universe"].unique():
    idx = L["universe"] == u
    L.loc[idx, "bh_q10_universe"] = bh_pass(L.loc[idx, "p_two_sided"].values, 0.10)
    mu = int(idx.sum())
    L.loc[idx, "bonferroni_universe_05"] = L.loc[idx, "p_two_sided"].values <= (0.05 / max(mu, 1))
for c in ["bh_q10_universe", "bonferroni_universe_05"]:
    L[c] = L[c].fillna(False).astype(bool)
L["direction"] = np.where(L["edge"] > 0, "KEEP", "AVOID")
L["candidate_strict"] = (L["bh_q10_global"] & L["fold_stable"] & (L["n"] >= 40) & (L["games"] >= 10))
L["candidate_universe_bh"] = (L["bh_q10_universe"] & L["fold_stable"] & (L["n"] >= 40) & (L["games"] >= 10))
L = L.sort_values(["universe", "p_two_sided", "n"], ascending=[True, True, False])
L.to_csv(OUT / "variant_ledger.csv", index=False)

# ---------------- freeze rules from discovery only ----------------
# (1) Data-selected candidates: global BH + fold stable + n>=40 + games>=10, top 12
#     from real_distinct (the only universe with a holdout); plus top 5 from each
#     supporting universe for reporting (no holdout rows exist there).
frozen = []


def add_frozen(row, tag):
    cond = json.loads(row["conditions"])
    frozen.append({
        "universe": row["universe"],
        "tag": tag,
        "rule": row["rule"],
        "conditions": cond,
        "direction": row["direction"],
        "disc_n": int(row["n"]),
        "disc_hit": float(row["hit"]),
        "disc_price": float(row["price"]),
        "disc_edge": float(row["edge"]),
        "disc_p": float(row["p_two_sided"]),
        "disc_games": int(row["games"]),
        "fold_n": row["fold_n"],
        "fold_edges": row["fold_edges"],
        "folds_tested": int(row["folds_tested"]),
        "folds_same_sign": int(row["folds_same_sign"]),
        "fold_stable": bool(row["fold_stable"]),
        "bh_global": bool(row["bh_q10_global"]),
        "bh_universe": bool(row["bh_q10_universe"]),
        "bonf_global": bool(row["bonferroni_global_05"]),
        "source": "discovery_only",
    })


# data-selected real_distinct cells
a_sel = L[(L.universe == "real_distinct_discovery")].copy()
a_cand = a_sel[a_sel.candidate_strict].head(12)
for _, r in a_cand.iterrows():
    add_frozen(r, "BH_global_fold_stable_top")
# data-selected universe-BH cells in real_distinct if strict produced few
a_cand2 = a_sel[a_sel.candidate_universe_bh & ~a_sel.candidate_strict].head(8)
for _, r in a_cand2.iterrows():
    add_frozen(r, "BH_universe_fold_stable_top")
# nominal (uncorrected) fold-stable cells with adequate n: hypotheses for the table
nom = a_sel[(a_sel.fold_stable) & (a_sel.n >= 40) & (a_sel.games >= 10)].sort_values("p_two_sided").head(12)
for _, r in nom.iterrows():
    add_frozen(r, "nominal_fold_stable_top")
# supporting Kalshi universe selected candidates (top 8 by p, requiring fold stable + n>=40)
b_sel = L[L.universe == "kalshi_universe_nhl"].copy()
for _, r in b_sel[b_sel.candidate_universe_bh].head(8).iterrows():
    add_frozen(r, "kalshi_discovery_top")
# top Kalshi directional hypotheses even if not BH (for the sub-market table)
for rule in ["stat_family=NHL Points & ask_b=0.87-0.89", "stat_family=NHL Points & ask_b=0.85-0.87",
             "stat_family=NHL Points & ask_b=0.93-0.95", "ask_b=0.93-0.95",
             "stat_family=Spread & side=no", "width_b=3c+", "width_b=4c+", "timing_b=>120m",
             "stat_family=Total & timing_b=>120m"]:
    sub = b_sel[b_sel.rule == rule]
    if len(sub):
        add_frozen(sub.iloc[0], "kalshi_hypothesis")
# historical fs supporting top 4
c_sel = L[L.universe == "historical_fs_nhl"].copy()
for _, r in c_sel[c_sel.bh_q10_universe | ((c_sel.p_two_sided <= 0.05) & c_sel.fold_stable)].head(5).iterrows():
    add_frozen(r, "historical_fs_support")

# (2) Prespecified sub-market hypotheses on real_distinct discovery (always frozen)
PRESPEC = [
    ("mtype=spread", "prespec_submarket"),
    ("mtype=prop_ast", "prespec_obscure_prop"),
    ("mtype=prop_goal", "prespec_obscure_prop"),
    ("mtype=prop_pts", "prespec_prop"),
    ("mtype=total", "prespec_game_total"),
    ("mtype=team_total", "prespec_team_total"),
    ("price_b=0.80-0.83", "prespec_price_band"),
    ("price_b=0.92-0.95", "prespec_price_band"),
    ("lead_b=live", "prespec_early_late"),
    ("lead_b=0-1h", "prespec_early_late"),
    ("lead_b=8h+", "prespec_early_late"),
    ("obscure=obscure", "prespec_obscure"),
    ("opp_b2b_s=opp_b2b", "prespec_rest"),
    ("rest_b=3d+", "prespec_rest"),
    ("prop_line=3+", "prespec_prop_alt_line"),
]
for rulestr, tag in PRESPEC:
    sub = a_sel[a_sel.rule == rulestr]
    if len(sub):
        add_frozen(sub.iloc[0], tag)

# dedupe frozen by universe+conditions
uniq = {}
for fr in frozen:
    key = (fr["universe"], json.dumps(fr["conditions"], sort_keys=True))
    if key not in uniq:
        uniq[key] = fr
frozen = list(uniq.values())

# per-universe counts
summary = {
    "variant_count_total": int(M),
    "variant_count_by_universe": {
        "real_distinct_discovery": int(A_n),
        "kalshi_universe_nhl": int(B_n),
        "historical_fs_nhl": int(C_n),
    },
    "variant_count_frozen": len(frozen),
    "multiple_testing": {
        "bh_q10_global_pass": int(L["bh_q10_global"].sum()),
        "bonferroni_global_05_pass": int(L["bonferroni_global_05"].sum()),
        "by_universe": {
            u: {
                "M": int((L.universe == u).sum()),
                "bh_q10_pass": int(L.loc[L.universe == u, "bh_q10_universe"].sum()),
                "bonferroni_05_pass": int(L.loc[L.universe == u, "bonferroni_universe_05"].sum()),
                "candidate_strict": int(L.loc[L.universe == u, "candidate_strict"].sum()),
                "candidate_universe_bh": int(L.loc[L.universe == u, "candidate_universe_bh"].sum()),
            } for u in L["universe"].unique()
        },
        "alpha_bonferroni_global": 0.05 / max(M, 1),
    },
    "baselines": {
        "real_distinct_discovery": A_base,
        "kalshi_universe_nhl": B_base,
        "historical_fs_nhl": C_base,
    },
    "icc_by_universe": {
        "real_distinct_discovery": round(A_icc, 6),
        "kalshi_universe_nhl": round(B_icc, 6),
        "historical_fs_nhl": round(C_icc, 6),
    },
    "top_real_distinct": L[L.universe == "real_distinct_discovery"].head(25).to_dict(orient="records"),
    "top_kalshi": L[L.universe == "kalshi_universe_nhl"].head(20).to_dict(orient="records"),
    "top_historical_fs": L[L.universe == "historical_fs_nhl"].head(15).to_dict(orient="records"),
}
(OUT / "discovery_summary.json").write_text(json.dumps(summary, indent=1, default=str))
(OUT / "frozen_rules.json").write_text(json.dumps(frozen, indent=1, default=str))
print(json.dumps({k: summary[k] for k in ["variant_count_total", "variant_count_by_universe", "variant_count_frozen",
                                          "multiple_testing", "baselines"]}, indent=1, default=str))
print("top real_distinct discovery cells:")
show = ["rule", "direction", "n", "hit", "price", "edge", "p_two_sided", "fold_stable", "folds_same_sign",
        "folds_tested", "bh_q10_global", "bh_q10_universe", "bonferroni_global_05"]
print(L[L.universe == "real_distinct_discovery"][show].head(25).round(4).to_string(index=False))
print("top kalshi discovery cells:")
print(L[L.universe == "kalshi_universe_nhl"][show].head(20).round(4).to_string(index=False))
