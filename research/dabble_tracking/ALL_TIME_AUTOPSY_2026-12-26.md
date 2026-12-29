# All-time Dabble 16-leg autopsy — Dec 26, 2026

Written Dec 26, 2026, about 5:30 PM PT. Scope: every Dabble slip file under `research/dabble_tracking/`, plus the grade ledgers, `results_ledger.csv`, `picks_log.jsonl`, `reconciliations/`, and the CoS-035 / CoS-038 proposals.

Standing rule respected throughout: **every Dabble slip is exactly 16 legs.** Nothing below proposes a shorter slip.

No protected database was opened. `grade_dabble.py` was not run, because it opens `data/master.db`. Ungraded completed slips were graded from public ESPN box scores.

## 1. What was counted

- `slips/` holds 118 JSON files. 117 have legs. `2026-12-23_capture_blocker.json` has none (public feed returned Cloudflare 403).
- 106 files are 16-leg slips. 11 files are not 16 legs (20, 14, 20, 18, 15, 5, 11, 8, 12, 6, and 8 legs). Those 11 are reported only as history and are not a recommendation.
- The 106 sixteen-leg files include revisions, superseded drafts, and held variants. The primary cohort is **final16: 65 slips**, one decision slip per build where later revisions exist (delivered, entered, or the final held version). The other 41 sixteen-leg files are **revision16**.
- Of the 65 final slips, **61 are fully settled**. The 4 Dec 26 finals (`1255`, `1506_A`, `1506_B`, `1506_C`) are still open. As of the ESPN pull around 5:12 PM PT, only a few early Dec 26 legs had settled: `1255` 2 wins of 2 settled, `0947` 1 win and 1 loss of 2 settled, `1029` 2 wins of 2 settled. Dec 26 is not graded as complete.
- Newly graded from ESPN because the ledgers had not settled them: Dec 16 `1101` (superseded, 9/16), Dec 17 `1103` 14/16, `1405` 11/16, `1408` 11/16, `1523` 11/16, `nbaalt_1424` 11/16, and the 8-leg `nbaalt_1419` 4/8.
- Four settled final slips have a few legs that never resolved (missing box evidence) or voided: Oct 30 `slip2` (1 void DNP), Nov 11 `model_1100` (1 unresolved), Nov 26 `spec_1103` (3 unresolved), Nov 30 `1058` (2 unresolved). Their hit counts are wins only, so those slips are slightly understated. Dropping them changes the average from 10.82 to 10.91.

Leg rows assembled: 1,833. Results: 1,080 wins, 603 losses, 138 pending, 9 unresolved, 3 voids.

## 2. All-time slip record

### Final 16-leg slips, 61 settled

| Result | Slips |
|---|---:|
| 16/16 | 1 |
| 15/16 | 5 |
| 14/16 | 6 |
| 13/16 | 5 |
| 12 or fewer | 44 |

- Average legs hit: **10.82 / 16**. Median 11.
- Hit distribution: 4:1, 6:2, 7:5, 8:4, 9:8, 10:8, 11:7, 12:9, 13:5, 14:6, 15:5, 16:1.
- Only **6 of 61** reached 15 or 16. Only **17 of 61** reached 13 or better, the first hedge tier that can return the stake on the standard table.
- Leg hit rate, counting each appearance: **662 / 971 = 68.2%** (95% CI 65.2–71.0).
- Unique settled legs (same player/market/side/line/date counted once): **619 / 898 = 68.9%**.

The one perfect slip is `2026-11-22_allsport16_best_1059` (16/16, average market probability 0.883, all Less).

### All 106 sixteen-leg files, 97 settled

- 16/16: 1. 15/16: 5. 14/16: 7. 13/16: 12. 12 or fewer: 72.
- Average legs hit: **10.39 / 16**.
- Leg hit rate: **1,013 / 1,547 = 65.5%**. Unique settled legs across all slips: **806 / 1,217 = 66.2%**.

### Entered slips (`results_ledger.csv`)

12 entered rows, all Dec 8, Dec 10, and Dec 11. None won. One pushed (Dec 8, 5 misses, stake returned). The other 11 lost. Stakes sum to $22.23; recorded profit is **-$17.41**. Misses ranged from 3 to 8. Best entered result was 13/16.

### By era, final settled slips

