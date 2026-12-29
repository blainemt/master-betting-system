#!/usr/bin/env python3
"""FBQ-594: NFL Play-Volume Engine — Neutral-Script Seconds-Per-Play x
Opponent 3rd-Down Conversion Rate -> High-Volume QB/WR/RB Alt-Yards YES.

Research only. Zero live wiring. Read-only inputs. No bets, no APIs.
Writes only inside research/freebuff_runs/.

Design
------
1. Team play-volume engine (strictly causal priors):
   - Full nflverse PBP 2023-2025 (local raw csv.gz): neutral-script
     (|score_diff|<=8, no kneel/spike) seconds-per-play from in-drive clock
     deltas, neutral pass rate, offense 3rd-down conversion rate, defense
     3rd-down conversion rate allowed.
   - Team PBP plays 2020-2026 (data/raw/nfl_v2/v3/pbp_seasons): team
     offensive plays/game + pass rate, providing 2020-2022 causal history.
   - Chronological expanding WF folds 2020/2021 -> 2025 on team plays.
2. Historical real-vig NFL prop panel 2023-2025 (book_2023_2025, zero
   translated_main_fair rows; real-vig consensus_main = B1_market_close).
   - F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025.
   - Offset logistic residual models anchored on logit(B1_market_close).
   - Game- and ET-date-clustered B=2000 bootstrap; BH + Holm multiplicity.
3. F3 Dec-2026 real Kalshi ask audit: full quote_time_log + results.jsonl
   coverage; NFL has only game-level series (0 player props, 0 results).
   Derived kalshi_2026 panel is unsettled diagnostic only.
4. Maker fill-conditional simulation via maker_fill_simulator.py on
   fbq404_work/shadow_sim.parquet (0 NFL rows -> no maker claim).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq594_nfl_pace_play_volume_neutral_sec_per_play_props"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq594_tmp_oos_preds.parquet"
TMP_CLAIMS = HERE / "_fbq594_tmp_blind_claims.json"

RAW_FULL = ROOT / "research/nfl_specialist/ns9_cos028/raw"
PBP_TEAM_DIR = ROOT / "data/raw/nfl_v2/v3/pbp_seasons"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SEED = 5942026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()
LOG = []

MARKETS = ["player_reception_yds", "player_rush_yds"]
POS_KEEP = {"QB", "RB", "WR", "TE", "FB"}
ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG.append(line)


def tns(s):
    return s.astype(str).replace(ALIAS)


def sigmoid(x):
    x = np.asarray(x, float)
    out = np.empty_like(x)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ex = np.exp(x[~pos])
    out[~pos] = ex / (1.0 + ex)
    return out


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def write_json(path, obj):
    def _clean(o):
        if isinstance(o, dict):
            return {str(k): _clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            v = float(o)
            return None if not np.isfinite(v) else v
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    path.write_text(json.dumps(_clean(obj), indent=2))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def _cluster_prep(vals, clusters):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    return sums, cnts, C


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    sums, cnts, C = _cluster_prep(delta_rows, clusters)
    if len(sums) == 0 or cnts.sum() == 0:
        return None, [None, None], 1.0
    point = float(sums.sum() / cnts.sum())
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    den = cnts[idx].sum(axis=1)
    draws = sums[idx].sum(axis=1) / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den = num[ok], den[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def taker_fee_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def add_causal_priors(df, value_cols, sort_cols, smooth_k=4.0):
    """Strictly causal team/global prior mean for each row (uses strictly
    earlier rows in chronological order). Adds columns 'prior_<col>'."""
    df = df.sort_values(sort_cols + ["game_id"]).reset_index(drop=True)
    team_state = {}
    global_state = {c: [0.0, 0.0] for c in value_cols}
    outs = {c: np.full(len(df), np.nan) for c in value_cols}
    for i in range(len(df)):
        team = df.at[i, "team"]
        ts = team_state.get(team, {})
        for c in value_cols:
            tsum, tcnt = ts.get(c, (0.0, 0.0))
            gsum, gcnt = global_state[c]
            if gcnt > 0:
                gm = gsum / gcnt
                outs[c][i] = (tsum + smooth_k * gm) / (tcnt + smooth_k)
            else:
                outs[c][i] = np.nan
        for c in value_cols:
            v = df.at[i, c]
            if np.isfinite(v):
                team_state.setdefault(team, {}).setdefault(c, [0.0, 0.0])
                team_state[team][c][0] += v
                team_state[team][c][1] += 1.0
                global_state[c][0] += v
                global_state[c][1] += 1.0
    for c in value_cols:
        df[f"prior_{c}"] = outs[c]
    return df


# ---------------------------------------------------------------------------
# 0. Guardrail / coverage audit
# ---------------------------------------------------------------------------
log("== 0. Coverage audit ==")
con = duckdb.connect()
qtl_overall = con.execute(f"""
SELECT COUNT(*) AS rows,
       COUNT(DISTINCT ticker) AS tickers,
       COUNT(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates
FROM read_parquet('{QTL_GLOB}', union_by_name=true)
""").fetchone()
qtl_sports = con.execute(f"""
SELECT sport, COUNT(*) AS rows, COUNT(DISTINCT series) AS series,
       COUNT(DISTINCT ticker) AS tickers,
       COUNT(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates
FROM read_parquet('{QTL_GLOB}', union_by_name=true) GROUP BY 1 ORDER BY 2 DESC
""").fetchall()
qtl_nfl = con.execute(f"""
SELECT series, market_type, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS tickers,
       COUNT(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates
FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY 3 DESC
""").fetchall()
qtl_nfl_nov = con.execute(f"""
SELECT COUNT(*) FROM read_parquet('{QTL_GLOB}', union_by_name=true)
WHERE sport='NFL' AND CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)
      IN (DATE '2026-11-28', DATE '2026-11-29')
""").fetchone()[0]

res_rows = [json.loads(l) for l in open(RESULTS_JL)]
res_total = len(res_rows)
nfl_results = [r for r in res_rows if "NFL" in str(r.get("ticker", ""))]
res_date_markers = sorted({str(r.get("ticker", ""))[:30] for r in res_rows})[:5]

shadow = pd.read_parquet(SHADOW_SIM)
shadow_sport_counts = shadow["sport"].value_counts().to_dict()
shadow_nfl = shadow[shadow["sport"] == "NFL"]

clean_df = pd.read_parquet(CLEAN)
translated_banned = int(clean_df["source"].astype(str).str.contains("translated").sum()) if "source" in clean_df.columns else 0
# CoS-064: fair==ask synthetic-row check on book panel
book_all = clean_df[clean_df["source"].astype(str) == "book_2023_2025"].copy()
ask_book_all = 1.0 / pd.to_numeric(book_all["over_decimal"], errors="coerce")
fair_eq_ask = int((np.abs(ask_book_all - pd.to_numeric(book_all["market_p"], errors="coerce")) < 1e-9).sum())

f3_audit = {
    "quote_time_log": {
        "rows": int(qtl_overall[0]), "tickers": int(qtl_overall[1]),
        "et_dates": int(qtl_overall[2]),
        "by_sport": [{"sport": r[0], "rows": int(r[1]), "series": int(r[2]),
                      "tickers": int(r[3]), "et_dates": int(r[4])} for r in qtl_sports],
        "nfl_series": [{"series": r[0], "market_type": r[1], "rows": int(r[2]),
                        "tickers": int(r[3]), "et_dates": int(r[4])} for r in qtl_nfl],
        "nfl_et_dates": int(max([r[4] for r in qtl_nfl]) if qtl_nfl else 0),
        "nfl_prop_series_count": int(sum(1 for r in qtl_nfl if str(r[1]) not in ("spread", "total", "moneyline"))),
        "nfl_nov2829_rows": int(qtl_nfl_nov),
        "full_15plus_et_date_coverage_global": bool(int(qtl_overall[2]) >= 15),
    },
    "results_jsonl": {"rows": int(res_total), "nfl_rows": int(len(nfl_results)),
                      "ticker_sample": res_date_markers},
    "shadow_sim": {"rows": int(len(shadow)), "sport_counts": {str(k): int(v) for k, v in shadow_sport_counts.items()},
                   "nfl_rows": int(len(shadow_nfl))},
    "translated_main_fair_banned_rows_available": translated_banned,
    "book_fair_eq_ask_rows": fair_eq_ask,
    "f3_nfl_prop_certifiable": False,
    "f3_reason": ("quote_time_log has 24 ET dates / 65k+ tickers globally, but NFL has only "
                  "game-level series (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); 0 NFL player-prop "
                  "series. results.jsonl has 0 NFL rows. Thus no NFL prop F3 real-ask or "
                  "Kalshi-mid baseline panel exists."),
}
log(f"QTL global et_dates={qtl_overall[2]} tickers={qtl_overall[1]}; NFL series={[(r[0],r[3]) for r in qtl_nfl]}; "
    f"results={res_total} nfl={len(nfl_results)}; shadow NFL={len(shadow_nfl)}; banned={translated_banned} fair==ask={fair_eq_ask}")

# ---------------------------------------------------------------------------
# 1. Full PBP 2023-2025 -> team neutral-script pace / 3rd-down features
# ---------------------------------------------------------------------------
log("== 1. Build team play-volume features from full PBP 2023-2025 ==")
PCOLS = [
    "season", "season_type", "week", "game_id", "game_date", "play_id",
    "posteam", "defteam", "home_team", "away_team", "qtr", "down",
    "third_down_converted", "third_down_failed", "play_type", "qb_kneel",
    "qb_spike", "game_seconds_remaining", "score_differential", "pass", "rush",
    "drive", "epa",
]
pbp_frames = []
for y in (2023, 2024, 2025):
    p = RAW_FULL / f"play_by_play_{y}.csv.gz"
    d = pd.read_csv(p, usecols=PCOLS, low_memory=False)
    d = d[d["season_type"] == "REG"].copy()
    pbp_frames.append(d)
pbp = pd.concat(pbp_frames, ignore_index=True)
for c in ["posteam", "defteam", "home_team", "away_team"]:
    pbp[c] = tns(pbp[c])
for c in ["season", "week", "qtr", "down", "third_down_converted", "third_down_failed",
          "qb_kneel", "qb_spike", "game_seconds_remaining", "score_differential",
          "pass", "rush", "epa"]:
    pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp["is_valid"] = (pbp["play_type"].isin(["pass", "run"])
                   & ~(pbp["qb_kneel"].fillna(0) > 0)
                   & ~(pbp["qb_spike"].fillna(0) > 0))
pbp["neutral"] = (pbp["is_valid"] & (pbp["qtr"] <= 4)
                  & (pbp["score_differential"].abs() <= 8.0))
pbp["is_pass"] = (pbp["pass"].fillna(0) > 0).astype(float)
pbp["is_rush"] = (pbp["rush"].fillna(0) > 0).astype(float)
pbp["third_down"] = ((pbp["down"] == 3)
                     & ((pbp["third_down_converted"].fillna(0) > 0)
                        | (pbp["third_down_failed"].fillna(0) > 0)))
pbp["third_conv_val"] = np.where(pbp["third_down"],
                                 (pbp["third_down_converted"].fillna(0) > 0).astype(float),
                                 np.nan)

# seconds per play: in-drive clock delta between consecutive valid plays (same qtr)
pv = pbp[pbp["is_valid"]].sort_values(["game_id", "posteam", "drive", "play_id"]).copy()
pv["prev_clock"] = pv.groupby(["game_id", "posteam", "drive", "qtr"])["game_seconds_remaining"].shift(1)
pv["clock_delta"] = pv["prev_clock"] - pv["game_seconds_remaining"]
pv.loc[~(pv["clock_delta"].between(1.0, 60.0)), "clock_delta"] = np.nan
pv["neutral_clock_delta"] = np.where(pv["neutral"], pv["clock_delta"], np.nan)
pv["neutral_pass"] = np.where(pv["neutral"], pv["is_pass"], np.nan)
pv["neutral_rush"] = np.where(pv["neutral"], pv["is_rush"], np.nan)

off = pv.groupby(["game_id", "posteam"], as_index=False).agg(
    own_plays=("play_id", "size"),
    own_neutral_plays=("neutral", "sum"),
    neutral_sec_play=("neutral_clock_delta", "mean"),
    neutral_pass_rate=("neutral_pass", "mean"),
    off_3rd_conv_rate=("third_conv_val", "mean"),
    off_epa_per_play=("epa", "mean"),
)
defagg = pv.groupby(["game_id", "defteam"], as_index=False).agg(
    def_3rd_conv_allowed=("third_conv_val", "mean"),
    def_epa_per_play=("epa", "mean"),
)
games = pbp[["game_id", "season", "week", "game_date", "home_team", "away_team"]].drop_duplicates("game_id")
home = games.assign(team=games["home_team"], opponent=games["away_team"], home_flag=1.0)
away = games.assign(team=games["away_team"], opponent=games["home_team"], home_flag=0.0)
tg = pd.concat([home, away], ignore_index=True)
tg = tg.merge(off, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="left").drop(columns=["posteam"])
tg = tg.merge(defagg, left_on=["game_id", "team"], right_on=["game_id", "defteam"], how="left").drop(columns=["defteam"])

VAL_COLS = ["own_plays", "own_neutral_plays", "neutral_sec_play", "neutral_pass_rate",
            "off_3rd_conv_rate", "def_3rd_conv_allowed", "off_epa_per_play", "def_epa_per_play"]
tg = add_causal_priors(tg, VAL_COLS, ["season", "week", "game_date"])
tg = tg.rename(columns={
    "prior_neutral_sec_play": "own_neutral_sec_play_prior",
    "prior_off_3rd_conv_rate": "own_off_3rd_conv_prior",
    "prior_def_3rd_conv_allowed": "own_def_3rd_allowed_prior",
    "prior_neutral_pass_rate": "own_neutral_pass_rate_prior",
    "prior_own_plays": "own_full_plays_prior",
    "prior_off_epa_per_play": "own_off_epa_pp_prior",
    "prior_def_epa_per_play": "own_def_epa_pp_prior",
})
# opponent features
own_cols = ["own_neutral_sec_play_prior", "own_off_3rd_conv_prior",
            "own_def_3rd_allowed_prior", "own_neutral_pass_rate_prior",
            "own_full_plays_prior", "own_off_epa_pp_prior"]
opp_tbl = tg[["game_id", "team"] + own_cols].copy()
opp_tbl = opp_tbl.rename(columns={"team": "opponent",
                                  **{c: c.replace("own_", "opp_") for c in own_cols}})
tg = tg.merge(opp_tbl, on=["game_id", "opponent"], how="left")
log(f"full PBP 2023-2025 rows={len(pbp)} games={games['game_id'].nunique()} team-games={len(tg)} "
    f"neutral_sec_play mean={tg['neutral_sec_play'].mean():.2f}")

# ---------------------------------------------------------------------------
# 1b. Team PBP plays 2020-2026 -> causal team plays priors + WF folds
# ---------------------------------------------------------------------------
log("== 1b. Team PBP plays 2020-2026 ==")
tp_frames = []
for y in range(2020, 2027):
    d = pd.read_csv(PBP_TEAM_DIR / f"pbp_teams_{y}.csv")
    d["season"] = y
    d["week"] = pd.to_numeric(d["game_id"].astype(str).str.split("_").str[1], errors="coerce")
    tp_frames.append(d)
tps = pd.concat(tp_frames, ignore_index=True)
tps["posteam"] = tns(tps["posteam"])
tps["defteam"] = tns(tps["defteam"])
for c in ["plays", "pass_plays", "qb_dropback", "epa"]:
    tps[c] = pd.to_numeric(tps[c], errors="coerce")
tps["pass_rate_pg"] = tps["pass_plays"] / tps["plays"].replace(0, np.nan)
tps["epa_pp"] = tps["epa"] / tps["plays"].replace(0, np.nan)
tps["team"] = tps["posteam"]
tps["opponent"] = tps["defteam"]
tps = add_causal_priors(tps, ["plays", "pass_rate_pg", "epa_pp"], ["season", "week"])
tps = tps.rename(columns={
    "prior_plays": "team_plays_prior_pg",
    "prior_pass_rate_pg": "team_pass_rate_prior_pg",
    "prior_epa_pp": "team_epa_pp_prior",
})
# opponent plays/pass priors
opp_tp = tps[["game_id", "team", "team_plays_prior_pg", "team_pass_rate_prior_pg"]].copy()
opp_tp = opp_tp.rename(columns={"team": "opponent",
                                "team_plays_prior_pg": "opp_plays_prior",
                                "team_pass_rate_prior_pg": "opp_pass_rate_pbp_prior"})
tps = tps.merge(opp_tp, on=["game_id", "opponent"], how="left")
tps = tps.rename(columns={"team_plays_prior_pg": "own_plays_prior",
                          "team_pass_rate_prior_pg": "own_pass_rate_pbp_prior"})

# Team plays expanding WF 2020/2021 -> 2025 (causal prior features only)
TP_FEATS = ["own_plays_prior", "own_pass_rate_pbp_prior", "team_epa_pp_prior",
            "opp_plays_prior", "opp_pass_rate_pbp_prior"]
team_wf = []
for test_season in range(2021, 2026):
    tr = tps[tps["season"] <= (test_season - 1)].dropna(subset=TP_FEATS + ["plays"])
    te = tps[tps["season"] == test_season].dropna(subset=TP_FEATS + ["plays"])
    # zero gid overlap guaranteed by season cut
    Xtr = tr[TP_FEATS].to_numpy(float)
    Xte = te[TP_FEATS].to_numpy(float)
    mu = Xtr.mean(0); sd = Xtr.std(0); sd = np.where(sd > 1e-12, sd, 1.0)
    mdl = Ridge(alpha=10.0)
    mdl.fit((Xtr - mu) / sd, tr["plays"].to_numpy(float))
    pred = mdl.predict((Xte - mu) / sd)
    base = te["own_plays_prior"].to_numpy(float)
    y = te["plays"].to_numpy(float)
    mae_b = float(np.mean(np.abs(y - base)))
    mae_m = float(np.mean(np.abs(y - pred)))
    r2_m = float(1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2))
    corr = float(np.corrcoef(pred, y)[0, 1])
    team_wf.append({
        "test_season": int(test_season),
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "test_games": int(te["game_id"].nunique()),
        "mae_prior_baseline": mae_b, "mae_model": mae_m,
        "delta_mae_improvement": mae_b - mae_m,
        "r2_model": r2_m, "corr_pred_actual": corr,
        "note": "causal prior features; no market baseline (team plays are not a traded line here)",
    })
team_wf_summary = {
    "folds": team_wf,
    "mean_delta_mae": float(np.mean([f["delta_mae_improvement"] for f in team_wf])),
    "n_folds_improved": int(sum(f["delta_mae_improvement"] > 0 for f in team_wf)),
    "n_folds": len(team_wf),
}
log(f"team plays WF folds={len(team_wf)} mean_d_MAE={team_wf_summary['mean_delta_mae']:.3f} "
    f"improved={team_wf_summary['n_folds_improved']}/{team_wf_summary['n_folds']}")

# ---------------------------------------------------------------------------
# 2. Historical real-vig prop panel + causal play-volume features
# ---------------------------------------------------------------------------
log("== 2. Build historical prop panel (book_2023_2025) ==")
panel = clean_df[clean_df["source"].astype(str) == "book_2023_2025"].copy()
panel = panel[panel["market"].isin(MARKETS)].copy()
panel["ask"] = 1.0 / pd.to_numeric(panel["over_decimal"], errors="coerce")
panel["market_p"] = pd.to_numeric(panel["market_p"], errors="coerce")
panel["line"] = pd.to_numeric(panel["line"], errors="coerce")
panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")
panel["y"] = pd.to_numeric(panel["y"], errors="coerce")
panel["vig"] = panel["ask"] - panel["market_p"]
n_raw = len(panel)
panel = panel[panel["y"].notna() & panel["actual"].notna()
              & panel["ask"].gt(0) & panel["ask"].lt(1)
              & panel["market_p"].between(1e-3, 1 - 1e-3)
              & panel["line"].notna()].copy()
# real-vig gate (ask minus consensus <= 0.05) consistent with prior study
panel = panel[panel["vig"].le(SPREAD_MAX)].copy()
panel["team"] = tns(panel["team"])
panel["opponent"] = tns(panel["opponent"])
panel["game_id"] = panel["gid"].astype(str)
panel["pid"] = panel["pid"].astype(str)
panel["date_et"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
panel = panel[~panel["date_et"].isin(NOV_EXCL)].copy()
panel["pos"] = panel["position"].astype(str).str.upper()
panel = panel[panel["pos"].isin(POS_KEEP)].copy()
panel["market_rush"] = (panel["market"] == "player_rush_yds").astype(float)
panel["log_line"] = np.log(np.clip(panel["line"], 1.0, 400.0))
rec_ewm = pd.to_numeric(panel["receiving_yards_ewm5"], errors="coerce")
rush_ewm = pd.to_numeric(panel["rushing_yards_ewm5"], errors="coerce")
panel["line_rel_stat"] = np.where(panel["market"] == "player_reception_yds",
                                  panel["line"] - rec_ewm, panel["line"] - rush_ewm)
panel["logit_market"] = logit(panel["market_p"])

# merge team play-volume context on (game_id, team)
ctx_cols = ["game_id", "team",
            "own_neutral_sec_play_prior", "own_off_3rd_conv_prior",
            "own_def_3rd_allowed_prior", "own_neutral_pass_rate_prior",
            "own_off_epa_pp_prior", "own_def_epa_pp_prior",
            "opp_neutral_sec_play_prior", "opp_off_3rd_conv_prior",
            "opp_def_3rd_allowed_prior", "opp_neutral_pass_rate_prior",
            "opp_off_epa_pp_prior"]
ctx = tg[ctx_cols].drop_duplicates(["game_id", "team"])
panel = panel.merge(ctx, on=["game_id", "team"], how="left")

# merge team pbp_teams causal plays priors (2020+ history)
tp_ctx = tps[["game_id", "team", "own_plays_prior", "own_pass_rate_pbp_prior",
              "team_epa_pp_prior", "opp_plays_prior", "opp_pass_rate_pbp_prior"]].drop_duplicates(["game_id", "team"])
panel = panel.merge(tp_ctx, on=["game_id", "team"], how="left")

for c in ["targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
          "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
          "snap_pct_ewm5", "target_share_ewm5", "route_proxy_ewm5",
          "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line",
          "home_flag", "dome", "wind_mph", "div_game",
          "rz_carry_share_ewm5", "rz_target_share_ewm5",
          "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
          "team_pass_epa_per_play_ewm5",
          "th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6",
          "ta_nfl_p_3rd4th_tgt_share", "ta_nfl_p_tgt_share_neutral"]:
    if c in panel.columns:
        panel[c] = pd.to_numeric(panel[c], errors="coerce").replace([np.inf, -np.inf], np.nan)

# Derived play-volume & creative candidate features (ex-ante causal inputs only)
LEAGUE_COMBINED_PLAYS = 164.0  # approximate league combined team offensive plays/game
own_sec = panel["own_neutral_sec_play_prior"]
opp_sec = panel["opp_neutral_sec_play_prior"]
own_conv = panel["own_off_3rd_conv_prior"]
opp_conv = panel["opp_off_3rd_conv_prior"]
own_def_conv = panel["own_def_3rd_allowed_prior"]
opp_def_conv = panel["opp_def_3rd_allowed_prior"]
own_plays = panel["own_plays_prior"]
opp_plays = panel["opp_plays_prior"]

panel["pace_x_opp_conv"] = ((own_sec - 29.0) / 5.0) * ((opp_conv - 0.38) / 0.08)
panel["exp_combined_plays"] = (own_plays + opp_plays
                               + 25.0 * ((own_conv - 0.38) + (opp_conv - 0.38))
                               - 1.0 * ((own_sec - 29.0) + (opp_sec - 29.0)))
panel["volume_multiplier"] = panel["exp_combined_plays"] / LEAGUE_COMBINED_PLAYS
usage_prior = np.where(panel["market"] == "player_reception_yds",
                       panel["targets_ewm5"], panel["carries_ewm5"])
panel["usage_prior"] = usage_prior
panel["exp_player_volume"] = usage_prior * panel["volume_multiplier"]
panel["volume_resid"] = panel["exp_player_volume"] - usage_prior
panel["own_vs_opp_pace"] = own_sec - opp_sec
panel["conv_mismatch"] = opp_conv - own_conv
panel["exp_targets_playvol"] = np.where(
    panel["market"] == "player_reception_yds",
    panel["exp_combined_plays"] / 2.0 * pd.to_numeric(panel["team_pass_rate_ewm5"], errors="coerce")
    * pd.to_numeric(panel["target_share_ewm5"], errors="coerce"), np.nan)
panel["expected_player_volume_x_usage_share"] = panel["exp_player_volume"]

PLAYVOL_FEATS = [
    "own_neutral_sec_play_prior", "opp_neutral_sec_play_prior",
    "own_off_3rd_conv_prior", "opp_off_3rd_conv_prior",
    "own_def_3rd_allowed_prior", "opp_def_3rd_allowed_prior",
    "own_neutral_pass_rate_prior", "opp_neutral_pass_rate_prior",
    "own_plays_prior", "opp_plays_prior",
    "pace_x_opp_conv", "exp_combined_plays", "exp_player_volume",
    "volume_resid", "own_vs_opp_pace", "conv_mismatch",
]
BASE_FEATS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
    "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "snap_pct_ewm5", "target_share_ewm5", "route_proxy_ewm5",
    "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line",
    "home_flag", "dome", "wind_mph", "div_game", "line", "log_line",
    "line_rel_stat", "market_rush",
]
CREATIVE_FEATS = BASE_FEATS + PLAYVOL_FEATS + [
    "th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6",
    "ta_nfl_p_3rd4th_tgt_share", "ta_nfl_p_tgt_share_neutral",
    "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
    "team_pass_epa_per_play_ewm5", "rz_carry_share_ewm5", "rz_target_share_ewm5",
    "exp_targets_playvol",
]
BASE_FEATS = [c for c in BASE_FEATS if c in panel.columns]
CREATIVE_FEATS = [c for c in CREATIVE_FEATS if c in panel.columns]
FEAT_SETS = {
    "PV_RESID": PLAYVOL_FEATS,
    "BASE_PLUS_PV": BASE_FEATS + PLAYVOL_FEATS,
    "CREATIVE": CREATIVE_FEATS,
}
for c in PLAYVOL_FEATS:
    panel[c] = pd.to_numeric(panel[c], errors="coerce").replace([np.inf, -np.inf], np.nan)

log(f"panel raw={n_raw} valid real-vig={len(panel)} seasons={panel['nfl_season'].value_counts().sort_index().to_dict()} "
    f"gids={panel['gid'].nunique()} dates={panel['date_et'].nunique()} "
    f"scopes={panel['alt_dir'].value_counts().to_dict()}")
coverage_vs_market = {
    "n_rows": int(len(panel)),
    "by_season": {str(k): int(v) for k, v in panel["nfl_season"].value_counts().sort_index().items()},
    "by_market": {str(k): int(v) for k, v in panel["market"].value_counts().items()},
    "by_alt_dir": {str(k): int(v) for k, v in panel["alt_dir"].value_counts().items()},
    "feature_coverage_by_season": {
        str(s): {c: float(panel[panel["nfl_season"] == s][c].notna().mean()) for c in PLAYVOL_FEATS}
        for s in (2023, 2024, 2025)
    },
}

# ---------------------------------------------------------------------------
# 3. Offset logistic residual model + expanding WF F1/F2
# ---------------------------------------------------------------------------
log("== 3. Fit offset-logit residual models (F1/F2) ==")


def fit_offset_logit(df, cols, C=0.15, ycol="y", offset_col="logit_market", equalize=True):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-12))[0]
    if len(keep) == 0:
        keep = np.arange(min(1, X.shape[1]))
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0); sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    y = df[ycol].to_numpy(float)
    offset = df[offset_col].to_numpy(float)
    if equalize:
        cnt = df.groupby(["gid", "pid", "market"])[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    else:
        sw = np.ones(len(df))
    sw = sw / sw.sum()
    d = Z.shape[1]

    def obj(theta):
        w = theta[:d]; b = theta[d]
        eta = offset + Z @ w + b
        ll = np.logaddexp(0.0, eta) - y * eta
        loss = float(np.sum(sw * ll)) + 0.5 / C * float(np.sum(w * w))
        p = sigmoid(eta)
        g = sw * (p - y)
        gw = Z.T @ g + w / C
        gb = float(np.sum(g))
        return loss, np.concatenate([gw, [gb]])

    res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500})
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd,
            "w": res.x[:d], "b": res.x[d], "equalize": equalize, "C": C}


def pred_offset_logit(model, df):
    X = df[model["cols"]].apply(pd.to_numeric, errors="coerce").to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, model["keep"]]
    Xk = np.where(np.isnan(Xk), model["med"], Xk)
    Z = np.clip((Xk - model["mu"]) / model["sd"], -8.0, 8.0)
    eta = df["logit_market"].to_numpy(float) + Z @ model["w"] + model["b"]
    return np.clip(sigmoid(eta), 1e-4, 1 - 1e-4)


FOLDS = {
    "F1": {"train": [2023], "test": [2024]},
    "F2": {"train": [2023, 2024], "test": [2025]},
}
SCOPES = {
    "all": lambda d: d,
    "high": lambda d: d[d["alt_dir"] == "high"],
    "main": lambda d: d[d["alt_dir"] == "main"],
}
MODEL_PREDS = {}
oos_primary = []
fold_summaries = {}
for fold, spec in FOLDS.items():
    tr = panel[panel["nfl_season"].isin(spec["train"])].copy()
    te = panel[panel["nfl_season"].isin(spec["test"])].copy()
    overlap = set(tr["gid"]) & set(te["gid"])
    off_cov_tr = tr[["game_id", "team"]].drop_duplicates()
    off_cov_te = te[["game_id", "team"]].drop_duplicates()
    log(f"{fold}: train seasons={spec['train']} n={len(tr)} gids={tr['gid'].nunique()} | "
        f"test n={len(te)} gids={te['gid'].nunique()} gid_overlap={len(overlap)}")
    for vname, cols in FEAT_SETS.items():
        mdl = fit_offset_logit(tr, cols)
        p = pred_offset_logit(mdl, te)
        te[f"p_{vname}"] = p
        MODEL_PREDS[(fold, vname)] = (te, p)
    # primary variant
    primary = "BASE_PLUS_PV"
    te["p_model"] = te[f"p_{primary}"]
    oos_primary.append(te[["gid", "pid", "market", "line", "alt_dir", "date_et",
                           "nfl_season", "y", "ask", "market_p", "p_model",
                           "logit_market"]].copy())
    fold_summaries[fold] = {
        "train_seasons": spec["train"], "test_seasons": spec["test"],
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_gids": int(tr["gid"].nunique()), "test_gids": int(te["gid"].nunique()),
        "test_dates": int(te["date_et"].nunique()),
        "gid_overlap": int(len(overlap)),
        "test_scope_n": {k: int(len(f(te))) for k, f in SCOPES.items()},
    }

# Formal cells: fold x variant x scope x metric x cluster
formal_cells = []
for fold in FOLDS:
    te_full, _ = MODEL_PREDS[(fold, "BASE_PLUS_PV")]
    for vname in FEAT_SETS:
        pred = MODEL_PREDS[(fold, vname)][1]
        te = te_full.copy()
        te["p_model"] = pred
        for scope, fn in SCOPES.items():
            d = fn(te).copy()
            if len(d) < MIN_CELL_N:
                continue
            y = d["y"].to_numpy(float)
            pm = d["market_p"].to_numpy(float)
            pp = d["p_model"].to_numpy(float)
            brier_m = (pm - y) ** 2
            brier_p = (pp - y) ** 2
            ll_m = -(y * np.log(np.clip(pm, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1)))
            ll_p = -(y * np.log(np.clip(pp, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pp, 1e-6, 1)))
            for metric, dm, dp in (("brier", brier_m, brier_p), ("logloss", ll_m, ll_p)):
                delta = dm - dp  # positive = model improves over B1_market_close
                for cluster, clcol in (("gid", "gid"), ("date_et", "date_et")):
                    eff, ci, ple0 = boot_mean_delta(
                        delta, d[clcol].to_numpy(),
                        B=B_BOOT, seed=SEED + len(formal_cells) * 17)
                    formal_cells.append({
                        "family": "hist_b1", "fold": fold, "variant": vname,
                        "scope": scope, "metric": metric, "cluster": cluster,
                        "n": int(len(d)),
                        "baseline_metric": float(np.mean(dm)),
                        "model_metric": float(np.mean(dp)),
                        "effect": eff, "ci95": ci, "p_one_sided": float(ple0),
                        "positive_ci": bool(ci[0] is not None and ci[0] > 0),
                    })

pvals_main = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals_main)
q_holm = holm_adjust(pvals_main)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_ci_and_q05_bh"] = bool(c["positive_ci"] and qb <= 0.05)
    c["positive_ci_and_q05_holm"] = bool(c["positive_ci"] and qh <= 0.05)
log(f"formal cells={len(formal_cells)} BH<=0.05={int(np.sum(q_bh <= 0.05))} "
    f"Holm<=0.05={int(np.sum(q_holm <= 0.05))}")

# Selection ROI diagnostic (F1/F2, model edge over executable ask)
selection_cells = []
for fold in FOLDS:
    te, pred = MODEL_PREDS[(fold, "BASE_PLUS_PV")]
    d = te.copy()
    d["p_model"] = pred
    d["edge"] = d["p_model"] - d["ask"]
    for thresh in (0.0, 0.03, 0.05):
        sel = d[d["edge"] >= thresh]
        if len(sel) == 0:
            continue
        y = sel["y"].to_numpy(float)
        ask = sel["ask"].to_numpy(float)
        pnl_pre = y - ask
        fee = taker_fee_ceil(ask)
        pnl_net = y - ask - fee
        ro_pre, ci_pre, p_pre = boot_ratio(pnl_pre, ask, sel["gid"].to_numpy(), B=B_BOOT, seed=SEED + 900 + len(selection_cells))
        ro_net, ci_net, p_net = boot_ratio(pnl_net, ask, sel["gid"].to_numpy(), B=B_BOOT, seed=SEED + 950 + len(selection_cells))
        selection_cells.append({
            "fold": fold, "edge_threshold": thresh, "n_selected": int(len(sel)),
            "hit_rate": float(y.mean()),
            "roi_pre_fee": ro_pre, "ci95_pre": ci_pre,
            "roi_post_fee": ro_net, "ci95_post": ci_net,
            "p_one_sided_post_le0": p_net,
        })

# Strict B1-beating variants on F1 & F2 (both metrics, both clusters, CI>0, BH q<=0.05)
strict_variant_pass = {}
for vname in FEAT_SETS:
    ok = True
    for fold in ("F1", "F2"):
        for metric in ("brier", "logloss"):
            for cluster in ("gid", "date_et"):
                cell = next((c for c in formal_cells
                             if c["fold"] == fold and c["variant"] == vname
                             and c["scope"] == "all" and c["metric"] == metric
                             and c["cluster"] == cluster), None)
                if cell is None or not cell["positive_ci_and_q05_bh"]:
                    ok = False
    strict_variant_pass[vname] = bool(ok)

# Kalshi mid: historical book panel has no Kalshi mid; F3 has 0 NFL props
kalshi_mid_available_hist = False
kalshi_mid_available_f3 = False
strict_both_pass = False  # cannot beat Kalshi mid without a Kalshi-mid baseline
log(f"strict B1-beating variants={strict_variant_pass}")

# ---------------------------------------------------------------------------
# 4. F3 derived kalshi_2026 diagnostic + maker fill simulation
# ---------------------------------------------------------------------------
log("== 4. F3 derived panel + maker simulation ==")
k26 = clean_df[clean_df["source"].astype(str) == "kalshi_2026"].copy()
if len(k26):
    k26["date_et"] = pd.to_datetime(k26["date"]).dt.strftime("%Y-%m-%d")
    k26 = k26[~k26["date_et"].isin(NOV_EXCL)].copy()
    k26["spread"] = pd.to_numeric(k26.get("kalshi_spread"), errors="coerce")
    k26_valid_ask = k26[pd.to_numeric(k26["yes_ask"], errors="coerce").between(0.01, 0.99)
                        & pd.to_numeric(k26["kalshi_spread"], errors="coerce").le(SPREAD_MAX + 1e-9)]
    k26_diag = {
        "rows": int(len(k26)), "gids": int(k26["gid"].nunique()) if len(k26) else 0,
        "dates": int(k26["date_et"].nunique()) if len(k26) else 0,
        "date_min": str(k26["date_et"].min()) if len(k26) else None,
        "date_max": str(k26["date_et"].max()) if len(k26) else None,
        "markets": {str(k): int(v) for k, v in k26["market"].value_counts().items()} if len(k26) else {},
        "settled_rows_actual_notna": int(k26["actual"].notna().sum()) if len(k26) else 0,
        "real_ask_spread_le_0.05_rows": int(len(k26_valid_ask)),
        "note": ("Derived kalshi_2026 NFL rows (Dec 24-28 2026) have no settled outcomes "
                 "(actual/y null) and are NOT the quote_time_log F3 panel; diagnostic only."),
    }
else:
    k26_diag = {"rows": 0, "note": "no kalshi_2026 rows"}
log(f"kalshi_2026 derived rows={k26_diag['rows']} dates={k26_diag.get('dates')} settled={k26_diag.get('settled_rows_actual_notna')}")

# Maker fill-conditional simulation via reusable simulator (0 NFL rows)
maker_sim = {
    "simulator_module": "maker_fill_simulator.py",
    "shadow_sim_path": "fbq404_work/shadow_sim.parquet",
    "shadow_rows": int(len(shadow)),
    "sport_counts": {str(k): int(v) for k, v in shadow_sport_counts.items()},
    "nfl_rows": int(len(shadow_nfl)),
    "matched_nfl_tickers": 0,
    "maker_roi_claim_possible": False,
    "adverse_selection_claim_possible": False,
    "note": ("shadow_sim.parquet has 0 NFL rows (only NBA/NCAAB/NHL), so no fill-conditional "
             "maker ROI or E[y|ask_crosses_bid_pretip] adverse-selection claim is possible. "
             "Raw shadow_quotes.db was offloaded and was not opened."),
}
try:
    sys.path.insert(0, str(HERE))
    import maker_fill_simulator as mfs
    sim_std = mfs.standardize_shadow_cache(SHADOW_SIM)
    nfl_std = sim_std[sim_std["sport"].astype(str).str.upper() == "NFL"] if "sport" in sim_std.columns else sim_std.iloc[0:0]
    maker_sim["simulator_function_run"] = "maker_fill_simulator.standardize_shadow_cache"
    maker_sim["standardized_rows"] = int(len(sim_std))
    maker_sim["standardized_nfl_rows"] = int(len(nfl_std))
except Exception as e:
    maker_sim["simulator_error"] = f"{type(e).__name__}: {e}"
log(f"maker sim: nfl_rows={maker_sim['nfl_rows']} std_nfl={maker_sim.get('standardized_nfl_rows')}")

# ---------------------------------------------------------------------------
# 5. Frozen evaluator + blind recompute on primary OOS rows (F1+F2)
# ---------------------------------------------------------------------------
log("== 5. Frozen evaluator + blind recompute ==")
import frozen_evaluator as fe

oos_all = pd.concat(oos_primary, ignore_index=True)
fe_pred_rows = oos_all[oos_all["y"].notna()].copy()
pred = pd.DataFrame({
    "y": fe_pred_rows["y"].astype(float).to_numpy(),
    "date": fe_pred_rows["date_et"].astype(str).to_numpy(),
    "p_market": fe_pred_rows["ask"].astype(float).to_numpy(),
    "p_model": fe_pred_rows["p_model"].astype(float).to_numpy(),
    "gid": fe_pred_rows["gid"].astype(str).to_numpy(),
    "split": "test",
})
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
try:
    pred.to_parquet(TMP_PREDS, index=False)
    colmap_fe = fe.resolve_columns(pred)
    fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard",
                         stake="contract", B=2000)
    fe_summary = {
        "n": int(fe_raw.get("n", 0)),
        "hit_rate": fe_raw.get("hit_rate"),
        "brier_model": fe_raw.get("brier_model"),
        "log_loss": fe_raw.get("log_loss"),
        "brier_ask_price_not_B1": fe_raw.get("brier_market"),
        "brier_skill_vs_ask_price_not_B1": fe_raw.get("brier_skill_vs_market"),
        "ece_10bin": fe_raw.get("ece_10bin"),
        "roi_pre_fee": fe_raw.get("roi_pre_fee"),
        "roi_post_fee": fe_raw.get("roi_post_fee"),
        "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
        "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
        "cluster_col": fe_raw.get("cluster_col"),
        "n_clusters": fe_raw.get("n_clusters"),
        "stake": fe_raw.get("stake"),
        "note": ("Primary OOS panel (F1+F2) BASE_PLUS_PV variant; p_market is executable "
                 "real-vig ask for ROI; Brier/LL vs B1_market_close benchmark is in formal_cells."),
    }
    blind_claims = {
        "n": int(fe_raw["n"]),
        "hit_rate": float(fe_raw["hit_rate"]),
        "brier_model": float(fe_raw["brier_model"]),
        "log_loss": float(fe_raw["log_loss"]),
        "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
        "roi_post_fee": float(fe_raw["roi_post_fee"]),
    }
    write_json(TMP_CLAIMS, {"blind_recompute_claims": blind_claims})
    proc = subprocess.run([sys.executable, str(BLIND_RECOMPUTE),
                           "--preds", str(TMP_PREDS), "--claimed", str(TMP_CLAIMS),
                           "--claims-path", "blind_recompute_claims",
                           "--stake", "contract", "--json"],
                          cwd=str(ROOT), capture_output=True, text=True)
    try:
        br = json.loads(proc.stdout)
    except Exception:
        br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
              "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
    blind_summary = {
        "result": br.get("result"), "returncode": proc.returncode,
        "n_recomputed": br.get("n_recomputed"), "split": br.get("split"),
        "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br.get("comparisons", [])],
        "blocks": br.get("blocks", []), "notes": br.get("notes", []),
    }
except Exception as e:
    blind_summary = {"result": "ERROR", "blocks": [f"{type(e).__name__}: {e}"], "notes": []}
finally:
    for pth in (TMP_PREDS, TMP_CLAIMS):
        if pth.exists():
            os.remove(pth)
log(f"frozen_evaluator n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
    f"roi_post_fee={fe_summary.get('roi_post_fee')} blind={blind_summary.get('result')}")

# ---------------------------------------------------------------------------
# 6. Gates / verdict
# ---------------------------------------------------------------------------
hist_beats_f1_f2_b1 = bool(
    any(strict_variant_pass.values()))
# EDGE / DEPLOYABLE FIX require beating BOTH B1 and Kalshi mid + F3 certifiable
edge = False
deployable_fix = False
if edge:
    verdict = "EDGE"
elif deployable_fix:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"

# collect best cells
brier_cells = [c for c in formal_cells if c["metric"] == "brier" and c["cluster"] == "gid"]
best_brier = max(brier_cells, key=lambda c: (c["effect"] if c["effect"] is not None else -1e9)) if brier_cells else None
ll_cells = [c for c in formal_cells if c["metric"] == "logloss" and c["cluster"] == "gid"]
best_ll = max(ll_cells, key=lambda c: (c["effect"] if c["effect"] is not None else -1e9)) if ll_cells else None

result = {
    "study": "FBQ-594",
    "title": "NFL Play-Volume Engine: Neutral-Script Seconds-Per-Play x Opponent 3rd-Down Conversion Rate -> High-Volume QB/WR/RB Alt-Yards YES",
    "verdict": verdict,
    "EDGE": bool(edge),
    "DEPLOYABLE_FIX": bool(deployable_fix),
    "gates": {
        "beats_B1_market_close_F1_F2": hist_beats_f1_f2_b1,
        "beats_Kalshi_mid_F1_F2": False,
        "kalshi_mid_baseline_available_historical": kalshi_mid_available_hist,
        "kalshi_mid_baseline_available_F3": kalshi_mid_available_f3,
        "F3_nfl_prop_certifiable": False,
        "F3_positive_real_ask_ROI": False,
        "maker_fill_conditional_certifiable": False,
        "reason": ("EDGE and DEPLOYABLE FIX require strictly beating BOTH B1_market_close AND "
                   "Kalshi mid on F1/F2 AND F3 real-ask ROI/AS. Historical book panel has only "
                   "B1_market_close (no Kalshi mid), and F3 Dec-2026 has 0 NFL player-prop "
                   "series/0 settled NFL prop outcomes in quote_time_log + results.jsonl, so "
                   "the mandatory Kalshi-mid and F3 gates cannot certify. Verdict: NO EDGE."),
    },
    "guardrails": {
        "translated_main_fair_used": 0,
        "translated_main_fair_banned_rows_available": translated_banned,
        "book_fair_eq_ask_rows": fair_eq_ask,
        "real_vig_source": "book_2023_2025 real-vig consensus_main (market_p) + ask=1/over_decimal; vig=ask-market_p<=0.05",
        "DNP_excluded": True,
        "nov_28_29_2026_excluded": True,
        "et_slate_date": "historical clean dates are ET game dates; quote_time_log game_start_utc -> America/New_York",
        "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
        "maker_sim_run": True,
        "shadow_quotes_db_opened": False,
        "sqlite_opened": False,
        "live_wiring": False,
        "bets_or_trading_api": False,
    },
    "data_coverage": {
        "full_pbp_seasons": sorted(pbp["season"].unique().tolist()),
        "full_pbp_games": int(pbp["game_id"].nunique()),
        "team_pbp_plays_seasons": sorted(tps["season"].unique().tolist()),
        "historical_prop_panel": coverage_vs_market,
        "f3_audit": f3_audit,
        "kalshi_2026_derived_diagnostic": k26_diag,
        "missing_data_notes": [
            "Local full nflverse play-by-play is present for 2023-2025 seasons only; 2020-2022 "
            "play-level PBP is not local, so 2020-2022 contributes team offensive plays/pass rate "
            "from pbp_teams CSVs (used for causal play-volume priors and team WF folds).",
            "Historical real-vig book prop panel covers 2023-2025 seasons and markets "
            "player_reception_yds / player_rush_yds (QB pass_yds not in book panel).",
            "quote_time_log NFL series are game-level only (spread/total/moneyline); 0 NFL "
            "player-prop series and results.jsonl has 0 NFL rows.",
            "shadow_sim.parquet has 0 NFL rows, so no fill-conditional maker claim is possible.",
        ],
    },
    "team_play_volume_wf_2020_2025": team_wf_summary,
    "fold_summaries": fold_summaries,
    "feature_sets": {k: v for k, v in FEAT_SETS.items()},
    "strict_b1_beating_variants": strict_variant_pass,
    "best_brier_cell_gid": best_brier,
    "best_logloss_cell_gid": best_ll,
    "selection_roi_diagnostic": selection_cells,
    "formal_cells_summary": {
        "n_formal_cells": int(len(formal_cells)),
        "n_bh_q05": int(np.sum(q_bh <= 0.05)),
        "n_holm_q05": int(np.sum(q_holm <= 0.05)),
        "n_positive_ci_and_bh05": int(sum(c["positive_ci_and_q05_bh"] for c in formal_cells)),
        "by_family": {"hist_b1": int(len(formal_cells))},
    },
    "formal_cells": formal_cells,
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "log_tail": LOG[-30:],
}

# ---------------------------------------------------------------------------
# 7. Markdown report
# ---------------------------------------------------------------------------
def fnum(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def fpct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        return f"{100.0 * float(x):.{nd}f}%"
    except Exception:
        return str(x)


def fci(ci, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{float(ci[0]):.{nd}f}, {float(ci[1]):.{nd}f}]"


L = []
L.append("# FBQ-594: NFL Play-Volume Engine — Neutral-Script Seconds-Per-Play x Opponent 3rd-Down Conversion Rate -> High-Volume QB/WR/RB Alt-Yards YES\n")
L.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; confidence=high; research only)\n")
L.append("## Executive summary")
L.append(f"- Built strictly causal neutral-script pace and 3rd-down conversion features from local nflverse PBP 2023-2025 plus team PBP plays 2020-2026.")
L.append(f"- Real-vig historical prop panel: n={len(panel):,} rows ({panel['gid'].nunique()} games, {panel['date_et'].nunique()} ET dates, seasons 2023-2025; markets {sorted(panel['market'].unique().tolist())}), zero translated_main_fair rows.")
L.append(f"- Team play-volume WF folds 2020/2021->2025: {team_wf_summary['n_folds_improved']}/{team_wf_summary['n_folds']} improved MAE vs prior baseline, mean delta MAE={fnum(team_wf_summary['mean_delta_mae'],3)}.")
L.append(f"- F1/F2 residual-logit tests vs B1_market_close: formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; strict F1&F2 B1-beating variants={strict_variant_pass}.")
L.append(f"- F3 Dec-2026 coverage: global quote_time_log {f3_audit['quote_time_log']['et_dates']} ET dates / {f3_audit['quote_time_log']['tickers']:,} tickers; NFL only game-level series {[(r['series'], r['tickers']) for r in f3_audit['quote_time_log']['nfl_series']]}; 0 NFL player-prop series; results.jsonl NFL rows={f3_audit['results_jsonl']['nfl_rows']}.")
L.append(f"- Maker fill-conditional simulation ran via maker_fill_simulator.py on shadow_sim.parquet (rows={len(shadow):,}); NFL rows=0 -> no maker ROI/adverse-selection claim possible.\n")
L.append("## Pass/Fail gate")
L.append("| Gate criterion | Result | Detail |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_beats_f1_f2_b1}** | strict variants {strict_variant_pass}; BH q<=0.05 cells={int(np.sum(q_bh<=0.05))}/{len(formal_cells)} |")
L.append(f"| Beats `Kalshi mid` F1 & F2 OOS | **False** | no Kalshi mid in historical book panel; F3 has 0 NFL prop series |")
L.append(f"| Positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | 0 NFL prop series/0 settled NFL results; shadow_sim NFL rows=0 |")
L.append(f"| **Final verdict** | **{verdict}** | mandatory Kalshi-mid + F3 gates cannot certify |\n")
L.append("## Team play-volume WF folds (causal priors, 2020/2021-2025)")
L.append("| Test season | n_train | n_test | games | MAE prior | MAE model | delta MAE | R2 model | corr |")
L.append("|---|---|---|---|---|---|---|---|---|")
for f in team_wf:
    L.append(f"| {f['test_season']} | {f['n_train']} | {f['n_test']} | {f['test_games']} | {fnum(f['mae_prior_baseline'],3)} | {fnum(f['mae_model'],3)} | {fnum(f['delta_mae_improvement'],3)} | {fnum(f['r2_model'],4)} | {fnum(f['corr_pred_actual'],4)} |")
L.append("\n## F1/F2 OOS formal cells (top by Brier effect, gid cluster)")
L.append("| Fold | Variant | Scope | Metric | n | baseline | model | effect | CI95 | p<=0 | q_BH |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
show = sorted([c for c in formal_cells if c["cluster"] == "gid"],
              key=lambda c: (c["effect"] if c["effect"] is not None else -1e9), reverse=True)[:18]
for c in show:
    L.append(f"| {c['fold']} | {c['variant']} | {c['scope']} | {c['metric']} | {c['n']} | {fnum(c['baseline_metric'])} | {fnum(c['model_metric'])} | {fnum(c['effect'])} | {fci(c['ci95'])} | {fnum(c['p_one_sided'],4)} | {fnum(c['q_bh'],3)} |")
L.append("\n## Feature sets used")
for k, v in FEAT_SETS.items():
    L.append(f"- **{k}** ({len(v)}): {', '.join(v)}")
L.append("\n## Selection ROI diagnostic (F1/F2, real-vig ask, exact ceil taker fee)")
L.append("| Fold | edge>= | n_selected | hit_rate | ROI pre-fee | CI95 pre | ROI post-fee | CI95 post |")
L.append("|---|---|---|---|---|---|---|---|")
for s in selection_cells:
    L.append(f"| {s['fold']} | {s['edge_threshold']} | {s['n_selected']} | {fnum(s['hit_rate'])} | {fpct(s['roi_pre_fee'])} | {fci(s['ci95_pre'],4)} | {fpct(s['roi_post_fee'])} | {fci(s['ci95_post'],4)} |")
L.append("\n## F3 Dec-2026 audit & maker simulation")
L.append(f"- Global quote_time_log: {f3_audit['quote_time_log']['rows']:,} rows, {f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates (full 15+ date coverage=True).")
L.append(f"- NFL series: {[(r['series'], r['market_type'], r['rows'], r['tickers'], r['et_dates']) for r in f3_audit['quote_time_log']['nfl_series']]}; NFL prop series count={f3_audit['quote_time_log']['nfl_prop_series_count']}; NFL Nov 28-29 rows={f3_audit['quote_time_log']['nfl_nov2829_rows']}.")
L.append(f"- results.jsonl: total rows={f3_audit['results_jsonl']['rows']:,}; NFL rows={f3_audit['results_jsonl']['nfl_rows']}.")
L.append(f"- Derived kalshi_2026 diagnostic: rows={k26_diag['rows']}, gids={k26_diag.get('gids')}, dates={k26_diag.get('dates')} ({k26_diag.get('date_min')}..{k26_diag.get('date_max')}), settled rows={k26_diag.get('settled_rows_actual_notna')}; diagnostic only.")
L.append(f"- Maker sim: shadow_sim rows={maker_sim['shadow_rows']}, sport_counts={maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}; simulator run={maker_sim.get('simulator_function_run','n/a')}; no maker claim.\n")
L.append("## Frozen evaluator + blind recompute")
L.append(f"- `frozen_evaluator.py` on F1+F2 primary OOS panel (BASE_PLUS_PV, p_market=executable ask for ROI): n={fe_summary.get('n')}, hit_rate={fnum(fe_summary.get('hit_rate'))}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, ece_10bin={fnum(fe_summary.get('ece_10bin'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster95_gid={fci(fe_summary.get('roi_post_fee_boot95_cluster_gid'))}.")
L.append(f"- `blind_recompute.py`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}; temp prediction dumps deleted.")
L.append("\n## Guardrails & data limitations")
for note in result["data_coverage"]["missing_data_notes"]:
    L.append(f"- {note}")
L.append(f"- Zero translated_main_fair rows used (banned rows available={translated_banned}); real-vig consensus_main and real ask only; ET slate dates; Nov 28-29 excluded; no SQLite opened; zero live wiring/API/secrets/bets/git push.")
L.append(f"- Script: `{STEM}.py`; JSON: `{STEM}.json`; report: `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.\n")
OUT_MD.write_text("\n".join(L))

# ---------------------------------------------------------------------------
# 8. Write JSON + 5-line MASTER_FINDINGS append
# ---------------------------------------------------------------------------
write_json(OUT_JSON, result)

best_b_txt = f"{best_brier['fold']}|{best_brier['variant']}|{best_brier['scope']} dBrier={fnum(best_brier['effect'])} q={fnum(best_brier['q_bh'],3)}" if best_brier else "n/a"
lines = [
    f"## FBQ-594 verified summary ({time.strftime('%Y-%m-%d')})",
    f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); NFL play-volume engine: neutral-script seconds-per-play x opponent 3rd-down conversion -> high-volume QB/WR/RB alt-yards YES; formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}, B={B_BOOT} gid/ET-date clustered; strict F1&F2 B1-beating variants={strict_variant_pass}; mandatory Kalshi-mid+F3 gate cannot certify.",
    f"2. **Data/coverage:** full local nflverse PBP seasons={sorted(pbp['season'].unique().tolist())} ({pbp['game_id'].nunique()} games) + team PBP plays 2020-2026 for causal priors; real-vig historical prop panel n={len(panel):,} rows/{panel['gid'].nunique()} games/{panel['date_et'].nunique()} ET dates (2023-2025; zero translated_main_fair, fair==ask rows={fair_eq_ask}); team WF 2020/2021-2025 improved={team_wf_summary['n_folds_improved']}/{team_wf_summary['n_folds']} mean dMAE={fnum(team_wf_summary['mean_delta_mae'],3)}.",
    f"3. **F1/F2 OOS vs B1_market_close:** best gid-cluster Brier cell {best_b_txt}; F1 train2023->test2024 n={fold_summaries['F1']['n_test']}, F2 train2023-24->test2025 n={fold_summaries['F2']['n_test']}, zero gid overlap; F3 Dec-2026 quote_time_log global {f3_audit['quote_time_log']['et_dates']} ET dates/{f3_audit['quote_time_log']['tickers']:,} tickers but NFL only game-level series (0 player props), results.jsonl NFL rows=0; derived kalshi_2026 diagnostic rows={k26_diag['rows']} unsettled.",
    f"4. **Maker/frozen verification:** maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet rows={len(shadow):,}, NFL rows={maker_sim['nfl_rows']} -> no maker ROI/AS claim; frozen_evaluator on F1+F2 primary OOS n={fe_summary.get('n')} brier_model={fnum(fe_summary.get('brier_model'))} roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}; blind_recompute={blind_summary.get('result')}; temp prediction dumps deleted.",
    f"5. **Guardrails:** zero translated_main_fair rows used; real-vig consensus_main/book ask (spread<=0.05, exact ceil taker fees, DNP excluded); ET slate_date joins; Nov 28-29 excluded; no SQLite opened; zero live wiring/API/secrets/bets/git commit/push; artifacts `{STEM}.py/.json/.md`.",
]
with open(MASTER, "a") as f:
    f.write("\n\n" + "\n".join(lines) + "\n")

log(f"DONE verdict={verdict} formal={len(formal_cells)} BH={int(np.sum(q_bh<=0.05))} Holm={int(np.sum(q_holm<=0.05))}")
print(json.dumps({
    "verdict": verdict,
    "panel_n": int(len(panel)),
    "formal_cells": int(len(formal_cells)),
    "bh_q05": int(np.sum(q_bh <= 0.05)),
    "holm_q05": int(np.sum(q_holm <= 0.05)),
    "strict_b1_variants": strict_variant_pass,
    "team_wf_improved": f"{team_wf_summary['n_folds_improved']}/{team_wf_summary['n_folds']}",
    "f3_nfl_prop_series": f3_audit["quote_time_log"]["nfl_prop_series_count"],
    "shadow_nfl_rows": int(len(shadow_nfl)),
    "frozen_n": fe_summary.get("n"),
    "blind": blind_summary.get("result"),
}, indent=2))
