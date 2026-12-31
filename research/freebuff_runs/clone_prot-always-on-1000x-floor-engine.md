# 00_FBQ-CLONE-20261230-2349-prot-always-on-1000x-floor-engine

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Run (UTC): 2026-12-31T08:20:27Z; pre-registered cells=12; B=2000 date/game-cluster bootstrap; BH q across 12 formal cells.
- Research only: zero bets/RFQs/API calls; zero SQLite opened; `translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; ET slate dates; Nov 28-29 excluded; no git push.

## 1. Strongest Counterargument First

- **No local *PROT quote panel exists before the fixed split.** `quote_time_log` has **0 true *PROT series rows**; the 1200 apparent ticker matches are non-PROT series (e.g. player surname Protas in `KXNHLPTS`). PROT rows exist only in `data/real_kalshi_combos.jsonl` placed legs/leg_grades (1230 unique placed tickers, 1671 graded tickers).
- **Chronological calibration cannot be fit.** Pre-cutoff (<= 2026-12-02) settled PROT YES 85-95 rows n=3 (dates=['2026-11-10', '2026-11-27']) and placed ask rows=0; there are zero pre-cutoff high-floor rows in the control F3 panel (starts 2026-12-03 00:00:00). The test therefore uses a frozen `p_model = p_market` no-fit baseline, and the PROT test panel covers only 467 legs over 5 ET dates (coverage gate 15+ dates / 23k+ legs FAIL for PROT).
- **PROT YES 85-95 taker ROI is negative and unprotected controls beat it.** Primary PROT test cell n=458 ROI=-0.0694 (95% date CI [-0.07854864641930012, -0.05539650883021903], p=0.0010) vs same-band STD controls on overlapping dates n=788 ROI=-0.0228; PROT hit rate 0.8472 vs mean ask 0.9008. Ladder survival at 50x-1000x is far below breakeven with and without RFQ haircut.
- **Maker claims are not allowed:** `shadow_sim.parquet` has 0 PROT rows; the fill-conditional simulator is diagnostic only. No promotion without Maya's 6-gate audit and real Blaine's explicit approval.

## 2. Data, Split and Guardrail Audit

- **PROT panel (real Kalshi asks):** unique placed tickers=1230, leg_grades tickers=1671; settled hit/miss/void rows in band=878; test window 2026-12-03..2026-12-26 hit/miss rows=458 over 5 ET dates (['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']); Dec 27+ excluded (sealed holdout), holdout band rows excluded=396.
- **Pre-cutoff train slice (<= 2026-12-02):** settled PROT rows=3, YES 85-95 rows=3 over dates=['2026-11-10', '2026-11-27']; placed ask available=0. No model can be fit; frozen baseline uses real ask = p_market.
- **Unprotected STD control panel (F3 real Kalshi):** rows=15223, ET dates=18 (2026-12-03..2026-12-26), 85-95 YES band rows=2197 (18 dates), hit rate=0.8917.
- **Full Dec-2026 F3 coverage audit (quote_time_log + results):** NBA prop ticker-sides=50,610, tickers=25,305, ET dates=19 (2026-12-03 00:00:00..2026-12-26 00:00:00), gate(15+ dates/23k+ legs)=True; PROT series rows=0.
- **ET slate-date joins:** F3 `slate_date` from game_start_ts America/New_York; PROT date from Kalshi event ticker validated against placed_at converted to America/New_York (agreement rate=0.9727); no raw UTC `[:10]` slicing. Nov 28-29 rows excluded=0. SQLite opened=False. `translated_main_fair` used=0.

## 3. Formal Pre-Registered Cells (n<=12, exact taker fee)

| cell | metric | n | dates | games | hit rate | mean ask | estimate | 95% date CI | p | date-cluster t | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| C01_PROT_YES_85_95_TAKER | taker_roi_fee | 458 | 5 | 222 | 0.8472 | 0.9008 | -0.0694 | [-0.0785, -0.0554] | 0.0010 | -10.18 | 0.0013 |
| C02_PROT_YES_85_95_TAKER_NBA | taker_roi_fee | 424 | 5 | 195 | 0.8561 | 0.9011 | -0.0598 | [-0.0658, -0.0467] | 0.0010 | -13.76 | 0.0013 |
| C03_PROT_YES_85_95_TAKER_PLACED_ASK | taker_roi_fee | 358 | 4 | 122 | 0.8408 | 0.9006 | -0.0761 | [-0.0859, -0.0581] | 0.0010 | -12.34 | 0.0013 |
| C04_STD_CTRL_YES_85_95_TAKER_ALL_DATES | taker_roi_fee | 2197 | 18 | 117 | 0.8917 | 0.8960 | -0.0154 | [-0.0303, 0.0017] | 0.0790 | -1.98 | 0.0790 |
| C05_STD_CTRL_YES_85_95_TAKER_OVERLAP_DATES | taker_roi_fee | 788 | 5 | 41 | 0.8871 | 0.8978 | -0.0228 | [-0.0387, 0.0045] | 0.0760 | -2.32 | 0.0790 |
| C06_PROT_MINUS_STD_HIT_GAP_OVERLAP | hit_rate_gap | 1246 | 5 | 263 | n/a | n/a | -0.0397 | [-0.0613, -0.0175] | 0.0010 | n/a | 0.0013 |
| C07_PROT_MINUS_STD_ROI_GAP_OVERLAP | roi_gap | 1246 | 5 | 263 | n/a | n/a | -0.0474 | [-0.0723, -0.0209] | 0.0010 | n/a | 0.0013 |
| C08_LADDER_50X_PROT_RFQ | ladder_roi_fee_rfq | 2000 | 5 | 222 | 0.0025 | 0.0189 | -0.9589 | [-1.0000, -1.0000] | 0.0060 | n/a | 0.0072 |
| C09_LADDER_100X_PROT_RFQ | ladder_roi_fee_rfq | 2000 | 5 | 222 | 0.0000 | 0.0095 | -1.0000 | [-1.0000, -1.0000] | 0.0010 | n/a | 0.0013 |
| C10_LADDER_250X_PROT_RFQ | ladder_roi_fee_rfq | 2000 | 5 | 222 | 0.0000 | 0.0038 | -1.0000 | [-1.0000, -1.0000] | 0.0010 | n/a | 0.0013 |
| C11_LADDER_500X_PROT_RFQ | ladder_roi_fee_rfq | 2000 | 5 | 222 | 0.0000 | 0.0019 | -1.0000 | [-1.0000, -1.0000] | 0.0010 | n/a | 0.0013 |
| C12_LADDER_1000X_PROT_RFQ | ladder_roi_fee_rfq | 2000 | 5 | 222 | 0.0000 | 0.0009 | -1.0000 | [-1.0000, -1.0000] | 0.0010 | n/a | 0.0013 |

## 4. PROT vs Unprotected Controls and Ladder 50x-1000x

| target | pool | mean legs k | ticket price | empirical joint survival | naive independence survival | ratio | ROI (taker fee, RFQ haircut) | 95% CI | p(ROI<=0) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 50x | PROT_85_95 | 37.8 | 0.0189 | 0.002500 | 0.002013 | 1.242 | -0.9589 | [-1.0000, -1.0000] | 0.9975 |
| 50x | STD_CTRL_OVERLAP | 36.6 | 0.0189 | 0.031500 | 0.012592 | 2.502 | -0.4771 | [-1.0000, 15.0793] | 0.9685 |
| 100x | PROT_85_95 | 44.4 | 0.0095 | 0.000000 | 0.000672 | 0.000 | -1.0000 | [-1.0000, -1.0000] | 1.0000 |
| 100x | STD_CTRL_OVERLAP | 43.1 | 0.0094 | 0.011000 | 0.005863 | 1.876 | -0.6387 | [-1.0000, -1.0000] | 0.9890 |
| 250x | PROT_85_95 | 53.0 | 0.0038 | 0.000000 | 0.000165 | 0.000 | -1.0000 | [-1.0000, -1.0000] | 1.0000 |
| 250x | STD_CTRL_OVERLAP | 51.5 | 0.0038 | 0.006500 | 0.002126 | 3.058 | -0.4589 | [-1.0000, -1.0000] | 0.9935 |
| 500x | PROT_85_95 | 59.7 | 0.0019 | 0.000000 | 0.000054 | 0.000 | -1.0000 | [-1.0000, -1.0000] | 1.0000 |
| 500x | STD_CTRL_OVERLAP | 57.9 | 0.0019 | 0.002500 | 0.000996 | 2.511 | -0.5850 | [-1.0000, -1.0000] | 0.9975 |
| 1000x | PROT_85_95 | 66.3 | 0.0009 | 0.000000 | 0.000018 | 0.000 | -1.0000 | [-1.0000, -1.0000] | 1.0000 |
| 1000x | STD_CTRL_OVERLAP | 64.3 | 0.0009 | 0.002000 | 0.000463 | 4.320 | -0.3517 | [-1.0000, -1.0000] | 0.9980 |

- Ladder simulation resamples whole games with replacement (joint within-game outcomes preserved); it is not naive leg independence. Ticket price is the product of real leg asks; stop when product ask <= 1/target. Fee is exact ceil taker fee on flat $1 stake; RFQ haircut uses Exp 335 median buckets (all ladders land in 29+ legs, H=0.6651).
- Empirical game-cluster survival is on average 0.248x of naive-independence survival for PROT ladders (naive independence overstates survival when <1); even before RFQ haircut, 50x-1000x PROT ladders have negative net EV (no-RFQ ROI range -1.000 to -0.883). STD control ladder table is reported as descriptive context only (not a formal cell).

## 5. Maker Fill-Conditional Simulation & Multiplicity

- `maker_fill_simulator.py` on `gh031_work/input_clean/shadow_sim.parquet`: rows=9989, NBA rows=5536, PROT rows=0, ET dates=10 (<15). maker_claim_allowed=False. CoS-064 Guardrail 3 diagnostic run on gh031_work/input_clean/shadow_sim.parquet: PROT rows=0 (STD series only), so fill-conditional PROT maker ROI/EDGE is NOT_ESTIMABLE; no maker ROI/EDGE claim is made. STD arms are diagnostic context only, not a claim for this study.

| diagnostic arm | n | n_fill | fill rate | y_fill | adverse vs all | fill ROI ceil |
|---|---:|---:|---:|---:|---:|---:|
| SHADOW|NBA_STD|80_95|bid | 1685 | 188 | 0.112 | 0.8564 | -0.0184 | -0.0141 |
| SHADOW|NBA_STD|80_95|bid1c | 1685 | 457 | 0.271 | 0.8643 | -0.0104 | -0.0129 |
| SHADOW|NBA_STD|35_95|bid | 2925 | 437 | 0.149 | 0.7208 | -0.0624 | -0.0304 |
| SHADOW|NBA_STD|35_95|bid1c | 2925 | 852 | 0.291 | 0.7570 | -0.0262 | -0.0161 |

- Multiplicity: 12 pre-registered cells, BH q<=0.05 count=10, Holm q<=0.05 count=10. No cell clears positive real-fee EV with n>=50, date-clustered t>=3.0, BH q<=0.05 and 95% CI lower>0.

## 6. Frozen Evaluator, Blind Recompute and Verdict

- `frozen_evaluator.py` primary PROT test slice (real ask, taker fee): n=458, brier=0.13197729257641921, brier_market=0.13197729257641921, brier_skill_vs_market=0.0, log_loss=0.44178674190512823, roi_post_fee=-0.06942371394322318, hit_rate=0.8471615720524017.
- `blind_recompute.py`: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, split_status=CLEAN.
- **Gate:** PASS requires every pre-registered cell real-fee positive EV, date-clustered t>=3.0, BH q<=0.05, n>=50, 95% bootstrap CI lower>0, AND `blind_recompute.py` exits PROMOTE_OK. Cells passing all=0; blind PROMOTE_OK=False. Verdict remains **NO EDGE / INCONCLUSIVE** due to negative PROT floor EV, coverage failure, and no chronological PROT trainability.
- Hard human boundary respected: research only; no live bets/orders/RFQs/API calls/secrets/live wiring; no existing git-tracked report overwritten; per-row prediction dump deleted per disk hygiene after evaluation.

## 7. Artifacts

- `clone_prot-always-on-1000x-floor-engine.py`
- `clone_prot-always-on-1000x-floor-engine.json`
- `clone_prot-always-on-1000x-floor-engine.md`
- Shared inputs read-only: `fbq880_work/f3_panel.parquet`, `gh031_work/input_clean/shadow_sim.parquet`, `fbq667_work/maker_fill_simulator.py`, `data/real_kalshi_combos.jsonl`.
