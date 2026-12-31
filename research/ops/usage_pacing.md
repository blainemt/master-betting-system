# Usage pacing directive

Updated: 2026-12-30 9:21 PM PT
Source: Usage Pace Monitor. No credits bought. Runpod not topped up.

## Snapshot

- Grok Bot weekly limit: 39.7% used (Grok Bot 39.5% of the plan). Resets Tuesday Jan 5, 2027, 7:37 PM PT, about 5d 22h left. About 26h of the week have elapsed (~15%), so this pace would exhaust the limit around Friday Jan 1 midday PT, before the reset. Additional usage credits left: $0. About 67% of this week's Grok Bot usage is not from routines.
- Claude weekly All-models: last observed 52% at 4:32 PM PT Dec 30. Plan-billed CLI workers remain paused by research/claude_architect/CLAUDE_CLI_PAUSE.json until Jan 6, 2027, 1:00 AM PT. Workers are honoring the pause. Do not lift it early.
- Claude Duet promo credit: last observed $9.23 of $500 spent at 4:32 PM PT Dec 30. Resets Wednesday 1:00 AM PT (next Jan 6, 2027); promo through Jan 8, 2027. No DUET_ report has landed in Drive folder Claude_Duet_Betting_Research since the 4:40 PM PT handoff. Claude reported at 4:41 PM PT that none of the 23 briefs had started, and that a Jetpost tag wakes Claude Code, which the Duet credit does not cover. Duet is badly underused.
- Runpod live connector balance: <redacted> prepaid. Not $0 yet. Do not top up. Local budget estimate is stale and should not be treated as the live balance. Heavy compute is already preferring Agent37 (CoS-111). When live credit hits $0, keep all heavy compute on Agent37 permanently.
- Agent37: busy (5), balance about $96.63, daemon running.
- Freebuff: busy (13 active, queue depth 22). Supervisor marks freebuff_nonstop_daemon DEAD_BACKOFF, but Freebuff worker processes are running. Not an idle lane.
- DAEX: lane 1 dispatched work at 9:18 PM PT. Lanes 4 and 5 (lane4-32gb-claude, lane5-32gb-opencode) are idle because the chats refuse sends until an OpenCode Console key is reconnected. Key cooldown runs until about 10:55 PM PT. This was already identified as a user-only DAEX settings step. Do not keep waking those two computers in a loop. Send their specs to working lanes.

## Directive

1. Keep the Claude CLI pause in place through Jan 6, 2027, 1:00 AM PT so the weekly plan limit lasts to its reset. Do not restart plan-billed Claude workers to fill the idle architect queue.
2. Duet credit should be spent inside Claude Duet, not Claude Code. The 23 handed-off briefs are still unstarted. Do not reroute them onto the paused CLI. Blaine was already asked to glance at the Duet usage line tomorrow; do not ping him again tonight solely for that.
3. Grok usage is ahead of pace. Slow nonessential Grok Bot routine work and keep research on Freebuff, OpenCode, Agent37, and working DAEX lanes. Do not pause the betting placement ladders. Do not buy usage credits.
4. Leave Runpod untapped for top-ups. Use remaining credit only while the live balance is above $0, and keep new heavy compute on Agent37.
5. Do not restart DAEX lanes 4 and 5 until the OpenCode Console key is connected. Other prepaid lanes that are actually idle should be restarted; Agent37 and Freebuff are busy now.

## What changed this run

- Wrote this directive. Did not change daemons, routine schedules, or billing.
- Did not message Blaine: Duet underuse and the DAEX key step were already raised with him earlier today, and the Duet dashboard glance was deferred to tomorrow.
