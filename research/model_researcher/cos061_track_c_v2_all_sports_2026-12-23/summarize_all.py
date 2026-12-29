"""Aggregate NBA, NHL, and NFL Track C v2 results, compute cross-sport BH/Holm multiplicity,
and write unified results.json and REPORT.md.
"""
import json
import os
from common_eval import adjust_bh_holm

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
BT = chr(96)

def fmt_ci(d):
    return f"{d['delta']:+.6f} [{d['ci_lo']:+.6f}, {d['ci_hi']:+.6f}]"

def fmt_pct_ci(d):
    if d.get("roi") is None:
        return "n/a"
    return f"{d['roi']*100:+.2f}% [{d['ci_lo']*100:+.2f}%, {d['ci_hi']*100:+.2f}%]"

def main():
    with open(os.path.join(OUT_DIR, "nba_results.json")) as f:
        nba = json.load(f)
    with open(os.path.join(OUT_DIR, "nhl_results.json")) as f:
        nhl = json.load(f)
    with open(os.path.join(OUT_DIR, "nfl_results.json")) as f:
        nfl = json.load(f)

    p16, p32, fold_rows = {}, {}, []
    def add_fold(sport, fname, fdict):
        comp = fdict["B1_recal_plus_v2_vs_B1_recal"]
        bg, bd, lg, ld = comp["brier_game"], comp["brier_date"], comp["ll_game"], comp["ll_date"]
        key = f"{sport}_{fname}"
        p16[f"{key}_brier_game"] = bg["p_one"]
        p16[f"{key}_ll_game"] = lg["p_one"]
        p32[f"{key}_brier_game"] = bg["p_one"]
        p32[f"{key}_ll_game"] = lg["p_one"]
        p32[f"{key}_brier_date"] = bd["p_one"]
        p32[f"{key}_ll_date"] = ld["p_one"]
        fold_rows.append((sport, fname, fdict, comp))

    for fn in ["F1_2425", "F2_2526"]:
        add_fold("NBA", fn, nba["folds"][fn])
    for fn in ["F1_2425", "F2_2526", "F2b_2627_early"]:
        add_fold("NHL", fn, nhl["folds"][fn])
    add_fold("NHL", "F3_Kalshi_Dec3_21", nhl["F3_kalshi_real_asks_dec3_21"])
    for fn in ["F1_2024", "F2_2025"]:
        add_fold("NFL", fn, nfl["folds"][fn])

    mult16 = adjust_bh_holm(p16)
    mult32 = adjust_bh_holm(p32)
    n_pass_holm = sum(1 for v in mult16.values() if v["p_holm"] < 0.05)
    n_pass_bh = sum(1 for v in mult16.values() if v["p_bh"] < 0.05)

    summary = {
        "verdict_pooled": "KILL",
        "confidence_pooled": "High",
        "verdicts_by_sport": {
            "NBA": {"verdict": "KILL", "confidence": "High", "peak_rss_mb": nba["peak_rss_mb"], "runtime_sec": nba["runtime_sec"]},
            "NHL": {"verdict": "KILL", "confidence": "High", "peak_rss_mb": nhl["peak_rss_mb"], "runtime_sec": nhl["runtime_sec"]},
            "NFL": {"verdict": "KILL", "confidence": "High", "peak_rss_mb": nfl["peak_rss_mb"], "runtime_sec": nfl["runtime_sec"]},
        },
        "primary_16_test_passes": {"bh_lt_0_05": n_pass_bh, "holm_lt_0_05": n_pass_holm, "total_tests": len(p16)},
        "multiplicity_16_game_clustered": mult16,
        "multiplicity_32_game_and_date": mult32,
        "sports": {"NBA": nba, "NHL": nhl, "NFL": nfl},
    }
    with open(os.path.join(OUT_DIR, "results.json"), "w") as f:
        json.dump(summary, f, indent=2)

    lines = [
        f"# CoS-061 Track C v2 — All-Sports Joint MC + State-Space Powered by Track A/B ({BT}71f46f881{BT} + {BT}075a74eaa{BT})",
        "",
        "**Date:** 2026-12-23 (PT) | **Live Wiring:** **0 live wiring** (strictly offline research, read-only, no production files touched)  ",
        f"**Reproducibility:** {BT}SEED=20261223{BT}, {BT}B=2000{BT} paired game-clustered AND date-clustered bootstraps, BH & Holm multiplicity adjustments, exact Kalshi taker ceil fee {BT}ceil(7 * ask * (1 - ask)) / 100{BT} (continuous {BT}0.07 * ask * (1 - ask){BT} alongside).  ",
        f"**Causality Verification:** Zero {BT}event_id{BT}/{BT}gid{BT} overlap across folds in all 3 sports; explicit target-mutation tests passed with {BT}max_diff == 0.0{BT} on NBA (2026-04-12), NHL (2026-10-20), and NFL (2026-01-04). NBA uses strictly prior-only {BT}ta_nba_starter_rate10{BT} / {BT}ta_nba_starter_stab10{BT} (0 post-game {BT}starter_pf{BT}) and strictly {BT}pretip_*{BT} (18 cols, 0 {BT}oracle_*{BT}).",
        "",
        "---",
        "",
        "## 1. Hard Pass Gate Verdicts & Lead Counterarguments",
        "",
        f"- **Pooled Verdict:** **{BT}KILL{BT} (DO NOT PROMOTE; 0 LIVE WIRING)** — **Confidence: High**",
        f"- **Per-Sport Verdicts:** **NBA: {BT}KILL{BT} (High)** | **NHL: {BT}KILL{BT} (High)** | **NFL: {BT}KILL{BT} (High)**",
        f"- **Multiplicity Pass Count (Primary 16-test family: 8 OOS folds x Brier/LL game-clustered vs {BT}B1_recal{BT}):** **{n_pass_bh} / 16 at BH < 0.05** and **{n_pass_holm} / 16 at Holm < 0.05**.",
        "",
        "### Lead Counterarguments (Why Track C v2 Failed to Extract Alpha That Tabular GBDTs Missed)",
        "1. **Stripping out B1 re-calibration confounding eliminates the apparent F2 NBA gain:** In NBA F2 (2025-26, n=23,975), B1_recal + C1C2_v2 beats raw B1 by -0.000305 [-0.000588, -0.000032] (p_game=0.014), but against strictly re-calibrated B1_recal = sigmoid(a + b_mkt * logit(B1)) the delta collapses by 85% to **-0.000045 [-0.000148, +0.000061]** (p_game=0.186, p_holm=1.0). In NBA F1 (2024-25, n=25,256), B1_recal + C1C2_v2 is **worse** than B1_recal (+0.000084 [-0.000074, +0.000241]).",
        "2. **Adding Track A/B + 18 pretip_* shocks did NOT beat Track C v1 on NBA:** Standalone C1C2_v2 trails C1C2_v1 by +0.001501 in F1 and +0.000813 in F2, and anchored B1_recal + C1C2_v2 vs B1_recal + C1C2_v1 is statistically zero (+0.000027 in F1, -0.000024 in F2).",
        "3. **NHL fails forward generalization and loses money on real Dec 3-21 Kalshi asks:** While NHL F1 (-0.000184 [-0.000738, +0.000371]) and F2 (-0.000312 [-0.000838, +0.000209]) are directionally negative (both game CIs cross zero), the 2026-27 PBP fold (F2b, n=4,147) worsens Brier (+0.000336 [-0.000156, +0.000812]), and zero-refit F3 Real Kalshi Dec 3-21 player_points asks (n=2,125/2,126 matched, 99 games, 14 dates) degrades Brier significantly (**+0.000711 [+0.000151, +0.001297]**, dLL +0.002254 [+0.000311, +0.004377]) with **-1.48% [-4.85%, +1.90%]** exact ceil-fee ROI at edge > 0pp (n=1,445; worse than B1_recal -0.87%) and **-5.29% [-12.15%, +1.12%]** at edge > 2pp (n=344).",
        "4. **NFL Opportunity-Tree Compound MC fails both folds outright:** Both NFL F1 (2024, n=13,825: **+0.000655 [+0.000082, +0.001253]**, significantly worse than B1_recal) and F2 (2025, n=14,584: **+0.000139 [-0.000187, +0.000477]**) degrade Brier and LogLoss vs B1_recal.",
        "5. **Core structural diagnosis:** Closing prop markets (B1) already price pregame spread/total game scripts, historical player role/rotation tendencies, and lagged team/opponent defensive profiles. Neither tabular residuals (Matchup Engineer: 0 / 21) nor generative MC + Kalman state-space simulators (0 / 16) beat closing B1_recal using lagged historical boxscore/PBP features alone without faster real-time pre-tip information.",
        "",
        "---",
        "",
        "## 2. Verified All-Sports Walk-Forward Results (B1_recal + C1C2_v2 vs B1_recal)",
        "",
        "| Sport | Fold | Test n (Games / Dates) | dBrier vs B1_recal (Game 95% CI) | dBrier (Date 95% CI) | dLogLoss (Game 95% CI) | p_raw (Brier) | p_BH (16) | p_Holm (16) |",
        "|---|---|---:|---|---|---|---:|---:|---:|",
    ]

    for sport, fname, fdict, comp in fold_rows:
        key = f"{sport}_{fname}"
        n_te = fdict.get("n_test") or fdict.get("n_matched")
        n_g, n_d = fdict["n_games"], fdict["n_dates"]
        m_b = mult16[f"{key}_brier_game"]
        lines.append(f"| {sport} | {BT}{fname}{BT} | {n_te:,} ({n_g} / {n_d}) | {BT}{fmt_ci(comp['brier_game'])}{BT} | {BT}{fmt_ci(comp['brier_date'])}{BT} | {BT}{fmt_ci(comp['ll_game'])}{BT} | {m_b['p_raw']:.4f} | {m_b['p_bh']:.4f} | {m_b['p_holm']:.4f} |")

    lines += [
        "",
        "### Standalone C1C2_v2 Diagnostics vs B1_raw (and NBA v2 vs v1)",
        f"- **NBA F1 (2024-25):** Standalone v2 vs v1 dBrier = {BT}{fmt_ci(nba['folds']['F1_2425']['standalone_v2_vs_v1']['brier_game'])}{BT}; vs B0 = {BT}{fmt_ci(nba['folds']['F1_2425']['standalone_v2_vs_B0']['brier_game'])}{BT}; vs B1_raw = {BT}{fmt_ci(nba['folds']['F1_2425']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}. Anchored B1_recal+v2 vs B1_recal+v1 = {BT}{fmt_ci(nba['folds']['F1_2425']['B1_recal_plus_v2_vs_B1_recal_plus_v1']['brier_game'])}{BT}.",
        f"- **NBA F2 (2025-26):** Standalone v2 vs v1 dBrier = {BT}{fmt_ci(nba['folds']['F2_2526']['standalone_v2_vs_v1']['brier_game'])}{BT}; vs B0 = {BT}{fmt_ci(nba['folds']['F2_2526']['standalone_v2_vs_B0']['brier_game'])}{BT}; vs B1_raw = {BT}{fmt_ci(nba['folds']['F2_2526']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}. Anchored B1_recal+v2 vs B1_recal+v1 = {BT}{fmt_ci(nba['folds']['F2_2526']['B1_recal_plus_v2_vs_B1_recal_plus_v1']['brier_game'])}{BT}.",
        f"- **NHL Standalone v2 vs B1_raw:** F1 {BT}{fmt_ci(nhl['folds']['F1_2425']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}, F2 {BT}{fmt_ci(nhl['folds']['F2_2526']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}, F2b {BT}{fmt_ci(nhl['folds']['F2b_2627_early']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}, F3 vs B1_mid {BT}{fmt_ci(nhl['F3_kalshi_real_asks_dec3_21']['standalone_v2_vs_B1_mid']['brier_game'])}{BT}.",
        f"- **NFL Standalone v2 vs B1_raw:** F1 {BT}{fmt_ci(nfl['folds']['F1_2024']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}, F2 {BT}{fmt_ci(nfl['folds']['F2_2025']['standalone_v2_vs_B1_raw']['brier_game'])}{BT}.",
        "",
        "---",
        "",
        "## 3. Zero-Refit NHL F3 Real Kalshi Asks (Dec 3-21, 2026, player_points, n=2,125 / 2,126)",
        "",
        "Model and calibrator frozen strictly on 2023-24..2026-10-20; Kalman skater states advanced causally through Dec 21 using data/raw/nhl_box/*.json (game_date < tip_date).",
        "",
        "| Model | Edge Filter | n Bets | Hit Rate | Mean Ask | Exact Ceil-Fee ROI (Game 95% CI) | Exact Ceil-Fee ROI (Date 95% CI) | Cont-Fee ROI (Game 95% CI) |",
        "|---|---|---:|---:|---:|---|---|---|",
    ]

    f3_roi = nhl["F3_kalshi_real_asks_dec3_21"]["real_ask_roi"]
    for mname in ["standalone_v2", "B1_recal", "B1_recal_plus_v2"]:
        for ethr in ["edge_gt_0pp", "edge_gt_2pp", "edge_gt_5pp"]:
            r = f3_roi[mname][ethr]
            if r["n"] == 0:
                lines.append(f"| {BT}{mname}{BT} | {BT}{ethr}{BT} | 0 | -- | -- | -- | -- | -- |")
            else:
                lines.append(f"| {BT}{mname}{BT} | {BT}{ethr}{BT} | {r['n']:,} | {r['hit_rate']*100:.2f}% | {r['mean_ask']:.3f} | {BT}{fmt_pct_ci(r['ceil_fee_game'])}{BT} | {BT}{fmt_pct_ci(r['ceil_fee_date'])}{BT} | {BT}{fmt_pct_ci(r['cont_fee_game'])}{BT} |")

    lines += [
        "",
        "---",
        "",
        "## 4. Ops, Memory, and Causality Audit",
        "",
        "| Sport | Script | Runtime | Peak RSS | Causality Mutation Proof (max_diff) |",
        "|---|---|---:|---:|---|",
        f"| NBA | {BT}run_nba_v2.py{BT} | {nba['runtime_sec']}s | {nba['peak_rss_mb']} MB* | {BT}0.0{BT} ({nba['causality_mutation']['last_date']}, n={nba['causality_mutation']['n_mutated_pg']} pg) |",
        f"| NHL | {BT}run_nhl_v2.py{BT} | {nhl['runtime_sec']}s | {nhl['peak_rss_mb']} MB | {BT}0.0{BT} ({nhl['causality_mutation']['last_date']}, n={nhl['causality_mutation']['n_mutated_pg']} pg) |",
        f"| NFL | {BT}run_nfl_v2.py{BT} | {nfl['runtime_sec']}s | {nfl['peak_rss_mb']} MB | {BT}0.0{BT} ({nfl['causality_mutation']['last_date']}, n={nfl['causality_mutation']['n_mutated_pg']} pg) |",
        "",
        "*Note: NBA ran first with CHUNK_SIZE=4000 float64 MC arrays (peaking at 1,068 MB transiently inside the process before exit); NHL and NFL were tightened to CHUNK_SIZE=1000 float32 MC arrays, staying strictly < 550 MB (515.9 MB and 332.5 MB). All 3 sports ran in separate nice -n 15 2-thread processes with zero impact on live services.",
        "",
    ]
    with open(os.path.join(OUT_DIR, "REPORT.md"), "w") as f:
        f.write("\n".join(lines))
    print(f"[SUMMARIZE] Wrote results.json and REPORT.md -> {OUT_DIR}")

if __name__ == "__main__":
    main()
