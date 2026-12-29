# CLA-761 scripts: cross-sport transfer of CLA-711

Report: `../cla-761_cross_sport_transfer_follow_through_on_report_cla_711_implem.md`. Claude Architect worker 4, Dec 28, 2026, 09:37 to about 10:05 AM PT.

**What ran.** Every output was produced by the inline, single-line `jq` programs below, with absolute paths. `R` = `/workspace/master-betting/research/claude_architect/reports`. `python3` is refused in this runner, so no Python was written or run.

No SQLite database, network call, order, RFQ or production file was touched. All graded rows are dated Dec 26 or earlier. `t8` reads pool-build prices (not results) for Dec 26–28 games.

## Inputs (read-only)

- `R/CLA-711_scripts/b711.jsonl`: tracker legs with tie-correct breadth
- `R/CLA-711_scripts/pl711.jsonl`: placed ticket-legs
- `R/CLA-711_scripts/replay_out.json` and `replay_batch.json`: v2 gate replay
- `R/CLA-711_scripts/fx_batch.json` and `fx_out.json`: v2 fixtures
- `R/CLA-754_scripts/gl754.jsonl`: DK open/close via ESPN, five sports
- `R/CLA-558_scripts/oc_mlb.jsonl`: MLB open/close, 2021–25
- `R/CLA-704_scripts/poolsnap704.jsonl`: 88 pool builds, Dec 26–28

## Shared helper (pasted into each program)

```
def cl(f): map({gt, r:(.y - (f)), v:((f) * (1 - (f)))}) | length as $n | if $n == 0 then {n:0} else ((map(.r)|add) / $n) as $m | (((group_by(.gt) | map((map(.r - $m)|add) | . * .) | add) | sqrt) / $n) as $se | (((map(.v)|add)|sqrt) / $n) as $bf | {n:$n, g:(map(.gt)|unique|length), pp:($m*1000|round/10), se:(([$se,$bf]|max)*1000|round/10)} end; def br(f): ((map(((f) - .y) | . * .) | add) / length * 100000 | round / 100000);
```

For the book files (t7, t7b) the cluster key is `.ev` (one row per game); for `pl711` it is `.game`.

Tracker screen (S2), used in t1, t1b, t3 and t4:

```
select(0.0501 > (.a0 - .b0) and .b0 > 0.2999 and .m0 > 0.8499 and 0.9901 > .a0 and 0.0501 > (.a1 - .b1) and .b1 > 0.2999)
```

t2 uses the first-quote part only.

Move bins, with `dm = m1 - m0`:

```
if (0 - 0.0399) > .dm then "1_a4" elif (0 - 0.0199) > .dm then "2_a2" elif 0.0199 > .dm then "3_flat" elif 0.0399 > .dm then "4_f2" else "5_f4" end
```

## Programs and golden values

