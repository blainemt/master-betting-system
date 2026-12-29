#!/usr/bin/env python3
"""SLQ-061: FBQ-462 discrete point-mass monetization via rung selection, 1c fee cliff, combos, rollovers.

Research only. Read-only inputs (parquet/jsonl/sqlite mode=ro). No bets/APIs/live processes/git commits.
All new artifacts under research/freebuff_runs/. Uses FBQ-462 model builders/fits and
maker_fill_simulator.py for the maker diagnostic on fbq404_work/shadow_sim.parquet.
"""
from __future__ import annotations
import importlib.util, json, math, os, pickle, shutil, subprocess, time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "SLQ-061"
STEM = "slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
FBQ462_PY = HERE / "fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
SLQ055_JSON = HERE / "slq055_cross_day_multi_slate_rollover_chains_vs_same_night_h29_rfq_combos.json"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
WORK = HERE / "slq061_work"
SEED = 61061
B_BOOT = 2000
STAKE = 10.0
SPREAD_MAX = 0.05
NOV_EXCL_SHORT = {"11-28", "11-29"}
NOV_EXCL_FULL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
TESTS = []
_SEED_COUNTER = [0]

def log(m):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {m}", flush=True)

def san(o):
    if isinstance(o, dict): return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o); return v if math.isfinite(v) else None
    if isinstance(o, Path): return str(o)
    return o

def next_seed():
    _SEED_COUNTER[0] += 1
    return SEED + 1000 + _SEED_COUNTER[0]

def assert_new_or_untracked(paths):
    for p in paths:
        if not p.exists():
            continue
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file: {rel}")

assert_new_or_untracked([OUT_JSON, OUT_MD])

# --- import reusable parent code (do not run its main) ---
spec = importlib.util.spec_from_file_location("fbq462_mod", FBQ462_PY)
fbq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fbq)
# redirect ALL fbq caches into our work dir; clean any empty fbq462_work dir created at import
WORK.mkdir(parents=True, exist_ok=True)
fbq.WORK = WORK
fbq.F3_CACHE = WORK / "f3_panel.pkl"
fbq.NBA_BOX_CACHE = WORK / "nba_box_logs.pkl"
fbq.NHL_BOX_CACHE = WORK / "nhl_box_logs.pkl"
fbq_legacy_work = HERE / "fbq462_work"
try:
    if fbq_legacy_work.exists() and not any(fbq_legacy_work.iterdir()):
        fbq_legacy_work.rmdir()
except Exception:
    pass
spec_m = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
MFS = importlib.util.module_from_spec(spec_m)
spec_m.loader.exec_module(MFS)

# ===========================================================================
# Bootstrap / multiplicity helpers
# ===========================================================================
def _factorize(clusters):
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA"
            for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))

def boot_roi(profit, cost, clusters, B=B_BOOT, seed=None):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(roi=None, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    roi = float(profit.sum() / cost.sum())
    if C < 3 or len(profit) < 10:
        return dict(roi=roi, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Pb = P[idx].sum(1); Cb = Cs[idx].sum(1)
    draws = np.where(Cb > 0, Pb / Cb, np.nan); draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(roi=roi, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(roi=roi, ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo), n_clusters=int(C))

def boot_delta(delta, clusters, B=B_BOOT, seed=None):
    d = np.asarray(delta, float); ok = np.isfinite(d); d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(point=None, ci=[None, None], p_two=1.0, p_time_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    point = float(np.mean(d))
    if C < 3:
        return dict(point=point, ci=[None, None], p_two=1.0, p_time_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1); den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan); draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(point=point, ci=[None, None], p_two=1.0, p_time_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(point=point, ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_time_improve=float(p_hi if point < 0 else p_lo),
                p_lo_le0=float(p_lo), p_hi_ge0=float(p_hi), n_clusters=int(C))

def boot_cluster_roi_diff(df_a, df_b, profit_col, cost_col, cluster_col, B=B_BOOT, seed=None):
    """Same-cluster bootstrap of aggregate ROI difference (A - B), not trade-matched."""
    if len(df_a) == 0 or len(df_b) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=0)
    ca = df_a[cluster_col].astype(str).to_numpy(); cb = df_b[cluster_col].astype(str).to_numpy()
    labels = sorted(set(ca) | set(cb)); lab_idx = {l: i for i, l in enumerate(labels)}; C = len(labels)
    ia = np.array([lab_idx[x] for x in ca], int); ib = np.array([lab_idx[x] for x in cb], int)
    Pa = np.bincount(ia, weights=df_a[profit_col].to_numpy(float), minlength=C)
    Ca = np.bincount(ia, weights=df_a[cost_col].to_numpy(float), minlength=C)
    Pb = np.bincount(ib, weights=df_b[profit_col].to_numpy(float), minlength=C)
    Cb = np.bincount(ib, weights=df_b[cost_col].to_numpy(float), minlength=C)
    point = float(Pa.sum() / max(Ca.sum(), 1e-12) - Pb.sum() / max(Cb.sum(), 1e-12))
    if C < 3:
        return dict(point=point, ci=[None, None], p_two=1.0, n_clusters=int(C))
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    ra = Pa[idx].sum(1) / np.maximum(Ca[idx].sum(1), 1e-12)
    rb = Pb[idx].sum(1) / np.maximum(Cb[idx].sum(1), 1e-12)
    draws = ra - rb; draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(point=point, ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(point=point, ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_lo_le0=float(p_lo), n_clusters=int(C))

def bh_adjust(pvals):
    p = np.asarray(pvals, float); out = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return out
    pv = p[ok]; order = np.argsort(pv); m = len(pv)
    q = pv[order] * m / np.arange(1, m + 1); q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m); tmp[order] = np.clip(q, 0, 1); out[ok] = tmp; return out

def holm_adjust(pvals):
    p = np.asarray(pvals, float); out = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return out
    pv = p[ok]; order = np.argsort(pv); m = len(pv); adj = np.empty(m); run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx])); adj[idx] = run
    out[ok] = adj; return out

def add_test(kind, family, label, p, *, n=None, n_days=None, n_games=None, point=None, ci=None,
             cluster=None, extra=None, **kw):
    t = dict(id=label, kind=kind, family=family, label=label, n=(int(n) if n is not None else None),
             n_days=(int(n_days) if n_days is not None else None),
             n_games=(int(n_games) if n_games is not None else None),
             point=point, ci=ci, p_value=(float(p) if p is not None and math.isfinite(float(p)) else None),
             cluster=cluster, extra=extra or {})
    t.update(kw)
    TESTS.append(t)
    return t

loss_vals = fbq.loss_vals

# ===========================================================================
# Fee formula / exact cliff audit
# ===========================================================================
grid = np.arange(1, 100) / 100.0
gfees = fbq.kalshi_fee(grid, fbq.TAKER)
upper = grid >= 0.5
first_1c = float(grid[upper & (gfees <= 0.0100001)].min())
last_2c = float(grid[upper & (grid < first_1c - 1e-9) & (gfees >= 0.0199999)].max())
fee_audit = dict(formula="ceil(0.07*p*(1-p)*100)/100", taker_rate=0.07,
                 at_0p82=float(fbq.kalshi_fee([0.82])[0]),
                 at_0p83=float(fbq.kalshi_fee([0.83])[0]),
                 last_2c_price=last_2c, first_1c_price=first_1c,
                 exact_boundary_note=("Requested band label is 0.82-0.90, but exact ceil formula gives 2c at p=0.82 "
                                      "and first 1c at p=0.83; both requested bands and exact cliff bands are reported."))
log(f"fee cliff audit: last_2c={last_2c:.2f} first_1c={first_1c:.2f}")

# ===========================================================================
# RFQ cut priors recompute (same source/filters as SLQ-058; empirical, read-only)
# ===========================================================================
def _leg_ask(leg):
    if not isinstance(leg, dict): return None
    for k in ("ask", "ask_at_build", "yes_ask", "side_ask", "market_ask", "price", "ask_now"):
        z = leg.get(k)
        if isinstance(z, (int, float)) and 0 < z < 1: return float(z)
    return None

def _utc_to_et(raw):
    try:
        s = str(raw).strip()
        if not s: return None
        d = pd.Timestamp(s)
        if d.tzinfo is None: d = d.tz_localize("UTC")
        return d.tz_convert(ET)
    except Exception:
        return None

def recompute_rfq_cuts():
    raw_n = 0; rows = []; n_excl_nov = 0; file_cache = {}
    with open(COMBOS) as fh:
        for line in fh:
            raw_n += 1
            try: o = json.loads(line)
            except Exception: continue
            price = None; v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1: price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"]) / float(o["contracts"])
                    if 0 < z < 1: price = z
                except Exception: pass
            if price is None: continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    pth = lf if os.path.isabs(lf) else str(ROOT / lf)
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
                va = [_leg_ask(l) for l in legs]
                if len(va) == len(legs) and all(z is not None for z in va): pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0): continue
            ts_raw = str(o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or "")
            et = _utc_to_et(ts_raw)
            if et is not None and et.strftime("%Y-%m-%d") in NOV_EXCL_FULL:
                n_excl_nov += 1; continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")): continue
            cut = price / float(pa)
            if not math.isfinite(cut): continue
            rows.append(dict(cut=cut, price=price, prod_ask=float(pa), n_legs=len(legs)))
    def summ(sub):
        c = np.array([r["cut"] for r in sub], float)
        if len(c) == 0: return dict(n=0, median_cut=None, p25=None, p75=None, frac_sub1=None)
        return dict(n=int(len(c)), median_cut=float(np.median(c)),
                    p25=float(np.percentile(c, 25)), p75=float(np.percentile(c, 75)),
                    frac_sub1=float(np.mean(c < 1.0)))
    sub25 = [r for r in rows if r["price"] > 0.04]
    by_nlegs = {k: summ([r for r in rows if r["n_legs"] == k]) for k in sorted(set(r["n_legs"] for r in rows)) if 2 <= k <= 6}
    return dict(n_raw=raw_n, n_pregame=len(rows), n_excl_nov28_29=n_excl_nov,
                all=summ(rows), sub25=summ(sub25), by_nlegs_le6=by_nlegs,
                note="Empirical posted RFQ price / product ask from data/real_kalshi_combos.jsonl; pregame only; Nov 28-29 excluded.")

rfq = recompute_rfq_cuts()
try:
    h29_prior = float(json.load(open(SLQ055_JSON))["closed_form_frontier"]["H29_empirical_cut"])
except Exception:
    h29_prior = 1.0854387746785377
log(f"rfq cuts: pregame={rfq['n_pregame']} sub25={rfq['sub25']['n']} median={rfq['sub25']['median_cut']} h29={h29_prior}")

CUT_SCENARIOS = {
    "median_sub25": rfq["sub25"]["median_cut"],
    "p25_sub25": rfq["sub25"]["p25"],
    "p75_sub25": rfq["sub25"]["p75"],
    "median_all": rfq["all"]["median_cut"],
    "h29_prior": h29_prior,
}

# ===========================================================================
# Load F3 panel + inputs
# ===========================================================================
log("loading F3 real Kalshi panel (quote_time_log + results.jsonl) ...")
f3 = fbq.load_f3_panel(force=False)
cov_full = f3["cov_full"]; cov_series = f3["cov_series"]
log(f"F3 full coverage gate={cov_full['full_f3_coverage_gate']} legs={cov_full['quote_time_log']['unique_legs']:,} "
    f"ET dates={cov_full['quote_time_log']['et_dates']} target legs={len(f3['legs']):,}")

log("loading market consensus + box logs ...")
mkt = fbq.load_odds_consensus_windows()
nba_box = fbq.load_nba_box_logs(force=False)
nhl_box = fbq.load_nhl_box_logs(force=False)

# ===========================================================================
# Historical F1/F2 OOS model evaluation + final fits
# ===========================================================================
hist_summaries = []
final_fits = {}

