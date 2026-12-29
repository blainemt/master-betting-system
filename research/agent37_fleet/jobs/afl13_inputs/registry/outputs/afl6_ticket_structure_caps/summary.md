# AFL-6 — Ticket structure, exposure caps, pregame gate, and RFQ-aware multi-leg economics

Research/paper only. No live-model or parlay-builder edits, no git push, no real bets, no protected DBs opened.

## Verdict

**0 candidates promoted.** Ledger: 1909 rows, 1358 eligible hypotheses (1353 with a computable p-value). 11 eligible hypotheses reach t >= 3 in the positive direction on both clusters and pass BH, but **none pass Bonferroni** (0 Bonferroni passes). Every one of those is an *improvement versus a losing baseline*; none has a significantly positive net result of its own.

**Is there any leg count K and correlation-cap combination with positive net EV after the real RFQ fill haircut? No robust one.** 22 of 1,620 grid cells are positive after the haircut, and they collapse to 7 distinct results (the other cap settings produced identical tickets). All are K = 12 or 16 with max 1 leg per game, on 11–22 dates, with |t| < 1.5. The best, K16 highest-ask, max 1 per game, excluding NCAAB, is +13.3% (63 tickets, 11 dates, t_date 0.67); the pregame K16 version is +9.0% (104 tickets, 17 dates, t_date 0.42) and turns −1.9% without its top payout. Every K from 2 to 10 is negative after the haircut in every pool and policy. The closest is K10, all asks, highest ask, max 2 per game and 2 per team: −0.7% (298 tickets, 38 dates, t_date −0.05; −8.3% excluding its top payout). The best hp80 cells for K 2–10 sit between −9.7% and −13.3%.

## Batch telemetry

| Batch ID | Shards | Parallel | Sandbox | Wall | Est. cost | Deleted | cleanup_errors |
|---|---|---|---|---|---|---|---|
| `8036130e345b4f6981288921e6603a49` | 36/36 ok | 36 | 2 vCPU / 4 GB (144 GB) | 347.7 s | $0.01681 | 36/36 | `[]` |

Agent37 balance after the batch (Dec 27 ~00:40 PT): **$55.624636**. Four sandboxes from other fleet batches were running at that check and were not touched. No AFL-6 sandbox remains.

## Data and cutoff

- Source: already-staged safe AFL-5 research exports (`jobs/afl5_inputs/`), copied to `jobs/afl6_inputs/` (424 KB): ticket legs 18342 rows / 574 tickets, 2026-09-23 → 2026-12-26; RFQ rows 244, max slate 2026-12-26.
- Staging dropped 0 rows dated >= 2026-12-27 and 4 non-core leg rows. Every shard asserted max game_date <= 2026-12-26 and reported 0 rows dated >= 2026-12-27. Final holdout (Dec 28 2026 – Feb 25 2027): 0 rows.
- Zero gid overlap: 0 of 1,269 (sport, game) pairs span more than one game_date. Walk-forward selections use only dates before the scored date.
- Core 6 only. NCAAB is shadow-only and excluded from promotion.
- Pricing: reconstructed and counterfactual tickets are priced at the product of leg asks (independence posted price) times the empirical RFQ fill ratio for the posted-multiplier band. `filled_allin_mult` is treated as all-in; extra-fee sensitivities are reported alongside.
- RFQ haircut (filled/posted, n 182): <50x 0.859, 50-100x 0.653, 100-250x 0.627, 250-500x 0.698, 500-1000x 0.577, 1000x+ 0.275. Overall median 0.585.
- Caveat: short tickets at 1.1–7x fall in the <50x band, but that band has only 6 RFQ rows at <= 10x (median ratio ~0.90–1.01) and is dominated by 20–50x rows. Applying 0.859 to 2–5 leg rollover tickets may overstate the haircut; the sample is too small to re-estimate it.
- Leg universe: distinct legs that appeared on real Kalshi combo tickets (selected legs, not the full Kalshi board).

## Track 1 — Same-player caps and cross-ticket leg-reuse caps

| Real tickets, counterfactual | tickets | mean legs | win | indep implied | EV posted | EV after RFQ | EV excl. top payout | top payout share | wins |
|---|---|---|---|---|---|---|---|---|---|
| uncapped | 445 | 34.1 | 0.027 | 0.047 | -0.781 | -0.840 | -0.932 | 0.57 | 12 |
| max1_first | 445 | 31.0 | 0.034 | 0.051 | 0.675 | 0.036 | -0.789 | 0.80 | 15 |
| max1_highest_ask | 445 | 31.0 | 0.038 | 0.054 | -0.134 | -0.402 | -0.726 | 0.54 | 17 |
| max1_lowest_ask | 445 | 31.0 | 0.029 | 0.050 | -0.788 | -0.818 | -0.885 | 0.37 | 13 |

