# PREREG Amendment 1 (2026-11-30, ~9:16 PM PT)

This amendment is written from a verified file inventory plus Ideas Bot notes, **before any scoring of the looks defined here**. The original `PREREG.md` (commit `c8dfe0fec`) may already have been used to score F1–F4; those results must not be used to choose, drop, or retune anything in this amendment. Do not use Nov 28–29 PT outcomes to fit or choose a rule. Paper only. Same hard rules as the original PREREG.

Verified claims (high confidence unless noted):

- `three_in_four` is in `data/nba_factors/team_games.pkl`: **1,937 of 7,390** team-rows equal 1; dates **2023-10-24 .. 2026-10-20**. Matches the cited count.
- `game_lines.db` `game_results` joined to NBA 2026 events: **284** games, dates 2026-10-21 .. 2026-11-29 (37 calendar dates). Matches the cited count.
- Event-level clock/foul or pace-by-lead PBP is **absent**. `data/raw/matchup_O2/pbp` is empty; `data/raw/nhl_pbp` is archived. `pbp_team.pkl` has only team-game aggregates: `max_deficit`, `secs_trail10`, `secs_lead10`, `garbage_secs`, `margin_q3`.
- `data/raw/nba_box`: 147 files, 20 UTC days **2026-11-11 .. 2026-12-01**, 20 PT days **2026-11-10 .. 2026-11-30**. **Zero** boxes in the UTC gap 2026-10-21 .. 2026-11-10. The cited “gap through Nov 10” is correct in UTC; the first PT box date is 2026-11-10 (UTC 2026-11-11 tips).
- `research/mass_search/data/k_legs.parquet` family SPREAD/TOTAL: **NFL only** (640 spread, 460 total, days 2026-11-15 .. 2026-11-27). Not an NBA alt set. Do not score NBA claims on it.
- Injury-return columns in historical `player_features.pkl`: `first_back` and `missed_before` are populated; `games_since_return` is entirely null. The claim “no 2026-27 injury feed on disk” is **false**: `data/raw/nba_v2/injuries` has 35 dated snapshots from 2026-10-21 through 2026-12-01 (some calendar days missing). Fold-in uses that fact.

## Counterargument (must appear in the report)

Kalshi alt rungs are often the main line plus a distribution assumption. **“The factor is in the scores” (Q-A) is not “the alt rung is mispriced given the main number” (Q-B, with the main line as a control).** A real margin/total coefficient does not by itself mean an alt contract is a bet. For the looks below, betting success is **fee-adjusted hit minus ask on one declared look**, with a game-clustered 95% CI, not a score-only finding. Fee = `0.07 * ask * (1 - ask)` (same formula as the Nov 23 alt-ladder prereg). Do not duplicate Strategy Lab work on whether the Kalshi NBA **ladder shape** is wrong (IDEA-82 .. IDEA-85). This stream may use the main line as a control when scoring *our* factors; it will not test ladder spacing or implied-volatility of the rung grid as a family.

## A. Late-game fouling (IDEA-91) — blocked-no-data

Confirmed. There is no event-level clock/foul play-by-play on disk. The correct output is a documented **blocked-no-data** result. Do not substitute `t_fta_drawn` or other season FTA rates.

## B. Pace by lead/trail (IDEA-87) — blocked as the true quantity; proxy only if mentioned

The same PBP hole blocks true pace-when-leading vs pace-when-trailing. The only on-disk object is the team-level `pbp_team.pkl` proxy listed above. If those aggregates (trailing, prior-game only) are mentioned, label them **PROXY**. They are not a confirmatory look and cannot be promoted.

## C. NBA 3-in-4 vs alt-total tails — one declared confirmatory look

This is **not** a raw back-to-back re-slice. Feature: `three_in_four` as already stored historically; for 2026-27, build the flag from the schedule and `game_results` / event start times only (a team has already played two games in the prior three days, so the current game is the third in four). No box scores required. A **game** is flagged if home or away is on a 3-in-4.

