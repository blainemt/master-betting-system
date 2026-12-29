# Calibration training reliability
Written 2026-12-09T01:21:43-08:00.

These are in-sample, selected-population summaries for judging the fit, not performance of a prospective candidate. Bins use the comparison ask; before = ask and after = candidate. For CBB the active production baseline is separately anchored and was not reconstructed here. V1 game-line cells use retrospective predictions and real T−60 asks; V2 CBB cells use selected YES-side pre-tip tracker rows.

| Cell | Ask bin | n | Before mean | After mean | Hit rate |
|---|---:|---:|---:|---:|---:|
| nba/SPREAD (V1) | 0.00–0.50 | 9276 | 0.2252 | 0.2252 | 0.2191 |
| nba/SPREAD (V1) | 0.50–0.75 | 4031 | 0.6218 | 0.6218 | 0.6202 |
| nba/SPREAD (V1) | 0.75–0.90 | 2245 | 0.8253 | 0.8253 | 0.8134 |
| nba/SPREAD (V1) | 0.90–1.00 | 3277 | 0.9547 | 0.9547 | 0.9329 |
| nba/TOTAL (V1) | 0.00–0.50 | 8186 | 0.2332 | 0.2332 | 0.2238 |
| nba/TOTAL (V1) | 0.50–0.75 | 3338 | 0.6268 | 0.6268 | 0.6258 |
| nba/TOTAL (V1) | 0.75–0.90 | 2746 | 0.8261 | 0.8261 | 0.8095 |
| nba/TOTAL (V1) | 0.90–1.00 | 2371 | 0.9345 | 0.9345 | 0.9186 |
| nhl/SPREAD (V1) | 0.00–0.50 | 1187 | 0.2496 | 0.2496 | 0.2325 |
| nhl/SPREAD (V1) | 0.50–0.75 | 472 | 0.6618 | 0.6618 | 0.6547 |
| nhl/SPREAD (V1) | 0.75–0.90 | 648 | 0.8140 | 0.8140 | 0.8287 |
| nhl/SPREAD (V1) | 0.90–1.00 | 77 | 0.9218 | 0.9218 | 0.9091 |
| nhl/TOTAL (V1) | 0.00–0.50 | 2604 | 0.2012 | 0.1964 | 0.1935 |
| nhl/TOTAL (V1) | 0.50–0.75 | 833 | 0.5959 | 0.5889 | 0.5846 |
| nhl/TOTAL (V1) | 0.75–0.90 | 962 | 0.8215 | 0.8134 | 0.8035 |
| nhl/TOTAL (V1) | 0.90–1.00 | 965 | 0.9625 | 0.9562 | 0.9513 |
| cbb/spread (V2) | 0.00–0.50 | 3 | 0.4533 | 0.5382 | 0.3333 |
| cbb/spread (V2) | 0.50–0.75 | 47 | 0.6551 | 0.6846 | 0.6596 |
| cbb/spread (V2) | 0.75–0.90 | 59 | 0.8246 | 0.8158 | 0.6610 |
| cbb/spread (V2) | 0.90–1.00 | 199 | 0.9841 | 0.9527 | 0.9497 |
| cbb/total (V2) | 0.00–0.50 | 4 | 0.4675 | 0.7290 | 0.5000 |
| cbb/total (V2) | 0.50–0.75 | 67 | 0.6554 | 0.7281 | 0.4328 |
| cbb/total (V2) | 0.75–0.90 | 140 | 0.8266 | 0.7725 | 0.6929 |
| cbb/total (V2) | 0.90–1.00 | 995 | 0.9775 | 0.8675 | 0.8101 |

Weights and sample sizes:
- V1 game nba|SPREAD: w=0.00, n=18829, 287 games, 41 dates.
- V1 game nba|TOTAL: w=0.00, n=16641, 287 games, 41 dates.
- V1 game nhl|SPREAD: w=0.00, n=2384, 298 games, 41 dates.
- V1 game nhl|TOTAL: w=0.76, n=5364, 298 games, 41 dates.
- V2 cbb|spread: w=0.33, n=308, 107 games, 5 dates.
- V2 cbb|total: w=1.00, n=1206, 219 games, 5 dates.

The NBA >=.95 count is unavailable from this tracker by design: it applies the serve cap and skips saturated raw probabilities before logging. Zero eligible rows is not evidence that no such graded NBA legs exist in other sources. A check of latest placed-leg grades found no NBA >=.95 or NFL [.80,.90) eligible raw/ask pairs for December 4–8; neither cell is refrozen. NFL and CFB are not wired into the checked tracker.
