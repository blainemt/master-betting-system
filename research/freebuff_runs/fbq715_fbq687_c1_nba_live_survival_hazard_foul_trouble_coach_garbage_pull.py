#!/usr/bin/env python3
"""FBQ-715 (FBQ-687/689 Child #1): NBA Live In-Game Survival/Hazard Model for
Remaining-Time Scoring Under Foul-Trouble & Coach Pull Margins (t2735u-a).

Research only. Read-only inputs; no bets/APIs/live wiring; no SQLite writes
(odds_hist.db is NOT needed and is not opened; quote logs are parquet).
Outputs (only inside research/freebuff_runs/):
  fbq715_..._pull.py (self) / .json / .md / _preds.csv

Hypothesis: a causal live survival/hazard model for remaining player minutes
and scoring rate, conditioned on coach-specific garbage-time pull margins
(lead >= M at Q4 clock <= t), Q1/Q2 2-3 foul benching durations, and live
possession pace, beats live Kalshi mid/ask on in-game prop residuals.

Data reality (verified locally, reported honestly):
  * 2023-24/2024-25 NBA PBP text is unavailable locally (summary_slim starts
    2025-10; raw nba_v2/summary starts 2026-10). F1/F2 formal folds therefore
    use strictly-causal pregame hazard proxies already in fs_nba_base.parquet
    (real-vig consensus_main main line: nv_over/po) + cos065 tail-hazard
    prior features. The true live PBP hazard (foul-bench durations, Q4 pull
    margins) is tested in a causal chronological 2025-26 halftime auxiliary
    arm and its expanding team priors are applied zero-refit to F3.
  * No historical Kalshi mid exists for 2023-26 NBA props (quote_time_log
    starts 2026-12-03), so F1/F2 are scored vs B1_market_close (real-vig
    consensus_main) only; the strict both-baseline F1/F2 gate is unverifiable
    and never certified. F3 (Dec-2026, zero-refit) is scored vs real Kalshi
    mid with real asks + exact ceil fees.
  * fs_parlay_legs translated_main_fair (fair==ask, zero-vig) rows are BANNED
    from all ROI/EDGE claims; audited and counted, never used. Main-line
    consensus_main only in F1/F2. ET slate_date via America/New_York for all
    F3 joins (never slice raw UTC timestamps). DNP excluded. Spread<=0.05.
  * Maker diagnostic uses fbq404_work/shadow_sim.parquet via
    maker_fill_simulator.py (raw shadow_quotes.db offloaded). Shadow covers
    <15 ET dates, hence diagnostic only -- no maker EDGE claim possible.

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test
2025-26 (zero gid overlap); F3 zero-refit Dec-2026 real Kalshi asks (full ET
coverage gate audited on quote_time_log). Nov 28-29 excluded.
Inference: game- and ET-date-clustered bootstrap B=2000; BH + Holm across
all formal tests. Promotion (EDGE) requires F3 beating Kalshi mid (BH
q<=0.05) AND positive post-fee real-ask ROI with clustered CI>0, with hist
support; otherwise fail-closed NO EDGE.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-715"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq715_fbq687_c1_nba_live_survival_hazard_foul_trouble_coach_garbage_pull"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
TAIL_PATH = ROOT / "research/matchup_features/cos065_tail_hazard/nba_tail_hazard.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"), str(ROOT / "data/raw/nba_v2/box/*.json")]
PLAYER_FEATURES = ROOT / "data/nba_factors/player_features.pkl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
CAPTURE_DIR = ROOT / "research/live_game/capture"
ET = ZoneInfo("America/New_York")
SEED = 7152026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
rng = np.random.default_rng(SEED)


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0, 1)
    return np.ceil(TAKER_RATE * p * (1 - p) * 100 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0, 1)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = p[order] * (n - np.arange(n))
    adj = np.maximum.accumulate(adj)
    out = np.empty(n)
    out[order] = np.clip(adj, 0, 1)
    return out


def cluster_boot(values, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap CI/p for mean of per-row `values`."""
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters).astype(str)
    codes, uniques = pd.factorize(cl, sort=False)
    k = len(uniques)
    if k < 2 or len(v) == 0:
        return [None, None], None, float(np.nanmean(v)) if len(v) else np.nan
    sums = np.bincount(codes, weights=v, minlength=k)
    cnts = np.bincount(codes, minlength=k).astype(float)
    pt = float(v.sum() / max(len(v), 1))
    r = np.random.default_rng(seed)
    idx = r.integers(0, k, size=(B, k))
    draws = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    p_pos = float((np.sum(draws <= 0) + 1) / (B + 1))
    p_two = float(min(1.0, 2 * min(p_pos, 1 - p_pos + 2 / (B + 1))))
    return ci, p_two, pt


def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


TESTS = []  # formal multiplicity family


def add_test(tid, kind, fold, cell, model, n, delta, ci_gid, ci_date, p_raw, extra=None):
    rec = dict(id=tid, kind=kind, fold=fold, cell=cell, model=model, n=int(n),
               delta=(None if delta is None or not np.isfinite(delta) else float(delta)),
               ci_gid=ci_gid, ci_date=ci_date, p_raw=p_raw, extra=extra or {})
    TESTS.append(rec)
    return rec


def score_test(prefix, fold, cell, model, p_model, p_mkt, y, gid, date):
    """dBrier/dLL (model-market; negative = improvement). Conservative p = max(gid,date)."""
    out = {}
    for metric, fn in (("brier", brier), ("logloss", logloss)):
        d = fn(p_model, y) - fn(p_mkt, y)
        ci_g, p_g, pt = cluster_boot(d, gid)
        ci_d, p_d, _ = cluster_boot(d, date, seed=SEED + 7)
        p_raw = max(p_g or 1.0, p_d or 1.0) if (p_g is not None and p_d is not None) else None
        tid = f"{prefix}|{fold}|{cell}|{model}|{metric}"
        add_test(tid, "score", fold, cell, model, len(y), pt, ci_g, ci_d, p_raw,
                 {"metric": metric})
        out[metric] = dict(delta=pt, ci_gid=ci_g, ci_date=ci_d, p_raw=p_raw)
    return out


def roi_stats(y, ask, gid, date, prefix=None, fold="", cell="", model=""):
    y = np.asarray(y, float); ask = np.asarray(ask, float)
    cost = ask + taker_fee(ask)
    profit = y - cost
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    # cluster bootstrap on ROI (ratio): resample clusters over (profit,cost) sums
    def boot(clusters, seed):
        codes, un = pd.factorize(np.asarray(clusters).astype(str), sort=False)
        k = len(un)
        if k < 2:
            return [None, None], None
        ps = np.bincount(codes, weights=profit, minlength=k)
        cs = np.bincount(codes, weights=cost, minlength=k)
        r = np.random.default_rng(seed)
        idx = r.integers(0, k, size=(B_BOOT, k))
        draws = ps[idx].sum(axis=1) / np.maximum(cs[idx].sum(axis=1), 1e-9)
        ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        p_pos = float((np.sum(draws <= 0) + 1) / (B_BOOT + 1))
        return ci, float(min(1.0, 2 * min(p_pos, 1 - p_pos + 2 / (B_BOOT + 1))))
    ci_g, p_g = boot(gid, SEED + 11)
    ci_d, p_d = boot(date, SEED + 13)
    if prefix:
        p_raw = max(p_g or 1.0, p_d or 1.0) if (p_g is not None and p_d is not None) else None
        add_test(f"{prefix}|{fold}|{cell}|{model}|roi", "roi", fold, cell, model,
                 len(y), roi, ci_g, ci_d, p_raw, {"metric": "roi"})
    return dict(n=int(len(y)), roi=roi, ci_gid=ci_g, ci_date=ci_d,
                mean_ask=float(np.mean(ask)) if len(ask) else None,
                hit_rate=float(np.mean(y)) if len(y) else None,
                mean_fee=float(np.mean(taker_fee(ask))) if len(ask) else None)


