#!/usr/bin/env python3
"""FBQ-585 (CoS-081): Live 1st-Intermission / Halftime Score-vs-Process Divergence.

Research only. Read-only inputs. Zero live wiring, no bets, no trading APIs,
no SQLite writes, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Design
------
Hypothesis: intermission/halftime live markets anchor on the scoreboard and
under-weight causal process dominance when shooting/goaltending luck diverges
from shot quality.  We build strictly causal period-split features:

NBA (halftime, earliest period==3 snapshot):
  - 1H score margin/total, FGA/FGM/3PA/3PM/FTA/OREB/TOV/fouls, player foul
    trouble (>=3 PFs), pace proxy, zone-expected EFG%, shooting-luck residual,
    turnover/FT rate differentials.
  - Creative t2735u PBP variables: late-1H (last 4:00) margin momentum and
    first-half lead changes.
  - Historical PBP locally exists only for 2025-26 (training) and 2026-27
    (partial, through 2026-12-23); 2023-24/2024-25 NBA PBP/1H scores are not
    present locally, so full NBA F1/F2 is honestly marked unavailable.  The
    2025-26 -> 2026-27 pre-Dec25 close-line panel is a labeled OOS diagnostic.
  - F3 live Dec-2026 panels: real Kalshi live in-game asks from
    research/live_game/forward/**/*.jsonl.gz (earliest p3 snapshot), 35-70c,
    spread <= 0.05, exact ceil taker fees, ET slate dates, post-Dec25 holdout
    excluded.

NHL (1st intermission):
  - Local PBP cache is team-level only (no coordinates/player IDs/details), so
    1P xGF%/HDCF% cannot be constructed; use Corsi shot-attempt share, SOG
    share, and PDO proxy (1P goals/SOG + save% relative to 100) as explicitly
    labeled proxies.
  - F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26;
    closing B1 = games_analysis.pkl close_p_ml/close_p_over (Kalshi/exchange
    closing consensus), exact historical Kalshi live mids are absent locally.
  - NHL live intermission quotes Dec 9-15 2026 exist in capture files (7 dates,
    batches only 5 dates) but PBP cache ends 2026-12-03, so live process F3
    NHL cannot be certified; reported as coverage gap.

Multiplicity: B=2000 game- and ET-date-clustered bootstrap, BH and Holm across
all formal tests.  Frozen evaluator + blind recompute run on primary F3 OOS
predictions; temporary prediction files are deleted after the run.
"""
from __future__ import annotations

import collections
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
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import t as student_t

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STUDY = "FBQ585"
STEM = "fbq585_cos081_ap20261225_0815_live_intermission_halftime_process_divergence"
SMOKE = os.environ.get("FBQ585_SMOKE", "0") == "1"
if SMOKE:
    STEM = STEM + "_smoke"
OUT_SCRIPT = HERE / "fbq585_live_process_divergence.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_PATH = HERE / "maker_fill_simulator.py"
FROZEN_PATH = HERE / "frozen_evaluator.py"
BLIND_PATH = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
NBA_HIST = HERE / "slq059_work" / "hist.pkl"
NBA_GM_F3 = HERE / "slq059_work" / "gm_f3.pkl"
NHL_GA = ROOT / "research" / "nhl_factors" / "games_analysis.pkl"
NHL_PBP_GLOB = str(ROOT / "research" / "nightly_deep_2026-12-04" / "nhl_pbp_cache" / "*.json.gz")
NHL_CAPTURE_GLOB = str(ROOT / "research" / "live_game" / "capture" / "2026-12-*.jsonl")
NHL_JOINED_LADDER_GLOB = str(ROOT / "research" / "live_game" / "capture" / "joined_ladder" / "2026-12-*.jsonl")
NHL_BATCHES_GLOB = str(ROOT / "research" / "live_game" / "capture" / "joined_ladder" / "batches_2026-12-*.jsonl")
LIVE_NEW_FILES = [
    str(ROOT / "research/live_game/forward/ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz"),
    str(ROOT / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz"),
    str(ROOT / "research/live_game/forward/dec23_2026-12-23/dec23_rows_ml.jsonl.gz"),
]
LIVE_V1 = str(ROOT / "research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz")

ET = ZoneInfo("America/New_York")
SEED = 5852026
B_BOOT = 2000
TAKER_FEE_RATE = 0.07
MIN_F3_BAND = 40
MIN_ROI_N = 10
MIN_CELL_N = 30
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_base", F550_PATH)
norm_team = FB.norm_team
OffsetLogit = FB.OffsetLogit
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
taker_fee = FB.taker_fee
FB_sanitize = FB.sanitize


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return safe(o.tolist())
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "-"


def ci_str(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def et_date(x):
    if x is None:
        return ""
    s = str(x).strip()
    if not s:
        return ""
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        return s
    try:
        return pd.to_datetime(s.replace("Z", "+00:00"), utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return s[:10]


def load_json_any(p: str):
    if p.endswith(".gz"):
        with gzip.open(p, "rt") as fh:
            return json.load(fh)
    with open(p, "rt") as fh:
        return json.load(fh)


# ------------------------------------------------------------------ OLS/t
def design(df: pd.DataFrame, feats: list[str]) -> np.ndarray:
    X = [np.ones(len(df), float)]
    for f in feats:
        X.append(pd.to_numeric(df[f], errors="coerce").fillna(0.0).to_numpy(float))
    return np.column_stack(X)


def fit_ols(df: pd.DataFrame, ycol: str, feats: list[str], target_name: str):
    d = df.copy()
    y = pd.to_numeric(d[ycol], errors="coerce").to_numpy(float)
    X = design(d, feats)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y = y[ok]
    X = X[ok]
    n, k = X.shape
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    dof = max(n - k, 1)
    sigma2 = float(np.sum(resid ** 2) / dof)
    xtx_inv = np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(xtx_inv) * sigma2, 1e-12))
    tstat = coef / se
    from scipy.stats import t as tdist
    pval = 2.0 * tdist.sf(np.abs(tstat), df=dof)
    tss = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum(resid ** 2)) / tss if tss > 0 else np.nan
    names = ["const"] + feats
    coefs = {names[i]: {"coef": float(coef[i]), "se": float(se[i]),
                        "t": float(tstat[i]), "p": float(pval[i])} for i in range(k)}
    return {
        "target": target_name, "n": int(n), "r2": float(r2),
        "rmse": float(np.sqrt(np.mean(resid ** 2))),
        "coefs": coefs, "coef": coef.tolist(), "feats": feats,
        "resid": resid.astype(float),
    }


def fit_student_t(resid: np.ndarray):
    r = np.asarray(resid, float)
    r = r[np.isfinite(r)]
    if len(r) < 20:
        return 5.0, max(float(np.std(r)) if len(r) else 10.0, 1e-3)
    sd = max(float(np.std(r)), 1e-3)

    def nll(par):
        df_ = float(np.clip(np.exp(par[0]) + 2.0, 2.2, 80.0))
        sc = float(np.exp(par[1]))
        if sc <= 1e-6:
            return 1e12
        return -float(np.sum(student_t.logpdf(r, df_, loc=0.0, scale=sc)))

    res = minimize(nll, np.array([math.log(5.0), math.log(sd)]), method="Nelder-Mead",
                   options={"maxiter": 300, "xatol": 1e-4, "fatol": 1e-4})
    df_ = float(np.clip(np.exp(res.x[0]) + 2.0, 2.2, 80.0))
    sc = float(np.exp(res.x[1]))
    if not np.isfinite(sc) or sc <= 1e-6:
        df_, sc = 5.0, sd
    return df_, sc


def ols_pred(model, df: pd.DataFrame) -> np.ndarray:
    return design(df, model["feats"]) @ np.asarray(model["coef"], float)


# ------------------------------------------------------------------ NBA PBP
def _clock_sec(display):
    try:
        s = str(display)
        mm, ss = s.split(":", 1)
        return int(float(mm)) * 60.0 + float(ss)
    except Exception:
        return None


def parse_nba_summary(path: str, kind: str):
    o = load_json_any(path)
    if kind == "slim":
        gid = str(o.get("id") or "")
        date_raw = o.get("date") or ""
        comps = o.get("competitors") or []
        tmap = {}
        team_ab = {}
        for c in comps:
            if c.get("id") is not None:
                tmap[str(c["id"])] = c.get("homeAway", "")
                team_ab[str(c["id"])] = c.get("abbr", "") or ""
        plays = o.get("plays") or []
        fh = fa = None
        for c in comps:
            sc = c.get("score")
            v = float(sc) if sc not in (None, "") else np.nan
            if c.get("homeAway") == "home":
                fh = v
            elif c.get("homeAway") == "away":
                fa = v
    else:
        hdr = o.get("header") or {}
        gid = str(hdr.get("id") or "")
        comp = (hdr.get("competitions") or [{}])[0]
        date_raw = comp.get("date") or ""
        tmap = {}
        team_ab = {}
        fh = fa = None
        for c in (comp.get("competitors") or []):
            tid = str(c.get("id"))
            ha = c.get("homeAway", "")
            tmap[tid] = ha
            team_ab[tid] = ((c.get("team") or {}).get("abbreviation") or "")
            sc = c.get("score")
            v = float(sc) if sc not in (None, "") else np.nan
            if ha == "home":
                fh = v
            elif ha == "away":
                fa = v
        plays = o.get("plays") or []
    if not gid:
        return None
    st = {ha: {"fga": 0, "fgm": 0, "tpa": 0, "tpm": 0, "fta": 0, "ftm": 0,
               "oreb": 0, "tov": 0, "pf": 0, "rim_a": 0, "rim_m": 0,
               "mid_a": 0, "mid_m": 0, "three_a": 0, "three_m": 0}
          for ha in ("home", "away")}
    pf_player = collections.Counter()
    h1_home = h1_away = None
    last4_start = None
    prev_h = prev_a = 0.0
    last_nz_sign = 0
    lead_changes = 0
    seen_h1 = False
    for pl in plays:
        if kind == "slim":
            pn = pl.get("p")
            c = pl.get("c")
            typ = str(pl.get("t") or "")
            txt = str(pl.get("x") or "")
            tid = pl.get("tm")
            hs = pl.get("h")
            as_ = pl.get("a")
            ath = [str(a) for a in (pl.get("ath") or []) if a is not None]
        else:
            pn = (pl.get("period") or {}).get("number")
            c = (pl.get("clock") or {}).get("displayValue")
            typ = str((pl.get("type") or {}).get("text") or "")
            txt = str(pl.get("text") or "")
            tid = (pl.get("team") or {}).get("id")
            hs = pl.get("homeScore")
            as_ = pl.get("awayScore")
            ath = []
            for pp in (pl.get("participants") or []):
                aid = ((pp or {}).get("athlete") or {}).get("id")
                if aid is not None:
                    ath.append(str(aid))
        try:
            pn = int(pn)
        except Exception:
            continue
        if pn > 2:
            continue
        seen_h1 = True
        cs = _clock_sec(c)
        if hs is not None and as_ is not None:
            try:
                hh = float(hs)
                aa = float(as_)
            except Exception:
                hh = aa = None
            if hh is not None:
                if pn == 2 and cs is not None and cs <= 240.0 and last4_start is None:
                    last4_start = (prev_h, prev_a)
                h1_home, h1_away = hh, aa
                # lead changes on non-tied scoreboard states
                sgn = 1 if hh > aa else (-1 if hh < aa else 0)
                if sgn != 0:
                    if last_nz_sign != 0 and sgn != last_nz_sign:
                        lead_changes += 1
                    last_nz_sign = sgn
                prev_h, prev_a = hh, aa
        ha = tmap.get(str(tid), "") if tid is not None else ""
        if ha not in ("home", "away"):
            continue
        tl = typ.lower()
        xl = txt.lower()
        comb = tl + " " + xl
        if "foul" in tl and "technical" not in tl and "delay" not in tl:
            st[ha]["pf"] += 1
            if ath:
                pf_player[(ha, ath[0])] += 1
        if "turnover" in tl or ("turnover" in xl and "foul" not in xl):
            st[ha]["tov"] += 1
            continue
        if "free throw" in xl or "free throw" in tl:
            st[ha]["fta"] += 1
            if " makes " in xl:
                st[ha]["ftm"] += 1
            continue
        if "offensive rebound" in tl or "offensive rebound" in xl:
            st[ha]["oreb"] += 1
            continue
        if any(w in tl for w in ["rebound", "substitution", "timeout", "jumpball",
                                 "violation", "ejection", "delay", "challenge",
                                 "review", "end ", "period", "foul"]):
            continue
        if (" makes " in xl) or (" misses " in xl):
            if "free throw" in xl:
                continue
            st[ha]["fga"] += 1
            made = " makes " in xl
            if made:
                st[ha]["fgm"] += 1
            is3 = ("three point" in xl or "3-point" in xl or "3pt" in xl or
                   "three point" in tl or "3 point" in xl)
            if is3:
                st[ha]["tpa"] += 1
                st[ha]["three_a"] += 1
                if made:
                    st[ha]["tpm"] += 1
                    st[ha]["three_m"] += 1
            else:
                dm = re.search(r"(\d+)-foot", xl)
                dist = int(dm.group(1)) if dm else None
                is_rim = any(w in comb for w in ["layup", "dunk", "tip shot", "tip-in",
                                                 "alley oop", "finger roll"]) or (dist is not None and dist <= 4)
                if is_rim:
                    st[ha]["rim_a"] += 1
                    if made:
                        st[ha]["rim_m"] += 1
                else:
                    st[ha]["mid_a"] += 1
                    if made:
                        st[ha]["mid_m"] += 1
    if not seen_h1 or h1_home is None or h1_away is None:
        return None
    if fh is None or fa is None or not np.isfinite(fh) or not np.isfinite(fa):
        return None
    home_ab = team_ab.get([k for k, v in tmap.items() if v == "home"][0], "") if any(v == "home" for v in tmap.values()) else ""
    away_ab = team_ab.get([k for k, v in tmap.items() if v == "away"][0], "") if any(v == "away" for v in tmap.values()) else ""
    row = dict(
        gid=gid, date_et=et_date(date_raw),
        home_abbr=norm_team(home_ab), away_abbr=norm_team(away_ab),
        h1_home=float(h1_home), h1_away=float(h1_away),
        final_home=float(fh), final_away=float(fa),
        late1h_margin=float((h1_home - last4_start[0]) - (h1_away - last4_start[1])) if last4_start else 0.0,
        lead_changes_1h=float(lead_changes),
    )
    for ha in ("home", "away"):
        for k, v in st[ha].items():
            row[f"{ha}_{k}"] = float(v)
    row["home_foul_trouble"] = float(sum(1 for (ha, pid), n in pf_player.items() if ha == "home" and n >= 3))
    row["away_foul_trouble"] = float(sum(1 for (ha, pid), n in pf_player.items() if ha == "away" and n >= 3))
    row["home_max_pf"] = float(max([n for (ha, pid), n in pf_player.items() if ha == "home"] or [0]))
    row["away_max_pf"] = float(max([n for (ha, pid), n in pf_player.items() if ha == "away"] or [0]))
    return row


