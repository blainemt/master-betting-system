# News-conditioned opportunity (paper:news_opp)

## What it does

Frozen PREREG_NEWS_OPP.md implementation. NBA rotation DNP proxy; date-batched prior-only features. Prior-5 means, same-position 2x allocations capped at 42 total minutes before pass-through; prior-10 per-minute rates shrunk with 100 position pseudo-minutes. Pricing uses the latest strictly pre-news venue quote with no changed capture since; exact-strike Pinnacle power de-vig, else paired FD+BOV median, before news. NB mean is solved using the frozen dispersion artifact. Gates stay at 3 probability points and absolute deltas points 1.0 / rebounds 0.5 / assists 0.5 / threes 0.3; start must be at least 3 minutes away. No network. Snapshot reads use mode=ro; picks use edge_log.log_legs only.

## Beta table

| Position | Beta | Rows | Games |
|---|---:|---:|---:|
| G | 0.179657 | 9799 | 2011 |
| F | 0.153775 | 7829 | 1987 |
| C | 0.100585 | 2749 | 1639 |

Seasons: 2023-24, 2024-25; observed fit dates: 2023-10-30 through 2025-04-13. SHA256: `ed032d60f7aef6c025b4635a4c763fea247ac9d116922bae0d1716eb81b072f4` (canonical sorted JSON excluding checksum field).

## Validation table

2025-07-01 onward; descriptive DNP proxy, not a betting test. Game-clustered percentile 95% CI; 5,000 deterministic draws; p=(1+#draws<=0)/(reps+1), suppressed below 10 games.

| Stat | Rows | Games | Prior-5 MAE | Adjusted MAE | Improvement [95% CI] | p |
|---|---:|---:|---:|---:|---|---:|
| minutes | 11557 | 1058 | 4.8626 | 4.7940 | 0.0686 [0.0461, 0.0917] | 0.0001999600079984003 |
| points | 11557 | 1058 | 5.2274 | 5.2227 | 0.0047 [-0.0044, 0.0135] | 0.15616876624675066 |
| rebounds | 11557 | 1058 | 2.1066 | 2.1139 | -0.0074 [-0.0105, -0.0042] | 1.0 |
| assists | 11557 | 1058 | 1.5538 | 1.5609 | -0.0071 [-0.0095, -0.0047] | 1.0 |
| threes | 11557 | 1058 | 1.0347 | 1.0421 | -0.0073 [-0.0085, -0.0062] | 1.0 |

## Today's dry-run candidates and reasons skipped

`python3 -m engine.news_opp --dry-run` (2026-10-21; live recorder data):

```json
{"as_of": "2026-10-21T20:02:24.514316+00:00", "candidate_count": 0, "dry_run": true, "frozen": 0, "skipped": {"absent_not_rotation_or_ambiguous": 5, "non_trigger": 14}}
```

No eligible candidates. Five qualifying outs could not be matched unambiguously to a prior rotation player; fourteen rows were outside the frozen trigger. Missing rotation eligibility is never replaced with a guessed roster. Counts reflect this capture; the recorder continues collecting independently.

Validation: `tests/test_engine_news_opp.py`: 10 passed; `tests/test_news_lag.py tests/test_pick_tracking.py`: 26 passed. No live picks frozen.

## Recorder loop hook

After recorder.news.capture has committed, the one-line hook is `from engine.news_opp import scan; scan(now=now)` (same timestamp). Recorder files are unchanged. The scanner reads captured events, statuses and quotes; fails closed with reason counts; never fetches odds. One freeze per news event/player/market/line/venue, with pregame enforced again by log_legs.

Registration adds the paper cohort and its settlement/review dispatches in pick_tracking only. Entry source quotes and timestamps, event ID, delta, beta, p0/p1 and quote ages are frozen. Sharp same-strike last-pregame CLV, venue break-even ROI (including DFS single-leg proxies), hit rate and market-move calibration are handled in engine.news_opp; survivor outs before start are excluded/void. GO requires 200 settled, favorable CLV CI, positive ROI CI lower bound and 30 distinct settled news events; STOP requires 100 settled and CLV CI upper below 50%. No automatic promotion.