def eval_hist_key(panel, sport, stat):
    log(f"hist OOS start {sport} {stat} rows={len(panel):,}")
    tr_all = panel[panel["season_label"].isin(fbq.ALL_HIST)].copy()
    fit_final = fbq.fit_models_for_stat(tr_all, stat, sport)
    out_rows = []
    for fold in fbq.FOLDS:
        tr = panel[panel["season_label"].isin(fold["train"])].copy()
        te = panel[panel["season_label"] == fold["test"]].copy()
        if len(tr) < 100 or len(te) < 50: continue
        fit = fbq.fit_models_for_stat(tr, stat, sport)
        preds = fbq.predict_df(fit, te, stat, sport)
        for k, v in preds.items(): te[k] = v
        y = te["y_yes"].to_numpy(float)
        p = te["p_CMP_GLM"].to_numpy(float)
        pg = te["p_Gauss_GLM"].to_numpy(float)
        pg_base = te["p_Gauss"].to_numpy(float)
        mkt_close = pd.to_numeric(te.get("market_p_close", np.nan), errors="coerce").to_numpy(float)
        ok_mkt = np.isfinite(mkt_close) & (mkt_close > 0) & (mkt_close < 1)
        gid = te["gid"].astype(str).to_numpy(); dt = te["date_et"].astype(str).to_numpy()
        n_days = int(te["date_et"].nunique()); n_games = int(te["gid"].nunique())
        row = dict(sport=sport, stat=stat, fold=fold["name"], n_test=int(len(te)), n_games=n_games,
                   n_days=n_days, market_close_cov=float(ok_mkt.mean()),
                   brier_CMP_GLM=float(np.mean((p - y) ** 2)),
                   brier_Gauss_GLM=float(np.mean((pg - y) ** 2)),
                   brier_Gauss_base=float(np.mean((pg_base - y) ** 2)),
                   brier_market_close=(float(np.mean((mkt_close[ok_mkt] - y[ok_mkt]) ** 2)) if ok_mkt.any() else None),
                   logloss_CMP_GLM=float(np.mean(loss_vals(p, y, "logloss"))),
                   logloss_Gauss_GLM=float(np.mean(loss_vals(pg, y, "logloss"))),
                   logloss_market_close=(float(np.mean(loss_vals(mkt_close[ok_mkt], y[ok_mkt], "logloss"))) if ok_mkt.any() else None),
                   mean_p_model=float(np.mean(p)), hit_rate=float(np.mean(y)))
        out_rows.append(row)
        # score tests: model vs Gaussian and model vs real-vig market close
        for baseline, p0, mask in [("B1_cont_GLM", pg, np.ones(len(te), bool)),
                                   ("B1_market_close", mkt_close, ok_mkt)]:
            if mask.sum() < fbq.MIN_CELL_N: continue
            for metric in ["brier", "logloss"]:
                delta = loss_vals(p[mask], y[mask], metric) - loss_vals(p0[mask], y[mask], metric)
                for cl, clv in [("gid", gid[mask]), ("date", dt[mask])]:
                    bd = boot_delta(delta, clv)
                    add_test("score_hist", f"hist_score_{'gauss' if baseline=='B1_cont_GLM' else 'market'}",
                             f"HIST|{sport}|{stat}|{fold['name']}|CMP_GLM|{metric}|{baseline}|{cl}",
                             bd["p_two"], n=int(mask.sum()), n_days=int(len(set(dt[mask]))),
                             n_games=int(len(set(gid[mask]))), point=bd["point"], ci=bd["ci"], cluster=cl,
                             extra=dict(sport=sport, stat=stat, fold=fold["name"], metric=metric,
                                        baseline=baseline, delta=bd["point"], p_improve=bd.get("p_time_improve")),
                             sport=sport, stat=stat, fold=fold["name"], metric=metric,
                             baseline=baseline, delta=bd["point"])
        log(f"  hist {sport} {stat} {fold['name']}: n={len(te):,} mktcov={ok_mkt.mean():.1%} "
            f"dBrier_gauss={row['brier_CMP_GLM']-row['brier_Gauss_GLM']:+.5f}")
    log(f"hist OOS done {sport} {stat}")
    return fit_final, out_rows

nba_panels, nba_panel_sums = fbq.build_nba_hist(mkt)
for key, panel in nba_panels.items():
    sport, stat = key
    fit_final, rows = eval_hist_key(panel, sport, stat)
    final_fits[key] = fit_final
    hist_summaries.extend(rows)
del nba_panels
nhl_panels, nhl_panel_sums = fbq.build_nhl_hist(mkt, nhl_box)
for key, panel in nhl_panels.items():
    sport, stat = key
    fit_final, rows = eval_hist_key(panel, sport, stat)
    final_fits[key] = fit_final
    hist_summaries.extend(rows)
del nhl_panels
hist_panel_summaries = nba_panel_sums + nhl_panel_sums

# ===========================================================================
# F3 predictions on target low-count legs
# ===========================================================================
log("building F3 feature panels + predictions ...")
nba_f3, nba_f3_sums = fbq.build_f3_nba(nba_box, f3["legs"])
ds_nhl, pid_to_key = fbq._load_nhl_ds_and_keys(nhl_box)
nhl_f3, nhl_f3_sums = fbq.build_f3_nhl(nhl_box, f3["legs"], ds_nhl, pid_to_key)
f3_all = {}
for sport, blocks in [("NBA", nba_f3), ("NHL", nhl_f3)]:
    for stat, z in blocks.items():
        if z is None or not len(z): continue
        z = z.reset_index(drop=True)
        preds = fbq.predict_df(final_fits[(sport, stat)], z, stat, sport)
        for k, v in preds.items(): z[k] = v
        f3_all[(sport, stat)] = z
def _f3_summary_extras(sums, f3_all):
    for s in sums:
        z = f3_all.get((s["sport"], s["stat"]))
        if z is None or not len(z): continue
        s["mean_mu_base"] = float(np.mean(z["mu_base"]))
        s["mean_mu_glm"] = float(np.mean(z["mu_glm"]))
        s["mean_p_CMP_GLM"] = float(z["p_CMP_GLM"].mean())
        s["mean_pmf_CMP_GLM"] = float(z["pmf_CMP_GLM"].mean())
        s["mean_pmf_Gauss_GLM"] = float(z["pmf_Gauss_GLM"].mean())
        s["hit_rate"] = float(z["y_yes"].mean())
        s["brier_mid"] = float(np.mean((np.clip(z["mid_yes"].to_numpy(float), 1e-6, 1-1e-6) - z["y_yes"].to_numpy(float))**2))
        s["brier_CMP_GLM"] = float(np.mean((z["p_CMP_GLM"].to_numpy(float) - z["y_yes"].to_numpy(float))**2))
        s["brier_Gauss_GLM"] = float(np.mean((z["p_Gauss_GLM"].to_numpy(float) - z["y_yes"].to_numpy(float))**2))
        s["brier_Gauss_base"] = float(np.mean((z["p_Gauss"].to_numpy(float) - z["y_yes"].to_numpy(float))**2))
    return sums
f3_summaries = _f3_summary_extras(nba_f3_sums + nhl_f3_sums, f3_all)

L3 = pd.concat([z for z in f3_all.values() if z is not None and len(z)], ignore_index=True)
L3["sport"] = L3["sport"].astype(str); L3["stat"] = L3["stat"].astype(str)
L3["slate_date"] = L3["sd"].astype(str)
L3["pkey"] = np.where(L3["sport"].eq("NBA"), L3["player"].map(fbq.norm_name), L3["player"].map(fbq.name_key))
L3["gid"] = L3["gid"].astype(str); L3["ticker"] = L3["ticker"].astype(str)
T_DATES = sorted(L3["slate_date"].unique().tolist())
log(f"F3 target panel legs={len(L3):,} dates={len(T_DATES)} {T_DATES[0]}..{T_DATES[-1]} "
    f"by_series={L3.groupby('series').size().to_dict()}")

# F3 calibration tests: exact point-mass/CMP_GLM vs continuous Gaussian-GLM and real Kalshi mid
f3_calib = []
for (sport, stat), z in f3_all.items():
    y = z["y_yes"].to_numpy(float)
    p = z["p_CMP_GLM"].to_numpy(float)
    pg = z["p_Gauss_GLM"].to_numpy(float)
    pmf = z["pmf_CMP_GLM"].to_numpy(float)
    pmf_g = z["pmf_Gauss_GLM"].to_numpy(float)
    mid = pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float)
    ok_mid = np.isfinite(mid) & (mid > 0) & (mid < 1)
    gid = z["gid"].astype(str).to_numpy(); dt = z["sd"].astype(str).to_numpy()
    row = dict(sport=sport, stat=stat, n=int(len(z)), n_days=int(z["sd"].nunique()), n_games=int(z["gid"].nunique()),
               brier_CMP_GLM=float(np.mean((p - y)**2)), brier_Gauss_GLM=float(np.mean((pg - y)**2)),
               logloss_CMP_GLM=float(np.mean(loss_vals(p, y, "logloss"))),
               logloss_Gauss_GLM=float(np.mean(loss_vals(pg, y, "logloss"))),
               brier_mid=float(np.mean((mid[ok_mid] - y[ok_mid])**2)) if ok_mid.any() else None,
               logloss_mid=float(np.mean(loss_vals(mid[ok_mid], y[ok_mid], "logloss"))) if ok_mid.any() else None,
               hit_rate=float(np.mean(y)), mean_pmf_CMP_GLM=float(np.mean(pmf)),
               mean_pmf_Gauss_GLM=float(np.mean(pmf_g)))
    f3_calib.append(row)
    for baseline, p0, mask in [("B1_cont_GLM", pg, np.ones(len(z), bool)),
                               ("B1_mid", mid, ok_mid)]:
        if mask.sum() < fbq.MIN_CELL_N: continue
        for metric in ["brier", "logloss"]:
            delta = loss_vals(p[mask], y[mask], metric) - loss_vals(p0[mask], y[mask], metric)
            for cl, clv in [("gid", gid[mask]), ("date", dt[mask])]:
                bd = boot_delta(delta, clv)
                add_test("score_f3", f"f3_score_{'gauss' if baseline=='B1_cont_GLM' else 'mid'}",
                         f"F3|{sport}|{stat}|CMP_GLM|{metric}|{baseline}|{cl}",
                         bd["p_two"], n=int(mask.sum()), n_days=int(len(set(dt[mask]))),
                         n_games=int(len(set(gid[mask]))), point=bd["point"], ci=bd["ci"], cluster=cl,
                         extra=dict(sport=sport, stat=stat, metric=metric, baseline=baseline,
                                    delta=bd["point"], p_improve=bd.get("p_time_improve")),
                         sport=sport, stat=stat, metric=metric, baseline=baseline, delta=bd["point"])
log(f"F3 calibration done: {[(r['sport'],r['stat'],round(r['brier_CMP_GLM'],4),round(r['brier_Gauss_GLM'],4)) for r in f3_calib]}")

# ===========================================================================
# Build candidate rung-side table (YES and NO side for every target leg)
# ===========================================================================
mid_y = (L3["yb"].to_numpy(float) + L3["ya"].to_numpy(float)) / 2.0
mid_n = (L3["nb"].to_numpy(float) + L3["na"].to_numpy(float)) / 2.0
den = np.clip(mid_y + mid_n, 1e-9, None)
p_fair_yes = np.clip(mid_y / den, 0.005, 0.995)
base_cols = ["ticker", "gid", "slate_date", "sport", "stat", "series", "N", "player", "pkey", "result"]
def side_frame(side, ask_col, bid_col):
    out = L3[base_cols].copy()
    out["side"] = side
    out["ask"] = L3[ask_col].to_numpy(float)
    out["bid"] = L3[bid_col].to_numpy(float)
    if side == "yes":
        out["won"] = (L3["result"].to_numpy() == "yes").astype(float)
        out["p_model"] = L3["p_CMP_GLM"].to_numpy(float)
        out["p_gauss"] = L3["p_Gauss_GLM"].to_numpy(float)
        out["p_gauss_base"] = L3["p_Gauss"].to_numpy(float)
        out["p_emp"] = L3["p_EmpPB"].to_numpy(float)
        out["p_fair"] = p_fair_yes
    else:
        out["won"] = (L3["result"].to_numpy() == "no").astype(float)
        out["p_model"] = 1.0 - L3["p_CMP_GLM"].to_numpy(float)
        out["p_gauss"] = 1.0 - L3["p_Gauss_GLM"].to_numpy(float)
        out["p_gauss_base"] = 1.0 - L3["p_Gauss"].to_numpy(float)
        out["p_emp"] = 1.0 - L3["p_EmpPB"].to_numpy(float)
        out["p_fair"] = 1.0 - p_fair_yes
    out["pmf_CMP_GLM"] = L3["pmf_CMP_GLM"].to_numpy(float)
    out["pmf_Gauss_GLM"] = L3["pmf_Gauss_GLM"].to_numpy(float)
    out["vig_ask"] = np.clip(L3["ya"].to_numpy(float) + L3["na"].to_numpy(float) - 1.0, -1, 1)
    return out
