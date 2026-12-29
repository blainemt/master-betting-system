# CoS-065 Track 1A — Loss Autopsy: >=80% / >=90% busted-leg catalog

Results & Grading, generated 2026-12-23 17:47 PT. Kalshi snapshot for tonight's legs: 17:45:49 PT (read-only public GETs). ESPN live box scores pulled about 17:45 PT.
Scope: historical settled tickets in `data/real_kalshi_combos.jsonl` plus the 20 tickets open on Kalshi at check time. Research only: 0 live wiring, no bets placed/amended/cancelled, `data/real_kalshi_combos.jsonl` not modified.

Files in this folder:
- `bust_catalog.csv` / `bust_catalog.json`: every busted leg that was >=80% on model or market (historical + tonight). Tonight misses whose placement probability is unknown are in `tonight_misses_outside_ge80_catalog.csv` and in the JSON under `tonight_misses_outside_ge80_catalog`.
- `bucket_summary.csv` / `bucket_summary.json`: denominators and bust rates by sport x stat_type x side x bucket, separately for market price (`bucket_basis=market`) and model (`bucket_basis=model`).
- `build_catalog.py`, `report_tables.py`, `report_tables.json`: reproducible build and derived tables.
- Raw inputs cached outside the repo in `/tmp/cos065/` (Kalshi market objects, compact ESPN extracts).

## 1. Bottom line (blunt)

1. Legs priced or modelled at >=80% did not hit anywhere near "every ticket wins". Historical unique legs with market ask >=80%: 5,203 graded, 585 busts, realized hit rate **88.76%** vs mean ask 88.97%. Unique legs with model >=80%: 3,447 graded, 430 busts, hit rate **87.53%** vs mean model 88.37%. At >=90% market: 2,508 graded, 188 busts, hit rate **92.50%** vs mean ask 92.78%. At >=90% model: 1,330 graded, 120 busts, hit rate **90.98%** vs mean model 92.79% (model overconfident by 1.8 points at >=90%). Confidence: high (Kalshi results).
2. The single biggest structural failure is the **inclusive N+ boundary on NO legs**. Of 391 historical NO busts on threshold markets with a known margin, **193 (49.4%) landed exactly on N** (actual == N, margin 0). Another 56 missed by exactly 1. Confidence: high.
3. Low-count discrete NO legs (<=4 AST / 3PM / STL / BLK / STL+BLK, NHL goals/assists/points, anytime TD, receptions) are 173 of 659 historical catalog busts (26.3%); 133 of those 173 landed exactly on N. NHL **2+ points NO** alone is 78 NO busts, 53 of them landing on exactly 2 points. Confidence: high.
4. Tonight (Dec 23), all 7 >=80% busts so far are **NBA NO props**, 4 of them landing exactly on the line. **Ryan Kalkbrenner 4+ AST NO** is finalized by Kalshi (result YES, 6 assists; model_p 0.9474, ask 0.92) on D23_LAD_100. **Christian Anderson Jr. 4+ AST NO** is busted in-game (5 assists, Kalshi still active, YES bid 0.99) on D22_LOCK_250 and D22_P80_250 (ask 0.82, no model_p recorded). Confidence: high.
5. Busts are spread across many buckets: no single sport x stat x side bucket exceeds 18.2% of >=80% busts. The top drivers are NHL points NO, NBA REB YES, NBA PTS NO/YES, NBA 3PM, NBA AST, and NCAAB totals YES. Confidence: high on counts.

## 2. Data coverage, deduplication, definitions

