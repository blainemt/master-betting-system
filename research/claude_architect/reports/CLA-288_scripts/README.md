# CLA-288 scripts: implementation prototype for "Queued for Freebuff Pro" (EXT-001/002/003)

Research and shadow only. No database is opened, nothing is placed, no RFQ is sent, no production file is
edited. Every shadow row carries `shadow_only: true` and `shadow_stake_usd: 0.0`. Everything below was
**executed** in the CLA-288 session (2026-12-27, Python 3 available; 30 unit tests pass).

Run from this folder (`research/claude_architect/reports/CLA-288_scripts/`):

| Command | What it does | Runtime | Output |
|---|---|---|---|
| `python3 cla288_ext_queue_engine.py selftest` | 30 unit tests (engine + consumers) | 4 s | `OK` |
| `python3 cla288_ext_queue_engine.py walkforward --out wf_summary.json --legs-out wf_legs.jsonl` | chronological walk-forward of the tail engine, six sports, totals and spreads | about 7 min | 60 cells, 107,778 synthetic legs |
| `python3 print_wf.py` | prints the 60 cells (Brier differences ×10⁻⁴ with date-clustered SE) | 1 s | stdout |
| `python3 calib_bins.py` | reliability bins and per-season Brier wins | 20 s | stdout |
| `python3 cla288_ext_queue_engine.py ladder --snapshot /workspace/master-betting/data/raw/weekend_football/20261226T1820 --asof 2026-12-26 --out ladder_shadow_rows.jsonl --comps-out ladder_tail_comps.jsonl` | Kalshi NFL/NCAAF total and spread ladders: market-implied tails vs engine, and one shadow row per tight 85c+ rung | 1 s | 294 rows, 103 comparisons |
| `python3 print_ladder.py` | summary of the two ladder files | 1 s | stdout |
| `python3 placed_game_line_legs.py` | unique placed total/spread legs in `research/loss_autopsy/legs_all.jsonl` | 2 s | `placed_game_line_legs.jsonl` (873 legs) |
| `python3 placed_totals_engine_check.py` | engine vs ask on placed pregame total legs (join on date ±1 and final total) | 10 s | `placed_totals_scored.jsonl` (94 joined of 364) |
| `python3 cla288_consumers.py --rows ladder_shadow_rows.jsonl --ticket ticket_example.json` | pre-bet audit block for an example $5.00 ticket | 1 s | `prebet_audit_example.json` |

Schema: `cla288_shadow_schema.json` (JSON Schema 2020-12). All 294 ladder rows and the example audit
validate with `jsonschema`.

## Files

- `cla288_ext_queue_engine.py`: the prototype. `TailEngine` (EXT-001), `live_formula_total_under` (port of
  `research/live_snipe/prewarm_pool.py:893-897`), Kalshi ladder readers, `goalie_start_bucket` and
  `load_goalie_start_table` (EXT-002b), `two_speed_projection` (EXT-002a), `price_band` and
  `ticket_value` (EXT-003), `shadow_game_line_row`.
- `cla288_consumers.py`: adapters for the parlay builder, the Dabble 16-leg builder and the pre-bet audit.
- `test_cla288_engine.py`, `test_cla288_consumers.py`: unit tests (picked up by `selftest`).
- `probe_snapshot.py`, `probe_snapshot2.py`: one-off shape probes of the snapshot folder.

## Inputs (read-only)

- `research/claude_architect/reports/CLA-113_scripts/games_{nfl,mlb,nba,ncaab,ncaaf,nhl}.jsonl`
  (closing total `tc`, final total `ft`, closing home spread `sc` with negative = home favoured, home margin `hm`).
- `data/raw/weekend_football/20261226T1820/*.json` (Kalshi events snapshot, fetched 2026-12-26 18:25 UTC).
- `research/claude_architect/reports/CLA-190_scripts/nhl_goalie_start_wf.jsonl` (3,184 team-games, 2025-10-27 to 2026-12-22).
- `research/loss_autopsy/legs_all.jsonl` (placed ticket legs, Dec 1-25).

## Check values

- `selftest`: `Ran 30 tests ... OK`.
- `walkforward`: `60 cells from 107778 synthetic legs`. NFL total floor q=0.90: n 2,455, hit 92.9, formula 89.9,
  V3 92.0, ΔBrier V3−formula −8.22 (SE 2.33) ×10⁻⁴. MLB total ceiling q=0.90: n 8,665, hit 87.5, formula 90.0, V3 87.6.
- `ladder`: `294 shadow rows and 103 tail comparisons`; NFL totals at 17.25: market 10.3 / 7.7, engine 10.3 / 7.3.
- `load_goalie_start_table()`: 3,184 keys; buckets 548 backup_likely, 1,596 uncertain, 1,040 no1_likely.

## Known limits

- `TailEngine` queries are O(n) per call (fine for a slate; the full walk-forward takes about 7 minutes).
- The spread "formula" is a symmetric normal centred on the spread with `MARGIN_SD`. The live code
  (`prewarm_pool.normal_margin_cover`) centres on a moneyline-implied mean instead, so the spread comparison
  is an analogue, not a port.
- `placed_totals_engine_check.py` joins on final total, which is ambiguous for most NCAAB games (270 of 364
  dropped). A team-code join is the next step.
