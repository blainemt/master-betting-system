# Nov 30 and Dec 1 leg grades — Dec 1, 2026

**Confidence: high in the recorded subset; unknown for its representativeness.** Nov 30 has 4,004 graded sides from 2,002 binary-settled markets. Dec 1 is **unavailable**, not zero: the existing Exp 43 snapshot cache contains no Dec 1 snapshots, and neither date has frozen paper-trial candidates. No Dec 1 grade file was created. The Nov 30 artifact is a **substitute, not frozen**, and is not a reconstruction of the paper-trial candidate pool.

The cache was created on Nov 30 while games were still settling. Exp 43 collected only markets already finalized at collection, so its Nov 30 population is an incomplete, outcome-dependent subset; it cannot describe the full slate or be compared as an unbiased prospective cohort. Only NBA and NHL player-prop series in Exp 43 are covered. Multiple strikes and both sides of a market are correlated; counts are sides, not independent games or actual bets.

| Nov 30 candle ask bucket | Settled sides n | Wins | Hit rate | Mean ask |
|---|---:|---:|---:|---:|
| 70–80% | 357 | 280 | 78.43% | 74.51% |
| 80–90% | 488 | 403 | 82.58% | 84.68% |
| **70–90%** | **845** | **683** | **80.83%** | **80.38%** |
| All valid asks | 4,004 | 2,002 | 50.00% | 50.82% |

Buckets are based on public candle **ask**, not model probability: [70%, 80%), [80%, 90%), and [70%, 90%). No model probability exists in the substitute cache, so `model_p` is null; these are not the model calibration buckets in the Nov 29 report. Both YES and NO sides are retained for each eligible market, so the all-ask win rate is mechanically 50%. No P&L is claimed.

## Construction and limits

The input is `research/strategy_lab/exp43_cache/snapshots.json` and its 11 `mk_<series>.json` files, built by `research/strategy_lab/exp43_idea59_highask.py`. Exp 43 defines S as the matched ESPN scheduled start and uses the latest hourly public candle ending in [S−3h, S−2h], with a valid bid and ask, and market opened before S−2h. This job extends the snapshot method to **all valid ask prices**, rather than Exp 43's original 90–99% analysis band, to show the requested 70–90% split. It uses the cache's finalized binary YES/NO results only. Of 2,306 Nov 30 snapshots, 150 had invalid or missing quotes, 154 had nonbinary results, and 2,002 passed. All included starts fall on Nov 30 Pacific time. Nonbinary results are excluded, not turned into losses. No pending games are scored.

The gzip file is a JSON array in `_grade_day.py`'s leg-row shape: ticker, side, direction, league, market, market_type, ask, model_p, grade and actual. `market_type` and `actual` are null because the cache does not establish the paper-trial main/alt classification or expiration value. Each row includes the explicit substitute label and candle/start timestamps. The artifact contains 2,844 NBA and 1,160 NHL sides, with unique ticker/side pairs. No ticket construction, live database writes, or ledger update occurred.

Artifact: `data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-30/leg_grades_exp43_substitute_20261201.json.gz`. Reproduction: `research/codex_manager/leg_grades_exp43_substitute_20261201.py` (writes only if the output does not already exist). The input caches are existing local artifacts and are not tracked in this commit. SHA-256 for `snapshots.json`: `988c1b3af048ee8654b77f011e8ce161635f705ccead0e11d2761f7ba2ead5e2`.
