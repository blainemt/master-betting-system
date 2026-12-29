# CLA-399 scripts: follow-through on CLA-360 (live RFQ multiplier experiments)

Worker 8, Dec 27, 2026, from about 9:11 PM PT. Every number in the report came from one-line inline `jq` programs. `python3` was refused in this session, so `cla399_rules.py` is a reference port that has **not been executed**. I opened no database, sent no RFQ and placed no order. I read no outcome for any game on or after Dec 27: Dec 27 tickets and pools contribute **quotes only**.

## Inputs (all read-only)

| File | Use |
|---|---|
| `../CLA-360_scripts/marginal_blocks.jsonl` | 62 ladder steps (61 with du > 0.05): credit LODO, dominated or inefficient steps |
| `../CLA-360_scripts/ladder_legs_graded.jsonl` | 1,956 graded ladder legs, Dec 23–26: tier and *PROT core/extension split |
| `../CLA-360_scripts/tix_raw.jsonl`, `tix_feat.jsonl` | Placed tickets with leg quotes and fills: Dec 27 compliance audit, fill against legs per game |
| `../CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows (Sep 23 – Dec 26): *PROT bands, same-game residual covariance |
| `data/prewarm_pool/pool_20261227T*.json` | 52 pool snapshots, 08:05–20:56 PT Dec 27 (quotes only): intraday rung feasibility |

## Outputs

| File | What |
|---|---|
| `intraday_feasibility.jsonl` | One row per Dec 27 pool snapshot: pregame leg count, games, anchors, sub-96c *PROT count, and for S90/S85/R85 rule sets under the CLA-360 caps (`c360`: 4 player + 2 game-level per game, no NHL cap) and the 3-per-game cap (`c3`: total 3 per game, NHL 2): max reachable predicted fill, 100x/250x (c360) and 100x/25x (c3) builds |
| `ledger.jsonl` | Multiple-testing ledger rows for this brief |
| `cla399_rules.py` | Unexecuted Python port of the v2 rules |

## Shared definitions (pasted inline into each program)

```
def qp($u): if $u <= 3.0 then $u elif $u <= 5.70 then 3.0 + 0.90*($u - 3.0) elif $u <= 6.91 then 5.43 + 0.73*($u - 5.70) elif $u <= 8.01 then 6.3133 + 0.53*($u - 6.91) else 6.8963 + 0.42*($u - 8.01) end;
def ph: (if (.side_bid != null and .side_bid > 0) then ((.side_ask + .side_bid)/2) else (.side_ask - 0.01) end) as $m | (if (.protected and .side == "yes" and .side_ask < 0.96) then ([$m, (.side_ask - 0.04)]|min) else $m end);
```

Pool leg filter (R1, R2, R5, R5b, R3 *PROT requirement): sport in NBA/NFL/NHL/NCAAF/MLB; `phase == "pregame"` and start at least 1,800 s after `generated_pt`; bid ≥ 0.30, width ≤ 0.05, ask < 0.99; no player NO legs (they go to the NO-ceiling lint); no non-protected player YES. The greedy build adds legs in rank order under one-leg-per-unit and the per-game caps until `qp(u) ≥ ln T`.

## Programs (as run; one line each, wrapped here)

**Q1. *PROT YES by ask band** (`tl.jsonl`, unique `m:s`, dates before Dec 27; SE clustered by date)
```
jq -s -c 'map(select(.a != null and .a > 0 and .a < 1 and (.m|test("PROT-")) and .s == "yes" and .y != null and .d < "2026-12-27")) | group_by(.m + ":" + .s) | map(.[0]) | map(. + {band: (if .a < 0.85 then "a<85" elif .a < 0.90 then "b85-90" elif .a < 0.93 then "c90-93" elif .a < 0.96 then "d93-96" else "e96+" end)}) | group_by(.band) | map(. as $g | ($g|length) as $n | ($g|map(.y)|add/$n) as $h | ($g|map(.a)|add/$n) as $a | ($g | group_by(.d) | map({k: length, r: (map(.y - .a)|add)})) as $cl | ((($cl|map(.r*.r)|add) / ($n*$n)) | sqrt) as $se | {band: .[0].band, n: $n, dates: ($cl|length), ask: ($a*1000|round/10), hit: ($h*1000|round/10), diff_pp: (($h-$a)*1000|round/10), se_pp: ($se*1000|round/10), z: ((($h-$a)/$se)*100|round/100), brier_ask: (($g|map((.y-.a)*(.y-.a))|add/$n)*10000|round/10000), p_allhit_at_ask: ($g|map(.a|log)|add|exp*10000|round/10000), first: ($g|map(.d)|min), last: ($g|map(.d)|max)})' tl.jsonl
```

**Q2. Credit buckets, leave one date out** (`marginal_blocks.jsonl`)
```
jq -s -c 'def bk: if .post_hi < 300 then "1_lt300" elif .post_hi < 1000 then "2_300_1k" elif .post_hi < 3000 then "3_1k_3k" else "4_gt3k" end; map(select(.credit != null and (.w|test("LATE|BOWL")|not))) | map(. + {b: bk}) | group_by(.b) | map(. as $g | {b: .[0].b, steps: length, pooled: (((map(.dq)|add)/(map(.du)|add))*100|round), lodo: ([$g|map(.d)|unique[] as $dd | ($g|map(select(.d != $dd))) as $r | select(($r|length)>0) | {out: $dd, c: ((($r|map(.dq)|add)/($r|map(.du)|add))*100|round)}]), by_date: ($g|group_by(.d)|map({d: .[0].d, n: length, c: (((map(.dq)|add)/(map(.du)|add))*100|round)})), median_step: (map(.credit)|sort|.[(length/2|floor)])})' marginal_blocks.jsonl
```

**Q3. Dominated and cap-bound steps**
```
jq -s -c 'map(select(.w|test("LATE|BOWL")|not)) | map(. + {dom: (.fill_hi < 1.10*.fill_lo), cap: (.post_hi > 3*.fill_hi)}) | {all: length, dom: (map(select(.dom))|length), cap: (map(select(.cap))|length), both: (map(select(.dom and .cap))|length), cap_not_dom: (map(select(.cap and (.dom|not)))|map({to, post_hi, fill_lo, fill_hi, dq, ds, dlnEV})), dom_rows: (map(select(.dom))|map({d, to, dn, post_hi, fill_lo, fill_hi, ds, dlnEV, cap})), dlnEV_dom: (map(select(.dom))|map(.dlnEV)|add/length), dlnEV_ok: (map(select(.dom|not))|map(.dlnEV)|add/length)}' marginal_blocks.jsonl
```

**Q4. Step efficiency ds/dq**
```
jq -s -c 'map(select((.w|test("LATE|BOWL")|not) and .du > 0.05)) | map(. + {eff: (if .dq > 0.01 then (.ds/.dq) else 99 end), cap: (.post_hi > 3*.fill_hi), dom: (.fill_hi < 1.10*.fill_lo)}) | {n: length, quart: (map(.eff)|sort|[.[length/4|floor], .[length/2|floor], .[3*length/4|floor]] | map(.*100|round/100)), bands: (group_by(if .eff <= 1.5 then "a<=1.5" elif .eff <= 2.0 then "b1.5-2" elif .eff <= 3.0 then "c2-3" else "d>3" end) | map({b: (.[0].eff | if . <= 1.5 then "a<=1.5" elif . <= 2.0 then "b1.5-2" elif . <= 3.0 then "c2-3" else "d>3" end), n: length, cap: (map(select(.cap))|length), dom: (map(select(.dom))|length), mean_dlnEV: (map(.dlnEV)|add/length*100|round/100), legs_added: (map(.dn)|add)}))}' marginal_blocks.jsonl
```

**Q5. Tier 3+ (wave-clustered) and *PROT core/extension by the 96c split** (`ladder_legs_graded.jsonl`)
```
jq -s -c 'map(select(.y != null)) | {tiers: (group_by(.tier >= 3) | map(. as $g | {t3: (.[0].tier >= 3), n: length, waves: ($g|map(.d+.w)|unique|length), hit_minus_p: ((map(.y - .p)|add/length)*1000|round/10), se_wave_pp: ((($g|group_by(.d+.w)|map((map(.y - .p)|add)) | map(.*.) | add | sqrt) / ($g|length)) * 1000 | round/10), by_wave: ($g|group_by(.d+.w)|map({w: (.[0].d[5:]+"_"+.[0].w), n: length, dp: ((map(.y - .p)|add/length)*1000|round/10)}) | sort_by(-.n) | .[0:8])})), prot_ext: (map(select(.pr and .sd == "yes" and .tier >= 1)) | . as $g | {n: length, waves: ($g|map(.d+.w)|unique|length), ask: (map(.a)|add/length*1000|round/10), hit: (map(.y)|add/length*1000|round/10), sub96: (map(select(.a < 0.96))|length), hit_sub96: ((map(select(.a < 0.96)|.y)|add) / (map(select(.a < 0.96))|length) * 1000|round/10), ask_sub96: ((map(select(.a < 0.96)|.a)|add) / (map(select(.a < 0.96))|length) * 1000|round/10), n96: (map(select(.a >= 0.96))|length), hit96: (map(select(.a >= 0.96)|.y)|add)}), prot_core: (map(select(.pr and .sd == "yes" and .tier == 0)) | {n: length, sub96: (map(select(.a < 0.96))|length), hit_sub96: ((map(select(.a < 0.96)|.y)|add) / (map(select(.a < 0.96))|length) * 1000|round/10), ask_sub96: ((map(select(.a < 0.96)|.a)|add) / (map(select(.a < 0.96))|length) * 1000|round/10), n96: (map(select(.a >= 0.96))|length), hit96: (map(select(.a >= 0.96)|.y)|add)})}' ladder_legs_graded.jsonl
```

**Q6. Same-game residual covariance** (`tl.jsonl`, unique legs Dec 1–26, ask 0.5–1, r = y − ask). Same-game sum per game = ((Σr)² − Σr²)/2; cross-game sum per date = ((Σ_date r)² − Σ_games (Σ_game r)²)/2. Date-clustered SE:
```
jq -s -c 'map(select(.a != null and .a > 0.5 and .a < 1 and .y != null and .d >= "2026-12-01" and .d < "2026-12-27" and .g != null)) | group_by(.m + ":" + .s) | map(.[0] | . + {r: (.y - .a)}) | group_by(.d) | map(. as $D | ($D|group_by(.g)|map({n: length, s: (map(.r)|add), q: (map(.r*.r)|add)})) as $G | {d: .[0].d, n: ($D|length), ss: ($G|map((.s*.s - .q)/2)|add), sp: ($G|map(.n*(.n-1)/2)|add), vq: (($D|map(.r*.r)|add)/($D|length))}) | map(select(.sp > 0)) | (map(.ss)|add) as $T | (map(.sp)|add) as $P | ($T/$P) as $c | {cov: ($c*10000|round/10000), se_date: (((map((.ss - $c*.sp) * (.ss - $c*.sp))|add)|sqrt)/$P*10000|round/10000), mean_var: ((map(.vq*.n)|add)/(map(.n)|add)*10000|round/10000), corr_approx: ($c/((map(.vq*.n)|add)/(map(.n)|add))*1000|round/1000)}' tl.jsonl
```
(The by-sport and cross-game version adds per-date `cross_sum = ((ΣD r)² − Σ_G s²)/2` and `cross_pairs`; values in the report §5.1.)

**Q7. Fill residual against legs per game, within date, controlling for u** (`tix_feat.jsonl`; pregame, no LATE/BOWL, 1 < u < 8). Residual `r = q − qp(u)`; demean r, legs per game and u within date; two-regressor OLS by the 2×2 normal equations; HC0 and date-clustered SE. Result `b_lpg = −0.012` (SE 0.006 HC0, 0.005 date).

**Q8. Intraday feasibility** (writes `intraday_feasibility.jsonl`). Body as run: the shared defs, then
```
def isp: (.player != null and .player != ""); def build($rows; $T; $capP; $capG; $capTot; $nhl): reduce $rows[] as $r ({pick: 0, units: {}, gp: {}, gg: {}, u: 0, s: 0, xm: 0, done: false}; if .done then . else ($r.game_key) as $g | ($r|isp) as $isp | if (.units[$r.unit] // false) then . elif ($isp and ((.gp[$g] // 0) >= $capP)) then . elif (($isp|not) and ((.gg[$g] // 0) >= $capG)) then . elif (((.gp[$g] // 0) + (.gg[$g] // 0)) >= (if $r.sp == "NHL" then $nhl else $capTot end)) then . else .pick += 1 | .units[$r.unit] = true | (if $isp then .gp[$g] = ((.gp[$g] // 0) + 1) else .gg[$g] = ((.gg[$g] // 0) + 1) end) | .u += (0 - ($r.side_ask|log)) | .s += (0 - ($r.p|log)) | .xm += (1 - $r.p) | (if qp(.u) >= ($T|log) then .done = true else . end) end end) | {ok: .done, n: .pick, x: (qp(.u)|exp|round), sv: ((0 - .s)|exp*100000|round/1000), xm: (.xm*10|round/10), ev: ((qp(.u) - .s)|exp*100|round/100)}; (.generated_pt) as $gen | (($gen[0:19]+"Z"|fromdateiso8601) + 28800) as $t0 | [.legs[] | select(.side_ask != null and .side_ask > 0 and .side_ask < 1) | . + {p: ph, sp: (.sport|ascii_upcase)} | select(.sp as $s | ["NBA","NFL","NHL","NCAAF","MLB"] | index($s)) | select(.phase == "pregame" and .start_utc != null and (((.start_utc[0:19]+"Z"|fromdateiso8601) - $t0) >= 1800)) | select(.side_bid != null and .side_bid >= 0.30 and (.side_ask - .side_bid) <= 0.05 and .side_ask < 0.99) | select((isp and .side == "no")|not) | select((isp and .side == "yes" and (.protected|not))|not) | . + {kappa: ((.side_ask|log)/(.p|log)), anchor: (.protected and .side == "yes" and .side_ask >= 0.96), sub96: (.protected and .side == "yes" and .side_ask < 0.96), unit: (if isp then .game_key + ":" + .player else .game_key + ":" + (.leg_type // "") + ":" + (.team // .side) end)}] as $L | def rows($F; $rx): [$L[] | select(.p >= $F and ((.sub96|not) or $rx))] | sort_by([(if .anchor then 0 else 1 end), (0 - .kappa), (0 - .p)]); {t: $gen[0:16], pre: ($L|length), games: ($L|map(.game_key)|unique|length), sports: ($L|group_by(.sp)|map({(.[0].sp): length})|add), anchors: ($L|map(select(.anchor))|length), sub96: ($L|map(select(.sub96))|length), res: [ ["S90", 0.90, false], ["S85", 0.85, false], ["R85", 0.85, true] ] | map(. as $rs | rows($rs[1]; $rs[2]) as $R | {rs: $rs[0], elig: ($R|length), c360: {max: build($R; 1e15; 4; 2; 99; 99).x, r100: build($R; 100; 4; 2; 99; 99), r250: build($R; 250; 4; 2; 99; 99)}, c3: {max: build($R; 1e15; 3; 2; 3; 2).x, r100: build($R; 100; 3; 2; 3; 2), r25: build($R; 25; 3; 2; 3; 2)}})}
```
run as `cat data/prewarm_pool/pool_20261227T*.json | jq -c '<body>' > intraday_feasibility.jsonl`.

**Q9. Worked builds, recommended caps C6** (4 player + 2 game-level, total 6 per game, NHL 2): same body with `build(rows; T; 4; 2; 6; 2)` and the picked rows kept, on `pool_20261227T0922.json`. Q9b compares "anchors first" with "kappa only" ordering and scores survival twice: at p_hit (mid) and with *PROT 96c+ anchors at their ask.

**Q10. Dec 27 placed-ticket compliance and band-adjusted survival** (`tix_raw.jsonl`, `d == "2026-12-27"`, quotes only). Per ticket: counts of sub-96c *PROT YES, p_hit < 0.90, p_hit < 0.85, bid < 0.30, width > 5c, ask ≥ 99c, in-play, NCAAB, max legs per game, games with more than 3 legs, legs passing the S90 leg rules. Band-adjusted p for sub-96c *PROT YES = ask − (0.102 if ask < 0.85, 0.035 if < 0.90, 0.048 if < 0.93, else 0.093) from Q1.

## Check values (for the port's unit tests)

- Q1 96c+ band: n 91, 5 dates, 91 of 91 hit, mean ask 97.4, P(all hit at ask) 0.094.
- Q2 pooled credit 90 / 73 / 61 / 27; LODO ranges 85–92 / 71–76 / 53–68 / 23–42.
- Q4: 11 steps with ds/dq > 3, all 11 cap-bound (posted > 3 × fill).
- Q5 *PROT extension sub-96c: n 227, hit 82.4, ask 89.4; 96c+ extension 17 of 17, core 92 of 92.
- Q6: cov 0.0024, SE 0.0008, corr about 0.021.
- Q8, 11:57 pool: S90 max 27x (c360) / 12x (c3); S85 90x / 38x; R85 726x / 46x.
- Q9, 09:22 pool: S85 C6 100x = 81 legs, 30 games, posted 122, predicted fill 102, survival 0.278% at mid.
