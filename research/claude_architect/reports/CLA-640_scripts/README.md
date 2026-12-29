# CLA-640 scripts: marginal effect of adding one leg x live / sharp-market / injury state

Report: `../cla-640_live_and_sharp_market_integration_marginal_effect_of_adding.md`. Research only.

- `python3` was refused in this runner, so `cla640_marginal_add_live_gate.py` was **not executed**. Every number came from the inline `jq` programs below (single line, absolute paths; `R` = `/workspace/master-betting/research/claude_architect/reports`, typed out in the real calls).
- No SQLite database opened. No RFQ, no order. No result for any game on or after 2026-12-27 read (all inputs end Dec 25 or earlier; `steam_legs.jsonl` NCAAF rows end Dec 26, which is before the seal).

## Inputs reused

| Input | Rows | What |
|---|---:|---|
| `CLA-176_scripts/tl.jsonl` | 16,465 | Placed ticket-legs Sep 23 - Dec 25 with stake, contracts, ask, outcome, class, `kg` |
| `CLA-114_scripts/ft.jsonl` | 97,445 | Kalshi tracker quotes (NBA props, NHL points), pregame only (0 rows at or after tip) |
| `CLA-114_scripts/placed.jsonl` | 2,600 | Placed NBA legs with `snap_age` (model snapshot age, min), own/teammate status events after placement |
| `CLA-113_scripts/steam_legs.jsonl` | 94,940 | Walk-forward synthetic tail legs, all six sports, open-line prob `p0`, close-line prob `p1`, outcome |

## Files written

| File | Rows | Notes |
|---|---:|---|
| `t640.jsonl` | 8,382 | December priced ticket-legs (221 tickets, 19 days): `A` ask product, `P` paid price, `fobs = P - A`, `c` credit, `need` |
| `j640.jsonl` | 3,225 | `t640` x tracker path: `mp` mid at placement, `agep` tracker quote age (min), `mL` last pregame mid, `m2` mid 2 h before placement, `lead` min to tip (negative = live), `injp/injL`, `pmnp/pmnL` |
| `j640p.jsonl` | 3,225 | plus `placed.jsonl`: `snap`, `own`, `tma`, `tmr`, `res`, `plc` (1,821 matched) |
| `r1_calib_drift.json` | | Report 3.1 |
| `r2_need_by_credit.json` | | Report 2.2 |
| `r3_live_sharp_cells.json` | | Report 3.2 |
| `r4_cost_calibration_wf.json` | | Report 2.3 |
| `r5_live_vs_pre_wf.json` | | Report 4.1 |
| `r6_live_gap.json` | | Report 4.2 |
| `r7_steam_tail_need.json` | | Report 3.3 (by sport) |
| `r8_steam_pooled_wf.json` | | Report 3.3 (pooled; MLB by season) |

## Programs (as run)

P1 `t640` (credit with f = 0.0016; timestamp strings come as `...T..-08:00` or `YYYY-MM-DD HH:MM:SS PT`, both PT):
```
jq -s -c 'map(select(.d >= "2026-12-01" and .ts != null)) | group_by(.tk) | map(select(all(.[]; .a != null and .a > 0) and (.[0].contracts // 0) > 0)) | map((map(.a) | reduce .[] as $x (1; . * $x)) as $A | (.[0].stake / .[0].contracts) as $P | .[] | (.ts[0:10] + "T" + .ts[11:19] + "Z" | fromdateiso8601 + 28800) as $te | ($A / .a) as $Ai | ($Ai / ($Ai + 0.0016)) as $c | {tk, tag, d, te: $te, n, k, sp, cls, a, y, kg, g, stake, A: $A, P: $P, fobs: ($P - $A), post: (1 / $A), c: $c, need: ($c * .a + 1 - $c)}) | .[]' R/CLA-176_scripts/tl.jsonl > R/CLA-640_scripts/t640.jsonl
```
Check: 8,382 legs, 221 tickets, median `fobs` $0.00172 (agrees with the 0.0016 floor), credit deciles 0.166 / 0.642 / 0.939.

