# Pending memory note for CLA-915 (not saved to the memory folder)

The architect runner's write guard (`research/claude_architect/write_guard_hook.py`) confines writes to `research/claude_architect/reports/`, so this note could not be filed under `~/.claude/projects/-workspace-master-betting/memory/`. A later interactive session can file it there and add one line to `index-nhl-micro-stat-twins-and-prototypes.md`.

Suggested slug: `cla915-nhl01-wf-pass4-date-clustered-tilt-drift-not-trait-pbp-folder-emptied`

**Result (about 100 cells, 0 promoted)**
- Forwards half tilt on `f_blk` vs the production SOG pmf, daily refit, 19 test dates: 1+ −23.1 ± 13.7 ×10⁻⁵ (t −1.69 by date), 2+ −37.5 ± 15.4 (t −2.43), 3+ −12.0 ± 8.4, 4+ zero. CLA-520's t near 3 came from two folds and player clustering.
- Inert at 90%+: 1+ floors (272 legs, 91.9% hit) tercile gap +1.75 ± 4.08 pp; SOG NO 3+ ceilings (588) −3.3 ± 2.7 pp; NO 4+ (1,565) −0.5 ± 1.0 pp. 16-leg slip proxy 15.00 vs 15.00.
- Player-level placebo: the between-player part of blocked share earns nothing; recent drift carries it (drift slope 1.07 ± 0.42 vs level 0.24 ± 0.16). The fix is an attempt-based volume input in the model.
- Production is low on defencemen at every rung (1+ 70.9% vs 67.1%); forward NO 3+ claims at 0.90–0.96 run 2.5 pp hot.
- Lead L915-1 (shadow tag only): Kalshi points NO, forwards, mid ≥ 0.90: high blocked share 33/38 vs low 61/63; t −1.6, permutation p 0.03; five misses; class is banned anyway.
- Power: t 3.0 by date needs about 69 slates (1+) or 30 (2+).

**How to apply:** do not accept an NHL-01 pass 5 before 30 new graded slates exist. Score NHL shot tests with date-clustered errors; a row-level within-date permutation overstates (z −6 here).

**Traps and environment (seen 2026-12-30)**
- `research/nhl/cos050_cos051_2026-12-22/phys/pbp` had 600 files at about 4:36 AM PT and 0 a minute later (cause unknown). `CLA-613_scripts/pp.jsonl` (ESPN, 317 games, ESPN ids) is the surviving shot-event extract.
- `nhl_j520.jsonl` covers 35 dates only; Dec 1–6 and seven November dates have prediction files but no panel rows.
- `data/predictions/nhl_*.json` join to j520 exactly on (`generated`, `athlete_id`, `event_id`) and carry the full pmf.
- `CLA-781_scripts/g781.jsonl` NHL rows are all `KXNHLPTS` (2,400; 98% NO); `CLA-436_scripts/boxtok.json` maps ticker tokens to NHL ids (17% unmatched).
- The `run_claude_architect.py` runner allows `python3` with numpy (the parallel runner does not); caps are 60 turns and 2,700 s; writes outside `reports/` are blocked by the guard hook; a `cd` inside a call changes the directory for later calls.
