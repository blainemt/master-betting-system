# 00_FBQ-CLONE-20261229-1244: Real cash-out pattern twin

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; live auto-cashout NOT enabled)

Research only. Read-only inputs; no SQLite DB opened; no bets/RFQs/trading APIs; no live model/recorder/process edits; no credential files read; no git commit/push; all artifacts inside `research/freebuff_runs/`.

## 0. Strongest counterargument first

- All rules lose money on stake (policy ROI -59% to -86%): selling into a 5% haircut shadow bid gives up fair value, so calibrated expected delta EV is negative for every arm (-$17 to -$28 total). The apparent positive paired delta EV of myopic fixed/a low-bankroll Kelly rules is hindsight from only 2 hold wins in 236 tickets, not policy profitability, and real combo RFQ liquidity is often zero.
- Explicit confidence: high for NO EDGE on real-fee positive policy EV; moderate for the non-myopic trigger comparison because the OOS shadow panel has only 236 tickets, 17 ET dates and 2 hold wins.

## 1. Data, fixed split & guardrails

- Fixed chronological split: train/calibration through **2026-12-02 ET**; evaluate **2026-12-03..2026-12-26 ET**; Dec 27+ and Dec 28-Feb 25 holdout sealed (2 Dec-27+ sold ledger rows excluded from all metrics).
- F3 coverage audit (`quote_time_log` + `results.jsonl`, ET slate dates): 611 parquet files, 3,546,300 rows, 80,522 unique tickers overall; OOS Dec 3-26: 3,087,642 rows / 3,087,522 valid-ask rows / 68,254 unique tickers / **24 ET dates** (2026-12-03..2026-12-26); `results.jsonl`: 35,508 rows, 32,478 settled OOS rows over **23 ET dates**, 32,616 OOS tickers joined to results.
- F3 coverage gate (>=15 ET dates and >=23,000 legs/tickers): **True**. Derived F3 panels: `fbq711` {'rows': 57566, 'unique_tickers': 28827, 'et_dates': 18, 'date_min': '2026-12-03', 'date_max': '2026-12-25', 'rows_oos': 57566}; `fbq795` {'rows': 13686, 'unique_tickers': 13686, 'et_dates': 17, 'date_min': '2026-12-03', 'date_max': '2026-12-25', 'rows_oos': 13686}.
- Guardrail 1 (CoS-064): real Kalshi asks / shadow bid marks only; `translated_main_fair` rows used = **0**; no ROI/EDGE claim from synthetic-ask rows.
- Guardrail 2 (CoS-064): all UTC timestamps converted to America/New_York ET `slate_date` before joins; full multi-date Dec-2026 F3 coverage above (never single-date ledger alone).
- Guardrail 3 (CoS-064): no maker-priced ROI/EDGE claim is made -> `maker_fill_simulator.py` is not applicable; `shadow_sim.parquet` is not used for an ROI claim.
- Fees: exact `ceil(0.07*C*p*(1-p)*100)/100` per order (frozen evaluator taker rate). Recorded combo sell fills checked: n=16, max |residual| vs raw `0.07*C*p*(1-p)` = 0.000089; the per-order ceil formula differs by <= $0.01/order (conservative).
- Local Python stayed lightweight (<512 MB, streaming parquet scan + small bootstrap); no Agent37 offload needed for this small panel. No DB opened.

## 2. Real cash-out pattern learned on train (through 2026-12-02 ET)

