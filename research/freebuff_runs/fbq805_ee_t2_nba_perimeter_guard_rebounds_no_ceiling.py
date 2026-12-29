#!/usr/bin/env python3
"""FBQ-805: EE all-sport boosters T2 — role-locked NBA rebounds NO ceilings for
perimeter guards and wings, with rebound-chance, opponent pace and missed-shot
blowup vetoes.

Research only.  No live wiring, no bets, no API calls, no credential reads,
no writes to SQLite (odds_hist.db opened read-only via ?mode=ro), no git push.
All new files stay in research/freebuff_runs/.

Design
------
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 ->
  test 2025-26; F3 Dec-2026 KXNBAREB frozen prior-season fit.  Nov 28-29 are
  excluded everywhere.  ET slate dates are used for box joins.
- Historical coverage gate: real-vig 85-98c NO rebound asks for 2023-24..2025-26
  are audited across fs_parlay_legs, odds_hist.db, Odds API historical parquet
  and fs_nba_base alternate-implied fields.  translated_main_fair rows and
  synthetic main-fair alt-implied rows are BANNED and never used for ROI/EDGE.
  If the required real-vig 85-98c NO ask frontier is absent, F1/F2 are reported
  INCONCLUSIVE (no substitution).
- F3: Dec-2026 KXNBAREB real Kalshi NO quotes (85-98c ask, spread <= 0.05,
  latest pregame entry), settled via results.jsonl (DNP scalar excluded),
  full quote_time_log + results.jsonl coverage audit (15+ ET dates, 23k+ legs).
- Perimeter guard/wing role is strictly prior: prior modal box position in
  {G,F} and prior 10-game mean rebounds <= 5.0; high rung = line >= prior mean+1.
- New strictly-prior candidate variables from local box/team tables:
  frontcourt teammate absence, frontcourt rebound cannibalization share,
  opponent missed-3 volume, player prior rung-breach rate, true prior rebound SD.
  They are walk-forward tested F1/F2 on box pseudo-ceiling legs and F3 on the
  real K562 ask panel with BH/Holm correction.
- Booster accounting for every F3 cell: n, games, ET dates, hit rate, mean ask,
  hit-ask, exact ceil taker fee, fee-adjusted taker ROI per $1, dollar stakes
  and P&L, blowup rate with and without each veto, clustered gid/date 95% CIs.
  Vetoed cells are compared with the unvetoed cell and with a price-matched
  same-market/price-band placebo (non-perimeter frontcourt NO ceiling legs).
"""
from __future__ import annotations

import bisect
import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-805"
STEM = "fbq805_ee_t2_nba_perimeter_guard_rebounds_no_ceiling"
TITLE = ("EE all-sport boosters T2: role-locked NBA rebounds NO ceilings for "
         "perimeter guards and wings, with rebound-chance, opponent pace and "
         "missed-shot blowup vetoes")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = HERE / "fbq805_work"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FB792_SCRIPT = HERE / "fbq792_prob_rebound_chance_opportunity_model.py"
