# Round 27858 — receiver role uncertainty

## Head-coach review

R27857's tight-end slope improved a weak no-slope baseline on exposed history, but no matched price, verified availability or player-line settlement supported an economic claim. Repeated historical model-only tests leave the core market question unanswered. The [preregistration](PREREG.md) considers five ideas and picks one new role-uncertainty equation. Individual substantive critiques of all prior rounds remain unfinished.

## Result

The fixed 25% shrink toward 50% **made both probability scores worse**, and did not meet the registered improvement rule. The target is whether a wide receiver who appeared on offense played at least half of offensive snaps. The 298 evaluated appearances comprise 80 players in 218 games, with 149 appearances in each of 2024 and 2025. The baseline mean was **36.64%**, the shrink candidate **39.98%**, and observed frequency **33.22%**.

| Score | Baseline | Shrink | Shrink − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.126780 | 0.142891 | +0.016111 | [+0.010272, +0.021462] | 0.000400 |
| Log loss | 0.421502 | 0.465628 | +0.044126 | [+0.027332, +0.059585] | 0.000400 |

Lower is better. Holm-adjusted two-sided p-values indicate deterioration relative to this baseline, not a successful improvement. The unadjusted percentile intervals use 5,000 whole-game bootstrap draws. They do not separately capture repeated players, teams, weeks, source revisions or the wider adaptive search. The candidate's descriptive 70–90% band had only 36 appearances, mean probability **74.64%** and observed **91.67%**; this small selected group is not evidence for a calibration adjustment.

The test implements the IDEAS_BANK suggestion about rookie role uncertainty using **first observed in the 2020–25 files** as an imperfect proxy. It does not establish that these players were rookies; players absent from the archive earlier can be misclassified. Only the first observed season, first observed in 2024 or 2025, and appearances with 2–5 earlier qualifying receiver appearances were scored. Predictions used only earlier weeks, with prior evaluation-season appearances allowed to update later predictions. The 2024–25 seasons are chronological out-of-fit evaluation, but the archive has been exposed and the equation has fixed coefficients rather than a trained model. The 950 qualifying first-observed appearances yield 298 evaluated appearances; no duplicate eligible receiver rows were found among 15,790 valid receiver rows. No same-week outcomes enter forecasts.

Participation is known retrospectively: the test excludes inactive players and players without offensive snaps. It cannot predict availability or establish a player-prop result. No time-certified Kalshi asks, fees, settlement mapping, depth or fills were joined, so market log loss, executable edge and paper ROI are unavailable. No model is promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27858_WR_ROLE_SHRINK_LOOK.jsonl) were committed as `a8613c16a` before scoring. [Code and synthetic tests](study.py) were committed as `33880a815`; two tests passed, checking the equation, first-observed classification, duplicate handling, and current-outcome isolation. Input hashes matched before and after the single scoring run. [Results](results.json) and the [scored ledger entry](../../codex_manager/look_ledger/NFL_R27858_WR_ROLE_SHRINK_SCORED.jsonl) preserve this exploratory look. The identified family and sample have one scored look; earlier unindexed work cannot be ruled out. No variants were scored.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records this model-only result. The shared scoreboard has pre-existing staged and unstaged changes from other work and was not modified or staged here. No new priced 750x+ ticket or paper hit, joint chance, market comparison or ROI was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. The as-of A1/A3/A4 coefficient study remains unfit and unscored under its existing gates.

No sealed outcomes, fwd_dec3 gate check, live databases, real-bet files, placement code or protected processes were accessed. No bets or orders were placed. Free space was approximately 6.9 GiB at the end of the study, below the 25 GB threshold; this round created no bulky derived files suitable for compression, and deleted nothing. Only the preceding round received a substantive individual review; reviewing every prior report and broad regrading were not completed.
