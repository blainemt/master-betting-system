# Worker 1 — NHL confirmed skater capture near tip + snapshot insert fix

Repo: /workspace/master-betting. Local commits only for YOUR exclusive files; never push; no Kalshi orders; no secrets; no Odds API spend; Treg spend $0.

## Exclusive write scope
- recorder/nhl_lines.py, recorder/sources.py (NHL methods only), recorder/run.py (NHL capture scheduling only if needed)
- recorder/storage.py ONLY if needed to fix lineup_snapshot insert/lock-on-insert bugs
- tests/test_recorder_nhl_lines.py, tests/test_nhl_confirmed_lineup.py, tests/test_recorder_confirmed_lineup.py (NHL cases)
- research/loop_runs/confident_picks_wave10_2026-10-28/W1_SUMMARY.md
- Optional: research/loop_runs/confident_picks_wave10_2026-10-28/nhl_capture_receipt.* (HTML/JSON receipts)

Do NOT touch engine/parlay_rules.py thresholds, placeable admission constants, or other workers' files.

## Context (do not relax rules)
- Blaine done = confident picks READY TO GO under existing rules: Model≥89%, ask≤90¢, gap≤15pp, starters/confirmed participation, existing parlay_rules.admit.
- Wave9: SYSTEM READY / TONIGHT EMPTY. NHL numeric 89∩90 exists mostly as points unders, but lineup_snapshot has **0 NHL rows** in data/snapshots.db. NBA has confirmed starters.
- Tonight NHL (PT evening 2026-10-28): PHI@WSH, CGY@EDM, NJ@COL, TOR@SEA (start ~23:30–02:00 UTC).
- RotoWire hockey lineups often mark only goalies is-confirmed; skaters may stay projected until near tip. Parser must fail closed: projected ≠ admitted.

## Goals
1. Diagnose why NHL lineup_snapshot is empty despite nhl_published_lines / nhl_lines hooks. Fix insert/lock bugs if present (task: "Fix snapshots lock on insert").
2. Capture near-tip published NHL lines into snapshots.db for tonight's games when network allows (respect robots.txt; no Cloudflare evasion). Save raw receipt under the wave dir.
3. Ensure confirmed skater rows (status=confirmed, starter=1 for IN lines; starter=0 for explicit scratches) can be written when markup truly confirms lines. Goalie-only confirmation must NOT confirm skaters.
4. After capture, leave evidence other workers can rebuild from. Do not change admit() rules.
5. Tests covering empty-DB regression, lock/insert, projected vs confirmed, goalie-only false positive.
6. Commit ONLY your exclusive files with message like: `Wave10 W1: NHL skater capture + snapshot insert fix`

## Done when
W1_SUMMARY.md reports: NHL lineup_snapshot counts by status/starter for tonight's event_ids (or honest network/robots block), root cause of prior empty table, tests passed, commit sha.
