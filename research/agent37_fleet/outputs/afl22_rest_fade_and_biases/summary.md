# AFL-22 — Rest, fatigue, contrarian fades, and structural sportsbook biases

Research/paper only. 36/36 shards succeeded. 916 logged tests: 910 betting tests (including 6 preregistered primary hypotheses) and 6 CLV diagnostics. **0 promoted.**
Maximum game date: 2026-12-26; rows dated 2026-12-27 or later: 0. New Odds API credits: 0.
Estimated Agent37 cost: $0.012069. Remaining balance: <redacted>. Cleanup errors: []. Orphaned AFL-22 sandboxes: 0.
Batches: e95e554afb274dd9ba46109ea1b0ba89.

## Findings

- Track 1: Rest advantage remains a weak paper lead. Forward spread bets on teams with >=3 days more rest returned +14.1% on 126 bets (t 1.43/1.41), mostly NHL (+17.8%, 95 bets); NBA returned +2.5% (31). The pooled rule lost in 2025 (-9.7%) and 2026 (-5.7%). NBA >=2-day rest advantage returned +10.1% forward (198 bets). Fatigue unders generally did not clear the margin.
- Track 2: All 48 pooled forward fade tests, across both best-available and median soft-book prices, lost money. Best-available pooled forward ROI ranged from -23.8% to -0.5%. AFL-21's reversal frequency did not translate into a profitable fade.
- Track 3: None of 94 forward structural-bias baselines at best available prices was confirmed. Pooled forward home underdogs returned -1.7% early (3,694 bets) and -0.3% at close (2,628).
- Promotion: 0 of 6 primary hypotheses and 0 of 916 total ledger tests cleared the full bar.

## Method

- Reused the AFL-21 staged real-price archive: NBA/NHL 2021–2026, MLB 2022–2026, NFL 2020–2026. Forward means starting-year seasons 2024–2026. These archives were used previously, so the forward split is retrospective, not an untouched holdout.
- All bets are flat $1 paper bets at recorded two-sided prices; pushes are refunded. Each test places at most one bet per game and market.
- all_best shops every archived book; pinnacle_lowvig uses Pinnacle, falling back to the lowest-vig sharp book; soft_best and soft_median use actual US soft-book quotes. Best means highest expected value under the contemporaneous reference probability.
- CLV is closing sharp fair probability minus entry sharp fair probability, adjusted to the entry line. Close EV is closing fair probability divided by the entry price, minus one. Closing prices never determine entry.
- Fatigue uses the union of staged schedules and only strictly earlier dates. road_b2b means the visiting team played the previous day; its spread bet is skipped if the home team is also on a back-to-back. home_rested means the home team has at least two full days off and more rest than the visitor. road_tired means only the visitor is on a back-to-back, 3-in-4, or 4-in-6.
- Total deciles are fixed per sport from early totals in seasons through 2023. NFL key-number tests use the exact consensus line and execute at that same line.
- Multiple-testing correction uses the larger of the game-clustered and date-clustered two-sided p-values. Seasonal figures embedded in all-history ledger rows are descriptive; selected seasonal tests are separately logged.
- Promotion requires a preregistered primary hypothesis and passage in both correction families. Every row is also checked against the statistical bar.

## Primary hypotheses

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 forward / ALL / Spread / rest_diff_3 / early / all_best | 126 | 93 | +14.1% | $17.73 | +1.43 / +1.41 | +0.74 | -1.0% | +12.3% | +11.2% | 0.4888 / 0.9776 | 0.7992 / 1 |
| P02 forward / ALL / Spread / rest_diff_2 / early / all_best | 597 | 294 | +3.5% | $20.60 | +0.80 / +0.82 | +0.72 | -1.3% | +3.1% | +2.6% | 0.6327 / 1 | 0.964 / 1 |
| P03 forward / ALL / Total / road_b2b / early / all_best | 1070 | 361 | +0.6% | $6.47 | +0.21 / +0.21 | -0.20 | -3.1% | +0.5% | -0.0% | 0.8354 / 1 | 0.9993 / 1 |
| P04 forward / ALL / Total / sharp:prob3 / delayed / all_best | 341 | 206 | -5.0% | -$17.03 | -0.96 / -0.95 | +0.28 | -1.6% | -5.3% | -6.1% | 0.6327 / 1 | 0.9438 / 1 |
| P05 forward / ALL / Total / consensus:line1 / delayed / all_best | 824 | 310 | -1.8% | -$14.92 | -0.54 / -0.53 | -0.56 | -3.0% | -2.0% | -2.5% | 0.7129 / 1 | 0.964 / 1 |
| P06 forward / ALL / Spread / sharp:prob3 / delayed / all_best | 177 | 119 | -12.2% | -$21.56 | -1.68 / -1.62 | -0.56 | -2.5% | -12.9% | -13.5% | 0.4888 / 0.6529 | 0.769 / 1 |

### Primary CLV diagnostics

| Test | Bets | CLV (pp) | t game / date | Full BH q | Full Bonferroni |
|---|---:|---:|---:|---:|---:|
| forward / ALL / Spread / rest_diff_2 / early / all_best CLV | 389 | +0.72 | +3.28 / +3.24 | 0.6314 | 1 |
| forward / ALL / Spread / rest_diff_3 / early / all_best CLV | 89 | +0.74 | +2.02 / +1.89 | 0.699 | 1 |
| forward / ALL / Total / road_b2b / early / all_best CLV | 658 | -0.20 | -0.94 / -0.89 | 0.9608 | 1 |
| forward / ALL / Spread / sharp:prob3 / delayed / all_best CLV | 110 | -0.56 | -0.97 / -1.02 | 0.9297 | 1 |
| forward / ALL / Total / sharp:prob3 / delayed / all_best CLV | 233 | +0.28 | +1.17 / +1.12 | 0.8869 | 1 |
| forward / ALL / Total / consensus:line1 / delayed / all_best CLV | 454 | -0.56 | -2.12 / -1.86 | 0.699 | 1 |

## Track 1 — NBA and NHL rest and fatigue

Forward tests with positive ROI: 87/150; positive CLV: 93/150. Tests overlap substantially.

### Forward 2024–2026: execution comparison

Cells show net ROI (bets), followed by CLV in percentage points.

| Sport | Market | Signal | All books best | Pinnacle / low-vig | US soft median | US soft best |
|---|---|---|---:|---:|---:|---:|
| NBA | Spread | rest_diff_2 | +10.1% (n=198); +0.80 | +7.4% (n=96); +0.29 | +7.6% (n=186); +0.79 | +8.3% (n=186); +0.78 |
| NHL | Spread | rest_diff_2 | +0.2% (n=399); +0.70 | +5.5% (n=101); -0.14 | -1.7% (n=399); +0.70 | -0.0% (n=399); +0.70 |
| ALL | Spread | rest_diff_2 | +3.5% (n=597); +0.72 | +6.4% (n=197); +0.05 | +1.3% (n=585); +0.72 | +2.6% (n=585); +0.72 |
| NBA | Total Under | rest_diff_3 | +5.2% (n=31); -0.18 | -3.0% (n=16); +0.95 | +4.6% (n=31); -0.17 | +4.7% (n=31); -0.18 |
| NHL | Total Under | rest_diff_3 | -7.6% (n=95); -0.64 | -5.8% (n=37); -0.67 | -11.6% (n=95); -0.62 | -7.8% (n=95); -0.64 |
| NBA | Spread | rest_diff_3 | +2.5% (n=31); -0.10 | +9.4% (n=16); -0.58 | -1.1% (n=31); -0.10 | +2.0% (n=31); -0.10 |
| NHL | Spread | rest_diff_3 | +17.8% (n=95); +0.91 | +2.3% (n=28); +0.61 | +15.5% (n=95); +0.92 | +17.5% (n=95); +0.91 |
| ALL | Spread | rest_diff_3 | +14.1% (n=126); +0.74 | +4.9% (n=44); +0.25 | +11.4% (n=126); +0.74 | +13.6% (n=126); +0.74 |
| NBA | Spread | road_b2b | +2.9% (n=299); +1.55 | +6.2% (n=140); +1.60 | +2.5% (n=289); +1.55 | +3.3% (n=289); +1.54 |
| NHL | Spread | road_b2b | +2.1% (n=499); +0.63 | -28.7% (n=17); +0.62 | +0.2% (n=499); +0.63 | +2.1% (n=499); +0.63 |
| ALL | Spread | road_b2b | +2.4% (n=798); +0.90 | +2.4% (n=157); +1.46 | +1.0% (n=788); +0.90 | +2.5% (n=788); +0.90 |
| NBA | Total Under | both_tired | -2.1% (n=454); -0.15 | -1.8% (n=204); +0.33 | -3.5% (n=437); -0.15 | -3.4% (n=437); -0.15 |
| NHL | Total Under | both_tired | +7.2% (n=401); -0.61 | +2.3% (n=120); -0.16 | +5.3% (n=401); -0.60 | +6.8% (n=401); -0.61 |
| ALL | Total Under | both_tired | +2.3% (n=855); -0.40 | — | — | — |
| NBA | Total Under | road_3in4 | -2.5% (n=627); +0.34 | -1.0% (n=294); +0.35 | -3.1% (n=595); +0.35 | -2.7% (n=595); +0.34 |
| NHL | Total Under | road_3in4 | -2.4% (n=685); -0.43 | -1.4% (n=238); +0.12 | -3.6% (n=685); -0.42 | -3.0% (n=685); -0.43 |
| NBA | Total Under | road_b2b | -0.1% (n=412); +0.94 | -1.2% (n=187); +0.96 | -0.4% (n=395); +0.95 | -0.3% (n=395); +0.94 |
| NHL | Total Under | road_b2b | +1.0% (n=658); -0.69 | -3.3% (n=70); -0.64 | -0.3% (n=658); -0.68 | +0.8% (n=658); -0.69 |
| ALL | Total Under | road_b2b | +0.6% (n=1070); -0.20 | -1.7% (n=257); +0.36 | -0.3% (n=1053); -0.19 | +0.4% (n=1053); -0.20 |
| NBA | Spread | altitude_b2b | -9.5% (n=16); +1.79 | +21.5% (n=8); +4.16 | -16.9% (n=16); +1.79 | -9.9% (n=16); +1.79 |
| NHL | Spread | altitude_b2b | +35.6% (n=32); +2.39 | — (n=0); — | +31.5% (n=32); +2.39 | +35.6% (n=32); +2.39 |
| ALL | Spread | altitude_b2b | +20.6% (n=48); +2.22 | — | — | — |
| NBA | Spread | road_b2b_3in4 | +5.2% (n=213); +2.45 | +14.0% (n=104); +2.90 | +5.5% (n=203); +2.46 | +6.0% (n=203); +2.45 |
| NHL | Spread | road_b2b_3in4 | +2.2% (n=308); +0.48 | -9.8% (n=9); +0.17 | +0.2% (n=308); +0.48 | +2.2% (n=308); +0.48 |
| ALL | Spread | road_b2b_3in4 | +3.4% (n=521); +1.13 | — | — | — |
| NBA | Spread | road_rested_2 | +7.7% (n=83); +1.08 | +7.4% (n=40); +0.14 | +5.1% (n=77); +1.05 | +5.3% (n=77); +1.04 |
| NHL | Spread | road_rested_2 | +3.2% (n=109); +1.82 | +9.8% (n=33); +0.36 | +1.8% (n=109); +1.82 | +3.1% (n=109); +1.82 |
| NBA | Total Under | any_road_tired | -2.3% (n=964); +0.16 | -1.1% (n=439); +0.54 | -3.2% (n=926); +0.17 | -2.9% (n=926); +0.16 |
| NHL | Total Under | any_road_tired | +0.8% (n=1092); -0.49 | -0.7% (n=399); -0.07 | -0.8% (n=1092); -0.48 | +0.4% (n=1092); -0.49 |
| NBA | Total Under | road_4in6 | -3.8% (n=710); -0.18 | -2.7% (n=325); +0.58 | -5.0% (n=676); -0.17 | -4.6% (n=676); -0.18 |
| NHL | Total Under | road_4in6 | +3.7% (n=654); -0.43 | +0.6% (n=281); +0.13 | +2.0% (n=654); -0.41 | +3.4% (n=654); -0.43 |
| NBA | Spread | home_rested | -0.8% (n=359); +0.59 | -2.4% (n=165); +0.36 | -2.3% (n=341); +0.60 | -1.9% (n=341); +0.59 |
| NHL | Spread | home_rested | +1.8% (n=631); -0.32 | +6.2% (n=266); -0.50 | -0.4% (n=631); -0.32 | +1.4% (n=631); -0.32 |
| ALL | Spread | home_rested | +0.8% (n=990); -0.06 | — | — | — |
| NBA | Spread | road_tired | +3.0% (n=510); +0.81 | +4.0% (n=232); +0.97 | +1.9% (n=489); +0.81 | +3.1% (n=489); +0.81 |
| NHL | Spread | road_tired | +0.5% (n=690); +0.08 | -5.0% (n=162); -0.37 | -1.8% (n=689); +0.08 | -0.0% (n=689); +0.08 |
| ALL | Spread | road_tired | +1.5% (n=1200); +0.33 | — | — | — |
| NBA | Total Under | road_b2b_3in4 | +2.4% (n=299); +0.94 | +0.1% (n=142); +1.30 | +2.3% (n=282); +0.95 | +2.4% (n=282); +0.95 |
| NHL | Total Under | road_b2b_3in4 | -0.4% (n=421); -0.66 | +2.8% (n=41); -0.23 | -1.3% (n=421); -0.65 | -0.7% (n=421); -0.66 |
| ALL | Total Under | any_road_tired | -0.7% (n=2056); -0.24 | — | — | — |
| NBA | Total Under | altitude_b2b | -28.3% (n=24); +1.24 | +35.1% (n=10); -1.28 | -28.4% (n=24); +1.24 | -28.3% (n=24); +1.24 |
| NHL | Total Under | altitude_b2b | -21.6% (n=37); -2.28 | -52.6% (n=8); -0.21 | -20.9% (n=37); -2.27 | -21.7% (n=37); -2.28 |

### All history 2021–2026: execution comparison

Cells show net ROI (bets), followed by CLV in percentage points.

| Sport | Market | Signal | All books best | Pinnacle / low-vig | US soft median | US soft best |
|---|---|---|---:|---:|---:|---:|
| NBA | Spread | rest_diff_2 | +10.4% (n=470); +0.30 | +10.0% (n=367); +0.13 | +8.0% (n=458); +0.30 | +8.7% (n=458); +0.29 |
| NHL | Spread | rest_diff_2 | +6.6% (n=814); +0.36 | +9.0% (n=501); +0.06 | +4.2% (n=811); +0.36 | +5.8% (n=811); +0.36 |
| ALL | Spread | rest_diff_2 | +8.0% (n=1284); +0.34 | +9.4% (n=868); +0.09 | +5.6% (n=1269); +0.34 | +6.9% (n=1269); +0.33 |
| NBA | Total Under | rest_diff_3 | -12.8% (n=82); -0.60 | -19.0% (n=67); -0.46 | -13.8% (n=82); -0.59 | -13.8% (n=82); -0.60 |
| NHL | Total Under | rest_diff_3 | -8.1% (n=232); -0.19 | -9.3% (n=167); -0.10 | -10.8% (n=232); -0.18 | -8.6% (n=232); -0.19 |
| NBA | Spread | rest_diff_3 | +9.1% (n=82); -0.23 | +12.2% (n=67); -0.32 | +6.2% (n=82); -0.23 | +7.3% (n=82); -0.23 |
| NHL | Spread | rest_diff_3 | +15.7% (n=232); +0.26 | +9.6% (n=156); +0.09 | +13.2% (n=232); +0.26 | +14.9% (n=232); +0.26 |
| ALL | Spread | rest_diff_3 | +14.0% (n=314); +0.15 | +10.4% (n=223); -0.03 | +11.4% (n=314); +0.15 | +12.9% (n=314); +0.15 |
| NBA | Spread | road_b2b | -1.3% (n=659); +0.79 | -2.1% (n=496); +0.63 | -2.8% (n=649); +0.79 | -2.0% (n=649); +0.78 |
| NHL | Spread | road_b2b | +5.4% (n=891); +0.46 | +6.0% (n=383); +0.27 | +3.1% (n=890); +0.46 | +5.0% (n=890); +0.46 |
| ALL | Spread | road_b2b | +2.5% (n=1550); +0.59 | +1.4% (n=879); +0.46 | +0.6% (n=1539); +0.60 | +2.0% (n=1539); +0.59 |
| NBA | Total Under | both_tired | -1.0% (n=874); -0.03 | -0.4% (n=618); +0.09 | -2.8% (n=856); -0.03 | -2.5% (n=856); -0.03 |
| NHL | Total Under | both_tired | +1.8% (n=688); -0.38 | -3.3% (n=402); -0.17 | -0.4% (n=688); -0.38 | +1.2% (n=688); -0.38 |
| ALL | Total Under | both_tired | +0.2% (n=1562); -0.20 | — | — | — |
| NBA | Total Under | road_3in4 | -3.1% (n=1285); +0.26 | -3.2% (n=946); +0.23 | -4.4% (n=1252); +0.26 | -3.7% (n=1252); +0.26 |
| NHL | Total Under | road_3in4 | -1.5% (n=1206); -0.25 | -2.0% (n=751); -0.02 | -3.6% (n=1206); -0.25 | -2.3% (n=1206); -0.25 |
| NBA | Total Under | road_b2b | -1.4% (n=871); +0.61 | -2.1% (n=642); +0.55 | -2.8% (n=854); +0.62 | -2.2% (n=854); +0.61 |
| NHL | Total Under | road_b2b | -0.1% (n=1157); -0.44 | -3.1% (n=548); -0.31 | -1.6% (n=1157); -0.44 | -0.7% (n=1157); -0.44 |
| ALL | Total Under | road_b2b | -0.7% (n=2028); -0.02 | -2.6% (n=1190); +0.12 | -2.1% (n=2011); -0.01 | -1.3% (n=2011); -0.02 |
| NBA | Spread | altitude_b2b | +7.2% (n=37); +1.42 | +21.4% (n=29); +1.82 | +3.2% (n=37); +1.43 | +5.9% (n=37); +1.41 |
| NHL | Spread | altitude_b2b | +45.7% (n=41); +1.85 | +76.0% (n=9); +0.35 | +41.4% (n=41); +1.85 | +45.7% (n=41); +1.85 |
| ALL | Spread | altitude_b2b | +27.5% (n=78); +1.65 | — | — | — |
| NBA | Spread | road_b2b_3in4 | +1.0% (n=483); +1.17 | +2.2% (n=372); +1.00 | -0.4% (n=473); +1.17 | +0.3% (n=473); +1.16 |
| NHL | Spread | road_b2b_3in4 | +6.2% (n=551); +0.42 | +8.7% (n=239); +0.30 | +3.8% (n=550); +0.42 | +5.8% (n=550); +0.42 |
| ALL | Spread | road_b2b_3in4 | +3.8% (n=1034); +0.75 | — | — | — |
| NBA | Spread | road_rested_2 | +6.0% (n=189); +0.67 | +5.8% (n=145); +0.43 | +3.2% (n=183); +0.66 | +4.4% (n=183); +0.66 |
| NHL | Spread | road_rested_2 | +14.9% (n=238); +0.85 | +16.2% (n=156); +0.20 | +12.3% (n=237); +0.85 | +14.0% (n=237); +0.85 |
| NBA | Total Under | any_road_tired | -1.7% (n=1971); +0.23 | -1.4% (n=1433); +0.32 | -3.2% (n=1932); +0.24 | -2.6% (n=1932); +0.23 |
| NHL | Total Under | any_road_tired | -0.6% (n=1917); -0.30 | -2.6% (n=1203); -0.13 | -2.4% (n=1917); -0.29 | -1.3% (n=1917); -0.30 |
| NBA | Total Under | road_4in6 | -2.5% (n=1461); +0.10 | -1.9% (n=1066); +0.32 | -4.2% (n=1427); +0.11 | -3.4% (n=1427); +0.10 |
| NHL | Total Under | road_4in6 | -0.3% (n=1158); -0.25 | -3.6% (n=779); -0.02 | -2.1% (n=1158); -0.25 | -0.9% (n=1158); -0.25 |
| NBA | Spread | home_rested | -2.0% (n=751); +0.30 | -3.2% (n=555); +0.18 | -3.8% (n=733); +0.30 | -3.5% (n=733); +0.30 |
| NHL | Spread | home_rested | +1.3% (n=1143); -0.11 | +1.9% (n=769); -0.09 | -1.2% (n=1137); -0.11 | +0.4% (n=1137); -0.11 |
| ALL | Spread | home_rested | -0.0% (n=1894); +0.04 | — | — | — |
| NBA | Spread | road_tired | +1.6% (n=1097); +0.37 | +1.0% (n=812); +0.31 | -0.5% (n=1076); +0.38 | +0.7% (n=1076); +0.37 |
| NHL | Spread | road_tired | +2.1% (n=1228); +0.14 | +0.7% (n=677); +0.07 | -0.6% (n=1222); +0.14 | +1.1% (n=1222); +0.14 |
| ALL | Spread | road_tired | +1.9% (n=2325); +0.24 | — | — | — |
| NBA | Total Under | road_b2b_3in4 | -2.7% (n=642); +0.67 | -4.9% (n=483); +0.69 | -4.0% (n=625); +0.67 | -3.2% (n=625); +0.67 |
| NHL | Total Under | road_b2b_3in4 | -0.7% (n=750); -0.43 | -2.6% (n=362); -0.19 | -2.3% (n=750); -0.42 | -1.4% (n=750); -0.43 |
| ALL | Total Under | any_road_tired | -1.2% (n=3888); -0.05 | — | — | — |
| NBA | Total Under | altitude_b2b | -16.8% (n=51); +1.76 | +4.9% (n=37); +1.52 | -17.5% (n=51); +1.77 | -17.5% (n=51); +1.76 |
| NHL | Total Under | altitude_b2b | -9.0% (n=47); -1.93 | -2.7% (n=18); -0.61 | -9.0% (n=47); -1.91 | -9.6% (n=47); -1.93 |

