#!/usr/bin/env python3
"""GB200-034-R3 - NCAAF B_nearlocks refill pass 3. Research only; read-only inputs.

Question: find NCAAF legs that are truly 97-99%+ (near-locks) by market and situation,
and check whether the price already reflects it. Report how many such legs exist per slate.

R3 does NEW tests only (no identical repeat of prior 034 passes / 033 / 039):
  A. Kalshi 85-95 NCAAF: join the 2026 point-in-time schedule (ET dates; strictly-prior
     team win rate / margin / division / AP rank / week / site) and test new near-lock
     variants on the ask rung x Spread side=no/yes x team position x line band x team
     strength / opponent strength / division / rank / week, plus price-reflection cells.
  B. Historical 2023-2024 closing consensus ML: new contexts (top-10 ranked favourite,
     both ranked, ranked x week/site/conf/spread/division, new cuts 0.91/0.935/0.945/
     0.955/0.965) and red-team of the R2 confirmed temporal rule.
  C. Supplemental real-ticket export: new fill-price variants; same single settled
     holdout game (2026-12-29 HOU-ORE) scored once at the end; no fresh holdout rows.
  D. Red-team R2 candidates with schedule mechanism, margin-of-safety (actual team win
     margin vs ticker win-by threshold) and leave-one-date / leave-one-game controls.

Holdout: main Kalshi extract and real_distinct_legs cfb have 0 rows >= 2026-12-28.
Therefore no Kalshi rule can be CONFIRMED; discovery passers are INCONCLUSIVE_NO_HOLDOUT.
"""
import hashlib
import json
import math
import os
import re
from datetime import datetime
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.stats import binom

ROOT = "/workspace/master-betting"
BASE = f"{ROOT}/research/gb200_zero_miss"
INP = f"{BASE}/inputs"
LAKE = f"{ROOT}/data/lake/sport=ncaaf/table="
OUT = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R3_ncaaf_B_near_work"
JOIN_CSV = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-038-R1_ncaaf_F_subm_work/join_games_038.csv"
PIT = f"{ROOT}/research/main_line_75/datasets/ncaaf_games_pit.parquet"
EXPORT = f"{ROOT}/research/claude_handoff/real_ticket_legs_export.csv"
PRIOR_034_FP = f"{ROOT}/research/freebuff_runs/gb200_034_work/out/ledger_kalshi85_95_NCAAF.csv"
PRIOR_034_FP_HIST = f"{ROOT}/research/freebuff_runs/gb200_034_work/out/ledger_historical_nearlocks.csv"
PRIOR_034_R1 = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R1_ncaaf_B_near_work/ledger_kalshi_new_034.csv"
PRIOR_034_R1_REAL = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R1_ncaaf_B_near_work/ledger_real_new_034.csv"
PRIOR_034_R2 = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R2_ncaaf_B_near_work/ledger_kalshi_new_R2.csv"
PRIOR_034_R2_HIST = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R2_ncaaf_B_near_work/ledger_historical_new_R2.csv"
PRIOR_034_R2_EXP = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R2_ncaaf_B_near_work/ledger_export_R2.csv"
PRIOR_033 = f"{ROOT}/research/freebuff_runs/gb200_033_work/out/ledger_kalshi85_95_NCAAF.csv"
PRIOR_033_R1 = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-033-R1_work/ledger_new_NCAAF.csv"
HOLDOUT_DATE = "2026-12-28"
MIN_N_MAIN = 50
MIN_FOLD_N_MAIN = 15
MIN_N_HIST = 10
MIN_N_EXPORT = 5
BH_Q = 0.10
ALPHA_BONF = 0.05
os.makedirs(OUT, exist_ok=True)

# Known wrong fuzzy schedule matches in 038-R1 join_games_038.csv (fixed by 039-R2)
FIX_MAP = {
    "NCAAF:26SEP19SUUUST": "401868159",
    "NCAAF:26SEP05USTUND": "401867875",
    "NCAAF:26OCT24USTMRST": "401868266",
    "NCAAF:26OCT31MEURI": "401866676",
    "NCAAF:26NOV21UNHME": "401866699",
    "NCAAF:26NOV14DRKEUST": "401868260",
    "NCAAF:26OCT24SEMOEIU": "401868182",
    "NCAAF:26SEP12SEMOSIU": "401867890",
    "NCAAF:26NOV07SEMOTNST": "401868200",
}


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
    n = len(diff)
    if n == 0:
        return (float("nan"), float("nan"), 0)
    s = pd.Series(np.asarray(diff, dtype=float)).groupby(np.asarray(clusters)).sum()
    g = len(s)
    total = float(np.sum(diff))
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
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def poisson_binomial_sf(probs, k):
    probs = np.asarray(probs, dtype=float)
    probs = probs[np.isfinite(probs)]
    n = len(probs)
    if n == 0:
        return 1.0
    k = int(k)
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    dp = np.zeros(n + 1)
    dp[0] = 1.0
    m = 0
    for p in probs:
        m += 1
        dp[1:m + 1] = dp[1:m + 1] * (1.0 - p) + dp[:m] * p
        dp[0] *= (1.0 - p)
    return float(dp[k:].sum())


def mask_sig(mask):
    idx = np.flatnonzero(np.asarray(mask, dtype=bool)).astype(np.int64)
    return hashlib.md5(idx.tobytes()).hexdigest()


def fold_of(d, cuts=("2026-10-17", "2026-11-07")):
    if d <= cuts[0]:
        return "F1"
    if d <= cuts[1]:
        return "F2"
    return "F3"


