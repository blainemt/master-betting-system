# Wave B — NBA table-stakes feature implementation

Completed 2026-10-30 16:49 PDT. **No feature promoted; incumbent retained.**

Implemented all nine groups for five stats (points, rebounds, assists, threes, PRA), plus the combined candidate in isolated research code. No live model, gate, probability artifact, list, list-snapshot row, bet file, routine, cron or process was changed. No network calls, orders, RFQs, authenticated calls, paid Odds API, commits or pushes. Databases were opened using `file:...?mode=ro`. No Oct30 live_snipe paths were read or modified.

## Input validity repair

Initial raw-union results were invalid for roster context: All-Star Team Stars/Team Shaq/World rows created false trade transitions. The existing production v2 schedule filter already rejects those games. This audit now uses the same independently cached regular-season eligibility, real franchise IDs1–30 and Cup-championship exclusion for every feature group; see B_INPUT_REPAIR.md. Frozen contract/calibration inputs were preserved, all parameters unchanged, and every feature/combined/historical test was rebuilt. Pre-repair results are disclosed in B_PRE_FIX_results.json and B_PRE_FIX_input_audit.json but do not support promotion. This also identifies a remaining exhibition-history gap in the legacy fallback and projection_v4 raw loader; no unvalidated live change was made.

## Incumbent and chronology

The registry serves cached v2 distributions when available and otherwise uses the legacy NBA model. V2 already has recent means/EWMAs, minutes/starter trends, usage share, opponent-position defense, pace, rest/back-to-back and home features; these tests measure new residual increments for weak coverage rather than claiming those inputs are absent. V2 has no pregame teammate redistribution or explicit trade reset. The legacy fallback uses last10 minutes × last25 stat/minute rate, shrunk by 150 league minutes; shipped NB shapes are PTS/REB/AST/3PM=2/4/2/4. V2 supports PRA jointly; the legacy fallback and floor stack do not. This wave includes PRA using observed joint P+R+A counts and its own residual slopes; NB4 is only the prespecified PRA odds-increment reference, while the saved v2 probability remains the anchor (B_PRA_PROTOCOL.md). Production also exposes cal_blend by side/league. Candidates preserve each saved raw served probability and add an NB log-odds increment from the earlier-trained mean correction. Both arms use the identical current calibration algorithm fitted exclusively on earlier PT dates with grades available before the earliest test capture. Today’s fitted artifact is never applied backwards. Archived `cal_p`, where present, is a separate comparator. This is a retrospective chronological replay of the current recipe, not a claim that every historical calibration parameter was archived.

Fixed ridge100/no intercept; separate stat slopes; clipped relative-count residual target [-3,3], correction ±30%; fits before the first of each test month. Last3/5/10 rates use 150-minute shrinkage to a season prior, itself shrunk by450 career minutes, and current-season n/(n+10). Other definitions and pre-score engineering clarifications are in [B_PROTOCOL.md](B_PROTOCOL.md). No candidate was tuned or selected on reported holdouts. Only earlier PT dates enter history. Reports must precede the decision; usage comes from prior known rotation, never target DNPs. First-game trades without prior roster evidence remain unidentified/excluded. Box corrections have no historic publication timestamps; played-only count training does not model DNP probability.

Prior measured dead ends were checked before design: W41 half-life5/trend.5 qualified Less on Oct28 had Brier gain −.00385 [−.01082,+.00351] and LL −.00586 [−.02208,+.01190]; W36 blowout mixture versus cal_blend was −.01040 [−.01608,−.00464] Brier for Less. W31 binary top-two OUT improved pooled pseudo points +.001801 but used a reconstructed comparator, 3,000 draws and failed floor/individual holdouts. These recipes were not retuned. This wave instead fits separate residual increments and a continuous usage-redistribution exposure, uses 4,000 game draws, and reports the current-recipe comparator. Earlier holdouts have been seen in past research; there is no claim of a fresh blind trial.

## Game-line coverage repair

