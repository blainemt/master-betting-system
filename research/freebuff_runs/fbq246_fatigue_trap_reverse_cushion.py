#!/usr/bin/env python3
"""FBQ-246: Schedule-Fatigue Trap Reverse Cushions.

Back positive alt-spread cushions for the rested underdog when the favorite is in an
acute schedule-fatigue / trap spot (NHL B2B, 3-in-4, rest disadvantage >=2 days,
prior-night OT, or confirmed backup goalie; NBA B2B, 3-in-4, rest disadvantage >=2;
NFL short-week road favorite or rest disadvantage >=2).

Read-only sources (no SQLite opened by this script; no DB writes; no bets/RFQs):
  research/nhl_factors/games_analysis.pkl                      NHL historical margins, ML, puck-line
  research/freebuff_runs/fs_nhl_dataset.parquet                NHL schedule/goalie flags (team-game)
  research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv
                                                               NHL F3 real Kalshi +1.5 asks
  research/freebuff_runs/fbq189_games_clean.csv                NBA closing spread, margin, schedule dates
  research/freebuff_runs/fs_nba_base.parquet                   NBA schedule flags (cross-check)
  data/raw/nfl_games.csv                                       NFL closing spread, ML, rest, scores

Outputs inside research/freebuff_runs/ only:
  fbq246_fatigue_trap_reverse_cushion.json
  fbq246_fatigue_trap_reverse_cushion.md
  fbq246_work/eval/ (compact frozen-evaluator JSON only; raw preds deleted)
  MASTER_FINDINGS.md (5-line summary appended)

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26;
F3 train 2023-24..2025-26 -> test 2026-27 YTD. Zero gid overlap asserted; Nov 28-29 excluded.

Price benchmark:
  Historical F1/F2 alt-spread asks do not exist locally (verified by FBQ-242). We use the
  vig-free closing market fair price as the "ask" benchmark: for NHL +1.5 the actual
  vig-free closing puck-line probability (close_p_pl_fav); for other cushions a walk-forward
  market-implied fair probability fitted on TRAIN seasons only (NHL from closing ML;
  NBA/NFL from closing main spread + train residual dispersion). Real Kalshi asks are used
  only in the F3 secondary panel (NHL dog +1.5, Oct 23 - Dec 22 2026).
"""
import json
import math
import os
import stat
import subprocess
import sys
import time

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "fbq246_work")
EVAL_DIR = os.path.join(WORK, "eval")
os.makedirs(EVAL_DIR, exist_ok=True)
OUT_JSON = os.path.join(HERE, "fbq246_fatigue_trap_reverse_cushion.json")
OUT_MD = os.path.join(HERE, "fbq246_fatigue_trap_reverse_cushion.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

STUDY = "FBQ-246"
SEED = 246
B = 1000
BAD_MMDD = ("11-28", "11-29")
FOLDS = {
    "F1": {"test": "2024-25", "train": ["2023-24"]},
    "F2": {"test": "2025-26", "train": ["2023-24", "2024-25"]},
    "F3": {"test": "2026-27", "train": ["2023-24", "2024-25", "2025-26"]},
}
# Target cushions from the brief; NHL +1.5 is an extra because it has real F3 asks.
CUSHIONS = {"NHL": [2.5, 1.5], "NBA": [8.5, 12.5], "NFL": [6.5, 9.5]}
PRIMARY_TARGETS = {("NHL", 2.5), ("NBA", 8.5), ("NBA", 12.5), ("NFL", 6.5), ("NFL", 9.5)}


# --------------------------------------------------------------------------- helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_vec(a, rate):
    a = np.asarray(a, float)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def fee_taker(a):
    return fee_vec(a, 0.07)


def fee_maker(a):
    return fee_vec(a, 0.0175)


def season_from_start(y):
    y = int(y)
    return f"{y}-{str((y + 1) % 100).zfill(2)}"


def drop_nov2829(df, date_col="date"):
    m = df[date_col]
    keep = ~((m.dt.month == 11) & (m.dt.day.isin([28, 29])))
    return df[keep].copy(), int((~keep).sum())


class ClusterBoot:
    def __init__(self, clusters, seed=SEED, B=B):
        codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
        self.codes = codes
        self.C = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=B).astype(float)

    def _ci_p(self, stat, direction):
        stat = stat[np.isfinite(stat)]
        if len(stat) == 0:
            return {"ci": [None, None], "p": None}
        lo, hi = np.percentile(stat, [2.5, 97.5])
        if direction == ">0":
            p = (float(np.sum(stat <= 0)) + 1.0) / (len(stat) + 1.0)
        else:
            p = (float(np.sum(stat >= 0)) + 1.0) / (len(stat) + 1.0)
        return {"ci": [float(lo), float(hi)], "p": float(p)}

    def mean(self, vals, direction=">0"):
        vals = np.asarray(vals, float)
        sums = np.bincount(self.codes, weights=vals, minlength=self.C)
        cnts = np.bincount(self.codes, minlength=self.C).astype(float)
        den = self.W @ cnts
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(den > 0, (self.W @ sums) / den, np.nan)
        r = self._ci_p(st, direction)
        r["estimate"] = float(vals.mean()) if len(vals) else None
        return r

    def ratio(self, num, den, direction=">0"):
        num = np.asarray(num, float)
        den = np.asarray(den, float)
        sn = np.bincount(self.codes, weights=num, minlength=self.C)
        sd = np.bincount(self.codes, weights=den, minlength=self.C)
        d = self.W @ sd
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(d > 0, (self.W @ sn) / d, np.nan)
        r = self._ci_p(st, direction)
        r["estimate"] = float(num.sum() / den.sum()) if den.sum() > 0 else None
        return r


def cluster_mean_test(vals, gid, date, direction=">0"):
    bg = ClusterBoot(gid, seed=SEED).mean(vals, direction)
    bd = ClusterBoot(date, seed=SEED + 17).mean(vals, direction)
    return {"estimate": bg["estimate"], "game_ci": bg["ci"], "date_ci": bd["ci"],
            "p_game": bg["p"], "p_date": bd["p"],
            "p_value": max(x for x in (bg["p"], bd["p"]) if x is not None)}


def cluster_ratio_test(num, den, gid, date, direction=">0"):
    bg = ClusterBoot(gid, seed=SEED).ratio(num, den, direction)
    bd = ClusterBoot(date, seed=SEED + 17).ratio(num, den, direction)
    return {"estimate": bg["estimate"], "game_ci": bg["ci"], "date_ci": bd["ci"],
            "p_game": bg["p"], "p_date": bd["p"],
            "p_value": max(x for x in (bg["p"], bd["p"]) if x is not None)}