- **Source rows:** latest `row_type == "leg_grades"` row per combo ticker (file order, last wins). 480 settled tickets, all 480 settled tickers covered. One leg was `unfinalized` in leg_grades (`KXNCAAMBGAME-26DEC23NJITWAG-WAG` YES, ticket U_S7SVMUUQQ); the Kalshi public market now shows result YES = hit, so it is counted as a hit.
- **Ticket-leg view:** every leg on every ticket's latest leg_grades row: 14,517 ticket-legs (11,867 hit, 2,555 miss, 95 void).
- **Unique leg-event view:** each `(market_ticker, side)` once: 8,628 unique legs (7,034 hit, 1,536 miss, 58 void). No `(market_ticker, side)` has conflicting outcomes across tickets.
- **Graded denominator** = hit + miss. `scalar` voids excluded. Decided: 14,422 ticket-legs, 8,570 unique legs.
- **Model probability hierarchy (`model_hier`):** `model_p` if present, else `p_cal`, else `cal_use`. `p_cal_ask_fallback` is ignored: it is only populated when `p_cal` is null and equals `side_ask` in all 2,113 ticket-legs where it appears. Unique legs by hierarchy source: model_p 4,045; p_cal 593; none 3,990. Legs whose `model_source` is a market fallback / Kalshi mid / live_ingame carry no model_p, so they are not scored as model.
- **Market probability:** `side_ask` as recorded at placement in leg_grades.
- **Unique-leg probability** = median of the non-null values recorded across the tickets holding that leg. Tier differs across tickets for 117 unique legs on ask and 20 on model; these are flagged in `notes`.
- **>=80% / >=90% universe:** reported three ways: **model** (`model_hier` >= threshold), **market** (`side_ask` >= threshold), **union** (either). Legs missing both model and ask: 1,966 unique legs, including 510 unique misses; these cannot be tiered and are not in any >=80% universe (listed as a coverage gap, not silently dropped).
- **Ticket-leg exposures:** a ticket-leg miss counts when that ticket-leg's own recorded probability meets the threshold.
- **Actual stat:** Kalshi `expiration_value` when numeric; otherwise ESPN public box scores / final scores (NFL player stats and TD columns, NFL/NHL final scores). Actuals were checked against the Kalshi result (actual >= N iff result YES) for threshold markets; spread `expiration_value` that is not signed for the named team is left blank. 4 historical catalog rows are tagged `actual_unavailable` (2 NFL rec_yds YES whose player is absent from the ESPN box, 1 NCAAF team total, 1 NCAAB spread YES whose expiration_value is not signed). ML rows have no numeric actual by definition (margin not applicable). All 391 NO threshold busts have a known margin.
- **bust_margin:** NO on N+: actual - N (0 = landed exactly on N). YES on N+: N - actual (1 = missed by 1). Spreads use the named team's signed margin vs N. ML rows: blank.
- **Failure-mode tags** are structural only, from ticker/line/actual/result. Game-context causes (teammate out, OT/garbage time, role flip, mid-game injury) were **not** checked, so every row has `context_verified=false` and `unverified_context`. Nothing was guessed.

## 3. Headline numbers (historical)

| Universe | View | Graded legs | Busts | Realized hit rate | Mean model | Mean ask |
|---|---|---|---|---|---|---|
| >=80% model | unique | 3,447 | 430 | 87.53% | 88.37% | 87.90% |
| >=80% market | unique | 5,203 | 585 | 88.76% | 87.19% | 88.97% |
| >=80% union | unique | 5,463 | 659 | 87.94% | 86.97% | 88.34% |
| >=90% model | unique | 1,330 | 120 | 90.98% | 92.79% | 91.14% |
| >=90% market | unique | 2,508 | 188 | 92.50% | 88.49% | 92.78% |
| >=90% union | unique | 2,846 | 229 | 91.95% | 89.06% | 92.04% |
| >=80% model | ticket-leg | 5,602 | 743 | 86.74% | 88.62% | 87.74% |
| >=80% market | ticket-leg | 9,065 | 1,052 | 88.39% | 87.58% | 89.02% |
| >=80% union | ticket-leg | 9,597 | 1,211 | 87.38% | 87.29% | 88.31% |
| >=90% model | ticket-leg | 2,250 | 218 | 90.31% | 92.88% | 91.15% |
| >=90% market | ticket-leg | 4,458 | 377 | 91.54% | 88.84% | 92.75% |
| >=90% union | ticket-leg | 5,052 | 436 | 91.37% | 89.42% | 92.03% |
| all decided | unique | 8,570 | 1,536 | 82.08% | | |
| all decided | ticket-leg | 14,422 | 2,555 | 82.28% | | |

Strict `model_p` only (no p_cal/cal_use fallback), unique: >=80% 2,921 graded / 367 busts (87.44%); >=90% 1,114 / 99 (91.11%).

