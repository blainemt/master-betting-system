#!/usr/bin/env python3
"""GB200-033-R1 refill pass 1: NCAAF A-band NEW variants + red-team of prior cells.

Research only. Reads derived extracts read-only. Writes only under
research/freebuff_runs/00_FBQ-GB200-033-R1_work/. Holdout (>=2026-12-28) scored
separately (none exist in NCAAF extracts).
"""
from __future__ import annotations

import json
import math
import os
import re
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
PRIOR_OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_033_work", "out")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R1_work")
os.makedirs(OUT, exist_ok=True)

MIN_N = 100
MIN_FOLD_N = 15
HOLDOUT_DATE = "2026-12-28"
HOLD_ADD = 0.10
ALPHA_BONF = 0.05


def norm_two_sided_p(z):
    if not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_test(diff, clusters):
    d = np.asarray(diff, dtype=float)
    n = len(d)
    if n == 0:
        return (float("nan"), 1.0, 0)
    s = pd.Series(d).groupby(np.asarray(clusters)).sum()
    g = len(s)
    total = float(np.sum(d))
    if g < 2:
        return (float("nan"), 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1)
    if var <= 0:
        return (float("nan"), 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, norm_two_sided_p(z), int(g))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def fold_of(d):
    if d <= "2026-10-17":
        return "F1_2026-08-27_to_10-17"
    if d <= "2026-11-07":
        return "F2_2026-10-20_to_11-07"
    return "F3_2026-11-10_to_11-28"


