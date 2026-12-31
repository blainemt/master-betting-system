# Genetic Mutation Lab - Lineage Log

Evolutionary search over vectorized numpy strategy agents, run on training dates only.
Finalist choice uses validation dates only; test dates are scored once for frozen finalists.

## Operators
- Population: 1,000 agents per pod per sport-market evolution (6 pods; Marcus joins spread+total per sport).
- Generations: 5 per evolution; 5,000 agent evaluations per evolution.
- Selection/culling: rank by shrunk training fitness `total_return / (n_bets + 50)` with a minimum-bets factor; **bottom 50% culled** each generation (500 of 1,000). Top 50% survive unchanged (elitism).
- Parents: top 20% of the generation (200 agents) form the breeding pool.
- Crossover: 50% uniform feature-weight crossover plus scalar crossover (scale/bias/edge threshold).
- Mutation: 15% per-weight rate (Gaussian sigma 0.30), 2% weight reset, multiplicative scale mutation (sigma 0.15), bias/tau Gaussian mutation.
- Genes: sparse linear feature weights, sigmoid scale, sigmoid bias, and minimum edge threshold above real sportsbook vigged implied probability.
- Total variant evaluations logged: **165,000** across **33** evolutions (also in `multiple_testing_ledger.jsonl`).

## Generation lineage by evolution

