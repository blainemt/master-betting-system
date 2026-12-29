# CLA-677 scripts: follow-through on CLA-644 (live/sharp integration of "5. Status at 5:23 PM PT")

Claude Architect worker 2, Dec 28 2026, 07:01–07:20 PT. Supports `../cla-677_live_and_sharp_market_integration_follow_through_on_report_c.md`.

- Inputs (read-only, reused): `../CLA-644_scripts/j644.jsonl` (7,272 placed legs with CLA-182 placement stamps) and `../CLA-650_scripts/j650.jsonl` (10,953 ticket-leg rows, 277 tickets, games Dec 3–26, `lead` = minutes from placement to start).
- No SQLite database, `-wal`/`-shm`, network call, order or RFQ. No result for a Dec 27+ game was opened.
- `python3` needs approval in this runner, so every number came from inline one-line `jq -s -c` programs. Results were transcribed into the report (no result JSON saved). `cla677_phase_live_gate_v2.py` is **unexecuted**; it has a `--selftest` with 6 assertions.
- `multiple_testing_ledger.jsonl`: 9 passes, about 85 looks.

## Shared pieces

Unique-contract in-game filter on j650 (used by P3, P4, P8, P9):
```
[.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(select(.lead<=0))
```
Game-clustered cell (`.gk` on j644, `.game` on j650):
```
def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:..., ask:..., r:($m*1000|round/10), z:($m/$se)} end;
```

## Passes

- **P1** (j644): `select(.sp!="ncaab" and .hz!=null and .a>=0.80 and .a<=0.99)`, live = `hz<0`; cells by band (80/85/90/96), minutes since tip (0–20, 20–60, 60–120, 120+), date.
- **P2** (j650): unique contracts with `p2`; live (`lead<=0`) and pregame by sport, residual against `a` and `p2`.
- **P3** (j650): P-filter above; cells by band, minutes since tip (`lead`), `cls`, date; leave-one-date-out.
- **P4** walk-forward: test dates = unique dates after the first two. For test date d, E = in-game legs on dates < d; `h = Σ_E(a−y)/(n_E+20)`, `H = (Σ_E y + 0.87·20)/(n_E+20)`. Arms: p1 = a−0.05; p2x = min(a−0.05, 0.85) (CLA-644 L1); p3 = a−h; p4 = 0.5a+0.5H; p5 = min(a, H+0.03). ΔBrier = mean[(y−a)² − (y−p)²], game-clustered t.
- **P5** tickets: group j650 by `ticket`; keep tickets with every leg's `lead` known and no NCAAB leg; `won = all(y==1)`, `ex = Π a`; grouped by number of in-game legs.
- **P6** clock cross-check: `cat j644 j650 | jq -n 'reduce inputs …'` keyed `ticker:side`; compare `hz<0` with `lead<=0`.
- **P7** chase (j644 in-game legs with `lm`): buckets of `a − lm` (<0, 0–5c, 5–10c, 10c+).
- **P8** families: prot96 / prot_lt96 / booster_no (TAIL_TOTAL_NO, ALT_SPREAD_NO) / prop_no / unprot_yes / other, live vs pregame.
- **P9** P4 test legs: Brier of ask, a−0.05 and the walk-forward constant H; calibration by band and sport.

## Results to reproduce

- P1: in-game 155 legs, 16 games, 5 dates, hit 0.845 vs ask 0.902 (−5.7, z −2.68); 90–96¢ 81 legs 0.840 vs 0.925 (z −2.98); Dec 23 holds 91 of 155.
- P3: 436 legs, 42 games, 9 dates, 0.858 vs 0.891 (−3.3, z −2.15); 90–96¢ 183 legs 0.874 vs 0.922 (−4.8, z −2.31); 85–90¢ 163 legs −0.1; LODO z −1.37 (drop Dec 23) to −2.48.
- P4: 360 test legs, 27 games: ΔBrier p1 +0.00209 (t 1.18), p2x +0.00161 (0.76), p3 +0.00065 (0.97), p4 +0.00001 (0.01), p5 +0.00059 (1.07).
- P6: 2,747 joint legs, 2,691 agree, 56 pregame in j644 but in-game in j650.
- P9: Brier ask 0.1339, a−0.05 0.1319, constant 0.1352.
