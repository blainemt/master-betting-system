# CLA-790 scripts — walk-forward of CLA-760 gate v2.1 (pass 3)

Claude Architect worker 8, 2026-12-28, 11:04 AM PT onward. Research only. `python3` needs approval in this runner, so every number comes from single-line inline `jq`. No SQLite database, `-wal`/`-shm`, parquet, protected app, network call, order or RFQ. No production file edited, no daemon touched, no git command.

**Holdout.** Only legs whose ticker game token is `26DEC26` (or earlier) are graded. Dec 25 slate tickets carrying Dec 26 legs are not in this extract (only `26DEC26` tokens kept from fills; `p790` has 0 tickers with a Dec 27+ token). Grades come from `CLA-171_scripts/dec26_legs.jsonl` (Dec 26 games only). No Dec 27+ outcome was read.

Paths: `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-790_scripts`. Type them in full when pasting (shell variables in redirects are refused).

## Files

| File | Rows | What |
|---|---:|---|
| `fills2526.jsonl` | 2,338 | Every leg of every `combo_fill` with slate date Dec 25 or 26 in `data/real_kalshi_combos.jsonl` (tag, combo, placement `ts`, side ask/bid, series) |
| `f26.jsonl` / `f26b.jsonl` / `f26c.jsonl` | 1,599 | Dec 26 game legs (`26DEC26` token) on 40 tickets, + grade `y`, + start (`tip2`), + `lead_h`, + fallback ask `a2`, + class `cls` |
| `q26.jsonl` | 147 | Tracker quote paths (`CLA-781_scripts/rows781.jsonl`) for Dec 26 legs |
| `f26q.jsonl` | 1,599 | `f26c` + as-of quote at placement (`qa`,`qb`,`qage`) + last pre-tip quote at least 10 min after placement (`la`,`lb`) |
| `p790.jsonl` | 9,695 | Combined panel: CLA-760 `j760` (Dec 1–25, 8,194 graded with ask) + `f26c` (Dec 26, 1,501 graded with ask). Fields `src,d,s,k,g,a,y,lead_h,combo,mk,side,cls,...` |
| `t1_dec26_phase.json` | — | Dec 26 forward day: in-play vs pregame, ticket-weighted and unique, by sport and class |
| `w1_wf_phase_haircut.json` | — | Expanding-window walk-forward of a learned in-play haircut (pooled and per sport) vs the ask, Brier |
| `t2_buckets.json` | — | Unique date×leg×phase buckets: class × phase × period, ask band × phase (× period), `*PROT` band × period, 90%+ × sport × phase |
| `t3_floor_clv.json` | — | Floor-on-mid (ask ≥ 0.85, clean mid < 0.85) by sport × period; Brier mid vs ask; CLV buckets by sport × period |
| `t4_reuse_depth.json` | — | Legs on 4+ same-day tickets by period, miss-ticket-leg kill share; NHL and NBA in-play depth splits |
| `t5_phase_period.json` | — | In-play vs pregame by period: all legs, no ceilings/no NCAAB, 90%+, live-eligible subset |
| `multiple_testing_ledger.jsonl` | 14 | One row per tested version |

## Start times (Dec 26)

`tip2` = tracker tip from `CLA-781_scripts/g781.jsonl` (`tip`, Pacific wall clock read as UTC) for NBA/NHL; NFL from `data/raw/nfl_games.csv` (`gametime` ET minus 3 h: CIN@IND 13:30, WAS@MIN 17:00 PT); NCAAF from `data/raw/cfb/games.jsonl` `kickoff` (Z minus 8 h: NW/UVA 09:00, PITT/JMU 11:00, UNC/ILL 12:30, CMU/MRSH 14:30, UCF/MINN 16:30 PT). Placement `tsu` = first 19 characters of the fill's `ts_pt` read as UTC (same Pacific frame). `lead_h = (tip2 − tsu)/3600`.

## Programs (all single-line; run from the repo root)

X1 fills:
```
grep '"combo_fill"' data/real_kalshi_combos.jsonl | jq -c 'select(.event == "combo_fill" and (.slate_date == "2026-12-26" or .slate_date == "2026-12-25")) | . as $c | (.legs // [])[] | {tag:$c.tag, combo:($c.ticker // $c.market_ticker), sd0:$c.slate_date, ts:$c.ts_pt, prot:$c.protected_picks, stake:$c.stake, fm:$c.fill_multiple, nl:($c.n_legs // $c.leg_count), t:(.ticker // .market_ticker), side:(.side // "yes"), a:(.side_ask // .ask // .yes_ask), b:(.side_bid // .bid), ser:.series, mp:.model_p}' > S/fills2526.jsonl
```

