# Head coach: fixing the ranking did not beat the price

R1219's expanding cap improved raw tail forecasts but lost to the ask and could reverse the order of probabilities at 90%. NBA-maker R164 tried a monotonic fit on one split; it also lost. This round extends both with a monotonic fit on expanding earlier dates. **It still loses to the ask and existing engine. NOT_GO; no model change.** Reusing a heavily searched archive produces **zero new independent forward legs**.

The [protocol](PREREG.md) was committed as `1f82eea19` before fitting. For each November 19–27 test date, a pooled nondecreasing isotonic mapping was fitted to raw p ≥70% on available earlier November 6–27 grades. Scores and model/quote observations were already exposed in prior studies. This is a chronological split, **not an untouched holdout or a new prospective score**. Earlier slate dates do not by themselves establish that their grades were available before each next-day original quote. This test also does not reconstruct the manager's 103-side warning: that was a November 29 mixed-market aggregate, not established as player-only; its seal-disjointness has not been established and those grades were not opened.

| Raw p >90%: 731 sides, 608 wins, 124 ticker-derived event-day proxies, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 93.52% | −10.35 pp | .15492 | .68481 |
| Expanding isotonic | 82.73% | +0.45 pp | .14004 | .45343 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Candidate minus ask log loss is **+.04227**, proxy-game bootstrap 95% interval **[−.00322, +.09416]**; versus incumbent **+.04373 [−.00100, +.09751]**. Positive means candidate is worse. Date-cluster intervals are [−.00216, +.10715] and [−.00070, +.10576], respectively. The intervals fix fitted predictions, omit fitting and search uncertainty, have only nine dependent test dates, and use unverified event keys rather than authenticated games. They do not establish a significant difference or an edge. All log losses clip probabilities to [.001, .999]; the raw value is therefore not directly comparable to R1219's 1e−6-clipped raw loss.

| Raw band | Sides / wins | Raw / isotonic / ask mean p | Raw / isotonic / ask Brier | Raw / isotonic / ask log loss |
|---|---:|---|---|---|
| 70–<80% | 3,061 / 2,294 | 75.03% / 74.93% / 75.30% | .18643 / .18682 / .17976 | .55937 / .56042 / .54174 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 81.33% / 82.96% | .14917 / .14872 / .14478 | .47619 / .47404 / .46247 |
| 70–90% combined | 5,974 / 4,678 | 79.69% / 78.05% / 79.03% | .16826 / .16824 / .16271 | .51881 / .51830 / .50309 |

The high tail maps to approximately **82.5–83.0%** across the nine fits, regardless of forecast strength. The isotonic mapping is nondecreasing within p ≥70%, but the join to the unchanged lower band can jump, and it does not establish coherent probabilities across different players or markets. The extrapolated fitted value at exactly 70% fell to **0.1%** on the last four dates due to an extreme endpoint; this is an instability, not a usable forecast. The fit's training sizes range from 6,669 to 12,115 sides and its dated input hashes, missing files and knots-at-selected-probabilities are in [results.json](results.json). Current engine parameters are applied retrospectively, not established as historical parameters in force. `MODEL_CAP=0.95` treats p at or above the threshold as missing and falls back to ask in applicable `leg_prob` cells; it is not a universal ceiling.

| Raw p >90%, player props | Sides / wins | Isotonic / ask log loss | Hypothetical net / cost at recorded ask + fee |
|---|---:|---:|---:|
| NBA | 300 / 230 | .55575 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44663 / .44074 | +$4.02 / $209.98 |
| NHL points | 175 / 164 | .28799 / .25774 | +$8.22 / $155.78 |

All fixed high-band sides cost **$608.90** and hypothetically lose **$0.90 (−0.15%)**, using one contract per recorded ask plus a rounded-up 7% quadratic fee proxy. At ask +1 cent capped at 99 cents and recomputed fees, they cost **$616.02** and lose **$8.02 (−1.30%)**. Fixed-selection P&L does not change merely because the model probability changes. Prices, timing, depth, event identity, settlement semantics and actual fills were not independently authenticated. Related rungs and sides share outcomes; sport and market splits are descriptive, not separate discoveries. Per-market figures are in [results.json](results.json).

R1209–1211 and playbook-claims R164 already scored exposed fatigue, streak and coaching proxies, not a genuinely forward, authenticated coefficient test. Existing R803 is formally **WAITING** under its December 18 noon Pacific minimum and its original finality, venue-rule and overlapping-seal gates; it was not opened, retired or scored. The December 2 CBB freeze awaits finals after its first scheduled 8:00 AM Pacific tip, plus its own identity, settlement and applicable seal checks. No new forward cohort was opened.

Parlay readiness: **0 new independent forward legs, 0 newly built 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x/1000x payouts require win probabilities above **0.1333%/0.1000%** before costs; actual fill haircut, calibrated joint probability and full-day ticket totals are unknown.

Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1220/score.py`. The independent [verify.py](verify.py) used SciPy weighted isotonic regression on grouped distinct p values and reconciled all nine fits' 95% predictions, the 731-tail-side aggregate Brier/log loss, game-key count and paper dollars. It does not verify custody, actual game identity or execution. The requested individual critique of every historical report and full consolidation were not completed; broad report inventory is not a scientific critique. About **15 GiB** was free; this round created only small derived files, and no other worker's files were compressed or deleted. No bets, orders, RFQs, tickets, protected-service changes or push.
