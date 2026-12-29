# FBQ-425 — Extreme-Tail Copula Dependence on 80-96c Lock Stacks & 5-25c Longshot Combos vs Kalshi RFQ

**Verdict: NO EDGE**  (DEPLOYABLE FIX=False, EDGE=False)
Generated 2026-12-24T08:35:57.453012+00:00. Research only; no DB opened, no live daemons, no bets, no push.

## 1. Pre-registered design and gates
- Bands: `lock80_96` ask in [0.80,0.96] (co-bust event) and `long05_25` ask in [0.05,0.25] (co-hit event). One line kept per (gid, player_key, market, side) at ask closest to band center (0.88 / 0.15).
- Buckets: B1 same-player cross-stat; B2 same-team teammates; B3 opponent / same-game pace (same side only). Pairs and triples; per-game caps pre-registered (pairs 60, triples 12 per bucket x direction).
- Models anchored to closing market fair marginals: Independence, Gaussian, Student-t (df in {3,5,10}, chosen on train LL), Clayton (lower-tail co-miss), Survival-Clayton and Gumbel (upper-tail co-hit).
- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; strict chronological zero gid/date overlap; Nov 28-29 excluded globally. F3 is zero-refit Dec-2026 real Kalshi (quote_time_log + results.jsonl, ET game dates).
- **CoS-064 guardrail:** formal loss gate and all ROI/EDGE gates use real-vig rows only (`price_source != translated_main_fair`). `translated_main_fair` lock rows are reported ONLY as a separate probability-only diagnostic (`fair == ask`, zero-vig synthetic ask); no ROI/EDGE claim uses them. F3 uses real Kalshi asks/mids only.
- DEPLOYABLE FIX requires a non-Gaussian copula strictly beating BOTH Independence and Gaussian on OOS joint log-loss AND joint Brier in >=1 band x bucket across BOTH F1 and F2 on the real-vig panel (game- and date-clustered 95% CI < 0, BH q <= 0.05).
- EDGE additionally requires positive post-fee, post-RFQ-haircut ROI on F1, F2, and Dec-2026 F3 (n >= 30 trades, real-vig / real Kalshi asks only).
- Bootstrap B=1000 game- and date-clustered; no maker-ROI claim because shadow_quotes.db file is absent (maker fee shown only as sensitivity).

