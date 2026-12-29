# Round 27806 — defensive-lineman sack calibration

## Head-coach review

R27805's joint-fumble candidate beat independence, but both margins underestimated the events; the result did not prove dependence or an edge at a price. The wider sequence keeps extracting small differences from exposed historical data and has not demonstrated executable value. The next drill is prospective capture and price-matched evaluation, not another variant on a closed sample. A substantive individual critique of every earlier round remains unfinished. The [preregistration](PREREG.md) lists six candidate ideas and selects one.

## Result

The idea bank proposes isotonic calibration. For each 2024–25 NFL regular-season week, this test fits isotonic regression to the same raw gamma-Poisson sack-event probability and compares it with R27796's Platt calibration, using only earlier weeks. The event is a selected defensive lineman recording at least half a sack. There were **2,170 player-games, 227 players and 544 games**, with 36 test folds. Initial training used 2,170 earlier player-games and the final fold used 4,276. R27796's Platt scores were reproduced exactly. The selected player appearances and historical seasons have already been exposed; the test is chronological and out of fit, but not an independently blinded held-out test.

| Metric | Platt | Isotonic | Isotonic − Platt | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.200093 | 0.199418 | −0.000675 | [−0.001872, +0.000601] | 0.5751 |
| Log loss | 0.589475 | 0.588581 | −0.000893 | [−0.006488, +0.006425] | 0.7846 |

**Neither comparison meets the preregistered improvement criterion.** Isotonic averaged 30.70%, Platt 30.87%, and the recorded hit rate was 28.80% (625/2,170). No isotonic forecasts fell in the inclusive 70–90% band. Confidence intervals are unadjusted and resample entire games 5,000 times; they do not separately account for repeated players, week shocks, refitting uncertainty or selection across the broader research program.

The sample's top-two selection conditions on retrospectively recorded appearances, not a verified pregame roster. Source receipt timing, corrections and contract void terms were not authenticated. No timestamp-matched Kalshi asks, depth, fees or fills were joined; market log loss, paper ROI and executable edge are unavailable. This result does not support model promotion or live wiring.

## Custody and scoreboard

The protocol and [planned look](../../codex_manager/look_ledger/NFL_R27806_DL_SACK_ISOTONIC_LOOK.jsonl) were committed as `2444b48bf` before this round opened the historical outcomes. The [study](study.py) checks committed registration, six input hashes, selected player identities, prior look counts and comparator scores; [results](results.json) retain the counts and hashes. Two synthetic tests cover same-week isolation and finite clipped scores. The [scored entry](../../codex_manager/look_ledger/NFL_R27806_DL_SACK_ISOTONIC_SCORED.jsonl) records this as the **third and final** look on the overlapping sample; do not reopen it or shift its window.

The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its 30-slate and input-coverage gates. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. The broad consolidation was not performed in this single-item round. A [scoped scoreboard entry](SCOREBOARD_ENTRY.md) avoids staging unrelated shared-scoreboard changes. No priced 750x+ ticket or paper hit was produced. At fair gross odds, 750x and 1000x require win probabilities of 0.1333% and 0.1000% respectively before costs; joint probability and fill-adjusted EV remain unavailable. Free disk was approximately 4.6 GiB, below the 25 GB trigger; this round produced no bulky derived files to compress and deleted nothing.