| Sport | Market | Pod | Feat d | Gen0 best train ROI | Gen4 best train ROI | Delta train ROI | Median fitness G0->G4 | Culled total (5 gens) | Test ROI range of finalists |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| NBA | SPREAD | elena | 32 | 18.71% | 18.45% | -0.26% | -0.0426 -> +0.0014 | 2500 | -43.20% .. 13.23% |
| NBA | SPREAD | kai | 5 | 14.96% | 21.33% | +6.37% | -0.0404 -> +0.0486 | 2500 | -22.13% .. 0.00% |
| NBA | SPREAD | nadia | 36 | 12.62% | 19.53% | +6.91% | -0.0426 -> +0.0077 | 2500 | -14.27% .. -4.47% |
| NBA | SPREAD | theo | 12 | 9.21% | 16.97% | +7.76% | -0.0422 -> +0.0000 | 2500 | -9.76% .. 4.24% |
| NBA | SPREAD | victor | 12 | 16.65% | 22.15% | +5.50% | -0.0431 -> +0.0000 | 2500 | 1.57% .. 5.47% |
| NBA | SPREAD+TOTAL | marcus | 80 | 9.51% | 13.72% | +4.21% | -0.0428 -> +0.0002 | 2500 | -4.50% .. 13.65% |
| NBA | TOTAL | elena | 32 | 7.47% | 33.39% | +25.92% | -0.0440 -> +0.0031 | 2500 | -9.10% .. -6.76% |
| NBA | TOTAL | kai | 5 | 25.58% | 23.64% | -1.94% | -0.0440 -> +0.0088 | 2500 | 0.00% .. 90.50% |
| NBA | TOTAL | nadia | 36 | 12.81% | 21.37% | +8.56% | -0.0440 -> +0.0007 | 2500 | -14.55% .. -7.62% |
| NBA | TOTAL | theo | 12 | 16.75% | 20.56% | +3.81% | -0.0440 -> +0.0074 | 2500 | -13.20% .. -11.11% |
| NBA | TOTAL | victor | 12 | 11.01% | 27.77% | +16.75% | -0.0440 -> +0.0066 | 2500 | 6.91% .. 22.73% |
| NCAAB | SPREAD | elena | 29 | 7.50% | 15.76% | +8.26% | -0.0433 -> +0.0073 | 2500 | -19.95% .. 8.20% |
| NCAAB | SPREAD | kai | 17 | 12.83% | 20.47% | +7.64% | -0.0438 -> +0.0052 | 2500 | 11.12% .. 11.79% |
| NCAAB | SPREAD | nadia | 36 | 18.16% | 17.85% | -0.31% | -0.0436 -> +0.0110 | 2500 | -5.15% .. 2.14% |
| NCAAB | SPREAD | theo | 7 | 13.25% | 27.22% | +13.97% | -0.0436 -> -0.0001 | 2500 | -23.74% .. -20.62% |
| NCAAB | SPREAD | victor | 10 | 12.07% | 22.32% | +10.25% | -0.0430 -> +0.0062 | 2500 | -19.00% .. -16.40% |
| NCAAB | SPREAD+TOTAL | marcus | 80 | 7.35% | 15.46% | +8.12% | -0.0416 -> +0.0000 | 2500 | -15.14% .. 2.67% |
| NCAAB | TOTAL | elena | 29 | 4.10% | 16.32% | +12.22% | -0.0427 -> -0.0046 | 2500 | -14.10% .. -8.15% |
| NCAAB | TOTAL | kai | 17 | 15.05% | 27.32% | +12.27% | -0.0429 -> +0.0084 | 2500 | -21.29% .. -8.63% |
| NCAAB | TOTAL | nadia | 36 | 9.80% | 15.06% | +5.26% | -0.0431 -> -0.0011 | 2500 | -29.53% .. -14.81% |
| NCAAB | TOTAL | theo | 7 | 15.04% | 23.89% | +8.85% | -0.0422 -> +0.0011 | 2500 | -3.08% .. 5.52% |
| NCAAB | TOTAL | victor | 10 | 10.23% | 16.72% | +6.49% | -0.0435 -> +0.0003 | 2500 | -11.65% .. -6.20% |
| NFL | SPREAD | elena | 8 | 14.59% | 41.68% | +27.10% | -0.0051 -> +0.0384 | 2500 | 35.17% .. 39.62% |
| NFL | SPREAD | kai | 20 | 21.54% | 27.33% | +5.78% | -0.0107 -> +0.0561 | 2500 | -7.11% .. 18.19% |
| NFL | SPREAD | nadia | 15 | 27.74% | 28.51% | +0.77% | -0.0084 -> +0.0496 | 2500 | -2.24% .. 5.54% |
| NFL | SPREAD | theo | 16 | 17.81% | 26.39% | +8.58% | -0.0097 -> +0.0440 | 2500 | -17.02% .. 2.71% |
| NFL | SPREAD | victor | 11 | 19.73% | 23.76% | +4.03% | -0.0076 -> +0.0522 | 2500 | -16.97% .. 28.38% |
| NFL | SPREAD+TOTAL | marcus | 34 | 12.48% | 19.03% | +6.55% | -0.0126 -> +0.0279 | 2500 | -8.97% .. -0.88% |
| NFL | TOTAL | elena | 8 | 16.87% | 16.58% | -0.28% | -0.0201 -> +0.0507 | 2500 | -15.84% .. 0.38% |
| NFL | TOTAL | kai | 20 | 22.21% | 21.83% | -0.38% | -0.0217 -> +0.0519 | 2500 | -9.37% .. -1.00% |
| NFL | TOTAL | nadia | 15 | 23.01% | 26.59% | +3.58% | -0.0222 -> +0.0619 | 2500 | -4.33% .. -3.87% |
| NFL | TOTAL | theo | 16 | 14.38% | 26.40% | +12.02% | -0.0213 -> +0.0618 | 2500 | -4.62% .. 10.18% |
| NFL | TOTAL | victor | 11 | 13.73% | 34.28% | +20.55% | -0.0207 -> +0.0326 | 2500 | -16.39% .. -4.03% |

## Finalist lineage