The initial monthly environment fit had **zero** total/implied-total/spread coefficients: historical line snapshots begin in Oct2026, after its Oct1 training cutoff. Its measured signal is pace only. A separate preregistered repair ([B_GAME_LINES_PROTOCOL.md](B_GAME_LINES_PROTOCOL.md)) fits only the four line terms daily on strictly earlier PT dates, with >=200 player-games / >=10 games and a four-hour post-tip availability embargo. It has 450 rows/25 games before Oct28 and 695/37 before Oct29; earlier dates lack enough training. `game_lines_daily` tests that increment; `combined_daily_lines` adds it to the frozen original combined offset. Neither passes the joint loss CIs. These are additional disclosed chronological tests after the initial pace result was known, with no grid or holdout parameter selection.

## Coverage

- Cached positive-minute history: 80,628 player-games, 2023-10-24 through 2026-10-29; 77,561 eligible training rows. All available earlier seasons train the corrections.
- Injury inputs: 39,512 archived publication-time rows and 10,481 recorded snapshots. Same-season rotation requirements leave opening-week gaps.
- Matched reporting cohorts: `{"forecast_v1": 1328, "forecast_v2": 1756, "frozen_list": 419, "pick_log": 3298}`. They overlap and are never pooled into a larger promotion sample.
- Feature exclusions: `{"short_history_or_prior_team_not_in_schedule": 1137}`. Unsupported/missing inputs: `{"non_model": 434}`.
- Projection_v4 panels, accuracy reports, pick_tracking settlements, iteration outputs and the Oct29 final postmortem were inventoried in B_source_inventory.json. The three Oct29 NBA final boxes are already present in raw history. Settlements and postmortem boards overlap pick_log; they do not provide independent additional forecasts. Archived forecast_v1/v2 and frozen-list cohorts appear separately in B_DETAILS.md. Prior-season actual-line research replay appears there too.

## Per-feature primary OOS decisions

Affected rows only: unchanged rows do not dilute effects. All gains are incumbent minus candidate. A 95% CI must exclude zero above zero for both losses. This wave also checks per-stat/side/date safety and top10 ranking; a positive historical research panel cannot waive a failed served-forecast test.

| Feature | Decision | N / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Top10 hit before → after; gain CI |
|---|---|---|---|---|---|---|
| form | NOT PROMOTED | 1872 / 17 / 3 | +0.000098 [-0.000035, +0.000240] | +0.000216 [-0.000060, +0.000509] | 0.019796 → 0.017944 | 96.67% → 96.67%; [+0.000000, +0.000000] |
| minutes | NOT PROMOTED | 3259 / 28 / 4 | -0.000196 [-0.002288, +0.001726] | -0.000844 [-0.006239, +0.003856] | 0.031139 → 0.031659 | 82.50% → 85.00%; [-0.049107, +0.108113] |
| injury | NOT PROMOTED | 1818 / 28 / 4 | +0.000971 [-0.001283, +0.003288] | +0.002008 [-0.003210, +0.007120] | 0.034233 → 0.031921 | 87.50% → 87.50%; [-0.034726, +0.043017] |
| defense | NOT PROMOTED | 3298 / 28 / 4 | +0.000250 [-0.000472, +0.001182] | +0.000656 [-0.000979, +0.002843] | 0.031342 → 0.035139 | 85.00% → 87.50%; [+0.000000, +0.086957] |
| environment | NOT PROMOTED | 3298 / 28 / 4 | +0.000326 [-0.000008, +0.000707] | +0.000784 [+0.000033, +0.001691] | 0.031342 → 0.031391 | 85.00% → 87.50%; [+0.000000, +0.086957] |
| rest | NOT PROMOTED | 3115 / 28 / 4 | +0.000157 [-0.001720, +0.002030] | -0.000523 [-0.005007, +0.003772] | 0.034079 → 0.038375 | 85.00% → 87.50%; [-0.003900, +0.079169] |
| home | NOT PROMOTED | 3298 / 28 / 4 | +0.000045 [-0.000028, +0.000130] | +0.000127 [-0.000045, +0.000319] | 0.031342 → 0.032212 | 85.00% → 85.00%; [+0.000000, +0.000000] |
| trade | NOT PROMOTED | 554 / 23 / 4 | +0.000089 [-0.000097, +0.000329] | +0.000242 [-0.000191, +0.000810] | 0.073055 → 0.069999 | 62.50% → 62.50%; [+0.000000, +0.000000] |
| line_history | NOT PROMOTED | 3298 / 28 / 4 | -0.000353 [-0.001032, +0.000323] | -0.000657 [-0.002128, +0.000848] | 0.031342 → 0.029834 | 85.00% → 85.00%; [-0.020148, +0.015246] |
| combined | NOT PROMOTED | 3298 / 28 / 4 | +0.000867 [-0.001178, +0.002910] | +0.001286 [-0.003431, +0.005954] | 0.031342 → 0.029551 | 85.00% → 87.50%; [-0.055563, +0.118182] |
| game_lines_daily | NOT PROMOTED | 1779 / 15 / 2 | +0.000054 [-0.001104, +0.001192] | +0.000187 [-0.002235, +0.002570] | 0.020590 → 0.013048 | 100.00% → 100.00%; [+0.000000, +0.000000] |
| combined_daily_lines | NOT PROMOTED | 1779 / 15 / 2 | +0.000609 [-0.001733, +0.002981] | +0.001393 [-0.003637, +0.006469] | 0.020590 → 0.004571 | 100.00% → 95.00%; [-0.150000, +0.000000] |

