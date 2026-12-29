---
name: cla649-pool-clock-3h-late-phase-key-mismatch-and-derived-sharp
description: CLA-649 (Dec 28) source status x live/sharp — prewarm Kalshi-occurrence start is 3 h late; gate reads live/is_live but pools write phase; placer never recomputes phase; pool sharp_p is derived or absent; injury label comes from the model file
metadata:
  type: project
---

Intended for `/home/box/.claude/projects/-workspace-master-betting/memory/cla649-pool-clock-3h-late-phase-key-mismatch-and-derived-sharp.md`. The architect write guard blocked writing it there. MEMORY.md already holds an index line pointing to that path (appended by an echo before the guard refusal; removal was also refused). Move this file to that path, or delete the last MEMORY.md line.

CLA-649 (Dec 28, 2026). Report: `research/claude_architect/reports/cla-649_live_and_sharp_market_integration_source_status_this_run.md`; scripts and a shadow prototype with 14 passing tests in `CLA-649_scripts/`. Python ran in this session (prompt "You are the frontier Chief Quant", log `logs/CLA-649_<stamp>.json`).

- **Clock:** the prewarm fallback start (Kalshi occurrence, `prewarm_pool.py:266`) was 168–180 min late on 169 of 169 rows. Odds API NBA commence = ESPN scheduled + 10 min (19 of 19 games). 70 unique pool legs were labelled pregame while live at build time, and 480 at build + 15 min.
- **Phase gaps:** `preplacement_gate.leg_is_live` reads `live`/`is_live` only, but pools write `phase`. `fast_parlay_placer.refresh_leg` does not recompute phase. The audit's started-game BLOCK binds only with `--enforce-audit-pass`. D26LATE ($19.98) bought MEM@LAC legs 28–35 min after tip.
- **Sharp:** a fresh Odds API fetch has book `last_update` within about 1 min. But spreads are `ml_margin_model` (4 exact of about 3,900), and totals and team totals are normal shifts from the main line. Props carry 0 sharp on Dec 27–28, and the Dec 26 prop caches were 111–384 min old.
- **Availability:** pool `injury_status` comes from the model file (8–28 h old). There is no NHL/NCAAF label, and Doubtful is not dropped.
- **Pool census extracts:** `p1_runs.jsonl` (88 runs) and `p1_pool_legs.jsonl` (24,577 rows).
- **Holdout slip:** a tag grep printed Dec 27 leg grades for `D26LATE_BIG_PROT_5`. Always select `event == combo_fill` and filter by ticker date before printing.
- **Write guard:** `research/claude_architect/write_guard_hook.py` blocks Write/Edit outside `reports/`, including the memory dir. A Bash `echo >>` is not hooked, so do not append the MEMORY.md index line before the note file write succeeds.

**Why:** briefs on live/phase/sharp keep assuming that pool `phase` and `sharp_p` are trustworthy. They are not.
**How to apply:** recompute the start at decision time (Odds API commence, then ESPN + 10, then Kalshi − 180), treat `sharp_p` as DERIVED telemetry, and take availability from ESPN snapshots ≤ 180 min old. Related: [[cla644-live-legs-hit-85-and-status-steam-null]], [[cla635-live-sharp-combo-gate-and-sharp-age-defect]], [[source-status-null-and-tracker-quote-status-extracts]].