### Forward best-available-price inference

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / NBA / Spread / rest_diff_2 / early / all_best | 198 | 136 | +10.1% | $19.96 | +1.50 / +1.54 | +0.80 | -0.6% | +9.6% | +8.9% | — / — | 0.7992 / 1 |
| forward / NHL / Spread / rest_diff_2 / early / all_best | 399 | 232 | +0.2% | $0.64 | +0.03 / +0.03 | +0.70 | -1.6% | -0.4% | -0.8% | — / — | 1 / 1 |
| P02 forward / ALL / Spread / rest_diff_2 / early / all_best | 597 | 294 | +3.5% | $20.60 | +0.80 / +0.82 | +0.72 | -1.3% | +3.1% | +2.6% | 0.6327 / 1 | 0.964 / 1 |
| forward / NBA / Spread / rest_diff_3 / early / all_best | 31 | 23 | +2.5% | $0.78 | +0.15 / +0.16 | -0.10 | -2.8% | -0.7% | -3.7% | — / — | 1 / 1 |
| forward / NHL / Spread / rest_diff_3 / early / all_best | 95 | 71 | +17.8% | $16.95 | +1.51 / +1.46 | +0.91 | -0.6% | +15.5% | +14.1% | — / — | 0.7992 / 1 |
| P01 forward / ALL / Spread / rest_diff_3 / early / all_best | 126 | 93 | +14.1% | $17.73 | +1.43 / +1.41 | +0.74 | -1.0% | +12.3% | +11.2% | 0.4888 / 0.9776 | 0.7992 / 1 |
| forward / NBA / Spread / road_b2b / early / all_best | 299 | 188 | +2.9% | $8.61 | +0.53 / +0.51 | +1.55 | +0.8% | +2.6% | +1.7% | — / — | 0.9744 / 1 |
| forward / NHL / Spread / road_b2b / early / all_best | 499 | 273 | +2.1% | $10.46 | +0.42 / +0.40 | +0.63 | -1.5% | +1.6% | +1.0% | — / — | 0.9885 / 1 |
| forward / ALL / Spread / road_b2b / early / all_best | 798 | 341 | +2.4% | $19.07 | +0.64 / +0.63 | +0.90 | -0.8% | +2.1% | +1.7% | — / — | 0.964 / 1 |
| forward / NBA / Total / both_tired / early / all_best | 454 | 210 | -2.1% | -$9.73 | -0.48 / -0.48 | -0.15 | -3.4% | -2.4% | -3.2% | — / — | 0.9811 / 1 |
| forward / NHL / Total / both_tired / early / all_best | 401 | 190 | +7.2% | $29.05 | +1.53 / +1.55 | -0.61 | -3.7% | +7.0% | +6.1% | — / — | 0.7962 / 1 |
| forward / ALL / Total / both_tired / early / all_best | 855 | 312 | +2.3% | $19.32 | +0.69 / +0.70 | -0.40 | -3.6% | +2.1% | +1.7% | — / — | 0.964 / 1 |
| forward / NBA / Total / road_3in4 / early / all_best | 627 | 241 | -2.5% | -$15.90 | -0.66 / -0.67 | +0.34 | -2.4% | -2.7% | -3.3% | — / — | 0.964 / 1 |
| forward / NHL / Total / road_3in4 / early / all_best | 685 | 265 | -2.4% | -$16.54 | -0.67 / -0.68 | -0.43 | -3.1% | -2.6% | -3.1% | — / — | 0.964 / 1 |
| forward / NBA / Total / road_b2b / early / all_best | 412 | 207 | -0.1% | -$0.25 | -0.01 / -0.01 | +0.94 | -1.1% | -0.3% | -0.7% | — / — | 1 / 1 |
| forward / NHL / Total / road_b2b / early / all_best | 658 | 293 | +1.0% | $6.72 | +0.28 / +0.26 | -0.69 | -4.0% | +0.8% | +0.1% | — / — | 0.9952 / 1 |
| P03 forward / ALL / Total / road_b2b / early / all_best | 1070 | 361 | +0.6% | $6.47 | +0.21 / +0.21 | -0.20 | -3.1% | +0.5% | -0.0% | 0.8354 / 1 | 0.9993 / 1 |
| forward / NBA / Spread / altitude_b2b / early / all_best | 16 | 16 | -9.5% | -$1.52 | -0.40 / -0.40 | +1.79 | +1.3% | -16.7% | -16.7% | — / — | 0.9888 / 1 |
| forward / NHL / Spread / altitude_b2b / early / all_best | 32 | 32 | +35.6% | $11.40 | +1.81 / +1.81 | +2.39 | +3.1% | +30.5% | +30.5% | — / — | 0.7419 / 1 |
| forward / ALL / Spread / altitude_b2b / early / all_best | 48 | 47 | +20.6% | $9.88 | +1.33 / +1.34 | +2.22 | +2.6% | +16.9% | +16.9% | — / — | 0.7992 / 1 |
| forward / NBA / Spread / road_b2b_3in4 / early / all_best | 213 | 145 | +5.2% | $11.17 | +0.81 / +0.80 | +2.45 | +2.7% | +4.8% | +4.0% | — / — | 0.964 / 1 |
| forward / NHL / Spread / road_b2b_3in4 / early / all_best | 308 | 199 | +2.2% | $6.69 | +0.34 / +0.32 | +0.48 | -2.0% | +1.4% | +0.4% | — / — | 0.9944 / 1 |
| forward / ALL / Spread / road_b2b_3in4 / early / all_best | 521 | 281 | +3.4% | $17.86 | +0.74 / +0.71 | +1.13 | -0.4% | +3.0% | +2.4% | — / — | 0.964 / 1 |
| forward / NBA / Spread / home_rested / early / all_best | 359 | 217 | -0.8% | -$2.95 | -0.16 / -0.17 | +0.59 | -1.5% | -1.1% | -1.6% | — / — | 1 / 1 |
| forward / NHL / Spread / home_rested / early / all_best | 631 | 290 | +1.8% | $11.28 | +0.41 / +0.41 | -0.32 | -3.5% | +1.4% | +1.0% | — / — | 0.9885 / 1 |
| forward / ALL / Spread / home_rested / early / all_best | 990 | 373 | +0.8% | $8.33 | +0.25 / +0.25 | -0.06 | -2.9% | +0.6% | +0.3% | — / — | 0.9952 / 1 |
| forward / NBA / Spread / road_tired / early / all_best | 510 | 253 | +3.0% | $15.20 | +0.71 / +0.73 | +0.81 | -1.0% | +2.8% | +2.3% | — / — | 0.964 / 1 |
| forward / NHL / Spread / road_tired / early / all_best | 690 | 315 | +0.5% | $3.31 | +0.11 / +0.12 | +0.08 | -2.7% | +0.1% | -0.3% | — / — | 1 / 1 |
| forward / ALL / Spread / road_tired / early / all_best | 1200 | 389 | +1.5% | $18.51 | +0.51 / +0.54 | +0.33 | -2.1% | +1.3% | +1.1% | — / — | 0.974 / 1 |
| forward / NBA / Total / road_b2b_3in4 / early / all_best | 299 | 161 | +2.4% | $7.13 | +0.43 / +0.46 | +0.94 | -1.1% | +2.1% | +1.5% | — / — | 0.9885 / 1 |
| forward / NHL / Total / road_b2b_3in4 / early / all_best | 421 | 215 | -0.4% | -$1.75 | -0.09 / -0.09 | -0.66 | -4.2% | -0.7% | -1.5% | — / — | 1 / 1 |
| forward / NBA / Total / any_road_tired / early / all_best | 964 | 284 | -2.3% | -$22.01 | -0.74 / -0.75 | +0.16 | -2.6% | -2.4% | -2.9% | — / — | 0.964 / 1 |
| forward / NHL / Total / any_road_tired / early / all_best | 1092 | 351 | +0.8% | $8.47 | +0.27 / +0.26 | -0.49 | -3.0% | +0.7% | +0.2% | — / — | 0.9952 / 1 |
| forward / ALL / Total / any_road_tired / early / all_best | 2056 | 414 | -0.7% | -$13.54 | -0.31 / -0.31 | -0.24 | -2.9% | -0.7% | -1.0% | — / — | 0.9944 / 1 |
| forward / NBA / Total / rest_diff_3 / early / all_best | 31 | 23 | +5.2% | $1.62 | +0.30 / +0.35 | -0.18 | -2.5% | +2.1% | -0.7% | — / — | 0.9952 / 1 |
| forward / NHL / Total / rest_diff_3 / early / all_best | 95 | 71 | -7.6% | -$7.22 | -0.79 / -0.76 | -0.64 | -2.2% | -8.9% | -10.0% | — / — | 0.964 / 1 |
| forward / NBA / Total / altitude_b2b / early / all_best | 24 | 24 | -28.3% | -$6.78 | -1.46 / -1.46 | +1.24 | -0.9% | -33.9% | -33.9% | — / — | 0.7992 / 1 |
| forward / NHL / Total / altitude_b2b / early / all_best | 37 | 37 | -21.6% | -$8.00 | -1.36 / -1.36 | -2.28 | -6.9% | -25.4% | -25.4% | — / — | 0.7992 / 1 |
| forward / NBA / Total / road_4in6 / early / all_best | 710 | 241 | -3.8% | -$27.10 | -1.06 / -1.03 | -0.18 | -3.2% | -4.0% | -4.5% | — / — | 0.9234 / 1 |
| forward / NHL / Total / road_4in6 / early / all_best | 654 | 256 | +3.7% | $23.98 | +0.99 / +0.99 | -0.43 | -2.8% | +3.5% | +3.0% | — / — | 0.9234 / 1 |
| forward / NBA / Spread / road_rested_2 / early / all_best | 83 | 69 | +7.7% | $6.42 | +0.74 / +0.76 | +1.08 | +0.2% | +6.6% | +4.5% | — / — | 0.964 / 1 |
| forward / NHL / Spread / road_rested_2 / early / all_best | 109 | 86 | +3.2% | $3.50 | +0.35 / +0.34 | +1.82 | +0.6% | +1.0% | +0.7% | — / — | 0.9944 / 1 |

## Track 2 — Contrarian fade of extreme early-to-mid moves

Forward tests with positive ROI: 30/176; positive CLV: 47/176.