def base_stats(sub, cluster_col="cluster", date_col="date", fold_col="fold",
               min_fold_n=MIN_FOLD_N_MAIN, price_col="ask"):
    n = int(len(sub))
    hits = float(sub["hit"].sum()) if n else 0.0
    hit = hits / n if n else float("nan")
    price = float(sub[price_col].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    wlo, whi = wilson(hits, n)
    if n:
        diff = sub["hit"].to_numpy(dtype=float) - sub[price_col].to_numpy(dtype=float)
        z_g, p_g, ng = cluster_test(diff, sub[cluster_col].to_numpy())
        z_d, p_d, nd = cluster_test(diff, sub[date_col].to_numpy())
        if hit >= price:
            p_binom = float(binom.sf(int(hits) - 1, n, price))
        else:
            p_binom = float(binom.cdf(int(hits), n, price))
        p_hit97 = float(binom.sf(int(hits) - 1, n, 0.97))
    else:
        z_g = p_g = z_d = p_d = ng = nd = float("nan")
        p_binom = p_hit97 = float("nan")
    p_cons = max(p_g, p_d, p_binom) if all(np.isfinite([p_g, p_d, p_binom])) else (p_binom if np.isfinite(p_binom) else 1.0)
    folds = {}
    if fold_col in sub.columns:
        for f in sorted(sub[fold_col].dropna().unique()):
            fs = sub[sub[fold_col] == f]
            fn = int(len(fs))
            if fn == 0:
                continue
            fh = float(fs["hit"].mean())
            fp = float(fs[price_col].mean())
            folds[f] = {"n": fn, "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in folds if folds[f]["n"] >= min_fold_n]
    same = int(sum(1 for f in tested if np.sign(folds[f]["edge"]) == np.sign(edge))) if n else 0
    mid = float(sub["mid"].mean()) if n and "mid" in sub.columns else float("nan")
    bid = float(sub["bid"].mean()) if n and "bid" in sub.columns else float("nan")
    return {
        "n": n, "hits": int(hits), "hit": hit, "price": price, "bid": bid, "mid": mid,
        "edge": edge, "edge_mid": hit - mid if n else float("nan"),
        "edge_bid": hit - bid if n else float("nan"),
        "wilson_lo": wlo, "wilson_hi": whi,
        "edge_wilson_lo": wlo - price if n else float("nan"),
        "clusters": ng, "games": int(sub["gamecode"].nunique()) if "gamecode" in sub.columns else int(sub["game"].nunique()),
        "dates": int(sub[date_col].nunique()) if date_col in sub.columns else 0,
        "z_cluster": z_g, "p_cluster": p_g, "z_date": z_d, "p_date": p_d,
        "p_binom": p_binom, "p_cons": p_cons, "p_hit97": p_hit97,
        "folds": folds,
        "fold_edges": ";".join(f"{f}:{folds[f]['edge']:+.4f}(n={folds[f]['n']})" for f in sorted(folds)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": bool(len(tested) >= 2 and same == len(tested)),
    }


def redteam_metrics(sub, price_col="ask", cluster_col="cluster"):
    if len(sub) == 0:
        return {}
    n = int(len(sub))
    hit = float(sub["hit"].mean())
    price = float(sub[price_col].mean())
    edge = hit - price
    diff = sub["hit"].to_numpy(float) - sub[price_col].to_numpy(float)
    _, p_g, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    _, p_d, nd = cluster_test(diff, sub["date"].to_numpy())
    date_stats = sub.groupby("date").agg(n=("hit", "size"), hit=("hit", "mean"), price=(price_col, "mean"))
    top_date = date_stats["n"].idxmax()
    rest_d = sub[sub["date"] != top_date]
    drop_top_date = float(rest_d["hit"].mean() - rest_d[price_col].mean()) if len(rest_d) else float("nan")
    lodo = []
    for dt_ in date_stats.index:
        s2 = sub[sub["date"] != dt_]
        if len(s2) >= 20:
            lodo.append(float(s2["hit"].mean() - s2[price_col].mean()))
    game_stats = sub.groupby("game").agg(n=("hit", "size"), hit=("hit", "mean"), price=(price_col, "mean"))
    top_game = game_stats["n"].idxmax()
    rest_g = sub[sub["game"] != top_game]
    drop_top_game = float(rest_g["hit"].mean() - rest_g[price_col].mean()) if len(rest_g) else float("nan")
    logo = []
    for g_ in game_stats.index:
        s2 = sub[sub["game"] != g_]
        if len(s2) >= 50:
            logo.append(float(s2["hit"].mean() - s2[price_col].mean()))
    sort_cols = [c for c in ["date", "game", "line", "ask", "kalshi_ticker"] if c in sub.columns]
    tmp = sub.sort_values(sort_cols, na_position="first")
    one = tmp.drop_duplicates(["date", "game"], keep="last")
    one_hit = float(one["hit"].mean()) if len(one) else float("nan")
    one_edge = one_hit - float(one[price_col].mean()) if len(one) else float("nan")
    one_p = float(binom.sf(int(one["hit"].sum()) - 1, len(one), float(one[price_col].mean()))) if len(one) else float("nan")
    game_all = game_stats["hit"].apply(lambda x: 1.0 if x >= 1.0 - 1e-12 else 0.0)
    return {
        "n": n, "hits": int(sub["hit"].sum()), "hit": hit, "ask": price, "edge": edge,
        "p_game": p_g, "p_date": p_d, "p_cons": max(p_g, p_d), "clusters": ng,
        "dates": int(sub["date"].nunique()), "games": int(sub["game"].nunique()),
        "top_date": str(top_date), "top_date_share": float(date_stats.loc[top_date, "n"] / n),
        "drop_top_date_edge": drop_top_date,
        "lodo_min": float(np.min(lodo)) if lodo else float("nan"),
        "lodo_max": float(np.max(lodo)) if lodo else float("nan"), "lodo_n": len(lodo),
        "top_game": str(top_game), "top_game_share": float(game_stats.loc[top_game, "n"] / n),
        "drop_top_game_edge": drop_top_game,
        "logo_min": float(np.min(logo)) if logo else float("nan"),
        "logo_max": float(np.max(logo)) if logo else float("nan"), "logo_n": len(logo),
        "one_leg_per_game_n": int(len(one)), "one_leg_per_game_hits": int(one["hit"].sum()),
        "one_leg_per_game_hit": one_hit, "one_leg_per_game_edge": one_edge,
        "one_leg_per_game_p_binom": one_p,
        "games_all_legs_hit_rate": float(game_all.mean()) if len(game_all) else float("nan"),
    }


print("Loading Kalshi NCAAF 85-95 extract (read-only)...")
k = pd.read_csv(f"{INP}/kalshi_legs_85_95.csv.gz")
cf = k[k["sport"] == "NCAAF"].copy().reset_index(drop=True)
cf["date"] = cf["date"].astype(str)
cf["ask"] = pd.to_numeric(cf["ask"], errors="coerce").round(2)
cf["bid"] = pd.to_numeric(cf["bid"], errors="coerce").round(2)
cf["hit"] = pd.to_numeric(cf["outcome_hit"], errors="coerce")
cf = cf[cf["ask"].notna() & cf["hit"].notna()].copy().reset_index(drop=True)
cf["mid"] = ((cf["ask"] + cf["bid"]) / 2.0).round(4)
cf["width"] = (cf["ask"] - cf["bid"]).round(3)
cf["ask_int"] = (cf["ask"] * 100).round().astype(int)
cf["cluster"] = cf["date"] + "|" + cf["game"].astype(str)
cf["fold"] = cf["date"].map(fold_of)
cf["series"] = cf["kalshi_ticker"].str.split("-").str[0]
cf["suffix"] = cf["kalshi_ticker"].str.rsplit("-", n=1).str[1]
cf["gamecode"] = cf["kalshi_ticker"].str.split("-").str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
cf["line"] = pd.to_numeric(cf["suffix"].str.extract(r"(\d+)$")[0], errors="coerce")
cf["teamcode"] = cf["suffix"].str.replace(r"\d+$", "", regex=True)
cf["team_pos_r2"] = cf.apply(lambda r: (
    "first" if str(r["teamcode"]) and str(r["gamecode"]).find(str(r["teamcode"])) == 0 else
    ("second" if str(r["teamcode"]) and str(r["gamecode"]).find(str(r["teamcode"])) > 0 else "na")), axis=1)
cf["team_pos"] = cf["team_pos_r2"].map({"first": "away", "second": "home", "na": "na"})
# totals have no team code in suffix -> team_pos na
cf.loc[cf["stat_family"] == "Total", "team_pos"] = "na"
cf.loc[cf["stat_family"] == "Total", "team_pos_r2"] = "na"

hold_a = cf[cf["date"] >= HOLDOUT_DATE].copy()
assert len(hold_a) == 0, "Unexpected NCAAF holdout rows in Kalshi extract"
cf = cf[cf["date"] < HOLDOUT_DATE].copy().reset_index(drop=True)

cf["ask_exact_hi"] = np.select(
    [cf["ask_int"] == 95, cf["ask_int"] == 94, cf["ask_int"] == 93],
    ["eq95", "eq94", "eq93"], default="le92")
cf["ask_rung_r3"] = cf["ask_exact_hi"].copy()
cf["width_narrow"] = np.select(
    [cf["width"] <= 0.0101, cf["width"] <= 0.0201, cf["width"] <= 0.0501],
    ["<=1c", "2c", "3-5c"], default=">5c")
tq = cf["quote_minutes_before_start"]
cf["quote_bin"] = np.select(
    [tq <= 20, tq <= 45, tq <= 60], ["<=20m", "21-45m", "46-60m"], default=">60m")
mod = cf.groupby(["date", "gamecode", "stat_family"])["line"].agg(
    lambda x: x.dropna().value_counts().idxmax() if x.notna().any() else np.nan
).rename("modal_line").reset_index()
cf = cf.merge(mod, on=["date", "gamecode", "stat_family"], how="left")
cf["main_line_flag"] = np.select(
    [cf["line"].isna(), np.isclose(cf["line"], cf["modal_line"])],
    ["na", "main"], default="alt")
sp_m = cf["stat_family"] == "Spread"
tt_m = cf["stat_family"] == "Total"
sp_key = sp_m & cf["line"].isin([3, 7, 10, 14, 17, 21])
tt_key = tt_m & cf["line"].isin([45, 50, 55, 60, 65, 70])
cf["line_key"] = "na"
cf.loc[sp_m & sp_key, "line_key"] = "spread_key"
cf.loc[sp_m & ~sp_key, "line_key"] = "spread_nonkey"
cf.loc[tt_m & tt_key, "line_key"] = "total_key"
cf.loc[tt_m & ~tt_key, "line_key"] = "total_nonkey"
famlegs = cf.groupby(["date", "gamecode", "stat_family"])["kalshi_ticker"].transform("size")
cf["famlegs"] = famlegs
cf["game_family_legs_bin"] = pd.cut(
    famlegs, bins=[0, 3, 6, 9, 1000], right=True,
    labels=["<=3", "4-6", "7-9", ">=10"]).astype(str)
cf["famlegs_r2"] = np.select(
    [cf["famlegs"] >= 10, cf["famlegs"] >= 7], [">=10", "7-9"], default="<7")
cf["famlegs_ge7_r2"] = np.where(cf["famlegs"] >= 7, ">=7", "<7")
cf["famlegs_r3"] = np.where(cf["famlegs"] >= 7, ">=7", "<7")
sp_only = cf["stat_family"] == "Spread"
cf["line_le14_r2"] = np.select(
    [sp_only & (cf["line"] <= 14), sp_only & (cf["line"] > 14)], ["le14", "gt14"], default="na")
gmax_line = cf.groupby(["date", "gamecode", "stat_family"])["line"].transform("max")
cf["line_is_max_r2"] = np.select(
    [cf["line"].isna(), np.isclose(cf["line"], gmax_line)], ["na", "max"], default="below")

# ---- New schedule join + strictly-prior team features (read-only parquet) ----
print("Joining 2026 NCAAF schedule and building strictly-prior team features...")
j = pd.read_csv(JOIN_CSV)
j["game_id"] = j["game_id"].astype(str)
for game, gid in FIX_MAP.items():
    j.loc[j["game"] == game, "game_id"] = gid
j = j.drop_duplicates(subset=["date", "game"]).copy()
cf = cf.merge(j[["date", "game", "game_id", "match_method"]], on=["date", "game"], how="left")

s = pd.read_parquet(f"{LAKE}schedule/season=2026/part.parquet").copy()
s["game_id"] = s["game_id"].astype(str)
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["et"] = s["start_utc"].dt.tz_convert("America/New_York")
s["et_date"] = s["et"].dt.strftime("%Y-%m-%d")
s["dt"] = pd.to_datetime(s["et_date"])

# long team-game table
rows = []
for side_ in ("home", "away"):
    opp = "away" if side_ == "home" else "home"
    rows.append(pd.DataFrame({
        "game_id": s["game_id"].values, "et_date": s["et_date"].values, "dt": s["dt"].values,
        "start_utc": s["start_utc"].values, "team_id": s[f"{side_}_id"].astype(str).values,
        "team": s[f"{side_}_team"].values, "is_home": int(side_ == "home"),
        "pf": pd.to_numeric(s[f"{side_}_points"], errors="coerce").values,
        "pa": pd.to_numeric(s[f"{opp}_points"], errors="coerce").values,
    }))
long = pd.concat(rows, ignore_index=True).sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
long["margin"] = long["pf"] - long["pa"]

feat_rows = []
for tid, grp in long.groupby("team_id", sort=False):
    grp = grp.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
    dts = grp["dt"].to_numpy()
    starts = grp["start_utc"].to_numpy()
    margins = grp["margin"].to_numpy(dtype=float)
    out = []
    for i in range(len(grp)):
        pj = [jj for jj in range(i) if starts[jj] < starts[i]]
        rest = float((dts[i] - dts[pj[-1]]).astype("timedelta64[D]").astype(int)) if pj else np.nan
        pm = margins[pj] if pj else np.array([])
        pm = pm[np.isfinite(pm)]
        out.append({
            "rest": rest, "nprior": len(pj),
            "prior_win_rate": float(np.mean(pm > 0)) if len(pm) else np.nan,
            "prior_mean_margin": float(np.mean(pm)) if len(pm) else np.nan,
            "l4_margin": float(np.mean(pm[-4:])) if len(pm) else np.nan,
            "l8_margin": float(np.mean(pm[-8:])) if len(pm) else np.nan,
            "prev_margin": float(pm[-1]) if len(pm) else np.nan,
        })
    fdf = pd.DataFrame(out)
    fdf["game_id"] = grp["game_id"].values
    fdf["is_home"] = grp["is_home"].values
    feat_rows.append(fdf)
long_f = pd.concat(feat_rows, ignore_index=True)

hf = long_f[long_f["is_home"] == 1].drop(columns=["is_home"]).rename(
    columns={c: f"h_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
af = long_f[long_f["is_home"] == 0].drop(columns=["is_home"]).rename(
    columns={c: f"a_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
games = pd.DataFrame({"game_id": s["game_id"].values})
games = games.merge(hf, on="game_id", how="left").merge(af, on="game_id", how="left")
smeta = s[["game_id", "et_date", "week", "season_type", "neutral_site", "conference_game",
           "home_team", "away_team", "home_abbreviation", "away_abbreviation",
           "home_division", "away_division", "home_rank", "away_rank", "fbs_game",
           "completed", "home_points", "away_points"]].copy()
smeta = smeta.rename(columns={c: f"m_{c}" for c in smeta.columns if c != "game_id"})
games = games.merge(smeta, on="game_id", how="left")
if os.path.exists(PIT):
    pit = pd.read_parquet(PIT)
    pit = pit[pit["season"] == 2026].copy()
    pit["game_id"] = pit["game_id"].astype(str)
    pit = pit[["game_id", "home_spread", "total_line", "abs_spread"]].drop_duplicates("game_id")
    games = games.merge(pit, on="game_id", how="left")
else:
    games["home_spread"] = np.nan
    games["total_line"] = np.nan
    games["abs_spread"] = np.nan
games["m_home_points"] = pd.to_numeric(games["m_home_points"], errors="coerce")
games["m_away_points"] = pd.to_numeric(games["m_away_points"], errors="coerce")
cf = cf.merge(games, on="game_id", how="left")

pos = cf["team_pos"].to_numpy()
def side_sel(away_col, home_col):
    return np.where(pos == "away", cf[away_col], np.where(pos == "home", cf[home_col], np.nan))

cf["team_wp"] = side_sel("a_prior_win_rate", "h_prior_win_rate")
cf["opp_wp"] = side_sel("h_prior_win_rate", "a_prior_win_rate")
cf["team_marg"] = side_sel("a_prior_mean_margin", "h_prior_mean_margin")
cf["opp_marg"] = side_sel("h_prior_mean_margin", "a_prior_mean_margin")
cf["team_l4"] = side_sel("a_l4_margin", "h_l4_margin")
cf["opp_l4"] = side_sel("h_l4_margin", "a_l4_margin")
cf["team_rest"] = side_sel("a_rest", "h_rest")
cf["opp_rest"] = side_sel("h_rest", "a_rest")
cf["team_div"] = side_sel("m_away_division", "m_home_division")
cf["opp_div"] = side_sel("m_home_division", "m_away_division")
cf["team_rank"] = side_sel("m_away_rank", "m_home_rank")
cf["opp_rank"] = side_sel("m_home_rank", "m_away_rank")
cf["team_pts"] = side_sel("m_away_points", "m_home_points")
cf["opp_pts"] = side_sel("m_home_points", "m_away_points")
cf["week"] = cf["m_week"]
cf["conf_game"] = np.where(cf["m_conference_game"] == True, "yes",
                           np.where(cf["m_conference_game"] == False, "no", "na"))
cf["neutral_site"] = np.where(cf["m_neutral_site"] == True, "yes",
                              np.where(cf["m_neutral_site"] == False, "no", "na"))

# schedule coverage / diagnostics
have_game = cf["game_id"].notna()
have_team_feat = cf["team_wp"].notna() | cf["team_marg"].notna()
print("Kalshi NCAAF rows:", len(cf), "holdout:", len(hold_a),
      "dates:", cf["date"].nunique(), "games:", cf["gamecode"].nunique(),
      "ask:", cf["ask"].min(), cf["ask"].max())
print("schedule join: game_id matched", int(have_game.sum()), "/", len(cf),
      "team feature non-null", int(have_team_feat.sum()), "/", len(cf))
print("team_pos:", cf["team_pos"].value_counts().to_dict())

# ---- R3 categorical features ----
cf["line_band_r3"] = "na"
cf.loc[sp_m & (cf["line"] <= 7), "line_band_r3"] = "le7"
cf.loc[sp_m & cf["line"].between(8, 10), "line_band_r3"] = "8-10"
cf.loc[sp_m & cf["line"].between(11, 14), "line_band_r3"] = "11-14"
cf.loc[sp_m & (cf["line"] > 14), "line_band_r3"] = "gt14"
cf["team_wp_vs_opp"] = np.select(
    [cf["team_wp"] < cf["opp_wp"], cf["team_wp"] > cf["opp_wp"], cf["team_wp"] == cf["opp_wp"]],
    ["team_weaker", "team_stronger", "equal"], default="na")
cf["team_wp_bin"] = np.select(
    [cf["team_wp"] <= 0.33, cf["team_wp"] <= 0.50, cf["team_wp"] > 0.50],
    ["le0.33", "0.34-0.50", ">0.50"], default="na")
cf["opp_wp_bin"] = np.select(
    [cf["opp_wp"] < 0.50, cf["opp_wp"] <= 0.67, cf["opp_wp"] > 0.67],
    ["lt0.50", "0.50-0.67", ">0.67"], default="na")
cf["team_marg_neg"] = np.where(cf["team_marg"] < 0, "yes",
                               np.where(cf["team_marg"] >= 0, "no", "na"))
cf["team_marg_lt_opp"] = np.where(cf["team_marg"] < cf["opp_marg"], "yes",
                                  np.where(cf["team_marg"] >= cf["opp_marg"], "no", "na"))

def div_cat(td, od):
    if not isinstance(td, str) or not isinstance(od, str):
        return "na"
    td, od = td.lower(), od.lower()
    if td == "fbs" and od == "fbs":
        return "fbs_fbs"
    if td == "fbs" and od == "fcs":
        return "fbs_fcs"
    if td == "fcs" and od == "fbs":
        return "fcs_fbs"
    if td == "fcs" and od == "fcs":
        return "fcs_fcs"
    return "other"

cf["div_match"] = [div_cat(a, b) for a, b in zip(cf["team_div"], cf["opp_div"])]
tr_b = cf["team_rank"].notna()
op_b = cf["opp_rank"].notna()
cf["rank_state"] = np.select(
    [~have_team_feat, tr_b & op_b, tr_b & ~op_b, ~tr_b & op_b],
    ["na", "both_ranked", "team_only", "opp_only"], default="none")
cf["week_bin"] = np.select(
    [cf["week"].isna(), cf["week"] <= 4, cf["week"] <= 9, cf["week"] > 9],
    ["na", "w1-4", "w5-9", "w10-15"], default="na")
cf["pit_abs_spread_bin"] = np.select(
    [cf["abs_spread"].isna(), cf["abs_spread"] <= 7, cf["abs_spread"] <= 14,
     cf["abs_spread"] <= 21, cf["abs_spread"] > 21],
    ["na", "<=7", "8-14", "15-21", ">21"], default="na")
cf["pit_total_bin"] = np.select(
    [cf["total_line"].isna(), cf["total_line"] <= 45, cf["total_line"] <= 55,
     cf["total_line"] <= 65, cf["total_line"] > 65],
    ["na", "<=45", "46-55", "56-65", ">65"], default="na")

# prior exact mask signatures (first-pass 436 atoms+pairs, R1 349 cells, R2 268 cells)
_fp_atoms = [
    ("ask>=0.90", cf["ask"] >= 0.90), ("ask>=0.92", cf["ask"] >= 0.92),
    ("ask>=0.93", cf["ask"] >= 0.93), ("ask>=0.94", cf["ask"] >= 0.94),
    ("ask==0.95", cf["ask"] == 0.95),
    ("ask_band[0.92,0.93)", (cf["ask"] >= 0.92) & (cf["ask"] < 0.93)),
    ("ask_band[0.93,0.94)", (cf["ask"] >= 0.93) & (cf["ask"] < 0.94)),
    ("ask_band[0.94,0.95]", (cf["ask"] >= 0.94) & (cf["ask"] <= 0.95)),
    ("bid>=0.85", cf["bid"] >= 0.85), ("bid>=0.90", cf["bid"] >= 0.90),
    ("bid>=0.92", cf["bid"] >= 0.92), ("bid>=0.93", cf["bid"] >= 0.93),
    ("bid>=0.94", cf["bid"] >= 0.94),
    ("width<=0.01", cf["width"] <= 0.01), ("width<=0.02", cf["width"] <= 0.02),
    ("width<=0.05", cf["width"] <= 0.05), ("width<=0.10", cf["width"] <= 0.10),
    ("width>0.10", cf["width"] > 0.10),
    ("mid>=0.92", cf["mid"] >= 0.92), ("mid>=0.94", cf["mid"] >= 0.94),
    ("mid>=0.95", cf["mid"] >= 0.95),
    ("stat_family=ML", cf["stat_family"] == "ML"),
    ("stat_family=Spread", cf["stat_family"] == "Spread"),
    ("stat_family=Total", cf["stat_family"] == "Total"),
    ("side=yes", cf["side"] == "yes"), ("side=no", cf["side"] == "no"),
    ("spread_line>=7", (cf["stat_family"] == "Spread") & (cf["line"] >= 7)),
    ("spread_line>=14", (cf["stat_family"] == "Spread") & (cf["line"] >= 14)),
    ("spread_line>=21", (cf["stat_family"] == "Spread") & (cf["line"] >= 21)),
    ("total_line<=45", (cf["stat_family"] == "Total") & (cf["line"] <= 45)),
    ("total_line>=65", (cf["stat_family"] == "Total") & (cf["line"] >= 65)),
    ("total_line>=70", (cf["stat_family"] == "Total") & (cf["line"] >= 70)),
    ("quote_eq_60", cf["quote_minutes_before_start"] == 60),
    ("quote_eq_30", cf["quote_minutes_before_start"] == 30),
    ("quote<=60", cf["quote_minutes_before_start"] <= 60),
    ("quote<=120", cf["quote_minutes_before_start"] <= 120),
    ("quote>120", cf["quote_minutes_before_start"] > 120),
]
prior_sigs = set()
_fp_arr = [(nm, np.asarray(m.fillna(False), dtype=bool)) for nm, m in _fp_atoms]
for nm, m in _fp_arr:
    if m.any():
        prior_sigs.add(mask_sig(m))
for i in range(len(_fp_arr)):
    for jj in range(i + 1, len(_fp_arr)):
        mm = _fp_arr[i][1] & _fp_arr[jj][1]
        if mm.any():
            prior_sigs.add(mask_sig(mm))

r1_cols = {
    "ask_exact_hi": cf["ask_exact_hi"].astype(str).to_numpy(),
    "line_key": cf["line_key"].astype(str).to_numpy(),
    "main_line_flag": cf["main_line_flag"].astype(str).to_numpy(),
    "game_family_legs_bin": cf["game_family_legs_bin"].astype(str).to_numpy(),
    "stat_family": cf["stat_family"].astype(str).to_numpy(),
    "side": cf["side"].astype(str).to_numpy(),
    "width_narrow": cf["width_narrow"].astype(str).to_numpy(),
    "quote_bin": cf["quote_bin"].astype(str).to_numpy(),
}
n_r1_masks = 0
if os.path.exists(PRIOR_034_R1):
    r1led = pd.read_csv(PRIOR_034_R1)
    for cell in r1led["cell"].astype(str):
        mask = np.ones(len(cf), dtype=bool)
        ok = True
        for tok in cell.split("|"):
            if "=" not in tok:
                ok = False
                break
            col, val = tok.split("=", 1)
            if col not in r1_cols:
                ok = False
                break
            mask &= (r1_cols[col] == val)
        if ok and mask.any():
            prior_sigs.add(mask_sig(mask))
            n_r1_masks += 1
r2_cols = {
    "ask_exact_hi": cf["ask_exact_hi"].astype(str).to_numpy(),
    "stat_family": cf["stat_family"].astype(str).to_numpy(),
    "side": cf["side"].astype(str).to_numpy(),
    "team_pos": cf["team_pos_r2"].astype(str).to_numpy(),
    "famlegs_r2": cf["famlegs_r2"].astype(str).to_numpy(),
    "famlegs_ge7_r2": cf["famlegs_ge7_r2"].astype(str).to_numpy(),
    "line_le14_r2": cf["line_le14_r2"].astype(str).to_numpy(),
    "line_is_max_r2": cf["line_is_max_r2"].astype(str).to_numpy(),
}
n_r2_masks = 0
if os.path.exists(PRIOR_034_R2):
    r2led = pd.read_csv(PRIOR_034_R2)
    for cell in r2led["cell"].astype(str):
        mask = np.ones(len(cf), dtype=bool)
        ok = True
        for tok in cell.split("|"):
            if "=" not in tok:
                ok = False
                break
            col, val = tok.split("=", 1)
            if col not in r2_cols:
                ok = False
                break
            mask &= (r2_cols[col] == val)
        if ok and mask.any():
            prior_sigs.add(mask_sig(mask))
            n_r2_masks += 1
print("prior exact masks excluded:", len(prior_sigs),
      "(R1 cells processed:", n_r1_masks, ", R2 cells processed:", n_r2_masks, ")")

# ---- New R3 Kalshi variant cells ----
k_cells = []
def add_groupby_cells(combo, base_mask, label=None):
    sub = cf[base_mask]
    if len(sub) == 0:
        return
    for key, g in sub.groupby(combo, observed=True, dropna=False):
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) in ("na", "nan", "None") for v in key):
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        arr = np.zeros(len(cf), dtype=bool)
        arr[g.index.to_numpy()] = True
        k_cells.append((cell, arr, ",".join(combo)))

sp_no_m = (cf["stat_family"] == "Spread") & (cf["side"] == "no")
sp_yes_m = (cf["stat_family"] == "Spread") & (cf["side"] == "yes")
all_m = np.ones(len(cf), dtype=bool)
add_groupby_cells(["ask_rung_r3", "team_pos", "team_wp_vs_opp", "line_band_r3"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "team_wp_bin", "line_band_r3"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "opp_wp_bin", "line_band_r3"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "famlegs_r3", "line_band_r3"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "div_match"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "rank_state"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "week_bin"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "conf_game"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "neutral_site"], sp_no_m)
add_groupby_cells(["ask_rung_r3", "team_pos", "line_band_r3", "team_wp_vs_opp"], sp_yes_m)
add_groupby_cells(["ask_rung_r3", "stat_family", "side", "team_pos", "team_wp_vs_opp"], all_m)
add_groupby_cells(["ask_rung_r3", "stat_family", "side", "team_pos", "div_match"], all_m)

a95 = cf["ask_int"] == 95
ask9394 = cf["ask_int"].isin([93, 94])
named = [
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("named:eq95|Spread|side_no|line<=14|team_weaker",
     a95 & sp_no_m & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker|famlegs>=7",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"]) & (cf["famlegs"] >= 7)),
    ("named:eq95|Spread|side_no|away|team_weaker",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["team_wp"] < cf["opp_wp"])),
    ("named:eq95|Spread|side_no|away|line<=14|team_wp<=0.5|opp_wp>=0.5",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] <= 0.5) & (cf["opp_wp"] >= 0.5)),
    ("named:eq95|Spread|side_no|away|line<=14|team_marg<0",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_marg"] < 0)),
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker|fbs_fbs",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"]) & (cf["div_match"] == "fbs_fbs")),
    ("named:eq95|Spread|side_no|home|line<=14|team_weaker",
     a95 & sp_no_m & (cf["team_pos"] == "home") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("named:eq95|Spread|side_no|away|line<=14|opp_wp>0.67",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["opp_wp"] > 0.67)),
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker|week>=5",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"]) & (cf["week"] >= 5)),
    ("named:ask93_94|Spread|side_no|away|line<=14|team_weaker",
     ask9394 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("named:ask_le92|Spread|side_no|away|line<=14|team_weaker",
     (cf["ask_int"] <= 92) & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"])),
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker|rank_state=none",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"]) & (cf["rank_state"] == "none")),
    ("named:eq95|Spread|side_no|away|line<=14|team_weaker|pit_abs_spread_8-14",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) &
     (cf["team_wp"] < cf["opp_wp"]) & (cf["pit_abs_spread_bin"] == "8-14")),
    ("named:eq95|Spread|side_no|away|line<=14",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14)),
    ("named:eq95|Spread|side_no|away|line<=14|famlegs>=7",
     a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["famlegs"] >= 7)),
]
for cell, m in named:
    k_cells.append((cell, np.asarray(m.fillna(False), dtype=bool), "named"))

