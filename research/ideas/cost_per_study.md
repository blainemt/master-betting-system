# Cost per verified study

Generated Dec 30, 2026 06:51 PM PT by `research/ideas/cost_per_study.py` (zero tokens). Recorded values only; nothing is estimated from prices.

## Headline

- OpenCode studies with a log and a completed queue status: **33**. Recorded cost: **$0.0000**. Tokens: **303,006,356** (input + output + reasoning + cache read/write), including retries.
- Of those, verdict EDGE or DEPLOYABLE FIX: **1**. Tokens spent on those studies alone: 8,220,860.
- Tokens per verified result (all completed-study tokens, including studies that found nothing, divided by verified results): **303,006,356**.
- Recorded dollars per verified result: **$0.0000**.
- Mean tokens per completed logged study: 9,182,011. Mean attempts per logged study: 2.18; 18 of 45 logged studies had more than one attempt.
- Dollar cost is recorded as $0 in these OpenCode logs because the runs used free-tier models. That is the recorded value, not a claim that the work had no subscription cost. Freebuff and Grok Bot usage is not recorded per study here.

## Verdicts of completed logged studies

- NO EDGE: 21
- INCONCLUSIVE: 7
- no verdict recorded: 3
- DEPLOYABLE FIX: 1
- OTHER: 1

Verdict comes from queue.json verified_verdict or verdict, otherwise from the first verdict line of the study report. "Verified" here means the recorded verdict is EDGE or DEPLOYABLE FIX; blind_recompute.py is not re-run.

## Per-study table (OpenCode logs)

