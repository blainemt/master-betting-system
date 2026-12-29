# FBQ-812: EE all-sport boosters T3 — NHL live P2/P3 cushion boosters on alt-totals and alt-spreads by score state and shot pace, with penalty/power-play risk veto

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder or database touched, all new files inside `research/freebuff_runs/`, no existing report overwritten. Generated: 2026-12-27T11:38:59Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- **Live price coverage is far below the 15-date gate and the live band is short.** Dec-2026 NHL live Kalshi ladder batches cover only 5 ET slate dates (2026-12-09..13), 27 games with cushion legs, and 176 cushion legs in the 85-98c band (90 one-per-state-market). Outcome-only states exist on 90 games / 15 ET dates, but those have no live price. Per the plan and pass/fail gate this forces **INCONCLUSIVE** for EDGE.
- **Empty-net goals are the main blowup for late unders and cushions.** FBQ-592 (live P3 one-goal empty-net timing) and FBQ-752 (NHL fatigue / linemate / empty-net dependence) both found NO EDGE; late NO totals and lead spreads lose exactly when the trailing team pulls the goalie and scores. In historical PBP, penalty/PP-risk states have higher loss rates (TOTAL veto-pen loss 0.486 vs 0.440 all; late P2/P3 0.354 vs 0.328), while pulled-goalie states are not uniformly protective (they help leading spreads but hurt late totals; live capture cannot observe them). This is a risk descriptor, not a deployable fix claim.
- **The live cushion band is statistically indistinguishable from zero after fees, and the frozen state model is far worse than live mid on Brier.** Pooled F3 live cushion legs: n=176, hit=0.9432 vs mean ask=0.9321 (hit-ask=0.0111), exact ceil fee mean=0.0100, fee-adjusted taker ROI=0.0011 per $1 cost, P/L=$0.19 on $165.81 staked; pooled ROI CI crosses zero. The frozen prior-season state-only model cannot match the live mid Brier on the 85-98c band (band selection is price information absent from the state model).
- **F1/F2 B1_market_close comparison is a pregame anchor, not a live market.** The real-vig book alternate ladders used for F1/F2 are pregame closing quotes, so a late-game state model beats them on Brier by construction; it does not prove an edge over a live market price. Live-price ROI is an F3-only check.

## 1. Data, fixed split and guardrails

- **Multi-season PBP cache (`research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`):** states=21,975, games=4,395, dates=592, seasons=`{'2023-24': 6560, '2024-25': 6560, '2025-26': 6560, '2026-27': 2295}`; checkpoints `['endP1', 'midP2', 'endP2', 'midP3']` (+ extra `endP3`); Nov 28-29 excluded.
- **Real-vig book alternate ladders (`data/odds_api_historical/event_odds/sport=nhl/kind=close_alts`, read-only):** aggregated total lines=30,166, spread lines=23,704 (two-sided per-book de-vig, vig<=0.07, nbooks>=2, ask-p_market<=0.06; 2024-25..2026-27 only, no 2023-24 alt ladders).
- **Historical cushion legs:** total=80,651 (`{'TOTAL': 64905, 'SPREAD': 15746}`), by year `{'2024': 24899, '2025': 24239, '2026': 20986, '2023': 10527}`, with valid real-vig B1_market_close=41,840 by year `{'2023': 0, '2024': 8810, '2025': 18077, '2026': 14953}`. Legs = TOTAL NO at line cur_total+{1.5,2.5,3.5}; SPREAD leading team -k for k=2..min(margin,5) (cushion=margin-k).
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 -> test 2026-27 YTD (PBP through 2026-12-03); zero gid overlap in all folds. Dec-2026 live real-ask panel is a zero-refit F3-only forward check.
- **Live capture (`research/live_game/capture/2026-12-*.jsonl`, read-only):** NHL snapshots=14,394, games=90, finals=90, ET dates=15; checkpoint states=411. PBP cache ends 2026-12-03, so Dec-2026 live states have only score/clock/last-play fields (no full shot/penalty PBP).
- **Live Kalshi ladder batches (`joined_ladder/batches_2026-12-09..13.jsonl`):** quote-aligned states=163, cushion legs=176 on 27 games / 5 ET dates `['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13']` (quote age<=180s, spread<=0.05, side ask in [0.85,0.98]), placebo band legs=138. **Live price dates=5 < 15 -> coverage gate FALSE.**
- **Global F3 quote/results audit (context only):** quote_time_log rows=3125146, tickers=69693, game_date_pt dates=26 (2026-12-03..2026-12-28); results.jsonl rows=31540, settled yes/no=31153.
- **Guardrails:** zero translated_main_fair rows used; real-vig B1_market_close for F1/F2; live Kalshi bid/ask for F3; exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 on Kalshi and <=0.06 on book consensus; ET slate dates from UTC timestamps; paid feeds not used; no SQLite opened; no maker-ROI claim (maker_fill_simulator standardization run on `fbq404_work/shadow_sim.parquet`, `maker_claim=False`).