def base_stats(sub, cluster_col="cluster", fold_col="fold"):
    n = int(len(sub))
    hits = float(sub["hit"].sum())
    hit = hits / n if n else np.nan
    price = float(sub["price"].mean()) if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    diff = sub["hit"].to_numpy() - sub["price"].to_numpy()
    z, p, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    fold_info = {}
    for f in sorted(sub[fold_col].dropna().unique()):
        fs = sub[sub[fold_col] == f]
        if len(fs) == 0:
            continue
        fh = float(fs["hit"].mean())
        fp = float(fs["price"].mean())
        fold_info[f] = {"n": int(len(fs)), "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in fold_info if fold_info[f]["n"] >= MIN_FOLD_N]
    same = int(sum(1 for f in tested if np.sign(fold_info[f]["edge"]) == np.sign(edge))) if n else 0
    rec = {
        "n": n, "hits": hits, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi, "edge_wilson_lo": wlo - price if n else np.nan,
        "clusters": ng, "games": int(sub["game"].nunique()),
        "dates": int(sub["date"].nunique()),
        "z_cluster": z, "p_cluster": p,
        "folds": fold_info,
        "fold_edges": ";".join(
            f"{f}:{fold_info[f]['edge']:+.4f}(n={fold_info[f]['n']})" for f in sorted(fold_info)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": (len(tested) >= 2) and (same == len(tested)),
    }
    if "mid" in sub.columns:
        rec["mid"] = float(sub["mid"].mean())
        rec["bid"] = float(sub["bid"].mean())
        rec["edge_mid"] = float(sub["hit"].mean() - sub["mid"].mean())
        rec["edge_bid"] = float(sub["hit"].mean() - sub["bid"].mean())
    return rec


# ---------------------------------------------------------------------------
# Load NCAAF kalshi 85-95 pregame universe
# ---------------------------------------------------------------------------
k = pd.read_csv(os.path.join(BASE, "inputs", "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["dt"] = pd.to_datetime(d["date"])
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["price"] = d["ask"]
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d = d[d["price"].notna() & d["hit"].notna()].copy()

# holdout split (none expected)
hold = d[d["date"] >= HOLDOUT_DATE].copy()
d = d[d["date"] < HOLDOUT_DATE].copy()

# ticker parsing
d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
def team_pos(row):
    gc = str(row["gamecode"])
    tm = str(row["team_tok"])
    if row["stat_family"] == "Total" or not tm:
        return "na"
    if gc.startswith(tm):
        return "away"   # first token in game code
    if gc.endswith(tm):
        return "home"   # second token in game code
    return "other"
d["pos"] = d.apply(team_pos, axis=1)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")

# game-level features: spread line and total line per (date, gamecode)
sp = d[d["stat_family"] == "Spread"].groupby(["date", "gamecode"])["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby(["date", "gamecode"])["leg_line"].max()
d["game_spread"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(sp)
d["game_total"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(tt)
# fallback for spread rows where missing
d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[
    d["stat_family"] == "Spread", "game_spread"].fillna(
        d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[
    d["stat_family"] == "Total", "game_total"].fillna(
        d.loc[d["stat_family"] == "Total", "leg_line"])
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["cluster"] = d["date"] + "|" + d["game"].astype(str)
d["fold"] = d["date"].map(fold_of)

# categorical features (new ones are not in prior grid)
d["stat_family"] = d["stat_family"].astype(str)
d["leg_type"] = d["leg_type"].astype(str)
d["side"] = d["side"].astype(str)
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001],
                       right=False, labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)",
                                           "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
t = d["quote_minutes_before_start"]
d["time_exact"] = np.select(
    [t <= 15, t == 30, t == 45, t == 60, t >= 90],
    ["15m", "30m", "45m", "60m", "90m+"], default="other")
d["width_fine"] = np.select(
    [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501,
     d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
    ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
d["rel_width"] = d["width"] / d["ask"]
d["rel_width_bin"] = pd.cut(d["rel_width"], bins=[-0.001, 0.02, 0.05, 0.15, 1.0],
                            right=True, labels=["<=2%", "2-5%", "5-15%", ">15%"]).astype(str)
d["bid_bin"] = pd.cut(d["bid"], bins=[-0.001, 0.50, 0.70, 0.85, 1.0],
                      right=True, labels=["<0.50", "0.50-0.70", "0.70-0.85", ">=0.85"]).astype(str)
d["month_phase"] = np.select(
    [d["date"] <= "2026-09-30", d["date"] <= "2026-10-31"],
    ["Aug-Sep", "Oct"], default="Nov")
d["dow_bin"] = np.select(
    [d["dt"].dt.dayofweek == 5, d["dt"].dt.dayofweek == 4],
    ["Sat", "Fri"], default="other")
d["game_spread_bin"] = pd.Series("na", index=d.index)
gs = d["game_spread"]
d.loc[gs.notna(), "game_spread_bin"] = pd.cut(
    gs[gs.notna()], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
d["game_total_bin"] = pd.Series("na", index=d.index)
gt = d["game_total"]
d.loc[gt.notna(), "game_total_bin"] = pd.cut(
    gt[gt.notna()], bins=[0, 45, 55, 65, 1000], right=True,
    labels=["<=45", "46-55", "56-65", ">65"]).astype(str)
d["games_on_date"] = d.groupby("date")["gamecode"].transform("nunique")
d["slate_bin"] = pd.cut(d["games_on_date"], bins=[0, 3, 12, 1000], right=True,
                        labels=["<=3", "4-12", ">12"]).astype(str)
d["rows_in_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")
d["legs_game_bin"] = pd.cut(d["rows_in_game"], bins=[0, 4, 10, 1000], right=True,
                            labels=["<=4", "5-10", ">10"]).astype(str)
# paired quote flag (same ticker/date/quote time has both sides)
g = d.groupby(["kalshi_ticker", "date", "quote_minutes_before_start"])["side"].nunique()
pair_keys = set(g[g > 1].index)
d["paired"] = [(r.kalshi_ticker, r.date, r.quote_minutes_before_start) in pair_keys
               for r in d.itertuples()]

print("NCAAF rows pre-holdout:", len(d), "holdout rows:", len(hold))
print("dates:", d["date"].min(), "..", d["date"].max(), "n_dates", d["date"].nunique(),
      "games", d["gamecode"].nunique())
print("pos:", d["pos"].value_counts().to_dict())
print("time_exact:", d["time_exact"].value_counts().to_dict())
print("width_fine:", d["width_fine"].value_counts().to_dict())
print("paired rows:", int(d["paired"].sum()))

# ---------------------------------------------------------------------------
# NEW variant grid (features not used in prior 336-variant scan)
# ---------------------------------------------------------------------------
singles = [["time_exact"], ["width_fine"], ["rel_width_bin"], ["bid_bin"],
           ["month_phase"], ["dow_bin"], ["pos"], ["game_spread_bin"],
           ["game_total_bin"], ["slate_bin"], ["legs_game_bin"]]
pairs = [
    ["time_exact", "stat_family"], ["time_exact", "side"], ["time_exact", "width_fine"],
    ["time_exact", "ask_band"], ["time_exact", "pos"], ["time_exact", "month_phase"],
    ["time_exact", "dow_bin"], ["time_exact", "game_spread_bin"],
    ["time_exact", "game_total_bin"], ["time_exact", "slate_bin"],
    ["width_fine", "stat_family"], ["width_fine", "side"], ["width_fine", "ask_band"],
    ["width_fine", "pos"], ["width_fine", "month_phase"],
    ["month_phase", "stat_family"], ["month_phase", "side"], ["month_phase", "ask_band"],
    ["dow_bin", "stat_family"], ["dow_bin", "side"],
    ["pos", "stat_family"], ["pos", "side"], ["pos", "ask_band"],
    ["game_spread_bin", "stat_family"], ["game_spread_bin", "side"],
    ["game_total_bin", "stat_family"], ["game_total_bin", "side"],
    ["slate_bin", "stat_family"], ["legs_game_bin", "stat_family"],
    ["rel_width_bin", "stat_family"], ["rel_width_bin", "side"],
    ["bid_bin", "stat_family"], ["bid_bin", "side"],
]
triples = [
    ["time_exact", "stat_family", "side"],
    ["time_exact", "stat_family", "width_fine"],
    ["time_exact", "stat_family", "ask_band"],
    ["time_exact", "side", "width_fine"],
    ["time_exact", "side", "ask_band"],
    ["time_exact", "stat_family", "pos"],
    ["time_exact", "stat_family", "month_phase"],
    ["stat_family", "side", "width_fine"],
    ["stat_family", "ask_band", "width_fine"],
    ["pos", "stat_family", "side"],
    ["month_phase", "stat_family", "side"],
    ["game_spread_bin", "stat_family", "side"],
    ["rel_width_bin", "stat_family", "side"],
    ["bid_bin", "stat_family", "side"],
    ["time_exact", "ask_band", "width_fine"],
    ["dow_bin", "stat_family", "side"],
]
quads = [
    ["time_exact", "stat_family", "side", "width_fine"],
    ["time_exact", "stat_family", "side", "ask_band"],
    ["stat_family", "side", "width_fine", "ask_band"],
    ["time_exact", "stat_family", "width_fine", "ask_band"],
    ["pos", "stat_family", "side", "time_exact"],
    ["month_phase", "stat_family", "side", "width_fine"],
    ["game_spread_bin", "stat_family", "side", "width_fine"],
    ["time_exact", "stat_family", "side", "pos"],
]
combos = singles + pairs + triples + quads

rows = []
skipped = 0
for combo in combos:
    sub_all = d.copy()
    # drop rows where categorical feature is 'na' (not applicable)
    for c in combo:
        if c in ("game_spread_bin", "game_total_bin", "pos"):
            sub_all = sub_all[sub_all[c] != "na"]
    if len(sub_all) == 0:
        continue
    grouped = sub_all.groupby(combo, observed=True, dropna=True)
    for key, sub in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) == "na" for v in key):
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        if len(sub) < MIN_N:
            skipped += 1
            continue
        rec = {"universe": "kalshi85_95_NCAAF",
               "family": "R1_new_grid",
               "cell": cell, "depth": len(combo),
               "rule_features": ",".join(combo),
               "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID"}
        rec.update(base_stats(sub))
        rows.append(rec)

# Named red-team / explicit rules (NEW combinations) evaluated and logged too
NAMED = [
    ("named:ML|time_exact=60m", 'stat_family=="ML" and time_exact=="60m"'),
    ("named:ML|time_exact=30m", 'stat_family=="ML" and time_exact=="30m"'),
    ("named:ML|side=yes|time_exact=60m",
     'stat_family=="ML" and side=="yes" and time_exact=="60m"'),
    ("named:ML|side=no|time_exact=60m",
     'stat_family=="ML" and side=="no" and time_exact=="60m"'),
    ("named:ML|time_exact=60m|width_fine<=2c",
     'stat_family=="ML" and time_exact=="60m" and width_fine.isin(["<=1c","2c"])'),
    ("named:ML|time_exact=60m|ask_band<=0.91",
     'stat_family=="ML" and time_exact=="60m" and ask<=0.91'),
    ("named:ML|time_exact=30m|width_fine<=2c",
     'stat_family=="ML" and time_exact=="30m" and width_fine.isin(["<=1c","2c"])'),
    ("named:Spread|time_exact=60m|width_fine<=1c",
     'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c"'),
    ("named:Spread|side=no|time_exact=60m|width_fine<=1c",
     'stat_family=="Spread" and side=="no" and time_exact=="60m" and width_fine=="<=1c"'),
    ("named:Spread|side=no|width_fine<=1c|ask_band<=0.91",
     'stat_family=="Spread" and side=="no" and width_fine=="<=1c" and ask<=0.91'),
    ("named:Spread|side=no|width_fine<=2c",
     'stat_family=="Spread" and side=="no" and width_fine.isin(["<=1c","2c"])'),
    ("named:Total|time_exact=60m",
     'stat_family=="Total" and time_exact=="60m"'),
    ("named:Total|time_exact=60m|side=no",
     'stat_family=="Total" and time_exact=="60m" and side=="no"'),
    ("named:Total|time_exact=60m|side=no|width_fine<=1c",
     'stat_family=="Total" and time_exact=="60m" and side=="no" and width_fine=="<=1c"'),
    ("named:Total|time_exact=30m",
     'stat_family=="Total" and time_exact=="30m"'),
    ("named:Total|width_fine=6-10c", 'stat_family=="Total" and width_fine=="6-10c"'),
    ("named:Total|width_fine=11-25c", 'stat_family=="Total" and width_fine=="11-25c"'),
    ("named:Total|width_fine>25c", 'stat_family=="Total" and width_fine==">25c"'),
    ("named:width_fine=>5c_excl_Total",
     'width_fine.isin(["6-10c","11-25c",">25c"]) and stat_family!="Total"'),
    ("named:core_narrow_side_no_nonTotal",
     'width_fine=="<=1c" and side=="no" and stat_family!="Total"'),
    ("named:core_narrow_60m_nonTotal",
     'width_fine=="<=1c" and time_exact=="60m" and stat_family!="Total"'),
    ("named:core_narrow_60m_side_no_nonTotal",
     'width_fine=="<=1c" and time_exact=="60m" and side=="no" and stat_family!="Total"'),
    ("named:keep_ML60_or_Spread_no_narrow",
     '(stat_family=="ML" and time_exact=="60m") or (stat_family=="Spread" and side=="no" and width_fine=="<=1c" and time_exact=="60m")'),
]
existing = set(r["cell"] for r in rows)
for nm, expr in NAMED:
    if nm in existing:
        continue
    sub = d.query(expr).copy()
    if len(sub) == 0:
        continue
    rec = {"universe": "kalshi85_95_NCAAF", "family": "R1_named",
           "cell": nm, "depth": 2, "rule_features": "named",
           "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID"}
    rec.update(base_stats(sub))
    rows.append(rec)

led = pd.DataFrame(rows)
# drop duplicate cells if any
led = led.drop_duplicates(subset=["cell"]).reset_index(drop=True)
m_new = len(led)
led["q_bh_new"] = bh_q(led["p_cluster"].to_numpy())
led["p_bonf_new"] = np.minimum(1.0, led["p_cluster"].to_numpy() * m_new)
# combined BH with prior 336 variants
prior_path = os.path.join(PRIOR_OUT, "ledger_kalshi85_95_NCAAF.csv")
prior_m = 0
if os.path.exists(prior_path):
    prior = pd.read_csv(prior_path)
    prior_m = len(prior)
    pp = np.concatenate([prior["p_cluster"].to_numpy(),
                         led["p_cluster"].to_numpy()])
    q_all = bh_q(pp)
    led["q_bh_combined"] = q_all[prior_m:]
else:
    led["q_bh_combined"] = led["q_bh_new"]
led["bh_pass_new"] = led["q_bh_new"] <= HOLD_ADD
led["bh_pass_combined"] = led["q_bh_combined"] <= HOLD_ADD
led["bonf_pass"] = led["p_bonf_new"] <= ALPHA_BONF
led["discovery_pass"] = led["bh_pass_new"] & led["bh_pass_combined"] & led["bonf_pass"] & led["fold_ok"]
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
led = led.sort_values(["p_cluster", "n"], ascending=[True, False])
led.to_csv(os.path.join(OUT, "ledger_new_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Reference slices incl. overall vs ask and vs mid
# ---------------------------------------------------------------------------
def slice_stats(sub, name):
    if len(sub) == 0:
        return None
    rec = {"slice": name}
    rec.update(base_stats(sub))
    return rec

refs = [slice_stats(d, "ALL NCAAF kalshi 85-95 ask pregame pre-holdout")]
for col in ["stat_family", "side", "ask_band", "time_exact", "width_fine",
            "month_phase", "dow_bin", "pos", "fold"]:
    for v, sub in d.groupby(col):
        if str(v) == "na":
            continue
        rec = slice_stats(sub, f"{col}={v}")
        if rec:
            refs.append(rec)
# quote width x stat_family reference
for (fam, w), sub in d.groupby(["stat_family", "width_fine"]):
    if len(sub) >= 50:
        refs.append(slice_stats(sub, f"stat_family={fam}|width_fine={w}"))
refs = [r for r in refs if r]
pd.DataFrame(refs).to_csv(os.path.join(OUT, "reference_slices_NCAAF_R1.csv"), index=False)

# ---------------------------------------------------------------------------
# RED-TEAM of prior top candidates: vs ask, vs mid, vs bid, fades
# ---------------------------------------------------------------------------
REDTEAM = [
    ("PRIOR_AVOID_width>5c", 'width_fine.isin(["6-10c","11-25c",">25c"])'),
    ("PRIOR_AVOID_Total", 'stat_family=="Total"'),
    ("PRIOR_AVOID_Total|side=yes", 'stat_family=="Total" and side=="yes"'),
    ("PRIOR_AVOID_side=yes", 'side=="yes"'),
    ("PRIOR_AVOID_side=yes|width>5c",
     'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"])'),
    ("PRIOR_AVOID_Total|side=yes|width>5c",
     'stat_family=="Total" and side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"])'),
    ("PRIOR_AVOID_ask_0.89_0.91", 'ask_band=="[0.89,0.91)"'),
    ("PRIOR_AVOID_Total|time_46_75m",
     'stat_family=="Total" and quote_minutes_before_start>45 and quote_minutes_before_start<=75'),
    ("PRIOR_AVOID_Total_line<=45",
     'stat_family=="Total" and leg_line<=45'),
    ("PRIOR_AVOID_Spread", 'stat_family=="Spread"'),
    ("PRIOR_AVOID_ML", 'stat_family=="ML"'),
    ("PRIOR_KEEP_ML|side=yes|time_46_75m",
     'stat_family=="ML" and side=="yes" and quote_minutes_before_start>45 and quote_minutes_before_start<=75'),
    ("PRIOR_KEEP_ML|time_46_75m",
     'stat_family=="ML" and quote_minutes_before_start>45 and quote_minutes_before_start<=75'),
    ("PRIOR_KEEP_Total|ask0.93_0.95|time_16_45m",
     'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>15 and quote_minutes_before_start<=45'),
    ("PRIOR_LEASTBAD_narrow<=1c", 'width_fine=="<=1c"'),
    ("NEW_ML|time60m", 'stat_family=="ML" and time_exact=="60m"'),
    ("NEW_ML|side=yes|time60m",
     'stat_family=="ML" and side=="yes" and time_exact=="60m"'),
    ("NEW_ML|time30m", 'stat_family=="ML" and time_exact=="30m"'),
    ("NEW_Spread|time30m", 'stat_family=="Spread" and time_exact=="30m"'),
    ("NEW_Spread|time60m", 'stat_family=="Spread" and time_exact=="60m"'),
    ("NEW_Total|time60m", 'stat_family=="Total" and time_exact=="60m"'),
    ("NEW_Total|time30m", 'stat_family=="Total" and time_exact=="30m"'),
    ("NEW_Spread|side=yes", 'stat_family=="Spread" and side=="yes"'),
    ("NEW_Spread|side=no", 'stat_family=="Spread" and side=="no"'),
    ("NEW_narrow_60m", 'width_fine=="<=1c" and time_exact=="60m"'),
    ("NEW_narrow_60m_side_no_nonTotal",
     'width_fine=="<=1c" and time_exact=="60m" and side=="no" and stat_family!="Total"'),
    ("NEW_ML_60m|width<=2c", 'stat_family=="ML" and time_exact=="60m" and width_fine.isin(["<=1c","2c"])'),
    ("NEW_ML_60m|ask<=0.91", 'stat_family=="ML" and time_exact=="60m" and ask<=0.91'),
    ("NEW_ML_60m|side=no", 'stat_family=="ML" and time_exact=="60m" and side=="no"'),
    ("NEW_Spread_no_narrow60m",
     'stat_family=="Spread" and side=="no" and width_fine=="<=1c" and time_exact=="60m"'),
    ("NEW_Home_ML", 'stat_family=="ML" and pos=="home"'),
    ("NEW_Away_ML", 'stat_family=="ML" and pos=="away"'),
]
rt_rows = []
for nm, expr in REDTEAM:
    sub = d.query(expr).copy()
    if len(sub) == 0:
        continue
    rec = {"redteam": nm, "mask": expr}
    rec.update(base_stats(sub))
    # jackknife stability for small/KEEP candidates: min edge leaving one date out
    if len(sub) >= 30:
        dates = sorted(sub["date"].unique())
        if len(dates) > 1:
            ed = []
            for dt in dates:
                s2 = sub[sub["date"] != dt]
                ed.append(float(s2["hit"].mean() - s2["price"].mean()))
            rec["loo_date_edge_min"] = float(min(ed))
            rec["loo_date_edge_max"] = float(max(ed))
            rec["loo_dates_positive"] = int(sum(1 for x in ed if x > 0))
            rec["n_dates"] = len(dates)
    rt_rows.append(rec)
rt = pd.DataFrame(rt_rows)
rt.to_csv(os.path.join(OUT, "redteam_NCAAF_R1.csv"), index=False)

# ---------------------------------------------------------------------------
# Real distinct cfb universe red-team (52 rows, small)
# ---------------------------------------------------------------------------
r = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
rb = r[r["sport"].astype(str).str.lower() == "cfb"].copy()
rb["price"] = pd.to_numeric(rb["price"], errors="coerce")
rb["hit"] = pd.to_numeric(rb["hit"], errors="coerce")
rb["date"] = rb["placed_date"].astype(str)
rb = rb[rb["price"].notna() & rb["hit"].notna()].copy()
rb_band = rb[(rb["price"] >= 0.80) & (rb["price"] < 0.95)].copy()
rb_band["cluster"] = rb_band["date"] + "|" + rb_band["game_key"].astype(str)
rb_band["fold"] = np.where(rb_band["date"] <= "2026-11-30", "F1_nov", "F2_dec")
rb_band["has_model_p"] = rb_band["model_p"].notna()
rb_band["gap_pos"] = (rb_band["model_p"] - rb_band["price"]) > 0
real_summary = {
    "n_cfb_total": int(len(rb)),
    "n_band_80_95": int(len(rb_band)),
    "n_holdout_ge_2026_12_28": int((rb["date"] >= HOLDOUT_DATE).sum()),
    "dates": sorted(rb_band["date"].unique().tolist()),
    "games": int(rb_band["game_key"].nunique()),
    "hit": float(rb_band["hit"].mean()) if len(rb_band) else None,
    "price": float(rb_band["price"].mean()) if len(rb_band) else None,
    "model_p_nonnull": int(rb_band["model_p"].notna().sum()),
    "cal_p_nonnull": int(rb_band["cal_p"].notna().sum()),
    "by_mtype": [],
}
for mt, sub in rb_band.groupby("mtype"):
    real_summary["by_mtype"].append({
        "mtype": str(mt), "n": int(len(sub)),
        "hit": float(sub["hit"].mean()), "price": float(sub["price"].mean()),
        "edge": float(sub["hit"].mean() - sub["price"].mean()),
        "games": int(sub["game_key"].nunique()), "dates": int(sub["date"].nunique())})
if rb_band["model_p"].notna().sum() >= 10:
    s = rb_band[rb_band["model_p"].notna()]
    real_summary["with_model_p"] = {
        "n": int(len(s)), "hit": float(s["hit"].mean()),
        "price": float(s["price"].mean()), "model_p": float(s["model_p"].mean()),
        "edge_vs_price": float(s["hit"].mean() - s["price"].mean()),
    }

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
top_new = led.head(25).to_dict(orient="records")
keep_new = led[led["tier"] == "KEEP"].sort_values("p_cluster").head(20).to_dict(orient="records")
avoid_new = led[led["tier"] == "AVOID"].sort_values("p_cluster").head(20).to_dict(orient="records")
summary = {
    "study": "GB200-033-R1 refill pass 1 NCAAF A_band_situations",
    "research_only": True,
    "universe": {
        "n": int(len(d)), "dates": int(d["date"].nunique()),
        "games": int(d["gamecode"].nunique()),
        "clusters": int(d["cluster"].nunique()),
        "date_min": d["date"].min(), "date_max": d["date"].max(),
        "hit": float(d["hit"].mean()), "ask": float(d["ask"].mean()),
        "mid": float(d["mid"].mean()), "bid": float(d["bid"].mean()),
        "edge_vs_ask": float(d["hit"].mean() - d["ask"].mean()),
        "edge_vs_mid": float(d["hit"].mean() - d["mid"].mean()),
        "holdout_rows_ge_2026_12_28": int(len(hold)),
    },
    "prior_variants": int(prior_m),
    "new_variants_evaluated": int(m_new),
    "skipped_small_cells": int(skipped),
    "min_n": MIN_N,
    "bh_q": HOLD_ADD,
    "bonferroni_alpha": ALPHA_BONF,
    "new_bh_pass": int(led["bh_pass_new"].sum()),
    "new_bh_combined_pass": int(led["bh_pass_combined"].sum()),
    "new_bonf_pass": int(led["bonf_pass"].sum()),
    "new_fold_ok": int(led["fold_ok"].sum()),
    "new_discovery_pass": int(led["discovery_pass"].sum()),
    "new_keep_total": int((led["tier"] == "KEEP").sum()),
    "new_avoid_total": int((led["tier"] == "AVOID").sum()),
    "new_keep_discovery_pass": int(((led["tier"] == "KEEP") & led["discovery_pass"]).sum()),
    "new_avoid_discovery_pass": int(((led["tier"] == "AVOID") & led["discovery_pass"]).sum()),
    "holdout_note": "No NCAAF rows dated/placed on or after 2026-12-28 in either extract; holdout n=0.",
    "top_new": top_new,
    "top_keep": keep_new,
    "top_avoid": avoid_new,
    "real_cfb": real_summary,
}
with open(os.path.join(OUT, "summary_NCAAF_R1.json"), "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

print("\nNEW variants:", m_new, "bh_new:", summary["new_bh_pass"],
      "bh_comb:", summary["new_bh_combined_pass"], "bonf:", summary["new_bonf_pass"],
      "fold_ok:", summary["new_fold_ok"], "discovery:", summary["new_discovery_pass"])
print("KEEP discovery pass:", summary["new_keep_discovery_pass"],
      "AVOID discovery pass:", summary["new_avoid_discovery_pass"])
print("\nTop 15 new variants by p_cluster:")
cols = ["cell", "n", "hit", "price", "edge", "edge_mid", "folds_tested",
        "folds_same_sign", "p_cluster", "q_bh_new", "q_bh_combined", "bonf_pass",
        "discovery_pass", "verdict"]
print(led.head(15)[cols].to_string(index=False))
print("\nTop KEEP by p_cluster:")
if len(led[led["tier"] == "KEEP"]):
    print(led[led["tier"] == "KEEP"].head(12)[cols].to_string(index=False))
print("\nRed-team (ask vs mid):")
print(rt[["redteam", "n", "hit", "price", "edge", "mid", "edge_mid",
          "folds_tested", "folds_same_sign", "p_cluster"]].to_string(index=False))
