# PROPOSAL ONLY — no slip rule changed; Model Researcher reviewed Dec 16 12:57 PM PT: agrees

Item: CoS-038. Source finding: Blindspots QA-2026-12-16-1148 (commit 110f29b51, Dec 16 2026 11:48 AM PT): "Dabble Less legs overrated; Dec 16 held slip is 14/16 Less".
Written by Dabble Picks, Wed Dec 16 2026, about 12:55 PM PT. Paper only. No slip, builder, routine, slip rule, STATUS.md, OPEN_ITEMS or picks_log was changed. Nothing was sent to anyone.
Revision 2, Dec 16 2026, about 12:59 PM PT, after Model Researcher review (12:57 PM PT): agrees, no change to slip 1101, moderate confidence. They recomputed the league-by-side raw model_p cells and all four match; they did not recheck the p_est join or the pick_log numbers. Verdict unchanged.

## Summary

- **QA-1148 reproduces exactly** on `builders/2026-12-16_dabble/grade_2026-12-16/dabble_ledger.csv`: Less n 186, raw `model_p` mean 67.9%, hit 63.4%, gap -4.5 pp, SE 3.5 pp, 95% CI -11.4 to +2.5 pp. More n 79, 59.4% vs 63.3%, +3.9 pp, SE 5.4 pp, CI -6.7 to +14.5 pp. Neither gap is distinguishable from zero.
- **QA-1148 used raw `model_p`, not the slip ranking probability.** The slip ranks on `p_est` (cal_blend_v1 formula, applied offline; params `live: false`). On the same 186 Less rows, `p_est` gives -2.1 pp (CI -9.0 to +4.8); Dabble market no-vig gives -1.3 pp.
- **Market no-vig on pick_log (Nov 16-Dec 10, 24,721 deduplicated Dabble legs) does not show NBA or NHL Less legs overrated:** NBA Less -0.3 pp (n 5,274), NHL Less +1.5 pp (n 1,974). This is the lead support, because market no-vig is not fitted on these outcomes.
- **The cal_blend result is partly in-sample.** cal_blend_v1 was fitted through Dec 7 and the pick_log window is Nov 16-Dec 10. In the 0.55-0.60 cal_blend band, where every leg of today's slip sits, Less legs hit slightly above their estimate: NBA +1.2 pp (n 3,909), NHL +1.8 pp (n 1,133).
- **The raw model does carry an NBA side bias:** the NBA side coefficient on raw model is -0.178 [-0.281, -0.070]. That cal_blend absorbs it is shown only in-sample.
- **Dec 11 is the only fully out-of-sample night and the first point of the forward check.** Less hit 8 of 24 against 59.0% predicted, the wrong way. It is reported as that, not dropped.
- **Correlation is the bigger risk to slip 1101.** Its 14 Less legs (12 NBA) lose together on a high-scoring night, so the independent joint p of 0.0128% is likely overstated. Calibrated Less legs don't mean the slip is fine.
- **Proposal: do not change the slip's Less weighting before it is entered.** Confidence: moderate.

## 1. Reproduction of QA-1148

Ledger: `research/dabble_tracking/builders/2026-12-16_dabble/grade_2026-12-16/dabble_ledger.csv`. 320 rows from 20 slips dated Nov 28-Dec 11; 317 graded win/loss, 3 unresolved. The ledger has `model_p` but no `p_est`, so `p_est` and market no-vig were joined leg by leg from the slip JSON files (all 320 rows matched; `blend_p` on the Dec 8 3:30 PM slips is the same field as `p_est`).

Probability field: QA-1148's 265 legs are the graded rows **with `model_p`**. The 52 rows without `model_p` are mostly More legs (33 More, 19 Less), so the raw-model sample leans toward Less.

