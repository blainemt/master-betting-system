# CLONE-20261228-POSCORR-STACK — Positive-correlation same-game stacks on real Kalshi asks
**Verdict: CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)** (`EDGE=True`, `DEPLOYABLE_FIX=False`; research only).
Generated: 2026-12-28T12:59:29.128102+00:00 UTC; runtime 10.98s; pre-registered cells=12; B=2000 game/date cluster bootstrap; BH q across 12 cells.

## 1. Strongest counterargument first
- **Pre-registered lift did not clear the gate.** Winning cells (n>=50, dates>=15, real-fee ROI>0, ROI at h=0.834>0, date-cluster t>=3.0, BH q<=0.05, game+date bootstrap CI lower>0, Brier skill>0, blind_recompute PROMOTE_OK): **1 / 12**.
- **RFQ haircut risk is decisive.** Primary stress h=0.834 (W4-D27 2-19-leg median retention) is conservative; same-game K<=6 real-fill retention sample is tiny (n=6 receipts / 6 combos), so break-even h is reported for every cell. Any cell that only survives at h=1.0 is not actionable.
- **1000x ladder projection is descriptive only.** Mean-field projection uses primary-cell averages; 1000x tickets are far below n=50 per slate and no 1000x EDGE is claimed.

## 2. Data, split and guardrail audit
- **Historical panel:** `fbq795_work/hist_panel.parquet`, 3 seasons ['2023-24', '2024-25', '2025-26'], primary cell hist pairs=16,978 over 1280 games / 471 dates; real-vig `consensus_main` with real vig (yes_ask+no_ask ~1.068), `translated_main_fair` used=0.
- **F3 panel:** `_fbq711_work/f3_panel.parquet` built from `quote_time_log` pregame quotes + `results.jsonl` finalized yes/no tickers: 57,566 side-rows, 28,827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); coverage gate (>=15 dates, >=23k legs) = **True**.
- **ET slate-date joins:** `date == America/New_York(game_start_utc)` mismatch rows = 0; Nov 28-29 rows = 0; max date 2026-12-25 <= 2026-12-26; no raw UTC `[:10]` slicing.
- **Raw quote-log audit reference:** 1,351,021 legs, 30,952 tickers, 20 ET dates (2026-12-03..2026-12-25), gate=True; results binary tickers=33925.
- **F3 NBA prop join:** 14,126 NBA tickers; 10,471 selected legs (one per game x player x market x side, line closest to 0.50 on that side) over 17 dates / 109 games; chosen-side ask band [0.2, 0.8].
- **Fixed split:** history through 2026-04-12 (<= 2026-12-02); evaluation 2026-12-03..2026-12-25 (<= 2026-12-26); Dec 27+ sealed. Copula rho and empirical lift frozen on history only.
- **Guardrails:** zero bets/RFQs/API calls; zero SQLite opened; real Kalshi asks only; exact taker fee; no maker-priced ROI/EDGE claim (maker simulator run as diagnostic only).