cand = pd.concat([side_frame("yes", "ya", "yb"), side_frame("no", "na", "nb")], ignore_index=True)
cand["spread"] = cand["ask"] - cand["bid"]
cand = cand[(cand["ask"] > 0) & (cand["ask"] < 1) & (cand["spread"] >= -1e-9)].copy()
cand["fee"] = fbq.kalshi_fee(cand["ask"].to_numpy(float), fbq.TAKER)
cand["fee_cents"] = np.rint(cand["fee"].to_numpy(float) * 100).astype(int)
cand["fee_pct_ask"] = cand["fee"].to_numpy(float) / cand["ask"].to_numpy(float)
cand["cost"] = cand["ask"] + cand["fee"]
cand["profit"] = cand["won"] - cand["cost"]
cand["edge_model"] = cand["p_model"] - cand["cost"]
cand["edge_gauss"] = cand["p_gauss"] - cand["cost"]
cand["edge_gauss_base"] = cand["p_gauss_base"] - cand["cost"]
cand["edge_fair"] = cand["p_fair"] - cand["cost"]
cand["edge_p_emp"] = cand["p_emp"] - cand["cost"]
def assign_band(a):
    if a < 0.70: return "<0.70"
    if a < 0.82: return "0.70-0.82"
    if a <= 0.90: return "0.82-0.90"
    return ">0.90"
cand["ask_band"] = cand["ask"].map(assign_band)
cand["exact_cliff_band"] = np.where((cand["ask"] >= 0.83) & (cand["ask"] <= 0.90), "0.83-0.90_1c",
                           np.where((cand["ask"] >= 0.80) & (cand["ask"] < 0.83), "0.80-0.82_2c", "other"))
cand["qual_pmf15"] = cand["pmf_CMP_GLM"].to_numpy(float) >= 0.15
cand["qual_primary"] = cand["qual_pmf15"] & (cand["ask"] >= 0.35) & (cand["ask"] <= 0.90)
cand["qual_edge_pp"] = cand["edge_model"] >= 0.01
log(f"candidate sides={len(cand):,} qual_pmf15={int(cand['qual_pmf15'].sum()):,} "
    f"qual_primary={int(cand['qual_primary'].sum()):,} qual_edge_pp={int((cand['qual_primary'] & cand['qual_edge_pp']).sum()):,}")

# ===========================================================================
# S1: Band EV decomposition
# ===========================================================================
BANDS = [("<0.70", 0.0, 0.70, False), ("0.70-0.82", 0.70, 0.82, False),
         ("0.82-0.90", 0.82, 0.90, True), (">0.90", 0.90, 1.01, False)]
def band_mask(df, lo, hi, hi_incl):
    a = df["ask"].to_numpy(float)
    return (a >= lo) & ((a <= hi + 1e-12) if hi_incl else (a < hi - 1e-12))

universes = {
    "all_sides": cand,
    "yes_sides": cand[cand["side"] == "yes"],
    "cmp_highpm15": cand[cand["qual_pmf15"]],
    "cmp_primary": cand[cand["qual_primary"]],
}
band_rows = []
for uname, udf in universes.items():
    for bname, lo, hi, hi_incl in BANDS:
        g = udf[band_mask(udf, lo, hi, hi_incl)]
        if len(g) == 0:
            band_rows.append(dict(universe=uname, band=bname, n=0)); continue
        broi_g = boot_roi(g["profit"], g["cost"], g["gid"])
        broi_d = boot_roi(g["profit"], g["cost"], g["slate_date"])
        row = dict(universe=uname, band=bname, n=int(len(g)), n_days=int(g["slate_date"].nunique()),
                   n_games=int(g["gid"].nunique()), mean_ask=float(g["ask"].mean()),
                   mean_fee=float(g["fee"].mean()), mean_fee_cents=float(g["fee"].mean()*100),
                   fee_pct_ask=float(g["fee_pct_ask"].mean()), hit_rate=float(g["won"].mean()),
                   breakeven_hit=float(g["cost"].mean()), excess_hit_minus_breakeven=float(g["won"].mean()-g["cost"].mean()),
                   mean_vig_ask=float(g["vig_ask"].mean()), mean_edge_model=float(g["edge_model"].mean()),
                   roi=broi_g["roi"], roi_ci_gid=broi_g["ci"], roi_ci_date=broi_d["ci"],
                   roi_p_pos_gid=broi_g["p_pos"], roi_p_pos_date=broi_d["p_pos"],
                   n_2c=int((g["fee_cents"] >= 2).sum()), n_1c=int((g["fee_cents"] <= 1).sum()),
                   too_short=bool(g["slate_date"].nunique() < 14))
        band_rows.append(row)
        add_test("roi_band", "f3_band", f"F3_BAND|{uname}|{bname}|gid", broi_g["p_pos"],
                 n=len(g), n_days=int(g["slate_date"].nunique()), n_games=int(g["gid"].nunique()),
                 point=broi_g["roi"], ci=broi_g["ci"], cluster="gid",
                 extra=dict(universe=uname, band=bname), roi=broi_g["roi"])
        add_test("roi_band", "f3_band", f"F3_BAND|{uname}|{bname}|date", broi_d["p_pos"],
                 n=len(g), n_days=int(g["slate_date"].nunique()), n_games=int(g["gid"].nunique()),
                 point=broi_d["roi"], ci=broi_d["ci"], cluster="date",
                 extra=dict(universe=uname, band=bname), roi=broi_d["roi"])
    # exact cliff bands
    for label, mask in [("exact_83_90_1c", (udf["ask"] >= 0.83) & (udf["ask"] <= 0.90)),
                        ("exact_80_82_2c", (udf["ask"] >= 0.80) & (udf["ask"] < 0.83))]:
        g = udf[mask]
        if len(g) == 0: continue
        broi_g = boot_roi(g["profit"], g["cost"], g["gid"])
        broi_d = boot_roi(g["profit"], g["cost"], g["slate_date"])
        band_rows.append(dict(universe=uname, band=label, n=int(len(g)), n_days=int(g["slate_date"].nunique()),
                              n_games=int(g["gid"].nunique()), mean_ask=float(g["ask"].mean()),
                              mean_fee=float(g["fee"].mean()), mean_fee_cents=float(g["fee"].mean()*100),
                              fee_pct_ask=float(g["fee_pct_ask"].mean()), hit_rate=float(g["won"].mean()),
                              breakeven_hit=float(g["cost"].mean()), excess_hit_minus_breakeven=float(g["won"].mean()-g["cost"].mean()),
                              roi=broi_g["roi"], roi_ci_gid=broi_g["ci"], roi_ci_date=broi_d["ci"],
                              roi_p_pos_gid=broi_g["p_pos"], roi_p_pos_date=broi_d["p_pos"],
                              n_2c=int((g["fee_cents"] >= 2).sum()), n_1c=int((g["fee_cents"] <= 1).sum()),
                              too_short=bool(g["slate_date"].nunique() < 14)))
    # cliff contrast 0.82-0.90 vs 0.70-0.82 (same-cluster date bootstrap diff)
    ga = udf[band_mask(udf, 0.82, 0.90, True)].copy()
    gb = udf[band_mask(udf, 0.70, 0.82, False)].copy()
    if len(ga) >= 5 and len(gb) >= 5:
        gb_roi = boot_roi(gb["profit"], gb["cost"], gb["slate_date"])
        d = boot_cluster_roi_diff(ga, gb, "profit", "cost", "slate_date")
        delta_ctrl = ((gb_roi["ci"][1] - gb_roi["ci"][0]) / 2.0) if gb_roi["ci"][0] is not None else None
        xres = bool(d["point"] is not None and delta_ctrl is not None and d["point"] > 2 * delta_ctrl)
        add_test("pair_band", "f3_cliff_contrast", f"F3_CLIFF_CONTRAST|{uname}|0.82_0.90_vs_0.70_0.82|date",
                 d["p_two"], n=len(ga) + len(gb), n_days=int(udf["slate_date"].nunique()),
                 n_games=int(udf["gid"].nunique()), point=d["point"], ci=d["ci"], cluster="date",
                 extra=dict(universe=uname, diff_roi=d["point"], delta_control=delta_ctrl,
                            xres033_pass=xres), xres033_pass=xres, delta_control=delta_ctrl,
                 diff_roi=d["point"])
log(f"band decomposition done rows={len(band_rows)}")

# ===========================================================================
# S2: Rung selection policies
# ===========================================================================
GROUP_COLS = ["slate_date", "gid", "sport", "stat", "pkey"]
spool = cand[cand["qual_primary"]].copy()
def pick_best(df, score_col, ascending=False, extra_filter=None):
    g = df if extra_filter is None else df[extra_filter]
    if len(g) == 0: return g.head(0).copy()
    g = g.sort_values(GROUP_COLS + [score_col] + ["ticker", "side"],
                      ascending=[True]*len(GROUP_COLS) + [ascending, True, True], kind="mergesort")
    return g.drop_duplicates(GROUP_COLS, keep="first").copy()

policies = {}
policies["HIGH_EDGE"] = pick_best(spool, "edge_model", ascending=False)
policies["HIGH_EDGE_POS"] = pick_best(spool, "edge_model", ascending=False,
                                      extra_filter=spool["edge_model"] > 0)
policies["HIGH_EDGE_QUAL"] = pick_best(spool, "edge_model", ascending=False,
                                       extra_filter=spool["edge_model"] >= 0.01)
policies["LOW_FEE_DRAG"] = pick_best(spool, "fee_pct_ask", ascending=True,
                                     extra_filter=spool["edge_model"] > 0)
policies["LOW_FEE_DRAG_ANY"] = pick_best(spool, "fee_pct_ask", ascending=True)
policies["GAUSS_HIGH_EDGE"] = pick_best(spool, "edge_gauss", ascending=False)
wide_pool = cand[(cand["ask"] >= 0.35) & (cand["ask"] <= 0.90)]
policies["GAUSS_HIGH_EDGE_ALL"] = pick_best(wide_pool, "edge_gauss", ascending=False)
policies["FLAT_ALL"] = spool.copy()
policies["FLAT_ALL_YES"] = spool[spool["side"] == "yes"].copy()

pol_rows = []
pol_roi_boot = {}
for pname, g in policies.items():
    if len(g) == 0:
        pol_rows.append(dict(policy=pname, n=0)); continue
    bg = boot_roi(g["profit"], g["cost"], g["gid"])
    bd = boot_roi(g["profit"], g["cost"], g["slate_date"])
    pol_roi_boot[pname] = bd
    row = dict(policy=pname, n=int(len(g)), n_days=int(g["slate_date"].nunique()),
               n_games=int(g["gid"].nunique()), mean_ask=float(g["ask"].mean()),
               mean_fee=float(g["fee"].mean()), fee_pct_ask=float(g["fee_pct_ask"].mean()),
               hit_rate=float(g["won"].mean()), roi=bg["roi"], roi_ci_gid=bg["ci"],
               roi_ci_date=bd["ci"], p_pos_gid=bg["p_pos"], p_pos_date=bd["p_pos"],
               mean_edge_model=float(g["edge_model"].mean()), yes_share=float((g["side"]=="yes").mean()),
               too_short=bool(g["slate_date"].nunique() < 14),
               n_2c=int((g["fee_cents"] >= 2).sum()), n_1c=int((g["fee_cents"] <= 1).sum()))
    pol_rows.append(row)
    add_test("roi_policy", "f3_rung_policy", f"F3_RUNG|{pname}|gid", bg["p_pos"],
             n=len(g), n_days=int(g["slate_date"].nunique()), n_games=int(g["gid"].nunique()),
             point=bg["roi"], ci=bg["ci"], cluster="gid", extra=dict(policy=pname), roi=bg["roi"])
    add_test("roi_policy", "f3_rung_policy", f"F3_RUNG|{pname}|date", bd["p_pos"],
             n=len(g), n_days=int(g["slate_date"].nunique()), n_games=int(g["gid"].nunique()),
             point=bd["roi"], ci=bd["ci"], cluster="date", extra=dict(policy=pname), roi=bd["roi"])