### Forward 2024–2026: pooled

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / ALL / Spread / consensus:prob3 / delayed / all_best | 374 | 217 | -6.8% | -$25.47 | -1.38 / -1.44 | -0.63 | -3.1% | -7.4% | -7.9% | — / — | 0.7992 / 1 |
| forward / ALL / Total / consensus:prob4 / delayed / all_best | 336 | 201 | -7.3% | -$24.46 | -1.39 / -1.39 | -0.80 | -2.8% | -7.7% | -8.5% | — / — | 0.7992 / 1 |
| forward / ALL / Total / consensus:line1.5 / delayed / soft_median | 362 | 197 | -9.5% | -$34.29 | -1.89 / -1.86 | -0.70 | -5.8% | -9.8% | -10.6% | — / — | 0.699 / 1 |
| forward / ALL / Spread / sharp:line1 / delayed / all_best | 202 | 129 | -16.3% | -$32.96 | -2.43 / -2.42 | -1.05 | -3.5% | -16.9% | -17.6% | — / — | 0.6468 / 1 |
| forward / ALL / Total / consensus:prob5 / delayed / all_best | 211 | 142 | -2.1% | -$4.41 | -0.32 / -0.33 | -0.39 | -2.0% | -2.7% | -3.4% | — / — | 0.9944 / 1 |
| forward / ALL / Total / consensus:line2 / delayed / soft_median | 264 | 159 | -4.2% | -$10.98 | -0.71 / -0.73 | -1.02 | -6.4% | -4.5% | -5.3% | — / — | 0.964 / 1 |
| P06 forward / ALL / Spread / sharp:prob3 / delayed / all_best | 177 | 119 | -12.2% | -$21.56 | -1.68 / -1.62 | -0.56 | -2.5% | -12.9% | -13.5% | 0.4888 / 0.6529 | 0.769 / 1 |
| forward / ALL / Total / sharp:line1 / delayed / soft_median | 372 | 190 | -6.2% | -$23.22 | -1.26 / -1.22 | +0.47 | -4.0% | -6.5% | -7.3% | — / — | 0.8334 / 1 |
| forward / ALL / Total / consensus:prob4 / delayed / soft_median | 335 | 200 | -10.2% | -$34.17 | -1.97 / -1.96 | -0.79 | -5.6% | -10.5% | -11.4% | — / — | 0.6623 / 1 |
| forward / ALL / Total / consensus:prob3 / delayed / all_best | 551 | 280 | -6.7% | -$36.95 | -1.64 / -1.64 | -0.48 | -2.4% | -6.9% | -7.6% | — / — | 0.7614 / 1 |
| forward / ALL / Total / sharp:line1.5 / delayed / all_best | 194 | 116 | -3.6% | -$6.94 | -0.51 / -0.50 | +0.33 | -1.3% | -4.1% | -5.1% | — / — | 0.9759 / 1 |
| forward / ALL / Total / consensus:prob5 / delayed / soft_median | 210 | 141 | -4.7% | -$9.79 | -0.71 / -0.74 | -0.37 | -4.5% | -5.2% | -6.0% | — / — | 0.964 / 1 |
| forward / ALL / Total / sharp:line1 / delayed / all_best | 378 | 191 | -3.7% | -$13.99 | -0.74 / -0.71 | +0.46 | -1.1% | -4.0% | -4.8% | — / — | 0.964 / 1 |
| forward / ALL / Total / sharp:line2 / delayed / all_best | 123 | 89 | -0.5% | -$0.63 | -0.06 / -0.06 | +0.08 | -1.6% | -1.4% | -2.1% | — / — | 1 / 1 |
| forward / ALL / Total / sharp:line1.5 / delayed / soft_median | 192 | 115 | -6.4% | -$12.30 | -0.93 / -0.92 | +0.34 | -4.1% | -6.9% | -7.9% | — / — | 0.9597 / 1 |
| P04 forward / ALL / Total / sharp:prob3 / delayed / all_best | 341 | 206 | -5.0% | -$17.03 | -0.96 / -0.95 | +0.28 | -1.6% | -5.3% | -6.1% | 0.6327 / 1 | 0.9438 / 1 |
| forward / ALL / Total / sharp:prob3 / delayed / soft_median | 340 | 205 | -7.9% | -$26.97 | -1.54 / -1.54 | +0.29 | -4.9% | -8.3% | -9.1% | — / — | 0.7962 / 1 |
| forward / ALL / Total / sharp:line2 / delayed / soft_median | 123 | 89 | -2.0% | -$2.50 | -0.23 / -0.24 | +0.09 | -4.5% | -2.8% | -3.6% | — / — | 0.9952 / 1 |
| forward / ALL / Spread / consensus:line1 / delayed / all_best | 499 | 274 | -5.2% | -$26.02 | -1.21 / -1.21 | -0.69 | -3.2% | -5.7% | -6.2% | — / — | 0.8334 / 1 |
| forward / ALL / Spread / sharp:line2 / delayed / all_best | 73 | 57 | -23.8% | -$17.35 | -2.19 / -2.14 | -1.51 | -3.9% | -25.5% | -27.0% | — / — | 0.6495 / 1 |
| forward / ALL / Total / consensus:line2 / delayed / all_best | 264 | 159 | -2.5% | -$6.48 | -0.41 / -0.42 | -1.03 | -3.8% | -2.9% | -3.5% | — / — | 0.9885 / 1 |
| forward / ALL / Spread / sharp:line1.5 / delayed / soft_median | 109 | 76 | -21.4% | -$23.37 | -2.41 / -2.32 | -1.40 | -7.1% | -22.5% | -23.6% | — / — | 0.6495 / 1 |
| forward / ALL / Total / sharp:prob4 / delayed / soft_median | 203 | 137 | -6.6% | -$13.46 | -0.99 / -0.98 | +0.03 | -5.4% | -7.2% | -8.6% | — / — | 0.9273 / 1 |
| P05 forward / ALL / Total / consensus:line1 / delayed / all_best | 824 | 310 | -1.8% | -$14.92 | -0.54 / -0.53 | -0.56 | -3.0% | -2.0% | -2.5% | 0.7129 / 1 | 0.964 / 1 |
| forward / ALL / Spread / sharp:prob3 / delayed / soft_median | 174 | 118 | -16.6% | -$28.96 | -2.33 / -2.24 | -0.54 | -6.0% | -17.3% | -18.1% | — / — | 0.6495 / 1 |
| forward / ALL / Total / consensus:prob3 / delayed / soft_median | 549 | 278 | -9.5% | -$51.94 | -2.35 / -2.33 | -0.47 | -5.1% | -9.7% | -10.4% | — / — | 0.6468 / 1 |
| forward / ALL / Spread / sharp:line2 / delayed / soft_median | 69 | 54 | -25.7% | -$17.75 | -2.34 / -2.36 | -1.53 | -6.9% | -27.5% | -29.2% | — / — | 0.6495 / 1 |
| forward / ALL / Total / sharp:prob5 / delayed / soft_median | 124 | 91 | -3.5% | -$4.31 | -0.40 / -0.43 | +0.25 | -4.5% | -4.4% | -5.1% | — / — | 0.9885 / 1 |
| forward / ALL / Spread / consensus:line1 / delayed / soft_median | 492 | 272 | -6.8% | -$33.43 | -1.59 / -1.57 | -0.68 | -5.6% | -7.2% | -8.0% | — / — | 0.7699 / 1 |
| forward / ALL / Spread / consensus:prob4 / delayed / all_best | 241 | 163 | -8.2% | -$19.86 | -1.34 / -1.45 | -0.98 | -3.7% | -9.2% | -9.6% | — / — | 0.7992 / 1 |
| forward / ALL / Spread / sharp:prob4 / delayed / all_best | 112 | 80 | -18.2% | -$20.34 | -2.01 / -2.08 | -1.32 | -3.6% | -19.2% | -20.2% | — / — | 0.6495 / 1 |
| forward / ALL / Total / sharp:prob4 / delayed / all_best | 203 | 137 | -4.2% | -$8.58 | -0.63 / -0.61 | +0.03 | -2.0% | -4.8% | -6.1% | — / — | 0.964 / 1 |
| forward / ALL / Spread / consensus:line1.5 / delayed / all_best | 269 | 189 | -5.6% | -$15.00 | -0.95 / -0.94 | -1.08 | -3.9% | -6.4% | -7.0% | — / — | 0.9455 / 1 |
| forward / ALL / Spread / consensus:prob5 / delayed / all_best | 174 | 128 | -10.2% | -$17.83 | -1.41 / -1.48 | -1.65 | -5.0% | -11.6% | -11.6% | — / — | 0.7992 / 1 |
| forward / ALL / Spread / sharp:prob5 / delayed / all_best | 81 | 58 | -22.1% | -$17.90 | -2.09 / -2.09 | -1.87 | -4.8% | -23.6% | -25.0% | — / — | 0.6495 / 1 |
| forward / ALL / Total / sharp:prob5 / delayed / all_best | 124 | 91 | -2.3% | -$2.88 | -0.27 / -0.28 | +0.24 | -1.5% | -3.2% | -3.9% | — / — | 0.9952 / 1 |
| forward / ALL / Spread / consensus:line2 / delayed / all_best | 201 | 151 | -10.9% | -$21.96 | -1.61 / -1.59 | -1.09 | -4.0% | -12.1% | -12.5% | — / — | 0.769 / 1 |
| forward / ALL / Spread / sharp:line1 / delayed / soft_median | 196 | 125 | -20.8% | -$40.73 | -3.12 / -2.92 | -1.04 | -6.8% | -21.4% | -22.1% | — / — | 0.6468 / 1 |
| forward / ALL / Total / consensus:line1 / delayed / soft_median | 817 | 310 | -4.4% | -$35.98 | -1.32 / -1.29 | -0.55 | -5.5% | -4.6% | -5.1% | — / — | 0.7992 / 1 |
| forward / ALL / Spread / consensus:line1.5 / delayed / soft_median | 264 | 188 | -5.4% | -$14.32 | -0.93 / -0.92 | -1.08 | -6.2% | -6.2% | -6.9% | — / — | 0.9607 / 1 |
| forward / ALL / Spread / consensus:prob4 / delayed / soft_median | 239 | 163 | -10.1% | -$24.22 | -1.67 / -1.79 | -0.97 | -6.1% | -11.1% | -11.5% | — / — | 0.7584 / 1 |
| forward / ALL / Spread / sharp:prob4 / delayed / soft_median | 110 | 79 | -21.2% | -$23.33 | -2.37 / -2.40 | -1.31 | -6.7% | -22.3% | -23.2% | — / — | 0.6468 / 1 |
| forward / ALL / Spread / consensus:prob3 / delayed / soft_median | 371 | 217 | -9.0% | -$33.34 | -1.84 / -1.90 | -0.63 | -5.6% | -9.6% | -10.1% | — / — | 0.6995 / 1 |
| forward / ALL / Spread / sharp:line1.5 / delayed / all_best | 113 | 79 | -18.7% | -$21.08 | -2.10 / -2.10 | -1.39 | -3.9% | -19.7% | -20.7% | — / — | 0.6495 / 1 |
| forward / ALL / Total / consensus:line1.5 / delayed / all_best | 364 | 199 | -7.5% | -$27.33 | -1.49 / -1.46 | -0.71 | -3.2% | -7.8% | -8.7% | — / — | 0.7992 / 1 |
| forward / ALL / Spread / consensus:line2 / delayed / soft_median | 196 | 150 | -10.1% | -$19.73 | -1.48 / -1.46 | -1.09 | -6.2% | -11.2% | -11.6% | — / — | 0.7992 / 1 |
| forward / ALL / Spread / consensus:prob5 / delayed / soft_median | 172 | 128 | -11.3% | -$19.44 | -1.57 / -1.65 | -1.65 | -7.3% | -12.6% | -12.6% | — / — | 0.7699 / 1 |
| forward / ALL / Spread / sharp:prob5 / delayed / soft_median | 79 | 57 | -25.7% | -$20.28 | -2.45 / -2.49 | -1.86 | -8.1% | -27.3% | -28.7% | — / — | 0.6468 / 1 |

### All history 2020–2026: pooled

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all / ALL / Spread / consensus:prob3 / delayed / all_best | 677 | 396 | -0.8% | -$5.29 | -0.21 / -0.22 | -0.25 | -1.8% | -1.1% | -1.3% | — / — | 0.9993 / 1 |
| all / ALL / Total / consensus:prob4 / delayed / all_best | 571 | 339 | -3.5% | -$19.77 | -0.86 / -0.85 | -0.80 | -2.8% | -3.7% | -4.5% | — / — | 0.9608 / 1 |
| all / ALL / Total / consensus:line1.5 / delayed / soft_median | 657 | 359 | -6.5% | -$42.94 | -1.76 / -1.72 | -0.69 | -5.6% | -6.7% | -7.3% | — / — | 0.7424 / 1 |
| all / ALL / Spread / sharp:line1 / delayed / all_best | 453 | 296 | -1.5% | -$6.90 | -0.34 / -0.32 | -0.22 | -1.9% | -1.8% | -2.4% | — / — | 0.9944 / 1 |
| all / ALL / Total / consensus:prob5 / delayed / all_best | 330 | 217 | -0.5% | -$1.64 | -0.09 / -0.10 | -0.37 | -1.8% | -0.9% | -1.4% | — / — | 1 / 1 |
| all / ALL / Total / consensus:line2 / delayed / soft_median | 404 | 246 | -3.3% | -$13.44 | -0.70 / -0.72 | -0.81 | -5.6% | -3.6% | -4.3% | — / — | 0.964 / 1 |
| all / ALL / Spread / sharp:prob3 / delayed / all_best | 407 | 277 | +1.0% | $3.89 | +0.20 / +0.19 | +0.12 | -1.3% | +0.6% | +0.0% | — / — | 0.9993 / 1 |
| all / ALL / Total / sharp:line1 / delayed / soft_median | 923 | 463 | -7.5% | -$69.22 | -2.40 / -2.40 | -0.06 | -5.0% | -7.6% | -8.0% | — / — | 0.6468 / 1 |
| all / ALL / Total / consensus:prob4 / delayed / soft_median | 570 | 338 | -6.7% | -$38.24 | -1.70 / -1.65 | -0.80 | -5.6% | -6.9% | -7.8% | — / — | 0.7584 / 1 |
| all / ALL / Total / consensus:prob3 / delayed / all_best | 926 | 487 | -3.9% | -$35.92 | -1.23 / -1.20 | -0.53 | -2.4% | -4.0% | -4.5% | — / — | 0.8334 / 1 |
| all / ALL / Total / sharp:line1.5 / delayed / all_best | 414 | 261 | -4.1% | -$17.13 | -0.87 / -0.87 | -0.41 | -2.6% | -4.4% | -4.9% | — / — | 0.9608 / 1 |
| all / ALL / Total / consensus:prob5 / delayed / soft_median | 329 | 216 | -3.5% | -$11.50 | -0.67 / -0.69 | -0.36 | -4.5% | -3.8% | -4.4% | — / — | 0.964 / 1 |
| all / ALL / Total / sharp:line1 / delayed / all_best | 929 | 464 | -4.5% | -$42.27 | -1.43 / -1.42 | -0.06 | -2.0% | -4.7% | -5.1% | — / — | 0.7992 / 1 |
| all / ALL / Total / sharp:line2 / delayed / all_best | 237 | 170 | -1.5% | -$3.51 | -0.24 / -0.24 | -0.54 | -2.7% | -1.9% | -2.8% | — / — | 0.9952 / 1 |
| all / ALL / Total / sharp:line1.5 / delayed / soft_median | 412 | 260 | -7.3% | -$30.00 | -1.55 / -1.57 | -0.41 | -5.5% | -7.5% | -8.0% | — / — | 0.7736 / 1 |
| all / ALL / Total / sharp:prob3 / delayed / all_best | 733 | 449 | -5.1% | -$37.17 | -1.43 / -1.46 | +0.19 | -1.7% | -5.2% | -5.6% | — / — | 0.7992 / 1 |
| all / ALL / Total / sharp:prob3 / delayed / soft_median | 732 | 448 | -7.3% | -$53.54 | -2.09 / -2.14 | +0.19 | -5.3% | -7.5% | -7.9% | — / — | 0.6495 / 1 |
| all / ALL / Total / sharp:line2 / delayed / soft_median | 237 | 170 | -4.1% | -$9.80 | -0.67 / -0.67 | -0.54 | -5.7% | -4.6% | -5.4% | — / — | 0.964 / 1 |
| all / ALL / Spread / consensus:line1 / delayed / all_best | 905 | 483 | -1.3% | -$11.75 | -0.40 / -0.41 | -0.14 | -1.7% | -1.6% | -1.8% | — / — | 0.9885 / 1 |
| all / ALL / Spread / sharp:line2 / delayed / all_best | 144 | 124 | -14.8% | -$21.32 | -1.87 / -1.81 | -0.52 | -2.3% | -15.6% | -16.4% | — / — | 0.7116 / 1 |
| all / ALL / Total / consensus:line2 / delayed / all_best | 404 | 246 | -0.9% | -$3.51 | -0.18 / -0.18 | -0.82 | -3.0% | -1.1% | -1.8% | — / — | 0.9995 / 1 |
| all / ALL / Spread / sharp:line1.5 / delayed / soft_median | 233 | 177 | -9.6% | -$22.46 | -1.56 / -1.46 | -0.24 | -5.3% | -10.1% | -10.9% | — / — | 0.7992 / 1 |
| all / ALL / Total / sharp:prob4 / delayed / soft_median | 408 | 271 | -4.7% | -$19.21 | -1.00 / -1.00 | +0.06 | -5.6% | -5.0% | -5.7% | — / — | 0.9234 / 1 |
| all / ALL / Total / consensus:line1 / delayed / all_best | 1418 | 572 | -1.6% | -$22.21 | -0.61 / -0.60 | -0.62 | -2.9% | -1.7% | -2.0% | — / — | 0.964 / 1 |
| all / ALL / Spread / sharp:prob3 / delayed / soft_median | 404 | 276 | -2.5% | -$10.25 | -0.53 / -0.52 | +0.13 | -4.9% | -2.9% | -3.5% | — / — | 0.9681 / 1 |
| all / ALL / Total / consensus:prob3 / delayed / soft_median | 924 | 485 | -6.7% | -$62.26 | -2.17 / -2.11 | -0.53 | -5.2% | -6.9% | -7.4% | — / — | 0.6495 / 1 |
| all / ALL / Spread / sharp:line2 / delayed / soft_median | 140 | 121 | -16.4% | -$23.00 | -2.08 / -2.04 | -0.51 | -5.8% | -17.3% | -18.0% | — / — | 0.6495 / 1 |
| all / ALL / Total / sharp:prob5 / delayed / soft_median | 227 | 164 | -0.6% | -$1.30 | -0.09 / -0.09 | -0.13 | -5.6% | -1.0% | -1.8% | — / — | 1 / 1 |
| all / ALL / Spread / consensus:line1 / delayed / soft_median | 894 | 478 | -2.8% | -$25.18 | -0.88 / -0.91 | -0.14 | -4.6% | -3.1% | -3.4% | — / — | 0.9608 / 1 |
| all / ALL / Spread / consensus:prob4 / delayed / all_best | 452 | 300 | -0.9% | -$4.10 | -0.20 / -0.21 | -0.24 | -1.8% | -1.4% | -1.6% | — / — | 0.9993 / 1 |
| all / ALL / Spread / sharp:prob4 / delayed / all_best | 244 | 184 | -5.3% | -$12.89 | -0.85 / -0.83 | +0.02 | -1.3% | -5.8% | -6.6% | — / — | 0.9629 / 1 |
| all / ALL / Total / sharp:prob4 / delayed / all_best | 408 | 271 | -2.2% | -$8.82 | -0.45 / -0.45 | +0.05 | -1.8% | -2.4% | -3.1% | — / — | 0.9843 / 1 |
| all / ALL / Spread / consensus:line1.5 / delayed / all_best | 490 | 331 | -1.9% | -$9.49 | -0.44 / -0.45 | -0.18 | -1.7% | -2.4% | -2.7% | — / — | 0.9874 / 1 |
| all / ALL / Spread / consensus:prob5 / delayed / all_best | 305 | 227 | -5.4% | -$16.58 | -0.97 / -1.00 | -0.31 | -1.8% | -6.2% | -6.4% | — / — | 0.9285 / 1 |
| all / ALL / Spread / sharp:prob5 / delayed / all_best | 162 | 129 | -10.9% | -$17.69 | -1.43 / -1.38 | -0.41 | -2.2% | -11.7% | -13.0% | — / — | 0.7992 / 1 |
| all / ALL / Total / sharp:prob5 / delayed / all_best | 227 | 164 | +2.3% | $5.31 | +0.36 / +0.38 | -0.13 | -2.1% | +1.8% | +1.1% | — / — | 0.9888 / 1 |
| all / ALL / Spread / consensus:line2 / delayed / all_best | 337 | 255 | -7.4% | -$25.05 | -1.40 / -1.40 | -0.29 | -2.0% | -8.2% | -8.3% | — / — | 0.7992 / 1 |
| all / ALL / Spread / sharp:line1 / delayed / soft_median | 447 | 292 | -4.4% | -$19.70 | -0.98 / -0.90 | -0.21 | -5.3% | -4.6% | -5.3% | — / — | 0.9608 / 1 |
| all / ALL / Total / consensus:line1 / delayed / soft_median | 1411 | 572 | -4.3% | -$60.94 | -1.71 / -1.66 | -0.62 | -5.6% | -4.4% | -4.7% | — / — | 0.7584 / 1 |
| all / ALL / Spread / consensus:line1.5 / delayed / soft_median | 481 | 327 | -2.3% | -$11.15 | -0.53 / -0.54 | -0.17 | -4.5% | -2.8% | -3.1% | — / — | 0.964 / 1 |
| all / ALL / Spread / consensus:prob4 / delayed / soft_median | 447 | 298 | -2.2% | -$9.69 | -0.48 / -0.52 | -0.23 | -4.7% | -2.7% | -2.8% | — / — | 0.9811 / 1 |
| all / ALL / Spread / sharp:prob4 / delayed / soft_median | 242 | 183 | -7.9% | -$19.23 | -1.30 / -1.26 | +0.03 | -5.0% | -8.4% | -9.2% | — / — | 0.8067 / 1 |
| all / ALL / Spread / consensus:prob3 / delayed / soft_median | 671 | 394 | -2.3% | -$15.22 | -0.62 / -0.64 | -0.24 | -4.8% | -2.6% | -2.8% | — / — | 0.964 / 1 |
| all / ALL / Spread / sharp:line1.5 / delayed / all_best | 237 | 180 | -7.2% | -$17.15 | -1.16 / -1.11 | -0.25 | -1.8% | -7.7% | -8.6% | — / — | 0.8869 / 1 |
| all / ALL / Total / consensus:line1.5 / delayed / all_best | 659 | 361 | -4.0% | -$26.32 | -1.06 / -1.04 | -0.70 | -2.8% | -4.2% | -4.7% | — / — | 0.9234 / 1 |
| all / ALL / Spread / consensus:line2 / delayed / soft_median | 328 | 250 | -7.0% | -$23.11 | -1.33 / -1.33 | -0.29 | -4.6% | -7.8% | -8.0% | — / — | 0.7992 / 1 |
| all / ALL / Spread / consensus:prob5 / delayed / soft_median | 301 | 225 | -6.0% | -$18.16 | -1.09 / -1.12 | -0.29 | -4.7% | -6.9% | -7.0% | — / — | 0.8924 / 1 |
| all / ALL / Spread / sharp:prob5 / delayed / soft_median | 160 | 128 | -13.6% | -$21.70 | -1.81 / -1.75 | -0.40 | -6.0% | -14.3% | -15.6% | — / — | 0.7424 / 1 |

