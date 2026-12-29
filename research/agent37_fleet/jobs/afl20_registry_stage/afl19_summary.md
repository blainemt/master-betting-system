# AFL-19 — Kalshi player-role bust models and ticket autopsy

Research/paper only. No live models, trading scripts, or bets were changed.

- Main batch: 9742d7e650e54820a624e2f6db76c62b; 36/36 logical shards succeeded.
- Total Agent37 cost including inspection and staging: 0.013980 USD; remaining balance 55.371653 USD.
- Cleanup errors: []; remaining AFL-19 sandboxes: 0.
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0.
- Tests: 289 (8 primary, 281 exploratory). Promoted: 0.
- Board forward period starts 2026-10-04. These historical dates were examined in earlier batches and are not an untouched prospective holdout.

## Primary hypotheses

| ID | Hypothesis | N | Games | Dates | Effect | t game / date | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Promoted |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | flag / board / forward / missed_>=2_of_last_10 | 2688 | 262 | 42 | +0.0064 | +0.91 / +1.09 | 0.4144 | 1 | 0.7967 | 1 | no |
| P02 | model / logistic / all / top_quintile | 18524 | 266 | 42 | +0.0020 | +2.28 / +2.10 | 0.06709 | 0.3354 | 0.2089 | 1 | no |
| P03 | model / hgb / all / top_decile | 18524 | 266 | 42 | -0.0001 | -0.11 / -0.10 | 0.9207 | 1 | 1 | 1 | no |
| P04 | taxonomy / forward265 / any_pregame_factor | 2649 | 197 | 30 | +0.0307 | +2.57 / +5.43 | 0.02152 | 0.08609 | 0.06617 | 1 | no |
| P05 | gate / board / forward / enhanced | 47109 | 1655 | 82 | +0.0059 | +3.69 / +2.93 | 0.01186 | 0.03557 | 0.03472 | 1 | no |
| P06 | gate / tickets / forward265 / enhanced | 265 | 768 | 48 | +0.3598 | +3.05 / +3.12 | 0.01186 | 0.02956 | 0.03444 | 1 | no |
| P07 | gate / tickets / forward265 / incremental | 265 | 768 | 48 | +0.1162 | +2.00 / +2.02 | 0.0676 | 0.4056 | 0.2402 | 1 | no |
| P08 | gate / board / forward / enhanced_plus_logistic | 47109 | 1655 | 82 | +0.0063 | +3.86 / +3.05 | 0.01186 | 0.02455 | 0.03444 | 0.887 | no |

## Track 1 — Player-role and floor features

Forward CORE5 player props with ask >= $0.80. Returns include the Kalshi taker fee.

| Flag | Legs | Games | Bust rate | Mean ask | Excess bust | Net ROI | t game / date |
|---|---|---|---|---|---|---|---|
| bench | 585 | 152 | 16.8% | 0.860 | +2.79 pp | -4.2% | +1.54 / +1.11 |
| low_minutes_floor | 840 | 163 | 13.8% | 0.864 | +0.21 pp | -1.2% | +0.14 / +0.14 |
| volatile_minutes | 479 | 136 | 18.0% | 0.860 | +3.97 pp | -5.5% | +1.87 / +1.80 |
| shrinking_minutes | 128 | 51 | 13.3% | 0.870 | +0.25 pp | -1.2% | +0.07 / +0.08 |
| repeated_low_minutes | 371 | 124 | 16.4% | 0.863 | +2.72 pp | -4.1% | +1.31 / +1.32 |
| injury_return | 392 | 107 | 11.0% | 0.873 | -1.70 pp | +1.1% | -0.90 / -0.94 |
| injury_listed | 209 | 22 | 10.5% | 0.887 | -0.78 pp | +0.1% | -0.45 / -0.35 |
| back_to_back | 296 | 19 | 14.5% | 0.877 | +2.21 pp | -3.3% | +0.77 / +1.00 |
| three_in_four | 634 | 33 | 13.6% | 0.879 | +1.43 pp | -2.4% | +0.89 / +1.17 |
| four_in_six | 702 | 37 | 13.7% | 0.879 | +1.59 pp | -2.6% | +1.01 / +1.41 |
| away_b2b | 187 | 13 | 13.4% | 0.876 | +0.95 pp | -1.9% | +0.33 / +0.48 |
| foul_trouble | 65 | 35 | 16.9% | 0.866 | +3.57 pp | -5.0% | +0.62 / +0.86 |
| missed_>=2_of_last_10 | 2688 | 262 | 11.3% | 0.893 | +0.64 pp | -1.4% | +0.91 / +1.09 |
| floor_below_threshold | 2173 | 174 | 14.7% | 0.860 | +0.75 pp | -1.8% | +0.85 / +0.83 |
| adverse_steam | 0 | 0 | — | — | — pp | — | — / — |
| blowout | 552 | 23 | 14.3% | 0.874 | +1.67 pp | -2.8% | +1.11 / +1.18 |
| wide_bid_ask | 1847 | 192 | 11.4% | 0.900 | +1.39 pp | -2.2% | +1.56 / +1.51 |
| same_player_stacking | 15530 | 191 | 10.9% | 0.898 | +0.74 pp | -1.5% | +1.79 / +1.58 |