Catalog (`bust_catalog.csv`): 659 historical unique busts in the >=80% union, of which model >=80%: 430, market >=80%: 585, model >=90%: 120, market >=90%: 188, union >=90%: 229. Ticket-leg exposures for these legs on tickets where the ticket-leg itself qualified (union): 1,205.
Overlap: 74 busts are >=80% on model only (ask <80%), 51 are >=80% on market only (model <80%), 178 have no model probability (market >=80%). Every catalog bust has a recorded ask.
Slate dates covered: 2026-10-21 to 2026-12-22. 47 historical catalog rows are protected (PROT) markets.

Tonight adds 7 unique >=80% busts (12 ticket-leg exposures): see section 6. Combined catalog rows: 666.

Model vs market on historical catalog busts where both exist (481): mean model - ask = +0.68 points; model above ask by >3 points on 150, model below ask by >3 points on 76.

## 4. Top bust drivers (historical, unique legs)

Share = bucket busts / all busts in that universe. Denominator = all graded legs in the bucket (hits + misses).

### 4a. By sport x stat_type x side, market ask >=80%
| sport | stat | side | >=80% busts / graded | bust rate | share of >=80% market busts (585) | ticket-leg exposure share | >=90% busts / graded | share of >=90% market busts (188) |
|---|---|---|---|---|---|---|---|---|
| NHL | NHL_points | no | 66 / 633 | 10.43% | 11.28% | 12.64% | 9 / 186 | 4.79% |
| NBA | REB | yes | 54 / 621 | 8.70% | 9.23% | 7.60% | 20 / 360 | 10.64% |
| NBA | PTS | no | 40 / 376 | 10.64% | 6.84% | 4.94% | 12 / 188 | 6.38% |
| NBA | PTS | yes | 36 / 226 | 15.93% | 6.15% | 6.37% | 13 / 96 | 6.91% |
| NBA | 3PM | yes | 34 / 312 | 10.90% | 5.81% | 4.85% | 8 / 116 | 4.26% |
| NBA | AST | yes | 34 / 268 | 12.69% | 5.81% | 6.08% | 17 / 141 | 9.04% |
| NBA | 3PM | no | 31 / 366 | 8.47% | 5.30% | 5.32% | 21 / 233 | 11.17% |
| NBA | AST | no | 31 / 231 | 13.42% | 5.30% | 4.09% | 12 / 145 | 6.38% |
| NCAAB | total | yes | 31 / 168 | 18.45% | 5.30% | 4.85% | 13 / 88 | 6.91% |
| NBA | REB | no | 29 / 311 | 9.32% | 4.96% | 4.94% | 8 / 166 | 4.26% |

Top 9 rows = 61.0% of >=80% market busts. By side (market >=80%): NO 345 / 3,175 (10.87%, 58.97% of busts); YES 240 / 2,028 (11.83%, 41.03%). By sport: NBA 339 (57.95%), NHL 111 (18.97%), NCAAB 68 (11.62%), NFL 61 (10.43%), NCAAF 6 (1.03%).

### 4b. By sport x stat_type x side, model >=80%
| sport | stat | side | >=80% busts / graded | bust rate | share of >=80% model busts (430) | ticket-leg exposure share | >=90% busts / graded | share of >=90% model busts (120) |
|---|---|---|---|---|---|---|---|---|
| NHL | NHL_points | no | 78 / 626 | 12.46% | 18.14% | 22.21% | 16 / 252 | 13.33% |
| NCAAB | total | yes | 39 / 165 | 23.64% | 9.07% | 9.56% | 16 / 71 | 22.54% |
| NBA | REB | yes | 38 / 411 | 9.25% | 8.84% | 8.48% | 11 / 192 | 9.17% |
| NBA | PTS | no | 34 / 312 | 10.90% | 7.91% | 5.79% | 5 / 113 | 4.17% |
| NBA | PTS | yes | 33 / 175 | 18.86% | 7.67% | 9.42% | 10 / 53 | 18.87% |
| NBA | 3PM | yes | 23 / 243 | 9.47% | 5.35% | 4.98% | 4 / 72 | 3.33% |
| NBA | AST | no | 23 / 177 | 12.99% | 5.35% | 3.77% | 9 / 74 | 7.50% |

Top 7 rows = 62.3% of >=80% model busts.

