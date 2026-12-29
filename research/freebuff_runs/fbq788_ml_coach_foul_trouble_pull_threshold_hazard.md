# FBQ-788: Coach-specific foul-trouble pull thresholds as a discrete-time hazard for starter minutes and points/rebounds/assists rungs

Generated: 2026-12-27T08:06:55.500031+00:00 | **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=1000 gid/ET-date clustered bootstrap

## 0. Strongest counterargument first

- **Instability / randomness:** Foul trouble is partly random within a game and coach/team thresholds are unstable across seasons: the 2025-26 vs 2026-27 team pull-threshold Spearman correlation is weak; any pregame coach-threshold signal may be too small or too noisy to beat the market after multiplicity.
| threshold | n_teams | Spearman 25-26 vs 26-27 | Spearman split-half 25-26 | league pull120 25-26 | league pull120 26-27 |
|---|---|---|---|---|---|
| A_2F_1H_2f_first_half | 30 | 0.091 | 0.102 | 0.292 | 0.332 |
| B_34F_Q3_34f_q3 | 30 | 0.107 | 0.216 | 0.266 | 0.294 |
- **Counterargument outcome:** coach/team threshold persistence is low (Spearman ~0.09-0.11 across seasons, ~0.10-0.22 split-half). This was tested before trusting any coach-specific feature; thresholds are treated as a team-season proxy, not a stable coach trait.

**Pooled OOS power by cell (M_COACH_BOX):**

| cell | n_rows | n_games | n_dates | mean_dBrier(market) | MDE80_Brier | underpowered(MDE>0.01) |
|---|---|---|---|---|---|---|
| ALL | 95247 | 972 | 337 | 0.00038 | 0.00016 | False |
| BAND_35_70 | 75862 | 972 | 337 | 0.00025 | 0.00011 | False |
| STAR | 55523 | 966 | 336 | 0.00008 | 0.00005 | False |
| HIGH_PF | 20135 | 940 | 335 | 0.00012 | 0.00009 | False |
| STAR_HIGH_PF | 9324 | 745 | 326 | 0.00001 | 0.00013 | False |
| PTS | 32955 | 972 | 337 | 0.00034 | 0.00028 | False |
| REB | 33073 | 970 | 336 | 0.00057 | 0.00029 | False |
| AST | 29219 | 970 | 336 | 0.00020 | 0.00024 | False |

## 1. Data, fixed split, audits & guardrails

- **PBP coverage:** parsed games=1573 (2025-26=1231, 2026-27=342); plays=767,807, personal-foul events=62,686 matched=0.9995, substitutions=100,044 matched=0.9992; trigger rows=13,534 (2025-26=10318, 2026-27=3216).
- **Structural PBP gap:** local PBP exists only for 2025-26 and 2026-27. F1 (train 2023-24) and F2 (train 2023-24+2024-25) have no prior PBP, so the PBP hazard arm is INCONCLUSIVE on F1/F2; those folds use a coarse box pf/min proxy (documented below). F3 uses a frozen 2025-26 PBP hazard fit.
- **Coach identity:** local PBP/box JSON contains no head-coach names; coach identity = team/franchise regime proxy. Cross-season threshold persistence is reported and is low.
- **Historical real-vig legs:** consensus_main NBA rows raw=147,886; Nov28-29 excluded=1,594; DNP excluded=0; join pid match=1.0000; used rows=112,146; seasons={'2023-24': 37728, '2024-25': 38290, '2025-26': 36128}; translated_main_fair rows used=0.
- **F3 coverage audit:** gate=True (legs=58,849, ET dates=20, 2026-12-03 00:00:00..2026-12-25 00:00:00); NBA pts/reb/ast panel rows=20,829, tickers=10,421, ET dates=17, games=109, pid_match=0.9987; spread<=0.05, exact ceil fees, DNP excluded, ET joins.
- **Crew feature audit:** {'available': True, 'games_with_officials': 3696, 'hist_match': 0.06937385194300287}
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen prior-season fit -> Dec-2026 real Kalshi. Zero gid overlap; Nov 28-29 excluded; all features strictly prior to decision time.

## 2. PBP discrete-time foul-trouble hazard & pull thresholds

