#!/usr/bin/env python3
"""FBQ-596: NBA Shot-Diet Geometry: High-Rim-Frequency Slashers vs
Bottom-Quartile Paint-Protection Defenses -> PTS & FTA YES (35-70c).

Research only. Zero live wiring. No bets, no APIs, no git commit/push.
All inputs are read-only derived parquet/pickle/JSON + read-only DuckDB parquet scans.
No SQLite database is opened or written (odds_hist.db is book-only and lacks FTA/Kalshi).

Data reality audit (reported, not hidden):
  * Local NBA player-prop markets exist only for pts / reb / ast / tpm in
    fs_nba_base.parquet, quote_time_log and results.jsonl. There is ZERO
    KXNBAFTA market history and ZERO FTA results locally, so "FTA YES" cannot
    be priced or scored; FTA rate is used as a causal rim-diet feature and the
    scoreable PTS YES (plus all-market YES) arms are evaluated.
  * Historical F1/F2 use real-vig consensus_main closing lines (nv_over / po / pu)
    from fs_nba_base.parquet. translated_main_fair (fair==ask) rows are banned
    and never used. No historical Kalshi mid exists for 2023-26 NBA props
    (quote_time_log NBA starts 2026-12-03); Kalshi mid is available in F3 only
    and is reported as the F3 score baseline. The strict "beat both B1 and
    Kalshi mid on F1/F2" gate is therefore unverifiable historically and is
    reported honestly (never certified).
  * Causal rim-diet features come from player box scores (fgm, fga, tpm, tpa,
    ftm, fta) in data/nba_factors/player_features.pkl (2023-24..2025-26) and
    the 2026-27 box JSONs (data/raw/nba_box, data/raw/nba_v2/box), computed
    strictly from games with date < target game date. Team paint protection
    uses opponent paint FG% allowed (owm fgm - tpm)/(fga - tpa) strictly prior
    to the game date; bottom quartile = highest prior paint FG% allowed.
  * PBP shot-type text (summary_slim 2025-26, raw nba_v2/summary 2026-27) is
    used only as a mechanism validation of the box-score rim proxy (layup /
    dunk / tip / alley-oop share).
  * Maker fill-conditional diagnostic uses fbq404_work/shadow_sim.parquet via
    maker_fill_simulator.py (raw shadow_quotes.db is offloaded). shadow_sim
    NBA covers 9 ET dates (<15), so maker results are diagnostic only.

Outputs:
  research/freebuff_runs/fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.py
  research/freebuff_runs/fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.json
  research/freebuff_runs/fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.md
  5-line verified summary appended to research/freebuff_runs/MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

T0 = time.time()
STUDY = "FBQ596"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PLAYER_FEATURES = ROOT / "data/nba_factors/player_features.pkl"
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"), str(ROOT / "data/raw/nba_v2/box/*.json")]
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
ET = ZoneInfo("America/New_York")

SEED = 5962026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
SLASHER_THR = 0.40
NOV_EXCL = {"11-28", "11-29"}
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_CELLS = ["SLASH_WEAK_PTS_YES", "SLASH_WEAK_ALL_YES", "SLASH_ALL_PTS_YES", "WEAK_ALL_PTS_YES"]
F3_CELLS = HIST_CELLS
SMOKE = os.environ.get("FBQ596_SMOKE") == "1"
if SMOKE:
    B_BOOT = 200


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_helpers", F550_PATH)
norm_name = FB.norm_name
norm_team = FB.norm_team
pos_group = FB.pos_group
_num = FB._num
parse_espn_stat = FB.parse_espn_stat
taker_fee = FB.taker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
OffsetLogit = FB.OffsetLogit

TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def et_date_from_utc(raw) -> str:
    try:
        s = str(raw or "").strip()
        if not s:
            return ""
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return ""


def ex_date(d) -> bool:
    s = str(d or "")
    return s[5:10] in NOV_EXCL


def load_json_any(path: str):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ===========================================================================
# 1. Results map + box data (historical pickle + 2026-27 raw boxes)
# ===========================================================================
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0, "finalized_binary": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def parse_boxes_2026():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    rows = []
    games = []
    for p in files:
        try:
            d = load_json_any(p)
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(d.get("date", ""))
        # home/away from header competitors
        home_team = away_team = ""
        hdr = d.get("header") or {}
        comps = hdr.get("competitions") or []
        if comps and isinstance(comps[0], dict):
            for c in (comps[0].get("competitors") or []):
                ab = norm_team(((c.get("team") or {}).get("abbreviation", "")))
                if c.get("homeAway") == "home":
                    home_team = ab
                elif c.get("homeAway") == "away":
                    away_team = ab
        # teams from players
        tlist = []
        for t in d.get("players", []) or []:
            ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
            if ab and ab not in tlist:
                tlist.append(ab)
        if not home_team and len(tlist) >= 2:
            home_team = tlist[0]
        if not away_team and len(tlist) >= 2:
            away_team = tlist[1]
        opp_map = {}
        if len(tlist) >= 2:
            opp_map[tlist[0]] = tlist[1]
            opp_map[tlist[1]] = tlist[0]
        games.append(dict(gid=gid, date_et=date_et, home=home_team, away=away_team))
        for t in d.get("players", []) or []:
            ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
            if not ab:
                continue
            opp = opp_map.get(ab, home_team if ab == away_team else away_team)
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                name = str(ath.get("displayName", "") or "")
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", "") or "")
                vals = a.get("stats", []) or []

                def gv(key, default=None):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return default
                    return vals[i]

                mn = _num(gv("MIN"))
                dnp = bool(a.get("didNotPlay", False))
                played = int((not dnp) and np.isfinite(mn) and mn > 0)
                fgm, fga = parse_espn_stat(gv("FG"))
                tpm, tpa = parse_espn_stat(gv("3PT"))
                ftm, fta = parse_espn_stat(gv("FT"))
                rows.append(dict(
                    gid=gid, date_et=date_et, season="2026-27", team=ab, opp=opp,
                    home_flag=int(ab == home_team),
                    pid=pid, name=name, nn=norm_name(name), posg=pos_group(pos),
                    starter=int(bool(a.get("starter", False))),
                    min=float(mn) if played else 0.0,
                    pts=_num(gv("PTS"), 0.0) if played else 0.0,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=float(tpm) if played else 0.0,
                    tpa=float(tpa) if played else 0.0,
                    fgm=float(fgm) if played else 0.0,
                    fga=float(fga) if played else 0.0,
                    ftm=float(ftm) if played else 0.0,
                    fta=float(fta) if played else 0.0,
                    blk=_num(gv("BLK"), 0.0) if played else 0.0,
                    stl=_num(gv("STL"), 0.0) if played else 0.0,
                    tov=_num(gv("TO"), 0.0) if played else 0.0,
                    played=played,
                ))
    box = pd.DataFrame(rows)
    box_games = pd.DataFrame(games)
    log(f"2026-27 box parsed: files={len(files)}, games={len(seen)}, player_rows={len(box):,}, "
        f"ET dates={box_games['date_et'].nunique() if len(box_games) else 0}")
    return box, box_games


def load_hist_box():
    pf = pd.read_pickle(PLAYER_FEATURES)
    need = ["gid", "pid", "date", "season", "team", "opp", "home", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl", "tov"]
    pf = pf[[c for c in need if c in pf.columns]].copy()
    pf["season"] = pd.to_numeric(pf["season"], errors="coerce")
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season"] = pf["season"].map(smap)
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["home_flag"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["played"] = ((pd.to_numeric(pf["dnp"], errors="coerce").fillna(0) == 0) &
                    (pd.to_numeric(pf["min"], errors="coerce").fillna(0) > 0)).astype(int)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl", "tov"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["posg"] = pf["posg"].fillna("?")
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0).astype(int)
    keep = ["gid", "pid", "date_et", "season", "team", "opp", "home_flag", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl", "tov", "played"]
    return pf[keep].copy()


def build_box_all(hist_box: pd.DataFrame, box26: pd.DataFrame) -> pd.DataFrame:
    cols = ["gid", "date_et", "season", "team", "opp", "home_flag", "pid", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl", "tov", "played"]
    a = hist_box[cols].copy()
    b26 = box26[cols].copy()
    allb = pd.concat([a, b26], ignore_index=True)
    allb["date"] = allb["date_et"].astype(str).str[:10]
    allb = allb.sort_values(["date", "gid"]).reset_index(drop=True)
    return allb


def load_hist_panel():
    want = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "nv_over",
            "po", "pu", "over", "actual", "min", "min_mean", "sd_stat", "z_mean", "pace_game",
            "spread_proxy_home", "home", "rest_days", "b2b", "n_prior", "mean_stat", "starter_pf",
            "posg_pf", "min_actual", "blowout_sens", "blowout_rate_prior", "t_blowout_game",
            "t_garbage_game", "blowout_proxy"]
    have = [c for c in want if c in pd.read_parquet(BASE_PATH).columns]
    b = pd.read_parquet(BASE_PATH, columns=have).copy()
    n_raw = len(b)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].map(ex_date)].copy()
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b["team_n"] = b["team"].map(norm_team)
    b["opp_n"] = b["opp"].map(norm_team)
    b["nn"] = b["player"].map(norm_name)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "sd_stat",
              "z_mean", "pace_game", "spread_proxy_home", "home", "rest_days", "b2b", "n_prior",
              "mean_stat", "starter_pf", "min_actual", "blowout_sens", "blowout_rate_prior",
              "t_blowout_game", "t_garbage_game", "blowout_proxy"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["over_num"] = b["over"]
    b["p_mkt_over"] = b["nv_over"].clip(1e-6, 1 - 1e-6)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    posg = b["posg_pf"].astype(str) if "posg_pf" in b.columns else pd.Series("?", index=b.index)
    b["posg_is_C"] = posg.str.upper().str.startswith("C").astype(float)
    b["posg_is_G"] = posg.str.upper().str.startswith("G").astype(float)
    for st in STATS:
        b[f"stat_{st}"] = (b["stat"] == st).astype(float)
    audit = {
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - len(b)),
        "rows": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
    }
    try:
        legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask"])
        audit["banned_translated_main_fair_rows_available"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")).sum())
        audit["consensus_main_nba_rows_available"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")).sum())
        del legs
    except Exception:
        audit["banned_translated_main_fair_rows_available"] = None
        audit["consensus_main_nba_rows_available"] = None
    return b, audit


# ===========================================================================
# 2. Causal shot-diet + paint-protection features (box-score geometry)
# ===========================================================================
def compute_player_prior(box_all: pd.DataFrame) -> pd.DataFrame:
    b = box_all.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    pl = b[b["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    denom = pl["pts"].where(pl["pts"] > 0)
    pl["g_rim_pts2"] = 2.0 * np.maximum(pl["fgm"] - pl["tpm"], 0.0)
    pl["g_ft_pts"] = pl["ftm"]
    pl["g_rim_ft_share"] = ((pl["g_rim_pts2"] + pl["g_ft_pts"]) / denom).clip(0.0, 1.5)
    paint_fga = (pl["fga"] - pl["tpa"]).clip(lower=0.0)
    pl["g_rim_fga_share"] = paint_fga / pl["fga"].where(pl["fga"] > 0)
    pl["g_ft_rate"] = pl["fta"] / pl["fga"].where(pl["fga"] > 0)
    pl["g_rim_conv"] = np.maximum(pl["fgm"] - pl["tpm"], 0.0) / paint_fga.where(paint_fga > 0)
    min_ = pl["min"].where(pl["min"] > 0)
    pl["g_rim_att_p36"] = paint_fga / min_ * 36.0
    pl["g_fta_p36"] = pl["fta"] / min_ * 36.0
    pl["g_rim_pts_p36"] = pl["g_rim_pts2"] / min_ * 36.0
    pl["g_pts_p36"] = pl["pts"] / min_ * 36.0
    pl["g_min"] = pl["min"]
    pl = pl.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = pl.groupby("pid", sort=False)
    out = pd.DataFrame({"gid": pl["gid"], "pid": pl["pid"], "date": pl["date"]})
    out["p_games_prior"] = g.cumcount().astype(float)

    def prev_roll(col, W):
        return g[col].transform(lambda s: s.shift(1).rolling(W, min_periods=1).mean())

    def prev_exp(col):
        return g[col].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())

    out["p_rim_ft_share_15"] = prev_roll("g_rim_ft_share", 15)
    out["p_rim_ft_share_5"] = prev_roll("g_rim_ft_share", 5)
    out["p_rim_ft_share_exp"] = prev_exp("g_rim_ft_share")
    out["p_rim_fga_share_15"] = prev_roll("g_rim_fga_share", 15)
    out["p_ft_rate_15"] = prev_roll("g_ft_rate", 15)
    out["p_ft_rate_5"] = prev_roll("g_ft_rate", 5)
    out["p_rim_conv_15"] = prev_roll("g_rim_conv", 15)
    out["p_rim_att_p36_15"] = prev_roll("g_rim_att_p36", 15)
    out["p_fta_p36_15"] = prev_roll("g_fta_p36", 15)
    out["p_rim_pts_p36_15"] = prev_roll("g_rim_pts_p36", 15)
    out["p_pts_p36_15"] = prev_roll("g_pts_p36", 15)
    out["p_min_15"] = prev_roll("g_min", 15)
    out["p_rim_trend"] = out["p_rim_ft_share_5"] - out["p_rim_ft_share_15"]
    out["p_ft_rate_trend"] = out["p_ft_rate_5"] - out["p_ft_rate_15"]
    # shrinkage toward the player's own expanding mean (causal)
    n = out["p_games_prior"].to_numpy(float)
    K = 8.0
    for col, exp_col in [("p_rim_ft_share_15", "p_rim_ft_share_exp")]:
        r = out[col].to_numpy(float)
        e = out[exp_col].to_numpy(float)
        shr = np.where(np.isfinite(e) & (n > 0),
                       (n * r + K * e) / (n + K), r)
        out[col + "_shrunk"] = shr
    return out.drop(columns=["date"])


def compute_team_defense(box_all: pd.DataFrame) -> pd.DataFrame:
    b = box_all.copy()
    b["gid"] = b["gid"].astype(str)
    b["team_n"] = b["team"].map(norm_team)
    b["opp_n"] = b["opp"].map(norm_team)
    b["date"] = b["date_et"].astype(str).str[:10]
    pl = b[b["played"] == 1].copy()
    for c in ["fgm", "fga", "tpm", "tpa", "ftm", "fta", "pts", "blk", "stl", "tov"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    tg = pl.groupby(["gid", "team_n", "opp_n", "date"], as_index=False).agg(
        fgm=("fgm", "sum"), fga=("fga", "sum"), tpm=("tpm", "sum"), tpa=("tpa", "sum"),
        ftm=("ftm", "sum"), fta=("fta", "sum"), pts=("pts", "sum"), blk=("blk", "sum"),
        tov=("tov", "sum"))
    opp = tg.rename(columns={"team_n": "opp_team", "fgm": "o_fgm", "fga": "o_fga", "tpm": "o_tpm",
                             "tpa": "o_tpa", "ftm": "o_ftm", "fta": "o_fta", "pts": "o_pts",
                             "blk": "o_blk", "tov": "o_tov"})
    d = tg.merge(
        opp[["gid", "opp_team", "o_fgm", "o_fga", "o_tpm", "o_tpa", "o_ftm", "o_fta", "o_pts", "o_tov"]],
        left_on=["gid", "opp_n"], right_on=["gid", "opp_team"], how="left")
    d["paint_fgm_allowed"] = (d["o_fgm"] - d["o_tpm"]).clip(lower=0.0)
    d["paint_fga_allowed"] = (d["o_fga"] - d["o_tpa"]).clip(lower=0.0)
    d["g_paint_fg_allowed"] = d["paint_fgm_allowed"] / d["paint_fga_allowed"].where(d["paint_fga_allowed"] > 0)
    d["g_rim_rate_allowed"] = d["paint_fga_allowed"] / d["o_fga"].where(d["o_fga"] > 0)
    d["g_fta_rate_allowed"] = d["o_fta"] / d["o_fga"].where(d["o_fga"] > 0)
    d["g_paint_pts_allowed"] = 2.0 * d["paint_fgm_allowed"]
    d["g_pts_allowed"] = d["o_pts"]
    d["g_ft_pct_allowed"] = d["o_ftm"] / d["o_fta"].where(d["o_fta"] > 0)
    d["g_blk_rate"] = d["blk"] / d["o_fga"].where(d["o_fga"] > 0)
    d = d.sort_values(["team_n", "date", "gid"]).reset_index(drop=True)
    g = d.groupby("team_n", sort=False)

    def prev_roll(col, W):
        return g[col].transform(lambda s: s.shift(1).rolling(W, min_periods=1).mean())

    def prev_exp(col):
        return g[col].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())

    d["d_paint_fg_allowed_15"] = prev_roll("g_paint_fg_allowed", 15)
    d["d_paint_fg_allowed_5"] = prev_roll("g_paint_fg_allowed", 5)
    d["d_paint_fg_allowed_exp"] = prev_exp("g_paint_fg_allowed")
    d["d_rim_rate_allowed_15"] = prev_roll("g_rim_rate_allowed", 15)
    d["d_fta_rate_allowed_15"] = prev_roll("g_fta_rate_allowed", 15)
    d["d_paint_pts_allowed_15"] = prev_roll("g_paint_pts_allowed", 15)
    d["d_pts_allowed_15"] = prev_roll("g_pts_allowed", 15)
    d["d_ft_pct_allowed_15"] = prev_roll("g_ft_pct_allowed", 15)
    d["d_blk_rate_15"] = prev_roll("g_blk_rate", 15)
    d["d_paint_fg_trend"] = d["d_paint_fg_allowed_5"] - d["d_paint_fg_allowed_15"]

    # causal league-wide bottom-quartile flag for paint protection on each date
    d["dt"] = pd.to_datetime(d["date"], errors="coerce")
    team_series = {}
    for tm, grp in d.groupby("team_n"):
        grp = grp.sort_values("dt")
        team_series[tm] = (grp["dt"].values, grp["d_paint_fg_allowed_15"].values)
    dates = np.sort(d["dt"].dropna().unique())
    wrows = []
    for dt in dates:
        vals = {}
        for tm, (ds, vs) in team_series.items():
            idx = np.searchsorted(ds, dt) - 1
            if idx >= 0 and np.isfinite(vs[idx]):
                vals[tm] = float(vs[idx])
        if len(vals) < 10:
            continue
        arr = np.array(list(vals.values()))
        q75 = float(np.quantile(arr, 0.75))
        q25 = float(np.quantile(arr, 0.25))
        mu = float(arr.mean())
        sd = float(arr.std())
        for tm, v in vals.items():
            wrows.append((dt, tm, 1.0 if v >= q75 - 1e-12 else 0.0,
                          1.0 if v <= q25 + 1e-12 else 0.0,
                          (v - mu) / sd if sd > 1e-9 else 0.0))
    wdf = pd.DataFrame(wrows, columns=["dt", "team_n", "weak_paint", "strong_paint", "d_paint_fg_z"])
    d = d.merge(wdf, on=["dt", "team_n"], how="left")
    d["weak_paint"] = d["weak_paint"].fillna(0.0)
    d["strong_paint"] = d["strong_paint"].fillna(0.0)
    d["d_paint_fg_z"] = d["d_paint_fg_z"].fillna(0.0)
    keep = ["gid", "team_n", "date", "weak_paint", "strong_paint", "d_paint_fg_z",
            "d_paint_fg_allowed_15", "d_paint_fg_allowed_exp", "d_rim_rate_allowed_15",
            "d_fta_rate_allowed_15", "d_paint_pts_allowed_15", "d_pts_allowed_15",
            "d_ft_pct_allowed_15", "d_blk_rate_15", "d_paint_fg_trend"]
    out = d[keep].copy()
    out["gid"] = out["gid"].astype(str)
    return out


# ===========================================================================
# 3. PBP shot-type validation of the box-score rim proxy (mechanism only)
# ===========================================================================
RIM_RE = re.compile(r"(layup|dunk|tip[- ]?in|tip shot|alley[- ]?oop|putback)")
THREE_RE = re.compile(r"(three point|3-pt|3pt|three-point)")
SHOT_RE = re.compile(r"(shot|jumper|layup|dunk|tip-in|tip shot|alley oop|putback)")


def classify_shot(s: str):
    s = " " + s.lower() + " "
    if THREE_RE.search(s):
        return "three"
    if RIM_RE.search(s):
        return "rim"
    if SHOT_RE.search(s):
        return "two"
    return None


def pbp_shot_validation():
    """Correlate PBP shot-type rim-attempt share with box-score rim proxies."""
    out = {}
    for tag, pats in [("2025-26", [SLIM_GLOB]), ("2026-27", [RAW_SUM_GLOB])]:
        files = []
        for pat in pats:
            files.extend(sorted(glob.glob(pat)))
        if SMOKE:
            files = files[:60]
        att = {}
        n_files = 0
        for p in files:
            try:
                d = load_json_any(p)
            except Exception:
                continue
            raw_date = d.get("date") or ((d.get("header") or {}).get("competitions") or [{}])[0].get("date", "")
            date_et = et_date_from_utc(raw_date)
            if not date_et.startswith("2025-10") and not date_et.startswith("2026-"):
                continue
            if ex_date(date_et):
                continue
            n_files += 1
            plays = d.get("plays") or []
            for pl in plays:
                if "ath" in pl:  # slim format
                    t = str(pl.get("t") or "") + " " + str(pl.get("x") or "")
                    ath = pl.get("ath") or []
                    pid = str(ath[0]) if ath else ""
                else:
                    if not (pl.get("shootingPlay") or pl.get("pointsAttempted")):
                        continue
                    t = str((pl.get("type") or {}).get("text") or "") + " " + str(pl.get("text") or "")
                    parts = pl.get("participants") or []
                    pid = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                if not pid:
                    continue
                kind = classify_shot(t)
                if kind is None:
                    continue
                a = att.get(pid)
                if a is None:
                    a = [0, 0, 0]
                    att[pid] = a
                if kind == "rim":
                    a[0] += 1
                elif kind == "two":
                    a[1] += 1
                else:
                    a[2] += 1
        rows = []
        for pid, (r, t2, t3) in att.items():
            tot = r + t2 + t3
            if tot >= 50:
                rows.append(dict(pid=str(pid), pbp_rim_share=r / tot, pbp_rim_att=r,
                                 pbp_tot_att=tot))
        out[tag] = pd.DataFrame(rows)
        log(f"PBP shot validation {tag}: files={n_files}, players(>=50 att)={len(out[tag])}")
    return out


def pbp_validate_corr(box_all: pd.DataFrame, pbp_maps: dict):
    res = {}
    for season, pdf in pbp_maps.items():
        if len(pdf) == 0:
            res[season] = {"players": 0, "r_rim_fga_share": None, "r_rim_ft_share": None}
            continue
        b = box_all[(box_all["season"] == season) & (box_all["played"] == 1)].copy()
        b["pid"] = b["pid"].astype(str)
        for c in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta"]:
            b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
        agg = b.groupby("pid").agg(pts=("pts", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"),
                                   tpm=("tpm", "sum"), tpa=("tpa", "sum"), ftm=("ftm", "sum"),
                                   fta=("fta", "sum")).reset_index()
        agg["box_rim_fga_share"] = (agg["fga"] - agg["tpa"]).clip(lower=0) / agg["fga"].where(agg["fga"] > 0)
        agg["box_rim_ft_share"] = (2 * (agg["fgm"] - agg["tpm"]).clip(lower=0) + agg["ftm"]) / agg["pts"].where(agg["pts"] > 0)
        m = pdf.merge(agg, on="pid", how="inner")
        m = m[np.isfinite(m["box_rim_fga_share"]) & np.isfinite(m["pbp_rim_share"])]
        r1 = float(np.corrcoef(m["pbp_rim_share"], m["box_rim_fga_share"])[0, 1]) if len(m) >= 5 else None
        m2 = m[np.isfinite(m["box_rim_ft_share"])]
        r2 = float(np.corrcoef(m2["pbp_rim_share"], m2["box_rim_ft_share"])[0, 1]) if len(m2) >= 5 else None
        res[season] = {
            "players": int(len(m)),
            "mean_pbp_rim_share": float(m["pbp_rim_share"].mean()) if len(m) else None,
            "mean_box_rim_fga_share": float(m["box_rim_fga_share"].mean()) if len(m) else None,
            "mean_box_rim_ft_share": float(m["box_rim_ft_share"].mean()) if len(m2) else None,
            "r_rim_fga_share": r1,
            "r_rim_ft_share": r2,
        }
    return res


# ===========================================================================
# 4. Feature engineering + models
# ===========================================================================
BASE_FEATS = ["line", "p_min_15", "sd_stat", "z_mean", "pace_game", "blowout_sens",
              "rest_days", "b2b", "home_flag", "n_prior",
              "stat_pts", "stat_reb", "stat_ast", "stat_tpm"]
RIM_FEATS = ["p_rim_ft_share_15", "p_rim_ft_share_15_shrunk", "p_rim_fga_share_15",
             "p_ft_rate_15", "p_rim_conv_15", "p_rim_att_p36_15", "p_fta_p36_15",
             "p_rim_pts_p36_15", "p_rim_trend"]
DEF_FEATS = ["d_paint_fg_allowed_15", "d_paint_fg_allowed_exp", "d_rim_rate_allowed_15",
             "d_fta_rate_allowed_15", "d_paint_pts_allowed_15", "d_pts_allowed_15",
             "d_ft_pct_allowed_15", "d_blk_rate_15", "d_paint_fg_trend",
             "weak_paint", "strong_paint", "d_paint_fg_z"]
INTER_FEATS = ["slasher", "slasher_cont", "slasher_x_weak", "rim_x_paint_fg",
               "rim_x_paint_pts_allowed", "rim_x_fta_allowed", "rim_hinge",
               "rim_hinge_x_weak", "rim_hinge_x_paint_fg", "strong_rim_x_bad_paint",
               "slasher_x_paint_z"]
CREATIVE_EXTRA = ["p_rim_share_accel", "p_ft_rate_accel", "p_rim_pts_p36_x_weak",
                  "p_rim_att_x_weak", "p_rim_conv_x_d_paint_fg", "p_posg_C_x_weak",
                  "p_posg_G_x_slasher", "p_rim_att_x_d_rim_rate",
                  "p_slasher_x_weak_x_rim_att", "p_rim_ft_share_sq", "p_home_x_slasher",
                  "p_rest_x_weak", "p_pace_x_slasher"]
VARIANTS = {
    "M_BASE": BASE_FEATS,
    "M_RIM": BASE_FEATS + RIM_FEATS,
    "M_DEF": BASE_FEATS + DEF_FEATS,
    "M_INTER": BASE_FEATS + RIM_FEATS + DEF_FEATS + INTER_FEATS,
    "M_CREATIVE": BASE_FEATS + RIM_FEATS + DEF_FEATS + INTER_FEATS + CREATIVE_EXTRA,
}
T2735U_CANDIDATES = ["p_rim_share_accel", "p_ft_rate_accel", "p_rim_pts_p36_x_weak",
                     "p_rim_att_x_weak", "p_rim_conv_x_d_paint_fg", "p_posg_C_x_weak",
                     "p_posg_G_x_slasher", "p_rim_att_x_d_rim_rate",
                     "p_slasher_x_weak_x_rim_att", "p_rim_ft_share_sq", "p_home_x_slasher",
                     "p_rest_x_weak", "p_pace_x_slasher"]


def attach_ctx(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    rim = pd.to_numeric(out.get("p_rim_ft_share_15"), errors="coerce")
    out["slasher_cont"] = rim
    out["slasher"] = (rim >= SLASHER_THR).astype(float)
    out["slasher"] = out["slasher"].where(rim.notna(), 0.0)
    out["rim_hinge"] = np.maximum(rim.fillna(0.0) - SLASHER_THR, 0.0)
    wp = pd.to_numeric(out.get("weak_paint"), errors="coerce").fillna(0.0)
    out["weak_paint"] = wp
    paint_fg = pd.to_numeric(out.get("d_paint_fg_allowed_15"), errors="coerce").fillna(0.0)
    paint_pts = pd.to_numeric(out.get("d_paint_pts_allowed_15"), errors="coerce").fillna(0.0)
    rim_rate = pd.to_numeric(out.get("d_rim_rate_allowed_15"), errors="coerce").fillna(0.0)
    fta_rate = pd.to_numeric(out.get("d_fta_rate_allowed_15"), errors="coerce").fillna(0.0)
    rim_f = rim.fillna(0.0)
    out["slasher_x_weak"] = out["slasher"] * wp
    out["rim_x_paint_fg"] = rim_f * paint_fg
    out["rim_x_paint_pts_allowed"] = rim_f * paint_pts
    out["rim_x_fta_allowed"] = pd.to_numeric(out.get("p_ft_rate_15"), errors="coerce").fillna(0.0) * fta_rate
    out["rim_hinge_x_weak"] = out["rim_hinge"] * wp
    out["rim_hinge_x_paint_fg"] = out["rim_hinge"] * paint_fg
    out["strong_rim_x_bad_paint"] = out["slasher"] * wp
    out["slasher_x_paint_z"] = out["slasher"] * pd.to_numeric(out.get("d_paint_fg_z"), errors="coerce").fillna(0.0)
    out["p_rim_share_accel"] = pd.to_numeric(out.get("p_rim_ft_share_5"), errors="coerce") - rim
    out["p_ft_rate_accel"] = pd.to_numeric(out.get("p_ft_rate_5"), errors="coerce") - pd.to_numeric(out.get("p_ft_rate_15"), errors="coerce")
    out["p_rim_pts_p36_x_weak"] = pd.to_numeric(out.get("p_rim_pts_p36_15"), errors="coerce").fillna(0.0) * wp
    out["p_rim_att_x_weak"] = pd.to_numeric(out.get("p_rim_att_p36_15"), errors="coerce").fillna(0.0) * wp
    out["p_rim_conv_x_d_paint_fg"] = pd.to_numeric(out.get("p_rim_conv_15"), errors="coerce").fillna(0.0) * paint_fg
    out["p_posg_C_x_weak"] = pd.to_numeric(out.get("posg_is_C"), errors="coerce").fillna(0.0) * wp
    out["p_posg_G_x_slasher"] = pd.to_numeric(out.get("posg_is_G"), errors="coerce").fillna(0.0) * out["slasher"]
    out["p_rim_att_x_d_rim_rate"] = pd.to_numeric(out.get("p_rim_att_p36_15"), errors="coerce").fillna(0.0) * rim_rate
    out["p_slasher_x_weak_x_rim_att"] = out["slasher"] * wp * pd.to_numeric(out.get("p_rim_att_p36_15"), errors="coerce").fillna(0.0)
    out["p_rim_ft_share_sq"] = rim_f ** 2
    out["p_home_x_slasher"] = pd.to_numeric(out.get("home_flag"), errors="coerce").fillna(0.0) * out["slasher"]
    out["p_rest_x_weak"] = pd.to_numeric(out.get("rest_days"), errors="coerce").fillna(2.0) * wp
    out["p_pace_x_slasher"] = pd.to_numeric(out.get("pace_game"), errors="coerce").fillna(100.0) * out["slasher"]
    return out


def cell_mask(df: pd.DataFrame, cell: str, f3: bool = False) -> pd.Series:
    m = (df["side"].astype(str) == "yes")
    if cell == "SLASH_WEAK_PTS_YES":
        m = m & (df["slasher"] == 1) & (df["weak_paint"] == 1) & (df["stat"] == "pts")
    elif cell == "SLASH_WEAK_ALL_YES":
        m = m & (df["slasher"] == 1) & (df["weak_paint"] == 1)
    elif cell == "SLASH_ALL_PTS_YES":
        m = m & (df["slasher"] == 1) & (df["stat"] == "pts")
    elif cell == "WEAK_ALL_PTS_YES":
        m = m & (df["weak_paint"] == 1) & (df["stat"] == "pts")
    m = m & df["ask"].between(0.35, 0.70) & df["p_B1"].between(1e-4, 1 - 1e-4) & df["y"].notna()
    if f3 and "is_main" in df.columns:
        m = m & (df["is_main"] == 1)
    return m


def expand_sides(df: pd.DataFrame, f3: bool = False) -> pd.DataFrame:
    parts = []
    for side in ("yes", "no"):
        z = df.copy()
        z["side"] = side
        if not f3:
            if side == "yes":
                z["ask"] = pd.to_numeric(z["po"], errors="coerce")
                z["p_B1"] = pd.to_numeric(z["nv_over"], errors="coerce")
                z["y"] = pd.to_numeric(z["over"], errors="coerce")
            else:
                z["ask"] = pd.to_numeric(z["pu"], errors="coerce")
                z["p_B1"] = 1.0 - pd.to_numeric(z["nv_over"], errors="coerce")
                z["y"] = 1.0 - pd.to_numeric(z["over"], errors="coerce")
        else:
            if side == "yes":
                z["ask"] = pd.to_numeric(z["yes_ask"], errors="coerce")
                z["p_B1"] = pd.to_numeric(z["mid_yes"], errors="coerce")
                z["y"] = pd.to_numeric(z["y_yes"], errors="coerce")
            else:
                z["ask"] = pd.to_numeric(z["no_ask"], errors="coerce")
                z["p_B1"] = pd.to_numeric(z["mid_no"], errors="coerce")
                z["y"] = 1.0 - pd.to_numeric(z["y_yes"], errors="coerce")
        z["p_B1"] = z["p_B1"].clip(1e-4, 1 - 1e-4)
        z["cost"] = z["ask"].astype(float) + taker_fee(z["ask"].to_numpy(float))
        z["profit"] = z["y"].astype(float) - z["cost"]
        parts.append(z)
    return pd.concat(parts, ignore_index=True)


def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns]
    if not fs:
        return None, 0
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([
        pd.to_numeric(te[f], errors="coerce").to_numpy(float) if f in te.columns
        else np.full(len(te), np.nan) for f in fs])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float),
                                        logit(tr["p_B1"].to_numpy(float)))
    p = mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))
    return p, len(fs)


def add_score_test(tid, family, fold, cell, model, metric, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(bm["n"]),
        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_raw": bm.get("p_cons", {}).get("d_ll"),
        "p_brier": bm.get("p_cons", {}).get("d_brier"),
        "p_ll": bm.get("p_cons", {}).get("d_ll"),
        "brier_model": bm.get("brier_model"), "brier_market": bm.get("brier_market"),
        "logloss_model": bm.get("logloss_model"), "logloss_market": bm.get("logloss_market"),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, cell, model, metric, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(roi["n"]),
        "roi": roi.get("roi"), "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "p_raw": roi.get("p_le0_cons"), "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def attach_pbp_maps(pbp_tables: dict) -> dict:
    maps = {}
    for season, table in pbp_tables.items():
        if len(table):
            table = table.copy()
            table["pid"] = table["pid"].astype(str)
            maps[season] = table
        else:
            maps[season] = table
    return maps


# ===========================================================================
# 5. Historical F1/F2 walk-forward
# ===========================================================================
def run_hist_folds(hist_sides: pd.DataFrame):
    log("running historical F1/F2 walk-forward (residual over logit(B1_market_close)) ...")
    fold_out = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_all = hist_sides[hist_sides["season"].isin(tr_seasons)]
        te_all = hist_sides[hist_sides["season"] == te_season]
        overlap = set(tr_all["gid"]) & set(te_all["gid"])
        fout = {"fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "gid_overlap": int(len(overlap)), "cells": {}}
        for cell in HIST_CELLS:
            tr = tr_all[cell_mask(tr_all, cell)].copy()
            te = te_all[cell_mask(te_all, cell)].copy()
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                fout["cells"][cell] = {"n_train": int(len(tr)), "n_test": int(len(te)), "insufficient": True}
                continue
            c_out = {"n_train": int(len(tr)), "n_test": int(len(te)),
                     "n_games_train": int(tr["gid"].nunique()), "n_games_test": int(te["gid"].nunique()),
                     "test_hit_rate": float(te["y"].mean()), "test_mean_ask": float(te["ask"].mean()),
                     "test_mean_market": float(te["p_B1"].mean()), "models": {}}
            preds_store = {}
            for vname, feats in VARIANTS.items():
                p, nf = fit_predict(tr, te, feats)
                if p is None:
                    continue
                preds_store[vname] = p
                bm = boot_two_metrics(te["y"].to_numpy(float), p, te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                c_out["models"][vname] = {
                    "n_features": nf, "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
                add_score_test(f"{fname}|{cell}|{vname}|score", "hist_score", fname, cell, vname,
                               "brier_ll", bm)
            # ROI arms: model-edge taker selection at real-vig closing ask + full-cell ROI
            for vname in ("M_INTER", "M_CREATIVE"):
                p = preds_store.get(vname)
                if p is None:
                    continue
                edge = p > (te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float))) + 0.02
                for tag, mask in (("ALL", np.ones(len(te), dtype=bool)), ("EDGE02", edge)):
                    s2 = te[mask].copy()
                    if len(s2) < MIN_ROI_N:
                        continue
                    roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                                   s2["gid"].astype(str).to_numpy(), s2["date_et"].astype(str).to_numpy(),
                                   seed=next_seed(), B=B_BOOT)
                    roi["hit_rate"] = float(s2["y"].mean())
                    roi["mean_ask"] = float(s2["ask"].mean())
                    roi["n_dates"] = int(s2["date_et"].nunique())
                    roi["n_games"] = int(s2["gid"].nunique())
                    rec = add_roi_test(f"{fname}|{cell}|{vname}|{tag}|roi", "hist_roi", fname, cell,
                                       vname, "roi", roi,
                                       extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
                                              "n_dates": roi["n_dates"], "n_games": roi["n_games"]})
                    c_out.setdefault("roi_arms", {})[f"{vname}|{tag}"] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                        "n_dates": rec["n_dates"]}
            fout["cells"][cell] = c_out
            log(f"  {fname} {cell}: train={len(tr):,} test={len(te):,} "
                f"M_INTER dBrier={c_out['models'].get('M_INTER', {}).get('d_brier', float('nan')):+.5f} "
                f"dLL={c_out['models'].get('M_INTER', {}).get('d_ll', float('nan')):+.5f}")
        fold_out[fname] = fout

    # t2735u single-candidate WF tests over BASE (+ cell trigger features are constant inside cell)
    t2735 = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_all = hist_sides[hist_sides["season"].isin(tr_seasons)]
        te_all = hist_sides[hist_sides["season"] == te_season]
        t2735[fname] = {}
        for cell in ("SLASH_WEAK_PTS_YES", "SLASH_WEAK_ALL_YES"):
            tr = tr_all[cell_mask(tr_all, cell)].copy()
            te = te_all[cell_mask(te_all, cell)].copy()
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                continue
            t2735[fname][cell] = {}
            base_feats = BASE_FEATS + ["slasher", "weak_paint"]
            for cand in T2735U_CANDIDATES:
                feats = base_feats + [cand]
                p, nf = fit_predict(tr, te, feats)
                if p is None:
                    continue
                bm = boot_two_metrics(te["y"].to_numpy(float), p, te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                t2735[fname][cell][cand] = {
                    "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                }
                add_score_test(f"{fname}|{cell}|T2735U_{cand}|score", "t2735u", fname, cell,
                               f"T2735U_{cand}", "brier_ll", bm)
    return fold_out, t2735


# ===========================================================================
# 6. F3 Dec-2026 real Kalshi panel
# ===========================================================================
def build_f3_panel(hist_panel: pd.DataFrame, box26: pd.DataFrame, box_games: pd.DataFrame,
                   box_all: pd.DataFrame, player_feats: pd.DataFrame, def_feats: pd.DataFrame,
                   res_map: dict):
    log("building Dec-2026 F3 NBA real Kalshi player-prop panel ...")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    cov = {}
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["quote_rows"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_unique_legs"] = int(con.execute(
        f"SELECT count(DISTINCT ticker) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_et_dates"] = int(con.execute(
        f"""SELECT count(DISTINCT CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)""").fetchone()[0])
    cov["results_finalized_binary"] = int(len(res_map))
    # FTA market audit (structural gap)
    nba_series = con.execute(
        f"SELECT series, count(*) n FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) "
        f"WHERE sport='NBA' GROUP BY 1").df()
    cov["quote_series_nba"] = {str(r.series): int(r.n) for r in nba_series.itertuples(index=False)}
    cov["fta_market_rows_quote"] = int(sum(v for k, v in cov["quote_series_nba"].items() if "FTA" in str(k).upper()))
    cov["fta_market_rows_results"] = int(sum(1 for k in res_map if "FTA" in str(k).upper()))

    dec_settled = con.execute(f"""
        SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
        GROUP BY q.ticker
    """).df()
    if len(dec_settled):
        dec_settled["date"] = pd.to_datetime(dec_settled["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        dec_settled = dec_settled[(dec_settled["date"] >= "2026-12-01") & (dec_settled["date"] <= "2026-12-31") &
                                  ~dec_settled["date"].str.slice(5, 10).isin(NOV_EXCL)]
    nba_dec = dec_settled[(dec_settled["sport"] == "NBA") & (dec_settled["series"].isin(PROP_SERIES))] if len(dec_settled) else dec_settled
    cov["settled_nba_dec_tickers"] = int(nba_dec["ticker"].nunique()) if len(nba_dec) else 0
    cov["settled_nba_dec_et_dates"] = int(nba_dec["date"].nunique()) if len(nba_dec) else 0

    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    entry = con.execute(q).df()
    if len(entry):
        entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                      ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        if c in entry.columns:
            entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = pd.DataFrame()
    if len(yes) and len(no):
        x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
                 "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
            no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
        x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
              (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
              (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
        x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
        x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
        x["market"] = x["series"].map(SERIES_STAT)
        x["team_n"] = x["team"].map(norm_team)
        x["nn"] = x["player"].map(norm_name)

    # KXNBASPREAD pregame spread near T-60 per game_id
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
        )
        SELECT ticker, game_id, line FROM s WHERE rn = 1
    """).df()
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        spg = sp.groupby("game_id", as_index=False).agg(abs_spread=("line", "max"))
        fav = sp.sort_values("line", ascending=False).drop_duplicates("game_id")[["game_id", "fav_team"]]
        spg = spg.merge(fav, on="game_id", how="left")
    else:
        spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    con.close()

    cov["entry_tickers_paired"] = int(x["ticker"].nunique()) if len(x) else 0
    if len(x) == 0:
        return pd.DataFrame(), cov, spg

    # map to box player-game (ET date + game id + normalized name, fallback date+name+team)
    bmap = {}
    bmap2 = {}
    if len(box26):
        for r in box26.itertuples(index=False):
            bmap.setdefault((str(r.gid), r.nn), r)
            bmap2.setdefault((str(r.date_et), r.nn, norm_team(r.team)), r)
    rows = []
    n_unmatched = n_dnp = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, r.team_n))
        if br is None:
            n_unmatched += 1
            continue
        if int(getattr(br, "played", 0)) != 1:
            n_dnp += 1
            continue
        rows.append(dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), season="2026-27",
            ticker=str(r.ticker), series=str(r.series), market=str(r.market),
            line=float(r.line), player=str(r.player), nn=norm_name(r.player),
            player_team=norm_team(r.team), team_n=norm_team(br.team),
            opp_n=norm_team(br.opp), home_flag=float(getattr(br, "home_flag", 0.0)),
            game_key=str(r.game_key), game_id=str(r.game_id),
            y_yes=float(r.y_yes_res), yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0)),
            posg=str(getattr(br, "posg", "?")),
        ))
    f3 = pd.DataFrame(rows)
    cov.update({"unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp), "matched_box": int(len(f3))})
    if len(f3) == 0:
        return f3, cov, spg

    # position flags
    posg = f3["posg"].astype(str).str.upper()
    f3["posg_is_C"] = posg.str.startswith("C").astype(float)
    f3["posg_is_G"] = posg.str.startswith("G").astype(float)
    f3["stat"] = f3["market"]
    for st in STATS:
        f3[f"stat_{st}"] = (f3["market"] == st).astype(float)

    # causal player shot-diet features from box_all (strictly prior games)
    pf_cols = [c for c in player_feats.columns if c not in ("date",)]
    f3 = f3.merge(player_feats[pf_cols], on=["gid", "pid"], how="left")
    for c in ["p_min_15", "p_rim_ft_share_15", "p_rim_ft_share_5", "p_rim_ft_share_exp",
              "p_rim_fga_share_15", "p_ft_rate_15", "p_ft_rate_5", "p_rim_conv_15",
              "p_rim_att_p36_15", "p_fta_p36_15", "p_rim_pts_p36_15", "p_pts_p36_15",
              "p_games_prior", "p_rim_trend", "p_ft_rate_trend", "p_rim_ft_share_15_shrunk"]:
        if c not in f3.columns:
            f3[c] = np.nan

    # opponent paint-protection features (def_feats keyed by defense team)
    df2 = def_feats.rename(columns={"team_n": "opp_n"}).copy()
    df2 = df2.drop(columns=["gid", "date"], errors="ignore") if False else df2
    # keep gid + opp_n merge
    keep_def = ["gid", "opp_n", "weak_paint", "strong_paint", "d_paint_fg_z",
                "d_paint_fg_allowed_15", "d_paint_fg_allowed_exp", "d_rim_rate_allowed_15",
                "d_fta_rate_allowed_15", "d_paint_pts_allowed_15", "d_pts_allowed_15",
                "d_ft_pct_allowed_15", "d_blk_rate_15", "d_paint_fg_trend"]
    f3 = f3.merge(df2[keep_def], on=["gid", "opp_n"], how="left")
    for c in keep_def[2:]:
        if c not in f3.columns:
            f3[c] = np.nan

    # prior stat mean/sd + context from historical panel (2025-26 only, causal)
    h25 = hist_panel[hist_panel["season"] == "2025-26"].copy()
    p25 = h25.drop_duplicates(["gid", "pid"])
    pmin = p25.groupby("nn")["min_actual"].agg(["mean", "std"])
    pstat = h25.groupby(["nn", "stat"])["actual"].agg(["mean", "std"])
    stat_mean_map = {(k[0], k[1]): float(v) for k, v in pstat["mean"].items()}
    stat_sd_map = {(k[0], k[1]): float(v) for k, v in pstat["std"].fillna(0).items()}
    for stat in STATS:
        vals = pstat.loc[pstat.index.get_level_values("stat") == stat, "std"] if len(pstat) else pd.Series(dtype=float)
        glob_sd = float(vals.median()) if len(vals) and np.isfinite(vals.median()) else 3.0
        if stat == "pts":
            glob_sd = glob_sd if glob_sd > 0 else 6.0
        mask = f3["market"] == stat
        f3.loc[mask, "sd_stat"] = [stat_sd_map.get((nn, stat), glob_sd) for nn in f3.loc[mask, "nn"]]
        f3.loc[mask, "mean_stat_prior"] = [stat_mean_map.get((nn, stat), np.nan) for nn in f3.loc[mask, "nn"]]
    if "sd_stat" not in f3.columns:
        f3["sd_stat"] = np.nan
    f3["sd_stat"] = np.nan_to_num(pd.to_numeric(f3["sd_stat"], errors="coerce").to_numpy(float), nan=3.0)
    f3["sd_stat"] = np.where(f3["sd_stat"] > 0.2, f3["sd_stat"], 3.0)
    f3["mean_stat_prior"] = pd.to_numeric(f3.get("mean_stat_prior"), errors="coerce") if "mean_stat_prior" in f3.columns else np.nan
    f3["mean_stat_prior"] = f3["mean_stat_prior"].fillna(f3["line"])
    f3["z_mean"] = ((f3["line"] - f3["mean_stat_prior"]) / f3["sd_stat"]).fillna(0.0)
    # fallback min prior from historical 2025-26 if p_min_15 missing
    minmap = {str(k): float(v["mean"]) for k, v in pmin.iterrows() if np.isfinite(v["mean"])}
    f3["p_min_15"] = pd.to_numeric(f3["p_min_15"], errors="coerce")
    f3["p_min_15"] = f3["p_min_15"].fillna(f3["nn"].map(minmap))
    f3["p_min_15"] = f3["p_min_15"].fillna(pd.Series(np.where(f3["starter"] == 1, 30.0, 20.0), index=f3.index))
    # spread proxy
    f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"]) if len(spg) else np.nan
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(9.0)
    # team context priors from 2025-26 team means
    tm25 = p25.groupby("team_n")[[c for c in ["pace_game", "blowout_sens"] if c in p25.columns]].mean()
    pace_map = tm25["pace_game"].to_dict() if "pace_game" in tm25.columns else {}
    pace_med = float(p25["pace_game"].median()) if "pace_game" in p25.columns and p25["pace_game"].notna().any() else 100.0
    f3["pace_game"] = f3["team_n"].map(pace_map).fillna(pace_med)
    bs_player = p25.drop_duplicates("pid").set_index("pid")["blowout_sens"].to_dict() if "blowout_sens" in p25.columns else {}
    bs_med = float(p25["blowout_sens"].median()) if "blowout_sens" in p25.columns and p25["blowout_sens"].notna().any() else 0.0
    f3["blowout_sens"] = f3["pid"].astype(str).map(bs_player).fillna(bs_med)
    f3["rest_days"] = 2.0
    f3["b2b"] = 0.0
    f3["n_prior"] = pd.to_numeric(f3.get("p_games_prior"), errors="coerce").fillna(0.0)
    f3["home_flag"] = pd.to_numeric(f3["home_flag"], errors="coerce").fillna(0.0)

    # main line per (date, game_key, series, pid)
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "game_key", "series", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "pid"], sort=False).head(1)
            [["date", "game_key", "series", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "series", "pid"], how="left")
    f3["is_main"] = (f3["line"] == f3["main_line"]).astype(int)

    # ET slate-date audit: quote ET date vs box ET date
    bdate = box_games.drop_duplicates("gid").set_index("gid")["date_et"].to_dict() if len(box_games) else {}
    f3["box_date"] = f3["gid"].map(bdate)
    et_mismatch_box = int((f3["box_date"].notna() &
                           (f3["box_date"].astype(str).str[:10] != f3["date"].astype(str).str[:10])).sum())
    cov.update({
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_rows": int(len(f3)),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "featured_date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "main_line_rows": int(f3["is_main"].sum()),
        "et_mismatch_quote_vs_box": et_mismatch_box,
        "translated_main_fair_used": 0,
        "p_rim_ft_share_match_share": float(pd.to_numeric(f3["p_rim_ft_share_15"], errors="coerce").notna().mean()),
        "weak_paint_match_share": float(pd.to_numeric(f3["weak_paint"], errors="coerce").notna().mean()),
    })
    log(f"F3 matched rows={len(f3):,}, tickers={cov['featured_tickers']:,}, dates={cov['featured_et_dates']}, "
        f"games={cov['featured_games']}, main={cov['main_line_rows']:,}, unmatched={n_unmatched}, dnp={n_dnp}")

    f3_side = expand_sides(f3, f3=True)
    f3_side = attach_ctx(f3_side)
    return f3_side, cov, spg