| Era | Slips | Avg hits / 16 | 16/16 | 15/16 | 14/16 | Unique leg hit rate | Avg market prob |
|---|---:|---:|---:|---:|---:|---|---:|
| Oct 21–Nov 6 | 19 | 9.47 | 0 | 0 | 2 | 154/252 = 61.1% | mostly unrecorded |
| Nov 10–Nov 27 | 17 | **12.94** | 1 | 5 | 3 | **218/266 = 82.0%** | 0.786 |
| Nov 28–Dec 11 | 19 | 10.16 | 0 | 0 | 0 | 182/286 = 63.6% | 0.634 |
| Dec 16–Dec 25 | 6 | 11.17 | 0 | 0 | 1 | 65/94 = 69.1% | **0.556** |

Nov 10–27 is the only stretch that worked. 10 of those 17 slips hit 13 or more. From Nov 28 on, no final slip reached 15, and only one reached 14 (Dec 25 `alt_1131`, 14/16).

Standard 16-pick hedge table applied to the settled final slips (illustrative, and **not** adjusted for shield multipliers, which were often 0.5–0.6x on the good slips): era 1 averages 2.97x gross per $1, era 2 averages 666x, era 3 averages 2.08x, era 4 averages 4.25x. Almost all of the all-time table return comes from the Nov 10–27 stretch. Shield legs pay less than the standard table, so era 2's dollar return was smaller than 666x, but the hit-count gap is real.

## 3. Leg hit rate by sport, market, side, and line type

Unique settled legs on final 16-leg slips.

### Sport

| Sport | Hit rate |
|---|---|
| NBA | 284/439 = 64.7% |
| NHL | 251/353 = 71.1% |
| NFL | 79/101 = 78.2% |
| CFB | 5/5 = 100% |

NBA is the weakest sport, and it is the largest share of recent slips.

### Side

| Side | Hit rate |
|---|---|
| Less | 488/706 = 69.1% |
| More | 131/192 = 68.2% |

Side by itself is not the failure. By sport and side:

| Sport × side | Hit rate |
|---|---|
| NBA Less | 224/351 = 63.8% |
| NBA More | 60/88 = 68.2% |
| NFL Less | 65/80 = 81.2% |
| NFL More | 14/21 = 66.7% |
| NHL Less | 194/270 = 71.9% |
| NHL More | 57/83 = 68.7% |

NBA Less is weaker than NBA More, but that is a market mix effect (threes Less, assists Less, points Less), not a reason to ban Less. The best historical legs were Less.

### Market × side (unique final legs, n ≥ 6)

| Market | Hit rate | Notes |
|---|---|---|
| NHL goals Less | 30/31 = 96.8% | used Nov 13–15; standing exclusion from Nov 25 |
| NFL sacks Less | 26/27 = 96.3% | used through Nov 23; needs exact-side app evidence |
| NBA double-double Less | 55/66 = 83.3% | used Nov 15–25; still on the Dec 8 public feed |
| NBA triple-double Less | 5/6 = 83.3% | small sample |
| NFL anytime TD Less | 10/12 = 83.3% | small sample; NFL props later excluded by CoS-028 |
| NHL assists Less | 74/92 = 80.4% | 0.5 line later type-excluded Dec 3 because the app did not offer Less |
| NBA threes Less | 78/130 = 60.0% | largest weak market |
| NHL shots on goal Less | 52/79 = 65.8% | |
| NHL points Less | 37/65 = 56.9% | |
| NBA assists Less | 34/61 = 55.7% | |
| NBA points Less | 12/22 = 54.5% | |
| NBA points More | 5/10 = 50.0% | |
| NBA threes More | 22/35 = 62.9% | |
| NBA rebounds Less | 21/33 = 63.6% | |

From Nov 28 through Dec 25, unique final legs hit **247/380 = 65.0%**. The biggest recent buckets were NHL shots on goal Less 33/55 = 60.0%, NHL assists Less 38/51 = 74.5%, NBA threes Less 32/48 = 66.7%, NHL points More 24/37 = 64.9%, NHL points Less 19/32 = 59.4%, NBA threes More 19/30 = 63.3%. Zero rare-event Less legs (double-double, triple-double, sacks, goals) appear on final slips from Nov 27 onward, and zero final-slip legs from Nov 27 onward have market no-vig of 80% or higher.

### Line type

Multiplier coverage is incomplete. 593 of 898 unique final legs have no recorded multiplier, mostly early slips. Among legs with a recorded or inferred multiplier:

