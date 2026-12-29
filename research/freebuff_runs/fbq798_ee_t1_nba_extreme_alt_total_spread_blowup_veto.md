# FBQ-798 — NBA Extreme Alternate Totals and Deep Alt-Spread Cushions with Blowup Vetoes

## Strongest counterargument first
FBQ-629 already showed that the flat high-ask `nba|STD|no|0.85-0.90` bucket failed replication (Dataset B ROI -2.42%, F3 ROI -1.48%). The NBA alternate ladder prices used here are real two-way sportsbook prices with heavy vig at high-probability rungs: the historical candidate panel hit 0.905 at mean ask 0.935 (fee-adjusted ROI -4.27%); `total_high_under` hit 0.875 vs ask 0.911; `total_low_over` hit 0.900 vs ask 0.911; F3 hit 0.908 vs ask 0.923 (ROI -2.65%). A veto must overcome that negative price gap before it can create positive fee-adjusted ROI. No veto passes BH/Holm at q<=0.05 for blowup lift, no cell beats B1/Kalshi mid on Brier/log-loss, and no cell has positive fee-adjusted ROI with both game- and date-clustered 95% CI lower bounds > 0 and >=50 bets.

**Verdict: NO EDGE.** EDGE=False; DEPLOYABLE_FIX=False. Coverage is sufficient for a NO EDGE decision: F1/F2 use complete 2024-25 and 2025-26 regular seasons (1,231 matched games each before Nov 28-29 exclusion; 1221/1212 scoring games after) and F3 has 18 ET dates, 117 games and 3001 settled candidate legs (15-date gate: True).

## Data, fixed split, and guardrails
- **Historical F1/F2 prices:** Odds API `close_alts` NBA `alternate_totals`/`alternate_spreads` (3,024 events; commence times 2024-10-22 to 2026-12-15). Two-way pair prices are de-vigged inside each bookmaker, then aggregated across `n_books >= 2` with `p_std <= 0.06`; `p_market` (B1) is the cross-book median fair probability and `ask` is the best available book implied probability. Exact ceil taker fee `ceil(7*p*(1-p))/100` (1c across the 85-98c band) is applied for comparability.
- **F1/F2 split:** F1 trains on 2023-24 box features and scores 2024-25; F2 trains on 2023-24+2024-25 and scores 2025-26. Train/test gid overlap is 0 in both folds. Nov 28-29 are excluded from fitting and scoring. The 2023-24 alternate ladder archive does not exist, so F1 thresholds are fitted on 2023-24 box features only; no season is substituted.
- **F3 Dec-2026:** `KXNBATOTAL` and `KXNBASPREAD` pregame quotes from `research/model_continuous/quote_time_log/log/*.parquet`, latest valid quote 1-240 minutes pre-tip with both-side spread <=0.05 and positive bid/ask; real Kalshi side asks, de-vigged Kalshi mid as baseline; settled from NBA box scores via game_id (ET slate date from game_start_utc). Global quote/results audit: 3,089,203 pregame quote rows, 69,693 unique tickers, 26 ET dates (Dec 3-28); `results.jsonl` has 31,540 tickers (31,153 settled yes/no). Candidate date gate is checked separately.
- **Box/prior features:** 2023-24 to 2025-26 team games from the verified `box_all` cache; 2026-27 from raw ESPN box JSONs in both box directories (games through 2026-12-26). All rolling features use `shift(1)` strictly prior team games. Features: prior 10-game pace, defensive rating (points allowed/100), 3PA rate, 3P%, FT rate, TOV rate, starter-minute share, close-game share (margin<=5), prior OT rate (20-game), prior total-points volatility (std), rest days/B2B, box projected abs margin; market projected abs margin from the closing spread ladder where available (F2/F3 training and test; absent in 2023-24).
- **Guardrails:** `translated_main_fair` rows used = 0; no SQLite opened; no paid-feed snapshot used; no maker-ROI claim; no bets, RFQs, live APIs, recorders or live processes touched; no existing git-tracked report overwritten.

## Historical OOS booster cells (F1/F2, real-vig sportsbook alt ladder)
| Fold | Market | Class | Band | Bets | Games | ET dates | Hit | Ask | Hit−ask | Brier base | Brier delta | Fee-adj ROI | ROI 95% CI game | ROI 95% CI date | Blowup |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| F1 | spread | spread_favorite_cushion | 85_90 | 101 | 101 | 52 | 0.8614 | 0.8928 | -0.0314 | 0.1192 | 0.0000 | -4.59% | [-0.1229,+0.0301] | [-0.1228,+0.0233] | 0.1386 |
| F1 | spread | spread_favorite_cushion | 90_95 | 3318 | 1182 | 162 | 0.8924 | 0.9263 | -0.0339 | 0.0961 | 0.0000 | -4.69% | [-0.0655,-0.0285] | [-0.0690,-0.0258] | 0.1076 |
| F1 | spread | spread_favorite_cushion | 95_98 | 2357 | 879 | 143 | 0.9134 | 0.9635 | -0.0500 | 0.0794 | 0.0000 | -6.17% | [-0.0815,-0.0429] | [-0.0830,-0.0403] | 0.0866 |
| F1 | spread | spread_underdog_cushion | 85_90 | 50 | 47 | 41 | 0.8400 | 0.8909 | -0.0509 | 0.1352 | 0.0000 | -6.76% | [-0.2042,+0.0429] | [-0.1859,+0.0419] | 0.1600 |
| F1 | spread | spread_underdog_cushion | 90_95 | 4147 | 1163 | 162 | 0.9009 | 0.9272 | -0.0263 | 0.0894 | 0.0000 | -3.88% | [-0.0586,-0.0201] | [-0.0558,-0.0224] | 0.0991 |
| F1 | spread | spread_underdog_cushion | 95_98 | 3307 | 984 | 143 | 0.9404 | 0.9640 | -0.0236 | 0.0569 | 0.0000 | -3.45% | [-0.0497,-0.0194] | [-0.0495,-0.0204] | 0.0596 |
| F1 | total | total_high_under | 85_90 | 241 | 217 | 60 | 0.8672 | 0.8919 | -0.0247 | 0.1151 | 0.0000 | -3.84% | [-0.0954,+0.0123] | [-0.0871,+0.0105] | 0.1328 |
| F1 | total | total_high_under | 90_95 | 1521 | 786 | 120 | 0.8777 | 0.9115 | -0.0338 | 0.1077 | 0.0000 | -4.75% | [-0.0744,-0.0206] | [-0.0716,-0.0235] | 0.1223 |
| F1 | total | total_high_under | 95_98 | 22 | 12 | 4 | 0.9545 | 0.9573 | -0.0027 | 0.0467 | 0.0000 | -1.32% | [-0.1284,+0.0355] | [-0.0916,+0.0360] | 0.0455 |
| F1 | total | total_low_over | 85_90 | 212 | 198 | 57 | 0.8774 | 0.8919 | -0.0145 | 0.1080 | 0.0000 | -2.72% | [-0.0871,+0.0173] | [-0.0732,+0.0186] | 0.1226 |
| F1 | total | total_low_over | 90_95 | 1408 | 768 | 120 | 0.8963 | 0.9117 | -0.0154 | 0.0940 | 0.0000 | -2.76% | [-0.0536,-0.0042] | [-0.0526,-0.0046] | 0.1037 |
| F1 | total | total_low_over | 95_98 | 43 | 24 | 5 | 0.9767 | 0.9594 | 0.0174 | 0.0287 | 0.0000 | 0.76% | [-0.0533,+0.0331] | [-0.0666,+0.0328] | 0.0233 |
| F2 | spread | spread_favorite_cushion | 85_90 | 43 | 43 | 32 | 0.9070 | 0.8960 | 0.0110 | 0.0872 | 0.0000 | 0.11% | [-0.1017,+0.0799] | [-0.1177,+0.0809] | 0.0930 |
| F2 | spread | spread_favorite_cushion | 90_95 | 3710 | 1184 | 163 | 0.8849 | 0.9264 | -0.0415 | 0.1018 | 0.0000 | -5.50% | [-0.0739,-0.0351] | [-0.0758,-0.0360] | 0.1151 |
| F2 | spread | spread_favorite_cushion | 95_98 | 2038 | 949 | 162 | 0.9117 | 0.9604 | -0.0488 | 0.0805 | 0.0000 | -6.06% | [-0.0807,-0.0429] | [-0.0801,-0.0410] | 0.0883 |
| F2 | spread | spread_underdog_cushion | 85_90 | 252 | 210 | 118 | 0.8770 | 0.8929 | -0.0159 | 0.1082 | 0.0000 | -2.87% | [-0.0809,+0.0236] | [-0.0880,+0.0308] | 0.1230 |
| F2 | spread | spread_underdog_cushion | 90_95 | 4927 | 1176 | 163 | 0.9111 | 0.9266 | -0.0155 | 0.0816 | 0.0000 | -2.72% | [-0.0429,-0.0111] | [-0.0427,-0.0115] | 0.0889 |
| F2 | spread | spread_underdog_cushion | 95_98 | 2944 | 1067 | 162 | 0.9263 | 0.9613 | -0.0350 | 0.0684 | 0.0000 | -4.63% | [-0.0647,-0.0299] | [-0.0648,-0.0296] | 0.0737 |
| F2 | total | total_high_under | 85_90 | 221 | 213 | 94 | 0.8552 | 0.8956 | -0.0403 | 0.1239 | 0.0000 | -5.56% | [-0.1128,-0.0075] | [-0.1086,-0.0065] | 0.1448 |
| F2 | total | total_high_under | 90_95 | 912 | 698 | 156 | 0.8750 | 0.9178 | -0.0428 | 0.1096 | 0.0000 | -5.69% | [-0.0858,-0.0304] | [-0.0879,-0.0291] | 0.1250 |
| F2 | total | total_low_over | 85_90 | 239 | 228 | 103 | 0.8912 | 0.8950 | -0.0038 | 0.0978 | 0.0000 | -1.52% | [-0.0624,+0.0263] | [-0.0609,+0.0305] | 0.1088 |
| F2 | total | total_low_over | 90_95 | 907 | 712 | 163 | 0.9085 | 0.9171 | -0.0086 | 0.0849 | 0.0000 | -2.01% | [-0.0447,+0.0032] | [-0.0469,+0.0071] | 0.0915 |

