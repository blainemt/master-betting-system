# FBQ-372: Clean-Room Custom Objective Shootout (Focal vs Asymmetric Tail-Miss vs Differentiable Kelly EV) on Stabilized ResNet/MLP and Monotonic GBDT Under Real-Ask Stress

**Verdict:** NO EDGE
**Study:** FBQ-372 | **Seed:** 3722026 | **Bootstrap B:** 1000
**Excluded dates:** ['11-28', '11-29']
**Folds:** F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (Dec-2026 zero-refit real Kalshi asks; NBA/NHL only)
**Models:** mono_lgbm, mono_catboost, resnet_mlp
**Objectives:** o1_bce, o2_focal, o3_asym_tail, o4_kelly_logwealth
**Calibrators:** temperature, beta, venn_abers
**Bands:** all, fair>=0.65 | **Stresses:** 0c, real_gap_3.4c | **Fees:** taker, maker_stress

## Gate Definitions and Verdicts
- **EDGE gate** = `False`: EDGE cell = group in {NBA,NHL,POOLED} x model x objective x calibration x band (taker fee only), requiring F1 and F2 post-fee ROI > 0 with selected_n>=50, date- and gid-cluster 95% bootstrap CI lower > 0, and BH q<=0.05 under both stress=0c and stress=real_gap_3.4c; and zero-refit F3 Dec-2026 real-ask (stress=0c) post-fee ROI > 0 with selected_n>=50, both-cluster CI lower > 0, and BH q<=0.05. NFL historical F1+F2 cells are reported separately as historical-only because NFL has no F3 forward data and therefore cannot qualify for the full EDGE gate.
  - Cells passing historical F1+F2 both-stress condition: 9
    - Historical-only groups: NFL (no F3 forward data; cannot qualify for full EDGE gate)
  - Cells passing full EDGE gate including F3 real-ask survival: 0
- **DEPLOYABLE_FIX gate** = `False`: DEPLOYABLE_FIX cell = group in NBA/NHL/POOLED, non-canonical (model,objective) != (mono_lgbm,o1_bce), same-calibrator reference mono_lgbm/o1_bce; requires (a) paired score delta vs canonical O1 BCE < 0 with both-cluster CI upper < 0 and BH q<=0.05 for Brier or log-loss in each of F1, F2, and F3; and (b) the full EDGE ROI condition for all-band taker fee (F1/F2 both stresses plus F3 real-ask 0c).
  - Full DEPLOYABLE_FIX cells: 0 (score-only cells: 2, F3 real-ask ROI-positive cells: 0)
    - score-only: NBA/mono_lgbm/o2_focal/beta metric_pass={'brier': True, 'log_loss': False}
    - score-only: POOLED/mono_lgbm/o2_focal/beta metric_pass={'brier': True, 'log_loss': False}
- **Final verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## O3/O4/ResNet vs O1 BCE under F3 Dec-2026 Real-Ask Stress
- Paired F3 score contrasts vs canonical O1 BCE (same calibrator; `vs_o1_canon`, lower is better): 198 contrasts; 53 delta<0; 21 both-cluster CI95 upper<0; 12 both-cluster BH q<=0.05.

| model | objective | N contrasts | delta<0 | CI both<0 | q both<=.05 | best F3 Brier delta (group/cal, q_date) | best F3 log-loss delta (group/cal, q_date) |
|---|---|---:|---:|---:|---:|---|---|
| mono_catboost | o1_bce | 18 | 2 | 2 | 2 | -0.003207 (NHL/beta, q=0.01322) | -0.008569 (NHL/beta, q=0.01322) |
| mono_catboost | o2_focal | 18 | 0 | 0 | 0 | 0.001983 (NBA/venn_abers, q=1) | 0.007009 (NBA/venn_abers, q=1) |
| mono_catboost | o3_asym_tail | 18 | 0 | 0 | 0 | 0.002251 (NBA/beta, q=1) | 0.005842 (NBA/beta, q=1) |
| mono_catboost | o4_kelly_logwealth | 18 | 5 | 1 | 0 | -0.001121 (NHL/beta, q=0.02923) | -0.003216 (NHL/beta, q=0.01322) |
| mono_lgbm | o2_focal | 18 | 8 | 6 | 4 | -0.013273 (NHL/beta, q=0.01322) | -0.041592 (NHL/beta, q=0.01322) |
| mono_lgbm | o3_asym_tail | 18 | 2 | 0 | 0 | -0.000067 (POOLED/beta, q=1) | -0.000143 (POOLED/beta, q=1) |
| mono_lgbm | o4_kelly_logwealth | 18 | 6 | 0 | 0 | -0.000919 (NHL/venn_abers, q=0.6646) | -0.003294 (NHL/venn_abers, q=0.4333) |
| resnet_mlp | o1_bce | 18 | 14 | 6 | 4 | -0.004129 (NHL/beta, q=0.01322) | -0.011218 (NHL/beta, q=0.01322) |
| resnet_mlp | o2_focal | 18 | 4 | 2 | 0 | -0.011672 (NHL/beta, q=0.03781) | -0.038183 (NHL/beta, q=0.03781) |
| resnet_mlp | o3_asym_tail | 18 | 2 | 0 | 0 | -0.000064 (NHL/beta, q=1) | -0.000649 (NHL/beta, q=1) |
| resnet_mlp | o4_kelly_logwealth | 18 | 10 | 4 | 2 | -0.002573 (NHL/beta, q=0.01322) | -0.006908 (NHL/beta, q=0.01322) |

