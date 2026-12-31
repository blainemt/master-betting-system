#!/usr/bin/env python3
"""GB200-035-R1 — C_frontier, NCAAF only (refill pass 1).

Maps the NCAAF legs-vs-payout frontier (per-leg price floor x leg count -> P(zero misses), payout),
adds NEW gated/ranked ticket shapes and red-teams prior GB200-033 / 033-R1 / T2 candidates.

Research only. Reads derived research extracts read-only. No DB access, no bets, no orders,
no git operations. Holdout (rows placed/dated >= 2026-12-28) is excluded from everything and
scored once if present (NCAAF extracts currently contain 0 such rows).

Outputs (compact CSV/JSON only) in research/freebuff_runs/gb200_035_r1_work/.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
BASE = ROOT / "research" / "gb200_zero_miss"
INP = BASE / "inputs"
WORK = ROOT / "research" / "freebuff_runs" / "gb200_035_r1_work"
WORK.mkdir(parents=True, exist_ok=True)
PRIOR_033 = ROOT / "research" / "freebuff_runs" / "gb200_033_work" / "out" / "ledger_kalshi85_95_NCAAF.csv"
PRIOR_033R1 = ROOT / "research" / "freebuff_runs" / "00_FBQ-GB200-033-R1_work" / "ledger_new_NCAAF.csv"
T2_W126 = BASE / "outputs" / "runpod" / "T2_NCAAF_w126" / "frontier_T2_NCAAF_w126.csv"

HOLDOUT_START = "2026-12-28"
SEED = 20261230
B_FRONT = 2000
B_TICKET = 2000
BH_Q = 0.10
BONF_ALPHA = 0.05
MIN_RULE_N = 30
MIN_TICKET_N = 10
FOLDS = ["F1_2026-08-27_to_10-17", "F2_2026-10-20_to_11-07", "F3_2026-11-10_to_11-28"]
FLOORS_FULL = [0.85, 0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95]
K_FULL = list(range(1, 21))
FLOORS_G = [0.85, 0.90, 0.93, 0.94, 0.95]
K_G = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20]
FLOORS_T = [0.85, 0.90, 0.93, 0.95]
K_T = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15]
PAYOUT_TARGETS = [1.5, 2.0, 3.0]

rng_global = np.random.default_rng(SEED)


def wilson(hits, n, z=1.6448536269514722):
    """90% Wilson interval (matching the prior GB-200 C_frontier reports)."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    q = np.full(m, np.nan)
    ok = np.isfinite(p)
    k = int(ok.sum())
    if k == 0:
        return q
    vals = p[ok]
    order = np.argsort(vals)
    ranked = vals[order]
    qs = ranked * k / np.arange(1, k + 1)
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.minimum(qs, 1.0)
    qq = np.empty_like(vals)
    qq[order] = qs
    q[ok] = qq
    return q


def cluster_z_p(diff, clusters):
    """Cluster-robust z on mean(diff)=0. Returns z, two-sided p, one-sided p(>0)."""
    d = np.asarray(diff, dtype=float)
    if len(d) == 0:
        return dict(z=np.nan, p_two=1.0, p_pos=1.0, n_clusters=0)
    s = pd.Series(d).groupby(np.asarray(clusters)).sum().to_numpy(dtype=float)
    g = len(s)
    if g < 2:
        return dict(z=np.nan, p_two=1.0, p_pos=1.0, n_clusters=int(g))
    var = float(np.sum(s * s)) * g / (g - 1)
    if var <= 0:
        return dict(z=np.nan, p_two=1.0, p_pos=1.0, n_clusters=int(g))
    z = float(np.sum(d)) / math.sqrt(var)
    p_two = math.erfc(abs(z) / math.sqrt(2.0))
    p_pos = 0.5 * math.erfc(z / math.sqrt(2.0))
    return dict(z=z, p_two=p_two, p_pos=p_pos, n_clusters=int(g))


def fold_breakdown(z):
    out = {}
    for f in FOLDS:
        zf = z[z["fold"] == f]
        if len(zf):
            hit = float(zf["hit"].mean())
            ask = float(zf["ask"].mean())
            mid = float(zf["mid"].mean())
            out[f] = dict(n=int(len(zf)), hits=int(zf["hit"].sum()), hit=hit, ask=ask, mid=mid,
                          edge=hit - ask, edge_mid=hit - mid)
    return out


def fold_metrics(z, edge):
    fb = fold_breakdown(z)
    tested = [f for f in fb if fb[f]["n"] >= 15]
    same = int(sum(1 for f in tested if (fb[f]["edge"] > 0 and edge > 0) or (fb[f]["edge"] < 0 and edge < 0)))
    pos = int(sum(1 for f in tested if fb[f]["edge"] > 0))
    fold_ok = (len(tested) >= 2) and (same == len(tested))
    keep_fold_ok = (len(tested) >= 2) and (pos == len(tested))
    fold_edges = ";".join(f"{f.split('_')[0]}:{fb[f]['edge']*100:+.2f}pp(n={fb[f]['n']})" for f in tested)
    return dict(folds=fb, fold_edges=fold_edges, folds_tested=len(tested),
                folds_same_sign=same, folds_positive=pos,
                fold_ok=fold_ok, keep_fold_ok=keep_fold_ok)


def loso_metrics(z, min_rem=20):
    dg = z.groupby("date").agg(n=("hit", "size"), h=("hit", "sum"), a=("ask", "sum"))
    N = int(dg["n"].sum())
    H = float(dg["h"].sum())
    A = float(dg["a"].sum())
    edges = []
    for _, r in dg.iterrows():
        rn = N - int(r["n"])
        if rn >= min_rem:
            edges.append((H - r["h"]) / rn - (A - r["a"]) / rn)
    if not edges:
        return dict(loso_min=np.nan, loso_max=np.nan, loso_dates=0, loso_dates_pos=0)
    e = np.asarray(edges)
    return dict(loso_min=float(e.min()), loso_max=float(e.max()),
                loso_dates=len(e), loso_dates_pos=int((e > 0).sum()))


