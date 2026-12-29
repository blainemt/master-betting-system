# CLA-731 scripts (worker 6, 2026-12-28, 08:31 to about 09:05 PT)

`python3` needed approval in this runner and was not used. Every number in the report comes from the inline `jq` programs below, run from the repo root with absolute paths. `R` = `/workspace/master-betting/research/claude_architect/reports`.

No SQLite database was opened. No result for a game on or after Dec 27 was read: every leg row has a `26DEC2[1-6]` ticker token, and the 3 Dec 26 combo fills that carry a Dec 27+ leg are excluded by the `late` field.

## Files

| File | Rows | Content |
|---|---:|---|
| `x731_prot.jsonl` | 550 | One row per unique placed NBA `*PROT` YES leg (Dec 21–26) from `CLA-684_scripts/w1_wf.jsonl`. Adds `ab` (first placement ask in 90–96c, the CLA-684 dedupe rule), `as` (all asks), `tw` (standard-market twin quote from tracked legs: `a`, `b`, `mid`, `y`), `twqt` (twin quote epoch), `pqt` (earliest placement epoch), `tip`, `pl` (player name) from `CLA-285_scripts/legs_book_nba*.jsonl` |
| `d26_fills.jsonl` | 40 | Dec 26 `combo_fill` rows from `data/real_kalshi_combos.jsonl`: ticket id, stake, leg list `ticker:side`, `late` = count of legs dated Dec 27+ |
| `shadow_cla731_legs.jsonl` | 550 | Shadow output `cla731.prot_leg_rule.v1` (report section 8.3), one row per leg |

## Stage 1: extract (`x731_prot.jsonl`)

```
cat R/CLA-684_scripts/w1_wf.jsonl R/CLA-285_scripts/legs_book_nba.jsonl R/CLA-285_scripts/legs_book_nba_p26.jsonl | jq -c -n 'reduce inputs as $r ({W:[],T:{},Q:{},P:{}}; if ($r|has("pwf")) then (if $r.cls=="prot_yes" then .W += [$r] elif ($r.cls=="std_yes" and ($r.src=="trk" or $r.src=="d26")) then .T[$r.t] = {a:$r.a,b:$r.b,mid:$r.mid,y:$r.y} else . end) elif ($r|has("qt")) then (if ($r.src=="trk" or $r.src=="d26") and $r.cls=="std_yes" then .Q[$r.t] = $r.qt elif $r.cls=="prot_yes" then .P[$r.t] = {qt:([(.P[$r.t].qt // 9999999999), ($r.qt // 9999999999)]|min), tip:($r.tip // .P[$r.t].tip), pl:($r.pl // .P[$r.t].pl)} else . end) else . end) | . as $S | $S.W | group_by(.t) | map(.[0] as $f | ($f.t|sub("PROT";"")) as $tw | (map(.a)) as $as | ([$as[] | select(. >= 0.9 and . < 0.96)] | first) as $ab | {t:$f.t, d:$f.d, g:$f.g, fam:$f.fam, n:$f.n, pk:($f.t|split("-")[2]), a:$f.a, ab:$ab, as:$as, np:length, y:$f.y, pwf:$f.pwf, pinv0:$f.pinv0, tw:$S.T[$tw], twqt:$S.Q[$tw], pqt:($S.P[$f.t].qt), tip:($S.P[$f.t].tip), pl:($S.P[$f.t].pl)}) | .[]' > R/CLA-731_scripts/x731_prot.jsonl
```

Check: 550 legs, 455 with a twin, 445 with a tight twin (width ≤ 5c). In the 90–96c band (`ab != null`), veto `pwf <= ab - 0.03` gives vetoed 59 of 80, kept 145 of 160, which reproduces CLA-684 section 3 exactly.

Twin timing: of 359 legs with both stamps, the twin quote is later than the first placement on 287, median +7,881 s. The twin mid is a later pre-tip quote, not the placement mid.

## Stage 2: Dec 26 fills (`d26_fills.jsonl`)

```
grep '26DEC26' /workspace/master-betting/data/real_kalshi_combos.jsonl | jq -c 'select(.event=="combo_fill" and .slate_date=="2026-12-26") | {tk:(.ticket_id // .ticket), mk:.market_ticker, st:.stake, legs:(.legs|map((.ticker // .market_ticker) + ":" + (.side // "yes"))), late:(.legs|map(.ticker // .market_ticker)|map(select(test("-26DEC2[7-9]|-26DEC3|-27JAN")))|length)}' > R/CLA-731_scripts/d26_fills.jsonl
```

## Stage 3: shadow rows (`shadow_cla731_legs.jsonl`)

