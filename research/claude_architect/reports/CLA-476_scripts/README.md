# CLA-476 scripts: post-mortem of the candidate X handles (MoneyPuck, Evolving Hockey, unverified brands)

Support files for `../cla-476_failure_mode_and_post_mortem_review_candidate_x_handles_for.md`.

- **When and how:** 2026-12-27, 11:14 PM to about 11:40 PM PT, single-line inline `jq`. Python was refused in this runner, so `cla476_nhl_handle_shadow.py` is **unexecuted**.
- **What was not touched:** no database, network call, RFQ, order, daemon or production file.
- **Data window:** placed tickets Dec 3–26 (CLA-457 panel); offered NHL points legs Dec 3–21 plus the Dec 26 holdout (CLA-197); Dabble NHL legs Nov 28–Dec 11 (CLA-055). No result from Dec 27 or later was opened.
- **Path abbreviation:** `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-476_scripts`. The commands below were run with full absolute paths (the runner refuses `cd` plus a redirect).

## Files

| File | Rows | Content |
|---|---|---|
| `nhl_placed_raw.jsonl` | 2,018 | NHL rows of `R/CLA-457_scripts/legs457.jsonl` (placed ticket-legs, Dec 3–26). |
| `mp25.jsonl` | — | MoneyPuck skaters 2025-26 (finished season), situation `all`, from `R/CLA-197_scripts/mp_feat.jsonl`. |
| `g25.jsonl` | — | MoneyPuck goalies 2025-26, situation `all`: games, ice time, xGoals, goals (GSAx = xGoals − goals). |
| `legs476.jsonl` | 2,018 | Placed NHL ticket-legs joined to the CLA-468 goalie rows (`opp_p`, `opp_n1`, `opp_g`), the CLA-068 as-of player row (`c` strictly prior games this season, `mp` prior-season MoneyPuck block with PP TOI) and `mp25`. `nmk` = number of name matches (1 on 1,727 of 1,732 player legs). |
| `f476.jsonl` | 1,727 priced player legs | Leak-free features: `ixg60 fin pts60 toi ppt cppg cppp cspg form gsax opp_p`, `fold` A (Dec 3–15) / B (Dec 16–26). |
| `univ476.jsonl` | 2,356 | Offered KXNHLPTS NO legs: `src` U (Dec 3–21, CLA-197 `nhl_legs`) or H26 (Dec 26 holdout, CLA-197 `nhl_dec26`), joined to prior-season PP TOI and pts/60. |
| `p2_tercile_cells.jsonl` | 11 | Placed unique NO ceilings, feature terciles cut on fold A. |
| `p3_universe_cells.jsonl` | 2 | Offered universe terciles (CLA-197 signed features unsigned). |
| `p4_logit_shift_wf.jsonl` | 11 | Two-fold logit shift on the ask, placed unique NO ceilings. |
| `p5_universe_wf.jsonl` | 4 | Same on the offered universe, ask and mid offsets, plus Dec 26 holdout Brier. |
| `p6_ticket_cf.jsonl` | 14 | Ticket rescues vs the exact random-drop control, before and after current rules. |
| `p7_dabble_nhl.json` | — | Dabble NHL legs by PP and ixG band. |
| `p8_lowixg_passed.json` | — | CLA-197 low-ixG 90c+ NO flag, placed vs offered-not-placed. |
| `multiple_testing_ledger.jsonl` | 7 families, 57 versions | Every tested version. |
| `cla476_nhl_handle_shadow.py` | — | Unexecuted shadow tagger with `--selftest`. |

## Check values

- Join: 1,732 player legs; `nmk` 1 on 1,727, 0 on 5 (all one LAFRENIERE assists ticker); exact same-date as-of row 1,706; MoneyPuck prior season 1,671; opposing starter 1,819, with a MoneyPuck goalie row 1,588.
- Placed NHL unique priced legs: 778, hit 85.7, ask 85.7. NO ceilings 656, hit 86.1, ask 86.0.
- `p4` ppt: bA 0.232 ± 0.159, bB 0.347 ± 0.163; Brier B 0.09298 → 0.09168.
- `p5` ppt on ask: bA 0.178 ± 0.093, bB 0.087 ± 0.170; Dec 26 Brier 0.11696 → 0.11654.
- `p6` HIGSAX after current rules: 11 rescued vs 2.26 random; all 11 tickets dated Dec 3.
- Low-PP KXNHLPTS NO placed: 100 unique legs, 25 misses, ask 86.1, game-clustered gap −11.1 ± 4.6 (41 games).
- Universe PP TOI mean 2.142, SD 1.044 (n 1,751, asks 0.70–0.98).

## Programs