log(f"rung policies: {[(r['policy'], r.get('n'), round(r.get('roi') or 0, 4)) for r in pol_rows]}")

# paired same-cluster policy differences vs GAUSS_HIGH_EDGE (primary) and FLAT_ALL (secondary)
pol_pair = {}
for pname in ["HIGH_EDGE", "HIGH_EDGE_POS", "HIGH_EDGE_QUAL", "LOW_FEE_DRAG", "FLAT_ALL"]:
    if pname not in policies or len(policies[pname]) == 0 or len(policies["GAUSS_HIGH_EDGE"]) == 0:
        continue
    ctrl = policies["GAUSS_HIGH_EDGE"]
    ctrl_boot = pol_roi_boot["GAUSS_HIGH_EDGE"]
    delta_ctrl = ((ctrl_boot["ci"][1] - ctrl_boot["ci"][0]) / 2.0) if ctrl_boot["ci"][0] is not None else None
    d = boot_cluster_roi_diff(policies[pname], ctrl, "profit", "cost", "slate_date")
    xres = bool(d["point"] is not None and delta_ctrl is not None and d["point"] > 2 * delta_ctrl)
    add_test("pair_policy", "f3_rung_pair", f"F3_RUNG_PAIR|{pname}_vs_GAUSS_HIGH_EDGE|date",
             d["p_two"], n=len(policies[pname]) + len(ctrl), n_days=int(cand["slate_date"].nunique()),
             n_games=int(cand["gid"].nunique()), point=d["point"], ci=d["ci"], cluster="date",
             extra=dict(variant=pname, control="GAUSS_HIGH_EDGE", diff_roi=d["point"],
                        delta_control=delta_ctrl, xres033_pass=xres),
             xres033_pass=xres, delta_control=delta_ctrl, diff_roi=d["point"])
    pol_pair[f"{pname}_vs_GAUSS_HIGH_EDGE"] = dict(diff_roi=d["point"], ci_date=d["ci"], p_two=d["p_two"],
                                                    delta_control=delta_ctrl, xres033_pass=xres)
    if pname != "FLAT_ALL":
        ctrl2 = policies["FLAT_ALL"]
        ctrl2_boot = pol_roi_boot["FLAT_ALL"]
        delta2 = ((ctrl2_boot["ci"][1] - ctrl2_boot["ci"][0]) / 2.0) if ctrl2_boot["ci"][0] is not None else None
        d2 = boot_cluster_roi_diff(policies[pname], ctrl2, "profit", "cost", "slate_date")
        xres2 = bool(d2["point"] is not None and delta2 is not None and d2["point"] > 2 * delta2)
        add_test("pair_policy", "f3_rung_pair", f"F3_RUNG_PAIR|{pname}_vs_FLAT_ALL|date",
                 d2["p_two"], n=len(policies[pname]) + len(ctrl2), n_days=int(cand["slate_date"].nunique()),
                 n_games=int(cand["gid"].nunique()), point=d2["point"], ci=d2["ci"], cluster="date",
                 extra=dict(variant=pname, control="FLAT_ALL", diff_roi=d2["point"],
                            delta_control=delta2, xres033_pass=xres2),
                 xres033_pass=xres2, delta_control=delta2, diff_roi=d2["point"])
        pol_pair[f"{pname}_vs_FLAT_ALL"] = dict(diff_roi=d2["point"], ci_date=d2["ci"], p_two=d2["p_two"],
                                                delta_control=delta2, xres033_pass=xres2)

# ===========================================================================
# S3: Ticket architectures (T0 singles, T1 H29 RFQ combos K=2..4, T2 rollover K=2..3)
# ===========================================================================
def _single_stages(row):
    return [dict(cost=float(row["cost"]), hit=bool(row["won"] > 0.5))]

def apply_ticket_cash(stages, cash0=STAKE):
    cash = float(cash0); unspent = 0.0
    for st in stages:
        if cash <= 0: break
        cpc = float(st["cost"])
        contracts = int(math.floor(cash / cpc + 1e-12)) if cpc > 0 else 0
        if contracts <= 0:
            unspent += cash; cash = 0.0; break
        deployed = contracts * cpc; unspent += (cash - deployed)
        if st["hit"]:
            cash = float(contracts)
        else:
            cash = 0.0; break
    ret = unspent + cash
    return ret, ret - float(cash0)

# T0 singles: qualifying pool Q = one best-edge rung per player-game-stat with edge>=0.01
Q = policies["HIGH_EDGE_QUAL"].copy()
if len(Q) < 20:
    log(f"WARNING qualifying pool Q small ({len(Q)}); using edge>0 pool for tickets")
    Q = policies["HIGH_EDGE_POS"].copy()
Q = Q.sort_values(["slate_date", "gid", "stat", "pkey", "ticker"]).reset_index(drop=True)
log(f"ticket qualifying pool Q={len(Q):,} dates={Q['slate_date'].nunique()} games={Q['gid'].nunique()} "
    f"yes_share={(Q['side']=='yes').mean():.2f} fee_cents_mean={Q['fee_cents'].mean():.2f}")

def make_single_arch(df):
    rows = []
    for r in df.itertuples():
        cost = float(r.cost); won = bool(r.won > 0.5)
        ret, prof = apply_ticket_cash([dict(cost=cost, hit=won)], STAKE)
        rows.append(dict(start_date=str(r.slate_date), end_date=str(r.slate_date), span_slots=1, K=1,
                         ticker=str(r.ticker), gid=str(r.gid), side=str(r.side), ask=float(r.ask),
                         fee=float(r.fee), price=float(r.ask), prod_ask=float(r.ask),
                         all_win=won, profit=float(r.profit), cost=cost,
                         stake=STAKE, ticket_profit=float(prof), ticket_ret=float(ret),
                         stages=[dict(cost=cost, hit=won)]))
    return pd.DataFrame(rows)

T0_ALL = make_single_arch(Q)
# T0 TOP1 per date (for compounding / representative single ticket)
top_idx = Q.sort_values(["slate_date", "edge_model", "ticker", "side"],
                        ascending=[True, False, True, True], kind="mergesort").groupby("slate_date").head(1).index
T0_TOP1 = make_single_arch(Q.loc[top_idx].reset_index(drop=True))
log(f"T0 singles ALL n={len(T0_ALL)} TOP1 n={len(T0_TOP1)}")

# T1 combos generation (legs selected independent of cut; evaluate all cut scenarios on same legs)
def gen_combos(Qdf, K, n_tickets, seed):
    rng = np.random.default_rng(seed)
    by_date = {d: g.reset_index(drop=True) for d, g in Qdf.groupby("slate_date")}
    eligible = [d for d, g in by_date.items() if g["gid"].nunique() >= K]
    if not eligible: return []
    out = []; di = 0; attempts = 0
    while len(out) < n_tickets and attempts < n_tickets * 40:
        d = eligible[di % len(eligible)]; di += 1; attempts += 1
        g = by_date[d]
        idx = rng.permutation(len(g))
        chosen = []; used_gid = set(); used_tk = set()
        for pos in idx:
            row = g.iloc[pos]
            gid = str(row["gid"]); tk = str(row["ticker"])
            if gid in used_gid or tk in used_tk: continue
            chosen.append(pos); used_gid.add(gid); used_tk.add(tk)
            if len(chosen) >= K: break
        if len(chosen) < K: continue
        out.append(g.iloc[chosen].reset_index(drop=True))
    return out

def eval_combo_tickets(combo_legs, K, label):
    rows_by_cut = {c: [] for c in CUT_SCENARIOS}
    for legs in combo_legs:
        prod_ask = float(np.prod(legs["ask"].to_numpy(float)))
        won = bool(np.all(legs["won"].to_numpy(float) > 0.5))
        sd = str(legs["slate_date"].iloc[0]); gids = legs["gid"].astype(str).tolist()
        for cname, cut in CUT_SCENARIOS.items():
            if cut is None: continue
            price = prod_ask * float(cut)
            if not (0 < price < 1): continue
            fee = float(fbq.kalshi_fee([price], fbq.TAKER)[0])
            cpc = price + fee
            ret, prof = apply_ticket_cash([dict(cost=cpc, hit=won)], STAKE)
            rows_by_cut[cname].append(dict(start_date=sd, end_date=sd, span_slots=1, K=K,
                                           prod_ask=prod_ask, price=price, fee=fee, cut=float(cut),
                                           tickers="|".join(legs["ticker"].astype(str)),
                                           gids="|".join(gids), all_win=won,
                                           profit=won - price - fee, cost=price + fee,
                                           ticket_profit=prof, ticket_ret=ret, stake=STAKE,
                                           stages=[dict(cost=cpc, hit=won)]))
    return {c: pd.DataFrame(r) for c, r in rows_by_cut.items() if len(r)}

combo_arch = {}
for K in [2, 3, 4]:
    combo_legs = gen_combos(Q, K, n_tickets=2000, seed=SEED + 300 + K)
    combo_arch[K] = eval_combo_tickets(combo_legs, K, f"T1_K{K}")
    log(f"T1 combo K={K} sampled_legs={len(combo_legs)} primary_n={len(combo_arch[K].get('median_sub25', []))}")

# T2 rollovers: settlement-gated cross-day chains of K legs on K consecutive available Q dates
Q_DATES = sorted(Q["slate_date"].unique().tolist())
def gen_rollovers(Qdf, K, n_tickets, seed):
    rng = np.random.default_rng(seed)
    by_date = {d: g.reset_index(drop=True) for d, g in Qdf.groupby("slate_date")}
    dates = sorted(by_date)
    starts = [i for i in range(len(dates) - K + 1)]
    if not starts: return []
    out = []; si = 0
    while len(out) < n_tickets:
        st = starts[si % len(starts)]; si += 1
        if si > n_tickets * len(starts) + 10: break
        legs = []
        for j in range(K):
            d = dates[st + j]; g = by_date[d]
            pos = int(rng.integers(0, len(g)))
            legs.append(g.iloc[pos])
        # distinct gid across stages (cross-day usually automatic)
        if len(set(str(x["gid"]) for x in legs)) < K:
            continue
        nxt = pd.DataFrame([x.to_dict() for x in legs])
        out.append(nxt)
    return out

def eval_roll_tickets(chain_legs, K):
    rows = []
    date_pos = {d: i for i, d in enumerate(T_DATES)}
    for legs in chain_legs:
        stages = [dict(cost=float(r["cost"]), hit=bool(r["won"] > 0.5)) for _, r in legs.iterrows()]
        ret, prof = apply_ticket_cash(stages, STAKE)
        dates = legs["slate_date"].astype(str).tolist()
        start_date = dates[0]; end_date = dates[-1]
        span = int(date_pos.get(end_date, date_pos.get(start_date, 0)) - date_pos.get(start_date, 0) + 1)
        asks = legs["ask"].to_numpy(float); fees = legs["fee"].to_numpy(float)
        rows.append(dict(start_date=start_date, end_date=end_date, span_slots=max(1, span), K=K,
                         tickers="|".join(legs["ticker"].astype(str)),
                         gids="|".join(legs["gid"].astype(str)),
                         stage_dates="|".join(dates),
                         asks="|".join(f"{x:.4f}" for x in asks),
                         fees="|".join(f"{x:.4f}" for x in fees),
                         prod_ask=float(np.prod(asks)), mean_ask=float(np.mean(asks)),
                         total_fee=float(np.sum(fees)),
                         all_win=bool(all(st["hit"] for st in stages)),
                         profit=float(prof), cost=STAKE, ticket_profit=float(prof),
                         ticket_ret=float(ret), stake=STAKE, stages=stages))
    return pd.DataFrame(rows)

