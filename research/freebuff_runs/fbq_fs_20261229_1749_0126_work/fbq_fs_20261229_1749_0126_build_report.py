#!/usr/bin/env python3
"""Build the Markdown report for FBQ-FS-20261229-1749-0126 from compact outputs."""
import json
from pathlib import Path

import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "FBQ-FS-20261229-1749-0126_1q_1h_team_total_mispricing"
R = json.loads((HERE / f"{STEM}_results.json").read_text())
L = pd.read_csv(HERE / f"{STEM}_multiple_testing_ledger.csv")

g = R["guardrails"]
d = R["data"]
v = R["verdict"]
cd = R["context_diag"]
st = R["split_thresholds"]
cal = R["calibration_oos"]
cm = R["calibration_model"]
nm = R["near_miss_and_inverse"]
sel = R["selector_folds"]
prim = R["primary_85_90_reproduction"]["cells"]
formal = L[L["in_primary_bh"] == True].copy()
formal_sorted = formal.sort_values("roi_oos", ascending=False)

def esc(x):
    return str(x).replace("|", "\\|")


out = []
A = out.append
A("# FBQ-FS-20261229-1749-0126 — 1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines")
A("")
A(f"**Verdict: {v['headline']}.** `EDGE=False`, `DEPLOYABLE_FIX=False`.")
A("Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commits/pushes.")
A("Primary 85-90c hypothesis is **not** supported after exact Kalshi taker fees and multiple-testing")
A("control. The top new conditional cell (`NBA 1H TEAMTOTAL 85-90 YES | ladder_far_med`) is")
A("small-train/fragile and is logged for forward-shadow only, not deployment.")
A("")
A("## 1. Scope, data and the 1Q team-total data limitation")
A("- **Data**: real Kalshi pre-tip top-of-book quotes from the frozen derived period panel")
A("  `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + settled outcomes")
A("  and `floor_strike` from `mk_*.json` (read-only derived files; no DB opened).")
A(f"- **Panel**: {d['panel_rows']:,} raw ticker rows, {d['panel_et_dates']} ET dates, "
  f"{d['panel_date_min']}..{d['panel_date_max']}. After bid-ask <= 5c filter: "
  f"{d['spread_le_5c_rows']:,} rows. Target/control early legs built (both sides, exact same-ticker")
A("  inverse): 28,478; with full-game opening-line context: 27,652 (97.1%).")
A("- **1Q team-total limitation**: the frozen Kalshi period family set has `KXNBA1HTEAMTOTAL`")
A(f"  ({d['family_inventory_nba_period'].get('KXNBA1HTEAMTOTAL', 0):,} rows), but **no `KXNBA1QTEAMTOTAL` family** "
  f"(rows={d['n_1q_team_total_rows']}). 1Q is")
A("  therefore tested on **NBA 1Q TOTAL** (game total) as the early-period proxy, plus a derived")
A("  1Q-total-vs-full-game parity context. This is a genuine data gap, not a silent substitution.")
A("- **Full-game lines**: `research/freebuff_runs/matchup_rating_work/consensus_games.parquet`")
A("  (NBA, 2026-11-06..2026-12-26). **Opening lines only** (`open_total`, `open_home_spread`) are used")
A("  so no post-quote closing information enters the test. Join: "
  f"{d['full_game_join']['n_games_joined']}/{d['full_game_join']['n_games']} games "
  f"({d['full_game_join']['join_share']*100:.1f}%).")
