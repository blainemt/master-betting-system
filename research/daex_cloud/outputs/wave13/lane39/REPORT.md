# Lane 39 — Independent audit of Lane 35 (CLA-589)

Synthetic research audit. Research only. No bets are placed. No real out-of-sample edge is claimed. Every rate, share, delta, and hit rate below is synthetic.

Lane 35 was read and not modified. The audit recomputed shrinkage, the six sport ceilings, the shadow-diagnostic role, and the pre-holdout walk-forward in `audit_lane35.py`, then compared those values to `outputs/lane35/official_tendency.py` and `outputs/lane35/transfer_matrix.json`.

Result: 70 findings reproduced, 0 disputed. Verdict: reproduced.

## Method

The audit module implements its own shrinkage, MLB run map, analog ceiling map, calendar window, feature predicate, zone-share residual, and 26-day data-generating process. It then imports the frozen Lane 35 module and compares public outputs. `transfer_matrix.json` matches `dump_json(build_transfer_matrix())` byte for byte. The four Lane 35 files still match the close fingerprints (SHA-256 and byte size, no CR).

Holdout dates 2026-12-28 through 2027-02-25 were not scored. A feature whose `as_of` falls in that window is rejected before a rate is computed.

## Reproduced findings

| Check | Lane 35 | Independent recompute |
| --- | --- | --- |
| Small sample k=8, n=10, prior 0.47, kappa 250 | 0.482692 | 0.482692 |
| Small-sample rate delta and under-total delta_hit | 0.012692, 0.001587 | 0.012692, 0.001587 |
| Zero trials | 0.47 | 0.47 |
| Extreme k=6700, n=10000 | shrunk 0.665122, delta 0.195122 | same |
| Extreme clips | run shift -0.3, K shift 0.15, delta_hit 0.005 | same |
| +0.04 called-strike delta | -0.30 runs, +0.005 hit probability | same |
| NBA 20/40 | 0.2, delta 0.015, delta_hit 0.0024 | same |
| NFL 8/40 | 0.118182, 0.008182, 0.001145 | same |
| NHL 15/50 | 0.227273, 0.007273, 0.000873 | same |
| NCAAB 30/60 | 0.4625, 0.0025, 0.00035 | same |
| NCAAF 6/40 | 0.103704, 0.003704, 0.000444 | same |
| Walk-forward days matching the DGP | 26 of 26 | 26 of 26 |
| max \|delta_hit\|, mean delta_hit | 0.004219, 0.000273 | 0.004219, 0.000273 |
| Positive / nonpositive days | 13 / 13 | 13 / 13 |
| Lattice hit rates | 1.0 and 1.0 | 1.0 and 1.0 |
| days_hit_changed_vs_quote | 0 | 0 |
| lattice_separates_hits | false | false |

Ceilings are NBA 0.008, NFL 0.007, NHL 0.006, NCAAB 0.007, NCAAF 0.006, MLB 0.005. All sit strictly below the 0.01 filter floor. Every worked example and every walk-forward day has role `shadow_diagnostic`, `filter_candidate` false, and `veto` false. `place_bets` is false. `research_only` is true.

The walk-forward uses only 2026-12-01 through 2026-12-26. `leaked_rows_included` is 0, and an independent date scan of the 26 days also finds 0 days outside that window. An `as_of` of 2026-12-28 returns `as_of_holdout_window` with `shrunk_rate` null and `veto` false. 2026-12-27 is `after_synthetic_cutoff`. 2027-02-26 is `as_of_not_pre_holdout`. `2026-12-27T04:30:00Z` is still 2026-12-26 Eastern and is eligible. `2026-12-27T05:00:00Z` is the cutoff.

Row hygiene matches the source. Shadow-zone swings stay in the zone composition and stay out of the called-strike denominator (2 trials, 1 strike, 4 composition pitches on the mixed probe). Soccer, tennis, UFC, and EPL are rejected. A different umpire is counted as `other_official`. NCAAF `targeting` is `excluded_event`. NFL `roughing` is `wrong_event`. NCAAB (prior 0.46, kappa 900, block/charge) is a different specification from NBA (prior 0.185, kappa 800, rim attack). Rounded zone shares sum to 1. An unassigned official does not impute a rate and does not veto. Fewer than 80 trials sets `low_history` and still returns the feature with `veto` false. `classify_feature` returns `candidate_filter` only when `|delta_hit| >= 0.01`, `filter_unlocked is True`, and `hard_never_veto is not True`. The integer 1 does not unlock the filter. MLB `hard_never_veto` stays on.

