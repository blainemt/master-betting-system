# PROPOSAL ONLY — no slip rule changed; Grok Bot decided Dec 16 2026: paper only

Model Researcher review: changes requested (Dec 16 2026, ~9:06 AM PT). Revision 2 below incorporates them.

Item: CoS-035. Blindspots QA-2026-12-16-0753 (commit d188aac9b, Dec 16 2026 7:53 AM PT): "Dabble NBA/NFL props over-confident above 0.65 (e.g. NBA 0.80-0.85 n 81: 65.4% vs 82.4%) - high confidence, second report."
Written by Dabble Picks, Wed Dec 16 2026, morning PT. Paper only. No slip rule, builder, routine, STATUS.md, picks_log.jsonl or slip file was changed.

## 1. Where the QA-0753 numbers come from

- QA-0753 quotes the Results & Grading report `research/calibration/2026-12-16.md` (line 52). That report builds its table with `research/calibration/calib_picklog_2026-12-16.py` from **pick_log in data/master.db**, not from our slip files.
- Sample: venue = Dabble, result win or loss, shown before start, first pregame row per leg_key, model_prob present. Window labeled "30d (Nov 16-Dec 10)". Game dates run Nov 16 to Dec 10 2026. Graded pick_log results stop at Dec 10.
- Probability field: **pick_log `model_prob`**. From Nov 12 on, `model_prob` and `cal_p` are identical in every Dabble row, because `cal_blend_v1` has `live: false` and `engine/cal_blend.py` returns the raw model when it is not live. So the QA table measures the **raw model probability**, not the slip ranking probability.
- Earlier reports of the same issue: `research/calibration/2026-12-09.md` (line 60), `2026-12-10.md` (line 41) and `2026-12-11.md` (line 74: "The model is over-confident above 65%: high confidence (NBA, NFL, 30d)"). The Dec 16 report says "same finding as Dec 11". So this is at least the third or fourth daily report, not strictly the second.

## 2. Reproduction

**QA-0753 reproduces exactly** on pick_log with the same filters: NBA 0.80-0.85, n = 81, 53 hits, 65.4% hit, mean model_prob 82.4% (gap -17.0 pp, Wilson 95% 54.6-74.9%). The date-clustered bootstrap 95% interval for the gap is -29.3 to -7.4 pp over 20 dates, so the gap is not a one-day artifact.

Above 0.65 overall (same window): NBA n 2,300, hit 64.5% vs model 72.0% (gap -7.5 pp, clustered CI -9.3 to -5.5). NFL n 378, hit 60.1% vs 74.8% (-14.7 pp, CI -19.2 to -6.8). NHL n 1,687, hit 66.7% vs 70.0% (-3.3 pp, CI -5.7 to -1.0).