## 2. Data audit
- Historical legs raw=949971; valid=939824; excluded Nov28-29=10147; unique gids=13466, dates=584 (2023-09-07..2026-04-16).
- Price sources: {'translated_main_fair': 624536, 'consensus_main': 146292, 'book_contract': 101664, 'book_game_contract': 67332}; by sport: {'NBA': 770828, 'NFL': 81562, 'NCAAB': 67332, 'NHL': 20102}; team missing: NBA=0, NFL=0, NHL=0, NCAAB=67332.
- Band/panel leg audit: {'realvig|lock80_96': {'n_raw': 5532, 'n_dedup': 5532}, 'translated|lock80_96': {'n_raw': 240165, 'n_dedup': 121928}, 'realvig|lock80_96|by_season': {'2023-24': 1659, '2024-25': 2344, '2025-26': 1529}, 'translated|lock80_96|by_season': {'2023-24': 39247, '2024-25': 42402, '2025-26': 40279}, 'realvig|lock80_96|hit_rate': 0.8188720173535792, 'translated|lock80_96|hit_rate': 0.8697427990289351, 'realvig|long05_25': {'n_raw': 5129, 'n_dedup': 5129}, 'translated|long05_25': {'n_raw': 0, 'n_dedup': 0}, 'realvig|long05_25|by_season': {'2023-24': 1396, '2024-25': 1984, '2025-26': 1749}, 'translated|long05_25|by_season': {}, 'realvig|long05_25|hit_rate': 0.1275102359134334, 'translated|long05_25|hit_rate': None}.
- Pair counts: {'realvig_lock80_96|lock80_96|pair_cell_counts': {'B1|NO/NO': 165, 'B1|YES/NO': 111, 'B1|YES/YES': 14, 'B2|NO/NO': 2093, 'B2|YES/NO': 961, 'B2|YES/YES': 123, 'B3|NO/NO': 2318, 'B3|YES/YES': 170}, 'realvig_lock80_96|lock80_96|pairs_total': 5955, 'translated_lock80_96|lock80_96|pair_cell_counts': {'B1|NO/NO': 98234, 'B1|YES/NO': 142974, 'B1|YES/YES': 51196, 'B2|NO/NO': 150819, 'B2|YES/NO': 150966, 'B2|YES/YES': 149119, 'B3|NO/NO': 76449, 'B3|YES/YES': 75317}, 'translated_lock80_96|lock80_96|pairs_total': 895074, 'realvig_long05_25|long05_25|pair_cell_counts': {'B1|NO/NO': 4, 'B1|YES/NO': 44, 'B1|YES/YES': 83, 'B2|NO/NO': 51, 'B2|YES/NO': 423, 'B2|YES/YES': 1400, 'B3|NO/NO': 70, 'B3|YES/YES': 1524}, 'realvig_long05_25|long05_25|pairs_total': 3599}; triple counts: {'realvig_lock80_96|lock80_96|triple_cell_counts': {'B1|MIX': 7, 'B1|NO': 5, 'B2|MIX': 971, 'B2|NO': 1171, 'B2|YES': 12, 'B3|NO': 2192, 'B3|YES': 106}, 'realvig_lock80_96|lock80_96|triples_total': 4464, 'translated_lock80_96|lock80_96|triple_cell_counts': {'B1|MIX': 168419, 'B1|NO': 61741, 'B1|YES': 21916, 'B2|MIX': 30632, 'B2|NO': 30626, 'B2|YES': 30108, 'B3|NO': 15372, 'B3|YES': 15296}, 'translated_lock80_96|lock80_96|triples_total': 374110, 'realvig_long05_25|long05_25|triple_cell_counts': {'B1|MIX': 4, 'B1|YES': 2, 'B2|MIX': 417, 'B2|NO': 4, 'B2|YES': 816, 'B3|NO': 30, 'B3|YES': 1493}, 'realvig_long05_25|long05_25|triples_total': 2766}.
- F3 real Kalshi: snapshots=464, raw quote rows=500546, settled valid pregame leg-sides=27394, unique tickers=13697, ET dates=16 (2026-12-03..2026-12-22), DNP/out dropped: injury_out=0, box_dnp=0 (box Dec files=135, dates=21).
- F3 band leg counts: {'lock80_96': {'n_raw': 8496, 'n_dedup': 7810, 'by_sport': {'NBA': 6405, 'NHL': 1405}, 'by_date': {'2026-12-03': 410, '2026-12-04': 220, '2026-12-05': 326, '2026-12-06': 556, '2026-12-07': 339, '2026-12-08': 307, '2026-12-09': 41, '2026-12-10': 1127, '2026-12-11': 142, '2026-12-12': 776, '2026-12-13': 408, '2026-12-16': 975, '2026-12-17': 332, '2026-12-18': 907, '2026-12-21': 719, '2026-12-22': 225}, 'hit_rate': 0.8749039692701664}, 'long05_25': {'n_raw': 10020, 'n_dedup': 8447, 'by_sport': {'NBA': 6923, 'NHL': 1524}, 'by_date': {'2026-12-03': 440, '2026-12-04': 232, '2026-12-05': 361, '2026-12-06': 607, '2026-12-07': 364, '2026-12-08': 323, '2026-12-09': 44, '2026-12-10': 1215, '2026-12-11': 154, '2026-12-12': 827, '2026-12-13': 449, '2026-12-16': 1051, '2026-12-17': 360, '2026-12-18': 983, '2026-12-21': 793, '2026-12-22': 244}, 'hit_rate': 0.12927666627204926}}; F3 pair counts: {'F3_lock80_96|lock80_96|pair_cell_counts': {'B1|NO/NO': 5305, 'B1|YES/NO': 6322, 'B1|YES/YES': 2070, 'B2|NO/NO': 15230, 'B2|YES/NO': 10699, 'B2|YES/YES': 9645, 'B3|NO/NO': 9881, 'B3|YES/YES': 5337}, 'F3_lock80_96|lock80_96|pairs_total': 64489, 'F3_long05_25|long05_25|pair_cell_counts': {'B1|NO/NO': 2624, 'B1|YES/NO': 7471, 'B1|YES/YES': 5757, 'B2|NO/NO': 10166, 'B2|YES/NO': 10775, 'B2|YES/YES': 15935, 'B3|NO/NO': 5340, 'B3|YES/YES': 10389}, 'F3_long05_25|long05_25|pairs_total': 68457}; F3 triple counts: {'F3_lock80_96|lock80_96|triple_cell_counts': {'B1|MIX': 7180, 'B1|NO': 3150, 'B1|YES': 928, 'B2|MIX': 2182, 'B2|NO': 4254, 'B2|YES': 2058, 'B3|NO': 2244, 'B3|YES': 1065}, 'F3_lock80_96|lock80_96|triples_total': 23061, 'F3_long05_25|long05_25|triple_cell_counts': {'B1|MIX': 8470, 'B1|NO': 1264, 'B1|YES': 3538, 'B2|MIX': 2274, 'B2|NO': 2102, 'B2|YES': 4372, 'B3|NO': 1068, 'B3|YES': 2244}, 'F3_long05_25|long05_25|triples_total': 25332}.
- RFQ combos JSONL lines=1729; priced fills with >=2 legs and finite H=261; overall H median=0.6209; tail-band fills={'lock80_96|fills_with_ge2_band_legs': 232, 'long05_25|fills_with_ge2_band_legs': 1}; 2-leg all-band fills={'lock80_96': 1}. H = prod(leg side ask)/combo fill price.

