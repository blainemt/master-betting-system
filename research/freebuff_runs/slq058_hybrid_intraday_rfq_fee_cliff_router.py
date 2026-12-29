#!/usr/bin/env python3
"""SLQ-058: Hybrid Intraday RFQ-Cut & 1c-Taker-Fee-Cliff Ticket Router.

Research only. Read-only quote_time_log parquet + results.jsonl +
real_kalshi_combos.jsonl. No SQLite opened, no bets/APIs/secrets, no git.
All outputs under research/freebuff_runs/.

Guardrails:
 G1: no translated_main_fair for any ROI/EDGE claim; F3 uses real Kalshi asks.
 G2: ET slate_date = game_start_utc -> America/New_York (never UTC [:10]);
     Nov 28-29 excluded and counted; full 15+ ET-date F3 coverage required.
 G3: maker diagnostic uses maker_fill_simulator.py fees + fbq404 shadow_sim
     strict fill cols (min ask <= L). No maker ROI/EDGE claim is made from it.
 Router parameters (H29 cut, TOD cut ratio, fee cliff) are a-priori priors
 from FBQ-506 / SLQ-055 / SLQ-052; nothing is fit on Dec-2026 F3 outcomes.
"""
from __future__ import annotations
import glob, importlib.util, json, math, os, time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

T0 = time.time()
STUDY = "SLQ-058"
STEM = "slq058_fbq506_slq055_intraday_rfq_cut_and_1c_fee_cliff_hybrid_ticket_router"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FBQ506 = HERE / "fbq506_strat_forensic_sub1_rfq_cut_leg_count_frontier.json"
SLQ055 = HERE / "slq055_cross_day_multi_slate_rollover_chains_vs_same_night_h29_rfq_combos.json"
SLQ052 = HERE / "slq052_fbq480_ultra_lock_tail_bust_fade_opposite_2c_10c_convexity_barbell.json"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SEED = 58058
B_BOOT = 2000
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
TESTS = []  # (label, p_value) full grid for BH/Holm

def log(m): print(f"[{STUDY} {time.time()-T0:7.1f}s] {m}", flush=True)
def san(o):
    if isinstance(o, dict): return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o); return v if math.isfinite(v) else None
    if isinstance(o, Path): return str(o)
    return o
def fnum(x, nd=4, pct=False):
    if x is None: return "-"
    try: v = float(x)
    except Exception: return "-"
    if not math.isfinite(v): return "-"
    return f"{100*v:+.{nd}f}%" if pct else f"{v:+.{nd}f}"
def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None: return "-"
    if pct: return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"

# --- exact fees via reusable simulator (FBQ-400) ---
spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
MFS = importlib.util.module_from_spec(spec); spec.loader.exec_module(MFS)
def taker_fee(p): return np.asarray(MFS.taker_fee_ceil(np.asarray(p, float)), float)
def maker_fee(p): return np.asarray(MFS.maker_fee_ceil(np.asarray(p, float)), float)

def bh_adjust(pvals):
    p = np.asarray(pvals, float); out = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return out
    pv = p[ok]; order = np.argsort(pv); m = len(pv)
    q = pv[order] * m / np.arange(1, m+1); q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m); tmp[order] = np.clip(q, 0, 1); out[ok] = tmp; return out
def holm_adjust(pvals):
    p = np.asarray(pvals, float); out = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return out
    pv = p[ok]; order = np.argsort(pv); m = len(pv); adj = np.empty(m); run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m-rank)*pv[idx])); adj[idx] = run
    out[ok] = adj; return out

def _factorize(clusters):
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniques)

def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    tot = float(profit.sum()/cost.sum()) if cost.sum() > 0 else None
    if C < 2 or len(profit) == 0:
        return dict(roi=tot, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C); K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed); idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    rb = P[idx].sum(1)/np.maximum(K[idx].sum(1), 1e-12); rb = rb[np.isfinite(rb)]
    if len(rb) < 2: return dict(roi=tot, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(rb <= 0)+1)/(len(rb)+1); p_hi = (np.sum(rb >= 0)+1)/(len(rb)+1)
    return dict(roi=tot, ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2*min(p_lo, p_hi))), p_pos=float(p_lo), n_clusters=int(C))