def leg_stats(z, name, kind, **extra):
    n = int(len(z))
    if n == 0:
        return None
    hits = int(z["hit"].sum())
    hit = hits / n
    ask = float(z["ask"].mean())
    mid = float(z["mid"].mean())
    bid = float(z["bid"].mean())
    edge = hit - ask
    edge_mid = hit - mid
    wlo, whi = wilson(hits, n)
    cp = cluster_z_p((z["hit"] - z["ask"]).to_numpy(), z["cluster"].to_numpy())
    cpm = cluster_z_p((z["hit"] - z["mid"]).to_numpy(), z["cluster"].to_numpy())
    fm = fold_metrics(z, edge)
    lm = loso_metrics(z)
    rec = dict(kind=kind, universe="U1_kalshi85_95_NCAAF", sport="NCAAF", rule=name,
               n=n, hits=hits, hit=hit, ask=ask, price=ask, mid=mid, bid=bid,
               edge=edge, edge_mid=edge_mid,
               wilson90_lo=wlo, wilson90_hi=whi,
               z_cluster=cp["z"], p_value=cp["p_two"], p_pos=cp["p_pos"],
               z_cluster_mid=cpm["z"], p_value_mid=cpm["p_two"], p_pos_mid=cpm["p_pos"],
               clusters=cp["n_clusters"], games=int(z["game"].nunique()),
               dates=int(z["date"].nunique()),
               fold_edges=fm["fold_edges"], folds_tested=fm["folds_tested"],
               folds_same_sign=fm["folds_same_sign"], folds_positive=fm["folds_positive"],
               fold_ok=fm["fold_ok"], keep_fold_ok=fm["keep_fold_ok"],
               loso_min_pp=lm["loso_min"] * 100 if np.isfinite(lm["loso_min"]) else np.nan,
               loso_max_pp=lm["loso_max"] * 100 if np.isfinite(lm["loso_max"]) else np.nan,
               loso_dates=lm["loso_dates"], loso_dates_pos=lm["loso_dates_pos"])
    for f in FOLDS:
        rec[f"{f.split('_')[0]}_n"] = fm["folds"].get(f, {}).get("n", 0)
        rec[f"{f.split('_')[0]}_edge_pp"] = (fm["folds"][f]["edge"] * 100) if f in fm["folds"] else np.nan
    rec.update(extra)
    return rec


