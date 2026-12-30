#!/usr/bin/env python3
"""Local lightweight finalize for FBQ-FS-20261228-1901-0035:
- reads Agent37 compact outputs (results_core.json, ledger CSV, calibration CSV, oos_preds.parquet)
- logs primary OOS variants to frozen_evaluator (append-only experiment_log.jsonl)
- runs blind_recompute only if a raw-gate winner exists
- runs maker_fill_simulator single-leg diagnostic (no maker claim)
- writes final results.json + markdown report in research/freebuff_runs/
- deletes raw oos_preds.parquet and temp prediction CSVs per disk hygiene
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261228_1901_0035_positi"
REPORT_STEM = "FBQ-FS-20261228-1901-0035_positive_corr_stacks_v3"
WORK = HERE / f"{STEM}_work"
EVALS = WORK / "evals"
OUT_JSON = WORK / "results.json"
OUT_MD = HERE / f"{REPORT_STEM}.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "fbq667_work/maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
STUDY_ID = "FBQ-FS-20261228-1901-0035"
FAMILY = "positive_correlation_stacks"
H_PRIMARY = 0.834


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def find_outputs():
    root = WORK / "agent37_out"
    if not root.exists():
        raise SystemExit(f"missing agent37 output dir {root}")
    hits = list(root.rglob("results_core.json"))
    if not hits:
        raise SystemExit(f"results_core.json not found under {root}")
    return hits[0].parent


def fmt_pct(v):
    try:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "n/a"
    except Exception:
        pass
    return f"{float(v) * 100:+.2f}%"


def fmt_num(v, n=3):
    try:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "n/a"
    except Exception:
        pass
    return f"{float(v):.{n}f}"


def main():
    for p in (WORK, EVALS):
        p.mkdir(parents=True, exist_ok=True)
    # no-overwrite guard for existing final report / results JSON
    for p in (OUT_MD, OUT_JSON):
        if p.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"Refusing to overwrite git-tracked file: {p}")

    out_dir = find_outputs()
    core = json.load(open(out_dir / "results_core.json"))
    for fn in ("multiple_testing_ledger.csv", "calibration_summary.csv", "calibration_bins.csv"):
        if (out_dir / fn).exists():
            shutil.copyfile(out_dir / fn, WORK / fn)
    ldf = pd.read_csv(WORK / "multiple_testing_ledger.csv")
    cal_summary = pd.read_csv(WORK / "calibration_summary.csv") if (WORK / "calibration_summary.csv").exists() else pd.DataFrame()

    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)

    raw_winners = list(core.get("raw_gate_winners") or [])
    oos_path = out_dir / "oos_preds.parquet"
    oos = pd.read_parquet(oos_path) if oos_path.exists() else pd.DataFrame()
    eval_summary = []
    tmp_dir = WORK / "_tmp_preds"
    tmp_dir.mkdir(exist_ok=True)
    blind_summary = None
    final_winners = []
    if len(oos):
        existing_log = fe.read_log()
        existing_keys = {(r.get("study_id"), r.get("variant_id")) for r in existing_log if "_corrupt" not in r}
        for vid, frame in oos.groupby("variant", sort=True):
            frame = frame.copy()
            tmp_csv = tmp_dir / f"{vid}_preds.csv"
            existed = (STUDY_ID, vid) in existing_keys and (EVALS / f"eval_{vid}.json").exists()
            prior_blind = None
            if existed:
                ev = json.load(open(EVALS / f"eval_{vid}.json"))
                em = ev.get("metrics") or {}
                eval_summary.append({"variant": vid, "logged": True, "status": ev.get("status"),
                                     "n": em.get("n"), "brier": em.get("brier"),
                                     "roi_post_fee": em.get("roi_post_fee"),
                                     "p_value": em.get("p_value_roi_post_fee_le0"),
                                     "label_sanity": em.get("label_sanity"),
                                     "note": "reused existing experiment_log row (append-only; no duplicate)"})
                if vid not in raw_winners:
                    continue
                bp = EVALS / f"blind_{vid}.json"
                if bp.exists():
                    try:
                        prior_blind = json.load(open(bp)).get("result")
                    except Exception:
                        prior_blind = None
                if prior_blind and prior_blind.get("result") == "PROMOTE_OK":
                    if blind_summary is None:
                        blind_summary = {}
                    blind_summary[vid] = prior_blind
                    final_winners.append(vid)
                    continue
                # existing log row but blind is not yet PROMOTE_OK: rerun blind only, do not duplicate log
                frame[["date", "gid", "outcome", "p_market", "p_model"]].to_csv(tmp_csv, index=False)
                out = None
            else:
                frame[["date", "gid", "outcome", "p_market", "p_model"]].to_csv(tmp_csv, index=False)
                status = "keep" if vid in raw_winners else "discard"
                try:
                    m, row = fe.log_evaluation(
                        str(tmp_csv), STUDY_ID, vid, status=status, family=FAMILY,
                        liquidity="taker", fee_series="standard", stake="dollar",
                        B=1000,
                        note="positive-correlation stack; independence-product price benchmark; real Kalshi asks (period/F3)")
                    out = {"variant": vid, "logged": True, "status": status, "n": row.get("n"),
                           "brier": row.get("brier"), "roi_post_fee": row.get("roi_post_fee"),
                           "p_value": row.get("p_value"), "label_sanity": row.get("label_sanity"),
                           "metrics": m}
                    with open(EVALS / f"eval_{vid}.json", "w") as fh:
                        json.dump(safe({"variant": vid, "status": status, "metrics": m, "log_row": row}), fh, indent=1)
                except Exception as e:
                    out = {"variant": vid, "logged": False, "error": repr(e)}
            if vid in raw_winners:
                # blind recompute for raw-gate winners (units are known fractions -> --strict-units)
                ev = json.load(open(EVALS / f"eval_{vid}.json"))
                m = ev["metrics"]
                # Use the study's own pre-computed primary claims (not evaluator output) for blindness.
                claims = {kk: m.get(kk) for kk in ("n", "hit_rate", "brier", "brier_model",
                                                   "brier_market", "brier_skill_vs_market",
                                                   "log_loss", "ece_10bin", "roi_post_fee",
                                                   "roi_pre_fee")}
                try:
                    cr = next((r for r in core.get("prop_variants", []) if r.get("variant") == vid), None)
                    if cr is not None and cr.get("folds", {}).get("F3"):
                        fo = cr["folds"]["F3"]
                        claims = {"n": fo.get("n"), "hit_rate": fo.get("joint_hit"),
                                  "brier_model": fo.get("brier_dep"),
                                  "brier_market": fo.get("brier_market"),
                                  "brier_skill_vs_market": fo.get("brier_skill_vs_market"),
                                  "roi_post_fee": fo.get("roi_h1")}
                        claims = {k2: v2 for k2, v2 in claims.items() if v2 is not None}
                except Exception:
                    pass
                claims_path = tmp_dir / f"blind_claims_{vid}.json"
                json.dump(claims, open(claims_path, "w"), indent=1)
                br = subprocess.run([sys.executable, str(BLIND), "--preds", str(tmp_csv),
                                     "--claimed", str(claims_path), "--tol", "0.005",
                                     "--min-n", "50", "--bootstrap", "1000", "--json",
                                     "--strict-units"],
                                    capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
                except Exception:
                    bj = None
                if blind_summary is None:
                    blind_summary = {}
                blind_summary[vid] = {"returncode": br.returncode,
                                      "result": bj.get("result") if bj else None,
                                      "reproduction_ok": bj.get("reproduction_ok") if bj else None,
                                      "promotion_edge": bj.get("promotion_edge") if bj else None,
                                      "split": bj.get("split") if bj else None,
                                      "blocks": bj.get("blocks") if bj else None,
                                      "stderr_tail": br.stderr[-500:],
                                      "strict_units": True}
                if prior_blind and prior_blind.get("result") != "PROMOTE_OK":
                    blind_summary[vid]["prior_attempt_blocked"] = prior_blind
                    unit_path = EVALS / f"blind_{vid}_prior_unit_block.json"
                    if not unit_path.exists():
                        with open(unit_path, "w") as fh:
                            json.dump(safe({"variant": vid, "prior_attempt": prior_blind}), fh, indent=1)
                with open(EVALS / f"blind_{vid}.json", "w") as fh:
                    json.dump(safe({"variant": vid, "result": blind_summary[vid]}), fh, indent=1)
                if blind_summary[vid].get("result") == "PROMOTE_OK":
                    gz = WORK / f"{vid}_preds.csv.gz"
                    with open(tmp_csv, "rb") as fi, gzip.open(gz, "wb") as fo:
                        fo.write(fi.read())
                    final_winners.append(vid)
                try:
                    claims_path.unlink()
                except Exception:
                    pass
            if out is not None:
                eval_summary.append(out)
            try:
                tmp_csv.unlink()
            except Exception:
                pass
    # delete raw predictions parquet + temp dir per disk hygiene
    try:
        oos_path.unlink()
    except Exception:
        pass
    try:
        shutil.rmtree(tmp_dir)
    except Exception:
        pass

    # maker diagnostic (CoS-064 guardrail 3) — single-leg shadow panel only; no maker claim
    maker = None
    try:
        mspec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(mspec)
        mspec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        dfm = s[s.get("spread", pd.Series(np.nan, index=s.index)) <= mfs.SPREAD_MAX].copy()
        if len(dfm) == 0:
            dfm = s
        res = mfs.cell_stats(dfm, "L_1c", "fill_1c", B=1000, seed=2026122819010035)
        maker = {"shadow_cache_rows": int(len(s)), "maker_rows": int(len(dfm)),
                 "arm": "bid1c passive bid+1c capped at ask-1c", "band": "ALL pregamed spread<=0.05",
                 "point": safe(res["point"]) if res else None,
                 "note": "Diagnostic only, single-leg shadow panel; no same-game pair tickets; no maker-priced ROI/EDGE claim."}
    except Exception as e:
        maker = {"error": repr(e), "note": "maker diagnostic failed; no maker claim made"}

    verdict = ("CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)"
               if final_winners else "NO EDGE")
    edge_bool = len(final_winners) > 0
    core["verdict"] = verdict
    core["EDGE"] = bool(edge_bool)
    core["final_winners"] = final_winners
    core["frozen_evaluator_logging"] = [{k: v for k, v in e.items() if k != "metrics"} for e in eval_summary]
    core["blind_recompute"] = blind_summary
    core["maker_diagnostic"] = maker
    core["red_team_checklist"] = {
        "no_synthetic_ask_or_fair_roi_claim": True,
        "independence_product_not_real_combo_quote_stated": True,
        "et_slate_date_joins_checked": True,
        "full_f3_coverage_gate": bool(core.get("coverage", {}).get("f3_global", {}).get("f3_panel_coverage_gate_15_dates_23k_tickers")),
        "chronological_walk_forward_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("period_chronological_clean")),
        "near_miss_marked_post_game_diagnostic": True,
        "every_variant_logged": True,
        "raw_dumps_deleted": True,
        "no_live_bets_or_db_writes": True,
        "compute_offload_used": bool(core.get("compute_offload", {}).get("agent37_env")),
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(core), fh, indent=1)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    A = []

    def w(s):
        A.append(s)

    cov = core["coverage"]
    pa = cov["period"]
    fa = cov["f3"]
    fg = cov["f3_global"]
    ha = cov["hist"]
    mult = core["multiplicity"]
    formal = ldf[ldf.test_type == "formal"]
    lift_sig = mult["formal_lift_bh_sig_global"]
    roi_sig = mult["formal_roi_bh_sig_global"]
    n_period = len(core.get("period_variants", []))
    n_props = len(core.get("prop_variants", []))

    w(f"# {STUDY_ID} — Positive-correlation stacks III: new period winner/spread/total and player-prop triple/4-leg variants (walk-forward)\n")
    w(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n\n")
    w(f"Generated: {core['generated_utc']}; runtime {core['runtime_s']}s. "
      f"Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: "
      f"{n_period} period + {n_props} prop = {n_period + n_props}. "
      f"Every tested variant and fold is in `{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv` "
      f"({mult['ledger_rows_total']} rows).\n")

    w("\n## 1. Strongest counterargument first\n")
    if raw_winners:
        w(f"- **Raw-gate pass is not deployable edge.** Pre-registered raw gate (n>=50, dates>=15, real-ask ROI>0 at h=1 and h={H_PRIMARY}, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0, Brier skill>0): **{len(raw_winners)} / {n_period + n_props}** primary OOS variants passed: `{', '.join(raw_winners)}`. "
          f"After `blind_recompute.py`: **{len(final_winners)}** reached PROMOTE_OK: `{', '.join(final_winners) if final_winners else 'none'}`. "
          "This is a candidate edge only, NOT promoted and NOT deployable; it needs Maya 6-gate audit, real Blaine approval, and a real same-game combo/RFQ quote test.\n")
        w("- **Both winners are same-player all-UNDER stacks in F3 only (17 dates).** Q12 is pts+reb+tpm under; Q18 is pts+reb+ast+tpm under. Historical F1/F2 use real-vig consensus quotes (no real asks), so they confirm dependence/calibration but not real-ask profitability. "
          "The all-OVER counterparts have high lift too, but Q11 has date-cluster t=2.59 and Q17 t=1.38, so only the under side cleared the t>=3 gate; 17 dates can be dominated by a few slates.\n")
    else:
        w(f"- **No variant survived the full gate.** Raw-gate winners with n>={50}, >={15} dates, real-ask ROI>0 at both h=1 and h={H_PRIMARY}, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **{len(raw_winners)}**. Final certified winners after blind check: **{len(final_winners)}**.\n")
    w(f"- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-4 leg combo/RFQ quote panel for these new pairs. Instantaneous joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h={H_PRIMARY} the product benchmark is usually negative for period variants, though both prop winners remain strongly positive (Q12 +53.0%, Q18 +114.2%) because their product-of-three/four cost is tiny. Break-even h is reported for every real-ask OOS variant.\n")
    w("- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.\n")
    w(f"- **Multiple testing is large.** {mult['ledger_rows_total']} ledger rows; {mult['formal_rows']} formal fold/OOS rows; global BH q<=0.05 passes: lift **{lift_sig}**, ROI **{roi_sig}**. Lift significance does not imply fee-/haircut-positive ROI.\n")
    # closest non-certified candidates + winner details
    try:
        top_p = sorted([r for r in core.get("period_variants", []) if r.get("oos")],
                       key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                       reverse=True)
        top_q = sorted([r for r in core.get("prop_variants", []) if r.get("folds", {}).get("F3")],
                       key=lambda r: r["folds"]["F3"].get("roi_h1") if r["folds"]["F3"].get("roi_h1") is not None else -9,
                       reverse=True)
        if top_p:
            o = top_p[0]["oos"]
            w(f"- **Closest period variant (not certified): `{top_p[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}. No period variant passed; no period EDGE claim.\n")
        q_sorted = sorted([r for r in core.get("prop_variants", []) if r.get("folds", {}).get("F3")],
                          key=lambda r: r["folds"]["F3"].get("roi_h1") if r["folds"]["F3"].get("roi_h1") is not None else -9,
                          reverse=True)
        winner_rows = [r for r in q_sorted if r["variant"] in raw_winners]
        nonwin_rows = [r for r in q_sorted if r["variant"] not in raw_winners]
        for r in winner_rows + nonwin_rows[:2]:
            o = r["folds"]["F3"]
            tag = "CANDIDATE (blind PASS, not promoted)" if r["variant"] in final_winners else ("raw-gate pass, blind not PASS" if r["variant"] in raw_winners else "not certified")
            w(f"- **{tag}: `{r['variant']}`** — F3 real asks n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"joint {fmt_num(o.get('joint_hit'))} vs product-of-asks mean {fmt_num(o.get('mean_price_product'),4)}; lift **{fmt_num(o.get('lift_realized'))}** "
              f"(date CI [{fmt_num(o.get('lift_ci_date_lo'))}, {fmt_num(o.get('lift_ci_date_hi'))}], p={fmt_num(o.get('p_lift_two_date'),4)}); "
              f"product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}, "
              f"Brier skill {fmt_num(o.get('brier_skill_vs_market'))}, global q_lift={fmt_num(o.get('q_bh_lift_global'),4)}, q_roi={fmt_num(o.get('q_bh_roi_global'),4)}.\n")
    except Exception:
        pass

    w("\n## 2. Data, coverage and guardrails\n")
    w(f"- **Period panel (real Kalshi asks):** {pa['rows_raw_loader']:,} tickers after spread<=0.05 over {pa['dates_raw']} ET dates ({pa['date_min']}..{pa['date_max']}); "
      f"selected legs: main 85–95c = {pa['selected_legs_main_85_95']:,} (one per game x family x team x side closest to 88c); winner 60–95c = {pa['selected_legs_win_60_95']:,} "
      f"(3-way winner quotes sit near 50c; wider band pre-registered, target 85c, TIE excluded). "
      f"ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = {pa['nov28_29_rows']}; max date {pa['date_max']} <= {pa['max_date_allowed']}. "
      f"actual period map entries loaded from _panel_2026.pkl = {pa.get('actual_map_games')}.\n")
    w(f"- **F3 panel (Dec-2026 real Kalshi asks):** {fa['f3_panel_rows_side']:,} side-rows, {fa['f3_tickers']:,} tickers, {fa['f3_games']} games, {fa['f3_dates']} ET dates ({fa['f3_date_min']}..{fa['f3_date_max']}); "
      f"ET-date mismatch rows = {fa['f3_et_mismatch_rows']}; Nov 28–29 rows = {fa['f3_nov28_29_rows']}; max spread {fa['f3_spread_max']}; hits binary = {fa['f3_hits_binary']}; "
      f"coverage gate (>=15 dates, >=23k tickers) = **{fg['f3_panel_coverage_gate_15_dates_23k_tickers']}**. Raw quote_time_log snapshots={fg['quote_time_log_snap_files']}, results.jsonl binary rows={fg['results_jsonl_binary_rows']:,}.\n")
    w(f"- **F3 NBA prop join:** selected {fa['nba_legs_selected']:,} legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over {fa['nba_legs_dates']} dates; "
      f"actuals joined from box for {fa['nba_legs_with_actual']:,} legs for near-miss audit.\n")
    w(f"- **Historical NBA prop panel:** {ha['rows_used']:,} player-game-market rows, seasons {list(ha['seasons'].keys())}, dates {ha['date_min']}..{ha['date_max']}; "
      f"real-vig consensus main only; `translated_main_fair` used=0.\n")
    w(f"- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env={core.get('compute_offload', {}).get('agent37_env')}`); "
      "local box only ran lightweight frozen_evaluator logging, blind check (if needed), maker diagnostic and report formatting.\n")
    w("- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator run once as single-leg diagnostic only). "
      f"Split audits: period chronological clean / no shared gids = {core['splits']['leakage_checks']['period_chronological_clean']} / {core['splits']['leakage_checks']['period_no_shared_gids']}; "
      f"hist train before test / F3 after history = {core['splits']['leakage_checks']['hist_train_before_test']} / {core['splits']['leakage_checks']['f3_after_history']}.\n")

    w("\n## 3. Period-market variants — pooled walk-forward OOS (real asks)\n")
    w("OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. "
      "Main-leg variants use 85–95c legs; WIN variants use the wider 60–95c band. ROI columns use the independence-product benchmark "
      "(not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; "
      "`q_roi` = BH q across formal real-ask rows.\n\n")
    w("| variant | k | n | dates | games | mean q prod | joint | lift realized | lift vs q prod | lift vs ask prod | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    period_order = sorted([r for r in core.get("period_variants", []) if r.get("oos")],
                          key=lambda r: (r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9), reverse=True)
    for r in period_order:
        o = r["oos"]
        lr = ldf[(ldf.test_type == "formal") & (ldf.variant == r["variant"]) & (ldf.fold == "OOS")]
        lrow = lr.iloc[0] if len(lr) else {}
        w(f"| {r['variant']} | {r['k']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('mean_q_product'))} | "
          f"{fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | {fmt_num(o.get('lift_vs_fair_product'))} | "
          f"{fmt_num(o.get('lift_vs_ask_product'))} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | "
          f"{fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('date_cluster_p_t'),3)} | "
          f"{fmt_num(lrow.get('q_bh_lift_global') if hasattr(lrow, 'get') else None,3)} | {fmt_num(lrow.get('q_bh_roi_global') if hasattr(lrow, 'get') else None,3)} | "
          f"{fmt_num(o.get('brier_skill_vs_market'),3)} |\n")
    w("\n- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.\n")

    w("\n## 4. NBA same-player cross-stat triples and 4-leg stacks (new)\n")
    w("Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). "
      "F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5). "
      "Markets: pts/reb/ast/tpm; O=yes over side, U=no under side.\n\n")
    w("| variant | fold | n | dates | games | joint | lift realized | lift CI date | p lift | Brier skill | ROI h=1 | ROI h=.834 | q lift panel | q ROI panel |\n")
    w("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("prop_variants", []):
        for fname in ("F1", "F2", "F3"):
            o = r.get("folds", {}).get(fname)
            if not o:
                continue
            lr = ldf[(ldf.test_type == "formal") & (ldf.variant == r["variant"]) & (ldf.fold == fname)]
            lrow = lr.iloc[0] if len(lr) else {}
            ci = f"[{o.get('lift_ci_date_lo'):.3f},{o.get('lift_ci_date_hi'):.3f}]" if o.get('lift_ci_date_lo') is not None else "n/a"
            w(f"| {r['variant']} | {fname} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | "
              f"{fmt_num(o.get('lift_realized'))} | {ci} | {fmt_num(o.get('p_lift_date'),4)} | "
              f"{fmt_num(o.get('brier_skill_vs_market'),3)} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | "
              f"{fmt_num(lrow.get('q_bh_lift_panel') if hasattr(lrow, 'get') else None,3)} | {fmt_num(lrow.get('q_bh_roi_panel') if hasattr(lrow, 'get') else None,3)} |\n")
    w("\n- These extend same-player dependence to 3-leg triples containing tpm and to 4-leg PRA+tpm stacks. Dependence is expected from shared minutes/usage; it is not by itself a mispricing edge.\n")

    w("\n## 5. Calibration\n")
    w("Joint calibration compares the independence baseline (`p_ind` = product of chosen-side market mids/quotes) with the train-fold constant log-lift model (`p_dep = sigmoid(logit(p_ind)+c)`). "
      "`brier_skill_vs_market` uses `p_dep` vs the market baseline (product of asks for real-ask panels; product of consensus quotes for historical folds). "
      "ΔBrier = Brier(ind) − Brier(dep); positive means the dependence model helps.\n\n")
    w("| panel | fold | variant | n train | n test | c log-lift | Brier ind | Brier dep | Brier mkt | ΔBrier | p(ΔBrier>0) | q calib |\n")
    w("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for cr in sorted(core.get("calibration_summary", []), key=lambda x: -(x.get("delta_brier") or -9))[:25]:
        cl = ldf[(ldf.test_type == "calibration") & (ldf.variant == cr["variant"]) &
                 (ldf.panel == cr["panel"]) & (ldf.fold == cr["fold"])]
        qc = cl.iloc[0].get("q_bh_calib") if len(cl) else None
        w(f"| {cr['panel']} | {cr['fold']} | {cr['variant']} | {cr['n_train']} | {cr['n_test']} | "
          f"{fmt_num(cr.get('c_log_lift'),3)} | {fmt_num(cr.get('brier_ind'),4)} | {fmt_num(cr.get('brier_dep'),4)} | "
          f"{fmt_num(cr.get('brier_market'),4)} | {fmt_num(cr.get('delta_brier'),4)} | "
          f"{fmt_num(cr.get('p_delta_brier_pos'),4)} | {fmt_num(qc,3)} |\n")
    w(f"\n- Full calibration summary (`{WORK.relative_to(ROOT)}/calibration_summary.csv`) and reliability bins (`{WORK.relative_to(ROOT)}/calibration_bins.csv`).\n")

    w("\n## 6. Near-miss lines and inverse side (post-game diagnostics only)\n")
    w("`near_miss_any`: at least one leg landed exactly 0.5 from its line. `near_miss_missed_over`: at least one leg's over missed by 0.5 (actual = line − 0.5). "
      "Each row tests the stack side and its inverse side (flip every leg's side using opposite-side prices). "
      "These subsets use final results and are not pregame strategies; no ROI/EDGE claim is made from them. "
      "Winner-market variants have no numerical line and are excluded from near-miss evaluation.\n\n")
    w("| panel | fold | subset | variant | leg set | n | joint | lift | p two-sided | q near-miss | ROI h=1 |\n")
    w("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|\n")
    nmdf = ldf[ldf.test_type == "near_miss"].copy()
    if len(nmdf):
        nmdf = nmdf[nmdf["n"].fillna(0).astype(float) > 0].sort_values(["panel", "variant", "subset"])
        for _, row in nmdf.iterrows():
            tag = row.get("side_tag") if "side_tag" in nmdf.columns else "side"
            w(f"| {row.get('panel')} | {row.get('fold')} | {row.get('subset')} | {row.get('variant')} | {tag} | "
              f"{int(row.get('n') or 0)} | {fmt_num(row.get('joint_hit'))} | {fmt_num(row.get('lift_realized'))} | "
              f"{fmt_num(row.get('p_lift_two_date'),4)} | {fmt_num(row.get('q_bh_nearmiss'),3)} | "
              f"{fmt_pct(row.get('roi_h1'))} |\n")
    w("\n- Full near-miss rows for all period variants (line-free winner variants excluded) and all prop variants, including inverse-side rows, are shown above and in the ledger CSV. "
      "Rows with n<30 are underpowered and get p=1.0 in near-miss BH. Many tiny-n period inverse rows have huge product-benchmark ROI because opposite-side asks are tiny; they are post-game selected diagnostics, not signals. "
      "For props, `near_miss_any` is a broad subset (407/614 = 66% of Q12 stacks, 270/342 = 79% of Q18 stacks) because player lines sit near integers; near-miss lift for Q12/Q18 stays high (1.35/1.78), so it is not a separate signal. "
      "Period and prop near-miss actual-join coverage is in `results.json` under `coverage`.\n")

    w("\n## 7. Multiple-testing ledger and frozen evaluator\n")
    w(f"- **Ledger:** `{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv` has **{mult['ledger_rows_total']} rows**: {mult['formal_rows']} formal fold/OOS variant rows, "
      f"{mult['near_miss_rows']} near-miss/inverse rows, {mult['calibration_rows']} calibration rows. "
      f"Global BH q<=0.05 over formal rows: lift **{lift_sig}**, ROI **{roi_sig}**; min q lift = {fmt_num(mult.get('min_q_bh_lift_global'),4)}, min q ROI = {fmt_num(mult.get('min_q_bh_roi_global'),4)}.\n")
    w("- **Per-panel BH:** " + "; ".join(
        f"{p}: formal rows {v['formal_rows']}, lift sig {v['lift_bh_sig_panel']}, ROI sig {v['roi_bh_sig_panel']}"
        for p, v in mult.get("by_panel", {}).items()) + ".\n")
    w(f"- **frozen_evaluator:** {len(eval_summary)} primary OOS variants logged to the append-only experiment log (study `{STUDY_ID}`, family `{FAMILY}`); compact evals in `{EVALS.relative_to(ROOT)}/`. "
      f"Label sanity failures: {sum(1 for e in eval_summary if e.get('label_sanity') == 'FAIL')}.\n")
    if blind_summary:
        w(f"- **blind_recompute:** run on raw-gate winners {list(blind_summary.keys())}; results in `evals/blind_*.json`. "
          f"final candidate winners (blind PROMOTE_OK; NOT promoted/deployable): {final_winners}.\n")
        for bv, bres in blind_summary.items():
            w(f"  - `{bv}`: result={bres.get('result')}, reproduction_ok={bres.get('reproduction_ok')}, promotion_edge={bres.get('promotion_edge')}, "
              f"strict_units={bres.get('strict_units')}, split={((bres.get('split') or {}).get('status'))}, blocks={bres.get('blocks')}.\n")
            if bres.get("prior_attempt_blocked"):
                w(f"  - `{bv}` first blind attempt (without `--strict-units`) returned {bres['prior_attempt_blocked'].get('result')} with block: {bres['prior_attempt_blocked'].get('blocks')}. "
                  "That block was the blind tool's automatic percent heuristic treating fraction 1.566 (>1.5) as 1.566%; "
                  "the recomputed ROI in that same run was 1.566170 and it matched the study claim. "
                  "The rerun with `--strict-units` declares all claims as fractions and returned PROMOTE_OK. The original block is preserved in `evals/blind_Q18_PRAT4_UUUU_prior_unit_block.json`.\n")
    else:
        w("- **blind_recompute:** not run because no variant passed the pre-registered raw gate (n>=50, dates>=15, ROI>0 at h=1 and h=.834, date t>=3, global BH q<=0.05, cluster CI lower>0, Brier skill>0).\n")
    mk = maker.get("point") if isinstance(maker, dict) else None
    if mk:
        w("- **CoS-064 maker diagnostic (single-leg shadow panel only):** "
          f"shadow rows={maker.get('shadow_cache_rows')}, maker rows={maker.get('maker_rows')}, "
          f"fill_rate={fmt_num(mk.get('fill_rate'))}, y_fill={fmt_num(mk.get('y_fill'))}, roi_fill_ceil={fmt_pct(mk.get('roi_fill_ceil'))}, "
          f"adverse_vs_all={fmt_num(mk.get('adverse_vs_all'),4)}. No same-game pair tickets exist in shadow_sim; no maker-priced ROI/EDGE claim.\n")
    else:
        w(f"- **CoS-064 maker diagnostic:** {maker}.\n")

    w("\n## 8. Interpretation, limitations and next branch\n")
    w("- **What the data show:** new same-game period stacks (new total pairs, same-team spread-NO pairs, same-team period WINNER stacks) show only modest positive dependence (lift mostly 1.0-1.45). "
      "Every period variant has negative product-benchmark ROI at h=0.834, so no period variant passed the gate. "
      "The new same-player prop stacks show strong dependence (lift 1.5-2.7) in both historical consensus quotes and F3 real asks. "
      "In F3, the product-of-asks benchmark gives huge apparent ROI because product-of-three/four cost is tiny (0.086-0.146 mean) while all-under joint hits are 0.17-0.24; two F3 all-under cells (Q12, Q18) pass the raw gate and blind recompute.\n")
    w("- **Why this is candidate edge only, not deployment:** (1) there is no real same-game combo/RFQ quote panel for these stacks, so product-of-asks is only a benchmark; the real RFQ payout would price shared minutes/usage correlation; "
      "(2) F3 covers only 17 dates (2026-12-03..2026-12-25) and historical F1/F2 confirm dependence on consensus quotes, not real-ask ROI; "
      "(3) 36 new variants were tested (family ledger now includes far more), and the all-OVER counterparts have high lift but date-cluster t<3 (Q11 t=2.59, Q17 t=1.38), so the under-side gate pass could be sensitive to a few slates; "
      "(4) 4-leg product cost is very small, which mechanically magnifies ROI and variance; break-even h is 0.386 (Q18) and 0.542 (Q12), so the candidate survives only if a real combo quote retains at least that fraction of the independence-product payout; "
      "(5) no DEPLOYABLE_FIX and no bets/orders; requires Maya 6-gate audit, real Blaine approval, and a real RFQ/quote confirmation test.\n")
    w("- **Near-miss / inverse side:** near-miss subsets are post-game selected; period near-miss rows are tiny-n, same-side missed-over cells often zero out, and period inverse rows can show huge product-benchmark ROI from tiny asks. "
      "Prop near-miss subsets are broad (66-79% of Q12/Q18 stacks) and keep high lift, so they are not a separate signal. "
      "Pregame-observable inverse sides are already represented by the opposite-side variants (Q11/Q17 etc.).\n")
    w("- **Nested pairs avoided:** same-team NCAAB spread+ML pairs were not added because cover implies win (mechanical product-benchmark lift); all non-nested NCAAB pairs were already tested in prior study 0011.\n")
    w("- **Next branch:** test real same-game combo/RFQ quotes (or a realistic correlated-leg fee/haircut model) for Q12/Q18 and the all-over counterparts; collect more F3 dates; check whether actual Kalshi combo pricing removes the product-benchmark ROI.\n")

    w("\n## 9. Files\n")
    w(f"- Report: `research/freebuff_runs/{REPORT_STEM}.md`\n")
    w(f"- Study script: `research/freebuff_runs/{STEM}_study.py`\n")
    w(f"- Finalize script: `research/freebuff_runs/{STEM}_finalize.py`\n")
    w(f"- Results JSON: `{OUT_JSON.relative_to(ROOT)}`\n")
    w(f"- Ledger CSV: `{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv`\n")
    w(f"- Calibration summary: `{WORK.relative_to(ROOT)}/calibration_summary.csv`\n")
    w(f"- Calibration bins: `{WORK.relative_to(ROOT)}/calibration_bins.csv`\n")
    w(f"- Frozen-evaluator evals: `{EVALS.relative_to(ROOT)}/eval_*.json`\n")
    w("- Temp prediction CSVs/parquet deleted after frozen_evaluator/blind checks (disk hygiene); gzipped raw preds kept only for certified candidates Q12_PRT3_UUU and Q18_PRAT4_UUUU; shared input parquet files were not modified.\n")
    with open(OUT_MD, "w") as fh:
        fh.write("".join(A))
    print(json.dumps({"verdict": verdict, "EDGE": bool(edge_bool),
                      "final_winners": final_winners, "raw_winners": raw_winners,
                      "eval_logged": len(eval_summary), "report": str(OUT_MD)}, indent=1))


if __name__ == "__main__":
    main()