- `max1_first` shows +3.6% EV after RFQ, but one 368x payout (Nov 29) is 80% of its total payout; without it EV is −78.9%. t_date 0.04. Not an edge.
- Paired vs uncapped (EV after RFQ): max1_first +0.877 (t_date 1.06), max1_highest_ask +0.438 (t_date 1.26), max1_lowest_ask +0.022 (t_date 0.42). Win-rate deltas +0.7, +1.1, +0.2 pts, all t < 2.3.
- Walk-forward selection among the four player-cap modes (from the 9th slate on): chose max1_first 18 dates and max1_highest_ask 16 dates. OOS EV after RFQ -0.484 vs uncapped -0.941; OOS excluding top payout -0.851.
- On the 130 tickets that actually had a same-player repeat, max1_first EV after RFQ is +2.31 but −0.51 excluding the top payout; max1_highest_ask +0.81 but −0.29 excluding the top payout.
- Dec 26: all four player-cap modes identical (40 tickets, win 2.5%, EV after RFQ −0.872). Dec 1–26: uncapped −0.949, max1_first −0.855, max1_highest_ask −0.868.

| Cross-ticket reuse cap | tickets kept | win | EV after RFQ | slate Sharpe | slate CVaR10 |
|---|---|---|---|---|---|
| drop ticket, combo order / max 1 | 149 | 0.034 | -0.937 | -3.60 | -1.000 |
| drop ticket, combo order / max 2 | 242 | 0.029 | -0.929 | -2.69 | -1.000 |
| drop ticket, combo order / max 3 | 298 | 0.027 | -0.929 | -3.40 | -1.000 |
| drop ticket, combo order / max 5 | 370 | 0.030 | -0.918 | -3.97 | -1.000 |
| drop ticket, combo order / uncapped | 445 | 0.027 | -0.840 | -0.93 | -1.000 |
| drop ticket, highest mean ask first / max 1 | 152 | 0.059 | -0.843 | -1.76 | -1.000 |
| drop ticket, highest mean ask first / max 2 | 235 | 0.038 | -0.898 | -2.68 | -1.000 |
| drop ticket, highest mean ask first / max 3 | 293 | 0.034 | -0.914 | -3.35 | -1.000 |
| drop ticket, highest mean ask first / max 5 | 370 | 0.030 | -0.822 | -0.80 | -1.000 |
| drop ticket, highest mean ask first / uncapped | 445 | 0.027 | -0.840 | -0.93 | -1.000 |
| drop legs, combo order / max 1 | 370 | 0.159 | -0.429 | -0.19 | -1.000 |
| drop legs, combo order / max 2 | 426 | 0.092 | -0.745 | -1.80 | -1.000 |
| drop legs, combo order / max 3 | 434 | 0.065 | -0.788 | -1.65 | -1.000 |
| drop legs, combo order / max 5 | 444 | 0.041 | -0.808 | -0.96 | -1.000 |
| drop legs, combo order / uncapped | 445 | 0.027 | -0.840 | -0.93 | -1.000 |
| player cap then drop ticket / max 1 | 152 | 0.039 | 0.011 | -0.22 | -1.000 |
| player cap then drop ticket / max 2 | 246 | 0.037 | -0.327 | -0.40 | -1.000 |
| player cap then drop ticket / max 3 | 303 | 0.030 | -0.454 | -0.46 | -1.000 |
| player cap then drop ticket / max 5 | 377 | 0.042 | -0.334 | -0.28 | -1.000 |
| player cap then drop ticket / uncapped | 445 | 0.038 | -0.402 | -0.25 | -1.000 |

- Reuse concentration: 1226 distinct bust leg-slates produced 2301 bust occurrences (1.88 per bust). Legs reused on >= 3 tickets caused 47.4% of bust occurrences. Dec 26 (all asks, all sports): 58 distinct bust legs, 237 occurrences. Top reused bust legs: LAC Brandon Ingram AST-PROT yes Dec 26 (16 tickets, ask 0.90) and REB-PROT yes (13 tickets, ask 0.95).
- Dropping whole tickets that reuse a leg makes results worse or unchanged (−0.92 to −0.94 vs −0.84 uncapped). Removing reused legs (leg-drop, max 1) lifts win rate 2.7% → 15.9% and EV after RFQ −0.84 → −0.43, still far from zero. Walk-forward reuse-cap selection picked uncapped on all 34 OOS dates.

## Track 2 — RFQ-aware leg count × anti-correlation grid

1,620 cells: K in {2,3,4,5,6,8,10,12,16} × max_per_game {1,2,unlimited} × max_per_player {1,unlimited} × max_per_team {1,2,unlimited} × pools {all, hp80, hp90, pregame hp80, ex-NCAAB hp80} × policies {random, highest ask}. 300-draw within-band bootstrap of the RFQ curve.