## Price-matched placebo comparison (pooled cells)
Placebo = same fold, market family, and price band but opposite candidate class (`total_high_under` ↔ `total_low_over`; `spread_favorite_cushion` ↔ `spread_underdog_cushion`).
| Fold | Market | Class | Band | Cell n | Cell hit | Cell ask | Cell ROI | Placebo n | Placebo hit | Placebo ask | Placebo ROI |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | spread | spread_favorite_cushion | 85_90 | 101 | 0.8614 | 0.8928 | -4.59% | 50 | 0.8400 | 0.8909 | -6.76% |
| F1 | spread | spread_favorite_cushion | 90_95 | 3318 | 0.8924 | 0.9263 | -4.69% | 4147 | 0.9009 | 0.9272 | -3.88% |
| F1 | spread | spread_favorite_cushion | 95_98 | 2357 | 0.9134 | 0.9635 | -6.17% | 3307 | 0.9404 | 0.9640 | -3.45% |
| F1 | spread | spread_underdog_cushion | 85_90 | 50 | 0.8400 | 0.8909 | -6.76% | 101 | 0.8614 | 0.8928 | -4.59% |
| F1 | spread | spread_underdog_cushion | 90_95 | 4147 | 0.9009 | 0.9272 | -3.88% | 3318 | 0.8924 | 0.9263 | -4.69% |
| F1 | spread | spread_underdog_cushion | 95_98 | 3307 | 0.9404 | 0.9640 | -3.45% | 2357 | 0.9134 | 0.9635 | -6.17% |
| F1 | total | total_high_under | 85_90 | 241 | 0.8672 | 0.8919 | -3.84% | 212 | 0.8774 | 0.8919 | -2.72% |
| F1 | total | total_high_under | 90_95 | 1521 | 0.8777 | 0.9115 | -4.75% | 1408 | 0.8963 | 0.9117 | -2.76% |
| F1 | total | total_high_under | 95_98 | 22 | 0.9545 | 0.9573 | -1.32% | 43 | 0.9767 | 0.9594 | 0.76% |
| F1 | total | total_low_over | 85_90 | 212 | 0.8774 | 0.8919 | -2.72% | 241 | 0.8672 | 0.8919 | -3.84% |
| F1 | total | total_low_over | 90_95 | 1408 | 0.8963 | 0.9117 | -2.76% | 1521 | 0.8777 | 0.9115 | -4.75% |
| F1 | total | total_low_over | 95_98 | 43 | 0.9767 | 0.9594 | 0.76% | 22 | 0.9545 | 0.9573 | -1.32% |
| F2 | spread | spread_favorite_cushion | 85_90 | 43 | 0.9070 | 0.8960 | 0.11% | 252 | 0.8770 | 0.8929 | -2.87% |
| F2 | spread | spread_favorite_cushion | 90_95 | 3710 | 0.8849 | 0.9264 | -5.50% | 4927 | 0.9111 | 0.9266 | -2.72% |
| F2 | spread | spread_favorite_cushion | 95_98 | 2038 | 0.9117 | 0.9604 | -6.06% | 2944 | 0.9263 | 0.9613 | -4.63% |
| F2 | spread | spread_underdog_cushion | 85_90 | 252 | 0.8770 | 0.8929 | -2.87% | 43 | 0.9070 | 0.8960 | 0.11% |
| F2 | spread | spread_underdog_cushion | 90_95 | 4927 | 0.9111 | 0.9266 | -2.72% | 3710 | 0.8849 | 0.9264 | -5.50% |
| F2 | spread | spread_underdog_cushion | 95_98 | 2944 | 0.9263 | 0.9613 | -4.63% | 2038 | 0.9117 | 0.9604 | -6.06% |
| F2 | total | total_high_under | 85_90 | 221 | 0.8552 | 0.8956 | -5.56% | 239 | 0.8912 | 0.8950 | -1.52% |
| F2 | total | total_high_under | 90_95 | 912 | 0.8750 | 0.9178 | -5.69% | 907 | 0.9085 | 0.9171 | -2.01% |
| F2 | total | total_low_over | 85_90 | 239 | 0.8912 | 0.8950 | -1.52% | 221 | 0.8552 | 0.8956 | -5.56% |
| F2 | total | total_low_over | 90_95 | 907 | 0.9085 | 0.9171 | -2.01% | 912 | 0.8750 | 0.9178 | -5.69% |
| F3 | spread | spread_favorite_cover | 85_90 | 6 | 1.0000 | 0.8733 | 13.21% | 358 | 0.8464 | 0.8711 | -3.94% |
| F3 | spread | spread_favorite_cushion | 85_90 | 172 | 0.8198 | 0.8716 | -7.01% | 192 | 0.8750 | 0.8707 | -0.65% |
| F3 | spread | spread_favorite_cushion | 90_95 | 252 | 0.8770 | 0.9237 | -6.08% | 260 | 0.8885 | 0.9228 | -4.76% |
| F3 | spread | spread_favorite_cushion | 95_98 | 380 | 0.9395 | 0.9675 | -3.89% | 345 | 0.9333 | 0.9657 | -4.34% |
| F3 | spread | spread_underdog_cushion | 85_90 | 186 | 0.8710 | 0.8706 | -1.10% | 178 | 0.8258 | 0.8716 | -6.33% |
| F3 | spread | spread_underdog_cushion | 90_95 | 260 | 0.8885 | 0.9228 | -4.76% | 252 | 0.8770 | 0.9237 | -6.08% |
| F3 | spread | spread_underdog_cushion | 95_98 | 345 | 0.9333 | 0.9657 | -4.34% | 380 | 0.9395 | 0.9675 | -3.89% |
| F3 | total | total_high_under | 85_90 | 240 | 0.8708 | 0.8709 | -1.14% | 216 | 0.8843 | 0.8714 | 0.33% |
| F3 | total | total_high_under | 90_95 | 317 | 0.9369 | 0.9211 | 0.62% | 305 | 0.9213 | 0.9222 | -1.17% |
| F3 | total | total_high_under | 95_98 | 138 | 0.9783 | 0.9591 | 0.94% | 184 | 0.9402 | 0.9605 | -3.12% |
| F3 | total | total_low_over | 85_90 | 216 | 0.8843 | 0.8714 | 0.33% | 240 | 0.8708 | 0.8709 | -1.14% |
| F3 | total | total_low_over | 90_95 | 305 | 0.9213 | 0.9222 | -1.17% | 317 | 0.9369 | 0.9211 | 0.62% |
| F3 | total | total_low_over | 95_98 | 184 | 0.9402 | 0.9605 | -3.12% | 138 | 0.9783 | 0.9591 | 0.94% |