## 3. Frozen historical pairwise-lift table (2023-24..2025-26)
| cell | relation | markets | side | hist pairs | hit A | hit B | joint | lift realized | lift vs mid | copula rho | F1 actual/pred | F2 actual/pred |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C01_SP_PTS_TPM_YES | same_player | pts+tpm | yes | 16,978 | 0.484 | 0.461 | 0.347 | 1.556 | 1.432 | 0.627 | 1.0173299694192115 | 1.027487123036091 |
| C02_SP_PTS_TPM_NO | same_player | pts+tpm | no | 16,978 | 0.516 | 0.539 | 0.402 | 1.445 | 1.560 | 0.811 | 1.0100456512637894 | 1.0169787705916544 |
| C03_SP_PTS_REB_YES | same_player | pts+reb | yes | 18,827 | 0.485 | 0.477 | 0.272 | 1.173 | 1.096 | 0.149 | 1.0019079761803538 | 1.007477372812046 |
| C04_SP_PTS_REB_NO | same_player | pts+reb | no | 18,827 | 0.515 | 0.523 | 0.309 | 1.149 | 1.227 | 0.354 | 0.9382636786928698 | 0.9726257669945954 |
| C05_SP_AST_PTS_YES | same_player | ast+pts | yes | 17,945 | 0.483 | 0.485 | 0.253 | 1.081 | 1.023 | 0.036 | 0.9725315766914643 | 1.0106735995987428 |
| C06_SP_AST_PTS_NO | same_player | ast+pts | no | 17,945 | 0.517 | 0.515 | 0.285 | 1.072 | 1.131 | 0.207 | 0.9907528265641566 | 1.0124003610930117 |
| C07_SP_AST_REB_YES | same_player | ast+reb | yes | 17,888 | 0.484 | 0.477 | 0.258 | 1.117 | 1.048 | 0.079 | 1.0112082596516676 | 1.0028666070211125 |
| C08_SP_AST_REB_NO | same_player | ast+reb | no | 17,888 | 0.516 | 0.523 | 0.297 | 1.100 | 1.168 | 0.269 | 0.9616398641383762 | 0.9971661926125379 |
| C09_OPP_PTS_PTS_YES | opposing | pts+pts | yes | 71,871 | 0.487 | 0.483 | 0.237 | 1.006 | 0.948 | -0.083 | 0.9785006844498043 | 1.0313912676860717 |
| C10_OPP_PTS_PTS_NO | opposing | pts+pts | no | 71,871 | 0.513 | 0.517 | 0.267 | 1.006 | 1.066 | 0.103 | 0.990646008312795 | 0.9943595576454343 |
| C11_TEAM_PTS_PTS_YES | teammates | pts+pts | yes | 63,730 | 0.487 | 0.484 | 0.226 | 0.959 | 0.904 | -0.151 | 0.990133813234407 | 1.017296104129617 |
| C12_TEAM_PTS_PTS_NO | teammates | pts+pts | no | 63,730 | 0.513 | 0.516 | 0.255 | 0.963 | 1.019 | 0.029 | 0.9938011845886784 | 0.9772975677223477 |

- Historical full pairwise table is in the JSON (`historical_pair_table`).

