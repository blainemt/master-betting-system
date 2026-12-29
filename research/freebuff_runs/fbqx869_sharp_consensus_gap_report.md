These dates were used before: results can only KILL or NOMINATE for a forward paper test.

# FBQ-869 — Kalshi 85–95c game legs vs pre-quote Pinnacle/Circa no-vig price (sharp consensus gap)

Study: `FBQ-869` · Generated: 2026-12-27 · Research only · Script: `research/freebuff_runs/fbqx869_sharp_consensus_gap_analysis.py` · Compact results: `research/freebuff_runs/fbqx869_sharp_consensus_gap_results.json`.

## Verdict

- **Verdict: KILL** (no NOMINATE). Confidence: **high for killing the stated 3–6c+ gap hypothesis on the available pre-quote sample; low for any broader claim because the joinable sample is tiny.**
- **Strongest counterargument first:** Earlier sharp-vs-Kalshi studies (CLA-284, FBQ-848) found the sharp book loses to the Kalshi mid and can be stale (CLA-284 close 51 min late). This study confirms that direction: every one of the 37 unique holdout ML legs with a valid pre-quote sharp quote has **fair no-vig below the Kalshi ask**, mean gap **-1.89c** (range -3.43c to -0.83c). The three positive-gap buckets have **n=0**. Even the unconditioned realized profit on those 37 negative-gap legs is positive only from small-sample noise (35/37 hits; date-cluster p=0.378; 95% CI crosses zero) and is not the stated rule.
- **Primary finding:** In the holdout split, the joinable universe is only **37 unique ML outcomes** (31 NCAAB, 3 NBA, 3 NFL; 8 ET dates, 37 games). **0 legs** satisfy gap 0–3c, **0** satisfy 3–6c, **0** satisfy 6c+, and **37** are negative. No rule-selection was possible because the train split has **zero** Pinnacle/Circa game snapshots; the protocol's fixed buckets were applied directly.
- **Exact-line spread/total:** Pre-quote exact-line joins are **0** for holdout pro (3,662 matched event legs), holdout NCAAB (1,969 matched event legs), and test NBA/NHL (5,236 matched event legs). Test had 66 any-snapshot exact hits, but **all 66 are in-play snapshots after tip** and are excluded by the pre-quote rule.
- **Conclusion:** The stated edge condition does not occur in the eligible holdout/test data; the sign of the gap is opposite; coverage is structurally missing for train and for NCAAB/NCAAF test. **KILL**, not NOMINATE.

## Data, coverage and guardrail audit

All quoted values were computed by the script from read-only inputs.

### Legs input
- `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`: **50,022 rows**; game legs (`leg_type` in `game_team`, `game_total`; `stat_family` in ML/Spread/Total) = **37,451 rows** across **5,123 games**; date range **2025-11-03..2026-12-26**.
- Game-leg split: **train 2,527** (147 dates, 2025-11-03..2026-09-26), **test 25,296** (54 dates, 2026-10-01..2026-11-30), **holdout 9,628** (24 dates, 2026-12-01..2026-12-26). No game leg is on/after 2026-12-27 (asserted).
- Holdout game legs by sport/family: NCAAB Total 3,674, Spread 2,063, ML 93; NBA Total 1,542, Spread 1,305, ML 6; NHL Total 309, Spread 133; NFL Spread 295, Total 203, ML 5.
- Test game legs: NCAAF Spread 5,834, Total 4,156, ML 303; NBA Spread 2,035, Total 2,622; NHL Total 515, Spread 187; NCAAB Spread 3,191, Total 6,050, ML 403.
- ML legs by split: train 1,828 (NCAAB 1,698 + NCAAF 130); test 706 (NCAAB 403 + NCAAF 303); holdout 104 (NCAAB 93 + NBA 6 + NFL 5).