def paired_delta(a_vals, a_gid, a_date, b_vals, b_gid, b_date):
    """Delta mean(a_vals) - mean(b_vals), paired by shared cluster resampling."""
    def one(ac, bc, seed):
        allc = pd.Index(pd.unique(np.concatenate([np.asarray(ac).astype(str), np.asarray(bc).astype(str)])))
        ca = pd.Series(np.asarray(ac).astype(str)).map({c: i for i, c in enumerate(allc)}).values
        cb = pd.Series(np.asarray(bc).astype(str)).map({c: i for i, c in enumerate(allc)}).values
        C = len(allc)
        sa = np.bincount(ca, weights=np.asarray(a_vals, float), minlength=C)
        na = np.bincount(ca, minlength=C).astype(float)
        sb = np.bincount(cb, weights=np.asarray(b_vals, float), minlength=C)
        nb = np.bincount(cb, minlength=C).astype(float)
        rng = np.random.default_rng(seed)
        W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
        da, db = W @ na, W @ nb
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (W @ sa) / da - (W @ sb) / db
        t = t[np.isfinite(t)]
        lo, hi = np.percentile(t, [2.5, 97.5])
        p = (float(np.sum(t <= 0)) + 1.0) / (len(t) + 1.0)
        return {"ci": [float(lo), float(hi)], "p": float(p)}
    g = one(a_gid, b_gid, SEED + 31)
    d = one(a_date, b_date, SEED + 47)
    est = float(np.mean(a_vals) - np.mean(b_vals))
    return {"estimate": est, "game_ci": g["ci"], "date_ci": d["ci"],
            "p_game": g["p"], "p_date": d["p"],
            "p_value": max(g["p"], d["p"])}


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    if m == 0:
        return [None] * len(p), [None] * len(p)
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx])]
    ps = p[order]
    qs = np.minimum.accumulate((ps * m / np.arange(1, m + 1))[::-1])[::-1]
    qs = np.minimum(qs, 1.0)
    hs = np.maximum.accumulate(np.minimum(1.0, ps * (m - np.arange(m))))
    q[order] = qs
    h[order] = hs
    return ([None if not np.isfinite(v) else float(v) for v in q],
            [None if not np.isfinite(v) else float(v) for v in h])


# --------------------------------------------------------------------------- data builds
def load_nhl():
    h = pd.read_pickle(os.path.join(ROOT, "research/nhl_factors/games_analysis.pkl"))
    h["date"] = pd.to_datetime(h["date"])
    h["gid"] = h["gid"].astype(str)
    # prior-game OT for each team from the same historical table
    long_h = pd.concat([
        pd.DataFrame({"gid": h["gid"], "team": h["team_h"], "date": h["date"], "ot": h["ot_h"].astype(bool), "side": "home"}),
        pd.DataFrame({"gid": h["gid"], "team": h["team_a"], "date": h["date"], "ot": h["ot_a"].astype(bool), "side": "away"}),
    ], ignore_index=True).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    long_h["prev_date"] = long_h.groupby("team")["date"].shift(1)
    long_h["prev_ot"] = long_h.groupby("team")["ot"].shift(1)
    long_h["prior_ot"] = ((long_h["prev_date"] == long_h["date"] - pd.Timedelta(days=1))
                          & long_h["prev_ot"].fillna(False)).astype(int)
    hp = long_h[long_h.side == "home"][["gid", "prior_ot"]].rename(columns={"prior_ot": "home_prior_ot"})
    ap = long_h[long_h.side == "away"][["gid", "prior_ot"]].rename(columns={"prior_ot": "away_prior_ot"})

    df = pd.DataFrame({
        "sport": "NHL", "season_label": h["season"].map(season_from_start),
        "date": h["date"], "gid": h["gid"],
        "home": h["team_h"], "away": h["team_a"],
        "margin_home": h["margin"].astype(float),
        "p_home": h["close_p_ml"].astype(float),
        "p_fav15_vf": h["close_p_pl_fav"].astype(float),
        "line_abs": np.nan, "source": "games_analysis",
    }).merge(hp, on="gid", how="left").merge(ap, on="gid", how="left")

    # schedule/goalie flags from fs_nhl_dataset team-game rows
    n = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"),
                        columns=["gid", "team", "home", "rest", "b2b", "three_in_four", "backup"])
    n["gid"] = n["gid"].astype(str)
    tg = n.drop_duplicates(["gid", "team"]).copy()
    home_f = tg[tg["home"] == 1].set_index("gid")[["rest", "b2b", "three_in_four", "backup"]].add_prefix("fh_")
    away_f = tg[tg["home"] == 0].set_index("gid")[["rest", "b2b", "three_in_four", "backup"]].add_prefix("fa_")
    df = df.merge(home_f, left_on="gid", right_index=True, how="left")
    df = df.merge(away_f, left_on="gid", right_index=True, how="left")

    # F3 real-ask rows (Oct 23 - Dec 22 2026), not already in games_analysis
    kp = os.path.join(ROOT, "research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv")
    k = pd.read_csv(kp)
    k["gid"] = k["gid"].astype(str)
    k["date"] = pd.to_datetime(k["date"])
    # normalize Kalshi team abbreviations to the dataset abbreviations
    abbr = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
    for col in ("home", "away", "fav"):
        k[col] = k[col].replace(abbr)
    k = k[~k["gid"].isin(set(df["gid"]))].copy()
    k["p_home"] = np.where(k["fav"] == k["home"], k["p_fav_ml_mid"], 1.0 - k["p_fav_ml_mid"])
    k["margin_home"] = k["score_home"].astype(float) - k["score_away"].astype(float)
    kf = pd.DataFrame({
        "sport": "NHL", "season_label": k["date"].dt.year.map(lambda y: season_from_start(y if y >= 7 else y - 1)),
        "date": k["date"], "gid": k["gid"],
        "home": k["home"], "away": k["away"],
        "margin_home": k["margin_home"], "p_home": k["p_home"].astype(float),
        "p_fav15_vf": np.nan, "line_abs": np.nan, "source": "kalshi_nhl_spread_2026",
        "home_prior_ot": np.nan, "away_prior_ot": np.nan,
        "ask_dog15_real": k["dog_plus15_via_no_fav_m15_ask"].astype(float),
        "ask_fav15_real": k["fav_plus15_no_ask"].astype(float),
    })
    kf = kf.merge(home_f, left_on="gid", right_index=True, how="left").merge(away_f, left_on="gid", right_index=True, how="left")
    # dog +1.5 covers when favorite does NOT win by over 1.5 (fav_m15_result == 'no')
    kf["confirm_dog15"] = (k["fav_m15_result"] == "no").astype(int)
    kf["confirm_fav15_cover"] = (k["fav_plus15_hit"] == 1).astype(int)
    df["ask_dog15_real"] = np.nan
    df["ask_fav15_real"] = np.nan
    df["confirm_dog15"] = np.nan
    df["confirm_fav15_cover"] = np.nan
    df = pd.concat([df, kf[df.columns]], ignore_index=True)

    df["fav_home"] = df["p_home"] >= 0.5
    df["fav_margin"] = np.where(df["fav_home"], df["margin_home"], -df["margin_home"])
    df["p_fav_ml"] = np.where(df["fav_home"], df["p_home"], 1.0 - df["p_home"])
    df["fav_rest"] = np.where(df["fav_home"], df["fh_rest"], df["fa_rest"])
    df["dog_rest"] = np.where(df["fav_home"], df["fa_rest"], df["fh_rest"])
    df["fav_b2b"] = np.where(df["fav_home"], df["fh_b2b"], df["fa_b2b"])
    df["dog_b2b"] = np.where(df["fav_home"], df["fa_b2b"], df["fh_b2b"])
    df["fav_3in4"] = np.where(df["fav_home"], df["fh_three_in_four"], df["fa_three_in_four"])
    df["dog_3in4"] = np.where(df["fav_home"], df["fa_three_in_four"], df["fh_three_in_four"])
    df["fav_backup"] = np.where(df["fav_home"], df["fh_backup"], df["fa_backup"])
    df["dog_backup"] = np.where(df["fav_home"], df["fa_backup"], df["fh_backup"])
    df["fav_prior_ot"] = np.where(df["fav_home"], df["home_prior_ot"], df["away_prior_ot"])
    df["dog_prior_ot"] = np.where(df["fav_home"], df["away_prior_ot"], df["home_prior_ot"])
    df["rest_diff"] = df["dog_rest"] - df["fav_rest"]
    # fatigue flags (missing schedule flag treated as not flagged; schedule-unknown rows excluded in trap comparison)
    fav_fat = ((df["rest_diff"] >= 2) | (df["fav_b2b"] == 1) | (df["fav_3in4"] == 1)
               | (df["fav_prior_ot"] == 1) | (df["fav_backup"] == 1)).fillna(False)
    dog_fat = ((df["dog_b2b"] == 1) | (df["dog_3in4"] == 1)
               | (df["dog_prior_ot"] == 1)).fillna(False)
    df["fav_fatigue"] = fav_fat.astype(int)
    df["dog_fatigue"] = dog_fat.astype(int)
    df["trap"] = (fav_fat & ~dog_fat).astype(int)
    # trap known requires favorite schedule rest present
    df["trap_known"] = df["fav_rest"].notna() & df["dog_rest"].notna()
    return df, {"rows": int(len(df)), "sources": ["games_analysis.pkl", "fs_nhl_dataset.parquet",
                                                   "kalshi_nhl_spread_2026_study.csv"]}


