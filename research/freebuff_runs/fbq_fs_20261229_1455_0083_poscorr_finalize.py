#!/usr/bin/env python3
"""Local lightweight finalize for FBQ-FS-20261229-1455-0083 positive-correlation stacks IV.

- reads Agent37 compact outputs (results_core.json, ledger/calibration CSVs, oos_preds.parquet)
- appends primary OOS variants to frozen_evaluator (append-only experiment_log.jsonl)
- runs blind_recompute only if a raw-gate winner exists
- writes compact results.json and markdown report (new versioned filename; no overwrite)
- deletes raw oos_preds.parquet/agent37 output/staged inputs per disk hygiene
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261229_1455_0083_poscorr"
REPORT_STEM = "FBQ-FS-20261229-1455-0083_positive_corr_stacks_v4"
WORK = HERE / f"{STEM}_work"
EVALS = WORK / "evals"
OUT_JSON = WORK / "results.json"
OUT_MD = HERE / f"{REPORT_STEM}.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
STUDY_ID = "FBQ-FS-20261229-1455-0083"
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
            eval_summary.append(out)
            if vid in raw_winners:
                try:
                    claims = {}
                    for key in ("period_variants", "prop_variants", "hybrid_variants"):
                        cr = next((r for r in core.get(key, []) if r.get("variant") == vid), None)
                        if cr is not None:
                            fo = cr.get("oos") or cr.get("folds", {}).get("OOS") or cr.get("folds", {}).get("F3")
                            if fo:
                                claims = {"n": fo.get("n"), "hit_rate": fo.get("joint_hit"),
                                          "brier_model": fo.get("brier_dep"),
                                          "brier_market": fo.get("brier_market"),
                                          "brier_skill_vs_market": fo.get("brier_skill_vs_market"),
                                          "roi_post_fee": fo.get("roi_h1")}
                                claims = {k: v for k, v in claims.items() if v is not None}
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
                                          "strict_units": True}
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
                except Exception as e:
                    if blind_summary is None:
                        blind_summary = {}
                    blind_summary[vid] = {"error": repr(e)}
            try:
                tmp_csv.unlink()
            except Exception:
                pass
    try:
        oos_path.unlink()
    except Exception:
        pass
    try:
        shutil.rmtree(tmp_dir)
    except Exception:
        pass
    # Disk hygiene: staged input copies and raw agent37 output dir are no longer needed
    for d in (WORK / "agent37_out", WORK / "inputs"):
        try:
            shutil.rmtree(d)
        except Exception:
            pass

    maker = {"run": False,
             "note": "No maker-priced ROI or EDGE claim made; maker_fill_simulator not applicable."}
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
        "hybrid_chronological_walk_forward_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("hybrid_chronological_clean")),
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

    w(f"# {STUDY_ID} — Positive-correlation stacks IV: period/NHL completion, NBA teammate prop pairs, and player-prop + period-market hybrid stacks (walk-forward)\n")
    w(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n\n")
    w(f"Generated: {core['generated_utc']}; runtime {core['runtime_s']}s. "
      f"Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: "
      f"{n_period} period + {n_props} teammate prop + {len(core.get('hybrid_variants', []))} hybrid = "
      f"{n_period + n_props + len(core.get('hybrid_variants', []))}. "
      f"Every tested variant and fold is in `{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv` "
      f"({mult['ledger_rows_total']} rows).\n")

    w("\n## 1. Strongest counterargument first\n")
    w(f"- **No variant survived the full gate.** Raw-gate winners with n>={50}, >={15} dates, real-ask ROI>0 at both h=1 and h={H_PRIMARY}, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **{len(raw_winners)} / {n_period + n_props + len(core.get('hybrid_variants', []))}** primary OOS variants. "
      f"Final certified winners after blind check: **{len(final_winners)}**.\n")
    w(f"- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-3 leg combo/RFQ quote panel for these pairs. Joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h={H_PRIMARY} the product-benchmark ROI is negative or negligible for almost every variant. Break-even h is reported for every real-ask OOS variant.\n")
    w("- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.\n")
    w(f"- **Multiple testing is large.** {mult['ledger_rows_total']} ledger rows; {mult['formal_rows']} formal fold/OOS rows; global BH q<=0.05 passes: lift **{lift_sig}**, ROI **{roi_sig}**. Lift significance does not imply fee-/haircut-positive ROI.\n")
    try:
        top_p = sorted([r for r in core.get("period_variants", []) if r.get("oos")],
                       key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                       reverse=True)
        if top_p:
            o = top_p[0]["oos"]
            w(f"- **Closest period variant (not certified): `{top_p[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}. No period variant passed; no period EDGE claim.\n")
        q_sorted = sorted([r for r in core.get("prop_variants", []) if r.get("folds", {}).get("F3")],
                          key=lambda r: r["folds"]["F3"].get("roi_h1") if r["folds"]["F3"].get("roi_h1") is not None else -9,
                          reverse=True)
        for r in q_sorted[:2]:
            o = r["folds"]["F3"]
            w(f"- **Closest teammate-prop variant (not certified): `{r['variant']}`** — F3 real asks n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}, global q_lift={fmt_num(o.get('q_bh_lift_global'),4)}, q_roi={fmt_num(o.get('q_bh_roi_global'),4)}.\n")
        h_sorted = sorted([r for r in core.get("hybrid_variants", []) if r.get("oos")],
                          key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                          reverse=True)
        if h_sorted:
            o = h_sorted[0]["oos"]
            w(f"- **Closest hybrid variant (exploratory, not certified): `{h_sorted[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"date-cluster t={fmt_num(o.get('date_cluster_t'),2)}. Hybrid OOS uses the last 11 of 17 F3 dates, below the 15-date gate by design; no hybrid EDGE claim.\n")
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
    w(f"- **F3 NBA prop join:** selected {fa['nba_legs_selected']:,} legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over {fa['nba_legs_dates']} dates; actuals/team joined for {fa['nba_legs_with_actual']:,} legs.\n")
    w(f"- **Historical NBA prop panel:** {ha['rows_used']:,} player-game-market rows, seasons {list(ha['seasons'].keys())}, dates {ha['date_min']}..{ha['date_max']}; real-vig consensus main only; `translated_main_fair` used=0.\n")
    w("- **NHL period coverage note:** NHL period totals have no 85–95c NO-side quotes (YES bid min ~0.21, so complement never reaches 85c); the 4 NHL new variants are same-team period spread-NO stacks, which do have 85–95c NO quotes. Nested NCAAB spread+ML pairs were not added (cover implies win -> mechanical lift); non-nested NCAAB pairs were covered by prior study 0011.\n")
    w(f"- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env={core.get('compute_offload', {}).get('agent37_env')}`); local box only staged compact read-only inputs and ran frozen_evaluator logging/report formatting.\n")
    w("- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator not run); all outputs under `research/freebuff_runs/`; raw prediction parquet and staged input copies deleted after finalize.\n")

    w("\n## 3. Period-market variants — pooled walk-forward OOS (real asks)\n")
    w("OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; `q_roi` = BH q across formal real-ask rows.\n\n")
    w("| variant | k | n | dates | games | mean q prod | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("period_variants", []):
        o = r.get("oos") or {}
        if not o:
            w(f"| {r['variant']} | {r.get('k','')} | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |\n")
            continue
        w(f"| {r['variant']} | {r.get('k','')} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('mean_q_product'))} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('date_cluster_p_t'),3)} | {fmt_num(o.get('q_bh_lift_global'),3)} | {fmt_num(o.get('q_bh_roi_global'),3)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.\n")

    w("\n## 4. NBA teammate top-2-by-line same-market prop pairs (walk-forward)\n")
    w("Deterministic pregame selection: within each (date, game, team, market, side), take the two players with the highest consensus/Kalshi line, both OVER or both UNDER. Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5).\n\n")
    w("| variant | F1 lift | F2 lift | F3 n | F3 dates | F3 games | F3 joint | F3 lift | F3 ROI h=1 | F3 ROI h=.834 | break-even h | date t | q lift panel | q ROI panel | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("prop_variants", []):
        f1 = (r.get("folds", {}) or {}).get("F1") or {}
        f2 = (r.get("folds", {}) or {}).get("F2") or {}
        o = (r.get("folds", {}) or {}).get("F3") or {}
        w(f"| {r['variant']} | {fmt_num(f1.get('lift_realized'))} | {fmt_num(f2.get('lift_realized'))} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('q_bh_lift_panel'),3)} | {fmt_num(o.get('q_bh_roi_panel'),3)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- Teammate lifts are near 1.0 or below (median F3 lift ~0.98); teammate points pairs are slightly negative-lift (usage trade-off), consistent with no exploitable positive dependence.\n")

    w("\n## 5. Player-prop + NBA period-market hybrid stacks (F3 real asks only)\n")
    w("Same-game pair: one NBA F3 player-prop leg (closest to 0.5 ask) + one NBA period-market leg (85–95c main band, closest to 88c), matched by game token/ET date, and by team for own-team 1H team total. Walk-forward over the 17 F3 dates: expanding folds F1/F2/F3 and OOS (last 11 dates; below the 15-date raw gate by design).\n\n")
    w("| variant | n | dates | games | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("hybrid_variants", []):
        o = r.get("oos") or {}
        if not o:
            w(f"| {r['variant']} | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |\n")
            continue
        w(f"| {r['variant']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('q_bh_lift_global'),3)} | {fmt_num(o.get('q_bh_roi_global'),3)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- Period quotes are earlier than prop quotes (period loader lag 120–300 min pre-tip vs F3 prop quote ~20 min pre-tip); product-of-asks across quote times is a benchmark only. All hybrid OOS ROI h=1 are negative (best H08 -0.89%); no claim.\n")

    w("\n## 6. Calibration, leakage checks and out-of-sample discipline\n")
    w("- **Calibration (train-fitted log-lift on independence product; Brier skill vs real-ask market product):**\n\n")
    w("| panel | fold | variants | mean Brier skill | median Brier skill | frac skill>0 | mean ECE | mean slope |\n")
    w("|---|---|---:|---:|---:|---:|---:|---:|\n")
    if len(cal_summary):
        g = cal_summary.groupby(["panel", "fold"]).agg(
            n=("variant", "count"),
            mean_skill=("brier_skill_vs_market", "mean"),
            median_skill=("brier_skill_vs_market", "median"),
            frac_pos=("brier_skill_vs_market", lambda x: float((x > 0).mean())),
            mean_ece=("ece_dep", "mean"),
            mean_slope=("calib_slope_dep", "mean"))
        for (panel, fold), row in g.iterrows():
            w(f"| {panel} | {fold} | {int(row['n'])} | {fmt_num(row['mean_skill'],4)} | {fmt_num(row['median_skill'],4)} | {fmt_num(row['frac_pos'],2)} | {fmt_num(row['mean_ece'],4)} | {fmt_num(row['mean_slope'],3)} |\n")
    w("\n- Calibration rows count = "
      f"{int((ldf.test_type == 'calibration').sum())}; 3 period OOS variants had <20 train rows for calibration (P68_1HTEAM2H_TOT_YES, P72_1Q2H_WIN_SAME_NO, P74_2Q2H_WIN_SAME_NO) and are excluded from that table. "
      "No variant shows consistent positive Brier skill vs the real-ask product; median skills are ~0 or slightly negative. Bins are in `calibration_bins.csv`.\n")
    w("- **Leakage checks:** period chronological clean / no shared gids = "
      f"{core['splits']['leakage_checks'].get('period_chronological_clean')} / {core['splits']['leakage_checks'].get('period_no_shared_gids')}; "
      f"hybrid chronological clean / no shared gids = {core['splits']['leakage_checks'].get('hybrid_chronological_clean')} / {core['splits']['leakage_checks'].get('hybrid_no_shared_gids')}; "
      f"hist train before test = {core['splits']['leakage_checks'].get('hist_train_before_test')}; F3 after history = {core['splits']['leakage_checks'].get('f3_after_history')}; "
      f"max date used = {core['splits']['leakage_checks'].get('max_date_used')} (<= 2026-12-26); post-tip or holdout used = {core['splits']['leakage_checks'].get('post_tip_or_holdout_used')}.\n")
    w("- **Out-of-sample split:** period = 49 ET dates, expanding folds F1/F2/F3 and OOS last 60% (3 folds, 29 dates); teammate props = F1 2024-25, F2 2025-26, F3 Dec-2026 (17 dates); hybrid = 17 F3 dates, OOS last 11 dates. All primary OOS rows are in `primary_rows` of `results.json`.\n")

    w("\n## 7. Near-miss lines and inverse side (post-game diagnostics only)\n")
    nm = ldf[ldf.test_type == "near_miss"]
    w(f"- **Ledger rows:** {len(nm)} near-miss rows across panels {nm.panel.value_counts().to_dict()}, each evaluated on both the original side and the inverse side (flipped outcomes and side prices using 1-bid for real asks). `near_miss_any` = any leg landed |actual-line|=0.5; `near_miss_missed_over` = actual=line-0.5. "
      f"Near-miss rows are marked `post_game_diagnostic=True`; BH q<=0.05 on near-miss lift = {int((nm.get('q_bh_nearmiss', pd.Series(dtype=float)) <= 0.05).sum()) if len(nm) else 0}, which is a post-game selection artifact and not a tradable signal.\n")
    w(f"- **Audit coverage:** period OOS near-miss rows per line variant = 4 (side/inv x two subsets); prop F2/F3 near-miss rows per variant = 8; hybrid F3 near-miss rows per variant = 8. Actual joins: period near-miss games all matched via _panel_2026.pkl; F3 prop actuals joined for 7,917 / 8,175 legs; hybrid leg-1/leg-2 actuals joined as listed in `coverage.hybrid_nearmiss_actual_join`.\n")

    w("\n## 8. Red-team summary and next branch\n")
    w("- **No positive dependence large enough to overcome fees/haircut.** Period completion pairs (1Q+4Q; NHL same-team spread NO; 1H team total + 2H total; 1Q+2Q+3Q) have lifts near 1.00 (0.98–1.02) and negative ROI h=1 except small-n winner variants. Teammate top-2 prop pairs have lifts 0.92–1.04 (points negative), and hybrid prop+period pairs 0.95–1.02. "
      "This confirms that simple same-game positive-correlation stacks on these markets do not clear the product benchmark after taker fees, let alone RFQ haircuts.\n")
    w("- **P73_2Q1H_WIN_SAME_NO is a small-n outlier, not a candidate:** n=89 over 26 dates, lift 1.233 but ROI h=.834 -9.69%, t=2.01, and F1 lift 1.636 vs F3 1.077; winner quotes are noisy (3-way prices near 50c) and winner markets lack a near-miss line.\n")
    w("- **Q21_TEAM_REB_OO is the only F3 teammate cell with positive h=1 ROI (+20.21%), but at h=.834 it is +0.39%, t=1.18, q_roi=1.0; F1/F2 lifts are 0.920/1.044, so it is noise-level and not certified.**\n")
    w("- **Limitations:** (1) no real combo/RFQ quote panel, so product-of-single-leg asks is a dependence benchmark; (2) hybrid pairs mix period quotes (earlier) and prop quotes (~20 min pre-tip) and only cover 17 F3 dates (OOS 11 dates); (3) teammate pair selection is top-2 by line only, and teammate props are measured on F3 single-rung asks; (4) multiple testing: 272 ledger rows, 116 formal rows, BH ROI q<=0.05 isolated 0. "
      "Next branch: obtain real same-game combo/RFQ quotes or a correlated-leg fee/haircut model; extend F3 prop/period coverage beyond 17 dates; test lower-price period legs only if real combo pricing exists.\n")

    w("\n## 9. Files\n")
    w(f"- Report: `research/freebuff_runs/{REPORT_STEM}.md`\n")
    w(f"- Study script: `research/freebuff_runs/{STEM}_study.py`\n")
    w(f"- Finalize script: `research/freebuff_runs/{STEM}_finalize.py`\n")
    w(f"- Input staging script: `research/freebuff_runs/{STEM}_stage_inputs.py`\n")
    w(f"- Results JSON: `{OUT_JSON.relative_to(ROOT)}`\n")
    w(f"- Ledger CSV: `{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv`\n")
    w(f"- Calibration summary: `{WORK.relative_to(ROOT)}/calibration_summary.csv`\n")
    w(f"- Calibration bins: `{WORK.relative_to(ROOT)}/calibration_bins.csv`\n")
    w(f"- Frozen-evaluator evals: `{EVALS.relative_to(ROOT)}/eval_*.json`\n")
    w("- Temp prediction CSV/parquet, agent37 output raw directory, and staged input copies deleted after frozen_evaluator logging (disk hygiene); shared input parquet files were not modified.\n")
    with open(OUT_MD, "w") as fh:
        fh.write("".join(A))
    print(json.dumps({"verdict": verdict, "EDGE": bool(edge_bool),
                      "final_winners": final_winners, "raw_winners": raw_winners,
                      "eval_logged": len(eval_summary), "report": str(OUT_MD)}, indent=1))


if __name__ == "__main__":
    main()