## F3 Dec-2026 Kalshi forward check (real asks)
| Market | Class | Band | Bets | Games | ET dates | Hit | Mean ask | Hit−ask | Brier base | Brier delta | Fee-adj ROI | ROI 95% CI game | ROI 95% CI date | Blowup |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| spread | spread_favorite_cover | 85_90 | 6 | 3 | 2 | 1.0000 | 0.8733 | 0.1267 | 0.0184 | 0.0000 | 13.21% | [+0.1236,+0.1364] | [+0.1299,+0.1364] | 0.0000 |
| spread | spread_favorite_cushion | 85_90 | 172 | 115 | 18 | 0.8198 | 0.8716 | -0.0518 | 0.1493 | 0.0000 | -7.01% | [-0.1603,+0.0114] | [-0.1250,-0.0099] | 0.1802 |
| spread | spread_favorite_cushion | 90_95 | 252 | 117 | 18 | 0.8770 | 0.9237 | -0.0467 | 0.1086 | 0.0000 | -6.08% | [-0.1215,-0.0059] | [-0.1190,+0.0010] | 0.1230 |
| spread | spread_favorite_cushion | 95_98 | 380 | 117 | 18 | 0.9395 | 0.9675 | -0.0280 | 0.0571 | 0.0000 | -3.89% | [-0.0868,-0.0041] | [-0.0753,-0.0007] | 0.0605 |
| spread | spread_underdog_cushion | 85_90 | 186 | 117 | 18 | 0.8710 | 0.8706 | 0.0003 | 0.1122 | 0.0000 | -1.10% | [-0.0858,+0.0562] | [-0.0572,+0.0470] | 0.1290 |
| spread | spread_underdog_cushion | 90_95 | 260 | 117 | 18 | 0.8885 | 0.9228 | -0.0344 | 0.0998 | 0.0000 | -4.76% | [-0.1137,+0.0112] | [-0.0854,+0.0001] | 0.1115 |
| spread | spread_underdog_cushion | 95_98 | 345 | 116 | 18 | 0.9333 | 0.9657 | -0.0323 | 0.0624 | 0.0000 | -4.34% | [-0.0888,-0.0025] | [-0.0773,-0.0085] | 0.0667 |
| total | total_high_under | 85_90 | 240 | 117 | 18 | 0.8708 | 0.8709 | -0.0000 | 0.1121 | 0.0000 | -1.14% | [-0.0813,+0.0541] | [-0.0703,+0.0436] | 0.1292 |
| total | total_high_under | 90_95 | 317 | 114 | 18 | 0.9369 | 0.9211 | 0.0158 | 0.0594 | 0.0000 | 0.62% | [-0.0406,+0.0465] | [-0.0468,+0.0469] | 0.0631 |
| total | total_high_under | 95_98 | 138 | 68 | 16 | 0.9783 | 0.9591 | 0.0191 | 0.0224 | 0.0000 | 0.94% | [-0.0385,+0.0335] | [-0.0384,+0.0337] | 0.0217 |
| total | total_low_over | 85_90 | 216 | 115 | 18 | 0.8843 | 0.8714 | 0.0129 | 0.1028 | 0.0000 | 0.33% | [-0.0660,+0.0635] | [-0.0687,+0.0642] | 0.1157 |
| total | total_low_over | 90_95 | 305 | 112 | 18 | 0.9213 | 0.9222 | -0.0009 | 0.0728 | 0.0000 | -1.17% | [-0.0670,+0.0373] | [-0.0669,+0.0351] | 0.0787 |
| total | total_low_over | 95_98 | 184 | 89 | 18 | 0.9402 | 0.9605 | -0.0203 | 0.0560 | 0.0000 | -3.12% | [-0.0877,+0.0090] | [-0.0945,+0.0065] | 0.0598 |

- F3 cells with a positive point-estimate ROI (all fail the >=50-bet gate or the clustered-CI lower>0 gate): spread_favorite_cover 85_90 n=6 hit=1.000 ROI=13.21%; total_high_under 90_95 n=317 hit=0.937 ROI=0.62%; total_high_under 95_98 n=138 hit=0.978 ROI=0.94%; total_low_over 85_90 n=216 hit=0.884 ROI=0.33%. Pooled F3 ROI is -2.65%.
- F3 pooled contract-basis stakes: $2,800.24; profit: $-74.24; fee-adjusted ROI: -2.65%.
- Historical pooled contract-basis stakes: $31,112.00; profit: $-1,327.00; fee-adjusted ROI: -4.27% (sportsbook $1-stake profit $-1,063.10).
- Literal `Under at very low alternate totals`: the low side is low probability (the Over at that low rung is the 85-98c side); the low-total class tested here is therefore `total_low_over` (high-probability Over at low rungs), which is the only 85-98c booster-side counterpart.