| K | hp80 random uncapped: win / EV posted / EV after RFQ | break-even fill ratio | per-leg edge needed | hp80 random max1 game+player EV after RFQ | hp80 highest-ask uncapped EV after RFQ | hp80 highest-ask max1 game+player EV after RFQ |
|---|---|---|---|---|---|---|
| 2 | 0.759 / -0.032 / -0.168 | 1.033 | 0.0738 | -0.158 | -0.136 | -0.132 |
| 3 | 0.684 / -0.015 / -0.154 | 1.016 | 0.0467 | -0.146 | -0.124 | -0.128 |
| 4 | 0.607 / -0.017 / -0.155 | 1.017 | 0.0344 | -0.172 | -0.133 | -0.156 |
| 5 | 0.514 / -0.054 / -0.187 | 1.058 | 0.0272 | -0.190 | -0.155 | -0.171 |
| 6 | 0.447 / -0.072 / -0.202 | 1.077 | 0.0226 | -0.193 | -0.147 | -0.168 |
| 8 | 0.365 / -0.040 / -0.175 | 1.042 | 0.0169 | -0.201 | -0.176 | -0.168 |
| 10 | 0.271 / -0.085 / -0.213 | 1.093 | 0.0135 | -0.185 | -0.120 | -0.184 |
| 12 | 0.218 / -0.075 / -0.205 | 1.081 | 0.0112 | -0.133 | -0.260 | -0.097 |
| 16 | 0.113 / -0.255 / -0.360 | 1.342 | 0.0084 | -0.121 | -0.207 | -0.044 |

Positive-after-haircut cells (distinct ticket sets):

| cell | tickets | dates | win | indep | EV posted | EV after RFQ | excl. top payout | bootstrap 5–95% | t_date | t_game |
|---|---|---|---|---|---|---|---|---|---|---|
| K16 ex_ncaab_hp80 highest_ask g1 p1 t1 | 63 | 11 | 0.365 | 0.281 | 0.319 | 0.133 | 0.043 | 0.018 to 0.218 | 0.67 | 0.69 |
| K16 pregame_hp80 highest_ask g1 p1 t1 | 104 | 17 | 0.298 | 0.263 | 0.269 | 0.090 | -0.019 | -0.021 to 0.172 | 0.42 | 0.37 |
| K12 ex_ncaab_hp80 random g1 p99 t2 | 2640 | 22 | 0.283 | 0.226 | 0.261 | 0.084 | 0.081 | -0.027 to 0.165 | 0.68 | 1.49 |
| K12 ex_ncaab_hp80 highest_ask g1 p1 t1 | 146 | 22 | 0.466 | 0.408 | 0.234 | 0.061 | 0.023 | -0.047 to 0.140 | 0.47 | 0.48 |
| K12 ex_ncaab_hp80 random g1 p1 t1 | 2640 | 22 | 0.261 | 0.224 | 0.198 | 0.030 | 0.026 | -0.075 to 0.107 | 0.23 | 0.58 |
| K12 ex_ncaab_hp80 random g1 p99 t99 | 2640 | 22 | 0.272 | 0.226 | 0.196 | 0.028 | 0.025 | -0.077 to 0.105 | 0.24 | 0.59 |
| K12 ex_ncaab_hp80 random g1 p99 t1 | 2640 | 22 | 0.261 | 0.228 | 0.172 | 0.007 | 0.004 | -0.095 to 0.083 | 0.06 | 0.14 |

- Short tickets: at K=2 (hp80 random) the posted-price EV is about −3% and the RFQ haircut (0.859) takes it to about −17%. Break-even needs a fill ratio of ~1.03, i.e. no haircut at all, or roughly +7 pts of per-leg probability edge. For highest-ask K=2 the fill payout after haircut is below 1 even if both legs hit on many tickets, so no per-leg edge can break even.
- Caps help mainly at long K: max 1 per game moves K16 hp80 random from −36.0% to −12.1%, and K16 highest-ask from −20.7% to −4.4%. At K 2–8 caps change EV after RFQ by only a few points.
- Actual receipts: 574 tickets, stake $1528.96, pnl $-1290.64, ROI -84.4%.
- Actual tickets with caps g1|p1: 439 tickets, mean legs 10.2, win 0.255, EV after RFQ -0.229 (excl. top payout -0.289).

## Track 3 — Pregame-only gate and weak-slice exclusions (distinct legs, ask >= 0.80)

- In-game placed legs: n 601, bust 14.8%, hit − ask -4.22 pts, t_game -2.77, t_date -3.21, net ROI -5.55%. Not in-game: n 5983, gap -0.28 pts, net ROI -1.11%.