roll_arch = {}
for K in [2, 3]:
    chains = gen_rollovers(Q, K, n_tickets=1500, seed=SEED + 500 + K)
    roll_arch[K] = eval_roll_tickets(chains, K)
    log(f"T2 rollover K={K} n={len(roll_arch[K])}")

# Ticket ROI summaries & tests
ticket_rows = []
def summarize_ticket_df(arch, scen, df, kind, cluster="date", register=True):
    if len(df) == 0:
        ticket_rows.append(dict(arch=arch, scenario=scen, n=0)); return
    # ticket profit cost basis: profit/ticket_profit over STAKE (documented)
    profit = df["ticket_profit"].to_numpy(float); cost = np.full(len(df), STAKE)
    b = boot_roi(profit, cost, df["start_date"])
    n_days = int(df["start_date"].nunique()); n_games = int(df["gid"].nunique()) if "gid" in df.columns else None
    if n_games is None and "gids" in df.columns:
        gs = set()
        for x in df["gids"]:
            gs.update(str(x).split("|"))
        n_games = len(gs)
    row = dict(arch=arch, scenario=scen, kind=kind, n=int(len(df)), n_days=n_days, n_games=n_games,
               mean_ticket_profit=float(np.mean(profit)), roi=float(profit.sum()/(STAKE*len(df))),
               roi_ci_date=b["ci"], p_pos_date=b["p_pos"], win_rate=float(df["all_win"].mean()),
               mean_price=(float(df["price"].mean()) if "price" in df.columns else None),
               mean_prod_ask=float(df["prod_ask"].mean()),
               mean_fee=(float(df["fee"].mean()) if "fee" in df.columns else (float(df["total_fee"].mean()) if "total_fee" in df.columns else None)),
               mean_span_slots=(float(df["span_slots"].mean()) if "span_slots" in df.columns else None),
               too_short=bool(n_days < 14))
    if "cut" in df.columns:
        row["cut"] = float(df["cut"].iloc[0])
    ticket_rows.append(row)
    if register:
        add_test("roi_ticket", f"f3_ticket_{kind}", f"F3_TICKET|{arch}|{scen}|date", b["p_pos"],
                 n=len(df), n_days=n_days, n_games=n_games, point=row["roi"], ci=b["ci"], cluster=cluster,
                 extra=dict(arch=arch, scenario=scen), roi=row["roi"])
    return row

# T0 singles: cost basis and ticket $10 basis
for arch, df in [("T0_SINGLES_ALL", T0_ALL), ("T0_SINGLES_TOP1", T0_TOP1)]:
    if len(df) == 0: continue
    b_cost = boot_roi(df["profit"], df["cost"], df["start_date"])
    b_tick = boot_roi(df["ticket_profit"], np.full(len(df), STAKE), df["start_date"])
    bg = boot_roi(df["profit"], df["cost"], df["gid"])
    row = dict(arch=arch, scenario="cost_basis", kind="singles", n=int(len(df)),
               n_days=int(df["start_date"].nunique()), n_games=int(df["gid"].nunique()),
               mean_ask=float(df["ask"].mean()), mean_fee=float(df["fee"].mean()),
               hit_rate=float(df["all_win"].mean()), roi=float(b_cost["roi"]), roi_ci_date=b_cost["ci"],
               roi_ci_gid=bg["ci"], p_pos_date=b_cost["p_pos"], p_pos_gid=bg["p_pos"],
               ticket_roi=float(b_tick["roi"]), ticket_roi_ci_date=b_tick["ci"],
               too_short=bool(df["start_date"].nunique() < 14))
    ticket_rows.append(row)
    add_test("roi_single", "f3_ticket_singles", f"F3_TICKET|{arch}|cost|date", b_cost["p_pos"],
             n=len(df), n_days=row["n_days"], n_games=row["n_games"],
             point=row["roi"], ci=b_cost["ci"], cluster="date", extra=dict(arch=arch), roi=row["roi"])
    add_test("roi_single", "f3_ticket_singles", f"F3_TICKET|{arch}|cost|gid", bg["p_pos"],
             n=len(df), n_days=row["n_days"], n_games=row["n_games"],
             point=float(bg["roi"]), ci=bg["ci"], cluster="gid", extra=dict(arch=arch), roi=float(bg["roi"]))
    add_test("roi_single", "f3_ticket_singles", f"F3_TICKET|{arch}|ticket10|date", b_tick["p_pos"],
             n=len(df), n_days=row["n_days"], n_games=row["n_games"],
             point=row["ticket_roi"], ci=b_tick["ci"], cluster="date", extra=dict(arch=arch), roi=row["ticket_roi"])

for K in [2, 3, 4]:
    for cname, df in combo_arch.get(K, {}).items():
        arch = f"T1_COMBO_K{K}"
        summarize_ticket_df(arch, cname, df, kind="combos", register=True)
        # primary summary row also as alg
for K in [2, 3]:
    summarize_ticket_df(f"T2_ROLLOVER_K{K}", "median_sub25", roll_arch[K], kind="rollovers", register=True)

# Ticket pair comparisons same-cluster date bootstrap and XRES-033
ticket_pair = {}
def ticket_pair_test(name, df_a, df_b, control_name):
    if len(df_a) == 0 or len(df_b) == 0: return None
    da = df_a.copy(); db = df_b.copy()
    da["_profit"] = da["ticket_profit"].to_numpy(float); da["_cost"] = STAKE
    db["_profit"] = db["ticket_profit"].to_numpy(float); db["_cost"] = STAKE
    ctrl_b = boot_roi(db["_profit"], db["_cost"], db["start_date"])
    delta_ctrl = ((ctrl_b["ci"][1] - ctrl_b["ci"][0]) / 2.0) if ctrl_b["ci"][0] is not None else None
    d = boot_cluster_roi_diff(da, db, "_profit", "_cost", "start_date")
    xres = bool(d["point"] is not None and delta_ctrl is not None and d["point"] > 2 * delta_ctrl)
    add_test("pair_ticket", "f3_ticket_pair", f"F3_TICKET_PAIR|{name}|date",
             d["p_two"], n=len(df_a) + len(df_b), n_days=int(pd.concat([da["start_date"], db["start_date"]]).nunique()),
             point=d["point"], ci=d["ci"], cluster="date",
             extra=dict(variant=name.split("_vs_")[0], control=control_name, diff_roi=d["point"],
                        delta_control=delta_ctrl, xres033_pass=xres),
             xres033_pass=xres, delta_control=delta_ctrl, diff_roi=d["point"])
    ticket_pair[name] = dict(diff_roi=d["point"], ci_date=d["ci"], p_two=d["p_two"],
                             delta_control=delta_ctrl, xres033_pass=xres, control=control_name)
    return ticket_pair[name]

# primary combo cut median_sub25 vs T0_SINGLES_ALL and rollovers vs combos/singles
for K in [2, 3, 4]:
    dfa = combo_arch[K].get("median_sub25")
    if dfa is not None and len(dfa):
        ticket_pair_test(f"T1_COMBO_K{K}_median_vs_T0_SINGLES_ALL", dfa, T0_ALL, "T0_SINGLES_ALL")
for K in [2, 3]:
    dfr = roll_arch[K]
    ticket_pair_test(f"T2_ROLLOVER_K{K}_vs_T0_SINGLES_ALL", dfr, T0_ALL, "T0_SINGLES_ALL")
    dfc = combo_arch.get(K, {}).get("median_sub25")
    if dfc is not None and len(dfc):
        ticket_pair_test(f"T2_ROLLOVER_K{K}_vs_T1_COMBO_K{K}_median", dfr, dfc, f"T1_COMBO_K{K}_median")

# ===========================================================================
# S4: Discrete $1 bankroll compounding B0 in {10,50,250}
# ===========================================================================
def pick_first_by_date(df):
    if len(df) == 0: return {}
    out = {}
    for r in df.sort_values(["start_date"]).itertuples():
        if r.start_date not in out:
            out[r.start_date] = r
    return out

def build_compound_spec(first_by_date):
    D = len(T_DATES); maxst = 4
    cost = np.full((D, maxst), 1e9); hit = np.zeros((D, maxst)); act = np.zeros((D, maxst))
    span = np.ones(D, dtype=int); present = np.zeros(D)
    for i, d in enumerate(T_DATES):
        rec = first_by_date.get(d)
        if rec is None: continue
        present[i] = 1
        st = rec.stages if hasattr(rec, "stages") else rec["stages"]
        st = list(st)
        if len(st) > maxst: st = st[:maxst]
        for j, s in enumerate(st):
            if isinstance(s, dict): cost[i, j] = float(s["cost"]); hit[i, j] = 1.0 if s["hit"] else 0.0; act[i, j] = 1.0
            else: cost[i, j] = float(s[0]); hit[i, j] = 1.0 if s[1] else 0.0; act[i, j] = 1.0
        sp = getattr(rec, "span_slots", None) if hasattr(rec, "span_slots") else (rec["span_slots"] if isinstance(rec, dict) else rec.get("span_slots", 1))
        span[i] = max(1, int(sp)) if sp is not None else 1
    return dict(cost=cost, hit=hit, act=act, span=span, present=present)

def simulate_path_zero_overlap(spec, date_idx_seq, B0):
    B = date_idx_seq.shape[0]; wealth = np.full(B, float(B0)); minw = wealth.copy()
    lock = np.zeros(B, dtype=int)
    cost = spec["cost"]; hit = spec["hit"]; act = spec["act"]; span = spec["span"]; present = spec["present"]
    for s in range(date_idx_seq.shape[1]):
        di = date_idx_seq[:, s]
        can = (lock == 0) & (present[di] > 0.5) & (wealth >= 1.0)
        rows = np.where(can)[0]
        if len(rows):
            dsel = di[rows]
            alloc = np.floor(0.10 * wealth[rows])
            alloc = np.where((alloc < 1) & (wealth[rows] >= 1), 1.0, alloc)
            alloc = np.minimum(alloc, wealth[rows])
            cash = alloc.copy(); unspent = np.zeros(len(rows)); alive = np.ones(len(rows), bool)
            for st in range(cost.shape[1]):
                cpc = cost[dsel, st]; actv = act[dsel, st] > 0.5; ht = hit[dsel, st] > 0.5
                doing = alive & actv
                contracts = np.where(doing, np.floor(cash / np.maximum(cpc, 1e-12)), 0.0)
                deployed = contracts * cpc
                unspent = unspent + np.where(doing, cash - deployed, 0.0)
                cash = np.where(doing & ht & (contracts > 0), contracts, np.where(doing, 0.0, cash))
                alive = doing & ht & (contracts > 0)
                cash = np.where((~alive) & actv & doing, 0.0, cash)
            returned = unspent + cash
            wealth[rows] = np.maximum(0.0, wealth[rows] - alloc + returned)
            minw[rows] = np.minimum(minw[rows], wealth[rows])
        # decrement locks for previously active slots, set new locks for starts
        lock = np.where(lock > 0, lock - 1, 0)
        if len(rows):
            lock[rows] = np.maximum(span[dsel] - 1, 0)
    return wealth, minw

T0_ALL_first = pick_first_by_date(T0_ALL)
T0_TOP1_first = pick_first_by_date(T0_TOP1)
comp_arch = {
    "T0_SINGLES_TOP1": build_compound_spec(T0_TOP1_first),
    "T0_SINGLES_ALL_first": build_compound_spec(T0_ALL_first),
}
for K in [2, 3, 4]:
    df = combo_arch.get(K, {}).get("median_sub25")
    if df is not None and len(df): comp_arch[f"T1_COMBO_K{K}"] = build_compound_spec(pick_first_by_date(df))