- Real `result == sold` rows extracted from `data/real_kalshi_combos.jsonl` + `research/live_tracker/history/*.json`; `latest.json` probe: {'date': '2026-12-29', 'n_rows': 15, 'n_sold': 0, 'n_live': 10, 'has_open_legs_export': True, 'used_in_eval': False, 'note': 'latest.json snapshot is 2026-12-29 (post-holdout), contains 0 sold/settled rows; used only as schema probe.'}.
- **Train rows (n=8, ['2026-10-04', '2026-11-28']):** yes_price range [0.0009, 0.010950000000000001, 0.021], revenue/stake range [0.8692811679268738, 2.346709367724227, 7.828790402066411], bid_frac range [0.00083705, 0.010191962225879585, 0.0195608]; 8 of 8 had yes_price <= 0.03; parsed remaining open legs at sale: [18, 11, 20].
- **Eval rows (n=8, ['2026-12-16', '2026-12-26']):** yes_price range [0.009, 0.4415, 0.933], revenue/stake range [1.6659700947473066, 12.651799827970368, 40.08584863952413], bid_frac range [0.008375646426422138, 0.4242717322138264, 0.9286222222222221]; 7 of 8 had bid_frac >= 0.15; 7 had multiple >= 2x.
- **Pattern statement (train only):** pre-Dec-3 Blaine cash-outs are predominantly low-price salvage sales (yes_price <= 0.021) that recover 0.87x-7.83x stake, with many legs still open. There are zero train-period high-bid-fraction profit-protection sales; therefore the non-myopic gates (`net >= 2x stake`, `net/payout >= 0.15`, `open legs >= 2`) are pre-registered from CoS-093B log-wealth theory and this train range, NOT fitted on Dec-3..26 rows.
- **Shadow sale calibration (post-hoc diagnostic, not used to select rules):** n=5 OOS sold tickets matched to last alive p_live; actual yes_price / last p_live median = 0.9970486299862374, range [0.2899017555161862, 1.1137245334952652]; supporting a 5% haircut as a plausible central shadow assumption, with large dispersion.

## 3. Shadow live-path panel & pre-registered arms

- Panel: **236 OOS Kalshi combo tickets**, **17 ET dates** (2026-12-08..2026-12-26), hold wins=2, sold-with-known-hold=5, median stake=$1.50, median face payout=$293.96, median alive snapshots=21.0, median first p_live=0.0016, median max p_live=0.0030.
- Shadow bid = `p_live * (1 - 0.05)` (5% haircut); net = bid*contracts - `ceil(0.07*C*b*(1-b)*100)/100`; p_eff = p_live * `max(0.90, 0.985**min(open-1,6))`.
- **Pre-registered arms (11 total <= 12; 10 decision cells):**

| arm | definition |
|---|---|
| `R0_HOLD` | Never cash out; hold to settlement. |
| `R1_FIXED_2X` | Myopic fixed: sell first snapshot with net >= 2x stake. |
| `R2_FIXED_5X` | Myopic fixed: sell first snapshot with net >= 5x stake. |
| `R3_FIXED_10X` | Myopic fixed: sell first snapshot with net >= 10x stake. |
| `R4_P_LIVE_30` | Myopic threshold: sell first snapshot with p_live >= 0.30. |
| `R5_P_LIVE_50` | Myopic threshold: sell first snapshot with p_live >= 0.50. |
| `R6_KELLY_W250_MYOPIC` | Log-wealth CE trigger (W=$250, margin 0.015 nats) with no profit/progress gate. |
| `R7_KELLY_W50_MYOPIC` | Log-wealth CE trigger (W=$50, margin 0.015 nats) with no profit/progress gate. |
| `R8_NONMYOPIC_W250` | Non-myopic: log-wealth CE (W=$250) AND net>=2x stake AND net/payout>=0.15 AND open legs>=2. |
| `R9_NONMYOPIC_W50` | PRIMARY: non-myopic log-wealth CE (W=$50) AND net>=2x stake AND net/payout>=0.15 AND open legs>=2. |
| `R10_BLAINE_SALVAGE_TWIN` | Train-pattern twin: sell first snapshot with net>=0.85x stake AND net/payout<=0.05 (low-price salvage). |

- Primary hypothesis arm: `R9_NONMYOPIC_W50` (W=$50 near current bankroll). Pass gate requires real-fee **policy net ROI > 0 AND paired delta EV vs HOLD > 0**, n>=50, n_dates>=15, date-clustered t>=3.0, BH q<=0.05 across the 10 decision cells, 95% date-clustered bootstrap CI lower bound > 0, non-myopic arm beating best myopic arm, and blind_recompute PROMOTE_OK.

