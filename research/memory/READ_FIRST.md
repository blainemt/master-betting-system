# READ FIRST — every bot, at startup and before each round / bet / message to Blaine
1. Open /workspace/master-betting/BLAINE_STANDING_ORDERS.md and read the section "## Never forget" at the TOP (20 rules, Blaine's dates and exact words), then the rest of that file.
2. If something Blaine said is not in that file, it is in research/memory/BLAINE_INSTRUCTIONS.md (master list, dated, exact words). Add every NEW instruction to both files the day he gives it (commit with `git commit --only <file>`, never push).
3. research/memory/COMPLIANCE.md lists which bots broke which rule; do not repeat them.
4. Never ask Blaine to approve, choose or fix anything. Never warn him about disk or Codex usage. Place bets on your own judgment, before games, parlays only. Everything else is in "Never forget".
Hard limits: no deposits/withdrawals, no external sends, never touch master.db / snapshots.db / odds_hist.db / pm.db / *.box-store-snap-* / recorder / stall_watchdog / :8787 / forever2.sh, no recursive grep over data/ or *.db, commit locally only.
