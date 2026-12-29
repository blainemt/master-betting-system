# PREREG: team "surprise index" (our version of the S&P/Kalshi Basketball Implied Power Index idea)

Written 2026-12-08 (PT) before any outcome-based scoring. Paper only. No live change, no daemons, DBs read-only, no push.
Idea source: Blaine via Grok Bot, 2026-12-08 (S&P Dow Jones Indices x Kalshi basketball indices press release).

## Question
Does a team's cumulative "surprise" S = sum(actual result - pregame market-implied expectation) carry information about its NEXT game
beyond the closing line? Momentum (b>0: teams that beat the market keep beating it) or mean reversion (b<0)?
Prior: NULL. Closing lines already price in team form; a new coefficient has to beat that in out-of-sample log loss.

## Data inventory (checked before this PREREG; numbers in INVENTORY.md after the fetch)
- Kalshi NBA game-winner (KXNBAGAME) prices that are STORED with price history (pm.db `pm_prices`): only 322 markets from the 2025 postseason (Apr 2025). Markets for 2025-26 and Oct 2026 exist in `pm_markets` (results only) with NO price history. `snapshots.db`/`nw.db` hold NO KXNBAGAME series for 2026-27; they hold KXNBASPREAD / KXNBATOTAL / player-prop ladders (from 2026-10-21 / 2026-11-14).
  => The regular-season game-winner test cannot be run on Kalshi prices. Kalshi-priced returns are impossible for the OOS season.
- `data/game_lines.db` NBA has only 2026-27 (339 games; DraftKings). The 2011-2021 NBA closing lines in that DB were DROPPED earlier (terms; SBR-derived) and must not be re-ingested. `odds_hist.db` holds props only. `master.db`/`snapshots.db` start 2026-10-21.
- Source used instead (deviation from the brief's list, flagged): ESPN public core API per-event `odds` (the same ESPN family the project already uses for boxes/summaries/game lines): per-sportsbook final pre-game moneyline, spread, total, with prices. Parsed compact rows only; raw JSON not kept. Seasons 2021-22 .. 2026-27 (start-year labels 2021..2026), regular season (ESPN season.type=2), completed games.
- Known weakness: number of books per game falls from ~10-15 (2021-2024) to ~1.3 (DraftKings mostly, sometimes ESPN BET) in 2025-26. ESPN's "current/close" is the last stored pregame state; timing vs tip is unverified. The comparison baseline therefore gets noisier in the OOS season, which can only make an index look MORE useful. Guard: a SINGLE-BOOK baseline sensitivity (DraftKings, else ESPN BET) must agree. Coverage found at fetch time (INVENTORY.md): 2021-23 median 10-12 books/game; 2024-25 ESPN BET only (no DraftKings); 2025-26 DraftKings (974 games) or ESPN BET; 2026-27 DraftKings.

## Definitions
- Season label = start year. Season index resets to 0 each season (no carry-over: rosters churn). 2025 = 2025-26 (OOS), 2026 = 2026-27 (forward, partial).
- Closing implied p (home win): per sportsbook, american ML -> implied probs, proportional de-vig (require overround in [1.00, 1.20]); CONSENSUS = median across eligible non-"Live" books, excluding non-book providers (accuscore, teamrankings, consensus, betegy). Games whose consensus ML favorite and spread (|spread| >= 2) point opposite ways are dropped as data errors (count in INVENTORY.md). Consensus spread (home perspective, negative = home favored) and total = median across books. Cover/over base p = mean de-vigged price over books whose line equals the consensus line; 0.5 if none.
- As-of rule: game on date d uses only games of that team with ESPN scoreboard date strictly < d. A team's index starts at 0 each season.
- Surprise per game, team perspective: W: win(1/0) - p_team_close. M: own margin - (own implied margin = -spread for home, +spread for away). T (totals): actual total - closing total (same for both teams). Games lacking a line contribute 0 to that index.
- Variants (fixed list): W_U (undecayed), W_D5/W_D10/W_D20 (state <- 0.5^(1/h) * state + x after each game; h = half-life in games), M_U, M_D10 (margin-based). For totals: T_U, T_D5, T_D10, T_D20.
- Feature: standardized (training SD) difference home minus away for W/M variants; SUM home + away for T variants (pace/scoring drift is team-symmetric).

## Targets (single model per target and variant: logit p = logit(p_base) + b*f ; intercept fixed at 0; b fit by MLE on training seasons only)
(a) home win vs consensus closing p. (b) home covers the consensus spread (pushes dropped), base = de-vigged cover price. (c) game total over vs consensus closing total (pushes dropped), base = de-vigged over price; team totals are NOT stored anywhere, so (c) is the game total (deviation). (d) player floor legs: Exp 193 / `nba_highp_recal_2026-12-04` leg panel (hist_legs.pkl 2023-24, 2024-25, 2025-26 and legs26.pkl 2026-27, p_tc >= .80, player-played only), logit p_tc + b*(index of own team - index of opponent), W/M variants only. Note (d) uses the Pinnacle/consensus-prop-derived floor legs of that panel, NOT Kalshi alt prices, because stored Kalshi alt prices with outcomes only exist for 2026-27.
- Training: seasons 2021-2024 for (a)-(c); 2023-2024 for (d). OOS test: 2025. Forward: 2026 (descriptive, partial season, b fixed from training).

## Metrics and inference
- Gain = LL(base) - LL(model) per game (positive = better than the closing p); Brier gain likewise. For (d) per-leg gain, bootstrap clusters = games.
- Game-clustered bootstrap, 2000 draws, seed 20261203, on the OOS season with b FIXED from training (does not propagate b's estimation error; training z-stat of b reported separately).
- p_i = (1 + #draws with mean gain <= 0)/2001 (one-sided: "improves on closing p"). Holm across ALL 22 primary tests: (a) 6 + (b) 6 + (c) 4 + (d) 6.
- Secondary / descriptive, NOT in the Holm family: both-teams >=10 games subset; single-book baseline sb_p (DraftKings else ESPN BET) for (a); placebo (100 within-season random relabellings of which team's index applies, W_U and W_D10, target a) to show the OOS gain expected from fitting noise; Kalshi-priced after-fee check (below).

## PASS (all required)
1. Holm-adjusted p < 0.05 and OOS mean log-loss gain > 0 (CI of the gain excludes 0 on the positive side, Holm-adjusted).
2. 2026-27 forward gain point estimate > 0 with the same training b (same sign); n is small so descriptive only.
3. (a) only: the single-book (DraftKings else ESPN BET) baseline gain > 0 as well.
Anything else = NO EDGE. A fitted b that is nominally significant in training but loses OOS is reported as NO EDGE (overfit).
## Kalshi-priced rule (only if a variant passes)
After-fee return y - ask - 0.07*ask*(1-ask) on Kalshi rungs for the favored side of the index-adjusted p vs the Kalshi ask, only where Kalshi prices are stored (KXNBASPREAD/KXNBATOTAL near tip, 2026-27, descriptive). Not run if nothing passes: nothing to price.

## What I will NOT do
No re-fitting with extra variants after seeing results; no season carry-over or shrinkage variants as primary; no live change; no re-ingest of dropped sources. Any post-hoc exploration is labelled post-hoc and excluded from the verdict.
