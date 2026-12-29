# Pre-registration: NCAAB altitude-host total OVER, forward watch

Registered 2026-12-10 09:09 PST (PT). Frozen constants: `phase4_ncaab_alt_frozen.json` (sha256 `04e5be3bf419647f1374e3039d25b6bdb7b2f60ba4435d0756b1b51b1ba17116`). Scorer: `p4_ncaab_alt_forward.py` → `phase4_ncaab_alt_forward.json`.
**This rule is fixed now and will not be changed.** Any later change is a new, separately labelled test and cannot be counted as this one.

## Hypothesis (one, pre-registered)
NCAAB full-game totals go OVER more often than the de-vigged closing line implies when the **home team is one of the 15 altitude hosts** and the game is not at a neutral site.

## The 15 altitude host teams (ESPN `home_display` names, from `p4_sched.NCAAB_ALT`)
1. Air Force Falcons
2. BYU Cougars
3. Colorado Buffaloes
4. Colorado State Rams
5. Denver Pioneers
6. Idaho State Bengals
7. New Mexico Lobos
8. Northern Arizona Lumberjacks
9. Northern Colorado Bears
10. Southern Utah Thunderbirds
11. Utah State Aggies
12. Utah Utes
13. Utah Valley Wolverines
14. Weber State Wildcats
15. Wyoming Cowboys

## Market and close
- Market: NCAAB men's full-game total, OVER side, at the closing total line.
- Close source: `data/cbb/closing_lines.parquet`, one row per game, lowest `priority` wins (0 DraftKings, 1 ESPN BET, then Caesars and others). Both over and under odds must be present.
- De-vig: `p_close_over = imp(over_odds) / (imp(over_odds) + imp(under_odds))` with American-odds implied probability.
- Results: `data/cbb/games.parquet`, `final == True`; pushes (total points equal the line) are excluded.
- Date: PT calendar date of `start_utc`.

## Forward window
Only games with **PT date >= 2026-12-10**. Discovery data (all graded totals before Dec 10) is not forward evidence.

## Statistics
1. **S1 (primary):** mean(over_hit − p_close_over) over forward altitude-host games, bootstrap 95% CI over games (4000 draws, seed 11).
2. **S2 (secondary, Brier of the fixed adjustment):** Brier(p_adj) − Brier(p_B1), same games and bootstrap. Frozen ridge-logistic coefficients (l2 = 1, fitted on 18638 graded totals, 686 altitude-host games, 2023-11-06 to 2026-12-09):
   - B1: logit(p_B1) = 0.000148 + 0.494453 · logit(p_close_over)
   - Adjusted: logit(p_adj) = -0.01048 + 0.49682 · logit(p_close_over) + 0.290551 · 1[altitude host game]
   - No refit, ever.

## Evaluation rule
- **Minimum:** at least 150 settled forward altitude-host games AND at least 25 distinct PT game dates. Interim looks are descriptive only.
- **Single confirmatory look:** when the minimum is reached. If it is not reached by 2027-03-31, the look is taken then, and if the minimum is still unmet the result is INCONCLUSIVE.
- **FORWARD PASS:** S1 CI lower bound > 0 AND S2 CI upper bound < 0.
- **FORWARD FAIL:** S1 CI upper bound <= 0, OR S2 CI lower bound >= 0.
- **Otherwise:** INCONCLUSIVE.
- **Bettable:** never on this test alone. A forward pass makes it a candidate only. It is bettable only if it also beats our own Kalshi prices on the same games: mean(over_hit − Kalshi OVER ask) > 0 with bootstrap 95% CI lower bound > 0 on at least 30 games that have a usable Kalshi ask. If no Kalshi asks exist, it is not bettable. (As of registration, `pick_log` has no NCAAB rows, so no Kalshi NCAAB total prices are wired into the scorer.)
- Multiplicity: a single hypothesis, so no Holm correction; no other factor is added to this watch.

## Discovery evidence (post-hoc, not forward)
686 altitude-host games before Dec 10: S1 = +0.0700, 95% CI [+0.0317, +0.1066]. It was one of 82 phase 4 tests (Holm 1.00), and it is the reason this watch exists. Per-team numbers are in the frozen JSON.

## Running it
`nice python3 research/matchup_features/p4_ncaab_alt_forward.py` is idempotent (it recomputes from source and checks the frozen-file hash). Output: `phase4_ncaab_alt_forward.json`.
First run (Dec 10 9:09 AM PT): 0 settled forward altitude-host games; 164 scheduled altitude-host games from Dec 10 onward (2 on Dec 10: Idaho State vs Cal State Fullerton, Northern Arizona vs Nelson). Verdict PENDING.