| scope | rule | kept n | bust | kept net ROI | kept ROI t_game / t_date | kept − all ROI | delta t_game / t_date | BH q | Bonf p |
|---|---|---|---|---|---|---|---|---|---|
| ALL | baseline_all | 6584 | 0.116 | -0.0151 | -2.82 / -3.30 | 0.0000 | NA / NA |  |  |
| ALL | pregame_gate | 5983 | 0.113 | -0.0111 | -1.96 / -2.44 | 0.0041 | 2.35 / 2.87 | 0.0256 | 1.000 |
| ALL | excl_ask_0.80_0.85 | 5315 | 0.095 | -0.0076 | -1.54 / -1.76 | 0.0075 | 2.51 / 2.33 | 0.0315 | 1.000 |
| ALL | excl_ask_lt_0.88 | 4172 | 0.082 | -0.0070 | -1.34 / -1.28 | 0.0082 | 2.02 / 2.29 | 0.0537 | 1.000 |
| ALL | excl_nba_prot_yes | 5915 | 0.113 | -0.0108 | -1.97 / -2.71 | 0.0043 | 2.20 / 2.01 | 0.0613 | 1.000 |
| ALL | excl_nba_pts_yes | 6243 | 0.113 | -0.0122 | -2.32 / -2.87 | 0.0030 | 2.10 / 2.45 | 0.0458 | 1.000 |
| ALL | pregame_gate+excl_ask_lt_0.85 | 4817 | 0.092 | -0.0040 | -0.77 / -0.94 | 0.0111 | 3.17 / 2.96 | 0.0077 | 1.000 |
| ALL | pregame_gate+excl_ask_lt_0.88 | 3784 | 0.079 | -0.0035 | -0.62 / -0.65 | 0.0116 | 2.65 / 2.78 | 0.0119 | 1.000 |
| ALL | pregame_gate+excl_nba_prot_yes | 5373 | 0.110 | -0.0069 | -1.20 / -1.60 | 0.0083 | 3.13 / 2.68 | 0.0149 | 1.000 |
| ALL | pregame_gate+excl_nba_pts_yes | 5684 | 0.110 | -0.0080 | -1.44 / -1.88 | 0.0072 | 3.19 / 3.28 | 0.0035 | 1.000 |
| ALL | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 4189 | 0.087 | 0.0015 | 0.28 / 0.41 | 0.0166 | 4.16 / 3.89 | 0.0007 | 0.462 |
| NBA | baseline_all | 4347 | 0.112 | -0.0125 | -1.93 / -2.17 | 0.0000 | NA / NA |  |  |
| NBA | pregame_gate | 3957 | 0.107 | -0.0078 | -1.13 / -1.43 | 0.0048 | 2.07 / 2.64 | 0.0488 | 1.000 |
| NBA | excl_ask_0.80_0.85 | 3561 | 0.093 | -0.0070 | -1.19 / -1.54 | 0.0055 | 1.52 / 1.41 | 0.1875 | 1.000 |
| NBA | excl_ask_lt_0.88 | 2823 | 0.081 | -0.0067 | -1.08 / -1.14 | 0.0058 | 1.17 / 1.48 | 0.2654 | 1.000 |
| NBA | excl_nba_prot_yes | 3678 | 0.106 | -0.0051 | -0.77 / -0.93 | 0.0074 | 2.54 / 2.28 | 0.0367 | 1.000 |
| NBA | excl_nba_pts_yes | 4006 | 0.107 | -0.0077 | -1.23 / -1.32 | 0.0049 | 2.32 / 2.47 | 0.0279 | 1.000 |
| NBA | pregame_gate+excl_ask_lt_0.85 | 3245 | 0.088 | -0.0026 | -0.41 / -0.58 | 0.0099 | 2.28 / 1.92 | 0.0755 | 1.000 |
| NBA | pregame_gate+excl_ask_lt_0.88 | 2579 | 0.076 | -0.0012 | -0.18 / -0.24 | 0.0113 | 2.10 / 2.27 | 0.0459 | 1.000 |
| NBA | pregame_gate+excl_nba_prot_yes | 3347 | 0.102 | -0.0004 | -0.06 / -0.08 | 0.0121 | 3.20 / 3.23 | 0.0046 | 1.000 |
| NBA | pregame_gate+excl_nba_pts_yes | 3658 | 0.102 | -0.0026 | -0.40 / -0.50 | 0.0099 | 3.14 / 3.57 | 0.0032 | 1.000 |
| NBA | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 2617 | 0.081 | 0.0066 | 1.02 / 1.72 | 0.0191 | 3.66 / 3.59 | 0.0019 | 1.000 |
| NFL | baseline_all | 592 | 0.150 | -0.0480 | -2.49 / -2.78 | 0.0000 | NA / NA |  |  |
| NFL | pregame_gate | 549 | 0.148 | -0.0448 | -2.28 / -2.75 | 0.0032 | 0.78 / 0.75 | 0.4810 | 1.000 |
| NFL | excl_ask_0.80_0.85 | 415 | 0.106 | -0.0251 | -1.31 / -1.13 | 0.0229 | 1.82 / 1.83 | 0.0994 | 1.000 |
| NFL | excl_ask_lt_0.88 | 319 | 0.082 | -0.0136 | -0.68 / -0.52 | 0.0344 | 2.17 / 2.03 | 0.0708 | 1.000 |
| NFL | excl_nba_prot_yes | 592 | 0.150 | -0.0480 | -2.49 / -2.78 | 0.0000 | NA / NA | NA | NA |
| NFL | excl_nba_pts_yes | 592 | 0.150 | -0.0480 | -2.49 / -2.78 | 0.0000 | NA / NA | NA | NA |
| NFL | pregame_gate+excl_ask_lt_0.85 | 380 | 0.100 | -0.0195 | -1.10 / -1.03 | 0.0285 | 2.35 / 2.49 | 0.0316 | 1.000 |
| NFL | pregame_gate+excl_ask_lt_0.88 | 295 | 0.078 | -0.0106 | -0.58 / -0.44 | 0.0374 | 2.59 / 2.26 | 0.0472 | 1.000 |
| NFL | pregame_gate+excl_nba_prot_yes | 549 | 0.148 | -0.0448 | -2.28 / -2.75 | 0.0032 | 0.78 / 0.75 | 0.4810 | 1.000 |
| NFL | pregame_gate+excl_nba_pts_yes | 549 | 0.148 | -0.0448 | -2.28 / -2.75 | 0.0032 | 0.78 / 0.75 | 0.4810 | 1.000 |
| NFL | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 380 | 0.100 | -0.0195 | -1.10 / -1.03 | 0.0285 | 2.35 / 2.49 | 0.0316 | 1.000 |
| NHL | baseline_all | 1074 | 0.107 | 0.0041 | 0.32 / 0.31 | 0.0000 | NA / NA |  |  |
| NHL | pregame_gate | 955 | 0.103 | 0.0122 | 0.90 / 0.88 | 0.0081 | 1.95 / 2.21 | 0.0630 | 1.000 |
| NHL | excl_ask_0.80_0.85 | 839 | 0.087 | 0.0089 | 0.70 / 0.86 | 0.0048 | 0.65 / 0.50 | 0.6386 | 1.000 |
| NHL | excl_ask_lt_0.88 | 621 | 0.077 | 0.0051 | 0.38 / 0.48 | 0.0010 | 0.11 / 0.09 | 0.9359 | 1.000 |
| NHL | excl_nba_prot_yes | 1074 | 0.107 | 0.0041 | 0.32 / 0.31 | 0.0000 | NA / NA | NA | NA |
| NHL | excl_nba_pts_yes | 1074 | 0.107 | 0.0041 | 0.32 / 0.31 | 0.0000 | NA / NA | NA | NA |
| NHL | pregame_gate+excl_ask_lt_0.85 | 740 | 0.085 | 0.0142 | 1.05 / 1.26 | 0.0101 | 1.12 / 0.96 | 0.3709 | 1.000 |
| NHL | pregame_gate+excl_ask_lt_0.88 | 538 | 0.080 | 0.0053 | 0.35 / 0.45 | 0.0012 | 0.10 / 0.10 | 0.9302 | 1.000 |
| NHL | pregame_gate+excl_nba_prot_yes | 955 | 0.103 | 0.0122 | 0.90 / 0.88 | 0.0081 | 1.95 / 2.21 | 0.0630 | 1.000 |
| NHL | pregame_gate+excl_nba_pts_yes | 955 | 0.103 | 0.0122 | 0.90 / 0.88 | 0.0081 | 1.95 / 2.21 | 0.0630 | 1.000 |
| NHL | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 740 | 0.085 | 0.0142 | 1.05 / 1.26 | 0.0101 | 1.12 / 0.96 | 0.3709 | 1.000 |
| NCAAB shadow | baseline_all | 521 | 0.131 | -0.0358 | -1.73 / -3.04 | 0.0000 | NA / NA |  |  |
| NCAAB shadow | pregame_gate | 473 | 0.137 | -0.0423 | -1.90 / -3.12 | -0.0065 | -1.65 / -1.62 | NA | NA |
| NCAAB shadow | excl_ask_0.80_0.85 | 454 | 0.110 | -0.0233 | -1.19 / -2.30 | 0.0126 | 1.41 / 2.15 | NA | NA |
| NCAAB shadow | excl_ask_lt_0.88 | 363 | 0.096 | -0.0189 | -0.97 / -1.81 | 0.0169 | 1.38 / 1.16 | NA | NA |
| NCAAB shadow | excl_nba_prot_yes | 521 | 0.131 | -0.0358 | -1.73 / -3.04 | 0.0000 | NA / NA | NA | NA |
| NCAAB shadow | excl_nba_pts_yes | 521 | 0.131 | -0.0358 | -1.73 / -3.04 | 0.0000 | NA / NA | NA | NA |
| NCAAB shadow | pregame_gate+excl_ask_lt_0.85 | 407 | 0.115 | -0.0287 | -1.36 / -2.15 | 0.0071 | 0.73 / 0.91 | NA | NA |
| NCAAB shadow | pregame_gate+excl_ask_lt_0.88 | 327 | 0.101 | -0.0231 | -1.10 / -1.49 | 0.0128 | 0.97 / 0.75 | NA | NA |
| NCAAB shadow | pregame_gate+excl_nba_prot_yes | 473 | 0.137 | -0.0423 | -1.90 / -3.12 | -0.0065 | -1.65 / -1.62 | NA | NA |
| NCAAB shadow | pregame_gate+excl_nba_pts_yes | 473 | 0.137 | -0.0423 | -1.90 / -3.12 | -0.0065 | -1.65 / -1.62 | NA | NA |
| NCAAB shadow | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 407 | 0.115 | -0.0287 | -1.36 / -2.15 | 0.0071 | 0.73 / 0.91 | NA | NA |
| ALL known timing | baseline_all | 3426 | 0.115 | -0.0187 | -2.47 / -3.19 | 0.0000 | NA / NA |  |  |
| ALL known timing | pregame_gate | 2790 | 0.108 | -0.0104 | -1.22 / -1.59 | 0.0083 | 2.25 / 2.45 |  |  |
| ALL known timing | excl_ask_0.80_0.85 | 2965 | 0.101 | -0.0146 | -2.02 / -2.40 | 0.0041 | 1.31 / 1.11 |  |  |
| ALL known timing | excl_ask_lt_0.88 | 2365 | 0.090 | -0.0143 | -1.90 / -1.89 | 0.0044 | 0.91 / 0.94 |  |  |
| ALL known timing | excl_nba_prot_yes | 2937 | 0.109 | -0.0127 | -1.68 / -2.33 | 0.0059 | 1.70 / 1.89 |  |  |
| ALL known timing | excl_nba_pts_yes | 3226 | 0.110 | -0.0140 | -1.92 / -2.47 | 0.0047 | 2.14 / 2.40 |  |  |
| ALL known timing | pregame_gate+excl_ask_lt_0.85 | 2435 | 0.096 | -0.0086 | -1.05 / -1.42 | 0.0101 | 2.08 / 2.43 |  |  |
| ALL known timing | pregame_gate+excl_ask_lt_0.88 | 1954 | 0.085 | -0.0085 | -0.96 / -1.09 | 0.0102 | 1.66 / 2.25 |  |  |
| ALL known timing | pregame_gate+excl_nba_prot_yes | 2384 | 0.102 | -0.0039 | -0.48 / -0.60 | 0.0148 | 3.02 / 2.96 |  |  |
| ALL known timing | pregame_gate+excl_nba_pts_yes | 2636 | 0.102 | -0.0047 | -0.58 / -0.73 | 0.0140 | 3.49 / 3.50 |  |  |
| ALL known timing | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | 2045 | 0.089 | -0.0010 | -0.12 / -0.18 | 0.0177 | 3.02 / 3.62 |  |  |

