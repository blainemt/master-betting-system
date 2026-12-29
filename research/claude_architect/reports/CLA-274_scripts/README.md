# CLA-274 scripts and extracts

Support for `../cla-274_implementation_prototype_current_gaps_from_masterfindings_md.md`.

Written 2026-12-27. Every number in the report came from inline single-line `jq`. The runner refused `python3` (every form) and `jq -f`, so:

- the four `stage_*.jq` files hold the programs **as executed**, one line each; in this runner they are run by pasting the body inside single quotes;
- `gap_ledger.py` and `test_gap_ledger.py` are a port written against the jq outputs and have **not been executed**. Run `python3 -I test_gap_ledger.py` first.

No SQLite database, network endpoint, order or RFQ was touched. Paths below are relative to the repo root; `R` = `research/claude_architect/reports`.

## Running the stages

```
jq -c    '<stage_a_leg_anchor.jq>'   legs_in.jsonl        > shadow_gap_legs_<slate>.jsonl
jq -c    '<stage_b_ticket_audit.jq>' tickets_in.jsonl     > shadow_gap_tickets_<slate>.jsonl
jq -s -c '<stage_c_dabble16.jq>'     one_slate_legs.jsonl > shadow_dabble16_<slate>.json
jq -s -c '<stage_d_scorecard.jq>'    graded_legs.jsonl    > scorecard_<slate>.json
```

Stage A input: tracker-pool rows (`sport, market, thr, player, g, tip, tk, side, cal_p, ask, bid, logged_at`), optional `twin_mid, l20_n, l20_max, expo_usd, expo_cap_usd, venue, novig_p, replay, unit, leg, slate, y, carry`.
Stage B input: `{ticket_id, venue, slate, stake_usd, posted_multiple, protected_picks, legs: [Stage A rows]}`.
Stage C input: all Stage A rows of one slate with `venue = "dabble"` (slurped).
Stage D input: Stage A rows carrying `y` (slurped).

## Input mappings used for the saved outputs

| Output | Command prefix feeding Stage A |
|---|---|
| `shadow_gap_legs_2026-12-27.jsonl` | Stage A directly on `R/CLA-265_scripts/pool_2026-12-27_0800.jsonl` |
| `shadow_gap_legs_2026-12-26_graded.jsonl` | `jq -c 'select(.a != null and .b != null and .y != null and .c != null and (.lt < .tip)) \| {sport: .sp, market: .mk, tk: .t, side: .sd, cal_p: .c, model_p: .mp, ask: .a, bid: .b, logged_at: .lt, tip, g, y}' R/CLA-173_scripts/dec26.jsonl` |
| `replay_legs_dec.jsonl` | `jq -c 'select(.y != null and .ld >= "2026-12-01") \| {sport: .sp, tk: .m, side: .s, ask: .a, bid: null, replay: true, g: .g, tip: null, logged_at: .ts, slate: .ld, y: .y, carry: {tk: .tk, tag: .tag, stake: .stake, contracts: .contracts, k: .k}}' R/CLA-175_scripts/tl.jsonl` |
| `dabble_gap_legs_graded.jsonl` | `jq -c 'select(.y != null) \| {venue: "dabble", sport: .lg, tk: null, side: .side, novig_p: .q, cal_p: .pm, unit: (.k\|split("\|")\|.[1]), g: .ev, slate: .date, leg: .k, market: .stat, player: (.k\|split("\|")\|.[1]), thr: (.k\|split("\|")\|.[3]\|tonumber), y: .y}' R/CLA-111_scripts/wf_legs.jsonl` |

(The `\|` above is a plain pipe; it is escaped only for the table.)

`replay_tickets_dec.jsonl`: `jq -s -c '<Stage B defs> group_by(.carry.tk) | .[] | {ticket_id: .[0].carry.tk, venue: "kalshi", slate: .[0].slate, stake_usd: .[0].carry.stake, posted_multiple: (if .[0].carry.contracts != null and .[0].carry.stake > 0 then (.[0].carry.contracts / .[0].carry.stake) else null end), protected_picks: null, legs: .} | ticket_audit' replay_legs_dec.jsonl`. Usable tickets for calibration: `n_priced == n_legs`, `posted_multiple != null`, no `OUT_OF_SCOPE_SPORT` (250 of 299).

`dabble16_replay.jsonl`: `jq -s -c '<Stage C defs> group_by(.slate) | map(dabble16) | .[]' dabble_gap_legs_graded.jsonl`.

## Analysis programs