## 4. OOS shadow-path results (haircut 5%, exact combo fee)

| arm | n_trig | policy ROI | delta EV/ticket | t (date-cluster) | 95% CI delta | BH q | regret vs HOLD | exp. dlog (calibrated) | exp. delta EV (calibrated) | pass cell |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| `R0_HOLD` | 0 | -0.9721 | +0.0000 | 0.00 | [+0.000, +0.000] | NA | +0.0000 | +0.0000 | +0.00 | False |
| `R1_FIXED_2X` | 29 | -0.7504 | +0.6038 | 4.19 | [+0.300, +1.006] | 0.002537 | -0.6038 | +0.0955 | -19.20 | False |
| `R2_FIXED_5X` | 11 | -0.7061 | +0.7241 | 2.53 | [+0.186, +1.502] | 0.03695 | -0.7241 | +0.1408 | -21.09 | False |
| `R3_FIXED_10X` | 6 | -0.6325 | +0.9245 | 1.18 | [+0.000, +2.668] | 0.156 | -0.9245 | +0.1131 | -24.60 | False |
| `R4_P_LIVE_30` | 10 | -0.5863 | +1.0505 | 1.08 | [-0.052, +3.169] | 0.156 | -1.0505 | +0.0918 | -28.32 | False |
| `R5_P_LIVE_50` | 5 | -0.9163 | +0.1519 | 1.07 | [-0.046, +0.493] | 0.156 | -0.1519 | -0.0089 | -4.94 | False |
| `R6_KELLY_W250_MYOPIC` | 11 | -0.7650 | +0.5639 | 1.93 | [+0.124, +1.316] | 0.07159 | -0.5639 | +0.1666 | -16.81 | False |
| `R7_KELLY_W50_MYOPIC` | 73 | -0.6424 | +0.8976 | 4.01 | [+0.370, +1.568] | 0.002537 | -0.8976 | +2.0703 | -26.92 | False |
| `R8_NONMYOPIC_W250` | 3 | -0.7307 | +0.6572 | 1.04 | [+0.000, +1.972] | 0.156 | -0.6572 | +0.0890 | -17.62 | False |
| `R9_NONMYOPIC_W50` | 8 | -0.6392 | +0.9064 | 1.50 | [+0.138, +2.326] | 0.1282 | -0.9064 | +1.0379 | -24.07 | False |
| `R10_BLAINE_SALVAGE_TWIN` | 50 | -0.7108 | +0.7115 | 2.39 | [+0.217, +1.515] | 0.03695 | -0.7115 | +0.2167 | -22.06 | False |

- HOLD baseline: n=236, policy ROI = -0.9721, 2 wins / 236 tickets.
- Every arm has negative **policy net ROI** (real-fee policy EV < 0). The paired delta EV vs HOLD is positive for the myopic fixed/a low-bankroll Kelly arms in the realized sample (only 2 hold wins), yet their **calibrated expected delta EV is negative** (selling at a 5% haircut below fair value always destroys expected dollars), so this is hindsight, not positive EV. The pre-registered non-myopic primary `R9_NONMYOPIC_W50` triggers only 8 times and has t=1.50 (<3.0) with policy ROI -0.6392; `R8_NONMYOPIC_W250` triggers 3 times, t=1.04. Non-myopic gating improves per-trigger expected log-wealth (R9 0.130 nats/trigger vs R7 0.028) but is underpowered and does not beat myopic delta EV in realized terms.

## 5. Haircut stress (shadow bid p_live*(1-h))