Environment/pace pooled joint loss gate: False. Less Brier gain: +0.000201 [-0.000158, +0.000626]. Oct22 Brier gain: -0.000142 [-0.000238, -0.000041]. Positive pooled evidence cannot waive failing side/stat/date checks. Original combined and combined-with-daily-lines decisions are reported independently above.

Each feature’s More and Less results for points/rebounds/assists/threes/PRA, every available PT holdout date, saved-raw and archived-calibration comparators, and secondary cohorts are in [B_DETAILS.md](B_DETAILS.md), with exact losses, CIs, counts and hit rates. Every fixed decile before/after, including empty bins, is in [B_RELIABILITY.md](B_RELIABILITY.md) and B_results.json. Whole-cohort realized hit rate is identical before/after because these are probability changes on the same graded rows; top10 re-ranking is the relevant changing hit-rate diagnostic. PRA is evaluated separately with observed joint counts. No probabilities were formed by summing marginal probabilities. There is no graded locked PRA forecast or retained historical C1 PRA panel; those missing auxiliary sources are disclosed.

The daily-line points subset is a positive score result worth disclosing: n=398/15 games/2 dates, Brier +0.001133 [+0.000213, +0.002296], LL +0.002353 [+0.000455, +0.004742]. It still fails ranking noninferiority: top10 hit 55.00%→60.00%, paired gain CI [-0.115568, +0.168314]; ECE 0.034145→0.047162. Both tails must stay coherent; a favorable More-only subset cannot justify changing just one complementary tail. No points-only or side-only variant is promoted.

## Calibration by affected-cohort decile