Each must be pasted on one line. `r($k)` rounds to 1/k. P0, P1, P2, P5 and P7 are printed as run. P3 and P4 are printed with some output fields and groups trimmed for length (the first runs also printed Brier scores, mean misses, a Dec 3–16 group and a shrunk offset); the trimmed text was re-run as printed and reproduces the check values below. P5b and P6 are descriptions, not programs.

### P0. Unified tracked panel

```
cat R/CLA-103_scripts/panel_trk.jsonl R/CLA-173_scripts/dec26.jsonl | jq -c 'if has("t") then (select(.a != null and .b != null and .y != null and .c != null and (.lt < .tip)) | {src: "d26", t, sp, d, g, sd, fam: .mk, a, b, m: ((.a + .b) / 2), c, y}) else {src: "trk", t: null, sp, d, g, sd, fam, a, b: ((2 * .m - .a) * 1000 | round / 1000), m, c, y} end' > panel_trk26.jsonl
```

Check: 26,977 rows; `trk|nba` 11,914, `trk|ncaab` 11,919, `trk|nhl` 1,879, `d26|nba` 972 (951 at 5c or tighter), `d26|nhl` 293 (287).

### P1. Probability sources, walk-forward (report 5.1) — `jq -s -c '<P1>' panel_trk26.jsonl`

```
def r($k): (. * $k | round) / $k; def cl: if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end; def dcl($f): length as $n | ((map(.[$f])|add)/$n) as $mu | (group_by(.d) | map({n: length, s: (map(.[$f])|add)})) as $g | ($g|length) as $D | {mu: $mu, se: (if $D > 1 then ((($g | map((.s - .n * $mu) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n else null end)}; def src($f): length as $n | ((map(.y)|add)/$n) as $h | (map(. + {db: (((.[$f] - .y) | . * .) - ((.pm - .y) | . * .))})) as $x | ($x|dcl("db")) as $db | {gap: ((((map(.[$f])|add)/$n) - $h)*100|r(100)), br: ((map((.[$f] - .y) | . * .)|add)/$n|r(100000)), dB: ($db.mu|r(100000)), dBse: (($db.se // 0)|r(100000)), J16: ((16 * (((map(.[$f]|log)|add)/$n) - ($h|log)))|exp|r(100))}; def tab: {n: length, D: (map(.d)|unique|length), hit: ((map(.y)|add)/length*100|r(100)), ask: src("pa"), mid: src("pm"), model: src("pc"), min_mid: src("pmm"), min_ask: src("pma"), wf_mid: src("pwf")}; map(select((.a - .b) <= 0.0501)) | group_by(.d) | sort_by(.[0].d) | (reduce .[] as $G ({cells: {}, out: []}; . as $st | .out += ($G | map(. as $x | ((.sp + "|" + .sd + "|" + (if .a >= 0.9 then "h" else "l" end))) as $k | ($st.cells[$k] // {s: 0, n: 0}) as $c | $x + {pa: .a, pm: .m, pc: (.c|cl), pmm: ([.c, .m]|min|cl), pma: ([.c, .a]|min|cl), pwf: ((.m + $c.s / ($c.n + 200))|cl)})) | .cells = (reduce $G[] as $x (.cells; ($x.sp + "|" + $x.sd + "|" + (if $x.a >= 0.9 then "h" else "l" end)) as $k | .[$k] = ((.[$k] // {s: 0, n: 0}) | .s += ($x.y - $x.m) | .n += 1)))) | .out) | map(select(.d >= "2026-12-11") | . + {fold: (if .d <= "2026-12-16" then "F1" elif .d <= "2026-12-23" then "F2" else "F3" end)}) | [ (map(select(.a >= 0.9)) | (group_by(.sp)[] | {k: ("A90|" + .[0].sp)} + tab), (group_by(.fold)[] | {k: ("A90|" + .[0].fold)} + tab), ({k: "A90|all"} + tab)), (map(select(.c >= 0.9)) | (group_by(.sp)[] | {k: ("C90|" + .[0].sp)} + tab), (group_by(.fold)[] | {k: ("C90|" + .[0].fold)} + tab), ({k: "C90|all"} + tab)), ({k: "ALL|all"} + tab) ] | .[]
```

Checks: `A90|all` n 6007, hit 93.49; ask gap 0.68, Brier 0.06013; mid −0.33, 0.06007; min_mid −2.28, 0.06231, dB 0.00225 (se 0.00047). `C90|ncaab` n 2684, model gap 3.46, J16 1.8. `ALL|all` n 16268.