| Line type | Hit rate | Avg market prob |
|---|---|---|
| Deep shield ≤ 0.65x | 94/113 = 83.2% | ~0.77 |
| Shield 0.7–0.85x | 52/80 = 65.0% | ~0.58 |
| Light shield 0.9x | 12/23 = 52.2% | ~0.54 |
| Standard 1.0x | 35/60 = 58.3% | ~0.50 |
| Boost > 1.0x | 6/13 = 46.2% | ~0.43 |
| Multiplier unknown | 409/593 = 69.0% | ~0.71 |
| Explicit lowered-More alt (Dec 17 `nbaalt_1424` only) | 11/16 = 68.8% | model avg ~0.69 |

By exact multiplier:

| Multiplier | Hit rate |
|---|---|
| 0.5x | 50/60 = 83.3% |
| 0.6x | 52/61 = 85.2% |
| 0.7x | 25/43 = 58.1% |
| 0.8x | 30/45 = 66.7% |
| 0.9x | 12/23 = 52.2% |
| 1.0x | 35/60 = 58.3% |

The discounted 0.5x and 0.6x shields are the high-hit legs. The 0.7x–1.0x legs that recent builders prefer for payout are close to coin flips. A lowered More alt line is not automatically safe: Dec 17 `nbaalt_1424` went 11/16, and its estimated all-hit payout was only about 2.6x.

Dec 25 `main_1131`, all 1.0x, went 9/16 with average market probability 0.495. Dec 16 `1531`, mostly 0.8x, went 10/16 with average market probability 0.568. Dec 26 finals are all 0.8x with average `p_est` about 0.55–0.56 and are still open.

## 4. Calibration

Unique settled final legs.

**Slip ranking probability `p_est`** (covered 583 of 898): predicted 69.2%, actual 71.7%, **+2.5 pp**. Not badly overconfident overall.

| p_est bucket | n | Predicted | Actual | Gap |
|---|---:|---:|---:|---:|
| < 0.55 | 90 | 50.8% | 61.1% | +10.3 pp |
| 0.55–0.60 | 83 | 57.4% | 63.9% | +6.4 pp |
| 0.60–0.65 | 99 | 62.8% | 68.7% | +5.8 pp |
| 0.65–0.70 | 77 | 66.9% | 58.4% | −8.4 pp |
| 0.70–0.75 | 30 | 73.2% | 73.3% | +0.1 pp |
| 0.75–0.80 | 59 | 77.6% | 76.3% | −1.4 pp |
| 0.80–0.85 | 26 | 82.0% | 88.5% | +6.5 pp |
| 0.85–0.90 | 48 | 88.0% | 85.4% | −2.6 pp |
| 0.90+ | 71 | 91.3% | 93.0% | +1.6 pp |

**Market no-vig** (covered 618): predicted 68.5%, actual 71.2%, +2.7 pp. Market 0.80+ hit **129/143 = 90.2%**. Market 0.85+ hit **107/119 = 89.9%**. Market favorite ≥ 65% hit **252/321 = 78.5%**. Market 55–65% hit 127/195 = 65.1%. Market 50–55% hit 56/90 = 62.2%. Market underdog < 50% hit 5/12 = 41.7%.

**Raw `model_p`** (covered 701): predicted 67.7%, actual 65.2%, −2.5 pp overall. Above 0.70 the raw model is overconfident by about 8 pp:

| model_p bucket | n | Predicted | Actual | Gap |
|---|---:|---:|---:|---:|
| 0.70–0.75 | 62 | 72.5% | 64.5% | −8.0 pp |
| 0.75–0.80 | 51 | 77.1% | 68.6% | −8.5 pp |
| 0.80–0.85 | 41 | 82.3% | 73.2% | −9.2 pp |
| 0.85–0.90 | 19 | 87.3% | 78.9% | −8.3 pp |
| 0.90+ | 48 | 92.9% | 85.4% | −7.4 pp |

So the model overestimates when it is used raw and claims 70%+. The probability the slips actually ranked on, `p_est`, is roughly calibrated. The slips failed because they selected legs whose calibrated probability was about 55–65%, not because `p_est` said 85% and the legs hit 65%.

## 5. Sharp-book agreement

Sharp-book fields are sparse: 74 settled leg rows, 48 unique, almost all from Nov 10 plus a few from Nov 15. Sharp ≥ 65% is 4/4. That is too small to support a sharp-book rule.

