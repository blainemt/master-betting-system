# CLA-967 scripts: walk-forward validation, harvest coverage (pass 4)

Report: `research/claude_architect/reports/cla-967_walk_forward_validation_harvest_coverage.md`. Claude Architect worker 5, 2026-12-30, about 7:35–8:00 AM PT. Research only.

- Every number came from inline single-line `jq` programs (`python3 -c` needs approval in this runner). `cla967_harvest_cov_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** Graded inputs end on 2026-12-26 (MLB 2026-09-27). `CLA-948_scripts/fwd_legs.jsonl` (Dec 27–29) has no outcome field; the shadow file built from it carries `outcome: null`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-967_scripts`. The commands that ran spelled every path out in full (a redirect target built from a shell variable is refused).

## Files

| File | Rows | What | Golden values |
|---|---:|---|---|
| `legs967.jsonl` | 19,888 | `R/CLA-781_scripts/g781.jsonl`, mid 0.80+, width under 6c, plus player key `pk` | 10,730 prop legs, 0 with a null key |
| `pk967.json` | 1 | Set of 600 player keys | `bingram` present; no key ends in `sf`, `pg`, `sg`, `pf` |
| `ptok_raw.txt` | 696 | Raw player tokens of the prop legs | 8 have no digit; 7 end in a position code |
| `t967.jsonl` | 8,162 | One row per harvest thread: `d`, `tag`, `sps`, `hi`, `cm`, `fam[]`, `pk[]` | 371 threads with a player key, 306 dated; 5,419 mapped to a core sport |
| `j967.jsonl` | 19,888 | Legs + `fam`, `mc` (as-of mentions), `mu` (undated mentions), `fc`/`fh` (as-of family threads, all / high-signal) | NBA `mc` 0: 1,431; 1–2: 2,867; 3–7: 3,514; 8+: 1,415 |
| `p1_p2_cells.jsonl` | 40 | Bucket tables §4.1 and §4.3 | YES floor 90c+ ZERO: n 64, hit 98.4, gap 6.0 |
| `wf967.jsonl` | 19,888 | Walk-forward shifts `sA, sB, sC, sC2, sD, sE` per leg | last row date 2026-12-26, `i` 21 |
| `p3_wf_scores.jsonl` | 9 | §4.4 table | all_90: n 7,449, Brier mid 0.05385, A +5.8, C +0.3 |
| `p4_dabble16.json` | 1 | §4.7 | mid_total 257.2; mentioned_only 260.6 |
| `plc967.jsonl` | 2,266 | Placed NBA prop legs + `pk`, `mc` (2,211 with a key) | — |
| `p5_placed_cells.json` | 1 | §4.5 | PROT 96c+ 48 of 48; YES 90c+ ZERO 63 of 67 |
| `p6_panels_per_mlb.jsonl` | 5 | §4.3 second table | MLB CEIL n 4,502, gap −0.9 |
| `p7_harvest_growth.json` | 1 | §5 | total 8,162, hi 768, cm 61 |
| `p8_fill_resid_by_tier.json` | 1 | §4.8 | zero vs rest +0.023, z 0.33 |
| `p9_zero_floor_anatomy.json` | 1 | §4.2 anatomy | 25 players, 45 games, 1 miss |
| `p11_player_set_placebo.json` | 1 | §4.2 placebo | 235 windows, SD 2.03, max 4.76 |
| `p12_minutes_control.json` | 1 | §4.2 minutes control | 2,539 of 3,010 YES floors joined |
| `shadow_fwd_dec27_29.jsonl` | 1,869 | Schema `cla967.harvest_cov_leg.v1`, outcome null | Dec 27: 809, Dec 28: 325, Dec 29: 735 |
| `multiple_testing_ledger.jsonl` | 8 | 152 looks, 0 promoted | — |
| `cla967_harvest_cov_shadow.py` | — | Unexecuted prototype | — |

`p5_placed_cells.json` also holds a `yes90_low_rungs` block. It is **not used**: `legs758` mixes stat labels (`reb`/`REB`, `threes`/`3PT`), so that filter caught only part of the low rungs.

## Trap found in this run

