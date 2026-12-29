# Exp 11 — IDEA-2026-11-29-32: under-side favourite tilt (PAPER ONLY)

Script `exp11_idea32_under.py` → `exp11_idea32_results.json`. Every number below is copied from that JSON.

## Verdict: KILL for all sports pooled (moderate–high confidence). NFL is an unresolved cell (low confidence): it can only go to a forward test.

**Strongest counterargument first.** The pooled kill depends on the paper-trial universe. That universe is alt-line heavy: main lines contribute almost no favourites ≥ .70 (183 under, 4 over at .70–.80). It is also capped at asks ≤ .90, so the "75%+" band is really about .75–.89. On top of that, half the clusters are NBA nights.
- The book panel (a different universe, the .50–.70 band) does show a real under-minus-over gap that holds out of sample.
- NFL inside our own data shows a large under edge: late .50–.70 is +8.97 pts at the raw ask, with game CI [+2.6, +15.2] and night CI [+3.2, +18.7].
- So "the under tilt is dead" holds only for Kalshi alt-line props at .70+ in pooled form. It is not shown for NFL or for main lines.

## Universe (same as Exp 10)
- Paper-trial `leg_grades`, PROP markets with both sides quoted and YES graded, Nov 6–27: **n = 25,805**.
- 15,161 favourites on the under side, 10,644 on the over side.
- Mapping yes↔More (over) and no↔Less (under) has **0 mismatches**.
- De-vig: p = ask/(yes_ask + no_ask). The favourite is the side with p ≥ .5.
- **Nov 28 leg grades do not exist yet.** The folder has only grades.json, candidates and forecasts, so the last graded day is Nov 27.
- Chronological split: early is ≤ Nov 20; late is Nov 21–27.
- CIs come from a game-clustered bootstrap (2,000 draws); night-clustered CIs are shown where noted.
- The under-minus-over contrast resamples games jointly.

## All sports, full window (hit − price, in pts)
| de-vig band | under-fav vs raw ask | under-fav vs de-vig | over-fav vs raw ask | under − over (at ask) |
|---|---|---|---|---|
| .50–.70 | −1.10 [−2.69, +0.47] | +0.49 | −2.55 [−4.38, −0.79] | +1.45 [−1.58, +4.40] |
| .70–.80 (n=4,029 under) | −0.55 [−2.06, +0.95] | +1.80 [+0.28, +3.30] | −2.37 [−4.11, −0.75] | +1.82 [−0.82, +4.33] |
| .70–.85 | −0.61 [−1.96, +0.66] | +1.75 [+0.38, +3.03] | −2.44 | +1.83 [−0.55, +4.03] |
| .75+ | −0.98 [−2.17, +0.12] | +1.25 [+0.06, +2.34] | −2.02 | +1.04 [−1.14, +3.06] |
| .80+ | −0.68 | +1.46 [+0.12, +2.69] | −2.29 | +1.61 [−0.81, +4.03] |

How to read the table:
- Under-favourites beat the de-vig price but not the raw ask.
- The half-spread (vig) is about 1.2–1.6 pts.
- Over-favourites lose to the ask by about 2–2.5 pts, with CIs that exclude zero.
- Under minus over is about +1 to +1.8 pts in every band, but every CI crosses zero.

## Pre-registered test: late half, under-favourite at the raw ask
| band | n | hit − ask | game CI | night CI | half-spread |
|---|---|---|---|---|---|
| .50–.70 | 2,567 | −1.11 | [−3.71, +1.48] | [−3.53, +0.57] | 1.30 |
| .70–.80 | 1,573 | +0.17 | [−2.65, +2.77] | [−2.26, +2.64] | — |
| .70–.85 | 2,611 | −0.30 | [−2.53, +1.95] | [−2.32, +1.81] | 1.42 |
| .80+ | 1,837 | −0.56 | [−2.60, +1.47] | [−2.82, +1.25] | 1.23 |

- The success bar (≥ +1 pt over the raw ask with CI > 0, late half) **fails in every pooled band**.
- The kill condition (under-favourites at the raw ask within the half-spread of zero) **is met in every pooled band**.

## By sport
- **NBA:** under and over are about the same. Under − over at the ask: .50–.70 is +0.17; .75+ is −0.20 [−2.38, +2.03]. Late .70–.80 under: −0.19 [−3.68, +2.89], n=1,155.
- **NHL:** under .75+ is +2.22 vs de-vig [+0.18, +4.26] but −0.16 vs the ask [−2.22, +1.89] (n=1,235). Only 22 over-favourites are at .70–.80, so no contrast is possible.
- **NFL** (14 games: 5 early, 9 late):
  - Under .50–.70 at the ask: +7.59 [+0.53, +13.39], n=468.
  - Late under .50–.70: **+8.97, game CI [+2.6, +15.2], night CI [+3.2, +18.7], n=287 from 9 games**.
  - Late .70–.80: +3.15, game CI [−3.96, +10.06].
  - Over-favourites run about −10 to −13 pts.
  - Under − over at .50–.70: +20.9 [+4.7, +34.6].
  - This is the same data that gave Exp 8's "NFL NO above ask", so it is not an independent confirmation. Nine games and about 4 nights is too few clusters to trust.
- **NFL TOTAL game lines:** n=206, and every CI is huge (e.g. under .50–.70 +12.0 [−15.2, +31.2]). Uninformative.

## Ideas Bot replications (recomputed, not copied)
**Book panel** (research/book_evolution/data/props_panel.parquet, using Exp 10's definition):
- Method: last snapshot ≤ commence; multiplicative de-vig per book; mean across books; pushes dropped; favourite = consensus p ≥ .5.
- .50–.70 band:
  - train under +2.21 [+1.66, +2.80], n=38,439
  - train over −1.61 [−2.23, −0.97], n=34,414
  - holdout under +2.21 [+1.46, +2.99], n=27,190
  - holdout over −0.98 [−1.83, −0.12], n=15,613
  - **All replicate.**
- My Exp 10 write-up did not say these were the .50–.70 band; this is now clarified.
- At .70–.80 the book panel has no evidence: train under +0.86 [−1.94, +3.69] (n=899); holdout under −0.10 [−5.13, +4.66] (n=342); holdout over n=2.

**Real legs, NO side at .70–.85:**
- n=327, hit .7920 vs ask .7935, game CI [−5.29, +4.67]. **Replicates** (a flat result).
- These are model-picked legs, so they are not a clean test.

**IDEA-28 prereg CSV** (ask distribution only, **not graded**):
- 141 legs, all NO.
- 5 below .70, 103 at .70–.85, 33 at ≥ .85.
- Min .62, max .88.

## Effect on real bet construction
**None.** Do not add an under tilt.
- The only live signal is NFL props, and that can only be checked forward.
- The IDEA-28 prereg (all NO legs) is the natural forward check once it is allowed to be scored. It is not a clean test, because its legs are model-picked.
