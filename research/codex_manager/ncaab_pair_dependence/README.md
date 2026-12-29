# NCAAB same-game pair dependence helper

Descriptive audit (Blindspots pass 79), not a model look. See [REPORT.md](REPORT.md).

```sh
cd /workspace/master-betting
python3 -m pytest -q research/codex_manager/ncaab_pair_dependence/test_dep_ratio.py
# optional refresh of ratios.json (reads the 19e3862f8 study snapshot + game_lines.db read-only)
python3 research/codex_manager/ncaab_pair_dependence/measure.py
```

`dep_ratio.ratio_to_apply(...)` returns 1.0 unless that bucket's bootstrap upper 95% CI is below 0.98. Under the current table it always returns 1.0 for the requested pair types.

## Patch for Bet Placer (not applied here)

Primary target is the live **dec04_hp** builder, which at 11:25 AM PT added an interim ban: NCAAB same-game pairs only if they are TOTAL-YES + SPREAD-YES (or a single leg). This audit does not support that ban. The patch lifts it (MAXPG still caps legs per game), attaches read-only pregame book lines, and logs pair type. Model/cal joints stay independent under the current table (no upper CI < 0.98). Ask joint is never changed. The same hook is also applied to dec03_hp (no pair ban there).

```sh
cd /workspace/master-betting
patch -p1 --dry-run < research/codex_manager/ncaab_pair_dependence/build5_cbbpool_pair_dependence.patch
patch -p1 < research/codex_manager/ncaab_pair_dependence/build5_cbbpool_pair_dependence.patch
```

Touches `research/live_snipe/dec04_hp/{build5.py,cbbpool.py}` and the same two files under `dec03_hp`. After apply, rebuild the CBB pool (`cbbpool.py`) so legs carry `book_home_spread` / `book_total` before the next `build5` run.

To revert an unchanged apply: `patch -p1 -R < research/codex_manager/ncaab_pair_dependence/build5_cbbpool_pair_dependence.patch` (dry-run first).

Do not apply this and then run a live (non-`--dry`) `build5` without the usual placement review. This folder did not run `build5` or `cbbpool.py`.