Seven NBA player tokens carry a position code instead of a jersey number: `DETIJOESF`, `DETKHUERTERSF`, `LACBINGRAMSF`, `LACGDICKSG`, `LACMSTRUSSF`, `MINBHYLANDPG`, `OKCKWILLIAMSSF`. A key built by stripping digits only gives `bingramsf`, which matches nothing. First-pass outputs built that way (YES floor ZERO 73 of 74, z 4.31) were overwritten. The key step below has the fix.

## Programs (as run; one line each)

### S0 leg table and key set
```
jq -c 'select(.m != null and .m >= 0.8 and .w != null and 6 > .w) | (.l | split(":")[0] | split("-")) as $p | (.g[7:]) as $rem | (if .prop then ($p[2] // "") else "" end) as $pt | ([range(2; 4) as $i | ($rem[0:$i]), ($rem[(($rem | length) - $i):])] | map(select(. as $c | ($pt | startswith($c)))) | (sort_by(0 - length) | first)) as $pre | (if $pt == "" or $pre == null then null else ($pt[($pre | length):] | (if ((test("[0-9]") | not) and (endswith("PG") or endswith("SG") or endswith("SF") or endswith("PF"))) then .[0:(length - 2)] else . end) | gsub("[0-9]"; "") | (if endswith("III") then .[0:(length - 3)] elif endswith("JR") or endswith("SR") or endswith("II") or endswith("IV") then .[0:(length - 2)] else . end) | ascii_downcase) end) as $pk | {l, s, d, g, mk, cls, m, a: .a1, b: .b1, w, y, pk: $pk}' R/CLA-781_scripts/g781.jsonl > S/legs967.jsonl
jq -s -c 'map(select(.pk != null) | .pk) | unique | map({key: ., value: 1}) | from_entries' S/legs967.jsonl > S/pk967.json
```
The block from `(.l | split(":")[0] ...` to `as $pk` is the **key step**; it is reused unchanged on `.leg` (placed legs) and `.l` (fills, forward legs).

### S1 thread tags
```
cat S/pk967.json research/discovery/reddit_alpha/posts.jsonl | jq -c -n 'def retag: if .subreddit == "CFBAnalysis" then "ncaaf" elif (.subreddit == "hockeygoalies" or .subreddit == "collegehockey") then "nhl" elif .subreddit == "mlb" then "mlb" elif (.subreddit == "EVbetting" or .subreddit == "ParlayAPI") then "betting" else .sport end; input as $P | inputs | ((.title // "") + " . " + (.selftext // "") + " . " + ((.top_comments // []) | map(if type == "object" then (.body // "") else "" end) | join(" . "))) as $raw | ($raw | ascii_downcase) as $t | (retag) as $s | (if ($s == "nba" or $s == "nfl" or $s == "nhl" or $s == "ncaab" or $s == "ncaaf" or $s == "mlb") then [$s] elif ($s == "soccer" or $s == "tennis" or $s == "mma") then [] else [(if ($t | test("\\bnba\\b")) then "nba" else empty end), (if ($t | test("\\bnfl\\b")) then "nfl" else empty end), (if ($t | test("\\bnhl\\b|hockey")) then "nhl" else empty end), (if ($t | test("\\bmlb\\b|baseball")) then "mlb" else empty end), (if ($t | test("college basketball|ncaab|\\bcbb\\b|march madness|kenpom")) then "ncaab" else empty end), (if ($t | test("college football|\\bcfb\\b|ncaaf")) then "ncaaf" else empty end)] end) as $sps | {id, sub: .subreddit, d: (.created_date // ""), tag: $s, sps: $sps, hi: ((.alpha_score // 0) >= 12), cm: ((.top_comments // []) | length), fam: [(if ($t | test("rebound")) then "reb" else empty end), (if ($t | test("assist|playmaking")) then "ast" else empty end), (if ($t | test("three-point|3-point|three point|threes|\\b3pt|\\b3pm|3p%|three pointer")) then "thr" else empty end), (if ($t | test("points per game|\\bppg\\b|scoring|player points|points prop|usage rate|true shooting")) then "pts" else empty end), (if ($t | test("over/under|over under|\\bo/u\\b|totals|game total|total points|total goals|total runs|\\bpace\\b|tempo")) then "tot" else empty end), (if ($t | test("spread|\\bats\\b|point differential|margin of victory|handicap|puck line|run line")) then "spr" else empty end), (if ($t | test("moneyline|money line|win probability|win prob|\\belo\\b|upset")) then "ml" else empty end), (if ($t | test("strikeout|whiff|\\bk%|k/9|swinging strike|\\bcsw\\b")) then "k" else empty end), (if ($t | test("first quarter|1st quarter|first half|1st half|halftime|\\b1q\\b|\\b1h\\b|second half|2nd half|first period|1st period|by quarter|by period")) then "per" else empty end), (if ($t | test("player prop|\\bprops?\\b")) then "prop" else empty end)], pk: ([$raw | scan("\\b([A-Z])[A-Za-z.\\x27-]* (?=([A-Z][A-Za-z\\x27-]+))") | ((.[0] | ascii_downcase) + (.[1] | ascii_downcase | gsub("[^a-z]"; ""))) | select($P[.] != null)] | unique)}' > S/t967.jsonl
```
The `retag` and sport mapping are copied from `R/CLA-291_scripts/stage_b_thread_tags.jq`. `\\x27` is the apostrophe (a literal one would break the single-quoted program).