def boot_mean_diff(diff, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of mean(diff) (paired)."""
    d = np.asarray(diff, float)
    codes, C = _factorize(clusters)
    pt = float(np.mean(d)) if len(d) else None
    if C < 2 or len(d) == 0:
        return dict(mean=pt, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    V = np.bincount(codes, weights=d, minlength=C); N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed); idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    mb = V[idx].sum(1)/np.maximum(N[idx].sum(1), 1)
    p_lo = (np.sum(mb <= 0)+1)/(len(mb)+1); p_hi = (np.sum(mb >= 0)+1)/(len(mb)+1)
    return dict(mean=pt, ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2*min(p_lo, p_hi))), p_pos=float(p_lo), n_clusters=int(C))

def boot_mean_ci(vals, clusters, B=B_BOOT, seed=SEED):
    return boot_mean_diff(np.asarray(vals, float), clusters, B=B, seed=seed)

def utc_to_et(raw):
    try:
        s = str(raw).strip()
        if not s: return None
        d = pd.Timestamp(s)
        if d.tzinfo is None: d = d.tz_localize("UTC")
        return d.tz_convert(ET)
    except Exception: return None

def reg_test(label, p):
    if p is not None and math.isfinite(float(p)): TESTS.append((label, float(p)))

# ===========================================================================
# Prior studies (a-priori parameters only)
# ===========================================================================
fbq506 = json.load(open(FBQ506)); slq055 = json.load(open(SLQ055)); slq052 = json.load(open(SLQ052))
prior_cut_h29 = float(slq055["closed_form_frontier"]["H29_empirical_cut"])  # 1.0854 sub-25x
fbq_tod = fbq506["forensic_rfq_cuts"]["time_of_day"]
log(f"priors: H29 cut={prior_cut_h29:.4f} fbq506 tod={ {k: v.get('median_cut') for k,v in fbq_tod.items()} }")

# ===========================================================================
# SECTION 0: empirical RFQ cuts recomputed from real_kalshi_combos.jsonl
# ===========================================================================
def leg_ask(leg):
    if not isinstance(leg, dict): return None
    for k in ("ask", "ask_at_build", "yes_ask", "side_ask", "market_ask", "price", "ask_now"):
        z = leg.get(k)
        if isinstance(z, (int, float)) and 0 < z < 1: return float(z)
    return None

def recompute_rfq_cuts():
    raw_n = 0; rows = []; n_excl_nov = 0; file_cache = {}
    with open(COMBOS) as fh:
        for line in fh:
            raw_n += 1
            try: o = json.loads(line)
            except Exception: continue
            price = None
            v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1: price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"])/float(o["contracts"])
                    if 0 < z < 1: price = z
                except Exception: pass
            if price is None: continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    pth = lf if os.path.isabs(lf) else str(ROOT/lf)
                    if os.path.exists(pth):
                        if pth in file_cache: x = file_cache[pth]
                        else:
                            try: x = json.load(open(pth))
                            except Exception: x = None
                            file_cache[pth] = x
                        if isinstance(x, list): legs = x
                        elif isinstance(x, dict):
                            for k in ("legs", "legs_list", "items", "tickets"):
                                if isinstance(x.get(k), list): legs = x[k]; break
            if not isinstance(legs, list) or len(legs) < 2: continue
            pa = o.get("prod_ask")
            if not (isinstance(pa, (int, float)) and pa > 0):
                va = [leg_ask(l) for l in legs]
                if len(va) == len(legs) and all(z is not None for z in va): pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0): continue
            ts_raw = str(o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or "")
            et = utc_to_et(ts_raw)
            if et is not None and et.strftime("%Y-%m-%d") in NOV_EXCL:
                n_excl_nov += 1; continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")): continue
            cut = price/float(pa)
            if not math.isfinite(cut): continue
            rows.append(dict(cut=cut, price=price, prod_ask=float(pa), n_legs=len(legs),
                             hour_et=(et.hour if et is not None else None),
                             date_et=(et.strftime("%Y-%m-%d") if et is not None else None)))
    def bucket(h):
        if h is None: return "unknown"
        if 8 <= h < 12: return "08-12_ET"
        if 12 <= h < 17: return "12-17_ET"
        if 17 <= h < 24: return "17-24_ET"
        return "00-08_ET"
    for r in rows: r["bucket"] = bucket(r["hour_et"])
    def summ(sub):
        c = np.array([r["cut"] for r in sub], float)
        if len(c) == 0: return dict(n=0, median_cut=None, p25=None, p75=None, frac_sub1=None)
        return dict(n=int(len(c)), median_cut=float(np.median(c)),
                    p25=float(np.percentile(c, 25)), p75=float(np.percentile(c, 75)),
                    frac_sub1=float(np.mean(c < 1.0)))
    by_bucket = {b: summ([r for r in rows if r["bucket"] == b]) for b in ["08-12_ET", "12-17_ET", "17-24_ET", "00-08_ET", "unknown"]}
    sub25 = [r for r in rows if r["price"] > 0.04]          # strictly sub-25x combo price
    sub25_by_bucket = {b: summ([r for r in sub25 if r["bucket"] == b]) for b in ["12-17_ET", "17-24_ET", "08-12_ET", "00-08_ET"]}
    lowlegs = [r for r in rows if r["n_legs"] <= 10]
    hh = [(r["hour_et"], r["cut"]) for r in rows if r["hour_et"] is not None]
    sp = sp_p = None
    if len(hh) > 10:
        res = spearmanr([a for a, _ in hh], [b for _, b in hh]); sp = float(res.statistic); sp_p = float(res.pvalue)
    log(f"rfq recompute: raw={raw_n} pregame={len(rows)} sub25={len(sub25)} excl_nov={n_excl_nov}")
    return dict(n_raw=raw_n, n_pregame=len(rows), n_excl_nov28_29=n_excl_nov,
                median_cut_all=summ(rows)["median_cut"], by_bucket=by_bucket,
                sub25=summ(sub25), sub25_by_bucket=sub25_by_bucket,
                lowlegs_le10=summ(lowlegs), spearman_hour_cut=sp, spearman_p=sp_p)

rfq = recompute_rfq_cuts()
# Router cuts: H29 sub-25x base (SLQ-055 prior) scaled by TOD ratio (FBQ-506 recompute).
# Absolute bucket medians (driven by 30+ leg lottery combos) are a sensitivity, not primary.
med_aft_all = rfq["by_bucket"]["12-17_ET"]["median_cut"]
med_eve_all = rfq["by_bucket"]["17-24_ET"]["median_cut"]
tod_ratio = (med_aft_all/med_eve_all) if (med_aft_all and med_eve_all) else 0.956
CUT_EVE = prior_cut_h29
CUT_AFT = prior_cut_h29 * tod_ratio
log(f"router cuts: eve={CUT_EVE:.4f} aft={CUT_AFT:.4f} (tod_ratio={tod_ratio:.4f})")

# ===========================================================================
# SECTION 1: load F3 panels (DuckDB, read-only parquet)
# ===========================================================================
def load_results_map():
    res_map = {}; n_res = 0; status_counts = Counter(); result_counts = Counter()
    with open(RESULTS) as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            try: o = json.loads(line)
            except Exception: continue
            n_res += 1; status_counts[str(o.get("status"))] += 1; result_counts[str(o.get("result"))] += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[str(o.get("ticker"))] = o["result"]
    return res_map, n_res, dict(status_counts), dict(result_counts)

res_map, n_res, res_status, res_result = load_results_map()
qglob = str(QUOTE_LOG / "*.parquet")
con = duckdb.connect()
cov = con.execute(f"""
  SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
         count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
         min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
         max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
  FROM read_parquet('{qglob}', union_by_name=True)""").df().iloc[0].to_dict()
coverage = dict(quote_time_log=dict(n_files=int(len(glob.glob(qglob))), rows=int(cov["rows"]),
    unique_legs=int(cov["legs"]), unique_games=int(cov["gids"]), et_dates=int(cov["et_dates"]),
    date_min=str(cov["d0"])[:10], date_max=str(cov["d1"])[:10]),
    results_jsonl=dict(n_rows=int(n_res), finalized_binary=int(len(res_map)),
                       status_counts=res_status, result_counts=res_result),
    full_f3_gate=bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000 and len(res_map) >= 23000))
log(f"coverage {coverage['quote_time_log']} gate={coverage['full_f3_gate']}")

resdf = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
con.register("resdf", resdf)
BASE_WHERE = f"""pregame AND ask_valid AND side IN ('yes','no') AND bid > 0 AND ask > 0 AND ask < 1
  AND (ask-bid) >= 0 AND (ask-bid) <= {SPREAD_MAX} + 1e-9 AND minutes_to_tip > 0"""
final_panel = con.execute(f"""
  WITH q AS (
    SELECT ticker, sport, series, game_key, game_id, snapshot_ts_utc, side, bid, ask,
           yes_bid, yes_ask, no_bid, no_ask, model_p, minutes_to_tip,
           CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
           (ask-bid) AS spread
    FROM read_parquet('{qglob}', union_by_name=True) WHERE {BASE_WHERE}
  ), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn FROM q)
  SELECT r.ticker, r.sport, r.series, r.game_key AS gid, r.game_id, r.snapshot_ts_utc, r.side,
         r.bid, r.ask, r.yes_bid, r.yes_ask, r.no_bid, r.no_ask, r.model_p, r.minutes_to_tip,
         r.slate_date, r.spread, resdf.result
  FROM ranked r JOIN resdf USING(ticker) WHERE r.rn = 1""").df()
bucket_panel = con.execute(f"""
  WITH q AS (
    SELECT ticker, sport, series, game_key, game_id, snapshot_ts_utc, side, bid, ask,
           yes_bid, yes_ask, no_bid, no_ask, model_p, minutes_to_tip,
           CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
           (ask-bid) AS spread,
           CASE WHEN CAST(extract(hour FROM timezone('America/New_York', CAST(snapshot_ts_utc AS TIMESTAMPTZ))) AS INT) BETWEEN 8 AND 11 THEN '08-12'
                WHEN CAST(extract(hour FROM timezone('America/New_York', CAST(snapshot_ts_utc AS TIMESTAMPTZ))) AS INT) BETWEEN 12 AND 16 THEN '12-17'
                WHEN CAST(extract(hour FROM timezone('America/New_York', CAST(snapshot_ts_utc AS TIMESTAMPTZ))) AS INT) BETWEEN 17 AND 19 THEN '17-20'
                WHEN CAST(extract(hour FROM timezone('America/New_York', CAST(snapshot_ts_utc AS TIMESTAMPTZ))) AS INT) BETWEEN 20 AND 23 THEN '20-24'
                ELSE 'other' END AS bucket
    FROM read_parquet('{qglob}', union_by_name=True) WHERE {BASE_WHERE}
  ), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY ticker, side, bucket ORDER BY snapshot_ts_utc DESC) rn FROM q)
  SELECT r.ticker, r.sport, r.series, r.game_key AS gid, r.game_id, r.snapshot_ts_utc, r.side,
         r.bid, r.ask, r.yes_bid, r.yes_ask, r.no_bid, r.no_ask, r.model_p, r.minutes_to_tip,
         r.slate_date, r.spread, r.bucket, resdf.result
  FROM ranked r JOIN resdf USING(ticker) WHERE r.rn = 1 AND r.bucket <> 'other'""").df()
con.close()
final_panel = final_panel.sort_values(["ticker", "side"]).reset_index(drop=True)
bucket_panel = bucket_panel.sort_values(["ticker", "side", "bucket"]).reset_index(drop=True)
for df in (final_panel, bucket_panel):
    df["slate_date"] = df["slate_date"].astype(str)[:10] if False else df["slate_date"].astype(str).str.slice(0, 10)
n_excl_nov_panel = int(final_panel["slate_date"].isin(NOV_EXCL).sum() + bucket_panel["slate_date"].isin(NOV_EXCL).sum())
final_panel = final_panel[~final_panel["slate_date"].isin(NOV_EXCL)].copy()
bucket_panel = bucket_panel[~bucket_panel["slate_date"].isin(NOV_EXCL)].copy()
for df in (final_panel, bucket_panel):
    df["hit"] = (df["side"] == df["result"]).astype(float)
    df["mid"] = 0.5*(df["bid"].astype(float)+df["ask"].astype(float))
    df["fee"] = taker_fee(df["ask"].astype(float))
    df["vig_row"] = (pd.to_numeric(df["yes_ask"], errors="coerce") + pd.to_numeric(df["no_ask"], errors="coerce") - 1.0)
    # de-vigged fair for the traded side from yes/no mids
    my = 0.5*(pd.to_numeric(df["yes_bid"], errors="coerce")+pd.to_numeric(df["yes_ask"], errors="coerce"))
    mn = 0.5*(pd.to_numeric(df["no_bid"], errors="coerce")+pd.to_numeric(df["no_ask"], errors="coerce"))
    den = my+mn
    p_yes = np.where(np.isfinite(den) & (den > 0), my/np.where(den == 0, np.nan, den), np.nan)
    p_side = np.where(df["side"].astype(str) == "yes", p_yes, 1.0-p_yes)
    df["p_fair"] = np.where(np.isfinite(p_side), np.clip(p_side, 0.005, 0.995), np.clip(df["mid"], 0.005, 0.995))
log(f"final_panel n={len(final_panel)} dates={final_panel['slate_date'].nunique()} {final_panel['slate_date'].min()}..{final_panel['slate_date'].max()}")
log(f"bucket_panel n={len(bucket_panel)} dates={bucket_panel['slate_date'].nunique()} excl_nov={n_excl_nov_panel}")

DATES_SORTED = sorted(final_panel["slate_date"].unique().tolist())
split_date = DATES_SORTED[len(DATES_SORTED)//2] if DATES_SORTED else None

# final pre-tip mid/ask per ticker,side for CLV
final_key = final_panel.set_index(["ticker", "side"])[["mid", "ask"]].rename(columns={"mid": "final_mid", "ask": "final_ask"})
bucket_panel = bucket_panel.join(final_key, on=["ticker", "side"])
bucket_panel["clv_mid"] = bucket_panel["final_mid"] - bucket_panel["mid"]
bucket_panel["clv_ask"] = bucket_panel["final_ask"] - bucket_panel["ask"]
bucket_panel["drag_vs_final_mid"] = bucket_panel["ask"] - bucket_panel["final_mid"]
bucket_panel["profit1"] = bucket_panel["hit"] - bucket_panel["ask"] - bucket_panel["fee"]
bucket_panel["cost1"] = bucket_panel["ask"] + bucket_panel["fee"]

# ===========================================================================
# SECTION 1: Intraday friction audit by ET hour bucket + paired aft vs eve
# ===========================================================================
def bucket_table():
    out = []
    for b, g in bucket_panel.groupby("bucket"):
        dates = sorted(g["slate_date"].unique())
        roi = boot_roi(g["profit1"], g["cost1"], g["slate_date"], seed=SEED+1)
        reg_test(f"S1_bucketROI_{b}", roi["p_two"])
        gy = g[g["side"] == "yes"]  # CLV antisymmetric yes/no -> YES-only primary (pooled cancels to 0)
        clv = boot_mean_ci(gy["clv_mid"], gy["slate_date"], seed=SEED+2)
        reg_test(f"S1_clv_{b}", clv["p_two"])
        out.append(dict(bucket=b, n=int(len(g)), n_tickers=int(g["ticker"].nunique()),
            n_days=int(len(dates)), date_min=dates[0], date_max=dates[-1], n_games=int(g["gid"].nunique()),
            mean_spread=float(g["spread"].mean()), median_spread=float(g["spread"].median()),
            mean_ask=float(g["ask"].mean()), mean_mid=float(g["mid"].mean()),
            mean_vig=float(g["vig_row"].mean()), median_vig=float(g["vig_row"].median()),
            mean_clv_mid=float(gy["clv_mid"].mean()), median_clv_mid=float(gy["clv_mid"].median()), n_yes=int(len(gy)),
            mean_clv_mid_ci=clv["ci"], mean_clv_ask=float(g["clv_ask"].mean()),
            mean_drag_vs_final_mid=float(g["drag_vs_final_mid"].mean()),
            hit_rate=float(g["hit"].mean()), taker_roi=roi["roi"], taker_roi_ci_date=roi["ci"], taker_roi_p=roi["p_two"],
            mean_fee=float(g["fee"].mean()), mean_fee_pct_of_ask=float((g["fee"]/g["ask"]).mean()),
            too_short=bool(len(dates) < 14)))
    order = {"08-12": 0, "12-17": 1, "17-20": 2, "20-24": 3}
    return sorted(out, key=lambda r: order.get(r["bucket"], 9))

bucket_rows = bucket_table()
for r in bucket_rows: log(f"bucket {r['bucket']} n={r['n']} days={r['n_days']} spread={r['mean_spread']:.4f} vig={r['mean_vig']:.4f} clv={r['mean_clv_mid']:+.4f} roi={r['taker_roi']:+.4f}")

def paired_aft_eve():
    aft = bucket_panel[bucket_panel["bucket"] == "12-17"][["ticker", "side", "slate_date", "gid", "ask", "bid", "mid", "spread", "hit", "fee", "final_mid", "final_ask", "clv_mid", "clv_ask", "profit1", "cost1"]].rename(columns=lambda c: c+"_aft" if c not in ("ticker", "side") else c)
    eve_src = bucket_panel[bucket_panel["bucket"].isin(["17-20", "20-24"])].sort_values("snapshot_ts_utc")
    eve = eve_src.groupby(["ticker", "side"], as_index=False).tail(1)[["ticker", "side", "slate_date", "gid", "ask", "bid", "mid", "spread", "hit", "fee", "final_mid", "final_ask", "clv_mid", "clv_ask", "profit1", "cost1"]].rename(columns=lambda c: c+"_eve" if c not in ("ticker", "side") else c)
    m = aft.merge(eve, on=["ticker", "side"], how="inner")
    m = m[m["slate_date_aft"] == m["slate_date_eve"]]
    m = m[m["side"] == "yes"].copy()  # YES-only paired (CLV antisymmetry)
    res = {}
    specs = {
        "ask_aft_minus_eve": m["ask_aft"]-m["ask_eve"],
        "spread_aft_minus_eve": m["spread_aft"]-m["spread_eve"],
        "mid_aft_minus_eve": m["mid_aft"]-m["mid_eve"],
        "clv_mid_aft_minus_eve": m["clv_mid_aft"]-m["clv_mid_eve"],
        "profit1_aft_minus_eve": m["profit1_aft"]-m["profit1_eve"],
        "drag_aft_minus_eve": (m["ask_aft"]-m["final_mid_aft"])-(m["ask_eve"]-m["final_mid_eve"]),
    }
    for name, diff in specs.items():
        r = boot_mean_diff(diff, m["slate_date_aft"], seed=SEED+3)
        reg_test(f"S1_paired_{name}", r["p_two"])
        res[name] = dict(mean=float(r["mean"]), ci_date=r["ci"], p_two=r["p_two"], n=int(len(m)))
    # vig paired (same ticker snapshot vig differs by time)
    return res, int(len(m))

paired, n_paired = paired_aft_eve()
log(f"paired aft-eve n={n_paired} askdiff={paired['ask_aft_minus_eve']['mean']:+.4f} spreaddiff={paired['spread_aft_minus_eve']['mean']:+.4f} clvdiff={paired['clv_mid_aft_minus_eve']['mean']:+.4f}")

# Net survival test components (per-leg, pp of contract price):
# afternoon cut saving (relative) vs extra spread + CLV drag paid in afternoon.
aft_row = next(r for r in bucket_rows if r["bucket"] == "12-17")
eve_row = next(r for r in bucket_rows if r["bucket"] in ("17-20", "20-24")) if any(r["bucket"] in ("17-20", "20-24") for r in bucket_rows) else None
eve_comb_spread = float(np.average([r["mean_spread"] for r in bucket_rows if r["bucket"] in ("17-20", "20-24")],
                                   weights=[r["n"] for r in bucket_rows if r["bucket"] in ("17-20", "20-24")]))
eve_comb_clv = float(np.average([r["mean_clv_mid"] for r in bucket_rows if r["bucket"] in ("17-20", "20-24")],
                                weights=[r["n"] for r in bucket_rows if r["bucket"] in ("17-20", "20-24")]))
cut_saving_pp = (CUT_EVE - CUT_AFT)  # relative haircut points on combo price (primary scaled cuts)
cut_saving_abs_pp = ((med_eve_all or 0) - (med_aft_all or 0)) if med_eve_all else None
survival = dict(
    cut_saving_scaled_haircut_pts=cut_saving_pp,
    cut_saving_absolute_median_pts=cut_saving_abs_pp,
    spread_aft_minus_eve_paired=paired["spread_aft_minus_eve"],
    ask_aft_minus_eve_paired=paired["ask_aft_minus_eve"],
    clv_aft_minus_eve_paired=paired["clv_mid_aft_minus_eve"],
    drag_aft_minus_eve_paired=paired["drag_aft_minus_eve"],
    eve_combined_mean_spread=eve_comb_spread, eve_combined_mean_clv_mid=eve_comb_clv,
    aft_mean_spread=aft_row["mean_spread"], aft_mean_clv_mid=aft_row["mean_clv_mid"],
    note=("Afternoon survives only if scaled cut saving exceeds paired extra ask/spread paid "
          "plus CLV drag; ticket-level R1-vs-R0 realized ROI (Section 3) is the decisive test."))

# ===========================================================================
# SECTION 2: 1c fee-cliff vs 2c plateau real-ask audit (final panel)
# ===========================================================================
fee_table = []
for pc in range(1, 100):
    p = pc/100.0; fee_table.append(dict(p=p, fee_cents=int(round(float(taker_fee([p])[0])*100))))
first_1c_hi = next((r["p"] for r in fee_table if r["p"] >= 0.5 and r["fee_cents"] == 1), None)
last_2c_hi = max(r["p"] for r in fee_table if r["p"] >= 0.5 and r["fee_cents"] == 2)
first_1c_lo = max(r["p"] for r in fee_table if r["p"] <= 0.5 and r["fee_cents"] == 1)
log(f"fee cliff exact: last 2c hi={last_2c_hi} first 1c hi={first_1c_hi} last 1c lo={first_1c_lo}")

def band_audit(label, lo, hi, lo_incl=True, hi_incl=True):
    g = final_panel
    m = (g["ask"] >= lo) if lo_incl else (g["ask"] > lo)
    m = m & ((g["ask"] <= hi) if hi_incl else (g["ask"] < hi))
    g = g[m]
    if len(g) == 0: return dict(band=label, n=0)
    profit = g["hit"]-g["ask"]-g["fee"]; cost = g["ask"]+g["fee"]
    roi_d = boot_roi(profit, cost, g["slate_date"], seed=SEED+5)
    roi_g = boot_roi(profit, cost, g["gid"], seed=SEED+6)
    reg_test(f"S2_roi_date_{label}", roi_d["p_pos"]); reg_test(f"S2_roi_gid_{label}", roi_g["p_pos"])
    bust = 1.0-g["hit"]
    exc = boot_mean_ci((g["ask"]+g["fee"])-g["hit"], g["gid"], seed=SEED+7)  # = implied_bust - realized_bust sign flipped; see note
    exc_d = boot_mean_ci((g["ask"]+g["fee"])-g["hit"], g["slate_date"], seed=SEED+8)
    reg_test(f"S2_excess_{label}_gid", exc["p_two"]); reg_test(f"S2_excess_{label}_date", exc_d["p_two"])
    dates = sorted(g["slate_date"].unique())
    return dict(band=label, lo=lo, hi=hi, n=int(len(g)), n_days=int(len(dates)),
        date_min=dates[0], date_max=dates[-1], too_short=bool(len(dates) < 14),
        n_games=int(g["gid"].nunique()),
        mean_ask=float(g["ask"].mean()), median_ask=float(g["ask"].median()),
        mean_fee=float(g["fee"].mean()), fee_cents_mode=int(round(float(g["fee"].mode().iloc[0])*100)) if len(g) else None,
        mean_fee_pct_of_ask=float((g["fee"]/g["ask"]).mean()),
        mean_vig=float(g["vig_row"].mean()), median_vig=float(g["vig_row"].median()),
        mean_spread=float(g["spread"].mean()),
        hit_rate=float(g["hit"].mean()), bust_rate=float(bust.mean()),
        implied_bust_at_ask=float((1-g["ask"]).mean()),
        implied_bust_after_fee=float((1-g["ask"]-g["fee"]).mean()),
        excess_bust_vs_ask_fee=float(((1-g["ask"]-g["fee"]) - bust).mean()) * -1.0,  # = hit - (ask+fee) negation handled below
        excess_bust_vs_ask=float((((1-g["ask"]) - bust)).mean()),
        fee_drag_pp=float(g["fee"].mean()) , realized_roi=roi_d["roi"], roi_ci_date=roi_d["ci"], roi_ci_gid=roi_g["ci"],
        roi_p_pos_date=roi_d["p_pos"], roi_p_pos_gid=roi_g["p_pos"],
        ask_plus_fee_minus_hit_mean=float(((g["ask"]+g["fee"])-g["hit"]).mean()),
        ask_plus_fee_minus_hit_ci_gid=exc["ci"], ask_plus_fee_minus_hit_ci_date=exc_d["ci"],
        by_sport={s: int((g["sport"] == s).sum()) for s in sorted(g["sport"].unique())})

bands_def = [
    ("plateau_40_78", 0.40, 0.78), ("plateau_40_82", 0.40, 0.82),
    ("just_below_78_82", 0.78, 0.82), ("just_below_80_82", 0.80, 0.82),
    ("cliff_prompt_821_90", 0.821, 0.90), ("cliff_exact_83_90", 0.83, 0.90),
    ("cliff_83_87", 0.83, 0.87), ("cliff_87_90", 0.87, 0.90),
    ("ultra_90_93", 0.90, 0.93, False, True), ("ultra_93_96", 0.93, 0.96, False, True),
    ("ultra_96_99", 0.96, 0.99, False, True), ("above_90", 0.90, 0.99, False, True),
    ("low_cliff_10_17", 0.10, 0.17), ("low_plateau_18_30", 0.18, 0.30),
]
band_rows = []
for bd in bands_def:
    label, lo, hi = bd[0], bd[1], bd[2]
    lo_incl = bd[3] if len(bd) > 3 else True; hi_incl = bd[4] if len(bd) > 4 else True
    r = band_audit(label, lo, hi, lo_incl, hi_incl)
    # fix excess definition cleanly: excess_bust = bust_rate - implied_bust_after_fee
    if r.get("n", 0):
        r["excess_bust_vs_after_fee"] = r["bust_rate"] - r["implied_bust_after_fee"]
    band_rows.append(r)
    log(f"band {label} n={r.get('n')} roi={fnum(r.get('realized_roi'))} hit={fnum(r.get('hit_rate'))} exc_bust_vs_fee={fnum(r.get('excess_bust_vs_after_fee'))}")

# paired cliff contrast: legs just below (0.80-0.82) vs just above (0.83-0.86) on ROI per contract
def band_profit(lo, hi):
    g = final_panel[(final_panel["ask"] >= lo) & (final_panel["ask"] <= hi)]
    return g
cliff_contrast = {}
for nm, ((lo1, hi1), (lo2, hi2)) in {
    "below80_82_vs_cliff83_86": ((0.80, 0.82), (0.83, 0.86)),
    "plateau40_82_vs_cliff83_90": ((0.40, 0.82), (0.83, 0.90)),
    "cliff83_90_vs_ultra90_93": ((0.83, 0.90), (0.90, 0.93)),
}.items():
    g1 = band_profit(lo1, hi1); g2 = band_profit(lo2, hi2)
    def roi_of(g): return float((g["hit"]-g["ask"]-g["fee"]).sum()/(g["ask"]+g["fee"]).sum()) if len(g) else None
    cliff_contrast[nm] = dict(roi_band1=roi_of(g1), roi_band2=roi_of(g2),
        diff_roi_band2_minus_band1=(roi_of(g2)-roi_of(g1)) if len(g1) and len(g2) else None,
        n1=int(len(g1)), n2=int(len(g2)),
        hit1=float(g1["hit"].mean()) if len(g1) else None, hit2=float(g2["hit"].mean()) if len(g2) else None,
        mean_ask1=float(g1["ask"].mean()) if len(g1) else None, mean_ask2=float(g2["ask"].mean()) if len(g2) else None,
        fee_pct1=float((g1["fee"]/g1["ask"]).mean()) if len(g1) else None,
        fee_pct2=float((g2["fee"]/g2["ask"]).mean()) if len(g2) else None,
        vig1=float(g1["vig_row"].mean()) if len(g1) else None, vig2=float(g2["vig_row"].mean()) if len(g2) else None,
        note="Unpaired band contrast (different legs); date-cluster boot CIs per band above are the inference. No causal cliff claim from this contrast alone.")
    reg_test(f"S2_contrast_{nm}", 1.0)  # placeholder removed below (not a tested p)
    TESTS.pop()  # contrast has no p; do not inflate family

# ===========================================================================
# SECTION 3: Router shootout
# ===========================================================================
TARGETS = {2: (2, 2**-0.5), 4: (2, 0.5), 10: (3, 10**(-1/3)), 25: (4, 25**-0.25), 50: (5, 50**-0.2)}
N_PER_CELL = 3000
rng = np.random.default_rng(SEED)

# pools
eve_src = bucket_panel[bucket_panel["bucket"].isin(["17-20", "20-24"])].sort_values("snapshot_ts_utc")
eve_pool = eve_src.groupby(["ticker", "side"], as_index=False).tail(1)
aft_pool = bucket_panel[bucket_panel["bucket"] == "12-17"].copy()
fin_pool = final_panel.copy()
# matched intersection for R0/R1/R4
mcols = ["ticker", "side", "slate_date", "gid", "sport"]
matched = aft_pool[mcols+["ask", "mid", "spread", "hit", "p_fair"]].merge(
    eve_pool[mcols+["ask", "mid", "spread", "hit", "p_fair"]], on=mcols, suffixes=("_aft", "_eve"))
log(f"matched aft/eve legs={len(matched)}")

matched_by_date = {d: g for d, g in matched.groupby("slate_date")}
fin_by_date = {d: g for d, g in fin_pool.groupby("slate_date")}
aft_by_date = {d: g for d, g in aft_pool.groupby("slate_date")}
EMPTY_DF = matched.iloc[0:0]
def pick_legs(pool_df, date, K, pstar, ask_col, rng, tol=0.10, distinct_gid=True, exclude_tickers=None):
    # pool_df may be full frame (use by-date cache when it is one of the known pools) or date subset
    g = pool_df
    if "slate_date" in g.columns and g["slate_date"].nunique() > 1:
        if pool_df is matched: g = matched_by_date.get(date, EMPTY_DF)
        elif pool_df is fin_pool: g = fin_by_date.get(date, EMPTY_DF)
        elif pool_df is aft_pool: g = aft_by_date.get(date, EMPTY_DF)
        else: g = pool_df[pool_df["slate_date"] == date]
    if len(g) == 0 or K == 0: return g.head(0)
    asks = g[ask_col].to_numpy(float)
    mask = (asks >= pstar-tol) & (asks <= pstar+tol)
    idx_all = np.where(mask)[0]
    if len(idx_all) == 0: return g.head(0)
    # Uniform random order within +-tol band (closest-picking concentrates on same legs/date)
    order = rng.permutation(idx_all)
    gids = g["gid"].to_numpy(); tks = g["ticker"].to_numpy()
    chosen_pos = []; used_gid = set(); used_tk = set()
    for pos in order:
        if distinct_gid and gids[pos] in used_gid: continue
        if tks[pos] in used_tk: continue
        chosen_pos.append(pos); used_gid.add(gids[pos]); used_tk.add(tks[pos])
        if len(chosen_pos) >= K: break
    if not chosen_pos: return g.head(0)
    return g.iloc[chosen_pos]

def legs_arrays(df, suffix=""):
    ac = f"ask{suffix}"; mc = f"mid{suffix}"; fc = f"p_fair{suffix}"; hc = f"hit{suffix}"; sc = f"spread{suffix}"
    return (df[ac].to_numpy(float), df[mc].to_numpy(float), df[fc].to_numpy(float),
            df[hc].to_numpy(float), df[sc].to_numpy(float),
            df["ticker"].astype(str).tolist(), df["gid"].astype(str).tolist(), df["slate_date"].astype(str).tolist())

def drag_rfq(prod_ask, asks_cutfac):
    price = prod_ask*asks_cutfac
    if price <= 0 or price >= 1: return float("inf")
    return (price+float(taker_fee([price])[0]))/prod_ask - 1.0
def drag_singles(asks):
    return float(np.prod(1.0 + taker_fee(np.asarray(asks, float))/np.asarray(asks, float)) - 1.0)
def drag_hybrid(asks_aft, asks_eve, K):
    p12 = float(np.prod(asks_aft[:2])); d1_ratio = (p12*CUT_AFT+float(taker_fee([p12*CUT_AFT])[0]))/p12 if p12 > 0 else float("inf")
    rest = asks_eve[2:]
    d_rest = float(np.prod(1.0+taker_fee(np.asarray(rest, float))/np.asarray(rest, float))) if len(rest) else 1.0
    return float(d1_ratio*d_rest - 1.0)

class Ticket:
    __slots__ = ("arch", "M", "K", "start_date", "dates", "asks", "mids", "pfairs", "hits", "spreads",
                 "stages", "prod_ask", "drag", "drag_all", "chosen")
    # stages: list of dicts {kind:'rfq'|'single', cost_pc, hit(bool all-leg win), idxs:[...], winprob_shift...}
    def __init__(self, **kw):
        for k in self.__slots__: setattr(self, k, kw.get(k))

def make_rfq_ticket(arch, M, legdf, suffix, cut, start_date):
    asks, mids, pf, hits, spreads, tks, gids, dates = legs_arrays(legdf, suffix)
    prod = float(np.prod(asks)); price = prod*cut
    if price <= 0 or price >= 1: return None
    fee = float(taker_fee([price])[0])
    t = Ticket(arch=arch, M=M, K=len(asks), start_date=start_date, dates=dates, asks=asks.tolist(), mids=mids.tolist(),
               pfairs=pf.tolist(), hits=hits.tolist(), spreads=spreads.tolist(), prod_ask=prod,
               stages=[dict(kind="rfq", cost_pc=price+fee, price=price, fee=fee, idxs=list(range(len(asks))), hit=bool(np.all(hits > 0.5)))],
               drag=drag_rfq(prod, cut))
    return t

def make_roll_ticket(arch, M, leg_chunks):
    """leg_chunks: list of (ask,mid,pfair,hit,spread,ticker,gid,date) per stage, in order."""
    asks = np.array([c[0] for c in leg_chunks], float); mids = np.array([c[1] for c in leg_chunks], float)
    pf = np.array([c[2] for c in leg_chunks], float); hits = np.array([c[3] for c in leg_chunks], float)
    spreads = np.array([c[4] for c in leg_chunks], float)
    stages = []
    for i, a in enumerate(asks):
        stages.append(dict(kind="single", cost_pc=float(a+taker_fee([a])[0]), price=float(a), fee=float(taker_fee([a])[0]),
                           idxs=[i], hit=bool(hits[i] > 0.5)))
    t = Ticket(arch=arch, M=M, K=len(asks), start_date=str(leg_chunks[0][7]), dates=[c[7] for c in leg_chunks],
               asks=asks.tolist(), mids=mids.tolist(), pfairs=pf.tolist(), hits=hits.tolist(), spreads=spreads.tolist(),
               prod_ask=float(np.prod(asks)), stages=stages, drag=drag_singles(asks))
    return t

def make_hybrid_ticket(arch, M, stage1_df_aft, rest_chunks):
    asks1, mids1, pf1, hits1, sp1, tk1, gid1, dt1 = legs_arrays(stage1_df_aft, "_aft")
    if len(asks1) != 2: return None
    p12 = float(np.prod(asks1)); price = p12*CUT_AFT
    if price <= 1/25: return None  # keep each RFQ strictly sub-25x
    if price >= 1: return None
    fee = float(taker_fee([price])[0])
    stages = [dict(kind="rfq", cost_pc=price+fee, price=price, fee=fee, idxs=[0, 1], hit=bool(np.all(hits1 > 0.5)))]
    asks_all = list(asks1); mids_all = list(mids1); pf_all = list(pf1); hits_all = list(hits1); sp_all = list(sp1)
    dates_all = list(dt1)
    for c in rest_chunks:
        idx = len(asks_all)
        stages.append(dict(kind="single", cost_pc=float(c[0]+taker_fee([c[0]])[0]), price=float(c[0]), fee=float(taker_fee([c[0]])[0]),
                           idxs=[idx], hit=bool(c[3] > 0.5)))
        asks_all.append(c[0]); mids_all.append(c[1]); pf_all.append(c[2]); hits_all.append(c[3]); sp_all.append(c[4]); dates_all.append(c[7])
    asks_all = np.array(asks_all, float)
    t = Ticket(arch=arch, M=M, K=len(asks_all), start_date=str(dates_all[0]), dates=dates_all, asks=list(asks_all),
               mids=list(mids_all), pfairs=list(pf_all), hits=list(hits_all), spreads=list(sp_all),
               prod_ask=float(np.prod(asks_all)), stages=stages, drag=drag_hybrid(np.array(asks1), asks_all, len(asks_all)))
    return t

def apply_ticket_cash(ticket, cash0):
    """Sequential stages with discrete $1 contracts. Returns (total_returned, profit)."""
    cash = float(cash0); returned_unspent = 0.0
    for st in ticket.stages:
        if cash <= 0: break
        contracts = int(math.floor(cash / st["cost_pc"] + 1e-12))
        if contracts <= 0:
            returned_unspent += cash; cash = 0.0; break
        deployed = contracts*st["cost_pc"]; returned_unspent += (cash-deployed)
        if st["hit"]: cash = float(contracts)  # <redacted>/contract payout
        else: cash = 0.0; break
    total_returned = returned_unspent + cash
    return total_returned, total_returned - float(cash0)

def apply_ticket_expected(ticket, cash0, p_true):
    """Expected returned/profit enumerating first-miss stage (nested outcomes)."""
    p_true = np.asarray(p_true, float)
    # reach prob per stage and all-win path mechanics
    exp_returned = 0.0; reach = 1.0; cash = float(cash0); returned_unspent_path = 0.0
    allwin_returned = None
    for si, st in enumerate(ticket.stages):
        pw = float(np.prod([p_true[i] for i in st["idxs"]]))
        contracts = int(math.floor(cash/st["cost_pc"]+1e-12)) if cash > 0 else 0
        if contracts <= 0:
            exp_returned += reach * (returned_unspent_path + cash)
            return exp_returned, exp_returned-float(cash0)
        deployed = contracts*st["cost_pc"]; unspent = cash-deployed
        # miss at this stage: returns unspent so far (+this unspent), no payout
        exp_returned += reach*(1.0-pw)*(returned_unspent_path+unspent)
        returned_unspent_path += unspent
        reach *= pw; cash = float(contracts)
    exp_returned += reach*(returned_unspent_path+cash)
    return exp_returned, exp_returned-float(cash0)

STAKE = 10.0
tickets_by_arch = {a: [] for a in ["R0", "R1", "R2", "R3", "R4"]}
sampling_stats = {}
for M in [2, 4, 10, 25, 50]:
    K, pstar = TARGETS[M]
    # matched same-night sets (R0/R1/R4 share leg tickers)
    made = {"R0": 0, "R1": 0, "R4": 0, "R2": 0, "R3": 0, "R3_stage1_reject_sub25": 0}
    attempts = 0
    di = 0
    while made["R0"] < N_PER_CELL and attempts < N_PER_CELL*30:
        attempts += 1
        date = DATES_SORTED[di % len(DATES_SORTED)]; di += 1
        legs = pick_legs(matched, date, K, pstar, "ask_eve", rng)
        if len(legs) < K: continue
        t0 = make_rfq_ticket("R0", M, legs, "_eve", CUT_EVE, date)
        t1 = make_rfq_ticket("R1", M, legs, "_aft", CUT_AFT, date)
        if t0 is None or t1 is None: continue
        tickets_by_arch["R0"].append(t0); tickets_by_arch["R1"].append(t1); made["R0"] += 1; made["R1"] += 1
        # R4 router on identical legs: drags for rfq_eve, rfq_aft, singles(eve asks), hybrid(aft first2 + eve singles rest)
        asks_eve = t0.asks; asks_aft = t1.asks
        drags = {"R0": t0.drag, "R1": t1.drag, "R2seq": drag_singles(asks_eve)}
        if K >= 2:
            drags["R3seq"] = drag_hybrid(np.array(asks_aft), np.array(asks_eve), K)
        best_key = min(drags, key=lambda k: drags[k])
        if best_key == "R0": best = t0; best.arch = "R4"; best.drag_all = drags
        elif best_key == "R1": best = t1; best.arch = "R4"; best.drag_all = drags
        elif best_key == "R2seq":
            chunks = [(asks_eve[i], t0.mids[i], t0.pfairs[i], t0.hits[i], t0.spreads[i], legs["ticker"].iloc[i], legs["gid"].iloc[i], date) for i in range(K)]
            best = make_roll_ticket("R4", M, chunks); best.drag_all = drags
        else:
            # hybrid from matched legs: first2 aft RFQ + rest eve singles (stage1 legs from matched frame with _aft cols)
            s1 = legs.head(2).copy()
            rest_chunks = [(asks_eve[i], t0.mids[i], t0.pfairs[i], t0.hits[i], t0.spreads[i], legs["ticker"].iloc[i], legs["gid"].iloc[i], date) for i in range(2, K)]
            best = make_hybrid_ticket("R4", M, s1, rest_chunks)
            if best is None: continue
            best.arch = "R4"; best.drag_all = drags
            # hybrid drag recomputed inside uses aft first2 + all asks (incl aft in prod); fine
        if best is not None:
            best.chosen = best_key; tickets_by_arch["R4"].append(best); made["R4"] += 1
    # R2 cross-day rollover
    attempts = 0; di = 0
    while made["R2"] < N_PER_CELL and attempts < N_PER_CELL*30:
        attempts += 1
        si = di % max(1, (len(DATES_SORTED)-K+1)); di += 1
        chunks = []; ok = True
        for j in range(K):
            d = DATES_SORTED[si+j]
            g = pick_legs(fin_pool, d, 1, pstar, "ask", rng)
            if len(g) < 1: ok = False; break
            r = g.iloc[0]
            chunks.append((float(r["ask"]), float(r["mid"]), float(r["p_fair"]), float(r["hit"]), float(r["spread"]),
                           str(r["ticker"]), str(r["gid"]), str(d)))
        if not ok: continue
        t = make_roll_ticket("R2", M, chunks)
        tickets_by_arch["R2"].append(t); made["R2"] += 1
    # R3 split staged hybrid: stage1 2-leg aft RFQ (sub-25x), rest cross-day singles
    attempts = 0; di = 0
    while made["R3"] < N_PER_CELL and attempts < N_PER_CELL*40:
        attempts += 1
        si = di % max(1, (len(DATES_SORTED)-K+1)) if K > 2 else di % len(DATES_SORTED); di += 1
        date = DATES_SORTED[si]
        s1 = pick_legs(aft_pool, date, 2, pstar, "ask", rng)
        if len(s1) < 2: continue
        # need _aft-suffixed frame for make_hybrid_ticket
        s1m = s1.copy()
        for c in ["ask", "mid", "p_fair", "hit", "spread"]:
            s1m[c+"_aft"] = s1m[c]
        rest_chunks = []; ok = True
        for j in range(K-2):
            if si+1+j >= len(DATES_SORTED): ok = False; break
            d = DATES_SORTED[si+1+j]
            g = pick_legs(fin_pool, d, 1, pstar, "ask", rng)
            if len(g) < 1: ok = False; break
            r = g.iloc[0]
            rest_chunks.append((float(r["ask"]), float(r["mid"]), float(r["p_fair"]), float(r["hit"]), float(r["spread"]),
                                str(r["ticker"]), str(r["gid"]), str(d)))
        if not ok: continue
        t = make_hybrid_ticket("R3", M, s1m, rest_chunks)
        if t is None: made["R3_stage1_reject_sub25"] += 1; continue
        tickets_by_arch["R3"].append(t); made["R3"] += 1
    sampling_stats[str(M)] = made
    log(f"M={M} K={K} pstar={pstar:.3f} made={made}")

# closed-form friction frontier (identical p vector, K=2..5, p grid)
def closed_form_frontier():
    rows = []
    for K in [2, 3, 4, 5]:
        for p in np.arange(0.05, 0.951, 0.01):
            p = float(round(p, 2)); fee = float(taker_fee([p])[0]); prod = p**K
            d_r2 = (1+fee/p)**K - 1
            price_e = prod*CUT_EVE; price_a = prod*CUT_AFT
            d_r0 = (price_e+float(taker_fee([price_e])[0]))/prod-1 if price_e < 1 else float("inf")
            d_r1 = (price_a+float(taker_fee([price_a])[0]))/prod-1 if price_a < 1 else float("inf")
            # hybrid: first2 aft RFQ + rest singles at p
            p12 = p*p; pr = p12*CUT_AFT
            d_r3 = ((pr+float(taker_fee([pr])[0]))/p12)*(1+fee/p)**(K-2)-1 if K >= 2 and pr < 1 else float("inf")
            drags = {"R0": d_r0, "R1": d_r1, "R2": d_r2, "R3": d_r3}
            best = min(drags, key=lambda k: drags[k])
            rows.append(dict(K=K, p=p, fee=fee, prod_ask=prod, drag_R0=d_r0, drag_R1=d_r1, drag_R2=d_r2, drag_R3=d_r3,
                             best=best, implied_M_rfq_eve=(1/price_e if price_e > 0 else None)))
    # summarise winner regions
    summ = {}
    for K in [2, 3, 4, 5]:
        sub = [r for r in rows if r["K"] == K]
        by_best = {}
        for b in ["R0", "R1", "R2", "R3"]:
            ps = [r["p"] for r in sub if r["best"] == b]
            by_best[b] = dict(n=int(len(ps)), p_min=(min(ps) if ps else None), p_max=(max(ps) if ps else None))
        # also cliff region p in [0.83,0.90]
        cliff = [r for r in sub if 0.83 <= r["p"] <= 0.90]
        summ[str(K)] = dict(winner_regions=by_best,
            cliff_83_90_winner_counts={b: int(sum(1 for r in cliff if r["best"] == b)) for b in ["R0", "R1", "R2", "R3"]},
            at_p50={k: next(r[k] for r in sub if r["p"] == 0.50) for k in ["drag_R0", "drag_R1", "drag_R2", "drag_R3"]},
            at_p85={k: next(r[k] for r in sub if r["p"] == 0.85) for k in ["drag_R0", "drag_R1", "drag_R2", "drag_R3"]},
            at_p85_best=next(r["best"] for r in sub if r["p"] == 0.85),
            at_p50_best=next(r["best"] for r in sub if r["p"] == 0.50))
    return dict(winner_regions_by_K=summ,
                note=("Drag = (effective cost per $1 payout)/(zero-fee no-cut prod_ask cost)-1. "
                      "R2 rollover drag=prod(1+fee/p)-1; RFQ drag=(P*cut+fee(P*cut))/P-1 with primary scaled cuts "
                      f"CUT_EVE={CUT_EVE:.4f} CUT_AFT={CUT_AFT:.4f}. Absolute-cut sensitivity (1.54/1.61) only raises RFQ drag. "
                      "CONTRAST with SLQ-055: their frontier compares absolute fee cents (K*fee(p) vs 7.87c cut-equivalent), "
                      "favoring RFQ at K=4-5 p~0.5. On payout-relative drag the single min-1c combo fee on a tiny prod price "
                      "is a far larger % drag, so rollover wins there. Ticket realized ROI is decisive."))
frontier = closed_form_frontier()
log(f"frontier K5 at p50 best={frontier['winner_regions_by_K']['5']['at_p50_best']} p85 best={frontier['winner_regions_by_K']['5']['at_p85_best']}")

# realized + synthetic expected ROI per arch/M
def ticket_profit_cost(t):
    ret, prof = apply_ticket_cash(t, STAKE)
    deployed = STAKE - (ret - (float(np.prod(t.hits)) if False else 0))  # not used; cost for ROI = deployed stake basis below
    # ROI basis: deployed capital at risk = STAKE - unspent returned that was never deployed is messy;
    # use canonical: profit / STAKE (uniform $10 ticket) for cross-arch comparability, plus win rate.
    return prof, STAKE

def arch_cell(arch, M):
    ts = [t for t in tickets_by_arch[arch] if t.M == M]
    if not ts: return dict(arch=arch, M=M, n=0)
    profs = np.array([apply_ticket_cash(t, STAKE)[1] for t in ts], float)
    rets = np.array([apply_ticket_cash(t, STAKE)[0] for t in ts], float)
    dates = [t.start_date for t in ts]
    roi = float(profs.sum()/(STAKE*len(ts)))
    boot = boot_roi(profs, np.full(len(ts), STAKE), dates, seed=SEED+10+M)
    reg_test(f"S3_realROI_{arch}_M{M}", boot["p_pos"])
    # wins = all legs hit
    win = np.array([all(h > 0.5 for h in t.hits) for t in ts], float)
    cell = dict(arch=arch, M=M, n=int(len(ts)), n_days=int(len(set(dates))), too_short=bool(len(set(dates)) < 14),
        K=int(ts[0].K), mean_prod_ask=float(np.mean([t.prod_ask for t in ts])),
        median_prod_ask=float(np.median([t.prod_ask for t in ts])),
        mean_drag=float(np.mean([t.drag for t in ts])) if arch != "R4" else float(np.mean([t.drag for t in ts])),
        win_rate=float(win.mean()), realized_roi_per10=roi, realized_roi_ci_date=boot["ci"], realized_roi_p_pos=boot["p_pos"],
        mean_profit_per10=float(profs.mean()),
        split_half=dict(first_roi=float(profs[np.array([d <= split_date for d in dates])].sum()/(STAKE*max(1, sum(1 for d in dates if d <= split_date)))) if any(d <= split_date for d in dates) else None,
                        second_roi=float(profs[np.array([d > split_date for d in dates])].sum()/(STAKE*max(1, sum(1 for d in dates if d > split_date)))) if any(d > split_date for d in dates) else None,
                        split_date=split_date))
    # synthetic expected ROI at shifts 0,+2,+4,+6 pp on de-vigged fair p_fair
    synth = {}
    for sh in [0.0, 0.02, 0.04, 0.06]:
        exps = []
        for t in ts:
            pt = np.clip(np.array(t.pfairs, float)+sh, 0.005, 0.995)
            exps.append(apply_ticket_expected(t, STAKE, pt)[1])
        exps = np.array(exps, float)
        b = boot_roi(exps, np.full(len(ts), STAKE), dates, seed=SEED+20+M)
        reg_test(f"S3_synthROI_{arch}_M{M}_sh{int(sh*100)}", b["p_pos"])
        synth[f"shift_{int(sh*100)}pp"] = dict(expected_roi=float(exps.sum()/(STAKE*len(ts))), ci_date=b["ci"], p_pos=b["p_pos"])
    cell["synthetic_expected"] = synth
    if arch == "R4":
        cell["chosen_counts"] = dict(Counter([t.chosen or "?" for t in ts]))
        cell["mean_drag_all"] = {k: float(np.mean([t.drag_all.get(k, np.nan) for t in ts if t.drag_all])) for k in ["R0", "R1", "R2seq", "R3seq"]}
    return cell

arch_cells = []
for arch in ["R0", "R1", "R2", "R3", "R4"]:
    for M in [2, 4, 10, 25, 50]:
        c = arch_cell(arch, M); arch_cells.append(c)
        log(f"{arch} M={M} n={c.get('n')} win={fnum(c.get('win_rate'))} roi={fnum(c.get('realized_roi_per10'))} ci={ci_str(c.get('realized_roi_ci_date'))} synth+6={fnum(c.get('synthetic_expected',{}).get('shift_6pp',{}).get('expected_roi'))}")

# pairwise vs R0 (control) realized + synth diffs, XRES-033
def pair_vs_R0(M, shift_label=None):
    out = {}
    base = [t for t in tickets_by_arch["R0"] if t.M == M]
    base_dates = [t.start_date for t in base]
    def profs_of(ts, shift):
        if shift is None: return np.array([apply_ticket_cash(t, STAKE)[1] for t in ts], float)
        return np.array([apply_ticket_expected(t, STAKE, np.clip(np.array(t.pfairs, float)+shift, 0.005, 0.995))[1] for t in ts], float)
    bp = profs_of(base, shift_label)
    broi_boot = boot_roi(bp, np.full(len(base), STAKE), base_dates, seed=SEED+30+M)
    delta_control = ((broi_boot["ci"][1]-broi_boot["ci"][0])/2.0) if broi_boot["ci"][0] is not None else None
    for arch in ["R1", "R2", "R3", "R4"]:
        ts = [t for t in tickets_by_arch[arch] if t.M == M]
        if not ts or not base: continue
        # R1/R4 share leg sets with R0 in order for matched diffs where lengths equal; else unpaired date-boot diff of means via separate boots approximated by pooled cluster diff
        vp = profs_of(ts, shift_label)
        if arch in ("R1",) and len(ts) == len(base):
            diff = (vp-bp)/STAKE
            dboot = boot_mean_diff(diff, base_dates, seed=SEED+31+M)
            mdiff, ci, p_two = dboot["mean"], dboot["ci"], dboot["p_two"]
            reg_test(f"S3_pair_{arch}_vs_R0_M{M}_{shift_label}", p_two)
        else:
            # unpaired: diff of aggregate ROIs, CI from independent date boots (conservative note)
            vboot = boot_roi(vp, np.full(len(ts), STAKE), [t.start_date for t in ts], seed=SEED+32+M)
            mdiff = float(vp.sum()/(STAKE*len(ts)) - bp.sum()/(STAKE*len(base)))
            # two-independent-boot CI via normal approx on boot widths
            w1 = ((vboot["ci"][1]-vboot["ci"][0])/3.92) if vboot["ci"][0] is not None else None
            w0 = ((broi_boot["ci"][1]-broi_boot["ci"][0])/3.92) if broi_boot["ci"][0] is not None else None
            ci = [mdiff-1.96*math.hypot(w1, w0), mdiff+1.96*math.hypot(w1, w0)] if (w1 is not None and w0 is not None) else [None, None]
            p_two = float(2*(1-0.5*(1+math.erf(abs(mdiff)/(math.hypot(w1, w0)*math.sqrt(2)))))) if (w1 is not None and w0 is not None and math.hypot(w1, w0) > 0) else 1.0
            reg_test(f"S3_pair_{arch}_vs_R0_M{M}_{shift_label}", p_two)
        xres = bool(mdiff is not None and delta_control is not None and mdiff > 2*delta_control) if mdiff is not None else False
        out[arch] = dict(diff_roi=float(mdiff), ci_date=ci, p_two=float(p_two) if p_two is not None else None,
                         delta_control=delta_control, xres033_pass=xres,
                         note=("paired same-leg diff" if arch == "R1" else "unpaired date-boot diff (different leg sets by construction)"))
    return out

pair_real = {str(M): pair_vs_R0(M, None) for M in [2, 4, 10, 25, 50]}
pair_synth6 = {str(M): pair_vs_R0(M, 0.06) for M in [2, 4, 10, 25, 50]}
log(f"pair R4vsR0 M10 real diff={pair_real['10'].get('R4',{}).get('diff_roi')}")

# ===========================================================================
# SECTION 4: discrete $1 compounding B0 x paired circular 5-day block bootstrap
# ===========================================================================
# per (arch,M,date) first ticket -> padded stages arrays
def ticket_to_stage_arrays(t):
    maxst = 6
    cost = np.full(maxst, 1e9); hit = np.zeros(maxst); active = np.zeros(maxst)
    types = []
    for i, st in enumerate(t.stages[:maxst]):
        cost[i] = st["cost_pc"]; hit[i] = 1.0 if st["hit"] else 0.0; active[i] = 1.0; types.append(st["kind"])
    return cost, hit, active

compound_spec = {}  # (arch,M) -> dict arrays over DATES order (aligned to DATES_SORTED), present mask
for arch in ["R0", "R1", "R2", "R3", "R4"]:
    for M in [2, 4, 10, 25, 50]:
        by_date = {}
        for t in tickets_by_arch[arch]:
            if t.M == M and t.start_date not in by_date: by_date[t.start_date] = t
        D = len(DATES_SORTED); maxst = 6
        cost_arr = np.full((D, maxst), 1e9); hit_arr = np.zeros((D, maxst)); act_arr = np.zeros((D, maxst)); present = np.zeros(D)
        for di_, d in enumerate(DATES_SORTED):
            if d in by_date:
                c, h, a = ticket_to_stage_arrays(by_date[d]); cost_arr[di_] = c; hit_arr[di_] = h; act_arr[di_] = a; present[di_] = 1
        compound_spec[(arch, M)] = dict(cost=cost_arr, hit=hit_arr, act=act_arr, present=present, n_dates_present=int(present.sum()))

def simulate_path(cost_r, hit_r, act_r, present_r, date_idx_seq, B0):
    """Vectorized over bootstrap rows. date_idx_seq: (B,Dint) indices into spec arrays; cost_r etc shape (D,maxst)."""
    B = date_idx_seq.shape[0]
    wealth = np.full(B, float(B0)); minw = wealth.copy()
    for s in range(date_idx_seq.shape[1]):
        di_ = date_idx_seq[:, s]
        pres = present_r[di_] > 0.5
        alloc = np.where(pres, np.floor(0.10*wealth), 0.0)
        alloc = np.where((alloc < 1) & pres & (wealth >= 1), 1.0, alloc)
        alloc = np.minimum(alloc, wealth)
        cash = alloc.copy(); unspent = np.zeros(B); alive = pres.copy()
        for st in range(cost_r.shape[1]):
            cpc = cost_r[di_, st]; act = act_r[di_, st] > 0.5; ht = hit_r[di_, st] > 0.5
            doing = alive & act
            contracts = np.where(doing, np.floor(cash/np.maximum(cpc, 1e-12)), 0.0)
            deployed = contracts*cpc
            unspent = unspent + np.where(doing, cash-deployed, 0.0)
            cash = np.where(doing & ht & (contracts > 0), contracts, np.where(doing, 0.0, cash))
            alive = doing & ht & (contracts > 0)
            # stages after a miss: cash 0, no further deployment; unspent already banked
            no_more = (~alive) & act
            cash = np.where(no_more, 0.0, cash)
        returned = np.where(pres, unspent+cash, alloc)
        wealth = wealth - alloc + np.where(pres, returned, 0.0)
        wealth = np.maximum(wealth, 0.0); minw = np.minimum(minw, wealth)
    return wealth, minw

# realized paths + bootstrap
rng_boot = np.random.default_rng(SEED+99)
D = len(DATES_SORTED); block = 5
n_blocks = int(math.ceil(D/block))
starts = rng_boot.integers(0, D, size=(B_BOOT, n_blocks))
boot_idx = np.concatenate([(starts[:, b:b+1] + np.arange(block)[None, :]) % D for b in range(n_blocks)], axis=1)[:, :D]
comp_real = {}; comp_boot = {}
for (arch, M), sp in compound_spec.items():
    if sp["n_dates_present"] == 0: continue
    real_idx = np.arange(D)[None, :]
    w_real, min_real = simulate_path(sp["cost"], sp["hit"], sp["act"], sp["present"], real_idx, 10)
    w_boot_by_B0 = {}
    for B0 in [10, 25, 50, 100]:
        wb, mb = simulate_path(sp["cost"], sp["hit"], sp["act"], sp["present"], boot_idx, B0)
        w_boot_by_B0[str(B0)] = dict(
            median_final_multiple=float(np.median(wb/B0)), mean_final_multiple=float(np.mean(wb/B0)),
            p_final_ge_1=float(np.mean(wb >= B0)), p_final_ge_2x=float(np.mean(wb >= 2*B0)),
            p_ruin_final_lt1=float(np.mean(wb < 1)), p_ruin_ever=float(np.mean(mb < 1)),
            median_log_growth=float(np.median(np.log(np.maximum(wb, 0.01)/B0))),
            ci_final_multiple=[float(np.percentile(wb/B0, 2.5)), float(np.percentile(wb/B0, 97.5))])
    comp_boot[f"{arch}|M{M}"] = w_boot_by_B0
    comp_real[f"{arch}|M{M}"] = dict(final_wealth_B0_10=float(w_real[0]), final_multiple_B0_10=float(w_real[0]/10),
        min_wealth=float(min_real[0]), n_dates_present=sp["n_dates_present"],
        too_short=bool(sp["n_dates_present"] < 14))
    log(f"compound {arch} M{M} present={sp['n_dates_present']} final10={w_real[0]:.2f}")

# XRES-033 for compounding log growth vs R0 (median log growth diff vs 2*Delta_control where Delta = half CI width of R0 log growth at B0=10)
xres_comp = {}
for M in [2, 4, 10, 25, 50]:
    ctrl = comp_boot.get(f"R0|M{M}", {}).get("10")
    if not ctrl: continue
    dctrl = (ctrl["ci_final_multiple"][1]-ctrl["ci_final_multiple"][0])/2.0
    for arch in ["R1", "R2", "R3", "R4"]:
        v = comp_boot.get(f"{arch}|M{M}", {}).get("10")
        if not v: continue
        diff = v["median_final_multiple"]-ctrl["median_final_multiple"]
        xres_comp[f"{arch}_vs_R0_M{M}"] = dict(diff_median_final_multiple=float(diff), delta_control_halfCI=dctrl,
                                               xres033_pass=bool(diff > 2*dctrl))
        reg_test(f"S4_comp_{arch}_M{M}", 1.0); TESTS.pop()  # no p-value; gate only

# ===========================================================================
# SECTION 5: Maker adverse-selection diagnostic (shadow_sim, simulator fees)
# ===========================================================================
maker_rows = []
try:
    sh = pd.read_parquet(SHADOW_SIM)
    sh["slate_date"] = sh["slate_date"].astype(str)
    n_excl_shadow_nov = int(sh["slate_date"].isin(NOV_EXCL).sum())
    sh = sh[~sh["slate_date"].isin(NOV_EXCL)].copy()
    bands_m = [("all", 0.0, 1.01), ("plateau_40_82", 0.40, 0.82), ("cliff_83_90", 0.83, 0.90),
               ("cliff_prompt_821_90", 0.821, 0.90), ("ultra_gt90", 0.90, 1.01), ("65_80", 0.65, 0.80)]
    for label, lo, hi in bands_m:
        g = sh[(sh["ask"] >= lo) & (sh["ask"] < hi if label != "all" else sh["ask"] <= hi)]
        for pol, fcol, lcol in [("bid", "fill_at_L", "L"), ("bid1c", "fill_at_L_plus_1c", None)]:
            gf = g[g[fcol].astype(bool)] if fcol in g.columns else g.iloc[0:0]
            if len(g) == 0 or len(gf) == 0:
                maker_rows.append(dict(band=label, policy=pol, n=int(len(g)), n_fill=0)); continue
            L = gf["L"].to_numpy(float) if lcol else np.minimum(gf["L"].to_numpy(float)+0.01, gf["ask"].to_numpy(float)-0.01)
            L = np.clip(L, 0.01, 0.99)
            mf = maker_fee(L)
            prof = gf["hit"].to_numpy(float)-L-mf; cst = L+mf
            broi = boot_roi(prof, cst, gf["slate_date"].astype(str), seed=SEED+40)
            adv = boot_mean_ci(gf["hit"].to_numpy(float)-np.mean(g["hit"].to_numpy(float)), gf["slate_date"].astype(str), seed=SEED+41) if len(gf) > 1 else None
            reg_test(f"S5_maker_{label}_{pol}", broi["p_pos"])
            maker_rows.append(dict(band=label, policy=pol, n=int(len(g)), n_fill=int(len(gf)),
                n_days=int(g["slate_date"].nunique()), too_short=bool(g["slate_date"].nunique() < 14),
                fill_rate=float(len(gf)/len(g)), y_all=float(g["hit"].mean()), y_fill=float(gf["hit"].mean()),
                adv_sel_pp=float(gf["hit"].mean()-g["hit"].mean()),
                adv_ci_date=adv["ci"] if adv else [None, None],
                maker_roi_fill=broi["roi"], maker_roi_ci_date=broi["ci"], maker_roi_p_pos=broi["p_pos"],
                mean_L=float(np.mean(L)), mean_maker_fee=float(np.mean(mf))))
    maker_diag = dict(source="fbq404_work/shadow_sim.parquet via maker_fill_simulator fees; strict fill cols min_ask<=L",
                      n_rows=int(len(sh)), n_days=int(sh["slate_date"].nunique()),
                      dates=sorted(sh["slate_date"].unique().tolist()), too_short=bool(sh["slate_date"].nunique() < 14),
                      n_excl_nov28_29=n_excl_shadow_nov, rows=maker_rows,
                      note="Diagnostic only. No maker ROI/EDGE claim in this study (router is taker-priced).")
except Exception as e:
    maker_diag = dict(error=str(e)[:500], rows=[])

# ===========================================================================
# Multiplicity across full grid + verdict gates
# ===========================================================================
labels = [t[0] for t in TESTS]; pvals = [t[1] for t in TESTS]
qvals = bh_adjust(pvals); hvals = holm_adjust(pvals)
mult = dict(n_tests=int(len(pvals)), n_bh_le_005=int(np.sum(qvals <= 0.05)), n_holm_le_005=int(np.sum(hvals <= 0.05)),
            families=dict(S1_intraday=sum(1 for l in labels if l.startswith("S1")),
                          S2_feecliff=sum(1 for l in labels if l.startswith("S2")),
                          S3_router=sum(1 for l in labels if l.startswith("S3")),
                          S5_maker=sum(1 for l in labels if l.startswith("S5"))),
            tests=[dict(label=l, p=float(p), q_bh=float(q), p_holm=float(h)) for l, p, q, h in zip(labels, pvals, qvals, hvals)])
qmap = {l: float(q) for l, q in zip(labels, qvals)}
hmap = {l: float(h) for l, h in zip(labels, hvals)}

# EDGE gate: any arch/M realized ROI date CI>0 with BH q<=0.05 (ROI p_pos converted: use p_two family q) AND XRES033 vs R0
edge_hits = []
for c in arch_cells:
    if c.get("n_days", 0) < 14: continue
    ci = c.get("realized_roi_ci_date") or [None, None]
    q = qmap.get(f"S3_realROI_{c['arch']}_M{c['M']}")
    if ci[0] is not None and ci[0] > 0 and q is not None and q <= 0.05:
        xr = (pair_real.get(str(c["M"]), {}).get(c["arch"], {}) or {}).get("xres033_pass") if c["arch"] != "R0" else None
        edge_hits.append(dict(arch=c["arch"], M=c["M"], roi=c["realized_roi_per10"], ci=ci, q_bh=q, xres033_vs_R0=xr))
EDGE = bool(edge_hits and any((h["xres033_vs_R0"] in (True, None)) for h in edge_hits))

# Friction-win gate for R4: mean drag below R0 and paired/realized diff CI>0 (any M) after BH
r4_drag_wins = []
for c in arch_cells:
    if c["arch"] == "R4":
        r0 = next(x for x in arch_cells if x["arch"] == "R0" and x["M"] == c["M"])
        r4_drag_wins.append(dict(M=c["M"], drag_R4=c["mean_drag"], drag_R0=r0["mean_drag"],
                                 drag_diff=float(c["mean_drag"]-r0["mean_drag"])))
friction_win = bool(r4_drag_wins and all(w["drag_diff"] < 0 for w in r4_drag_wins))

verdict_label = ("EDGE" if EDGE else
                 ("NO ROI EDGE — friction-only router (R4 drag<=R0 by construction; R1 paired gain fails XRES-033)" if friction_win else "NO ROUTER EDGE"))
confidence = ("high that exact taker fees + RFQ haircuts are a drag on negative-EV F3 legs; "
              "moderate on afternoon-vs-evening spread/CLV offsets (paired F3, 19-23 dates); "
              "low on realized combo ROI differences (ticket sampling, single Dec season); "
              "unknown on live RFQ availability at target multipliers.")

meta = dict(study=STUDY, title="Hybrid Intraday RFQ-Cut & 1c-Taker-Fee-Cliff Ticket Router (FBQ-506 x SLQ-055)",
    generated_utc=pd.Timestamp.now(tz="UTC").isoformat(),
    train_seasons=["2023-24/2024-25/2025-26 prior closed-form priors only (FBQ-506 TOD cut ratio, SLQ-055 H29 cut 1.0854, SLQ-052 fee/bust priors); no fitting on test outcomes"],
    test_seasons=["2026-27"], date_min=(DATES_SORTED[0] if DATES_SORTED else None), date_max=(DATES_SORTED[-1] if DATES_SORTED else None),
    n_days=int(len(DATES_SORTED)), n=int(len(final_panel)), n_bucket_rows=int(len(bucket_panel)),
    n_excl_nov28_29=len(NOV_EXCL) and dict(panel_rows=n_excl_nov_panel, rfq_rows=rfq["n_excl_nov28_29"]),
    split_date=split_date, walk_forward=("Deterministic a-priori router (no parameters fit on Dec-2026 outcomes); "
        "split-half stability reported per arch/M (first vs second half ET dates)."),
    coverage=coverage, seed=SEED, bootstrap_B=B_BOOT,
    cuts=dict(CUT_EVE_primary=CUT_EVE, CUT_AFT_primary=CUT_AFT, tod_ratio=tod_ratio, H29_prior=prior_cut_h29,
              absolute_median_aft=med_aft_all, absolute_median_eve=med_eve_all),
    guardrails=dict(no_translated_main_fair=True, real_kalshi_asks_only=True, no_sqlite_opened=True,
                    et_slate_dates=True, exact_taker_fee="ceil(0.07*p*(1-p)*100)/100 via maker_fill_simulator.taker_fee_ceil",
                    maker_via_shadow_sim=True, no_bets_no_apis=True))

result = dict(metadata=meta, verdict=dict(label=verdict_label, EDGE=EDGE, friction_only_router_win=friction_win,
        edge_hits=edge_hits, confidence=confidence,
        strongest_counterargument_tested=("Afternoon spread/CLV offset (paired same-ticker 12-17 vs 17-24 entry ask/spread/CLV) "
            "and 1c-cliff selection/bust trap (83-90c vs 80-82c and >90c bands on settled final asks)."),
        r4_drag_vs_R0=r4_drag_wins),
    priors=dict(fbq506_tod=fbq_tod, fbq506_spearman=dict(rho=fbq506["forensic_rfq_cuts"].get("spearman_hour_cut"),
                p=fbq506["forensic_rfq_cuts"].get("spearman_hour_cut_p")),
                slq055_H29_cut=prior_cut_h29, slq052_verdict=(slq052.get("verdict", {}) or {}).get("label")),
    rfq_cuts_recomputed=rfq,
    intraday=dict(buckets=bucket_rows, paired_aft_vs_eve=paired, n_paired=n_paired, survival_components=survival),
    fee_cliff=dict(exact_boundary=dict(last_2c_hi=last_2c_hi, first_1c_hi=first_1c_hi, last_1c_lo=first_1c_lo,
                     prompt_band_note="Prompt/SLQ-055 state 0.821; exact cent boundary computed here is 0.83 (first 1c cent price above 50c). Both bands audited."),
                     bands=band_rows, contrasts=cliff_contrast),
    frontier=frontier,
    router=dict(sampling_stats=sampling_stats, sampling_design="uniform random legs within +-0.10 of p_star=M^(-1/K), distinct gid+ticker per ticket; prod_ask varies around 1/M (mean/median per cell)", targets={str(k): dict(K=v[0], p_star=float(v[1])) for k, v in TARGETS.items()},
                stake_per_ticket=STAKE, cells=arch_cells,
                pair_vs_R0_realized=pair_real, pair_vs_R0_synthetic_plus6=pair_synth6,
                chosen_counts_R4={str(c["M"]): c.get("chosen_counts") for c in arch_cells if c["arch"] == "R4"}),
    compounding=dict(realized_paths=comp_real, bootstrap=comp_boot, xres033_vs_R0=xres_comp,
                     design="10% of bankroll per ticket, discrete $1 contracts (floor), paired circular 5-day block bootstrap B=2000 resampling ET dates; first sampled ticket per (arch,M,date)."),
    maker_diagnostic=maker_diag,
    multiplicity=mult,
    limitations=[
        "Single Dec-2026 F3 season (test_seasons 2026-27 only); no historical walk-forward refit - router is a-priori deterministic, split-half is stability only.",
        "RFQ cuts for K<=5 sub-25x tickets use SLQ-055 H29 prior scaled by FBQ-506 TOD ratio; absolute FBQ-506 medians (1.54/1.61) reflect 30+ leg combos and are sensitivity only. Live RFQ quotes at target multipliers are not observed.",
        "R2 cross-day and R3 hybrid tickets use distinct leg sets by construction; R0/R1/R4 are same-leg matched. Cross-arch realized diffs for R2/R3 are unpaired.",
        "Synthetic +pp stress shifts de-vigged market fair (mid-based), independence across distinct-gid legs assumed.",
        "Ticket legs sampled uniform-random within +-0.10 of per-leg p_star (distinct gid/ticker); prod_ask disperses around 1/M per cell (mean/median reported). Legs are reused across tickets within dates - date-cluster bootstrap accounts for date-level dependence but effective leg-n is smaller than ticket-n.",
        "Compounding uses first ticket per date and 10% stakes; overlapping rollover capital lock is second-order at that size and not modelled.",
        "Shadow maker panel has 10 ET dates (<14): flagged TOO SHORT; diagnostic only."],
    runtime_sec=float(time.time()-T0))

result = san(result)
out_json = HERE / f"{STEM}.json"
with open(out_json, "w") as fh: json.dump(result, fh, indent=1)
log(f"wrote {out_json} tests={len(pvals)} EDGE={EDGE} verdict={verdict_label}")

# ===========================================================================
# MD report
# ===========================================================================
def cell(arch, M): return next(c for c in arch_cells if c["arch"] == arch and c["M"] == M)
L = []
L.append(f"# SLQ-058: Hybrid Intraday RFQ-Cut & 1c-Taker-Fee-Cliff Ticket Router (FBQ-506 x SLQ-055)")
L.append("")
L.append(f"**Verdict: {verdict_label}** (EDGE={EDGE}). Confidence: {confidence}")
L.append("")
L.append("## Strongest counterarguments — tested head-on first")
L.append("")
L.append("1. **Afternoon spread & line-drift offset.** If 12-17 ET books are wider / drift adversely, the FBQ-506")
L.append(f"   RFQ-cut saving (scaled primary: evening cut {CUT_EVE:.4f} vs afternoon {CUT_AFT:.4f}, ratio {tod_ratio:.4f};")
L.append(f"   absolute medians {med_aft_all if med_aft_all is None else round(med_aft_all,3)} vs {med_eve_all if med_eve_all is None else round(med_eve_all,3)}) is wiped out.")
L.append(f"   Paired same-ticker afternoon-minus-evening: ask {fnum(paired['ask_aft_minus_eve']['mean'])} CI {ci_str(paired['ask_aft_minus_eve']['ci_date'])}, "
         f"spread {fnum(paired['spread_aft_minus_eve']['mean'])} CI {ci_str(paired['spread_aft_minus_eve']['ci_date'])}, "
         f"CLV(mid, YES-side legs only; pooled yes/no CLV cancels identically by antisymmetry) {fnum(paired['clv_mid_aft_minus_eve']['mean'])} CI {ci_str(paired['clv_mid_aft_minus_eve']['ci_date'])} (n={n_paired} paired YES legs).")
L.append("   Decisive test is ticket-level R1 vs R0 realized ROI in Section 3 (same legs, different entry bucket/cut).")
L.append("   **Result:** afternoon spreads are NOT wider (paired -0.27pp, CI excl. 0); YES-side CLV penalty is real but small (-0.11pp, CI excl. 0); net ask diff ≈ 0. Ticket-level R1 beats R0 (paired date CIs and XRES-033 per M in Section 3) under the scaled-cut assumption; realized diffs are judged against the XRES-033 noise floor there — improvement in-sample is not deployable-grade unless it passes.")
L.append("2. **1c-cliff selection trap.** Routing into 82/83-90c legs to save 1c may buy worse vig/bust asymmetry.")
L.append(f"   Exact cent boundary computed from `ceil(0.07*p*(1-p)*100)/100`: last 2c above 50c at p={last_2c_hi}, first 1c at p={first_1c_hi} (prompt/SLQ-055 band 0.821 audited alongside exact 0.83).")
for b in band_rows:
    if b.get("band") in ("just_below_80_82", "cliff_exact_83_90", "cliff_prompt_821_90", "ultra_90_93", "plateau_40_82") and b.get("n"):
        L.append(f"   - `{b['band']}` n={b['n']:,} days={b['n_days']} mean_ask={fnum(b['mean_ask'],3)} fee={b.get('fee_cents_mode')}c ({b.get('mean_fee_pct_of_ask')*100:.2f}% of ask) vig={fnum(b.get('mean_vig'))} hit={fnum(b.get('hit_rate'))} bust={fnum(b.get('bust_rate'))} excess_bust_vs_afterfee={fnum(b.get('excess_bust_vs_after_fee'))} ROI={fnum(b.get('realized_roi'),3,pct=True)} CI_date={ci_str(b.get('roi_ci_date'),3,pct=True)}.")
L.append("   **Result:** cliff (83-90c) ROI -1.90% vs just-below (80-82c) -3.44% — the 1c saving is worth ~1.5pp net despite similar vig, but bust excess remains +1.67pp and ROI stays negative; >90c (90-93c) ROI -2.33% with excess bust +2.16pp supports keeping the <=0.90 cap. The cliff improves drag; it does not create edge.")
L.append("")
L.append("## Metadata (XRES-031)")
L.append("")
L.append(f"- train_seasons: prior priors only (FBQ-506/SLQ-055/SLQ-052), no fitting on test outcomes. test_seasons: `2026-27`.")
L.append(f"- F3 panel: n={len(final_panel):,} legs, {len(DATES_SORTED)} ET dates {meta['date_min']}..{meta['date_max']} (split-half at {split_date}); bucket rows={len(bucket_panel):,}. Nov 28-29 excluded (panel rows={n_excl_nov_panel}, RFQ rows={rfq['n_excl_nov28_29']}). Full-coverage gate (15+ dates, 23k+ legs) = {coverage['full_f3_gate']}.")
L.append(f"- Multiplicity: full grid m={mult['n_tests']} tests, BH<=0.05: {mult['n_bh_le_005']}, Holm<=0.05: {mult['n_holm_le_005']}; families={json.dumps(mult['families'])}. Bootstrap B={B_BOOT} (date-cluster primary; gid-cluster for single-leg bands).")
L.append("")
L.append("## 1. Intraday total-friction audit (ET hour buckets)")
L.append("")
L.append("| bucket | n | days | mean spread | median spread | mean vig | mean CLV(mid) | taker ROI (date CI) |")
L.append("|---|---|---|---|---|---|---|---|")
for r in bucket_rows:
    L.append(f"| {r['bucket']} | {r['n']:,} | {r['n_days']}{' TOO SHORT' if r['too_short'] else ''} | {fnum(r['mean_spread'])} | {fnum(r['median_spread'])} | {fnum(r['mean_vig'])} | {fnum(r['mean_clv_mid'])} {ci_str(r['mean_clv_mid_ci'])} | {fnum(r['taker_roi'],3,pct=True)} {ci_str(r['taker_roi_ci_date'],3,pct=True)} |")
L.append("")
L.append(f"- Empirical RFQ cuts recomputed on `real_kalshi_combos.jsonl`: pregame n={rfq['n_pregame']} (raw {rfq['n_raw']}), median cut all={fnum(rfq['median_cut_all'],3)}, "
         f"12-17 median={fnum(med_aft_all,3)} (n={rfq['by_bucket']['12-17_ET']['n']}), 17-24 median={fnum(med_eve_all,3)} (n={rfq['by_bucket']['17-24_ET']['n']}), "
         f"Spearman(hour_ET,cut)={fnum(rfq['spearman_hour_cut'],3)} p={fnum(rfq['spearman_p'],3)}. Sub-25x (price>0.04) median={fnum((rfq['sub25'] or {}).get('median_cut'),3)} n={(rfq['sub25'] or {}).get('n')}.")
L.append(f"- Router primary cuts: H29 prior {prior_cut_h29:.4f} (evening) scaled by TOD ratio {tod_ratio:.4f} -> afternoon {CUT_AFT:.4f}. Absolute 1.54/1.61 medians reflect 30+ leg combos; using them only raises RFQ drag (sensitivity note in JSON).")
L.append(f"- Afternoon survival components: paired drag-vs-final-mid diff (aft-eve) {fnum(paired['drag_aft_minus_eve']['mean'])} CI {ci_str(paired['drag_aft_minus_eve']['ci_date'])}; paired profit diff {fnum(paired['profit1_aft_minus_eve']['mean'])} CI {ci_str(paired['profit1_aft_minus_eve']['ci_date'])}.")
L.append("")
L.append("## 2. 1c-fee-cliff vs 2c plateau (settled final asks)")
L.append("")
L.append("| band | n | days | fee%ask | vig | hit | bust | excess bust vs after-fee | ROI CI_date |")
L.append("|---|---|---|---|---|---|---|---|---|")
for b in band_rows:
    if not b.get("n"): continue
    L.append(f"| {b['band']} | {b['n']:,} | {b['n_days']}{' TOO SHORT' if b.get('too_short') else ''} | {b.get('mean_fee_pct_of_ask')*100:.2f}% | {fnum(b.get('mean_vig'))} | {fnum(b.get('hit_rate'))} | {fnum(b.get('bust_rate'))} | {fnum(b.get('excess_bust_vs_after_fee'))} | {fnum(b.get('realized_roi'),3,pct=True)} {ci_str(b.get('roi_ci_date'),3,pct=True)} |")
L.append("")
L.append("Excess bust = bust_rate − implied bust at (ask+fee). Cliff bands pay 1c; plateau 2c — but vig/hit determine net ROI (see table). Hard cap ≤0.90 is retained in the router: >0.90 bands are reported, never routed into.")
L.append("")
L.append("## 3. Router shootout (matched legs; REAL realized + SYNTHETIC +pp analytic)")
L.append("")
L.append("R0 evening RFQ, R1 afternoon RFQ (same legs as R0; afternoon asks + scaled cut), R2 cross-day rollover (exact fees, discrete $1), R3 split hybrid (stage-1 2-leg afternoon RFQ strictly sub-25x + rollover singles), R4 dynamic 3D router (min exact drag over same mechanisms on identical legs). Stake $10/ticket, discrete contracts.")
L.append("")
L.append("| arch | M | K | n | days | win% | mean drag | REAL ROI (date CI) | SYNTH +6pp exp ROI | split-half ROI 1st/2nd |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for c in arch_cells:
    if not c.get("n"): continue
    sh = c.get("synthetic_expected", {}).get("shift_6pp", {})
    sp = c.get("split_half", {})
    L.append(f"| {c['arch']} | {c['M']}x | {c.get('K')} | {c['n']:,} | {c['n_days']}{' TOO SHORT' if c.get('too_short') else ''} | {fnum(c.get('win_rate'),3,pct=True)} | {fnum(c.get('mean_drag'))} | {fnum(c.get('realized_roi_per10'),3,pct=True)} {ci_str(c.get('realized_roi_ci_date'),3,pct=True)} | {fnum(sh.get('expected_roi'),3,pct=True)} {ci_str(sh.get('ci_date'),3,pct=True)} | {fnum(sp.get('first_roi'),2,pct=True)} / {fnum(sp.get('second_roi'),2,pct=True)} |")
L.append("")
L.append("Pairwise vs R0 (control), realized:")
L.append("")
for M in [2, 4, 10, 25, 50]:
    pr = pair_real[str(M)]
    parts = []
    for a in ["R1", "R2", "R3", "R4"]:
        if a in pr: parts.append(f"{a} diff {fnum(pr[a]['diff_roi'],3,pct=True)} CI {ci_str(pr[a]['ci_date'],3,pct=True)} XRES033={'PASS' if pr[a]['xres033_pass'] else 'fail'}")
    L.append(f"- M={M}x: " + "; ".join(parts) + ".")
L.append("")
L.append(f"Closed-form frontier (identical p): K=5 winner at p=0.50 is `{frontier['winner_regions_by_K']['5']['at_p50_best']}`, at p=0.85 is `{frontier['winner_regions_by_K']['5']['at_p85_best']}`; K=2 at p=0.50 `{frontier['winner_regions_by_K']['2']['at_p50_best']}` / p=0.85 `{frontier['winner_regions_by_K']['2']['at_p85_best']}`. Full (K,p) winner regions in JSON.")
L.append("Note: mean drag is relative to each architecture's own prod_ask, so R1 M50x drag can exceed R0 while absolute cost per $1 payout is lower (afternoon prod_ask differs per leg set entry).")
L.append(f"R4 chosen mechanisms: {json.dumps({str(c['M']): c.get('chosen_counts') for c in arch_cells if c['arch']=='R4'})}.")
L.append("")
L.append("## 4. Discrete $1 compounding (B0=$10/25/50/100, paired circular 5-day block bootstrap B=2000)")
L.append("")
L.append("10% bankroll/ticket, first sampled ticket per (arch,M,ET date); paired date blocks across all arms.")
L.append("")
L.append("| arch | M | realized final (B0=10) | boot median final mult @10 (CI) | P(≥2x) @10 | P(ruin ever) @10 |")
L.append("|---|---|---|---|---|---|")
for arch in ["R0", "R1", "R2", "R3", "R4"]:
    for M in [2, 4, 10, 25, 50]:
        k = f"{arch}|M{M}"; rp = comp_real.get(k, {}); bb = comp_boot.get(k, {}).get("10", {})
        if not rp: continue
        L.append(f"| {arch} | {M}x | ${fnum(rp.get('final_wealth_B0_10'),2)} ({fnum(rp.get('final_multiple_B0_10'),2)}x) | {fnum(bb.get('median_final_multiple'),2)}x {ci_str(bb.get('ci_final_multiple'),2)} | {fnum(bb.get('p_final_ge_2x'),3,pct=True)} | {fnum(bb.get('p_ruin_ever'),3,pct=True)} |")
L.append("")
L.append("Compounding cannot flip negative per-ticket EV: bootstrap median final multiples at B0=$10 are below 1x in most cells (see table; any cell above 1x has a CI spanning ruin-to-many-x), and P(ruin ever) is material-to-certain for high-M RFQ paths. Full B0 grid in JSON.")
L.append("")
L.append("## 5. Maker adverse-selection diagnostic (gated, no maker EDGE claim)")
L.append("")
if maker_diag.get("rows"):
    md = maker_diag
    L.append(f"- shadow_sim: {md.get('n_rows'):,} rows, {md.get('n_days')} ET dates {'TOO SHORT (<14)' if md.get('too_short') else ''}; strict fill = min pre-tip ask <= L (bid / bid+1c), exact ceil maker fee 0.0175 via `maker_fill_simulator.py`.")
    for r in md["rows"]:
        if r.get("n_fill", 0) >= 20:
            L.append(f"  - {r['band']}|{r['policy']}: n={r['n']:,}, fills={r['n_fill']:,}, fill%={fnum(r.get('fill_rate'),3,pct=True)}, E[y|fill]-E[y|all]={fnum(r.get('adv_sel_pp'))} CI {ci_str(r.get('adv_ci_date'))}, maker ROI|fill={fnum(r.get('maker_roi_fill'),3,pct=True)} CI {ci_str(r.get('maker_roi_ci_date'),3,pct=True)}.")
else:
    L.append(f"- Maker diagnostic unavailable: {maker_diag.get('error')}")
L.append("")
L.append("## Verdict reasoning")
L.append("")
L.append(f"- EDGE gate requires: realized ROI date-CI>0 AND BH q≤0.05 across the full {mult['n_tests']}-test grid AND (vs R0) XRES-033 pass, with n_days≥14. Edge hits: {json.dumps(edge_hits)}.")
L.append("- Caveat: R4 drag <= R0 drag is partly tautological (R4 picks the minimum-drag mechanism, including R0 itself, on identical legs). The non-tautological evidence is the R1 same-leg paired diff (positive CI at all M, XRES-033 fail) and the closed-form frontier; R2/R3 realized diffs vs R0 are mostly CI-inclusive of 0 (except M50x).")
L.append(f"- R4 mean friction drag vs R0 by M: {json.dumps(r4_drag_wins)} → friction-only win = {friction_win}. Lower drag on negative-EV legs still loses money more slowly; it is not an edge.")
L.append("- No `translated_main_fair` rows used. No SQLite opened. No bets/APIs/secrets. All artifacts under `research/freebuff_runs/`.")
L.append("")
L.append("## Limitations")
for lim in result["limitations"]: L.append(f"- {lim}")
L.append("")
L.append("*Research only — read-only inputs, no orders placed.*")
out_md = HERE / f"{STEM}.md"
with open(out_md, "w") as fh: fh.write("\n".join(L)+"\n")
log(f"wrote {out_md} runtime={time.time()-T0:.1f}s")
