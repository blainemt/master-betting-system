# Round 017 — do NHL assists NO legs hit less often than their asks, vs NBA points / NBA threes / NHL points NO at the same price?
Paper only. Prereg: PREREG.md, committed 523d0e6c6 before scoring (rules unchanged). Code: fetch_quotes.py (Kalshi public settled markets + 1-min candlesticks, ESPN scheduled starts), run_r017.py (builds rows_exposed.csv), run_r017_fast.py (scoring; results.txt, results.json), check_fast_vs_pandas.py.

## Counterargument first
- **All EXPOSED.** Oct 9 – Dec 14 2026 regular season, 66 dates, 851 games. Dec 15 onward is held out and was not scored (Dec 15 is the night that produced the idea).
- **Every family's NO legs hit a bit below the ask in this window.** NBA threes −2.59pp, NHL points −1.55pp, NBA points −1.17pp, 2+ assists −1.65pp, 1+ assists −0.56pp. Most of that gap is the bid-ask spread: vs mid, NBA points +0.01, NHL points +0.05, 2+ assists −0.22, 1+ assists +0.80. So "hit less than the ask" is true for assists, but it is also true for the comparison families.
- **Implementation note.** The preregistered pandas bootstrap (run_r017.py) was too slow: after 27 min of CPU it had not finished, so it was stopped. run_r017_fast.py computes the same statistics with a numpy cluster bootstrap (4,000 reps, seed 17, multinomial cluster counts). check_fast_vs_pandas.py ran both on the 1+ and 2+ assists y−ask at B=1000: the CI ends agree within 0.1pp (Monte Carlo noise). Point estimates are identical.
- Price is the NO ask from the last 1-min candle at or before tip − 5 min. Quotes are fresh: median age about 1 min, and only 0.0–0.3% are more than 3 h old, by family. Dropping the stale ones barely moves D.

## Sample
83,744 settled markets before Dec 15 (KXNHLAST 17,296; KXNHLPTS 22,555; KXNBAPTS 20,802; KXNBA3PT 23,091), all regular season and final. Dropped: 2,297 scalar/other settlements, 4,000 with no pre-tip candle (mostly markets opened after tip), 2,010 with no NO offer. 75,437 legs remain. The sample is **not small**: in the primary window, 1+ assists has 7,282 legs / 470 games and 2+ assists has 4,856 legs / 467 games.

## Primary window: NO ask 0.60–0.97 (46,803 legs)
| family | legs/games | hit | NO ask | y−ask pp (game CI) | y−ask pp (date CI) | y−mid pp (game CI) |
|---|---|---|---|---|---|---|
| NHL assists 1+ NO | 7,282/470 | .724 | .729 | −0.56 [−1.82, +0.65] | −0.56 [−1.73, +0.63] | +0.80 [−0.46, +2.01] |
| NHL assists 2+ NO | 4,856/467 | .901 | .918 | −1.65 [−2.61, −0.72] | −1.65 [−2.77, −0.53] | −0.22 [−1.19, +0.69] |
| NHL assists 3+ NO | 278/192 | .932 | .954 | −2.24 [−5.44, +0.67] | −2.24 [−5.23, +0.39] | −0.95 [−4.15, +1.91] |
| NBA points NO | 9,744/381 | .806 | .818 | −1.17 [−2.01, −0.33] | −1.17 [−2.02, −0.34] | +0.01 [−0.82, +0.86] |
| NBA threes NO | 10,253/381 | .803 | .829 | −2.59 [−3.52, −1.70] | −2.59 [−3.65, −1.49] | −1.05 [−1.95, −0.15] |
| NHL points NO | 14,390/470 | .810 | .826 | −1.55 [−2.54, −0.60] | −1.55 [−2.50, −0.60] | +0.05 [−0.91, +1.01] |

