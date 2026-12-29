# NFL served-p haircut: unified builder patch (hand to Bet Placer)

Files: `nfl_served_haircut.patch` (git apply from repo root; `git apply --check` passes on HEAD + current worktree), `TRACE.md`, `DRYRUN.md` + `dry_run.py`, `PREREG_LOOK.md`, `sandbox/` (scratch copy used to build/test; tracked code is not edited in place).

Patch adds: `models/nfl_served_p.py`, `scripts/nfl_pool.py`, `tests/test_nfl_served_p.py`; edits `scripts/daily_plan.py` (imports shared haircut; same behavior).

Apply and test:
    cd /workspace/master-betting && git apply research/codex_manager/nfl_served_haircut/nfl_served_haircut.patch
    python3 -m pytest tests/test_nfl_served_p.py -q      # 10 passed
    python3 -m pytest tests/test_daily_plan.py -q        # 8 failed / 3 passed at HEAD both before and after (pre-existing, identical set)
Build Sunday's NFL pool:
    python3 scripts/nfl_pool.py --mkts <kalshi_mkts.json> --pred data/predictions/nfl_2026-12-06_v4.json --games data/predictions/games_2026-12-06.json --out <slate>/pool.json
    # NFL_FLOOR_HAIRCUT=0 disables; unset = 2pp. Save every pool.json (pre-tip) under research/codex_manager/nfl_served_haircut/forward/ for the pre-registered look.
Optional guard (placement-side, Bet Placer's call): in the NFL ticket receipt/guard step
    from models.nfl_served_p import nfl_leg_problems
    bad = [(l.get('ticker'), nfl_leg_problems(l)) for l in legs if nfl_leg_problems(l)]  # refuse or log legs not priced by the unified builder

Fallback if the unified pool is not adopted before Sunday: rename the switch so nobody thinks NFL is fixed. In `models/nfl_served_p.py` (and daily_plan via import) read `NFL_DAILYPLAN_RECEPTION_FLOOR_HAIRCUT` first, then `NFL_FLOOR_HAIRCUT` as a backward-compatible alias, and keep the daily_plan-only docstring. Not applied now because the unified pool covers the gap.

Review: independent read-only `codex exec` review (codex_review.log) found WSH/WAS gaps on home teams, unvalidated explicit haircut, dropped `inj`/forecast flags, and thin tests; all fixed and tested in the final patch. Still true by design: `list_a` does not emit `p_source` (daily_plan rows are not ticket legs), and no hand-written Sunday script is forced onto `nfl_pool.py` (placement side, Bet Placer's call). `nfl_pool.py --sides yes,no` rows are priced per side, but legacy RFQ scripts (nov29_live500x/rfq.py) assume YES asks, so keep the default yes-only unless the RFQ step is NO-aware.
Scratch note: `sandbox/` is 12 MB of copied code (I removed my own first 757 MB copy of models/ minutes after creating it; nothing of anyone else's was deleted).