**Significant F3 paired score improvements vs canonical O1 BCE (both clusters, BH q<=0.05):**
- NHL/mono_lgbm/o2_focal/beta log_loss delta=-0.041592 CI(date)=[-0.050711, -0.021922] CI(gid)=[-0.067552, -0.017918] q(date)=0.01322 q(gid)=0.01322
- NHL/mono_lgbm/o2_focal/beta brier delta=-0.013273 CI(date)=[-0.016308, -0.006903] CI(gid)=[-0.021529, -0.006012] q(date)=0.01322 q(gid)=0.01322
- NHL/resnet_mlp/o1_bce/beta log_loss delta=-0.011218 CI(date)=[-0.01329, -0.007093] CI(gid)=[-0.015724, -0.007209] q(date)=0.01322 q(gid)=0.01322
- NHL/mono_catboost/o1_bce/beta log_loss delta=-0.008569 CI(date)=[-0.011702, -0.004557] CI(gid)=[-0.013935, -0.003546] q(date)=0.01322 q(gid)=0.01322
- NHL/resnet_mlp/o4_kelly_logwealth/beta log_loss delta=-0.006908 CI(date)=[-0.009504, -0.002765] CI(gid)=[-0.011617, -0.002677] q(date)=0.01322 q(gid)=0.01322
- NHL/resnet_mlp/o1_bce/beta brier delta=-0.004129 CI(date)=[-0.004947, -0.002584] CI(gid)=[-0.005862, -0.002584] q(date)=0.01322 q(gid)=0.01322
- NHL/mono_catboost/o1_bce/beta brier delta=-0.003207 CI(date)=[-0.004463, -0.001664] CI(gid)=[-0.005416, -0.00125] q(date)=0.01322 q(gid)=0.02045
- NHL/resnet_mlp/o4_kelly_logwealth/beta brier delta=-0.002573 CI(date)=[-0.00365, -0.000986] CI(gid)=[-0.004479, -0.000883] q(date)=0.01322 q(gid)=0.02045
- POOLED/mono_lgbm/o2_focal/beta brier delta=-0.001018 CI(date)=[-0.00145, -0.000667] CI(gid)=[-0.001418, -0.000666] q(date)=0.01322 q(gid)=0.01322
- NBA/mono_lgbm/o2_focal/beta brier delta=-0.000823 CI(date)=[-0.001134, -0.000437] CI(gid)=[-0.001229, -0.000456] q(date)=0.01322 q(gid)=0.01322