## 4. F3 formal pre-registered cells (n<=12, real Kalshi asks, exact taker fee)
| cell | n | dates | games | mean prod ask | hit A | hit B | joint | lift realized | ROI h=1 | ROI h=.90 | ROI h=.862 | ROI h=.834 | break-even h | date t | date p | BH q | CI gid lo | CI date lo | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C01_SP_PTS_TPM_YES | 851 | 17 | 109 | 0.192 | 0.451 | 0.414 | 0.282 | 1.511 | +54.13% | +38.89% | +33.08% | +28.82% | 0.644399597271119 | 3.21 | 0.00274 | 0.0328 | +32.36% | +36.79% | 0.04307886243691328 |
| C02_SP_PTS_TPM_NO | 818 | 17 | 109 | 0.278 | 0.499 | 0.532 | 0.359 | 1.355 | +43.98% | +29.78% | +24.40% | +20.43% | 0.6892616700636045 | 2.62 | 0.00921 | 0.0552 | +25.30% | +27.92% | 0.035836400418721825 |
| C03_SP_PTS_REB_YES | 902 | 17 | 109 | 0.195 | 0.430 | 0.416 | 0.213 | 1.190 | +10.37% | -0.53% | -4.69% | -7.75% | 0.9048513344723623 | 1.37 | 0.0947 | 0.379 | -7.01% | -10.94% | 0.0017062826872955572 |
| C04_SP_PTS_REB_NO | 879 | 17 | 109 | 0.279 | 0.528 | 0.540 | 0.321 | 1.125 | +12.09% | +1.06% | -3.14% | -6.22% | 0.8903568110291011 | 1.16 | 0.132 | 0.396 | -1.55% | -1.30% | 0.009491186138669838 |
| C05_SP_AST_PTS_YES | 616 | 17 | 109 | 0.189 | 0.432 | 0.412 | 0.200 | 1.121 | -5.63% | -14.95% | -18.51% | -21.12% | 1.060333717792701 | -0.87 | 0.802 | 0.996 | -23.61% | -26.31% | -0.0017814003578247029 |
| C06_SP_AST_PTS_NO | 586 | 17 | 109 | 0.284 | 0.522 | 0.532 | 0.309 | 1.111 | +3.46% | -6.71% | -10.56% | -13.43% | 0.9659086902358329 | 0.41 | 0.345 | 0.591 | -13.73% | -15.46% | 0.00403354160336622 |
| C07_SP_AST_REB_YES | 574 | 17 | 109 | 0.183 | 0.416 | 0.397 | 0.169 | 1.022 | -16.14% | -24.45% | -27.61% | -29.94% | 1.1947634249867416 | -3.09 | 0.996 | 0.996 | -35.51% | -28.23% | -0.001597611513863395 |
| C08_SP_AST_REB_NO | 537 | 17 | 109 | 0.280 | 0.523 | 0.553 | 0.296 | 1.023 | +4.00% | -6.22% | -10.10% | -12.96% | 0.9609866791719712 | 0.45 | 0.331 | 0.591 | -14.49% | -10.45% | 0.00036509544752272305 |
| C09_OPP_PTS_PTS_YES | 3121 | 17 | 109 | 0.203 | 0.466 | 0.416 | 0.186 | 0.963 | -15.50% | -23.85% | -27.02% | -29.36% | 1.1853937536612034 | -1.90 | 0.962 | 0.996 | -26.58% | -26.05% | 0.0020230761297346245 |
| C10_OPP_PTS_PTS_NO | 3042 | 17 | 109 | 0.267 | 0.492 | 0.539 | 0.256 | 0.963 | -9.93% | -18.81% | -22.17% | -24.67% | 1.1119610120201775 | 0.43 | 0.338 | 0.591 | -21.22% | -19.34% | -0.00011209120952959672 |
| C11_TEAM_PTS_PTS_YES | 2693 | 17 | 109 | 0.203 | 0.433 | 0.442 | 0.182 | 0.948 | -18.08% | -26.17% | -29.25% | -31.52% | 1.222994582769567 | -1.88 | 0.961 | 0.996 | -28.97% | -29.94% | 0.003699787928475584 |
| C12_TEAM_PTS_PTS_NO | 2619 | 17 | 109 | 0.268 | 0.514 | 0.512 | 0.255 | 0.969 | -14.86% | -23.25% | -26.44% | -28.78% | 1.1776295386542748 | -0.08 | 0.532 | 0.797 | -26.07% | -22.31% | 0.0012657649020724193 |

- Gate requires n>=50, dates>=15, ROI>0 at h=1 and h=0.834, date-cluster t>=3.0, BH q<=0.05, game+date cluster bootstrap 95% CI lower>0, Brier skill>0, and `blind_recompute.py` PROMOTE_OK. Only a raw-gate pass is shown in JSON as `raw_gate_pass`; final EDGE requires blind coverage and Maya/Blaine approval.