| Band | Bucket | Dir | n unique combos | n pair-weighted | H median | H q25 | H q75 | Source |
|---|---|---|---:|---:|---:|---:|---:|---|
| lock80_96 | B1 | YES/YES | 40 | 200 | 0.4673 | 0.2170 | 0.6718 | tail_combo_empirical |
| lock80_96 | B1 | NO/NO | 23 | 196 | 0.4674 | 0.2208 | 0.6666 | tail_combo_empirical |
| lock80_96 | B1 | YES/NO | 21 | 146 | 0.2701 | 0.1474 | 0.4784 | tail_combo_empirical |
| lock80_96 | B2 | YES/YES | 34 | 631 | 0.6343 | 0.3820 | 0.7794 | tail_combo_empirical |
| lock80_96 | B2 | NO/NO | 50 | 1262 | 0.6213 | 0.3280 | 0.7613 | tail_combo_empirical |
| lock80_96 | B2 | YES/NO | 23 | 437 | 0.4562 | 0.2614 | 0.7551 | tail_combo_empirical |
| lock80_96 | B3 | YES/YES | 124 | 3160 | 0.5455 | 0.3022 | 0.8408 | tail_combo_empirical |
| lock80_96 | B3 | NO/NO | 169 | 10859 | 0.5664 | 0.3519 | 0.7560 | tail_combo_empirical |
| long05_25 | B1 | YES/YES | 0 | 0 | 0.4904 | 0.4904 | 0.4904 | fallback_general_bucket_or_overall |
| long05_25 | B1 | NO/NO | 0 | 0 | 0.4527 | 0.4527 | 0.4527 | fallback_general_bucket_or_overall |
| long05_25 | B1 | YES/NO | 0 | 0 | 0.3200 | 0.3200 | 0.3200 | fallback_general_bucket_or_overall |
| long05_25 | B2 | YES/YES | 0 | 0 | 0.6248 | 0.6248 | 0.6248 | fallback_general_bucket_or_overall |
| long05_25 | B2 | NO/NO | 0 | 0 | 0.6060 | 0.6060 | 0.6060 | fallback_general_bucket_or_overall |
| long05_25 | B2 | YES/NO | 0 | 0 | 0.4002 | 0.4002 | 0.4002 | fallback_general_bucket_or_overall |
| long05_25 | B3 | YES/YES | 0 | 0 | 0.6098 | 0.6098 | 0.6098 | fallback_general_bucket_or_overall |
| long05_25 | B3 | NO/NO | 0 | 0 | 0.5699 | 0.5699 | 0.5699 | fallback_general_bucket_or_overall |

## 3. OOS loss gate (formal real-vig panel)
No non-Gaussian copula passes the DEPLOYABLE FIX gate in both folds on the strict real-vig panel (evaluated hypotheses=16; many F2 cells are not estimable because real-vig 2025-26 extreme-tail legs are sparse).

