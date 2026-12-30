# CLA-873 scripts: clock repair, live-phase cells and `cla873.live_overlay.v1`

Claude Architect worker 2, Dec 30, 2026, from 01:18 AM PT. Supports `../cla-873_live_and_sharp_market_integration_follow_through_on_report_c.md`. This is pass 3 on CLA-806. It repairs the placement and start clocks on CLA-806's leg set, re-tests the live-state, steam, tape-age and news cells, and adds an executed jq overlay stage (stage C) that runs after CLA-806's stage A.

## Safety

- Research only. I placed no bet, sent no RFQ, built no Dabble slip, edited no production code, touched no daemon and made no git change.
- I opened no SQLite database, no `-wal`/`-shm` file and no parquet file, and made no network call.
- **Holdout.** Graded outcomes come from CLA-806's `legs806.jsonl`, which covers games Dec 3–26 only. The NHL ESPN scoreboard glob (`2026-1*.json`) also contains Dec 27–31 *fixtures*: event ids and start times, used only as join keys. No Dec 27+ game matches a leg. `real_kalshi_combos.jsonl` is read only for `combo_fill` order times (no settlement fields), and every ticket in the panel settles on or before Dec 26.
- `python3` is refused in this runner. Every stage is inline jq, and the `.jq` file is the body that was pasted.

`R` below means `/workspace/master-betting/research/claude_architect/reports` and `D` means `/workspace/master-betting/data`. Type the full paths when running these commands.

## Inputs (read only)

| File | Use |
|---|---|
| `R/CLA-806_scripts/legs806.jsonl` | 10,953 tagged placed legs (stage A output) |
| `R/CLA-806_scripts/shadow806_replay.jsonl` | 264 ticket verdicts |
| `R/CLA-765_scripts/l765.jsonl` | `a`, `b`, `mnow`, `m60` (Kalshi tracker quote and 60-min mid) |
| `R/CLA-689_scripts/sched689.jsonl` | ESPN NBA schedule (tip times) |
| `D/raw/nhl_v2/espn/2026-1*.json` | ESPN NHL scoreboards (start times) |
| `D/raw/nfl_games.csv` | nflverse 2026 rows (gameday, gametime ET) |
| `D/real_kalshi_combos.jsonl` | `combo_fill` rows: `order.created_time` (UTC Z) and `ts_pt` |

## Outputs

| File | Rows | What |
|---|---:|---|
| `sched_nba.jsonl`, `sched_nhl.jsonl`, `sched_nfl.jsonl` | | Start times keyed `sport|yyMONdd+TEAM1TEAM2`, both team orders, ESPN codes mapped to Kalshi codes |
| `legs873a.jsonl` | 10,953 | legs806 + `sched_tip`, `lead_sched` (using `T` as UTC) |
| `clock873.jsonl` | 179 | ticket → `oc` (order created, true UTC), `tsp` (ts_pt with offset parsed) |
| `legs873b.jsonl` | 10,953 | + `oc`, `off_min` = (T − oc)/60 |
| `legs873.jsonl` | 10,953 | **Repaired panel.** It adds `lead2`, `clk` (stored / order_created / T_validated_pre23 / none), `ph` (phase bucket), `live_min`, `frac` (live minutes ÷ nominal game length), `dm2` (exact 60-min Kalshi mid move in half-cents), `w_c`, and `a`/`b`/`mnow`/`m60` |
| `q1_phase_cells.json` | | Phase × period, phase × class × period, freshly repaired legs |
| `q2_live_age_steam.json` | | Live tape-age cells, exact-steam cells (live, pregame), and the rounding check |
| `q3_frac_stale_wf.json` | | Game-fraction cells, stale-tape cells, and a walk-forward haircut on the early phase |
| `q4_stale_news_split.json` | | Stale tape by period, class and sport; early *PROT/alt by period; news × phase |
| `tk873_reverdict.jsonl` | 264 | Ticket re-verdict under the repaired clock (F4 on any live leg) |
| `stage_c_live_overlay.jq` | | **Stage C** overlay program, executed |
| `fixtures873.jsonl`, `fixtures873_expected.jsonl` | 9 + cfg, 9 | Synthetic fixtures (slate Dec 30, no real game) and the executed outputs (`mode: live`) |
| `overlay873_replay.jsonl` | 10,953 | Stage C on every placed leg (`mode: replay`) |
| `multiple_testing_ledger.jsonl` | 15 | Families and cells run here |