## 2. Live Dec-2026 outcome-only lock-in rates (all captured games, no price)

One snapshot per (game, checkpoint) closest to the checkpoint clock; synthetic cushion outcomes from capture finals. Pace proxy = n_plays per elapsed minute (slow <= median; capture has no full shot PBP); penalty proxy = last PBP play is `Penalty` with age<=180s (capture has no penalty/situation counter; pull-goalie not observable; penalty proxy triggers 0 times at checkpoint snapshots, so live penalty/pull veto is not evaluable; historical PBP veto tables in section 4 use full situationCode/penalty data).

| Mkt | Chk | Cushion | n | Games | Dates | Hit | Loss rate | Severe blowup | Hit slow pace | Hit fast pace | Hit clean pen | Hit pen proxy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TOTAL | endP1 | 1.5 | 82 | 82 | 12 | 0.0732 | 0.9268 | 0.7927 | 0.0980 | 0.0323 | 0.0732 | NA |
| TOTAL | endP1 | 2.5 | 82 | 82 | 12 | 0.2073 | 0.7927 | 0.6220 | 0.2353 | 0.1613 | 0.2073 | NA |
| TOTAL | endP1 | 3.5 | 82 | 82 | 12 | 0.3780 | 0.6220 | 0.4634 | 0.3922 | 0.3548 | 0.3780 | NA |
| TOTAL | midP2 | 1.5 | 82 | 82 | 13 | 0.0976 | 0.9024 | 0.6829 | 0.1220 | 0.0732 | 0.0976 | NA |
| TOTAL | midP2 | 2.5 | 82 | 82 | 13 | 0.3171 | 0.6829 | 0.3537 | 0.3171 | 0.3171 | 0.3171 | NA |
| TOTAL | midP2 | 3.5 | 82 | 82 | 13 | 0.6463 | 0.3537 | 0.1707 | 0.5610 | 0.7317 | 0.6463 | NA |
| TOTAL | endP2 | 1.5 | 81 | 81 | 11 | 0.2963 | 0.7037 | 0.3457 | 0.2778 | 0.3111 | 0.2963 | NA |
| TOTAL | endP2 | 2.5 | 81 | 81 | 11 | 0.6543 | 0.3457 | 0.1605 | 0.5833 | 0.7111 | 0.6543 | NA |
| TOTAL | endP2 | 3.5 | 81 | 81 | 11 | 0.8395 | 0.1605 | 0.0617 | 0.8333 | 0.8444 | 0.8395 | NA |
| TOTAL | midP3 | 1.5 | 81 | 81 | 12 | 0.5556 | 0.4444 | 0.1481 | 0.5500 | 0.5610 | 0.5556 | NA |
| TOTAL | midP3 | 2.5 | 81 | 81 | 12 | 0.8519 | 0.1481 | 0.0494 | 0.8250 | 0.8780 | 0.8519 | NA |
| TOTAL | midP3 | 3.5 | 81 | 81 | 12 | 0.9506 | 0.0494 | 0.0123 | 0.9750 | 0.9268 | 0.9506 | NA |
| TOTAL | endP3 | 1.5 | 85 | 85 | 15 | 0.9882 | 0.0118 | 0.0000 | 1.0000 | 0.9767 | 0.9882 | NA |
| TOTAL | endP3 | 2.5 | 85 | 85 | 15 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| TOTAL | endP3 | 3.5 | 85 | 85 | 15 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| SPREAD | endP1 | cush=0 | 18 | 18 | 9 | 0.7222 | 0.2778 | 0.1667 | 0.6667 | 0.7778 | 0.7222 | NA |
| SPREAD | endP1 | cush>=1 | 7 | 6 | 5 | 0.8571 | 0.1429 | 0.0000 | 1.0000 | 0.6667 | 0.8571 | NA |
| SPREAD | midP2 | cush=0 | 28 | 28 | 13 | 0.7143 | 0.2857 | 0.0357 | 0.6364 | 0.7647 | 0.7143 | NA |
| SPREAD | midP2 | cush>=1 | 12 | 9 | 7 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| SPREAD | endP2 | cush=0 | 34 | 34 | 10 | 0.6765 | 0.3235 | 0.0588 | 0.5833 | 0.7273 | 0.6765 | NA |
| SPREAD | endP2 | cush>=1 | 22 | 16 | 9 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| SPREAD | midP3 | cush=0 | 39 | 39 | 12 | 0.8205 | 0.1795 | 0.0256 | 0.7368 | 0.9000 | 0.8205 | NA |
| SPREAD | midP3 | cush>=1 | 33 | 21 | 11 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| SPREAD | endP3 | cush=0 | 48 | 48 | 15 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |
| SPREAD | endP3 | cush>=1 | 62 | 38 | 13 | 1.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 | NA |