### 4c. Finest buckets (sport x stat x side x price bucket), top by unique busts
Market >=80% buckets: NHL points NO 0.85-0.90: 33/285 (11.58%, 5.64%); NHL points NO 0.80-0.85: 24/162 (14.81%, 4.10%); NBA PTS NO 0.85-0.90: 21/144 (14.58%, 3.59%); NBA 3PM NO 0.90-0.95: 18/191 (9.42%, 3.08%); NBA REB YES 0.90-0.95: 18/277 (6.50%, 3.08%).
Model >=80% buckets: NHL points NO 0.80-0.85: 33/130 (**25.38%**, 7.67%); NHL points NO 0.85-0.90: 29/244 (11.89%, 6.74%); NBA PTS NO 0.85-0.90: 16/131 (12.21%, 3.72%); NBA PTS YES 0.80-0.85: 14/61 (22.95%, 3.26%); NCAAB total YES 0.85-0.90: 14/57 (24.56%, 3.26%).
Market >=90% buckets: NBA 3PM NO 0.90-0.95: 18/191 (9.42%, 9.57% of 188); NBA REB YES 0.90-0.95: 18/277 (6.50%, 9.57%); NBA AST YES 0.90-0.95: 14/94 (14.89%, 7.45%); NBA PTS YES 0.90-0.95: 13/87 (14.94%, 6.91%); NCAAB total YES 0.90-0.95: 13/80 (16.25%, 6.91%).
Model >=90% buckets: NHL points NO 0.90-0.95: 13/217 (5.99%, 10.83% of 120); NBA PTS YES 0.90-0.95: 10/50 (20.00%, 8.33%); NBA REB YES 0.90-0.95: 10/160 (6.25%, 8.33%); NCAAB total YES 0.90-0.95: 10/57 (17.54%, 8.33%); NCAAB total YES 0.95-1.00: 6/14 (**42.86%**, 5.00%, small n).

### 4d. Calibration gaps worth acting on (unique, >=80%)
- NCAAB total YES, market >=80%: hit 81.55% vs mean model 88.96% (gap -7.41) and mean ask 89.13% (gap -7.58). Model >=80%: 39/165 bust, hit 76.36% vs model 88.74% (gap -12.38). Model >=90%: hit 77.46% vs model 92.98%.
- NBA PTS YES, market >=80%: hit 84.07% vs model 86.54% / ask 88.16%. Model >=90%: hit 81.13% vs model 92.05%.
- NBA AST YES, market >=90%: hit 87.94% vs ask 93.58% (gap -7.11). Model >=90%: hit 81.82% vs model 92.26%.
- NHL points NO, model 0.80-0.85 bucket: hit 74.62% vs model 82.62% (gap -8.00).
- NBA REB NO market 0.80-0.85: 12/35 busts, hit 65.71% vs ask 82.43% (small n). NBA AST NO market 0.80-0.85: 9/25, hit 64.00% vs ask 81.98% (small n).
Buckets where realized beat both model and ask (e.g. NBA REB YES, NBA 3PM YES) are not targets.

## 5. Failure-mode breakdown (historical catalog, 659 busts)

| tag | count | share | meaning |
|---|---|---|---|
| no_side_threshold_reached | 391 | 59.33% | NO leg on an N+ / over market where the event happened |
| exact_boundary_inclusive_n_plus | 193 | 29.29% | NO bust with actual exactly N |
| yes_floor_miss | 189 | 28.68% | YES player/team prop finished under N |
| low_count_discrete_no_variance | 173 | 26.25% | NO on low-count stat with line <= 4 |
| fat_tail_overshoot | 142 | 21.55% | NO bust with actual >= N + 2 |
| yes_miss_by_one | 120 | 18.21% | YES finished at N - 1 |
| yes_miss_by_two_plus | 73 | 11.08% | YES player prop finished <= N - 2 |
| yes_total_under_miss | 66 | 10.02% | YES over/team total finished under |
| no_overshoot_by_one | 56 | 8.50% | NO bust with actual = N + 1 |
| heavy_fav_ml_upset | 8 | 1.21% | ML favorite lost |
| yes_spread_cover_miss | 5 | 0.76% | YES spread failed to cover |
| actual_unavailable | 4 | 0.61% | margin not derivable |

