# Real-entry void rules

Preregistered in [PREREG_VOID_RULES.md](PREREG_VOID_RULES.md). This is an offline settlement correction, not a probability model promotion.

## Official public sources

[Kalshi Combos](https://help.kalshi.com/en/articles/13823820-combos): “product of all component values”. A nonparticipant follows the underlying contract's settlement provisions, generally an Exchange-determined fair price. The combo is neither automatically refunded nor cancelled. A losing component still makes the whole combo lose. No authoritative component settlement prices or applicable historical contract terms were obtained; therefore a DNP is stored as `void, check venue rule`, excluded from binary hit counts, and the ticket resolves locally to `void_leg_check_venue` with unknown payout, unless another component already loses. This local flag does not claim venue settlement has finished.

[Dabble Fantasy General Game Rules](https://help.dabblefantasy.com/en/articles/12051143-general-game-rules): “that pick will be considered void”. Nonparticipating players are removed and the entry reduces to the remaining pay scale. Hedge can reduce to All-In. Entries below the minimum size, or with remaining players all on the same team, refund. Implemented refund where size or explicit saved team metadata establishes it; otherwise reduced entries are flagged for payout review. Saved historical slips do not supply a verified adjusted payout table, so current public multipliers are not retroactively imposed.

[Dabble payout calculations](https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks) confirms pick removal, reduced payout scales, and minimum-size refunds. [Australian Pick'em rules](https://helpdesk.dabble.com.au/en/articles/10254422-pick-em) were also researched, but are not substituted for US Fantasy rules.

Basketball postponement rules permit rescheduling within the documented grace window. The mutable event start field cannot establish the original schedule or rescheduling facts. Postponed/cancelled/abandoned real props therefore receive the review flag, with no invented refund or payout. Venue-specific market terms still require checking.

Public search/fetch only, no login or Firecrawl. robots.txt retrieval was attempted for each help host; the web tool could not access those URLs and plain urllib returned HTTP errors. No blocked article fetch was retried or bypassed; research used publicly indexed pages returned by the web tool.

## Implementation and validation

Participation uses in-memory or disk-cached ESPN boxes only. A player absent from a populated box for both teams, an explicit DNP row, or zero recorded minutes is nonparticipating. Zero scoring statistics with positive minutes still grades normally. Missing/incomplete boxes remain pending rather than becoming false DNPs. Existing finalized labels are not rewritten automatically. Only real-ticket leg IDs enter the new grading hook.

Validation: `OPENBLAS_NUM_THREADS=1 python3 -m pytest -q tests/test_real_*.py` produced **14 passed**. Fixtures cover Kalshi DNP/scalar review, a losing companion component, Dabble Hedge reduction, minimum-size and known single-team refunds, explicit DNP and zero minutes, disk cache use, missing/incomplete boxes, postponement, ordinary outcomes, idempotence, and void exclusion from binary metrics.

Out-of-sample Brier, log-loss, and reliability buckets with N: **unavailable / not evaluated**. No independently verified historical venue settlements were evaluated, no temporal training/evaluation was performed, and synthetic fixtures are not predictive evidence. No probability parameters were changed or promoted under the predictive promotion gate. No production ledger was mutated during validation.

Changed files: models/real_voids.py, models/real_entries.py, models/real_kalshi.py, models/iterate.py (minimal real-grader hook), tests/test_real_entries.py, tests/test_real_voids.py, and these task-specific research documents.