## Programs (as run)

### Schedules
```
jq -c 'def et: (. - 18000) | strftime("%y%b%d") | ascii_upcase; {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"} as $M | (.tms|map($M[.] // .)) as $T | {ks: ["nba|" + (.tip|et) + $T[0] + $T[1], "nba|" + (.tip|et) + $T[1] + $T[0]], tip, src: "espn_nba_sched"}' R/CLA-689_scripts/sched689.jsonl > R/CLA-873_scripts/sched_nba.jsonl
cat D/raw/nhl_v2/espn/2026-1*.json | jq -c 'def et: (. - 18000) | strftime("%y%b%d") | ascii_upcase; {"UTAH":"UTA"} as $M | .events[]? | (.date[0:16] + ":00Z" | fromdateiso8601) as $t | ([.competitions[0].competitors[] | .team.abbreviation] | map($M[.] // .)) as $T | {ks: ["nhl|" + ($t|et) + $T[0] + $T[1], "nhl|" + ($t|et) + $T[1] + $T[0]], tip: $t, src: "espn_nhl_sb"}' > R/CLA-873_scripts/sched_nhl.jsonl
grep "^2026_" D/raw/nfl_games.csv | jq -R -c 'split(",") | {"LA":"LAR","JAX":"JAC"} as $M | (.[4] + "T" + .[6] + ":00Z" | fromdateiso8601 + 18000) as $t | (.[4] | strptime("%Y-%m-%d") | mktime | strftime("%y%b%d") | ascii_upcase) as $d | ([.[7], .[9]] | map($M[.] // .)) as $T | {ks: ["nfl|" + $d + $T[0] + $T[1], "nfl|" + $d + $T[1] + $T[0]], tip: $t, src: "nflverse"}' > R/CLA-873_scripts/sched_nfl.jsonl
```
The ET date uses a fixed UTC−5 offset, which is correct for December. NFL `gametime` is ET, so the program adds 5 h. The NFL CSV split on commas is safe for these columns because the first ten fields contain no commas.

### legs873a (schedule join)
```
cat R/CLA-873_scripts/sched_nba.jsonl R/CLA-873_scripts/sched_nhl.jsonl R/CLA-873_scripts/sched_nfl.jsonl R/CLA-806_scripts/legs806.jsonl | jq -c -n 'reduce inputs as $r ({S:{}, L:[]}; if ($r|has("ks")) then reduce $r.ks[] as $k (.; .S[$k] = {tip: $r.tip, src: $r.src}) else .L += [$r] end) | .S as $S | .L[] | ($S[.sport + "|" + .game] // null) as $s | . + {sched_tip: ($s.tip // null), sched_src: ($s.src // null), lead_sched: (if $s != null and .T != null then ((($s.tip - .T)/60)|floor) else null end)}' > R/CLA-873_scripts/legs873a.jsonl
```

### clock873 (true placement clock)
```
grep '"combo_fill"' D/real_kalshi_combos.jsonl | jq -c 'def ts: if . == null or (type != "string") then null elif test("Z$") then (sub("\\.[0-9]+";"") | .[0:19] + "Z" | fromdateiso8601) elif test("-08:00$") then (sub("\\.[0-9]+";"") | .[0:19] + "Z" | fromdateiso8601 + 28800) else null end; select(.kind == "combo_fill" or .event == "combo_fill" or .type == "combo_fill") | ((.ticker // .market_ticker // "") | split("-")) as $p | select(($p|length) >= 2) | {ticket: $p[1], oc: (.order.created_time? | ts), tsp: (.ts_pt | ts), slate: (.slate_date // null)}' | jq -s -c 'group_by(.ticket) | map({ticket: .[0].ticket, oc: (map(.oc // empty)|min), tsp: (map(.tsp // empty)|min), slate: .[0].slate}) | .[]' > R/CLA-873_scripts/clock873.jsonl
```

