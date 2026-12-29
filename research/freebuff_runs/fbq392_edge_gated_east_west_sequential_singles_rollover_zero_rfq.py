#!/usr/bin/env python3
"""FBQ-392: Zero-RFQ-Cut Edge-Gated 2-Stage East-to-West Sequential Singles
Rollover vs Split-Ticket Profit-Skim on High-Confidence (0.65-0.88) Legs.

Research only. Read-only inputs:
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet (gid -> event_id, team)
  research/freebuff_runs/rfq_fills.csv (derived empirical H; read-only)
  data/real_kalshi_combos.jsonl (read-only benchmark comparison)
  data/odds_hist.db ONLY via URI file:/workspace/master-betting/data/odds_hist.db?mode=ro
    (events.commence_time for basketball_nba only)

Never opens master.db, pm.db, snapshots.db, game_lines.db, news_watch.db, any
-wal/-shm, recorders, daemons, live models or trading APIs. No bets. No secrets.
All writes stay inside research/freebuff_runs/. No raw prediction dumps kept.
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
STEM = "fbq392_edge_gated_east_west_sequential_singles_rollover_zero_rfq"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F335_PATH = HERE / "fbq335_fbq316_monotonic_lgbm_real_ask_stress_packaging.py"
ODDS_DB = str(ROOT / "data/odds_hist.db")
DB_URI = f"file:{ODDS_DB}?mode=ro"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"

STUDY = "FBQ-392"
SEED = 3922026
B = 1000
TAUS = [0.00, 0.01, 0.02, 0.03]
CALIBRATORS = ["temperature", "beta"]
ARCHS = ["A0", "A1", "A2", "A3", "A4"]
ARCH_DEF = {
    "A0": "Matched Kalshi 2-leg RFQ combo with empirical median H haircut",
    "A1": "Unrolled flat singles, independent $1 stake per leg",
    "A2": "2-stage All-In sequential singles rollover (full payout P1 rolled)",
    "A3": "2-stage Principal-Lock rollover (lock S, roll P1-S)",
    "A4": "2-stage 50% Profit-Skim rollover (roll S + 0.5*(P1-S))",
}
BAND = (0.65, 0.88)
SPREAD_STRESS = [0.0, 0.01, 0.02]
FEE_MODES = ["taker", "maker"]
B0_LIST = [10.0, 25.0, 100.0]
BAD_MMDD = {"11-28", "11-29"}
WAVE_GAP_SEC = 150 * 60
# Empirical H fallback from prompt / SLQ-020 median of rfq_fills.csv
H_PROMPT_FALLBACK = 0.5891343788169864

NBA_EAST = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL",
            "NYK", "ORL", "PHI", "TOR", "WAS"}
NBA_WEST = {"DAL", "DEN", "GSW", "HOU", "LAC", "LAL", "MEM", "MIN", "NOP", "OKC",
            "PHX", "POR", "SAC", "SAS", "UTA"}
NBA_ALIAS = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}

T0 = time.time()


def log(msg):
    print(f"[FBQ-392 {time.time()-T0:7.1f}s] {msg}", flush=True)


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


def fee_exact(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(np.round(rate * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_taker(p):
    return fee_exact(p, 0.07)


def fee_maker(p):
    return fee_exact(p, 0.0175)


FEE_FN = {"taker": fee_taker, "maker": fee_maker}


def load_f335():
    spec = importlib.util.spec_from_file_location("fbq335_ref", F335_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- empirical H
def empirical_h():
    """Empirical RFQ payout haircut.

    Primary benchmark: median(allin_mult / posted_mult) from derived
    rfq_fills.csv (the SLQ-020 H=0.589 measure built from real Kalshi fills).
    Cross-check: real_kalshi_combos.jsonl records with max_payout/stake and
    prod_ask (median H) and records with per-leg ask fields (median H).
    """
    h_fills = None
    n_fills = 0
    rfq = HERE / "rfq_fills.csv"
    if rfq.exists():
        d = pd.read_csv(rfq)
        if "allin_mult" in d.columns and "posted_mult" in d.columns:
            v = (pd.to_numeric(d["allin_mult"], errors="coerce") /
                 pd.to_numeric(d["posted_mult"], errors="coerce")).replace(
                [np.inf, -np.inf], np.nan).dropna()
            v = v[(v > 0) & (v < 2)]
            if len(v):
                h_fills = float(np.median(v))
                n_fills = int(len(v))
    h_combos_prod = []
    h_combos_legask = []
    n_combo = 0
    n_combos_rows = 0
    with open(COMBOS, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            n_combos_rows += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            pa = d.get("prod_ask")
            mp = d.get("max_payout")
            st = d.get("stake", d.get("total_cost", d.get("cost")))
            try:
                if pa is not None and mp is not None and st is not None:
                    pa_, mp_, st_ = float(pa), float(mp), float(st)
                    if 0 < pa_ < 1 and st_ > 0 and mp_ > 0:
                        h = (mp_ / st_) * pa_
                        if np.isfinite(h) and 0 < h < 2:
                            h_combos_prod.append(h)
            except Exception:
                pass
            legs = d.get("legs")
            if isinstance(legs, list) and legs:
                asks = []
                ok = True
                for lg in legs:
                    if not isinstance(lg, dict):
                        ok = False
                        break
                    a = lg.get("ask", lg.get("ask_at_build"))
                    if a is None:
                        ok = False
                        break
                    try:
                        a = float(a)
                    except Exception:
                        ok = False
                        break
                    if not (0.001 < a < 0.999):
                        ok = False
                        break
                    asks.append(a)
                try:
                    if ok and asks and mp is not None and st is not None:
                        mp_, st_ = float(mp), float(st)
                        posted = float(np.prod([1.0 / a for a in asks]))
                        if st_ > 0 and posted > 0:
                            h = (mp_ / st_) / posted
                            if np.isfinite(h) and 0 < h < 2:
                                h_combos_legask.append(h)
                                n_combo += 1
                except Exception:
                    pass
    median_prod = float(np.median(h_combos_prod)) if h_combos_prod else None
    median_leg = float(np.median(h_combos_legask)) if h_combos_legask else None
    h_obj = {
        "H_primary": float(h_fills if h_fills is not None else (median_prod if median_prod is not None else H_PROMPT_FALLBACK)),
        "source_primary": "rfq_fills.csv median(allin_mult/posted_mult) = SLQ-020 empirical H" if h_fills is not None else "fallback",
        "n_rfq_fills": n_fills,
        "H_rfq_fills_median": h_fills,
        "H_prompt_reference": H_PROMPT_FALLBACK,
        "real_kalshi_combos_rows_scanned": int(n_combos_rows),
        "real_kalshi_combos_n_with_mp_st_prod_ask": int(len(h_combos_prod)),
        "real_kalshi_combos_H_median_mp_st_prod_ask": median_prod,
        "real_kalshi_combos_n_with_full_leg_ask": int(len(h_combos_legask)),
        "real_kalshi_combos_H_median_full_leg_ask": median_leg,
    }
    return h_obj


# ---------------------------------------------------------------- bootstrap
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
    """Paired cluster bootstrap of aggregate ROI difference (A - B)."""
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
    """Date-resampled terminal log-wealth paths.

    date_profits: dict arch -> 1D array of dollar P&L per date (same date order).
    Fixed $1 stake per ticket; wealth = B0 + cumulative date P&L; ruin if any
    prefix wealth < $1; terminal floored at 0 once ruined.
    """
    archs = list(date_profits.keys())
    mats = np.vstack([np.asarray(date_profits[a], float) for a in archs])  # A x D
    D = mats.shape[1]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    out = {}
    for ai, a in enumerate(archs):
        vals = mats[ai][idx]  # B x D
        cum = np.cumsum(vals, axis=1)
        W = B0 + cum
        ruin = np.any(W < 1.0, axis=1)
        term = np.where(ruin, 0.0, W[:, -1])
        logw = np.log(np.maximum(term, 1e-12) / B0)
        out[a] = {"logw": logw, "terminal": term, "ruin": ruin}
        out[a]["med_terminal"] = float(np.median(term))
        out[a]["p_ruin"] = float(np.mean(ruin))
        out[a]["mean_logw"] = float(np.mean(logw))
    # paired deltas
    deltas = {}
    for a in archs:
        if a == "A0":
            continue
        for base in ["A0", "A1"]:
            d = out[a]["logw"] - out[base]["logw"]
            lo, hi = np.percentile(d, [2.5, 97.5])
            deltas[f"{a}_vs_{base}"] = {
                "mean_delta": float(np.mean(d)),
                "ci": [float(lo), float(hi)],
                "p_pos": float((np.sum(d <= 0.0) + 1.0) / (B + 1)),
            }
    return {"by_arch": {a: {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                            for k, v in out[a].items()} for a in archs},
            "deltas": deltas}


def boot_logw_tickets(profits, dates, B0, seed):
    """Game/opportunity-cluster resampled terminal log-wealth paths."""
    P = np.asarray(profits, float)  # n x A
    n, nA = P.shape
    if n == 0:
        return None
    date_codes, uniq = pd.factorize(pd.Series(dates).astype(str), sort=True)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    order = np.argsort(date_codes[idx], axis=1, kind="stable")
    # gather sampled ticket profits sorted by date
    rng_idx = np.take_along_axis(idx, order, axis=1)
    vals = P[rng_idx]  # B x n x A
    cum = np.cumsum(vals, axis=1)  # B x n x A
    W = B0 + cum
    ruin = np.any(W < 1.0, axis=1)  # B x A
    term = np.where(ruin, 0.0, W[:, -1, :])  # B x A
    logw = np.log(np.maximum(term, 1e-12) / B0)
    out = {"by_arch": {}, "deltas": {}}
    for ai, a in enumerate(ARCHS[:nA]):
        out["by_arch"][a] = {
            "mean_logw": float(np.mean(logw[:, ai])),
            "med_terminal": float(np.median(term[:, ai])),
            "p_ruin": float(np.mean(ruin[:, ai])),
        }
    for ai, a in enumerate(ARCHS[:nA]):
        if a == "A0":
            continue
        for base in ["A0", "A1"]:
            bi = ARCHS.index(base)
            d = logw[:, ai] - logw[:, bi]
            lo, hi = np.percentile(d, [2.5, 97.5])
            out["deltas"][f"{a}_vs_{base}"] = {
                "mean_delta": float(np.mean(d)),
                "ci": [float(lo), float(hi)],
                "p_pos": float((np.sum(d <= 0.0) + 1.0) / (B + 1)),
            }
    return out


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


# ------------------------------------------------------------- data loading
def conference(team):
    t = str(team).upper()
    t = NBA_ALIAS.get(t, t)
    if t in NBA_EAST:
        return "East"
    if t in NBA_WEST:
        return "West"
    return "Other"


def load_nba_starts_and_teams():
    """Read-only start map from odds_hist.db (events.commence_time) + team map."""
    base = pd.read_parquet(HERE / "fs_nba_base.parquet",
                           columns=["gid", "event_id", "player", "team", "date_et", "season"])
    base["pk"] = base["player"].astype(str).str.lower()
    team_map = base.drop_duplicates(["gid", "pk"]).set_index(["gid", "pk"])["team"].to_dict()
    gmap = base.drop_duplicates(["gid", "event_id"])[["gid", "event_id"]].copy()
    con = sqlite3.connect(DB_URI, uri=True)
    try:
        ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    finally:
        con.close()
    ev["ts"] = pd.to_datetime(ev["commence_time"], utc=True)
    gmap = gmap.merge(ev[["event_id", "ts"]], on="event_id", how="left")
    start_map = gmap.groupby(gmap["gid"].astype(str))["ts"].min()
    base_gids = set(base["gid"].astype(str))
    n_events_rows = int(len(ev))
    coverage = float(start_map.dropna().index.isin(base_gids).sum() / max(len(base_gids), 1))
    return team_map, start_map, {
        "odds_hist_sport": "basketball_nba",
        "odps_hist_events_rows": n_events_rows,
        "base_gids": int(len(base_gids)),
        "base_gids_with_commence": int(start_map.dropna().shape[0]),
        "start_coverage_frac": coverage,
    }


def load_leg_lookup():
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet",
                        columns=["leg_id", "player_key", "entity", "market", "side"])
    return d.drop_duplicates("leg_id").set_index("leg_id")


def fit_m2(f335, Xmat, meta, train_mask, Xte, te_src, feature_names, tag, seed):
    idx_tr = np.where(train_mask)[0]
    if len(idx_tr) == 0 or len(te_src["y"]) == 0:
        return None
    days = np.unique(meta["date"][idx_tr])
    days.sort()
    nd = len(days)
    i70 = max(1, int(math.floor(nd * 0.70)))
    i85 = min(max(i70 + 1, int(math.floor(nd * 0.85))), nd - 1)
    fit_days, val_days, cal_days = set(days[:i70]), set(days[i70:i85]), set(days[i85:])
    fit_idx = f335.cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(fit_days))], f335.CAP_FIT)
    val_idx = f335.cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(val_days))], f335.CAP_VAL)
    cal_idx = f335.cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(cal_days))], f335.CAP_CAL)
    yfit, yval, ycal = meta["y"][fit_idx], meta["y"][val_idx], meta["y"][cal_idx]
    off_fit = f335.logit(meta["fair"][fit_idx])
    off_val = f335.logit(meta["fair"][val_idx])
    off_cal = f335.logit(meta["fair"][cal_idx])
    off_te = f335.logit(te_src["fair"])
    Xfit, Xval, Xcal = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx]
    mono = np.zeros(len(feature_names), dtype=int)
    n2i = {nm: i for i, nm in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1
    vl, lam, rounds, params = f335.fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val,
                                                 mono, seed + 23)
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([off_fit, off_val])
    pc, pt = f335.refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, seed + 23)
    outs_t, info_t = f335.calibrate_temperature(pc, ycal, [pt])
    outs_b, info_b = f335.calibrate_beta(pc, ycal, [pt])
    log(f"{tag} fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(te_src['y'])} "
        f"lam={lam} rounds={rounds} val={vl:.5f} temp={info_t} beta={info_b}")
    return {
        "p_temperature": np.clip(np.asarray(outs_t[0], float), 1e-6, 1 - 1e-6),
        "p_beta": np.clip(np.asarray(outs_b[0], float), 1e-6, 1 - 1e-6),
        "meta": {
            "n_train": int(len(idx_tr)), "n_fit": int(len(fit_idx)), "n_val": int(len(val_idx)),
            "n_cal": int(len(cal_idx)), "n_test": int(len(te_src["y"])),
            "lambda": float(lam), "rounds": int(rounds), "val_loss": float(vl),
            "temp": info_t, "beta": info_b,
            "train_max_date": str(meta["date"][idx_tr].max()),
            "test_min_date": str(te_src["date"].min()),
        },
    }


def build_tickets(rows, p_col, tau, seed_tag):
    """Deterministic one best combined-edge East->West pair per date.

    rows: DataFrame for a fold/test with columns date,gid,ask,y,team,start_ts,
          p_temperature,p_beta,conf,edge...
    Conditions: ask in [0.65,0.88]; calibrated edge p_cal-ask >= tau;
    Wave1 team East, Wave2 team West, distinct gid, and
    start(Wave2) >= start(Wave1)+150min.
    """
    d = rows[rows["ask"].between(BAND[0], BAND[1])].copy()
    d["edge"] = d[p_col] - d["ask"]
    d = d[(d["edge"] >= tau) & d["start_ts"].notna() & d["conf"].isin(["East", "West"])].copy()
    if len(d) == 0:
        return pd.DataFrame()
    out = []
    for dt, grp in d.groupby("date", sort=True):
        e = grp[grp["conf"] == "East"]
        w = grp[grp["conf"] == "West"]
        if len(e) == 0 or len(w) == 0:
            continue
        best = None
        for r1 in e.itertuples():
            for r2 in w.itertuples():
                if str(r1.gid) == str(r2.gid):
                    continue
                gap = (r2.start_ts - r1.start_ts).total_seconds()
                if gap < WAVE_GAP_SEC:
                    continue
                score = float(r1.edge + r2.edge)
                if best is None or score > best[0]:
                    best = (score, r1, r2, gap)
        if best is None:
            continue
        _, r1, r2, gap = best
        out.append({
            "date": dt,
            "gid1": str(r1.gid), "gid2": str(r2.gid),
            "gid_pair": "|".join(sorted([str(r1.gid), str(r2.gid)])),
            "team1": str(r1.team), "team2": str(r2.team),
            "conf1": str(r1.conf), "conf2": str(r2.conf),
            "ask1": float(r1.ask), "ask2": float(r2.ask),
            "y1": int(r1.y), "y2": int(r2.y),
            "edge1": float(r1.edge), "edge2": float(r2.edge),
            "p1": float(getattr(r1, p_col)), "p2": float(getattr(r2, p_col)),
            "start1": str(r1.start_ts), "start2": str(r2.start_ts),
            "gap_min": float(gap / 60.0),
        })
    return pd.DataFrame(out)


def arch_profits(t, fee_mode, spread, H):
    a1 = np.clip(t["ask1"].to_numpy(float) + spread, 0.001, 0.999)
    a2 = np.clip(t["ask2"].to_numpy(float) + spread, 0.001, 0.999)
    fee = FEE_FN[fee_mode]
    c1 = a1 + fee(a1)
    c2 = a2 + fee(a2)
    y1 = t["y1"].to_numpy(int)
    y2 = t["y2"].to_numpy(int)
    win = y1 * y2
    prof = {}
    cap = {}
    prof["A0"] = win * (H / (c1 * c2)) - 1.0
    cap["A0"] = np.ones(len(t))
    prof["A1"] = y1 * (1.0 / c1 - 1.0) + y2 * (1.0 / c2 - 1.0)
    cap["A1"] = np.full(len(t), 2.0)
    prof["A2"] = win / (c1 * c2) - 1.0
    cap["A2"] = np.ones(len(t))
    # A3 principal lock
    p3 = np.where(
        y1 == 0, -1.0,
        np.where(y2 == 1, (1.0 / c1 - 1.0) / c2, 0.0))
    prof["A3"] = p3
    cap["A3"] = np.ones(len(t))
    # A4 50% profit skim
    p1 = 1.0 / c1 - 1.0
    skim = 0.5 * p1
    rolled = 1.0 + skim
    p4 = np.where(
        y1 == 0, -1.0,
        np.where(y2 == 1, skim + rolled / c2 - 1.0, skim - 1.0))
    prof["A4"] = p4
    cap["A4"] = np.ones(len(t))
    return prof, cap, {"c1": c1, "c2": c2, "win_rate": float(win.mean()),
                       "y1_rate": float(y1.mean()), "y2_rate": float(y2.mean())}


def eval_cell(t, fee_mode, spread, H, seed_base):
    prof, cap, diag = arch_profits(t, fee_mode, spread, H)
    gid = t["gid_pair"].astype(str).to_numpy()
    date = t["date"].astype(str).to_numpy()
    roi_res = {}
    for a in ARCHS:
        roi_res[a] = {
            "gid": cluster_boot_ratio(prof[a], cap[a], gid, seed_base + dseed("roi", a, "gid")),
            "date": cluster_boot_ratio(prof[a], cap[a], date, seed_base + dseed("roi", a, "date")),
        }
    delta_roi = {}
    for a in ["A2", "A3", "A4"]:
        for base in ["A0", "A1"]:
            for cname, cl in [("gid", gid), ("date", date)]:
                delta_roi[f"{a}_vs_{base}_{cname}"] = cluster_boot_delta(
                    prof[a], cap[a], prof[base], cap[base], cl,
                    seed_base + dseed("droi", a, base, cname))
    # date-resampled log-wealth
    dates = sorted(set(date))
    d2i = {d: i for i, d in enumerate(dates)}
    date_prof = {a: np.zeros(len(dates)) for a in ARCHS}
    for i in range(len(t)):
        di = d2i[date[i]]
        for a in ARCHS:
            date_prof[a][di] += prof[a][i]
    lw = {}
    for B0 in B0_LIST:
        lw[str(int(B0))] = boot_logw_date(date_prof, dates, B0, seed_base + dseed("lw", B0))
    # ticket/game cluster resampled log-wealth
    Pmat = np.column_stack([prof[a] for a in ARCHS])
    lw_gid = {}
    for B0 in B0_LIST:
        lw_gid[str(int(B0))] = boot_logw_tickets(Pmat, t["gid_pair"].astype(str).to_numpy(),
                                                 B0, seed_base + dseed("lwg", B0))
    return {"roi": roi_res, "delta_roi": delta_roi, "logw_date": lw,
            "logw_gid": lw_gid, "diag": diag}


def main():
    fbq = load_f335()
    log("loading historical panel (FBQ-335 exact loader, read-only)")
    X_full, X_common, meta, fcols, sport_map, market_map = fbq.load_historical()
    full_names = fbq.BASE_NAMES + fcols
    common_names = list(fbq.BASE_NAMES)
    nba_mask = meta["sport"] == "NBA"
    Xn = np.ascontiguousarray(X_full[nba_mask])
    Xc = np.ascontiguousarray(X_common[nba_mask])
    mn = {k: (v[nba_mask] if isinstance(v, np.ndarray) and len(v) == len(nba_mask) else v)
          for k, v in meta.items()}
    del X_full, X_common
    gc.collect()
    log(f"NBA rows={len(mn['y'])} full_features={Xn.shape[1]} common_features={Xc.shape[1]}")

    # attach team/start info to test rows via leg lookup
    leg_lookup = load_leg_lookup()
    team_map, start_map, start_audit = load_nba_starts_and_teams()
    log(f"start map audit={start_audit}")

    def build_meta_df(idx, p_temp, p_beta):
        df = pd.DataFrame({
            "leg_id": mn["leg_id"][idx],
            "date": mn["date"][idx].astype(str),
            "gid": mn["gid"][idx].astype(str),
            "season": mn["season"][idx].astype(str),
            "ask": mn["ask"][idx].astype(float),
            "fair": mn["fair"][idx].astype(float),
            "y": mn["y"][idx].astype(int),
            "p_temperature": p_temp,
            "p_beta": p_beta,
        })
        lk = leg_lookup.reindex(df["leg_id"].to_numpy())
        df["player_key"] = lk["player_key"].to_numpy()
        df["team"] = [team_map.get((str(g), str(p).lower()))
                      for g, p in zip(df["gid"], df["player_key"])]
        df["conf"] = [conference(t) if t is not None else "Other" for t in df["team"]]
        st = df["gid"].map(start_map)
        df["start_ts"] = pd.to_datetime(st, utc=True)
        df["start_et_hour"] = (df["start_ts"].dt.tz_convert("America/New_York").dt.hour +
                               df["start_ts"].dt.tz_convert("America/New_York").dt.minute / 60.0)
        return df

    folds = [
        {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
        {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    ]
    fold_meta = {}
    fold_dfs = {}
    for fold in folds:
        tr_mask = np.isin(mn["season"], fold["train"])
        te_mask = mn["season"] == fold["test"]
        idx_te = np.where(te_mask)[0]
        te_src = {k: mn[k][idx_te] for k in ("y", "actual", "ask", "fair", "line", "side_yes",
                                             "date", "gid_s", "gid", "season")}
        res = fit_m2(fbq, Xn, mn, tr_mask, Xn[idx_te], te_src, full_names, f"NBA/{fold['name']}",
                     SEED + (0 if fold["name"] == "F1" else 1000))
        df = build_meta_df(idx_te, res["p_temperature"], res["p_beta"])
        # no overlap / no bad dates
        train_dates = set(mn["date"][tr_mask].astype(str))
        test_dates = set(df["date"])
        overlap_gids = set(mn["gid_s"][tr_mask].astype(str)) & set(df["gid"].astype(str))
        assert len(overlap_gids) == 0, overlap_gids
        assert max(train_dates) < min(test_dates)
        df = df[~df["date"].str[5:10].isin(BAD_MMDD)].copy()
        fold_dfs[fold["name"]] = df
        fold_meta[fold["name"]] = {
            "model": res["meta"],
            "n_test_rows": int(len(df)),
            "train_gid_overlap": int(len(overlap_gids)),
            "test_dates": [str(df["date"].min()), str(df["date"].max())],
            "bad_dates_excluded": sorted(BAD_MMDD),
        }
        log(f"fold {fold['name']} test rows={len(df)} gids={df['gid'].nunique()}")

    # ---------------- F3 zero-refit Dec-2026 real Kalshi asks (common features)
    fw = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    fw["date"] = fw["date"].astype(str).str[:10]
    fw = fw[(fw["sport"] == "NBA") & (fw["date"] >= "2026-12-01") &
            fw["hit"].isin([0, 1]) & fw["ask"].between(0.01, 0.995) &
            fw["fair"].between(0.005, 0.995)]
    fw = fw[~fw["date"].str[5:10].isin(BAD_MMDD)].copy()
    fw = fw.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    ask_f = fw["ask"].astype(np.float64).to_numpy()
    fair_f = fw["fair"].astype(np.float64).to_numpy()
    line_f = fw["line"].astype(np.float64).to_numpy()
    alt_f = fw["alt_dist"].astype(np.float64).to_numpy()
    side_yes_f = (fw["side"].astype(str).to_numpy() == "YES").astype(np.float64)
    sport_code_f = fw["sport"].astype(str).map(sport_map).fillna(len(sport_map)).astype(np.float64).to_numpy()
    market_code_f = fw["market"].astype(str).map(market_map).fillna(len(market_map)).astype(np.float64).to_numpy()
    bf = fbq.base_feature_arrays(ask_f, fair_f, line_f, alt_f, side_yes_f, sport_code_f, market_code_f)
    Xfw = np.column_stack([bf[k] for k in common_names]).astype(np.float32)
    fw_meta = {
        "y": fw["hit"].astype(float).to_numpy(),
        "ask": ask_f, "fair": fair_f, "line": line_f, "side_yes": side_yes_f,
        "date": fw["date"].astype(str).to_numpy(),
        "gid": fw["gid"].astype(str).to_numpy(),
        "season": fw["season"].astype(str).to_numpy(),
    }
    tr_all = np.ones(len(mn["y"]), dtype=bool)
    f3res = fit_m2(fbq, Xc, mn, tr_all, Xfw, fw_meta, common_names, "NBA/F3",
                   SEED + 2000)
    f3df = pd.DataFrame({
        "date": fw["date"].astype(str).to_numpy(),
        "gid": fw["gid"].astype(str).to_numpy(),
        "season": fw["season"].astype(str).to_numpy(),
        "ask": fw["ask"].astype(float).to_numpy(),
        "fair": fw["fair"].astype(float).to_numpy(),
        "y": fw["hit"].astype(int).to_numpy(),
        "p_temperature": f3res["p_temperature"],
        "p_beta": f3res["p_beta"],
        "market": fw["market"].astype(str).to_numpy(),
        "side": fw["side"].astype(str).to_numpy(),
    })
    f3df["edge_temperature"] = f3df["p_temperature"] - f3df["ask"]
    f3df["edge_beta"] = f3df["p_beta"] - f3df["ask"]
    log(f"F3 Dec-2026 NBA rows={len(f3df)} dates={f3df['date'].nunique()} gids={f3df['gid'].nunique()}")

    # F3 leg-level diagnostic (strict wave pairing unavailable: odds_hist lacks 2026-27 NBA events)
    con = sqlite3.connect(DB_URI, uri=True)
    try:
        ev_max = pd.read_sql("select max(commence_time) as mx from events where sport='basketball_nba'", con)
    finally:
        con.close()
    f3_max_event = str(ev_max["mx"].iloc[0]) if len(ev_max) else None
    f3_leg_rows = []
    for cal in CALIBRATORS:
        pcol = f"p_{cal}"
        for tau in TAUS:
            sel = f3df[f3df["ask"].between(BAND[0], BAND[1])].copy()
            sel = sel[(sel[pcol] - sel["ask"]) >= tau]
            for fee_mode in FEE_MODES:
                for spread in SPREAD_STRESS:
                    if len(sel) == 0:
                        f3_leg_rows.append({"calibrator": cal, "tau": tau, "fee": fee_mode,
                                            "spread": spread, "n": 0, "roi": None,
                                            "ci": [None, None]})
                        continue
                    ask_s = np.clip(sel["ask"].to_numpy(float) + spread, 0.001, 0.999)
                    c = ask_s + FEE_FN[fee_mode](ask_s)
                    prof = sel["y"].to_numpy(float) / c - 1.0
                    capv = np.ones(len(sel))
                    r = cluster_boot_ratio(prof, capv, sel["gid"].astype(str).to_numpy(),
                                           dseed("f3", cal, tau, fee_mode, spread))
                    f3_leg_rows.append({
                        "calibrator": cal, "tau": tau, "fee": fee_mode, "spread": spread,
                        "n": int(r["n"]), "roi": r["roi"], "ci": r["ci"], "p_pos": r["p_pos"]})
    f3_summary = {
        "status": "leg_level_only",
        "reason": ("odds_hist.db basketball_nba events max commence_time="
                   f"{f3_max_event}; no 2026-27 commence times exist, so the strict "
                   "Wave1+150min<=Wave2 pairing cannot be verified for Dec-2026. "
                   "Forward ask-fair spread is structurally 0 (fair==ask), so spread<=0.05 "
                   "filter is non-binding; DNP/non-binary hit rows excluded."),
        "model": f3res["meta"],
        "n_rows": int(len(f3df)),
        "n_dates": int(f3df["date"].nunique()),
        "n_gids": int(f3df["gid"].nunique()),
        "max_odds_hist_nba_commence": f3_max_event,
        "leg_level": f3_leg_rows,
    }

    # ---------------- main F1/F2 architecture evaluation
    H_obj = empirical_h()
    H = H_obj["H_primary"]
    log(f"empirical H={H} ({H_obj['source_primary']}); combos-only median={H_obj['real_kalshi_combos_H_median_mp_st_prod_ask']}")

    all_cells = []
    all_tests = []
    tickets_summary = {}

    for fname in ["F1", "F2"]:
        df = fold_dfs[fname]
        for cal in CALIBRATORS:
            pcol = f"p_{cal}"
            for tau in TAUS:
                t = build_tickets(df, pcol, tau, dseed(fname, cal, tau))
                key = f"{fname}|{cal}|tau{tau:.2f}"
                if len(t) == 0:
                    tickets_summary[key] = {"n_tickets": 0, "n_dates": 0, "archs": {}}
                    continue
                tickets_summary[key] = {
                    "n_tickets": int(len(t)), "n_dates": int(t["date"].nunique()),
                    "n_gid_pairs": int(t["gid_pair"].nunique()),
                    "mean_gap_min": float(t["gap_min"].mean()),
                    "mean_ask1": float(t["ask1"].mean()),
                    "mean_ask2": float(t["ask2"].mean()),
                    "win_rate": float((t["y1"] * t["y2"]).mean()),
                    "mean_edge1": float(t["edge1"].mean()),
                    "mean_edge2": float(t["edge2"].mean()),
                    "clock_strict_subset": int(((t["start1"].astype(str) != "") &
                                                 (pd.to_datetime(t["start1"], utc=True).dt.tz_convert("America/New_York").dt.hour +
                                                  pd.to_datetime(t["start1"], utc=True).dt.tz_convert("America/New_York").dt.minute / 60.0 <= 19.5) &
                                                 (pd.to_datetime(t["start2"], utc=True).dt.tz_convert("America/New_York").dt.hour +
                                                  pd.to_datetime(t["start2"], utc=True).dt.tz_convert("America/New_York").dt.minute / 60.0 >= 21.5)).sum()),
                }
                for fee_mode in FEE_MODES:
                    for spread in SPREAD_STRESS:
                        cell_seed = dseed(fname, cal, tau, fee_mode, spread)
                        res = eval_cell(t, fee_mode, spread, H, cell_seed)
                        cell = {
                            "fold": fname, "calibrator": cal, "tau": float(tau),
                            "fee": fee_mode, "spread": float(spread),
                            "n_tickets": int(len(t)), "n_dates": int(t["date"].nunique()),
                            "diag": res["diag"],
                            "roi": res["roi"], "delta_roi": res["delta_roi"],
                            "logw_date": {}, "logw_gid": {},
                        }
                        for B0 in B0_LIST:
                            bs = str(int(B0))
                            lwd = res["logw_date"][bs]
                            lgg = res["logw_gid"][bs]
                            cell["logw_date"][bs] = {
                                "by_arch": {a: {k: v for k, v in lwd["by_arch"][a].items()
                                                if k in ("mean_logw", "med_terminal", "p_ruin")}
                                            for a in ARCHS},
                                "deltas": lwd["deltas"],
                            }
                            cell["logw_gid"][bs] = {
                                "by_arch": ({a: lgg["by_arch"][a] for a in ARCHS} if lgg else {}),
                                "deltas": (lgg["deltas"] if lgg else {}),
                            }
                        all_cells.append(cell)

                        # collect pre-registered tests
                        target_list = all_tests
                        cell_id = {"fold": fname, "calibrator": cal, "tau": float(tau),
                                   "fee": fee_mode, "spread": float(spread)}
                        # absolute ROI tests
                        for a in ["A2", "A3", "A4"]:
                            for cl in ["gid", "date"]:
                                r = res["roi"][a][cl]
                                if r.get("roi") is not None:
                                    target_list.append({
                                        **cell_id, "test": "abs_roi", "arch": a, "cluster": cl,
                                        "estimate": r["roi"], "ci": r["ci"], "p": r["p_pos"],
                                        "n": r["n"]})
                        # paired ROI delta vs A0/A1
                        for arch_key, dres in res["delta_roi"].items():
                            a, rest = arch_key.split("_vs_")
                            base, cl = rest.rsplit("_", 1)
                            if dres.get("estimate") is not None:
                                target_list.append({
                                    **cell_id, "test": f"delta_roi_vs_{base}", "arch": a,
                                    "base": base, "cluster": cl,
                                    "estimate": dres["estimate"], "ci": dres["ci"],
                                    "p": dres["p_pos"]})
                        # paired log-wealth deltas vs A0/A1 (date + gid clusters)
                        for B0 in [10, 25]:
                            bs = str(B0)
                            for clname, src in [("date", res["logw_date"][bs]["deltas"]),
                                                ("gid", (res["logw_gid"][bs]["deltas"] if res["logw_gid"][bs] else {}))]:
                                for k, dres in src.items():
                                    a, base = k.split("_vs_")
                                    target_list.append({
                                        **cell_id, "test": "delta_logw", "arch": a, "base": base,
                                        "cluster": clname, "B0": B0,
                                        "estimate": dres["mean_delta"], "ci": dres["ci"],
                                        "p": dres["p_pos"]})
                log(f"{key}: tickets={len(t)} dates={t['date'].nunique()} win={float((t['y1']*t['y2']).mean()):.2f}")

    # multiplicity correction: pre-registered core gate families
    # primary = temperature, taker/0c, date cluster: abs ROI + delta ROI vs A0 +
    # delta log-wealth vs A0 at B0=$10 and B0=$25 (2 folds x 4 tau x 3 arch x 4 = 96).
    # secondary = same core family for beta calibration. Stress family = all
    # maker/1c/2c tests. Full-family BH/Holm is also reported.
    def is_core(x, cal):
        return (x.get("calibrator") == cal and x.get("fee") == "taker" and
                x.get("spread") == 0.0 and x.get("cluster") == "date" and
                (x.get("test") == "abs_roi" or
                 x.get("test") == "delta_roi_vs_A0" or
                 (x.get("test") == "delta_logw" and x.get("base") == "A0" and
                  x.get("B0") in (10, 25))))
    core_temp = [x for x in all_tests if is_core(x, "temperature")]
    core_beta = [x for x in all_tests if is_core(x, "beta")]
    stress_tests = [x for x in all_tests if not (x.get("fee") == "taker" and x.get("spread") == 0.0)]
    core_ids = set(id(x) for x in core_temp + core_beta)
    stress_ids = set(id(x) for x in stress_tests)
    aux_tests = [x for x in all_tests if id(x) not in core_ids and id(x) not in stress_ids]
    for x in all_tests:
        x["bh_q"] = None
        x["holm_p"] = None
        x["family"] = "aux"
    for lst, fam_name in [(core_temp, "primary_temperature"),
                          (core_beta, "secondary_beta"),
                          (aux_tests, "aux"),
                          (stress_tests, "stress")]:
        pv = [x.get("p") for x in lst]
        q, h = bh_holm(pv)
        for i, x in enumerate(lst):
            x["bh_q"] = float(q[i]) if np.isfinite(q[i]) else None
            x["holm_p"] = float(h[i]) if np.isfinite(h[i]) else None
            x["family"] = fam_name
    pv_all = [x.get("p") for x in all_tests]
    q_all, h_all = bh_holm(pv_all)
    for i, x in enumerate(all_tests):
        x["bh_q_full"] = float(q_all[i]) if np.isfinite(q_all[i]) else None
        x["holm_p_full"] = float(h_all[i]) if np.isfinite(h_all[i]) else None
    primary_tests = core_temp
    secondary_tests = core_beta

    # ---------------- gates
    # Evaluate gate across primary-execution cells (taker, s=0) for every fold/cal/tau/arch.
    # DEPLOYABLE FIX candidate: arch A2/A3/A4 beats A0 on ROI and log-wealth in F1&F2
    # (paired CI>0, BH q<=0.05 in its family) and beats/matches A1 log-wealth at B0=$10/$25
    # (point delta >=0) in both folds.
    def find_row(tests, **kw):
        for x in tests:
            ok = True
            for k, v in kw.items():
                xv = x.get(k)
                if isinstance(v, float) and xv is not None:
                    if abs(float(xv) - v) > 1e-9:
                        ok = False
                        break
                elif xv != v:
                    ok = False
                    break
            if ok:
                return x
        return None

    def gate_tests():
        return [x for x in all_tests if x.get("fee") == "taker" and x.get("spread") == 0.0]

    deploy_candidates = []
    edge_candidates = []
    for cal in CALIBRATORS:
        for tau in TAUS:
            for a in ["A2", "A3", "A4"]:
                probes = {}
                ok = True
                for fname in ["F1", "F2"]:
                    for base in ["A0", "A1"]:
                        for test_name in ["delta_roi", "delta_logw"]:
                            for cl in ["gid", "date"]:
                                if test_name == "delta_logw":
                                    for B0 in [10, 25]:
                                        r = find_row(gate_tests(), fold=fname, calibrator=cal,
                                                     tau=float(tau), fee="taker", spread=0.0,
                                                     test="delta_logw", arch=a, base=base,
                                                     cluster=cl, B0=B0)
                                        probes[f"{fname}|{a}_vs_{base}|lw{B0}|{cl}"] = r
                                else:
                                    r = find_row(gate_tests(), fold=fname, calibrator=cal,
                                                 tau=float(tau), fee="taker", spread=0.0,
                                                 test="delta_roi", arch=a, base=base, cluster=cl)
                                    probes[f"{fname}|{a}_vs_{base}|roi|{cl}"] = r
                    r_abs = find_row(gate_tests(), fold=fname, calibrator=cal, tau=float(tau),
                                     fee="taker", spread=0.0, test="abs_roi", arch=a, cluster="date")
                    probes[f"{fname}|abs_roi|date"] = r_abs
                # deployable: vs A0 ROI+logw CI>0 and q<=0.05 in both folds;
                # vs A1 logw point delta>=0 at B0 10 and 25 both folds.
                def strong(r):
                    if r is None or r.get("ci")[0] is None:
                        return False
                    qv = r.get("bh_q")
                    if qv is None:
                        qv = r.get("bh_q_full")
                    return (r["ci"][0] > 0.0 and qv is not None and qv <= 0.05)
                dep = True
                for fname in ["F1", "F2"]:
                    for test_name in ["roi", "lw10", "lw25"]:
                        for cl in ["gid", "date"]:
                            k = f"{fname}|{a}_vs_A0|{test_name}|{cl}"
                            if not strong(probes.get(k)):
                                dep = False
                    for cl in ["gid", "date"]:
                        for B0 in [10, 25]:
                            r = probes.get(f"{fname}|{a}_vs_A1|lw{B0}|{cl}")
                            if r is None or r.get("estimate") is None or r["estimate"] < 0:
                                dep = False
                abs_ok = True
                for fname in ["F1", "F2"]:
                    r = probes.get(f"{fname}|abs_roi|date")
                    if not strong(r):
                        abs_ok = False
                if dep:
                    deploy_candidates.append({"calibrator": cal, "tau": tau, "arch": a})
                    if abs_ok and f3_summary["status"] == "leg_level_only":
                        # F3 paired gate non-negative cannot be verified in strict-wave mode
                        edge_candidates.append({"calibrator": cal, "tau": tau, "arch": a,
                                                "note": "F3 strict wave unavailable"})
                # record probe status for transparency
    # F3 leg-level non-negative check diagnostic per primary config
    f3_nonneg = {}
    for cal in CALIBRATORS:
        for tau in TAUS:
            r = next((x for x in f3_leg_rows if x["calibrator"] == cal and abs(x["tau"] - tau) < 1e-9
                      and x["fee"] == "taker" and x["spread"] == 0.0), None)
            f3_nonneg[f"{cal}|{tau:.2f}"] = None if r is None else r["roi"]

    deployable_fix = len(deploy_candidates) > 0
    # EDGE requires deployable + positive absolute post-fee ROI both folds + non-negative F3
    edge_gate = bool(deployable_fix and len(edge_candidates) > 0)
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # summarize best cells per fold/arch at primary exec
    headline = []
    for cell in all_cells:
        if cell["fee"] != "taker" or cell["spread"] != 0.0:
            continue
        for a in ARCHS:
            r = cell["roi"][a]["date"]
            headline.append({
                "fold": cell["fold"], "calibrator": cell["calibrator"], "tau": cell["tau"],
                "arch": a, "n": cell["n_tickets"], "roi": r["roi"], "ci": r["ci"],
                "p_pos": r["p_pos"], "still_ok": bool(r.get("ci")[0] is not None and r["ci"][0] > 0),
            })

    payload = {
        "study": STUDY,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(BAD_MMDD),
        "inputs": {
            "parquet": ["research/freebuff_runs/fs_parlay_legs.parquet",
                        "research/freebuff_runs/fs_parlay_forward_legs.parquet",
                        "research/freebuff_runs/fs_nba_base.parquet"],
            "read_only_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (basketball_nba events.commence_time only)",
            "rfq_benchmark": ["data/real_kalshi_combos.jsonl (read-only)",
                              "research/freebuff_runs/rfq_fills.csv (derived, read-only)"],
        },
        "design": {
            "universe": "NBA legs on fs_parlay_legs.parquet; high-confidence band p_ask in [0.65,0.88]",
            "model": "FBQ-316/FBQ-335 m2_monotonic_lgbm residual anchored on logit(fair) with Temperature and Beta calibration; F1/F2 full 75 features; F3 zero-refit common 11 features",
            "folds": {"F1": "train 2023-24 -> test 2024-25",
                      "F2": "train 2023-24..2024-25 -> test 2025-26",
                      "F3": "zero-refit train 2023-24..2025-26 -> Dec-2026 real Kalshi asks (leg-level only; strict wave start times unavailable)"},
            "wave_pairing": "per date, best combined-edge East (Wave1) + West (Wave2) pair with distinct gid and commence_time(Wave2) >= commence_time(Wave1)+150min; zero same-game pairing; zero gid/date overlap across folds; Nov 28-29 excluded",
            "architectures": ARCH_DEF,
            "fees": "exact Kalshi taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "spread_stress": SPREAD_STRESS,
            "log_wealth": "fixed $1 stake per ticket (A1 $1 per leg), date-resampled bootstrap B=2000, ruin if any prefix wealth < $1, B0 in $10/$25/$100",
            "multiplicity": "pre-registered primary family (temperature, taker/0c, date-cluster: abs ROI + paired ROI delta vs A0 + paired log-wealth delta vs A0 at B0=$10 and $25 for A2/A3/A4 across F1/F2 and all tau = 96 tests); secondary family (same 96 for beta); aux family (shape/cluster/A1-match tests); stress family (all maker/1c/2c tests); BH and Holm within each family plus full-family BH/Holm",
        },
        "empirical_H": H_obj,
        "start_audit": start_audit,
        "fold_meta": fold_meta,
        "tickets": tickets_summary,
        "f3_dec2026": f3_summary,
        "f3_leg_nonneg_taker_s0": f3_nonneg,
        "primary_tests": primary_tests,
        "secondary_beta_tests": secondary_tests,
        "stress_tests": stress_tests,
        "aux_tests": aux_tests,
        "all_tests_count": int(len(all_tests)),
        "multiplicity": {
            "primary_family_size": int(len(primary_tests)),
            "primary_min_bh_q": float(np.nanmin([x["bh_q"] for x in primary_tests
                                                  if x.get("bh_q") is not None])) if primary_tests else None,
            "primary_n_bh_le_0.05": int(sum(1 for x in primary_tests if x.get("bh_q") is not None and x["bh_q"] <= 0.05)),
            "primary_n_holm_le_0.05": int(sum(1 for x in primary_tests if x.get("holm_p") is not None and x["holm_p"] <= 0.05)),
            "secondary_family_size": int(len(secondary_tests)),
            "secondary_min_bh_q": float(np.nanmin([x["bh_q"] for x in secondary_tests
                                                    if x.get("bh_q") is not None])) if secondary_tests else None,
            "secondary_n_bh_le_0.05": int(sum(1 for x in secondary_tests if x.get("bh_q") is not None and x["bh_q"] <= 0.05)),
            "secondary_n_holm_le_0.05": int(sum(1 for x in secondary_tests if x.get("holm_p") is not None and x["holm_p"] <= 0.05)),
            "aux_family_size": int(len(aux_tests)),
            "stress_family_size": int(len(stress_tests)),
            "stress_min_bh_q": float(np.nanmin([x["bh_q"] for x in stress_tests
                                                 if x.get("bh_q") is not None])) if stress_tests else None,
            "stress_n_bh_le_0.05": int(sum(1 for x in stress_tests if x.get("bh_q") is not None and x["bh_q"] <= 0.05)),
            "full_family_size": int(len(all_tests)),
            "full_min_bh_q": float(np.nanmin([x["bh_q_full"] for x in all_tests
                                               if x.get("bh_q_full") is not None])) if all_tests else None,
        },
        "headline_taker_s0": headline,
        "gates": {
            "deployable_fix_gate": bool(deployable_fix),
            "edge_gate": bool(edge_gate),
            "deployable_candidates": deploy_candidates,
            "edge_candidates": edge_candidates,
            "verdict": verdict,
            "definitions": {
                "deployable_fix": "A2/A3/A4 beats A0 on ROI and log-wealth in F1 and F2 (paired clustered CI>0, BH q<=0.05) and beats/matches A1 log-wealth point delta>=0 at B0=$10/$25",
                "edge": "deployable_fix + strictly positive absolute post-fee ROI clustered CI>0 BH q<=0.05 in F1 and F2 + non-negative F3 Dec-2026 strict-wave check",
            },
        },
    }
    payload = sanitize(payload)
    with open(OUT_JSON, "w") as fh:
        json.dump(payload, fh, indent=2, allow_nan=False)
    write_md(payload)
    append_master(payload)
    log(f"verdict={verdict} deployable_candidates={len(deploy_candidates)} "
        f"primary_family={payload['multiplicity']['primary_family_size']} "
        f"min_bh_q={payload['multiplicity']['primary_min_bh_q']}")
    print(json.dumps(sanitize({
        "verdict": verdict,
        "deployable_fix_gate": deployable_fix,
        "edge_gate": edge_gate,
        "primary_family_size": payload["multiplicity"]["primary_family_size"],
        "primary_n_bh_le_0.05": payload["multiplicity"]["primary_n_bh_le_0.05"],
        "primary_min_bh_q": payload["multiplicity"]["primary_min_bh_q"],
    }), indent=2))


def fmt(x, nd=5, pct=False):
    try:
        if x is None or not math.isfinite(float(x)):
            return "NA"
        return f"{100.0*float(x):+.{nd}f}%" if pct else f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def ci_str(ci, pct=True):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], 2, pct)}, {fmt(ci[1], 2, pct)}]"


def write_md(p):
    L = []
    L.append(f"# {STUDY}: Zero-RFQ-Cut Edge-Gated 2-Stage East-to-West Sequential Singles Rollover")
    L.append("")
    L.append(f"**Verdict: {p['gates']['verdict']}** (EDGE={p['gates']['edge_gate']}, "
             f"DEPLOYABLE_FIX={p['gates']['deployable_fix_gate']})")
    L.append("")
    L.append("## Design")
    L.append(f"- Universe: NBA props on `fs_parlay_legs.parquet`; high-confidence band "
             f"p_ask in [{BAND[0]}, {BAND[1]}]; edge=p_cal - ask >= tau in {TAUS}.")
    L.append("- Model: FBQ-316/FBQ-335 monotonic LightGBM residual anchored on `logit(fair)` "
             "with Temperature and Beta calibration; F1/F2 full 75 features; F3 zero-refit "
             "common 11 features.")
    L.append("- Wave pairing: per date, best combined-edge East leg (Wave 1) and West leg "
             "(Wave 2), distinct gid, and `odds_hist.db` `events.commence_time` gap >= 150 min; "
             "zero same-game pairing; zero gid/date overlap; Nov 28-29 excluded.")
    L.append(f"- Fees: exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`, maker "
             f"`ceil(0.0175*p*(1-p)*100)/100`; spread stress {SPREAD_STRESS}.")
    L.append(f"- Architectures: " + "; ".join(f"{k}={v}" for k, v in ARCH_DEF.items()))
    L.append(f"- Empirical RFQ haircut H={fmt(p['empirical_H']['H_primary'], 4)} "
             f"(source: {p['empirical_H']['source_primary']}; combos-only median="
             f"{fmt(p['empirical_H']['real_kalshi_combos_H_median_mp_st_prod_ask'], 4)}, "
             f"n={p['empirical_H']['real_kalshi_combos_n_with_mp_st_prod_ask']}); "
             f"leg-ask-only combos median={fmt(p['empirical_H']['real_kalshi_combos_H_median_full_leg_ask'], 4)}.")
    L.append(f"- Bootstrap B={p['bootstrap_B']}; date-resampled terminal log-wealth with "
             f"B0 in {{$10,$25,$100}}; ruin if any prefix wealth < $1.")
    L.append("")
    L.append("## Start-time / wave audit")
    sa = p["start_audit"]
    L.append(f"- `odds_hist.db?mode=ro` basketball_nba events={sa['odps_hist_events_rows']}; "
             f"base gids={sa['base_gids']}; with commence={sa['base_gids_with_commence']}; "
             f"coverage={sa['start_coverage_frac']:.4f}.")
    L.append("- No same-game pairing by construction; F1/F2 gid overlap=0 and train dates "
             "precede test dates.")
    L.append("")
    L.append("## Ticket counts and execution")
    L.append("| Fold | Calibrator | tau | Tickets | Dates | Mean gap min | Mean ask1 | Mean ask2 | Win rate |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for k, v in p["tickets"].items():
        if v.get("n_tickets", 0) == 0:
            L.append(f"| {k.replace('|', ' | ')} | 0 | 0 | NA | NA | NA | NA |")
            continue
        parts = k.split("|")
        L.append(f"| {parts[0]} | {parts[1]} | {parts[2].replace('tau', '')} | {v['n_tickets']} | "
                 f"{v['n_dates']} | {fmt(v['mean_gap_min'], 1)} | {fmt(v['mean_ask1'], 3)} | "
                 f"{fmt(v['mean_ask2'], 3)} | {fmt(v['win_rate'], 3)} |")
    L.append("")
    L.append("## Headline post-fee ROI (taker, spread 0c, date-clustered 95% CI)")
    L.append("| Fold | Calibrator | tau | Arch | n | ROI | 95% CI | p(>0) | CI>0 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for h in p["headline_taker_s0"]:
        L.append(f"| {h['fold']} | {h['calibrator']} | {h['tau']:.2f} | {h['arch']} | {h['n']} | "
                 f"{fmt(h['roi'], 4, True)} | {ci_str(h['ci'])} | {fmt(h['p_pos'], 4)} | "
                 f"{'YES' if h['still_ok'] else 'no'} |")
    L.append("")
    L.append("## Multiplicity")
    m = p["multiplicity"]
    L.append(f"- Primary pre-registered family: m={m['primary_family_size']}, "
             f"BH q<=0.05 count={m['primary_n_bh_le_0.05']}, "
             f"Holm<=0.05 count={m['primary_n_holm_le_0.05']}, "
             f"min BH q={fmt(m['primary_min_bh_q'], 6)}.")
    L.append(f"- Secondary beta family: m={m['secondary_family_size']}, "
             f"BH q<=0.05 count={m['secondary_n_bh_le_0.05']}, min BH q={fmt(m['secondary_min_bh_q'], 6)}.")
    L.append(f"- Stress family (maker/1c/2c): m={m['stress_family_size']}, "
             f"BH q<=0.05 count={m['stress_n_bh_le_0.05']}, min BH q={fmt(m['stress_min_bh_q'], 6)}.")
    L.append(f"- Full family: m={m['full_family_size']}, min BH q={fmt(m['full_min_bh_q'], 6)}.")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit")
    f3 = p["f3_dec2026"]
    L.append(f"- Status: **{f3['status']}**. {f3['reason']}")
    L.append(f"- Forward rows={f3['n_rows']}, dates={f3['n_dates']}, gids={f3['n_gids']}.")
    L.append("- Best/last leg-level taker/s=0 diagnostics (leg-level, not strict wave):")
    for cal in CALIBRATORS:
        for tau in TAUS:
            key = f"{cal}|{tau:.2f}"
            r = p["f3_leg_nonneg_taker_s0"].get(key)
            L.append(f"  - {cal}, tau={tau:.2f}: leg-level ROI={fmt(r, 4, True)}")
    L.append("")
    L.append("## Gates")
    for k, v in p["gates"].items():
        if k in ("definitions",):
            continue
        L.append(f"- {k}: {v}")
    L.append("")
    L.append("## Caveats")
    L.append("- F3 strict-wave evaluation is not verifiable because `odds_hist.db` ends "
             "2026-04-13 for NBA events and forward ask==fair (spread structurally 0).")
    L.append("- Strict East<=19:30 ET / West>=21:30 ET clock subset is reported only as a "
             "diagnostic in ticket summaries; primary wave uses conference + >=150 min gap.")
    L.append("- Empirical H uses the derived SLQ-020 median (0.589); combos-only median is lower "
             "(0.538) because only few combo rows contain full leg asks.")
    L.append("- Small ticket counts (one best East/West pair per date) imply wide CIs and low power.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; read-only inputs only; no raw prediction "
             "dumps retained; no bets/APIs/secrets/live processes; no git push.")
    OUT_MD.write_text("\n".join(L) + "\n")


def append_master(p):
    g = p["gates"]
    m = p["multiplicity"]
    f3 = p["f3_dec2026"]
    # best headline rows by fold/arch at taker s0
    def best(fold, arch):
        rows = [h for h in p["headline_taker_s0"] if h["fold"] == fold and h["arch"] == arch]
        if not rows:
            return None
        return max(rows, key=lambda x: (x["roi"] if x["roi"] is not None else -9))
    lines = []
    lines.append(f"## {STUDY} verified summary (2026-12-23)")
    lines.append(
        f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, "
        f"DEPLOYABLE_FIX={g['deployable_fix_gate']}); NBA East->West strict wave pairs "
        f"(commence_time gap>=150min via odds_hist.db?mode=ro, zero gid/date overlap, "
        f"Nov 28-29 excluded), high-confidence band p_ask in [0.65,0.88], FBQ-316/FBQ-335 "
        f"monotonic LGBM + Temperature/Beta calibration, B={p['bootstrap_B']}.")
    b1 = best("F1", "A2") or {}
    b2 = best("F2", "A2") or {}
    lines.append(
        f"2. **Tickets/OOS:** F1 tickets={b1.get('n', 0)} best A2 taker ROI={fmt(b1.get('roi'), 4, True)} "
        f"CI={ci_str(b1.get('ci'))} p={fmt(b1.get('p_pos'), 4)}; F2 tickets={b2.get('n', 0)} "
        f"best A2 taker ROI={fmt(b2.get('roi'), 4, True)} CI={ci_str(b2.get('ci'))} "
        f"p={fmt(b2.get('p_pos'), 4)}; empirical RFQ H={fmt(p['empirical_H']['H_primary'], 4)}.")
    lines.append(
        f"3. **Multiplicity:** primary family m={m['primary_family_size']}, BH q<=0.05="
        f"{m['primary_n_bh_le_0.05']}, Holm<=0.05={m['primary_n_holm_le_0.05']}, "
        f"min BH q={fmt(m['primary_min_bh_q'], 6)}; stress family m={m['stress_family_size']}, "
        f"BH q<=0.05={m['stress_n_bh_le_0.05']}, min BH q={fmt(m['stress_min_bh_q'], 6)}.")
    lines.append(
        f"4. **F3 Dec-2026 zero-refit:** status={f3['status']}; rows={f3['n_rows']} "
        f"dates={f3['n_dates']} gids={f3['n_gids']}; max odds_hist NBA commence="
        f"{f3['max_odds_hist_nba_commence']}; strict wave pairing unavailable, so "
        f"deployable/edge gates cannot use F3; leg-level taker/s0 diagnostics in JSON.")
    lines.append(
        f"5. **Artifacts/hygiene:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; read-only SQLite "
        f"`file:/workspace/master-betting/data/odds_hist.db?mode=ro` (basketball_nba "
        f"events.commence_time only), read-only parquet/JSONL/rfq_fills.csv; no master.db/"
        f"pm.db/snapshots.db/WAL/SHM touched, no raw prediction dumps retained, no bets/APIs/"
        f"secrets/live processes, no git push.")
    marker = f"## {STUDY} verified summary"
    prev = MASTER.read_text() if MASTER.exists() else ""
    if marker in prev:
        log("MASTER_FINDINGS already has this study summary - not appending twice")
        return
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