| Feature | Decile | N before / after | Mean p before → after | Realized hit before → after |
|---|---|---|---|---|
| form | 0–10% | 0 / 0 | NA → NA | NA → NA |
| form | 10–20% | 0 / 0 | NA → NA | NA → NA |
| form | 20–30% | 0 / 0 | NA → NA | NA → NA |
| form | 30–40% | 1 / 1 | 39.63% → 39.52% | 0.00% → 0.00% |
| form | 40–50% | 305 / 310 | 48.67% → 48.69% | 45.57% → 46.13% |
| form | 50–60% | 825 / 812 | 55.54% → 55.51% | 56.48% → 56.03% |
| form | 60–70% | 684 / 692 | 62.24% → 62.30% | 64.33% → 64.60% |
| form | 70–80% | 42 / 42 | 73.28% → 73.43% | 83.33% → 83.33% |
| form | 80–90% | 10 / 10 | 84.46% → 84.60% | 90.00% → 90.00% |
| form | 90–100% | 5 / 5 | 91.99% → 91.94% | 100.00% → 100.00% |
| minutes | 0–10% | 4 / 2 | 7.47% → 4.63% | 75.00% → 100.00% |
| minutes | 10–20% | 21 / 35 | 16.14% → 16.48% | 47.62% → 45.71% |
| minutes | 20–30% | 74 / 75 | 25.57% → 24.70% | 52.70% → 50.67% |
| minutes | 30–40% | 85 / 85 | 35.21% → 35.25% | 45.88% → 49.41% |
| minutes | 40–50% | 418 / 474 | 47.87% → 47.80% | 46.41% → 46.84% |
| minutes | 50–60% | 1444 / 1285 | 55.23% → 55.09% | 56.09% → 55.25% |
| minutes | 60–70% | 920 / 987 | 62.87% → 63.43% | 65.54% → 66.26% |
| minutes | 70–80% | 206 / 215 | 74.27% → 74.53% | 74.27% → 73.02% |
| minutes | 80–90% | 65 / 79 | 83.71% → 83.67% | 56.92% → 62.03% |
| minutes | 90–100% | 22 / 22 | 93.16% → 93.67% | 81.82% → 72.73% |
| injury | 0–10% | 0 / 2 | NA → 9.52% | NA → 0.00% |
| injury | 10–20% | 9 / 12 | 15.48% → 15.71% | 66.67% → 66.67% |
| injury | 20–30% | 29 / 29 | 25.25% → 25.03% | 51.72% → 48.28% |
| injury | 30–40% | 28 / 24 | 35.28% → 35.98% | 46.43% → 37.50% |
| injury | 40–50% | 285 / 351 | 48.40% → 48.26% | 45.61% → 45.87% |
| injury | 50–60% | 730 / 584 | 55.37% → 55.09% | 53.97% → 53.77% |
| injury | 60–70% | 621 / 691 | 62.51% → 63.25% | 65.86% → 65.99% |
| injury | 70–80% | 76 / 85 | 73.56% → 73.74% | 73.68% → 70.59% |
| injury | 80–90% | 27 / 25 | 83.80% → 83.38% | 59.26% → 64.00% |
| injury | 90–100% | 13 / 15 | 93.39% → 93.44% | 84.62% → 80.00% |
| defense | 0–10% | 4 / 3 | 7.47% → 6.84% | 75.00% → 100.00% |
| defense | 10–20% | 21 / 20 | 16.14% → 15.61% | 47.62% → 40.00% |
| defense | 20–30% | 74 / 77 | 25.57% → 25.32% | 52.70% → 57.14% |
| defense | 30–40% | 85 / 83 | 35.21% → 35.13% | 45.88% → 42.17% |
| defense | 40–50% | 419 / 472 | 47.87% → 47.75% | 46.54% → 45.97% |
| defense | 50–60% | 1463 / 1410 | 55.23% → 55.27% | 56.19% → 56.74% |
| defense | 60–70% | 938 / 941 | 62.85% → 62.92% | 65.57% → 65.78% |
| defense | 70–80% | 206 / 198 | 74.27% → 74.28% | 74.27% → 72.22% |
| defense | 80–90% | 66 / 73 | 83.74% → 83.72% | 57.58% → 63.01% |
| defense | 90–100% | 22 / 21 | 93.16% → 93.54% | 81.82% → 80.95% |
| environment | 0–10% | 4 / 4 | 7.47% → 7.11% | 75.00% → 75.00% |
| environment | 10–20% | 21 / 21 | 16.14% → 16.04% | 47.62% → 38.10% |
| environment | 20–30% | 74 / 69 | 25.57% → 25.36% | 52.70% → 55.07% |
| environment | 30–40% | 85 / 87 | 35.21% → 34.98% | 45.88% → 45.98% |
| environment | 40–50% | 419 / 443 | 47.87% → 47.96% | 46.54% → 46.95% |
| environment | 50–60% | 1463 / 1501 | 55.23% → 55.27% | 56.19% → 56.23% |
| environment | 60–70% | 938 / 886 | 62.85% → 62.93% | 65.57% → 66.14% |
| environment | 70–80% | 206 / 199 | 74.27% → 74.35% | 74.27% → 73.37% |
| environment | 80–90% | 66 / 67 | 83.74% → 83.79% | 57.58% → 62.69% |
| environment | 90–100% | 22 / 21 | 93.16% → 93.43% | 81.82% → 80.95% |
| rest | 0–10% | 4 / 6 | 7.47% → 7.82% | 75.00% → 83.33% |
| rest | 10–20% | 21 / 33 | 16.14% → 16.25% | 47.62% → 51.52% |
| rest | 20–30% | 74 / 75 | 25.57% → 25.28% | 52.70% → 49.33% |
| rest | 30–40% | 85 / 87 | 35.21% → 34.88% | 45.88% → 42.53% |
| rest | 40–50% | 393 / 422 | 47.79% → 47.74% | 46.31% → 44.31% |
| rest | 50–60% | 1372 / 1178 | 55.22% → 55.87% | 56.20% → 55.77% |
| rest | 60–70% | 875 / 993 | 62.90% → 62.89% | 66.17% → 66.77% |
| rest | 70–80% | 203 / 211 | 74.29% → 74.47% | 74.38% → 73.46% |
| rest | 80–90% | 66 / 87 | 83.74% → 83.95% | 57.58% → 63.22% |
| rest | 90–100% | 22 / 23 | 93.16% → 93.30% | 81.82% → 73.91% |
| home | 0–10% | 4 / 4 | 7.47% → 7.49% | 75.00% → 75.00% |
| home | 10–20% | 21 / 21 | 16.14% → 16.15% | 47.62% → 47.62% |
| home | 20–30% | 74 / 73 | 25.57% → 25.52% | 52.70% → 50.68% |
| home | 30–40% | 85 / 87 | 35.21% → 35.18% | 45.88% → 48.28% |
| home | 40–50% | 419 / 423 | 47.87% → 47.91% | 46.54% → 46.10% |
| home | 50–60% | 1463 / 1459 | 55.23% → 55.25% | 56.19% → 56.27% |
| home | 60–70% | 938 / 941 | 62.85% → 62.88% | 65.57% → 65.57% |
| home | 70–80% | 206 / 204 | 74.27% → 74.42% | 74.27% → 74.51% |
| home | 80–90% | 66 / 64 | 83.74% → 83.85% | 57.58% → 57.81% |
| home | 90–100% | 22 / 22 | 93.16% → 93.17% | 81.82% → 81.82% |
| trade | 0–10% | 0 / 0 | NA → NA | NA → NA |
| trade | 10–20% | 5 / 4 | 17.17% → 16.51% | 40.00% → 25.00% |
| trade | 20–30% | 11 / 12 | 24.54% → 24.15% | 72.73% → 75.00% |
| trade | 30–40% | 5 / 5 | 34.47% → 34.47% | 40.00% → 40.00% |
| trade | 40–50% | 58 / 57 | 48.61% → 48.61% | 29.31% → 29.82% |
| trade | 50–60% | 235 / 233 | 55.42% → 55.37% | 51.91% → 51.93% |
| trade | 60–70% | 201 / 204 | 62.21% → 62.25% | 66.67% → 66.18% |
| trade | 70–80% | 25 / 25 | 74.29% → 74.41% | 80.00% → 80.00% |
| trade | 80–90% | 13 / 13 | 83.52% → 83.51% | 53.85% → 53.85% |
| trade | 90–100% | 1 / 1 | 91.51% → 91.58% | 100.00% → 100.00% |
| line_history | 0–10% | 4 / 3 | 7.47% → 7.14% | 75.00% → 100.00% |
| line_history | 10–20% | 21 / 23 | 16.14% → 16.16% | 47.62% → 47.83% |
| line_history | 20–30% | 74 / 66 | 25.57% → 25.48% | 52.70% → 51.52% |
| line_history | 30–40% | 85 / 92 | 35.21% → 35.11% | 45.88% → 46.74% |
| line_history | 40–50% | 419 / 438 | 47.87% → 47.95% | 46.54% → 48.40% |
| line_history | 50–60% | 1463 / 1486 | 55.23% → 55.23% | 56.19% → 56.19% |
| line_history | 60–70% | 938 / 917 | 62.85% → 62.91% | 65.57% → 65.54% |
| line_history | 70–80% | 206 / 184 | 74.27% → 74.34% | 74.27% → 73.91% |
| line_history | 80–90% | 66 / 70 | 83.74% → 83.66% | 57.58% → 60.00% |
| line_history | 90–100% | 22 / 19 | 93.16% → 93.40% | 81.82% → 78.95% |
| combined | 0–10% | 4 / 6 | 7.47% → 7.98% | 75.00% → 50.00% |
| combined | 10–20% | 21 / 44 | 16.14% → 16.30% | 47.62% → 43.18% |
| combined | 20–30% | 74 / 66 | 25.57% → 24.64% | 52.70% → 48.48% |
| combined | 30–40% | 85 / 90 | 35.21% → 35.00% | 45.88% → 44.44% |
| combined | 40–50% | 419 / 531 | 47.87% → 47.83% | 46.54% → 48.40% |
| combined | 50–60% | 1463 / 1197 | 55.23% → 55.16% | 56.19% → 54.80% |
| combined | 60–70% | 938 / 1035 | 62.85% → 63.78% | 65.57% → 66.57% |
| combined | 70–80% | 206 / 214 | 74.27% → 74.68% | 74.27% → 73.36% |
| combined | 80–90% | 66 / 91 | 83.74% → 83.91% | 57.58% → 65.93% |
| combined | 90–100% | 22 / 24 | 93.16% → 93.66% | 81.82% → 79.17% |
| game_lines_daily | 0–10% | 0 / 0 | NA → NA | NA → NA |
| game_lines_daily | 10–20% | 0 / 0 | NA → NA | NA → NA |
| game_lines_daily | 20–30% | 0 / 0 | NA → NA | NA → NA |
| game_lines_daily | 30–40% | 1 / 2 | 39.63% → 39.33% | 0.00% → 0.00% |
| game_lines_daily | 40–50% | 300 / 341 | 48.69% → 48.48% | 46.00% → 47.21% |
| game_lines_daily | 50–60% | 754 / 566 | 55.57% → 54.74% | 56.63% → 56.71% |
| game_lines_daily | 60–70% | 668 / 807 | 62.24% → 62.77% | 64.52% → 63.07% |
| game_lines_daily | 70–80% | 41 / 46 | 73.27% → 73.55% | 82.93% → 80.43% |
| game_lines_daily | 80–90% | 10 / 12 | 84.46% → 84.24% | 90.00% → 91.67% |
| game_lines_daily | 90–100% | 5 / 5 | 91.99% → 92.20% | 100.00% → 100.00% |
| combined_daily_lines | 0–10% | 0 / 0 | NA → NA | NA → NA |
| combined_daily_lines | 10–20% | 0 / 0 | NA → NA | NA → NA |
| combined_daily_lines | 20–30% | 0 / 0 | NA → NA | NA → NA |
| combined_daily_lines | 30–40% | 1 / 2 | 39.63% → 39.11% | 0.00% → 0.00% |
| combined_daily_lines | 40–50% | 300 / 411 | 48.69% → 48.54% | 46.00% → 48.42% |
| combined_daily_lines | 50–60% | 754 / 510 | 55.57% → 55.17% | 56.63% → 55.88% |
| combined_daily_lines | 60–70% | 668 / 782 | 62.24% → 63.96% | 64.52% → 63.94% |
| combined_daily_lines | 70–80% | 41 / 58 | 73.27% → 74.06% | 82.93% → 77.59% |
| combined_daily_lines | 80–90% | 10 / 11 | 84.46% → 84.86% | 90.00% → 90.91% |
| combined_daily_lines | 90–100% | 5 / 5 | 91.99% → 92.37% | 100.00% → 100.00% |

