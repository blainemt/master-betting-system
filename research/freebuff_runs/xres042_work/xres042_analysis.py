#!/usr/bin/env python3
"""XRES-042 Luck-vs-Skill Gate analysis (Agent37 compute plane).

Reads ONLY research-exported derived files from AGENT37_INPUT_DIR.
Writes compact JSON results to AGENT37_OUTPUT_DIR. Research only.
"""
from __future__ import annotations

import os, sys, json, re, math, time, importlib.util, warnings
from pathlib import Path
from collections import defaultdict, Counter

import numpy as np
import pandas as pd
from scipy import stats, special
from scipy.optimize import brentq

warnings.filterwarnings("ignore")
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
# run-batch preserves an uploaded directory's basename beneath AGENT37_INPUT_DIR.
if (IN / "inputs").is_dir():
    IN = IN / "inputs"
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()
LOG = []

def log(msg):
    line = f"[{time.time()-T0:6.1f}s] {msg}"
    print(line, flush=True)
    LOG.append(line)

def fnum(x, nd=6):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not np.isfinite(x):
        return None
    return round(x, nd)

def clean_obj(o):
    if isinstance(o, dict):
        return {str(k): clean_obj(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_obj(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o

def write_json(name, obj):
    p = OUT / name
    with open(p, "w") as f:
        json.dump(clean_obj(obj), f, allow_nan=False, separators=(",", ":"))
    log(f"wrote {name} ({p.stat().st_size/1024:.1f} KB)")

# ---------------------------------------------------------------------------
# Fees & formulas
# ---------------------------------------------------------------------------
def kalshi_fee_ceil(price, rate=0.07):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def emax_norm(N):
    """E[max of N iid standard normals] via stable numerical integration."""
    N = int(N)
    if N <= 1:
        return 0.0
    x = np.arange(-2.0, 9.0, 0.0005)
    logw = (math.log(N) + stats.norm.logpdf(x)
            + (N - 1) * stats.norm.logcdf(x))
    logw = logw - np.max(logw)
    w = np.exp(logw)
    _trap = getattr(np, "trapezoid", None)
    if _trap is None:
        _trap = np.trapz
    Z = _trap(w, x)
    return float(_trap(x * w, x) / Z)

# ---------------------------------------------------------------------------
# 1. Build unified OOS side panel (core sports only)
# ---------------------------------------------------------------------------
log("building unified OOS panel")
STAT_MAP = {"pts": "player_points", "reb": "player_rebounds",
            "ast": "player_assists", "tpm": "player_threes",
            "prop_points": "player_points", "prop_rebounds": "player_rebounds",
            "prop_assists": "player_assists", "prop_threes": "player_threes"}

frames = []
h = pd.read_parquet(IN / "hist_oos.parquet")
h["date"] = pd.to_datetime(h["date"]).dt.strftime("%Y-%m-%d")
h["sport"] = h["sport"].astype(str).str.upper()
h["market"] = h["market"].astype(str).str.lower()
# YES side
hy = pd.DataFrame({
    "date": h["date"], "sport": h["sport"], "market": h["market"],
    "side": "yes", "ask": pd.to_numeric(h["ask_y"], errors="coerce"),
    "fair": pd.to_numeric(h["fair_y"], errors="coerce"),
    "p": pd.to_numeric(h["p_meta"], errors="coerce"),
    "hit": pd.to_numeric(h["hit_y"], errors="coerce"),
    "gid": h["gid"].astype(str), "source": "hist_realvig",
    "fold": h["fold"].astype(str), "price_source": h["price_source"].astype(str),
})
# NO side (real-vig no ask available in slq064)
hn = pd.DataFrame({
    "date": h["date"], "sport": h["sport"], "market": h["market"],
    "side": "no", "ask": pd.to_numeric(h["ask_n"], errors="coerce"),
    "fair": 1.0 - pd.to_numeric(h["fair_y"], errors="coerce"),
    "p": 1.0 - pd.to_numeric(h["p_meta"], errors="coerce"),
    "hit": 1.0 - pd.to_numeric(h["hit_y"], errors="coerce"),
    "gid": h["gid"].astype(str), "source": "hist_realvig",
    "fold": h["fold"].astype(str), "price_source": h["price_source"].astype(str),
})
frames += [hy, hn]

nba = pd.read_parquet(IN / "hist_nba_oos.parquet")
nba["date"] = pd.to_datetime(nba["date"]).dt.strftime("%Y-%m-%d")
nba_f = pd.DataFrame({
    "date": nba["date"], "sport": "NBA",
    "market": nba["stat"].astype(str).str.lower().map(STAT_MAP).fillna(nba["stat"].astype(str).str.lower()),
    "side": "yes", "ask": pd.to_numeric(nba["ask"], errors="coerce"),
    "fair": pd.to_numeric(nba["fair"], errors="coerce"),
    "p": pd.to_numeric(nba["p_yes"], errors="coerce"),
    "hit": pd.to_numeric(nba["hit"], errors="coerce"),
    "gid": nba["gid"].astype(str), "source": "hist_realvig",
    "fold": nba["fold"].astype(str), "price_source": "consensus_main",
})
frames.append(nba_f)

f3_build = json.load(open(IN / "f3_build_summary.json"))
if (int(f3_build.get("n_et_slate_dates", 0)) < 15
        or int(f3_build.get("results_yes_no_tickers", 0)) < 23000
        or int(f3_build.get("n_raw_quote_rows", 0)) <= 0):
    raise RuntimeError("F3 quote/results coverage gate failed in f3_build_summary.json")
f3raw = pd.read_parquet(IN / "panel_entries.parquet")
f3a = f3raw[f3raw["horizon_min"] == 60].copy()
f3 = f3a[f3a["model_p"].notna()].copy()
if (f3a["slate_et"].nunique() < 15 or f3a["ticker"].nunique() < 23000
        or f3a["hit"].notna().sum() < 23000):
    raise RuntimeError("F3 h60 quote_time_log/results-derived panel failed 15-date/23k-leg gate")
f3["date"] = f3["slate_et"].astype(str)
f3["sport"] = f3["sport"].astype(str).str.upper()
f3["market"] = f3["market_type"].astype(str).str.lower().map(STAT_MAP).fillna(f3["market_type"].astype(str).str.lower())
f3["side"] = f3["side"].astype(str).str.lower()
f3["gid"] = f3["gid"].astype(str)
f3["source"] = "f3_kalshi"
f3["fold"] = "F3_2026-12"
f3_f = pd.DataFrame({
    "date": f3["date"], "sport": f3["sport"], "market": f3["market"],
    "side": f3["side"], "ask": pd.to_numeric(f3["ask"], errors="coerce"),
    "fair": pd.to_numeric(f3["mid"], errors="coerce"),
    "p": pd.to_numeric(f3["model_p"], errors="coerce"),
    "hit": pd.to_numeric(f3["hit"], errors="coerce"),
    "gid": f3["gid"], "source": "f3_kalshi", "fold": "F3_2026-12",
    "price_source": "kalshi_ask",
})
frames.append(f3_f)

panel = pd.concat(frames, ignore_index=True)
for c in ["ask", "fair", "p", "hit"]:
    panel[c] = pd.to_numeric(panel[c], errors="coerce")
panel = panel[panel["sport"].isin(["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"])].copy()
panel = panel.dropna(subset=["date", "sport", "market", "side", "ask", "fair", "p", "hit"])
panel = panel[(panel["ask"] > 0) & (panel["ask"] <= 1) & (panel["fair"] > 0) & (panel["fair"] < 1)
              & (panel["p"] > 0) & (panel["p"] < 1)].copy()
panel["hit"] = panel["hit"].clip(0, 1)
# Executable cost: real-vig book/consensus ask has no exchange fee; real Kalshi F3 adds taker fee.
panel["fee"] = np.where(panel["source"] == "f3_kalshi", kalshi_fee_ceil(panel["ask"].values), 0.0)
panel["cost_eff"] = panel["ask"] + panel["fee"]
panel = panel[panel["cost_eff"] < 1.0].copy()
panel["pnl"] = panel["hit"] / panel["cost_eff"] - 1.0
panel["model_selected"] = panel["p"] > panel["cost_eff"] + 1e-12
panel["win_ratio"] = (1.0 - panel["cost_eff"]) / panel["cost_eff"]
panel["bucket"] = pd.cut(panel["ask"], bins=[-0.001, 0.35, 0.65, 0.80, 0.95, 1.001],
                         labels=["<35", "35-65", "65-80", "80-95", ">=95"], right=False).astype(str)
panel["month"] = panel["date"].str[:7]
panel = panel.reset_index(drop=True)
log(f"panel rows={len(panel)} dates={panel.date.min()}..{panel.date.max()}")

panel_cov = {
    "rows_total": int(len(panel)),
    "rows_by_source": panel.groupby("source").size().to_dict(),
    "rows_by_sport": panel.groupby("sport").size().to_dict(),
    "legs_by_sport_source": {f"{s}|{src}": int(v) for (s, src), v in
                             panel.groupby(["sport", "source"]).size().items()},
    "date_range": [panel.date.min(), panel.date.max()],
    "n_dates": int(panel.date.nunique()),
    "f3_h60_all_rows": int(len(f3a)),
    "f3_h60_legs": int(f3a["ticker"].nunique()),
    "f3_h60_dates": int(f3a["slate_et"].nunique()),
    "f3_h60_model_p_rows": int(len(f3)),
    "f3_h60_model_p_legs_any": int(f3["ticker"].nunique()),
    "hist_oos_rows_raw": int(len(h)),
    "hist_oos_yes_rows": int(len(hy)),
    "hist_oos_no_rows": int(hn["ask"].notna().sum()),
    "hist_nba_oos_rows_raw": int(len(nba)),
    "hist_nba_oos_yes_rows": int(len(nba_f)),
    "historical_no_note": "slq054 NBA panel has YES only (no real-vig NO ask); NO side NBA present only in F3 real-Kalshi panel.",
    "market_counts": {f"{r.sport}|{r.market}|{r.side}": int(r.n) for r in
                      panel.groupby(["sport", "market", "side"]).size().reset_index(name="n").itertuples()},
}
try:
    panel_cov["f3_build_summary"] = json.load(open(IN / "f3_build_summary.json"))
except Exception as e:
    panel_cov["f3_build_summary"] = None

# ---------------------------------------------------------------------------
# 2. Tries / multiple-testing haircut
# ---------------------------------------------------------------------------
log("counting tries")
ledger = [json.loads(l) for l in open(IN / "experiment_log.jsonl") if l.strip()]
tries_unique_sv = len(set((str(r.get("study_id")), str(r.get("variant_id"))) for r in ledger))
tries_unique_variant = len(set(str(r.get("variant_id")) for r in ledger))
tries_rows = len(ledger)
tries_studies = len(set(str(r.get("study_id")) for r in ledger))
status_counts = Counter(r.get("status") for r in ledger)
kw_counts = {}
for kw in ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]:
    sel = [r for r in ledger if kw in json.dumps(r).lower()]
    kw_counts[kw] = {"rows": len(sel),
                     "unique_study_variant": len(set((str(r.get("study_id")), str(r.get("variant_id"))) for r in sel))}
tries = {
    "source": "research/freebuff_runs/experiment_log.jsonl",
    "primary_tries_definition": "distinct (study_id, variant_id) ledger entries across all studies",
    "primary_tries": int(tries_unique_sv),
    "raw_rows": int(tries_rows),
    "distinct_variant_ids": int(tries_unique_variant),
    "distinct_studies": int(tries_studies),
    "status_counts": dict(status_counts),
    "keyword_counts": kw_counts,
    "Emax_primary": fnum(emax_norm(tries_unique_sv)),
    "Emax_raw_rows_sensitivity": fnum(emax_norm(tries_rows)),
    "Emax_distinct_variants_sensitivity": fnum(emax_norm(tries_unique_variant)),
    "Emax_studies_sensitivity": fnum(emax_norm(tries_studies)),
    "note": "best_of(tries, years) = Emax(tries)/sqrt(years); same years cancels in comparison, so pass iff t > Emax(tries).",
}
E_PRIMARY = emax_norm(tries_unique_sv)
E_SENS = emax_norm(tries_rows)
log(f"tries primary={tries_unique_sv} Emax={E_PRIMARY:.3f}; raw={tries_rows} Emax={E_SENS:.3f}")

# ---------------------------------------------------------------------------
# 3. Segment OOS metrics
# ---------------------------------------------------------------------------
log("computing segment metrics")
segs = []
for (sport, market, side, bucket), g_all in panel.groupby(["sport", "market", "side", "bucket"], observed=True):
    # Evaluate the model's positive-edge bet set at executable cost, not every
    # market row in the price cell. Calibration still uses the full candidate cell.
    g = g_all[g_all["model_selected"]].copy()
    n = len(g)
    candidate_n = len(g_all)
    pnl = g["pnl"].to_numpy(float)
    mean = float(np.mean(pnl)) if n else 0.0
    sd = float(np.std(pnl, ddof=1)) if n > 1 else 0.0
    t = float(mean / sd * math.sqrt(n)) if n > 1 and sd > 0 else None
    tn = float((3.0 * sd / mean) ** 2) if mean > 0 and sd > 0 else None
    date_base = g if n else g_all
    dmin, dmax = date_base["date"].min(), date_base["date"].max()
    span_days = max(1, (pd.Timestamp(dmax) - pd.Timestamp(dmin)).days + 1)
    years = span_days / 365.25
    sharpe_ann = float(t / math.sqrt(years)) if t is not None else None
    best_of = float(E_PRIMARY / math.sqrt(years))
    best_of_sens = float(E_SENS / math.sqrt(years))
    # Keep historical de-vigged consensus and executable Kalshi-mid scoring separate.
    cal_by_source = {}
    for source_name, source_rows in g_all.groupby("source"):
        sy = source_rows["hit"].to_numpy(float)
        sp = source_rows["p"].to_numpy(float)
        sf = source_rows["fair"].to_numpy(float)
        spc = np.clip(sp, 1e-6, 1 - 1e-6)
        sfc = np.clip(sf, 1e-6, 1 - 1e-6)
        cal_by_source[str(source_name)] = {
            "n": int(len(source_rows)),
            "brier_model": fnum(float(np.mean((sp - sy) ** 2)), 6),
            "brier_reference": fnum(float(np.mean((sf - sy) ** 2)), 6),
            "brier_skill_reference_minus_model": fnum(float(np.mean((sf - sy) ** 2) - np.mean((sp - sy) ** 2)), 6),
            "logloss_model": fnum(float(-np.mean(sy * np.log(spc) + (1 - sy) * np.log(1 - spc))), 6),
            "logloss_reference": fnum(float(-np.mean(sy * np.log(sfc) + (1 - sy) * np.log(1 - sfc))), 6),
            "reference_basis": ("de-vigged sharp consensus fair; historical book/consensus asks are proxy prices"
                                if source_name == "hist_realvig" else
                                "real Kalshi mid reference; executable Kalshi ask and taker fee are used for P&L"),
        }
    # stress EV
    if n > 5:
        ev_no_top5 = float(np.mean(np.sort(pnl)[:-5]))
    else:
        ev_no_top5 = None
    if n:
        worst = float(np.min(pnl))
        if worst >= 0:
            worst = -1.0
        ev_extra = float((np.sum(pnl) + 5.0 * worst) / (n + 1))
    else:
        ev_extra = None
    fragile = bool(mean > 0 and ((ev_no_top5 is not None and ev_no_top5 <= 0) or ev_extra <= 0))
    stress_positive = bool(n > 0 and (ev_no_top5 is None or ev_no_top5 > 0) and ev_extra is not None and ev_extra > 0)
    # monthly fold consistency (chronological OOS folds pooled; pre-existing walk-forward predictions)
    mf = g.groupby("month")["pnl"].agg(["size", "mean"])
    mf = mf[mf["size"] >= 10]
    pos_month_share = float((mf["mean"] > 0).mean()) if len(mf) else None
    # verdict
    sharpe_gt_best = bool(t is not None and t > E_PRIMARY)
    gate_pass = bool(n > 1 and mean > 0 and t is not None and t >= 3.0 and sharpe_gt_best)
    luck_flag = bool((not sharpe_gt_best) or mean <= 0)
    if gate_pass:
        verdict = "PASS"
    elif mean > 0 and sharpe_gt_best:
        verdict = "WATCH"
    else:
        verdict = "LUCK"
    segs.append({
        "sport": sport, "market": market, "side": side, "price_bucket": bucket,
        "n": int(n), "candidate_n": int(candidate_n),
        "selection_rule": "model_p > executable ask + applicable fee",
        "mean_pnl": fnum(mean, 6), "sd_pnl": fnum(sd, 6),
        "t": fnum(t, 4), "trades_needed_t3": fnum(tn, 3) if tn is not None else None,
        "ev_pct": fnum(100 * mean, 4), "swing_pct": fnum(100 * sd, 4),
        "date_min": dmin, "date_max": dmax, "years": fnum(years, 5),
        "sharpe_per_bet": fnum(mean / sd, 5) if sd > 0 else None,
        "sharpe_ann": fnum(sharpe_ann, 4),
        "best_of_tries": fnum(best_of, 4),
        "best_of_sensitivity_rows": fnum(best_of_sens, 4),
        "sharpe_gt_best_of": sharpe_gt_best,
        "sharpe_ratio_to_best_of": fnum(sharpe_ann / best_of, 4) if best_of > 0 and sharpe_ann is not None else None,
        "calibration_by_source": cal_by_source,
        "ev_no_top5": fnum(ev_no_top5, 6) if ev_no_top5 is not None else None,
        "ev_extra_loss_5x_worst": fnum(ev_extra, 6),
        "fragile": fragile, "stress_positive": stress_positive,
        "positive_month_share": fnum(pos_month_share, 4) if pos_month_share is not None else None,
        "n_months": int(len(mf)),
        "n_dates": int(g["date"].nunique()),
        "candidate_n_dates": int(g_all["date"].nunique()),
        "source_counts": {k: int(v) for k, v in g["source"].value_counts().items()},
        "candidate_source_counts": {k: int(v) for k, v in g_all["source"].value_counts().items()},
        "verdict": verdict,
        "luck_indistinguishable": luck_flag,
        "passes_gate": gate_pass,
        "raw_positive_edge": bool(mean > 0),
    })
    # Source-specific return statistics prevent mixing proxy and executable asks silently.
    segs[-1]["returns_by_source"] = {}
    for source_name, candidate_rows in g_all.groupby("source"):
        source_rows = g[g["source"] == source_name]
        sr = source_rows["pnl"].to_numpy(float)
        sn = len(sr)
        if sn == 0:
            segs[-1]["returns_by_source"][str(source_name)] = {
                "n": 0, "candidate_n": int(len(candidate_rows)),
                "mean_profit_per_bet": None, "sd_profit_per_bet": None,
                "t": None, "trades_needed_t3": None, "net_roi_pct": None,
                "date_min": None, "date_max": None, "years": None,
                "sharpe_ann": None, "best_of_tries": None,
                "sharpe_gt_best_of": False, "luck_indistinguishable": True,
                "passes_gate": False, "ev_no_top5": None,
                "ev_extra_loss_5x_worst": None, "fragile": False,
                "verdict": "LUCK",
            }
            continue
        sm = float(np.mean(sr))
        ss = float(np.std(sr, ddof=1)) if sn > 1 else 0.0
        st = float(sm / ss * math.sqrt(sn)) if sn > 1 and ss > 0 else None
        sdmin, sdmax = source_rows["date"].min(), source_rows["date"].max()
        sspan = max(1, (pd.Timestamp(sdmax) - pd.Timestamp(sdmin)).days + 1)
        syears = sspan / 365.25
        s_sharpe = st / math.sqrt(syears) if st is not None else None
        s_best = E_PRIMARY / math.sqrt(syears)
        s_gt_best = bool(st is not None and st > E_PRIMARY)
        s_pass = bool(sn > 1 and sm > 0 and st is not None and st >= 3.0 and s_gt_best)
        s_no_top5 = float(np.mean(np.sort(sr)[:-5])) if sn > 5 else None
        s_worst = float(np.min(sr))
        if s_worst >= 0:
            s_worst = -1.0
        s_extra = float((np.sum(sr) + 5.0 * s_worst) / (sn + 1))
        s_fragile = bool(sm > 0 and ((s_no_top5 is not None and s_no_top5 <= 0) or s_extra <= 0))
        segs[-1]["returns_by_source"][str(source_name)] = {
            "n": int(sn), "candidate_n": int(len(candidate_rows)), "mean_profit_per_bet": fnum(sm, 6),
            "sd_profit_per_bet": fnum(ss, 6), "t": fnum(st, 4),
            "trades_needed_t3": fnum((3.0 * ss / sm) ** 2, 3) if sm > 0 and ss > 0 else None,
            "net_roi_pct": fnum(100 * sm, 4), "date_min": sdmin, "date_max": sdmax,
            "years": fnum(syears, 5), "sharpe_ann": fnum(s_sharpe, 4),
            "best_of_tries": fnum(s_best, 4), "sharpe_gt_best_of": s_gt_best,
            "luck_indistinguishable": not s_gt_best, "passes_gate": s_pass,
            "ev_no_top5": fnum(s_no_top5, 6) if s_no_top5 is not None else None,
            "ev_extra_loss_5x_worst": fnum(s_extra, 6), "fragile": s_fragile,
            "verdict": "PASS" if s_pass else "WATCH" if sm > 0 and s_gt_best else "LUCK",
        }
segs = sorted(segs, key=lambda x: (x["t"] if x["t"] is not None else -999), reverse=True)
segs_elig = [s for s in segs if s["n"] >= 100]
seg_summary = {
    "total_segments": len(segs),
    "segments_n_ge_100": len(segs_elig),
    "verdicts_all": dict(Counter(s["verdict"] for s in segs)),
    "verdicts_n_ge_100": dict(Counter(s["verdict"] for s in segs_elig)),
    "positive_raw_n_ge_100": sum(1 for s in segs_elig if s["raw_positive_edge"]),
    "luck_indistinguishable_n_ge_100": sum(1 for s in segs_elig if s["luck_indistinguishable"]),
    "fragile_positive_n_ge_100": sum(1 for s in segs_elig if s["fragile"]),
    "min_n_for_table": 100,
    "tries_primary": int(tries_unique_sv),
    "Emax_primary": fnum(E_PRIMARY, 4),
    "Emax_sensitivity_raw_rows": fnum(E_SENS, 4),
    "top20_n_ge_100": [s for s in segs_elig[:20]],
}
log(f"segments all={len(segs)} n>=100={len(segs_elig)} verdicts={seg_summary['verdicts_n_ge_100']}")

# Include cells with at least 30 candidate rows in the exported audit; rank
# summaries use at least 100 model-selected bets for stability.
segs_export = [s for s in segs if s["candidate_n"] >= 30]

# ---------------------------------------------------------------------------
# 4. Pairwise leg outcome correlation estimates
# ---------------------------------------------------------------------------
log("estimating pairwise leg correlations")

def bivar_cdf(a, b, rho):
    if abs(rho) < 1e-10:
        return float(stats.norm.cdf(a) * stats.norm.cdf(b))
    return float(stats.multivariate_normal.cdf([a, b], mean=[0, 0],
                                               cov=[[1, rho], [rho, 1]]))

def tetrachoric(p1, p2, joint):
    p1 = float(np.clip(p1, 1e-5, 1 - 1e-5))
    p2 = float(np.clip(p2, 1e-5, 1 - 1e-5))
    lo_joint = max(0.0, p1 + p2 - 1.0) + 1e-7
    hi_joint = min(p1, p2) - 1e-7
    j = float(np.clip(joint, lo_joint, hi_joint))
    a, b = stats.norm.ppf(p1), stats.norm.ppf(p2)
    def f(r):
        return bivar_cdf(a, b, r) - j
    try:
        return float(brentq(f, -0.999, 0.999, maxiter=60))
    except Exception:
        return None

def summarize_rates(p1, p2, joint, n_pairs):
    if n_pairs is None or n_pairs <= 0:
        return None
    p1 = float(p1); p2 = float(p2); joint = float(joint)
    denom = math.sqrt(max(1e-12, p1 * (1 - p1) * p2 * (1 - p2)))
    phi = (joint - p1 * p2) / denom if denom > 0 else None
    lift = joint / (p1 * p2) if p1 * p2 > 0 else None
    rho = tetrachoric(p1, p2, joint)
    return {
        "n_pairs": int(round(n_pairs)), "p1": fnum(p1, 5), "p2": fnum(p2, 5),
        "joint": fnum(joint, 5), "indep_joint": fnum(p1 * p2, 5),
        "lift": fnum(lift, 4), "phi": fnum(phi, 4),
        "rho_tetrachoric": fnum(rho, 4),
    }

def within_groups(df, key_cols):
    g = df.groupby(key_cols, dropna=False)["hit"]
    n = g.size().to_numpy(float)
    S = g.sum().to_numpy(float)
    pc = float(np.sum(n * (n - 1) / 2.0))
    if pc <= 0:
        return None
    js = float(np.sum((S * S - S) / 2.0))
    ms = float(np.sum(S * (n - 1.0)))
    return summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc)

def cross_groups(df, key_cols):
    g = df.groupby(key_cols, dropna=False)["hit"]
    n = g.size().to_numpy(float)
    S = g.sum().to_numpy(float)
    N = float(np.sum(n)); ST = float(np.sum(S))
    pc = (N * N - float(np.sum(n * n))) / 2.0
    if pc <= 0:
        return None
    js = (ST * ST - float(np.sum(S * S))) / 2.0
    ms = float(np.sum(S * (N - n)))
    return summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc)

