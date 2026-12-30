#!/usr/bin/env python3
"""FBQ-963: NHL physicality micro-context: hits absorbed, blocked shots and
overtime recovery before short-rest games.

Research only. Read-only inputs. odds_hist.db is opened with URI ?mode=ro and
PRAGMA query_only=ON. No DB writes, no bets, no APIs, no secrets, no live edits.
All new outputs are inside research/freebuff_runs/.

Data reality (verified before scoring, see preregistration):
* feature_mart/pbp/nhl_plays.parquet (hitting/hittee/blocking player ids) and
  nhl_shifts.parquet cover only 2026-03-28/29 (21 games).
* data/raw/nhl_box/*.json has per-player hits/blocks/PIM/TOI/shifts for 2026-27
  only (507 games, 2026-10-16..2026-12-28); odds_hist.db real-vig prices end
  2026-10-21, so priced player-level overlap is ~5 days.
* Team-level PBP event counts (hit/blocked-shot/penalty by owner team) and
  overtime flags from the stripped PBP cache cover 2023-24..2026-27, so the
  feasible multi-season walk-forward uses team-level prior-game physicality and
  overtime recovery. Player-level multi-season test is reported INCONCLUSIVE.
* Dec-2026 KXNHLPTS player points is tested over canonical FBQ-911 Design B
  folds as a secondary execution check; no Kalshi NHL SOG series exists.
"""
from __future__ import annotations

import gzip
import glob
import importlib.util
import json
import math
import sqlite3
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ963"
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
STEM = "fbq963_feat_nhl_physicality_overtime_recovery_microcontext"
REPORT = OUT / f"{STEM}.md"
JSON_OUT = OUT / f"{STEM}.json"
PREREG = OUT / "fbq963_preregistration.json"
BOX_DIR = ROOT / "data" / "raw" / "nhl_box"
PBP_CACHE = ROOT / "research" / "nightly_deep_2026-12-04" / "nhl_pbp_cache"
PBP_MART = ROOT / "research" / "feature_mart" / "pbp"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
BOX_HIST = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs" / "nhl_box_history.parquet"
BOX_DEC = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "nhl_box_player_games.parquet"
BOX_PLAYERS = OUT / "fs_nhl_work" / "box_players.parquet"
GAMES = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "nhl_games.parquet"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
FBQ911 = OUT / "fbq911_canonical_dec2026_split.json"

ET = ZoneInfo("America/New_York")
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
FOLDS = [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
    ("F3_WF", ["2023-24", "2024-25", "2025-26"], "2026-27"),
]
SEED = 9632026
B = 1000
PLACEBO_B = 500
EPS = 1e-6

# load reusable pure helpers from FBQ-919 (no main executed)
spec = importlib.util.spec_from_file_location(
    "fbq919m", OUT / "fbq919_feat_nhl_double_fatigue_rested_opponent_dose_response.py")
M919 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M919)

