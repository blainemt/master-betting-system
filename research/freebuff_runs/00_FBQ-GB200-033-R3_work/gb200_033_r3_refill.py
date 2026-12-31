#!/usr/bin/env python3
"""GB200-033-R3 refill pass 3: NCAAF A_band_situations NEW variants + red-team.

Research only. Reads derived extracts read-only. Writes only under
research/freebuff_runs/00_FBQ-GB200-033-R3_work/. No official NCAAF holdout rows
(>=2026-12-28) exist in the extracts; frozen rules are scored separately on the
supplemental export by score_holdout_R3.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
PRIOR_OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_033_work", "out")
R1_OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R1_work")
R2_OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R2_work")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R3_work")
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


def concentration_stats(sub):
    """Game/date concentration diagnostics for red-team candidates."""
    if len(sub) == 0:
        return {}
    n = len(sub)
    diff = (sub["hit"] - sub["price"]).to_numpy(dtype=float)
    tmp = pd.DataFrame({"game": sub["game"].to_numpy(), "diff": diff})
    g = tmp.groupby("game")["diff"].agg(["size", "sum", "mean"]).sort_values("size", ascending=False)
    edge = float(diff.mean())
    out = {
        "top1_game_share": float(g["size"].iloc[0] / n) if len(g) else np.nan,
        "top1_game_edge": float(g["mean"].iloc[0]) if len(g) else np.nan,
        "edge_excl_top1game": float((diff.sum() - g["sum"].iloc[0]) / max(n - g["size"].iloc[0], 1)) if len(g) > 1 else np.nan,
    }
    top5 = g.head(5)
    out["top5_game_share"] = float(top5["size"].sum() / n) if len(top5) else np.nan
    out["edge_excl_top5games"] = float((diff.sum() - top5["sum"].sum()) / max(n - top5["size"].sum(), 1)) if len(g) > 5 else np.nan
    # per-game mean t-test (unweighted across games) and cluster-robust already in base
    means = g["mean"].to_numpy()
    if len(means) >= 3 and np.std(means, ddof=1) > 0:
        tstat, pval = stats.ttest_1samp(means, 0.0)
    else:
        tstat, pval = np.nan, 1.0
    out["game_mean_t"] = float(tstat) if np.isfinite(tstat) else np.nan
    out["game_mean_p"] = float(pval) if np.isfinite(pval) else 1.0
    # leave-one-game-out min edge
    if len(g) >= 2:
        logo = []
        for gname, row in g.iterrows():
            if n - row["size"] > 0:
                logo.append(float((diff.sum() - row["sum"]) / (n - row["size"])))
        out["logo_min_edge"] = float(np.min(logo)) if logo else np.nan
    else:
        out["logo_min_edge"] = np.nan
    return out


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
d = d.reset_index(drop=True)

hold = d[d["date"] >= HOLDOUT_DATE].copy()
d = d[d["date"] < HOLDOUT_DATE].copy().reset_index(drop=True)

# ticker parsing (same as R1/R2)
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

# game max lines mapped to every row (R1/R2 features, needed for red-team refs)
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

# alt-line features (R2 features, reused for red-team refs only)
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

# R1/R2 line bins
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

# R2 context features (needed for red-team refs and prior dedup)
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

# ===========================================================================
# NEW R3 STRUCTURAL FEATURES (not present in prior R1/R2 variants)
# ===========================================================================
sp_mask = d["stat_family"] == "Spread"
key_gt = pd.MultiIndex.from_frame(d[["game_key", "team_tok"]])
lad_n = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].nunique().rename("ladder_len")
lad_min = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].min().rename("ladder_min")
lad_max = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].max().rename("ladder_max")
d["ladder_len"] = pd.Series(key_gt.map(lad_n)).where(sp_mask)
d["ladder_min"] = pd.Series(key_gt.map(lad_min)).where(sp_mask)
d["ladder_max"] = pd.Series(key_gt.map(lad_max)).where(sp_mask)
d["ladder_bin"] = "na"
d.loc[sp_mask, "ladder_bin"] = pd.cut(
    d.loc[sp_mask, "ladder_len"], bins=[0, 1, 2, 4, 6, 7, 100],
    labels=["1", "2", "3-4", "5-6", "7", "8+"]).astype(str)
d["ladder_span"] = (d["ladder_max"] - d["ladder_min"]).where(sp_mask)
d["ladder_span_bin"] = "na"
d.loc[sp_mask, "ladder_span_bin"] = pd.cut(
    d.loc[sp_mask, "ladder_span"], bins=[-1, 0, 2, 4, 100],
    labels=["0", "1-2", "3-4", "5+"]).astype(str)
d["line_pos_in_ladder"] = "na"
m_lad = sp_mask & d["ladder_len"].notna()
d.loc[m_lad, "line_pos_in_ladder"] = np.select(
    [d.loc[m_lad, "ladder_len"] <= 1,
     d.loc[m_lad, "leg_line"] <= d.loc[m_lad, "ladder_min"],
     d.loc[m_lad, "leg_line"] >= d.loc[m_lad, "ladder_max"]],
    ["only", "min", "max"], default="mid")

key_g = pd.Series(d["game_key"])
tot_mask = d["stat_family"] == "Total"
tl = d[tot_mask].groupby("game_key")["leg_line"].nunique().rename("total_ladder")
d["total_ladder"] = key_g.map(tl).where(tot_mask)
d["total_ladder_bin"] = "na"
d.loc[tot_mask, "total_ladder_bin"] = pd.cut(
    d.loc[tot_mask, "total_ladder"], bins=[0, 1, 2, 4, 100],
    labels=["1", "2", "3-4", "5+"]).astype(str)

gsl = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].nunique().rename("game_spread_ladder")
d["game_spread_ladder"] = key_g.map(gsl)
d["game_spread_ladder_bin"] = pd.cut(
    d["game_spread_ladder"], bins=[0, 1, 2, 4, 100],
    labels=["1", "2", "3-4", "5+"]).astype(str)
d["game_spread_ladder_bin"] = d["game_spread_ladder_bin"].where(
    d["game_spread_ladder"].notna(), "na")

stg = d[d["stat_family"] == "Spread"].groupby("game_key")["team_tok"].nunique().rename("spread_teams_game")
d["spread_teams_game"] = key_g.map(stg)
d["spread_teams_game"] = d["spread_teams_game"].where(d["spread_teams_game"].notna(), np.nan)
d["spread_teams_bin"] = d["spread_teams_game"].map(
    {1.0: "1", 2.0: "2", 3.0: "3+"}).fillna("na")

# paired ticker (same kalshi_ticker appears with both side yes/no -> wide both-ask rows)
pair_n = d.groupby(["game_key", "kalshi_ticker"])["side"].transform("nunique")
d["paired_ticker"] = np.where(pair_n > 1, "yes", "no")
d["same_ticker_rows"] = d.groupby(["game_key", "kalshi_ticker"])["side"].transform("size")

# team ML presence / side
ml_rows = d[d["stat_family"] == "ML"].copy()
ml_team = ml_rows.groupby(["game_key", "team_tok"])["side"].first().rename("team_ml_side")
ml_ask = ml_rows.groupby(["game_key", "team_tok"])["ask"].max().rename("team_ml_ask")
d["team_has_ml"] = np.where(key_gt.map(ml_team).notna(), "yes", "no")
d["team_has_ml"] = d["team_has_ml"].where(~tot_mask, "na")
d["team_ml_side"] = key_gt.map(ml_team)
d["team_ml_side"] = d["team_ml_side"].where(~tot_mask, "na")
d["team_ml_side"] = d["team_ml_side"].fillna("none")
d["team_ml_ask"] = key_gt.map(ml_ask).where(~tot_mask)

games_ml = set(d.loc[d["stat_family"] == "ML", "game_key"].unique())
d["has_ML_in_game"] = np.where(d["game_key"].isin(games_ml), "yes", "no")
d["has_3_families"] = np.where(d["game_families"] == 3, "yes", "no")

# quote phase (new boundaries)
d["quote_phase"] = np.select(
    [t <= 15, t <= 29, t == 30, t <= 44, t == 45, t <= 59, t == 60, t < 120],
    ["<=15m", "16-29m", "30m", "31-44m", "45m", "46-59m", "60m", "61-119m"],
    default=">=120m")

# ask quartile-style bands (new boundaries)
d["ask_q"] = pd.cut(d["ask"], bins=[0.85, 0.89, 0.91, 0.93, 0.9500001],
                    right=False, labels=["0.85-0.88", "0.89-0.90",
                                         "0.91-0.92", "0.93-0.95"]).astype(str)

# rank / mean ask within game+family
grp = d.groupby(["game_key", "stat_family"])["ask"]
d["ask_rank_family"] = grp.rank(method="min", ascending=False)
d["ask_rank_family_bin"] = np.where(d["ask_rank_family"] <= 1, "1", "2+")
fam_mean = d.groupby(["game_key", "stat_family"])["ask"].transform("mean")
d["ask_vs_fam_mean"] = np.select(
    [d["ask"] > fam_mean + 1e-9, d["ask"] < fam_mean - 1e-9],
    ["above", "below"], default="at")

# game size with new boundaries
rows_game = d.groupby("game_key")["kalshi_ticker"].transform("size")
d["game_rows_bin2"] = pd.cut(
    rows_game, bins=[0, 2, 4, 8, 13, 1000],
    labels=["1-2", "3-4", "5-8", "9-13", "14+"]).astype(str)
d["game_tickers_bin2"] = pd.cut(
    d["tickers_game"], bins=[0, 1, 3, 6, 10, 100000],
    labels=["1", "2-3", "4-6", "7-10", ">10"]).astype(str)

# mark new-feature NA set for grid
NA_FEATURES = {
    "ladder_bin", "ladder_span_bin", "line_pos_in_ladder", "total_ladder_bin",
    "game_spread_ladder_bin", "spread_teams_bin", "team_has_ml", "team_ml_side",
    "leg_line_spread_bin", "leg_line_total_bin", "max_line_spread_bin",
    "max_line_total_bin", "game_spread_bin", "game_total_bin", "pos",
}

print("NCAAF rows pre-holdout:", len(d), "holdout rows:", len(hold))
print("dates:", d["date"].min(), "..", d["date"].max(),
      "n_dates", d["date"].nunique(), "games", d["gamecode"].nunique())
print("new feature dists:")
for c in ["ladder_bin", "total_ladder_bin", "paired_ticker", "team_has_ml",
          "quote_phase", "ask_q", "ask_rank_family_bin", "game_rows_bin2"]:
    print(" ", c, d[c].value_counts().head(10).to_dict())

# ---------------------------------------------------------------------------
# Prior ledger cells -> reconstruct masks for grid cells we can parse
# ---------------------------------------------------------------------------
prior_cells = []
prior_paths = [
    os.path.join(PRIOR_OUT, "ledger_kalshi85_95_NCAAF.csv"),
    os.path.join(R1_OUT, "ledger_new_NCAAF.csv"),
    os.path.join(R2_OUT, "ledger_new_R2_NCAAF.csv"),
]
prior_p = []
prior_m_by_file = {}
for p in prior_paths:
    if os.path.exists(p):
        x = pd.read_csv(p)
        prior_m_by_file[os.path.basename(p)] = len(x)
        prior_cells += x["cell"].astype(str).tolist()
        prior_p.append(x["p_cluster"].to_numpy())
all_prev = np.concatenate(prior_p) if prior_p else np.array([])
prior_total = len(prior_cells)
print("prior variants combined:", prior_total, prior_m_by_file)

prior_mask_hashes = set()
for cell in sorted(set(prior_cells)):
    if cell.startswith(("rt:", "r1:", "r2:")):
        continue
    parts = cell.split("|")
    mask = pd.Series(True, index=d.index)
    ok = True
    for part in parts:
        if "=" not in part:
            ok = False
            break
        col, val = part.split("=", 1)
        if col not in d.columns:
            ok = False
            break
        mask &= (d[col].astype(str) == val)
    if ok and mask.any():
        prior_mask_hashes.add(mask_key(d[mask]))
print("prior parseable grid masks reconstructed:", len(prior_mask_hashes))

# ---------------------------------------------------------------------------
# NEW R3 grid over new structural features
# ---------------------------------------------------------------------------
singles = [
    ["ladder_bin"], ["ladder_span_bin"], ["line_pos_in_ladder"],
    ["total_ladder_bin"], ["game_spread_ladder_bin"], ["spread_teams_bin"],
    ["paired_ticker"], ["team_has_ml"], ["team_ml_side"], ["has_ML_in_game"],
    ["has_3_families"], ["quote_phase"], ["ask_q"], ["ask_rank_family_bin"],
    ["ask_vs_fam_mean"], ["game_rows_bin2"], ["game_tickers_bin2"],
]
pairs = [
    ["ladder_bin", "stat_family"], ["ladder_bin", "side"], ["ladder_bin", "time_exact"],
    ["ladder_bin", "width_fine"], ["ladder_bin", "ask_q"], ["ladder_bin", "ask_band"],
    ["ladder_bin", "quote_phase"], ["ladder_bin", "month_phase"], ["ladder_bin", "dow_bin"],
    ["ladder_bin", "ladder_span_bin"], ["ladder_bin", "line_pos_in_ladder"],
    ["ladder_bin", "pos"],
    ["ladder_span_bin", "side"], ["ladder_span_bin", "stat_family"], ["ladder_span_bin", "width_fine"],
    ["line_pos_in_ladder", "side"], ["line_pos_in_ladder", "width_fine"], ["line_pos_in_ladder", "time_exact"],
    ["total_ladder_bin", "stat_family"], ["total_ladder_bin", "side"], ["total_ladder_bin", "time_exact"],
    ["total_ladder_bin", "width_fine"], ["total_ladder_bin", "ask_q"],
    ["game_spread_ladder_bin", "stat_family"], ["game_spread_ladder_bin", "side"],
    ["spread_teams_bin", "stat_family"], ["spread_teams_bin", "side"],
    ["paired_ticker", "stat_family"], ["paired_ticker", "side"], ["paired_ticker", "time_exact"],
    ["paired_ticker", "width_fine"], ["paired_ticker", "ask_q"],
    ["team_has_ml", "stat_family"], ["team_has_ml", "side"], ["team_has_ml", "time_exact"],
    ["team_ml_side", "stat_family"], ["team_ml_side", "side"],
    ["has_ML_in_game", "stat_family"], ["has_ML_in_game", "side"], ["has_ML_in_game", "time_exact"],
    ["has_ML_in_game", "width_fine"],
    ["has_3_families", "stat_family"], ["has_3_families", "side"], ["has_3_families", "time_exact"],
    ["quote_phase", "stat_family"], ["quote_phase", "side"], ["quote_phase", "width_fine"],
    ["quote_phase", "ask_q"],
    ["ask_q", "stat_family"], ["ask_q", "side"], ["ask_q", "time_exact"], ["ask_q", "width_fine"],
    ["ask_q", "pos"],
    ["ask_rank_family_bin", "stat_family"], ["ask_rank_family_bin", "side"],
    ["ask_rank_family_bin", "time_exact"], ["ask_rank_family_bin", "width_fine"],
    ["ask_vs_fam_mean", "stat_family"], ["ask_vs_fam_mean", "side"],
    ["game_rows_bin2", "stat_family"], ["game_rows_bin2", "side"], ["game_rows_bin2", "time_exact"],
    ["game_tickers_bin2", "stat_family"], ["game_tickers_bin2", "side"], ["game_tickers_bin2", "time_exact"],
    ["pos", "ask_q"], ["pos", "quote_phase"],
]
triples = [
    ["ladder_bin", "stat_family", "side"], ["ladder_bin", "side", "time_exact"],
    ["ladder_bin", "side", "width_fine"], ["ladder_bin", "side", "ask_q"],
    ["ladder_bin", "side", "quote_phase"], ["ladder_bin", "stat_family", "width_fine"],
    ["ladder_bin", "stat_family", "time_exact"],
    ["ladder_span_bin", "side", "width_fine"],
    ["line_pos_in_ladder", "side", "time_exact"], ["line_pos_in_ladder", "side", "width_fine"],
    ["total_ladder_bin", "side", "time_exact"], ["total_ladder_bin", "side", "width_fine"],
    ["total_ladder_bin", "stat_family", "side"],
    ["team_has_ml", "stat_family", "side"], ["has_ML_in_game", "stat_family", "side"],
    ["has_ML_in_game", "side", "time_exact"],
    ["quote_phase", "stat_family", "side"], ["quote_phase", "side", "width_fine"],
    ["ask_q", "stat_family", "side"], ["ask_q", "side", "time_exact"],
    ["ask_q", "side", "width_fine"],
    ["paired_ticker", "stat_family", "side"], ["paired_ticker", "side", "time_exact"],
    ["pos", "stat_family", "side"], ["pos", "side", "time_exact"], ["pos", "side", "width_fine"],
    ["game_rows_bin2", "stat_family", "side"], ["game_tickers_bin2", "stat_family", "side"],
    ["ladder_bin", "side", "month_phase"], ["ladder_bin", "side", "dow_bin"],
    ["ask_rank_family_bin", "stat_family", "side"],
]
quads = [
    ["ladder_bin", "side", "time_exact", "width_fine"],
    ["ladder_bin", "stat_family", "side", "width_fine"],
    ["ladder_bin", "stat_family", "side", "time_exact"],
    ["ladder_bin", "side", "ask_q", "width_fine"],
    ["total_ladder_bin", "stat_family", "side", "time_exact"],
    ["total_ladder_bin", "stat_family", "side", "width_fine"],
    ["quote_phase", "stat_family", "side", "width_fine"],
    ["ask_q", "stat_family", "side", "time_exact"],
    ["ask_q", "stat_family", "side", "width_fine"],
    ["has_ML_in_game", "stat_family", "side", "width_fine"],
    ["pos", "stat_family", "side", "time_exact"],
    ["pos", "stat_family", "side", "width_fine"],
]
combos = singles + pairs + triples + quads

rows = []
seen_masks = set()
skipped_small = 0
dedup_skipped = 0
prior_dup_skipped = 0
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
        if mk in seen_masks or mk in prior_mask_hashes:
            dedup_skipped += 1
            if mk in prior_mask_hashes:
                prior_dup_skipped += 1
            continue
        seen_masks.add(mk)
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        rec = {"universe": "kalshi85_95_NCAAF", "family": "R3_new_grid",
               "cell": cell, "depth": len(combo), "rule_features": ",".join(combo),
               "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID"}
        rec.update(base_stats(sub))
        rows.append(rec)

# Named red-team controls on R2 KEEP / R2 secondary / R1-R2 AVOID cells
K = 'stat_family=="Spread" and leg_line<=7 and side=="no" and quote_minutes_before_start==60 and width<=0.0101'
M = 'max_line_total_bin=="71-80" and side=="no" and time_exact=="15m"'
M2 = 'max_line_total_bin=="71-80" and time_exact=="15m"'
A1 = 'tickers_game_bin=="5-10"'
A2 = 'rel_width_bin==">15%" and alt_dist_bin==">15"'
A3 = 'side=="yes" and width_fine.isin(["6-10c","11-25c",">25c"])'

NAMED = [
    # R3 named: new structural hypotheses
    ("R3_named", "r3:ladder8_spread_no", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no"'),
    ("R3_named", "r3:ladder8_spread_no_narrow", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and width<=0.0101'),
    ("R3_named", "r3:ladder8_spread_no_60", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and quote_minutes_before_start==60'),
    ("R3_named", "r3:ladder8_spread_no_narrow60", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:ladder7plus_spread_no", 'stat_family=="Spread" and ladder_bin.isin(["7","8+"]) and side=="no"'),
    ("R3_named", "r3:ladder7plus_spread_no_narrow", 'stat_family=="Spread" and ladder_bin.isin(["7","8+"]) and side=="no" and width<=0.0101'),
    ("R3_named", "r3:ladder8_spread_yes", 'stat_family=="Spread" and ladder_bin=="8+" and side=="yes"'),
    ("R3_named", "r3:ladder8_spread_no_30", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and quote_minutes_before_start==30'),
    ("R3_named", "r3:ladder8_spread_no_askhi", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and ask>=0.89'),
    ("R3_named", "r3:ladder8_spread_no_away", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and pos=="away"'),
    ("R3_named", "r3:ladder8_spread_no_narrow_away", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and width<=0.0101 and pos=="away"'),
    ("R3_named", "r3:ladder8_spread_no_narrow_home", 'stat_family=="Spread" and ladder_bin=="8+" and side=="no" and width<=0.0101 and pos=="home"'),
    ("R3_named", "r3:turn_spread_away_no_line7", 'stat_family=="Spread" and side=="no" and pos=="away" and leg_line<=7'),
    ("R3_named", "r3:turn_spread_away_no_line7_narrow60", 'stat_family=="Spread" and side=="no" and pos=="away" and leg_line<=7 and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:turn_spread_home_no_line7_narrow60", 'stat_family=="Spread" and side=="no" and pos=="home" and leg_line<=7 and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:highTotalBin_no_narrow", M + ' and width<=0.0101'),
    ("R3_named", "r3:highTotalBin_no_askhi", M + ' and ask>=0.90'),
    ("R3_named", "r3:highTotalBin_no_askq93", M + ' and ask>=0.93'),
    ("R3_named", "r3:highTotalBin_no_pairno", M + ' and paired_ticker=="no"'),
    ("R3_named", "r3:highTotalBin_no_mlgame", M + ' and has_ML_in_game=="yes"'),
    ("R3_named", "r3:paired_ticker_overall", 'paired_ticker=="yes"'),
    ("R3_named", "r3:paired_ticker_narrow", 'paired_ticker=="yes" and width_fine=="<=1c"'),
    ("R3_named", "r3:total_both_sides", 'stat_family=="Total" and paired_ticker=="yes"'),
    ("R3_named", "r3:ask_family_max_narrow60", 'ask_rank_family_bin=="1" and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:ask_below_fam_mean_narrow60", 'ask_vs_fam_mean=="below" and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:qphase_61_119_narrow", 'quote_phase=="61-119m" and width<=0.0101'),
    ("R3_named", "r3:qphase_31_44_narrow", 'quote_phase=="31-44m" and width<=0.0101'),
    ("R3_named", "r3:qphase_16_29_narrow", 'quote_phase=="16-29m" and width<=0.0101'),
    ("R3_named", "r3:team_has_ml_spread_no", 'team_has_ml=="yes" and stat_family=="Spread" and side=="no"'),
    ("R3_named", "r3:team_has_ml_spread_no_line7_narrow60", 'team_has_ml=="yes" and stat_family=="Spread" and side=="no" and leg_line<=7 and width<=0.0101 and quote_minutes_before_start==60'),
    ("R3_named", "r3:team_ml_yes_spread", 'team_ml_side=="yes" and stat_family=="Spread"'),
    ("R3_named", "r3:team_ml_no_spread", 'team_ml_side=="no" and stat_family=="Spread"'),
    ("R3_named", "r3:total_ladder5plus_no", 'stat_family=="Total" and total_ladder_bin=="5+" and side=="no"'),
    ("R3_named", "r3:total_ladder5plus_yes", 'stat_family=="Total" and total_ladder_bin=="5+" and side=="yes"'),
    ("R3_named", "r3:spread_ladder_span5_no", 'stat_family=="Spread" and ladder_span_bin=="5+" and side=="no"'),
    ("R3_named", "r3:spread_ladder_span5_no_narrow", 'stat_family=="Spread" and ladder_span_bin=="5+" and side=="no" and width<=0.0101'),
    # R3 red-team: new controls on R2 top KEEP
    ("R3_redteam", "rt3:K_away", K + ' and pos=="away"'),
    ("R3_redteam", "rt3:K_home", K + ' and pos=="home"'),
    ("R3_redteam", "rt3:K_ladder8plus", K + ' and ladder_bin=="8+"'),
    ("R3_redteam", "rt3:K_ladder7", K + ' and ladder_bin=="7"'),
    ("R3_redteam", "rt3:K_ladder5_6", K + ' and ladder_bin=="5-6"'),
    ("R3_redteam", "rt3:K_askhi", K + ' and ask>=0.89'),
    ("R3_redteam", "rt3:K_asklo", K + ' and ask<=0.88'),
    ("R3_redteam", "rt3:K_line_le4", K + ' and leg_line<=4'),
    ("R3_redteam", "rt3:K_line5_7", K + ' and leg_line>=5 and leg_line<=7'),
    ("R3_redteam", "rt3:K_team_has_ml_yes", K + ' and team_has_ml=="yes"'),
    ("R3_redteam", "rt3:K_team_has_ml_no", K + ' and team_has_ml=="no"'),
    ("R3_redteam", "rt3:K_mlgame_yes", K + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:K_mlgame_no", K + ' and has_ML_in_game=="no"'),
    ("R3_redteam", "rt3:K_askrank1", K + ' and ask_rank_family_bin=="1"'),
    ("R3_redteam", "rt3:K_askrank2plus", K + ' and ask_rank_family_bin=="2+"'),
    ("R3_redteam", "rt3:K_askabovefam", K + ' and ask_vs_fam_mean=="above"'),
    ("R3_redteam", "rt3:K_askbelowfam", K + ' and ask_vs_fam_mean=="below"'),
    ("R3_redteam", "rt3:K_month_Oct", K + ' and month_phase=="Oct"'),
    ("R3_redteam", "rt3:K_month_Nov", K + ' and month_phase=="Nov"'),
    ("R3_redteam", "rt3:K_game_rows_9plus", K + ' and game_rows_bin2.isin(["9-13","14+"])'),
    ("R3_redteam", "rt3:K_game_rows_le8", K + ' and game_rows_bin2.isin(["1-2","3-4","5-8"])'),
    ("R3_redteam", "rt3:K_tick7_10plus", K + ' and game_tickers_bin2.isin(["7-10",">10"])'),
    ("R3_redteam", "rt3:K_tick_le6", K + ' and game_tickers_bin2.isin(["1","2-3","4-6"])'),
    ("R3_redteam", "rt3:K_total_ladder5plus", K + ' and total_ladder_bin=="5+"'),
    ("R3_redteam", "rt3:K_ladder_span5", K + ' and ladder_span_bin=="5+"'),
    ("R3_redteam", "rt3:K_linepos_max", K + ' and line_pos_in_ladder=="max"'),
    ("R3_redteam", "rt3:K_linepos_min", K + ' and line_pos_in_ladder=="min"'),
    # red-team R2 secondary high-total 15m cell
    ("R3_redteam", "rt3:M_width<=1c", M + ' and width<=0.0101'),
    ("R3_redteam", "rt3:M_ask>=.90", M + ' and ask>=0.90'),
    ("R3_redteam", "rt3:M_ask>=.93", M + ' and ask>=0.93'),
    ("R3_redteam", "rt3:M_pairno", M + ' and paired_ticker=="no"'),
    ("R3_redteam", "rt3:M_mlgame_yes", M + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:M_mlgame_no", M + ' and has_ML_in_game=="no"'),
    ("R3_redteam", "rt3:M_total_ladder1", M + ' and total_ladder_bin=="1"'),
    ("R3_redteam", "rt3:M_total_ladder2plus", M + ' and total_ladder_bin.isin(["2","3-4","5+"])'),
    ("R3_redteam", "rt3:M_dow_Sat", M + ' and dow_bin=="Sat"'),
    ("R3_redteam", "rt3:M_dow_other", M + ' and dow_bin=="other"'),
    ("R3_redteam", "rt3:M2_width<=1c", M2 + ' and width<=0.0101'),
    ("R3_redteam", "rt3:M2_ask>=.90", M2 + ' and ask>=0.90'),
    ("R3_redteam", "rt3:M2_pairno", M2 + ' and paired_ticker=="no"'),
    ("R3_redteam", "rt3:M2_mlgame_yes", M2 + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:M2_quote_phase_le15", M2 + ' and quote_phase=="<=15m"'),
    # red-team AVOID cells with new controls
    ("R3_redteam", "rt3:A1_nonTotal", A1 + ' and stat_family!="Total"'),
    ("R3_redteam", "rt3:A1_sideno", A1 + ' and side=="no"'),
    ("R3_redteam", "rt3:A1_askhi", A1 + ' and ask>=0.93'),
    ("R3_redteam", "rt3:A1_asklo", A1 + ' and ask<=0.88'),
    ("R3_redteam", "rt3:A1_mlgame_yes", A1 + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:A1_mlgame_no", A1 + ' and has_ML_in_game=="no"'),
    ("R3_redteam", "rt3:A1_pairno", A1 + ' and paired_ticker=="no"'),
    ("R3_redteam", "rt3:A1_spread_ladder8plus", A1 + ' and stat_family=="Spread" and ladder_bin=="8+"'),
    ("R3_redteam", "rt3:A1_total_ladder2plus", A1 + ' and stat_family=="Total" and total_ladder_bin.isin(["2","3-4","5+"])'),
    ("R3_redteam", "rt3:A1_3families", A1 + ' and has_3_families=="yes"'),
    ("R3_redteam", "rt3:A2_ladder8plus", A2 + ' and ladder_bin=="8+"'),
    ("R3_redteam", "rt3:A2_mlgame_yes", A2 + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:A2_nonTotal", A2 + ' and stat_family!="Total"'),
    ("R3_redteam", "rt3:A3_mlgame_yes", A3 + ' and has_ML_in_game=="yes"'),
    ("R3_redteam", "rt3:A3_mlgame_no", A3 + ' and has_ML_in_game=="no"'),
    ("R3_redteam", "rt3:A3_total_ladder5plus", A3 + ' and stat_family=="Total" and total_ladder_bin=="5+"'),
]

for fam, nm, expr in NAMED:
    sub = d.query(expr).copy()
    if len(sub) < MIN_N:
        continue
    mk = mask_key(sub)
    if mk in seen_masks or mk in prior_mask_hashes:
        dedup_skipped += 1
        if mk in prior_mask_hashes:
            prior_dup_skipped += 1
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

p_all = np.concatenate([all_prev, led["p_cluster"].to_numpy()]) if len(all_prev) else led["p_cluster"].to_numpy()
q_all = bh_q(p_all)
led["q_bh_combined"] = q_all[len(all_prev):] if len(all_prev) else q_all
led["bh_pass_new"] = led["q_bh_new"] <= BH_Q
led["bh_pass_combined"] = led["q_bh_combined"] <= BH_Q
led["bonf_pass"] = led["p_bonf_new"] <= ALPHA_BONF
led["fold_ok"] = led["fold_ok"].astype(bool)
led["discovery_pass"] = led["bh_pass_new"] & led["bh_pass_combined"] & led["bonf_pass"] & led["fold_ok"]
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
led = led.sort_values(["p_cluster", "n"], ascending=[True, False]).reset_index(drop=True)
led.to_csv(os.path.join(OUT, "ledger_new_R3_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Red-team table: prior reference cells + new controls + concentration metrics
# ---------------------------------------------------------------------------
REFS = [
    ("R2_KEEP_top", K),
    ("R2_2nd_highTotalBin_side_no_15m", M),
    ("R2_3rd_highTotalBin_15m_all", M2),
    ("R2_KEEP4_spread_narrow60_deepalt", 'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and alt_dist_bin==">15"'),
    ("R1_AVOID_rel_width_gt15", 'rel_width_bin==">15%"'),
    ("R1_AVOID_legs_game_5_10", 'legs_game_bin=="5-10"'),
    ("R1_AVOID_Total_60m", 'stat_family=="Total" and time_exact=="60m"'),
    ("R1_KEEP_game_spread_8_14_side_no", 'game_spread_bin=="8-14" and side=="no"'),
    ("R1_KEEP_ML_yes60", 'stat_family=="ML" and side=="yes" and time_exact=="60m"'),
]
rt_rows = []
for rid, expr in REFS:
    sub = d.query(expr).copy()
    if len(sub) == 0:
        continue
    rec = {"redteam_id": rid, "relation": "prior_reference", "family": "prior_reference",
           "cell": rid, "rule": expr, "source": "prior ledger / recomputed"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rec.update(concentration_stats(sub))
    rt_rows.append(rec)

# special dedup-reduced subsets for R2 top cells (not single-leg masks -> not ledger variants)
def add_special(rid, sub, rule):
    rec = {"redteam_id": rid, "relation": "dedup_diagnostic", "family": "R3_redteam_special",
           "cell": rid, "rule": rule, "source": "computed subset"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rec.update(concentration_stats(sub))
    rt_rows.append(rec)

k_sub = d.query(K).copy()
if len(k_sub):
    add_special("rt3:K_one_per_game_maxask", k_sub.sort_values("ask", ascending=False).groupby("game", as_index=False).first(),
                K + " | one leg per game (highest ask)")
    add_special("rt3:K_one_per_teamgame_maxask", k_sub.sort_values("ask", ascending=False).groupby(["game", "team_tok"], as_index=False).first(),
                K + " | one leg per team-game (highest ask)")
    # exclude top game(s) by size / by lowest edge contribution
    gstat = k_sub.groupby("game").agg(n=("hit", "size"), edge_sum=("hit", "mean")).copy()
    gdiff = k_sub.assign(diff=k_sub["hit"] - k_sub["price"]).groupby("game")["diff"].mean().sort_values()
    worst = gdiff.index[:1].tolist()
    add_special("rt3:K_excl_worst_game", k_sub[~k_sub["game"].isin(worst)], K + " | exclude lowest-edge game")
    worst3 = gdiff.index[:3].tolist()
    add_special("rt3:K_excl_worst_3games", k_sub[~k_sub["game"].isin(worst3)], K + " | exclude 3 lowest-edge games")
    add_special("rt3:K_excl_Oct24", k_sub[k_sub["date"] != "2026-10-24"], K + " | exclude 2026-10-24")

m_sub = d.query(M).copy()
if len(m_sub):
    add_special("rt3:M_one_per_game_maxask", m_sub.sort_values("ask", ascending=False).groupby("game", as_index=False).first(),
                M + " | one leg per game (highest ask)")
    add_special("rt3:M_excl_worst_game", m_sub[m_sub["game"] != m_sub.assign(diff=m_sub["hit"] - m_sub["price"]).groupby("game")["diff"].mean().idxmin()],
                M + " | exclude lowest-edge game")

rt_new = led[led["family"] == "R3_redteam"].copy()
for _, r in rt_new.iterrows():
    expr = next(e for fam, nm, e in NAMED if nm == r["cell"])
    sub = d.query(expr).copy()
    rec = {"redteam_id": r["cell"], "relation": "new_R3_control", "family": "R3_redteam",
           "cell": r["cell"], "rule": expr, "source": "R3 ledger"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rec.update(concentration_stats(sub))
    rt_rows.append(rec)

# extra concentration diagnostics for top new grid cells (not counted as new variants; already in ledger)
EXTRAS = [
    ("ex:ladder7_side_no_60_narrow", 'ladder_bin=="7" and side=="no" and time_exact=="60m" and width_fine=="<=1c"'),
    ("ex:game_tickers_7_10", 'game_tickers_bin2=="7-10"'),
    ("ex:game_tickers_7_10_60", 'game_tickers_bin2=="7-10" and time_exact=="60m"'),
    ("ex:game_rows_5_8", 'game_rows_bin2=="5-8"'),
    ("ex:game_rows_5_8_60", 'game_rows_bin2=="5-8" and time_exact=="60m"'),
    ("ex:game_tickers_7_10_Total", 'game_tickers_bin2=="7-10" and stat_family=="Total"'),
]
for rid, expr in EXTRAS:
    sub = d.query(expr).copy()
    if len(sub) == 0:
        continue
    rec = {"redteam_id": rid, "relation": "extra_grid_diagnostic", "family": "R3_extra",
           "cell": rid, "rule": expr, "source": "R3 ledger cell"}
    rec.update(base_stats(sub))
    rec.update(lodo_stats(sub))
    rec.update(concentration_stats(sub))
    rt_rows.append(rec)

rt = pd.DataFrame(rt_rows)
rt.to_csv(os.path.join(OUT, "redteam_R3_NCAAF.csv"), index=False)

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
    for kk in keys:
        v = r.get(kk, None)
        if v is None:
            out[kk] = None
        elif isinstance(v, float) and pd.isna(v):
            out[kk] = None
        else:
            out[kk] = v.item() if hasattr(v, "item") else v
    return out


top_keep = led[led["tier"] == "KEEP"].sort_values(["p_cluster", "n"], ascending=[True, False]).head(20)
top_avoid = led[led["tier"] == "AVOID"].sort_values(["p_cluster", "n"], ascending=[True, False]).head(20)
disc_keep = led[(led["tier"] == "KEEP") & led["discovery_pass"]].sort_values("p_cluster").head(20)
disc_avoid = led[(led["tier"] == "AVOID") & led["discovery_pass"]].sort_values("p_cluster").head(20)

frozen = {
    "study": "GB200-033-R3 refill pass 3 NCAAF A_band_situations",
    "frozen_before_holdout": True,
    "official_holdout_rows_in_extracts": int(len(hold)),
    "note": "No official NCAAF holdout rows >=2026-12-28 in kalshi_legs_85_95 or real_distinct_legs. Rules below were selected on discovery only. Supplemental one-game export scored separately.",
    "r3_discovery_keep": [compress_row(r) for _, r in disc_keep.iterrows()],
    "r3_discovery_avoid": [compress_row(r) for _, r in disc_avoid.iterrows()],
    "top_new_keep": [compress_row(r) for _, r in top_keep.head(10).iterrows()],
    "top_new_avoid": [compress_row(r) for _, r in top_avoid.head(10).iterrows()],
    "prior_broad_rules_for_holdout": [
        {"name": "PRIOR_AVOID_Total", "definition": "stat_family == Total (game total only)", "source": "GB200-033 / R1"},
        {"name": "PRIOR_AVOID_Total_side_no", "definition": "stat_family == Total and side == no", "source": "GB200-033"},
        {"name": "PRIOR_AVOID_side_yes", "definition": "side == yes", "source": "GB200-033"},
        {"name": "PRIOR_AVOID_ask_0.89_0.91", "definition": "0.89 <= fill_price < 0.91", "source": "GB200-033"},
    ],
}
with open(os.path.join(OUT, "frozen_rules_R3.json"), "w") as fh:
    json.dump(frozen, fh, indent=1, default=str)

# ---------------------------------------------------------------------------
# Reference slices, real distinct / model gap check, summary
# ---------------------------------------------------------------------------
ref_rows = []
ref_slices = [
    ("all", pd.Series(True, index=d.index)),
    ("Spread", d["stat_family"] == "Spread"),
    ("Total", d["stat_family"] == "Total"),
    ("ML", d["stat_family"] == "ML"),
    ("side=no", d["side"] == "no"),
    ("side=yes", d["side"] == "yes"),
    ("narrow<=1c", d["width_fine"] == "<=1c"),
    ("60m", d["quote_minutes_before_start"] == 60),
    ("paired_ticker", d["paired_ticker"] == "yes"),
    ("team_has_ml", d["team_has_ml"] == "yes"),
    ("ladder8+ spread", (d["stat_family"] == "Spread") & (d["ladder_bin"] == "8+")),
    ("ladder7 spread", (d["stat_family"] == "Spread") & (d["ladder_bin"] == "7")),
    ("total_ladder5+", (d["stat_family"] == "Total") & (d["total_ladder_bin"] == "5+")),
    ("quote_phase <=15", d["quote_phase"] == "<=15m"),
    ("quote_phase 16-29", d["quote_phase"] == "16-29m"),
    ("quote_phase >=120", d["quote_phase"] == ">=120m"),
    ("ask_q 0.93-0.95", d["ask_q"] == "0.93-0.95"),
    ("ask_q 0.85-0.88", d["ask_q"] == "0.85-0.88"),
]
for name, mask in ref_slices:
    sub = d[mask]
    if len(sub) == 0:
        continue
    rec = {"slice": name}
    rec.update(base_stats(sub))
    ref_rows.append(rec)
pd.DataFrame(ref_rows).to_csv(os.path.join(OUT, "reference_slices_R3_NCAAF.csv"), index=False)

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
    "study": "GB200-033-R3 refill pass 3 NCAAF A_band_situations",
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
    "prior_variants": int(prior_total),
    "prior_breakdown": prior_m_by_file,
    "new_variants_evaluated": int(m_new),
    "skipped_small_cells": int(skipped_small),
    "dedup_skipped": int(dedup_skipped),
    "prior_mask_dups_skipped": int(prior_dup_skipped),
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
    "frozen_rules_file": "frozen_rules_R3.json",
}
with open(os.path.join(OUT, "summary_R3_NCAAF.json"), "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

mt = {
    "recorded_pt": "2026-12-30",
    "lane": "00_FBQ-GB200-033-R3",
    "study": "GB200-033-R3 refill pass 3 A_band_situations NCAAF",
    "families": ["R3_new_grid", "R3_named", "R3_redteam"],
    "new_variants_tested": int(m_new),
    "prior_variants_combined": int(prior_total),
    "total_considered": int(prior_total + m_new),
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
with open(os.path.join(OUT, "multiple_testing_ledger_R3.jsonl"), "w") as fh:
    fh.write(json.dumps(mt) + "\n")

print("\nNEW variants:", m_new, "prior total:", prior_total,
      "prior-mask dups skipped:", prior_dup_skipped)
print("BH new:", summary["new_bh_pass"],
      "BH combined:", summary["new_bh_combined_pass"],
      "Bonf:", summary["new_bonf_pass"], "fold_ok:", summary["new_fold_ok"],
      "discovery:", summary["new_discovery_pass"])
print("KEEP discovery:", summary["new_keep_discovery_pass"],
      "AVOID discovery:", summary["new_avoid_discovery_pass"])
cols = ["cell", "family", "tier", "n", "hit", "price", "edge", "edge_mid",
        "folds_tested", "folds_same_sign", "p_cluster", "q_bh_new",
        "q_bh_combined", "bonf_pass", "discovery_pass", "verdict"]
print("\nTop 25 new by p_cluster:")
print(led.head(25)[cols].to_string(index=False))
print("\nTop KEEP by p_cluster:")
print(top_keep.head(20)[cols].to_string(index=False))
print("\nTop AVOID by p_cluster:")
print(top_avoid.head(15)[cols].to_string(index=False))
print("\nDiscovery KEEP:")
print(disc_keep[cols].to_string(index=False) if len(disc_keep) else "None")
print("\nDiscovery AVOID:")
print(disc_avoid[cols].head(20).to_string(index=False) if len(disc_avoid) else "None")
print("\nRed-team refs:")
print(rt[["redteam_id", "n", "hit", "price", "edge", "edge_mid", "folds_same_sign",
          "p_cluster", "lodo_min_edge", "logo_min_edge", "top1_game_share",
          "edge_excl_top1game", "edge_excl_top5games", "game_mean_p"]].to_string(index=False))
print("\nDONE", json.dumps(mt))