### S2 as-of join
```
cat S/t967.jsonl S/legs967.jsonl | jq -c -n 'reduce inputs as $r ({T: [], L: []}; if ($r | has("sps")) then .T += [$r] else .L += [$r] end) | .T as $T | .L as $L | ($L | map(.d) | unique) as $D | (reduce $D[] as $d ({}; .[$d] = (reduce ($T[] | select(.d != "" and .d < $d)) as $t ({P: {}, F: {}, FH: {}}; (reduce $t.pk[] as $k (.; .P[$k] += 1)) | reduce ($t.sps[] as $s | $t.fam[] as $f | ($s + "|" + $f)) as $k (.; .F[$k] += 1 | if $t.hi then .FH[$k] += 1 else . end))))) as $C | (reduce ($T[] | select(.d == "")) as $t ({}; reduce $t.pk[] as $k (.; .[$k] += 1))) as $U | $L[] | ({"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "thr", "spread": "spr", "total": "tot", "moneyline": "ml"}[.mk]) as $f | . + {fam: $f, mc: (if .pk then ($C[.d].P[.pk] // 0) else null end), mu: (if .pk then ($U[.pk] // 0) else null end), fc: ($C[.d].F[.s + "|" + $f] // 0), fh: ($C[.d].FH[.s + "|" + $f] // 0)}' > S/j967.jsonl
```

### Shared helpers
```
def cl: (length) as $n | if $n == 0 then null else (map(.y - .m) | add / $n) as $mu | ((group_by(.g) | map((map(.y - .m) | add) - (length * $mu)) | map(. * .) | add | sqrt) / $n) as $se | (map(.y) | add / $n) as $h | (1 - $h) as $q | ([$se, ((($h * $q + 0.0025) / $n) | sqrt)] | max) as $sf | {n: $n, g: (map(.g) | unique | length), hit: ($h * 1000 | round / 10), mid: ((map(.m) | add / $n) * 1000 | round / 10), gap: ($mu * 1000 | round / 10), se: ($sf * 1000 | round / 10), z: ($mu / $sf * 100 | round / 100), br: ((map((.y - .m) | . * .) | add / $n) * 100000 | round / 100000), mu: $mu, sf: $sf} end;
def dz($a; $b): if $a == null or $b == null then null else {diff: (($a.mu - $b.mu) * 1000 | round / 10), z: ((($a.mu - $b.mu) / ((($a.sf * $a.sf) + ($b.sf * $b.sf)) | sqrt)) * 100 | round / 100)} end;
def topn(f; $N): (sort_by(0 - f)) as $s | if ($s | length) < $N then null else ($s[$N - 1] | f) as $v | ([$s[] | select(f > $v)]) as $ab | ([$s[] | select(f == $v)]) as $ti | ((($ab | map(.y) | add) // 0) + ($N - ($ab | length)) * (($ti | map(.y) | add) / ($ti | length))) end;
def tt: (length) as $n | (add / $n) as $mu | ((map((. - $mu) | . * .) | add / ($n - 1)) | sqrt) as $sd | {dates: $n, mean: ($mu * 1000 | round / 1000), t: (if $sd > 0 then ($mu / ($sd / ($n | sqrt)) * 100 | round / 100) else null end)};
```
`cl` = game-clustered SE with a binomial floor. On placed legs the same helper uses `.a` (ask) in place of `.m`.