- Note: within the ask >= 0.80 universe, `excl_ask_lt_0.85` is the same rule as `excl_ask_0.80_0.85` (duplicates removed from the ledger).
- Best leg rule: pregame gate + exclude ask < 0.85 + exclude NBA PROT yes + exclude NBA PTS yes. ALL: kept ROI +0.15% (t 0.28 / 0.41), improvement +1.66 pts (t_game 4.16, t_date 3.89, BH q 0.0007, Bonferroni 0.46). NBA: kept ROI +0.66% (t 1.02 / 1.72), improvement +1.91 pts (t 3.66 / 3.59, Bonferroni 1.0). The improvement is real-looking but the kept legs are only about break-even, and it fails Bonferroni.
- NHL: pregame gate lifts kept ROI to +1.2% (t < 1). NCAAB shadow: pregame gate hurts (−0.65 pts).

Ticket level (real tickets, counterfactual leg removal):

| rule | tickets | mean legs | win | EV posted | EV after RFQ | excl. top payout | paired EV delta vs baseline | t_game / t_date |
|---|---|---|---|---|---|---|---|---|
| baseline_all_tickets | 445 | 34.1 | 0.027 | -0.781 | -0.840 | -0.932 |  |  /  |
| drop_tickets_with_any_in_game_leg | 393 | 33.0 | 0.028 | -0.759 | -0.826 | -0.929 | 0.000 | NA / NA |
| drop_in_game_legs | 416 | 33.4 | 0.026 | -0.773 | -0.835 | -0.933 | 0.000 | NA / NA |
| drop_legs_ask_0.80_0.85 | 436 | 29.7 | 0.034 | -0.815 | -0.841 | -0.880 | 0.002 | 0.04 / 0.15 |
| drop_legs_ask_lt_0.85 | 346 | 30.3 | 0.191 | -0.458 | -0.534 | -0.568 | 0.285 | 3.55 / 4.10 |
| drop_legs_ask_lt_0.88 | 327 | 25.1 | 0.309 | 0.065 | -0.139 | -0.311 | 0.669 | 3.01 / 2.95 |
| drop_nba_prot_yes | 442 | 29.4 | 0.061 | -0.515 | -0.612 | -0.703 | 0.228 | 1.86 / 1.09 |
| drop_nba_pts_yes | 443 | 32.4 | 0.043 | -0.587 | -0.673 | -0.763 | 0.167 | 1.16 / 1.13 |
| drop_in_game_legs+ask_lt_0.85 | 322 | 29.5 | 0.199 | -0.434 | -0.513 | -0.549 | 0.300 | 3.48 / 4.15 |
| drop_in_game_legs+ask_lt_0.88 | 300 | 24.7 | 0.327 | 0.222 | -0.009 | -0.196 | 0.790 | 3.04 / 3.21 |
| drop_in_game_legs+nba_prot_yes+nba_pts_yes | 411 | 28.1 | 0.080 | -0.397 | -0.481 | -0.578 | 0.352 | 1.99 / 1.38 |
| drop_in_game_legs+ask_lt_0.85+prot+pts | 305 | 24.9 | 0.249 | -0.375 | -0.463 | -0.498 | 0.356 | 3.34 / 3.42 |
| drop_in_game_legs+same_player_max1_highest_ask | 416 | 30.5 | 0.038 | -0.080 | -0.367 | -0.713 | 0.469 | 1.28 / 1.26 |