krows = []
seen_sig = set()
k_small = k_dup = k_prior = 0
for cell, mask, feats in k_cells:
    if not mask.any():
        continue
    sig = mask_sig(mask)
    if sig in seen_sig:
        k_dup += 1
        continue
    if sig in prior_sigs:
        k_prior += 1
        continue
    seen_sig.add(sig)
    sub = cf[mask]
    n = int(len(sub))
    if n < MIN_N_MAIN:
        k_small += 1
        continue
    rec = {"universe": "kalshi85_95_NCAAF_R3", "cell": cell,
           "depth": 1 if cell.startswith("named:") else len(feats.split(",")),
           "rule_features": feats}
    rec.update(base_stats(sub))
    rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
    rec["discovery_pass_cons_bh"] = False
    krows.append(rec)
kled = pd.DataFrame(krows)
m_k_new = len(kled)
if m_k_new:
    kp = kled["p_cons"].to_numpy(float)
    kled["q_bh_cons"] = bh_q(kp)
    kled["p_bonf_cons"] = np.minimum(1.0, kp * m_k_new)
    kled["q_hit97"] = bh_q(kled["p_hit97"].to_numpy(float))
    kled["bh_pass_cons"] = kled["q_bh_cons"] <= BH_Q
    kled["bonf_pass_cons"] = kled["p_bonf_cons"] <= ALPHA_BONF
    kled["discovery_pass"] = kled["bh_pass_cons"] & kled["fold_ok"]
    kled["discovery_pass_strict"] = kled["discovery_pass"] & kled["bonf_pass_cons"]
    kled["holdout_n"] = 0
    kled["holdout_hit"] = np.nan
    kled["holdout_price"] = np.nan
    kled["verdict"] = np.where(kled["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
    kled = kled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
kled.to_csv(f"{OUT}/ledger_kalshi_new_R3.csv", index=False)
print("KALSHI new R3 variants:", m_k_new, "skipped small:", k_small,
      "dup:", k_dup, "prior-exact:", k_prior)
if m_k_new:
    print("KALSHI BH(cons) pass:", int(kled["bh_pass_cons"].sum()),
          "Bonf(cons):", int(kled["bonf_pass_cons"].sum()),
          "fold_ok:", int(kled["fold_ok"].sum()),
          "disc:", int(kled["discovery_pass"].sum()),
          "disc_keep:", int((kled["discovery_pass"] & (kled["tier"] == "KEEP")).sum()))
    print(kled.sort_values("p_cons")[["cell", "tier", "n", "hits", "hit", "price", "edge",
                                      "folds_same_sign", "folds_tested", "p_cluster", "p_date",
                                      "p_binom", "p_cons", "q_bh_cons", "p_bonf_cons", "verdict"]].head(15).to_string(index=False))

# ---- Red-team R2 / R3 Kalshi candidates ----
print("\nRed-team Kalshi candidates...")
r1_cand = cf[a95 & (cf["famlegs"] >= 10)]
r2_cand = cf[a95 & sp_only & (cf["side"] == "no") & (cf["team_pos_r2"] == "first") & (cf["famlegs"] >= 7)]
r2_cand14 = r2_cand[r2_cand["line"] <= 14]
r3_a = cf[a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])]
r3_b = cf[a95 & sp_no_m & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])]
r3_c = r3_a[r3_a["famlegs"] >= 7]
r3_avoid = cf[ask9394 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])]
r2_le92 = cf[(cf["ask_exact_hi"] == "le92") & sp_only & (cf["team_pos_r2"] == "first") & (cf["famlegs"] >= 10)]
b_rt = [
    ("R1_top_eq95_famlegs>=10", r1_cand),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7", r2_cand),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7_line<=14", r2_cand14),
    ("R3_eq95_Spread_no_away_line<=14_team_weaker", r3_a),
    ("R3_eq95_Spread_no_line<=14_team_weaker", r3_b),
    ("R3_eq95_Spread_no_away_line<=14_team_weaker_famlegs>=7", r3_c),
    ("R3_AVOID_ask93-94_Spread_no_away_line<=14_team_weaker", r3_avoid),
    ("R2_le92_Spread_teamFirst_famlegs>=10", r2_le92),
]
rt_rows = []
for nm, sub in b_rt:
    rec = {"candidate": nm}
    rec.update(redteam_metrics(sub))
    rt_rows.append(rec)