### Book and Kalshi inputs
- `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet`: **1,515,041 rows**; sharp Pinnacle/Circa = **97,202 rows** (Pinnacle 49,802; Circa 47,400); sharp markets: spreads 33,994, totals 33,992, h2h 29,216; sharp snapshot range **2026-12-01T00:05:36Z..2026-12-26T23:05:36Z**. Sharp events: NCAAB 383, NHL 171, NBA 166, NFL 51, NCAAF 25. The book file contains **main lines only** (one line per event/book/snapshot/market; spreads have two outcome rows ±point, totals one point). NCAAB h2h sharp snapshots exist only for ET dates **2026-12-14..2026-12-23** (snapshot range 2026-12-14T21:55:36Z..2026-12-24T00:55:36Z).
- `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet`: **3,028,906 rows**, 523 snapshots, 68,103 tickers; snapshot IDs **20261203T0610Z..20261226T1700Z**; by sport NBA 1,380,262, NCAAB 1,201,110, NHL 321,920, NFL 125,614. Holdout game legs with a ticker+side match: **9,250 / 9,628**; the 378 unmatched are exactly Dec 1–2 (178 + 200), outside the snapshot archive's Dec 3 06:10Z start. Kalshi asks used in all ROI tests are the real asks in the legs input; no synthetic asks.
- `data/odds_hist.db`: opened only with **SQLite URI `file:...?mode=ro` + `PRAGMA query_only=ON`**. Tables: events 7,275, prop_lines 689,912, ledger 4,120, runs 20. `prop_lines` columns are player-prop fields (`player`, `over_price`, `under_price`); there is no game-line table, so it contributes no game lines.
- Raw archive coverage (`data/odds_api_historical/game_snapshots/`, 10,921 parquet files) was audited only to check whether Oct–Nov test coverage could change the exact-line zero: NCAAB files exist only for **2024-11..2025-04 and 2026-12**; NCAAF only **2026-12**; NBA/NFL/NHL cover through 2026-12 with season gaps. The raw archive was used solely for the test NBA/NHL exact-line audit disclosed below; the holdout ROI sample uses the named `book_game_snapshots_dec.parquet` only.
- F3 guardrail coverage (recomputed from `quote_time_log` + `results.jsonl`, ET dates via `America/New_York`, restricted to ≤ 2026-12-26): **58,873 ticker-side legs, 29,553 tickers, 937 games, 20 ET dates (2026-12-03..2026-12-25)**; **gate (15+ dates, 23k+ legs) = True**. Results used: yes 12,170, no 18,983, scalar 387. `results.jsonl` lines for tickers dated 26DEC27–31 were skipped; no game on/after 2026-12-27 was read or used. No single-date `real_kalshi_combos.jsonl` was used.

### Split discipline
- Fixed split from the prompt: train ≤ 2026-09-30, test 2026-10-01..2026-11-30, holdout 2026-12-01..2026-12-26; ET slate dates only (the legs `date` field is the ET slate date; book `commence_time` converted from UTC with `America/New_York` for event matching).
- **Train has zero Pinnacle/Circa game snapshots** in the project inputs for its only sports (NCAAB 2025-26, NCAAF Aug–Sep 2026). Therefore no train fitting or rule selection was possible; the pre-declared gap buckets (0–3c, 3–6c, 6c+) were evaluated as fixed rules, with no post-hoc threshold search.
- No protected DBs (`master.db`, `pm.db`, `snapshots.db`), recorders, live models, or running processes were touched; no network, orders, RFQs, or git commit/push.

## Event matching and exact-line audit

- **Holdout pro event matching** (static NBA/NFL/NHL code maps, ET date): **310 / 325** events matched (NBA 141/145, NFL 38/39, NHL 131/141).
- **Holdout NCAAB event matching** (Kalshi `yes_sub_title` names from Dec `quote_time_log` + name score on book home/away, ET date): **253 / 729** events matched. The 729 holdout NCAAB events span Dec 3–26, while NCAAB book snapshots cover only Dec 14–23; for the holdout NCAAB ML legs, 56 of 93 legs are Dec 3–13 (no book coverage) and **35 of 37** Dec 16–23 ML events matched. For all holdout NCAAB spread/total legs on matched events, matched legs = **1,969**.
- **Exact-line rule (orientation-correct):**
  - Total ticker `...-N`: Kalshi YES = Over `(N - 0.5)`; NO = Under `(N - 0.5)`. Exact book match requires the book main total point = `N - 0.5`.
  - Spread ticker `...-TEAMN`: Kalshi YES = TEAM wins by N+ = TEAM `-(N - 0.5)`; NO = opponent `+(N - 0.5)`. In both cases the book main spread must have TEAM at `-(N - 0.5)` (equivalently opponent at `+(N - 0.5)`). Using absolute point magnitude earlier would falsely match underdogs; that is rejected.
  - ML ticker `...-TEAM`: YES = TEAM wins; NO = TEAM does not win (= opponent wins in two-way sports). ML has no line, so it is the only joinable family when the book and Kalshi main lines disagree.