| Legs | Band | Bucket | Fold | Model | n_test | dBrier vs Gauss | dLL vs Gauss | dBrier vs Indep | dLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 2 | lock80_96 | B2 | F1 | clayton | 612 | 0.000274 | 0.000558 | 0.000197 | 0.000399 | False | 0.99800 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | gumbel | 612 | 0.000087 | 0.000177 | 0.000009 | 0.000019 | False | 0.99600 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | student_t | 612 | -0.000336 | -0.000690 | -0.000414 | -0.000848 | True | 0.01099 | 0.08791 | 0.16484 |
| 2 | lock80_96 | B2 | F1 | survival_clayton | 612 | 0.000152 | 0.000310 | 0.000075 | 0.000152 | False | 0.99800 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | clayton | 495 | 0.000482 | 0.000972 | 0.000152 | 0.000307 | False | 0.85514 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | gumbel | 495 | 0.000384 | 0.000776 | 0.000054 | 0.000111 | False | 0.85614 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | student_t | 495 | -0.000294 | -0.000604 | -0.000624 | -0.001269 | False | 0.17982 | 0.95904 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | survival_clayton | 495 | 0.000422 | 0.000852 | 0.000092 | 0.000187 | False | 0.85914 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | clayton | 316 | 0.004000 | 0.008182 | 0.000787 | 0.001602 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | gumbel | 316 | 0.003292 | 0.006741 | 0.000079 | 0.000162 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | student_t | 316 | -0.001806 | -0.003711 | -0.005018 | -0.010291 | True | 0.00200 | 0.03197 | 0.03197 |
| 3 | lock80_96 | B2 | F1 | survival_clayton | 316 | 0.003511 | 0.007187 | 0.000298 | 0.000607 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | clayton | 429 | 0.000502 | 0.001023 | 0.000152 | 0.000309 | False | 0.70929 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | gumbel | 429 | 0.000357 | 0.000729 | 0.000008 | 0.000016 | False | 0.70729 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | student_t | 429 | -0.000382 | -0.000776 | -0.000732 | -0.001489 | False | 0.32368 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | survival_clayton | 429 | 0.000409 | 0.000835 | 0.000060 | 0.000121 | False | 0.71029 | 1.00000 | 1.00000 |

## 4. Probability-only translated lock diagnostic (NOT gate-eligible; no ROI claim)
- `translated_main_fair` lock rows (NBA, fair==ask, zero-vig synthetic ask): evaluated hypotheses=48; diagnostic deployable candidates=0 (probability-only, explicitly excluded from EDGE/ROI claims).
| Legs | Band | Bucket | Fold | Model | n_test | dBrier vs Gauss | dLL vs Gauss | dBrier vs Indep | dLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 2 | lock80_96 | B1 | F1 | clayton | 103123 | 0.000086 | 0.000251 | 0.000085 | 0.000292 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F1 | gumbel | 103123 | 0.000071 | 0.000198 | 0.000070 | 0.000239 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F1 | student_t | 103123 | 0.000002 | 0.000019 | 0.000002 | 0.000060 | False | 0.96703 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F1 | survival_clayton | 103123 | 0.000069 | 0.000188 | 0.000068 | 0.000229 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F2 | clayton | 97095 | 0.000049 | 0.000153 | 0.000018 | 0.000135 | False | 0.99700 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F2 | gumbel | 97095 | 0.000033 | 0.000101 | 0.000002 | 0.000083 | False | 0.97702 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F2 | student_t | 97095 | 0.000012 | 0.000044 | -0.000019 | 0.000025 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B1 | F2 | survival_clayton | 97095 | 0.000026 | 0.000077 | -0.000004 | 0.000058 | False | 0.92607 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | clayton | 155260 | 0.000004 | 0.000015 | 0.000033 | 0.000101 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | gumbel | 155260 | 0.000000 | 0.000002 | 0.000030 | 0.000088 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | student_t | 155260 | 0.000002 | 0.000012 | 0.000031 | 0.000098 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F1 | survival_clayton | 155260 | -0.000001 | -0.000001 | 0.000029 | 0.000085 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F2 | clayton | 151997 | -0.000014 | -0.000034 | 0.000004 | 0.000022 | False | 0.88811 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F2 | gumbel | 151997 | -0.000009 | -0.000024 | 0.000009 | 0.000031 | False | 0.99401 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F2 | student_t | 151997 | 0.000016 | 0.000053 | 0.000034 | 0.000108 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B2 | F2 | survival_clayton | 151997 | -0.000015 | -0.000041 | 0.000003 | 0.000014 | False | 0.89011 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | clayton | 52060 | 0.000052 | 0.000155 | 0.000017 | 0.000054 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | gumbel | 52060 | 0.000032 | 0.000095 | -0.000003 | -0.000007 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | student_t | 52060 | 0.000004 | 0.000025 | -0.000031 | -0.000076 | False | 0.89510 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F1 | survival_clayton | 52060 | 0.000036 | 0.000105 | 0.000001 | 0.000004 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F2 | clayton | 50780 | 0.000042 | 0.000124 | -0.000015 | -0.000034 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F2 | gumbel | 50780 | 0.000030 | 0.000087 | -0.000027 | -0.000071 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F2 | student_t | 50780 | 0.000012 | 0.000033 | -0.000044 | -0.000125 | False | 0.98801 | 1.00000 | 1.00000 |
| 2 | lock80_96 | B3 | F2 | survival_clayton | 50780 | 0.000035 | 0.000103 | -0.000021 | -0.000055 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F1 | clayton | 89506 | 0.000112 | 0.000272 | 0.000288 | 0.000753 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F1 | gumbel | 89506 | 0.000103 | 0.000246 | 0.000280 | 0.000726 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F1 | student_t | 89506 | 0.000023 | 0.000067 | 0.000199 | 0.000548 | False | 0.99900 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F1 | survival_clayton | 89506 | 0.000089 | 0.000201 | 0.000266 | 0.000681 | False | 0.99900 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F2 | clayton | 83355 | 0.000010 | 0.000027 | -0.000049 | -0.000033 | False | 0.99500 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F2 | gumbel | 83355 | 0.000009 | 0.000022 | -0.000051 | -0.000038 | False | 0.96004 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F2 | student_t | 83355 | 0.000015 | 0.000040 | -0.000044 | -0.000020 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B1 | F2 | survival_clayton | 83355 | -0.000012 | -0.000034 | -0.000071 | -0.000094 | False | 0.34665 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | clayton | 31127 | 0.000085 | 0.000200 | 0.000035 | 0.000085 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | gumbel | 31127 | 0.000037 | 0.000087 | -0.000013 | -0.000028 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | student_t | 31127 | 0.000004 | 0.000013 | -0.000047 | -0.000101 | False | 0.73626 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F1 | survival_clayton | 31127 | 0.000045 | 0.000106 | -0.000005 | -0.000009 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F2 | clayton | 30532 | -0.000003 | 0.000002 | 0.000011 | 0.000041 | False | 0.85415 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F2 | gumbel | 30532 | -0.000013 | -0.000026 | 0.000001 | 0.000012 | False | 0.64236 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F2 | student_t | 30532 | 0.000042 | 0.000107 | 0.000056 | 0.000145 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B2 | F2 | survival_clayton | 30532 | -0.000028 | -0.000058 | -0.000013 | -0.000020 | False | 0.29471 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | clayton | 10440 | 0.000001 | 0.000003 | 0.000161 | 0.000389 | False | 0.99500 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | gumbel | 10440 | 0.000006 | 0.000013 | 0.000167 | 0.000399 | False | 0.99600 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | student_t | 10440 | 0.000007 | 0.000026 | 0.000167 | 0.000412 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F1 | survival_clayton | 10440 | -0.000000 | -0.000003 | 0.000160 | 0.000383 | False | 0.99600 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F2 | clayton | 10200 | -0.000074 | -0.000161 | 0.000007 | 0.000024 | False | 0.69630 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F2 | gumbel | 10200 | -0.000020 | -0.000043 | 0.000061 | 0.000142 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F2 | student_t | 10200 | 0.000011 | 0.000026 | 0.000092 | 0.000211 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | lock80_96 | B3 | F2 | survival_clayton | 10200 | -0.000029 | -0.000064 | 0.000052 | 0.000121 | False | 0.99800 | 1.00000 | 1.00000 |