rtdf = pd.DataFrame(rt_rows)
rtdf.to_csv(f"{OUT}/redteam_R3.csv", index=False)
print(rtdf[["candidate", "n", "hit", "ask", "edge", "p_game", "p_date", "dates", "games",
            "top_date_share", "drop_top_date_edge", "lodo_min", "drop_top_game_edge",
            "one_leg_per_game_hit", "one_leg_per_game_p_binom",
            "games_all_legs_hit_rate"]].to_string(index=False))

# ---- Schedule mechanism / margin-of-safety diagnostics ----
print("\nBuilding schedule mechanism and margin-of-safety diagnostics...")
def mech_summary(nm, sub):
    n = int(len(sub))
    if n == 0:
        return {"segment": nm, "n": 0}
    matched = sub["game_id"].notna() & (sub["team_wp"].notna() | sub["team_marg"].notna())
    sm = sub[matched]
    margin = pd.to_numeric(sm["team_pts"], errors="coerce") - pd.to_numeric(sm["opp_pts"], errors="coerce")
    cushion = sm["line"].astype(float) - margin
    rec = {
        "segment": nm, "n": n, "hits": int(sub["hit"].sum()),
        "hit": float(sub["hit"].mean()), "ask": float(sub["ask"].mean()),
        "edge": float(sub["hit"].mean() - sub["ask"].mean()),
        "schedule_matched_n": int(matched.sum()),
        "schedule_matched_share": float(matched.mean()),
        "team_weaker_share": float((sm["team_wp"] < sm["opp_wp"]).mean()) if len(sm) else np.nan,
        "team_wp_mean": float(sm["team_wp"].mean()) if len(sm) else np.nan,
        "opp_wp_mean": float(sm["opp_wp"].mean()) if len(sm) else np.nan,
        "team_marg_mean": float(sm["team_marg"].mean()) if len(sm) else np.nan,
        "opp_marg_mean": float(sm["opp_marg"].mean()) if len(sm) else np.nan,
        "fbs_fbs_share": float((sm["div_match"] == "fbs_fbs").mean()) if len(sm) else np.nan,
        "conf_share": float((sm["conf_game"] == "yes").mean()) if len(sm) else np.nan,
        "neutral_share": float((sm["neutral_site"] == "yes").mean()) if len(sm) else np.nan,
        "week_mean": float(sm["week"].mean()) if len(sm) else np.nan,
        "mins_win_share": float((margin > 0).mean()) if len(sm) else np.nan,
        "team_won_by_more_than_line_n": int((cushion < 0).sum()) if len(sm) else 0,
        "cushion_min": float(cushion.min()) if len(sm) else np.nan,
        "cushion_p10": float(cushion.quantile(0.10)) if len(sm) else np.nan,
        "cushion_median": float(cushion.median()) if len(sm) else np.nan,
        "cushion_max": float(cushion.max()) if len(sm) else np.nan,
    }
    return rec

mech_rows = [mech_summary(nm, sub) for nm, sub in b_rt]
mech_df = pd.DataFrame(mech_rows)
mech_df.to_csv(f"{OUT}/redteam_mechanism_R3.csv", index=False)
print(mech_df[["segment", "n", "hit", "schedule_matched_share", "team_weaker_share",
               "team_wp_mean", "opp_wp_mean", "team_marg_mean", "mins_win_share",
               "team_won_by_more_than_line_n", "cushion_min", "cushion_median"]].to_string(index=False))

# missed rows of R3 candidates
for nm, sub in [("r2_candidate_misses", r2_cand14), ("r3_a_misses", r3_a),
                ("r3_b_misses", r3_b), ("r3_c_misses", r3_c)]:
    sub[sub["hit"] == 0].to_csv(f"{OUT}/missing_rows_{nm}.csv", index=False)

# margin-of-safety closest rows for R2 candidate
r2m = r2_cand14[(r2_cand14["game_id"].notna())].copy()
r2m["team_margin"] = pd.to_numeric(r2m["team_pts"], errors="coerce") - pd.to_numeric(r2m["opp_pts"], errors="coerce")
r2m["cushion"] = r2m["line"].astype(float) - r2m["team_margin"]
r2m.sort_values("cushion")[
    ["date", "gamecode", "teamcode", "line", "team_margin", "cushion", "team_wp", "opp_wp", "hit"]
].head(20).to_csv(f"{OUT}/redteam_r2_candidate_closest_rows.csv", index=False)

# price reflection by ask rung for several situation slices
pr_rows = []
slices = [
    ("Spread_no_away_line<=14", sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14)),
    ("Spread_no_away_line<=14_team_weaker", sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("Spread_no_away_line<=14_famlegs>=7_team_weaker", sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["famlegs"] >= 7) & (cf["team_wp"] < cf["opp_wp"])),
    ("Spread_no_line<=14_team_weaker", sp_no_m & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("Spread_no_home_line<=14_team_weaker", sp_no_m & (cf["team_pos"] == "home") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
]
for sname, smask in slices:
    for rung in ["eq95", "eq94", "eq93", "le92"]:
        sub = cf[smask & (cf["ask_rung_r3"] == rung)]
        n = int(len(sub))
        if n == 0:
            continue
        hits = int(sub["hit"].sum())
        hit = hits / n
        price = float(sub["ask"].mean())
        rec = base_stats(sub)
        pr_rows.append({
            "slice": sname, "ask_rung": rung, "n": n, "hits": hits, "hit": hit,
            "ask": price, "bid": float(sub["bid"].mean()), "mid": float(sub["mid"].mean()),
            "edge": hit - price, "edge_mid": hit - float(sub["mid"].mean()),
            "p_cons": rec["p_cons"], "fold_edges": rec["fold_edges"],
            "dates": int(sub["date"].nunique()), "games": int(sub["gamecode"].nunique()),
        })
pr_df = pd.DataFrame(pr_rows)
pr_df.to_csv(f"{OUT}/redteam_price_reflection_R3.csv", index=False)
print("\nPrice reflection (hit vs ask by rung):")
print(pr_df[["slice", "ask_rung", "n", "hit", "ask", "edge", "edge_mid", "p_cons"]].to_string(index=False))

# reference segments
segs = []
def to_bool_mask(m):
    return np.asarray(pd.Series(m).fillna(False), dtype=bool)

ref_specs = [
    ("all_NCAAF_85_95", all_m),
    ("ask_eq_0.95_all", a95),
    ("ask_eq_0.95_Spread", a95 & sp_only),
    ("ask_eq_0.95_Spread_side_no", a95 & sp_only & (cf["side"] == "no")),
    ("ask_eq_0.95_Spread_side_no_away", a95 & sp_no_m & (cf["team_pos"] == "away")),
    ("ask_eq_0.95_Spread_side_no_away_line<=14", a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14)),
    ("ask_eq_0.95_Spread_side_no_away_line<=14_team_weaker", a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("ask_eq_0.95_Spread_side_no_away_line<=14_team_stronger", a95 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] > cf["opp_wp"])),
    ("ask_eq_0.95_Spread_side_no_line<=14_team_weaker", a95 & sp_no_m & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("ask_93_94_Spread_side_no_away_line<=14_team_weaker", ask9394 & sp_no_m & (cf["team_pos"] == "away") & (cf["line"] <= 14) & (cf["team_wp"] < cf["opp_wp"])),
    ("r2_80_92_Spread_teamFirst_famlegs>=10", (cf["ask_exact_hi"] == "le92") & sp_only & (cf["team_pos_r2"] == "first") & (cf["famlegs"] >= 10)),
]
for nm, mask in ref_specs:
    sub = cf[to_bool_mask(mask)]
    n = int(len(sub))
    segs.append({
        "segment": nm, "n": n, "hits": int(sub["hit"].sum()) if n else 0,
        "hit": float(sub["hit"].mean()) if n else np.nan,
        "ask": float(sub["ask"].mean()) if n else np.nan,
        "edge": float(sub["hit"].mean() - sub["ask"].mean()) if n else np.nan,
        "dates": int(sub["date"].nunique()) if n else 0,
        "games": int(sub["gamecode"].nunique()) if n else 0,
    })
seg_df = pd.DataFrame(segs)
seg_df.to_csv(f"{OUT}/reference_segments_R3.csv", index=False)
print("\nReference segments:")
print(seg_df.to_string(index=False))

# ============================================================================
# Historical 2023-2024 closing consensus ML: new contexts/cuts + red-team
# ============================================================================
print("\nBuilding historical 2023-2024 closing consensus moneyline universe...")
hrows = []
for season in (2023, 2024):
    sched = pd.read_parquet(f"{LAKE}schedule/season={season}/part.parquet")
    sched = sched[sched["completed"] == True].copy()
    lines = pd.read_parquet(f"{LAKE}closing_lines_espn/season={season}/part.parquet")
    lines = lines[lines["home_ml"].notna() & lines["away_ml"].notna()].copy()
    lines = lines[(lines["home_ml"] != 0) & (lines["away_ml"] != 0)].copy()

    def mlp(m):
        m = np.asarray(m, dtype=float)
        return np.where(m < 0, -m / (np.abs(m) + 100.0), 100.0 / (m + 100.0))

    lines["ph"] = mlp(lines["home_ml"])
    lines["pa"] = mlp(lines["away_ml"])
    lines = lines[(lines["ph"] + lines["pa"]) > 0].copy()
    lines["ph_fair"] = lines["ph"] / (lines["ph"] + lines["pa"])
    lines = lines[np.isfinite(lines["ph_fair"])].copy()
    g = lines.groupby("game_id").agg(
        ph_fair=("ph_fair", "mean"), n_books=("book", "nunique"),
        home_spread=("home_spread", "median"), total=("total", "median"),
        game_date=("game_date", "first")).reset_index()
    g["season"] = season
    m = sched[["game_id", "home_team", "away_team", "home_points", "away_points",
               "home_division", "away_division", "neutral_site", "conference_game",
               "home_rank", "away_rank", "week", "season_type"]]
    g = g.merge(m, on="game_id", how="inner")
    g["home_won"] = (g["home_points"] > g["away_points"]).astype(int)
    g["fav_home"] = (g["ph_fair"] >= 0.5).astype(int)
    g["fav_prob"] = np.where(g["fav_home"] == 1, g["ph_fair"], 1 - g["ph_fair"])
    g["fav_won"] = np.where(g["fav_home"] == 1, g["home_won"], 1 - g["home_won"])
    g["fav_div"] = np.where(g["fav_home"] == 1, g["home_division"], g["away_division"])
    g["dog_div"] = np.where(g["fav_home"] == 1, g["away_division"], g["home_division"])
    g["fav_rank"] = np.where(g["fav_home"] == 1, g["home_rank"], g["away_rank"])
    g["dog_rank"] = np.where(g["fav_home"] == 1, g["away_rank"], g["home_rank"])
    g["fav_ranked"] = g["fav_rank"].notna()
    g["both_ranked"] = g["home_rank"].notna() & g["away_rank"].notna()
    g["fav_top10"] = pd.to_numeric(g["fav_rank"], errors="coerce") <= 10
    g["fav_top5"] = pd.to_numeric(g["fav_rank"], errors="coerce") <= 5
    g["abs_spread"] = g["home_spread"].abs()
    g["date"] = pd.to_datetime(g["game_date"])
    g["fav_margin"] = np.where(g["fav_home"] == 1,
                               g["home_points"] - g["away_points"],
                               g["away_points"] - g["home_points"])
    g["fav_margin_abs"] = g["fav_margin"].abs()
    hrows.append(g)