NO busts with known margin (391): exactly on N 193 (49.4%), N+1 56 (14.3%), N+2 or more 142 (36.3%).
Low-count discrete NO (173): 133 landed exactly on N. By stat: NHL points 88, NBA 3PM 26, NFL anytime TD 19, NHL goals 14, NBA AST 10, NHL assists 10, NBA STL 4, NBA STL+BLK 2.
Most common exact-boundary cells: NHL 2+ points NO 53; NFL 1+ TD NO 18; NHL 1+ goals NO 14; NBA 4+ 3PM NO 11; NBA 3+ 3PM NO 7; NHL 2+ assists NO 7; NBA 4+ AST NO 6.
NBA 4+ AST NO (the Kalkbrenner / Anderson pattern): 10 historical >=80% busts, 6 of them landing exactly on 4.
YES busts (267): missed by exactly 1: 120; by 2: 35; by 3+: 101; margin unavailable 11. Largest YES groups: NBA REB 58, NCAAB total 40, NBA PTS 37, NBA 3PM 35, NBA AST 34.
>=90% union busts (229): NO 130 / YES 99; exact boundary 74 (32.3%); low-count discrete NO 62 (27.1%); YES miss by one 51 (22.3%).
Game-context causes: none verified. All rows marked `unverified_context`.

## 6. Tonight's Dec 23 busts (as of 17:45 PT)

20 tickets open. Held legs: 673 unique (market_ticker, side). Leg-event status: Kalshi finalized hit 12, Kalshi determined hit 1, Kalshi finalized miss 3 (Kalkbrenner 4+ AST NO, Dort 20+ PTS NO, Oregon St. wins YES), live NO busts not yet finalized 5, first-half YES decided lost on ESPN but Kalshi pending 3 (plus 1 first-half YES decided won), live in progress 351, not started / no box 196 + 2, game lines/other open 97, DNP or no stats yet 2. Full list in `bust_catalog.json` under `tonight_all_held_legs_status`.

| leg | side | status | line | actual | margin | model_p | p_cal | ask | tickets |
|---|---|---|---|---|---|---|---|---|---|
| Ryan Kalkbrenner 4+ AST | NO | Kalshi finalized YES (miss) | 4 | 6 | +2 | 0.9474 | 0.9236 | 0.92 | D23_LAD_100 |
| Christian Anderson Jr. 4+ AST | NO | live busted, Kalshi active (YES bid 0.99) | 4 | 5 (live) | +1 | none recorded | 0.82 (= ask) | 0.82 | D22_LOCK_250, D22_P80_250 |
| Luguentz Dort 20+ PTS | NO | Kalshi finalized YES (miss) | 20 | 24 | +4 | 0.9303 | 0.9126 | 0.91 | D23_LOCK_B |
| Naz Reid 5+ 3PM | NO | live busted, Kalshi active | 5 | 5 (live) | 0 | 0.9242 | 0.9205 | 0.92 | D23_LAD_500 |
| Nikola Vucevic 3+ 3PM | NO | live busted, Kalshi active | 3 | 3 (live) | 0 | 0.9608 | 0.86 (= ask) | 0.86 | D23_LAD_100, D23_LAD_500 |
| Nikola Vucevic 15+ PTS | NO | live busted, Kalshi active | 15 | 15 (live) | 0 | none recorded | 0.81 (= ask) | 0.81 | D22_LOCK_100, D22_P80_500 |
| Dennis Schroder 10+ PTS | NO | live busted, Kalshi active | 10 | 10 (live) | 0 | none recorded | 0.82 (= ask) | 0.82 | D22_LOCK_1000, D22_P80_1000, U_DTJKYJI5D |

Live actuals are from the ESPN live box score and can still rise, so live margins are lower bounds. A NO leg is already lost once the live stat reaches N, because these stats cannot decrease.

Tonight misses with unknown placement probability (untracked fills, no receipt): listed in `tonight_misses_outside_ge80_catalog.csv`, not counted in >=80% totals.
- Oregon St. wins YES (`KXNCAAMBGAME-26DEC23ORSTSCU-ORST`): Kalshi finalized NO. ESPN final Santa Clara 100, Oregon St. 85. Ticket U_4KM3LAMCP.
- Miami wins the 1st half YES: ESPN 1st half CHI 64, MIA 55. Kalshi still active. U_4KM3LAMCP, U_XMFJOYOVA.
- Boston wins the 1st half YES: ESPN 1st half POR 51, BOS 40. Kalshi still active. U_4KM3LAMCP, U_XMFJOYOVA.
- New York wins the 1st half YES: ESPN 1st half UTAH 65, NY 59. Kalshi still active. U_4KM3LAMCP, U_XMFJOYOVA.