def cross_subgroups_within_parent(df, parent_cols, sub_col):
    pc = js = ms = 0.0
    for _, g in df.groupby(parent_cols, dropna=False):
        agg = g.groupby(sub_col, dropna=False)["hit"].agg(["size", "sum"])
        n = agg["size"].to_numpy(float); S = agg["sum"].to_numpy(float)
        ntot = float(np.sum(n)); Stot = float(np.sum(S))
        pc += (ntot * ntot - float(np.sum(n * n))) / 2.0
        js += (Stot * Stot - float(np.sum(S * S))) / 2.0
        ms += float(np.sum(S * (ntot - n)))
    if pc <= 0:
        return None
    return summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc)

def cross_type_within_parent(df, parent_cols, type_col):
    pc = js = ms = 0.0
    for _, g in df.groupby(parent_cols, dropna=False):
        agg = g.groupby(type_col, dropna=False)["hit"].agg(["size", "sum"])
        if len(agg) < 2:
            continue
        n = agg["size"].to_numpy(float); S = agg["sum"].to_numpy(float)
        ntot = float(np.sum(n)); Stot = float(np.sum(S))
        pc += (ntot * ntot - float(np.sum(n * n))) / 2.0
        js += (Stot * Stot - float(np.sum(S * S))) / 2.0
        ms += float(np.sum(S * (ntot - n)))
    if pc <= 0:
        return None
    return summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc)