hg = pd.concat(hrows, ignore_index=True)
hg["hit"] = hg["fav_won"].astype(int)
hg["fav_ranked_b"] = hg["fav_ranked"].astype(bool)
hg["fbs_vs_fcs_b"] = ((hg["fav_div"].astype(str).str.lower() == "fbs") &
                      (hg["dog_div"].astype(str).str.lower() == "fcs"))
hg["fbs_fbs_b"] = ((hg["fav_div"].astype(str).str.lower() == "fbs") &
                   (hg["dog_div"].astype(str).str.lower() == "fbs"))
hg["early_b"] = (hg["week"] <= 4)
hg["weeks_ge5"] = (hg["week"] >= 5)
hg["big_spread_b"] = (hg["abs_spread"] >= 17)
hg["big_spread21_b"] = (hg["abs_spread"] >= 21)
hg["fav_home_b"] = (hg["fav_home"] == 1)
hg["fav_away_b"] = (hg["fav_home"] == 0)
hg["neutral_b"] = (hg["neutral_site"] == True)  # noqa: E712
hg["conf_b"] = (hg["conference_game"] == True)  # noqa: E712
hg["low_total_b"] = (hg["total"] <= 45)
hg["high_total_b"] = (hg["total"] >= 70)
hg["top10_fav_b"] = hg["fav_top10"].astype(bool)
hg["top5_fav_b"] = hg["fav_top5"].astype(bool)
hg["both_ranked_b"] = hg["both_ranked"].astype(bool)
hg["opp_unranked_b"] = hg["dog_rank"].isna()

HCOLS = {
    "fav_ranked": hg["fav_ranked_b"].to_numpy(),
    "fbs_vs_fcs": hg["fbs_vs_fcs_b"].to_numpy(),
    "early_week<=4": hg["early_b"].to_numpy(),
    "big_spread>=17": hg["big_spread_b"].to_numpy(),
    "fav_home": hg["fav_home_b"].to_numpy(),
    "fav_away": hg["fav_away_b"].to_numpy(),
    "neutral": hg["neutral_b"].to_numpy(),
    "conf_game": hg["conf_b"].to_numpy(),
    "low_total<=45": hg["low_total_b"].to_numpy(),
    "high_total>=70": hg["high_total_b"].to_numpy(),
}
NEW_CTX = {
    "top10_fav": hg["top10_fav_b"].to_numpy(),
    "top5_fav": hg["top5_fav_b"].to_numpy(),
    "both_ranked": hg["both_ranked_b"].to_numpy(),
    "fav_ranked&week>=5": hg["fav_ranked_b"].to_numpy() & hg["weeks_ge5"].to_numpy(),
    "fav_ranked&week<=4": hg["fav_ranked_b"].to_numpy() & hg["early_b"].to_numpy(),
    "fav_ranked&fav_home": hg["fav_ranked_b"].to_numpy() & hg["fav_home_b"].to_numpy(),
    "fav_ranked&conf_game": hg["fav_ranked_b"].to_numpy() & hg["conf_b"].to_numpy(),
    "fav_ranked&big_spread>=17": hg["fav_ranked_b"].to_numpy() & hg["big_spread_b"].to_numpy(),
    "fav_ranked&fbs_fbs": hg["fav_ranked_b"].to_numpy() & hg["fbs_fbs_b"].to_numpy(),
    "fav_ranked&opp_unranked": hg["fav_ranked_b"].to_numpy() & hg["opp_unranked_b"].to_numpy(),
    "fav_ranked&low_total<=45": hg["fav_ranked_b"].to_numpy() & hg["low_total_b"].to_numpy(),
    "fbs_vs_fcs&week<=4": hg["fbs_vs_fcs_b"].to_numpy() & hg["early_b"].to_numpy(),
    "fav_unranked&big_spread>=21": (~hg["fav_ranked_b"]).to_numpy() & hg["big_spread21_b"].to_numpy(),
    "fav_home&big_spread>=17": hg["fav_home_b"].to_numpy() & hg["big_spread_b"].to_numpy(),
    "fav_away&big_spread>=17": hg["fav_away_b"].to_numpy() & hg["big_spread_b"].to_numpy(),
    "top10_fav&week<=4": hg["top10_fav_b"].to_numpy() & hg["early_b"].to_numpy(),
}
CUTS_OLD = [0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97]
CUTS_NEW = [0.91, 0.935, 0.945, 0.955, 0.965]


