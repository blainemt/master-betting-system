# CLA-234 scripts — NBA-07 self-created shot creation, shadow prototype

Report: `../cla-234_implementation_prototype_self_created_shot_creation_and_effi.md`

Everything here is read-only research output. No row changes a leg, a price or a stake
(`promoted: false`, `action: "NONE"`, `leg_adjust_pp: 0`, `max_stake_change_usd: 0`).

## What ran and what did not

| Item | Status |
|---|---|
| `stage_a` … `stage_f` jq programs | **Ran** on real data. They produced every output file here. |
| `self_creation.py` | **Never executed.** The runner refused every `python3` form. It mirrors the jq stages. |
| `test_self_creation.py` | **Never executed.** Asserts the Python port equals the jq outputs in `tests/`. |
| `stage_*.jq` files | Saved bodies. The runner refuses `jq -f`, so each body was pasted inline between single quotes. They were not run from disk. |

Before using the Python: `python3 -m unittest test_self_creation -v` from this folder. A failure means the port
differs from the prototype of record; fix the port, not the expected files.

## Pipeline

Run from the repository root. `<A>` … `<F>` stand for the body of the matching `.jq` file. `S=research/claude_architect/reports/CLA-234_scripts`.

| Stage | Command form as run | Output |
|---|---|---|
| A player-games | `cat data/raw/nba_v2/summary/*.json \| jq -c '<A>' > $S/pg234.jsonl` | 7,578 rows, 344 games |
| B history features | `cat $S/prior_2526.json $S/pg234.jsonl \| jq -s -c '<B>' > $S/feat234.jsonl` | 7,578 rows (3,965 with 8+ prior games) |
| C1 as-of state | `echo '{"cutoff":"2026-12-27"}' \| cat - $S/prior_2526.json $S/pg234.jsonl \| jq -s -c '<C1>'` | 530 rows: 1 league, 30 team, 499 player |
| C2 shadow feed | `cat $S/state234_<d>.jsonl research/claude_architect/reports/CLA-093_scripts/feed_players.jsonl data/predictions/nba_<d>.json data/raw/nba_v2/scoreboard/2026-1[0-2]-*.json \| jq -s -c '<C2>'` | 424 rows (Dec 27), 286 (Dec 26) |
| D leg views | `cat $S/shadow_nba07_<d>.jsonl legs.jsonl \| jq -s -c '<D>'` | one row per leg, then one per ticket |
| E scorecard | `jq -s -c '<E>' ledger.jsonl`; prepend `{"cfg":{"min_date":"2026-12-26"}}` to count unseen dates only | one JSON object |
| F switch list | `echo '{"switch":{"capped_athlete_ids":["3202"],"min_k":35,"min_p":0.92}}' \| cat - $S/legs_audit_<d>.jsonl \| jq -s -c '<F>'` | ranked candidates |

Python equivalents (unexecuted): `python3 self_creation.py parse|history|state|shadow|legs|scorecard|switch --help`.

For a backtest slate use the **earliest pre-tip** prediction file (Dec 26 used `nba_2026-12-26_0845.json`), never the end-of-day file.

## Leg input rows for stage D

```
{"leg_id":"L1","book":"kalshi","ticker":"KXNBAPTSPROT-26DEC27OKCHOU-HOUKDURANT7-15","side":"yes","ticket_id":"T1","ask":0.95,"bid":0.93,"y":null}
{"leg_id":"L10","book":"dabble","player":"Jared McCain","stat":"points","line":15.5,"side":"more","slip_id":"S1","slate_date":"2026-12-27"}
```

Kalshi legs join on game code + team + player token (retry after stripping a trailing `PG|SG|SF|PF`).
Dabble legs join on slate date + normalised name; rung = `floor(line + 0.5)`.

## Checks run

| Check | Result |
|---|---|
| Stage A vs executed CLA-144 `pg144.jsonl` (2026-27) | 7,578 / 7,578 rows; 0 differences on 16 count fields and slate date; `sca` max diff 5.0e-5 (reference rounded) |
| Stage B vs `feat144.jsonl` | game counts identical; max diff `sca_sh` 4.3e-6, `sc_efg` 2.7e-6, opponent 8.5e-7 |
| Replay cells vs CLA-144 §6.2 / §6.4 | identical (NO ask ≥ 0.90: high 143/127, mid 150/137, low 286/271) |
| Stage A fixture | five `sca` values equal hand sums of unit credits |
| Stage D fixture | 13 legs cover every class, note and unmatched reason |
| Stage E fixture | C2 gap −50 points as designed |

## Files

| File | Rows | Notes |
|---|---|---|
| `pg234.jsonl` | 7,578 | player-game creation counts, Oct 20–Dec 25 |
| `prior_2526.json` | 582 players | frozen 2025-26 sums from CLA-144 `pg144.jsonl` (26,635 rows) + league sums |
| `feat234.jsonl` | 7,578 | strictly-earlier features, for backtests |
| `state234_2026-12-26.jsonl`, `state234_2026-12-27.jsonl` | 530 each | as-of state |
| `shadow_nba07_2026-12-26.jsonl` | 286 | 8 games; vendor usable 0 (as-of guard) |
| `shadow_nba07_2026-12-27.jsonl` | 424 | 12 games; OK 45, STALE_HISTORY 239, PLAYER_OUT 72, HISTORY_LT_8 54, NO_HISTORY 14 |
| `legs234.jsonl` | 3,753 | graded points legs Dec 3–25 from `CLA-053_scripts/nba_panel.jsonl`; 2,776 pass the quote filter |
| `scorecard_replay_dec03_dec25.json` | 1 | stage E on `legs234.jsonl` |
| `fwd_dec26_raw.jsonl`, `ft_dec26_pts.jsonl`, `legs_dec26.jsonl` | 909 / 263 / 83 | Dec 26 combo-ledger leg grades, tracker quotes, unique legs |
| `legs_audit_2026-12-26.jsonl`, `scorecard_forward_dec26.json` | — | Dec 26 leg views and scorecard |
| `legs_dec27_tracker.jsonl`, `legs_audit_2026-12-27.jsonl` | 299 | today's tracker legs (quotes 06:08 PT), ungraded |
| `switch_example_2026-12-27.jsonl` | 8 | Durant capped, rung 35+, min probability 0.90: none qualifies |
| `tests/` | — | fixtures and expected outputs for stages A–F |

## Traps met

- **Summary folder gaps.** Nov 18–30 and Dec 22, 23, 26 games are not on disk. "Stale" means a team game missing *after* the team's last on-disk game; counting every missing game marks all 24 teams stale and tells you nothing.
- **Mixed quote times.** Pairing a ledger ask (ticket time) with a tracker bid (later) produced a bid above the ask. Take ask and bid from the same tracker snapshot; PROT legs keep the ledger ask and no bid.
- **Null asks.** One ledger leg has a bid and no ask; the scorecard filters `ask != null` first.
- **Dec 26 tracker legs are ungraded** (`research/forward_tracker/results.jsonl` last written Dec 26 02:05). Grades came from `data/real_kalshi_combos.jsonl` `leg_grades`.
- **Switch list must rank quoted legs.** Ranking the whole feed by model probability surfaces bench players at "NO 35+" with no real market.
- **Vendor snapshot** is one date (2026-12-26): usable for slates after it, never for backtests.
- **Runner.** No `python3`, `jq -f`, `--slurpfile`, awk or duckdb. Keep each pasted jq body under about 9,000 characters; no apostrophes or `#` inside it.