def cross_ab_within_parent(df, parent_cols, is_a_mask_col):
    """Pairs where one leg is group A and other group B within parent."""
    pc = js = ms = 0.0
    for _, g in df.groupby(parent_cols, dropna=False):
        A = g[g[is_a_mask_col]]; B = g[~g[is_a_mask_col]]
        if len(A) == 0 or len(B) == 0:
            continue
        nA, SA = len(A), float(A["hit"].sum())
        nB, SB = len(B), float(B["hit"].sum())
        pc += nA * nB
        js += SA * SB
        ms += SA * nB + SB * nA
    if pc <= 0:
        return None
    return summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc)

rho_est = {}
cl = pd.read_parquet(IN / "corr_legs.parquet")
cl["sport"] = cl["sport"].astype(str).str.lower()
cl["market"] = cl["market"].astype(str).str.lower()
cl["side"] = cl["side"].astype(str).str.lower()
cl["hit"] = pd.to_numeric(cl["hit"], errors="coerce")
cl = cl.dropna(subset=["hit", "game", "date"]).copy()
cl["hit"] = (cl["hit"] > 0.5).astype(float)
cl["player_key"] = cl["player_key"].fillna("").astype(str).str.strip().str.lower()
cl["team"] = cl["team"].fillna("").astype(str).str.strip().str.upper()
cl["player_norm"] = cl["player"].fillna("").astype(str).str.strip().str.lower()
GL = {"total", "spread", "game", "moneyline"}
cl["is_gl"] = cl["market"].isin(GL)
cl["is_prop"] = ~cl["is_gl"]
cl["player_id"] = cl["player_key"].where(cl["player_key"] != "", cl["player_norm"])
cl["has_player"] = cl["player_id"] != ""

# same player same side (within game/player/side)
d = cl[cl["has_player"]].copy()
rho_est["same_player_same_side"] = within_groups(d, ["sport", "game", "player_id", "side"])
# same player different side (cross side within game/player, minus exact same market/line opposite side)
d2 = d.copy()
d2["side_n"] = d2["side"].isin(["yes", "no"]).astype(int)
if d2["side_n"].sum() > 0:
    d2 = d2[d2["side_n"] == 1]
    pc = js = ms = 0.0
    for _, g in d2.groupby(["sport", "game", "player_id"]):
        A = g[g["side"] == g["side"].iloc[0]]
        # use side values explicitly
        y = g[g["side"] == "yes"]; n0 = g[g["side"] == "no"]
        if len(y) == 0 or len(n0) == 0:
            continue
        pc += len(y) * len(n0)
        js += float(y["hit"].sum()) * float(n0["hit"].sum())
        ms += float(y["hit"].sum()) * len(n0) + float(n0["hit"].sum()) * len(y)
        # subtract exact same (market,line) opposite-side pairs
        ky = set(zip(y["market"], y["line"]))
        kn = set(zip(n0["market"], n0["line"]))
        exact = len(ky & kn)
        pc -= exact
        ms -= exact  # those pairs always have one hit
        # joint stays 0 for exact opposite
    rho_est["same_player_diff_side"] = summarize_rates(ms / (2 * pc), ms / (2 * pc), js / pc, pc) if pc > 0 else None