### Walk-forward models

| Model / subset | Legs | Brier model | Brier raw ask | Brier skill | t game / date |
|---|---|---|---|---|---|
| model / logistic / all / brier | 18524 | 0.09841 | 0.09667 | -1.8% | -4.30 / -3.45 |
| model / ridge / all / brier | 18524 | 0.09780 | 0.09667 | -1.2% | -3.83 / -3.29 |
| model / hgb / all / brier | 18524 | 0.09880 | 0.09667 | -2.2% | -6.44 / -4.80 |
| model / logistic / yes / brier | 4058 | 0.11408 | 0.11193 | -1.9% | -2.67 / -2.78 |
| model / logistic / no / brier | 14466 | 0.09402 | 0.09239 | -1.8% | -3.70 / -3.05 |
| model / market_logistic / all / brier | 18524 | 0.09674 | 0.09667 | -0.1% | -1.28 / -1.31 |
| model / hgb / NBA / brier | 9509 | 0.10605 | 0.10483 | -1.2% | -4.84 / -5.78 |
| model / hgb / NFL / brier | 7574 | 0.08940 | 0.08591 | -4.1% | -4.96 / -4.04 |
| model / hgb / NHL / brier | 1441 | 0.10044 | 0.09936 | -1.1% | -1.19 / -1.23 |
| model / hgb / one_per_player / brier | 3767 | 0.10884 | 0.10689 | -1.8% | -3.48 / -3.23 |
| model / logistic / one_per_player / brier | 3767 | 0.10834 | 0.10689 | -1.4% | -2.35 / -2.58 |

Board savings assume a $1 stake on each leg. Tickets use actual stakes.

| Test | N | Skipped | Net savings | Gross losses prevented | Baseline ROI | Retained ROI | Excess-bust reduction | t game / date | Ex-top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| model / logistic / all / top_decile | 18524 | 316 | $10.62 | $51.00 | -1.3% | -1.3% | +0.03 pp | +1.14 / +1.20 | +0.0006 | +0.0004 |
| P02 model / logistic / all / top_quintile | 18524 | 1397 | $37.88 | $199.00 | -1.3% | -1.2% | +0.08 pp | +2.28 / +2.10 | +0.0020 | +0.0014 |
| model / ridge / all / top_decile | 18524 | 217 | $0.76 | $21.00 | -1.3% | -1.3% | -0.01 pp | +0.13 / +0.11 | +0.0000 | -0.0001 |
| model / ridge / all / top_quintile | 18524 | 1256 | $18.52 | $128.00 | -1.3% | -1.3% | +0.01 pp | +1.24 / +1.26 | +0.0010 | +0.0005 |
| P03 model / hgb / all / top_decile | 18524 | 1236 | -$1.60 | $128.00 | -1.3% | -1.4% | -0.10 pp | -0.11 / -0.10 | -0.0001 | -0.0005 |
| model / hgb / all / top_quintile | 18524 | 3181 | $23.17 | $329.00 | -1.3% | -1.4% | -0.11 pp | +0.93 / +0.96 | +0.0013 | +0.0006 |
| model / logistic / yes / top_decile | 4058 | 57 | $0.61 | $9.00 | -1.0% | -1.0% | -0.00 pp | +0.16 / +0.14 | +0.0002 | -0.0006 |
| model / logistic / yes / top_quintile | 4058 | 182 | -$4.93 | $20.00 | -1.0% | -1.2% | -0.15 pp | -0.94 / -0.87 | -0.0012 | -0.0020 |
| model / logistic / no / top_decile | 14466 | 259 | $10.01 | $42.00 | -1.4% | -1.4% | +0.03 pp | +1.20 / +1.30 | +0.0007 | +0.0004 |
| model / logistic / no / top_quintile | 14466 | 1215 | $42.81 | $179.00 | -1.4% | -1.2% | +0.15 pp | +2.62 / +2.84 | +0.0030 | +0.0023 |
| model / market_logistic / all / top_decile | 18524 | 0 | $0.00 | $0.00 | -1.3% | -1.3% | +0.00 pp | — / — | +0.0000 | +0.0000 |
| model / market_logistic / all / top_quintile | 18524 | 555 | $10.27 | $36.00 | -1.3% | -1.3% | +0.03 pp | +1.70 / +1.43 | +0.0006 | +0.0003 |
| model / hgb / NBA / top_decile | 9509 | 709 | $10.72 | $86.00 | -2.0% | -2.1% | -0.04 pp | +1.00 / +0.94 | +0.0011 | +0.0004 |
| model / hgb / NBA / top_quintile | 9509 | 1987 | $36.92 | $229.00 | -2.0% | -2.1% | -0.03 pp | +2.26 / +2.23 | +0.0039 | +0.0026 |
| model / hgb / NFL / top_decile | 7574 | 442 | -$14.11 | $33.00 | -0.6% | -0.9% | -0.22 pp | -1.39 / -1.69 | -0.0019 | -0.0024 |
| model / hgb / NFL / top_quintile | 7574 | 991 | -$15.97 | $81.00 | -0.6% | -1.0% | -0.31 pp | -0.87 / -1.07 | -0.0021 | -0.0035 |
| model / hgb / NHL / top_decile | 1441 | 85 | $1.79 | $9.00 | -0.3% | -0.2% | +0.12 pp | +0.58 / +0.47 | +0.0012 | +0.0002 |
| model / hgb / NHL / top_quintile | 1441 | 203 | $2.22 | $19.00 | -0.3% | -0.1% | +0.16 pp | +0.52 / +0.45 | +0.0015 | -0.0004 |
| model / hgb / one_per_player / top_decile | 3767 | 249 | -$0.62 | $27.00 | -1.3% | -1.4% | -0.09 pp | -0.11 / -0.10 | -0.0002 | -0.0008 |
| model / hgb / one_per_player / top_quintile | 3767 | 619 | $5.34 | $69.00 | -1.3% | -1.4% | -0.06 pp | +0.61 / +0.61 | +0.0014 | +0.0006 |
| model / logistic / one_per_player / top_decile | 3767 | 68 | $1.80 | $11.00 | -1.3% | -1.3% | +0.02 pp | +0.50 / +0.65 | +0.0005 | +0.0000 |
| model / logistic / one_per_player / top_quintile | 3767 | 275 | $13.80 | $46.00 | -1.3% | -1.0% | +0.24 pp | +1.97 / +1.95 | +0.0037 | +0.0025 |

