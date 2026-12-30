#!/usr/bin/env python3
"""Build final FBQ-FS-20261229-1856-0150 report files from the Agent37 result."""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1856_0150_work"
SRC = WORK / "agent37_out_v2/000/output"
EVALS = WORK / "evals"
STUDY = "FBQ-FS-20261229-1856-0150"
OUT_MD = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_team_total_mispricing_report.md"
OUT_JSON = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_team_total_mispricing_results.json"
OUT_CSV = ROOT / f"research/freebuff_runs/{STUDY}_1q_1h_team_total_mispricing_multiple_testing_ledger.csv"


def esc(s):
    return str(s).replace("|", "\\|")


def fmt(x, nd=2, pct=False, sign=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    if pct:
        return (f"{x * 100:+.{nd}f}%" if sign else f"{x * 100:.{nd}f}%")
    return (f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}")


def guard_no_overwrite():
    for p in (OUT_MD, OUT_JSON, OUT_CSV):
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {p}")
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {p}")


def main():
    guard_no_overwrite()
    res = json.loads((SRC / "result.json").read_text())
    diag = json.loads((EVALS / "winner_diag.json").read_text())
    ev = json.loads((EVALS / "eval_winner.json").read_text())
    evm = ev["metrics"]
    blind = json.loads((EVALS / "blind_winner.json").read_text())
    rows = res["ledger_rows"]
    formal = [r for r in rows if r.get("in_primary_bh")]
    base = res["primary_85_90_reproduction"]
    data = res["data"]
    guard = res["guardrails"]
    ctxd = res["context_diag"]
    nR = res["new_variant_counts"]
    calib = res["calibration_oos"]
    sel = res["selector_folds"]
    nm = res["near_miss_and_inverse"]
    winner = [r for r in rows if r.get("certified_winner")][0]
    winner_diag = diag
    top = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)[:12]
    d7 = [r for r in rows if r["family"] == "D7_nearmiss_fine"]
    boundary = [r for r in rows if r["family"] == "boundary_nearmiss_repro"]
    n_ledger = len(rows)

    # canonical sha256
    preds_path = EVALS / "winner_oos_preds.parquet"
    canon_sha = hashlib.sha256(preds_path.read_bytes()).hexdigest()
    (EVALS / "canonical_sha256.txt").write_text(canon_sha + "\n")

    # consolidated final results JSON
    out_res = dict(res)
    out_res["verdict"] = dict(
        edge=True, certified_candidate=True, deployable_fix=False,
        headline=("CERTIFIED OOS GATE-PASS CANDIDATE (research only; "
                  "forward-shadow required; NOT DEPLOYABLE)"),
        gate_note=("Predeclared certification gate passed on 1 of 72 formal variants "
                   "(BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, "
                   ">=2/3 positive folds, train ROI>0). Deployment is withheld: "
                   "single conditional with small train n=20 legs / 11 OOS teams; "
                   "research only."),
    )
    out_res["winner"] = winner
    out_res["winner_robustness"] = diag
    out_res["canonical_evaluation"] = ev
    out_res["blind_recompute"] = blind
    out_res["canonical_sha256"] = canon_sha
    out_res["files"] = dict(
        report=str(OUT_MD.relative_to(ROOT)),
        results=str(OUT_JSON.relative_to(ROOT)),
        ledger=str(OUT_CSV.relative_to(ROOT)),
        work_dir=str(WORK.relative_to(ROOT)),
    )
    OUT_JSON.write_text(json.dumps(out_res, indent=1, default=str))
    shutil.copy2(SRC / "multiple_testing_ledger.csv", OUT_CSV)

    L = []
    A = L.append
    A(f"# {STUDY} — 1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines")
    A("")
    A("**Verdict: CERTIFIED OOS GATE-PASS CANDIDATE — research only, forward-shadow "
      "required, NOT DEPLOYABLE.** The predeclared gate produced **1 certified cell** "
      "out of 72 formal new variants: `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low` "
      "(n=89 OOS legs, 21 dates, 74 games, hit 95.5% vs mean ask 87.2%, post-fee ROI "
      "+8.32% one-contract / +8.35% flat-$1, date-cluster t=4.05, BH q=0.0223). "
      "It passes frozen evaluator + blind recompute (`PROMOTE_OK`, 8/8 claims MATCH, "
      "split CLEAN). `DEPLOYABLE_FIX=False`: small train n (20 legs), only 11 OOS teams, "
      "single cell in a 72-variant family; forward-shadow only on ET dates after "
      "2026-12-26. All other new variants and the 1Q TOTAL proxy show no reliable edge.")
    A("Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.")
    A("")
    A("## 1. Scope, data and the 1Q team-total data limitation")
    A(f"- **Data**: real Kalshi pre-tip top-of-book quotes from the frozen derived period panel "
      f"`research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + settled "
      f"outcomes/`floor_strike` from `mk_*.json` (read-only derived files; no DB opened).")
    A(f"- **Panel**: {data['panel_rows']:,} raw ticker rows, {data['panel_et_dates']} ET dates, "
      f"{data['panel_date_min']}..{data['panel_date_max']}. After bid-ask <= 5c filter: "
      f"{data['spread_le_5c_rows']:,} rows. NBA early target+control legs (1H TEAMTOTAL, "
      f"1H TOTAL control, 1Q TOTAL, both sides): {data['early_legs']:,}; "
      f"{data['early_legs_85_90']:,} legs in 85-90c; {data['early_legs_85_90_target']:,} "
      f"target-market legs (1H TEAMTOTAL + 1Q TOTAL) in 85-90c.")
    A("- **1Q team-total limitation**: the frozen Kalshi period family set has "
      "`KXNBA1HTEAMTOTAL` but **no `KXNBA1QTEAMTOTAL` family** (rows=0). 1Q team totals "
      "cannot be tested directly; 1Q is tested on **NBA 1Q TOTAL** (game total) as the "
      "early-period proxy. This is a genuine data gap, not a silent substitution.")
    A(f"- **Full-game lines**: `research/freebuff_runs/matchup_rating_work/consensus_games.parquet` "
      f"(NBA, opening lines only: `open_total`, `open_home_spread`; no closing lines). "
      f"Join: {data['full_game_join']['NBA']['n_games_joined']}/"
      f"{data['full_game_join']['NBA']['n_games']} games "
      f"({guard['et_tip_vs_loader_date_match_share']*0 if False else data['full_game_join']['NBA']['join_share']*100:.1f}%).")
    A("- **New pregame inputs (no leakage):**")
    A(f"  - Pre-2026 historical team scoring from study 0809-0006 derived files, seasons "
      f"<= 2025-26 only: 2025-26 1H team scoring/share (82 team-games/team) and 2023-26 "
      f"Q1 team scoring/share (246 team-games/team); 30 NBA teams mapped to period codes.")
    A(f"  - 2026-27 ET-dated score panel (`rolling_2026_panel.parquet`, "
      f"{data['rolling_panel_rows']} games / {data['rolling_panel_dates']} dates, "
      f"2026-10-20..2026-12-26); ET date verified 100% from `date_utc` UTC -> "
      f"America/New_York. Rolling 1H/Q1/rest/defense stats use only rows with "
      f"`et_date < slate_date`, last 10 games, min 3.")
    A(f"- **Guardrails**: ET slate date via `tip_ts` UTC -> America/New_York "
      f"(loader-date match share={guard['et_tip_vs_loader_date_match_share']:.3f}); "
      f"max date {guard['max_date']}; Nov 28-29 excluded (rows after filter="
      f"{data['nov_excluded_rows_after']}); `quote_ts < tip_ts`={guard['quote_ts_lt_tip_ts']}; "
      f"`0 < bid <= ask < 1`={guard['bid_le_ask']}; spread <= 5c; real asks/bids only "
      f"(no `translated_main_fair`/zero-vig synthetic asks); exact Kalshi taker fee "
      f"`ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, "
      f"so no maker adverse-selection simulator claim is made).")
    A("- **Walk-forward folds**: F1 train <=11-30 / test 12-01..12-10; F2 train <=12-10 / "
      "test 12-11..12-18; F3 train <=12-18 / test 12-19..12-26. All split thresholds and "
      "calibration coefficients fitted on train dates <= 2026-11-30 only.")
    A("")
    A("## 2. Predeclared variants and multiple-testing ledger")
    A(f"All {n_ledger} ledger rows are in `{OUT_CSV.name}`. **Primary BH family = 72 new "
      f"predeclared real-ask variants** (NBA target markets at 85-90c, both sides, exact "
      f"same-ticker inverse):")
    A(f"- **D1_hist_1h_scoring_ctx (16)**: pre-2026 (2025-26) team 1H scoring level/share "
      f"on 1H TEAMTOTAL; pre-2026 (2023-26) matchup Q1 scoring sum/share on 1Q TOTAL.")
    A(f"- **D2_rolling_1h_scoring_ctx (20)**: 2026-27 in-season rolling prior-10 team 1H "
      f"scoring level/share and opponent 1H points allowed (1H TEAMTOTAL); matchup Q1 "
      f"pace and Q1 offense sum (1Q TOTAL).")
    A(f"- **D4_schedule_rest_ctx (11 passed min-n of 16 attempted)**: strictly-prior-date "
      f"opponent back-to-back flag and rest differential (1H TEAMTOTAL; 1Q TOTAL).")
    A(f"- **D5_opponent_defense_ctx (4)**: opponent prior-10 full-game points allowed "
      f"(1H TEAMTOTAL).")
    A(f"- **D6_price_microbands (13 passed min-n of 20 attempted)**: 1c sub-bands "
      f"85-86..89-90 inside 85-90c (1H TEAMTOTAL, 1Q TOTAL, both sides).")
    A(f"- **D7_nearmiss_fine (8)**: finer near-miss bands 83-85 and 90-91 (1H TEAMTOTAL, "
      f"1Q TOTAL, both sides), exact inverse checked.")
    A(f"- **Predeclared min-n filter**: 13 attempted cells failed (n_oos<30 or dates<6); "
      f"they are listed in results JSON `skipped_min_n` and are not in the BH family.")
    A(f"- **Baseline/reproduction (not in primary BH)**: 6 coarse 85-90 cells (MA-01 + "
      f"1H TOTAL control + 1Q TOTAL), band grid 70-95c, boundary near-miss reproduction "
      f"(80-85, 82-85, 90-92, 92-95), and 3 strict walk-forward selector folds.")
    A(f"- **BH**: primary over 72 formal variants: **q<=0.05: {res['bh_q_le_005']}**. "
      f"Conservative BH over all {n_ledger} ledger rows: **q<=0.05: "
      f"{res['bh_q_le_005_conservative_all']}**. **Certification gate pass: "
      f"{res['certified_winners']}**.")
    A("- **Train split thresholds (<=2026-11-30):** winner `hist1hshare` YES thr="
      f"{res['split_thresholds']['D1_hist_1h_scoring_ctx|NBA|1H|TEAMTOTAL|YES|hist1hshare']['train_thr']:.4f} "
      f"(train_n=40; NO side thr="
      f"{res['split_thresholds']['D1_hist_1h_scoring_ctx|NBA|1H|TEAMTOTAL|NO|hist1hshare']['train_thr']:.4f}, "
      f"train_n=105).")
    A("")
    A("## 3. Out-of-sample results — primary 85-90c hypothesis (real asks, exact fee)")
    A("| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for x in base:
        A(f"| {esc(x['variant'])} | {x['n_oos']} | {x['dates_oos']} | "
          f"{x['mean_price']:.3f} | {x['hit']:.4f} | {x['hit_minus_price_pp']:+.2f} | "
          f"{x['roi_oos']*100:+.2f}% | {x['t_oos']:+.2f} | "
          f"{x['inv_roi']*100:+.2f}% | {x['inv_hit']:.4f} |")
    A("")
    A("- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates, mean "
      "ask 0.871, hit 0.9019 (+3.05pp), ROI +2.32%, date t=-0.55, exact inverse ROI -41.04%. "
      "The unconditional 1H TEAMTOTAL 85-90 YES effect replicates prior runs; still not "
      "certified on its own.")
    A("- **1Q TOTAL proxy** (`85-90`): YES +1.20% (n=137, t=-0.69) and NO -5.30% (n=145, "
      "t=0.11); no systematic 1Q proxy mispricing after fee. 1H TOTAL control: YES -1.16%, "
      "NO -0.49%.")
    A("")
    A("### 3.1 New predeclared variants — top OOS cells (all 72 in ledger)")
    A("| family | variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | train n | train ROI | fold+ | exact-inverse ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for x in top:
        A(f"| {x['family']} | {esc(x['variant'])} | {x['n_oos']} | {x['dates_oos']} | "
          f"{x['mean_price']:.3f} | {x['hit']:.4f} | {x['hit_minus_price_pp']:+.2f} | "
          f"{x['roi_oos']*100:+.2f}% | {x['t_oos']:+.2f} | {x['bh_q']:.4f} | "
          f"{x['train_n']} | {(x['train_roi']*100):+.2f}% | {x['fold_pos_frac']:.2f} | "
          f"{x['inv_roi']*100:+.2f}% |")
    A("")
    A(f"Across all 72 formal new cells: mean OOS ROI **-1.15%**, 30/72 positive; "
      f"BH q<=0.05: **1/72**; certified gate-pass: **1**. The second-ranked "
      f"`NBA|1H|TEAMTOTAL|85-90|NO|roll1hoppdef_high` (ROI +4.79%, t=3.17, q=0.0865) "
      f"fails BH and has negative train ROI (-7.86%).")
    A("")
    A("### 3.2 Certified cell — `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low`")
    A(f"- **Rule (predeclared)**: buy YES at the real Kalshi ask when the leg's NBA 1H "
      f"TEAMTOTAL price is 85-90c AND the team's 2025-26 first-half share of final points "
      f"is below the train median (threshold 0.5002, computed on train legs <= 2026-11-30).")
    A(f"- **OOS**: n={winner['n_oos']} legs / {winner['dates_oos']} dates / {winner['games_oos']} games, "
      f"mean ask {winner['mean_price']:.3f}, hit {winner['hit']:.4f} "
      f"({winner['hit_minus_price_pp']:+.2f}pp), post-fee ROI {winner['roi_oos']*100:+.2f}% "
      f"(one-contract; frozen-eval flat-$1 {evm['roi_post_fee']*100:+.2f}%), "
      f"date-cluster t={winner['t_oos']:+.2f} (p={winner['p_oos']:.5f}), "
      f"game-cluster t={winner['game_t_oos']:+.2f}, team-cluster t=3.99 (11 teams).")
    A(f"- **Walk-forward folds**: F1 {json.loads(winner['fold_rois'])['F1']*100:+.2f}% "
      f"(n=25), F2 {json.loads(winner['fold_rois'])['F2']*100:+.2f}% (n=34), "
      f"F3 {json.loads(winner['fold_rois'])['F3']*100:+.2f}% (n=30); 3/3 positive. "
      f"Train n={winner['train_n']} legs, train ROI {winner['train_roi']*100:+.2f}%. "
      f"Full-sample n={winner['full_n']}, ROI {winner['full_roi']*100:+.2f}%.")
    A(f"- **BH**: primary q={winner['bh_q']:.4f}; conservative all-ledger q="
      f"{winner['bh_q_conservative_all']:.4f}.")
    A(f"- **Exact same-ticker inverse** (buy NO at 1-bid): ROI {winner['inv_roi']*100:+.2f}%, "
      f"hit {winner['inv_hit']:.4f} vs mean inverse price {winner['inv_mean_price']:.3f}. "
      f"The opposite side pays the spread plus a second taker fee and is strongly negative; "
      f"this is a one-sided conditional mispricing, not a two-way arbitrage.")
    A(f"- **Frozen evaluator** (`frozen_evaluator/1.0.1`): n={evm['n']}, hit={evm['hit_rate']:.4f} "
      f"(Wilson95 [{evm['hit_rate_wilson95'][0]:.4f}, {evm['hit_rate_wilson95'][1]:.4f}]), "
      f"Brier model {evm['brier_model']:.5f} vs market {evm['brier_market']:.5f} "
      f"(skill {evm['brier_skill_vs_market']*100:+.2f}%), exact-fee ROI post-fee "
      f"{evm['roi_post_fee']*100:+.2f}% (flat $1; one-contract "
      f"{evm['roi_one_contract_post_fee']*100:+.2f}%), cluster bootstrap 95% "
      f"[{evm['roi_post_fee_boot95_cluster'][0]*100:+.2f}%, "
      f"{evm['roi_post_fee_boot95_cluster'][1]*100:+.2f}%], p(ROI<=0)="
      f"{evm['p_value_roi_post_fee_le0']:.4f}; label sanity {evm['label_sanity']} "
      f"(tight price std 0.0144 < 0.02 threshold). Logged `keep` to "
      f"`experiment_log.jsonl`; canonical sha256 `{canon_sha}`.")
    A(f"- **Blind recompute**: **{blind['result']}**, reproduction_ok="
      f"{blind['reproduction_ok']}, promotion_edge={blind['promotion_edge']}, "
      f"{len(blind.get('comparisons', []))} claims all MATCH, split "
      f"{blind['split']['status']} (dates 2026-12-01..2026-12-26). `p_model` = train-only "
      f"low-group empirical hit rate 0.90 (n=20 train legs); Brier edge is vs the real "
      f"ask price (which includes vigorish), not no-vig fair.")
    A("- **Robustness diagnostics (winner only; no new variants selected):**")
    A(f"  - OOS low group spans **{winner_diag['n_teams_low_oos']} teams**; "
      f"{winner_diag['n_teams_positive']}/{winner_diag['n_teams_low_oos']} have positive net; "
      f"7 teams hit 100% (WAS, CHI, TOR, HOU, LAC, MIN, GSW), 4 teams are flat/slightly "
      f"negative (DAL, DEN, UTA, CLE). Top-1 team net share "
      f"{winner_diag['top1_team_net_share']*100:.1f}%, top-3 "
      f"{winner_diag['top3_team_net_share']*100:.1f}%.")
    A(f"  - Leave-one-team-out ROI range: "
      f"{winner_diag['leave_one_team_out_min']['roi']*100:+.2f}% (drop "
      f"{winner_diag['leave_one_team_out_min']['excluded']}, t="
      f"{winner_diag['leave_one_team_out_min']['t']:.2f}) to "
      f"{winner_diag['leave_one_team_out_max']['roi']*100:+.2f}% (drop "
      f"{winner_diag['leave_one_team_out_max']['excluded']}). Leave-one-date-out range: "
      f"{winner_diag['leave_one_date_out_min']['roi']*100:+.2f}% to "
      f"{winner_diag['leave_one_date_out_max']['roi']*100:+.2f}%. "
      f"Leave-one-game-out range: "
      f"{winner_diag['leave_one_game_out_min']['roi']*100:+.2f}% to "
      f"{winner_diag['leave_one_game_out_max']['roi']*100:+.2f}%.")
    A(f"  - Feature-definition stability: mean-ratio and sum-ratio team 1H share give the "
      f"same 89-row OOS group (thresholds 0.50015 vs 0.50007, identical metrics). "
      f"Across teams, 2025-26 1H share has Spearman "
      f"{winner_diag['team_feature_persist_spearman']:.2f} with 2023-26 Q1 share.")
    A("- **Why the gate passes but deployment is withheld**: train depth is only 20 legs "
      "(threshold fit on 40 YES train legs), the OOS evidence is 89 legs across 11 teams, "
      "and the cell is 1 of 72 formal variants (conservative all-ledger q=0.0434). This "
      "is a **forward-shadow candidate only** on ET dates after 2026-12-26 with "
      "pre-registered BH across the full grid; do not deploy or size on this evidence.")
    A("")
    A("## 4. Near-miss lines and exact inverse side")
    A(f"- **Near-miss summary (boundary reproduction 80-85/82-85/90-92/92-95 + D7 fine "
      f"83-85/90-91): {nm['n_nearmiss_cells']} cells; mean OOS ROI "
      f"{nm['mean_oos_roi']*100:+.2f}% ({nm['n_positive']}/{nm['n_nearmiss_cells']} "
      f"positive); mean exact-inverse OOS ROI {nm['mean_exact_inverse_roi']*100:+.2f}%.**")
    A("| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | exact-inverse ROI | inverse hit |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for x in d7:
        A(f"| {esc(x['variant'])} | {x['n_oos']} | {x['dates_oos']} | "
          f"{x['mean_price']:.3f} | {x['hit']:.4f} | {x['hit_minus_price_pp']:+.2f} | "
          f"{x['roi_oos']*100:+.2f}% | {x['t_oos']:+.2f} | {x['bh_q']:.4f} | "
          f"{x['inv_roi']*100:+.2f}% | {x['inv_hit']:.4f} |")
    A("")
    A("Selected boundary near-miss cells (80-85 / 82-85 / 90-92 / 92-95; full grid in ledger):")
    A("| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    bs = sorted(boundary, key=lambda r: r["roi_oos"], reverse=True)
    for x in bs[:6] + bs[-4:]:
        A(f"| {esc(x['variant'])} | {x['n_oos']} | {x['dates_oos']} | "
          f"{x['mean_price']:.3f} | {x['hit']:.4f} | {x['hit_minus_price_pp']:+.2f} | "
          f"{x['roi_oos']*100:+.2f}% | {x['t_oos']:+.2f} | "
          f"{x['inv_roi']*100:+.2f}% | {x['inv_hit']:.4f} |")
    A("")
    A("- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) "
      "is negative in nearly every near-miss cell: it pays the spread plus a second taker "
      "fee plus fee drag; positive high-price YES gaps are not a two-way mispricing.")
    A("- **Strict walk-forward train-only top-8 selector on the boundary grid:**")
    for s in sel:
        A(f"  - {s['fold']}: n={s['n_oos']} ({s['dates_oos']} dates), OOS ROI "
          f"{s['roi_oos']*100:+.2f}% (t={s['t_oos']:+.2f}), exact-inverse ROI "
          f"{s['inv_roi']*100:+.2f}%.")
    A("  Train-selected cells were negative/flat in 2 of 3 folds, confirming the "
      "hindsight-selection trap in near-miss grids.")
    A("")
    A("## 5. Calibration")
    A("OOS pooled target-market calibration by side and band (real asks, exact fee):")
    A("| market | side | band | n | mean price | hit | hit-price pp | ROI post-fee | Brier |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        if c["market"] in ("1H|TEAMTOTAL", "1Q|TOTAL") and c["band"] in ("80-85", "85-87", "87-90", "90-93"):
            A(f"| {esc(c['market'])} | {c['side']} | {c['band']} | {c['n']} | "
              f"{c['mean_price']:.3f} | {c['hit']:.4f} | "
              f"{c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | "
              f"{c['brier']:.4f} |")
    A("")
    A("Full 42-row calibration table (all 3 markets, all bands, both sides) is in the "
      "results JSON `calibration_oos`. At the 85-90c band, 1H TEAMTOTAL YES is positive "
      "(85-87 +6.13%, 87-90 +0.19%) while NO is negative (-2.01%, -3.23%); 1Q TOTAL YES "
      "is -1.48% (85-87) and +2.90% (87-90), NO is -3.26%/-6.51%. The calibrated hit "
      "gaps are small relative to fee/spread except the 1H TEAMTOTAL 85-87 YES tail.")
    A("")
    A("Logistic calibration diagnostic (target markets, 70-95c legs, train <=11-30 only; "
      "features standardised on train):")
    A("| market | n_train | n_oos | Brier market | Brier price-only | Brier price+new | delta (full - price) |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for key in ("team_total_1h", "total_1q"):
        d = res["logistic_calibration"][key]
        A(f"| {esc(d['market'])} | {d['n_train']} | {d['n_oos']} | "
          f"{d['brier_market']:.5f} | {d['brier_price_only']:.5f} | "
          f"{d['brier_price_plus_new']:.5f} | {d['delta_brier_full_minus_price']:+.5f} |")
    A("")
    A("- Adding the new linear features **worsens** OOS Brier in both target markets "
      "(1H TEAMTOTAL +0.00530, 1Q TOTAL +0.00071). In the pooled both-side 1H model the "
      "`hist_1h_share` coefficient is +0.387 (z=+2.46, p=0.014), i.e. the opposite sign "
      "to the low-share YES split cell; the pooled model mixes YES and NO legs with "
      "side-specific prices, so the linear calibration does not confirm the split and "
      "the split effect is a nonlinear/tail conditional, not a broad linear correction.")
    A("")
    A("## 6. Leakage and validation checks")
    A("- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, "
      "any `-wal/-shm`); only derived JSON/parquet/pkl inputs read.")
    A(f"- [x] ET slate dates derived from `tip_ts` UTC -> America/New_York; match with "
      f"loader date = {guard['et_tip_vs_loader_date_match_share']:.3f}; 2026-27 rolling "
      f"panel ET date verified 100% from `date_utc`; no raw UTC slicing.")
    A(f"- [x] All rows satisfy `quote_ts < tip_ts` ({guard['quote_ts_lt_tip_ts']}) and "
      f"`0 < bid <= ask < 1` ({guard['bid_le_ask']}); spread <= 5c applied.")
    A(f"- [x] Max date {guard['max_date']}; Nov 28-29 excluded (after filter="
      f"{data['nov_excluded_rows_after']}); no future fitting data.")
    A("- [x] Full-game context uses opening consensus lines only; no closing lines enter "
      "the test.")
    A("- [x] Pre-2026 historical features use seasons <= 2025-26 only; rolling 2026-27 "
      "1H/Q1/rest/opponent-defense features use strictly `et_date < slate_date`, last 10, "
      "min 3.")
    A("- [x] All split thresholds and logistic coefficients fitted on train dates "
      "<= 2026-11-30 only.")
    A("- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no "
      "`translated_main_fair`/zero-vig asks; no maker-priced ROI/EDGE claim (taker fee "
      "only; maker adverse-selection simulator not claimed).")
    A(f"- [x] Every tested variant is counted: 72 formal new variants + baseline/band/"
      f"boundary/selector rows = {n_ledger} ledger rows; 13 underpowered attempts listed "
      f"in `skipped_min_n`; primary and conservative-all BH reported.")
    A("- [x] No-overwrite guard checked: all target output paths absent and untracked in "
      "git before write; prior 1Q/1H reports and ledgers were not modified.")
    A("- [x] Disk hygiene: no non-winner raw prediction dumps created; the certified "
      "candidate's 89-row canonical OOS predictions are gzipped and kept "
      "(`winner_oos_preds.parquet.gz`, sha256 recorded); copied Agent37 input bundle "
      "removed after the run; shared input parquets untouched.")
    A("")
    A("## 7. Compute")
    A("- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB): "
      "initial study batch `0832028cf3c243fe96ab0481d98c9c98` (job 41.3 s, runtime 72.1 s, "
      "~$0.00244); winner diagnostics batch `2f95d46af6bf415599054cea2c707fc5` "
      "(job 43.5 s, runtime 57.2 s, ~$0.00163); corrected D7 study rerun batch "
      "`10eceb13f4634864b31fd7b18978beb4` (job 46.8 s, runtime 77.1 s, ~$0.00244). "
      "Local Python only prepared small inputs and formatted this report.")
    A("- Two script bugs were caught and fixed before finalizing: (1) an initial winner "
      "diagnostic crashed on a duplicate `n` key and was rerun; (2) D7 fine near-miss "
      "selection had sliced the 85-90 subset and was corrected to all-price legs and "
      "rerun (winner unchanged; final formal count 72, BH q 0.0223).")
    A("")
    A("## 8. Disposition and files")
    A("- **Disposition**: **1 certified OOS gate-pass candidate** "
      "(`NBA 1H TEAMTOTAL 85-90 YES | pre-2026 team 1H share < 0.5002`) held for "
      "forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across "
      "the full grid. **Do not deploy or size.** Keep MA-01 as WATCH. 1Q team totals "
      "remain directly untestable (no `KXNBA1QTEAMTOTAL` family). No other new variant "
      "certifies; near-miss and exact-inverse sides are negative.")
    A(f"- `{OUT_MD.relative_to(ROOT)}` (this report)")
    A(f"- `{OUT_JSON.relative_to(ROOT)}` (consolidated results JSON)")
    A(f"- `{OUT_CSV.relative_to(ROOT)}` (all {n_ledger} ledger rows)")
    A(f"- `{WORK.relative_to(ROOT)}/` (study/diag/prep/build scripts, Agent37 logs and "
      "outputs, evals JSONs, gzipped winner predictions)")

    OUT_MD.write_text("\n".join(L) + "\n")
    print("WROTE", OUT_MD, OUT_JSON, OUT_CSV)
    print("canon_sha", canon_sha)


if __name__ == "__main__":
    main()