Using Dabble's own no-vig as the consensus proxy:

- Market favorite ≥ 65%: 252/321 = 78.5%.
- Model at least 8 pp above the market: **30/52 = 57.7%**.
- Model within 8 pp of the market: 259/380 = 68.2%.
- Picked side with market < 55% but model higher: 39/68 = 57.4%.

Disagreement legs lose. The Dec 26 checklist already hard-excludes model − market ≥ 15 pp. That threshold is too loose; the damage shows up by 8 pp, and more importantly recent slips were filled with market probabilities near 55% even when model and market agreed.

## 6. Structural math of a 16-leg slip

Independent-leg illustration. Real slips are correlated within a game, so these are guides, not forecasts.

| True avg leg hit rate | P(16/16) | P(≥ 15) | P(≥ 14) | Expected hits |
|---|---:|---:|---:|---:|
| 55% | 0.007% | 0.10% | 0.66% | 8.80 |
| 60% | 0.028% | 0.33% | 1.83% | 9.60 |
| 68.2% (all-time final legs) | 0.219% | 1.85% | 7.57% | 10.91 |
| 82.1% (Nov 10–27 legs) | 4.26% | 19.1% | 43.4% | 13.14 |
| 85% | 7.43% | 28.4% | 56.1% | 13.60 |
| 90% | 18.53% | 51.5% | 78.9% | 14.40 |
| 90.2% (market ≥ 80% legs) | 19.20% | 52.6% | 79.8% | 14.43 |

Observed average 10.82/16 matches a ~68% leg rate. The only good era, 12.94/16, matches a ~82% leg rate.

### Payout when stacking 16 legs

Estimator used on later slips: hedge base 7,000x × product of leg multipliers. Shield payouts are not strictly multiplicative, so treat these as estimates. Standard all-standard 16/16 is listed as 7,000x in the estimator and 10,000x on the public hedge table.

| All 16 legs at | Product | Est. all-hit | Est. 15/16 |
|---|---:|---:|---:|
| 0.5x | 0.0000153 | 0.11x | 0.003x |
| 0.6x | 0.000282 | 1.97x | 0.05x |
| 0.7x | 0.00332 | 23.3x | 0.58x |
| 0.8x | 0.0281 | 197x | 4.93x |
| 0.9x | 0.185 | 1,297x | 32.4x |
| 1.0x | 1 | 7,000x | 175x |

Mixes, same estimator:

| Mix | Est. all-hit | Est. 15/16 |
|---|---:|---:|
| 8 × 0.6x + 8 × 0.8x | 19.7x | 0.49x |
| 6 × 0.6x + 10 × 0.8x | 35.1x | 0.88x |
| 4 × 0.5x + 12 × 0.8x | 30.1x | 0.75x |
| 8 × 0.7x + 8 × 0.8x | 67.7x | 1.69x |
| 8 × 0.5x + 8 × 1.0x | 27.3x | 0.68x |

This is the bind. The legs that actually hit (0.5x/0.6x deep shields, often rare-event Less) crush the all-16 payout if all 16 are shields. The legs that preserve a ~200x all-hit estimate (sixteen 0.8x) have historically hit only about 67%, and the Dec 16–25 pool averaged 55.6% market probability. Sixteen standard 1.0x mainlines keep the full payout but hit about 58%.

A pure return to sixteen 0.5x legs would raise hit rate and can make a perfect slip pay less than the stake under the multiplicative estimate (Dec 8 A estimated all-hit 0.46x; Dec 10 Thompson estimated 0.19x). The overhaul therefore cannot be "stack only 0.5x" and cannot be "prefer 0.8x". It has to rank by true hit probability first, then keep the payout from collapsing by mixing in the highest-probability legs that are not deep shields, and by using the app's actual betslip multiplier rather than assuming every shield multiplies.

## 7. Were CoS-035 and CoS-038 applied?

**No. Both stayed proposal-only, and neither changed a slip rule.**

- **CoS-035 (overconfidence shrink).** Header: "PROPOSAL ONLY — no slip rule changed." Grok Bot decided on Dec 16, 2026 at 9:16 AM PT to keep it paper only: do not change ranking, do not cap at 0.65, do not adopt `cal_blend_v1` until a forward check on graded legs after Dec 10 passes. The Dec 16 `1531` slip note says CoS-035 stays paper-only and ranking is unchanged from the Dec 11 pipeline. No later commit adopts it. The forward check was never closed as a pass. Dec 11, the first out-of-sample night cited in CoS-038, went the wrong way for the shrink story.
- **CoS-038 (Less-side bias).** Closed as proposal only. Chief-of-staff ledger, Dec 16 2:45 PM PT: CoS-038 closed; no change to Less weighting. The Less gap was on raw `model_p` (−4.5 pp, CI includes zero) and was not supported on `p_est`.