for K in [2, 3]:
    if len(roll_arch[K]): comp_arch[f"T2_ROLLOVER_K{K}"] = build_compound_spec(pick_first_by_date(roll_arch[K]))

D = len(T_DATES); block = 5; n_blocks = int(math.ceil(D / block))
rng_boot = np.random.default_rng(SEED + 77)
starts = rng_boot.integers(0, D, size=(B_BOOT, n_blocks))
boot_idx = np.concatenate([(starts[:, b:b+1] + np.arange(block)[None, :]) % D for b in range(n_blocks)], axis=1)[:, :D]
comp_boot = {}
comp_real = {}
for name, sp in comp_arch.items():
    n_present = int(sp["present"].sum())
    real_idx = np.arange(D)[None, :]
    wr, mr = simulate_path_zero_overlap(sp, real_idx, 10)
    comp_real[name] = dict(final_wealth_B0_10=float(wr[0]), final_multiple_B0_10=float(wr[0]/10),
                           min_wealth=float(mr[0]), n_dates_present=n_present, too_short=bool(n_present < 14))
    by_B0 = {}
    for B0 in [10, 50, 250]:
        wb, mb = simulate_path_zero_overlap(sp, boot_idx, B0)
        lw = np.log(np.maximum(wb, 0.01) / B0)
        by_B0[str(B0)] = dict(
            median_final_multiple=float(np.median(wb / B0)), mean_final_multiple=float(np.mean(wb / B0)),
            ci_final_multiple=[float(np.percentile(wb / B0, 2.5)), float(np.percentile(wb / B0, 97.5))],
            p_final_ge_1=float(np.mean(wb >= B0)), p_final_ge_2x=float(np.mean(wb >= 2 * B0)),
            p_ruin_final_lt1=float(np.mean(wb < 1)), p_ruin_ever=float(np.mean(mb < 1)),
            mean_log_growth_floor001=float(np.mean(lw)), median_log_growth=float(np.median(lw)),
            ci_log_growth=[float(np.percentile(lw, 2.5)), float(np.percentile(lw, 97.5))],
            expected_wealth=float(np.mean(wb)), median_wealth=float(np.median(wb)))
    comp_boot[name] = by_B0
    log(f"compound {name} present={n_present} real10={wr[0]:.2f} medmult10={by_B0['10']['median_final_multiple']:.3f} "
        f"ruin_ever10={by_B0['10']['p_ruin_ever']:.3f}")

# XRES-033 log-growth comparisons vs T0_SINGLES_TOP1 control (same bootstrap draws)
comp_xres = {}
ctrl_name = "T0_SINGLES_TOP1"
if ctrl_name in comp_boot:
    for B0 in ["10", "50", "250"]:
        ctrl = comp_boot[ctrl_name][B0]
        dctrl = (ctrl["ci_log_growth"][1] - ctrl["ci_log_growth"][0]) / 2.0
        for name, by in comp_boot.items():
            if name == ctrl_name: continue
            v = by[B0]
            diff = v["mean_log_growth_floor001"] - ctrl["mean_log_growth_floor001"]
            comp_xres[f"{name}_vs_{ctrl_name}_B0_{B0}"] = dict(
                diff_mean_log_growth=float(diff), delta_control_halfCI=float(dctrl),
                xres033_pass=bool(diff > 2 * dctrl))

# ===========================================================================
# S5: Maker adverse-selection diagnostic (shadow_sim, simulator fees)
# ===========================================================================
maker_diag = dict(rows=[])
try:
    sh_all = MFS.standardize_shadow_cache(SHADOW_SIM)
    sh_all["slate_date"] = sh_all["slate_date"].astype(str)
    n_rows_raw = int(len(sh_all))
    # Restrict to FBQ-462 target low-count series/boundaries, same universe as the F3 model panel.
    target_n = {"KXNBA3PT": {1, 2, 3}, "KXNBAAST": {2, 4}, "KXNHLPTS": {1}}
    sh = sh_all[sh_all["series"].isin(list(target_n))].copy()
    sh["_N"] = pd.to_numeric(sh["ticker"].astype(str).str.split("-").str[-1], errors="coerce")
    keep = np.array([int(n) in target_n.get(str(s), set()) if np.isfinite(n) else False
                     for s, n in zip(sh["series"], sh["_N"])])
    sh = sh[keep].copy()
    n_expel = int(sh["slate_date"].str[5:10].isin(list(NOV_EXCL_SHORT)).sum())
    sh = sh[~sh["slate_date"].str[5:10].isin(list(NOV_EXCL_SHORT))].copy()
    band_defs = [("<0.70", 0.0, 0.70, False), ("0.70-0.82", 0.70, 0.82, False),
                 ("0.82-0.90", 0.82, 0.90, True), (">0.90", 0.90, 1.01, False),
                 ("exact_83_90", 0.83, 0.90, True)]
    rows = []
    for bname, lo, hi, hi_incl in band_defs:
        a = sh["ask"].to_numpy(float)
        mask = (a >= lo) & ((a <= hi + 1e-12) if hi_incl else (a < hi - 1e-12))
        g = sh[mask]
        if len(g) == 0: continue
        for pol, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            cs = MFS.cell_stats(g, lcol, fcol, B=1000, seed=SEED + 900, include_date=True)
            if cs is None: continue
            pt = cs["point"]; ci_d = cs["ci_date"]; ci_g = cs["ci_gid"]
            row = dict(band=bname, policy=pol, n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                       n_days=int(pt["n_dates"]), n_games=int(pt["n_games"]),
                       fill_rate=pt["fill_rate"], y_all=pt["y_all"], y_fill=pt["y_fill"],
                       adv_sel_pp=(float(pt["y_fill"] - pt["y_all"]) if pt["y_fill"] is not None else None),
                       adv_ci_date=ci_d.get("adverse_vs_all"), adv_ci_gid=ci_g.get("adverse_vs_all"),
                       roi_fill=pt["roi_fill_ceil"], roi_uncond=pt["roi_uncond_ceil"],
                       roi_fill_ci_date=ci_d.get("roi_fill_ceil"), roi_fill_ci_gid=ci_g.get("roi_fill_ceil"),
                       p_roi_fill_pos_date=ci_d.get("p_roi_fill_pos"),
                       too_short=bool(pt["n_dates"] < 14))
            rows.append(row)
    maker_diag = dict(source="fbq404_work/shadow_sim.parquet via maker_fill_simulator.py; strict fill cols; restricted to target low-count series/boundaries",
                      n_rows_raw=n_rows_raw, n_rows=int(len(sh)), n_days=int(sh["slate_date"].nunique()),
                      dates=sorted(sh["slate_date"].unique().tolist()),
                      too_short=bool(sh["slate_date"].nunique() < 14),
                      n_excl_nov28_29=n_expel, rows=rows,
                      note="Diagnostic only; shadow cache covers <15 ET dates so no maker EDGE/ROI claim is made.")
except Exception as e:
    maker_diag = dict(error=str(e)[:500], rows=[])

for r in maker_diag.get("rows", []):
    if r.get("n", 0) <= 0: continue
    p = r.get("p_roi_fill_pos_date")
    if p is None: p = 1.0
    add_test("maker_diag", "maker_diag", f"MAKER|{r['band']}|{r['policy']}|date", p,
             n=r["n"], n_days=r["n_days"], n_games=r["n_games"], point=r["roi_fill"],
             ci=r.get("roi_fill_ci_date"), cluster="date",
             extra=dict(band=r["band"], policy=r["policy"], n_fill=r["n_fill"]),
             too_short=r["too_short"])
log(f"maker diagnostic rows={len(maker_diag.get('rows', []))} shadow_dates={maker_diag.get('n_days')}")

# ===========================================================================
# Multiplicity + verdict gates
# ===========================================================================
pv = [t["p_value"] for t in TESTS]
q_bh = bh_adjust(pv); q_holm = holm_adjust(pv)
for i, t in enumerate(TESTS):
    t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
    t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    t["to_short_flag"] = bool(t.get("n_days") is not None and t["n_days"] < 14)
mult = dict(n_tests=len(TESTS), n_bh_le_005=int(np.sum(np.isfinite(q_bh) & (q_bh <= 0.05))),
            n_holm_le_005=int(np.sum(np.isfinite(q_holm) & (q_holm <= 0.05))),
            families=dict(Counter(t["family"] for t in TESTS)))

def _ci_lo(t):
    ci = t.get("ci")
    return ci[0] if (ci and ci[0] is not None) else None
roi_test_kinds = {"roi_band", "roi_policy", "roi_single", "roi_ticket", "pair_band", "pair_policy", "pair_ticket"}
roi_tests = [t for t in TESTS if t["kind"] in roi_test_kinds]
nominal_hits = []
edge_hits = []
for t in roi_tests:
    lo = _ci_lo(t); q = t.get("q_bh")
    if lo is None or q is None: continue
    if lo > 0 and q <= 0.05 and (t.get("n_days") or 0) >= 14:
        nominal_hits.append(t)
        if t["kind"].startswith("pair_"):
            if t.get("xres033_pass", False) is True: edge_hits.append(t)
        else:
            edge_hits.append(t)
# calibration fix gate: CMP_GLM vs Gaussian Brier/logloss on F3, q<=0.05, lower loss
calib_fix_hits = []
for t in TESTS:
    if t["kind"] == "score_f3" and t["extra"].get("baseline") == "B1_cont_GLM":
        d = t.get("delta")
        if d is not None and d < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and (t.get("n_days") or 0) >= 14:
            calib_fix_hits.append(t)
# historical real-vig market evidence (counterargument)
hist_market_hits = []
for t in TESTS:
    if t["kind"] == "score_hist" and t["extra"].get("baseline") == "B1_market_close":
        d = t.get("delta")
        if d is not None and d < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            hist_market_hits.append(t)
hist_gauss_hits = []
for t in TESTS:
    if t["kind"] == "score_hist" and t["extra"].get("baseline") == "B1_cont_GLM":
        d = t.get("delta")
        if d is not None and d < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            hist_gauss_hits.append(t)

EDGE = bool(len(edge_hits) > 0)
DEPLOYABLE_FIX = bool((not EDGE) and cov_full["full_f3_coverage_gate"] and len(calib_fix_hits) > 0)
verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
gates = dict(EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
             full_f3_coverage_gate=bool(cov_full["full_f3_coverage_gate"]),
             n_days_min_gate=bool(len(T_DATES) >= 15),
             nominal_roi_hits=len(nominal_hits), edge_hits=len(edge_hits),
             calibration_fix_hits=len(calib_fix_hits),
             hist_market_hits=len(hist_market_hits), hist_gauss_hits=len(hist_gauss_hits),
             strongest_counterargument_hist_realvig_market_beaten=bool(len(hist_market_hits) > 0),
             edge_hit_ids=[t["id"] for t in edge_hits[:20]],
             nominal_hit_ids=[t["id"] for t in nominal_hits[:20]])
log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
    f"tests={mult['n_tests']} bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']} "
    f"nominal={len(nominal_hits)} edge={len(edge_hits)} calib={len(calib_fix_hits)}")

# ===========================================================================
# Compose results JSON
# ===========================================================================
def _best_ticket_primary():
    out = {}
    for arch, K in [("T1_COMBO_K2", 2), ("T1_COMBO_K3", 3), ("T1_COMBO_K4", 4)]:
        df = combo_arch.get(K, {}).get("median_sub25")
        if df is not None and len(df):
            out[arch] = next((r for r in ticket_rows if r.get("arch") == arch and r.get("scenario") == "median_sub25"), None)
    for K in [2, 3]:
        out[f"T2_ROLLOVER_K{K}"] = next((r for r in ticket_rows if r.get("arch") == f"T2_ROLLOVER_K{K}" and r.get("scenario") == "median_sub25"), None)
    out["T0_SINGLES_ALL"] = next((r for r in ticket_rows if r.get("arch") == "T0_SINGLES_ALL"), None)
    return out