### F3 Dec-2026 Real-Ask ROI Top Cells (taker, band=all, stress=0c, n>=50)
| group | model | objective | calibration | selected_n / band_n | ROI | CI95(date) | CI95(gid) | q(date) | Sharpe |
|---|---|---|---|---:|---:|---|---|---:|---:|
| POOLED | mono_lgbm | o2_focal | venn_abers | 176 / 7671 | +2.80% | [-1.94%, +6.62%] | [-1.78%, +7.50%] | 0.5483 | 0.083 |
| NBA | resnet_mlp | o1_bce | venn_abers | 165 / 7230 | +2.73% | [-2.62%, +6.89%] | [-3.77%, +8.56%] | 0.6702 | 0.064 |
| POOLED | mono_catboost | o3_asym_tail | venn_abers | 470 / 7671 | +2.57% | [-1.74%, +6.00%] | [-2.71%, +7.29%] | 0.5556 | 0.052 |
| POOLED | mono_catboost | o4_kelly_logwealth | venn_abers | 60 / 7671 | +1.93% | [-23.53%, +18.55%] | [-12.73%, +17.16%] | 1 | 0.068 |
| NBA | resnet_mlp | o1_bce | temperature | 288 / 7230 | +1.62% | [-2.74%, +5.57%] | [-3.29%, +5.97%] | 0.9052 | 0.043 |
| POOLED | mono_catboost | o3_asym_tail | beta | 754 / 7671 | +1.28% | [-1.23%, +3.75%] | [-2.15%, +4.70%] | 0.7703 | 0.025 |
| NBA | mono_lgbm | o2_focal | venn_abers | 195 / 7230 | +0.99% | [-4.08%, +8.38%] | [-6.07%, +7.28%] | 1 | 0.023 |
| NBA | mono_lgbm | o2_focal | temperature | 873 / 7230 | +0.69% | [-2.42%, +3.32%] | [-2.37%, +3.66%] | 1 | 0.017 |
| POOLED | resnet_mlp | o4_kelly_logwealth | temperature | 405 / 7671 | -0.27% | [-3.84%, +2.82%] | [-4.71%, +3.76%] | 1 | -0.007 |
| NBA | resnet_mlp | o3_asym_tail | beta | 751 / 7230 | -0.46% | [-2.32%, +1.94%] | [-4.03%, +3.01%] | 1 | -0.003 |
| NBA | mono_lgbm | o3_asym_tail | beta | 1113 / 7230 | -0.58% | [-2.55%, +2.61%] | [-2.94%, +2.00%] | 1 | -0.006 |
| NHL | resnet_mlp | o1_bce | venn_abers | 233 / 441 | -0.76% | [-7.17%, +2.80%] | [-7.89%, +6.76%] | 1 | -0.020 |

**Canonical O1 BCE F3 real-ask reference (mono_lgbm/o1_bce, taker, band=all, stress=0c):**
- NBA/temperature: ROI=n/a n=0 CI(date)=n/a CI(gid)=n/a q(date)=n/a Sharpe=n/a
- NBA/beta: ROI=-3.91% n=3237 CI(date)=[-5.29%, -2.23%] CI(gid)=[-5.73%, -2.05%] q(date)=1 Sharpe=-0.067
- NBA/venn_abers: ROI=-16.67% n=2 CI(date)=[-100.00%, +66.67%] CI(gid)=[-100.00%, +66.67%] q(date)=1 Sharpe=-0.200
- NHL/temperature: ROI=n/a n=0 CI(date)=n/a CI(gid)=n/a q(date)=n/a Sharpe=n/a
- NHL/beta: ROI=n/a n=0 CI(date)=n/a CI(gid)=n/a q(date)=n/a Sharpe=n/a
- NHL/venn_abers: ROI=-2.08% n=214 CI(date)=[-10.47%, +2.10%] CI(gid)=[-9.79%, +5.87%] q(date)=1 Sharpe=-0.055
- POOLED/temperature: ROI=n/a n=0 CI(date)=n/a CI(gid)=n/a q(date)=n/a Sharpe=n/a
- POOLED/beta: ROI=-3.99% n=3189 CI(date)=[-5.05%, -2.67%] CI(gid)=[-5.86%, -2.18%] q(date)=1 Sharpe=-0.067
- POOLED/venn_abers: ROI=+143.90% n=2 CI(date)=[+143.90%, +143.90%] CI(gid)=[+143.90%, +143.90%] q(date)=0.01392 Sharpe=n/a