| arm | h | n_trig | policy ROI | delta EV/ticket | t | CI lower |
|---|---:|---:|---:|---:|---:|---:|
| `R1_FIXED_2X` | h00 | 33 | -0.6103 | +0.9850 | 2.92 | +0.3939 |
| `R1_FIXED_2X` | h05 | 29 | -0.7504 | +0.6038 | 4.19 | +0.3016 |
| `R1_FIXED_2X` | h10 | 28 | -0.7571 | +0.5855 | 4.21 | +0.3017 |
| `R1_FIXED_2X` | h20 | 22 | -0.8125 | +0.4345 | 3.29 | +0.1965 |
| `R6_KELLY_W250_MYOPIC` | h00 | 11 | -0.7925 | +0.4890 | 2.23 | +0.1307 |
| `R6_KELLY_W250_MYOPIC` | h05 | 11 | -0.7650 | +0.5639 | 1.93 | +0.1307 |
| `R6_KELLY_W250_MYOPIC` | h10 | 9 | -0.6980 | +0.7462 | 1.45 | +0.0868 |
| `R6_KELLY_W250_MYOPIC` | h20 | 4 | -0.8909 | +0.2212 | 1.73 | +0.0000 |
| `R7_KELLY_W50_MYOPIC` | h00 | 82 | -0.6024 | +1.0065 | 4.19 | +0.4338 |
| `R7_KELLY_W50_MYOPIC` | h05 | 73 | -0.6424 | +0.8976 | 4.01 | +0.3820 |
| `R7_KELLY_W50_MYOPIC` | h10 | 68 | -0.6664 | +0.8324 | 3.81 | +0.3332 |
| `R7_KELLY_W50_MYOPIC` | h20 | 59 | -0.7425 | +0.6253 | 3.45 | +0.2413 |
| `R8_NONMYOPIC_W250` | h00 | 3 | -0.7178 | +0.6924 | 1.04 | +0.0000 |
| `R8_NONMYOPIC_W250` | h05 | 3 | -0.7307 | +0.6572 | 1.04 | +0.0000 |
| `R8_NONMYOPIC_W250` | h10 | 3 | -0.7090 | +0.7164 | 1.04 | +0.0000 |
| `R8_NONMYOPIC_W250` | h20 | 1 | -0.8773 | +0.2581 | 1.04 | +0.0000 |
| `R9_NONMYOPIC_W50` | h00 | 12 | -0.5714 | +1.0910 | 1.55 | +0.1847 |
| `R9_NONMYOPIC_W50` | h05 | 8 | -0.6392 | +0.9064 | 1.50 | +0.1382 |
| `R9_NONMYOPIC_W50` | h10 | 7 | -0.6725 | +0.8156 | 1.41 | +0.0673 |
| `R9_NONMYOPIC_W50` | h20 | 3 | -0.7387 | +0.6355 | 1.04 | +0.0000 |
| `R10_BLAINE_SALVAGE_TWIN` | h00 | 56 | -0.6831 | +0.7869 | 2.68 | +0.2404 |
| `R10_BLAINE_SALVAGE_TWIN` | h05 | 50 | -0.7108 | +0.7115 | 2.39 | +0.2172 |
| `R10_BLAINE_SALVAGE_TWIN` | h10 | 48 | -0.7309 | +0.6566 | 2.29 | +0.2156 |
| `R10_BLAINE_SALVAGE_TWIN` | h20 | 44 | -0.7624 | +0.5711 | 2.23 | +0.1888 |

- Higher haircuts (10-20%) shrink trigger counts and net proceeds; no arm becomes real-fee policy positive at any haircut.

## 6. Frozen evaluator & blind recompute

- Shadow-mark prediction table (one row per OOS ticket at first alive snapshot; outcome=hold_win, p_market=shadow bid, p_model=conservative p_eff): n=236, hit_rate=0.0085, brier_model=0.00652, brier_market=0.00656, brier_skill_vs_market=+0.00688, roi_post_fee=-0.9761, cluster CI=[-1.0, -0.9387542678411381].
- `frozen_evaluator.py` CLI logged status=discard (cli_returncode=0, logged=True).
- `blind_recompute.py` result: **PROMOTE_OK** (rc=0, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.006876807203474389); claimed={'n': 236, 'hit_rate': 0.00847457627118644, 'brier': 0.006519634345151262, 'brier_model': 0.006519634345151262, 'brier_market': 0.006564779065115466, 'brier_skill_vs_market': 0.006876807203474389, 'log_loss': 0.0274886878220634, 'ece_10bin': 0.01458690025133028, 'roi_post_fee': -0.976124505241561}.
- Note: a PROMOTE_OK reproduction here only means the shadow-mark numbers reproduce (tiny Brier skill vs the 5% haircut bid); policy EV gate fails and policy ROI is negative, so verdict stays NO EDGE. Raw preds CSV was deleted after the checks; compact JSON/report kept.