## Input and grade validation

All 6801 matched input rows pass strict feature/weight-date checks; all calibration fits pass earlier-date checks. 3298 primary pick grades agree with cached final boxes. 1 secondary grade conflict(s) are disclosed in B_input_audit.json; the saved DB/frozen grade is never changed. Separate forecast_v2_clean_labels sensitivity panels exclude that conflict. Training includes 77561 player-games / 3719 games / 491 PT dates; repaired trade examples contain real NBA franchises only.

## Validation and reproduction

`OPENBLAS_NUM_THREADS=1 python3 research/loop_runs/form_audit_2026-10-30/b_run.py` builds and scores immutable research inputs; `b_history.py` adds the historical C1 diagnostic; `b_game_lines.py` appends the separately preregistered daily game-line repair; `b_validate.py` audits feature cutoffs and grades; `b_inventory.py` records source provenance; `b_report.py` renders these reports. `--reuse` replays B_inputs.pkl without rereading the live databases. No script calls production refit/write entrypoints.

Unit tests cover missing-report neutrality, history minimums, prior-team/schedule identity, trade resets, actual-line history, implied totals, defense history, PT boundaries/travel, strict training cutoffs, and integer-push conditioning.

Final required full suite: `python3 -m pytest -q tests/ -p no:cacheprovider`.

