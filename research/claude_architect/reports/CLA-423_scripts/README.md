# CLA-423 scripts: NBA-07 failure-mode and post-mortem review (self-created shot creation)

Research only. Nothing here places a bet, sends an RFQ, edits production code or opens a SQLite file. Only games before 2026-12-27 were graded; the forward-tracker quotes were cut at `tip < 2026-12-27`.

Runner notes: `python3` needed approval in this runner, so every number in the report comes from inline `jq`. `cla423_postmortem.py` was written to the same definitions but **was never executed**. `jq -f` is refused here, so the programs below were pasted inline. A body that changes directory and redirects in the same command is refused; run from `research/claude_architect/reports` or use repo-relative paths.

## Files

| File | Rows | Contents |
|---|---|---|
| `legs423.jsonl` | 2,268 | Unique placed Kalshi NBA points and threes legs (`KXNBAPTS`, `KXNBAPTSPROT`, `KXNBA3PT`, `KXNBA3PTPROT`) Oct 21 to Dec 26, one per ticker + side, from `CLA-305_scripts/ticket_legs_rung.jsonl`. Joined to strictly-earlier history from `CLA-234_scripts/pg234.jsonl` (last-20 mean `pm`, SD `ps`, games `n`, minutes `min20`, starter share `st20`, FGA `fga20`, last-10 self-created attempt share `sca10`), the latest `CLA-234_scripts/feat234.jsonl` creation band on or before the slate (`band`, `star`, `sc_efg`), the SD cushion `z`, and the realised box line `act` when the game is on disk (none for Nov 18 to 30, Dec 22, 23, 26). |
| `tickets423.jsonl` | 561 | Every real ticket with leg count, misses split into points / threes / other, ask product `pa`, and the missed legs with cushion, band and miss mechanism. |
| `unplaced423.jsonl` | 3,753 | Priced, graded points legs Dec 3 to 25 from `CLA-234_scripts/legs234.jsonl` (tracker universe, mostly unplaced) with the same cushion. |
| `u3_quotes.jsonl`, `u3_results.jsonl`, `u3_legs.jsonl` | 4,085 / 3,742 / 3,736 | Threes legs from `research/forward_tracker/log.jsonl` (last quote logged before tip, games before Dec 27), their finalized results, and the graded join with cushion (Dec 3 to 25). |
| `dabble423.jsonl` | 235 | Dabble NBA points and threes legs from `CLA-088_scripts/legs_u.jsonl` with the cushion against the Dabble line. |
| `p_rules_tickets.jsonl` | 7 | Ticket counterfactuals for seven candidate gates. |
| `cla423_postmortem.py` | | Python port of the leg cushion, miss-mechanism label and ticket counterfactual. Never executed. |

## Definitions

- Player key: Kalshi token = team code + first initial + surname + jersey number. Strip the team (first 3 characters) and trailing digits; map Kalshi team codes `GSW NOP NYK SAS UTA WAS` to ESPN `GS NO NY SA UTAH WSH`. ESPN name token = first initial + remaining words with suffixes (`JR`, `SR`, `II`, `III`, `IV`, `V`) dropped, non-letters removed, non-ASCII letters turned into the regex wildcard `.`. Match is a full regex match within the team. 2,218 of 2,268 legs match; the 50 misses are tokens that end in a position code (`DSCHRODERPG`, `KWILLIAMSSF`).
- Slate date `D` comes from the ticker game code (`26DEC26` = 2026-12-26). History is every on-disk game with `sd < D`.
- Cushion: `z = (side == yes ? pm - th + 0.5 : th - 0.5 - pm) / max(ps, 0.30 * pm, 0.30)`, null under 8 earlier games. Same as CLA-329 (with a 0.30 floor on the denominator for threes).
- Miss mechanism (only where the box exists): `minutes` if `act.min < 0.75 * min20`; else `volume` if `act.fga < 0.75 * fga20`; else `efficiency`.
- Cluster SE: `sqrt(sum over dates of (sum of (y - ask))^2) / n`.

## Programs (as run)

### 1. Placed leg table

```
cat CLA-234_scripts/pg234.jsonl CLA-234_scripts/feat234.jsonl CLA-305_scripts/ticket_legs_rung.jsonl | jq -c -n '<P1>' > CLA-423_scripts/legs423.jsonl
```

P1:

```
def tok: explode | map(if . > 127 then 46 else . end) | implode | ascii_upcase | split(" ") | map(select(. != "" and (test("^(JR|SR|II|III|IV|V)[.]?$")|not))) | (.[0][0:1] + (.[1:]|join("")|gsub("[^A-Z.]";""))); def TM: {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"}; def MO: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def mean: if length==0 then null else add/length end; def sdv: if length<2 then null else (mean) as $m | (map(pow(.-$m;2))|add/(length-1)|sqrt) end; reduce inputs as $r ({"pg":{},"ft":{},"tl":[]}; if ($r|has("se")) then .pg[$r.ta][($r.nm|tok)] += [$r] elif ($r|has("f")) then .ft[$r.ta+"|"+($r.nm|tok)] += [{sd:$r.sd, band:$r.f.band, star:$r.f.star, sca_sh:$r.f.sca_sh, sc_efg:$r.f.sc_efg}] elif ($r|has("tk")) then .tl += [$r] else . end) | . as $S | ($S.tl | map(select(.m|test("^KXNBA(PTS|3PT)"))) | group_by([.m,.s]) | map(. as $g | $g[0] as $x | ($x.m|split("-")) as $p | ($p[1][0:7]) as $dc | ("20"+$dc[0:2]+"-"+MO[$dc[2:5]]+"-"+$dc[5:7]) as $D | ($p[2][0:3]) as $kt | (TM[$kt] // $kt) as $et | ($p[2][3:]|gsub("[0-9]+$";"")) as $kp | ((($S.pg[$et] // {}) | to_entries | map(select(.key as $t | $kp | test("^"+$t+"$"))) | .[0]) // null) as $E | ($et+"|"+($E.key // $kp)) as $key | (($E.value // []) | sort_by(.sd)) as $G | ($G|map(select(.sd < $D))) as $H | ($H|.[-20:]) as $H20 | ($H|.[-10:]) as $H10 | ($G|map(select(.sd == $D))|.[0]) as $A | (($S.ft[$key] // []) | map(select(.sd <= $D)) | sort_by(.sd) | .[-1]) as $F | (if ($x.m|startswith("KXNBA3PT")) then "3pt" else "pts" end) as $fam | ($H20|map(if $fam=="3pt" then .m3 else .pts end)) as $V | ($V|mean) as $pm | ($V|sdv) as $ps | {m:$x.m, s:$x.s, D:$D, fam:$fam, prot:$x.prot, th:$x.th, a:$x.a, y:$x.y, ntk:($g|map(.tk)|unique|length), tks:($g|map(.tk)|unique), stake:($g|map(.stake)|add), key:$key, matched:($G|length>0), nm:($G[0].nm // null), n:($H|length), pm:$pm, ps:$ps, min20:($H20|map(.min)|mean), st20:($H20|map(if .st then 1 else 0 end)|mean), fga20:($H20|map(.fga)|mean), sca10:(($H10|map(.sca)|add) as $s | ($H10|map(.npa)|add) as $n | if ($n//0)>0 then $s/$n else null end), band:$F.band, star:$F.star, sc_efg:$F.sc_efg, z:(if $pm==null or $ps==null or ($H|length)<8 then null else ((if $x.s=="yes" then ($pm - $x.th + 0.5) else ($x.th - 0.5 - $pm) end) / ([$ps, 0.3*$pm, 0.3]|max)) end), act:(if $A then {pts:$A.pts, m3:$A.m3, min:$A.min, fga:$A.fga, sca:$A.sca, npa:$A.npa, a3:$A.a3, st:$A.st} else null end)})) | .[]
```

`unplaced423.jsonl` is the same program on `CLA-234_scripts/legs234.jsonl` rows mapped to `{tk:"UNPLACED", m:.tkr, s:.side, a:.ask, bid:.bid, y:.y, th:.k, prot:.prot, stake:0}` (saved as `u_in.jsonl`), keeping `bid` and `game` and dropping the box join.

### 2. Ticket table

```
cat CLA-423_scripts/legs423.jsonl CLA-305_scripts/ticket_legs_rung.jsonl | jq -c -n '<P2>' > CLA-423_scripts/tickets423.jsonl
```

P2: reduce legs into `L[m|s] = {z, band, star, fam, nm, pm, mech}` (mech as defined above, `nobox` when `act` or `min20` is null) and ticket rows into `T[tk]`; per ticket emit `tk, ld, stake, nl, nmiss, pa (product of ask, missing ask = 1), priced (all asks present), npts, miss_pts, miss_3pt, miss_other, misses[]`.

### 3. Ticket counterfactuals (`p_rules_tickets.jsonl`)

For each gate `R`: legs where `R` is true are vetoed. Per ticket: `won` (all legs hit), `kept_all` (all non-vetoed legs hit), `nv` vetoed legs. Expected wins with replacement at hit rate `q`: `kept_all * q^nv` for touched tickets, realised `won` otherwise. P&L on fully priced touched tickets, fees and maker haircut ignored: actual `won * stake / pa - stake`; drop `kept_all * stake / pa_kept - stake`; replace `kept_all * q^nv * stake / pa - stake` (same multiplier assumed, which is optimistic because the replacement pool is thin).

### 4. Forward-tracker threes universe

```
grep '"market":"player_threes"' research/forward_tracker/log.jsonl | jq -c 'select(.tip < "2026-12-27" and .logged_at < .tip and .ask != null) | {leg, ticker, side, threshold, player, team, tip, ask, bid, logged_at}' | jq -s -c 'group_by(.leg) | map(max_by(.logged_at)) | .[]' > .../u3_quotes.jsonl
grep KXNBA3PT research/forward_tracker/results.jsonl | jq -c 'select(.status=="finalized") | {ticker, result}' > .../u3_results.jsonl
```

Join: `y = (result == side)`, slate date = tip minus 8 hours, history key = tracker `team` + name token, threshold falls back to the ticker suffix when null.

## Golden values (for a port)

- `legs423.jsonl`: 2,268 rows; 2,218 matched; 1,878 with a cushion; 1,573 with a box line; 1,925 with a band.
- Placed YES points, cushion under 1.5: n 301, hit 78.4%, ask 84.7c, gap -6.3 +/- 3.2 (21 dates), Brier 0.1693. Cushion 1.5+: n 36, 94.4% vs 91.1c.
- `tickets423.jsonl`: 561 tickets, 10 held to a full win; 337 carry a points or threes leg and 7 of those won; 26 lost only to points/threes legs; 10 lost to exactly one such leg.
- Gate R1a (veto YES points with cushion under 1.5): 188 tickets touched, 0 of them won, 4 would have won with the legs dropped, expected wins 13.48 at q = 0.91 versus 10 realised; priced touched-ticket P&L -$284.09 actual, -$166.80 drop, -$151.07 replace.