## 3. Historical OOS F1/F2/F3-ytd: cushion state model vs real-vig B1_market_close

Model (`state_full`) = checkpoint dummies, rem_n, lead_home, cushion, cur_total/margin_abs + last-5-min attempts/points/penalties, PP-against-lead/any-PP, any-pulled-goalie, prior trailing-pull trait, prior early-pull trait, prior leading-team EN goal rate, prior-10 PDO, prior back-to-back. `B1_market_close` = two-sided de-vig consensus median across books for the exact contract at pregame close (real ask = min raw implied across books). Positive dBrier = model beats B1 (state info vs pregame anchor).

| Fold | Mkt | Chk | n | Games | Dates | Hit | Mean B1 ask | Brier B1 | Brier model | dBrier (CI gid) |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | TOTAL | endP1 | 1,302 | 548 | 81 | 0.2020 | 0.3189 | 0.1937 | 0.1490 | 0.0446 [+0.0326, +0.0565] |
| F1 | TOTAL | midP2 | 1,450 | 548 | 81 | 0.3483 | 0.4332 | 0.2491 | 0.1924 | 0.0568 [+0.0428, +0.0716] |
| F1 | TOTAL | endP2 | 1,505 | 546 | 81 | 0.5535 | 0.5289 | 0.2683 | 0.1967 | 0.0716 [+0.0555, +0.0874] |
| F1 | TOTAL | midP3 | 1,434 | 528 | 80 | 0.7664 | 0.5928 | 0.2414 | 0.1502 | 0.0912 [+0.0722, +0.1093] |
| F1 | SPREAD | endP1 | 153 | 116 | 55 | 0.7843 | 0.3170 | 0.4039 | 0.1788 | 0.2251 [+0.1493, +0.2869] |
| F1 | SPREAD | midP2 | 274 | 177 | 68 | 0.7883 | 0.3017 | 0.4184 | 0.1620 | 0.2564 [+0.1971, +0.3078] |
| F1 | SPREAD | endP2 | 376 | 238 | 72 | 0.7846 | 0.2947 | 0.4195 | 0.1592 | 0.2603 [+0.2124, +0.3107] |
| F1 | SPREAD | midP3 | 444 | 263 | 74 | 0.8581 | 0.2872 | 0.4601 | 0.1197 | 0.3404 [+0.2909, +0.3859] |
| F2 | TOTAL | endP1 | 2,856 | 1,270 | 174 | 0.2143 | 0.3249 | 0.1935 | 0.1505 | 0.0430 [+0.0348, +0.0516] |
| F2 | TOTAL | midP2 | 3,151 | 1,270 | 174 | 0.3612 | 0.4372 | 0.2501 | 0.1985 | 0.0516 [+0.0415, +0.0620] |
| F2 | TOTAL | endP2 | 3,229 | 1,257 | 174 | 0.5683 | 0.5393 | 0.2661 | 0.2033 | 0.0629 [+0.0521, +0.0731] |
| F2 | TOTAL | midP3 | 3,090 | 1,216 | 173 | 0.7929 | 0.6206 | 0.2327 | 0.1386 | 0.0942 [+0.0831, +0.1051] |
| F2 | SPREAD | endP1 | 264 | 207 | 117 | 0.6553 | 0.2623 | 0.3821 | 0.2271 | 0.1550 [+0.0842, +0.2215] |
| F2 | SPREAD | midP2 | 413 | 297 | 136 | 0.7215 | 0.2607 | 0.4200 | 0.1933 | 0.2267 [+0.1717, +0.2805] |
| F2 | SPREAD | endP2 | 575 | 400 | 150 | 0.8174 | 0.2552 | 0.4754 | 0.1374 | 0.3380 [+0.2969, +0.3736] |
| F2 | SPREAD | midP3 | 703 | 455 | 157 | 0.8890 | 0.2470 | 0.5244 | 0.0906 | 0.4338 [+0.4025, +0.4637] |
| F3 | TOTAL | endP1 | 2,406 | 1,121 | 148 | 0.1746 | 0.3007 | 0.1671 | 0.1358 | 0.0313 [+0.0231, +0.0399] |
| F3 | TOTAL | midP2 | 2,598 | 1,119 | 148 | 0.3264 | 0.4307 | 0.2354 | 0.1886 | 0.0468 [+0.0364, +0.0568] |
| F3 | TOTAL | endP2 | 2,642 | 1,108 | 148 | 0.5549 | 0.5526 | 0.2553 | 0.2043 | 0.0510 [+0.0391, +0.0629] |
| F3 | TOTAL | midP3 | 2,482 | 1,067 | 148 | 0.7784 | 0.6325 | 0.2227 | 0.1439 | 0.0788 [+0.0669, +0.0910] |
| F3 | SPREAD | endP1 | 207 | 169 | 91 | 0.6667 | 0.2622 | 0.3840 | 0.2161 | 0.1679 [+0.1009, +0.2317] |
| F3 | SPREAD | midP2 | 401 | 289 | 121 | 0.6733 | 0.2504 | 0.3945 | 0.2196 | 0.1749 [+0.1163, +0.2328] |
| F3 | SPREAD | endP2 | 537 | 350 | 128 | 0.7858 | 0.2422 | 0.4657 | 0.1600 | 0.3057 [+0.2559, +0.3489] |
| F3 | SPREAD | midP3 | 609 | 395 | 134 | 0.8621 | 0.2446 | 0.5068 | 0.1137 | 0.3931 [+0.3552, +0.4312] |