P2 `j640` (tracker join):
```
cat R/CLA-640_scripts/t640.jsonl R/CLA-114_scripts/ft.jsonl | jq -c -n 'reduce inputs as $r ({Q: {}, L: []}; if ($r | has("need")) then .L += [$r] else ($r.tk + ":" + $r.sd) as $key | .Q[$key] += [[$r.t, $r.a, $r.b, ($r.inj // ""), ($r.pmn // null), $r.tip]] end) | .Q as $Q | .L[] | . as $l | ($Q[$l.k] // []) as $s0 | select(($s0 | length) > 0) | ($s0 | sort_by(.[0])) as $s | ($s[0][5]) as $tip | ($s | map(select(.[0] <= $l.te))) as $pre | ($s | map(select(.[0] < $tip))) as $pt | ($s | map(select(.[0] <= $l.te - 7200))) as $p2 | $l + {tip: $tip, lead: (($tip - $l.te) / 60 | floor), nq: ($s | length), qp: (if ($pre | length) > 0 then ($pre | last) else null end), qL: (if ($pt | length) > 0 then ($pt | last) else null end), q2: (if ($p2 | length) > 0 then ($p2 | last) else null end)} | . + {mp: (if .qp then ((.qp[1] + .qp[2]) / 2) else null end), ap: (if .qp then .qp[1] else null end), agep: (if .qp then ((.te - .qp[0]) / 60 | floor) else null end), injp: (if .qp then .qp[3] else null end), pmnp: (if .qp then .qp[4] else null end), mL: (if .qL then ((.qL[1] + .qL[2]) / 2) else null end), aL: (if .qL then .qL[1] else null end), tLa: (if .qL then ((.tip - .qL[0]) / 60 | floor) else null end), injL: (if .qL then .qL[3] else null end), pmnL: (if .qL then .qL[4] else null end), m2: (if .q2 then ((.q2[1] + .q2[2]) / 2) else null end), wp: (if .qp then (.qp[1] - .qp[2]) else null end)} | del(.qp, .qL, .q2)' > R/CLA-640_scripts/j640.jsonl
```

P3 `j640p` (placement news join):
```
cat R/CLA-114_scripts/placed.jsonl R/CLA-640_scripts/j640.jsonl | jq -c -n 'reduce inputs as $r ({P: {}, L: []}; if ($r | has("need")) then .L += [$r] else .P[$r.combo + "|" + $r.tk + ":" + $r.sd] = {snap: $r.snap_age, own: $r.own_state, tma: $r.tm_after, tmr: $r.tm_recent, res: $r.res, plc: $r.placed} end) | .P as $P | .L[] | . + ($P[.tk + "|" + .k] // {snap: null})' > R/CLA-640_scripts/j640p.jsonl
```
Check: 1,821 matched, all with placement time equal to the `tl` timestamp (0 rows off by more than 120 s).

Shared helpers used in P4-P10 (pasted inline in each):
```
def zc(f): (group_by(.d) | map(map(f) | add)) as $r | (($r | add) / (($r | map(. * .) | add) | sqrt));
```
`zc` is the day-clustered z of a residual (sum of daily sums over root of sum of squared daily sums). `zg` is the same grouped by game.

P4 `r1` (unique pregame legs, 80-99.5c, earliest placement per ticker:side): cells `drift = mL - mp` (+/-2c), lead bucket, `a - mp` gap; columns hit, ask, mid at placement, last mid, z vs ask and vs last mid, Brier at ask / mp / mL. Program body in the call log; key: `map(select(.lead > 0 and .mp != null and .mL != null and .a >= 0.8 and .a <= 0.995)) | group_by(.k) | map(min_by(.te))`.

P5 `r2` (ticket-legs, ask 50c+): by credit band (<0.40, 0.40-0.60, 0.60-0.80, 0.80-0.90, >=0.90), by class at c >= 0.8 and c < 0.6, solo vs stacked at c >= 0.8; columns `hit - need`, z vs need and vs ask, `ev_lift = mean(y/need) - 1`.

P6 `r3` (ticket-legs 80-99.5c): LIVE vs PRE (`lead <= 0`), tracker quote age, `snap`, own status, teammate events after / 60 min before, injury label at placement, label change after placement, 2 h pre-placement steam `mp - m2`, post-placement drift `mL - mp`, projected-minutes change.