### Fade movement rates, pooled forward, best available price

| Test | Bets with close | Market reverted toward fade | Market continued original move | Unchanged | CLV t game / date |
|---|---:|---:|---:|---:|---:|
| forward / ALL / Spread / consensus:prob3 / delayed / all_best | 214 | +43.9% | +54.7% | +1.4% | -1.85 / -1.83 |
| forward / ALL / Total / consensus:prob4 / delayed / all_best | 195 | +41.5% | +56.4% | +2.1% | -2.46 / -2.47 |
| forward / ALL / Spread / sharp:line1 / delayed / all_best | 120 | +42.5% | +56.7% | +0.8% | -2.03 / -2.05 |
| forward / ALL / Total / consensus:prob5 / delayed / all_best | 123 | +47.2% | +50.4% | +2.4% | -0.98 / -0.90 |
| forward / ALL / Spread / sharp:prob3 / delayed / all_best | 110 | +47.3% | +51.8% | +0.9% | -0.97 / -1.02 |
| forward / ALL / Total / consensus:prob3 / delayed / all_best | 322 | +41.6% | +56.5% | +1.9% | -1.79 / -1.76 |
| forward / ALL / Total / sharp:line1.5 / delayed / all_best | 114 | +50.0% | +46.5% | +3.5% | +0.81 / +0.83 |
| forward / ALL / Total / sharp:line1 / delayed / all_best | 221 | +51.1% | +46.2% | +2.7% | +1.45 / +1.36 |
| forward / ALL / Total / sharp:line2 / delayed / all_best | 76 | +47.4% | +50.0% | +2.6% | +0.19 / +0.18 |
| forward / ALL / Total / sharp:prob3 / delayed / all_best | 233 | +49.4% | +48.9% | +1.7% | +1.17 / +1.12 |
| forward / ALL / Spread / consensus:line1 / delayed / all_best | 289 | +42.2% | +55.4% | +2.4% | -2.45 / -2.10 |
| forward / ALL / Spread / sharp:line2 / delayed / all_best | 45 | +42.2% | +57.8% | +0.0% | -1.85 / -2.47 |
| forward / ALL / Total / consensus:line2 / delayed / all_best | 148 | +38.5% | +58.8% | +2.7% | -2.42 / -2.44 |
| forward / ALL / Total / consensus:line1 / delayed / all_best | 454 | +44.1% | +54.2% | +1.8% | -2.12 / -1.86 |
| forward / ALL / Spread / consensus:prob4 / delayed / all_best | 131 | +42.7% | +56.5% | +0.8% | -2.11 / -2.42 |
| forward / ALL / Spread / sharp:prob4 / delayed / all_best | 66 | +42.4% | +57.6% | +0.0% | -1.96 / -2.16 |
| forward / ALL / Total / sharp:prob4 / delayed / all_best | 136 | +47.8% | +50.0% | +2.2% | +0.10 / +0.10 |
| forward / ALL / Spread / consensus:line1.5 / delayed / all_best | 156 | +42.9% | +55.8% | +1.3% | -2.67 / -2.56 |
| forward / ALL / Spread / consensus:prob5 / delayed / all_best | 97 | +39.2% | +59.8% | +1.0% | -3.01 / -2.99 |
| forward / ALL / Spread / sharp:prob5 / delayed / all_best | 48 | +43.8% | +56.2% | +0.0% | -2.28 / -2.61 |
| forward / ALL / Total / sharp:prob5 / delayed / all_best | 77 | +49.4% | +48.1% | +2.6% | +0.62 / +0.60 |
| forward / ALL / Spread / consensus:line2 / delayed / all_best | 123 | +41.5% | +56.9% | +1.6% | -2.70 / -2.66 |
| forward / ALL / Spread / sharp:line1.5 / delayed / all_best | 67 | +38.8% | +61.2% | +0.0% | -2.16 / -2.38 |
| forward / ALL / Total / consensus:line1.5 / delayed / all_best | 187 | +41.2% | +56.1% | +2.7% | -1.77 / -1.78 |

In the ledger, continuation_rate is the share of bets with positive CLV and reversion_rate is the share with negative CLV, inherited from AFL-21. For a fade bet, positive CLV means the market reverted toward the fade side.