- **Holdout exact-line results (named Dec sharp book):**
  - Pro Spread/Total: 3,662 legs on matched events; exact-line matches at any snapshot = **0**.
  - NCAAB Spread/Total: 1,969 legs on matched events; exact-line matches at any snapshot = **0**.
- **Test exact-line audit (raw archive Oct–Nov 2026 NBA/NHL; disclosure):** 480 test events, **473 matched**; 5,236 Spread/Total legs on matched events; **66 exact-line hits at any snapshot**. All 66 occurred only in **in-play snapshots after tip** (`exact_candidate_classification`: `pre_quote=0`, `post_quote_pregame=0`, `in_play_after_tip=66`). Because the rule requires a book snapshot strictly before the Kalshi quote timestamp (`commence_time - quote_minutes_before_start`), **pre-quote exact-line joins in test = 0**.
- **Test ML / train coverage:** test ML is NCAAB 403 + NCAAF 303 = 706 legs, with no Oct–Nov 2026 NCAAB/NCAAF book snapshots; **0 joinable** test ML legs. Train has zero book snapshots for all markets; **0 joinable** train legs. No exact-line alt-line data exists for Pinnacle/Circa (the book archive is main-line only), so Spread/Total cannot be rescued by alt lines.

## Holdout ML pre-quote join (the only ROI sample)

- Holdout ML legs: **104 legs / 99 events** (93 NCAAB legs; 6 NBA; 5 NFL).
- Event-matched: **41 events / 46 legs** (NBA 3 events, NFL 3 events, NCAAB 35 events). NCAAB matched events are only on book-covered dates Dec 16–23.
- With any valid pre-quote Pinnacle or Circa h2h no-vig quote: **42 raw legs** (11 pro legs: NBA 6, NFL 5; NCAAB 31). The 4 matched-but-unjoined ML legs had no pre-quote h2h quote.
- Deduplication: Kalshi game tickers can express the same outcome twice (team A YES and team B NO are the same bet in two-way sports). After deduping by `(game, selected_outcome)` and preferring the YES leg, the primary sample is **37 unique outcomes / 37 games / 8 ET dates** (NCAAB 31, NBA 3, NFL 3). Raw deduped-and-undeduped sensitivity is retained in the ledger.
- Fair construction: at each book snapshot strictly before the Kalshi quote timestamp, convert American odds to decimal, remove vig proportionally over the book's h2h outcomes (two-way), and choose the outcome matching the Kalshi leg (YES = team, NO = opponent). Primary = Pinnacle if available else Circa; consensus = mean of available Pinnacle/Circa fair probabilities. Primary book counts: Pinnacle 33, Circa 4; Pinnacle-only n=33; Circa-only n=37.
- Quote timestamp anchor: `quote_time_log.game_start_utc - quote_minutes_before_start` for all 37 unique legs (`start_source` = `quote_time_log.game_start_utc` 37/37); all book snapshots satisfy `snapshot_ts < quote_ts`. Lag (minutes, primary) quantiles: min 0.9, p25 9.5, median 11.4, p75 14.8, p90 44.0, p95 78.8, max **1,619.5** (one NFL leg quoted ~27h before start). Lag caps 60m / 6h / 24h are in the ledger; all remain negative-gap with zero positive-bucket legs.
- Fee: taker `0.07*P*(1-P)` on the real Kalshi ask; maker stress `0.0175*P*(1-P)` is shown only as fee sensitivity (no maker-fill or maker-ROI claim; no maker fill simulator is needed for this research-only KILL). Pre-fee is also shown.

### Primary holdout result (unique ML outcomes, primary sharp book, taker fee)