P7 `r4` (walk-forward cost calibration; train Dec 1-14, test Dec 15-25; `ph = a - 0.01`):
```
jq -s -c 'def zc(f): (group_by(.d) | map(map(f) | add)) as $r | (($r | add) / (($r | map(. * .) | add) | sqrt)); def cell: {n: length, days: (map(.d) | unique | length), cost_hat_pct: ((map(1 - .ph / .need) | add) / length * 1000 | round / 10), cost_real_pct: ((map(1 - .y / .need) | add) / length * 1000 | round / 10), ph: ((map(.ph) | add) / length * 1000 | round / 10), hit: ((map(.y) | add) / length * 1000 | round / 10), z_ph: (zc(.y - .ph) * 100 | round / 100)}; map(select(.a >= 0.8 and .a <= 0.995) | . + {ph: (.a - 0.01), era: (if .d <= "2026-12-14" then "train_d01_14" else "test_d15_25" end)}) | group_by(.era) | map({era: .[0].era, all: cell, b: (group_by(1 - .ph / .need | if . < 0.02 then 1 elif . < 0.05 then 2 elif . < 0.10 then 3 elif . < 0.20 then 4 else 5 end) | map({cb: ((1 - .[0].ph / .[0].need) | if . < 0.02 then "<2%" elif . < 0.05 then "2-5%" elif . < 0.10 then "5-10%" elif . < 0.20 then "10-20%" else ">=20%" end)} + cell))})' R/CLA-640_scripts/t640.jsonl
```

P8 `r5` (LIVE vs PRE by era, sport, class, minutes into the game; `mp` for live legs is the last pregame tracker mid).

P9 `r6` (unique live legs split by live ask minus last pregame mid: <=1c, 1-5c, >=5c; game-clustered z).

P10 `r7` / `r8` (synthetic tail legs, `p0` 0.85-0.97; steam bucket `p1 - p0`: <= -4c, -4..-2c, flat, >= +2c; lift at credit c for a leg priced at the stale open, `ask = p0 + 0.01`, `need = c*ask + 1 - c`, `lift = mean(hit/need) - 1`; `l90f` uses the fresh close `p1 + 0.01`):
```
jq -s -c 'def zc(f): (group_by(.d) | map(map(f) | add)) as $r | (($r | add) / (($r | map(. * .) | add) | sqrt)); def nd($c; $a): $c * $a + 1 - $c; def r1: . * 1000 | round / 10; def cell: {n: length, games: (map(.g) | unique | length), days: (map(.d) | unique | length), p0: ((map(.p0) | add) / length | r1), p1: ((map(.p1) | add) / length | r1), hit: ((map(.hit) | add) / length | r1), z_p1: (zc(.hit - .p1) * 100 | round / 100), l90s: (((map(.hit / nd(0.9; .p0 + 0.01)) | add) / length - 1) | r1), z_l90s: (zc(.hit / nd(0.9; .p0 + 0.01) - 1) * 100 | round / 100), l60s: (((map(.hit / nd(0.6; .p0 + 0.01)) | add) / length - 1) | r1), l100s: (((map(.hit / (.p0 + 0.01)) | add) / length - 1) | r1)}; map(select(.p0 >= 0.85 and .p0 <= 0.97) | . + {sb: ((.p1 - .p0) as $x | if $x <= -0.04 then "A2_dn4" elif $x <= -0.02 then "A1_dn2" elif $x < 0.02 then "FL" else "UP2" end)}) | {pooled_ex_ncaab_2026: (map(select(.sp != "ncaab" and .sp != "mlb")) | group_by(.sb) | map({sb: .[0].sb} + cell)), mlb_by_year: (map(select(.sp == "mlb")) | group_by(.d[0:4]) | map(.[0].d[0:4] as $y | group_by(.sb) | map({yr: $y, sb: .[0].sb} + cell)) | flatten)}' R/CLA-113_scripts/steam_legs.jsonl
```

## Python prototype

`cla640_marginal_add_live_gate.py`: `decide(leg, base, now)` returns the shadow row (schema `cla640.marginal_add_live.v1`); `maker_flight()` is the GB-145 re-quote check; `protected_survival_factor()` gives the 1-miss survival factor; `dabble_slot_rank()` ranks 16th-slot candidates. First test once Python is allowed: the `__main__` demo must return `action == "BLOCK"` with tag `STEAM_AGAINST_UNABSORBED` (u = -0.05), and `need(credit(0.004), 0.93)` must equal 0.950 to three decimals.