Model veto thresholds were set from earlier scores, so the realized share of vetoed legs can differ from 10% or 20%.

## Track 2 — Mechanistic autopsy

Factors are observable warning signs, not proof of causation. A flagged leg can still lose through normal variance, and an unflagged leg is not necessarily unavoidable. Unique legs are ticker + side.

### All 574 real tickets

574 tickets; stake $1,528.96; P&L -$1,290.64; ROI -84.4%. 767 unique busted high-probability legs across 1533 ticket-leg occurrences. Graded high-probability occurrences: 12732; expected busts from recorded asks: 1375.9.

| Factor | Unique legs (overlap allowed) | Unique % | Exclusive waterfall | Waterfall % | Occurrences | Occurrence % | Tickets in dollar waterfall | Ticket losses |
|---|---|---|---|---|---|---|---|---|
| In-game placement | 143 | 18.6% | 143 | 18.6% | 229 | 14.9% | 68 | $165.41 |
| Wide Kalshi bid-ask spread | 109 | 14.2% | 100 | 13.0% | 201 | 13.1% | 53 | $86.08 |
| Adverse sharp-book steam | 2 | 0.3% | 1 | 0.1% | 3 | 0.2% | 0 | $0.00 |
| Same-player multi-stat stacking | 115 | 15.0% | 69 | 9.0% | 252 | 16.4% | 35 | $127.28 |
| Blowout script | 34 | 4.4% | 14 | 1.8% | 50 | 3.3% | 14 | $28.94 |
| Role/minutes/injury-return/fatigue/floor | 168 | 21.9% | 67 | 8.7% | 327 | 21.3% | 54 | $101.36 |
| Unflagged / unexplained tail variance | 373 | 48.6% | 373 | 48.6% | 740 | 48.3% | 123 | $223.92 |

Coverage among busted occurrences: {"busted_occurrences": 1533, "player_history": 1238, "player_props": 1248, "bid_ask": 1009, "steam": 65, "pregame_spread": 960, "timing_unknown": 15}.

Role subflags (unique legs): bench 36 (4.7%), low_minutes_floor 47 (6.1%), volatile_minutes 30 (3.9%), shrinking_minutes 13 (1.7%), repeated_low_minutes 26 (3.4%), injury_return 13 (1.7%), injury_listed 0 (0.0%), back_to_back 51 (6.6%), three_in_four 71 (9.3%), four_in_six 80 (10.4%), away_b2b 17 (2.2%), foul_trouble 2 (0.3%), missed_>=2_of_last_10 86 (11.2%), floor_below_threshold 122 (15.9%), A_2.0 2 (0.3%), B 74 (9.6%), C 34 (4.4%), D 35 (4.6%), ABCD_2.0 129 (16.8%).

Most common exact Venn combinations (unique legs):

- unflagged: 373 (48.6%)
- in_game_placement: 114 (14.9%)
- role_minutes_fatigue_floor: 67 (8.7%)
- same_player_stacking: 46 (6.0%)
- wide_bid_ask+role_minutes_fatigue_floor: 31 (4.0%)
- wide_bid_ask: 31 (4.0%)
- same_player_stacking+role_minutes_fatigue_floor: 21 (2.7%)
- wide_bid_ask+same_player_stacking+role_minutes_fatigue_floor: 20 (2.6%)
- wide_bid_ask+same_player_stacking: 7 (0.9%)
- blowout_script+role_minutes_fatigue_floor: 7 (0.9%)
- blowout_script: 7 (0.9%)
- in_game_placement+same_player_stacking+role_minutes_fatigue_floor: 6 (0.8%)

