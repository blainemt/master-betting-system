# Exp 204 SPEC (exploratory, hash-locked BEFORE any quote-to-slot match or regression is computed): IDEA-262 do posted combo multiples charge the full leg spread?
Claimed Tue Dec 8 2026 (box clock; exact time in exp204_SHA256_spec.txt; 202 is my own earlier claim, 203 is the cycle's). Paper only; read-only; no RFQ sent, no network; no builder/gate change; m stays 333 structural.

## Question
Single-leg gates price a leg at its ask. If a combo's posted multiple is built from asks, ln(multiple) = -sum ln(ask) = -sum ln(mid) - sum ln(ask/mid), so the spread pass-through is exactly 1. If wide legs are cheaper inside combos than the single-leg gates assume, pass-through beta < 1.

## Pre-seen disclosure
Seen before this spec: accept_fill rows in data/real_kalshi_combos.jsonl dated Dec 1-4 are 57 (Dec 1: 3, Dec 2: 17, Dec 3: 30, Dec 4: 7), so the 150-quote bar cannot be met; and posted_mult equals 1/ask_joint to 2 decimals on all 57 (it is the builder's product of leg asks at build time, not a maker quote). No match to the tracker or regression has been run.

## Data (read-only)
Quotes = every accept_fill row with ts_rfq (else ts_pt) PT date 2026-12-01..2026-12-04 (the only logged RFQ quote records with leg lists). Per quote: n legs, leg list (ticker, side, live_ask), posted_mult, and the maker quote chosen: Q multiple = 1 / (1 - no_bid_dollars of chosen_quote) (the yes price the maker offered; equals 1/fill_yes_price). research/forward_tracker/log.jsonl is the bid source (pre-tip rows only; leg key = ticker + ':' + side).
## Dependent variables
- P (as briefed): ln(posted_mult). Mechanically ln(1/prod ask at build), so beta is about 1 by identity wherever the tracker ask equals the build ask; deviations are measurement error and attenuate beta toward 0 (errors in variables). Reported because it was the brief.
- Q (the interpretable one): ln(maker quote multiple). Reported with the same regressors. Verdict lines for both, labeled.
## Regressors
Per leg i: ask_i = the receipt live_ask; bid_i = the bid of that leg's NEAREST tracker row in absolute time to the quote time (ties go to the earlier row); mid_i = (ask_i + bid_i)/2. x1 = -sum ln mid_i; x2 = sum ln(ask_i / mid_i). Model OLS: ln M = a + b1 x1 + b2 x2 + e. Spread pass-through beta = -b2 (beta 1 = full ask pricing, 0 = mid pricing).
Inclusion (primary): every leg matched to a tracker row with |dt| <= 90 min and bid > 0, ask > 0, bid <= ask. Sensitivities: S1 |dt| <= 45 min; S2 |dt| <= 180 min; S3 ask AND bid both from the tracker row (mid and ask at the same time); S4 drop quotes with any leg whose tracker ask differs from the receipt ask by > 0.05.
Stale-bid flags (reported, not used to drop in the primary): per quote max |dt|, median |ask_tracker - ask_receipt|; share of usable quotes with max |dt| > 60 min; whether the matched row is before or after the quote.
## CI and bar
CI95 = ticket bootstrap (B 2000, seed 20261208; quotes share legs and games, so this is a lower bound on uncertainty), plus leave-one-night-out beta range. n_games = distinct games on the usable quotes; n_nights = PT dates with at least 5 usable quotes; n_days IDEA-56 fields: date_min, date_max.
BAR (both P and Q): beta < 1 with the CI upper < 1, n_quotes >= 150, n_nights >= 3. With n_quotes < 150 the verdict is TOO FEW QUOTES (no pass possible) whatever beta is; TOO SHORT (n_days < 14) always; TOO THIN when the CI width exceeds 0.5.
## Files
exp204_SPEC_exploratory.md, exp204_rfq_spread.py, exp204_rfq_spread_results.json, exp204_rfq_spread_run.log, exp204_SUMMARY.txt, SHA files; bookkeeping files. git add -N then git commit --only; never push; never stage exp22_scout40_results.json.