### Per sport: forward

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / NBA / Spread / consensus:prob3 / delayed / all_best | 276 | 171 | -6.6% | -$18.20 | -1.14 / -1.27 | -0.67 | -2.5% | -7.0% | -7.7% | — / — | 0.8727 / 1 |
| forward / NFL / Spread / consensus:prob3 / delayed / all_best | 33 | 18 | +2.4% | $0.79 | +0.14 / +0.12 | -2.10 | -6.1% | -0.6% | -10.4% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:prob3 / delayed / all_best | 60 | 49 | -8.3% | -$4.97 | -0.70 / -0.66 | -0.27 | -4.5% | -12.2% | -12.4% | — / — | 0.964 / 1 |
| forward / MLB / Spread / consensus:prob3 / delayed / all_best | 5 | 5 | -61.8% | -$3.09 | -1.62 / -1.62 | +0.33 | -1.2% | -100.0% | -100.0% | — / — | 0.7992 / 1 |
| forward / NBA / Total / consensus:prob4 / delayed / all_best | 211 | 136 | -1.3% | -$2.74 | -0.19 / -0.20 | -0.99 | -3.6% | -1.8% | -2.6% | — / — | 0.9993 / 1 |
| forward / NFL / Total / consensus:prob4 / delayed / all_best | 30 | 17 | +3.0% | $0.91 | +0.17 / +0.18 | -1.22 | -4.3% | -0.3% | -7.0% | — / — | 1 / 1 |
| forward / NHL / Total / consensus:prob4 / delayed / all_best | 69 | 53 | -26.7% | -$18.45 | -2.46 / -2.45 | -0.01 | -0.0% | -28.9% | -30.1% | — / — | 0.6468 / 1 |
| forward / MLB / Total / consensus:prob4 / delayed / all_best | 26 | 16 | -16.1% | -$4.18 | -0.82 / -0.75 | -1.15 | -3.4% | -21.2% | -31.1% | — / — | 0.964 / 1 |
| forward / NBA / Spread / sharp:line1 / delayed / all_best | 168 | 112 | -15.7% | -$26.40 | -2.11 / -2.10 | -1.03 | -3.4% | -16.4% | -17.2% | — / — | 0.6495 / 1 |
| forward / NFL / Spread / sharp:line1 / delayed / all_best | 25 | 13 | -25.8% | -$6.46 | -1.37 / -1.33 | -1.90 | -5.1% | -31.0% | -36.2% | — / — | 0.8056 / 1 |
| forward / NHL / Spread / sharp:line1 / delayed / all_best | 4 | 4 | -31.9% | -$1.28 | -0.81 / -0.81 | -1.73 | -5.0% | -54.8% | -54.8% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:line1 / delayed / all_best | 5 | 5 | +23.6% | $1.18 | +0.76 / +0.76 | +0.05 | -1.4% | +13.0% | +13.0% | — / — | 0.964 / 1 |
| forward / NBA / Total / consensus:prob5 / delayed / all_best | 140 | 101 | +1.9% | $2.71 | +0.24 / +0.25 | -0.49 | -2.6% | +1.2% | +0.6% | — / — | 0.9952 / 1 |
| forward / NFL / Total / consensus:prob5 / delayed / all_best | 22 | 14 | +5.4% | $1.20 | +0.26 / +0.33 | -1.68 | -6.3% | +1.0% | -3.0% | — / — | 0.9952 / 1 |
| forward / NHL / Total / consensus:prob5 / delayed / all_best | 42 | 32 | -16.9% | -$7.12 | -1.18 / -1.19 | +0.41 | +1.1% | -20.3% | -22.1% | — / — | 0.8581 / 1 |
| forward / MLB / Total / consensus:prob5 / delayed / all_best | 7 | 7 | -17.1% | -$1.20 | -0.44 / -0.44 | -1.54 | -4.5% | -36.0% | -36.0% | — / — | 0.9885 / 1 |
| forward / NBA / Spread / sharp:prob3 / delayed / all_best | 149 | 102 | -12.8% | -$19.14 | -1.62 / -1.60 | -0.77 | -2.8% | -13.6% | -14.4% | — / — | 0.769 / 1 |
| forward / NFL / Spread / sharp:prob3 / delayed / all_best | 21 | 13 | -1.1% | -$0.24 | -0.05 / -0.05 | +2.30 | +2.6% | -6.5% | -11.0% | — / — | 1 / 1 |
| forward / NHL / Spread / sharp:prob3 / delayed / all_best | 4 | 4 | -31.9% | -$1.28 | -0.81 / -0.81 | -1.73 | -5.0% | -54.8% | -54.8% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:prob3 / delayed / all_best | 3 | 3 | -30.3% | -$0.91 | -0.44 / -0.44 | -0.25 | -2.5% | -100.0% | -100.0% | — / — | 0.9888 / 1 |
| forward / NBA / Total / sharp:line1 / delayed / soft_median | 330 | 171 | -8.8% | -$29.03 | -1.67 / -1.65 | +0.45 | -4.0% | -9.1% | -10.0% | — / — | 0.7587 / 1 |
| forward / NFL / Total / sharp:line1 / delayed / soft_median | 39 | 24 | +12.8% | $4.97 | +0.84 / +0.79 | +0.75 | -3.7% | +10.5% | +4.1% | — / — | 0.964 / 1 |
| forward / NHL / Total / sharp:line1 / delayed / soft_median | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / sharp:line1 / delayed / soft_median | 3 | 3 | +28.0% | $0.84 | +0.44 / +0.44 | -1.66 | -11.2% | -6.5% | -6.5% | — / — | 0.9888 / 1 |
| forward / NBA / Total / consensus:prob3 / delayed / all_best | 336 | 186 | -6.7% | -$22.37 | -1.26 / -1.26 | -0.84 | -3.5% | -7.0% | -7.8% | — / — | 0.8067 / 1 |
| forward / NFL / Total / consensus:prob3 / delayed / all_best | 36 | 19 | +2.0% | $0.70 | +0.12 / +0.12 | +0.37 | -1.3% | -0.8% | -9.6% | — / — | 1 / 1 |
| forward / NHL / Total / consensus:prob3 / delayed / all_best | 119 | 75 | -7.8% | -$9.29 | -0.92 / -0.86 | +0.29 | -0.1% | -8.9% | -10.4% | — / — | 0.9608 / 1 |
| forward / MLB / Total / consensus:prob3 / delayed / all_best | 60 | 41 | -10.0% | -$5.99 | -0.79 / -0.78 | -0.71 | -2.6% | -12.1% | -15.7% | — / — | 0.964 / 1 |
| forward / NBA / Total / sharp:line1.5 / delayed / all_best | 181 | 111 | -6.2% | -$11.29 | -0.87 / -0.83 | +0.35 | -1.2% | -6.8% | -7.9% | — / — | 0.9629 / 1 |
| forward / NFL / Total / sharp:line1.5 / delayed / all_best | 13 | 7 | +33.5% | $4.36 | +1.30 / +1.37 | -0.38 | -3.9% | +28.1% | +16.0% | — / — | 0.8319 / 1 |
| forward / NHL / Total / sharp:line1.5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / sharp:line1.5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / NBA / Total / sharp:line1 / delayed / all_best | 336 | 172 | -6.1% | -$20.41 | -1.15 / -1.13 | +0.44 | -1.1% | -6.4% | -7.3% | — / — | 0.8807 / 1 |
| forward / NFL / Total / sharp:line1 / delayed / all_best | 39 | 24 | +14.5% | $5.64 | +0.93 / +0.88 | +0.75 | -0.8% | +12.1% | +5.6% | — / — | 0.9608 / 1 |
| forward / NHL / Total / sharp:line1 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / sharp:line1 / delayed / all_best | 3 | 3 | +26.3% | $0.79 | +0.42 / +0.42 | -1.67 | -6.0% | -6.0% | -6.0% | — / — | 0.9888 / 1 |
| forward / NBA / Total / sharp:line2 / delayed / all_best | 119 | 86 | -0.4% | -$0.50 | -0.05 / -0.05 | +0.08 | -1.6% | -1.3% | -2.1% | — / — | 1 / 1 |
| forward / NFL / Total / sharp:line2 / delayed / all_best | 4 | 3 | -3.4% | -$0.13 | -0.06 / -0.08 | — | — | -37.2% | -34.0% | — / — | 1 / 1 |
| forward / NHL / Total / sharp:line2 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / sharp:line2 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / NBA / Total / sharp:prob3 / delayed / all_best | 193 | 115 | -5.4% | -$10.39 | -0.77 / -0.77 | +0.40 | -1.2% | -5.9% | -6.9% | — / — | 0.964 / 1 |
| forward / NFL / Total / sharp:prob3 / delayed / all_best | 14 | 9 | +10.3% | $1.45 | +0.39 / +0.37 | -0.14 | -3.1% | +3.6% | -11.9% | — / — | 0.9888 / 1 |
| forward / NHL / Total / sharp:prob3 / delayed / all_best | 55 | 39 | -5.8% | -$3.21 | -0.47 / -0.50 | +0.44 | -1.5% | -8.0% | -9.8% | — / — | 0.9811 / 1 |
| forward / MLB / Total / sharp:prob3 / delayed / all_best | 79 | 52 | -6.2% | -$4.88 | -0.57 / -0.55 | -0.00 | -2.4% | -7.6% | -11.4% | — / — | 0.964 / 1 |
| forward / NBA / Total / sharp:prob3 / delayed / soft_median | 192 | 114 | -8.4% | -$16.11 | -1.21 / -1.24 | +0.41 | -4.0% | -8.9% | -9.5% | — / — | 0.8334 / 1 |
| forward / NFL / Total / sharp:prob3 / delayed / soft_median | 14 | 9 | +9.2% | $1.29 | +0.35 / +0.33 | -0.13 | -5.1% | +2.6% | -12.7% | — / — | 0.9944 / 1 |
| forward / NHL / Total / sharp:prob3 / delayed / soft_median | 55 | 39 | -10.8% | -$5.94 | -0.85 / -0.87 | +0.44 | -6.1% | -13.0% | -14.8% | — / — | 0.9608 / 1 |
| forward / MLB / Total / sharp:prob3 / delayed / soft_median | 79 | 52 | -7.9% | -$6.21 | -0.75 / -0.71 | -0.00 | -5.9% | -9.2% | -13.2% | — / — | 0.964 / 1 |
| forward / NBA / Spread / consensus:line1 / delayed / all_best | 372 | 205 | -6.1% | -$22.81 | -1.23 / -1.25 | -0.76 | -3.0% | -6.4% | -7.2% | — / — | 0.8334 / 1 |
| forward / NFL / Spread / consensus:line1 / delayed / all_best | 52 | 30 | +0.2% | $0.10 | +0.01 / +0.01 | -1.00 | -4.2% | -1.9% | -9.8% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:line1 / delayed / all_best | 39 | 36 | -13.1% | -$5.10 | -0.90 / -0.94 | -0.76 | -5.5% | -19.2% | -19.2% | — / — | 0.9608 / 1 |
| forward / MLB / Spread / consensus:line1 / delayed / all_best | 36 | 31 | +5.0% | $1.79 | +0.28 / +0.26 | +0.05 | -1.9% | -0.3% | -0.3% | — / — | 0.9952 / 1 |
| forward / NBA / Spread / sharp:line2 / delayed / all_best | 58 | 46 | -29.5% | -$17.09 | -2.37 / -2.39 | -1.48 | -3.7% | -31.8% | -33.8% | — / — | 0.6494 / 1 |
| forward / NFL / Spread / sharp:line2 / delayed / all_best | 6 | 4 | -2.8% | -$0.17 | -0.06 / -0.06 | -4.80 | -10.4% | -22.4% | -22.4% | — / — | 1 / 1 |
| forward / NHL / Spread / sharp:line2 / delayed / all_best | 4 | 4 | -31.9% | -$1.28 | -0.81 / -0.81 | -1.73 | -5.0% | -54.8% | -54.8% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:line2 / delayed / all_best | 5 | 5 | +23.6% | $1.18 | +0.76 / +0.76 | +0.05 | -1.4% | +13.0% | +13.0% | — / — | 0.964 / 1 |
| forward / NBA / Total / consensus:line2 / delayed / all_best | 242 | 149 | -1.6% | -$3.85 | -0.26 / -0.26 | -0.95 | -3.6% | -2.0% | -2.8% | — / — | 0.9952 / 1 |
| forward / NFL / Total / consensus:line2 / delayed / all_best | 22 | 13 | -11.9% | -$2.63 | -0.57 / -0.55 | -2.58 | -6.8% | -17.2% | -31.1% | — / — | 0.964 / 1 |
| forward / NHL / Total / consensus:line2 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / consensus:line2 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / NBA / Total / consensus:line1 / delayed / all_best | 709 | 276 | -2.1% | -$14.95 | -0.58 / -0.57 | -0.58 | -3.1% | -2.3% | -2.9% | — / — | 0.964 / 1 |
| forward / NFL / Total / consensus:line1 / delayed / all_best | 71 | 33 | +6.2% | $4.38 | +0.54 / +0.53 | -1.28 | -4.0% | +4.8% | -0.6% | — / — | 0.9651 / 1 |
| forward / NHL / Total / consensus:line1 / delayed / all_best | 42 | 33 | -10.1% | -$4.25 | -0.72 / -0.82 | +0.64 | +1.6% | -13.3% | -13.3% | — / — | 0.964 / 1 |
| forward / MLB / Total / consensus:line1 / delayed / all_best | 2 | 2 | -4.5% | -$0.09 | — / — | -3.14 | -9.0% | -100.0% | -100.0% | — / — | 1 / 1 |
| forward / NBA / Spread / sharp:prob3 / delayed / soft_median | 146 | 101 | -17.0% | -$24.83 | -2.17 / -2.19 | -0.75 | -6.3% | -17.8% | -18.7% | — / — | 0.6495 / 1 |
| forward / NFL / Spread / sharp:prob3 / delayed / soft_median | 21 | 13 | -8.7% | -$1.83 | -0.41 / -0.36 | +2.30 | -1.8% | -13.9% | -19.4% | — / — | 0.9914 / 1 |
| forward / NHL / Spread / sharp:prob3 / delayed / soft_median | 4 | 4 | -32.5% | -$1.30 | -0.83 / -0.83 | -1.73 | -5.8% | -55.2% | -55.2% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:prob3 / delayed / soft_median | 3 | 3 | -33.3% | -$1.00 | -0.50 / -0.50 | -0.25 | -7.1% | -100.0% | -100.0% | — / — | 0.9885 / 1 |
| forward / NBA / Total / consensus:prob3 / delayed / soft_median | 335 | 185 | -9.0% | -$30.11 | -1.72 / -1.75 | -0.83 | -6.0% | -9.3% | -10.2% | — / — | 0.7424 / 1 |
| forward / NFL / Total / consensus:prob3 / delayed / soft_median | 36 | 19 | -4.4% | -$1.58 | -0.27 / -0.24 | +0.38 | -4.4% | -7.2% | -17.1% | — / — | 0.9952 / 1 |
| forward / NHL / Total / consensus:prob3 / delayed / soft_median | 118 | 74 | -11.0% | -$12.97 | -1.30 / -1.20 | +0.32 | -3.1% | -12.0% | -14.1% | — / — | 0.8365 / 1 |
| forward / MLB / Total / consensus:prob3 / delayed / soft_median | 60 | 41 | -12.1% | -$7.28 | -0.98 / -0.97 | -0.71 | -5.6% | -14.0% | -17.7% | — / — | 0.9372 / 1 |
| forward / NBA / Spread / consensus:line1 / delayed / soft_median | 368 | 203 | -8.3% | -$30.48 | -1.67 / -1.72 | -0.75 | -5.6% | -8.6% | -9.4% | — / — | 0.7584 / 1 |
| forward / NFL / Spread / consensus:line1 / delayed / soft_median | 52 | 30 | -3.0% | -$1.56 | -0.23 / -0.17 | -1.00 | -7.0% | -4.9% | -15.2% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:line1 / delayed / soft_median | 39 | 36 | -14.3% | -$5.57 | -1.01 / -1.05 | -0.76 | -6.9% | -20.2% | -20.2% | — / — | 0.9234 / 1 |
| forward / MLB / Spread / consensus:line1 / delayed / soft_median | 33 | 29 | +12.6% | $4.17 | +0.71 / +0.63 | +0.07 | -3.8% | +7.4% | +7.4% | — / — | 0.964 / 1 |
| forward / NBA / Spread / consensus:prob4 / delayed / all_best | 170 | 124 | -6.3% | -$10.68 | -0.85 / -0.94 | -1.15 | -3.2% | -6.9% | -7.5% | — / — | 0.9608 / 1 |
| forward / NFL / Spread / consensus:prob4 / delayed / all_best | 25 | 13 | -7.8% | -$1.95 | -0.40 / -0.37 | -2.46 | -6.9% | -12.1% | -23.2% | — / — | 0.9888 / 1 |
| forward / NHL / Spread / consensus:prob4 / delayed / all_best | 45 | 41 | -13.8% | -$6.23 | -1.04 / -1.06 | -0.20 | -4.5% | -19.2% | -19.2% | — / — | 0.9234 / 1 |
| forward / MLB / Spread / consensus:prob4 / delayed / all_best | 1 | 1 | -100.0% | -$1.00 | — / — | +1.00 | -0.3% | — | — | — / — | 1 / 1 |
| forward / NBA / Spread / sharp:prob4 / delayed / all_best | 94 | 69 | -18.9% | -$17.81 | -1.90 / -2.00 | -1.44 | -3.8% | -20.2% | -21.4% | — / — | 0.699 / 1 |
| forward / NFL / Spread / sharp:prob4 / delayed / all_best | 13 | 8 | -2.0% | -$0.26 | -0.07 / -0.06 | +0.15 | -1.2% | -10.5% | -10.5% | — / — | 1 / 1 |
| forward / NHL / Spread / sharp:prob4 / delayed / all_best | 4 | 4 | -31.9% | -$1.28 | -0.81 / -0.81 | -1.73 | -5.0% | -54.8% | -54.8% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:prob4 / delayed / all_best | 1 | 1 | -100.0% | -$1.00 | — / — | +1.00 | -0.3% | — | — | — / — | 1 / 1 |
| forward / NBA / Total / sharp:prob4 / delayed / all_best | 121 | 82 | -2.0% | -$2.41 | -0.22 / -0.23 | -0.17 | -2.0% | -2.9% | -3.7% | — / — | 0.9981 / 1 |
| forward / NFL / Total / sharp:prob4 / delayed / all_best | 12 | 7 | +28.7% | $3.45 | +1.05 / +0.99 | -0.69 | -4.5% | +22.4% | +7.7% | — / — | 0.9607 / 1 |
| forward / NHL / Total / sharp:prob4 / delayed / all_best | 36 | 27 | -16.0% | -$5.77 | -1.04 / -1.06 | +0.79 | -1.0% | -19.2% | -19.5% | — / — | 0.9234 / 1 |
| forward / MLB / Total / sharp:prob4 / delayed / all_best | 34 | 25 | -11.3% | -$3.84 | -0.68 / -0.60 | -0.14 | -2.8% | -14.8% | -25.0% | — / — | 0.964 / 1 |
| forward / NBA / Spread / consensus:line1.5 / delayed / all_best | 171 | 122 | -5.7% | -$9.69 | -0.77 / -0.80 | -1.51 | -4.0% | -6.3% | -7.5% | — / — | 0.964 / 1 |
| forward / NFL / Spread / consensus:line1.5 / delayed / all_best | 25 | 14 | -0.0% | -$0.00 | -0.00 / -0.00 | -1.20 | -4.2% | -4.0% | -17.5% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:line1.5 / delayed / all_best | 37 | 35 | -19.2% | -$7.10 | -1.32 / -1.32 | -0.86 | -6.0% | -25.8% | -25.8% | — / — | 0.7992 / 1 |
| forward / MLB / Spread / consensus:line1.5 / delayed / all_best | 36 | 31 | +5.0% | $1.79 | +0.28 / +0.26 | +0.05 | -1.9% | -0.3% | -0.3% | — / — | 0.9952 / 1 |
| forward / NBA / Spread / consensus:prob5 / delayed / all_best | 123 | 96 | -11.4% | -$14.02 | -1.31 / -1.41 | -1.72 | -4.3% | -12.3% | -13.1% | — / — | 0.7992 / 1 |
| forward / NFL / Spread / consensus:prob5 / delayed / all_best | 17 | 7 | +1.6% | $0.28 | +0.07 / +0.06 | -6.39 | -14.0% | -4.2% | -11.5% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:prob5 / delayed / all_best | 34 | 32 | -12.0% | -$4.09 | -0.75 / -0.77 | -0.86 | -6.0% | -19.1% | -19.1% | — / — | 0.964 / 1 |
| forward / MLB / Spread / consensus:prob5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / NBA / Spread / sharp:prob5 / delayed / all_best | 70 | 51 | -24.4% | -$17.05 | -2.12 / -2.18 | -1.77 | -4.6% | -26.2% | -27.8% | — / — | 0.6495 / 1 |
| forward / NFL / Spread / sharp:prob5 / delayed / all_best | 8 | 6 | +9.9% | $0.79 | +0.29 / +0.27 | -2.80 | -6.9% | -2.4% | -2.4% | — / — | 0.9952 / 1 |
| forward / NHL / Spread / sharp:prob5 / delayed / all_best | 3 | 3 | -54.5% | -$1.64 | -1.20 / -1.20 | -2.48 | -6.3% | -100.0% | -100.0% | — / — | 0.9575 / 1 |
| forward / MLB / Spread / sharp:prob5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / NBA / Total / sharp:prob5 / delayed / all_best | 88 | 65 | +3.9% | $3.43 | +0.37 / +0.40 | -0.12 | -1.8% | +2.8% | +1.8% | — / — | 0.9888 / 1 |
| forward / NFL / Total / sharp:prob5 / delayed / all_best | 6 | 4 | +28.9% | $1.73 | +0.71 / +0.75 | +1.86 | +0.3% | +15.1% | -2.1% | — / — | 0.964 / 1 |
| forward / NHL / Total / sharp:prob5 / delayed / all_best | 20 | 15 | -28.6% | -$5.72 | -1.39 / -1.49 | +1.76 | +0.8% | -35.1% | -36.6% | — / — | 0.7992 / 1 |
| forward / MLB / Total / sharp:prob5 / delayed / all_best | 10 | 8 | -23.3% | -$2.33 | -0.74 / -0.70 | -0.75 | -4.2% | -36.4% | -52.0% | — / — | 0.964 / 1 |
| forward / NBA / Spread / consensus:line2 / delayed / all_best | 112 | 88 | -16.0% | -$17.92 | -1.76 / -1.82 | -1.53 | -3.9% | -17.1% | -18.0% | — / — | 0.7424 / 1 |
| forward / NFL / Spread / consensus:line2 / delayed / all_best | 16 | 8 | +8.0% | $1.28 | +0.32 / +0.28 | -4.36 | -10.1% | +2.2% | -4.2% | — / — | 0.9952 / 1 |
| forward / NHL / Spread / consensus:line2 / delayed / all_best | 37 | 35 | -19.2% | -$7.10 | -1.32 / -1.32 | -0.86 | -6.0% | -25.8% | -25.8% | — / — | 0.7992 / 1 |
| forward / MLB / Spread / consensus:line2 / delayed / all_best | 36 | 31 | +5.0% | $1.79 | +0.28 / +0.26 | +0.05 | -1.9% | -0.3% | -0.3% | — / — | 0.9952 / 1 |
| forward / NBA / Spread / sharp:line1 / delayed / soft_median | 164 | 110 | -19.2% | -$31.44 | -2.60 / -2.64 | -1.01 | -6.8% | -19.9% | -20.7% | — / — | 0.6468 / 1 |
| forward / NFL / Spread / sharp:line1 / delayed / soft_median | 25 | 13 | -38.5% | -$9.63 | -2.11 / -1.79 | -1.87 | -9.6% | -44.1% | -50.0% | — / — | 0.7584 / 1 |
| forward / NHL / Spread / sharp:line1 / delayed / soft_median | 4 | 4 | -32.5% | -$1.30 | -0.83 / -0.83 | -1.73 | -5.8% | -55.2% | -55.2% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:line1 / delayed / soft_median | 3 | 3 | +54.7% | $1.64 | +16.65 / +16.65 | +0.24 | -3.3% | +51.5% | +51.5% | — / — | 0.6468 / 1 |
| forward / NBA / Total / consensus:line1 / delayed / soft_median | 703 | 275 | -4.5% | -$31.51 | -1.24 / -1.20 | -0.57 | -5.6% | -4.6% | -5.3% | — / — | 0.8334 / 1 |
| forward / NFL / Total / consensus:line1 / delayed / soft_median | 71 | 33 | +2.1% | $1.52 | +0.19 / +0.19 | -1.27 | -7.0% | +0.8% | -4.7% | — / — | 0.9993 / 1 |
| forward / NHL / Total / consensus:line1 / delayed / soft_median | 41 | 32 | -14.3% | -$5.86 | -1.02 / -1.16 | +0.74 | -0.4% | -17.5% | -17.5% | — / — | 0.9234 / 1 |
| forward / MLB / Total / consensus:line1 / delayed / soft_median | 2 | 2 | -6.5% | -$0.13 | — / — | -3.14 | -11.3% | -100.0% | -100.0% | — / — | 1 / 1 |
| forward / NBA / Spread / consensus:prob3 / delayed / soft_median | 273 | 170 | -9.1% | -$24.92 | -1.59 / -1.77 | -0.66 | -5.4% | -9.5% | -10.2% | — / — | 0.769 / 1 |
| forward / NFL / Spread / consensus:prob3 / delayed / soft_median | 33 | 18 | +1.2% | $0.38 | +0.07 / +0.06 | -2.10 | -8.4% | -1.8% | -11.9% | — / — | 1 / 1 |
| forward / NHL / Spread / consensus:prob3 / delayed / soft_median | 60 | 49 | -9.5% | -$5.67 | -0.82 / -0.76 | -0.27 | -5.7% | -13.2% | -13.4% | — / — | 0.964 / 1 |
| forward / MLB / Spread / consensus:prob3 / delayed / soft_median | 5 | 5 | -62.6% | -$3.13 | -1.67 / -1.67 | +0.33 | -4.5% | -100.0% | -100.0% | — / — | 0.7992 / 1 |
| forward / NBA / Spread / sharp:line1.5 / delayed / all_best | 90 | 65 | -19.6% | -$17.67 | -1.93 / -1.98 | -1.52 | -4.0% | -21.0% | -22.2% | — / — | 0.699 / 1 |
| forward / NFL / Spread / sharp:line1.5 / delayed / all_best | 14 | 7 | -23.6% | -$3.31 | -0.93 / -0.73 | -0.52 | -2.5% | -32.8% | -43.1% | — / — | 0.964 / 1 |
| forward / NHL / Spread / sharp:line1.5 / delayed / all_best | 4 | 4 | -31.9% | -$1.28 | -0.81 / -0.81 | -1.73 | -5.0% | -54.8% | -54.8% | — / — | 0.964 / 1 |
| forward / MLB / Spread / sharp:line1.5 / delayed / all_best | 5 | 5 | +23.6% | $1.18 | +0.76 / +0.76 | +0.05 | -1.4% | +13.0% | +13.0% | — / — | 0.964 / 1 |
| forward / NBA / Total / consensus:line1.5 / delayed / all_best | 334 | 187 | -7.3% | -$24.35 | -1.38 / -1.37 | -0.73 | -3.2% | -7.6% | -8.5% | — / — | 0.7992 / 1 |
| forward / NFL / Total / consensus:line1.5 / delayed / all_best | 30 | 17 | -9.9% | -$2.98 | -0.56 / -0.47 | -0.37 | -2.5% | -13.7% | -27.3% | — / — | 0.9811 / 1 |
| forward / NHL / Total / consensus:line1.5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| forward / MLB / Total / consensus:line1.5 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |

