# PREREG: NFL prop alt-floor pricing, frozen-fit 2026 holdout (Scout #191 / #192) — written Fri Dec 4 2026, before any scoring
Paper only. Read-only on live code and data (snapshots.db and master.db opened `mode=ro`; no daemon touched; nothing pushed). Commit this file BEFORE scoring.
Source claims: research/scout/FINDINGS.md #191, #192; research/web_scout/scout191_nfl_alt.py, scout192_nfl_yds_bucket.py (+ .out.txt). Both were exploratory, fit 2023-24, scored on 2025, and the rules in #192 (bucketed r, minus 3 pp, "no floors within 10 yds") were chosen after looking at 2025, so 2025 is NOT an independent test of them. Only 2026 is.

## 0. What I already know before writing this (no outcome-vs-model comparison on 2026 has been run)
- data/engine/quotes_nfl.pkl is the stored form of odds_hist.db prop_lines for NFL (11 US books, 2023-25, near-close median lead about 9 min). odds_hist.db stops at 2025; the pkl is the fit source.
- 2026 holdout supply (coverage counts only): snapshots.db line_snapshot has NFL Pinnacle receptions / reception_yds / rush_yds on 58 events and Bovada on 54 (two-sided over/under). Kalshi ladders (kalshi_ladder_snapshot, source "Kalshi ladders") cover 73 NFL events: KXNFLREC, KXNFLRECYDS, rush yards, pass yards. Box scores data/raw/nfl_week_2026.csv hold weeks 1-12. Expected usable games about 50-58, which is BELOW the 100 games Scout #191 asked for. The verdict will say so and carry CI widths; a "too thin" family cannot be called FIT.
- scripts/daily_plan.py (live) prices ONLY NFL receptions (market PROP:player_receptions): mu = scripts.fit_nfl_floor_diagnostic.reception_mean (prior 8 same-team games within 365 d, targets x Beta(7,3) catch rate), p = engine.floor_cal.probability('nfl','receptions',k,mu) (NB r=8 plus a walk-forward Platt for k in 1..3; floors 4-5 and all yardage are not stack-eligible). engine/book_floor.py SIZES has no NFL entry, so Book-NB is None for NFL and the 50/50 blend collapses to the floor_cal p ("model (no book line)"). Live NFL yardage is not priced at all. So "live arm" = floor_cal p, receptions only, k in {1,2,3}.
- Training labels in quotes_nfl.pkl come only from players who have a box-score row (100% match to nflverse for 2025; actual==0 occurs in 6-11% of rows). Players who were scratched are not in the training set. The 2026 test uses the same rule (primary) so it is like for like; the scratch/void question is a separate sensitivity (S-DNP below).