### 404 confirmed-pregame tickets (including NCAAB shadow tickets)

404 tickets; stake $961.77; P&L -$835.25; ROI -86.8%. 560 unique busted high-probability legs across 1039 ticket-leg occurrences. Graded high-probability occurrences: 8849; expected busts from recorded asks: 990.8.

| Factor | Unique legs (overlap allowed) | Unique % | Exclusive waterfall | Waterfall % | Occurrences | Occurrence % | Tickets in dollar waterfall | Ticket losses |
|---|---|---|---|---|---|---|---|---|
| In-game placement | 0 | 0.0% | 0 | 0.0% | 0 | 0.0% | 0 | $0.00 |
| Wide Kalshi bid-ask spread | 92 | 16.4% | 92 | 16.4% | 167 | 16.1% | 48 | $80.09 |
| Adverse sharp-book steam | 1 | 0.2% | 0 | 0.0% | 2 | 0.2% | 0 | $0.00 |
| Same-player multi-stat stacking | 79 | 14.1% | 55 | 9.8% | 124 | 11.9% | 30 | $109.86 |
| Blowout script | 17 | 3.0% | 9 | 1.6% | 30 | 2.9% | 13 | $27.93 |
| Role/minutes/injury-return/fatigue/floor | 134 | 23.9% | 62 | 11.1% | 218 | 21.0% | 53 | $98.86 |
| Unflagged / unexplained tail variance | 342 | 61.1% | 342 | 61.1% | 662 | 63.7% | 118 | $213.95 |

Coverage among busted occurrences: {"busted_occurrences": 1039, "player_history": 832, "player_props": 838, "bid_ask": 707, "steam": 47, "pregame_spread": 760, "timing_unknown": 0}.

Role subflags (unique legs): bench 23 (4.1%), low_minutes_floor 31 (5.5%), volatile_minutes 20 (3.6%), shrinking_minutes 10 (1.8%), repeated_low_minutes 14 (2.5%), injury_return 7 (1.2%), injury_listed 0 (0.0%), back_to_back 46 (8.2%), three_in_four 58 (10.4%), four_in_six 65 (11.6%), away_b2b 15 (2.7%), foul_trouble 1 (0.2%), missed_>=2_of_last_10 68 (12.1%), floor_below_threshold 88 (15.7%), A_2.0 1 (0.2%), B 49 (8.8%), C 17 (3.0%), D 26 (4.6%), ABCD_2.0 86 (15.4%).

Most common exact Venn combinations (unique legs):

- unflagged: 342 (61.1%)
- role_minutes_fatigue_floor: 62 (11.1%)
- same_player_stacking: 38 (6.8%)
- wide_bid_ask+role_minutes_fatigue_floor: 33 (5.9%)
- wide_bid_ask: 31 (5.5%)
- wide_bid_ask+same_player_stacking+role_minutes_fatigue_floor: 16 (2.9%)
- same_player_stacking+role_minutes_fatigue_floor: 14 (2.5%)
- wide_bid_ask+same_player_stacking: 6 (1.1%)
- blowout_script: 5 (0.9%)
- blowout_script+role_minutes_fatigue_floor: 4 (0.7%)
- wide_bid_ask+blowout_script+role_minutes_fatigue_floor: 3 (0.5%)
- same_player_stacking+blowout_script: 2 (0.4%)

### December 26 — 40 tickets

40 tickets; stake $205.45; P&L -$205.50; ROI -100.0%. 47 unique busted high-probability legs across 208 ticket-leg occurrences. Graded high-probability occurrences: 1560; expected busts from recorded asks: 151.6.

| Factor | Unique legs (overlap allowed) | Unique % | Exclusive waterfall | Waterfall % | Occurrences | Occurrence % | Tickets in dollar waterfall | Ticket losses |
|---|---|---|---|---|---|---|---|---|
| In-game placement | 17 | 36.2% | 17 | 36.2% | 45 | 21.6% | 14 | $68.91 |
| Wide Kalshi bid-ask spread | 0 | 0.0% | 0 | 0.0% | 0 | 0.0% | 0 | $0.00 |
| Adverse sharp-book steam | 0 | 0.0% | 0 | 0.0% | 0 | 0.0% | 0 | $0.00 |
| Same-player multi-stat stacking | 17 | 36.2% | 10 | 21.3% | 75 | 36.1% | 3 | $20.20 |
| Blowout script | 0 | 0.0% | 0 | 0.0% | 0 | 0.0% | 0 | $0.00 |
| Role/minutes/injury-return/fatigue/floor | 16 | 34.0% | 6 | 12.8% | 59 | 28.4% | 6 | $29.89 |
| Unflagged / unexplained tail variance | 14 | 29.8% | 14 | 29.8% | 73 | 35.1% | 13 | $60.78 |

Coverage among busted occurrences: {"busted_occurrences": 208, "player_history": 195, "player_props": 196, "bid_ask": 71, "steam": 1, "pregame_spread": 163, "timing_unknown": 0}.

