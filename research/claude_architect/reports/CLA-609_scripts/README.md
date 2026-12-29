# CLA-609 scripts and extracts

NBA-08 exact self-created share × live news, sharp/Kalshi steam and in-game state. Research only.
Run from `research/claude_architect/reports/` with inline `jq`. `python3` needed approval in this runner, so
`cla609_live_gate.py` was **never executed**; the jq shadow stage below is the reference.
No SQLite database was opened. No result for a game on or after 2026-12-27 was opened; the newest outcome used is 2026-12-25.

## Extracts

| File | Rows | What it is |
|---|---:|---|
| `mv609.jsonl` | 13,699 | One row per Kalshi NBA points / assists / threes contract-side from CLA-114 `ft.jsonl`: last pre-tip mid `ml`, ask `al`, width `wl`, minutes before tip `tl`, last quote time `tq`, first quote inside T-6h `me` / `te`, tracker injury label `inj` |
| `j1.jsonl` | 7,150 | `mv609` joined to CLA-145 `legs145.jsonl` (gid + letters-only name + rung + side + market). `ask145 == al` on 7,150 of 7,150. Adds as-of `scs`, `um`, `sc36`, `m20`, `min20`, `lsd` and `tier` (scs tercile cuts 0.1914 / 0.3387 from the 2,862-row `feat145` sample, scaling only) |
| `j2.jsonl` | 7,150 | `j1` + CLA-113 `games_nba.jsonl` DraftKings open/close: `to`, `tc`, `tsp` / `tspo` = player team close/open spread (negative = favoured; home from CLA-602 `gm.jsonl`, 3,587 home rows) |
| `j3.jsonl` | 7,150 | `j2` + teammate Out events (CLA-114 `ev.jsonl`: Out, realised minutes 0, stamped before tip, prior-10 minutes ≥ 20). `vsc` = sum over those teammates of as-of self-created attempts per game (`sc36 × min20 / 36` from their last `feat145` row dated before the slate), `vmax`, `nout`, `out_pre_q` (Outs stamped before the leg's last quote), `lag` (minutes from Out stamp to last quote) |
| `shadow_cla609_example_2026-12-25.jsonl` | 182 | Shadow stage output on the last pre-holdout slate, schema `cla609.nba08.live.v1` |

Pass outputs: `p0_base.json`, `p1_kalshi_moves.json`, `p2_dk_lines.json`, `p3_vsc_cells.json`, `p3b_stale.json`,
`p4_mechanism.json`, `p5_halftime.json`, `p6_inherit.json`, `p7_wf.json`, `p8_book_reaction.json`, `p9_robust.json`.

## Shared helpers

```
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.hit)|add/length*1000|round/10), ml: (map(.ml)|add/length*1000|round/10), rl: (map(.hit - .ml)|add/length*1000|round/10), se: (cse(.hit - .ml)*1000|round/10)};
def sg: (if .sd == "yes" then 1 else -1 end) * (if .tier == "low" then -1 else 1 end);   # inheritance direction
```

## Programs (as run, one line each)

P-build `mv609.jsonl`:
```
jq -c 'select((.m == "player_points" or .m == "player_assists" or .m == "player_threes") and .t < .tip)' CLA-114_scripts/ft.jsonl | jq -s -c 'group_by(.tk + .sd) | map(sort_by(.t)) | map({m: .[0].m, g: .[0].g, pl: .[0].pl, tm: .[0].tm, k: .[0].thr, sd: .[0].sd, tip: .[0].tip, nq: length, ml: ((.[-1].a + .[-1].b) / 2), al: .[-1].a, wl: (.[-1].a - .[-1].b), tl: ((.[0].tip - .[-1].t) / 60 | floor), tq: .[-1].t, inj: .[-1].inj, pmn: .[-1].pmn, cpl: .[-1].cp, mpl: .[-1].mp, e: (map(select(.t >= .tip - 21600)) | .[0])} | . + {me: (if .e then ((.e.a + .e.b) / 2) else null end), te: (if .e then ((.tip - .e.t) / 60 | floor) else null end)} | del(.e)) | .[]' > CLA-609_scripts/mv609.jsonl
```

P-join `j1.jsonl`:
```
cat CLA-609_scripts/mv609.jsonl CLA-145_scripts/legs145.jsonl | jq -c 'select(.mk != "player_rebounds")' | jq -s -c 'def nk: (. // "") | ascii_downcase | gsub("[^a-z]"; ""); (map(select(has("nq")))) as $mv | (map(select(has("hit"))) | reduce .[] as $r ({}; .[($r.gid + "_" + ($r.pl | nk) + "_" + ($r.k|tostring) + "_" + $r.side + "_" + $r.mk)] = $r)) as $L | $mv | map(. as $m | $L[($m.g + "_" + ($m.pl | nk) + "_" + ($m.k|tostring) + "_" + $m.sd + "_" + $m.m)] as $r | select($r != null) | $m + {dt: $r.d, hit: $r.hit, id: $r.id, ask145: $r.ask, scs: $r.scs, um: $r.um, sc36: $r.sc36, sc3s: $r.sc3s, m20: $r.m20, min20: $r.min20, lm: $r.lm, lsd: $r.lsd, st: $r.st, tier: (if $r.scs == null then null elif $r.scs >= 0.33872974683544305 then "high" elif $r.scs >= 0.19139903846153847 then "mid" else "low" end)}) | .[]' > CLA-609_scripts/j1.jsonl
```

P-join `j2.jsonl`:
```
cat CLA-602_scripts/gm.jsonl CLA-113_scripts/games_nba.jsonl CLA-609_scripts/j1.jsonl | jq -s -c '(map(select(has("gm") and (has("nq")|not))) | reduce .[] as $r ({}; .[$r.g] = $r.gm)) as $GM | (map(select(.sp == "nba")) | reduce .[] as $r ({}; .[$r.g] = $r)) as $G | map(select(has("nq"))) | map(. as $l | $G[$l.g] as $x | select($x != null and $x.sc != null and $x.so != null and $x.tc != null and $x.to != null) | (($GM[$l.g] // $l.gm // "") | split("@") | last) as $home | (if $l.tm == $home then 1 else -1 end) as $sgn | $l + {to: $x.to, tc: $x.tc, tsp: ($x.sc * $sgn), tspo: ($x.so * $sgn), home: ($l.tm == $home)}) | .[]' > CLA-609_scripts/j2.jsonl
```

P-join `j3.jsonl`:
```
cat CLA-114_scripts/ev.jsonl CLA-145_scripts/feat145.jsonl CLA-609_scripts/j2.jsonl | jq -s -c '(map(select(has("tseen") and ((.to // "") | startswith("Out")) and .min == 0 and .d != null and .d < .tip)) | group_by(.id + "_" + .g) | map(min_by(.d))) as $O | (map(select(has("scd"))) | group_by(.id) | reduce .[] as $p ({}; .[$p[0].id] = ($p | map({d, sc36, min20, scs, m20}) | sort_by(.d)))) as $H | ($O | map(. as $o | (($o.tip - 28800) | todate | .[0:10]) as $sd | (($H[$o.id] // []) | map(select(.d < $sd)) | last) as $pr | $o + {vsc: (if $pr then ($pr.sc36 * $pr.min20 / 36) else null end), oscs: ($pr.scs // null), om20: ($pr.m20 // null)}) | reduce .[] as $o ({}; .[$o.g + "_" + $o.t] += [$o])) as $OG | map(select(has("nq"))) | map(. as $l | (($OG[$l.g + "_" + $l.tm] // []) | map(select(.id != $l.id and .b10 >= 20))) as $tm | $l + {nout: ($tm|length), vsc: ($tm | map(.vsc // 0) | add // 0), vmax: ($tm | map(.vsc // 0) | max // 0), opts: ($tm | map(.om20 // 0) | add // 0), out_pre_q: ($tm | map(select(.d < $l.tq)) | length), lag: ($tm | map(($l.tq - .d) / 60 | floor) | min // null)}) | .[]' > CLA-609_scripts/j3.jsonl
```
Leakage note: `.min == 0` (realised minutes of the absent player) only keeps Out stamps that held, as in CLA-602.
The live rule uses the official report / ESPN status at evaluation time. The absent player's `vsc` uses games strictly before the slate.

P0 baseline (`p0_base.json`): `group_by(.m + "_" + .sd) | map({c, all: st, tier: (group_by(.tier) | map({t} + st))})` on `j1`.

P1 Kalshi moves (`p1_kalshi_moves.json`): on `j1` rows with `me`, bucket `b` = `dn2` if `ml − me ≤ −0.02`, `up2` if `≥ 0.02`, else `flat`;
cells by market × side × bucket × tier (tier cells with n ≥ 15), plus `re` = mean(hit − me).

P2 DraftKings (`p2_dk_lines.json`): on `j2`, cells `fav8` (tsp ≤ −8), `dog8` (tsp ≥ 8), `sp_to_team1.5` (tsp − tspo ≤ −1.5),
`sp_away1.5` (≥ 1.5), `tot_up2` (tc − to ≥ 2), `tot_dn2` (≤ −2), `tc_hi235`, `tc_lo222`; each by market × side × tier.

P3 VSC cells (`p3_vsc_cells.json`): `vb` = `v0` (no teammate Out), `v0_4`, `v4_8`, `v8p` on `vsc`; by market × side × tier.
P3b (`p3b_stale.json`): legs with a teammate Out, split by `out_pre_q < nout` (an Out stamped after the leg's last quote).

P4 mechanism (`p4_mechanism.json`): `feat145` player-games (min20 ≥ 20) in games with any qualifying Out; `dp = pts − m20`, `dfga = fga − fga20`,
`dmin = min − min20` by `vb` (`v0`, `v0_8`, `v8p`) × tier; `sedp` = SD/√n (player-game, not clustered). The `z1` field in that file is the
`length/length` jq trap (always 100) and is not used.

P5 halftime (`p5_halftime.json`): `cat CLA-033_scripts/pq_2026_27.jsonl CLA-609_scripts/j1.jsonl`, points legs only, `h1 = pts[0] + pts[1]`,
`need = k − h1`, second-half normal re-price `mu = 0.5 × m20`, `s = max(lsd, 0.3 × m20, 2) / √2`, `p = Phi((mu − need + 0.5) / s)`
(Abramowitz–Stegun 26.2.17), NO side `1 − p`; legs with `need ≤ 0` dropped; buckets of the re-priced p by side × tier.
The CLA-033 points column matches the box on 89.6% of player-games, so treat these as approximate.

P6 pooled inheritance (`p6_inherit.json`): signed residual `(hit − ml) × sg` on points legs with a teammate Out, cuts v6 / v8 / v10, date
halves, side, tier group, ml ≥ 0.85, Outs all known before the last quote, plus assists and threes at v8.

P7 walk-forward (`p7_wf.json`):
```
def wf($mk; $thr): map(. as $r | select(($mk | index($r.m)) != null)) | map(. + {f: (.vsc >= $thr)}) | (map(select(.dt <= "2026-12-14" and .f))) as $tr | ($tr | map((.hit - .ml) * sg) | add / length) as $raw | ($raw * ($tr|length) / (($tr|length) + 100)) as $sh | map(select(.dt > "2026-12-14")) | map(. + {p2: (if .f then ([0.995, ([0.005, (.ml + $sh * sg)] | max)] | min) else .ml end)}) | map(. + {gain: (pow(.hit - .ml; 2) - pow(.hit - .p2; 2))}) | (group_by(.g) | map(map(.gain) | add)) as $gs | ($gs | add / length) as $mg | {mk: $mk, thr: $thr, ntr: ($tr|length), raw: ($raw*1000|round/10), shift: ($sh*1000|round/10), nte: length, nflag: (map(select(.f))|length), gflag: (map(select(.f)|.g)|unique|length), b_mid: (map(pow(.hit - .ml;2))|add/length*100000|round/100000), b_sh: (map(pow(.hit - .p2;2))|add/length*100000|round/100000), t: ($mg / (($gs | map(pow(. - $mg; 2)) | add / (length - 1) | sqrt) / ($gs|length|sqrt)) * 100 | round / 100)};
```
Train Dec 3–14, test Dec 15–25, t over per-game summed Brier gains (all test games, zeros included).
Trap hit on the first run: `($mk | index(.m))` evaluates `.m` against `$mk`; bind the row first (`. as $r`).

P8 book reaction (`p8_book_reaction.json`): mean `(ml − me) × sg` (Kalshi mid move from first T-6h quote to last, in the inheritance direction)
and signed residuals against both mids, by market × `vb`.

P9 robustness (`p9_robust.json`): points v8 split by `lag ≥ 360` min, leave-one-game-out range of the signed residual, top-3 game
contributions, per-team means, and 85c+ cells by tier × side.

Shadow stage (`shadow_cla609_example_2026-12-25.jsonl`, run on `j3` rows for `dt == 2026-12-25`): see report §8.2 for the exact program.