Leaving them unapplied is not the main reason slips struggled. `p_est` is roughly calibrated, and Less vs More is 69.1% vs 68.2%. Applying a blanket Less penalty would have removed the best historical legs. Applying a raw-model shrink would not have raised the market probability of the legs being selected. The useful related rule is the disagreement gate, not a side ban.

## 8. Root causes, ranked

1. **Leg probability collapsed after Nov 27.** Final slips went from an 82.0% unique-leg hit rate and ~0.79 average market probability (Nov 10–27) to 63.6% and ~0.63 (Nov 28–Dec 11), then 69.1% and **0.556** (Dec 16–25). At 55–68% per leg, a 16-leg slip expects about 9–11 hits and almost never reaches 15 or 16. All-time, only 1 of 61 settled final slips went 16/16.

2. **The high-probability rare-event Less pool disappeared from the slips.** NBA double-double Less 83.3%, NHL goals Less 96.8%, NFL sacks Less 96.3%, NHL assists Less 80.4%. Those markets built the only successful era. Afterward: NHL goals Less was excluded by standing order on Nov 25; NHL assists Less 0.5 was type-excluded on Dec 3 because the app did not offer that side; NFL props were later excluded by CoS-028; double-double Less was still on the Dec 8 public feed (9 Less sides, mostly 0.5x shields) but was not used. Later builders restricted themselves to main lines priced near 55–65%.

3. **Payout-aware ranking and the 0.8x–1.0x preference selected weaker legs.** Dec 10 ranked by probability × payout. Dec 16 `1531` maximized log(`p_est`) + log(multiplier) with `p_est` ≥ 0.55 and recorded `legs_ge80_p_est: 0`. Dec 25 `1056` used `p_est` ≥ 0.53. Dec 26 `1506_A` is a "0.8x-only pool" with `count_p_est_ge_80: 0` and estimated all-hit 197x. The Dec 26 checklist prefers 0.8x–1.0x and limits 0.5x–0.6x because those shields collapse the payout. That protects the multiplier and gives up the hit rate. Recorded 0.8x legs hit 66.7%; 0.5x and 0.6x hit 83–85%.

4. **Weak markets kept filling the 16.** NBA threes Less (60.0% all-time, 57.2% by appearance), NBA assists Less (55.7%), NBA points (about 50–55%), NHL points Less (56.9%), NHL shots on goal Less (65.8%). These are near-coinflip props. They are not rescued by being Less or More.

5. **Model-vs-market disagreement and raw-model overconfidence added misses, but they are secondary.** Legs where the model was ≥ 8 pp above the market hit 57.7%. Raw `model_p` above 0.70 overstates by about 8 pp. `p_est` itself is not the broken number. Injury voids are rare (3 voids in the assembled legs) and are not a top all-time cause, though minutes, injury, and goalie gates still belong in the builder.

Concentration is not automatically bad. Settled final slips whose most common sport-market-side covered 9–16 legs averaged 11.62 hits, versus 10.21 when the top type covered 5–8. Concentration on rare-event Less worked. Concentration on NBA threes Less did not.

## 9. Overhaul rules for @Dabble Picks

Every rule keeps the slip at **exactly 16 legs**.

1. **Probability floor before payout.** Rank legs by market no-vig / `p_est`, not by multiplier. Target market no-vig ≥ 0.80. Hard floor: do not use a leg with market no-vig < 0.70 unless fewer than 16 legs on the slate clear 0.70, and in that case fill the remaining slots with the highest remaining probabilities and mark the slip below the floor. Never drop below 16 legs. Never fill with a 55% leg because it is 0.8x.

2. **Bring back app-verified heavy-favorite rare-event Less, with the existing offer checks.**
   - NBA double-double Less and triple-double Less, when the app shows that side.
   - NFL sacks Less only with exact-side evidence that the app offers Less.
   - NHL assists Less only if the app actually offers that side. The Dec 3 type exclusion stays until a screenshot shows Less is offered.
   - NHL goals Less stays excluded unless Blaine reverses the Nov 25 standing order. Do not quietly reintroduce it.
   - NFL props stay off while CoS-028 is in force.