Role subflags (unique legs): bench 3 (6.4%), low_minutes_floor 7 (14.9%), volatile_minutes 5 (10.6%), shrinking_minutes 7 (14.9%), repeated_low_minutes 4 (8.5%), injury_return 2 (4.3%), injury_listed 0 (0.0%), back_to_back 0 (0.0%), three_in_four 0 (0.0%), four_in_six 0 (0.0%), away_b2b 0 (0.0%), foul_trouble 0 (0.0%), missed_>=2_of_last_10 7 (14.9%), floor_below_threshold 14 (29.8%), A_2.0 0 (0.0%), B 11 (23.4%), C 0 (0.0%), D 0 (0.0%), ABCD_2.0 11 (23.4%).

Most common exact Venn combinations (unique legs):

- unflagged: 14 (29.8%)
- in_game_placement: 10 (21.3%)
- role_minutes_fatigue_floor: 6 (12.8%)
- in_game_placement+same_player_stacking+role_minutes_fatigue_floor: 5 (10.6%)
- same_player_stacking: 5 (10.6%)
- same_player_stacking+role_minutes_fatigue_floor: 5 (10.6%)
- in_game_placement+same_player_stacking: 2 (4.3%)

### Count reconciliation

December 26 has 47 unique busted legs that were priced at $0.80 or higher on at least one ticket, across 208 ticket-leg occurrences. AFL-15 reported 46; the source of that one-leg difference was not resolved. AFL-19 includes every graded busted leg recorded at $0.80 or higher. The 404 confirmed-pregame tickets include NCAAB shadow tickets, matching AFL-16; 305 of them are CORE5.

### Correlated busts

| Cohort | Pair type | Pairs | Co-bust rate | Independent expectation |
|---|---|---|---|---|
| all574 | same_player | 1682 | 5.11% | 0.92% |
| all574 | same_game_different_player | 44311 | 1.42% | 1.04% |
| all574 | different_game | 265750 | 1.32% | 1.04% |
| confirmed_pregame404 | same_player | 613 | 3.92% | 0.80% |
| confirmed_pregame404 | same_game_different_player | 18719 | 1.23% | 1.09% |
| confirmed_pregame404 | different_game | 124984 | 1.21% | 1.15% |
| dec26 | same_player | 464 | 6.47% | 0.88% |
| dec26 | same_game_different_player | 8324 | 1.47% | 0.91% |
| dec26 | different_game | 39287 | 1.47% | 0.75% |

## Track 3 — Pre-placement bust-risk gate

The enhanced gate is ABCD_2.0 plus up to two role/floor flags selected daily from earlier data. Tickets are skipped in full. December 26 is a single-day diagnostic.