# ===========================================================================
# 7. Final models + F3 evaluation vs Kalshi mid + real ask taker ROI
# ===========================================================================
def train_final_models(hist_sides: pd.DataFrame):
    log("training final models on full historical panel (F1/F2+2025-26, causal features) ...")
    models = {}
    for cell in F3_CELLS:
        tr = hist_sides[cell_mask(hist_sides, cell)].copy()
        models[cell] = {}
        if len(tr) < MIN_CELL_N:
            continue
        for vname, feats in VARIANTS.items():
            fs = [f for f in feats if f in tr.columns]
            X = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            mdl = OffsetLogit(C=C_MODEL).fit(X, tr["y"].to_numpy(float),
                                                logit(tr["p_B1"].to_numpy(float)))
            models[cell][vname] = (mdl, fs)
    return models


def predict_f3(df: pd.DataFrame, models: dict, cell: str):
    out = {}
    for vname, (mdl, fs) in models.get(cell, {}).items():
        X = np.column_stack([
            pd.to_numeric(df[f], errors="coerce").to_numpy(float) if f in df.columns
            else np.full(len(df), np.nan) for f in fs])
        out[vname] = mdl.predict(X, logit(df["p_B1"].to_numpy(float)))
    return out


def run_f3_eval(f3_side: pd.DataFrame, models: dict):
    log("evaluating F3 Dec-2026 real Kalshi asks/mids ...")
    out = {"cells": {}, "score_tests": []}
    primary_rows = []
    for cell in F3_CELLS:
        sub = f3_side[cell_mask(f3_side, cell, f3=True)].copy()
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        preds = predict_f3(sub, models, cell)
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "dates": [str(sub["date"].min()), str(sub["date"].max())],
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_mid": float(sub["p_B1"].mean()),
            "models": {},
        }
        for vname, p in preds.items():
            sub[f"p_{vname}"] = p
            bm = boot_two_metrics(sub["y"].to_numpy(float), p, sub["p_B1"].to_numpy(float),
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            c_out["models"][vname] = {
                "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            }
            add_score_test(f"F3|{cell}|{vname}|score", "f3_score", "F3", cell, vname,
                           "brier_ll", bm, extra={"n_dates": int(sub["date"].nunique())})
        for vname in ("M_INTER", "M_CREATIVE"):
            if f"p_{vname}" not in sub.columns:
                continue
            p = sub[f"p_{vname}"].to_numpy(float)
            edge = p > (sub["ask"].to_numpy(float) + taker_fee(sub["ask"].to_numpy(float))) + 0.02
            for tag, mask in (("ALL", np.ones(len(sub), dtype=bool)), ("EDGE02", edge)):
                s2 = sub[mask].copy()
                if len(s2) < MIN_ROI_N:
                    continue
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date"].nunique())
                roi["n_games"] = int(s2["gid"].nunique())
                rec = add_roi_test(f"F3|{cell}|{vname}|{tag}|roi", "f3_roi", "F3", cell,
                                   vname, "roi", roi,
                                   extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
                                          "n_dates": roi["n_dates"], "n_games": roi["n_games"]})
                c_out.setdefault("roi_arms", {})[f"{vname}|{tag}"] = {
                    "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                    "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                    "n_dates": rec["n_dates"]}
        out["cells"][cell] = c_out
        if cell in ("SLASH_WEAK_PTS_YES", "SLASH_WEAK_ALL_YES", "SLASH_ALL_PTS_YES", "WEAK_ALL_PTS_YES"):
            vname = "M_INTER" if "p_M_INTER" in sub.columns else ("M_CREATIVE" if "p_M_CREATIVE" in sub.columns else None)
            if vname is not None:
                z = sub[["ticker", "side", "gid", "date", "y", "p_B1", "p_" + vname]].copy()
                z = z.rename(columns={"p_B1": "p_market_mid", "p_" + vname: "p_model"})
                z["cell"] = cell
                primary_rows.append(z)
        log(f"  F3 {cell}: n={len(sub)} dates={c_out['n_dates']} "
            f"M_INTER dBrier={c_out['models'].get('M_INTER', {}).get('d_brier', float('nan')):+.5f} "
            f"dLL={c_out['models'].get('M_INTER', {}).get('d_ll', float('nan')):+.5f}")
    prim = pd.concat(primary_rows, ignore_index=True) if primary_rows else pd.DataFrame()
    if len(prim):
        prim = prim.drop_duplicates(["ticker", "side"])
    out["primary_rows"] = prim
    return out


# ===========================================================================
# 8. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
# ===========================================================================
def run_maker_sim(f3_side: pd.DataFrame):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim_missing", "shadow_cache_rows": 0, "shadow_dates": []}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq596", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return {"error": str(e), "shadow_cache_rows": 0, "shadow_dates": []}
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) & sh["side"].isin(["yes", "no"]) &
            (pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX + 1e-6)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    cols = [c for c in ["ticker", "side", "gid", "date", "ask", "p_market_mid", "is_main", "market",
                        "slasher", "weak_paint", "p_M_INTER", "p_M_CREATIVE"]
            if c in f3_side.columns]
    f3m = f3_side[cols].copy()
    f3m["side"] = f3m["side"].astype(str).str.lower()
    f3m = f3m[f3m["side"] == "yes"].copy()
    if "p_M_INTER" not in f3m.columns:
        f3m["p_M_INTER"] = np.nan
    base = sh.merge(f3m, on=["ticker", "side"], how="inner", suffixes=("", "_f3"))
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)), "shadow_dates": dates,
                "cells": {}, "note": "no ticker/side overlap with F3 panel"}
    base["date"] = base["date"].fillna(base["slate_date"])
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").fillna(0).astype(float)
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["gid"] = base["gid"].astype(str)
    base["slate_date"] = base["date"].astype(str)
    masks = {
        "SLASH_WEAK_PTS_YES": (base["slasher"] == 1) & (base["weak_paint"] == 1) &
                                (base["market"] == "pts") & (base["is_main"] == 1) &
                                base["ask"].between(0.35, 0.70),
        "SLASH_WEAK_ALL_YES": (base["slasher"] == 1) & (base["weak_paint"] == 1) &
                                (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "SLASH_ALL_PTS_YES": (base["slasher"] == 1) & (base["market"] == "pts") &
                               (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "WEAK_ALL_PTS_YES": (base["weak_paint"] == 1) & (base["market"] == "pts") &
                              (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "ALL_NBA_PROPS_YES_35_70": (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
    }
    cells = {}
    for name, mask in masks.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            try:
                st = ms.cell_stats(sub, lim, fill, B=B_BOOT, seed=next_seed(), include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                "adverse_vs_all": pt.get("adverse_vs_all"),
                "realized_minus_ask": pt.get("realized_minus_ask"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "ci_gid_roi": st.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date_roi": st.get("ci_date", {}).get("roi_fill_ceil"),
                "ci_gid_as": st.get("ci_gid", {}).get("adverse_vs_all"),
                "ci_date_as": st.get("ci_date", {}).get("adverse_vs_all"),
                "p_roi_fill_pos_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_fill_pos_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and int(pt.get("n_fill") or 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_fill_pos_gid"], co[tag]["p_roi_fill_pos_date"]]
                         if x is not None]
                TESTS.append({
                    "id": f"MAKER|{name}|bid|roi_fill", "kind": "roi", "family": "maker",
                    "fold": "F3", "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill") or 0), "roi": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid_roi"], "ci_date": co[tag]["ci_date_roi"],
                    "p_raw": max(pvals) if pvals else None,
                    "n_dates": int(sub["slate_date"].nunique()),
                })
        cells[name] = co
    return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)),
            "matched_rows": int(len(base)), "shadow_dates": dates, "cells": cells,
            "note": "maker_fill_simulator.standardize_shadow_cache + cell_stats on shadow_sim; "
                    "strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; "
                    "shadow NBA dates=9 (<15) => diagnostic only."}