limitations = [
    "F3 is real Kalshi asks only (spread<=0.05, ask_valid, pregame, exact ceil 0.07 taker fee, DNP excluded); Nov 28-29 excluded; all dates America/New_York from game_start_utc; no translated_main_fair or synthetic fair==ask prices used.",
    "KXNHLSOG has no settled Dec-2026 F3 quote rows (f3_series_coverage settled_rows=0), so 2+/3+ SOG F3 ROI/ticket tests are not estimable; SOG is tested only on F1/F2 real-vig consensus_main.",
    "Requested fee-cliff band is 0.82-0.90, but exact ceil(0.07*p*(1-p)*100)/100 gives 2c at p=0.82 and first 1c at p=0.83; both requested bands and exact cliff bands (0.80-0.82 2c vs 0.83-0.90 1c) are reported.",
    "H29 RFQ combos use empirical cuts recomputed from real_kalshi_combos.jsonl (pregame, Nov excluded); sub-25x primary n is small (see rfq_cuts) and all-combo median is inflated by 30+ leg lottery tickets, so p25/p75/all/H29 prior sensitivities are reported.",
    "Rung selection and ticket sets are different leg samples; pairwise tests use the same cluster-bootstrap date indices (and 5-day block bootstrap for compounding) but are not matched-trade pairs. Discrete $1 contract rounding is applied; ticket ROI uses fixed $10 all-in tickets; compounding allocates 10% of current wealth per start date and enforces zero overlap for multi-day rollover chains (occupies span until final stage date).",
    "Maker diagnostic uses fbq404_work/shadow_sim.parquet (10 ET dates, <15 gate) and maker_fill_simulator.py; it is diagnostic only, not an EDGE/ROI claim.",
    "All tests are registered in one grid and BH/Holm corrected; nominal hits without q<=0.05 or XRES-033 / 14-date gates are not EDGE hits.",
    "Historical real-vig market consensus comes from odds_hist.db with sparse prop coverage; matched tests are on matched subsets and may have low power. F3 has no Dec-2026 odds_hist real-vig consensus and uses real Kalshi mid as quote baseline.",
]

counterargument = (
    "Strongest counterargument tested: warm model-vs-real-vig-market edge (CMP_GLM beating real-vig consensus_main on F1/F2) "
    "could mean any F3 taker result is noise or maker adverse selection rather than usable edge. Historical matched market tests = "
    f"{len(hist_market_hits)} q<=0.05 hits (market_close baseline); F3 calibration vs Gaussian hits={len(calib_fix_hits)}. "
    "No synthetic fair/ask or translated_main_fair ROI is claimed."
)
why_verdict = (
    f"EDGE={EDGE}: nominal significant ROI hits={len(nominal_hits)} after BH; edge hits after XRES-033/14-date gates={len(edge_hits)}. "
    f"DEPLOYABLE_FIX={DEPLOYABLE_FIX} because F3 CMP_GLM beats continuous-Gaussian B1_cont_GLM on calibration with q<=0.05 = {len(calib_fix_hits)} "
    "(model is deployable as a point-mass calibration fix, not as a proven post-fee monetization edge). "
    f"Multiplicity: {mult['n_tests']} tests, BH<=0.05={mult['n_bh_le_005']}, Holm<=0.05={mult['n_holm_le_005']}."
)
next_hyp = (
    "If pursuing monetization: pre-register a forward shadow-fill maker test on the 1c-fee cliff/high-point-mass cells over >=20 ET dates with live quote+cache, "
    "and test cross-day rollovers only after settlement timing/availability is logged live; do not deploy taker combo/rollover tickets from this evidence."
)

result = dict(
    study=STUDY,
    title="SLQ-061: FBQ-462 discrete point-mass rung selection, 1c taker-fee cliff, H29 RFQ combos, and cross-day rollovers",
    metadata=dict(
        study=STUDY, generated_utc=pd.Timestamp.now(tz="UTC").isoformat(),
        train_seasons=fbq.ALL_HIST, test_seasons=["2026-27"],
        date_min=T_DATES[0] if T_DATES else None, date_max=T_DATES[-1] if T_DATES else None,
        n_days=len(T_DATES), n=int(len(L3)), n_candidate_sides=int(len(cand)),
        seed=SEED, bootstrap_B=B_BOOT, fee_formula="ceil(0.07*p*(1-p)*100)/100",
        block_bootstrap_days=5, bankroll_B0=[10, 50, 250], allocation_pct=0.10,
        nov_excl=sorted(NOV_EXCL_FULL),
    ),
    verdict=verdict, gates=gates, verdict_reason=why_verdict, confidence=(
        "High that no post-fee taker/monetization edge is demonstrated in F3 under the registered gates; "
        "moderate that CMP_GLM's point-mass calibration fix remains useful; low/unknown on live RFQ combos and cross-day rollover availability."
    ),
    strongest_counterargument=counterargument,
    fee_audit=fee_audit,
    rfq_cuts=rfq, cut_scenarios=CUT_SCENARIOS,
    f3_coverage=cov_full, f3_series_coverage=cov_series,
    f3_summaries=f3_summaries, hist_panel_summaries=hist_panel_summaries,
    historical_oos=hist_summaries, f3_calibration=f3_calib,
    band_ev=band_rows, rung_policies=pol_rows, rung_pairs=pol_pair,
    tickets=dict(rows=ticket_rows, pairs=ticket_pair, qualifying_pool=dict(
        n=int(len(Q)), n_days=int(Q["slate_date"].nunique()), n_games=int(Q["gid"].nunique()),
        yes_share=float((Q["side"] == "yes").mean()), mean_ask=float(Q["ask"].mean()),
        mean_fee=float(Q["fee"].mean()), objective="per-player-game-stat max edge_model among pmf_CMP_GLM>=0.15, ask 0.35-0.90, edge>=0.01")),
    compounding=dict(real=comp_real, boot=comp_boot, xres033_vs_T0_SINGLES_TOP1=comp_xres),
    maker=maker_diag,
    multiplicity=mult, tests=TESTS,
    why_it_missed_or_not=why_verdict, next_hypothesis=next_hyp,
    limitations=limitations,
    artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
    runtime_sec=round(time.time() - T0, 1),
)

# ===========================================================================
# Markdown report
# ===========================================================================
def pct(x, nd=2):
    if x is None: return "-"
    try:
        v = float(x)
        if not math.isfinite(v): return "-"
        return f"{100*v:+.{nd}f}%"
    except Exception: return "-"

def num(x, nd=4):
    if x is None: return "-"
    try:
        v = float(x)
        if not math.isfinite(v): return "-"
        return f"{v:+.{nd}f}"
    except Exception: return "-"

def ci_s(ci, pctfmt=False):
    if not ci or ci[0] is None or ci[1] is None: return "-"
    if pctfmt: return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

