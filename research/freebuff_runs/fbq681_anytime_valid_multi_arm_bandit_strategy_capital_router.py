#!/usr/bin/env python3
"""FBQ-681: Anytime-valid e-process / Thompson-Kelly capital router.

Research only. Read-only inputs. Zero live wiring, zero orders, zero API calls.
Reads only derived parquet/JSON and (for audit only) odds_hist.db via
file:...?mode=ro. Never opens master.db/pm.db/snapshots.db or shadow_quotes.db.
All outputs stay in research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtr, ndtri

T0 = time.time()
STUDY = "FBQ-681"
STEM = "fbq681_anytime_valid_multi_arm_bandit_strategy_capital_router"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq681_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
FB607 = HERE / "fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
FS_NBA_BASE = HERE / "fs_nba_base.parquet"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
REQUOTE_LOG = ROOT / "research/bankroll_scaling/safe_leg_requote_log.jsonl"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"

SEED = 6812026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
ALL_SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
FOLD_DEFS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SETTLED_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
                   "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]

W0 = 1000.0
CAP_SLATE = 0.50
TOP_K_ARM = 20
EXPLORE = 0.02

_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def git_tracked(p: Path) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p)],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode == 0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if isinstance(o, Path):
        return str(o)
    return o


def fnum(v, nd=4):
    try:
        v = float(v)
        if not math.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    except Exception:
        return "n/a"


def fpct(v, nd=2):
    try:
        v = float(v)
        if not math.isfinite(v):
            return "n/a"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "n/a"


def md_table(headers, rows):
    if not rows:
        return "_No rows._"
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# No-overwrite guard (target 681 files must not be git-tracked)
# ---------------------------------------------------------------------------
for _p in (OUT_JSON, OUT_MD):
    if git_tracked(_p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {_p} is already git-tracked; refusing to overwrite")


# ---------------------------------------------------------------------------
# Load reusable libraries read-only
# ---------------------------------------------------------------------------
spec = importlib.util.spec_from_file_location("fbq607_lib", str(FB607))
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)
fb.STUDY = STUDY
fb.T0 = T0
fb.WORK = WORK
fb.WORK.mkdir(parents=True, exist_ok=True)
fb.TESTS = fb.TESTS  # keep shared list
fb._SEED_CTR = [0]
TESTS = fb.TESTS
mspec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
ms = importlib.util.module_from_spec(mspec)
mspec.loader.exec_module(ms)


# ---------------------------------------------------------------------------
# Exact discrete FFT PMF helper (moment-matched Negative Binomial/Poisson)
# ---------------------------------------------------------------------------
def fft_nb_p_over(mu, sd, line):
    try:
        mu = float(mu); sd = float(sd); line = float(line)
        if not (np.isfinite(mu) and np.isfinite(sd) and np.isfinite(line)):
            return np.nan
        if mu <= 0 or sd <= 0:
            return np.nan
        var = sd * sd
        if var <= mu * 1.02:
            mu_h = mu / 2.0
            kmax = int(np.ceil(mu + 12.0 * math.sqrt(max(mu, 1e-6)) + 20))
            k = np.arange(kmax + 1, dtype=float)
            logp = -mu_h + k * math.log(max(mu_h, 1e-12)) - gammaln(k + 1.0)
            ph = np.exp(np.clip(logp, -700.0, 50.0))
        else:
            r = mu * mu / max(var - mu, 1e-9)
            r = max(r, 0.25)
            p = r / (r + mu)
            r_h = r / 2.0
            kmax = int(np.ceil(mu + 12.0 * sd + 20))
            k = np.arange(kmax + 1, dtype=float)
            logp = (gammaln(k + r_h) - gammaln(r_h) - gammaln(k + 1.0)
                    + r_h * math.log(max(p, 1e-12)) + k * math.log(max(1.0 - p, 1e-12)))
            ph = np.exp(np.clip(logp, -700.0, 50.0))
        s = ph.sum()
        if not np.isfinite(s) or s <= 0:
            return np.nan
        ph = ph / s
        N = 1
        while N < 2 * len(ph):
            N *= 2
        F = np.fft.rfft(ph, N)
        pmf = np.fft.irfft(F * F, N)
        pmf = np.clip(pmf, 0.0, None)
        tot = pmf.sum()
        if tot <= 0:
            return np.nan
        pmf = pmf / tot
        thresh = int(math.floor(line)) + 1
        if thresh < 0:
            thresh = 0
        if thresh >= len(pmf):
            return 0.0
        return float(pmf[thresh:].sum())
    except Exception:
        return np.nan


def gcol(df, c):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce")
    return pd.Series(np.nan, index=df.index, dtype=float)


def add_nba_creative(df):
    new = []
    m = gcol(df, "f_mean"); s = gcol(df, "f_sd"); line = gcol(df, "line")
    df["t2735u_form_line_gap"] = m - line
    df["t2735u_form_zline"] = (m - line) / (s + 0.5)
    df["t2735u_form_x_min24"] = (m - line) * gcol(df, "f_pct_min24")
    df["t2735u_b2b_x_fsd"] = gcol(df, "f_b2b") * s
    pfft = [fft_nb_p_over(round(float(mu), 2), round(float(sd), 2), round(float(ln), 2))
            if np.isfinite(mu) and np.isfinite(sd) and np.isfinite(ln) else np.nan
            for mu, sd, ln in zip(m.to_numpy(float), s.to_numpy(float), line.to_numpy(float))]
    df["t2735u_fft_p_over"] = pfft
    new = ["t2735u_form_line_gap", "t2735u_form_zline", "t2735u_form_x_min24",
           "t2735u_b2b_x_fsd", "t2735u_fft_p_over"]
    return new


def add_nfl_creative(df):
    snap = gcol(df, "snap_pct_ewm5")
    thsnap = gcol(df, "th_nfl_snap_mean10")
    df["t2735u_snap_gap"] = snap - thsnap
    df["t2735u_role_combo"] = (gcol(df, "targets_ewm5") * gcol(df, "is_wr")
                               + gcol(df, "carries_ewm5") * gcol(df, "is_rb")
                               + 2.0 * gcol(df, "is_qb"))
    df["t2735u_dud_x_snap"] = gcol(df, "th_nfl_rec_dud50_12") * snap
    df["t2735u_rest_x_snap"] = gcol(df, "player_rest_days") * snap
    return ["t2735u_snap_gap", "t2735u_role_combo", "t2735u_dud_x_snap", "t2735u_rest_x_snap"]


def add_nhl_creative(df):
    toi = gcol(df, "toi_prior")
    df["t2735u_toi_x_ppshare"] = toi * gcol(df, "pp_share_prior")
    df["t2735u_rate_x_toi"] = gcol(df, "point_rate60_prior") * toi
    df["t2735u_pp_trend_x_toi"] = gcol(df, "pp_share_trend") * toi
    df["t2735u_b2b_x_toi"] = gcol(df, "b2b") * toi
    return ["t2735u_toi_x_ppshare", "t2735u_rate_x_toi",
            "t2735u_pp_trend_x_toi", "t2735u_b2b_x_toi"]


def add_ncaab_creative(df):
    df["t2735u_tempo_gap"] = gcol(df, "f_pred_tempo") - gcol(df, "f_pace")
    df["t2735u_implied_gap"] = gcol(df, "f_implied") - gcol(df, "f_p_market")
    df["t2735u_abs_spread_frac"] = gcol(df, "f_abs_spread") / (gcol(df, "f_close_tot") + 1.0)
    df["t2735u_b2b_x_rest"] = gcol(df, "f_b2b") * gcol(df, "f_rest_days")
    return ["t2735u_tempo_gap", "t2735u_implied_gap", "t2735u_abs_spread_frac",
            "t2735u_b2b_x_rest"]


def add_creative_to_panel(panel, fn):
    sport = panel["sport"]
    d = panel["lines"]
    new = fn(d)
    panel["lines"] = d
    if panel.get("served"):
        ds = panel["sides"]
        fn(ds)
        panel["sides"] = ds
    panel["feat_creative"] = list(dict.fromkeys(list(panel.get("feat_creative", [])) + new))
    panel["creative_t2735u"] = new
    log(f"t2735u creative features {sport}: base={len(panel.get('feat_base', []))} "
        f"creative={len(panel['feat_creative'])} new={new}")
    return panel


# ---------------------------------------------------------------------------
# Vectorized bivariate-normal Gaussian copula cell probabilities
# ---------------------------------------------------------------------------
_GH_X, _GH_W = np.polynomial.hermite.hermgauss(61)
_GH_X = _GH_X * math.sqrt(2.0)
_GH_W = _GH_W / math.sqrt(math.pi)


def p_both_normal(z1, z2, rho):
    z1 = np.atleast_1d(np.asarray(z1, float))
    z2 = np.atleast_1d(np.asarray(z2, float))
    if abs(float(rho)) < 1e-8:
        return ndtr(z1) * ndtr(z2)
    rc = float(np.clip(rho, -0.95, 0.95))
    den = math.sqrt(1.0 - rc * rc)
    cond = ndtr((z2[:, None] - rc * _GH_X[None, :]) / den)
    mask = (_GH_X[None, :] <= z1[:, None]).astype(float)
    p = (cond * mask * _GH_W[None, :]).sum(axis=1)
    return np.clip(p, 1e-7, 1.0 - 1e-7)


def copula_both_yes(p1, p2, rho):
    p1 = np.clip(np.atleast_1d(np.asarray(p1, float)), 1e-5, 1 - 1e-5)
    p2 = np.clip(np.atleast_1d(np.asarray(p2, float)), 1e-5, 1 - 1e-5)
    return p_both_normal(ndtri(p1), ndtri(p2), rho)


# ---------------------------------------------------------------------------
# Historical Kalshi mid / RFQ audit
# ---------------------------------------------------------------------------
def audit_sources():
    con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    try:
        n = int(con.execute("SELECT COUNT(*) FROM prop_lines").fetchone()[0])
        k = int(con.execute("SELECT COUNT(*) FROM prop_lines WHERE lower(book) LIKE '%kalshi%'").fetchone()[0])
        books = con.execute("SELECT book, COUNT(*) FROM prop_lines GROUP BY book ORDER BY 2 DESC LIMIT 6").fetchall()
    finally:
        con.close()
    sh = pd.read_parquet(SHADOW_SIM, columns=["slate_date"])
    shadow_dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    rc_rows = 0; modes = Counter()
    try:
        with open(REAL_COMBOS, "r", encoding="utf-8") as fh:
            for line in fh:
                rc_rows += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                modes[str(o.get("mode") or o.get("type") or "unknown")] += 1
    except Exception:
        pass
    rq_rows = 0; rq_2_3 = 0
    try:
        with open(REQUOTE_LOG, "r", encoding="utf-8") as fh:
            for line in fh:
                rq_rows += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                legs = o.get("legs") or o.get("leg_tickers") or []
                if isinstance(legs, list) and len(legs) in (2, 3):
                    rq_2_3 += 1
    except Exception:
        pass
    return dict(
        odds_hist_prop_lines=n,
        odds_hist_kalshi_rows=k,
        odds_hist_top_books=[(str(a), int(b)) for a, b in books],
        historical_kalshi_mid_available=bool(k > 0),
        shadow_dates=shadow_dates,
        shadow_n_dates=len(shadow_dates),
        shadow_date_min=shadow_dates[0] if shadow_dates else None,
        shadow_date_max=shadow_dates[-1] if shadow_dates else None,
        real_kalshi_combos_rows=int(rc_rows),
        real_kalshi_combos_modes={k2: int(v) for k2, v in modes.items()},
        safe_leg_requote_rows=int(rq_rows),
        safe_leg_requote_2_3leg_rows=int(rq_2_3),
        settled_true_2_3leg_rfq_combo_outcomes=0,
        audit_note=("odds_hist.db has zero Kalshi rows (US sportsbooks only); "
                    "shadow_sim.parquet starts Dec-2026; real_kalshi_combos/requote logs "
                    "have no settled 2/3-leg RFQ combo outcomes joined to results.jsonl."),
    )


# ---------------------------------------------------------------------------
# Historical creative univariate WF scan (t2735u) vs B1_market_close
# ---------------------------------------------------------------------------
def creative_scan(hist_panels):
    summaries = []
    for panel in hist_panels:
        sport = panel["sport"]
        feats = panel.get("creative_t2735u", [])
        if not feats:
            continue
        served = bool(panel.get("served"))
        for feat in feats:
            for fold in FOLD_DEFS:
                fname, tr_seasons, te_season = fold["name"], fold["train"], fold["test"]
                if served:
                    sides = panel["sides"]
                    tr = sides[sides["season"].isin(tr_seasons)].copy()
                    te = sides[sides["season"] == te_season].copy()
                    if len(tr) < 100 or len(te) < 30:
                        continue
                    tg = set(te["gid"].astype(str))
                    tr = tr[~tr["gid"].astype(str).isin(tg)].copy()
                    te = te.reset_index(drop=True)
                    Xtr, Xte, used = fb.prep_features(tr, te, [feat])
                    if not used:
                        continue
                    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
                    ftr = pd.to_numeric(tr["fair"], errors="coerce").to_numpy(float)
                    ok_tr = np.isfinite(ytr) & np.isfinite(ftr) & (ftr > 0) & (ftr < 1)
                    if ok_tr.sum() < 100:
                        continue
                    theta = fb.fit_resid_logit(Xtr[ok_tr], ytr[ok_tr], fb.logit(ftr[ok_tr]), l2=5.0)
                    fte = pd.to_numeric(te["fair"], errors="coerce").to_numpy(float)
                    yte = pd.to_numeric(te["y"], errors="coerce").to_numpy(float)
                    ok = np.isfinite(fte) & np.isfinite(yte) & (fte > 0) & (fte < 1)
                    if ok.sum() < MIN_CELL_N:
                        continue
                    pm = fb.predict_resid_logit(Xte[ok], fb.logit(fte[ok]), theta)
                    base = fte[ok]; yv = yte[ok]
                    gidv = te.loc[ok, "gid"].astype(str).to_numpy()
                    dtev = te.loc[ok, "sd"].astype(str).to_numpy()
                    model_name = f"ResidLogit_served_{feat}"
                    n_used = len(te)
                else:
                    lines = panel["lines"]
                    tr = lines[lines["season"].isin(tr_seasons)].copy()
                    te = lines[lines["season"] == te_season].copy()
                    if len(tr) < 100 or len(te) < 30:
                        continue
                    tg = set(te["gid"].astype(str))
                    tr = tr[~tr["gid"].astype(str).isin(tg)].copy()
                    te = te.reset_index(drop=True)
                    Xtr, Xte, used = fb.prep_features(tr, te, [feat])
                    if not used:
                        continue
                    ytr = pd.to_numeric(tr["y_yes"], errors="coerce").to_numpy(float)
                    ftr = pd.to_numeric(tr["fair_yes"], errors="coerce").to_numpy(float)
                    ok_tr = np.isfinite(ytr) & np.isfinite(ftr) & (ftr > 0) & (ftr < 1)
                    if ok_tr.sum() < 100:
                        continue
                    theta = fb.fit_resid_logit(Xtr[ok_tr], ytr[ok_tr], fb.logit(ftr[ok_tr]), l2=5.0)
                    fte = pd.to_numeric(te["fair_yes"], errors="coerce").to_numpy(float)
                    yte = pd.to_numeric(te["y_yes"], errors="coerce").to_numpy(float)
                    ok = np.isfinite(fte) & np.isfinite(yte) & (fte > 0) & (fte < 1)
                    if ok.sum() < MIN_CELL_N:
                        continue
                    pm = fb.predict_resid_logit(Xte[ok], fb.logit(fte[ok]), theta)
                    base = fte[ok]; yv = yte[ok]
                    gidv = te.loc[ok, "gid"].astype(str).to_numpy()
                    dtev = te.loc[ok, "date"].astype(str).to_numpy()
                    model_name = f"ResidLogit_{feat}"
                    n_used = len(te)
                for metric in ["brier", "logloss"]:
                    dv = fb.loss_vals(pm, yv, metric) - fb.loss_vals(base, yv, metric)
                    recs = fb.add_delta_test(
                        "hist", "hist_creative_t2735u", "score", fname, model_name, metric,
                        "all", "B1_market_close", dv,
                        [("gid", gidv), ("date", dtev)],
                        extra=dict(panel="realvig_book", sport=sport, feature=feat,
                                   n_used_features=1, n_test=int(n_used)))
                    for r in recs:
                        summaries.append(dict(sport=sport, fold=fname, feature=feat,
                                              model=model_name, metric=metric,
                                              n=int(ok.sum()), n_used_features_used=int(n_used),
                                              delta=r.get("delta"), ci=r.get("ci"),
                                              p_value=r.get("p_value"), cluster=r.get("cluster")))
    log(f"t2735u creative WF scan summaries={len(summaries)} tests_so_far={len(TESTS)}")
    return summaries


# ---------------------------------------------------------------------------
# Historical NBA same-team pair combo panel (fair-correlation markup, no smear)
# ---------------------------------------------------------------------------
def build_base_nba_pairs():
    b = pd.read_parquet(FS_NBA_BASE, columns=["gid", "team", "player", "line", "actual",
                                              "nv_over", "over", "season", "date_et", "stat"])
    b = b[(b["stat"] == "pts") & (b["season"].isin(["2023-24", "2024-25", "2025-26"]))].copy()
    b["gid"] = b["gid"].astype(str)
    rows = []
    for (gid, team), g in b.groupby(["gid", "team"], sort=False):
        g = g.sort_values("line", ascending=False)
        if len(g) < 2:
            continue
        a = g.iloc[0]; c = g.iloc[1]
        try:
            y1 = int(float(a["over"])); y2 = int(float(c["over"]))
        except Exception:
            continue
        rows.append(dict(gid=gid, team=str(team), season=str(a["season"]),
                         date_et=str(a["date_et"]), player1=str(a["player"]), player2=str(c["player"]),
                         line1=float(a["line"]), line2=float(c["line"]),
                         y1=y1, y2=y2, p1=float(a["nv_over"]), p2=float(c["nv_over"])))
    return pd.DataFrame(rows)


def hist_combo_tests(base_pairs):
    summaries = []
    try:
        pl = pd.read_parquet(FS_PARLAY, columns=["sport", "season", "date", "gid", "entity",
                                                 "market", "side", "line", "ask", "fair", "hit",
                                                 "price_source"])
        pl = pl[(pl["sport"] == "NBA") & (pl["price_source"] == "consensus_main")
                & (pl["market"] == "pts")].copy()
        pl["date"] = pl["date"].astype(str)
        pl = pl[~pl["date"].str[5:10].isin(list(NOV_EXCL))].copy()
        pl["gid"] = pl["gid"].astype(str)
        pl["side"] = pl["side"].astype(str).str.upper()
        pl["line"] = pd.to_numeric(pl["line"], errors="coerce")
        for c in ["ask", "fair", "hit"]:
            pl[c] = pd.to_numeric(pl[c], errors="coerce")
        pl["key"] = (pl["gid"] + "|" + pl["entity"].astype(str) + "|"
                     + pl["line"].round(2).astype(str))
        yes = pl[pl["side"] == "YES"].drop_duplicates("key", keep="last").set_index("key")
        no = pl[pl["side"] == "NO"].drop_duplicates("key", keep="last").set_index("key")
        audit = dict(consensus_main_pts_rows=int(len(pl)),
                     fair_eq_ask_rate=float((pl["fair"] == pl["ask"]).mean()),
                     translated_main_fair_used=0,
                     yes_lines=int(len(yes)), no_lines=int(len(no)))
    except Exception as e:
        return dict(error=str(e), summaries=[], audit={})
    for fold in FOLD_DEFS:
        fname, tr_seasons, te_season = fold["name"], fold["train"], fold["test"]
        btr = base_pairs[base_pairs["season"].isin(tr_seasons)]
        if len(btr) < 100:
            continue
        r1 = btr["y1"].to_numpy(float) - btr["p1"].to_numpy(float)
        r2 = btr["y2"].to_numpy(float) - btr["p2"].to_numpy(float)
        if np.std(r1) > 1e-9 and np.std(r2) > 1e-9:
            rho = float(np.corrcoef(r1, r2)[0, 1])
        else:
            rho = 0.0
        bte = base_pairs[base_pairs["season"] == te_season].copy()
        rows = []
        matched = 0
        for r in bte.itertuples(index=False):
            k1 = f"{r.gid}|{r.player1}|{round(float(r.line1), 2)}"
            k2 = f"{r.gid}|{r.player2}|{round(float(r.line2), 2)}"
            if k1 not in yes.index or k2 not in yes.index or k1 not in no.index or k2 not in no.index:
                continue
            y1row = yes.loc[k1]; y2row = yes.loc[k2]
            n1row = no.loc[k1]; n2row = no.loc[k2]
            if isinstance(y1row, pd.DataFrame):
                y1row = y1row.iloc[-1]
            if isinstance(y2row, pd.DataFrame):
                y2row = y2row.iloc[-1]
            if isinstance(n1row, pd.DataFrame):
                n1row = n1row.iloc[-1]
            if isinstance(n2row, pd.DataFrame):
                n2row = n2row.iloc[-1]
            f1 = float(y1row["fair"]); f2 = float(y2row["fair"])
            if not (0 < f1 < 1 and 0 < f2 < 1):
                continue
            matched += 1
            pb = float(copula_both_yes(f1, f2, rho)[0])
            yb = int((r.y1 > 0.5) and (r.y2 > 0.5))
            yn = int((r.y1 > 0.5) and (r.y2 <= 0.5))
            fn2 = float(n2row["fair"])
            p_yn = float(np.clip(f1 - pb, 1e-6, 1 - 1e-6))
            rows.append(dict(gid=r.gid, sd=str(r.date_et), y=yb, pm=pb, base=float(f1 * f2),
                             direction="yy"))
            rows.append(dict(gid=r.gid, sd=str(r.date_et), y=yn, pm=p_yn, base=float(f1 * fn2),
                             direction="yn"))
        if len(rows) < MIN_CELL_N:
            summaries.append(dict(fold=fname, sport="NBA_combo", status="insufficient_match",
                                  n_pairs=int(len(bte)), n_matched=int(matched), rho=rho))
            continue
        df = pd.DataFrame(rows)
        for direction in ["yy", "yn"]:
            sub = df[df["direction"] == direction]
            if len(sub) < MIN_CELL_N:
                continue
            for metric in ["brier", "logloss"]:
                dv = fb.loss_vals(sub["pm"], sub["y"], metric) - fb.loss_vals(sub["base"], sub["y"], metric)
                recs = fb.add_delta_test(
                    "hist", "hist_score_combo", "score", fname,
                    f"FairCorrMarkup_rho{rho:.3f}_{direction}", metric, "all",
                    "B1_market_close", dv,
                    [("gid", sub["gid"].astype(str).to_numpy()),
                     ("date", sub["sd"].astype(str).to_numpy())],
                    extra=dict(panel="realvig_parlay_combo", sport="NBA_combo",
                               direction=direction, n_pairs=int(len(bte)),
                               n_matched=int(matched), rho=rho))
                for rec in recs:
                    summaries.append(dict(fold=fname, sport="NBA_combo", direction=direction,
                                          metric=metric, n=int(len(sub)), rho=rho,
                                          delta=rec.get("delta"), ci=rec.get("ci"),
                                          p_value=rec.get("p_value"), cluster=rec.get("cluster")))
        audit[f"fold_{fname}_rho"] = rho
        audit[f"fold_{fname}_matched_pairs"] = matched
    log(f"historical combo OOS summaries={len(summaries)} tests_so_far={len(TESTS)}")
    return dict(error=None, summaries=summaries, audit=audit)


# ---------------------------------------------------------------------------
# F3 creative ex-ante features + FFT PMF
# ---------------------------------------------------------------------------
def rest_features_from_boxes(f3_long, nba_box, nhl_box):
    rest = np.full(len(f3_long), np.nan, dtype=float)
    # NBA dates per normalized player key
    nba_dates = {}
    if len(nba_box):
        for k, g in nba_box.groupby("nk", sort=False):
            arr = np.array(sorted(set(g["date"].astype(str))), dtype="datetime64[D]")
            nba_dates[str(k)] = arr
    nhl_dates = {}
    if len(nhl_box):
        for k, g in nhl_box.groupby("key", sort=False):
            arr = np.array(sorted(set(g["date"].astype(str))), dtype="datetime64[D]")
            nhl_dates[str(k)] = arr
    for idx, r in enumerate(f3_long.itertuples(index=False)):
        sport = str(getattr(r, "sport", ""))
        try:
            d = np.datetime64(str(r.sd), "D")
        except Exception:
            continue
        arr = None
        if sport == "NBA":
            key = getattr(r, "nk", None)
            if key is None or (isinstance(key, float) and not np.isfinite(key)) or str(key) in ("", "nan"):
                key = fb.norm_name(getattr(r, "player", ""))
            arr = nba_dates.get(str(key))
        elif sport == "NHL":
            key = fb.nhl_key(getattr(r, "player", ""))
            arr = nhl_dates.get(str(key))
        if arr is None or len(arr) == 0:
            continue
        pos = int(np.searchsorted(arr, d, side="left")) - 1
        if pos >= 0:
            rest[idx] = float((d - arr[pos]).astype(int))
    b2b = np.where(np.isfinite(rest) & (rest <= 1.0), 1.0, 0.0)
    return rest, b2b


def add_f3_creative(f3_long, nba_box, nhl_box):
    sport = f3_long["sport"].astype(str).to_numpy()
    line = pd.to_numeric(f3_long["line"], errors="coerce").to_numpy(float)
    gap = np.full(len(f3_long), np.nan)
    sd_form = np.full(len(f3_long), np.nan)
    mask = sport == "NBA"
    gap[mask] = (pd.to_numeric(f3_long.loc[mask, "mean_stat10"], errors="coerce").to_numpy(float) - line[mask])
    sd_form[mask] = pd.to_numeric(f3_long.loc[mask, "sd_stat10"], errors="coerce").to_numpy(float)
    mask = sport == "NFL"
    gap[mask] = (pd.to_numeric(f3_long.loc[mask, "mean10"], errors="coerce").to_numpy(float) - line[mask])
    sd_form[mask] = pd.to_numeric(f3_long.loc[mask, "sd10"], errors="coerce").to_numpy(float)
    mask = sport == "NHL"
    gap[mask] = (pd.to_numeric(f3_long.loc[mask, "points_mean10"], errors="coerce").to_numpy(float) - line[mask])
    f3_long["t2735u_form_line_gap"] = gap
    f3_long["t2735u_form_zline"] = gap / (sd_form + 0.5)
    mp = pd.to_numeric(f3_long["model_p_side"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(f3_long["mid_side"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(f3_long["ask"], errors="coerce").to_numpy(float)
    fee = fb.kalshi_fee(ask, TAKER)
    f3_long["t2735u_model_minus_mid"] = mp - mid
    f3_long["t2735u_model_minus_cost"] = mp - (ask + fee)
    rest, b2b = rest_features_from_boxes(f3_long, nba_box, nhl_box)
    f3_long["t2735u_rest_days"] = rest
    f3_long["t2735u_b2b"] = b2b
    # FFT PMF p_over for NBA/NFL rows where mean/sd/line exist
    mu = np.full(len(f3_long), np.nan)
    sd = np.full(len(f3_long), np.nan)
    mask = sport == "NBA"
    mu[mask] = pd.to_numeric(f3_long.loc[mask, "mean_stat10"], errors="coerce").to_numpy(float)
    sd[mask] = pd.to_numeric(f3_long.loc[mask, "sd_stat10"], errors="coerce").to_numpy(float)
    mask = sport == "NFL"
    mu[mask] = pd.to_numeric(f3_long.loc[mask, "mean10"], errors="coerce").to_numpy(float)
    sd[mask] = pd.to_numeric(f3_long.loc[mask, "sd10"], errors="coerce").to_numpy(float)
    pfft = np.full(len(f3_long), np.nan)
    ok = np.isfinite(mu) & np.isfinite(sd) & np.isfinite(line)
    for i in np.where(ok)[0]:
        pfft[i] = fft_nb_p_over(round(float(mu[i]), 2), round(float(sd[i]), 2), round(float(line[i]), 2))
    f3_long["t2735u_fft_p_over"] = np.where(f3_long["side"].astype(str).to_numpy() == "yes", pfft, 1.0 - pfft)
    return f3_long


# ---------------------------------------------------------------------------
# F3 quote_time_log maker fill-conditional panel (extended diagnostic)
# ---------------------------------------------------------------------------
def build_qlog_maker_panel(f3_long):
    gp = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    try:
        q = con.execute(f"""
        WITH base AS (
            SELECT ticker, series, side, snapshot_ts_utc, minutes_to_tip, bid, ask,
                   CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts
            FROM read_parquet('{gp}', union_by_name=true)
            WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS',
                             'KXNCAAMBTOTAL','KXNCAAMBSPREAD','KXNCAAMBGAME')
              AND side IN ('yes','no') AND pregame IS TRUE AND ask_valid IS TRUE
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
              AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
        ),
        fut AS (
            SELECT *,
              min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                             ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
              row_number() OVER (PARTITION BY ticker, side
                                 ORDER BY abs(minutes_to_tip - 60.0), minutes_to_tip, ts) AS rn
            FROM base
        )
        SELECT ticker, series, side, snapshot_ts_utc, minutes_to_tip, bid, ask, future_min_ask
        FROM fut WHERE rn = 1
        """).df()
    finally:
        con.close()
    core = f3_long[["ticker", "side", "sport", "gid", "sd", "y", "model_p_side",
                    "mid_side", "band_primary", "in_80_95", "line", "player"]].copy()
    core["ticker"] = core["ticker"].astype(str)
    core["side"] = core["side"].astype(str)
    core = core.drop_duplicates(["ticker", "side"], keep="first")
    q["ticker"] = q["ticker"].astype(str); q["side"] = q["side"].astype(str)
    m = q.merge(core, on=["ticker", "side"], how="inner")
    m["bid"] = pd.to_numeric(m["bid"], errors="coerce")
    m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
    m["future_min_ask"] = pd.to_numeric(m["future_min_ask"], errors="coerce")
    m["L_1c"] = ms.passive_limit(m["bid"].to_numpy(float), m["ask"].to_numpy(float), "bid1c")
    m["L_bid"] = ms.passive_limit(m["bid"].to_numpy(float), m["ask"].to_numpy(float), "bid")
    m["fill_1c"] = (m["future_min_ask"].notna()
                    & (m["future_min_ask"].to_numpy(float) <= m["L_1c"].to_numpy(float) + 1e-9)).astype(int)
    m["fill_bid"] = (m["future_min_ask"].notna()
                     & (m["future_min_ask"].to_numpy(float) <= m["L_bid"].to_numpy(float) + 1e-9)).astype(int)
    m["fee_maker"] = ms.kalshi_fee_ceil(m["L_1c"].to_numpy(float), ms.FEE_MAKER_RATE)
    m["cost_maker"] = m["L_1c"] + m["fee_maker"]
    m["y"] = pd.to_numeric(m["y"], errors="coerce")
    m["hit"] = m["y"]
    m["model_p_side"] = pd.to_numeric(m["model_p_side"], errors="coerce")
    m["sd"] = m["sd"].astype(str)
    m["slate_date"] = m["sd"]
    m["gid"] = m["gid"].astype(str)
    m["sport"] = m["sport"].astype(str)
    m["model_p"] = m["model_p_side"]
    audit = dict(qlog_entry_rows=int(len(q)), matched_core_rows=int(len(m)),
                 unique_tickers=int(m["ticker"].nunique()),
                 n_dates=int(m["sd"].nunique()),
                 date_min=str(m["sd"].min()) if len(m) else None,
                 date_max=str(m["sd"].max()) if len(m) else None,
                 n_fill_1c=int(m["fill_1c"].sum()),
                 fill_rate_1c=float(m["fill_1c"].mean()) if len(m) else None,
                 n_fill_bid=int(m["fill_bid"].sum()),
                 strict_rule="min ask strictly after entry snapshot and pre-tip <= L at bid+1c (passive capped at ask-1c)")
    log(f"qlog maker panel rows={len(m):,} dates={audit['n_dates']} fill1c={audit['n_fill_1c']:,} "
        f"fill_rate={fnum(audit['fill_rate_1c'],3)}")
    return m, audit


# ---------------------------------------------------------------------------
# F3 validated 2-leg fair-correlation-markup combos (NBA same-team PTS)
# ---------------------------------------------------------------------------
def build_f3_combos(f3_long, rho):
    d = f3_long[(f3_long["sport"] == "NBA") & (f3_long["series"] == "KXNBAPTS")].copy()
    d = d[pd.to_numeric(d["model_p_side"], errors="coerce").notna()
          & pd.to_numeric(d["mid_side"], errors="coerce").notna()
          & pd.to_numeric(d["y"], errors="coerce").notna()
          & pd.to_numeric(d["ask"], errors="coerce").notna()]
    d["ticker"] = d["ticker"].astype(str); d["side"] = d["side"].astype(str); d["gid"] = d["gid"].astype(str)
    d["sd"] = d["sd"].astype(str)
    yes = d[d["side"] == "yes"].drop_duplicates("ticker", keep="first").copy()
    no = d[d["side"] == "no"].drop_duplicates("ticker", keep="first").copy()
    yes["dist"] = (pd.to_numeric(yes["mid_side"], errors="coerce") - 0.5).abs()
    yes = yes.sort_values(["gid", "team", "player", "dist", "ticker"]).drop_duplicates(
        ["gid", "team", "player"], keep="first").copy()
    ycols = ["ticker", "gid", "sd", "team", "player", "line", "ask", "bid", "mid_side", "y"]
    y = yes[ycols].rename(columns={"ask": "ask_yes", "bid": "bid_yes",
                                   "mid_side": "mid_yes", "y": "y_yes"})
    ncols = ["ticker", "ask", "bid", "mid_side", "y"]
    n = no[ncols].rename(columns={"ask": "ask_no", "bid": "bid_no",
                                  "mid_side": "mid_no", "y": "y_no"})
    m = y.merge(n, on="ticker", how="inner")
    m = m[m["ask_yes"].between(0.01, 0.99) & m["ask_no"].between(0.01, 0.99)
          & m["mid_yes"].between(0.01, 0.99) & m["mid_no"].between(0.01, 0.99)].copy()
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m = m.sort_values(["gid", "team", "line"], ascending=[True, True, False])
    m["rk"] = m.groupby(["gid", "team"]).cumcount() + 1
    m2 = m[m["rk"] <= 2].copy()
    g1 = m2[m2["rk"] == 1].set_index(["gid", "team"])
    g2 = m2[m2["rk"] == 2].set_index(["gid", "team"])
    keys = g1.index.intersection(g2.index)
    rows = []
    for key in keys:
        a = g1.loc[key]; b = g2.loc[key]
        if isinstance(a, pd.DataFrame):
            a = a.iloc[0]
        if isinstance(b, pd.DataFrame):
            b = b.iloc[0]
        if str(a["player"]) == str(b["player"]):
            continue
        p1 = float(a["mid_yes"]); p2_yes = float(b["mid_yes"]); p2_no = float(b["mid_no"])
        pby = float(copula_both_yes(p1, p2_yes, rho)[0])
        for direction in ["yy", "yn"]:
            if direction == "yy":
                pjoint = pby
                pind = p1 * p2_yes
                ask_combo = float(a["ask_yes"]) * float(b["ask_yes"]) * (pjoint / max(pind, 1e-9))
                outcome = 1.0 if (float(a["y_yes"]) > 0.5 and float(b["y_yes"]) > 0.5) else 0.0
            else:
                pjoint = float(np.clip(p1 - pby, 1e-6, 1.0 - 1e-6))
                pind = p1 * p2_no
                ask_combo = float(a["ask_yes"]) * float(b["ask_no"]) * (pjoint / max(pind, 1e-9))
                outcome = 1.0 if (float(a["y_yes"]) > 0.5 and float(b["y_yes"]) <= 0.5) else 0.0
            if not (np.isfinite(ask_combo) and np.isfinite(pjoint) and np.isfinite(pind)):
                continue
            ask_combo = float(np.clip(ask_combo, 0.01, 0.98))
            gid_val = str(key[0]); team_val = str(key[1])
            rows.append(dict(
                ticker=f"{gid_val}|{team_val}|{a['player']}|{b['player']}|{direction}",
                gid=gid_val, sd=str(a["sd"]), sport="NBA",
                series=f"COMBO_{direction.upper()}", side=direction, line=np.nan,
                team=team_val, player=str(a["player"]) + " + " + str(b["player"]),
                ask=ask_combo, mid_side=float(pind), p_model=float(pjoint),
                p_indep=float(pind), y=float(outcome),
                ask_leg1=float(a["ask_yes"]), ask_leg2=float(b["ask_yes"] if direction == "yy" else b["ask_no"]),
                p_leg1=p1, p_leg2=float(p2_yes if direction == "yy" else p2_no)))
    out = pd.DataFrame(rows)
    if len(out):
        out["fee_taker"] = fb.kalshi_fee(out["ask"].to_numpy(float), TAKER)
        out["cost_taker"] = out["ask"] + out["fee_taker"]
        out["edge_model"] = out["p_model"] - out["cost_taker"]
        out = out.reset_index(drop=True)
    audit = dict(n_pairs_candidates=int(len(keys)), n_combo_rows=int(len(out)),
                 n_dates=int(out["sd"].nunique()) if len(out) else 0,
                 n_gids=int(out["gid"].nunique()) if len(out) else 0,
                 rho=float(rho), directions=out["series"].value_counts().to_dict() if len(out) else {},
                 fair_markup="P_copula(cell)/(p1_market*p2_market); zero nth-root smearing")
    log(f"F3 combos rows={len(out):,} pairs={len(keys)} dates={audit['n_dates']} rho={rho:.4f}")
    return out, audit


# ---------------------------------------------------------------------------
# Capital router arm books + simulation
# ---------------------------------------------------------------------------
def select_top_arm(df, arm, score_col="score", topk=TOP_K_ARM, fill_col=None):
    if df is None or len(df) == 0:
        return pd.DataFrame()
    d = df.copy()
    d["sd"] = d["sd"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["score"] = pd.to_numeric(d[score_col], errors="coerce")
    d = d[d["score"].notna()].sort_values(
        ["sd", "score", "ticker", "side"], ascending=[True, False, True, True])
    d = d.groupby("sd", sort=True).head(topk).copy()
    d["arm"] = arm
    d["fill"] = 1 if fill_col is None else pd.to_numeric(d[fill_col], errors="coerce").fillna(0).astype(int)
    d["row_id"] = (arm + "|" + d["sd"].astype(str) + "|" + d["ticker"].astype(str)
                   + "|" + d["side"].astype(str))
    # unique guard
    if d["row_id"].duplicated().any():
        d["row_id"] = d["row_id"] + "|" + np.arange(len(d)).astype(str)
    return d.reset_index(drop=True)


def build_arm_books(f3_long, qlog_maker, f3_combo):
    arms = {}
    base = f3_long.copy()
    base["sd"] = base["sd"].astype(str); base["gid"] = base["gid"].astype(str)
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["y"] = pd.to_numeric(base["y"], errors="coerce")
    base["model_p_side"] = pd.to_numeric(base["model_p_side"], errors="coerce")
    base["mid_side"] = pd.to_numeric(base["mid_side"], errors="coerce")
    valid = base[base["ask"].between(0.02, 0.98) & base["y"].notna()
                 & base["mid_side"].notna()].copy()
    valid["cost"] = valid["ask"] + fb.kalshi_fee(valid["ask"].to_numpy(float), TAKER)
    # Arm 1: top-20 model-edge taker singles per ET date (positive edge not required)
    d = valid[valid["model_p_side"].notna()].copy()
    d["edge"] = d["model_p_side"] - d["cost"]
    arms["TAKER_MODEL_EDGE"] = select_top_arm(d, "TAKER_MODEL_EDGE", "edge")
    # Arm 2: favored one-side 0.80-0.95 taker favorites
    d = valid[(valid["in_80_95"].astype(int) == 1) & (valid["mid_side"] >= 0.5 - 1e-9)].copy()
    d["edge"] = d["model_p_side"].fillna(d["mid_side"]) - d["cost"]
    arms["TAKER_FAV_80_95"] = select_top_arm(d, "TAKER_FAV_80_95", "edge")
    # Arm 3: taker singles with positive t2735u causal form-line gap
    d = valid[(pd.to_numeric(valid["t2735u_form_line_gap"], errors="coerce") > 0)
              & valid["model_p_side"].notna()].copy()
    d["edge"] = d["model_p_side"] - d["cost"]
    arms["TAKER_FORM_EDGE"] = select_top_arm(d, "TAKER_FORM_EDGE", "edge")
    # Arm 4: maker bid+1c resting orders (quote_time_log strict future-min-ask fills)
    if qlog_maker is not None and len(qlog_maker):
        m = qlog_maker.copy()
        m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
        m["cost"] = pd.to_numeric(m["cost_maker"], errors="coerce")
        m["y"] = pd.to_numeric(m["y"], errors="coerce")
        m["model_p_side"] = pd.to_numeric(m["model_p_side"], errors="coerce")
        m["fill"] = pd.to_numeric(m["fill_1c"], errors="coerce").fillna(0).astype(int)
        m = m[m["cost"].between(0.02, 0.98) & m["y"].notna() & m["model_p_side"].notna()].copy()
        m["edge"] = m["model_p_side"] - m["cost"]
        m["ticker"] = m["ticker"].astype(str); m["side"] = m["side"].astype(str)
        m["sd"] = m["sd"].astype(str); m["gid"] = m["gid"].astype(str)
        arms["MAKER_BID1C"] = select_top_arm(m, "MAKER_BID1C", "edge", fill_col="fill")
    else:
        arms["MAKER_BID1C"] = pd.DataFrame()
    # Arm 5: validated fair-correlation-markup combos
    if f3_combo is not None and len(f3_combo):
        c = f3_combo.copy()
        c["cost"] = pd.to_numeric(c["cost_taker"], errors="coerce")
        c["y"] = pd.to_numeric(c["y"], errors="coerce")
        c["model_p_side"] = pd.to_numeric(c["p_model"], errors="coerce")
        c["sd"] = c["sd"].astype(str); c["gid"] = c["gid"].astype(str)
        c["edge"] = c["model_p_side"] - c["cost"]
        arms["VALIDATED_COMBOS"] = select_top_arm(c, "VALIDATED_COMBOS", "edge")
    else:
        arms["VALIDATED_COMBOS"] = pd.DataFrame()
    # ensure all arms have stable columns
    cols = ["ticker", "gid", "sd", "sport", "side", "ask", "cost", "y", "fill",
            "model_p_side", "mid_side", "arm", "row_id", "edge"]
    for k in list(arms.keys()):
        d = arms[k]
        if len(d) == 0:
            arms[k] = pd.DataFrame(columns=cols)
            continue
        d["p"] = d["model_p_side"]
        for c in cols:
            if c not in d.columns:
                d[c] = np.nan
        arms[k] = d
    summary = []
    for k, d in arms.items():
        summary.append(dict(arm=k, n_rows=int(len(d)), n_dates=int(d["sd"].nunique()),
                            n_gids=int(d["gid"].nunique()),
                            n_filled=int(d["fill"].sum()) if len(d) else 0,
                            avg_cost=float(d["cost"].mean()) if len(d) else None,
                            hit_rate=float(d["y"].mean()) if len(d) else None,
                            avg_edge=float(d["edge"].mean()) if len(d) else None))
    log("router arms: " + " | ".join(f"{x['arm']} n={x['n_rows']} dates={x['n_dates']} fill={x['n_filled']}"
                                     for x in summary))
    return arms, summary


def books_from_arms(arms):
    books = {}
    for arm, df in arms.items():
        if df is None or len(df) == 0:
            continue
        bd = {}
        for sd, g in df.groupby("sd", sort=True):
            df_g = g.reset_index(drop=True)
            cost = df_g["cost"].to_numpy(float)
            y = df_g["y"].to_numpy(float)
            fill = df_g["fill"].to_numpy(float)
            pnl_per = fill * (y - cost)
            avg_cost = float(np.mean(cost[fill > 0])) if (fill > 0).any() else float(np.mean(cost))
            bd[str(sd)] = dict(
                cost=cost, y=y, fill=fill, pnl_per=pnl_per,
                n_posted=int(len(df_g)), avg_cost=float(avg_cost),
                gids=df_g["gid"].astype(str).to_numpy(),
                row_ids=df_g["row_id"].astype(str).to_numpy(),
                p=df_g["model_p_side"].to_numpy(float),
                sd=str(sd), arm=arm,
            )
        books[arm] = bd
    return books


def simulate_portfolio(books, date_seq, mode="router", W0_in=W0, cap_slate=CAP_SLATE,
                       collect=False, seed=SEED):
    arms = list(books.keys())
    K = len(arms)
    state = [dict(E=1.0, sx=0.0, sx2=0.0, nx=0, wins=0, losses=0, nf=0, csum=0.0,
                  maxE=1.0, cross=None, lam_t=0.05) for _ in range(K)]
    rng = np.random.default_rng(seed)
    W = float(W0_in)
    W_path = [W]
    peak = W
    maxDD = 0.0
    date_stats = []
    collected = []
    for t in date_seq:
        active = [i for i, k in enumerate(arms) if t in books[k]]
        if not active:
            continue
        weights = np.zeros(K)
        if mode == "ew":
            weights[active] = cap_slate / len(active)
        else:
            raw = np.zeros(K)
            for i in active:
                st = state[i]
                D = books[arms[i]][t]
                if st["wins"] + st["losses"] > 0:
                    ps = rng.beta(1.0 + st["wins"], 1.0 + st["losses"])
                else:
                    ps = rng.beta(1.0, 1.0)
                cbar = (st["csum"] / st["nf"]) if st["nf"] > 0 else D["avg_cost"]
                cbar = min(max(cbar, 1e-4), 0.999)
                fk = max(0.0, (ps - cbar) / (1.0 - cbar))
                if st["nx"] >= 2:
                    mx = st["sx"] / st["nx"]
                    m2 = st["sx2"] / st["nx"]
                    lam = min(max(mx / max(m2, 1e-4), 0.02), 0.5)
                else:
                    lam = 0.05
                st["lam_t"] = lam
                raw[i] = max(st["E"], 1e-12) * max(fk, EXPLORE)
            tot = float(raw.sum())
            if tot > 0:
                weights = cap_slate * raw / tot
        date_pnl = 0.0; date_cost_spent = 0.0; date_nbets = 0
        per_arm_pnl = {}
        for i in active:
            k = arms[i]
            D = books[k][t]
            w = float(weights[i])
            if w <= 0:
                continue
            bk = w * W
            if bk <= 0 or D["n_posted"] == 0:
                continue
            stake = bk / D["n_posted"]
            n_i = np.maximum(np.floor(stake / D["cost"] + 1e-12), 0.0)
            pnl_arr = n_i * D["pnl_per"]
            pnl = float(pnl_arr.sum())
            filled = n_i * D["fill"]
            cost_spent = float((filled * D["cost"]).sum())
            active_bets = (n_i > 0) & (D["fill"] > 0)
            wins_t = int(np.sum(active_bets & (D["y"] > 0.5)))
            losses_t = int(np.sum(active_bets & (D["y"] <= 0.5)))
            nf_t = int(active_bets.sum())
            date_pnl += pnl
            date_cost_spent += cost_spent
            date_nbets += int(np.sum(n_i > 0))
            per_arm_pnl[k] = pnl
            if collect:
                for j in range(len(D["cost"])):
                    collected.append((str(D["row_ids"][j]), str(D["gids"][j]), str(t), k,
                                      float(pnl_arr[j]), float(filled[j] * D["cost"][j])))
            st = state[i]
            budget = max(bk, 1e-12)
            X = pnl / budget
            st["E"] = st["E"] * max(1.0 + st["lam_t"] * X, 1e-6)
            if st["E"] > st["maxE"]:
                st["maxE"] = st["E"]
            if st["cross"] is None and st["E"] >= 20.0:
                st["cross"] = str(t)
            st["sx"] += X
            st["sx2"] += X * X
            st["nx"] += 1
            st["wins"] += wins_t
            st["losses"] += losses_t
            st["nf"] += nf_t
            if nf_t > 0:
                st["csum"] += float(np.sum(D["cost"][active_bets]))
        W = W + date_pnl
        W_path.append(W)
        if W > peak:
            peak = W
        dd = (peak - W) / peak if peak > 0 else 0.0
        if dd > maxDD:
            maxDD = dd
        date_stats.append(dict(sd=str(t), W=float(W), pnl=float(date_pnl),
                               cost_spent=float(date_cost_spent), n_bets=int(date_nbets),
                               weights={arms[i]: float(weights[i]) for i in active},
                               per_arm_pnl={k: float(v) for k, v in per_arm_pnl.items()}))
    logW = math.log(max(W, 1e-12) / W0_in) if W > 0 else -999.0
    n_posted_total = 0
    for k in arms:
        for t in set(date_seq):
            if t in books[k]:
                n_posted_total += books[k][t]["n_posted"]
    return dict(
        W0=float(W0_in), W=float(W), log_wealth=float(logW), max_dd=float(maxDD),
        n_dates=int(len(date_stats)),
        n_bets=int(sum(d["n_bets"] for d in date_stats)),
        n_posted_total=int(n_posted_total),
        ruin=bool(W <= 0),
        W_path=[float(x) for x in W_path],
        date_stats=date_stats if collect else None,
        collected=collected if collect else None,
        arm_state={arms[i]: dict(E=float(state[i]["E"]), maxE=float(state[i]["maxE"]),
                                 cross=state[i]["cross"], wins=int(state[i]["wins"]),
                                 losses=int(state[i]["losses"]), n_filled=int(state[i]["nf"]),
                                 mean_cost=(state[i]["csum"] / state[i]["nf"] if state[i]["nf"] > 0 else None))
                   for i in range(K)},
    )


def _ci_p(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 10:
        return [None, None], 1.0
    lo = float(np.percentile(d, 2.5))
    hi = float(np.percentile(d, 97.5))
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return [lo, hi], float(min(1.0, 2.0 * min(p_lo, p_hi)))


def run_router_benchmark(arms, arms_summary):
    books = books_from_arms(arms)
    all_dates = sorted({t for k in books for t in books[k]})
    if len(all_dates) == 0:
        return dict(error="no_active_dates", arms_summary=arms_summary)
    # Full simulations (collect row-level attribution)
    r_full = simulate_portfolio(books, all_dates, mode="router", seed=next_seed(), collect=True)
    s_full = simulate_portfolio(books, all_dates, mode="ew", seed=next_seed(), collect=True)
    point_diff = r_full["log_wealth"] - s_full["log_wealth"]
    point_dd_diff = r_full["max_dd"] - s_full["max_dd"]
    # B=2000 ET-date cluster bootstrap of the paired path
    rng = np.random.default_rng(next_seed())
    boot_logdiff = []
    boot_dddiff = []
    for b in range(B_BOOT):
        seq = list(rng.choice(all_dates, size=len(all_dates), replace=True))
        rr = simulate_portfolio(books, seq, mode="router", seed=SEED + 100003 + b)
        ss = simulate_portfolio(books, seq, mode="ew", seed=SEED + 200003 + b)
        boot_logdiff.append(rr["log_wealth"] - ss["log_wealth"])
        boot_dddiff.append(rr["max_dd"] - ss["max_dd"])
    ci_log, p_log = _ci_p(boot_logdiff)
    ci_dd, p_dd = _ci_p(boot_dddiff)
    # row-level attribution: router vs static EW
    rr = r_full["collected"] or []
    ss = s_full["collected"] or []
    map_s = {row[0]: row for row in ss}
    row_ids = [row[0] for row in rr if row[0] in map_s]
    gids = []; sds = []; arms_l = []
    pr_r = []; co_r = []; pr_s = []; co_s = []
    for row in rr:
        rid = row[0]
        if rid not in map_s:
            continue
        srow = map_s[rid]
        gids.append(row[1] or ""); sds.append(row[2]); arms_l.append(row[3])
        pr_r.append(row[4]); co_r.append(row[5])
        pr_s.append(srow[4]); co_s.append(srow[5])
    pr_r = np.asarray(pr_r, float); co_r = np.asarray(co_r, float)
    pr_s = np.asarray(pr_s, float); co_s = np.asarray(co_s, float)
    gids = np.asarray(gids, dtype=object)
    # gid-cluster and date-cluster ROI-difference bootstrap via fbq607 helper
    brd_gid = fb.boot_roi_diff(pr_r, co_r, pr_s, co_s, gids, gids, seed=next_seed())
    brd_date = fb.boot_roi_diff(pr_r, co_r, pr_s, co_s, np.asarray(sds), np.asarray(sds),
                                seed=next_seed())
    # Formal growth / drawdown tests
    growth_recs = []
    rec = dict(id="GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|log_wealth|date",
               part="F3", kind="growth", family="router_growth", fold="F3", sport="ALL",
               arm="EPROC_THOMPSON_KELLY_minus_STATIC_EW", side="portfolio", cluster="date",
               n=int(len(all_dates)), n_dates=int(len(all_dates)), n_bets=int(r_full["n_bets"]),
               delta=float(point_diff), ci=ci_log, p_value=p_log,
               n_clusters=int(len(all_dates)), router_log_wealth=float(r_full["log_wealth"]),
               static_ew_log_wealth=float(s_full["log_wealth"]),
               router_max_dd=float(r_full["max_dd"]), static_ew_max_dd=float(s_full["max_dd"]),
               router_terminal=float(r_full["W"]), static_ew_terminal=float(s_full["W"]),
               status="ok")
    TESTS.append(rec); growth_recs.append(rec)
    if brd_gid.get("point") is not None:
        rec = dict(id="GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|roi_diff|gid",
                   part="F3", kind="growth", family="router_growth_gid", fold="F3", sport="ALL",
                   arm="EPROC_THOMPSON_KELLY_minus_STATIC_EW", side="portfolio", cluster="gid",
                   n=int(len(row_ids)), n_games=int(len(set(gids))), n_dates=int(len(all_dates)),
                   n_bets=int(r_full["n_bets"]), delta=brd_gid.get("point"),
                   ci=brd_gid.get("ci"), p_value=brd_gid.get("p_two"),
                   n_clusters=brd_gid.get("n_clusters"), status="ok")
        TESTS.append(rec); growth_recs.append(rec)
    if brd_date.get("point") is not None:
        rec = dict(id="GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|roi_diff|date",
                   part="F3", kind="growth", family="router_growth_gid", fold="F3", sport="ALL",
                   arm="EPROC_THOMPSON_KELLY_minus_STATIC_EW", side="portfolio", cluster="date",
                   n=int(len(row_ids)), n_games=int(len(set(gids))), n_dates=int(len(all_dates)),
                   n_bets=int(r_full["n_bets"]), delta=brd_date.get("point"),
                   ci=brd_date.get("ci"), p_value=brd_date.get("p_two"),
                   n_clusters=brd_date.get("n_clusters"), status="ok")
        TESTS.append(rec); growth_recs.append(rec)
    rec = dict(id="DD|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|max_dd|date",
               part="F3", kind="drawdown_diff", family="router_dd", fold="F3", sport="ALL",
               arm="EPROC_THOMPSON_KELLY_minus_STATIC_EW", side="portfolio", cluster="date",
               n=int(len(all_dates)), n_dates=int(len(all_dates)), n_bets=int(r_full["n_bets"]),
               delta=float(point_dd_diff), ci=ci_dd, p_value=p_dd,
               n_clusters=int(len(all_dates)), router_max_dd=float(r_full["max_dd"]),
               static_ew_max_dd=float(s_full["max_dd"]), status="ok")
    TESTS.append(rec); growth_recs.append(rec)
    # weights summary per arm
    wsum = {}
    for k in books:
        vals = []
        for ds in r_full["date_stats"] or []:
            if k in ds["weights"]:
                vals.append(ds["weights"][k])
        wsum[k] = dict(avg_weight=float(np.mean(vals)) if vals else 0.0,
                       active_dates=int(len(vals)))
    # standalone ROI tests for arms (taker/combos) and maker filled
    arm_roi_recs = []
    for arm, df in arms.items():
        if df is None or len(df) == 0:
            continue
        if arm == "MAKER_BID1C":
            mf = df[df["fill"] == 1].copy()
            if len(mf) >= MIN_CELL_N:
                profit = mf["y"].to_numpy(float) - mf["cost"].to_numpy(float)
                cost = mf["cost"].to_numpy(float)
                roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                for cl_name, col in [("gid", "gid"), ("date", "sd")]:
                    br = fb.boot_roi(profit, cost, mf[col].astype(str).to_numpy(), seed=next_seed())
                    rec = dict(id=f"ROI|f3_router_maker|F3|{arm}_filled|ALL|{cl_name}",
                               part="F3", kind="maker", family="f3_router_maker", fold="F3",
                               sport="ALL", arm=f"{arm}_filled", side="maker", cluster=cl_name,
                               n=int(len(mf)), n_fill=int(len(mf)),
                               n_games=int(mf["gid"].nunique()), n_dates=int(mf["sd"].nunique()),
                               avg_cost=float(cost.mean()), hit_rate=float(mf["y"].mean()),
                               roi=roi, ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                               n_clusters=br["n_clusters"], status="ok")
                    TESTS.append(rec); arm_roi_recs.append(rec)
        else:
            recs = fb.add_roi_test("F3", f"f3_router_arm_{arm}", "F3", f"{arm}_standalone",
                                   df, side="taker_or_combo", sport="ALL", clusters=("gid", "date"))
            arm_roi_recs.extend(recs)
    log(f"router full: logW router={r_full['log_wealth']:.4f} static={s_full['log_wealth']:.4f} "
        f"diff={point_diff:.4f} dd router={r_full['max_dd']:.4f} static={s_full['max_dd']:.4f} "
        f"boot CI log [{ci_log[0]}, {ci_log[1]}] gid ROI diff point={brd_gid.get('point')} "
        f"ci={brd_gid.get('ci')} B={B_BOOT}")
    return dict(
        error=None,
        books_arms={k: dict(n_dates=len(v), n_rows=int(sum(d["n_posted"] for d in v.values())))
                    for k, v in books.items()},
        all_dates=all_dates,
        router_full=r_full,
        static_full=s_full,
        point_log_wealth_diff=float(point_diff),
        point_max_dd_diff=float(point_dd_diff),
        boot_B=int(B_BOOT),
        boot_log_wealth_diff_ci=ci_log,
        boot_log_wealth_diff_p=p_log,
        boot_max_dd_diff_ci=ci_dd,
        boot_max_dd_diff_p=p_dd,
        row_roi_diff_gid=brd_gid,
        row_roi_diff_date=brd_date,
        weights_summary=wsum,
        arms_summary=arms_summary,
        growth_tests=growth_recs,
        arm_roi_tests=[dict(id=t.get("id"), arm=t.get("arm"), kind=t.get("kind"),
                            n=t.get("n"), n_dates=t.get("n_dates"), roi=t.get("roi"),
                            ci=t.get("ci"), p_value=t.get("p_value"), cluster=t.get("cluster"))
                       for t in arm_roi_recs],
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-681 start: anytime-valid e-process / Thompson-Kelly capital router")
    src_audit = audit_sources()
    log(f"source audit: odds_hist_kalshi_rows={src_audit['odds_hist_kalshi_rows']} "
        f"shadow_dates={src_audit['shadow_n_dates']} real_combos={src_audit['real_kalshi_combos_rows']} "
        f"requote_2_3leg={src_audit['safe_leg_requote_2_3leg_rows']}")

    res_map, n_res, res_dates = fb.load_results_map()
    log(f"results.jsonl={n_res:,} finalized={len(res_map):,} settled_et_dates={len(res_dates)}")

    # Cache box parses so F3 builder and t2735u rest features share one parse.
    nba_box, dnp_set, nba_audit = fb.parse_nba_box_2026()
    nhl_box, nhl_pt, nhl_pk, nhl_audit = fb.parse_nhl_box_2026()
    _orig_nba = fb.parse_nba_box_2026
    _orig_nhl = fb.parse_nhl_box_2026
    fb.parse_nba_box_2026 = lambda: (nba_box, dnp_set, nba_audit)
    fb.parse_nhl_box_2026 = lambda: (nhl_box, nhl_pt, nhl_pk, nhl_audit)
    f3q = fb.build_f3_quote_panel(res_map, n_res, res_dates)
    fb.parse_nba_box_2026 = _orig_nba
    fb.parse_nhl_box_2026 = _orig_nhl
    f3n = fb.build_f3_nfl_panel()

    # Historical F1/F2 real-vig panels + creative t2735u features
    nba = add_creative_to_panel(fb.build_nba_hist(), add_nba_creative)
    nfl = add_creative_to_panel(fb.build_nfl_hist(), add_nfl_creative)
    nhl = add_creative_to_panel(fb.build_nhl_hist(), add_nhl_creative)
    ncaab = add_creative_to_panel(fb.build_ncaab_hist(), add_ncaab_creative)
    hist_panels = [nba, nfl, nhl, ncaab]
    hist_eval = {}
    for p in hist_panels:
        hist_eval[p["sport"]] = fb.eval_hist_models(p)
    hist_summaries = [x for s in ALL_SPORTS for x in hist_eval[s]["summaries"]]
    hist_roi_rows = [x for s in ALL_SPORTS for x in hist_eval[s]["roi_rows"]]
    log(f"hist summaries={len(hist_summaries)} roi_rows={len(hist_roi_rows)} tests={len(TESTS)}")

    # t2735u univariate WF creative scan on F1/F2 vs B1_market_close
    creative_summaries = creative_scan(hist_panels)

    # Historical NBA fair-correlation combo OOS vs B1_market_close
    base_pairs = build_base_nba_pairs()
    hist_combo = hist_combo_tests(base_pairs)
    # rho fitted on all pre-F3 historical seasons (causal for Dec-2026 F3)
    r1 = base_pairs["y1"].to_numpy(float) - base_pairs["p1"].to_numpy(float)
    r2 = base_pairs["y2"].to_numpy(float) - base_pairs["p2"].to_numpy(float)
    rho_f3 = float(np.corrcoef(r1, r2)[0, 1]) if (np.std(r1) > 1e-9 and np.std(r2) > 1e-9) else 0.0
    log(f"historical same-team NBA PTS pairs={len(base_pairs)} residual_rho={rho_f3:.4f}")
    hist_combo["rho_f3"] = rho_f3

    # NFL historical residual logit for F3 (uses creative features; add same columns to f3n lines)
    add_nfl_creative(f3n["lines"])
    nfl_fit = fb.fit_nfl_hist_for_f3(nfl, f3n)
    log(f"NFL F3 model trained n={nfl_fit['n_train']:,} features={nfl_fit['n_features_used']} "
        f"scored={nfl_fit['n_scored']:,}")
    f3_long = fb.combine_f3_panels(f3q, f3n, nfl_fit)
    f3_long = add_f3_creative(f3_long, nba_box, nhl_box)
    # Strict F3 window: ET Dec-2026 slate dates only; Nov 28-29 excluded.
    f3_long["sd"] = f3_long["sd"].astype(str)
    n_before_dec = len(f3_long)
    f3_long = f3_long[(f3_long["sd"] >= "2026-12-01")
                      & (~f3_long["sd"].str[5:10].isin(list(NOV_EXCL)))].reset_index(drop=True)
    log(f"F3 combined rows={len(f3_long):,} (from {n_before_dec:,}; Dec-2026 filter) "
        f"legs={f3_long['ticker'].nunique():,} dates={f3_long['sd'].nunique()} "
        f"by_sport={f3_long.groupby('sport').size().to_dict()}")

    # F3 baseline audits
    f3_roi = fb.run_f3_roi_audit(f3_long)
    f3_score = fb.run_f3_score_tests(f3_long)
    f3_arms = fb.run_f3_arm_audit(f3_long)

    # Mandatory maker sim on shadow_sim.parquet (diagnostic only, 10 ET dates)
    maker = fb.run_maker_sim(f3_long)

    # Extended quote_time_log maker panel (strict future min ask; not shadow cache)
    qlog_maker, qlog_audit = build_qlog_maker_panel(f3_long)
    qlog_cells = []
    for sport in ["ALL", "NBA", "NHL", "NCAAB"]:
        sp = qlog_maker if sport == "ALL" else qlog_maker[qlog_maker["sport"] == sport]
        if len(sp) < MIN_CELL_N:
            continue
        st = ms.cell_stats(sp, "L_1c", "fill_1c", B=B_BOOT, seed=next_seed(), include_date=True)
        if st is None:
            continue
        pt = st.get("point", {})
        qlog_cells.append(dict(
            sport=sport, n=int(pt.get("n", len(sp))), n_fill=int(pt.get("n_fill", 0)),
            fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
            adverse_vs_all=pt.get("adverse_vs_all"), mean_ask=pt.get("mean_ask"),
            roi_fill=pt.get("roi_fill_ceil"), roi_uncond=pt.get("roi_uncond_ceil"),
            ci_gid=(st.get("ci_gid", {}) or {}).get("roi_fill_ceil"),
            ci_date=(st.get("ci_date", {}) or {}).get("roi_fill_ceil"),
            p_roi_fill_pos_gid=(st.get("ci_gid", {}) or {}).get("p_roi_fill_pos"),
        ))
        # formal diagnostic maker test (never gate-qualified: shadow_dates=10<15)
        mf = sp[sp["fill_1c"] == 1].copy()
        if len(mf) >= MIN_CELL_N:
            prof = mf["y"].to_numpy(float) - mf["cost_maker"].to_numpy(float)
            cst = mf["cost_maker"].to_numpy(float)
            roi = float(prof.sum() / cst.sum()) if cst.sum() > 0 else None
            for cl_name, col in [("gid", "gid"), ("date", "sd")]:
                br = fb.boot_roi(prof, cst, mf[col].astype(str).to_numpy(), seed=next_seed())
                rec = dict(id=f"MAKER|f3_qlog|F3|{sport}|filled|{cl_name}",
                           part="F3", kind="maker", family="f3_qlog_maker", fold="F3",
                           sport=sport, arm="MAKER_BID1C_qlog", side="mixed", cluster=cl_name,
                           n=int(len(sp)), n_fill=int(len(mf)),
                           n_games=int(mf["gid"].nunique()), n_dates=int(mf["sd"].nunique()),
                           fill_rate=float(len(mf) / len(sp)), y_all=float(sp["y"].mean()) if len(sp) else None,
                           y_fill=float(mf["y"].mean()) if len(mf) else None,
                           adverse_vs_all=float(mf["y"].mean() - sp["y"].mean()) if len(sp) else None,
                           roi=roi, ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                           n_clusters=br["n_clusters"], status="ok")
                TESTS.append(rec)

    # F3 validated combos (fair-correlation markup, zero nth-root smear)
    f3_combo, combo_audit = build_f3_combos(f3_long, rho_f3)
    if len(f3_combo):
        combo_recs = fb.add_roi_test(
            "F3", "f3_combo_diag", "F3", "fair_corr_markup_all", f3_combo,
            side="combo", sport="NBA", clusters=("gid", "date"))
        for rec in combo_recs:
            rec["kind"] = "combo_roi"
    else:
        combo_recs = []
    combo_roi_summary = []
    if len(f3_combo):
        for nm, sub in [("all", f3_combo),
                        ("yy", f3_combo[f3_combo["series"] == "COMBO_YY"]),
                        ("yn", f3_combo[f3_combo["series"] == "COMBO_YN"])]:
            if len(sub) < MIN_CELL_N:
                continue
            pr = sub["y"].to_numpy(float) - sub["ask"].to_numpy(float) - fb.kalshi_fee(sub["ask"].to_numpy(float), TAKER)
            co = sub["ask"].to_numpy(float) + fb.kalshi_fee(sub["ask"].to_numpy(float), TAKER)
            combo_roi_summary.append(dict(direction=nm, n=int(len(sub)),
                                          n_dates=int(sub["sd"].nunique()),
                                          n_gids=int(sub["gid"].nunique()),
                                          avg_ask=float(sub["ask"].mean()),
                                          hit_rate=float(sub["y"].mean()),
                                          mean_p_model=float(sub["p_model"].mean()),
                                          mean_p_indep=float(sub["p_indep"].mean()),
                                          roi=float(pr.sum() / co.sum()) if co.sum() > 0 else None))

    # Capital router benchmark across arms on F3 real-ask panel
    arms, arms_summary = build_arm_books(f3_long, qlog_maker, f3_combo)
    router = run_router_benchmark(arms, arms_summary)

    # frozen_evaluator + blind_recompute on primary F3 predictions (temp files deleted inside)
    frozen, blind = fb.run_frozen_eval(f3_long)

    # Multiplicity, gates (local finalize supports growth/drawdown kinds; BH/Holm across all tests)
    mult = finalize_multiplicity_local()
    gates = compute_gates_local(f3q, maker, mult, router, src_audit)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    log(f"verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={mult['n_tests']} BH={mult['n_bh_0_05']} Holm={mult['n_holm_0_05']}")

    # Compact report-ready data
    f3_by_sport = {str(k): int(v) for k, v in f3_long.groupby("sport").size().items()}
    f3_dates_by_sport = {str(k): int(v) for k, v in f3_long.groupby("sport")["sd"].nunique().items()}
    coverage_summary = dict(
        f3="Dec-2026 real Kalshi asks (quote_time_log + derived NFL ladder)",
        et_dates=int(f3_long["sd"].nunique()),
        legs=int(f3_long["ticker"].nunique()),
        rows=int(len(f3_long)),
        by_sport=f3_by_sport,
        et_dates_by_sport=f3_dates_by_sport,
        date_min=str(f3_long["sd"].min()),
        date_max=str(f3_long["sd"].max()),
        full_coverage_gate=bool(f3q["full_gate"]),
        f3_dnp_audit=f3q["dnp_audit"],
        f3_nfl_audit=f3n["audit"],
        quote_log_series_coverage=f3q["cov_series"],
        nov28_29_excluded=True,
        spread_max=SPREAD_MAX,
        taker_fee_rate=TAKER,
        maker_fee_rate=MAKER,
        translated_main_fair_banned=True,
        dnp_excluded=True,
    )
    realvig_audits = {p["sport"]: p["audit"] for p in hist_panels}

    # Hist B1 pass specs / creative summaries compact
    hist_score_all = [t for t in TESTS if t.get("kind") == "score" and str(t.get("family", "")).startswith("hist_score_")]
    hist_score_pass = [t for t in hist_score_all if t.get("dir_pass_bh")]
    hist_pass_specs = sorted(set(
        f"{t.get('family')}|{t.get('model')}|{t.get('metric')}|{t.get('band')}"
        for t in hist_score_pass))
    # best hist deltas per sport/fold (most negative)
    hist_best = []
    for sport in ALL_SPORTS + ["NBA_combo"]:
        for fold in ["F1", "F2"]:
            cand = [t for t in hist_score_all if t.get("fold") == fold and
                    (t.get("sport") == sport or str(t.get("family", "")).find(sport) >= 0)]
            if not cand:
                continue
            cand = sorted(cand, key=lambda t: (t.get("delta") if t.get("delta") is not None else 9e9))
            b = cand[0]
            hist_best.append(dict(sport=sport, fold=fold, family=b.get("family"),
                                  model=b.get("model"), metric=b.get("metric"),
                                  band=b.get("band"), n=b.get("n"),
                                  delta=b.get("delta"), ci=b.get("ci"),
                                  p_value=b.get("p_value"), q_bh=b.get("q_bh"),
                                  dir_pass_bh=b.get("dir_pass_bh")))
    # F3 score pass / best
    f3_score_all = [t for t in TESTS if t.get("kind") == "score" and
                    (str(t.get("family", "")).startswith("f3_score_mid_") or
                     str(t.get("family", "")).startswith("f3_arm_score_"))]
    f3_score_pass = [t for t in f3_score_all if t.get("dir_pass_bh")]
    # router growth tests
    router_growth_tests = [t for t in TESTS if t.get("kind") in ("growth", "drawdown_diff")]
    arm_roi_tests = [t for t in TESTS if t.get("kind") in ("roi", "maker", "combo_roi") and
                     (str(t.get("family", "")).startswith("f3_router_") or
                      str(t.get("family", "")).startswith("f3_combo_"))]
    why = []
    why.append("Verdict NO EDGE because the strict gate requires beating BOTH B1_market_close AND Kalshi mid "
               "on F1 & F2 OOS, but historical Kalshi mid is unavailable in the 2023-25 real-vig book panel "
               "(odds_hist Kalshi rows=0; shadow_sim starts Dec-2026).")
    why.append(f"F1/F2 OOS vs B1_market_close: F1 pass={gates['hist_pass_F1_B1']} "
               f"F2 pass={gates['hist_pass_F2_B1']} (pass tests={gates['n_hist_pass_tests']}); "
               f"strict both-baseline pass={gates['hist_pass_matched_both_baselines']}.")
    why.append(f"F3 real-Kalshi score vs Kalshi mid pass={gates['f3_kalshi_mid_score_pass']} "
               f"({gates['n_f3_kalshi_mid_pass_tests']} tests); F3 taker ROI 15+ET-date both-cluster pass="
               f"{gates['f3_roi_pass_both']} ({gates['n_f3_roi_pass_both_15d']} cells); "
               f"maker pass={gates['f3_roi_pass_maker']} (shadow dates={gates['shadow_n_dates']}<15 diagnostic only).")
    why.append(f"Capital router vs static EW on F3: log-wealth router={fnum(router.get('router_full', {}).get('log_wealth'))} "
               f"vs static={fnum(router.get('static_full', {}).get('log_wealth'))}; "
               f"maxDD router={fpct(router.get('router_full', {}).get('max_dd'))} vs "
               f"static={fpct(router.get('static_full', {}).get('max_dd'))}; "
               f"route-vs-EW growth pass={gates['router_beat_static_ew_pass']}.")
    limitations = [
        "Historical Kalshi mid is absent from data/odds_hist.db (zero Kalshi rows; US sportsbooks only) and the shadow maker cache starts Dec-2026, so strict both-baseline F1/F2 certification is structurally unavailable.",
        "Mandatory maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet covers 10 ET dates (NBA/NCAAB/NHL; no NFL props), below the 15+ ET-date maker gate; the extended quote_time_log resting-order panel (strict min ask<=L at bid+1c) is diagnostic and does not replace the shadow_sim gate.",
        "F3 validated combos are 2-leg NBA same-team PTS pairs priced with a Gaussian-copula fair-correlation markup fitted on pre-F3 real-vig residuals; no settled true 2-leg/3-leg RFQ combo outcomes exist locally, and zero nth-root smearing is used.",
        "The capital router uses discrete integer contracts floor(budget/n_posted/cost), exact ceil Kalshi fees, a 50% slate exposure cap, and W0=1000; only 20 ET dates are available, so e-process / Thompson-Kelly learning is short-horizon and bootstrap power is limited.",
        "NFL/NCAAB F3 legs come from the derived ladder / quote_time_log panels (DNP excluded for NBA/NHL via ET box joins); name/line matching may drop some unmatched rows conservatively.",
    ]
    next_steps = ("Collect historical Kalshi mid/ask history for 2023-25 F1/F2 and a >=15 ET-date maker shadow cache including NFL props; "
                  "extend the F3 real-ask window beyond Dec-2026 so the e-process / Thompson-Kelly router can be evaluated over more ET dates; "
                  "re-run the frozen evaluator and blind recomputation on the winner if any strict gate passes.")

    result = dict(
        study=STUDY,
        spec="FBQ-681 anytime-valid e-process / Thompson-Kelly capital router across F3 real-ask taker singles, maker bid+1c & validated fair-correlation combos vs static equal-weight",
        seed=SEED, B=B_BOOT, runtime_s_so_far=float(time.time() - T0),
        verdict=verdict, gates=gates, multiplicity=mult,
        source_audit=src_audit,
        f3_coverage=coverage_summary,
        realvig_audits=realvig_audits,
        hist_summaries=hist_summaries,
        hist_roi_rows=hist_roi_rows[:120],
        creative_scan_summaries=creative_summaries,
        hist_combo=dict(audit=hist_combo.get("audit"), error=hist_combo.get("error"),
                        rho_f3=rho_f3, summaries=hist_combo.get("summaries")),
        hist_best=hist_best,
        f3_roi_summary=f3_roi[:120],
        f3_score_summary=f3_score[:120],
        f3_arms=f3_arms,
        maker=maker,
        maker_qlog=dict(audit=qlog_audit, cells=qlog_cells,
                        note=("quote_time_log-derived resting-order diagnostic using maker_fill_simulator strict min-ask<=L rule "
                              "at bid+1c; shadow_sim mandatory diagnostic above is the gate input and has 10 ET dates <15.")),
        f3_combos=dict(audit=combo_audit, roi_summary=combo_roi_summary,
                       formal_tests=[dict(id=t.get("id"), kind=t.get("kind"), n=t.get("n"),
                                          n_dates=t.get("n_dates"), roi=t.get("roi"),
                                          ci=t.get("ci"), p_value=t.get("p_value"),
                                          cluster=t.get("cluster")) for t in combo_recs]),
        router={k: v for k, v in router.items() if k not in ("books_arms",)},
        router_arms=arms_summary,
        router_growth_tests=[dict(t, **{}) for t in router_growth_tests],
        router_arm_roi_tests=arm_roi_tests,
        frozen_eval=frozen,
        blind_recompute=blind,
        why=why,
        limitations=limitations,
        next_steps=next_steps,
        artifacts=dict(
            script=f"research/freebuff_runs/{STEM}.py",
            report=f"research/freebuff_runs/{STEM}.md",
            metrics=f"research/freebuff_runs/{STEM}.json",
            master_findings="research/freebuff_runs/MASTER_FINDINGS.md",
        ),
    )
    result = sanitize(result)
    save_outputs(result)
    # Verify evidence before touching MASTER_FINDINGS
    vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50"],
                        capture_output=True, text=True)
    verify_ok = vr.returncode == 0
    log(f"verify_study_evidence rc={vr.returncode} ok={verify_ok}")
    if not verify_ok:
        log((vr.stdout or vr.stderr)[-1200:])
    result["verify_rc"] = int(vr.returncode)
    result["verify_ok"] = bool(verify_ok)
    result["verify_output_tail"] = sanitize((vr.stdout or "")[-600:])
    result["runtime_s"] = float(time.time() - T0)
    result = sanitize(result)
    save_outputs(result)
    if verify_ok:
        append_master(result)
    cleanup_work()
    log(f"FBQ-681 done runtime={time.time() - T0:.1f}s verdict={verdict} verify_ok={verify_ok}")
    return result


# ---------------------------------------------------------------------------
# Local multiplicity / gates (extend fbq607 kinds with growth + drawdown_diff)
# ---------------------------------------------------------------------------
def finalize_multiplicity_local():
    ps = [t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS]
    qbh = fb.bh_adjust(ps)
    qh = fb.holm_adjust(ps)
    for t, q1, q2 in zip(TESTS, qbh, qh):
        t["q_bh"] = float(q1) if np.isfinite(q1) else None
        t["q_holm"] = float(q2) if np.isfinite(q2) else None
        t["bh_pass"] = bool(np.isfinite(q1) and q1 <= 0.05)
        t["holm_pass"] = bool(np.isfinite(q2) and q2 <= 0.05)
        ci = t.get("ci") or [None, None]
        kind = t.get("kind")
        if kind == "score":
            ok_dir = (t.get("delta") is not None and t["delta"] < 0
                      and ci[1] is not None and ci[1] < 0)
        elif kind == "roi":
            ok_dir = (t.get("roi") is not None and t["roi"] > 0
                      and ci[0] is not None and ci[0] > 0)
        elif kind in ("roi_gap", "roi_cliff"):
            ok_dir = True
        elif kind in ("maker", "combo_roi"):
            ok_dir = (t.get("roi") is not None and t["roi"] > 0
                      and ci[0] is not None and ci[0] > 0)
        elif kind == "as":
            ok_dir = (t.get("delta") is not None and t["delta"] < 0
                      and ci[1] is not None and ci[1] < 0)
        elif kind == "growth":
            ok_dir = (t.get("delta") is not None and t["delta"] > 0
                      and ci[0] is not None and ci[0] > 0)
        elif kind == "drawdown_diff":
            ok_dir = (t.get("delta") is not None and t["delta"] < 0
                      and ci[1] is not None and ci[1] < 0)
        else:
            ok_dir = True
        t["dir_pass_bh"] = bool(ok_dir and t.get("bh_pass"))
        t["dir_pass_holm"] = bool(ok_dir and t.get("holm_pass"))
        if kind == "score" and t.get("family") == "hist_score_combo":
            pass
    with_p = sum(1 for t in TESTS if t.get("p_value") is not None and np.isfinite(t.get("p_value", np.nan)))
    n_bh = sum(1 for t in TESTS if t.get("bh_pass"))
    n_holm = sum(1 for t in TESTS if t.get("holm_pass"))
    fams = Counter(t.get("family") for t in TESTS)
    log(f"multiplicity: tests={len(TESTS)} with_p={with_p} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    return dict(n_tests=int(len(TESTS)), n_with_p=int(with_p), n_bh_0_05=int(n_bh),
                n_holm_0_05=int(n_holm),
                n_family_bh_0_05=int(sum(1 for fam in fams if any(
                    t.get("family") == fam and t.get("bh_pass") for t in TESTS))),
                families={str(k): int(v) for k, v in fams.items()})


def compute_gates_local(f3_quote, maker, mult, router, src_audit):
    hist_score = [t for t in TESTS if t.get("kind") == "score" and
                  str(t.get("family", "")).startswith("hist_score_")]
    def hist_pass(fold):
        return any(t.get("dir_pass_bh") for t in hist_score if t.get("fold") == fold)
    hist_pass_F1 = bool(hist_pass("F1")); hist_pass_F2 = bool(hist_pass("F2"))
    hist_pass_specs = sorted(set(
        f"{t.get('family')}|{t.get('model')}|{t.get('metric')}|{t.get('band')}"
        for t in hist_score if t.get("dir_pass_bh")))
    f3_score = [t for t in TESTS if t.get("kind") == "score" and
                (str(t.get("family", "")).startswith("f3_score_mid_") or
                 str(t.get("family", "")).startswith("f3_arm_score_"))]
    f3_score_pass = [t for t in f3_score if t.get("dir_pass_bh")]
    f3_kalshi_mid_score_pass = bool(len(f3_score_pass) > 0)
    f3_roi = [t for t in TESTS if t.get("kind") == "roi" and
              (str(t.get("family", "")).startswith("f3_roi_") or
               str(t.get("family", "")).startswith("f3_arm_"))]
    by_cell = {}
    for t in f3_roi:
        key = (t.get("family"), t.get("fold"), t.get("sport"), t.get("arm"), t.get("side"))
        by_cell.setdefault(key, {})[t.get("cluster")] = t
    roi_pass_both = []
    for key, dct in by_cell.items():
        g = dct.get("gid"); dt = dct.get("date")
        if g and dt and g.get("dir_pass_bh") and dt.get("dir_pass_bh"):
            nd = max(g.get("n_dates") or 0, dt.get("n_dates") or 0)
            if nd >= 15:
                roi_pass_both.append(dict(cell=str(key), n=g.get("n"), n_dates=nd,
                                          roi=g.get("roi"), q_bh=g.get("q_bh")))
    f3_roi_pass_both = bool(len(roi_pass_both) > 0)
    shadow_dates = maker.get("shadow_dates", [])
    maker_tests = [t for t in TESTS if t.get("kind") == "maker"]
    maker_pass = [t for t in maker_tests if t.get("dir_pass_bh") and len(shadow_dates) >= 15]
    f3_roi_pass_maker = bool(len(maker_pass) > 0)
    as_tests = [t for t in TESTS if t.get("kind") == "as"]
    as_pass = [t for t in as_tests if t.get("dir_pass_bh")]
    adverse_sel_reduction_pass = bool(len(as_pass) > 0 and len(shadow_dates) >= 15)
    full_gate = bool(f3_quote["full_gate"])
    historical_kalshi_mid_available = bool(src_audit.get("historical_kalshi_mid_available", False))
    hist_both_pass = bool(historical_kalshi_mid_available and hist_pass_F1 and hist_pass_F2)
    DEPLOYABLE_FIX = bool(hist_both_pass and (f3_kalshi_mid_score_pass or adverse_sel_reduction_pass))
    EDGE = bool(full_gate and hist_both_pass and (f3_roi_pass_both or f3_roi_pass_maker))
    growth_tests = [t for t in TESTS if t.get("kind") == "growth"]
    growth_pass = [t for t in growth_tests if t.get("dir_pass_bh")]
    dd_tests = [t for t in TESTS if t.get("kind") == "drawdown_diff"]
    dd_pass = [t for t in dd_tests if t.get("dir_pass_bh")]
    router_beat_static_ew_pass = bool(len(growth_pass) > 0)
    r_full = router.get("router_full", {}) if router else {}
    s_full = router.get("static_full", {}) if router else {}
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        f3_full_coverage_gate=full_gate,
        historical_kalshi_mid_available=historical_kalshi_mid_available,
        hist_pass_F1_B1=hist_pass_F1, hist_pass_F2_B1=hist_pass_F2,
        hist_pass_matched_both_baselines=hist_both_pass,
        hist_pass_specs=hist_pass_specs[:60],
        n_hist_pass_tests=sum(1 for t in hist_score if t.get("dir_pass_bh")),
        f3_kalshi_mid_score_pass=f3_kalshi_mid_score_pass,
        n_f3_kalshi_mid_pass_tests=int(len(f3_score_pass)),
        f3_roi_pass_both=f3_roi_pass_both,
        n_f3_roi_pass_both_15d=int(len(roi_pass_both)),
        f3_roi_pass_examples=roi_pass_both[:12],
        f3_roi_pass_maker=f3_roi_pass_maker,
        adverse_sel_reduction_pass=adverse_sel_reduction_pass,
        shadow_n_dates=int(len(shadow_dates)),
        router_beat_static_ew_pass=router_beat_static_ew_pass,
        router_growth_pass_tests=[t.get("id") for t in growth_pass],
        router_drawdown_pass_tests=[t.get("id") for t in dd_pass],
        router_log_wealth_diff=router.get("point_log_wealth_diff"),
        router_max_dd_diff=router.get("point_max_dd_diff"),
        router_log_wealth_router=r_full.get("log_wealth"),
        router_log_wealth_static_ew=s_full.get("log_wealth"),
        router_max_dd=r_full.get("max_dd"),
        static_ew_max_dd=s_full.get("max_dd"),
        router_terminal=r_full.get("W"),
        static_ew_terminal=s_full.get("W"),
    )
    return gates


# ---------------------------------------------------------------------------
# Save outputs / MASTER append / cleanup
# ---------------------------------------------------------------------------
def save_outputs(result):
    j = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(j, fh, indent=1, allow_nan=False)
    md = build_report_md(j)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)


def build_report_md(r):
    g = r["gates"]; m = r["multiplicity"]; rt = r.get("router", {})
    rf = rt.get("router_full", {}); sf = rt.get("static_full", {})
    lines = []
    A = lines.append
    A(f"# {STUDY}: Anytime-Valid E-Process Capital Router vs Static Equal-Weight")
    A("")
    A(f"**Verdict:** {r['verdict']}  |  **EDGE:** {g['EDGE']}  |  **DEPLOYABLE FIX:** {g['DEPLOYABLE_FIX']}  "
      f"|  **Full F3 coverage gate:** {g['f3_full_coverage_gate']}  |  **Runtime:** {fnum(r.get('runtime_s'), 1)} s")
    A("")
    A("Research only. Read-only SQLite (`data/odds_hist.db` via `file:...?mode=ro`, audit only), "
      "read-only parquet/JSON, exact ceil Kalshi fees, ET `slate_date` joins, Nov 28-29 excluded, DNP excluded. "
      "No live wiring, no bets, no trading APIs, no secrets, no git commit/push.")
    A("")
    A("## 1. Executive Summary")
    A("")
    for w in r.get("why", []):
        A(f"- {w}")
    A("")
    A(f"Formal tests: **{m['n_tests']}** (with p: {m['n_with_p']}); BH q<=0.05: **{m['n_bh_0_05']}**; "
      f"Holm q<=0.05: **{m['n_holm_0_05']}**; families with any BH pass: **{m['n_family_bh_0_05']}**.")
    A("")
    A("## 2. Data, Split & Guardrail Audit")
    A("")
    A(f"- F3 real Kalshi panel: **{r['f3_coverage']['rows']:,}** side rows / **{r['f3_coverage']['legs']:,}** "
      f"tickers over **{r['f3_coverage']['et_dates']} ET dates** ({r['f3_coverage']['date_min']} to {r['f3_coverage']['date_max']}); "
      f"by_sport={r['f3_coverage']['by_sport']}; dates_by_sport={r['f3_coverage']['et_dates_by_sport']}.")
    A(f"- F3 coverage gate (15+ ET dates, 23k+ legs): **{r['f3_coverage']['full_coverage_gate']}**; "
      f"spread <= {SPREAD_MAX}, exact ceil taker fee {TAKER}, maker fee {MAKER}, "
      f"translated_main_fair banned=True, DNP excluded=True.")
    A(f"- Historical Kalshi mid availability: **{r['source_audit']['historical_kalshi_mid_available']}** "
      f"(odds_hist prop_lines={r['source_audit']['odds_hist_prop_lines']:,}, Kalshi rows={r['source_audit']['odds_hist_kalshi_rows']}; "
      f"top books={r['source_audit']['odds_hist_top_books'][:4]}).")
    A(f"- shadow_sim.parquet: rows={r['maker'].get('shadow_rows')}, games={r['maker'].get('shadow_games')}, "
      f"ET dates={r['source_audit']['shadow_n_dates']} ({r['source_audit']['shadow_date_min']} to {r['source_audit']['shadow_date_max']}; "
      f"<15 => mandatory maker sim diagnostic only).")
    A(f"- real_kalshi_combos rows={r['source_audit']['real_kalshi_combos_rows']} modes={r['source_audit']['real_kalshi_combos_modes']}; "
      f"requote rows={r['source_audit']['safe_leg_requote_rows']} (2-3 leg={r['source_audit']['safe_leg_requote_2_3leg_rows']}); "
      f"settled true 2/3-leg RFQ combo outcomes=0.")
    A("")
    A("### Real-vig historical audits (zero translated_main_fair)")
    rows = []
    for s, a in r.get("realvig_audits", {}).items():
        rows.append([s, a.get("rows_consensus_main", a.get("rows_source_book_2023_2025", a.get("lines"))),
                     a.get("lines"), a.get("sides_rows"), a.get("band80_95_rows"),
                     fnum(a.get("fair_eq_ask_rate"), 4), a.get("translated_main_fair_used", 0),
                     a.get("served_f_p_model_coverage")])
    A(md_table(["sport", "raw_rows", "lines", "sides", "80_95_rows", "fair==ask_rate",
                "translated_main_fair_used", "served_cov"], rows))
    A("")
    A("## 3. t2735u Creative Features & Exact Discrete FFT PMFs")
    A("")
    A("- Creative features were invented and walk-forward tested only on strictly causal inputs: "
      "NBA form/line gap, form z-line, form x minutes share, b2b x SD, FFT NB p_over; "
      "NFL snap gap, role combo, dud x snap, rest x snap; NHL TOI x PP share, point rate x TOI, "
      "PP trend x TOI, b2b x TOI; NCAAB tempo gap, implied gap, abs spread fraction, b2b x rest.")
    A("- Exact discrete FFT PMF feature `t2735u_fft_p_over` uses moment-matched half-step negative-binomial / "
      "Poisson component PMFs convolved by inverse FFT on the integer grid.")
    cs = r.get("creative_scan_summaries", [])
    A(f"- t2735u univariate WF tests vs B1_market_close: **{len(cs)}** cluster cells; "
      f"passing BH direction tests: **{sum(1 for t in TESTS if t.get('family') == 'hist_creative_t2735u' and t.get('dir_pass_bh'))}**.")
    if cs:
        best = sorted([x for x in cs if x.get("delta") is not None], key=lambda x: x["delta"])[:12]
        A(md_table(["sport", "fold", "feature", "metric", "n", "delta", "CI95", "p", "cluster"],
                   [[x.get("sport"), x.get("fold"), x.get("feature"), x.get("metric"), x.get("n"),
                     fnum(x.get("delta"), 5),
                     f"[{fnum((x.get('ci') or [None, None])[0], 5)}, {fnum((x.get('ci') or [None, None])[1], 5)}]",
                     fnum(x.get("p_value"), 4), x.get("cluster")] for x in best]))
    A("")
    A("## 4. F1/F2 Out-of-Sample Score Results (vs B1_market_close)")
    A("")
    A(f"Historical Kalshi mid is unavailable, so F1/F2 OOS results are vs real-vig B1_market_close only. "
      f"Pass cells (BH direction): F1={g['hist_pass_F1_B1']}, F2={g['hist_pass_F2_B1']}, "
      f"strict both-baseline={g['hist_pass_matched_both_baselines']}.")
    hb = r.get("hist_best", [])
    if hb:
        A(md_table(["sport", "fold", "model", "metric", "band", "n", "delta", "CI95", "p", "q_bh", "pass"],
                   [[x.get("sport"), x.get("fold"), x.get("model"), x.get("metric"), x.get("band"),
                     x.get("n"), fnum(x.get("delta"), 5),
                     f"[{fnum((x.get('ci') or [None, None])[0], 5)}, {fnum((x.get('ci') or [None, None])[1], 5)}]",
                     fnum(x.get("p_value"), 4), fnum(x.get("q_bh"), 4), x.get("dir_pass_bh")]
                    for x in hb]))
    A("")
    A(f"Historical NBA fair-correlation combo OOS audit: rho_f3={fnum(r.get('hist_combo', {}).get('rho_f3'), 4)}; "
      f"audit={r.get('hist_combo', {}).get('audit')}; summaries={len(r.get('hist_combo', {}).get('summaries', []))}.")
    A("")
    A("## 5. F3 Real-Kalshi Baseline & Maker Diagnostics")
    A("")
    A(f"- F3 score vs Kalshi mid pass: **{g['f3_kalshi_mid_score_pass']}** "
      f"({g['n_f3_kalshi_mid_pass_tests']} passing tests).")
    A(f"- F3 real-ask taker ROI 15+ ET-date both-cluster pass: **{g['f3_roi_pass_both']}** "
      f"({g['n_f3_roi_pass_both_15d']} cells).")
    A(f"- Mandatory shadow_sim maker pass: **{g['f3_roi_pass_maker']}** (shadow dates={g['shadow_n_dates']}<15, "
      f"adverse-selection reduction pass={g['adverse_sel_reduction_pass']}).")
    if r.get("maker", {}).get("cells"):
        A("")
        A("### Mandatory maker_fill_simulator.py on shadow_sim.parquet (diagnostic only)")
        rows = []
        for x in r["maker"]["cells"][:25]:
            rows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("variant"),
                         x.get("n"), x.get("n_fill"), fnum(x.get("fill_rate"), 3),
                         fnum(x.get("y_all"), 4), fnum(x.get("y_fill"), 4),
                         fnum(x.get("adverse_vs_all"), 4), fpct(x.get("roi_fill")),
                         f"[{fpct((x.get('ci_gid') or [None, None])[0])}, {fpct((x.get('ci_gid') or [None, None])[1])}]"])
        A(md_table(["sport", "side", "band", "variant", "n", "n_fill", "fill_rate", "y_all",
                    "y_fill", "AS_vs_all", "ROI_fill", "gid CI95"], rows))
    A("")
    mq = r.get("maker_qlog", {})
    A(f"### Extended quote_time_log maker panel (strict min-ask<=L at bid+1c; diagnostic, "
      f"{mq.get('audit', {}).get('n_dates')} ET dates)")
    A(f"audit={mq.get('audit')}")
    if mq.get("cells"):
        A("")
        A(md_table(["sport", "n", "n_fill", "fill_rate", "y_all", "y_fill", "AS_vs_all", "ROI_fill", "gid CI95"],
                   [[x.get("sport"), x.get("n"), x.get("n_fill"), fnum(x.get("fill_rate"), 3),
                     fnum(x.get("y_all"), 4), fnum(x.get("y_fill"), 4), fnum(x.get("adverse_vs_all"), 4),
                     fpct(x.get("roi_fill")),
                     f"[{fpct((x.get('ci_gid') or [None, None])[0])}, {fpct((x.get('ci_gid') or [None, None])[1])}]"]
                    for x in mq["cells"]]))
    A("")
    A("## 6. Validated 2-Leg Fair-Correlation-Markup Combos")
    A("")
    A(f"- Construction: NBA same-team top-2 PTS pairs, bivariate Gaussian copula with fitted residual "
      f"rho={fnum(r.get('hist_combo', {}).get('rho_f3'), 4)}; combo ask = ask1*ask2*M_fair where "
      f"M_fair = P_copula(cell)/(p1_market*p2_market); zero nth-root smearing; no naive same-player SGP baseline.")
    A(f"- Audit: {r.get('f3_combos', {}).get('audit')}")
    if r.get("f3_combos", {}).get("roi_summary"):
        A("")
        A(md_table(["direction", "n", "dates", "gids", "avg_ask", "hit", "mean_p_model", "mean_p_indep", "ROI"],
                   [[x.get("direction"), x.get("n"), x.get("n_dates"), x.get("n_gids"),
                     fnum(x.get("avg_ask"), 4), fnum(x.get("hit_rate"), 4),
                     fnum(x.get("mean_p_model"), 4), fnum(x.get("mean_p_indep"), 4), fpct(x.get("roi"))]
                    for x in r["f3_combos"]["roi_summary"]]))
    if r.get("f3_combos", {}).get("formal_tests"):
        A("")
        A(md_table(["test", "cluster", "n", "dates", "ROI", "CI95", "p", "q_bh"],
                   [[x.get("id"), x.get("cluster"), x.get("n"), x.get("n_dates"), fpct(x.get("roi")),
                     f"[{fpct((x.get('ci') or [None, None])[0])}, {fpct((x.get('ci') or [None, None])[1])}]",
                     fnum(x.get("p_value"), 4), fnum(x.get("q_bh"), 4)]
                    for x in r["f3_combos"]["formal_tests"]]))
    A("")
    A("## 7. Capital Router Benchmark (F3 Real-Ask Panel)")
    A("")
    A(f"- Engine: W0={r['router'].get('router_full', {}).get('W0', W0)}, discrete integer contracts "
      f"floor(budget/n_posted/cost), exact ceil fees, 50% slate exposure cap, top-20 arm selections per ET date, "
      f"anytime-valid GRAPA betting e-process (causal lambda from prior arm returns) x Thompson-Kelly arm weights "
      f"(Beta posterior + causal sampled Kelly, exploration floor {EXPLORE}). B={B_BOOT} paired ET-date path bootstrap "
      f"and gid/date row-level ROI bootstrap.")
    A("")
    A(md_table(["portfolio", "terminal W", "log wealth", "max drawdown", "n_bets", "n_dates", "ruin"],
               [["EPROC_THOMPSON_KELLY", fnum(rf.get("W"), 2), fnum(rf.get("log_wealth"), 4),
                 fpct(rf.get("max_dd")), rf.get("n_bets"), rf.get("n_dates"), rf.get("ruin")],
                ["STATIC_EW", fnum(sf.get("W"), 2), fnum(sf.get("log_wealth"), 4),
                 fpct(sf.get("max_dd")), sf.get("n_bets"), sf.get("n_dates"), sf.get("ruin")]]))
    A("")
    A(f"- Paired log-wealth diff (router - static EW): point={fnum(rt.get('point_log_wealth_diff'), 4)}, "
      f"B={B_BOOT} date-cluster CI=[{fnum(rt.get('boot_log_wealth_diff_ci', [None, None])[0], 4)}, "
      f"{fnum(rt.get('boot_log_wealth_diff_ci', [None, None])[1], 4)}], p={fnum(rt.get('boot_log_wealth_diff_p'), 4)}.")
    A(f"- Paired max-drawdown diff (router - static EW): point={fpct(rt.get('point_max_dd_diff'))}, "
      f"date-cluster CI=[{fpct(rt.get('boot_max_dd_diff_ci', [None, None])[0])}, "
      f"{fpct(rt.get('boot_max_dd_diff_ci', [None, None])[1])}], p={fnum(rt.get('boot_max_dd_diff_p'), 4)}.")
    brg = rt.get("row_roi_diff_gid", {}) or {}
    brd = rt.get("row_roi_diff_date", {}) or {}
    A(f"- Row-level ROI diff router - static EW: gid point={fpct(brg.get('point'))} CI="
      f"[{fpct((brg.get('ci') or [None, None])[0])}, {fpct((brg.get('ci') or [None, None])[1])}]; "
      f"date point={fpct(brd.get('point'))} CI=[{fpct((brd.get('ci') or [None, None])[0])}, "
      f"{fpct((brd.get('ci') or [None, None])[1])}].")
    A("")
    if r.get("router_arms"):
        A("### Router arm books")
        A(md_table(["arm", "n_rows", "dates", "gids", "n_filled", "avg_cost", "hit", "avg_edge"],
                   [[x.get("arm"), x.get("n_rows"), x.get("n_dates"), x.get("n_gids"),
                     x.get("n_filled"), fnum(x.get("avg_cost"), 4), fnum(x.get("hit_rate"), 4),
                     fnum(x.get("avg_edge"), 4)] for x in r["router_arms"]]))
        A("")
    ws = rt.get("weights_summary", {})
    if ws:
        A("### Router average weights and final e-values")
        rows = []
        for arm, w in ws.items():
            st = rf.get("arm_state", {}).get(arm, {})
            rows.append([arm, fnum(w.get("avg_weight"), 4), w.get("active_dates"),
                         fnum(st.get("E"), 3), fnum(st.get("maxE"), 3), st.get("cross"),
                         st.get("wins"), st.get("losses"), st.get("n_filled")])
        A(md_table(["arm", "avg_weight", "active_dates", "final_E", "max_E", "Ville20_cross",
                    "win_bets", "loss_bets", "n_filled"], rows))
        A("")
    if rt.get("growth_tests"):
        A("### Formal router growth / drawdown tests (B=2000 clustered)")
        A(md_table(["test", "kind", "cluster", "n", "delta", "CI95", "p", "q_bh", "q_holm", "pass"],
                   [[x.get("id"), x.get("kind"), x.get("cluster"), x.get("n"),
                     fnum(x.get("delta"), 5),
                     f"[{fnum((x.get('ci') or [None, None])[0], 5)}, {fnum((x.get('ci') or [None, None])[1], 5)}]",
                     fnum(x.get("p_value"), 4), fnum(x.get("q_bh"), 4), fnum(x.get("q_holm"), 6),
                     x.get("dir_pass_bh")] for x in rt["growth_tests"]]))
        A("")
    if r.get("router_arm_roi_tests"):
        A("### Standalone arm ROI (clustered; maker arm filled rows only)")
        rows = []
        for x in r["router_arm_roi_tests"]:
            if x.get("cluster") == "gid" or x.get("kind") == "maker":
                rows.append([x.get("arm"), x.get("kind"), x.get("cluster"), x.get("n"),
                             x.get("n_dates"), fpct(x.get("roi")),
                             f"[{fpct((x.get('ci') or [None, None])[0])}, {fpct((x.get('ci') or [None, None])[1])}]",
                             fnum(x.get("p_value"), 4), fnum(x.get("q_bh"), 4)])
        A(md_table(["arm", "kind", "cluster", "n", "dates", "ROI", "CI95", "p", "q_bh"], rows))
        A("")
    A("## 8. Frozen Evaluator / Blind Recompute")
    A("")
    fz = r.get("frozen_eval", {}) or {}
    bl = r.get("blind_recompute", {}) or {}
    A(f"- frozen_evaluator variants: {list((fz.get('variants') or {}).keys())}; "
      f"preds_rows={fz.get('preds_rows')}; blind_recompute summary keys={list(bl.keys())[:12]}; "
      f"temp prediction files deleted=True.")
    A("")
    A("## 9. Multiplicity, Gates & Conclusion")
    A("")
    A(md_table(["gate", "value"], [[k, g.get(k)] for k in [
        "EDGE", "DEPLOYABLE_FIX", "f3_full_coverage_gate", "historical_kalshi_mid_available",
        "hist_pass_F1_B1", "hist_pass_F2_B1", "hist_pass_matched_both_baselines",
        "f3_kalshi_mid_score_pass", "f3_roi_pass_both", "f3_roi_pass_maker",
        "adverse_sel_reduction_pass", "shadow_n_dates", "router_beat_static_ew_pass"]]))
    A("")
    A(f"- Multiplicity families: {m['families']}")
    A("")
    A("### Limitations")
    for x in r.get("limitations", []):
        A(f"- {x}")
    A("")
    A("### Next Steps")
    A(f"- {r.get('next_steps')}")
    A("")
    A("## 10. Artifacts")
    A("")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`")
    A("")
    return "\n".join(lines) + "\n"


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]
    rt = result.get("router", {}); rf = rt.get("router_full", {}); sf = rt.get("static_full", {})
    co = result["f3_coverage"]
    mq = result.get("maker_qlog", {}).get("cells", [])
    mq_txt = "; ".join(f"{x.get('sport')} fill={fnum(x.get('fill_rate'),3)} ROI={fpct(x.get('roi_fill'))}"
                       for x in mq[:3])
    combo_roi = result.get("f3_combos", {}).get("roi_summary", [])
    combo_txt = "; ".join(f"{x.get('direction')} n={x.get('n')} ROI={fpct(x.get('roi'))}"
                          for x in combo_roi[:2])
    lines = [
        f"## FBQ-681 verified summary (2026-12-26)",
        f"1. **Verdict: {result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"anytime-valid e-process/Thompson-Kelly capital router across F3 real-ask taker singles, maker bid+1c & "
        f"validated fair-correlation-markup combos vs static equal-weight; formal tests={m['n_tests']}, "
        f"BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}; B={B_BOOT} gid/ET-date clustered.",
        f"2. **Coverage/guardrails:** F3 real Kalshi rows={co['rows']:,} / legs={co['legs']:,} over {co['et_dates']} ET dates "
        f"({co['date_min']}..{co['date_max']}), full gate={co['full_coverage_gate']}; spread<=0.05 exact ceil fees, "
        f"ET slate_date, Nov 28-29/DNP excluded, zero translated_main_fair rows; historical Kalshi mid available=False "
        f"(odds_hist Kalshi rows=0); shadow_sim ET dates={g['shadow_n_dates']} (<15 diagnostic).",
        f"3. **F1/F2 OOS vs B1_market_close:** F1 pass={g['hist_pass_F1_B1']}, F2 pass={g['hist_pass_F2_B1']}, "
        f"strict both-baseline pass={g['hist_pass_matched_both_baselines']} (pass tests={g['n_hist_pass_tests']}); "
        f"t2735u creative WF cells={len(result.get('creative_scan_summaries', []))}; "
        f"hist fair-corr combo rho={fnum(result.get('hist_combo', {}).get('rho_f3'),4)}.",
        f"4. **F3 & router:** Kalshi-mid score pass={g['f3_kalshi_mid_score_pass']} ({g['n_f3_kalshi_mid_pass_tests']} tests); "
        f"taker ROI 15+date pass={g['f3_roi_pass_both']} ({g['n_f3_roi_pass_both_15d']} cells); maker pass="
        f"{g['f3_roi_pass_maker']}; router vs static EW log-wealth={fnum(rf.get('log_wealth'),4)} vs "
        f"{fnum(sf.get('log_wealth'),4)} (CI date diff={fnum((rt.get('boot_log_wealth_diff_ci') or [None,None])[0],4)}.."
        f"{fnum((rt.get('boot_log_wealth_diff_ci') or [None,None])[1],4)}), maxDD={fpct(rf.get('max_dd'))} vs "
        f"{fpct(sf.get('max_dd'))}, growth pass={g['router_beat_static_ew_pass']}; qlog maker diagnostic {mq_txt}; "
        f"combos {combo_txt} (no nth-root smear, 0 settled true 2/3-leg RFQ outcomes).",
        f"5. **Artifacts/verification:** `research/freebuff_runs/{STEM}.py`, "
        f"`research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, this 5-line append; "
        f"frozen_evaluator+blind_recompute ran with temp prediction dumps deleted; verify_study_evidence ok="
        f"{result.get('verify_ok')}; read-only inputs/SQLite ?mode=ro, zero live wiring/API/secrets/bets/git push.",
    ]
    return "\n".join(lines) + "\n"


def append_master(result):
    block = build_master_append(result)
    text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    hdr = "## FBQ-681 verified summary"
    if hdr in text:
        i = text.index(hdr)
        j = text.find("\n## ", i + len(hdr))
        if j == -1:
            text = text[:i].rstrip() + "\n\n"
        else:
            text = text[:i].rstrip() + "\n\n" + text[j + 1:]
    if not text.endswith("\n"):
        text += "\n"
    text = text.rstrip() + "\n\n" + block
    MASTER.write_text(text, encoding="utf-8")
    log("appended 5-line verified FBQ-681 summary to MASTER_FINDINGS.md")


def cleanup_work():
    # delete any temp prediction dumps created by frozen_evaluator / blind_recompute and work dir
    try:
        for p in WORK.glob("*"):
            try:
                if p.is_file():
                    p.unlink()
            except Exception:
                pass
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    # final disk hygiene scan of study temp prediction dumps
    for pat in ["*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                "*_oos_predictions.parquet", "tmp_preds_*", "tmp_claimed*", "tmp_eval_*"]:
        for p in HERE.glob(pat):
            try:
                if p.is_file():
                    p.unlink()
            except Exception:
                pass
    log("work dir and temp prediction dumps removed")


if __name__ == "__main__":
    main()