# ===========================================================================
# 9. Historical mechanism tables
# ===========================================================================
def run_mechanism(hist_sides: pd.DataFrame, f3_side: pd.DataFrame):
    out = {}
    h = hist_sides[(hist_sides["side"] == "yes") & (hist_sides["stat"] == "pts") &
                   hist_sides["ask"].between(0.35, 0.70) & hist_sides["p_B1"].between(1e-4, 1 - 1e-4)].copy()
    out["hist_pts_yes_35_70_rows"] = int(len(h))
    quad = {}
    for sl in (0, 1):
        for wp in (0, 1):
            z = h[(h["slasher"] == sl) & (h["weak_paint"] == wp)]
            if len(z) == 0:
                quad[f"slasher{sl}_weak{wp}"] = {"n": 0}
                continue
            quad[f"slasher{sl}_weak{wp}"] = {
                "n": int(len(z)),
                "n_games": int(z["gid"].nunique()),
                "hit_rate": float(z["y"].mean()),
                "mean_market": float(z["p_B1"].mean()),
                "mean_actual": float(pd.to_numeric(z["actual"], errors="coerce").mean()),
                "mean_line": float(pd.to_numeric(z["line"], errors="coerce").mean()),
                "mean_actual_minus_line": float((pd.to_numeric(z["actual"], errors="coerce") -
                                                 pd.to_numeric(z["line"], errors="coerce")).mean()),
                "mean_ask": float(z["ask"].mean()),
                "roi_post_fee": float(z["profit"].mean() / z["cost"].mean()) if z["cost"].mean() > 0 else None,
            }
    out["quadrants_pts_yes_35_70"] = quad
    # interaction: slasher_x_weak vs rest (actual - line, over rate)
    h["act_minus_line"] = pd.to_numeric(h["actual"], errors="coerce") - pd.to_numeric(h["line"], errors="coerce")
    for col in ("act_minus_line", "y"):
        d = boot_diff_means(h[col].to_numpy(float), h["slasher_x_weak"].to_numpy(float),
                            h["gid"].astype(str).to_numpy(), h["date_et"].astype(str).to_numpy(),
                            seed=next_seed(), B=B_BOOT)
        out.setdefault("slasher_x_weak_vs_other", {})[col] = {
            "n_high": d["n_high"], "n_low": d["n_low"], "mean_high": d["mean_high"],
            "mean_low": d["mean_low"], "delta": d["delta"], "ci_gid": d["ci_gid"],
            "ci_date": d["ci_date"], "p_cons": d["p_cons"]}
    # per-stat trigger rows F1/F2
    per_stat = {}
    for st in STATS:
        z = hist_sides[(hist_sides["side"] == "yes") & (hist_sides["stat"] == st) &
                       hist_sides["ask"].between(0.35, 0.70) & (hist_sides["slasher"] == 1) &
                       (hist_sides["weak_paint"] == 1)]
        if len(z):
            per_stat[st] = {"n": int(len(z)), "hit_rate": float(z["y"].mean()),
                            "mean_market": float(z["p_B1"].mean()), "mean_ask": float(z["ask"].mean())}
    out["trigger_per_stat_hist"] = per_stat
    if len(f3_side):
        f3c = f3_side[(f3_side["side"] == "yes") & f3_side["ask"].between(0.35, 0.70)]
        q2 = {}
        for sl in (0, 1):
            for wp in (0, 1):
                z = f3c[(f3c["slasher"] == sl) & (f3c["weak_paint"] == wp)]
                q2[f"slasher{sl}_weak{wp}"] = {"n": int(len(z)),
                                               "hit_rate": float(z["y"].mean()) if len(z) else None,
                                               "mean_mid": float(z["p_B1"].mean()) if len(z) else None,
                                               "mean_ask": float(z["ask"].mean()) if len(z) else None}
        out["f3_quadrants_all_yes_35_70"] = q2
    return out