## Veto diagnostics: unvetoed vs vetoed vs price-matched placebo
Veto thresholds are fitted on training seasons only (F1 2023-24; F2 2023-24+2024-25; F3 2023-24..2025-26) and applied OOS. `avoided loss $/$` is losing stake on flagged legs divided by total unvetoed stake; `foregone profit $/$` is winning profit on flagged legs divided by total unvetoed stake; net delta = avoided − foregone. A useful veto must remove a larger share of blowups than of legs (flagged blowup rate > unvetoed blowup rate) and leave ROI not lower in dollars per $1.
| Fold | Class | Veto | Unv n | Unv hit | Unv blowup | Unv ROI | Vet n | Vet hit | Vet blowup | Vet ROI | Legs removed | Blowup rel. removed | Avoided loss $/$ | Foregone profit $/$ | Net Δ $/$ | p blowup | q BH | p ROI not lower |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | spread_favorite_cushion | high_prior_pace | 11567 | 0.897 | 0.103 | -5.48% | 8041 | 0.893 | 0.107 | -5.95% | 30.5% | -0.039 | 0.0283 | 0.0148 | 0.0135 | 0.7908 | 0.9820 | 0.0025 |
| F1 | spread_favorite_cushion | weak_prior_defense | 11567 | 0.897 | 0.103 | -5.48% | 9081 | 0.899 | 0.101 | -5.37% | 21.5% | 0.014 | 0.0231 | 0.0105 | 0.0126 | 0.4467 | 0.8629 | 0.0025 |
| F1 | spread_favorite_cushion | high_prior_3pa_rate | 11567 | 0.897 | 0.103 | -5.48% | 5068 | 0.898 | 0.102 | -5.52% | 56.2% | 0.003 | 0.0575 | 0.0269 | 0.0306 | 0.5812 | 0.9537 | 0.0025 |
| F1 | spread_favorite_cushion | close_box_projected_margin | 11567 | 0.897 | 0.103 | -5.48% | 8510 | 0.904 | 0.096 | -4.69% | 26.4% | 0.068 | 0.0321 | 0.0118 | 0.0204 | 0.0057 | 0.7251 | 0.0025 |
| F1 | spread_favorite_cushion | high_pace_x_3pa_blowup | 11567 | 0.897 | 0.103 | -5.48% | 4662 | 0.894 | 0.106 | -5.98% | 59.7% | -0.036 | 0.0595 | 0.0288 | 0.0307 | 0.6689 | 0.9636 | 0.0025 |
| F1 | spread_favorite_cushion | high_prior_close_game_share | 11567 | 0.897 | 0.103 | -5.48% | 6944 | 0.895 | 0.105 | -5.76% | 40.0% | -0.028 | 0.0391 | 0.0188 | 0.0203 | 0.5805 | 0.9537 | 0.0025 |
| F1 | spread_favorite_cushion | high_prior_ot_rate | 11567 | 0.897 | 0.103 | -5.48% | 8665 | 0.894 | 0.106 | -5.88% | 25.1% | -0.037 | 0.0228 | 0.0120 | 0.0108 | 0.6744 | 0.9636 | 0.0025 |
| F1 | spread_favorite_cushion | high_prior_total_volatility | 11567 | 0.897 | 0.103 | -5.48% | 8472 | 0.901 | 0.099 | -5.14% | 26.8% | 0.034 | 0.0299 | 0.0127 | 0.0172 | 0.3101 | 0.8349 | 0.0025 |
| F1 | spread_favorite_cushion | high_prior_starter_minute_share | 11567 | 0.897 | 0.103 | -5.48% | 9934 | 0.902 | 0.098 | -4.99% | 14.1% | 0.044 | 0.0183 | 0.0063 | 0.0120 | 0.0299 | 0.8047 | 0.0025 |
| F1 | spread_favorite_cushion | either_team_back_to_back | 11567 | 0.897 | 0.103 | -5.48% | 8137 | 0.905 | 0.095 | -4.65% | 29.7% | 0.078 | 0.0359 | 0.0138 | 0.0221 | 0.0366 | 0.8047 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_pace | 15627 | 0.917 | 0.083 | -3.56% | 10802 | 0.915 | 0.085 | -3.75% | 30.9% | -0.014 | 0.0248 | 0.0151 | 0.0097 | 0.6786 | 0.9636 | 0.0025 |
| F1 | spread_underdog_cushion | weak_prior_defense | 15627 | 0.917 | 0.083 | -3.56% | 12088 | 0.915 | 0.085 | -3.77% | 22.6% | -0.020 | 0.0175 | 0.0110 | 0.0065 | 0.7543 | 0.9636 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_3pa_rate | 15627 | 0.917 | 0.083 | -3.56% | 6768 | 0.912 | 0.088 | -4.16% | 56.7% | -0.055 | 0.0449 | 0.0273 | 0.0176 | 0.6280 | 0.9636 | 0.0025 |
| F1 | spread_underdog_cushion | close_box_projected_margin | 15627 | 0.917 | 0.083 | -3.56% | 11830 | 0.912 | 0.088 | -3.99% | 24.3% | -0.054 | 0.0168 | 0.0113 | 0.0055 | 0.9321 | 1.0000 | 0.0025 |
| F1 | spread_underdog_cushion | high_pace_x_3pa_blowup | 15627 | 0.917 | 0.083 | -3.56% | 6126 | 0.910 | 0.090 | -4.43% | 60.8% | -0.082 | 0.0477 | 0.0294 | 0.0182 | 0.7260 | 0.9636 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_close_game_share | 15627 | 0.917 | 0.083 | -3.56% | 9615 | 0.919 | 0.081 | -3.33% | 38.5% | 0.024 | 0.0331 | 0.0180 | 0.0151 | 0.1484 | 0.8349 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_ot_rate | 15627 | 0.917 | 0.083 | -3.56% | 11652 | 0.914 | 0.086 | -3.79% | 25.4% | -0.027 | 0.0194 | 0.0121 | 0.0073 | 0.7440 | 0.9636 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_total_volatility | 15627 | 0.917 | 0.083 | -3.56% | 11458 | 0.916 | 0.084 | -3.64% | 26.7% | -0.009 | 0.0216 | 0.0126 | 0.0089 | 0.3848 | 0.8349 | 0.0025 |
| F1 | spread_underdog_cushion | high_prior_starter_minute_share | 15627 | 0.917 | 0.083 | -3.56% | 13591 | 0.920 | 0.080 | -3.19% | 13.0% | 0.038 | 0.0136 | 0.0057 | 0.0079 | 0.0952 | 0.8349 | 0.0025 |
| F1 | spread_underdog_cushion | either_team_back_to_back | 15627 | 0.917 | 0.083 | -3.56% | 10983 | 0.917 | 0.083 | -3.53% | 29.7% | 0.006 | 0.0249 | 0.0141 | 0.0108 | 0.1289 | 0.8349 | 0.0025 |
| F1 | total_high_under | high_prior_pace | 2917 | 0.875 | 0.125 | -5.01% | 2210 | 0.870 | 0.130 | -5.55% | 24.2% | -0.041 | 0.0263 | 0.0183 | 0.0081 | 0.8485 | 1.0000 | 0.0025 |
| F1 | total_high_under | weak_prior_defense | 2917 | 0.875 | 0.125 | -5.01% | 2253 | 0.880 | 0.120 | -4.46% | 22.8% | 0.042 | 0.0325 | 0.0169 | 0.0156 | 0.1394 | 0.8349 | 0.0025 |
| F1 | total_high_under | high_prior_3pa_rate | 2917 | 0.875 | 0.125 | -5.01% | 1236 | 0.862 | 0.138 | -6.50% | 57.6% | -0.106 | 0.0664 | 0.0439 | 0.0225 | 0.9165 | 1.0000 | 0.0025 |
| F1 | total_high_under | close_box_projected_margin | 2917 | 0.875 | 0.125 | -5.01% | 2206 | 0.869 | 0.131 | -5.67% | 24.4% | -0.047 | 0.0261 | 0.0189 | 0.0072 | 0.9690 | 1.0000 | 0.0025 |
| F1 | total_high_under | high_pace_x_3pa_blowup | 2917 | 0.875 | 0.125 | -5.01% | 1172 | 0.866 | 0.134 | -6.07% | 59.8% | -0.071 | 0.0712 | 0.0456 | 0.0257 | 0.8752 | 1.0000 | 0.0025 |
| F1 | total_high_under | high_prior_close_game_share | 2917 | 0.875 | 0.125 | -5.01% | 1843 | 0.867 | 0.133 | -5.87% | 36.8% | -0.062 | 0.0411 | 0.0281 | 0.0130 | 0.9519 | 1.0000 | 0.0025 |
| F1 | total_high_under | high_prior_ot_rate | 2917 | 0.875 | 0.125 | -5.01% | 2204 | 0.866 | 0.134 | -5.93% | 24.4% | -0.070 | 0.0240 | 0.0187 | 0.0053 | 0.9372 | 1.0000 | 0.0025 |
| F1 | total_high_under | high_prior_total_volatility | 2917 | 0.875 | 0.125 | -5.01% | 2197 | 0.876 | 0.124 | -4.89% | 24.7% | 0.011 | 0.0318 | 0.0185 | 0.0132 | 0.3221 | 0.8349 | 0.0025 |
| F1 | total_high_under | high_prior_starter_minute_share | 2917 | 0.875 | 0.125 | -5.01% | 2451 | 0.878 | 0.122 | -4.72% | 16.0% | 0.022 | 0.0223 | 0.0119 | 0.0104 | 0.4088 | 0.8401 | 0.0025 |
| F1 | total_high_under | either_team_back_to_back | 2917 | 0.875 | 0.125 | -5.01% | 2037 | 0.883 | 0.117 | -4.12% | 30.2% | 0.062 | 0.0432 | 0.0219 | 0.0213 | 0.0721 | 0.8047 | 0.0025 |
| F1 | total_low_over | high_prior_pace | 2809 | 0.900 | 0.100 | -2.35% | 2112 | 0.901 | 0.099 | -2.24% | 24.8% | 0.010 | 0.0256 | 0.0190 | 0.0067 | 0.2269 | 0.8349 | 0.0075 |
| F1 | total_low_over | weak_prior_defense | 2809 | 0.900 | 0.100 | -2.35% | 2147 | 0.898 | 0.102 | -2.49% | 23.6% | -0.011 | 0.0228 | 0.0183 | 0.0045 | 0.5470 | 0.9462 | 0.0075 |
| F1 | total_low_over | high_prior_3pa_rate | 2809 | 0.900 | 0.100 | -2.35% | 1258 | 0.910 | 0.090 | -1.37% | 55.2% | 0.105 | 0.0601 | 0.0427 | 0.0173 | 0.2162 | 0.8349 | 0.0075 |
| F1 | total_low_over | close_box_projected_margin | 2809 | 0.900 | 0.100 | -2.35% | 2096 | 0.897 | 0.103 | -2.57% | 25.4% | -0.022 | 0.0238 | 0.0195 | 0.0043 | 0.5043 | 0.9092 | 0.0075 |
| F1 | total_low_over | high_pace_x_3pa_blowup | 2809 | 0.900 | 0.100 | -2.35% | 1179 | 0.914 | 0.086 | -0.94% | 58.0% | 0.147 | 0.0643 | 0.0448 | 0.0195 | 0.0554 | 0.8047 | 0.0075 |
| F1 | total_low_over | high_prior_close_game_share | 2809 | 0.900 | 0.100 | -2.35% | 1761 | 0.905 | 0.095 | -1.75% | 37.3% | 0.050 | 0.0405 | 0.0280 | 0.0125 | 0.2901 | 0.8349 | 0.0075 |
| F1 | total_low_over | high_prior_ot_rate | 2809 | 0.900 | 0.100 | -2.35% | 2118 | 0.892 | 0.108 | -3.09% | 24.6% | -0.072 | 0.0192 | 0.0190 | 0.0002 | 0.9388 | 1.0000 | 0.0075 |
| F1 | total_low_over | high_prior_total_volatility | 2809 | 0.900 | 0.100 | -2.35% | 2127 | 0.903 | 0.097 | -2.03% | 24.3% | 0.031 | 0.0266 | 0.0185 | 0.0081 | 0.1849 | 0.8349 | 0.0075 |
| F1 | total_low_over | high_prior_starter_minute_share | 2809 | 0.900 | 0.100 | -2.35% | 2343 | 0.900 | 0.100 | -2.33% | 16.6% | 0.001 | 0.0166 | 0.0125 | 0.0041 | 0.2793 | 0.8349 | 0.0075 |
| F1 | total_low_over | either_team_back_to_back | 2809 | 0.900 | 0.100 | -2.35% | 2031 | 0.904 | 0.096 | -1.82% | 27.7% | 0.049 | 0.0313 | 0.0210 | 0.0103 | 0.2915 | 0.8349 | 0.0075 |
| F2 | spread_favorite_cushion | high_prior_pace | 5791 | 0.894 | 0.106 | -5.66% | 3563 | 0.890 | 0.110 | -6.17% | 38.5% | -0.043 | 0.0377 | 0.0191 | 0.0186 | 0.6579 | 0.9636 | 0.0025 |
| F2 | spread_favorite_cushion | weak_prior_defense | 5791 | 0.894 | 0.106 | -5.66% | 4147 | 0.897 | 0.103 | -5.39% | 28.4% | 0.026 | 0.0318 | 0.0138 | 0.0180 | 0.2150 | 0.8349 | 0.0025 |
| F2 | spread_favorite_cushion | high_prior_3pa_rate | 5791 | 0.894 | 0.106 | -5.66% | 3773 | 0.900 | 0.100 | -5.16% | 34.8% | 0.048 | 0.0399 | 0.0170 | 0.0230 | 0.3405 | 0.8349 | 0.0025 |
| F2 | spread_favorite_cushion | close_box_projected_margin | 5791 | 0.894 | 0.106 | -5.66% | 4396 | 0.893 | 0.107 | -5.75% | 24.1% | -0.013 | 0.0243 | 0.0113 | 0.0130 | 0.3730 | 0.8349 | 0.0025 |
| F2 | spread_favorite_cushion | high_pace_x_3pa_blowup | 5791 | 0.894 | 0.106 | -5.66% | 3504 | 0.897 | 0.103 | -5.48% | 39.5% | 0.021 | 0.0428 | 0.0194 | 0.0234 | 0.4201 | 0.8401 | 0.0025 |
| F2 | spread_favorite_cushion | high_prior_close_game_share | 5791 | 0.894 | 0.106 | -5.66% | 4126 | 0.885 | 0.115 | -6.60% | 28.8% | -0.087 | 0.0237 | 0.0142 | 0.0096 | 0.9642 | 1.0000 | 0.0025 |
| F2 | spread_favorite_cushion | high_prior_ot_rate | 5791 | 0.894 | 0.106 | -5.66% | 4350 | 0.890 | 0.110 | -6.11% | 24.9% | -0.039 | 0.0230 | 0.0123 | 0.0107 | 0.7365 | 0.9636 | 0.0025 |
| F2 | spread_favorite_cushion | high_prior_total_volatility | 5791 | 0.894 | 0.106 | -5.66% | 4019 | 0.908 | 0.092 | -4.24% | 30.6% | 0.127 | 0.0415 | 0.0143 | 0.0272 | 0.0312 | 0.8047 | 0.0025 |
| F2 | spread_favorite_cushion | high_prior_starter_minute_share | 5791 | 0.894 | 0.106 | -5.66% | 5303 | 0.898 | 0.102 | -5.23% | 8.4% | 0.037 | 0.0124 | 0.0037 | 0.0087 | 0.1028 | 0.8349 | 0.0025 |
| F2 | spread_favorite_cushion | either_team_back_to_back | 5791 | 0.894 | 0.106 | -5.66% | 4073 | 0.905 | 0.095 | -4.56% | 29.7% | 0.099 | 0.0386 | 0.0141 | 0.0246 | 0.0474 | 0.8047 | 0.0025 |
| F2 | spread_favorite_cushion | close_market_projected_margin | 5791 | 0.894 | 0.106 | -5.66% | 3875 | 0.902 | 0.098 | -4.69% | 33.1% | 0.071 | 0.0399 | 0.0146 | 0.0253 | 0.1421 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_pace | 8123 | 0.916 | 0.084 | -3.44% | 4989 | 0.910 | 0.090 | -4.11% | 38.6% | -0.070 | 0.0289 | 0.0198 | 0.0091 | 0.7550 | 0.9636 | 0.0025 |
| F2 | spread_underdog_cushion | weak_prior_defense | 8123 | 0.916 | 0.084 | -3.44% | 5760 | 0.920 | 0.080 | -2.97% | 29.1% | 0.056 | 0.0279 | 0.0146 | 0.0133 | 0.1865 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_3pa_rate | 8123 | 0.916 | 0.084 | -3.44% | 5238 | 0.921 | 0.079 | -2.89% | 35.5% | 0.066 | 0.0334 | 0.0177 | 0.0157 | 0.1248 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | close_box_projected_margin | 8123 | 0.916 | 0.084 | -3.44% | 6338 | 0.914 | 0.086 | -3.56% | 22.0% | -0.020 | 0.0172 | 0.0106 | 0.0066 | 0.6716 | 0.9636 | 0.0025 |
| F2 | spread_underdog_cushion | high_pace_x_3pa_blowup | 8123 | 0.916 | 0.084 | -3.44% | 4854 | 0.918 | 0.082 | -3.28% | 40.2% | 0.024 | 0.0351 | 0.0204 | 0.0147 | 0.3102 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_close_game_share | 8123 | 0.916 | 0.084 | -3.44% | 5887 | 0.923 | 0.077 | -2.66% | 27.5% | 0.087 | 0.0285 | 0.0134 | 0.0151 | 0.0536 | 0.8047 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_ot_rate | 8123 | 0.916 | 0.084 | -3.44% | 6075 | 0.916 | 0.084 | -3.39% | 25.2% | 0.008 | 0.0217 | 0.0127 | 0.0090 | 0.3058 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_total_volatility | 8123 | 0.916 | 0.084 | -3.44% | 5674 | 0.915 | 0.085 | -3.53% | 30.1% | -0.012 | 0.0247 | 0.0149 | 0.0097 | 0.4152 | 0.8401 | 0.0025 |
| F2 | spread_underdog_cushion | high_prior_starter_minute_share | 8123 | 0.916 | 0.084 | -3.44% | 7529 | 0.916 | 0.084 | -3.33% | 7.3% | 0.009 | 0.0069 | 0.0034 | 0.0035 | 0.3397 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | either_team_back_to_back | 8123 | 0.916 | 0.084 | -3.44% | 5714 | 0.917 | 0.083 | -3.27% | 29.7% | 0.022 | 0.0263 | 0.0149 | 0.0114 | 0.1836 | 0.8349 | 0.0025 |
| F2 | spread_underdog_cushion | close_market_projected_margin | 8123 | 0.916 | 0.084 | -3.44% | 6087 | 0.923 | 0.077 | -2.50% | 25.1% | 0.090 | 0.0269 | 0.0112 | 0.0156 | 0.0567 | 0.8047 | 0.0025 |
| F2 | total_high_under | high_prior_pace | 1133 | 0.871 | 0.129 | -5.67% | 713 | 0.858 | 0.142 | -6.87% | 37.1% | -0.099 | 0.0398 | 0.0262 | 0.0135 | 0.8625 | 1.0000 | 0.0025 |
| F2 | total_high_under | weak_prior_defense | 1133 | 0.871 | 0.129 | -5.67% | 774 | 0.876 | 0.124 | -5.19% | 31.7% | 0.037 | 0.0440 | 0.0228 | 0.0212 | 0.1261 | 0.8349 | 0.0025 |
| F2 | total_high_under | high_prior_3pa_rate | 1133 | 0.871 | 0.129 | -5.67% | 728 | 0.870 | 0.130 | -5.81% | 35.7% | -0.013 | 0.0450 | 0.0257 | 0.0194 | 0.7121 | 0.9636 | 0.0025 |
| F2 | total_high_under | close_box_projected_margin | 1133 | 0.871 | 0.129 | -5.67% | 890 | 0.863 | 0.137 | -6.57% | 21.4% | -0.064 | 0.0212 | 0.0161 | 0.0051 | 0.9360 | 1.0000 | 0.0025 |
| F2 | total_high_under | high_pace_x_3pa_blowup | 1133 | 0.871 | 0.129 | -5.67% | 689 | 0.875 | 0.125 | -5.15% | 39.2% | 0.031 | 0.0530 | 0.0276 | 0.0254 | 0.4458 | 0.8629 | 0.0025 |
| F2 | total_high_under | high_prior_close_game_share | 1133 | 0.871 | 0.129 | -5.67% | 810 | 0.854 | 0.146 | -7.47% | 28.5% | -0.131 | 0.0247 | 0.0214 | 0.0033 | 0.9816 | 1.0000 | 0.0025 |
| F2 | total_high_under | high_prior_ot_rate | 1133 | 0.871 | 0.129 | -5.67% | 831 | 0.869 | 0.131 | -5.94% | 26.7% | -0.018 | 0.0327 | 0.0195 | 0.0131 | 0.5421 | 0.9462 | 0.0025 |
| F2 | total_high_under | high_prior_total_volatility | 1133 | 0.871 | 0.129 | -5.67% | 802 | 0.868 | 0.132 | -6.01% | 29.2% | -0.026 | 0.0352 | 0.0211 | 0.0141 | 0.5755 | 0.9537 | 0.0025 |
| F2 | total_high_under | high_prior_starter_minute_share | 1133 | 0.871 | 0.129 | -5.67% | 1048 | 0.873 | 0.127 | -5.46% | 7.5% | 0.015 | 0.0114 | 0.0053 | 0.0062 | 0.3638 | 0.8349 | 0.0025 |
| F2 | total_high_under | either_team_back_to_back | 1133 | 0.871 | 0.129 | -5.67% | 802 | 0.877 | 0.123 | -5.09% | 29.2% | 0.042 | 0.0414 | 0.0207 | 0.0207 | 0.1785 | 0.8349 | 0.0025 |
| F2 | total_high_under | close_market_projected_margin | 1133 | 0.871 | 0.129 | -5.67% | 851 | 0.873 | 0.127 | -5.38% | 24.9% | 0.015 | 0.0336 | 0.0173 | 0.0163 | 0.2850 | 0.8349 | 0.0025 |
| F2 | total_low_over | high_prior_pace | 1146 | 0.905 | 0.095 | -1.91% | 707 | 0.918 | 0.082 | -0.31% | 38.3% | 0.137 | 0.0447 | 0.0275 | 0.0172 | 0.0518 | 0.8047 | 0.0723 |
| F2 | total_low_over | weak_prior_defense | 1146 | 0.905 | 0.095 | -1.91% | 762 | 0.894 | 0.106 | -3.16% | 33.5% | -0.118 | 0.0245 | 0.0264 | -0.0019 | 0.8905 | 1.0000 | 0.0723 |
| F2 | total_low_over | high_prior_3pa_rate | 1146 | 0.905 | 0.095 | -1.91% | 778 | 0.909 | 0.091 | -1.54% | 32.1% | 0.041 | 0.0332 | 0.0246 | 0.0086 | 0.2445 | 0.8349 | 0.0723 |
| F2 | total_low_over | close_box_projected_margin | 1146 | 0.905 | 0.095 | -1.91% | 895 | 0.909 | 0.091 | -1.40% | 21.9% | 0.048 | 0.0244 | 0.0163 | 0.0081 | 0.3072 | 0.8349 | 0.0723 |
| F2 | total_low_over | high_pace_x_3pa_blowup | 1146 | 0.905 | 0.095 | -1.91% | 716 | 0.909 | 0.091 | -1.44% | 37.5% | 0.046 | 0.0385 | 0.0284 | 0.0101 | 0.3062 | 0.8349 | 0.0723 |
| F2 | total_low_over | high_prior_close_game_share | 1146 | 0.905 | 0.095 | -1.91% | 842 | 0.904 | 0.096 | -2.00% | 26.5% | -0.011 | 0.0245 | 0.0201 | 0.0044 | 0.6703 | 0.9636 | 0.0723 |
| F2 | total_low_over | high_prior_ot_rate | 1146 | 0.905 | 0.095 | -1.91% | 828 | 0.899 | 0.101 | -2.60% | 27.7% | -0.067 | 0.0218 | 0.0215 | 0.0003 | 0.7402 | 0.9636 | 0.0723 |
| F2 | total_low_over | high_prior_total_volatility | 1146 | 0.905 | 0.095 | -1.91% | 798 | 0.907 | 0.093 | -1.58% | 30.4% | 0.025 | 0.0305 | 0.0224 | 0.0081 | 0.2958 | 0.8349 | 0.0723 |
| F2 | total_low_over | high_prior_starter_minute_share | 1146 | 0.905 | 0.095 | -1.91% | 1058 | 0.902 | 0.098 | -2.26% | 7.7% | -0.033 | 0.0043 | 0.0061 | -0.0018 | 0.8114 | 0.9891 | 0.0723 |
| F2 | total_low_over | either_team_back_to_back | 1146 | 0.905 | 0.095 | -1.91% | 844 | 0.914 | 0.086 | -1.01% | 26.4% | 0.091 | 0.0313 | 0.0197 | 0.0116 | 0.3236 | 0.8349 | 0.0723 |
| F2 | total_low_over | close_market_projected_margin | 1146 | 0.905 | 0.095 | -1.91% | 866 | 0.908 | 0.092 | -1.52% | 24.4% | 0.029 | 0.0253 | 0.0177 | 0.0076 | 0.3941 | 0.8401 | 0.0723 |
| F3 | spread_favorite_cushion | high_prior_pace | 804 | 0.894 | 0.106 | -5.19% | 780 | 0.891 | 0.109 | -5.54% | 3.0% | -0.031 | 0.0000 | 0.0019 | -0.0019 | 1.0000 | 1.0000 | 0.0150 |
| F3 | spread_favorite_cushion | weak_prior_defense | 804 | 0.894 | 0.106 | -5.19% | 685 | 0.899 | 0.101 | -4.66% | 14.8% | 0.047 | 0.0195 | 0.0073 | 0.0122 | 0.3503 | 0.8349 | 0.0150 |
| F3 | spread_favorite_cushion | high_prior_3pa_rate | 804 | 0.894 | 0.106 | -5.19% | 399 | 0.897 | 0.103 | -4.93% | 50.4% | 0.028 | 0.0537 | 0.0262 | 0.0275 | 0.4584 | 0.8629 | 0.0150 |
| F3 | spread_favorite_cushion | close_box_projected_margin | 804 | 0.894 | 0.106 | -5.19% | 603 | 0.902 | 0.098 | -4.34% | 25.0% | 0.075 | 0.0315 | 0.0121 | 0.0194 | 0.2855 | 0.8349 | 0.0150 |
| F3 | spread_favorite_cushion | high_pace_x_3pa_blowup | 804 | 0.894 | 0.106 | -5.19% | 495 | 0.909 | 0.091 | -3.67% | 38.4% | 0.140 | 0.0490 | 0.0196 | 0.0293 | 0.2343 | 0.8349 | 0.0150 |
| F3 | spread_favorite_cushion | high_prior_close_game_share | 804 | 0.894 | 0.106 | -5.19% | 453 | 0.865 | 0.135 | -8.29% | 43.7% | -0.274 | 0.0288 | 0.0236 | 0.0052 | 0.9137 | 1.0000 | 0.0150 |
| F3 | spread_favorite_cushion | high_prior_ot_rate | 804 | 0.894 | 0.106 | -5.19% | 671 | 0.915 | 0.085 | -3.00% | 16.5% | 0.196 | 0.0342 | 0.0073 | 0.0269 | 0.0754 | 0.8047 | 0.0150 |
| F3 | spread_favorite_cushion | high_prior_total_volatility | 804 | 0.894 | 0.106 | -5.19% | 665 | 0.907 | 0.093 | -3.92% | 17.3% | 0.118 | 0.0283 | 0.0088 | 0.0195 | 0.2072 | 0.8349 | 0.0150 |
| F3 | spread_favorite_cushion | high_prior_starter_minute_share | 804 | 0.894 | 0.106 | -5.19% | 613 | 0.891 | 0.109 | -5.54% | 23.8% | -0.034 | 0.0218 | 0.0121 | 0.0097 | 0.6472 | 0.9636 | 0.0150 |
| F3 | spread_favorite_cushion | either_team_back_to_back | 804 | 0.894 | 0.106 | -5.19% | 666 | 0.887 | 0.113 | -5.90% | 17.2% | -0.065 | 0.0122 | 0.0092 | 0.0031 | 0.7305 | 0.9636 | 0.0150 |
| F3 | spread_favorite_cushion | close_market_projected_margin | 804 | 0.894 | 0.106 | -5.19% | 519 | 0.925 | 0.075 | -1.99% | 35.4% | 0.289 | 0.0564 | 0.0174 | 0.0391 | 0.0637 | 0.8047 | 0.0150 |
| F3 | spread_underdog_cushion | high_prior_pace | 791 | 0.904 | 0.096 | -3.76% | 770 | 0.910 | 0.090 | -3.09% | 2.7% | 0.067 | 0.0089 | 0.0013 | 0.0076 | 0.2351 | 0.8349 | 0.0723 |
| F3 | spread_underdog_cushion | weak_prior_defense | 791 | 0.904 | 0.096 | -3.76% | 672 | 0.897 | 0.103 | -4.47% | 15.0% | -0.069 | 0.0089 | 0.0092 | -0.0004 | 0.7603 | 0.9636 | 0.0723 |
| F3 | spread_underdog_cushion | high_prior_3pa_rate | 791 | 0.904 | 0.096 | -3.76% | 390 | 0.913 | 0.087 | -2.83% | 50.7% | 0.093 | 0.0525 | 0.0288 | 0.0236 | 0.3791 | 0.8349 | 0.0723 |
| F3 | spread_underdog_cushion | close_box_projected_margin | 791 | 0.904 | 0.096 | -3.76% | 596 | 0.911 | 0.089 | -3.02% | 24.7% | 0.074 | 0.0285 | 0.0137 | 0.0148 | 0.3306 | 0.8349 | 0.0723 |
| F3 | spread_underdog_cushion | high_pace_x_3pa_blowup | 791 | 0.904 | 0.096 | -3.76% | 479 | 0.921 | 0.079 | -1.99% | 39.4% | 0.174 | 0.0476 | 0.0221 | 0.0256 | 0.2268 | 0.8349 | 0.0723 |
| F3 | spread_underdog_cushion | high_prior_close_game_share | 791 | 0.904 | 0.096 | -3.76% | 451 | 0.882 | 0.118 | -6.00% | 43.0% | -0.223 | 0.0289 | 0.0255 | 0.0034 | 0.8230 | 0.9938 | 0.0723 |
| F3 | spread_underdog_cushion | high_prior_ot_rate | 791 | 0.904 | 0.096 | -3.76% | 657 | 0.898 | 0.102 | -4.37% | 16.9% | -0.061 | 0.0113 | 0.0099 | 0.0013 | 0.6690 | 0.9636 | 0.0723 |
| F3 | spread_underdog_cushion | high_prior_total_volatility | 791 | 0.904 | 0.096 | -3.76% | 651 | 0.896 | 0.104 | -4.62% | 17.7% | -0.087 | 0.0099 | 0.0103 | -0.0004 | 0.7979 | 0.9820 | 0.0723 |
| F3 | spread_underdog_cushion | high_prior_starter_minute_share | 791 | 0.904 | 0.096 | -3.76% | 603 | 0.874 | 0.126 | -6.97% | 23.8% | -0.312 | 0.0000 | 0.0155 | -0.0155 | 1.0000 | 1.0000 | 0.0723 |
| F3 | spread_underdog_cushion | either_team_back_to_back | 791 | 0.904 | 0.096 | -3.76% | 663 | 0.920 | 0.080 | -2.06% | 16.2% | 0.168 | 0.0288 | 0.0085 | 0.0203 | 0.1328 | 0.8349 | 0.0723 |
| F3 | spread_underdog_cushion | close_market_projected_margin | 791 | 0.904 | 0.096 | -3.76% | 512 | 0.900 | 0.100 | -4.09% | 35.3% | -0.037 | 0.0314 | 0.0202 | 0.0112 | 0.5593 | 0.9537 | 0.0723 |
| F3 | total_high_under | high_prior_pace | 695 | 0.922 | 0.078 | 0.11% | 676 | 0.920 | 0.080 | -0.14% | 2.7% | -0.028 | 0.0000 | 0.0025 | -0.0025 | 0.9999 | 1.0000 | 0.5337 |
| F3 | total_high_under | weak_prior_defense | 695 | 0.922 | 0.078 | 0.11% | 585 | 0.913 | 0.087 | -0.84% | 15.8% | -0.122 | 0.0042 | 0.0123 | -0.0081 | 0.9499 | 1.0000 | 0.5337 |
| F3 | total_high_under | high_prior_3pa_rate | 695 | 0.922 | 0.078 | 0.11% | 341 | 0.912 | 0.088 | -0.93% | 50.9% | -0.132 | 0.0335 | 0.0392 | -0.0056 | 0.5999 | 0.9636 | 0.5337 |
| F3 | total_high_under | close_box_projected_margin | 695 | 0.922 | 0.078 | 0.11% | 517 | 0.915 | 0.085 | -0.66% | 25.6% | -0.095 | 0.0139 | 0.0199 | -0.0060 | 0.8393 | 1.0000 | 0.5337 |
| F3 | total_high_under | high_pace_x_3pa_blowup | 695 | 0.922 | 0.078 | 0.11% | 424 | 0.908 | 0.092 | -1.40% | 39.0% | -0.184 | 0.0210 | 0.0306 | -0.0096 | 0.6978 | 0.9636 | 0.5337 |
| F3 | total_high_under | high_prior_close_game_share | 695 | 0.922 | 0.078 | 0.11% | 398 | 0.910 | 0.090 | -1.31% | 42.7% | -0.164 | 0.0255 | 0.0341 | -0.0086 | 0.9368 | 1.0000 | 0.5337 |
| F3 | total_high_under | high_prior_ot_rate | 695 | 0.922 | 0.078 | 0.11% | 582 | 0.923 | 0.077 | 0.16% | 16.3% | 0.005 | 0.0126 | 0.0123 | 0.0003 | 0.4108 | 0.8401 | 0.5337 |
| F3 | total_high_under | high_prior_total_volatility | 695 | 0.922 | 0.078 | 0.11% | 577 | 0.919 | 0.081 | -0.29% | 17.0% | -0.048 | 0.0097 | 0.0132 | -0.0034 | 0.5128 | 0.9117 | 0.5337 |
| F3 | total_high_under | high_prior_starter_minute_share | 695 | 0.922 | 0.078 | 0.11% | 517 | 0.921 | 0.079 | 0.04% | 25.6% | -0.021 | 0.0186 | 0.0194 | -0.0008 | 0.7905 | 0.9820 | 0.5337 |
| F3 | total_high_under | either_team_back_to_back | 695 | 0.922 | 0.078 | 0.11% | 589 | 0.924 | 0.076 | 0.15% | 15.3% | 0.017 | 0.0126 | 0.0124 | 0.0002 | 0.4690 | 0.8701 | 0.5337 |
| F3 | total_high_under | close_market_projected_margin | 695 | 0.922 | 0.078 | 0.11% | 449 | 0.935 | 0.065 | 1.51% | 35.4% | 0.169 | 0.0355 | 0.0268 | 0.0087 | 0.3740 | 0.8349 | 0.5337 |
| F3 | total_low_over | high_prior_pace | 705 | 0.915 | 0.085 | -1.27% | 687 | 0.913 | 0.087 | -1.54% | 2.6% | -0.026 | 0.0000 | 0.0023 | -0.0023 | 0.9998 | 1.0000 | 0.3017 |
| F3 | total_low_over | weak_prior_defense | 705 | 0.915 | 0.085 | -1.27% | 615 | 0.925 | 0.075 | -0.20% | 12.8% | 0.121 | 0.0197 | 0.0087 | 0.0110 | 0.2026 | 0.8349 | 0.3017 |
| F3 | total_low_over | high_prior_3pa_rate | 705 | 0.915 | 0.085 | -1.27% | 356 | 0.904 | 0.096 | -2.36% | 49.5% | -0.122 | 0.0366 | 0.0358 | 0.0008 | 0.6356 | 0.9636 | 0.2993 |
| F3 | total_low_over | close_box_projected_margin | 705 | 0.915 | 0.085 | -1.27% | 531 | 0.919 | 0.081 | -0.84% | 24.7% | 0.048 | 0.0236 | 0.0173 | 0.0064 | 0.3806 | 0.8349 | 0.3017 |
| F3 | total_low_over | high_pace_x_3pa_blowup | 705 | 0.915 | 0.085 | -1.27% | 442 | 0.907 | 0.093 | -2.12% | 37.3% | -0.090 | 0.0268 | 0.0274 | -0.0006 | 0.6262 | 0.9636 | 0.2993 |
| F3 | total_low_over | high_prior_close_game_share | 705 | 0.915 | 0.085 | -1.27% | 395 | 0.922 | 0.078 | -0.53% | 44.0% | 0.078 | 0.0408 | 0.0311 | 0.0097 | 0.3204 | 0.8349 | 0.2993 |
| F3 | total_low_over | high_prior_ot_rate | 705 | 0.915 | 0.085 | -1.27% | 593 | 0.899 | 0.101 | -3.01% | 15.9% | -0.189 | 0.0000 | 0.0126 | -0.0126 | 0.9998 | 1.0000 | 0.3017 |
| F3 | total_low_over | high_prior_total_volatility | 705 | 0.915 | 0.085 | -1.27% | 577 | 0.917 | 0.083 | -1.05% | 18.2% | 0.023 | 0.0169 | 0.0128 | 0.0041 | 0.4995 | 0.9092 | 0.2993 |
| F3 | total_low_over | high_prior_starter_minute_share | 705 | 0.915 | 0.085 | -1.27% | 546 | 0.908 | 0.092 | -2.00% | 22.6% | -0.076 | 0.0138 | 0.0166 | -0.0028 | 0.7240 | 0.9636 | 0.3017 |
| F3 | total_low_over | either_team_back_to_back | 705 | 0.915 | 0.085 | -1.27% | 581 | 0.917 | 0.083 | -0.98% | 17.6% | 0.029 | 0.0166 | 0.0120 | 0.0046 | 0.4558 | 0.8629 | 0.3017 |
| F3 | total_low_over | close_market_projected_margin | 705 | 0.915 | 0.085 | -1.27% | 474 | 0.930 | 0.070 | 0.30% | 32.8% | 0.182 | 0.0377 | 0.0230 | 0.0147 | 0.2286 | 0.8349 | 0.2993 |

