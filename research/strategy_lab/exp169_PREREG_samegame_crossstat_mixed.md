# Exp 169 PREREG: same-player cross-stat pairs, mixed-side k-subsets and grid concentration (Blindspots pass 57, extends Exp 163)
Written Dec 3 2026 (box clock, see file mtime), BEFORE any pair/subset joint outcome or any ticket-concentration number was computed. Paper/offline, read-only. Script exp169_samegame_crossstat_mixed.py is written after this file is hashed (hash in exp169_PREREG_SHA256.txt). Only leg counts, pair counts and marginal ask/hit levels were looked at to size the universes.

## Universes
research/mass_search/data/k_legs.parquet, league nba, model_p >= .80, y in {0,1}. Player code = ticker part 3; stat series = ticker part 0 (KXNBAPTS = PTS, KXNBA3PT = 3PT, KXNBAREB = REB). Game = k_legs `game`.
- YES universe = Exp 163's: side yes, Nov 6-27 2026 (1,426 legs, 125 games). Ask = YES ask.
- NO universe (new, defined here): side no, same filters, Nov 6-27 (3,558 legs, 125 games). In k_legs the NO-leg `ask` is the NO-side price (marginals: mean ask .841, mean hit .822, mean model .854). Exp 157 v2 rule is for receipts only.
- Windows: primary Nov 6-27 (early Nov 6-16, late Nov 17-27, by leg day); Nov 28-29 barred, computed, show-only, never used. IDEA-56 fields printed on every verdict: date_min, date_max, n_days, n_games (n_days < 14 = TOO SHORT; halves are 7 and 10 days and are flagged).
- h_hat = pooled hit rate by ask bucket (edges [0, .70, .80, .85, .90, 1.01)), leave-one-game-out, computed separately inside each side's primary universe (same convention as Exp 163).

## Statistic (all parts)
Per game: J_g = mean over that game's pairs/subsets of prod(y); H_g = mean prod(h_hat); A_g = mean prod(ask). R_h = sum_g J_g / sum_g H_g (PRIMARY: pure dependence); R_a = sum_g J_g / sum_g A_g (descriptive; includes calibration miss). Games equal weight. 95% CI = game-clustered bootstrap, B = 4000, seed 169, percentile.
Labels: NEAR-INDEPENDENT if CI lies inside [0.75, 1.25] (Exp 163 rule, checked first); else direction = DEPENDENT-POS if CI lo > 1; DEPENDENT-NEG if CI hi < 1; else CONTAINS-1. Separate flags: TOO_THIN_WIDTH if the CI reaches outside [0.75, 1.25] ("wider than +-25%"); TOO THIN if n_games < 20. An edge or pricing claim needs the same sign early and late and a primary CI that excludes 1 AND is not TOO_THIN_WIDTH; halves are descriptive.

## (a) Same-player cross-stat pairs (4 counted tests)
All pairs of legs in the same game with the same player code, different stat series, both legs on the same side, both in the universe, EXACT enumeration (every rung pair), game-equal weight. Player-games (not pairs) are the effective sample: counts are printed.
Cells: YES (PTS, 3PT): 64 pairs / 64 player-games / 45 games; YES (PTS, REB): 81 / 81 / 63; NO (PTS, 3PT): 691 / 596 / 123; NO (PTS, REB): 552 / 494 / 122 (counts looked at before this spec; no outcomes). Expected sign: positive (a 3 is points; rebounds follow minutes).

## (b) Mixed-side k-subsets inside one game (3 counted tests)
k = 2, 4, 6, with k/2 YES legs from the YES universe and k/2 NO legs from the NO universe, all legs on distinct player codes (a player appears at most once in a subset, so no same-player cross-side legs). Per eligible game CAP = 300 draws, seed 169: choose k/2 distinct YES players uniformly, then k/2 distinct NO players uniformly among NO players not already chosen; one leg uniformly per chosen player; a draw with too few NO candidates is discarded. A game is eligible if it has >= 20 valid draws. h_hat uses each leg's own side's bucket rates. Seed-1169 re-draw checks Monte-Carlo noise. Descriptive (uncounted): same-side NO-only distinct-player k = 2, 4, 6 on the NO universe for contrast. Expected sign: negative (blowout / minutes shocks push overs and unders opposite ways).
Games eligible by k: reported before verdicts.

## (c) Grid concentration (descriptive, uncounted)
Tickets: research/live_snipe/dec03_hp/placed_*.json present at run time (file list printed), legs deduped by (ticker, side). "Grid tickets" = tags starting G, H, I or J (the 20-cell grid builder family). Secondary sets (descriptive): all Dec 3 placed tickets; Dec 2 dec02_hp forced tickets (deduped by leg set). Per ticket: leg count per (sport, game) vector n_tg; top game = argmax (ties listed); share_top = max n_tg / n_t.
- Number of tickets sharing each top game; number of tickets with share_top >= 0.5.
- N_eff_game = 1 / sum_g W_g^2, W_g = pooled leg share in game g across the set (effective number of games the set is spread over).
- N_eff_eig = (sum lambda)^2 / sum lambda^2 over eigenvalues of the ticket x ticket Gram matrix C = V V^T, V = rows n_t. / ||n_t||_2 (cosine similarity of game-exposure vectors). Identical tickets give 1; orthogonal tickets give T. Also N_eff_eig with the NBA-only game vectors.
- Also: the share of legs in the single most common top game, and a stake-weighted N_eff_game using stake_allin (or stake) per ticket if present.
Both N_eff are reported; no hypothesis is tested; the readout is a count.

## Counting
Counted tests: (a) 4 + (b) 3 = 7 -> non-grid m 263 -> 270. (c), halves, barred window, same-side NO contrast, R_a, seed re-draw are descriptive and uncounted. Grid m unchanged.
Nothing here is a pricing edge: this measures outcome dependence of hit rates only. It does not observe what any maker pays for a same-game mixed-side stack.