X2 grades + tracker tips:
```
cat R/CLA-171_scripts/dec26_legs.jsonl R/CLA-781_scripts/g781.jsonl S/fills2526.jsonl | jq -n -c 'reduce inputs as $r ({Y:{},T:{},out:[]}; if ($r|has("hold")) then .Y[$r.t + ":" + $r.sd] = $r.y elif ($r|has("R_WIDE")) then (if ($r.d == "2026-12-26" or $r.d == "2026-12-25") then .T[$r.g] = $r.tip else . end) elif ($r|has("combo")) then .out += [$r] else . end) | . as $S | .out[] | select(.t | split("-")[1] | startswith("26DEC26")) | (.t | split("-")[1]) as $g | . + {g:$g, y:$S.Y[.t + ":" + .side], tip:$S.T[$g], tsu:(.ts[0:19] + "Z" | fromdateiso8601)}' > S/f26.jsonl
```

X3 football starts and lead:
```
jq -c '({"26DEC26UVANW":"09:00","26DEC26JMUPITT":"11:00","26DEC26ILLUNC":"12:30","26DEC26MRSHCMU":"14:30","26DEC26MINNUCF":"16:30","26DEC26CININD":"13:30","26DEC26WASMIN":"17:00"}[.g]) as $hm | (if .tip != null then .tip elif $hm != null then ("2026-12-26T" + $hm + ":00Z" | fromdateiso8601) else null end) as $tp | . + {s:(.t|split("-")[0]|if test("NBA") then "nba" elif test("NHL") then "nhl" elif test("NFL") then "nfl" elif test("NCAAF") then "ncaaf" else "oth" end), tip2:$tp, lead_h:(if $tp == null then null else (($tp - .tsu)/3600*100|round/100) end), mk:(.t|split("-")[0]), k:(.t + ":" + .side)}' S/f26.jsonl > S/f26b.jsonl
```

X4 fallback ask (4 untracked/manual tickets carry no leg asks) and class:
```
cat R/CLA-171_scripts/dec26_legs.jsonl S/f26b.jsonl | jq -n -c 'reduce inputs as $r ({A:{},out:[]}; if ($r|has("hold")) then .A[$r.t + ":" + $r.sd] = $r.a else .out += [$r] end) | . as $S | .out[] | . + {a2:(.a // $S.A[.k]), asrc:(if .a != null then "fill" elif $S.A[.k] != null then "cla171" else null end)} | . + {cls:(if (.mk|test("PROT$")) and .side == "yes" then "prot_yes" elif (.mk|test("TOTAL")) and .side == "no" then "tail_total_no" elif (.mk|test("GAME|SPREAD|TOTAL")) then "line_other" elif .side == "no" then "player_no_ceiling" else "player_yes_unprot" end)}' > S/f26c.jsonl
```

X5 combined panel `p790.jsonl`: `cat R/CLA-760_scripts/j760.jsonl S/f26c.jsonl | jq -c '<normalise: f26 rows use a2, j760 rows use ask/gm/date; same cls def as X4> | select(.y != null and .a != null)'` (body in the session transcript; the `cls` def is identical to X4).

X6 Dec 26 tracker quote paths and as-of quotes:
```
cat S/f26c.jsonl R/CLA-781_scripts/rows781.jsonl | jq -n -c 'reduce inputs as $r ({K:{}, Q:{}}; if ($r|type) == "object" then .K[$r.k] = true elif .K[$r[0]] then .Q[$r[0]] += [[$r[6], $r[7], $r[8]]] else . end) | .Q | to_entries[] | {k:.key, q:(.value | sort_by(.[0]))}' > S/q26.jsonl
cat S/q26.jsonl S/f26c.jsonl | jq -n -c 'reduce inputs as $r ({Q:{}, out:[]}; if ($r|has("q")) then .Q[$r.k] = $r.q else .out += [$r] end) | . as $S | .out[] | ($S.Q[.k] // []) as $q | .tsu as $t | .tip2 as $tp | ($q | map(select(.[0] <= $t)) | last) as $asof | ($q | map(select($tp != null and .[0] < $tp)) | last) as $lst | . + {qa:($asof[1] // null), qb:($asof[2] // null), qage:(if $asof then $t - $asof[0] else null end), la:(if $lst and ($lst[0] - $t) >= 600 then $lst[1] else null end), lb:(if $lst and ($lst[0] - $t) >= 600 then $lst[2] else null end)}' > S/f26q.jsonl
```

Common helper `cl` (game-clustered mean residual y − a, in points; Brier of the ask):
```
def cl: length as $n | if $n == 0 then {n:0} else (map(.y - .a)|add/$n) as $m | (group_by(.g) | map((map(.y - .a - $m)|add) | . * .) | add | sqrt / $n) as $se | {n:$n, g:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), ask:((map(.a)|add/$n)*1000|round/1000), res:($m*1000|round/10), se:($se*1000|round/10), brier:((map((.a - .y)*(.a - .y))|add/$n)*10000|round/10000)} end;
def per: if .d < "2026-12-13" then "P1" elif .d < "2026-12-26" then "P2" else "P3fwd" end;
```
"Unique" = `group_by([.d, .k, (.lead_h < 0)]) | map(.[0])` (one row per date × leg × phase).

