# CLA-215 scripts and reproduction

Every number in the CLA-215 report came from single-line `jq` programs pasted inline on 2026-12-27 (03:02–03:20 PT). `python3` is refused in this runner. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-215_scripts` and must be typed in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `trk_yes_quotes.jsonl` | 9,049 | Every standard NBA YES quote (points, rebounds, assists, threes) for games of Dec 21–26 from `research/forward_tracker/log.jsonl`. `tk` ticker, `t` logged time and `tip` (PT, first 19 characters), `a` ask, `b` bid, `cp` tracker `cal_p`, `mp` model p, `inj`, `pm` projected minutes. `q: 1` marks the row type |
| `prot_rows_raw.jsonl` | 7,530 | From `data/real_kalshi_combos.jsonl`. `k: "p"` (2,253): one row per `*PROT` YES leg per placement row, with `tkt`, `ts` (placement time, PT), `tag`, `m` ticker, `a` ask, `b` own bid (224 rows, Dec 25–27), `mp`, `pc`. `k: "g"` (5,277): grade rows, `m`, `y`, `ga` graded time |
| `prot_asof.jsonl` | 817 | One row per unique `*PROT` YES leg: first placement `ts`, `a`, `b`, `mp`, `pc`, `tag`, `nt` tickets, `y` (latest grade; null on 40), `tip`, `nq` pre-game twin quotes, `qa` twin quote in force at placement (with `age` in minutes), `ql` last and `qf` first pre-game twin quote |
| `wf_prot_anchor.jsonl` | 262 | Walk-forward anchor predictions for legs placed before tip with a tight twin quote at placement: `p_ask`, `p_a3` (ask − 0.03), `p_tm` (twin mid), `p_hc` (class haircut on the ask), `p_tms` (twin mid + fitted shift), `da`, `dt` shifts, `ntr_a`, `ntr_t` training counts |
| `shadow_dec27_ticket.jsonl` | 45 | Shadow rows (schema version 2, report section 11) for ticket `D26LATE_BIG_PROT_5`, placed Dec 26 21:09 PT on the Dec 27 slate. Ungraded. The 29 `A_PROT_YES` rows are a registered forward test |

## P1. Twin quotes

```
grep -h -E "KXNBA(PTS|REB|AST|3PT|2D|3D|STL|BLK)-26DEC2[0-6]|KXNFL[A-Z0-9]*-26DEC2[0-7]" research/forward_tracker/log.jsonl | jq -c 'select(.side == "yes" and .ask != null and .bid != null) | {q: 1, tk: .ticker, t: (.logged_at[0:19]), tip: (.tip[0:19]), a: .ask, b: .bid, cp: .cal_p, mp: .model_p, inj: .injury, pm: .proj_min}' > S/trk_yes_quotes.jsonl
```

The tracker holds only the four NBA stats for these dates: no Dec 20, no NFL, no Dec 27.

## P2. Protected legs at placement and their grades

```
grep "PROT-" data/real_kalshi_combos.jsonl | jq -c 'if .row_type == "leg_grades" then (.graded_at as $ga | .legs[] | select((.series // "" | test("PROT")) and .side == "yes" and (.outcome == "hit" or .outcome == "miss")) | {k: "g", m: .market_ticker, y: (if .outcome == "hit" then 1 else 0 end), ga: $ga}) elif (.row_type == null and .ts_pt != null and (.legs|type) == "array") then (. as $r | .legs[] | select(((.series // (.ticker // .market_ticker | split("-")[0])) | test("PROT")) and .side == "yes") | {k: "p", tkt: $r.ticker, ts: ($r.ts_pt[0:19] | sub(" "; "T")), tag: $r.tag, placed: $r.placed, m: (.market_ticker // .ticker), a: .side_ask, b: (.side_bid // null), mp: (.model_p // null), pc: (.p_cal // .cal_p // null), src: (.model_source // null)}) else empty end' > S/prot_rows_raw.jsonl
```

## P3. Join to the twin quote in force at placement

```
cat S/prot_rows_raw.jsonl S/trk_yes_quotes.jsonl | jq -s -c 'def ep: (. + "Z" | fromdateiso8601); (map(select(.q == 1)) | group_by(.tk) | reduce .[] as $g ({}; .[$g[0].tk] = ($g | sort_by(.t)))) as $Q | (map(select(.k == "g")) | group_by(.m) | reduce .[] as $g ({}; .[$g[0].m] = ($g | max_by(.ga) | .y))) as $Y | (map(select(.k == "p")) | group_by(.m) | map(sort_by(.ts) | {m: .[0].m, ts: .[0].ts, a: .[0].a, b: .[0].b, mp: .[0].mp, pc: .[0].pc, tag: .[0].tag, nt: length, amax: (map(.a)|max), amin: (map(.a)|min)})) | .[] | . as $p | ($p.m | sub("PROT-"; "-")) as $tw | ($Q[$tw] // []) as $q | ($q | map(select(.t < .tip))) as $pre | ($pre | map(select(.t <= $p.ts))) as $asof | {m: $p.m, d: ("2026-12-" + ($p.m | split("-")[1][5:7])), ser: ($p.m|split("-")[0]), ts: $p.ts, a: $p.a, b: $p.b, mp: $p.mp, pc: $p.pc, tag: $p.tag, nt: $p.nt, amax: $p.amax, amin: $p.amin, y: ($Y[$p.m] // null), tip: ($q[0].tip // null), nq: ($pre|length), qa: (if ($asof|length) > 0 then ($asof[-1] | {t, a, b, cp, mp, inj, pm, age: ((($p.ts|ep) - (.t|ep))/60|round)}) else null end), ql: (if ($pre|length) > 0 then ($pre[-1] | {t, a, b}) else null end), qf: (if ($pre|length) > 0 then ($pre[0] | {t, a, b}) else null end)}' > S/prot_asof.jsonl
```

All times are PT strings of equal layout, so string comparison orders them.

## P4. Rule tests (report section 4)

Base filter for the placement-time test: `.y != null and .a != null and .a >= 0.90 and .a < 1 and .qa != null and (.qa.a - .qa.b) <= 0.0501 and .ts < .tip`; twin mid `tm = (.qa.a + .qa.b)/2`; split on `tm >= 0.90`.

Timing groups (section 4.1), on legs with a tight last quote `ql`: `if .ts >= .tip then "after_tip" elif .qa == null then "before_first_quote" else "pre_tip_asof" end`.

All protected legs by timing (section 4.4): build a game-key to tip map from `trk_yes_quotes.jsonl` (`.tk|split("-")[1]`) so legs without a twin still get a start time.

Game-clustered gap (`cgap`) and paired Brier difference (`cdiff`), cluster = `.m|split("-")[1]`:

```
def cgap(f): (map(.y - f)|add/length) as $r | (group_by(.m|split("-")[1]) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {gap: $r, se: (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/length), n: length, games: $D};
def cdiff(f; g): (group_by(.m|split("-")[1]) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, se: ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N), games: $D, n: $N};
```

## P5. Walk-forward anchors (report section 7; writes `wf_prot_anchor.jsonl`)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def nshift($rows; f): if ($rows|length) < 30 then 0 else (($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map(((f|clip|lg) + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001)))) end; map(select(.y != null and .a != null and .a < 1)) as $G | ($G | map(select(.qa != null and (.qa.a - .qa.b) <= 0.0501 and .ts < .tip) | . + {tm: ((.qa.a + .qa.b)/2)})) as $J | ($J | map(.d) | unique) as $dates | $dates[] as $d | nshift($G | map(select(.d < $d)); .a) as $da | nshift($J | map(select(.d < $d)); .tm) as $dt | $J[] | select(.d == $d) | {m, d, a, y, tm, ntr_a: ($G | map(select(.d < $d)) | length), ntr_t: ($J | map(select(.d < $d)) | length), da: $da, dt: $dt, p_ask: .a, p_a3: (.a - 0.03), p_tm: .tm, p_hc: ((.a|clip|lg) + $da | sg), p_tms: ((.tm|clip|lg) + $dt | sg)}' S/prot_asof.jsonl > S/wf_prot_anchor.jsonl
```