| sample | side | field | n | mean pred | hit | gap pp | SE pp | 95% CI pp |
|---|---|---|---|---|---|---|---|---|
| QA rows | Less | raw model_p | 186 | 67.9 | 63.4 | -4.5 | 3.5 | -11.4 to +2.5 |
| QA rows | Less | p_est | 186 | 65.5 | 63.4 | -2.1 | 3.5 | -9.0 to +4.8 |
| QA rows | Less | market no-vig | 185 | 64.5 | 63.2 | -1.3 | 3.5 | -8.3 to +5.6 |
| QA rows | More | raw model_p | 79 | 59.4 | 63.3 | +3.9 | 5.4 | -6.7 to +14.5 |
| QA rows | More | p_est | 79 | 60.7 | 63.3 | +2.6 | 5.4 | -8.1 to +13.2 |
| QA rows | More | market no-vig | 79 | 61.5 | 63.3 | +1.8 | 5.4 | -8.8 to +12.5 |
| all graded rows | Less | p_est | 205 | 65.5 | 63.9 | -1.6 | 3.4 | -8.2 to +5.0 |
| all graded rows | More | p_est | 112 | 60.1 | 61.6 | +1.5 | 4.6 | -7.5 to +10.5 |

QA also reports model_p >= 0.65: 72.5% vs 67.4%, -5.1 pp, n 138. Reproduced.

Date-clustered bootstrap 95% CI (12 dates): Less raw model_p -13.3 to +4.2 pp; Less p_est -11.1 to +6.5 pp.

### Dedup and entries

- 265 model rows = 259 distinct legs (date + player + league + market + line + side). Deduplicated: Less n 183, model_p -4.1 pp, p_est -1.7 pp; More n 76, model_p +3.7 pp, p_est +2.4 pp. Dedup barely moves it.
- Blaine's entries are in the ledger: Dec 10 `entered_300x` and `entered_500x`, and Dec 11 `1142_A` and `1142_B`. Excluding all four, Less n 169: model_p -1.9 pp, p_est +0.5 pp. The entered slips alone: Less n 17 with model_p, 29.4% hit vs 58.9%; More n 14, 85.7% vs 57.8%.
- Held vs entered on Dec 11: held 1059 has 6 Less / 5 More graded legs; A has 8/6; B has 7/8.

### By league (QA model-sample rows)

| league | side | n | model_p pred | p_est pred | hit | gap model_p | gap p_est |
|---|---|---|---|---|---|---|---|
| NBA | Less | 54 | 63.2 | 61.8 | 63.0 | -0.2 | +1.1 |
| NBA | More | 22 | 63.3 | 62.7 | 54.5 | -8.7 | -8.1 |
| NHL | Less | 132 | 69.8 | 67.0 | 63.6 | -6.2 | -3.4 |
| NHL | More | 57 | 57.9 | 60.0 | 66.7 | +8.8 | +6.7 |

The ledger Less gap is an NHL gap. NBA Less slip legs are calibrated. Today's slip has 12 NBA Less legs and 2 NHL Less legs.

### By stat (deduplicated, model rows, p_est)

NHL assists Less n 51: 76.4 vs 74.5 (-1.9). NHL points Less n 27: 66.7 vs 59.3 (-7.5). NHL shots Less n 52: 58.4 vs 55.8 (-2.6). NBA threes Less n 36: 64.3 vs 69.4 (+5.2). Other NBA Less types have n <= 5. All intervals include zero.

### By date (model rows, Less, raw model_p)

Nov 28 +3.4 (n 16), Nov 29 -26.2 (12), Nov 30 -4.9 (13), Dec 1 +2.7 (16), Dec 2 +5.0 (13), Dec 3 -29.0 (12), Dec 4 -16.1 (12), Dec 7 +14.3 (24), Dec 8 -2.9 (30), Dec 9 +15.1 (6), Dec 10 +24.6 (8), **Dec 11 -25.7 (24)**.
Less beat its prediction on 6 of 12 dates. Dec 11 is the only fully out-of-sample night in the ledger (cal_blend_v1 was fitted through Dec 7) and the first point of the forward check: Less hit 8 of 24 against 59.0% predicted, the wrong way. For reference only, the Nov 28-Dec 10 rows give Less model_p -1.3 pp (n 162), p_est +1.2 pp; More model_p -0.9 pp (n 61), p_est -2.5 pp.
QA's "Dec 11: 0.584 vs 0.524 (n=42)" is both sides together, not Less only. Dec 11 Less only: 59.0 vs 33.3 (n 24); Dec 11 More only: 57.7 vs 77.8 (n 18).