### P2. Gate two-by-two (report 5.2) — `jq -s -c '<P2>' panel_trk26.jsonl`

```
def r($k): (. * $k | round) / $k; def st: length as $n | ((map(.y)|add)/$n) as $h | ((map(.m)|add)/$n) as $a | ($h - $a) as $gap | (group_by(.d) | map({n: length, s: (map(.y - .m)|add)})) as $g | ($g|length) as $D | {n: $n, D: $D, mid: ($a*100|r(100)), model: ((map(.c)|add)/$n*100|r(100)), hit: ($h*100|r(100)), hit_minus_mid: ($gap*100|r(100)), se: (if $D > 1 then (((($g | map((.s - .n * $gap) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n * 100 | r(100)) else null end)}; map(select((.a - .b) <= 0.0501)) | map(. + {per: (if .d <= "2026-12-16" then "A" else "B" end), cell: ((if .m >= 0.9 then "M1" else "M0" end) + (if .c >= 0.9 then "C1" else "C0" end))}) | map(select(.m >= 0.9 or .c >= 0.9)) | [ (group_by([.sp, .per, .cell])[] | {k: (.[0].sp + "|" + .[0].per + "|" + .[0].cell)} + st), (group_by([.per, .cell])[] | {k: ("all|" + .[0].per + "|" + .[0].cell)} + st) ] | .[]
```

Checks: `all|A|M1C0` n 984, mid 92.85, model 83.32, hit 92.99; `all|B|M0C1` n 467, mid 84.4, model 92.57, hit 85.22.

### P3. Synthetic one-leg-per-game tickets (report 5.3) — `jq -s -c '<P3>' panel_trk26.jsonl`

```
def r($k): if . == null then null else (. * $k | round) / $k end; def tix($f; $n): (group_by(.d) | map((map(select(.[$f] >= 0.9)) | group_by(.g) | map(sort_by([(0 - .[$f]), (0 - .a), (0 - .c)]) | .[0]) | sort_by([(0 - .[$f]), (0 - .a), .g])) as $b | [range(0; (($b|length) / $n | floor))] | map($b[(. * $n):((. + 1) * $n)]) | map({d: .[0].d, win: (if all(.[]; .y == 1) then 1 else 0 end), miss: (map(1 - .y)|add), pm: (map(.m|log)|add|exp), pa: (map(.a|log)|add|exp), pc: (map(.c|log)|add|exp), pmin: (map(([.c, .m]|min)|log)|add|exp)})) | add); def agg: {tickets: length, slates: (map(.d)|unique|length), wins: (map(.win)|add), exp_mid: (map(.pm)|add|r(100)), exp_ask: (map(.pa)|add|r(100)), exp_model: (map(.pc)|add|r(100)), exp_min: (map(.pmin)|add|r(100))}; map(select((.a - .b) <= 0.0501)) | . as $all | [("m", "c") as $f | (5, 8, 16) as $n | ($all | tix($f; $n)) as $T | ({k: ("pick_by_" + $f + "|N" + ($n|tostring) + "|all")} + ($T|agg)), ({k: ("pick_by_" + $f + "|N" + ($n|tostring) + "|B_dec17_26")} + ($T|map(select(.d > "2026-12-16"))|agg))] | .[]
```

Checks: `pick_by_c|N16|all` 45 tickets, 20 wins, exp_mid 21.25, exp_model 32.41. `pick_by_m|N16|all` 33 wins, exp_mid 29.4.

### P4. Placed unique legs by class and band (report 5.4) — `jq -s -c '<P4>' R/CLA-175_scripts/tl.jsonl`

```
def r($k): (. * $k | round) / $k; def band: if . < 0.85 then "a_lt85" elif . < 0.90 then "b_85_89" elif . < 0.96 then "c_90_95" else "d_96up" end; def st: length as $n | ((map(.y)|add)/$n) as $h | ((map(.a)|add)/$n) as $a | ($h - $a) as $gap | (group_by(.d) | map({n: length, s: (map(.y - .a)|add)})) as $g | ($g|length) as $D | {n: $n, D: $D, ask: ($a*100|r(100)), hit: ($h*100|r(100)), gap: ($gap*100|r(100)), se: (if $D > 1 then (((($g | map((.s - .n * $gap) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n * 100 | r(100)) else null end)}; map(select(.a != null and .y != null and (.sp|tostring|test("^(nba|nfl|nhl|cbb|cfb|mlb)")))) | group_by(.m + ":" + .s) | map(.[0]) | map(. + {b: (.a|band)}) | group_by([.cls, .b])[] | {k: (.[0].cls + "|" + .[0].b)} + st
```