## 5. Empirical vs model co-bust (lock) and co-hit (longshot) rates
| Panel | Legs | Band | Bucket | Fold | n | Emp co-bust | Clayton co-bust | Emp co-hit | Gumbel co-hit | Survival-Clayton co-hit | Joint-hit lift | Co-miss lift |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| translated_diag | 2 | lock80_96 | B1 | F1 | 103123 | 0.0209 | 0.0209 | 0.7576 | 0.7758 | 0.7758 | 0.9838 | 1.3994 |
| translated_diag | 2 | lock80_96 | B2 | F1 | 155260 | 0.0174 | 0.0162 | 0.7565 | 0.7691 | 0.7691 | 0.9844 | 1.1416 |
| translated_diag | 2 | lock80_96 | B3 | F1 | 52060 | 0.0165 | 0.0160 | 0.7533 | 0.7688 | 0.7688 | 0.9803 | 1.0825 |
| translated_diag | 3 | lock80_96 | B1 | F1 | 89506 | 0.0042 | 0.0044 | 0.6650 | 0.6873 | 0.6873 | 0.9838 | 2.3147 |
| translated_diag | 3 | lock80_96 | B2 | F1 | 31127 | 0.0021 | 0.0023 | 0.6616 | 0.6764 | 0.6764 | 0.9812 | 1.1135 |
| translated_diag | 3 | lock80_96 | B3 | F1 | 10440 | 0.0025 | 0.0027 | 0.6527 | 0.6788 | 0.6785 | 0.9688 | 1.3136 |
| translated_diag | 2 | lock80_96 | B1 | F2 | 97095 | 0.0197 | 0.0224 | 0.7661 | 0.7771 | 0.7773 | 0.9950 | 1.3125 |
| translated_diag | 2 | lock80_96 | B2 | F2 | 151997 | 0.0157 | 0.0162 | 0.7652 | 0.7693 | 0.7692 | 0.9955 | 1.0315 |
| translated_diag | 2 | lock80_96 | B3 | F2 | 50780 | 0.0153 | 0.0163 | 0.7665 | 0.7692 | 0.7692 | 0.9972 | 1.0023 |
| translated_diag | 3 | lock80_96 | B1 | F2 | 83355 | 0.0039 | 0.0044 | 0.6762 | 0.6885 | 0.6881 | 1.0007 | 2.1407 |
| translated_diag | 3 | lock80_96 | B2 | F2 | 30532 | 0.0022 | 0.0021 | 0.6715 | 0.6760 | 0.6761 | 0.9954 | 1.1903 |
| translated_diag | 3 | lock80_96 | B3 | F2 | 10200 | 0.0017 | 0.0022 | 0.6721 | 0.6745 | 0.6747 | 0.9979 | 0.8772 |
| realvig | 2 | lock80_96 | B2 | F1 | 612 | 0.0964 | 0.0583 | 0.5016 | 0.5795 | 0.5799 | 0.8656 | 1.6875 |
| realvig | 2 | lock80_96 | B3 | F1 | 495 | 0.1232 | 0.0597 | 0.5354 | 0.5792 | 0.5796 | 0.9263 | 2.1425 |
| realvig | 3 | lock80_96 | B2 | F1 | 316 | 0.0253 | 0.0147 | 0.3006 | 0.4399 | 0.4406 | 0.6839 | 1.8304 |
| realvig | 3 | lock80_96 | B3 | F1 | 429 | 0.0606 | 0.0147 | 0.4149 | 0.4391 | 0.4400 | 0.9451 | 4.3729 |