### Band of today's slip on the ledger

Deduplicated graded slip legs with `p_est` 0.55-0.60: Less n 22, 57.6 vs 54.5 (-3.0 pp, SE 10.6); More n 20, 57.8 vs 50.0 (-7.8 pp, SE 11.2). Too small to read, and More did worse than Less in this band.

## 2. Cross-check on pick_log (data/master.db, read-only)

The CoS-035 pickles (`/workspace/cos035/picklog_dedup.pkl`, `picklog_fit.pkl`) are no longer on the box. Backup Bot archived `/workspace/cos035` to Drive folder offload_20261216T1210 at 12:09-12:18 PM PT today and deleted the local copies. I rebuilt the sample from `pick_log` with the CoS-035 filters: venue Dabble, shown before start, first pregame row per leg_key, win or loss, model_prob present, game dates Nov 16-Dec 10. It matches CoS-035: 24,721 legs, and NBA raw model 0.80-0.85 is n 81, 65.4% vs 82.4%. `cal_blend_v1` was computed offline per side and league from `data/iteration/cal_blend_v1.json`, with the per-side Platt fallback when market no-vig is missing, as in CoS-035.

### League x side, all bands

| league | side | n | raw model pred / hit (gap) | cal_blend pred / hit (gap) | market no-vig pred / hit (gap, n) |
|---|---|---|---|---|---|
| NBA | Less | 9,676 | 58.7 / 59.3 (+0.6) | 58.6 / 59.3 (+0.8) | 55.5 / 55.2 (-0.3, 5,274) |
| NBA | More | 5,943 | 50.8 / 51.5 (+0.7) | 51.9 / 51.5 (-0.4) | 53.9 / 52.6 (-1.3, 4,743) |
| NHL | Less | 4,149 | 61.4 / 61.2 (-0.2) | 59.5 / 61.2 (+1.7) | 56.6 / 58.2 (+1.5, 1,974) |
| NHL | More | 3,290 | 54.1 / 54.1 (+0.1) | 55.2 / 54.1 (-1.0) | 56.4 / 53.7 (-2.8, 2,130) |
| NFL | Less | 865 | 59.8 / 51.9 (-7.9) | 51.8 / 51.9 (+0.1) | 54.1 / 51.9 (-2.2, 592) |
| NFL | More | 798 | 46.5 / 56.1 (+9.6) | 55.6 / 56.1 (+0.6) | 52.8 / 56.1 (+3.3, 713) |

- Lead support: on market no-vig, NBA Less is -0.3 pp (n 5,274) and NHL Less +1.5 pp (n 1,974). Market no-vig is not fitted on these outcomes.
- The cal_blend columns are partly in-sample: cal_blend_v1 was fitted through Dec 7, and the window is Nov 16-Dec 10.
- On raw model, NBA Less and More are both close overall (+0.6, +0.7), but controlling for the predicted probability the NBA side coefficient is -0.178 [-0.281, -0.070] (below), so the raw model does carry an NBA side bias. NFL shows a large raw-model side gap; today's slip has no NFL.
- On legs where both sides of the same line were logged (1,764 pairs), NBA Less is -4.1 pp on raw model and NBA More +4.1 pp, but these are near coin-flip legs (mean model 54% / 46%).
- Market no-vig leans the other way in NHL: NHL More -2.8 pp, NHL Less +1.5 pp.

### cal_blend band 0.55-0.60 (today's slip band), by side

| league | side | n | cal_blend pred | hit | gap pp | 95% CI pp |
|---|---|---|---|---|---|---|
| NBA | Less | 3,909 | 57.7 | 58.9 | +1.2 | -0.3 to +2.7 |
| NBA | More | 831 | 57.1 | 56.6 | -0.6 | -4.0 to +2.8 |
| NHL | Less | 1,133 | 57.5 | 59.3 | +1.8 | -1.0 to +4.7 |
| NHL | More | 1,150 | 57.6 | 59.1 | +1.6 | -1.3 to +4.4 |