| Agent | Pod | Sport | Market | Born gen | Parents | Validation ROI | Test ROI | Test n | Verdict |
|---|---|---|---|---:|---|---:|---:|---:|---|
| `elena_NBA_SPREAD_g0_0837` | elena | NBA | SPREAD | 0 | - | 20.91% | 13.23% | 86 | INCONCLUSIVE |
| `elena_NBA_SPREAD_g2_0474` | elena | NBA | SPREAD | 2 | elena_NBA_SPREAD_g0_0662, elena_NBA_SPREAD_g1_0283 | 29.20% | -43.20% | 27 | INCONCLUSIVE |
| `kai_NBA_SPREAD_g3_0433` | kai | NBA | SPREAD | 3 | kai_NBA_SPREAD_g0_0985, kai_NBA_SPREAD_g1_0428 | 20.04% | -22.13% | 54 | INCONCLUSIVE |
| `kai_NBA_SPREAD_g4_0188` | kai | NBA | SPREAD | 4 | kai_NBA_SPREAD_g3_0151, kai_NBA_SPREAD_g0_0946 | 24.27% | 0.00% | 0 | INCONCLUSIVE |
| `nadia_NBA_SPREAD_g3_0413` | nadia | NBA | SPREAD | 3 | nadia_NBA_SPREAD_g1_0107, nadia_NBA_SPREAD_g1_0461 | 23.12% | -4.47% | 60 | INCONCLUSIVE |
| `nadia_NBA_SPREAD_g4_0460` | nadia | NBA | SPREAD | 4 | nadia_NBA_SPREAD_g3_0295, nadia_NBA_SPREAD_g3_0308 | 45.03% | -14.27% | 49 | INCONCLUSIVE |
| `theo_NBA_SPREAD_g1_0498` | theo | NBA | SPREAD | 1 | theo_NBA_SPREAD_g0_0629, theo_NBA_SPREAD_g0_0809 | 38.15% | 4.24% | 99 | INCONCLUSIVE |
| `theo_NBA_SPREAD_g3_0175` | theo | NBA | SPREAD | 3 | theo_NBA_SPREAD_g2_0289, theo_NBA_SPREAD_g0_0727 | 22.04% | -9.76% | 55 | INCONCLUSIVE |
| `victor_NBA_SPREAD_g3_0342` | victor | NBA | SPREAD | 3 | victor_NBA_SPREAD_g2_0136, victor_NBA_SPREAD_g1_0102 | 56.74% | 1.57% | 62 | INCONCLUSIVE |
| `victor_NBA_SPREAD_g4_0417` | victor | NBA | SPREAD | 4 | victor_NBA_SPREAD_g2_0281, victor_NBA_SPREAD_g3_0480 | 48.44% | 5.47% | 154 | INCONCLUSIVE |
| `marcus_NBA_SGP_g4_0000` | marcus | NBA | SPREAD+TOTAL | 4 | marcus_NBA_SGP_g0_0476, marcus_NBA_SGP_g0_0485 | 23.82% | 13.65% | 37 | INCONCLUSIVE |
| `marcus_NBA_SGP_g4_0496` | marcus | NBA | SPREAD+TOTAL | 4 | marcus_NBA_SGP_g3_0008, marcus_NBA_SGP_g3_0026 | 17.96% | -4.50% | 43 | INCONCLUSIVE |
| `elena_NBA_TOTAL_g1_0073` | elena | NBA | TOTAL | 1 | elena_NBA_TOTAL_g0_0046, elena_NBA_TOTAL_g0_0869 | 24.10% | -9.10% | 231 | NO EDGE |
| `elena_NBA_TOTAL_g2_0330` | elena | NBA | TOTAL | 2 | elena_NBA_TOTAL_g1_0145, elena_NBA_TOTAL_g1_0021 | 25.90% | -6.76% | 43 | INCONCLUSIVE |
| `kai_NBA_TOTAL_g2_0074` | kai | NBA | TOTAL | 2 | kai_NBA_TOTAL_g1_0035, kai_NBA_TOTAL_g1_0376 | 23.36% | 90.50% | 1 | INCONCLUSIVE |
| `kai_NBA_TOTAL_g4_0475` | kai | NBA | TOTAL | 4 | kai_NBA_TOTAL_g2_0337, kai_NBA_TOTAL_g2_0259 | 24.57% | 0.00% | 0 | INCONCLUSIVE |
| `nadia_NBA_TOTAL_g3_0318` | nadia | NBA | TOTAL | 3 | nadia_NBA_TOTAL_g2_0352, nadia_NBA_TOTAL_g2_0005 | 27.25% | -7.62% | 31 | INCONCLUSIVE |
| `nadia_NBA_TOTAL_g3_0329` | nadia | NBA | TOTAL | 3 | nadia_NBA_TOTAL_g2_0399, nadia_NBA_TOTAL_g2_0366 | 32.16% | -14.55% | 38 | INCONCLUSIVE |
| `theo_NBA_TOTAL_g0_0976` | theo | NBA | TOTAL | 0 | - | 21.62% | -13.20% | 55 | INCONCLUSIVE |
| `theo_NBA_TOTAL_g4_0325` | theo | NBA | TOTAL | 4 | theo_NBA_TOTAL_g1_0311, theo_NBA_TOTAL_g3_0354 | 15.45% | -11.11% | 146 | NO EDGE |
| `victor_NBA_TOTAL_g2_0430` | victor | NBA | TOTAL | 2 | victor_NBA_TOTAL_g0_0415, victor_NBA_TOTAL_g1_0203 | 52.73% | 22.73% | 14 | INCONCLUSIVE |
| `victor_NBA_TOTAL_g4_0255` | victor | NBA | TOTAL | 4 | victor_NBA_TOTAL_g0_0148, victor_NBA_TOTAL_g3_0304 | 43.03% | 6.91% | 25 | INCONCLUSIVE |
| `elena_NCAAB_SPREAD_g2_0324` | elena | NCAAB | SPREAD | 2 | elena_NCAAB_SPREAD_g0_0279, elena_NCAAB_SPREAD_g1_0204 | 15.84% | 8.20% | 138 | INCONCLUSIVE |
| `elena_NCAAB_SPREAD_g4_0082` | elena | NCAAB | SPREAD | 4 | elena_NCAAB_SPREAD_g3_0223, elena_NCAAB_SPREAD_g3_0099 | 16.08% | -19.95% | 118 | NO EDGE |
| `kai_NCAAB_SPREAD_g4_0033` | kai | NCAAB | SPREAD | 4 | kai_NCAAB_SPREAD_g1_0451, kai_NCAAB_SPREAD_g3_0410 | 29.05% | 11.12% | 144 | INCONCLUSIVE |
| `kai_NCAAB_SPREAD_g4_0222` | kai | NCAAB | SPREAD | 4 | kai_NCAAB_SPREAD_g3_0206, kai_NCAAB_SPREAD_g3_0269 | 28.88% | 11.79% | 54 | INCONCLUSIVE |
| `nadia_NCAAB_SPREAD_g2_0363` | nadia | NCAAB | SPREAD | 2 | nadia_NCAAB_SPREAD_g1_0305, nadia_NCAAB_SPREAD_g1_0308 | 42.79% | 2.14% | 34 | INCONCLUSIVE |
| `nadia_NCAAB_SPREAD_g4_0100` | nadia | NCAAB | SPREAD | 4 | nadia_NCAAB_SPREAD_g1_0160, nadia_NCAAB_SPREAD_g1_0093 | 30.84% | -5.15% | 59 | INCONCLUSIVE |
| `theo_NCAAB_SPREAD_g0_0889` | theo | NCAAB | SPREAD | 0 | - | 16.90% | -20.62% | 46 | INCONCLUSIVE |
| `theo_NCAAB_SPREAD_g2_0126` | theo | NCAAB | SPREAD | 2 | theo_NCAAB_SPREAD_g1_0188, theo_NCAAB_SPREAD_g1_0300 | 20.43% | -23.74% | 53 | INCONCLUSIVE |
| `victor_NCAAB_SPREAD_g2_0303` | victor | NCAAB | SPREAD | 2 | victor_NCAAB_SPREAD_g0_0358, victor_NCAAB_SPREAD_g0_0482 | 22.24% | -19.00% | 142 | NO EDGE |
| `victor_NCAAB_SPREAD_g3_0312` | victor | NCAAB | SPREAD | 3 | victor_NCAAB_SPREAD_g2_0247, victor_NCAAB_SPREAD_g0_0482 | 25.03% | -16.40% | 139 | NO EDGE |
| `marcus_NCAAB_SGP_g4_0079` | marcus | NCAAB | SPREAD+TOTAL | 4 | marcus_NCAAB_SGP_g1_0381, marcus_NCAAB_SGP_g1_0140 | 22.13% | -15.14% | 34 | INCONCLUSIVE |
| `marcus_NCAAB_SGP_g4_0355` | marcus | NCAAB | SPREAD+TOTAL | 4 | marcus_NCAAB_SGP_g2_0255, marcus_NCAAB_SGP_g3_0332 | 17.72% | 2.67% | 57 | INCONCLUSIVE |
| `elena_NCAAB_TOTAL_g0_0294` | elena | NCAAB | TOTAL | 0 | - | 25.21% | -14.10% | 127 | NO EDGE |
| `elena_NCAAB_TOTAL_g3_0080` | elena | NCAAB | TOTAL | 3 | elena_NCAAB_TOTAL_g0_0680, elena_NCAAB_TOTAL_g2_0387 | 35.32% | -8.15% | 23 | INCONCLUSIVE |
| `kai_NCAAB_TOTAL_g3_0255` | kai | NCAAB | TOTAL | 3 | kai_NCAAB_TOTAL_g0_0234, kai_NCAAB_TOTAL_g0_0234 | 25.05% | -21.29% | 34 | INCONCLUSIVE |
| `kai_NCAAB_TOTAL_g4_0111` | kai | NCAAB | TOTAL | 4 | kai_NCAAB_TOTAL_g3_0114, kai_NCAAB_TOTAL_g2_0308 | 21.70% | -8.63% | 40 | INCONCLUSIVE |
| `nadia_NCAAB_TOTAL_g1_0295` | nadia | NCAAB | TOTAL | 1 | nadia_NCAAB_TOTAL_g0_0207, nadia_NCAAB_TOTAL_g0_0741 | 27.79% | -29.53% | 49 | INCONCLUSIVE |
| `nadia_NCAAB_TOTAL_g4_0240` | nadia | NCAAB | TOTAL | 4 | nadia_NCAAB_TOTAL_g2_0325, nadia_NCAAB_TOTAL_g3_0470 | 31.39% | -14.81% | 38 | INCONCLUSIVE |
| `theo_NCAAB_TOTAL_g2_0395` | theo | NCAAB | TOTAL | 2 | theo_NCAAB_TOTAL_g1_0141, theo_NCAAB_TOTAL_g1_0392 | 31.75% | 5.52% | 20 | INCONCLUSIVE |
| `theo_NCAAB_TOTAL_g4_0292` | theo | NCAAB | TOTAL | 4 | theo_NCAAB_TOTAL_g3_0264, theo_NCAAB_TOTAL_g2_0191 | 30.25% | -3.08% | 61 | INCONCLUSIVE |
| `victor_NCAAB_TOTAL_g4_0243` | victor | NCAAB | TOTAL | 4 | victor_NCAAB_TOTAL_g2_0025, victor_NCAAB_TOTAL_g0_0734 | 23.51% | -6.20% | 90 | INCONCLUSIVE |
| `victor_NCAAB_TOTAL_g4_0357` | victor | NCAAB | TOTAL | 4 | victor_NCAAB_TOTAL_g3_0324, victor_NCAAB_TOTAL_g3_0414 | 20.07% | -11.65% | 150 | NO EDGE |
| `elena_NFL_SPREAD_g2_0368` | elena | NFL | SPREAD | 2 | elena_NFL_SPREAD_g1_0076, elena_NFL_SPREAD_g1_0127 | 12.79% | 39.62% | 13 | INCONCLUSIVE |
| `elena_NFL_SPREAD_g4_0037` | elena | NFL | SPREAD | 4 | elena_NFL_SPREAD_g2_0091, elena_NFL_SPREAD_g2_0323 | 20.72% | 35.17% | 6 | INCONCLUSIVE |
| `kai_NFL_SPREAD_g3_0432` | kai | NFL | SPREAD | 3 | kai_NFL_SPREAD_g2_0196, kai_NFL_SPREAD_g0_0995 | 25.65% | 18.19% | 22 | INCONCLUSIVE |
| `kai_NFL_SPREAD_g4_0210` | kai | NFL | SPREAD | 4 | kai_NFL_SPREAD_g1_0323, kai_NFL_SPREAD_g2_0458 | 19.66% | -7.11% | 52 | INCONCLUSIVE |
| `nadia_NFL_SPREAD_g3_0306` | nadia | NFL | SPREAD | 3 | nadia_NFL_SPREAD_g1_0208, nadia_NFL_SPREAD_g1_0216 | 12.78% | -2.24% | 148 | NO EDGE |
| `nadia_NFL_SPREAD_g3_0349` | nadia | NFL | SPREAD | 3 | nadia_NFL_SPREAD_g2_0439, nadia_NFL_SPREAD_g1_0422 | 19.59% | 5.54% | 37 | INCONCLUSIVE |
| `theo_NFL_SPREAD_g1_0247` | theo | NFL | SPREAD | 1 | theo_NFL_SPREAD_g0_0846, theo_NFL_SPREAD_g0_0490 | 23.16% | -17.02% | 79 | INCONCLUSIVE |
| `theo_NFL_SPREAD_g4_0053` | theo | NFL | SPREAD | 4 | theo_NFL_SPREAD_g3_0376, theo_NFL_SPREAD_g2_0164 | 18.40% | 2.71% | 39 | INCONCLUSIVE |
| `victor_NFL_SPREAD_g4_0129` | victor | NFL | SPREAD | 4 | victor_NFL_SPREAD_g3_0004, victor_NFL_SPREAD_g3_0296 | 41.39% | -16.97% | 21 | INCONCLUSIVE |
| `victor_NFL_SPREAD_g4_0157` | victor | NFL | SPREAD | 4 | victor_NFL_SPREAD_g3_0275, victor_NFL_SPREAD_g3_0033 | 24.37% | 28.38% | 23 | INCONCLUSIVE |
| `marcus_NFL_SGP_g0_0035` | marcus | NFL | SPREAD+TOTAL | 0 | - | 21.48% | -0.88% | 60 | INCONCLUSIVE |
| `marcus_NFL_SGP_g4_0227` | marcus | NFL | SPREAD+TOTAL | 4 | marcus_NFL_SGP_g2_0062, marcus_NFL_SGP_g1_0472 | 12.62% | -8.97% | 257 | NO EDGE |
| `elena_NFL_TOTAL_g0_0393` | elena | NFL | TOTAL | 0 | - | 30.07% | -15.84% | 66 | INCONCLUSIVE |
| `elena_NFL_TOTAL_g4_0406` | elena | NFL | TOTAL | 4 | elena_NFL_TOTAL_g3_0442, elena_NFL_TOTAL_g1_0337 | 50.30% | 0.38% | 40 | INCONCLUSIVE |
| `kai_NFL_TOTAL_g3_0194` | kai | NFL | TOTAL | 3 | kai_NFL_TOTAL_g1_0007, kai_NFL_TOTAL_g1_0211 | 23.74% | -1.00% | 122 | NO EDGE |
| `kai_NFL_TOTAL_g4_0384` | kai | NFL | TOTAL | 4 | kai_NFL_TOTAL_g3_0063, kai_NFL_TOTAL_g3_0492 | 38.52% | -9.37% | 36 | INCONCLUSIVE |
| `nadia_NFL_TOTAL_g3_0250` | nadia | NFL | TOTAL | 3 | nadia_NFL_TOTAL_g2_0307, nadia_NFL_TOTAL_g1_0474 | 28.40% | -4.33% | 72 | INCONCLUSIVE |
| `nadia_NFL_TOTAL_g4_0149` | nadia | NFL | TOTAL | 4 | nadia_NFL_TOTAL_g1_0107, nadia_NFL_TOTAL_g2_0326 | 24.62% | -3.87% | 155 | NO EDGE |
| `theo_NFL_TOTAL_g1_0035` | theo | NFL | TOTAL | 1 | theo_NFL_TOTAL_g0_0104, theo_NFL_TOTAL_g0_0107 | 31.08% | -4.62% | 116 | NO EDGE |
| `theo_NFL_TOTAL_g4_0080` | theo | NFL | TOTAL | 4 | theo_NFL_TOTAL_g1_0459, theo_NFL_TOTAL_g3_0300 | 24.64% | 10.18% | 99 | INCONCLUSIVE |
| `victor_NFL_TOTAL_g1_0088` | victor | NFL | TOTAL | 1 | victor_NFL_TOTAL_g0_0363, victor_NFL_TOTAL_g0_0900 | 48.21% | -4.03% | 16 | INCONCLUSIVE |
| `victor_NFL_TOTAL_g4_0284` | victor | NFL | TOTAL | 4 | victor_NFL_TOTAL_g3_0420, victor_NFL_TOTAL_g2_0428 | 17.24% | -16.39% | 137 | NO EDGE |

## Reading the lineage honestly
- Training best ROI is in-sample selection; validation is used only to pick finalists; the test columns are the only out-of-sample evidence.
- Strong training fitness with weak or negative test ROI is expected overfitting from ~5,000 variants per evolution; the BH gate and no-EDGE verdicts are the guardrail.
- Proxies are flagged in pod configs and in the leaderboard; proxy results are not claims about unavailable data (1Q/1H, xG, travel, public bet %, minutes in NFL).