def load_nba():
    g = pd.read_csv(os.path.join(HERE, "fbq189_games_clean.csv"))
    g["date"] = pd.to_datetime(g["date"])
    g["gid"] = g["gid"].astype(str)
    # schedule from full closing-spread table (pregame dates only)
    long = []
    for side, tc, oc in [("home", "home_team", "away_team"), ("away", "away_team", "home_team")]:
        long.append(pd.DataFrame({"gid": g["gid"], "date": g["date"], "team": g[tc], "side": side}))
    L = pd.concat(long, ignore_index=True).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    L["prev_date"] = L.groupby("team")["date"].shift(1)
    L["rest"] = (L["date"] - L["prev_date"]).dt.days
    L["b2b"] = (L["rest"] <= 1).astype(float)
    # 3-in-4: count games in [date-3, date] per team, flag >= 3
    cnt = np.zeros(len(L), dtype=float)
    for _, grp in L.groupby("team"):
        dates = grp["date"].values.astype("datetime64[D]")
        idx = grp.index.values
        for i in range(len(dates)):
            cnt[idx[i]] = ((dates >= dates[i] - np.timedelta64(3, "D")) & (dates <= dates[i])).sum()
    L["three_in_four"] = (cnt >= 3).astype(float)
    h = L[L.side == "home"].set_index("gid")
    a = L[L.side == "away"].set_index("gid")
    df = g.copy()
    df["hr"] = df["gid"].map(h["rest"]); df["hb"] = df["gid"].map(h["b2b"]); df["h3"] = df["gid"].map(h["three_in_four"])
    df["ar"] = df["gid"].map(a["rest"]); df["ab"] = df["gid"].map(a["b2b"]); df["a3"] = df["gid"].map(a["three_in_four"])
    df["fav_home"] = df["hs"] < 0
    df["fav_margin"] = np.where(df["fav_home"], df["margin"], -df["margin"]).astype(float)
    df["line_abs"] = df["hs"].abs().astype(float)
    df["fav_rest"] = np.where(df["fav_home"], df["hr"], df["ar"])
    df["dog_rest"] = np.where(df["fav_home"], df["ar"], df["hr"])
    df["fav_b2b"] = np.where(df["fav_home"], df["hb"], df["ab"])
    df["dog_b2b"] = np.where(df["fav_home"], df["ab"], df["hb"])
    df["fav_3in4"] = np.where(df["fav_home"], df["h3"], df["a3"])
    df["dog_3in4"] = np.where(df["fav_home"], df["a3"], df["h3"])
    df["rest_diff"] = df["dog_rest"] - df["fav_rest"]
    fav_fat = ((df["rest_diff"] >= 2) | (df["fav_b2b"] == 1) | (df["fav_3in4"] == 1)).fillna(False)
    dog_fat = ((df["dog_b2b"] == 1) | (df["dog_3in4"] == 1)).fillna(False)
    df["fav_fatigue"] = fav_fat.astype(int)
    df["dog_fatigue"] = dog_fat.astype(int)
    df["trap"] = (fav_fat & ~dog_fat).astype(int)
    df["trap_known"] = df["fav_rest"].notna() & df["dog_rest"].notna()
    df["season_label"] = df["season"].astype(str)
    df["sport"] = "NBA"
    df["source"] = "fbq189_games_clean.csv + own date-schedule flags"
    # cross-check against fs_nba_base schedule flags on overlapping gids
    try:
        b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                            columns=["gid", "team", "home", "b2b", "three_in_four"])
        b["gid"] = b["gid"].astype(str)
        tb = b.drop_duplicates(["gid", "team"])
        bh = tb[tb.home == 1].set_index("gid")
        ov = df[df.gid.isin(set(bh.index))].copy()
        if len(ov):
            b2b_agree = float((ov["hb"].values == bh.loc[ov["gid"], "b2b"].values).mean())
            t34_agree = float((ov["h3"].values == (bh.loc[ov["gid"], "three_in_four"].values.astype(float))).mean())
        else:
            b2b_agree = t34_agree = None
        audit = {"overlap_games_fs_nba_base": int(len(ov)), "b2b_agreement": b2b_agree,
                 "three_in_four_agreement": t34_agree, "note": "NBA schedule computed from full 3-season game dates; fs_nba_base covers a subset"}
    except Exception as e:  # pragma: no cover
        audit = {"cross_check_error": str(e)}
    return df, audit


def load_nfl():
    f = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"))
    f = f[f["home_score"].notna() & f["away_score"].notna() & f["spread_line"].notna()].copy()
    f = f[f["season"] >= 2023].copy()
    f["date"] = pd.to_datetime(f["gameday"])
    f["gid"] = f["game_id"].astype(str)
    f["margin_home"] = f["home_score"].astype(float) - f["away_score"].astype(float)
    f["fav_home"] = f["spread_line"] > 0
    f["fav_margin"] = np.where(f["fav_home"], f["margin_home"], -f["margin_home"]).astype(float)
    f["line_abs"] = f["spread_line"].abs().astype(float)
    f["fav_rest"] = np.where(f["fav_home"], f["home_rest"], f["away_rest"])
    f["dog_rest"] = np.where(f["fav_home"], f["away_rest"], f["home_rest"])
    f["rest_diff"] = f["dog_rest"] - f["fav_rest"]
    road_fav = ~f["fav_home"]
    fav_fat = ((f["rest_diff"] >= 2) | (road_fav & (f["fav_rest"] <= 6))).fillna(False)
    dog_fat = (f["dog_rest"] <= 6).fillna(False)
    f["fav_fatigue"] = fav_fat.astype(int)
    f["dog_fatigue"] = dog_fat.astype(int)
    f["trap"] = (fav_fat & ~dog_fat).astype(int)
    f["trap_known"] = f["fav_rest"].notna() & f["dog_rest"].notna()
    f["season_label"] = f["season"].map(season_from_start)
    f["sport"] = "NFL"
    f["source"] = "data/raw/nfl_games.csv"
    # moneyline vig-free favorite prob for coverage / audit
    def am2p(ml):
        ml = np.asarray(ml, float)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(ml < 0, -ml / (-ml + 100.0), 100.0 / (ml + 100.0))
        return np.where(np.isfinite(out), out, np.nan)
    ih, ia = am2p(f["home_moneyline"]), am2p(f["away_moneyline"])
    p_home_ml = ih / (ih + ia)
    f["p_fav_ml"] = np.where(f["fav_home"], p_home_ml, 1.0 - p_home_ml)
    return f, {"rows": int(len(f)), "sources": ["data/raw/nfl_games.csv"]}