By stat in the same band, cal_blend: NBA assists Less +1.1 (n 623), rebounds Less +0.7 (862), threes Less -0.5 (484), NHL shots Less +2.5 (1,027). None shows Less overrated.

Side effect controlling for the predicted probability (logistic: outcome ~ logit(p) + More indicator; date-clustered bootstrap CI):

| league | raw model | cal_blend | market no-vig |
|---|---|---|---|
| NBA | -0.178 [-0.281, -0.070] | -0.021 [-0.114, +0.073] | -0.048 [-0.152, +0.054] |
| NHL | -0.088 [-0.188, +0.040] | -0.103 [-0.200, +0.016] | -0.176 [-0.296, -0.052] |
| NFL | +0.356 [-0.077, +0.760] | +0.009 [-0.519, +0.300] | +0.226 [-0.136, +0.574] |

A negative coefficient means More legs hit less often than Less legs at the same predicted probability. On cal_blend, the NBA and NHL side effects are small and their intervals include zero. The raw model does carry an NBA side bias (-0.178, interval excludes zero). On cal_blend the NBA coefficient is -0.021 with an interval that includes zero, but that is shown only in-sample, because cal_blend_v1 was fitted through Dec 7 and this window is Nov 16-Dec 10. By date (NBA+NHL, cal_blend), the Less gap ranges from -3.3 to +7.2 pp and is positive on 14 of 23 dates.

## 3. Today's held slip 2026-12-16_dabble16_1101

- 16 legs, 14 Less. All legs are 0.8x shields, so ranking by log EV is ranking by `p_est`.
- `p_est` is the **cal_blend_v1 formula** (under/over x league, model + Dabble no-vig) for 14 legs; I recomputed it and it matches to 0.0001. The 2 More legs (Nesmith, Lopez, both NBA rebounds + assists) have no model, so their `p_est` is Dabble no-vig only.
- All 16 are in the 0.5635-0.5837 band. Raw `model_p` on the Less legs runs 0.549-0.658, so QA's raw-model gap does not map onto these legs' ranking probability.
- In this band the pick_log evidence says Less is slightly under-rated, not overrated (table above).

### If a correction were applied (pool = saved build files `elig_all.json` + `y2/rows.json` fresh prices from the 11:01 build; no feed refetch)

| scenario | Less legs move | More legs move | joint p vs 0.0128% | corrected top-16 side mix |
|---|---|---|---|---|
| S1 QA raw-model ratio 0.634/0.679 on Less only | -3.7 to -3.8 pp | 0 | x0.39 | 0 Less / 16 More |
| S2 ledger p_est Less gap -2.1 pp | -2.1 pp | 0 | x0.59 | 4 Less / 12 More |
| S3 QA suggestion: per-side Platt on ledger p_est | -0.8 to -1.2 pp | +4.0 to +5.1 pp | x0.91 | 0 Less / 16 More |
| S4 pick_log band gaps by league and side | NBA +1.2, NHL +1.8 pp | NBA -0.6 pp | x1.34 | 16 Less / 0 More |
| S5 pick_log per-side Platt on cal_blend | +0.3 to +1.5 pp | -1.3 pp | x1.13 | 16 Less / 0 More |

Leg-level moves, S1: Dybantsa 58.37 -> 54.54, Giddey 57.90 -> 54.10, Nurkic 57.59 -> 53.82, Miller 57.58 -> 53.81, G. Williams 57.47 -> 53.70, Lyles 57.37 -> 53.61, Cates 57.31 -> 53.55, Hendricks 57.14 -> 53.39, Burns 57.06 -> 53.32, Williamson 56.99 -> 53.25, Reaves 56.62 -> 52.91, Porter Jr. 56.50 -> 52.80, Spencer 56.42 -> 52.72, Mobley 56.35 -> 52.66. Most Less legs would fall below the builder's p_est >= 0.55 floor.

