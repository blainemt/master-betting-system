# Head coach: do not run two agents on one round

Skipped: duplicate. On December 1, 2026 at approximately 12:44 PM PT, `forever2.sh` had already launched an active Codex worker for round 945. The one-agent-per-round instruction in `NEXT_FOCUS.md` requires this invocation to stand down. The active worker retains responsibility for the round's preregistration, research, report and scoreboard. This invocation did not open a cohort or inspect sealed outcomes.

Free disk was approximately 20 GiB, below the 25 GB threshold. This invocation created no bulky derived files to compress and did not alter another worker's artifacts. No bets, orders, RFQs, tickets, pushes, protected-service changes or model promotions occurred.