- Veto summary: 128 fold×class×veto rows; blowup-lift BH q<=0.05 = 0, Holm p<=0.05 = 0; ROI-not-lower BH q<=0.05 = 84; deployable risk-improvement candidates = 0.
- The `p ROI not lower` column is a one-sided directional bootstrap diagnostic (kept ROI >= unvetoed ROI), not a risk-improvement p-value or multiple-testing pass: 5/128 kept subsets have positive ROI (max 1.51%), all positive-ROI subsets have game- and date-clustered 95% CI lower bounds < 0, and blowup-lift BH q<=0.05 = 0.
- Largest relative blowup reduction row: fold=F3 class=spread_favorite_cushion veto=close_market_projected_margin blowup 0.106→0.075 (relative removed 0.289), legs removed 35.4%, avoided-loss $/$ 0.0564, net Δ $/$ 0.0391, p=0.0637, q=0.8047.
- Price-matched placebo cells (same fold/market/price band, different distance bucket) are recorded in the JSON. Each veto row also carries placebo_hit/placebo_ask/placebo_roi/placebo_blowup weighted by its kept price-band mix from the opposite class in the same fold/market/price band; no vetoed cell beats its placebo on both ROI and blowup with multiplicity control.
- For the largest relative blowup-reduction row (F3 spread_favorite_cushion close_market_projected_margin), vetoed hit 0.925 / ROI -1.99% / blowup 0.075 vs price-matched placebo hit 0.907 / ROI -3.70% / blowup 0.093. Blowup-lift q=0.8047, so this is not a deployable risk fix.