# ---------------------------------------------------------------------------
# Load U1 = Kalshi 85-95 pregame NCAAF
# ---------------------------------------------------------------------------
k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
d = k[k["sport"].astype(str) == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce").astype(int)
d["ask"] = pd.to_numeric(d["ask"], errors="coerce").astype(float)
d["bid"] = pd.to_numeric(d["bid"], errors="coerce").astype(float)
d["price"] = d["ask"]
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d["rel_width"] = d["width"] / d["ask"]
d["game"] = d["game"].astype(str)
d["cluster"] = d["date"] + "|" + d["game"]
d["fold"] = np.select(
    [d["date"] <= "2026-10-17", d["date"] <= "2026-11-07"],
    [FOLDS[0], FOLDS[1]], default=FOLDS[2])
d["dt"] = pd.to_datetime(d["date"])

# ticker parsing (same conventions as GB200-033 / 033-R1)
d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
gc = d["gamecode"].to_numpy()
tt = d["team_tok"].to_numpy()
fam = d["stat_family"].astype(str).to_numpy()
pos = np.full(len(d), "na", dtype=object)
for i in range(len(d)):
    if fam[i] != "Total":
        if gc[i].startswith(tt[i]):
            pos[i] = "away"
        elif gc[i].endswith(tt[i]):
            pos[i] = "home"
        else:
            pos[i] = "other"
d["pos"] = pos
sp = d[d["stat_family"] == "Spread"].groupby(["date", "gamecode"])["leg_line"].max()
ttm = d[d["stat_family"] == "Total"].groupby(["date", "gamecode"])["leg_line"].max()
d["game_spread"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(sp)
d["game_total"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(ttm)
msp = d["stat_family"] == "Spread"
d.loc[msp, "game_spread"] = d.loc[msp, "game_spread"].fillna(d.loc[msp, "leg_line"])
mtot = d["stat_family"] == "Total"
d.loc[mtot, "game_total"] = d.loc[mtot, "game_total"].fillna(d.loc[mtot, "leg_line"])
d["game_spread_bin"] = "na"
gs = d["game_spread"]
d.loc[gs.notna(), "game_spread_bin"] = pd.cut(
    gs[gs.notna()], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
d["game_total_bin"] = "na"
gt = d["game_total"]
d.loc[gt.notna(), "game_total_bin"] = pd.cut(
    gt[gt.notna()], bins=[0, 45, 55, 65, 1000], right=True,
    labels=["<=45", "46-55", "56-65", ">65"]).astype(str)
t = d["quote_minutes_before_start"]
d["time_bin"] = np.select(
    [t <= 15, t == 30, t == 45, t == 60], ["<=15m", "30m", "45m", "60m"], default="other")
d["ask_band"] = pd.cut(
    d["ask"], bins=[0.8499, 0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94, 0.9501],
    right=True).astype(str)
d["width_bin"] = np.select(
    [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501,
     d["width"] <= 0.1001, d["width"] <= 0.2501],
    ["<=1c", "2c", "3-5c", "6-10c", "11-25c"], default=">25c")
# 9 ticker-dates appear with both sides in the 85-95 extract (both ask 0.91, width 0.82)
d["paired_both"] = d.groupby(["kalshi_ticker", "date"])["side"].transform("nunique") > 1

# holdout check
hold_u1 = d[d["date"] >= HOLDOUT_START]
d = d[d["date"] < HOLDOUT_START].copy()
print(f"U1 NCAAF kalshi85_95 pre-holdout rows={len(d)} dates={d['date'].nunique()} "
      f"games={d.groupby(['date','game']).ngroups} dates_range={d['date'].min()}..{d['date'].max()} "
      f"holdout_rows={len(hold_u1)}")
print(f"U1 overall hit={d['hit'].mean():.4f} ask={d['ask'].mean():.4f} mid={d['mid'].mean():.4f} "
      f"edge_ask={(d['hit'].mean()-d['ask'].mean())*100:+.2f}pp "
      f"edge_mid={(d['hit'].mean()-d['mid'].mean())*100:+.2f}pp")

# ---------------------------------------------------------------------------
# U2 = real distinct cfb legs (tiny; no holdout); HOLD status across all NCAAF inputs
# ---------------------------------------------------------------------------
r = pd.read_parquet(INP / "real_distinct_legs.parquet")
rc = r[r["sport"].astype(str).str.lower() == "cfb"].copy()
rc["placed_date"] = rc["placed_date"].astype(str)
rc_hold = rc[rc["placed_date"] >= HOLDOUT_START]

real_legs_ncaaf = 0
real_legs_hold = 0
if (INP / "real_legs_preholdout.jsonl").exists():
    with open(INP / "real_legs_preholdout.jsonl") as fh:
        for line in fh:
            rec = json.loads(line)
            if str(rec.get("sport", "")).lower() in ("ncaaf", "cfb"):
                real_legs_ncaaf += 1
                if str(rec.get("slate_date", "")) >= HOLDOUT_START:
                    real_legs_hold += 1
fs_sports = {}
fs_path = INP / "fs_parlay_legs.parquet"
if fs_path.exists():
    fscols = pd.read_parquet(fs_path, columns=["sport"])
    fs_sports = fscols["sport"].astype(str).value_counts().to_dict()
live_sports = {}
live_path = INP / "live_states_preholdout.jsonl"
if live_path.exists():
    with open(live_path) as fh:
        for line in fh:
            rec = json.loads(line)
            lg = str(rec.get("league", "")).lower()
            live_sports[lg] = live_sports.get(lg, 0) + 1

holdout_audit = dict(
    u1_kalshi85_95_holdout_rows=int(len(hold_u1)),
    u1_kalshi_max_date=str(d["date"].max()),
    u2_real_distinct_cfb_rows=int(len(rc)),
    u2_real_distinct_cfb_holdout_rows=int(len(rc_hold)),
    u2_real_distinct_cfb_max_date=str(rc["placed_date"].max()) if len(rc) else None,
    real_legs_preholdout_ncaaf_rows=int(real_legs_ncaaf),
    real_legs_preholdout_ncaaf_holdout_rows=int(real_legs_hold),
    fs_parlay_legs_sports=fs_sports,
    live_states_league_counts=live_sports,
)
print("HOLDOUT AUDIT:", json.dumps(holdout_audit, default=str))

# U2 ticket table (actual real tickets)
u2_tickets = []
for tk, g in rc.groupby("ticket"):
    implied = float(np.prod(g["price"].to_numpy(dtype=float)))
    u2_tickets.append(dict(
        ticket=tk, date=str(g["placed_date"].iloc[0]), n_legs=int(len(g)),
        hits=int(g["hit"].sum()), all_hit=int(g["hit"].min() == 1),
        implied=implied, payout=1.0 / implied if implied > 0 else np.nan,
        mean_price=float(g["price"].mean())))
u2_tickets_df = pd.DataFrame(u2_tickets)
u2_tickets_df.to_csv(WORK / "u2_real_cfb_tickets.csv", index=False)
print(f"U2 real cfb: legs={len(rc)} tickets={len(u2_tickets_df)} "
      f"all_hit={int(u2_tickets_df['all_hit'].sum())} hit_len={rc['hit'].mean():.4f} "
      f"price={rc['price'].mean():.4f} P0_tickets={u2_tickets_df['all_hit'].mean():.3f}")

# ---------------------------------------------------------------------------
# Reference slices (descriptive; overlap prior GB200-033 leg-level scan, not counted as new variants)
# ---------------------------------------------------------------------------
ref_rows = []
ref_rows.append(leg_stats(d, "all NCAAF kalshi 85-95 pregame", "reference_slice"))
for f in FLOORS_FULL:
    ref_rows.append(leg_stats(d[d["ask"] >= f], f"floor>={f:.2f}", "reference_slice"))
for v, g in d.groupby("ask_band", observed=True):
    ref_rows.append(leg_stats(g, f"ask_band={v}", "reference_slice"))
for v, g in d.groupby("width_bin", observed=True):
    ref_rows.append(leg_stats(g, f"width_bin={v}", "reference_slice"))
for v, g in d.groupby("side"):
    ref_rows.append(leg_stats(g, f"side={v}", "reference_slice"))
for v, g in d.groupby("stat_family"):
    ref_rows.append(leg_stats(g, f"stat_family={v}", "reference_slice"))
for (v1, v2), g in d.groupby(["stat_family", "side"]):
    ref_rows.append(leg_stats(g, f"stat_family={v1}|side={v2}", "reference_slice"))
for v, g in d.groupby("time_bin"):
    ref_rows.append(leg_stats(g, f"time_bin={v}", "reference_slice"))
for v, g in d.groupby("game_spread_bin"):
    if v == "na":
        continue
    ref_rows.append(leg_stats(g, f"game_spread_bin={v}", "reference_slice"))
for (v1, v2), g in d.groupby(["game_spread_bin", "side"]):
    if v1 == "na":
        continue
    ref_rows.append(leg_stats(g, f"game_spread_bin={v1}|side={v2}", "reference_slice"))
ref_rows.append(leg_stats(d[d["paired_both"]], "paired_both_quotes (same ticker both sides)", "reference_slice"))
ref_rows.append(leg_stats(d[d["pos"] != "na"], "pos!=na", "reference_slice"))
for v, g in d[d["pos"] != "na"].groupby("pos"):
    ref_rows.append(leg_stats(g, f"pos={v}", "reference_slice"))
ref_df = pd.DataFrame([x for x in ref_rows if x is not None])
ref_df.to_csv(WORK / "leg_reference.csv", index=False)
print(f"Reference slices: {len(ref_df)}")

# ---------------------------------------------------------------------------
# Formal leg rules (NEW / red-team) — every one is logged as a variant
# ---------------------------------------------------------------------------
clean_core_mask = ~((d["width"] > 0.05) | (d["stat_family"] == "Total") |
                    (d["side"] == "yes") | ((d["ask"] >= 0.89) & (d["ask"] <= 0.91)))

RULE_MASKS = {
    # --- red-team of GB200-033 published AVOID cells ---
    "RT01_AVOID_width>5c": d["width"] > 0.05,
    "RT02_AVOID_Total": d["stat_family"] == "Total",
    "RT03_AVOID_side=yes": d["side"] == "yes",
    "RT04_AVOID_ask_0.89_0.91": (d["ask"] >= 0.89) & (d["ask"] <= 0.91),
    "RT05_AVOID_Total_quote60m": (d["stat_family"] == "Total") & (d["time_bin"] == "60m"),
    "RT06_KEEP_ML_side=yes_quote46_75m": (d["stat_family"] == "ML") & (d["side"] == "yes") &
                                          (d["quote_minutes_before_start"].between(46, 75)),
    "RT07_KEEP_Total_ask0.93_0.95_quote16_45m": (d["stat_family"] == "Total") &
                                                  (d["ask"].between(0.93, 0.95)) &
                                                  (d["quote_minutes_before_start"].between(16, 45)),
    "RT08_narrow<=1c_prior_best_keep_adjacent": d["width"] <= 0.01,
    # --- NEW this refill: AVOID-complement clean core and high-ask refinements ---
    "N01_clean_core": clean_core_mask,
    "N02_clean_core_ask>=0.95": clean_core_mask & (d["ask"] >= 0.95),
    "N03_clean_core_ask>=0.94": clean_core_mask & (d["ask"] >= 0.94),
    "N04_narrow<=2c_ask>=0.93": (d["width"] <= 0.02) & (d["ask"] >= 0.93),
    "N05_narrow<=2c_ask>=0.95": (d["width"] <= 0.02) & (d["ask"] >= 0.95),
    "N06_ex_wide<=5c_ask>=0.95": (d["width"] <= 0.05) & (d["ask"] >= 0.95),
    "N07_notTotal_ask>=0.95": (d["stat_family"] != "Total") & (d["ask"] >= 0.95),
    "N08_side=no_ask>=0.95": (d["side"] == "no") & (d["ask"] >= 0.95),
    "N09_narrow<=2c_side=no": (d["width"] <= 0.02) & (d["side"] == "no"),
    "N10_narrow<=2c_notTotal": (d["width"] <= 0.02) & (d["stat_family"] != "Total"),
    "N11_narrow<=2c_side=no_notTotal": (d["width"] <= 0.02) & (d["side"] == "no") &
                                       (d["stat_family"] != "Total"),
    "N12_ask>=0.93_width<=2.5c": (d["ask"] >= 0.93) & (d["width"] <= 0.025),
    "N13_ask>=0.94_width<=2.5c": (d["ask"] >= 0.94) & (d["width"] <= 0.025),
    "N14_ask>=0.94_width<=1.5c": (d["ask"] >= 0.94) & (d["width"] <= 0.015),
    "N15_exclude_paired_wide_quotes": ~d["paired_both"],
    # --- red-team of GB200-033-R1 new KEEP cell, plus tightened variants ---
    "N16_RT_gsb8_14_side=no": (d["game_spread_bin"] == "8-14") & (d["side"] == "no"),
    "N17_gsb8_14_side=no_narrow<=2c": (d["game_spread_bin"] == "8-14") & (d["side"] == "no") &
                                      (d["width"] <= 0.02),
    "N18_gsb8_14_side=no_ask>=0.85_notTotal": (d["game_spread_bin"] == "8-14") & (d["side"] == "no") &
                                               (d["stat_family"] != "Total"),
    # --- quote-timing core variants (new) ---
    "N19_late<=45m_narrow<=2c_side=no": (d["quote_minutes_before_start"] <= 45) &
                                        (d["width"] <= 0.02) & (d["side"] == "no"),
    "N20_quote60m_narrow<=2c_side=no": (d["time_bin"] == "60m") & (d["width"] <= 0.02) &
                                       (d["side"] == "no"),
    "N21_ML_side=yes": (d["stat_family"] == "ML") & (d["side"] == "yes"),
    "N22_narrow<=2c_side=no_ask>=0.95": (d["width"] <= 0.02) & (d["side"] == "no") &
                                         (d["ask"] >= 0.95),
    # data-quality red-team: the paired 0.91/0.91 quotes themselves
    "RT09_paired_both_quotes": d["paired_both"],
}

rule_rows = []
for name, mask in RULE_MASKS.items():
    z = d[mask]
    if len(z) == 0:
        continue
    tier = "KEEP" if (z["hit"].mean() - z["ask"].mean()) > 0 else "AVOID"
    rec = leg_stats(z, name, "leg_rule", tier=tier)
    if rec:
        rule_rows.append(rec)
rule_df = pd.DataFrame(rule_rows)
rule_df["p_bonf"] = np.minimum(1.0, rule_df["p_value"].to_numpy() * len(rule_df))
rule_df["q_bh"] = bh_q(rule_df["p_value"].to_numpy())
rule_df["bh_pass"] = rule_df["q_bh"] <= BH_Q
rule_df["bonf_pass"] = rule_df["p_bonf"] <= BONF_ALPHA
rule_df["discovery_pass"] = rule_df["bh_pass"] & rule_df["bonf_pass"] & rule_df["fold_ok"]
rule_df["holdout_n"] = 0
rule_df["holdout_hit"] = np.nan
rule_df["holdout_price"] = np.nan
rule_df["verdict"] = np.where(rule_df["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
rule_df = rule_df.sort_values("p_value").reset_index(drop=True)
rule_df.to_csv(WORK / "leg_rules.csv", index=False)
print(f"Leg rules: {len(rule_df)}; BH pass={int(rule_df['bh_pass'].sum())} "
      f"Bonf pass={int(rule_df['bonf_pass'].sum())} discovery_pass={int(rule_df['discovery_pass'].sum())}")
print(rule_df[["rule", "tier", "n", "hit", "ask", "edge", "edge_mid", "p_value", "q_bh", "folds_positive", "loso_min_pp", "loso_max_pp"]].head(12).round(4).to_string(index=False))

# ---------------------------------------------------------------------------
# Floor tests (base frontier diagnostic; logged)
# ---------------------------------------------------------------------------
floor_rows = []
for f in FLOORS_FULL:
    z = d[d["ask"] >= f]
    rec = leg_stats(z, f"floor>={f:.2f}", "floor_test", floor=f)
    if rec:
        floor_rows.append(rec)
floor_df = pd.DataFrame(floor_rows)
floor_df["holdout_n"] = 0
floor_df["verdict"] = np.where(floor_df["p_value"] <= 0.05, "NOT_CONFIRMED", "NOT_CONFIRMED")
floor_df.to_csv(WORK / "floor_tests.csv", index=False)
print(f"Floor tests: {len(floor_df)}")

# ---------------------------------------------------------------------------
# Gates (NEW ticket pools)
# ---------------------------------------------------------------------------
GATE_MASKS = {
    "all": pd.Series(True, index=d.index),
    "narrow<=2c": d["width"] <= 0.02,
    "narrow<=1c": d["width"] <= 0.01,
    "ex_wide<=5c": d["width"] <= 0.05,
    "notTotal": d["stat_family"] != "Total",
    "side=no": d["side"] == "no",
    "clean_core": clean_core_mask,
    "ask>=0.93&width<=2.5c": (d["ask"] >= 0.93) & (d["width"] <= 0.025),
    "gsb8_14_side=no": (d["game_spread_bin"] == "8-14") & (d["side"] == "no"),
    "exclude_paired": ~d["paired_both"],
    "w<=2c&side=no": (d["width"] <= 0.02) & (d["side"] == "no"),
}


def cluster_boot_p(z, B=B_FRONT, seed_offset=0):
    """Bootstrap hit rate p resampling date+game clusters."""
    g = z.groupby("cluster").agg(nn=("hit", "size"), h=("hit", "sum")).to_numpy(dtype=float)
    G = len(g)
    if G < 3:
        return None
    rng = np.random.default_rng(SEED + seed_offset)
    idx = rng.integers(0, G, size=(B, G))
    bn = g[:, 0][idx].sum(axis=1)
    bh = g[:, 1][idx].sum(axis=1)
    return bh / np.maximum(bn, 1.0)


# full-pool frontier (floor x K independence model)
front_rows = []
boot_cache = {}
for i, f in enumerate(FLOORS_FULL):
    z = d[d["ask"] >= f]
    p = float(z["hit"].mean())
    mu = float(z["ask"].mean())
    pb = cluster_boot_p(z, B=B_FRONT, seed_offset=100 + i)
    cp = cluster_z_p((z["hit"] - z["ask"]).to_numpy(), z["cluster"].to_numpy())
    fm = fold_metrics(z, p - mu)
    for K in K_FULL:
        p0 = p ** K
        if pb is not None:
            pzb = pb ** K
            lo = float(np.quantile(pzb, 0.05))
            hi = float(np.quantile(pzb, 0.95))
        else:
            lo = hi = np.nan
        payout_floor = (1.0 / f) ** K
        payout_mean = (1.0 / mu) ** K
        be_floor = f ** K
        be_mean = mu ** K
        front_rows.append(dict(
            kind="frontier_full", universe="U1_kalshi85_95_NCAAF", sport="NCAAF",
            rule=f"floor>={f:.2f}&K={K}", gate="all", floor=f, K=K,
            n_legs=int(len(z)), hits=int(z["hit"].sum()), hit=p, price=mu, mid=float(z["mid"].mean()),
            edge=p - mu, P_zero_indep=p0, P_zero_lo90=lo, P_zero_hi90=hi,
            payout_floor=payout_floor, payout_mean=payout_mean,
            break_even_prob_floor=be_floor, break_even_prob_mean=be_mean,
            gross_ev_multiple_floor=payout_floor * p0 - 1.0,
            gross_ev_multiple_mean=payout_mean * p0 - 1.0,
            edge_pp_floor=(p0 - be_floor) * 100.0,
            edge_pp_mean=(p0 - be_mean) * 100.0,
            p_value=cp["p_two"], p_pos=cp["p_pos"],
            q_bh=np.nan, p_bonf=np.nan, bh_pass=False, bonf_pass=False,
            folds_tested=fm["folds_tested"], folds_same_sign=fm["folds_same_sign"],
            folds_positive=fm["folds_positive"], fold_edges=fm["fold_edges"],
            n_games=int(z["game"].nunique()), n_dates=int(z["date"].nunique())))
front_df = pd.DataFrame(front_rows)
front_df.to_csv(WORK / "frontier_full.csv", index=False)
print(f"Full frontier cells: {len(front_df)}")

# gated frontier (gate x floor x K)
gfront_rows = []
for gi, (gname, gmask) in enumerate(GATE_MASKS.items()):
    gpool = d[gmask]
    for fi, f in enumerate(FLOORS_G):
        z = gpool[gpool["ask"] >= f]
        if len(z) < 5:
            continue
        p = float(z["hit"].mean())
        mu = float(z["ask"].mean())
        pb = cluster_boot_p(z, B=B_FRONT, seed_offset=1000 + 10 * gi + fi)
        cp = cluster_z_p((z["hit"] - z["ask"]).to_numpy(), z["cluster"].to_numpy())
        fm = fold_metrics(z, p - mu)
        for K in K_G:
            p0 = p ** K
            if pb is not None:
                pzb = pb ** K
                lo = float(np.quantile(pzb, 0.05))
                hi = float(np.quantile(pzb, 0.95))
            else:
                lo = hi = np.nan
            payout_floor = (1.0 / f) ** K
            payout_mean = (1.0 / mu) ** K
            be_floor = f ** K
            be_mean = mu ** K
            gfront_rows.append(dict(
                kind="frontier_gated", universe="U1_kalshi85_95_NCAAF", sport="NCAAF",
                rule=f"gate={gname}|floor>={f:.2f}|K={K}", gate=gname, floor=f, K=K,
                n_legs=int(len(z)), hits=int(z["hit"].sum()), hit=p, price=mu,
                mid=float(z["mid"].mean()), edge=p - mu,
                P_zero_indep=p0, P_zero_lo90=lo, P_zero_hi90=hi,
                payout_floor=payout_floor, payout_mean=payout_mean,
                break_even_prob_floor=be_floor, break_even_prob_mean=be_mean,
                gross_ev_multiple_floor=payout_floor * p0 - 1.0,
                gross_ev_multiple_mean=payout_mean * p0 - 1.0,
                edge_pp_floor=(p0 - be_floor) * 100.0,
                edge_pp_mean=(p0 - be_mean) * 100.0,
                p_value=cp["p_two"], p_pos=cp["p_pos"],
                q_bh=np.nan, p_bonf=np.nan, bh_pass=False, bonf_pass=False,
                folds_tested=fm["folds_tested"], folds_same_sign=fm["folds_same_sign"],
                folds_positive=fm["folds_positive"], fold_edges=fm["fold_edges"],
                n_games=int(z["game"].nunique()), n_dates=int(z["date"].nunique())))
gfront_df = pd.DataFrame(gfront_rows)
gfront_df.to_csv(WORK / "frontier_gated.csv", index=False)
print(f"Gated frontier cells: {len(gfront_df)}")

# ---------------------------------------------------------------------------
# Realized per-date tickets (deterministic construction, max one leg per game)
# ---------------------------------------------------------------------------
def build_tickets_all_k(pool, Ks, rank="top_ask"):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame()
    for date, g in pool.groupby("date", sort=True):
        if rank == "top_ask":
            gg = g.sort_values(["ask", "kalshi_ticker", "side"], ascending=[False, True, True])
        elif rank == "top_mid":
            gg = g.sort_values(["mid", "ask", "kalshi_ticker", "side"],
                               ascending=[False, False, True, True])
        elif rank == "tightest":
            gg = g.sort_values(["width", "ask", "kalshi_ticker", "side"],
                               ascending=[True, False, True, True])
        elif rank == "bottom_ask":
            gg = g.sort_values(["ask", "kalshi_ticker", "side"], ascending=[True, True, True])
        else:
            raise ValueError(rank)
        gg = gg.drop_duplicates("game", keep="first")
        ng = len(gg)
        if ng == 0:
            continue
        asks = gg["ask"].to_numpy(dtype=float)
        mids = gg["mid"].to_numpy(dtype=float)
        hits = gg["hit"].to_numpy(dtype=int)
        for K in Ks:
            if ng < K:
                continue
            a = asks[:K]
            h = hits[:K]
            implied = float(np.prod(a))
            rows.append(dict(
                date=date, K=K, all_hit=int(h.min() == 1),
                misses=int((1 - h).sum()), implied=implied,
                payout=1.0 / implied if implied > 0 else np.nan,
                mean_ask=float(a.mean()), mean_mid=float(mids[:K].mean()),
                n_avail=int(ng)))
    return pd.DataFrame(rows)


def ticket_stats(t, B=B_TICKET):
    n = int(len(t))
    if n == 0:
        return None
    hits = int(t["all_hit"].sum())
    p0 = hits / n
    wlo, whi = wilson(hits, n)
    mean_imp = float(t["implied"].mean())
    median_pay = float(t["payout"].median())
    mean_pay = float(t["payout"].mean())
    ev = float((t["all_hit"] * t["payout"]).mean() - 1.0)
    vals = (t["all_hit"].to_numpy(dtype=float) * t["payout"].to_numpy(dtype=float) - 1.0)
    if n >= 3:
        rng = np.random.default_rng(SEED + sum(map(ord, str(n))) + int(hits) * 7 + 13)
        idx = rng.integers(0, n, size=(B, n))
        be = vals[idx].mean(axis=1)
        p_ev_pos = float((np.sum(be <= 0) + 1) / (B + 1))
        p_ev_two = float(min(1.0, 2.0 * min(p_ev_pos, 1.0 - p_ev_pos)))
    else:
        p_ev_pos = p_ev_two = 1.0
    # folds
    t2 = t.copy()
    t2["fold"] = np.select(
        [t2["date"] <= "2026-10-17", t2["date"] <= "2026-11-07"],
        [FOLDS[0], FOLDS[1]], default=FOLDS[2])
    fb = {}
    for f in FOLDS:
        zf = t2[t2["fold"] == f]
        if len(zf):
            fb[f] = dict(n=int(len(zf)), hits=int(zf["all_hit"].sum()),
                         p0=float(zf["all_hit"].mean()), implied=float(zf["implied"].mean()),
                         edge=float(zf["all_hit"].mean() - zf["implied"].mean()))
    tested = [f for f in fb if fb[f]["n"] >= 3]
    pos = int(sum(1 for f in tested if fb[f]["edge"] > 0))
    # leave-one-date-out P0
    dg = t.groupby("date").agg(n=("all_hit", "size"), h=("all_hit", "sum"))
    N = int(dg["n"].sum())
    H = float(dg["h"].sum())
    loso = []
    for _, rr in dg.iterrows():
        rn = N - int(rr["n"])
        if rn >= 3:
            loso.append((H - rr["h"]) / rn)
    loso_min = float(min(loso)) if loso else np.nan
    loso_max = float(max(loso)) if loso else np.nan
    # top-date hit share (share of all-hit tickets on the single most productive date)
    if hits > 0:
        top_share = float(dg["h"].max() / hits)
    else:
        top_share = 0.0
    fold_edges = ";".join(
        f"{f.split('_')[0]}:{fb[f]['p0']-fb[f]['implied']:+.3f}(n={fb[f]['n']})" for f in tested)
    return dict(
        n_tickets=n, hits=hits, hit=p0, price=mean_imp,
        mean_implied=mean_imp, median_payout=median_pay, mean_payout=mean_pay,
        ev_per_dollar=ev, edge_prob=p0 - mean_imp,
        wilson90_lo=wlo, wilson90_hi=whi,
        p_ev_pos=p_ev_pos, p_value=p_ev_two,
        folds_tested=len(tested), folds_positive=pos,
        fold_edges=fold_edges,
        loso_p0_min=loso_min, loso_p0_max=loso_max,
        top_date_hit_share=top_share,
        n_dates=int(t["date"].nunique()))


ticket_rows = []
# base ticket shapes: every gate x floor x K with top_ask ranking
for gi, (gname, gmask) in enumerate(GATE_MASKS.items()):
    gpool = d[gmask]
    for fi, f in enumerate(FLOORS_T):
        pool = gpool[gpool["ask"] >= f]
        if len(pool) == 0:
            continue
        tdf = build_tickets_all_k(pool, K_T, rank="top_ask")
        if tdf.empty:
            continue
        for K, tsub in tdf.groupby("K"):
            st = ticket_stats(tsub)
            if st is None:
                continue
            rec = dict(kind="ticket_shape", universe="U1_kalshi85_95_NCAAF", sport="NCAAF",
                       rule=f"gate={gname}|rank=top_ask|floor>={f:.2f}|K={K}",
                       gate=gname, rank="top_ask", floor=f, K=K, n_legs=int(len(pool)))
            rec.update(st)
            ticket_rows.append(rec)
# NEW ranking variants on selected gates
for gi, gname in enumerate(["all", "narrow<=2c", "clean_core"]):
    gpool = d[GATE_MASKS[gname]]
    for fi, f in enumerate(FLOORS_T):
        pool = gpool[gpool["ask"] >= f]
        if len(pool) == 0:
            continue
        for rank in ["top_mid", "tightest", "bottom_ask"]:
            tdf = build_tickets_all_k(pool, K_T, rank=rank)
            if tdf.empty:
                continue
            for K, tsub in tdf.groupby("K"):
                st = ticket_stats(tsub)
                if st is None:
                    continue
                rec = dict(kind="ticket_shape", universe="U1_kalshi85_95_NCAAF", sport="NCAAF",
                           rule=f"gate={gname}|rank={rank}|floor>={f:.2f}|K={K}",
                           gate=gname, rank=rank, floor=f, K=K, n_legs=int(len(pool)))
                rec.update(st)
                ticket_rows.append(rec)

ticket_df = pd.DataFrame(ticket_rows)
ticket_df.to_csv(WORK / "ticket_shapes.csv", index=False)
print(f"Ticket shapes: {len(ticket_df)}")

# ---------------------------------------------------------------------------
# Best frozen shape per payout target
# ---------------------------------------------------------------------------
best_rows = []
ind_all = pd.concat([front_df, gfront_df], ignore_index=True)
for target in PAYOUT_TARGETS:
    for basis, col in [("mean_price", "payout_mean"), ("floor_price", "payout_floor")]:
        cand = ind_all[(ind_all[col] >= target) & (ind_all["n_legs"] >= 50)].copy()
        if len(cand):
            cand = cand.sort_values(["P_zero_indep", "edge_pp_mean"], ascending=[False, False]).head(4)
            for _, rr in cand.iterrows():
                best_rows.append(dict(
                    source="independence", basis=basis, target=target,
                    rule=rr["rule"], gate=rr["gate"], floor=rr["floor"], K=int(rr["K"]),
                    n=rr["n_legs"], hit=rr["hit"], price=rr["price"],
                    P_zero=rr["P_zero_indep"], payout=rr[col],
                    ev_multiple=rr["gross_ev_multiple_floor"] if basis == "floor_price" else rr["gross_ev_multiple_mean"],
                    edge_pp=rr["edge_pp_floor"] if basis == "floor_price" else rr["edge_pp_mean"],
                    p_value=rr["p_value"]))
    cand_t = ticket_df[ticket_df["median_payout"] >= target].copy()
    if len(cand_t):
        for min_n in [10, 5]:
            c = cand_t[cand_t["n_tickets"] >= min_n].sort_values(
                ["hit", "ev_per_dollar"], ascending=[False, False]).head(5)
            for _, rr in c.iterrows():
                best_rows.append(dict(
                    source=f"realized_ticket_n>={min_n}", basis="observed", target=target,
                    rule=rr["rule"], gate=rr["gate"], floor=rr["floor"], K=int(rr["K"]),
                    n=rr["n_tickets"], hit=rr["hit"], price=rr["price"],
                    P_zero=rr["hit"], payout=rr["median_payout"],
                    ev_multiple=rr["ev_per_dollar"],
                    edge_pp=rr["edge_prob"] * 100.0, p_value=rr["p_value"]))
best_df = pd.DataFrame(best_rows)
best_df.to_csv(WORK / "best_shapes_by_payout.csv", index=False)
print(f"Best-shape candidates rows: {len(best_df)}")

# ---------------------------------------------------------------------------
# Red-team prior candidates: T2 unstable tie-break + prior 033/033-R1 cells
# ---------------------------------------------------------------------------
rt_rows = []
t2 = pd.read_csv(T2_W126)
t2k = t2[t2["src"] == "kalshi85_95"].copy()
if len(t2k):
    t2k["floor_v"] = t2k["cell"].str.extract(r"floor=([0-9.]+)")[0].astype(float)
    t2k["k_v"] = t2k["cell"].str.extract(r"k=(\d+)")[0].astype(int)
    for _, rr in t2k[(t2k["k_v"] == 15) &
                     (t2k["floor_v"].isin([0.805, 0.855, 0.885, 0.905, 0.925, 0.945]))].sort_values("floor_v").iterrows():
        fl = float(rr["floor_v"])
        pool = d[d["ask"] >= fl]
        # deterministic ticker-ascending tie break
        tdet = build_tickets_all_k(pool, [15], rank="top_ask")
        p0_det = float(tdet["all_hit"].mean()) if len(tdet) else np.nan
        # deterministic ticker-descending tie break
        rows_desc = []
        for date, g in pool.groupby("date", sort=True):
            gg = g.sort_values(["ask", "kalshi_ticker", "side"], ascending=[False, False, False])
            gg = gg.drop_duplicates("game", keep="first")
            if len(gg) >= 15:
                tt = gg.head(15)
                rows_desc.append(int(tt["hit"].min() == 1))
        p0_desc = float(np.mean(rows_desc)) if rows_desc else np.nan
        # random tie-order across equal asks, 25 seeds
        rand_p0 = []
        for s in range(25):
            rrng = np.random.default_rng(SEED + s + int(fl * 10000))
            rows_r = []
            for date, g in pool.groupby("date", sort=True):
                gg = g.assign(jit=rrng.random(len(g))).sort_values(
                    ["ask", "jit"], ascending=[False, False]).drop_duplicates("game", keep="first")
                if len(gg) >= 15:
                    tt = gg.head(15)
                    rows_r.append(int(tt["hit"].min() == 1))
            if rows_r:
                rand_p0.append(float(np.mean(rows_r)))
        rt_rows.append(dict(
            kind="redteam", rule=f"T2_w126_floor={fl:.3f}_K=15_tie_instability",
            n=int(rr["tickets"]), T2_reported_P0=float(rr["p_zero_miss"]),
            deterministic_P0=p0_det, deterministic_desc_P0=p0_desc,
            random_tie_min=min(rand_p0) if rand_p0 else np.nan,
            random_tie_max=max(rand_p0) if rand_p0 else np.nan,
            payout_median_T2=float(rr["median_payout_indep"]),
            note="T2 used pandas default unstable quicksort on tied asks; P0 varies with tie order"))
# T2 top descriptive cells red-teamed with deterministic build + folds/LOSO/p
t2_top = [
    ("floor=0.855|k=15|rank=price", 0.855, 15),
    ("floor=0.855|k=10|rank=price", 0.855, 10),
    ("floor=0.885|k=4|rank=price", 0.885, 4),
    ("floor=0.855|k=4|rank=price", 0.855, 4),
    ("floor=0.855|k=20|rank=price", 0.855, 20),
]
for label, fl, K in t2_top:
    pool = d[d["ask"] >= fl]
    tdf = build_tickets_all_k(pool, [K], rank="top_ask")
    st = ticket_stats(tdf) if len(tdf) else None
    if st:
        rt_rows.append(dict(
            kind="redteam", rule=f"T2_cell_rebuild:{label}",
            n=st["n_tickets"], hit=st["hit"], price=st["price"],
            median_payout=st["median_payout"], ev_per_dollar=st["ev_per_dollar"],
            p_value=st["p_value"], folds_positive=st["folds_positive"],
            folds_tested=st["folds_tested"], fold_edges=st["fold_edges"],
            loso_p0_min=st["loso_p0_min"], loso_p0_max=st["loso_p0_max"],
            top_date_hit_share=st["top_date_hit_share"],
            note="deterministic tie-break rebuild of T2 descriptive cell"))
# paired wide quote red-team
for lbl, z in [("all_rows", d), ("excluding_paired_both", d[~d["paired_both"]])]:
    rec = leg_stats(z, f"redteam_paired:{lbl}", "redteam")
    if rec:
        rt_rows.append(rec)
# 033-R1 candidate red-team rows
for name in ["N16_RT_gsb8_14_side=no", "N17_gsb8_14_side=no_narrow<=2c"]:
    z = d[RULE_MASKS[name]]
    rec = leg_stats(z, f"redteam_033R1:{name}", "redteam")
    if rec:
        rt_rows.append(rec)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(WORK / "redteam.csv", index=False)
print(f"Red-team rows: {len(rt_df)}")

# ---------------------------------------------------------------------------
# Unified variant ledger + multiplicity (self BH, Bonferroni, combined with 033/033-R1)
# ---------------------------------------------------------------------------
ledger_parts = []
for df_, cols_kind in [(rule_df, "leg_rule"), (floor_df, "floor_test"),
                       (front_df, "frontier_full"), (gfront_df, "frontier_gated"),
                       (ticket_df, "ticket_shape")]:
    x = df_.copy()
    x["ledger_kind"] = cols_kind
    x["p_value"] = pd.to_numeric(x["p_value"], errors="coerce")
    ledger_parts.append(x)
ledger = pd.concat(ledger_parts, ignore_index=True, sort=False)
# For frontier rows p_value is the leg-edge p (same repeated over K); ticket rows are bootstrap EV two-sided p.
p = ledger["p_value"].to_numpy(dtype=float)
ledger["q_bh_self"] = bh_q(p)
ledger["p_bonf_self"] = np.minimum(1.0, p * len(ledger))
# combined BH with prior 033 + 033-R1 variant p-values (read-only)
prior_p = []
try:
    prior_033 = pd.read_csv(PRIOR_033)
    prior_p.append(pd.to_numeric(prior_033["p_cluster"], errors="coerce").dropna().to_numpy())
except Exception as e:
    print("prior 033 ledger read issue:", e)
try:
    prior_033r1 = pd.read_csv(PRIOR_033R1)
    prior_p.append(pd.to_numeric(prior_033r1["p_cluster"], errors="coerce").dropna().to_numpy())
except Exception as e:
    print("prior 033-R1 ledger read issue:", e)
if prior_p:
    pp = np.concatenate(prior_p)
    m_prior = len(pp)
    q_all = bh_q(np.concatenate([pp, p]))
    ledger["q_bh_combined_with_033_033R1"] = q_all[m_prior:]
    ledger["n_prior_p_values"] = m_prior
else:
    ledger["q_bh_combined_with_033_033R1"] = np.nan
    ledger["n_prior_p_values"] = 0
ledger["bh_pass_self"] = ledger["q_bh_self"] <= BH_Q
ledger["bonf_pass_self"] = ledger["p_bonf_self"] <= BONF_ALPHA
ledger["bh_pass_combined"] = ledger["q_bh_combined_with_033_033R1"] <= BH_Q
ledger.to_csv(WORK / "variant_ledger.csv", index=False)
n_formal = len(ledger)

# Also write a jsonl version of the variant-level ledger (compact)
with open(WORK / "variant_ledger.jsonl", "w") as fh:
    for rec in ledger.to_dict("records"):
        fh.write(json.dumps({k: (None if (isinstance(v, float) and not np.isfinite(v)) else
                                   (v.item() if hasattr(v, "item") else v))
                             for k, v in rec.items()}, default=str) + "\n")

print(f"Ledger rows={n_formal} kinds={ledger['ledger_kind'].value_counts().to_dict()}")
print(f"Self BH pass={int(ledger['bh_pass_self'].sum())} Bonf pass={int(ledger['bonf_pass_self'].sum())} "
      f"Combined-BH pass={int(ledger['bh_pass_combined'].sum())}")

# Map GLOBAL full-ledger multiplicity back onto the leg-rule table (strict discovery gate:
# global BH q<=0.10 AND global Bonferroni <=0.05 AND fold-stable; CONFIRMED impossible with 0 holdout rows).
l_rule = ledger[ledger["ledger_kind"] == "leg_rule"].set_index("rule")
rule_df["q_bh_global"] = rule_df["rule"].map(l_rule["q_bh_self"])
rule_df["q_bh_combined_with_033_033R1"] = rule_df["rule"].map(l_rule["q_bh_combined_with_033_033R1"])
rule_df["p_bonf_global"] = rule_df["rule"].map(l_rule["p_bonf_self"])
rule_df["bh_pass_global"] = rule_df["q_bh_global"] <= BH_Q
rule_df["bonf_pass_global"] = rule_df["p_bonf_global"] <= BONF_ALPHA
rule_df["discovery_pass_global"] = rule_df["bh_pass_global"] & rule_df["bonf_pass_global"] & rule_df["fold_ok"]
rule_df["verdict"] = np.where(rule_df["discovery_pass_global"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
rule_df = rule_df.sort_values("p_value").reset_index(drop=True)
rule_df.to_csv(WORK / "leg_rules.csv", index=False)
# add discovery/verdict columns to ledger for leg rules and ticket shapes
ledger["discovery_pass_global"] = False
ledger["verdict"] = "NOT_CONFIRMED"
mask_lr = ledger["ledger_kind"] == "leg_rule"
vmap = rule_df.set_index("rule")[["discovery_pass_global", "verdict"]]
ledger.loc[mask_lr, "discovery_pass_global"] = ledger.loc[mask_lr, "rule"].map(vmap["discovery_pass_global"]).fillna(False)
ledger.loc[mask_lr, "verdict"] = ledger.loc[mask_lr, "rule"].map(vmap["verdict"]).fillna("NOT_CONFIRMED")
ledger.to_csv(WORK / "variant_ledger.csv", index=False)
print(f"Leg rules (global gate): BH pass={int(rule_df['bh_pass_global'].sum())} "
      f"Bonf pass={int(rule_df['bonf_pass_global'].sum())} "
      f"discovery_pass={int(rule_df['discovery_pass_global'].sum())}")
print(rule_df[rule_df['tier'] == 'KEEP'][['rule', 'n', 'hit', 'price', 'edge', 'p_value',
      'q_bh_global', 'p_bonf_global', 'folds_positive', 'discovery_pass_global', 'verdict']].round(4).to_string(index=False))

# ---------------------------------------------------------------------------
# Concise summaries for report
# ---------------------------------------------------------------------------
summary = dict(
    study="GB200-035-R1 C_frontier NCAAF refill pass 1",
    research_only=True,
    holdout=holdout_audit,
    universe_u1=dict(n=int(len(d)), dates=int(d["date"].nunique()),
                     games=int(d.groupby(["date", "game"]).ngroups),
                     date_min=str(d["date"].min()), date_max=str(d["date"].max()),
                     hit=float(d["hit"].mean()), ask=float(d["ask"].mean()),
                     mid=float(d["mid"].mean()),
                     edge_ask_pp=float((d["hit"].mean() - d["ask"].mean()) * 100),
                     edge_mid_pp=float((d["hit"].mean() - d["mid"].mean()) * 100),
                     paired_both_rows=int(d["paired_both"].sum())),
    universe_u2=dict(n_legs=int(len(rc)), tickets=int(len(u2_tickets_df)),
                     all_hit_tickets=int(u2_tickets_df["all_hit"].sum()),
                     dates=sorted(rc["placed_date"].unique().tolist()),
                     hit=float(rc["hit"].mean()), price=float(rc["price"].mean()),
                     p0_tickets=float(u2_tickets_df["all_hit"].mean())),
    variants=dict(
        reference_slices_not_counted=int(len(ref_df)),
        floor_tests=int(len(floor_df)),
        frontier_full_cells=int(len(front_df)),
        frontier_gated_cells=int(len(gfront_df)),
        ticket_shapes=int(len(ticket_df)),
        leg_rules=int(len(rule_df)),
        redteam_rows=int(len(rt_df)),
        formal_ledger_rows=int(n_formal),
        new_refill_variants=int(len(gfront_df) + len(ticket_df) + len(rule_df)),
        prior_t2_ncaaf_variants=24599,
        prior_033_variants=int(len(prior_033)) if "prior_033" in dir() else None,
        prior_033r1_variants=int(len(prior_033r1)) if "prior_033r1" in dir() else None,
        self_bh_pass=int(ledger["bh_pass_self"].sum()),
        self_bonf_pass=int(ledger["bonf_pass_self"].sum()),
        combined_bh_pass=int(ledger["bh_pass_combined"].sum()),
    ),
    leg_rules=rule_df[[
        "rule", "tier", "n", "hits", "hit", "price", "edge", "edge_mid", "p_value",
        "q_bh", "p_bonf", "q_bh_global", "p_bonf_global", "q_bh_combined_with_033_033R1",
        "bh_pass_global", "bonf_pass_global", "folds_positive", "folds_tested",
        "loso_min_pp", "loso_max_pp", "folds_same_sign", "fold_ok",
        "discovery_pass_global", "discovery_pass", "verdict"]].to_dict("records"),
    floor_tests=floor_df[[
        "rule", "n", "hits", "hit", "price", "mid", "edge", "edge_mid", "p_value", "p_pos",
        "folds_positive", "folds_tested", "loso_min_pp", "loso_max_pp"]].to_dict("records"),
    best_shapes=best_df.to_dict("records"),
    redteam=rt_df.to_dict("records"),
)
# top frontier cells by P0 at each target (text-friendly)
top_ind = []
for target in PAYOUT_TARGETS:
    for basis, col in [("mean_price", "payout_mean"), ("floor_price", "payout_floor")]:
        cand = ind_all[(ind_all[col] >= target) & (ind_all["n_legs"] >= 50)].sort_values(
            "P_zero_indep", ascending=False).head(8)
        top_ind.append(dict(target=target, basis=basis, rows=cand[[
            "rule", "gate", "floor", "K", "n_legs", "hit", "price", "P_zero_indep",
            "P_zero_lo90", "P_zero_hi90", col, "gross_ev_multiple_mean",
            "gross_ev_multiple_floor", "p_value", "folds_positive", "folds_tested"]].to_dict("records")))
summary["top_frontier_shapes_by_target"] = top_ind
# top realized ticket shapes by payout target
top_tix = []
for target in PAYOUT_TARGETS:
    c = ticket_df[(ticket_df["median_payout"] >= target) & (ticket_df["n_tickets"] >= 10)].sort_values(
        ["hit", "ev_per_dollar"], ascending=[False, False]).head(10)
    top_tix.append(dict(target=target, min_n=10, rows=c[[
        "rule", "gate", "rank", "floor", "K", "n_tickets", "hits", "hit", "price",
        "median_payout", "mean_payout", "ev_per_dollar", "p_value", "p_ev_pos",
        "folds_positive", "folds_tested", "loso_p0_min", "loso_p0_max",
        "top_date_hit_share"]].to_dict("records")))
summary["top_realized_ticket_shapes_by_target"] = top_tix
with open(WORK / "summary.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)
print("WROTE summary.json; done.")
