# MR-59 PREREG — single-segment forward test: CBB spread NO, ask .90–.95
Written Fri Dec 11 2026, ~2:02 PM PT, Model Researcher. Committed BEFORE any game with PT tip date >= 2026-12-12 has tipped
(tracker log.jsonl already holds pre-tip quotes for Dec 12, which carry no outcomes). Paper only. Follows the MR-58 post-hoc lead
(research/model_continuous/mr58_registry_recert_2026-12-11/, prereg a1e55a1fd, results 53af4fc04).

## Hypothesis
On forward games, CBB spread NO legs priced .90–.95 that the served calibrated p rates at or above ask+fee earn a positive
fee-adjusted return against the real Kalshi ask.

## Why this may be noise (counterarguments, stated before scoring)
- The lead was picked after looking at ~25 segments in MR-58 (post-hoc selection).
- Primary (≤3h) cut in MR-58: 94 legs, r +.0293, game CI [−.0153, +.0632], date CI [−.0322, +.0749]: not significant even in-sample.
- Only the secondary ≤1h cut was positive in-sample (75 legs, r +.0454, game [+.0036, +.0730], date [+.0012, +.0737]).
- Several rungs of one game can qualify (up to 3 legs per game in MR-58), so legs are correlated; game clustering handles this.
- At n≈100 a ~3pp edge has wide CIs; failing to pass is not proof of no edge.

## Segment definition (exactly the MR-58 segment `ncaab|spread|no|.90-.95`, selected legs)
- Market tickers: every Kalshi market whose series is `KXNCAAMBSPREAD` (ticker `KXNCAAMBSPREAD-<YYMONDD><TEAMS>-<TEAM><k>`,
  YES = "<TEAM> wins by over k-0.5"). Kalshi lists the whole strike ladder in this one series; there is no separate main-spread series,
  and the tracker logs every one of these strikes with cal_method `cbb_rel:synthetic_alt_spread`. MR-58 applied NO main-vs-alt
  split, so this test applies none either: ALL KXNCAAMBSPREAD strikes are included, whatever the strike (MR-58 legs had strikes
  k = 2..68). A leg on a strike near the book's main line is therefore included. NCAAB moneyline (`KXNCAAMBGAME`) and totals
  (`KXNCAAMBTOTAL`) are excluded.
- Side: NO only (NO on "TEAM wins by over X" = TEAM fails to cover −X, i.e. the other side covers +X).
- Sources and prices, identical to MR-58 score.py (sha256 recorded in SANITY.md):
  - Forward tracker research/forward_tracker/log.jsonl, src=live, LAST pre-tip snapshot per (ticker, side); price = that snapshot's ask.
  - Placed real legs: data/real_kalshi_combos.jsonl row_type=leg_grades (latest row per ticker), legs with non-null p_cal and side_ask and
    outcome hit/miss; price = side_ask at placement; probability = p_cal. A placed (ticker, side) replaces the tracker row for the same key.
  - Probability = served calibrated p (tracker cal_p / placed p_cal).
- Date: tracker rows use the PT (America/Los_Angeles) date of `tip`; placed rows use the date token in the ticker (as MR-58 did).
  Dec 11 PT games are in neither window.
- Quote freshness, PRIMARY cut: tracker last snapshot logged within 3h before tip AND bid-ask spread <= .10. Placed legs are not
  freshness/spread filtered (as in MR-58). SECONDARY cut: tracker within 1h before tip, same spread filter.
- Results: native Kalshi results (tracker results.jsonl; leg_grades settled results; /workspace/overnight_dec11/native_results_refresh.json),
  status settled/finalized/determined and result yes/no; conflicts keep the earlier source; unsettled legs dropped.
- Floor: min(cal, ask) >= .80 and ask >= .825. Selection: cal >= ask + 0.07*ask*(1-ask).
- Ask band: .90 <= ask < .95.

## Forward window
Only legs with date >= 2026-12-12 and date <= 2026-12-31 (PT). Dec 1–11 legs are excluded from the forward test (Dec 1–10 is used
only for the sanity reproduction).

## Metric and inference
- r = y − ask − 0.07*ask*(1−ask) per leg; primary metric = mean r on the PRIMARY (≤3h) cut.
- 95% CIs: percentile bootstrap, 2000 draws, seed 20261211, resampling clusters (game = sport|event token, and PT date), exactly as MR-58.
- Minimum sample (primary cut): n >= 100 legs AND >= 30 games AND >= 5 dates.

## Decision rules (primary ≤3h cut only)
- PASS: minimum sample met AND game-clustered 95% CI lower bound > 0 AND date-clustered 95% CI lower bound > 0.
- KILL: minimum sample met AND mean r <= 0.
- KILL: not PASS when n >= 250 (primary cut), or when every game with PT tip date Dec 31 2026 has settled without a PASS.
- Otherwise CONTINUE.
- The secondary ≤1h cut is reported for information only and cannot produce PASS or KILL.
- A PASS is evidence for this segment only; it does not by itself certify anything (the registry reader has no issuance path, MR-58)
  and changes no live config.

## No other segments, no peeking
- This is a single-segment test. No other sport, market, side, band, floor, selection or freshness variant will be scored or reported
  from this forward window under MR-59, and no segment may be substituted if this one fails.
- The frozen scorer score.py (committed with this prereg) is the only scoring tool. Interim runs are allowed, but the segment,
  filters, metric, CIs and decision rules above are frozen at this commit; any change must be a new prereg written before looking
  at forward outcomes, and voids this test.
- Nobody acts on interim forward numbers except through the rules above.