| Test | N | Skipped | Net savings | Gross losses prevented | Baseline ROI | Retained ROI | Excess-bust reduction | t game / date | Ex-top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| P05 gate / board / forward / enhanced | 47109 | 16373 | $279.79 | $1,847.00 | -2.5% | -2.9% | -0.38 pp | +3.69 / +2.93 | +0.0059 | +0.0049 |
| gate / board / forward / ABCD_2.0 | 47109 | 16277 | $283.19 | $1,837.00 | -2.5% | -2.9% | -0.36 pp | +3.73 / +2.98 | +0.0060 | +0.0050 |
| gate / board / forward / incremental | 47109 | 96 | -$3.40 | $10.00 | -2.5% | -2.5% | -0.01 pp | -0.98 / -1.37 | -0.0001 | -0.0001 |
| P06 gate / tickets / forward265 / enhanced | 265 | 123 | $270.58 | $302.37 | -66.2% | -51.0% | +2.26 pp | +3.05 / +3.12 | +0.3626 | +0.2471 |
| gate / tickets / forward265 / ABCD_2.0 | 265 | 91 | $183.21 | $215.00 | -66.2% | -59.1% | +2.24 pp | +2.96 / +3.05 | +0.2455 | +0.1990 |
| P07 gate / tickets / forward265 / incremental | 265 | 32 | $87.37 | $87.37 | -66.2% | -61.7% | -0.41 pp | +2.00 / +2.02 | +0.1171 | +0.0481 |
| P08 gate / board / forward / enhanced_plus_logistic | 47109 | 16628 | $294.52 | $1,891.00 | -2.5% | -2.9% | -0.36 pp | +3.86 / +3.05 | +0.0063 | +0.0052 |
| gate / tickets / forward265 / enhanced_plus_logistic | 265 | 135 | $312.50 | $349.03 | -66.2% | -46.7% | +2.35 pp | +2.95 / +3.04 | +0.4188 | +0.2768 |
| gate / tickets / dec26 / enhanced_plus_logistic | 40 | 30 | $163.80 | $163.80 | -100.0% | -100.1% | -0.47 pp | — / +57.14 | +0.8171 | +0.0000 |
| gate / tickets / dec26 / enhanced | 40 | 25 | $138.91 | $138.91 | -100.0% | -100.1% | -1.10 pp | — / +57.14 | +0.6930 | +0.0000 |
| gate / tickets / dec26_core5 / enhanced | 40 | 25 | $138.91 | $138.91 | -100.0% | -100.1% | -1.10 pp | — / +57.14 | +0.6930 | +0.0000 |
| gate / tickets / dec26 / ABCD_2.0 | 40 | 13 | $79.12 | $79.12 | -100.0% | -100.0% | +0.99 pp | — / +57.14 | +0.3947 | +0.0000 |
| gate / tickets / dec26_core5 / ABCD_2.0 | 40 | 13 | $79.12 | $79.12 | -100.0% | -100.0% | +0.99 pp | — / +57.14 | +0.3947 | +0.0000 |
| gate / tickets / dec26 / incremental | 40 | 12 | $59.79 | $59.79 | -100.0% | -100.0% | -0.91 pp | — / +57.14 | +0.2982 | +0.0000 |
| gate / tickets / dec26_core5 / incremental | 40 | 12 | $59.79 | $59.79 | -100.0% | -100.0% | -0.91 pp | — / +57.14 | +0.2982 | +0.0000 |
| gate / board / forward_one_per_game / enhanced | 1655 | 20 | $2.37 | $5.00 | -2.6% | -2.5% | +0.09 pp | +1.01 / +1.00 | +0.0014 | +0.0008 |
| gate / board / forward_one_per_game / ABCD_2.0 | 1655 | 14 | $0.94 | $3.00 | -2.6% | -2.5% | +0.03 pp | +0.51 / +0.53 | +0.0006 | -0.0000 |
| gate / board / forward / NBA / enhanced | 20700 | 8656 | $200.45 | $1,082.00 | -2.4% | -2.4% | -0.09 pp | +4.45 / +3.19 | +0.0097 | +0.0075 |
| gate / board / forward / NFL / enhanced | 8864 | 7643 | $79.98 | $757.00 | -1.0% | -1.0% | +0.21 pp | +1.32 / +1.26 | +0.0091 | +0.0045 |
| gate / board / forward / NHL / enhanced | 3319 | 74 | -$0.65 | $8.00 | -0.5% | -0.6% | -0.02 pp | -0.21 / -0.22 | -0.0002 | -0.0005 |
| gate / board / forward / NCAAB / enhanced | 27183 | 107 | $2.38 | $15.00 | -3.0% | -3.0% | -0.00 pp | +0.36 / +0.63 | +0.0001 | -0.0000 |
| gate / board / forward / NCAAF / enhanced | 14226 | 0 | $0.00 | $0.00 | -4.1% | -4.1% | +0.00 pp | — / — | +0.0000 | +0.0000 |
| gate / tickets / all574 / enhanced | 574 | 247 | $566.06 | $600.87 | -84.4% | -75.9% | -0.16 pp | +3.80 / +4.39 | +0.3717 | +0.3171 |
| gate / tickets / all574 / ABCD_2.0 | 574 | 190 | $424.88 | $456.68 | -84.4% | -79.0% | +0.51 pp | +3.75 / +4.57 | +0.2790 | +0.2417 |
| gate / tickets / confirmed_pregame404 / enhanced | 305 | 159 | $367.69 | $402.51 | -85.0% | -75.6% | +1.28 pp | +3.18 / +3.54 | +0.4750 | +0.3442 |
| gate / tickets / confirmed_pregame404 / ABCD_2.0 | 305 | 112 | $237.00 | $268.80 | -85.0% | -81.0% | +1.21 pp | +2.64 / +3.04 | +0.3196 | +0.2156 |
| gate / tickets / all_core5 / enhanced | 444 | 200 | $493.27 | $528.09 | -82.4% | -73.3% | +0.53 pp | +3.32 / +3.86 | +0.3686 | +0.3058 |
| gate / tickets / all_core5 / ABCD_2.0 | 444 | 153 | $362.59 | $394.38 | -82.4% | -77.0% | +1.14 pp | +3.30 / +4.00 | +0.2710 | +0.2277 |
| gate / tickets / ncaab / enhanced | 130 | 47 | $72.78 | $72.78 | -99.0% | -94.3% | -0.83 pp | +3.98 / +4.26 | +0.3988 | +0.3372 |
| gate / tickets / ncaab / ABCD_2.0 | 130 | 37 | $62.30 | $62.30 | -99.0% | -94.8% | -0.51 pp | +3.80 / +4.32 | +0.3413 | +0.3017 |
| gate / board / forward / month=2026-10 / enhanced | 12758 | 3486 | $53.58 | $357.00 | -3.5% | -4.2% | -0.64 pp | +1.37 / +1.07 | +0.0042 | +0.0009 |
| gate / board / forward / month=2026-11 / enhanced | 18800 | 4219 | $38.13 | $420.00 | -2.4% | -2.8% | -0.37 pp | +0.80 / +0.81 | +0.0020 | +0.0009 |
| gate / board / forward / month=2026-12 / enhanced | 15551 | 8668 | $188.08 | $1,070.00 | -1.8% | -1.4% | +0.34 pp | +4.34 / +3.33 | +0.0121 | +0.0094 |
| gate / tickets / forward265 / month=2026-09 / enhanced | 4 | 0 | $0.00 | $0.00 | -100.0% | -100.0% | — pp | — / — | +0.0000 | +0.0000 |
| gate / tickets / forward265 / month=2026-10 / enhanced | 57 | 10 | $19.43 | $19.43 | -75.9% | -73.7% | -1.58 pp | +1.93 / +1.72 | +0.0871 | +0.0401 |
| gate / tickets / forward265 / month=2026-11 / enhanced | 84 | 31 | $45.47 | $45.47 | -15.5% | +20.6% | +1.89 pp | +2.61 / +3.75 | +0.3113 | +0.2593 |
| gate / tickets / forward265 / month=2026-12 / enhanced | 120 | 82 | $205.68 | $237.47 | -79.4% | -65.8% | +1.89 pp | +4.40 / +4.25 | +0.7067 | +0.4740 |
| gate / board / forward / enhanced_plus_hgb_decile | 47109 | 16593 | $277.06 | $1,868.00 | -2.5% | -3.0% | -0.41 pp | +3.62 / +2.89 | +0.0059 | +0.0049 |
| gate / tickets / forward265 / enhanced_plus_hgb_decile | 265 | 142 | $295.61 | $338.00 | -66.2% | -49.8% | +1.40 pp | +3.15 / +3.26 | +0.3962 | +0.2820 |
| gate / tickets / dec26 / enhanced_plus_hgb_decile | 40 | 26 | $143.90 | $143.90 | -100.0% | -100.1% | -1.03 pp | — / +57.14 | +0.7179 | +0.0000 |
| gate / board / forward / ABCD_plus_fixed_role | 47109 | 16944 | $285.81 | $1,910.00 | -2.5% | -3.0% | -0.41 pp | +3.74 / +3.02 | +0.0061 | +0.0051 |
| gate / board / forward / enhanced_plus_wide_spread | 47109 | 22047 | $689.33 | $2,695.00 | -2.5% | -2.0% | +0.53 pp | +7.99 / +5.66 | +0.0146 | +0.0136 |
| gate / tickets / forward265 / ABCD_plus_fixed_role | 265 | 145 | $311.88 | $353.40 | -66.2% | -47.5% | +2.30 pp | +3.05 / +3.14 | +0.4180 | +0.2843 |
| gate / tickets / forward265 / enhanced_plus_wide_spread | 265 | 132 | $305.71 | $337.51 | -66.2% | -46.8% | +2.26 pp | +3.11 / +3.20 | +0.4097 | +0.2823 |
| gate / board / forward / player_props / enhanced | 19403 | 15900 | $243.08 | $1,754.00 | -1.5% | -1.4% | +0.18 pp | +3.37 / +3.01 | +0.0125 | +0.0107 |
| gate / board / forward / game_markets / enhanced | 27706 | 473 | $36.70 | $93.00 | -3.2% | -3.1% | +0.06 pp | +2.05 / +1.99 | +0.0013 | +0.0010 |
| gate / board / forward / liquid / enhanced | 39943 | 14881 | $249.73 | $1,684.00 | -1.8% | -2.0% | -0.08 pp | +3.46 / +2.83 | +0.0063 | +0.0052 |
| gate / tickets / forward265 / enhanced_without_A_2.0 | 265 | 123 | $270.58 | $302.37 | -66.2% | -51.0% | +2.26 pp | +3.05 / +3.12 | +0.3626 | +0.2471 |
| gate / board / forward / enhanced_without_A_2.0 | 47109 | 15900 | $243.08 | $1,754.00 | -2.5% | -3.0% | -0.44 pp | +3.35 / +2.72 | +0.0052 | +0.0043 |
| gate / tickets / forward265 / enhanced_without_B | 265 | 116 | $281.89 | $281.89 | -66.2% | -45.9% | +1.96 pp | +3.54 / +3.65 | +0.3778 | +0.2668 |
| gate / board / forward / enhanced_without_B | 47109 | 2186 | $60.95 | $331.00 | -2.5% | -2.5% | -0.00 pp | +2.22 / +2.52 | +0.0013 | +0.0011 |
| gate / tickets / forward265 / enhanced_without_C | 265 | 121 | $268.46 | $300.26 | -66.2% | -51.3% | +2.29 pp | +3.02 / +3.09 | +0.3598 | +0.2434 |
| gate / board / forward / enhanced_without_C | 47109 | 16287 | $270.42 | $1,829.00 | -2.5% | -3.0% | -0.40 pp | +3.59 / +2.86 | +0.0057 | +0.0047 |
| gate / tickets / forward265 / enhanced_without_D | 265 | 119 | $266.37 | $298.16 | -66.2% | -51.5% | +2.48 pp | +2.99 / +3.05 | +0.3570 | +0.2397 |
| gate / board / forward / enhanced_without_D | 47109 | 16263 | $286.20 | $1,838.00 | -2.5% | -2.9% | -0.35 pp | +3.77 / +2.96 | +0.0061 | +0.0051 |