Log-loss deltas and clustered date CIs are in the metrics JSON (`hist.folds.*.markets.*.cells`).

## 4. Historical outcome-only lock-in rates and veto effect (PBP, no price)

| Mkt | Chk | Cushion | n | Games | Dates | Hit | Loss rate | Veto-pen share | Veto-pull share |
|---|---|---|---|---|---|---|---|---|---|
| TOTAL | endP1 | 1.5 | 4,327 | 4,327 | 585 | 0.0451 | 0.9549 | 0.2549 | 0.0122 |
| TOTAL | endP1 | 2.5 | 4,327 | 4,327 | 585 | 0.1468 | 0.8532 | 0.2549 | 0.0122 |
| TOTAL | endP1 | 3.5 | 4,327 | 4,327 | 585 | 0.3349 | 0.6651 | 0.2549 | 0.0122 |
| TOTAL | midP2 | 1.5 | 4,327 | 4,327 | 585 | 0.1160 | 0.8840 | 0.2417 | 0.0060 |
| TOTAL | midP2 | 2.5 | 4,327 | 4,327 | 585 | 0.3122 | 0.6878 | 0.2417 | 0.0060 |
| TOTAL | midP2 | 3.5 | 4,327 | 4,327 | 585 | 0.5623 | 0.4377 | 0.2417 | 0.0060 |
| TOTAL | endP2 | 1.5 | 4,327 | 4,327 | 585 | 0.2836 | 0.7164 | 0.2688 | 0.0120 |
| TOTAL | endP2 | 2.5 | 4,327 | 4,327 | 585 | 0.5787 | 0.4213 | 0.2688 | 0.0120 |
| TOTAL | endP2 | 3.5 | 4,327 | 4,327 | 585 | 0.8052 | 0.1948 | 0.2688 | 0.0120 |
| TOTAL | midP3 | 1.5 | 4,327 | 4,327 | 585 | 0.5611 | 0.4389 | 0.2068 | 0.0049 |
| TOTAL | midP3 | 2.5 | 4,327 | 4,327 | 585 | 0.8445 | 0.1555 | 0.2068 | 0.0049 |
| TOTAL | midP3 | 3.5 | 4,327 | 4,327 | 585 | 0.9616 | 0.0384 | 0.2068 | 0.0049 |
| SPREAD | endP1 | cush=0 | 1,015 | 1,015 | 439 | 0.6700 | 0.3300 | 0.2177 | 0.0108 |
| SPREAD | endP1 | cush>=1 | 333 | 262 | 212 | 0.8529 | 0.1471 | 0.2162 | 0.0090 |
| SPREAD | midP2 | cush=0 | 1,454 | 1,454 | 513 | 0.6761 | 0.3239 | 0.1981 | 0.0069 |
| SPREAD | midP2 | cush>=1 | 819 | 588 | 353 | 0.8828 | 0.1172 | 0.2039 | 0.0037 |
| SPREAD | endP2 | cush=0 | 1,837 | 1,837 | 538 | 0.7256 | 0.2744 | 0.2270 | 0.0103 |
| SPREAD | endP2 | cush>=1 | 1,291 | 815 | 418 | 0.9256 | 0.0744 | 0.2572 | 0.0093 |
| SPREAD | midP3 | cush=0 | 1,946 | 1,946 | 541 | 0.7950 | 0.2050 | 0.1953 | 0.0036 |
| SPREAD | midP3 | cush>=1 | 1,715 | 1,032 | 463 | 0.9650 | 0.0350 | 0.2052 | 0.0041 |