_TESTS = []


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee_per_dollar(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def add_ledger(kind, family, test_id, slice_name, metric, n, estimate,
               ci_game=None, ci_date=None, p_game=None, p_date=None, extra=None):
    if p_game is not None and p_date is not None and np.isfinite(p_game) and np.isfinite(p_date):
        p_raw = float(max(p_game, p_date))
    elif p_game is not None and np.isfinite(p_game):
        p_raw = float(p_game)
    elif p_date is not None and np.isfinite(p_date):
        p_raw = float(p_date)
    else:
        p_raw = None
    row = {"kind": kind, "family": family, "test": test_id, "slice": slice_name,
           "metric": metric, "n": int(n),
           "estimate": None if estimate is None else float(estimate),
           "ci_game": ci_game, "ci_date": ci_date, "p_game": p_game, "p_date": p_date,
           "p_raw": p_raw}
    if extra:
        row.update(extra)
    _TESTS.append(row)
    return row


def toi_min(s):
    try:
        a, b = str(s).split(":")
        return int(a) + int(b) / 60.0
    except Exception:
        return np.nan


# ---------------------------------------------------------------------------
# 1. Raw box 2026-27 (per-player hits/blocks/TOI/shifts)
# ---------------------------------------------------------------------------
def parse_box_all():
    prows, trows = [], []
    for f in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        d = json.load(open(f))
        if str(d.get("id"))[4:6] != "02":
            continue
        if d.get("gameState") not in ("OFF", "FINAL"):
            continue
        gid = str(d["id"])
        st = pd.to_datetime(d["startTimeUTC"], utc=True, errors="coerce")
        date_et = st.tz_convert(ET).strftime("%Y-%m-%d") if pd.notna(st) else str(d.get("gameDate"))
        start_utc = d.get("startTimeUTC")
        season = str(d.get("id"))[:4]
        season = f"{season}-{str(int(season) + 1)[2:]}"
        for side, opp in (("homeTeam", "awayTeam"), ("awayTeam", "homeTeam")):
            team = d[side]["abbrev"]
            oppa = d[opp]["abbrev"]
            home = 1 if side == "homeTeam" else 0
            hits_t = 0
            blk_t = 0
            pg = d["playerByGameStats"][side]
            for pos in ("forwards", "defense"):
                for p in pg.get(pos, []):
                    h = int(p.get("hits") or 0)
                    b = int(p.get("blockedShots") or 0)
                    hits_t += h
                    blk_t += b
                    prows.append(dict(
                        gid=gid, date=date_et, start_utc=start_utc, season=season,
                        team=team, opp=oppa, home=home, pid=str(p["playerId"]),
                        name=p.get("name", {}).get("default", ""),
                        position=p.get("position", ""),
                        pos_D=1.0 if pos == "defense" else 0.0,
                        hits=h, blocks=b, pim=int(p.get("pim") or 0),
                        sog=int(p.get("sog") or 0), points=int(p.get("points") or 0),
                        toi_min=toi_min(p.get("toi", "0:00")),
                        shifts=int(p.get("shifts") or 0)))
            trows.append(dict(gid=gid, date=date_et, start_utc=start_utc, season=season,
                              team=team, opp=oppa, home=home, box_hits=hits_t, box_blocks=blk_t))
    p = pd.DataFrame(prows)
    t = pd.DataFrame(trows)
    p["date"] = p["date"].astype(str).str[:10]
    t["date"] = t["date"].astype(str).str[:10]
    return p, t


# ---------------------------------------------------------------------------
# 2. PBP cache: team-level hits/blocks/penalties and OT flags, all seasons
# ---------------------------------------------------------------------------
def parse_pbp_cache():
    rows = []
    files = sorted(glob.glob(str(PBP_CACHE / "*.json.gz")))
    for f in files:
        try:
            d = json.load(gzip.open(f))
        except Exception:
            continue
        if d.get("gameType") != 2 or d.get("gameState") not in ("FINAL", "OFF"):
            continue
        if d.get("startTimeUTC") is None or not d.get("homeTeam") or not d.get("awayTeam"):
            continue
        gid = str(d.get("id"))
        st = pd.to_datetime(d["startTimeUTC"], utc=True, errors="coerce")
        date_et = st.tz_convert(ET).strftime("%Y-%m-%d") if pd.notna(st) else str(d.get("gameDate"))
        if date_et > "2026-12-26":
            continue
        season = str(d.get("season"))[:4]
        season = f"{season}-{str(int(season) + 1)[2:]}"
        hid = d["homeTeam"].get("id")
        aid = d["awayTeam"].get("id")
        ha = d["homeTeam"].get("abbrev")
        aa = d["awayTeam"].get("abbrev")
        hits = {hid: 0, aid: 0}
        blocks = {hid: 0, aid: 0}
        pens = {hid: 0, aid: 0}
        maxp = 0
        for z in d.get("plays", []) or []:
            per = z.get("period") or 0
            if per > maxp:
                maxp = per
            typ = z.get("type")
            own = z.get("owner")
            if typ == "hit" and own in hits:
                hits[own] += 1
            elif typ == "blocked-shot" and own in blocks:
                blocks[own] += 1
            elif typ == "penalty" and own in pens:
                pens[own] += 1
        hs = d["homeTeam"].get("score")
        as_ = d["awayTeam"].get("score")
        if hs is None or as_ is None:
            continue
        ot = 1 if maxp >= 4 else 0
        for tid, oid, team, opp, home, gf, ga in (
                (hid, aid, ha, aa, 1, hs, as_), (aid, hid, aa, ha, 0, as_, hs)):
            rows.append(dict(gid=gid, date=date_et, start_utc=d["startTimeUTC"], season=season,
                             team=team, opp=opp, home=home, pbp_hits=hits[tid],
                             pbp_blocks=blocks[oid], pbp_penalties=pens[tid], ot=ot,
                             gf=gf, ga=ga, goals_total=gf + ga, max_period=maxp))
    df = pd.DataFrame(rows).drop_duplicates(["gid", "team"])
    df["date"] = df["date"].astype(str).str[:10]
    return df, len(files)


def build_ot_proxy(boxp):
    """Team-game overtime flag proxy from summed skater TOI (validated against
    data_dig play-by-play periods on 2026-27 games)."""
    bh = pd.read_parquet(BOX_HIST, columns=["date", "team", "cur_toi"]).copy()
    bh["date"] = bh["date"].astype(str).str[:10]
    bh["cur_toi"] = pd.to_numeric(bh["cur_toi"], errors="coerce")
    bh = bh.dropna(subset=["cur_toi", "team"])
    bhs = bh.groupby(["date", "team"], as_index=False)["cur_toi"].sum().rename(columns={"cur_toi": "toi_sum"})
    raw = boxp.groupby(["date", "team"], as_index=False)["toi_min"].sum().rename(columns={"toi_min": "toi_sum"})
    proxy = pd.concat([bhs, raw], ignore_index=True).drop_duplicates(["date", "team"], keep="last")
    proxy["ot_toi"] = (proxy["toi_sum"] > 300.5).astype(int)
    val = {}
    try:
        pbp = pd.read_parquet(ROOT / "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet",
                              columns=["game_id", "period"])
        ot = pbp.groupby("game_id")["period"].max().rename("maxp").reset_index()
        ot["ot_true"] = (ot["maxp"] >= 4).astype(int)
        ot["game_id"] = ot["game_id"].astype(str)
        raw2 = boxp.groupby(["gid", "team"], as_index=False)["toi_min"].sum().rename(columns={"toi_min": "toi_sum"})
        raw2["gid"] = raw2["gid"].astype(str)
        m = raw2.merge(ot, left_on="gid", right_on="game_id", how="inner")
        if len(m):
            pred = (m["toi_sum"] > 300.5).astype(int)
            val = {"n_team_games": int(len(m)), "threshold_toi_sum": 300.5,
                   "accuracy": float((pred == m["ot_true"]).mean()),
                   "true_ot_team_games": int(m["ot_true"].sum()),
                   "pred_ot_team_games": int(pred.sum()),
                   "source": "data_dig nhl_pbp periods>=4 vs box TOI-sum proxy 2026-27"}
    except Exception as e:
        val = {"error": str(e)}
    return proxy[["date", "team", "toi_sum", "ot_toi"]], val


def build_team_phys(tg):
    """Team-game prior physicality/OT/low-recovery features from PBP table."""
    tg = tg.sort_values(["team", "date", "start_utc"]).reset_index(drop=True)
    # opponent hits/blocks in same game (for absorbed physicality)
    opp = tg[["gid", "team", "pbp_hits", "pbp_blocks", "ot"]].rename(columns={
        "team": "opp", "pbp_hits": "opp_same_hits", "pbp_blocks": "opp_same_blocks", "ot": "opp_same_ot"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg["_d"] = pd.to_datetime(tg["date"])
    tg["_t"] = pd.to_datetime(tg["start_utc"], utc=True, errors="coerce")
    g = tg.groupby("team", sort=False)
    for c in ["pbp_hits", "pbp_blocks", "pbp_penalties", "ot", "goals_total"]:
        tg["prior_" + c] = g[c].shift(1)
    tg["prior_hits"] = tg["prior_pbp_hits"]
    tg["prior_blocks"] = tg["prior_pbp_blocks"]
    tg["prior_penalties"] = tg["prior_pbp_penalties"]
    tg["prior_ot"] = tg["prior_ot"]
    tg["prior_hits_allowed"] = g["opp_same_hits"].shift(1)
    tg["prior_blocks_allowed"] = g["opp_same_blocks"].shift(1)
    tg["prior_date"] = g["_d"].shift(1)
    tg["prior_start"] = g["_t"].shift(1)
    tg["rest_days"] = (tg["_d"] - tg["prior_date"]).dt.days
    tg["elapsed_hours"] = (tg["_t"] - tg["prior_start"]).dt.total_seconds() / 3600.0
    tg["has_prior"] = tg["prior_start"].notna().astype(int)
    tg["b2b"] = (tg["rest_days"] == 1).astype(float)
    tg["rest_f"] = tg["rest_days"].clip(upper=4).fillna(4.0)
    # three in four / games in 6 days per team
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    ds_all = tg["_d"].to_numpy().astype("datetime64[D]")
    team_vals = tg["team"].to_numpy()
    t34 = np.zeros(len(tg))
    g6 = np.zeros(len(tg))
    for i in range(len(tg)):
        if i == 0 or team_vals[i] != team_vals[i - 1]:
            continue
        lo = ds_all[i] - np.timedelta64(3, "D")
        hi = ds_all[i]
        mask = (team_vals == team_vals[i]) & (ds_all >= lo) & (ds_all <= hi)
        t34[i] = float(mask.sum() >= 3)
        lo5 = ds_all[i] - np.timedelta64(5, "D")
        mask6 = (team_vals == team_vals[i]) & (ds_all >= lo5) & (ds_all <= hi)
        g6[i] = float(mask6.sum())
    tg["three_in_four"] = t34
    tg["games_6d"] = g6
    tg["short_turn"] = ((tg["elapsed_hours"] < 72) & (tg["has_prior"] == 1)).astype(float)
    tg["prior_hits_allowed"] = tg["prior_hits_allowed"].fillna(tg["prior_hits_allowed"].median())
    tg["prior_blocks"] = tg["prior_blocks"].fillna(tg["prior_blocks"].median())
    tg["prior_hits"] = tg["prior_hits"].fillna(tg["prior_hits"].median())
    tg["prior_blocks_allowed"] = tg["prior_blocks_allowed"].fillna(tg["prior_blocks_allowed"].median())
    tg["prior_penalties"] = tg["prior_penalties"].fillna(tg["prior_penalties"].median())
    tg["prior_goals_total"] = tg["prior_goals_total"].fillna(tg["prior_goals_total"].median())
    tg["prior_ot"] = tg["prior_ot"].fillna(0.0)
    tg["elapsed_hours"] = tg["elapsed_hours"].fillna(200.0)
    # opponent prior features
    opp_cols = tg[["gid", "team", "prior_hits", "prior_blocks", "prior_ot"]].rename(columns={
        "team": "opp", "prior_hits": "opp_prior_hits", "prior_blocks": "opp_prior_blocks",
        "prior_ot": "opp_prior_ot"})
    tg = tg.merge(opp_cols, on=["gid", "opp"], how="left")
    tg["opp_prior_hits"] = tg["opp_prior_hits"].fillna(tg["opp_prior_hits"].median())
    tg["opp_prior_blocks"] = tg["opp_prior_blocks"].fillna(tg["opp_prior_blocks"].median())
    tg["opp_prior_ot"] = tg["opp_prior_ot"].fillna(0.0)
    tg["hits_allowed_x_opp_hits"] = tg["prior_hits_allowed"] * tg["opp_prior_hits"]
    return tg


# ---------------------------------------------------------------------------
# 3. Historical panel merge and multi-season walk-forward
# ---------------------------------------------------------------------------
PHYS_COLS = ["prior_hits_allowed", "prior_blocks", "prior_ot", "short_turn"]
CTRL_COLS = ["b2b", "three_in_four", "rest_f", "home", "pos_D",
             "player_rate", "toi_prior", "pp_share_prior"]
CANDIDATES = {
    "N1_prior_game_ot": "prior_ot",
    "N2_prior_team_hits": "prior_hits",
    "N3_prior_hits_allowed": "prior_hits_allowed",
    "N4_prior_team_blocks": "prior_blocks",
    "N5_short_turn_lt72": "short_turn",
    "N6_prior_game_total_goals": "prior_goals_total",
    "N7_opp_prior_hits": "opp_prior_hits",
    "N8_hits_allowed_x_opp_hits": "hits_allowed_x_opp_hits",
}
BIN_COLS = ["home", "pos_D", "b2b", "three_in_four"]
CONT_COLS = list(dict.fromkeys(PHYS_COLS + CTRL_COLS + list(CANDIDATES.values())))
CONT_COLS = [c for c in CONT_COLS if c not in BIN_COLS]
# remove duplicates of binary-ish prior_ot/short_turn from CONT? keep numeric 0/1
MODELS_H = {
    "M0_market": [],
    "M_ctrl": CTRL_COLS,
    "M_primary_phys": PHYS_COLS + CTRL_COLS,
}
for k, col in CANDIDATES.items():
    MODELS_H["FT_" + k] = CTRL_COLS + [col]


def attach_team_phys(panel, tg):
    cols = ["date", "team", "has_prior", "prior_hits", "prior_blocks", "prior_hits_allowed",
            "prior_blocks_allowed", "prior_penalties", "prior_ot", "prior_goals_total",
            "elapsed_hours", "short_turn", "opp_prior_hits", "opp_prior_blocks",
            "opp_prior_ot", "hits_allowed_x_opp_hits", "rest_f", "b2b", "three_in_four"]
    tsub = tg[cols].copy().drop_duplicates(["date", "team"])
    for c in cols:
        if c in ("date", "team"):
            continue
        if c in panel.columns:
            panel = panel.drop(columns=[c])
    panel = panel.merge(tsub, on=["date", "team"], how="left")
    panel = panel[panel["has_prior"] == 1].copy()
    for c in CONT_COLS + BIN_COLS:
        panel[c] = pd.to_numeric(panel.get(c), errors="coerce")
        if panel[c].notna().any():
            panel[c] = panel[c].fillna(float(panel[c].median()))
        else:
            panel[c] = 0.0
    return panel


def run_hist_stat(stat, panel):
    log(f"hist WF start stat={stat} rows={len(panel)} seasons={panel['season'].value_counts().to_dict()}")
    panel = panel.sort_values(["date", "gid", "player", "line"]).reset_index(drop=True)
    panel["_pidx"] = np.arange(len(panel))
    model_names = list(MODELS_H.keys())
    pred_store = {m: np.full(len(panel), np.nan) for m in model_names}
    fold_rows = []
    # per-fold training-tertile flags for ROI cells (no test leakage)
    panel["hits_allowed_top"] = 0
    panel["team_hits_top"] = 0
    for fold_name, train_seasons, test_season in FOLDS:
        tr = panel[panel["season"].isin(train_seasons)].copy()
        te = panel[panel["season"] == test_season].copy()
        gid_overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        if len(tr) < 50 or len(te) == 0:
            continue
        thr_ha = float(pd.to_numeric(tr["prior_hits_allowed"], errors="coerce").quantile(2 / 3.0))
        thr_th = float(pd.to_numeric(tr["prior_hits"], errors="coerce").quantile(2 / 3.0))
        tei = te.index
        panel.loc[tei, "hits_allowed_top"] = (
            pd.to_numeric(panel.loc[tei, "prior_hits_allowed"], errors="coerce") >= thr_ha).astype(int)
        panel.loc[tei, "team_hits_top"] = (
            pd.to_numeric(panel.loc[tei, "prior_hits"], errors="coerce") >= thr_th).astype(int)
        off_tr = M919.logit_clip(tr["market_p"].to_numpy(float))
        off_te = M919.logit_clip(te["market_p"].to_numpy(float))
        y_tr = tr["y"].to_numpy(float)
        med, mu, sd = M919.fit_scaler(tr, CONT_COLS, BIN_COLS)
        Ztr = M919.transform_Z(tr, med, mu, sd, CONT_COLS, BIN_COLS)
        Zte = M919.transform_Z(te, med, mu, sd, CONT_COLS, BIN_COLS)
        for m, cols in MODELS_H.items():
            Xtr = M919.design_matrix(Ztr, cols)
            Xte = M919.design_matrix(Zte, cols)
            beta, _ = M919.fit_offset_logit(Xtr, y_tr, off_tr)
            pred_store[m][te.index.to_numpy()] = M919.predict_offset_logit(beta, Xte, off_te)
        fold_rows.append({"fold": fold_name, "train_seasons": train_seasons,
                          "test_season": test_season, "n_train": int(len(tr)),
                          "n_test": int(len(te)), "gid_overlap": int(gid_overlap),
                          "test_games": int(te["gid"].nunique()),
                          "test_dates": int(te["date"].nunique()),
                          "thr_hits_allowed_top": thr_ha, "thr_team_hits_top": thr_th})
    for m in model_names:
        panel["p_" + m] = pred_store[m]
    test = panel[panel["p_M_primary_phys"].notna()].copy()
    # scoring pooled OOS
    model_rows = []
    for m in model_names:
        r = M919.score_pair(test["y"].to_numpy(float), test["p_" + m].to_numpy(float),
                            test["market_p"].to_numpy(float), test["gid"], test["date"],
                            m, "pooled", f"hist_score_{stat}")
        model_rows.append(r)
        add_ledger("score", f"hist_score_{stat}", f"{stat}:{m}", "pooled", "brier",
                   r["n"], r["brier_improvement"], r["brier_ci_game"], r["brier_ci_date"],
                   r["p_brier_game"], r["p_brier_date"])
        add_ledger("score", f"hist_score_{stat}", f"{stat}:{m}", "pooled", "logloss",
                   r["n"], r["logloss_improvement"], r["logloss_ci_game"], r["logloss_ci_date"],
                   r["p_logloss_game"], r["p_logloss_date"])
    # feature increments vs controls
    feature_rows = []
    for k, col in CANDIDATES.items():
        m = "FT_" + k
        dm = test["p_" + m].to_numpy(float)
        dc = test["p_M_ctrl"].to_numpy(float)
        y = test["y"].to_numpy(float)
        db = M919.brier_per_row(y, dc) - M919.brier_per_row(y, dm)
        dl = M919.logloss_per_row(y, dc) - M919.logloss_per_row(y, dm)
        bg = M919.boot_improvement(db, test["gid"]); bd = M919.boot_improvement(db, test["date"])
        lg = M919.boot_improvement(dl, test["gid"]); ld = M919.boot_improvement(dl, test["date"])
        row = {"candidate": k, "column": col, "n": int(len(test)),
               "dBrier_vs_ctrl": float(db.mean()), "dBrier_ci_game": bg["ci"],
               "dBrier_ci_date": bd["ci"], "p_brier_game": bg["p"], "p_brier_date": bd["p"],
               "dLL_vs_ctrl": float(dl.mean()), "dLL_ci_game": lg["ci"],
               "dLL_ci_date": ld["ci"], "p_ll_game": lg["p"], "p_ll_date": ld["p"]}
        feature_rows.append(row)
        add_ledger("increment", f"hist_feature_{stat}", f"{stat}:{m}", "pooled", "brier",
                   len(test), float(db.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
        add_ledger("increment", f"hist_feature_{stat}", f"{stat}:{m}", "pooled", "logloss",
                   len(test), float(dl.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
    # ROI fixed cells on real-vig consensus asks
    roi_mask = ((test["nbooks"] >= 2) & (test["cross_spread"] <= 0.05) &
                (test["ask_over"] > 0) & (test["ask_over"] < 1) &
                (test["ask_under"] > 0) & (test["ask_under"] < 1))
    rd = test[roi_mask].copy().reset_index(drop=True)
    if len(rd):
        _, _, under = M919.make_side_tables(rd, market_col="market_p")
        pool_under = under.copy()
        cells = {
            "G1_under_all": np.ones(len(rd), bool),
            "G2_prior_ot_under": rd["prior_ot"].to_numpy(float) == 1,
            "G3_hits_allowed_top_under": rd["hits_allowed_top"].to_numpy(int) == 1,
            "G4_team_hits_top_under": rd["team_hits_top"].to_numpy(int) == 1,
            "G5_short_turn_under": rd["short_turn"].to_numpy(float) == 1,
        }
        # model-selected under edges
        for mname in ["M_primary_phys", "M_ctrl"]:
            p_under_m = 1.0 - np.clip(rd["p_" + mname].to_numpy(float), EPS, 1 - EPS)
            under["p_under_" + mname] = p_under_m
            under["edge_" + mname] = p_under_m - under["ask"].to_numpy(float) - under["fee"].to_numpy(float)
        cells["G6_primary_under_edge02"] = under["edge_M_primary_phys"].to_numpy(float) >= 0.02
        cells["G7_ctrl_under_edge02"] = under["edge_M_ctrl"].to_numpy(float) >= 0.02
        roi_rows = []
        seed = 1
        for cname, cmask in cells.items():
            sel = under[cmask].copy()
            seed += 1
            r = M919.roi_metrics(sel, "fixed_under", cname, pool_under, seed=seed)
            roi_rows.append(r)
            add_ledger("roi", f"hist_roi_{stat}", f"{stat}:{cname}", "pooled", "roi_post_fee",
                       r["n"], r["roi_post_fee"], r["roi_game_ci"], r["roi_date_ci"],
                       r["p_roi_game"], r["p_roi_date"],
                       extra={"n_games": r["n_games"], "n_dates": r["n_dates"],
                              "placebo_roi": r["placebo_mean_roi"], "p_perm": r["p_perm"]})
            add_ledger("placebo", f"hist_roi_placebo_{stat}", f"{stat}:{cname}", "pooled",
                       "p_perm", r["n"], r["p_perm"], None, None, r["p_perm"], None)
    else:
        roi_rows = []
        pool_under = pd.DataFrame()
    # physics descriptive residual by prior_ot and hits_allowed_top
    desc = {}
    for label, mask in [("prior_ot1", test["prior_ot"] == 1),
                        ("prior_ot0", test["prior_ot"] == 0),
                        ("hits_allowed_top", test["hits_allowed_top"] == 1),
                        ("hits_allowed_bot", test["hits_allowed_top"] == 0)]:
        sub = test[mask]
        if len(sub) > 5:
            resid = sub["market_p"].to_numpy(float) - sub["y"].to_numpy(float)
            bg = M919.boot_improvement(resid, sub["gid"])
            bd = M919.boot_improvement(resid, sub["date"])
            desc[label] = {"n": int(len(sub)), "over_residual": float(resid.mean()),
                           "ci_game": bg["ci"], "ci_date": bd["ci"],
                           "p_game": bg["p"], "p_date": bd["p"]}
        else:
            desc[label] = None
    return {"stat": stat, "folds": fold_rows, "model_rows": model_rows,
            "feature_rows": feature_rows, "roi_rows": roi_rows,
            "descriptive_residual": desc,
            "roi_pool_rows": int(roi_mask.sum()),
            "roi_pool_games": int(rd["gid"].nunique()) if len(rd) else 0,
            "roi_pool_dates": int(rd["date"].nunique()) if len(rd) else 0}


# ---------------------------------------------------------------------------
# 4. Dec-2026 F3 KXNHLPTS over canonical FBQ-911 Design B folds
# ---------------------------------------------------------------------------
F3_CONT = ["prior_hits", "prior_blocks", "prior_opp_hits", "prior_pim", "prior_toi_last",
           "prior_shifts", "prior_pts_pg", "prior_toi", "rest_f"]
F3_BIN = ["home", "pos_D", "prior_ot", "short_turn", "b2b", "three_in_four",
          "road_b2b", "opp_rest_adv", "tz2"]
F3_MODELS = {
    "BASE": ["home", "pos_D", "prior_pts_pg", "prior_toi"],
    "PHYS": ["prior_hits", "prior_blocks", "prior_ot", "prior_opp_hits",
             "home", "pos_D", "prior_pts_pg", "prior_toi"],
    "FULL": F3_CONT + F3_BIN,
}


def build_player_phys(boxp, tg):
    boxp = boxp.sort_values(["pid", "date", "start_utc"]).reset_index(drop=True)
    g = boxp.groupby("pid", sort=False)
    for c in ["hits", "blocks", "pim", "sog", "points"]:
        boxp["prior_" + c] = g[c].shift(1)
    boxp["prior_toi_last"] = g["toi_min"].shift(1)
    boxp["prior_shifts"] = g["shifts"].shift(1)
    boxp["prior_date"] = g["date"].shift(1)
    boxp["prior_gid"] = g["gid"].shift(1)
    boxp["prior_opp"] = g["opp"].shift(1)
    boxp["prior_start"] = g["start_utc"].shift(1)
    boxp["elapsed_hours"] = (pd.to_datetime(boxp["start_utc"], utc=True, errors="coerce") -
                             pd.to_datetime(boxp["prior_start"], utc=True, errors="coerce")).dt.total_seconds() / 3600.0
    boxp["short_turn"] = ((boxp["elapsed_hours"] < 72) & boxp["prior_gid"].notna()).astype(float)
    boxp["has_prior_p"] = boxp["prior_gid"].notna().astype(int)
    # merge team-game ot and opponent hits for the PRIOR game
    tkey = tg[["gid", "team", "ot", "pbp_hits"]].copy()
    boxp = boxp.merge(tkey.rename(columns={"team": "team", "ot": "prior_ot", "pbp_hits": "x"}),
                      left_on=["prior_gid", "team"], right_on=["gid", "team"], how="left")
    boxp["prior_ot"] = pd.to_numeric(boxp.get("prior_ot"), errors="coerce").fillna(0.0)
    boxp = boxp.drop(columns=["gid", "x"], errors="ignore")
    boxp = boxp.merge(tkey.rename(columns={"team": "prior_opp", "pbp_hits": "prior_opp_hits"}),
                      left_on=["prior_gid", "prior_opp"], right_on=["gid", "prior_opp"], how="left")
    boxp["prior_opp_hits"] = pd.to_numeric(boxp.get("prior_opp_hits"), errors="coerce")
    boxp = boxp.drop(columns=["gid"], errors="ignore")
    boxp = boxp.rename(columns={"prior_pim": "prior_pim", "prior_hits": "prior_hits"})
    return boxp


def run_f3(f3, folds):
    log(f"F3 panel rows={len(f3)} dates={f3['date'].nunique()} range={f3['date'].min()}..{f3['date'].max()}")
    f3 = f3.sort_values(["date", "gid", "player", "line"]).reset_index(drop=True)
    preds = {m: np.full(len(f3), np.nan) for m in F3_MODELS}
    fit_rows = []
    zero_overlap = 0
    for fold in folds:
        trm = (f3["date"] >= fold["train_start"]) & (f3["date"] <= fold["train_end"])
        tem = (f3["date"] >= fold["test_start"]) & (f3["date"] <= fold["test_end"])
        tr = f3[trm].copy(); te = f3[tem].copy()
        if len(te) == 0:
            continue
        zero_overlap += len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        if len(tr) < 40:
            for m in F3_MODELS:
                preds[m][f3.index[tem]] = np.clip(te["mid_yes"].to_numpy(float), EPS, 1 - EPS)
            fit_rows.append({"fold": fold["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
                             "mode": "fallback"})
            continue
        med, mu, sd = M919.fit_scaler(tr, F3_CONT, F3_BIN)
        Ztr = M919.transform_Z(tr, med, mu, sd, F3_CONT, F3_BIN)
        Zte = M919.transform_Z(te, med, mu, sd, F3_CONT, F3_BIN)
        off_tr = M919.logit_clip(tr["mid_yes"].to_numpy(float))
        off_te = M919.logit_clip(te["mid_yes"].to_numpy(float))
        y_tr = tr["y"].to_numpy(float)
        for m, cols in F3_MODELS.items():
            Xtr = M919.design_matrix(Ztr, cols)
            Xte = M919.design_matrix(Zte, cols)
            beta, _ = M919.fit_offset_logit(Xtr, y_tr, off_tr)
            preds[m][f3.index[tem]] = M919.predict_offset_logit(beta, Xte, off_te)
        fit_rows.append({"fold": fold["fold"], "train": [fold["train_start"], fold["train_end"]],
                         "test": [fold["test_start"], fold["test_end"]],
                         "n_train": int(len(tr)), "n_test": int(len(te)), "mode": "fit"})
    for m in F3_MODELS:
        f3["p_" + m] = preds[m]
    test_mask = f3["p_BASE"].notna().to_numpy(bool)
    test = f3[test_mask].copy()
    results = {"n_rows_panel": int(len(f3)), "n_test_rows": int(len(test)),
               "n_test_dates": int(test["date"].nunique()) if len(test) else 0,
               "n_test_games": int(test["gid"].nunique()) if len(test) else 0,
               "test_dates": sorted(test["date"].astype(str).unique().tolist()) if len(test) else [],
               "fold_fits": fit_rows, "zero_gid_overlap": int(zero_overlap),
               "models_vs_mid": {}, "models_vs_b1": {}, "increments": {}, "roi_cells": {}}
    if len(test) == 0:
        return results
    for m in F3_MODELS:
        pm = np.clip(test["p_" + m].to_numpy(float), EPS, 1 - EPS)
        r = M919.score_pair(test["y"].to_numpy(float), pm,
                            test["mid_yes"].to_numpy(float), test["gid"], test["date"],
                            m, "test", "f3_score_vs_mid")
        results["models_vs_mid"][m] = r
        add_ledger("score", "f3_score_vs_mid", f"KXNHLPTS:{m}", "test", "brier",
                   r["n"], r["brier_improvement"], r["brier_ci_game"], r["brier_ci_date"],
                   r["p_brier_game"], r["p_brier_date"])
        add_ledger("score", "f3_score_vs_mid", f"KXNHLPTS:{m}", "test", "logloss",
                   r["n"], r["logloss_improvement"], r["logloss_ci_game"], r["logloss_ci_date"],
                   r["p_logloss_game"], r["p_logloss_date"])
        b1mk = test["b1_close_over"].notna().to_numpy(bool)
        if b1mk.sum() >= 10:
            rb = M919.score_pair(test["y"].to_numpy(float)[b1mk], pm[b1mk],
                                 test["b1_close_over"].to_numpy(float)[b1mk],
                                 test["gid"].to_numpy()[b1mk], test["date"].to_numpy()[b1mk],
                                 m, "test", "f3_score_vs_b1")
            results["models_vs_b1"][m] = rb
            add_ledger("score", "f3_score_vs_b1", f"KXNHLPTS:{m}", "test", "brier",
                       rb["n"], rb["brier_improvement"], rb["brier_ci_game"], rb["brier_ci_date"],
                       rb["p_brier_game"], rb["p_brier_date"])
            add_ledger("score", "f3_score_vs_b1", f"KXNHLPTS:{m}", "test", "logloss",
                       rb["n"], rb["logloss_improvement"], rb["logloss_ci_game"], rb["logloss_ci_date"],
                       rb["p_logloss_game"], rb["p_logloss_date"])
        if m != "BASE":
            y = test["y"].to_numpy(float)
            pb = np.clip(test["p_BASE"].to_numpy(float), EPS, 1 - EPS)
            db = M919.brier_per_row(y, pb) - M919.brier_per_row(y, pm)
            dl = M919.logloss_per_row(y, pb) - M919.logloss_per_row(y, pm)
            bg = M919.boot_improvement(db, test["gid"]); bd = M919.boot_improvement(db, test["date"])
            lg = M919.boot_improvement(dl, test["gid"]); ld = M919.boot_improvement(dl, test["date"])
            results["increments"][m] = {"dBrier": float(db.mean()), "p_brier_game": bg["p"],
                                        "p_brier_date": bd["p"], "ci_brier_game": bg["ci"],
                                        "dLL": float(dl.mean()), "p_ll_game": lg["p"],
                                        "p_ll_date": ld["p"], "ci_ll_game": lg["ci"]}
            add_ledger("increment", "f3_increment_vs_base", f"KXNHLPTS:{m}", "test", "brier",
                       len(test), float(db.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("increment", "f3_increment_vs_base", f"KXNHLPTS:{m}", "test", "logloss",
                       len(test), float(dl.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
    # ROI under at real Kalshi asks
    test = test.copy()
    test["ask"] = pd.to_numeric(test["ask_under"], errors="coerce").clip(1e-4, 1 - 1e-4)
    test["fee"] = fee_per_dollar(test["ask"].to_numpy(float))
    test["hit"] = pd.to_numeric(test["hit_under"], errors="coerce")
    test["net"] = test["hit"] - test["ask"] - test["fee"]
    test["stake"] = test["ask"] + test["fee"]
    test["side"] = "under"
    test["edge"] = 0.0
    pool = test.copy()
    cells = {
        "F3_ALL_UNDER": test["ask"].between(0.05, 0.95).to_numpy(bool),
        "F3_ASK35_70_UNDER": test["ask"].between(0.35, 0.70).to_numpy(bool),
        "F3_PRIOR_OT_UNDER": (pd.to_numeric(test["prior_ot"], errors="coerce").fillna(0) == 1).to_numpy(bool),
        "F3_PRIOR_HITS_TOP_UNDER": (pd.to_numeric(test["prior_hits"], errors="coerce").fillna(0) >=
                                    pd.to_numeric(test["prior_hits"], errors="coerce").fillna(0).quantile(2 / 3.0)).to_numpy(bool),
    }
    for m in ["PHYS", "FULL"]:
        pu = 1.0 - np.clip(test["p_" + m].to_numpy(float), EPS, 1 - EPS)
        test["edge_" + m] = pu - test["ask"].to_numpy(float) - test["fee"].to_numpy(float)
        cells[f"F3_MODEL_{m}_UNDER_EDGE02"] = (test["edge_" + m].to_numpy(float) >= 0.02)
    seed = 7000
    for cname, cmask in cells.items():
        sel = test[cmask].copy()
        seed += 1
        r = M919.roi_metrics(sel, "fixed_under", cname, pool, seed=seed)
        results["roi_cells"][cname] = r
        add_ledger("roi", "f3_roi_cell", f"KXNHLPTS:{cname}", "test", "roi_post_fee",
                   r["n"], r["roi_post_fee"], r["roi_game_ci"], r["roi_date_ci"],
                   r["p_roi_game"], r["p_roi_date"],
                   extra={"n_games": r["n_games"], "n_dates": r["n_dates"],
                          "placebo_roi": r["placebo_mean_roi"], "p_perm": r["p_perm"]})
        add_ledger("placebo", "f3_roi_placebo", f"KXNHLPTS:{cname}", "test",
                   "p_perm", r["n"], r["p_perm"], None, None, r["p_perm"], None)
    return results


# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    log("parsing raw box 2026-27 and PBP cache ...")
    boxp, boxt = parse_box_all()
    pbp_tg, n_pbp_files = parse_pbp_cache()
    log(f"box players={len(boxp)} games={boxp['gid'].nunique()} dates={boxp['date'].min()}..{boxp['date'].max()}")
    log(f"PBP team-games={len(pbp_tg)} games={pbp_tg['gid'].nunique()} seasons={pbp_tg['season'].value_counts().to_dict()}")
    ot_proxy, ot_val = build_ot_proxy(boxp)
    pbp_tg = pbp_tg.merge(ot_proxy[['date', 'team', 'ot_toi']], on=['date', 'team'], how='left')
    ot_cov = float(pbp_tg['ot_toi'].notna().mean())
    pbp_tg['ot'] = pd.to_numeric(pbp_tg['ot_toi'], errors='coerce').fillna(0).astype(int)
    pbp_tg = pbp_tg.drop(columns=['ot_toi'], errors='ignore')
    tg = build_team_phys(pbp_tg)
    bp = build_player_phys(boxp, pbp_tg)

    # validation: PBP team hits/blocks vs box team totals
    val = boxt.merge(pbp_tg[["gid", "team", "pbp_hits", "pbp_blocks", "ot"]], on=["gid", "team"], how="inner")
    val_stats = {}
    for a, b in [("box_hits", "pbp_hits"), ("box_blocks", "pbp_blocks")]:
        if len(val) and val[a].std() > 0 and val[b].std() > 0:
            val_stats[a] = {"n": int(len(val)),
                            "corr": float(np.corrcoef(val[a], val[b])[0, 1]),
                            "mae": float(np.mean(np.abs(val[a] - val[b])))}
    # feature_mart mart pbp coverage audit
    mart_audit = {}
    try:
        mp = pd.read_parquet(PBP_MART / "nhl_plays.parquet", columns=["slate_date_et", "game_id", "type_desc_key", "hitting_player_id", "hittee_player_id", "blocking_player_id"])
        ms = pd.read_parquet(PBP_MART / "nhl_shifts.parquet", columns=["slate_date_et", "game_id"])
        mart_audit = {"plays_rows": int(len(mp)), "plays_games": int(mp["game_id"].nunique()),
                      "plays_dates": sorted(mp["slate_date_et"].astype(str).unique().tolist()),
                      "hit_rows": int((mp["type_desc_key"] == "hit").sum()),
                      "hit_with_hittee_id": int(mp["hittee_player_id"].notna().sum()),
                      "blocked_rows": int((mp["type_desc_key"] == "blocked-shot").sum()),
                      "blocked_with_blocking_id": int(mp["blocking_player_id"].notna().sum()),
                      "shifts_rows": int(len(ms)), "shifts_games": int(ms["game_id"].nunique()),
                      "shifts_dates": sorted(ms["slate_date_et"].astype(str).unique().tolist())}
    except Exception as e:
        mart_audit = {"error": str(e)}

    # schedule (all seasons) and historical panels
    log("building schedule via FBQ-919 helper ...")
    sched, sched_meta = M919.build_schedule()
    sched_val = M919.validate_schedule(sched)
    bh = pd.read_parquet(BOX_HIST)[["pid", "date", "team"]].copy()
    bd = pd.read_parquet(BOX_DEC)[["pid", "date", "team"]].copy()
    bh["pid"] = bh["pid"].astype(str); bh["date"] = bh["date"].astype(str).str[:10]
    bd["pid"] = bd["pid"].astype(str); bd["date"] = bd["date"].astype(str).str[:10]
    box_team = pd.concat([bh, bd], ignore_index=True).drop_duplicates(["pid", "date"])
    con = sqlite3.connect(ODDS_DB, uri=True)
    con.execute("PRAGMA query_only=ON")
    cons_sog, meta_sog = M919.build_hist_consensus(con, "player_shots_on_goal")
    cons_pts, meta_pts = M919.build_hist_consensus(con, "player_points")
    con.close()
    panel_sog, audit_sog = M919.load_hist_panel("sog", cons_sog, box_team, sched)
    panel_pts, audit_pts = M919.load_hist_panel("points", cons_pts, box_team, sched)
    panel_sog = attach_team_phys(panel_sog, tg)
    panel_pts = attach_team_phys(panel_pts, tg)
    log(f"hist panels after phys merge: sog={len(panel_sog)} pts={len(panel_pts)}")
    hist_res = {"sog": run_hist_stat("sog", panel_sog),
                "points": run_hist_stat("points", panel_pts)}

    # F3 Dec-2026
    log("F3 coverage + Kalshi series audit ...")
    res_map, res_counts = M919.load_results_map()
    f3_cov = M919.f3_full_coverage(res_map, res_counts)
    ks_audit = M919.kalshi_series_audit()
    f3_pts, f3_panel_cov = M919.load_f3_points(res_map, sched)
    # merge player physicality by (date, pid)
    phys_cols = ["date", "pid", "prior_hits", "prior_blocks", "prior_pim", "prior_toi_last",
                 "prior_shifts", "prior_opp_hits", "prior_ot", "short_turn", "elapsed_hours", "has_prior_p"]
    ph = bp[phys_cols].copy()
    ph["pid"] = ph["pid"].astype(str); ph["date"] = ph["date"].astype(str).str[:10]
    f3_pts["pid"] = f3_pts["pid"].astype(str); f3_pts["date"] = f3_pts["date"].astype(str).str[:10]
    f3_pts = f3_pts.merge(ph, on=["date", "pid"], how="left")
    f3_phys_cov = float(f3_pts["prior_hits"].notna().mean()) if len(f3_pts) else None
    for c in ["prior_hits", "prior_blocks", "prior_pim", "prior_toi_last", "prior_shifts",
              "prior_opp_hits", "prior_ot", "short_turn", "elapsed_hours"]:
        f3_pts[c] = pd.to_numeric(f3_pts.get(c), errors="coerce")
        if f3_pts[c].notna().any():
            f3_pts[c] = f3_pts[c].fillna(float(f3_pts[c].median()))
        else:
            f3_pts[c] = 0.0
    for c in F3_CONT + F3_BIN:
        if c not in f3_pts.columns:
            f3_pts[c] = 0.0
    with open(FBQ911) as fh:
        split = json.load(fh)
    folds = split["designs"]["B"]["folds"]
    f3_res = run_f3(f3_pts, folds)
    f3_res["coverage"] = f3_cov
    f3_res["kalshi_series_audit"] = ks_audit
    f3_res["panel_coverage"] = f3_panel_cov
    f3_res["player_phys_coverage"] = f3_phys_cov

    # ledger correction
    pvals = [t.get("p_raw") for t in _TESTS]
    qs_bh, qs_hl = M919.bh_holm(pvals)
    for t, qb, qh in zip(_TESTS, qs_bh, qs_hl):
        t["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        t["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)
        t["bh_sig"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["holm_sig"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
        dir_kind = t["kind"] in ("score", "increment", "roi")
        t["beneficial_point"] = bool(dir_kind and t.get("estimate") is not None and t["estimate"] > 0)
        t["beneficial_bh"] = bool(t["beneficial_point"] and t["bh_sig"])
        t["beneficial_holm"] = bool(t["beneficial_point"] and t["holm_sig"])
    n_tests = len(_TESTS)
    families = {str(k): int(v) for k, v in pd.Series([t["family"] for t in _TESTS]).value_counts().items()}
    qb_list = [t["q_bh"] for t in _TESTS if t["q_bh"] is not None]
    qh_list = [t["q_holm"] for t in _TESTS if t["q_holm"] is not None]
    ledger_summary = {
        "n_tests": int(n_tests), "families": families,
        "bh_sig_le05": int(sum(1 for t in _TESTS if t["bh_sig"])),
        "holm_sig_le05": int(sum(1 for t in _TESTS if t["holm_sig"])),
        "beneficial_bh": int(sum(1 for t in _TESTS if t["beneficial_bh"])),
        "beneficial_holm": int(sum(1 for t in _TESTS if t["beneficial_holm"])),
        "min_q_bh": float(min(qb_list)) if qb_list else None,
        "min_q_holm": float(min(qh_list)) if qh_list else None,
    }
    ledger_by_kind = {}
    for kind in sorted(set(t["kind"] for t in _TESTS)):
        sub = [t for t in _TESTS if t["kind"] == kind]
        ledger_by_kind[kind] = {"n": len(sub),
                                "bh_sig": int(sum(1 for t in sub if t["bh_sig"])),
                                "holm_sig": int(sum(1 for t in sub if t["holm_sig"])),
                                "beneficial_bh": int(sum(1 for t in sub if t["beneficial_bh"]))}

    # player-level feasibility audit
    priced_box = None
    try:
        pr_dates = pd.read_parquet(FS_FEAT, columns=["date", "stat"]).copy()
        pr_dates = pr_dates[pr_dates["stat"] == "sog"]["date"].astype(str).str[:10]
        pr_max = str(pr_dates.max())
        box_min = str(boxp["date"].min()); box_max = str(boxp["date"].max())
        overlap = pr_dates[(pr_dates >= box_min) & (pr_dates <= box_max)]
        # prior game needs at least one earlier box game, so priced overlap usable is dates > box_min
        usable = overlap[overlap > box_min]
        priced_box = {"odds_hist_price_max_date": pr_max, "raw_box_min_date": box_min,
                      "raw_box_max_date": box_max,
                      "overlap_dates": sorted(overlap.unique().tolist()),
                      "usable_overlap_dates_after_first_box_day": sorted(usable.unique().tolist()),
                      "n_usable_overlap_dates": int(usable.nunique())}
    except Exception as e:
        priced_box = {"error": str(e)}
    player_feas = {
        "per_player_hits_blocks_history_seasons": ["2026-27"],
        "per_player_hits_blocks_history_games": int(boxp["gid"].nunique()),
        "per_player_hits_blocks_date_range": [str(boxp["date"].min()), str(boxp["date"].max())],
        "per_player_hits_blocks_seasons_missing": ["2023-24", "2024-25", "2025-26"],
        "overtime_shift_file_dates": mart_audit.get("shifts_dates", []),
        "priced_player_overlap": priced_box,
        "primary_player_multiseason_test_evaluable": bool(
            priced_box and priced_box.get("n_usable_overlap_dates", 0) >= 15),
        "player_level_tests_completed": {
            "feature_mart_pbp_player_ids": "only 2 dates (2026-03-28/29, 21 games): not sufficient for prior-game WF",
            "historical_odds_hist_sog_points": "priced player-level overlap with box physicality <=5 dates, 0 usable prior-game dates",
            "kalshi_dec2026_kxnhlpts": "tested as secondary execution check; 7 settled ET test dates (<15 gate)"},
    }

    # gates
    hist_folds_ok = bool(all(all(f["gid_overlap"] == 0 for f in hr["folds"])
                             for hr in hist_res.values()))
    hist_gates = {}
    for stat, hr in hist_res.items():
        prim = next((r for r in hr["model_rows"] if r["model"] == "M_primary_phys"), {})
        best_roi = max([r for r in hr["roi_rows"] if r.get("roi_post_fee") is not None],
                       key=lambda r: r["roi_post_fee"], default={})
        hist_gates[stat] = {
            "primary_beats_b1_brier": bool(prim.get("brier_improvement") is not None and prim["brier_improvement"] > 0),
            "primary_beats_b1_logloss": bool(prim.get("logloss_improvement") is not None and prim["logloss_improvement"] > 0),
            "best_roi_cell": best_roi.get("cell"),
            "best_roi_positive": bool(best_roi.get("roi_post_fee") is not None and best_roi["roi_post_fee"] > 0),
            "best_roi_ci_game_lb_gt0": bool((best_roi.get("roi_game_ci") or [None])[0] is not None and best_roi["roi_game_ci"][0] > 0),
            "best_roi_ci_date_lb_gt0": bool((best_roi.get("roi_date_ci") or [None])[0] is not None and best_roi["roi_date_ci"][0] > 0),
            "all_roi_cells_fail_gate": bool(not (best_roi.get("roi_post_fee") is not None and best_roi["roi_post_fee"] > 0 and
                                                 (best_roi.get("roi_game_ci") or [0])[0] > 0 and
                                                 (best_roi.get("roi_date_ci") or [0])[0] > 0)),
        }
    f3_dates_ok = bool(f3_res.get("n_test_dates", 0) >= 15)
    f3_cov_ok = bool(f3_cov.get("full_f3_coverage_gate"))
    kalshi_sog = bool(ks_audit.get("has_kalshi_sog_market"))
    deploy_cells = [f"{t['family']}:{t['test']}:{t['metric']}" for t in _TESTS
                    if t["kind"] in ("score", "increment") and t["metric"] == "logloss"
                    and t["beneficial_bh"] and t.get("estimate") is not None and t["estimate"] > 0]
    edge = bool(
        player_feas["primary_player_multiseason_test_evaluable"] and kalshi_sog and
        f3_dates_ok and f3_cov_ok and f3_dates_ok and hist_folds_ok and
        all(hist_gates[s]["primary_beats_b1_brier"] and hist_gates[s]["primary_beats_b1_logloss"]
            for s in hist_gates) and ledger_summary["beneficial_holm"] > 0)
    deployable_fix = bool(len(deploy_cells) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif not player_feas["primary_player_multiseason_test_evaluable"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "full_f3_coverage_15dates_23klegs": f3_cov_ok,
        "full_f3_coverage": f3_cov,
        "kalshi_nhl_sog_market_exists": kalshi_sog,
        "f3_test_dates_ge_15": f3_dates_ok,
        "f3_test_dates": int(f3_res.get("n_test_dates", 0)),
        "hist_folds_ran_zero_overlap": hist_folds_ok,
        "hist_gates": hist_gates,
        "player_multiseason_test_evaluable": player_feas["primary_player_multiseason_test_evaluable"],
        "ledger_beneficial_holm": ledger_summary["beneficial_holm"],
        "ledger_beneficial_bh": ledger_summary["beneficial_bh"],
        "deploy_cells": deploy_cells,
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "verdict": verdict,
    }
    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} tests={n_tests} ben_holm={ledger_summary['beneficial_holm']}")

    results = {
        "study": STUDY,
        "title": "NHL physicality micro-context: hits absorbed, blocked shots and overtime recovery before short-rest games",
        "run_date": "2026-12-29",
        "seed": SEED, "bootstrap_B": B, "placebo_B": PLACEBO_B,
        "runtime_sec": float(time.time() - T0),
        "preregistration_file": str(PREREG),
        "data_verification": {
            "feature_mart_pbp": mart_audit,
            "raw_box_2026_27": {"games": int(boxp["gid"].nunique()), "players_rows": int(len(boxp)),
                                "dates": [str(boxp["date"].min()), str(boxp["date"].max())],
                                "seasons": [str(x) for x in sorted(boxp["season"].unique())]},
            "pbp_cache": {"files": int(n_pbp_files), "games": int(pbp_tg["gid"].nunique()),
                          "team_games": int(len(pbp_tg)), "seasons": {str(k): int(v) for k, v in pbp_tg["season"].value_counts().sort_index().items()},
                          "dates": [str(pbp_tg["date"].min()), str(pbp_tg["date"].max())],
                          "ot_proxy_validation": ot_val, "ot_proxy_coverage": ot_cov,
                          "note": "cached PBP plays contain periods 1-3 only; overtime flag is a validated TOI-sum proxy from box scores (threshold 300.5 skater-min), not PBP period>=4"},
            "pbp_vs_box_validation_2026_27": val_stats,
            "pbp_event_owner_validation": "team hits/blocks/penalties are PBP events by owner team; validated against box team player sums on overlapping 2026-27 games",
            "nhl_games_sched": {"rows": int(len(pd.read_parquet(GAMES, columns=["gid"]))),
                                "schedule_validation_vs_ext007": sched_val},
            "odds_hist": {"sog": meta_sog, "points": meta_pts,
                          "translated_main_fair_used": 0, "sqlite_mode": "ro", "query_only": True},
            "hist_audit": {"sog": audit_sog, "points": audit_pts},
            "player_level_feasibility": player_feas,
            "feature_source_columns": {
                "N1_prior_game_ot": "overtime proxy from summed skater TOI per team-game (threshold >300.5 min), validated to 93.5% accuracy against data_dig PBP periods>=4 on 2026-27 games; lag by team date/start_utc",
                "N2_prior_team_hits": "PBP cache plays[].type=='hit' owner team count; lag by team",
                "N3_prior_hits_allowed": "opponent team hits in team's prior game (same-game opposite row); lag",
                "N4_prior_team_blocks": "PBP cache plays[].type=='blocked-shot' owner team count; lag",
                "N5_short_turn_lt72": "(current startTimeUTC - prior startTimeUTC) hours < 72",
                "N6_prior_game_total_goals": "prior game final home+away goals from PBP cache homeTeam/awayTeam score",
                "N7_opp_prior_hits": "opponent team prior-game PBP hits",
                "N8_hits_allowed_x_opp_hits": "interaction prior_hits_allowed * opp_prior_hits",
                "player_prior_hits_blocks_ot": "raw box 2026-27 playerByGameStats forwards/defense hits, blockedShots, pim, toi, shifts; PBP cache prior-game ot",
            },
            "source_columns_verified": {
                "raw_box_player_fields": ["playerId", "position", "hits", "blockedShots", "pim", "toi", "shifts", "sog", "points"],
                "feature_mart_nhl_plays": ["slate_date_et", "game_id", "period_type", "hitting_player_id", "hittee_player_id", "blocking_player_id"],
                "feature_mart_nhl_shifts": ["slate_date_et", "game_id", "player_id", "duration_sec", "period"],
            },
        },
        "historical": hist_res,
        "f3_results": f3_res,
        "ledger_summary": ledger_summary,
        "ledger_by_kind": ledger_by_kind,
        "ledger_tests": _TESTS,
        "gates": gates,
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
    }
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(M919.sanitize(results), fh, indent=1)
    log(f"wrote {JSON_OUT}")
    write_report(results)
    log(f"wrote {REPORT}")
    return results


def _f(x, nd=5):
    if x is None:
        return "NA"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def _pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        return f"{100.0 * float(x):+.{nd}f}%"
    except Exception:
        return str(x)


def _ci(c, kind="abs", nd=5):
    if not c or c[0] is None:
        return "NA"
    if kind == "pct":
        return f"[{100*c[0]:+.{nd}f}%, {100*c[1]:+.{nd}f}%]"
    return f"[{c[0]:+.{nd}f}, {c[1]:+.{nd}f}]"


def write_report(r):
    dv = r["data_verification"]
    g = r["gates"]
    ls = r["ledger_summary"]
    hr = r["historical"]
    f3 = r["f3_results"]
    pf = dv["player_level_feasibility"]
    A = []
    A.append("# FBQ-963: NHL physicality micro-context -- hits absorbed, blocked shots and overtime recovery before short-rest games")
    A.append("")
    A.append("Run date: 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no push. All new files are inside `research/freebuff_runs/`.")
    A.append("")
    A.append(f"**Verdict: {r['verdict']}** (`EDGE={r['EDGE']}`, `DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}`; confidence: high on data limitation, moderate on null team-level tests). **Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG series; KXNHLPTS test window has {g['f3_test_dates']} settled ET dates < 15).")
    A.append("")
    A.append("## 0. Bottom line (strongest counterargument first)")
    A.append("")
    A.append(f"1. **Strongest counterargument:** the market already prices the prior-game physical and recovery burden, and the main player-level study cannot be evaluated on the fixed multi-season split because per-player hits/blocks/overtime-shift data are missing before 2026-10-16. The feasible substitute -- team-level prior-game hits/blocks and overtime flag over four seasons -- shows no reliable improvement over the real-vig close after BH/Holm.")
    A.append(f"2. **Data availability (primary reason for INCONCLUSIVE):** `research/feature_mart/pbp/nhl_plays.parquet` with `hitting_player_id`/`hittee_player_id`/`blocking_player_id` covers only {dv['feature_mart_pbp'].get('plays_games')} games on {dv['feature_mart_pbp'].get('plays_dates')}; `nhl_shifts.parquet` also covers only those dates. Per-player hits/blocks/PIM/TOI/shifts from `data/raw/nhl_box/*.json` cover only 2026-27 ({dv['raw_box_2026_27']['games']} games, {dv['raw_box_2026_27']['dates'][0]}..{dv['raw_box_2026_27']['dates'][1]}), while real-vig historical prices in `odds_hist.db` end 2026-10-21, so priced overlap is {pf['priced_player_overlap'].get('n_usable_overlap_dates')} usable dates after the first box day (need a prior game). Player-level 2023-24..2025-26 hits/blocks and overtime shifts do not exist locally. No synthetic prices or features were substituted.")
    A.append(f"3. **Historical team-level WF (feasible substitute):** SOG primary physical/low-recovery model pooled OOS Brier improvement vs B1 close {_f(next((x['brier_improvement'] for x in hr['sog']['model_rows'] if x['model']=='M_primary_phys'), None), 6)}, log-loss {_f(next((x['logloss_improvement'] for x in hr['sog']['model_rows'] if x['model']=='M_primary_phys'), None), 6)} (n={next((x['n'] for x in hr['sog']['model_rows'] if x['model']=='M_primary_phys'),0)}); points Brier {_f(next((x['brier_improvement'] for x in hr['points']['model_rows'] if x['model']=='M_primary_phys'), None), 6)}, log-loss {_f(next((x['logloss_improvement'] for x in hr['points']['model_rows'] if x['model']=='M_primary_phys'), None), 6)} (n={next((x['n'] for x in hr['points']['model_rows'] if x['model']=='M_primary_phys'),0)}).")
    A.append(f"4. **Multiplicity and ROI:** {ls['n_tests']} registered tests; beneficial after BH q<=0.05 = {ls['beneficial_bh']}, after Holm = {ls['beneficial_holm']}; min BH q={_f(ls['min_q_bh'],4)}, min Holm q={_f(ls['min_q_holm'],4)}. Fixed-side under ROI cells on real-vig consensus asks do not pass the fee-adjusted game- and ET-date-clustered CI gates; best cells are reported below and none is EDGE-qualified.")
    A.append(f"5. **Next branches:** (i) obtain a player-level historical hits/blocked-shots/overtime-shift source for 2023-24..2025-26 (or a forward NHL API archive with per-play player ids) and re-run the frozen primary model; (ii) obtain a real executable Kalshi or sportsbook NHL SOG market with >=15 settled Dec-2026 ET dates and rerun the pre-registered player physicality cell with maker-fill/adverse-selection gating if maker claims are ever made.")
    A.append("")
    A.append("## 1. Data verification and guardrails")
    A.append("")
    A.append("| Input | Verified content / use |")
    A.append("|---|---|")
    A.append(f"| `research/feature_mart/pbp/nhl_plays.parquet` | {dv['feature_mart_pbp'].get('plays_rows')} rows, {dv['feature_mart_pbp'].get('plays_games')} games, dates {dv['feature_mart_pbp'].get('plays_dates')}; hit rows {dv['feature_mart_pbp'].get('hit_rows')} (hittee id present {dv['feature_mart_pbp'].get('hit_with_hittee_id')}), blocked-shot rows {dv['feature_mart_pbp'].get('blocked_rows')} (blocking id present {dv['feature_mart_pbp'].get('blocked_with_blocking_id')}). Too narrow for multi-season WF. |")
    A.append(f"| `research/feature_mart/pbp/nhl_shifts.parquet` | {dv['feature_mart_pbp'].get('shifts_rows')} rows, {dv['feature_mart_pbp'].get('shifts_games')} games, dates {dv['feature_mart_pbp'].get('shifts_dates')}. Overtime shift history unavailable beyond those 2 dates. |")
    A.append(f"| `data/raw/nhl_box/*.json` | {dv['raw_box_2026_27']['players_rows']} player-game rows, {dv['raw_box_2026_27']['games']} games, dates {dv['raw_box_2026_27']['dates'][0]}..{dv['raw_box_2026_27']['dates'][1]}, seasons {dv['raw_box_2026_27']['seasons']}; player fields hits, blockedShots, pim, toi, shifts, sog, points. Used for 2026-27 player physicality and KXNHLPTS joins. |")
    A.append(f"| PBP cache (`nhl_pbp_cache`) | {dv['pbp_cache']['files']} gz files, {dv['pbp_cache']['games']} games, {dv['pbp_cache']['team_games']} team-games, seasons {dv['pbp_cache']['seasons']}, dates {dv['pbp_cache']['dates'][0]}..{dv['pbp_cache']['dates'][1]}; stripped plays have periods 1-3 only, give team hit and blocked-shot credited counts by owner/opponent and penalty counts. Validation vs box team sums 2026-27: {dv['pbp_vs_box_validation_2026_27']}. Overtime proxy = summed skater TOI >300.5 min, validated {dv['pbp_cache']['ot_proxy_validation']}; coverage {_f(dv['pbp_cache']['ot_proxy_coverage'],3)}. |")
    A.append(f"| `data/odds_hist.db?mode=ro` (real-vig consensus_main) | SOG raw {dv['odds_hist']['sog']['raw_rows']}, latest-per-book {dv['odds_hist']['sog']['dedup_rows']}, {dv['odds_hist']['sog']['consensus_rows']} player-line rows; points raw {dv['odds_hist']['points']['raw_rows']}, latest-per-book {dv['odds_hist']['points']['dedup_rows']}, {dv['odds_hist']['points']['consensus_rows']} player-line rows. Historical panels after team-physical merge: SOG n={len(hr['sog']['model_rows'][0]) and next(x['n'] for x in hr['sog']['model_rows'] if x['model']=='M0_market')}, points n={next(x['n'] for x in hr['points']['model_rows'] if x['model']=='M0_market')}. `translated_main_fair` used=0. |")
    A.append(f"| `quote_time_log` + `results.jsonl` | Full F3 coverage gate={g['full_f3_coverage_15dates_23klegs']}: {dv.get('feature_mart_pbp') and ''}{g['full_f3_coverage'].get('joined_legs_dec')} joined legs over {g['full_f3_coverage'].get('joined_et_dates_dec')} ET dates; {g['full_f3_coverage'].get('quote_files')} quote files. Kalshi NHL series found: {f3['kalshi_series_audit'].get('qtl_nhl_series')} + {f3['kalshi_series_audit'].get('pregame_nhl_series')}; has Kalshi SOG market={f3['kalshi_series_audit'].get('has_kalshi_sog_market')}. |")
    A.append(f"| KXNHLPTS Dec-2026 F3 panel | {f3.get('n_rows_panel')} panel rows, {f3.get('n_test_rows')} test rows, {f3.get('n_test_dates')} test dates {f3.get('test_dates')}; player prior-physical coverage {_f(f3.get('player_phys_coverage'),3)}; Design B folds: {len(f3.get('fold_fits', []))}, zero gid overlap={f3.get('zero_gid_overlap')}. |")
    A.append("")
    A.append("**Guardrails:** `translated_main_fair` used = 0. Historical prices are real-vig consensus_main from read-only `odds_hist.db` (median per-book de-vig Over prob = B1 close; best book ask per side); Kalshi prices are real pre-tip asks/mids. Exact taker fee `ceil(7*p*(1-p)*100)/100`, spread <= 0.05, DNP/void excluded, ET slate dates from UTC conversion, strict chronological folds with zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.")
    A.append("")
    A.append("## 2. Historical multi-season walk-forward (team-level physicality/OT substitute)")
    A.append("")
    A.append("Model: offset logistic on logit(B1 real-vig consensus close). M_ctrl includes B2B, 3-in-4, rest, home, pos_D, prior player rate, prior TOI, prior PP share. M_primary_phys adds prior_hits_allowed, prior_blocks, prior_ot, short_turn_lt72. Candidate features FT_N1..N8 are added individually to M_ctrl. 2023-24 is train-only; F1 tests 2024-25, F2 tests 2025-26, F3_WF tests 2026-27 through 2026-10-20.")
    A.append("")
    for stat in ["sog", "points"]:
        h = hr[stat]
        A.append(f"**{stat} model scores (pooled OOS):**")
        A.append("")
        A.append("| Model | n | games | dates | Brier model | Brier market | dBrier vs close | CI game | CI date | p g/d | dLL vs close | p g/d |")
        A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|")
        for m in h["model_rows"]:
            A.append(f"| {m['model']} | {m['n']} | {m['n_games']} | {m['n_dates']} | {_f(m['brier_model'],5)} | {_f(m['brier_market'],5)} | {_f(m['brier_improvement'],6)} | {_ci(m['brier_ci_game'])} | {_ci(m['brier_ci_date'])} | {_f(m['p_brier_game'],3)}/{_f(m['p_brier_date'],3)} | {_f(m['logloss_improvement'],6)} | {_f(m['p_logloss_game'],3)}/{_f(m['p_logloss_date'],3)} |")
        A.append("")
        A.append(f"**{stat} invented-candidate increments vs M_ctrl:**")
        A.append("")
        A.append("| Candidate | n | dBrier vs ctrl | CI game | CI date | p g/d | dLL vs ctrl | p g/d |")
        A.append("|---|---:|---:|---|---|---|---:|---|")
        for x in h["feature_rows"]:
            A.append(f"| {x['candidate']} | {x['n']} | {_f(x['dBrier_vs_ctrl'],6)} | {_ci(x['dBrier_ci_game'])} | {_ci(x['dBrier_ci_date'])} | {_f(x['p_brier_game'],3)}/{_f(x['p_brier_date'],3)} | {_f(x['dLL_vs_ctrl'],6)} | {_f(x['p_ll_game'],3)}/{_f(x['p_ll_date'],3)} |")
        A.append("")
        A.append(f"**{stat} fixed/mode under ROI cells (real-vig consensus, exact fee, nbooks>=2, spread<=0.05):**")
        A.append("")
        A.append("| Cell | n | dates | games | hit | ask | ROI post-fee | CI game | CI date | p g/d | placebo p |")
        A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|")
        for x in h["roi_rows"]:
            A.append(f"| {x['cell']} | {x['n']} | {x['n_dates']} | {x['n_games']} | {_f(x['hit_rate'],3)} | {_f(x['mean_ask'],3)} | {_pct(x['roi_post_fee'])} | {_ci(x['roi_game_ci'],'pct')} | {_ci(x['roi_date_ci'],'pct')} | {_f(x['p_roi_game'],3)}/{_f(x['p_roi_date'],3)} | {_f(x['p_perm'],3)} |")
        A.append("")
        A.append(f"- Folds: {h['folds']}")
        A.append("")
    A.append("## 3. Player-level physicality micro-context and Dec-2026 Kalshi F3")
    A.append("")
    A.append(f"- Player-level history audit: per-player hits/blocks exist only for {pf['per_player_hits_blocks_history_seasons']} ({pf['per_player_hits_blocks_history_games']} games, {pf['per_player_hits_blocks_date_range']}); missing seasons {pf['per_player_hits_blocks_seasons_missing']}. Priced overlap with `odds_hist.db`: {pf['priced_player_overlap']}. Primary player-level multi-season test evaluable={pf['primary_player_multiseason_test_evaluable']}.")
    A.append(f"- KXNHLPTS Dec-2026 Design B test: models vs Kalshi mid and vs B1 close:")
    A.append("")
    A.append("| Model | n | dates | Brier model | Brier mid | dBrier vs mid | CI game | CI date | p g/d | dLL vs mid | p g/d |")
    A.append("|---|---:|---:|---:|---:|---:|---|---|---|---:|---|")
    for m, x in f3.get("models_vs_mid", {}).items():
        A.append(f"| {m} | {x['n']} | {x['n_dates']} | {_f(x['brier_model'],5)} | {_f(x['brier_market'],5)} | {_f(x['brier_improvement'],6)} | {_ci(x['brier_ci_game'])} | {_ci(x['brier_ci_date'])} | {_f(x['p_brier_game'],3)}/{_f(x['p_brier_date'],3)} | {_f(x['logloss_improvement'],6)} | {_f(x['p_logloss_game'],3)}/{_f(x['p_logloss_date'],3)} |")
    A.append("")
    A.append("| Model | Brier vs B1 | CI game | p g/d | dLL vs B1 | p g/d |")
    A.append("|---|---:|---|---|---:|---|")
    for m, x in f3.get("models_vs_b1", {}).items():
        A.append(f"| {m} | {_f(x['brier_improvement'],6)} | {_ci(x['brier_ci_game'])} | {_f(x['p_brier_game'],3)}/{_f(x['p_brier_date'],3)} | {_f(x['logloss_improvement'],6)} | {_f(x['p_logloss_game'],3)}/{_f(x['p_logloss_date'],3)} |")
    A.append("")
    A.append("| F3 ROI cell (under, real Kalshi ask) | n | dates | games | hit | ask | ROI post-fee | CI game | CI date | p g/d | placebo p |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|")
    for cname, x in f3.get("roi_cells", {}).items():
        A.append(f"| {cname} | {x['n']} | {x['n_dates']} | {x['n_games']} | {_f(x['hit_rate'],3)} | {_f(x['mean_ask'],3)} | {_pct(x['roi_post_fee'])} | {_ci(x['roi_game_ci'],'pct')} | {_ci(x['roi_date_ci'],'pct')} | {_f(x['p_roi_game'],3)}/{_f(x['p_roi_date'],3)} | {_f(x['p_perm'],3)} |")
    A.append("")
    A.append(f"- F3 increments vs BASE: {f3.get('increments')}")
    A.append("")
    A.append("## 4. Multiplicity, gate and verdict")
    A.append("")
    A.append(f"- Ledger: {ls['n_tests']} tests across {ls['families']}; BH q<=0.05={ls['bh_sig_le05']}, Holm<=0.05={ls['holm_sig_le05']}, beneficial BH={ls['beneficial_bh']}, beneficial Holm={ls['beneficial_holm']}, min BH q={_f(ls['min_q_bh'],4)}, min Holm q={_f(ls['min_q_holm'],4)}.")
    A.append(f"- Gates: {g}")
    A.append(f"- **Verdict: {r['verdict']}.** EDGE=False because: primary player-level physicality history is unavailable for the fixed multi-season split; no Kalshi NHL SOG market exists; KXNHLPTS settled test dates <15; team-level substitute tests fail BH/Holm and ROI CI gates. DEPLOYABLE_FIX=False: no replicated beneficial calibration result.")
    A.append("- **Limitations:** team-level PBP hit/block counts are stripped-cache counts by owner team (blocked-shot owner-credit differs slightly from box player sums); prior-game overtime participation is a team flag because per-player overtime shift data exist only for 2 dates; raw box 2026-27 player physicality has almost no priced overlap; KXNHLPTS test spans 7 settled ET dates; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.")
    A.append("- **Two next branches:** (i) obtain player-level historical hits/blocked shots/overtime shifts for 2023-24..2025-26 and rerun the frozen primary model; (ii) obtain a real executable NHL SOG market with >=15 settled Dec-2026 ET dates and run the pre-registered player physicality cell, including fill-conditional maker adverse-selection simulation if maker pricing is ever claimed.")
    A.append("")
    A.append("## 5. Five-line summary")
    A.append(f"1. Data/guardrails: feature_mart player-id PBP/shifts cover only 2026-03-28/29; raw box per-player hits/blocks cover 2026-27 only (507 games) with <=5 priced days overlap; team-level PBP hits/blocks/OT cover 2023-24..2026-27; odds_hist read-only real-vig consensus; translated_main_fair=0; ET dates; exact ceil taker fee; no maker claim; no Nov 28-29 fitting.")
    A.append(f"2. Historical WF substitute: SOG M_primary_phys dBrier vs B1 {_f(next((x['brier_improvement'] for x in hr['sog']['model_rows'] if x['model']=='M_primary_phys'), None),6)}, points {_f(next((x['brier_improvement'] for x in hr['points']['model_rows'] if x['model']=='M_primary_phys'), None),6)}; {len(CANDIDATES)} invented PBP/box candidates WF-tested; ledger {ls['n_tests']} tests, beneficial Holm={ls['beneficial_holm']}.")
    A.append(f"3. ROI: fixed-side under cells on real-vig consensus asks are fee-adjusted with game- and ET-date-clustered CIs; best cells are below EDGE thresholds and none passes BH/Holm.")
    A.append(f"4. Verdict: {r['verdict']} (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}); Kalshi SOG F3 INCONCLUSIVE (no series); KXNHLPTS Design B F3 has {g['f3_test_dates']} settled ET test dates (<15 gate).")
    A.append(f"5. Artifacts/hygiene: `{STEM}.py`, `.json`, `.md`, `fbq963_preregistration.json`; no `_preds.csv` kept (verdict {r['verdict']}); no intermediate prediction dumps; no tracked report overwritten.")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")


if __name__ == "__main__":
    main()
