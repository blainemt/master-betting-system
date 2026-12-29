# Round 033 PREREG — does the same-game concentration charge on real combo fills depend on side? Split max-legs-in-one-game into NO and YES legs, keep the pairs term; re-price NHL all-NO stacks if the all-NO charge differs (paper)
Written Dec 16 2026 ~1:20 AM PT, before any fit with side-split terms. Coverage check run first (prep033.py, no fit): 236 round-021 fills rebuilt with identical M; the most-loaded game is all NO in 61 fills, all YES in 103, mixed in 71; 1 fill has unknown-side legs in its most-loaded game. Max NO legs in the most-loaded game 23; max YES 31. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Dec 15 and the frozen round-028 rule not scored. Blaine's 500x/1000x targets are ideas being tested, not rules.

## Data (read-only)
data/real_kalshi_combos.jsonl (same 236 fills, round-021 M); round_031/tickets.csv for paper stacks (G2@250/500/1000, G3@1000). No other DBs opened.

## Definitions
- maxgame = legs in the fill's most-loaded game; maxg_no / maxg_yes = NO / YES legs in THAT game (unknown-side legs counted in neither). pairs = excess legs on repeated players (round 032).
- Secondary: maxNO_any = most NO legs in any one game; maxYES_any = most YES legs in any one game.

## Fits (OLS of log M; date-clustered bootstrap 2,000, seed 3333)
- F0 (round 032): 1 + legs + maxgame + hasNHL + pairs.
- **F1 (primary): 1 + legs + maxg_no + maxg_yes + hasNHL + pairs.**
- F2 (secondary): 1 + legs + maxNO_any + maxYES_any + hasNHL + pairs.
Calls:
- SIDE DIFFERS if the 95% CI of (coef maxg_no − coef maxg_yes) excludes 0; otherwise NO SIDE DIFFERENCE.
- Also report whether coef maxg_no differs from F0's maxgame coefficient (descriptive).
Re-price if SIDE DIFFERS, or if coef maxg_no's CI excludes F0's maxgame point estimate; otherwise re-price as sensitivity only.

## Re-pricing
Paper tickets are all NO, so maxg_no = maxgame and maxg_yes = 0. log M = F1 intercept + legs·legs + maxg_no·maxgame + hasNHL·1 + pairs·npairs. Payout = min(1/(Π asks · M), 1000). R_adj with date-clustered CI for G2 250x/500x/1000x and G3@1000x, next to round-021, round-025 concentration and round-032 pairs pricing. Sensitivity: F1 coefficient CI bounds.

## Comparison log
G3@1000x − G2@500x paired $1 P&L (both built, and per attempt with unbuilt = $0) under round-021, round-025, round-032 and F1 markups (round 031 seed 31 tickets).

## Not a promotion
Exposed only. No live ticket change regardless of result.