## 7. Gate decision

- pre-registered cells tested: 10 (<=12); passed cells: []
- primary `R9_NONMYOPIC_W50`: policy ROI -0.6392, delta EV/ticket +0.9064, t=1.50, CI lower +0.1382, BH q=0.1282, triggers=8, calibrated dlog=+1.0379, calibrated delta EV=-24.07
- non-myopic primary beats best myopic delta EV: False
- blind_recompute PROMOTE_OK: True
- **pass=False**; reasons: ['no_pre_registered_cell_clears_real_fee_positive_policy_ev_t_t3_bh_ci', 'R1_FIXED_2X:policy_roi<=0', 'R2_FIXED_5X:policy_roi<=0', 'R2_FIXED_5X:t<3', 'R3_FIXED_10X:policy_roi<=0', 'R3_FIXED_10X:t<3', 'R3_FIXED_10X:bh_q>0.05', 'R3_FIXED_10X:ci_lo<=0', 'R4_P_LIVE_30:policy_roi<=0', 'R4_P_LIVE_30:t<3', 'R4_P_LIVE_30:bh_q>0.05', 'R4_P_LIVE_30:ci_lo<=0', 'R5_P_LIVE_50:policy_roi<=0', 'R5_P_LIVE_50:t<3', 'R5_P_LIVE_50:bh_q>0.05', 'R5_P_LIVE_50:ci_lo<=0', 'R6_KELLY_W250_MYOPIC:policy_roi<=0', 'R6_KELLY_W250_MYOPIC:t<3', 'R6_KELLY_W250_MYOPIC:bh_q>0.05', 'R7_KELLY_W50_MYOPIC:policy_roi<=0', 'R8_NONMYOPIC_W250:policy_roi<=0', 'R8_NONMYOPIC_W250:t<3', 'R8_NONMYOPIC_W250:bh_q>0.05', 'R8_NONMYOPIC_W250:ci_lo<=0', 'R9_NONMYOPIC_W50:policy_roi<=0', 'R9_NONMYOPIC_W50:t<3', 'R9_NONMYOPIC_W50:bh_q>0.05', 'R10_BLAINE_SALVAGE_TWIN:policy_roi<=0', 'R10_BLAINE_SALVAGE_TWIN:t<3', 'nonmyopic_primary_does_not_beat_best_myopic_delta_ev']
- **Hard human boundary respected:** research/simulation only; live auto-cashout is NOT enabled.

## 8. Limitations

- Shadow sell bid is modeled as p_live*(1-haircut), not a recorded combo bid quote; real Dec 25 RFQs often got 0 maker quotes.
- Only 2 hold wins out of 236 OOS live-tracked tickets -> realized paired delta EV is dominated by which losing tickets happened to get rescued; calibrated expected delta EV is negative for every rule.
- Only 17 ET dates and 5 sold tickets with known hold outcome in the OOS shadow panel; dates are clustered and bootstrap CIs are wide.
- Pre-Dec-3 train cash-outs are 8 low-price salvage sales (yes_price <= 0.021); no pre-Dec-3 high-bid-fraction profit-protection sales exist, so non-myopic gates are theory + train-range based, not fitted on eval rows.
- No maker-priced ROI/EDGE claim is made; maker_fill_simulator is therefore not applicable.
- Dec 27+ and Dec 28-Feb 25 holdout rows were excluded from all evaluation metrics and sealed.

Artifacts: `research/freebuff_runs/clone_real-cashout-pattern-twin.py`, `.md`, `.json`; `_preds.csv` deleted after frozen_evaluator/blind_recompute (NO EDGE); work dir cleaned; experiment_log.jsonl appended by frozen_evaluator; no git commit/push.