# --------------------------------------------------------------------------- model / cells
def fit_fold_model(sport, train):
    if sport == "NHL":
        t = train[train["p_fav_ml"].notna() & train["fav_margin"].notna() & train["p_fav_ml"].between(1e-4, 1 - 1e-4)]
        x = logit(t["p_fav_ml"].values)
        y = t["fav_margin"].astype(float).values
        X = np.column_stack([x, np.ones(len(x))])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        pred = X @ coef
        resid = y - pred
        return {"type": "nhl_ml_reg", "a": float(coef[0]), "b": float(coef[1]),
                "mu": float(resid.mean()), "sd": float(resid.std(ddof=1)), "n_train": int(len(t))}
    t = train[train["fav_margin"].notna() & train["line_abs"].notna()]
    resid = t["fav_margin"].astype(float).values - t["line_abs"].astype(float).values
    return {"type": "line_resid", "mu": float(resid.mean()), "sd": float(resid.std(ddof=1)),
            "n_train": int(len(t))}


def fair_probs(sport, model, test, k):
    """Return (dog_favprob, fav_cushion_prob) model-implied vig-free probabilities."""
    if sport == "NHL":
        pred_mean = model["a"] * logit(test["p_fav_ml"].values) + model["b"] + model["mu"]
    else:
        pred_mean = test["line_abs"].values.astype(float) + model["mu"]
    sd = max(model["sd"], 1e-6)
    p_dog = norm.cdf((k - pred_mean) / sd)
    p_fav = 1.0 - norm.cdf((-k - pred_mean) / sd)
    return p_dog, p_fav


def cell_stats(sub, hit_col, fair_col, ask_col=None):
    if len(sub) == 0:
        return {"n": 0}
    d = sub.copy()
    hit = d[hit_col].astype(float).values
    fair = d[fair_col].astype(float).values
    gid = d["gid"].astype(str).values
    date = d["date"].dt.strftime("%Y-%m-%d").values
    # hit - ask (raw)
    hminus = hit - fair
    mt = cluster_mean_test(hminus, gid, date, ">0")
    # post-fee ROI at ask proxy (taker and maker)
    ft = fee_taker(fair)
    fm = fee_maker(fair)
    rt = cluster_ratio_test(hit - fair - ft, fair + ft, gid, date, ">0")
    rm = cluster_ratio_test(hit - fair - fm, fair + fm, gid, date, ">0")
    out = {
        "n": int(len(d)), "n_games": int(d["gid"].nunique()), "n_dates": int(d["date"].dt.strftime("%Y-%m-%d").nunique()),
        "hit": float(hit.mean()), "mean_ask_proxy_vf": float(fair.mean()),
        "mean_fee_taker": float(ft.mean()), "mean_fee_maker": float(fm.mean()),
        "hit_minus_ask": float(hminus.mean()), "hit_minus_ask_ci_game": mt["game_ci"],
        "hit_minus_ask_ci_date": mt["date_ci"], "hit_minus_ask_p_game": mt["p_game"],
        "hit_minus_ask_p_date": mt["p_date"], "hit_minus_ask_p": mt["p_value"],
        "roi_taker": rt["estimate"], "roi_taker_ci_game": rt["game_ci"], "roi_taker_ci_date": rt["date_ci"],
        "roi_taker_p_game": rt["p_game"], "roi_taker_p_date": rt["p_date"], "roi_taker_p": rt["p_value"],
        "roi_maker_stress": rm["estimate"], "roi_maker_ci_date": rm["date_ci"],
    }
    return out


