#!/usr/bin/env python3
"""SLQ-064: volume-matched audit of the four named SLQ-063 cells.

Research only.  This file imports SLQ-063's read-only builders, then applies a
fixed-initial-bankroll dollar-turnover audit.  No database is required for the
primary calculations; the only optional SQLite check is odds_hist.db in URI
mode=ro.  No translated_main_fair row can enter an ROI calculation.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sqlite3
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
SLQ063 = HERE / "slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.py"
OUT = HERE / "slq064_slq063_epistemic_kelly_volume_matched_bleed_compression_audit.json"
MD = HERE / "slq064_slq063_epistemic_kelly_volume_matched_bleed_compression_audit.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SEED = 64064
B_BOOT = 2000
B_RANDOM = 500
BLOCK = 5
B0 = 1000.0
ET_EXCL = {"11-28", "11-29"}


def refuse_tracked(paths):
    for path in paths:
        if path.exists():
            rel = str(path.relative_to(ROOT))
            r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite tracked report: {rel}")


refuse_tracked([OUT, MD])


def load063():
    spec = importlib.util.spec_from_file_location("slq063_readonly", SLQ063)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sane(x):
    if isinstance(x, dict):
        return {str(k): sane(v) for k, v in x.items()}
    if isinstance(x, np.ndarray):
        return sane(x.tolist())
    if isinstance(x, (list, tuple)):
        return [sane(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x) if math.isfinite(float(x)) else None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (pd.Timestamp,)):
        return x.isoformat()
    return x


def bootstrap_indices(n, b=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / BLOCK))
    starts = rng.integers(0, n, size=(b, nb))
    blocks = (starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % n
    return blocks.reshape(b, nb * BLOCK)[:, :n]


def simulate(rows, budget_kind, budgets=None, budget_scale=1.0):
    """Compound a fixed-dollar per-slate budget stream; return daily metrics."""
    dates = sorted(rows["date"].astype(str).unique())
    by = {d: g for d, g in rows.groupby(rows["date"].astype(str), sort=False)}
    w = B0
    daily = []
    staked = 0.0
    wins = 0
    bets = 0
    peak = w
    maxdd = 0.0
    for d in dates:
        g = by[d]
        if budget_kind == "controller":
            stake = B0 * float(g["f"].mean())
            weights = np.maximum(g["f"].to_numpy(float), 0.0)
            weights = weights / weights.sum() if weights.sum() > 0 else np.zeros(len(g))
        elif budget_kind == "fixed_kelly":
            stake = float(budgets[d])
            ff = np.maximum(g["ffull"].to_numpy(float), 0.0)
            weights = ff / ff.sum() if ff.sum() > 0 else np.ones(len(g)) / len(g)
        else:
            stake = float(budgets[d])
            weights = np.ones(len(g)) / len(g)
        stake = max(0.0, min(stake * budget_scale, w))
        if stake <= 0 or len(g) == 0:
            daily.append(0.0)
            continue
        amounts = stake * weights
        cost = g["cost"].to_numpy(float)
        hit = g["hit"].to_numpy(float)
        payout = g.get("payout", g["hit"]).to_numpy(float)
        profit = float(np.sum(amounts * (payout / np.maximum(cost, 1e-9) - 1.0)))
        w2 = max(0.0, w + profit)
        daily.append(math.log(max(w2, 1e-9)) - math.log(max(w, 1e-9)))
        staked += float(stake)
        wins += int(np.sum(hit > 0.5))
        bets += len(g)
        w = w2
        peak = max(peak, w)
        maxdd = max(maxdd, 1.0 - w / peak if peak else 1.0)
    daily = np.asarray(daily, float)
    profit_total = w - B0
    return dict(date=dates, daily=daily, terminal=w, elogw=float(np.mean(daily)),
                roi=float(profit_total / staked) if staked else None,
                total_staked=staked, avg_stake=float(staked / len(dates)) if dates else 0.0,
                win_rate=float(wins / bets) if bets else None, n_bets=bets,
                p_ruin=float(w <= 0), max_drawdown=float(maxdd),
                positive_compounding=bool(np.mean(daily) > 0),
                interpretation="compounds positively (E[log W] > 0)" if np.mean(daily) > 0
                else "bleeds slower (E[log W] < 0)")


def p_boot(diff, seed):
    x = np.asarray(diff, float)
    if len(x) < 1:
        return dict(ci95=[None, None], p=None)
    idx = bootstrap_indices(len(x), B_BOOT, seed)
    draws = x[idx].mean(axis=1)
    return dict(ci95=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p=float(min(1.0, 2 * min(np.mean(draws <= 0), np.mean(draws >= 0)))))


def row_frame(df, datecol, edgecol, costcol, pcol, hitcol, varcol, mode, k=None):
    d = df.copy()
    d["date"] = d[datecol].astype(str)
    d["cost"] = d[costcol].astype(float)
    d["p"] = d[pcol].astype(float)
    d["payout"] = d[hitcol].astype(float)
    d["hit"] = (d[hitcol].astype(float) > 0).astype(float)
    edge = d[edgecol].astype(float).to_numpy()
    if mode == "parlay":
        R = np.maximum(d[costcol].astype(float).to_numpy(), 1.0 + 1e-9)
        ffull = np.where(edge > 0, edge / np.maximum(R - 1.0, 1e-9), 0.0)
        edge_for_bm = d["p_combo"].astype(float).to_numpy() * R - 1.0
    else:
        ffull = np.where(edge > 0, edge / np.maximum(1.0 - d[costcol].astype(float).to_numpy(), 1e-9), 0.0)
        edge_for_bm = edge
    d["ffull"] = np.clip(np.nan_to_num(ffull), 0, 1)
    var = d[varcol].astype(float).to_numpy() if varcol in d else np.zeros(len(d))
    d["f"] = 0.25 * d["ffull"] / (1.0 + float(k or 0) * var / np.maximum(edge_for_bm ** 2, 1e-12))
    d["f"] = np.clip(np.nan_to_num(d["f"]), 0, 1)
    return d


def arm_audit(label, base, c3, pool=None, m3=False):
    """Compute C3/C4, M1, M2 and paired bootstrap deltas for one arm."""
    c3 = c3.copy()
    dates = sorted(c3["date"].astype(str).unique())
    c3_budget = {d: B0 * float(c3.loc[c3["date"].astype(str) == d, "f"].mean()) for d in dates}
    # M1 uses one fixed fractional-Kelly multiplier, fit only to turnover.
    def total_for(c):
        return sum(B0 * c * float(c3.loc[c3["date"].astype(str) == d, "ffull"].mean()) for d in dates)
    target = sum(c3_budget.values())
    denom = total_for(1.0)
    cstar = target / denom if denom > 0 else 0.0
    m1_budget = {d: B0 * cstar * float(c3.loc[c3["date"].astype(str) == d, "ffull"].mean()) for d in dates}
    m2_budget = c3_budget.copy()
    out = {}
    out["C3_or_C4"] = simulate(c3, "controller")
    out["M1_turnover_matched_constant_kelly"] = simulate(c3, "fixed_kelly", m1_budget)
    out["M2_per_slate_dollar_matched_equal_weight"] = simulate(c3, "equal", m2_budget)
    out["c_star"] = cstar
    out["target_total_staked"] = target
    out["turnover_match_error_M1"] = float(sum(m1_budget.values()) - target)
    for key in ["M1_turnover_matched_constant_kelly", "M2_per_slate_dollar_matched_equal_weight"]:
        out[key]["delta_vs_controller_elogw"] = out[key]["elogw"] - out["C3_or_C4"]["elogw"]
    if m3 and pool is not None:
        rng = np.random.default_rng(SEED + 99)
        diffs = []
        full = pool.copy()
        full["date"] = full["date"].astype(str)
        full["ask_band"] = pd.qcut(full["cost"], q=5, duplicates="drop", labels=False)
        selected_counts = c3.groupby([c3["date"].astype(str), c3["ask_band"]]).size() if "ask_band" in c3 else None
        # C4 selection fraction is retained by date and five cost bands.
        for b in range(B_RANDOM):
            chosen = []
            for (d, band), g in full.groupby(["date", "ask_band"], observed=True):
                n = len(c3[(c3["date"].astype(str) == d) & (c3["ask_band"] == band)]) if "ask_band" in c3 else 0
                if n:
                    chosen.append(g.iloc[rng.choice(len(g), size=min(n, len(g)), replace=False)])
            if not chosen:
                continue
            r = pd.concat(chosen, ignore_index=True)
            bud = {d: c3_budget.get(d, 0.0) for d in r["date"].unique()}
            sim = simulate(r, "equal", bud)
            diffs.append(sim["elogw"] - out["C3_or_C4"]["elogw"])
        out["M3_random_gate_B500"] = dict(B=B_RANDOM, mean_delta_random_minus_controller=float(np.mean(diffs)) if diffs else None,
                                           ci95=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))] if diffs else None,
                                           p=float(min(1.0, 2 * min(np.mean(np.asarray(diffs) <= 0), np.mean(np.asarray(diffs) >= 0)))) if diffs else None)
    return out


def main():
    t0 = time.time()
    m = load063()
    odds = {}
    try:
        con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
        odds["open_mode"] = "URI mode=ro; no writes"
        odds["tables"] = {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ["events", "prop_lines", "ledger", "runs"]}
        con.close()
    except Exception as e:
        odds = {"error": str(e)[:200], "open_mode": "URI mode=ro attempted"}

    oos, hist_audit, n_hist_excl = m.build_historical()
    real = (oos["ask_y"].astype(float) > oos["fair_y"].astype(float) + 1e-9) & ~oos["price_source"].astype(str).isin(["translated_main_fair", "kalshi_ask"])
    oos = oos[real].copy()
    f3pre, f3sigpre, f3cov, n_f3_excl = m.build_f3()
    f3 = m.pair_f3(f3pre, f3pre)
    f3sig = m.pair_f3(f3pre, f3sigpre)
    f3sig = f3sig[np.isfinite(f3sig["sigma_model"].astype(float))].copy()
    cut = float(m.derive_h29_cut()["cut_median"])
    v2 = m.v2_universe(oos, 3, cut)
    v3 = m.v3_universe(oos, 6, "hedge", 0.05, json.loads((ROOT / "data/dabble_payouts.json").read_text()))
    # Reconstruct the exact SLQ-063 intervention pools.
    a2 = row_frame(v2, "date", "edge", "cost", "p_combo", "hit", "sigma2_mean", "parlay", 2.0)
    a3k5 = row_frame(v3, "date", "edge", "ev_mult", "p_combo", "realized_mult", "sigma2_mean", "parlay", 5.0)
    a3k2 = row_frame(v3, "date", "edge", "ev_mult", "p_combo", "realized_mult", "sigma2_mean", "parlay", 2.0)
    f3full = m.v1_universe(f3sig)
    gate = float(np.nanpercentile(f3sig["sigma_model"].astype(float), 25))
    c4 = f3full[f3full["sigma_model"].astype(float) <= gate].copy()
    a4 = row_frame(c4, "date", "sel_edge", "sel_cost", "sel_p", "sel_hit", "sel_sigma2", "binary")
    # Random-gate needs the pre-gate candidate pool and stable ask bands.
    pool4 = row_frame(f3full, "date", "sel_edge", "sel_cost", "sel_p", "sel_hit", "sel_sigma2", "binary")
    a4["ask_band"] = pd.qcut(a4["cost"], q=5, duplicates="drop", labels=False)
    pool4["ask_band"] = pd.qcut(pool4["cost"], q=5, duplicates="drop", labels=False)
    cells = {
        "V2_K3_C3_k2.0": arm_audit("V2_K3_C3_k2.0", v2, a2),
        "V3_hedge_n6_shade5pct_C3_k5.0": arm_audit("V3_hedge_n6_shade5pct_C3_k5.0", v3, a3k5),
        "V3_hedge_n6_shade5pct_C3_k2.0": arm_audit("V3_hedge_n6_shade5pct_C3_k2.0", v3, a3k2),
        "F3_V1_C4": arm_audit("F3_V1_C4", f3sig, a4, pool4, m3=True),
    }
    # Paired circular block tests are calculated on the controller/M2 daily paths.
    tests = []
    for label, cell in cells.items():
        base = cell["C3_or_C4"]
        for control in ["M1_turnover_matched_constant_kelly", "M2_per_slate_dollar_matched_equal_weight"]:
            x = np.asarray(base["daily"]) - np.asarray(cell[control]["daily"])
            bt = p_boot(x, SEED + len(tests))
            tests.append(dict(cell=label, contrast=f"controller_minus_{control}", estimate=float(x.mean()), **bt))
    # Mandatory maker simulator diagnostic: it is never used for a maker ROI claim.
    maker = {"claim": False, "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet"}
    try:
        spec = importlib.util.spec_from_file_location("mfs", HERE / "maker_fill_simulator.py")
        mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
        sdf = mm.standardize_shadow_cache(HERE / "fbq404_work/shadow_sim.parquet")
        maker["fill_conditional"] = sane(mm.cell_stats(sdf, "L_bid", "fill_bid", B=1000, seed=SEED + 1))
        maker["n_rows"] = len(sdf); maker["n_dates"] = int(sdf["slate_date"].nunique())
    except Exception as e:
        maker["error"] = str(e)[:200]
    all_p = np.array([x["p"] for x in tests if x["p"] is not None])
    order = np.argsort(all_p) if len(all_p) else []
    q = np.full(len(all_p), np.nan); h = np.full(len(all_p), np.nan)
    if len(all_p):
        qv = np.minimum.accumulate((all_p[order] * len(all_p) / (np.arange(len(all_p)) + 1))[::-1])[::-1]
        q[order] = np.minimum(qv, 1); hv = np.maximum.accumulate(np.minimum(1, all_p[order] * (len(all_p) - np.arange(len(all_p))))); h[order] = hv
    for i, x in enumerate(tests):
        x["q_bh"] = float(q[i]) if i < len(q) else None; x["p_holm"] = float(h[i]) if i < len(h) else None
    f3_result = cells["F3_V1_C4"]["C3_or_C4"]
    positive = sum(v["C3_or_C4"]["positive_compounding"] for v in cells.values())
    # F3 is the forward deployment gate: six selected dates and negative absolute
    # E[log W] cannot support deployment, even when historical sleeves compound.
    verdict = "HOLD" if len(f3_result["date"]) < 14 or not f3_result["positive_compounding"] else "DEPLOYABLE FIX"
    out = dict(study="SLQ-064", title="Forensic volume-matched audit of SLQ-063 epistemic-discounted Kelly controllers",
               generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), runtime_seconds=round(time.time()-t0, 1), seed=SEED,
               research_only=True, verdict={"label": verdict, "confidence": "moderate", "strongest_counterargument_tested": True},
               guardrails={"no_synthetic_ask_roi": True, "translated_main_fair_roi_rows": 0, "et_join": "America/New_York from game_start_utc", "nov28_29_excluded": True,
                           "taker_fee": "ceil(0.07*p*(1-p)*100)/100", "maker_roi_claim": False, "sqlite": "odds_hist.db URI mode=ro only", "B_boot": B_BOOT, "block_days": BLOCK, "B_random_gate": B_RANDOM},
               metadata={"train_seasons":["2024-25"], "test_seasons":["2024-25","2025-26","F3-Dec-2026"], "n_excl_nov2829": int(n_hist_excl+n_f3_excl),
                         "historical_date_min": str(oos.date.min()), "historical_date_max": str(oos.date.max()), "historical_n_days": int(oos.date.nunique()), "historical_n": len(oos),
                         "f3_date_min": f3.date.min(), "f3_date_max": f3.date.max(), "f3_n_days": int(f3.date.nunique()), "f3_n": len(f3), "f3_full_coverage_gate": bool(f3cov.get("full_f3_coverage_gate")),
                         "too_short_rule": "any arm n_days < 14 is TOO SHORT", "bankroll_for_turnover": B0},
               data_sources={"historical":"fs_parlay_scored_{nfl,ncaab,nhl}.parquet real-vig ask/fair", "f3":"quote_time_log + results.jsonl real Kalshi asks", "maker":"fbq404_work/shadow_sim.parquet + maker_fill_simulator.py", "sqlite_audit": odds},
               cells=sane(cells), paired_tests=sane(tests), maker_diagnostic=sane(maker), notes=["M1 is matched on exact fold total dollar turnover; M2 uses exact per-slate budgets.", "M3 random gate is 500 within-date five-ask-band permutations.", "Absolute E[log W] and ROI are reported per arm; negative E[log W] is bleed compression, not alpha."])
    OUT.write_text(json.dumps(sane(out), indent=1))
    lines = [f"# {out['title']}", "", f"**Verdict: {verdict} (moderate confidence).** The strongest counterargument was tested with exact turnover-matched M1/M2 controls.",
             f"Historical coverage: {len(oos)} real-vig legs over {oos.date.nunique()} ET dates; F3: {len(f3)} real-Kalshi-ask legs over {f3.date.nunique()} ET dates; Nov-28/29 excluded.",
             "All controller results below are absolute dollar-budget compounding results; E[log W] < 0 means bleed compression, not positive alpha.", "", "## Results", ""]
    for label, cell in cells.items():
        lines.append(f"### {label}")
        for name in ["C3_or_C4", "M1_turnover_matched_constant_kelly", "M2_per_slate_dollar_matched_equal_weight"]:
            r = cell[name]; lines.append(f"- {name}: E[log W]/slate={r['elogw']:.6g}; ROI={100*r['roi'] if r['roi'] is not None else None:.4g}%; staked=${r['total_staked']:.2f}; avg/slate=${r['avg_stake']:.2f}; win={r['win_rate']}; P(ruin)={r['p_ruin']}; {r['interpretation']}; n_days={len(r['date'])}{' TOO SHORT' if len(r['date'])<14 else ''}.")
        if "M3_random_gate_B500" in cell: lines.append(f"- M3 random gate B=500: mean random-minus-controller E[log W] delta={cell['M3_random_gate_B500']['mean_delta_random_minus_controller']}; CI95={cell['M3_random_gate_B500']['ci95']}.")
    lines += ["", "## Multiplicity and Maker Guard", f"- Paired circular {BLOCK}-day bootstrap B={B_BOOT}; BH and Holm were applied across {len(tests)} audit contrasts.", f"- Maker simulator ran on shadow_sim.parquet; claim=false. Diagnostic: `{json.dumps(sane(maker), separators=(',', ':'))}`", "", "Reproduce with `python3 research/freebuff_runs/slq064_slq063_epistemic_kelly_volume_matched_bleed_compression_audit.py`.\n"]
    MD.write_text("\n".join(lines))
    if MASTER.exists() and "SLQ-064" not in MASTER.read_text():
        MASTER.open("a").write("\n## SLQ-064 — volume-matched audit\n- Verdict: **" + verdict + "** (moderate confidence); exact M1/M2 turnover controls test whether SLQ-063 gains are only stake-shrinkage.\n- Historical real-vig coverage: " + str(len(oos)) + " legs / " + str(oos.date.nunique()) + " ET dates; F3 real Kalshi asks: " + str(len(f3)) + " legs / " + str(f3.date.nunique()) + " ET dates.\n- Absolute E[log W], post-fee ROI, dollar turnover, win rate, and ruin are reported for all four named cells and matched controls.\n- Negative E[log W] is explicitly classified as bleed compression, never positive alpha; no synthetic-ask or maker ROI claim is made.\n- Paired circular 5-day B=2000 bootstrap, BH/Holm, and B=500 random-gate controls are in `research/freebuff_runs/slq064_slq063_epistemic_kelly_volume_matched_bleed_compression_audit.md`.\n")
    print(json.dumps({"study":"SLQ-064", "verdict":verdict, "cells":len(cells), "tests":len(tests), "historical_n":len(oos), "f3_n":len(f3)}, separators=(",", ":")))


if __name__ == "__main__":
    main()
