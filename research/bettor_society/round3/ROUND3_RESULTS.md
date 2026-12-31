# GB-210 Round 3: Preregistered Promotion Tests, Real-Alt Leg-Type Scorecard, LLM Senators on Injury Text

Preregistration committed before results: round3/PREREGISTRATION_R3.md (commit 30c418f23). Holdout (>= 2026-12-28) untouched. Fresh runs on Runpod A40.

## 1. Promotion verdicts (fresh eras never scored as test in Round 2)

| Candidate | Fresh test eras | N | Parl 100% | Base 100% | Market 100% | Delta vs Base | McNemar p (1-sided) | BH-FDR | Era beat | Parl 35% | Base 35% | Parl 10% | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA_PROP_3PM_HYBRID | 20240, 20241 | 3,674 | 57.24% | 54.06% | 58.71% | +3.18% | 0.0002 | 0.0006 | 100.00% | 60.96% | 57.23% | 63.22% | **PROMOTE** |
| NBA_PROP_AST_HYBRID | 20240, 20241 | 3,909 | 54.85% | 54.36% | 57.23% | +0.49% | 0.2967 | 0.4451 | 50.00% | 58.41% | 56.36% | 58.31% | **HOLD** |
| NCAAB_SPREAD_R2_MONTHLY | 202401, 202402, 202403 | 3,417 | 51.24% | 51.74% | 50.28% | -0.50% | 0.6861 | 0.6861 | 66.67% | 52.68% | 52.59% | 53.22% | **HOLD** |

Per-era detail:

- NBA_PROP_3PM_HYBRID era 20240: n=2026, Parl 56.61%, Base 53.16%, Market 58.54%
- NBA_PROP_3PM_HYBRID era 20241: n=1648, Parl 58.01%, Base 55.16%, Market 58.92%
- NBA_PROP_AST_HYBRID era 20240: n=2144, Parl 53.26%, Base 54.10%, Market 56.53%
- NBA_PROP_AST_HYBRID era 20241: n=1765, Parl 56.77%, Base 54.67%, Market 58.07%
- NCAAB_SPREAD_R2_MONTHLY era 202401: n=1312, Parl 51.83%, Base 53.35%, Market 49.09%
- NCAAB_SPREAD_R2_MONTHLY era 202402: n=1345, Parl 49.81%, Base 49.81%, Market 49.96%
- NCAAB_SPREAD_R2_MONTHLY era 202403: n=760, Parl 52.76%, Base 52.37%, Market 52.89%

## 2. NCAAB_SPREAD_R2 real-book 0.87-0.92 alt edge at 20% coverage (replication; no fresh real-alt sample exists, alts start 2024-11-07)

- n=275 rungs, hit 90.18% vs ask 89.55%, edge +0.63%, game-clustered bootstrap 95% CI [-3.00%, +3.94%], one-sided p=0.368.
- Per era: 4050: n=216, hit 91.20%, edge +1.66%; 4054: n=59, hit 84.75%, edge -4.84%
- Verdict: edge not distinguishable from zero and flips sign across eras. Not confirmed.

## 3. Real-alt leg-type scorecard (Parliament side-first, both sides pooled)