Checks: `PROT_YES|c_90_95` n 289, ask 92.29, hit 85.47, gap −6.82, se 0.83; `PROT_YES|d_96up` n 93, hit 100. Protected legs by window use the same rows with `.cls == "PROT_YES"` grouped by band and `d < "2026-12-21"`, `< "2026-12-25"`, `< "2026-12-26"`, else.

### P5. Walk-forward ticket survival (report 5.5) — `jq -s -c '<P5>' R/CLA-175_scripts/tl.jsonl > wf_tickets.jsonl`

```
def cl: if . > 0.995 then 0.995 elif . < 0.02 then 0.02 else . end; def band: if . < 0.85 then "a" elif . < 0.90 then "b" elif . < 0.96 then "c" else "d" end; def pb($ps): reduce $ps[] as $p ([1]; . as $f | [range(0; ($f|length) + 1)] | map(. as $j | ((($f[$j] // 0) * $p) + (if $j > 0 then ($f[$j - 1] * (1 - $p)) else 0 end)))); def sc($ps; $M): pb($ps) as $f | {e: ($ps|map(1 - .)|add), v: ($ps|map(. * (1 - .))|add), p0: $f[0], p1: ($f[0] + ($f[1] // 0)), p2: ($f[0] + ($f[1] // 0) + ($f[2] // 0)), ll: (($f[$M]|if . < 1e-12 then 1e-12 else . end)|log)}; (map(select(.y != null)) | group_by(.tk) | map(select(all(.[]; .a != null) and all(.[]; (.sp|tostring|test("^(nba|nfl|nhl|cbb|cfb|mlb)")))))) as $T | ($T | add | group_by(.m + ":" + .s) | map(.[0]) | map({d, cls, b: (.a|band), e: (.y - .a)})) as $U | ($T | map(.[0].ld) | unique) as $LD | (reduce $LD[] as $ld ({}; .[$ld] = ($U | map(select(.d < $ld)) | {g: {s: ((map(.e)|add) // 0), n: length}, c: (group_by(.cls + "|" + .b) | map({key: (.[0].cls + "|" + .[0].b), value: {s: (map(.e)|add), n: length}}) | from_entries)}))) as $OFF | $T[] | . as $L | .[0] as $h | $OFF[$h.ld] as $o | ($o.g.s / ($o.g.n + 100)) as $og | (map(1 - .y)|add) as $M | {tk: $h.tk, tag: $h.tag, ld: $h.ld, n: length, ng: $h.ng, stake: $h.stake, contracts: $h.contracts, price: $h.price, M: $M, pa: (map(.a|log)|add|exp), ntr: $o.g.n, og: $og, v0: sc(map(.a|cl); $M), v1: sc(map((.a + $og)|cl); $M), v2: sc(map(. as $x | ($o.c[$x.cls + "|" + ($x.a|band)] // {s: 0, n: 0}) as $c | (($x.a + $c.s / ($c.n + 100))|cl)); $M), nprot: (map(select(.cls == "PROT_YES"))|length), nyp: (map(select(.cls == "YES_PROP"))|length), maxk: (map(.k)|max)}
```

Aggregate (`jq -s -c '<P5b>' wf_tickets.jsonl`): keep tickets with `contracts != null and stake > 0`; `mult = contracts / stake`; windows `0` (to Nov 30), `A` (Dec 1–16), `B` (after); per variant mean `e`, sums of `p0`, `p1`, `p2`, mean `ll`, dispersion `sum((M − e)^2) / sum(v)`, `ev_usd = sum(stake × (mult × p0 − 1))`; posted buckets under 25, 25–100, 100–300, 300–1,000, above.

Checks: 413 tickets (253 in December, 3 without contracts). Window B: 128 tickets, $282.20, misses 6.11; V0 e 5.11, wins 2.72, ll −2.225, dispersion 1.39; V2 e 5.45, ll −2.154, dispersion 1.12. Bucket `d_300_1k`: 76 tickets, return per $1 at asks 0.484.

### P6. Dabble checks (report 5.7) — `jq -s -c '<P6>' R/CLA-111_scripts/wf_legs.jsonl`

Top 16 per slate by a key, one leg per player (`.k|split("|")|.[1]`), ties by `.k`; pool = legs with both `q` and `pm`. Checks: pool 409, 14 slates; by `q` 68.3% (claim 66.62); by `pm` 66.96% (claim 69.43); `q >= 0.8` n 99, hit 91.92; `pm >= 0.8` n 85, hit 80.