- Trigger definition: player's 2nd personal foul in the first half (A_2F_1H) or 3rd/4th personal foul in Q3 (B_34F_Q3); label = substituted out within 120 s of the foul. Personal fouls exclude technical fouls and duplicate turnover plays.
| season | bucket | n_triggers | pull_rate_120s |
|---|---|---|---|
| 2025-26 | A_2F_1H | 5995 | 0.292 |
| 2025-26 | B_34F_Q3 | 4323 | 0.266 |
| 2026-27 | A_2F_1H | 1867 | 0.332 |
| 2026-27 | B_34F_Q3 | 1349 | 0.294 |
- **Discrete-time hazard walk-forward (2025-26 -> 2026-27):** trigger rows 10,318 -> 3,216; 30s bins up to 300s, 73,660 -> 21,954 bin rows.
**Trigger-level integrated P(pulled within 120s), OOS 2026-27:**

| model | n | obs | pred | AUC | Brier | log_loss | const_Brier |
|---|---|---|---|---|---|---|---|
| BASE (no coach) | 3216 | 0.3159 | 0.2727 | 0.5165 | 0.2186 | 0.6302 | 0.2161 |
| COACH hazard | 3216 | 0.3159 | 0.2717 | 0.5156 | 0.2189 | 0.6310 | 0.2161 |
- Bin-level OOS 2026-27 hazard: BASE AUC=0.5416 Brier=0.0800 LL=0.2972; COACH AUC=0.5415 Brier=0.0800 LL=0.2973.
- **Minutes-loss calibration (2025-26 triggers):** prior_min - actual_min = -1.43 min when pulled<=120s vs -2.40 min otherwise; used conditional loss = 1.29 min.
- **Minutes model on 2026-27 PBP starters (342 games, n=3338):**

| minutes model | n | MAE | RMSE | bias | Normal log score |
|---|---|---|---|---|---|
| BASE prior minutes | 3338 | 5.250 | 6.795 | -1.757 | 3.3075 |
| COACH box-proxy adjusted | 3338 | 5.252 | 6.795 | -1.767 | 3.3074 |
| COACH PBP hazard adjusted | 3338 | 5.297 | 6.840 | -1.944 | 3.3131 |
- Mean expected minutes loss: box proxy=0.010 min; PBP hazard=0.187 min.

## 3. Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main)