### Price-band sensitivity (descriptive, no BH)
| cell | band | n | dates | mean prod | joint | ROI h=1 | ROI h=.834 | date t | break-even h |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C01_SP_PTS_TPM_YES | all_0.05_0.99 | 1199 | 17 | 0.174 | 0.239 | +44.50% | +20.78% | 3.99 | 0.688495222906786 |
| C01_SP_PTS_TPM_YES | mid_0.30_0.70 | 155 | 17 | 0.178 | 0.277 | +45.86% | +22.00% | 1.27 | 0.6805812164293259 |
| C02_SP_PTS_TPM_NO | all_0.05_0.99 | 1201 | 17 | 0.303 | 0.367 | +41.80% | +18.69% | 4.11 | 0.7092422790279465 |
| C02_SP_PTS_TPM_NO | mid_0.30_0.70 | 151 | 17 | 0.300 | 0.331 | +13.03% | -5.46% | 0.38 | 0.8829626880936723 |
| C03_SP_PTS_REB_YES | all_0.05_0.99 | 1377 | 17 | 0.187 | 0.195 | +5.10% | -12.14% | 1.25 | 0.9509681092066129 |
| C03_SP_PTS_REB_YES | mid_0.30_0.70 | 144 | 16 | 0.184 | 0.194 | +6.25% | -11.13% | 0.52 | 0.9403906016826522 |
| C04_SP_PTS_REB_NO | all_0.05_0.99 | 1377 | 17 | 0.294 | 0.319 | +13.15% | -5.35% | 1.46 | 0.8822040521273877 |
| C04_SP_PTS_REB_NO | mid_0.30_0.70 | 138 | 16 | 0.296 | 0.362 | +16.45% | -2.56% | 2.30 | 0.8562329801938642 |
| C05_SP_AST_PTS_YES | all_0.05_0.99 | 1205 | 17 | 0.152 | 0.150 | -14.98% | -28.96% | -2.38 | 1.1777656773058605 |
| C05_SP_AST_PTS_YES | mid_0.30_0.70 | 134 | 16 | 0.185 | 0.187 | -14.85% | -28.74% | -1.55 | 1.176204009855532 |
| C06_SP_AST_PTS_NO | all_0.05_0.99 | 1205 | 17 | 0.343 | 0.345 | -1.19% | -17.60% | -0.77 | 1.0122590956305906 |
| C06_SP_AST_PTS_NO | mid_0.30_0.70 | 120 | 16 | 0.303 | 0.358 | +9.72% | -8.14% | 1.16 | 0.9093012825549605 |
| C07_SP_AST_REB_YES | all_0.05_0.99 | 1198 | 17 | 0.155 | 0.150 | -5.79% | -21.29% | -0.41 | 1.0620361748895084 |
| C07_SP_AST_REB_YES | mid_0.30_0.70 | 109 | 16 | 0.193 | 0.183 | -17.13% | -30.71% | -2.03 | 1.2090108604460112 |
| C08_SP_AST_REB_NO | all_0.05_0.99 | 1198 | 17 | 0.337 | 0.346 | -0.23% | -16.87% | -0.66 | 1.0022720279592228 |
| C08_SP_AST_REB_NO | mid_0.30_0.70 | 97 | 16 | 0.279 | 0.289 | -7.39% | -22.47% | 0.15 | 1.0808624764113002 |
| C09_OPP_PTS_PTS_YES | all_0.05_0.99 | 4747 | 17 | 0.180 | 0.158 | -26.85% | -38.86% | -4.55 | 1.3708822114639425 |
| C09_OPP_PTS_PTS_YES | mid_0.30_0.70 | 510 | 16 | 0.171 | 0.171 | -6.49% | -21.79% | 0.12 | 1.070140192163717 |
| C10_OPP_PTS_PTS_NO | all_0.05_0.99 | 4750 | 17 | 0.302 | 0.298 | -7.71% | -22.76% | -0.68 | 1.0850734756780382 |
| C10_OPP_PTS_PTS_NO | mid_0.30_0.70 | 465 | 16 | 0.293 | 0.256 | -17.11% | -30.67% | -1.70 | 1.2096340729462234 |
| C11_TEAM_PTS_PTS_YES | all_0.05_0.99 | 4137 | 17 | 0.182 | 0.162 | -27.27% | -39.21% | -5.73 | 1.3788681115879369 |
| C11_TEAM_PTS_PTS_YES | mid_0.30_0.70 | 475 | 16 | 0.174 | 0.160 | -12.87% | -27.15% | -0.45 | 1.1493585685630356 |
| C12_TEAM_PTS_PTS_NO | all_0.05_0.99 | 4136 | 17 | 0.302 | 0.301 | -6.49% | -21.77% | -0.84 | 1.0707842688564455 |
| C12_TEAM_PTS_PTS_NO | mid_0.30_0.70 | 444 | 17 | 0.304 | 0.306 | -5.41% | -20.88% | 0.67 | 1.0584103718442497 |