### J1. Join (about 20 s)

```
cat S/mp25.jsonl S/g25.jsonl R/CLA-068_scripts/feat.jsonl R/CLA-468_scripts/nhl468.jsonl S/nhl_placed_raw.jsonl | jq -c -n 'def lw: ascii_downcase | gsub("[^a-z]";""); {"LAK":"LA","SJS":"SJ","TBL":"TB","NJD":"NJ"} as $RK | reduce inputs as $r ({MP:{}, G:{}, F:{}, N:{}, L:[]}; if $r.src=="mp25" then .MP[$r.nm] = $r elif $r.src=="g25" then .G[$r.gnm] = $r elif ($r|has("mp")) then (($r.nm|lw) as $k | .F[$r.T + "|" + $k] += [{d:$r.d, c:$r.c, mp:$r.mp, pos:$r.pos}]) elif ($r|has("g0")) then .N[$r.ticket + "|" + $r.tk] = $r else .L += [$r] end) | . as $S | ($S.F | keys) as $FK | $S.L[] | . as $l | ($S.N[$l.ticket + "|" + $l.tk]) as $n | ($l.tk | split("-")) as $p | (if ($p|length) == 4 and ($p[2]|test("^[A-Z]+[0-9]+$")) and $n.pi != null then ($n.teams[$n.pi]) as $T | (($RK[$T] // $T)|length) as $kl | ($p[2] | sub("[0-9]+$";"") | .[$kl:] | ascii_downcase) as $rest | ($rest[0:1]) as $ini | ($rest[1:]) as $sur | ($FK | map(select(startswith($T + "|") and (.[($T|length)+1:] | startswith($ini) and endswith($sur))))) as $mk | (if ($mk|length) == 1 then ($S.F[$mk[0]] | map(select(.d <= $l.d)) | sort_by(.d) | last) else null end) as $fr | ($mk[0] // "" | split("|") | .[1] // null) as $nm | {pl_T:$T, ini:$ini, sur:$sur, nmk:($mk|length), nm:$nm, ex:($fr.d == $l.d), pos:$fr.pos, c:$fr.c, mp:$fr.mp, m25:(if $nm != null then $S.MP[$nm] else null end), th:($p[3]|tonumber)} else {} end) as $pf | ($n.opp.stn // null | if . == null then null else lw end) as $og | {ticket:$l.ticket, tk:$l.tk, d:$l.d, a:$l.a, y:$l.y, cls:$l.cls, ser:$l.ser, sd:$l.sd, prot:($l.ser|test("PROT")), tag:$l.tag, n:$l.n, st:$l.st, stake:$l.stake, opp_p:$n.opp.p, opp_n1:$n.opp.isn1, opp_g:$n.opp.stn, opp_g25:(if $og != null then $S.G[$og] else null end)} + $pf' > S/legs476.jsonl
```

`c` on the matching row uses only games on strictly earlier dates (CLA-068 contract). For a leg after Dec 22 the latest earlier row is used, so `c` is stale by up to four days but still leak-free. `opp_g` is the **actual** starter (known only after goalie confirmation), so `gsax` is an oracle-at-confirmation feature.

### J2. Features

```
jq -c 'select(.a != null and .nmk == 1) | . as $l | (if .mp != null and .mp.gp > 0 then .mp else null end) as $mp | {tk, ticket, d, a, y, cls, ser, sd, th, nm, pos, prot, tag, fold:(if .d <= "2026-12-15" then "A" else "B" end), ixg60:(if .m25 != null and .m25.toi > 0 and .m25.gp >= 20 then (.m25.ixg / (.m25.toi/3600)) else null end), fin:(if .m25 != null and .m25.gp >= 20 then ((.m25.g - .m25.ixg)/.m25.gp) else null end), pts60:(if $mp != null and $mp.gp >= 20 then ($mp.pts/($mp.toi/3600)) else null end), toi:(if $mp != null and $mp.gp >= 20 then ($mp.toi/$mp.gp/60) else null end), ppt:(if $mp != null and $mp.gp >= 20 then ($mp.pptoi/$mp.gp/60) else null end), cppg:(if .c != null and .c.n >= 5 then (.c.pts/.c.n) else null end), cppp:(if .c != null and .c.n >= 5 then (.c.ppp/.c.n) else null end), cspg:(if .c != null and .c.n >= 5 then (.c.s/.c.n) else null end), form:(if .c != null and .c.n >= 5 and $mp != null and $mp.gp >= 20 then (.c.pts/.c.n - $mp.pts/$mp.gp) else null end), gsax:(if .opp_g25 != null and .opp_g25.gtoi > 36000 then ((.opp_g25.gxg - .opp_g25.gga)/(.opp_g25.gtoi/3600)) else null end), opp_p, opp_n1}' S/legs476.jsonl > S/f476.jsonl
```

