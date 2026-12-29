# Memory Auditor -> Memory Keeper handoff (written Dec 9 2026 00:10 PT)
Blaine approved merge Dec 8 3:34 PM PT in Grok Bot chat: "yes merge bots if need be thats what i asked for" (plan named Memory Auditor -> Memory Keeper).
Canonical append-only archive stays at /workspace/memory-archive (this folder is a COPY at handoff time; keep writing new snapshots to /workspace/memory-archive).
Drive folder 'Blaine Memory Archive' id 13HHBbZ2-rXiGsJ6U8vTv8CTDHuNw2bZ0. Never overwrite; snapshot-prefixed names.

## Job
1. Append-only dated snapshots of BLAINE_STANDING_ORDERS.md, research/memory/BLAINE_INSTRUCTIONS.md, research/USER_DIRECTIONS.md, research/memory/COMPLIANCE.md when any changes (MANIFEST sha256, chmod read-only, tar.gz), upload to Drive.
2. Every 3h independent compliance audit vs archive; append to /workspace/memory-archive/AUDIT_LOG.md; priority SendToAgent to offending bot + Grok Bot. Never notify/ask Blaine, never bet or move money.

## Routine to recreate: "3-hour memory audit", cron "0 */3 * * *" America/Los_Angeles, flexible +/-15 min, deliverTo [] (no user delivery). Prompt: see ROUTINE_PROMPT.md.
Known issue: routine runs had no SendToAgent tool, so gaps since Dec 3 reached bots only via AUDIT_LOG.md. Tarball Drive uploads often expired on approval cards (2056, 2117, 2348 on Dec 3, Dec 4 0248/0555/0848 tars not on Drive; 1451 snapshot never uploaded).

## Open items (from 11:55 PM Dec 8 audit)
- Standing Orders contradictions: 5x4 grid / rules 8, 11 vs new 10-50x Kalshi default (Blaine Dec 8 7:19 PM); rule 17 full balance vs "use like partial of the bankroll" (7:58 PM, ~10%). Add superseded/applies-to notes.
- Stale "$3 unbet" lines not marked superseded.
- Dec 8 grid file unchanged since 3:47 PM, no final per-cell reasons; no grid files Dec 5-7; Dec 4 not finalised.
- QBa (model_floor 0.50) correction row; FW1-3/FX1-3 mostly market-fallback legs.
- pp3/pp4 lack a minimum-quote floor.
- Disk (hand to Backup, never mention to Blaine): 85% used, 20 GB free at handoff.