- n = **37**; games = 37; ET dates = 8; mean ask = **0.9024**; mean fair = **0.8836**; mean gap (fair - ask) = **-1.89c**; gap range **-3.43c .. -0.83c**.
- Gap buckets: **0–3c = 0**, **3–6c = 0**, **6c+ = 0**, negative = **37**. The hypothesized 0–3c / 3–6c / 6c+ buckets have **no eligible legs**.
- Realized hit = **0.9459** (35/37); flat-$1 fee-adjusted ROI = **+3.74%** (pre-fee +4.35%; maker stress +4.20%). This positive raw ROI is **not** a gap edge: realized hits exceeded the book's no-vig fair by ~6.2pp in this tiny, high-hit sample, and the date-cluster 95% CI is **[-5.66%, +13.14%]**; `p_game=0.3367`, `p_date=0.3781`, larger (`p_max`) = **0.3781**. Game-cluster CI is [-4.05%, +11.53%].
- The contrast “all matched ML legs” is negative-gap, n=37; it cannot be promoted as the tested rule because it does not satisfy fair - ask ≥ 0, let alone 3–6c+.

### Robustness (all rows counted in ledger)

- Consensus fair: mean gap **-1.87c**; 0 positive-bucket legs; 37 negative; ROI same +3.74% (p_max 0.3781).
- Pinnacle-only n=33: mean gap -1.82c, 0 positive-bucket legs; ROI +3.54% (p_max 0.4569).
- Circa-only n=37: mean gap -1.85c, 0 positive-bucket legs; ROI +3.74% (p_max 0.3781).
- Raw (duplicate legs not removed) n=42: mean gap -1.84c, 0 positive-bucket legs, ROI +4.59% (p_max 0.2500).
- Lag caps: ≤60m n=34, mean gap -1.87c, ROI +3.27% (p_max 0.4693); ≤6h and ≤24h n=36, mean gap -1.87c, ROI +3.45% (p_max 0.4206). All gaps negative in every lag variant.
- Fee sensitivity: maker stress ROI +4.20% (p_max 0.3275); pre-fee ROI +4.35% (p_max 0.3119); still 0 legs in positive buckets. No maker-fill claim.
- Every non-holdout/other-family variant has **n=0 joined legs**; the ledger explicitly counts those zero rows.

## Ledger — every variant and cell counted

`ROI $1 (variant)` is flat-$1 mean per-leg profit after the fee mode in that row's rule (taker unless named maker/pre-fee). `p_game`/`p_date` are two-sided clustered t p-values on the variant's profit metric; `p_max` is the larger of the two (the reported conservative value). `—` = no data / n=0.