### Per sport: all

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all / NBA / Spread / consensus:prob3 / delayed / all_best | 387 | 261 | -2.8% | -$10.76 | -0.57 / -0.62 | -1.14 | -2.9% | -3.1% | -3.5% | — / — | 0.964 / 1 |
| all / NFL / Spread / consensus:prob3 / delayed / all_best | 203 | 94 | +9.5% | $19.32 | +1.41 / +1.42 | +1.14 | +0.6% | +9.0% | +8.0% | — / — | 0.7992 / 1 |
| all / NHL / Spread / consensus:prob3 / delayed / all_best | 82 | 70 | -13.1% | -$10.76 | -1.23 / -1.17 | -0.36 | -4.0% | -16.2% | -16.2% | — / — | 0.8581 / 1 |
| all / MLB / Spread / consensus:prob3 / delayed / all_best | 5 | 5 | -61.8% | -$3.09 | -1.62 / -1.62 | +0.33 | -1.2% | -100.0% | -100.0% | — / — | 0.7992 / 1 |
| all / NBA / Spread / sharp:line1 / delayed / all_best | 287 | 209 | -3.8% | -$11.04 | -0.67 / -0.65 | -0.95 | -3.2% | -4.2% | -5.2% | — / — | 0.964 / 1 |
| all / NFL / Spread / sharp:line1 / delayed / all_best | 153 | 83 | +2.4% | $3.60 | +0.30 / +0.28 | +1.10 | +0.6% | +1.6% | -0.3% | — / — | 0.9952 / 1 |
| all / NHL / Spread / sharp:line1 / delayed / all_best | 5 | 5 | -16.8% | -$0.84 | -0.49 / -0.49 | -1.73 | -5.0% | -31.9% | -31.9% | — / — | 0.9812 / 1 |
| all / MLB / Spread / sharp:line1 / delayed / all_best | 8 | 8 | +17.2% | $1.38 | +0.67 / +0.67 | +0.26 | -1.4% | +10.3% | +10.3% | — / — | 0.964 / 1 |
| all / NBA / Spread / sharp:prob3 / delayed / all_best | 251 | 186 | -3.1% | -$7.89 | -0.51 / -0.51 | -0.80 | -3.0% | -3.6% | -4.0% | — / — | 0.9726 / 1 |
| all / NFL / Spread / sharp:prob3 / delayed / all_best | 133 | 72 | +10.0% | $13.33 | +1.18 / +1.14 | +1.77 | +1.8% | +9.3% | +7.4% | — / — | 0.8765 / 1 |
| all / NHL / Spread / sharp:prob3 / delayed / all_best | 16 | 16 | -8.2% | -$1.31 | -0.33 / -0.33 | -1.01 | -3.5% | -17.0% | -17.0% | — / — | 0.9944 / 1 |
| all / MLB / Spread / sharp:prob3 / delayed / all_best | 7 | 7 | -3.4% | -$0.24 | -0.08 / -0.08 | +0.61 | +0.4% | -26.7% | -26.7% | — / — | 1 / 1 |
| all / NBA / Total / consensus:prob3 / delayed / all_best | 465 | 274 | -5.2% | -$24.24 | -1.16 / -1.19 | -0.82 | -3.0% | -5.5% | -6.1% | — / — | 0.8581 / 1 |
| all / NFL / Total / consensus:prob3 / delayed / all_best | 216 | 100 | -2.6% | -$5.61 | -0.39 / -0.38 | -0.34 | -2.5% | -3.1% | -4.5% | — / — | 0.9888 / 1 |
| all / NHL / Total / consensus:prob3 / delayed / all_best | 149 | 103 | -1.6% | -$2.41 | -0.21 / -0.20 | +0.03 | -0.6% | -2.4% | -3.4% | — / — | 0.9993 / 1 |
| all / MLB / Total / consensus:prob3 / delayed / all_best | 96 | 70 | -3.8% | -$3.66 | -0.38 / -0.39 | -0.69 | -2.2% | -5.1% | -7.1% | — / — | 0.9888 / 1 |
| all / NBA / Total / sharp:line1 / delayed / all_best | 686 | 367 | -4.7% | -$32.48 | -1.28 / -1.29 | -0.03 | -1.9% | -4.9% | -5.5% | — / — | 0.7992 / 1 |
| all / NFL / Total / sharp:line1 / delayed / all_best | 237 | 111 | -4.1% | -$9.71 | -0.65 / -0.64 | -0.13 | -2.3% | -4.6% | -5.8% | — / — | 0.964 / 1 |
| all / NHL / Total / sharp:line1 / delayed / all_best | 0 | 0 | — | — | — / — | — | — | — | — | — / — | 1 / 1 |
| all / MLB / Total / sharp:line1 / delayed / all_best | 6 | 6 | -1.2% | -$0.07 | -0.03 / -0.03 | -0.18 | -1.7% | -24.2% | -24.2% | — / — | 1 / 1 |
| all / NBA / Total / sharp:prob3 / delayed / all_best | 323 | 203 | -5.4% | -$17.59 | -1.01 / -1.06 | -0.02 | -1.9% | -5.8% | -6.4% | — / — | 0.9234 / 1 |
| all / NFL / Total / sharp:prob3 / delayed / all_best | 140 | 77 | -5.7% | -$7.92 | -0.69 / -0.68 | +0.06 | -1.9% | -6.5% | -7.9% | — / — | 0.964 / 1 |
| all / NHL / Total / sharp:prob3 / delayed / all_best | 153 | 123 | -1.4% | -$2.20 | -0.19 / -0.19 | +0.70 | -0.9% | -2.2% | -2.8% | — / — | 0.9993 / 1 |
| all / MLB / Total / sharp:prob3 / delayed / all_best | 117 | 83 | -8.1% | -$9.46 | -0.92 / -0.87 | +0.18 | -2.0% | -9.1% | -11.6% | — / — | 0.9608 / 1 |
| all / NBA / Spread / consensus:line1 / delayed / all_best | 506 | 305 | -3.3% | -$16.82 | -0.77 / -0.79 | -1.09 | -3.1% | -3.5% | -4.1% | — / — | 0.964 / 1 |
| all / NFL / Spread / consensus:line1 / delayed / all_best | 302 | 126 | +3.6% | $10.75 | +0.64 / +0.66 | +1.13 | +0.5% | +3.2% | +2.1% | — / — | 0.964 / 1 |
| all / NHL / Spread / consensus:line1 / delayed / all_best | 55 | 51 | -16.2% | -$8.90 | -1.23 / -1.24 | -0.49 | -4.4% | -20.9% | -20.9% | — / — | 0.8334 / 1 |
| all / MLB / Spread / consensus:line1 / delayed / all_best | 42 | 37 | +7.7% | $3.22 | +0.47 / +0.44 | +0.08 | -1.9% | +3.2% | +3.2% | — / — | 0.9874 / 1 |
| all / NBA / Total / consensus:line1 / delayed / all_best | 1020 | 447 | -0.3% | -$3.55 | -0.12 / -0.12 | -0.66 | -2.9% | -0.5% | -0.9% | — / — | 1 / 1 |
| all / NFL / Total / consensus:line1 / delayed / all_best | 351 | 139 | -3.8% | -$13.46 | -0.75 / -0.69 | -0.64 | -3.1% | -4.2% | -5.3% | — / — | 0.964 / 1 |
| all / NHL / Total / consensus:line1 / delayed / all_best | 42 | 33 | -10.1% | -$4.25 | -0.72 / -0.82 | +0.64 | +1.6% | -13.3% | -13.3% | — / — | 0.964 / 1 |
| all / MLB / Total / consensus:line1 / delayed / all_best | 5 | 5 | -19.0% | -$0.95 | -0.38 / -0.38 | -0.55 | -2.4% | -52.2% | -52.2% | — / — | 0.9899 / 1 |

## Track 3 — Structural sportsbook biases

Total decile thresholds: {"NBA": {"low": 214.0, "high": 237.5, "train_n": 2508}, "NFL": {"low": 40.5, "high": 52.0, "train_n": 1118}, "NHL": {"low": 5.5, "high": 6.5, "train_n": 2565}, "MLB": {"low": 7.5, "high": 9.5, "train_n": 2215}}.

| Sport | Market | Bias | Phase | Forward ROI (bets) | Forward t game / date | Forward CLV (pp) | All-history ROI (bets) | Classification |
|---|---|---|---|---:|---:|---:|---:|---|
| ALL | Spread | home_dog | close | -0.3% (2628) | -0.15 / -0.16 | — | -1.8% (5550) | priced out |
| NBA | Spread | home_dog | close | +0.1% (566) | +0.02 / +0.02 | — | -4.0% (1413) | forward-only positive, unconfirmed |
| NFL | Spread | home_dog | close | -5.3% (152) | -0.67 / -0.64 | — | +0.8% (568) | not persistent forward |
| NHL | Spread | home_dog | close | +2.1% (817) | +0.80 / +0.78 | — | -1.6% (1692) | forward-only positive, unconfirmed |
| MLB | Spread | home_dog | close | -1.5% (1093) | -0.55 / -0.61 | — | -0.9% (1877) | priced out |
| ALL | Total | bottom_decile_under | close | -2.5% (1414) | -0.98 / -1.00 | — | -3.7% (2783) | priced out |
| NBA | Total | bottom_decile_under | close | -13.8% (47) | -0.97 / -1.14 | — | -11.3% (306) | priced out |
| NFL | Total | bottom_decile_under | close | -7.5% (59) | -0.59 / -0.67 | — | -1.0% (209) | priced out |
| NHL | Total | bottom_decile_under | close | -1.8% (505) | -0.42 / -0.45 | — | -0.8% (951) | priced out |
| MLB | Total | bottom_decile_under | close | -1.9% (803) | -0.57 / -0.55 | — | -4.4% (1317) | priced out |
| NFL | Spread | key_-2.5 | close | +18.1% (47) | +1.32 / +1.38 | — | +3.1% (157) | positive, unconfirmed |
| ALL | Spread | home_dog | early | -1.7% (3694) | -1.19 / -1.22 | +0.00 | -2.7% (6834) | priced out |
| NBA | Spread | home_dog | early | -3.3% (1008) | -1.08 / -1.06 | -0.29 | -5.3% (1935) | priced out |
| NFL | Spread | home_dog | early | -4.0% (309) | -0.73 / -0.67 | +0.46 | -2.2% (734) | priced out |
| NHL | Spread | home_dog | early | -1.1% (1108) | -0.50 / -0.53 | -0.12 | -2.7% (2051) | priced out |
| MLB | Spread | home_dog | early | -0.4% (1269) | -0.17 / -0.18 | +0.15 | -0.6% (2114) | priced out |
| ALL | Total | bottom_decile_under | early | -4.4% (2006) | -2.05 / -2.02 | -0.63 | -4.1% (3414) | priced out |
| NBA | Total | bottom_decile_under | early | -2.9% (97) | -0.29 / -0.29 | -1.09 | -3.1% (371) | priced out |
| NFL | Total | bottom_decile_under | early | -1.9% (100) | -0.20 / -0.22 | +0.75 | -1.6% (231) | priced out |
| NHL | Total | bottom_decile_under | early | -4.1% (982) | -1.31 / -1.27 | -1.53 | -3.9% (1449) | priced out |
| MLB | Total | bottom_decile_under | early | -5.3% (827) | -1.60 / -1.60 | +0.14 | -4.9% (1363) | priced out |
| NFL | Spread | key_-2.5 | early | -17.4% (104) | -1.87 / -2.04 | -2.08 | -9.3% (213) | priced out |
| ALL | Total | bottom_decile_over | close | -1.5% (1414) | -0.58 / -0.59 | — | +0.1% (2783) | not persistent forward |
| NBA | Total | bottom_decile_over | close | +7.9% (47) | +0.55 / +0.64 | — | +8.1% (306) | positive, unconfirmed |
| NFL | Total | bottom_decile_over | close | +2.1% (59) | +0.17 / +0.19 | — | -4.0% (209) | forward-only positive, unconfirmed |
| NHL | Total | bottom_decile_over | close | -1.8% (505) | -0.42 / -0.45 | — | -2.8% (951) | priced out |
| MLB | Total | bottom_decile_over | close | -2.1% (803) | -0.61 / -0.60 | — | +0.9% (1317) | not persistent forward |
| ALL | Total | top_decile_over | close | -1.5% (1471) | -0.60 / -0.62 | — | -2.4% (3336) | priced out |
| NBA | Total | top_decile_over | close | +0.7% (218) | +0.10 / +0.10 | — | -3.6% (483) | forward-only positive, unconfirmed |
| NFL | Total | top_decile_over | close | +30.0% (33) | +1.84 / +2.04 | — | -2.6% (141) | forward-only positive, unconfirmed |
| NHL | Total | top_decile_over | close | -3.7% (777) | -1.09 / -1.12 | — | -4.6% (1884) | priced out |
| MLB | Total | top_decile_over | close | -1.1% (443) | -0.24 / -0.24 | — | +3.3% (828) | not persistent forward |
| NFL | Spread | key_-3.5 | close | +1.3% (49) | +0.09 / +0.09 | — | +0.9% (144) | positive, unconfirmed |
| ALL | Total | bottom_decile_over | early | -0.6% (2006) | -0.29 / -0.28 | +0.62 | -0.3% (3414) | priced out |
| NBA | Total | bottom_decile_over | early | -5.4% (97) | -0.56 / -0.56 | +1.07 | -0.2% (371) | priced out |
| NFL | Total | bottom_decile_over | early | -2.2% (100) | -0.23 / -0.26 | -0.77 | -3.3% (231) | priced out |
| NHL | Total | bottom_decile_over | early | -1.7% (982) | -0.58 / -0.57 | +1.52 | -0.9% (1449) | priced out |
| MLB | Total | bottom_decile_over | early | +1.5% (827) | +0.43 / +0.42 | -0.14 | +0.8% (1363) | positive, unconfirmed |
| ALL | Total | top_decile_over | early | -6.2% (1964) | -2.87 / -2.96 | -0.35 | -3.9% (3889) | priced out |
| NBA | Total | top_decile_over | early | -9.1% (333) | -1.73 / -1.68 | -0.26 | -7.4% (610) | priced out |
| NFL | Total | top_decile_over | early | +31.0% (22) | +1.59 / +1.66 | +3.87 | -20.6% (136) | insufficient sample |
| NHL | Total | top_decile_over | early | -6.2% (1127) | -2.17 / -2.31 | -0.49 | -3.9% (2285) | priced out |
| MLB | Total | top_decile_over | early | -5.9% (482) | -1.35 / -1.38 | -0.28 | +1.3% (858) | not persistent forward |
| NFL | Spread | key_-3.5 | early | +11.5% (74) | +1.01 / +1.03 | +1.70 | -1.7% (176) | forward-only positive, unconfirmed |
| ALL | Total | top_decile_under | close | -2.2% (1471) | -0.86 / -0.88 | — | -1.1% (3336) | priced out |
| NBA | Total | top_decile_under | close | -3.8% (218) | -0.58 / -0.59 | — | +0.3% (483) | not persistent forward |
| NFL | Total | top_decile_under | close | -34.9% (33) | -2.14 / -2.37 | — | +1.5% (141) | not persistent forward |
| NHL | Total | top_decile_under | close | -0.3% (777) | -0.09 / -0.09 | — | +0.4% (1884) | not persistent forward |
| MLB | Total | top_decile_under | close | -2.2% (443) | -0.49 / -0.50 | — | -5.8% (828) | priced out |
| NBA | Spread | favorite_10 | close | -0.6% (363) | -0.12 / -0.12 | — | -2.9% (755) | priced out |
| NFL | Spread | favorite_10 | close | +34.5% (33) | +2.05 / +2.12 | — | +4.1% (189) | positive, unconfirmed |
| NBA | Spread | favorite_12 | close | -2.9% (233) | -0.46 / -0.42 | — | -4.0% (420) | priced out |
| NFL | Spread | key_+2.5 | close | -23.5% (47) | -1.64 / -1.73 | — | -7.2% (157) | priced out |
| NFL | Spread | key_+6.5 | close | -0.4% (18) | -0.02 / -0.02 | — | +5.6% (69) | insufficient sample |
| NFL | Spread | key_-6.5 | close | -2.4% (18) | -0.10 / -0.12 | — | -9.1% (69) | insufficient sample |
| ALL | Total | top_decile_under | early | +1.1% (1964) | +0.51 / +0.52 | +0.34 | -0.7% (3889) | forward-only positive, unconfirmed |
| NBA | Total | top_decile_under | early | +3.5% (333) | +0.67 / +0.65 | +0.24 | +2.3% (610) | positive, unconfirmed |
| NFL | Total | top_decile_under | early | -29.6% (22) | -1.46 / -1.52 | -3.90 | +16.8% (136) | insufficient sample |
| NHL | Total | top_decile_under | early | +0.3% (1127) | +0.11 / +0.11 | +0.48 | -1.2% (2285) | forward-only positive, unconfirmed |
| MLB | Total | top_decile_under | early | +2.7% (482) | +0.62 / +0.63 | +0.28 | -4.3% (858) | forward-only positive, unconfirmed |
| NBA | Spread | favorite_10 | early | -1.1% (565) | -0.27 / -0.25 | +0.53 | -2.3% (961) | priced out |
| NFL | Spread | favorite_10 | early | -1.3% (57) | -0.10 / -0.09 | -0.33 | +9.5% (185) | not persistent forward |
| NBA | Spread | favorite_12 | early | -0.6% (339) | -0.11 / -0.10 | +0.31 | -0.4% (534) | priced out |
| NFL | Spread | key_+2.5 | early | +12.3% (104) | +1.27 / +1.40 | +2.08 | +4.1% (213) | positive, unconfirmed |
| NFL | Spread | key_+6.5 | early | +10.2% (48) | +0.72 / +0.74 | +2.34 | +6.9% (119) | positive, unconfirmed |
| NFL | Spread | key_-6.5 | early | -15.0% (48) | -1.07 / -1.09 | -2.34 | -12.3% (119) | priced out |
| ALL | Spread | home_dog_1_4.5 | close | -0.6% (2272) | -0.31 / -0.32 | — | -2.2% (4651) | priced out |
| NBA | Spread | home_dog_1_4.5 | close | -1.3% (259) | -0.21 / -0.20 | — | -6.3% (719) | priced out |
| NFL | Spread | home_dog_1_4.5 | close | -10.0% (103) | -1.03 / -1.00 | — | -3.0% (363) | priced out |
| NHL | Spread | home_dog_1_4.5 | close | +2.1% (817) | +0.80 / +0.78 | — | -1.6% (1692) | forward-only positive, unconfirmed |
| MLB | Spread | home_dog_1_4.5 | close | -1.5% (1093) | -0.55 / -0.61 | — | -0.9% (1877) | priced out |
| ALL | Spread | home_dog_5plus | close | +1.7% (356) | +0.32 / +0.34 | — | +0.4% (899) | positive, unconfirmed |
| NBA | Spread | home_dog_5plus | close | +1.2% (307) | +0.22 / +0.24 | — | -1.7% (694) | forward-only positive, unconfirmed |
| NFL | Spread | home_dog_5plus | close | +4.4% (49) | +0.32 / +0.33 | — | +7.6% (205) | positive, unconfirmed |
| NHL | Spread | home_dog_5plus | close | — (0) | — / — | — | — (0) | insufficient sample |
| MLB | Spread | home_dog_5plus | close | — (0) | — / — | — | — (0) | insufficient sample |
| NFL | Spread | favorite_7 | close | +0.7% (90) | +0.06 / +0.06 | — | -0.4% (417) | forward-only positive, unconfirmed |
| NFL | Spread | key_+3.5 | close | -5.3% (49) | -0.38 / -0.39 | — | -4.7% (144) | priced out |
| NFL | Spread | key_+7.5 | close | +16.7% (26) | +0.90 / +0.90 | — | +6.3% (86) | insufficient sample |
| NFL | Spread | key_-7.5 | close | -22.1% (26) | -1.12 / -1.12 | — | -10.5% (86) | insufficient sample |
| ALL | Spread | home_dog_1_4.5 | early | -1.5% (3072) | -0.99 / -1.05 | +0.08 | -2.7% (5614) | priced out |
| NBA | Spread | home_dog_1_4.5 | early | -2.3% (489) | -0.53 / -0.55 | +0.43 | -5.9% (973) | priced out |
| NFL | Spread | home_dog_1_4.5 | early | -8.6% (206) | -1.27 / -1.24 | -0.12 | -5.9% (476) | priced out |
| NHL | Spread | home_dog_1_4.5 | early | -1.1% (1108) | -0.50 / -0.53 | -0.12 | -2.7% (2051) | priced out |
| MLB | Spread | home_dog_1_4.5 | early | -0.4% (1269) | -0.17 / -0.18 | +0.15 | -0.6% (2114) | priced out |
| ALL | Spread | home_dog_5plus | early | -2.8% (621) | -0.72 / -0.69 | -0.58 | -2.9% (1219) | priced out |
| NBA | Spread | home_dog_5plus | early | -4.3% (518) | -1.03 / -1.00 | -0.96 | -4.9% (961) | priced out |
| NFL | Spread | home_dog_5plus | early | +5.1% (103) | +0.54 / +0.53 | +2.03 | +4.7% (258) | positive, unconfirmed |
| NHL | Spread | home_dog_5plus | early | — (0) | — / — | — | — (0) | insufficient sample |
| MLB | Spread | home_dog_5plus | early | — (0) | — / — | — | — (0) | insufficient sample |
| NFL | Spread | favorite_7 | early | +2.6% (173) | +0.36 / +0.34 | +0.11 | +0.7% (474) | positive, unconfirmed |
| NFL | Spread | key_+3.5 | early | -16.4% (74) | -1.46 / -1.48 | -1.70 | -3.4% (176) | priced out |
| NFL | Spread | key_+7.5 | early | -28.3% (35) | -1.77 / -1.77 | -1.06 | -0.5% (89) | priced out |
| NFL | Spread | key_-7.5 | early | +23.3% (35) | +1.43 / +1.43 | +1.06 | -4.9% (89) | forward-only positive, unconfirmed |

