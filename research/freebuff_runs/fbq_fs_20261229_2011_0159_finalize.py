#!/usr/bin/env python3
"""FBQ-FS-20261229-2011-0159 finalize: compact JSON, ledger copy, markdown report."""
from __future__ import annotations

import ast
import json
import math
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "fbq_fs_20261229_2011_0159_work"
EV = WORK / "evals"
STUDY = "FBQ-FS-20261229-2011-0159"
JSON_OUT = FR / "FBQ-FS-20261229-2011-0159_prop_markets_alt_lines.json"
MD_OUT = FR / "FBQ-FS-20261229-2011-0159_prop_markets_alt_lines.md"
LEDGER_OUT = FR / "FBQ-FS-20261229-2011-0159_multiple_testing_ledger.csv"


def fmt(x, pct=False, nd=2):
    try:
        v = float(x)
    except Exception:
        return "n/a"
    if not math.isfinite(v):
        return "n/a"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def num(x, nd=4):
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def ci(txt):
    try:
        v = ast.literal_eval(txt) if isinstance(txt, str) else txt
        lo, hi = float(v[0]), float(v[1])
        if not (math.isfinite(lo) and math.isfinite(hi)):
            return None, None
        return lo, hi
    except Exception:
        return None, None


def main():
    for p in [JSON_OUT, MD_OUT, LEDGER_OUT]:
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target exists: {p}")

    r = json.loads((WORK / "results.json").read_text())
    cov = json.loads((WORK / "inputs" / "coverage_audit.json").read_text())
    fe = pd.read_csv(WORK / "frozen_eval_summary.csv")
    L = pd.read_csv(WORK / "multiple_testing_ledger.csv")
    F = L[L["in_bh"].astype(bool)].copy()
    nm = pd.read_csv(WORK / "near_miss_diagnostics.csv")
    cal = pd.read_csv(WORK / "calibration_summary.csv")
    blind = {}
    for p in sorted(EV.glob("blind_result_*.json")):
        blind[p.stem.replace("blind_result_", "")] = json.loads(p.read_text())
    shutil.copy2(WORK / "multiple_testing_ledger.csv", LEDGER_OUT)

    mt = r["multiple_testing"]
    leak = r["leakage_checks"]
    sample = r["sample"]
    model_recs = r["model_records"]
    cal_overall = r["calibration_overall"]
    inv_diag = r["inverse_side_diagnostics"]
    viol = r["monotonicity_violation_summary"]

    # top positive rows (formal, n>=30 and all positive)
    pos = F[F["roi_post_fee"] > 0].copy()
    pos = pos.sort_values("roi_post_fee", ascending=False)
    pos_rows = []
    for _, x in pos.iterrows():
        lo, hi = ci(x["roi_boot95_date"])
        pos_rows.append({
            "variant_id": x["variant_id"], "fold": x["fold"], "n": int(x["n"]),
            "n_dates": int(x["n_dates"]), "ask_mean": num(x["ask_mean"], 4),
            "hit_rate": num(x["hit_rate"], 4), "roi_post_fee": num(x["roi_post_fee"], 6),
            "roi_ci_date_lo": num(lo, 6), "roi_ci_date_hi": num(hi, 6),
            "cluster_t_date": num(x["cluster_t_date"], 4),
            "bh_q_two_sided": num(x["bh_q_two_sided"], 6),
            "holm_p_two_sided": num(x["holm_p_two_sided"], 6),
            "bh_q_one_sided": num(x["bh_q_one_sided"], 6),
        })

    blind_summary = []
    for k, b in blind.items():
        blind_summary.append({
            "slice": k,
            "result": b.get("result"),
            "reproduction_ok": b.get("reproduction_ok"),
            "promotion_edge": b.get("promotion_edge"),
            "label_sanity": b.get("label_sanity"),
            "split": b.get("split", {}).get("status"),
            "n_claims_match": sum(1 for c in b.get("comparisons", []) if c.get("status") == "MATCH"),
            "n_claims_diff": sum(1 for c in b.get("comparisons", []) if c.get("status") == "DIFF"),
        })

    fe_rows = []
    for _, x in fe.iterrows():
        fe_rows.append({
            "slice": x["slice"], "n": int(x["n"]), "hit_rate": num(x["hit_rate"], 4),
            "roi_post_fee": num(x["roi_post_fee"], 6),
            "brier_skill_vs_market": num(x["brier_skill_vs_market"], 6),
            "label_sanity": x["label_sanity"], "blind_result": x["blind_result"],
            "blind_reproduction_ok": bool(x["blind_reproduction_ok"]),
        })

    compact = {
        "study_id": STUDY,
        "family": "prop_markets_alt_lines",
        "focus_sport": "ALL",
        "objective": r["objective"],
        "generated_pt": r["generated_pt"],
        "data_cutoff_et": r["data_cutoff_et"],
        "verdict": r["verdict"],
        "verdict_reason": r["verdict_reason"],
        "n_new_variants_tested": r["n_new_variants_tested"],
        "multiple_testing": mt,
        "sample": sample,
        "fold_checks": r["fold_checks"],
        "leakage_checks": leak,
        "model_records": model_recs,
        "calibration_overall": cal_overall,
        "near_miss_diagnostics_hist": r["near_miss_diagnostics_hist"],
        "near_miss_by_sport_market_hist_alt": r["near_miss_by_sport_market_hist_alt"],
        "inverse_side_diagnostics": inv_diag,
        "monotonicity_violation_summary": viol,
        "positive_roi_formal": pos_rows,
        "top_formal_by_roi": r["top_formal_by_roi"],
        "frozen_eval_summary": fe_rows,
        "blind_recompute_summary": blind_summary,
        "multiplicity_frozen": json.loads((WORK / "multiplicity_frozen.json").read_text()),
        "canonical_slices": [
            {"name": c["name"], "variant_id": c["variant_id"], "fold": c["fold"], "n": c["n"],
             "raw_dump_deleted": True}
            for c in r["canonical_slices"]],
        "coverage_audit": {
            "multi_date_gate_15dates_23klegs": cov["multi_date_gate_15dates_23klegs"],
            "quote_time_log": cov["quote_time_log"],
            "results_jsonl": cov["results_jsonl"],
            "f3_full_panel": cov["f3_full_panel"],
            "f3_prop_panel": cov["f3_prop_panel"],
            "hist_prop_panel": cov["hist_prop_panel"],
        },
        "limitations": r["limitations"],
        "next_branches": r["next_branches"],
    }
    JSON_OUT.write_text(json.dumps(compact, indent=2, default=str) + "\n")

    # ---------------- markdown ----------------
    A = []
    def add(x):
        A.append(x)
    add("# FBQ-FS-20261229-2011-0159 — prop_markets_alt_lines (ALL sports): new walk-forward alt-line variants, near-miss lines and inverse sides")
    add("")
    add("**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`; research only).")
    add(f"**Study:** {STUDY} (family `prop_markets_alt_lines`; focus sport ALL). **Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26.")
    add("Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits (`game_model.py`, `picks.py` untouched), no git commit/push. All new files are inside `research/freebuff_runs/`.")
    add("")
    add("**Strongest result first:** 44 new predeclared variants were tested across **154 formal cells** (182 ledger rows incl. 28 calibration diagnostics). **Zero cells pass the EDGE gate.** The two positive cells with real-fee ROI are the known post-hoc WIN85 territory and both fail certification: (i) `G01_ncaab_spread_extreme_90_96_yes` Dec-2026 F3 real Kalshi, n=60 / 14 ET dates / mean ask 0.946 / hit **100%** / ROI **+4.69%**, date-cluster 95% CI [+4.15%, +5.27%], BH q≈0, Holm≈0 — but all-hit zero variance (t=\u221e), **14 dates < 15-date gate**, single-window post-hoc replication (prior WIN85 audit already flagged no independent season validation); (ii) `V14_nba_reb_35_45_85_90_yes` Dec-2026 F3, n=113 / 18 dates / mean ask 0.881 / hit **94.69%** / ROI **+6.31%**, date CI [+2.25%, +9.72%], date t=3.21, BH q=0.010 — but **Holm p=0.389** and one-sided BH q=0.077 fail, and it is the same post-hoc FBQ-WIN85 slice (historical real-vig hit 87.45% vs ~89.2% fee break-even in the prior audit; adjacent lines negative). `G03_ncaab_spread_all_90_96_yes` early-half n=92 / 11 dates +5.36% fails 15-date/Holm; full window +0.55% (CI spans 0). All near-miss adjacent-rung / inverse variants are **negative** (OOS hist near YES \u221213.72%, near NO \u22126.80%; F3_DEC near YES \u221211.36%, near NO \u22124.16%). Every positive-ROI cell is either small-n, zero-variance/post-hoc, or fails Holm/date-gate; the 78 BH-significant two-sided cells with ROI \u2264 0 are **significantly losing** cells, not edges.")
    add("")
    add("## 1. Hypotheses and new variants (44)")
    add("All variants were predeclared before scoring and counted in the multiple-testing ledger. Historical panel: real-vig consensus over/under asks; F3: real Kalshi asks. Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` per contract, flat-$1 stake; no maker ROI/EDGE claim.")
    add("")
    add("| Group | Variants | Definition |")
    add("|---|---|---|")
    add("| Baselines | V01–V02 | main-line YES / NO |")
    add("| Near-miss adjacent rung & inverse | V03–V08 | near rung YES/NO; near lower YES/NO; near higher YES/NO (inverse side) |")
    add("| High-prob alt bands | V09–V12 | near/far rung side ask 80–90c and 90–96c |")
    add("| WIN85 continuity | V13–V14 | alt NBA prop YES 85–90c excl. rebounds; NBA REB line 3.5–4.5 YES 85–90c |")
    add("| Consensus book count (hist) | V15–V16 | near lower YES where consensus books >=3 vs <=2 |")
    add("| Broken ladder / monotonicity | V17–V18 | higher rung fair_yes >= main fair_yes -> NO; lower rung fair_yes <= main fair_yes -> YES |")
    add("| Prior-game near-miss / rest context (hist) | V19–V26 | near lower YES / near higher NO after prior game = today main line \u00b10.5; rest <=1 day; prior hot/cold |")
    add("| Leak-free logistic ladder model | M1–M4 | OOS model edge >=2pp/5pp on alt / near / near-lower rungs |")
    add("| NCAAB & ALL-game alt lines (F3 real Kalshi) | G01–G14 | NCAAB spread extreme (rank>=10) / mid-alt (5–9) / all 90–96c YES; exact inverse NO; near rung (rank=2) YES/NO all asks; NCAAB total extreme/near; ALL-game extreme/near |")
    add("")
    add("## 2. Data, coverage, guardrails and leakage checks")
    add(f"- **Historical prop alt-ladder panel:** {sample['hist_rungs']:,} rungs / 576 dates (2023-09-07..2026-10-20), seasons 2023-24 50,851 / 2024-25 53,703 / 2025-26 61,430 / 2026-27 partial (NHL Oct-2026) 4,147; main 103,250 / near 49,690 / far 17,191; 9 sport\u00d7market ladders (NBA pts/reb/ast/tpm, NFL rec/rec_yds/rush_yds, NHL pts/sog). Real-vig consensus asks; `fair_eq_ask_rate=0.0`; `y == (actual > line)` consistency **1.0000**.")
    add(f"- **Dec-2026 F3 real Kalshi prop ladder:** {sample['f3_prop_rungs']:,} rungs / **19 ET dates** 2026-12-03..2026-12-26; main 7,569 / near 5,241 / far 2,995; NBA 4 prop series + NHL points; real Kalshi yes/no asks, spread \u22645c, `fair_eq_ask_rate=0.0`.")
    add(f"- **Dec-2026 F3 full cross-sport panel:** {sample['f3_full_rows_side_yes']:,} settled tickers (19 ET dates): NBA props, NCAAB game/spread/total, NHL points; ET slate_date = `America/New_York(game_start_utc)`, ET-date mismatch **{cov['f3_full_panel']['et_date_mismatch_vs_game_start_utc']}**, snapshot before tip **100%**.")
    add(f"- **CoS-064 F3 coverage gate:** quote_time_log Dec 3–26 ET **{cov['quote_time_log']['rows']:,} pregame rows / {cov['quote_time_log']['legs']:,} legs / {cov['quote_time_log']['et_dates']} ET dates**; results.jsonl finalized **{cov['results_jsonl']['dec2026_finalized_le_cutoff']:,} / {cov['results_jsonl']['settled_dates']} dates** -> 15+ dates / 23k+ legs gate **{cov['multi_date_gate_15dates_23klegs']}**. Not a single-date slice.")
    add(f"- **Folds (strictly chronological, zero game overlap):** F1 train 2023-24 -> test 2024-25; F2 2023-24..24-25 -> 2025-26; F3 2023-24..25-26 -> 2026-27 partial (NHL Oct-2026); OOS_hist = F1+F2+F3; F3_DEC = hist\u22642026-10-20 -> Dec-2026 real Kalshi props. Game-line rules evaluated on Dec-2026 full (03..26), early (03..15), late (16..26). `gid_overlap` F1/F2/F3/F3_DEC = **{leak['f1_gid_overlap']}/{leak['f2_gid_overlap']}/{leak['f3_gid_overlap']}/{leak['f3dec_gid_overlap']}**; train max dates precede test min dates (F1 {leak['f1_train_date_max']}<{leak['f1_test_date_min']}; F2 {leak['f2_train_date_max']}<{leak['f2_test_date_min']}; F3 {leak['f3_train_date_max']}<{leak['f3_test_date_min']}).")
    add(f"- **Prior features strictly lagged:** coverage {leak['prior_feature_coverage_hist_share']:.1%} of hist side rows; nonpositive rest-day violations **{leak['prior_rest_days_nonpositive_violations']}**; features use only rows with strictly earlier ET date.")
    add(f"- **Validation:** max date used **{leak['max_date_used']}** \u2264 2026-12-26; `translated_main_fair_used=false`; `fs_parlay_legs_used=false`; no synthetic ask rows (`fair_eq_ask_rate=0.0` hist/prop/full); no SQLite opened; taker-only (no maker claim); Nov 28–29 excluded; no DNP/void rows (settled yes/no only).")
    add("")
    add("## 3. Calibration and leak-free ladder model")
    add("| panel | fold | n | mean ask | mean fair | hit | Brier fair | Brier ask | ECE fair | ECE ask | slope fair | ROI post-fee |")
    add("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in cal_overall:
        add(f"| {c['panel']} | {c['fold']} | {c['n']:,} | {fmt(c['mean_ask'],nd=3)} | {fmt(c['mean_fair'],nd=3)} | {fmt(c['hit_rate'],nd=3)} | {fmt(c['brier_fair'],nd=4)} | {fmt(c['brier_ask'],nd=4)} | {fmt(c['ece_fair'],nd=4)} | {fmt(c['ece_ask'],nd=4)} | {fmt(c['cal_slope_fair'],nd=3)} | {fmt(c['roi_post_fee'],pct=True)} |")
    add("")
    add("| fold | n_test | Brier model | Brier fair | Brier ask | skill vs fair | ECE model | cal slope |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|")
    for m in model_recs:
        add(f"| {m['fold']} | {m['n_test']:,} | {fmt(m['brier_model'],nd=5)} | {fmt(m['brier_fair'],nd=5)} | {fmt(m['brier_ask'],nd=5)} | {fmt(m['brier_skill_vs_fair'],nd=5)} | {fmt(m['ece_10bin_model'],nd=4)} | {fmt(m['cal_slope_model'],nd=3)} |")
    add("")
    add("- The ladder logistic model gives only tiny in-fold Brier gains over de-vig fair (+0.04% F1, +0.08% F2, +0.07% F3 partial) and **\u22120.0006% on F3_DEC**; model-edge strategy variants M1–M4 are negative wherever powered (e.g. M1 F1 \u22125.96%, F2 \u22126.41%, F3_DEC \u22122.27%; M3 F3_DEC \u22120.55%).")
    add("- Real-ask calibration is tight: mean ask 0.5096 vs hit 0.5000 on F3_DEC props; ask Brier 0.14184 vs fair 0.14185; ECE ask 0.0119. Asking prices are ~0.7–3.3c above de-vig fair; fees/overround make unconditional ROI \u22127.9% to \u221210.2%.")
    add("")
    add("## 4. Near-miss lines and exact inverse-side diagnostics")
    add("Near-miss outcome = `|actual \u2212 line| = 0.5` (half-point lines, no pushes). **Post-game selected inverse conditional returns are diagnostics only and excluded from EDGE/multiplicity.**")
    add("")
    add("| fold | bucket | n rungs | near-miss share | over-loss nm | under-loss nm | inverse cond n | inverse cond post-fee ROI |")
    add("|---|---|---:|---:|---:|---:|---:|---:|")
    for _, x in nm.iterrows():
        add(f"| {x['fold']} | {x['bucket']} | {int(x['n_rungs']):,} | {fmt(x['near_miss_any_share'],nd=4)} | {fmt(x['over_loss_nm_share'],nd=4)} | {fmt(x['under_loss_nm_share'],nd=4)} | {int(x['inverse_cond_n']):,} | {fmt(x['inverse_cond_post_fee_roi'],pct=True)} |")
    add("")
    add("- By sport/market hist alt rungs (near+far), near-miss share: " + "; ".join(
        f"{k} {v['near_miss_any_share']:.3f} (n={v['n_rungs']:,})" for k, v in r["near_miss_by_sport_market_hist_alt"].items()) + ".")
    add("- **Near-miss line-level pregame rules are negative:** adjacent-rung near YES/NO `V03/V04`: OOS_hist \u221213.72% / \u22126.80% (n=35,248 each, 392 dates), F3_DEC \u221211.36% / \u22124.16% (n=5,241, 19 dates); near lower YES/NO `V05/V06`: OOS_hist \u221210.26% / \u22129.14%, F3_DEC \u22122.59% / \u22129.95%; near higher YES/NO `V07/V08`: OOS_hist \u221216.10% / \u22125.16%, F3_DEC \u221214.17% / \u22122.12%.")
    add("- **Exact inverse side / negative vig:** ask_yes + ask_no is always > 1 (hist mean 1.0685, min 1.0214; F3 prop mean 1.0191, min 1.0100; F3 full mean 1.0195, min 1.0100); negative-vig rungs **0** in every panel. Buy-both arb does not exist.")
    add("- **Broken-ladder monotonicity violations:** hist alt rungs higher-violation 3.46% / lower-violation 3.37%; F3 real Kalshi 0.00% / 0.00%. Trading violations `V17/V18` is negative (OOS_hist \u22125.81% / \u22126.76%).")
    add("- **Prior-game near-miss / rest context** (V19–V26) is negative on OOS hist (e.g. V19 \u22125.78%, V21 \u221210.04%, V22 \u22124.74%, V23 \u221212.24%, V25 \u221210.81%, V26 \u22125.58%); tiny F3-partial positives are n\u226444 and CIs span zero.")
    add("")
    add("## 5. Out-of-sample results (real asks, exact taker fee)")
    add("All positive-ROI formal cells (18 of 154; sorted by ROI):")
    add("")
    add("| variant | fold | n | dates | mean ask | hit | ROI post-fee | date CI | date t | BH q (2-sided) | Holm (2-sided) | BH q (1-sided) |")
    add("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for x in pos_rows:
        lo = x["roi_ci_date_lo"]; hi = x["roi_ci_date_hi"]
        cis = "n/a" if lo is None else f"[{100*lo:+.2f}%, {100*hi:+.2f}%]"
        add(f"| {x['variant_id']} | {x['fold']} | {x['n']:,} | {x['n_dates']} | {fmt(x['ask_mean'],nd=3)} | {fmt(x['hit_rate'],nd=3)} | {fmt(x['roi_post_fee'],pct=True)} | {cis} | {fmt(x['cluster_t_date'],nd=2)} | {fmt(x['bh_q_two_sided'],nd=4)} | {fmt(x['holm_p_two_sided'],nd=4)} | {fmt(x['bh_q_one_sided'],nd=4)} |")
    add("")
    add("Notes on the positive rows: 4 are n=1 zero-date rows (V09 F3, V10 F1, V10 OOS_hist, V11 F2; not evaluable, cannot certify) and V09 F2 has n=9; other tiny-n positives with CIs spanning 0 are `V22` F3 n=32, `V23` F3 n=28, `G09` F3_LATE n=44, `G06` F3_LATE n=73 and `G09` F3_DEC n=109; `V24` F1 n=356 and `G03` F3_DEC n=187 also have CIs spanning 0. The only powered positive cells are the WIN85-corridor `G01` / `V14` / `G02` / `G03` rows, all failing at least one mandatory gate (15-date minimum, Holm, zero-variance, or single-window post-hoc selection).")
    add("")
    add("### 5a. Baseline and near-miss/adjacent-rung variants (ROI post-fee)")
    add("| variant | F1 | F2 | F3(partial) | OOS_hist | F3_DEC |")
    add("|---|---:|---:|---:|---:|---:|")
    for vid in ["V01_main_yes", "V02_main_no", "V03_near_yes", "V04_near_no",
                "V05_near_lower_yes", "V06_near_lower_no", "V07_near_higher_yes", "V08_near_higher_no",
                "V09_near_highprob_80_90", "V10_near_highprob_90_96",
                "V11_far_highprob_80_90", "V12_far_highprob_90_96",
                "V13_alt_nba_exreb_85_90_yes", "V14_nba_reb_35_45_85_90_yes",
                "V17_higher_violation_no", "V18_lower_violation_yes"]:
        x = F[F["variant_id"] == vid].set_index("fold")
        cells = []
        for fold in ["F1", "F2", "F3", "OOS_hist", "F3_DEC"]:
            if fold in x.index:
                cells.append(f"{fmt(x.loc[fold, 'roi_post_fee'], pct=True)} (n={int(x.loc[fold, 'n']):,})")
            else:
                cells.append("—")
        add(f"| {vid} | " + " | ".join(cells) + " |")
    add("")
    add("Note: `V14` has no historical fold rows because the historical real-vig book panel has no NBA YES asks in the 85–90c corridor (same data gap as the prior WIN85 audit, where historical real-vig hit was 87.45% vs ~89.2% fee break-even); `V13` (NBA ex-REB 85–90c YES) on F3_DEC is n=769 / 18 dates / hit 88.56% / ask 0.877 / ROI \u22120.15% (CI spans 0).")
    add("")
    add("### 5b. NCAAB / ALL-game alt-line variants (Dec-2026 real Kalshi; fixed rules, no fit)")
    add("| variant | whole Dec (03–26) | early (03–15) | late (16–26) |")
    add("|---|---:|---:|---:|")
    for vid in ["G01_ncaab_spread_extreme_90_96_yes", "G02_ncaab_spread_midalt_90_96_yes",
                "G03_ncaab_spread_all_90_96_yes", "G04_ncaab_spread_extreme_inverse_no",
                "G05_ncaab_spread_near_yes", "G06_ncaab_spread_near_inverse_no",
                "G07_ncaab_total_extreme_90_96_yes", "G08_ncaab_total_extreme_inverse_no",
                "G09_ncaab_total_near_yes", "G10_ncaab_total_near_inverse_no",
                "G11_allgame_alt_extreme_90_96_yes", "G12_allgame_alt_extreme_inverse_no",
                "G13_allgame_alt_near_yes", "G14_allgame_alt_near_inverse_no"]:
        x = F[F["variant_id"] == vid].set_index("fold")
        cells = []
        for fold in ["F3_DEC", "F3_EARLY", "F3_LATE"]:
            if fold in x.index:
                cells.append(f"{fmt(x.loc[fold, 'roi_post_fee'], pct=True)} (n={int(x.loc[fold, 'n']):,}, d={int(x.loc[fold, 'n_dates'])})")
            else:
                cells.append("—")
        add(f"| {vid} | " + " | ".join(cells) + " |")
    add("")
    add("- `G04` (exact inverse NO on the 60 all-hit extreme spread tickers) loses **\u2212100%** (all 60 miss, ask mean 0.070) — the inverse of a perfect slice is a total loss; `G01`/`G04` are not independently re-tested season data. `G07` NCAAB total extreme 90–96 YES n=1,174/17 dates is **\u22122.71%** (CI [\u22124.63%, +0.21%]); `G08` inverse NO \u221210.82%; `G05/G06` near spread YES/NO \u22127.60%/\u22123.02%; `G09/G10` near total YES/NO +3.74%/\u221212.47% (CIs span 0). ALL-game extreme 90–96 YES n=1,234/17 dates \u22122.35% (CI spans 0); near YES \u22123.61%.")
    add("- **Data gap:** settled results in `results.jsonl` cover NBA props, NHL points and NCAAB game/spread/total only in this Dec-2026 window; NFL game lines and NBA/NHL game spread/total have 0 settled tickers, so those ALL-sport game-alt cells are **INCONCLUSIVE / not testable here**, not a negative finding.")
    add("")
    add("## 6. Multiple testing, frozen evaluation, and blind recompute")
    add(f"- **Ledger:** {mt['n_ledger_rows_total']} rows = {mt['n_formal_cells']} formal cells + {mt['n_diagnostic_rows']} calibration diagnostics. Positive-ROI formal cells {mt['n_positive_roi_formal']} / {mt['n_formal_cells']}; negative-or-zero {mt['n_negative_or_zero_roi_formal']}. Two-sided cluster-t BH q\u22640.05: {mt['n_bh_le_0.05_two_sided']} rows, of which **78 are ROI \u2264 0 (significantly losing)** and 6 are positive-ROI; Holm\u22640.05: {mt['n_holm_le_0.05_two_sided']} rows; one-sided BH q\u22640.05: {mt['n_bh_le_0.05_one_sided']} rows (G01 x3 + G03 early). **Certified EDGE cells: 0.**")
    add(f"- **Frozen evaluator (`frozen_evaluator.py`):** 8 canonical OOS slices logged `status=discard` (0 keep / 8 discard / 0 crash; frozen multiplicity `rows_in_scope=8`, `variants_tried=8`). ROI post-fee: near lower YES hist OOS \u221210.26%, near lower NO hist OOS \u22129.14%, near YES hist OOS \u221213.72%, near NO hist OOS \u22126.80%; F3_DEC near lower YES \u22122.59%, near lower NO \u22129.95%; NCAAB extreme spread YES +4.69% (n=60, 14 dates, all-hit), inverse NO \u2212100%.")
    add("- **Blind recompute (`blind_recompute.py`):** all 8 slices **reproduction_ok=true**, **10/10 numeric claims MATCH**, 0 DIFF, split **CLEAN** on every slice. Result labels: 7 `PROMOTE_OK` / 1 `REPRO_OK_NO_EDGE` — these are **reproduction-gate labels only**: the canonical slice sets `p_model = de-vig fair` vs `p_market = ask`, so `brier_skill_vs_market > 0` merely reflects removing vig; it is **not** a strategy ROI edge (the slices are negative-ROI except the all-hit 14-date post-hoc G01 slice, and inverse G04 is \u2212100%). The study verdict remains **NO EDGE**.")
    add("- **Disk hygiene:** the 8 canonical prediction parquet dumps were **deleted after frozen_evaluator and blind_recompute** (not EDGE winners); sha256 hashes are recorded in `fbq_fs_20261229_2011_0159_work/canonical_sha256.txt`. Shared input parquets were not deleted.")
    add("")
    add("## 7. Limitations")
    for x in r["limitations"]:
        add(f"- {x}")
    add("")
    add("## 8. Next branches")
    for x in r["next_branches"]:
        add(f"- {x}")
    add("")
    add("## 9. Artifacts and reproducibility")
    add(f"- Report: `research/freebuff_runs/{MD_OUT.name}` (this file)")
    add(f"- Compact JSON: `research/freebuff_runs/{JSON_OUT.name}`")
    add(f"- Ledger: `research/freebuff_runs/{LEDGER_OUT.name}`")
    add("- Work dir: `research/freebuff_runs/fbq_fs_20261229_2011_0159_work/` (`results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `leakage_checks.json`, `frozen_eval_summary.csv`, `multiple_testing_frozen.json`, `canonical_sha256.txt`, `evals/`, `inputs/`, `agent37_out/`)")
    add("- Scripts: `research/freebuff_runs/fbq_fs_20261229_2011_0159_prep.py`, `fbq_fs_20261229_2011_0159_compute.py`, `fbq_fs_20261229_2011_0159_log_eval.py`, `fbq_fs_20261229_2011_0159_finalize.py`")
    add("- Agent37 compute command:")
    add("  `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_2011_0159_compute.py --input research/freebuff_runs/fbq_fs_20261229_2011_0159_work/inputs --pip numpy --pip pandas --pip scipy --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_2011_0159_work/agent37_out`")
    add("- Note: `MASTER_FINDINGS.md` was not modified (no-overwrite guard on git-tracked shared reports); this report and `experiment_log.jsonl` records are the study outputs.")
    MD_OUT.write_text("\n".join(A) + "\n")
    print(f"wrote {MD_OUT} ({MD_OUT.stat().st_size} bytes), {JSON_OUT}, {LEDGER_OUT}")


if __name__ == "__main__":
    main()
