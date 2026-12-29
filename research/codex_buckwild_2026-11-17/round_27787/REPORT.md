# Round 27787 — college player rebound distributions

## Head-coach review

R27786 beat a simple blocked-shot comparator on exposed NBA appearances, but its 70–90% predictions were overconfident and no prices were authenticated. Earlier rounds repeatedly recycled observations, mistook unpriced forecasts for edges, or substituted status updates for progress. This round tests one distinct distribution and keeps the economic conclusion separate. A substantive individual critique of every prior report remains unfinished. The [preregistration](PREREG.md) considered five other hypotheses; only the rebound count equation was tested.

## Walk-forward historical result

The protocol and planned look were committed as `75f9d9826`, with a wording correction committed as `78af68b94`, before accessing the selected outcomes. For each college player, both probabilities use the mean of up to ten valid prior appearances, at least seven, strictly before the target date. The comparator is Poisson; the candidate is negative binomial with the same mean and variance `mu + 0.15 mu²`. The dispersion is a fixed research adaptation of the idea bank's heteroscedastic-count idea, not a fitted coefficient.

Evaluation covers **216,161 appearances, 6,735 players and 12,587 games** in encoded seasons 2025 and 2026; encoded 2023 and 2024 provide initial history. Earlier evaluation-season appearances may inform later forecasts. The seasons were already researched, so this is chronological out-of-fit evaluation on exposed history, not an independently blinded holdout. Of 799,664 input rows, 296,929 failed validity checks, 42 were removed as duplicate player-date records, and 286,532 were training or had insufficient history. Source hashes and exact counts are in [results.json](results.json).

| Event | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 3+ rebounds | Brier | 0.196312 | 0.193667 | −0.002645 | [−0.002811, −0.002475] | 0.000800 |
| 3+ rebounds | Log loss | 0.590129 | 0.576210 | −0.013919 | [−0.014606, −0.013207] | 0.000800 |
| 6+ rebounds | Brier | 0.127840 | 0.125700 | −0.002139 | [−0.002273, −0.002006] | 0.000800 |
| 6+ rebounds | Log loss | 0.424985 | 0.408310 | −0.016675 | [−0.017337, −0.016020] | 0.000800 |

Difference is candidate minus comparator; lower is better. All four comparisons favor the candidate after the preregistered four-test Holm correction. Unadjusted percentile intervals use 5,000 whole-game bootstrap draws; games sharing dates or repeated players are not separately clustered, and the p-values do not account for the broader adaptive research search. The comparator is simple, and this does not establish that the fixed dispersion is optimal.

At 3+, candidate mean was **50.44%**, versus **53.39%** observed; its 70–90% band averaged **79.76%**, versus **79.64%** hits across **52,372** selected appearances. At 6+, overall candidate mean was **18.79%**, versus **19.88%** observed; the 70–90% band averaged **77.05%**, versus **76.49%** hits across **5,274** selected appearances. These dependent, selected subsets are descriptive and do not establish general calibration.

The data condition on recorded appearances; they do not establish pregame availability, roster selection, source receipt times, stat corrections, or contract void and settlement rules. There are no matched contemporaneous Kalshi asks, depth, fees or fills. Market log loss, paper ROI, and executable edge are unknown. **No promotion or live wiring.** This is the first registered look for the specified college player rebound count family and sample; earlier team-winner rebound studies are distinct, but older unindexed research cannot be ruled out.

## Custody and checks

[Study code](study.py), [results and source hashes](results.json), planned and scored ledger records, and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve the result. Three synthetic tests passed for prior-only features, duplicate player-date exclusion, probability bounds, Holm adjustment, and game-bootstrap output. The runner refuses to rerun once the scored record exists. Reproduction requires respecting the one-look rule and comparing input hashes rather than rerunning this same registered look.

No priced 750x+ paper ticket or paper hit was produced. Joint probability and fill-adjusted ROI remain unknown; gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before fees. The shared scoreboard was appended, but its extensive pre-existing working-tree changes are not staged; the round entry is separately committed.

The already-open as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its unchanged 30-slate and coverage conditions. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. Available disk varied from roughly 3.8 to 17 GiB, below the 25 GiB threshold; this round generated no bulky finished derived files to compress and deleted nothing.