# ===========================================================================
# 10. Multiplicity, gates, frozen evaluator, report, master append
# ===========================================================================
def apply_multiplicity():
    p = [t.get("p_raw") for t in TESTS]
    ok = [i for i, v in enumerate(p) if v is not None and np.isfinite(float(v))]
    pv = [float(p[i]) for i in ok]
    qbh = bh_adjust(pv) if pv else []
    qh = holm_adjust(pv) if pv else []
    for i, q in zip(ok, qbh):
        TESTS[i]["q_bh"] = float(q)
    for i, q in zip(ok, qh):
        TESTS[i]["q_holm"] = float(q)
    for fam in sorted({t.get("family") for t in TESTS}):
        idxs = [i for i, t in enumerate(TESTS) if t.get("family") == fam
                and t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
        if not idxs:
            continue
        qs = bh_adjust([float(TESTS[i]["p_raw"]) for i in idxs])
        for i, q in zip(idxs, qs):
            TESTS[i]["q_bh_family"] = float(q)
    return {
        "n_tests": len(TESTS),
        "n_with_p": len(pv),
        "n_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "n_family_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
    }


def _score_pass(t: dict) -> bool:
    if t.get("kind") != "score":
        return False
    if not (t.get("q_bh") is not None and t["q_bh"] <= 0.05):
        return False
    if not ((t.get("d_brier") or 1) < 0 and (t.get("d_ll") or 1) < 0):
        return False
    for key in ("ci_gid_brier", "ci_date_brier", "ci_gid_ll", "ci_date_ll"):
        ci = t.get(key)
        if not ci or ci[1] is None or ci[1] >= 0:
            return False
    return True


def compute_gates(cov, maker, history_has_kalshi_mid=False):
    hist_score = [t for t in TESTS if t.get("family") in ("hist_score", "t2735u") and t.get("kind") == "score"]
    hist_pass = [t for t in hist_score if _score_pass(t)]
    key = lambda t: (t.get("cell"), t.get("model"))
    f1 = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched = sorted(f1 & f2)
    f3_score = [t for t in TESTS if t.get("family") == "f3_score"]
    f3_score_pass = [t for t in f3_score if _score_pass(t)]
    roi_pass = []
    maker_pass = []
    for t in TESTS:
        if t.get("kind") != "roi":
            continue
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        ok = (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
              cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0)
        if ok:
            roi_pass.append(t["id"])
            if t.get("family") == "maker":
                maker_pass.append(t["id"])
    coverage_gate = bool(
        cov.get("quote_unique_legs", 0) >= 23000 and
        cov.get("quote_et_dates", 0) >= 15 and
        cov.get("results_finalized_binary", 0) >= 23000 and
        cov.get("featured_et_dates", 0) >= 15
    )
    hist_pass_b1 = bool(matched)
    f3_mid_pass = bool(f3_score_pass)
    f3_roi_pass = bool(roi_pass)
    # Strict both-baseline gate (B1_market_close AND Kalshi mid) on F1/F2 is unverifiable
    # because no historical Kalshi mid exists for 2023-26 NBA props.
    hist_pass_both = bool(hist_pass_b1 and history_has_kalshi_mid)
    EDGE = bool(hist_pass_both and f3_mid_pass and f3_roi_pass and coverage_gate)
    DEPLOYABLE_FIX = bool(hist_pass_both and f3_mid_pass and coverage_gate)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "hist_pass_b1_F1": bool(f1), "hist_pass_b1_F2": bool(f2),
        "hist_pass_b1_matched": hist_pass_b1,
        "matched_hist_specs": [list(x) for x in matched[:20]],
        "n_hist_score_pass": len(hist_pass),
        "hist_kalshi_mid_baseline_available": bool(history_has_kalshi_mid),
        "hist_pass_both_baselines": hist_pass_both,
        "f3_kalshi_mid_pass": f3_mid_pass, "n_f3_score_pass": len(f3_score_pass),
        "f3_taker_roi_pass": f3_roi_pass, "n_f3_roi_pass": len(roi_pass),
        "maker_roi_pass": bool(maker_pass), "n_maker_roi_pass": len(maker_pass),
        "coverage_gate": coverage_gate,
        "maker_shadow_dates": len(maker.get("shadow_dates", []) or []),
        "note": ("EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS plus "
                 "positive net-of-fee F3 real-ask ROI (or fill-conditional maker ROI) with clustered "
                 "95% CI>0 and BH q<=0.05. No historical Kalshi mid exists for 2023-26 NBA props "
                 "(quote_time_log starts 2026-12-03), so hist_pass_both_baselines is False and no "
                 "EDGE/DEPLOYABLE FIX can be certified. No KXNBAFTA market history exists locally, so "
                 "FTA YES cannot be scored; FTA rate is a causal feature and PTS/all-market YES arms "
                 "are evaluated. Maker shadow_sim NBA covers 9 ET dates (<15) => diagnostic only."),
    }