- Removing in-game legs changed 23 tickets but every one of them still lost on other legs, so ticket EV did not change (degenerate paired delta of exactly 0).
- Closest ticket-level result: drop in-game legs + drop legs with ask < 0.88 → EV after RFQ −0.9% (300 tickets, EV posted +22.2%), but −19.6% excluding the top payout; paired improvement t 3.04 / 3.21, Bonferroni fails. These counterfactuals shorten tickets, so part of the gain is simply fewer legs.

## Track 4 — $1 daily rollover vs multi-ticket allocation

Pregame legs only. Multi-leg tickets priced after the RFQ haircut; single leg pays 1/(ask + 0.07·ask·(1−ask)). Compound = start $1 and reinvest the full bankroll each slate; flat = $1 per slate, no compounding.

| strategy | slates | hit rate | EV per $1 after costs | EV per $1 posted | compound ending bankroll | flat $1/slate total pnl | t_date |
|---|---|---|---|---|---|---|---|
| lottery_10leg_hp80_random_1ticket | 37 | 0.278 | -0.193 | -0.061 | 2.281e-05 | -7.14 | -3.66 |
| lottery_10leg_hp80_random_5tickets | 37 | 0.287 | -0.172 | -0.037 | 4.623e-05 | -6.37 | -3.21 |
| lottery_12leg_hp80_random_1ticket | 36 | 0.226 | -0.174 | -0.038 | 1.465e-05 | -6.25 | -2.54 |
| lottery_12leg_hp80_random_5tickets | 36 | 0.228 | -0.169 | -0.033 | 2.036e-05 | -6.09 | -2.64 |
| lottery_16leg_hp80_random_1ticket | 36 | 0.140 | -0.178 | -0.043 | 2.216e-08 | -6.40 | -1.97 |
| lottery_16leg_hp80_random_5tickets | 36 | 0.137 | -0.211 | -0.081 | 7.002e-09 | -7.58 | -2.46 |
| lottery_6leg_hp80_random_1ticket | 39 | 0.463 | -0.172 | -0.037 | 0 | -6.71 | -4.17 |
| lottery_6leg_hp80_random_5tickets | 39 | 0.460 | -0.178 | -0.043 | 0 | -6.93 | -4.46 |
| lottery_8leg_hp80_random_1ticket | 37 | 0.369 | -0.162 | -0.025 | 0.0002526 | -5.98 | -3.77 |
| lottery_8leg_hp80_random_5tickets | 37 | 0.372 | -0.155 | -0.017 | 0.0004003 | -5.74 | -3.76 |
| lottery_actual_tickets_equal_split | 41 | 0.034 | -0.795 | -0.716 | 0 | -32.58 | -5.84 |
| rollover_1leg_highest_ask | 43 | 0.907 | -0.049 | -0.045 | 0 | -2.09 | -1.02 |
| rollover_2leg_highest_ask | 39 | 0.923 | -0.129 | 0.014 | 0 | -5.01 | -3.08 |
| rollover_2leg_highest_ask_min0.90 | 38 | 0.921 | -0.136 | 0.005 | 0 | -5.17 | -3.23 |
| rollover_2leg_random_hp80 | 39 | 0.796 | -0.128 | 0.015 | 0.004163 | -4.98 | -10.49 |
| rollover_3leg_highest_ask | 39 | 0.923 | -0.074 | 0.077 | 0 | -2.90 | -1.62 |
| rollover_3leg_highest_ask_min0.90 | 37 | 0.919 | -0.092 | 0.056 | 0 | -3.41 | -2.00 |
| rollover_3leg_random_hp80 | 39 | 0.703 | -0.132 | 0.010 | 0.002844 | -5.13 | -7.15 |
| rollover_4leg_highest_ask | 36 | 0.833 | -0.105 | 0.042 | 0 | -3.77 | -1.46 |
| rollover_4leg_highest_ask_min0.90 | 32 | 0.812 | -0.161 | -0.023 | 0 | -5.14 | -2.17 |
| rollover_4leg_random_hp80 | 36 | 0.603 | -0.150 | -0.011 | 0.00149 | -5.40 | -5.77 |
| rollover_5leg_highest_ask | 35 | 0.743 | -0.144 | -0.004 | 0 | -5.05 | -1.57 |
| rollover_5leg_highest_ask_min0.90 | 31 | 0.742 | -0.183 | -0.049 | 0 | -5.66 | -2.02 |
| rollover_5leg_random_hp80 | 35 | 0.524 | -0.164 | -0.027 | 0.0005324 | -5.73 | -4.73 |

