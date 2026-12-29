# Round 27827 — source-audited NHL scorer equation

## Head coach

R27826 improved a starting-pitcher count score against a simple baseline but left severe high-probability overconfidence, no authentic prices and no independent blind holdout. The continuing sequence of exposed historical tests and weak comparators is not evidence of an executable edge. A substantive individual critique of every earlier report remains unfinished. This round repaired the evidence trail for an **aborted, unscored** equation, with a new registration and explicit source exclusions. It did not revise the old preregistration.

The [preregistration](PREREG.md) considered six ideas and selected the idea bank's NHL shot-volume component. The equation uses previous goals and shots with a fixed shooting-rate prior; it is not an xG model or an estimated optimal parameter. Five other ideas remain untested by this study.

## Source failure and custody

The earlier R27823 study retrieved 150 logs but aborted before computing scores because one generic validator failed. This round's [integrity diagnostic](source_audit.json) found **three** impossible goals-versus-shots records affecting three players, including one evaluation-season record. Official game-box requests to corroborate them returned HTTP 403; no data correction or explanation was assumed. The full response was retained in [source_audit.json.gz](source_audit.json.gz) before the new protocol was committed. All three affected players and their entire histories were excluded. This exclusion was selected after source inspection, so the resulting sample is conditional on that inspection and can be biased. The remaining source passed the registered validity checks. It is not proven free of subtler source errors or corrections.

The archived game logs were retrieved before the new registration, so the evaluation outcomes were already accessible and **this is not a blind test**. The protocol and planned look were committed as `f4fc997df` before running the scoring code; the original R27823 aborted record remains intact. The analysis code was committed as `27ced1449`. Its imported R27823 helper matched committed code `1cb686290` at scoring review. Input hashes are in the preregistration and [results](results.json); they were checked before and after scoring. The [scored look](../../codex_manager/look_ledger/NHL_R27827_SCORER_GOALS_SCORED.jsonl) records one family and sample look, with the prior attempt explicitly aborted, not scored. No additional variants, windows or sensitivity tests were run.

## Walk-forward result

The fixed 2022–23 points leaders define the cohort; **47 players, 5,953 player-games and 1,954 games** remain after quarantine and excluding games in the three prior rink-study samples. There are 3,047 appearances in 2023–24 and 2,906 in 2024–25. A total of 1,064 earlier rink-study game IDs were excluded, removing 1,095 target player-games. Both equations use only up to 20 strictly earlier appearances (minimum ten); earlier games within a test season may update later predictions. Each player-game receives equal weight. Player participation is retrospectively known and the cohort consists of historically selected high scorers.

| Score | Recent-goal baseline | Shot-volume candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.219158 | 0.216814 | −0.002344 | [−0.003281, −0.001439] | 0.000400 |
| Log loss | 0.632764 | 0.625803 | −0.006961 | [−0.009447, −0.004541] | 0.000400 |

Both improvements survive the registered two-metric Holm correction. The intervals are unadjusted, from 5,000 whole-game bootstrap draws; they do not account separately for repeated players or dates, the source-driven quarantine or the much broader adaptive research search. The candidate averaged **29.67%** against an observed **32.32%** goal rate; the baseline averaged **31.76%**. No candidate prediction fell in the 70–90% band, so this supplies no evidence about high-probability leg calibration. A small improvement against a basic recent-goal baseline does not establish market value, current lineups, contract eligibility or robustness to source errors.

Two synthetic tests passed for prior-only history, earlier-study game exclusion, game clusters, finite scores and Holm bounds. They do not establish feed completeness or prove exact real-world pregame availability. No Kalshi asks, fees, size, fill or contract settlement were matched; market log loss, ROI and executable edge are unavailable. No model or coefficient is promoted or wired live.

## Scoreboard and open work

NHL player 1+ goal, exposed 2023–25 historical appearance-conditioned cohort: candidate log loss **0.625803**, Brier **0.216814**, predicted **29.67%**, observed **32.32%**; market score and ask ROI unavailable. No priced 750x+ paper ticket, joint probability, fill-adjusted EV or paper hit was produced. Gross fair break-even at 750x/1000x is 0.1333%/0.1000% before costs. The [round scoreboard entry](SCOREBOARD_ENTRY.md) records this result. The shared scoreboard already contained unrelated working-tree changes, so it was appended but its other changes were not staged or committed.

The existing as-of A1/A3/A4 coefficient protocol is formally reported unfit and unscored under its unchanged 30-distinct-slate and coverage gates; this does not waive or retire it. No fwd_dec3 gate was checked, and no sealed outcome, live DB, real-bet data, placement code or protected process was accessed. No bets or orders were placed. Disk free was about 7.7 GiB, below the 25 GiB trigger; the sole derived archive made here is 247 KiB compressed, with no bulky round-owned files to archive and no deletion.
