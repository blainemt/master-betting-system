# CLA-699 scripts: findings engine prototype (pass 2)

These scripts implement the 2026-12-26 discovery "Findings" (`research/discovery/2026-12-26_discovery.md`) as a shadow engine, building on the CLA-682 walk-forward. They are for research and shadow use only. Nothing here touches a database, Kalshi, an RFQ, the placer or a daemon.

`S` stands for `research/claude_architect/reports/CLA-699_scripts`. Every result was produced by an inline single-line `jq` program, because this runner asks for approval before running `python3`. `lib.jq` is the reference implementation. Paste its body in front of a program, or run `jq -f`/`-L` outside this runner. `cla699_findings_engine.py` is a line-for-line Python port with the same 18 unit tests, but it was **not run** here.

## Files

| File | Rows | What |
|---|---:|---|
| `lib.jq` | 1 line | `leg_row`, `murphy`, `binlo`, `pdiff`, `board`, `prot_tel`, `ticket`, `dabble16`, `dshift`, `band`, `cls_of` |
| `cla699_findings_engine.py` | | Python port and `unittest` class `T` (not run) |
| `legs.jsonl` | 20,042 | CLA-682 `wf.jsonl` with the model (`c`) and mid (`m`) rows joined into one row per test leg. `p` holds 10 candidate probabilities: `mid, ask, model, model_shift, model_platt, model_iso, min_model_mid, mid_shift, mid_platt, mid_iso`. `cls` is NCAAB_LINES, NO_CEIL or YES_FLOOR |
| `calib_tables.json` | 25 cells | Placed unique legs graded through Dec 26 (`CLA-175_scripts/tl.jsonl`), hit rate by `cls|ask_band` |
| `prob_board_2026-12-27.jsonl` | 17 | Board output for the Dec 27 slate: 3 classes and 14 cells, 14-day window, 1-day grade lag, data through Dec 25 |
| `shadow_2026-12-28.jsonl` | 171 | `leg_row` run on `data/prewarm_pool/latest_pool.json` (generated Dec 28, 04:31 PT). Prices only; no results were read |

## Build `legs.jsonl`

```
jq -s -c 'group_by(.d + "|" + .k) | .[] | map(select(.in == "c")) as $c | map(select(.in == "m")) as $q | select(($c|length) == ($q|length)) | range(0; $c|length) as $i | $c[$i] as $r | $q[$i] as $s | {d: $r.d, k: $r.k, sp: $r.sp, fam: $r.fam, sd: $r.sd, cls: (if $r.sp == "ncaab" then "NCAAB_LINES" elif $r.sd == "no" then "NO_CEIL" else "YES_FLOOR" end), g: $r.g, a: $r.a, m: $r.m, y: $r.y, w: $r.w, h: $r.h, ok: ($r.m == $s.m and $r.a == $s.a and $r.y == $s.y), p: {mid: $r.m, ask: $r.a, model: $r.x, model_shift: $r.ps, model_platt: $r.pl, model_iso: $r.iso, min_model_mid: ([$r.x, $r.m]|min), mid_shift: $s.ps, mid_platt: $s.pl, mid_iso: $s.iso}}' research/claude_architect/reports/CLA-682_scripts/wf.jsonl > S/legs.jsonl
```

Expected output: 20,042 rows, 0 with `ok == false`, 16 dates (Dec 8–26), 14 cells. At mid 0.90+: NCAAB 3,376, NO_CEIL 2,362, YES_FLOOR 612. This matches the CLA-682 goldens.

## Board backtest (report §3.1)

The program is the `board`/`pdiff` logic from `lib.jq`, run at both levels (`k` cell and `cls` class) with lag 0 and lag 1, over every date. A window is eligible when it has at least 10 dates and 300 legs.

| Level | Lag | Windows | Eligible | Pass t ≥ 3 | Best eligible t |
|---|---:|---:|---:|---:|---|
| cell | 0 | 1,431 | 99 | 0 | 0.73 (`mid_iso`, ncaab spread NO, Dec 21) |
| cell | 1 | 1,359 | 126 | 0 | 1.84 (`model`, nba assists NO, Dec 25) |
| class | 0 | 342 | 54 | 0 | 0.43 (`model`, NO_CEIL, Dec 23) |
| class | 1 | 324 | 54 | 0 | 0.14 (`mid_shift`, NCAAB, Dec 22) |

Windows below the minimum can show absurd values: t 1,786.9 for `ask` on 2 dates and 31 legs.

## Unit tests (19, all pass in jq)

The tests ran as three inline calls (the harness rejects a single call that long) with `S/calib_tables.json` as input.

| Test | Checks |
|---|---|
| T01 | `*PROT` ask 0.99 / bid 0.93 gives mid 0.96, width 0.06, half spread 0.03, `WARN_WIDE_QUOTE`, history hit 1.0 |
| T02 | `*PROT` ask 0.95 is flagged `WARN_PROT_BELOW_96`, p_leg 0.945 |
| T03 | Unprotected YES player prop gives `BLOCK_UNPROT_YES_PROP` |
| T04 | NCAAB leg gives `BLOCK_NCAAB_LIVE` |
| T05 | NHL spread NO at 0.98/0.96 passes at mid 0.97 |
| T06 | Zero bid falls back to the ask with `WARN_NO_BID` |
| T07 | Murphy on {0.9:1, 0.9:0, 0.1:0, 0.1:0}: Brier 0.21, REL 0.085, RES 0.0625, UNC 0.1875 |
| T08 | `binlo(10; 7; 0.95)` = 0.011504 |
| T09 | Board leaves the mid for an informative candidate on 12 dates and 360 legs (t 23.6) |
| T10 | Board keeps the mid on a 6-date window even at t 15.9 |
| T11 | `*PROT` 96¢+ miss alert fires at 15 of 20 legs with a 0.97 ask (p 0.00026) |
| T12 | Ticket spread drag for (0.95/0.96, 0.97/0.98) is 0.020514 |
| T13–T16, T18 | Dabble: exactly 16 legs from 17; a slate with only 15 gives `SHORT_NO_SLIP`; one leg per player; the game cap binds; BLOCK legs are skipped |
| T17 | `dshift("2026-12-01"; 1)` = `2026-11-30` |
| T19 | Float guard: `*PROT` 0.96/0.91 with model 0.965 flags `WARN_WIDE_QUOTE` and `INFO_MODEL_MID_GAP`. Added after the fix; T01–T06 were re-run with the fixed definitions and all pass |

A float trap was found and fixed during the run. `0.96 - 0.91` evaluates to 0.04999…, so 5¢ quotes were flagged inconsistently. Width and model gap are now rounded to 4 dp before the threshold test (`lib.jq` and Python). After the fix the wide-quote count on the Dec 28 pool is 107, which matches the pool's own `spread >= 0.05` count.
