# CLA-700 scripts: implementation prototype for the CLA-677 follow-through (phase + quote-shape gate v3)

Written by Claude Architect worker 2 on Dec 28 2026, 07:31–07:50 PT. It supports `../cla-700_implementation_prototype_follow_through_on_report_cla_677_fo.md`.

This folder is research, shadow output and prototype only. No SQLite database or `-wal`/`-shm` file was opened. Nothing here made a network call, placed an order, sent an RFQ, edited production code or touched a daemon. No result for a Dec 27+ game was opened. Dec 27 games appear in the Dec 26 pools only as pregame quotes.

## What ran and what did not

| Item | Status |
|---|---|
| `stage_v3.jq` body (inline `jq -n -c`) | **Ran.** It produced both shadow files. |
| Every pass in `passes_v3.md` (inline `jq`) | **Ran**, except that the three D26 build bodies still need to be pasted in by the main thread. |
| Fixture extraction (`fixtures_*.jsonl`) | **Ran** (jq). |
| `cla700_phase_shape_gate_v3.py` | **Unexecuted.** `python3` needs approval in this runner. |
| `test_cla700_gate_v3.py` | **Unexecuted.** 33 unittest cases. |

To run the tests later: `cd` here, then `python3 -m unittest test_cla700_gate_v3 -v`. The selftest is `python3 cla700_phase_shape_gate_v3.py --selftest`.

## Inputs (read-only)

| Input | Use |
|---|---|
| `../CLA-650_scripts/j650.jsonl` | 10,953 ticket-leg rows on 277 tickets, games Dec 3–26. Fields used: `a`, `b`, `mid`, `qc`, `lead`, `y`, `game`, `cls`, `ticket` |
| `/workspace/master-betting/data/prewarm_pool/pool_20261226T*.json` | 22 pools built 19:19–23:53 PT, 4,012 legs |
| `/workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-26.json` | Only `events[].shortName` and `events[].date` (the scheduled tip) are read |

## Outputs

| File | Rows | What |
|---|---|---|
| `shadow_v3_dec26_pregame.jsonl` | 4,012 | Stage v3 in pregame mode. `t_submit` = pool build + 15 min, floor 0.85 |
| `shadow_v3_dec26_live.jsonl` | 4,012 | Stage v3 in live mode. `t_submit` = pool build |
| `dec26_starts.jsonl` | 9 | Trusted start per Dec 26 game (`gk`, `st`, `src`), taken from the pregame shadow |
| `dec26_timed.json` | 1,718 j650 Dec 26 rows | 1,491 timed rows in `.out`, with `ld` = minutes from placement to start; 176 rows have a blank `ts`; 7 games are untimed; `tickets_live` lists 14 tags |
| `fixtures_pool_legs.jsonl` | 25 | Real legs from pools 19:27 and 22:23, one per action/reason/phase/shape cell, tagged `_pool_generated_pt` |
| `fixtures_expected.jsonl` | 25 | The matching rows of `shadow_v3_dec26_pregame.jsonl`, used as the parity oracle |
| `stage_v3.jq` | 1 program | The verbatim stage body, with run notes |
| `passes_v3.md` | — | Verbatim analysis bodies and their outputs |
| `cla700_phase_shape_gate_v3.py` | — | Port plus consumers: `late_slate_live_games`, `late_slate_source`, `ticket_audit`, `dabble16_replace`, `time_ticket_legs` |
| `test_cla700_gate_v3.py` | 33 tests | Unittest suite |
| `multiple_testing_ledger.jsonl` | 10 passes | About 83 looks |

### Run the stage

```
cat /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-26.json /workspace/master-betting/data/prewarm_pool/pool_20261226T*.json | jq -n -c '<body of stage_v3.jq>' > shadow_v3_dec26_pregame.jsonl
```

- The scoreboard must come first in the `cat`.
- For the live file, change `"pregame" as $MODE` to `"live" as $MODE`.

### Run the port

```
python3 cla700_phase_shape_gate_v3.py --pool <pool.json> --out <rows.jsonl> --mode pregame|live [--floor 0.85] [--lag-min 15] [--t-submit 2026-12-26T19:34:00-08:00] [--espn-scoreboard <scoreboard.json>] [--espn-starts <side.json>]
```

## Golden values

**Pregame mode** (4,012 rows):
- Actions: block 2,131, hold 424, pass 1,457.
- `pool_phase_stale`: pregame→live 217, pregame→unknown 374.
- Blocks: `prot_yes_under_96c` 1,305; `below_floor_on_p_shadow` 1,016; `in_game_on_pregame_ticket` 431; `start_clock_untrusted` 374; `live_non_tight_book` 112.
- Holds: `requote_non_tight_book` 1,312; `quote_stale` 431. Every `quote_stale` hold falls on a live leg that is already blocked.
- Clock source: odds_api_commence 3,319; none 372; espn_scoreboard 176; espn+odds_api 143; kalshi 2.
- Passes by family: booster_no 1,063; team_total_yes 356; moneyline_yes 19; prot_floor_yes 19.

