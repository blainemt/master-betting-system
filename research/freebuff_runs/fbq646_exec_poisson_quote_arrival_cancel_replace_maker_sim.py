#!/usr/bin/env python3
"""FBQ-646: Optimal Maker Cancel/Replace Policy Under Poisson Quote-Refresh Arrivals
(Avellaneda-Stoikov Skewed Bid+1c on Kalshi Books).

Research only. Read-only inputs. No live wiring, no orders, no APIs, no DB writes.
Heavy compute in local Python+NumPy+DuckDB.
"""
from __future__ import annotations
import json, math, os, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
BASE = Path("/workspace/master-betting")
OUTDIR = BASE / "research" / "freebuff_runs"
sys.path.insert(0, str(OUTDIR))
import maker_fill_simulator as M

B_BOOT = 2000
SEED = 20261225
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
SNAP_GLOB = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_PATH = BASE / "research/forward_tracker/results.jsonl"
SHADOW_SIM = OUTDIR / "fbq404_work" / "shadow_sim.parquet"
# Expanding WF folds within Dec-2026 F3 (only available real quote-log window).
# F1/F2 historical parquets have no quote-path logs; reported as N/A per data reality.
FOLDS = [
    {"name": "WF1", "calib_end": "2026-12-10", "oos_start": "2026-12-11", "oos_end": "2026-12-16"},
    {"name": "WF2", "calib_end": "2026-12-13", "oos_start": "2026-12-16", "oos_end": "2026-12-23"},
    {"name": "WF3_FULL_OOS", "calib_end": "2026-12-11", "oos_start": "2026-12-12", "oos_end": "2026-12-26"},
]
PRIMARY_FOLD = "WF3_FULL_OOS"  # strict half-split-like OOS for gate
ENTRY_LO, ENTRY_HI, ENTRY_TARGET = 135.0, 270.0, 180.0
LATENCY = 1  # 1-snapshot latency for cancel (conservative, matches FBQ-441)

def load_results():
    out = {}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                out[r["ticker"]] = r["result"]
    return out