### legs873b and legs873
```
cat R/CLA-873_scripts/clock873.jsonl R/CLA-873_scripts/legs873a.jsonl | jq -c -n 'reduce inputs as $r ({C:{}, L:[]}; if ($r|has("oc")) then .C[$r.ticket] = $r else .L += [$r] end) | .C as $C | .L[] | ($C[.ticket] // null) as $c | . + {oc: ($c.oc // null), tsp: ($c.tsp // null), off_min: (if $c.oc != null and .T != null then (((.T - $c.oc)/60)|round) else null end)}' > R/CLA-873_scripts/legs873b.jsonl
cat R/CLA-765_scripts/l765.jsonl R/CLA-873_scripts/legs873b.jsonl | jq -c -n 'def L: {"nba":140,"nhl":155,"nfl":190,"ncaab":125,"ncaaf":210}; reduce inputs as $r ({Q:{}, L:[]}; if ($r|has("mnow")) then (($r.ticket + "|" + $r.tk + ":" + $r.sd) as $k | if .Q[$k] == null then .Q[$k] = {a:$r.a, b:$r.b, mnow:$r.mnow, m60:$r.m60, nkall:$r.nkall} else . end) else .L += [$r] end) | .Q as $Q | .L[] | ($Q[.ticket + "|" + .leg] // {}) as $q | (if .lead != null then [.lead, "stored"] elif .oc != null and .sched_tip != null then [(((.sched_tip - .oc)/60)|floor), "order_created"] elif .d <= "2026-12-22" and .lead_sched != null then [.lead_sched, "T_validated_pre23"] else [null, "none"] end) as $C | ($C[0]) as $ld | . + {a: $q.a, b: $q.b, mnow: $q.mnow, m60: $q.m60, lead2: $ld, clk: $C[1], live_min: (if $ld != null and $ld < 0 then (0 - $ld) else 0 end), frac: (if $ld != null and $ld < 0 and L[.sport] != null then ((0 - $ld) / L[.sport]) else null end), ph: (if $ld == null then "UNK" elif $ld >= 120 then "P_120p" elif $ld >= 30 then "P_30_120" elif $ld >= 0 then "P_0_30" elif $ld > -21 then "L_0_20" elif $ld > -60 then "L_20_60" else "L_60p" end), dm2: (if $q.mnow != null and $q.m60 != null then (($q.mnow - $q.m60) * 200 | round) else null end), w_c: (if $q.a != null and $q.b != null then ((($q.a - $q.b) * 100)|round) else null end)}' > R/CLA-873_scripts/legs873.jsonl
```

### Shared cell helper (q1–q4)
Every q pass uses the same filter, dedupe and game-clustered cell:
```
def cl: (group_by(.game) | map(map(.e)|add)) as $g | length as $n | (($g|add) / $n) as $m | (group_by(.game)|map((map(.e)|add) - $m * length)|map(. * .)|add) as $v | {n:$n, g:($g|length), hit:((map(.y)|add/length)*1000|round/10), p:((map(.p)|add/length)*1000|round/10), gap:($m*1000|round/10), t:(if $v > 0 then ($m / (($v|sqrt)/$n))*100|round/100 else null end), br:((map((.p - .y) * (.p - .y))|add/length)*10000|round/10000)};
map(select(.y != null and .p_leg_c != null and .T != null and .ncaab == false and .ph != "UNK")) | map(. + {p: (.p_leg_c/100), per: (if .d >= "2026-12-23" then "test" else "train" end), kg: (if .prot_yes or .cls == "ALT_SPREAD_NO" then "PROT_ALT" else "OTHER" end)}) | group_by(.d + "|" + .leg + "|" + .ph) | map(min_by(.T)) | map(. + {e: (.y - .p)})
```
Each slate-contract counts once per phase bucket, at its earliest placement in that bucket. The price is CLA-806's gate price `p_leg_c`.
- q1 groups by `[ph, per]`, by `[ph, kg, per]` (live only), and by fresh (`lead == null`) × phase.
- q2 adds the tape-age bucket `ab` (null, ≤5, 5–15, 15–60, >60 min) and the exact steam bucket `sb` (dm2 ≤ −5 is "down ≥2.5c", −4..−2 is "down 1–2c", and so on).
- q3 adds the game-fraction bucket `fb` (<0.25, 0.25–0.5, 0.5–0.75, ≥0.75) and `stale` (tracker age > 60 min). Its walk-forward fits an offset on live legs with frac < 0.25 using only earlier dates, shrunk with k = 50, applies it to each date, and compares Brier with the unadjusted price.
- q4 splits stale tape by period, class and sport, splits early *PROT/alt legs by period, and crosses news with phase.

The full one-line programs are identical to the session commands. They are not pasted again here because they are about 2,000 characters each and differ only in their `group_by` keys.