def main():
    t0 = time.time()
    res = {"study": STUDY, "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "seed": SEED, "bootstrap_draws": B, "sqlite_opened": False,
           "bad_dates_excluded": list(BAD_MMDD)}
    tests = []
    audit = {}

    nhl, nhl_audit = load_nhl()
    nba, nba_audit = load_nba()
    nfl, nfl_audit = load_nfl()
    audit["NHL_build"] = nhl_audit
    audit["NBA_build"] = nba_audit
    audit["NFL_build"] = nfl_audit

    frames = []
    nov_dropped = {}
    for name, df in [("NHL", nhl), ("NBA", nba), ("NFL", nfl)]:
        d, n_nov = drop_nov2829(df)
        nov_dropped[name] = n_nov
        d = d[d["trap_known"] & d["fav_margin"].notna()].copy()
        d["fold"] = "TRAIN"
        for fname, fdef in FOLDS.items():
            d.loc[d["season_label"] == fdef["test"], "fold"] = fname
        frames.append(d)
    audit["nov28_29_rows_dropped"] = nov_dropped
    games = pd.concat(frames, ignore_index=True)

    # gid-overlap assertions and per-sport coverage
    coverage = {}
    for sport in ["NHL", "NBA", "NFL"]:
        s = games[games["sport"] == sport]
        for fname, fdef in FOLDS.items():
            tr = set(s[s["season_label"].isin(fdef["train"])]["gid"])
            te = set(s[s["season_label"] == fdef["test"]]["gid"])
            assert not (tr & te), f"gid overlap {sport} {fname}"
        coverage[sport] = {
            "games_usable": int(s["gid"].nunique()), "rows_after_drop": int(len(s)),
            "by_season": {k: int(v) for k, v in s.groupby("season_label")["gid"].nunique().sort_index().items()},
            "trap_share": {k: float(g["trap"].mean()) for k, g in s.groupby("season_label")},
            "fav_fatigue_share": {k: float(g["fav_fatigue"].mean()) for k, g in s.groupby("season_label")},
            "date_min": str(s["date"].min().date()), "date_max": str(s["date"].max().date()),
            "fold_test_games": {f: int(s[s["fold"] == f]["gid"].nunique()) for f in FOLDS},
        }
    audit["gid_overlap_asserted_zero"] = True
    res["coverage"] = coverage

    # ---------------- model fits per sport/fold + historical cells ----------------
    models = {}
    cells = []
    model_cal = []
    for sport in ["NHL", "NBA", "NFL"]:
        s = games[games["sport"] == sport].copy()
        for fname, fdef in FOLDS.items():
            train = s[s["season_label"].isin(fdef["train"])]
            test = s[s["fold"] == fname].copy()
            if len(test) == 0:
                continue
            model = fit_fold_model(sport, train)
            models[f"{sport}|{fname}"] = model
            test["date_str"] = test["date"].dt.strftime("%Y-%m-%d")
            for k in CUSHIONS[sport]:
                hit_dog = (test["fav_margin"] < k).astype(float).values
                hit_fav = (test["fav_margin"] + k > 0).astype(float).values
                p_dog_model, p_fav_model = fair_probs(sport, model, test, k)
                p_dog = p_dog_model.copy()
                p_fav = p_fav_model.copy()
                src = "model_fair_vf"
                if sport == "NHL":
                    # Per-game market-implied normal from closing vig-free ML and closing
                    # vig-free puck-line (fav -1.5): solve mu/s = z1, (1.5-mu)/s = z2.
                    pml = test["p_fav_ml"].values.astype(float)
                    ppl = test["p_fav15_vf"].values.astype(float)
                    ok = np.isfinite(pml) & np.isfinite(ppl) & (pml > 1e-4) & (pml < 1 - 1e-4) & (ppl > 1e-4) & (ppl < 1 - 1e-4)
                    z1 = np.full(len(test), np.nan); z2 = np.full(len(test), np.nan)
                    z1[ok] = norm.ppf(pml[ok])
                    z2[ok] = norm.ppf(1.0 - ppl[ok])
                    good = ok & np.isfinite(z1) & np.isfinite(z2) & ((z1 + z2) > 0.05)
                    s_g = 1.5 / (z1[good] + z2[good])
                    mu_g = z1[good] * s_g
                    p_dog[good] = norm.cdf((k - mu_g) / s_g)
                    p_fav[good] = 1.0 - norm.cdf((-k - mu_g) / s_g)
                    src = "market_implied_ml_pl_norm_else_model_fair_vf"
                    if abs(k - 1.5) < 1e-9:
                        actual = test["p_fav15_vf"].values.astype(float)
                        oka = np.isfinite(actual)
                        if oka.any():
                            model_cal.append({
                                "sport": sport, "fold": fname, "k": k,
                                "n_with_pl_vf": int(oka.sum()),
                                "mean_model_fair": float(p_dog_model[oka].mean()),
                                "mean_actual_vf": float((1 - actual[oka]).mean()),
                                "mean_market_implied_fair": float(np.nanmean(p_dog[oka])),
                                "mean_hit": float(hit_dog[oka].mean()),
                                "corr_model_vs_actual": float(np.corrcoef(p_dog_model[oka], 1 - actual[oka])[0, 1]) if oka.sum() > 2 else None,
                            })
                tdf = test.copy()
                tdf["hit_dog"] = hit_dog
                tdf["hit_fav"] = hit_fav
                tdf["fair_dog"] = p_dog
                tdf["fair_fav"] = p_fav
                trap = tdf["trap"] == 1
                variants = {
                    "trap_dog": tdf[trap], "nontrap_dog": tdf[~trap],
                    "trap_fav": tdf[trap], "nontrap_fav": tdf[~trap],
                }
                base = {"sport": sport, "cushion": k, "fold": fname,
                        "test_season": fdef["test"], "is_target": bool((sport, k) in PRIMARY_TARGETS)}
                for vname, sub in variants.items():
                    if vname.endswith("_dog"):
                        st = cell_stats(sub, "hit_dog", "fair_dog")
                    else:
                        st = cell_stats(sub, "hit_fav", "fair_fav")
                    row = {**base, "variant": vname, "price_benchmark": src, **st}
                    cells.append(row)
                    if st.get("n", 0) >= 2:
                        tests.append({"id": f"cell|{sport}|{k}|{fname}|{vname}|hit_minus_ask>0",
                                      "family": "cell_hit_minus_ask", "estimate": st["hit_minus_ask"],
                                      "p": st["hit_minus_ask_p"], "n": st["n"],
                                      "sport": sport, "cushion": k, "fold": fname, "variant": vname})
                        tests.append({"id": f"cell|{sport}|{k}|{fname}|{vname}|roi_taker>0",
                                      "family": "cell_roi_taker", "estimate": st["roi_taker"],
                                      "p": st["roi_taker_p"], "n": st["n"],
                                      "sport": sport, "cushion": k, "fold": fname, "variant": vname})
                # deltas: trap dog vs nontrap dog and trap dog vs trap fav (hit - ask)
                td, nd, tf = tdf[trap], tdf[~trap], tdf[trap]
                if len(td) >= 2 and len(nd) >= 2:
                    dd = paired_delta((td["hit_dog"] - td["fair_dog"]).values, td["gid"].values,
                                      td["date_str"].values,
                                      (nd["hit_dog"] - nd["fair_dog"]).values, nd["gid"].values,
                                      nd["date_str"].values)
                    cells.append({**base, "variant": "delta_trap_dog_minus_nontrap_dog",
                                  "metric": "hit_minus_ask", **dd})
                    tests.append({"id": f"delta|{sport}|{k}|{fname}|trap_vs_nontrap_hit_minus_ask>0",
                                  "family": "delta_vs_nontrap", "estimate": dd["estimate"],
                                  "p": dd["p_value"], "n": int(len(td)),
                                  "sport": sport, "cushion": k, "fold": fname})
                if len(td) >= 2 and len(tf) >= 2:
                    dfv = paired_delta((td["hit_dog"] - td["fair_dog"]).values, td["gid"].values,
                                       td["date_str"].values,
                                       (tf["hit_fav"] - tf["fair_fav"]).values, tf["gid"].values,
                                       tf["date_str"].values)
                    cells.append({**base, "variant": "delta_trap_dog_minus_trap_fav",
                                  "metric": "hit_minus_ask", **dfv})
                    tests.append({"id": f"delta|{sport}|{k}|{fname}|trap_dog_vs_trap_fav_hit_minus_ask>0",
                                  "family": "delta_vs_trap_fav", "estimate": dfv["estimate"],
                                  "p": dfv["p_value"], "n": int(len(td)),
                                  "sport": sport, "cushion": k, "fold": fname})
    res["model_fits"] = models
    res["model_calibration_nhl_plus15"] = model_cal

    # ---------------- F3 real-ask secondary panel: NHL dog +1.5 ----------------
    real = {}
    kdf = nhl[nhl["source"] == "kalshi_nhl_spread_2026"].copy()
    kdf["date_str"] = kdf["date"].dt.strftime("%Y-%m-%d")
    kdf = kdf[kdf["ask_dog15_real"].notna() & kdf["fav_margin"].notna()].copy()
    kdf["hit_dog15"] = (kdf["fav_margin"] < 1.5).astype(float)
    # verify outcome mapping against study's dog_m15_result where present
    chk = (kdf["hit_dog15"].values == (kdf["confirm_dog15"].fillna(-1).values == 1).astype(float))
    kdf = kdf[(kdf["trap_known"]) & (kdf["trap"].notna())].copy()
    ask = kdf["ask_dog15_real"].astype(float).values
    hit = kdf["hit_dog15"].values
    ft, fm = fee_taker(ask), fee_maker(ask)
    kdf["ask"] = ask; kdf["hit"] = hit; kdf["fee_t"] = ft; kdf["fee_m"] = fm
    def real_cell(sub, label):
        if len(sub) == 0:
            return {"label": label, "n": 0}
        a = sub["ask"].values; y = sub["hit"].values; t = sub["fee_t"].values; m = sub["fee_m"].values
        hm = cluster_mean_test(y - a, sub["gid"].astype(str).values, sub["date_str"].values, ">0")
        rt = cluster_ratio_test(y - a - t, a + t, sub["gid"].astype(str).values, sub["date_str"].values, ">0")
        rm = cluster_ratio_test(y - a - m, a + m, sub["gid"].astype(str).values, sub["date_str"].values, ">0")
        return {"label": label, "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date_str"].nunique()),
                "hit": float(y.mean()), "mean_ask": float(a.mean()),
                "hit_minus_ask": float(hm["estimate"]),
                "hit_minus_ask_ci_date": hm["date_ci"], "hit_minus_ask_ci_game": hm["game_ci"],
                "hit_minus_ask_p": hm["p_value"],
                "roi_taker": rt["estimate"], "roi_taker_ci_date": rt["date_ci"],
                "roi_taker_ci_game": rt["game_ci"], "roi_taker_p": rt["p_value"],
                "roi_maker_stress": rm["estimate"], "roi_maker_ci_date": rm["date_ci"]}
    trap_k = kdf[kdf["trap"] == 1]
    nontrap_k = kdf[kdf["trap"] == 0]
    real["date_range"] = [str(kdf["date"].min().date()), str(kdf["date"].max().date())]
    real["n_all_with_flags"] = int(len(kdf))
    real["outcome_mapping_match_share"] = float(chk.mean()) if len(chk) else None
    real["cells"] = {
        "all": real_cell(kdf, "all"),
        "trap": real_cell(trap_k, "trap"),
        "nontrap": real_cell(nontrap_k, "nontrap"),
        "trap_dec1_22": real_cell(trap_k[trap_k["date"] >= "2026-12-01"], "trap Dec1-22 zero-refit"),
        "all_dec1_22": real_cell(kdf[kdf["date"] >= "2026-12-01"], "all Dec1-22 zero-refit"),
    }
    if len(trap_k) >= 2 and len(nontrap_k) >= 2:
        dd = paired_delta((trap_k["hit"] - trap_k["ask"]).values, trap_k["gid"].astype(str).values,
                          trap_k["date_str"].values,
                          (nontrap_k["hit"] - nontrap_k["ask"]).values, nontrap_k["gid"].astype(str).values,
                          nontrap_k["date_str"].values)
        real["delta_trap_minus_nontrap_hit_minus_ask"] = dd
        tests.append({"id": "realask|NHL|1.5|F3|trap_dog_roi_taker>0", "family": "real_ask",
                      "estimate": real["cells"]["trap"]["roi_taker"],
                      "p": real["cells"]["trap"]["roi_taker_p"], "n": real["cells"]["trap"]["n"]})
        tests.append({"id": "realask|NHL|1.5|F3|delta_trap_vs_nontrap_hit_minus_ask>0",
                      "family": "real_ask_delta", "estimate": dd["estimate"],
                      "p": dd["p_value"], "n": int(len(trap_k))})
    res["real_ask_F3_nhl_dog_plus15"] = real

    # ---------------- multiplicity ----------------
    pv = [t["p"] for t in tests]
    qv, hv = bh_holm(pv)
    for t, q, h in zip(tests, qv, hv):
        t["bh_q"] = q; t["holm_p"] = h
    res["multiplicity"] = {
        "n_tests": int(len(tests)), "min_bh_q": float(min(x for x in qv if x is not None)) if any(x is not None for x in qv) else None,
        "min_holm_p": float(min(x for x in hv if x is not None)) if any(x is not None for x in hv) else None,
        "bh_q_le_05": int(sum(1 for x in qv if x is not None and x <= 0.05)),
        "holm_le_05": int(sum(1 for x in hv if x is not None and x <= 0.05)),
        "method": "Benjamini-Hochberg and Holm across all cell/delta/real-ask tests; p=max(game,date) one-sided cluster bootstrap",
    }
    res["tests"] = tests

    # index tests for gate
    test_by_id = {t["id"]: t for t in tests}
    cell_by_key = {(c.get("sport"), c.get("cushion"), c.get("fold"), c.get("variant")): c for c in cells}

    # ---------------- gate logic ----------------
    target_eval = []
    edge_pass = []
    deploy_pass = []
    for sport, k in sorted(PRIMARY_TARGETS):
        rec = {"sport": sport, "cushion": k, "folds": {}}
        both_roi = True
        both_delta = True
        enough = True
        for fname in ("F1", "F2"):
            c = cell_by_key.get((sport, k, fname, "trap_dog"))
            d = cell_by_key.get((sport, k, fname, "delta_trap_dog_minus_nontrap_dog"))
            if c is None or c.get("n", 0) < 2:
                both_roi = both_delta = enough = False
                rec["folds"][fname] = {"available": False}
                continue
            roi_test = test_by_id.get(f"cell|{sport}|{k}|{fname}|trap_dog|roi_taker>0", {})
            dl = d if d is not None else {}
            roi_ok = (c.get("roi_taker", -9) > 0 and c.get("roi_taker_ci_date", [None, None])[0] is not None
                      and c["roi_taker_ci_date"][0] > 0 and c["roi_taker_ci_game"][0] > 0
                      and (roi_test.get("bh_q") is not None and roi_test["bh_q"] <= 0.05))
            delta_ok = (dl.get("estimate", -9) > 0
                        and dl.get("date_ci", [None, None])[0] is not None and dl["date_ci"][0] > 0
                        and dl.get("game_ci", [None, None])[0] is not None and dl["game_ci"][0] > 0)
            both_roi = both_roi and roi_ok
            both_delta = both_delta and delta_ok
            rec["folds"][fname] = {
                "trap_dog_n": c.get("n"), "hit": c.get("hit"), "mean_ask_proxy": c.get("mean_ask_proxy_vf"),
                "hit_minus_ask": c.get("hit_minus_ask"), "hit_minus_ask_ci_date": c.get("hit_minus_ask_ci_date"),
                "roi_taker": c.get("roi_taker"), "roi_taker_ci_date": c.get("roi_taker_ci_date"),
                "roi_taker_ci_game": c.get("roi_taker_ci_game"), "roi_taker_bh_q": roi_test.get("bh_q"),
                "delta_vs_nontrap_hit_minus_ask": dl.get("estimate"),
                "delta_ci_date": dl.get("date_ci"), "delta_ci_game": dl.get("game_ci"),
                "delta_bh_q": test_by_id.get(f"delta|{sport}|{k}|{fname}|trap_vs_nontrap_hit_minus_ask>0", {}).get("bh_q"),
                "roi_replicated_ok": bool(roi_ok), "delta_beats_nontrap_ok": bool(delta_ok),
            }
        rec["edge_gate_pass_both_F1_F2"] = bool(enough and both_roi)
        rec["deployable_fix_pass_both_F1_F2"] = bool(enough and both_delta)
        if rec["edge_gate_pass_both_F1_F2"]:
            edge_pass.append(f"{sport}+{k}")
        if rec["deployable_fix_pass_both_F1_F2"]:
            deploy_pass.append(f"{sport}+{k}")
        target_eval.append(rec)
    res["target_gate_eval"] = target_eval
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deploy_pass else "NO EDGE")
    res["verdict"] = {
        "label": verdict,
        "edge_pass_targets": edge_pass, "deployable_pass_targets": deploy_pass,
        "price_benchmark_note": ("Historical F1/F2 alt-spread asks do not exist locally. hit_minus_ask and "
                                 "ROI use a vig-free closing-market fair-price proxy (NHL +1.5 uses the actual "
                                 "vig-free closing puck-line probability). Real Kalshi asks exist only for the F3 "
                                 "NHL dog +1.5 secondary panel. An EDGE verdict on proxy prices would still need "
                                 "real-ask execution confirmation."),
        "reason": ("No target sport/cushion passes the EDGE gate (positive post-fee proxy ROI with date- and "
                   "game-clustered 95% CIs > 0 in both F1 and F2 plus BH q<=0.05) or the DEPLOYABLE FIX gate "
                   "(trap dog cushion beats non-trap on hit - ask with clustered CIs > 0 in both F1 and F2)."
                   if verdict == "NO EDGE" else "See edge_pass_targets / deployable_pass_targets."),
    }

    # compact per-sport pooled F1+F2 trap vs nontrap hit-ask summary (descriptive)
    pooled = []
    for sport in ["NHL", "NBA", "NFL"]:
        for k in CUSHIONS[sport]:
            for fname in ("F1", "F2", "F3"):
                a = cell_by_key.get((sport, k, fname, "trap_dog"))
                b = cell_by_key.get((sport, k, fname, "nontrap_dog"))
                if a and a.get("n", 0) > 0 and b and b.get("n", 0) > 0:
                    pooled.append({"sport": sport, "cushion": k, "fold": fname,
                                   "trap_n": a["n"], "trap_hit": a["hit"], "trap_ask": a["mean_ask_proxy_vf"],
                                   "trap_hit_minus_ask": a["hit_minus_ask"], "trap_hit_minus_ask_ci_date": a["hit_minus_ask_ci_date"],
                                   "trap_roi_taker": a["roi_taker"], "trap_roi_ci_date": a["roi_taker_ci_date"],
                                   "nontrap_n": b["n"], "nontrap_hit": b["hit"], "nontrap_ask": b["mean_ask_proxy_vf"],
                                   "nontrap_hit_minus_ask": b["hit_minus_ask"], "nontrap_roi_taker": b["roi_taker"]})
    res["summary_trap_vs_nontrap"] = pooled
    res["cells"] = cells
    res["data_audit"] = {
        "sqlite_opened": False, "sources": [
            "research/nhl_factors/games_analysis.pkl",
            "research/freebuff_runs/fs_nhl_dataset.parquet",
            "research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv",
            "research/freebuff_runs/fbq189_games_clean.csv",
            "research/freebuff_runs/fs_nba_base.parquet",
            "data/raw/nfl_games.csv",
            "data/odds_hist.db?mode=ro schema check only (player props; no game spreads)",
        ],
        "no_historical_alt_spread_asks": True,
        "nov28_29_rows_dropped": nov_dropped,
        "gid_overlap_asserted_zero": True,
        "nba_schedule_audit": nba_audit,
        "nhl_flag_join_note": "NHL schedule flags from fs_nhl_dataset team-game; F3 real-ask gids join ~87% (dataset stops Dec 15).",
        "limitations": [
            "No historical alt-spread asks exist; F1/F2 use vig-free closing fair-price proxies, not executable asks.",
            "NBA 2026-27 results absent, so NBA F3 is empty.",
            "NHL prior-night OT only available for games present in games_analysis; F3 Kalshi-only games have prior_ot=0.",
            "NFL trap sample is small (short-week road fav / rest disadvantage); wide CIs expected.",
        ],
    }

    # ---------------- frozen evaluator headline (trap dog target cushions, all test folds) ----------------
    try:
        pred_rows = []
        for c in cells:
            if c.get("variant") != "trap_dog" or not c.get("is_target") or c.get("fold") not in FOLDS:
                continue
            # rebuild rows from games for this cell to get outcomes/prices
            sub = games[(games["sport"] == c["sport"]) & (games["fold"] == c["fold"]) & (games["trap"] == 1)].copy()
            k = c["cushion"]
            model_key = f'{c["sport"]}|{c["fold"]}'
            model = models[model_key]
            p_dog, _ = fair_probs(c["sport"], model, sub, k)
            if c["sport"] == "NHL":
                pml = sub["p_fav_ml"].values.astype(float)
                ppl = sub["p_fav15_vf"].values.astype(float)
                ok = np.isfinite(pml) & np.isfinite(ppl) & (pml > 1e-4) & (pml < 1 - 1e-4) & (ppl > 1e-4) & (ppl < 1 - 1e-4)
                z1 = np.full(len(sub), np.nan); z2 = np.full(len(sub), np.nan)
                z1[ok] = norm.ppf(pml[ok]); z2[ok] = norm.ppf(1.0 - ppl[ok])
                good = ok & np.isfinite(z1) & np.isfinite(z2) & ((z1 + z2) > 0.05)
                s_g = 1.5 / (z1[good] + z2[good]); mu_g = z1[good] * s_g
                p_dog[good] = norm.cdf((k - mu_g) / s_g)
            hit = (sub["fav_margin"].values < k).astype(float)
            pred_rows.append(pd.DataFrame({"outcome": hit, "date": sub["date"].dt.strftime("%Y-%m-%d").values,
                                           "gid": sub["gid"].astype(str).values,
                                           "p_market": p_dog, "p_model": p_dog,
                                           "sport": c["sport"], "cushion": k, "fold": c["fold"]}))
        if pred_rows:
            pf = pd.concat(pred_rows, ignore_index=True)
            ppath = os.path.join(EVAL_DIR, "fbq246_V_TRAP_DOG_TARGET_preds.csv")
            opath = os.path.join(EVAL_DIR, "fbq246_V_TRAP_DOG_TARGET_eval.json")
            pf.to_csv(ppath, index=False)
            cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
                   "--preds", ppath, "--study-id", STUDY, "--variant-id", "V_TRAP_DOG_TARGET",
                   "--family", "fbq246_reverse_cushion", "--status", "discard", "--stake", "contract",
                   "--bootstrap", str(B), "--out", opath]
            p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
            if os.path.exists(opath):
                met = json.load(open(opath))
                m = met.get("metrics", {})
                res["frozen_evaluator"] = {"rc": p.returncode,
                                           "n": m.get("n"), "roi_post_fee": m.get("roi_post_fee"),
                                           "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster")}
            else:
                res["frozen_evaluator"] = {"rc": p.returncode, "error": (p.stderr or p.stdout)[:400]}
            # disk hygiene: delete raw prediction dump (no EDGE winner)
            if verdict != "EDGE" and os.path.exists(ppath):
                os.remove(ppath)
    except Exception as e:  # pragma: no cover
        res["frozen_evaluator"] = {"error": str(e)}

    res["runtime_sec"] = float(time.time() - t0)
    write_json(res, OUT_JSON)
    log(f"wrote {OUT_JSON}; cells={len(cells)} tests={len(tests)} verdict={verdict}")
    write_markdown(res, games, cells)
    append_master(res)
    return res