Slip and rung guards match. Kalshi YES player props require case-sensitive `*PROT`. A Dabble slip of 15 legs fails and a slip of 16 legs passes. Contract stakes fail the dollar check. A capped safer rung switches to another eligible player on that same rung. A tighter candidate is ignored. If no safer substitute has room under the hypothesized $50 cap, the action stops with `exposure_cap_no_substitute`.

## Disputed findings

None. The dispute list is empty.

Notes that were checked and left as consistent, not disputes:

- `_sport_record` writes `filter_candidate` as the constant false. With the lock closed and every ceiling under 0.01, `classify_feature` returns `shadow_diagnostic`, so the emitted value matches the predicate.
- `quantitative_snapshot` fills roles with `shadow_diagnostic` directly. The worked-example roles from the predicate are the same string.
- `leaked_rows_included` is stored as the literal 0. The generated dates support that count.
- The 26-day lattice is the MLB called-strike process. The other five sports are worked examples and row checks. The Lane 35 report describes that MLB lattice.
- Day-index 0's pre-round under shift is the float -0.0009375. Python 3.11 `round(value, 6)` returns -0.000937, which is the published day. A hand decimal half-to-even step produces -0.000938. Both the audit and Lane 35 use `round`, so they agree with each other.
- Both lattice groups hit at 1.0 because the largest draw is 0.94 and the quote is 0.955. That common rate is the lattice. It is not an umpire edge, and it was not retuned.

## Verified

Verified means the arithmetic or the rule check reproduced inside this audit. It does not mean the constant was estimated from games or prices.

- Shrinkage formula `(k + prior * kappa) / (n + kappa)`, rounded to 6 decimals, with n = 0 returning the prior.
- MLB map: run shift `-cs_delta * 7.5` clipped to ±0.30, under-total hit shift clipped to ±0.005, strikeout shift `cs_delta * 3.75` clipped to ±0.15.
- Analog map: a 0.05 shrunk gap scales to the sport ceiling, and a ceiling of 0.01 or more is rejected.
- All six ceilings are below 0.01, so none of the mapped shifts can clear the filter floor.
- The builder keeps `filter_unlocked` false. MLB also sets `hard_never_veto`.
- Calendar edges, including the Eastern reading of the two UTC timestamps above.
- The 26-day DGP: `n = 30 + (i % 5) * 40`, `raw_p = 0.47 + ((i % 6) - 2) * 0.03`, `k = int(round(n * raw_p))`, lattice `u = ((i * 17 + 3) % 100) / 100`, quote 0.955.
- `transfer_matrix.json` is the builder dump, not a hand-edited document.
- Lane 35 file bytes are unchanged from the close fingerprints.

## Hypothesized

These constants are inputs. Matching arithmetic does not turn them into measured official effects.

- Called-strike prior 0.47, kappa 250, zone priors 0.28 / 0.36 / 0.24 / 0.12, zone kappa 200.
- Run scale 7.5, run cap ±0.30, strikeout scale 3.75, strikeout cap ±0.15, tail cap 0.005. The 0.30-run figure is the stated Lane 7 / CLA-095 ceiling. This audit checks the translation and the clip.
- Analog priors, kappas, ceilings, and the 0.05 full-move gap.
- `low_history` below 80 trials. Exposure cap $50. Promotion gates of 0.002 log loss per leg, four trailing weeks, and 30 officials with `n_eff >= kappa`.
- The walk-forward data-generating process. It is a fixed illustration.

## Preregistered OOS scoring plan

Status: `not_executed`. This audit did not score 2026-12-28 through 2027-02-25.

When a later study is allowed to open that window, score incremental log loss per leg against a quote-only baseline. The treatment adds the shrunk official delta as a logit offset capped at that sport's ceiling. Promote a sport from `shadow_diagnostic` to `candidate_filter` only if all of the following hold:

- Treatment log loss improves by at least 0.002 per leg.
- The improvement is positive in each of the last 4 weeks.
- The realized absolute mean residual does not exceed that sport's ceiling.
- At least 30 officials have `n_eff >= kappa`, where `n_eff` is the official's own trial count.

Otherwise the sport stays `shadow_diagnostic` and still does not veto. MLB keeps `hard_never_veto` even if the log-loss gate passes. These thresholds are preregistered. They were not estimated from holdout rows.

## What this audit did not do

It did not place a bet, print a secret, read a live database, modify `outputs/lane35`, or treat the synthetic lattice hit rate as an edge. Kalshi YES player props keep case-sensitive `*PROT`. Dabble slips stay at exactly 16 legs. Stakes stay in dollars. A capped safer rung switches players on that rung.