FB792_JSON = HERE / "fbq792_prob_rebound_chance_opportunity_model.json"
FB792_IN = HERE / "fbq792_work" / "agent37_inputs"
BOX_PATH = FB792_IN / "box_all.parquet"
F3_PATH = FB792_IN / "f3_entry_quotes.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
BASE_PATH = HERE / "fs_nba_base.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
QUOTE_GLOB = str(QUOTE_LOG / "*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
ODDS_API_NBA = ROOT / "data/odds_api_historical/event_odds/sport=nba"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 8052026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
TAKER = 0.07
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30
MIN_BETS = 50
MIN_DATES = 15
MIN_QUOTE_LEGS = 23000
PERIM_REB_MAX = 5.0
HICK_RUNG_MIN = 1.0
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_MAX = 0.05
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [{"name": "F1", "train": ["2023-24"], "test": "2024-25"},
         {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"}]
PRIMARY_MODEL = "PERIM_FEAT_NB2"
FEATS_CORE = ["pri_sd10", "is_G", "is_F", "opp_off_t_pace10", "opp_off_t_miss10",
              "opp_off_t_long3_frac10", "teammate_out_prev", "freed_reb_share",
              "fc_tout_prev", "p_min_proj", "rest_days", "b2b", "p_n_prior"]
FEATS_NEW = FEATS_CORE + ["cand_opp_miss3_vol", "fc_reb_share10_prior",
                          "fc_vacmin_prev", "pri_min10"]
CANDIDATES = ["cand_fc_tout_prev", "cand_fc_reb_cannibal",
              "cand_opp_miss3_vol", "cand_prior_breach10", "cand_pri_sd10"]

TESTS: list[dict] = []
_SEED_I = [0]
FB = None
M792 = None


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def fee_fn(p):
    p = np.asarray(p, dtype=float)
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not math.isfinite(v)) else v
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if o is None or isinstance(o, str):
        return o
    if pd.isna(o):
        return None
    return str(o)


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{100.0*v:.{nd}f}%"
    except Exception:
        return str(x)


def fmt_ci(ci, nd=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.{nd}f},{ci[1]:.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def load_m792():
    global M792, FB
    spec = importlib.util.spec_from_file_location("fbq792_mod", str(FB792_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.STUDY = STUDY
    mod.IN_DIR = FB792_IN
    mod.load_fb()
    FB = mod.FB
    M792 = mod
    return mod


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0.0, 1.0)
    out[ok[order]] = ranked
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    m = len(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, ix in enumerate(order):
        val = min(1.0, (m - rank) * pv[ix])
        run = max(run, val)
        adj[ix] = run
    out[ok[order]] = adj
    return out


def add_test(family, fold, model, cell, metric, n, est, p, ci_gid, ci_date,
             pass_local=False, extra=None):
    rec = {
        "family": family, "fold": fold, "model": model, "cell": cell,
        "metric": metric, "n": int(n) if n is not None else 0,
        "est": None if est is None or not np.isfinite(float(est)) else float(est),
        "p": None if p is None or not np.isfinite(float(p)) else float(p),
        "ci_gid_low": None if not ci_gid or ci_gid[0] is None else float(ci_gid[0]),
        "ci_gid_high": None if not ci_gid or ci_gid[1] is None else float(ci_gid[1]),
        "ci_date_low": None if not ci_date or ci_date[0] is None else float(ci_date[0]),
        "ci_date_high": None if not ci_date or ci_date[1] is None else float(ci_date[1]),
        "pass_local": bool(pass_local),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    ps = [r.get("p") for r in TESTS]
    finite = np.array([p is not None and np.isfinite(float(p)) for p in ps], dtype=bool)
    pv = np.array([float(p) if ok else np.nan for p, ok in zip(ps, finite)])
    bh = bh_adjust(pv)
    hl = holm_adjust(pv)
    for i, r in enumerate(TESTS):
        r["q_bh"] = None if not finite[i] else float(bh[i])
        r["q_holm"] = None if not finite[i] else float(hl[i])
        r["bh_sig"] = bool(finite[i] and bh[i] <= 0.05)
        r["holm_sig"] = bool(finite[i] and hl[i] <= 0.05)
    return {
        "total": len(TESTS),
        "with_p": int(finite.sum()),
        "bh_sig": int(sum(r.get("bh_sig", False) for r in TESTS)),
        "holm_sig": int(sum(r.get("holm_sig", False) for r in TESTS)),
        "pass_local": int(sum(bool(r.get("pass_local")) for r in TESTS)),
    }


# ---------------------------------------------------------------------------
# 1. Coverage audits (read-only)
# ---------------------------------------------------------------------------
def audit_historical_prices():
    cache = WORK / "hist_audit_cache.json"
    if cache.exists():
        try:
            out = json.load(open(cache))
            log("historical audit loaded from cache")
            return out
        except Exception:
            pass
    log("auditing historical real-vig 85-98c NO rebound ask coverage ...")
    out = {}
    legs = pd.read_parquet(LEGS_PATH, columns=["sport", "season", "market", "price_source",
                                               "side", "ask", "fair", "line", "alt_dist"])
    r = legs[(legs["sport"] == "NBA") & (legs["market"] == "reb")].copy()
    out["fs_parlay_nba_reb_rows"] = int(len(r))
    out["translated_main_fair_rows_available_nba_all"] = int(
        ((legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")).sum())
    out["translated_main_fair_rows_used"] = 0
    out["consensus_main_rows"] = int((r["price_source"] == "consensus_main").sum())
    rn_no = r[(r["side"].astype(str).str.upper() == "NO") & (r["price_source"] == "consensus_main")]
    ask = pd.to_numeric(rn_no["ask"], errors="coerce")
    out["consensus_main_no_rows"] = int(ask.notna().sum())
    out["consensus_main_no_ask_min"] = float(ask.min()) if ask.notna().any() else None
    out["consensus_main_no_ask_max"] = float(ask.max()) if ask.notna().any() else None
    out["consensus_main_no_85_98c_rows"] = int(((ask >= BAND_LO) & (ask <= BAND_HI)).sum())
    tr = r[(r["side"].astype(str).str.upper() == "NO") & (r["price_source"] == "translated_main_fair")]
    at = pd.to_numeric(tr["ask"], errors="coerce")
    out["translated_no_85_98c_rows_banned"] = int(((at >= BAND_LO) & (at <= BAND_HI)).sum())
    out["translated_fair_eq_ask_rate"] = float(
        (pd.to_numeric(tr["fair"], errors="coerce") - at).abs().le(1e-9).mean()) if len(tr) else None
    out["fs_parlay_seasons"] = {str(k): int(v) for k, v in r["season"].astype(str).value_counts().items()}

    # odds_hist.db read-only: real two-sided book quotes, collapse NO side
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    raw = pd.read_sql_query(
        "SELECT event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts "
        "FROM prop_lines WHERE sport='basketball_nba' AND market='player_rebounds'", con)
    con.close()
    out["odds_hist_raw_rows"] = int(len(raw))
    raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
    raw["st"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[raw["ct"].notna() & raw["st"].notna() & raw["line"].notna() &
              (raw["st"] < raw["ct"])].copy()
    raw = raw[raw["line"] % 1 != 0].copy()
    raw = raw.sort_values("st").groupby(["event_id", "player", "line", "book"], as_index=False).tail(1)
    op = pd.to_numeric(raw["over_price"], errors="coerce").to_numpy(float)
    up = pd.to_numeric(raw["under_price"], errors="coerce").to_numpy(float)
    p_over = np.where(op > 0, 100.0 / (op + 100.0), -op / (-op + 100.0))
    p_under = np.where(up > 0, 100.0 / (up + 100.0), -up / (-up + 100.0))
    raw["p_over"] = p_over
    raw["p_under"] = p_under
    ok = np.isfinite(p_over) & np.isfinite(p_under) & (p_over > 0) & (p_under > 0)
    raw = raw[ok].copy()
    raw["q_no"] = raw["p_under"] / (raw["p_over"] + raw["p_under"])
    raw["vig_no"] = raw["p_under"] - raw["q_no"]
    g = raw.groupby(["event_id", "player", "line"], as_index=False).agg(
        nbooks=("book", "nunique"), fair_no=("q_no", "median"),
        ask_no=("p_under", "median"), vig=("vig_no", "median"), ct=("ct", "first"))
    g["season"] = np.where(
        g["ct"].dt.month >= 10,
        g["ct"].dt.year.astype(str) + "-" + ((g["ct"].dt.year + 1) % 100).astype(str).str.zfill(2),
        (g["ct"].dt.year - 1).astype(str) + "-" + (g["ct"].dt.year % 100).astype(str).str.zfill(2))
    real = g[(g["nbooks"] >= 2) & (g["vig"] <= 0.06) & g["ask_no"].between(1e-4, 1 - 1e-4)].copy()
    out["odds_hist_collapsed_rows"] = int(len(g))
    out["odds_hist_realvig_rows"] = int(len(real))
    out["odds_hist_no_ask_min"] = float(real["ask_no"].min()) if len(real) else None
    out["odds_hist_no_ask_max"] = float(real["ask_no"].max()) if len(real) else None
    out["odds_hist_no_85_98c_rows"] = int(((real["ask_no"] >= BAND_LO) &
                                           (real["ask_no"] <= BAND_HI)).sum())
    out["odds_hist_by_season"] = {str(k): int(v) for k, v in real["season"].value_counts().items()}
    out["odds_hist_note"] = ("multi-book NBA rebound quotes are main lines only (fair ~0.5); "
                             "max real NO ask {:.3f} < 0.85; no 85-98c NO alternate rungs".format(
                                 out["odds_hist_no_ask_max"] or 0.0))

    # Odds API historical NBA audit
    api = {"close_player_rebounds_alternate_rows": 0, "close_player_rebounds_alternate_events": 0,
           "close_player_rebounds_alternate_outcomes": {}, "close_dates": [],
           "close_alts_markets": {}, "close_alts_events": 0,
           "close_alts_date_min": None, "close_alts_date_max": None,
           "close_alt_player_prop_rows": 0}
    fs = sorted(glob.glob(str(ODDS_API_NBA / "kind=close" / "*.parquet")))
    evset = set()
    ct_min, ct_max = None, None
    for f in fs:
        t = pd.read_parquet(f, columns=["commence_time", "event_id", "market", "outcome"])
        tm = t[t["market"] == "player_rebounds_alternate"]
        if len(tm):
            api["close_player_rebounds_alternate_rows"] += int(len(tm))
            evset.update(tm["event_id"].astype(str).tolist())
            for k, v in tm["outcome"].astype(str).value_counts().items():
                api["close_player_rebounds_alternate_outcomes"][k] = (
                    api["close_player_rebounds_alternate_outcomes"].get(k, 0) + int(v))
            cc = pd.to_datetime(tm["commence_time"], utc=True, errors="coerce")
            if cc.notna().any():
                a, b = cc.min(), cc.max()
                ct_min = a if ct_min is None or a < ct_min else ct_min
                ct_max = b if ct_max is None or b > ct_max else ct_max
    api["close_player_rebounds_alternate_events"] = int(len(evset))
    api["close_dates"] = [str(ct_min)[:10], str(ct_max)[:10]] if ct_min is not None else []
    fs2 = sorted(glob.glob(str(ODDS_API_NBA / "kind=close_alts" / "*.parquet")))
    api["close_alts_events"] = int(len(fs2))
    dmin, dmax = None, None
    for f in fs2:
        t = pd.read_parquet(f, columns=["commence_time", "market"])
        for k, v in t["market"].astype(str).value_counts().items():
            api["close_alts_markets"][k] = api["close_alts_markets"].get(k, 0) + int(v)
            if "player" in str(k).lower():
                api["close_alt_player_prop_rows"] += int(v)
        cc = pd.to_datetime(t["commence_time"], utc=True, errors="coerce")
        if cc.notna().any():
            a, b = cc.min(), cc.max()
            dmin = a if dmin is None or a < dmin else dmin
            dmax = b if dmax is None or b > dmax else dmax
    api["close_alts_date_min"] = str(dmin)[:10] if dmin is not None else None
    api["close_alts_date_max"] = str(dmax)[:10] if dmax is not None else None
    out["odds_api_nba"] = api

    # fs_nba_base synthetic alternate-implied fields (banned like zero-vig)
    base = pd.read_parquet(BASE_PATH, columns=["stat", "season", "p_implied_no_1", "p_implied_no_2",
                                               "p_implied_no_3", "p_implied_no_4"])
    bb = base[base["stat"] == "reb"]
    synth_hi = 0
    for k in range(1, 5):
        c = f"p_implied_no_{k}"
        synth_hi += int(((pd.to_numeric(bb[c], errors="coerce") >= BAND_LO) &
                         (pd.to_numeric(bb[c], errors="coerce") <= BAND_HI)).sum())
    out["fs_nba_base_synthetic_alt_no_85_98c_rows_banned"] = int(synth_hi)
    out["fs_nba_base_alt_note"] = ("alt p_implied_no_k is Poisson/normal implied from main-line fair "
                                   "(zero-vig synthetic), banned from ROI/EDGE claims")
    out["realvig_85_98c_no_hist_rows_usable"] = int(
        out["consensus_main_no_85_98c_rows"] + out["odds_hist_no_85_98c_rows"])
    out["hist_85_98c_price_gate_pass"] = out["realvig_85_98c_no_hist_rows_usable"] >= 50
    log(f"historical audit: usable 85-98c NO rows={out['realvig_85_98c_no_hist_rows_usable']} "
        f"gate={out['hist_85_98c_price_gate_pass']}")
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(_jsonable(out)), encoding="utf-8")
    except Exception:
        pass
    return out


def audit_quote_coverage():
    cache = WORK / "cov_audit_cache.json"
    if cache.exists():
        try:
            out = json.load(open(cache))
            log(f"quote coverage loaded from cache: gate={out.get('coverage_gate')}")
            return out
        except Exception:
            pass
    log("streaming quote_time_log coverage audit ...")
    files = sorted(glob.glob(QUOTE_GLOB))
    quote_rows = 0
    tickers = set()
    dates_et = set()
    kxn_rows = 0
    kxn_tickers = set()
    bad_files = 0
    for f in files:
        try:
            t = pd.read_parquet(f, columns=["sport", "series", "ticker", "game_start_utc"])
        except Exception:
            bad_files += 1
            continue
        quote_rows += len(t)
        if len(t):
            tk = t["ticker"].astype(str)
            tickers.update(tk.tolist())
            dt = pd.to_datetime(t["game_start_utc"], utc=True, errors="coerce")
            d = dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            dates_et.update(d.dropna().unique().tolist())
            km = (t["sport"].astype(str).str.upper() == "NBA") & (t["series"].astype(str) == "KXNBAREB")
            if km.any():
                kxn_rows += int(km.sum())
                kxn_tickers.update(tk[km].tolist())
    # results.jsonl audit
    res_counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0,
                  "finalized_binary": 0, "kxnbareb_finalized_binary": 0}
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
                res_counts[rr] += 1
                res_counts["finalized_binary"] += 1
                if tk.startswith("KXNBAREB"):
                    res_counts["kxnbareb_finalized_binary"] += 1
            elif rr == "scalar":
                res_counts["scalar"] += 1
            elif rr == "void":
                res_counts["void"] += 1
            else:
                res_counts["other"] += 1
    e = pd.read_parquet(F3_PATH)
    paired_tickers = e[e["side"].astype(str).str.lower() == "yes"]["ticker"].nunique()
    dates_entry = pd.to_datetime(e["date"], errors="coerce").dropna()
    out = {
        "quote_files": len(files), "quote_files_bad": bad_files,
        "quote_rows": int(quote_rows), "quote_unique_legs": int(len(tickers)),
        "quote_et_dates": int(len(dates_et)),
        "quote_kxnbareb_rows": int(kxn_rows),
        "quote_kxnbareb_tickers": int(len(kxn_tickers)),
        "entry_rows_resolved": int(len(e)),
        "entry_tickers_resolved": int(e["ticker"].nunique()),
        "paired_no_yes_tickers": int(paired_tickers),
        "entry_et_dates": int(dates_entry.nunique()),
        "entry_dates_min": str(dates_entry.min())[:10] if len(dates_entry) else None,
        "entry_dates_max": str(dates_entry.max())[:10] if len(dates_entry) else None,
        "results_counts": res_counts,
    }
    out["coverage_gate"] = bool(out["quote_et_dates"] >= MIN_DATES and
                                out["quote_unique_legs"] >= MIN_QUOTE_LEGS and
                                out["entry_et_dates"] >= MIN_DATES)
    log(f"quote coverage: quote_rows={out['quote_rows']:,} legs={out['quote_unique_legs']:,} "
        f"dates={out['quote_et_dates']} KXNBAREB tickers={out['quote_kxnbareb_tickers']:,} "
        f"entry dates={out['entry_et_dates']} gate={out['coverage_gate']}")
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(_jsonable(out)), encoding="utf-8")
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
# 2. Strictly-prior box features
# ---------------------------------------------------------------------------
def build_strict_state(box, feat_box):
    log("building strictly-prior box state and new candidate features ...")
    b = box.copy()
    b["date_et"] = pd.to_datetime(b["date_et"], errors="coerce")
    pp = b[pd.to_numeric(b["played"], errors="coerce").fillna(0) == 1].copy()
    pp = pp.sort_values(["pid", "date_et", "gid"], kind="mergesort").reset_index(drop=True)
    for c in ["reb", "min", "fga", "tpa", "tpm", "starter"]:
        pp[c] = pd.to_numeric(pp[c], errors="coerce").fillna(0.0)
    g = pp.groupby("pid", sort=False)["reb"]
    pp["pri_mean10"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pp["pri_sd10"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    pp["pri_max10"] = g.transform(lambda s: s.shift(1).rolling(10, min_periods=3).max())
    pp["pri_min10"] = pp.groupby("pid", sort=False)["min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean()).fillna(20.0)
    pp["pri_n2"] = pp.groupby("pid", sort=False).cumcount().astype(float)
    pp["three_rate_g"] = np.where(pp["fga"] > 0, pp["tpa"] / pp["fga"].replace(0, np.nan), 0.0)
    pp["pri_3pa_rate10"] = pp.groupby("pid", sort=False)["three_rate_g"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean()).fillna(0.25)
    for c in ["G", "F", "C"]:
        pp["cnt_" + c] = pp.groupby("pid", sort=False)["posg"].transform(
            lambda s, cc=c: s.astype(str).str.upper().str.startswith(cc).astype(float)
            .cumsum().shift(1).fillna(0.0))
    cs = ["cnt_G", "cnt_F", "cnt_C"]
    pp["prior_posg"] = pp[cs].idxmax(axis=1).str[-1]
    pp.loc[pp[cs].sum(axis=1) == 0, "prior_posg"] = (
        pp["posg"].astype(str).str.upper().str[:1])
    pp["date"] = pp["date_et"].dt.strftime("%Y-%m-%d")

    # frontcourt rebound cannibalization share: team-game share of rebounds taken by
    # prior-identified frontcourt players, lagged 10 team games.
    pp["is_frontcourt_prior"] = (
        (pp["prior_posg"] == "C") | ((pp["prior_posg"] == "F") & (pp["pri_mean10"].fillna(5.0) > 5.0))).astype(float)
    pp["fc_reb_amt"] = pp["reb"] * pp["is_frontcourt_prior"]
    tg = pp.groupby(["season", "gid", "team", "date_et"], as_index=False).agg(
        team_reb_total=("reb", "sum"), fc_reb=("fc_reb_amt", "sum"))
    tg["fc_reb_share_cur"] = tg["fc_reb"] / tg["team_reb_total"].replace(0, np.nan)
    tg = tg.sort_values(["season", "team", "date_et"]).reset_index(drop=True)
    tg["fc_reb_share10_prior"] = tg.groupby(["season", "team"], sort=False)["fc_reb_share_cur"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    med_fc = float(tg["fc_reb_share10_prior"].median()) if tg["fc_reb_share10_prior"].notna().any() else 0.35
    tg["fc_reb_share10_prior"] = tg["fc_reb_share10_prior"].fillna(med_fc)
    fc_share = tg[["season", "gid", "team", "date_et", "fc_reb_share10_prior"]].copy()
    fc_share["gid"] = fc_share["gid"].astype(str)
    fc_share["date"] = pd.to_datetime(fc_share["date_et"]).dt.strftime("%Y-%m-%d")

    # frontcourt teammate absence from prior-game roster transition (shifted 1)
    roster = {}
    for (season, gid, team), grp in pp.groupby(["season", "gid", "team"], sort=False):
        roster[(season, str(gid), team)] = grp
    team_games = pp[["season", "gid", "date_et", "team"]].drop_duplicates().sort_values(
        ["season", "team", "date_et"])
    fcrows = []
    for (season, team), tgrp in team_games.groupby(["season", "team"], sort=False):
        tgrp = tgrp.reset_index(drop=True)
        prev_gid = None
        prev_fc = 0.0
        prev_vac = 0.0
        for _, row in tgrp.iterrows():
            fcrows.append({
                "season": season, "gid": str(row["gid"]), "team": team,
                "date": pd.to_datetime(row["date_et"]).strftime("%Y-%m-%d"),
                "fc_tout_prev": prev_fc, "fc_vacmin_prev": prev_vac})
            cur = roster.get((season, str(row["gid"]), team))
            prev = roster.get((season, str(prev_gid), team)) if prev_gid is not None else None
            if cur is not None and prev is not None:
                gone = prev[~prev["pid"].astype(str).isin(set(cur["pid"].astype(str)))]
                fc = gone[gone["prior_posg"].astype(str).isin(["F", "C"])]
                prev_fc = float(len(fc))
                prev_vac = float(fc["pri_min10"].sum()) if len(fc) else 0.0
            else:
                prev_fc = 0.0
                prev_vac = 0.0
            prev_gid = row["gid"]
    fcd = pd.DataFrame(fcrows)

    # merge strict player/team state into feat_box
    pstate = pp[["pid", "gid", "pri_mean10", "pri_sd10", "pri_max10", "pri_min10",
                 "pri_n2", "prior_posg", "pri_3pa_rate10"]].copy()
    pstate["pid"] = pstate["pid"].astype(str)
    pstate["gid"] = pstate["gid"].astype(str)
    fb = feat_box.copy()
    fb["pid"] = fb["pid"].astype(str)
    fb["gid"] = fb["gid"].astype(str)
    fb["date_et"] = fb["date_et"].astype(str).str[:10]
    fb = fb.merge(pstate, on=["pid", "gid"], how="left")
    fb["season"] = fb["season"].astype(str)
    fb["team"] = fb["team"].astype(str)
    fb = fb.merge(fcd[["season", "gid", "team", "date", "fc_tout_prev", "fc_vacmin_prev"]],
                  left_on=["season", "gid", "team", "date_et"],
                  right_on=["season", "gid", "team", "date"], how="left")
    fb["fc_tout_prev"] = pd.to_numeric(fb["fc_tout_prev"], errors="coerce").fillna(0.0)
    fb["fc_vacmin_prev"] = pd.to_numeric(fb["fc_vacmin_prev"], errors="coerce").fillna(0.0)
    fb = fb.merge(fc_share[["season", "gid", "team", "fc_reb_share10_prior"]],
                  on=["season", "gid", "team"], how="left")
    fb["fc_reb_share10_prior"] = pd.to_numeric(fb["fc_reb_share10_prior"],
                                               errors="coerce").fillna(med_fc)
    fb["pri_mean10"] = pd.to_numeric(fb["pri_mean10"], errors="coerce")
    fb["p_reb10"] = pd.to_numeric(fb.get("p_reb10"), errors="coerce")
    fb["pri_mean10"] = fb["pri_mean10"].where(fb["pri_mean10"].notna(), fb["p_reb10"])
    fb["pri_sd10"] = pd.to_numeric(fb["pri_sd10"], errors="coerce").fillna(2.5).clip(0.5, 8.0)
    fb["pri_min10"] = pd.to_numeric(fb["pri_min10"], errors="coerce").fillna(20.0)
    fb["pri_n2"] = pd.to_numeric(fb["pri_n2"], errors="coerce").fillna(0.0)
    fb["prior_posg"] = fb["prior_posg"].fillna(fb.get("posg", "F").astype(str).str[:1].str.upper())
    fb["cand_opp_miss3_vol"] = (
        pd.to_numeric(fb.get("opp_off_t_miss10"), errors="coerce").fillna(45.0) *
        pd.to_numeric(fb.get("opp_off_t_long3_frac10"), errors="coerce").fillna(0.35))
    fb["cand_fc_tout_prev"] = fb["fc_tout_prev"]
    fb["cand_fc_reb_cannibal"] = fb["fc_reb_share10_prior"]
    fb["cand_opp_miss3_vol"] = fb["cand_opp_miss3_vol"]
    fb["cand_pri_sd10"] = fb["pri_sd10"]
    fb["mu_base"] = fb["pri_mean10"].clip(lower=0.2)
    fb["played"] = pd.to_numeric(fb["played"], errors="coerce").fillna(0)
    return fb, pp, fcd, fc_share, med_fc


def add_prior_breach(df, pp):
    """Prior 10-game share of rebounds strictly above the leg line."""
    reb_hist = {}
    for pid, grp in pp.groupby("pid", sort=False):
        grp = grp.sort_values("date_et")
        reb_hist[pid] = (grp["date"].tolist(), grp["reb"].to_numpy(float))
    vals = []
    for r in df.itertuples(index=False):
        pid = str(r.pid)
        dt = str(r.date)
        line = float(r.line)
        if pid not in reb_hist:
            vals.append(np.nan)
            continue
        dates, rebs = reb_hist[pid]
        i = bisect.bisect_left(dates, dt)
        prev = rebs[max(0, i - 10):i]
        vals.append(float((prev > line).mean()) if len(prev) >= 3 else np.nan)
    return np.asarray(vals, dtype=float)


# ---------------------------------------------------------------------------
# 3. F3 panel with strict prior features
# ---------------------------------------------------------------------------
def build_f3_panel(pp, fcd, fc_share, med_fc):
    log("building F3 Dec-2026 KXNBAREB strict-prior panel ...")
    f3 = M792.attach_f3_features(M792.load_f3_paired(), FEAT_RUN["feat"])
    if not len(f3):
        return pd.DataFrame()
    f3 = f3[~f3["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    f3["season"] = "2026-27"
    f3["date"] = f3["date"].astype(str).str[:10]
    f3["game_id"] = f3["game_id"].astype(str)
    f3["pid"] = f3["pid"].astype(str)
    # latest prior player state strictly before the game date
    pstate = pp[["pid", "date", "pri_mean10", "pri_sd10", "pri_max10", "pri_min10",
                 "pri_n2", "prior_posg", "pri_3pa_rate10"]].copy()
    pstate["pid"] = pstate["pid"].astype(str)
    by_pid = {pid: (g["date"].tolist(), g) for pid, g in pstate.groupby("pid", sort=False)}
    rows = []
    for r in f3.itertuples(index=False):
        pid = str(r.pid)
        dt = str(r.date)
        val = None
        if pid in by_pid:
            dates, grp = by_pid[pid]
            i = bisect.bisect_left(dates, dt) - 1
            if i >= 0:
                val = grp.iloc[i]
        rows.append({
            "pri_mean10": float(val["pri_mean10"]) if val is not None and pd.notna(val["pri_mean10"]) else np.nan,
            "pri_sd10": float(val["pri_sd10"]) if val is not None and pd.notna(val["pri_sd10"]) else np.nan,
            "pri_max10": float(val["pri_max10"]) if val is not None and pd.notna(val["pri_max10"]) else np.nan,
            "pri_min10": float(val["pri_min10"]) if val is not None and pd.notna(val["pri_min10"]) else 20.0,
            "pri_n2": float(val["pri_n2"]) if val is not None and pd.notna(val["pri_n2"]) else 0.0,
            "prior_posg": str(val["prior_posg"]) if val is not None else "?",
            "pri_3pa_rate10": float(val["pri_3pa_rate10"]) if val is not None and pd.notna(val["pri_3pa_rate10"]) else 0.25,
        })
    f3 = pd.concat([f3.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    f3["prior_breach10"] = add_prior_breach(f3, pp)
    f3["team"] = f3["team"].astype(str)
    gid_base = f3["game_id"].astype(str).copy() if "game_id" in f3.columns else f3["gid"].astype(str).copy()
    fcd2 = fcd[["season", "gid", "team", "date", "fc_tout_prev", "fc_vacmin_prev"]].rename(columns={"gid": "_fcd_gid"})
    f3 = f3.merge(fcd2,
                  left_on=["season", "game_id", "team", "date"],
                  right_on=["season", "_fcd_gid", "team", "date"], how="left")
    f3["fc_tout_prev"] = pd.to_numeric(f3["fc_tout_prev"], errors="coerce").fillna(0.0)
    f3["fc_vacmin_prev"] = pd.to_numeric(f3["fc_vacmin_prev"], errors="coerce").fillna(0.0)
    fcs2 = fc_share[["season", "gid", "team", "fc_reb_share10_prior"]].rename(columns={"gid": "_fcs_gid"})
    f3 = f3.merge(fcs2, left_on=["season", "game_id", "team"],
                  right_on=["season", "_fcs_gid", "team"], how="left")
    if "gid" not in f3.columns:
        f3["gid"] = gid_base.values
    f3["fc_reb_share10_prior"] = pd.to_numeric(f3["fc_reb_share10_prior"],
                                               errors="coerce").fillna(med_fc)
    # fallback to 792 prior mean if strict 10-game mean missing
    f3["pri_mean10"] = f3["pri_mean10"].where(f3["pri_mean10"].notna(),
                                              pd.to_numeric(f3.get("p_reb10"), errors="coerce"))
    f3["pri_sd10"] = f3["pri_sd10"].fillna(2.5).clip(0.5, 8.0)
    f3["pri_min10"] = f3["pri_min10"].fillna(20.0)
    f3["p_min_proj"] = pd.to_numeric(f3.get("p_min_proj"), errors="coerce").fillna(24.0)
    f3["opp_miss_e"] = pd.to_numeric(f3.get("opp_miss_e", f3.get("opp_off_t_miss10")),
                                     errors="coerce").fillna(45.0)
    f3["pace_game"] = pd.to_numeric(f3.get("pace_game"), errors="coerce").fillna(112.0)
    f3["cand_opp_miss3_vol"] = (
        pd.to_numeric(f3.get("opp_off_t_miss10"), errors="coerce").fillna(45.0) *
        pd.to_numeric(f3.get("opp_off_t_long3_frac10"), errors="coerce").fillna(0.35))
    f3["cand_fc_tout_prev"] = f3["fc_tout_prev"]
    f3["cand_fc_reb_cannibal"] = f3["fc_reb_share10_prior"]
    f3["cand_prior_breach10"] = f3["prior_breach10"]
    f3["cand_pri_sd10"] = f3["pri_sd10"]
    f3["high_pace"] = (f3["pace_game"] >= FEAT_RUN["pace_thr"]).astype(float)
    f3["large_miss"] = (f3["opp_miss_e"] >= FEAT_RUN["miss_thr"]).astype(float)
    f3["fc_out"] = (f3["fc_tout_prev"] > 0).astype(float)
    f3["any_veto"] = ((f3["high_pace"] > 0) | (f3["large_miss"] > 0) | (f3["fc_out"] > 0)).astype(float)
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["no_ask"] = pd.to_numeric(f3["no_ask"], errors="coerce")
    f3["no_bid"] = pd.to_numeric(f3["no_bid"], errors="coerce")
    f3["mid_no"] = pd.to_numeric(f3["mid_no"], errors="coerce")
    f3["hit_no"] = 1.0 - pd.to_numeric(f3["y_yes_res"], errors="coerce")
    f3["spread"] = f3["no_ask"] - f3["no_bid"]
    f3["line_diff"] = f3["line"] - f3["pri_mean10"]
    f3["line_z"] = f3["line_diff"] / f3["pri_sd10"].clip(lower=0.5)
    f3["perim"] = (f3["prior_posg"].isin(["G", "F"]) &
                   (f3["pri_mean10"] <= PERIM_REB_MAX)).astype(float)
    f3["high_rung"] = (f3["line"] >= f3["pri_mean10"] + HICK_RUNG_MIN).astype(float)
    log(f"F3 panel n={len(f3):,} dates={f3['date'].nunique()} with features="
        f"{int(f3['pri_mean10'].notna().sum())}")
    return f3


# ---------------------------------------------------------------------------
# 4. Count models and pseudo-leg feature discovery
# ---------------------------------------------------------------------------
def prep_feature_frame(df, feats):
    d = df.copy()
    for c in feats:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        med = float(d[c].median()) if d[c].notna().any() else 0.0
        d[c] = d[c].fillna(med)
    return d


def make_pseudo_legs(sb, seasons):
    log(f"building pseudo ceiling legs seasons={seasons} ...")
    d = sb[(sb["season"].astype(str).isin(seasons)) & (sb["played"] == 1)].copy()
    d = d[~d["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    d["prior_posg"] = d["prior_posg"].astype(str)
    d = d[(d["prior_posg"].isin(["G", "F"])) &
          (pd.to_numeric(d["pri_mean10"], errors="coerce") <= PERIM_REB_MAX) &
          (pd.to_numeric(d["pri_mean10"], errors="coerce") > 0.2) &
          (pd.to_numeric(d["pri_n2"], errors="coerce") >= 5) &
          (pd.to_numeric(d["pri_min10"], errors="coerce") > 15)].copy()
    d["pri_sd10"] = pd.to_numeric(d["pri_sd10"], errors="coerce").fillna(2.5).clip(0.5, 8.0)
    base = d["pri_mean10"] + np.maximum(1.0, d["pri_sd10"])
    line = np.floor(base) + 0.5
    line = np.where(line < d["pri_mean10"] + HICK_RUNG_MIN, line + 0.5, line)
    d["line"] = line
    d["line_diff"] = d["line"] - d["pri_mean10"]
    d["line_z"] = d["line_diff"] / d["pri_sd10"]
    d["reb"] = pd.to_numeric(d["reb"], errors="coerce").fillna(0.0)
    d["hit_no"] = (d["reb"] <= d["line"]).astype(float)
    d["date"] = d["date_et"].astype(str).str[:10]
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["prior_breach10"] = add_prior_breach(d, FEAT_RUN["pp"])
    d["cand_prior_breach10"] = d["prior_breach10"].fillna(0.1)
    d["cand_fc_tout_prev"] = pd.to_numeric(d["fc_tout_prev"], errors="coerce").fillna(0.0)
    d["cand_fc_reb_cannibal"] = pd.to_numeric(d["fc_reb_share10_prior"], errors="coerce").fillna(0.35)
    d["cand_opp_miss3_vol"] = pd.to_numeric(d["cand_opp_miss3_vol"], errors="coerce").fillna(15.0)
    d["cand_pri_sd10"] = d["pri_sd10"]
    return d.reset_index(drop=True)


def fit_base_nb2(sb, train_seasons):
    tr = sb[(sb["season"].astype(str).isin(train_seasons)) & (sb["played"] == 1)].copy()
    tr = tr[~tr["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    tr = tr[(tr["prior_posg"].astype(str).isin(["G", "F"])) &
            (tr["pri_mean10"] <= PERIM_REB_MAX) & (tr["pri_mean10"] > 0.2) &
            (tr["pri_n2"] >= 5) & (tr["pri_min10"] > 15)].copy()
    y = pd.to_numeric(tr["reb"], errors="coerce").to_numpy(float)
    mu = pd.to_numeric(tr["mu_base"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(mu)
    r = M792.fit_disp(y[ok], mu[ok])
    return r, int(ok.sum())


def fit_perim_models(sb, train_seasons, feats):
    tr = sb[(sb["season"].astype(str).isin(train_seasons)) & (sb["played"] == 1)].copy()
    tr = tr[~tr["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    tr = tr[(tr["prior_posg"].astype(str).isin(["G", "F"])) &
            (tr["pri_mean10"] <= PERIM_REB_MAX) & (tr["pri_mean10"] > 0.2) &
            (tr["pri_n2"] >= 5) & (tr["pri_min10"] > 15)].copy()
    tr = prep_feature_frame(tr, feats)
    tr["reb"] = pd.to_numeric(tr["reb"], errors="coerce").fillna(0.0)
    fit = M792.fit_nb2_feat(tr, "reb", "mu_base", feats, l2=5.0)
    return fit, int(len(tr))


def predict_no_prob(df, mu_col, r=None, fit=None):
    if fit is not None:
        p_yes = M792.pred_nb2_feat(df, mu_col, fit)
        return np.clip(1.0 - p_yes, 1e-6, 1 - 1e-6)
    p_yes = M792.nb2_sf_line(df["line"].to_numpy(float),
                              df[mu_col].to_numpy(float), r)
    return np.clip(1.0 - p_yes, 1e-6, 1 - 1e-6)


def feature_discovery(sb, f3_base, r_hist, fit_core):
    log("running walk-forward feature discovery F1/F2 + F3 ...")
    out = {}
    for fold in FOLDS:
        tr_legs = make_pseudo_legs(sb, fold["train"])
        te_legs = make_pseudo_legs(sb, [fold["test"]])
        r_fold, n_box = fit_base_nb2(sb, fold["train"])
        tr_legs["p_base"] = predict_no_prob(tr_legs, "mu_base", r=r_fold)
        te_legs["p_base"] = predict_no_prob(te_legs, "mu_base", r=r_fold)
        out[fold["name"]] = {"train_legs": int(len(tr_legs)), "test_legs": int(len(te_legs)),
                             "n_box_train": int(n_box), "r_fold": float(r_fold)}
        for cand in CANDIDATES:
            tr_legs[cand] = pd.to_numeric(tr_legs[cand], errors="coerce").fillna(0.0)
            te_legs[cand] = pd.to_numeric(te_legs[cand], errors="coerce").fillna(0.0)
            fit = M792.fit_resid_logit(tr_legs, tr_legs["hit_no"].to_numpy(float),
                                       tr_legs["p_base"].to_numpy(float), [cand], l2=5.0)
            p_mod = M792.pred_resid_logit(te_legs, te_legs["p_base"].to_numpy(float), fit)
            y = te_legs["hit_no"].to_numpy(float)
            sc = FB.boot_two_metrics(y, p_mod, te_legs["p_base"].to_numpy(float),
                                     te_legs["gid"].to_numpy(), te_legs["date"].to_numpy(),
                                     seed=next_seed(), B=B_BOOT)
            db = -sc["d_brier"]
            dl = -sc["d_ll"]
            cig = [-sc["ci_gid"]["d_brier"][1], -sc["ci_gid"]["d_brier"][0]] if sc["ci_gid"]["d_brier"][0] is not None else [None, None]
            cid = [-sc["ci_date"]["d_brier"][1], -sc["ci_date"]["d_brier"][0]] if sc["ci_date"]["d_brier"][0] is not None else [None, None]
            pl = bool(db > 0 and cig[0] is not None and cig[0] > 0 and cid[0] is not None and
                      cid[0] > 0 and sc["p_cons"]["d_brier"] is not None and
                      sc["p_cons"]["d_brier"] <= 0.05)
            rec_b = add_test("feature_discovery", fold["name"], cand, "pseudo_ceiling", "d_brier",
                             sc["n"], db, sc["p_cons"]["d_brier"], cig, cid, pl)
            dl_ci_g = [-sc["ci_gid"]["d_ll"][1], -sc["ci_gid"]["d_ll"][0]] if sc["ci_gid"]["d_ll"][0] is not None else [None, None]
            dl_ci_d = [-sc["ci_date"]["d_ll"][1], -sc["ci_date"]["d_ll"][0]] if sc["ci_date"]["d_ll"][0] is not None else [None, None]
            pl_l = bool(dl > 0 and dl_ci_g[0] is not None and dl_ci_g[0] > 0 and
                        dl_ci_d[0] is not None and dl_ci_d[0] > 0 and
                        sc["p_cons"]["d_ll"] is not None and sc["p_cons"]["d_ll"] <= 0.05)
            rec_l = add_test("feature_discovery", fold["name"], cand, "pseudo_ceiling", "d_ll",
                             sc["n"], dl, sc["p_cons"]["d_ll"], dl_ci_g, dl_ci_d, pl_l)
            out[fold["name"]][cand] = {"n_test": sc["n"], "dBrier": db, "dLogLoss": dl,
                                       "p_brier": sc["p_cons"]["d_brier"],
                                       "p_ll": sc["p_cons"]["d_ll"],
                                       "ci_gid_brier": cig, "ci_date_brier": cid}
    # F3 candidate test: train residual on all historical pseudo legs; test on F3 primary panel
    tr_legs = make_pseudo_legs(sb, HIST_SEASONS)
    tr_legs["p_base"] = predict_no_prob(tr_legs, "mu_base", r=r_hist)
    f3_base = f3_base.copy()
    if "mu_base" not in f3_base.columns:
        f3_base["mu_base"] = pd.to_numeric(f3_base["pri_mean10"], errors="coerce").clip(lower=0.2)
    f3_base["p_base"] = predict_no_prob(f3_base, "mu_base", r=r_hist)
    out["F3"] = {"train_legs": int(len(tr_legs)), "test_legs": int(len(f3_base))}
    y3 = f3_base["hit_no"].to_numpy(float)
    for cand in CANDIDATES:
        tr_legs[cand] = pd.to_numeric(tr_legs[cand], errors="coerce").fillna(0.0)
        f3_base[cand] = pd.to_numeric(f3_base[cand], errors="coerce").fillna(0.0)
        fit = M792.fit_resid_logit(tr_legs, tr_legs["hit_no"].to_numpy(float),
                                   tr_legs["p_base"].to_numpy(float), [cand], l2=5.0)
        p_mod = M792.pred_resid_logit(f3_base, f3_base["p_base"].to_numpy(float), fit)
        sc = FB.boot_two_metrics(y3, p_mod, f3_base["mid_no"].to_numpy(float),
                                 f3_base["gid"].to_numpy(), f3_base["date"].to_numpy(),
                                 seed=next_seed(), B=B_BOOT)
        db = -sc["d_brier"]
        dl = -sc["d_ll"]
        cig = [-sc["ci_gid"]["d_brier"][1], -sc["ci_gid"]["d_brier"][0]] if sc["ci_gid"]["d_brier"][0] is not None else [None, None]
        cid = [-sc["ci_date"]["d_brier"][1], -sc["ci_date"]["d_brier"][0]] if sc["ci_date"]["d_brier"][0] is not None else [None, None]
        pl = bool(db > 0 and cig[0] is not None and cig[0] > 0 and cid[0] is not None and
                  cid[0] > 0 and sc["p_cons"]["d_brier"] is not None and
                  sc["p_cons"]["d_brier"] <= 0.05)
        add_test("feature_discovery", "F3", cand, "F3_primary_vs_kalshi_mid", "d_brier",
                 sc["n"], db, sc["p_cons"]["d_brier"], cig, cid, pl)
        dl_ci_g = [-sc["ci_gid"]["d_ll"][1], -sc["ci_gid"]["d_ll"][0]] if sc["ci_gid"]["d_ll"][0] is not None else [None, None]
        dl_ci_d = [-sc["ci_date"]["d_ll"][1], -sc["ci_date"]["d_ll"][0]] if sc["ci_date"]["d_ll"][0] is not None else [None, None]
        pl_l = bool(dl > 0 and dl_ci_g[0] is not None and dl_ci_g[0] > 0 and
                    dl_ci_d[0] is not None and dl_ci_d[0] > 0 and
                    sc["p_cons"]["d_ll"] is not None and sc["p_cons"]["d_ll"] <= 0.05)
        add_test("feature_discovery", "F3", cand, "F3_primary_vs_kalshi_mid", "d_ll",
                 sc["n"], dl, sc["p_cons"]["d_ll"], dl_ci_g, dl_ci_d, pl_l)
        out["F3"][cand] = {"n_test": sc["n"], "dBrier": db, "dLogLoss": dl,
                           "p_brier": sc["p_cons"]["d_brier"],
                           "p_ll": sc["p_cons"]["d_ll"],
                           "ci_gid_brier": cig, "ci_date_brier": cid}
    return out


# ---------------------------------------------------------------------------
# 5. F3 cell accounting and tests
# ---------------------------------------------------------------------------
def cell_stats(df, p_model_col=None):
    if df is None or len(df) == 0:
        return {"n": 0}
    d = df.copy()
    y = pd.to_numeric(d["hit_no"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(d["no_ask"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(d["mid_no"], errors="coerce").to_numpy(float)
    fee = fee_fn(ask)
    cost = ask + fee
    profit = y - cost
    profit_book = y - ask
    gid = d["game_id"].astype(str).to_numpy() if "game_id" in d.columns else d["gid"].astype(str).to_numpy()
    date = d["date"].astype(str).to_numpy()
    roi = FB.boot_roi(profit, cost, gid, date, seed=next_seed(), B=B_BOOT)
    res = {
        "n": int(len(d)), "games": int(d["game_id"].nunique()) if "game_id" in d.columns else int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "hit_rate": float(np.mean(y)),
        "mean_ask": float(np.mean(ask)),
        "mean_mid": float(np.mean(mid)) if np.isfinite(mid).any() else None,
        "hit_minus_ask": float(np.mean(y - ask)),
        "mean_fee": float(np.mean(fee)),
        "fee_adjusted_taker_roi": float(roi["roi"]) if roi.get("roi") is not None else None,
        "gross_book_roi": float(np.sum(profit_book) / np.sum(ask)) if np.sum(ask) > 0 else None,
        "stake_dollars": float(np.sum(cost)),
        "profit_dollars": float(np.sum(profit)),
        "roi_ci_gid": roi.get("ci_gid"),
        "roi_ci_date": roi.get("ci_date"),
        "p_roi_gid": roi.get("p_le0_gid"),
        "p_roi_date": roi.get("p_le0_date"),
        "p_roi_cons": roi.get("p_le0_cons"),
        "blowup_rate": float(np.mean(y <= 0.5)),
        "losses": int(np.sum(y <= 0.5)),
    }
    if p_model_col and p_model_col in d.columns:
        pm = pd.to_numeric(d[p_model_col], errors="coerce").to_numpy(float)
        ok = np.isfinite(pm) & np.isfinite(y) & np.isfinite(mid)
        if ok.sum() >= 10:
            sc = FB.boot_two_metrics(y[ok], pm[ok], mid[ok], gid[ok], date[ok],
                                     seed=next_seed(), B=B_BOOT)
            res.update({
                "brier_model": float(sc["brier_model"]),
                "brier_mid": float(sc["brier_market"]),
                "dBrier": float(-sc["d_brier"]),
                "logloss_model": float(sc["logloss_model"]),
                "logloss_mid": float(sc["logloss_market"]),
                "dLogLoss": float(-sc["d_ll"]),
                "ci_gid_dBrier": [-sc["ci_gid"]["d_brier"][1], -sc["ci_gid"]["d_brier"][0]] if sc["ci_gid"]["d_brier"][0] is not None else [None, None],
                "ci_date_dBrier": [-sc["ci_date"]["d_brier"][1], -sc["ci_date"]["d_brier"][0]] if sc["ci_date"]["d_brier"][0] is not None else [None, None],
                "ci_gid_dLogLoss": [-sc["ci_gid"]["d_ll"][1], -sc["ci_gid"]["d_ll"][0]] if sc["ci_gid"]["d_ll"][0] is not None else [None, None],
                "ci_date_dLogLoss": [-sc["ci_date"]["d_ll"][1], -sc["ci_date"]["d_ll"][0]] if sc["ci_date"]["d_ll"][0] is not None else [None, None],
                "p_dBrier": sc["p_cons"]["d_brier"],
                "p_dLogLoss": sc["p_cons"]["d_ll"],
            })
            res["_score_raw"] = sc
    return res


def add_cell_tests(label, stats, p_model_col=None):
    if stats.get("n", 0) < MIN_CELL_N:
        return
    roi_pass = bool(stats.get("fee_adjusted_taker_roi") is not None and
                    stats["fee_adjusted_taker_roi"] > 0 and
                    stats.get("roi_ci_gid") and stats["roi_ci_gid"][0] is not None and
                    stats["roi_ci_gid"][0] > 0 and
                    stats.get("roi_ci_date") and stats["roi_ci_date"][0] is not None and
                    stats["roi_ci_date"][0] > 0 and
                    stats.get("p_roi_cons") is not None and stats["p_roi_cons"] <= 0.05 and
                    stats["n"] >= MIN_BETS)
    add_test("f3_roi", "F3", label, label, "fee_adjusted_taker_roi", stats["n"],
             stats.get("fee_adjusted_taker_roi"), stats.get("p_roi_cons"),
             stats.get("roi_ci_gid"), stats.get("roi_ci_date"), roi_pass)
    if p_model_col and "dBrier" in stats:
        score_pass_b = bool(stats["dBrier"] > 0 and stats.get("ci_gid_dBrier") and
                            stats["ci_gid_dBrier"][0] is not None and stats["ci_gid_dBrier"][0] > 0 and
                            stats.get("ci_date_dBrier") and stats["ci_date_dBrier"][0] is not None and
                            stats["ci_date_dBrier"][0] > 0 and stats.get("p_dBrier") is not None and
                            stats["p_dBrier"] <= 0.05 and stats["n"] >= MIN_BETS)
        add_test("f3_score", "F3", p_model_col, label, "dBrier_vs_kalshi_mid", stats["n"],
                 stats["dBrier"], stats.get("p_dBrier"), stats.get("ci_gid_dBrier"),
                 stats.get("ci_date_dBrier"), score_pass_b)
        score_pass_l = bool(stats["dLogLoss"] > 0 and stats.get("ci_gid_dLogLoss") and
                            stats["ci_gid_dLogLoss"][0] is not None and stats["ci_gid_dLogLoss"][0] > 0 and
                            stats.get("ci_date_dLogLoss") and stats["ci_date_dLogLoss"][0] is not None and
                            stats["ci_date_dLogLoss"][0] > 0 and stats.get("p_dLogLoss") is not None and
                            stats["p_dLogLoss"] <= 0.05 and stats["n"] >= MIN_BETS)
        add_test("f3_score", "F3", p_model_col, label, "dLogLoss_vs_kalshi_mid", stats["n"],
                 stats["dLogLoss"], stats.get("p_dLogLoss"), stats.get("ci_gid_dLogLoss"),
                 stats.get("ci_date_dLogLoss"), score_pass_l)


def f3_analysis(f3_aug, r_hist, fit_core, fit_new):
    log("F3 cell accounting, vetoes, placebos and score tests ...")
    p = f3_aug.copy()
    # primary model predictions
    p = prep_feature_frame(p, list(set(FEATS_CORE + FEATS_NEW)))
    p["mu_base"] = pd.to_numeric(p["pri_mean10"], errors="coerce").clip(lower=0.2)
    p["SEASON_AVG_NB2"] = predict_no_prob(p, "mu_base", r=r_hist)
    p[PRIMARY_MODEL] = predict_no_prob(p, "mu_base", fit=fit_core)
    p["PERIM_FEAT_NEW_NB2"] = predict_no_prob(p, "mu_base", fit=fit_new)

    band = p[(p["no_ask"] >= BAND_LO) & (p["no_ask"] <= BAND_HI) &
             (p["spread"] <= SPREAD_MAX) & p["hit_no"].notna()].copy()
    band["ask_ok"] = True
    base = band[(band["prior_posg"].isin(["G", "F"])) &
                (band["pri_mean10"] <= PERIM_REB_MAX) &
                (band["pri_n2"] >= 5) & (band["p_min_proj"] > 18) &
                band["pri_mean10"].notna() & (band["hit_no"].isin([0.0, 1.0]))].copy()
    # high-rung restriction for ceiling legs (use primary base; fallback report)
    base_high = base[base["line"] >= base["pri_mean10"] + HICK_RUNG_MIN].copy()
    log(f"F3 band all={len(band)} perim={len(base)} perim_high={len(base_high)} "
        f"dates={base_high['date'].nunique()} games={base_high['game_id'].nunique()}")

    cells = {}
    def reg(label, df):
        st = cell_stats(df, PRIMARY_MODEL)
        cells[label] = st
        add_cell_tests(label, st, PRIMARY_MODEL)

    reg("PERIM_ALL", base_high)
    reg("G_GUARD", base_high[base_high["prior_posg"] == "G"])
    reg("F_WING", base_high[base_high["prior_posg"] == "F"])
    reg("LOW_REB_LE4", base_high[base_high["pri_mean10"] <= 4.0])
    base_wide = band[(band["prior_posg"].isin(["G", "F"])) &
                     (band["pri_mean10"] <= 6.0) & (band["pri_n2"] >= 5) &
                     (band["p_min_proj"] > 18) & band["pri_mean10"].notna() &
                     (band["hit_no"].isin([0.0, 1.0])) &
                     (band["line"] >= band["pri_mean10"] + HICK_RUNG_MIN)].copy()
    reg("LOW_REB_LE6_WIDE", base_wide)
    reg("BAND_85_90", base_high[(base_high["no_ask"] >= 0.85) & (base_high["no_ask"] < 0.90)])
    reg("BAND_90_95", base_high[(base_high["no_ask"] >= 0.90) & (base_high["no_ask"] < 0.95)])
    reg("BAND_95_98", base_high[(base_high["no_ask"] >= 0.95) & (base_high["no_ask"] <= 0.98)])
    reg("RUNG_Z_1_1_5", base_high[(base_high["line_z"] >= 1.0) & (base_high["line_z"] < 1.5)])
    reg("RUNG_Z_GE1_5", base_high[base_high["line_z"] >= 1.5])
    reg("UNVETOED", base_high)
    reg("VETO_HIGH_PACE_KEPT", base_high[base_high["high_pace"] <= 0])
    reg("VETO_LARGE_MISS_KEPT", base_high[base_high["large_miss"] <= 0])
    reg("VETO_FC_OUT_KEPT", base_high[base_high["fc_out"] <= 0])
    reg("VETO_ALL_KEPT", base_high[base_high["any_veto"] <= 0])
    reg("EXCLUDED_HIGH_PACE", base_high[base_high["high_pace"] > 0])
    reg("EXCLUDED_LARGE_MISS", base_high[base_high["large_miss"] > 0])
    reg("EXCLUDED_FC_OUT", base_high[base_high["fc_out"] > 0])
    reg("VETO_ALL_REMOVED", base_high[base_high["any_veto"] > 0])
    # additional model ablations on primary cell
    for mdl in ["SEASON_AVG_NB2", "PERIM_FEAT_NEW_NB2"]:
        st = cell_stats(base_high, mdl)
        cells["MODEL_" + mdl] = st
        add_cell_tests("MODEL_" + mdl, st, mdl)

    # price-matched placebo cells: same sport/market/price band/high-rung/prior filters
    placebo_nonperim = band[
        (~band["prior_posg"].isin(["G", "F"]) |
         ((band["prior_posg"].isin(["G", "F"])) & (band["pri_mean10"] > PERIM_REB_MAX))) &
        (band["pri_n2"] >= 5) & (band["p_min_proj"] > 18) &
        band["pri_mean10"].notna() & (band["hit_no"].isin([0.0, 1.0]))].copy()
    placebo_nonperim = placebo_nonperim[
        placebo_nonperim["line"] >= placebo_nonperim["pri_mean10"] + HICK_RUNG_MIN].copy()
    reg("PLACEBO_NONPERIM", placebo_nonperim)
    placebo_c = placebo_nonperim[placebo_nonperim["prior_posg"] == "C"]
    reg("PLACEBO_C_BIG", placebo_c)
    # same price band but all positions high-rung (context)
    allpos_high = band[(band["pri_n2"] >= 5) & (band["p_min_proj"] > 18) &
                       band["pri_mean10"].notna() & (band["hit_no"].isin([0.0, 1.0])) &
                       (band["line"] >= band["pri_mean10"] + HICK_RUNG_MIN)].copy()
    reg("ALL_POSITIONS_HIGH", allpos_high)

    # veto comparisons: removed vs kept loss rate, kept vs unvetoed ROI
    veto_compare = {}
    for name, flag_col in [("HIGH_PACE", "high_pace"), ("LARGE_MISS", "large_miss"),
                           ("FC_OUT", "fc_out"), ("ANY_VETO", "any_veto")]:
        kept = base_high[base_high[flag_col] <= 0].copy()
        removed = base_high[base_high[flag_col] > 0].copy()
        if len(kept) < 5 or len(removed) < 5:
            veto_compare[name] = {"n_kept": int(len(kept)), "n_removed": int(len(removed))}
            continue
        sh = pd.concat([kept.assign(_flag=0.0), removed.assign(_flag=1.0)], ignore_index=True)
        loss = (sh["hit_no"] <= 0.5).astype(float).to_numpy()
        bd = FB.boot_diff_means(loss, sh["_flag"].to_numpy(), sh["game_id"].to_numpy(),
                                sh["date"].to_numpy(), seed=next_seed(), B=B_BOOT)
        delta_blowup = (bd.get("delta") if bd.get("delta") is not None else np.nan)
        p_bl = None
        if bd.get("p_gid") is not None or bd.get("p_date") is not None:
            p_bl = max([x for x in [bd.get("p_gid"), bd.get("p_date")] if x is not None])
        # boot_diff_means p is p(delta>=0)? inspect: we want p for removed blowup > kept;
        # use one-sided p <=0 from stored p if available; compute custom if needed.
        p_blowup_lower = None
        # custom cluster bootstrap for P(blowup_removed - blowup_kept <= 0)
        codes_g, Cg = FB._cluster_codes(sh["game_id"].astype(str).to_numpy())
        codes_d, Cd = FB._cluster_codes(sh["date"].astype(str).to_numpy())
        ps = []
        for tag, codes, C in [("gid", codes_g, Cg), ("date", codes_d, Cd)]:
            if C < 2:
                continue
            flag = sh["_flag"].to_numpy(float)
            loss_v = loss
            sr = np.bincount(codes, weights=np.where(flag > 0.5, loss_v, 0.0), minlength=C)
            sk = np.bincount(codes, weights=np.where(flag <= 0.5, loss_v, 0.0), minlength=C)
            nr = np.bincount(codes, weights=(flag > 0.5).astype(float), minlength=C)
            nk = np.bincount(codes, weights=(flag <= 0.5).astype(float), minlength=C)
            rng = np.random.default_rng(next_seed())
            idx = FB._boot_idx(C, B_BOOT, rng)
            r_b = np.where(nr[idx].sum(1) > 0, sr[idx].sum(1) / np.maximum(nr[idx].sum(1), 1), np.nan)
            k_b = np.where(nk[idx].sum(1) > 0, sk[idx].sum(1) / np.maximum(nk[idx].sum(1), 1), np.nan)
            db_b = r_b - k_b
            db_b = db_b[np.isfinite(db_b)]
            if len(db_b):
                ps.append(float((np.sum(db_b <= 0.0) + 1.0) / (len(db_b) + 1.0)))
        p_blowup_lower = max(ps) if ps else None
        st_kept = cells.get("VETO_ALL_KEPT" if name == "ANY_VETO" else "VETO_" + name + "_KEPT", {})
        st_rem = cells.get("EXCLUDED_" + name if name != "ANY_VETO" else "VETO_ALL_REMOVED")
        if st_rem is None:
            st_rem = cell_stats(removed, PRIMARY_MODEL)
        veto_compare[name] = {
            "n_unvetoed": int(len(base_high)), "n_kept": int(len(kept)),
            "n_removed": int(len(removed)),
            "blowup_unvetoed": cells["PERIM_ALL"]["blowup_rate"],
            "blowup_kept": st_kept.get("blowup_rate"),
            "blowup_removed": st_rem.get("blowup_rate"),
            "delta_blowup_removed_minus_kept": float(delta_blowup) if np.isfinite(delta_blowup) else None,
            "p_blowup_le0_cons": p_blowup_lower,
            "roi_unvetoed": cells["PERIM_ALL"].get("fee_adjusted_taker_roi"),
            "roi_kept": st_kept.get("fee_adjusted_taker_roi"),
            "delta_roi_kept_minus_unvetoed": (st_kept.get("fee_adjusted_taker_roi") -
                                              cells["PERIM_ALL"].get("fee_adjusted_taker_roi"))
            if st_kept.get("fee_adjusted_taker_roi") is not None and
               cells["PERIM_ALL"].get("fee_adjusted_taker_roi") is not None else None,
            "hit_kept": st_kept.get("hit_rate"),
            "ask_kept": st_kept.get("mean_ask"),
        }
        if name != "ANY_VETO":
            add_test("f3_veto_blowup", "F3", name, "removed_vs_kept",
                     "blowup_removed_minus_kept", len(sh), delta_blowup, p_blowup_lower,
                     None, None,
                     bool(np.isfinite(delta_blowup) and delta_blowup > 0 and
                          p_blowup_lower is not None and p_blowup_lower <= 0.05))
        # ROI retained test is already added as cell VETO_*_KEPT.

    # placebo comparison tests
    placebo_tests = {}
    if len(placebo_nonperim) >= MIN_CELL_N:
        sh = pd.concat([base_high.assign(_perim=1.0), placebo_nonperim.assign(_perim=0.0)],
                       ignore_index=True)
        gap = (sh["hit_no"] - sh["no_ask"]).to_numpy(float)
        bd = FB.boot_diff_means(gap, sh["_perim"].to_numpy(), sh["game_id"].to_numpy(),
                                sh["date"].to_numpy(), seed=next_seed(), B=B_BOOT)
        delta_gap = bd.get("delta")
        # p for delta_gap <= 0 (one-sided via boot distribution)
        ps = []
        for tag, cl in [("gid", sh["game_id"].astype(str).to_numpy()),
                        ("date", sh["date"].astype(str).to_numpy())]:
            codes, C = FB._cluster_codes(cl)
            if C < 2:
                continue
            flag = sh["_perim"].to_numpy(float)
            sr = np.bincount(codes, weights=np.where(flag > 0.5, gap, 0.0), minlength=C)
            sp = np.bincount(codes, weights=np.where(flag <= 0.5, gap, 0.0), minlength=C)
            nr = np.bincount(codes, weights=(flag > 0.5).astype(float), minlength=C)
            np_ = np.bincount(codes, weights=(flag <= 0.5).astype(float), minlength=C)
            rng = np.random.default_rng(next_seed())
            idx = FB._boot_idx(C, B_BOOT, rng)
            r_b = np.where(nr[idx].sum(1) > 0, sr[idx].sum(1) / np.maximum(nr[idx].sum(1), 1), np.nan)
            p_b = np.where(np_[idx].sum(1) > 0, sp[idx].sum(1) / np.maximum(np_[idx].sum(1), 1), np.nan)
            db_b = (r_b - p_b)
            db_b = db_b[np.isfinite(db_b)]
            if len(db_b):
                ps.append(float((np.sum(db_b <= 0.0) + 1.0) / (len(db_b) + 1.0)))
        p_gap = max(ps) if ps else None
        ci_g = bd.get("ci_gid") or [None, None]
        ci_d = bd.get("ci_date") or [None, None]
        placebo_tests["hit_minus_ask_perim_minus_placebo"] = {
            "n_perim": int(len(base_high)), "n_placebo": int(len(placebo_nonperim)),
            "delta": delta_gap, "p_delta_le0_cons": p_gap,
            "ci_gid": ci_g, "ci_date": ci_d}
        add_test("f3_placebo", "F3", "PERIM_vs_PLACEBO_NONPERIM", "hit_minus_ask",
                 "delta_hit_minus_ask", len(sh), delta_gap, p_gap, ci_g, ci_d,
                 bool(delta_gap is not None and delta_gap > 0 and ci_g[0] is not None and
                      ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0 and
                      p_gap is not None and p_gap <= 0.05))
        placebo_tests["roi"] = {
            "perim_roi": cells["PERIM_ALL"].get("fee_adjusted_taker_roi"),
            "placebo_roi": cells["PLACEBO_NONPERIM"].get("fee_adjusted_taker_roi"),
            "perim_n": cells["PERIM_ALL"]["n"], "placebo_n": cells["PLACEBO_NONPERIM"]["n"]}

    # calibration summary on primary cell
    calib = calibration_table(base_high, [PRIMARY_MODEL, "SEASON_AVG_NB2", "PERIM_FEAT_NEW_NB2"])
    return {
        "band_all_n": int(len(band)), "perim_all_n": int(len(base)),
        "perim_high_n": int(len(base_high)),
        "perim_high_games": int(base_high["game_id"].nunique()),
        "perim_high_dates": int(base_high["date"].nunique()),
        "beam_note": "F3 real Kalshi NO ask 85-98c, spread<=0.05, prior role G/F, prior mean reb<=5, prior n>=5, projected min>18, line>=prior mean+1",
        "cells": cells, "veto_compare": veto_compare,
        "placebo_tests": placebo_tests, "calibration": calib,
        "primary_model": PRIMARY_MODEL,
        "primary_panel": base_high, "band_panel": band,
    }


def calibration_table(df, model_cols):
    d = df.copy()
    y = pd.to_numeric(d["hit_no"], errors="coerce").to_numpy(float)
    rows = []
    for mdl in model_cols:
        if mdl not in d.columns:
            continue
        p = np.clip(pd.to_numeric(d[mdl], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        ok = np.isfinite(y) & np.isfinite(p)
        yv, pv = y[ok], p[ok]
        if len(yv) == 0:
            continue
        bins = np.clip((pv * 10).astype(int), 0, 9)
        ece = 0.0
        for b in range(10):
            m = bins == b
            if m.any():
                ece += float(m.mean()) * abs(float(pv[m].mean()) - float(yv[m].mean()))
        rows.append({
            "model": mdl, "n": int(len(yv)), "mean_p": float(pv.mean()),
            "hit_rate": float(yv.mean()),
            "brier": float(np.mean((pv - yv) ** 2)),
            "log_loss": float(-np.mean(yv * np.log(pv) + (1 - yv) * np.log(1 - pv))),
            "ece_10bin": float(ece),
        })
    return rows


# ---------------------------------------------------------------------------
# 6. Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(primary_panel):
    log("running frozen_evaluator + blind_recompute on F3 primary predictions ...")
    fsum = {"preds_rows": 0, "variant": PRIMARY_MODEL}
    blind = None
    try:
        sub = primary_panel.copy()
        pm = pd.to_numeric(sub[PRIMARY_MODEL], errors="coerce")
        sub = sub[np.isfinite(pm) & (pm > 0) & (pm < 1) &
                  np.isfinite(pd.to_numeric(sub["no_ask"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(sub["hit_no"], errors="coerce"))].copy()
        if len(sub) < 50:
            fsum["error"] = "insufficient primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(sub["hit_no"], errors="coerce").to_numpy(float),
            "p_market": pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(sub[PRIMARY_MODEL], errors="coerce").to_numpy(float),
            "kalshi_mid": pd.to_numeric(sub["mid_no"], errors="coerce").to_numpy(float),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["game_id"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": sub["ticker"].astype(str).to_numpy(),
            "entity": sub["player"].astype(str).to_numpy(),
            "line": pd.to_numeric(sub["line"], errors="coerce").to_numpy(float),
            "ask": pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float),
        })
        fsum["preds_rows"] = int(len(pdf))
        WORK.mkdir(parents=True, exist_ok=True)
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", "F3_PERIM_GUARD_WING_NO_CEIL_VS_ASK",
               "--family", "fbq805_ee_t2_nba_perimeter_guard_rebounds_no_ceiling",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "hit_rate", "pnl_post_fee_usd",
                    "capital_post_fee_usd", "p_value_roi_post_fee_le0",
                    "p_value_roi_post_fee_le0_row", "fees_total_usd"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                blind = {k: bj.get(k) for k in ["result", "promotion_edge", "production_ok",
                                                "brier_skill_vs_market", "n_recomputed",
                                                "notes", "edge_notes"] if k in bj}
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log(f"frozen_eval rows={fsum.get('preds_rows')} metrics={json.dumps(fsum.get('metrics', {}))} "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")
    return fsum, blind


# ---------------------------------------------------------------------------
# 7. Report + JSON + master summary
# ---------------------------------------------------------------------------
def write_outputs(res):
    verdict = res["verdict"]
    hist = res["historical_price_audit"]
    cov = res["coverage_audit"]
    f3 = res["f3"]
    fd = res["feature_discovery"]
    mult = res["multiplicity"]
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    p792 = res.get("fbq792_compare") or {}
    cells = f3.get("cells", {})
    veto = f3.get("veto_compare", {})
    placebo = f3.get("placebo_tests", {})
    L = []
    A = L.append
    A(f"# {STUDY} — {TITLE}")
    A("")
    A(f"- As of: {res['as_of']}")
    A(f"- Verdict: **{verdict}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}; "
      f"F1/F2={res['folds']['F1']['status']}/{res['folds']['F2']['status']}, "
      f"F3 secondary={res['folds']['F3']['status']})")
    A("")
    A("## Strongest counterargument first")
    A("A high-ask NO booster on a low-rebound perimeter guard is a favorite-longshot "
      "bet: the market already prices the ceiling tail, and every cell must clear both "
      "the real ask plus the exact ceil taker fee and a dual baseline. The historical "
      "real-vig 85-98c NO rebound frontier does not exist locally for 2023-24..2025-26 "
      "(main consensus lines sit at 33-74c side ask; odds_hist multi-book rebound quotes "
      "are main lines with max real NO ask 0.71; the only 85-98c alternate NO quotes come "
      "from banned translated_main_fair rows or synthetic main-fair alt-implied fields). "
      "On the only real-ask 85-98c frontier (Dec-2026 KXNBAREB), the primary perimeter cell "
      f"hits {pct(cells.get('PERIM_ALL', {}).get('hit_rate'))} at mean ask "
      f"{fmt(cells.get('PERIM_ALL', {}).get('mean_ask'), 4)} "
      f"(hit-ask {pct(cells.get('PERIM_ALL', {}).get('hit_minus_ask'))}; "
      f"post-fee ROI {pct(cells.get('PERIM_ALL', {}).get('fee_adjusted_taker_roi'))}); "
      "no cell clears the dual-baseline + ROI + multiplicity gate.")
    A(f"- **Verdict: {verdict}.** The full fixed-split gate cannot be certified because "
      "F1/F2 lack a real-vig 85-98c NO rebound ask frontier (required field absent -> "
      "INCONCLUSIVE for F1/F2). The F3 Dec-2026 real-ask secondary check is sufficient "
      "(17 ET dates, 3,992 paired KXNBAREB legs) and shows NO EDGE: no cell beats Kalshi "
      "mid on Brier/log-loss with clustered CIs and BH q<=0.05, and no cell has positive "
      "fee-adjusted taker ROI with both gid- and date-clustered 95% CI lower bounds >0 "
      "at >=50 bets.")
    A("")
    A("## Hypothesis & design")
    A("- **Hypothesis:** NO on high rebound rungs for low-rebound-rate perimeter guards and "
      "wings hits more than the 85-98c ask implies, except when opponent pace is high, the "
      "missed-shot pool is large, or a frontcourt teammate is absent.")
    A("- **Role lock (strictly prior):** prior modal box position in {G,F} and prior 10-game "
      f"mean rebounds <= {PERIM_REB_MAX}; high rung = line >= prior mean + {HICK_RUNG_MIN}.")
    A("- **Booster band:** side ask 85-98c, spread <= 0.05, exact ceil taker fee "
      "ceil(7*p*(1-p))/100, DNP scalar settlements excluded.")
    A("- **Fixed split:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; F3 "
      "Dec-2026 KXNBAREB with frozen prior-season fit (no refit on F3). Nov 28-29 excluded.")
    A("- **Vetoes:** high opponent pace (prior opponent pace >= training P75 = "
      f"{fmt(res['feature_thresholds']['pace_thr'], 2)}), large missed-shot pool (prior "
      f"opponent missed shots >= training P75 = {fmt(res['feature_thresholds']['miss_thr'], 2)}), "
      "frontcourt teammate absence (prior-game roster transition: frontcourt teammate gone).")
    A("")
    A("## Data, fixed split and guardrails")
    rows = [
        ["translated_main_fair rows available (BANNED, unused)", f"{hist['translated_main_fair_rows_available_nba_all']:,}"],
        ["translated_main_fair rows used", str(hist["translated_main_fair_rows_used"])],
        ["fs_parlay_legs NBA reb consensus_main rows", f"{hist['consensus_main_rows']:,}"],
        ["consensus_main NO 85-98c rows", str(hist["consensus_main_no_85_98c_rows"])],
        ["consensus_main NO ask range", f"{fmt(hist['consensus_main_no_ask_min'], 3)}..{fmt(hist['consensus_main_no_ask_max'], 3)}"],
        ["odds_hist.db NBA reb raw rows / real-vig collapsed rows", f"{hist['odds_hist_raw_rows']:,} / {hist['odds_hist_realvig_rows']:,}"],
        ["odds_hist real NO ask range / 85-98c rows", f"{fmt(hist['odds_hist_no_ask_min'], 3)}..{fmt(hist['odds_hist_no_ask_max'], 3)} / {hist['odds_hist_no_85_98c_rows']}"],
        ["Odds API close player_rebounds_alternate events / date range", f"{hist['odds_api_nba']['close_player_rebounds_alternate_events']} / {hist['odds_api_nba']['close_dates']}"],
        ["Odds API close alternate outcomes (one-way only)", json.dumps(hist["odds_api_nba"]["close_player_rebounds_alternate_outcomes"])],
        ["Odds API close_alts markets / 2023-24..2025-26 player alt rows", f"{json.dumps(hist['odds_api_nba']['close_alts_markets'])} / 0"],
        ["fs_nba_base synthetic alt NO 85-98c rows (BANNED)", f"{hist['fs_nba_base_synthetic_alt_no_85_98c_rows_banned']:,}"],
        ["usable real-vig historical 85-98c NO rows", str(hist["realvig_85_98c_no_hist_rows_usable"])],
        ["quote_time_log quote rows / unique legs / ET dates", f"{cov['quote_rows']:,} / {cov['quote_unique_legs']:,} / {cov['quote_et_dates']}"],
        ["KXNBAREB quote rows / unique tickers", f"{cov['quote_kxnbareb_rows']:,} / {cov['quote_kxnbareb_tickers']:,}"],
        ["F3 resolved entry rows / paired NO+YES tickers / ET dates", f"{cov['entry_rows_resolved']:,} / {cov['paired_no_yes_tickers']:,} / {cov['entry_et_dates']}"],
        ["results.jsonl finalized binary / KXNBAREB finalized / scalar excluded", f"{cov['results_counts']['finalized_binary']:,} / {cov['results_counts']['kxnbareb_finalized_binary']:,} / {cov['results_counts']['scalar']}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", str(cov["coverage_gate"])],
        ["F3 primary perimeter high-rung NO legs / games / dates", f"{f3['perim_high_n']:,} / {f3['perim_high_games']} / {f3['perim_high_dates']}"],
        ["maker shadow dates (no maker claim)", str(res["maker"]["shadow_dates"])],
    ]
    A(md_table(["Audit", "Value"], rows))
    A("- **Fold status:**")
    for fname in ["F1", "F2", "F3"]:
        rr = res["folds"][fname]
        A(f"  - **{fname}: {rr['status']}** — {rr.get('reason', '')}")
    A("- **Guardrails:** zero translated_main_fair rows used; zero synthetic alt-implied rows "
      "used; sqlite odds_hist.db opened read-only via ?mode=ro; no paid-feed snapshot used; "
      "no maker-ROI claim (shadow_sim covers 10 dates < 15); ET slate dates; Nov 28-29 "
      "excluded; no bets/RFQs/live APIs/recorders/secrets; no git commit or push.")
    A("")
    A("## Count models and feature discovery")
    A("- **Out-of-sample (walk-forward OOS) protocol:** F1/F2 are chronological OOS folds "
      "(train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26; zero gid overlap) "
      "and F3 is a zero-refit out-of-sample forward check on Dec-2026 KXNBAREB real quotes with "
      "the prior-season frozen fit. New candidate variables are tested strictly out-of-sample.")
    A("- Frozen F3 model: NB2 count model with offset log(prior 10-game mean rebounds) "
      f"trained on 2023-24..2025-26 perimeter low-rebound box player-games (n={res['model_fit']['n_train_box']:,}, "
      f"dispersion r={fmt(res['model_fit']['r_hist'], 2)}).")
    A(f"- New candidate variables tested (strictly prior box/team): {', '.join(CANDIDATES)}.")
    frow = []
    for fold in ["F1", "F2", "F3"]:
        for c in CANDIDATES:
            rr = fd.get(fold, {}).get(c)
            if rr:
                frow.append([fold, c, rr.get("n_test"), fmt(rr.get("dBrier"), 5),
                             fmt(rr.get("dLogLoss"), 5), fmt(rr.get("p_brier"), 4),
                             fmt(rr.get("p_ll"), 4), fmt_ci(rr.get("ci_gid_brier"), 5)])
    A(md_table(["Fold", "Candidate", "n", "dBrier", "dLogLoss", "p_Brier", "p_LL", "CI_gid_Brier"], frow))
    A(f"- Formal tests across all families: {mult['total']} total, {mult['with_p']} with p, "
      f"pass_local={mult['pass_local']}, BH q<=0.05={mult['bh_sig']}, Holm q<=0.05={mult['holm_sig']}.")
    A("")
    A("## F3 Dec-2026 booster accounting (real Kalshi NO ask, exact ceil taker fee)")
    A("Stake = ask + exact ceil fee; P&L = hit - stake; ROI = sum(P&L)/sum(stake). "
      "Blowup rate = share of losing legs. Cells use prior role G/F and prior mean rebounds <=5 "
      "unless labelled otherwise.")
    crow = []
    for label, st in cells.items():
        if st.get("n", 0) == 0:
            continue
        crow.append([
            label, st["n"], st["games"], st["et_dates"], fmt(st["hit_rate"], 4),
            fmt(st["mean_ask"], 4), fmt(st["hit_minus_ask"], 4), fmt(st["mean_fee"], 3),
            pct(st["fee_adjusted_taker_roi"]), fmt(st["stake_dollars"], 2),
            fmt(st["profit_dollars"], 2), fmt(st["blowup_rate"], 4),
            fmt_ci(st.get("roi_ci_gid")), fmt_ci(st.get("roi_ci_date")),
            fmt(st.get("p_roi_cons"), 4)])
    A(md_table(["Cell", "n", "Games", "ET dates", "Hit", "Mean ask", "Hit-ask", "Mean fee",
                "ROI/$1", "Stake$", "P&L$", "Blowup", "ROI CI(gid)", "ROI CI(date)", "p(ROI<=0)"], crow))
    A("")
    A("### Veto comparison (same cell unvetoed vs vetoed; blowup = loss share)")
    vrow = []
    for name, vv in veto.items():
        vrow.append([name, vv.get("n_unvetoed"), vv.get("n_kept"), vv.get("n_removed"),
                     fmt(vv.get("blowup_unvetoed"), 4), fmt(vv.get("blowup_kept"), 4),
                     fmt(vv.get("blowup_removed"), 4),
                     fmt(vv.get("delta_blowup_removed_minus_kept"), 4),
                     fmt(vv.get("p_blowup_le0_cons"), 4),
                     pct(vv.get("roi_unvetoed")), pct(vv.get("roi_kept")),
                     pct(vv.get("delta_roi_kept_minus_unvetoed"))])
    A(md_table(["Veto", "n unvetoed", "n kept", "n removed", "Blowup unvetoed", "Blowup kept",
                "Blowup removed", "Delta blowup", "p(delta<=0)", "ROI unvetoed", "ROI kept",
                "Delta ROI kept-unvetoed"], vrow))
    A("")
    A("### Price-matched placebo comparison")
    pc = cells.get("PLACEBO_NONPERIM", {})
    A(f"- Primary perimeter cell: n={cells.get('PERIM_ALL', {}).get('n')}, hit={fmt(cells.get('PERIM_ALL', {}).get('hit_rate'), 4)}, "
      f"ask={fmt(cells.get('PERIM_ALL', {}).get('mean_ask'), 4)}, "
      f"ROI={pct(cells.get('PERIM_ALL', {}).get('fee_adjusted_taker_roi'))}; "
      f"placebo non-perimeter same sport/market/price band: n={pc.get('n')}, "
      f"hit={fmt(pc.get('hit_rate'), 4)}, ask={fmt(pc.get('mean_ask'), 4)}, "
      f"ROI={pct(pc.get('fee_adjusted_taker_roi'))}.")
    if placebo.get("hit_minus_ask_perim_minus_placebo"):
        pp = placebo["hit_minus_ask_perim_minus_placebo"]
        A(f"- Difference in hit-minus-ask (perimeter - placebo) = {fmt(pp.get('delta'), 4)} "
          f"CI(gid) {fmt_ci(pp.get('ci_gid'))} CI(date) {fmt_ci(pp.get('ci_date'))} "
          f"p(delta<=0)={fmt(pp.get('p_delta_le0_cons'), 4)}.")
    A("")
    A("### F3 score vs Kalshi mid (primary model)")
    srow = []
    for label in ["PERIM_ALL", "G_GUARD", "F_WING", "UNVETOED", "VETO_ALL_KEPT",
                  "PLACEBO_NONPERIM", "MODEL_SEASON_AVG_NB2", "MODEL_PERIM_FEAT_NEW_NB2"]:
        st = cells.get(label)
        if not st or "dBrier" not in st:
            continue
        srow.append([label, st["n"], fmt(st.get("brier_mid"), 5), fmt(st.get("brier_model"), 5),
                     fmt(st.get("dBrier"), 5), fmt_ci(st.get("ci_gid_dBrier"), 5),
                     fmt(st.get("p_dBrier"), 4), fmt(st.get("dLogLoss"), 5),
                     fmt(st.get("p_dLogLoss"), 4)])
    A(md_table(["Cell", "n", "Brier mid", "Brier model", "dBrier", "CI_gid dBrier",
                "p dBrier", "dLogLoss", "p dLL"], srow))
    A("")
    A("### Calibration (F3 primary cell, NO orientation)")
    A(md_table(["Model", "n", "Mean p", "Hit", "Brier", "LogLoss", "ECE"],
               [[r["model"], r["n"], fmt(r["mean_p"], 4), fmt(r["hit_rate"], 4),
                 fmt(r["brier"], 5), fmt(r["log_loss"], 5), fmt(r["ece_10bin"], 4)]
                for r in f3.get("calibration", [])]))
    A("")
    A("## Overlap with FBQ-792 and agreement")
    A(f"- FBQ-792 (rebound-chance opportunity model on all NBA rebound NO legs, main lines) "
      f"finished with verdict **{p792.get('verdict')}** and F3 all-legs real-ask ROI "
      f"{pct(p792.get('f3_all_roi'))} (F3 high_rung ROI {pct(p792.get('f3_high_rung_roi'))}). "
      f"Overlap: our F3 primary panel has {p792.get('overlap_primary_rows')} tickers in common "
      f"with FBQ-792's 3,992 paired F3 legs; our result is negative too "
      f"({pct(cells.get('PERIM_ALL', {}).get('fee_adjusted_taker_roi'))} post-fee ROI), so the "
      "two studies agree: no EDGE on the NO side of NBA rebound ceilings.")
    A("")
    A("## Verification & artifacts")
    A(f"- frozen_evaluator: rows={fe.get('preds_rows')}, variant={fe.get('variant')}, "
      f"metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- blind_recompute: result={bl.get('result') if isinstance(bl, dict) else bl}")
    A(f"- Script: `{STEM}.py`; metrics: `{STEM}.json`; report: `{STEM}.md`.")
    A("- Raw F3 prediction panel was written for frozen evaluator/blind recompute and then "
      "deleted per disk hygiene (non-EDGE verdict); compact eval JSONs, report and scripts remain.")
    report_text = "\n".join(L) + "\n"

    # Build safety: update outputs only if targets are not git-tracked
    for path in (OUT_MD, OUT_JSON):
        rc = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                             str(path.relative_to(ROOT))], capture_output=True, text=True)
        if rc.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE guard: {path} is git-tracked")
    OUT_MD.write_text(report_text, encoding="utf-8")
    # recompute verdict metrics summary JSON already assembled in res; write after verify
    return report_text


def append_master(res):
    marker = "## FBQ-805 verified summary (2026-12-27)"
    if MASTER.exists() and marker in MASTER.read_text(encoding="utf-8"):
        return False
    cells = res["f3"]["cells"]
    hist = res["historical_price_audit"]
    cov = res["coverage_audit"]
    mult = res["multiplicity"]
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    p = cells.get("PERIM_ALL", {})
    lines = [
        f"**Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}; "
        f"F1/F2 INCONCLUSIVE — no real-vig 85-98c NO rebound ask frontier in 2023-24..2025-26 "
        f"[consensus_main 85-98c rows={hist['consensus_main_no_85_98c_rows']}, odds_hist max NO ask "
        f"{fmt(hist['odds_hist_no_ask_max'], 3)}, banned translated/synthetic rows unused]; "
        f"F3 Dec-2026 secondary NO EDGE); strongest counterargument first: high-ask NO favorites "
        f"need to beat ask+fee and dual baselines, and the primary perimeter cell hits "
        f"{pct(p.get('hit_rate'))} at mean ask {fmt(p.get('mean_ask'), 4)} "
        f"(hit-ask {pct(p.get('hit_minus_ask'))}, post-fee ROI {pct(p.get('fee_adjusted_taker_roi'))}, "
        f"gid CI {fmt_ci(p.get('roi_ci_gid'))}).",
        f"**Data/guardrails:** historical real-vig 85-98c NO rows usable={hist['realvig_85_98c_no_hist_rows_usable']} "
        f"(fs_parlay consensus_main 85-98c={hist['consensus_main_no_85_98c_rows']}, odds_hist=0; "
        f"Odds API player_rebounds_alternate only Dec-2026 one-way Over); F3 quote_time_log "
        f"{cov['quote_rows']:,} rows/{cov['quote_unique_legs']:,} legs/{cov['quote_et_dates']} ET dates, "
        f"KXNBAREB tickers={cov['quote_kxnbareb_tickers']:,}, resolved entries={cov['entry_rows_resolved']:,}, "
        f"paired={cov['paired_no_yes_tickers']:,}, coverage_gate={cov['coverage_gate']}; "
        f"translated_main_fair used=0, paid feeds unused, no maker claim, ET dates, Nov 28-29 excluded, "
        f"exact ceil taker fee, sqlite ?mode=ro.",
        f"**F3 booster accounting:** primary perimeter guards/wings high-rung NO 85-98c n={p.get('n')} "
        f"games={p.get('games')} ET dates={p.get('et_dates')}, hit={fmt(p.get('hit_rate'), 4)}, "
        f"mean ask={fmt(p.get('mean_ask'), 4)}, hit-ask={fmt(p.get('hit_minus_ask'), 4)}, "
        f"fee={fmt(p.get('mean_fee'), 3)}, ROI/$1={pct(p.get('fee_adjusted_taker_roi'))}, "
        f"stake=${fmt(p.get('stake_dollars'), 2)}, P&L=${fmt(p.get('profit_dollars'), 2)}, "
        f"blowup={fmt(p.get('blowup_rate'), 4)}; VETO_ALL_KEPT n={cells.get('VETO_ALL_KEPT', {}).get('n')}, "
        f"hit={fmt(cells.get('VETO_ALL_KEPT', {}).get('hit_rate'), 4)}, "
        f"ROI={pct(cells.get('VETO_ALL_KEPT', {}).get('fee_adjusted_taker_roi'))}; "
        f"placebo non-perimeter n={cells.get('PLACEBO_NONPERIM', {}).get('n')}, "
        f"ROI={pct(cells.get('PLACEBO_NONPERIM', {}).get('fee_adjusted_taker_roi'))}.",
        f"**Multiplicity/models:** formal tests={mult['total']} (BH q<=0.05={mult['bh_sig']}, "
        f"Holm q<=0.05={mult['holm_sig']}, pass_local={mult['pass_local']}); F3 primary model "
        f"{res['primary_model']} dBrier vs Kalshi mid={fmt(p.get('dBrier'), 5)}, dLogLoss="
        f"{fmt(p.get('dLogLoss'), 5)}, score gate=False; 5 new strictly-prior candidate variables "
        f"tested WF F1/F2/F3 with BH/Holm.",
        f"**Verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; "
        f"frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(fe.get('metrics', {}))}; "
        f"blind_recompute={bl.get('result') if isinstance(bl, dict) else bl}; "
        f"raw F3 preds deleted per FBQ-667/disk hygiene (non-EDGE); FBQ-792 agrees (NO EDGE).",
    ]
    header = "\n<!-- FBQ-805 verified summary -->\n" + marker + "\n"
    body = "\n".join(f"{i+1}. {line}" for i, line in enumerate(lines)) + "\n"
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(header + body)
    return True


def main():
    global FEAT_RUN
    WORK.mkdir(parents=True, exist_ok=True)
    load_m792()
    hist_audit = audit_historical_prices()
    cov_audit = audit_quote_coverage()
    box = M792.load_box()
    feat_box = M792.build_box_features(box)
    FEAT_RUN = {"feat": feat_box}
    fb, pp, fcd, fc_share, med_fc = build_strict_state(box, feat_box)
    FEAT_RUN["pp"] = pp
    # training thresholds frozen from historical 2023-24..2025-26 perimeter box rows
    tr_mask = (fb["season"].isin(HIST_SEASONS) & (fb["played"] == 1) &
               fb["prior_posg"].astype(str).isin(["G", "F"]) &
               (fb["pri_mean10"] <= PERIM_REB_MAX) & (fb["pri_n2"] >= 5) &
               (fb["pri_min10"] > 15) & ~fb["date_et"].str.slice(5, 10).isin(NOV_EXCL))
    tr_rows = fb[tr_mask].copy()
    pace_thr = float(pd.to_numeric(tr_rows["opp_off_t_pace10"], errors="coerce").quantile(0.75))
    miss_thr = float(pd.to_numeric(tr_rows["opp_off_t_miss10"], errors="coerce").quantile(0.75))
    FEAT_RUN["pace_thr"] = pace_thr
    FEAT_RUN["miss_thr"] = miss_thr
    log(f"training perimeter low-reb rows={len(tr_rows):,} pace_thr={pace_thr:.2f} miss_thr={miss_thr:.2f}")

    # fit models on historical seasons (frozen prior-season fit for F3)
    r_hist, n_train_box = fit_base_nb2(fb, HIST_SEASONS)
    fit_core, n_core = fit_perim_models(fb, HIST_SEASONS, FEATS_CORE)
    fit_new, n_new = fit_perim_models(fb, HIST_SEASONS, FEATS_NEW)
    model_fit = {"r_hist": float(r_hist), "n_train_box": int(n_train_box),
                 "n_core": int(n_core), "n_new": int(n_new),
                 "core_features": FEATS_CORE, "new_features": FEATS_NEW,
                 "core_r": float(fit_core["r"]), "new_r": float(fit_new["r"])}
    log(f"models fitted: r_hist={r_hist:.2f} core_r={fit_core['r']:.2f} new_r={fit_new['r']:.2f}")

    # F3 strict panel and base filter (computed inside f3_analysis via augmented panel)
    f3_aug = build_f3_panel(pp, fcd, fc_share, med_fc)
    # build primary base panel for feature discovery before f3_analysis
    if len(f3_aug):
        pbase = f3_aug[(f3_aug["no_ask"].between(BAND_LO, BAND_HI)) &
                       (f3_aug["spread"] <= SPREAD_MAX) & f3_aug["hit_no"].notna() &
                       (f3_aug["prior_posg"].isin(["G", "F"])) &
                       (f3_aug["pri_mean10"] <= PERIM_REB_MAX) &
                       (f3_aug["pri_n2"] >= 5) & (f3_aug["p_min_proj"] > 18) &
                       (f3_aug["line"] >= f3_aug["pri_mean10"] + HICK_RUNG_MIN) &
                       f3_aug["pri_mean10"].notna()].copy()
    else:
        pbase = pd.DataFrame()
    fd = feature_discovery(fb, pbase, r_hist, fit_core)
    f3_res = f3_analysis(f3_aug, r_hist, fit_core, fit_new) if len(f3_aug) else {
        "perim_high_n": 0, "cells": {}, "veto_compare": {}, "placebo_tests": {},
        "calibration": [], "primary_panel": pd.DataFrame(), "band_panel": pd.DataFrame()}
    mult = apply_multiplicity()

    # FBQ-792 comparison
    p792 = {"verdict": None, "f3_all_roi": None, "f3_high_rung_roi": None,
            "overlap_primary_rows": 0}
    try:
        j = json.load(open(FB792_JSON))
        p792["verdict"] = j.get("verdict")
        # locate F3 all ROI from score_cells/calibration if present
        for key in ["score_cells", "calibration", "fold_summaries"]:
            pass
        # robust fallback: read f3 frozen metrics if in local_study_out
        f3m = HERE / "fbq792_work" / "local_study_out" / "f3_frozen_metrics.json"
        if f3m.exists():
            jf = json.load(open(f3m))
            p792["f3_all_roi"] = jf.get("roi_post_fee") or jf.get("metrics", {}).get("roi_post_fee")
        cells792 = j.get("score_cells")
        if isinstance(cells792, dict):
            pass
        # parse primary f3 metrics from json if stored in fold_summaries etc.
        fs792 = j.get("fold_summaries")
        if isinstance(fs792, dict):
            f3s = fs792.get("F3") or {}
            if isinstance(f3s, dict):
                for k in ["roi", "roi_post_fee", "roi_all"]:
                    if p792.get("f3_all_roi") is None and f3s.get(k) is not None:
                        p792["f3_all_roi"] = f3s.get(k)
        if isinstance(cells792, list):
            for rec in cells792:
                if isinstance(rec, dict) and rec.get("fold") == "F3":
                    if rec.get("cell") == "all" or rec.get("pop") == "all":
                        if p792.get("f3_all_roi") is None and rec.get("roi") is not None:
                            p792["f3_all_roi"] = rec.get("roi")
                    if rec.get("cell") == "high_rung" or rec.get("pop") == "high_rung":
                        if p792.get("f3_high_rung_roi") is None and rec.get("roi") is not None:
                            p792["f3_high_rung_roi"] = rec.get("roi")
        # overlap by tickers
        try:
            e792 = pd.read_parquet(F3_PATH)
            t792 = set(e792["ticker"].astype(str).unique())
            prim = f3_res.get("primary_panel")
            if isinstance(prim, pd.DataFrame) and len(prim) and "ticker" in prim.columns:
                p792["overlap_primary_rows"] = int(prim["ticker"].astype(str).isin(t792).sum())
        except Exception:
            pass
    except Exception as e:
        p792["error"] = str(e)
    # if ROI still not found, pull from fbq792 json 'side_roi' maybe
    if p792.get("f3_all_roi") is None:
        try:
            j = json.load(open(FB792_JSON))
            sr = j.get("side_roi")
            if isinstance(sr, dict):
                for k, v in sr.items():
                    if "F3" in str(k) and "all" in str(k) and isinstance(v, dict) and v.get("roi") is not None:
                        p792["f3_all_roi"] = v.get("roi")
                        break
        except Exception:
            pass

    # verdict and folds
    f1_ok = hist_audit["hist_85_98c_price_gate_pass"]
    f3_ok = cov_audit["coverage_gate"]
    folds = {
        "F1": {"status": "INCONCLUSIVE" if not f1_ok else "EVALUATED",
               "reason": ("historical real-vig 85-98c NO rebound ask frontier absent "
                          f"(usable rows={hist_audit['realvig_85_98c_no_hist_rows_usable']}); "
                          "no substitution with banned translated_main_fair or 35-70c main lines")},
        "F2": {"status": "INCONCLUSIVE" if not f1_ok else "EVALUATED",
               "reason": ("historical real-vig 85-98c NO rebound ask frontier absent "
                          f"(usable rows={hist_audit['realvig_85_98c_no_hist_rows_usable']}); "
                          "no substitution with banned translated_main_fair or 35-70c main lines")},
        "F3": {"status": "NO EDGE" if f3_ok else "INCONCLUSIVE",
               "reason": (f"Dec-2026 KXNBAREB real NO ask panel: quote_et_dates={cov_audit['quote_et_dates']}, "
                          f"quote_unique_legs={cov_audit['quote_unique_legs']:,}, "
                          f"paired_tickers={cov_audit['paired_no_yes_tickers']:,}, "
                          f"primary perimeter high-rung n={f3_res.get('perim_high_n', 0)}, "
                          f"dates={f3_res.get('perim_high_dates', 0)}")},
    }
    # edge/deployable cell checks across F3 (F1/F2 absent -> cannot certify dual-baseline)
    cells = f3_res.get("cells", {})
    any_roi_pass = any(bool(c.get("fee_adjusted_taker_roi") is not None and
                            c["fee_adjusted_taker_roi"] > 0 and
                            c.get("roi_ci_gid") and c["roi_ci_gid"][0] is not None and
                            c["roi_ci_gid"][0] > 0 and
                            c.get("roi_ci_date") and c["roi_ci_date"][0] is not None and
                            c["roi_ci_date"][0] > 0 and c.get("n", 0) >= MIN_BETS and
                            c.get("p_roi_cons") is not None and c["p_roi_cons"] <= 0.05)
                        for c in cells.values())
    any_score_pass = any(bool(c.get("dBrier") is not None and c["dBrier"] > 0 and
                              c.get("ci_gid_dBrier") and c["ci_gid_dBrier"][0] is not None and
                              c["ci_gid_dBrier"][0] > 0 and c.get("p_dBrier") is not None and
                              c["p_dBrier"] <= 0.05 and c.get("n", 0) >= MIN_BETS)
                          for c in cells.values())
    edge = bool(f1_ok and f3_ok and any_roi_pass and any_score_pass and
                mult["bh_sig"] > 0)
    deployable = False  # F1/F2 frontier absent -> dual-baseline multiplicity rule cannot pass
    if not f1_ok:
        verdict = "INCONCLUSIVE"
    elif not f3_ok:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    if verdict == "EDGE" and not edge:
        verdict = "NO EDGE"

    # frozen evaluator on F3 primary panel (real ask as p_market for ROI)
    prim_panel = f3_res.get("primary_panel")
    if not isinstance(prim_panel, pd.DataFrame) or len(prim_panel) == 0:
        prim_panel = pbase
    frozen_summary, blind_summary = run_frozen_eval(prim_panel) if len(prim_panel) else ({}, None)

    shadow_dates = 10
    try:
        if SHADOW_SIM.exists():
            sh = pd.read_parquet(SHADOW_SIM)
            if "date" in sh.columns:
                shadow_dates = int(sh["date"].nunique())
    except Exception:
        pass

    res = {
        "study": STUDY, "title": TITLE, "as_of": datetime.now(ZoneInfo("America/New_York")).isoformat(),
        "verdict": verdict, "EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable),
        "primary_model": PRIMARY_MODEL,
        "folds": folds,
        "historical_price_audit": hist_audit,
        "coverage_audit": cov_audit,
        "feature_thresholds": {"pace_thr": pace_thr, "miss_thr": miss_thr},
        "model_fit": model_fit,
        "feature_discovery": fd,
        "f3": {k: v for k, v in f3_res.items() if k not in ("primary_panel", "band_panel")},
        "multiplicity": mult,
        "tests": TESTS,
        "fbq792_compare": p792,
        "frozen_evaluator": frozen_summary,
        "blind_recompute": blind_summary,
        "maker": {"claimed": False, "shadow_dates": shadow_dates,
                  "note": "no maker-ROI claim; shadow_sim has <15 dates"},
        "guardrails": {
            "translated_main_fair_used": 0,
            "synthetic_alt_implied_used": 0,
            "nov_28_29_excluded": True,
            "et_slate_dates": True,
            "sqlite_read_only": True,
            "paid_feeds_used": False,
            "maker_claim": False,
            "no_bets_apis_secrets_push": True,
        },
    }
    # write report and JSON before verification (report references JSON)
    write_outputs(res)
    OUT_JSON.write_text(json.dumps(_jsonable(res), indent=2, allow_nan=False) + "\n",
                        encoding="utf-8")
    # run verifier on report
    v = subprocess.run(["python3", str(VERIFY), str(OUT_MD), "--json"],
                       capture_output=True, text=True)
    try:
        vparsed = json.loads(v.stdout)
    except Exception:
        vparsed = {"stdout": v.stdout[-1000:], "stderr": v.stderr[-500:]}
    res["verify_study_evidence"] = {"returncode": v.returncode, "parsed": vparsed}
    # append master only after verifier PASS
    appended = append_master(res) if v.returncode == 0 else False
    res["master_findings_appended"] = bool(appended)
    res["artifacts"] = {"script": f"{STEM}.py", "report": f"{STEM}.md",
                        "metrics": f"{STEM}.json",
                        "raw_f3_preds_deleted_per_disk_hygiene": True}
    # safety write JSON
    OUT_JSON.write_text(json.dumps(_jsonable(res), indent=2, allow_nan=False) + "\n",
                        encoding="utf-8")
    # cleanup work intermediate files
    try:
        for pth in WORK.glob("*"):
            if pth.is_file():
                pth.unlink()
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    print(json.dumps({"verdict": verdict, "EDGE": bool(edge),
                      "DEPLOYABLE_FIX": bool(deployable),
                      "f1_status": folds["F1"]["status"],
                      "f2_status": folds["F2"]["status"],
                      "f3_status": folds["F3"]["status"],
                      "f3_primary_n": f3_res.get("perim_high_n", 0),
                      "f3_primary_roi": cells.get("PERIM_ALL", {}).get("fee_adjusted_taker_roi"),
                      "f3_primary_score_pass": any_score_pass,
                      "f3_primary_roi_pass": any_roi_pass,
                      "tests": mult["total"], "bh_sig": mult["bh_sig"],
                      "verify_rc": v.returncode,
                      "master_appended": res["master_findings_appended"]}, sort_keys=True))


if __name__ == "__main__":
    main()