### P4. Two-fold logit shift on the ask (placed unique NO ceilings)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit($R): reduce range(0;25) as $it (0; . as $b | ($R | reduce .[] as $r ({g:0,h:0}; (($r.o + $b*$r.z)|sg) as $p | .g += ($r.y - $p)*$r.z | .h += $p*(1-$p)*$r.z*$r.z)) as $s | $b + $s.g/($s.h + 1)); def brier($R;$b): ($R | map(((.o + $b*.z)|sg) as $p | (.y - $p)*(.y - $p)) | add/length); def gse($R;$b): ($R|group_by(.g)|map(map(((.o + $b*.z)|sg) as $p | (.y-$p)*.z)|add)) as $sc | ($R|map(((.o + $b*.z)|sg) as $p | $p*(1-$p)*.z*.z)|add) as $H | (($sc|map(.*.)|add)|sqrt)/$H; map(select(.cls=="PROP_CEILING_NO")) | group_by(.tk) | map(.[0] + {a:(map(.a)|add/length)}) | map(. + {g:(.tk|split("-")|.[1]), o:((if .a > 0.99 then 0.99 else .a end)|lg)}) as $U | ["ixg60","pts60","toi","ppt","cppg","cppp","cspg","form","fin","gsax","opp_p"] | map(. as $f | ($U|map(select(.[$f] != null))) as $X | ($X|map(.[$f])|add/length) as $mu | ($X|map((.[$f]-$mu)*(.[$f]-$mu))|add/length|sqrt) as $sd | ($X|map(. + {z:((.[$f]-$mu)/$sd)})) as $Z | ($Z|map(select(.fold=="A"))) as $A | ($Z|map(select(.fold=="B"))) as $B | fit($A) as $bA | fit($B) as $bB | {f:$f, nA:($A|length), nB:($B|length), bA:($bA*1000|round/1000), seA:(gse($A;$bA)*1000|round/1000), bB:($bB*1000|round/1000), seB:(gse($B;$bB)*1000|round/1000), brB_ask:(brier($B;0)*100000|round/100000), brB_fitA:(brier($B;$bA)*100000|round/100000), brA_ask:(brier($A;0)*100000|round/100000), brA_fitB:(brier($A;$bB)*100000|round/100000)}) | .[]' S/f476.jsonl
```

`gse` is a game-clustered (ticker game code) sandwich standard error. The `+ 1` in the Newton step is a ridge of 1 on the slope.

### U1. Offered-universe join (PP TOI on KXNHLPTS NO legs)

```
cat R/CLA-068_scripts/feat.jsonl R/CLA-197_scripts/nhl_legs.jsonl R/CLA-197_scripts/nhl_dec26.jsonl | jq -c -n 'def lw: ascii_downcase | gsub("[^a-z]";""); {"LA":"LAK","SJ":"SJS","TB":"TBL","NJ":"NJD"} as $KM | reduce inputs as $r ({M:{}, MN:{}, L:[]}; if ($r|has("mp")) then (($r.nm|lw) as $k | if $r.mp != null and .M[$r.T + "|" + $k] == null then .M[$r.T + "|" + $k] = $r.mp | .MN[$k] = ((.MN[$k] // []) + [$r.T] | unique) else . end) else .L += [$r] end) | . as $S | $S.L[] | select(.sd == "no" and .y != null and .ask != null) | (if has("k") then "U" else "H26" end) as $src | (if $src == "U" then (($KM[.tm] // .tm) + "|" + .nm) else (if ($S.MN[.nm]|length) == 1 then ($S.MN[.nm][0] + "|" + .nm) else null end) end) as $key | (if $key != null then $S.M[$key] else null end) as $mp | {src:$src, k:(.k // (.leg|split(":")|.[0])), d:(.d // "2026-12-26"), ask, mid:(.mid // ((.ask + .bid)/2)), y, th, nm, ppt:(if $mp != null and $mp.gp >= 20 then ($mp.pptoi/$mp.gp/60) else null end), pts60:(if $mp != null and $mp.gp >= 20 then ($mp.pts/($mp.toi/3600)) else null end)}' > S/univ476.jsonl
```

P5 is P4 with `o` built from the ask or the mid, the filter `.ask >= 0.70 and .ask <= 0.98`, the z-score taken on folds A+B only, and a third fold H = `src == "H26"` scored with the slope fitted on A+B.

### P6. Ticket rescue vs exact random-drop control

```
cat S/f476.jsonl R/CLA-457_scripts/tk457.jsonl | jq -c -n 'def lC($n;$k): ((($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma)); def rnd($n;$m;$k): if $m > 0 and $k >= $m and $k <= $n then ((lC($n-$m;$k-$m) - lC($n;$k))|exp) else 0 end; reduce inputs as $r ({F:{}, T:[]}; if ($r|has("legs")) then .T += [$r] else .F[$r.tk] = $r end) | . as $S | def flag($nm; $x): if $x == null then false elif $nm == "LOWPP" then ($x.cls=="PROP_CEILING_NO" and $x.ppt != null and $x.ppt < 1.912) elif $nm == "HIPP" then ($x.cls=="PROP_CEILING_NO" and $x.ppt != null and $x.ppt >= 2.901) elif $nm == "HIIXG" then ($x.cls=="PROP_CEILING_NO" and $x.ixg60 != null and $x.ixg60 >= 0.988) elif $nm == "LOWPTS60" then ($x.cls=="PROP_CEILING_NO" and $x.pts60 != null and $x.pts60 < 1.781) elif $nm == "HIGSAX" then ($x.cls=="PROP_CEILING_NO" and $x.gsax != null and $x.gsax >= 0.071) elif $nm == "OPP_UNSURE" then ($x.cls=="PROP_CEILING_NO" and $x.opp_p != null and $x.opp_p < 0.507) elif $nm == "AST_NO" then ($x.cls=="PROP_CEILING_NO" and $x.ser=="KXNHLAST") else false end; ($S.T | map(select(any(.legs[]; .sport=="nhl")))) as $NT | [false, true] | map(. as $cur | ["LOWPP","HIPP","HIIXG","LOWPTS60","HIGSAX","OPP_UNSURE","AST_NO"] | map(. as $fl | ($NT | map(. as $t | ($t.legs | map(select(($cur|not) or ((.f // [] | index("PROT_LT96")) == null and .cls != "STD_PROP_YES" and .sport != "ncaab")))) as $L | ($L|length) as $n | ($L|map(select(.y==0))|length) as $m | ($L | map(select(.sport=="nhl" and flag($fl; $S.F[.tk])))) as $V | ($V|length) as $k | ($V|map(select(.y==0))|length) as $mv | {n:$n, m:$m, k:$k, mv:$mv, resc:(if $m > 0 and $mv == $m then 1 else 0 end), rnd:rnd($n;$m;$k), pw:($V|map(select(.y==1))|length), lostx:($V|map(select(.y==1 and .a != null))|map(1/.a|log)|add // 0)})) as $R | {cur:$cur, flag:$fl, tickets:($R|length), won_base:($R|map(select(.m==0))|length), flagged_tk:($R|map(select(.k>0))|length), legs_flagged:($R|map(.k)|add), misses_flagged:($R|map(.mv)|add), misses_all:($R|map(.m)|add), rescued:($R|map(.resc)|add), random_exp:(($R|map(.rnd)|add)*100|round/100), passed_winners:($R|map(.pw)|add), median_lost_mult:(($R|map(select(.k>0))|map(.lostx|exp)|sort) as $q | if ($q|length)>0 then ($q[($q|length)/2|floor]*100|round/100) else null end)})) | flatten | .[]' > S/p6_ticket_cf.jsonl
```

`cur = true` removes legs that today's research rules already cut (PROT YES under 96c, standard YES props, NCAAB) before counting misses. Tickets reuse legs, so ticket rescues are correlated and the random-drop expectation is a per-ticket mean, not a test. Read rescues together with unique-leg cells.

### P7, P8 and the descriptive cuts

The Dabble pass (P7) joins `R/CLA-055_scripts/legs_graded.jsonl` NHL rows (unique by `key`, rows with Dabble no-vig `q`) to the prior-season PP TOI by letters-only name; gap = hit − q, binomial SE. P8 uses the CLA-197 cut (`ixg60 < 0.591`, NO, ask 0.90–0.98, width < 0.05) on `nhl_legs` + `nhl_dec26`, split by whether the ticker appears in `legs476.jsonl`. Both bodies are in the session transcript; they follow the same shape as P6 (one `reduce inputs` dispatch, then `cell`).

## Traps met

- `{f:$f, c1, c2}` in jq reads `.c1` from the current input (a string here) and fails; write `c1:$c1`.
- Inside `["lo","mid","hi"] | map(. as $b | map(select(…)))` the inner `map` runs on the string; bind the group first (`. as $G`).
- The CLA-468 `nhl468.jsonl` rows carry `opp.stn`, the **actual** starter. Treat any feature built on it as known only after goalie confirmation.
- `p_engine` on placed NHL NO ceilings is the ask minus about one point in every PP band, so it carries no selection signal of its own.