## Historical F1/F2 OOS Summary (taker, band=all, stress=0c and +3.4c)
### Canonical O1 BCE reference (mono_lgbm/o1_bce/temperature)
| group | fold | stress | selected_n / band_n | ROI | CI95(date) | CI95(gid) | q(date) | Sharpe |
|---|---|---|---:|---:|---|---|---:|---:|
| NBA | F1 | 0c | 15514 / 267498 | +3.21% | [+2.01%, +4.33%] | [+1.96%, +4.60%] | 0.01322 | 0.040 |
| NBA | F1 | real_gap_3.4c | 1097 / 267498 | -7.50% | [-12.54%, -2.58%] | [-12.55%, -2.46%] | 1 | -0.091 |
| NBA | F2 | 0c | 6488 / 255624 | +3.75% | [+1.77%, +5.64%] | [+1.38%, +5.86%] | 0.01322 | 0.063 |
| NBA | F2 | real_gap_3.4c | 137 / 255624 | -2.37% | [-10.89%, +8.81%] | [-10.60%, +11.19%] | 1 | -0.030 |
| NHL | F1 | 0c | 7 / 6016 | -50.61% | [-100.00%, +58.81%] | [-100.00%, +49.57%] | 1 | -0.707 |
| NHL | F1 | real_gap_3.4c | 0 / 6016 | n/a | n/a | n/a | n/a | n/a |
| NHL | F2 | 0c | 24 / 6124 | -16.72% | [-64.01%, +31.14%] | [-62.26%, +31.47%] | 1 | -0.134 |
| NHL | F2 | real_gap_3.4c | 5 / 6124 | -3.94% | [-100.00%, +140.71%] | [-100.00%, +140.71%] | 1 | -0.032 |
| NFL | F1 | 0c | 1694 / 27136 | -7.46% | [-14.29%, -1.44%] | [-15.07%, -0.07%] | 1 | -0.053 |
| NFL | F1 | real_gap_3.4c | 1184 / 27136 | -6.80% | [-14.73%, +0.01%] | [-15.40%, +1.76%] | 1 | -0.048 |
| NFL | F2 | 0c | 1417 / 29168 | +16.16% | [+9.94%, +22.45%] | [+9.56%, +22.25%] | 0.01322 | 0.197 |
| NFL | F2 | real_gap_3.4c | 1508 / 29168 | +11.99% | [+6.82%, +17.14%] | [+5.83%, +17.62%] | 0.01322 | 0.147 |
| POOLED | F1 | 0c | 4805 / 300650 | -0.88% | [-4.09%, +2.12%] | [-4.30%, +2.16%] | 1 | -0.016 |
| POOLED | F1 | real_gap_3.4c | 7 / 300650 | +23.64% | [-100.00%, +73.90%] | [-68.89%, +73.90%] | 1 | 0.275 |
| POOLED | F2 | 0c | 1782 / 290916 | +6.43% | [+3.50%, +9.12%] | [+3.48%, +9.12%] | 0.01322 | 0.114 |
| POOLED | F2 | real_gap_3.4c | 0 / 290916 | n/a | n/a | n/a | n/a | n/a |

- Paired score contrasts vs canonical O1 BCE in F1: total=264, delta<0=53, both-cluster CI95>0 improvement & BH q<=0.05=17
- Paired score contrasts vs canonical O1 BCE in F2: total=264, delta<0=81, both-cluster CI95>0 improvement & BH q<=0.05=45
- Paired score contrasts vs canonical O1 BCE in F3: total=198, delta<0=53, both-cluster CI95>0 improvement & BH q<=0.05=12

## Objective Unit Assertions and Model/Fold Validity
- Objective gradient probes (numpy): all finite=True, all pairwise non-identical=True, min/max pairwise max|g_a-g_b|=0.239661/5.044272
- Objective gradient probes (torch autograd): min/max pairwise max|grad_a-grad_b|=0.000599/0.012611; max analytic-vs-autograd abs diff=0.000000
- Prediction divergence on raw OOS test (max pairwise |p_a-p_b| across objectives per model/fold): min=0.177740, max=0.999924, all >1e-3=True
- Validation losses: n=132, all finite=True, min/max=0.047057/6.627509

| group | fold | n_train | n_fit/val/cal | n_test | train_max_date | test_min_date | gid_overlap | date_overlap |
|---|---|---:|---:|---:|---|---|---:|---:|
| NBA | F1 | 247703 | 20000/6000/12000 | 267498 | 2024-04-14 | 2024-10-22 | 0 | 0 |
| NHL | F1 | 7962 | 5616/1252/1094 | 6016 | 2024-04-18 | 2024-10-04 | 0 | 0 |
| NFL | F1 | 25258 | 20000/3094/1816 | 27136 | 2024-01-07 | 2024-09-05 | 0 | 0 |
| POOLED | F1 | 280923 | 20000/6000/12000 | 300650 | 2024-04-18 | 2024-09-05 | 0 | 0 |
| NBA | F2 | 515201 | 20000/6000/12000 | 255624 | 2025-04-13 | 2025-10-21 | 0 | 0 |
| NHL | F2 | 13978 | 10122/1910/1946 | 6124 | 2025-04-17 | 2025-10-07 | 0 | 0 |
| NFL | F2 | 52394 | 20000/6000/7252 | 29168 | 2025-01-05 | 2025-09-04 | 0 | 0 |
| POOLED | F2 | 581573 | 20000/6000/12000 | 290916 | 2025-04-17 | 2025-09-04 | 0 | 0 |
| NBA | F3 | 770825 | 20000/6000/12000 | 7230 | 2026-04-12 | 2026-12-01 | 0 | 0 |
| NHL | F3 | 20102 | 14256/2874/2972 | 441 | 2026-04-16 | 2026-12-01 | 0 | 0 |
| POOLED | F3 | 790927 | 20000/6000/12000 | 7671 | 2026-04-16 | 2026-12-01 | 0 | 0 |

