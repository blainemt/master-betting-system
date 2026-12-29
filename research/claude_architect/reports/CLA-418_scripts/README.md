# CLA-418 scripts: failure-mode and post-mortem review, contested vs uncontested rebound share (NBA-02)

Research and shadow only. Everything here reads JSON extracts already on disk (read-only `jq`), and writes only into this folder. No SQLite file, parquet file or network source was opened. `data/real_kalshi_combos.jsonl` was read with `grep … | jq` for stake, posted multiple, max payout, tag and the Protected Picks flag only.

**Holdout guard:** a ticket is kept only if every leg's ticker date token is 2026-12-26 or earlier and no leg is `unfinalized`. The date is parsed from the ticker (`-26DEC26…`), not from `slate_date`. Nothing dated 2026-12-27 or later was opened.

`python3` was refused in this worker session (`python3 -c "print(1)"` → "requires approval"), so every number comes from single-line inline `jq` programs. They are reproduced below exactly as executed. `R = research/claude_architect/reports`, `OUT = R/CLA-418_scripts`. Shell variables are refused in the worker, so type the paths out.

## Files

| File | Rows | Content |
|---|---:|---|
| `tickets418.jsonl` | 566 | Kalshi tickets from `CLA-295_scripts/full_audit_graded.jsonl` that pass the holdout guard: misses, voids, won, rebound legs, rebound misses |
| `stake_map.jsonl` | 561 | Stake per ticket id from `CLA-305_scripts/ticket_legs_rung.jsonl` |
| `tickets418s.jsonl` | 566 | `tickets418` + stake |
| `pay_map.jsonl`, `tickets418p.jsonl` | - / 566 | Max payout and tag from `real_kalshi_combos.jsonl` settlement and legacy rows |
| `fill_map.jsonl` | 110 | `combo_fill` rows: posted multiple, ask joint, `protected_picks` flag, slate |
| `tl418.jsonl` | 3,065 | One row per placed rebounds ticket-leg with ticket context and as-of features (`src` = `box` 1,570 / `tgt` 415 / `fwd26` 685 / `none` 395) |
| `tl418m.jsonl` | 3,065 | `tl418` + tag + posted multiple (2,285 rows / 225 tickets have a multiple) |
| `mech418.jsonl` | 840 | Unique box-matched placed legs joined to the game's rebound-context counts (`dc` paint + blocked defensive, `dl` three + long-two defensive, `oreb`) |
| `cf_rules.jsonl` | 11 | Two-sided counterfactual per rule (leg and ticket level) |
| `shadow_cla418_postmortem_legs.jsonl` | 1,421 | Schema `cla418.nba02.postmortem.v1`, one row per unique placed (market, side), inert |
| `shadow_cla418_postmortem_tickets.jsonl` | 317 | Schema `cla418.nba02.ticket_postmortem.v1`, one row per ticket with a rebounds leg, inert |