## Feature discovery and multiplicity
- New candidate variables invented and walk-forward tested OOS: 7 — `prior_pace_3pa_blowup` (scheme_shot_diet_geometry); `prior_close_share` (overtime_risk_box); `prior_ot_rate` (overtime_risk_box); `prior_total_volatility` (opportunity_quality_variance); `prior_starter_share` (rotation_microstructure); `prior_b2b_any` (schedule_fatigue); `market_abs_proj_margin` (overtime_risk_market).
- Feature tests: 160 fold×group×feature tests; BH q<=0.05 = 5; Holm p<=0.05 = 4; new-variable tests = 100, new-variable BH significant = 2.
  - All BH q<=0.05 feature rows (5):
    - F3 spread_favorite_cushion prior_pace_game: n flagged/kept 24/780 across 3/114 games; hit flagged 1.000 vs kept 0.893 (diff 0.107), p=0.00001, q=0.0016, Holm p=0.0016, new_var=False.
    - F3 spread_underdog_cushion prior_starter_share: n flagged/kept 188/603 across 28/89 games; hit flagged 1.000 vs kept 0.871 (diff 0.129), p=0.00008, q=0.0060, Holm p=0.0120, new_var=True.
    - F3 total_high_under prior_pace_game: n flagged/kept 19/676 across 3/114 games; hit flagged 1.000 vs kept 0.910 (diff 0.090), p=0.00013, q=0.0067, Holm p=0.0198, new_var=False.
    - F3 total_low_over prior_ot_rate: n flagged/kept 112/593 across 19/96 games; hit flagged 1.000 vs kept 0.896 (diff 0.104), p=0.00031, q=0.0111, Holm p=0.0481, new_var=True.
    - F3 total_low_over prior_pace_game: n flagged/kept 18/687 across 3/112 games; hit flagged 1.000 vs kept 0.911 (diff 0.089), p=0.00035, q=0.0111, Holm p=0.0540, new_var=False.
  - Interpretation: BH-significant feature rows are in fold(s) ['F3'] only; flagged high-risk group hits MORE than kept, i.e. opposite to the blowup-veto direction, and none replicates in F1/F2 (all F1/F2 feature q>0.05). Treated as exploratory, not a deployable veto.
