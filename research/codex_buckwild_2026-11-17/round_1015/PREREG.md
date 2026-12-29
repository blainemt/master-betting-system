# Round 1015 protocol — protect the real-price comparison

Paper only. Fix this plan in a local commit before the implementation test. No new economic cohort is opened. The priority real-price hypothesis is R790's NCAAB positive-margin forecast versus captured Kalshi spread asks; its original outcome embargo is Dec 3 noon PT and all complete-finality and rules gates still apply. Do not inspect its outcomes or sealed membership. The college lane already has at least two unscored frozen cohorts.

## Coach's candidate drills

1. A small-college short rotation may alter late win-margin tails against captured alt-spread asks; R790's precommitted 0.8-times-moneyline heuristic is testable only when released.
2. Endgame foul asymmetry may change college over/under tail probabilities conditional on a close moneyline; requires separately frozen forecasts, synchronous native asks and full settlement.
3. A late scratch may reprice the first-half spread before the full-game spread; use timestamped independent news and matched pregame books, not a price-only causal claim.
4. A neutral-floor underdog may have different first-half and full-game pace effects; freeze venue identity and game-specific forecasts before price and outcome.
5. A favorite's blowout rotation may depress its own alt spread while raising the opponent's second-half total; actual maker payout and independently calibrated joint are required.
6. Same-game player ticker suffixes may overcount physical games, causing the real-ticket model-versus-price Brier report to manufacture certainty; test and fix the fail-closed behavior without touching outcomes.
7. Settlement differences for nonparticipants or stat corrections may defeat a seemingly positive cross-market payoff; authenticate contract-specific rules and paired finality first.

## Fixed work

Formally report open R929 and R790 as WAITING. The highest-value released implementation drill is candidate 6: apply R1014's already-proposed Brier guard to `scripts/real_kalshi_leg_loader.py` only if the patch applies cleanly and the source guard remains in place. Suppress unvalidated physical-game counts and game-cluster confidence intervals for nonempty Brier comparisons; preserve Brier point estimates, input filtering, empty-result behavior, and the mixed-source guard. Add a small standalone test with entirely fictional rows to check same-game different player identifiers, one shared key, distinct games, missing identifiers, and empty input. Compare numeric point estimates to direct arithmetic; verify formatter tolerates missing interval; verify the source guard still refuses mixed-source ingestion without accessing it. Run the existing R1014 fictional fixtures and narrowly relevant existing loader tests, if available. Never call the loader's real inputs or query outcomes. If integration fails, report failure, do not force through.

This is not a new market score, a historical replay, a candidate model, a fix to all loader uncertainty paths, or grounds for promotion. R790's embargo and all other named seals and protected pools remain in force. Keep old scoreboard metrics explicitly exposed and incomplete; recorded ask plus fee proxy is not verified execution. Long-ticket joint probability, fill haircut and payout-implied chance remain unknown absent evidence; gross breakeven 750x = 0.133333%, 1000x = 0.100000% before costs. Record any round-built tickets separately from unknown day-wide counts. No portfolio APIs, bets, orders, RFQs, venue tickets, push, deletion or protected-service edits. Preserve others' staged and unstaged changes. Compress only our own completed bulky derived files, if any, without deleting originals.
