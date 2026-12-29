# Round 032 PREREG — refit Kalshi combo markup on real fills with a same-player overlap term next to the round-025 concentration fit; re-price 2-game NHL stacks and 3-game 1000x if the term matters (paper)
Written Dec 16 2026 ~1:17 AM PT, before any markup fit including a same-player term is run. Coverage check run first (prep032.py, no fit): the 236 round-021 fills were rebuilt with identical M and leg counts; 34 of 236 fills have >= 1 repeated player (404 excess legs, max 34 in one fill); pairs correlate 0.76 with max-legs-in-one-game and 0.43 with legs. **0 of the 236 fills (and 0 combos in the file) contain the same NHL player with both a PTS and an AST leg**, the pair type that makes up the paper stacks. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Dec 15 and the frozen round-028 rule not scored. Blaine's 500x/1000x targets are ideas being tested, not rules.

## Data (read-only)
data/real_kalshi_combos.jsonl (fills and placer-recorded leg asks; M = fill price ex-fee / product of leg asks, round-021 method, same 236 fills, M in [0.5, 5]). round_021/combos_markup.csv only to confirm the rebuild. Paper ticket files on disk: round_030/tickets.csv (G2 = random 2-game NHL stacks, main seed 30), round_031/tickets.csv (G3@1000, G2@500, main seed 31). No other DBs opened.

## Definitions
- **pairs** = Σ (legs on a player − 1) over players with >= 2 legs in the fill (excess legs on repeated players; any sport, any series, including multiple rungs of one series). Player = the ticker's player code within its game code. Player-prop series only.
- maxgame = most legs from one game; hasNHL = any NHL leg.
- pairshare = pairs / legs (secondary).

## Fit
OLS of log M on [1, legs, maxgame, hasNHL, pairs] (primary), and [1, legs, maxgame, hasNHL, pairshare] (secondary). Date-clustered bootstrap 2,000, seed 3232. Report coefficients with 95% CI, and compare with the round-025 fit refit on the same 236 fills (should reproduce 0.099 + 0.0063 legs + 0.0156 maxgame + 0.098 hasNHL).
Also: median M for fills with pairs vs without, overall and within maxgame bands (<10, 10–19, 20+).
Call on the pairs coefficient: MATTERS if CI lower > 0 (more overlap costs more); CHEAPER if CI upper < 0; else NO CLEAR EFFECT. If MATTERS or CHEAPER, re-price; otherwise re-price only as sensitivity with the point estimate and its CI bounds.
Extrapolation check: report the pairs count in the paper tickets against the range in fills, and whether any fill resembles a 2-game NHL stack with many PTS+AST pairs.

## Re-pricing (if run)
For each paper ticket: log M_new = fitted intercept + b·legs + c·maxgame + d·hasNHL + e·pairs_ticket, where pairs_ticket = number of players with both a PTS and an AST leg (round_031 npairs). Payout = min(1 / (Π asks · M_new), 1000). Report R_adj = hits / Σ(1/payout) with date-clustered CI for G2 at 250x/500x/1000x and G3@1000x, next to round-021 and round-025-concentration pricing.

## Not a promotion
Exposed only. No live ticket change regardless of result.