- Baseline B1 = real-vig consensus_main no-vig fair probability; model arms are residual logits offset by lgt(B1) (M_BASE/M_COACH_BOX/M_CREATIVE) or standalone NB2 stat PMFs (M_PMF_*). Cells: ALL, BAND_35_70, STAR, HIGH_PF, STAR_HIGH_PF, PTS, REB, AST.
| fold | arm | cell | metric | n | dBrier/dLL | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|
| F1 | M_BASE | ALL | brier | 38290 | 0.00013 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F1 | M_BASE | ALL | ll | 38290 | 0.00025 | [0.0002, 0.0004] | [0.0001, 0.0003] | 1.000 | False |
| F1 | M_BASE | BAND_35_70 | brier | 38163 | 0.00013 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F1 | M_BASE | BAND_35_70 | ll | 38163 | 0.00026 | [0.0001, 0.0004] | [0.0001, 0.0004] | 1.000 | False |
| F1 | M_BASE | STAR | brier | 22590 | 0.00006 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 1.000 | False |
| F1 | M_BASE | STAR | ll | 22590 | 0.00011 | [-0.0000, 0.0003] | [-0.0000, 0.0003] | 1.000 | False |
| F1 | M_BASE | HIGH_PF | brier | 8386 | 0.00013 | [-0.0000, 0.0003] | [0.0000, 0.0003] | 1.000 | False |
| F1 | M_BASE | HIGH_PF | ll | 8386 | 0.00026 | [-0.0000, 0.0005] | [0.0000, 0.0005] | 1.000 | False |
| F1 | M_COACH_BOX | ALL | brier | 38290 | 0.00018 | [0.0001, 0.0003] | [0.0001, 0.0003] | 1.000 | False |
| F1 | M_COACH_BOX | ALL | ll | 38290 | 0.00037 | [0.0002, 0.0005] | [0.0002, 0.0005] | 1.000 | False |
| F1 | M_COACH_BOX | BAND_35_70 | brier | 38163 | 0.00019 | [0.0001, 0.0003] | [0.0001, 0.0003] | 1.000 | False |
| F1 | M_COACH_BOX | BAND_35_70 | ll | 38163 | 0.00037 | [0.0002, 0.0005] | [0.0002, 0.0005] | 1.000 | False |
| F1 | M_COACH_BOX | STAR | brier | 22590 | 0.00009 | [-0.0000, 0.0002] | [-0.0000, 0.0002] | 1.000 | False |
| F1 | M_COACH_BOX | STAR | ll | 22590 | 0.00017 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 1.000 | False |
| F1 | M_COACH_BOX | HIGH_PF | brier | 8386 | 0.00019 | [0.0000, 0.0004] | [0.0000, 0.0004] | 1.000 | False |
| F1 | M_COACH_BOX | HIGH_PF | ll | 8386 | 0.00039 | [0.0000, 0.0008] | [0.0000, 0.0008] | 1.000 | False |
| F1 | M_PMF_BASE | ALL | brier | 38290 | 0.01936 | [0.0169, 0.0219] | [0.0166, 0.0223] | 1.000 | False |
| F1 | M_PMF_BASE | ALL | ll | 38290 | 0.05042 | [0.0439, 0.0570] | [0.0427, 0.0589] | 1.000 | False |
| F1 | M_PMF_BASE | BAND_35_70 | brier | 38163 | 0.01940 | [0.0168, 0.0222] | [0.0165, 0.0223] | 1.000 | False |
| F1 | M_PMF_BASE | BAND_35_70 | ll | 38163 | 0.05054 | [0.0442, 0.0578] | [0.0428, 0.0588] | 1.000 | False |
| F1 | M_PMF_BASE | STAR | brier | 22590 | 0.01304 | [0.0103, 0.0156] | [0.0103, 0.0160] | 1.000 | False |
| F1 | M_PMF_BASE | STAR | ll | 22590 | 0.03116 | [0.0248, 0.0370] | [0.0248, 0.0378] | 1.000 | False |
| F1 | M_PMF_BASE | HIGH_PF | brier | 8386 | 0.02759 | [0.0214, 0.0332] | [0.0217, 0.0338] | 1.000 | False |
| F1 | M_PMF_BASE | HIGH_PF | ll | 8386 | 0.07261 | [0.0569, 0.0883] | [0.0581, 0.0879] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | ALL | brier | 38290 | 0.01938 | [0.0167, 0.0224] | [0.0165, 0.0221] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | ALL | ll | 38290 | 0.05048 | [0.0436, 0.0580] | [0.0427, 0.0582] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | BAND_35_70 | brier | 38163 | 0.01943 | [0.0167, 0.0221] | [0.0166, 0.0222] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | BAND_35_70 | ll | 38163 | 0.05060 | [0.0437, 0.0578] | [0.0431, 0.0583] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | STAR | brier | 22590 | 0.01308 | [0.0103, 0.0161] | [0.0103, 0.0158] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | STAR | ll | 22590 | 0.03126 | [0.0250, 0.0382] | [0.0248, 0.0374] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | HIGH_PF | brier | 8386 | 0.02771 | [0.0220, 0.0334] | [0.0215, 0.0344] | 1.000 | False |
| F1 | M_PMF_COACH_BOX | HIGH_PF | ll | 8386 | 0.07291 | [0.0585, 0.0884] | [0.0569, 0.0912] | 1.000 | False |
| F2 | M_BASE | ALL | brier | 36128 | 0.00012 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F2 | M_BASE | ALL | ll | 36128 | 0.00024 | [0.0001, 0.0004] | [0.0001, 0.0004] | 1.000 | False |
| F2 | M_BASE | BAND_35_70 | brier | 35996 | 0.00012 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F2 | M_BASE | BAND_35_70 | ll | 35996 | 0.00024 | [0.0001, 0.0004] | [0.0001, 0.0004] | 1.000 | False |
| F2 | M_BASE | STAR | brier | 19888 | 0.00009 | [0.0000, 0.0002] | [0.0000, 0.0002] | 1.000 | False |
| F2 | M_BASE | STAR | ll | 19888 | 0.00018 | [0.0001, 0.0003] | [0.0000, 0.0003] | 1.000 | False |
| F2 | M_BASE | HIGH_PF | brier | 7574 | 0.00009 | [-0.0000, 0.0002] | [-0.0000, 0.0002] | 1.000 | False |
| F2 | M_BASE | HIGH_PF | ll | 7574 | 0.00019 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 1.000 | False |
| F2 | M_COACH_BOX | ALL | brier | 36128 | 0.00015 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F2 | M_COACH_BOX | ALL | ll | 36128 | 0.00031 | [0.0002, 0.0005] | [0.0002, 0.0005] | 1.000 | False |
| F2 | M_COACH_BOX | BAND_35_70 | brier | 35996 | 0.00016 | [0.0001, 0.0002] | [0.0001, 0.0002] | 1.000 | False |
| F2 | M_COACH_BOX | BAND_35_70 | ll | 35996 | 0.00031 | [0.0002, 0.0005] | [0.0002, 0.0005] | 1.000 | False |
| F2 | M_COACH_BOX | STAR | brier | 19888 | 0.00012 | [0.0000, 0.0002] | [0.0000, 0.0002] | 1.000 | False |
| F2 | M_COACH_BOX | STAR | ll | 19888 | 0.00023 | [0.0001, 0.0004] | [0.0000, 0.0004] | 1.000 | False |
| F2 | M_COACH_BOX | HIGH_PF | brier | 7574 | 0.00012 | [-0.0000, 0.0003] | [-0.0000, 0.0003] | 1.000 | False |
| F2 | M_COACH_BOX | HIGH_PF | ll | 7574 | 0.00024 | [-0.0001, 0.0006] | [-0.0001, 0.0006] | 1.000 | False |
| F2 | M_PMF_BASE | ALL | brier | 36128 | 0.02842 | [0.0254, 0.0315] | [0.0254, 0.0315] | 1.000 | False |
| F2 | M_PMF_BASE | ALL | ll | 36128 | 0.07273 | [0.0650, 0.0811] | [0.0652, 0.0809] | 1.000 | False |
| F2 | M_PMF_BASE | BAND_35_70 | brier | 35996 | 0.02835 | [0.0254, 0.0313] | [0.0256, 0.0315] | 1.000 | False |
| F2 | M_PMF_BASE | BAND_35_70 | ll | 35996 | 0.07229 | [0.0646, 0.0805] | [0.0650, 0.0806] | 1.000 | False |
| F2 | M_PMF_BASE | STAR | brier | 19888 | 0.02035 | [0.0171, 0.0235] | [0.0170, 0.0237] | 1.000 | False |
| F2 | M_PMF_BASE | STAR | ll | 19888 | 0.04798 | [0.0406, 0.0550] | [0.0406, 0.0555] | 1.000 | False |
| F2 | M_PMF_BASE | HIGH_PF | brier | 7574 | 0.02969 | [0.0225, 0.0379] | [0.0226, 0.0377] | 1.000 | False |
| F2 | M_PMF_BASE | HIGH_PF | ll | 7574 | 0.08184 | [0.0631, 0.1032] | [0.0637, 0.1029] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | ALL | brier | 36128 | 0.02843 | [0.0254, 0.0316] | [0.0258, 0.0316] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | ALL | ll | 36128 | 0.07277 | [0.0649, 0.0812] | [0.0659, 0.0809] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | BAND_35_70 | brier | 35996 | 0.02836 | [0.0251, 0.0314] | [0.0256, 0.0313] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | BAND_35_70 | ll | 35996 | 0.07233 | [0.0643, 0.0806] | [0.0653, 0.0799] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | STAR | brier | 19888 | 0.02036 | [0.0173, 0.0236] | [0.0171, 0.0235] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | STAR | ll | 19888 | 0.04802 | [0.0411, 0.0553] | [0.0406, 0.0551] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | HIGH_PF | brier | 7574 | 0.02978 | [0.0221, 0.0378] | [0.0224, 0.0369] | 1.000 | False |
| F2 | M_PMF_COACH_BOX | HIGH_PF | ll | 7574 | 0.08205 | [0.0623, 0.1026] | [0.0625, 0.1008] | 1.000 | False |
- F1 pass cells vs B1=0, F2 pass cells=0, both-fold pass=[].

