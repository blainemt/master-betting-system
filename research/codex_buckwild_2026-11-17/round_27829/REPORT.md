# Round 27829 — NHL shot-count distribution

## Head coach

R27828 found no adjusted improvement for assist counts, used exposed data and had no matched ask. Repeated target changes on a shared archive and comparisons with simple baselines cannot establish a tradable edge. An individual substantive critique of every prior round remains unfinished. This round's [preregistration](PREREG.md) considered six directions and tested one fixed shot-count equation; none of the other ideas was tested.

## Walk-forward result

The fixed negative-binomial candidate improved both scores for 4+ shots but not for 2+ shots after the preregistered four-comparison Holm adjustment. Evaluation covers **5,953 appearances in 1,954 games by 47 skaters**, including 3,047 appearances in 2023–24 and 2,906 in 2024–25. For each appearance, both distributions use the same smoothed mean of up to 20 strictly earlier appearances, with a minimum of ten. The 2022–23 season initializes history; earlier games in either evaluation season update later predictions. Both evaluation seasons and source outcomes were previously exposed: predictions are chronologically out of fit but **not a blind or independent holdout**.

| Shots on goal | Score | Poisson | Negative binomial | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---:|---|---:|
| 2+ | Brier | 0.181559 | 0.183152 | +0.001594 | [+0.000150, +0.003005] | 0.1160 |
| 2+ | Log loss | 0.546140 | 0.548793 | +0.002653 | [−0.001888, +0.006979] | 0.4979 |
| 4+ | Brier | 0.203309 | 0.201802 | −0.001507 | [−0.002340, −0.000696] | 0.0060 |
| 4+ | Log loss | 0.593511 | 0.589514 | −0.003997 | [−0.006015, −0.002005] | 0.0032 |

Lower loss is better. The 2+ Brier interval excludes zero but its Holm-adjusted comparison does not meet the 5% threshold. The percentile intervals are unadjusted, based on 5,000 paired whole-game bootstrap draws. They do not separately address repeated players, shared dates, estimated-history uncertainty, source selection, or this larger adaptive research program.

For 2+, the candidate averaged **68.97%** versus **73.85%** observed. Its descriptive 70–90% band contained **2,989 appearances**, averaging **77.99%** versus **82.13%** observed. For 4+, its mean was **32.88%** versus **32.24%** observed; only **five** predictions were in the 70–90% band, far too few for calibration inference. Bands are descriptive and correlated, not additional hypothesis tests.

Three players were quarantined after earlier source inspection found impossible goals/shot records, including an evaluation-season record; that post-inspection exclusion can bias selection and does not establish that the rest of the source is error-free. Earlier rink-study game IDs were excluded. Actual participation was known retrospectively. Source receipt and correction timing, confirmed lineups and settlement mapping were not authenticated. No contemporaneous Kalshi asks, fees, size or fills were joined, so market score, paper ROI and executable value are unavailable. **No model or ticket rule is promoted or wired live.**

## Custody, checks and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NHL_R27829_SHOTS_LOOK.jsonl) were committed as `018d5b745` before scoring; implementation and synthetic tests were committed as `9dffcc843`. Two direct synthetic tests passed for strictly prior history, exclusion, same-day ambiguity, finite scores and Holm bounds. Two pytest launches were interrupted during slow filesystem discovery; no tests ran in those launches. Hashes matched before and after scoring, the prior validator matched its committed version, and [results](results.json) record exact scores and hashes. The [scored ledger record](../../codex_manager/look_ledger/NHL_R27829_SHOTS_SCORED.jsonl) conservatively counts the earlier goal and assist studies on the same player-games, making this the **third and final overlapping sample look**; no further variant or window on that sample is authorized. The runner refuses a second score.

NHL player shots, model-only exposed history: 2+ log loss/Brier **0.548793 / 0.183152**, 4+ **0.589514 / 0.201802**. The [scoreboard entry](SCOREBOARD_ENTRY.md) includes calibration and baseline; the shared scoreboard already contained unrelated unstaged edits, so those changes were not committed by this round. No priced 750x+ paper ticket, joint probability, fill-adjusted EV or new paper hit was produced. Gross fair break-even chance before costs is 0.1333% at 750x and 0.1000% at 1000x. Aggregate real/paper-leg regrading and individual critiques of all prior rounds remain unfinished.

The existing A1/A3/A4 as-of coefficient protocol remains formally unfit and unscored under its unchanged 30-slate and coverage gates; this is not a waiver or retirement. The requested clock comparison, player-line reliability proposal and NHL v2 grade/v3 test were already completed in R27761, alt-line lane R74 and R27760 respectively. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed, and no orders were placed. Free disk was approximately 7.6 GiB, below the 25 GiB trigger; this round created no bulky derived files to compress, and nothing was deleted.
