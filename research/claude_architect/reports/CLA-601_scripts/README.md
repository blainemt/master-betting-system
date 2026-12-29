# CLA-601 scripts: receiver role (NFL-11) × live sharp-market, injury news and in-game state

Written 2026-12-28 by Claude Architect worker 6. Python and DuckDB were refused in this runner (`python3 -c "print(1)"` needed approval), so every number in the report came from single-line `jq` programs run with absolute paths. `receiver_live_gate.py` is a prototype that has **not been executed**. The halftime extract was built by a fork; its programs are in `README_half.md`.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`, `S/` = `R/CLA-601_scripts/`.

No SQLite file was opened. No game dated 2026-12-27 or later is in any output. `legs601.jsonl` stops at 2026 week 16 rows that were already in CLA-227's `wf_legs.jsonl` (built 2026-12-27 from games before the seal). The halftime extract drops every event dated Dec 27 or later.

## Inputs (read-only)

- `R/CLA-227_scripts/wf_legs.jsonl`: 34,428 walk-forward WR/TE legs, 2023–2026, ten classes. `p` is the CLA-081 M2 rung probability, which already uses the closing spread, the closing total and the teammate-vacancy terms. The role flags `f.deep / shallow / part / lowrel` use cuts from earlier seasons only.
- `R/CLA-081_scripts/feat.jsonl`: as-of features per player-game. `vac` = summed last-4-game target share of teammates (≥ 8% share) who did not dress. `vacf` = the part of `vac` from teammates who played the previous game (a fresh absence). Who dressed is known at the T-90 inactives list.
- `R/CLA-591_scripts/glx.jsonl`: 1,678 team-games, 2021–2023, with consensus and Pinnacle open-to-close implied-team-total moves (`mv`, `mvp`), the total move `tlmv`, a starter-change flag `ok`, close age `cage` and Pinnacle last-update age `plu`.
- `R/CLA-416_scripts/rec_legs_l8.jsonl`: 479 real Kalshi receiving ticket-legs, Dec 14–26 2026.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `legs601.jsonl` | 34,428 | `wf_legs` + `tm, vac, vacf, sh4, fav, tot, sn1, vol4` + `mvx` (the glx move block, 2023 only: 9,054 legs) |
| `a1_steam_role_2023.json` | 4 | Hit − p by ITT move bin (≤ −1 / flat / ≥ +1) × role flag; starter change; total move ±2 |
| `a3_vac_role.json` | 6 | Hit − p by vacancy bin (none / old / fresh < 0.15 / fresh ≥ 0.15) × role flag |
| `a3b_fresh_by_season.json` | 6 | NO classes: fresh vs no-fresh by season; fresh × last-4 share split at 0.18 |
| `a4_wf_fresh_offset.json` | 4 | Walk-forward logit offset for fresh vacancy on NO_tight legs (expanding train, test 2024/2025/2026) |
| `a5_fresh_contrast.json` | 2 | Pooled fresh vs no-fresh contrast, p ≥ 0.93 subset, role and position splits, vacf histogram |
| `a6_live_half.json` | 1 | Halftime state table: train weeks ≤ 11, test weeks ≥ 12; halftime-score script split |
| `half*.jsonl`, `README_half.md` | — | Fork's halftime extract (95 games of 2026) and leg join |
| `legs_mv2426.jsonl` | 25,321 | 2024–26 legs + CLA-594 `team_game_moves.jsonl` early move `mv = itt_c − itt_e`, late move `mvl = itt_c − itt_b`, `qchg` |
| `a7_steam_oos_2426.json` | 4 | Out-of-sample H1 (deep × up), H2 (fresh × dn), H3 (starter change), move bins, late moves |
| `a8_h2_fresh_itt_drop.json` | 2 | H2 pooled 2023–26, by position, fresh ≥ 0.15, frozen 2023 offset scored on 2024–26 |

**J2 join (2024–26)**
```
cat R/CLA-594_scripts/team_game_moves.jsonl S/legs601.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, L:[]}; if ($r|has("itt_e")) then .G[$r.g+"|"+$r.tm] = {e:$r.itt_e, b:$r.itt_b, c:$r.itt_c, q:$r.qchg} else (if $r.s >= 2024 then .L += [$r] else . end) end) | .G as $G | .L[] | . as $l | ($G[$l.g+"|"+$l.tm]) as $x | select($x != null and $x.e != null and $x.c != null) | {c, i, p, y, mk, s, w, g, pid, tm, k, f, vacf, sh4, mv: ($x.c - $x.e), mvl: (if $x.b == null then null else ($x.c - $x.b) end), qchg: $x.q}' > S/legs_mv2426.jsonl
```
**A7** uses the `cl` helper with a null guard over `legs_mv2426.jsonl`: `H1_deep_up` = `f.deep and mv >= 1`; `H2_fresh_dn` = `vacf > 0 and mv <= -1`; `H3_qchg` = `qchg == true`; by-season splits; `late_dn/up` on `mvl`; `fresh_flat`, `fresh_up`.
**A8** streams `legs601.jsonl` (2023, `mv` from `mvx.mv`) and `legs_mv2426.jsonl` together, keeps NO_tight legs with `vacf > 0 and mv <= -1`, fits the logit offset `fitb` on 2023 and scores the paired Brier difference on 2024–26 (same `fitb` as A4).

## Programs (exactly as run, single line each)

Cluster helper used by every cell (team-game clusters):
```
def cl: (group_by(.g+"|"+.tm) | map({a:(map(.y - .p)|add), n:length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.a)|add)/$N) as $m | {n:$N, tg:($C|length), hit:((map(.y)|add)/$N*1000|round/10), p:((map(.p)|add)/$N*1000|round/10), d:($m*1000|round/10), se:((($C|map((.a - $m*.n)*(.a - $m*.n))|add)|sqrt)/$N*1000|round/10)};
```

**J1 join**
```
cat R/CLA-081_scripts/feat.jsonl R/CLA-591_scripts/glx.jsonl R/CLA-227_scripts/wf_legs.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, G:{}, L:[]}; if ($r|has("c")) then .L += [$r] elif ($r|has("oi")) then .G[$r.g+"|"+$r.tm] = {mv:$r.mv, mvp:$r.mvp, tlmv:$r.tlmv, oi:$r.oi, ci:$r.ci, ok:$r.ok, cage:$r.cage, plu:$r.plu} elif ($r|has("f")) and ($r.k != "RB") then .F[$r.g+"|"+$r.pid] = {tm:$r.tm, vac:$r.f.vac, vacf:$r.f.vacf, sh4:$r.f.sh4, fav:$r.f.fav, tot:$r.f.tot, sn1:$r.f.sn1, vol4:$r.f.vol4, tgt:$r.tgt} else . end) | .F as $F | .G as $G | .L[] | . as $l | ($F[$l.g+"|"+$l.pid]) as $x | select($x != null) | $l + {tm:$x.tm, vac:$x.vac, vacf:$x.vacf, sh4:$x.sh4, fav:$x.fav, tot:$x.tot, sn1:$x.sn1, vol4:$x.vol4} + {mvx: ($G[$l.g+"|"+$x.tm] // null)}' > S/legs601.jsonl
```
All 34,428 legs matched `feat`; 9,054 of the 9,107 2023 legs matched a glx move.

**A3 vacancy × role** (`a3_vac_role.json`)
```
jq -s -c '<cl>; def vb: if .vacf >= 0.15 then "F15" elif .vacf > 0 then "F0" elif .vac > 0 then "OLD" else "none" end; group_by(.c) | map(.[0].c as $c | {c:$c, cells: (group_by(vb) | map({v:(.[0]|vb), all:cl, part:(map(select(.f.part))|if length>0 then cl else null end), deep:(map(select(.f.deep))|if length>0 then cl else null end), lowrel:(map(select(.f.lowrel))|if length>0 then cl else null end)}))}) | .[] | select(.c | test("tight|YES"))' S/legs601.jsonl
```

**A3b by season** (`a3b_fresh_by_season.json`): same `cl` (without `tg`); per NO class: `fresh_by_s` = `vacf > 0` grouped by `.s`, `nofresh_by_s` = `vacf == 0`, `fresh_hi_share` = `vacf > 0 and sh4 >= 0.18`, `fresh_lo_share` = `vacf > 0 and sh4 < 0.18`.

**A1 steam × role, 2023** (`a1_steam_role_2023.json`)
```
jq -s -c '<cl with null guard>; def mb: if .mvx.mv <= -1 then "dn" elif .mvx.mv >= 1 then "up" else "flat" end; map(select(.mvx != null and (.c|test("tight|YES_floor")))) | group_by(.c) | map({c:.[0].c, by_mv: (group_by(mb) | map({mv:(.[0]|mb), all:cl, deep:(map(select(.f.deep))|cl), shallow:(map(select(.f.shallow))|cl), part:(map(select(.f.part))|cl), fresh:(map(select(.vacf>0))|cl)})), starter_change:(map(select(.mvx.ok == 0))|cl), tl_up2:(map(select(.mvx.tlmv >= 2))|cl), tl_dn2:(map(select(.mvx.tlmv <= -2))|cl)})' S/legs601.jsonl
```

**A4 walk-forward offset** (`a4_wf_fresh_offset.json`)
```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + (0 - .|exp)); def fitb($r): reduce range(0;12) as $i (0; . as $b | ($r | map((.p|lg) + $b | sg)) as $q | ([range(0; $r|length)] | map($r[.].y - $q[.]) | add) as $gr | ($q | map(. * (1 - .)) | add) as $h | $b + $gr/$h); def ev($b): map(. + {q: ((.p|lg) + $b | sg)}) | (group_by(.g+"|"+.tm) | map({dd: (map((.q - .y)*(.q - .y) - (.p - .y)*(.p - .y)) | add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.dd)|add)/$N) as $m | {n:$N, hit:..., p:..., q:..., brier_p:..., brier_q:..., dbrier_x1e4:($m*100000|round/10), se_x1e4:(...)}; . as $A | ["NO_tight_rec","NO_tight_recy"][] as $c | [["fresh", "x"], ["fresh_lowshare", "y"]][] as $v | ($A | map(select(.c == $c and .vacf > 0 and (if $v[0] == "fresh" then true else .sh4 < 0.18 end)))) as $S | {c:$c, v:$v[0], folds: [2024,2025,2026 | . as $T | ($S|map(select(.s < $T))|fitb(.)) as $b | {T:$T, b:($b*1000|round/1000)} + ($S|map(select(.s == $T))|ev($b))], pooled_test: (...same paired Brier difference over the three test folds...)}' S/legs601.jsonl
```
`dbrier_x1e4` is (Brier with offset − Brier without) × 10⁴: negative is better.

**A5 pooled contrast** (`a5_fresh_contrast.json`): `cl` over `NO_tight_*` for `vacf > 0`, `vacf == 0`, both at `p >= 0.93`, fresh × part / deep / shallow, fresh by position `k`, and a 0.05-wide `vacf` histogram.

**R1 real December legs** (printed, not saved)
```
cat R/CLA-081_scripts/feat.jsonl R/CLA-416_scripts/rec_legs_l8.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, L:[]}; if ($r|has("combo")) then .L += [$r] elif ($r.s == 2026) then .F[$r.pid+"|"+($r.t|tostring)] = {vac:$r.f.vac, vacf:$r.f.vacf, sh4:$r.f.sh4} else . end) | .F as $F | .L | map(. + ($F[(.pid // "x")+"|"+((202600 + .wk)|tostring)] // {vacf:null})) | map(select(.o == "hit" or .o == "miss")) | map(. + {y:(if .o == "hit" then 1 else 0 end)}) | group_by([.s, (if .vacf == null then "nf" elif .vacf > 0 then "fresh" else "none" end)]) | map({side:.[0].s, v:(...), n:length, games:(map(.g)|unique|length), ask:(mean ask), hit:(mean y)}) | .[]'
```

**A6 halftime live update** (`a6_live_half.json`): rung `rk` from `i` (`rec` [2,3,4,5,6,8,10], `recy` [15,25,40,50,75,100,125]); halftime fraction bucket `fb` of `x1/rk` (`f0`, `f01` < 0.25, `f25`, `f50`, `f75`, `f100` ≥ 1). Train = 2026 weeks ≤ 11, test = weeks ≥ 12. Live `q` = train cell hit rate shrunk to the leg's `p` with weight `n/(n+20)`. Script split: halftime margin ≤ −7 / ≥ +7 / close × hot (≥ 0.5 of the rung) / cold.

## Traps found

- `group_by(vb)` inside a `map` where `vb as $v` is bound against the array raises "Cannot index array with string"; bind the label from `.[0]`.
- Classes nest: the same player-game can appear in `NO_tight`, `NO_r4` and `NO_r5`. Count tests and quote headline cells from `NO_tight` only.
- `vacf` is known at the T-90 inactives list, not at an early-morning placement. A pre-placement port must rebuild it from the injury report (Out/Doubtful) and treat Questionable as unresolved.
- The halftime extract only holds player-games with at least one target (inherited from CLA-227), so zero-at-half YES hit rates are upper bounds.