## 5. RFQ haircut audit and sensitivity
- `data/real_kalshi_combos.jsonl` embedded-leg fills: n=300; K range 2..150; retention quantiles {'0.05': 0.11574336242901044, '0.25': 0.46535471214031743, '0.5': 0.6702771067897542, '0.75': 0.9071953045230612, '0.95': 1.0748891715141586}.
- `data/real_bets/*.json` receipt fills: n=293; K range 2..150; retention quantiles {'0.05': 0.1188985297571112, '0.25': 0.46742425932046083, '0.5': 0.672913188261847, '0.75': 0.9038139778425007, '0.95': 1.0852918396608073}.
- Same-game K<=6 receipts: {'n': 6, 'median_h': 1.003357701409553, 'mean_h': 1.0952732593807772}; K<=6 embedded combos: {'n': 6, 'median_h': 1.003357701409553, 'mean_h': 1.0952732593807772}.
- Stress grid h in [1.0, 0.95, 0.9, 0.862, 0.834, 0.7, 0.62]; primary conservative stress h=0.834 (W4-D27 2-19-leg median retention). Break-even h is in the cell table. No K=2 same-game RFQ fill exists in the receipt ledger, so a small-K same-game haircut is not directly identified; the audit is read-only and never used as an ROI panel.

## 6. Blind recompute gate
- Primary cell `C01_SP_PTS_TPM_YES`: blind_recompute result **PROMOTE_OK**, returncode 0, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.04307886243691328.
- Split check: {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-25)', 'train rows precede predictions: train_max 2026-04-12 00:00:00+00:00 < test_min 2026-12-03 00:00:00+00:00']}.

## 7. Maker diagnostic (CoS-064 guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows=9989, maker rows=9989, arm=bid1c passive bid+1c capped at ask-1c): fill_rate=0.2510761838021824, y_fill=0.5103668261562998, roi_fill_ceil=-0.017817406117155973, adverse_vs_all=0.004710604312271327; CI gid={'n_clusters': 435, 'fill_rate': [0.23675026843661204, 0.26407429509450403], 'y_fill': [0.4883265831544803, 0.531368464083574], 'y_all': [0.504232024306707, 0.5073994308944902], 'adverse_vs_all': [-0.01776242070224359, 0.02650311806889704], 'adverse_vs_unfilled': [-0.02360228728247375, 0.03530700827141018], 'realized_minus_ask': [-0.008753761138413068, -0.008099096417609076], 'tail_bust_rate': [0.49260056910550976, 0.49576797569329306], 'roi_fill_ceil': [-0.05056741976158522, 0.014395602928605134], 'roi_uncond_ceil': [-0.011914833674096304, -0.01123063064384592], 'p_roi_fill_pos': 0.8501498501498501, 'p_rma_two': 0.001998001998001998}.
- Diagnostic only, single-leg shadow panel; no same-game pair tickets in shadow_sim; no maker-priced ROI/EDGE claim.

## 8. 1000x ladder mean-field projection (descriptive)
| 2-leg bundles | legs | approx multiple | mean cost/$1 | flat fee/$1 | ROI empirical units h=1 | ROI empirical units h=.834 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 5.20x | 0.19248 | 0.060 | +38.23% | +15.28% |
| 2 | 4 | 26.99x | 0.03705 | 0.070 | +100.64% | +67.33% |
| 3 | 6 | 140.23x | 0.00713 | 0.070 | +193.97% | +145.17% |
| 4 | 8 | 728.56x | 0.00137 | 0.070 | +330.73% | +259.23% |
| 5 | 10 | 3785.12x | 0.00026 | 0.070 | +531.11% | +426.34% |
- Mean-field projection from the primary cell averages; bundles assumed independent across player-games. Not a ticket-level backtest, n_tickets < 50 per slate, no EDGE claim.

## 9. Verdict & gate
- **Verdict: CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval).** EDGE=True; final winners=['C01_SP_PTS_TPM_YES']; raw-gate winners=['C01_SP_PTS_TPM_YES'].
- No promotion without Maya's 6-gate audit and real Blaine's explicit approval. Dec 27+ and Dec 28-Feb 25 holdout remain sealed. Raw prediction dumps deleted after evaluator/blind per disk hygiene.

## 10. Files
- `research/freebuff_runs/clone_positive-correlation-stack-ease.py`
- `research/freebuff_runs/clone_positive-correlation-stack-ease.json`
- `research/freebuff_runs/clone_positive-correlation-stack-ease.md`
