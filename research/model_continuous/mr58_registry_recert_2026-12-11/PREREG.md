# MR-58 PREREG — honest re-evaluation of calibration-registry certification (BUG-039)
Fri Dec 11 2026, ~2:20 PM PT, Model Researcher. Written and committed BEFORE any outcome scoring in this folder. Paper only.
Follows MR-44 (Dec 9, research/model_continuous/mr44_calibration_recert_2026-12-09/) on newer data.

## What the existing system requires (read, not changed)
- Reader: research/calibration_registry/registry.py (unchanged since 0b54e9545, Nov 5). `annotate()` ALWAYS appends
  `no_operational_certificate_for_exact_selected_policy_scope` and never sets `real_ticket_eligible=True`; a non-empty
  `operational_certificates` list adds `unauthorized_certificate_in_zero_certificate_release`. There is no issuing tool,
  no certificate schema and no metric threshold in the repo (snapshot.json: promotion "Not implemented or authorized").
- So no data result can make the live reader admit a leg without new reader code. This round will NOT edit registry.py,
  current.json, activation.json, valid_until or any threshold. If a segment qualifies, the output is a proposed
  certificate file + a written spec for an audited successor release, not a live publish.

## Criteria (fallback set given by Grok Bot, since none are documented)
- Evaluation data, all after calibrator fit windows: forward-tracker legs (research/forward_tracker/log.jsonl, src=live),
  games tipping Dec 3 – Dec 10 2026 PT. Fit windows: alt_ladder_v1 leg_prob (NBA/NHL props) fit on slates before Nov 28
  (dbe84858f); CBB reliability.csv last rebuilt Nov 30 10:44 PM PT (971f8ddf4). Plus placed real legs from
  data/real_kalshi_combos.jsonl leg_grades with game date Dec 1 – Dec 10 and non-null p_cal and side_ask.
- Probability rated = served calibrated p (tracker cal_p; placed p_cal). Price = real Kalshi same-side ask at quote time
  (tracker: LAST pre-tip snapshot per ticker-side; placed: side_ask at placement; placed rows take precedence on overlap).
- Primary quote-freshness filter (Blindspots stale-quote finding): tracker quote logged within 3h before tip, bid-ask spread <= .10.
- Results: native Kalshi results (tracker results.jsonl, leg_grades settled results, nightly_2026-12-11 native refresh). Unsettled dropped.
- Floor: min(cal, ask) >= .80 and ask >= .825.
- Operative selection (what a list builder would admit): cal >= ask + 0.07*ask*(1-ask).
- Segment = sport x market x side x ask band, bands [.825,.85), [.85,.90), [.90,.95), [.95,1).
- Return per leg r = y - ask - 0.07*ask*(1-ask).
- Minimum: n >= 100 legs, >= 30 games, >= 5 dates.
- CERTIFY a segment only if ALL hold: (1) game-clustered bootstrap (2000 draws, seed 20261211) 95% CI lower bound of mean r > 0;
  (2) date-clustered bootstrap (2000 draws) 95% CI lower bound > 0; (3) Holm-adjusted one-sided p (game-clustered, P(mean r <= 0))
  < .05 across all segments meeting the minimum; (4) calibration: game-clustered CI of (hit - mean cal) upper bound >= 0
  (served p not significantly overconfident); (5) point estimate of mean r > 0 with Dec 10 excluded (outage-night sensitivity).
- Secondary (reported, cannot certify): same table on all floor legs without the selection rule; Brier cal - ask; a 1h freshness cut.
- Validity if anything certifies: 7 days from publication, re-evaluation required on forward legs after publication.