```text
............................................................... [ 91%]
.................................................................... [ 96%]
..................................................................       [100%]
1663 passed, 1 skipped, 58 subtests passed in 92.07s (0:01:32)
```

## Exact files created/modified by Wave B

- `research/NEGATIVE_RESULTS.md`
- `research/loop_runs/form_audit_2026-10-30/B_DETAILS.md`
- `research/loop_runs/form_audit_2026-10-30/B_EXHIBITION_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/B_FILES_CHANGED.txt`
- `research/loop_runs/form_audit_2026-10-30/B_FOUR_STAT_parameters.json`
- `research/loop_runs/form_audit_2026-10-30/B_FOUR_STAT_results.json`
- `research/loop_runs/form_audit_2026-10-30/B_GAME_LINES_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/B_GAME_LINES_PROTOCOL.md`
- `research/loop_runs/form_audit_2026-10-30/B_INPUT_REPAIR.md`
- `research/loop_runs/form_audit_2026-10-30/B_PRA_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/B_PRA_PROTOCOL.md`
- `research/loop_runs/form_audit_2026-10-30/B_PRE_FIX_input_audit.json`
- `research/loop_runs/form_audit_2026-10-30/B_PRE_FIX_rescore.log`
- `research/loop_runs/form_audit_2026-10-30/B_PRE_FIX_results.json`
- `research/loop_runs/form_audit_2026-10-30/B_PRIOR_SEARCH.txt`
- `research/loop_runs/form_audit_2026-10-30/B_PROTOCOL.md`
- `research/loop_runs/form_audit_2026-10-30/B_RELIABILITY.md`
- `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`
- `research/loop_runs/form_audit_2026-10-30/B_contract_inputs.json`
- `research/loop_runs/form_audit_2026-10-30/B_game_lines.log`
- `research/loop_runs/form_audit_2026-10-30/B_game_lines_parameters.json`
- `research/loop_runs/form_audit_2026-10-30/B_game_lines_predictions.json`
- `research/loop_runs/form_audit_2026-10-30/B_history.log`
- `research/loop_runs/form_audit_2026-10-30/B_history_parameters.json`
- `research/loop_runs/form_audit_2026-10-30/B_history_results.json`
- `research/loop_runs/form_audit_2026-10-30/B_input_audit.json`
- `research/loop_runs/form_audit_2026-10-30/B_inputs.pkl`
- `research/loop_runs/form_audit_2026-10-30/B_inventory.json`
- `research/loop_runs/form_audit_2026-10-30/B_parameters.json`
- `research/loop_runs/form_audit_2026-10-30/B_predictions.json`
- `research/loop_runs/form_audit_2026-10-30/B_pytest_final.log`
- `research/loop_runs/form_audit_2026-10-30/B_results.json`
- `research/loop_runs/form_audit_2026-10-30/B_run.log`
- `research/loop_runs/form_audit_2026-10-30/B_source_inventory.json`
- `research/loop_runs/form_audit_2026-10-30/B_validate.log`
- `research/loop_runs/form_audit_2026-10-30/b_features.py`
- `research/loop_runs/form_audit_2026-10-30/b_game_lines.py`
- `research/loop_runs/form_audit_2026-10-30/b_history.py`
- `research/loop_runs/form_audit_2026-10-30/b_inventory.py`
- `research/loop_runs/form_audit_2026-10-30/b_report.py`
- `research/loop_runs/form_audit_2026-10-30/b_run.py`
- `research/loop_runs/form_audit_2026-10-30/b_validate.py`
- `tests/test_nba_form_wave_b.py`