| Output | Program (after the helper) | Golden values |
|---|---|---|
| `t1_steam_mirror_by_sport.json` | `jq -s -c` over b711: S2, then `dm` and move bin, then `group_by(.s)`, then `group_by(.sb)`, then `{m0, m1, hit, vs_m0:cl(.m0), vs_m1:cl(.m1), brier_m0, brier_m1}` | NBA ≤ −4c: vs m0 −5.9 (4.3), vs m1 −0.3 (4.4), n 108 |
| `t1b_steam_pooled.json` | Same as t1, with 3 bins (against2 / flat / toward2) pooled over sports; also the `still85` split | against2: −3.8 (1.6) vs m0, −0.6 (1.6) vs m1, n 542; toward2: +2.2 / −0.4, n 565; still 85c+: 354 |
| `t2_burst_by_sport.json` | First-quote screen; `gr = g1/g0 − 1`; burst bin (< 0.05 none, < 0.20 some, else burst); lead bin (< 120 min, < 360 min, else); per sport, by bin and by lead × bin, `cl(.m0)` | NBA b_2to6h\|burst −8.2 (3.0), n 100, 9 games |
| `t3_asof_tier_by_sport.json` | S2; per sport, `group_by(.q1)` all and against; per market, LO vs rest | NBA points LO −3.7 (1.7), n 364; rest +0.9 (0.9), n 993 |
| `t4_wf_by_sport.json` | `def wf(kf)`: test dates > Dec 9; offset per key from earlier dates, Σ(y − m1)/(n + 50); clip [0.005, 0.995]; Brier vs m1. Arms A steam bin, B burst+lead, C tier, D tier+market | NBA: brier_mid 0.08213, n 4,675, 12 dates; A +0.00012, B +0.00031, C +0.00007, D +0.00010 |
| `r761.jsonl` | `cat pl711.jsonl replay_out.json \| jq -n -c 'reduce inputs …'`: earliest placement per `tk:sd` joined to replay rows; emits `{k, s, cls, act, fails, ne, ph, gq, p_leg, mid, w, y, a, gt, d}` | 4,245 rows |
| `t5_replay_by_sport.json` | `jq -s` over r761: `by_sport_act`, `passthrough` (non-BLOCK, mid 85c+), `fails_by_sport`, `ne_by_sport` | n 4,224 graded, 0 sealed; NBA BLOCK −3.4 (1.3), n 1,236 |
| `t6_total_floor_prot_defect.json` | Join as for r761; TOTAL_FLOOR_YES rows; recompute action with `prot_required` set to PASS | 255 rows, 74 change; NBA 55, NFL 6, NHL 13 |
| `t7_book_steam_reprice_six_sport.json` | gl754: d < 2026-12-27; favourite at open with po > 0.6999; move bins on pc − po; `cl` vs po and vs pc | NFL a4: vs open −9.6 (6.8), vs close +1.8 (6.9), n 47 |
| `t7b_book_steam_mlb_pooled.json` | `cat gl754 oc_mlb \| jq -n [inputs …]`; maps `ph_o`/`ph_c`/`yh` to the gl754 fields | pooled ex-MLB a4: −8.6 (3.6) / +0.1 (3.6), n 160; f4: +8.7 (3.4) / +2.5 (3.0), n 154 |
| `t8_pool_steam_frequency.json` | poolsnap704: pregame (`su > gu`); group by `tk:s`, sorted by `gu`; first vs last build; ≥ 2 builds, ≥ 1 h apart; first tight and 85c+; last tight. Prices only | NBA 248 legs: a2 4.8%, f2 9.3%; NFL 103 legs: a2 2.9% |
| `t9_placed_steam60_by_sport.json` | pl711: `mnow` and `m60` non-null; earliest per `tk:sd`; `s60 = mnow − m60`; 3 bins; `cl` vs m60, mnow, ask (cluster `.game`) | NBA against2 n 23 |
| `t10_nonblocked_by_sport_class.json` | r761: non-BLOCK rows by sport × class, `cl(.a)` and `cl(.mid)` | NBA TAIL_TOTAL_NO +6.2 (3.9), n 78 |
| `replay_out_v2_1.json` | `jq -c '<body of cla761_gate_v2_1.jq>' R/CLA-711_scripts/replay_batch.json` | BLOCK 1,839 / PASS 1,905 / REQUOTE 501; vs v2, 74 action changes and 255 entity changes, all TOTAL_FLOOR_YES |
| `fx761_batch.json` | `jq '.legs += [L13…L17]' fx_batch.json` | 17 legs |
| `fx761_out.json` | Gate body run on fx761_batch | L1–L12 identical to `fx_out.json`; L13/L14 share entity `26DEC21DENLAC-KXNBATOTAL`; L16/L17 BLOCK `prot_required`; dabble16 INSUFFICIENT (5) |

## Gate v2.1

`cla761_gate_v2_1.jq` is the CLA-711 v2 body with these changes:
- `$pp` = ticker parts > 3, or class in {PROT_FLOOR_YES, STD_PROP_YES, PROP_CEILING_NO}. It was `test("PROP|FLOOR|PLAYER")`.
- Added `def caps` and the output fields `is_player_prop`, `sport_caps` and `consumers.prebet_audit.steam_evaluable_by_source`.
- New schema strings: `cla761.cov_live.v2_1` and `cla761.batch.v2_1`.

Run it by pasting the file's single line inline. `jq -f` is refused in this runner.

## Runner notes

- A jq regex with a trailing `$` anchor was avoided (the harness refuses it). The class test uses `^(…)` only.
- `grep -o -E` with a quantifier was refused as multiple operations. Read the `.jq` file with the Read tool instead.
