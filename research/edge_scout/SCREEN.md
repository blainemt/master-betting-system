# SCREEN.md: Edge Scout cheap screen (generated Tue Dec 8 2026 3:17 PM PST)

Paper research only. Source of every number: `screen_results.csv` (one row per idea), `idea_bank.jsonl`, `screen_summary.json`; code `screen_all.py` + `edge_lib.py`. Nothing here is a bet signal until it passes fresh out-of-sample games.

## 1. Method
- **Bank:** 1624 ideas (`idea_bank.jsonl`, ids EDGE-0001..), built from axes market type x sport x factor x side x structure x timing, pruned for conflicting stacks. 1546 testable on files already on the box, 78 not (data gap named per idea). Each idea carries `model_uses_already` (read from `models/v2/nba/README_v2.md`, `v3_features.py`, `models/nba.py`/`nhl.py`/`nfl.py`; read-only) and `dedupe` (IDEA-### keyword matches in `research/ideas/ideas.jsonl`, up to 4; keyword match, not semantic proof).
- **Data (explicit paths only):** NBA/NHL/NFL prop book quotes with settled outcomes `data/engine/quotes_{nba,nhl,nfl}.pkl` (modal line, half-point lines, consensus no-vig over probability across books); NBA features `data/nba_factors/player_features.pkl` (schedule, travel, height, pace, DvP, crew, vacated minutes, role, national TV, revenge); NFL games `data/raw/nfl_games.csv` (wind, temp, roof, odds); Kalshi legs `research/forward_tracker/log.jsonl` + `results.jsonl` (last pre-tip ask, spread, model p, cal p, exact fee); real tickets `data/real_kalshi_combos.jsonl`.
- **Price views.** *Kalshi proxy* (for book data, since no historical Kalshi prop prices exist): ask = no-vig p + 1c, fee = 0.07 a (1-a). *Kalshi real* (forward tracker, real tickets): logged ask + logged fee. *Dabble:* per-leg break-even 150^(-1/8) = 0.5345 (8-pick all-in 150x, `data/dabble_payouts.json`), no fee, **assumes Dabble's line equals the book modal line, which could not be verified (section 6)**.
- **Time split:** screen on older data, newest chunk untouched until after BH: NBA screen 2023-24 + 2024-25, pseudo-OOS 2025-26; NHL screen seasons 2023-25, OOS 2026; NFL props screen 2023-24, OOS 2025; NFL games screen 2006-2019, OOS 2020-2025; forward-tracker legs screen tips Dec 3-5, OOS Dec 6-7; real tickets screen slates <= Dec 3, OOS Dec 4-7. Quantile cutoffs (top/bottom 20%) come from the screen period only.
- **Test:** per idea, n, game clusters, hit, avg price, ROI = sum(y - price - fee)/sum(price + fee), one-sided game-clustered z-test that mean P&L > 0. Minimum n to count as tested: 100 bets / 30 clusters (props), 30 / 10 (forward legs).
- **FDR:** Benjamini-Hochberg at q = 0.10 over all 1306 tested ideas using the screen-period p only. OOS numbers are shown but never used to select.

## 2. Counts
| | |
|---|---|
| Ideas in bank | 1624 |
| Testable now | 1546 |
| Tested (enough n) | 1306 (stats 782, behavioral 327, pricing 197) |
| Testable but too few bets/clusters | 240 |
| Not testable (data gap) | 78 |
| Raw p < .05 | 17 (a pure-noise field of 1306 independent tests would give about 65.3) |
| BH q=0.10 survivors | 6 (BH p cutoff 1.37e-07); expected false positives among survivors <= q x survivors = 0.6 |
| Survivors still positive in pseudo-OOS (ROI > 0, p < .10) | 6 |

Reading: fewer raw hits than chance. Across tested ideas the median ROI is negative in every market type (Kalshi-proxy props -4.7%, Kalshi legs -2.3%, NFL games -4.9%, Dabble view -2.4%). Caveat: ideas overlap (same legs reused by stacks), so tests are positively dependent and BH is approximate.

## 3. BH survivors: **Promising - needs fresh OOS (all six are Dabble-view; zero survive on Kalshi pricing)**
Units: n = bets (clusters = games). All six are NBA, priced at the Dabble 0.5345 break-even, with the unverified same-line assumption.

| id | market | sport | factor | stat | side | screen n (units) | hit | avg price | ROI | p | OOS n | OOS hit | OOS ROI | OOS p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-1052 | dabble_pickem | NBA | line_up_vs_prev | all | under | 8497 (838) | 0.5644 | 0.5345 | +5.6% | 1.4e-07 | 4121 | 0.5734 | +7.3% | 2.7e-06 |
| EDGE-1058 | dabble_pickem | NBA | line_high_vs_avg | all | under | 11006 (814) | 0.5764 | 0.5345 | +7.8% | 2.9e-16 | 4890 | 0.5869 | +9.8% | 7.9e-12 |
| EDGE-1064 | dabble_pickem | NBA | pband_0.55_0.60 | all | over | 6193 (858) | 0.5705 | 0.5345 | +6.7% | 6.1e-09 | 3051 | 0.5677 | +6.2% | 7.0e-05 |
| EDGE-1065 | dabble_pickem | NBA | pband_0.55_0.60 | all | under | 7480 (859) | 0.6012 | 0.5345 | +12.5% | 1.0e-31 | 3836 | 0.6019 | +12.6% | 3.3e-16 |
| EDGE-1066 | dabble_pickem | NBA | pband_0.60_1.01 | all | over | 2249 (798) | 0.6225 | 0.5345 | +16.5% | 2.6e-18 | 951 | 0.6099 | +14.1% | 8.6e-07 |
| EDGE-1067 | dabble_pickem | NBA | pband_0.60_1.01 | all | under | 3604 (846) | 0.6687 | 0.5345 | +25.1% | 5.9e-66 | 1773 | 0.6509 | +21.8% | 1.4e-23 |

### 3a. Stats / matchup survivors
- **EDGE-1058** (NBA, UNDER when the book line is >= 15% above the player's prior last-20 average; `model_uses_already`: partial (model mean vs line is the model itself)). Hit minus book no-vig 0.0320 in screen, 0.0383 in OOS: the books themselves under-price the under here, which is why it shows as a stats effect and not only a payout artefact. **It does not clear Kalshi pricing**: priced as a Kalshi proxy the same rule is about break-even: all four stats pooled UNDER (EDGE-0496) screen ROI +0.9%, p .16, OOS ROI +2.0%, p .069; rebounds only (EDGE-0500) +4.8%, p .0017, BH q .33, OOS +3.7%, p .070; points -2.2%, assists -1.3%, threes +1.7% (CSV EDGE-0498/0502/0504). That is the single best Kalshi-priced lead (rebounds under on a lazily high line) and the first candidate for a frozen Kalshi rule.
### 3b. Pricing survivors
- **EDGE-1052** (NBA, UNDER when the line was raised >= 15% from the previous game). Hit minus no-vig 0.0287 / OOS 0.0361. Overlaps heavily with EDGE-1058 (both are "line high vs the player's recent level"), so count it as one signal.
### 3c. Behavioral survivors (price-structure, not a stats edge)
- **EDGE-1064/1065/1066/1067**: pick the OVER or UNDER the books price at .55-.60 or .60+ no-vig. Under at .60+ hits 0.669 against 0.5345 break-even because Dabble's flat per-leg payout ignores that favourites win more often; hit minus no-vig is only 0.0295. On Kalshi, where the ask moves with the price, the same buckets have no edge (section 5). They matter only for how Dabble legs are chosen: **pick the heavier side of each book line, any line**.

### 3d. Frozen rule specs (grade only games that tip after Dec 8 2026)
Full JSON (with screen-period quantile cutoffs) is in `idea_bank.jsonl` field `frozen_rule` for each id.
- **EDGE-1058:** NBA player points/rebounds/assists/threes, modal half-point line from the Dabble board and at least 3 books' lines. Compute last-20 game average of that stat (prior games only, >= 8 games). Flag if (line - avg20)/max(avg20,1) >= 0.15. Pick UNDER. Success: >= 300 settled picks on >= 60 games, hit > 0.5345 with one-sided p < .05, and hit minus the book no-vig under >= 0 on the same lines. Failure: hit < 0.5345 at n >= 300.
- **EDGE-1052:** same universe; flag if line >= 1.15 x the player's previous quoted line for that stat (previous game within 10 days). Pick UNDER. Same success rule.
- **EDGE-1064..1067:** at the time of picking, take each book modal line, pick the side with no-vig >= 0.55 (1065/1067 = unders .55-.60 / .60+, 1064/1066 = overs). Success: hit > 0.5345 on >= 300 picks / 60 games. Needs real Dabble lines to confirm.
- **Kalshi graded version of the above (none promoted):** buy at live Kalshi ask, P&L after taker fee; a rule passes only with ROI > 0, one-sided p < .05, >= 300 legs / 60 games.

## 4. Near misses on Kalshi pricing (best 12 by screen p; none pass BH)
| id | market | sport | factor | stat | side | screen n (units) | hit | avg price | ROI | p | OOS n | OOS hit | OOS ROI | OOS p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-0500 | kalshi_prop | NBA | line_high_vs_avg | player_rebounds | under | 2829 (734) | 0.5801 | 0.5364 | +4.8% | 0.002 | 1172 | 0.5785 | +3.7% | 0.070 |
| EDGE-1285 | kalshi_game | NFL | wind15+div_game | total | under | 118 (118) | 0.6356 | 0.5098 | +20.5% | 0.007 | 39 | 0.5641 | +7.1% | 0.318 |
| EDGE-1095 | kalshi_prop | NHL | line_up_vs_prev | player_points | under | 111 (85) | 0.8198 | 0.7271 | +10.8% | 0.011 | 28 | 0.6071 | -9.7% | 0.758 |
| EDGE-1188 | kalshi_prop | NFL | sharp_likes_over | all | over | 309 (197) | 0.5858 | 0.5077 | +11.6% | 0.013 | 137 | 0.4088 | -21.7% | 0.992 |
| EDGE-1434 | kalshi_leg | NCAAB | ask_0.70_0.80 | all | no | 255 (136) | 0.8196 | 0.7505 | +7.3% | 0.015 | 65 | 0.7539 | -1.6% | 0.588 |
| EDGE-1192 | kalshi_prop | NFL | sharp_likes_over | player_receptions | over | 261 (186) | 0.5824 | 0.5066 | +11.2% | 0.022 | 117 | 0.3761 | -27.8% | 0.998 |
| EDGE-1105 | kalshi_prop | NHL | sharp_likes_over | all | under | 124 (88) | 0.5968 | 0.4964 | +16.2% | 0.027 | 30 | 0.5333 | -1.1% | 0.524 |
| EDGE-0594 | kalshi_prop | NBA | pband_0.60_1.01 | player_threes | under | 2260 (801) | 0.6925 | 0.6588 | +2.7% | 0.031 | 1193 | 0.6714 | +1.0% | 0.309 |
| EDGE-0650 | kalshi_prop | NBA | road+line_high_vs_avg | all | under | 5204 (763) | 0.5855 | 0.5552 | +2.3% | 0.031 | 2358 | 0.5920 | +2.7% | 0.078 |
| EDGE-1093 | kalshi_prop | NHL | line_up_vs_prev | all | under | 475 (208) | 0.6758 | 0.6223 | +5.9% | 0.031 | 117 | 0.5043 | -19.3% | 0.996 |
| EDGE-1608 | kalshi_prop | NFL | wind10 | player_rush_yds | under | 408 (75) | 0.5662 | 0.5137 | +6.6% | 0.042 | 223 | 0.4753 | -10.4% | 0.986 |
| EDGE-0870 | kalshi_prop | NBA | vacated_big+veteran | all | under | 1041 (162) | 0.5648 | 0.5166 | +5.8% | 0.054 | 377 | 0.5570 | +3.2% | 0.285 |

## 5. Behavioral-bias section (own section, as requested)
Everything is priced after fee. "Hit - nv" = hit rate minus book no-vig probability (the bias, before the ask premium and fee).
### 5a. Public over / star bias, national-TV public money, weekend (NBA props, Kalshi proxy)
| id | factor | side | n (games) | hit | avg price | hit - nv | ROI | p | OOS n | OOS ROI | OOS hit - nv |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-0345 | national_tv | over | 11137 (186) | 0.4724 | 0.5043 | -0.0219 | -9.4% | 1.000 | 7372 | -8.9% | -0.0192 |
| EDGE-0346 | national_tv | under | 11137 (186) | 0.5276 | 0.5157 | 0.0219 | -1.0% | 0.846 | 7372 | -1.5% | 0.0192 |
| EDGE-0355 | star | over | 12757 (835) | 0.4795 | 0.5049 | -0.0154 | -8.2% | 1.000 | 5386 | -7.0% | -0.0093 |
| EDGE-0356 | star | under | 12757 (835) | 0.5205 | 0.5151 | 0.0154 | -2.2% | 0.987 | 5386 | -3.4% | 0.0093 |
| EDGE-0389 | weekend | over | 13975 (238) | 0.4808 | 0.5044 | -0.0136 | -7.8% | 1.000 | 6766 | -8.0% | -0.0142 |
| EDGE-0390 | weekend | under | 13975 (238) | 0.5192 | 0.5156 | 0.0136 | -2.6% | 0.999 | 6766 | -2.4% | 0.0142 |

Direction check: unders hit 1.4-2.2 points above no-vig on every popularity cut (stars, national TV, weekend), and the same in OOS (not selected on). That is the public-over bias, but it is smaller than the 1c premium + fee, so ROI stays negative: **bias real in sign, not exploitable at Kalshi prices**; Dabble pays flat, so see 3 for the Dabble view.

### 5b. Recency overreaction after outlier games, form (follow and fade)
| id | factor | side | n (games) | hit | avg price | hit - nv | ROI | p | OOS n | OOS ROI | OOS hit - nv |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-0391 | hot_form | over | 10458 (817) | 0.4773 | 0.5024 | -0.0150 | -8.1% | 1.000 | 4867 | -7.6% | -0.0124 |
| EDGE-0392 | hot_form | under | 10458 (817) | 0.5227 | 0.5176 | 0.0150 | -2.3% | 0.988 | 4867 | -2.8% | 0.0124 |
| EDGE-0401 | cold_form | over | 9314 (815) | 0.4694 | 0.4963 | -0.0169 | -8.6% | 1.000 | 4759 | -11.0% | -0.0297 |
| EDGE-0402 | cold_form | under | 9314 (815) | 0.5306 | 0.5237 | 0.0169 | -1.9% | 0.966 | 4759 | +0.5% | 0.0297 |
| EDGE-0411 | outlier_hi_prev | over | 8921 (824) | 0.4883 | 0.5087 | -0.0104 | -7.1% | 1.000 | 4070 | -5.4% | -0.0009 |
| EDGE-0412 | outlier_hi_prev | under | 8921 (824) | 0.5117 | 0.5113 | 0.0104 | -3.2% | 0.998 | 4070 | -5.0% | 0.0009 |
| EDGE-0421 | outlier_lo_prev | over | 8099 (823) | 0.4731 | 0.4983 | -0.0151 | -8.2% | 1.000 | 3834 | -11.0% | -0.0293 |
| EDGE-0422 | outlier_lo_prev | under | 8099 (823) | 0.5269 | 0.5217 | 0.0151 | -2.2% | 0.978 | 3834 | +0.4% | 0.0293 |
| EDGE-0431 | streak_over2 | over | 10805 (840) | 0.4784 | 0.5074 | -0.0190 | -8.8% | 1.000 | 5623 | -6.5% | -0.0069 |
| EDGE-0432 | streak_over2 | under | 10805 (840) | 0.5216 | 0.5126 | 0.0190 | -1.6% | 0.939 | 5623 | -3.8% | 0.0069 |
| EDGE-0441 | streak_under2 | over | 12937 (841) | 0.4674 | 0.4982 | -0.0208 | -9.3% | 1.000 | 6649 | -10.1% | -0.0251 |
| EDGE-0442 | streak_under2 | under | 12937 (841) | 0.5326 | 0.5218 | 0.0208 | -1.2% | 0.910 | 6649 | -0.4% | 0.0251 |

Direction check: fading the last game (under after a big beat, over after a big miss) is not supported. Overs after a miss lose most; unders hit about 1-2 points above no-vig after any recent outlier, which is the same generic under tilt, not a recency-specific effect.

### 5c. Narrative hype
| id | factor | side | n (games) | hit | avg price | hit - nv | ROI | p | OOS n | OOS ROI | OOS hit - nv |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-0365 | revenge_former_team | over | 337 (66) | 0.4303 | 0.5060 | -0.0658 | -17.8% | 0.999 | 347 | -6.8% | -0.0083 |
| EDGE-0366 | revenge_former_team | under | 337 (66) | 0.5697 | 0.5140 | 0.0658 | +7.3% | 0.100 | 347 | -3.5% | 0.0083 |

Revenge-game under looked good in screen (n 337, ROI above +7%, p about .10) and reversed in OOS: noise. Milestone chasing and contract year are untestable (no data, section 7).

### 5d. Favourite-longshot bias by price bucket
| sport | bucket (no-vig) | side | n | hit | avg price | hit - nv | ROI | p | OOS ROI |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 0.00_0.40 | over | 3604 | 0.3313 | 0.3708 | -0.0295 | -14.4% | 1.000 | -11.2% |
| NBA | 0.00_0.40 | under | 2249 | 0.3775 | 0.3838 | 0.0037 | -5.7% | 0.988 | -2.8% |
| NBA | 0.40_0.45 | over | 7480 | 0.3988 | 0.4389 | -0.0301 | -12.6% | 1.000 | -12.6% |
| NBA | 0.40_0.45 | under | 6193 | 0.4295 | 0.4392 | 0.0003 | -5.9% | 1.000 | -5.3% |
| NBA | 0.45_0.50 | over | 16239 | 0.4617 | 0.4885 | -0.0168 | -8.7% | 1.000 | -8.1% |
| NBA | 0.45_0.50 | under | 14987 | 0.4976 | 0.4889 | 0.0188 | -1.7% | 0.980 | -2.4% |
| NBA | 0.50_0.55 | over | 15169 | 0.5017 | 0.5309 | -0.0192 | -8.5% | 1.000 | -7.7% |
| NBA | 0.50_0.55 | under | 16421 | 0.5385 | 0.5312 | 0.0172 | -1.9% | 0.994 | -2.6% |
| NBA | 0.55_0.60 | over | 6193 | 0.5705 | 0.5808 | -0.0003 | -4.6% | 1.000 | -5.0% |
| NBA | 0.55_0.60 | under | 7480 | 0.6012 | 0.5811 | 0.0301 | +0.5% | 0.294 | +0.5% |
| NBA | 0.60_1.01 | over | 2249 | 0.6225 | 0.6362 | -0.0037 | -4.6% | 0.998 | -6.4% |
| NBA | 0.60_1.01 | under | 3604 | 0.6687 | 0.6492 | 0.0295 | +0.5% | 0.320 | -1.2% |
| NFL | 0.00_0.40 | over | 368 | 0.3125 | 0.3693 | -0.0468 | -18.9% | 0.999 | -1.7% |
| NFL | 0.00_0.40 | under | 189 | 0.3598 | 0.3912 | -0.0214 | -11.8% | 0.910 | -12.6% |
| NFL | 0.40_0.45 | over | 904 | 0.4226 | 0.4380 | -0.0054 | -7.2% | 0.974 | -16.6% |
| NFL | 0.40_0.45 | under | 856 | 0.4346 | 0.4381 | 0.0065 | -4.5% | 0.885 | -6.5% |
| NFL | 0.45_0.50 | over | 3745 | 0.4790 | 0.4978 | -0.0087 | -7.0% | 1.000 | -14.0% |
| NFL | 0.45_0.50 | under | 3945 | 0.4778 | 0.4986 | -0.0108 | -7.4% | 1.000 | -5.1% |
| NFL | 0.50_0.55 | over | 4354 | 0.5193 | 0.5203 | 0.0090 | -3.4% | 0.992 | -6.0% |
| NFL | 0.50_0.55 | under | 4154 | 0.5197 | 0.5211 | 0.0087 | -3.5% | 0.990 | +3.1% |
| NFL | 0.55_0.60 | over | 856 | 0.5654 | 0.5819 | -0.0065 | -5.6% | 0.974 | -4.1% |
| NFL | 0.55_0.60 | under | 904 | 0.5774 | 0.5820 | 0.0054 | -3.6% | 0.901 | +3.6% |
| NFL | 0.60_1.01 | over | 189 | 0.6402 | 0.6288 | 0.0214 | -0.8% | 0.554 | -0.3% |
| NFL | 0.60_1.01 | under | 368 | 0.6875 | 0.6507 | 0.0468 | +3.2% | 0.181 | -6.9% |
| NHL | 0.00_0.40 | over | 1467 | 0.3279 | 0.3692 | -0.0313 | -14.9% | 1.000 | -17.7% |
| NHL | 0.00_0.40 | under | 1001 | 0.4096 | 0.3860 | 0.0336 | +1.7% | 0.339 | -10.8% |
| NHL | 0.40_0.45 | over | 1702 | 0.4166 | 0.4356 | -0.0090 | -8.0% | 0.998 | -6.0% |
| NHL | 0.40_0.45 | under | 1729 | 0.4621 | 0.4365 | 0.0357 | +1.9% | 0.251 | -0.2% |
| NHL | 0.45_0.50 | over | 1540 | 0.4714 | 0.4847 | -0.0033 | -6.1% | 0.991 | -9.0% |
| NHL | 0.45_0.50 | under | 1556 | 0.5129 | 0.4847 | 0.0382 | +2.1% | 0.198 | -3.3% |
| NHL | 0.50_0.55 | over | 1581 | 0.4851 | 0.5349 | -0.0398 | -12.2% | 1.000 | -6.9% |
| NHL | 0.50_0.55 | under | 1565 | 0.5303 | 0.5349 | 0.0055 | -4.0% | 0.957 | -1.8% |
| NHL | 0.55_0.60 | over | 1729 | 0.5379 | 0.5836 | -0.0357 | -10.4% | 1.000 | -8.9% |
| NHL | 0.55_0.60 | under | 1702 | 0.5834 | 0.5844 | 0.0090 | -3.0% | 0.924 | -4.5% |
| NHL | 0.60_1.01 | over | 1001 | 0.5904 | 0.6340 | -0.0336 | -9.2% | 1.000 | -1.4% |
| NHL | 0.60_1.01 | under | 1467 | 0.6721 | 0.6508 | 0.0313 | +0.8% | 0.323 | +1.7% |

Kalshi legs at real asks (forward tracker, Dec 3-5 screen / Dec 6-7 OOS):
| ask bucket | n (games) | hit | avg ask | ROI | p | OOS n | OOS hit | OOS ROI |
|---|---|---|---|---|---|---|---|---|
| 0.50_0.60 | 77 (56) | 0.5325 | 0.5469 | -5.6% | 0.680 | 33 | 0.3939 | -31.7% |
| 0.60_0.70 | 316 (151) | 0.6013 | 0.6539 | -10.2% | 0.989 | 144 | 0.6250 | -6.9% |
| 0.70_0.80 | 916 (188) | 0.7729 | 0.7471 | +1.7% | 0.201 | 581 | 0.7315 | -3.7% |
| 0.80_0.90 | 1388 (188) | 0.8393 | 0.8517 | -2.5% | 0.979 | 846 | 0.8499 | -0.9% |
| 0.90_0.97 | 1304 (188) | 0.9118 | 0.9294 | -2.4% | 0.993 | 698 | 0.9226 | -1.1% |
| 0.97_1.00 | 510 (160) | 0.9588 | 0.9814 | -2.4% | 0.974 | 271 | 0.9225 | -6.1% |

### 5e. Our own selection drift vs the model's rank
Question: do the legs we actually bet underperform the model's top-ranked legs? Two views.
1. Screen rows (EDGE-1511..1514): split by slate date (real tickets, `data/real_kalshi_combos.jsonl` legs graded via `results.jsonl`).
2. Same-universe comparison on forward-tracker legs with cal p >= .80, tips Dec 3-7 (bet = ticker+side appears in a real ticket).
| id | market | sport | factor | stat | side | screen n (units) | hit | avg price | ROI | p | OOS n | OOS hit | OOS ROI | OOS p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EDGE-1511 | kalshi_leg | ALL | bet_legs | all | any | 389 (78) | 0.8432 | 0.8358 | -0.2% | 0.530 | 146 | 0.8356 | -1.3% | 0.627 |
| EDGE-1512 | kalshi_leg | ALL | bet_legs_no | all | any | 269 (48) | 0.8327 | 0.8405 | -2.0% | 0.699 | 73 | 0.8219 | -2.7% | 0.695 |
| EDGE-1513 | kalshi_leg | ALL | bet_legs_yes | all | any | 120 (42) | 0.8667 | 0.8253 | +3.8% | 0.185 | 73 | 0.8493 | +0.2% | 0.487 |
| EDGE-1514 | kalshi_leg | ALL | model_top_unbet | all | any | 125 (33) | 0.9360 | 0.8914 | +4.3% | 0.090 | 1358 | 0.8387 | -3.7% | 0.990 |

Same-universe result (computed in this run from `research/forward_tracker/log.jsonl`, `results.jsonl`, `data/real_kalshi_combos.jsonl`; code `selection_drift.py`): legs we bet (cal p >= .80, tips Dec 3-7): n 359 / 58 games, hit .8719, avg ask .8679, ROI -0.45%. Legs the model rated cal >= .80 that we did NOT bet: n 4,285 / 257 games, hit .8870, avg ask .9025, ROI -2.35%; restricted to ask <= cal p: n 1,483, ROI -2.99%; restricted to cal-ask >= 2 pts: n 628, ROI -2.52%. **Selection drift is not hurting: our bet legs beat the model's unbet top legs by about 2 points of ROI, mostly by paying a lower ask (bet legs avg cal p .876 vs unbet .898, avg ask .868 vs .903).** Neither group beats the ask after fee.

## 6. Dabble line verification (ordered task 1)
- **Result: cannot verify a match rate for the survivors; the data to do it is not on the box outside live DBs.** Sportsbook prop quotes (`data/engine/quotes_nba.pkl`) end 2026-04-12. Dabble boards (`data/dabble_board/board_*.json`, 79 snapshots) cover 2026-10-30 to 2026-11-15 only, and builder candidate files (`research/dabble_tracking/builders/*/rows.json`, `cands.json`) cover Nov 22 - Dec 9. No file I may read holds sportsbook props for the 2026-27 season (those live in protected `odds_hist.db`/`snapshots.db`/`pm.db`), so same-game, same-player line comparison is impossible. `research/line_movement/clv/` contains Kalshi legs, not book prop lines. This is the main blocker for 3.
- **Direct test of the survivor rule on actual Dabble lines instead** (Dabble NBA lines from builder files, settled with ESPN boxes `data/raw/nba_box`, last-20 average from `player_features.pkl` + boxes; `work/dabble_nba_settled.pkl`): 1,198 Dabble NBA lines Nov 22-Dec 9, only **259 settled** (two game days, Nov 22-Dec 2 mapping), because later lines are not in the box cache or unsettled. All unders 0.5019 hit (n 259); EDGE-1058 rule (line >= 15% above avg20) UNDER hits **0.5522 on n = 67** (z vs .5345 = +0.29; not significant), OVER 0.4478. Same sign as the screen (screen 0.5764) but far too small to confirm. Dabble's own two-sided prices have overround 0.9985 (mean; no vig on the board itself, the payout multiplier is where the vig lives), so using book no-vig as a probability proxy is reasonable.
- Next step to close it: let the Dabble builder keep logging NBA boards (it already does) and grade EDGE-1058/1052 from them as games settle (needs ~300 settled picks).

## 7. Fixes made this round (ordered task 3)
- **Same-position minutes vacated:** `player_features.pkl` column `vacated_same_pos` is 100% NaN (all seasons), so the four NBA ideas that used it returned n = 0. Rebuilt in `screen_all.py` from prior-5-game rotation players (>= 3 of 5 games, >= 18 min) absent tonight, summed over absentees at the player's position (27% of rows >= 15 min). Re-screened EDGE-0289..0298 and EDGE-1032: all negative on Kalshi proxy (best: assists under, ROI -0.8%, p .70; points under -5.6%). The Dabble view (EDGE-1032, over) -9.9%. Not a survivor.
- **NFL wind game-id map:** `quotes_nfl.gid` ("2023_02_LV_BUF") equals `nfl_games.csv` `game_id`, so props map directly. Added 32 wind/cold/dome prop ideas (EDGE-1593..1624). Wind >= 15: only 20 games in screen, all CIs wide; rush yds UNDER +6.0% ROI but p .24 and OOS -12.7%; no survivor. See CSV.
- Real-ticket legs with a non-numeric ask were dropped (selection-drift OOS n now 146 for bet legs).

## 8. Seed leads verified
- NO props ask >= 75c, -2.49% after fee over 48 games, CI [-4.41%, -0.62%]: confirmed in `research/market_scout/sweep14_H19_findings_2026-12-07.md` (not re-screened here; our forward-tracker NO-leg slices: see CSV EDGE-14xx rows).
- Dec 3-4 floor legs: n 485 / 60 games, hit .8309 vs ask .8335 (-0.26 pp, CI [-4.81, +4.48]): confirmed in `research/strategy_lab/EXPERIMENT_LOG.md` (Exp 203, `exp203_work/floor_leg_grade.txt`). Legs fair at the ask; the ticket loss is combo markup (Market Scout / Blindspots 2026-12-08).
- NBA wide-book legs: forward tracker NBA wide_spread legs (spread >= 3c): screen n 170 / 7 games, ROI -4.4%, OOS n 283, ROI -6.1%; wide + cal >= .80 ROI -6.8% / -8.4%. Wide-below-floor with model above ask: n 16 (too few). Interpretation: the claim "hits above model p" is not visible after ask and fee; only 7 games in screen.
- Cagnoni-style gap >= 10 pts (raw model p minus ask, forward tracker legs, all sports): screen n 328 / 92 games, hit .6372 vs avg ask .6292, ROI -1.2%, p .57 (EDGE-1313); OOS Dec 6-7 n 167, ROI -9.5%, p .88. NBA only (EDGE-1356): screen n 21 / 5 games, ROI +15.9%, p .15; OOS n 53, ROI +11.2%, p .19, far too few games. NCAAB (EDGE-1442): n 277, ROI -0.3%, OOS n 100, ROI -20.7%. NHL (EDGE-1399): n 30, ROI -20.7%. Edge Scout NOTES.md section 3 (a different cut, Dec 3-7 pooled) reports n 495 / 140 games, hit .622 vs ask .633, ROI -4.0%. Verdict: no edge after ask and fee; the large-gap legs hit about at the ask, i.e. the market is not wrong by 10 points.
- Late-news lag: untestable now (quote capture stalled since Dec 6 8:58 PM PT per NOTES.md); routed to Line Movement Watcher.
- Model+market blend (live Dec 8): no blend-built leg has tipped or settled; first grade Dec 9.

## 9. Clear failures (tested, large n, negative)
- Every NBA over-side factor: -7% to -10% ROI at 5k-14k bets (examples above).
- National TV, weekend, star, hot/cold form, outlier-game and streak fades on Kalshi proxy: negative ROI in screen and OOS (section 5).
- NBA wide-spread / below-floor legs, cal >= .80 NBA legs at real asks: -2.9% (638 legs).
- NCAAB total YES >= .75 ask: -5.1% (n 673); NCAAB spread NO >= .75: -2.0% (n 930).

## 10. Data gaps blocking the untestable ideas ({S['untestable']} ideas)
- needs per-minute Kalshi+book quote capture around injury timestamps (news_watch capture stalled since Dec 6 8:58 PM PT per NOTES.md) (3 ideas, e.g. EDGE-1515)
- no in-play quote history; standing orders forbid live betting anyway (3 ideas, e.g. EDGE-1516)
- owned by Kalshi Market Scout (sweep16); needs repeated RFQ quotes by hour (3 ideas, e.g. EDGE-1517)
- needs RFQ quotes with matched leg sets (Market Scout) (3 ideas, e.g. EDGE-1518)
- Market Scout sweep16 / Blindspots 2026-12-08 fair-ratio note; needs more filled RFQs (3 ideas, e.g. EDGE-1519)
- forward tracker starts ~hours pre-tip; needs listing-time quotes (Line Movement Watcher) (3 ideas, e.g. EDGE-1520)
- no contract-status table on box (3 ideas, e.g. EDGE-1533)
- no milestone tracker (3 ideas, e.g. EDGE-1536)
- needs opponent-strength schedule join (buildable from team_games.pkl) (3 ideas, e.g. EDGE-1539)
- no scheme/tracking data (nba_tracking raw not joined) (3 ideas, e.g. EDGE-1542)
- no historical projected-minutes feed (3 ideas, e.g. EDGE-1545)
- needs NBA game totals with prices (game_lines.db is live capture; not opened) (3 ideas, e.g. EDGE-1548)
- no historical NBA game-line prices file outside live DBs (3 ideas, e.g. EDGE-1551)
- CBB forward legs lack neutral flag join (research/cbb features not wired to ft log) (3 ideas, e.g. EDGE-1554)
- no CBB depth feature joined to priced legs (3 ideas, e.g. EDGE-1557)
- season starts March; no history of priced conf-tourney legs (3 ideas, e.g. EDGE-1560)
- starting-goalie confirmations not stored with prop prices (3 ideas, e.g. EDGE-1563)
- NHL PK feature not joined to quotes_nhl (3 ideas, e.g. EDGE-1566)
- NHL schedule features not joined to quotes_nhl (models/nhl_situ exists, not cached) (3 ideas, e.g. EDGE-1569)
- offseason; no MLB priced history on box (3 ideas, e.g. EDGE-1572)
- quotes_nfl gid not yet mapped to nfl_games.csv (can be built) (3 ideas, e.g. EDGE-1575)
- no injury history join (3 ideas, e.g. EDGE-1578)
- no historical Dabble board with timestamps outside dabble_board.db (3 ideas, e.g. EDGE-1581)
- needs simultaneous Dabble board + Kalshi quotes (3 ideas, e.g. EDGE-1584)
- no blend-built leg has settled yet (first grade Dec 9; NOTES.md section 3) (3 ideas, e.g. EDGE-1587)
- no public-betting % history on box (3 ideas, e.g. EDGE-1590)

## 11. Expected false positives (summary)
- BH q = 0.10 bounds the expected share of false discoveries among the 6 survivors at 10% (<= 0.6 expected). Dependence between ideas makes this approximate; the six reduce to two independent signals (line high vs recent level; price-bucket structure under Dabble flat payouts).
- Raw p < .05 count 17 vs about 65 expected under the null, so the field is below chance on the favourable tail: the market is mostly efficient at Kalshi prices for these factors.
- Nothing here is promoted. Survivors are "Promising - needs fresh OOS" with the frozen specs in section 3d.