else:
    rho_est["same_player_diff_side"] = None

# same team, different player (player props; same side)
d = cl[cl["has_player"] & cl["is_prop"]].copy()
rho_est["same_team_diff_player_same_side"] = cross_subgroups_within_parent(
    d, ["sport", "game", "team", "side"], "player_id")
# same game, different team (player props; same side)
rho_est["same_game_opp_team_same_side"] = cross_subgroups_within_parent(
    d, ["sport", "game", "side"], "team")
# game-line same game same side / diff side
gl = cl[cl["is_gl"]].copy()
rho_est["game_line_same_game_same_side"] = within_groups(gl, ["sport", "game", "side"])
rho_est["game_line_same_game_diff_side"] = cross_subgroups_within_parent(
    gl, ["sport", "game"], "side")
# same game mixed prop vs game-line (NHL has both; use all sports available same game)
mix = cl.copy()
mix["is_prop_type"] = mix["is_prop"]
rho_est["same_game_mixed_prop_gameline"] = cross_ab_within_parent(
    mix, ["sport", "game", "side"], "is_prop_type")
# cross-game same-date sample (all markets)
rng = np.random.default_rng(42)
ys, yg = [], []
for dt, g in cl.groupby("date"):
    if g["game"].nunique() < 2:
        continue
    arr_hit = g["hit"].to_numpy(float)
    arr_game = g["game"].to_numpy()
    m = min(5000, max(50, 200000 // max(1, cl["date"].nunique())))
    i = rng.integers(0, len(g), size=m)
    j = rng.integers(0, len(g), size=m)
    valid = arr_game[i] != arr_game[j]
    ys.append(arr_hit[i[valid]]); yg.append(arr_hit[j[valid]])
if ys:
    ya = np.concatenate(ys); yb = np.concatenate(yg)
    rho_est["cross_game_same_night_any"] = summarize_rates(
        float(ya.mean()), float(yb.mean()), float((ya * yb).mean()), len(ya))
else:
    rho_est["cross_game_same_night_any"] = None
# same-night total regime (NCAAB total market; high/low game total line regime)
try:
    tot = cl[(cl["sport"] == "ncaab") & (cl["market"] == "total")].copy()
    gmed = tot.groupby(["date", "game"])["line"].median()
    global_med = float(gmed.median())
    regime_map = {k: ("high" if v >= global_med else "low") for k, v in gmed.items()}
    tot["regime"] = [regime_map.get((d0, g0), "low") for d0, g0 in zip(tot["date"], tot["game"])]
    ys, yb = [], []
    for (dt, reg, side), g in tot.groupby(["date", "regime", "side"]):
        if g["game"].nunique() < 2:
            continue
        arr_hit = g["hit"].to_numpy(float); arr_game = g["game"].to_numpy()
        m = min(3000, max(30, 100000 // max(1, tot.groupby(["date", "regime", "side"]).ngroups)))
        i = rng.integers(0, len(g), size=m); j = rng.integers(0, len(g), size=m)
        valid = arr_game[i] != arr_game[j]
        ys.append(arr_hit[i[valid]]); yb.append(arr_hit[j[valid]])
    if ys:
        ya = np.concatenate(ys); yb2 = np.concatenate(yb)
        rho_est["same_night_total_regime_ncaab_total"] = summarize_rates(
            float(ya.mean()), float(yb2.mean()), float((ya * yb2).mean()), len(ya))
    else:
        rho_est["same_night_total_regime_ncaab_total"] = None
except Exception as e:
    log(f"same_night total regime err {e}")
    rho_est["same_night_total_regime_ncaab_total"] = None
# independent baseline: cross-date cross-game sample
ys, yb = [], []
dates = sorted(cl["date"].unique())
for dt in dates:
    g = cl[cl["date"] == dt]
    other_dates = [x for x in dates if x != dt]
    if not other_dates or len(g) == 0:
        continue
    o = cl[cl["date"].isin(other_dates)]
    m = 3000
    i = rng.integers(0, len(g), size=m); j = rng.integers(0, len(o), size=m)
    ys.append(g["hit"].to_numpy(float)[i]); yb.append(o["hit"].to_numpy(float)[j])
if ys:
    ya = np.concatenate(ys); yb2 = np.concatenate(yb)
    rho_est["independent_cross_date_cross_game"] = summarize_rates(
        float(ya.mean()), float(yb2.mean()), float((ya * yb2).mean()), len(ya))

# ---- Combo ticket leg parsing ----
log("parsing real_kalshi_combos leg_grades")
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
       "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}

def parse_kalshi_ticker(mt):
    parts = str(mt).split("-")
    series = parts[0] if len(parts) > 0 else ""
    event = parts[1] if len(parts) > 1 else ""
    token = parts[2] if len(parts) > 2 else ""
    suffix = parts[3] if len(parts) > 3 else ""
    date = ""; team1 = team2 = ""
    # Sports event tickers use YYMMMDD (e.g. 26OCT21 = 2026-10-21).
    if len(event) >= 7:
        yy, mon, dd = event[0:2], event[2:5], event[5:7]
        if mon in MON:
            date = f"20{yy}-{MON[mon]}-{dd}"
        teams = event[7:]
        if len(teams) == 6:
            team1, team2 = teams[:3], teams[3:6]
        elif len(teams) > 2:
            half = len(teams) // 2
            team1, team2 = teams[:half], teams[half:]
    team = ""; player = ""
    if token and not token.isdigit():
        if team1 and token.startswith(team1):
            team = team1; rest = token[3:]
        elif team2 and token.startswith(team2):
            team = team2; rest = token[3:]
        else:
            rest = token
        if rest and any(ch.isalpha() for ch in rest):
            player = token
    is_prot = "PROT" in series
    is_gl = (any(k in series for k in ["TOTAL", "SPREAD", "GAME", "TEAMTOTAL"])
             and not is_prot and player == "")
    is_total = "TOTAL" in series and "TEAMTOTAL" not in series
    is_nhl_u95 = (series == "KXNHLTOTAL" and str(suffix) == "10" and team.lower() is not None)
    return {
        "series": series, "event": event, "token": token, "suffix": str(suffix),
        "date": date, "team1": team1, "team2": team2, "team": team,
        "player_key": player, "is_prot": is_prot, "is_game_line": is_gl,
        "is_total": is_total,
    }

raw_combos = []
for line in open(IN / "real_kalshi_combos.jsonl"):
    try:
        rr = json.loads(line)
    except Exception:
        continue
    if rr.get("row_type") == "leg_grades":
        raw_combos.append(rr)
latest = {}
for rr in raw_combos:
    latest[rr.get("ticker")] = rr
combo_tickets = list(latest.values())
log(f"combo raw leg_grades={len(raw_combos)} unique tickers={len(combo_tickets)}")

# Unique graded legs for correlation estimation
leg_map = {}
for tr in combo_tickets:
    for l in tr.get("legs", []):
        out = l.get("outcome")
        if out not in ("hit", "miss"):
            continue
        mt = l.get("market_ticker", "")
        side = str(l.get("side", "")).lower()
        key = mt + "|" + side
        p = parse_kalshi_ticker(mt)
        rec = {"leg_key": key, "market_ticker": mt, "side": side,
               "hit": 1.0 if out == "hit" else 0.0,
               "side_ask": l.get("side_ask"), "model_p": l.get("model_p"),
               "series": p["series"], "date": p["date"], "game": p["event"],
               "team": p["team"], "player_key": p["player_key"],
               "is_prot": p["is_prot"], "is_game_line": p["is_game_line"],
               "is_total": p["is_total"], "suffix": p["suffix"]}
        if key not in leg_map:
            leg_map[key] = rec
clg = pd.DataFrame(list(leg_map.values()))
clg["is_nhl_u95"] = ((clg["series"] == "KXNHLTOTAL") & (clg["suffix"] == "10")
                     & (clg["side"] == "no"))
log(f"unique combo graded legs={len(clg)} PROT={int(clg.is_prot.sum())} NHL_U95={int(clg.is_nhl_u95.sum())}")
prot = clg[clg["is_prot"]].copy()
if len(prot):
    rho_est["prot_same_player"] = within_groups(prot, ["game", "player_key", "side"]) if (prot["player_key"] != "").any() else None
    pp = prot[prot["player_key"] != ""].copy()
    rho_est["prot_same_player"] = within_groups(pp, ["game", "player_key", "side"])
    rho_est["prot_same_team_diff_player"] = cross_subgroups_within_parent(
        pp, ["game", "team", "side"], "player_key")
    rho_est["prot_same_game_opp_team"] = cross_subgroups_within_parent(
        pp, ["game", "side"], "team")
    rho_est["prot_cross_game_indep"] = cross_groups(prot, ["game"])
nhl = clg[clg["is_nhl_u95"]].copy()
rho_est["nhl_u95_cross_game_indep"] = cross_groups(nhl, ["game"]) if len(nhl) else None
if len(prot) and len(nhl):
    pc = len(prot) * len(nhl); js = float(prot["hit"].sum()) * float(nhl["hit"].sum())
    ms = float(prot["hit"].sum()) * len(nhl) + float(nhl["hit"].sum()) * len(prot)
    # restrict to different games
    pc2 = js2 = ms2 = 0.0
    for g1, A in prot.groupby("game"):
        B = nhl[nhl["game"] != g1]
        if len(B) == 0: continue
        pc2 += len(A) * len(B); js2 += float(A["hit"].sum()) * float(B["hit"].sum())
        ms2 += float(A["hit"].sum()) * len(B) + float(B["hit"].sum()) * len(A)
    rho_est["prot_vs_nhl_u95_cross_game"] = summarize_rates(ms2 / (2 * pc2), ms2 / (2 * pc2), js2 / pc2, pc2) if pc2 > 0 else None

log("rho estimates: " + ", ".join(f"{k}={v['rho_tetrachoric'] if v else None}" for k, v in rho_est.items()))

# ---------------------------------------------------------------------------
# 5. Ticket effective legs & copula calibration
# ---------------------------------------------------------------------------
log("computing ticket effective legs and calibration")
GH_X, GH_W = np.polynomial.hermite.hermgauss(64)
GH_Z = np.sqrt(2.0) * GH_X
GH_WT = GH_W / math.sqrt(math.pi)

def copula_joint(p_arr, rho, nodes=None):
    p = np.clip(np.asarray(p_arr, dtype=float), 1e-9, 1 - 1e-9)
    if rho is None or rho <= 0:
        return float(np.exp(np.sum(np.log(p))))
    rho = min(float(rho), 0.999)
    z = stats.norm.ppf(p)
    a = (z[None, :] - math.sqrt(rho) * GH_Z[:, None]) / math.sqrt(1 - rho)
    logp = np.sum(np.log(np.clip(stats.norm.cdf(a), 1e-300, 1.0)), axis=1)
    return float(np.exp(special.logsumexp(np.log(GH_WT) + logp)))

def get_rho(cat):
    v = rho_est.get(cat)
    if v and v.get("rho_tetrachoric") is not None:
        return float(v["rho_tetrachoric"])
    return 0.0

def get_phi(cat):
    v = rho_est.get(cat)
    if v and v.get("phi") is not None:
        return float(v["phi"])
    return 0.0

R = {k: get_rho(k) for k in rho_est}
P = {k: get_phi(k) for k in rho_est}
# fallbacks
R.setdefault("same_player_same_side", 0.0)
P.setdefault("same_player_same_side", 0.0)
if R.get("same_player_diff_side", 0.0) == 0.0 and rho_est.get("same_player_diff_side") is None:
    R["same_player_diff_side"] = min(0.1, R["same_player_same_side"] * 0.25)
P.setdefault("same_player_diff_side", 0.0)
for key in ["same_team_diff_player_same_side", "same_game_opp_team_same_side",
            "game_line_same_game_same_side", "game_line_same_game_diff_side",
            "same_game_mixed_prop_gameline", "cross_game_same_night_any",
            "same_night_total_regime_ncaab_total", "independent_cross_date_cross_game",
            "prot_same_player", "prot_same_team_diff_player", "prot_same_game_opp_team",
            "prot_cross_game_indep", "prot_vs_nhl_u95_cross_game"]:
    R[key] = R.get(key, 0.0)
    P[key] = P.get(key, 0.0)
if abs(R["independent_cross_date_cross_game"]) < 0.01:
    R["independent_cross_date_cross_game"] = 0.0
log("rho lookup: " + json.dumps({k: round(v, 4) for k, v in R.items()}))

def ticket_rho_matrix(legs):
    """legs list of dicts: game, team, player_key, is_game_line, is_total, side, date."""
    n = len(legs)
    if n < 2:
        return np.zeros((n, n)), np.zeros((n, n)), {}
    game = np.array([str(l.get("game", "")) for l in legs])
    team = np.array([str(l.get("team", "")) for l in legs])
    player = np.array([str(l.get("player_key", "")) for l in legs])
    is_gl = np.array([bool(l.get("is_game_line", False)) for l in legs])
    is_total = np.array([bool(l.get("is_total", False)) for l in legs])
    is_prot = np.array([bool(l.get("is_prot", False)) for l in legs])
    is_u95 = np.array([bool(l.get("is_nhl_u95", False)) for l in legs])
    side = np.array([str(l.get("side", "")) for l in legs])
    game = np.where(game == "None", "", game); team = np.where(team == "None", "", team)
    player = np.where(player == "None", "", player); side = np.where(side == "None", "", side)
    same_game = game[:, None] == game[None, :]
    same_team = team[:, None] == team[None, :]
    same_player = (player[:, None] == player[None, :]) & (player[:, None] != "")
    same_side = side[:, None] == side[None, :]
    both_gl = is_gl[:, None] & is_gl[None, :]
    both_prop = (~is_gl[:, None]) & (~is_gl[None, :])
    mat = np.full((n, n), R["independent_cross_date_cross_game"], dtype=float)
    mat_phi = np.full((n, n), P["independent_cross_date_cross_game"], dtype=float)
    # different game: same-night mild correlation; total regime only when same game? use same-night any + total boosted
    diff_game_night = (~same_game) & (np.array([str(l.get("date", "")) for l in legs])[:, None]
                                      == np.array([str(l.get("date", "")) for l in legs])[None, :])
    if diff_game_night.any():
        mat[diff_game_night] = R["cross_game_same_night_any"]
        mat_phi[diff_game_night] = P["cross_game_same_night_any"]
        both_prot_cross_game = diff_game_night & is_prot[:, None] & is_prot[None, :]
        if both_prot_cross_game.any():
            mat[both_prot_cross_game] = R["prot_cross_game_indep"]
            mat_phi[both_prot_cross_game] = P["prot_cross_game_indep"]
        tot_night = diff_game_night & (is_total[:, None] & is_total[None, :]) & same_side
        if tot_night.any():
            mat[tot_night] = R["same_night_total_regime_ncaab_total"]
            mat_phi[tot_night] = P["same_night_total_regime_ncaab_total"]
    prot_u95 = ((is_prot[:, None] & is_u95[None, :]) | (is_u95[:, None] & is_prot[None, :]))
    if prot_u95.any():
        mat[prot_u95] = R["prot_vs_nhl_u95_cross_game"]
        mat_phi[prot_u95] = P["prot_vs_nhl_u95_cross_game"]
    # same game cases (ordered specificity)
    sg = same_game & (np.arange(n)[:, None] != np.arange(n)[None, :])
    # default same-game player props opponents/teams
    if sg.any():
        # props same team diff player
        m = sg & both_prop & same_player
        mat[m] = np.where(same_side[m], R["same_player_same_side"], R["same_player_diff_side"])
        mat_phi[m] = np.where(same_side[m], P["same_player_same_side"], P["same_player_diff_side"])
        prot_same_player = m & is_prot[:, None] & is_prot[None, :]
        if prot_same_player.any():
            mat[prot_same_player] = R["prot_same_player"]
            mat_phi[prot_same_player] = P["prot_same_player"]
        m = sg & both_prop & same_team & (~same_player)
        mat[m] = np.where(same_side[m], R["same_team_diff_player_same_side"], R["same_team_diff_player_same_side"])
        mat_phi[m] = P["same_team_diff_player_same_side"]
        prot_same_team = m & is_prot[:, None] & is_prot[None, :]
        if prot_same_team.any():
            mat[prot_same_team] = R["prot_same_team_diff_player"]
            mat_phi[prot_same_team] = P["prot_same_team_diff_player"]
        m = sg & both_prop & (~same_team) & (~same_player)
        mat[m] = np.where(same_side[m], R["same_game_opp_team_same_side"], R["same_game_opp_team_same_side"])
        mat_phi[m] = P["same_game_opp_team_same_side"]
        prot_opp_team = m & is_prot[:, None] & is_prot[None, :]
        if prot_opp_team.any():
            mat[prot_opp_team] = R["prot_same_game_opp_team"]
            mat_phi[prot_opp_team] = P["prot_same_game_opp_team"]
        m = sg & both_gl
        mat[m] = np.where(same_side[m], R["game_line_same_game_same_side"], R["game_line_same_game_diff_side"])
        mat_phi[m] = np.where(same_side[m], P["game_line_same_game_same_side"], P["game_line_same_game_diff_side"])
        m = sg & (is_gl[:, None] != is_gl[None, :])
        mat[m] = R["same_game_mixed_prop_gameline"]
        mat_phi[m] = P["same_game_mixed_prop_gameline"]
    np.fill_diagonal(mat, 0.0)
    np.fill_diagonal(mat_phi, 0.0)
    # category counts
    cats = {
        "same_player": int(np.sum(sg & both_prop & same_player)) // 2,
        "same_team_diff_player": int(np.sum(sg & both_prop & same_team & (~same_player))) // 2,
        "same_game_opp": int(np.sum(sg & both_prop & (~same_team) & (~same_player))) // 2,
        "game_line_same_game": int(np.sum(sg & both_gl)) // 2,
        "mixed_same_game": int(np.sum(sg & (is_gl[:, None] != is_gl[None, :]))) // 2,
        "cross_game_same_night": int(np.sum(diff_game_night)) // 2,
    }
    return mat, mat_phi, cats

# Build Kalshi ticket summaries
tickets = []
recent_big = []
for tr in combo_tickets:
    ticker = tr.get("ticker", "")
    ls = tr.get("legs", [])
    n = len(ls)
    outcomes = [l.get("outcome") for l in ls]
    complete = n > 0 and all(o in ("hit", "miss") for o in outcomes)
    realized = int(complete and all(o == "hit" for o in outcomes))
    parse_rows = []
    for l in ls:
        mt = l.get("market_ticker", "")
        p = parse_kalshi_ticker(mt)
        side = str(l.get("side", "")).lower()
        ask = l.get("side_ask")
        mp = l.get("model_p")
        ask = float(ask) if ask is not None else np.nan
        mp = float(mp) if mp is not None else np.nan
        parse_rows.append({
            "game": p["event"], "team": p["team"], "player_key": p["player_key"],
            "is_game_line": p["is_game_line"], "is_total": p["is_total"],
            "side": side, "date": p["date"], "is_prot": p["is_prot"],
            "ask": ask, "model_p": mp, "outcome": l.get("outcome"),
            "series": p["series"], "is_nhl_u95": p["series"] == "KXNHLTOTAL" and p["suffix"] == "10" and side == "no",
        })
    mat_latent, mat_phi, cats = ticket_rho_matrix(parse_rows)
    if n > 1:
        avg_corr = float(np.sum(mat_phi) / (n * (n - 1)))
        copula_rho = float(np.sum(mat_latent) / (n * (n - 1)))
    else:
        avg_corr = copula_rho = 0.0
    denom = 1.0 + (n - 1) * avg_corr
    real_bets = float(n / denom) if denom > 0 else float(n)
    ps_ask = np.array([r["ask"] for r in parse_rows], dtype=float)
    ps_model = np.array([r["model_p"] for r in parse_rows], dtype=float)
    all_ask = bool(n > 0 and np.all(np.isfinite(ps_ask)) and np.all((ps_ask > 0) & (ps_ask < 1)))
    all_model = bool(n > 0 and np.all(np.isfinite(ps_model)) and np.all((ps_model > 0) & (ps_model < 1)))
    p_indep = p_cop = None
    if all_ask:
        p_indep = float(np.prod(ps_ask))
        p_cop = copula_joint(ps_ask, max(0.0, copula_rho))
    dates = [r["date"] for r in parse_rows if r["date"]]
    tdate = max(dates) if dates else ""
    n_games = len(set(r["game"] for r in parse_rows if r["game"]))
    n_players = len(set(r["player_key"] for r in parse_rows if r["player_key"]))
    n_teams = len(set(r["team"] for r in parse_rows if r["team"]))
    has_prot = any(r["is_prot"] for r in parse_rows)
    has_u95 = any(r["is_nhl_u95"] for r in parse_rows)
    rec = {
        "ticker": ticker, "tag": tr.get("tag"), "date": tdate, "n_legs": int(n),
        "n_games": int(n_games), "n_teams": int(n_teams), "n_players": int(n_players),
        "is_prot": bool(has_prot), "has_nhl_u95": bool(has_u95),
        "complete": bool(complete), "realized_hit": int(realized),
        "avg_corr": fnum(avg_corr, 5), "copula_latent_rho": fnum(copula_rho, 5), "real_bets": fnum(real_bets, 3),
        "effective_leg_fraction": fnum(real_bets / n, 4) if n else None,
        "all_side_ask": all_ask, "all_model_p": all_model,
        "p_indep": fnum(p_indep, 6) if p_indep is not None else None,
        "p_copula": fnum(p_cop, 6) if p_cop is not None else None,
        "p_indep_model": fnum(float(np.prod(ps_model)), 6) if all_model else None,
        "p_copula_model": fnum(copula_joint(ps_model, max(0.0, copula_rho)), 6) if all_model else None,
        "pair_cats": cats,
        "ticket_result": tr.get("ticket_result"),
    }
    tickets.append(rec)
    if n >= 16 and tdate >= "2026-12-01":
        recent_big.append(rec)

tickets_df = pd.DataFrame(tickets)
# Calibration for Kalshi combos: complete graded + all side_ask
cal_k = [t for t in tickets if t["complete"] and t["all_side_ask"]]
def cal_metrics(rows, p_col):
    if not rows:
        return None
    y = np.array([r["realized_hit"] for r in rows], dtype=float)
    p = np.array([r[p_col] for r in rows], dtype=float)
    p = np.clip(p, 1e-9, 1 - 1e-9)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {"n_tickets": len(rows), "realized_hit_rate": fnum(float(y.mean()), 5),
            "mean_pred": fnum(float(p.mean()), 5),
            "brier": fnum(brier, 6), "logloss": fnum(ll, 6),
            "sum_realized": int(y.sum())}
cal_kalshi = {
    "all_complete_all_side_ask": cal_metrics(cal_k, "p_indep"),
    "indep": cal_metrics(cal_k, "p_indep"),
    "copula": cal_metrics(cal_k, "p_copula"),
}
# size strata
for label, lo, hi in [("2-7", 2, 7), ("8-15", 8, 15), ("16-49", 16, 49), (">=50", 50, 9999)]:
    rows = [t for t in cal_k if lo <= t["n_legs"] <= hi]
    cal_kalshi[f"strata_{label}"] = {
        "indep": cal_metrics(rows, "p_indep"), "copula": cal_metrics(rows, "p_copula"),
        "mean_avg_corr": fnum(float(np.mean([t["avg_corr"] for t in rows])), 5) if rows else None,
        "mean_real_bets": fnum(float(np.mean([t["real_bets"] for t in rows])), 3) if rows else None,
        "mean_n_legs": fnum(float(np.mean([t["n_legs"] for t in rows])), 2) if rows else None,
    }
# Model-p secondary calibration
cal_km = [t for t in tickets if t["complete"] and t["all_model_p"]]
cal_kalshi["model_p_all_complete"] = {
    "indep": cal_metrics(cal_km, "p_indep_model"), "copula": cal_metrics(cal_km, "p_copula_model"),
    "note": "secondary: leg model_p instead of real Kalshi side_ask",
}
# recent big summary
cal_kb = [t for t in recent_big if t["complete"] and t["all_side_ask"]]
cal_kalshi["recent_big_dec2026"] = {
    "n_tickets_all": len(recent_big),
    "n_tickets_complete_all_ask": len(cal_kb),
    "indep": cal_metrics(cal_kb, "p_indep"),
    "copula": cal_metrics(cal_kb, "p_copula"),
    "mean_n_legs": fnum(float(np.mean([t["n_legs"] for t in recent_big])), 2) if recent_big else None,
    "mean_avg_corr": fnum(float(np.mean([t["avg_corr"] for t in recent_big])), 5) if recent_big else None,
    "mean_real_bets": fnum(float(np.mean([t["real_bets"] for t in recent_big])), 3) if recent_big else None,
    "mean_real_bets_fraction": fnum(float(np.mean([t["effective_leg_fraction"] for t in recent_big])), 4) if recent_big else None,
}
# all tickets summary by size
tick_stats = {}
for label, lo, hi in [("2-7", 2, 7), ("8-15", 8, 15), ("16-49", 16, 49), (">=50", 50, 9999)]:
    rows = [t for t in tickets if lo <= t["n_legs"] <= hi]
    if rows:
        tick_stats[label] = {
            "n_tickets": len(rows),
            "mean_n_legs": fnum(float(np.mean([t["n_legs"] for t in rows])), 2),
            "mean_avg_corr": fnum(float(np.mean([t["avg_corr"] for t in rows])), 5),
            "mean_real_bets": fnum(float(np.mean([t["real_bets"] for t in rows])), 3),
            "median_real_bets": fnum(float(np.median([t["real_bets"] for t in rows])), 3),
            "mean_eff_fraction": fnum(float(np.mean([t["effective_leg_fraction"] for t in rows])), 4),
        }

# Ranked recent big tickets (for markdown/report): latest 25 big tickets with complete all ask & ask coverage, plus largest
recent_big_sorted = sorted(recent_big, key=lambda x: (x["date"], x["n_legs"], x["ticker"]), reverse=True)
recent_big_top = sorted(recent_big, key=lambda x: (x["n_legs"], x["date"]), reverse=True)[:30]
# Table prefers complete+all_ask recent tickets with n>=16
recent_big_asc = sorted([t for t in recent_big if t["all_side_ask"] and t["complete"]],
                        key=lambda x: (x["date"], x["n_legs"]), reverse=True)[:25]

# PROT/NHL U95 comparison summary
prot_tickets = [t for t in tickets if t["is_prot"]]
u95_tickets = [t for t in tickets if t["has_nhl_u95"]]
mixed_tickets = [t for t in tickets if t["is_prot"] and t["has_nhl_u95"]]
prot_comp = {
    "n_prot_tickets": len(prot_tickets),
    "mean_avg_corr_prot": fnum(float(np.mean([t["avg_corr"] for t in prot_tickets])), 5) if prot_tickets else None,
    "mean_real_bets_prot": fnum(float(np.mean([t["real_bets"] for t in prot_tickets])), 3) if prot_tickets else None,
    "mean_eff_fraction_prot": fnum(float(np.mean([t["effective_leg_fraction"] for t in prot_tickets])), 4) if prot_tickets else None,
    "n_nhl_u95_tickets": len(u95_tickets),
    "mean_avg_corr_u95": fnum(float(np.mean([t["avg_corr"] for t in u95_tickets])), 5) if u95_tickets else None,
    "n_mixed_prot_u95_tickets": len(mixed_tickets),
    "mixed_examples": [{"ticker": t["ticker"], "n_legs": t["n_legs"], "avg_corr": t["avg_corr"],
                        "real_bets": t["real_bets"]} for t in sorted(mixed_tickets, key=lambda x: x["n_legs"], reverse=True)[:8]],
}

# ---------------------------------------------------------------------------
# 6. Dabble 16-leg slips
# ---------------------------------------------------------------------------
log("Dabble 16-leg slips + ess003 supporting calibration")
dh = pd.read_csv(IN / "dabble_hedge_legs.csv")
dh16 = dh[dh["slip_size"] == 16].copy() if "slip_size" in dh.columns else dh[dh.groupby("slip_id")["slip_id"].transform("size") == 16].copy()
if "slip_size" not in dh.columns:
    dh16 = dh.groupby("slip_id").filter(lambda x: len(x) == 16).copy()
dab_slips = []
for sid, g in dh16.groupby("slip_id"):
    n = len(g)
    parse_rows = []
    for _, r in g.iterrows():
        parse_rows.append({
            "game": str(r.get("event_id", r.get("game", ""))), "team": str(r.get("team", "")),
            "player_key": str(r.get("player", "")).strip().lower(),
            "is_game_line": False, "is_total": False,
            "side": str(r.get("side", "")).strip().lower(),
            "date": str(r.get("date", ""))[:10], "is_prot": False,
        })
    mat_latent, mat_phi, cats = ticket_rho_matrix(parse_rows)
    avg_corr = float(np.sum(mat_phi) / (n * (n - 1))) if n > 1 else 0.0
    copula_rho = float(np.sum(mat_latent) / (n * (n - 1))) if n > 1 else 0.0
    denom = 1.0 + (n - 1) * avg_corr
    real_bets = float(n / denom) if denom > 0 else float(n)
    p_final = pd.to_numeric(g["p_final"], errors="coerce").to_numpy(float)
    p_est = pd.to_numeric(g.get("p_est", pd.Series(dtype=float)), errors="coerce").to_numpy(float) if "p_est" in g else np.full(n, np.nan)
    all_p = bool(np.all(np.isfinite(p_final)) and np.all((p_final > 0) & (p_final < 1)))
    hit = pd.to_numeric(g["hit"], errors="coerce").to_numpy(float)
    p_indep = float(np.prod(p_final)) if all_p else None
    p_cop = copula_joint(p_final, max(0.0, copula_rho)) if all_p else None
    rec = {
        "slip_id": str(sid), "date": str(g["date"].iloc[0])[:10], "n_legs": int(n),
        "n_games": int(g["event_id"].nunique()) if "event_id" in g else int(g["game"].nunique()),
        "n_players": int(g["player"].nunique()),
        "complete": bool(np.all(np.isfinite(hit))),
        "realized_hit": int(np.all(hit == 1)),
        "realized_legs_hit": int(np.sum(hit == 1)),
        "realized_leg_hit_rate": fnum(float(np.mean(hit == 1)), 4),
        "mean_p_final": fnum(float(np.nanmean(p_final)) if np.isfinite(p_final).any() else None, 5),
        "avg_corr": fnum(avg_corr, 5), "copula_latent_rho": fnum(copula_rho, 5), "real_bets": fnum(real_bets, 3),
        "effective_leg_fraction": fnum(real_bets / n, 4),
        "all_p_final": all_p,
        "p_indep": fnum(p_indep, 8) if p_indep is not None else None,
        "p_copula": fnum(p_cop, 8) if p_cop is not None else None,
        "pair_cats": cats,
    }
    dab_slips.append(rec)
dab_df = pd.DataFrame(dab_slips)
dab_all_p = [s for s in dab_slips if s["all_p_final"]]
dab_summary = {
    "n_slips_16leg": len(dab_slips),
    "n_slips_all_p_final": len(dab_all_p),
    "n_slips_all_hit": int(sum(s["realized_hit"] for s in dab_slips)),
    "n_legs": int(len(dh16)),
    "realized_leg_hit_rate": fnum(float(pd.to_numeric(dh16["hit"], errors="coerce").mean()), 4),
    "mean_p_final_leg": fnum(float(pd.to_numeric(dh16["p_final"], errors="coerce").mean()), 4),
    "mean_avg_corr": fnum(float(np.mean([s["avg_corr"] for s in dab_slips])), 5),
    "mean_real_bets": fnum(float(np.mean([s["real_bets"] for s in dab_slips])), 3),
    "mean_eff_fraction": fnum(float(np.mean([s["effective_leg_fraction"] for s in dab_slips])), 4),
    "calibration_all_p_final": {
        "n_slips": len(dab_all_p),
        "mean_p_indep": fnum(float(np.mean([s["p_indep"] for s in dab_all_p])), 8) if dab_all_p else None,
        "mean_p_copula": fnum(float(np.mean([s["p_copula"] for s in dab_all_p])), 8) if dab_all_p else None,
        "realized_all_hit_rate": fnum(float(np.mean([s["realized_hit"] for s in dab_all_p])), 6) if dab_all_p else None,
        "brier_indep": fnum(float(np.mean([(s["p_indep"] - s["realized_hit"]) ** 2 for s in dab_all_p])), 8) if dab_all_p else None,
        "brier_copula": fnum(float(np.mean([(s["p_copula"] - s["realized_hit"]) ** 2 for s in dab_all_p])), 8) if dab_all_p else None,
        "note": "0 all-hit 16-leg slips in window; all-hit Brier is driven by false-positive probability mass; leg-hit calibration reported separately.",
    },
    "slips": sorted(dab_slips, key=lambda x: x["date"], reverse=True),
}

# Supporting ess003 2-3 leg Dabble calibration
ess = pd.read_csv(IN / "ess003_dabble_slips.csv")
ess["pairing"] = ess["pairing"].astype(str).str.lower()
ess["n_legs"] = pd.to_numeric(ess["n_legs"], errors="coerce").astype(int)
ess["outcome"] = pd.to_numeric(ess["outcome"], errors="coerce")
ess["p_market_prod"] = pd.to_numeric(ess["p_market_prod"], errors="coerce")
ess_cal = {}
rho_sp = max(0.0, R.get("same_player_same_side", 0.0))
if rho_sp > 0:
    # vectorized equal-marginal Gaussian copula per n_legs
    ess["p_copula"] = np.nan
    for nl in sorted(ess["n_legs"].unique()):
        m = (ess["n_legs"] == nl) & ess["p_market_prod"].notna() & (ess["p_market_prod"] > 0) & (ess["p_market_prod"] < 1)
        if not m.any():
            continue
        prod = ess.loc[m, "p_market_prod"].to_numpy(float)
        pz = np.clip(prod ** (1.0 / nl), 1e-9, 1 - 1e-9)
        z = stats.norm.ppf(pz)
        a = (z[None, :] - math.sqrt(rho_sp) * GH_Z[:, None]) / math.sqrt(1 - rho_sp)
        logp = nl * np.sum(np.log(np.clip(stats.norm.cdf(a), 1e-300, 1.0)), axis=0)
        pc = np.exp(special.logsumexp(np.log(GH_WT)[:, None] + logp[None, :] if logp.ndim == 1 else np.log(GH_WT)[:, None] + logp, axis=0)) if False else None
        # GH nodes are axis 0, rows axis 1: logp shape (nodes, R)
        logp_nodes = nl * np.log(np.clip(stats.norm.cdf(a), 1e-300, 1.0))
        pc = np.exp(special.logsumexp(np.log(GH_WT)[:, None] + logp_nodes, axis=0))
        ess.loc[m, "p_copula"] = pc
    ess["p_copula"] = ess["p_copula"].where(ess["pairing"].str.contains("same"), ess["p_market_prod"])
else:
    ess["p_copula"] = ess["p_market_prod"]
for (pairing, nl), g in ess.groupby(["pairing", "n_legs"]):
    gg = g.dropna(subset=["outcome", "p_market_prod"])
    if len(gg) == 0:
        continue
    ess_cal[f"{pairing}|{nl}"] = {
        "n": int(len(gg)), "realized": fnum(float(gg["outcome"].mean()), 5),
        "p_indep_mean": fnum(float(gg["p_market_prod"].mean()), 5),
        "p_copula_mean": fnum(float(gg["p_copula"].mean()), 5),
        "lift_realized_over_indep": fnum(float(gg["outcome"].mean() / gg["p_market_prod"].mean()), 4) if gg["p_market_prod"].mean() > 0 else None,
        "brier_indep": fnum(float(np.mean((gg["p_market_prod"] - gg["outcome"]) ** 2)), 6),
        "brier_copula": fnum(float(np.mean((gg["p_copula"] - gg["outcome"]) ** 2)), 6),
    }

# ---------------------------------------------------------------------------
# 7. Kelly simulation
# ---------------------------------------------------------------------------
log("Kelly simulation")
pool = panel[(panel["p"] > panel["cost_eff"] + 1e-12) & (panel["pnl"].notna())].copy()
pool["f_full"] = np.maximum(0.0, pool["p"] - (1.0 - pool["p"]) * (1.0 / pool["win_ratio"].replace(0, np.nan)))
pool = pool[np.isfinite(pool["f_full"])].copy()
pool["f_full"] = np.clip(pool["f_full"], 0.0, 1.0)
pool = pool[pool["f_full"] > 0].reset_index(drop=True)
log(f"kelly pool model-positive rows={len(pool)} hit_rate={pool.hit.mean():.4f} mean_pnl={pool.pnl.mean():.4f}")
N_FUT = 1000; N_BET = 500
rng2 = np.random.default_rng(20261227)
if len(pool) == 0:
    kelly = {"error": "empty model-positive pool"}
else:
    # Date-cluster block bootstrap preserves same-date co-movement.
    date_groups = [g.index.to_numpy() for _, g in pool.groupby("date", sort=True)]
    idx = np.empty((N_FUT, N_BET), dtype=np.int64)
    for fi in range(N_FUT):
        selected = []
        while len(selected) < N_BET:
            block = date_groups[int(rng2.integers(0, len(date_groups)))]
            selected.extend(rng2.permutation(block).tolist())
        idx[fi] = np.asarray(selected[:N_BET], dtype=np.int64)
    hit_s = pool["hit"].to_numpy(float)[idx]
    win_s = pool["win_ratio"].to_numpy(float)[idx]
    f_s = pool["f_full"].to_numpy(float)[idx]
    ret_s = np.where(hit_s == 1.0, win_s, -1.0)

    def sim(mult=1.0, cap=None, flat=None):
        br = np.ones(N_FUT)
        minbr = br.copy()
        maxbr = br.copy()
        for t in range(N_BET):
            if flat is not None:
                f = np.full(N_FUT, flat)
            else:
                f = mult * f_s[:, t]
                if cap is not None:
                    f = np.minimum(f, cap)
            f = np.clip(f, 0.0, 1.0)
            br *= (1.0 + f * ret_s[:, t])
            minbr = np.minimum(minbr, br)
            maxbr = np.maximum(maxbr, br)
        return {
            "p_ever_halved": fnum(float(np.mean(minbr <= 0.5)), 5),
            "p_end_halved": fnum(float(np.mean(br <= 0.5)), 5),
            "p_ever_below_0_25": fnum(float(np.mean(minbr <= 0.25)), 5),
            "median_end_bankroll": fnum(float(np.median(br)), 5),
            "p10_end_bankroll": fnum(float(np.percentile(br, 10)), 5),
            "p90_end_bankroll": fnum(float(np.percentile(br, 90)), 5),
            "median_max_bankroll": fnum(float(np.median(maxbr)), 5),
        }

    full = sim(mult=1.0)
    quarter = sim(mult=0.25)
    # cap grid search: stake = min(mult * f_full, cap)
    caps = [0.001, 0.002, 0.003, 0.004, 0.005, 0.0075, 0.01, 0.0125, 0.015, 0.02, 0.025, 0.03,
            0.04, 0.05, 0.07, 0.10, 0.15, 0.20, 0.30, 0.50]
    cap_scan = {}
    for name, mult in [("full", 1.0), ("quarter", 0.25)]:
        out = []
        for c in caps:
            r = sim(mult=mult, cap=c)
            out.append({"cap": c, "p_ever_halved": r["p_ever_halved"],
                        "median_end_bankroll": r["median_end_bankroll"]})
        cap_scan[name] = out
    def largest_under(scan, thr=0.05):
        ok = [x["cap"] for x in scan if x["p_ever_halved"] is not None and x["p_ever_halved"] < thr]
        return max(ok) if ok else None
    largest_cap_full = largest_under(cap_scan["full"])
    largest_cap_quarter = largest_under(cap_scan["quarter"])
    # flat fraction grid search
    flat_scan = []
    for c in caps:
        r = sim(flat=c)
        flat_scan.append({"fraction": c, "p_ever_halved": r["p_ever_halved"],
                          "median_end_bankroll": r["median_end_bankroll"]})
    flat_scan_caps = [{"cap": x["fraction"], "p_ever_halved": x["p_ever_halved"]} for x in flat_scan]
    largest_flat = largest_under(flat_scan_caps)
    kelly = {
        "pool": {
            "definition": "unified OOS side bets with positive model edge over executable cost (p > cost_eff), pooled real-vig historical + real-Kalshi F3",
            "n_rows": int(len(pool)), "hit_rate": fnum(float(pool["hit"].mean()), 5),
            "mean_p": fnum(float(pool["p"].mean()), 5),
            "mean_cost_eff": fnum(float(pool["cost_eff"].mean()), 5),
            "mean_pnl": fnum(float(pool["pnl"].mean()), 5),
            "roi_pct": fnum(float(100 * pool["pnl"].mean()), 4),
            "mean_f_full": fnum(float(pool["f_full"].mean()), 5),
            "by_source": {k: int(v) for k, v in pool["source"].value_counts().items()},
        },
        "setup": {"futures": N_FUT, "bets_per_future": N_BET, "seed": 20261227,
                  "sampling": "date-cluster block bootstrap with replacement from realized OOS wins/losses",
                  "kelly_formula": "f_full = max(0, p - (1-p)*loss/win); quarter = 0.25*f_full"},
        "full_kelly": full,
        "quarter_kelly": quarter,
        "cap_scan_full": cap_scan["full"],
        "cap_scan_quarter": cap_scan["quarter"],
        "flat_scan": flat_scan,
        "largest_cap_fraction_lt5pct": {"kelly_full": largest_cap_full, "kelly_quarter": largest_cap_quarter},
        "largest_flat_stake_fraction_lt5pct": largest_flat,
    }

# ---------------------------------------------------------------------------
# 8. Mandatory maker adverse-selection diagnostic (shadow_sim)
# ---------------------------------------------------------------------------
log("maker fill simulator diagnostic")
maker = {}
try:
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(IN / "maker_fill_simulator.py"))
    mfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
    sdf = mfs.standardize_shadow_cache(str(IN / "shadow_sim.parquet"))
    cells = {}
    for label, lo, hi in [("ALL", 0.0, 1.0001), ("35-65", 0.35, 0.65),
                          ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]:
        dd = sdf[(sdf["ask"] >= lo) & (sdf["ask"] < hi)]
        if len(dd) == 0:
            continue
        for variant, lim, fil in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            rr = mfs.cell_stats(dd, lim, fil, B=1000, seed=41, include_date=True)
            if rr is None:
                continue
            cells[f"{label}|{variant}"] = {
                "n": rr["point"]["n"], "n_fill": rr["point"]["n_fill"],
                "fill_rate": fnum(rr["point"]["fill_rate"], 5),
                "y_all": fnum(rr["point"]["y_all"], 5), "y_fill": fnum(rr["point"]["y_fill"], 5),
                "adverse_vs_all_pp": fnum(100 * rr["point"]["adverse_vs_all"], 4),
                "adverse_vs_unfilled_pp": fnum(100 * rr["point"]["adverse_vs_unfilled"], 4),
                "roi_fill_ceil": fnum(rr["point"]["roi_fill_ceil"], 5),
                "roi_fill_ceil_07": fnum(rr["point"]["roi_fill_ceil_07"], 5),
                "p_roi_fill_pos": rr.get("ci_gid", {}).get("p_roi_fill_pos"),
            }
    f3v = panel[panel["source"] == "f3_kalshi"].copy()
    f3raw_model = f3a[f3a["model_p"].notna()].copy()
    maker = {
        "input": "fbq404_work/shadow_sim.parquet",
        "tool": "maker_fill_simulator.py",
        "n_rows": int(len(sdf)),
        "n_et_dates": int(sdf["slate_date"].nunique()) if "slate_date" in sdf.columns else None,
        "coverage_gate_15plus": bool("slate_date" in sdf.columns and sdf["slate_date"].nunique() >= 15),
        "cells": cells,
        "mandated_as_range_pp": [-2.19, -0.81],
        "note": "No maker-priced ROI/EDGE claim in XRES-042; primary segment profits use historical real-vig book/consensus asks and real Kalshi F3 side asks with exact taker fee. This is the mandatory fill/adverse-selection diagnostic.",
        "f3_real_fill_check": {
            "n_rows_h60_model_p": int(len(f3raw_model)),
            "share_fut_min_ask_le_bid": fnum(float(np.mean(pd.to_numeric(f3raw_model["fut_min_ask"], errors="coerce") <= pd.to_numeric(f3raw_model["bid"], errors="coerce"))), 5),
            "share_fut_min_ask_le_bid_plus_1c": fnum(float(np.mean(pd.to_numeric(f3raw_model["fut_min_ask"], errors="coerce") <= np.minimum(pd.to_numeric(f3raw_model["bid"], errors="coerce") + 0.01, pd.to_numeric(f3raw_model["ask"], errors="coerce") - 0.01))), 5),
        },
    }
except Exception as e:
    maker = {"error": repr(e)}
    log(f"maker sim err {e}")

# ---------------------------------------------------------------------------
# 9. Recommended max avg_corr per ticket + fake_r2 diagnostic
# ---------------------------------------------------------------------------
rec_corr = []
for n in [8, 16, 20, 25, 30, 40, 50, 75, 100, 150]:
    # Keep at least 80% of nominal legs effective under real_bets formula.
    max_c = 0.25 / (n - 1)
    real_b = n / (1 + (n - 1) * max_c)
    rec_corr.append({"n_legs": n, "max_avg_corr": fnum(max_c, 5),
                     "real_bets_at_cap": fnum(real_b, 2),
                     "eff_fraction_at_cap": fnum(real_b / n, 4)})
fake_r2 = {
    "formula": "n_features / (n_days - 1)",
    "f3_n_days": int(f3a["slate_et"].nunique()),
    "f3_n_segments_tested_with_model_p": int(panel[panel["source"] == "f3_kalshi"].groupby(
        ["sport", "market", "side", "bucket"], observed=True).ngroups),
    "illustrative_k_features_10": fnum(10 / (f3a["slate_et"].nunique() - 1), 4),
    "note": "With 17 degrees of freedom (18 ET dates), fitting k=10 features gives fake R^2 >= 0.59 from noise alone; OOS t/haircut gate is used instead of in-sample fit.",
}

results = {
    "spec_id": "XRES-042",
    "title": "Luck-vs-Skill Gate — Per-Segment t-Stat, Trades-Needed, Multiple-Testing best_of(tries) Sharpe Haircut & Effective-Independent-Legs (real_bets) for Kalshi/Dabble Parlays",
    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "mode": "research_only_read_only_no_live_changes",
    "coverage": panel_cov,
    "tries": tries,
    "segment_summary": seg_summary,
    "source_gate_summary": {
        source: {
            "segments": sum(1 for s in segs_export if source in s.get("returns_by_source", {})),
            "passes": sum(1 for s in segs_export if s.get("returns_by_source", {}).get(source, {}).get("passes_gate")),
            "watch": sum(1 for s in segs_export if s.get("returns_by_source", {}).get(source, {}).get("verdict") == "WATCH"),
            "luck": sum(1 for s in segs_export if s.get("returns_by_source", {}).get(source, {}).get("verdict") == "LUCK"),
        }
        for source in sorted({source for s in segs_export for source in s.get("returns_by_source", {})})
    },
    "segments": segs_export,
    "rho_estimates": rho_est,
    "rho_lookup_used": R,
    "outcome_phi_lookup_used": P,
    "ticket_summary_by_size": tick_stats,
    "kalshi_calibration": cal_kalshi,
    "kalshi_recent_big_table": recent_big_asc,
    "kalshi_recent_big_all": sorted(recent_big, key=lambda x: (x["date"], x["n_legs"]), reverse=True),
    "kalshi_tickets_all": sorted(tickets, key=lambda x: (x["date"], x["n_legs"]), reverse=True),
    "prot_vs_nhl_u95": prot_comp,
    "dabble_16leg_summary": dab_summary,
    "ess003_supporting_calibration": ess_cal,
    "kelly": kelly,
    "maker_diagnostic": maker,
    "recommended_max_avg_corr": rec_corr,
    "fake_r2_diagnostic": fake_r2,
    "log": LOG,
}
write_json("xres042_results.json", results)
log("DONE")