- Cell ROI multiplicity: tested cells (n>=10) = 67; ROI>0 with BH q<=0.05 = 2; Holm p<=0.05 = 0; cells passing positive-ROI + clustered CI + n>=50 = 0; dual-baseline score pass cells = 0.
- BH-significant positive-ROI cells are small-sample and fail the gate: F2 total_low_over tot_gt23 90_95 n=19 ROI=6.56% BH q=0.0335 Holm p=0.0669 pass_ci_and_n=False; F2 total_low_over tot_le20 90_95 n=14 ROI=9.49% BH q=0.0335 Holm p=0.0669 pass_ci_and_n=False.

## Decision and accounting
- **Brier/log-loss vs dual baselines:** p_model equals the market probability (B1 consensus fair in F1/F2; Kalshi mid in F3), so ΔBrier = 0 and Δlog-loss = 0 everywhere. The predictive-improvement gate is not met; this study makes no new probability model claim.
- **ROI:** Historical pooled fee-adjusted taker ROI is {} (contract-cost basis; sportsbook $1-stake profit ${:,.2f}); F3 pooled fee-adjusted ROI is {} on ${:,.2f} contract-cost stake. No cell has positive fee-adjusted ROI with game- and date-clustered 95% CI lower bounds > 0 and >=50 bets.
- **Blowup vetoes:** None passes BH q<=0.05 for blowup lift; several nominally reduce blowup only slightly while increasing ROI slightly or lowering it; dollar per $1 net delta is small and not multiplicity-significant. Therefore there is no DEPLOYABLE FIX.
- **Parent study benchmark:** FBQ-629 flat `nba|STD|no|0.85-0.90` failed replication (Dataset B -2.42%, F3 -1.48%). This extreme-rung/veto candidate does not overturn that result; the strongest counterargument is confirmed.
- **Limitations:** 2023-24 has no alternate-ladder prices, so F1 thresholds use box features only; historical sportsbook asks are not Kalshi asks and carry higher vig; F3 covers 18 ET dates in Dec-2026 through Dec 26 (fresh, small sample); exact high-prob Kalshi fees are 1c across the tested band; candidate leg outcomes use final box scores (no DNP scalar issues).

## Reproducibility and artifacts
- Script: `research/freebuff_runs/fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto.py` (prepare + analyze stages).
- Report: `research/freebuff_runs/fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto.md`; metrics: `research/freebuff_runs/fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto.json`; OOS prediction panel: `research/freebuff_runs/fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto_preds.csv` (35921 rows).
- Compact work intermediates are generated by the script's prepare stage under `research/freebuff_runs/fbq798_work/` and removed after the compact outputs are written; no shared input parquet was modified. No raw prediction dump is retained beyond the requested compact OOS panel.