- Every strategy loses money per dollar. The least-bad is the single-leg highest-ask bet: −4.9% after taker fee (43 slates, hit 90.7%, t_date −1.02). Best multi-leg rollover: 3-leg highest-ask, −7.4% after RFQ (+7.7% at posted prices). Lottery allocations (6–16 legs) run −15.5% to −21.1%. The actual tickets, split equally per slate, run −79.5%.
- Compounding drives every rollover to ~0 because at least one slate loses the whole bankroll (single-leg highest ask lost on 4 of 43 slates). Random-ticket strategies show tiny nonzero compounded values only because their daily return is an average over random tickets.

## Nearest misses (positive direction, t >= 3 on both clusters, not promoted)

| hypothesis | effect | level | t_game | t_date | BH q | Bonf p | why not promoted |
|---|---|---|---|---|---|---|---|
| ALL | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | kept minus all net ROI | 0.0166 | 0.0015 | 4.16 | 3.89 | 0.0007 | 0.462 | Bonferroni, improvement vs losing baseline |
| real tickets | drop_legs_ask_lt_0.85 minus baseline | EV after RFQ | 0.2848 | -0.5339 | 3.55 | 4.10 | 0.0010 | 0.702 | Bonferroni, level not positive, improvement vs losing baseline |
| real tickets | drop_in_game_legs+ask_lt_0.85 minus baseline | EV after RFQ | 0.2997 | -0.5133 | 3.48 | 4.15 | 0.0013 | 0.887 | Bonferroni, level not positive, improvement vs losing baseline |
| NBA | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | kept minus all net ROI | 0.0191 | 0.0066 | 3.66 | 3.59 | 0.0019 | 1.000 | Bonferroni, improvement vs losing baseline |
| real tickets | drop_in_game_legs+ask_lt_0.85+prot+pts minus baseline | EV after RFQ | 0.3562 | -0.4631 | 3.34 | 3.42 | 0.0027 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| NBA | pregame_gate+excl_nba_pts_yes | kept minus all net ROI | 0.0099 | -0.0026 | 3.14 | 3.57 | 0.0032 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| ALL | pregame_gate+excl_nba_pts_yes | kept minus all net ROI | 0.0072 | -0.0080 | 3.19 | 3.28 | 0.0035 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| NBA | pregame_gate+excl_nba_prot_yes | kept minus all net ROI | 0.0121 | -0.0004 | 3.20 | 3.23 | 0.0046 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| ALL_known_timing | pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes | kept minus all net ROI | 0.0177 | -0.0010 | 3.02 | 3.62 | 0.0046 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| real tickets | drop_in_game_legs+ask_lt_0.88 minus baseline | EV after RFQ | 0.7898 | -0.0095 | 3.04 | 3.21 | 0.0046 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |
| ALL_known_timing | pregame_gate+excl_nba_pts_yes | kept minus all net ROI | 0.0140 | -0.0047 | 3.49 | 3.50 | 0.0056 | 1.000 | Bonferroni, level not positive, improvement vs losing baseline |