Same-price D (assists minus comparison, comparison reweighted to the assists price mix):
| comparison | D 1+ assists (game CI) | date CI | D 2+ assists (game CI) | date CI |
|---|---|---|---|---|
| pooled NBA pts + NBA 3PT + NHL pts | **+0.69 [−0.46, +1.80]** | +0.69 [−0.46, +1.82] | **+0.54 [−0.36, +1.42]** | +0.54 [−0.50, +1.58] |
| NBA points | +0.20 [−1.57, +1.89] | +0.20 [−1.52, +2.02] | −0.22 [−1.47, +1.01] | −0.22 [−1.55, +1.03] |
| NBA threes | +1.18 [−0.57, +2.95] | +1.18 [−0.65, +3.07] | +1.51 [+0.25, +2.81] | +1.51 [−0.03, +3.07] |
| NHL points | +0.71 [−0.44, +1.81] | +0.71 [−0.43, +1.81] | +0.24 [−0.60, +1.05] | +0.24 [−0.69, +1.18] |
Sensitivities, pooled: 1+ mid +0.78 [−0.37, +1.88], fresh +0.67 [−0.48, +1.78]. 2+ mid +0.25 [−0.64, +1.12], fresh +0.57 [−0.34, +1.45].

## Secondary window: NO ask 0.80–0.97 (descriptive)
- 1+ assists NO, 1,255 legs / 362 games: y−ask −3.58 [−6.34, −1.01] (y−mid −0.50). D vs pooled −1.71 [−4.55, +0.92] (date [−4.03, +0.85]). The sign flips from the primary window, and the CI spans 0.
- 2+ assists NO, 4,729 legs: y−ask −1.69 [−2.62, −0.79]. D vs pooled +0.54 [−0.35, +1.41].
- **Watch item, not preregistered:** 1+ assists NO priced .92–.97 hit 76.8% against an ask of 94.3% (−17.5pp, 155 legs / 51 games). These books are wide: mean spread 20.5c, and the mid is .840, so vs mid the gap is −7.9pp. One game (WSH@SEA, Dec 10) supplies 22 of the legs and 10 of the misses. Only 8 legs have a spread of 5c or less, and all 8 hit. A 1+ assists NO priced that high is usually a wide, thin book, not a safe leg. Treat this as a lead for a later round, not a finding.

## Verdict (preregistered rule)
- **H1, NHL 1+ assists NO: FALSIFIED.** D vs pooled = +0.69pp, game CI [−0.46, +1.80]. The lower bound is above −1.0pp, so a shortfall bigger than 1pp vs the comparison families is ruled out. Its own y−ask is −0.56 [−1.82, +0.65], about at the ask.
- **H2, NHL 2+ assists NO: FALSIFIED.** D vs pooled = +0.54pp, game CI [−0.36, +1.42]. The lower bound is above −1.0pp. Its own y−ask is −1.65 [−2.61, −0.72], below the ask, but no worse than NBA threes NO (−2.59) or NHL points NO (−1.55) in the same window, and about at the mid (−0.22).
- Neither is SUPPORTED. At the same price, NHL assists NO legs did not hit less often than NBA points, NBA threes, or NHL points NO legs over the season. The Dec 15 losses on Schaefer 2+ and Eklund 1+ look like one night, not a season-wide assists weakness. Caveat: the secondary .80–.97 window leans negative for 1+ assists (−1.71, CI spans 0), driven partly by the wide-book .92–.97 cell.

## Ticket building
No change from this round. The evidence does not support dropping NHL assists NO legs as a class. One caution stands on price quality, not on the market: avoid 1+ assists NO legs whose NO ask is .92+ but whose book is wide, because there the ask overstates the chance. Any rule waits for the held-out check.

## Exposed vs held-out
Exposed: 75,437 legs (primary window 46,803). Held-out: 0 scored. Frozen forward held-out: Dec 15–21, same code. To score it, pull the settled markets and candles for those dates, then re-run. Promotions: 0.

VERDICT_SUMMARY: NHL assists NO vs same-price NBA points/NBA threes/NHL points NO (exposed, Oct 9–Dec 14, full Kalshi universe): H1 1+ assists D +0.69pp [−0.46, +1.80] game / [−0.46, +1.82] date (7,282 legs/470 games), own y−ask −0.56 [−1.82, +0.65]; H2 2+ assists D +0.54pp [−0.36, +1.42] game / [−0.50, +1.58] date (4,856 legs/467 games), own y−ask −1.65 [−2.61, −0.72] but y−mid −0.22; both FALSIFIED by rule (no >1pp shortfall vs comparisons); secondary .80–.97: 1+ D −1.71 [−4.55, +0.92], with 1+ assists .92–.97 at −17.5pp on wide books (155 legs, watch); quotes fresh (<0.3% >3h stale); no ticket change; held-out frozen Dec 15–21; confidence: moderate