Tickets already carrying at least one missed leg: D23_LAD_100 (Kalkbrenner 4+ AST NO, Vucevic 3+ 3PM NO), D23_LAD_500 (Reid 5+ 3PM NO, Vucevic 3+ 3PM NO), D23_LOCK_B (Dort 20+ PTS NO), D22_LOCK_250 and D22_P80_250 (Anderson 4+ AST NO), D22_LOCK_100 and D22_P80_500 (Vucevic 15+ PTS NO), D22_LOCK_1000, D22_P80_1000 and U_DTJKYJI5D (Schroder 10+ PTS NO), U_4KM3LAMCP (Oregon St. YES + 3 first-half YES), U_XMFJOYOVA (3 first-half YES). These tickets cannot win unless a missed leg is voided; none is voided.

Tonight vs history: 4 of 7 tonight >=80% busts landed exactly on N, matching the historical pattern (49.4% of NO threshold busts). Kalkbrenner finished 2 above the line and Dort 4 above. Dec 22 receipts store `cal_p` equal to `side_ask` with `raw_model_p` null, so Anderson, Vucevic 15+ PTS and Schroder have no model probability; they qualify on market ask only.

## 7. Targets for Matchup Engineer and Model Researcher (prioritized)

1. **Inclusive-boundary NO risk (highest priority).** Model P(actual >= N) for NO legs on low-count discrete stats, and report P(actual == N) separately. Historical: 193 of 391 NO threshold busts landed exactly on N; low-count NO 173 busts, 133 exactly on N. Candidate fixes to test out of sample: exclude or penalize NO legs where the discrete probability mass at exactly N is large (NHL 2+ points NO, NFL 1+ TD NO, NHL 1+ goals NO, NBA 3+ / 4+ 3PM NO, NBA 4+ AST NO). Confidence the boundary is a major driver: high. Confidence any specific fix works: unknown until tested.
2. **NHL points NO.** Largest single bucket by model (78 / 626, 12.46%, 18.14% of model >=80% busts, 22.21% of ticket-leg exposure). Model 0.80-0.85 bucket hit 74.62% vs model 82.62%. 61 of 88 NHL points NO busts landed exactly on N. Confidence: high on the counts.
3. **NCAAB totals YES.** Model >=80%: 39/165 busts, hit 76.36% vs model 88.74%; model >=90%: hit 77.46% vs model 92.98%. Per MR-40, do **not** widen NCAAB totals tails and do **not** use a leg-level `p_cal > ask` gate. Target the YES-side calibration/selection for NCAAB totals instead (for example the already-promoted market-anchored cap), validated out of sample. Confidence on miscalibration: moderate-high (n=165).
4. **NBA YES props that miss by one.** 120 historical YES busts finished at exactly N-1 (18.2% of catalog). NBA PTS YES and NBA AST YES are overconfident at >=90% (hit 81.13% and 81.82% vs model about 92%). Check floor placement relative to the player's distribution (legs one unit above a likely outcome). Confidence: moderate.
5. **NBA NO 0.80-0.85 buckets** (REB NO 12/35, AST NO 9/25 busts at market 0.80-0.85) show high bust rates on small samples. Watch, do not act on n < 40 alone. Confidence: low.
6. **Tonight:** D23 receipts carry model_p above ask on busted NO legs (Kalkbrenner model 0.9474 vs ask 0.92; Vucevic 3+ 3PM model 0.9608 vs ask 0.86; Dort model 0.9303 vs ask 0.91). Vucevic 3+ 3PM had cal_p = ask 0.86 but model_p 0.9608 and landed exactly on 3. Check whether raw model_p is being used where calibrated values are lower. Confidence: low-moderate (3 legs).

## 8. Confidence and limits

- Outcome grading: high (Kalshi results; one unfinalized leg resolved from Kalshi public market).
- Probabilities: moderate. Model fields exist for about half of unique legs; 1,966 unique legs have neither model nor ask and are untiered. Ask varies across tickets for 117 unique legs (median used).
- Actuals/margins: high for Kalshi numeric expiration_value; moderate for ESPN-derived NFL/NHL values (checked for consistency with result).
- Context causes: not assessed (unverified_context).
- Tonight: live, not final. Counts can change as games finish.
