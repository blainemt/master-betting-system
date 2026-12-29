# Model ideas — 2026-10-29 (paper only, nothing promoted)

**New lens:** our saved-Model % history is tiny (≈4,362 rows, ~45 games), so every recent recalibration test was underpowered. But `data/odds_hist.db` holds **real sportsbook main lines for ~1,300 NBA and ~390 NHL games (2023-10 → 2026-10)** that join to box scores (99% / 98% match). That is a ~100× larger, model-independent test bed for *market structure* questions (how the book's own number should be read, how to turn a main line into alt-line probabilities). Three tests used it; one used NFL game lines (Codex).

## Test results (train 2023-24 + 2024-25, holdout 2025-26 / Oct 2026; game-clustered bootstrap 95% CIs)

### T3 — Books underprice Less at the main line (structural Under bias) ✅ real, ❌ no lift over Calibrated %
Hit rate of the Under minus the median-book no-vig Under probability (modal line, pushes excluded):

| Market | Holdout n / games | Book NV Under | Under hit | Excess, 95% CI |
|---|---:|---:|---:|---|
| NBA assists | 5,913 / 432 | 50.6% | 52.0% | +1.4pp [+0.3, +2.6] |
| NBA points | 6,591 / 432 | 50.2% | 51.2% | +1.1pp [+0.0, +2.1] |
| NBA rebounds | 6,440 / 432 | 50.8% | 52.4% | +1.6pp [+0.4, +2.7] |
| NBA threes | 5,736 / 432 | 51.7% | 53.9% | +2.3pp [+1.1, +3.5] |
| NHL points (U0.5/1.5) | 3,715 / 188 | 55.7% | 58.8% | +3.1pp [+1.3, +5.1] |
| NHL SOG | 3,055 / 188 | 50.3% | 52.0% | +1.8pp [+0.1, +3.4] |

Same sign and CI > 0 in the training seasons too. **Forward check on our own Oct 2026 saved picks** (bias fit only on pre-Oct-2026 data): applying it to the book no-vig improves book Brier, +0.0012 [+0.0001, +0.0023] (2,212 contracts / 43 games; Unders hit 61.5% vs book 58.0%). But plugging the adjusted book into `cal_blend` gives **−0.0002 [−0.0007, +0.0003]**: the current Calibrated % already absorbs the bias. Result: **not promoted.** Still, this is the cleanest evidence yet that Less is the right default side. A "Book-adj %" (book NV + market bias) is a good sanity floor for Honest %.

### T1 — Alt floors from the book's main line via a negative binomial ✅ big win vs Poisson (not yet compared with live floor_cal)
Invert the book's main-line no-vig to a mean, then price softer floors (10+/15+/20+ pts, 4+/6+/8+ reb, 2+/4+/6+ ast, 1+/2+/3+ 3PM, 1+/2+/3+ SOG). NB size r was fit on train only (pts 8, reb 12, ast 12, 3PM 8, SOG 8). NB vs Poisson holdout Brier gain:

| Market | Floor rows / games | Gain, 95% CI | Poisson 90–95% band stated→hit | NB 90–95% band stated→hit |
|---|---:|---|---|---|
| NBA points | 7,091 / 431 | +0.0080 [+0.0058, +0.0101] | 92.8 → **80.5** | 92.5 → 92.3 |
| NBA rebounds | 5,796 / 432 | +0.0021 [+0.0010, +0.0031] | 92.5 → 88.0 | 92.5 → 93.2 |
| NBA threes | 6,176 / 432 | +0.0009 [+0.0004, +0.0015] | 92.4 → 90.0 | 92.5 → 91.4 |
| NBA assists | 6,017 / 432 | +0.0004 [−0.0002, +0.0011] | 92.6 → 90.7 | 92.6 → 92.5 |
| NHL SOG | 4,464 / 188 | +0.0006 [−0.0000, +0.0012] | 92.2 → 91.4 | 92.4 → 95.7 |

NB book-anchored floors are **calibrated within ~±2pp in every 75–95% band** for pts/reb/ast (thousands of rows each). That makes them an honest, model-independent second opinion for every Kalshi soft leg. Poisson-style floor pricing (W40/W52 used Poisson projections) overstates points floors by ~12pp. **Next:** compare against live `engine/floor_cal` on the saved Kalshi soft-leg ledger before promoting.

### T2 — NHL "No goal" legs from the SOG line (for the No-goal parlay idea) ✅ well calibrated, ≈ tie with history model
P(0 goals) = NB-shots PGF with mean from the book's SOG line × prior-only shrunk shooting % (K=200 shots toward the train league rate of 9.6%). Holdout n=3,055 / 188 games, actual no-goal rate 79%:
stated 75.5→hit 76.8 (70–80%), 82.5→82.9 (80–85%), 87.2→88.2 (85–90%). Brier gain vs player goals-per-game history: +0.0004 [−0.0004, +0.0014]. Flat league rate is clearly worse. Use: honest No-goal probabilities exist and are mostly 75–88%, so a No-goal leg is roughly a "80% leg". No player lands at 90%+ unless he's a low-volume skater. Not promoted, and needs Kalshi to actually allow NO in combos.

### I3 (Codex) — NFL alt spreads/totals from the closing line
3,028 test games, walk-forward 2015–2025. Empirical residuals (key numbers kept) beat Normal for spreads, −0.00034 Brier [−0.00054, −0.00015]. Spread-size buckets add nothing. For totals, Normal ≈ empirical. Both are slightly *under*-confident in the 70–85% zone (stated 82.5 → hit ~84–85). **A modeled 80% NFL alt-spread leg needs about +10–11 points over the close, and nothing reaches 90% within +14.** See I3_SUMMARY.md. No NBA/NHL game-line history with scores was found, so NHL puck-line (+1.5) can't be backtested yet. That's a capture gap.

## Ranked idea list (new, data-grounded)
1. **Book-anchored NB floor pricer for every Kalshi soft leg** (T1). Already validated on ~29k holdout floor rows. Build `engine/book_floor.py`: Honest floor % = min(model floor, book-NB floor) or a blend. Test against live floor_cal on the soft-leg ledger and gate Kalshi legs at book-NB ≥ 80%.
2. **Odds_hist as the training set for Less calibration.** Fit per-market Less calibration of *book + bias* on ~31k contracts. Then let our model's deviation from book move the probability only when its history has earned it. This turns the 4,362-row problem into a 25k-row one.
3. **Big-gap discount from the book's structure:** cap Honest % at Book-adj % + f(gap), where f is fit on saved picks. Our +15-point gaps hit about 62%, about the book number plus bias, not the model's 80%+. Today's slip has many "big gap" rows.
4. **NHL puck-line / alt-spread capture.** Start recording NHL/NBA game lines + finals (the recorder has none historically). Then reuse I3's empirical-residual method for "Wild +1.5"-type legs.
5. **NFL alt-spread lookup** (I3) as a ready parlay leg pricer: about +10–11 points over the close for 80%.
6. **NHL No-goal pricer** (T2): wire it into the parlay builder if Kalshi accepts NO legs in combos.
7. **Correlated-leg joint pricing with the book-NB marginals.** Same-game Less legs (e.g. 4 MTL@DAL Unders) share game pace. Measure same-game Under co-hit in odds_hist (~31k contracts give real power, unlike W35/W44's 13–44 clusters).
8. **Player-level NB dispersion from odds_hist residuals:** actual vs book-implied mean, shrunk by sample size. W39 failed with a model mean; with a *book* mean the residual is cleaner.
9. **Closing line as a fast label.** For tomorrow's graded lists, score Honest % against closing no-vig (available same day, low noise) as an early-warning metric beside W/L.
10. **Minutes/TOI-shock detector for big gaps:** flag rows where the model's mean differs from the book-implied mean (T1 inversion) by more than X minutes-equivalent. That usually means stale news, not edge.

## Applied today
No research change beat the live Calibrated/Honest % out of sample, so **Dabble slip 2 uses the current Honest %**. It is frozen as `list:dabble_slip2` v1 (snapshot 408) and saved at `data/lists/dabble_top20_v2_2026-10-29.md`. The straight top 20 is unchanged from the first list. Slip 2 is the next 20 that exclude Blaine's 14 slip-1 players.

Files: i_load.py, i_tests.py, i_t3_forward.py, I_results.json, I_t3_forward.json, PROMPT_I3.md, i3_altlines.py, I3_SUMMARY.md, I3_results.json, slip2_dry.py, slip2_freeze.py.
