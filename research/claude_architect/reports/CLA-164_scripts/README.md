# CLA-164 helper files

Everything here was produced with inline `jq` on 2026-12-27. Python, DuckDB and `jq -f` were refused in the headless worker, so each program was pasted as one line. Nothing reads a SQLite database or writes outside this directory. Paths are relative to the repository root.

`cla164_ptype_shadow.py` is a Python version of steps 1 and 2 that writes the shadow rows of report §12. **It was never executed.** Check it against `ptype_game_2027.jsonl` and `game_ptype_feats.jsonl` before trusting it.

## Files

| File | Rows | Content |
|---|---|---|
| `ptype_game_2027.jsonl` | 2,757 | One row per final NCAAB game of 2026-27. `agg{team_id: {TYPE: {n, p, t, a3, ar, aj, f, o}}}` and `shots{team_id: {fga, su, dr, ast, fgm, rim, a3}}` |
| `game_ptype_feats.jsonl` | 2,226 | D1-vs-D1 games with 40+ possessions per team. Game fields, league as-of rates `L`, and for `h` and `a`: `f` (as-of team rates, null under 4 earlier games), `m` (matchup features), `act` (this game's realised sums) |
| `legs.jsonl` | 52,459 | Synthetic legs, 19 families: `fam`, `y`, `id`, `dayn`, `c` (controls), `x` (features), `aid` on player rows |
| `legs_p2.jsonl` | 26,971 | Player rows of `legs.jsonl` with the third control replaced by CLA-069's `imp_rel` |
| `wf.jsonl` | 176 | Walk-forward result per family and feature |
| `player_full_fit.jsonl` | 24 | Full-sample logistic refit of player families with `imp_rel`, date-clustered |
| `kal_legs.jsonl` | 10,752 | Real tracked Kalshi NCAAB legs joined to side-signed, centred features |
| `kal_tests.jsonl` | 7 | Per-group tests of each feature against the Kalshi mid |

## Type codes

`TS` steal start, first action within 10 s. `TD` defensive-rebound start, within 10 s. `EM` after an opponent make, within 10 s. `HE` other start, within 10 s. `HM` first action at 11–20 s. `HL` after 20 s. `U` no shot, free throw or turnover recorded.

Cell fields: `n` possessions, `p` points, `t` first action a turnover, `f` first action free throws, `a3` / `ar` / `aj` first shot a three / at the rim / a two-point jumper, `o` possessions with an offensive rebound.

`shots.su` (pull-up, step-back and similar words in the play text) is scorer-dependent and was not used.

## Field names in `game_ptype_feats.jsonl`

- `act`: `n`, `p` possessions and points; `nt` transition possessions; `ns` steal-transition; `nl` late-clock; `ne` early non-live; `pt` transition points; `hto`, `h3`, `hr`, `hj` half-court first-action counts; the same with an `o` prefix for the opponent.
- `f`: `tr_o`, `ts_o`, `hl_o`, `pt_o`, `ph_o`, `pp_o`, `hto_o`, `hr_o`, `h3_o` and the `_d` versions (allowed), `pace`, `g`.
- `m`: `tr`, `ts`, `hl`, `pt`, `ph`, `pp`, `hto`, `hr`, `tdep`, `deny`, `P`, `mixpp`, `mixd`.
- `dayn` is days since 1970-01-01 on the Eastern date. 20780 = 2026-11-23, 20790 = 2026-12-03, 20800 = 2026-12-13.

## Step 1. Classify possessions (about one minute; run in the background)

```
cat data/cbb/summaries/*.json | jq -c 'def cs: ((.clock.displayValue // "0:00") | split(":") | if length == 2 then ((.[0] | tonumber? // 0) * 60 + (.[1] | tonumber? // 0)) else (.[0] | tonumber? // 0) end); def el: (.period.number // 1) as $p | cs as $c | if $p <= 2 then (($p - 1) * 1200 + 1200 - $c) else (2400 + ($p - 3) * 300 + 300 - $c) end; def pstart($p): if $p <= 2 then (($p - 1) * 1200) else (2400 + ($p - 3) * 300) end; def kind: (.type.text // "") as $t | if ($t | test("FreeThrow")) then "F" elif ($t | test("Shot")) and ($t != "Block Shot") then "S" elif ($t | test("Turnover")) then "T" elif $t == "Offensive Rebound" then "O" elif $t == "Defensive Rebound" then "D" elif $t == "Steal" then "L" else "-" end; def shk: (.type.text // "") as $t | if (.scoreValue // 0) == 3 then "3" elif ($t == "LayUpShot" or $t == "DunkShot" or $t == "TipShot") then "R" else "J" end; def z: {n:0, p:0, t:0, a3:0, ar:0, aj:0, f:0, o:0}; def ty: if (.first == null or .first < 0) then "U" elif (.st == "L" and .first <= 10) then "TS" elif (.st == "D" and .first <= 10) then "TD" elif (.st == "M" and .first <= 10) then "EM" elif .first <= 10 then "HE" elif .first <= 20 then "HM" else "HL" end; def fin: if .cur == null then . else . as $s | ($s | ty) as $y | .agg[$s.cur][$y] = ((.agg[$s.cur][$y] // z) | .n += 1 | .p += $s.pts | (if $s.fk == "T" then .t += 1 elif $s.fk == "F" then .f += 1 elif $s.fsh == "3" then .a3 += 1 elif $s.fsh == "R" then .ar += 1 elif $s.fsh == "J" then .aj += 1 else . end) | .o += $s.orb) end; select(.header.competitions[0].status.type.name == "STATUS_FINAL") | ([(.plays // [])[] | {k: kind, x: (.team.id // null), t: el, p: (.period.number // 1), sc: (.scoringPlay // false), v: (.scoreValue // 0), sh: shk, tx: ((.text // "") | ascii_downcase)} | select(.k != "-" and .x != null) | {k, x, t, p, sc, v, sh, su: (.tx | test("pullup|step back|fadeaway|turnaround|floating")), dr: (.tx | test("driving")), ast: (.tx | test("assist"))}]) as $ev0 | ($ev0 | reduce range(0; length) as $i (.; if ($i + 1) < length and .[$i].k == "L" and .[$i + 1].k == "T" and .[$i].t == .[$i + 1].t then (.[$i] as $a | .[$i + 1] as $b | .[$i] = $b | .[$i + 1] = $a) else . end)) as $ev | {id: .header.id, agg: (reduce $ev[] as $e ({cur: null, per: 0, start: 0, st: "P", first: null, fk: null, fsh: null, last: 0, lk: "-", pts: 0, orb: 0, agg: {}}; (if .cur == null or $e.p != .per or $e.x != .cur then (fin | . as $s | .cur = $e.x | .first = null | .fk = null | .fsh = null | .pts = 0 | .orb = 0 | (if $e.p != $s.per then (.st = "P" | .start = pstart($e.p)) elif $e.k == "D" then (.st = "D" | .start = $e.t) elif $e.k == "L" then (.st = "L" | .start = $e.t) elif $s.lk == "M" then (.st = "M" | .start = $s.last) else (.st = "X" | .start = $s.last) end) | .per = $e.p) else . end) | (if (.first == null) and ($e.k == "S" or $e.k == "F" or $e.k == "T") then (.first = ($e.t - .start) | .fk = $e.k | .fsh = (if $e.k == "S" then $e.sh else null end)) else . end) | (if $e.k == "O" then .orb = 1 else . end) | (if ($e.k == "S" or $e.k == "F") and $e.sc then .pts += (if $e.k == "F" then 1 else $e.v end) else . end) | .last = $e.t | .lk = (if ($e.k == "S" or $e.k == "F") then (if $e.sc then "M" else "m" end) else $e.k end)) | fin | .agg), shots: (reduce ($ev[] | select(.k == "S")) as $e ({}; .[$e.x] = ((.[$e.x] // {fga:0, su:0, dr:0, ast:0, fgm:0, rim:0, a3:0}) | .fga += 1 | (if $e.su then .su += 1 else . end) | (if $e.dr then .dr += 1 else . end) | (if $e.ast then .ast += 1 else . end) | (if $e.sc then .fgm += 1 else . end) | (if $e.sh == "R" then .rim += 1 elif $e.sh == "3" then .a3 += 1 else . end))))}' > ptype_game_2027.jsonl
```

Wait for it to finish before step 2: a partial last line stops the next `jq -s`.

## Step 2. As-of features

```
cat ptype_game_2027.jsonl ../CLA-044_scripts/analysis_2027.jsonl | jq -s -c 'def sh($num; $den; $k; $l): (($num // 0) + $k * $l) / (($den // 0) + $k); def c($x; $y; $f): ($x[$y][$f] // 0); def side($a): {n: ([("TS","TD","EM","HE","HM","HL","U") as $y | c($a; $y; "n")] | add), p: ([("TS","TD","EM","HE","HM","HL","U") as $y | c($a; $y; "p")] | add), nt: (c($a; "TS"; "n") + c($a; "TD"; "n")), ns: c($a; "TS"; "n"), nl: c($a; "HL"; "n"), ne: (c($a; "EM"; "n") + c($a; "HE"; "n")), pt: (c($a; "TS"; "p") + c($a; "TD"; "p")), hto: ([("EM","HE","HM","HL") as $y | c($a; $y; "t")] | add), h3: ([("EM","HE","HM","HL") as $y | c($a; $y; "a3")] | add), hr: ([("EM","HE","HM","HL") as $y | c($a; $y; "ar")] | add), hj: ([("EM","HE","HM","HL") as $y | c($a; $y; "aj")] | add)}; def rec($g; $t; $o): side($g.agg[$t] // {}) as $a | side($g.agg[$o] // {}) as $b | ($a + {on: $b.n, op: $b.p, ont: $b.nt, ons: $b.ns, onl: $b.nl, opt: $b.pt, ohto: $b.hto, oh3: $b.h3, ohr: $b.hr, ohj: $b.hj}); def keys0: ["n","p","nt","ns","nl","ne","pt","hto","h3","hr","hj","on","op","ont","ons","onl","opt","ohto","oh3","ohr","ohj"]; def upd($s; $r): reduce keys0[] as $k (($s // {g: 0}) | .g += 1; .[$k] = ((.[$k] // 0) + $r[$k])); def lg($S): {tr: (if $S.n > 0 then $S.nt / $S.n else 0.245 end), ts: (if $S.n > 0 then $S.ns / $S.n else 0.09 end), hl: (if $S.n > 0 then $S.nl / $S.n else 0.2 end), pt: (if $S.nt > 0 then $S.pt / $S.nt else 1.17 end), ph: (if ($S.n - $S.nt) > 0 then (($S.p - $S.pt) / ($S.n - $S.nt)) else 1.03 end), pp: (if $S.n > 0 then $S.p / $S.n else 1.06 end), hto: (if ($S.n - $S.nt) > 0 then ($S.hto / ($S.n - $S.nt)) else 0.15 end), hr: (if ($S.h3 + $S.hr + $S.hj) > 0 then ($S.hr / ($S.h3 + $S.hr + $S.hj)) else 0.35 end), h3: (if ($S.h3 + $S.hr + $S.hj) > 0 then ($S.h3 / ($S.h3 + $S.hr + $S.hj)) else 0.4 end)}; def tf($s; $L): if $s == null or $s.g < 4 then null else {g: $s.g, tr_o: sh($s.nt; $s.n; 150; $L.tr), ts_o: sh($s.ns; $s.n; 150; $L.ts), hl_o: sh($s.nl; $s.n; 150; $L.hl), pt_o: sh($s.pt; $s.nt; 225; $L.pt), ph_o: sh($s.p - $s.pt; $s.n - $s.nt; 225; $L.ph), pp_o: sh($s.p; $s.n; 225; $L.pp), hto_o: sh($s.hto; $s.n - $s.nt; 150; $L.hto), hr_o: sh($s.hr; $s.h3 + $s.hr + $s.hj; 150; $L.hr), h3_o: sh($s.h3; $s.h3 + $s.hr + $s.hj; 150; $L.h3), tr_d: sh($s.ont; $s.on; 150; $L.tr), ts_d: sh($s.ons; $s.on; 150; $L.ts), hl_d: sh($s.onl; $s.on; 150; $L.hl), pt_d: sh($s.opt; $s.ont; 225; $L.pt), ph_d: sh($s.op - $s.opt; $s.on - $s.ont; 225; $L.ph), pp_d: sh($s.op; $s.on; 225; $L.pp), hto_d: sh($s.ohto; $s.on - $s.ont; 150; $L.hto), hr_d: sh($s.ohr; $s.oh3 + $s.ohr + $s.ohj; 150; $L.hr), pace: (($s.n + $s.on) / (2 * $s.g))} end; def mf($a; $b; $L): if $a == null or $b == null then null else ({tr: ($a.tr_o + $b.tr_d - $L.tr), ts: ($a.ts_o + $b.ts_d - $L.ts), hl: ($a.hl_o + $b.hl_d - $L.hl), pt: ($a.pt_o + $b.pt_d - $L.pt), ph: ($a.ph_o + $b.ph_d - $L.ph), pp: ($a.pp_o + $b.pp_d - $L.pp), hto: ($a.hto_o + $b.hto_d - $L.hto), hr: ($a.hr_o + $b.hr_d - $L.hr), tdep: ($a.tr_o * $a.pt_o / $a.pp_o), deny: (($a.tr_o - $L.tr) * ($L.tr - $b.tr_d)), P: (($a.pace + $b.pace) / 2)} | .mixpp = (.tr * .pt + (1 - .tr) * .ph) | .mixd = (.mixpp - .pp)) end; (reduce (.[] | select(.agg != null)) as $r ({}; .[$r.id] = $r)) as $P | ([.[] | select(.agg == null and .dayn != null and .d1 == true) | select($P[.id] != null) | . as $g | select(((side($P[$g.id].agg[$g.h_id] // {}) | .n) >= 40) and ((side($P[$g.id].agg[$g.a_id] // {}) | .n) >= 40))] | group_by(.dayn)) as $days | reduce $days[] as $d ({t: {}, S: {n:0, p:0, nt:0, ns:0, nl:0, pt:0, hto:0, h3:0, hr:0, hj:0}, out: []}; . as $st | lg($st.S) as $L | ([$d[] | . as $g | rec($P[$g.id]; $g.h_id; $g.a_id) as $rh | rec($P[$g.id]; $g.a_id; $g.h_id) as $ra | tf($st.t[$g.h_id]; $L) as $fh | tf($st.t[$g.a_id]; $L) as $fa | {g: $g, rh: $rh, ra: $ra, row: {id: $g.id, day: $g.day, dayn: $g.dayn, lined: $g.lined, neutral: $g.neutral, ot: $g.ot, spread: $g.spread, ou: $g.ou, sh: $g.sh, sa: $g.sa, hi: $g.h_id, ai: $g.a_id, hn: $g.h, an: $g.a, L: $L, h: {f: $fh, m: mf($fh; $fa; $L), act: $rh}, a: {f: $fa, m: mf($fa; $fh; $L), act: $ra}}}]) as $rows | .out += [$rows[].row] | reduce $rows[] as $x (.; .t[$x.g.h_id] = upd(.t[$x.g.h_id]; $x.rh) | .t[$x.g.a_id] = upd(.t[$x.g.a_id]; $x.ra) | .S = (reduce ("n","p","nt","ns","nl","pt","hto","h3","hr","hj") as $k (.S; .[$k] += ($x.rh[$k] + $x.ra[$k]))))) | .out[]' > game_ptype_feats.jsonl
```

The state for a date is read before any of that date's games update it, so every feature uses earlier dates only.

## Step 3. Synthetic legs

Input: `cat game_ptype_feats.jsonl ../CLA-069_scripts/game_feats_2027.jsonl | jq -s -c '…' > legs.jsonl`. Rows with `.hn` are this brief's; rows with `.pace40` are CLA-069's and supply the player list `pl` (fields `aid`, `home`, `mp`, `sp`, `mm`, `stf`, `mr`, `pts`, `reb`).

| Family | `y` = 1 when | Controls `c` | Features `x` |
|---|---|---|---|
| `NO_OVER_k`, k ∈ 15, 20, 25 | `sh + sa − ou < k` | `[ou, abs(spread)]` | game `tr`, `ts`, `hl`, `pt`, `ph` (means of the two sides), `mixd`, `deny` (sums), `tdep` (mean), `gap` (mean of `pt − ph`) |
| `YES_OVER_k` | `sh + sa − ou > −k` | same | same |
| `FAV_ALT_k`, k ∈ 10, 15 | favourite margin − spread `> −k` | `[favourite spread, ou]` | favourite minus underdog: `d_tr`, `d_ts`, `d_hl`, `d_mixd`, `d_ph`, `d_pt`, `d_tdep`, `d_deny` |
| `DOG_ALT_k` | favourite margin − spread `< k` | same | same |
| `T_FL_k`, `T_CE_k`, k ∈ 10, 14 | team points − implied `> −k`; `< k` | `[implied, −team spread]` | team `m`: `tr`, `ts`, `hl`, `pt`, `ph`, `mixd`, `tdep`, `deny`, `hto`, `hr` |
| `P_PTS_FL40`, `P_STAR_FL40` (prior mean ≥ 14), `P_PTS_CE15`, `P_PTS_MORE`, `P_REB_FL50` | CLA-069 definitions (`q04_legs_player_v3.jq`) | `[b, −team spread, implied]` | team `m` as above |

Home is the favourite when `spread ≤ 0`. Implied team total is `ou/2 − spread/2` for the home side and `ou/2 + spread/2` for the visitors. Player filter: `mp ≥ 8`, `mm ≥ 24`, `stf ≥ 0.6`.

`legs_p2.jsonl`: `cat legs.jsonl ../CLA-069_scripts/legs_p_v3.jsonl | jq -s -c` builds a map `id:aid → x.imp_rel` from CLA-069's `P_PTS_FL40` rows and sets `c = [c[0], c[1], imp_rel]` on every player row.

## Step 4. Walk-forward harness (reusable; about two minutes in the background)

Input rows need `fam`, `y`, `dayn`, `c` (array of controls) and `x` (object of features). Folds are hard-coded day numbers. For each family and fold it fits a baseline logistic on the controls (Newton, 8 steps, ridge 0.001), then for each feature a two-parameter offset logistic on training rows, and scores test rows.

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def clip: if . > 30 then 30 elif . < (0 - 30) then (0 - 30) else . end; def dot($a; $b): reduce range(0; $a | length) as $i (0; . + $a[$i] * $b[$i]); def solve($A; $b): ($b | length) as $n | reduce range(0; $n) as $i ([range(0; $n) as $r | $A[$r] + [$b[$r]]]; (.[$i][$i]) as $p | .[$i] = (.[$i] | map(. / $p)) | . as $M | reduce range(0; $n) as $r (.; if $r != $i then ($M[$r][$i]) as $f | .[$r] = [range(0; $n + 1) as $c | $M[$r][$c] - $f * $M[$i][$c]] else . end)) | map(.[$n]); def fit($X; $y): ($X[0] | length) as $d | reduce range(0; 8) as $it ([range(0; $d) | 0]; . as $b | (reduce range(0; $X | length) as $i ({g: [range(0; $d) | 0], H: [range(0; $d) | [range(0; $d) | 0]]}; $X[$i] as $x | (dot($x; $b) | clip | sig) as $p | ($p * (1 - $p)) as $w | ($y[$i] - $p) as $e | . as $s | {g: [range(0; $d) as $j | $s.g[$j] + $e * $x[$j]], H: [range(0; $d) as $j | [range(0; $d) as $k | $s.H[$j][$k] + $w * $x[$j] * $x[$k]]]})) as $s | ([range(0; $d) as $j | [range(0; $d) as $k | $s.H[$j][$k] + (if $j == $k then 0.001 else 0 end)]]) as $H | solve($H; $s.g) as $step | [range(0; $d) as $j | $b[$j] + $step[$j]]); def ms($v): ($v | add / length) as $m | {m: $m, s: (($v | map((. - $m) * (. - $m)) | add / length | sqrt) | if . < 0.000000001 then 1 else . end)}; def xr($cs; $nc): . as $r | [1] + [range(0; $nc) as $j | ($r.c[$j] - $cs[$j].m) / $cs[$j].s]; def fit2($o; $z; $y): reduce range(0; 6) as $it ([0, 0]; . as $ab | (reduce range(0; $y | length) as $i ([0,0,0,0,0]; (($o[$i] + $ab[0] + $ab[1] * $z[$i]) | clip | sig) as $p | ($p * (1 - $p)) as $w | ($y[$i] - $p) as $e | [.[0] + $e, .[1] + $e * $z[$i], .[2] + $w, .[3] + $w * $z[$i], .[4] + $w * $z[$i] * $z[$i]])) as $s | (($s[2] + 0.001) * ($s[4] + 0.001) - $s[3] * $s[3]) as $det | [$ab[0] + (($s[4] + 0.001) * $s[0] - $s[3] * $s[1]) / $det, $ab[1] + (($s[2] + 0.001) * $s[1] - $s[3] * $s[0]) / $det]); group_by(.fam) | map(. as $R | $R[0].fam as $fam | ($R[0].x | keys_unsorted) as $feats | ($R[0].c | length) as $nc | [(20780, 20790, 20800) as $st | (if $st == 20800 then 20820 else ($st + 10) end) as $en | [$R[] | select(.dayn < $st)] as $tr | [$R[] | select(.dayn >= $st and .dayn < $en)] as $te | select(($tr | length) >= 150 and ($te | length) > 0) | [range(0; $nc) as $j | ms([$tr[] | .c[$j]])] as $cs | fit([$tr[] | xr($cs; $nc)]; [$tr[].y]) as $b | [$tr[] | dot(xr($cs; $nc); $b)] as $otr | [$te[] | dot(xr($cs; $nc); $b)] as $ote | [$tr[].y] as $ytr | {te: [$te[] | {y, dayn}], ote: $ote, f: [$feats[] as $k | ms([$tr[] | .x[$k]]) as $fs | [$tr[] | (.x[$k] - $fs.m) / $fs.s] as $ztr | [$te[] | (.x[$k] - $fs.m) / $fs.s] as $zte | fit2($otr; $ztr; $ytr) as $ab | ($ztr | sort) as $srt | {ab: $ab, zte: $zte, c1: $srt[(($srt | length) / 3) | floor], c2: $srt[(($srt | length) * 2 / 3) | floor]}]}] as $folds | ($feats | to_entries | map(.key as $fi | .value as $k | [$folds[] | . as $F | $F.f[$fi] as $ff | range(0; $F.te | length) as $i | ($F.ote[$i] | clip | sig) as $p0 | (($F.ote[$i] + $ff.ab[0] + $ff.ab[1] * $ff.zte[$i]) | clip | sig) as $p1 | $F.te[$i].y as $y | {d: $F.te[$i].dayn, y: $y, p0: $p0, p1: $p1, z: $ff.zte[$i], dd: (($p1 - $y) * ($p1 - $y) - ($p0 - $y) * ($p0 - $y)), t: (if $ff.zte[$i] <= $ff.c1 then 0 elif $ff.zte[$i] <= $ff.c2 then 1 else 2 end)}] as $U | ($U | length) as $N | ([$U[].dd] | add / $N) as $md | ($U | group_by(.d) | map(map(.dd - $md) | add)) as $cl | ($U | group_by(.d) | map(map((.y - .p0) * .z) | add)) as $sc | {fam: $fam, k: $k, n: $N, hit: ([$U[].y] | add / $N), b0: ([$U[] | (.p0 - .y) * (.p0 - .y)] | add / $N), b1: ([$U[] | (.p1 - .y) * (.p1 - .y)] | add / $N), dz: ($md / (((($cl | map(. * .) | add) * (($cl | length) / (($cl | length) - 1))) | sqrt) / $N)), sz: (($sc | add) / (($sc | map(. * .) | add) | sqrt)), bos: (($sc | add) / ([$U[] | .p0 * (1 - .p0) * .z * .z] | add)), beta: [$folds[] | .f[$fi].ab[1]], ter: [range(0; 3) as $t | [$U[] | select(.t == $t)] | {n: length, hit: (if length > 0 then ([.[].y] | add / length) else null end), p0: (if length > 0 then ([.[].p0] | add / length) else null end)}]}))) | flatten | .[]' legs.jsonl > wf.jsonl
```

Output fields: `n` test rows; `hit`; `b0`, `b1` Brier of baseline and augmented model; `dz` date-clustered z of `b1 − b0` (negative is better); `sz` date-clustered score statistic for the feature on test rows; `bos` one-step logit slope per SD; `beta` fitted slope in each fold; `ter` three terciles (cuts from training rows) with `n`, `hit`, baseline `p0`.

## Step 5. Player refit with `imp_rel` (`player_full_fit.jsonl`)

`jq -s` over `legs_p2.jsonl`. For each of `P_PTS_FL40`, `P_STAR_FL40`, `P_PTS_CE15`, `P_PTS_MORE` and each of `tr`, `hl`, `pt`, `ph`, `mixd`, `ts`: a five-column logistic `[1, c0, c1, c2, feature]`, all standardised on the full sample, Newton with ridge 0.001 (7 steps). The feature's standard error is the sandwich value `sqrt(Σ_d (v · s_d)²)` with `v = H⁻¹ e₅` and `s_d` the score summed over date `d`. `pp_per_sd = β · p̄(1 − p̄) · 100`.

## Step 6. Real Kalshi legs (`kal_legs.jsonl`)

`cat ../CLA-090_scripts/legs_fl.jsonl game_ptype_feats.jsonl | jq -s -c`. Keep rows with `s == "ncaab"`, a `gid` and a non-null `hit`; join on `gid = id`; require both sides' `m`.

- Total legs: game feature minus its as-of league value (`tr`, `ts`, `hl`, `pt`, `ph` minus `L`; `tdep` minus `L.tr·L.pt/L.pp`; `gap` minus `L.pt − L.ph`; `mixd` and `deny` as sums).
- Spread and moneyline legs: the leg's `team` must equal `hn` or `an` exactly; feature = team minus opponent.
- Every feature is multiplied by +1 for a YES leg and −1 for a NO leg. Centre before signing, or the terciles only separate YES from NO.

Match rate: 10,752 of 11,919.

## Step 7. Tests against the mid (`kal_tests.jsonl`)

Filter `la − lm < 0.025` and `0.01 < lm < 0.99`. Groups: all totals; totals, NO Over and YES Over with `lm ≥ 0.9`; all spreads; spreads with `lm ≥ 0.9`; moneylines. For each feature `z = x / SD`:

- `sz`: score statistic `Σ_d S_d / sqrt(Σ_d S_d²)` with `S_d = Σ (hit − lm)·z` on date `d` (19 dates).
- `bos`: one-step slope `Σ (hit − lm)·z / Σ lm(1 − lm)·z²`.
- `ter`: terciles of `z` with `n`, `hit`, mean `lm`, mean `la`.
- `wf_dbrier`, `wf_z`: offset logistic on `logit(lm)` fitted on earlier dates, tested on Dec 10–16 and Dec 17–23; Brier change against the mid and its date-clustered z.

## Notes for whoever reuses this

- `jq` program text must stay on one line and hold no apostrophe. A missing closing parenthesis shows up as `unexpected INVALID_CHARACTER`, not as a parenthesis error.
- About 80% of spread legs in `legs_fl.jsonl` survive the join (4,328 of 5,376). The rest drop because the leg's team name does not equal the ESPN display name or because a side has fewer than 4 earlier games; the two causes were not separated.
- The transition count in step 1 (`TS + TD`) equals CLA-069's `tr10` exactly.
- Do not read the baseline probability `p0` in `wf.jsonl` as a price. It is trained on November and is 1–4 points low in December.
