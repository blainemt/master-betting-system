# Round 051 report (paper only)
Prereg 67698d454 (committed before any round 051 scoring). Ninth round under EXPONENTIAL_LOOP.md. No new builds: reuses round 049 and 050 tickets. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order. No messages. Nothing restarted.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- First-half near-zero at 2-game 50x on 6+ game slates: first-half scoring was not lower. Mean slate goals were about the same or higher in the first half (6.0–7.2 by week) than in the second (5.8–6.6). The first half is where legs busted more than their asks implied (+0.6 to +7.0 pts by week), and the second half is about 0. So the rich early asks (L24) fit better than scoring levels. A descriptive ask-shift lifts the first half from 0.31 to 0.74 (ANCH10) but lowers the second half from 2.60 to 1.46, so asks explain part of the gap, not all. Inside the first half, the few hits came on its lowest-scoring dates (Spearman −0.66).
- 4-game 1000x, all dates, random 20-draw caps: ANCH10 uncapped 1.78 [0.00, 4.17], random-cap mean 0.96, 10/20 caps above 1, Dec 12 carries 55% of hits, 0.18 without the top 2 dates. ANCH10H uncapped 2.94, random-cap mean 2.80, but Dec 12 carries 89%. 1000x stays a few-night, second-half effect.
- Quiet-slate tilt across bands: per-date R_adj falls as slate goals rise in every band with hits (Spearman −0.34 to −0.60 overall), in both halves where there are hits. Outcome check only.
- Capture: the quote-time log has no NHL assists rows at all and no NHL points rows after the Dec 13 slate. Requirements are listed in CAPTURE_REQUIREMENTS.md.

## T1 — L07 first-half near-zero, 2-game 50x on 6+ game slates
By week (ANCH10; ANCH10H in brackets):
| week | half | dates | hits | R_adj | mean slate goals | leg excess |
|---|---|---|---|---|---|---|
| Oct 19 | first | 1 | 0 | 0.00 | 6.55 | +1.6 pts |
| Oct 26 | first | 2 | 0 | 0.00 | 7.13 | +7.0 |
| Nov 2 | first | 3 | 0 | 0.00 [0, 2 dates] | 6.73 [6.83] | +4.9 |
| Nov 9 | first | 4 | 10 [6] | 0.73 [0.59] | 6.02 | +0.6 |
| Nov 16 | split | 3 | 2 [0] | 0.15 [0.00] | 7.20 | +2.7 |
| Nov 23 | second | 4 | 61 [40] | 4.33 [3.56] | 5.77 | −0.9 |
| Nov 30 | second | 5 | 38 [39] | 1.77 [2.11] | 6.11 | −0.1 |
| Dec 7 | second | 3 | 49 [50] | 3.60 [3.83] | 6.64 | +0.7 |
First-half dates by slate goals (ANCH10): Nov 10 5.14 goals, 5 hits; Nov 14 6.07, 5 hits; every other first-half date (6.36–7.45 goals) 0 hits. Spearman −0.66 (ANCH10H −0.68).
Descriptive ask-shift (prereg add-on, done after the first pass because the saved tickets don't keep the leg list; tickets rebuilt with the same seeds and identical to round 050's). Each chosen leg's ask was lowered by its date's pool excess, so the leg's implied chance matches that date's realized cash rate. This uses outcomes, so it is descriptive only.
| | raw R_adj | shifted R_adj |
|---|---|---|
| ANCH10 first half | 0.31 [0.00, 0.67] | 0.74 [0.00, 1.64] |
| ANCH10 second half | 2.60 [1.12, 4.34] | 1.46 [0.91, 2.33] |
| ANCH10H first half | 0.24 [0.00, 0.51] | 0.50 [0.00, 1.39] |
| ANCH10H second half | 2.55 [0.87, 4.62] | 1.34 [0.68, 2.32] |
Removing the date-level ask excess lifts the first half but leaves it below 1, and it cuts the second half by about 45%. The half gap shrinks from about 2.3 to about 0.7–0.8 but does not close. Rich early asks explain part of the first-half near-zero, not all of it.

Reading: the first half was not lower-scoring overall, so scoring levels alone don't explain the near-zero. The asks were rich in the first half, which makes every leg's NO price too high relative to how often it cashed, and a 45-leg ticket multiplies that. Within the first half, the quiet-slate tilt still shows. Both effects point the same way, but the half-level gap lines up with the ask excess, not with goals.

