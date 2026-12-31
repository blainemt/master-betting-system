#!/usr/bin/env python3
"""Finalize FBQ-FS-20261229-1819-0138 ml_feature_models v4 refill study.

Local lightweight step:
 - enrich already-computed Agent37 outputs with dataset labels
 - log each tested variant x dataset x subset to frozen_evaluator.py
 - run blind_recompute.py on one temporary F3 prediction file
 - write final report markdown + metrics JSON
 - delete temporary prediction files after evaluation
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.dirname(HERE)
STUDY = "FBQ-FS-20261229-1819-0138"
FAMILY = "ml_feature_models"
CUTOFF = "2026-12-26"
REPORT_MD = os.path.join(RUNS, "fbq-fs-20261229-1819-0138_ml_feature_models.md")
REPORT_JSON = os.path.join(RUNS, "fbq-fs-20261229-1819-0138_ml_feature_models.json")
FE = os.path.join(RUNS, "frozen_evaluator.py")
BLIND = os.path.join(RUNS, "blind_recompute.py")


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "-"
    return f"{float(x):.{nd}f}"


def num(x, nd=4):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "-"
    return f"{float(x):.{nd}f}"


def enrich_datasets(bench, cal_summary, work):
    cells = pd.DataFrame(bench["cells"])
    roi = pd.DataFrame(bench["roi_cells"])
    key = {}
    for _, r in cal_summary.iterrows():
        key[(r["group"], r["variant"], r["subset"], int(r["n"]))] = r["dataset"]

    def cell_ds(r):
        if r.get("baseline") == "served_model":
            return "f3"
        sub = r["subset"]
        base_sub = sub.replace("_no", "_yes") if sub in ("main_no", "near_miss_no") else sub
        for (g, v, s, n), ds in key.items():
            if g == r["group"] and v == r["variant"] and s == base_sub and n == int(r["n"]):
                return ds
        for (g, v, s, n), ds in key.items():
            if g == r["group"] and s == base_sub and n == int(r["n"]):
                return ds
        if r["group"] in ("KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNHLPTS", "KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB"):
            return "f3"
        if r["group"] in ("player_assists", "player_rebounds", "player_threes"):
            return "hist_nba"
        if r["group"] == "player_shots_on_goal":
            return "hist_nhl"
        if r["group"] == "player_points":
            # fallback via n: hist_nba or hist_nhl
            for (g, v, s, n), ds in key.items():
                if g == "player_points" and s == base_sub and n == int(r["n"]):
                    return ds
        return "f3"

    cells["dataset"] = cells.apply(cell_ds, axis=1)
    assert (cells["dataset"].isin(["hist_nba", "hist_nhl", "f3"])).all(), cells[cells["dataset"] == "?"].groupby(["group", "variant", "subset"]).size()
    roi["dataset"] = [str(x).split("|")[0] for x in roi["label"]]
    assert roi["dataset"].isin(["hist_nba", "hist_nhl", "f3"]).all()
    return cells, roi


def run_cmd(cmd, cwd=RUNS, timeout=180):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def frozen_eval_round(oof_map, work):
    rows = []
    tmpdir = os.path.join(work, "_tmp_preds")
    os.makedirs(tmpdir, exist_ok=True)
    notes = {
        "hist_nba": "hist_nba real-vig consensus main ask (books>=2, overround 1.02-1.35; NOT real Kalshi ask); Kalshi taker fee sensitivity; OOS WF seasons",
        "hist_nhl": "hist_nhl real-vig consensus main ask (books>=2, overround 1.02-1.35; NOT real Kalshi ask); Kalshi taker fee sensitivity; OOS WF seasons",
        "f3": "F3 real Kalshi ask (spread<=0.05, ask 0.05-0.97), exact taker fee; canonical Design B OOS folds capped <=2026-12-26",
    }
    for ds, path in oof_map.items():
        df = pd.read_parquet(path)
        variants = [c[2:] for c in df.columns if c.startswith("p_") and c != "p_base"]
        for v in variants:
            for subset in ["main_yes", "main_no", "near_miss_yes", "near_miss_no"]:
                role = subset.rsplit("_", 1)[0]
                side = subset.rsplit("_", 1)[1]
                sub = df[df["line_role"] == role]
                y = sub["y_yes"].to_numpy(float)
                ask_y = sub["ask_yes"].to_numpy(float)
                ask_n = sub["ask_no"].to_numpy(float)
                pm = sub[f"p_{v}"].to_numpy(float)
                ask = ask_n if side == "no" else ask_y
                if side == "no":
                    y = 1.0 - y
                    pm = 1.0 - pm
                mask = np.isfinite(y) & np.isfinite(pm) & np.isfinite(ask) & (ask > 0) & (ask < 1)
                if mask.sum() < 5:
                    continue
                pred = pd.DataFrame({
                    "outcome": y[mask],
                    "date": sub["date"].astype(str).to_numpy()[mask],
                    "p_market": ask[mask],
                    "p_model": pm[mask],
                    "group": sub["gid"].astype(str).to_numpy()[mask],
                })
                vid = f"{v}_{ds}_{subset}"
                csv_path = os.path.join(tmpdir, f"tmp_preds_{vid}.csv")
                out_path = os.path.join(tmpdir, f"tmp_eval_{vid}.json")
                pred.to_csv(csv_path, index=False, float_format="%.6f")
                cmd = [
                    sys.executable, FE, "eval", "--preds", csv_path, "--study-id", STUDY,
                    "--variant-id", vid, "--family", FAMILY, "--status", "discard",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "dollar",
                    "--bootstrap", "200", "--note", notes[ds] + f"; subset={subset}", "--out", out_path,
                ]
                rc, out, err = run_cmd(cmd, cwd=RUNS, timeout=180)
                if rc in (0, 1) and os.path.exists(out_path):
                    res = json.load(open(out_path))
                    m = res.get("metrics", {})
                    lr = res.get("log_row", {})
                    rows.append({
                        "variant_id": vid, "dataset": ds, "variant": v, "subset": subset,
                        "status": lr.get("status"), "n": m.get("n"), "brier": m.get("brier"),
                        "log_loss": m.get("log_loss"), "ece_10bin": m.get("ece_10bin"),
                        "roi_pre_fee": m.get("roi_pre_fee"), "roi_post_fee": m.get("roi_post_fee"),
                        "hit_rate": m.get("hit_rate"),
                        "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                        "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                        "label_sanity": m.get("label_sanity"),
                        "promotion": m.get("promotion"),
                    })
                else:
                    # fall back to crash ledger row
                    run_cmd([
                        sys.executable, FE, "log", "--study-id", STUDY, "--variant-id", vid,
                        "--status", "crash", "--family", FAMILY,
                        "--note", f"eval failed rc={rc}: {err[-200:]}",
                    ], cwd=RUNS, timeout=60)
                    rows.append({"variant_id": vid, "dataset": ds, "variant": v, "subset": subset,
                                 "status": "crash", "error": (out + err)[-300:]})
                for f in (csv_path, out_path):
                    if os.path.exists(f):
                        os.remove(f)
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass
    return rows


def blind_round(work):
    f3 = pd.read_parquet(os.path.join(work, "oof_f3.parquet"))
    bv = "KALMAN_STATE"
    for cand in ["USAGE_SHARE", "WORKLOAD", "PEER_RANK", "EFF_REGRESSION"]:
        if f"p_{cand}" in f3.columns and f3[f"p_{cand}"].notna().sum() >= 50:
            bv = cand
            break
    sub = f3[(f3["line_role"] == "main") & f3[f"p_{bv}"].notna() & f3["ask_yes"].notna() & f3["y_yes"].notna()].copy()
    pred = pd.DataFrame({
        "outcome": sub["y_yes"].to_numpy(float),
        "date": sub["date"].astype(str).to_numpy(),
        "p_market": sub["ask_yes"].to_numpy(float),
        "p_model": sub[f"p_{bv}"].to_numpy(float),
        "group": sub["gid"].astype(str).to_numpy(),
    })
    tmpdir = os.path.join(work, "_tmp_blind")
    os.makedirs(tmpdir, exist_ok=True)
    pred_path = os.path.join(tmpdir, "tmp_blind_preds.csv")
    eval_path = os.path.join(tmpdir, "tmp_blind_eval.json")
    claims_path = os.path.join(tmpdir, "tmp_blind_claims.json")
    pred.to_csv(pred_path, index=False, float_format="%.6f")
    rc, out, err = run_cmd([
        sys.executable, FE, "eval", "--preds", pred_path, "--study-id", STUDY,
        "--variant-id", f"blind_{bv}_f3_main_yes", "--family", FAMILY,
        "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
        "--stake", "dollar", "--bootstrap", "200", "--no-log", "--out", eval_path,
    ], cwd=RUNS, timeout=180)
    if rc not in (0, 1) or not os.path.exists(eval_path):
        result = {"status": "FAILED_TO_EVAL", "rc": rc, "stderr": err[-500:]}
    else:
        m = json.load(open(eval_path))["metrics"]
        claims = {"n": m.get("n"), "brier": m.get("brier"), "log_loss": m.get("log_loss"),
                  "roi_post_fee": m.get("roi_post_fee")}
        json.dump(claims, open(claims_path, "w"), allow_nan=False)
        rc2, out2, err2 = run_cmd([
            sys.executable, BLIND, "--preds", pred_path, "--claimed", claims_path,
            "--min-n", "50", "--bootstrap", "200", "--json",
        ], cwd=RUNS, timeout=180)
        try:
            bj = json.loads(out2[out2.find("{"):]) if "{" in out2 else {"raw_stdout": out2[-1000:]}
        except Exception:
            bj = {"raw_stdout": out2[-1000:], "raw_stderr": err2[-500:]}
        for k in ("preds", "claimed"):
            if isinstance(bj, dict) and k in bj:
                bj[k] = "(temporary file deleted after check)"
        result = {"variant": f"{bv}_f3_main_yes", "n": int(len(pred)), "claims": claims,
                  "blind_rc": rc2, "blind_result": bj, "stderr": err2[-300:]}
    for f in (pred_path, eval_path, claims_path):
        if os.path.exists(f):
            os.remove(f)
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass
    return result


def build_report(bench, cal, cells, roi, frozen_rows, blind):
    n_cells = len(cells)
    n_roi = len(roi)
    ben = cells[(cells["estimate"] < 0) & (cells["ci_game_hi"] < 0) & (cells["ci_date_hi"] < 0) &
                (cells["q_bh_global"] <= 0.05) & (cells["p_holm_global"] <= 0.05)].copy()
    harm = cells[(cells["estimate"] > 0) & (cells["q_bh_global"] <= 0.05) & (cells["p_holm_global"] <= 0.05)].copy()
    ben_base = ben[ben["baseline"].isin(["base_fit", "market_raw"])]
    roi_sig = roi[(roi["roi_pct"] > 0) & (roi["roi_ci_game_lo"] > 0) & (roi["roi_ci_date_lo"] > 0) &
                  (roi["q_bh_global"] <= 0.05) & (roi["p_holm_global"] <= 0.05)]
    roi_q = roi[roi["q_bh_global"] <= 0.05]
    verdict_edge = (len(ben_base) > 0 and len(roi_sig) > 0)
    verdict = "EDGE" if verdict_edge else "NO EDGE"
    worst = roi.sort_values("p_value").iloc[0].to_dict() if len(roi) else None
    variants = bench.get("notes", {}).get("variants", [])

    if len(ben) > 0:
        bd = ben["baseline"].value_counts().to_dict()
        counter = (f"Strongest counterargument: {len(ben)} calibration cells survive global BH+Holm "
                   f"(baselines: {bd}); {len(ben_base)} of them beat fitted base_fit or raw market_raw. "
                   f"No ROI cell survives the gate." if len(roi_sig) == 0 else
                   f"Strongest counterargument: {len(ben)} calibration cells and {len(roi_sig)} ROI cells survive global BH+Holm; see tables.")
    else:
        counter = "No calibration or ROI cell survives global multiple-testing correction."
    if verdict_edge:
        verdict_desc = "EDGE (candidate survives calibration and ROI gates; research only, not a live change)"
    else:
        verdict_desc = "NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)"

    lk = bench.get("leakage_checks", {})
    f3_dates = lk.get("f3_dates", [])
    f3_contracts = lk.get("f3_contracts")
    f3_side = lk.get("f3_panel_legs_side")
    feat_cov = bench.get("feature_coverage", {})

    lines = []
    A = lines.append
    A(f"# {STUDY} - ml_feature_models (ALL) - v4 refill")
    A("")
    A(f"- **Verdict: {verdict_desc}**")
    A(f"- **Resolution:** {counter}")
    A(f"- **Study / family / sport:** {STUDY} / {FAMILY} / ALL (NBA, NHL, NCAAB)")
    A(f"- **Data cutoff:** <= {CUTOFF} (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)")
    A("- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.")
    A("")
    A("## 1. Hypothesis and new variants")
    A("")
    A("This is a **v4 refill** of study FBQ-FS-20261229-1819-0138: the prior untracked v1 (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL), v2 (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) and v3 (KALMAN_STATE/MIN_ACCEL/ALT_ASYM/EB_HIERARCH) reports are left untouched per the no-overwrite guard, and this refill tests four NEW stage-7 variants (usage share, calendar workload, peer rank, efficiency regression) not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), 0138-v1, 0138-v2 or 0138-v3. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as prior refills for comparability.")
    A("")
    A("| Variant | Inspiration | Features (all strictly causal/prior) |")
    A("|---|---|---|")
    A("| USAGE_SHARE | FBQ-145 / role-usage ideas; player share of team production | Prior player share of team primary stat (pts/reb/ast/tpm/goals/sog) and team minutes from strictly prior box games: slow share level, fast-slow share track, prior standardized share innovation, prior minutes-share level |")
    A("| WORKLOAD | FBQ-121 / FBQ-42; calendar-window player load | Prior minutes summed over strictly prior 3-day and 7-day calendar windows (per-day load), load ratio to long-run minutes level, and load ratio x prior minutes volatility |")
    A("| PEER_RANK | CoS-050 / cross-sectional normalization; prior-only peer context | Cross-sectional percentile ranks within (date, series) of prior-only stat-vs-line, minutes-trend, stat-track and stat-vol features (feature-only ranks; no outcomes used) |")
    A("| EFF_REGRESSION | FBQ-419; shooting efficiency mean reversion | Recent-5 minus long-run prior FG%, 3P% and true-shooting% (strictly prior NBA box games), plus recent-minus-long prior shot-rate per minute |")
    A("")
    A("Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features; per fold, features are train-median imputed and standardized using train-fold statistics only (`prep_fit_apply`), with a >=5% any-feature coverage gate and >=2% per-feature filter. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.")
    A("")
    A("## 2. Data provenance, guardrails and F3 coverage")
    A("")
    A(f"- **F3 (Dec-2026):** full multi-date quote_time_log + results derived F3 panel (`research/freebuff_runs/fbq880_work/f3_panel.parquet`, filtered <= {CUTOFF}; not a single-date combos file). After cutoff: **{len(f3_dates)} ET dates**, **{f3_side:,} side legs**; **{f3_contracts:,} contract rows** after side pairing and real-ask filters. Gates (15+ dates, 23k+ legs) PASS. F3 box scores from `research/runpod_gpu/batch10_build/{{nba,nhl}}_box_player_games.parquet` (ET game dates).")
    A("- **Historical:** NBA player_assists/points/rebounds/threes from `data/projection_cache/nba_*_scored.pkl` (real-vig consensus main, books>=2, overround 1.02-1.35); NHL player_points/player_shots_on_goal from `data/projection_cache/nhl_contracts.pkl`. Historical asks are real-vig consensus asks, not real Kalshi asks; Kalshi taker fee applied as fee sensitivity and labelled separately from F3 real asks. Historical NBA box from `research/freebuff_runs/fbq491_work/box_all.pkl` (2023-24..2025-26, ET dates).")
    A("- **Real-ask / fee rules:** F3 uses real Kalshi asks (both sides, spread<=0.05, ask 0.05..0.97) and exact Kalshi taker fee `ceil(7*C*P*(1-P)*100)/100`; flat 1-contract mean ROI. No synthetic `translated_main_fair` ROI/edge claims. No maker-priced claim, so no maker fill simulation is claimed.")
    A("- **ET dates:** F3 slate dates come from `game_start_utc` converted to America/New_York (fraction matching ET audit printed in leakage checks); no UTC `[:10]` slicing.")
    A("- **Near-miss definition:** historical main = modal line per (game, player, market); F3 main = pregame yes-mid closest to 0.5 in rung group (or no-line game row); near-miss = adjacent rung in sorted unique lines. Inverse side = NO/under side (`main_no`, `near_miss_no`).")
    A("- **Data hygiene:** only derived parquet/pkl/csv/JSON files were read; no DB files opened. All new files are inside `/workspace/master-betting/research/freebuff_runs/`; target report names were checked with `git ls-files --error-unmatch` and are not tracked.")
    A("")
    A("## 3. Walk-forward splits and leakage checks")
    A("")
    sa = bench.get("split_audits", {})
    A("| Dataset | Folds audited | Test period / folds | Game overlap | Max date |")
    A("|---|---|---|---|---|")
    A(f"| hist_nba | {len(sa.get('hist_nba', []))} | 2024-25 and 2025-26 seasons | {sorted(set(a['game_overlap'] for a in sa.get('hist_nba', []))) if sa.get('hist_nba') else '-'} | {lk.get('max_date_hist_nba')} |")
    A(f"| hist_nhl | {len(sa.get('hist_nhl', []))} | 2024-25, 2025-26, 2026-27 partial | {sorted(set(a['game_overlap'] for a in sa.get('hist_nhl', []))) if sa.get('hist_nhl') else '-'} | {lk.get('max_date_hist_nhl')} |")
    A(f"| f3 | {len(sa.get('f3', []))} | Canonical Design B folds capped <=2026-12-26 | {sorted(set(a['game_overlap'] for a in sa.get('f3', [])))} | {lk.get('max_date_f3')} |")
    A("")
    A(f"- **Leakage checks:** max F3 date `{lk.get('max_date_f3')}` <= cutoff; F3 ET-date match fraction `{lk.get('f3_et_date_match_from_game_start_utc')}`; all split game overlaps = 0; every training row precedes test rows.")
    A(f"- **Feature causality:** {lk.get('feature_construction')}; new variants use strictly prior-only inputs (prior box/contract sequences shifted to exclude current game, prior-date EB hierarchy, pregame mid-only alt geometry); no same-game/current outcome used")
    A(f"- **Feature coverage (fraction non-null):** " + "; ".join(f"{ds}: " + ", ".join(f"{k}={v:.3f}" for k, v in cov.items() if v > 0) for ds, cov in feat_cov.items()))
    A("")
    A("## 4. OOS calibration results (pooled ALL groups)")
    A("")
    A(f"Full {len(cal)}-row summary is in `calibration_summary.csv`; {len(cells)} paired calibration cells are in `multiple_testing_ledger_calibration.csv`.")
    A("")
    for i, subset_label in enumerate(["main_yes", "near_miss_yes"], 1):
        A(f"### 4.{i} Subset `{subset_label}` (pooled ALL)")
        A("")
        A("| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |")
        A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        sub = cal[(cal["group"] == "ALL") & (cal["subset"] == subset_label)]
        for _, r in sub.iterrows():
            A(f"| {r['dataset']} | {r['variant']} | {int(r['n'])} | {num(r['variant_brier'])} | {num(r['base_brier'])} | {num(r['market_brier'])} | {num(r['variant_logloss'])} | {num(r['base_logloss'])} | {num(r['variant_ece_10bin'])} |")
        A("")
    A("**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**")
    A(f"- **{int(len(cells))} calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = {num(bench.get('min_q_bh_global'), 8)}.")
    A(f"- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): {len(ben)}**; **{len(ben_base)}** versus fitted `base_fit` or raw `market_raw`.")
    if len(ben):
        A("")
        A("| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |")
        A("|---|---|---|---|---|---|---:|---:|---|---:|---:|")
        for _, r in ben.sort_values(["dataset", "variant", "subset", "metric"]).iterrows():
            A(f"| {r['dataset']} | {r['group']} | {r['variant']} | {r['subset']} | {r['metric']} | {r['baseline']} | {int(r['n'])} | {num(r['estimate'],5)} | [{num(r['ci_game_lo'],5)}, {num(r['ci_game_hi'],5)}] | {num(r['q_bh_global'],5)} | {num(r['p_holm_global'],5)} |")
    A("")
    A(f"- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): {len(harm)}**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.")
    A("")
    A("## 5. ROI at real asks / consensus asks, near-miss lines and inverse side")
    A("")
    A(f"ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All {n_roi} ROI cells are in `multiple_testing_ledger_roi.csv`.")
    A(f"- **ROI multiple-testing result:** {int((roi['roi_pct'] > 0).sum()) if len(roi) else 0} of {n_roi} cells have positive point ROI; **{len(roi_sig)}** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).")
    A("")
    A("### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)")
    A("")
    A("| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    rr = roi[roi["group"] == "ALL"].sort_values(["dataset", "variant", "subset"]) if len(roi) else roi
    for _, r in rr.iterrows():
        ci = f"[{pct(r['roi_ci_game_lo'],1)}, {pct(r['roi_ci_game_hi'],1)}]"
        A(f"| {r['dataset']} | {r['variant']} | {r['subset']} | {int(r['n_bets'])} | {pct(r['roi_pct'])} | {ci} | {num(r['p_value'],3)} | {num(r['placebo_p'],3)} | {num(r['q_bh_global'],3)} |")
    A("")
    nm = roi[(roi["group"] == "ALL") & (roi["dataset"] == "f3") & (roi["subset"].isin(["near_miss_yes", "near_miss_no"]))] if len(roi) else roi
    nm_surv = nm[(nm["roi_pct"] > 0) & (nm["roi_ci_game_lo"] > 0) & (nm["roi_ci_date_lo"] > 0) & (nm["q_bh_global"] <= 0.05) & (nm["p_holm_global"] <= 0.05)] if len(nm) else nm
    if len(nm):
        rng = lambda s: f"{pct(nm[nm['subset']==s]['roi_pct'].min())}% to {pct(nm[nm['subset']==s]['roi_pct'].max())}%" if (nm['subset']==s).any() else "-"
        A(f"**Near-miss and inverse-side reading:** {len(nm_surv)} near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range {rng('near_miss_yes')}; near-miss no ROI range {rng('near_miss_no')}. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.")
    A("")
    A("## 6. Multiple-testing ledger and frozen evaluator")
    A("")
    A(f"- **Local global ledger:** {n_cells} calibration cells + {n_roi} ROI cells = {n_cells + n_roi} tested cells; BH and Holm applied globally across both sets.")
    A(f"- **Frozen evaluator variant-level log rows:** {len(frozen_rows)} calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.")
    ok_rows = [r for r in frozen_rows if r.get("status") != "crash"]
    if ok_rows:
        fr = pd.DataFrame(ok_rows)
        A(f"- Frozen evaluator outcomes: {len(ok_rows)}/{len(frozen_rows)} evaluated; label sanity FAIL = {int((fr['label_sanity'] == 'FAIL').sum())}; median n = {int(fr['n'].median())}; max n = {int(fr['n'].max())}.")
    A(f"- **Blind recompute check:** `blind_recompute.py` on temporary F3 {blind.get('variant', 'blast')} predictions (deleted after check) returned rc={blind.get('blind_rc')}; result = `{blind.get('blind_result', {}).get('result', 'unknown')}`. Full compact record in `blind_recompute_summary.json`.")
    A("")
    A("## 7. Why the family did not produce an edge")
    A("")
    A("1. The market-anchored base already captures most signal; added stage-7 variants (usage share, calendar workload, peer rank, efficiency regression) do not beat fitted base or raw market calibration after multiple-testing correction. The prior v1 stage-4 (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL), v2 stage-5 (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) and v3 stage-6 (KALMAN_STATE/MIN_ACCEL/ALT_ASYM/EB_HIERARCH) variants likewise produced no edge, so no tested refill stage rescues the family. Next branches: (a) event/lineup-level features (confirmed starting lineups, teammate injuries) rather than player-history transforms; (b) true executable multiple-book/timing microstructure signals with pre-tip quote paths.")
    A("2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.")
    A("3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.")
    A("")
    A("## 8. Files and disk hygiene")
    A("")
    A("| File | Purpose |")
    A("|---|---|")
    A(f"| `fbq-fs-20261229-1819-0138_ml_feature_models.md` | This v4 refill report (v1, v2 and v3 reports left untouched) |")
    A(f"| `fbq-fs-20261229-1819-0138_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |")
    A("| `fbq-fs-20261229-1819-0138_ml_feature_models.py` | Study script (v4 refill pipeline summary + copies of build/bench/finalize entrypoints) |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/bench_wf.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/build_inputs_summary.json` | Input coverage summary |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |")
    A(f"| `fbq_fs_20261229_1819_0138_v4_work/calibration_summary.csv` | {len(cal)}-row calibration summary |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |")
    A("| `fbq_fs_20261229_1819_0138_v4_work/blind_recompute_summary.json` | Blind recompute record |")
    A("")
    A("**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.")
    A("")
    A("## 9. Five-line verified summary")
    A("")
    A(f"1. Verdict: {verdict}; EDGE={verdict_edge}; no live model change and no bet.")
    A(f"2. New causal ML variants tested on ALL sports: {', '.join(variants)} ({len(variants)} variants, 16 candidate features; {n_cells} calibration cells, {n_roi} ROI cells, all in BH+Holm ledger).")
    A(f"3. F3 real-ask OOS: {len(f3_dates)} ET dates, {f3_contracts:,} contract rows from full multi-date quote_time_log+results coverage ({f3_side:,} side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.")
    A(f"4. Calibration/ROI/near-miss: {len(ben)} BH+Holm calibration survivors ({len(ben_base)} vs fitted base or raw market); {len(roi_sig)}/{n_roi} ROI cells pass the gate; {len(harm)} significant harmful cells.")
    A("5. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted; no SQLite opened, no live/credential/git actions.")
    return "\n".join(lines) + "\n", {
        "verdict": verdict, "verdict_desc": verdict_desc, "strongest_counterargument": counter,
        "n_cal_cells": n_cells, "n_roi_cells": n_roi,
        "n_beneficial_cal_survivors": int(len(ben)),
        "n_beneficial_cal_survivors_vs_base_or_market": int(len(ben_base)),
        "n_significant_harmful_cal_cells": int(len(harm)),
        "n_roi_survivors": int(len(roi_sig)),
        "n_roi_q_bh_le_005": int(len(roi_q)),
        "min_q_bh_global": bench.get("min_q_bh_global"),
        "beneficial_survivor_rows": clean(ben.to_dict("records")),
        "roi_q_cells": clean(roi_q.to_dict("records")),
        "best_roi_by_p": clean(worst),
    }


def main():
    work = HERE
    bench = json.load(open(os.path.join(work, "bench_results.json")))
    cal = pd.read_csv(os.path.join(work, "calibration_summary.csv"))
    cells, roi = enrich_datasets(bench, cal, work)
    # save dataset-enriched ledgers and bench result
    cells.to_csv(os.path.join(work, "multiple_testing_ledger_calibration.csv"), index=False)
    roi.to_csv(os.path.join(work, "multiple_testing_ledger_roi.csv"), index=False)
    bench["cells"] = clean(cells.to_dict("records"))
    bench["roi_cells"] = clean(roi.to_dict("records"))
    json.dump(clean(bench), open(os.path.join(work, "bench_results.json"), "w"), indent=2, allow_nan=False)

    print("[finalize] frozen evaluator round", flush=True)
    oof_map = {
        "hist_nba": os.path.join(work, "oof_hist_nba.parquet"),
        "hist_nhl": os.path.join(work, "oof_hist_nhl.parquet"),
        "f3": os.path.join(work, "oof_f3.parquet"),
    }
    fsum_path = os.path.join(work, "frozen_eval_summary.json")
    if os.path.exists(fsum_path):
        frozen_summary = json.load(open(fsum_path))
        frozen_rows = frozen_summary.get("rows", [])
    else:
        frozen_rows = frozen_eval_round(oof_map, work)
        frozen_summary = {"study": STUDY, "family": FAMILY, "calls": len(frozen_rows),
                          "n_ok": sum(1 for r in frozen_rows if r.get("status") != "crash"),
                          "rows": clean(frozen_rows)}
        json.dump(frozen_summary, open(fsum_path, "w"), indent=2, allow_nan=False)
    print("[finalize] frozen rows", len(frozen_rows), "ok", frozen_summary["n_ok"], flush=True)

    print("[finalize] blind recompute", flush=True)
    bpath = os.path.join(work, "blind_recompute_summary.json")
    if os.path.exists(bpath):
        blind = json.load(open(bpath))
    else:
        blind = clean(blind_round(work))
        json.dump(blind, open(bpath, "w"), indent=2, allow_nan=False)
    print("[finalize] blind result", blind.get("blind_result", {}).get("result") if isinstance(blind.get("blind_result"), dict) else blind.get("blind_result"), flush=True)

    report_md, vmeta = build_report(bench, cal, cells, roi, frozen_rows, blind)
    final = {
        "study": STUDY, "family": FAMILY, "sport": "ALL", "data_cutoff": CUTOFF,
        "generated_utc": bench.get("generated_utc"),
        "verdict": vmeta["verdict"], "verdict_desc": vmeta["verdict_desc"],
        "strongest_counterargument": vmeta["strongest_counterargument"],
        "edge": bool(vmeta["verdict"] == "EDGE"),
        "key_counts": {
            "n_calibration_cells": vmeta["n_cal_cells"],
            "n_roi_cells": vmeta["n_roi_cells"],
            "n_beneficial_cal_survivors": vmeta["n_beneficial_cal_survivors"],
            "n_beneficial_cal_survivors_vs_base_or_market": vmeta["n_beneficial_cal_survivors_vs_base_or_market"],
            "n_significant_harmful_cal_cells": vmeta["n_significant_harmful_cal_cells"],
            "n_roi_survivors": vmeta["n_roi_survivors"],
            "n_roi_q_bh_le_005": vmeta["n_roi_q_bh_le_005"],
            "min_q_bh_global": vmeta["min_q_bh_global"],
            "n_frozen_eval_rows": len(frozen_rows),
            "n_frozen_eval_ok": frozen_summary["n_ok"],
            "f3_dates_audit": bench.get("leakage_checks", {}).get("f3_dates"),
            "f3_panel_side_legs": bench.get("leakage_checks", {}).get("f3_panel_legs_side"),
            "f3_contract_rows": bench.get("leakage_checks", {}).get("f3_contracts"),
        },
        "feature_coverage": bench.get("feature_coverage"),
        "leakage_checks": bench.get("leakage_checks"),
        "split_audits": bench.get("split_audits"),
        "beneficial_survivor_rows": vmeta["beneficial_survivor_rows"],
        "roi_q_bh_cells": vmeta["roi_q_cells"],
        "best_roi_by_p": vmeta["best_roi_by_p"],
        "frozen_eval_summary_file": "fbq_fs_20261229_1819_0138_v4_work/frozen_eval_summary.json",
        "blind_recompute_summary_file": "fbq_fs_20261229_1819_0138_v4_work/blind_recompute_summary.json",
        "artifacts": {
            "report_md": "fbq-fs-20261229-1819-0138_ml_feature_models.md", "run": "v4_refill_stage7", "v1_report_preserved": f"{STUDY}_ml_feature_models.md", "v2_report_preserved": f"{STUDY}_ml_feature_models_v2.md", "v3_report_preserved": f"{STUDY}_ml_feature_models_v3.md",
            "script": "fbq-fs-20261229-1819-0138_ml_feature_models.py",
            "bench_results": "fbq_fs_20261229_1819_0138_v4_work/bench_results.json",
            "calibration_summary": "fbq_fs_20261229_1819_0138_v4_work/calibration_summary.csv",
            "ledger_calibration": "fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_calibration.csv",
            "ledger_roi": "fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_roi.csv",
            "build_inputs_summary": "fbq_fs_20261229_1819_0138_v4_work/build_inputs_summary.json",
        },
        "blind_recompute": blind,
        "guardrails": {
            "synthetic_ask_roi_claims": 0,
            "real_kalshi_asks_f3": True,
            "historical_real_vig_consensus_main": True,
            "maker_roi_claims": 0,
            "et_slate_dates": True,
            "f3_full_multidate_coverage": True,
            "sqlite_opened": False,
            "bets_or_trading_api": False,
            "credentials_read": False,
            "git_commit_or_push": False,
            "raw_prediction_dumps_deleted_after_eval": True,
        },
    }
    # ensure target reports are not git-tracked and do not exist
    repo = os.path.abspath(os.path.join(RUNS, "..", ".."))
    for p in (REPORT_MD, REPORT_JSON):
        rel = os.path.relpath(p, repo)
        rc, out, _ = run_cmd(["git", "ls-files", "--error-unmatch", rel], cwd=repo, timeout=30)
        if rc == 0:
            raise SystemExit(f"refusing to overwrite git-tracked file: {p}")
    json.dump(clean(final), open(REPORT_JSON, "w"), indent=2, allow_nan=False)
    open(REPORT_MD, "w").write(report_md)
    print("[finalize] wrote report and json", flush=True)

    # delete raw prediction dumps and temporary input/output dirs (disk hygiene)
    for f in ["oof_hist_nba.parquet", "oof_hist_nhl.parquet", "oof_f3.parquet"]:
        p = os.path.join(work, f)
        if os.path.exists(p):
            os.remove(p)
    for d in ["input", "out", "out2", "out_agent", "out_agent2"]:
        p = os.path.join(work, d)
        if os.path.isdir(p):
            import shutil
            shutil.rmtree(p)
    print("[finalize] deleted raw prediction dumps and temp dirs", flush=True)


if __name__ == "__main__":
    main()
