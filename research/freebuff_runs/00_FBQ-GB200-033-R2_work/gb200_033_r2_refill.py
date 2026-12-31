#!/usr/bin/env python3
"""GB200-033-R2 refill pass 2: NCAAF A_band_situations NEW variants + R1 red-team.

Research only. Reads derived extracts read-only. Writes only under
research/freebuff_runs/00_FBQ-GB200-033-R2_work/. No holdout rows exist in the
official NCAAF extracts; frozen rules are scored separately on the supplemental
one-game export by score_holdout_R2.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
PRIOR_OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_033_work", "out")
R1_OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R1_work")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R2_work")
os.makedirs(OUT, exist_ok=True)

MIN_N = 100
MIN_FOLD_N = 15
HOLDOUT_DATE = "2026-12-28"
BH_Q = 0.10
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


def base_stats(sub):
    n = int(len(sub))
    hits = float(sub["hit"].sum())
    hit = hits / n if n else np.nan
    price = float(sub["price"].mean()) if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    diff = sub["hit"].to_numpy() - sub["price"].to_numpy()
    z, p, ng = cluster_test(diff, sub["cluster"].to_numpy())
    fold_info = {}
    for f in sorted(sub["fold"].dropna().unique()):
        fs = sub[sub["fold"] == f]
        if len(fs) == 0:
            continue
        fh = float(fs["hit"].mean())
        fp = float(fs["price"].mean())
        fold_info[f] = {"n": int(len(fs)), "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in fold_info if fold_info[f]["n"] >= MIN_FOLD_N]
    same = int(sum(1 for f in tested if np.sign(fold_info[f]["edge"]) == np.sign(edge))) if n else 0
    rec = {
        "n": n, "hits": hits, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi,
        "edge_wilson_lo": wlo - price if n else np.nan,
        "clusters": ng, "games": int(sub["game"].nunique()),
        "dates": int(sub["date"].nunique()),
        "z_cluster": z, "p_cluster": p,
        "folds": fold_info,
        "fold_edges": ";".join(
            f"{f}:{fold_info[f]['edge']:+.4f}(n={fold_info[f]['n']})"
            for f in sorted(fold_info)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": (len(tested) >= 2) and (same == len(tested)),
    }
    rec["mid"] = float(sub["mid"].mean())
    rec["bid"] = float(sub["bid"].mean())
    rec["edge_mid"] = float(sub["hit"].mean() - sub["mid"].mean())
    rec["edge_bid"] = float(sub["hit"].mean() - sub["bid"].mean())
    return rec


def mask_key(sub):
    return hashlib.md5(sub.index.to_numpy(dtype=np.int64).tobytes()).hexdigest()


def lodo_stats(sub):
    diff = (sub["hit"] - sub["price"]).to_numpy(dtype=float)
    dates = sub["date"].to_numpy()
    uniq = sorted(pd.unique(dates))
    if len(uniq) < 2:
        return {"lodo_min_edge": np.nan, "lodo_max_edge": np.nan,
                "lodo_dates_positive": 0, "n_dates": int(len(uniq))}
    vals = []
    for dt in uniq:
        keep = dates != dt
        vals.append(float(diff[keep].mean()) if keep.any() else np.nan)
    return {"lodo_min_edge": float(np.nanmin(vals)),
            "lodo_max_edge": float(np.nanmax(vals)),
            "lodo_dates_positive": int(sum(1 for v in vals if v > 0)),
            "n_dates": int(len(uniq))}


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
        return "away"
    if gc.endswith(tm):
        return "home"
    return "other"
d["pos"] = d.apply(team_pos, axis=1)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["cluster"] = d["date"] + "|" + d["game"].astype(str)
d["fold"] = d["date"].map(fold_of)

# R1-style game max lines mapped to every row
sp = d[d["stat_family"] == "Spread"].groupby(["date", "gamecode"])["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby(["date", "gamecode"])["leg_line"].max()
d["game_spread"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(sp)
d["game_total"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(tt)
d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[
    d["stat_family"] == "Spread", "game_spread"].fillna(
        d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[
    d["stat_family"] == "Total", "game_total"].fillna(
        d.loc[d["stat_family"] == "Total", "leg_line"])

# NEW alt-line features: family max minus this leg's threshold
d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)
d["alt_dist_bin"] = "na"
m_alt = d["stat_family"].isin(["Spread", "Total"]) & d["alt_dist"].notna()
d.loc[m_alt, "alt_dist_bin"] = pd.cut(
    d.loc[m_alt, "alt_dist"], bins=[-1, 0, 3, 7, 15, 100000],
    labels=["main", "1-3", "4-7", "8-15", ">15"]).astype(str)
d["team_fam_max"] = d.groupby(["game_key", "stat_family", "team_tok"])["leg_line"].transform("max")
d["team_alt_dist"] = (d["team_fam_max"] - d["leg_line"]).round(4)
d["team_alt_bin"] = "na"
m_team = (d["stat_family"] == "Spread") & d["team_alt_dist"].notna()
d.loc[m_team, "team_alt_bin"] = pd.cut(
    d.loc[m_team, "team_alt_dist"], bins=[-1, 0, 2, 5, 100000],
    labels=["main", "1-2", "3-5", ">5"]).astype(str)

# NEW leg-level and game-max line bins (different boundaries from prior/R1)
d["leg_line_spread_bin"] = "na"
m_sp = d["stat_family"] == "Spread"
d.loc[m_sp, "leg_line_spread_bin"] = pd.cut(
    d.loc[m_sp, "leg_line"], bins=[-1, 7, 10, 14, 20, 28, 100000],
    labels=["<=7", "8-10", "11-14", "15-20", "21-28", ">28"]).astype(str)
d["leg_line_total_bin"] = "na"
m_tot = d["stat_family"] == "Total"
d.loc[m_tot, "leg_line_total_bin"] = pd.cut(
    d.loc[m_tot, "leg_line"], bins=[-1, 40, 45, 50, 55, 60, 65, 100000],
    labels=["<=40", "41-45", "46-50", "51-55", "56-60", "61-65", ">65"]).astype(str)
d["max_line_spread_bin"] = "na"
m_gs = d["game_spread"].notna()
d.loc[m_gs, "max_line_spread_bin"] = pd.cut(
    d.loc[m_gs, "game_spread"], bins=[-1, 7, 10, 14, 21, 28, 100000],
    labels=["<=7", "8-10", "11-14", "15-21", "22-28", ">28"]).astype(str)
d["max_line_total_bin"] = "na"
m_gt = d["game_total"].notna()
d.loc[m_gt, "max_line_total_bin"] = pd.cut(
    d.loc[m_gt, "game_total"], bins=[-1, 50, 60, 70, 80, 100000],
    labels=["<=50", "51-60", "61-70", "71-80", ">80"]).astype(str)

# Other new context features
d["tickers_game"] = d.groupby("game_key")["kalshi_ticker"].transform("nunique")
d["tickers_game_bin"] = pd.cut(
    d["tickers_game"], bins=[0, 1, 4, 10, 100000],
    labels=["1", "2-4", "5-10", ">10"]).astype(str)
d["quote_times_game"] = d.groupby("game_key")["quote_minutes_before_start"].transform("nunique")
d["quote_times_game_bin"] = pd.cut(
    d["quote_times_game"], bins=[0, 1, 2, 100000],
    labels=["1", "2", "3+"]).astype(str)
d["multi_quote_game"] = np.where(d["quote_times_game"] > 1, "yes", "no")
d["off_quote"] = np.where(d["quote_minutes_before_start"].isin([30, 60]), "no", "yes")
d["game_families"] = d.groupby("game_key")["stat_family"].transform("nunique")
d["game_families_bin"] = d["game_families"].astype(str)
gm = d.groupby("game_key")["ask"].transform("mean")
gx = d.groupby("game_key")["ask"].transform("max")
d["ask_pos_game"] = np.select(
    [d["ask"] >= gx, d["ask"] > gm],
    ["at_max", "above_mean"], default="at_or_below_mean")

# Existing features reused only for new interactions/red-team
d["stat_family"] = d["stat_family"].astype(str)
d["leg_type"] = d["leg_type"].astype(str)
d["side"] = d["side"].astype(str)
d["ask_exact"] = d["ask"].map(lambda x: f"{float(x):.2f}")
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001],
                       right=False, labels=["[0.85,0.87)", "[0.87,0.89)",
                                            "[0.89,0.91)", "[0.91,0.93)",
                                            "[0.93,0.95]"]).astype(str)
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
d.loc[m_gs, "game_spread_bin"] = pd.cut(
    d.loc[m_gs, "game_spread"], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
d["game_total_bin"] = pd.Series("na", index=d.index)
d.loc[m_gt, "game_total_bin"] = pd.cut(
    d.loc[m_gt, "game_total"], bins=[0, 45, 55, 65, 1000], right=True,
    labels=["<=45", "46-55", "56-65", ">65"]).astype(str)
d["games_on_date"] = d.groupby("date")["gamecode"].transform("nunique")
d["slate_bin"] = pd.cut(d["games_on_date"], bins=[0, 3, 12, 1000], right=True,
                        labels=["<=3", "4-12", ">12"]).astype(str)
d["rows_in_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")
d["legs_game_bin"] = pd.cut(d["rows_in_game"], bins=[0, 4, 10, 1000], right=True,
                            labels=["<=4", "5-10", ">10"]).astype(str)

NA_FEATURES = {
    "alt_dist_bin", "team_alt_bin", "leg_line_spread_bin", "leg_line_total_bin",
    "max_line_spread_bin", "max_line_total_bin", "game_spread_bin", "game_total_bin", "pos",
}

print("NCAAF rows pre-holdout:", len(d), "holdout rows:", len(hold))
print("dates:", d["date"].min(), "..", d["date"].max(),
      "n_dates", d["date"].nunique(), "games", d["gamecode"].nunique())
print("alt_dist_bin:", d["alt_dist_bin"].value_counts().to_dict())
print("off_quote rows:", int((d["off_quote"] == "yes").sum()))

# ---------------------------------------------------------------------------
# NEW R2 grid
# ---------------------------------------------------------------------------
singles = [
    ["ask_exact"], ["alt_dist_bin"], ["team_alt_bin"], ["leg_line_spread_bin"],
    ["leg_line_total_bin"], ["max_line_spread_bin"], ["max_line_total_bin"],
    ["tickers_game_bin"], ["quote_times_game_bin"], ["multi_quote_game"],
    ["off_quote"], ["game_families_bin"], ["ask_pos_game"],
]
pairs = [
    ["alt_dist_bin", "stat_family"], ["alt_dist_bin", "side"], ["alt_dist_bin", "time_exact"],
    ["alt_dist_bin", "width_fine"], ["alt_dist_bin", "ask_band"], ["alt_dist_bin", "ask_exact"],
    ["alt_dist_bin", "game_spread_bin"], ["alt_dist_bin", "game_total_bin"],
    ["alt_dist_bin", "legs_game_bin"], ["alt_dist_bin", "pos"],
    ["alt_dist_bin", "month_phase"], ["alt_dist_bin", "dow_bin"],
    ["team_alt_bin", "stat_family"], ["team_alt_bin", "side"], ["team_alt_bin", "time_exact"],
    ["team_alt_bin", "width_fine"], ["team_alt_bin", "ask_band"], ["team_alt_bin", "ask_exact"],
    ["leg_line_spread_bin", "side"], ["leg_line_spread_bin", "time_exact"],
    ["leg_line_spread_bin", "width_fine"], ["leg_line_spread_bin", "ask_band"],
    ["leg_line_spread_bin", "ask_exact"], ["leg_line_spread_bin", "month_phase"],
    ["leg_line_spread_bin", "dow_bin"], ["leg_line_spread_bin", "pos"],
    ["leg_line_total_bin", "side"], ["leg_line_total_bin", "time_exact"],
    ["leg_line_total_bin", "width_fine"], ["leg_line_total_bin", "ask_band"],
    ["leg_line_total_bin", "ask_exact"], ["leg_line_total_bin", "month_phase"],
    ["leg_line_total_bin", "dow_bin"],
    ["max_line_spread_bin", "stat_family"], ["max_line_spread_bin", "side"],
    ["max_line_spread_bin", "time_exact"], ["max_line_spread_bin", "width_fine"],
    ["max_line_spread_bin", "ask_band"], ["max_line_spread_bin", "ask_exact"],
    ["max_line_total_bin", "stat_family"], ["max_line_total_bin", "side"],
    ["max_line_total_bin", "time_exact"], ["max_line_total_bin", "width_fine"],
    ["max_line_total_bin", "ask_band"], ["max_line_total_bin", "ask_exact"],
    ["ask_exact", "stat_family"], ["ask_exact", "side"], ["ask_exact", "time_exact"],
    ["ask_exact", "width_fine"], ["ask_exact", "game_spread_bin"],
    ["ask_exact", "game_total_bin"], ["ask_exact", "month_phase"],
    ["ask_exact", "dow_bin"], ["ask_exact", "pos"],
    ["quote_times_game_bin", "stat_family"], ["quote_times_game_bin", "side"],
    ["quote_times_game_bin", "time_exact"], ["quote_times_game_bin", "width_fine"],
    ["quote_times_game_bin", "ask_exact"], ["quote_times_game_bin", "ask_band"],
    ["multi_quote_game", "stat_family"], ["multi_quote_game", "side"],
    ["multi_quote_game", "time_exact"], ["multi_quote_game", "width_fine"],
    ["multi_quote_game", "ask_exact"],
    ["tickers_game_bin", "stat_family"], ["tickers_game_bin", "side"],
    ["tickers_game_bin", "time_exact"], ["tickers_game_bin", "width_fine"],
    ["game_families_bin", "stat_family"], ["game_families_bin", "side"],
    ["game_families_bin", "time_exact"],
    ["ask_pos_game", "stat_family"], ["ask_pos_game", "side"],
    ["ask_pos_game", "time_exact"], ["ask_pos_game", "width_fine"],
    ["ask_pos_game", "alt_dist_bin"],
    ["off_quote", "stat_family"], ["off_quote", "side"], ["off_quote", "width_fine"],
    ["off_quote", "ask_exact"],
]
triples = [
    ["alt_dist_bin", "stat_family", "side"],
    ["alt_dist_bin", "stat_family", "time_exact"],
    ["alt_dist_bin", "side", "width_fine"],
    ["alt_dist_bin", "stat_family", "width_fine"],
    ["alt_dist_bin", "side", "time_exact"],
    ["alt_dist_bin", "stat_family", "game_spread_bin"],
    ["alt_dist_bin", "stat_family", "game_total_bin"],
    ["alt_dist_bin", "ask_band", "width_fine"],
    ["leg_line_spread_bin", "side", "time_exact"],
    ["leg_line_spread_bin", "side", "width_fine"],
    ["leg_line_spread_bin", "side", "ask_band"],
    ["leg_line_total_bin", "side", "time_exact"],
    ["leg_line_total_bin", "side", "width_fine"],
    ["leg_line_total_bin", "side", "ask_band"],
    ["max_line_spread_bin", "side", "time_exact"],
    ["max_line_spread_bin", "side", "width_fine"],
    ["max_line_total_bin", "side", "time_exact"],
    ["max_line_total_bin", "side", "width_fine"],
    ["ask_exact", "stat_family", "time_exact"],
    ["ask_exact", "side", "time_exact"],
    ["ask_exact", "stat_family", "width_fine"],
    ["quote_times_game_bin", "stat_family", "time_exact"],
    ["quote_times_game_bin", "stat_family", "width_fine"],
    ["tickers_game_bin", "stat_family", "side"],
    ["multi_quote_game", "stat_family", "time_exact"],
    ["ask_pos_game", "stat_family", "time_exact"],
    ["off_quote", "stat_family", "side"],
    ["team_alt_bin", "stat_family", "side"],
    ["team_alt_bin", "stat_family", "time_exact"],
]
quads = [
    ["alt_dist_bin", "stat_family", "side", "time_exact"],
    ["alt_dist_bin", "stat_family", "side", "width_fine"],
    ["alt_dist_bin", "stat_family", "side", "ask_band"],
    ["alt_dist_bin", "stat_family", "side", "game_spread_bin"],
    ["alt_dist_bin", "stat_family", "side", "game_total_bin"],
    ["leg_line_spread_bin", "side", "time_exact", "width_fine"],
    ["leg_line_total_bin", "side", "time_exact", "width_fine"],
    ["max_line_spread_bin", "side", "time_exact", "width_fine"],
    ["max_line_total_bin", "side", "time_exact", "width_fine"],
    ["ask_exact", "stat_family", "side", "time_exact"],
    ["quote_times_game_bin", "stat_family", "time_exact", "width_fine"],
    ["tickers_game_bin", "stat_family", "side", "time_exact"],
]
combos = singles + pairs + triples + quads

rows = []
seen_masks = set()
skipped_small = 0
dedup_skipped = 0
for combo in combos:
    sub_all = d.copy()
    for c in combo:
        if c in NA_FEATURES:
            sub_all = sub_all[sub_all[c] != "na"]
    if len(sub_all) == 0:
        continue
    grouped = sub_all.groupby(combo, observed=True, dropna=True)
    for key, sub in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) == "na" for v in key):
            continue
        if len(sub) < MIN_N:
            skipped_small += 1
            continue
        mk = mask_key(sub)
        if mk in seen_masks:
            dedup_skipped += 1
            continue
        seen_masks.add(mk)
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        rec = {"universe": "kalshi85_95_NCAAF", "family": "R2_new_grid",
               "cell": cell, "depth": len(combo), "rule_features": ",".join(combo),
               "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID"}
        rec.update(base_stats(sub))
        rows.append(rec)

# Named NEW hypotheses + explicit red-team controls. Each unique mask is counted once.
NAMED = [
    # R2_redteam: controls around R1 candidates (new combinations, not repeats)
    ("R2_redteam", "rt:r1_spread8_14_no_60", 'game_spread_bin=="8-14" and side=="no" and time_exact=="60m"'),
    ("R2_redteam", "rt:r1_spread8_14_no_narrow", 'game_spread_bin=="8-14" and side=="no" and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_spread8_14_no_60_narrow", 'game_spread_bin=="8-14" and side=="no" and time_exact=="60m" and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_spread8_14_no_tick5_10", 'game_spread_bin=="8-14" and side=="no" and tickers_game_bin=="5-10"'),
    ("R2_redteam", "rt:r1_spread8_14_no_single_quote", 'game_spread_bin=="8-14" and side=="no" and quote_times_game_bin=="1"'),
    ("R2_redteam", "rt:r1_spread8_14_no_main", 'game_spread_bin=="8-14" and side=="no" and alt_dist_bin=="main"'),
    ("R2_redteam", "rt:r1_spread8_14_no_deep", 'game_spread_bin=="8-14" and side=="no" and alt_dist_bin==">15"'),
    ("R2_redteam", "rt:r1_spread_narrow60_not_deep", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and alt_dist_bin!=">15"'),
    ("R2_redteam", "rt:r1_spread_narrow60_main", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and alt_dist_bin=="main"'),
    ("R2_redteam", "rt:r1_spread_narrow60_ask93_95", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and ask_band=="[0.93,0.95]"'),
    ("R2_redteam", "rt:r1_spread_narrow60_nonNov", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and month_phase!="Nov"'),
    ("R2_redteam", "rt:r1_spread_narrow60_tick5_10", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and tickers_game_bin=="5-10"'),
    ("R2_redteam", "rt:r1_spread_narrow60_sideyes", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and side=="yes"'),
    ("R2_redteam", "rt:r1_ML_yes60_ask>=.93", 'stat_family=="ML" and side=="yes" and time_exact=="60m" and ask>=0.93'),
    ("R2_redteam", "rt:r1_ML_yes60_narrow", 'stat_family=="ML" and side=="yes" and time_exact=="60m" and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_ML_yes60_nonNov", 'stat_family=="ML" and side=="yes" and time_exact=="60m" and month_phase!="Nov"'),
    ("R2_redteam", "rt:r1_ML_yes60_tick5_10", 'stat_family=="ML" and side=="yes" and time_exact=="60m" and tickers_game_bin=="5-10"'),
    ("R2_redteam", "rt:r1_ML_yes60_single_quote", 'stat_family=="ML" and side=="yes" and time_exact=="60m" and quote_times_game_bin=="1"'),
    ("R2_redteam", "rt:r1_total_ask93_16_45_narrow", 'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>=16 and quote_minutes_before_start<=45 and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_total_ask93_16_45_deep", 'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>=16 and quote_minutes_before_start<=45 and alt_dist_bin==">15"'),
    ("R2_redteam", "rt:r1_total_ask93_16_45_main", 'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>=16 and quote_minutes_before_start<=45 and alt_dist_bin=="main"'),
    ("R2_redteam", "rt:r1_total60_not_deep", 'stat_family=="Total" and time_exact=="60m" and alt_dist_bin!=">15"'),
    ("R2_redteam", "rt:r1_total60_main", 'stat_family=="Total" and time_exact=="60m" and alt_dist_bin=="main"'),
    ("R2_redteam", "rt:r1_total60_ask>=.93", 'stat_family=="Total" and time_exact=="60m" and ask>=0.93'),
    ("R2_redteam", "rt:r1_total60_narrow", 'stat_family=="Total" and time_exact=="60m" and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_total60_tick5_10", 'stat_family=="Total" and time_exact=="60m" and tickers_game_bin=="5-10"'),
    ("R2_redteam", "rt:r1_legs5_10_distinct_Total", 'tickers_game_bin=="5-10" and stat_family=="Total"'),
    ("R2_redteam", "rt:r1_legs5_10_distinct_sideyes", 'tickers_game_bin=="5-10" and side=="yes"'),
    ("R2_redteam", "rt:r1_legs5_10_60", 'tickers_game_bin=="5-10" and time_exact=="60m"'),
    ("R2_redteam", "rt:r1_legs5_10_narrow", 'tickers_game_bin=="5-10" and width_fine=="<=1c"'),
    ("R2_redteam", "rt:r1_legs5_10_deep", 'tickers_game_bin=="5-10" and alt_dist_bin==">15"'),
    ("R2_redteam", "rt:r1_relwidth15_side_no", 'rel_width_bin==">15%" and side=="no"'),
    ("R2_redteam", "rt:r1_relwidth15_nonTotal", 'rel_width_bin==">15%" and stat_family!="Total"'),
    ("R2_redteam", "rt:r1_relwidth15_60", 'rel_width_bin==">15%" and time_exact=="60m"'),
    ("R2_redteam", "rt:r1_relwidth15_main", 'rel_width_bin==">15%" and alt_dist_bin=="main"'),
    ("R2_redteam", "rt:r1_relwidth15_deep", 'rel_width_bin==">15%" and alt_dist_bin==">15"'),
    ("R2_redteam", "rt:r1_width11_25_nonTotal", 'width_fine=="11-25c" and stat_family!="Total"'),
    ("R2_redteam", "rt:r1_width11_25_60", 'width_fine=="11-25c" and time_exact=="60m"'),
    ("R2_redteam", "rt:r1_width11_25_deep", 'width_fine=="11-25c" and alt_dist_bin==">15"'),
    ("R2_redteam", "rt:r1_width11_25_side_no", 'width_fine=="11-25c" and side=="no"'),
    ("R2_redteam", "rt:r1_sideyes_width5_60", 'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"]) and time_exact=="60m"'),
    ("R2_redteam", "rt:r1_sideyes_width5_nonTotal", 'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"]) and stat_family!="Total"'),
    ("R2_redteam", "rt:r1_sideyes_width5_deep", 'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"]) and alt_dist_bin==">15"'),
    # R2_named: new alt-line / quote-coverage hypotheses
    ("R2_named", "r2:spread_narrow60_deepalt", 'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and alt_dist_bin==">15"'),
    ("R2_named", "r2:spread_narrow60_deepalt_no", 'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and alt_dist_bin==">15" and side=="no"'),
    ("R2_named", "r2:spread_narrow60_deepalt_yes", 'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and alt_dist_bin==">15" and side=="yes"'),
    ("R2_named", "r2:spread_deepalt_any", 'stat_family=="Spread" and alt_dist_bin==">15"'),
    ("R2_named", "r2:spread_deepalt_60", 'stat_family=="Spread" and alt_dist_bin==">15" and quote_minutes_before_start==60'),
    ("R2_named", "r2:total_deepalt_yes_60", 'stat_family=="Total" and side=="yes" and alt_dist_bin==">15" and quote_minutes_before_start==60'),
    ("R2_named", "r2:total_deepalt_yes_60_narrow", 'stat_family=="Total" and side=="yes" and alt_dist_bin==">15" and quote_minutes_before_start==60 and width_fine=="<=1c"'),
    ("R2_named", "r2:total_deepalt_yes_any", 'stat_family=="Total" and side=="yes" and alt_dist_bin==">15"'),
    ("R2_named", "r2:total_deepalt_60_narrow", 'stat_family=="Total" and alt_dist_bin==">15" and quote_minutes_before_start==60 and width_fine=="<=1c"'),
    ("R2_named", "r2:total_main_no_60_narrow", 'stat_family=="Total" and alt_dist_bin=="main" and side=="no" and quote_minutes_before_start==60 and width_fine=="<=1c"'),
    ("R2_named", "r2:off_quote_narrow", 'off_quote=="yes" and width_fine=="<=1c"'),
    ("R2_named", "r2:off_quote_Total", 'off_quote=="yes" and stat_family=="Total"'),
    ("R2_named", "r2:off_quote_nonTotal", 'off_quote=="yes" and stat_family!="Total"'),
    ("R2_named", "r2:multi_quote_60", 'multi_quote_game=="yes" and quote_minutes_before_start==60'),
    ("R2_named", "r2:multi_quote_Total", 'multi_quote_game=="yes" and stat_family=="Total"'),
    ("R2_named", "r2:multi_quote_narrow60", 'multi_quote_game=="yes" and quote_minutes_before_start==60 and width_fine=="<=1c"'),
    ("R2_named", "r2:atmax_narrow60", 'ask_pos_game=="at_max" and width_fine=="<=1c" and quote_minutes_before_start==60'),
    ("R2_named", "r2:atmax_Total", 'ask_pos_game=="at_max" and stat_family=="Total"'),
    ("R2_named", "r2:ask_exact_0.89_nonTotal", 'ask_exact=="0.89" and stat_family!="Total"'),
    ("R2_named", "r2:ask_exact_0.95_narrow60", 'ask_exact=="0.95" and width_fine=="<=1c" and quote_minutes_before_start==60'),
    ("R2_named", "r2:tick5_10_Total", 'tickers_game_bin=="5-10" and stat_family=="Total"'),
]

for fam, nm, expr in NAMED:
    sub = d.query(expr).copy()
    if len(sub) < MIN_N:
        continue
    mk = mask_key(sub)
    if mk in seen_masks:
        dedup_skipped += 1
        continue
    seen_masks.add(mk)
    rec = {"universe": "kalshi85_95_NCAAF", "family": fam,
           "cell": nm, "depth": 2, "rule_features": "named",
           "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID"}
    rec.update(base_stats(sub))
    rows.append(rec)

led = pd.DataFrame(rows)
led = led.drop_duplicates(subset=["cell"]).reset_index(drop=True)
m_new = len(led)
led["q_bh_new"] = bh_q(led["p_cluster"].to_numpy())
led["p_bonf_new"] = np.minimum(1.0, led["p_cluster"].to_numpy() * m_new)

prior_path = os.path.join(PRIOR_OUT, "ledger_kalshi85_95_NCAAF.csv")
r1_path = os.path.join(R1_OUT, "ledger_new_NCAAF.csv")
prior_m = 0
r1_m = 0
p_prior = []
if os.path.exists(prior_path):
    prior = pd.read_csv(prior_path)
    prior_m = len(prior)
    p_prior.append(prior["p_cluster"].to_numpy())
if os.path.exists(r1_path):
    r1 = pd.read_csv(r1_path)
    r1_m = len(r1)
    p_prior.append(r1["p_cluster"].to_numpy())
all_prev = np.concatenate(p_prior) if p_prior else np.array([])
p_all = np.concatenate([all_prev, led["p_cluster"].to_numpy()]) if len(all_prev) else led["p_cluster"].to_numpy()
q_all = bh_q(p_all)
led["q_bh_combined"] = q_all[len(all_prev):] if len(all_prev) else q_all
led["bh_pass_new"] = led["q_bh_new"] <= BH_Q
led["bh_pass_combined"] = led["q_bh_combined"] <= BH_Q
led["bonf_pass"] = led["p_bonf_new"] <= ALPHA_BONF
led["discovery_pass"] = led["bh_pass_new"] & led["bh_pass_combined"] & led["bonf_pass"] & led["fold_ok"]
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
led = led.sort_values(["p_cluster", "n"], ascending=[True, False])
led.to_csv(os.path.join(OUT, "ledger_new_R2_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Red-team reference table: R1 top cells (original, already tested) + new controls
# ---------------------------------------------------------------------------
R1_REFS = [
    ("R1_AVOID_rel_width_gt15", 'rel_width_bin==">15%"'),
    ("R1_AVOID_legs_game_5_10", 'legs_game_bin=="5-10"'),
    ("R1_AVOID_Total_60m", 'stat_family=="Total" and time_exact=="60m"'),
    ("R1_AVOID_sideyes_width_gt5", 'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"])'),
    ("R1_KEEP_game_spread_8_14_side_no", 'game_spread_bin=="8-14" and side=="no"'),
    ("R1_KEEP_spread_narrow60", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c"'),
    ("R1_KEEP_spread_narrow60_ask93_95", 'stat_family=="Spread" and time_exact=="60m" and width_fine=="<=1c" and ask_band=="[0.93,0.95]"'),
    ("R1_KEEP_ML_yes60", 'stat_family=="ML" and side=="yes" and time_exact=="60m"'),
    ("R1_KEEP_total_ask93_16_45", 'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>=16 and quote_minutes_before_start<=45'),
    ("R1_AVOID_ask_0.89_0.91", 'ask>=0.89 and ask<0.91'),
]
rt_rows = []
for rid, expr in R1_REFS:
    sub = d.query(expr).copy()
    if len(sub) == 0:
        continue
    rec = {"redteam_id": rid, "relation": "original_R1_reference", "family": "R1_reference",
           "cell": rid, "rule": expr, "source": "R1 ledger / recomputed"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rt_rows.append(rec)

rt_new = led[led["family"] == "R2_redteam"].copy()
for _, r in rt_new.iterrows():
    sub = d.query(
        next(expr for fam, nm, expr in NAMED if nm == r["cell"])
    ).copy()
    rec = {"redteam_id": r["cell"], "relation": "new_R2_control", "family": "R2_redteam",
           "cell": r["cell"], "rule": next(expr for fam, nm, expr in NAMED if nm == r["cell"]),
           "source": "R2 ledger"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rt_rows.append(rec)
rt = pd.DataFrame(rt_rows)
rt.to_csv(os.path.join(OUT, "redteam_R2_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Frozen rules for separate holdout scoring (discovery only; no holdout read)
# ---------------------------------------------------------------------------
def row_by_cell(df, cell):
    q = df[df["cell"] == cell]
    return q.iloc[0].to_dict() if len(q) else None

def compress_row(r):
    keys = ["cell", "family", "n", "hit", "price", "edge", "mid", "edge_mid",
            "folds_tested", "folds_same_sign", "fold_edges", "p_cluster",
            "q_bh_new", "q_bh_combined", "bonf_pass", "fold_ok", "discovery_pass", "verdict"]
    out = {}
    for k in keys:
        v = r.get(k, None)
        if v is None:
            out[k] = None
        elif isinstance(v, float) and pd.isna(v):
            out[k] = None
        else:
            out[k] = v.item() if hasattr(v, "item") else v
    return out

top_keep = led[led["tier"] == "KEEP"].sort_values(["p_cluster", "n"], ascending=[True, False]).head(20)
top_avoid = led[led["tier"] == "AVOID"].sort_values(["p_cluster", "n"], ascending=[True, False]).head(20)
disc_keep = led[(led["tier"] == "KEEP") & led["discovery_pass"]].sort_values("p_cluster").head(20)
disc_avoid = led[(led["tier"] == "AVOID") & led["discovery_pass"]].sort_values("p_cluster").head(20)

frozen = {
    "study": "GB200-033-R2 refill pass 2 NCAAF A_band_situations",
    "frozen_before_holdout": True,
    "official_holdout_rows_in_extracts": int(len(hold)),
    "note": "No official NCAAF holdout rows >=2026-12-28 in kalshi_legs_85_95 or real_distinct_legs. Rules below were selected on discovery only. Supplemental one-game export scored separately.",
    "r2_discovery_keep": [compress_row(r) for _, r in disc_keep.iterrows()],
    "r2_discovery_avoid": [compress_row(r) for _, r in disc_avoid.iterrows()],
    "top_new_keep": [compress_row(r) for _, r in top_keep.head(10).iterrows()],
    "top_new_avoid": [compress_row(r) for _, r in top_avoid.head(10).iterrows()],
    "prior_broad_rules_for_holdout": [
        {"name": "PRIOR_AVOID_Total", "definition": "stat_family == Total (game total only)", "source": "GB200-033 / R1"},
        {"name": "PRIOR_AVOID_Total_side_no", "definition": "stat_family == Total and side == no", "source": "GB200-033"},
        {"name": "PRIOR_AVOID_side_yes", "definition": "side == yes", "source": "GB200-033"},
        {"name": "PRIOR_AVOID_ask_0.89_0.91", "definition": "0.89 <= fill_price < 0.91", "source": "GB200-033"},
    ],
}
with open(os.path.join(OUT, "frozen_rules_R2.json"), "w") as fh:
    json.dump(frozen, fh, indent=1, default=str)

# ---------------------------------------------------------------------------
# Reference slices, real distinct / model gap check, summary
# ---------------------------------------------------------------------------
ref_rows = []
ref_slices = [
    ("all", pd.Series(True, index=d.index)),
    ("alt_main", d["alt_dist_bin"] == "main"),
    ("alt_1-3", d["alt_dist_bin"] == "1-3"),
    ("alt_4-7", d["alt_dist_bin"] == "4-7"),
    ("alt_8-15", d["alt_dist_bin"] == "8-15"),
    ("alt_>15", d["alt_dist_bin"] == ">15"),
    ("Spread", d["stat_family"] == "Spread"),
    ("Total", d["stat_family"] == "Total"),
    ("ML", d["stat_family"] == "ML"),
    ("side=no", d["side"] == "no"),
    ("side=yes", d["side"] == "yes"),
    ("narrow<=1c", d["width_fine"] == "<=1c"),
    ("60m", d["quote_minutes_before_start"] == 60),
    ("30m", d["quote_minutes_before_start"] == 30),
    ("off_quote", d["off_quote"] == "yes"),
    ("multi_quote_game", d["multi_quote_game"] == "yes"),
    ("tickers 5-10", d["tickers_game_bin"] == "5-10"),
    ("ask=0.89", d["ask_exact"] == "0.89"),
    ("ask=0.95", d["ask_exact"] == "0.95"),
]
for name, mask in ref_slices:
    sub = d[mask]
    if len(sub) == 0:
        continue
    rec = {"slice": name}
    rec.update(base_stats(sub))
    ref_rows.append(rec)
pd.DataFrame(ref_rows).to_csv(os.path.join(OUT, "reference_slices_R2_NCAAF.csv"), index=False)

# real distinct cfb
rd = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
rb = rd[rd["sport"].astype(str).str.lower() == "cfb"].copy()
rb["date"] = rb["placed_date"].astype(str)
rb_band = rb[(rb["price"] >= 0.80) & (rb["price"] <= 0.95)].copy()
real_summary = {
    "n_cfb_total": int(len(rb)),
    "n_band_80_95": int(len(rb_band)),
    "n_holdout_ge_2026_12_28": int((rb["date"] >= HOLDOUT_DATE).sum()),
    "dates": sorted(rb_band["date"].unique().tolist()),
    "games": int(rb_band["game_key"].nunique()) if "game_key" in rb_band else None,
    "hit": float(rb_band["hit"].mean()) if len(rb_band) else None,
    "price": float(rb_band["price"].mean()) if len(rb_band) else None,
    "model_p_nonnull": int(rb_band["model_p"].notna().sum()),
    "cal_p_nonnull": int(rb_band["cal_p"].notna().sum()),
    "prot_nonnull": int(rb_band["prot"].notna().sum()) if "prot" in rb_band else None,
    "live_nonnull": int(rb_band["live"].notna().sum()) if "live" in rb_band else None,
    "rest_days_nonnull": int(rb_band["rest_days"].notna().sum()) if "rest_days" in rb_band else None,
    "abs_spread_nonnull": int(rb_band["abs_spread"].notna().sum()) if "abs_spread" in rb_band else None,
}
if rb_band["model_p"].notna().sum() >= 10:
    m = rb_band[rb_band["model_p"].notna()].copy()
    m["gap"] = m["model_p"] - m["price"]
    real_summary["with_model_p"] = {
        "n": int(len(m)), "hit": float(m["hit"].mean()),
        "price": float(m["price"].mean()), "model_p": float(m["model_p"].mean()),
        "gap_mean": float(m["gap"].mean()),
        "edge_vs_price": float(m["hit"].mean() - m["price"].mean()),
    }

summary = {
    "study": "GB200-033-R2 refill pass 2 NCAAF A_band_situations",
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
    "prior_variants": int(prior_m + r1_m),
    "prior_breakdown": {"GB200_033": int(prior_m), "R1": int(r1_m)},
    "new_variants_evaluated": int(m_new),
    "skipped_small_cells": int(skipped_small),
    "dedup_skipped": int(dedup_skipped),
    "min_n": MIN_N,
    "bh_q": BH_Q,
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
    "new_bh_fold_pass_keep": int(((led["tier"] == "KEEP") & led["bh_pass_new"] & led["fold_ok"]).sum()),
    "holdout_note": "No NCAAF rows dated/placed on or after 2026-12-28 in either official extract; holdout n=0. Supplemental export scored separately.",
    "top_keep": [compress_row(r) for _, r in top_keep.head(20).iterrows()],
    "top_avoid": [compress_row(r) for _, r in top_avoid.head(20).iterrows()],
    "discovery_keep": [compress_row(r) for _, r in disc_keep.head(20).iterrows()],
    "discovery_avoid": [compress_row(r) for _, r in disc_avoid.head(20).iterrows()],
    "redteam_refs": [compress_row(r) for _, r in rt.iterrows()],
    "real_cfb": real_summary,
    "frozen_rules_file": "frozen_rules_R2.json",
}
with open(os.path.join(OUT, "summary_R2_NCAAF.json"), "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

# compact multiple-testing ledger for this refill
mt = {
    "recorded_pt": "2026-12-30",
    "lane": "00_FBQ-GB200-033-R2",
    "study": "GB200-033-R2 refill pass 2 A_band_situations NCAAF",
    "families": ["R2_new_grid", "R2_named", "R2_redteam"],
    "new_variants_tested": int(m_new),
    "prior_variants_combined": int(prior_m + r1_m),
    "total_considered": int(prior_m + r1_m + m_new),
    "bh_q": BH_Q,
    "bonferroni_alpha": ALPHA_BONF,
    "bh_pass_new": int(led["bh_pass_new"].sum()),
    "bh_pass_combined": int(led["bh_pass_combined"].sum()),
    "bonf_pass": int(led["bonf_pass"].sum()),
    "fold_ok": int(led["fold_ok"].sum()),
    "discovery_pass": int(led["discovery_pass"].sum()),
    "keep_discovery_pass": int(((led["tier"] == "KEEP") & led["discovery_pass"]).sum()),
    "avoid_discovery_pass": int(((led["tier"] == "AVOID") & led["discovery_pass"]).sum()),
    "research_only": True,
}
with open(os.path.join(OUT, "multiple_testing_ledger_R2.jsonl"), "w") as fh:
    fh.write(json.dumps(mt) + "\n")

print("\nNEW variants:", m_new, "BH new:", summary["new_bh_pass"],
      "BH combined:", summary["new_bh_combined_pass"],
      "Bonf:", summary["new_bonf_pass"], "fold_ok:", summary["new_fold_ok"],
      "discovery:", summary["new_discovery_pass"])
print("KEEP discovery:", summary["new_keep_discovery_pass"],
      "AVOID discovery:", summary["new_avoid_discovery_pass"])
cols = ["cell", "family", "tier", "n", "hit", "price", "edge", "edge_mid",
        "folds_tested", "folds_same_sign", "p_cluster", "q_bh_new",
        "q_bh_combined", "bonf_pass", "discovery_pass", "verdict"]
print("\nTop 20 new by p_cluster:")
print(led.head(20)[cols].to_string(index=False))
print("\nTop KEEP by p_cluster:")
print(top_keep.head(15)[cols].to_string(index=False))
print("\nDiscovery KEEP:")
print(disc_keep[cols].to_string(index=False) if len(disc_keep) else "None")
print("\nDiscovery AVOID:")
print(disc_avoid[cols].head(20).to_string(index=False) if len(disc_avoid) else "None")
print("\nRed-team references:")
print(rt[rt["relation"] == "original_R1_reference"][
    ["redteam_id", "n", "hit", "price", "edge", "edge_mid", "folds_same_sign",
     "folds_tested", "p_cluster", "lodo_min_edge"]].to_string(index=False))