## 6. RFQ comparison, ROI gates, and F3 zero-refit Dec-2026 real Kalshi
- ROI trade rule: buy combo when model p_joint > RFQ price q_rfq + exact Kalshi taker ceil fee, where q_rfq = prod(leg ask)/H_median; min 30 trades; maker fee sensitivity only (shadow_quotes.db absent, so no maker-ROI claim).
- Real-vig F1/F2 taker ROI records total=42; with n_trades>=30: 0; positive point ROI: 0; pass_ci_both: 0.

| F3 Cell | n | games | dates | Emp co-bust | Clayton co-bust | Emp co-hit | Gumbel co-hit | Best loss model | Best taker ROI (n) | mean q_rfq | H fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| L2|lock80_96|B1|NO/NO|F3 | 5305 | 89 | 15 | 0.0268 | 0.0304 | 0.7732 | 0.7783 | student_t | insufficient | 1.0000 | False |
| L2|lock80_96|B1|YES/NO|F3 | 6322 | 89 | 15 | 0.0079 | 0.0180 | 0.7532 | 0.7536 | clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B1|YES/YES|F3 | 2070 | 89 | 15 | 0.0304 | 0.0315 | 0.7821 | 0.7647 | survival_clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B2|NO/NO|F3 | 15230 | 187 | 16 | 0.0185 | 0.0175 | 0.7715 | 0.7644 | survival_clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B2|YES/NO|F3 | 10699 | 93 | 15 | 0.0142 | 0.0189 | 0.7708 | 0.7552 | clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B2|YES/YES|F3 | 9645 | 90 | 15 | 0.0170 | 0.0198 | 0.7571 | 0.7434 | clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B3|NO/NO|F3 | 9881 | 187 | 16 | 0.0128 | 0.0169 | 0.7752 | 0.7620 | clayton | insufficient | 1.0000 | False |
| L2|lock80_96|B3|YES/YES|F3 | 5337 | 89 | 15 | 0.0152 | 0.0203 | 0.7637 | 0.7453 | student_t | insufficient | 1.0000 | False |
| L2|long05_25|B1|YES/YES|F3 | 5757 | 89 | 15 | 0.7685 | 0.7902 | 0.0283 | 0.0644 | independence | clayton:-0.4023 (3935) | 0.0411 | True |
| L2|long05_25|B2|NO/NO|F3 | 10166 | 92 | 15 | 0.7549 | 0.7231 | 0.0182 | 0.0225 | student_t | insufficient | 0.0420 | True |
| L2|long05_25|B2|YES/NO|F3 | 10775 | 101 | 16 | 0.7554 | 0.7386 | 0.0181 | 0.0198 | gaussian | insufficient | 0.0566 | True |
| L2|long05_25|B2|YES/YES|F3 | 15935 | 187 | 16 | 0.7642 | 0.7564 | 0.0223 | 0.0221 | gumbel | insufficient | 0.0324 | True |
| L2|long05_25|B3|NO/NO|F3 | 5340 | 89 | 15 | 0.7569 | 0.7358 | 0.0169 | 0.0344 | independence | insufficient | 0.0439 | True |
| L2|long05_25|B3|YES/YES|F3 | 10389 | 187 | 16 | 0.7666 | 0.7508 | 0.0134 | 0.0180 | gaussian | insufficient | 0.0338 | True |
| L3|lock80_96|B1|MIX|F3 | 7180 | 89 | 15 | 0.0015 | 0.0025 | 0.6613 | 0.6563 | clayton | insufficient | 1.0000 | False |
| L3|lock80_96|B1|NO|F3 | 3150 | 89 | 15 | 0.0063 | 0.0080 | 0.6860 | 0.6974 | survival_clayton | insufficient | 1.0000 | False |
| L3|lock80_96|B1|YES|F3 | 928 | 89 | 15 | 0.0075 | 0.0092 | 0.7198 | 0.6898 | gumbel | insufficient | 1.0000 | False |
| L3|lock80_96|B2|MIX|F3 | 2182 | 93 | 15 | 0.0032 | 0.0027 | 0.6691 | 0.6557 | student_t | insufficient | 1.0000 | False |
| L3|lock80_96|B2|NO|F3 | 4254 | 187 | 16 | 0.0054 | 0.0023 | 0.7090 | 0.6660 | clayton | insufficient | 0.9941 | False |
| L3|lock80_96|B2|YES|F3 | 2058 | 89 | 15 | 0.0019 | 0.0031 | 0.6492 | 0.6427 | student_t | insufficient | 0.9837 | False |
| L3|lock80_96|B3|NO|F3 | 2244 | 187 | 16 | 0.0031 | 0.0023 | 0.6823 | 0.6650 | clayton | insufficient | 0.9998 | False |
| L3|lock80_96|B3|YES|F3 | 1065 | 89 | 15 | 0.0009 | 0.0029 | 0.6648 | 0.6454 | gumbel | insufficient | 0.9999 | False |
| L3|long05_25|B2|MIX|F3 | 2274 | 101 | 16 | 0.6579 | 0.6332 | 0.0013 | 0.0029 | gaussian | insufficient | 0.0086 | True |
| L3|long05_25|B2|YES|F3 | 4372 | 187 | 16 | 0.6997 | 0.6618 | 0.0057 | 0.0087 | survival_clayton | insufficient | 0.0048 | True |
| L3|long05_25|B3|YES|F3 | 2244 | 187 | 16 | 0.6805 | 0.6500 | 0.0036 | 0.0025 | survival_clayton | insufficient | 0.0049 | True |
- F3 skipped cells: 7; audit: {'results_binary_tickers': 28327, 'results_scalar_dropped': 316, 'snapshot_files': 464, 'raw_quote_rows': 500546, 'dedup_ticker_side_rows': 27394, 'excluded_nov28_29_rows': 0, 'dec2026_settled_rows_before_dnp': 27394, 'date_min': '2026-12-03', 'date_max': '2026-12-22', 'injury_out_rows_dropped': 0, 'box_dec_files': 135, 'box_dec_dates': 21, 'box_dnp_name_dates': 556, 'box_dnp_matched_rows_dropped': 0, 'legs_after_dnp': 27394, 'n_unique_tickers': 13697, 'n_unique_gids': 188, 'n_et_dates': 16, 'dates': ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22'], 'by_sport': {'NBA': 23150, 'NHL': 4244}, 'by_series': {'KXNBAREB': 6528, 'KXNBA3PT': 6080, 'KXNBAPTS': 6054, 'KXNBAAST': 4488, 'KXNHLPTS': 4244}, 'band_leg_counts': {'lock80_96': {'n_raw': 8496, 'n_dedup': 7810, 'by_sport': {'NBA': 6405, 'NHL': 1405}, 'by_date': {'2026-12-03': 410, '2026-12-04': 220, '2026-12-05': 326, '2026-12-06': 556, '2026-12-07': 339, '2026-12-08': 307, '2026-12-09': 41, '2026-12-10': 1127, '2026-12-11': 142, '2026-12-12': 776, '2026-12-13': 408, '2026-12-16': 975, '2026-12-17': 332, '2026-12-18': 907, '2026-12-21': 719, '2026-12-22': 225}, 'hit_rate': 0.8749039692701664}, 'long05_25': {'n_raw': 10020, 'n_dedup': 8447, 'by_sport': {'NBA': 6923, 'NHL': 1524}, 'by_date': {'2026-12-03': 440, '2026-12-04': 232, '2026-12-05': 361, '2026-12-06': 607, '2026-12-07': 364, '2026-12-08': 323, '2026-12-09': 44, '2026-12-10': 1215, '2026-12-11': 154, '2026-12-12': 827, '2026-12-13': 449, '2026-12-16': 1051, '2026-12-17': 360, '2026-12-18': 983, '2026-12-21': 793, '2026-12-22': 244}, 'hit_rate': 0.12927666627204926}}, 'f3_pair_counts': {'F3_lock80_96|lock80_96|pair_cell_counts': {'B1|NO/NO': 5305, 'B1|YES/NO': 6322, 'B1|YES/YES': 2070, 'B2|NO/NO': 15230, 'B2|YES/NO': 10699, 'B2|YES/YES': 9645, 'B3|NO/NO': 9881, 'B3|YES/YES': 5337}, 'F3_lock80_96|lock80_96|pairs_total': 64489, 'F3_long05_25|long05_25|pair_cell_counts': {'B1|NO/NO': 2624, 'B1|YES/NO': 7471, 'B1|YES/YES': 5757, 'B2|NO/NO': 10166, 'B2|YES/NO': 10775, 'B2|YES/YES': 15935, 'B3|NO/NO': 5340, 'B3|YES/YES': 10389}, 'F3_long05_25|long05_25|pairs_total': 68457}, 'f3_triple_counts': {'F3_lock80_96|lock80_96|triple_cell_counts': {'B1|MIX': 7180, 'B1|NO': 3150, 'B1|YES': 928, 'B2|MIX': 2182, 'B2|NO': 4254, 'B2|YES': 2058, 'B3|NO': 2244, 'B3|YES': 1065}, 'F3_lock80_96|lock80_96|triples_total': 23061, 'F3_long05_25|long05_25|triple_cell_counts': {'B1|MIX': 8470, 'B1|NO': 1264, 'B1|YES': 3538, 'B2|MIX': 2274, 'B2|NO': 2102, 'B2|YES': 4372, 'B3|NO': 1068, 'B3|YES': 2244}, 'F3_long05_25|long05_25|triples_total': 25332}}.
- EDGE records=0, edge wins=0.

## 7. Multiplicity, guardrails, and limitations
- Loss families: real-vig=16 hypotheses; translated probability-only diagnostic=48; B=1000 game+date cluster bootstrap; p floor=0.00100; BH and Holm reported for every hypothesis.
- CoS-064: `translated_main_fair` rows (fair==ask zero-vig synthetic) NEVER enter ROI/EDGE gates; only real-vig consensus_main/book_contract/book_game_contract asks and real Kalshi F3 asks are used for ROI. F3 uses 16 ET dates (>=15) and 27,394+ settled leg-sides (>=23k) from full quote_time_log + results.jsonl; box-score DNP dates converted UTC->America/New_York ET before join.
- CoS-064 maker guardrail: shadow_quotes.db file is absent under research/line_movement/shadow_logger/ (only -wal/-shm exist), so fill-conditional maker adverse-selection sim was not run; maker fee is reported only as fee sensitivity, not a maker-ROI claim.
- RFQ H for lock tail cells uses fill-level leg-ask product / combo price from `real_kalshi_combos.jsonl` read-only; many fills are multi-leg tickets, so applying H to 2/3-leg tail combos is a proxy. Longshot tail RFQ cells have no empirical fills and fall back to general/overall median H (flagged in JSON).
- Translated lock rows are NBA alt-line rows with alt_dist>=1 and fair==ask; their loss/co-bust diagnostic is probability-only and cannot support ROI or deployability.
- Trivariate copula CDF uses numerical quadrature (16x16 Gauss-Legendre, 12-node Student-t chi-square mixture); survival-Clayton is the 180-degree rotated Clayton copula.
- No raw prediction dumps written; only this MD, JSON, and script.

## Artifacts
- Script: `research/freebuff_runs/fbq425_extreme_tail_copula_locks_and_longshots_vs_kalshi_rfq.py`
- JSON: `research/freebuff_runs/fbq425_extreme_tail_copula_locks_and_longshots_vs_kalshi_rfq.json`
- Markdown: `research/freebuff_runs/fbq425_extreme_tail_copula_locks_and_longshots_vs_kalshi_rfq.md`