### Forward median soft-book benchmarks

| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / NBA / Spread / favorite_12 / close / soft_median | 233 | 126 | -5.5% | -$12.79 | -0.88 / -0.79 | — | — | -5.9% | -8.0% | — / — | 0.964 / 1 |
| forward / ALL / Spread / home_dog_1_4.5 / close / soft_median | 2267 | 626 | -2.5% | -$56.76 | -1.44 / -1.49 | — | — | -2.6% | -2.7% | — / — | 0.7992 / 1 |
| forward / ALL / Total / top_decile_over / close / soft_median | 1471 | 561 | -3.8% | -$56.62 | -1.56 / -1.61 | — | — | -3.9% | -4.3% | — / — | 0.7699 / 1 |
| forward / NBA / Spread / favorite_12 / early / soft_median | 325 | 203 | -3.0% | -$9.87 | -0.58 / -0.53 | +0.31 | -3.9% | -3.3% | -4.8% | — / — | 0.964 / 1 |
| forward / ALL / Spread / home_dog_1_4.5 / early / soft_median | 3052 | 675 | -3.2% | -$96.72 | -2.11 / -2.25 | +0.08 | -4.0% | -3.2% | -3.3% | — / — | 0.6495 / 1 |
| forward / ALL / Total / top_decile_over / early / soft_median | 1955 | 614 | -7.9% | -$154.25 | -3.60 / -3.69 | -0.34 | -4.6% | -8.0% | -8.3% | — / — | 0.2999 / 0.2999 |
| forward / NFL / Spread / favorite_7 / close / soft_median | 90 | 65 | -2.5% | -$2.22 | -0.25 / -0.25 | — | — | -3.6% | -4.6% | — / — | 0.9952 / 1 |
| forward / ALL / Spread / home_dog_5plus / close / soft_median | 356 | 191 | -0.7% | -$2.55 | -0.14 / -0.15 | — | — | -1.0% | -1.5% | — / — | 1 / 1 |
| forward / ALL / Total / top_decile_under / close / soft_median | 1471 | 561 | -4.9% | -$72.23 | -1.98 / -2.04 | — | — | -5.0% | -5.3% | — / — | 0.6495 / 1 |
| forward / NFL / Spread / favorite_7 / early / soft_median | 173 | 81 | +0.5% | $0.86 | +0.07 / +0.06 | +0.11 | -4.6% | -0.1% | -2.2% | — / — | 1 / 1 |
| forward / ALL / Spread / home_dog_5plus / early / soft_median | 596 | 299 | -3.1% | -$18.77 | -0.81 / -0.79 | -0.57 | -5.3% | -3.3% | -3.9% | — / — | 0.964 / 1 |
| forward / ALL / Total / top_decile_under / early / soft_median | 1955 | 614 | -0.5% | -$10.04 | -0.24 / -0.25 | +0.34 | -4.0% | -0.6% | -0.8% | — / — | 0.9952 / 1 |
| forward / ALL / Spread / home_dog / close / soft_median | 2623 | 651 | -2.3% | -$59.31 | -1.37 / -1.43 | — | — | -2.3% | -2.4% | — / — | 0.7992 / 1 |
| forward / ALL / Total / bottom_decile_over / close / soft_median | 1414 | 516 | -4.0% | -$55.94 | -1.57 / -1.60 | — | — | -4.1% | -4.4% | — / — | 0.7699 / 1 |
| forward / ALL / Spread / home_dog / early / soft_median | 3649 | 689 | -3.1% | -$114.58 | -2.23 / -2.31 | +0.00 | -4.1% | -3.2% | -3.3% | — / — | 0.6495 / 1 |
| forward / ALL / Total / bottom_decile_over / early / soft_median | 2001 | 611 | -2.3% | -$46.53 | -1.12 / -1.09 | +0.62 | -3.3% | -2.4% | -2.7% | — / — | 0.8924 / 1 |
| forward / NBA / Spread / favorite_10 / close / soft_median | 363 | 161 | -3.1% | -$11.37 | -0.63 / -0.61 | — | — | -3.4% | -4.7% | — / — | 0.964 / 1 |
| forward / NFL / Spread / favorite_10 / close / soft_median | 33 | 30 | +27.0% | $8.90 | +1.70 / +1.78 | — | — | +24.8% | +22.9% | — / — | 0.7584 / 1 |
| forward / ALL / Total / bottom_decile_under / close / soft_median | 1414 | 516 | -4.6% | -$65.73 | -1.84 / -1.88 | — | — | -4.7% | -5.1% | — / — | 0.699 / 1 |
| forward / NBA / Spread / favorite_10 / early / soft_median | 540 | 271 | -4.1% | -$22.23 | -1.01 / -0.98 | +0.53 | -3.8% | -4.3% | -5.2% | — / — | 0.9273 / 1 |
| forward / NFL / Spread / favorite_10 / early / soft_median | 57 | 40 | -1.0% | -$0.59 | -0.08 / -0.07 | -0.32 | -4.9% | -2.8% | -4.5% | — / — | 1 / 1 |
| forward / ALL / Total / bottom_decile_under / early / soft_median | 2001 | 611 | -5.9% | -$118.18 | -2.71 / -2.65 | -0.62 | -5.4% | -6.0% | -6.3% | — / — | 0.6468 / 1 |

## Seasonal breakdown

Descriptive net ROI (bets) by starting-year season at the best available price.