The haircut on the ask trains on every earlier-date graded protected leg (twin or not); the twin-mid shift trains on earlier-date joined legs. Fewer than 30 training legs gives a zero shift.

## P6. Selection test (report section 6)

`grep -h -E "KXNBA(PTS|REB|AST|3PT)-26DEC2[1-5]" research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl | cat S/prot_asof.jsonl - | jq -s`. Rows with `ser` are protected legs (build the set of twin tickers); rows with `sd` are tracked legs. Keep `sd == "yes"`, `hit != null`, `(la − lm) ≤ 0.0251`; flag `pl` when the ticker is in the twin set; compare `hit − lm` by band with a game-clustered paired SE.

Model-edge terciles: sort the 262 placement-time legs by `pc − tm` (167 with `pc`) or `qa.cp − tm`, cut in thirds.

## P7. Class prior on the unselected Dec 26 slice (report section 8)

`cat research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl research/claude_architect/reports/CLA-205_scripts/dec26_resid_legs.jsonl | jq -s`. Training rows have `src == "trk"` (class from `fam` and `sd`); test rows have no `src` (class from `mk` and `sd`), filtered to `a >= 0.90`, `a < 1`, `w <= 0.0501`. Shift per class = `logit(shrunk hit) − logit(shrunk mean mid)` with 200 pseudo-legs at the pooled values, applied to the test leg's mid.