## T2 — L08 random caps, all dates, 6+ game slates
| cell | ANCH10 uncapped | random-cap mean (range) | caps > 1 | Dec 12 share | without top 2 | halves |
|---|---|---|---|---|---|---|
| 2-game 100x | 2.59 [0.58, 5.26] | 1.99 (1.26–2.88) | 20/20 | 51% | 0.99 | 0.26 / 3.59 |
| 2-game 250x | 0 hits | 0 | — | — | — | — |
| 3-game 100x | 0.96 [0.29, 1.83] | 0.80 (0.00–1.29) | 5/20 | 41% | 0.46 | 0.04 / 1.74 |
| 3-game 250x | 1.86 [0.26, 4.26] | 1.54 (0.40–3.19) | 14/20 | 56% | 0.57 | 0.10 / 3.14 |
| 3-game 500x | 3.74 [0.40, 8.02] | 3.17 (0.00–8.58) | 18/20 | 55% | 0.98 | 0.00 / 6.07 |
| 4-game 1000x | 1.78 [0.00, 4.17] | 0.96 (0.00–3.21) | 10/20 | 55% | 0.18 | 0.00 / 3.28 |
ANCH10H 4-game 1000x: uncapped 2.94 [0.00, 8.31], random-cap mean 2.80 (0.00–6.40), 18/20 caps above 1, but Dec 12 carries 89% of hits and without the top 2 dates it is 0.18.
2-game 50x is not in the round 049 tickets; round 050 covers it (second half 2.60 [1.03, 4.37]).
Reading: 2-game 100x and 3-game 500x keep point estimates above 1 under random caps, but Dec 12 carries about half the hits and removing the top 2 dates brings them to about 1. 4-game 1000x is below or near 1 under ANCH10 caps and depends on Dec 12 under ANCH10H. 50x–1000x in view: the most spread-out cell remains 2-game 50x in the second half.

## T3 — L06 per-date R_adj vs slate goals, all dates and bands (outcome check only)
| cell | all dates | first half | second half |
|---|---|---|---|
| 2-game 50x (round 050) | −0.60; low half 2.77 vs high half 0.68 | −0.66; 0.60 vs 0.00 | −0.35; 3.87 vs 1.43 |
| 2-game 100x | −0.44; 4.21 vs 0.71 | −0.41 (2 hits) | −0.30; 6.29 vs 1.44 |
| 3-game 100x | −0.44; 1.62 vs 0.29 | −0.31 (1 hit) | −0.38; 2.75 vs 0.72 |
| 3-game 250x | −0.42; 3.09 vs 0.61 | −0.31 (1 hit) | −0.38; 5.10 vs 1.19 |
| 3-game 500x | −0.34; 5.66 vs 1.82 | 0 hits | −0.28; 9.34 vs 2.85 |
| 4-game 1000x | −0.36; 3.54 vs 0.00 | 0 hits | −0.46; 6.55 vs 0.00 |
2-game 250x had 0 hits. The quiet-slate tilt holds across bands and in both halves wherever there are hits. It is an outcome: goals are known only after the games. Pregame quiet-night signals stay parked (L09).

## T4 — L27 capture requirements
See CAPTURE_REQUIREMENTS.md. In short, a held-out score needs:
- both NHL points and NHL assists
- every listed rung for every game on the slate
- a pregame snapshot near tip, with minutes to tip recorded
- ticker, player, team, game, tip and snapshot times, bids, asks, sizes and status
- at least 10 held-out slates with 6+ games
- plain files outside the protected databases
- settled results

Today the quote-time log has no NHL assists rows, and NHL points rows stop after Dec 13. Whether and how to schedule a capture is an operator decision; nothing was started or changed.

## Who missed
- 2-game 50x, first half: Nov 10 Perfetti 2+ (.96), Nov 17 Kaprizov 2+/3+ (.84, 10-goal game), LaCombe 2+ (.87, 14-goal game) and Draisaitl 2+/3+ (.85), Nov 11 Marner 2+/3+ (.94, 8 goals), Nov 10 Hoglander 1+ (.81), Iafallo and Snuggerud.
- 4-game 1000x: Nov 23 Boldy and Nick Paul, Nov 8 Zacha (.95), LaCombe, Malkin and Perfetti (.97), Dec 1 Barkov, Nov 30 Sanheim (.96).
Why: high-ask legs and high-scoring games in the first half; Nov 17 had a 10-goal and a 14-goal game.
Pregame signal: none found yet.

## Ledger changes
- L07 updated: first-half near-zero lines up with rich early asks, not lower scoring.
- L08 updated: 1000x all-dates random-cap mean 0.96 (ANCH10), Dec 12 share 55–89%.
- L06 updated: quiet-slate tilt across bands and halves (outcome).
- L27 updated: capture requirements listed; NHL assists not logged.

## Next tests (tagged)
1. L24 + L07 (rich asks, descriptive): the date-level ask-shift left a first/second-half gap of about 0.7–0.8. Repeat it with leg-level excess by rung and ask bucket instead of the date mean, to see whether the remaining gap is concentrated in particular rungs.
2. L07 (50x spread, falsification): 2-game 50x on 6+ game slates in the second half, excluding Dec 12 and Nov 23, across seeds, to confirm it stays above 1.
3. L08 (1000x): list 1000x hit dates with slate goals; if all are low-scoring, record 1000x as quiet-night only.
4. L27 (forward): when a slate-wide pregame NHL points and assists capture exists outside protected databases, score the frozen-rule proposal once.