| Mkt | Scope | All | Veto any | Clean any | Veto pen/PP | Clean pen/PP | Veto pulled |
|---|---|---|---|---|---|---|---|
| TOTAL | ALL_CHK | n=64905 loss=0.4299 | n=17970 loss=0.4035 | n=46935 loss=0.4400 | n=14454 loss=0.4856 | n=50451 loss=0.4139 | n=3828 loss=0.0739 |
| TOTAL | LATE_endP2_midP3 | n=25962 loss=0.3276 | n=6357 loss=0.3547 | n=19605 loss=0.3187 | n=6174 loss=0.3541 | n=19788 loss=0.3193 | n=219 loss=0.3973 |
| SPREAD | ALL_CHK | n=15746 loss=0.1277 | n=3497 loss=0.1238 | n=12249 loss=0.1287 | n=3049 loss=0.1394 | n=12697 loss=0.1248 | n=483 loss=0.0166 |
| SPREAD | LATE_endP2_midP3 | n=6789 loss=0.1560 | n=1523 loss=0.1418 | n=5266 loss=0.1601 | n=1481 loss=0.1418 | n=5308 loss=0.1599 | n=45 loss=0.1333 |

## 5. F3 live Kalshi booster accounting (real ask, fee-adjusted)

All cushion legs in the 85-98c side-ask band, spread<=0.05, quote age<=180s. ROI = (sum(y - ask - fee))/sum(ask + fee) (fee = exact ceil taker fee); stake = $1-contract cost basis; blowup rate = share of losses (1 - hit); primary = one leg per state-market (lowest ask cushion rung). Placebo = price-matched (same market, checkpoint, 85-98c band) non-cushion rungs.