A("  Convention: positive `open_home_spread` = home underdog; home expected team points =")
A("  (total - spread)/2, away = (total + spread)/2. Naive anchors: 0.5 x full-game team points")
A("  for 1H TEAMTOTAL; 0.25 x full-game total for 1Q TOTAL.")
A("- **Historical full-game-line models**: `hist_model_cache.json` from FBQ-FS-20261228-1841-0030,")
A("  fitted on seasons <= 2025-26 only (1H team n=2,462 sigma=8.23; 1Q game n=3,579 sigma=8.08;")
A("  1H game n=1,231 sigma=12.11). Used only for the market-vs-model split and calibration diagnostic.")
A("- **Guardrails**: ET slate date from `tip_ts` UTC -> America/New_York (no UTC slicing); max date")
A("  2026-12-26; Nov 28-29 excluded (rows=0); `quote_ts < tip_ts` true for 100% of rows;")
A("  `0 < bid <= ask < 1` true for 100% of rows; spread <= 5c; real asks/bids only (no")
A("  `translated_main_fair`/zero-vig synthetic asks); exact Kalshi taker fee")
A("  `ceil(0.07*p*(1-p)*100)/100`; OOS ROI = sum(y - ask - fee)/sum(ask + fee). No maker-priced")
A("  ROI/EDGE claim is made, so no maker adverse-selection simulation is claimed.")
A("- **Walk-forward folds**: F1 train <=11-30 / test 12-01..12-10; F2 train <=12-10 /")
A("  test 12-11..12-18; F3 train <=12-18 / test 12-19..12-26. All split thresholds are fitted on")
A("  train dates <= 2026-11-30 only.")
A("- **Compute**: full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 GB), batch")
A("  `0f6bc85314a2464cb7764987420f97b4`, job 65.9 s, estimated cost $0.000323; local Python only")
A("  formatted this report.")
A("")
A("## 2. Predeclared variants and multiple-testing ledger")
A(f"All {len(L)} ledger rows are in `{STEM}_multiple_testing_ledger.csv`. The **primary BH family** is")
A(f"the {R['n_formal_new_variants']} new predeclared real-ask variants on NBA 1H TEAMTOTAL and 1Q TOTAL at 85-90c")
A("(both sides, exact same-ticker inverse):")
A("- **C1_strike_gap_open (8)**: per market/side train-median split of the side-consistent distance")
A("  between the contract strike and the naive full-game anchor (`deep` vs `shallow` gap).")
A("- **C2_market_vs_model (8)**: per market/side train-median split of real ask minus the pre-2026-27")
A("  historical full-game-line model fair probability (`mkt_rich_vs_model` vs `mkt_cheap_vs_model`).")
A("- **C3_home_away (4)**: NBA 1H TEAMTOTAL 85-90c split by opening-line home vs away team.")
A("- **C4_ladder_distance (8)**: per market/side train-median split of the side-consistent distance")
A("  of the strike from the same-game Kalshi ladder-implied median (`ladder_far_med` vs `ladder_near_med`).")
A(f"- **Baseline/reproduction (not in primary BH, logged)**: {int((L['phase']=='A_band_cell_repro').sum())} band cells "
  f"(70-95c both sides, 1H TEAMTOTAL + 1Q TOTAL + 1H TOTAL control, coarse 85-90c including MA-01),")
A(f"  {int((L['phase']=='A_nearmiss_boundary').sum())} boundary near-miss cells (82-85c / 90-92c both sides), and")
A(f"  {int((L['phase']=='W_selector').sum())} strict walk-forward selector folds.")
A(f"- **BH**: primary BH over the {R['n_formal_new_variants']} formal variants: **q<=0.05: {R['bh_q_le_005']}**. "
  f"Conservative BH over ALL {len(L)} ledger rows with OOS p-values: **q<=0.05: {R['bh_q_le_005_conservative_all']}**.")
A(f"- **Certification gate**: BH q<=0.05, OOS ET-date-cluster t>=3, n>=50, dates>=10, OOS ROI>0,")
A(f"  >=2/3 positive folds, positive train ROI. Gate-pass rows: **{R['certified_winners']}**.")
A("- **Train split thresholds** (<=2026-11-30): " + "; ".join(
    f"{k}: thr={x['train_thr']:.3f} (n={x['train_n']})" for k, x in st.items()) + ".")