Feature sources (all strictly before the leg date): `CLA-229_scripts/stage_b_asof.jsonl` (`tg == 0` history rows carry the as-of features and the game's own box line in `act`; `tg == 1` target rows cover Dec 22, 23, 25 legs without box), `CLA-324_scripts/fwd_dec26_reb.jsonl` (Dec 26 legs, features from games through Dec 25), `CLA-229_scripts/stage_a_pg.jsonl` (in-game rebound context), `CLA-229_scripts/legs229.jsonl` (tracked universe), `CLA-055_scripts/legs_graded.jsonl` (Dabble).

Feature definitions (frozen in CLA-139 / CLA-229; not re-tuned here):

- `csh` = (all offensive rebounds + defensive rebounds off paint or blocked misses) / all rebounds, player's earlier games.
- `cz` = `((cl + 40 * m_csh) / (n + 40) - m_csh) * 10`, shrunk deviation from the position mean.
- `CTW_HI` = `gms >= 8 and cz >= 0.156`; `CTW_LO` = `gms >= 8 and cz < -0.231`; guard version adds `pos == "G"`.
- `OPP_CRASH` = opponent offensive-rebound rate `opp_orb >= 0.2936`.
- `cushion` (crude, this brief) = `pmin * r36 / 36 / rung` with `pmin` the as-of mean minutes and `r36` the as-of rebounds per 36.

## Programs (as executed, one line each)

### 1. Ticket table

```
jq -c 'def dt: (split("-") | .[1] // "") as $s | ($s | capture("^(?<y>[0-9]{2})(?<mo>[A-Z]{3})(?<d>[0-9]{2})")?) as $c | if $c == null then null else ("20" + $c.y + "-" + ({"SEP":"09","OCT":"10","NOV":"11","DEC":"12","JAN":"01"}[$c.mo]) + "-" + $c.d) end; select(.kind == "kalshi") | . as $T | [.legs[] | . + {ld: (.t | dt)}] as $L | ($L | map(.ld) | map(select(. != null)) | max) as $mx | select($mx != null and $mx <= "2026-12-26") | select(all($L[]; .o != "unfinalized")) | ($L | map(select(.o == "miss"))) as $M | {tk: .ticket, sd: .slate_date, ld: $mx, stake: .stake_usd, n: ($L | length), nmiss: ($M | length), nvoid: ($L | map(select(.o == "void")) | length), won: (($M | length) == 0), prot_on: .prot, nreb: ($L | map(select(.t | test("^KXNBAREB"))) | length), nreb_miss: ($M | map(select(.t | test("^KXNBAREB"))) | length), miss_cls: ($M | map(.sp + "|" + (.cls // "x") + "|" + .sd)), reb: ($L | map(select(.t | test("^KXNBAREB"))) | map({t, sd, cls, a, m, o, ld, rung}))}' R/CLA-295_scripts/full_audit_graded.jsonl > OUT/tickets418.jsonl
```

`stake_usd` is 0 for every row of the audit file, so stake comes from the ticket-leg file:

```
jq -s -c 'group_by(.tk) | map({tk: .[0].tk, stake: .[0].stake, wv: .[0].wv}) | .[]' R/CLA-305_scripts/ticket_legs_rung.jsonl > OUT/stake_map.jsonl
cat OUT/stake_map.jsonl OUT/tickets418.jsonl | jq -n -c 'reduce inputs as $r ({s: {}, t: []}; if ($r | has("wv")) then .s[$r.tk] = $r.stake else .t += [$r] end) | .s as $S | .t[] | . + {stake: ($S[(.tk | split("-") | .[1])] // null)}' > OUT/tickets418s.jsonl
```

Payout, tag, posted multiple, Protected Picks flag:

```
jq -c 'select((.event == "settlement" and .max_payout != null) or (.event == null and .tag != null)) | {k: ((.ticker // "") | tostring | split("-") | .[1] // null), mp: .max_payout, st: .stake, tag, ev: (.event // "row")}' data/real_kalshi_combos.jsonl > OUT/pay_map.jsonl
grep -h "combo_fill" data/real_kalshi_combos.jsonl | jq -c 'select(.event == "combo_fill") | {k: ((.mve // .ticker // "") | split("-") | .[1] // null), tag, mult: .posted_mult, aj: .ask_joint, pp: .protected_picks, ppn: .protected_picks_count, sd: .slate_date}' > OUT/fill_map.jsonl
```

(The `fill_map` pass prints five "split input" errors for rows whose `mve` is not a string; those rows are skipped. 110 rows written.)

```
cat OUT/pay_map.jsonl OUT/tickets418s.jsonl | jq -n -c 'reduce inputs as $r ({p: {}, g: {}, t: []}; if ($r | has("ev")) then (if ($r.k != null and $r.mp != null) then .p[$r.k] = $r.mp else . end) | (if ($r.k != null and $r.tag != null) then .g[$r.k] = $r.tag else . end) else .t += [$r] end) | .p as $P | .g as $G | .t[] | . + {mp: $P[.tk | split("-") | .[1]], tag: $G[.tk | split("-") | .[1]]}' > OUT/tickets418p.jsonl
```

### 2. Placed rebounds ticket-legs with as-of features

```
cat R/CLA-229_scripts/stage_b_asof.jsonl R/CLA-324_scripts/fwd_dec26_reb.jsonl OUT/tickets418s.jsonl | jq -n -c 'def kt: {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"} as $M | ($M[.] // .); def clean: (explode | map(select(. != 39 and . != 8217 and . != 46)) | implode) | ascii_downcase; def sfx: map(select(length > 0)) | map(select(. != "jr" and . != "sr" and . != "ii" and . != "iii" and . != "iv")); def kpfx($t): (clean | split(" ") | sfx) as $k | (($t | kt) + ((($k[0] | .[0:1]) + ($k[1:] | join(""))) | ascii_upcase | gsub("[^A-Z]"; ""))); def strip: explode | reverse | until(length == 0 or (.[0] < 48 or .[0] > 57); .[1:]) | reverse | implode; reduce inputs as $r ({b: {}, g: {}, f: {}, t: []}; if ($r | has("slate")) then ($r.slate + "|" + ($r.nm | kpfx($r.t))) as $k | (if $r.tg == 0 then .b[$k] = (if .b[$k] == null then $r else "AMB" end) else .g[$k] = (if .g[$k] == null then $r else "AMB" end) end) elif ($r | has("copies")) then .f[$r.m | split("-") | (.[1][0:7] + "|" + (.[2] | strip))] = $r else .t += [$r] end) | .b as $B | .g as $G | .f as $F | .t[] | . as $T | .reb[] | (.t | split("-")) as $s | ($s[2] | strip) as $p | ($B[.ld + "|" + $p]) as $b0 | (if $b0 == "AMB" then null else $b0 end) as $b | ($G[.ld + "|" + $p]) as $g0 | (if $g0 == "AMB" then null else $g0 end) as $g | ($F[($s[1][0:7]) + "|" + $p]) as $f | ($b // $g // $f // {}) as $x | {tk: $T.tk, won: $T.won, nmiss: $T.nmiss, nrebm: $T.nreb_miss, stake: $T.stake, n: $T.n, t, mk: (($s[0] | sub("PROT"; "")) + "-" + $s[1] + "-" + $s[2] + "-" + ($s[3] // "")), gk: $s[1], pk: $p, ld, side: .sd, cls, a, m, o, rung: (($s[3] // "x") | tonumber? // null), src: (if $b != null then "box" elif $g != null then "tgt" elif $f != null then "fwd26" elif ($b0 == "AMB" or $g0 == "AMB") then "amb" else "none" end), nm: $x.nm, pos: $x.pos, gms: $x.gms, cz: $x.cz, csh: $x.csh, oz: $x.oz, pmin: $x.pmin, r36: $x.r36, opp_orb: $x.opp_orb, act: $x.act}' > OUT/tl418.jsonl
```

Multiples onto the legs:

```
cat OUT/fill_map.jsonl OUT/tickets418p.jsonl OUT/tl418.jsonl | jq -n -c 'reduce inputs as $r ({f: {}, p: {}, l: []}; if ($r | has("aj")) then (if ($r.k != null and $r.mult != null) then .f[$r.k] = $r.mult else . end) elif ($r | has("reb")) then .p[$r.tk] = ($r | {mp, stake, tag}) else .l += [$r] end) | .f as $F | .p as $P | .l[] | ($P[.tk]) as $t | (.tk | split("-") | .[1]) as $k | . + {tag: $t.tag, mult: ($F[$k] // (if ($t.mp != null and $t.stake > 0) then ($t.mp / $t.stake) else null end))}' > OUT/tl418m.jsonl
```

### 3. Unique-leg cells (class × price band) and flag contrasts

Unique legs = `group_by(.mk + "|" + .side)` over non-void rows with an ask; `y` = 1 if hit; `a` = mean ask over copies; clusters = game (`gk`). Contrast program (report §4.2):

```
jq -s -c 'def dck(fl): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | if ($n1 < 3 or $n0 < 3) then {n1: $n1, n0: $n0} else ((map(select(fl)) | map(.y - .a) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(.y - .a) | add) / $n0) as $m0 | (group_by(.gk) | map(map(if fl then ((.y - .a) - $m1) / $n1 else (0 - ((.y - .a) - $m0) / $n0) end) | add)) as $d | ($d | length) as $C | {n1: $n1, hit1: ((map(select(fl)) | map(.y) | add / $n1) * 1000 | round / 1000), d1: ($m1 * 1000 | round / 1000), n0: $n0, d0: ($m0 * 1000 | round / 1000), diff: (($m1 - $m0) * 1000 | round / 1000), se: ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) * 1000 | round / 1000)} end; map(select(.o != "void" and .a != null)) | group_by(.mk + "|" + .side) | map(.[0] + {a: (map(.a) | add / length), y: (if .[0].o == "hit" then 1 else 0 end), copies: length}) | map(select(.gms != null and .gms >= 8 and .cz != null)) | group_by(.cls) | map({c: .[0].cls, n: length, CTW_HI: dck(.cz >= 0.156), CTW_LO: dck(.cz < -0.231), G_CTW_HI: dck(.pos == "G" and .cz >= 0.156), BIG_CTW_HI: dck(.pos != "G" and .cz >= 0.156), OPP_CRASH: dck(.opp_orb != null and .opp_orb >= 0.2936), hi90_CTW_HI: (map(select(.a >= 0.90)) | dck(.cz >= 0.156)), hi90_G_CTW_HI: (map(select(.a >= 0.90)) | dck(.pos == "G" and .cz >= 0.156)), hi90_OPP: (map(select(.a >= 0.90)) | dck(.opp_orb != null and .opp_orb >= 0.2936))}) | .[]' OUT/tl418.jsonl
```

### 4. Two-sided counterfactual (report §5) → `cf_rules.jsonl`

```
jq -s -c 'def fl($r): if $r == "NOCEIL" then .cls == "prop_no_ceiling" elif $r == "PROT_LT96" then (.cls == "prot_floor_yes" and .a != null and .a < 0.96) elif $r == "STD_YES" then .cls == "std_prop_yes" elif $r == "SO_ALL" then (.cls == "prop_no_ceiling" or .cls == "std_prop_yes" or (.cls == "prot_floor_yes" and .a != null and .a < 0.96)) elif $r == "G_CTW_HI" then (.pos == "G" and (.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "G_CTW_HI_NO" then (.side == "no" and .pos == "G" and (.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "CTW_HI" then ((.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "CTW_HI_NO" then (.side == "no" and (.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "CTW_LO" then ((.gms // 0) >= 8 and .cz != null and .cz < -0.231) elif $r == "OPP_CRASH_YES" then (.side == "yes" and .opp_orb != null and .opp_orb >= 0.2936) elif $r == "YES_LT90" then (.side == "yes" and .a != null and .a < 0.90) else false end; def r3: . * 1000 | round / 1000; def r2: . * 100 | round / 100; . as $A | ($A | map(select(.o != "void" and .a != null)) | group_by(.mk + "|" + .side) | map(.[0] + {a: (map(.a) | add / length), y: (if .[0].o == "hit" then 1 else 0 end), cp: length})) as $U | ($A | group_by(.tk)) as $T | ["NOCEIL", "PROT_LT96", "STD_YES", "SO_ALL", "YES_LT90", "CTW_HI", "CTW_HI_NO", "CTW_LO", "G_CTW_HI", "G_CTW_HI_NO", "OPP_CRASH_YES"] | map(. as $r | ($U | map(select(fl($r))))) as $L | [range(0; length) as $i | . [$i] as $r | ($U | map(select(fl($r)))) as $L | ($T | map(. as $t | ($t | map(select(.o != "void" and fl($r)))) as $F | {won: $t[0].won, nm: $t[0].nmiss, f: ($F | length), mf: ($F | map(select(.o == "miss")) | length), pa: ($F | map(.a // 0.9) | reduce .[] as $x (1; . * $x)), stake: $t[0].stake, mult: $t[0].mult}) | map(select(.f > 0))) as $TT | ($TT | map(select(.nm > 0 and .mf == .nm))) as $R | ($TT | map(select(.won))) as $B | {rule: $r, legs: ($L | length), miss_avoided: ($L | map(1 - .y) | add // 0), winners_passed: ($L | map(.y) | add // 0), net_eq: (($L | map(.a - .y) | add // 0) | r2), se_eq: (($L | group_by(.gk) | map((map(.a - .y) | add) | . * .) | add // 0) | sqrt | r2), net_q97: (($L | map((1 - .y) - 0.03) | add // 0) | r2), tickets_touched: ($TT | length), rescuable: ($R | length), rescue_stake: ($R | map(.stake) | add // 0 | r2), E_rescue_eq: ($R | map(.pa) | add // 0 | r2), E_rescue_97: ($R | map(pow(0.97; .f)) | add // 0 | r2), wins_touched: ($B | length), E_break_eq: ($B | map(1 - .pa) | add // 0 | r2), E_break_97: ($B | map(1 - pow(0.97; .f)) | add // 0 | r2), drop_payout_usd: ($R | map(select(.mult != null) | .stake * .mult * .pa) | add // 0 | r2), drop_nomult: ($R | map(select(.mult == null)) | length)}] | .[]' OUT/tl418m.jsonl > OUT/cf_rules.jsonl
```

The (unused) first `map(. as $r …) as $L` is harmless; the loop rebinds `$L` per rule.

### 5. Miss mechanism (report §6)

```
cat R/CLA-229_scripts/stage_a_pg.jsonl OUT/tl418.jsonl | jq -n -c '<kt, clean, sfx, kpfx as in program 2>; reduce inputs as $r ({a: {}, l: []}; if ($r | has("slate")) then .a[$r.slate + "|" + ($r.nm | kpfx($r.t))] = $r else .l += [$r] end) | .a as $S | .l | map(select(.src == "box" and .o != "void" and .a != null)) | group_by(.mk + "|" + .side) | map(.[0] + {a: (map(.a) | add / length), y: (if .[0].o == "hit" then 1 else 0 end), cp: length}) | map(. as $l | ($S[.ld + "|" + .pk]) as $g | select($g != null) | {mk, side, cls, a, y, cp, rung, pos, pmin, r36, csh, cz, gms, min: $g.min, reb: $g.reb, oreb: $g.oreb, dreb: $g.dreb, dc: (($g.c.dp // 0) + ($g.c.db // 0)), dl: (($g.c.d3 // 0) + ($g.c.dj // 0)), dfu: (($g.c.df // 0) + ($g.c.du // 0)), st: $g.st}) | .[]' > OUT/mech418.jsonl

jq -s -c 'def r3: . * 1000 | round / 1000; def grp: {n: length, csh_asof: ((map(.csh // empty) | add / length) | r3), csh_game: ((((map(.dc + .oreb) | add)) / ((map(.reb) | add) + 0.0001)) | r3), gap_mean: ((map(select(.reb > 0 and .csh != null) | ((.dc + .oreb) / .reb) - .csh) | add / length) | r3), cl36: (((map(.dc + .oreb) | add) * 36 / (map(.min) | add)) | r3), un36: (((map(.reb - .dc - .oreb) | add) * 36 / (map(.min) | add)) | r3)}; map(select(.pmin != null and .r36 != null and .min != null and .min > 0)) | {yes_hit: (map(select(.side == "yes" and .y == 1)) | grp), yes_miss: (map(select(.side == "yes" and .y == 0)) | grp), yes_miss_conv: (map(select(.side == "yes" and .y == 0 and .min >= .pmin - 6)) | grp), no_held: (map(select(.side == "no" and .y == 1)) | grp), no_bust: (map(select(.side == "no" and .y == 0)) | grp)}' OUT/mech418.jsonl
```

### 6. Walk-forward (report §7)

Expanding offset-logit shift per flag: for each leg date, the shift is `logit((hits + 2) / (n + 4)) − logit(mean ask)` over flagged legs on strictly earlier dates; zero until 20 exist. Unflagged legs keep the ask. `dB` is the summed Brier change on flagged scored legs (negative = better), SE clustered by game.

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def r4: . * 10000 | round / 10000; def fl($r): if $r == "G_CTW_HI" then (.pos == "G" and (.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "CTW_HI" then ((.gms // 0) >= 8 and .cz != null and .cz >= 0.156) elif $r == "CTW_LO" then ((.gms // 0) >= 8 and .cz != null and .cz < -0.231) elif $r == "OPP_CRASH_YES" then (.side == "yes" and .opp_orb != null and .opp_orb >= 0.2936) elif $r == "PROT_90_96" then (.cls == "prot_floor_yes" and .a >= 0.90 and .a < 0.96) elif $r == "NO_G_CTW_HI" then (.side == "no" and .pos == "G" and (.gms // 0) >= 8 and .cz != null and .cz >= 0.156) else false end; def wf($r): . as $A | (map(.ld) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.ld < $D[$i] and fl($r)))) as $tr | (if ($tr | length) >= 20 then (((((($tr | map(.y) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.a) | add / length) | lg))) else 0 end) as $sh | $A[] | select(.ld == $D[$i]) | . as $l | (if fl($r) then (((([([$l.a, 0.01] | max), 0.99] | min) | lg) + $sh) | sg) else $l.a end) as $p | {ld: $l.ld, gk: $l.gk, f: fl($r), sh: $sh, y: $l.y, a: $l.a, p: $p}]; map(select(.o != "void" and .a != null and .a > 0 and .a < 1)) | group_by(.mk + "|" + .side) | map(.[0] + {a: (map(.a) | add / length), y: (if .[0].o == "hit" then 1 else 0 end)}) | sort_by(.ld) | . as $U | ["G_CTW_HI", "NO_G_CTW_HI", "CTW_HI", "CTW_LO", "OPP_CRASH_YES", "PROT_90_96"] | map(. as $r | ($U | wf($r)) as $W | ($W | map(select(.f and .sh != 0))) as $S | {rule: $r, scored_flagged: ($S | length), dates_scored: ($S | map(.ld) | unique | length), hit: (if ($S | length) > 0 then ($S | map(.y) | add / length | r4) else null end), mean_ask: (if ($S | length) > 0 then ($S | map(.a) | add / length | r4) else null end), mean_p: (if ($S | length) > 0 then ($S | map(.p) | add / length | r4) else null end), brier_ask: (if ($S | length) > 0 then ($S | map((.y - .a) * (.y - .a)) | add / length | r4) else null end), brier_rule: (if ($S | length) > 0 then ($S | map((.y - .p) * (.y - .p)) | add / length | r4) else null end), dB: (if ($S | length) > 0 then ($S | map(((.y - .p) * (.y - .p)) - ((.y - .a) * (.y - .a))) | add | r4) else null end), dB_se: (if ($S | length) > 1 then ($S | group_by(.gk) | map((map(((.y - .p) * (.y - .p)) - ((.y - .a) * (.y - .a))) | add) | . * .) | add | sqrt | r4) else null end), last_shift: ($W | map(select(.f)) | last | .sh | r4)}) | .[]' OUT/tl418.jsonl
```

### 7. Shadow stages (executed; outputs in this folder)

Leg post-mortem tagger → `shadow_cla418_postmortem_legs.jsonl`:

```
jq -s -c 'def r4: if . == null then null else (. * 10000 | round / 10000) end; def cu: if (.pmin != null and .r36 != null and .rung != null and .rung > 0) then (.pmin * .r36 / 36 / .rung) else null end; map(select(.o != "void")) | group_by(.mk + "|" + .side) | map(. as $g | .[0] as $l | ($g | map(.a // empty)) as $as | ($l | cu) as $cu | {schema: "cla418.nba02.postmortem.v1", inert: true, leg_date: $l.ld, market: $l.mk, side: $l.side, cls_set: ($g | map(.cls) | unique), ask_mean: (if ($as | length) > 0 then ($as | add / length | r4) else null end), copies: ($g | length), outcome: $l.o, player: $l.nm, pos: $l.pos, feat_src: $l.src, gms: $l.gms, cz: ($l.cz | r4), ctw: (if ($l.cz == null or ($l.gms // 0) < 8) then "THIN" elif $l.cz >= 0.156 then "HI" elif $l.cz < -0.231 then "LO" else "MID" end), opp_orb: ($l.opp_orb | r4), opp_crash: ($l.opp_orb != null and $l.opp_orb >= 0.2936), pmin_asof: ($l.pmin | r4), low_min: ($l.pmin != null and $l.pmin < 20), cushion: ($cu | r4), act_min: ($l.act.min // null), act_reb: ($l.act.reb // null), mech: (if $l.o != "miss" then null elif ($l.act == null or $l.pmin == null) then "NO_BOX" elif $l.side == "yes" then (if $l.act.min < 0.6 * $l.pmin then "EARLY_EXIT" elif $l.act.min < $l.pmin - 6 then "MIN_SHORT" else "CONVERSION" end) else (if $l.act.min > $l.pmin + 6 then "MIN_SURGE" else "CONVERSION" end) end), so_violations: ([(if ($g | any(.cls == "prop_no_ceiling")) then "NO_CEILING" else empty end), (if ($g | any(.cls == "std_prop_yes")) then "YES_NOT_PROT" else empty end), (if ($g | any(.cls == "prot_floor_yes" and .a != null and .a < 0.96)) then "PROT_LT96" else empty end)]), tickets_sole_kill: ($g | map(select(.o == "miss" and .nmiss == 1)) | length), tickets_rebonly_kill: ($g | map(select(.o == "miss" and .nmiss == .nrebm)) | length), tickets_won: ($g | map(select(.won)) | length)}) | .[]' OUT/tl418.jsonl > OUT/shadow_cla418_postmortem_legs.jsonl
```

Ticket post-mortem → `shadow_cla418_postmortem_tickets.jsonl`:

```
jq -s -c 'def r4: if . == null then null else (. * 10000 | round / 10000) end; group_by(.tk) | map(. as $t | .[0] as $h | ($t | map(select(.o != "void"))) as $L | {schema: "cla418.nba02.ticket_postmortem.v1", inert: true, ticket: ($h.tk | split("-") | .[1]), tag: $h.tag, leg_date_max: ($t | map(.ld) | max), stake_usd: ($h.stake | r4), posted_mult: ($h.mult | r4), n_legs: $h.n, n_miss: $h.nmiss, won: $h.won, reb_legs: ($L | length), reb_miss: ($L | map(select(.o == "miss")) | length), reb_only_kill: ($h.nmiss > 0 and $h.nmiss == $h.nrebm), reb_sole_kill: ($h.nmiss == 1 and $h.nrebm == 1), so_noceil: ($L | map(select(.cls == "prop_no_ceiling")) | length), so_yes_not_prot: ($L | map(select(.cls == "std_prop_yes")) | length), so_prot_lt96: ($L | map(select(.cls == "prot_floor_yes" and .a != null and .a < 0.96)) | length), compliant_reb_legs: ($L | map(select(.cls == "prot_floor_yes" and .a != null and .a >= 0.96)) | length), ctw_hi_legs: ($L | map(select((.gms // 0) >= 8 and .cz != null and .cz >= 0.156)) | length), max_same_leg_note: null}) | .[]' OUT/tl418m.jsonl > OUT/shadow_cla418_postmortem_tickets.jsonl
```

## Golden values

| Check | Value |
|---|---|
| Tickets passing the holdout guard / with a rebounds leg | 566 / 317 |
| Rebound tickets won | 3 |
| Placed rebounds ticket-legs / unique (market, side) non-void with ask | 3,065 / 1,371 |
| Feature coverage (ticket-legs) | box 1,570, target 415, Dec 26 forward 685, none 395 (Nov 20–30 has no summaries) |
| Tickets killed only by rebound legs / by exactly one rebound leg | 17 / 9 |
| Shadow leg rows / ticket rows | 1,421 / 317 |
| Unique legs compliant with today's rule (*PROT YES at 96c+) / misses among them | 53 / 0 |

## Traps met

- `stake_usd` in `full_audit_graded.jsonl` is 0.00 on every row; take stake from `ticket_legs_rung.jsonl` (ticket id = middle segment of the combo ticker).
- In `jq`, an object value that is a `+` expression must be parenthesised (`mk: ((…) + "-" + …)`), or compile fails with "unexpected '+'".
- `(map(.a // empty) | add / length)` divides null by 0 when every copy has a null ask; guard the length.
- `mech` needs a null guard on `pmin` (first game of the season has no as-of minutes).
- A placed leg can appear on one ticket under the standard series and on another under the `PROT` series (Ausar Thompson Dec 26); `mk` strips `PROT` so both land in one unique leg with `cls_set` listing both.