## Recommendation for AFL-7

1. **Short-ticket RFQ fill curve.** The <50x band ratio (0.859) is estimated mostly from 20–50x tickets; only ~6 RFQ rows are at <= 10x. Before rejecting 2–5 leg rollover structures, estimate the fill ratio for low multipliers from safe RFQ/receipt exports (and fee treatment of combo fills), with bootstrap bands. At posted prices the 3-leg highest-ask rollover is +7.7%, so the conclusion for short tickets depends on the true short-ticket haircut.
2. **Pre-register and stress the two near-breakeven structures** without re-sweeping: (a) K12/K16 highest-ask, max 1 per game, pregame, and (b) real tickets with in-game legs and ask < 0.88 removed. Test date stability (first vs second half), leave-one-date-out, payout concentration, and dependence on the haircut band. Both are currently |t| < 1 or fragile to the top payout.
3. **Leg-level exclusion combo as a paper watch only**: pregame + ask >= 0.85 + no NBA PROT yes + no NBA PTS yes improves ROI by ~1.7–1.9 pts with t ~3.6–4.2 but leaves kept legs at about break-even and fails Bonferroni. Carry it forward as a logged candidate, no live change.

## Files

- `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/summary.md`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/summary.json`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/candidates.json`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/multiple_testing_ledger.csv`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/multiple_testing_ledger.jsonl`
- Shards: `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/shards/000`..`035/result.json`; batch: `/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps/batch_main/`
- Scripts: `jobs/afl6_worker.py`, `jobs/afl6_aggregate.py`, `jobs/afl6_write_summary.py`, manifest `jobs/afl6_manifest.json`, inputs `jobs/afl6_inputs/`