| Sport | Market | Coverage | N | Hit | Ask | Edge | Wilson 95% | Proposal | Adj |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| NBA | SPREAD | 100% | 2642 | 86.45% | 89.48% | -3.03% | [85.09%, 87.70%] | PENALTY | -0.0282 |
| NBA | SPREAD | 50% | 1321 | 87.06% | 89.48% | -2.42% | [85.14%, 88.76%] | PENALTY | -0.0210 |
| NBA | SPREAD | 35% | 925 | 88.22% | 89.48% | -1.26% | [85.98%, 90.14%] | SMALL_PENALTY | -0.0104 |
| NBA | SPREAD | 20% | 528 | 88.83% | 89.48% | -0.66% | [85.85%, 91.24%] | SMALL_PENALTY | -0.0048 |
| NBA | SPREAD | 10% | 264 | 94.70% | 89.48% | +5.21% | [91.30%, 96.82%] | BOOST | +0.0297 |
| NBA | TOTAL | 100% | 2651 | 87.97% | 89.51% | -1.54% | [86.67%, 89.15%] | PENALTY | -0.0144 |
| NBA | TOTAL | 50% | 1326 | 87.93% | 89.51% | -1.57% | [86.07%, 89.58%] | SMALL_PENALTY | -0.0137 |
| NBA | TOTAL | 35% | 928 | 88.69% | 89.49% | -0.81% | [86.49%, 90.57%] | SMALL_PENALTY | -0.0066 |
| NBA | TOTAL | 20% | 530 | 89.25% | 89.50% | -0.25% | [86.32%, 91.61%] | SMALL_PENALTY | -0.0018 |
| NBA | TOTAL | 10% | 265 | 91.70% | 89.49% | +2.21% | [87.75%, 94.45%] | SMALL_BOOST | +0.0126 |
| NCAAB | SPREAD | 100% | 1377 | 88.60% | 89.60% | -1.00% | [86.81%, 90.17%] | SMALL_PENALTY | -0.0088 |
| NCAAB | SPREAD | 50% | 688 | 88.23% | 89.58% | -1.36% | [85.60%, 90.43%] | SMALL_PENALTY | -0.0105 |
| NCAAB | SPREAD | 35% | 482 | 88.17% | 89.55% | -1.38% | [84.99%, 90.76%] | SMALL_PENALTY | -0.0097 |
| NCAAB | SPREAD | 20% | 275 | 90.18% | 89.55% | +0.63% | [86.09%, 93.16%] | SMALL_BOOST | +0.0037 |
| NCAAB | SPREAD | 10% | 138 | 90.58% | 89.50% | +1.08% | [84.55%, 94.41%] | SMALL_BOOST | +0.0044 |
| NCAAB | TOTAL | 100% | 1738 | 84.70% | 89.49% | -4.79% | [82.93%, 86.31%] | PENALTY | -0.0300 |
| NCAAB | TOTAL | 50% | 869 | 84.00% | 89.47% | -5.46% | [81.42%, 86.29%] | PENALTY | -0.0300 |
| NCAAB | TOTAL | 35% | 608 | 83.55% | 89.46% | -5.91% | [80.40%, 86.29%] | PENALTY | -0.0300 |
| NCAAB | TOTAL | 20% | 348 | 84.20% | 89.45% | -5.26% | [79.99%, 87.65%] | PENALTY | -0.0300 |
| NCAAB | TOTAL | 10% | 174 | 84.48% | 89.46% | -4.98% | [78.36%, 89.11%] | PENALTY | -0.0232 |
| NFL | SPREAD | 100% | 784 | 86.22% | 89.49% | -3.26% | [83.63%, 88.46%] | PENALTY | -0.0260 |
| NFL | SPREAD | 50% | 392 | 88.78% | 89.49% | -0.72% | [85.27%, 91.53%] | SMALL_PENALTY | -0.0048 |
| NFL | SPREAD | 35% | 274 | 87.59% | 89.51% | -1.92% | [83.16%, 90.98%] | SMALL_PENALTY | -0.0111 |
| NFL | SPREAD | 20% | 157 | 85.99% | 89.48% | -3.50% | [79.69%, 90.56%] | SMALL_PENALTY | -0.0154 |
| NFL | SPREAD | 10% | 78 | 87.18% | 89.49% | -2.31% | [77.98%, 92.88%] | SMALL_PENALTY | -0.0065 |
| NFL | TOTAL | 100% | 793 | 87.26% | 89.49% | -2.23% | [84.76%, 89.41%] | PENALTY | -0.0178 |
| NFL | TOTAL | 50% | 396 | 86.62% | 89.50% | -2.88% | [82.91%, 89.62%] | SMALL_PENALTY | -0.0192 |
| NFL | TOTAL | 35% | 278 | 87.77% | 89.50% | -1.73% | [83.40%, 91.11%] | SMALL_PENALTY | -0.0100 |
| NFL | TOTAL | 20% | 159 | 88.05% | 89.51% | -1.46% | [82.09%, 92.22%] | SMALL_PENALTY | -0.0065 |
| NFL | TOTAL | 10% | 79 | 84.81% | 89.47% | -4.66% | [75.30%, 91.09%] | SMALL_PENALTY | -0.0132 |

Unfiltered NBA prop Over alt rungs (Dec 16-27 2026; no model lean available because prop OOS ends Apr 12 2026 and rungs are Over-only):

- PROP_PTS: n=1052, hit 83.37%, ask 89.44%, edge -6.08%
- PROP_REB: n=741, hit 84.35%, ask 89.34%, edge -5.00%
- PROP_AST: n=509, hit 85.27%, ask 89.43%, edge -4.17%
- PROP_3PM: n=342, hit 87.72%, ask 89.40%, edge -1.68%

Side split and book baselines: round3/alt_legtype_scorecard.csv. Proposal file: research/live_snipe/alt_legtype_edge.json (not wired into live code).

## 4. LLM senators with unstructured pregame injury text (NBA spreads, Dec 2026 pre-holdout)

- n=104 games with ESPN injury text captured before tip. Parliament 56.73%, Senate 43.27%, 80/20 blend 51.92%.
- Brier: Parliament 0.2445, blend 0.2472, Senate 0.2633. Disagreements 52, senate right 36.54%.
- Verdict: injury-text senators did not help; do not add to the government.

## Caveats and notes

- NBA_PROP_3PM_HYBRID passes the preregistered gate against the Current Model Baseline, but on the fresh eras it is still below the market favorite (57.24% vs 58.71%; era 20240 56.61% vs 58.54%, era 20241 58.01% vs 58.92%). The same holds for AST (54.85% vs 57.23%). PROMOTE here means "beats the baseline on fresh eras under the preregistered rule". It is not evidence of an edge over the market, and it is a research verdict only: nothing was wired into live placement.
- Only 2 fresh prop eras exist, so a 100% era beat rate is 2 of 2.
- NCAAB monthly: April 2024 has only 6 rows in the dataset, so it produced no test era. With start_k=2 the first test month is January 2024 (Nov and Dec 2023 are the first train/validation months), so the fresh NCAAB tests are Jan-Mar 2024. The February tie is counted as a beat (>=), giving 2 of 3.
- Round 2 replication (not gating): 3PM Parl 57.81% vs Base 57.44%, era beat 75%; AST 56.84% vs 56.23%, era beat 100%; NCAAB spread 50.72% vs 50.57%, era beat 80%.
- Ledger: 4 Round 3 rows appended to multiple_testing_ledger.jsonl.
- Proposal file pools both sides. Side splits worth noting (round3/alt_legtype_scorecard.csv): NBA spread neg side (away spread) +2.44% at 35%, +2.88% at 20%, +5.87% at 10%; NBA total Over +1.76% at 20%, +6.18% at 10% (Wilson low 90.22%), while NBA total Under is negative at every tier; NCAAB spread home side +1.42% at 50%, +2.00% at 35%, while the away side is negative except at 10%. None of the side splits except NBA total Over at 10% has a Wilson interval clear of the ask. A side-aware version of the proposal would be a follow-up if the pooled proposal is accepted.