| Mkt | Chk | n | Games | Dates | Hit | Mean ask | Hit-ask | Fee | ROI/$1 | P/L | stake | Blowup | Prim n | Prim ROI | Plac hit | Plac ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TOTAL | endP1 | 44 | 22 | 5 | 0.9091 | 0.9136 | -0.0045 | 0.0100 | -0.0157 | $-0.64/$40.64 | 0.0909 | 22 | 0.0199 | 0.8947 | -0.0628 |
| SPREAD | endP1 | 3 | 2 | 2 | 1.0000 | 0.9000 | 0.1000 | 0.0100 | 0.0989 | $0.27/$2.73 | 0.0000 | 2 | 0.1236 | 0.8000 | -0.1555 |
| TOTAL | midP2 | 30 | 12 | 4 | 0.8667 | 0.9337 | -0.0670 | 0.0100 | -0.0816 | $-2.31/$28.31 | 0.1333 | 12 | -0.0783 | 0.9375 | -0.0007 |
| SPREAD | midP2 | 2 | 1 | 1 | 1.0000 | 0.9200 | 0.0800 | 0.0100 | 0.0753 | $0.14/$1.86 | 0.0000 | 1 | 0.1111 | 0.8462 | -0.1020 |
| TOTAL | endP2 | 46 | 20 | 5 | 0.9565 | 0.9389 | 0.0176 | 0.0100 | 0.0080 | $0.35/$43.65 | 0.0435 | 20 | -0.0115 | 1.0000 | 0.0543 |
| SPREAD | endP2 | 4 | 4 | 3 | 1.0000 | 0.9125 | 0.0875 | 0.0100 | 0.0840 | $0.31/$3.69 | 0.0000 | 4 | 0.0840 | 0.8500 | -0.0977 |
| TOTAL | midP3 | 32 | 17 | 4 | 1.0000 | 0.9431 | 0.0569 | 0.0100 | 0.0492 | $1.50/$30.50 | 0.0000 | 17 | 0.0719 | 0.6000 | -0.3392 |
| SPREAD | midP3 | 5 | 4 | 3 | 1.0000 | 0.9620 | 0.0380 | 0.0100 | 0.0288 | $0.14/$4.86 | 0.0000 | 4 | 0.0336 | 1.0000 | 0.0612 |
| TOTAL | endP3 | 7 | 5 | 2 | 1.0000 | 0.9643 | 0.0357 | 0.0100 | 0.0264 | $0.18/$6.82 | 0.0000 | 5 | 0.0288 | NA | NA |
| SPREAD | endP3 | 3 | 3 | 2 | 1.0000 | 0.9067 | 0.0933 | 0.0100 | 0.0909 | $0.25/$2.75 | 0.0000 | 3 | 0.0909 | 1.0000 | 0.0460 |
| TOTAL | ALL | 159 | 27 | 5 | 0.9371 | 0.9329 | 0.0042 | 0.0100 | -0.0061 | $-0.92/$149.92 | 0.0629 | 76 | 0.0088 | NA | NA |
| SPREAD | ALL | 17 | 9 | 4 | 1.0000 | 0.9247 | 0.0753 | 0.0100 | 0.0699 | $1.11/$15.89 | 0.0000 | 14 | 0.0778 | NA | NA |

**Live model vs Kalshi mid (frozen prior-season state-lite model, Brier/log-loss):**

| Scope | n | Games | Dates | Hit | Mean mid | Mean ask | Mean p_model | Brier mid | Brier model | dBrier (CI gid) |
|---|---|---|---|---|---|---|---|---|---|---|
| TOTAL | 159 | 27 | 5 | 0.9371 | 0.9271 | 0.9329 | 0.6791 | 0.0590 | 0.2023 | -0.1433 [-0.1886, -0.0891] |
| SPREAD | 17 | skip:n<20 |
| POOLED | 176 | 27 | 5 | 0.9432 | 0.9264 | 0.9321 | 0.6888 | 0.0540 | 0.1914 | -0.1374 [-0.1772, -0.0883] |

Note: the frozen state-only model is trained on all cushion sizes at each checkpoint and does not see the live 85-98c price selection; its Brier is much worse than live mid, so there is no probability edge over Kalshi mid on the live band.

## 6. Feature discovery (strict walk-forward OOS, BH/Holm)

New candidate variables invented from local PBP/box/derived tables, tested as an offset-logistic add on `state_full` per fold and market (dBrier > 0 = added variable improves OOS Brier):
- `pace_ratio5`: last-5-min shot-attempt pace / game-average pace (shot pace acceleration)
- `sog5_per_cushion`: last-5-min SOG per goal of cushion (pressure relative to cushion)
- `pp_against_lead_x_late`: PP against leader x late-game indicator (penalty risk against leader)
- `pulled_x_pulltrait`: empty-net state x trailing-team prior pull tendency (coach/EN microstructure)
- `lead_b2b_x_late`: leading team back-to-back x late-game indicator (schedule/fatigue)
- `lead_pdo_dev_x_late`: leading team prior-10-game PDO deviation x late (hidden luck)