| Test | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni |
|---|---|---|---|---|
| P05 gate / board / forward / enhanced | 0.01186 | 0.03557 | 0.03472 | 1 |
| gate / board / forward / ABCD_2.0 | — | — | 0.03444 | 1 |
| P06 gate / tickets / forward265 / enhanced | 0.01186 | 0.02956 | 0.03444 | 1 |
| gate / tickets / forward265 / ABCD_2.0 | — | — | 0.0354 | 1 |
| P07 gate / tickets / forward265 / incremental | 0.0676 | 0.4056 | 0.2402 | 1 |
| P08 gate / board / forward / enhanced_plus_logistic | 0.01186 | 0.02455 | 0.03444 | 0.887 |
| gate / tickets / dec26 / enhanced_plus_logistic | — | — | 1 | 1 |
| gate / tickets / dec26 / enhanced | — | — | 1 | 1 |
| gate / tickets / dec26_core5 / enhanced | — | — | 1 | 1 |
| gate / tickets / dec26 / ABCD_2.0 | — | — | 1 | 1 |
| gate / tickets / dec26_core5 / ABCD_2.0 | — | — | 1 | 1 |
| gate / tickets / dec26 / incremental | — | — | 1 | 1 |
| gate / tickets / dec26_core5 / incremental | — | — | 1 | 1 |
| gate / board / forward_one_per_game / ABCD_2.0 | — | — | 1 | 1 |
| gate / tickets / all574 / ABCD_2.0 | — | — | 0.02079 | 0.1247 |
| gate / tickets / confirmed_pregame404 / ABCD_2.0 | — | — | 0.06982 | 1 |
| gate / tickets / all_core5 / ABCD_2.0 | — | — | 0.03444 | 0.5233 |
| gate / tickets / ncaab / ABCD_2.0 | — | — | 0.03444 | 0.5631 |
| gate / tickets / dec26 / enhanced_plus_hgb_decile | — | — | 1 | 1 |