def hist_record(sub, name, cut, ctx):
    n = int(len(sub))
    wins = int(sub["hit"].sum())
    hit = wins / n if n else float("nan")
    price = float(sub["fav_prob"].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    if n:
        p_exact = poisson_binomial_sf(sub["fav_prob"].to_numpy(float), wins)
        _, p_date, nd = cluster_test(sub["hit"].to_numpy(float) - sub["fav_prob"].to_numpy(float),
                                     sub["date"].dt.date.astype(str).to_numpy())
        wlo, whi = wilson(wins, n)
        p_hit97 = float(binom.sf(wins - 1, n, 0.97))
    else:
        p_exact = p_date = p_hit97 = float("nan")
        nd, wlo, whi = 0, float("nan"), float("nan")
    p_cons = max(p_exact, p_date) if (np.isfinite(p_exact) and np.isfinite(p_date)) else float("nan")
    folds = {}
    for sn in (2023, 2024):
        ss = sub[sub["season"] == sn]
        fn = int(len(ss))
        if fn == 0:
            continue
        sh = int(ss["hit"].sum())
        sf = float(ss["fav_prob"].mean())
        sh_hit = sh / fn
        folds[str(sn)] = {
            "n": fn, "wins": sh, "hit": sh_hit, "price": sf, "edge": sh_hit - sf,
            "p_exact": poisson_binomial_sf(ss["fav_prob"].to_numpy(float), sh) if fn else float("nan"),
        }
    tested = [f for f in folds if folds[f]["n"] >= MIN_N_HIST]
    same = int(sum(1 for f in tested if np.sign(folds[f]["edge"]) == np.sign(edge))) if n else 0
    fold_ok = bool(len(tested) == 2 and same == 2)
    return {
        "universe": "closing_ml_espn_NCAAF_2023_2024_R3", "cell": name,
        "depth": 2 if ctx != "all" else 1, "rule_features": f"fair>={cut:.3f}|{ctx}",
        "tier": "KEEP" if edge > 0 else "AVOID",
        "n": n, "hits": wins, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi,
        "clusters": nd, "p_exact_pb": p_exact, "p_date_cluster": p_date, "p_cons": p_cons,
        "p_cluster": p_date, "p_hit97": p_hit97, "folds": folds,
        "fold_edges": ";".join(f"{f}:{folds[f]['edge']:+.4f}(n={folds[f]['n']},hit={folds[f]['hit']:.3f},fair={folds[f]['price']:.3f})" for f in sorted(folds)),
        "folds_tested": len(tested), "folds_same_sign": same, "fold_ok": fold_ok,
        "dates": int(sub["date"].dt.date.nunique()) if n else 0,
    }


# prior historical exact masks (first-pass 4 + R2 54)
prior_h_sigs = set()
if os.path.exists(PRIOR_034_FP_HIST):
    fph = pd.read_csv(PRIOR_034_FP_HIST)
    for rule in fph["rule"].astype(str):
        mm = re.search(r"fair prob>=([0-9.]+)", rule)
        if mm:
            cut = float(mm.group(1))
            mask = hg["fav_prob"].to_numpy() >= cut
            if mask.any():
                prior_h_sigs.add(mask_sig(mask))
if os.path.exists(PRIOR_034_R2_HIST):
    r2h = pd.read_csv(PRIOR_034_R2_HIST)
    for cell in r2h["cell"].astype(str):
        if "|" not in cell:
            continue
        cpart, ctx = cell.split("|", 1)
        mm = re.search(r"fair>=([0-9.]+)", cpart)
        if not mm:
            continue
        cut = float(mm.group(1))
        if ctx == "all":
            cm = np.ones(len(hg), dtype=bool)
        elif ctx in HCOLS:
            cm = HCOLS[ctx]
        else:
            continue
        mask = (hg["fav_prob"].to_numpy() >= cut) & cm
        if mask.any():
            prior_h_sigs.add(mask_sig(mask))
print("prior historical exact masks excluded:", len(prior_h_sigs))

hnew = []
hseen = set()
h_small = h_dup = h_prior = 0
specs = []
for cut in CUTS_OLD:
    for ctx in NEW_CTX:
        specs.append((cut, ctx))
for cut in CUTS_NEW:
    for ctx in ["all", "fav_ranked", "top10_fav", "fbs_vs_fcs", "fav_ranked&week>=5"]:
        specs.append((cut, ctx))
for cut, ctx in specs:
    if ctx == "all":
        cm = np.ones(len(hg), dtype=bool)
    else:
        cm = NEW_CTX[ctx] if ctx in NEW_CTX else HCOLS[ctx]
    mask = (hg["fav_prob"].to_numpy() >= cut) & cm
    if not mask.any():
        continue
    n = int(mask.sum())
    if n < MIN_N_HIST:
        h_small += 1
        continue
    sig = mask_sig(mask)
    if sig in hseen:
        h_dup += 1
        continue
    if sig in prior_h_sigs:
        h_prior += 1
        continue
    hseen.add(sig)
    sub = hg[mask]
    rec = hist_record(sub, f"fair>={cut:.3f}|{ctx}", cut, ctx)
    hnew.append(rec)
hled = pd.DataFrame(hnew)
m_h_new = len(hled)
if m_h_new:
    hp = hled["p_cons"].to_numpy(float)
    hled["q_bh_cons"] = bh_q(hp)
    hled["q_bh_exact"] = bh_q(hled["p_exact_pb"].to_numpy(float))
    hled["p_bonf_cons"] = np.minimum(1.0, hp * m_h_new)
    hled["q_hit97"] = bh_q(hled["p_hit97"].to_numpy(float))
    hled["bh_pass_cons"] = hled["q_bh_cons"] <= BH_Q
    hled["bonf_pass_cons"] = hled["p_bonf_cons"] <= ALPHA_BONF
    hled["discovery_pass"] = hled["bh_pass_cons"] & hled["fold_ok"]
    hled["discovery_pass_strict"] = hled["discovery_pass"] & hled["bonf_pass_cons"]
    def hverdict(r):
        f23 = r["folds"].get("2023", {})
        f24 = r["folds"].get("2024", {})
        if r["n"] < MIN_N_HIST or f23.get("n", 0) < MIN_N_HIST or f24.get("n", 0) < MIN_N_HIST:
            return "INCONCLUSIVE_SMALL_SAMPLE"
        if r["edge"] <= 0:
            return "NOT_CONFIRMED"
        if (r["discovery_pass"] and f23.get("hit", 0) >= 0.97 and f24.get("hit", 0) >= 0.97
                and f24.get("edge", -1) >= -0.01):
            return "CONFIRMED_TEMPORAL_2023_2024_BOOKS"
        return "NOT_CONFIRMED"
    hled["verdict"] = hled.apply(hverdict, axis=1)
    hled["holdout_n"] = np.nan
    hled = hled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
hled.to_csv(f"{OUT}/ledger_historical_new_R3.csv", index=False)
print("HIST new R3 variants:", m_h_new, "skipped small:", h_small,
      "prior-exact:", h_prior, "dup:", h_dup)
if m_h_new:
    print("HIST BH(cons):", int(hled["bh_pass_cons"].sum()),
          "Bonf:", int(hled["bonf_pass_cons"].sum()),
          "disc:", int(hled["discovery_pass"].sum()),
          "CONFIRMED:", int(hled["verdict"].str.startswith("CONFIRMED").sum()))
    print(hled.sort_values("p_cons")[["cell", "tier", "n", "hit", "price", "edge",
                                      "p_exact_pb", "p_date_cluster", "p_cons", "q_bh_cons",
                                      "p_bonf_cons", "fold_edges", "verdict"]].head(15).to_string(index=False))

# historical red-team of R2 confirmed temporal rule + top new historical cells
print("\nRed-teaming historical rules...")
def hist_rt(name, sub):
    n = int(len(sub))
    if n == 0:
        return {"rule": name, "n": 0}
    hit = float(sub["hit"].mean())
    price = float(sub["fav_prob"].mean())
    edge = hit - price
    wins = int(sub["hit"].sum())
    p_exact = poisson_binomial_sf(sub["fav_prob"].to_numpy(float), wins)
    _, p_date, nd = cluster_test(sub["hit"].to_numpy(float) - sub["fav_prob"].to_numpy(float),
                                 sub["date"].dt.date.astype(str).to_numpy())
    date_stats = sub.groupby(sub["date"].dt.date).agg(n=("hit", "size"), hit=("hit", "mean"), price=("fav_prob", "mean"))
    lodo = []
    for dt_ in date_stats.index:
        s2 = sub[sub["date"].dt.date != dt_]
        if len(s2) >= 50:
            lodo.append(float(s2["hit"].mean() - s2["fav_prob"].mean()))
    game_key = sub["home_team"].astype(str) + "|" + sub["away_team"].astype(str) + "|" + sub["date"].astype(str)
    logo = []
    for gkey in game_key.unique():
        s2 = sub[game_key != gkey]
        if len(s2) >= 50:
            logo.append(float(s2["hit"].mean() - s2["fav_prob"].mean()))
    w4 = sub[sub["week"] <= 4]
    w5 = sub[sub["week"] >= 5]
    role = sub[sub["fav_home"] == 1]
    raway = sub[sub["fav_home"] == 0]
    return {
        "rule": name, "n": n, "wins": wins, "hit": hit, "fair": price, "edge": edge,
        "p_exact_pb": p_exact, "p_date_cluster": p_date, "clusters": nd,
        "dates": int(sub["date"].dt.date.nunique()),
        "lodo_min_edge": float(np.min(lodo)) if lodo else np.nan,
        "logo_min_edge": float(np.min(logo)) if logo else np.nan,
        "week<=4_n": int(len(w4)), "week<=4_hit": float(w4["hit"].mean()) if len(w4) else np.nan,
        "week>=5_n": int(len(w5)), "week>=5_hit": float(w5["hit"].mean()) if len(w5) else np.nan,
        "fav_home_n": int(len(role)), "fav_home_hit": float(role["hit"].mean()) if len(role) else np.nan,
        "fav_away_n": int(len(raway)), "fav_away_hit": float(raway["hit"].mean()) if len(raway) else np.nan,
        "close_win<=3_n": int((sub["fav_margin"].between(1, 3)).sum()),
        "close_win<=7_n": int((sub["fav_margin"].between(1, 7)).sum()),
        "min_fav_margin": float(sub["fav_margin"].min()) if len(sub) else np.nan,
        "fav_margin_p10": float(sub["fav_margin"].quantile(0.10)) if len(sub) else np.nan,
        "fav_margin_median": float(sub["fav_margin"].median()) if len(sub) else np.nan,
    }

hrt_specs = [
    ("R2_CONFIRMED_fair>=0.90|fav_ranked", (hg["fav_prob"].to_numpy() >= 0.90) & hg["fav_ranked_b"].to_numpy()),
    ("R2_CONFIRMED_2023_only", (hg["fav_prob"].to_numpy() >= 0.90) & hg["fav_ranked_b"].to_numpy() & (hg["season"] == 2023).to_numpy()),
    ("R2_CONFIRMED_2024_only", (hg["fav_prob"].to_numpy() >= 0.90) & hg["fav_ranked_b"].to_numpy() & (hg["season"] == 2024).to_numpy()),
]
if m_h_new:
    top_h = hled[hled["verdict"].str.startswith("CONFIRMED")].head(4)
    for _, r in top_h.iterrows():
        cpart, ctx = r["cell"].split("|", 1)
        cut = float(re.search(r"fair>=([0-9.]+)", cpart).group(1))
        cm = np.ones(len(hg), dtype=bool) if ctx == "all" else (NEW_CTX[ctx] if ctx in NEW_CTX else HCOLS[ctx])
        hrt_specs.append((r["cell"], (hg["fav_prob"].to_numpy() >= cut) & cm))
hrt_rows = []
for nm, mask in hrt_specs:
    hrt_rows.append(hist_rt(nm, hg[np.asarray(mask, dtype=bool)]))
hrt_df = pd.DataFrame(hrt_rows)
hrt_df.to_csv(f"{OUT}/redteam_historical_R3.csv", index=False)
print(hrt_df[["rule", "n", "hit", "fair", "edge", "p_exact_pb", "dates", "lodo_min_edge",
              "logo_min_edge", "week<=4_n", "week<=4_hit", "week>=5_n", "week>=5_hit",
              "close_win<=3_n", "min_fav_margin"]].to_string(index=False))

# historical per-slate inventory
hinv_rows = []
for label, mask in [
    ("fair>=0.95", hg["fav_prob"].to_numpy() >= 0.95),
    ("fair>=0.97", hg["fav_prob"].to_numpy() >= 0.97),
    ("fair>=0.90&fav_ranked", (hg["fav_prob"].to_numpy() >= 0.90) & hg["fav_ranked_b"].to_numpy()),
    ("fair>=0.90&top10_fav", (hg["fav_prob"].to_numpy() >= 0.90) & hg["top10_fav_b"].to_numpy()),
]:
    s_ = hg[mask]
    for (sn, dt_), sub in s_.groupby([ "season", s_["date"].dt.date]):
        hinv_rows.append({
            "rule": label, "season": int(sn), "slate_date": str(dt_),
            "games": int(len(sub)), "wins": int(sub["hit"].sum()),
            "hit": float(sub["hit"].mean()), "price": float(sub["fav_prob"].mean()),
        })
hinv = pd.DataFrame(hinv_rows)
hinv.to_csv(f"{OUT}/per_slate_historical_R3.csv", index=False)

# ============================================================================
# Supplemental real-ticket export: new fill variants + holdout scoring
# ============================================================================
print("\nReading supplemental real-ticket export (NCAAF only)...")
ex = pd.read_csv(EXPORT)
ec = ex[ex["sport"].astype(str).str.lower() == "ncaaf"].copy()
ec["fam"] = ec["market_or_ticker"].astype(str).str.split("-").str[0]
ec["gamecode"] = ec["market_or_ticker"].astype(str).str.split("-").str[1]
ec["suf"] = ec["market_or_ticker"].astype(str).str.rsplit("-", n=1).str[1]
ec["line"] = pd.to_numeric(ec["suf"].str.extract(r"(\d+)$")[0], errors="coerce")
ec["t"] = pd.to_datetime(ec["time_placed_utc"], utc=True, errors="coerce")
ec["et_date"] = ec["t"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")

def ticker_date_fn(g):
    mm = re.match(r"^(\d{2}[A-Z]{3}\d{2})", str(g))
    if not mm:
        return None
    try:
        return datetime.strptime(mm.group(1), "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None

ec["ticker_date"] = ec["gamecode"].map(ticker_date_fn)
ec["slate_date"] = ec["et_date"].fillna(ec["ticker_date"])
ec["hit"] = np.where(ec["leg_result"] == "hit", 1.0,
                     np.where(ec["leg_result"] == "miss", 0.0, np.nan))
ec = ec.sort_values(["slate_date", "t"])
assert ec["slate_date"].notna().all(), "Missing slate date in export NCAAF rows"

def first_nonnull(s):
    s = s.dropna()
    return s.iloc[0] if len(s) else None

exd = ec.groupby(["market_or_ticker", "side"], as_index=False).agg(
    game=("game_or_event", first_nonnull), fam=("fam", first_nonnull),
    line=("line", "max"), slate_date=("slate_date", first_nonnull),
    ticket_rows=("ticket_id", "size"), fill_mean=("fill_price", "mean"),
    fill_max=("fill_price", "max"), fill_min=("fill_price", "min"),
    model_prob=("model_prob", "max"), hit_max=("hit", "max"), hit_min=("hit", "min"),
    settled_rows=("hit", "count"))
exd["hit"] = np.where(exd["settled_rows"] > 0, exd["hit_max"], np.nan)
exd["conflict"] = (exd["settled_rows"] > 0) & (exd["hit_max"] != exd["hit_min"])
exd["is_total"] = exd["fam"].astype(str).str.contains("TOTAL")
exd["is_spread"] = exd["fam"].astype(str) == "KXNCAAFSPREAD"
exd["cluster"] = exd["slate_date"].astype(str) + "|" + exd["game"].astype(str)
print("EXPORT NCAAF raw rows:", len(ec), "distinct ticker+side legs:", len(exd),
      "settled distinct:", int(exd["hit"].notna().sum()),
      "fill_mean legs:", int(exd["fill_mean"].notna().sum()),
      "model_prob legs:", int(exd["model_prob"].notna().sum()),
      "conflicts:", int(exd["conflict"].sum()))
ex_pre_all = exd[exd["slate_date"] < HOLDOUT_DATE].copy()
ex_pre_set = ex_pre_all[ex_pre_all["hit"].notna()].copy()

# prior R2 export masks/cells to avoid duplicate tests
prior_export_cells = set()
prior_export_sigs = set()
if os.path.exists(PRIOR_034_R2_EXP):
    pe = pd.read_csv(PRIOR_034_R2_EXP)
    for cell in pe["cell"].astype(str):
        if "model_prob" in cell:
            continue
        prior_export_cells.add(cell)
    # reconstruct masks for R2 cells names
    r2_exp_specs = {
        "fill_mean>=0.90": ex_pre_set["fill_mean"] >= 0.90,
        "fill_mean>=0.92": ex_pre_set["fill_mean"] >= 0.92,
        "fill_mean>=0.93": ex_pre_set["fill_mean"] >= 0.93,
        "fill_mean>=0.94": ex_pre_set["fill_mean"] >= 0.94,
        "fill_mean>=0.95": ex_pre_set["fill_mean"] >= 0.95,
        "total_family|fill_mean>=0.90": ex_pre_set["is_total"] & (ex_pre_set["fill_mean"] >= 0.90),
        "total_family|side=no|fill_mean>=0.90": ex_pre_set["is_total"] & (ex_pre_set["side"] == "no") & (ex_pre_set["fill_mean"] >= 0.90),
        "spread|side=no|fill_mean>=0.90": ex_pre_set["is_spread"] & (ex_pre_set["side"] == "no") & (ex_pre_set["fill_mean"] >= 0.90),
        "model_prob>=0.90": ex_pre_set["model_prob"] >= 0.90,
        "model_prob>=0.93": ex_pre_set["model_prob"] >= 0.93,
        "model_prob>=0.95": ex_pre_set["model_prob"] >= 0.95,
        "model_prob>=0.97": ex_pre_set["model_prob"] >= 0.97,
    }
    for nm, m in r2_exp_specs.items():
        mm = np.asarray(m.fillna(False), dtype=bool)
        if mm.any():
            prior_export_sigs.add(mask_sig(ex_pre_set.index.isin(ex_pre_set.index[mm])))

erows = []
eseen = set()
e_small = e_dup = e_prior = 0
eval_specs = []
for thr in (0.88, 0.89, 0.91, 0.92, 0.96):
    eval_specs.append((f"fill_mean>={thr:.2f}", ex_pre_set["fill_mean"] >= thr, "fill_mean"))
eval_specs += [
    ("side_yes|fill_mean>=0.90", (ex_pre_set["side"] == "yes") & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
    ("total_family|side=yes|fill_mean>=0.90", ex_pre_set["is_total"] & (ex_pre_set["side"] == "yes") & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
    ("spread|fill_mean>=0.90", ex_pre_set["is_spread"] & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
    ("total_family|fill_mean>=0.92", ex_pre_set["is_total"] & (ex_pre_set["fill_mean"] >= 0.92), "fill_mean"),
]
for thr in (0.92, 0.96):
    eval_specs.append((f"model_prob>={thr:.2f}", ex_pre_set["model_prob"] >= thr, "model_prob"))
for nm, mask, pcol in eval_specs:
    mask = np.asarray(mask.fillna(False), dtype=bool)
    sub = ex_pre_set[mask].copy()
    n = int(len(sub))
    if n < MIN_N_EXPORT:
        e_small += 1
        continue
    sig = mask_sig(ex_pre_set.index.isin(sub.index))
    if sig in eseen:
        e_dup += 1
        continue
    if sig in prior_export_sigs:
        e_prior += 1
        continue
    eseen.add(sig)
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub[pcol].mean())
    edge = hit - price
    sub["price_used"] = sub[pcol]
    rec = base_stats(sub, cluster_col="cluster", date_col="slate_date", fold_col="slate_date",
                     min_fold_n=5, price_col="price_used")
    rec.update({"universe": "real_ticket_export_NCAAF_fill_R3", "cell": nm, "depth": 1,
                "rule_features": nm, "price_kind": pcol, "tier": "KEEP" if edge > 0 else "AVOID",
                "dates": int(sub["slate_date"].nunique()), "games": int(sub["game"].nunique())})
    rec["folds"] = {}
    rec["fold_ok"] = False
    rec["verdict"] = "INCONCLUSIVE_DESCRIPTIVE" if n >= 10 else "NOT_CONFIRMED_SMALL_N"
    erows.append(rec)
eled = pd.DataFrame(erows)
m_e_new = len(eled)
if m_e_new:
    ep = eled["p_cons"].to_numpy(float)
    eled["q_bh_cons"] = bh_q(ep)
    eled["p_bonf_cons"] = np.minimum(1.0, ep * m_e_new)
    eled["bh_pass_cons"] = eled["q_bh_cons"] <= BH_Q
    eled["bonf_pass_cons"] = eled["p_bonf_cons"] <= ALPHA_BONF
    eled["fold_ok"] = False
    eled["discovery_pass"] = False
    eled = eled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
eled.to_csv(f"{OUT}/ledger_export_R3.csv", index=False)
print("EXPORT new R3 variants:", m_e_new, "skipped small:", e_small,
      "prior-exact:", e_prior, "dup:", e_dup)
if m_e_new:
    print(eled[["cell", "n", "hits", "hit", "price", "edge", "p_cluster", "p_date",
                "p_binom", "p_cons", "bh_pass_cons", "verdict"]].to_string(index=False))

# Export per-slate inventory
es_rows = []
for dt_, sub in exd.groupby("slate_date"):
    es_rows.append({
        "slate_date": dt_, "distinct_legs": int(len(sub)),
        "games": int(sub["game"].nunique()),
        "settled": int(sub["hit"].notna().sum()),
        "hits": int(sub["hit"].sum()),
        "fill_available": int(sub["fill_mean"].notna().sum()),
        "fill_ge_0.90": int((sub["fill_mean"] >= 0.90).sum()),
        "fill_ge_0.94": int((sub["fill_mean"] >= 0.94).sum()),
        "fill_ge_0.97": int((sub["fill_mean"] >= 0.97).sum()),
        "model_prob_available": int(sub["model_prob"].notna().sum()),
        "model_prob_ge_0.95": int((sub["model_prob"] >= 0.95).sum()),
        "holdout": int(str(dt_) >= HOLDOUT_DATE),
    })
esdf = pd.DataFrame(es_rows).sort_values("slate_date").reset_index(drop=True)
esdf.to_csv(f"{OUT}/per_slate_export_NCAAF_R3.csv", index=False)

# ============================================================================
# Kalshi per-slate inventory
# ============================================================================
ps_rows = []
for dt_, sub in cf.groupby("date"):
    a95_ = sub["ask_int"] == 95
    m_r1 = a95_ & (sub["famlegs"] >= 10)
    m_r2 = a95_ & (sub["stat_family"] == "Spread") & (sub["side"] == "no") & \
        (sub["team_pos_r2"] == "first") & (sub["famlegs"] >= 7) & (sub["line"] <= 14)
    m_r3a = a95_ & (sub["stat_family"] == "Spread") & (sub["side"] == "no") & \
        (sub["team_pos"] == "away") & (sub["line"] <= 14) & (sub["team_wp"] < sub["opp_wp"])
    m_r3b = a95_ & (sub["stat_family"] == "Spread") & (sub["side"] == "no") & \
        (sub["line"] <= 14) & (sub["team_wp"] < sub["opp_wp"])
    m_r3c = m_r3a & (sub["famlegs"] >= 7)
    m_avoid = (sub["ask_int"].isin([93, 94])) & (sub["stat_family"] == "Spread") & (sub["side"] == "no") & \
        (sub["team_pos"] == "away") & (sub["line"] <= 14) & (sub["team_wp"] < sub["opp_wp"])
    m_le92 = (sub["ask_exact_hi"] == "le92") & (sub["stat_family"] == "Spread") & \
        (sub["team_pos_r2"] == "first") & (sub["famlegs"] >= 10)
    ps_rows.append({
        "slate_date": dt_, "legs": int(len(sub)), "games": int(sub["gamecode"].nunique()),
        "ask_ge_0.94": int((sub["ask_int"] >= 94).sum()),
        "ask_eq_0.95": int(a95_.sum()),
        "ask_ge_0.97_observed": 0,
        "r1_eq95_famlegs10_n": int(m_r1.sum()),
        "r1_eq95_famlegs10_hits": int(sub.loc[m_r1, "hit"].sum()),
        "r2_teamfirst_famlegs7_line14_n": int(m_r2.sum()),
        "r2_teamfirst_famlegs7_line14_hits": int(sub.loc[m_r2, "hit"].sum()),
        "r3_eq95_spread_no_away_line14_teamweaker_n": int(m_r3a.sum()),
        "r3_eq95_spread_no_away_line14_teamweaker_hits": int(sub.loc[m_r3a, "hit"].sum()),
        "r3_eq95_spread_no_line14_teamweaker_n": int(m_r3b.sum()),
        "r3_eq95_spread_no_line14_teamweaker_hits": int(sub.loc[m_r3b, "hit"].sum()),
        "r3_eq95_spread_no_away_line14_teamweaker_famlegs7_n": int(m_r3c.sum()),
        "r3_eq95_spread_no_away_line14_teamweaker_famlegs7_hits": int(sub.loc[m_r3c, "hit"].sum()),
        "r3_avoid_ask9394_away_line14_teamweaker_n": int(m_avoid.sum()),
        "r3_avoid_ask9394_away_line14_teamweaker_hits": int(sub.loc[m_avoid, "hit"].sum()),
        "r2_le92_spread_teamfirst_famlegs10_n": int(m_le92.sum()),
        "r2_le92_spread_teamfirst_famlegs10_hits": int(sub.loc[m_le92, "hit"].sum()),
        "holdout": 0,
    })
psdf = pd.DataFrame(ps_rows).sort_values("slate_date").reset_index(drop=True)
psdf.to_csv(f"{OUT}/per_slate_kalshi_NCAAF_R3.csv", index=False)

# ============================================================================
# Combined new-variant ledger + multiplicity + combined-with-prior sensitivity
# ============================================================================
led_parts = []
if len(kled):
    d = kled.copy(); d["family"] = "Kalshi_R3_new"; led_parts.append(d)
if len(hled):
    d = hled.copy(); d["family"] = "Historical_R3_new"; led_parts.append(d)
if len(eled):
    d = eled.copy(); d["family"] = "Export_R3_new"; led_parts.append(d)
allnew = pd.concat(led_parts, ignore_index=True, sort=False) if led_parts else pd.DataFrame()
m_all_new = len(allnew)
if m_all_new:
    ap = allnew["p_cons"].to_numpy(float)
    allnew["q_bh_global"] = bh_q(ap)
    allnew["p_bonf_global"] = np.minimum(1.0, ap * m_all_new)
    allnew["bh_pass_global"] = allnew["q_bh_global"] <= BH_Q
    allnew["bonf_pass_global"] = allnew["p_bonf_global"] <= ALPHA_BONF
    allnew.to_csv(f"{OUT}/variant_ledger_034R3.csv", index=False)

# prior p-values for combined-with-prior sensitivity
prior_ps = []
prior_counts = {}
for nm, pth in [("gb200_033", PRIOR_033), ("gb200_033_r1", PRIOR_033_R1),
                ("gb200_034_firstpass", PRIOR_034_FP), ("gb200_034_r1", PRIOR_034_R1),
                ("gb200_034_r1_real", PRIOR_034_R1_REAL), ("gb200_034_r2", PRIOR_034_R2),
                ("gb200_034_r2_hist", PRIOR_034_R2_HIST), ("gb200_034_r2_exp", PRIOR_034_R2_EXP)]:
    if os.path.exists(pth):
        pr = pd.read_csv(pth)
        col = "p_cons" if "p_cons" in pr.columns else ("p_cluster" if "p_cluster" in pr.columns else None)
        if col:
            vals = pr[col].dropna().astype(float).tolist()
            prior_ps.extend(vals)
            prior_counts[nm] = len(vals)
if os.path.exists(PRIOR_034_FP_HIST):
    prh = pd.read_csv(PRIOR_034_FP_HIST)
    if "p_cons" in prh.columns:
        vals = prh["p_cons"].dropna().astype(float).tolist()
        prior_ps.extend(vals)
        prior_counts["gb200_034_hist_firstpass"] = len(vals)
prior_ps = np.asarray(prior_ps, dtype=float)
combined_sens = {}
if m_all_new and len(prior_ps):
    comb = np.concatenate([prior_ps, allnew["p_cons"].to_numpy(float)])
    qc = bh_q(comb)[len(prior_ps):]
    pc = np.minimum(1.0, allnew["p_cons"].to_numpy(float) * (len(prior_ps) + m_all_new))
    allnew["q_bh_with_prior"] = qc
    allnew["p_bonf_with_prior"] = pc
    allnew.to_csv(f"{OUT}/variant_ledger_034R3.csv", index=False)
    for fam in allnew["family"].unique():
        idx = (allnew["family"] == fam).to_numpy()
        combined_sens[fam] = {
            "n_variants": int(idx.sum()),
            "bh_combined_pass": int((qc[idx] <= BH_Q).sum()),
            "bonf_prior_plus_new_pass": int((pc[idx] <= ALPHA_BONF).sum()),
        }

# ============================================================================
# Candidate filters table (R3 candidates + red-team carryovers)
# ============================================================================
cand_rows = []
def add_cand(universe, rule, rec, fold_txt, holdout_n, holdout_hit, holdout_price, verdict, p_cons, q_family):
    cand_rows.append({
        "sport": "NCAAF", "universe": universe, "rule": rule,
        "discovery_n": rec.get("n", 0), "discovery_hits": rec.get("hits", 0),
        "discovery_hit": rec.get("hit", np.nan), "discovery_price": rec.get("price", np.nan),
        "discovery_edge": rec.get("edge", np.nan),
        "fold_stability": fold_txt,
        "holdout_n": holdout_n, "holdout_hit": holdout_hit, "holdout_price": holdout_price,
        "verdict": verdict, "p_cons": p_cons, "q_family": q_family,
    })

def find_kcell(cell):
    d = kled[kled["cell"] == cell]
    return d.iloc[0].to_dict() if len(d) else None

def add_k_rule(cell, desc, verdict=None, universe="kalshi85_95_NCAAF_R3"):
    r = find_kcell(cell)
    if r is None:
        return
    fold_txt = (f"F1/F2/F3 edges {r['fold_edges']}; "
                f"fold_ok={r['fold_ok']} ({r['folds_same_sign']}/{r['folds_tested']})")
    v = verdict if verdict else r["verdict"]
    add_cand(universe, desc, r, fold_txt, 0, np.nan, np.nan, v, r["p_cons"], r["q_bh_cons"])

# add top new KEEP cells with hit >= 0.97 and edge > 0 (n>=50)
if len(kled):
    top_keep = kled[(kled["tier"] == "KEEP") & (kled["hit"] >= 0.97)].sort_values(["p_cons", "n"], ascending=[True, False])
    for _, r in top_keep.head(12).iterrows():
        add_k_rule(r["cell"], r["cell"], r["verdict"])
    top_avoid = kled[(kled["tier"] == "AVOID") & (kled["n"] >= 100)].sort_values(["p_cons", "n"], ascending=[True, False])
    for _, r in top_avoid.head(4).iterrows():
        add_k_rule(r["cell"], r["cell"], r["verdict"])
if len(hled):
    for _, r in hled.sort_values(["p_cons", "n"], ascending=[True, False]).head(12).iterrows():
        f23 = r["folds"].get("2023", {}); f24 = r["folds"].get("2024", {})
        folds_txt = (f"2023 {f23.get('n',0)}n hit {f23.get('hit',np.nan):.3f} fair {f23.get('price',np.nan):.3f}; "
                     f"2024 {f24.get('n',0)}n hit {f24.get('hit',np.nan):.3f} fair {f24.get('price',np.nan):.3f}")
        add_cand("closing_ml_espn_2023_2024", r["cell"], r, folds_txt,
                 f24.get("n", 0), f24.get("hit", np.nan), f24.get("price", np.nan),
                 r["verdict"], r["p_cons"], r["q_bh_cons"])
if len(eled):
    for _, r in eled.head(6).iterrows():
        folds_txt = f"n/a (pre-holdout dates {r.get('dates',0)})"
        add_cand("real_ticket_export_NCAAF_fill", r["cell"], r, folds_txt,
                 0, np.nan, np.nan, r["verdict"], r["p_cons"], r["q_bh_cons"])
# carryover red-team rows (not new variants; explicitly labelled)
for nm, desc, sub in [
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7_line<=14", "Prior R2 top candidate (red-team carryover)", r2_cand14),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7", "Prior R2 looser candidate (red-team carryover)", r2_cand),
    ("R3_eq95_Spread_no_away_line<=14_team_weaker", "R3 schedule-strength candidate (red-team)", r3_a),
    ("R3_eq95_Spread_no_line<=14_team_weaker", "R3 schedule-strength wider candidate (red-team)", r3_b),
    ("R3_eq95_Spread_no_away_line<=14_team_weaker_famlegs>=7", "R3 schedule-strength + famlegs>=7 (red-team)", r3_c),
]:
    n = len(sub); hits = int(sub["hit"].sum()) if n else 0
    hit = hits / n if n else np.nan; price = float(sub["ask"].mean()) if n else np.nan
    rec = {"n": n, "hits": hits, "hit": hit, "price": price, "edge": hit - price if n else np.nan}
    folds = []
    for f_ in ["F1", "F2", "F3"]:
        fs = sub[sub["fold"] == f_]
        if len(fs):
            folds.append(f"{f_}:{fs['hit'].mean()-fs['ask'].mean():+.4f}(n={len(fs)})")
    add_cand("kalshi85_95_NCAAF_redteam", desc, rec, "; ".join(folds), 0, np.nan, np.nan,
             "INCONCLUSIVE_NO_HOLDOUT", np.nan, np.nan)
# holdout reference: export one-game
ex_hold_all = exd[exd["slate_date"] >= HOLDOUT_DATE].copy()
ex_hold_set = ex_hold_all[ex_hold_all["hit"].notna()].copy()
add_cand("real_ticket_export_NCAAF_fill (holdout ref)",
         "Holdout settled distinct legs (same 2026-12-29 HOU-ORE game as R1/R2)",
         {"n": int(len(ex_hold_set)), "hits": int(ex_hold_set["hit"].sum()),
          "hit": float(ex_hold_set["hit"].mean()) if len(ex_hold_set) else np.nan,
          "price": float(ex_hold_set["fill_mean"].mean()) if len(ex_hold_set) else np.nan,
          "edge": (float(ex_hold_set["hit"].mean()) - float(ex_hold_set["fill_mean"].mean())) if len(ex_hold_set) else np.nan},
         "single game; unfinalized 2026-12-30 legs excluded", int(len(ex_hold_set)),
         float(ex_hold_set["hit"].mean()) if len(ex_hold_set) else np.nan,
         float(ex_hold_set["fill_mean"].mean()) if len(ex_hold_set) else np.nan,
         "INCONCLUSIVE (1 game; no fresh holdout evidence)", np.nan, np.nan)
canddf = pd.DataFrame(cand_rows)
canddf.to_csv(f"{OUT}/candidate_filters_R3.csv", index=False)

# ============================================================================
# Frozen manifest BEFORE holdout scoring
# ============================================================================
frozen = {
    "study": "GB200-034-R3 NCAAF B_nearlocks",
    "created_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "holdout_cutoff": HOLDOUT_DATE,
    "holdout_note": ("Main Kalshi 85-95 NCAAF extract and real_distinct_legs cfb have 0 rows "
                     "on/after 2026-12-28. Supplemental export has only the already-reported "
                     "2026-12-29 HOU-ORE game; scored once below as reference."),
    "frozen_candidate_rules": canddf.to_dict(orient="records"),
    "frozen_export_rules": eled["cell"].astype(str).tolist() if len(eled) else [],
    "new_variant_counts": {"kalshi": m_k_new, "historical": m_h_new, "export": m_e_new, "total": m_all_new},
}
with open(f"{OUT}/frozen_manifest_R3.json", "w") as f:
    json.dump(frozen, f, indent=1, default=str)

# ============================================================================
# Holdout scoring (once, at the end)
# ============================================================================
holdout_summary = {
    "kalshi_holdout_rows_ge_2026_12_28": int(len(hold_a)),
    "real_distinct_cfb_holdout_rows": 0,
    "export_holdout_rows_raw": int(len(ec[(ec["slate_date"] >= HOLDOUT_DATE)])),
    "export_holdout_distinct_legs": int(len(ex_hold_all)),
    "export_holdout_settled_distinct": int(len(ex_hold_set)),
    "export_holdout_hits": int(ex_hold_set["hit"].sum()),
    "export_holdout_hit": float(ex_hold_set["hit"].mean()) if len(ex_hold_set) else None,
    "export_holdout_mean_fill": float(ex_hold_set["fill_mean"].mean()) if len(ex_hold_set) else None,
    "export_holdout_dates": sorted(ex_hold_all["slate_date"].dropna().unique().tolist()),
    "export_holdout_games": int(ex_hold_all["game"].nunique()),
    "export_holdout_frozen_rule_scores": [],
}
for cell in (eled["cell"].astype(str).tolist() if len(eled) else []):
    if "fill_mean" in cell and "|" not in cell and ">=" in cell:
        thr = float(cell.split(">=")[1])
        sub = ex_hold_set[ex_hold_set["fill_mean"] >= thr]
        holdout_summary["export_holdout_frozen_rule_scores"].append({
            "rule": cell, "n": int(len(sub)), "hits": int(sub["hit"].sum()) if len(sub) else 0,
            "hit": float(sub["hit"].mean()) if len(sub) else None,
            "mean_fill": float(sub["fill_mean"].mean()) if len(sub) else None,
        })
with open(f"{OUT}/holdout_summary_R3.json", "w") as f:
    json.dump(holdout_summary, f, indent=1, default=str)
print("\nHoldout summary:")
print(json.dumps(holdout_summary, indent=1, default=str))

# ============================================================================
# Per-slate inventory summary stats & summary JSON
# ============================================================================
def inv_stats(df, col):
    tot = int(df[col].sum())
    slates = int(df["slate_date"].nunique())
    active = int((df[col] > 0).sum())
    mx = int(df[col].max()) if slates else 0
    med = float(df[col].median()) if slates else 0.0
    return {
        "total": tot, "slates": slates, "mean_per_slate": tot / slates if slates else None,
        "active_slates": active, "mean_per_active_slate": tot / active if active else None,
        "median_per_slate": med, "max_per_slate": mx,
    }

inv_cols = {
    "ask_eq_0.95": "ask_eq_0.95",
    "ask_ge_0.97_observed": "ask_ge_0.97_observed",
    "r1_eq95_famlegs10_n": "r1_eq95_famlegs10_n",
    "r2_teamfirst_famlegs7_line14_n": "r2_teamfirst_famlegs7_line14_n",
    "r3_eq95_spread_no_away_line14_teamweaker_n": "r3_eq95_spread_no_away_line14_teamweaker_n",
    "r3_eq95_spread_no_line14_teamweaker_n": "r3_eq95_spread_no_line14_teamweaker_n",
    "r3_avoid_ask9394_away_line14_teamweaker_n": "r3_avoid_ask9394_away_line14_teamweaker_n",
    "r2_le92_spread_teamfirst_famlegs10_n": "r2_le92_spread_teamfirst_famlegs10_n",
}
kalshi_inv = {k_: inv_stats(psdf, v_) for k_, v_ in inv_cols.items()}
hist_inv = {}
for rule in ["fair>=0.95", "fair>=0.97", "fair>=0.90&fav_ranked", "fair>=0.90&top10_fav"]:
    sub = hinv[hinv["rule"] == rule]
    tot = int(sub["games"].sum())
    active = int(len(sub))
    hist_inv[rule] = {
        "total": tot, "active_slates": active,
        "mean_per_active_slate": tot / active if active else None,
        "median_per_active_slate": float(sub["games"].median()) if active else None,
        "max_per_slate": int(sub["games"].max()) if active else 0,
    }

# top slates for report
top_slates = psdf.sort_values("r2_teamfirst_famlegs7_line14_n", ascending=False).head(10)
top_slates_cols = ["slate_date", "ask_eq_0.95", "r2_teamfirst_famlegs7_line14_n",
                   "r2_teamfirst_famlegs7_line14_hits", "r3_eq95_spread_no_away_line14_teamweaker_n",
                   "r3_eq95_spread_no_line14_teamweaker_n",
                   "r3_eq95_spread_no_line14_teamweaker_hits",
                   "r2_le92_spread_teamfirst_famlegs10_n"]
top_slates[top_slates_cols].to_csv(f"{OUT}/top_slates_R3.csv", index=False)

summary = {
    "study": "GB200-034-R3 NCAAF B_nearlocks refill pass 3",
    "research_only": True,
    "created_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "kalshi_universe": {
        "n": int(len(cf)), "dates": int(cf["date"].nunique()), "games": int(cf["gamecode"].nunique()),
        "date_min": str(cf["date"].min()), "date_max": str(cf["date"].max()),
        "rows_ask_ge_0_97_observed": int((cf["ask"] >= 0.97).sum()),
        "holdout_rows_ge_2026_12_28": int(len(hold_a)),
        "overall_hit": float(cf["hit"].mean()), "overall_ask": float(cf["ask"].mean()),
        "overall_edge": float(cf["hit"].mean() - cf["ask"].mean()),
        "schedule_join_game_matched_rows": int(have_game.sum()),
        "schedule_join_team_feature_rows": int(have_team_feat.sum()),
        "team_pos_counts": cf["team_pos"].value_counts().to_dict(),
    },
    "historical_universe": {
        "games": int(len(hg)), "by_season": {str(k_): int(v_) for k_, v_ in hg.groupby("season").size().items()},
        "fair_ge_0_95": int((hg["fav_prob"] >= 0.95).sum()),
        "fair_ge_0_97": int((hg["fav_prob"] >= 0.97).sum()),
        "max_fair": float(hg["fav_prob"].max()),
    },
    "export_universe": {
        "raw_rows": int(len(ec)), "distinct_legs": int(len(exd)),
        "preholdout_distinct": int(len(ex_pre_all)), "preholdout_settled": int(len(ex_pre_set)),
        "preholdout_fill_legs": int(ex_pre_set["fill_mean"].notna().sum()),
        "preholdout_modelprob_legs": int(ex_pre_set["model_prob"].notna().sum()),
        "dates_min": str(exd["slate_date"].min()), "dates_max": str(exd["slate_date"].max()),
    },
    "prior_variants": {"prior_p_values_collected": int(len(prior_ps)), "prior_counts": prior_counts},
    "new_variant_counts": {
        "kalshi_new": m_k_new, "historical_new": m_h_new, "export_new": m_e_new,
        "total_new": m_all_new, "kalshi_skipped_small": k_small, "kalshi_skipped_dup": k_dup,
        "kalshi_skipped_prior": k_prior, "historical_skipped_small": h_small,
        "historical_skipped_dup": h_dup, "historical_skipped_prior": h_prior,
        "export_skipped_small": e_small, "export_skipped_prior": e_prior, "export_skipped_dup": e_dup,
    },
    "multiplicity": {
        "bh_q": BH_Q, "bonferroni_alpha": ALPHA_BONF,
        "kalshi_bh_cons_pass": int(kled["bh_pass_cons"].sum()) if m_k_new else 0,
        "kalshi_bonf_cons_pass": int(kled["bonf_pass_cons"].sum()) if m_k_new else 0,
        "kalshi_fold_ok": int(kled["fold_ok"].sum()) if m_k_new else 0,
        "kalshi_discovery_pass": int(kled["discovery_pass"].sum()) if m_k_new else 0,
        "kalshi_discovery_keep": int((kled["discovery_pass"] & (kled["tier"] == "KEEP")).sum()) if m_k_new else 0,
        "historical_bh_cons_pass": int(hled["bh_pass_cons"].sum()) if m_h_new else 0,
        "historical_bonf_cons_pass": int(hled["bonf_pass_cons"].sum()) if m_h_new else 0,
        "historical_discovery_pass": int(hled["discovery_pass"].sum()) if m_h_new else 0,
        "historical_confirmed_temporal": int(hled["verdict"].str.startswith("CONFIRMED").sum()) if m_h_new else 0,
        "export_bh_cons_pass": int(eled["bh_pass_cons"].sum()) if m_e_new else 0,
        "global_new_variants": m_all_new,
        "global_bh_pass": int((allnew["q_bh_global"] <= BH_Q).sum()) if m_all_new else 0,
        "global_bonf_pass": int((allnew["p_bonf_global"] <= ALPHA_BONF).sum()) if m_all_new else 0,
        "combined_with_prior_sensitivity": combined_sens,
    },
    "verdicts_kalshi": kled["verdict"].value_counts().to_dict() if m_k_new else {},
    "verdicts_historical": hled["verdict"].value_counts().to_dict() if m_h_new else {},
    "verdicts_export": eled["verdict"].value_counts().to_dict() if m_e_new else {},
    "per_slate_inventory_kalshi": kalshi_inv,
    "per_slate_inventory_historical": hist_inv,
    "holdout": holdout_summary,
    "redteam_candidates": rtdf.to_dict(orient="records"),
    "redteam_mechanism": mech_df.to_dict(orient="records"),
    "redteam_historical": hrt_df.to_dict(orient="records"),
    "price_reflection": pr_df.to_dict(orient="records"),
    "reference_segments": seg_df.to_dict(orient="records"),
}
with open(f"{OUT}/summary_034R3.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

# compact final print
print("\n=== SUMMARY ===")
print("variant counts:", summary["new_variant_counts"])
print("multiplicity:", {k_: v_ for k_, v_ in summary["multiplicity"].items() if k_ != "combined_with_prior_sensitivity"})
print("kalshi inventory:", json.dumps(kalshi_inv, indent=1))
print("historical inventory:", json.dumps(hist_inv, indent=1))
print("candidate rows:", len(canddf), "->", f"{OUT}/candidate_filters_R3.csv")
print("DONE")