W1 walk-forward haircut (expanding window, test dates ≥ Dec 8; shrink n/(n+200) pooled, n/(n+100) per sport; p clamped to [0.01, 0.995]):
```
jq -s -c 'def sh($n; $k): $n/($n+$k); def mres: if length == 0 then {n:0, m:0} else {n:length, m:(map(.y - .a)|add/length)} end; def br(f): map((f - .y)*(f - .y)) | add; [.[] | select(.lead_h != null)] | group_by([.d, .k, (.lead_h < 0)]) | map(.[0] + {ip:(.[0].lead_h < 0), nt:length}) as $U | ($U | map(.d) | unique | map(select(. >= "2026-12-08"))) as $D | [$D[] as $d | ($U | map(select(.d < $d))) as $T | ($U | map(select(.d == $d))) as $V | ($T | map(select(.ip)) | mres) as $ti | ($T | map(select(.ip|not)) | mres) as $tp | ($ti.m * sh($ti.n; 200)) as $hi | ($tp.m * sh($tp.n; 200)) as $hp | ($T | map(select(.ip)) | group_by(.s) | map({key:.[0].s, value:(mres | .m * sh(.n; 100))}) | from_entries) as $HS | ($V | map(. + {p0:.a, p1:([([.a + (if .ip then $hi else $hp end), 0.01]|max), 0.995]|min), p2:([([.a + (if .ip then ($HS[.s] // 0) else 0 end), 0.01]|max), 0.995]|min)})) as $W | {d:$d, ntr_ip:$ti.n, h_ip:($hi*1000|round/10), h_pre:($hp*1000|round/10), n:($W|length), n_ip:($W|map(select(.ip))|length), b0:($W|br(.p0)), b1:($W|br(.p1)), b2:($W|br(.p2)), b0i:($W|map(select(.ip))|br(.p0) // 0), b1i:($W|map(select(.ip))|br(.p1) // 0), b2i:($W|map(select(.ip))|br(.p2) // 0), res_ip:($W|map(select(.ip))|mres|.m*1000|round/10), res_pre:($W|map(select(.ip|not))|mres|.m*1000|round/10)}] as $F | {folds:$F, tot:{...}}' S/p790.jsonl > S/w1_wf_phase_haircut.json
```

T2 buckets: `[.[] | select(.lead_h != null)] | <unique> | {cls_phase_period: group_by([.cls, .ip, per]), band_phase: group_by([band, .ip]), band_phase_period, prot_band_period: (cls == prot_yes) group_by([band, per]), ge90_sport_phase: (a >= 0.90) group_by([.s, .ip])}`, each cell `+ cl`; `band`: ≥0.96 / 0.90–0.96 / 0.85–0.90 / 0.80–0.85 / <0.80.

T3 floor/CLV: `cat R/CLA-760_scripts/j760.jsonl S/f26q.jsonl | jq -s -c` — normalise (j760: `qage ≤ 180`, CLV only if `lt − pt ≥ 600`; f26: `qage ≤ 900`, CLV from `la/lb`), pregame only, unique date × leg; clean mid = bid ≥ 0.30 and width ≤ 0.0501; floor cell = `a ≥ 0.85` grouped by `(mid < 0.85)`; CLV buckets ≤ −2¢ / flat / ≥ +2¢.

T3b CLA-714 FAIL_FLOOR split by fill ask (join shadow rows to j760 on `combo|leg`):
```
cat R/CLA-760_scripts/j760.jsonl R/CLA-714_scripts/shadow_v2_placed_dec01_25.jsonl | jq -n -c 'CL reduce inputs as $r ({J:{}, out:[]}; if ($r|has("schema")) then .out += [$r] else .J[$r.combo + "|" + $r.k] = {y:$r.y, g:$r.gm, a:$r.ask} end) | . as $S | [.out[] | select(.action == "FAIL_FLOOR") | ($S.J[.combo + "|" + .leg]) as $j | select($j != null and $j.y != null and $j.a != null) | {s:.sport, ge:(.fill_ask >= 0.85), y:$j.y, g:$j.g, a:$j.a}] | group_by([.s, .ge]) | map({s:.[0].s, fill_ge85:.[0].ge} + cl)'
```

T4 reuse/depth: unique date × leg with `nt = (map(.combo)|unique|length)`; cells `group_by([per, (.nt >= 4)])`; kill share = Σ nt over missed legs; NHL in-play depth `lead_h > −1 / −2` × `cls == player_no_ceiling`; NBA `lead_h > −0.5 / −1.25`.

T5 phase × period subsets: all; `cls != player_no_ceiling and s != cbb`; `a ≥ 0.90`; live-eligible = `s != cbb`, no ceilings, no unprotected YES, `*PROT` only at `a ≥ 0.96`.

T6 Dec 26 tickets: `group_by(.combo)` over `f26c` graded rows; counts of legs, in-play legs, misses (in-play / pregame), product of asks.
