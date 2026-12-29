# R1476 — NBA game model versus historical moneyline

## Head-coach review
R1475's altitude feature failed to beat its baseline and closed another unpriced historical sample. R1462–75 built a useful price-free model, but repeated Elo comparisons did not answer whether a bookmaker was better. This disjoint older-season test supplies a historical price reference: the bookmaker wins on both scores. It is not evidence of a present-day tradable edge; the next drill needs authenticated pre-tip injuries and timestamped native Kalshi asks on a fresh eligible cohort.

## One registered historical look
Using 2005–07 regular-season games for warmup and strictly earlier dates for each fit, the fixed opponent-adjusted model, Elo and de-vigged historical moneyline were scored on **1,224 matched nonneutral 2007–08 games**. The model used no prices. Lower scores are better. The four comparisons form the registered Holm family.

| Matched comparison | Model | Comparator | Difference, model minus comparator | Simultaneous 95% game-bootstrap interval | Holm p |
|---|---:|---:|---:|---:|---:|
| Elo log loss | 0.58924 | 0.59422 | −0.00497 | [−0.01330, +0.00340] | 0.2920 |
| Elo Brier | 0.20228 | 0.20430 | −0.00201 | [−0.00573, +0.00173] | 0.2920 |
| Market log loss | 0.58924 | 0.56825 | +0.02100 | [+0.00553, +0.03541] | 0.0018 |
| Market Brier | 0.20228 | 0.19364 | +0.00865 | [+0.00251, +0.01479] | 0.0016 |

The model did not establish an improvement over Elo and performed worse than the historical market benchmark after adjustment. Intervals are conservative Bonferroni simultaneous percentile intervals from 10,000 paired game resamples, seed 1476, not Holm-inverted intervals. Resampling games does not account for shared teams, calendar dates or overlapping training histories. Across all 1,230 eligible nonneutral games, descriptive model/Elo log loss is 0.58833/0.59323 and Brier 0.20189/0.20387. On matched games, both-side 70–80% forecasts average 74.69%, hit 205/271 (75.65%); 80–90% average 84.22%, hit 159/182 (87.36%). These bins are descriptive.

## Provenance and boundaries
The pre-existing `data/odds_hist.db` was opened read-only and contains NBA prop markets, not game moneylines, so the requested comparison **from that database is unavailable**. As an additional historical reference, the [public NBA odds archive](https://github.com/davidbrodkey/nba_betting/tree/main/xlsx_betting_data) supplies a two-sided `ML` field. The workbook does not authenticate book identity, time of the moneyline, or that it is the closing, executable price. The separate `Close` field must not be interpreted as proof of moneyline timing. Moneylines were normalized across the two teams; we matched date, home, away and both scores. There were 1,229 valid in-window price pairs and 1,224 matches; six of 1,230 games were excluded (including one invalid moneyline and date/team/score mismatches). This is a historical market benchmark, not a verified pre-tip closing line or Kalshi ask.

Game data comes from the fixed [NBA history archive](https://github.com/piblop/nba-history-explorer). Two teams have multiple listed games on 2008-03-07, including a replay; all that date's forecasts use the same prior-date state and both updates occur afterward. Subsequent venue order for that date is not authenticated. Historical venues and schedule-based distances are approximations; authenticated as-of injury reports were unavailable and injuries are not included. No additional model fitting, price-based selection, closed sample, or embargoed cohort was used. This is exposed retrospective research, not a prospective holdout or a promotion.

No native Kalshi ask, fee, depth or fill was joined; paper ROI, 750x/1000x ticket EV and actual-fill joint probability are unavailable. Newly scored forward legs / new 750x+ paper tickets / verified payouts / hits: **0 / 0 / 0 / 0**. No promotion, bets, orders or RFQs.

## Custody and checks
The [preregistration](PREREG.md) and first look were committed before the 2007–08 outcomes and price file were downloaded. The dedicated manager ledger records this as one exposed look; any later eligible look must account for this family, and the sample closes at three. [Results](results.json) record source hashes, counts and scores; [scorer](score.py) opens the historical odds database in read-only mode. Synthetic tests for American-odds normalization and same-date isolation passed (2 tests). The noon Dec 3 forward looks remain embargoed at the time of this report; the NHL and college build cohorts have not met their gates. No new forward preregistration was opened.

Free space fell from about 24.7 GiB to about 10 GiB during concurrent workspace activity, below the 25 GiB threshold. This round created only small inputs and artifacts; no bulky derived files belonging to this round were eligible for useful compression, and no raw or other people's data were deleted or compressed.