## Data and Design
- Historical extracted rows=872489 (full features=65, common/base=11, valid f_ features=54)
- Historical date range=2023-09-07..2026-04-16; sports={'NBA': 770825, 'NFL': 81562, 'NHL': 20102}
- Forward F3 filtered rows=7671, sports={'NBA': 7230, 'NHL': 441}, dates=2026-12-01..2026-12-16 (13 unique), gids=114, mean|ask-fair|=0.00000000
- Training caps fit/val/cal={'fit': 20000, 'val': 6000, 'cal': 12000}; strictly chronological 70/15/15 date split inside each train fold; calibration fit only on calibration split.
- Objectives: O1 standard BCE on market-logit residual; O2 focal gamma=2.0; O3 asymmetric tail-miss with FP weight 1x at p<=0.55 rising linearly to 2.5x at p>=0.65; O4 differentiable half-Kelly log-wealth at ask_stress=clip(fair+0.034,0.01,0.99) with smooth fee 0.07*ask*(1-ask) plus 0.1 BCE anchor.
- Families: monotonic LightGBM residual (init_score=logit(fair), L2 in {10,100}, early stopping); monotonic CatBoost regressor with target-encoded (y*10+fair) custom loss and baseline=logit(fair), fixed 180 iters depth 4; stabilized residual-over-market-logit ResNet/MLP (LayerNorm, SiLU, dropout, median-impute/standardize/clip +/-8, AdamW cosine, grad clip 1.0, early stopping).
- Calibrators: Temperature (single slope on logit p), Beta (a*log p + b*log(1-p)+c), Venn-Abers (inductive PAVA blocks, rounded 3dp), fit strictly on OOF calibration split.
- ROI rule: select if calibrated p > cost where cost=ask_eval+fee(ask_eval); ROI=sum(y-cost)/sum(cost); Sharpe=mean((y-cost)/cost)/std((y-cost)/cost) unannualized; exact taker ceil(0.07*p*(1-p)*100)/100 and maker-stress ceil(0.0175*p*(1-p)*100)/100.
- Bootstrap: B=1000 multinomial cluster bootstrap by date and gid separately; paired candidate/reference differences use the same replicate weights; 95% percentile CI and one-sided bootstrap p-values; full-family BH and Holm correction.

## Multiplicity
- Full-family tests (date+gid clusters separately, all ROI absolute/delta and score delta cells across F1/F2/F3): 21912 (valid p=18421)
- BH q<=0.05 count=1995, min BH q=0.01322; Holm p<=0.05 count=0, min Holm p=1, min raw p=0.000999

## F3 Dec-2026 Real-Ask Caveats and Interpretation
- F3 uses only the 11 common/base features because `fs_parlay_forward_legs.parquet` lacks the historical `f_*` feature columns; models and calibrators are fit on historical 2023-24..2025-26 and applied zero-refit to forward Dec-2026.
- In the filtered forward rows ask equals fair (mean |ask-fair|=0.00000000); thus F3 stress=0c uses the provided real ask and stress=real_gap_3.4c is an additional stress.
- Historical asks are sportsbook-proxy implied prices rather than executable Kalshi combo asks; historical results are proxy OOS evidence only.
- CatBoost custom loss uses the target as a carrier (y*10+fair) because `calc_ders_range` chunks are not guaranteed row-aligned to an external fair array; CatBoost baseline warning is benign and predictions restore baseline manually.
- CatBoost custom-loss Newton fits showed model-objective numerical instability on some historical folds (worst validation loss 6.6275 for o2_focal on NBA/F1, finite but extreme raw margins); all predictions remain finite and calibrated, and this instability is treated as part of the comparison rather than hidden.
- O4 smooths the fee surface (no ceiling) inside the differentiable objective; evaluation uses exact ceil fees. No bets, trading APIs, secrets, live processes, or DB writes were used; no temporary raw prediction dumps were written.

## Artifacts
- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.py`
- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.json`
- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.md`
- `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary appended)