# ---------------------------------------------------------------------------
# Logistic residual model: logit(p) = offset + X beta (L2, Newton)
# ---------------------------------------------------------------------------
class ResidualLogit:
    def __init__(self, l2=1.0):
        self.l2 = l2

    def fit(self, X, y, offset):
        X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(offset, float)
        self.med = np.nanmedian(X, axis=0)
        Xf = np.where(np.isfinite(X), X, self.med)
        self.mu = Xf.mean(axis=0); self.sd = Xf.std(axis=0); self.sd[self.sd == 0] = 1.0
        Z = (Xf - self.mu) / self.sd
        beta = np.zeros(Z.shape[1])
        for _ in range(60):
            eta = off + Z @ beta
            p = expit(np.clip(eta, -30, 30))
            W = np.clip(p * (1 - p), 1e-6, None)
            g = Z.T @ (p - y) + self.l2 * beta
            H = (Z * W[:, None]).T @ Z + self.l2 * np.eye(len(beta))
            try:
                step = np.linalg.solve(H, g)
            except np.linalg.LinAlgError:
                break
            beta = beta - step
            if np.max(np.abs(step)) < 1e-8:
                break
        self.beta = beta
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        Xf = np.where(np.isfinite(X), X, self.med)
        Z = (Xf - self.mu) / self.sd
        return np.clip(expit(np.clip(np.asarray(offset, float) + Z @ self.beta, -30, 30)), 1e-4, 1 - 1e-4)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    parts = [p for p in s.split() if p not in ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(parts).strip()


def norm_team(s):
    s = str(s or "").strip().upper()
    mapping = {"GSW": "GS", "NOP": "NO", "PHX": "PHO", "NYK": "NY", "UTH": "UTA",
               "SAS": "SA", "OKC": "OKC", "WAS": "WSH", "BRK": "BKN", "CHO": "CHA"}
    return mapping.get(s, s)


def et_date_from_utc(ts):
    try:
        dt = pd.to_datetime(ts, utc=True, errors="coerce")
        if pd.isna(dt):
            return ""
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return ""


# ===========================================================================
# 1. Live-capture inventory (descriptive, read-only)
# ===========================================================================
def capture_inventory():
    files = sorted(glob.glob(str(CAPTURE_DIR / "2026-12-*.jsonl")))
    n_lines = n_nba = 0
    games = set()
    dates = set()
    for f in files:
        try:
            with open(f) as fh:
                for line in fh:
                    n_lines += 1
                    if '"nba"' in line:
                        n_nba += 1
                        try:
                            o = json.loads(line)
                            if o.get("event_id"):
                                games.add(str(o["event_id"]))
                            d = et_date_from_utc(o.get("fetched_at", ""))
                            if d:
                                dates.add(d)
                        except Exception:
                            pass
        except Exception:
            pass
    return dict(n_files=len(files), n_lines=n_lines, n_lines_nba=n_nba,
                n_nba_games=len(games), n_et_dates=len(dates),
                et_dates=sorted(dates),
                note="live_game/capture is ESPN live-state snapshots (no Kalshi prices); "
                     "used for inventory only, pricing comes from quote_time_log (F3).")


# ===========================================================================
# 2. Historical F1/F2 panel (fs_nba_base consensus_main + tail hazard)
# ===========================================================================
HAZ_FEATS = ["blowout_sens", "blowout_rate_prior", "blowout_proxy", "starter_pf",
             "p_pf36", "p_min_lt24", "pace_game",
             "th_nba_blowout_min_sens", "th_nba_bench_garbage_spike_rate",
             "th_nba_close_min_share", "th_nba_foul_out_rate20",
             "th_nba_low_min_tail_rate20", "th_nba_ix_blowout_x_sens",
             "th_nba_ix_spread_x_bench_garbage", "th_nba_min_mean20"]
CORE_FEATS = ["p_pf36", "p_min_lt24", "pace_game", "blowout_rate_prior", "starter_pf"]  # pct_min24==1-p_min_lt24 dropped (exact collinearity)
TAIL_FEATS = [c for c in HAZ_FEATS if c.startswith("th_")]


def add_creative(df):
    """t2735u creative candidates (deterministic transforms of causal priors)."""
    d = df.copy()
    p_pf = pd.to_numeric(d.get("p_pf36"), errors="coerce")
    p_low = pd.to_numeric(d.get("p_min_lt24"), errors="coerce")
    blow_rate = pd.to_numeric(d.get("blowout_rate_prior"), errors="coerce")
    blow_proxy = pd.to_numeric(d.get("blowout_proxy"), errors="coerce")
    pace = pd.to_numeric(d.get("pace_game"), errors="coerce")
    d["C1_foulx_lowmin"] = p_pf * p_low                       # foul-prone x low-min tail
    d["C2_pull_exposure"] = blow_proxy * blow_rate            # coach pull-margin exposure
    d["C3_pacex_foul"] = (pace - 100.0) * p_pf / 10.0         # pace-foul compound hazard
    for c in ["C1_foulx_lowmin", "C2_pull_exposure", "C3_pacex_foul"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def load_hist():
    want = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "nv_over", "po", "pu", "over", "actual", "min", "min_actual", "home",
            "n_prior", "mean_stat", "sd_stat", "pace_game", "blowout_sens",
            "blowout_rate_prior", "blowout_proxy", "starter_pf", "p_pf36",
            "pct_min24", "p_min_lt24", "b2b", "pf_actual", "margin_actual"]
    cols = [c for c in want if c in pd.read_parquet(BASE_PATH, columns=None).columns] \
        if False else None
    # column-presence check without loading all alt-rung columns
    import pyarrow.parquet as pq
    have_all = set(pq.read_schema(BASE_PATH).names)
    use = [c for c in want if c in have_all]
    b = pd.read_parquet(BASE_PATH, columns=use).copy()
    n_raw = len(b)
    b["season"] = b["season"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]  # date_et already ET slate date in fs base
    b = b[~b["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    n_nov = n_raw - len(b)
    if "min_actual" in b and "min" not in b:
        b["min"] = b["min_actual"]
    b["min"] = pd.to_numeric(b.get("min"), errors="coerce")
    n_pre_dnp = len(b)
    b = b[b["min"].fillna(1) > 0].copy()  # DNP (min==0/absent box) excluded
    b["p_B1"] = pd.to_numeric(b["nv_over"], errors="coerce").clip(1e-4, 1 - 1e-4)
    b["ask"] = pd.to_numeric(b["po"], errors="coerce")  # consensus over ask (real vig)
    b["y"] = pd.to_numeric(b["over"], errors="coerce")
    b["line"] = pd.to_numeric(b["line"], errors="coerce")
    b["actual"] = pd.to_numeric(b["actual"], errors="coerce")
    for c in ["blowout_sens", "blowout_rate_prior", "blowout_proxy", "p_pf36",
              "pct_min24", "p_min_lt24", "pace_game"]:
        if c in b:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    if "starter_pf" not in b:
        b["starter_pf"] = np.nan
    b["starter_pf"] = pd.to_numeric(b["starter_pf"], errors="coerce")
    # esoteric leakage guard: margin_actual / pf_actual are OUTCOMES, never features.
    # join tail hazard on gid+pid
    tail = pd.read_parquet(TAIL_PATH, columns=["gid", "pid"] + [c for c in TAIL_FEATS
                         if c in pq.read_schema(TAIL_PATH).names])
    tail["gid"] = tail["gid"].astype(str); tail["pid"] = tail["pid"].astype(str)
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b = b.merge(tail, on=["gid", "pid"], how="left")
    for c in TAIL_FEATS:
        if c not in b:
            b[c] = np.nan
        else:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b = add_creative(b)
    b["cost"] = b["ask"] + taker_fee(b["ask"].to_numpy(float))
    # audit banned source (counts only; rows never used)
    legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask", "side"])
    m_t = (legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")
    m_c = (legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")
    audit = dict(rows_raw=int(n_raw), excluded_nov28_29=int(n_nov),
                 excluded_dnp=int(n_pre_dnp - len(b)), rows_final=int(len(b)),
                 seasons={str(k): int(v) for k, v in b["season"].value_counts().items()},
                 games=int(b["gid"].nunique()),
                 banned_translated_rows_available=int(m_t.sum()),
                 translated_main_fair_used=0,
                 consensus_rows_available=int(m_c.sum()),
                 consensus_fair_eq_ask_rate=float(
                     (pd.to_numeric(legs.loc[m_c, "fair"], errors="coerce") ==
                      pd.to_numeric(legs.loc[m_c, "ask"], errors="coerce")).mean()) if m_c.any() else None,
                 tail_cover={c: float(b[c].notna().mean()) for c in TAIL_FEATS},
                 leakage_guard="margin_actual/pf_actual/min outcome cols never used as features")
    del legs
    log(f"hist panel rows={len(b):,} seasons={audit['seasons']}")
    return b, audit


def cell_mask(df, cell):
    ask = pd.to_numeric(df.get("ask"), errors="coerce")
    if cell == "ALL":
        return np.ones(len(df), bool)
    if cell == "ALL_35_70":
        return ask.between(0.35, 0.70).fillna(False).to_numpy(bool)
    if cell == "ALL_PTS":
        return (df["stat"].astype(str).str.lower() == "pts").to_numpy(bool)
    if cell == "PTS_35_70":
        return ((df["stat"].astype(str).str.lower() == "pts") & ask.between(0.35, 0.70)).fillna(False).to_numpy(bool)
    if cell == "HI_BLOWOUT_PROXY":
        v = pd.to_numeric(df.get("blowout_proxy"), errors="coerce")
        return (v >= v.median()).fillna(False).to_numpy(bool)
    if cell == "FOUL_HAZ_HI":
        v = pd.to_numeric(df.get("C1_foulx_lowmin"), errors="coerce")
        return (v >= v.quantile(0.75)).fillna(False).to_numpy(bool)
    raise ValueError(cell)


MODELS = {
    "M_HAZ": HAZ_FEATS,
    "M_CORE": CORE_FEATS,
    "M_TAIL_ONLY": TAIL_FEATS,
    "M_C1": ["C1_foulx_lowmin"],
    "M_C2": ["C2_pull_exposure"],
    "M_C3": ["C3_pacex_foul"],
    "M_HAZ_CRE": HAZ_FEATS + ["C1_foulx_lowmin", "C2_pull_exposure", "C3_pacex_foul"],
}
CELLS = ["ALL", "ALL_35_70", "PTS_35_70", "HI_BLOWOUT_PROXY", "FOUL_HAZ_HI"]


def run_hist_folds(hist, pred_frames):
    folds = {}
    for fold, tr_seas, te_seas in (("F1", ["2023-24"], "2024-25"),
                                  ("F2", ["2023-24", "2024-25"], "2025-26")):
        tr = hist[hist["season"].isin(tr_seas)]
        te = hist[hist["season"] == te_seas]
        overlap = int(len(set(tr["gid"]) & set(te["gid"])))
        fout = dict(train=tr_seas, test=te_seas, gid_overlap=overlap, cells={})
        for cell in CELLS:
            mtr = cell_mask(tr, "ALL")  # train on ALL (residual model), score cell subsets
            mte = cell_mask(te, cell)
            trc = tr[mtr]; tec = te[mte]
            if len(trc) < 200 or len(tec) < 50:
                continue
            cell_out = dict(n_test=int(len(tec)), models={})
            for mname, feats in MODELS.items():
                feats = [f for f in feats if f in trc.columns]
                model = ResidualLogit().fit(trc[feats].to_numpy(float), trc["y"].to_numpy(float),
                                            logit(trc["p_B1"].to_numpy(float)))
                p_te = model.predict(tec[feats].to_numpy(float), logit(tec["p_B1"].to_numpy(float)))
                sc = score_test("HIST", fold, cell, mname, p_te, tec["p_B1"].to_numpy(float),
                                tec["y"].to_numpy(float), tec["gid"], tec["date"])
                # taker ROI arm: buy yes where post-fee edge > 0
                sel = (p_te - (tec["ask"].to_numpy(float) + taker_fee(tec["ask"].to_numpy(float)))) > 0
                roi = roi_stats(tec["y"].to_numpy(float)[sel], tec["ask"].to_numpy(float)[sel],
                                tec["gid"].to_numpy()[sel], tec["date"].to_numpy()[sel],
                                prefix="HIST", fold=fold, cell=cell, model=mname) if sel.sum() >= 10 \
                    else dict(n=int(sel.sum()), roi=None, ci_gid=[None, None], ci_date=[None, None])
                cell_out["models"][mname] = dict(score=sc, roi=roi, n_sel=int(sel.sum()),
                                                 n_features=len(feats))
                if cell == "ALL" and mname == "M_HAZ":
                    pf = pd.DataFrame(dict(p_model=p_te, p_market=tec["p_B1"].to_numpy(float),
                                           outcome=tec["y"].to_numpy(float), date=tec["date"].astype(str),
                                           gid=tec["gid"].astype(str), fold=fold, cell="ALL",
                                           model=mname, stat=tec["stat"].astype(str),
                                           ask=tec["ask"].to_numpy(float)))
                    pred_frames.append(pf)
            fout["cells"][cell] = cell_out
            log(f"{fold} {cell} n={len(tec)} done")
        # minutes-hazard mechanism (OOS): predict low-min and minutes level
        mech = {}
        feats = [f for f in CORE_FEATS if f in tr.columns]
        low_tr = (tr["min"] < 24).astype(float).to_numpy()
        glm = ResidualLogit(l2=1.0).fit(tr[feats].to_numpy(float), low_tr,
                                       np.full(len(tr), logit(np.clip(low_tr.mean(), 1e-4, 1 - 1e-4))))
        base_rate = float(low_tr.mean())
        p_low = glm.predict(te[feats].to_numpy(float),
                            np.full(len(te), logit(np.clip(base_rate, 1e-4, 1 - 1e-4))))
        y_low = (te["min"] < 24).astype(float).to_numpy()
        # AUC
        order = np.argsort(p_low); ranks = np.empty(len(p_low)); ranks[order] = np.arange(len(p_low))
        npos = y_low.sum(); nneg = len(y_low) - npos
        auc = float((ranks[y_low == 1].sum() - npos * (npos - 1) / 2) / max(npos * nneg, 1)) if npos and nneg else None
        sc_low = score_test("MECH_MIN", fold, "ALL", "M_CORE", p_low,
                            np.full(len(te), base_rate), y_low, te["gid"], te["date"])
        # ridge for minutes level
        Xtr = np.where(np.isfinite(tr[feats].to_numpy(float)), tr[feats].to_numpy(float), np.nanmedian(tr[feats].to_numpy(float), axis=0))
        med = np.nanmedian(Xtr, axis=0); mu = np.nanmean(Xtr, axis=0); sd = np.nanstd(Xtr, axis=0); sd[sd == 0] = 1
        Ztr = (np.where(np.isfinite(Xtr), Xtr, med) - mu) / sd
        ytr_m = tr["min"].to_numpy(float)
        beta = np.linalg.solve(Ztr.T @ Ztr + 10 * np.eye(Ztr.shape[1]), Ztr.T @ (ytr_m - ytr_m.mean()))
        Xte = te[feats].to_numpy(float)
        Zte = (np.where(np.isfinite(Xte), Xte, med) - mu) / sd
        pred_min = ytr_m.mean() + Zte @ beta
        r2 = float(1 - np.mean((te["min"].to_numpy(float) - pred_min) ** 2) /
                   np.var(te["min"].to_numpy(float))) if np.var(te["min"].to_numpy(float)) > 0 else None
        mech = dict(lowmin_auc=auc, lowmin_score=sc_low, minutes_r2_oos=r2,
                    minutes_coef_std={f: float(b) for f, b in zip(feats, beta)},
                    base_lowmin_rate=base_rate, test_lowmin_rate=float(y_low.mean()))
        fout["mechanism_minutes"] = mech
        folds[fold] = fout
    return folds


# ===========================================================================
# 3. PBP live hazard (2025-26 slim + 2026-27 raw): foul bench + Q4 pull
# ===========================================================================
def _clock_sec(c):
    try:
        m, s = str(c).split(":")[:2]
        return int(m) * 60 + int(float(s))
    except Exception:
        return np.nan


def parse_pbp_games(kind_filter=("slim", "raw")):
    """Per player-game live-hazard aggregates + per-team game pull/bench outcomes."""
    rows = []
    slim = [(p, "slim") for p in sorted(glob.glob(SLIM_GLOB))] if "slim" in kind_filter else []
    raw = [(p, "raw") for p in sorted(glob.glob(RAW_SUM_GLOB))] if "raw" in kind_filter else []
    for path, kind in slim + raw:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            date_et = et_date_from_utc(d.get("date", ""))
            comps = d.get("competitors", []) or []
            tmap = {str(c.get("id")): norm_team(c.get("abbr", "")) for c in comps}
            home_id = next((str(c.get("id")) for c in comps if c.get("homeAway") == "home"), "")
            plays = d.get("plays", []) or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            c0 = (hdr.get("competitions") or [{}])[0]
            date_et = et_date_from_utc(c0.get("date"))
            comps = c0.get("competitors") or []
            tmap = {str(c.get("id")): norm_team((c.get("team") or {}).get("abbreviation", "")) for c in comps}
            home_id = next((str(c.get("id")) for c in comps if c.get("homeAway") == "home"), "")
            plays = d.get("plays", []) or []
        if not gid or not date_et or len(tmap) < 2:
            continue
        season = "2025-26" if date_et < "2026-07-01" else "2026-27"
        # normalize plays to (period, clock_sec, team_id, [ath_ids], home_score, away_score, foul, pts, name)
        norm_plays = []
        for pl in plays:
            if kind == "slim":
                period = int(pl.get("p", 0) or 0)
                csec = _clock_sec(pl.get("c"))
                tm = str(pl.get("tm", ""))
                aths = [str(a) for a in (pl.get("ath") or [])]
                hs, as_ = pl.get("h"), pl.get("a")
                typ = str(pl.get("t", "")); txt = str(pl.get("x", ""))
            else:
                period = int((pl.get("period") or {}).get("number") or 0)
                csec = _clock_sec((pl.get("clock") or {}).get("displayValue"))
                tm = str((pl.get("team") or {}).get("id", ""))
                aths = [str((a.get("athlete") or {}).get("id", "")) for a in (pl.get("participants") or [])]
                hs, as_ = pl.get("homeScore"), pl.get("awayScore")
                typ = str((pl.get("type") or {}).get("text", "")); txt = str(pl.get("text", "") or "")
            if period < 1 or period > 4 or not np.isfinite(csec):
                continue
            elapsed = (period - 1) * 12.0 + (12.0 - csec / 60.0)
            low = (typ + " " + txt).lower()
            is_foul = ("foul" in typ.lower()) and ("turnover" not in typ.lower())
            pts = 0
            if "makes" in low or "made" in low:
                if "free throw" in low:
                    pts = 1
                elif "three" in low:
                    pts = 3
                elif "two" in low or "jump shot" in low or "layup" in low or "dunk" in low or "shot" in low:
                    pts = 2
            norm_plays.append(dict(period=period, elapsed=float(elapsed), csec=float(csec),
                                   tm=tm, aths=[a for a in aths if a], hs=hs, as_=as_,
                                   foul=bool(is_foul), pts=pts))
        if len(norm_plays) < 50:
            continue
        norm_plays.sort(key=lambda r: r["elapsed"])
        # margin checkpoints
        def margin_at(period, max_csec=None):
            cand = [p for p in norm_plays if p["period"] == period and (max_csec is None or p["csec"] <= max_csec)]
            if not cand:
                cand = [p for p in norm_plays if p["period"] < period] or norm_plays[:1]
            p = cand[-1]
            try:
                return float(p["hs"]) - float(p["as_"])
            except Exception:
                return np.nan
        margin_half = margin_at(2)
        margin_q4_6 = margin_at(4, max_csec=360)
        pace_h1 = float(sum(1 for p in norm_plays if p["period"] <= 2)) / 24.0 * 60.0  # plays per 60 game-min pace idx
        # per player aggregates
        agg = {}
        foul_events = {}
        involvements = {}
        for p in norm_plays:
            for ath in p["aths"]:
                a = agg.setdefault(ath, dict(gid=gid, date=date_et, season=season, pid=ath,
                                             tm=p["tm"], team=tmap.get(p["tm"], ""),
                                             h1_plays=0, h1_pts=0, h1_fouls=0, tot_plays=0,
                                             first_el=1e9, last_el=-1.0, q4_plays_after6=0,
                                             foul_times=[]))
                a["tot_plays"] += 1
                a["first_el"] = min(a["first_el"], p["elapsed"]); a["last_el"] = max(a["last_el"], p["elapsed"])
                involvements.setdefault(ath, []).append(p["elapsed"])
                if p["period"] <= 2:
                    a["h1_plays"] += 1
                    if p["pts"] and p["tm"] == a["tm"] and p["aths"] and p["aths"][0] == ath:
                        a["h1_pts"] += int(p["pts"])
                if p["period"] == 4 and p["csec"] <= 360:
                    a["q4_plays_after6"] += 1
                if p["foul"] and p["aths"] and p["aths"][0] == ath:
                    a["foul_times"].append((p["period"], p["elapsed"]))
                    if p["period"] <= 2:
                        a["h1_fouls"] += 1
        for ath, a in agg.items():
            if not a["team"]:
                continue
            team_is_home = (str(a["tm"]) == str(home_id))
            sign = 1.0 if team_is_home else -1.0
            # bench gap after the foul event that took player to >=2 fouls in H1
            bench_gap = np.nan
            foul_h1 = sorted([e for (per, e) in a["foul_times"] if per <= 2])
            if len(foul_h1) >= 2:
                t2 = foul_h1[1]
                nxt = [t for t in involvements.get(ath, []) if t > t2 + 1e-9]
                bench_gap = float(min(nxt) - t2) if nxt else float(24.0 - t2)
                bench_gap = min(bench_gap, 24.0)
            rows.append(dict(gid=a["gid"], date=a["date"], season=a["season"], pid=a["pid"],
                             team=a["team"], h1_plays=a["h1_plays"], h1_pts=a["h1_pts"],
                             h1_fouls=a["h1_fouls"], tot_plays=a["tot_plays"],
                             foul_trouble=int(a["h1_fouls"] >= 2),
                             bench_gap_h1=bench_gap,
                             last_elapsed=a["last_el"] if a["last_el"] >= 0 else np.nan,
                             margin_half_team=sign * margin_half if np.isfinite(margin_half) else np.nan,
                             margin_q4_6_team=sign * margin_q4_6 if np.isfinite(margin_q4_6) else np.nan,
                             q4_plays_after6=a["q4_plays_after6"], pace_h1=pace_h1,
                             poss_proxy=len(norm_plays)))
    df = pd.DataFrame(rows)
    if not len(df):
        return df, pd.DataFrame()
    # team-game pull outcome: starter-ish (h1_plays>=6) with 0 Q4 plays after 6:00 when winning by >=M
    df["pulled_q4"] = np.where((df["h1_plays"] >= 6) & (df["q4_plays_after6"] == 0), 1, 0)
    return df, df


def add_team_pbp_priors(pbp):
    """Expanding causal team priors from strictly prior games (by ET date)."""
    if not len(pbp):
        return pbp
    out = pbp.copy()
    out = out.sort_values(["date", "gid", "team", "pid"]).reset_index(drop=True)
    # team-game level outcome table
    tg = out.groupby(["team", "date", "gid"], as_index=False).agg(
        strong_margin=("margin_q4_6_team", "max"),
        pull_rate_game=("pulled_q4", "mean"),
        bench_mean_game=("bench_gap_h1", "mean"),
        foul_trouble_game=("foul_trouble", "mean"))
    tg["pull20_game"] = np.where(tg["strong_margin"] >= 20, tg["pull_rate_game"], np.nan)
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = tg.groupby("team", sort=False)
    tg["team_pull20_prior"] = g["pull20_game"].transform(lambda s: s.shift(1).expanding(min_periods=3).mean())
    tg["team_benchgap_prior"] = g["bench_mean_game"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["team_foultr_prior"] = g["foul_trouble_game"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    keep = tg[["gid", "team", "team_pull20_prior", "team_benchgap_prior", "team_foultr_prior"]]
    out = out.merge(keep, on=["gid", "team"], how="left")
    return out, tg


def run_pbp_aux(hist, pbp):
    """Chronological halftime aux on 2025-26: train Dec-Feb, test Mar-Apr (gid disjoint)."""
    out = dict(n_pbp_rows=int(len(pbp)) if pbp is not None else 0)
    if pbp is None or len(pbp) == 0:
        out["note"] = "no PBP parsed"
        return out, pd.DataFrame()
    pbp25 = pbp[(pbp["season"] == "2025-26") & (pbp["date"] >= "2025-10-20")].copy()
    h = hist[(hist["season"] == "2025-26") & (hist["stat"].astype(str).str.lower() == "pts")].copy()
    j = h.merge(pbp25, on=["gid", "pid"], how="inner", suffixes=("", "_pbp"))
    if "team_pbp" in j:
        pass
    out.update(dict(n_joined=int(len(j)), n_games=int(j["gid"].nunique()) if len(j) else 0,
                    date_range=[str(j["date"].min()), str(j["date"].max())] if len(j) else []))
    if len(j) < 300:
        out["note"] = "insufficient joined PBP rows"
        return out, pd.DataFrame()
    cut = "2026-02-15"
    tr = j[j["date"] < cut].copy(); te = j[j["date"] >= cut].copy()
    overlap = int(len(set(tr["gid"]) & set(te["gid"])))
    out.update(dict(cut=cut, n_train=int(len(tr)), n_test=int(len(te)), gid_overlap=overlap))
    if len(tr) < 100 or len(te) < 50:
        return out, pd.DataFrame()
    # mechanism descriptives (test split, outcome-side)
    mech = {}
    if len(te):
        ft = te[te["foul_trouble"] == 1]; nf = te[te["foul_trouble"] == 0]
        mech["foul_trouble_test"] = dict(
            n_ft=int(len(ft)), n_no=int(len(nf)),
            bench_gap_mean_ft=float(ft["bench_gap_h1"].mean()) if len(ft) and ft["bench_gap_h1"].notna().any() else None,
            min_mean_ft=float(ft["min"].mean()) if len(ft) else None,
            min_mean_no=float(nf["min"].mean()) if len(nf) else None,
            over_rate_ft=float(ft["y"].mean()) if len(ft) else None,
            over_rate_no=float(nf["y"].mean()) if len(nf) else None)
        big = te[te["margin_q4_6_team"] >= 20]; small = te[te["margin_q4_6_team"].abs() < 10]
        mech["garbage_pull_test"] = dict(
            n_big=int(len(big)), n_small=int(len(small)),
            pulled_rate_big=float(big["pulled_q4"].mean()) if len(big) else None,
            pulled_rate_small=float(small["pulled_q4"].mean()) if len(small) else None,
            last_elapsed_big=float(big["last_elapsed"].mean()) if len(big) else None,
            last_elapsed_small=float(small["last_elapsed"].mean()) if len(small) else None)
    out["mechanism"] = mech
    haz_feats = ["h1_fouls", "foul_trouble", "bench_gap_h1", "margin_half_team",
                 "pace_h1", "team_pull20_prior", "team_benchgap_prior", "team_foultr_prior"]
    full_feats = haz_feats + ["h1_pts", "h1_plays"]
    res = {}
    for mname, feats in (("M_LIVE_HAZ", haz_feats), ("M_LIVE_FULL", full_feats)):
        feats = [f for f in feats if f in tr.columns]
        model = ResidualLogit().fit(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                                    logit(tr["p_B1"].to_numpy(float)))
        p_te = model.predict(te[feats].to_numpy(float), logit(te["p_B1"].to_numpy(float)))
        sc = score_test("PBP_AUX", "PBP25", "PTS_HALFTIME", mname, p_te,
                        te["p_B1"].to_numpy(float), te["y"].to_numpy(float),
                        te["gid"].astype(str), te["date"].astype(str))
        sel = (p_te - (te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float)))) > 0
        roi = roi_stats(te["y"].to_numpy(float)[sel], te["ask"].to_numpy(float)[sel],
                        te["gid"].to_numpy()[sel], te["date"].to_numpy()[sel],
                        prefix="PBP_AUX", fold="PBP25", cell="PTS_HALFTIME", model=mname) \
            if sel.sum() >= 10 else dict(n=int(sel.sum()), roi=None, ci_gid=[None, None], ci_date=[None, None])
        res[mname] = dict(score=sc, roi=roi, n_sel=int(sel.sum()), n_features=len(feats),
                          feats=feats, beta_std={f: float(b) for f, b in zip(feats, model.beta)})
    out["models"] = res
    out["note"] = ("Supplementary only: market baseline here is pregame consensus, while "
                   "features are known at halftime; beating it is NOT a tradeable pregame "
                   "edge and is never used for EDGE certification.")
    pf = pd.DataFrame()
    return out, pf


# ===========================================================================
# 4. Box priors for F3 (2026-27 box + hist pickle), core-feature mapping
# ===========================================================================
def _num(v, default=np.nan):
    try:
        return float(str(v).replace(",", ""))
    except Exception:
        return default


def parse_boxes_2026():
    rows = []
    seen = set()
    games = []
    for pat in BOX_GLOBS:
        for p in sorted(glob.glob(pat)):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            gid = str(d.get("id", ""))
            if not gid or gid in seen:
                continue
            seen.add(gid)
            date_et = et_date_from_utc(d.get("date", ""))
            tlist = []
            for t in d.get("players", []) or []:
                ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
                if ab and ab not in tlist:
                    tlist.append(ab)
            if len(tlist) < 2:
                continue
            opp_map = {tlist[0]: tlist[1], tlist[1]: tlist[0]}
            games.append(dict(gid=gid, date_et=date_et, home=tlist[0], away=tlist[1]))
            for t in d.get("players", []) or []:
                ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
                if not ab:
                    continue
                st = (t.get("statistics") or [{}])[0]
                names = [str(x).upper() for x in (st.get("names") or [])]
                idx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}

                    def gv(key, vals=a.get("stats", []) or [], idx=idx):
                        i = idx.get(key)
                        return vals[i] if i is not None and i < len(vals) else None
                    mn = _num(gv("MIN"), 0.0) or 0.0
                    played = int(not a.get("didNotPlay", False) and mn > 0)
                    rows.append(dict(gid=gid, date_et=date_et, season="2026-27", team=ab,
                                     opp=opp_map.get(ab, ""), pid=str(ath.get("id", "") or ""),
                                     name=str(ath.get("displayName", "") or ""),
                                     nn=norm_name(ath.get("displayName", "")),
                                     starter=int(bool(a.get("starter", False))),
                                     min=float(mn) if played else 0.0,
                                     pts=_num(gv("PTS"), 0.0) if played else 0.0,
                                     pf=_num(gv("PF"), 0.0) if played else 0.0,
                                     fta=_num(gv("FT")), played=played))
                    # fix fta parse (FT is made-attempts string)
                    try:
                        ft = str(gv("FT") or "")
                        rows[-1]["fta"] = float(ft.split("-")[1]) if "-" in ft else _num(ft, 0.0)
                    except Exception:
                        rows[-1]["fta"] = 0.0
    box = pd.DataFrame(rows)
    games = pd.DataFrame(games)
    return box, games


def hist_box_prior():
    try:
        pf = pd.read_pickle(PLAYER_FEATURES)
    except Exception as e:
        log("hist box pickle unavailable:", e)
        return pd.DataFrame()
    need = ["gid", "pid", "date", "season", "team", "opp", "starter", "dnp", "min", "pts", "pf", "player"]
    pf = pf[[c for c in need if c in pf.columns]].copy()
    if "pf" not in pf:
        pf["pf"] = np.nan
    pf["season_n"] = pd.to_numeric(pf["season"], errors="coerce")
    pf = pf[pf["season_n"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season"] = pf["season_n"].map(smap)
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team); pf["opp"] = pf["opp"].map(norm_team)
    pf["played"] = ((pd.to_numeric(pf.get("dnp"), errors="coerce").fillna(0) == 0) &
                    (pd.to_numeric(pf["min"], errors="coerce").fillna(0) > 0)).astype(int)
    for c in ["min", "pts", "pf"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["nn"] = (pf["player"].astype(str).map(norm_name) if "player" in pf
                else pd.Series("", index=pf.index))
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0).astype(int)
    return pf[["gid", "pid", "date_et", "season", "team", "opp", "starter", "min", "pts", "pf", "played", "nn"]].copy()


def compute_priors(box_all):
    """Causal player prior-15 features needed for F3 core mapping. Returns lookup df."""
    b = box_all[box_all["played"] == 1].copy()
    for c in ["min", "pts", "pf"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["pf36_g"] = 36.0 * b["pf"] / b["min"].where(b["min"] > 0)
    b["lowmin_g"] = (b["min"] < 24).astype(float)
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = b.groupby("pid", sort=False)
    b["p_pf36_15"] = g["pf36_g"].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    b["p_min_lt24_15"] = g["lowmin_g"].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    b["pct_min24_15"] = 1.0 - b["p_min_lt24_15"]
    b["starter_rate15"] = g["starter"].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    b["pts_mean15"] = g["pts"].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    return b


def team_pace_prior(box_all):
    """Team prior-15 pace proxy (player poss proxy per game) + blowout-rate prior."""
    b = box_all.copy()
    # game-team totals
    tg = b.groupby(["gid", "date_et", "team", "season"], as_index=False).agg(
        pts_team=("pts", "sum"), min_sum=("min", "sum"))
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    # margin per game
    piv = tg.pivot_table(index=["gid", "date_et", "season"], columns="team", values="pts_team", aggfunc="sum")
    margins = []
    for (gid, dt, seas), row in piv.iterrows():
        vals = row.dropna()
        if len(vals) == 2:
            t0, t1 = vals.index[0], vals.index[1]
            margins.append(dict(gid=gid, date_et=dt, season=seas, team=t0, margin=float(vals.iloc[0] - vals.iloc[1]),
                                abs_margin=float(abs(vals.iloc[0] - vals.iloc[1]))))
            margins.append(dict(gid=gid, date_et=dt, season=seas, team=t1, margin=float(vals.iloc[1] - vals.iloc[0]),
                                abs_margin=float(abs(vals.iloc[0] - vals.iloc[1]))))
    mg = pd.DataFrame(margins)
    if not len(mg):
        return tg, mg
    mg = mg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    mg["blowout_g"] = (mg["abs_margin"] >= 20).astype(float)
    gg = mg.groupby("team", sort=False)
    mg["team_blowout_prior20"] = gg["blowout_g"].transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
    return tg, mg


# ===========================================================================
# 5. F3 Dec-2026 zero-refit (real Kalshi KXNBAPTS, main line, ET dates)
# ===========================================================================
def load_results():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    if not RESULTS_PATH.exists():
        return res, counts
    with open(RESULTS_PATH) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", "")); rr = str(o.get("result", "")).lower()
            if str(o.get("status", "")) == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    counts["finalized_binary"] = counts["yes"] + counts["no"]
    return res, counts


def run_f3(hist, pbp_priors_by_key, box26, box_games, prior_lookup, team_blow):
    out = {}
    res_map, res_counts = load_results()
    con = duckdb.connect()
    cov_rows = con.execute(
        f"""SELECT count(*) rows_n, count(distinct ticker) tickers,
            count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
            min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)),
            max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND pregame""").fetchone()
    out["quote_coverage"] = dict(rows=int(cov_rows[0]), distinct_tickers=int(cov_rows[1]),
                                 et_dates=int(cov_rows[2]), date_min=str(cov_rows[3]),
                                 date_max=str(cov_rows[4]))
    out["results_counts"] = res_counts
    gate = bool(out["quote_coverage"]["et_dates"] >= 15 and out["quote_coverage"]["distinct_tickers"] >= 23000)
    out["coverage_gate"] = gate
    out["coverage_gate_note"] = ("gate = >=15 ET slate dates AND >=23k distinct NBA tickers in "
                                 "quote_time_log (full Dec-2026 F3); paired featured subset is smaller")
    if not res_map:
        out["note"] = "no results"
        con.close()
        return out, pd.DataFrame()
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": [float(v) for v in res_map.values()]})
    con.close()
    con = duckdb.connect()
    con.register("res", rd)
    q = f"""
        WITH qq AS (
            SELECT ticker, side, series, line, player, team, game_id, snapshot_ts_utc,
                   game_start_utc, minutes_to_tip, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAPTS' AND side='yes' AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1 AND (ask-bid) >= 0 AND (ask-bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400 AND game_start_utc IS NOT NULL
        )
        SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_id, q.game_start_utc,
               q.minutes_to_tip, q.bid AS yes_bid, q.ask AS yes_ask, r.y_yes
        FROM qq q JOIN res r ON r.ticker = q.ticker WHERE q.rn = 1
    """
    entry = con.execute(q).df()
    con.close()
    if not len(entry):
        out["note"] = "no F3 entry rows"
        return out, pd.DataFrame()
    # ET slate_date from game_start_utc converted to America/New_York (never UTC slice)
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce") \
        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["nn"] = entry["player"].map(norm_name)
    entry["mid"] = (entry["yes_bid"] + entry["yes_ask"]) / 2.0
    entry["p_market"] = entry["mid"].clip(1e-4, 1 - 1e-4)
    out["entry_rows"] = int(len(entry))
    # match box26 by gid + nn (fallback date+nn+team)
    bmap = {}; bmap2 = {}
    if len(box26):
        for r in box26.itertuples(index=False):
            bmap.setdefault((str(r.gid), r.nn), r)
            bmap2.setdefault((str(r.date_et), r.nn, norm_team(r.team)), r)
    prow = {}
    if len(prior_lookup):
        for r in prior_lookup.itertuples(index=False):
            prow[(str(r.gid), str(r.pid))] = r
            prow[(str(r.date_et), r.nn)] = r
    rows = []
    n_un = n_dnp = 0
    for r in entry.itertuples(index=False):
        br = bmap.get((str(r.game_id), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, norm_team(r.team)))
        if br is None:
            n_un += 1
            continue
        if int(getattr(br, "played", 0)) != 1:
            n_dnp += 1
            continue
        pr = prow.get((str(br.gid), str(br.pid))) or prow.get((str(br.date_et), br.nn))
        team_n = norm_team(br.team); opp_n = norm_team(br.opp)
        blow_prior = np.nan
        if team_blow is not None and len(team_blow):
            hit = team_blow[(team_blow["gid"] == str(br.gid)) & (team_blow["team"] == team_n)]
            if len(hit):
                blow_prior = float(hit["team_blowout_prior20"].iloc[0])
        pbp_pr = pbp_priors_by_key.get((str(br.gid), team_n), (np.nan, np.nan, np.nan))
        rows.append(dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), ticker=str(r.ticker),
            line=float(r.line), player=str(r.player), nn=r.nn, team=team_n, opp=opp_n,
            y=float(r.y_yes), ask=float(r.yes_ask), bid=float(r.yes_bid), p_market=float(r.p_market),
            mid=float(r.mid), starter=float(getattr(br, "starter", 0) or 0),
            p_pf36=float(getattr(pr, "p_pf36_15", np.nan)) if pr is not None else np.nan,
            p_min_lt24=float(getattr(pr, "p_min_lt24_15", np.nan)) if pr is not None else np.nan,
            pct_min24=float(getattr(pr, "pct_min24_15", np.nan)) if pr is not None else np.nan,
            blowout_rate_prior=blow_prior,
            pace_game=np.nan,  # filled below if team pace available else median
            team_pull20_prior=float(pbp_pr[0]), team_benchgap_prior=float(pbp_pr[1]),
            team_foultr_prior=float(pbp_pr[2]),
            box_min=float(getattr(br, "min", 0.0))))
    f3 = pd.DataFrame(rows)
    out.update(dict(unmatched_box=int(n_un), dnp_excluded=int(n_dnp), matched_rows=int(len(f3))))
    if not len(f3):
        return out, f3
    # main line per (date,gid,pid): closest mid to 0.5
    f3["d50"] = (f3["mid"] - 0.5).abs()
    main = (f3.sort_values(["date", "gid", "pid", "d50", "line"])
            .groupby(["date", "gid", "pid"], sort=False).head(1)[["date", "gid", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "gid", "pid"], how="left")
    f3 = f3[f3["line"] == f3["main_line"]].copy()
    f3["starter_pf"] = f3["starter"]
    # pace fill: median of hist pace (documented neutral fill; pace prior not in box parse)
    f3["pace_game"] = float(np.nanmedian(pd.to_numeric(hist["pace_game"], errors="coerce")))
    f3 = add_creative(f3)
    et_mismatch = 0
    if len(box_games):
        bdate = box_games.drop_duplicates("gid").set_index("gid")["date_et"].to_dict()
        bx = f3["gid"].map(bdate)
        et_mismatch = int((bx.notna() & (bx.astype(str) != f3["date"].astype(str))).sum())
    out.update(dict(main_rows=int(len(f3)), featured_dates=int(f3["date"].nunique()),
                    featured_games=int(f3["gid"].nunique()),
                    et_mismatch_quote_vs_box=et_mismatch,
                    cover={c: float(f3[c].notna().mean()) for c in
                           ["p_pf36", "p_min_lt24", "blowout_rate_prior", "team_pull20_prior"] if c in f3},
                    date_range=[str(f3["date"].min()), str(f3["date"].max())]))
    # zero-refit models trained on ALL hist (through 2025-26, strictly before Dec-2026)
    res = {}
    for mname, feats in (("M_CORE", CORE_FEATS), ("M_HAZ_COREMAP", CORE_FEATS + ["C1_foulx_lowmin", "C2_pull_exposure"])):
        feats = [f for f in feats if f in hist.columns and f in f3.columns]
        tr = hist[hist["stat"].astype(str).str.lower() == "pts"].copy()
        model = ResidualLogit().fit(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                                    logit(tr["p_B1"].to_numpy(float)))
        p_te = model.predict(f3[feats].to_numpy(float), logit(f3["p_market"].to_numpy(float)))
        f3[f"p_{mname}"] = p_te
        sc = score_test("F3", "F3", "PTS_MAIN", mname, p_te, f3["p_market"].to_numpy(float),
                        f3["y"].to_numpy(float), f3["gid"].astype(str), f3["date"].astype(str))
        sel = (p_te - (f3["ask"].to_numpy(float) + taker_fee(f3["ask"].to_numpy(float)))) > 0
        roi = roi_stats(f3["y"].to_numpy(float)[sel], f3["ask"].to_numpy(float)[sel],
                        f3["gid"].to_numpy()[sel], f3["date"].to_numpy()[sel],
                        prefix="F3", fold="F3", cell="PTS_MAIN", model=mname) \
            if sel.sum() >= 10 else dict(n=int(sel.sum()), roi=None, ci_gid=[None, None], ci_date=[None, None])
        res[mname] = dict(score=sc, roi=roi, n_sel=int(sel.sum()), feats=feats,
                          beta_std={f: float(b) for f, b in zip(feats, model.beta)})
    out["models"] = res
    out["zero_refit"] = "trained on hist seasons through 2025-26 only; offset = Kalshi mid at F3"
    return out, f3


# ===========================================================================
# 6. Maker diagnostic (shadow_sim.parquet, <15 ET dates -> diagnostic only)
# ===========================================================================
def maker_diag():
    out = {}
    try:
        if not SHADOW_SIM.exists() or not MAKER_SIM.exists():
            return dict(note="shadow_sim or simulator missing")
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sh = mod.standardize_shadow_cache(str(SHADOW_SIM))
        out["rows"] = int(len(sh))
        out["et_dates"] = int(sh["slate_date"].nunique())
        out["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        nb = sh[sh["series"].astype(str).str.startswith("KXNBA")].copy()
        out["nba_rows"] = int(len(nb))
        out["nba_series"] = {str(k): int(v) for k, v in nb["series"].value_counts().items()}
        adverse = {}
        for lab, sub in (("ALL", sh), ("NBA", nb)):
            if len(sub) < 50:
                continue
            fill = sub["ask_crosses_bid_pretip"].to_numpy(float) if "ask_crosses_bid_pretip" in sub else \
                (sub["future_min_ask"].to_numpy(float) <= sub["bid"].to_numpy(float)).astype(float)
            y = sub["hit"].to_numpy(float)
            adverse[lab] = dict(
                n=int(len(sub)), fill_rate=float(fill.mean()),
                E_y_fill=float(y[fill == 1].mean()) if (fill == 1).any() else None,
                E_y_all=float(y.mean()),
                adverse_pp=(float(y[fill == 1].mean() - y.mean()) if (fill == 1).any() else None))
            try:
                cs = mod.cell_stats(sub, "L_bid", "fill_bid", B=1000, seed=SEED)
                adverse[lab]["cell_stats_L_bid"] = cs if isinstance(cs, (dict, list)) else str(cs)[:500]
            except Exception as e:
                adverse[lab]["cell_stats_error"] = str(e)[:300]
        out["adverse_selection"] = adverse
        out["note"] = ("Maker diagnostic only: shadow_sim covers <15 ET dates; no maker ROI "
                       "EDGE claim is made from it (CoS-064 guardrail 3 requires >=15 dates).")
        out["maker_edge_certifiable"] = False
        return out
    except Exception as e:
        return dict(error=str(e)[:500])


# ===========================================================================
# Main
# ===========================================================================
def main():
    log("FBQ-715 start")
    inv = capture_inventory()
    log("capture inventory", inv["n_nba_games"], "NBA games,", inv["n_et_dates"], "ET dates")
    hist, audit = load_hist()
    pred_frames = []
    folds = run_hist_folds(hist, pred_frames)
    log("parsing PBP (slim 2025-26 + raw 2026-27) ...")
    pbp_raw, _ = parse_pbp_games()
    pbp = pbp_raw
    tg_pbp = pd.DataFrame()
    pbp_prior_map = {}
    if len(pbp):
        pbp, tg_pbp = add_team_pbp_priors(pbp)
        for r in pbp.itertuples(index=False):
            pbp_prior_map[(str(r.gid), str(r.team))] = (
                float(getattr(r, "team_pull20_prior", np.nan)),
                float(getattr(r, "team_benchgap_prior", np.nan)),
                float(getattr(r, "team_foultr_prior", np.nan)))
    log(f"PBP rows={len(pbp)} games={pbp['gid'].nunique() if len(pbp) else 0}")
    pbp_aux, _ = run_pbp_aux(hist, pbp)
    log("parsing 2026-27 boxes ...")
    box26, box_games = parse_boxes_2026()
    hist_box = hist_box_prior()
    box_all = pd.concat([hist_box, box26], ignore_index=True) if len(box26) and len(hist_box) else \
        (box26 if len(box26) else hist_box)
    prior_lookup = compute_priors(box_all) if len(box_all) else pd.DataFrame()
    _, team_blow = team_pace_prior(box_all) if len(box_all) else (None, pd.DataFrame())
    if team_blow is not None and len(team_blow):
        team_blow["team"] = team_blow["team"].map(norm_team)
    log("running F3 zero-refit ...")
    f3_out, f3 = run_f3(hist, pbp_prior_map, box26, box_games, prior_lookup, team_blow)
    log("maker diagnostic ...")
    maker = maker_diag()
    # multiplicity
    pvals = [t["p_raw"] for t in TESTS if t["p_raw"] is not None and np.isfinite(t["p_raw"])]
    ids = [t["id"] for t in TESTS if t["p_raw"] is not None and np.isfinite(t["p_raw"])]
    q_bh = bh_adjust(pvals); q_holm = holm_adjust(pvals)
    for t, q, h in zip([t for t in TESTS if t["p_raw"] is not None and np.isfinite(t["p_raw"])], q_bh, q_holm):
        t["q_bh"] = float(q); t["q_holm"] = float(h)
    def q_of(tid):
        for t in TESTS:
            if t["id"] == tid and "q_bh" in t:
                return t["q_bh"]
        return None
    # verdict (fail-closed)
    f3_models = f3_out.get("models", {}) if isinstance(f3_out, dict) else {}
    f3_pass_score = False; f3_pass_roi = False
    for mname, mo in f3_models.items():
        for metric in ("brier", "logloss"):
            dd = mo["score"][metric]
            tid = f"F3|F3|PTS_MAIN|{mname}|{metric}"
            q = q_of(tid)
            ci = dd.get("ci_date") or dd.get("ci_gid") or [None, None]
            if q is not None and q <= 0.05 and dd["delta"] < 0 and ci[0] is not None and ci[1] < 0:
                f3_pass_score = True
        roi = mo["roi"]
        tid = f"F3|F3|PTS_MAIN|{mname}|roi"
        q = q_of(tid)
        if roi.get("roi") is not None and roi["roi"] > 0 and q is not None and q <= 0.05:
            cig = roi.get("ci_gid") or [None, None]; cid = roi.get("ci_date") or [None, None]
            if cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0:
                f3_pass_roi = True
    hist_pass = False
    for fold in ("F1", "F2"):
        for cell, co in folds.get(fold, {}).get("cells", {}).items():
            for mname, mo in co.get("models", {}).items():
                if mname not in ("M_HAZ", "M_CORE"):
                    continue
                for metric in ("brier", "logloss"):
                    dd = mo["score"][metric]
                    q = q_of(f"HIST|{fold}|{cell}|{mname}|{metric}")
                    ci = dd.get("ci_date") or [None, None]
                    if q is not None and q <= 0.05 and dd["delta"] < 0 and ci[1] is not None and ci[1] < 0:
                        hist_pass = True
    cov_gate = bool(f3_out.get("coverage_gate", False))
    edge = bool(cov_gate and f3_pass_score and f3_pass_roi)
    deployable = bool(edge and hist_pass)
    if edge:
        verdict = "EDGE" if hist_pass else "DEPLOYABLE FIX" if False else "EDGE"
        # DEPLOYABLE FIX reserved: edge + hist support + maker certifiable (never here, <15d)
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    result = dict(
        study=STUDY, hypothesis="live survival/hazard (foul bench + coach garbage pull + pace)",
        created_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=bool(edge), DEPLOYABLE_FIX=False,
        gates=dict(coverage_gate=cov_gate, f3_pass_score=bool(f3_pass_score),
                   f3_pass_roi=bool(f3_pass_roi), hist_support_pass=bool(hist_pass),
                   maker_edge_certifiable=False,
                   note="EDGE requires F3 coverage>=15 ET dates AND beating Kalshi mid (BH q<=0.05, "
                        "cluster CI<0) AND post-fee real-ask ROI CI>0 (BH q<=0.05); fail-closed NO EDGE otherwise."),
        capture_inventory=inv,
        hist_audit=audit,
        folds=folds,
        pbp_meta=dict(rows=int(len(pbp)), games=int(pbp["gid"].nunique()) if len(pbp) else 0,
                      seasons={str(k): int(v) for k, v in pbp["season"].value_counts().items()} if len(pbp) else {}),
        pbp_aux=pbp_aux,
        f3=f3_out,
        maker_shadow=maker,
        multiplicity=dict(n_tests=len(TESTS), n_with_p=len(pvals)),
        tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0,
            banned_rows_available=audit.get("banned_translated_rows_available"),
            et_slate_date="America/New_York conversion from game_start_utc; no UTC slicing on box dates",
            fees="exact Kalshi ceil taker fee ceil(7*p*(1-p))/100; spread<=0.05; DNP excluded; Nov28-29 excluded",
            maker="shadow_sim.parquet via maker_fill_simulator.py; <15 ET dates -> diagnostic only",
            sqlite="not opened (odds_hist not needed); no *.db touched"),
        runtime_sec=round(time.time() - T0, 1),
    )
    # preds CSV: hist ALL (M_HAZ + creative models as run) + F3 main rows
    frames = list(pred_frames)
    if len(f3):
        keep = [c for c in ["p_M_CORE", "p_HAZ_COREMAP"] if c in f3.columns]
        for mname, col in (("M_CORE", "p_M_CORE"),):
            if col in f3:
                frames.append(pd.DataFrame(dict(
                    p_model=f3[col].to_numpy(float), p_market=f3["p_market"].to_numpy(float),
                    outcome=f3["y"].to_numpy(float), date=f3["date"].astype(str),
                    gid=f3["gid"].astype(str), fold="F3", cell="PTS_MAIN", model=mname,
                    stat="pts", ask=f3["ask"].to_numpy(float))))
    preds = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["p_model", "p_market", "outcome", "date", "gid", "fold", "cell", "model", "stat", "ask"])
    preds.to_csv(OUT_PREDS, index=False)
    result["preds_rows"] = int(len(preds))
    # drop heavy folds? keep (json ~ few MB)
    OUT_JSON.write_text(json.dumps(result, indent=1, default=str)[:50_000_000])
    log(f"preds rows={len(preds)} tests={len(TESTS)} verdict={verdict}")
    # ---- markdown ----
    def fmt(x, nd=5):
        return "n/a" if x is None else f"{float(x):.{nd}f}"
    def ci_s(ci):
        if not ci or ci[0] is None:
            return "[n/a]"
        return f"[{ci[0]:.5f},{ci[1]:.5f}]"
    def test_row(t):
        return (f"| {t['id']} | {t['n']} | {fmt(t['delta'])} | {ci_s(t['ci_gid'])} | "
                f"{ci_s(t['ci_date'])} | {fmt(t.get('q_bh'),4) if 'q_bh' in t else fmt(t['p_raw'],4)} |")
    A = []
    A.append(f"# FBQ-715 — NBA Live Survival/Hazard: Foul-Trouble Benchings & Coach Garbage-Time Pull Margins")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False). Research only; no live wiring, bets, or APIs.")
    A.append("")
    A.append("## 1. Hypothesis & mechanism")
    A.append("- Remaining-minutes/scoring hazard: starters are pulled in Q4 when the team leads by >=M (garbage time), "
             "and benched in Q1/Q2 after 2-3 fouls for coach/team-specific durations. A causal hazard model for "
             "remaining minutes x scoring rate should beat the market where the market prices these hazards flat.")
    A.append("- Strongest counterargument (tested head-on): the market (consensus/Kalshi mid) already impounds "
             "blowout/foul information, so hazard features add nothing OOS; and halftime-live features cannot be "
             "traded pregame. Cells HI_BLOWOUT_PROXY / FOUL_HAZ_HI and the minutes-mechanism AUC/R2 test this directly.")
    A.append("")
    A.append("## 2. Data, folds & CoS-064 guardrails")
    A.append(f"- Capture inventory: {inv['n_files']} files, NBA games={inv['n_nba_games']}, ET dates={inv['n_et_dates']} "
             f"({inv['et_dates'][0] if inv['et_dates'] else '-'}..{inv['et_dates'][-1] if inv['et_dates'] else '-'}); ESPN states only, no prices.")
    A.append(f"- Hist F1/F2: rows={audit['rows_final']:,}, seasons={audit['seasons']}, games={audit['games']}; "
             f"Nov28-29 excl={audit['excluded_nov28_29']}, DNP excl={audit['excluded_dnp']}. "
             f"Banned translated_main_fair available={audit['banned_translated_rows_available']:,}, **used=0**; "
             f"consensus_main fair==ask rate={fmt(audit['consensus_fair_eq_ask_rate'],4)} (real vig).")
    fc = f3_out.get("quote_coverage", {})
    A.append(f"- F3 coverage gate: {cov_gate} — quote_time_log NBA rows={fc.get('rows'):,}, distinct tickers={fc.get('distinct_tickers'):,}, "
             f"ET dates={fc.get('et_dates')} ({fc.get('date_min')}..{fc.get('date_max')}); results binary={f3_out.get('results_counts',{}).get('finalized_binary')}. "
             f"Paired main rows={f3_out.get('main_rows')}, featured ET dates={f3_out.get('featured_dates')}, games={f3_out.get('featured_games')}, "
             f"ET mismatch={f3_out.get('et_mismatch_quote_vs_box')}. ET slate_date via America/New_York from game_start_utc (no UTC slicing).")
    A.append(f"- PBP parsed rows={len(pbp):,}, games={pbp['gid'].nunique() if len(pbp) else 0}, "
             f"seasons={result['pbp_meta']['seasons']}. 2023-24/2024-25 PBP text unavailable locally -> F1/F2 use causal "
             "pregame hazard proxies; true live PBP hazard tested in the 2025-26 halftime aux (supplementary).")
    A.append("- Fees: exact `ceil(7*p*(1-p))/100` taker; spread<=0.05; DNP excluded; zero gid overlap across folds.")
    A.append(f"- Maker: shadow_sim ET dates={maker.get('et_dates') if isinstance(maker, dict) else 'n/a'} (<15) -> diagnostic only, no maker EDGE claim.")
    A.append("")
    A.append("## 3. Models")
    A.append("- Residual logit: logit(p)=logit(p_market)+beta.X (L2), fit strictly on train folds. "
             "M_HAZ (pregame hazard proxies), M_CORE (foul/low-min/pace/blowout subset), M_TAIL_ONLY (cos065), "
             "creative t2735u: C1 foulx_lowmin, C2 pull_exposure (blowout_proxy x blowout_rate_prior), "
             "C3 pacex_foul; M_LIVE_HAZ/M_LIVE_FULL at halftime (aux); F3 M_CORE/M_HAZ_COREMAP zero-refit vs Kalshi mid.")
    A.append("")
    A.append("## 4. Historical F1/F2 (vs B1_market_close, real-vig consensus_main)")
    A.append("- Sign convention: delta = model - market Brier/logloss, so NEGATIVE is improvement. "
             "Positive BH-significant deltas mean the hazard residual significantly WORSENS the market probability "
             "(market already prices blowout/foul hazards); near-zero F2 deltas mean no residual information.")
    for fold in ("F1", "F2"):
        fo = folds.get(fold, {})
        mech = fo.get("mechanism_minutes", {})
        A.append(f"- {fold} train={fo.get('train')} test={fo.get('test')} gid_overlap={fo.get('gid_overlap')}; "
                 f"minutes mechanism: low-min AUC={fmt(mech.get('lowmin_auc'),4)}, minutes R2 OOS={fmt(mech.get('minutes_r2_oos'),4)}, "
                 f"coef={json.dumps(mech.get('minutes_coef_std', {}))}")
    A.append("")
    A.append("| test | n | delta (model-mkt) | CI gid | CI date | BH q |")
    A.append("|---|---|---|---|---|---|")
    for t in TESTS:
        if t["id"].startswith("HIST|") and ("ALL|" in t["id"] or "PTS_35_70" in t["id"]):
            A.append(test_row(t))
    A.append("")
    A.append("## 5. PBP halftime aux (2025-26 chronological, supplementary)")
    pa = pbp_aux
    A.append(f"- joined={pa.get('n_joined')}, train={pa.get('n_train')}, test={pa.get('n_test')}, cut={pa.get('cut')}; "
             f"mechanism={json.dumps(pa.get('mechanism', {}), default=str)[:700]}")
    for mname, mo in (pa.get("models", {}) or {}).items():
        A.append(f"- {mname}: " + "; ".join(
            f"{met} delta={fmt(mo['score'][met]['delta'])} CIdate={ci_s(mo['score'][met]['ci_date'])}" for met in ("brier", "logloss")) +
            f"; ROI n={mo['roi'].get('n')} roi={fmt(mo['roi'].get('roi'),4)} CIgid={ci_s(mo['roi'].get('ci_gid'))}")
    A.append("- Note: aux baseline is pregame consensus vs halftime-known features -> not tradeable pregame evidence.")
    A.append("")
    A.append("## 6. F3 Dec-2026 zero-refit (vs Kalshi mid, real asks)")
    for mname, mo in (f3_out.get("models", {}) or {}).items():
        A.append(f"- {mname}: " + "; ".join(
            f"{met} delta={fmt(mo['score'][met]['delta'])} CIdate={ci_s(mo['score'][met]['ci_date'])} "
            f"q={fmt(q_of(f'F3|F3|PTS_MAIN|{mname}|{met}'),4)}" for met in ("brier", "logloss")) +
            f"; taker ROI n={mo['roi'].get('n')} roi={fmt(mo['roi'].get('roi'),4)} "
            f"CIgid={ci_s(mo['roi'].get('ci_gid'))} CIdate={ci_s(mo['roi'].get('ci_date'))}")
    A.append("")
    A.append("## 7. Maker fill-conditional diagnostic (shadow_sim)")
    A.append(f"- {json.dumps(maker.get('adverse_selection', {}), default=str)[:900]}")
    A.append(f"- note: {maker.get('note') if isinstance(maker, dict) else ''}")
    A.append("")
    A.append("## 8. Multiplicity & verdict")
    A.append(f"- Formal tests={len(TESTS)} (BH+ Holm applied globally); hist_support={hist_pass}, "
             f"F3 score pass={f3_pass_score}, F3 ROI pass={f3_pass_roi}, coverage gate={cov_gate}.")
    A.append(f"- **Verdict: {verdict}** — promotion requires F3 BH q<=0.05 vs Kalshi mid AND post-fee ROI clustered CI>0 "
             "with full >=15 ET-date coverage; fail-closed otherwise. No historical Kalshi mid exists for F1/F2, so "
             "the strict both-baseline F1/F2 gate is unverifiable and never certified.")
    A.append("")
    A.append("## 9. Artifacts")
    A.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}_preds.csv` ({len(preds):,} preds rows); runtime {result['runtime_sec']}s.")
    OUT_MD.write_text("\n".join(A) + "\n")
    # 5-line MASTER append (append-only; never truncate)
    gid_ci = "[n/a]"
    f3m = next(iter((f3_out.get("models", {}) or {}).values()), None)
    if f3m:
        gid_ci = ci_s(f3m["roi"].get("ci_gid")) if f3m["roi"].get("roi") is not None else "[n/a]"
    lines = [
        f"FBQ-715 verdict={verdict} EDGE={edge}: F3 score_pass={f3_pass_score} roi_pass={f3_pass_roi} cov_gate={cov_gate} hist_support={hist_pass}.",
        f"  OOS F3 ({f3_out.get('main_rows')} main rows, {f3_out.get('featured_dates')} ET dates): ROI CIgid={gid_ci}; preds={len(preds):,} rows.",
        f"  Mechanism: foul-bench (Q1/Q2 2-3 fouls) + coach Q4 pull-margin (>=M at <=6:00) + pace hazard; PBP aux joined={pbp_aux.get('n_joined')}.",
        f"  Guardrails: translated_main_fair used=0; ET slate_date (NY); exact ceil fees; spread<=0.05; DNP excl.; maker diag only (<15d).",
        f"  Artifacts: {STEM}.py/.json/.md/{STEM}_preds.csv in research/freebuff_runs/.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("done verdict=", verdict)


if __name__ == "__main__":
    main()
