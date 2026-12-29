# Frozen rule: clock_emp_v1 (paper only)

**Rule id:** `clock_emp_v1`  
**Preregistered:** 2026-11-30 9:55 PM PT (America/Los_Angeles) = 2026-12-01T05:55:00Z  
**Author:** Live-Game Model kickoff  
**Status:** FROZEN for forward paper testing. Not certified. Not for real tickets.

## Scope

- Sports: NBA game lines first (ML, spread including alts, totals including alts). NFL and NCAAB are in-scope for the paper log **if and only if** a timestamped Kalshi ask and a contemporaneous game state can be joined the same way; they are not yet scorable from files on disk as of this preregistration.
- Eligible games: `start_utc` **strictly after** 2026-12-01T05:55:00Z. Games that already started are diagnostic only and must be flagged `eligible_for_frozen_test=false`.
- Paper only. Never place, cancel, or size a real bet from this rule.

## Model (frozen)

Implementation: `research/live_game/clock_model.py`, training artifact `results/clock_emp_v1_train.json` (2,466 NBA games, 128,528 snapshots, seasons 2023-24 and 2024-25 only; training end exclusive 2025-08-01). Do not refit on 2026-27 data for this rule id. A refit is a new rule id.

At a quote’s `fetched_at`, take the last ESPN play with `wallclock <= fetched_at` (reject if the quote is >2 minutes before the first play or >3 minutes after the last play). Features used: period, clock, seconds remaining, current home−away margin, current total. Predict a YES probability:

- **ML home:** shrunk empirical P(home win | time bin, margin bin) toward a Gaussian remaining-margin model; away is the complement (pushes dropped).
- **SPREAD:** P(selection’s margin > −line) from current margin + Gaussian remaining-margin residual in the time bin.
- **TOTAL:** P(final total > line) from current total + Gaussian remaining-points residual in the time bin; invert for `under`.

Time bins are fixed: Q1 (36–48 min remaining), Q2 (24–36), Q3 (12–24), Q4 12–6, Q4 6–3, Q4 3–1, Q4 1–0, OT. Margin bins (ML empirical table only) have width 4. Probabilities are clipped to [0.001, 0.999]. Kalshi YES ask is `quotes.ask` if it is in (0, 1], else `quotes.price` if it is in (0, 1], else American-odds conversion.

The model does **not** use fouls, possessions, mid-game injuries, or pregame ratings in this rule id.

## Paper decision rule (frozen, not a bet)

For logging and simulated P/L only:

- Consider a paper YES if `model_p >= kalshi_yes_ask + 0.03`.
- No staking curve. Record the edge; do not convert it into a dollar bet.
- Grade 1/0 on settlement; drop pushes.

This threshold is part of the frozen rule so we cannot tune it after seeing forward results. It is not a claim that +3 cents is optimal or that it overcomes Kalshi fees.

## Scoring and promotion gate

Primary metrics, computed only on `eligible_for_frozen_test=true` settled rows:

- Brier and log loss, model minus Kalshi YES ask (negative is better for us).
- Game-clustered interval (bootstrap or cluster-robust) on those differences.
- Slices: SPREAD, TOTAL, ML, ask ≥ 0.75, and time bins — all pre-declared. Do not add slices after seeing results and then promote on a winner.

**Promotion requires** a preregistered forward sample, not the 2026-11-30 historical diagnostic, with enough games that a game-clustered interval on model-minus-ask Brier is below zero on the market we want to certify, after multiple-testing caution across the pre-declared slices. The historical diagnostic already lost to the ask (see `NOTES_2026-11-30.md`). Until the forward test exists and wins, status stays **not promoted**.

If the forward sample is too small, wait. Do not fall back to the historical diagnostic to “call it good.”