### P1/P2 bucket tables (`jq -s -c` on `j967.jsonl`)
Tier: `mc == 0` ZERO, `< 3` LO, `< 8` MID, else HI. Band: `m >= 0.9`. NBA cells `group_by(.cls + "|" + .band + "|" + .tier)`; contrasts `dz(tier; rest)` per class × band and per class × half (`d < "2026-12-15"`); NHL `mc == 0` vs mentioned at 90c+; family cells `map(select(.m >= 0.9)) | group_by(.s + "|" + .fam + "|" + .cls)` with `fc` taken at the latest date.

### P3 walk-forward build and scorer
```
jq -s -c 'def sh($t): if $t == null then 0 else $t.s / ($t.n + 200) end; def ols($t; $x): if $t == null or $t.n < 50 then 0 else ($t.n * $t.sxx - $t.sx * $t.sx) as $den | if $den <= 0 then ($t.sy / $t.n) else (($t.n * $t.sxy - $t.sx * $t.sy) / $den) as $b | (($t.sy - $b * $t.sx) / $t.n) as $a | $a + $b * $x end end; def bump($k; $r): .[$k] |= {s: ((.s // 0) + $r), n: ((.n // 0) + 1)}; def upd($st; $g): reduce $g[] as $l ($st; ($l.y - $l.m) as $r | (.A |= bump($l.ka; $r)) | (.B |= bump($l.kb; $r)) | (.C |= bump($l.kc; $r)) | (.C2 |= bump($l.kc2; $r)) | (.E |= bump($l.ke; $r)) | (if $l.x != null then .D[$l.cls] |= {n: ((.n // 0) + 1), sx: ((.sx // 0) + $l.x), sy: ((.sy // 0) + $r), sxx: ((.sxx // 0) + $l.x * $l.x), sxy: ((.sxy // 0) + $l.x * $r)} else . end)); map(. + {tier: (if .pk == null or .s != "nba" then "NA" elif .mc == 0 then "0" elif .mc < 3 then "1" elif .mc < 8 then "2" else "3" end)} | . + {ka: (.cls + "|" + .tier), kb: (.s + "|" + .fam + "|" + .cls), kc: (if .fc >= 90 then "HI" elif .fc >= 20 then "MID" else "LO" end), ke: (.cls + "|" + (if .m >= 0.9 then "90" else "80" end) + "|" + (if .tier == "0" then "Z" elif .tier == "NA" then "NA" else "R" end))} | . + {kc2: (.kc + "|" + .cls), x: (if .pk != null and .s == "nba" then ((1 + .mc) | log) else null end)}) | group_by(.d) as $G | reduce range(0; $G | length) as $i ({st: {A: {}, B: {}, C: {}, C2: {}, D: {}, E: {}}, out: []}; .st as $st | $G[$i] as $g | .out += ($g | map(. + {i: $i, sA: (if .tier != "NA" then sh($st.A[.ka]) else 0 end), sB: sh($st.B[.kb]), sC: sh($st.C[.kc]), sC2: sh($st.C2[.kc2]), sD: (if .x != null then ols($st.D[.cls]; .x) else 0 end), sE: (if .tier != "NA" then sh($st.E[.ke]) else 0 end)})) | .st = upd($st; $g)) | .out[] | {d, i, s, cls, fam, tier, kc, g, m, y, sA, sB, sC, sC2, sD, sE}' S/j967.jsonl > S/wf967.jsonl
jq -s -c 'def clip: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; def arm(f): (length) as $N | (group_by(.d) | map(map(((.m + f) | clip) as $p | ((.y - $p) | . * .) - ((.y - .m) | . * .)) | add)) as $s | (($s | add) / $N) as $mu | ((($s | map(. * .) | add) | sqrt) / $N) as $se | [($mu * 1000000 | round / 10), (if $se > 0 then ($mu / $se * 100 | round / 100) else null end)]; def sc: {n: length, dates: (map(.d) | unique | length), hit: ((map(.y) | add / length) * 1000 | round / 10), mid: ((map(.m) | add / length) * 1000 | round / 10), b_mid: ((map((.y - .m) | . * .) | add / length) * 100000 | round / 100000), A_ptier: arm(.sA), B_fam: arm(.sB), C_ftier: arm(.sC), C2_ftier_cls: arm(.sC2), D_slope: arm(.sD), E_zero_cell: arm(.sE)}; map(select(.i >= 5)) | {all_80: sc, all_90: (map(select(.m >= 0.9)) | sc), nba_props_80: (map(select(.s == "nba")) | sc), nba_floor_90: (map(select(.s == "nba" and .cls == "yes_floor" and .m >= 0.9)) | sc), nba_ceil_90: (map(select(.s == "nba" and .cls == "no_ceiling" and .m >= 0.9)) | sc), nba_floor_90_zero: (map(select(.s == "nba" and .cls == "yes_floor" and .m >= 0.9 and .tier == "0")) | sc), ncaab_tot_90: (map(select(.s == "ncaab" and .fam == "tot" and .m >= 0.9)) | sc), ncaab_spr_90: (map(select(.s == "ncaab" and .fam == "spr" and .m >= 0.9)) | sc), nhl_ceil_90: (map(select(.s == "nhl" and .m >= 0.9)) | sc)} | to_entries[] | {k: .key} + .value' S/wf967.jsonl > S/p3_wf_scores.jsonl
```
The state is updated only after a slate's legs are emitted. Each arm prints `[Brier change x 1e5, date-clustered z]`; positive = worse than the mid.

