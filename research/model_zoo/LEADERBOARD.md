# Model zoo — completed historical comparison

Coach round 6 completed only the stopped NCAAB job under modelzoo round 3’s unchanged protocol. The nine successful jobs were reused. All ten jobs are now reported: 2,160 base/map/fold trials, 959,385 retained rows. **No live promotion or operational certificate.**

Lower log loss is better. Every archive/market cell gives the nominee and reference on the SAME matched rows; its N can differ from the full source cohort. Lagged is a simple historical comparator, not today’s serving model. Repeated strikes within a game are dependent.

| Sport | Family | Origin | Nonpush rows | Nominee loss | Lagged loss, same rows | Matched archive: nominee / reference (N) | Market: nominee / reference (N) |
|---|---|---|---:|---:|---:|---|---|
| cfb | moneyline | fixed | 1,742 | 0.56460 | 0.59922 | — | — |
| cfb | spread | fixed | 5,226 | 0.54611 | 0.58013 | — | — |
| cfb | team_total | fixed | 3,405 | 0.55951 | 0.57938 | — | — |
| cfb | total | fixed | 3,484 | 0.49259 | 0.48968 | — | — |
| nba | moneyline | fixed | 2,583 | 0.65905 | 0.62769 | — | — |
| nba | moneyline | offered | 33 | 0.57674 | 0.57286 | — | 0.57674 / 0.52603 (33) |
| nba | prop_assists | fixed | 128,538 | 0.48445 | 0.32745 | 0.68207 / 0.72138 (4,528) | — |
| nba | prop_assists | offered | 16,441 | 0.68407 | 0.72261 | 0.68407 / 0.71945 (16,441) | 0.68407 / 0.67572 (16,441) |
| nba | prop_points | fixed | 128,538 | 0.61297 | 0.39100 | 0.69118 / 0.76312 (3,027) | — |
| nba | prop_points | offered | 29,794 | 0.68959 | 0.76794 | 0.68959 / 0.75900 (29,794) | 0.68959 / 0.67506 (29,794) |
| nba | prop_rebounds | fixed | 128,538 | 0.57830 | 0.39923 | 0.68809 / 0.73158 (5,158) | — |
| nba | prop_rebounds | offered | 19,869 | 0.68701 | 0.73790 | 0.68701 / 0.73704 (19,869) | 0.68701 / 0.67621 (19,869) |
| nba | prop_threes | fixed | 128,538 | 0.50777 | 0.42422 | 0.67556 / 0.69063 (6,685) | — |
| nba | prop_threes | offered | 14,354 | 0.67884 | 0.69823 | 0.67884 / 0.69792 (14,354) | 0.67884 / 0.66470 (14,354) |
| nba | spread | fixed | 7,749 | 0.62027 | 0.60493 | — | — |
| nba | spread | offered | 53 | 0.74923 | 0.72538 | — | 0.74923 / 0.69029 (53) |
| nba | team_total | fixed | 5,166 | 0.62614 | 0.62595 | — | — |
| nba | total | fixed | 5,166 | 0.61273 | 0.60766 | — | — |
| nba | total | offered | 62 | 0.73870 | 0.72578 | — | 0.73870 / 0.69126 (62) |
| ncaab | moneyline | fixed | 12,830 | 0.52393 | 0.60339 | — | — |
| ncaab | spread | fixed | 38,490 | 0.49785 | 0.57798 | — | — |
| ncaab | team_total | fixed | 25,250 | 0.56163 | 0.59965 | — | — |
| ncaab | total | fixed | 25,660 | 0.57709 | 0.57283 | — | — |
| nfl | moneyline | fixed | 562 | 0.64777 | 0.65265 | — | — |
| nfl | moneyline | offered | 12 | 0.58939 | 0.65641 | — | 0.58939 / 0.57871 (12) |
| nfl | spread | fixed | 1,689 | 0.58563 | 0.59759 | — | — |
| nfl | spread | offered | 12 | 0.67785 | 0.72350 | — | 0.67785 / 0.69051 (12) |
| nfl | team_total | fixed | 1,126 | 0.61993 | 0.62590 | — | — |
| nfl | total | fixed | 1,126 | 0.56262 | 0.55979 | — | — |
| nfl | total | offered | 12 | 0.69330 | 0.67748 | — | 0.69330 / 0.69410 (12) |
| nhl | moneyline | fixed | 2,874 | 0.68720 | 0.68759 | — | — |
| nhl | moneyline | offered | 31 | 0.68839 | 0.69653 | — | 0.68839 / 0.64594 (31) |
| nhl | prop_sog | fixed | 197,692 | 0.45658 | 0.45372 | 0.69335 / 0.69316 (3,046) | — |
| nhl | prop_sog | offered | 4,941 | 0.69087 | 0.69547 | 0.69087 / 0.69272 (4,941) | 0.69087 / 0.68234 (4,941) |
| nhl | spread | fixed | 5,748 | 0.60278 | 0.60095 | — | — |
| nhl | spread | offered | 33 | 0.63354 | 0.64500 | — | 0.63354 / 0.60769 (33) |
| nhl | team_total | fixed | 5,748 | 0.66972 | 0.66749 | — | — |
| nhl | total | fixed | 5,748 | 0.61586 | 0.58375 | — | — |
| nhl | total | offered | 32 | 0.72173 | 0.71536 | — | 0.72173 / 0.70377 (32) |

NBA props improve on the archived pure probabilities at retained sportsbook strikes, but every offered prop family loses to its separate no-vig market benchmark. All four NBA nominees worsen the broad fixed-rung lagged comparator. Matched archive coverage of those fixed rungs is only a small near-normal subset; do not compare a full-cohort nominee loss directly with a subset archive loss.

NCAAB excludes all 71 unknown-final historical games before building features. Its fixed moneyline, spread and team-total average losses improve on lagged, while totals worsen. NCAAB has no offered-price cohort here. Neither these averages nor the older historical folds establish today’s selected tails.

The separately nominated moneyline and spread heads also violate common-margin nested-event bounds on 4,486 of 58,902 comparisons, covering 4,382 games. The lagged comparator has zero such bound violations. Within-family half-integer rungs remain ordered. Family-level monotonicity is insufficient to produce one coherent joint game law. Both models retain some artificial zero-margin mass; moneyline nonpush normalization must be disclosed.

All forecasts are retrospective. Offered means retained historical sportsbook strikes with reconstructed prior-feature clocks, not verified Kalshi asks or Dabble US normal offers. Fixed means synthetic strikes. Props condition on actual appearances. Archived pure means the retained v4 C1 distribution, which was selected retrospectively; it is not a verified captured current production forecast. No CLV, fills, fee-inclusive combo payout, reliable 16-leg probability, 100x-ticket probability or stake increase follows.

[Protocol](../overnight_nov3/modelzoo_round_3/PROTOCOL.json), [completed-job receipt](../overnight_nov3/coach_round_6/zoo_completion/completion.json), [independent source/fold scores](../overnight_nov3/coach_round_6/zoo_review/scores.json), [coherence and examples](../overnight_nov3/coach_round_6/zoo_review/coherence.json), [coach report](../overnight_nov3/coach_round_6/REPORT.md), [reproduction](../overnight_nov3/coach_round_6/REPRODUCE.md).