### Ticket re-verdict
```
cat R/CLA-873_scripts/legs873.jsonl R/CLA-806_scripts/shadow806_replay.jsonl | jq -c -n 'reduce inputs as $r ({L:{}, S:[]}; if ($r|has("verdict")) then .S += [$r] else .L[$r.ticket] += [{lead: $r.lead, lead2: $r.lead2, ph: $r.ph, kg: (if $r.prot_yes or $r.cls == "ALT_SPREAD_NO" then "PA" else "O" end), y: $r.y, p: $r.p_leg_c, clk: $r.clk}] end) | .L as $L | .S[] | ($L[.ticket] // []) as $g | {ticket, d: .slate_date, v806: .verdict, outcome, n_legs, unk806: ($g|map(select(.lead == null))|length), live806: ($g|map(select(.lead != null and .lead < 0))|length), live873: ($g|map(select(.lead2 != null and .lead2 < 0))|length), l3_873: ($g|map(select(.lead2 != null and .lead2 < 0 and .lead2 > -21 and .kg == "PA"))|length), unk873: ($g|map(select(.lead2 == null))|length), miss_live873: ($g|map(select(.lead2 != null and .lead2 < 0 and .y == 0))|length), miss_all: ($g|map(select(.y == 0))|length), exp_miss_live: ($g|map(select(.lead2 != null and .lead2 < 0 and .p != null)|(1 - .p/100))|add // 0)} | . + {v873: (if .live873 > 0 then "BLOCK" else .v806 end)}' > R/CLA-873_scripts/tk873_reverdict.jsonl
```

### Stage C
```
cat R/CLA-873_scripts/fixtures873.jsonl | jq -n -c '<body of stage_c_live_overlay.jq>' > R/CLA-873_scripts/fixtures873_expected.jsonl
cat R/CLA-873_scripts/legs873.jsonl | jq -n -c '<same body>' > R/CLA-873_scripts/overlay873_replay.jsonl
```
A config row `{"cfg":{"mode":"live"|"live_requested"|"replay"}}` sets the mode. Without one, the mode is `replay`. On 10,953 rows the run takes about 2 to 3 minutes, because `.L += [$r]` is quadratic. A port should stream instead.

## Check values

- Clock validation, on rows that have both a stored lead and a schedule tip:
  - NBA: 4,328 agree within 1 minute, and 888 differ by exactly 480 minutes.
  - NFL: 356 agree (−1 minute), and 158 differ by 480 minutes.
  - NHL: 1,754 agree.
  - Every 480-minute row is on Dec 23 or Dec 25.
- `T − order_created`: 0 on 524 Dec 23 rows. It is −480 minutes on 343 Dec 23 rows, on all 565 Dec 25 rows with an order clock, and on all 1,372 Dec 26 rows with an order clock. Order clocks exist for Dec 23–26 tickets only (179 tickets).
- Stored lead against the order-clock lead: 867 of 867 rows agree on Dec 23 and 565 of 565 on Dec 25. All 1,718 Dec 26 rows have no stored lead.
- `legs873.jsonl` `clk`: stored 8,643, order_created 1,372, T_validated_pre23 315, none 623. Phases: P_120p 4,916, P_30_120 2,954, P_0_30 1,152, L_0_20 435, L_20_60 497, L_60p 376, UNK 623.
- Ticket re-verdict: 15 tickets go from REBUILD to BLOCK (12 on Dec 26). Those tickets hold 213 live legs, with 28 misses against 27.95 expected. No OK ticket changes, and the number of tickets with an unknown start falls from 50 to 15.
- Stage C replay:

  | Item | Rows |
  |---|---:|
  | F4 | 1,308 |
  | L3 | 116 |
  | ST_REPRICE_DOWN | 3 |
  | LIVE_STALE_TAPE_S873_1 | 325 |
  | EARLY25_PA_SHADOW | 39 |
  | STEAM_NOT_EVALUATED | 6,753 |
  | STEAM_ROUNDING_FIXED | 25 |
  | CLOCK_REPAIRED | 1,372 |
  | CLOCK_UNTRUSTED | 623 |

  Pregame *PROT YES has no steam input on 2,068 of 2,068 rows.
- Fixtures (mode live): FX01 has no action. FX02 gets L3 + F4, FX03 gets F4 + EARLY25, FX04 gets F4 + STALE_TAPE, and FX05 gets C1 HOLD. FX06 gets only the rounding label, at −2.5c. FX07 is repriced 92 → 89. FX08 gets labels only (ceiling class). FX09 is labelled STEAM_NOT_EVALUATED.