### P7. Quote-curve table (report 5.6)

```
jq -n -c 'def curve($u): if $u < 2.9957 then ($u - 0.002) elif $u < 5.7038 then (0.938 * $u - 0.0029) elif $u < 8.0064 then (2.026 + 0.571 * $u) else (5.113 + 0.180 * $u) end; (10, 20, 50, 100, 300, 1000, 3000, 10000) as $F | ($F|log) as $u | ((0 - curve($u))|exp) as $pp | (1 / ($pp * (1 + 0.07 * (1 - $pp)))) as $m | {fair_at_asks: $F, allin_multiple: ($m * 10 | round / 10), keep: ($m / $F * 1000 | round / 1000), ret_1pp_under_93c: ($m / $F * ((0 - ($u / 0.0726) * 0.0108)|exp) * 1000 | round / 1000)}'
```

Checks: 100x gives 70.1x, keep 0.701, 0.353; 1,000x gives 366.1x, keep 0.366.

## Tests

`tests/` holds input fixtures and the jq outputs for them: `legs_in.jsonl` / `legs_golden.jsonl` (26 legs), `tickets_in.jsonl` / `tickets_golden.jsonl` (6 tickets: PASS, BLOCK, BLOCK, WARN, WARN, BLOCK), `dabble_pool_ok_in.jsonl` (24 legs) with `dabble_pool_ok_legs.jsonl` and `dabble16_ok_golden.json`, `dabble_pool_short_in.jsonl` (12 legs) with `dabble_pool_short_legs.jsonl` and `dabble16_short_golden.json` (`NO_SLIP`), `scorecard_small_in.jsonl` (22 rows) with `scorecard_small_golden.json`. `all_stage_a.jsonl` is a 62-row intermediate and can be deleted. Fixture multiples are synthetic.

`python3 -I -m unittest test_gap_ledger -v` (from this folder) runs 8 golden tests and 15 worked examples. It has never been run. Check first if it fails: `jq_round` (half away from zero), `alt` (keeps 0), the empty-ticker split, the `null < 0.96` branch in the scorecard, and `group_by` key order.

## Check values for the saved outputs

| File | Check |
|---|---|
| `shadow_gap_legs_2026-12-27.jsonl` | 787 rows, 39 keys; `SECURE90` 170 (NBA 153, NHL 17), sum of `p_anchor` 157.0, variance 11.954; `SWAP_TO_PROT` 262; `MODEL_ABOVE_MARKET` 16; `MODEL_EDGE_UNPROVEN` 37 |
| `shadow_gap_legs_2026-12-26_graded.jsonl` | 1,265 rows; `SECURE90` 330 (hit 0.9455, anchor 0.931); wide 27 (hit 0.7778, anchor 0.7788, ask 0.8296) |
| `scorecard_2026-12-26.json` | `G1_ask90` n 418, hit 0.9402, claim 0.9336, se 0.0124; Brier anchor 0.12842, ask 0.12818, model 0.12816 |
| `replay_tickets_dec.jsonl` | 299 rows, 250 usable; Dec 1–16: 122 tickets, exp_miss 5.01, misses 5.24, `ev_usd` −95.64; Dec 17–25: 97, 6.38, 6.15; Dec 26: 31, 6.09, 5.97 |
| `dabble16_replay.jsonl` | 39 slates, 30 `NO_SLIP`, 9 `OK`; mean exp_hits 11.59, hits 11.89; sum `p_all16` 0.349 |

## Traps met in this run

- One Bash command holding Stage A plus Stage B (about 11,000 characters of jq plus a summary pass) was refused as over-length. Stage A alone (about 5,500 characters) runs; materialise its output and run the next stage on the file.
- Stage A drops unknown input keys. Carry ticket ids and stakes through the `carry` object.
- TL has asks and no bids. Without `replay: true` every placed leg is `UNPRICED`.
- In the replay `protected_picks` is passed as null, so every ticket shows `PROTECTED_PICKS_NOT_ON`; do not read that count as a finding.
- The 170 `SECURE90` legs for Dec 27 include 55 unprotected YES props. The tier is a statement about probability; `kalshi_action` says what the builder must do.
- A bucket with no multiple makes `add` return null and the division fail; filter `contracts != null` before aggregating.
- TRK-derived rows carry no ticker (`t` null); only the Dec 26 rows do.
