# Round 27811 — MLB game-total shared shock

## Head-coach review

R27810 improved only one score using a fixed joint adjustment on exposed data; retrospective player selection and absent prices prevented a betting conclusion. Earlier window hopping, weak baselines and status-only rounds also failed to show an executable edge. This round fixes one probability equation in advance and reports its limits. A substantive individual critique of every prior round remains unfinished.

## Historical comparison

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27811_GAME_TOTAL_LOOK.jsonl) were committed as `5b364977b` before the study read the selected historical scores. The idea bank's team-total asymmetry and game-total-tail proposal motivates the test. R27807's earlier-date team scoring and opponent runs-allowed histories supply two means. Both models use identical negative-binomial team margins: the baseline assumes independent team scoring shocks, while the candidate assumes a fixed shared gamma shock. The target is **10 or more total runs**; the candidate's covariance is assumed, not estimated. Six hypotheses considered appear in the preregistration; only this one is tested.

| Metric | Independent shocks | Shared shock | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.237720 | 0.236586 | −0.001135 | [−0.001495, −0.000757] | 0.000400 |
| Log loss | 0.668779 | 0.666244 | −0.002535 | [−0.003332, −0.001715] | 0.000400 |

Lower is better; both improvements meet the registered Holm rule. There were **4,736 games**: 2,367 from 2024 and 2,369 from 2025. The observed 10+ rate was **38.39%**, versus **39.28%** predicted by independence and **38.97%** by the shared-shock candidate. No candidate forecast was in the 70–90% band. Earlier dates, including earlier evaluation games, feed later predictions. The same-date team conflict exclusion removes 322 games, including doubleheaders; the data comprise games scheduled for nine innings and final recorded scores, which may include extra innings. The 5,000-draw bootstrap resamples games; it does not account separately for shared teams, dates, estimation uncertainty or the broader adaptive research program.

These seasons and outcomes were already exposed, and the design follows two previous analyses on the same sample. It is a chronological out-of-fit test, **not an independent blind holdout**. The result does not establish the true degree of dependence: marginal misspecification or other errors can also affect total scores. It has no authenticated contemporaneous Kalshi asks, fee, size, fills or settlement-rule mapping. Market log loss, paper ROI and executable edge are unavailable; no model or coefficient is promoted or wired live.

## Custody and scoreboard

The [scored look](../../codex_manager/look_ledger/MLB_R27811_GAME_TOTAL_SCORED.jsonl) records the **third and final look** on the overlapping R27807/R27809 team-run sample, now closed. Do not test another variant or window on that sample, even though this target differs. Source hashes and counts match R27807, and the committed preparation script was verified. [Results](results.json) and [study.py](study.py) record details; the study refuses a second score. Two synthetic tests passed for convolution, the shared-shock formula, pairing, invalid inputs and score arithmetic.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the historical MLB game-total scores. The shared scoreboard already has unrelated working-tree edits and was not included in this round's commit. No priced 750x+ ticket or paper hit was produced; fill-adjusted joint probability and ROI are unavailable. Gross fair break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x, before costs.

The existing as-of A1/A3/A4 coefficient preregistration remains formally **unfit and unscored** under its original 30-slate and coverage gates, as documented in [the coefficient report](../../codex_manager/builds/2026-12-08_altcoef_wf/REPORT.md). No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed. Free disk fell from roughly 22 GB to 5 GB during the round; this round created no bulky derived files to compress, and did not delete or archive others' files.