## 4. F3 Dec-2026 real Kalshi OOS vs Kalshi mid + real-ask taker ROI

| arm | cell | metric | n | dBrier/dLL vs mid | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|
| M_BASE | ALL | brier | 20829 | 0.00088 | [0.0000, 0.0019] | [-0.0000, 0.0030] | 1.000 | False |
| M_BASE | ALL | ll | 20829 | 0.00258 | [0.0000, 0.0056] | [-0.0000, 0.0088] | 1.000 | False |
| M_BASE | BAND_35_70 | brier | 1703 | 0.00305 | [0.0006, 0.0061] | [-0.0001, 0.0111] | 1.000 | False |
| M_BASE | BAND_35_70 | ll | 1703 | 0.00834 | [0.0016, 0.0169] | [-0.0001, 0.0303] | 1.000 | False |
| M_BASE | STAR | brier | 13045 | 0.00001 | [-0.0000, 0.0001] | [-0.0000, 0.0000] | 1.000 | False |
| M_BASE | STAR | ll | 13045 | 0.00003 | [-0.0001, 0.0002] | [-0.0001, 0.0001] | 1.000 | False |
| M_BASE | HIGH_PF | brier | 4175 | -0.00000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.000 | False |
| M_BASE | HIGH_PF | ll | 4175 | -0.00001 | [-0.0002, 0.0002] | [-0.0003, 0.0003] | 1.000 | False |
| M_COACH_BOX | ALL | brier | 20829 | 0.00111 | [0.0001, 0.0023] | [-0.0000, 0.0038] | 1.000 | False |
| M_COACH_BOX | ALL | ll | 20829 | 0.00324 | [0.0002, 0.0068] | [-0.0000, 0.0112] | 1.000 | False |
| M_COACH_BOX | BAND_35_70 | brier | 1703 | 0.00356 | [0.0007, 0.0071] | [-0.0001, 0.0123] | 1.000 | False |
| M_COACH_BOX | BAND_35_70 | ll | 1703 | 0.00991 | [0.0019, 0.0203] | [-0.0001, 0.0344] | 1.000 | False |
| M_COACH_BOX | STAR | brier | 13045 | 0.00002 | [-0.0000, 0.0001] | [-0.0000, 0.0000] | 1.000 | False |
| M_COACH_BOX | STAR | ll | 13045 | 0.00003 | [-0.0001, 0.0002] | [-0.0001, 0.0001] | 1.000 | False |
| M_COACH_BOX | HIGH_PF | brier | 4175 | -0.00000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.000 | False |
| M_COACH_BOX | HIGH_PF | ll | 4175 | -0.00001 | [-0.0002, 0.0002] | [-0.0003, 0.0003] | 1.000 | False |
| M_COACH_PBP | ALL | brier | 20829 | 0.00143 | [0.0003, 0.0030] | [-0.0000, 0.0050] | 1.000 | False |
| M_COACH_PBP | ALL | ll | 20829 | 0.00419 | [0.0007, 0.0090] | [-0.0000, 0.0147] | 1.000 | False |
| M_COACH_PBP | BAND_35_70 | brier | 1703 | 0.00422 | [0.0009, 0.0081] | [-0.0000, 0.0142] | 1.000 | False |
| M_COACH_PBP | BAND_35_70 | ll | 1703 | 0.01208 | [0.0024, 0.0239] | [-0.0001, 0.0407] | 1.000 | False |
| M_COACH_PBP | STAR | brier | 13045 | 0.00001 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 1.000 | False |
| M_COACH_PBP | STAR | ll | 13045 | 0.00002 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.000 | False |
| M_COACH_PBP | HIGH_PF | brier | 4175 | -0.00000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.000 | False |
| M_COACH_PBP | HIGH_PF | ll | 4175 | -0.00001 | [-0.0002, 0.0002] | [-0.0002, 0.0002] | 1.000 | False |
| M_PMF_COACH_PBP | ALL | brier | 20829 | 0.01720 | [0.0137, 0.0208] | [0.0128, 0.0238] | 1.000 | False |
| M_PMF_COACH_PBP | ALL | ll | 20829 | 0.05069 | [0.0399, 0.0627] | [0.0361, 0.0734] | 1.000 | False |
| M_PMF_COACH_PBP | BAND_35_70 | brier | 1703 | 0.03417 | [0.0215, 0.0471] | [0.0228, 0.0470] | 1.000 | False |
| M_PMF_COACH_PBP | BAND_35_70 | ll | 1703 | 0.09489 | [0.0602, 0.1321] | [0.0565, 0.1411] | 1.000 | False |
| M_PMF_COACH_PBP | STAR | brier | 13045 | 0.01342 | [0.0106, 0.0163] | [0.0107, 0.0165] | 1.000 | False |
| M_PMF_COACH_PBP | STAR | ll | 13045 | 0.03870 | [0.0300, 0.0474] | [0.0304, 0.0491] | 1.000 | False |
| M_PMF_COACH_PBP | HIGH_PF | brier | 4175 | 0.01767 | [0.0108, 0.0251] | [0.0107, 0.0252] | 1.000 | False |
| M_PMF_COACH_PBP | HIGH_PF | ll | 4175 | 0.05142 | [0.0304, 0.0743] | [0.0304, 0.0742] | 1.000 | False |
- F3 score pass vs Kalshi mid=0; F3 fee-adjusted taker ROI pass=0; dual-baseline pass cells=[].
**Top F3 real-ask taker ROI tests (exact ceil fee):**