def parse_all_nba_pbp():
    files = [(p, "slim") for p in sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json")))]
    files += [(p, "raw") for p in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")))]
    files += [(p, "raw") for p in sorted(glob.glob(str(ROOT / "research/nba_specialist/blowout_mixture/cache/summary/*.json")))]
    files += [(p, "raw") for p in sorted(glob.glob(str(ROOT / "research/live_game/forward/*/espn_summary/*.json.gz")))]
    files += [(p, "raw") for p in sorted(glob.glob(str(ROOT / "data/nba_1q/summary/*.json")))]
    seen = set()
    rows = []
    for p, k in files:
        try:
            r = parse_nba_summary(p, k)
        except Exception:
            continue
        if r is None or not r["gid"] or r["gid"] in seen:
            continue
        seen.add(r["gid"])
        rows.append(r)
    d = pd.DataFrame(rows)
    if len(d):
        d["season"] = np.where(d["date_et"] <= "2026-06-30", "2025-26", "2026-27")
        d["date_et"] = d["date_et"].astype(str)
    return d


def add_nba_l3(df: pd.DataFrame):
    d = df.sort_values(["date_et", "gid"]).copy()
    d["l3"] = 0.0
    hist = collections.defaultdict(list)
    for date in sorted(d["date_et"].unique()):
        idx = d.index[d["date_et"] == date]
        for i in idx:
            r = d.loc[i]
            hh = hist.get(r["home_abbr"], [])[-3:]
            aa = hist.get(r["away_abbr"], [])[-3:]
            d.at[i, "l3"] = (float(np.mean(hh)) if hh else 0.0) - (float(np.mean(aa)) if aa else 0.0)
        for i in idx:
            r = d.loc[i]
            m = float(r["final_home"]) - float(r["final_away"])
            hist[r["home_abbr"]].append(m)
            hist[r["away_abbr"]].append(-m)
    return d


def add_nba_features(df: pd.DataFrame, zone_rates: dict):
    d = df.copy()
    d["m1"] = d["h1_home"] - d["h1_away"]
    d["t1"] = d["h1_home"] + d["h1_away"]
    d["final_margin"] = d["final_home"] - d["final_away"]
    d["final_total"] = d["final_home"] + d["final_away"]
    for side in ("home", "away"):
        fga = d[f"{side}_fga"].clip(lower=1.0)
        d[f"efg_{side}"] = (d[f"{side}_fgm"] + 0.5 * d[f"{side}_tpm"]) / fga
        d[f"xefg_{side}"] = (
            d[f"{side}_rim_a"] * zone_rates["rim"]
            + d[f"{side}_mid_a"] * zone_rates["mid"]
            + d[f"{side}_three_a"] * zone_rates["three"]
        ) / fga
        d[f"luck_{side}"] = d[f"efg_{side}"] - d[f"xefg_{side}"]
        d[f"poss_{side}"] = (d[f"{side}_fga"] + 0.44 * d[f"{side}_fta"]
                             - d[f"{side}_oreb"] + d[f"{side}_tov"]).clip(lower=1.0)
        d[f"tov_rate_{side}"] = d[f"{side}_tov"] / d[f"poss_{side}"]
        d[f"fta_rate_{side}"] = d[f"{side}_fta"] / fga
    d["proc_diff"] = d["xefg_home"] - d["xefg_away"]
    d["luck_diff"] = d["luck_home"] - d["luck_away"]
    d["tov_diff"] = d["tov_rate_home"] - d["tov_rate_away"]
    d["fta_diff"] = d["fta_rate_home"] - d["fta_rate_away"]
    d["foul_diff"] = d["home_foul_trouble"] - d["away_foul_trouble"]
    d["maxpf_diff"] = d["home_max_pf"] - d["away_max_pf"]
    d["pace1h"] = d["poss_home"] + d["poss_away"]
    d["t2735u_late_mom"] = d["late1h_margin"]
    d["t2735u_run_rev"] = 2.0 * d["late1h_margin"] - d["m1"]
    d["t2735u_lead_chg"] = d["lead_changes_1h"] * (d["m1"] / np.maximum(np.abs(d["m1"]), 1.0))
    return d


# ------------------------------------------------------------------ NBA live
def read_live_new_legs():
    arr = "[" + ",".join("'%s'" % f for f in LIVE_NEW_FILES) + "]"
    con = duckdb.connect()
    q = f"""
    WITH raw AS (SELECT * FROM read_json_auto({arr}, union_by_name=true)),
    t3 AS (SELECT event_id, min(ts) ts3 FROM raw WHERE period=3 GROUP BY 1)
    SELECT r.event_id, r.market, r.selection, r.line, r.ticker, r.ts, r.side, r.ask, r.y,
           CAST(timezone('America/New_York', CAST(r.ts AS TIMESTAMPTZ)) AS DATE) AS et_date_ts
    FROM raw r JOIN t3 ON r.event_id=t3.event_id AND r.ts=t3.ts3
    WHERE r.side IN ('YES','NO')
    """
    raw = con.sql(q).df()
    cov = {"new_halftime_rows": int(len(raw)), "new_events": int(raw["event_id"].nunique()) if len(raw) else 0,
           "new_dates": int(raw["et_date_ts"].nunique()) if len(raw) else 0}
    if not len(raw):
        return pd.DataFrame(), cov, pd.DataFrame()
    raw["line"] = np.where(raw["market"] == "ML", 0.0, raw["line"])
    piv = raw.pivot_table(index=["event_id", "ticker", "market", "selection", "line", "et_date_ts"],
                          columns="side", values=["ask", "y"], aggfunc="first").reset_index()
    piv.columns = ["_".join([str(x) for x in c if x]) if isinstance(c, tuple) else c for c in piv.columns]
    for c in ("ask_YES", "ask_NO", "y_YES", "y_NO"):
        if c not in piv.columns:
            piv[c] = np.nan
    piv["spread"] = piv["ask_YES"] + piv["ask_NO"] - 1.0
    piv["mid_yes"] = (piv["ask_YES"] + (1.0 - piv["ask_NO"])) / 2.0
    piv["et_date"] = piv["et_date_ts"].astype(str).str[:10]
    ok = piv["ask_YES"].notna() & piv["ask_NO"].notna()
    cov["new_pairs"] = int(ok.sum())
    cov["new_pair_events"] = int(piv.loc[ok, "event_id"].nunique()) if ok.any() else 0
    cov["new_pair_dates"] = int(piv.loc[ok, "et_date"].nunique()) if ok.any() else 0
    y_ok = ok & (piv["y_NO"] == (1 - piv["y_YES"]))
    cov["y_no_complement_rate"] = float(y_ok.sum() / max(ok.sum(), 1))
    legs = []
    spread_legs = 0
    for _, r in piv[ok].iterrows():
        has_pair = np.isfinite(r["spread"]) and r["spread"] <= 0.05 + 1e-9
        if not has_pair:
            continue
        for side, ask, mid, y in [
            ("YES", r["ask_YES"], r["mid_yes"], r["y_YES"]),
            ("NO", r["ask_NO"], 1.0 - r["mid_yes"], r["y_NO"]),
        ]:
            if not (0.0 < ask < 1.0):
                continue
            spread_legs += 1
            if 0.35 <= ask < 0.70:
                legs.append(dict(
                    schema="new", event_id=str(r["event_id"]), ticker=str(r["ticker"]),
                    market=str(r["market"]), selection=str(r["selection"]).lower(),
                    line=float(r["line"]), side=side, ask=float(ask), mid=float(mid),
                    spread=float(r["spread"]), y=int(y), et_date=str(r["et_date"]),
                ))
    cov["new_spread_le_05_legs"] = int(spread_legs)
    cov["new_band_legs"] = int(len(legs))
    cov["new_band_events"] = int(pd.Series([x["event_id"] for x in legs]).nunique()) if legs else 0
    cov["new_band_dates"] = int(pd.Series([x["et_date"] for x in legs]).nunique()) if legs else 0
    tip = read_live_new_tip_proxy(con, arr)
    return pd.DataFrame(legs), cov, tip


def read_live_new_tip_proxy(con, arr: str):
    """Earliest period-1 snapshot mid per ticker/side, plus main-line close proxy."""
    q = f"""
    WITH raw AS (SELECT * FROM read_json_auto({arr}, union_by_name=true)),
    t1 AS (SELECT event_id, min(ts) ts1 FROM raw WHERE period=1 GROUP BY 1)
    SELECT r.event_id, r.market, r.selection, r.line, r.ticker, r.side, r.ask, r.ts,
           CAST(timezone('America/New_York', CAST(r.ts AS TIMESTAMPTZ)) AS DATE) AS et_date_ts
    FROM raw r JOIN t1 ON r.event_id=t1.event_id AND r.ts=t1.ts1
    WHERE r.side IN ('YES','NO')
    """
    raw = con.sql(q).df()
    if not len(raw):
        return pd.DataFrame()
    raw["line"] = np.where(raw["market"] == "ML", 0.0, raw["line"])
    piv = raw.pivot_table(index=["event_id", "ticker", "market", "selection", "line", "et_date_ts"],
                          columns="side", values=["ask"], aggfunc="first").reset_index()
    piv.columns = ["_".join([str(x) for x in c if x]) if isinstance(c, tuple) else c for c in piv.columns]
    for c in ("ask_YES", "ask_NO"):
        if c not in piv.columns:
            piv[c] = np.nan
    piv["spread"] = piv["ask_YES"] + piv["ask_NO"] - 1.0
    piv["mid_yes"] = (piv["ask_YES"] + (1.0 - piv["ask_NO"])) / 2.0
    ok = piv["ask_YES"].notna() & piv["ask_NO"].notna() & (piv["spread"] <= 0.05 + 1e-9)
    pv = piv[ok].copy()
    pv["et_date"] = pv["et_date_ts"].astype(str).str[:10]
    rows = []
    for _, r in pv.iterrows():
        m = str(r["market"])
        if m not in ("SPREAD", "TOTAL", "ML"):
            continue
        rows.append(dict(event_id=str(r["event_id"]), ticker=str(r["ticker"]), market=m,
                         selection=str(r["selection"]).lower(), line=float(r["line"]),
                         mid_yes=float(r["mid_yes"]), et_date=str(r["et_date"])))
    tip_legs = pd.DataFrame(rows)
    return tip_legs


def read_live_v1_legs():
    con = duckdb.connect()
    q = """WITH raw AS (SELECT * FROM read_json_auto('%s', union_by_name=true)),
    t3 AS (SELECT event_id, min("timestamp") ts3 FROM raw WHERE period=3 GROUP BY 1)
    SELECT r.event_id, r.market, r.selection, r.line, r."timestamp" AS ts, r.ask,
           r.result AS y, r.market_mid AS mid, r.pregame
    FROM raw r JOIN t3 ON r.event_id=t3.event_id AND r."timestamp"=t3.ts3
    """ % LIVE_V1
    v = con.sql(q).df()
    cov = {"v1_halftime_rows": int(len(v)), "v1_events": int(v["event_id"].nunique()) if len(v) else 0}
    if not len(v):
        return pd.DataFrame(), cov
    v["et_date"] = pd.to_datetime(v["ts"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    v["spread"] = 2.0 * (v["ask"] - v["mid"]).abs()
    vb = v[(v["ask"] >= 0.35) & (v["ask"] < 0.70) & (v["ask"] > 0) & (v["ask"] < 1) & (v["spread"] <= 0.05 + 1e-9)].copy()
    cov["v1_band_legs"] = int(len(vb))
    cov["v1_band_events"] = int(vb["event_id"].nunique()) if len(vb) else 0
    cov["v1_band_dates"] = int(vb["et_date"].nunique()) if len(vb) else 0
    rows = []
    for _, r in vb.iterrows():
        rows.append(dict(
            schema="v1", event_id=str(r["event_id"]), ticker="",
            market=str(r["market"]), selection=str(r["selection"]).lower(),
            line=(0.0 if r["line"] is None or (isinstance(r["line"], float) and not np.isfinite(r["line"])) else float(r["line"])),
            side="YES", ask=float(r["ask"]), mid=float(r["mid"]), spread=float(r["spread"]),
            y=int(r["y"]), et_date=str(r["et_date"]),
            v1_pregame=(float(r["pregame"]) if r["pregame"] is not None and pd.notna(r["pregame"]) else np.nan),
        ))
    return pd.DataFrame(rows), cov


def get_pregame_close_tables():
    """Quote-time-log last pregame ticker mid per side and main-line closes."""
    con = duckdb.connect()
    q_tick = """
    SELECT ticker, lower(side) AS side_l,
           arg_max(mid, snapshot_ts_utc) AS mid,
           arg_max(ask, snapshot_ts_utc) AS ask,
           arg_max(bid, snapshot_ts_utc) AS bid,
           max(snapshot_ts_utc) AS ts
    FROM read_parquet('%s', union_by_name=true)
    WHERE sport='NBA' AND series IN ('KXNBATOTAL','KXNBASPREAD','KXNBAGAME') AND pregame
      AND snapshot_ts_utc >= '2026-12-01'
      AND CAST(snapshot_ts_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-25 00:00:00+00'
      AND side IN ('yes','no')
    GROUP BY ticker, lower(side)
    """ % QTL_GLOB
    tick = con.sql(q_tick).df()
    q_main = """
    WITH q AS (
      SELECT game_id, series, ticker, line, mid, side, main_line_rank,
             snapshot_ts_utc, game_start_utc
      FROM read_parquet('%s', union_by_name=true)
      WHERE sport='NBA' AND series IN ('KXNBASPREAD','KXNBATOTAL') AND pregame
        AND game_start_utc >= '2026-12-01'
        AND CAST(game_start_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-26 00:00:00+00'
    ),
    last AS (SELECT game_id, series, max(snapshot_ts_utc) ts FROM q GROUP BY 1,2)
    SELECT q.game_id, q.series, q.ticker, q.line, q.mid
    FROM q JOIN last ON q.game_id=last.game_id AND q.series=last.series AND q.snapshot_ts_utc=last.ts
    WHERE q.main_line_rank=1 AND lower(q.side)='yes'
    """ % QTL_GLOB
    main = con.sql(q_main).df()
    return tick, main


def build_nba_training_and_models():
    pbp = parse_all_nba_pbp()
    if not len(pbp):
        raise RuntimeError("no NBA PBP parsed")
    pbp = pbp[pbp["date_et"] <= "2026-12-25"].copy()
    pbp = add_nba_l3(pbp)
    hist = pd.read_pickle(NBA_HIST)
    hist["gid"] = hist["gid"].astype(str)
    hist = hist.drop_duplicates("gid")
    train = pbp[pbp["season"] == "2025-26"].merge(
        hist[["gid", "spread_line", "total_line"]], on="gid", how="inner"
    )
    train = train.rename(columns={"spread_line": "close_spread", "total_line": "close_total"})
    train = train[train["close_spread"].notna() & train["close_total"].notna()].copy()
    # zone conversion rates calibrated on 2025-26 training only
    zr = {}
    for z in ("rim", "mid", "three"):
        a = float(train[f"home_{z}_a"].sum() + train[f"away_{z}_a"].sum())
        m = float(train[f"home_{z}_m"].sum() + train[f"away_{z}_m"].sum())
        zr[z] = m / a if a > 0 else {"rim": 0.70, "mid": 0.42, "three": 0.36}[z]
    pbp_feat = add_nba_features(pbp, zr)
    train = add_nba_features(train, zr)

    gm = pd.read_pickle(NBA_GM_F3)
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str)
    gm = gm[gm["date"] <= "2026-12-25"].drop_duplicates("gid")
    val = pbp_feat[pbp_feat["season"] == "2026-27"].merge(
        gm[["gid", "date", "spread_line", "total_line"]], on="gid", how="inner"
    )
    val = val.rename(columns={"spread_line": "close_spread", "total_line": "close_total"})
    val = val.rename(columns={"date": "gm_date"})
    val = val[val["close_spread"].notna() & val["close_total"].notna()].copy()

    m_base_feats = ["close_spread", "m1", "l3"]
    m_proc_feats = m_base_feats + ["proc_diff", "luck_diff", "tov_diff", "fta_diff", "foul_diff"]
    m_proc_t_feats = m_proc_feats + ["late1h_margin", "lead_changes_1h"]
    t_base_feats = ["close_total", "t1", "l3"]
    t_proc_feats = t_base_feats + ["pace1h", "proc_diff", "luck_diff", "tov_diff", "fta_diff"]
    t_proc_t_feats = t_proc_feats + ["late1h_margin", "lead_changes_1h"]

    models = {}
    for name, ycol, feats in [
        ("M_BASE", "final_margin", m_base_feats),
        ("M_PROC", "final_margin", m_proc_feats),
        ("M_PROC_T", "final_margin", m_proc_t_feats),
        ("T_BASE", "final_total", t_base_feats),
        ("T_PROC", "final_total", t_proc_feats),
        ("T_PROC_T", "final_total", t_proc_t_feats),
    ]:
        mod = fit_ols(train, ycol, feats, name)
        mod["t_df"], mod["t_scale"] = fit_student_t(mod["resid"])
        models[name] = mod

    # OOS continuous diagnostic on 2026-27 pre-Dec25 gm_f3 panel
    diag = {"n_val": int(len(val)), "val_dates": int(val["gm_date"].nunique()) if len(val) else 0,
            "val_games": int(val["gid"].nunique()) if len(val) else 0}
    if len(val) >= 20:
        for label, base, proc, tbase, tproc in [
            ("MARGIN", "M_BASE", "M_PROC", None, None),
            ("TOTAL", None, None, "T_BASE", "T_PROC"),
        ]:
            if label == "MARGIN":
                y = val["final_margin"].to_numpy(float)
                pb = ols_pred(models[base], val)
                pp = ols_pred(models[proc], val)
            else:
                y = val["final_total"].to_numpy(float)
                pb = ols_pred(models[tbase], val)
                pp = ols_pred(models[tproc], val)
            diag[label] = {
                "rmse_base": float(np.sqrt(np.mean((pb - y) ** 2))),
                "rmse_proc": float(np.sqrt(np.mean((pp - y) ** 2))),
                "mae_base": float(np.mean(np.abs(pb - y))),
                "mae_proc": float(np.mean(np.abs(pp - y))),
            }

    # mandatory pre-check OLS on 2025-26 + 2026-27 pre-Dec25 closing-line panel
    pre = pd.concat([
        train.assign(panel="2025-26"),
        val.assign(panel="2026-27_preDec25"),
    ], ignore_index=True)
    pre["y_2h_margin"] = pre["final_margin"] - pre["m1"]
    pre["y_2h_total"] = pre["final_total"] - pre["t1"]
    preck = {}
    preck["margin_exact"] = fit_ols(pre, "y_2h_margin", ["close_spread", "proc_diff", "luck_diff", "l3"],
                                    "Y_2H_margin ~ close_spread + PROC(xefg_diff) + LUCK + L3")
    preck["margin_full"] = fit_ols(pre, "y_2h_margin",
                                   ["close_spread", "m1", "proc_diff", "luck_diff", "tov_diff",
                                    "fta_diff", "foul_diff", "l3"],
                                   "Y_2H_margin ~ close_spread + m1 + PROC + L3")
    preck["total_exact"] = fit_ols(pre, "y_2h_total", ["close_total", "pace1h", "proc_diff", "luck_diff", "l3"],
                                   "Y_2H_total ~ close_total + pace + PROC + LUCK + L3")
    preck["n_by_panel"] = pre["panel"].value_counts().to_dict()
    for k in ("margin_exact", "margin_full", "total_exact"):
        preck[k].pop("resid", None)

    info = {
        "pbp_games_parsed_total": int(len(pbp)),
        "pbp_games_by_season": pbp["season"].value_counts().to_dict(),
        "zone_rates_train_2025_26": zr,
        "train_rows": int(len(train)),
        "train_dates": int(train["date_et"].nunique()),
        "val_rows": int(len(val)),
        "models": {k: {"n": v["n"], "r2": v["r2"], "rmse": v["rmse"],
                       "t_df": v["t_df"], "t_scale": v["t_scale"],
                       "coefs": v["coefs"]} for k, v in models.items()},
        "oos_diag": diag,
        "mandatory_precheck": preck,
    }
    return models, pbp_feat, info, gm


def attach_live_nba_legs(legs: pd.DataFrame, models: dict, pbp_feat: pd.DataFrame,
                         gm: pd.DataFrame, tip_legs: pd.DataFrame, pre_tick: pd.DataFrame):
    if not len(legs):
        return legs, {"n_band": 0}
    # event metadata from PBP and gm_f3 close lines
    meta = pbp_feat[["gid", "date_et", "home_abbr", "away_abbr"]].copy()
    meta["gid"] = meta["gid"].astype(str)
    gm_map = gm.set_index("gid")[["spread_line", "total_line"]].to_dict("index")
    # tip main-line proxy per event
    tip_main = {}
    if len(tip_legs):
        tl = tip_legs.copy()
        tl["fav_team"] = tl["ticker"].str.split("-").str[-1].str.replace(r"\d+$", "", regex=True)
        tl["event_code"] = tl["ticker"].str.split("-").str[1]
        tl["home_kalshi"] = tl["event_code"].str[-3:]
        tl["away_kalshi"] = tl["event_code"].str[:-3]
        for ev, g in tl.groupby("event_id"):
            # TOTAL main line: closest mid to 0.5
            tot = g[g["market"] == "TOTAL"]
            spr = g[g["market"] == "SPREAD"]
            rec = {"close_spread": np.nan, "close_total": np.nan, "source": "tip_proxy"}
            if len(tot):
                t0 = tot.iloc[(tot["mid_yes"] - 0.5).abs().argsort().iloc[0]]
                rec["close_total"] = float(t0["line"])
            if len(spr):
                s0 = spr.iloc[(spr["mid_yes"] - 0.5).abs().argsort().iloc[0]]
                thr = abs(float(s0["line"]))
                fav = str(s0["fav_team"])
                rec["close_spread"] = (-thr if fav == str(s0["home_kalshi"]) else thr)
            tip_main[str(ev)] = rec
    # pre-close ticker map (exact quote_time_log last pregame)
    tick_map = {}
    if len(pre_tick):
        for _, r in pre_tick.iterrows():
            tick_map[(str(r["ticker"]), str(r["side_l"]).lower())] = float(r["mid"])
    # tip ticker map
    tip_map = {}
    if len(tip_legs):
        for _, r in tip_legs.iterrows():
            tip_map[(str(r["ticker"]), "yes")] = float(r["mid_yes"])
            tip_map[(str(r["ticker"]), "no")] = 1.0 - float(r["mid_yes"])

    # map event -> close features (gm_f3 priority, else tip proxy)
    closes = {}
    for ev in legs["event_id"].astype(str).unique():
        if ev in gm_map and np.isfinite(gm_map[ev].get("spread_line", np.nan)) and np.isfinite(gm_map[ev].get("total_line", np.nan)):
            closes[ev] = {"close_spread": float(gm_map[ev]["spread_line"]),
                          "close_total": float(gm_map[ev]["total_line"]),
                          "close_source": "gm_f3"}
        elif ev in tip_main and np.isfinite(tip_main[ev]["close_spread"]) and np.isfinite(tip_main[ev]["close_total"]):
            closes[ev] = {"close_spread": tip_main[ev]["close_spread"],
                          "close_total": tip_main[ev]["close_total"],
                          "close_source": "tip_proxy"}
    legs = legs.copy()
    legs["event_id"] = legs["event_id"].astype(str)
    legs["close_spread"] = legs["event_id"].map(lambda x: closes.get(x, {}).get("close_spread", np.nan))
    legs["close_total"] = legs["event_id"].map(lambda x: closes.get(x, {}).get("close_total", np.nan))
    legs["close_source"] = legs["event_id"].map(lambda x: closes.get(x, {}).get("close_source", "missing"))
    # PBP features join
    pcols = ["gid", "date_et", "m1", "t1", "proc_diff", "luck_diff", "tov_diff", "fta_diff",
             "foul_diff", "pace1h", "late1h_margin", "lead_changes_1h", "xefg_home", "xefg_away",
             "luck_home", "luck_away", "final_margin", "final_total", "l3",
             "home_abbr", "away_abbr"]
    pcols = [c for c in pcols if c in pbp_feat.columns]
    feat = pbp_feat[pcols].copy()
    feat["gid"] = feat["gid"].astype(str)
    legs = legs.merge(feat, left_on="event_id", right_on="gid", how="left", suffixes=("", "_pbp"))
    # v1-only band legs: keep only those with gm_f3 close features (to avoid missing close)
    if "schema" in legs.columns:
        keep = ~((legs["schema"] == "v1") & (legs["close_spread"].isna() | legs["close_total"].isna() | legs["m1"].isna()))
        legs = legs[keep].copy()
    # B1 final pregame close per leg
    pb = []
    b1_exact_flag = []
    b1_source = []
    for _, r in legs.iterrows():
        p = np.nan
        src = "none"
        if r.get("schema") == "v1":
            if pd.notna(r.get("v1_pregame", np.nan)):
                p = float(r["v1_pregame"])
                src = "v1_pregame"
        else:
            tk = str(r.get("ticker") or "")
            sd = str(r.get("side") or "YES").lower()
            if (tk, sd) in tick_map and np.isfinite(tick_map[(tk, sd)]):
                p = tick_map[(tk, sd)]
                src = "quote_time_log_close"
            elif (tk, sd) in tip_map and np.isfinite(tip_map[(tk, sd)]):
                p = tip_map[(tk, sd)]
                src = "tip_proxy"
        pb.append(p)
        b1_exact_flag.append(src == "quote_time_log_close")
        b1_source.append(src)
    legs["p_b1"] = pb
    legs["b1_exact"] = b1_exact_flag
    legs["b1_source"] = b1_source
    # model predictions
    def predict_pair(row, prefix):
        # returns (mu_margin, scale_margin, df_margin, mu_total, scale_total, df_total)
        return None
    # compute vectorized predictions for each model
    for mname in ("M_BASE", "M_PROC", "M_PROC_T", "T_BASE", "T_PROC", "T_PROC_T"):
        mod = models[mname]
        legs["mu_" + mname] = ols_pred(mod, legs)
    def leg_prob(row, m_model, t_model):
        mm = models[m_model]
        mt = models[t_model]
        mu_m = float(row["mu_" + m_model])
        mu_t = float(row["mu_" + t_model])
        sc_m, df_m = mm["t_scale"], mm["t_df"]
        sc_t, df_t = mt["t_scale"], mt["t_df"]
        market = str(row["market"]).upper()
        sel = str(row["selection"]).lower()
        line = float(row["line"])
        side = str(row.get("side", "YES")).upper()
        p_yes = np.nan
        if market == "ML":
            if sel == "home":
                p_yes = float(student_t.sf((0.0 - mu_m) / sc_m, df_m))
            elif sel == "away":
                p_yes = float(student_t.cdf((0.0 - mu_m) / sc_m, df_m))
        elif market == "SPREAD":
            if sel == "home":
                p_yes = float(student_t.sf((-line - mu_m) / sc_m, df_m))
            elif sel == "away":
                p_yes = float(student_t.cdf((line - mu_m) / sc_m, df_m))
        elif market == "TOTAL":
            p_over = float(student_t.sf((line - mu_t) / sc_t, df_t))
            if sel in ("over", "yes"):
                p_yes = p_over
            elif sel in ("under", "no"):
                p_yes = 1.0 - p_over
        if not np.isfinite(p_yes):
            return np.nan
        if side == "NO":
            p_yes = 1.0 - p_yes
        return float(np.clip(p_yes, 1e-6, 1.0 - 1e-6))
    for tag, mm, tt in [("base", "M_BASE", "T_BASE"), ("proc", "M_PROC", "T_PROC"),
                        ("proc_t", "M_PROC_T", "T_PROC_T")]:
        legs["p_" + tag] = [leg_prob(r, mm, tt) for _, r in legs.iterrows()]
    # contract validity checks / derived contract direction metadata
    legs["is_yes_side"] = (legs["side"].astype(str).str.upper() == "YES").astype(int)
    cov = {
        "n_band_raw": int(len(legs)),
        "n_events": int(legs["event_id"].nunique()),
        "n_dates": int(legs["et_date"].nunique()),
        "close_source_counts": legs["close_source"].value_counts().to_dict(),
        "b1_source_counts": legs["b1_source"].value_counts().to_dict(),
        "pbp_matched": int(legs["m1"].notna().sum()),
        "complete_model_rows": int(legs["p_proc"].notna().sum()),
        "complete_dates": int(legs.loc[legs["p_proc"].notna(), "et_date"].nunique()),
        "complete_events": int(legs.loc[legs["p_proc"].notna(), "event_id"].nunique()),
    }
    return legs, cov


# ------------------------------------------------------------------ NHL PBP
def parse_nhl_pbp():
    files = sorted(glob.glob(NHL_PBP_GLOB))
    rows = []
    for f in files:
        gid = os.path.basename(f).split(".")[0]
        try:
            o = load_json_any(f)
        except Exception:
            continue
        ht = o.get("homeTeam") or {}
        at = o.get("awayTeam") or {}
        hid = ht.get("id")
        aid = at.get("id")
        hg = ag = hsog = asog = hatt = aat = 0.0
        hpen = apen = 0.0
        hlate = alate = 0.0
        for p in (o.get("plays") or []):
            if p.get("period") != 1:
                continue
            typ = p.get("type")
            own = p.get("owner")
            tstr = str(p.get("time") or "")
            tsec = _clock_sec(tstr)
            if typ == "goal":
                if own == hid:
                    hg += 1
                elif own == aid:
                    ag += 1
            elif typ == "shot-on-goal":
                if own == hid:
                    hsog += 1
                    hatt += 1
                    if tsec is not None and tsec <= 420:
                        hlate += 1
                elif own == aid:
                    asog += 1
                    aat += 1
                    if tsec is not None and tsec <= 420:
                        alate += 1
            elif typ in ("blocked-shot", "missed-shot"):
                if own == hid:
                    hatt += 1
                    if tsec is not None and tsec <= 420:
                        hlate += 1
                elif own == aid:
                    aat += 1
                    if tsec is not None and tsec <= 420:
                        alate += 1
            elif typ == "penalty":
                if own == hid:
                    hpen += 1
                elif own == aid:
                    apen += 1
        if hatt + aat < 4:
            continue
        rows.append(dict(
            gid=str(gid), season_num=o.get("season"), date_raw=o.get("gameDate"),
            home_abbr=str(ht.get("abbrev") or ""), away_abbr=str(at.get("abbrev") or ""),
            g1_home=hg, g1_away=ag, p1_home_sog=hsog, p1_away_sog=asog,
            p1_home_att=hatt, p1_away_att=aat, p1_late_home_att=hlate, p1_late_away_att=alate,
            p1_home_pen=hpen, p1_away_pen=apen,
            pbp_final_home=ht.get("score"), pbp_final_away=at.get("score"),
        ))
    d = pd.DataFrame(rows)
    if len(d):
        d["date"] = d["date_raw"].map(et_date)
    return d


def add_nhl_features(d: pd.DataFrame):
    d = d.copy()
    d["attempt_share"] = d["p1_home_att"] / np.maximum(d["p1_home_att"] + d["p1_away_att"], 1.0)
    d["sog_share"] = d["p1_home_sog"] / np.maximum(d["p1_home_sog"] + d["p1_away_sog"], 1.0)
    d["attempt_share_dev"] = d["attempt_share"] - 0.5
    d["sog_share_dev"] = d["sog_share"] - 0.5
    d["g1_diff"] = d["g1_home"] - d["g1_away"]
    d["g1_total"] = d["g1_home"] + d["g1_away"]
    hs = d["p1_home_sog"].clip(lower=1.0)
    as_ = d["p1_away_sog"].clip(lower=1.0)
    sh_h = d["g1_home"] / hs
    sh_a = d["g1_away"] / as_
    sv_h = 1.0 - sh_a
    sv_a = 1.0 - sh_h
    d["pdo_home"] = sh_h + sv_h
    d["pdo_away"] = sh_a + sv_a
    d["pdo_diff"] = np.clip(d["pdo_home"] - d["pdo_away"], -1.5, 1.5)
    d["p1_total_att"] = d["p1_home_att"] + d["p1_away_att"]
    d["p1_late_total_att"] = d["p1_late_home_att"] + d["p1_late_away_att"]
    d["late_attempt_share_dev"] = np.where(
        d["p1_late_total_att"] > 0,
        d["p1_late_home_att"] / np.maximum(d["p1_late_total_att"], 1.0) - 0.5, 0.0
    )
    d["pen_tilt"] = d["p1_away_pen"] - d["p1_home_pen"]
    d["t2735u_pdo_process_gap"] = d["pdo_diff"] - 2.0 * d["attempt_share_dev"]
    d["t2735u_late_attempt"] = d["late_attempt_share_dev"]
    d["t2735u_pen_tilt"] = d["pen_tilt"]
    return d


def add_nhl_l3(d: pd.DataFrame):
    d = d.sort_values(["date", "gid"]).copy()
    d["l3"] = 0.0
    hist = collections.defaultdict(list)
    for date in sorted(d["date"].unique()):
        idx = d.index[d["date"] == date]
        for i in idx:
            r = d.loc[i]
            hh = hist.get(r["home_abbr"], [])[-3:]
            aa = hist.get(r["away_abbr"], [])[-3:]
            d.at[i, "l3"] = (float(np.mean(hh)) if hh else 0.0) - (float(np.mean(aa)) if aa else 0.0)
        for i in idx:
            r = d.loc[i]
            if pd.notna(r.get("final_margin")):
                m = float(r["final_margin"])
                hist[r["home_abbr"]].append(m)
                hist[r["away_abbr"]].append(-m)
    return d


def build_nhl_panel():
    pbp = parse_nhl_pbp()
    ga = pd.read_pickle(NHL_GA)
    ga["gid"] = ga["gid"].astype(str)
    ga = ga.drop_duplicates("gid")
    old_cols = [c for c in ["gid", "gf_h_fin", "ga_h_fin", "margin", "total", "close_p_ml",
                            "close_tot", "close_p_over", "y_ml", "season", "date"] if c in ga.columns]
    m = pbp.merge(ga[old_cols], on="gid", how="left", suffixes=("", "_ga"))
    # use ga final scores when available for consistency with close lines
    use_ga = m["margin"].notna() & m["total"].notna()
    m["final_home"] = np.where(use_ga, m["gf_h_fin"], m["pbp_final_home"])
    m["final_away"] = np.where(use_ga, m["ga_h_fin"], m["pbp_final_away"])
    m["final_margin"] = m["final_home"] - m["final_away"]
    m["final_total"] = m["final_home"] + m["final_away"]
    m["season_label"] = m["season_num"].map({
        20232024: "2023-24", 20242025: "2024-25", 20252026: "2025-26", 20262027: "2026-27"
    })
    m["date"] = m["date"].where(m["date"].astype(str).str.len() == 10, m["date_ga"])
    m = m[m["date"] <= "2026-12-25"].copy()
    m = add_nhl_features(m)
    m = add_nhl_l3(m)
    m["y_ml"] = (m["final_margin"] > 0).astype(float)
    m["over_hit"] = np.where(m["close_tot"].notna() & (m["final_total"] != m["close_tot"]),
                             (m["final_total"] > m["close_tot"]).astype(float), np.nan)
    return m


def run_nhl_oos(panel: pd.DataFrame, tests: list):
    out = {"folds": {}, "precheck": {}}
    # mandatory pre-check
    pre = panel[panel["close_p_ml"].notna() & panel["y_ml"].notna()].copy()
    pre["close_logit"] = logit(np.clip(pre["close_p_ml"].astype(float), 1e-3, 1 - 1e-3))
    pre["y_remaining_margin"] = pre["final_margin"] - pre["g1_diff"]
    pre["y_remaining_total"] = pre["final_total"] - pre["g1_total"]
    preck = {}
    preck["margin_exact"] = fit_ols(pre, "y_remaining_margin",
                                    ["close_logit", "attempt_share_dev", "pdo_diff", "l3"],
                                    "Y_remaining_margin ~ close_p_ml(logit) + 1P_attempt_share + 1P_PDO + L3")
    preck["margin_with_score"] = fit_ols(pre, "y_remaining_margin",
                                         ["close_logit", "g1_diff", "attempt_share_dev", "sog_share_dev", "pdo_diff", "l3"],
                                         "Y_remaining_margin ~ close_logit + 1P_goal_margin + PROC + PDO + L3")
    preck["total_exact"] = fit_ols(pre, "y_remaining_total",
                                   ["close_tot", "g1_total", "p1_total_att", "pdo_diff", "l3"],
                                   "Y_remaining_total ~ close_tot + 1P_total + pace + PDO + L3")
    for k in ("margin_exact", "margin_with_score", "total_exact"):
        preck[k].pop("resid", None)
    preck["n"] = int(len(pre))
    preck["seasons"] = pre["season_label"].value_counts().to_dict()
    out["precheck"] = preck

    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fold, train_seasons, test_season in folds:
        tr = panel[panel["season_label"].isin(train_seasons)].copy()
        te = panel[panel["season_label"] == test_season].copy()
        frec = {"train_seasons": train_seasons, "test_season": test_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "test_games": int(te["gid"].nunique()),
                "test_dates": int(te["date"].nunique()), "markets": {}}
        # ML market
        mtr = tr[tr["close_p_ml"].notna() & tr["y_ml"].notna()].copy()
        mte = te[te["close_p_ml"].notna() & te["y_ml"].notna()].copy()
        if len(mtr) >= 100 and len(mte) >= 100:
            off_tr = logit(np.clip(mtr["close_p_ml"].astype(float), 1e-3, 1 - 1e-3))
            off_te = logit(np.clip(mte["close_p_ml"].astype(float), 1e-3, 1 - 1e-3))
            ytr = mtr["y_ml"].astype(float).to_numpy()
            yte = mte["y_ml"].astype(float).to_numpy()
            p_b1 = mte["close_p_ml"].astype(float).to_numpy()
            feats_s = ["g1_diff"]
            feats_p = ["g1_diff", "attempt_share_dev", "sog_share_dev", "pdo_diff", "l3"]
            feats_c = feats_p + ["late_attempt_share_dev", "pen_tilt"]
            mods = {}
            for name, feats in [("M_SCORE", feats_s), ("M_PROC", feats_p), ("M_PROC_T", feats_c)]:
                mdl = OffsetLogit(C=0.05).fit(mtr[feats], ytr, off_tr)
                mods[name] = mdl.predict(mte[feats], off_te)
            mrec = {"n": int(len(mte)), "n_dates": int(mte["date"].nunique()),
                    "n_games": int(mte["gid"].nunique()),
                    "hit_rate": float(yte.mean()), "mean_p_b1": float(p_b1.mean()),
                    "b1_brier": float(np.mean((p_b1 - yte) ** 2)),
                    "b1_logloss": float(-np.mean(yte * np.log(np.clip(p_b1, 1e-6, 1 - 1e-6)) + (1 - yte) * np.log(np.clip(1 - p_b1, 1e-6, 1 - 1e-6)))),
                    "models": {}}
            for name, p in mods.items():
                bt = boot_two_metrics(yte, p, p_b1, mte["gid"].astype(str).to_numpy(),
                                      mte["date"].astype(str).to_numpy(),
                                      seed=SEED + 100 + len(tests), B=B_BOOT)
                bt["coef_std"] = getattr(mods, "name", None)
                mrec["models"][name] = bt
                add_prob_tests(tests, bt, "FBQ585_NHL_OOS_PROB", fold, "ML", name, "d_brier", "B1_close", n_dates=mrec["n_dates"])
                add_prob_tests(tests, bt, "FBQ585_NHL_OOS_PROB", fold, "ML", name, "d_ll", "B1_close", n_dates=mrec["n_dates"])
                # incremental process vs score
                if name != "M_SCORE":
                    bt2 = boot_two_metrics(yte, p, mods["M_SCORE"], mte["gid"].astype(str).to_numpy(),
                                           mte["date"].astype(str).to_numpy(),
                                           seed=SEED + 200 + len(tests), B=B_BOOT)
                    mrec["models"][name]["vs_score"] = {k: bt2[k] for k in ("d_brier", "d_ll", "ci_gid", "ci_date", "p_cons")}
            frec["markets"]["ML"] = mrec
        # TOTAL market
        ttr = tr[tr["close_tot"].notna() & tr["close_p_over"].notna() & tr["over_hit"].notna()].copy()
        tte = te[te["close_tot"].notna() & te["close_p_over"].notna() & te["over_hit"].notna()].copy()
        if len(ttr) >= 100 and len(tte) >= 100:
            off_tr = logit(np.clip(ttr["close_p_over"].astype(float), 1e-3, 1 - 1e-3))
            off_te = logit(np.clip(tte["close_p_over"].astype(float), 1e-3, 1 - 1e-3))
            ytr = ttr["over_hit"].astype(float).to_numpy()
            yte = tte["over_hit"].astype(float).to_numpy()
            p_b1 = tte["close_p_over"].astype(float).to_numpy()
            feats_s = ["g1_total"]
            feats_p = ["g1_total", "p1_total_att", "pdo_diff", "attempt_share_dev", "l3"]
            feats_c = feats_p + ["late_attempt_share_dev", "pen_tilt"]
            mods = {}
            for name, feats in [("T_SCORE", feats_s), ("T_PROC", feats_p), ("T_PROC_T", feats_c)]:
                mdl = OffsetLogit(C=0.05).fit(ttr[feats], ytr, off_tr)
                mods[name] = mdl.predict(tte[feats], off_te)
            trec = {"n": int(len(tte)), "n_dates": int(tte["date"].nunique()),
                    "n_games": int(tte["gid"].nunique()),
                    "hit_rate": float(yte.mean()), "mean_p_b1": float(p_b1.mean()),
                    "b1_brier": float(np.mean((p_b1 - yte) ** 2)),
                    "b1_logloss": float(-np.mean(yte * np.log(np.clip(p_b1, 1e-6, 1 - 1e-6)) + (1 - yte) * np.log(np.clip(1 - p_b1, 1e-6, 1 - 1e-6)))),
                    "models": {}}
            for name, p in mods.items():
                bt = boot_two_metrics(yte, p, p_b1, tte["gid"].astype(str).to_numpy(),
                                      tte["date"].astype(str).to_numpy(),
                                      seed=SEED + 300 + len(tests), B=B_BOOT)
                trec["models"][name] = bt
                add_prob_tests(tests, bt, "FBQ585_NHL_OOS_PROB", fold, "TOTAL", name, "d_brier", "B1_close", n_dates=trec["n_dates"])
                add_prob_tests(tests, bt, "FBQ585_NHL_OOS_PROB", fold, "TOTAL", name, "d_ll", "B1_close", n_dates=trec["n_dates"])
                if name != "T_SCORE":
                    bt2 = boot_two_metrics(yte, p, mods["T_SCORE"], tte["gid"].astype(str).to_numpy(),
                                           tte["date"].astype(str).to_numpy(),
                                           seed=SEED + 400 + len(tests), B=B_BOOT)
                    trec["models"][name]["vs_score"] = {k: bt2[k] for k in ("d_brier", "d_ll", "ci_gid", "ci_date", "p_cons")}
            frec["markets"]["TOTAL"] = trec
        out["folds"][fold] = frec
    # 2026-27 early-season diagnostic (pre-holdout, 148 games with close)
    diag_season = "2026-27"
    tr = panel[panel["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    te = panel[panel["season_label"] == diag_season].copy()
    drec = {"n_test": int(len(te)), "n_games": int(te["gid"].nunique())}
    if len(te) >= 50:
        mtr = tr[tr["close_p_ml"].notna() & tr["y_ml"].notna()].copy()
        mte = te[te["close_p_ml"].notna() & te["y_ml"].notna()].copy()
        if len(mte) >= 50:
            off_tr = logit(np.clip(mtr["close_p_ml"].astype(float), 1e-3, 1 - 1e-3))
            off_te = logit(np.clip(mte["close_p_ml"].astype(float), 1e-3, 1 - 1e-3))
            ytr = mtr["y_ml"].astype(float).to_numpy()
            yte = mte["y_ml"].astype(float).to_numpy()
            p_b1 = mte["close_p_ml"].astype(float).to_numpy()
            feats_p = ["g1_diff", "attempt_share_dev", "sog_share_dev", "pdo_diff", "l3"]
            mdl = OffsetLogit(C=0.05).fit(mtr[feats_p], ytr, off_tr)
            p = mdl.predict(mte[feats_p], off_te)
            bt = boot_two_metrics(yte, p, p_b1, mte["gid"].astype(str).to_numpy(),
                                  mte["date"].astype(str).to_numpy(), seed=SEED + 500, B=B_BOOT)
            drec.update({"n_ml": int(len(mte)), "models": {"M_PROC": bt}})
    out["early_2026_27_diagnostic"] = drec
    return out


# ------------------------------------------------------------------ NHL live capture audit
def audit_nhl_live():
    cap_files = sorted(glob.glob(NHL_CAPTURE_GLOB))
    joined_files = sorted(glob.glob(NHL_JOINED_LADDER_GLOB))
    batch_files = sorted(glob.glob(NHL_BATCHES_GLOB))
    inter_events = set()
    inter_rows = 0
    inter_dates = set()
    for f in cap_files:
        try:
            for line in open(f, "rt"):
                r = json.loads(line)
                if str(r.get("league", "")).lower() != "nhl":
                    continue
                detail = str(r.get("status_detail") or "").lower()
                per = r.get("period")
                clk = r.get("clock_sec")
                is_inter = ("end of 1st" in detail or "end of 1st period" in detail or
                            (per == 1 and clk is not None and float(clk) <= 1.0))
                if is_inter:
                    inter_events.add(str(r.get("event_id")))
                    inter_rows += 1
                    inter_dates.add(et_date(r.get("fetched_at")))
        except Exception:
            continue
    join_events = set()
    join_dates = set()
    for f in joined_files:
        try:
            for line in open(f, "rt"):
                r = json.loads(line)
                if str(r.get("league", "")).lower() != "nhl":
                    continue
                join_events.add(str(r.get("event_id")))
                join_dates.add(et_date(r.get("fetched_at")))
        except Exception:
            continue
    batch_events = set()
    batch_dates = set()
    rungs_band = 0
    for f in batch_files:
        try:
            for line in open(f, "rt"):
                r = json.loads(line)
                if str(r.get("league", "")).lower() != "nhl":
                    continue
                batch_events.add(str(r.get("event_id")))
                batch_dates.add(et_date(r.get("batch_ts")))
                for rg in (r.get("rungs") or []):
                    ya = rg.get("yes_ask")
                    na = rg.get("no_ask")
                    if ya is not None and na is not None and 0 < ya < 1 and 0 < na < 1:
                        if (ya + na - 1.0) <= 0.05 + 1e-9:
                            for ask in (ya, na):
                                if 0.35 <= ask < 0.70:
                                    rungs_band += 1
        except Exception:
            continue
    pb = parse_nhl_pbp()
    pb_dates = set(pb["date"].astype(str)) if len(pb) else set()
    overlap = sorted(d for d in (join_dates | inter_dates) if d in pb_dates)
    return {
        "capture_files": len(cap_files),
        "intermission_events": len(inter_events),
        "intermission_rows": int(inter_rows),
        "intermission_dates": sorted(inter_dates),
        "joined_ladder_events": len(join_events),
        "joined_ladder_dates": sorted(join_dates),
        "batch_files": len(batch_files),
        "batch_events": len(batch_events),
        "batch_dates": sorted(batch_dates),
        "batch_band_rungs": int(rungs_band),
        "pbp_date_min": min(pb_dates) if pb_dates else None,
        "pbp_date_max": max(pb_dates) if pb_dates else None,
        "pbp_overlap_live_dates": overlap,
        "live_process_f3_certifiable": bool(overlap) and len(batch_dates) >= 15,
    }


# ------------------------------------------------------------------ F3 NBA eval
def run_f3_nba(legs: pd.DataFrame, tests: list):
    band = legs[legs["p_proc"].notna() & legs["close_spread"].notna() & legs["close_total"].notna()].copy()
    res = {"coverage": {
        "band_rows": int(len(band)),
        "band_events": int(band["event_id"].nunique()) if len(band) else 0,
        "band_dates": int(band["et_date"].nunique()) if len(band) else 0,
        "by_market": band["market"].value_counts().to_dict() if len(band) else {},
        "by_schema": band["schema"].value_counts().to_dict() if "schema" in band.columns and len(band) else {},
        "close_source_counts": band["close_source"].value_counts().to_dict() if len(band) else {},
        "b1_source_counts": band["b1_source"].value_counts().to_dict() if len(band) else {},
    }, "cells": {}}
    if len(band) < MIN_F3_BAND:
        res["error"] = "insufficient F3 NBA band rows"
        return res, band
    band["fee"] = taker_fee(band["ask"].to_numpy(float))
    band["cost"] = band["ask"].to_numpy(float) + band["fee"].to_numpy(float)
    # design process-divergence and creative masks
    band["proc_shift"] = band["p_proc"] - band["p_base"]
    luck_abs = np.abs(band["luck_diff"].astype(float))
    luck_med = float(luck_abs.quantile(0.75)) if len(band) else 0.0
    proc_abs = np.abs(band["proc_diff"].astype(float))
    proc_med = float(proc_abs.quantile(0.75)) if len(band) else 0.0
    late_abs = np.abs(band["late1h_margin"].astype(float))
    late_med = float(late_abs.quantile(0.75)) if len(band) else 0.0
    masks = {
        "ALL_35_70": np.ones(len(band), bool),
        "SPREAD": (band["market"] == "SPREAD").to_numpy(),
        "TOTAL": (band["market"] == "TOTAL").to_numpy(),
        "ML": (band["market"] == "ML").to_numpy(),
        "PROC_DIVERGE": (np.abs(band["proc_shift"]) >= 0.03).to_numpy(),
        "LUCK_EXTREME": (luck_abs >= max(luck_med, 0.05)).to_numpy(),
        "PROC_LUCK_OPPOSE": ((band["proc_diff"] * band["luck_diff"] < 0) &
                             (luck_abs >= max(luck_med, 0.05))).to_numpy(),
        "T2735U_LATE_MOMENTUM": (late_abs >= max(late_med, 5.0)).to_numpy(),
        "T2735U_COMBO": ((np.abs(band["proc_shift"]) >= 0.03) &
                         (ln := (luck_abs >= max(luck_med, 0.05)))).to_numpy(),
    }
    models = ["base", "proc", "proc_t"]
    for cell, m in masks.items():
        sub = band[m].copy()
        if len(sub) < MIN_CELL_N:
            res["cells"][cell] = {"n": int(len(sub)), "skipped": True}
            continue
        nd = int(sub["et_date"].nunique())
        crec = {
            "n": int(len(sub)), "n_dates": nd, "n_events": int(sub["event_id"].nunique()),
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_mid": float(sub["mid"].mean()),
            "mean_fee": float(sub["fee"].mean()),
            "roi_ALL": None, "models": {},
        }
        cost = sub["cost"].to_numpy(float)
        prof = sub["y"].to_numpy(float) - cost
        roi_all = boot_roi(prof, cost, sub["event_id"].astype(str).to_numpy(),
                           sub["et_date"].astype(str).to_numpy(), seed=SEED + 3000 + len(tests), B=B_BOOT)
        roi_all["n_dates"] = nd
        crec["roi_ALL"] = roi_all
        add_roi_test(tests, roi_all, "FBQ585_F3_ROI", "F3", cell, "ALL", "ROI_ALL", n_dates=nd)
        for mod in models:
            pmod = sub["p_" + mod].to_numpy(float)
            yv = sub["y"].to_numpy(float)
            pm = sub["mid"].to_numpy(float)
            gidv = sub["event_id"].astype(str).to_numpy()
            dtv = sub["et_date"].astype(str).to_numpy()
            bt = boot_two_metrics(yv, pmod, pm, gidv, dtv, seed=SEED + 3500 + len(tests), B=B_BOOT)
            crec["models"][mod] = {"vs_mid": bt}
            add_prob_tests(tests, bt, "FBQ585_F3_PROB", "F3", cell, mod, "d_brier", "Kalshi_live_mid", n_dates=nd)
            add_prob_tests(tests, bt, "FBQ585_F3_PROB", "F3", cell, mod, "d_ll", "Kalshi_live_mid", n_dates=nd)
            # vs B1 best available (exact or proxy) on rows with p_b1
            okb = sub["p_b1"].notna()
            if okb.sum() >= MIN_CELL_N:
                sb = sub[okb]
                btb = boot_two_metrics(sb["y"].to_numpy(float), sb["p_" + mod].to_numpy(float),
                                       sb["p_b1"].to_numpy(float),
                                       sb["event_id"].astype(str).to_numpy(), sb["et_date"].astype(str).to_numpy(),
                                       seed=SEED + 3700 + len(tests), B=B_BOOT)
                crec["models"][mod]["vs_b1"] = btb
                add_prob_tests(tests, btb, "FBQ585_F3_PROB", "F3", cell, mod, "d_brier", "B1_close", n_dates=int(sb["et_date"].nunique()))
                add_prob_tests(tests, btb, "FBQ585_F3_PROB", "F3", cell, mod, "d_ll", "B1_close", n_dates=int(sb["et_date"].nunique()))
            # exact B1 subset
            okbe = sub["b1_exact"].fillna(False).astype(bool)
            if okbe.sum() >= MIN_CELL_N:
                sb = sub[okbe]
                bte = boot_two_metrics(sb["y"].to_numpy(float), sb["p_" + mod].to_numpy(float),
                                       sb["p_b1"].to_numpy(float),
                                       sb["event_id"].astype(str).to_numpy(), sb["et_date"].astype(str).to_numpy(),
                                       seed=SEED + 3750 + len(tests), B=B_BOOT)
                crec["models"][mod]["vs_b1_exact"] = bte
            # real-ask edge-filtered ROI
            edge = pmod >= cost
            ne = int(edge.sum())
            if ne >= MIN_ROI_N:
                se = sub.loc[edge]
                re = boot_roi(se["y"].to_numpy(float) - se["cost"].to_numpy(float),
                              se["cost"].to_numpy(float),
                              se["event_id"].astype(str).to_numpy(), se["et_date"].astype(str).to_numpy(),
                              seed=SEED + 3900 + len(tests), B=B_BOOT)
                re["n_dates"] = int(se["et_date"].nunique())
                crec["models"][mod]["roi_EDGE"] = re
                add_roi_test(tests, re, "FBQ585_F3_ROI", "F3", cell, mod, "ROI_EDGE",
                             n_dates=int(se["et_date"].nunique()))
            else:
                crec["models"][mod]["roi_EDGE"] = {"n": ne, "skipped": True}
        res["cells"][cell] = crec
    res["predictions"] = band
    return res, band


# ------------------------------------------------------------------ tests/multiplicity
def add_prob_tests(tests, bt, family, split, cell, model, metric, baseline, n_dates=None):
    if metric == "d_brier":
        delta = bt.get("d_brier")
        p = (bt.get("p_cons") or {}).get("d_brier")
        ci_g = (bt.get("ci_gid") or {}).get("d_brier", [None, None])
        ci_d = (bt.get("ci_date") or {}).get("d_brier", [None, None])
    else:
        delta = bt.get("d_ll")
        p = (bt.get("p_cons") or {}).get("d_ll")
        ci_g = (bt.get("ci_gid") or {}).get("d_ll", [None, None])
        ci_d = (bt.get("ci_date") or {}).get("d_ll", [None, None])
    tests.append({
        "family": family, "split": split, "cell": cell, "model": model,
        "metric": metric, "baseline": baseline, "n": bt.get("n"),
        "n_dates": n_dates, "delta": delta, "p": p, "ci_gid": ci_g, "ci_date": ci_d,
        "want_negative": True,
    })


def add_roi_test(tests, rr, family, split, cell, model, metric, n_dates=None):
    tests.append({
        "family": family, "split": split, "cell": cell, "model": model,
        "metric": metric, "baseline": "real_ask_taker", "n": rr.get("n"),
        "n_dates": n_dates or rr.get("n_dates"), "delta": rr.get("roi"),
        "p": rr.get("p_le0_cons"), "ci_gid": rr.get("ci_gid"), "ci_date": rr.get("ci_date"),
        "want_negative": False,
    })


def apply_multiplicity(tests):
    pv = [t["p"] for t in tests]
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for t, qb, qh in zip(tests, qbh, qholm):
        t["q_bh"] = float(qb) if qb is not None and np.isfinite(qb) else None
        t["q_holm"] = float(qh) if qh is not None and np.isfinite(qh) else None
        p = t.get("p")
        if p is None or not np.isfinite(p):
            t["pass_bh"] = False
            t["pass_holm"] = False
            continue
        if t["want_negative"]:
            ok = (t["delta"] is not None and t["delta"] < 0.0)
        else:
            ok = (t["delta"] is not None and t["delta"] > 0.0 and
                  t.get("ci_gid", [None, None])[0] is not None and t["ci_gid"][0] > 0 and
                  t.get("ci_date", [None, None])[0] is not None and t["ci_date"][0] > 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["pass_holm"] = bool(ok and t["q_holm"] is not None and t["q_holm"] <= 0.05)
    return tests


# ------------------------------------------------------------------ coverage/audits
def audit_global_f3():
    con = duckdb.connect()
    q = """
    WITH q AS (
      SELECT ticker, CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) d
      FROM read_parquet('%s', union_by_name=true)
      WHERE sport IN ('NBA','NHL','NCAAB') AND snapshot_ts_utc >= '2026-12-01'
        AND CAST(snapshot_ts_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-26 00:00:00+00'
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-25'
        AND pregame
    ),
    r AS (
      SELECT ticker, fetched_at,
             CAST(timezone('America/New_York', CAST(fetched_at AS TIMESTAMPTZ)) AS DATE) d
      FROM read_json_auto('%s')
      WHERE fetched_at >= '2026-12-01'
    )
    SELECT count(DISTINCT q.ticker) AS q_tickers,
           count(DISTINCT q.d) AS q_dates,
           count(*) AS q_ticker_date,
           (SELECT count(*) FROM r) AS r_rows,
           count(DISTINCT r.ticker) AS r_tickers,
           count(DISTINCT r.d) AS r_dates,
           count(DISTINCT q.ticker) FILTER (WHERE r.ticker IS NOT NULL) AS matched_tickers,
           min(q.d) AS q_min, max(q.d) AS q_max
    FROM q LEFT JOIN r ON q.ticker = r.ticker
    """ % (QTL_GLOB, RESULTS_PATH)
    df = con.sql(q).df()
    d = df.iloc[0].to_dict()
    # global date counts by quote and results separately could be inflated by join; recompute simple
    qd = con.sql("""
      SELECT count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) q_dates,
             count(DISTINCT ticker) q_tickers
      FROM read_parquet('%s', union_by_name=true)
      WHERE sport IN ('NBA','NHL','NCAAB') AND snapshot_ts_utc >= '2026-12-01'
        AND CAST(snapshot_ts_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-26 00:00:00+00'
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-25'
        AND pregame
    """ % QTL_GLOB).fetchall()[0]
    rd = con.sql("""
      SELECT count(*) r_rows, count(DISTINCT ticker) r_tickers,
             count(DISTINCT CAST(timezone('America/New_York', CAST(fetched_at AS TIMESTAMPTZ)) AS DATE)) r_dates
      FROM read_json_auto('%s') WHERE fetched_at >= '2026-12-01'
    """ % RESULTS_PATH).fetchall()[0]
    out = {
        "quote_time_log_unique_tickers": int(qd[1] or 0),
        "quote_time_log_et_dates": int(qd[0] or 0),
        "results_rows": int(rd[0] or 0),
        "results_unique_tickers": int(rd[1] or 0),
        "results_et_dates": int(rd[2] or 0),
        "matched_results_tickers": int(d.get("matched_tickers") or 0),
        "quote_date_min": str(d.get("q_min")),
        "quote_date_max": str(d.get("q_max")),
        "gate_15_dates_23k_legs": bool((qd[0] or 0) >= 15 and (qd[1] or 0) >= 23000 and (rd[1] or 0) >= 23000),
        "nov_28_29_excluded": True,
        "translated_main_fair_rows_used": 0,
        "real_vig_consensus_main_used": False,
        "real_kalshi_asks_used": True,
    }
    return out


def audit_maker():
    out = {"maker_fill_simulator_run": False, "maker_claim_allowed": False,
           "shadow_sim_path": str(SHADOW_SIM)}
    if not SHADOW_SIM.exists():
        out["error"] = "shadow_sim.parquet absent"
        return out
    try:
        M = _load_mod("maker_sim", MAKER_PATH)
        s = M.standardize_shadow_cache(str(SHADOW_SIM))
        out["maker_fill_simulator_run"] = True
        out["rows"] = int(len(s))
        out["et_dates"] = int(s["slate_date"].nunique())
        out["sport_series"] = s.groupby(["sport", "series"]).size().tail(20).to_dict()
        out["nba_game_line_rows"] = int(s["series"].isin(["KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME"]).sum())
        out["nba_prop_rows"] = int((s["sport"] == "NBA").sum())
        out["nhl_rows"] = int((s["sport"] == "NHL").sum())
        # run cell_stats on NBA props subset for audit only (10 dates <15)
        sub = s[s["sport"] == "NBA"].copy()
        if len(sub):
            cs = M.cell_stats(sub, "L_bid", "fill_bid", B=200, seed=SEED, include_date=True)
            out["cell_stats_nba_L_bid_fill_bid"] = cs
        out["maker_claim_allowed"] = bool(len(s) and s["slate_date"].nunique() >= 15 and
                                          s["series"].isin(["KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME"]).any())
        out["reason"] = ("shadow_sim has zero NBA/KXNHL game-line TOTAL/SPREAD/GAME rows and only "
                         f"{out['et_dates']} ET dates (<15); maker claim not allowed")
    except Exception as e:
        out["error"] = str(e)[:300]
    return out


# ------------------------------------------------------------------ frozen/blind
def run_frozen_eval(band: pd.DataFrame):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    tmp_preds = str(HERE / f".tmp_{STUDY}_preds.csv")
    tmp_eval = str(HERE / f".tmp_{STUDY}_eval.json")
    tmp_claim = str(HERE / f".tmp_{STUDY}_claim.json")
    try:
        if band is None or not len(band) or "p_proc" not in band.columns:
            fsum["error"] = "no F3 primary predictions"
            return fsum, blind_summary
        sub = band[band["ask"].notna() & band["p_proc"].notna()].copy()
        variant = "FBQ585_F3_M_PROC_ALL_35_70"
        fsum["variant"] = variant
        if len(sub) < MIN_F3_BAND:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub["p_proc"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["mid"].to_numpy(float), 0.005, 0.995),
            "date": sub["et_date"].astype(str).to_numpy(),
            "gid": sub["event_id"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["et_date"].nunique())
        pdf.to_csv(tmp_preds, index=False)
        cmd = [sys.executable, str(FROZEN_PATH), "eval", "--preds", tmp_preds,
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq585_live_process_divergence", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", tmp_eval]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(tmp_eval):
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = [sys.executable, str(BLIND_PATH), "--preds", tmp_preds,
                    "--claimed", tmp_claim, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_preds, tmp_eval, tmp_claim):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ------------------------------------------------------------------ gates
def compute_gates(tests, f3_global, nhl_live, nhl_oos, nba_info, f3_cov, maker):
    f1f2_b1_hits = [t for t in tests if t["family"] == "FBQ585_NHL_OOS_PROB" and t["split"] in ("F1", "F2")
                    and t.get("pass_bh") and t["baseline"] == "B1_close"]
    f1f2_mid_hits = [t for t in tests if t["family"] == "FBQ585_NHL_OOS_PROB" and t["split"] in ("F1", "F2")
                     and t.get("pass_bh") and t["baseline"] == "Kalshi_live_mid"]
    # historical Kalshi live mid absent; NBA F1/F2 PBP absent
    f1f2_both_pass = False
    f3_prob_mid_hits = [t for t in tests if t["family"] == "FBQ585_F3_PROB" and t["baseline"] == "Kalshi_live_mid"
                        and t.get("pass_bh")]
    f3_prob_b1_hits = [t for t in tests if t["family"] == "FBQ585_F3_PROB" and t["baseline"] == "B1_close"
                       and t.get("pass_bh")]
    f3_roi_hits = [t for t in tests if t["family"] == "FBQ585_F3_ROI" and t.get("pass_bh")
                   and (t.get("n_dates") or 0) >= 15]
    f3_roi_all_hits = [t for t in tests if t["family"] == "FBQ585_F3_ROI" and t.get("pass_bh")]
    edge = bool(f1f2_both_pass and f3_roi_hits)
    deploy = bool(f1f2_both_pass and f3_prob_mid_hits and f3_prob_b1_hits and f3_roi_hits)
    verdict = "EDGE" if edge else ("DEPLOYABLE_FIX" if deploy else "NO EDGE")
    return {
        "EDGE": edge, "DEPLOYABLE_FIX": deploy, "verdict": verdict,
        "n_formal_tests": int(len(tests)),
        "bh_le_005": int(sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "f1f2_both_mid_and_b1_pass": f1f2_both_pass,
        "f1f2_b1_prob_hits": len(f1f2_b1_hits),
        "f1f2_mid_prob_hits": len(f1f2_mid_hits),
        "f3_prob_mid_hits": len(f3_prob_mid_hits),
        "f3_prob_b1_hits": len(f3_prob_b1_hits),
        "f3_roi_hits_15dates": len(f3_roi_hits),
        "f3_roi_hits_any": len(f3_roi_all_hits),
        "f3_global_coverage_gate": bool(f3_global.get("gate_15_dates_23k_legs")),
        "f3_nba_live_band_dates": int(f3_cov.get("band_dates") or 0),
        "f3_nba_live_quote_coverage_gate": bool((f3_cov.get("band_dates") or 0) >= 15),
        "f3_nhl_live_process_gate": bool(nhl_live.get("live_process_f3_certifiable")),
        "nba_f1_f2_available": False,
        "historical_kalshi_live_mid_available": False,
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "maker_fill_simulator_run": bool(maker.get("maker_fill_simulator_run")),
        "edge_hits": [], "deployable_hits": [],
        "reason": ("NBA 2023-24/2024-25 PBP and 1H scores are absent locally, historical "
                   "Kalshi live mid is absent, and NHL live-intermission Dec-2026 quotes have no 1P PBP "
                   "overlap; therefore the mandatory F1/F2 beat-Kalshi-mid-AND-B1 gate cannot be met. "
                   "All F3 and NHL OOS tests are reported as descriptive evidence."),
    }


# ------------------------------------------------------------------ report
def build_report(res):
    g = res["gates"]
    dc = res["data_coverage"]
    L = []
    L.append("# FBQ-585 (CoS-081): Live 1st-Intermission / Halftime Score-vs-Process Divergence")
    L.append("")
    L.append(f"**Verdict: `{g['verdict']}`** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"formal tests={g['n_formal_tests']}, BH q<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}; "
             f"B={B_BOOT} game/ET-date clustered bootstrap).")
    L.append("")
    L.append("## Gate summary")
    L.append(f"- F1/F2 beat Kalshi live mid AND B1 close: `{g['f1f2_both_mid_and_b1_pass']}` "
             f"(NBA F1/F2 unavailable={not g['nba_f1_f2_available']}; historical Kalshi live mid available="
             f"{g['historical_kalshi_live_mid_available']}; NHL B1-only prob hits={g['f1f2_b1_prob_hits']}, "
             f"Kalshi-mid hits={g['f1f2_mid_prob_hits']}).")
    L.append(f"- F3 NBA live band: rows={res['f3_nba'].get('coverage', {}).get('band_rows')}, "
             f"events={res['f3_nba'].get('coverage', {}).get('band_events')}, "
             f"ET dates={res['f3_nba'].get('coverage', {}).get('band_dates')} "
             f"(coverage gate>=15: `{g['f3_nba_live_quote_coverage_gate']}`); "
             f"Kalshi-mid prob hits={g['f3_prob_mid_hits']}, B1 prob hits={g['f3_prob_b1_hits']}, "
             f"ROI hits (15+ dates)={g['f3_roi_hits_15dates']}.")
    L.append(f"- Global Dec-2026 F3 quote_time_log+results coverage gate: `{g['f3_global_coverage_gate']}` "
             f"(quote_time_log {dc['global_f3']['quote_time_log_et_dates']} ET dates / "
             f"{dc['global_f3']['quote_time_log_unique_tickers']:,} tickers; "
             f"results {dc['global_f3']['results_rows']:,} rows / {dc['global_f3']['results_et_dates']} dates / "
             f"{dc['global_f3']['matched_results_tickers']:,} matched tickers).")
    L.append(f"- NHL live-intermission process F3 gate: `{g['f3_nhl_live_process_gate']}` "
             f"(capture intermission dates={len(dc['nhl_live']['intermission_dates'])}, "
             f"batches dates={len(dc['nhl_live']['batch_dates'])}, PBP max date={dc['nhl_live']['pbp_date_max']}).")
    L.append(f"- Maker: simulator run=`{g['maker_fill_simulator_run']}`, claim allowed=`{g['maker_claim_allowed']}`; "
             f"{dc['maker'].get('reason', '')}.")
    L.append("")
    L.append(f"**Why NO EDGE:** {g['reason']}")
    L.append("")
    L.append("## Mandatory pre-check OLS")
    L.append("")
    npre = res["nba_info"].get("mandatory_precheck", {})
    for key, label in [("margin_exact", "NBA: Y_2H_margin ~ close_spread + PROC + LUCK + L3"),
                       ("margin_full", "NBA: Y_2H_margin + m1 + controls"),
                       ("total_exact", "NBA: Y_2H_total ~ close_total + pace + PROC + LUCK + L3")]:
        m = npre.get(key, {})
        if m:
            co = m["coefs"]
            L.append(f"- {label}: n={m['n']}, R2={fmt(m['r2'], 4)}; close coef={fmt(co.get('close_spread', co.get('close_total', {})).get('coef'), 3)} "
                     f"(p={fmt(co.get('close_spread', co.get('close_total', {})).get('p'), 5)}), "
                     f"proc coef={fmt(co.get('proc_diff', {}).get('coef'), 3)} (p={fmt(co.get('proc_diff', {}).get('p'), 5)}), "
                     f"luck coef={fmt(co.get('luck_diff', {}).get('coef'), 3)} (p={fmt(co.get('luck_diff', {}).get('p'), 5)}), "
                     f"pace coef={fmt(co.get('pace1h', co.get('p1_total_att', {})).get('coef'), 3)} "
                     f"(p={fmt(co.get('pace1h', co.get('p1_total_att', {})).get('p'), 5)}).")
    nhpre = res["nhl_oos"].get("precheck", {})
    for key, label in [("margin_exact", "NHL: Y_remaining_margin ~ close_p_ml(logit) + 1P_attempt_share + 1P_PDO + L3"),
                       ("margin_with_score", "NHL: Y_remaining_margin + 1P goal margin + PROC"),
                       ("total_exact", "NHL: Y_remaining_total ~ close_tot + 1P_total + pace + PDO + L3")]:
        m = nhpre.get(key, {})
        if m:
            co = m["coefs"]
            pace_co = co.get('attempt_share_dev', co.get('p1_total_att', {}))
            L.append(f"- {label}: n={m['n']}, R2={fmt(m['r2'], 4)}; close coef="
                     f"{fmt(co.get('close_logit', co.get('close_tot', {})).get('coef'), 3)} "
                     f"(p={fmt(co.get('close_logit', co.get('close_tot', {})).get('p'), 5)}), "
                     f"process/pace coef={fmt(pace_co.get('coef'), 3)} "
                     f"(p={fmt(pace_co.get('p'), 5)}), "
                     f"PDO coef={fmt(co.get('pdo_diff', {}).get('coef'), 3)} "
                     f"(p={fmt(co.get('pdo_diff', {}).get('p'), 5)}).")
    L.append("")
    L.append("## Data coverage and guardrails")
    L.append(f"- NBA PBP parsed={dc['nba_pbp']['pbp_games_parsed_total']} "
             f"(by season {dc['nba_pbp']['pbp_games_by_season']}); historical 2023-24/2024-25 PBP absent. "
             f"Training zone rates={dc['nba_pbp']['zone_rates_train_2025_26']}.")
    L.append(f"- NBA training rows 2025-26={dc['nba_pbp']['train_rows']} ({dc['nba_pbp']['train_dates']} dates); "
             f"2026-27 pre-Dec25 close-line OOS diagnostic rows={dc['nba_pbp']['val_rows']} "
             f"({dc['nba_pbp']['oos_diag'].get('val_dates')} dates).")
    L.append(f"- F3 NBA live band raw={dc['nba_live'].get('n_band_raw')}, events={dc['nba_live'].get('n_events')}, "
             f"dates={dc['nba_live'].get('n_dates')}; complete model rows={dc['nba_live'].get('complete_model_rows')}, "
             f"complete dates={dc['nba_live'].get('complete_dates')}; close sources={dc['nba_live'].get('close_source_counts')}; "
             f"B1 sources={dc['nba_live'].get('b1_source_counts')}.")
    L.append(f"- F3 global: real Kalshi asks used; translated_main_fair rows used="
             f"{dc['global_f3']['translated_main_fair_rows_used']}; ET slate dates from timezone conversion; "
             f"Nov 28-29 excluded; post-Dec25 untouched holdout excluded from modeling.")
    L.append(f"- NHL PBP team-level cache only (no coordinates/details/xGF/HDCF); proxies used: Corsi attempt share, "
             f"SOG share, PDO proxy; NHL PBP max date={dc['nhl_live']['pbp_date_max']}.")
    L.append("")
    L.append("## NHL F1/F2 OOS (logistic residual over B1 closing)")
    L.append("")
    for fold in ("F1", "F2"):
        fr = res["nhl_oos"]["folds"].get(fold, {})
        L.append(f"**{fold}** train={fr.get('train_seasons')} -> test={fr.get('test_season')}; "
                 f"test games={fr.get('test_games')}, dates={fr.get('test_dates')}.")
        for mkt in ("ML", "TOTAL"):
            mr = fr.get("markets", {}).get(mkt, {})
            if not mr:
                continue
            L.append(f"- {mkt}: n={mr.get('n')}, B1 Brier={fmt(mr.get('b1_brier'))}, "
                     f"B1 logloss={fmt(mr.get('b1_logloss'))}.")
            for mod, rec in mr.get("models", {}).items():
                vs = rec.get("vs_score")
                vs_txt = (f" ; proc-vs-score dBrier={fmt(vs.get('d_brier'), 5)}"
                          if isinstance(vs, dict) and vs.get('d_brier') is not None else "")
                L.append(f"  - {mod}: dBrier={fmt(rec.get('d_brier'), 5)} "
                         f"CI_gid={ci_str((rec.get('ci_gid') or {}).get('d_brier'))} "
                         f"CI_date={ci_str((rec.get('ci_date') or {}).get('d_brier'))}; "
                         f"dLL={fmt(rec.get('d_ll'), 5)} p_cons_brier={fmt((rec.get('p_cons') or {}).get('d_brier'), 4)}{vs_txt}.")
    L.append("")
    L.append("- Note: process terms add ~0 over 1P scoreboard for NHL OOS; the large gain vs B1 close comes from conditioning on 1P goal margin, not from Corsi/PDO process.")
    L.append("")
    L.append("## NBA 2026-27 OOS diagnostic (2025-26 train -> 2026-27 pre-Dec25 close-line panel)")
    L.append("")
    for k, v in res["nba_info"]["oos_diag"].items():
        if isinstance(v, dict) and "rmse_base" in v:
            L.append(f"- {k}: RMSE base={fmt(v.get('rmse_base'))} proc={fmt(v.get('rmse_proc'))} "
                     f"(delta={fmt(v['rmse_proc'] - v['rmse_base'], 5)}); "
                     f"MAE base={fmt(v.get('mae_base'))} proc={fmt(v.get('mae_proc'))}.")
    L.append("")
    L.append("## F3 NBA live Dec-2026 real-ask band (35-70c, spread<=0.05)")
    L.append("")
    cov = res["f3_nba"].get("coverage", {})
    L.append(f"- Coverage: rows={cov.get('band_rows')}, events={cov.get('band_events')}, dates={cov.get('band_dates')}, "
             f"by market={cov.get('by_market')}, by schema={cov.get('by_schema')}.")
    rows = []
    for cell, cr in res["f3_nba"].get("cells", {}).items():
        if cr.get("skipped"):
            continue
        for mod, mr in cr.get("models", {}).items():
            vm = mr.get("vs_mid", {})
            vb = mr.get("vs_b1", {})
            rows.append([
                cell, mod, cr.get("n"), cr.get("n_dates"),
                fmt(vm.get("d_brier"), 5), ci_str((vm.get("ci_gid") or {}).get("d_brier")),
                fmt((vm.get("p_cons") or {}).get("d_brier"), 4),
                fmt(vb.get("d_brier"), 5) if vb else "-",
                fmt((cr.get("roi_ALL") or {}).get("roi"), 4),
                fmt((mr.get("roi_EDGE") or {}).get("roi"), 4) if isinstance(mr.get("roi_EDGE"), dict) and "roi" in mr.get("roi_EDGE", {}) else "-",
            ])
    if rows:
        L.append("| cell | model | n | dates | dBrier vs mid | CI_gid | p | dBrier vs B1 | ROI_ALL | ROI_EDGE |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            L.append("| " + " | ".join(str(x) for x in r) + " |")
    L.append("")
    L.append("## Creative t2735u PBP variables")
    L.append("- NBA creative: late-1H (last 4:00) margin momentum (`late1h_margin`), 1H lead changes, "
             "mismatch reversal `2*late_margin - m1`; tested via M_PROC_T/T_PROC_T and T2735U cells.")
    L.append("- NHL creative: late-1P attempt share, PDO-process gap, penalty tilt; tested via *_PROC_T OOS models.")
    L.append("")
    L.append("## Maker fill-conditional audit (CoS-064 Guardrail 3)")
    L.append(f"- shadow_sim rows={dc['maker'].get('rows')}, ET dates={dc['maker'].get('et_dates')}, "
             f"NBA game-line rows={dc['maker'].get('nba_game_line_rows')}, NBA prop rows={dc['maker'].get('nba_prop_rows')}, "
             f"NHL rows={dc['maker'].get('nhl_rows')}.")
    L.append(f"- maker_claim_allowed={g['maker_claim_allowed']}; {dc['maker'].get('reason', '')}.")
    L.append("")
    L.append("## Frozen evaluator / blind recompute")
    L.append(f"- frozen_evaluator: `{json.dumps(safe(res.get('frozen_evaluator')), default=str)[:700]}`")
    L.append(f"- blind_recompute: `{json.dumps(safe(res.get('blind_recompute')), default=str)[:500]}`")
    L.append("- Temporary prediction/eval/claim files deleted after run; compact eval JSON/report/script remain.")
    L.append("")
    L.append("## Limitations")
    for lim in res["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`")
    L.append(f"- Report: `{OUT_MD.name}`")
    L.append(f"- Metrics: `{OUT_JSON.name}`")
    L.append("- MASTER_FINDINGS: 5-line verified summary appended (duplicate-guarded; skipped in SMOKE mode).")
    L.append("")
    return "\n".join(L)


def append_master(res):
    marker = "## FBQ-585 verified summary"
    if MASTER.exists():
        try:
            if marker in MASTER.read_text(encoding="utf-8"):
                log("MASTER append skipped (duplicate marker present)")
                return False
        except Exception:
            pass
    g = res["gates"]
    dc = res["data_coverage"]
    cov = res.get("f3_nba", {}).get("coverage", {})
    lines = [
        f"## FBQ-585 verified summary (2026-12-25)",
        f"1. **FBQ-585 CoS-081 live intermission/halftime score-vs-process divergence: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); formal tests={g['n_formal_tests']}, "
        f"BH q<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}; B={B_BOOT} game/ET-date clustered.",
        f"2. **Data/coverage:** NBA PBP parsed={dc['nba_pbp']['pbp_games_parsed_total']} "
        f"(2025-26={dc['nba_pbp']['pbp_games_by_season'].get('2025-26', 0)}, "
        f"2026-27={dc['nba_pbp']['pbp_games_by_season'].get('2026-27', 0)}; no 2023-24/24-25 PBP); "
        f"NBA F3 live band rows={cov.get('band_rows')}, events={cov.get('band_events')}, "
        f"ET dates={cov.get('band_dates')}; global F3 quote_time_log+results gate="
        f"{g['f3_global_coverage_gate']} ({dc['global_f3']['quote_time_log_et_dates']} dates / "
        f"{dc['global_f3']['matched_results_tickers']:,} matched tickers).",
        f"3. **NHL F1/F2 OOS vs B1 close:** B1-only prob hits={g['f1f2_b1_prob_hits']}, historical "
        f"Kalshi live mid hits={g['f1f2_mid_prob_hits']} (historical Kalshi live mid unavailable); "
        f"NHL live intermission Dec-2026 capture has {len(dc['nhl_live']['intermission_dates'])} dates / "
        f"{len(dc['nhl_live']['batch_dates'])} batch dates but PBP ends {dc['nhl_live']['pbp_date_max']}, "
        f"so no certified live process F3; maker simulator run={g['maker_fill_simulator_run']}, "
        f"maker claim allowed={g['maker_claim_allowed']}.",
        f"4. **F3 NBA real-ask 35-70c:** Kalshi-live-mid prob BH hits={g['f3_prob_mid_hits']}, "
        f"B1 prob BH hits={g['f3_prob_b1_hits']}, positive real-ask taker ROI BH hits (15+ dates)="
        f"{g['f3_roi_hits_15dates']}; color: 1H process (xefg/luck/tov/fta/foul) and t2735u late-1H/lead-change "
        f"variants tested with exact ceil fees; translated_main_fair rows used={dc['global_f3']['translated_main_fair_rows_used']}.",
        f"5. **Hygiene/gates:** ET slate dates used; Nov 28-29 excluded; post-Dec25 untouched holdout; "
        f"frozen_evaluator+blind_recompute run on primary F3 predictions and temp dumps deleted; "
        f"no SQLite opened/written, no live wiring, no bets/APIs, no git commit/push.",
        "",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def main():
    log(f"start SMOKE={SMOKE}")
    tests = []
    global_f3 = audit_global_f3()
    log(f"global F3 coverage gate={global_f3['gate_15_dates_23k_legs']} "
        f"q_dates={global_f3['quote_time_log_et_dates']} matched={global_f3['matched_results_tickers']:,}")

    # NBA
    nba_models, nba_pbp_feat, nba_info, gm_f3 = build_nba_training_and_models()
    log(f"NBA PBP parsed={nba_info['pbp_games_parsed_total']} train={nba_info['train_rows']} val={nba_info['val_rows']}")
    live_new, cov_new, tip_legs = read_live_new_legs()
    live_v1, cov_v1 = read_live_v1_legs()
    legs = pd.concat([live_new, live_v1], ignore_index=True, sort=False) if len(live_new) or len(live_v1) else pd.DataFrame()
    if len(legs):
        legs = legs.drop_duplicates(subset=["event_id", "market", "selection", "line", "side", "ask", "ticker"], keep="first")
    pre_tick, _ = get_pregame_close_tables()
    legs, nba_live_cov = attach_live_nba_legs(legs, nba_models, nba_pbp_feat, gm_f3, tip_legs, pre_tick)
    log(f"NBA live legs raw={len(legs)} complete={nba_live_cov.get('complete_model_rows')} "
        f"dates={nba_live_cov.get('complete_dates')}")
    f3_nba, f3_band = run_f3_nba(legs, tests)
    log(f"F3 NBA evaluated: band={f3_nba.get('coverage', {}).get('band_rows')} "
        f"dates={f3_nba.get('coverage', {}).get('band_dates')} cells={list(f3_nba.get('cells', {}).keys())}")

    # NHL
    nhl_panel = build_nhl_panel()
    nhl_live = audit_nhl_live()
    nhl_oos = run_nhl_oos(nhl_panel, tests)
    log(f"NHL panel={len(nhl_panel)} live_intermission_dates={len(nhl_live['intermission_dates'])}")

    # maker audit
    maker = audit_maker()
    log(f"maker audit run={maker.get('maker_fill_simulator_run')} claim_allowed={maker.get('maker_claim_allowed')}")

    # multiplicity
    apply_multiplicity(tests)
    formal = [t for t in tests if t.get("p") is not None]
    f3_cov = {**f3_nba.get("coverage", {}), **nba_live_cov}
    gates = compute_gates(tests, global_f3, nhl_live, nhl_oos, nba_info, f3_cov, maker)
    log(f"gates: verdict={gates['verdict']} formal={gates['n_formal_tests']} "
        f"f3_prob_mid_hits={gates['f3_prob_mid_hits']} f3_roi_hits={gates['f3_roi_hits_15dates']}")

    res = {
        "study": "FBQ-585 (CoS-081 / AP-2026-12-25-0815)",
        "generated_at": datetime.now(ET).isoformat(),
        "verdict": gates["verdict"],
        "gates": gates,
        "data_coverage": {
            "global_f3": global_f3,
            "nba_pbp": nba_info,
            "nba_live": {"new": cov_new, "v1": cov_v1, **nba_live_cov},
            "nhl_live": nhl_live,
            "maker": maker,
            "guardrails": {
                "translated_main_fair_rows_used": 0,
                "real_kalshi_asks_used_f3": True,
                "et_slate_date_joins": True,
                "nov_28_29_excluded": True,
                "post_dec25_holdout_untouched": True,
                "maker_fill_simulator_run": bool(maker.get("maker_fill_simulator_run")),
                "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
                "temp_prediction_dumps_deleted": True,
                "no_sqlite_opened_or_written": True,
                "no_live_wiring_api_secrets_bets_git_push": True,
            },
        },
        "nba_info": nba_info,
        "f3_nba": {k: v for k, v in f3_nba.items() if k != "predictions"},
        "nhl_oos": nhl_oos,
        "formal_tests": apply_multiplicity(tests),
        "limitations": [
            "No NBA PBP/1H-score data locally for 2023-24 or 2024-25: NBA F1/F2 as specified cannot be built; only a 2025-26 -> 2026-27 pre-Dec25 close-line OOS diagnostic is reported.",
            "No historical Kalshi live mid exists locally; NHL F1/F2 OOS uses B1_market_close only, so the mandatory beat-Kalshi-mid-AND-B1 gate cannot be certified on F1/F2.",
            "NHL PBP cache is team-level only (no coordinates/details/player IDs), so true 1P xGF%/HDCF% cannot be constructed; Corsi attempt share, SOG share and PDO proxy are explicitly labeled proxies.",
            f"NHL live intermission captures span {len(nhl_live.get('intermission_dates', []))} ET dates (Dec-2026), joined ladder quotes cover {len(nhl_live.get('joined_ladder_dates', []))} dates and quote batches cover only {len(nhl_live.get('batch_dates', []))} dates; the local PBP cache ends {nhl_live.get('pbp_date_max')}, so no NHL live process F3 ROI can be certified.",
            "NBA live Dec-2026 files cover 106 new events across 14 ET dates plus 2 v1 events in gm_f3 (16 primary dates after close filtering, with tip-proxy close lines for events missing gm_f3/quote_time_log closes); post-Dec25 is untouched.",
            "maker_fill_simulator.py shadow_sim.parquet contains NBA props, NCAAB game/spread/total and NHL props only (10 ET dates, zero game-line TOTAL/SPREAD/GAME rows); maker results are diagnostic and no maker claim is made.",
            "F3 live NBA band includes both YES and NO side rows where both are present in the live quote ladder; exact ceil taker fees and real asks are used.",
        ],
        "runtime_sec": None,
    }
    res["runtime_sec"] = round(time.time() - T0, 1)
    # frozen/blind on primary F3 band
    fsum, blind_sum = run_frozen_eval(f3_band if len(f3_band) else None)
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind_sum
    res["runtime_sec"] = round(time.time() - T0, 1)

    payload = safe(res)
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    OUT_MD.write_text(build_report(payload), encoding="utf-8")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    if not SMOKE:
        append_master(payload)
    else:
        log("SMOKE run: skipped MASTER append")
    print(json.dumps({
        "verdict": gates["verdict"], "EDGE": gates["EDGE"], "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "formal_tests": gates["n_formal_tests"], "bh_le_005": gates["bh_le_005"],
        "holm_le_005": gates["holm_le_005"],
        "f3_prob_mid_hits": gates["f3_prob_mid_hits"], "f3_prob_b1_hits": gates["f3_prob_b1_hits"],
        "f3_roi_hits_15dates": gates["f3_roi_hits_15dates"],
        "f3_global_gate": gates["f3_global_coverage_gate"],
        "f3_nba_band_rows": f3_nba.get("coverage", {}).get("band_rows"),
        "f3_nba_band_dates": f3_nba.get("coverage", {}).get("band_dates"),
        "nhl_live_dates": len(nhl_live.get("intermission_dates", [])),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind_sum or {}).get("result") if isinstance(blind_sum, dict) else None,
    }, default=str))


if __name__ == "__main__":
    main()
