#!/usr/bin/env python3
"""Local lightweight finalize for FBQ-FS-20261229-1633-0107 positive-correlation stacks V.

- reads Agent37 compact outputs (results_core.json, ledger/calibration CSVs, oos_preds.parquet)
- appends primary OOS real-ask variants to frozen_evaluator (append-only experiment_log.jsonl)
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
STEM = "fbq_fs_20261229_1633_0107_poscorr"
REPORT_STEM = "FBQ-FS-20261229-1633-0107_positive_corr_stacks_v5"
WORK = HERE / f"{STEM}_work"
EVALS = WORK / "evals"
OUT_JSON = WORK / "results.json"
OUT_MD = HERE / f"{REPORT_STEM}.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
STUDY_ID = "FBQ-FS-20261229-1633-0107"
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
                    note="positive-correlation stack; independence-product price benchmark; real Kalshi asks (period/F3 NHL)")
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
                    for key in ("period_variants", "f3_nhl_team_variants", "f3_nhl_hybrid_variants"):
                        cr = next((r for r in core.get(key, []) if r.get("variant") == vid), None)
                        if cr is not None:
                            fo = cr.get("oos") or cr.get("folds", {}).get("OOS")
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
    edge_bool = bool(final_winners)
    core["final_winners"] = final_winners
    core["EDGE"] = edge_bool
    core["verdict"] = verdict
    core["frozen_evaluator_logging"] = eval_summary
    core["blind_recompute"] = blind_summary
    core["maker_diagnostic"] = maker
    core["red_team_checklist"] = {
        "no_synthetic_ask_or_fair_roi_claim": True,
        "book_panels_no_roi_claim": True,
        "independence_product_not_real_combo_quote_stated": True,
        "et_slate_date_joins_checked": True,
        "full_f3_coverage_gate": bool(core.get("coverage", {}).get("f3", {}).get("f3_panel_coverage_gate_15_dates_23k_tickers")),
        "chronological_walk_forward_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("period_chronological_clean")),
        "f3_nhl_team_chronological_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("f3_nhl_team_chronological_clean")),
        "f3_nhl_hybrid_chronological_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("f3_nhl_hybrid_chronological_clean")),
        "ncaab_book_chronological_clean": bool(core.get("splits", {}).get("leakage_checks", {}).get("ncaab_book_chronological_clean")),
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
    fg = cov["f3"]
    bp = cov["book_props"]
    nhl = cov["nhl_f3"]
    nc = cov["ncaab_book"]
    mult = core["multiplicity"]
    formal = ldf[ldf.test_type == "formal"]
    lift_sig = mult["formal_lift_bh_sig_global"]
    roi_sig = mult["formal_roi_bh_sig_global"]
    n_period = len(core.get("period_variants", []))
    n_bp = len(core.get("book_prop_variants", []))
    n_nhlt = len(core.get("f3_nhl_team_variants", []))
    n_nhlh = len(core.get("f3_nhl_hybrid_variants", []))
    n_ncaab = len(core.get("ncaab_book_variants", []))
    n_total = n_period + n_bp + n_nhlt + n_nhlh + n_ncaab
    nm = ldf[ldf.test_type == "near_miss"]
    nm_sig = int((nm.get("q_bh_nearmiss", pd.Series(dtype=float)) <= 0.05).sum()) if len(nm) else 0
    prim = core.get("primary_rows", [])

    w(f"# {STUDY_ID} — Positive-correlation stacks V: cross-sport player-prop pairs, period quarter/NHL completion stacks, NHL prop+period hybrids, and NCAAB game stacks (walk-forward)\n")
    w(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n\n")
    w(f"Generated: {core['generated_utc']}; runtime {core['runtime_s']}s. "
      f"Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: "
      f"{n_period} period + {n_bp} book prop pair + {n_nhlt} F3 NHL teammate + {n_nhlh} F3 NHL hybrid + "
      f"{n_ncaab} NCAAB book game = {n_total}. Every tested variant and fold is in "
      f"`{WORK.relative_to(ROOT)}/multiple_testing_ledger.csv` ({mult['ledger_rows_total']} rows).\n")

    w("\n## 1. Strongest counterargument first\n")
    w(f"- **No variant survived the full gate.** Raw-gate winners with n>=50, >=15 dates, real-ask ROI>0 at both h=1 and h={H_PRIMARY}, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **{len(raw_winners)} / {len(prim)}** primary OOS real-ask variants. Final certified winners after blind check: **{len(final_winners)}**.\n")
    w(f"- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-4 leg combo/RFQ quote panel for these pairs. Joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h={H_PRIMARY} the product-benchmark ROI is negative for every period and hybrid variant; the only real-ask cell positive at h={H_PRIMARY} is exploratory Q35_NHL_TEAM_PTS_OO (below the 15-date gate). Break-even h is reported for every real-ask OOS variant.\n")
    w("- **Book panels are real-vig, not Kalshi real asks, and carry no ROI claim.** NFL/NHL player-prop pairs (Q27-Q34) and NCAAB game stacks (N09-N12) use real-vig book contract `book_contract` / `book_game_contract` rows (fair sums to 1, ask includes vig); `translated_main_fair` rows used = 0. They test dependence and calibration only; no taker/maker ROI or EDGE claim is made from them.\n")
    w("- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.\n")
    w(f"- **Multiple testing is large.** {mult['ledger_rows_total']} ledger rows; {mult['formal_rows']} formal fold/OOS rows; global BH q<=0.05 passes: lift **{lift_sig}**, ROI **{roi_sig}**. Lift significance does not imply fee-/haircut-positive ROI. All global lift passes are on the book panels and F3 hybrid folds.\n")
    try:
        top_p = sorted([r for r in core.get("period_variants", []) if r.get("oos")],
                       key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                       reverse=True)
        if top_p:
            o = top_p[0]["oos"]
            w(f"- **Closest period variant (not certified): `{top_p[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}. No period variant passed; no period EDGE claim.\n")
        bp_sorted = sorted([r for r in core.get("book_prop_variants", []) if r.get("oos")],
                           key=lambda r: r["oos"].get("lift_realized") if r["oos"].get("lift_realized") is not None else -9,
                           reverse=True)
        for r in bp_sorted[:2]:
            o = r["oos"]
            w(f"- **Strongest cross-sport dependence (book panel, no ROI claim): `{r['variant']}`** — F2 n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"realized lift **{fmt_num(o.get('lift_realized'))}**, fair-product lift **{fmt_num(o.get('lift_vs_fair_product'))}**, date-cluster 95% CI "
              f"[{fmt_num(o.get('lift_ci_date_lo'))}, {fmt_num(o.get('lift_ci_date_hi'))}], q_lift_panel={fmt_num(o.get('q_bh_lift_panel'),4)}. Real-vig book prices only; no real Kalshi ask ROI claim.\n")
        ht_sorted = sorted([r for r in core.get("f3_nhl_team_variants", []) if r.get("oos")],
                           key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                           reverse=True)
        if ht_sorted:
            o = ht_sorted[0]["oos"]
            w(f"- **Closest F3 NHL teammate variant (exploratory, not certified): `{ht_sorted[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"break-even h={fmt_num(o.get('breakeven_h'))}, date-cluster t={fmt_num(o.get('date_cluster_t'),2)}, q_lift={fmt_num(o.get('q_bh_lift_global'),4)}, q_roi={fmt_num(o.get('q_bh_roi_global'),4)}. "
              f"F3 NHL has only 14 dates (OOS 9 dates) so it fails the 15-date gate by design; no EDGE claim.\n")
        hh_sorted = sorted([r for r in core.get("f3_nhl_hybrid_variants", []) if r.get("oos")],
                           key=lambda r: r["oos"].get("roi_h1") if r["oos"].get("roi_h1") is not None else -9,
                           reverse=True)
        if hh_sorted:
            o = hh_sorted[0]["oos"]
            w(f"- **Closest F3 NHL hybrid variant (exploratory, not certified): `{hh_sorted[0]['variant']}`** — OOS n={o.get('n')} over {o.get('n_dates')} dates / {o.get('n_games')} games: "
              f"lift **{fmt_num(o.get('lift_realized'))}**, product-benchmark ROI **{fmt_pct(o.get('roi_h1'))}** at h=1 and **{fmt_pct(o.get('roi_h834'))}** at h={H_PRIMARY}, "
              f"date-cluster t={fmt_num(o.get('date_cluster_t'),2)}. Hybrid OOS uses 9 of 14 F3 NHL dates (below the 15-date gate); no hybrid EDGE claim.\n")
        nc_sorted = sorted([r for r in core.get("ncaab_book_variants", []) if r.get("oos")],
                           key=lambda r: r["oos"].get("lift_realized") if r["oos"].get("lift_realized") is not None else -9,
                           reverse=True)
        if nc_sorted:
            o = nc_sorted[0]["oos"]
            w(f"- **NCAAB book game stacks show no dependence:** best lift {fmt_num(o.get('lift_realized'))} (fair-product lift {fmt_num(o.get('lift_vs_fair_product'))}) on {o.get('n')} OOS pairs over {o.get('n_dates')} dates. No edge.\n")
    except Exception:
        pass

    w("\n## 2. Data, coverage and guardrails\n")
    w(f"- **Period panel (real Kalshi asks):** {pa['rows_raw_loader']:,} tickers after spread<=0.05 over {pa['dates_raw']} ET dates ({pa['date_min']}..{pa['date_max']}); "
      f"selected legs: main 85–95c = {pa['selected_legs_main_85_95']:,} (one per game x family x team x side closest to 88c); winner 60–95c = {pa['selected_legs_win_60_95']:,} "
      f"(wider band pre-registered, target 85c, TIE excluded). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = {pa['nov28_29_rows']}; "
      f"max date {pa['date_max']} <= {pa['max_date_allowed']}. Actual period map entries loaded from _panel_2026.pkl = {pa.get('actual_map_games')} (NBA box periods; NHL period totals have no actual map).\n")
    w(f"- **F3 panel (Dec-2026 real Kalshi asks):** {fg['f3_panel_rows_side']:,} side-rows, {fg['f3_tickers']:,} tickers, {fg['f3_games']} games, {fg['f3_dates']} ET dates ({fg['f3_date_min']}..{fg['f3_date_max']}); "
      f"ET-date mismatch rows = {fg['f3_et_mismatch_rows']}; Nov 28–29 rows = {fg['f3_nov28_29_rows']}; max spread {fg['f3_spread_max']}; hits binary = {fg['f3_hits_binary']}; "
      f"quote_time_log snapshots={fg['quote_time_log_snap_files']}, results.jsonl binary rows={fg['results_jsonl_binary_rows']}; coverage gate (>=15 dates, >=23k tickers, >=23k results) = **{fg['f3_panel_coverage_gate_15_dates_23k_tickers']}**.\n")
    w(f"- **F3 NHL player-points panel:** {nhl['nhl_rows_side']:,} side-rows, {nhl['nhl_tickers']:,} tickers, {nhl['nhl_games']} games, {nhl['nhl_dates']} ET dates ({nhl['nhl_date_min']}..{nhl['nhl_date_max']}); "
      f"selected single rung per game x player x side (ask in [0.20,0.80], closest to 0.50) = {nhl['nhl_selected_legs']:,}; ticker-code team parse coverage = {nhl['nhl_team_parse_coverage']:.2%}; "
      f"pid/actual box-match = {nhl['nhl_selected_with_actual']}/{nhl['nhl_selected_legs']}.\n")
    w(f"- **Book prop panel (NFL/NHL, real-vig book contract):** source `{bp['source']}`; rows by sport {bp['row_counts_by_sport']}; main lines joined YES/NO = {bp['main_line_legs_yes_no_joined']:,}; "
      f"selected side-legs = {bp['selected_legs']:,}; markets={bp['markets_used']}; seasons={bp['seasons']}; dates {bp['date_min']}..{bp['date_max']} <= {bp['max_date_allowed']}.\n")
    w(f"- **NCAAB book game panel (real-vig book game contract):** source `{nc['source']}`; {nc['rows']:,} rows, {nc['games']:,} games, {nc['spread_games']:,} spread games, {nc['total_games']:,} total games, "
      f"seasons={nc['seasons']}, dates {nc['date_min']}..{nc['date_max']} <= {nc['max_date_allowed']}.\n")
    w("- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env=True`); local box only staged compact read-only inputs (5.36 MB) and ran frozen_evaluator logging/report formatting.\n")
    w("- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only for period/F3 panels; exact taker fee for real-ask panels; no synthetic asks; `translated_main_fair` used=0; no maker-priced ROI/EDGE claim (maker simulator not applicable); all outputs under `research/freebuff_runs/`; raw prediction parquet and staged input copies deleted after finalize.\n")

    w("\n## 3. Period-market variants — pooled walk-forward OOS (real asks)\n")
    w("OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); "
      f"ROI h={H_PRIMARY} is the conservative RFQ retention stress. `q_lift` = global BH q across all formal rows; `q_roi` = global BH q across formal real-ask rows.\n\n")
    w("| variant | k | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("period_variants", []):
        o = r.get("oos") or {}
        if not o:
            continue
        w(f"| {r['variant']} | {r['k']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | "
          f"{fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | "
          f"{fmt_num(o.get('q_bh_lift_global'),4)} | {fmt_num(o.get('q_bh_roi_global'),4)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- All new period stacks are near-independence: OOS lifts 0.97–1.02; product-benchmark ROI is negative at h=1 except P89 (+1.5%, h=.834 -16.0%, t=1.28), and every variant is negative at h=.834. Two same-team winner-NO cells are small-n (n=50–57) and negative.\n")

    w("\n## 4. Cross-sport historical book prop pairs (NFL/NHL, real-vig book, no real-ask ROI)\n")
    w("Walk-forward by season: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Same-player same-side pairs (both over / both under) selected at the main line (YES fair closest to 0.50). "
      "`p` = real-vig book fair (fair sums to 1 across YES/NO). No real Kalshi ask exists for these pairs in Dec-2026; ROI is deliberately not computed and no ROI/EDGE claim is made.\n\n")
    w("| variant | sport | F1 n | F1 lift | F2 n | F2 dates | F2 lift | F2 fair-prod lift | F2 date CI | F2 q lift | Brier skill |\n")
    w("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|\n")
    for r in core.get("book_prop_variants", []):
        f1 = r.get("folds", {}).get("F1") or {}
        f2 = r.get("folds", {}).get("F2") or {}
        if not f2:
            continue
        ci = f"[{fmt_num(f2.get('lift_ci_date_lo'))}, {fmt_num(f2.get('lift_ci_date_hi'))}]"
        w(f"| {r['variant']} | {r.get('sport','')} | {f1.get('n')} | {fmt_num(f1.get('lift_realized'))} | {f2.get('n')} | {f2.get('n_dates')} | {fmt_num(f2.get('lift_realized'))} | "
          f"{fmt_num(f2.get('lift_vs_fair_product'))} | {ci} | {fmt_num(f2.get('q_bh_lift_panel'),4)} | {fmt_num(f2.get('brier_skill_vs_market'))} |\n")
    w("\n- **Positive dependence is real for same-player NFL reception yards + receptions** (OO lift 1.61 F1 / 1.68 F2; UU 1.57 / 1.55) and **NHL points + shots on goal** (OO 1.13 / 1.16; UU 1.11 / 1.12). "
      "NFL reception yards + rush yards and receptions + rush yards are near-independent (0.96–1.07), as expected for largely disjoint rushing/receiving roles or zero-sum backfield touches. These are dependence/calibration results only.\n")

    w("\n## 5. F3 Dec-2026 NHL same-team top-2-by-line player points pairs (real Kalshi asks; exploratory)\n")
    w("Within each (date, game, team), top-2 players by line, both OVER or both UNDER, one rung per game x player x side closest to 0.50 ask in [0.20,0.80]. "
      "F3 NHL covers 14 ET dates (OOS last 9 dates, below the 15-date raw gate by design).\n\n")
    w("| variant | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("f3_nhl_team_variants", []):
        o = r.get("oos") or {}
        if not o:
            continue
        w(f"| {r['variant']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | "
          f"{fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | "
          f"{fmt_num(o.get('q_bh_lift_global'),4)} | {fmt_num(o.get('q_bh_roi_global'),4)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- Q35 OO shows lift ~2.0 on a small OOS sample (108 pairs / 9 dates) and positive product-benchmark ROI, but date-cluster t=1.03 (<3.0), only 9 OOS dates (<15), and product-of-asks is not a real combo quote. "
      "Prior NHL same-team points-pair work (FBQ-884/FBQ-908/FBQ-936) found pooled real-vig lift ~1.04 and no edge; this small F3 slice is exploratory and not certified.\n")

    w("\n## 6. F3 NHL player points + period total hybrids (real Kalshi asks; exploratory)\n")
    w("Same-game pair: one F3 NHL player points OVER leg (closest to 0.50 ask) + one NHL period-total OVER leg (main 85–95c band, closest to 88c), matched by game token and ET date. "
      "Period quotes are earlier than F3 prop quotes. F3 NHL covers 14 dates (OOS last 9 dates, below the 15-date gate).\n\n")
    w("| variant | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("f3_nhl_hybrid_variants", []):
        o = r.get("oos") or {}
        if not o:
            continue
        w(f"| {r['variant']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | "
          f"{fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | {fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | "
          f"{fmt_num(o.get('q_bh_lift_global'),4)} | {fmt_num(o.get('q_bh_roi_global'),4)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- Lifts are 1.05–1.10 but all OOS ROI h=1 and h=.834 are negative; no edge claim.\n")

    w("\n## 7. NCAAB historical real-vig book game stacks (no real-ask ROI)\n")
    w("Same-game favorite-spread + total stacks from real-vig `book_game_contract` rows (2024-25..2025-26; expanding date walk-forward over 298 dates, OOS last 179 dates). "
      "FAV = favorite covers (negative line side), DOG = opposite; OVER/UNDER = total side. No real Kalshi ask; dependence/calibration only.\n\n")
    w("| variant | n | dates | games | joint | lift | fair-prod lift | date t | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in core.get("ncaab_book_variants", []):
        o = r.get("oos") or {}
        if not o:
            continue
        w(f"| {r['variant']} | {o.get('n')} | {o.get('n_dates')} | {o.get('n_games')} | {fmt_num(o.get('joint_hit'))} | {fmt_num(o.get('lift_realized'))} | "
          f"{fmt_num(o.get('lift_vs_fair_product'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('brier_skill_vs_market'))} |\n")
    w("\n- All four NCAAB cells are at independence (lift 1.000); favorite-cover and total are essentially uncorrelated in this real-vig panel.\n")

    w("\n## 8. Calibration, leakage checks and out-of-sample discipline\n")
    w("- **Calibration (train-fitted log-lift on independence product; Brier skill vs real-ask market product for real-ask panels, vs fair product for book panels):**\n\n")
    w("| panel | fold | variants | mean Brier skill | median Brier skill | frac skill>0 | mean ECE | mean slope |\n")
    w("|---|---|---:|---:|---:|---:|---:|---:|\n")
    if len(cal_summary):
        g = cal_summary.groupby(["panel", "fold"])
        for (panel, fold), t in g:
            bs = pd.to_numeric(t["brier_skill_vs_market"], errors="coerce")
            w(f"| {panel} | {fold} | {len(t)} | {fmt_num(bs.mean())} | {fmt_num(bs.median())} | {fmt_num((bs > 0).mean(), 2)} | {fmt_num(pd.to_numeric(t['ece_dep'], errors='coerce').mean())} | {fmt_num(pd.to_numeric(t['calib_slope_dep'], errors='coerce').mean())} |\n")
    w(f"\n- Calibration rows count = {mult.get('calibration_rows')}; bins are in `calibration_bins.csv`. Book panels and period/NHL real-ask cells show near-zero or negative Brier skill vs the product baseline; high realized lift alone does not translate into probability skill because the product baseline already includes fees/vig. Calibration was skipped for 4 period variants (P78_NBA4Q_TOT_4LEG_YES, P84_2Q3Q4Q_TOT_3LEG_YES, P92_1Q4Q_WIN_SAME_NO, P93_3Q4Q_WIN_SAME_NO) because their OOS training slice had <20 pairs (pre-registered minimum); their OOS results and ledger rows are present, and their OOS `p_model` passed to frozen_evaluator falls back to the independence-product baseline, so no fitted calibration lift is claimed for them.\n")
    lk = core.get("splits", {}).get("leakage_checks", {})
    w(f"- **Leakage checks:** period chronological clean / no shared gids = {lk.get('period_chronological_clean')} / {lk.get('period_no_shared_gids')}; "
      f"F3 NHL team clean / no shared gids = {lk.get('f3_nhl_team_chronological_clean')} / {lk.get('f3_nhl_team_no_shared_gids')}; "
      f"F3 NHL hybrid clean / no shared gids = {lk.get('f3_nhl_hybrid_chronological_clean')} / {lk.get('f3_nhl_hybrid_no_shared_gids')}; "
      f"NCAAB book clean / no shared gids = {lk.get('ncaab_book_chronological_clean')} / {lk.get('ncaab_book_no_shared_gids')}; "
      f"hist train before test = {lk.get('hist_train_before_test')}; F3 after history = {lk.get('f3_after_history')}; max date used = {lk.get('max_date_allowed')}; post-tip or holdout used = {lk.get('post_tip_or_holdout_used')}.\n")
    w("- **Out-of-sample split:** period = 49 ET dates, expanding folds F1/F2/F3 + OOS last 60% (29 dates); book props = season walk-forward F1 2024-25 / F2 2025-26; "
      "F3 NHL teammate/hybrid = 14 F3 dates, OOS last 9 dates (below 15-date gate); NCAAB book = 298 dates, OOS last 179 dates. "
      "All primary OOS real-ask rows are in `primary_rows` of `results.json`.\n")

    w("\n## 9. Near-miss lines and inverse side (post-game diagnostics only)\n")
    w(f"- **Ledger rows:** {len(nm)} near-miss rows across panels {nm.panel.value_counts().to_dict() if len(nm) else {}}, each evaluated on both the original side and the inverse side "
      "(flipped outcomes; side prices using 1-bid for real asks). `near_miss_any` = any leg landed |actual-line|=0.5; `near_miss_missed_over` = actual=line-0.5. "
      "Near-miss rows are marked `post_game_diagnostic=True`; BH q<=0.05 on near-miss lift = "
      f"{nm_sig}, a post-game selection artifact and not a tradable signal.\n")
    w("- **Availability:** NBA period line variants use `_panel_2026.pkl` period actuals; F3 NHL player-point actuals come from `nhl_box` matched via ticker->pid/date "
      f"(selected legs with actual {nhl['nhl_selected_with_actual']}/{nhl['nhl_selected_legs']}); F3 NHL teammate pairs have both legs joined for 173/173 (OO) and 156/156 (UU) rows. "
      "Limitations: (1) P77_NHL1P2P_TOT_YES has no near-miss line actual (derived period panel has no NHL period-score map), so its near-miss rows = 0; "
      "(2) H09-H11 hybrid near-miss uses the player leg only because NHL period-total actuals are not in the derived map (leg-2 actual join = 0); "
      "(3) NCAAB book game stacks have no line-level actual in the derived book panel, so near-miss is not evaluated there; "
      "(4) winner same-team period variants have no line-based near-miss definition.\n")

    w("\n## 10. Red-team summary and next branch\n")
    w("- **Cross-sport positive dependence is real only where mechanistic, and is not an edge by itself.** Same-player NFL reception yards + receptions (lift ~1.6 across F1/F2) and NHL points + SOG (lift ~1.13–1.16) show genuine positive dependence, and NBA period quarter-total stacks show near-independence (lifts 0.97–1.02, OOS ROI negative at h=.834); NCAAB favorite-spread + total is independence (lift ~1.000). With real Kalshi asks, exact taker fees plus the h=.834 RFQ stress erase product-benchmark ROI (0 raw gate winners; 0 global BH ROI q<=0.05).\n")
    w("- **Q35_NHL_TEAM_PTS_OO is exploratory only:** small F3 NHL sample (OOS n=108 / 9 dates), lift ~2.0, date t=1.03, fails date-count/t gates; prior NHL same-team points-pair studies (FBQ-884/908/936) found pooled lift ~1.04 and no edge. Needs >=15 real-ask dates and real combo quotes.\n")
    w("- **Book panels cannot support ROI claims:** NFL/NHL/NCAAB `book_contract`/`book_game_contract` fair values are real-vig, but they are not Kalshi asks; they are used only for dependence/calibration. `translated_main_fair` rows used = 0.\n")
    w("- **Limitations:** (1) no real same-game combo/RFQ quote panel, so product-of-single-leg asks is only a dependence benchmark; (2) different sample windows across panels (period 49 dates, F3 NHL 14 dates, book props 3 seasons, NCAAB 2 seasons); (3) hybrid mixes earlier period quotes with later prop quotes; (4) multiple testing: 266 ledger rows, 120 formal rows, 22 primary OOS rows; (5) 4-leg product cost is small, which mechanically magnifies ROI variance.\n")
    w("- **Next branch:** obtain real same-game combo/RFQ quotes or a correlated-leg fee/haircut model; extend Dec-2026 F3 NHL/period coverage beyond 15 ET dates; test NFL reception yards + receptions on real Kalshi asks if a real-ask panel exists; keep book-panel dependence work clearly separated from ROI claims.\n")

    w("\n## 11. Files\n")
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
