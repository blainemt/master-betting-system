# Analysis Review Checklist (standing)

Owner: Analysis Manager (The Auditor). Applies to every betting analysis, post-mortem, backtest, or proposed rule change before it is reported to Blaine or goes live.
Blaine's rule (Dec 30 2026, 10:20 PM PT): every analysis gets an independent manager review before it is reported or goes live; gaps the manager finds get fixed first.
Company hierarchy (Dec 30 2026, 10:21 PM PT): managers check each analysis or change, directors check each area, VPs check strategy, the board reviews the whole system. Each level can send work back. See research/org/ORG_CHART.md.

Verdicts: **PASS** / **PASS WITH FIXES** / **FAIL**. A FAIL or an open must-fix blocks reporting as final and blocks any live change.

Review file naming: `research/review/REVIEW_<YYYY-MM-DD>_<analysis>.md`.

## 1. Data integrity
- [ ] Source files named, with row counts and snapshot time (ledgers get appended; state which version was used).
- [ ] Dedup rule stated and correct (e.g. one row per (market_ticker, side); say whether first placement, latest grade, or file order wins).
- [ ] Correct outcome field (`outcome`/`result` in {hit, miss}); voids, pushes, unfinalized and cash-outs handled explicitly.
- [ ] Market-price / sharp-price legs are not counted as model legs. Check `model_source`, `prob_source`, and legs where model_p equals the ask.
- [ ] Sample sizes (n, misses, games, dates) given for every rate.
- [ ] Date ranges stated, in PT, with the time basis (placement time vs slate date vs game date).
- [ ] Timestamp formats normalized (offsets, `Z`, ` PT` suffix) before ordering or period splits.
- [ ] Headline numbers in the report match the report's own saved outputs.

## 2. Leakage
- [ ] Holdout Dec 28 2026 - Feb 25 2027 untouched for selection, tuning, or threshold choice. Describing holdout results is allowed only if labeled descriptive and not used to pick rules.
- [ ] Walk-forward only: every prediction uses only earlier data. Fitted parameters, weights and penalties chosen without looking at the evaluation window, or the choice is disclosed.
- [ ] No look-ahead features: closing lines, post-placement or post-tip quotes, in-game injury updates, final box scores, OT/blowout flags used as if known pregame.
- [ ] Post-game fields (expiration_value, margin, OT) used only to explain outcomes, never as predictors.

## 3. Statistics
- [ ] Confidence intervals on every headline rate (Wilson) and on differences (game-cluster bootstrap, since legs in one game are correlated).
- [ ] Every tested variant logged in a multiple-testing ledger, with BH-FDR at alpha 0.05 (or stated alternative).
- [ ] Base rates given (what does the comparison group hit?).
- [ ] Simpson's paradox / mix-shift check whenever a rate changes over time or between groups.
- [ ] Correlated legs (same game, same player, stacked rungs) not treated as independent; effective n reported.
- [ ] Variance vs skill separated: compare against the market-implied rate (ask) and against earlier slates; one hot slate is not a trend.
- [ ] Selection effects disclosed when a threshold is picked because it looked best on the same data.

## 4. Sports causality (Blaine, Dec 30 10:16 PM PT)
- [ ] Every market or Kalshi-price pattern is paired with the real game factors that drove outcomes: box score, minutes, blowouts/benching, fouls/foul trouble, injuries/DNPs, pace, OT, refs, matchups and defender assignments, role changes.
- [ ] "We were X points above Kalshi" is treated as a clue, not an explanation; the sports reason the market was right or wrong is stated.
- [ ] Causes are turned into pregame features that are knowable before tip.

## 5. Full 2x2 (Blaine, Dec 30 10:17 PM PT)
- [ ] Legs taken and hit: why.
- [ ] Legs taken and missed: why.
- [ ] Legs not taken that would have hit: lost edge; which filter cost it.
- [ ] Legs not taken that would have missed: confirms which filters work.
- [ ] Each cell explained with sports reasons, not only prices.

## 6. Niche overlooked factors (Blaine, Dec 30 10:18 PM PT)
- [ ] Searched for small or big overlooked factors (e.g. a long defender contesting a shooter's threes), using matchup/tracking data where available.
- [ ] Ideas framed as ideas unless verified; predictable ones proposed as pregame features.

## 7. Extrapolation
- [ ] Findings carried across all six sports: NBA, NFL, NHL, NCAAB, NCAAF, MLB.
- [ ] System blind spots considered (data never pulled, markets with no model, model-run to placement gaps).

## 8. Widening-first (Blaine, Dec 30 9:51 PM PT)
- [ ] Prefer fixes, re-pricing and new model coverage over vetoes that shrink the pool.
- [ ] Pool size reported next to every hit rate (kept n, kept %, legs added).
- [ ] Any narrowing is justified, quantified, and shown to beat a re-pricing alternative.

## 9. Blaine's rules respected
- [ ] Our own model's thesis decides; never blindly follow Kalshi prices. Market price may be a feature or a sanity check, not the probability.
- [ ] Side-first: side chosen on the main line, alt taken in that direction, weighted by conviction.
- [ ] 85% per-leg floor on forward-recalibrated model_p and ask; model_p >= ask + fee; asks capped at 0.95.
- [ ] `*PROT` always on for player props.
- [ ] NCAAB allowed (and NCAAF if the model is up to par).
- [ ] One line per player+stat.
- [ ] Plain dollars, no bets placed by research.

## 10. Recommendations
- [ ] Each recommendation is actionable, with an owner lane and expected impact (pp, legs, dollars).
- [ ] Prioritized; says what to do before the next ladder.

## 11. Shadow vs live
- [ ] Clearly states what is shadow-only and what is live.
- [ ] Checks the actual code path: a rule described as shadow must not be wired default-ON in the placer, and vice versa.
- [ ] Promotion criteria pre-registered (forward shadow slates, n, CI).

## Reviewer output required
1. Verdict.
2. Verified claims (re-computed by the reviewer) vs unverified claims.
3. Errors found, marking any that change a conclusion or a live rule.
4. Missing considerations against sections 1-11.
5. Prioritized fix list: must-fix before live vs nice-to-have.