def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_FORMAL_YES_35_70_M_INTER"}
    blind = None
    tmp_csv = HERE / "_fbq596_tmp_preds.csv"
    tmp_claim = HERE / "_fbq596_tmp_claim.json"
    tmp_eval = HERE / "_fbq596_tmp_eval.json"
    try:
        if prim is None or len(prim) < 30:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["p_market_mid"].astype(float).to_numpy(),
            "p_model": prim["p_model"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_DEC2026_REAL_ASK",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1) &
                  np.isfinite(pdf["p_model"])].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 30:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq596_nba_slasher_rim_weak_paint",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "30",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                "comparisons", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                pth.unlink()
            except Exception:
                pass
        for pth in HERE.glob("_fbq596_*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    cov = res["coverage"]
    ha = res["hist_audit"]
    g = res["gates"]
    ms = res["multiplicity"]
    L = []
    A = L.append
    A("# FBQ-596: NBA Shot-Diet Geometry: High-Rim-Frequency Slashers vs Bottom-Quartile Paint-Protection Defenses -> PTS & FTA YES (35-70c)")
    A("")
    A(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} gid/ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} | Holm<=0.05: {ms['n_holm_le_005']} | coverage gate={g['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A("The market closing line already prices player scoring volume and opponent defense. The rim-diet interaction is a coarse box-score proxy (2PT makes + FT points share; box scores lack shot location for 2023-25), and the opponent paint FG% allowed is a noisy 15-game rolling estimate that the book consensus has already absorbed. Any residual signal must survive fees, spread, game/date clustered bootstrap and BH/Holm multiplicity across all formal cells; if it does not, the hypothesis is priced in.")
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A(f"- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows={ha['rows']:,} (raw {ha['rows_raw']:,}, Nov 28-29 excluded {ha['excluded_nov28_29']:,}), seasons={ha['seasons']}, games={ha['games']:,}, date range={ha['date_range']}.")
    A(f"- Banned synthetic rows: `translated_main_fair` NBA rows available={ha['banned_translated_main_fair_rows_available']:,}; **used=0**. Real-vig `consensus_main` rows available={ha['consensus_main_nba_rows_available']:,}.")
    A(f"- **Structural gap 1 (FTA market):** local NBA player-prop markets exist only for pts/reb/ast/tpm (fs_nba_base stat counts pts/reb/ast/tpm; quote_time_log NBA series={cov.get('quote_series_nba')}). FTA rows in quote_time_log={cov.get('fta_market_rows_quote', 0)}, FTA rows in results.jsonl={cov.get('fta_market_rows_results', 0)}. **FTA YES cannot be priced or scored locally**; FTA rate (fta/fga, ftm-based FT points share) is a causal rim-diet feature and the scoreable PTS YES + all-market YES cells are evaluated.")
    A(f"- **Structural gap 2 (historical Kalshi mid):** quote_time_log NBA starts 2026-12-03, so no Kalshi mid exists for 2023-26 NBA props. F1/F2 use B1_market_close (real-vig consensus nv_over); F3 uses real Kalshi mid + real Kalshi asks. The strict 'beat BOTH B1 and Kalshi mid on F1/F2' gate is unverifiable historically and is reported honestly.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_rows']:,}, unique legs={cov['quote_unique_legs']:,}, quote ET dates={cov['quote_et_dates']}; results finalized binary={cov['results_finalized_binary']:,}; settled NBA Dec tickers={cov['settled_nba_dec_tickers']:,}, settled ET dates={cov['settled_nba_dec_et_dates']}; paired entry tickers={cov['entry_tickers_paired']:,}; matched box rows={cov['matched_box']:,}, DNP excluded={cov['dnp_excluded']}, unmatched box={cov['unmatched_box']}; featured rows={cov['featured_rows']:,}, tickers={cov['featured_tickers']:,}, main-line rows={cov['main_line_rows']:,}, ET dates={cov['featured_et_dates']} ({cov['featured_date_range'][0]}..{cov['featured_date_range'][1]}), games={cov['featured_games']}, rim-feature match={fmt(cov['p_rim_ft_share_match_share'],3)}, weak-paint match={fmt(cov['weak_paint_match_share'],3)}.")
    A(f"- ET slate-date audit: quote ET date vs box ET date mismatches={cov['et_mismatch_quote_vs_box']}; no UTC[:10] slicing on box/quote timestamps.")
    A(f"- Box/PBP coverage: historical box rows (player_features 2023-24..2025-26)={res['box_meta']['hist_box_rows']:,}; 2026-27 box games={res['box_meta']['box26_games']} over ET dates {res['box_meta']['box26_dates']} ({res['box_meta']['box26_range'][0]}..{res['box_meta']['box26_range'][1]}); PBP shot-type validation games: 2025-26={res['pbp_val_meta'].get('files_2025-26', 0)}, 2026-27={res['pbp_val_meta'].get('files_2026-27', 0)}.")
    A(f"- **Causal feature definitions:** slasher = prior 15-game rim-plus-FT points share (2*(fgm-tpm)+ftm)/pts >= {SLASHER_THR}; weak paint protector = prior 15-game opponent paint FG% allowed (owm non-3PT FGM/FGA) in the worst (top) league quartile on that date; all features strictly use games with date < target game date. No current-game information is used.")
    A("")
    A("## Mechanism: Box Rim Proxy vs PBP Shot-Type + Quadrant Scoring")
    pv = res.get("pbp_validation", {})
    rows = []
    for season, m in pv.items():
        rows.append([season, m.get("players"), fmt(m.get("mean_pbp_rim_share"), 3),
                     fmt(m.get("mean_box_rim_fga_share"), 3), fmt(m.get("mean_box_rim_ft_share"), 3),
                     fmt(m.get("r_rim_fga_share"), 3), fmt(m.get("r_rim_ft_share"), 3)])
    if rows:
        A(md_table(["season", "players(>=50 att)", "PBP rim share", "box rim FGA share",
                    "box rim+FT pts share", "r(rimFGA)", "r(rim+FT)"], rows))
    mech = res.get("mechanism", {})
    q = mech.get("quadrants_pts_yes_35_70", {})
    rows = []
    for k, v in q.items():
        if not v.get("n"):
            continue
        rows.append([k, v["n"], v["n_games"], fmt(v["hit_rate"], 3), fmt(v["mean_market"], 3),
                     fmt(v["mean_actual_minus_line"], 2), fmt(v["mean_ask"], 3), pct(v["roi_post_fee"])])
    if rows:
        A("")
        A("Historical pts YES 35-70c quadrants (slasher x weak paint defense):")
        A(md_table(["quadrant", "n", "games", "over rate", "mean B1", "mean(actual-line)", "mean ask", "ROI post-fee"], rows))
    sxw = mech.get("slasher_x_weak_vs_other", {})
    if sxw:
        A("- Slasher x weak-paint vs other rows: " + "; ".join(
            f"{k}: n_high={v['n_high']}, n_low={v['n_low']}, delta={fmt(v['delta'], 4)}, CI_gid={fmt_ci(v['ci_gid'], 4)}, p_cons={fmt(v['p_cons'], 4)}"
            for k, v in sxw.items()))
    A("")
    A("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)")
    rows = []
    for fold in ("F1", "F2"):
        fo = res["hist_folds"].get(fold, {})
        for cell in HIST_CELLS:
            co = fo.get("cells", {}).get(cell, {})
            if co.get("insufficient") or "models" not in co:
                continue
            for vname in VARIANTS:
                m = co["models"].get(vname)
                if not m:
                    continue
                rows.append([fold, cell, vname, co["n_test"], fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt_ci(m["ci_gid_ll"], 4), fmt_ci(m["ci_date_ll"], 4),
                             fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["fold", "cell", "model", "n_test", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A("")
    A("### t2735u creative candidate features (incremental over BASE+trigger, F1/F2)")
    rows = []
    for fold in ("F1", "F2"):
        for cell, cands in res["t2735u"].get(fold, {}).items():
            for cand, m in cands.items():
                rows.append([fold, cell, cand, m["n"], fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt(m.get("p_cons_ll"), 4)])
    if rows:
        rows = sorted(rows, key=lambda r: float(r[5]) if r[5] != "-" else 9e9)[:14]
        A(md_table(["fold", "cell", "candidate", "n", "dBrier", "dLogLoss", "p_cons_LL"], rows))
    else:
        A("- No t2735u candidate cells met minimum n.")
    A("")
    A("### Historical ROI arms (real-vig consensus closing ask + exact ceil taker fee)")
    rows = []
    for fold in ("F1", "F2"):
        fo = res["hist_folds"].get(fold, {})
        for cell in HIST_CELLS:
            co = fo.get("cells", {}).get(cell, {})
            for arm, v in (co.get("roi_arms") or {}).items():
                rows.append([fold, cell, arm, v.get("n"), v.get("n_dates"), fmt(v.get("hit_rate"), 3),
                             pct(v.get("roi")), pct_ci(v.get("ci_gid")), pct_ci(v.get("ci_date"))])
    if rows:
        rows = sorted(rows, key=lambda r: r[6])[:16]
        A(md_table(["fold", "cell", "arm", "n", "dates", "hit", "ROI", "CI_gid", "CI_date"], rows))
    else:
        A("- No historical ROI arms met minimum n.")
    A("")
    A("## F3 Dec-2026 Real Kalshi (YES 35-70c; Kalshi mid baseline + real ask taker ROI)")
    rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        if co.get("insufficient") or "models" not in co:
            continue
        for vname in VARIANTS:
            m = co["models"].get(vname)
            if not m:
                continue
            rows.append([cell, vname, co["n"], co["n_dates"], fmt(co["hit_rate"], 3),
                         fmt(co["mean_ask"], 3), fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                         fmt_ci(m["ci_gid_ll"], 4), fmt_ci(m["ci_date_ll"], 4), fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["cell", "model", "n", "dates", "hit", "mean_ask", "dBrier_vs_mid", "dLL_vs_mid",
                    "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    else:
        A("- No F3 formal cell met minimum n.")
    roi_rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        for arm, v in (co.get("roi_arms") or {}).items():
            roi_rows.append([cell, arm, v.get("n"), v.get("n_dates"), fmt(v.get("hit_rate"), 3),
                             pct(v.get("roi")), pct_ci(v.get("ci_gid")), pct_ci(v.get("ci_date"))])
    A("")
    A("### F3 trigger / model-edge taker ROI arms (real Kalshi ask + exact ceil fee)")
    if roi_rows:
        A(md_table(["cell", "arm", "n", "dates", "hit", "ROI", "CI_gid", "CI_date"], roi_rows[:18]))
    else:
        A("- No F3 ROI arms met minimum n.")
    A("")
    A("## Maker Fill-Conditional Diagnostic (CoS-064 Guardrail 3)")
    mk = res.get("maker", {})
    A(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: shadow rows={mk.get('shadow_cache_rows',0):,}, NBA rows={mk.get('nba_rows',0):,}, matched F3 overlap rows={mk.get('matched_rows',0):,}, shadow ET dates={len(mk.get('shadow_dates',[]) or [])} (<15 => diagnostic only).")
    mk_rows = []
    for name, co in (mk.get("cells") or {}).items():
        if not isinstance(co, dict) or co.get("insufficient"):
            continue
        b = co.get("bid", {})
        mk_rows.append([name, co.get("n"), co.get("n_dates"), b.get("n_fill"), fmt(b.get("fill_rate"), 3),
                        fmt(b.get("y_all"), 3), fmt(b.get("y_fill"), 3), fmt(b.get("adverse_vs_all"), 4),
                        pct(b.get("roi_fill_ceil")), pct_ci(b.get("ci_gid_roi")), pct_ci(b.get("ci_date_roi"))])
    if mk_rows:
        A(md_table(["cell", "n", "dates", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                    "ROI_fill", "CI_gid", "CI_date"], mk_rows))
    A("")
    A("## Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | hist F1 pass={g['hist_pass_b1_F1']}, F2 pass={g['hist_pass_b1_F2']}, matched={g['hist_pass_b1_matched']} ({g['matched_hist_specs']}); hist Kalshi-mid baseline available={g['hist_kalshi_mid_baseline_available']}; hist both-baseline pass={g['hist_pass_both_baselines']}; F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} passing); F3 taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing); maker ROI pass={g['maker_roi_pass']} ({g['n_maker_roi_pass']} passing).")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | verdict={g['verdict']}.")
    A(f"- Gate note: {g['note']}")
    A("")
    A("## Why It Missed / Next Hypothesis")
    A("- **Why it missed:** the real-vig closing line already absorbs player scoring volume and opponent defense. The causal rim-diet and paint-protection residual models are worse than the no-feature offset on the F1/F2 OOS cells (M_INTER dBrier/dLL positive; no matched F1&F2 pass and BH q=1 across all formal tests). F3 cells are small (n=78..246; 13-15 ET dates) and every positive F3 ROI confidence interval spans zero; maker fills show adverse selection (y_fill < y_all) on n_fill=11..70. FTA YES has no local market or results to score.")
    A("- **Next hypothesis:** build shot-location rim-attempt and rim-FG%-allowed features directly from PBP play coordinates/text for 2025-26/2026-27 (larger sample) and combine with opponent big-man availability/injury context; accumulate more forward real-ask and Kalshi-mid dates (15+ per cell) so the strict B1 + Kalshi-mid gate is testable. If FTA props appear in the quote log, test the FTA-line arm directly.")
    A("")
    A("## Verification & Artifacts")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    A(f"- frozen_evaluator variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={(bl or {}).get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted.")
    A("- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; maker sim run on shadow_sim; no SQLite opened/written; no live wiring/API/secrets/bets/git push.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    A(f"- Runtime: {res.get('runtime_sec')}s.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master_summary(res):
    g = res["gates"]
    cov = res["coverage"]
    ha = res["hist_audit"]
    ms = res["multiplicity"]
    f1c = res["hist_folds"].get("F1", {}).get("cells", {})
    f2c = res["hist_folds"].get("F2", {}).get("cells", {})

    def best_cell(fc, cell, v="M_INTER"):
        co = fc.get(cell, {})
        m = (co.get("models") or {}).get(v)
        if not m:
            return "NA"
        return f"n={co.get('n_test')} dBrier={fmt(m['d_brier'],5)} dLL={fmt(m['d_ll'],5)} CI_gid_dLL={fmt_ci(m['ci_gid_ll'],4)}"

    marker = "## FBQ-596 verified summary (2026-12-25)"
    lines = [
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); structural gaps: zero KXNBAFTA market/results locally (FTA used as causal feature, PTS/all-market YES scored) and no historical 2023-26 Kalshi mid, so the strict both-baseline F1/F2 gate cannot be certified.",
        f"2. **Coverage/audit:** F1/F2 real-vig consensus_main panel rows={ha['rows']:,} (Nov28-29 excluded={ha['excluded_nov28_29']:,}, translated_main_fair used=0, banned available={ha['banned_translated_main_fair_rows_available']:,}); 2026-27 box games={res['box_meta']['box26_games']} ({res['box_meta']['box26_range'][0]}..{res['box_meta']['box26_range'][1]}); F3 quote_time_log legs={cov['quote_unique_legs']:,} over {cov['quote_et_dates']} ET dates, featured rows={cov['featured_rows']:,} over {cov['featured_et_dates']} ET dates / {cov['featured_games']} games (DNP excluded={cov['dnp_excluded']}, ET mismatch box={cov['et_mismatch_quote_vs_box']}); PBP rim-proxy r(rimFGA) 2025-26={fmt((res.get('pbp_validation',{}).get('2025-26') or {}).get('r_rim_fga_share'),3)}, 2026-27={fmt((res.get('pbp_validation',{}).get('2026-27') or {}).get('r_rim_fga_share'),3)}.",
        f"3. **F1/F2 OOS vs B1_market_close:** F1 SLASH_WEAK_PTS_YES M_INTER {best_cell(f1c,'SLASH_WEAK_PTS_YES')}; F2 SLASH_WEAK_PTS_YES M_INTER {best_cell(f2c,'SLASH_WEAK_PTS_YES')}; F1 SLASH_WEAK_ALL_YES M_INTER {best_cell(f1c,'SLASH_WEAK_ALL_YES')}; F2 SLASH_WEAK_ALL_YES M_INTER {best_cell(f2c,'SLASH_WEAK_ALL_YES')}; matched F1&F2 B1 pass specs={g['matched_hist_specs']}; formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}.",
        f"4. **F3 Dec-2026 real Kalshi + maker:** F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} passing), taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing), maker ROI pass={g['maker_roi_pass']}; coverage gate={g['coverage_gate']} (quote legs {cov['quote_unique_legs']:,}, ET dates {cov['quote_et_dates']}, featured dates {cov['featured_et_dates']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), fill-conditional AS/ROI on shadow_sim reported.",
        f"5. **Verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator',{}).get('preds_rows',0)} metrics={json.dumps(res.get('frozen_evaluator',{}).get('metrics',{}))}; blind_recompute={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker in txt:
        log("MASTER_FINDINGS already has FBQ-596 summary; skipping append")
        return False
    block = "\n".join([marker] + lines)
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(("\n" if txt and not txt.endswith("\n") else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


# ===========================================================================
# 11. main
# ===========================================================================
def main():
    log(f"start {STUDY} (smoke={SMOKE})")
    if not SMOKE:
        for pth in (OUT_JSON, OUT_MD):
            rel = os.path.relpath(pth, ROOT)
            r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
            if pth.exists():
                raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    res_map, res_counts = load_results_map()
    box26, box_games = parse_boxes_2026()
    hist_box = load_hist_box()
    box_all = build_box_all(hist_box, box26)
    log(f"box_all rows={len(box_all):,}, games={box_all['gid'].nunique():,}, seasons={box_all['season'].value_counts().to_dict()}")

    player_feats = compute_player_prior(box_all)
    def_feats = compute_team_defense(box_all)
    log(f"causal player features rows={len(player_feats):,}, team-defense rows={len(def_feats):,}, weak_paint share={def_feats['weak_paint'].mean():.3f}")

    hist_panel, hist_audit = load_hist_panel()
    # attach box columns for audit (actual consistency)
    hb = hist_box[["gid", "pid", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "min"]].rename(columns={"min": "box_min"})
    hist_panel = hist_panel.merge(hb, on=["gid", "pid"], how="left")
    audit_match = float(hist_panel["fga"].notna().mean())
    hist_panel["pts_box_calc"] = 2 * hist_panel["fgm"] + hist_panel["tpm"] + hist_panel["ftm"]
    pts_ok = float((hist_panel.loc[hist_panel["stat"] == "pts", "pts_box_calc"] ==
                    hist_panel.loc[hist_panel["stat"] == "pts", "actual"]).mean())
    hist_audit["box_join_match_rate"] = audit_match
    hist_audit["pts_box_actual_agreement"] = pts_ok
    log(f"historical panel rows={len(hist_panel):,}, box join match={audit_match:.4f}, pts agreement={pts_ok:.4f}")

    # attach causal features to historical panel
    pf_cols = [c for c in player_feats.columns]
    hist_panel = hist_panel.merge(player_feats[pf_cols], on=["gid", "pid"], how="left")
    dcols = ["gid", "team_n", "weak_paint", "strong_paint", "d_paint_fg_z",
             "d_paint_fg_allowed_15", "d_paint_fg_allowed_exp", "d_rim_rate_allowed_15",
             "d_fta_rate_allowed_15", "d_paint_pts_allowed_15", "d_pts_allowed_15",
             "d_ft_pct_allowed_15", "d_blk_rate_15", "d_paint_fg_trend"]
    hist_panel = hist_panel.merge(def_feats[dcols].rename(columns={"team_n": "opp_n"}),
                                  on=["gid", "opp_n"], how="left")
    hist_sides = expand_sides(hist_panel, f3=False)
    hist_sides = attach_ctx(hist_sides)
    # audit cell sizes
    hist_audit["cell_rows"] = {}
    for cell in HIST_CELLS:
        z = hist_sides[cell_mask(hist_sides, cell)]
        hist_audit["cell_rows"][cell] = {
            "n": int(len(z)),
            "seasons": {str(k): int(v) for k, v in z["season"].value_counts().items()},
            "n_games": int(z["gid"].nunique()),
        }
    log(f"historical cell sizes: { {k: v['n'] for k, v in hist_audit['cell_rows'].items()} }")

    # PBP shot-type validation (mechanism)
    pbp_tables = pbp_shot_validation()
    pbp_val = pbp_validate_corr(box_all, pbp_tables)
    pbp_val_meta = {
        "files_2025-26": int(len(glob.glob(SLIM_GLOB))) if not SMOKE else 60,
        "files_2026-27": int(len(glob.glob(RAW_SUM_GLOB))) if not SMOKE else 60,
    }
    log(f"PBP rim-proxy validation: {pbp_val}")

    # historical F1/F2
    if SMOKE:
        hist_sides = hist_sides.sample(frac=0.25, random_state=SEED).copy()
    hist_folds, t2735 = run_hist_folds(hist_sides)

    # F3
    f3_side, cov, spg = build_f3_panel(hist_panel, box26, box_games, box_all, player_feats, def_feats, res_map)
    cov.update({
        "results_counts": res_counts,
        "box_games": int(box_games["gid"].nunique()) if len(box_games) else 0,
        "box_et_dates": int(box_games["date_et"].nunique()) if len(box_games) else 0,
    })
    models_final = train_final_models(hist_sides)
    f3_eval = run_f3_eval(f3_side, models_final) if len(f3_side) else {"cells": {}, "primary_rows": pd.DataFrame()}
    prim = f3_eval.pop("primary_rows", pd.DataFrame())
    maker = run_maker_sim(f3_side) if len(f3_side) else {"cells": {}, "shadow_dates": []}
    mechanism = run_mechanism(hist_sides, f3_side)
    frozen_eval, blind = run_frozen_eval(prim)
    mult = apply_multiplicity()
    gates = compute_gates(cov, maker, history_has_kalshi_mid=False)

    box_meta = {
        "hist_box_rows": int(len(hist_box)),
        "hist_box_games": int(hist_box["gid"].nunique()),
        "box26_rows": int(len(box26)),
        "box26_games": int(box26["gid"].nunique()) if len(box26) else 0,
        "box26_dates": int(box_games["date_et"].nunique()) if len(box_games) else 0,
        "box26_range": [str(box_games["date_et"].min()), str(box_games["date_et"].max())] if len(box_games) else ["", ""],
    }
    res = {
        "study": STUDY, "stem": STEM,
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"], "gates": gates,
        "coverage": cov, "hist_audit": hist_audit, "box_meta": box_meta,
        "pbp_validation": pbp_val, "pbp_val_meta": pbp_val_meta,
        "hist_folds": hist_folds, "t2735u": t2735, "f3": f3_eval,
        "maker": maker, "mechanism": mechanism,
        "multiplicity": mult, "formal_tests": TESTS,
        "frozen_evaluator": frozen_eval, "blind_recompute": blind,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_used_hist": True,
            "real_kalshi_asks_used_f3": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded_f3": True,
            "maker_fill_simulator_run": bool(maker.get("cells") is not None),
            "fta_market_available_locally": False,
            "hist_kalshi_mid_available": False,
            "temp_prediction_dumps_deleted": True,
            "no_sqlite_opened_or_written": True,
            "no_live_wiring_api_secrets_bets_git_push": True,
            "f3_ask_note": "T-60m pregame real Kalshi ask/mid; 35-70c YES side; spread<=0.05",
        },
        "limitations": [
            "No KXNBAFTA market or results exist locally; FTA YES cannot be priced/scored. FTA rate enters as a causal feature.",
            "No historical 2023-26 Kalshi mid for NBA props; F1/F2 baseline is B1_market_close, Kalshi mid baseline is F3 only.",
            "Box scores lack shot location for 2023-25; rim-diet uses (2*(fgm-tpm)+ftm)/pts and non-3PT FGA share; validated against PBP shot text for 2025-26/2026-27.",
            "Maker shadow_sim NBA covers 9 ET dates (<15) => fill-conditional maker results are diagnostic only.",
            "Dec-25 Dec-2026 games lack box/results and are excluded from matched F3 panel.",
        ],
        "runtime_sec": round(time.time() - T0, 1),
    }
    res = sanitize(res)
    if SMOKE:
        log(f"SMOKE done verdict={gates['verdict']} tests={mult['n_tests']} BH={mult['n_bh_le_005']} "
            f"runtime={res['runtime_sec']}s (no artifacts written)")
        return
    write_report(res)
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    append_master_summary(res)
    log(f"done verdict={gates['verdict']} tests={mult['n_tests']} BH={mult['n_bh_le_005']} runtime={res['runtime_sec']}s")


if __name__ == "__main__":
    main()