| Fold | Mkt | Variable | n | dBrier | CI gid | dLogLoss | Coef |
|---|---|---|---|---|---|---|---|
| F1 | TOTAL | pace_ratio5 | 19,890 | 0.0000 | [-0.0000, +0.0000] | 0.0000 | -0.0072 |
| F1 | TOTAL | sog5_per_cushion | 19,890 | 0.0000 | [-0.0000, +0.0001] | 0.0000 | -0.0204 |
| F1 | TOTAL | pp_against_lead_x_late | 19,890 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | -0.0130 |
| F1 | TOTAL | pulled_x_pulltrait | 19,890 | -0.0000 | [-0.0000, -0.0000] | -0.0000 | -0.0023 |
| F1 | TOTAL | lead_b2b_x_late | 19,890 | -0.0000 | [-0.0000, -0.0000] | -0.0000 | -0.0004 |
| F1 | TOTAL | lead_pdo_dev_x_late | 19,890 | 0.0000 | [-0.0000, +0.0001] | 0.0001 | 0.0187 |
| F1 | SPREAD | pace_ratio5 | 5,009 | -0.0001 | [-0.0003, +0.0001] | -0.0002 | 0.0552 |
| F1 | SPREAD | sog5_per_cushion | 5,009 | 0.0000 | [-0.0000, +0.0001] | 0.0001 | -0.0136 |
| F1 | SPREAD | pp_against_lead_x_late | 5,009 | 0.0000 | [-0.0000, +0.0000] | 0.0000 | 0.0137 |
| F1 | SPREAD | pulled_x_pulltrait | 5,009 | -0.0000 | [-0.0001, +0.0000] | -0.0002 | 0.1281 |
| F1 | SPREAD | lead_b2b_x_late | 5,009 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | 0.0164 |
| F1 | SPREAD | lead_pdo_dev_x_late | 5,009 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | -0.0159 |
| F2 | TOTAL | pace_ratio5 | 19,755 | 0.0000 | [-0.0000, +0.0000] | 0.0000 | -0.0025 |
| F2 | TOTAL | sog5_per_cushion | 19,755 | 0.0000 | [-0.0000, +0.0001] | 0.0001 | -0.0116 |
| F2 | TOTAL | pp_against_lead_x_late | 19,755 | 0.0000 | [-0.0000, +0.0001] | 0.0001 | -0.0118 |
| F2 | TOTAL | pulled_x_pulltrait | 19,755 | -0.0000 | [-0.0000, +0.0000] | -0.0000 | 0.0170 |
| F2 | TOTAL | lead_b2b_x_late | 19,755 | -0.0000 | [-0.0000, +0.0000] | -0.0000 | -0.0020 |
| F2 | TOTAL | lead_pdo_dev_x_late | 19,755 | 0.0000 | [-0.0000, +0.0000] | 0.0000 | 0.0082 |
| F2 | SPREAD | pace_ratio5 | 4,484 | -0.0000 | [-0.0001, -0.0000] | -0.0001 | -0.0030 |
| F2 | SPREAD | sog5_per_cushion | 4,484 | -0.0001 | [-0.0001, -0.0000] | -0.0002 | -0.0184 |
| F2 | SPREAD | pp_against_lead_x_late | 4,484 | -0.0000 | [-0.0001, -0.0000] | -0.0001 | 0.0027 |
| F2 | SPREAD | pulled_x_pulltrait | 4,484 | -0.0000 | [-0.0001, -0.0000] | -0.0001 | 0.0387 |
| F2 | SPREAD | lead_b2b_x_late | 4,484 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | 0.0053 |
| F2 | SPREAD | lead_pdo_dev_x_late | 4,484 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | -0.0124 |
| F3 | TOTAL | pace_ratio5 | 16,875 | -0.0000 | [-0.0000, -0.0000] | -0.0001 | 0.0025 |
| F3 | TOTAL | sog5_per_cushion | 16,875 | -0.0000 | [-0.0001, +0.0000] | -0.0000 | -0.0106 |
| F3 | TOTAL | pp_against_lead_x_late | 16,875 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | -0.0126 |
| F3 | TOTAL | pulled_x_pulltrait | 16,875 | -0.0000 | [-0.0001, -0.0000] | -0.0001 | 0.0163 |
| F3 | TOTAL | lead_b2b_x_late | 16,875 | -0.0000 | [-0.0000, -0.0000] | -0.0001 | -0.0014 |
| F3 | TOTAL | lead_pdo_dev_x_late | 16,875 | -0.0000 | [-0.0000, -0.0000] | -0.0000 | 0.0012 |
| F3 | SPREAD | pace_ratio5 | 4,111 | -0.0001 | [-0.0002, -0.0000] | -0.0005 | -0.0238 |
| F3 | SPREAD | sog5_per_cushion | 4,111 | -0.0001 | [-0.0001, +0.0000] | -0.0003 | -0.0131 |
| F3 | SPREAD | pp_against_lead_x_late | 4,111 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | 0.0122 |
| F3 | SPREAD | pulled_x_pulltrait | 4,111 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | 0.0207 |
| F3 | SPREAD | lead_b2b_x_late | 4,111 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | 0.0016 |
| F3 | SPREAD | lead_pdo_dev_x_late | 4,111 | -0.0000 | [-0.0001, +0.0000] | -0.0001 | -0.0008 |