| Track | Sport | Market | Signal | Phase | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| T1 | NBA | Spread | rest_diff_2 | early | — | +24.0% (96) | +0.6% (102) | +7.4% (74) | +20.3% (95) | +4.0% (83) | -13.4% (20) |
| T1 | NHL | Spread | rest_diff_2 | early | — | +15.8% (152) | +5.3% (129) | +16.7% (134) | +11.7% (179) | -9.1% (125) | -9.3% (95) |
| T1 | ALL | Spread | rest_diff_2 | early | — | +19.0% (248) | +3.3% (231) | +13.4% (208) | +14.7% (274) | -3.9% (208) | -10.0% (115) |
| T1 | NBA | Spread | rest_diff_3 | early | — | +8.6% (18) | +29.3% (19) | -3.1% (14) | +39.1% (16) | -36.5% (15) | — |
| T1 | NHL | Spread | rest_diff_3 | early | — | +10.5% (61) | +34.5% (35) | +2.5% (41) | +35.5% (47) | +6.3% (25) | -5.7% (23) |
| T1 | ALL | Spread | rest_diff_3 | early | — | +10.1% (79) | +32.7% (54) | +1.1% (55) | +36.4% (63) | -9.7% (40) | -5.7% (23) |
| T1 | NBA | Spread | road_b2b | early | — | -0.8% (120) | -3.4% (124) | -10.6% (116) | +7.7% (150) | -1.8% (135) | -3.3% (14) |
| T1 | NHL | Spread | road_b2b | early | — | +14.6% (128) | +3.0% (147) | +12.1% (117) | +1.4% (218) | -1.7% (197) | +12.8% (84) |
| T1 | ALL | Spread | road_b2b | early | — | +7.2% (248) | +0.1% (271) | +0.8% (233) | +4.0% (368) | -1.7% (332) | +10.5% (98) |
| T1 | NBA | Total | both_tired | early | — | -5.3% (123) | -3.7% (131) | +7.2% (166) | +2.4% (237) | -5.8% (204) | -25.9% (13) |
| T1 | NHL | Total | both_tired | early | — | -21.5% (99) | +0.9% (98) | +4.2% (90) | +12.6% (134) | +7.6% (210) | -6.5% (57) |
| T1 | ALL | Total | both_tired | early | — | -12.5% (222) | -1.7% (229) | +6.1% (256) | +6.1% (371) | +0.9% (414) | -10.1% (70) |
| T1 | NBA | Total | road_3in4 | early | — | -1.8% (201) | -6.5% (236) | -2.4% (221) | +2.6% (317) | -8.7% (288) | +4.6% (22) |
| T1 | NHL | Total | road_3in4 | early | — | -8.6% (164) | +2.2% (195) | +5.1% (162) | -1.9% (273) | +1.8% (303) | -15.2% (109) |
| T1 | NBA | Total | road_b2b | early | — | -1.5% (151) | -9.9% (154) | +3.3% (154) | +4.2% (211) | -6.1% (186) | +15.2% (15) |
| T1 | NHL | Total | road_b2b | early | — | -9.4% (166) | -2.0% (186) | +7.6% (147) | +7.9% (277) | -3.7% (269) | -4.7% (112) |
| T1 | ALL | Total | road_b2b | early | — | -5.6% (317) | -5.6% (340) | +5.4% (301) | +6.3% (488) | -4.7% (455) | -2.4% (127) |
| T1 | NBA | Spread | altitude_b2b | early | — | +9.7% (7) | +23.2% (8) | +27.3% (6) | -3.0% (5) | -3.7% (10) | -100.0% (1) |
| T1 | NHL | Spread | altitude_b2b | early | — | +124.0% (2) | +125.5% (2) | +47.4% (5) | +25.0% (12) | +45.6% (13) | +35.3% (7) |
| T1 | ALL | Spread | altitude_b2b | early | — | +35.1% (9) | +43.7% (10) | +36.5% (11) | +16.8% (17) | +24.2% (23) | +18.4% (8) |
| T1 | NBA | Spread | road_b2b_3in4 | early | — | +3.2% (87) | -1.7% (94) | -8.3% (89) | +10.5% (107) | -0.9% (97) | +7.9% (9) |
| T1 | NHL | Spread | road_b2b_3in4 | early | — | +22.8% (73) | -4.2% (95) | +19.5% (75) | -0.8% (125) | -0.3% (132) | +15.8% (51) |
| T1 | ALL | Spread | road_b2b_3in4 | early | — | +12.2% (160) | -3.0% (189) | +4.4% (164) | +4.4% (232) | -0.5% (229) | +14.6% (60) |
| T1 | NBA | Spread | home_rested | early | — | +4.5% (124) | -4.2% (167) | -10.7% (101) | -4.0% (157) | +3.4% (167) | -6.5% (35) |
| T1 | NHL | Spread | home_rested | early | — | -0.6% (183) | -5.4% (165) | +8.4% (164) | +13.6% (264) | -11.5% (216) | +0.0% (151) |
| T1 | ALL | Spread | home_rested | early | — | +1.4% (307) | -4.8% (332) | +1.1% (265) | +7.1% (421) | -5.0% (383) | -1.2% (186) |
| T1 | NBA | Spread | road_tired | early | — | +2.9% (189) | +5.3% (222) | -8.3% (176) | +2.2% (246) | +7.8% (238) | -33.0% (26) |
| T1 | NHL | Spread | road_tired | early | — | +1.7% (176) | +6.4% (205) | +3.7% (157) | +2.8% (314) | -1.6% (255) | -1.0% (121) |
| T1 | ALL | Spread | road_tired | early | — | +2.3% (365) | +5.9% (427) | -2.6% (333) | +2.5% (560) | +2.9% (493) | -6.6% (147) |
| T1 | NBA | Total | road_b2b_3in4 | early | — | -7.9% (111) | -6.1% (119) | -7.4% (113) | +9.1% (154) | -4.7% (135) | -4.4% (10) |
| T1 | NHL | Total | road_b2b_3in4 | early | — | -11.8% (104) | +0.1% (123) | +8.3% (102) | +3.0% (158) | +3.3% (191) | -17.8% (72) |
| T1 | NBA | Total | any_road_tired | early | — | -1.2% (312) | -7.0% (353) | +5.1% (342) | -0.7% (483) | -4.1% (442) | -1.5% (39) |
| T1 | NHL | Total | any_road_tired | early | — | -9.2% (275) | -0.1% (303) | +2.1% (247) | +3.0% (449) | +0.9% (465) | -5.2% (178) |
| T1 | ALL | Total | any_road_tired | early | — | -5.0% (587) | -3.8% (656) | +3.8% (589) | +1.1% (932) | -1.5% (907) | -4.6% (217) |
| T1 | NBA | Total | rest_diff_3 | early | — | -45.5% (18) | -48.6% (19) | +37.8% (14) | -3.8% (16) | +14.9% (15) | — |
| T1 | NHL | Total | rest_diff_3 | early | — | -14.9% (61) | -3.9% (35) | -2.8% (41) | -6.8% (47) | -11.7% (25) | -4.7% (23) |
| T1 | NBA | Total | altitude_b2b | early | — | -12.9% (9) | -13.8% (9) | +6.9% (9) | -36.6% (9) | -31.1% (14) | +86.2% (1) |
| T1 | NHL | Total | altitude_b2b | early | — | +24.7% (3) | +96.5% (2) | +21.8% (5) | -2.7% (14) | -16.4% (14) | -59.2% (9) |
| T1 | NBA | Total | road_4in6 | early | — | -5.3% (225) | -4.3% (273) | +5.5% (253) | -4.9% (351) | -1.5% (333) | -18.9% (26) |
| T1 | NHL | Total | road_4in6 | early | — | -12.8% (164) | -2.4% (185) | -1.1% (155) | +6.1% (236) | +6.8% (321) | -12.7% (97) |
| T1 | NBA | Spread | road_rested_2 | early | — | +11.0% (43) | -12.3% (30) | +12.0% (33) | +14.5% (42) | +5.0% (32) | -14.2% (9) |
| T1 | NHL | Spread | road_rested_2 | early | — | +19.6% (48) | +18.8% (32) | +33.9% (49) | +18.0% (58) | -9.6% (35) | -22.5% (16) |
| T2 | ALL | Spread | consensus:prob3 | delayed | +8.7% (42) | +10.3% (75) | +11.9% (96) | -2.9% (90) | -3.2% (154) | -8.5% (183) | -13.4% (37) |
| T2 | ALL | Total | consensus:prob4 | delayed | +12.4% (47) | -25.2% (60) | +20.7% (81) | -5.8% (47) | -1.8% (143) | -11.5% (156) | -10.9% (37) |
| T2 | ALL | Spread | sharp:line1 | delayed | -1.8% (39) | +14.1% (84) | +16.2% (65) | +6.9% (63) | -18.1% (66) | -16.0% (119) | -11.9% (17) |
| T2 | ALL | Total | consensus:prob5 | delayed | +21.9% (29) | -40.3% (23) | +15.2% (38) | -0.3% (29) | -0.9% (88) | +0.6% (105) | -23.5% (18) |
| T2 | ALL | Spread | sharp:prob3 | delayed | +2.5% (36) | +5.9% (91) | +24.6% (56) | +11.6% (47) | -19.9% (59) | -7.1% (104) | -17.0% (14) |
| T2 | ALL | Total | consensus:prob3 | delayed | +10.1% (55) | -19.0% (93) | +10.5% (129) | -0.4% (98) | -3.4% (252) | -9.2% (234) | -10.8% (65) |
| T2 | ALL | Total | sharp:line1.5 | delayed | +15.7% (33) | -14.0% (73) | +5.9% (55) | -14.3% (59) | -21.9% (66) | +9.5% (113) | -21.8% (15) |
| T2 | ALL | Total | sharp:line1 | delayed | -5.3% (62) | -4.7% (186) | -11.4% (138) | -0.4% (165) | -11.3% (140) | +4.0% (197) | -14.8% (41) |
| T2 | ALL | Total | sharp:line2 | delayed | +17.2% (21) | -33.7% (35) | +18.4% (32) | -2.3% (26) | -10.0% (39) | +7.6% (72) | -18.4% (12) |
| T2 | ALL | Total | sharp:prob3 | delayed | +12.1% (41) | -21.4% (119) | +2.4% (117) | -2.1% (115) | -2.9% (134) | -4.8% (152) | -10.7% (55) |
| T2 | ALL | Spread | consensus:line1 | delayed | +13.2% (55) | +4.2% (103) | +5.3% (129) | -3.5% (119) | -4.4% (181) | -5.1% (252) | -8.0% (66) |
| T2 | ALL | Spread | sharp:line2 | delayed | -26.1% (8) | -2.5% (22) | -13.3% (22) | +8.5% (19) | -28.7% (28) | -23.2% (37) | -9.1% (8) |
| T2 | ALL | Total | consensus:line2 | delayed | +17.9% (30) | -21.4% (37) | +19.3% (48) | -15.0% (25) | -2.0% (95) | -3.3% (146) | +1.3% (23) |
| T2 | ALL | Total | consensus:line1 | delayed | +4.4% (75) | -11.8% (168) | +6.2% (175) | -0.9% (176) | -7.1% (326) | +2.5% (424) | -3.1% (74) |
| T2 | ALL | Spread | consensus:prob4 | delayed | +15.8% (30) | +11.8% (46) | +12.1% (70) | -4.4% (65) | -7.8% (104) | -6.7% (112) | -16.9% (25) |
| T2 | ALL | Spread | sharp:prob4 | delayed | +15.5% (25) | +4.7% (50) | +1.6% (29) | +2.8% (28) | -36.8% (36) | -8.7% (67) | -14.1% (9) |
| T2 | ALL | Total | sharp:prob4 | delayed | +17.1% (31) | -34.1% (56) | +18.3% (72) | +0.8% (46) | -3.2% (79) | -0.2% (94) | -19.6% (30) |
| T2 | ALL | Spread | consensus:line1.5 | delayed | +7.8% (34) | +10.0% (42) | +3.6% (73) | -5.6% (72) | -9.8% (105) | +1.6% (122) | -15.9% (42) |
| T2 | ALL | Spread | consensus:prob5 | delayed | +10.3% (19) | +19.2% (28) | -8.4% (47) | -5.8% (37) | -6.8% (71) | -12.2% (81) | -14.3% (22) |
| T2 | ALL | Spread | sharp:prob5 | delayed | +18.0% (11) | +1.7% (33) | -19.1% (17) | +4.7% (20) | -37.6% (28) | -13.2% (48) | -21.1% (5) |
| T2 | ALL | Total | sharp:prob5 | delayed | +13.3% (20) | -16.2% (28) | +34.3% (34) | -7.5% (21) | +7.9% (44) | -3.2% (64) | -27.0% (16) |
| T2 | ALL | Spread | consensus:line2 | delayed | -6.8% (16) | +12.5% (29) | -7.7% (46) | -4.7% (45) | -12.7% (74) | -5.6% (90) | -20.5% (37) |
| T2 | ALL | Spread | sharp:line1.5 | delayed | -1.3% (28) | -2.6% (36) | -3.4% (34) | +24.4% (26) | -27.1% (38) | -11.0% (64) | -33.9% (11) |
| T2 | ALL | Total | consensus:line1.5 | delayed | +10.2% (48) | -8.3% (82) | +9.0% (99) | -8.9% (66) | -12.4% (158) | -3.9% (176) | -2.9% (30) |
| T3 | NBA | Spread | home_dog | close | — | -6.9% (280) | +1.7% (281) | -15.1% (286) | -2.2% (31) | +0.5% (441) | -0.9% (94) |
| T3 | NFL | Spread | home_dog | close | +12.5% (102) | -0.9% (110) | +9.1% (103) | -8.2% (101) | -19.2% (54) | +6.0% (49) | -1.4% (49) |
| T3 | NHL | Spread | home_dog | close | — | -5.8% (285) | -8.0% (276) | -1.9% (314) | +1.3% (396) | +10.7% (234) | -7.1% (187) |
| T3 | MLB | Spread | home_dog | close | — | — | -1.1% (380) | +0.6% (404) | -4.4% (374) | -0.2% (363) | +0.3% (356) |
| T3 | NBA | Total | bottom_decile_under | close | — | -6.5% (170) | -2.9% (20) | -23.8% (69) | +28.1% (3) | -8.6% (19) | -22.7% (25) |
| T3 | NFL | Total | bottom_decile_under | close | -0.4% (4) | +4.0% (17) | +3.1% (54) | -0.0% (75) | -31.6% (20) | -11.7% (9) | +9.9% (30) |
| T3 | NHL | Total | bottom_decile_under | close | — | +1.6% (270) | -7.2% (79) | +2.4% (97) | +1.5% (334) | -11.4% (116) | -1.8% (55) |
| T3 | MLB | Total | bottom_decile_under | close | — | — | -7.4% (373) | -10.5% (141) | -5.3% (292) | +5.0% (242) | -4.4% (269) |
| T3 | NFL | Spread | key_-2.5 | close | -3.3% (18) | -28.1% (27) | +22.1% (35) | -10.4% (30) | +21.3% (25) | -2.7% (12) | +34.8% (10) |
| T3 | NBA | Spread | home_dog | early | — | -10.1% (307) | +1.9% (303) | -14.2% (317) | -3.3% (459) | -2.6% (473) | -7.0% (76) |
| T3 | NFL | Spread | home_dog | early | -0.7% (107) | -5.0% (107) | +4.4% (104) | -2.2% (107) | -8.5% (105) | +2.0% (116) | -6.6% (88) |
| T3 | NHL | Spread | home_dog | early | — | -4.6% (307) | -7.4% (301) | -2.0% (335) | +0.7% (475) | +1.1% (424) | -9.5% (209) |
| T3 | MLB | Spread | home_dog | early | — | — | +0.7% (408) | -2.3% (437) | -5.3% (441) | +1.7% (427) | +2.8% (401) |
| T3 | NBA | Total | bottom_decile_under | early | — | -3.9% (181) | +29.8% (24) | -13.0% (69) | +1.9% (64) | +2.5% (15) | -24.2% (18) |
| T3 | NFL | Total | bottom_decile_under | early | -23.6% (5) | -10.9% (11) | +8.4% (41) | -3.9% (74) | -18.3% (40) | +3.5% (30) | +14.5% (30) |
| T3 | NHL | Total | bottom_decile_under | early | — | -2.1% (300) | -16.0% (70) | +0.6% (97) | -2.0% (492) | -3.7% (388) | -15.8% (102) |
| T3 | MLB | Total | bottom_decile_under | early | — | — | -4.2% (388) | -3.9% (148) | -6.5% (276) | +11.0% (246) | -17.4% (305) |
| T3 | NFL | Spread | key_-2.5 | early | -4.6% (24) | +3.9% (24) | +1.5% (34) | -7.8% (27) | -19.7% (38) | -10.6% (34) | -22.0% (32) |
| T3 | NBA | Total | bottom_decile_over | close | — | +5.4% (170) | -7.7% (20) | +19.5% (69) | -33.0% (3) | +1.8% (19) | +17.4% (25) |
| T3 | NFL | Total | bottom_decile_over | close | -0.2% (4) | -8.5% (17) | -7.2% (54) | -5.6% (75) | +26.5% (20) | +7.6% (9) | -15.7% (30) |
| T3 | NHL | Total | bottom_decile_over | close | — | -5.8% (270) | +1.8% (79) | -3.5% (97) | -4.6% (334) | +8.4% (116) | -6.8% (55) |
| T3 | MLB | Total | bottom_decile_over | close | — | — | +5.0% (373) | +7.5% (141) | +2.5% (292) | -9.8% (242) | -0.2% (269) |
| T3 | NBA | Total | top_decile_over | close | — | -19.0% (24) | -16.9% (98) | +1.5% (143) | -51.3% (8) | +3.2% (207) | -37.2% (3) |
| T3 | NFL | Total | top_decile_over | close | -6.4% (55) | +0.9% (32) | -37.2% (14) | -72.4% (7) | +61.9% (6) | +17.7% (10) | +26.0% (17) |
| T3 | NHL | Total | top_decile_over | close | — | +8.3% (220) | -5.1% (450) | -12.0% (437) | -5.7% (278) | -4.5% (251) | -0.6% (248) |
| T3 | MLB | Total | top_decile_over | close | — | — | +5.6% (121) | +9.7% (264) | +3.5% (123) | -6.3% (161) | +0.7% (159) |
| T3 | NFL | Spread | key_-3.5 | close | -26.9% (19) | -7.2% (30) | +19.2% (25) | +15.2% (21) | +26.5% (11) | +17.2% (17) | -24.9% (21) |
| T3 | NBA | Total | bottom_decile_over | early | — | +1.7% (181) | -30.7% (24) | +12.8% (69) | -10.5% (64) | -10.6% (15) | +16.9% (18) |
| T3 | NFL | Total | bottom_decile_over | early | +17.0% (5) | +5.6% (11) | -15.5% (41) | -0.8% (74) | +11.4% (40) | -10.6% (30) | -12.1% (30) |
| T3 | NHL | Total | bottom_decile_over | early | — | -2.1% (300) | +16.4% (70) | -1.6% (97) | -3.4% (492) | -2.3% (388) | +8.3% (102) |
| T3 | MLB | Total | bottom_decile_over | early | — | — | -0.3% (388) | -0.3% (148) | +2.3% (276) | -15.9% (246) | +14.7% (305) |
| T3 | NBA | Total | top_decile_over | early | — | -20.3% (22) | -16.7% (99) | +3.7% (156) | +1.1% (129) | -12.2% (194) | -80.7% (10) |
| T3 | NFL | Total | top_decile_over | early | -24.0% (61) | -28.6% (35) | -41.4% (10) | -76.1% (8) | +95.1% (3) | -5.0% (8) | +39.6% (11) |
| T3 | NHL | Total | top_decile_over | early | — | +10.3% (219) | -0.8% (498) | -8.6% (441) | -13.8% (327) | -5.8% (488) | +1.3% (312) |
| T3 | MLB | Total | top_decile_over | early | — | — | +13.0% (116) | +9.4% (260) | -9.9% (129) | -8.3% (176) | -0.6% (177) |
| T3 | NFL | Spread | key_-3.5 | early | -36.6% (25) | +12.3% (30) | -14.5% (25) | -11.4% (22) | +27.9% (26) | -4.4% (27) | +11.9% (21) |
| T3 | NBA | Total | top_decile_under | close | — | +14.5% (24) | +12.6% (98) | -4.1% (143) | +45.9% (8) | -6.2% (207) | +27.3% (3) |
| T3 | NFL | Total | top_decile_under | close | +6.2% (55) | -3.5% (32) | +46.6% (14) | +68.9% (7) | -68.8% (6) | -21.7% (10) | -30.7% (17) |
| T3 | NHL | Total | top_decile_under | close | — | -10.8% (220) | +1.0% (450) | +6.8% (437) | +3.9% (278) | -0.1% (251) | -5.2% (248) |
| T3 | MLB | Total | top_decile_under | close | — | — | -6.3% (121) | -11.6% (264) | -7.6% (123) | +2.6% (161) | -2.9% (159) |
| T3 | NBA | Spread | favorite_10 | close | — | -15.3% (119) | -0.2% (113) | -0.7% (160) | +6.5% (20) | +2.4% (301) | -26.1% (42) |
| T3 | NFL | Spread | favorite_10 | close | -13.7% (32) | +18.9% (52) | -29.3% (37) | +5.2% (35) | +31.0% (9) | +47.8% (11) | +25.7% (13) |
| T3 | NBA | Spread | favorite_12 | close | — | -18.5% (58) | +12.8% (43) | -5.5% (86) | -47.3% (11) | +3.8% (203) | -49.6% (19) |
| T3 | NFL | Spread | key_+2.5 | close | +0.4% (18) | +25.4% (27) | -26.4% (35) | +6.9% (30) | -27.8% (25) | +0.7% (12) | -41.5% (10) |
| T3 | NFL | Spread | key_+6.5 | close | +19.9% (10) | +21.2% (16) | -12.7% (18) | +11.7% (7) | -10.5% (9) | +100.0% (1) | -1.5% (8) |
| T3 | NFL | Spread | key_-6.5 | close | -20.2% (10) | -26.7% (16) | +9.1% (18) | -17.1% (7) | +8.0% (9) | -100.0% (1) | -2.0% (8) |
| T3 | NBA | Total | top_decile_under | early | — | +15.6% (22) | +12.2% (99) | -8.6% (156) | -4.0% (129) | +4.9% (194) | +73.7% (10) |
| T3 | NFL | Total | top_decile_under | early | +20.7% (61) | +22.3% (35) | +34.8% (10) | +67.8% (8) | -100.0% (3) | -3.9% (8) | -29.1% (11) |
| T3 | NHL | Total | top_decile_under | early | — | -13.8% (219) | -3.1% (498) | +3.4% (441) | +7.6% (327) | -0.4% (488) | -6.3% (312) |
| T3 | MLB | Total | top_decile_under | early | — | — | -12.7% (116) | -13.3% (260) | +5.4% (129) | +4.9% (176) | -1.6% (177) |
| T3 | NBA | Spread | favorite_10 | early | — | -18.0% (122) | +9.5% (106) | -2.7% (168) | +2.0% (247) | +0.9% (287) | -43.9% (31) |
| T3 | NFL | Spread | favorite_10 | early | -5.1% (33) | +33.0% (47) | -6.5% (23) | +23.7% (25) | -10.8% (13) | +6.2% (23) | -3.6% (21) |
| T3 | NBA | Spread | favorite_12 | early | — | -11.1% (58) | +13.8% (44) | +0.5% (93) | +0.9% (141) | +2.8% (182) | -52.3% (16) |
| T3 | NFL | Spread | key_+2.5 | early | -1.3% (24) | -7.7% (24) | -7.7% (34) | +2.9% (27) | +15.2% (38) | +4.7% (34) | +17.0% (32) |
| T3 | NFL | Spread | key_+6.5 | early | -18.1% (24) | +12.4% (14) | +29.5% (18) | +4.0% (15) | +46.6% (16) | -8.1% (17) | -7.8% (15) |
| T3 | NFL | Spread | key_-6.5 | early | +12.0% (24) | -17.1% (14) | -36.1% (18) | -9.7% (15) | -51.7% (16) | +4.2% (17) | +2.4% (15) |
| T3 | NBA | Spread | home_dog_1_4.5 | close | — | -13.6% (163) | -1.9% (157) | -12.1% (140) | -2.5% (18) | +2.0% (196) | -15.0% (45) |
| T3 | NFL | Spread | home_dog_1_4.5 | close | +15.6% (54) | +0.8% (62) | +0.2% (68) | -12.6% (76) | -28.2% (36) | -4.9% (34) | +4.7% (33) |
| T3 | NHL | Spread | home_dog_1_4.5 | close | — | -5.8% (285) | -8.0% (276) | -1.9% (314) | +1.3% (396) | +10.7% (234) | -7.1% (187) |
| T3 | MLB | Spread | home_dog_1_4.5 | close | — | — | -1.1% (380) | +0.6% (404) | -4.4% (374) | -0.2% (363) | +0.3% (356) |
| T3 | NBA | Spread | home_dog_5plus | close | — | +2.4% (117) | +6.4% (124) | -18.0% (146) | -1.6% (13) | -0.8% (245) | +12.1% (49) |
| T3 | NFL | Spread | home_dog_5plus | close | +9.0% (48) | -3.1% (48) | +26.3% (35) | +5.4% (25) | -1.1% (18) | +30.5% (15) | -14.0% (16) |
| T3 | NHL | Spread | home_dog_5plus | close | — | — | — | — | — | — | — |
| T3 | MLB | Spread | home_dog_5plus | close | — | — | — | — | — | — | — |
| T3 | NFL | Spread | favorite_7 | close | -1.7% (87) | +9.0% (105) | -21.2% (68) | +6.2% (67) | +9.5% (30) | +1.1% (30) | -8.6% (30) |
| T3 | NFL | Spread | key_+3.5 | close | +22.0% (19) | +3.1% (30) | -22.7% (25) | -16.9% (21) | -29.3% (11) | -22.3% (17) | +21.0% (21) |
| T3 | NFL | Spread | key_+7.5 | close | +6.0% (27) | -36.0% (15) | +13.0% (10) | +44.1% (8) | -5.7% (10) | +4.7% (11) | +87.9% (5) |
| T3 | NFL | Spread | key_-7.5 | close | -9.9% (27) | +35.8% (15) | -21.0% (10) | -48.4% (8) | +1.4% (10) | -8.2% (11) | -100.0% (5) |
| T3 | NBA | Spread | home_dog_1_4.5 | early | — | -18.0% (169) | +1.1% (166) | -11.4% (149) | +0.2% (217) | -0.0% (233) | -30.1% (39) |
| T3 | NFL | Spread | home_dog_1_4.5 | early | -4.0% (62) | -6.1% (66) | -6.0% (68) | -0.1% (74) | -16.2% (80) | -4.3% (68) | -3.1% (58) |
| T3 | NHL | Spread | home_dog_1_4.5 | early | — | -4.6% (307) | -7.4% (301) | -2.0% (335) | +0.7% (475) | +1.1% (424) | -9.5% (209) |
| T3 | MLB | Spread | home_dog_1_4.5 | early | — | — | +0.7% (408) | -2.3% (437) | -5.3% (441) | +1.7% (427) | +2.8% (401) |
| T3 | NBA | Spread | home_dog_5plus | early | — | -0.5% (138) | +2.8% (137) | -16.7% (168) | -6.5% (242) | -5.1% (240) | +15.4% (36) |
| T3 | NFL | Spread | home_dog_5plus | early | +3.7% (45) | -3.2% (41) | +24.1% (36) | -6.8% (33) | +16.0% (25) | +11.0% (48) | -13.3% (30) |
| T3 | NHL | Spread | home_dog_5plus | early | — | — | — | — | — | — | — |
| T3 | MLB | Spread | home_dog_5plus | early | — | — | — | — | — | — | — |
| T3 | NFL | Spread | favorite_7 | early | -14.2% (81) | +14.1% (89) | -5.8% (69) | +2.7% (62) | +1.4% (53) | -0.5% (69) | +8.2% (51) |
| T3 | NFL | Spread | key_+3.5 | early | +31.5% (25) | -16.9% (30) | +8.2% (25) | +5.7% (22) | -33.5% (26) | +1.1% (27) | -17.7% (21) |
| T3 | NFL | Spread | key_+7.5 | early | +6.4% (18) | -10.7% (13) | +33.5% (10) | +49.1% (13) | -17.3% (7) | -26.7% (21) | -44.2% (7) |
| T3 | NFL | Spread | key_-7.5 | early | -11.4% (18) | +7.1% (13) | -41.3% (10) | -55.9% (13) | +13.2% (7) | +21.9% (21) | +37.8% (7) |

## Verification and coverage

{
  "details": {
    "schedule": {
      "unique_schedule_games": 14295,
      "feature_counts": {
        "home_rested": 1906,
        "rest_diff_2": 1303,
        "road_rested_2": 436,
        "road_tired": 2351,
        "road_b2b": 2086,
        "road_b2b_3in4": 1434,
        "road_3in4": 2541,
        "any_road_tired": 3958,
        "road_4in6": 2665,
        "both_tired": 1607,
        "rest_diff_3": 318,
        "altitude_b2b": 99
      },
      "afl21_rest_comparison": {
        "checked": 21914,
        "mismatches": 0
      }
    },
    "movement_coverage": {
      "sharp": 28428,
      "consensus": 36751
    },
    "deciles": {
      "NBA": {
        "low": 214.0,
        "high": 237.5,
        "train_n": 2508
      },
      "NFL": {
        "low": 40.5,
        "high": 52.0,
        "train_n": 1118
      },
      "NHL": {
        "low": 5.5,
        "high": 6.5,
        "train_n": 2565
      },
      "MLB": {
        "low": 7.5,
        "high": 9.5,
        "train_n": 2215
      }
    }
  },
  "full_file_date_checks": {
    "full/events.parquet": {
      "rows": 12158,
      "max": "2026-12-26",
      "rows_ge_2026_12_27": 0
    },
    "full/games21.parquet": {
      "rows": 18671,
      "max": "2026-12-26",
      "rows_ge_2026_12_27": 0
    },
    "full/planned_scores.parquet": {
      "rows": 10899,
      "max": "2026-10-07",
      "rows_ge_2026_12_27": 0
    },
    "full/public_scores.parquet": {
      "rows": 23263,
      "max": "2026-10-28",
      "rows_ge_2026_12_27": 0
    },
    "full/quotes21.parquet": {
      "rows": 765089,
      "max": "2026-12-26",
      "rows_ge_2026_12_27": 0
    },
    "full/schedule21.parquet": {
      "rows": 15565,
      "max": "2026-12-25",
      "rows_ge_2026_12_27": 0
    }
  }
}

Protected live databases and services were not accessed. No live models were edited, no bets were placed, and nothing was pushed to git.

## Recommendation for AFL-23

AFL-23 should return to pre-placement prediction of high-probability Kalshi leg busts and correlated ticket exposure, using real Kalshi prices and strictly causal player-availability data. Close the contrarian-fade branch and broad structural-bias sweeps. Retain the NBA/NHL >=3-day rest-advantage spread only as a frozen prospective paper watchlist rule, because it lost in both 2025 and 2026.

AFL-23 was not launched.
