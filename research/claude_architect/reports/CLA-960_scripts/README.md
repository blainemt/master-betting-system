# CLA-960 scripts: walk-forward validation, niche models and reverse-engineered sharp accounts (pass 4)

Serial runner, 2026-12-30, 7:12–7:40 AM PT. Research and shadow prototype only. Python 3.13 with numpy, pandas, pyarrow and scikit-learn ran in this runner (script files; no `python3 -c`).

- No SQLite database, `-wal`/`-shm` file or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** `wf_recipes.load()` asserts every panel ends before 2026-12-27. The sportsbook parquet under `data/odds_api_historical/` holds prices only.

## Run order (absolute paths; a `cd` joined to a redirect is refused, and so is any shell variable)

```
python3 -u <S>/wf_recipes.py            > <S>/wf_recipes_stdout.txt        # ~40 s
python3 -u <S>/wf_followup.py f2        > <S>/wf_followup_f2_stdout.txt    # ~40 s
python3 -u <S>/wf_followup.py f1        > <S>/wf_followup_f1_stdout.txt    # ~2 min, reads 738 parquet files
python3 -u <S>/wf_f3.py                 > <S>/wf_f3_stdout.txt
python3 -u <S>/leak_check.py            > <S>/leak_check_stdout.txt
python3 -u <S>/cla960_shadow.py                                           # self-test
python3 <S>/probe_event_odds.py                                           # ~3 min, layout probe
```
`<S>` = `/workspace/master-betting/research/claude_architect/reports/CLA-960_scripts`.

## Inputs (all saved by earlier briefs)

| File | Used as |
|---|---|
| `CLA-951_scripts/p951.jsonl` | tracker legs at tip − 60 min, Dec 3–26, with model `cp` |
| `CLA-939_scripts/per939_raw.jsonl` | Kalshi period markets, quote 2 h or more pre-game |
| `CLA-952_scripts/u_mlb.jsonl`, `u_plc.jsonl` | MLB strikeout ladder; placed legs |
| `CLA-781_scripts/g781.jsonl` | tracker legs with first and last quote times (leak check) |
| `data/odds_api_historical/game_snapshots/sport=*/snap_202612*.parquet` | stamped book game lines (f1) |
| `data/odds_api_historical/event_odds/` | prop and alt-line snapshots (probe only) |

## Check values

- Loaded rows: trk 28,866; per 133,950 (66,975 markets × 2 sides); mlb 12,543; plc 3,932.
- Period panel, ask 60–70c: 13,878 legs, hit 63.70, ask 64.59. Tracker 95c+ YES side: 624 legs, hit 98.72, mid 96.56.
- Walk-forward band shift, period, all prices: dBrier +0.00003, t 1.39, 123,690 legs, 44 dates.
- Isotonic, period, all: dBrier +0.00015, t 3.33.
- Shadow self-test: `S960_1_NCAAB_YES95` 414 legs, 99.52% hit; `S960_2_MODEL_GE3_AT90` 480 legs, 95.42%; "asserts ok".
- NBA prop close snapshot: snapshot − tip median −4.4 min; snapshot − `market_last_update` median 0.3 min.

## Traps

- The tracker's TAIL and ML legs are all NCAAB; its FLOOR and CEIL legs are NBA and NHL props. A "tail" result on the tracker is an NCAAB result.
- `p951.jsonl` has no ticker containing `PROT`; protected floors can only be scored on placed legs (`u_plc.jsonl`, `cat == "PFLOOR"`).
- `market_last_update` in the Odds API parquet is a refresh stamp, not a price-change stamp. Do not use it as an as-of filter.
- A game snapshot pulled for one tip block lists every upcoming game, so it is an as-of line for later games (median 64 min before tip).
- `CLA-185_scripts/featx.jsonl`, `CLA-285_scripts/legs_book_nba.jsonl` and `CLA-284_scripts/book_props_*.jsonl` are gone; S658-1 cannot be re-scored from its own files.
- Period-panel YES and NO legs of one market mirror each other; cluster by date or game, never treat the two sides as independent.
- Python buffers stdout when redirected; a run killed by `timeout` leaves an empty file. Use `python3 -u`.
- The S960-1 width cut (≤ 3c) was chosen after seeing the width table. The frozen label is what the sealed forward test scores.