## 7. Frozen evaluator / blind recompute / maker diagnostic

- Primary F3 live cushion panel rows=176 games=27 dates=5; frozen_evaluator rc=0 n=176 hit_rate=0.9432 brier_model=0.191395 brier_market=0.053863 brier_skill_vs_market=-2.553357 log_loss=0.563866 roi_post_fee=0.002609 pnl_post_fee_usd=0.4640.
- blind_recompute result=REPRO_OK_NO_EDGE rc=0 promotion_edge=FAIL blocks=[].
- maker_fill_simulator standardization on `fbq404_work/shadow_sim.parquet`: available=True rows=9989 nhl_rows=564 panel_tickers=110 overlap_rows_nhl_panel=0 maker_claim=False.
- Temp prediction CSVs and work directory were deleted after the frozen/blind runs (disk hygiene, non-winner verdict).

## 8. Multiple testing, gates and verdict

- Formal tests=148: BH q<=0.05 gid=55, date=55, Holm p<=0.05=0; by family `{"FBQ812_F3_LIVE_ROI": {"n_tests": 24, "n_q_bh_gid_le05": 7, "n_q_bh_date_le05": 7, "n_holm_le05": 0}, "FBQ812_F3_LIVE_VS_MID": {"n_tests": 4, "n_q_bh_gid_le05": 0, "n_q_bh_date_le05": 0, "n_holm_le05": 0}, "FBQ812_FEATURE_DISCOVERY": {"n_tests": 72, "n_q_bh_gid_le05": 0, "n_q_bh_date_le05": 0, "n_holm_le05": 0}, "FBQ812_HIST_VS_B1": {"n_tests": 48, "n_q_bh_gid_le05": 48, "n_q_bh_date_le05": 48, "n_holm_le05": 0}}`.
- Coverage: live price ET dates=5 < 15 -> `f3_live_coverage_gate=False`.
- Gate components: ROI hits=0, F1/F2 score hits=24, F3 live score hits=0, F1/F2 dual-baseline pass={'F1': True, 'F2': True}. All 48 historical-vs-B1 BH hits are the state model beating a pregame close anchor, not a live-market edge. Live ROI BH hits are small all-win cells (midP3 TOTAL n=32, SPREAD n=17, placebos n=13; all <50 bets) and none has >=50 bets with ROI>0 and clustered CI lower>0; pooled n=176 ROI CI crosses zero; F3 live model vs Kalshi mid hits=0.
- **Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Live price coverage below 15 ET dates forces INCONCLUSIVE per plan; no profitable-ROI or deployable-fix claim.

## 9. Benchmarks and counterargument notes

- Parent/related studies: FBQ-592 (live NHL P3 one-goal game x coach empty-net pull-time -> live alt-total OVER and favorite -1.5) = NO EDGE; FBQ-752 (NHL fatigue, linemate and empty-net dependence) = NO EDGE. FBQ-812 cushions are the opposite side of the same empty-net blowup mechanism.
- Real-vig B1_market_close (F1/F2) is a pregame close anchor, not a live market price; Kalshi live mid is the F3 probability baseline. Live-price ROI is only measurable on 5 ET dates (Dec 9-13).

## 10. Artifacts

- Script: `research/freebuff_runs/fbq812_ee_t3_nhl_live_p2_p3_cushion_alt_totals_spreads.py`
- Metrics: `research/freebuff_runs/fbq812_ee_t3_nhl_live_p2_p3_cushion_alt_totals_spreads.json`
- Report: `research/freebuff_runs/fbq812_ee_t3_nhl_live_p2_p3_cushion_alt_totals_spreads.md`
- OOS preds CSV: deleted after frozen_evaluator/blind_recompute per non-winner disk hygiene (retained only for EDGE / DEPLOYABLE FIX verdicts).
- No existing study report was overwritten; no bets/APIs/secrets/live wiring; no SQLite write.