**Live mode:**
- 287 in-game legs: TIGHT 240, WIDE 41, ONESIDED 6.
- 195 pass and 92 block (`prot_yes_under_96c` 52, `live_non_tight_book` 47, `below_floor_on_p_shadow` 29).

**Pool clock (NBA against ESPN):**
- 36 legs were labelled pregame although DET@CHI and PHX@DAL had already tipped.
- 181 MEM@LAC legs were labelled pregame within 15 minutes of tip.
- The Odds API commence time runs +10 minutes after ESPN's scheduled tip on all 143 matched legs.
- Kalshi occurrence time runs +3 h after the Odds API commence time on all 3,462 legs.

**j650 in-game, unique contracts:**
- 436 legs: TIGHT 340, which sit −0.9 pp against the mid; non-tight 96, at −8.8 pp against the ask (z −2.39).
- Walk-forward p5 ΔBrier +0.00238, t 2.54. p1 ΔBrier +0.00209, t 1.18.
- Floor on the tight mid at 0.90: 121 legs, 0.926 against 0.921. Floor on the ask at 0.90: 205 legs, 0.878 against 0.926.

**D26 out of sample:**
- `dec26_starts` 9 rows. `dec26_timed` 1,718 rows (176 blank ts, 1,491 timed, 7 untimed games).
- 46 in-game unique legs in 7 games hit 0.935 against an ask of 0.908. Tight books: 22 legs at 0.955. Non-tight: 24 legs at 0.917.
- Brier: 0.0639 at the ask, 0.0649 for p5, 0.0690 for p1.
- 14 tickets carried in-game legs.
- D26_PROT_* went in at 14:16–14:20 PT with CHA@ATL and IND@UTA up to 110 minutes in.
- D26EVE_PROT_* went in at 16:31–16:50 PT with TOR@ORL 32–50 minutes in.
- D26LATE_* went in at 20:08–20:15 PT, entirely in-game.

## Port differences from the stage (intentional)

| Fix | Change | Effect on the Dec 26 replay |
|---|---|---|
| (a) | `game_total_no` maps to booster_no | Family label only: 20 rows, all blocked in pregame mode, and 8 live-mode passes |
| (b) | `kalshi_clock_implies_started` also fires when phase is unknown | 1 extra flag in pregame mode (WASMIN) |
| (c) | Quote clock is the leg's `quote_ts`, else the pool's `generated_pt`; recorded in `quote_clock` | None |
| (d) | `t_submit` defaults by mode; `--t-submit` must carry an offset | None |
| (e) | ESPN starts are keyed `SPORT\|full game_key`. The jq used the 6-letter suffix, NBA only, token 26DEC26 | Same for Dec 26. The port is safe across sports and dates |
| (f) | Odds API commence is trusted within ±36 h of the token date at 20:00Z; trusted start = min(ESPN, Odds API) | As in the jq |
| (g) | Moneyline NO is blocked | None; the Dec 26 pools hold no moneyline NO |
| (i) | `gates` dict added; N1 and X1 are `NOT_EVALUATED`; `injury_status` copied into the row | — |
| (n) | `p_shadow_ask_minus_5c` flag, set only on non-blocked non-tight rows | 424 rows, all holds |

## Desk-check of CLA-677 v2 (`../CLA-677_scripts/cla677_phase_live_gate_v2.py`) and the v3 fix for each

| ID | v2 defect | v3 |
|---|---|---|
| V1 | Reads a per-leg `quote_ts` that the pool never writes, so every leg is held `quote_age_unknown` | Falls back to the pool's `generated_pt`; `quote_clock` is recorded |
| V2 | `t_submit` = now + 15 min even in live mode, so every live leg is held as stale | Live mode defaults to build time; pregame to build + lag |
| V3 | `espn_start_utc` is never written, so the ESPN clock never fires | `--espn-scoreboard` loader and `--espn-starts` side file |
| V4 | The team-name commence fallback has no date check | ±36 h token-date window; otherwise the clock is untrusted |
| V5 | Moneyline NO passes | Blocked: `moneyline_no_not_allowed` |
| V6 | Team-total YES is blocked by a substring match | Families come from `leg_type`; team_total_yes is allowed |
| V7 | Placer rules not mirrored (status, fetch_ok, date token, extreme tail, PROT text) | Still open. The PROT text is stripped from pool output, so it is NOT_EVALUATED on pool input |
| V8 | Injury and steam fields are absent, so the gates are inert | N1/X1 are explicit `NOT_EVALUATED`; `injury_status` copied |
| V9 | A `--t-submit` without an offset is read as UTC | Rejected with `ValueError` |
| V10 | `--pool` without `--out` crashes | `argparse` error |
| V11 | The haircut flag is set on blocked legs | The flag is set on non-blocked rows only |
| V12 | Width hold at > 5¢ while the placer admits up to 8¢ | Kept as the spec: WIDE 5–7¢ holds `requote_non_tight_book`, and > 7.5¢ is ONESIDED |
