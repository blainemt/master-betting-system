# CoS-034: Dabble nightly grader crash, unknown market 'shots' (Bugs, Dec 16 2026 ~9:05 AM PT)

## Root cause
- Nightly entry `scripts/nightly_dabble_grade.py` runs `scripts/daily_dabble_20261115.py` (the newest `scripts/daily_dabble_2026????.py`).
  Dec 16 7:43 AM PT run: dabble rc=1 (`research/daily_grading_2026-12-16/dabble.log`).
- Repro (output to scratch): rc=1, `ValueError: unknown market 'shots'` from `research/dabble_tracking/common.py` `norm_market`.
  The crash is NOT on 2026-12-11_dabble16_1059 (that slip graded 6/16 with 3 unresolved); it is on the next file,
  `slips/2026-12-11_dabble16_1142_A.json`.
- 1142_A and 1142_B (cohort `delivered_to_grok_bot`, "NOT placed") use the `stat` schema with no `market` key. The grader
  converts in memory to `market = 'PROP:player_' + stat`. Their `stat` values are Dabble feed keys:
  `shots` (NHL, stat_label "shots on goal"; 10 legs in A, 12 in B), `three-made` (NBA threes; 2 legs in A),
  `assists_points` (A, Devin Vassell) and `assists_rebounds` (B, Julian Champagnie).
- `shots` and `three-made` are unknown -> ValueError aborts the whole run, so no Dec 11+ output was written.
- `assists_points` matched the `assists` regex and `assists_rebounds` matched the `rebounds` regex (rebounds pattern comes
  first), so once the crash was fixed those two combo legs would have been graded on the wrong single stat:
  Vassell assists 3 vs 13.5 More = loss (correct points+assists 16 = win); Champagnie rebounds 5 vs 5.5 More = loss
  (correct rebounds+assists 8 = win).
- No other unknown market names exist in any slip (all slips scanned, including alternates) or in picks_log.jsonl.

## Mapping check
- `shots` -> `shots_on_goal`: all 22 legs are NHL with stat_label "shots on goal". Graded from ESPN box column `S`
  (shots on goal). The ESPN `SOG` column is 0 for every skater in these boxes, so it is not used.
- `three-made` -> `threes` (ESPN `3PT` made). `assists_points` -> `points_assists` (PTS+AST).
  `assists_rebounds` -> `rebounds_assists` (REB+AST).
- Player identity/team: every A/B leg matched exactly one ESPN athlete, on the team named in the slip.
  Sides and lines were kept as saved. All lines are .5, so there are no pushes.

## Fix
- `research/bugs/dabble_shots_market_cos034.patch`: +8 lines in `common.py`, adding exact aliases for the four feed keys
  before the regex loop. Applied to the working tree. Before: common.py sha256 dcfb2f60...b46 (identical to HEAD),
  no uncommitted edits, so no collision. common.py is a market-name normalizer, not a model. Saved before-copy:
  `/workspace/bugs_cos034/common.py.before`.
- Sidecar `research/bugs/cos034_dabble/nightly_dabble_grade_cos034.py`: runs the unchanged nightly grader in-process,
  applies the same aliases (so it also works if the patch is reverted), and redirects the evidence cache to a scratch
  copy so the shared `data/iteration/dabble_2026-11-15/evidence/manifest.json` (uncommitted edits by others) is not rewritten.
  `--extra-evidence` supplies saved final ESPN boxes read-only. Output dir must be new and outside data/ and
  research/dabble_tracking/.
- Test `tests/test_dabble_shots_market_cos034.py`: 7 tests. With the pre-fix common.py: 4 failed, 3 passed.
  After the fix: 7 passed.

## Regrade (sidecar, snapshot research/daily_grading_2026-12-16/dabble_snapshot, through Dec 15)
See `regraded_legs_dec10_onward.csv`, `regraded_dabble_ledger_thru_2026-12-15.csv`,
`regraded_dabble_slips_summary_thru_2026-12-15.json`. research/dabble_tracking/results_ledger.csv and picks_log.jsonl
were not written (sha256 unchanged).

| slip | cohort | hits | W/L/unres | note |
|---|---|---|---|---|
| 2026-12-10_dabble16_1054 | delivered (superseded, exclude_from_grading) | 10/16 | 10/6/0 | |
| 2026-12-10_dabble16_1240 | held_for_review | 6/16 | 6/10/0 | |
| 2026-12-10_dabble16_1250 | held_for_review | 11/16 | 11/5/0 | |
| 2026-12-10_dabble16_1256 | held_for_review | 11/16 | 11/5/0 | |
| 2026-12-10_dabble16_1530 | held_for_review | 12/16 | 12/4/0 | |
| 2026-12-10_dabble16_1530_thompson | delivered | 12/16 | 12/4/0 | |
| 2026-12-10_entered_300x | Blaine entry, $2, 300x | 11/16 | 11/5/0 | results_ledger already has payout $0.06, profit -$1.94 |
| 2026-12-10_entered_500x | Blaine entry, $2, 500x | 9/16 | 9/7/0 | results_ledger already has payout $0.00, profit -$2.00 |
| 2026-12-11_dabble16_1059 | held_for_review, excluded | 7/16 | 7/8/1 | Quinton Byfield (LA) points More 0.5 unresolved: not in the ESPN or NHL official LA@SJ box; his NHL game log goes Dec 9 -> Dec 15 (did not play). Grader only voids explicit DNP |
| 2026-12-11_dabble16_1142_A | delivered_to_grok_bot, not placed | 10/16 | 10/6/0 | |
| 2026-12-11_dabble16_1142_B | delivered_to_grok_bot, not placed | 8/16 | 8/8/0 | |

No pushes or voids. No Dec 12-15 slip files exist. LA @ SJ (401892908) final box was not in the grader cache; it was
fetched from the public ESPN summary into research/bugs/cos034_dabble/evidence/ and supplied with --extra-evidence.

## Other findings (not changed)
- The newer `research/dabble_tracking/grade_dabble.py` is not the nightly grader. Run on the slips directory it exits rc=2
  "Manifest intake rejected": it rejects the stat-schema slips (no `market` key), unknown cohorts
  (`delivered_to_grok_bot`, `not_adopted`), and older modes. Separate issue.
- Side effect: my first repro run of the old grader (offline, scratch output) copied two already-saved final boxes
  (`nfl_401873109.json`, `nhl_401892904.json`) from research/dabble_tracking/evidence into the shared grader cache
  data/iteration/dabble_2026-11-15/evidence and updated its manifest. This is the grader's normal cache fill. Nothing was
  removed. Later runs used the sidecar with a scratch cache.