3. **Do not prefer 0.8x–1.0x over a higher-probability shield.** The Dec 26 preference for 0.8x–1.0x should be subordinated to the probability floor. Deep 0.5x–0.6x legs are allowed when they are the high-probability legs, but do not make all 16 of them 0.5x: sixteen 0.5x legs estimate about 0.11x on a perfect hit. After the 16 highest-probability offered legs are chosen, read the app betslip multiplier. If the estimated all-16 payout is below about 20x because of stacked deep shields, swap the lowest-probability deep shield for the highest-probability leg at 0.8x or better that still clears the probability floor. If no such replacement exists, keep the higher-probability legs and flag the payout. Do not swap a 85% shield for a 55% 0.8x leg.

4. **Ban or hard-cap weak markets unless that specific leg clears 80% market no-vig.**
   - NBA threes Less
   - NBA assists Less
   - NBA points Less and NBA points More
   - NHL points Less
   - Boosts above 1.0x
   - Standard 1.0x legs whose market no-vig is under 0.65
   NHL shots on goal Less is allowed only at market no-vig ≥ 0.75.

5. **Do not treat lowered More alt lines as safe.** Dec 17 `nbaalt_1424` went 11/16 and estimated only about 2.6x. Use a lowered alt only when that alt's own market probability is ≥ 0.80.

6. **Tighten the disagreement gate.** Hard-exclude a leg when `model_p` exceeds market no-vig by 8 pp or more and the market probability is under 0.75. The current 15 pp gate is too loose. Never rank on raw `model_p`.

7. **Do not apply CoS-035 as a ranking change, and do not apply CoS-038 as a Less penalty.** Both were correctly left paper-only for the question they asked. The ranking probability `p_est` is not the failure. A Less ban would cut the best historical legs.

8. **Keep injury, minutes, and goalie gates.** Exclude OUT, doubtful, and DNP-risk players. Require a minutes floor. For NHL, require confirmed goalies when the leg depends on them. These are hygiene gates. They are not the all-time root cause.

9. **Same-game correlation.** Do not stack many weak props from one game. Stacking one high-probability rare-event type across different games is allowed and is what the Nov 10–27 slips did.

10. **Grade Dec 26 only after the games finish.** Do not score today's open slips as losses or wins yet.

## 10. What to ship next

Ship rules 1–6 into the Dabble builder as selection gates, still producing exactly 16 legs:

- probability floor on market no-vig / `p_est`
- rare-event Less restored only where the app offers the side and no standing exclusion applies
- payout check after probability selection, not before
- weak-market bans
- 8 pp disagreement gate
- injury / minutes / goalie gates unchanged

Do not change slip length. Do not adopt `cal_blend_v1`. Do not penalize Less as a side.

## 11. Limits

- Multiplier and market-probability fields are missing on many early slips, so line-type and agreement stats cover a subset.
- Sharp-book prices cover 48 unique settled legs. No sharp-book conclusion is claimed.
- Shield payouts are not strictly multiplicative. Payout products above are estimator figures, not settled app returns.
- Four final slips have unresolved or void legs, so their hit counts are slightly low.
- Dec 26 slips are incomplete.
- Independence is assumed in the 16-leg power table.

## Addendum: Nov 25

Nov 25 has three settled 16-leg slips, and all three are labeled superseded, so that date had no slip in the final16 cohort. The replacement delivery, `2026-11-25_allsport16_mainlines_1114`, went 13/16, and all 16 legs were NHL assists Less. The other two Nov 25 slips also went 13/16.

Adding that one slip to the settled final cohort:

- 62 settled final slips: 16/16 still 1, 15/16 still 5, 14/16 still 6, 13/16 becomes 6, 12 or fewer stays 44.
- Average hits become **10.85 / 16** (was 10.82).
- Leg appearances become **675 / 987 = 68.4%** (was 662 / 971 = 68.2%).
- Unique legs become **632 / 914 = 69.1%** (was 619 / 898 = 68.9%).
- Nov 10–27 becomes 18 slips, average 12.94 / 16, unique legs 231/282 = 81.9%.
- NHL assists Less becomes 87/108 = 80.6%.

The root-cause ranking and the overhaul rules do not change. Nov 25 is already inside the all-106-file totals.