| Study | Status | Verdict | Attempts (log starts) | Steps | Tokens | Recorded cost |
|---|---|---|---|---|---|---|
| 00_FBQ-GB200-005 | failed_opencode | - | 10 | 298 | 24,713,303 | $0.0000 |
| 00_FBQ-GB200-006 | failed_opencode | - | 12 | 326 | 28,822,330 | $0.0000 |
| 00_FBQ-GB200-007-R2 | queued | - | 3 | 170 | 14,220,245 | $0.0000 |
| 00_FBQ-GB200-011-R1 | launched | - | 5 | 195 | 21,489,757 | $0.0000 |
| 00_FBQ-GB200-014-R1 | failed_opencode | - | 10 | 331 | 32,860,092 | $0.0000 |
| 00_FBQ-GB200-014-R2 | queued | - | 1 | 0 | 0 | $0.0000 |
| 00_FBQ-GB200-023-R1 | launched | - | 4 | 149 | 15,874,261 | $0.0000 |
| 00_FBQ-GB200-029-R2 | queued | - | 1 | 84 | 6,361,852 | $0.0000 |
| 00_FBQ-GB200-032-R1 | done_opencode | - | 2 | 96 | 6,904,018 | $0.0000 |
| 00_FBQ-GB200-036-R1 | done_opencode | - | 2 | 103 | 9,570,302 | $0.0000 |
| DISC-016 | done_opencode | NO EDGE | 2 | 78 | 6,167,954 | $0.0000 |
| DISC-017 | done_opencode | INCONCLUSIVE | 1 | 40 | 3,149,672 | $0.0000 |
| FBQ-913 | done_opencode | INCONCLUSIVE | 1 | 18 | 1,795,746 | $0.0000 |
| FBQ-923 | done_opencode | NO EDGE | 1 | 55 | 8,750,544 | $0.0000 |
| FBQ-924 | done_opencode | NO EDGE | 2 | 175 | 17,437,882 | $0.0000 |
| FBQ-937 | done_opencode | NO EDGE | 1 | 63 | 10,373,265 | $0.0000 |
| FBQ-938 | done_opencode | NO EDGE | 2 | 131 | 13,085,270 | $0.0000 |
| FBQ-949 | done_opencode | INCONCLUSIVE | 1 | 47 | 6,174,205 | $0.0000 |
| FBQ-951 | done_opencode | NO EDGE | 2 | 145 | 15,327,292 | $0.0000 |
| FBQ-955 | done_opencode | INCONCLUSIVE | 2 | 143 | 15,601,012 | $0.0000 |
| FBQ-961 | done_opencode | INCONCLUSIVE | 1 | 52 | 4,716,203 | $0.0000 |
| FBQ-962 | completed | NO EDGE | 1 | 14 | 1,013,841 | $0.0000 |
| FBQ-976 | queued | NO EDGE | 1 | 22 | 794,080 | $0.0000 |
| FBQ-980 | done_opencode | NO EDGE | 1 | 97 | 21,377,867 | $0.0000 |
| FBQ-981 | running_opencode | - | 1 | 19 | 1,381,271 | $0.0000 |
| FBQ-984 | running_opencode | - | 1 | 44 | 3,078,461 | $0.0000 |
| FBQ-985 | done_opencode | INCONCLUSIVE | 1 | 82 | 8,965,744 | $0.0000 |
| FBQ-987 | done_opencode | NO EDGE | 1 | 85 | 13,484,012 | $0.0000 |
| FBQ-AC1228-7 | done_opencode | - | 1 | 101 | 9,806,649 | $0.0000 |
| FBQ-AC1229-2 | completed | DEPLOYABLE FIX | 2 | 99 | 8,220,860 | $0.0000 |
| FBQ-AC1229-3 | launched | - | 5 | 220 | 23,037,679 | $0.0000 |
| FBQ-AC1229-4 | done_opencode | NO EDGE | 1 | 99 | 10,184,508 | $0.0000 |
| FBQ-AC1230-1 | done_opencode | OTHER | 2 | 75 | 6,145,666 | $0.0000 |
| FBQ-AC1230-2 | done_opencode | NO EDGE | 1 | 123 | 10,582,873 | $0.0000 |
| FBQ-AC1230-3 | done_opencode | INCONCLUSIVE | 1 | 103 | 10,179,603 | $0.0000 |
| FBQ-AC1230-4 | done_opencode | NO EDGE | 1 | 98 | 8,972,575 | $0.0000 |
| GH-031 | done_opencode | NO EDGE | 1 | 45 | 3,707,089 | $0.0000 |
| GH-032 | done_opencode | NO EDGE | 1 | 116 | 10,205,891 | $0.0000 |
| GH-033 | done_opencode | NO EDGE | 1 | 56 | 4,793,111 | $0.0000 |
| GH-034 | done_opencode | NO EDGE | 2 | 40 | 6,624,373 | $0.0000 |
| GH-035 | done_opencode | NO EDGE | 1 | 98 | 8,826,943 | $0.0000 |
| GH-036 | done_opencode | NO EDGE | 1 | 107 | 13,817,235 | $0.0000 |
| GH-037 | done_opencode | NO EDGE | 1 | 89 | 7,714,565 | $0.0000 |
| GH-038 | done_opencode | NO EDGE | 1 | 76 | 7,603,880 | $0.0000 |
| GH-039 | done_opencode | NO EDGE | 2 | 129 | 11,725,706 | $0.0000 |

OpenCode logs not matched to a queue id: 00 (2,346,349 tokens), fbqfs2026122817330019 (25,052,498 tokens), fbqfs2026122817330021 (5,171,326 tokens), fbqfs2026122817330022 (62,222,988 tokens), fbqfs2026122915340096 (37,666,480 tokens), fbqfs2026122917490130 (7,039,971 tokens), fbqfs2026122918190138 (22,881,045 tokens), fbqfs2026122918560149 (3,112,128 tokens).

## Sources and gaps

- OpenCode logs matched to queue items: 45. Attempts are counted from each log's start lines, so retries and model fallbacks are included.
- Freebuff session logs checked: 498; logs containing token or cost fields: 5. Those matches are incidental (OpenCode-style .oc.log cron logs, or scripts quoting estimated_cost_usd), not a per-study Freebuff cost record. No per-study Freebuff cost is available.
- Spool shadow (not a queue study): 1100 recorded calls, 457,245 tokens, estimated $0.1610, 110 saved forecasts, about $0.001464 estimated per saved forecast. Forecast accuracy is not graded here.
- Not opened: any database, including the OpenCode database, which has WAL/SHM files.