Would a More leg outrank a Less leg? Under S1, S2 and S3, yes: the four More backups (Toppin, Huerter, Strus, Hyland, 56.27) plus other offered 0.8x More legs (Holland II 56.02, Hendricks rebounds + assists More 55.91, Mamukelashvili 55.77, Randle assists More 55.76, and others down to about 55.1) would pass most or all Less legs. Under S4 and S5, no More leg passes a Less leg. So the answer depends entirely on which sample is trusted, and the larger, band-matched sample points the opposite way from QA-1148.

Caveats on this re-rank: it sorts the pool by corrected p x multiplier only and ignores the MILP constraints and the eligibility floor. Several of the More legs that would rise have p_est below 0.55, so they are not eligible under current rules. The combo More legs have no model.

**Correlation is the bigger risk to slip 1101.** Its 14 Less legs (12 NBA) lose together on a high-scoring night, so the independent joint p of 0.0128% is likely overstated. Calibrated Less legs don't mean the slip is fine.

## 4. Proposal

**Should the slip's Less weighting change before it is entered? No.**

Reasons:
1. QA-1148's gap is on raw `model_p`. The slip ranks on `p_est`, where the same rows show -2.1 pp, within noise.
2. The 95% interval for the QA gap includes zero (-11.4 to +2.5 pp), and most of it comes from Dec 11 and from NHL legs. NBA Less, 12 of today's 16 legs, is calibrated on the ledger.
3. On pick_log market no-vig, NBA Less is -0.3 pp (n 5,274) and NHL Less +1.5 pp (n 1,974). The cal_blend results point the same way but are partly in-sample (fitted through Dec 7, window Nov 16-Dec 10). The raw model does carry an NBA side bias (-0.178 [-0.281, -0.070]).
4. Grok Bot decided on CoS-035 (Dec 16, 9:16 AM PT) to keep slip ranking unchanged unless a forward check on graded legs after Dec 10 passes. Dec 11, the only fully out-of-sample night and the first point of that check, went the wrong way for Less (8 of 24 vs 59.0%). One night is not enough to decide, which is why the prereg below sets a minimum sample.
5. Model Researcher reviewed Dec 16 12:57 PM PT: agrees, no change to slip 1101, moderate confidence.

This verdict is about Less calibration only. The bigger risk to slip 1101 is correlation (see section 3).

Confidence: moderate.

No change to ranking, floor, or side caps now.

## 5. Forward-check prereg: side split (Dec 16 2026, from CoS-038 review)

CoS-035's proposal has no prereg section, so this prereg is recorded here. It is to be added to the CoS-035 forward check **before any scoring**.

- Sample: graded Dabble legs tipping Dec 11 2026 or later.
- Probability: `p_est` (the slip ranking probability).
- Split: Less vs More, with NBA and NHL reported separately.
- Intervals: date-clustered (bootstrap by date).
- Decision rule: revisit Less weighting only if the Less gap's interval excludes zero with at least 150 Less legs over at least 7 dates.
- First point: Dec 11, Less 8 of 24 vs 59.0% predicted (deduplicated: 7 of 21 vs 59.1%), the wrong way.
- Any rule change goes to Grok Bot.

## Caveats

- Ledger n is small (186 Less, 79 More model rows) and legs on one night are correlated; date-clustered intervals are wider.
- The ledger sample is selected slip legs, not all offered legs. pick_log is all shown Dabble legs, both sides included where both were logged.
- pick_log graded results stop at Dec 10. Dec 11 exists only in the slip ledger.
- cal_blend_v1 is `live: false` and was fitted on slates through Dec 7, so pick_log cal_blend numbers for Nov 16-Dec 7 are in-sample; Dec 8-10 are after the fit but the window as a whole is partly in-sample.
- The CoS-035 pickles were archived; the rebuilt sample reproduces the CoS-035 headline cell exactly, but is not byte-identical to those files.
- Market no-vig coverage in pick_log is partial (about 62% of legs).

Files: this note and `research/dabble_tracking/PROPOSAL_CoS-038_less_side_bias.json`. Scratch scripts and rebuilt data: `/workspace/cos038/`.
