# CLA-238 scripts: referee crew whistle rate, shadow prototype

Built 2026-12-27 by Claude Architect Worker 5. Read-only on `data/` and `research/context/`. Report:
`../cla-238_implementation_prototype_referee_crew_whistle_rate.md`.

**What ran and what did not.** Python was refused in this runner (`python3 -c "print(1)"` needs approval), and so
were `jq -f` and `jq --arg`. Every number and every output file here came from the five jq programs below, pasted
inline between single quotes. `crew_whistle.py` and `test_crew_whistle.py` are a port of those programs and have
**never been executed**. First step wherever Python runs: `python3 -m unittest test_crew_whistle -v` from this
folder. No database was opened, no production file was edited, no network call was made.

`R` = `research/claude_architect/reports`, `S` = this folder.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_games.jq` | | ESPN summary (NBA or NCAAB) -> one finished-game row |
| `stage_b_rater.jq` | | game rows of one sport -> as-of crew index per game, rating snapshots, final state |
| `stage_c0_context.jq` | | `research/context/<date>.json` -> pregame crew rows |
| `stage_c_shadow_games.jq` | | snapshots + pregame crew rows (+ clock) -> shadow game rows, schema `cla238.crew_whistle.game.v1` |
| `stage_d_shadow_legs.jq` | | shadow game rows + leg requests -> shadow leg rows, schema `cla238.crew_whistle.leg.v1` |
| `ga_nba_2026.jsonl` | 344 | stage A on `data/raw/nba_v2/summary/*.json` (2026-27 games on disk, to Dec 25) |
| `ga_ncaab_2026.jsonl` | 2,754 | stage A on `data/cbb/summaries/*.json` |
| `crew_nba.jsonl` | 4,004 + 30 + 1 | stage B on `R/CLA-148_scripts/nba_hist.jsonl` + `ga_nba_2026.jsonl`: game rows, last 30 snapshots, state |
| `crew_nhl.jsonl` | 4,354 + 30 + 1 | stage B on `R/CLA-148_scripts/nhl_g.jsonl` (referees end Nov 28 2026) |
| `crew_ncaab.jsonl` | 2,696 + 30 + 1 | stage B on `ga_ncaab_2026.jsonl` |
| `pregame_crews.jsonl` | 613 | stage C0 on `research/context/2026-12-*.json` (NBA 89, NHL 87, NCAAB 437 with no officials) |
| `clock_run.json` | 1 | `{kind: "clock", generated_at_utc}` of the run |
| `shadow_crew_games_dec2026.jsonl` | 613 | **shadow game rows** for every pregame snapshot game, Dec 8 to Dec 26 (51 keys) |
| `shadow_crew_games_2026-12-26.jsonl` | 19 | the Dec 26 slate only (latest snapshot on disk; no Dec 27 snapshot existed at run time) |
| `leg_requests_dec2026.jsonl` | 3,782 | leg requests built from `R/CLA-148_scripts/nba_legs_crew.jsonl`: quotes under 5c wide, ask 90c+, `p_base = min(model, mid)` |
| `shadow_crew_legs_dec2026.jsonl` | 3,782 | **shadow leg rows** (34 keys); `outcome` carried through for the replay tables |
| `crew_whistle.py`, `test_crew_whistle.py` | | Python port and 32 unittest methods. Never executed |
| `tests/fixture_a_summaries.jsonl`, `expected_a.jsonl` | 4 / 2 | synthetic summaries (overtime NBA, scheduled, NCAAB, half box) and golden rows |
| `tests/fixture_b_games.jsonl`, `expected_b.jsonl` | 9 / 9 | toy games over two seasons and golden rows (6 games, 2 snapshots, state) |
| `tests/fixture_c_inputs.jsonl`, `expected_c.jsonl` | 17 / 11 | clock, snapshots, pregame crews covering every status, and golden rows |
| `tests/fixture_d_legs.jsonl`, `expected_d.jsonl` | 9 / 9 | leg requests (Kalshi YES and NO, Dabble, NHL total, unusable crews) and golden rows |

## Commands (each `<...>` is the body of the named `.jq` file pasted inline)

```
# A. finished games
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_games.jq>' > S/ga_nba_2026.jsonl
cat data/cbb/summaries/*.json      | jq -c '<stage_a_games.jq>' > S/ga_ncaab_2026.jsonl

# B. as-of rater, one sport per call (sport is read from the rows; rows with no `sp` count as NBA)
cat R/CLA-148_scripts/nba_hist.jsonl S/ga_nba_2026.jsonl | jq -s -c '<stage_b_rater.jq>' > S/crew_nba.jsonl
jq -s -c '<stage_b_rater.jq>' R/CLA-148_scripts/nhl_g.jsonl > S/crew_nhl.jsonl
jq -s -c '<stage_b_rater.jq>' S/ga_ncaab_2026.jsonl          > S/crew_ncaab.jsonl

# C0. pregame crews
cat research/context/2026-12-*.json | jq -c '<stage_c0_context.jq>' > S/pregame_crews.jsonl

# C. shadow game rows (one stream; the program tells inputs apart by `kind` and `src`)
jq -n -c '{kind: "clock", generated_at_utc: (now | floor | todate)}' > S/clock_run.json
cat S/crew_nba.jsonl S/crew_nhl.jsonl S/pregame_crews.jsonl S/clock_run.json \
  | jq -n -c '<stage_c_shadow_games.jq>' > S/shadow_crew_games_<slate>.jsonl

# D. shadow leg rows
cat S/shadow_crew_games_<slate>.jsonl S/leg_requests.jsonl | jq -n -c '<stage_d_shadow_legs.jq>' > S/shadow_crew_legs_<slate>.jsonl
```

Leg request layout: `{src: "leg", leg_key, platform ("kalshi" | "dabble"), sport, event_id (ESPN), market, side
("yes" | "no" | "over" | "under" | "more" | "less"), player, rung, ticker, p_base, ask, bid}`.

## Golden values

| Check | Value |
|---|---|
| Stage A, NBA | 344 rows; fouls differ from the CLA-148 player-box sums in 5 games (largest gap 2) |
| Stage B vs `R/CLA-148_scripts/nba_crew.jsonl` | 2023-24, 2024-25, 2025-26: 3,660 games, index identical; 2026-27: 344 games, largest gap 0.019 |
| Stage B vs `R/CLA-148_scripts/nhl_crew.jsonl` | 4,354 games, index identical |
| Stage B vs `R/CLA-148_scripts/ncaab_crew.jsonl` | 2,696 games, correlation 0.984 (Pacific dates and overtime minutes from line scores here) |
| NBA state | as of 2026-12-25: 344 games this season, 94 referees, previous-season mean 39.47 fouls per 48, this season 42.96 |
| Stage C | 613 rows: NBA 85 rated + 4 unrated, NHL 82 rated + 5 unrated, NCAAB 437 `CREW_MISSING`; 167 `usable_prebet` |
| Stage C vs stage B | 60 pregame NBA crews have a box on disk, 59 equal the post-game crew; largest z gap 0.00005 (rounding) |
| Stage C vs production index | correlation 0.73 (NBA, 85 games), 0.93 (NHL, 77 games) |
| Stage D | 3,782 rows: 2,690 usable on 77 games, 136 unrated, 956 with no pregame crew row; 736 usable `prot_required` |
| Fixtures | hand values in report section 9 equal the golden rows |

## Traps

- `jq --arg` is refused in this runner, so stage B reads the sport from the rows and stage C reads the clock from
  the stream.
- The index has a common offset (NBA mean about -0.3 to -0.5, NCAAB -0.7, NHL +0.03 to +0.07) because foul rates
  fall through a season while the league base is a season-to-date mean. Dividing the raw index by its SD gives
  lopsided flags (3 high against 26 low games in the first run). z is therefore centred and scaled on rated games
  strictly before the date (`zs` in each snapshot).
- `0 * negative` prints as `-0` in jq; stage D normalises it.
- The NCAAB context rows carry no officials (`not_covered_ncaab`), so NCAAB has no pregame path.
- NHL referee history ends Nov 28 2026; every December NHL row is scored from that snapshot and games after
  Dec 12 carry `STATE_STALE`.
- NBA summaries on disk have holes (344 of about 460 games played), so referee game counts are lower than true.
- A threshold cell is not a finding: the points-floor cell under low-whistle crews (20 legs, 15 points short)
  shrinks from a slope of 5.2 to 1.6 points per z on the wider 75c+ sample. Print the slope, a placebo and a
  date-block split first.

## Timing

About 40 minutes of wall clock and roughly 45 tool turns. The NCAAB passes over 1.9 GB of summaries take about a
minute each.