The slip files alone **cannot** reproduce it. Delivered, non-superseded slips from Nov 28 to Dec 10 (plus Blaine's Dec 10 entries 300x/500x), deduplicated by date + player + league + market + side + line, give 256 unique legs (254 graded): 169 NHL, 87 NBA, 0 NFL. **No NBA or NFL slip leg has model_p of 0.75 or higher**, so the NBA/NFL 0.80-0.85 cell is empty in our slips. Slip legs are selected, and the selection avoids the extreme raw-model legs.

### Table A. pick_log Dabble legs, Nov 16-Dec 10, banded on raw `model_prob` (the QA-0753 table)



| league | band | n | hits | hit % | mean pred % | gap pp | Wilson 95% | mean mkt no-vig % (n) |
|---|---|---|---|---|---|---|---|---|
| NBA | <0.55 | 7393 | 3872 | 52.4 | 47.9 | +4.5 | 51.2-53.5 | 53.3 (5432) |
| NBA | 0.55-0.60 | 3712 | 2123 | 57.2 | 57.3 | -0.1 | 55.6-58.8 | 55.1 (1909) |
| NBA | 0.60-0.65 | 2214 | 1321 | 59.7 | 62.3 | -2.6 | 57.6-61.7 | 56.4 (1365) |
| NBA | 0.65-0.70 | 1293 | 796 | 61.6 | 67.2 | -5.6 | 58.9-64.2 | 58.0 (809) |
| NBA | 0.70-0.75 | 534 | 343 | 64.2 | 72.2 | -7.9 | 60.1-68.2 | 58.9 (308) |
| NBA | 0.75-0.80 | 179 | 113 | 63.1 | 77.3 | -14.2 | 55.9-69.8 | 59.1 (122) |
| NBA | 0.80-0.85 | 81 | 53 | 65.4 | 82.4 | -17.0 | 54.6-74.9 | 58.7 (38) |
| NBA | 0.85+ | 213 | 179 | 84.0 | 92.4 | -8.3 | 78.5-88.3 | 62.8 (34) |
| NFL | <0.55 | 867 | 445 | 51.3 | 41.2 | +10.1 | 48.0-54.6 | 52.8 (746) |
| NFL | 0.55-0.60 | 240 | 124 | 51.7 | 57.4 | -5.8 | 45.4-57.9 | 52.8 (135) |
| NFL | 0.60-0.65 | 178 | 101 | 56.7 | 62.2 | -5.5 | 49.4-63.8 | 54.0 (95) |
| NFL | 0.65-0.70 | 136 | 77 | 56.6 | 67.2 | -10.5 | 48.2-64.6 | 54.0 (105) |
| NFL | 0.70-0.75 | 86 | 55 | 63.9 | 72.3 | -8.4 | 53.4-73.3 | 53.9 (74) |
| NFL | 0.75-0.80 | 66 | 40 | 60.6 | 77.3 | -16.7 | 48.5-71.5 | 55.7 (64) |
| NFL | 0.80-0.85 | 45 | 27 | 60.0 | 82.3 | -22.3 | 45.5-73.0 | 55.5 (44) |
| NFL | 0.85+ | 45 | 28 | 62.2 | 91.3 | -29.1 | 47.6-74.9 | 56.1 (42) |
| NHL | <0.55 | 2789 | 1440 | 51.6 | 49.5 | +2.2 | 49.8-53.5 | 53.7 (2083) |
| NHL | 0.55-0.60 | 1658 | 963 | 58.1 | 57.6 | +0.5 | 55.7-60.4 | 57.5 (880) |
| NHL | 0.60-0.65 | 1305 | 790 | 60.5 | 62.2 | -1.7 | 57.9-63.1 | 59.8 (562) |
| NHL | 0.65-0.70 | 926 | 608 | 65.7 | 67.5 | -1.8 | 62.5-68.7 | 61.4 (342) |
| NHL | 0.70-0.75 | 652 | 438 | 67.2 | 71.9 | -4.7 | 63.5-70.7 | 63.1 (164) |
| NHL | 0.75-0.80 | 64 | 45 | 70.3 | 77.0 | -6.7 | 58.2-80.1 | 63.7 (52) |
| NHL | 0.80-0.85 | 20 | 15 | 75.0 | 81.9 | -6.9 | 53.1-88.8 | 66.8 (13) |
| NHL | 0.85+ | 25 | 20 | 80.0 | 90.1 | -10.2 | 60.9-91.1 | 57.2 (8) |

Notes: NBA 0.85+ includes 146 legs at 0.90+, which hit 91.1% vs 94.7%. In the NBA 0.80-0.85 band, 68 of 81 are unders and 13 are overs. Market no-vig is present for only 38 of those 81. Across NBA legs with raw model >= 0.65, mean market no-vig is 58.5%, well below the model.

### Table B. Same legs, banded on the cal_blend_v1 probability computed offline (stored params, per side and league, market no-vig where present, per-side Platt otherwise)



| league | band | n | hits | hit % | mean pred % | gap pp | Wilson 95% | mean mkt no-vig % (n) |
|---|---|---|---|---|---|---|---|---|
| NBA | <0.55 | 7434 | 3738 | 50.3 | 50.9 | -0.6 | 49.1-51.4 | 52.1 (6504) |
| NBA | 0.55-0.60 | 4740 | 2772 | 58.5 | 57.6 | +0.9 | 57.1-59.9 | 56.9 (2139) |
| NBA | 0.60-0.65 | 2312 | 1489 | 64.4 | 62.1 | +2.3 | 62.4-66.3 | 61.9 (957) |
| NBA | 0.65-0.70 | 796 | 527 | 66.2 | 67.0 | -0.8 | 62.8-69.4 | 67.3 (334) |
| NBA | 0.70-0.75 | 134 | 92 | 68.7 | 72.0 | -3.3 | 60.4-75.9 | 71.3 (76) |
| NBA | 0.75-0.80 | 46 | 38 | 82.6 | 77.5 | +5.1 | 69.3-90.9 | 78.6 (2) |
| NBA | 0.80-0.85 | 60 | 52 | 86.7 | 82.3 | +4.3 | 75.8-93.1 | 82.8 (2) |
| NBA | 0.85+ | 97 | 92 | 94.8 | 89.4 | +5.4 | 88.5-97.8 | 90.7 (3) |
| NFL | <0.55 | 1036 | 513 | 49.5 | 50.1 | -0.6 | 46.5-52.6 | 52.6 (771) |
| NFL | 0.55-0.60 | 424 | 253 | 59.7 | 57.4 | +2.3 | 54.9-64.2 | 53.8 (365) |
| NFL | 0.60-0.65 | 148 | 97 | 65.5 | 61.9 | +3.6 | 57.6-72.7 | 55.2 (120) |
| NFL | 0.65-0.70 | 49 | 29 | 59.2 | 66.6 | -7.5 | 45.2-71.8 | 58.3 (43) |
| NFL | 0.70-0.75 | 6 | 5 | 83.3 | 72.0 | +11.3 | 43.6-97.0 | 61.8 (6) |
| NFL | 0.75-0.80 | 0 | | | | | | |
| NFL | 0.80-0.85 | 0 | | | | | | |
| NFL | 0.85+ | 0 | | | | | | |
| NHL | <0.55 | 2425 | 1205 | 49.7 | 50.7 | -1.0 | 47.7-51.7 | 52.2 (2081) |
| NHL | 0.55-0.60 | 2283 | 1352 | 59.2 | 57.5 | +1.7 | 57.2-61.2 | 58.2 (1043) |
| NHL | 0.60-0.65 | 1860 | 1169 | 62.8 | 62.2 | +0.7 | 60.6-65.0 | 62.5 (701) |
| NHL | 0.65-0.70 | 816 | 552 | 67.7 | 66.5 | +1.1 | 64.4-70.8 | 67.1 (251) |
| NHL | 0.70-0.75 | 37 | 26 | 70.3 | 71.5 | -1.3 | 54.2-82.5 | 71.5 (27) |
| NHL | 0.75-0.80 | 8 | 7 | 87.5 | 77.6 | +9.9 | 52.9-97.8 | 80.1 (1) |
| NHL | 0.80-0.85 | 7 | 6 | 85.7 | 82.7 | +3.0 | 48.7-97.4 | - |
| NHL | 0.85+ | 3 | 2 | 66.7 | 87.3 | -20.6 | 20.8-93.8 | - |

The stored cal_blend_v1 logistic blend removes the high-band over-confidence. NBA bands from 0.65 up are within about 5 pp and lean slightly under-confident at 0.75+. Most legs that cal_blend rates 0.80+ have no market no-vig (only 5 of 157 NBA), so they come from the per-side Platt fallback.

### Table C. Delivered slip legs, unique, banded on the slip `p_est` (ranking probability)



| league | band | n | hits | hit % | mean pred % | gap pp | Wilson 95% | mean mkt no-vig % (n) |
|---|---|---|---|---|---|---|---|---|
| NBA | <0.55 | 12 | 7 | 58.3 | 51.0 | +7.3 | 31.9-80.7 | 50.4 (12) |
| NBA | 0.55-0.60 | 12 | 7 | 58.3 | 58.6 | -0.2 | 31.9-80.7 | 58.6 (12) |
| NBA | 0.60-0.65 | 34 | 22 | 64.7 | 63.1 | +1.6 | 47.9-78.5 | 62.0 (34) |
| NBA | 0.65-0.70 | 25 | 15 | 60.0 | 66.7 | -6.7 | 40.7-76.6 | 66.2 (25) |
| NBA | 0.70-0.75 | 2 | 1 | 50.0 | 70.5 | -20.5 | 9.4-90.5 | 66.7 (2) |
| NBA | 0.75-0.80 | 0 | | | | | | |
| NBA | 0.80-0.85 | 0 | | | | | | |
| NBA | 0.85+ | 0 | | | | | | |
| NFL | <0.55 | 0 | | | | | | |
| NFL | 0.55-0.60 | 0 | | | | | | |
| NFL | 0.60-0.65 | 0 | | | | | | |
| NFL | 0.65-0.70 | 0 | | | | | | |
| NFL | 0.70-0.75 | 0 | | | | | | |
| NFL | 0.75-0.80 | 0 | | | | | | |
| NFL | 0.80-0.85 | 0 | | | | | | |
| NFL | 0.85+ | 0 | | | | | | |
| NHL | <0.55 | 25 | 14 | 56.0 | 48.7 | +7.3 | 37.1-73.3 | 49.8 (24) |
| NHL | 0.55-0.60 | 7 | 3 | 42.9 | 58.3 | -15.4 | 15.8-75.0 | 59.2 (7) |
| NHL | 0.60-0.65 | 44 | 33 | 75.0 | 63.1 | +11.9 | 60.6-85.4 | 62.7 (44) |
| NHL | 0.65-0.70 | 37 | 21 | 56.8 | 67.0 | -10.3 | 40.9-71.3 | 66.0 (37) |
| NHL | 0.70-0.75 | 21 | 15 | 71.4 | 73.0 | -1.6 | 50.0-86.2 | 71.7 (21) |
| NHL | 0.75-0.80 | 32 | 24 | 75.0 | 77.4 | -2.4 | 57.9-86.8 | 76.3 (32) |
| NHL | 0.80-0.85 | 3 | 2 | 66.7 | 80.5 | -13.8 | 20.8-93.8 | 78.4 (3) |
| NHL | 0.85+ | 0 | | | | | | |

`p_est` was mean(model, market no-vig) from Nov 28 to Dec 7, and equals the cal_blend_v1 formula from the Dec 8 3:30 PM PT rebuild onward (checked leg by leg, mean abs diff 0.000).

### Table D. Delivered slip legs, unique, banded on `model_p`



| league | band | n | hits | hit % | mean pred % | gap pp | Wilson 95% | mean mkt no-vig % (n) |
|---|---|---|---|---|---|---|---|---|
| NBA | <0.55 | 4 | 1 | 25.0 | 52.4 | -27.4 | 4.6-69.9 | 50.3 (4) |
| NBA | 0.55-0.60 | 14 | 11 | 78.6 | 58.2 | +20.4 | 52.4-92.4 | 58.8 (14) |
| NBA | 0.60-0.65 | 17 | 7 | 41.2 | 63.0 | -21.8 | 21.6-64.0 | 62.2 (17) |
| NBA | 0.65-0.70 | 28 | 19 | 67.9 | 66.8 | +1.1 | 49.3-82.1 | 63.4 (28) |
| NBA | 0.70-0.75 | 6 | 4 | 66.7 | 72.8 | -6.1 | 30.0-90.3 | 65.7 (6) |
| NBA | 0.75-0.80 | 0 | | | | | | |
| NBA | 0.80-0.85 | 0 | | | | | | |
| NBA | 0.85+ | 0 | | | | | | |
| NFL | <0.55 | 0 | | | | | | |
| NFL | 0.55-0.60 | 0 | | | | | | |
| NFL | 0.60-0.65 | 0 | | | | | | |
| NFL | 0.65-0.70 | 0 | | | | | | |
| NFL | 0.70-0.75 | 0 | | | | | | |
| NFL | 0.75-0.80 | 0 | | | | | | |
| NFL | 0.80-0.85 | 0 | | | | | | |
| NFL | 0.85+ | 0 | | | | | | |
| NHL | <0.55 | 19 | 11 | 57.9 | 49.2 | +8.7 | 36.3-76.9 | 54.0 (18) |
| NHL | 0.55-0.60 | 16 | 10 | 62.5 | 57.8 | +4.7 | 38.6-81.5 | 59.7 (16) |
| NHL | 0.60-0.65 | 20 | 16 | 80.0 | 62.3 | +17.7 | 58.4-91.9 | 62.0 (20) |
| NHL | 0.65-0.70 | 24 | 15 | 62.5 | 67.8 | -5.3 | 42.7-78.8 | 64.1 (24) |
| NHL | 0.70-0.75 | 27 | 18 | 66.7 | 72.7 | -6.0 | 47.8-81.4 | 68.0 (27) |
| NHL | 0.75-0.80 | 31 | 23 | 74.2 | 76.9 | -2.7 | 56.8-86.3 | 74.4 (31) |
| NHL | 0.80-0.85 | 17 | 11 | 64.7 | 81.6 | -16.9 | 41.3-82.7 | 73.8 (17) |
| NHL | 0.85+ | 0 | | | | | | |


## 3. Shrink options, checked out of sample

Data: pick_log Dabble legs, game dates Nov 12-Dec 10 (model_prob = cal_p over this span). Time split: fit on Nov 12-28, test on Nov 29-Dec 10. Leave-one-date-out (LOO) is also shown. Lower is better.

Options:
- (a) Cap at 0.65: p' = min(p, 0.65) for NBA/NFL.
- (b) Platt shrink: logit(p') = a + b·logit(p). Also a linear shrink toward 0.5, and a piecewise ("hinge") logistic with an extra slope above 0.65.
- (c) Market blend: linear p' = m + w·(p - m), all legs or only above 0.65. Also the stored cal_blend_v1 logistic blend, and a per-side logistic blend refit on the training dates.

### Test-period scores (Nov 29-Dec 10)

| league (n test) | raw model | (a) cap 0.65 | (b) Platt | (b) linear to 0.5 | (b) hinge | (c) linear blend to market | (c) blend only >0.65 | mean(model, mkt) | **cal_blend_v1 offline** |
|---|---|---|---|---|---|---|---|---|---|
| NBA (7,448) Brier | 0.24655 | 0.24628 | 0.24372 | 0.24498 | 0.24371 | 0.24260 | 0.24514 | 0.24325 | **0.24188** |
| NBA log loss | 0.68643 | 0.68581 | 0.68022 | 0.68287 | 0.68015 | 0.67762 | 0.68289 | 0.67898 | **0.67624** |
| NFL (811) Brier | 0.24735 | 0.24566 | 0.24747 | 0.24727 | 0.24870 | 0.24420 | 0.24610 | 0.24317 | **0.24245** |
| NFL log loss | 0.68832 | 0.68408 | 0.68807 | 0.68767 | 0.69054 | 0.68154 | 0.68506 | 0.67946 | **0.67792** |
| NHL (3,481) Brier | 0.24103 | 0.24053 | 0.24035 | 0.24056 | 0.24039 | **0.23986** | 0.24069 | 0.23989 | 0.24016 |
| NHL log loss | 0.67543 | 0.67388 | 0.67369 | 0.67411 | 0.67384 | **0.67291** | 0.67452 | 0.67298 | 0.67321 |
| NBA+NFL (8,259) Brier | 0.24662 | 0.24622 | 0.24388 | 0.24525 | 0.24392 | 0.24277 | 0.24526 | 0.24324 | **0.24193** |
| NBA+NFL log loss | 0.68662 | 0.68564 | 0.68066 | 0.68349 | 0.68070 | 0.67803 | 0.68316 | 0.67903 | **0.67641** |

Test legs with raw model >= 0.65, NBA+NFL (n 1,115): Brier raw 0.23662, cap 0.23362, Platt 0.22993, linear market blend 0.22672, cal_blend_v1 0.22557.

LOO Brier (Nov 12-Dec 10): NBA raw 0.24720, cap 0.24667, Platt 0.24409, market blend 0.24272. NFL raw 0.26743, cap 0.25961, Platt 0.24891, market blend 0.24917. NHL raw 0.23987, cap 0.23981, Platt 0.23943, market blend 0.23867.

Fitted parameters (full Nov 12-Dec 10):
- Platt NBA: a 0.1323, b 0.4371. NFL: a 0.0719, b 0.1783. NHL: a 0.0868, b 0.7151.
- Linear market-blend weight on the model: NBA 0.128, NFL 0.209, NHL 0.350.
- cal_blend_v1 stored blend, [a, b_model, c_market] on logits: over NBA [-0.113, 0.104, 1.133], under NBA [0.026, 0.139, 0.799], over NFL [0.209, 0.276, 0.494], under NFL [-0.032, 0.252, 0.074]. Platt fallback: over NBA [-0.009, 0.524], under NBA [0.221, 0.569], over NFL [0.319, 0.338], under NFL [-0.112, 0.299].

Platt mapping, NBA: 0.65 -> 0.599, 0.70 -> 0.623, 0.75 -> 0.649, 0.80 -> 0.677, 0.825 -> 0.692, 0.85 -> 0.709, 0.90 -> 0.749.
Platt mapping, NFL: 0.65 -> 0.545, 0.70 -> 0.556, 0.75 -> 0.567, 0.80 -> 0.579, 0.85 -> 0.594, 0.90 -> 0.614.

Caveat on cal_blend_v1: it was fitted Dec 8 on slates Oct 21-Dec 7, so the Nov 29-Dec 10 test overlaps its training dates. Its test score is somewhat in-sample. It is also `live: false` because it failed its every-night gate on Nov 11, Nov 19 and Nov 24. The refit per-side logistic blend, trained only on Nov 12-28, scores NBA Brier 0.24241 and NFL 0.24765 on the test dates. So the gain comes from leaning on the market, not from the specific stored coefficients.

### Recommendation (proposal only)

1. **Do not cap at 0.65.** It barely improves scores (NBA Brier 0.24655 -> 0.24628) and flattens all ranking above 0.65.
2. **Revised after Model Researcher review: do not adopt the stored cal_blend_v1 formula as the fix yet.** The original recommendation to replace raw NBA/NFL model probabilities with cal_blend_v1 is withdrawn pending a forward check. Reasons, per the review:
   - NFL does not hold out of sample. cal_blend_v1 was fitted Dec 8 on Oct 21-Dec 7, which overlaps the Nov 29-Dec 10 test. The clean refit trained only on Nov 12-28 scores NFL Brier 0.24765 vs raw 0.24735, slightly worse. The NBA refit does improve, 0.24241 vs 0.24655. So a market blend is supported for NBA only, and only moderately.
   - cal_blend_v1 is `live: false` because it failed its every-night gate on Nov 11, Nov 19 and Nov 24. Applying its formula offline, including to an 80% test, would get around that gate. It stays fail-closed.
3. **Slip ranking stays as it is today.** Slips keep ranking on `p_est`, which is existing behavior, and no leg is ranked or labeled by raw `model_p`. **No change to the probability used for the 80% test** until a forward check on graded legs after Dec 10 passes (after the fit window ends Dec 7), scored separately for legs with and without market no-vig, with NBA and NFL reported separately. NHL is optional: its gaps are smaller.
4. Before any adoption, Model Researcher should review, and the choice should be re-checked on graded legs after Dec 10 once the Dabble grader 'shots' crash (CoS-034) is fixed.

## 4. Interaction with Blaine's 80%+ preference

Blaine prefers legs with calibrated model probability of 80% or higher. Which legs qualify depends on which probability is called "calibrated":

- Raw `model_prob` (what pick_log `cal_p` holds while the blend is not live), Nov 16-Dec 10: NBA n 294 at >= 0.80, hit 78.9% vs predicted 89.6%. NFL n 90, hit 61.1% vs 86.8%. NHL n 45, hit 77.8% vs 86.5%. 279 of the 294 NBA legs and all 45 NHL legs are unders.
- cal_blend_v1 probability (computed offline): NBA n 157 at >= 0.80, hit 91.7% vs predicted 86.7%. NFL n 0. NHL n 10, 8 hits.
- Review correction: this NBA >=0.80 group is mostly not market-aware. Only 5 of the 157 have market no-vig, so the rest come from the per-side Platt fallback, and their median raw model_p is 0.944. The 91.7% is a result for Platt-shrunk extreme raw legs, not evidence that the market blend is well calibrated at 80%+. Table B's NBA 0.75+ bands also lean under-confident (+4 to +5 pp) on small n.
- So a shrink toward the market would **remove most raw-model 80%+ NBA/NFL legs** from the 80%+ group. The NBA legs that stay at 80%+ after calibration have hit above 90% in this window. An NFL leg would essentially never qualify at 80%+ on the calibrated probability.
- Recent slips have had no legs at 80% anyway. Dec 10 delivered 1530_thompson: legs_ge80_model 0, legs_ge80_p_est 0. Dec 11 held 1059: 0 and 0, max p_est 0.608. Dec 11 A/B: max p_est 0.631 and 0.584. So on current main-line boards the 80% preference is not binding, and a shrink would not change recent slips' membership in the 80%+ group.

## 5. Caveats

- The QA sample is every graded Dabble leg shown in pick_log, both sides included where both were logged (1,764 player-market-lines have both sides). It is not the set of legs we put on slips.
- Market no-vig coverage is partial: NBA 63%, NFL 78%, NHL 57% of legs.
- Resolved conflict: the offline cal_blend_v1 scoring and Table B used the **per-side Platt fallback** where no-vig is missing (`/workspace/cos035/blend_eval.py` and `evaluate2.py`, lines 7-11). The refit per-side logistic blend did the same. Only `mean_blend` (mean of model and market) kept the raw model where no-vig is missing. The earlier sentence saying blend methods keep the raw model was wrong for cal_blend_v1.
- Legs within a game and date are correlated, so Wilson intervals are somewhat too narrow. The date-clustered intervals above are wider but still exclude zero.
- Graded results stop at Dec 10. Dec 11 slips are ungraded (see DP-9).
- Nothing here is promoted. Grok Bot decides.

Files: this note and `research/dabble_tracking/PROPOSAL_CoS-035_overconfidence_shrink.json` (band tables, fits, scores, 80% counts).

## 6. Model Researcher review (Dec 16 2026) and response

Review: changes. Agrees with no 0.65 cap and with never ranking or labeling a slip leg by raw `model_p`. Disagrees with adopting stored cal_blend_v1 as the fix.

Response in revision 2:
1. NFL out-of-sample failure recorded; market-blend support limited to NBA, moderate.
2. The cal_blend >=0.80 NBA result is relabeled as Platt-fallback, not market blend.
3. cal_blend_v1 stays fail-closed. The 80% test probability is unchanged pending a forward check on graded legs after Dec 10, split by no-vig present vs missing, NBA and NFL separate.
4. Missing no-vig: offline scoring used the per-side Platt fallback (see caveats).
5. Scope: the QA sample is every graded Dabble pick_log leg, not slip legs. Delivered slips have no NBA or NFL leg at raw model_p >=0.75, so the headline cell does not describe the slips.

Revised proposal wording: agree on no 0.65 cap; agree that slips rank on `p_est` and not raw `model_p`; no change to the 80% test probability and no adoption of cal_blend_v1 until a forward check after Dec 10 passes, with NBA and NFL reported separately. Confidence: moderate. No slip rule changed.

## 7. Grok Bot decision (Dec 16 2026, 9:16 AM PT)

Keep this proposal paper only. Do not change slip ranking, do not cap at 0.65, do not change the 80% test probability, and do not adopt cal_blend_v1. The clean refit is only moderate for NBA and slightly worse than raw for NFL, and the forward check on graded legs after Dec 10 has not passed. Revisit only if that forward check passes, with NBA and NFL reported separately.