### P4 Dabble-16 proxy (`jq -s -c` on `j967.jsonl`, with `topn` and `tt`)
```
def pr($a; $b): map(select(.[$a] != null and .[$b] != null)) | {hits: ((map(.[$a]) | add) * 10 | round / 10), base: ((map(.[$b]) | add) * 10 | round / 10), paired: (map(.[$a] - .[$b]) | tt)}; map(select(.s == "nba" and .pk != null)) | group_by(.d) | map((group_by(.pk) | map(max_by(.m))) as $P | {d: .[0].d, np: ($P | length), r_mid: ($P | topn(.m; 16)), r_cov_first: ($P | topn(.m + 0.000001 * .mc; 16)), r_cov_last: ($P | topn(.m - 0.000001 * .mc; 16)), r_mentioned: ($P | map(select(.mc >= 1)) | topn(.m; 16)), r_zero: ($P | map(select(.mc == 0)) | topn(.m; 16)), r_hi3: ($P | map(select(.mc >= 3)) | topn(.m; 16))}) | {mid_total: (map(.r_mid // empty) | add), cov_first: pr("r_cov_first"; "r_mid"), cov_last: pr("r_cov_last"; "r_mid"), mentioned_only: pr("r_mentioned"; "r_mid"), zero_only: pr("r_zero"; "r_mid"), hi3_only: pr("r_hi3"; "r_mid")}
```

### P5 placed legs
Filter on `R/CLA-758_scripts/legs758.jsonl`: `(.live | not) and .a >= 0.8 and .a < 1 and .s == "nba" and .prop and .gd[0:2] == "26" and (.gd[2:5] != "DEC" or .gd[5:7] <= "26") and .d <= "2026-12-26"`, then `group_by(.leg) | map(min_by(.d))`. Mention counts per placed date from threads with a key (`cat S/t967.jsonl legs758.jsonl | jq -c -n 'reduce inputs ...'`, dispatch on `has("sps")`), key step on `.leg`. Cells at `a >= 0.9`: `cat` = `PROT_YES` if `.prot`, `STD_YES` if `.side == "yes"`, else `NO_PROP`; `cl` on `y - a`. Protected split at `a >= 0.96`.

### P6 period and MLB panels
```
cat R/CLA-952_scripts/u_per.jsonl R/CLA-952_scripts/u_mlb.jsonl | jq -s -c 'def cs(f): (map(f) | add / length) as $mu | (group_by(.d) | map((map(f) | add) - $mu * length)) as $r | ($r | length) as $k | {mu: $mu, se: (if $k > 1 then (((($k / ($k - 1)) * ($r | map(. * .) | add)) | sqrt) / length) else null end)}; map(select(.m >= 0.9) | . + {sp: (.cls | split("/")[0])}) | group_by(.src + "|" + .sp + "|" + .cat) | map(cs(.y - .m) as $c | {k: (.[0].src + "|" + .[0].sp + "|" + .[0].cat), n: length, dates: (map(.d) | unique | length), hit: ((map(.y) | add / length) * 1000 | round / 10), mid: ((map(.m) | add / length) * 1000 | round / 10), gap: ($c.mu * 1000 | round / 10), se: ($c.se * 1000 | round / 10), z: ($c.mu / $c.se * 100 | round / 100)}) | .[]'
```