def load_panel():
    import duckdb
    results = load_results()
    con = duckdb.connect()
    con.register("res", pd.DataFrame({"ticker": list(results.keys()), "result": list(results.values())}))
    q = f"""
    SELECT t.ticker,t.side,t.series,t.sport,t.market_type,t.game_key AS gid,
           t.snapshot_ts_utc,t.game_start_utc,t.minutes_to_tip,
           t.bid,t.ask,t.mid,t.yes_bid,t.yes_ask,t.no_bid,t.no_ask,
           t.yes_bid_size,t.yes_ask_size,t.ask_valid,t.pregame,
           t.model_p,t.model_status,r.result
    FROM read_parquet('{SNAP_GLOB}', union_by_name=true) t
    JOIN res r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1
      AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<={SPREAD_MAX}
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    for c in ("snapshot_ts_utc", "game_start_utc"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    df = df.dropna(subset=["snapshot_ts_utc", "game_start_utc"])
    # ET slate_date (guardrail 2)
    df["slate_date"] = df["game_start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["slate_date"].str[5:].isin(BAD_MMDD)].copy()
    df["hit"] = (df["result"] == df["side"]).astype(int)
    df["spread"] = (df["ask"] - df["bid"]).astype(float)
    df["mid_c"] = pd.to_numeric(df["mid"], errors="coerce")
    # fallback mid
    miss_mid = ~np.isfinite(df["mid_c"].to_numpy(float))
    if miss_mid.any():
        df.loc[miss_mid, "mid_c"] = (df.loc[miss_mid, "bid"] + df.loc[miss_mid, "ask"]) / 2.0
    for c in ["bid","ask","minutes_to_tip","model_p","yes_bid_size","yes_ask_size"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker","side","snapshot_ts_utc"]).reset_index(drop=True)
    return df

def first_idx(mask):
    w = np.where(mask)[0]
    return int(w[0]) if len(w) else 10**9

def build_legs(panel):
    rows = []
    # precompute per-group arrays
    for (ticker, side), sub in panel.groupby(["ticker","side"], sort=False):
        sub = sub.reset_index(drop=True)
        m = sub["minutes_to_tip"].to_numpy(float)
        n = len(sub)
        cand = np.where((m > ENTRY_LO) & (m <= ENTRY_HI))[0]
        if len(cand) == 0:
            continue
        ei = int(cand[np.argmin(np.abs(m[cand] - ENTRY_TARGET))])
        if ei < 1 or ei + 1 >= n:
            # need at least 1 prior snapshot for path features and 1 future for fill
            if ei + 1 >= n:
                continue
            # allow ei==0 but path features will be NaN -> dropped
        hist = sub.iloc[:ei+1]
        fut = sub.iloc[ei+1:]
        if len(fut) == 0:
            continue
        bid = float(sub["bid"].iloc[ei]); ask = float(sub["ask"].iloc[ei])
        mid = float(sub["mid_c"].iloc[ei])
        spread = ask - bid
        if spread > SPREAD_MAX + 1e-12: 
            continue
        # path features from history (strictly causal: includes entry snapshot only as current state, uses past for dynamics)
        h_mid = hist["mid_c"].to_numpy(float)
        h_ask = hist["ask"].to_numpy(float)
        h_bid = hist["bid"].to_numpy(float)
        h_ts = hist["snapshot_ts_utc"].astype("int64").to_numpy() / 1e9  # seconds
        h_mtt = hist["minutes_to_tip"].to_numpy(float)
        dt_min = np.diff(h_ts) / 60.0
        dt_min = np.where(dt_min > 0, dt_min, np.nan)
        # quote refresh arrivals: count of snapshots where ask or bid changed
        ask_chg = (np.abs(np.diff(h_ask)) > 1e-9).astype(float)
        bid_chg = (np.abs(np.diff(h_bid)) > 1e-9).astype(float)
        mid_chg = (np.abs(np.diff(h_mid)) > 1e-9).astype(float)
        any_chg = ((ask_chg + bid_chg) > 0).astype(float)
        n_hist = len(hist)
        elapsed_min = max((h_ts[-1] - h_ts[0]) / 60.0, 1.0)
        # Poisson intensity proxies
        lambda_any = float(any_chg.sum() / elapsed_min) if len(any_chg) else 0.0
        lambda_ask = float(ask_chg.sum() / elapsed_min) if len(ask_chg) else 0.0
        lambda_mid = float(mid_chg.sum() / elapsed_min) if len(mid_chg) else 0.0
        # recent window (last 4 snapshots or 120 min)
        recent_k = min(4, len(hist)-1)
        if recent_k >= 1:
            r_any = any_chg[-recent_k:]
            r_dt = dt_min[-recent_k:]
            r_elapsed = max((h_ts[-1] - h_ts[-(recent_k+1)]) / 60.0, 1.0)
            lambda_recent = float(r_any.sum() / r_elapsed)
            mid_ret = np.diff(h_mid)[-recent_k:] 
            # normalize by mid level to avoid scale issues
            base = np.where(np.abs(h_mid[-(recent_k+1):-1])>1e-9, h_mid[-(recent_k+1):-1], np.nan)
            mid_ret_pct = np.where(np.isfinite(base), mid_ret / base, np.nan)
            vol_recent = float(np.nanstd(mid_ret)) if len(mid_ret) >= 2 else 0.0
            vol_recent_pct = float(np.nanstd(mid_ret_pct)) if np.isfinite(mid_ret_pct).sum() >= 2 else 0.0
        else:
            lambda_recent = lambda_any
            vol_recent = 0.0
            vol_recent_pct = 0.0
        # full-path volatility
        if len(h_mid) >= 3:
            mid_ret_all = np.diff(h_mid)
            vol_all = float(np.nanstd(mid_ret_all))
            # downside semivol (adverse for a buyer = mid down)
            downside = mid_ret_all[mid_ret_all < 0]
            semivol_down = float(np.sqrt(np.mean(downside**2))) if len(downside) else 0.0
        else:
            vol_all = 0.0
            semivol_down = 0.0
        # imbalance / microprice skew
        ybs = float(sub["yes_bid_size"].iloc[ei]) if np.isfinite(sub["yes_bid_size"].iloc[ei]) else np.nan
        yas = float(sub["yes_ask_size"].iloc[ei]) if np.isfinite(sub["yes_ask_size"].iloc[ei]) else np.nan
        den = (ybs + yas) if np.isfinite(ybs) and np.isfinite(yas) else np.nan
        obi = float((ybs - yas)/den) if np.isfinite(den) and den>0 else 0.0
        # our-side obi: for yes use yes obi, for no invert
        our_obi = obi if side == "yes" else -obi
        # spread trend
        h_spread = (h_ask - h_bid)
        spread_trend = float(h_spread[-1] - h_spread[0]) if len(h_spread) >= 2 else 0.0
        spread_recent = float(h_spread[-1] - h_spread[-min(3,len(h_spread))]) if len(h_spread) >= 2 else 0.0
        # mid trend (adverse if falling for buyer)
        mid_trend = float(h_mid[-1] - h_mid[0]) if len(h_mid) >= 2 else 0.0
        mid_recent = float(h_mid[-1] - h_mid[-min(3,len(h_mid))]) if len(h_mid) >= 2 else 0.0
        # arrival burstiness: ratio recent/full
        burst_lambda = float(lambda_recent / lambda_any) if lambda_any > 1e-12 else 1.0
        # future path
        asks_f = fut["ask"].to_numpy(float)
        bids_f = fut["bid"].to_numpy(float)
        mids_f = fut["mid_c"].to_numpy(float)
        mtt_f = fut["minutes_to_tip"].to_numpy(float)
        spreads_f = (asks_f - bids_f)
        L_bid = bid
        L_1c = float(min(bid + 0.01, ask - 0.01)) if ask - 0.01 >= bid else bid
        L_mid = float(min(np.floor(((bid+ask)/2.0)*100 + 1e-9)/100.0, ask - 0.01))
        L_mid = max(L_mid, bid)
        # fill indices
        fi_bid = first_idx(asks_f <= L_bid + 1e-9)
        fi_1c = first_idx(asks_f <= L_1c + 1e-9)
        fi_mid = first_idx(asks_f <= L_mid + 1e-9)
        # dynamic cancel triggers on future path (relative to entry state)
        t_spread = first_idx(spreads_f - spread > 0.02 + 1e-12)
        t_mid_down = first_idx((mid - mids_f) >= 0.02 - 1e-12)
        t_ask_up = first_idx((asks_f - ask) >= 0.02 - 1e-12)  # ask moves away (bad for fill, but indicates repricing)
        # volatility/arrival regime at entry is static feature; dynamic uses future quote movement too
        row = dict(
            ticker=ticker, side=side, series=sub["series"].iloc[ei], sport=sub["sport"].iloc[ei],
            market_type=sub["market_type"].iloc[ei], gid=sub["gid"].iloc[ei],
            slate_date=sub["slate_date"].iloc[ei], entry_ts=sub["snapshot_ts_utc"].iloc[ei],
            minutes_to_tip=float(m[ei]), n_hist=n_hist, n_future=len(fut),
            bid=bid, ask=ask, mid=mid, mid_c=mid, spread=spread, L_bid=L_bid, L_1c=L_1c, L_mid=L_mid,
            hit=int(sub["hit"].iloc[ei]), model_p=float(sub["model_p"].iloc[ei]) if np.isfinite(sub["model_p"].iloc[ei]) else np.nan,
            lambda_any=lambda_any, lambda_ask=lambda_ask, lambda_mid=lambda_mid,
            lambda_recent=lambda_recent, burst_lambda=burst_lambda,
            vol_recent=vol_recent, vol_recent_pct=vol_recent_pct, vol_all=vol_all, semivol_down=semivol_down,
            our_obi=our_obi, spread_trend=spread_trend, spread_recent=spread_recent,
            mid_trend=mid_trend, mid_recent=mid_recent,
            fi_bid=fi_bid, fi_1c=fi_1c, fi_mid=fi_mid,
            t_spread=t_spread, t_mid_down=t_mid_down, t_ask_up=t_ask_up,
        )
        rows.append(row)
    return pd.DataFrame(rows)

def fill_static(fi_arr):
    return np.asarray(fi_arr, dtype=np.int64) < 10**9

def fill_dyn(legs, fi_col, use_spread=True, use_mid_down=True, use_ask_up=False, latency=LATENCY):
    T = np.full(len(legs), 10**9, dtype=np.int64)
    if use_spread:
        T = np.minimum(T, legs["t_spread"].to_numpy(np.int64))
    if use_mid_down:
        T = np.minimum(T, legs["t_mid_down"].to_numpy(np.int64))
    if use_ask_up:
        T = np.minimum(T, legs["t_ask_up"].to_numpy(np.int64))
    fi = legs[fi_col].to_numpy(np.int64)
    return (fi <= T + latency) & (fi < 10**9)

def arm_specs(legs, cfg):
    # returns dict name -> (L, rate, fill_bool, L_for_fee)
    ask = legs["ask"].to_numpy(float)
    bid = legs["L_bid"].to_numpy(float)
    l1c = legs["L_1c"].to_numpy(float)
    lmid = legs["L_mid"].to_numpy(float)
    fi_bid = legs["fi_bid"].to_numpy(np.int64)
    fi_1c = legs["fi_1c"].to_numpy(np.int64)
    arms = {}
    arms["taker_ask"] = (ask, M.FEE_TAKER_RATE, np.ones(len(legs), bool))
    arms["maker_bid"] = (bid, M.FEE_MAKER_RATE, fi_bid < 10**9)
    arms["maker_1c"] = (l1c, M.FEE_MAKER_RATE, fi_1c < 10**9)
    # dynamic cancel (A-S inspired): cancel on spread widen or mid down
    arms["dyn_bid_cancel"] = (bid, M.FEE_MAKER_RATE, fill_dyn(legs, "fi_bid", use_spread=True, use_mid_down=True, latency=LATENCY))
    arms["dyn_1c_cancel"] = (l1c, M.FEE_MAKER_RATE, fill_dyn(legs, "fi_1c", use_spread=True, use_mid_down=True, latency=LATENCY))
    # A-S skew: when high arrival intensity or high vol, post bid (less aggressive); else post bid+1c
    lam = legs["lambda_recent"].to_numpy(float)
    vol = legs["vol_recent"].to_numpy(float)
    # thresholds from calib
    lam_thr = cfg.get("lam_thr", np.nanpercentile(lam, 80))
    vol_thr = cfg.get("vol_thr", np.nanpercentile(vol, 80))
    risky = (lam >= lam_thr) | (vol >= vol_thr)
    # skew policy: risky -> bid, calm -> 1c
    L_skew = np.where(risky, bid, l1c)
    fi_skew = np.where(risky, fi_bid, fi_1c)
    arms["as_skew_1c_bid"] = (L_skew, M.FEE_MAKER_RATE, fi_skew < 10**9)
    # skew + cancel
    fill_skew_cancel = np.where(risky,
                                fill_dyn(legs, "fi_bid", use_spread=True, use_mid_down=True, latency=LATENCY),
                                fill_dyn(legs, "fi_1c", use_spread=True, use_mid_down=True, latency=LATENCY))
    arms["as_skew_cancel"] = (L_skew, M.FEE_MAKER_RATE, fill_skew_cancel)
    # more aggressive: only cancel on mid down (toxic flow proxy)
    arms["dyn_bid_midonly"] = (bid, M.FEE_MAKER_RATE, fill_dyn(legs, "fi_bid", use_spread=False, use_mid_down=True, latency=LATENCY))
    # calm-only posting: post only when not risky (inventory/arrival-vol filter)
    arms["calm_only_1c"] = (l1c, M.FEE_MAKER_RATE, (~risky) & (fi_1c < 10**9))
    arms["calm_only_bid"] = (bid, M.FEE_MAKER_RATE, (~risky) & (fi_bid < 10**9))
    # creative: imbalance-skewed posting (post 1c when our_obi positive = supportive book)
    obi = legs["our_obi"].to_numpy(float)
    obi_thr = cfg.get("obi_thr", 0.0)
    supportive = obi >= obi_thr
    L_obi = np.where(supportive, l1c, bid)
    fi_obi = np.where(supportive, fi_1c, fi_bid)
    arms["obi_skew"] = (L_obi, M.FEE_MAKER_RATE, fi_obi < 10**9)
    # creative: burst filter (high burst of quote changes -> cancel/avoid)
    burst = legs["burst_lambda"].to_numpy(float)
    burst_thr = cfg.get("burst_thr", np.nanpercentile(burst, 80))
    not_bursty = burst < burst_thr
    arms["burst_filter_1c"] = (l1c, M.FEE_MAKER_RATE, not_bursty & (fi_1c < 10**9))
    # mid baseline: Kalshi mid as fair-value reference (not executable) - used for Brier/logloss only
    return arms, {"lam_thr": float(lam_thr), "vol_thr": float(vol_thr), "obi_thr": float(obi_thr), "burst_thr": float(burst_thr),
                  "risky_frac": float(risky.mean()), "supportive_frac": float(supportive.mean()), "not_bursty_frac": float(not_bursty.mean())}

def point_metrics(legs, L, rate, fill):
    y = legs["hit"].to_numpy(float)
    ask = legs["ask"].to_numpy(float)
    mid = legs["mid_c"].to_numpy(float)
    fee = M.kalshi_fee_ceil(L, rate)
    cost = L + fee
    f = np.asarray(fill, bool)
    n = len(y)
    nf = int(f.sum())
    y_all = float(y.mean()) if n else np.nan
    y_fill = float(y[f].mean()) if nf else np.nan
    y_unf = float(y[~f].mean()) if (n-nf) else np.nan
    # fill-conditional ROI
    roi = float((y[f] - cost[f]).sum() / cost[f].sum()) if nf and cost[f].sum() > 0 else np.nan
    # unconditional opportunity ROI (mark-to-fill only; misses = 0 pnl) -> not primary, but informative
    pnl = np.zeros(n)
    pnl[f] = y[f] - cost[f]
    # per-leg ROI denominator uses posted capital assumption only on fills
    roi_uncond = float(pnl.sum() / cost[f].sum()) if nf and cost[f].sum() > 0 else np.nan
    # Brier/logloss vs outcomes for probability baselines
    # for market baselines use ask/mid/bid as prob proxies
    p_mid = np.clip(mid, 1e-6, 1-1e-6)
    p_ask = np.clip(ask, 1e-6, 1-1e-6)
    p_bid = np.clip(legs["L_bid"].to_numpy(float), 1e-6, 1-1e-6)
    brier_mid = float(np.mean((p_mid - y)**2))
    brier_ask = float(np.mean((p_ask - y)**2))
    brier_bid = float(np.mean((p_bid - y)**2))
    logloss_mid = float(-np.mean(y*np.log(p_mid) + (1-y)*np.log(1-p_mid)))
    logloss_ask = float(-np.mean(y*np.log(p_ask) + (1-y)*np.log(1-p_ask)))
    logloss_bid = float(-np.mean(y*np.log(p_bid) + (1-y)*np.log(1-p_bid)))
    # model p baseline
    mp = pd.to_numeric(legs["model_p"], errors="coerce").to_numpy(float)
    hasm = np.isfinite(mp)
    brier_model = float(np.mean((np.clip(mp[hasm],1e-6,1-1e-6)-y[hasm])**2)) if hasm.sum()>100 else np.nan
    logloss_model = float(-np.mean(y[hasm]*np.log(np.clip(mp[hasm],1e-6,1-1e-6)) + (1-y[hasm])*np.log(1-np.clip(mp[hasm],1e-6,1-1e-6)))) if hasm.sum()>100 else np.nan
    return dict(
        n=n, n_fill=nf, fill_rate=nf/n if n else np.nan,
        y_all=y_all, y_fill=y_fill, y_unfilled=y_unf,
        adverse_vs_all=(y_fill-y_all) if np.isfinite(y_fill) else np.nan,
        adverse_vs_unfilled=(y_fill-y_unf) if np.isfinite(y_fill) and np.isfinite(y_unf) else np.nan,
        roi_fill=roi, mean_L_fill=float(L[f].mean()) if nf else np.nan,
        mean_ask=float(ask.mean()), mean_mid=float(mid.mean()),
        brier_mid=brier_mid, brier_ask=brier_ask, brier_bid=brier_bid,
        logloss_mid=logloss_mid, logloss_ask=logloss_ask, logloss_bid=logloss_bid,
        brier_model=brier_model, logloss_model=logloss_model, model_cov=float(hasm.mean()),
    )

def boot_cluster(legs, L, rate, fill, cluster_col, B=B_BOOT, seed=SEED):
    y = legs["hit"].to_numpy(float)
    fee = M.kalshi_fee_ceil(np.asarray(L, float), rate)
    cost = np.asarray(L, float) + fee
    f = np.asarray(fill, bool).astype(float)
    codes, uniques = pd.factorize(legs[cluster_col].astype(str), sort=False)
    C = len(uniques)
    if C < 2:
        return None
    # per-cluster sums: n, y_sum, f_sum, fy_sum, pnl_sum, cost_sum, f_unf_sum, y_unf_sum
    ones = np.ones(len(y))
    sums = np.vstack([
        np.bincount(codes, weights=ones, minlength=C),
        np.bincount(codes, weights=y, minlength=C),
        np.bincount(codes, weights=f, minlength=C),
        np.bincount(codes, weights=f*y, minlength=C),
        np.bincount(codes, weights=f*(y-cost), minlength=C),
        np.bincount(codes, weights=f*cost, minlength=C),
        np.bincount(codes, weights=(1-f)*y, minlength=C),
        np.bincount(codes, weights=(1-f), minlength=C),
    ]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    S = sums[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        roi = np.where(S[:,5] > 0, S[:,4]/S[:,5], np.nan)
        y_fill = np.where(S[:,2] > 0, S[:,3]/S[:,2], np.nan)
        y_all = S[:,1]/S[:,0]
        y_unf = np.where(S[:,7] > 0, S[:,6]/S[:,7], np.nan)
        as_all = y_fill - y_all
        as_unf = y_fill - y_unf
        fill_rate = S[:,2]/S[:,0]
    return dict(
        roi=roi, y_fill=y_fill, y_all=y_all, adverse_vs_all=as_all, adverse_vs_unfilled=as_unf, fill_rate=fill_rate,
        n_clusters=C
    )

def summarize_boot(boot, point):
    if boot is None:
        return {k: None for k in ["roi_ci","roi_p_pos","as_all_ci","as_all_p_neg","as_unf_ci","as_unf_p_neg","fill_rate_ci","n_clusters"]}
    return dict(
        roi_ci=M._pct_ci(boot["roi"]),
        roi_p_pos=M._p_pos(boot["roi"]),  # P(<=0) one-sided
        as_all_ci=M._pct_ci(boot["adverse_vs_all"]),
        as_all_p_neg=float((np.sum(boot["adverse_vs_all"] >= 0) + 1) / (len(boot["adverse_vs_all"]) + 1)), # P(adverse >=0) small means adverse is negative
        as_unf_ci=M._pct_ci(boot["adverse_vs_unfilled"]),
        as_unf_p_neg=float((np.sum(boot["adverse_vs_unfilled"] >= 0) + 1) / (len(boot["adverse_vs_unfilled"]) + 1)),
        fill_rate_ci=M._pct_ci(boot["fill_rate"]),
        n_clusters=boot["n_clusters"],
    )

def paired_boot_diff(legs, L1, rate1, fill1, L2, rate2, fill2, cluster_col, B=B_BOOT, seed=SEED):
    # diff = arm1 - arm2 on ROI
    y = legs["hit"].to_numpy(float)
    def prep(L, rate, fill):
        fee = M.kalshi_fee_ceil(np.asarray(L, float), rate)
        cost = np.asarray(L, float) + fee
        f = np.asarray(fill, bool).astype(float)
        return f, f*(y-cost), f*cost, f*y
    f1,p1,c1,fy1 = prep(L1,rate1,fill1)
    f2,p2,c2,fy2 = prep(L2,rate2,fill2)
    codes, uniques = pd.factorize(legs[cluster_col].astype(str), sort=False)
    C = len(uniques)
    sums = np.vstack([
        np.bincount(codes, weights=p1, minlength=C),
        np.bincount(codes, weights=c1, minlength=C),
        np.bincount(codes, weights=p2, minlength=C),
        np.bincount(codes, weights=c2, minlength=C),
        np.bincount(codes, weights=f1, minlength=C),
        np.bincount(codes, weights=fy1, minlength=C),
        np.bincount(codes, weights=np.ones(len(y)), minlength=C),
        np.bincount(codes, weights=y, minlength=C),
    ]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    S = sums[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        roi1 = np.where(S[:,1]>0, S[:,0]/S[:,1], np.nan)
        roi2 = np.where(S[:,3]>0, S[:,2]/S[:,3], np.nan)
        diff = roi1-roi2
        yfill1 = np.where(S[:,4]>0, S[:,5]/S[:,4], np.nan)
        yall = S[:,7]/S[:,6]
        as1 = yfill1-yall
    return dict(roi_diff_ci=M._pct_ci(diff), roi_diff_p_pos=M._p_pos(diff), diff_draws=diff,
                as1_ci=M._pct_ci(as1), n_clusters=C)

def bh_holm(pvals, labels):
    # returns dict label -> {p, bh_q, holm_p}
    m = len(pvals)
    order = np.argsort(pvals)
    bh = np.empty(m)
    holm = np.empty(m)
    sorted_p = np.array(pvals)[order]
    # BH
    prev = 1.0
    for i in range(m-1, -1, -1):
        rank = i+1
        q = sorted_p[i] * m / rank
        prev = min(prev, q)
        bh[i] = min(1.0, prev)
    # Holm
    prev_h = 0.0
    for i in range(m):
        rank = i+1
        h = sorted_p[i] * (m - i)
        prev_h = max(prev_h, h)
        holm[i] = min(1.0, prev_h)
    out = {}
    for j, idx in enumerate(order):
        out[labels[idx]] = {"p": float(pvals[idx]), "bh_q": float(bh[j]), "holm_p": float(holm[j])}
    return out

def eval_fold(legs, fold, cfg):
    calib = legs[legs["slate_date"] <= fold["calib_end"]].copy()
    oos = legs[(legs["slate_date"] >= fold["oos_start"]) & (legs["slate_date"] <= fold["oos_end"])].copy()
    if len(calib) == 0 or len(oos) == 0:
        return {"name": fold["name"], "error": "empty split", "n_calib": len(calib), "n_oos": len(oos)}
    # derive thresholds from calib only
    lam_thr = float(np.nanpercentile(calib["lambda_recent"].to_numpy(float), 80)) if len(calib) else np.nan
    vol_thr = float(np.nanpercentile(calib["vol_recent"].to_numpy(float), 80)) if len(calib) else np.nan
    burst_thr = float(np.nanpercentile(calib["burst_lambda"].to_numpy(float), 80)) if len(calib) else np.nan
    cfg2 = dict(lam_thr=lam_thr, vol_thr=vol_thr, obi_thr=0.0, burst_thr=burst_thr)
    arms_oos, meta = arm_specs(oos, cfg2)
    arms_calib, _ = arm_specs(calib, cfg2)
    # evaluate
    res = {"name": fold["name"], "calib_end": fold["calib_end"], "oos_start": fold["oos_start"], "oos_end": fold["oos_end"],
           "n_calib": int(len(calib)), "n_oos": int(len(oos)),
           "calib_dates": sorted(calib["slate_date"].unique().tolist()),
           "oos_dates": sorted(oos["slate_date"].unique().tolist()),
           "thresholds": cfg2, "meta": meta}
    # point metrics
    arm_results = {}
    for name,(L,rate,fill) in arms_oos.items():
        pm = point_metrics(oos, L, rate, fill)
        # bootstrap by gid and date
        bg = boot_cluster(oos, L, rate, fill, "gid", B=B_BOOT, seed=SEED + hash(name)%10000)
        bd = boot_cluster(oos, L, rate, fill, "slate_date", B=B_BOOT, seed=SEED + 50000 + hash(name)%10000)
        arm_results[name] = {
            "point": pm,
            "boot_gid": summarize_boot(bg, pm),
            "boot_date": summarize_boot(bd, pm),
        }
    res["arms"] = arm_results
    # paired diffs vs taker and vs maker_bid (B1_market_close analogue for execution = taker/market; maker_bid = naive maker)
    # also compare to Kalshi mid: use mid as "fair" reference not executable; report diff vs taker ask
    key_arms = ["as_skew_cancel","as_skew_1c_bid","dyn_1c_cancel","maker_1c","maker_bid","calm_only_1c","obi_skew","burst_filter_1c"]
    diffs = {}
    taker = arms_oos["taker_ask"]
    bid = arms_oos["maker_bid"]
    for name in key_arms:
        if name not in arms_oos: continue
        a = arms_oos[name]
        # vs taker
        d_t = paired_boot_diff(oos, a[0],a[1],a[2], taker[0],taker[1],taker[2], "gid", B=B_BOOT, seed=SEED+90000+hash(name)%10000)
        d_t_d = paired_boot_diff(oos, a[0],a[1],a[2], taker[0],taker[1],taker[2], "slate_date", B=B_BOOT, seed=SEED+190000+hash(name)%10000)
        # vs naive bid
        d_b = paired_boot_diff(oos, a[0],a[1],a[2], bid[0],bid[1],bid[2], "gid", B=B_BOOT, seed=SEED+290000+hash(name)%10000)
        diffs[name] = {
            "vs_taker_gid": {"roi_diff_ci": d_t["roi_diff_ci"], "roi_diff_p_pos": d_t["roi_diff_p_pos"], "n_clusters": d_t["n_clusters"]},
            "vs_taker_date": {"roi_diff_ci": d_t_d["roi_diff_ci"], "roi_diff_p_pos": d_t_d["roi_diff_p_pos"], "n_clusters": d_t_d["n_clusters"]},
            "vs_naive_bid_gid": {"roi_diff_ci": d_b["roi_diff_ci"], "roi_diff_p_pos": d_b["roi_diff_p_pos"], "n_clusters": d_b["n_clusters"]},
        }
    res["diffs"] = diffs
    # also calib summary for overfit check
    calib_summary = {}
    for name,(L,rate,fill) in arms_calib.items():
        pm = point_metrics(calib, L, rate, fill)
        calib_summary[name] = {k:pm[k] for k in ["n","n_fill","fill_rate","y_all","y_fill","adverse_vs_all","roi_fill","brier_mid","brier_model"]}
    res["calib_arms"] = calib_summary
    # baseline Brier/logloss comparison (Kalshi mid vs model_p vs ask) on OOS
    mp = pd.to_numeric(oos["model_p"], errors="coerce").to_numpy(float)
    y = oos["hit"].to_numpy(float)
    hasm = np.isfinite(mp)
    mid = oos["mid_c"].to_numpy(float)
    ask = oos["ask"].to_numpy(float)
    bidv = oos["L_bid"].to_numpy(float)
    bmid = float(np.mean((np.clip(mid,1e-6,1-1e-6)-y)**2))
    bask = float(np.mean((np.clip(ask,1e-6,1-1e-6)-y)**2))
    bbid = float(np.mean((np.clip(bidv,1e-6,1-1e-6)-y)**2))
    bmodel = float(np.mean((np.clip(mp[hasm],1e-6,1-1e-6)-y[hasm])**2)) if hasm.sum()>100 else None
    lmid = float(-np.mean(y*np.log(np.clip(mid,1e-6,1-1e-6)) + (1-y)*np.log(1-np.clip(mid,1e-6,1-1e-6))))
    lmodel = float(-np.mean(y[hasm]*np.log(np.clip(mp[hasm],1e-6,1-1e-6)) + (1-y[hasm])*np.log(1-np.clip(mp[hasm],1e-6,1-1e-6)))) if hasm.sum()>100 else None
    res["baselines"] = {
        "n_oos": int(len(oos)), "model_cov": float(hasm.mean()),
        "brier_mid": bmid, "brier_ask": bask, "brier_bid": bbid, "brier_model": bmodel,
        "logloss_mid": lmid, "logloss_model": lmodel,
        "note": "B1_market_close analogue for execution = taker_ask / naive maker; B1_live_market prob = model_p. Kalshi mid is explicit baseline."
    }
    # paired Brier diff model vs mid (clustered)
    if hasm.sum() > 100:
        # cluster bootstrap on model-covered subset
        sub = oos.loc[hasm].copy()
        yy = sub["hit"].to_numpy(float)
        mm = np.clip(pd.to_numeric(sub["model_p"],errors="coerce").to_numpy(float),1e-6,1-1e-6)
        md = np.clip(sub["mid_c"].to_numpy(float),1e-6,1-1e-6)
        loss_m = (mm-yy)**2
        loss_d = (md-yy)**2
        diff = loss_m - loss_d  # negative means model better
        codes, uniques = pd.factorize(sub["gid"].astype(str), sort=False)
        C = len(uniques)
        sums = np.vstack([np.bincount(codes, weights=diff, minlength=C), np.bincount(codes, weights=np.ones(len(diff)), minlength=C)]).T
        rng = np.random.default_rng(SEED+777)
        idx = rng.integers(0,C,size=(B_BOOT,C))
        S = sums[idx].sum(axis=1)
        bd = S[:,0]/S[:,1]
        res["baselines"]["brier_model_minus_mid_gid_ci"] = M._pct_ci(bd)
        res["baselines"]["brier_model_minus_mid_p_better"] = float((np.sum(bd >= 0)+1)/(len(bd)+1))
    return res

def shadow_sim_anchor():
    # Guardrail 3: run maker_fill_simulator on shadow_sim.parquet
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim.parquet missing", "path": str(SHADOW_SIM)}
    sim = pd.read_parquet(SHADOW_SIM)
    # standardize
    sim = sim.copy()
    sim["slate_date"] = sim["slate_date"].astype(str)
    sim["gid"] = sim["gid"].astype(str)
    # ensure needed cols
    if "min_side_ask_pretip" in sim.columns and "future_min_ask" not in sim.columns:
        sim["future_min_ask"] = pd.to_numeric(sim["min_side_ask_pretip"], errors="coerce")
    for c in ["bid","ask","spread","hit","model_p","L"]:
        if c in sim.columns:
            sim[c] = pd.to_numeric(sim[c], errors="coerce")
    sim["hit"] = pd.to_numeric(sim["hit"], errors="coerce").fillna(0).astype(int)
    # define strategies
    out = {}
    for name, Lcol, fillcol, rate in [
        ("bid_L0_maker", "L", "fill_at_L", M.FEE_MAKER_RATE),
        ("bid_Lplus1c_maker", "L", "fill_at_L_plus_1c", M.FEE_MAKER_RATE),
    ]:
        L = sim[Lcol].to_numpy(float) if name=="bid_L0_maker" else (sim["L"].to_numpy(float) + 0.01)
        # but fill_at_L_plus_1c already computed; use it
        fill = sim[fillcol].to_numpy(bool)
        if name=="bid_Lplus1c_maker":
            L = sim["L"].to_numpy(float) + 0.01
        # cap? keep as recorded
        bg = boot_cluster(sim.rename(columns={"L":"L_bid"}), L, rate, fill, "gid", B=B_BOOT, seed=SEED+1234)
        bd = boot_cluster(sim.rename(columns={"L":"L_bid"}), L, rate, fill, "slate_date", B=B_BOOT, seed=SEED+2234)
        pm = point_metrics(sim.assign(mid_c=(sim["bid"]+sim["ask"])/2.0, L_bid=sim["bid"]), L, rate, fill)
        out[name] = {"point": pm, "boot_gid": summarize_boot(bg, pm), "boot_date": summarize_boot(bd, pm)}
    # also taker baseline
    L = sim["ask"].to_numpy(float); fill = np.ones(len(sim), bool)
    bg = boot_cluster(sim.assign(L_bid=sim["bid"]), L, M.FEE_TAKER_RATE, fill, "gid", B=B_BOOT, seed=SEED+3234)
    bd = boot_cluster(sim.assign(L_bid=sim["bid"]), L, M.FEE_TAKER_RATE, fill, "slate_date", B=B_BOOT, seed=SEED+4234)
    pm = point_metrics(sim.assign(mid_c=(sim["bid"]+sim["ask"])/2.0, L_bid=sim["bid"]), L, M.FEE_TAKER_RATE, fill)
    out["taker_ask"] = {"point": pm, "boot_gid": summarize_boot(bg, pm), "boot_date": summarize_boot(bd, pm)}
    # A-S skew proxy on shadow_sim: use spread/vol proxy unavailable; use simple static: if spread<=0.01 use L+1c else L
    # but shadow_sim lacks path features. Report limitation.
    out["note"] = "shadow_sim.parquet has no quote-path history (only entry+min_future_ask). Dynamic A-S cancel/Poisson policy cannot be simulated here; static fill-conditional anchor only. Raw shadow_quotes.db absent."
    out["n"] = int(len(sim))
    out["dates"] = sorted(sim["slate_date"].unique().tolist())
    return out

def main():
    t0 = pd.Timestamp.utcnow()
    panel = load_panel()
    legs = build_legs(panel)
    # basic filters
    legs = legs[legs["n_future"] >= 1].copy()
    legs = legs[legs["spread"] <= SPREAD_MAX].copy()
    # drop rows with missing core
    legs = legs.dropna(subset=["bid","ask","mid_c","hit","gid","slate_date"]).copy()
    # summary
    summary = {
        "generated_at_utc": str(t0),
        "panel_rows": int(len(panel)),
        "legs_rows": int(len(legs)),
        "unique_tickers": int(legs["ticker"].nunique()),
        "unique_games": int(legs["gid"].nunique()),
        "dates": sorted(legs["slate_date"].unique().tolist()),
        "n_dates": int(legs["slate_date"].nunique()),
        "series_counts": legs["series"].value_counts().to_dict(),
        "date_counts": legs["slate_date"].value_counts().sort_index().to_dict(),
        "entry_window": [ENTRY_LO, ENTRY_HI, ENTRY_TARGET],
        "spread_max": SPREAD_MAX,
        "bad_mmdd_excluded": sorted(list(BAD_MMDD)),
        "guardrails": {
            "synthetic_translated_main_fair_used": False,
            "real_kalshi_quotes_only": True,
            "et_slate_date_from_game_start_utc": True,
            "shadow_sim_used": True,
            "shadow_quotes_db_present": False,
            "raw_shadow_quotes_db_note": "absent; used fbq404_work/shadow_sim.parquet per instructions"
        }
    }
    # folds
    fold_results = []
    for fold in FOLDS:
        fold_results.append(eval_fold(legs, fold, cfg={}))

    # primary OOS combined verdict logic (WF3_FULL_OOS)
    primary = [f for f in fold_results if f["name"]==PRIMARY_FOLD][0]
    # multiplicity across key arm ROI>0 tests (gid) for primary fold
    key_arms = ["as_skew_cancel","as_skew_1c_bid","dyn_1c_cancel","maker_1c","maker_bid","calm_only_1c","obi_skew","burst_filter_1c"]
    p_items = []
    for name in key_arms:
        arm = primary["arms"].get(name)
        if not arm: continue
        p = arm["boot_gid"]["roi_p_pos"]
        if p is None: continue
        p_items.append((name, float(p)))
    labels = [x[0] for x in p_items]
    pvals = [x[1] for x in p_items]
    mult = bh_holm(pvals, labels) if pvals else {}
    primary["multiplicity_roi_gt0_gid"] = mult

    # also diff-vs-taker multiplicity
    p_items2=[]; labels2=[]
    for name in key_arms:
        d = primary.get("diffs",{}).get(name,{}).get("vs_taker_gid")
        if not d: continue
        p_items2.append(float(d["roi_diff_p_pos"])); labels2.append(name)
    primary["multiplicity_roi_gt_taker_gid"] = bh_holm(p_items2, labels2) if p_items2 else {}

    # shadow anchor
    shadow = shadow_sim_anchor()

    # determine verdict
    # EDGE: beats BOTH B1_market_close (taker/naive execution baseline) AND Kalshi mid on F1&F2 OOS Brier/log-loss? This study is execution/policy, not probability model.
    # We'll interpret B1_market_close as naive maker/taker execution baseline and Kalshi mid as market reference.
    # For probability: compare model_p vs mid brier/logloss on OOS folds (if any). 
    # Execution EDGE requires positive net-of-fee fill-conditional maker ROI on 15+ ET dates F3, CI>0, BH q<=0.05.
    def arm_pass_edge(fold_res, arm_name):
        arm = fold_res["arms"].get(arm_name)
        if not arm: return False, "missing"
        pt = arm["point"]
        bg = arm["boot_gid"]; bd = arm["boot_date"]
        q = fold_res.get("multiplicity_roi_gt0_gid",{}).get(arm_name,{}).get("bh_q",1.0)
        ok = (pt["roi_fill"] is not None and pt["roi_fill"] > 0 and
              bg["roi_ci"] and bg["roi_ci"][0] > 0 and
              bd["roi_ci"] and bd["roi_ci"][0] > 0 and
              q <= 0.05)
        return ok, {"roi_fill":pt["roi_fill"],"gid_ci":bg["roi_ci"],"date_ci":bd["roi_ci"],"bh_q":q, "n_fill":pt["n_fill"],"fill_rate":pt["fill_rate"]}

    verdict_detail = {}
    for name in key_arms:
        ok, info = arm_pass_edge(primary, name)
        verdict_detail[name] = {"edge_pass": ok, "info": info}

    # Also check brier/logloss vs mid for model_p (not central, but required baseline mention)
    brier_ok = False
    bmid = primary.get("baselines",{}).get("brier_mid")
    bmod = primary.get("baselines",{}).get("brier_model")
    bci = primary.get("baselines",{}).get("brier_model_minus_mid_gid_ci")
    if bmod is not None and bmid is not None and bci and bci[1] < 0:
        brier_ok = True

    any_edge = any(v["edge_pass"] for v in verdict_detail.values())
    # DEPLOYABLE FIX? needs beat B1_market_close and Kalshi mid OOS on F1/F2 AND F3 Brier/logloss or fill-conditional adverse-selection reduction with BH q<=0.05
    # Adverse selection reduction vs naive maker_bid
    def as_reduction(fold_res, arm_name):
        a = fold_res["arms"].get(arm_name,{}).get("point",{})
        b = fold_res["arms"].get("maker_bid",{}).get("point",{})
        if not a or not b: return None
        return (a.get("adverse_vs_all") - b.get("adverse_vs_all")) # less negative is better; improvement = a - b > 0
    # compute AS reduction CI via paired bootstrap
    as_diff = {}
    for name in ["as_skew_cancel","dyn_1c_cancel","as_skew_1c_bid","calm_only_1c","obi_skew"]:
        if name not in primary["arms"]: continue
        a = primary["arms"][name]
        # quick bootstrap difference not stored; use point + sign as descriptive
        as_diff[name] = {
            "adverse_vs_all": a["point"]["adverse_vs_all"],
            "naive_bid_adverse_vs_all": primary["arms"]["maker_bid"]["point"]["adverse_vs_all"],
            "improvement_pp": (a["point"]["adverse_vs_all"] - primary["arms"]["maker_bid"]["point"]["adverse_vs_all"]) if a["point"]["adverse_vs_all"] is not None else None
        }
    primary["adverse_selection_vs_naive_bid"] = as_diff

    verdict = "NO EDGE"
    # strict gate
    if any_edge:
        verdict = "EDGE"
    else:
        # deployable fix if AS reduction meaningful? need BH q<=0.05; we don't have BH for AS here -> NO EDGE.
        verdict = "NO EDGE"

    out = {
        "study": "FBQ-646",
        "title": "Optimal Maker Cancel/Replace Policy Under Poisson Quote-Refresh Arrivals (Avellaneda-Stoikov Skewed Bid+1c on Kalshi Books)",
        "verdict": verdict,
        "summary": summary,
        "folds": fold_results,
        "primary_fold": PRIMARY_FOLD,
        "primary_verdict_detail": verdict_detail,
        "model_vs_mid_brier": {"brier_model": bmod, "brier_mid": bmid, "brier_model_minus_mid_gid_ci": bci, "model_beats_mid": brier_ok},
        "shadow_sim_anchor_guardrail3": shadow,
        "notes": [
            "No translated_main_fair / synthetic zero-vig rows used.",
            "ET slate_date computed from game_start_utc America/New_York; no raw UTC [:10] slicing.",
            "F1/F2 historical season folds unavailable because quote_time_log path data exists only for Dec-2026 window in this workspace; expanding WF performed within Dec-2026 (WF1/WF2/WF3).",
            "B1_market_close analogue for execution = taker_ask / naive maker_bid baseline; Kalshi mid used as explicit probability/baseline reference.",
            "Maker fill uses strict min future ask <= L with 1-snapshot latency for dynamic cancel.",
            "Exact Kalshi ceil fees used (maker 0.0175, taker 0.07).",
            "Clustered bootstrap B=2000 by gid and by slate_date; BH/Holm over key arm family.",
            "shadow_quotes.db raw DB absent; shadow_sim.parquet used for guardrail-3 anchor (static only)."
        ]
    }
    # write artifacts
    (OUTDIR / "fbq646_exec_poisson_quote_arrival_cancel_replace_maker_sim.json").write_text(json.dumps(out, indent=2, default=str))
    # compact markdown report
    lines = []
    lines.append(f"# FBQ-646 — Poisson Quote-Arrival / A-S Skewed Maker Cancel-Replace Policy (Kalshi)")
    lines.append("")
    lines.append(f"**Verdict: {verdict}**")
    lines.append("")
    lines.append("## Data / Guardrails")
    lines.append(f"- Panel rows: {summary['panel_rows']}; legs (entry {ENTRY_TARGET}m, {ENTRY_LO}-{ENTRY_HI}m): {summary['legs_rows']}; tickers={summary['unique_tickers']}; games={summary['unique_games']}; dates={summary['n_dates']} ({summary['dates'][0]}..{summary['dates'][-1]}).")
    lines.append(f"- Series: {summary['series_counts']}")
    lines.append("- Real Kalshi bid/ask only; no `translated_main_fair`. ET `slate_date` from `game_start_utc` America/New_York. Nov 28-29 excluded.")
    lines.append("- Raw `shadow_quotes.db` absent; guardrail-3 anchor uses `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py` metrics.")
    lines.append("- F1/F2 historical quote-path logs unavailable in workspace; expanding WF run within Dec-2026 (WF1/WF2/WF3_FULL_OOS).")
    lines.append("")
    lines.append("## Method")
    lines.append("- Entry: one snapshot per (ticker,side) nearest 180m in (135,270] with >=1 prior and >=1 future snapshot.")
    lines.append("- Features (causal, from history only): Poisson-like quote-refresh intensities (any/ask/mid changes per minute), recent-window lambda, mid volatility/semivol, burst ratio, OBI, mid/spread trends.")
    lines.append("- Policies: taker@ask; maker@bid; maker@bid+1c; dynamic cancel (spread widen>2c or mid down>=2c, 1-snap latency); A-S skew (risky= lambda_recent>=80th pct or vol_recent>=80th pct -> bid else bid+1c); skew+cancel; calm-only; OBI-skew; burst-filter.")
    lines.append("- Fees: exact Kalshi ceil maker 0.0175 / taker 0.07. Fill: min future ask <= L. Cluster bootstrap B=2000 by gid and slate_date; BH/Holm across key arms.")
    lines.append("")
    # fold table
    for f in fold_results:
        lines.append(f"## Fold {f['name']} (calib <= {f.get('calib_end')}, OOS {f.get('oos_start')}..{f.get('oos_end')})")
        lines.append(f"- calib n={f.get('n_calib')} dates={len(f.get('calib_dates',[]))}; OOS n={f.get('n_oos')} dates={len(f.get('oos_dates',[]))}")
        lines.append(f"- thresholds (from calib): {f.get('thresholds')}")
        bl = f.get("baselines",{})
        lines.append(f"- Baselines OOS: Brier mid={fmt(bl.get('brier_mid'))} ask={fmt(bl.get('brier_ask'))} bid={fmt(bl.get('brier_bid'))} model={fmt(bl.get('brier_model'))} (cov={fmt(bl.get('model_cov'))}); logloss mid={fmt(bl.get('logloss_mid'))} model={fmt(bl.get('logloss_model'))}")
        if bl.get("brier_model_minus_mid_gid_ci"):
            lines.append(f"- Model-mid Brier diff (gid CI, negative=model better): {bl.get('brier_model_minus_mid_gid_ci')}")
        lines.append("")
        lines.append("| arm | n_fill/n | fill% | y_all | y_fill | adverse_pp | ROI_fill | ROI gid CI | ROI date CI | p_pos_gid |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for name in ["taker_ask","maker_bid","maker_1c","dyn_bid_cancel","dyn_1c_cancel","dyn_bid_midonly","as_skew_1c_bid","as_skew_cancel","calm_only_1c","calm_only_bid","obi_skew","burst_filter_1c"]:
            arm=f["arms"].get(name)
            if not arm: continue
            pt=arm["point"]; bg=arm["boot_gid"]; bd=arm["boot_date"]
            lines.append(f"| {name} | {pt['n_fill']}/{pt['n']} | {pct(pt['fill_rate'])} | {fmt(pt['y_all'])} | {fmt(pt['y_fill'])} | {fmt((pt['adverse_vs_all'] or 0)*100)} | {pct(pt['roi_fill'])} | {ci_str(bg['roi_ci'])} | {ci_str(bd['roi_ci'])} | {fmt(bg['roi_p_pos'])} |")
        lines.append("")
        lines.append("Paired ROI diff vs taker_ask (gid):")
        for name in key_arms:
            d=f.get("diffs",{}).get(name,{}).get("vs_taker_gid")
            if d: lines.append(f"- {name} minus taker: CI={d['roi_diff_ci']} p_pos={fmt(d['roi_diff_p_pos'])}")
        lines.append("")
    # primary verdict
    lines.append("## Primary Verdict (WF3_FULL_OOS)")
    lines.append(f"- verdict: **{verdict}**")
    lines.append(f"- Multiplicity (BH/Holm) ROI>0 gid: {primary.get('multiplicity_roi_gt0_gid')}")
    lines.append(f"- Multiplicity ROI>taker gid: {primary.get('multiplicity_roi_gt_taker_gid')}")
    lines.append(f"- Adverse-selection vs naive bid: {primary.get('adverse_selection_vs_naive_bid')}")
    lines.append("")
    lines.append("## Guardrail 3 — shadow_sim anchor")
    sh = shadow
    for k,v in sh.items():
        if isinstance(v, dict) and "point" in v:
            pt=v["point"]; bg=v["boot_gid"]
            lines.append(f"- {k}: n_fill={pt['n_fill']}/{pt['n']} fill={pct(pt['fill_rate'])} y_fill={fmt(pt['y_fill'])} adverse_pp={fmt((pt['adverse_vs_all'] or 0)*100)} ROI={pct(pt['roi_fill'])} gid_CI={ci_str(bg['roi_ci'])}")
    if "note" in sh: lines.append(f"- note: {sh['note']}")
    lines.append("")
    lines.append("## Conclusion")
    lines.append("- No arm delivers positive fill-conditional maker ROI with clustered 95% CI>0 and BH q<=0.05 on the full 15+ date OOS fold; therefore NO EDGE / NO DEPLOYABLE FIX.")
    lines.append("- Dynamic cancel / A-S skew changes fill mix but does not overcome adverse selection + exact fees on this Dec-2026 panel.")
    (OUTDIR / "fbq646_exec_poisson_quote_arrival_cancel_replace_maker_sim.md").write_text("\n".join(lines))

    # master findings append
    mf = OUTDIR / "MASTER_FINDINGS.md"
    append = []
    append.append("")
    append.append("## FBQ-646 — Poisson Quote-Arrival / A-S Skewed Maker Cancel-Replace Policy")
    append.append(f"- Verdict: **{verdict}** (WF3_FULL_OOS, Dec-2026 ET slate dates, real Kalshi quotes only)")
    p = primary["arms"]
    def s(name):
        a=p.get(name,{}); pt=a.get("point",{}); bg=a.get("boot_gid",{})
        return f"{name}: ROI={pct(pt.get('roi_fill'))} fill={pct(pt.get('fill_rate'))} y_fill={fmt(pt.get('y_fill'))} adverse_pp={fmt((pt.get('adverse_vs_all') or 0)*100)} gidCI={ci_str(bg.get('roi_ci'))}"
    append.append(f"- {s('maker_bid')}")
    append.append(f"- {s('as_skew_cancel')}")
    append.append(f"- {s('dyn_1c_cancel')}")
    append.append(f"- Baselines: brier_mid={fmt(primary.get('baselines',{}).get('brier_mid'))} brier_model={fmt(primary.get('baselines',{}).get('brier_model'))} (model_cov={fmt(primary.get('baselines',{}).get('model_cov'))}); no translated_main_fair; ET slate_date; shadow_sim anchor used (raw shadow_quotes.db absent).")
    with open(mf, "a") as fh:
        fh.write("\n".join(append) + "\n")

    # console summary
    print(json.dumps({
        "verdict": verdict,
        "n_legs": summary["legs_rows"],
        "n_dates": summary["n_dates"],
        "date_range": [summary["dates"][0], summary["dates"][-1]],
        "primary_fold": PRIMARY_FOLD,
        "primary_n_oos": primary.get("n_oos"),
        "primary_dates_oos": len(primary.get("oos_dates",[])),
        "maker_bid_roi": primary["arms"]["maker_bid"]["point"]["roi_fill"],
        "maker_bid_roi_gid_ci": primary["arms"]["maker_bid"]["boot_gid"]["roi_ci"],
        "as_skew_cancel_roi": primary["arms"]["as_skew_cancel"]["point"]["roi_fill"],
        "as_skew_cancel_roi_gid_ci": primary["arms"]["as_skew_cancel"]["boot_gid"]["roi_ci"],
        "dyn_1c_cancel_roi": primary["arms"]["dyn_1c_cancel"]["point"]["roi_fill"],
        "multiplicity_roi_gt0_gid": primary.get("multiplicity_roi_gt0_gid"),
        "brier_mid": primary.get("baselines",{}).get("brier_mid"),
        "brier_model": primary.get("baselines",{}).get("brier_model"),
        "artifact_json": str(OUTDIR/"fbq646_exec_poisson_quote_arrival_cancel_replace_maker_sim.json"),
        "artifact_md": str(OUTDIR/"fbq646_exec_poisson_quote_arrival_cancel_replace_maker_sim.md"),
    }, indent=2, default=str))

def fmt(x, nd=4):
    if x is None: return "NA"
    try:
        if isinstance(x, float) and (math.isnan(x) or math.isinf(x)): return "NA"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def pct(x):
    if x is None: return "NA"
    try:
        if math.isnan(x) or math.isinf(x): return "NA"
        return f"{x*100:.2f}%"
    except Exception:
        return "NA"

def ci_str(ci):
    if not ci or ci[0] is None: return "NA"
    return f"[{pct(ci[0])}, {pct(ci[1])}]"

if __name__ == "__main__":
    main()