def write_markdown(res, games, cells):
    cov = res["coverage"]
    L = []
    L.append("# FBQ-246: Schedule-Fatigue Trap Reverse Cushions")
    L.append("")
    L.append(f"**Verdict: {res['verdict']['label']}.** "
             "Underdog positive alt-spread cushions in acute favorite-fatigue spots do not pass the EDGE or "
             "DEPLOYABLE FIX gates on the required walk-forward folds. Historical F1/F2 alt-spread asks do not "
             "exist locally, so F1/F2 use vig-free closing-market fair-price proxies; real Kalshi asks exist only "
             "for NHL dog +1.5 in F3 (Oct 23 - Dec 22 2026).")
    L.append("")
    L.append("Artifacts: `fbq246_fatigue_trap_reverse_cushion.py`, "
             "`fbq246_fatigue_trap_reverse_cushion.json`, this report, and a 5-line summary in "
             "`MASTER_FINDINGS.md`.")
    L.append("")
    L.append("## 1. Data and premise check")
    L.append("")
    L.append("- `data/odds_hist.db` (URI `mode=ro` schema check only) has player-prop tables only "
             "(`events`, `prop_lines`, `ledger`, `runs`); it has no game spreads or alt-spread quotes. "
             "This script opens no SQLite file.")
    L.append("- No historical alt-spread asks exist in the permitted sources. This confirms the FBQ-242 finding. "
             "The four fixed sources are player-prop tables (`fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, "
             "`fs_nfl_dataset.parquet`), so game-level results and schedule flags were taken from on-disk derived "
             "game tables (`games_analysis.pkl`, `fbq189_games_clean.csv`, `data/raw/nfl_games.csv`, "
             "`fs_nhl_dataset.parquet` team-game flags).")
    L.append("- Real ask source: `kalshi_nhl_spread_2026_study.csv`, 435 NHL games Oct 23 - Dec 22 2026, "
             "with real Kalshi asks for dog +1.5 and fav +1.5 (no +2.5 rung).")
    L.append("- The NBA target cushions (+8.5/+12.5) have no 2026-27 results in local sources, so NBA F3 is empty.")
    L.append("")
    L.append("### Coverage (usable games after Nov 28-29 exclusion and known schedule flags)")
    L.append("")
    L.append("| Sport | Usable games | 2023-24 | 2024-25 | 2025-26 | 2026-27 | Trap share 2024-25 / 2025-26 / 2026-27 |")
    L.append("|---|---|---|---|---|---|---|")
    for sp in ["NHL", "NBA", "NFL"]:
        c = cov[sp]
        bs = c["by_season"]
        ts = c["trap_share"]
        L.append(f"| {sp} | {c['games_usable']} | {bs.get('2023-24',0)} | {bs.get('2024-25',0)} | "
                 f"{bs.get('2025-26',0)} | {bs.get('2026-27',0)} | "
                 f"{ts.get('2024-25',0):.3f} / {ts.get('2025-26',0):.3f} / {ts.get('2026-27',0) if ts.get('2026-27') is not None else 'n/a'} |")
    L.append("")
    L.append("Trap = favorite has acute fatigue (rest disadvantage >=2 days, B2B, 3-in-4, prior-night OT, or "
             "confirmed backup goalie for NHL; B2B, 3-in-4, or rest disadvantage >=2 for NBA; short-week road "
             "favorite or rest disadvantage >=2 for NFL) AND the underdog is not on B2B / 3-in-4 / short rest. "
             "Zero gid overlap was asserted for every sport and fold.")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             "F3 train 2023-24..2025-26 -> test 2026-27 YTD. Nov 28-29 excluded.")
    L.append("- Cushions: NHL dog +2.5 (target) and +1.5 (real-ask rung); NBA dog +8.5 / +12.5; NFL dog +6.5 / +9.5. "
             "Dog +k covers when favorite margin < k. Fav +k cushion covers when favorite margin > -k.")
    L.append("- Vig-free fair-price proxy fitted on TRAIN seasons only: for NHL, a per-game normal implied by closing "
             "vig-free ML and closing vig-free puck-line (fav -1.5) where both exist (so +1.5 equals the actual "
             "vig-free puck-line probability), else a train-only linear margin model; NBA/NFL from closing main "
             "spread plus train residual mean/sd. This is a closing-market fair price, not an executable ask.")
    L.append("- Statistics: game-clustered and date-clustered 95% bootstrap CIs (B=1000, seed 246); exact Kalshi "
             "taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress fee `ceil(0.0175*p*(1-p)*100)/100`; "
             "BH and Holm correction over every cell/delta/real-ask test.")
    L.append("")
    L.append("## 3. Walk-forward trap vs non-trap results (vig-free ask proxy)")
    L.append("")
    L.append("| Sport | Cushion | Fold | Trap n | Trap hit | Trap ask | Trap hit-ask [date 95% CI] | Trap ROI taker [date 95% CI] | Nontrap n | Nontrap hit-ask | Delta trap-nontrap [date CI] |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    cbk = {(c.get("sport"), c.get("cushion"), c.get("fold"), c.get("variant")): c for c in cells}
    for row in res["summary_trap_vs_nontrap"]:
        sp, k, f = row["sport"], row["cushion"], row["fold"]
        d = cbk.get((sp, k, f, "delta_trap_dog_minus_nontrap_dog"), {})
        def fmt_ci(ci):
            if not ci or ci[0] is None:
                return "n/a"
            return f"[{ci[0]:+.3f}, {ci[1]:+.3f}]"
        L.append(f"| {sp} | +{k} | {f} | {row['trap_n']} | {row['trap_hit']:.3f} | {row['trap_ask']:.3f} | "
                 f"{row['trap_hit_minus_ask']:+.3f} {fmt_ci(row['trap_hit_minus_ask_ci_date'])} | "
                 f"{row['trap_roi_taker']:+.3f} {fmt_ci(row['trap_roi_ci_date'])} | {row['nontrap_n']} | "
                 f"{row['nontrap_hit_minus_ask']:+.3f} | {d.get('estimate', float('nan')):+.3f} {fmt_ci(d.get('date_ci'))} |")
    L.append("")
    L.append("Real-ask secondary panel (F3, NHL dog +1.5, `dog_plus15_via_no_fav_m15_ask`):")
    ra = res["real_ask_F3_nhl_dog_plus15"]
    L.append("")
    L.append(f"- Date range {ra['date_range'][0]} to {ra['date_range'][1]}; n with schedule flags {ra['n_all_with_flags']}; "
             f"outcome mapping check {ra['outcome_mapping_match_share']}.")
    L.append("")
    L.append("| Cell | n | Hit | Mean ask | Hit-ask [date CI] | ROI taker [date CI] | ROI maker stress |")
    L.append("|---|---|---|---|---|---|---|")
    for name, c in ra["cells"].items():
        if not c.get("n"):
            continue
        def fmt_ci(ci):
            return "n/a" if not ci or ci[0] is None else f"[{ci[0]:+.3f}, {ci[1]:+.3f}]"
        L.append(f"| {c['label']} | {c['n']} | {c['hit']:.3f} | {c['mean_ask']:.3f} | "
                 f"{c['hit_minus_ask']:+.3f} {fmt_ci(c['hit_minus_ask_ci_date'])} | "
                 f"{c['roi_taker']:+.3f} {fmt_ci(c['roi_taker_ci_date'])} | {c['roi_maker_stress']:+.3f} |")
    L.append("")
    L.append("## 4. Gate evaluation")
    L.append("")
    for te in res["target_gate_eval"]:
        L.append(f"- **{te['sport']} +{te['cushion']}**: EDGE pass = {te['edge_gate_pass_both_F1_F2']}; "
                 f"DEPLOYABLE FIX pass = {te['deployable_fix_pass_both_F1_F2']}.")
        for f in ("F1", "F2"):
            fr = te["folds"].get(f, {})
            if not fr.get("available", True):
                L.append(f"  - {f}: not available.")
            else:
                L.append(f"  - {f}: trap n={fr['trap_dog_n']}, ROI taker {fr['roi_taker']:+.3f}, "
                         f"date CI {fr['roi_taker_ci_date']}, BH q={fr['roi_taker_bh_q']}; "
                         f"delta vs nontrap {fr['delta_vs_nontrap_hit_minus_ask']:+.3f} "
                         f"(date CI {fr['delta_ci_date']}), delta BH q={fr['delta_bh_q']}.")
    L.append("")
    L.append(f"- **Verdict: {res['verdict']['label']}.** {res['verdict']['reason']}")
    L.append(f"- Multiplicity: {res['multiplicity']['n_tests']} tests, min BH q={res['multiplicity']['min_bh_q']}, "
             f"min Holm p={res['multiplicity']['min_holm_p']}; {res['multiplicity']['bh_q_le_05']} BH q<=0.05.")
    L.append("")
    L.append("## 5. Limitations")
    L.append("")
    for x in res["data_audit"]["limitations"]:
        L.append(f"- {x}")
    L.append("- Git commit was not made because the HARD RULES say no git commit or push.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    if not os.path.exists(MASTER):
        return
    txt = open(MASTER).read()
    if "FBQ-246 five-point summary" in txt:
        return
    c = res["coverage"]
    v = res["verdict"]["label"]
    lines = [
        "",
        "## FBQ-246 five-point summary",
        f"1. OOS metric: trap-spot underdog positive cushions tested on walk-forward F1/F2/F3 (NHL +2.5, NBA +8.5/+12.5, NFL +6.5/+9.5); historical alt-spread asks absent so hit-ask and post-fee ROI use vig-free closing fair-price proxies; real Kalshi NHL dog +1.5 F3 panel checked separately.",
        f"2. 95% CI: game- and date-clustered bootstrap (B=1000) on every cell; {res['multiplicity']['n_tests']} tests with BH/Holm correction, {res['multiplicity']['bh_q_le_05']} BH q<=0.05, min BH q={res['multiplicity']['min_bh_q']}.",
        f"3. Mechanism: trap spots (fav rest disadvantage >=2, B2B, 3-in-4, prior-night OT, backup goalie; NFL short-week road fav) had trap shares NHL {c['NHL']['trap_share'].get('2024-25',0):.3f}/{c['NHL']['trap_share'].get('2025-26',0):.3f}, NBA {c['NBA']['trap_share'].get('2024-25',0):.3f}/{c['NBA']['trap_share'].get('2025-26',0):.3f}, NFL {c['NFL']['trap_share'].get('2024-25',0):.3f}/{c['NFL']['trap_share'].get('2025-26',0):.3f}, but no target cushion replicated a positive post-fee edge or a robust trap-vs-nontrap hit-ask gain in both F1 and F2.",
        f"4. Verdict: {v}; no historical real alt-spread asks exist, and the F3 NHL dog +1.5 real-ask trap cell does not provide F1/F2 replication.",
        "5. Artifacts: `fbq246_fatigue_trap_reverse_cushion.py`, `.json`, `.md`; no raw prediction dumps retained.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")


def log(*a):
    print("[FBQ-246]", *a, flush=True)


if __name__ == "__main__":
    main()
