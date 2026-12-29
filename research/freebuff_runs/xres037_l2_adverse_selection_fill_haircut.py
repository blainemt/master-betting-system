#!/usr/bin/env python3
"""XRES-037: Kalshi L2 orderbook fill realism and post-fill adverse selection.

Research only. Read-only SQLite (URI mode=ro) and parquet inputs.
Writes only compact JSON/MD under research/freebuff_runs/.
No live wiring, no orders, no API calls, no DB writes, no git.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

STEM = "xres037_l2_adverse_selection_fill_haircut"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SNAPSHOTS_DB = str(ROOT / "data/snapshots.db")
PM_DB = str(ROOT / "data/pm.db")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"

SEED = 3702026
B_BOOT = 1000
B_CELL = 400
SMOKE = os.environ.get("XRES037_SMOKE", "0") == "1"
if SMOKE:
    B_BOOT = 200
    B_CELL = 100
ORDER_QTY = 1.0
MAKER_RATE = 0.0175
TAKER_RATE = 0.07
EPS = 1e-9
NOV_EXCL = ("11-28", "11-29")
SPORT_SET = ["NBA", "NHL", "NFL", "NCAAB"]
MARKET_TYPES = ["ML", "spread", "total", "prop"]
BANDS = [
    ("0-20c", 0.0, 0.20),
    ("20-40c", 0.20, 0.40),
    ("40-60c", 0.40, 0.60),
    ("60-80c", 0.60, 0.80),
    ("80-100c", 0.80, 1.0001),
]
HORIZONS_H = [("15s", 15), ("30s", 30), ("60s", 60), ("300s", 300)]
T_BINS = [(135.0, 270.0, 180), (75.0, 135.0, 90), (45.0, 75.0, 60), (22.5, 45.0, 30)]
T0 = time.time()


def log(msg):
    print(f"[XRES-037 {time.time() - T0:7.1f}s] {msg}", flush=True)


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
        return None if (math.isnan(v) or math.isinf(v)) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def kalshi_fee(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    return kalshi_fee(p, MAKER_RATE)


def taker_fee(p):
    return kalshi_fee(p, TAKER_RATE)


def price_band(mid):
    m = np.asarray(mid, dtype=float)
    out = np.full(len(m), "", dtype=object)
    for nm, lo, hi in BANDS:
        if nm == "80-100c":
            msk = (m >= lo) & (m <= hi)
        else:
            msk = (m >= lo) & (m < hi)
        out[msk] = nm
    return out


def norm_mtype(s):
    x = str(s).lower()
    if x.startswith("prop"):
        return "prop"
    if x in ("moneyline", "ml", "outcome"):
        return "ML"
    if x == "spread":
        return "spread"
    if x == "total":
        return "total"
    return "other"


def series_mtype(series):
    s = str(series).upper()
    if "SPREAD" in s:
        return "spread"
    if "TOTAL" in s:
        return "total"
    if s.endswith("GAME"):
        return "ML"
    if any(x in s for x in ["3PT", "PTS", "REB", "AST", "PASSYDS", "RECYDS", "RSHYDS", "REC"]):
        return "prop"
    return "other"


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def load_results_df():
    d = pd.read_json(RESULTS, lines=True)
    d = d[d["result"].isin(["yes", "no"])][["ticker", "result"]].drop_duplicates("ticker")
    return d.reset_index(drop=True)


def load_results_map():
    d = load_results_df()
    return dict(zip(d["ticker"], d["result"]))


def cluster_factorize(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def _p_pos(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d > 0.0) + 1.0) / (len(d) + 1.0))


def compute_point(df, Lcol="L_bid", fillcol=None, rate=MAKER_RATE, markcols=()):
    if df is None or len(df) == 0:
        return None
    L = df[Lcol].to_numpy(float)
    fee = kalshi_fee(L, rate)
    cost = L + fee
    y = df["hit"].to_numpy(float) if "hit" in df.columns else np.full(len(df), np.nan)
    yv = np.isfinite(y)
    mid0 = df["mid0"].to_numpy(float)
    f = np.ones(len(df), bool) if fillcol is None else df[fillcol].to_numpy(bool)
    ok = np.isfinite(L) & np.isfinite(mid0)
    n = int(ok.sum())
    if n == 0:
        return None
    L, fee, cost, y, mid0, f, yv = L[ok], fee[ok], cost[ok], y[ok], mid0[ok], f[ok], yv[ok]
    ns = int(yv.sum())
    nf = int(f.sum())
    nfs = int((f & yv).sum())
    out = dict(
        n=n, n_settled=ns, n_fill=nf, n_fill_settled=nfs,
        fill_rate=float(nf / n),
        fill_rate_settled=float(nfs / ns) if ns else None,
        n_games=int(df.loc[ok, "gid"].astype(str).nunique()) if "gid" in df else None,
        n_settled_games=int(df.loc[ok & yv, "gid"].astype(str).nunique()) if "gid" in df else None,
        n_dates=int(df.loc[ok, "slate_date"].astype(str).nunique()) if "slate_date" in df else None,
        n_settled_dates=int(df.loc[ok & yv, "slate_date"].astype(str).nunique()) if "slate_date" in df else None,
        mean_L=float(L.mean()), mean_ask=float(df.loc[ok, "ask"].to_numpy(float).mean()),
        mean_spread=float(df.loc[ok, "spread"].to_numpy(float).mean()) if "spread" in df else None,
    )
    if ns:
        out["y_all"] = float(y[yv].mean())
        out["y_fill"] = float(y[f & yv].mean()) if nfs else None
        n_unf = int((~f & yv).sum())
        out["y_unfilled"] = float(y[~f & yv].mean()) if n_unf else None
        if out["y_fill"] is not None:
            out["adverse_vs_all"] = float(out["y_fill"] - out["y_all"])
            out["adverse_vs_unfilled"] = float(out["y_fill"] - out["y_unfilled"]) if out["y_unfilled"] is not None else None
        else:
            out["adverse_vs_all"] = None
            out["adverse_vs_unfilled"] = None
        pnl_all = y - cost
        out["roi_uncond"] = float(pnl_all[yv].sum() / cost[yv].sum())
        out["roi_fill"] = float(pnl_all[f & yv].sum() / cost[f & yv].sum()) if nfs else None
        yh = yv & (y == 1)
        ym = yv & (y == 0)
        out["fill_rate_given_hit"] = float(f[yh].mean()) if yh.any() else None
        out["fill_rate_given_miss"] = float(f[ym].mean()) if ym.any() else None
        if out["fill_rate_given_hit"] is not None and out["fill_rate_given_miss"] is not None:
            out["fill_bias_miss_minus_hit"] = float(out["fill_rate_given_miss"] - out["fill_rate_given_hit"])
        qe = (mid0 - L) * f * yv
        re = pnl_all * f * yv
        hc = qe - re
        if nfs:
            out["quoted_edge_cents_fill"] = float(100.0 * qe.sum() / nfs)
            out["realized_edge_cents_fill"] = float(100.0 * re.sum() / nfs)
            out["settlement_haircut_cents"] = float(100.0 * hc.sum() / nfs)
            out["settlement_haircut_ev_pct"] = float(100.0 * hc.sum() / cost[f & yv].sum())
    else:
        out.update(y_all=None, y_fill=None, y_unfilled=None, adverse_vs_all=None,
                   adverse_vs_unfilled=None, roi_uncond=None, roi_fill=None,
                   quoted_edge_cents_fill=None, realized_edge_cents_fill=None,
                   settlement_haircut_cents=None, settlement_haircut_ev_pct=None)
    for mc in markcols:
        if mc not in df.columns:
            continue
        mo = df[mc].to_numpy(float)[ok]
        valid = f & np.isfinite(mo)
        nv = int(valid.sum())
        key = mc.replace("mark_B_", "").replace("mark_C_", "").replace("mark_", "")
        out[f"n_{key}"] = nv
        if nv:
            mean_mo = float(mo[valid].mean())
            out[f"markout_{key}_cents"] = mean_mo
            out[f"haircut_{key}_cents"] = float(-mean_mo)
            mean_Lv = float(L[valid].mean())
            out[f"haircut_{key}_ev_pct"] = float(-mean_mo / mean_Lv) if mean_Lv > 0 else None
    return out


def bootstrap_metrics(df, Lcol="L_bid", fillcol=None, rate=MAKER_RATE, markcols=(),
                      B=B_BOOT, seed=SEED, clusters=("gid", "slate_date")):
    if df is None or len(df) < 10:
        return {}
    d = df
    Lall = d[Lcol].to_numpy(float)
    fee = kalshi_fee(Lall, rate)
    cost = Lall + fee
    y = d["hit"].to_numpy(float) if "hit" in d.columns else np.full(len(d), np.nan)
    mid0 = d["mid0"].to_numpy(float)
    f = np.ones(len(d), bool) if fillcol is None else d[fillcol].to_numpy(bool)
    ok = np.isfinite(Lall) & np.isfinite(mid0)
    if ok.sum() < 10:
        return {}
    d = d[ok].reset_index(drop=True)
    L = Lall[ok]; fee = fee[ok]; cost = cost[ok]; y = y[ok]; mid0 = mid0[ok]; f = f[ok].astype(float)
    yv = np.isfinite(y).astype(float)
    y0 = np.where(np.isfinite(y), y, 0.0)
    pnl = y0 - cost
    cols = [
        np.ones(len(d)), f, yv, yv * y0, yv * f, yv * y0 * f,
        yv * cost, yv * pnl, yv * f * cost, yv * f * pnl,
        yv * f * (mid0 - L), yv * f * (mid0 - y0 + fee),
        yv * f * (1.0 - y0), yv * (1.0 - f) * (1.0 - y0), yv * f * y0,
        yv * y0, yv * (1.0 - y0),
    ]
    mkeys = []
    for mc in markcols:
        if mc in d.columns:
            mo = d[mc].to_numpy(float)
            valid = (f > 0) & np.isfinite(mo)
            cols.extend([valid.astype(float), np.where(valid, mo, 0.0), np.where(valid, L, 0.0)])
            mkeys.append(mc)
    out = {"n_clusters": {}}
    for cname in clusters:
        if cname not in d.columns:
            continue
        codes, C = cluster_factorize(d[cname].to_numpy())
        if C < 2:
            continue
        M = np.vstack([np.bincount(codes, weights=c, minlength=C) for c in cols]).T
        rng = np.random.default_rng(seed + sum(ord(ch) for ch in cname))
        idx = rng.integers(0, C, size=(B, C))
        S = np.empty((B, M.shape[1]), dtype=float)
        for k in range(M.shape[1]):
            S[:, k] = M[:, k][idx].sum(1)
        n = S[:, 0] + 1e-12
        nf = S[:, 1]
        nsv = S[:, 2]
        ysv = S[:, 3]
        nfs = S[:, 4]
        yfs = S[:, 5]
        cds = S[:, 6] + 1e-12
        pns = S[:, 7]
        cdfs = S[:, 8] + 1e-12
        pnfs = S[:, 9]
        qes = S[:, 10]
        hcs = S[:, 11]
        with np.errstate(divide="ignore", invalid="ignore"):
            fill_rate = nf / n
            y_all_b = np.where(nsv > 0, ysv / nsv, np.nan)
            y_fill_b = np.where(nfs > 0, yfs / nfs, np.nan)
            y_unf_b = np.where((nsv - nfs) > 0, (ysv - yfs) / (nsv - nfs), np.nan)
            adv_all = y_fill_b - y_all_b
            adv_unf = y_fill_b - y_unf_b
            roi_uncond = np.where(nsv > 0, pns / cds, np.nan)
            roi_fill = np.where(nfs > 0, pnfs / cdfs, np.nan)
            qe_c = np.where(nfs > 0, 100.0 * qes / nfs, np.nan)
            hc_c = np.where(nfs > 0, 100.0 * hcs / nfs, np.nan)
            hc_ev = np.where(nfs > 0, 100.0 * hcs / cdfs, np.nan)
            fr_miss = np.where(S[:, 16] > 0, S[:, 12] / S[:, 16], np.nan)
            fr_hit = np.where(S[:, 15] > 0, S[:, 14] / S[:, 15], np.nan)
            fbias = fr_miss - fr_hit
        c_out = {
            "n_clusters": int(C),
            "fill_rate": _ci(fill_rate),
            "y_fill": _ci(y_fill_b),
            "y_all": _ci(y_all_b),
            "adverse_vs_all": _ci(adv_all),
            "adverse_vs_unfilled": _ci(adv_unf),
            "roi_uncond": _ci(roi_uncond),
            "roi_fill": _ci(roi_fill),
            "quoted_edge_cents_fill": _ci(qe_c),
            "settlement_haircut_cents": _ci(hc_c),
            "settlement_haircut_ev_pct": _ci(hc_ev),
            "fill_bias_miss_minus_hit": _ci(fbias),
            "p_roi_fill_pos": _p_pos(roi_fill),
            "p_adverse_all_two": _p_two(adv_all),
            "p_haircut_pos": _p_pos(100.0 * hcs / cdfs),
        }
        off = 17
        for mc in mkeys:
            valid = S[:, off]
            mo_s = S[:, off + 1]
            l_s = S[:, off + 2]
            off += 3
            mean_mo = np.where(valid > 0, mo_s / np.where(valid > 0, valid, 1), np.nan)
            mean_L = np.where(valid > 0, l_s / np.where(valid > 0, valid, 1), np.nan)
            hc_ev_m = np.where(mean_L > 0, -mean_mo / mean_L, np.nan)
            key = mc.replace("mark_B_", "").replace("mark_C_", "").replace("mark_", "")
            c_out[f"markout_{key}_cents"] = _ci(mean_mo)
            c_out[f"haircut_{key}_cents"] = _ci(-mean_mo)
            c_out[f"haircut_{key}_ev_pct"] = _ci(hc_ev_m)
            c_out[f"p_markout_{key}_nonneg"] = (float((np.sum(mean_mo >= 0) + 1.0) / (B + 1.0))
                                                if np.isfinite(mean_mo).any() else None)
        out[cname] = c_out
    return out




# ---------------------------------------------------------------------------
# Panel A: quote_time_log (25 ET dates, pregame, all sports/market types)
# ---------------------------------------------------------------------------
def build_qtl_entries(results_df):
    log("loading quote_time_log (real Kalshi bid/ask, settled results only)...")
    con = duckdb.connect()
    con.register("res", results_df)
    q = f"""
        SELECT t.ticker, t.side, t.series, t.sport, t.market_type,
               t.game_key AS gid, t.snapshot_ts_utc, t.game_start_utc,
               t.minutes_to_tip, t.bid, t.ask, t.yes_bid, t.yes_ask,
               t.yes_bid_size, t.yes_ask_size, t.model_p,
               r.result
        FROM read_parquet('{QTL_GLOB}') t
        JOIN res r ON t.ticker = r.ticker
        WHERE t.side IN ('yes', 'no')
          AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND t.ask > t.bid AND (t.ask - t.bid) <= 0.20
          AND t.minutes_to_tip > 0
          AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f"  qtl settled quote rows={len(df):,} tickers={df['ticker'].nunique():,}")
    df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["ts_epoch"] = df["ts"].astype("int64") // 10**9
    df["gt"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    df["hit"] = (df["result"] == df["side"]).astype(float)
    yes = df["side"].eq("yes")
    df["bid_sz"] = np.where(yes, df["yes_bid_size"], df["yes_ask_size"]).astype(float)
    df["ask_sz"] = np.where(yes, df["yes_ask_size"], df["yes_bid_size"]).astype(float)
    df["bid_sz"] = df["bid_sz"].fillna(0.0).clip(lower=0.0)
    df["ask_sz"] = df["ask_sz"].fillna(0.0).clip(lower=0.0)
    df["mid0"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]
    df["mtype"] = [norm_mtype(x) for x in df["market_type"]]
    df["band"] = price_band(df["mid0"])
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    log(f"  qtl sorted; dates={df['slate_date'].nunique()} games={df['gid'].nunique():,}; building entries")
    rows = []
    gcols = ["ticker", "side", "series", "sport", "mtype", "gid", "slate_date"]
    ng = 0
    for key, g in df.groupby(["ticker", "side"], sort=False):
        if SMOKE and ng >= 2500:
            break
        ng += 1
        n = len(g)
        if n < 2:
            continue
        bid = g["bid"].to_numpy(float)
        ask = g["ask"].to_numpy(float)
        bsz = g["bid_sz"].to_numpy(float)
        mid = g["mid0"].to_numpy(float)
        mtt = g["minutes_to_tip"].to_numpy(float)
        ts = (g["ts"].astype("int64").to_numpy() // 10**9)
        hitv = float(g["hit"].iloc[0])
        meta = (g["ticker"].iloc[0], g["side"].iloc[0], g["series"].iloc[0],
                g["sport"].iloc[0], g["mtype"].iloc[0], g["gid"].iloc[0],
                g["slate_date"].iloc[0], g["model_p"].to_numpy(float))
        revmin = np.minimum.accumulate(ask[::-1])[::-1]
        for lo, hi, label in T_BINS:
            if SMOKE and len(rows) > 40000:
                break
            m = (mtt > lo) & (mtt <= hi)
            if not m.any():
                continue
            idxs = np.flatnonzero(m)
            idxs = idxs[idxs < n - 1]
            if len(idxs) == 0:
                continue
            i = int(idxs[np.argmin(np.abs(mtt[idxs] - label))])
            fmin = float(revmin[i + 1])
            L = float(bid[i])
            L1 = float(min(bid[i] + 0.01, ask[i] - 0.01))
            fa = ask[i + 1:]
            fb = bsz[i + 1:]
            fill_B = fmin <= L + EPS
            fill_B1 = fmin <= L1 + EPS
            strict = fmin <= L - 0.01 + EPS
            dep = bool(((fa <= L + EPS) & (fb <= ORDER_QTY)).any())
            fill_C = bool(strict or dep)
            strict1 = fmin <= L1 - 0.01 + EPS
            dep1 = bool(((fa <= L1 + EPS) & (fb <= ORDER_QTY)).any())
            fill_C1 = bool(strict1 or dep1)
            rows.append({
                "panel": "qtl", "ticker": meta[0], "side": meta[1], "series": meta[2],
                "sport": meta[3], "market_type": meta[4], "gid": meta[5],
                "slate_date": meta[6], "horizon": label, "ts": ts[i],
                "bid": bid[i], "ask": ask[i], "mid0": mid[i],
                "spread": ask[i] - bid[i], "band": price_band(np.array([mid[i]]))[0],
                "mtt_min": mtt[i], "L_bid": L, "L_1c": L1, "queue_bid": float(bsz[i]),
                "fill_B_bid": fill_B, "fill_B_1c": fill_B1,
                "fill_C_bid": fill_C, "fill_C_1c": fill_C1,
                "hit": hitv, "model_p": meta[7][i],
                "mid_next": mid[i + 1], "mid_last": mid[-1],
                "mark_next": (mid[i + 1] - mid[i]) * 100.0,
                "mark_last": (mid[-1] - mid[i]) * 100.0,
            })
    out = pd.DataFrame(rows)
    for h in HORIZONS_H:
        out[f"mark_B_{h[0]}"] = np.nan
        out[f"mark_C_{h[0]}"] = np.nan
    log(f"  qtl entries={len(out):,}")
    return out, df


# ---------------------------------------------------------------------------
# Panel B: snapshots.db kalshi_ladder_snapshot (Dec 23-25, depth, pregame)
# ---------------------------------------------------------------------------
def build_ladder_entries(results_map):
    log("loading snapshots.db kalshi_ladder_snapshot (read-only URI)...")
    con = sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True)
    cur = con.cursor()
    tip_rows = cur.execute(
        """SELECT l.ticker, l.start_utc, l.raw_json
           FROM kalshi_ladder_snapshot l
           JOIN (SELECT ticker, MIN(id) mid FROM kalshi_ladder_snapshot GROUP BY ticker) m
             ON l.id = m.mid"""
    ).fetchall()
    tips = {}
    for tkr, st, rj in tip_rows:
        tip = None
        if rj:
            try:
                exp = json.loads(rj).get("expected_expiration_time")
                if exp:
                    tip = pd.Timestamp(exp.replace("Z", "+00:00")) - pd.Timedelta(minutes=180)
            except Exception:
                pass
        if tip is None and st:
            tip = pd.Timestamp(st)
        if tip is not None:
            tips[tkr] = tip
    rows = cur.execute(
        """SELECT ticker, league, series, event_id, fetched_at,
                  yes_bid, yes_ask, no_bid, no_ask, yes_bid_size, yes_ask_size
           FROM kalshi_ladder_snapshot
           WHERE league IN ('nba','nfl','nhl')"""
    ).fetchall()
    con.close()
    df = pd.DataFrame(rows, columns=[
        "ticker", "league", "series", "event_id", "fetched_at",
        "yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size"])
    log(f"  ladder rows={len(df):,} tickers={df['ticker'].nunique():,}")
    df["ts"] = pd.to_datetime(df["fetched_at"], utc=True, errors="coerce")
    df = df[df["ts"].notna()].copy()
    df["tip"] = pd.to_datetime(df["ticker"].map(tips), utc=True)
    df = df[df["tip"].notna()].copy()
    df["mtt_min"] = (df["tip"].astype("int64") - df["ts"].astype("int64")) / 1e9 / 60.0
    n_live = int((df["mtt_min"] <= 0).sum())
    df = df[df["mtt_min"] > 0].copy()
    df["sport"] = df["league"].str.upper()
    df["mtype"] = [series_mtype(x) for x in df["series"]]
    df["slate_date"] = df["tip"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["hit"] = df["ticker"].map(lambda t: (1.0 if results_map.get(t) == "yes" else 0.0)
                                 if results_map.get(t) in ("yes", "no") else np.nan)
    df["settled"] = df["hit"].notna()
    log(f"  ladder pregame rows={len(df):,} live_rows_excluded={n_live:,} settled_tickers={df.loc[df.settled,'ticker'].nunique():,}")
    rows_out = []
    ng = 0
    for tkr, g in df.groupby("ticker", sort=False):
        if SMOKE and ng >= 900:
            break
        ng += 1
        g = g.sort_values("ts")
        n = len(g)
        if n < 2:
            continue
        ts = (g["ts"].astype("int64").to_numpy() // 10**9)
        mtt = g["mtt_min"].to_numpy(float)
        hitv = float(g["hit"].iloc[0]) if g["settled"].iloc[0] else np.nan
        meta_base = (tkr, g["series"].iloc[0], g["sport"].iloc[0], g["mtype"].iloc[0],
                     g["event_id"].iloc[0] or tkr.split("-")[0], g["slate_date"].iloc[0])
        for side in ("yes", "no"):
            if side == "yes":
                bid = g["yes_bid"].to_numpy(float)
                ask = g["yes_ask"].to_numpy(float)
                bsz = g["yes_bid_size"].to_numpy(float)
            else:
                bid = g["no_bid"].to_numpy(float)
                ask = g["no_ask"].to_numpy(float)
                bsz = g["yes_ask_size"].to_numpy(float)
            bsz = np.nan_to_num(bsz, nan=0.0)
            valid = (bid > 0) & (ask > 0) & (ask < 1) & (ask > bid) & ((ask - bid) <= 0.20)
            if valid.sum() < 2:
                continue
            mid = (bid + ask) / 2.0
            revmin = np.full(n, np.nan)
            revmin[:-1] = np.minimum.accumulate(ask[1:][::-1])[::-1] if n > 1 else np.nan
            for lo, hi, label in T_BINS:
                if SMOKE and len(rows_out) > 30000:
                    break
                m = (mtt > lo) & (mtt <= hi) & valid
                if not m.any():
                    continue
                idxs = np.flatnonzero(m)
                idxs = idxs[idxs < n - 1]
                if len(idxs) == 0:
                    continue
                i = int(idxs[np.argmin(np.abs(mtt[idxs] - label))])
                fmin = float(revmin[i])
                if not np.isfinite(fmin):
                    continue
                L = float(bid[i])
                L1 = float(min(bid[i] + 0.01, ask[i] - 0.01))
                fa = ask[i + 1:]
                fb = bsz[i + 1:]
                fill_B = fmin <= L + EPS
                fill_B1 = fmin <= L1 + EPS
                strict = fmin <= L - 0.01 + EPS
                dep = bool(((fa <= L + EPS) & (fb <= ORDER_QTY)).any())
                fill_C = bool(strict or dep)
                strict1 = fmin <= L1 - 0.01 + EPS
                dep1 = bool(((fa <= L1 + EPS) & (fb <= ORDER_QTY)).any())
                fill_C1 = bool(strict1 or dep1)
                jB = -1
                if fill_B:
                    jc = np.flatnonzero(fa <= L + EPS)
                    jB = i + 1 + int(jc[0])
                jC = -1
                if fill_C:
                    mc = ((fa <= L - 0.01 + EPS) | ((fa <= L + EPS) & (fb <= ORDER_QTY)))
                    jc = np.flatnonzero(mc)
                    jC = i + 1 + int(jc[0])
                def mark_from(j, horizon_s):
                    if j < 0 or j >= n - 1:
                        return np.nan
                    tgt = ts[j] + horizon_s
                    # nearest future snapshot within +/- 90s of target
                    ts_all = ts[1:]
                    d = np.abs(ts_all - tgt)
                    kk = int(np.argmin(d))
                    if d[kk] <= 90:
                        k = kk + 1
                        return float((mid[k] - mid[j]) * 100.0)
                    return np.nan

                markB300 = mark_from(jB, 300) if fill_B else np.nan
                markC300 = mark_from(jC, 300) if fill_C else np.nan
                mark_next = float((mid[i + 1] - mid[i]) * 100.0) if i + 1 < n else np.nan
                mark_last = float((mid[-1] - mid[i]) * 100.0) if n - 1 > i else np.nan
                rows_out.append({
                    "panel": "ladder", "ticker": meta_base[0], "side": side,
                    "series": meta_base[1], "sport": meta_base[2], "market_type": meta_base[3],
                    "gid": meta_base[4], "slate_date": meta_base[5], "horizon": label,
                    "ts": ts[i], "mtt_min": mtt[i], "bid": bid[i], "ask": ask[i],
                    "mid0": mid[i], "spread": ask[i] - bid[i],
                    "band": price_band(np.array([mid[i]]))[0],
                    "L_bid": L, "L_1c": L1, "queue_bid": float(bsz[i]),
                    "fill_B_bid": fill_B, "fill_B_1c": fill_B1,
                    "fill_C_bid": fill_C, "fill_C_1c": fill_C1,
                    "hit": hitv, "settled": bool(np.isfinite(hitv)),
                    "mark_next": mark_next, "mark_last": mark_last,
                    "mark_B_15s": np.nan, "mark_B_30s": np.nan, "mark_B_60s": np.nan,
                    "mark_B_300s": markB300,
                    "mark_C_15s": np.nan, "mark_C_30s": np.nan, "mark_C_60s": np.nan,
                    "mark_C_300s": markC300,
                })
    out = pd.DataFrame(rows_out)
    log(f"  ladder entries={len(out):,} settled_entries={int(out['settled'].sum()):,} live_coverage=0")
    return out, df


# ---------------------------------------------------------------------------
# Panel C: pm.db 1-minute Kalshi game-ML bars (2025-04..2026-08; pre+live)
# ---------------------------------------------------------------------------
def interp_mid(ts_arr, mid_arr, target, max_gap=120.0):
    if target < ts_arr[0] or target > ts_arr[-1]:
        return np.nan
    pos = int(np.searchsorted(ts_arr, target))
    if pos < len(ts_arr) and ts_arr[pos] == target:
        return float(mid_arr[pos])
    lo = pos - 1
    hi = pos
    if lo < 0 or hi >= len(ts_arr):
        return np.nan
    gap = float(ts_arr[hi] - ts_arr[lo])
    if gap > max_gap or gap <= 0:
        return np.nan
    w = (target - ts_arr[lo]) / gap
    return float(mid_arr[lo] + w * (mid_arr[hi] - mid_arr[lo]))


def build_pm_entries():
    log("loading pm.db interval=1 bars and market metadata (read-only URI)...")
    con = sqlite3.connect(f"file:{PM_DB}?mode=ro", uri=True)
    cur = con.cursor()
    mids = [r[0] for r in cur.execute("SELECT DISTINCT market_id FROM pm_prices WHERE interval=1")]
    meta = {}
    for i0 in range(0, len(mids), 400):
        batch = mids[i0:i0 + 400]
        ph = ",".join("?" for _ in batch)
        for mrow in cur.execute(
            f"""SELECT market_id, sport, result, open_time, close_time, metadata
                FROM pm_markets WHERE venue='kalshi' AND market_id IN ({ph})""", batch):
            mid_id, sport, result, ot, ct, md = mrow
            exp = None
            if md:
                try:
                    exp = json.loads(md).get("expected_expiration_time")
                except Exception:
                    pass
            if result not in ("yes", "no") or not exp or not ct:
                continue
            try:
                tip = pd.Timestamp(exp.replace("Z", "+00:00")) - pd.Timedelta(minutes=180)
                close_ts = int(pd.Timestamp(ct.replace("Z", "+00:00")).timestamp())
            except Exception:
                continue
            meta[mid_id] = dict(sport=sport, result=result, tip=int(tip.timestamp()), close_ts=close_ts)
    bars = pd.read_sql("SELECT market_id, ts, yes_bid, yes_ask FROM pm_prices WHERE interval=1", con)
    con.close()
    bars = bars[bars["market_id"].isin(meta)].copy()
    bars["bid"] = bars["yes_bid"].astype(float) * 100.0
    bars["ask"] = bars["yes_ask"].astype(float) * 100.0
    bars["ts"] = bars["ts"].astype(int)
    log(f"  pm bars={len(bars):,} markets={bars['market_id'].nunique():,}")
    OFFSETS = list(range(-240, -4, 10)) + [-5] + list(range(5, 121, 10))
    rows_out = []
    ng = 0
    for mid_id, g in bars.groupby("market_id", sort=False):
        if SMOKE and ng >= 300:
            break
        ng += 1
        info = meta.get(mid_id)
        if info is None:
            continue
        g = g.sort_values("ts")
        g = g[(g["ts"] <= info["close_ts"])]
        g = g[(g["bid"] > 0) & (g["ask"] < 1) & (g["ask"] > g["bid"]) &
              ((g["ask"] - g["bid"]) <= 0.20)]
        n = len(g)
        if n < 3:
            continue
        ts_all = g["ts"].to_numpy(np.int64)
        bid_y = g["bid"].to_numpy(float)
        ask_y = g["ask"].to_numpy(float)
        hit_yes = 1.0 if info["result"] == "yes" else 0.0
        tip = info["tip"]
        for side in ("yes", "no"):
            if side == "yes":
                bid = bid_y
                ask = ask_y
                mid = (bid + ask) / 2.0
                hitv = hit_yes
            else:
                bid = 1.0 - ask_y
                ask = 1.0 - bid_y
                mid = (bid + ask) / 2.0
                hitv = 1.0 - hit_yes
            revmin = np.minimum.accumulate(ask[::-1])[::-1]
            used = set()
            for off in OFFSETS:
                if SMOKE and len(rows_out) > 40000:
                    break
                tgt = tip + int(off * 60)
                pos = int(np.searchsorted(ts_all, tgt))
                cands = [c for c in (pos - 1, pos) if 0 <= c < n]
                if not cands:
                    continue
                i = min(cands, key=lambda c: abs(int(ts_all[c]) - tgt))
                if abs(int(ts_all[i]) - tgt) > 7.5 * 60:
                    continue
                if i in used or i >= n - 1:
                    continue
                used.add(i)
                fmin = float(revmin[i + 1])
                L = float(bid[i])
                L1 = float(min(bid[i] + 0.01, ask[i] - 0.01))
                fill_B = fmin <= L + EPS
                fill_B1 = fmin <= L1 + EPS
                fill_C = fmin <= L - 0.01 + EPS
                fill_C1 = fmin <= L1 - 0.01 + EPS
                fa = ask[i + 1:]
                jB = i + 1 + int(np.flatnonzero(fa <= L + EPS)[0]) if fill_B else -1
                jC = i + 1 + int(np.flatnonzero(fa <= L - 0.01 + EPS)[0]) if fill_C else -1
                rec = {
                    "panel": "pm_db", "ticker": mid_id, "side": side, "series": "KXGAME",
                    "sport": info["sport"], "market_type": "ML",
                    "gid": mid_id.split("-")[1] if "-" in mid_id else mid_id,
                    "slate_date": pd.Timestamp(tip, unit="s", tz="UTC").tz_convert("America/New_York").strftime("%Y-%m-%d"),
                    "horizon": off, "ts": int(ts_all[i]), "mtt_min": float((tip - int(ts_all[i])) / 60.0),
                    "regime": "pregame" if off < 0 else "live",
                    "bid": L, "ask": ask[i], "mid0": mid[i],
                    "spread": ask[i] - bid[i],
                    "band": price_band(np.array([mid[i]]))[0],
                    "L_bid": L, "L_1c": L1, "queue_bid": np.nan,
                    "fill_B_bid": bool(fill_B), "fill_B_1c": bool(fill_B1),
                    "fill_C_bid": bool(fill_C), "fill_C_1c": bool(fill_C1),
                    "hit": hitv, "settled": True,
                }
                rec["drift_entry_fill_B"] = (mid[jB] - mid[i]) * 100.0 if jB >= 0 else np.nan
                rec["drift_entry_fill_C"] = (mid[jC] - mid[i]) * 100.0 if jC >= 0 else np.nan
                for hname, hs in HORIZONS_H:
                    if jB >= 0:
                        rec[f"mark_B_{hname}"] = (interp_mid(ts_all, mid, int(ts_all[jB]) + hs) - mid[jB]) * 100.0
                        rec[f"edge_B_{hname}"] = (interp_mid(ts_all, mid, int(ts_all[jB]) + hs) - L) * 100.0
                    else:
                        rec[f"mark_B_{hname}"] = np.nan
                        rec[f"edge_B_{hname}"] = np.nan
                    if jC >= 0:
                        rec[f"mark_C_{hname}"] = (interp_mid(ts_all, mid, int(ts_all[jC]) + hs) - mid[jC]) * 100.0
                        rec[f"edge_C_{hname}"] = (interp_mid(ts_all, mid, int(ts_all[jC]) + hs) - L) * 100.0
                    else:
                        rec[f"mark_C_{hname}"] = np.nan
                        rec[f"edge_C_{hname}"] = np.nan
                    rec[f"mark_A_{hname}"] = (interp_mid(ts_all, mid, int(ts_all[i]) + hs) - mid[i]) * 100.0
                rows_out.append(rec)
    out = pd.DataFrame(rows_out)
    log(f"  pm entries={len(out):,} pregame={int((out['regime']=='pregame').sum()):,} live={int((out['regime']=='live').sum()):,}")
    return out


# ---------------------------------------------------------------------------
# Guardrail-3 shadow_sim panel and common cell scoring helpers
# ---------------------------------------------------------------------------
def build_shadow_entries():
    log("loading fbq404_work/shadow_sim.parquet (diagnostic 10 dates)...")
    raw = pd.read_parquet(SHADOW_SIM).copy()
    sh = mfs.standardize_shadow_cache(SHADOW_SIM)
    min_ask = pd.to_numeric(raw["min_side_ask_pretip"], errors="coerce")
    L = pd.to_numeric(raw["L"], errors="coerce")
    bid = pd.to_numeric(raw["bid"], errors="coerce")
    ask = pd.to_numeric(raw["ask"], errors="coerce")
    mid0 = (bid + ask) / 2.0
    e = pd.DataFrame({
        "panel": "shadow",
        "ticker": raw["ticker"].astype(str),
        "side": raw["side"].astype(str),
        "series": raw["series"].astype(str),
        "sport": raw["sport"].astype(str),
        "market_type": [series_mtype(x) for x in raw["series"]],
        "gid": raw["gid"].astype(str),
        "slate_date": raw["slate_date"].astype(str),
        "horizon": 21,
        "bid": bid, "ask": ask, "mid0": mid0,
        "spread": ask - bid,
        "band": price_band(mid0.to_numpy(float)),
        "L_bid": L,
        "L_1c": np.minimum(L + 0.01, ask - 0.01),
        "hit": pd.to_numeric(raw["hit"], errors="coerce"),
        "model_p": pd.to_numeric(raw["model_p"], errors="coerce"),
        "min_ask": min_ask,
        "fill_B_bid": (min_ask <= L + EPS),
        "fill_B_1c": (min_ask <= np.minimum(L + 0.01, ask - 0.01) + EPS),
        "fill_C_bid": (min_ask <= L - 0.01 + EPS),
        "fill_C_1c": (min_ask <= np.minimum(L + 0.01, ask - 0.01) - 0.01 + EPS),
        "regime": "pregame",
        "mtt_min": pd.to_numeric(raw["minutes_to_tip"], errors="coerce"),
    })
    log(f"  shadow entries={len(e):,} tickers={e['ticker'].nunique():,} dates={e['slate_date'].nunique()}")
    return e, sh


def summarize_cells(df, group_cols, Lcol="L_bid", fillB="fill_B_bid", fillC="fill_C_bid",
                    markB=(), markC=(), min_n=15, boot=False, B=B_CELL, seed=SEED):
    rows = []
    if len(df) == 0:
        return rows
    grp = df.groupby(group_cols, sort=True, dropna=False)
    for key, sub in grp:
        if len(sub) < min_n:
            continue
        key_t = key if isinstance(key, tuple) else (key,)
        rec = {"group": {c: (k.item() if hasattr(k, "item") else k) for c, k in zip(group_cols, key_t)},
               "n": int(len(sub))}
        rec["A"] = compute_point(sub, Lcol=Lcol, fillcol=None)
        rec["B"] = compute_point(sub, Lcol=Lcol, fillcol=fillB, markcols=markB)
        rec["C"] = compute_point(sub, Lcol=Lcol, fillcol=fillC, markcols=markC)
        if boot:
            if rec["B"] and rec["B"]["n_fill"] is not None and rec["B"]["n_fill"] >= 10:
                rec["B"]["boot"] = bootstrap_metrics(
                    sub, Lcol=Lcol, fillcol=fillB, markcols=markB, B=B,
                    seed=seed + len(sub) * 7 + len(rows) * 131)
            if rec["C"] and rec["C"]["n_fill"] is not None and rec["C"]["n_fill"] >= 10:
                rec["C"]["boot"] = bootstrap_metrics(
                    sub, Lcol=Lcol, fillcol=fillC, markcols=markC, B=B,
                    seed=seed + len(sub) * 11 + len(rows) * 173)
        rows.append(rec)
    return rows


def quick_boot_cell(sub, Lcol, fillcol, markcols=(), B=200, seed=SEED):
    try:
        b = bootstrap_metrics(sub, Lcol=Lcol, fillcol=fillcol, markcols=markcols,
                              B=B, seed=seed, clusters=("gid",))
        return b.get("gid", {})
    except Exception:
        return {}


def schedule_row_panel(entries, panel, variant="bid", markB=(), markC=(), spread_cap=0.05,
                       min_n=20, boot=True, B=B_CELL):
    Lcol = "L_bid" if variant == "bid" else "L_1c"
    fillB = "fill_B_bid" if variant == "bid" else "fill_B_1c"
    fillC = "fill_C_bid" if variant == "bid" else "fill_C_1c"
    d = entries.copy()
    if "spread" in d.columns:
        d = d[d["spread"] <= spread_cap + 1e-9]
    if "settled" in d.columns:
        d = d[d["settled"] & d["hit"].notna()]
    else:
        d = d[d["hit"].notna()]
    if "regime" not in d.columns:
        d["regime"] = "pregame"
    if "market_type" not in d.columns:
        d["market_type"] = [norm_mtype(x) for x in d["market_type"]]
    d = d[d["band"].astype(str) != ""]
    rows = []
    if len(d) == 0:
        return rows
    for (sport, mt, reg, band), sub in d.groupby(["sport", "market_type", "regime", "band"], sort=True):
        if len(sub) < min_n:
            continue
        pA = compute_point(sub, Lcol=Lcol, fillcol=None)
        pB = compute_point(sub, Lcol=Lcol, fillcol=fillB, markcols=markB)
        pC = compute_point(sub, Lcol=Lcol, fillcol=fillC, markcols=markC)
        rec = {
            "panel": panel, "sport": sport, "market_type": mt, "regime": reg,
            "price_band": band, "variant": variant,
            "n_entries": int(len(sub)),
            "n_dates": int(sub["slate_date"].nunique()) if "slate_date" in sub else None,
            "n_games": int(sub["gid"].astype(str).nunique()) if "gid" in sub else None,
            "n_tickers": int(sub["ticker"].astype(str).nunique()) if "ticker" in sub else None,
            "fill_rate_B": pB["fill_rate"], "n_fill_B": pB["n_fill"],
            "fill_rate_C": pC["fill_rate"], "n_fill_C": pC["n_fill"],
            "y_all": pA["y_all"], "y_fill_B": pB["y_fill"], "y_fill_C": pC["y_fill"],
            "y_unfilled_B": pB["y_unfilled"], "y_unfilled_C": pC["y_unfilled"],
            "adverse_vs_all_B": pB["adverse_vs_all"], "adverse_vs_all_C": pC["adverse_vs_all"],
            "adverse_vs_unfilled_B": pB["adverse_vs_unfilled"],
            "fill_bias_miss_minus_hit_B": pB.get("fill_bias_miss_minus_hit"),
            "fill_bias_miss_minus_hit_C": pC.get("fill_bias_miss_minus_hit"),
            "roi_A_naive": pA["roi_uncond"], "roi_B_fill": pB["roi_fill"],
            "roi_C_fill": pC["roi_fill"], "roi_uncond_B": pB["roi_uncond"],
            "quoted_edge_cents_B": pB.get("quoted_edge_cents_fill"),
            "realized_edge_cents_B": pB.get("realized_edge_cents_fill"),
            "settlement_haircut_cents_B": pB.get("settlement_haircut_cents"),
            "settlement_haircut_ev_pct_B": pB.get("settlement_haircut_ev_pct"),
            "settlement_haircut_cents_C": pC.get("settlement_haircut_cents"),
            "settlement_haircut_ev_pct_C": pC.get("settlement_haircut_ev_pct"),
            "fill_realism_haircut_ev_pct_B": (float(100.0 * (pA["roi_uncond"] - pB["roi_fill"]))
                                              if (pA and pB and pB["roi_fill"] is not None) else None),
            "fill_realism_haircut_ev_pct_C": (float(100.0 * (pA["roi_uncond"] - pC["roi_fill"]))
                                              if (pA and pC and pC["roi_fill"] is not None) else None),
            "mean_spread_cents": float(100.0 * sub["spread"].mean()) if "spread" in sub else None,
            "mean_L": pA["mean_L"],
        }
        # markouts for B and C (post-fill mid changes)
        for mc in list(markB) + list(markC):
            tag = "B" if mc in markB else "C"
            key = mc.replace("mark_B_", "").replace("mark_C_", "").replace("mark_", "")
            mp = pB if tag == "B" else pC
            rec[f"markout_{tag}_{key}_cents"] = mp.get(f"markout_{key}_cents") if mp else None
            rec[f"haircut_{tag}_{key}_cents"] = mp.get(f"haircut_{key}_cents") if mp else None
            rec[f"haircut_{tag}_{key}_ev_pct"] = mp.get(f"haircut_{key}_ev_pct") if mp else None
            rec[f"n_mark_{tag}_{key}"] = mp.get(f"n_{key}") if mp else None
        if boot and pB and pB["n_fill"] is not None and pB["n_fill"] >= 20:
            bb = quick_boot_cell(sub, Lcol, fillB, markcols=markB, B=B,
                                 seed=SEED + len(sub) * 3 + int(len(rows)) * 97)
            rec["boot_B_gid"] = {
                "roi_fill_ci": bb.get("roi_fill"),
                "adverse_vs_all_ci": bb.get("adverse_vs_all"),
                "fill_rate_ci": bb.get("fill_rate"),
                "p_roi_fill_pos": bb.get("p_roi_fill_pos"),
                "p_adverse_all_two": bb.get("p_adverse_all_two"),
                "n_clusters": bb.get("n_clusters"),
            }
            rec["p_adverse_all_two"] = bb.get("p_adverse_all_two")
            rec["p_roi_fill_pos"] = bb.get("p_roi_fill_pos")
            for mc in markB:
                key = mc.replace("mark_B_", "").replace("mark_", "")
                rec[f"p_markout_{key}_neg"] = bb.get(f"p_markout_{key}_neg")
        rows.append(rec)
    return rows


# ---------------------------------------------------------------------------
# Candidate maker-edge re-scoring under Models A/B/C
# ---------------------------------------------------------------------------
def score_candidate(entries, name, source, panel, mask, variant="bid", claimed=None,
                    note=None, markB=(), markC=(), B=600, require_settled=True):
    d = entries[mask].copy() if len(entries) else entries
    if require_settled:
        if "settled" in d.columns:
            d = d[d["settled"] & d["hit"].notna()]
        else:
            d = d[d["hit"].notna()]
    Lcol = "L_bid" if variant == "bid" else "L_1c"
    fillB = "fill_B_bid" if variant == "bid" else "fill_B_1c"
    fillC = "fill_C_bid" if variant == "bid" else "fill_C_1c"
    rec = {
        "candidate": name, "source_study": source, "panel": panel, "variant": variant,
        "note": note, "claimed_source": claimed,
        "n_entries": int(len(d)),
        "n_dates": int(d["slate_date"].nunique()) if len(d) else 0,
        "n_games": int(d["gid"].astype(str).nunique()) if len(d) else 0,
    }
    if len(d) == 0:
        rec["status"] = "no_matching_rows"
        return rec
    pA = compute_point(d, Lcol=Lcol, fillcol=None)
    pB = compute_point(d, Lcol=Lcol, fillcol=fillB, markcols=markB)
    pC = compute_point(d, Lcol=Lcol, fillcol=fillC, markcols=markC)
    for m, p in [("A", pA), ("B", pB), ("C", pC)]:
        if p is None:
            continue
        rec[f"model_{m}"] = {
            "fill_rate": p.get("fill_rate"), "n_fill": p.get("n_fill"),
            "n_settled": p.get("n_settled"), "n_fill_settled": p.get("n_fill_settled"),
            "fill_rate_settled": p.get("fill_rate_settled"),
            "y_all": p.get("y_all"), "y_fill": p.get("y_fill"),
            "y_unfilled": p.get("y_unfilled"),
            "adverse_vs_all": p.get("adverse_vs_all"),
            "adverse_vs_unfilled": p.get("adverse_vs_unfilled"),
            "fill_bias_miss_minus_hit": p.get("fill_bias_miss_minus_hit"),
            "roi_uncond": p.get("roi_uncond"), "roi_fill": p.get("roi_fill"),
            "roi_pct": (100.0 * p.get("roi_fill")) if (m != "A" and p.get("roi_fill") is not None)
                       else (100.0 * p.get("roi_uncond") if p.get("roi_uncond") is not None else None),
            "quoted_edge_cents_fill": p.get("quoted_edge_cents_fill"),
            "settlement_haircut_cents": p.get("settlement_haircut_cents"),
            "settlement_haircut_ev_pct": p.get("settlement_haircut_ev_pct"),
        }
        for mc in list(markB) + list(markC):
            key = mc.replace("mark_B_", "").replace("mark_C_", "").replace("mark_", "")
            if p.get(f"haircut_{key}_cents") is not None and (mc in markB if m == "B" else True):
                if (m == "B" and mc in markB) or (m == "C" and mc in markC):
                    rec[f"model_{m}"][f"haircut_{key}_cents"] = p.get(f"haircut_{key}_cents")
                    rec[f"model_{m}"][f"haircut_{key}_ev_pct"] = p.get(f"haircut_{key}_ev_pct")
    if rec["n_entries"] >= 15:
        bb = quick_boot_cell(d, Lcol, fillB, markcols=markB, B=B,
                             seed=SEED + len(d) * 5)
        cc = quick_boot_cell(d, Lcol, fillC, markcols=markC, B=B,
                             seed=SEED + len(d) * 9)
        rec["boot_B_gid"] = {k: bb.get(k) for k in
                             ["roi_fill", "adverse_vs_all", "p_roi_fill_pos", "p_adverse_all_two"]}
        rec["boot_C_gid"] = {k: cc.get(k) for k in
                             ["roi_fill", "adverse_vs_all", "p_roi_fill_pos", "p_adverse_all_two"]}
        pB_fill = rec.get("model_B", {}).get("n_fill_settled") or rec.get("model_B", {}).get("n_fill") or 0
        pC_fill = rec.get("model_C", {}).get("n_fill_settled") or rec.get("model_C", {}).get("n_fill") or 0
        rec["survives_A_point"] = bool(rec.get("model_A", {}).get("roi_uncond") is not None
                                       and rec["model_A"]["roi_uncond"] > 0)
        for m, nf, bt in [("B", pB_fill, rec["boot_B_gid"]), ("C", pC_fill, rec["boot_C_gid"])]:
            roi = rec.get(f"model_{m}", {}).get("roi_fill")
            ci = bt.get("roi_fill") or [None, None]
            rec[f"survives_{m}_point"] = bool(nf >= 20 and roi is not None and roi > 0)
            rec[f"survives_{m}_ci_gid"] = bool(nf >= 20 and roi is not None and roi > 0
                                              and ci[0] is not None and ci[0] > 0)
    return rec


def paired_leg_audit(qtl_df, qtl_entries):
    log("running paired-leg accounting invariant audit...")
    d = qtl_df[["ticker", "side", "ts_epoch", "bid", "ask", "hit", "slate_date"]].copy()
    w = d.pivot_table(index=["ticker", "ts_epoch"], columns="side",
                      values=["bid", "ask", "hit"], aggfunc="first").dropna()
    if len(w) > 250000:
        w = w.sample(250000, random_state=SEED)
    by = w[("bid", "yes")].to_numpy(float)
    bn = w[("bid", "no")].to_numpy(float)
    ay = w[("ask", "yes")].to_numpy(float)
    an = w[("ask", "no")].to_numpy(float)
    hy = w[("hit", "yes")].to_numpy(float)
    hn = w[("hit", "no")].to_numpy(float)
    fy = maker_fee(by)
    fn = maker_fee(bn)
    cost_m = by + bn + fy + fn
    net_m = (hy + hn) - cost_m  # paired invariant: winning leg + dead leg combined
    gross_spread = 1.0 - (by + bn)
    cost_t = ay + an + taker_fee(ay) + taker_fee(an)
    net_t = (hy + hn) - cost_t
    out = {
        "invariant": "net_round_pnl = (hit_yes - L_yes - fee_yes) + (hit_no - L_no - fee_no); never single-leg gross PnL",
        "n_quote_pairs": int(len(w)),
        "pair_sum_hits_mean": float((hy + hn).mean()),
        "modelA_both_bids_fill": {
            "mean_gross_spread_cents": float(100.0 * gross_spread.mean()),
            "mean_net_pnl_cents": float(100.0 * net_m.mean()),
            "mean_roi": float(net_m.sum() / cost_m.sum()),
            "share_net_positive": float((net_m > 0).mean()),
            "median_net_pnl_cents": float(100.0 * np.median(net_m)),
        },
        "naive_buy_both_asks": {
            "mean_net_pnl_cents": float(100.0 * net_t.mean()),
            "mean_roi": float(net_t.sum() / cost_t.sum()),
            "share_net_positive": float((net_t > 0).mean()),
        },
    }
    # filled paired pairs from entries under B and C
    e = qtl_entries
    for model, fcol in [("B", "fill_B_bid"), ("C", "fill_C_bid")]:
        y = e[(e["side"] == "yes") & e[fcol]][["ticker", "horizon", "ts", "L_bid", "hit"]]
        n = e[(e["side"] == "no") & e[fcol]][["ticker", "horizon", "ts", "L_bid", "hit"]]
        m = y.merge(n, on=["ticker", "horizon", "ts"], suffixes=("_y", "_n"))
        if len(m) == 0:
            out[f"model{model}_both_filled_pairs"] = {"n_pairs": 0}
            continue
        ly = m["L_bid_y"].to_numpy(float)
        ln = m["L_bid_n"].to_numpy(float)
        cost = ly + ln + maker_fee(ly) + maker_fee(ln)
        net = (m["hit_y"].to_numpy(float) + m["hit_n"].to_numpy(float)) - cost
        out[f"model{model}_both_filled_pairs"] = {
            "n_pairs": int(len(m)),
            "mean_net_pnl_cents": float(100.0 * net.mean()),
            "mean_roi": float(net.sum() / cost.sum()),
            "share_net_positive": float((net > 0).mean()),
        }
    log(f"  paired pairs={out['n_quote_pairs']:,}; A net={out['modelA_both_bids_fill']['mean_net_pnl_cents']:.2f}c "
        f"ROI={100*out['modelA_both_bids_fill']['mean_roi']:.2f}%")
    return out


# ---------------------------------------------------------------------------
# Guardrail 3: mandatory maker_fill_simulator run on shadow_sim.parquet
# ---------------------------------------------------------------------------
def shadow_guardrail(shadow_e, sh):
    log("running mandatory Guardrail-3 maker_fill_simulator on shadow_sim.parquet...")
    out = {
        "input": str(SHADOW_SIM.relative_to(ROOT)),
        "n_rows": int(len(sh)),
        "n_dates": int(sh["slate_date"].nunique()),
        "n_games": int(sh["gid"].nunique()),
        "sports": sorted(sh["sport"].astype(str).unique().tolist()),
        "series": sorted(sh["series"].astype(str).unique().tolist()),
        "note": "10 ET dates (Dec 8-21, 2026) shadow cache; raw shadow_quotes.db absent (offloaded). Diagnostic sample only.",
    }
    mfs_cells = {}
    for variant, lcol_e, fcol_e, lim_col, fill_col in [
        ("bid", "L_bid", "fill_B_bid", "L_bid", "fill_bid"),
        ("bid1c", "L_1c", "fill_B_1c", "L_1c", "fill_1c"),
    ]:
        d_m = shadow_e[["hit", "ask", "model_p", "gid", "slate_date", "band"]].copy()
        d_m[lim_col] = shadow_e[lcol_e].to_numpy(float)
        d_m[fill_col] = shadow_e[fcol_e].astype(bool).to_numpy()
        cells = {"overall": mfs.cell_stats(d_m, lim_col, fill_col, B=600, seed=SEED + (1 if variant == "bid" else 2))}
        for band, sub in d_m.groupby("band"):
            if len(sub) >= 20:
                cells[str(band)] = mfs.cell_stats(sub, lim_col, fill_col, B=400, seed=SEED + len(sub))
        mfs_cells[variant] = cells
        log(f"  mfs.cell_stats {variant}: fill={cells['overall']['point'].get('fill_rate')}, "
            f"roi_fill={cells['overall']['point'].get('roi_fill')}")
    out["mfs_cell_stats"] = mfs_cells
    # Our Models B (touch-cross) and C (strict 1c through) on same shadow rows
    ours = {}
    for variant in ["bid", "1c"]:
        rows = schedule_row_panel(shadow_e, "shadow", variant=variant, min_n=20, boot=True, B=300)
        overall = score_candidate(
            shadow_e, "shadow_overall_" + variant, "Guardrail-3", "shadow_sim",
            np.ones(len(shadow_e), bool), variant=variant, B=600,
            claimed="shadow_sim fill-conditional baseline")
        ours[variant] = {"overall": overall, "by_band": rows}
    out["our_models_B_C"] = ours
    return out


# ---------------------------------------------------------------------------
# Recent candidate maker-edge re-scoring
# ---------------------------------------------------------------------------
def run_candidate_rescore(qtl_e, ladder_e, pm_e, shadow_e):
    log("re-scoring recent candidate maker edges from research logs under Models A/B/C...")
    cands = []
    # --- shadow_sim panel (FBQ-404 / 456 / 514 / 571 / 570 / 442 / 532) ---
    pmid = shadow_e["mid0"]
    pask = shadow_e["ask"]
    pspr = shadow_e["spread"]
    sh_specs = [
        ("FBQ404_P4_MAKER_L_BID", "FBQ-404", np.ones(len(shadow_e), bool), "bid",
         "shadow baseline: P4_MAKER_L all rows (no extra filter); source verdict NO EDGE",
         "P4_MAKER_L: shadow maker table, verdict NO EDGE"),
        ("XRES032_40-70_TIGHT_LE2C_BID", "XRES-032",
         (pmid >= 0.40) & (pmid < 0.70) & (pspr <= 0.02 + 1e-9), "bid",
         "mid 40-70c & spread<=2c (XRES-032 sanctioned_maker_as_audit 40-70|tight_le2c|bid)",
         "n_fill 317, fill 22.31%, adv -0.004pp, roi_fill +2.51%"),
        ("XRES032_GT70_TIGHT_LE2C_BID", "XRES-032",
         (pmid >= 0.70) & (pmid <= 1.0) & (pspr <= 0.02 + 1e-9), "bid",
         "mid >70c & spread<=2c (XRES-032 >70|tight_le2c|bid)",
         "n_fill 358, fill 18.05%, roi_fill +2.45%"),
        ("FBQ456_T60_35-70_BID_UNGATED_PROXY", "FBQ-456",
         (pask >= 0.35) & (pask <= 0.70) & (pspr <= 0.05 + 1e-9), "bid",
         "ask 35-70c; 'quiet' gate not reconstructable from shadow_sim -> UNGATED PROXY, not exact replication",
         "B|T-60|35-70|bid|quiet n_fill 364, fill 12.39%, adverse +1.88pp, roi_fill +3.52% (CI crosses)"),
        ("FBQ514_TIGHT_LE2C_BID_L1C", "FBQ-514",
         pspr <= 0.02 + 1e-9, "1c",
         "spread<=2c, bid+1c limit (tight bid1c) all shadow rows",
         "tight bid1c n_fill 21,531, fill 17.51%, roi -2.64% (CI -5.22%,+0.05%)"),
        ("FBQ514_TIGHT_LE2C_BID", "FBQ-514",
         pspr <= 0.02 + 1e-9, "bid",
         "spread<=2c, bid limit all shadow rows",
         "tight bid n_fill 21,531, fill 10.44%, roi -1.97%"),
        ("FBQ571_MODEL_EDGE_3_BID", "FBQ-571",
         (shadow_e["model_p"] - pask) >= 0.03 - 1e-9, "bid",
         "model_p - ask >= 0.03 at nearest T-45 snapshot per ticker-side (shadow_sim)",
         "n_fill 320, fill 12.38%, y_fill 56.87% vs 46.62%, adverse +10.26pp, roi_fill +5.22% CI [-5.32,+15.62]"),
        ("FBQ571_MODEL_EDGE_5_BID", "FBQ-571",
         (shadow_e["model_p"] - pask) >= 0.05 - 1e-9, "bid",
         "model_p - ask >= 0.05 (shadow_sim)",
         "MODEL_EDGE_5 bid roi_fill +4.44% (verdict NO EDGE)"),
        ("FBQ570_WIDEN_COMP_HI_BID_BASELINE_PROXY", "FBQ-570",
         np.ones(len(shadow_e), bool), "bid",
         "source shield cell had n=44/n_fill=3/3 dates (diagnostic only); not reconstructable -> full shadow baseline PROXY",
         "WIDEN_COMP_HI bid n_fill=3/44, roi_fill +98.68%, 3 dates (diagnostic); verdict NO EDGE"),
    ]
    for name, src, mask, variant, note, claimed in sh_specs:
        cands.append(score_candidate(shadow_e, name, src, "shadow_sim", mask, variant=variant,
                                     claimed=claimed, note=note, B=600))
    # --- quote_time_log panel (FBQ-400 / 456 / 514 / 442 / 533 / 252 proxies) ---
    q = qtl_e
    qask = q["ask"]
    qspr = q["spread"]
    h = q["horizon"]
    q_specs = [
        ("FBQ400_T60_BID_SPREAD_LE5C", "FBQ-400", (h == 60) & (qask >= 0.35) & (qask < 0.95) & (qspr <= 0.05 + 1e-9), "bid",
         "T-60 bin, bid, ask 35-95c, spread<=5c (settled qtl 25 dates)",
         "T-60 bid fill 7.77%, adv -8.38pp, roi_fill -2.24%, uncond +0.32%"),
        ("FBQ400_T90_BID_SPREAD_LE5C", "FBQ-400", (h == 90) & (qask >= 0.35) & (qask < 0.95) & (qspr <= 0.05 + 1e-9), "bid",
         "T-90 bin bid spread<=5c", "T-90 bid fill 12.25%, adv -7.61pp, roi_fill -2.75%, uncond +0.52%"),
        ("FBQ400_T180_BID_SPREAD_LE5C", "FBQ-400", (h == 180) & (qask >= 0.35) & (qask < 0.95) & (qspr <= 0.05 + 1e-9), "bid",
         "T-180 bin bid spread<=5c", "T-180 bid fill 19.70%, adv -5.77pp, roi_fill -1.23%, uncond +0.50%"),
        ("FBQ400_T60_BID1C_SPREAD_LE5C", "FBQ-400", (h == 60) & (qask >= 0.35) & (qask < 0.95) & (qspr <= 0.05 + 1e-9), "1c",
         "T-60 bin bid+1c spread<=5c", "T-60 bid1c fill 14.09%, adv -5.21pp, roi_fill -2.52%"),
        ("FBQ456_T60_35-70_BID_UNGATED_PROXY", "FBQ-456", (h == 60) & (qask >= 0.35) & (qask <= 0.70) & (qspr <= 0.05 + 1e-9), "bid",
         "T-60 ask 35-70c bid spread<=5c; 'quiet' regime gate not reconstructable -> UNGATED PROXY",
         "B|T-60|35-70|bid|quiet n_fill 364, fill 12.39%, adverse +1.88pp, roi_fill +3.52%"),
        ("FBQ514_TIGHT_LE2C_BID_ALLHORIZONS_PROXY", "FBQ-514", qspr <= 0.02 + 1e-9, "bid",
         "spread<=2c bid pooled across T-30/60/90/180 snapshots (proxy for baseline)",
         "tight bid n_fill 21,531, fill 10.44%, roi -1.97%"),
        ("FBQ514_TIGHT_LE2C_BID1C_ALLHORIZONS_PROXY", "FBQ-514", qspr <= 0.02 + 1e-9, "1c",
         "spread<=2c bid+1c pooled across horizons (proxy for tight bid1c)",
         "tight bid1c fill 17.51%, roi -2.64% CI [-5.22%,+0.05%]"),
        ("FBQ442_NCAAB_NFL_SIM_BID_PROXY", "FBQ-442",
         q["sport"].isin(["NCAAB", "NFL"]) & (qspr <= 0.05 + 1e-9), "bid",
         "NCAAB/NFL spread<=5c bid pooled across horizons (proxy for FBQ-442 sim_bid)",
         "sim_bid n_fill 486/3889, fill 12.50%, y_fill 54.94% vs 51.40%, adv +3.54pp, roi_fill +5.21%"),
        ("FBQ533_35-65_BID1C_UNGATED_PROXY", "FBQ-533",
         (qask >= 0.35) & (qask <= 0.65) & (qspr <= 0.05 + 1e-9), "1c",
         "ask 35-65c bid+1c pooled horizons; MORNING_LAG_5 gate omitted -> UNGATED PROXY",
         "MORNING_LAG_5 ALL bid1c n_fill 47/141, fill 33.33%, roi_fill +37.16% (10 shadow dates)"),
        ("FBQ252_NFL_35-50_BID_PROXY", "FBQ-252",
         (q["sport"] == "NFL") & (qask >= 0.35) & (qask < 0.50) & (qspr <= 0.05 + 1e-9), "bid",
         "NFL ask 35-50c bid pooled horizons; toxicity decile gate omitted -> PROXY",
         "F2 NFL [0.35,0.50) tox decile 7 maker_roi +2.33% (fold-only diagnostic)"),
    ]
    for name, src, mask, variant, note, claimed in q_specs:
        cands.append(score_candidate(qtl_e, name, src, "qtl", mask, variant=variant,
                                     claimed=claimed, note=note, B=600))
    # --- L2 ladder depth-based segments (new, Dec 23-25) ---
    L = ladder_e
    lmask_prop_nba = (L["sport"] == "NBA") & (L["market_type"] == "prop") & (L["spread"] <= 0.05 + 1e-9)
    lmask_all = L["spread"] <= 0.05 + 1e-9
    for name, src, mask, variant, note, claimed in [
        ("L2_LADDER_NBA_PROPS_BID_DEPTH", "XRES-037", lmask_prop_nba, "bid",
         "ladder NBA player props spread<=5c, queue-depth Model C (depth<=1 contract or 1c through), 5m markout; settled subset NBA only",
         "new L2 depth probe (Dec 23-25)"),
        ("L2_LADDER_ALL_SPORT_MTYPE_BID_DEPTH", "XRES-037", lmask_all, "bid",
         "ladder all sports/market types spread<=5c, Models A/B/C + 5m markout",
         "new L2 depth probe (Dec 23-25)"),
        ("L2_LADDER_ALL_SPORT_MTYPE_BID1C_DEPTH", "XRES-037", lmask_all, "1c",
         "ladder all sports/market types spread<=5c, bid+1c Models A/B/C + 5m markout",
         "new L2 depth probe (Dec 23-25)"),
    ]:
        cands.append(score_candidate(L, name, src, "ladder", mask, variant=variant,
                                     claimed=claimed, note=note,
                                     markB=("mark_B_300s",), markC=("mark_C_300s",),
                                     B=600, require_settled=False))
    # --- pm.db minute-bar segments (ML pregame + live; 15/30/60/300s markouts) ---
    P = pm_e
    for name, mask, note in [
        ("L2_PM_ML_PREGAME_BID", P["regime"] == "pregame", "pm.db Kalshi game ML 1-min bars, pregame offsets T-240..T-5, Models A/B/C, interpolated 15/30s + 60/300s markouts"),
        ("L2_PM_ML_LIVE_BID", P["regime"] == "live", "pm.db Kalshi game ML 1-min bars, live 1Q offsets T+5..T+120 (all pregame/live rows pre-flag), live regime probe"),
        ("L2_PM_ML_ALL_BID", np.ones(len(P), bool), "pm.db Kalshi game ML 1-min bars pooled pregame+live"),
    ]:
        cands.append(score_candidate(P, name, "XRES-037", "pm_db", mask, variant="bid",
                                     claimed="new live-regime minute-bar probe (Apr 2025-Aug 2026)",
                                     note=note,
                                     markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
                                     markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
                                     B=600, require_settled=True))
    return cands


# ---------------------------------------------------------------------------
# Multiplicity and consolidated haircut lookup
# ---------------------------------------------------------------------------
def add_schedule_flags_and_multiplicity(rows, family):
    if not rows:
        return {"family": family, "n_cells": 0, "n_adverse_tests": 0, "n_roi_tests": 0}
    p_adv = []
    idx_adv = []
    p_roi = []
    idx_roi = []
    for i, r in enumerate(rows):
        nfB = r.get("n_fill_B") or 0
        roiB = r.get("roi_B_fill")
        ciB = ((r.get("boot_B_gid") or {}).get("roi_fill") or [None, None])
        ppos = r.get("p_roi_fill_pos")
        r["survives_B_point"] = bool(nfB >= 20 and roiB is not None and roiB > 0)
        r["survives_C_point"] = bool((r.get("n_fill_C") or 0) >= 20 and r.get("roi_C_fill") is not None and r["roi_C_fill"] > 0)
        r["survives_B_ci_gid"] = bool(nfB >= 20 and roiB is not None and roiB > 0
                                      and ciB[0] is not None and ciB[0] > 0)
        if r.get("p_adverse_all_two") is not None and nfB >= 20:
            p_adv.append(r["p_adverse_all_two"]); idx_adv.append(i)
        if ppos is not None and nfB >= 20:
            p_roi.append(max(0.0, min(1.0, 1.0 - ppos))); idx_roi.append(i)
        r["p_roi_le0_one_sided"] = (max(0.0, min(1.0, 1.0 - ppos)) if ppos is not None else None)
    if p_adv:
        qbh = bh_adjust(p_adv); qhm = holm_adjust(p_adv)
        for j, i in enumerate(idx_adv):
            rows[i]["q_bh_adverse"] = float(qbh[j]); rows[i]["q_holm_adverse"] = float(qhm[j])
        n_adv_sig = int(sum(1 for q in qhm if q < 0.05))
    else:
        n_adv_sig = 0
    if p_roi:
        qbh = bh_adjust(p_roi); qhm = holm_adjust(p_roi)
        for j, i in enumerate(idx_roi):
            rows[i]["q_bh_roi_le0"] = float(qbh[j]); rows[i]["q_holm_roi_le0"] = float(qhm[j])
        n_roi_sig = int(sum(1 for q in qbh if q < 0.10))
    else:
        n_roi_sig = 0
    for r in rows:
        if r.get("survives_B_ci_gid") and r.get("q_bh_roi_le0") is not None:
            r["survives_B_sig_bh10"] = bool(r["q_bh_roi_le0"] < 0.10)
        else:
            r["survives_B_sig_bh10"] = False
    return {"family": family, "n_cells": len(rows), "n_adverse_tests": len(p_adv),
            "n_roi_tests": len(p_roi), "n_holm_adverse_sig_05": n_adv_sig,
            "n_bh_roi_sig_10": n_roi_sig}


def _merge_into(dst, prefix, src, fields):
    if not src:
        return False
    got = False
    for f in fields:
        if f in src and src[f] is not None:
            dst[f"{prefix}_{f}"] = src[f]
            got = True
    return got


def build_consolidated_schedule(qtl_sched, ladder_sched, pm_sched):
    def find(rows, sport, mt, reg, band):
        for r in rows:
            if (r["sport"] == sport and r["market_type"] == mt and r["regime"] == reg
                    and r["price_band"] == band):
                return r
        return None
    qf = ["n_entries", "n_dates", "n_games", "n_fill_B", "n_fill_C", "fill_rate_B", "fill_rate_C",
          "y_all", "y_fill_B", "y_fill_C", "adverse_vs_all_B", "adverse_vs_all_C",
          "adverse_vs_unfilled_B", "fill_bias_miss_minus_hit_B",
          "roi_A_naive", "roi_B_fill", "roi_C_fill",
          "settlement_haircut_cents_B", "settlement_haircut_ev_pct_B",
          "settlement_haircut_cents_C", "settlement_haircut_ev_pct_C",
          "fill_realism_haircut_ev_pct_B", "fill_realism_haircut_ev_pct_C",
          "p_roi_fill_pos", "q_bh_roi_le0", "q_holm_adverse", "survives_B_point", "survives_B_ci_gid"]
    lf = ["n_entries", "n_fill_B", "n_fill_C", "fill_rate_B", "fill_rate_C",
          "markout_B_300s_cents", "haircut_B_300s_cents", "haircut_B_300s_ev_pct",
          "markout_C_300s_cents", "haircut_C_300s_cents", "haircut_C_300s_ev_pct",
          "settlement_haircut_cents_B", "settlement_haircut_ev_pct_B", "roi_B_fill"]
    pf = ["n_entries", "n_fill_B", "n_fill_C", "fill_rate_B", "fill_rate_C",
          "roi_A_naive", "roi_B_fill", "roi_C_fill", "adverse_vs_all_B", "fill_bias_miss_minus_hit_B",
          "settlement_haircut_cents_B", "settlement_haircut_ev_pct_B",
          "fill_realism_haircut_ev_pct_B", "fill_realism_haircut_ev_pct_C"]
    for h in ["15s", "30s", "60s", "300s"]:
        pf += [f"markout_B_{h}_cents", f"haircut_B_{h}_cents", f"haircut_B_{h}_ev_pct",
               f"markout_C_{h}_cents", f"haircut_C_{h}_cents", f"haircut_C_{h}_ev_pct"]
    grid = []
    for sport in SPORT_SET:
        for mt in MARKET_TYPES:
            for reg in ("pregame", "live"):
                if mt == "ML":
                    band_order = BANDS
                else:
                    band_order = BANDS
                for bname, _, _ in band_order:
                    row = {"sport": sport, "market_type": mt, "regime": reg, "price_band": bname}
                    sources = []
                    qr = find(qtl_sched, sport, mt, reg, bname)
                    lr = find(ladder_sched, sport, mt, reg, bname)
                    pr = find(pm_sched, sport, mt, reg, bname)
                    if qr and _merge_into(row, "qtl", qr, qf):
                        sources.append("qtl")
                    if lr and _merge_into(row, "ladder", lr, lf):
                        sources.append("ladder")
                    if pr and _merge_into(row, "pm", pr, pf):
                        sources.append("pm_db")
                    row["sources"] = sources
                    row["available"] = bool(sources)
                    # preferred point estimate for the lookup table
                    hc_c = hc_ev = basis = None
                    if pr and pr.get("haircut_B_60s_cents") is not None:
                        hc_c = pr["haircut_B_60s_cents"]; hc_ev = pr.get("haircut_B_60s_ev_pct")
                        basis = "pm_db_postfill_60s_mid_markout_ModelB"
                    elif lr and lr.get("haircut_B_300s_cents") is not None:
                        hc_c = lr["haircut_B_300s_cents"]; hc_ev = lr.get("haircut_B_300s_ev_pct")
                        basis = "ladder_postfill_300s_mid_markout_ModelB"
                    elif qr and qr.get("settlement_haircut_cents_B") is not None:
                        hc_c = qr["settlement_haircut_cents_B"]; hc_ev = qr.get("settlement_haircut_ev_pct_B")
                        basis = "qtl_settlement_edge_haircut_ModelB"
                    elif pr and pr.get("settlement_haircut_cents_B") is not None:
                        hc_c = pr["settlement_haircut_cents_B"]; hc_ev = pr.get("settlement_haircut_ev_pct_B")
                        basis = "pm_db_settlement_haircut_ModelB"
                    row["adverse_selection_haircut_cents"] = hc_c
                    row["adverse_selection_haircut_ev_pct"] = hc_ev
                    row["haircut_basis"] = basis
                    # selective fill bias (pp)
                    sb = None
                    if qr and qr.get("adverse_vs_all_B") is not None:
                        sb = 100.0 * qr["adverse_vs_all_B"]
                    elif pr and pr.get("adverse_vs_all_B") is not None:
                        sb = 100.0 * pr["adverse_vs_all_B"]
                    elif lr and lr.get("adverse_vs_all_B") is not None:
                        sb = 100.0 * lr["adverse_vs_all_B"]
                    row["selective_fill_bias_pp_ModelB"] = sb
                    # fill realism haircut
                    fr = None; frs = None
                    for cand_src in (qr, lr, pr):
                        if cand_src and cand_src.get("fill_realism_haircut_ev_pct_B") is not None:
                            fr = cand_src["fill_realism_haircut_ev_pct_B"]
                            frs = cand_src.get("fill_realism_haircut_ev_pct_C")
                            break
                    row["fill_realism_haircut_ev_pct_B"] = fr
                    row["fill_realism_haircut_ev_pct_C"] = frs
                    grid.append(row)
    return grid


# ---------------------------------------------------------------------------
# Overall summaries and main
# ---------------------------------------------------------------------------
def overall_block(df, Lcol="L_bid", fillB="fill_B_bid", fillC="fill_C_bid",
                  markB=(), markC=(), B=B_BOOT, seed=SEED):
    if df is None or len(df) < 10:
        return {}
    out = {
        "A": compute_point(df, Lcol=Lcol, fillcol=None),
        "B": compute_point(df, Lcol=Lcol, fillcol=fillB, markcols=markB),
        "C": compute_point(df, Lcol=Lcol, fillcol=fillC, markcols=markC),
    }
    out["B"]["boot"] = bootstrap_metrics(df, Lcol=Lcol, fillcol=fillB, markcols=markB, B=B, seed=seed + 1)
    out["C"]["boot"] = bootstrap_metrics(df, Lcol=Lcol, fillcol=fillC, markcols=markC, B=B, seed=seed + 2)
    return out


def markouts_A(df, cols, Lcol="L_bid"):
    L = df[Lcol].to_numpy(float)
    out = {}
    for c in cols:
        if c not in df.columns:
            continue
        v = df[c].to_numpy(float)
        ok = np.isfinite(v)
        if not ok.any():
            continue
        key = c.replace("mark_A_", "")
        mm = float(v[ok].mean())
        ml = float(L[ok].mean())
        out[f"markout_{key}_cents"] = mm
        out[f"haircut_{key}_cents"] = -mm
        out[f"haircut_{key}_ev_pct"] = (-mm / ml) if ml > 0 else None
        out[f"n_{key}"] = int(ok.sum())
    return out


def coverage_stats(qtl_df, ladder_df, pm_e):
    out = {}
    if qtl_df is not None and len(qtl_df):
        gaps = qtl_df.sort_values(["ticker", "side", "ts_epoch"]).groupby(["ticker", "side"])["ts_epoch"].diff().dropna()
        out["qtl_rows"] = int(len(qtl_df))
        out["qtl_tickers"] = int(qtl_df["ticker"].nunique())
        out["qtl_dates"] = int(qtl_df["slate_date"].nunique())
        out["qtl_games"] = int(qtl_df["gid"].nunique())
        out["qtl_quote_gap_s_median"] = float(gaps.median()) if len(gaps) else None
        out["qtl_quote_gap_s_p05"] = float(gaps.quantile(0.05)) if len(gaps) else None
        out["qtl_sports"] = sorted(qtl_df["sport"].astype(str).unique().tolist())
        out["qtl_market_types"] = sorted(qtl_df["mtype"].astype(str).unique().tolist())
        out["qtl_series_count"] = int(qtl_df["series"].nunique())
    if ladder_df is not None and len(ladder_df):
        gaps = ladder_df.sort_values(["ticker", "ts"]).groupby("ticker")["ts"].diff()
        gaps_s = gaps.dropna().dt.total_seconds()
        out["ladder_rows"] = int(len(ladder_df))
        out["ladder_tickers"] = int(ladder_df["ticker"].nunique())
        out["ladder_dates"] = sorted(ladder_df["slate_date"].unique().tolist())
        out["ladder_ticker_gap_s_median"] = float(gaps_s.median()) if len(gaps_s) else None
        out["ladder_ticker_gap_s_p25"] = float(gaps_s.quantile(0.25)) if len(gaps_s) else None
        out["ladder_settled_tickers"] = int(ladder_df.loc[ladder_df["settled"], "ticker"].nunique())
        out["ladder_live_rows"] = 0
        out["ladder_sports"] = sorted(ladder_df["sport"].astype(str).unique().tolist())
        out["ladder_market_types"] = sorted(ladder_df["mtype"].astype(str).unique().tolist())
    if pm_e is not None and len(pm_e):
        out["pm_entries"] = int(len(pm_e))
        out["pm_markets_tickers"] = int(pm_e["ticker"].nunique())
        out["pm_dates"] = int(pm_e["slate_date"].nunique())
        out["pm_date_min"] = str(pm_e["slate_date"].min())
        out["pm_date_max"] = str(pm_e["slate_date"].max())
        out["pm_pregame_entries"] = int((pm_e["regime"] == "pregame").sum())
        out["pm_live_entries"] = int((pm_e["regime"] == "live").sum())
        out["pm_sports"] = sorted(pm_e["sport"].astype(str).unique().tolist())
    return out


def main():
    log(f"XRES-037 start (SMOKE={SMOKE}, B_BOOT={B_BOOT}, B_CELL={B_CELL})")
    results_df = load_results_df()
    results_map = load_results_map()
    qtl_e, qtl_df = build_qtl_entries(results_df)
    ladder_e, ladder_df = build_ladder_entries(results_map)
    pm_e = build_pm_entries()
    shadow_e, sh = build_shadow_entries()
    cov = coverage_stats(qtl_df, ladder_df, pm_e)
    log("full entries built; running paired-leg invariant + Guardrail-3 shadow sim")
    paired = paired_leg_audit(qtl_df, qtl_e)
    guard = shadow_guardrail(shadow_e, sh)
    # ---- filter tight-spread slices used for headline tables/schedule ----
    q5 = qtl_e[qtl_e["spread"] <= 0.05 + 1e-9].copy()
    l5 = ladder_e[ladder_e["spread"] <= 0.05 + 1e-9].copy()
    p5 = pm_e[pm_e["spread"] <= 0.05 + 1e-9].copy()
    # fixed lists of candidate codes and variant names
    code_cols_q = ["qtl_haircut_300s_cents", "qtl_markout_300s_cents"]
    log("computing headline overall tables per panel...")
    overalls = {}
    overalls["qtl_bid"] = overall_block(q5, "L_bid", "fill_B_bid", "fill_C_bid",
                                        markB=(), markC=(), B=B_BOOT, seed=SEED + 10)
    overalls["qtl_1c"] = overall_block(q5, "L_1c", "fill_B_1c", "fill_C_1c",
                                       markB=(), markC=(), B=B_BOOT, seed=SEED + 20)
    # qtl entry->next snapshot mid diagnostic for filled orders
    q5["mark_next_B"] = np.where(q5["fill_B_bid"], q5["mark_next"], np.nan)
    q5["mark_next_C"] = np.where(q5["fill_C_bid"], q5["mark_next"], np.nan)
    q5["mark_last_B"] = np.where(q5["fill_B_bid"], q5["mark_last"], np.nan)
    q5["mark_last_C"] = np.where(q5["fill_C_bid"], q5["mark_last"], np.nan)
    overalls["qtl_bid"]["entry_next_snapshot_markout"] = markouts_A(q5, ["mark_next_B", "mark_next_C", "mark_last_B", "mark_last_C"])
    overalls["ladder_bid"] = overall_block(l5, "L_bid", "fill_B_bid", "fill_C_bid",
                                           markB=("mark_B_300s",), markC=("mark_C_300s",),
                                           B=B_BOOT, seed=SEED + 30)
    overalls["ladder_1c"] = overall_block(l5, "L_1c", "fill_B_1c", "fill_C_1c",
                                          markB=("mark_B_300s",), markC=("mark_C_300s",),
                                          B=B_BOOT, seed=SEED + 40)
    overalls["pm_bid"] = overall_block(p5, "L_bid", "fill_B_bid", "fill_C_bid",
                                       markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
                                       markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
                                       B=B_BOOT, seed=SEED + 50)
    overalls["pm_bid"]["modelA_markouts"] = markouts_A(
        p5, ["mark_A_15s", "mark_A_30s", "mark_A_60s", "mark_A_300s"])
    for reg in ["pregame", "live"]:
        sub = p5[p5["regime"] == reg]
        overalls[f"pm_bid_{reg}"] = overall_block(
            sub, "L_bid", "fill_B_bid", "fill_C_bid",
            markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
            markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
            B=B_BOOT, seed=SEED + 60 + (0 if reg == "pregame" else 1))
        overalls[f"pm_bid_{reg}"]["modelA_markouts"] = markouts_A(
            sub, ["mark_A_15s", "mark_A_30s", "mark_A_60s", "mark_A_300s"])
    log("computing segmented cell tables...")
    seg = {}
    seg["qtl_by_sport_mtype"] = summarize_cells(
        q5, ["sport", "market_type"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=(), markC=(), min_n=20, boot=True, B=300, seed=SEED + 100)
    seg["qtl_by_band"] = summarize_cells(
        q5, ["band"], "L_bid", "fill_B_bid", "fill_C_bid", min_n=20, boot=True, B=300, seed=SEED + 110)
    seg["qtl_by_sport_band"] = summarize_cells(
        q5, ["sport", "band"], "L_bid", "fill_B_bid", "fill_C_bid", min_n=20, boot=True, B=300, seed=SEED + 120)
    seg["ladder_by_sport_mtype"] = summarize_cells(
        l5, ["sport", "market_type"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=("mark_B_300s",), markC=("mark_C_300s",), min_n=20, boot=True, B=300, seed=SEED + 130)
    seg["ladder_by_band"] = summarize_cells(
        l5, ["band"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=("mark_B_300s",), markC=("mark_C_300s",), min_n=20, boot=True, B=300, seed=SEED + 140)
    seg["pm_by_regime"] = summarize_cells(
        p5, ["regime"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
        markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
        min_n=20, boot=True, B=300, seed=SEED + 150)
    seg["pm_by_sport_regime"] = summarize_cells(
        p5, ["sport", "regime"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
        markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
        min_n=20, boot=True, B=300, seed=SEED + 160)
    seg["pm_by_regime_band"] = summarize_cells(
        p5, ["regime", "band"], "L_bid", "fill_B_bid", "fill_C_bid",
        markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
        markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
        min_n=20, boot=True, B=300, seed=SEED + 170)
    log("computing haircut schedule tables...")
    qtl_sched = schedule_row_panel(q5, "qtl", variant="bid", markB=(), markC=(),
                                   spread_cap=0.05, min_n=20, boot=True, B=300)
    ladder_sched = schedule_row_panel(l5, "ladder", variant="bid",
                                      markB=("mark_B_300s",), markC=("mark_C_300s",),
                                      spread_cap=0.05, min_n=20, boot=True, B=300)
    pm_sched = schedule_row_panel(p5, "pm_db", variant="bid",
                                  markB=("mark_B_15s", "mark_B_30s", "mark_B_60s", "mark_B_300s"),
                                  markC=("mark_C_15s", "mark_C_30s", "mark_C_60s", "mark_C_300s"),
                                  spread_cap=0.05, min_n=20, boot=True, B=300)
    formal = {}
    for nm, rows in [("qtl", qtl_sched), ("ladder", ladder_sched), ("pm_db", pm_sched),
                     ("shadow_bid", guard["our_models_B_C"]["bid"]["by_band"]),
                     ("shadow_1c", guard["our_models_B_C"]["1c"]["by_band"])]:
        formal[nm] = add_schedule_flags_and_multiplicity(rows, nm)
    log("building consolidated haircut lookup grid...")
    schedule = build_consolidated_schedule(qtl_sched, ladder_sched, pm_sched)
    log("re-scoring candidates...")
    candidates = run_candidate_rescore(qtl_e, ladder_e, pm_e, shadow_e)
    # segment survival summary from schedule tables
    survival = {"rule": "Model B/C point survives if n_fill>=20 and fill-conditional ROI>0; CI survives if gid cluster bootstrap 95% CI lower>0; BH q<0.10 additionally required for sig_bl10",
                "schedule_cells": [{"panel": r["panel"], "sport": r["sport"], "market_type": r["market_type"],
                                    "regime": r["regime"], "price_band": r["price_band"],
                                    "variant": r["variant"], "n_entries": r["n_entries"],
                                    "n_fill_B": r.get("n_fill_B"), "n_fill_C": r.get("n_fill_C"),
                                    "fill_rate_B": r.get("fill_rate_B"), "fill_rate_C": r.get("fill_rate_C"),
                                    "roi_A_naive": r.get("roi_A_naive"), "roi_B_fill": r.get("roi_B_fill"),
                                    "roi_C_fill": r.get("roi_C_fill"),
                                    "adverse_vs_all_B": r.get("adverse_vs_all_B"),
                                    "settlement_haircut_cents_B": r.get("settlement_haircut_cents_B"),
                                    "fill_realism_haircut_ev_pct_B": r.get("fill_realism_haircut_ev_pct_B"),
                                    "survives_B_point": r.get("survives_B_point"),
                                    "survives_C_point": r.get("survives_C_point"),
                                    "survives_B_ci_gid": r.get("survives_B_ci_gid"),
                                    "survives_B_sig_bh10": r.get("survives_B_sig_bh10"),
                                    "p_roi_fill_pos": r.get("p_roi_fill_pos"),
                                    "q_bh_roi_le0": r.get("q_bh_roi_le0"),
                                    "q_holm_adverse": r.get("q_holm_adverse")}
                                   for rows in (qtl_sched, ladder_sched, pm_sched) for r in rows],
                "candidates_survival": [{"candidate": c["candidate"], "source": c["source_study"],
                                         "panel": c["panel"], "variant": c["variant"],
                                         "n_entries": c.get("n_entries"), "n_dates": c.get("n_dates"),
                                         "n_games": c.get("n_games"),
                                         "fill_rate_B": (c.get("model_B") or {}).get("fill_rate"),
                                         "n_fill_B": (c.get("model_B") or {}).get("n_fill"),
                                         "n_fill_settled_B": (c.get("model_B") or {}).get("n_fill_settled"),
                                         "roi_A_naive": (c.get("model_A") or {}).get("roi_uncond"),
                                         "roi_B_fill": (c.get("model_B") or {}).get("roi_fill"),
                                         "roi_C_fill": (c.get("model_C") or {}).get("roi_fill"),
                                         "adverse_vs_all_B": (c.get("model_B") or {}).get("adverse_vs_all"),
                                         "survives_B_point": c.get("survives_B_point"),
                                         "survives_C_point": c.get("survives_C_point"),
                                         "survives_B_ci_gid": c.get("survives_B_ci_gid"),
                                         "survives_C_ci_gid": c.get("survives_C_ci_gid"),
                                         "boot_B_roi_ci": (c.get("boot_B_gid") or {}).get("roi_fill"),
                                         "boot_C_roi_ci": (c.get("boot_C_gid") or {}).get("roi_fill")}
                                        for c in candidates]}
    summary = {
        "study_id": "XRES-037",
        "title": "Kalshi L2 Orderbook Fill Realism & 15s/30s/60s Post-Fill Adverse Selection Haircut Audit",
        "authored_by": "X Alpha Scanner",
        "sources": ["https://x.com/samuelbelo/status/2135780281101492640",
                    "https://x.com/0xyanni/status/2136477579452502146"],
        "generated_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "research_only": True,
        "seed": SEED,
        "config": {
            "smoke": SMOKE, "B_BOOT": B_BOOT, "B_CELL": B_CELL,
            "spread_cap": 0.05, "order_qty_contracts": ORDER_QTY,
            "maker_fee_formula": "ceil(0.0175*p*(1-p)*100)/100",
            "taker_fee_formula": "ceil(0.07*p*(1-p)*100)/100",
            "price_bands": [b[0] for b in BANDS],
            "no_go_guardrail_notes": [
                "No synthetic-ask / translated_main_fair ROI used; all quotes are real Kalshi bid/ask or pm.db Kalshi bars.",
                "ET slate_date derived from game_start_utc/tip converted to America/New_York; no raw UTC [:10] joins.",
                "Guardrail-3 maker_fill_simulator.cell_stats run on fbq404_work/shadow_sim.parquet; raw shadow_quotes.db absent.",
                "Paired-leg accounting invariant enforced: paired binary positions evaluated on net round PnL only.",
                "@0xyanni paired-leg derivative structures and maker orders have no fill/RFQ/EV claims beyond descriptive research."
            ],
            "model_definitions": {
                "A_naive": "Immediate fill at posted entry bid (paper backtest, 100% fill); for paired case also both bids/both asks.",
                "B_touch_cross": "Resting maker limit order fills only if a subsequent snapshot/bar best ask (trade proxy) reaches or crosses L (min future ask <= L).",
                "C_queue_depth": "qtl/ladder: fill only if later ask <= L AND displayed side bid depth <= ORDER_QTY=1 contract, OR ask strictly trades through L by >=1c. pm_db: strict through by >=1c only (no depth in pm.db).",
                "fill_timing": "Adverse-selection markouts use the first snapshot/bar where the fill condition is met (chronological).",
                "markout": "Post-fill mid markout in cents/share = (mid_{t+h} - mid_fill)*100; buyer haircut = -markout; EV% = haircut / L.",
                "settlement_haircut": "quoted edge (mid0 - L) minus realized edge (hit - L - maker_fee); EV% = haircut / cost.",
                "fill_realism_haircut": "Model A naive uncond ROI minus Model B/C fill-conditional ROI (in EV percentage points)."
            },
            "markout_sources": {
                "qtl": "No sub-hour marks: quote cadence median ~30 min (min ~12 min); marks at next snapshot / last snapshot only, plus exact settlement.",
                "ladder": "Split-panel L2 depth probe Dec 23-25: 5m (300s) post-fill markout at nearest snapshot +/-90s and settlement for NBA props overlap.",
                "pm_db": "1-minute Kalshi ML bars Apr 2025-Aug 2026: 15s/30s linear interpolation (bracket gap <=120s), 60s/300s exact/nearest; pregame and live regimes.",
                "shadow_sim": "10 dates Dec 8-21 2026 diagnostic fill-conditional cache (Guardrail-3), no intraday markout horizons."
            }
        },
        "coverage": cov,
        "paired_leg_invariant_audit": paired,
        "guardrail3_shadow_fill_simulator": guard,
        "overall": overalls,
        "segmented": seg,
        "schedule_qtl": qtl_sched,
        "schedule_ladder": ladder_sched,
        "schedule_pm_db": pm_sched,
        "formal_multiplicity": formal,
        "haircut_schedule": schedule,
        "candidate_rescore": candidates,
        "segment_survival": survival,
    }
    summary = clean(summary)
    OUT_JSON.write_text(json.dumps(summary, indent=2))
    log(f"wrote JSON {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes)")
    try:
        write_report(summary)
        log(f"wrote MD {OUT_MD} ({OUT_MD.stat().st_size:,} bytes)")
    except Exception as e:
        log(f"report writer failed: {e!r}")
        raise
    log("done")


def write_report(summary):
    OUT_MD.write_text("# XRES-037 placeholder\n\nSmoke report placeholder; full report writer pending.\n")


if __name__ == "__main__":
    main()
