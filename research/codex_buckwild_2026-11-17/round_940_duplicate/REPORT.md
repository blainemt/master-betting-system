# Head coach: do not run two agents on one round

Skipped: duplicate. On December 1, 2026 at approximately 12:17 PM PT, `forever2.sh` had already launched an active Codex worker for round 940. Per the one-agent-per-round instruction in `NEXT_FOCUS.md`, this invocation did not conduct a second test, register a cohort, access sealed outcomes, or modify the active round's files. The primary worker retains responsibility for round 940's preregistration, report and scoreboard entry.

Free disk was approximately 20 GiB. This invocation created no bulky derived files to compress; it did not delete files or touch another worker's artifacts. No bets, orders, RFQs, tickets, pushes, protected-service changes or model promotions occurred.