Selected additional flags across forward dates: {"floor_below_threshold": 51, "low_minutes_floor": 15, "volatile_minutes": 36, "injury_return": 14, "repeated_low_minutes": 9, "foul_trouble": 9, "four_in_six": 2}.

## Data coverage and limitations

```json
{
  "history": {
    "NBA": {
      "rows": 38746,
      "players": 657,
      "min_date": "2025-10-21",
      "max_date": "2026-12-26",
      "fouls_rows": 36831
    },
    "NHL": {
      "rows": 69191,
      "players": 1019,
      "min_date": "2025-10-07",
      "max_date": "2026-12-26",
      "fouls_rows": 0
    },
    "NFL": {
      "rows": 18638,
      "players": 1066,
      "min_date": "2026-09-09",
      "max_date": "2026-12-26",
      "fouls_rows": 0
    }
  },
  "coverage": {
    "board": {
      "NBA": {
        "legs": 9509,
        "history": 9183,
        "stats": 9183,
        "fouls": 9183,
        "bid_ask": 9509
      },
      "NFL": {
        "legs": 9337,
        "history": 9088,
        "stats": 9052,
        "fouls": 0,
        "bid_ask": 9337
      },
      "NHL": {
        "legs": 1441,
        "history": 1421,
        "stats": 1421,
        "fouls": 0,
        "bid_ask": 1441
      }
    },
    "tickets": {
      "NBA": {
        "legs": 7416,
        "history": 7353,
        "stats": 7345,
        "fouls": 7353,
        "bid_ask": 4858
      },
      "NFL": {
        "legs": 1036,
        "history": 1011,
        "stats": 1002,
        "fouls": 0,
        "bid_ask": 299
      },
      "NHL": {
        "legs": 2129,
        "history": 2117,
        "stats": 2117,
        "fouls": 0,
        "bid_ask": 1293
      }
    },
    "dec26": {
      "NBA": {
        "legs": 1307,
        "history": 1305,
        "stats": 1305,
        "fouls": 1305,
        "bid_ask": 500
      },
      "NFL": {
        "legs": 139,
        "history": 139,
        "stats": 139,
        "fouls": 0,
        "bid_ask": 0
      },
      "NHL": {
        "legs": 21,
        "history": 21,
        "stats": 21,
        "fouls": 0,
        "bid_ask": 21
      }
    }
  },
  "ticket_spread_sources": {
    "missing": 8692,
    "receipt": 8642,
    "prior_quote": 914,
    "prior_quote_unprotected_equivalent": 94
  }
}
```

- Missed-game returns are inferred from prior team games and do not establish that the absence was an injury.
- NHL starter rate is a proxy based on prior time on ice of at least 14 minutes. NFL workload is offensive snap share.
- Missing bid/ask or player history is treated as unknown, not as evidence that the leg was safe.
- NCAAB is shadow-only and excluded from promotion.
- The board uses the latest valid pregame quote per contract, as in AFL-16; alternative lines from the same game are correlated.

## Recommendation for AFL-20

AFL-20 should freeze the current paper veto and study ticket construction itself: test whether limiting correlated exposure and the number of high-probability legs per ticket improves retained ROI, using only pre-placement information and a small preregistered family. Also improve immutable capture of bid/ask, injury, and lineup snapshots before placement.