| variant | split | n | games | dates | 0-3c | 3-6c | 6c+ | neg | mean gap c | hit | mean ask | ROI $1 (variant) | p_game | p_date | p_max | note |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| holdout_ml_primary_unique_all | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.89 | 0.9459 | 0.9024 | 0.0374 | 0.3367 | 0.3781 | 0.3781 |  |
| holdout_ml_consensus_unique_all | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.87 | 0.9459 | 0.9024 | 0.0374 | 0.3367 | 0.3781 | 0.3781 |  |
| holdout_ml_pinnacle_only_unique_all | holdout | 33 | 33 | 8 | 0 | 0 | 0 | 33 | -1.82 | 0.9394 | 0.8976 | 0.0354 | 0.4175 | 0.4569 | 0.4569 |  |
| holdout_ml_circa_only_unique_all | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.85 | 0.9459 | 0.9024 | 0.0374 | 0.3367 | 0.3781 | 0.3781 |  |
| holdout_ml_primary_raw_legs | holdout | 42 | 37 | 8 | 0 | 0 | 0 | 42 | -1.84 | 0.9524 | 0.9002 | 0.0459 | 0.1908 | 0.2500 | 0.2500 |  |
| holdout_ml_primary_unique_lag_60m | holdout | 34 | 34 | 8 | 0 | 0 | 0 | 34 | -1.87 | 0.9412 | 0.9024 | 0.0327 | 0.4386 | 0.4693 | 0.4693 |  |
| holdout_ml_primary_unique_lag_6h | holdout | 36 | 36 | 8 | 0 | 0 | 0 | 36 | -1.87 | 0.9444 | 0.9039 | 0.0345 | 0.3867 | 0.4206 | 0.4206 |  |
| holdout_ml_primary_unique_lag_24h | holdout | 36 | 36 | 8 | 0 | 0 | 0 | 36 | -1.87 | 0.9444 | 0.9039 | 0.0345 | 0.3867 | 0.4206 | 0.4206 |  |
| holdout_ml_primary_unique_maker_stress | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.89 | 0.9459 | 0.9024 | 0.0420 | 0.2823 | 0.3275 | 0.3275 | maker fee stress only; no maker-fill claim |
| holdout_ml_primary_unique_pre_fee | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.89 | 0.9459 | 0.9024 | 0.0435 | 0.2656 | 0.3119 | 0.3119 | pre-fee sensitivity |
| holdout_ml_primary_gap_0_3c | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_primary_gap_3_6c | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_primary_gap_6c_plus | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_primary_gap_negative | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.89 | 0.9459 | 0.9024 | 0.0374 | 0.3367 | 0.3781 | 0.3781 |  |
| holdout_ml_consensus_gap_0_3c | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_consensus_gap_3_6c | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_consensus_gap_6c_plus | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — |  |
| holdout_ml_consensus_gap_negative | holdout | 37 | 37 | 8 | 0 | 0 | 0 | 37 | -1.87 | 0.9459 | 0.9024 | 0.0374 | 0.3367 | 0.3781 | 0.3781 |  |
| test_ml_no_book_coverage | test | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — | 0 joined legs |
| train_all_markets_no_book_coverage | train | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — | 0 joined legs |
| test_spread_total_pre_quote_exact | test | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — | 0 joined legs; 5,236 matched event legs; 66 any-snapshot exact were post-quote/in-play |
| holdout_pro_spread_total_pre_quote_exact | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — | 0 joined legs; 3,662 matched event legs; 0 exact any snapshot |
| holdout_ncaab_spread_total_pre_quote_exact | holdout | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — | — | — | — | — | — | — | 0 joined legs; 1,969 matched event legs; 0 exact any snapshot |

## Limitations and interpretation

- **No train book coverage:** train's only sports are NCAAB 2025-26 and NCAAF Aug–Sep 2026; neither has Pinnacle/Circa game snapshots in the project. No rule could be fit on train; the fixed prompt buckets were tested directly on holdout. This alone would block any NOMINATE for a learned rule, and here the fixed buckets also fail with n=0 positive-gap legs.
- **Tiny holdout ML sample and sparse book coverage:** only 37 unique outcomes (8 dates) joined. NCAAB book snapshots exist only Dec 14–23, so 56 of 93 holdout NCAAB ML legs are unjoinable; NBA/NFL holdout ML has 11 raw legs (6/5) and 6 unique outcomes after dedupe. Realized ROI on 37 rows is noisy and not significant (p_max=0.378); it must not be interpreted as a forward edge.
- **Spread/Total structurally unjoinable pre-quote:** the book input and raw archive contain main lines only; 85–95c Kalshi spread/total ladders sit on alt lines around the main line. Orientation-correct matching finds zero pre-quote exact lines in holdout and test. The 66 test any-snapshot hits are in-play artifacts after tip, excluded by the pre-quote rule. Any claim using those 66 would violate both the pre-quote and real-timing rules.
- **No synthetic-ask ROI claims:** every profit uses the real Kalshi ask from the legs file (85–95c), never fair-as-ask or translated synthetic quotes.
- **No maker advantage claim:** maker fee stress is displayed only as sensitivity; no maker fills are simulated and there is no maker ROI/EDGE claim. The maker-fill simulator is not required because the study makes no maker-priced claim.
- **Counterargument consistency:** the result agrees with prior sharp-vs-Kalshi findings (CLA-284, FBQ-848) that the sharp book's fair is below the Kalshi price in this high-probability band; the Kalshi ask sits ~1–3c above the sharp no-vig fair on the few joinable ML legs, not below it.
- **Scope:** results use dates through 2026-12-26 only; no game on/after 2026-12-27 was read or used. The first line records that these dates were already used, so the study can only KILL or NOMINATE for a forward paper test; the verdict is KILL.