| arm | cell | rule | n_bets | ROI | stake$ | pnl$ | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|---|
| M_BASE | AST | EDGE_2C | 125 | 0.1124 | 74.62 | 6.38 | [0.0308, 0.1562] | NA | 1.000 | False |
| M_COACH_BOX | AST | EDGE_2C | 125 | 0.1124 | 74.62 | 6.38 | [0.0303, 0.1516] | NA | 1.000 | False |
| M_COACH_PBP | AST | EDGE_2C | 126 | 0.1117 | 75.60 | 6.40 | [0.0302, 0.1520] | NA | 1.000 | False |
| M_BASE | AST | EDGE_1C | 130 | 0.1086 | 79.55 | 6.45 | [0.0304, 0.1462] | NA | 1.000 | False |
| M_COACH_BOX | AST | EDGE_1C | 130 | 0.1086 | 79.55 | 6.45 | [0.0304, 0.1446] | NA | 1.000 | False |

## 5. Multiplicity, frozen evaluator, maker diagnostic

- Multiplicity: tests=462 (hist_score=160, f3_score=112, hist_roi=96, f3_roi=94); BH q<=0.05=0; Holm q<=0.05=0.
- Frozen evaluator (primary F3 M_COACH_BOX vs real ask, taker): metrics={'n': 20829, 'brier': 0.13624916546799645, 'brier_model': 0.13624916546799645, 'brier_market': 0.13521592011138317, 'brier_skill_vs_market': -0.007641447514184385, 'log_loss': 0.43568860441564083, 'log_loss_market': 0.4328126185511271, 'ece_10bin': 0.009715023495105736, 'roi_pre_fee': -0.03851342552946301, 'roi_post_fee': -0.07505388176134456, 'roi_one_contract_post_fee': -0.04294873267918286, 'hit_rate': 0.49987997503480724, 'p_value_roi_post_fee_le0': 1.0}; blind_recompute=REPRO_OK_NO_EDGE.
- Maker diagnostic (shadow_sim.parquet only; no maker claim): available=True, dates=10, E[y | ask_crosses_bid_pretip]=0.526984126984127; diagnostic_only=True.