L = []
L.append("# SLQ-061 — FBQ-462 Discrete Point-Mass Monetization: Rung Selection, 1c Fee Cliff, Combos & Rollovers")
L.append("")
L.append(f"**Verdict: {verdict}** — EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}. Generated {result['metadata']['generated_utc']}.")
L.append("")
L.append(f"- **Confidence:** {result['confidence']}")
L.append(f"- **Strongest counterargument tested:** {counterargument}")
L.append(f"- **Why:** {why_verdict}")
L.append("")
L.append("## Coverage / Guardrails")
L.append(f"- Quote-time log: rows={cov_full['quote_time_log']['rows']:,}, unique legs={cov_full['quote_time_log']['unique_legs']:,}, ET dates={cov_full['quote_time_log']['et_dates']} ({cov_full['quote_time_log']['date_min']}..{cov_full['quote_time_log']['date_max']}); results rows={cov_full['results_jsonl']['n_rows']:,}, settled ET dates={cov_full['results_jsonl']['unique_settled_dates']}; full F3 coverage gate={cov_full['full_f3_coverage_gate']}.")
L.append(f"- F3 target low-count legs={len(L3):,} over {len(T_DATES)} ET dates ({T_DATES[0]}..{T_DATES[-1]}); by series={L3.groupby('series').size().to_dict()}; KXNHLSOG settled F3 rows={cov_series.get('KXNHLSOG', {}).get('settled_rows')} (not estimable on F3; historical only).")
L.append(f"- Candidate rung-sides={len(cand):,}; pmf_CMP_GLM>=0.15={int(cand['qual_pmf15'].sum()):,}; primary pmf>=0.15 & ask 0.35-0.90={int(cand['qual_primary'].sum()):,}; qualifying ticket pool Q (max edge per player-game-stat, edge>=0.01)={len(Q):,} over {Q['slate_date'].nunique()} dates.")
L.append(f"- Exact fee formula: `ceil(0.07*p*(1-p)*100)/100`; at p=0.82 fee={fee_audit['at_0p82']*100:.0f}c, at p=0.83 fee={fee_audit['at_0p83']*100:.0f}c; last 2c price={fee_audit['last_2c_price']:.2f}, first 1c price={fee_audit['first_1c_price']:.2f}.")
L.append("- No synthetic fair/ask or translated_main_fair ROI; no SQLite writes; all dates ET; Nov 28-29 excluded.")
L.append("")
L.append("## Fee Cliff Audit")
L.append(f"- Requested bands: `<0.70`, `0.70-0.82`, `0.82-0.90`, `>0.90`; exact cliff bands also reported: `0.80-0.82_2c` vs `0.83-0.90_1c`.")
L.append(f"- {fee_audit['exact_boundary_note']}")
L.append("")
L.append("## RFQ Empirical Cuts")
L.append(f"- `data/real_kalshi_combos.jsonl`: raw={rfq['n_raw']}, pregame={rfq['n_pregame']}, excl Nov28-29={rfq['n_excl_nov28_29']}.")
L.append(f"- Sub-25x (`price>0.04`, n={rfq['sub25']['n']}): median cut={num(rfq['sub25']['median_cut'])}, p25={num(rfq['sub25']['p25'])}, p75={num(rfq['sub25']['p75'])}; all-combo median={num(rfq['all']['median_cut'])}; H29 prior={num(h29_prior)}.")
L.append(f"- Primary combo cut scenario `median_sub25`; sensitivities `p25_sub25`, `p75_sub25`, `median_all`, `h29_prior` reported for every combo K.")
L.append("")
L.append("## Historical F1/F2 OOS Counterargument Test (real-vig consensus_main only)")
L.append("| Sport | Stat | Fold | n | mkt_cov | Brier CMP_GLM | Brier Gauss | Brier Mkt | dLL Gauss | dLL Mkt |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
for r in hist_summaries:
    L.append(f"| {r['sport']} | {r['stat']} | {r['fold']} | {r['n_test']:,} | {r['market_close_cov']:.1%} | "
             f"{num(r['brier_CMP_GLM'])} | {num(r['brier_Gauss_GLM'])} | {num(r.get('brier_market_close')) if r.get('brier_market_close') is not None else '-'} | "
             f"{num(r['logloss_CMP_GLM']-r['logloss_Gauss_GLM'])} | "
             f"{num(r['logloss_CMP_GLM']-r['logloss_market_close']) if r.get('logloss_market_close') is not None else '-'} |")
L.append(f"- Historical real-vig market_close q<=0.05 improvement hits={len(hist_market_hits)}; vs Gaussian q<=0.05 hits={len(hist_gauss_hits)} (full grid BH).")
L.append("")
L.append("## F3 Calibration (CMP_GLM vs continuous Gaussian / real Kalshi mid)")
L.append("| Sport | Stat | n | Dates | Brier CMP_GLM | Brier Gauss_GLM | Brier Mid | hit | mean pmf CMP |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for r in f3_calib:
    L.append(f"| {r['sport']} | {r['stat']} | {r['n']:,} | {r['n_days']} | {num(r['brier_CMP_GLM'])} | {num(r['brier_Gauss_GLM'])} | "
             f"{num(r['brier_mid']) if r['brier_mid'] is not None else '-'} | {num(r['hit_rate'])} | {num(r['mean_pmf_CMP_GLM'])} |")
L.append("")
L.append("## Band EV Decomposition (F3 real asks, exact ceil fee, all sides & qualifying subsets)")
L.append("| Universe | Band | n | days | mean ask | mean fee c | fee % ask | hit | breakeven | excess hit-be | ROI | CI date | 1c/2c rows |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
for r in band_rows:
    if r.get("n", 0) == 0: continue
    L.append(f"| {r['universe']} | {r['band']} | {r['n']:,} | {r['n_days']} | {num(r['mean_ask'])} | {r['mean_fee_cents']:.1f} | "
             f"{100*r['fee_pct_ask']:.1f}% | {num(r['hit_rate'])} | {num(r['breakeven_hit'])} | {num(r['excess_hit_minus_breakeven'])} | "
             f"{pct(r['roi'])} | {ci_s(r['roi_ci_date'], True)} | {r['n_1c']}/{r['n_2c']} |")
L.append("")
L.append("### Cliff contrast (0.82-0.90 vs 0.70-0.82, same-date bootstrap)")
for r in [x for x in TESTS if x["kind"] == "pair_band"]:
    L.append(f"- {r['id']}: diff ROI={pct(r['diff_roi'])}, CI={ci_s(r['ci'], True)}, p={num(r['p_value'])}, q_BH={num(r['q_bh'])}, delta_ctrl={pct(r['delta_control'])}, XRES033={r.get('xres033_pass')}")
L.append("")
L.append("## Rung Selection Policies (pmf_CMP_GLM>=0.15, ask 0.35-0.90; per player-game-stat)")
L.append("| Policy | n | days | games | mean ask | fee % ask | hit | ROI | CI date | p_pos date | q_BH (date) |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
for r in pol_rows:
    if r.get("n", 0) == 0: continue
    t = next((x for x in TESTS if x["id"] == f"F3_RUNG|{r['policy']}|date"), None)
    L.append(f"| {r['policy']} | {r['n']:,} | {r['n_days']} | {r['n_games']} | {num(r['mean_ask'])} | {100*r['fee_pct_ask']:.1f}% | "
             f"{num(r['hit_rate'])} | {pct(r['roi'])} | {ci_s(r['roi_ci_date'], True)} | {num(r['p_pos_date'])} | {num(t['q_bh']) if t else '-'} |")
L.append("")
L.append("### Rung policy paired same-date-bootstrap diffs (primary control GAUSS_HIGH_EDGE)")
for k, v in pol_pair.items():
    L.append(f"- {k}: diff ROI={pct(v['diff_roi'])}, CI={ci_s(v['ci_date'], True)}, p={num(v['p_two'])}, delta_ctrl={pct(v['delta_control'])}, XRES033={v['xres033_pass']}")
L.append("")
L.append("## Ticket Architectures")
L.append("### T0 singles and T1/T2 ticket ROI (fixed $10 all-in ticket, exact fees, discrete $1 contracts)")
L.append("- T0 rows below show cost-basis ROI (per-unit ask+fee) with date/gid CIs and $10-ticket ROI in JSON; T1/T2 rows use fixed $10 all-in ticket profit/ticket stake (floor $1 contracts, unspent returned).")
L.append("| Arch | Scenario | n | days | games | win rate | mean price | mean fee | ROI | CI date | q_BH | too-short |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
for r in ticket_rows:
    if r.get("n", 0) == 0: continue
    t = next((x for x in TESTS if x["id"] == f"F3_TICKET|{r['arch']}|{r.get('scenario','')}|date"), None)
    if t is None and r.get("kind") == "singles":
        t = next((x for x in TESTS if x["id"] == f"F3_TICKET|{r['arch']}|cost|date"), None)
    scen = r.get("scenario", "-")
    L.append(f"| {r['arch']} | {scen} | {r['n']:,} | {r['n_days']} | {r.get('n_games','-')} | "
             f"{num(r.get('win_rate', r.get('hit_rate')))} | {num(r.get('mean_price', r.get('mean_ask')))} | "
             f"{num(r.get('mean_fee'))} | {pct(r['roi'])} | {ci_s(r.get('roi_ci_date'), True)} | "
             f"{num(t['q_bh']) if t else '-'} | {r.get('too_short')} |")
L.append("")
L.append("### Ticket paired same-date-bootstrap diffs + XRES-033")
if not ticket_pair:
    L.append("- none")
for k, v in ticket_pair.items():
    L.append(f"- {k}: diff ROI={pct(v['diff_roi'])}, CI={ci_s(v['ci_date'], True)}, p={num(v['p_two'])}, delta_ctrl={pct(v['delta_control'])}, XRES033={v['xres033_pass']}")
L.append("")
L.append("## Discrete $1 Bankroll Compounding (10% wealth/start date, zero-overlap rollover, 5-day circular block bootstrap B=2000)")
L.append("| Arch | Dates present | B0 | median multiple | CI multiple | mean log growth | P(ruin ever) | P(final<1) | P(final>=2x) |")
L.append("|---|---:|---:|---:|---|---:|---:|---:|---:|")
for name, by in comp_boot.items():
    for B0 in ["10", "50", "250"]:
        v = by[B0]
        L.append(f"| {name} | {comp_real[name]['n_dates_present']} | {B0} | {v['median_final_multiple']:.3f} | "
                 f"[{v['ci_final_multiple'][0]:.3f}, {v['ci_final_multiple'][1]:.3f}] | {num(v['mean_log_growth_floor001'])} | "
                 f"{v['p_ruin_ever']:.3f} | {v['p_ruin_final_lt1']:.3f} | {v['p_final_ge_2x']:.3f} |")
L.append("")
L.append("### Compounding XRES-033 vs T0_SINGLES_TOP1 (mean log growth, floor 1c)")
if not comp_xres:
    L.append("- none")
for k, v in comp_xres.items():
    L.append(f"- {k}: diff={num(v['diff_mean_log_growth'])}, delta_ctrl={num(v['delta_control_halfCI'])}, XRES033={v['xres033_pass']}")
L.append("")
L.append("## Maker Adverse-Selection Diagnostic (shadow_sim.parquet, 10 ET dates; diagnostic only)")
if maker_diag.get("error"):
    L.append(f"- error: {maker_diag['error']}")
else:
    L.append(f"- raw shadow rows={maker_diag.get('n_rows_raw', maker_diag['n_rows']):,}; target low-count rows={maker_diag['n_rows']:,}, ET dates={maker_diag['n_days']}, too_short(<15 dates)={maker_diag['too_short']}; Nov28-29 rows excluded={maker_diag['n_excl_nov28_29']}.")
    L.append("| Band | Policy | n | fills | days | fill rate | y_all | y_fill | AS pp | ROI fill | CI date |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in maker_diag.get("rows", []):
        L.append(f"| {r['band']} | {r['policy']} | {r['n']:,} | {r['n_fill']:,} | {r['n_days']} | {num(r['fill_rate'])} | "
                 f"{num(r['y_all'])} | {num(r['y_fill'])} | {num(r['adv_sel_pp'])} | {pct(r['roi_fill'])} | {ci_s(r.get('roi_fill_ci_date'), True)} |")
L.append("")
L.append("## Multiplicity & Verdict")
L.append(f"- Full grid m={mult['n_tests']} tests; BH<=0.05: {mult['n_bh_le_005']}; Holm<=0.05: {mult['n_holm_le_005']}; families={mult['families']}.")
L.append(f"- Nominal ROI hits (q_BH<=0.05, CI date lo>0, n_days>=14) = {len(nominal_hits)}; edge hits after XRES-033/pair gates = {len(edge_hits)}.")
L.append(f"- Calibration fix hits (F3 CMP_GLM beats Gaussian Brier/logloss, q_BH<=0.05) = {len(calib_fix_hits)}.")
L.append(f"- **Final verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). {why_verdict}")
L.append(f"- **Next hypothesis:** {next_hyp}")
L.append("")
L.append("## Limitations")
for x in limitations:
    L.append(f"- {x}")
L.append("")
L.append(f"Artifacts: `{OUT_JSON.name}`, `{OUT_MD.name}`, this script; runtime={result['runtime_sec']}s. No SQLite writes; read-only inputs; no live/API/bets/git commit.")

json_path = OUT_JSON
with open(json_path, "w", encoding="utf-8") as fh:
    json.dump(san(result), fh, indent=1)
md_path = OUT_MD
with open(md_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

# ===========================================================================
# Append 5-line verified summary to MASTER_FINDINGS.md (only if not already present; append-only)
# ===========================================================================
MF = HERE / "MASTER_FINDINGS.md"
marker = "## SLQ-061 verified summary"
summary_lines = [
    f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); FBQ-462 point-mass monetization via rung selection, exact 1c fee cliff, H29 RFQ combos K=2-4, and 2-3 stage rollovers; coverage gate={cov_full['full_f3_coverage_gate']} (quote_time_log {cov_full['quote_time_log']['unique_legs']:,} legs/{cov_full['quote_time_log']['et_dates']} ET dates; F3 target legs={len(L3):,} over {len(T_DATES)} ET dates, KXNHLSOG F3 rows={cov_series.get('KXNHLSOG', {}).get('settled_rows', 0)}); formal tests={mult['n_tests']}, BH<=0.05={mult['n_bh_le_005']}, Holm<=0.05={mult['n_holm_le_005']}, B=2000 game/date clustered.",
    f"2. **Fee cliff / bands:** exact ceil(0.07*p*(1-p)*100)/100 gives 2c at p=0.82 and first 1c at p=0.83 (requested 0.82-0.90 label; exact 0.80-0.82_2c vs 0.83-0.90_1c audit included); F3 candidate sides={len(cand):,}; primary pmf>=0.15 ask 35-90c={int(cand['qual_primary'].sum()):,}; band EV table/ROI CIs in JSON/MD; fee drag counted in every trade ROI.",
    f"3. **Rung selection / tickets:** qualifying pool Q (per player-game-stat max-edge rung, edge>=0.01)={len(Q):,}; policies HIGH_EDGE/LOW_FEE_DRAG/FLAT_ALL/GAUSS_HIGH_EDGE compared (paired same-date bootstrap + XRES-033); T0 singles, T1 combos K=2-4 (cut scenarios median_sub25={num(CUT_SCENARIOS['median_sub25'])}, p25/p75/all/H29 sensitivity), T2 rollover K=2-3 settlement-gated; nominal ROI hits={len(nominal_hits)}, edge hits={len(edge_hits)}; ticket ROI details and q_BH in JSON/MD.",
    f"4. **Counterargument / model:** historical F1/F2 real-vig market_close q<=0.05 model hits={len(hist_market_hits)} vs Gaussian hits={len(hist_gauss_hits)} (no synthetic fair/ask ROI); F3 CMP_GLM calibration vs Gaussian q<=0.05 hits={len(calib_fix_hits)}; compounding B0={10,50,250} 10% wealth with zero-overlap rollover and 5-day block bootstrap shows P(ruin ever) and mean log growth in JSON/MD; maker diagnostic shadow_sim dates={maker_diag.get('n_days')} (<15 diagnostic only).",
    f"5. **Artifacts/guardrails:** `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, this 5-line append; real Kalshi asks + real-vig consensus_main only (translated_main_fair used=0, synthetic asks used=0); ET slate_date joins; Nov 28-29 excluded; read-only DB/parquet/jsonl; no live processes/API/secrets/bets/git commit; work caches under `slq061_work/` cleaned/kept <200 MB.",
]
existing = MF.read_text(encoding="utf-8") if MF.exists() else ""
if marker not in existing:
    with open(MF, "a", encoding="utf-8") as fh:
        fh.write("\n\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
    log("appended 5-line SLQ-061 summary to MASTER_FINDINGS.md")
else:
    log("SLQ-061 summary already present in MASTER_FINDINGS.md; not appending duplicate")

# cleanup our work caches to keep disk small (only our dir)
try:
    if WORK.exists():
        shutil.rmtree(WORK)
        log("removed slq061_work caches")
except Exception as e:
    log(f"cleanup warning: {e}")
log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} elapsed={time.time()-T0:.1f}s")