## P8. Shadow rows for the Dec 27 ticket (report sections 9.3, 11)

`grep "26DEC27" data/real_kalshi_combos.jsonl | jq -c` on the placement row: class as in `CLA-171_scripts/README.md` P1; `w = ask − bid`; anchor = own mid if `w ≤ 0.0501`, else `ask − 0.03` for class A, else `ask − 0.01`; `wide_book = w > 0.08`; `floor90_anchor = anchor ≥ 0.90 and not wide_book`. This is the executed form of the report's pseudocode.

## Golden values

| Check | Value |
|---|---|
| CLA-171 re-run, placed 90¢+ | n 2,998; hit 0.9233; `A_PROT_YES` 264 at 0.8750; walk-forward Brier ask 0.07101, class 0.07096 |
| `prot_asof.jsonl` | 817 legs; 777 graded; own bid on 97 (Dec 25: 52; Dec 26: 16; Dec 27: 29) |
| Last pre-game twin mid, ask 90¢+ | 268 legs: 144 / 156 against 91 / 112 |
| By timing (hi; lo) | pre-tip with quote 80 / 87; 45 / 53. Before first quote 47 / 52; 37 / 43. After tip 17 / 17; 9 / 16 |
| Twin mid at placement, pre-tip, ask 90¢+ | n 144; 83 / 91 against 46 / 53; hit − twin mid −1.3 (SE 2.7) and −1.5 (3.9); quote age median 64 min |
| Sibling build (`CLA-211_scripts/prot_twin_asof.jsonl`) | 76 / 83 against 52 / 61 pre-tip; 19 / 19 against 16 / 24 after tip |
| All NBA protected 90¢+ by timing | pre-tip 265 / 295 (ask 93.4¢); after tip 39 / 47 (94.1¢); NFL 20 / 24 |
| Own book against twin (45 legs, Dec 25) | width 4.5¢ against 1.3¢; mid − twin mid 0.0¢; ask − twin mid 2.3¢ |
| Anchors, ask 90¢+ (n 144) | Brier ask 0.09327; ask − 3¢ 0.09197; twin mid 0.09184; haircut 0.09190; twin mid + shift 0.09500 |
| Selection, all bands | placed 309 / 375, gap −3.1; unplaced 655 / 812, gap +0.4; difference −3.5 (SE 3.0, 32 games) |
| Class prior, Dec 26 unselected | n 243; Brier ask 0.04684; mid 0.04650; mid + class 0.04656 |
| Dec 26 standard YES legs | 39; protected twin placed the same day for 17 |
| Dec 27 ticket | 45 legs; 29 protected, 28 on books wider than 8¢; product of asks 0.006586; product of anchors 0.002075 |
| Protected blocks, 80 tickets | expected all-hit 16.02 (asks), 11.50 (ask − 3¢); realized 6 |

## Traps

- **Legs placed after tip.** 60 protected legs were first placed 6–57 minutes after their game started. A pre-game twin quote is not a price for them; filter `.ts < .tip` before any twin test. They carried most of CLA-171's 12-point split.
- **Last quote against quote at placement.** 10 of 144 legs change side of the 90¢ line between the two.
- **Dec 21.** 87 of 95 protected legs at 90¢+ were placed before the tracker's first quote for their twin, so `qa` is null.
- **Ask differs by build.** `a` here is the ask at the leg's first placement; `CLA-171_scripts/plc_cls.jsonl` carries the deduplicated ledger ask. Counts at 90¢+ differ by a few legs per date.
- **jq precedence.** `X | add / (map(f) | length)` feeds the inner `map` the output of `X`, not the original array; bind the list first (`(map(f)) as $w`).
- **Placement rows mix leg layouts.** Some `legs` arrays hold non-object entries; add `select(type == "object")`. The leg ticker is `market_ticker` or `ticker`.
- **Refused in this runner.** `python3 -c`; `ls … && git log …` in one call; `git log -S"…"`.
- **Tracker state.** `log.jsonl` last written Dec 26 19:14 PT, no Dec 27 rows; `results.jsonl` last written Dec 26 02:05 PT, no Dec 26 results (as read 03:10 PT Dec 27).