## 1. Training data and frozen fits (2023-25; nothing from 2026)
- Table: per (gid, pid, market) from quotes_nfl.pkl rows with modal==True: line (single value per key, verified), actual, p = mean p_over_nv over modal-line book rows. Keep actual notna, 0.02 < p < 0.98, actual >= 0. Markets: player_receptions, player_reception_yds, player_rush_yds. Every modal line is x.5 (checked: 0 integers).
- mu solving (Scout's definition): P(X >= floor(line)+1) under the arm's distribution = p, solved for mean mu given the arm's dispersion; discard if solver fails (|err| > 1e-3).
- REPRODUCTION GATE (validation, not holdout): refit on 2023-24, score 2025 with my code. Must reproduce Scout's NB r (receptions 17.0, rec yards 1.09, rush 1.46; bucketed r per Scout #192) within 3% relative and 2025 p-band gaps within 0.5 pp, else REPORT flags a replication failure and the 2026 table is labelled "unreproduced Scout arm".
- FINAL FROZEN FITS (the ones scored on 2026) use 2023-25 and are written to fits.json before any 2026 outcome is joined.

## 2. Arms (all see only the main line and its no-vig over probability)
| id | family | definition |
|---|---|---|
| REC_NB | receptions | single pooled NB, r by MLE on train (Scout #191) |
| LIVE | receptions | live daily_plan p for k in {1,2,3}: floor_cal.probability('nfl','receptions',k,mu) with prior-only reception_mean from nfl_week 2020-26 rows with kickoff before the game. Needs no book line. Not computable for k>=4 or yardage (not stack-eligible, floor_cal returns None); not reported there |
| Y_POOL | yards (rec, rush separately) | single pooled NB r by MLE (Scout #191 reference arm, expected wrong-shaped) |
| Y_BUCK | yards | NB with r per main-line bucket, edges [0,30),[30,45),[45,60),[60,80),[80,inf) for both markets, per-bucket MLE (Scout #192). A bucket with <150 train rows borrows the next-lower bucket's r (documented in fits.json) |
| Y_SKEW | yards | gamma or lognormal keyed on main-line bucket. Both fit per bucket on 2023-24 (discretized: P(thr-.5 <= Y < thr+.5), zero mass P(Y<.5)), the one with lower pooled 2025 log loss on p in [.70,.999) legs is chosen, then refit on 2023-25 and frozen. P(X>=thr) = P(Y >= thr-.5). Mean solved from main line and p |
| Y_BUCK-3 | yards | Y_BUCK p minus 0.03, floored at 0 (Scout's rule) |

Decisions that cannot be revisited after scoring: no arm is refit on 2026; no new arm is added to the verdict table; any extra look is labelled post hoc.

## 3. 2026 holdout construction
- Games: event_snapshot (league nfl) event_id -> nflverse game_id by (kickoff date ET, home abbr, away abbr) with abbreviation aliases (WSH/WAS, LA/LAR, JAC/JAX). Keep only games with final scores in nfl_games.csv and box rows in nfl_week_2026.csv. Unmapped events are counted and listed.
- Quotes: line_snapshot, source in (Pinnacle, Bovada), market in PROP:player_receptions, PROP:player_reception_yds, PROP:player_rush_yds, selection over/under. Per (event, book, player_norm, market): the latest fetched_at strictly before start_utc at which BOTH sides exist at the same fetched_at and line; no-vig = proportional (implied over / sum). Line must be x.5. Modal line across the books present (ties: p closest to .5, then lower line); p = mean of the books at that line. n_books and lead minutes (start - fetched_at) are recorded. No news-slot filtering: the latest paired snapshot wins.
- Primary uses every player with >=1 book. Sensitivity S-2BOOK: both books present at the same line only. Sensitivity S-LEAD: lead <= 90 min (training lead was ~9 min; 2026 slots are T-6h/T-2h/T-60m/T-15m/T-3m plus news slots).
- Actuals: nflverse game_id + norm_name(player_display_name) + team in {home, away}. Unmatched players are dropped in the primary (as in training). S-DNP: players unmatched in the game but matched to the same team in any other 2026 week are set to actual 0 (void/scratch counted as a miss, the Kalshi-loss case). The matched/unmatched counts are reported.
- Synthetic floor legs (Scout's definition): thr = floor(line)+1-off, off in {1,2,3,4} receptions, {5,10,...,40} yards, thr>=1; y = actual>=thr; keep model p in [.70,.999). One leg per (player-game, off).
- Kalshi rung legs: kalshi_ladder_snapshot, league nfl, market in the three above, latest snapshot per ticker with fetched_at < start_utc, yes_ask in (0,1) not null; thr = int(threshold). Rung is joined to the quote anchor by (event_id, norm_name, market). Gap between book snapshot and Kalshi snapshot is recorded. Rungs priced by arm p from the anchor (LIVE needs no anchor).
- Pass filter for return legs (governing floor rule): min(arm p, ask) >= .80 AND ask >= .825.
- Fee-adjusted return per contract: R = y - ask - 0.07*ask*(1-ask). Also ROI = sum R / sum ask.

## 4. Metrics (fixed)
- gap = hit - mean p on legs with arm p >= .80 (negative = overconfident), pooled and by p band [.80,.85),[.85,.90),[.90,.95),[.95,1), by distance below main (off), by main-line bucket (yards: the Y_BUCK edges; receptions: <3.5, 4.5-5.5, >=6.5; fixed now), and by player-game cluster counts (n, n_games, n_players).
- Brier and log loss per arm on legs p in [.70,.999), and paired difference vs REC_NB / Y_POOL.
- Kalshi ask: on rung legs with ask >= .80, hit - ask and paired Brier / log-loss difference (arm p vs ask as the probability), plus the pass-filter return.
- Bootstrap: resample GAMES (cluster=gid), B=2000, seed 20261203, percentile 95% CI. Two-sided p for gap=0 is 2*min(share<=0, share>=0), floored at 1/(B+1).

## 5. Holm families (within this round)
- F1 calibration: pooled p>=.80 gap on the synthetic grid for 10 cells: REC_NB, LIVE (k<=3), and for each of rec-yards and rush-yards: Y_POOL, Y_BUCK, Y_SKEW, Y_BUCK-3. Two-sided bootstrap p, Holm over 10.
- F2 returns: for each family x arm with >=30 pass-filter rung legs, one-sided H0 mean R <= 0 (share of draws with mean R* <= 0), Holm over all cells that qualify. Cells below 30 legs are listed as TOO THIN, not tested.
- Everything else (bands, distances, S-*) is descriptive and not Holm-adjusted.

## 6. Decision rules (fixed)
Per leg family, using its best-justified arm (REC_NB or LIVE for receptions; the arm with the smallest |gap| in F1 among Y_* is NOT allowed to be picked after the fact: the verdict reports every arm and calls a family FIT only if the pre-named Scout arm passes):
- FIT for ~80% floors: games >= 40 AND pooled p>=.80 point gap >= -1.5 pp AND game-clustered lower bound >= -4 pp AND no distance cell with n >= 40 legs and gap < -6 pp. The haircut to apply = max(0, -gap) rounded up to the next 0.5 pp, and the CI-implied worst case (-lower bound) is also stated.
- UNFIT: point gap < -2 pp with CI upper < 0, or point gap < -4 pp.
- Otherwise INCONCLUSIVE (the n is too small to decide), with the CI width stated.
- Scout #191 kill rule (receptions): 2026 p>=.80 misses by > 2 pp with CI excluding 0 and n >= 100 games. If games < 100 the rule is "not evaluable", never "passed".
- Scout #192 yardage rule: Y_BUCK-3 is acceptable only if, in every main-line bucket with n >= 40, the gap lies within 1.5 pp of 0. Cells under 40 are listed as unscored.
- "An arm beats the ask": F2 cell significant after Holm (one-sided, mean fee-adjusted R > 0) AND point ROI > 0. I expect NO (Kalshi NFL asks carry book information; arms use the same book line as input). If nothing qualifies the REPORT says so plainly.
- Confidence statement in the verdict follows n_games: < 60 games caps at moderate-low, < 100 games never "high".

## 7. Known threats (stated before scoring)
1. Covariate shift: training consensus is up to 10 US books; 2026 is Pinnacle (sharp, wide spread, fewer 'soft' prices) and Bovada only. Training lead ~9 min; 2026 lead can be hours (scratch and news risk).
2. Scout's 2025 rules were selected on 2025, so any shrinkage toward them is optimistic on 2025 and unaddressed in 2026 except by this holdout.
3. Synthetic floors are not what the Kalshi ladder offers; the rung table is the closer test but n is smaller. Rung asks are the latest pre-tip ladder snapshot, not necessarily simultaneous with the book snapshot.
4. Selection: legs priced on the sub-set of players with a box score row. Scratches inflate training hit rates relative to live exposure (S-DNP quantifies it).
5. Same-game legs are correlated; clusters are games, which is the right level but with ~50 games CI widths are wide.
