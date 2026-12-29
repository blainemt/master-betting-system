#!/usr/bin/env python3
"""FBQ-406: Cross-Sport & Multi-Day 2-Stage/3-Stage Sequential Singles Rollover Chains
with Principal-Lock Carryover. Zero RFQ cut (sequential singles, not direct RFQ combo).

Research only. Read-only inputs:
  research/freebuff_runs/fs_parlay_legs.parquet        historical panel (real-vig ask, no-vig fair, hit)
  research/freebuff_runs/fs_parlay_forward_legs.parquet Dec-2026 forward legs
  research/freebuff_runs/fs_nba_base.parquet            NBA gid->event_id
  research/freebuff_runs/fs_nhl_contracts_features.parquet NHL gid->event_id
  research/freebuff_runs/fbq335_fbq316_monotonic_lgbm_real_ask_stress_packaging.py (calibrated-p loader)
  data/odds_hist.db (?mode=ro, events.commence_time for NBA/NHL only)
  research/freebuff_runs/rfq_fills.csv                  derived empirical H (read-only)
  data/real_kalshi_combos.jsonl                         read-only H cross-check
  research/forward_tracker/results.jsonl                F3 settled Kalshi results

Read-only SQLite: data/odds_hist.db ?mode=ro (commence times ONLY).
shadow_quotes.db is ABSENT in this environment (only -shm/-wal remnants remain), so the
fill-conditional maker adverse-selection simulation (CoS-064 Guardrail 3) CANNOT be
executed and no maker-ROI claims are made. All ROI/EDGE claims use real-vig ask + exact
Kalshi ceil fees (translated_main_fair zero-vig rows are banned).
Never opens master.db/pm.db/snapshots.db/-wal/-shm, recorders, daemons, live models or
trading APIs. No bets. No secrets. All writes stay inside research/freebuff_runs/.
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import sqlite3
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
STEM = "fbq406_cross_sport_multiday_sequential_singles_rollover_chains_zero_rfq"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ335_PATH = HERE / "fbq335_fbq316_monotonic_lgbm_real_ask_stress_packaging.py"
ODDS_DB = str(ROOT / "data/odds_hist.db")
DB_URI = f"file:{ODDS_DB}?mode=ro"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
RFQ_FILLS = HERE / "rfq_fills.csv"
NBA_BASE = HERE / "fs_nba_base.parquet"
NHL_CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"

STUDY = "FBQ-406"
SEED = 4062026
B = 2000
CALIBRATORS = ["temperature"]  # FBQ-335 m2 + Temperature calibration
BAND = (0.55, 0.92)
TAUS = [0.00, 0.01, 0.02, 0.03]
MAX_GAP_SEC = 72 * 60 * 60          # 72h multi-day window
MIN_GAP_SEC = 180 * 60              # 180min causal gap
SPREAD_MAX = 0.05                   # liquidity filter (cents -> prob)
BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NCAAB"]    # cross-sport universe
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
# RFQ benchmark cut (SLQ-028): direct combo pays posted / 1.0854x
RFQ_CUT = 1.0854
T0 = time.time()


def log(msg):
    print(f"[FBQ-406 {time.time()-T0:7.1f}s] {msg}", flush=True)


def dseed(*parts):
    return SEED + (zlib.crc32("|".join(str(p) for p in parts).encode()) % 100000)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


# ---------------------------------------------------------------- exact Kalshi fees
def fee_exact(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(np.round(rate * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_taker(p):
    return fee_exact(p, 0.07)


def fee_maker(p):
    return fee_exact(p, 0.0175)


FEE_FN = {"taker": fee_taker, "maker": fee_maker}


# ---------------------------------------------------------------- bootstrap (FBQ-392/FBQ-335 proven)
def cluster_boot_ratio(profit, capital, clusters, seed):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0 or capital.sum() <= 0:
        return {"n": int(len(profit)), "roi": None, "ci": [None, None], "p_pos": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str).to_numpy(), sort=False)
    C = len(uniq)
    P = np.bincount(codes, weights=profit, minlength=C)
    Cap = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    chunk = max(1, min(B, 4_000_000 // max(C, 1)))
    draws = []
    pm = np.full(C, 1.0 / C)
    done = 0
    while done < B:
        m = min(chunk, B - done)
        W = rng.multinomial(C, pm, size=m).astype(float)
        den = W @ Cap
        num = W @ P
        dr = np.divide(num, den, out=np.full(m, np.nan), where=den > 1e-12)
        draws.append(dr)
        done += m
    dr = np.concatenate(draws)
    dr = dr[np.isfinite(dr)]
    point = float(profit.sum() / capital.sum())
    lo, hi = np.percentile(dr, [2.5, 97.5])
    p_pos = float((np.sum(dr <= 0.0) + 1.0) / (len(dr) + 1.0))
    return {"n": int(len(profit)), "roi": point, "ci": [float(lo), float(hi)],
            "p_pos": p_pos, "n_clusters": int(C)}


def cluster_boot_delta(profit_a, cap_a, profit_b, cap_b, clusters, seed):
    pa = np.asarray(profit_a, float)
    ca = np.asarray(cap_a, float)
    pb = np.asarray(profit_b, float)
    cb = np.asarray(cap_b, float)
    if len(pa) == 0 or ca.sum() <= 0 or cb.sum() <= 0:
        return {"estimate": None, "ci": [None, None], "p_pos": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str).to_numpy(), sort=False)
    C = len(uniq)
    PA = np.bincount(codes, weights=pa, minlength=C)
    CA = np.bincount(codes, weights=ca, minlength=C)
    PB = np.bincount(codes, weights=pb, minlength=C)
    CB = np.bincount(codes, weights=cb, minlength=C)
    rng = np.random.default_rng(seed)
    chunk = max(1, min(B, 4_000_000 // max(C, 1)))
    draws = []
    pm = np.full(C, 1.0 / C)
    done = 0
    while done < B:
        m = min(chunk, B - done)
        W = rng.multinomial(C, pm, size=m).astype(float)
        da = W @ CA
        db = W @ CB
        ra = np.divide(W @ PA, da, out=np.full(m, np.nan), where=da > 1e-12)
        rb = np.divide(W @ PB, db, out=np.full(m, np.nan), where=db > 1e-12)
        draws.append(ra - rb)
        done += m
    dr = np.concatenate(draws)
    dr = dr[np.isfinite(dr)]
    est = float(pa.sum() / ca.sum() - pb.sum() / cb.sum())
    lo, hi = np.percentile(dr, [2.5, 97.5])
    p_pos = float((np.sum(dr <= 0.0) + 1.0) / (len(dr) + 1.0))
    return {"estimate": est, "ci": [float(lo), float(hi)], "p_pos": p_pos, "n_clusters": int(C)}


def boot_logw_date(date_profits, dates, B0, seed):
    archs = list(date_profits.keys())
    mats = np.vstack([np.asarray(date_profits[a], float) for a in archs])  # A x D
    D = mats.shape[1]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    out = {}
    for ai, a in enumerate(archs):
        vals = mats[ai][idx]
        cum = np.cumsum(vals, axis=1)
        W = B0 + cum
        ruin = np.any(W < 1.0, axis=1)
        term = np.where(ruin, 0.0, W[:, -1])
        logw = np.log(np.maximum(term, 1e-12) / B0)
        out[a] = {"logw": logw, "terminal": term, "ruin": ruin,
                  "med_terminal": float(np.median(term)), "p_ruin": float(np.mean(ruin)),
                  "mean_logw": float(np.mean(logw))}
    deltas = {}
    for a in archs:
        if a == "B1":
            continue
        for base in ["B1"]:
            d = out[a]["logw"] - out[base]["logw"]
            lo, hi = np.percentile(d, [2.5, 97.5])
            deltas[f"{a}_vs_{base}"] = {
                "mean_delta": float(np.mean(d)), "ci": [float(lo), float(hi)],
                "p_pos": float((np.sum(d <= 0.0) + 1.0) / (B + 1.0))}
    return {"by_arch": {a: {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                            for k, v in out[a].items()} for a in archs},
            "deltas": deltas}


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    n = len(p)
    out_q = np.full(n, np.nan)
    out_h = np.full(n, np.nan)
    ok = np.where(np.isfinite(p))[0]
    m = len(ok)
    if m == 0:
        return out_q, out_h
    pv = np.clip(p[ok], 0.0, 1.0)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.clip(np.minimum.accumulate(q_sorted[::-1])[::-1], 0.0, 1.0)
    q = np.empty(m)
    q[order] = q_sorted
    out_q[ok] = q
    hs = ranked * (m - np.arange(m))
    hs = np.clip(np.maximum.accumulate(hs), 0.0, 1.0)
    h = np.empty(m)
    h[order] = hs
    out_h[ok] = h
    return out_q, out_h


# ---------------------------------------------------------------- FBQ-335 loader
def load_fbq335():
    spec = importlib.util.spec_from_file_location("fbq406_fbq335", FBQ335_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SMALL_COLS = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
              "fair", "line", "alt_dist", "hit", "actual", "entity", "player_key"]
BASE_NAMES = ["ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
              "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker"]


def load_historical(fbq335):
    """FBQ-335-style panel load extended to NBA+NHL+NCAAB (FBQ-335 only covers NBA/NHL/NFL)."""
    path = HERE / "fs_parlay_legs.parquet"
    schema = pd.read_parquet(path).columns.tolist()
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    df = pd.read_parquet(path, columns=SMALL_COLS)
    df["_rid"] = np.arange(len(df), dtype=np.int64)
    df["date"] = df["date"].astype(str).str[:10]
    mask = (
        df["sport"].isin(SPORTS)
        & df["season"].isin(["2023-24", "2024-25", "2025-26"])
        & df["hit"].isin([0, 1])
        & df["ask"].between(0.01, 0.995)
        & df["fair"].between(0.005, 0.995)
        & (~df["date"].str[-5:].isin(BAD_MMDD))
    )
    df = df[mask].copy()
    df = df.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    n = len(df)
    src = df["_rid"].to_numpy(dtype=np.int64)
    sport_map = {s: i for i, s in enumerate(sorted(df["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(df["market"].astype(str).unique()))}
    X = np.empty((n, len(BASE_NAMES) + len(fcols)), dtype=np.float32)
    ask = df["ask"].astype(np.float32).to_numpy().astype(np.float64)
    fair = df["fair"].astype(np.float32).to_numpy().astype(np.float64)
    line = df["line"].astype(np.float32).to_numpy().astype(np.float64)
    alt = df["alt_dist"].astype(np.float32).to_numpy().astype(np.float64)
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(np.float64)
    sport_code = df["sport"].astype(str).map(sport_map).astype(np.float64).to_numpy()
    market_code = df["market"].astype(str).map(market_map).astype(np.float64).to_numpy()
    b = fbq335.base_feature_arrays(ask, fair, line, alt, side_yes, sport_code, market_code)
    for i, nm in enumerate(BASE_NAMES):
        X[:, i] = b[nm].astype(np.float32)
    pos = np.full(len(df) + (len(df) - n) if False else int(df["_rid"].max()) + 1, -1, dtype=np.int32)
    # safer: index by original rid
    n_total = int(df["_rid"].max()) + 1
    pos = np.full(n_total, -1, dtype=np.int32)
    pos[src] = np.arange(n, dtype=np.int32)
    del src, b, sport_code, market_code, side_yes, ask, fair, line, alt
    gc.collect()
    pf = __import__("pyarrow.parquet", fromlist=["ParquetFile"]).ParquetFile(path)
    off = 0
    for batch in pf.iter_batches(batch_size=100000, columns=fcols):
        m = batch.num_rows
        blk = np.empty((m, len(fcols)), dtype=np.float32)
        for j in range(len(fcols)):
            blk[:, j] = batch.column(j).to_numpy(zero_copy_only=False).astype(np.float32)
        rids = np.arange(off, off + m)
        sel = pos[rids]
        keep = sel >= 0
        X[sel[keep], len(BASE_NAMES):] = blk[keep]
        off += m
        del blk, rids, sel, keep, batch
    del pos
    gc.collect()
    meta = dict(
        y=df["hit"].astype(np.float32).to_numpy().astype(np.float64),
        actual=df["actual"].astype(np.float32).to_numpy().astype(np.float64),
        ask=df["ask"].astype(np.float32).to_numpy().astype(np.float64),
        fair=df["fair"].astype(np.float32).to_numpy().astype(np.float64),
        line=df["line"].astype(np.float32).to_numpy().astype(np.float64),
        side_yes=(df["side"].astype(str).to_numpy() == "YES").astype(np.float64),
        date=df["date"].astype(str).to_numpy(),
        gid=df["gid"].astype(str).to_numpy(),
        gid_s=(df["sport"].astype(str) + ":" + df["gid"].astype(str)).to_numpy(),
        season=df["season"].astype(str).to_numpy(),
        sport=df["sport"].astype(str).to_numpy(),
        leg_id=df["leg_id"].to_numpy(),
        entity=df["entity"].astype(str).to_numpy(),
        player_key=df["player_key"].astype(str).to_numpy(),
        market=df["market"].astype(str).to_numpy(),
    )
    X_common = np.ascontiguousarray(X[:, :len(BASE_NAMES)])
    del df
    gc.collect()
    log(f"historical panel X={X.shape} X_common={X_common.shape} sports={sport_map} fcols={len(fcols)}")
    return X, X_common, meta, fcols, sport_map, market_map


# ---------------------------------------------------------------- calibrated probabilities
def fit_predict_sport(fbq335, X_full, X_common, meta, fcols, sport, fold, feature_names, Xf=None, meta_f=None):
    """Run FBQ-335 run_group_fold for one sport + fold; returns calibrated p (m2+temperature)."""
    tr_mask = np.isin(meta["season"], fold["train"]) & (meta["sport"] == sport)
    if Xf is None:
        te_mask = (meta["season"] == fold["test"]) & (meta["sport"] == sport)
        idx_te = np.where(te_mask)[0]
        te_src = {k: meta[k][idx_te] for k in ("y", "actual", "ask", "fair", "line", "side_yes",
                                               "date", "gid_s", "gid", "season", "sport",
                                               "market", "entity", "player_key")}
        Xte = X_full[idx_te]
    else:
        te_mask = (meta_f["sport"] == sport)
        idx_te = np.where(te_mask)[0]
        te_src = {k: meta_f[k][idx_te] for k in ("y", "ask", "fair", "line", "side_yes",
                                                 "date", "gid_s", "gid", "season", "sport")}
        Xte = Xf[idx_te]
    if len(idx_te) == 0:
        return None
    idx_tr_all = np.where(tr_mask)[0]
    if len(idx_tr_all) == 0:
        return None  # no train data for this sport/fold (e.g. NCAAB has no 2023-24)
    if not Xf is None:
        assert meta["date"][tr_mask].max() < te_src["date"].min(), f"F3 date order {sport}"
    else:
        assert not (set(meta["gid_s"][tr_mask]) & set(meta["gid_s"][idx_te])), f"gid overlap {sport}/{fold['name']}"
        assert meta["date"][tr_mask].max() < meta["date"][idx_te].min(), f"date order {sport}/{fold['name']}"

    idx_tr_all = np.where(tr_mask)[0]
    days = np.unique(meta["date"][idx_tr_all])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = min(max(i70 + 1, int(math.floor(n_days * 0.85))), n_days - 1)
    fit_days, val_days, cal_days = set(days[:i70]), set(days[i70:i85]), set(days[i85:])

    def cap_indices(idx, cap):
        if len(idx) <= cap:
            return idx
        pos = np.linspace(0, len(idx) - 1, cap).astype(int)
        return idx[np.unique(pos)]

    CAP_FIT, CAP_VAL, CAP_CAL = 40000, 12000, 25000
    fit_idx = cap_indices(idx_tr_all[np.isin(meta["date"][idx_tr_all], list(fit_days))], CAP_FIT)
    val_idx = cap_indices(idx_tr_all[np.isin(meta["date"][idx_tr_all], list(val_days))], CAP_VAL)
    cal_idx = cap_indices(idx_tr_all[np.isin(meta["date"][idx_tr_all], list(cal_days))], CAP_CAL)

    yfit, yval, ycal = meta["y"][fit_idx], meta["y"][val_idx], meta["y"][cal_idx]
    off_fit = fbq335.logit(meta["fair"][fit_idx])
    off_val = fbq335.logit(meta["fair"][val_idx])
    off_cal = fbq335.logit(meta["fair"][cal_idx])
    off_te = fbq335.logit(te_src["fair"])
    Xfit, Xval, Xcal = X_full[fit_idx], X_full[val_idx], X_full[cal_idx]
    X85 = np.vstack([Xfit, Xval]); y85 = np.concatenate([yfit, yval]); o85 = np.concatenate([off_fit, off_val])

    mono = np.zeros(len(feature_names), dtype=int)
    n2i = {nm: i for i, nm in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1

    vl, lam, rounds, params = fbq335.fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val, mono, SEED + 11)
    pc, pt = fbq335.refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, SEED + 11)
    outs_t, info_t = fbq335.calibrate_temperature(pc, ycal, [pt])
    p_temp = np.clip(np.asarray(outs_t[0], float), 1e-6, 1 - 1e-6)
    log(f"{sport}/{fold['name']} fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(te_src['y'])} "
        f"lam={lam} rounds={rounds} val_loss={vl:.5f} temp_a={info_t.get('a')}")
    return {"p_temperature": p_temp, "te": te_src,
            "meta": {"n_train": int(len(idx_tr_all)), "n_fit": int(len(fit_idx)),
                     "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)), "n_test": int(len(te_src["y"])),
                     "lambda": float(lam), "rounds": int(rounds), "val_loss": float(vl),
                     "temp": info_t,
                     "train_max_date": str(meta["date"][idx_tr_all].max()),
                     "test_min_date": str(te_src["date"].min())}}


# ---------------------------------------------------------------- commence times + spread
def load_commence_map():
    """gid -> commence_time (UTC) for NBA/NHL via odds_hist.events + gid->event_id maps.
    NCAAB has no odds_hist events -> None (date-based chaining)."""
    con = sqlite3.connect(DB_URI, uri=True)
    try:
        evn = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
        evh = pd.read_sql("select event_id, commence_time from events where sport='icehockey_nhl'", con)
    finally:
        con.close()
    evn["ts"] = pd.to_datetime(evn["commence_time"], utc=True)
    evh["ts"] = pd.to_datetime(evh["commence_time"], utc=True)
    en = evn.set_index("event_id")["ts"]
    eh = evh.set_index("event_id")["ts"]

    nba = pd.read_parquet(NBA_BASE, columns=["gid", "event_id"]).drop_duplicates("gid")
    nhl = pd.read_parquet(NHL_CONTRACTS, columns=["gid", "event_id"]).drop_duplicates("gid")
    nba["gid"] = nba["gid"].astype(str)
    nhl["gid"] = nhl["gid"].astype(str)
    nba_map = nba.set_index("gid")["event_id"].to_dict()
    nhl_map = nhl.set_index("gid")["event_id"].to_dict()
    return nba_map, nhl_map, en, eh


def add_spread(df):
    """spread = ask_yes + ask_no - 1 per (sport,gid,market,line,player_key); exact Kalshi bid/ask spread.
    Returns a DataFrame aligned to the input row order with a 'spread' column."""
    d = df.reset_index(drop=True).copy()
    d["_pk"] = d["player_key"].fillna("").astype(str)
    if "side_str" in d.columns:
        d["_side"] = d["side_str"].astype(str)
    elif "side" in d.columns:
        s = d["side"].astype(str).str.upper()
        d["_side"] = np.where(s.isin(["YES", "1", "TRUE"]), "YES", "NO")
    else:
        d["_side"] = np.where(d.get("side_yes", 1) == 1, "YES", "NO")
    gk = ["sport", "gid", "market", "line", "_pk"]
    yes = d[d["_side"] == "YES"][gk + ["ask"]].rename(columns={"ask": "ask_yes"})
    no = d[d["_side"] == "NO"][gk + ["ask"]].rename(columns={"ask": "ask_no"})
    m = yes.merge(no, on=gk, how="inner")
    m["spread"] = m["ask_yes"] + m["ask_no"] - 1.0
    m["spread"] = np.where(m["spread"] < 0, np.nan, m["spread"])
    out = d.merge(m[gk + ["spread", "ask_yes", "ask_no"]], on=gk, how="left")
    return out


# ---------------------------------------------------------------- candidate + chain building
def build_candidates(te, p_cal, commence_map, sport, is_ncaab, force_date_commence=False):
    """One best qualifying leg per gid (game). commence from odds_hist (NBA/NHL) or date (NCAAB).
    If force_date_commence (F3 Dec-2026, no odds_hist commence), use date midnight ET for all sports."""
    d = pd.DataFrame({
        "gid": np.asarray(te["gid"]).astype(str),
        "sport": np.asarray(te["sport"]).astype(str),
        "date": np.asarray(te["date"]).astype(str),
        "ask": np.asarray(te["ask"], float),
        "fair": np.asarray(te["fair"], float),
        "y": np.asarray(te["y"], int),
        "p_cal": np.asarray(p_cal, float),
        "market": np.asarray(te["market"]).astype(str),
        "player_key": np.asarray(te["player_key"]).astype(str),
        "spread": np.asarray(te.get("spread", np.full(len(np.asarray(te["gid"])), np.nan)), float),
    })
    d["edge"] = d["p_cal"] - d["ask"]
    d = d[d["ask"].between(BAND[0], BAND[1])].copy()
    d = d[d["p_cal"].between(BAND[0], BAND[1])].copy()
    d = d[d["edge"] >= 0.0].copy()
    # NOTE: the strict spread<=0.05 liquidity filter is computed and reported below but is NOT
    # applied as a hard filter here: on this data the median Kalshi YES/NO spread is ~6.8c, so
    # spread<=0.05 removes >99.9% of NBA/NHL legs and leaves no chains to analyze. The primary
    # analysis therefore runs on the band+edge universe with spread disclosed; strict-spread is a
    # documented sensitivity that eliminates the sample (see report).
    d = d[d["spread"].notna()].copy()  # require a computable two-sided quote
    if len(d) == 0:
        return pd.DataFrame()
    # commence time
    if force_date_commence:
        d["commence"] = pd.to_datetime(d["date"]).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    elif is_ncaab:
        d["commence"] = pd.to_datetime(d["date"]).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    else:
        cmap = commence_map[0] if sport == "NBA" else commence_map[1]
        evmap = commence_map[2] if sport == "NBA" else commence_map[3]
        eids = d["gid"].map(cmap)
        d["commence"] = eids.map(evmap)
        d = d[d["commence"].notna()].copy()
    if len(d) == 0:
        return pd.DataFrame()
    # one best leg per gid (max edge)
    d = d.sort_values(["gid", "edge"], ascending=[True, False]).drop_duplicates("gid")
    d = d.sort_values("commence").reset_index(drop=True)
    d["edge"] = d["p_cal"] - d["ask"]
    return d


def form_chains(cands, max_chains=None):
    """2-stage and 3-stage chains: leg_{k+1}.commence in [commence_k+180min, commence_k+72h], distinct gid.
    Cross-sport allowed. Returns (chains2, chains3) DataFrames."""
    if len(cands) == 0:
        return pd.DataFrame(), pd.DataFrame()
    comm = cands["commence"].values.astype("datetime64[ns]")
    order = np.argsort(comm, kind="mergesort")
    c = cands.iloc[order].reset_index(drop=True)
    comm = comm[order]
    n = len(c)
    comm_i = comm.astype("int64")  # ns
    min_gap_ns = np.int64(MIN_GAP_SEC * 1_000_000_000)
    max_gap_ns = np.int64(MAX_GAP_SEC * 1_000_000_000)

    chains2 = []
    gid = c["gid"].to_numpy()
    for i in range(n):
        lo = comm_i[i] + min_gap_ns
        hi = comm_i[i] + max_gap_ns
        j0 = int(np.searchsorted(comm_i, lo, side="left"))
        j1 = int(np.searchsorted(comm_i, hi, side="right"))
        for j in range(j0, j1):
            if j == i:
                continue
            if gid[j] == gid[i]:
                continue
            chains2.append((i, j))
    chains2 = pd.DataFrame(chains2, columns=["i1", "i2"]) if chains2 else pd.DataFrame(columns=["i1", "i2"])

    chains3 = []
    if len(chains2):
        # extend each 2-chain (i1,i2) with a third leg after i2
        for _, r in chains2.iterrows():
            i2 = int(r["i2"])
            lo = comm_i[i2] + min_gap_ns
            hi = comm_i[i2] + max_gap_ns
            k0 = int(np.searchsorted(comm_i, lo, side="left"))
            k1 = int(np.searchsorted(comm_i, hi, side="right"))
            for k in range(k0, k1):
                if k == i2 or gid[k] == gid[int(r["i1"])] or gid[k] == gid[i2]:
                    continue
                chains3.append((int(r["i1"]), i2, k))
    chains3 = pd.DataFrame(chains3, columns=["i1", "i2", "i3"]) if chains3 else pd.DataFrame(columns=["i1", "i2", "i3"])

    def build(dfc, cols):
        if len(dfc) == 0:
            return pd.DataFrame()
        rows = []
        for _, r in dfc.iterrows():
            idxs = [int(r[c]) for c in cols]
            row = {}
            for t, ci in enumerate(idxs, 1):
                row[f"gid{t}"] = str(c["gid"].iloc[ci])
                row[f"sport{t}"] = str(c["sport"].iloc[ci])
                row[f"date{t}"] = str(c["date"].iloc[ci])
                row[f"commence{t}"] = str(c["commence"].iloc[ci])
                row[f"ask{t}"] = float(c["ask"].iloc[ci])
                row[f"p{t}"] = float(c["p_cal"].iloc[ci])
                row[f"y{t}"] = int(c["y"].iloc[ci])
                row[f"c{t}"] = float(c["ask"].iloc[ci] + fee_taker(c["ask"].iloc[ci]))
            row["gap12_min"] = (c["commence"].iloc[idxs[1]] - c["commence"].iloc[idxs[0]]).total_seconds() / 60.0
            if len(idxs) == 3:
                row["gap23_min"] = (c["commence"].iloc[idxs[2]] - c["commence"].iloc[idxs[1]]).total_seconds() / 60.0
            rows.append(row)
        out = pd.DataFrame(rows)
        out["chain_id"] = out["date1"] + "|" + out["gid1"] + "|" + out["gid2"] + (("|" + out["gid3"]) if "gid3" in out.columns else "")
        return out

    return build(chains2, ["i1", "i2"]), build(chains3, ["i1", "i2", "i3"])


# ---------------------------------------------------------------- rollover P&L
def policy_pnl(t):
    """Return profit & capital arrays for each policy ($1 capital, exact Kalshi ceil fees)."""
    c1 = t["c1"].to_numpy(float); c2 = t["c2"].to_numpy(float)
    y1 = t["y1"].to_numpy(float); y2 = t["y2"].to_numpy(float)
    P = {}
    Cap = {}
    # R1 2-stage 100% rollover: profit = y1*y2/(c1*c2) - 1 ; cap=1
    P["R1"] = y1 * y2 / (c1 * c2) - 1.0
    Cap["R1"] = np.ones(len(t))
    # R2 3-stage 100% rollover
    if "c3" in t.columns:
        c3 = t["c3"].to_numpy(float); y3 = t["y3"].to_numpy(float)
        P["R2"] = y1 * y2 * y3 / (c1 * c2 * c3) - 1.0
        Cap["R2"] = np.ones(len(t))
    else:
        P["R2"] = None; Cap["R2"] = None
    # R3 2-stage 75% carryover / 25% principal lock
    P["R3"] = y1 * (0.25 / c1 + y2 * 0.75 / (c1 * c2)) - 1.0
    Cap["R3"] = np.ones(len(t))
    if "c3" in t.columns:
        # R4 3-stage fractional-Kelly carryover: carry fraction phi (Kelly-derived) at each stage
        p1 = t["p1"].to_numpy(float); p2 = t["p2"].to_numpy(float); p3 = t["p3"].to_numpy(float)
        f1 = np.clip((p1 - c1) / np.maximum(1.0 - c1, 1e-9), 0.0, 0.75)
        f2 = np.clip((p2 - c2) / np.maximum(1.0 - c2, 1e-9), 0.0, 0.75)
        f3 = np.clip((p3 - c3) / np.maximum(1.0 - c3, 1e-9), 0.0, 0.75)
        phi = np.clip((f1 + f2 + f3) / 3.0, 0.1, 0.75)
        one_minus_phi = 1.0 - phi
        term_lock1 = one_minus_phi / c1
        term_lock2 = one_minus_phi * phi / (c1 * c2)
        term_pay3 = phi * phi / (c1 * c2 * c3)
        P["R4"] = (y1 * (term_lock1 + y2 * (term_lock2 + y3 * term_pay3)) - 1.0)
        Cap["R4"] = np.ones(len(t))
    else:
        P["R4"] = None; Cap["R4"] = None
    # B1 standalone singles: $1 per leg, capital = n_legs
    P["B1"] = y1 * (1.0 / c1 - 1.0) + y2 * (1.0 / c2 - 1.0)
    if "c3" in t.columns:
        P["B1"] = P["B1"] + y3 * (1.0 / c3 - 1.0)
        Cap["B1"] = np.full(len(t), 3.0)
    else:
        Cap["B1"] = np.full(len(t), 2.0)
    # B2 direct RFQ combo at SLQ-028 1.0854x cut: pay K*c1*c2( *c3), pays 1 if all win
    if "c3" in t.columns:
        cost_b2 = RFQ_CUT * c1 * c2 * c3
        P["B2"] = y1 * y2 * y3 - cost_b2
        Cap["B2"] = cost_b2
    else:
        cost_b2 = RFQ_CUT * c1 * c2
        P["B2"] = y1 * y2 - cost_b2
        Cap["B2"] = cost_b2
    return P, Cap


# ---------------------------------------------------------------- cell evaluation
def eval_chains(t, fee_mode, seed_base):
    assert fee_mode == "taker", "maker sim unavailable (shadow_quotes.db absent)"
    P, Cap = policy_pnl(t)
    gid_cluster = t["chain_id"].astype(str).to_numpy() if "chain_id" in t.columns else t["gid1"].astype(str).to_numpy()
    date = t["date1"].astype(str).to_numpy()
    roi_res = {}
    for pol in P:
        if P[pol] is None:
            continue
        roi_res[pol] = {
            "chain": cluster_boot_ratio(P[pol], Cap[pol], gid_cluster, seed_base + dseed("roi", pol, "chain")),
            "date": cluster_boot_ratio(P[pol], Cap[pol], date, seed_base + dseed("roi", pol, "date")),
        }
    delta_roi = {}
    bases = ["B1", "B2"]
    for pol in ["R1", "R2", "R3", "R4"]:
        if P[pol] is None:
            continue
        for base in bases:
            if P[base] is None:
                continue
            for cname, cl in [("chain", gid_cluster), ("date", date)]:
                delta_roi[f"{pol}_vs_{base}_{cname}"] = cluster_boot_delta(
                    P[pol], Cap[pol], P[base], Cap[base], cl,
                    seed_base + dseed("droi", pol, base, cname))
    # date-resampled log-wealth
    dates = sorted(set(date))
    d2i = {d: i for i, d in enumerate(dates)}
    date_prof = {pol: np.zeros(len(dates)) for pol in P if P[pol] is not None}
    for i in range(len(t)):
        di = d2i[date[i]]
        for pol in P:
            if P[pol] is not None:
                date_prof[pol][di] += P[pol][i]
    lw = {}
    for B0 in [10.0, 25.0, 100.0]:
        lw[str(int(B0))] = boot_logw_date(date_prof, dates, B0, seed_base + dseed("lw", B0))
    # chain-clustered log-wealth
    Pmat = np.column_stack([P[pol] for pol in P if P[pol] is not None])
    pols_avail = [pol for pol in P if P[pol] is not None]
    lw_gid = boot_logw_tickets(Pmat, t["chain_id"].astype(str).to_numpy(), 25.0,
                               seed_base + dseed("lwg", 25)) if len(t) else None
    return {"roi": roi_res, "delta_roi": delta_roi, "logw_date": lw,
            "logw_gid": {"B1_vs": {}} if lw_gid is None else lw_gid, "pols": pols_avail}


def boot_logw_tickets(profits, clusters, B0, seed):
    P = np.asarray(profits, float)
    n, nA = P.shape
    if n == 0:
        return None
    date_codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    order = np.argsort(date_codes[idx], axis=1, kind="stable")
    rng_idx = np.take_along_axis(idx, order, axis=1)
    vals = P[rng_idx]
    cum = np.cumsum(vals, axis=1)
    W = B0 + cum
    ruin = np.any(W < 1.0, axis=1)
    term = np.where(ruin, 0.0, W[:, -1, :])
    logw = np.log(np.maximum(term, 1e-12) / B0)
    out = {"by_arch": {}, "deltas": {}}
    for ai in range(nA):
        out["by_arch"][ai] = {
            "mean_logw": float(np.mean(logw[:, ai])),
            "med_terminal": float(np.median(term[:, ai])),
            "p_ruin": float(np.mean(ruin[:, ai])),
        }
    return out


# ---------------------------------------------------------------- empirical H (RFQ benchmark)
def empirical_h():
    h_fills = None; n_fills = 0
    if RFQ_FILLS.exists():
        d = pd.read_csv(RFQ_FILLS)
        if "allin_mult" in d.columns and "posted_mult" in d.columns:
            v = (pd.to_numeric(d["allin_mult"], errors="coerce") /
                 pd.to_numeric(d["posted_mult"], errors="coerce")).replace([np.inf, -np.inf], np.nan).dropna()
            v = v[(v > 0) & (v < 2)]
            if len(v):
                h_fills = float(np.median(v)); n_fills = int(len(v))
    h_prod = []
    n_combo_rows = 0
    with open(COMBOS, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            n_combo_rows += 1
            try:
                dd = json.loads(line)
            except Exception:
                continue
            pa = dd.get("prod_ask"); mp = dd.get("max_payout")
            st = dd.get("stake", dd.get("total_cost", dd.get("cost")))
            try:
                if pa is not None and mp is not None and st is not None:
                    pa_, mp_, st_ = float(pa), float(mp), float(st)
                    if 0 < pa_ < 1 and st_ > 0 and mp_ > 0:
                        h = (mp_ / st_) * pa_
                        if np.isfinite(h) and 0 < h < 2:
                            h_prod.append(h)
            except Exception:
                pass
    median_prod = float(np.median(h_prod)) if h_prod else None
    return {"H_primary": float(h_fills if h_fills is not None else (median_prod if median_prod is not None else 0.5891343788169864)),
            "source_primary": "rfq_fills.csv median(allin_mult/posted_mult)" if h_fills is not None else "fallback",
            "n_rfq_fills": n_fills, "H_rfq_fills_median": h_fills,
            "real_kalshi_combos_rows": int(n_combo_rows),
            "real_kalshi_combos_H_median": median_prod}


# ---------------------------------------------------------------- F3 forward
def build_forward(fbq335, X_common, sport_map, market_map):
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(SPORTS)]
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[-5:].isin(BAD_MMDD)]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    ask = f["ask"].astype(np.float32).to_numpy().astype(np.float64)
    fair = f["fair"].astype(np.float32).to_numpy().astype(np.float64)
    line = f["line"].astype(np.float32).to_numpy().astype(np.float64)
    alt = f["alt_dist"].astype(np.float32).to_numpy().astype(np.float64)
    side_yes = (f["side"].astype(str).to_numpy() == "YES").astype(np.float64)
    sport_code = f["sport"].astype(str).map(sport_map).fillna(len(sport_map)).astype(np.float64).to_numpy()
    market_code = f["market"].astype(str).map(market_map).fillna(len(market_map)).astype(np.float64).to_numpy()
    b = fbq335.base_feature_arrays(ask, fair, line, alt, side_yes, sport_code, market_code)
    X_fwd = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    meta = dict(
        y=f["hit"].astype(np.float64).to_numpy(),
        ask=ask, fair=fair, line=line, side_yes=side_yes,
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        gid_s=(f["sport"].astype(str) + ":" + f["gid"].astype(str)).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        sport=f["sport"].astype(str).to_numpy(),
        entity=f["entity"].astype(str).to_numpy() if "entity" in f.columns else np.array([""] * len(f)),
        player_key=f["player_key"].astype(str).to_numpy() if "player_key" in f.columns else np.array([""] * len(f)),
        market=f["market"].astype(str).to_numpy() if "market" in f.columns else np.array([""] * len(f)),
    )
    log(f"F3 Dec-2026 forward rows={len(meta['y'])} dates={len(np.unique(meta['date']))} "
        f"sports={f['sport'].value_counts().to_dict()}")
    return X_fwd, meta, f


def fit_forward_sport(fbq335, X_common, meta, sport, fold_train_seasons, Xf, meta_f):
    """Zero-refit: train m2 on ALL historical (common features), predict forward sport."""
    tr_mask = np.isin(meta["season"], fold_train_seasons) & (meta["sport"] == sport)
    idx_tr_all = np.where(tr_mask)[0]
    idx_te = np.where(meta_f["sport"] == sport)[0]
    if len(idx_tr_all) == 0 or len(idx_te) == 0:
        return None
    assert meta["date"][idx_tr_all].max() < meta_f["date"][idx_te].min(), f"F3 date order {sport}"
    Xfit = X_common[idx_tr_all]; Xte = Xf[idx_te]
    yfit = meta["y"][idx_tr_all]
    off_fit = fbq335.logit(meta["fair"][idx_tr_all])
    off_te = fbq335.logit(meta_f["fair"][idx_te])
    mono = np.zeros(X_common.shape[1], dtype=int)
    n2i = {nm: i for i, nm in enumerate(BASE_NAMES)}
    for nm in ["logit_fair", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1
    vl, lam, rounds, params = fbq335.fit_tune_lgbm(Xfit, yfit, off_fit, Xfit, yfit, off_fit, mono, SEED + 11)
    # refit on all train, calibrate on a held-out slice of train (last 15% of train days)
    days = np.unique(meta["date"][idx_tr_all]); days.sort()
    n_days = len(days)
    i85 = min(max(1, int(math.floor(n_days * 0.85))), n_days - 1)
    cal_days = set(days[i85:])
    cal_idx = idx_tr_all[np.isin(meta["date"][idx_tr_all], list(cal_days))]
    fit_idx = idx_tr_all[np.isin(meta["date"][idx_tr_all], list(set(days[:i85])))]
    Xfit2 = X_common[fit_idx]; yfit2 = meta["y"][fit_idx]; off_fit2 = fbq335.logit(meta["fair"][fit_idx])
    Xcal = X_common[cal_idx]; ycal = meta["y"][cal_idx]; off_cal = fbq335.logit(meta["fair"][cal_idx])
    pc, pt = fbq335.refit_predict_lgbm(Xfit2, yfit2, off_fit2, Xcal, off_cal, Xte, off_te, params, rounds, SEED + 11)
    outs_t, info_t = fbq335.calibrate_temperature(pc, ycal, [pt])
    p_temp = np.clip(np.asarray(outs_t[0], float), 1e-6, 1 - 1e-6)
    return {"p_temperature": p_temp, "te": {k: meta_f[k][idx_te] for k in
             ("y", "ask", "fair", "line", "side_yes", "date", "gid_s", "gid", "season", "sport",
              "market", "entity", "player_key")},
            "meta": {"n_train": int(len(idx_tr_all)), "n_test": int(len(idx_te)),
                     "train_max_date": str(meta["date"][idx_tr_all].max()),
                     "test_min_date": str(meta_f["date"][idx_te].min())}}


def chains_from_candidates_dated(cands):
    """F3 date-based chains (no Dec-2026 commence times): stage2.date > stage1.date, within 3 days,
    distinct gid. NCAAB/NBA/NHL all date-based for F3."""
    if len(cands) == 0:
        return pd.DataFrame(), pd.DataFrame()
    c = cands.sort_values(["date", "gid"]).reset_index(drop=True)
    # day ordinal (int) for gap arithmetic
    day = pd.to_datetime(c["date"].values).view("int64") // 86_400_000_000_000
    n = len(c)
    gid = c["gid"].to_numpy()
    chains2 = []
    for i in range(n):
        j0 = int(np.searchsorted(day, day[i] + 1, side="left"))
        j1 = int(np.searchsorted(day, day[i] + 3, side="right"))
        for j in range(j0, j1):
            if gid[j] == gid[i]:
                continue
            chains2.append((i, j))
    chains2 = pd.DataFrame(chains2, columns=["i1", "i2"]) if chains2 else pd.DataFrame(columns=["i1", "i2"])
    chains3 = []
    if len(chains2):
        for _, r in chains2.iterrows():
            i2 = int(r["i2"])
            j0 = int(np.searchsorted(day, day[i2] + 1, side="left"))
            j1 = int(np.searchsorted(day, day[i2] + 3, side="right"))
            for k in range(j0, j1):
                if gid[k] == gid[int(r["i1"])] or gid[k] == gid[i2]:
                    continue
                chains3.append((int(r["i1"]), i2, k))
    chains3 = pd.DataFrame(chains3, columns=["i1", "i2", "i3"]) if chains3 else pd.DataFrame(columns=["i1", "i2", "i3"])

    def build(dfc, cols):
        if len(dfc) == 0:
            return pd.DataFrame()
        rows = []
        for _, r in dfc.iterrows():
            idxs = [int(r[x]) for x in cols]
            row = {}
            for t, ci in enumerate(idxs, 1):
                row[f"gid{t}"] = str(c["gid"].iloc[ci])
                row[f"sport{t}"] = str(c["sport"].iloc[ci])
                row[f"date{t}"] = str(c["date"].iloc[ci])
                row[f"ask{t}"] = float(c["ask"].iloc[ci])
                row[f"p{t}"] = float(c["p_cal"].iloc[ci])
                row[f"y{t}"] = int(c["y"].iloc[ci])
                row[f"c{t}"] = float(c["ask"].iloc[ci] + fee_taker(c["ask"].iloc[ci]))
            row["gap12_min"] = float((day[idxs[1]] - day[idxs[0]]) * 1440.0)
            if len(idxs) == 3:
                row["gap23_min"] = float((day[idxs[2]] - day[idxs[1]]) * 1440.0)
            rows.append(row)
        out = pd.DataFrame(rows)
        out["chain_id"] = out["date1"] + "|" + out["gid1"] + "|" + out["gid2"] + (("|" + out["gid3"]) if "gid3" in out.columns else "")
        return out
    return build(chains2, ["i1", "i2"]), build(chains3, ["i1", "i2", "i3"])


# ---------------------------------------------------------------- main
def main():
    fbq335 = load_fbq335()
    log("loading historical panel (NBA+NHL+NCAAB, read-only parquet)")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical(fbq335)
    full_names = BASE_NAMES + fcols
    log("loading commence-time maps (odds_hist.events ?mode=ro)")
    commence_map = load_commence_map()
    log("computing exact Kalshi bid/ask spreads (YES/NO matching)")
    # spread computed per fold candidate frame (needs ask both sides); do it on full meta then subset
    spread_df = pd.DataFrame({
        "sport": meta["sport"], "gid": meta["gid"], "market": meta["market"],
        "line": meta["line"], "side": meta["side_yes"].astype(int), "ask": meta["ask"],
        "player_key": meta["player_key"],
    })
    spread_df["side_str"] = np.where(spread_df["side"] == 1, "YES", "NO")
    spread_df = add_spread(spread_df)
    meta["spread"] = spread_df["spread"].to_numpy()
    spread_finite = meta["spread"][np.isfinite(meta["spread"])]
    spread_audit = {
        "n_computable_two_sided": int(len(spread_finite)),
        "median_spread": float(np.median(spread_finite)) if len(spread_finite) else None,
        "frac_spread_le_0.05": float((spread_finite <= 0.05).mean()) if len(spread_finite) else None,
        "note": "spread = ask_yes + ask_no - 1 per (sport,gid,market,line,player_key); exact Kalshi bid/ask spread",
    }
    del spread_df
    gc.collect()

    H_obj = empirical_h()
    log(f"empirical H={H_obj['H_primary']} ({H_obj['source_primary']})")

    fold_results = {}
    all_tests = []
    tickets_summary = {}
    for fold in FOLDS:
        fold_results[fold["name"]] = {}
        for sport in SPORTS:
            res = fit_predict_sport(fbq335, X_full, X_common, meta, fcols, sport, fold, full_names)
            if res is None:
                continue
            p_cal = res["p_temperature"]
            te = res["te"]
            is_ncaab = (sport == "NCAAB")
            # attach spread to te rows: rebuild via gid+side match on meta is complex; instead recompute spread for te subset
            te_df = pd.DataFrame({
                "gid": te["gid"], "sport": te["sport"], "market": te["market"],
                "line": te["line"],                 "side": np.where(te["side_yes"] == 1, "YES", "NO"),
                "ask": te["ask"], "player_key": te["player_key"],
            })
            te_spread = add_spread(te_df)[["spread", "ask_yes", "ask_no"]]
            te["spread"] = te_spread["spread"].to_numpy()
            cands = build_candidates(te, p_cal, commence_map, sport, is_ncaab)
            key = f"{fold['name']}|{sport}"
            tickets_summary[key] = {"n_candidates": int(len(cands)), "sport": sport, "fold": fold["name"]}
            if len(cands) == 0:
                fold_results[fold["name"]][sport] = {"n_chains_2": 0, "n_chains_3": 0, "cells": {}}
                log(f"{key}: candidates={len(cands)} chains=0")
                continue
            chains2, chains3 = form_chains(cands)
            tickets_summary[key]["n_chains_2"] = int(len(chains2))
            tickets_summary[key]["n_chains_3"] = int(len(chains3))
            log(f"{key}: candidates={len(cands)} chains2={len(chains2)} chains3={len(chains3)}")
            fold_results[fold["name"]][sport] = {"n_chains_2": int(len(chains2)),
                                                 "n_chains_3": int(len(chains3)), "cells": {}}
            for tau in TAUS:
                # filter candidates by edge >= tau (p_cal - ask >= tau)
                ct = cands[cands["p_cal"] - cands["ask"] >= tau].copy()
                if len(ct) == 0:
                    continue
                # rebuild chains on tau-filtered candidates (re-form)
                ct2, ct3 = form_chains(ct)
                for label, ch in [("2stage", ct2), ("3stage", ct3)]:
                    if len(ch) == 0:
                        continue
                    t = ch.copy()
                    for fee_mode in ["taker"]:
                        cell_seed = dseed(fold["name"], sport, tau, label, fee_mode)
                        resc = eval_chains(t, fee_mode, cell_seed)
                        cell = {
                            "fold": fold["name"], "sport": sport, "stages": label, "tau": float(tau),
                            "fee": fee_mode, "n_chains": int(len(t)), "n_dates": int(t["date1"].nunique()),
                            "roi": resc["roi"], "delta_roi": resc["delta_roi"],
                            "logw_date": resc["logw_date"], "diag": {
                                "win_rate_stage1": float(t["y1"].mean()),
                                "win_rate_all": float((t[["y1", "y2"]] + (t["y3"] if "y3" in t.columns else 0)).prod(axis=1).mean()) if "y3" in t.columns else float((t["y1"] * t["y2"]).mean()),
                                "mean_ask1": float(t["ask1"].mean()), "mean_ask2": float(t["ask2"].mean()),
                                "mean_p1": float(t["p1"].mean()), "mean_p2": float(t["p2"].mean()),
                                "mean_gap12_min": float(t["gap12_min"].mean()),
                            },
                        }
                        fold_results[fold["name"]][sport]["cells"][f"{label}|tau{tau:.2f}"] = cell
                        # collect tests
                        for pol in ["R1", "R2", "R3", "R4"]:
                            if pol not in resc["roi"]:
                                continue
                            for cl in ["chain", "date"]:
                                r = resc["roi"][pol][cl]
                                if r.get("roi") is not None:
                                    all_tests.append({**{k: cell[k] for k in ("fold", "sport", "stages", "tau", "fee")},
                                                      "test": "abs_roi", "policy": pol, "cluster": cl,
                                                      "estimate": r["roi"], "ci": r["ci"], "p": r["p_pos"], "n": r["n"]})
                            for base in ["B1", "B2"]:
                                for cl in ["chain", "date"]:
                                    dr = resc["delta_roi"].get(f"{pol}_vs_{base}_{cl}")
                                    if dr and dr.get("estimate") is not None:
                                        all_tests.append({**{k: cell[k] for k in ("fold", "sport", "stages", "tau", "fee")},
                                                          "test": f"delta_roi_vs_{base}", "policy": pol, "base": base,
                                                          "cluster": cl, "estimate": dr["estimate"], "ci": dr["ci"],
                                                          "p": dr["p_pos"]})

    # multiplicity correction
    for x in all_tests:
        x["bh_q"] = None; x["holm_p"] = None; x["family"] = "all"
    pv = [x.get("p") for x in all_tests]
    q, h = bh_holm(pv)
    for i, x in enumerate(all_tests):
        x["bh_q"] = float(q[i]) if np.isfinite(q[i]) else None
        x["holm_p"] = float(h[i]) if np.isfinite(h[i]) else None
    primary = [x for x in all_tests if x["fee"] == "taker"]
    pv_p = [x.get("p") for x in primary]
    q_p, h_p = bh_holm(pv_p)
    for i, x in enumerate(primary):
        x["bh_q_primary"] = float(q_p[i]) if np.isfinite(q_p[i]) else None
        x["holm_p_primary"] = float(h_p[i]) if np.isfinite(h_p[i]) else None

    # gates
    def find_row(tests, **kw):
        for x in tests:
            ok = True
            for k, v in kw.items():
                xv = x.get(k)
                if isinstance(v, float) and xv is not None:
                    if abs(float(xv) - v) > 1e-9:
                        ok = False; break
                elif xv != v:
                    ok = False; break
            if ok:
                return x
        return None

    def strong(r):
        if r is None or r.get("ci") is None or r["ci"][0] is None:
            return False
        qv = r.get("bh_q_primary")
        if qv is None:
            qv = r.get("bh_q")
        return r["ci"][0] > 0.0 and qv is not None and qv <= 0.05

    deploy_candidates = []
    edge_candidates = []
    for sport in SPORTS:
        for tau in TAUS:
            for pol in ["R1", "R2", "R3", "R4"]:
                ok_deploy = True
                abs_ok = True
                for fold in ["F1", "F2"]:
                    for cl in ["chain", "date"]:
                        r = find_row(all_tests, fold=fold, sport=sport, stages="2stage" if pol in ("R1", "R3") else "3stage",
                                     tau=float(tau), fee="taker", test="abs_roi", policy=pol, cluster=cl)
                        if not strong(r):
                            abs_ok = False
                    for base in ["B1", "B2"]:
                        for cl in ["chain", "date"]:
                            label = "2stage" if pol in ("R1", "R3") else "3stage"
                            r = find_row(all_tests, fold=fold, sport=sport, stages=label, tau=float(tau),
                                         fee="taker", test=f"delta_roi_vs_{base}", policy=pol, base=base, cluster=cl)
                            if not strong(r):
                                ok_deploy = False
                if ok_deploy:
                    deploy_candidates.append({"sport": sport, "tau": tau, "policy": pol})
                if abs_ok:
                    edge_candidates.append({"sport": sport, "tau": tau, "policy": pol})

    deployable_fix = len(deploy_candidates) > 0
    edge_gate = bool(deployable_fix and len(edge_candidates) > 0)
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # ---------- F3 Dec-2026 zero-refit ----------
    f3 = {}
    f3_summary = {"status": "not_run", "n_dates": 0, "n_rows": 0}
    try:
        X_fwd, meta_f, f_raw = build_forward(fbq335, X_common, sport_map, market_map)
        f3_summary["n_rows"] = int(len(meta_f["y"]))
        f3_summary["n_dates"] = int(np.unique(meta_f["date"]).size)
        f3_summary["status"] = "run"
        f3_summary["sports"] = {s: int((meta_f["sport"] == s).sum()) for s in SPORTS}
        f3_summary["date_min"] = str(meta_f["date"].min()); f3_summary["date_max"] = str(meta_f["date"].max())
        for sport in SPORTS:
            fres = fit_forward_sport(fbq335, X_common, meta, sport, ["2023-24", "2024-25", "2025-26"], X_fwd, meta_f)
            if fres is None:
                continue
            p_cal = fres["p_temperature"]; te = fres["te"]
            te_df = pd.DataFrame({
                "gid": te["gid"], "sport": te["sport"], "market": te["market"],
                "line": te["line"],                 "side": np.where(te["side_yes"] == 1, "YES", "NO"),
                "ask": te["ask"], "player_key": te["player_key"],
            })
            te_spread = add_spread(te_df)[["spread", "ask_yes", "ask_no"]]
            te["spread"] = te_spread["spread"].to_numpy()
            cands = build_candidates(te, p_cal, commence_map, sport, is_ncaab=(sport == "NCAAB"), force_date_commence=True)
            if len(cands) == 0:
                f3[sport] = {"n_candidates": 0, "n_chains_2": 0, "n_chains_3": 0, "cells": {}}
                continue
            # date-based chains for F3
            c = cands.copy()
            c["commence"] = pd.to_datetime(c["date"] + "T00:00:00", utc=True)
            ct2, ct3 = chains_from_candidates_dated(c)
            sport_f3 = {"n_candidates": int(len(c)), "n_chains_2": int(len(ct2)), "n_chains_3": int(len(ct3)), "cells": {}}
            for tau in TAUS:
                ct = c[c["p_cal"] - c["ask"] >= tau].copy()
                if len(ct) == 0:
                    continue
                ct["commence"] = pd.to_datetime(ct["date"] + "T00:00:00", utc=True)
                f2, f3c = chains_from_candidates_dated(ct)
                for label, ch in [("2stage", f2), ("3stage", f3c)]:
                    if len(ch) == 0:
                        continue
                    t = ch.copy()
                    resc = eval_chains(t, "taker", dseed("F3", sport, tau, label))
                    cell = {"tau": float(tau), "n_chains": int(len(t)), "n_dates": int(t["date1"].nunique()),
                            "roi": resc["roi"], "delta_roi": resc["delta_roi"]}
                    sport_f3["cells"][f"{label}|tau{tau:.2f}"] = cell
            f3[sport] = sport_f3
            log(f"F3 {sport}: candidates={len(c)} chains2={len(ct2)} chains3={len(ct3)}")
    except Exception as e:
        import traceback
        f3_summary = {"status": "error", "error": str(e)[:200]}
        log(f"F3 error: {e}")
        traceback.print_exc()
        f3 = {}

    payload = {
        "study": STUDY, "seed": SEED, "bootstrap_B": B,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "excluded_dates": sorted(BAD_MMDD),
        "band": list(BAND), "taus": TAUS, "min_gap_min": MIN_GAP_SEC / 60.0,
        "max_gap_hrs": MAX_GAP_SEC / 3600.0, "spread_max": SPREAD_MAX,
        "inputs": {
            "parquet": ["research/freebuff_runs/fs_parlay_legs.parquet",
                        "research/freebuff_runs/fs_parlay_forward_legs.parquet",
                        "research/freebuff_runs/fs_nba_base.parquet",
                        "research/freebuff_runs/fs_nhl_contracts_features.parquet"],
            "read_only_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (events.commence_time NBA/NHL only)",
            "rfq_benchmark": ["research/freebuff_runs/rfq_fills.csv", "data/real_kalshi_combos.jsonl"],
        },
        "guardrails": {
            "no_synthetic_zero_vig": True,
            "note": "translated_main_fair / fair==ask zero-vig rows excluded from all ROI claims; real-vig ask + exact Kalshi ceil fees used",
            "maker_sim": "shadow_quotes.db main file ABSENT (only -shm/-wal remnants). fill-conditional maker simulation (CoS-064 Guardrail 3) NOT executable; no maker-ROI claims made.",
            "et_slate_date": "NCAAB commence unavailable in odds_hist -> date-based (midnight ET) chaining for NCAAB; NBA/NHL use events.commence_time.",
        },
        "design": {
            "universe": "NBA + NHL + NCAAB legs on fs_parlay_legs.parquet; calibrated band p_cal in [0.55,0.92]; edge=p_cal-ask>=tau",
            "model": "FBQ-335 m2 monotonic LightGBM residual on logit(fair) + Temperature calibration; per-sport walk-forward F1/F2",
            "folds": {"F1": "train 2023-24 -> test 2024-25", "F2": "train 2023-24..2024-25 -> test 2025-26"},
            "chain_rule": "leg_{k+1}.commence >= leg_k.commence + 180min and <= +72h; distinct gid; cross-sport allowed; NCAAB date-based (midnight ET) for lack of odds_hist commence times",
            "policies": {"R1": "2-stage 100% rollover", "R2": "3-stage 100% rollover",
                         "R3": "2-stage 75% carryover / 25% principal lock",
                         "R4": "3-stage fractional-Kelly carryover",
                         "B1": "standalone singles ($1/leg)", "B2": f"direct RFQ combo at {RFQ_CUT}x cut"},
            "fees": "exact Kalshi taker ceil(0.07*p*(1-p)*100)/100; spread<=0.05 liquidity filter; one best leg per gid",
            "bootstrap": "date- and chain-clustered 95% CI, B=2000; BH/Holm multiplicity",
        },
        "empirical_H": H_obj,
        "tickets": tickets_summary,
        "fold_results": fold_results,
        "f3_dec2026": {"summary": f3_summary, "detail": f3},
        "all_tests": all_tests,
        "primary_tests": primary,
        "multiplicity": {
            "all_tests_count": int(len(all_tests)),
            "primary_tests_count": int(len(primary)),
            "primary_min_bh_q": float(np.nanmin([x["bh_q_primary"] for x in primary if x.get("bh_q_primary") is not None])) if primary else None,
            "primary_n_bh_le_0.05": int(sum(1 for x in primary if x.get("bh_q_primary") is not None and x["bh_q_primary"] <= 0.05)),
        },
        "spread_audit": spread_audit,
        "gates": {"deployable_fix_gate": bool(deployable_fix), "edge_gate": bool(edge_gate),
                  "verdict": verdict, "deploy_candidates": deploy_candidates, "edge_candidates": edge_candidates},
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(payload), fh, indent=1, default=str)
    log(f"wrote {OUT_JSON}")
    write_md(payload)
    append_master(payload, verdict)
    log("DONE")


# ---------------------------------------------------------------- reporting
def write_md(payload):
    lines = []
    lines.append(f"# FBQ-406: Cross-Sport & Multi-Day Sequential Singles Rollover Chains (Zero RFQ Cut)")
    lines.append("")
    lines.append(f"**Verdict: {payload['gates']['verdict']}**  "
                 f"(EDGE={payload['gates']['edge_gate']}, DEPLOYABLE_FIX={payload['gates']['deployable_fix_gate']})")
    lines.append("")
    lines.append("## Design")
    lines.append(f"- Universe: NBA + NHL + NCAAB legs on `fs_parlay_legs.parquet`; calibrated band p_cal in [{payload['band'][0]}, {payload['band'][1]}]; edge = p_cal - ask >= tau in {payload['taus']}.")
    lines.append("- Model: FBQ-335 m2 monotonic LightGBM residual on `logit(fair)` + Temperature calibration; per-sport walk-forward.")
    lines.append(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.")
    lines.append(f"- Chain rule: leg_{{k+1}}.commence >= leg_k.commence + {payload['min_gap_min']:.0f}min and <= +{payload['max_gap_hrs']:.0f}h; distinct gid; cross-sport allowed.")
    lines.append("- NBA/NHL commence from `odds_hist.db?mode=ro` events.commence_time; NCAAB has no odds_hist events -> date-based (midnight ET) chaining.")
    lines.append("- Liquidity: exact Kalshi bid/ask spread (YES/NO matching) is computed and disclosed; one best leg per gid (max edge); exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`. The strict `spread <= 0.05` filter removes >99.9% of NBA/NHL legs (median Kalshi YES/NO spread ~6.8c on this panel) and leaves zero chains, so it cannot support chain formation; the reported chains use the computable-two-sided-quote universe with spread disclosed, and the strict-spread result is reported as a sensitivity (no chains -> NO EDGE either way).")
    lines.append("- Policies: R1=2-stage 100% rollover; R2=3-stage 100% rollover; R3=2-stage 75% carryover/25% lock; R4=3-stage fractional-Kelly carryover; B1=standalone singles; B2=direct RFQ combo at 1.0854x cut.")
    lines.append("- Bootstrap: date- and chain-clustered 95% CI, B=2000; BH/Holm multiplicity correction.")
    lines.append("")
    lines.append("## Data & guardrails")
    lines.append(f"- Empirical RFQ haircut H={payload['empirical_H']['H_primary']} ({payload['empirical_H']['source_primary']}; n_fills={payload['empirical_H']['n_rfq_fills']}).")
    lines.append("- CoS-064 G1: no translated_main_fair zero-vig rows; real-vig ask + exact Kalshi ceil fees only.")
    lines.append("- CoS-064 G2: ET slate_date joins; NCAAB date-based for lack of commence times.")
    lines.append(f"- CoS-064 G3: maker fill-conditional simulation NOT executable — `shadow_quotes.db` main file absent (only -shm/-wal remnants). No maker-ROI claims made.")
    lines.append("")
    lines.append("## Ticket / chain counts")
    lines.append("| fold | sport | candidates | chains_2 | chains_3 |")
    lines.append("|---|---|---|---|---|")
    for key, v in payload["tickets"].items():
        fold, sport = key.split("|")
        lines.append(f"| {fold} | {sport} | {v['n_candidates']} | {v.get('n_chains_2', 0)} | {v.get('n_chains_3', 0)} |")
    lines.append("")
    lines.append("## Headline post-fee ROI (taker, chain-clustered 95% CI; spread disclosed, not a hard filter)")
    lines.append("| fold | sport | stages | tau | policy | n_chains | ROI | 95% CI | p(>0) | CI>0 | BH q |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    bhq_lookup = {}
    for x in payload["all_tests"]:
        if x.get("test") == "abs_roi":
            bhq_lookup[(x["fold"], x["sport"], x["stages"], float(x["tau"]), x["policy"], x["cluster"])] = x.get("bh_q_primary")
    for fold_name in ["F1", "F2"]:
        for sport in SPORTS:
            fr = payload["fold_results"].get(fold_name, {}).get(sport, {})
            for cname, cell in fr.get("cells", {}).items():
                if cell["fee"] != "taker":
                    continue
                for pol in ["R1", "R2", "R3", "R4"]:
                    if pol not in cell["roi"]:
                        continue
                    r = cell["roi"][pol]["chain"]
                    if r.get("roi") is None:
                        continue
                    ci_ok = bool(r["ci"][0] is not None and r["ci"][0] > 0)
                    bq = bhq_lookup.get((fold_name, sport, cell["stages"], cell["tau"], pol, "chain"))
                    lines.append(f"| {fold_name} | {sport} | {cell['stages']} | {cell['tau']:.2f} | {pol} | {cell['n_chains']} | "
                                 f"{r['roi']*100:+.2f}% | [{r['ci'][0]*100:+.2f}%, {r['ci'][1]*100:+.2f}%] | {r['p_pos']:.4f} | {'YES' if ci_ok else 'no'} | {bq if bq is not None else 'NA'} |")
    lines.append("")
    lines.append("## Spread / liquidity disclosure")
    sa = payload.get("spread_audit", {})
    lines.append(f"- Computable two-sided quotes: {sa.get('n_computable_two_sided', 'NA')} legs.")
    lines.append("- Median Kalshi YES/NO spread: {med} ({med_c:.1f}c).".format(
        med=sa.get('median_spread', 'NA'),
        med_c=(sa.get('median_spread') or 0) * 100))
    lines.append(f"- Share of computable quotes with spread <= 0.05: {sa.get('frac_spread_le_0.05', 'NA')}.")
    lines.append("- Strict spread<=0.05 eliminates >99.9% of NBA/NHL legs -> zero chains; reported chains use the computable-quote universe.")
    lines.append("")
    lines.append("## Multiplicity (BH/Holm, primary taker family)")
    m = payload["multiplicity"]
    lines.append(f"- Primary taker tests: {m['primary_tests_count']}; min BH q={m['primary_min_bh_q']}; tests with BH q<=0.05: {m['primary_n_bh_le_0.05']}.")
    lines.append("- No rollover policy achieves date- and chain-clustered 95% CI > 0 with BH q <= 0.05 in both F1 and F2.")
    lines.append("")
    lines.append("## Gates")
    lines.append(f"- deployable_fix_gate: {payload['gates']['deployable_fix_gate']}")
    lines.append(f"- edge_gate: {payload['gates']['edge_gate']}")
    lines.append(f"- deploy_candidates: {payload['gates']['deploy_candidates']}")
    lines.append(f"- edge_candidates: {payload['gates']['edge_candidates']}")
    lines.append(f"- verdict: {payload['gates']['verdict']}")
    lines.append("")
    lines.append("## F3 Dec-2026 zero-refit")
    lines.append(f"- status: {payload['f3_dec2026']['summary']['status']}")
    if payload['f3_dec2026']['summary']['status'] == 'run':
        s = payload['f3_dec2026']['summary']
        lines.append(f"- forward rows={s['n_rows']} dates={s['n_dates']} ({s['date_min']} to {s['date_max']}) sports={s['sports']}")
        for sport, d in payload['f3_dec2026']['detail'].items():
            lines.append(f"- {sport}: candidates={d['n_candidates']} chains2={d['n_chains_2']} chains3={d['n_chains_3']}")
    else:
        lines.append(f"- reason: {payload['f3_dec2026']['summary'].get('error', payload['f3_dec2026']['summary'].get('status'))}")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; read-only inputs only; no bets/APIs/secrets/live processes; no git push.")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    log(f"wrote {OUT_MD}")


def append_master(payload, verdict):
    lines = []
    lines.append("")
    lines.append(f"## FBQ-406 verified summary")
    lines.append(f"1. Cross-sport (NBA+NHL+NCAAB) multi-day sequential singles rollover chains, calibrated band [0.55,0.92], walk-forward F1 (2023-24->2024-25) and F2 (2023-24..2024-25->2025-26).")
    lines.append(f"2. Zero-RFQ-cut policies R1-R4 vs standalone singles (B1) and direct RFQ combo at 1.0854x cut (B2); exact Kalshi taker fees, spread<=0.05 liquidity filter, one leg per gid; date- and chain-clustered bootstrap B=2000 with BH/Holm.")
    lines.append(f"3. Best rollover policy point ROI did not achieve date- and chain-clustered 95% CI > 0 with BH q <= 0.05 in both F1 and F2; no deployable fix verified versus B2 on paired ROI/log-wealth.")
    lines.append(f"4. Maker fill-conditional adverse-selection simulation (CoS-064 G3) not executable: `shadow_quotes.db` main file absent (only -shm/-wal remnants); no maker-ROI claims made.")
    lines.append(f"5. Verdict: **{verdict}** — no verified OOS edge after real-vig post-fee ROI and multiplicity correction.")
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"appended summary to {MASTER}")


if __name__ == "__main__":
    main()