**Declared look (one only):** far **Over** rungs on Kalshi NBA alt totals, in flagged 3-in-4 games, last timed ask ≥ 15 minutes before start, ask in (0.03, 0.97). **Far** means the total line is at least 3.0 points **above** the contemporaneous **main** total for that game. Main total = the Kalshi TOTAL line whose last pregame mid/ask is closest to 0.50 at the same decision snapshot (ties: the nearer line to the book consensus total if one exists; else the lower line). If no main total can be identified leak-free, this look is **blocked-no-data** (do not invent a main).

**Predeclared direction:** those far Overs are **overpriced** (hit minus ask, fee-adjusted, is negative). The opposite sign is a **loss** for this look, not a new hypothesis.

Primary dates: 2026-27 NBA, excluding PT 2026-11-28 and 2026-11-29 from fitting, choice, and the primary CI. Q-A on game totals (3-in-4 vs not, incremental to B0) is reported separately and is not success. Success = fee-adjusted hit-minus-ask on this one look, game-clustered 95% CI entirely below 0. Also report the residual after controlling for the main total (or the ask implied by the main-plus-distribution); that residual is the “priced given the main number” check. No further cuts.

## D. Leak-free min_last7 of likely starters vs alt tails

`min_last7` exists in historical `player_features.pkl` (through 2026-10-20). For 2026-27, **do not impute** the `nba_box` gap (UTC 2026-10-21 .. 2026-11-10). Do not carry 2026-10-20 minutes across the gap as if they were last-7. Likely starters = last completed game’s starters, or a pregame `starter_now` flag from a snapshot before tip — never current-game minutes.

Joinable 2026-27 games are those with PT date on or after 2026-11-12 (first PT date that can have a *post-gap* prior box; PT 2026-11-10/11 are the first box dates and have no post-gap history) and a leak-free starter minutes join. After building that join, if the number of **primary** PT dates (excluding Nov 28–29) is **under 14**, label **TOO SHORT** and stop this look. Do not loosen the rule after seeing outcomes. Coverage of box calendar days suggests the count may clear 14, but the join, not the calendar, decides.

Declared look, only if not TOO SHORT: team-aggregated leak-free `min_last7` of likely starters vs Kalshi alt spread/total tails (far rungs, same +3.0 vs main definition as in C, both sides reported but one predeclared direction: high accumulated starter minutes, far Overs overpriced). Opposite sign is a loss. Same fee-adjusted hit-minus-ask, game-clustered CI, primary dates.

## E. Trailing pace residual vs the main total, then alt totals

One confirmatory sequence: (1) Q-A / residual of game total after the **main** total (or B0 plus main total) on trailing pregame `t_pace` (prior games only); (2) only if that residual is real OOS, test whether it still misprices **alt** totals (fee-adjusted hit-minus-ask, far rungs as in C, game-clustered CI). Step (1) without step (2) is “in the scores, maybe priced in the main.” If 2026-27 trailing `t_pace` cannot be built leak-free (box/detail gap), this look is blocked-no-data for OOS and is not replaced by a different pace proxy.

## F. Injury-return minutes

Historical Q-A may use `first_back` / `missed_before` (not the all-null `games_since_return`). For 2026-27 OOS, use a **pre-tip** snapshot from `data/raw/nba_v2/injuries` joined leak-free to likely-starter minutes; if that join cannot be done without leakage or without imputing the box gap, mark **blocked-join** and stop. Do not invent an alternative injury source after seeing results. This is one look, not a search.

## G. What this amendment does not do

- Does not reopen team totals, timeout habits, NFL/NHL copies of these families, or `k_legs` as an NBA sample.
- Does not test Kalshi ladder shape (IDEA-82 .. 85); Strategy Lab owns that.
- Does not change R_prod, production, or the original F1–F4 promotion gate. New looks have the success rule in the counterargument paragraph and do not promote unless that rule hits on primary OOS dates with `n_ask > 0`.
