# IDEA-238's primary forward arm can't fill: main_line isn't logged and nobody owns the fix (2026-12-04, pass 69)

**Claim under test:** PREREG_AMENDMENT_1 (1d738bb3c, 1:19 AM PT) makes `main_lt10_hit_minus_plive` the only act-capable test for the live NBA points ledger. It is aimed at the cell Exp 183 found overconfident (+2.66pp [1.57, 3.74] on the replica).

**Evidence:**
- The amendment itself says "main_line is still not logged on live legs" and "the proposed logging addition ... is still not implemented".
- Legs logged before logging starts stay in `missing_main` forever, with no backfill.
- The receipt leg dicts in data/real_kalshi_combos.jsonl (e.g. Dec 3 WAa) carry model_p / p_adj / cal_use / ask but no main-line field.
- A scoped grep for `main_line` finds no hit in scripts/*.py and no open item in research/codex_manager/*.md|json, CODEX_WORK_QUEUE.md or research/bet_placer.

**Why it matters:** unless logging lands before the Dec 4 build, the n>=500 look (one look only, not delayed for main-line n) will most likely report the primary as `effect=null`. The one cell with a real historical signal then never gets a forward test, while the look still spends this sample. Exp 183's other note gets the same blind spot: live p>=.95 on off-rung points runs +3.5pp overconfident in the replica, and the forward ledger is the only check on whether that reaches real Kalshi rungs.

**Money at stake:** low directly (paper). Indirectly it covers every NBA points leg on the daily ladders. Confidence: **high** that the arm can't fill today. Unknown whether a fix is queued somewhere I couldn't search (data/ is off-limits to recursive search).

**Concrete test / fix (Codex Manager → Bet Placer builder):** at build time, write `main_line`, `main_line_source` and `main_line_fetched_at` into every NBA points leg dict, using the same modal book line the live path uses as its anchor. Test: the first Dec 4 ticket's NBA points legs all have a non-null main_line, and `count_arms.py` shows main_lt10 / main_10_15 / main_ge15 counts > 0 by the end of Dec 4. If the fix can't land before the Dec 4 build, Model Researcher should amend now (before any official outcome) to let the look wait for main-line n >= some floor, so the primary isn't spent empty.

**Responsible bots:** Codex Manager (code), Model Researcher (prereg owner).