### P7 harvest audit (`jq -s -c` on `t967.jsonl`)
Counts of `length`, `.hi`, `.cm > 0`, `.d == ""`; by `tag` for the six core sports (n, hi, cm, unread = `.hi and .cm == 0`, latest `d`, `d >= "2026-12-01"`); by named subreddit (n, dated, latest); `sps` x `fam` counts with high-signal counts. The Dec 26 baseline is `R/CLA-291_scripts/prev_snapshot_20261226.json`; the Dec 27 audit is `stage_a_sport_20261227.json`.

### P8 fill residuals
`R/CLA-941_scripts/l941.jsonl`, `select(.sp == "nba" and (.live | not) and .eF != null and (.ser | test("PTS|REB|AST|3PT")))`, key step on `.l`, mention counts as in P5, mean `eF` by tier with a game-clustered SE.

### P9 anatomy, P11 placebo, P12 minutes control
- P9: `select(.s == "nba" and .cls == "yes_floor" and .m >= 0.9)`, `rung` = last ticker token; low rungs = `reb <= 3`, `ast <= 2`, `thr <= 1`, `pts <= 10`.
- P11: group the same legs by player (`z` = `mc == 0` at the player's first leg); sliding windows of 25 players, step 3, over five orderings of the key (reversed string; key rotated by 1, 2, 3 characters; length then reversed); per-window gap = sum(y − m) / legs.
- P12: `cat R/CLA-624_scripts/j624.jsonl S/j967.jsonl | jq -c -n`, map `sd + "|" + key` to `mm10` where key = first initial of `nm` + remaining words (minus `Jr.`, `II`, `III`, `IV`, `Sr.`), letters only; minutes bands under 24, 24–30, 30+.

### Forward shadow rows
```
cat S/t967.jsonl R/CLA-948_scripts/fwd_legs.jsonl | jq -c -n 'reduce inputs as $r ({T: [], L: []}; if ($r | has("sps")) then (if (($r.pk | length) > 0) then .T += [$r] else . end) else .L += [$r] end) | .T as $T | (.L | map(select(.s == "nba" and .d >= "2026-12-27" and (.mk | startswith("player")) and .m != null and .m >= 0.8 and .w != null and 6 > .w))) as $L | (reduce ($T[] | select(.d != "" and .d < "2026-12-27")) as $t ({}; reduce $t.pk[] as $k (.; .[$k] += 1))) as $C | $L[] | <key step on .l> | select($pk != null) | ($C[$pk] // 0) as $mc | {schema: "cla967.harvest_cov_leg.v1", leg: .l, sport: .s, slate: .d, game: .g, cls: .cls, side: .side, family: .mk, decision_ts_epoch: (.tip - 1800), ask: .a, bid: .b, mid: .m, width_c: .w, player_key: $pk, mention_count_asof: $mc, mention_tier: (if $mc == 0 then "ZERO" elif $mc < 3 then "LO" elif $mc < 8 then "MID" else "HI" end), harvest_freeze: "2026-12-26", cov_shift: 0, p_shadow: .m, outcome: null}' > S/shadow_fwd_dec27_29.jsonl
```

### Small calculations (`jq -n -c`)
Exact tails `pow(p; n) + n * (1 - p) * pow(p; n - 1)`; inverse-variance pooling of the 19 family cells by tier; coverage shares over 374 core high-signal threads; coverage-to-miss ratios against the CLA-291 miss shares.

## jq notes from this run
- Captures inside a look-ahead work in `scan` (Oniguruma), which is what keeps overlapping name pairs.
- `topn` returns null when a slate has fewer than N rows; guard before subtracting.
- A one-miss cell prints z above 3.6 with a binomial-floor SE while its exact tail is 0.04. Report the exact tail for any cell with under five misses.
