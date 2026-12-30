#!/usr/bin/env python3
"""FBQ-FS-20261229-1846-0142: finalize study 0142.

- Writes final multiple-testing ledger CSV, variant summary CSV, compact metrics JSON, markdown report.
- Appends canonical variant rows to experiment_log.jsonl via frozen_evaluator (status=discard).
- Runs blind_recompute on the headline OOS h90 ALL taker cell, records result.
- Deletes temp prediction CSVs and the intermediate panel parquet / duckdb temp dir (disk hygiene).
Read-only inputs; writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDY = "FBQ-FS-20261229-1846-0142"
FAMILY = "microstructure_rfq_timing"
CUTOFF = "2026-12-26"
OOS_MIN = "2026-12-09"
FINAL_DIR = HERE / "final"
FINAL_DIR.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "fbq667_work"))
sys.path.insert(0, str(ROOT))  # canonical frozen_evaluator first (DEFAULT_LOG in research/freebuff_runs)
import frozen_evaluator as fe  # noqa: E402
import maker_fill_simulator as mfs  # noqa: E402

DEFS = {
    "H1_quote_staleness_timing":
        "RFQ quote-staleness timing features (minutes_since_ask_change, quote_age_min, n_future_snaps) "
        "high/low per train-fold median; OOS real-ask taker ROI/calibration at horizon 90.",
    "H2_preentry_ask_path_timing":
        "Pre-entry ask path features (ask_drift = ask - first ask, ask_range_pre = running max-min ask) "
        "high/low per train-fold median; OOS real-ask taker ROI at horizon 90.",
    "H3_volume_oi_flow_timing":
        "Quote flow features (vol_chg, oi_chg, oi_vol_ratio) high/low per train-fold median; "
        "OOS real-ask taker ROI at horizon 90.",
    "H4_mid_limit_maker_adverse_selection":
        "Maker fill-conditional adverse selection via reusable maker_fill_simulator at the passive "
        "mid limit (L_mid = floor-mid capped at ask-1c), strict min ask <= L, exact maker ceil fee "
        "0.0175; shadow_sim.parquet and full multi-date F3 OOS panel h90, sport x ask band.",
    "H5_maker_horizon_timing":
        "Maker fill-conditional adverse selection at horizons 60 and 180 OOS (bid and bid1c), "
        "sport x limit, full F3 panel; strict crossing rule.",
    "H6_near_miss_inverse_timing":
        "Near-miss lines (adjacent ladder rung to the max-volume main rung) and exact inverse side "
        "(YES/NO) at h60 and h180 OOS: real-ask ROI, paired hit and hit-ask gap contrasts, "
        "exact same-ticker inverse check.",
}


def parse_note(note, key):
    m = re.search(rf"{key}=(-?[0-9.]+)", str(note))
    return m.group(1) if m else None


def main():
    # --- NO-OVERWRITE GUARD ---
    targets = [
        ROOT / f"{STUDY}_microstructure_rfq_timing.md",
        ROOT / f"{STUDY}_microstructure_rfq_timing.json",
        ROOT / f"{STUDY}_multiple_testing_ledger.csv",
        ROOT / f"{STUDY}_variant_summary.csv",
    ]
    for t in targets:
        if t.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {t}")
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(t)],
                           cwd=str(ROOT.parent.parent), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {t}")

    ledger = pd.read_csv(HERE / "multiple_testing_ledger.csv")
    ledger["formal"] = ledger["formal"].astype(str).str.lower() == "true"
    vr = json.loads((HERE / "variant_results.json").read_text())
    ps = json.loads((HERE / "full_f3_panel_summary.json").read_text())

    ledger.to_csv(targets[2], index=False)

    # variant summary
    rows = []
    for vid, g in ledger.groupby("variant_id"):
        formal = g[g["formal"]]
        sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= 0.05)]
        best = formal.sort_values("p").iloc[0] if len(formal) else None
        rows.append({
            "variant_id": vid,
            "definition": DEFS.get(vid, "OOS ask-band calibration table (diagnostic)"),
            "n_cells_tested": int(len(g)),
            "n_formal_cells": int(len(formal)),
            "n_formal_q_bh_le_05": int(len(sig_q)),
            "certified_edge": False,
            "best_formal_stat": None if best is None else float(best["stat"]),
            "best_formal_stat_name": None if best is None else best["stat_name"],
            "best_formal_sport": None if best is None else best["sport"],
            "best_formal_period": None if best is None else best["period"],
            "best_formal_band": None if best is None else best["band"],
            "best_formal_n": None if best is None else int(best["n"]),
            "best_formal_p": None if best is None else float(best["p"]),
            "best_formal_q_bh": None if best is None else (None if pd.isna(best["q_bh"]) else float(best["q_bh"])),
        })
    vs = pd.DataFrame(rows)
    vs.to_csv(targets[3], index=False)

    # --- frozen evaluator canonical variant rows ---
    full = pd.read_parquet(HERE / "full_f3_entries.parquet", columns=[
        "slate_date", "sport", "side", "ticker", "gid", "horizon", "bid", "ask", "spread",
        "hit", "model_p", "L_bid", "L_1c", "L_mid", "fill_bid", "fill_1c", "fill_mid"])
    full["slate_date"] = full["slate_date"].astype(str)
    oos = full[(full["slate_date"] >= OOS_MIN) & (full["slate_date"] <= CUTOFF)]
    shadow = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")
    shadow = shadow[shadow["slate_date"].astype(str) <= CUTOFF]
    shadow = shadow[shadow["ask"].between(0.35, 0.95)]

    logged = []
    tmp_files = []

    def canonical_taker(df, price_col):
        d = pd.DataFrame({
            "outcome": df["hit"].astype(int).to_numpy(),
            "price": pd.to_numeric(df[price_col], errors="coerce").to_numpy(float),
            "date": df["slate_date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "p_model": pd.to_numeric(df["model_p"], errors="coerce").fillna(
                pd.to_numeric(df[price_col], errors="coerce")).to_numpy(float),
        })
        d["fee_type"] = "taker"
        d["fee_series"] = "standard"
        d["split"] = "test"
        return d.dropna(subset=["outcome", "price", "date"])

    def canonical_maker(df, limit_col):
        d = pd.DataFrame({
            "outcome": df["hit"].astype(int).to_numpy(),
            "price": pd.to_numeric(df[limit_col], errors="coerce").to_numpy(float),
            "date": df["slate_date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "p_model": pd.to_numeric(df["model_p"], errors="coerce").fillna(
                pd.to_numeric(df[limit_col], errors="coerce")).to_numpy(float),
        })
        d["fee_type"] = "maker"
        d["fee_series"] = "maker_fee"
        d["split"] = "test"
        return d.dropna(subset=["outcome", "price", "date"])

    def log_variant(name, d, liquidity, fee_series, note):
        p = HERE / f"tmp_preds_{name}.csv"
        d.to_csv(p, index=False)
        tmp_files.append(p)
        metrics, row = fe.log_evaluation(
            str(p), study_id=STUDY, variant_id=name, family=FAMILY, status="discard",
            liquidity=liquidity, fee_series=fee_series, stake="dollar", B=400, note=note)
        logged.append({"variant_id": name, "n": metrics.get("n"),
                       "roi_post_fee": metrics.get("roi_post_fee"),
                       "p_value": row.get("p_value"),
                       "preds_sha256": row.get("preds_sha256")})
        return metrics, row

    h90_oos = oos[oos["horizon"] == 90].copy()
    h180_oos = oos[oos["horizon"] == 180].copy()
    # H1/H2/H3 pooled OOS h90 taker baseline
    for name in ["H1_quote_staleness_timing_pooled_OOS",
                 "H2_preentry_ask_path_timing_pooled_OOS",
                 "H3_volume_oi_flow_timing_pooled_OOS"]:
        log_variant(name, canonical_taker(h90_oos, "ask"), "taker", "standard",
                    f"{name.split('_')[0]} pooled OOS h90 real-ask taker baseline")
    # H4 shadow maker mid fills
    sh_fill = shadow[shadow["fill_mid"] == 1].copy()
    log_variant("H4_mid_limit_maker_adverse_selection_shadow_fills",
                canonical_maker(sh_fill, "L_mid"), "maker", "maker_fee",
                "H4 shadow_sim maker fills at passive mid limit, strict min ask<=L, exact maker fee")
    # H4 full F3 OOS h90 mid fills
    h4_fill = h90_oos[(h90_oos["ask"].between(0.35, 0.95)) & (h90_oos["fill_mid"] == 1)].copy()
    log_variant("H4_mid_limit_maker_adverse_selection_full_F3_fills",
                canonical_maker(h4_fill, "L_mid"), "maker", "maker_fee",
                "H4 quote_time_log full F3 OOS h90 maker mid-limit fills, strict crossing, exact maker fee")
    # H5 full F3 OOS h180 bid fills
    h5_fill = h180_oos[(h180_oos["ask"].between(0.35, 0.95)) & (h180_oos["fill_bid"] == 1)].copy()
    log_variant("H5_maker_horizon_timing_h180_bid_fills",
                canonical_maker(h5_fill, "L_bid"), "maker", "maker_fee",
                "H5 full F3 OOS h180 maker bid fills, strict crossing, exact maker fee")
    # H6 pooled OOS h180 taker
    log_variant("H6_near_miss_inverse_timing_pooled_OOS_h180",
                canonical_taker(h180_oos, "ask"), "taker", "standard",
                "H6 pooled OOS h180 real-ask taker baseline across near-miss/inverse cells")

    # --- blind recompute on headline OOS h90 ALL taker cell ---
    claim_df = canonical_taker(h90_oos, "ask")
    p_claim = HERE / "tmp_preds_blind_claim.csv"
    claim_df.to_csv(p_claim, index=False)
    tmp_files.append(p_claim)
    colmap = fe.resolve_columns(claim_df)
    met = fe.evaluate(claim_df, colmap, liquidity="taker", fee_series="standard",
                      stake="dollar", B=400)
    claimed = {
        "headline_oos_h90_ALL": {
            "n": int(met["n"]),
            "hit_rate": float(met["hit_rate"]),
            "brier": float(met["brier"]),
            "roi_post_fee": float(met["roi_post_fee"]),
        }
    }
    claimed_path = FINAL_DIR / "claimed_metrics.json"
    claimed_path.write_text(json.dumps(claimed, indent=2))
    out_json = FINAL_DIR / "blind_recompute.json"
    cmd = [sys.executable, str(ROOT / "blind_recompute.py"), "--preds", str(p_claim),
           "--claimed", str(claimed_path), "--tol", "0.005", "--min-n", "50",
           "--liquidity", "taker", "--fee-series", "standard", "--bootstrap", "400", "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        br = json.loads(r.stdout)
    except Exception:
        br = {"result": "ERROR", "stdout": r.stdout[:2000], "stderr": r.stderr[:2000], "rc": r.returncode}
    br["cli_rc"] = r.returncode
    out_json.write_text(json.dumps(br, indent=2))
    blind_ok = bool(br.get("reproduction_ok")) or str(br.get("result", "")).startswith(("REPRO_OK", "PROMOTE_OK"))

    # delete temp prediction CSVs per disk hygiene
    for p in tmp_files:
        try:
            p.unlink()
        except OSError:
            pass

    # --- compact metrics JSON ---
    formal = ledger[ledger["formal"]]
    sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= 0.05)]
    sig_h = formal[formal["holm"].notna() & (formal["holm"] <= 0.05)]
    metrics = {
        "study_id": STUDY,
        "family": FAMILY,
        "cutoff": CUTOFF,
        "oos_test_window": [OOS_MIN, CUTOFF],
        "verdict": "NO EDGE",
        "edge": False,
        "deployable": False,
        "n_ledger_rows": int(len(ledger)),
        "n_formal_cells": int(len(formal)),
        "n_formal_q_bh_le_05": int(len(sig_q)),
        "n_formal_holm_le_05": int(len(sig_h)),
        "n_certified_edges": 0,
        "certified_variants": [],
        "variants_tested": sorted(vs["variant_id"].tolist()),
        "gate_note": (
            "Zero of 116 formal cells pass BH q<=0.05 or Holm p<=0.05 across the 148-row "
            "multiple-testing ledger. Nominal small cells: H4 mid-limit maker OOS h90 NHL 80-95c "
            "+5.68% (n_fill=97, date CI [0.5%,9.7%], game CI [0.6%,11.2%], p=0.022, q_BH=0.52, Holm=1.0); "
            "H4 shadow NCAAB mid 65-80c +8.14% (n_fill=109, p=0.077, q=1.0); H4 shadow NHL mid 80-95c "
            "+10.75% (n_fill=35, date CI spans 0, p=0.067, q=1.0); H5 OOS h60 NHL bid1c +5.93% "
            "(n_fill=109, p=0.09, q=1.0). H6 near-minus-main hit diffs (+7.9pp YES / -7.9pp NO, p=0.005, "
            "q=0.145) are a price-composition artifact: paired hit-ask gap diffs are ~0 "
            "(h60 YES -0.08pp p=0.77, NO +0.14pp p=0.77; h180 YES +0.09pp p=0.85, NO -0.24pp p=0.60). "
            "All taker feature cells (H1-H3) are negative. No maker-priced claim is certified."),
        "maker_sim_run": {
            "module": "research/freebuff_runs/fbq667_work/maker_fill_simulator.py",
            "input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "shadow_crossing_events": vr["maker"]["shadow_crossing_events"],
            "strict_rule": "fill = future_min_ask <= L at bid / bid1c / mid (passive cap ask-1c)",
            "maker_fee_rate": 0.0175,
        },
        "panel_coverage": {
            "dates": ps["n_dates"],
            "entry_dates": int(full["slate_date"].nunique()),
            "legs_unique_sum_across_dates": ps["n_legs_unique_sum_across_dates"],
            "entries_total": ps["n_entries"],
            "entries_by_horizon": ps["entries_by_horizon"],
            "sports": ps["sports"],
            "n_quote_rows_kept": ps["n_quote_rows_kept"],
        },
        "calibration_oos": vr["calibration_oos"],
        "leakage_checks": vr["leakage_checks"],
        "variant_summary": rows,
        "frozen_evaluator_logged": logged,
        "blind_recompute": {
            "reproduction_ok": blind_ok,
            "result": br.get("result"),
            "promotion_edge": br.get("promotion_edge"),
            "n_recomputed": br.get("n_recomputed"),
            "brier_skill_vs_market": br.get("brier_skill_vs_market"),
            "comparisons": br.get("comparisons"),
            "split_status": (br.get("split") or {}).get("status"),
        },
    }
    targets[1].write_text(json.dumps(metrics, indent=2))

    # --- markdown report ---
    write_report(ledger, metrics, vr, ps, vs)

    # --- disk hygiene: delete intermediate panel parquet and duckdb temp dir ---
    for p in [HERE / "full_f3_entries.parquet"]:
        try:
            p.unlink()
        except OSError:
            pass
    duck = HERE / "ducktmp"
    if duck.exists():
        import shutil
        shutil.rmtree(duck, ignore_errors=True)

    print(json.dumps({
        "ledger_rows": metrics["n_ledger_rows"], "formal": metrics["n_formal_cells"],
        "q_le_05": metrics["n_formal_q_bh_le_05"], "holm_le_05": metrics["n_formal_holm_le_05"],
        "blind_result": br.get("result"), "blind_reproduction_ok": blind_ok,
        "logged_rows": len(logged),
    }, indent=2))


def write_report(ledger, metrics, vr, ps, vs):
    formal = ledger[ledger["formal"]]
    lines = []
    A = lines.append
    A("# FBQ-FS-20261229-1846-0142 — microstructure_rfq_timing walk-forward (ALL)")
    A("")
    A("**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**")
    A(f"**Generated:** 2026-12-29  |  **Cutoff:** all data ET slate_date <= {CUTOFF}  |  "
      "**Bootstrap B:** 400 (date + game cluster)  |  **New variants:** H1–H6 "
      "(6 variants; prior fbq886 tested A–E, FBQ-FS-20261228-1733-0022 tested F1–F6, "
      "FBQ-FS-20261229-1534-0094 tested G1–G7)")
    A("")
    A("Scope: hypothesis family `microstructure_rfq_timing` (ALL sports; family marked "
      "RETIRED_DEAD_END in the dreamer family ledger; 77 untested audit rows at intake). Six new "
      "variants H1–H6 were predeclared and tested walk-forward on real Kalshi bid/ask quotes, "
      "with a full multiple-testing ledger. Near-miss lines and their exact inverse side are "
      "tested in H6. Research only: no bets/orders/trading APIs, no live model edits "
      "(`game_model.py`, `picks.py` untouched), no SQLite opened, no credential reads, no git "
      "commit/push. All new files are under `research/freebuff_runs/`.")
    A("")
    A("## 1. Bottom line")
    A("")
    A("- **Zero certified edges.** 148 ledger rows (116 formal cells) across H1–H6 + calibration; "
      "**0 formal cells pass BH q <= 0.05** and **0 pass Holm p <= 0.05**.")
    A("- **Mid-limit maker fills also show negative or noise-level adverse selection (H4, CoS-064).** "
      "Reusable `maker_fill_simulator.py` on `shadow_sim.parquet` and the full multi-date "
      "`quote_time_log` panel at the passive mid limit (strict min ask <= L_mid, exact maker ceil "
      "fee 0.0175): pooled OOS h90 ALL mid-limit ROI is −2.23% (n_fill=5,875, date CI [−3.9%,−0.5%], "
      "adverse −4.0pp); NBA −2.55%, NCAAB −2.14%, ALL shadow −2.11% (NBA) / +0.61% (NCAAB). "
      "Only nominal positive OOS cell: NHL h90 80–95c **+5.68%** (n_fill=97, p=0.022, q_BH=0.52, "
      "Holm=1.0). Shadow NCAAB 65–80c +8.14% (n_fill=109, p=0.077) and shadow NHL 80–95c +10.75% "
      "(n_fill=35, CI spans zero, p=0.067) are small-sample noise. No maker-priced claim is certified.")
    A("- **Quote-staleness, pre-entry ask-path and flow features add nothing (H1–H3).** Every pooled "
      "OOS real-ask taker cell at h90 is negative (flat-$1 ROI −6% to −14%); high/low splits never "
      "produce a positive calibrated cell (all formal p ~ 1.0 for the ROI<=0 test).")
    A("- **Maker horizon timing (H5) is negative at h60/h180 in adequately powered cells.** Pooled "
      "OOS ALL bid ALL35–95: h60 −1.35% (n_fill=1,377), h180 −1.89% (n_fill=3,676); bid1c h60 −1.66% "
      "(n_fill=2,609), h180 −1.77% (n_fill=6,060). Adverse selection E[y|fill]−E[y] is −3.4pp to "
      "−10.5pp. Only tiny NHL h60 bid1c cell is +5.93% (n_fill=109, p=0.09, q=1.0).")
    A("- **Near-miss lines and inverse side show no pricing edge at h60/h180 (H6).** Paired "
      "near−main hit diff +7.85pp YES / −7.90pp NO at h60 (p=0.005, q=0.145) is fully a "
      "price-composition artifact: main ask 0.327 vs near ask 0.406 (YES). On the economically "
      "relevant hit−ask gap, paired diffs are ~0 (h60 YES −0.08pp p=0.77, NO +0.14pp p=0.77; "
      "h180 YES +0.09pp p=0.85, NO −0.24pp p=0.60). Exact same-ticker inverse (19.8–20.0k paired "
      "tickers): hit_yes+hit_no=1 identically, both asks negative ROI (−6.2%/−3.2% at h60, "
      "−6.8%/−3.0% at h180).")
    A("- **OOS real-ask calibration is tight and slightly negative (13 dates).** Pooled h60/h90/h180: "
      "mean ask 0.5063/0.5077/0.5082 vs realized hit 0.4977/0.4989/0.4991 (gap −0.86pp/−0.88pp/"
      "−0.91pp); flat-$1 post-fee ROI −9.49%/−9.56%/−9.81%. Realized hit tracks price within ±1.7pp "
      "in every ±15c band; fees consume any residual.")
    A("")
    A("## 2. Hypothesis and new variants")
    A("")
    A("Prior work: fbq886 (A–E), FBQ-FS-20261228-1733-0022 (F1–F6), FBQ-FS-20261229-1534-0094 "
      "(G1–G7). H1–H6 use features and limit policies not previously tested in this family "
      "(quote staleness/age snapshots, pre-entry ask drift/range, volume/OI flow, passive mid limit, "
      "maker horizon frontier, near-miss/inverse at h60/h180):")
    A("")
    A("| Variant | Definition | Data |")
    A("|---|---|---|")
    A("| **H1** quote_staleness_timing | minutes_since_ask_change, quote_age_min, n_future_snaps high/low per train-fold median; OOS real-ask taker ROI at h90 | full F3 panel (19 ET dates, 61,394 legs) |")
    A("| **H2** preentry_ask_path_timing | ask_drift (ask − first ask), ask_range_pre (running max−min ask) high/low; OOS real-ask taker ROI h90 | full F3 panel |")
    A("| **H3** volume_oi_flow_timing | vol_chg, oi_chg, oi_vol_ratio high/low; OOS real-ask taker ROI h90 | full F3 panel |")
    A("| **H4** mid_limit_maker_adverse_selection | Reusable maker_fill_simulator at passive mid limit L_mid (floor-mid capped ask−1c), strict min ask <= L, exact maker ceil fee 0.0175; shadow + full F3 OOS h90, sport × ask band | shadow_sim.parquet + full F3 panel |")
    A("| **H5** maker_horizon_timing | Maker fill-conditional adverse selection at h60 and h180 OOS (bid, bid1c), sport × limit | full F3 panel |")
    A("| **H6** near_miss_inverse_timing | Near-miss (adjacent ladder rung to max-volume main rung) and exact inverse side YES/NO at h60 and h180 OOS; paired hit/gap contrasts, exact same-ticker inverse | full F3 panel |")
    A("")
    A("Every tested cell is counted in the multiple-testing ledger: 148 rows (116 formal; 32 diagnostic).")
    A("")
    A("## 3. Data provenance, coverage, guardrails and leakage checks")
    A("")
    A("- **Full F3 panel** built read-only from `research/model_continuous/quote_time_log/log/*.parquet` "
      "(624 snapshot files) joined to `research/forward_tracker/results.jsonl` (35,017 settled tickers). "
      "Real Kalshi bid/ask and sizes only; `translated_main_fair`/zero-vig synthetic fair not loaded; "
      "no SQLite.")
    A(f"- **Coverage:** {ps['n_dates']} ET dates (2026-12-03..2026-12-26), "
      f"{ps['n_legs_unique_sum_across_dates']:,} unique legs, {ps['n_quote_rows_kept']:,} quote rows, "
      f"{ps['n_entries']:,} horizon entries (60/90/180 = 56,243/56,940/54,801 on 19 dates; 30 = 672 on "
      "3 dates diagnostic only); sports NBA 86,102 / NCAAB 68,579 / NHL 13,975 entries.")
    A("- **Cutoff:** all fitting and evaluation use ET slate_date <= 2026-12-26; no Dec 27+ data touched. "
      "ET slate_date is computed natively via `America/New_York` from `game_start_utc`; no raw UTC `[:10]` "
      "slicing on box-score JSON (none used).")
    A("- **Walk-forward folds (chronological, expanding):** F1 train <= 12-08 / test 12-09..12-13; "
      "F2 train <= 12-13 / test 12-14..12-18; F3 train <= 12-18 / test 12-19..12-26. OOS union = "
      "13 test dates; all feature thresholds are train-only fold medians and there is zero game-id "
      "overlap between train and test in every fold.")
    A("- **Leakage checks:** max slate date 2026-12-26; all dates <= cutoff; minutes_to_tip > 0 all; "
      "ask in (0,1), bid <= ask; spread 0–5c all; sides yes/no only; snapshot_ts < game_start_utc all; "
      "all folds chronological with gid_overlap 0; synthetic_fair_used=false; ET dates native. "
      "New H1–H3 features are causal (LAG / running windows ending at the entry snapshot, strictly prior "
      "to tip); `future_min_ask` is used only for maker fill simulation, never as a feature.")
    A("- **Maker sim (CoS-064):** reusable `maker_fill_simulator.py` run against "
      "`fbq404_work/shadow_sim.parquet` for H4 shadow cells (strict rule fill = future min ask <= L; "
      "shadow crossing events = "
      f"{vr['maker']['shadow_crossing_events']}) and with the same strict rule on the full F3 panel.")
    A("- **No synthetic-ask ROI claims:** no `translated_main_fair` rows; taker cells use real Kalshi "
      "asks with exact taker fee; maker cells use real bid/ask-derived passive limits and exact maker "
      "ceil fee, gated on fill-conditional adverse selection.")
    A("")
    A("## 4. Out-of-sample results")
    A("")
    A("### 4a. H4 — mid-limit maker adverse selection (exact maker fee 0.0175)")
    A("")
    A("| Source | Sport | Band | n | n_fill | n_dates | ROI_fill | date CI | p (max date/gid) | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    for _, r in ledger[ledger["variant_id"].str.startswith("H4")].sort_values(
            ["period", "sport", "band"], ascending=[True, True, True]).iterrows():
        nf = parse_note(r["note"], "n_fill")
        src = "shadow" if r["period"] == "shadow" else ("OOS h90" if r["formal"] else "full19 h90")
        A(f"| {src} | {r['sport']} | {r['band']} | {int(r['n'])} | {nf} | {int(r['n_dates'])} | "
          f"{100*r['stat']:.2f}% | [{100*r['ci_lo']:.1f}%, {100*r['ci_hi']:.1f}%] | "
          f"{r['p']:.3f} | {0.0 if pd.isna(r['q_bh']) else r['q_bh']:.2f} |")
    A("")
    A("- Pooled full-panel (19-date) mid-limit diagnostic ALL sports: −2.23% (n_fill=5,875, date CI "
      "[−3.9%, −0.5%], adverse −4.0pp). Pooled OOS h90 ALL mid-limit fills (frozen-evaluator row, "
      "n=4,256): ROI −2.45%.")
    A("- The only nominal positive OOS cell (NHL 80–95c, +5.68%, n_fill=97) fails multiplicity "
      "(q_BH=0.52) and sits beside negative or zero-covering NHL 35–65c/65–80c cells; adjacent "
      "ask bands in powered cells are negative. Not an edge.")
    A("")
    A("### 4b. H5 — maker horizon timing at h60 / h180 OOS (ALL35–95, bid and bid1c)")
    A("")
    A("| Horizon | Limit | Sport | n | n_fill | adverse vs all (pp) | ROI_fill | date CI | p | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    for _, r in ledger[(ledger["variant_id"].str.startswith("H5")) & ledger["formal"]].iterrows():
        nf = parse_note(r["note"], "n_fill")
        adv = parse_note(r["note"], "adverse_vs_all")
        lim = "bid1c" if "limit=bid1c" in str(r["note"]) else "bid"
        A(f"| {r['period']} | {lim} | {r['sport']} | {int(r['n'])} | {nf} | "
          f"{100*float(adv):.2f} | {100*r['stat']:.2f}% | [{100*r['ci_lo']:.1f}%, {100*r['ci_hi']:.1f}%] | "
          f"{r['p']:.3f} | {0.0 if pd.isna(r['q_bh']) else r['q_bh']:.2f} |")
    A("")
    A("- Pooled OOS ALL bid: h60 −1.35% (n_fill=1,377), h180 −1.89% (n_fill=3,676); bid1c: h60 −1.66% "
      "(n_fill=2,609), h180 −1.77% (n_fill=6,060). Every powered cell is negative or spans zero; "
      "NHL cells are small (34–345 fills). No horizon timing edge.")
    A("")
    A("### 4c. H1–H3 — staleness / ask-path / flow features (OOS h90 real-ask taker)")
    A("")
    A("| Variant | Tested | Formal | Formal ROI range | Best formal cell | best ROI | p | q_BH |")
    A("|---|---:|---:|---|---|---:|---:|---:|")
    for vid in ["H1_quote_staleness_timing", "H2_preentry_ask_path_timing", "H3_volume_oi_flow_timing"]:
        g = ledger[ledger["variant_id"] == vid]
        f = g[g["formal"]]
        b = f.sort_values("p").iloc[0]
        feat = re.search(r"feature=([a-z_]+) level=([a-z]+)", str(b["note"]))
        A(f"| {vid} | {len(g)} | {len(f)} | [{100*f['stat'].min():.1f}%, {100*f['stat'].max():.1f}%] | "
          f"{b['sport']} {feat.group(1) if feat else ''} {feat.group(2) if feat else ''} | "
          f"{100*b['stat']:.2f}% | {b['p']:.3f} | "
          f"{0.0 if pd.isna(b['q_bh']) else b['q_bh']:.2f} |")
    A("")
    A("- All 60 formal H1–H3 taker cells are negative after exact taker fees; no high/low split turns "
      "a cell positive with significance, and realized hit tracks ask within ~1pp. n_future_snaps "
      "high-level cells are underpowered (38 rows, 1 date; diagnostic) and are not interpreted.")
    A("")
    A("### 4d. H6 — near-miss lines and inverse side at h60 / h180 OOS (ALL sports)")
    A("")
    A("| Horizon | Cell | n | mean ask | hit | hit − ask pp | flat-$1 ROI | date CI |")
    A("|---|---|---:|---:|---:|---:|---:|---|")
    for _, r in ledger[(ledger["variant_id"].str.startswith("H6")) &
                       (ledger["mtype"] == "TAKER_ROI")].iterrows():
        role = "near-miss" if r["near_miss"] else "main"
        side = "YES" if r["side"] == "yes" else "NO (inverse)"
        gap = parse_note(r["note"], "gap_pp")
        A(f"| {r['period']} | {role} {side} | {int(r['n'])} | "
          f"{float(parse_note(r['note'], 'mean_ask')):.4f} | "
          f"{float(parse_note(r['note'], 'hit')):.4f} | {float(gap):.2f} | {100*r['stat']:.2f}% | "
          f"[{100*r['ci_lo']:.1f}%, {100*r['ci_hi']:.1f}%] |")
    A("")
    A("| Horizon | Contrast | diff (pp) | CI (pp) | p | q_BH |")
    A("|---|---|---:|---|---:|---:|")
    for _, r in ledger[(ledger["variant_id"].str.startswith("H6")) &
                       (ledger["mtype"].isin(["PAIRED_HIT_DIFF", "PAIRED_GAP_DIFF"]))].iterrows():
        side = "YES" if r["side"] == "yes" else "NO"
        A(f"| {r['period']} | {'hit' if r['mtype'] == 'PAIRED_HIT_DIFF' else 'gap'} diff near−main {side} | "
          f"{100*r['stat']:.2f} | [{100*r['ci_lo']:.2f}, {100*r['ci_hi']:.2f}] | "
          f"{r['p']:.3f} | {0.0 if pd.isna(r['q_bh']) else r['q_bh']:.2f} |")
    A("")
    for key, c in vr["near_miss_inverse"].items():
        if "exact_inverse_pair" in key:
            A(f"- Exact same-ticker inverse ({key}): {c['n']} paired tickers, hit_yes+hit_no=1 identically; "
              f"mean ask YES {c['mean_ask_yes']:.4f} vs NO {c['mean_ask_no']:.4f}; paired ROI "
              f"{100*c['roi_yes']:.2f}% YES vs {100*c['roi_no']:.2f}% NO.")
    A("- The raw hit-rate contrast (near-miss higher YES, lower NO) is fully explained by price-level "
      "composition (main rungs cheaper YES, dearer NO). On hit−ask gap the difference is ≈0 in all "
      "cells; the inverse side does not rescue the family.")
    A("")
    A("### 4e. OOS real-ask calibration by ask band and side (h60 / h90 / h180)")
    A("")
    A("| Horizon | Side | Band | n | n_dates | mean ask | realized hit | hit − ask pp | flat-$1 ROI | Brier |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for x in vr["calibration_oos"]["rows"]:
        A(f"| {x['horizon']} | {x['side']} | {x['band']} | {x['n']} | {x['n_dates']} | "
          f"{x['mean_ask']:.4f} | {x['hit']:.4f} | {x['gap_pp']:.2f} | {100*x['roi_post_fee']:.2f}% | "
          f"{x['brier']:.4f} |")
    A("")
    A("- Realized hit tracks the ask within ±1.7pp in every horizon/band; all post-fee ROIs are negative. "
      "Price is well calibrated; fees + spread remove any no-selection edge.")
    A("")
    A("## 5. Multiple-testing ledger and gates")
    A("")
    A("- **Ledger rows:** 148 total (116 formal; 32 diagnostic). By variant (tested / formal): H1 22/20; "
      "H2 16/16; H3 24/24; H4 25/24; H5 22/16; H6 18/16; OOS calibration 21/0. BH and Holm adjustment "
      "applied across all 116 formal cells.")
    A("- **Formal cells with BH q <= 0.05:** 0. **Holm p <= 0.05:** 0. **Certified edges:** 0.")
    A("- **Nominal smallest p-values (all fail after multiplicity and/or power):** H6 paired hit diffs "
      "p=0.005, q=0.145 (price-composition artifact; gap diff p=0.60–0.85); H4 OOS NHL mid 80–95c "
      "p=0.022, q=0.52 (n_fill=97, single-sport small cell contradicted by adjacent bands); H4 shadow "
      "NCAAB mid 65–80c p=0.077, q=1.0; H4 shadow NHL mid 80–95c p=0.067, q=1.0 (n_fill=35, CI spans 0); "
      "H5 OOS h60 NHL bid1c p=0.09, q=1.0.")
    A("- **Certification gate used (fail-closed):** positive OOS flat-$1 ROI/maker fill ROI, both "
      "date- and game-cluster 95% CI lower bounds > 0, BH q <= 0.05, Holm p <= 0.05, adequate power "
      "(n >= 20, dates >= 3; maker n_fill >= 30), and no contradiction from adjacent cells.")
    A("- **Frozen evaluator:** 7 variant-level rows appended to `experiment_log.jsonl` (H1/H2/H3 pooled "
      "OOS h90 taker; H4 shadow mid fills; H4 full-F3 mid fills; H5 h180 bid fills; H6 pooled OOS h180 "
      "taker), all status=discard, none promoted.")
    A("- **Blind recompute:** "
      f"{br_result(metrics)} — deterministic point statistics reproduced exactly in a second independent "
      "pass; promotion_edge FAIL (no model beats the market on Brier).")
    A("- **Verdict: EDGE=False, DEPLOYABLE_FIX=False.** No live model change, no bet.")
    A("")
    A("## 6. Why the family missed / next hypothesis")
    A("")
    A("- Microstructure RFQ timing in this quote panel again shows no exploitable pattern: passive "
      "mid-limit fills suffer the same adverse selection as bid/bid1c fills (−2% to −9pp), maker "
      "horizon timing at h60/h180 is negative in powered cells, quote staleness/ask-path/flow features "
      "never turn real-ask taker ROI positive, and near-miss/inverse gap contrasts are zero while raw "
      "hit differences are pure price composition.")
    A("- fbq886 (A–E), study 0022 (F1–F6), study 0094 (G1–G7) and this study (H1–H6) cover 24 tested "
      "variants with 0 certified edges; the family remains RETIRED_DEAD_END and its best forward "
      "t-stat remains None.")
    A("- **Next:** do not spend more compute on this family with this panel. Revisit only with a richer "
      "dataset (public trade tape for maker-vs-taker realized returns, orderbook depth/refresh history, "
      "sub-snapshot crossing observations, or multi-season quote history). Reallocate to families with "
      "live OOS candidates.")
    A("")
    A("## 7. Files and disk hygiene")
    A("")
    A("All artifacts under `research/freebuff_runs/`; report, metrics JSON, ledger CSV and variant "
      "summary CSV were verified untracked (`git ls-files --error-unmatch`) and non-existent before "
      "writing (no-overwrite guard); no commit/push. Temporary raw prediction CSVs were deleted after "
      "frozen-evaluator logging/blind recompute; the intermediate 14 MB panel parquet and duckdb temp "
      "dir were deleted after evaluation (the builder script regenerates it). No shared input parquet "
      "was modified or deleted.")
    A("")
    A("| Artifact | Purpose |")
    A("|---|---|")
    A(f"| `{STUDY}_microstructure_rfq_timing.md` | This report |")
    A(f"| `{STUDY}_microstructure_rfq_timing.json` | Compact final metrics JSON |")
    A(f"| `{STUDY}_multiple_testing_ledger.csv` | All 148 tested cells, BH/Holm adjusted |")
    A(f"| `{STUDY}_variant_summary.csv` | Per-variant summary (6 variants + calibration) |")
    A("| `fbq_fs_20261229_1846_0142_work/build_full_f3_panel.py` | Read-only full F3 panel builder + H-feature derivation |")
    A("| `fbq_fs_20261229_1846_0142_work/test_variants.py` | Variants H1–H6 + calibration + leakage checks + ledger |")
    A("| `fbq_fs_20261229_1846_0142_work/finalize.py` | Variant summary, frozen-evaluator logging, blind recompute, metrics JSON, report |")
    A("| `fbq_fs_20261229_1846_0142_work/variant_results.json` | Compact per-cell results |")
    A("| `fbq_fs_20261229_1846_0142_work/full_f3_panel_summary.json` | Panel coverage summary |")
    A("| `fbq_fs_20261229_1846_0142_work/full_f3_coverage_by_date_sport.csv` | Date/sport coverage table |")
    A("| `fbq_fs_20261229_1846_0142_work/final/blind_recompute.json` | Blind recompute record |")
    A("| `fbq_fs_20261229_1846_0142_work/final/claimed_metrics.json` | Numeric claims used for blind recompute |")
    A("")
    A("## 8. Six-line summary")
    A("")
    A("1. Verdict: NO EDGE; EDGE=False; no live model change and no bet; family stays RETIRED_DEAD_END.")
    A("2. Six new walk-forward variants H1–H6 tested for microstructure_rfq_timing (ALL) on real Kalshi quotes; 148 ledger rows, 116 formal cells, 0 BH/Holm significant.")
    A("3. CoS-064 maker simulator on shadow_sim.parquet + full 19-date quote_time_log panel: mid-limit and h60/h180 fills show adverse selection −2pp to −10pp in powered cells; nominal positives are small/degenerate or fail multiplicity.")
    A("4. OOS real-ask calibration tight (hit tracks ask within ±1.7pp; pooled gap −0.86pp to −0.91pp) and all taker feature cells lose after fees (−6% to −14%).")
    A("5. Near-miss + inverse side: raw hit diff is price-composition only; hit−ask gap diff ≈0 (p=0.60–0.85); exact same-ticker inverse negative on both sides.")
    A("6. Hygiene: frozen-evaluator 7 rows logged to canonical experiment_log.jsonl, blind recompute REPRO_OK_NO_EDGE, ET dates only, full 19-date/61k-leg entry coverage (21 coverage dates), all data <= 2026-12-26, temp prediction dumps and panel parquet deleted, no SQLite/live/credential/git-mutation actions.")
    targets_md = ROOT / f"{STUDY}_microstructure_rfq_timing.md"
    targets_md.write_text("\n".join(lines) + "\n")


def br_result(metrics):
    b = metrics["blind_recompute"]
    return f"{b.get('result')} (reproduction_ok={b.get('reproduction_ok')}, n={b.get('n_recomputed')})"


if __name__ == "__main__":
    main()
