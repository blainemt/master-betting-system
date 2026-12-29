# Edge R19 preregistration — rest/B2B, quote depth, Dabble-vs-Kalshi, home flag, blowout spread on Kalshi ladder prices
(2026-11-15 ~3:05 PM PT, Grok Bot, no Codex). Committed BEFORE any R19 feature is joined to outcomes or any model is fit.
Zero Odds API spend, zero network, zero orders. Paper only: no frozen lists, real bet files, live configs, H_SPREAD / Hunt A / Hunt B
watchers or preregs touched.

## Status of the two open follow-ups
* (a) R18-08 forward prereg: committed separately (a3f80231), not scored.
* (b) H_SPREAD: its prereg fixes the test set as pooled Nov 14+15+16 captures and ≥30 games. Only Nov 14 is graded (11 games);
  Nov 15 is in progress and Nov 16 not played. Not scoreable → left alone.

## Why these (precheck: research/edge_lab/r19/precheck_grep.txt)
Excluded as already tested: R-STALE / book-line staleness (R2, W-series), book-median vs Kalshi (R16), Kalshi own-price momentum (R15),
cross-ladder sums (R18), clock/weekday routines (R10), Hunt B category cells, model-level rest/travel/blowout features (R2/R4/R10/W36 — those
asked whether a PROJECTION feature adds to the book/model; none asked whether the KALSHI PRICE is mispriced as a function of it).
New here (market-residual form, Kalshi last-pregame ask+fee as the price):
rest/B2B schedule state; resting quote depth at the YES ask; Dabble no-vig price at the same strike (Dabble is not in R16's book set);
home/away flag; |spread| blowout state.

## Data (frozen before this commit)
* Ladder: research/edge_lab/cache/r18/ladder_last.json (sha256 4120d4fb…a999fa; last pregame Kalshi quote per ladder ticker, includes
  yes_ask_size; no_ask_size is null throughout). Outcomes: hunt_b_settlements.json (sha256 e501be9a…a958); 'scalar' (void/DNP) rows dropped.
* Universe: NBA/NHL, PT dates Oct 21–Nov 13; test dates Oct 28…Nov 13 (17), fits on strictly earlier PT dates only, min 200 training rows.
* Schedule (rest): data/game_lines.db game_events (ESPN source_event_id = Kalshi event_id; game_date is the US-Eastern calendar date),
  season 2026 NBA/NHL. B2B(team,game) = the team's previous game_date in game_events equals game_date − 1 day; a team's first game in the
  table (no previous game) → feature NA, row dropped. Kalshi events with no game_events match → rows dropped. Home/away from game_events
  home/away names ↔ Kalshi code split (R18 TEAMS rule, spread suffix exact).
* Dabble: data/dabble_board.db board (decimal over_price/under_price, both >1, NBA/NHL).

## Common model (as R18)
B: logit P(YES) = a + b·logit(mid) (mid = (yes_bid+yes_ask)/2, clipped .01–.99). C: B + c·f. Logistic, ridge 1e-6, same rows.
Bets: buy YES if p_C − yes_ask − fee(yes_ask) > .02, else NO if (1−p_C) − no_ask − fee(no_ask) > .02; ask ∈ [.05,.95], ask−bid ≤ .06;
fee = ceil(7p(1−p))/100; ROI = Σ(payoff−ask−fee)/Σ(ask+fee). Game-clustered bootstrap (resample games) 4,000 reps, numpy seed 19; p = share of
reps ≤ 0; 95% percentile CI. One BH family, q = .10, over all 16 endpoints (a: ΔLL C−B per row; b: bet ROI > 0).

## Hypotheses (rungs = every ladder ticker of the named markets; YES = "at least N")
| ID | Rows | feature f |
|---|---|---|
| R19-01 | NBA player points/rebounds/assists/threes rungs | rest differential: B2B(own team) − B2B(opponent) ∈ {−1,0,1} |
| R19-02 | NBA TOTAL rungs | B2B(home) + B2B(away) ∈ {0,1,2} |
| R19-03 | NHL player goals/points rungs | B2B(own) − B2B(opp) |
| R19-04 | NHL TOTAL rungs | B2B(home) + B2B(away) |
| R19-05 | NBA+NHL player prop rungs (all markets above) | ln(1 + yes_ask_size) (resting size at the YES ask), pooled |
| R19-06 | NBA+NHL player prop rungs matched to Dabble | logit(Dabble no-vig over prob) − logit(mid) |
| R19-07 | NBA+NHL player prop rungs | home flag: +1 if player's team is home else −1 |
| R19-08 | NBA player points/rebounds/assists rungs | \|M\|, absolute centre of the game's SPREAD ladder (R18 logit-interpolation, interpolated only; else row dropped) |
Dabble spec (R19-06): player-market stat map points→player_points, rebounds→player_rebounds, assists→player_assists, threes→player_threes
(NBA), goals→player_goals, points→player_points (NHL); match on league + player_norm/player_key + stat + identical line + Dabble start_utc
within 3 h of Kalshi start_utc. Use the latest Dabble snapshot with fetched_at ≤ the Kalshi last-quote fetched_at, ≤ Kalshi start, and age
≤ 240 min; no-vig p_over = (1/over_price)/((1/over_price)+(1/under_price)). No-match rows are dropped. Dabble app multipliers (badges) are
not in the board: this tests board decimals only, stated as a limitation.
Not tested (descriptive only): fitted c by date, share of rows with each feature value, per-sport splits.

## GO rule (promotion)
GO iff for one hypothesis (a) and (b) both have q ≤ .10, both 95% CIs exclude 0 favourably, ≥ 200 bets and ≥ 60 bet games, and Brier
C vs B favourable. A hypothesis that passes q/CI but misses size floors = PAPER_LEAD (forward prereg only, never promoted). Otherwise NOT_GO.
R19-06 will likely be size-limited (Dabble history starts Oct 29, thin before Nov 12): if it has < 200 bets it can at most be PAPER_LEAD.
No change to extrapolation, thresholds, matching windows, cohorts or features after seeing outcomes. If a join yields 0 rows the
hypothesis is reported EMPTY/NOT_GO, not respecified. If something clears GO, promotion = flag-gated live use on the next slate plus
NEGATIVE_RESULTS, data/iteration/CHANGELOG.md, docs/REBUILD.md entries and the full test suite, per the standing instruction.