## 6. Verdict & pass/fail gate

- **Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False.
- Gate: EDGE requires the candidate to beat BOTH B1 real-vig (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss with gid+date clustered 95% CIs excluding 0 and BH q<=0.05 across all tested cells, AND fee-adjusted taker ROI > 0 at the real ask with clustered 95% CI > 0 and BH q<=0.05, n>=50. DEPLOYABLE FIX requires the dual-baseline score gate only. Otherwise NO EDGE; INCONCLUSIVE if coverage is insufficient.
- Result: dual score pass cells=[]; dual score+ROI pass cells=[]; coverage gate=True.
- Note on folds: F1/F2 PBP hazard arm is INCONCLUSIVE because prior PBP is absent; F1/F2 were evaluated with the stated box pf/min coarse proxy only. F3 PBP hazard arm uses a frozen 2025-26 fit.

## 7. Artifacts, guardrails & hygiene

- Artifacts: `research/freebuff_runs/fbq788_ml_coach_foul_trouble_pull_threshold_hazard.py`, `research/freebuff_runs/fbq788_ml_coach_foul_trouble_pull_threshold_hazard.json`, `research/freebuff_runs/fbq788_ml_coach_foul_trouble_pull_threshold_hazard.md`.
- Guardrails: read-only parquet/pkl/jsonl inputs; no SQLite opened; no translated_main_fair rows used; exact ceil fees; ET slate-date joins; Nov28-29 excluded; DNP excluded; spread<=0.05; paid 2026-12-26 snapshots unused; no bets, APIs, secrets, live wiring, maker-ROI claim, or git push; no existing git-tracked report overwritten.