```
jq -c '(.pk|sub("[0-9]+$";"")) as $pid | (if .a>=0.96 then .a elif .ab!=null then .ab else .a end) as $p | (if .a>=0.96 then "P96" elif .ab==null then "LT90" elif (.pwf <= .ab-0.03) then "VET" else "KEPT" end) as $tier | (.tw != null and .tw.b != null and ((.tw.a - .tw.b) < 0.0501)) as $tt | {schema:"cla731.prot_leg_rule.v1", ticker:.t, side:"yes", d:.d, g:.g, fam:.fam, rung_n:.n, player_key:$pid, ask_used:$p, pwf:((.pwf*10000|round)/10000), book_gap:(((.pwf - $p)*10000|round)/10000), tier:$tier, admit_kalshi:($tier=="P96" or $tier=="KEPT"), admit_basis:(if $tier=="P96" then "R1_96c_floor" elif $tier=="KEPT" then "R2_carveout_shadow_only" elif $tier=="VET" then "BLOCK_V1_book_gap" else "BLOCK_below_90" end), twin_mid:(if $tt then .tw.mid else null end), leg_p_of_record:(if $tt then ([.tw.mid, $p]|min) else $p end), y:.y}' R/CLA-731_scripts/x731_prot.jsonl > R/CLA-731_scripts/shadow_cla731_legs.jsonl
```

Check: KEPT 158 (143 hit, mean leg_p_of_record 90.7), VET 80 (59 hit, 89.6), P96 71 (71 hit, 95.5), LT90 241 (189 hit, 81.9).

Note: `admit_kalshi` is true for KEPT so the shadow can score the carve-out. Live, KEPT legs stay blocked by the 96c floor (report rule R1) until R2 is promoted.

## Analysis passes (input `R/CLA-731_scripts/x731_prot.jsonl` with `jq -s -c`)

Clustered difference helper used in A1 (`cz`): sandwich variance of the difference of two means, with residuals summed within game and no small-sample factor.

```
def cz(A): (A|map(select(.v))) as $V | (A|map(select(.v|not))) as $K | ($V|length) as $nv | ($K|length) as $nk | (($V|map(.y)|add)/$nv) as $pv | (($K|map(.y)|add)/$nk) as $pk | (A|map(.e = (if .v then (.y-$pv)/$nv else (0-(.y-$pk))/$nk end))|group_by(.g)|map(map(.e)|add|.*.)|add|sqrt) as $se | {nv:$nv, hv:($V|map(.y)|add), nk:$nk, hk:($K|map(.y)|add), d:((($pv-$pk)*1000|round)/10), z:((($pv-$pk)/$se)*100|round/100)};
```

- **A1, twin mid:** `map(select(.ab!=null)) | map(. + {v:(.pwf <= .ab-0.03)}) as $B | ($B|map(select(.tw.b!=null and (.tw.a-.tw.b) < 0.0501)) | map(. + {m:.tw.mid})) as $T | {all:cz($B), twin_tight:cz($T), resid_vs_mid:($T|map(. + {y: (.y - .m)})|cz(.)), ...}`. Check: all −16.9 pp z −3.03; twin-tight −17.6 z −2.83; residual vs twin mid −16.4 z −2.67. Kept 119 of 131 (twin mid 90.4), vetoed 52 of 71 (twin mid 89.2).
- **A2, dose-response:** bins of `pwf − ab` at −0.10, −0.05, −0.03, 0, +0.03. Check: 78.6 / 77.8 / 70.8 / 90.5 / 90.6 / 100 (n 14 / 18 / 48 / 126 / 32 / 2).
- **A3, game contamination:** kept legs in a game with ≥ 1 vetoed leg: 143, hit 91.6%; in games without: 17, hit 82.4%.
- **A4, same player:** kept-band legs of a player with a vetoed leg that day: 31 of 33 (93.9%) against 114 of 127 (89.8%). Other-family legs of vetoed players: kept 30 of 32, P96 19 of 19, vetoed 19 of 27, under-90c 42 of 55. Same-family lower rungs of vetoed legs in the placed set: 0, so a safer-rung substitute is untested.
- **A5, nested threshold:** for each test date D, choose m in {0, 0.01, …, 0.06} that minimises the two-group Brier on placed legs with `d < D` (each group needs more than 4 legs). Check: m = 0.03 (Dec 22), 0.04 (Dec 23, 25, 26). Test-date sums: vetoed 23 of 32, kept 99 of 114.
- **S1, substitute supply:** every vetoed leg on Dec 21, 23, 25 and 26 has at least 15 other-player KEPT or P96 placed legs on the slate (at least 9 in other games). Dec 22 has 0.
- **S2, within-game dependence** (one leg per player per day): kept pairs 234, both missed 2 (expected 3.24); vetoed pairs 45, both missed 4 (4.43); mixed pairs 159, both missed 8 (independence 5.9).
- **T1, tiers:** Wilson CI and game-clustered SE of `y − price`. See report section 4.
- **In-play split:** placement epoch against tip. P96 pregame-verified 24 of 24; P96 unknown timing 47 of 47 (32 on Dec 26, 18 at 99c+).
- **Dec 26 tickets:** `cat x731_prot.jsonl d26_fills.jsonl | jq -c -n` with a lookup on `ticker + ":yes"`. Check: 37 clean fills, 17 with `*PROT` legs, 15 with a vetoed leg ($89.12 staked), 8 with a vetoed miss, 0 lost only to vetoed legs. Vetoed legs appear 102 times across 12 tickets from 19 distinct legs; maximum 12 copies.

## Superseded pass

A first run of A4 and S1 matched "lower rungs" on player only, not on player and stat family, so it counted (for example) a player's rebounds 4+ as a lower rung of the same player's points 20+. It reported 42 safer-rung substitutes with 40 hits. That figure is wrong and is not used. The corrected same-family count is 0.