A("")
A("## 3. Out-of-sample results — primary 85-90c hypothesis (real asks, exact taker fee)")
A("| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for c in prim:
    A(f"| {esc(c['variant'])} | {c['n_oos']} | {c['dates_oos']} | {c['mean_price']:.3f} | "
      f"{c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_oos']*100:+.2f}% | "
      f"{c['t_oos']:+.2f} | {(c['inv_roi']*100 if c['inv_roi'] is not None else float('nan')):+.2f}% | "
      f"{(c['inv_hit'] if c['inv_hit'] is not None else float('nan')):.4f} |")
A("")
A("No 85-90c cell is significant: 1H TEAMTOTAL YES has a small positive hit gap (+3.05pp, ROI")
A("+2.32%) but date t=-0.55; NO loses after fee/spread (-2.78%). 1Q TOTAL YES is +1.20% (t=-0.69) and")
A("NO -5.30%. 1H TOTAL control is calibrated-to-negative (-1.16% YES, -0.49% NO).")
A("The **exact same-ticker inverse side** of high-price legs is strongly negative in every cell")
A("(-15% to -41% ROI): it pays the spread plus a second taker fee and ~6-10% fee capital drag on")
A("low-price legs, so any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.")
A("")
A("### New predeclared variants — top OOS cells (full 28-row grid in ledger)")
A("| family | variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | fold+ | train ROI | exact-inverse ROI |")
A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in formal_sorted.head(12).itertuples():
    A(f"| {r.family} | {esc(r.variant)} | {r.n_oos} | {r.dates_oos} | {r.mean_price:.3f} | "
      f"{r.hit:.4f} | {r.hit_minus_price_pp:+.2f} | {r.roi_oos*100:+.2f}% | {r.t_oos:+.2f} | "
      f"{r.bh_q:.3g} | {r.fold_pos_frac:.2f} | "
      f"{(r.train_roi*100 if pd.notna(r.train_roi) else float('nan')):+.2f}% | "
      f"{(r.inv_roi*100 if pd.notna(r.inv_roi) else float('nan')):+.2f}% |")
A("")
A("Across all 28 new formal cells: mean OOS ROI "
  f"**{formal['roi_oos'].mean()*100:+.2f}%**, "
  f"{int((formal['roi_oos']>0).sum())}/28 positive; BH q<=0.05: **0/28**; certified gate-pass: **0**.")
A(f"The top cell `NBA|1H|TEAMTOTAL|85-90|YES|ladder_far_med` has OOS n=75 / 21 dates, hit 94.67%,")
A("ROI +9.43%, date t=+2.37 (p=0.014), BH q=0.393, train n=19 (small) and train ROI +3.41%,")
A("inverse ROI -72.11%. It fails BH and train sample depth; WATCH forward-shadow only.")
A("NO-side context cells are all negative or near zero after fees; `ladder_distance` and")
A("`strike_gap_open` do not produce a stable two-sided edge.")
A("")
A("## 4. Near-miss lines and exact inverse side")
A(f"- **Near-miss base cells (target markets, bands 70-75 / 75-80 / 80-85 / 90-93 / 93-95 plus boundary")
A(f"  82-85 / 90-92, both sides): {nm['n_cells']} cells; mean OOS ROI {nm['mean_roi_oos']*100:+.2f}% "
  f"({nm['pos_cells']}/{nm['n_cells']} positive);")
A(f"  mean exact-inverse OOS ROI {nm['mean_inv_roi_oos']*100:+.2f}%.** Lower bands and 90-93/93-95 NO")
A("  sides are generally negative; isolated positive YES cells (e.g. 1H TEAMTOTAL 85-87 YES +5.81%,")
A("  93-95 YES +3.98%) are not BH-significant and their exact inverse is deeply negative.")
A("| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | inverse ROI | inverse hit |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for c in sorted(nm["cells"], key=lambda x: x["variant"]):
    A(f"| {esc(c['variant'])} | {c['n_oos']} | {c['dates_oos']} | {c['mean_price']:.3f} | "
      f"{c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_oos']*100:+.2f}% | "
      f"{c['t_oos']:+.2f} | {(c['inv_roi']*100 if c['inv_roi'] is not None else float('nan')):+.2f}% | "
      f"{(c['inv_hit'] if c['inv_hit'] is not None else float('nan')):.4f} |")
A("")
A("- **Strict walk-forward train-only top-8 boundary near-miss selector** (selects top boundary cells")
A("  by train ROI, then evaluates on each next OOS fold):")
A("| fold | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for s in sel:
    A(f"| {esc(s['variant'])} | {s['n_oos']} | {s['dates_oos']} | {s['mean_price']:.3f} | "
      f"{s['hit']:.4f} | {s['hit_minus_price_pp']:+.2f} | {s['roi_oos']*100:+.2f}% | "
      f"{s['t_oos']:+.2f} | {(s['inv_roi']*100 if s['inv_roi'] is not None else float('nan')):+.2f}% |")
A("")
A("The selector loses in all 3 OOS folds (-2.49%, -1.61%, -5.18%), confirming the hindsight-selection")
A("trap in near-miss grids.")
A("")
A("## 5. Calibration")
A("OOS pooled calibration (both sides, real ask/bid, exact taker fee):")
A("| period | mtype | side | band | n | mean price | hit | hit-price pp | ROI post-fee | Brier |")
A("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
for c in cal:
    A(f"| {c['period']} | {c['mtype']} | {c['side']} | {c['band']} | {c['n']} | "
      f"{c['mean_price']:.3f} | {c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | "
      f"{c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |")
A("")
A("Markets are broadly calibrated in hit rate across bands; post-fee ROI is negative in most NO")
A("and near-miss cells. (1H TEAMTOTAL 93-95 NO has OOS n=11 < 30 so it is shown here but not")
A("entered as a ledger variant cell.)")
A("")
A("Train-fitted logistic calibration (train <=11-30, OOS folds; targets: 1H TEAMTOTAL + 1Q TOTAL):")
A("| model | n_train | n_oos | OOS Brier | Brier vs market | extra coef z | extra coef p |")
A("|---|---:|---:|---:|---:|---:|---:|")
for tag, m in cm.items():
    if "oos_brier" not in m:
        continue
    z = m.get("extra_coef_z", "")
    pv = m.get("extra_coef_p", "")
    A(f"| {tag} | {m['n_train']} | {m['n_oos']} | {m['oos_brier']:.5f} | "
      f"{m['oos_brier_vs_market']:+.5f} | "
      f"{(f'{z:+.2f}' if z != '' else '')} | {(f'{pv:.3g}' if pv != '' else '')} |")
A("")
A("Parity residual adds no reliable OOS calibration power (Brier delta +0.00012, z=+0.41, p=0.68);")
A("market-vs-model residual is also weak (Brier improves only 0.00006, z=-1.28, p=0.20). The")
A("ladder-distance term has an in-sample z=-5.01 but **worsens** OOS Brier vs price-only (+0.00095),")
A("so it is not reliable. Price-only OOS Brier is 0.13486 vs market 0.13463 (delta +0.00023).")
A("")
A("## 6. Leakage and validation checks")
A(f"- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).")
A(f"- [x] ET slate dates derived from `tip_ts` UTC -> America/New_York; match with loader close-time ET date "
  f"= {g['et_tip_vs_loader_date_match_share']*100:.1f}%; no raw UTC slicing.")
A(f"- [x] All rows satisfy `quote_ts < tip_ts` ({g['all_quote_ts_lt_tip_ts']}) and `0 < bid <= ask < 1` "
  f"({g['all_bid_le_ask']}); spread <= 5c filter applied.")
A(f"- [x] Max date 2026-12-26; Nov 28-29 excluded (raw rows {d['nov_excluded_rows_raw']}, after {d['nov_excluded_rows_after']}); "
  "no future fitting data.")
A("- [x] Full-game context uses opening consensus lines only; no closing-line information enters selection.")
A("- [x] Historical model fits use seasons <= 2025-26 only (max date 2026-04-12).")
A("- [x] All split thresholds and selector rankings fitted on train dates <= 2026-11-30 only.")
A("- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.")
A("- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adversary simulator not claimed).")
A("- [x] Every tested variant is listed in the ledger; BH primary over new formal C1-C4 and conservative")
A("      sensitivity BH over all ledger rows both show 0 hits at q<=0.05.")
A("- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; prior")
A("      1Q/1H reports and ledgers were not modified.")
A("- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; only compact JSON, ledger CSV,")
A("      report MD, and the study script remain; copied Agent37 inputs were removed after the run.")
A("")
A("## 7. Disposition and files")
A("- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01")
A("  (`NBA 1H TEAMTOTAL YES 85-90c`) and the fragile `NBA 1H TEAMTOTAL 85-90 YES | ladder_far_med`")
A("  cell as WATCH forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the")
A("  full grid; never quote full-sample ROI without OOS folds and the exact-inverse side.")
A(f"- `research/freebuff_runs/{STEM}_report.md` (this report)")
A(f"- `research/freebuff_runs/{STEM}_results.json` (consolidated results)")
A(f"- `research/freebuff_runs/{STEM}_multiple_testing_ledger.csv` (all {len(L)} variants)")
A("- `research/freebuff_runs/fbq_fs_20261229_1749_0126_work/` (study script, Agent37 outputs/run log, report builder)")
(HERE / f"{STEM}_report.md").write_text("\n".join(out) + "\n")
print("wrote", HERE / f"{STEM}_report.md", len(out), "lines")
