# CLA-162 extracts and programs

Built 2026-12-27 with single-line `jq` only (Python and DuckDB are refused in the runner). Read-only on `data/`, on `research/loss_autopsy/` and on other reports' extracts. Nothing here reads a database or the network. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-162_scripts`, `R` for `research/claude_architect/reports`; type them in full where shell variables are refused.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `ts_feat.jsonl` | 2,589 | `CLA-119_scripts/kt_rows.jsonl`, `CLA-069_scripts/game_feats_2027.jsonl`, `CLA-069_scripts/pbp_game_2027.jsonl` | 2,224 game rows (Division I against Division I, Nov 1 to Dec 23, 2026) with strictly as-of suppression and pace-control features, then 365 team rows (`typ: "team"`) with the final-state values |
| `wf_tail.jsonl` | 62,784 | `ts_feat.jsonl` | Walk-forward tail-total test rows: 981 test games x 2 sides x 4 distances x 8 features |
| `pl_rows.jsonl` | 6,370 | `ts_feat.jsonl`, `CLA-069_scripts/game_feats_2027.jsonl` | NCAAB player-games (5+ earlier games, 24+ mean minutes, 10+ mean points) with the opponent's suppression features |
| `cla162_tempo_shadow_proto.py` | | report section 10 | Prototype shadow emitter. **Not executed** (Python is refused in this runner). First test: `--selftest` must print `selftest ok` |

## Fields in `ts_feat.jsonl`

Game rows carry the CLA-119 fields (`id`, `day` Eastern date, `dayn`, `hi`, `ai`, `lined`, `ou` DraftKings close, `tot`, `sp` favourite spread, `t40` possessions per 40 minutes, `P` expected pace from the as-of tempo twin, `th`, `ta` as-of tempo effects, `muT`) plus:

| Key | Definition (all from games on earlier Eastern dates only) |
|---|---|
| `aph`, `apa` | This game's mean offensive possession length in seconds, home and away (realised, not a feature) |
| `slh`, `sla`, `tvh`, `tva`, `ph`, `pa` | This game's steals, turnovers and possessions (realised) |
| `muA`, `muS`, `muN` | League mean possession length, steals per possession, non-steal turnovers per possession |
| `Oh`, `Oa` | Offensive possession-length effect: seconds this offence adds to a possession against an average defence |
| `Dh`, `Da` | Defensive possession-length effect: seconds this defence adds to an average opponent's possession (the suppression measure) |
| `n2h`, `n2a` | Earlier games behind those effects |
| `xaph`, `xapa` | Expected possession length of each offence in this game: `muA + O_offence + D_defence` |
| `dsup`, `osl` | `Dh + Da`, `Oh + Oa` |
| `ixT` | `th * ta`, the tempo product |
| `ch`, `ca`, `cx` | Team pace-control coefficient and the game term `(ch - ca) * (th - ta) / 2` |
| `stfh`, `stfa` | Steals forced per opponent possession, shrunk to the league rate with 700 possessions of prior |
| `stah`, `staa` | Steals allowed per own possession, same shrinkage |
| `sx` | Expected steals per possession in this game: `(stfh + staa + stfa + stah) / 2 - muS` |
| `nx` | The same for non-steal turnovers |
| `schh`, `scha` | Raw mean tempo minus adjusted tempo (`rawT - (muT + t)`) |
| `pres`, `r` | `t40 - P` and `tot - ou` (outcomes) |

Team rows: `id`, `n`, `O`, `D`, `rawT`, `stf`, `sta`, `nstf`, `nsta` (unshrunk season-to-date rates).

Order matters in the build: features for a date are written before that date's games are appended to the state, so a game never sees its own result or a same-date result.

## Build program for `ts_feat.jsonl` (verbatim, one line)

```
jq -s -c 'def gs($L; $muA): reduce ($L | keys_unsorted[]) as $i (.; . as $c | $L[$i] as $g | ($g | length) as $n | .O[$i] = (($g | map(.ao - $muA - ($c.D[.o] // 0)) | add) / ($n + 3)) | .D[$i] = (($g | map(.ad - $muA - ($c.O[.o] // 0)) | add) / ($n + 3))); def tf($g; $muS; $muN; $muT; $t): ($g // []) as $g | ($g | length) as $n | if $n == 0 then {n: 0, rawT: null, stf: $muS, sta: $muS, nstf: $muN, nsta: $muN, c: 0, sched: 0} else {n: $n, rawT: (($g | map(.t) | add) / $n), stf: ((($g | map(.sf) | add) + $muS * 700) / (($g | map(.op) | add) + 700)), sta: ((($g | map(.sa) | add) + $muS * 700) / (($g | map(.p) | add) + 700)), nstf: ((($g | map(.otv - .sf) | add) + $muN * 700) / (($g | map(.op) | add) + 700)), nsta: ((($g | map(.tv - .sa) | add) + $muN * 700) / (($g | map(.p) | add) + 700)), c: (($g | map(.res * .x) | add) / (($g | map(.x * .x) | add) + 20))} | .sched = (.rawT - ($muT + $t)) end; (map(select(.agg != null)) | reduce .[] as $p ({}; .[$p.id] = ($p.agg | map_values(.sL)))) as $SL | (map(select(.pace40 != null and .h.act != null and .a.act != null)) | reduce .[] as $g ({}; .[$g.id] = {h: $g.h.act, a: $g.a.act})) as $ACT | [.[] | select(.typ == "g") | select($ACT[.id] != null and $SL[.id] != null) | $ACT[.id] as $a | $SL[.id] as $s | select($a.h.ln > 0 and $a.a.ln > 0 and $s[.hi] != null and $s[.ai] != null) | {id, day, dayn, hi, ai, lined, ou, tot, sp: .sp_fav, fav, ot, neutral, t40, P, th, ta, muT, nh, na, aph: ($a.h.ls / $a.h.ln), apa: ($a.a.ls / $a.a.ln), ph: $a.h.n, pa: $a.a.n, tvh: $a.h.tov, tva: $a.a.tov, slh: $s[.hi], sla: $s[.ai]}] | sort_by(.dayn) | group_by(.dayn) | reduce .[] as $day ({L: {}, sA: 0, nA: 0, sS: 0, sT: 0, sP: 0, O: {}, D: {}, out: []}; (if .nA > 0 then .sA / .nA else 16.5 end) as $muA | (if .sP > 0 then .sS / .sP else 0.095 end) as $muS | (if .sP > 0 then (.sT - .sS) / .sP else 0.08 end) as $muN | .L as $L | (gs($L; $muA) | gs($L; $muA) | gs($L; $muA) | gs($L; $muA)) | . as $st | .out += [$day[] | . as $g | tf($L[$g.hi]; $muS; $muN; $g.muT; $g.th) as $H | tf($L[$g.ai]; $muS; $muN; $g.muT; $g.ta) as $A | ($st.O[$g.hi] // 0) as $Oh | ($st.D[$g.hi] // 0) as $Dh | ($st.O[$g.ai] // 0) as $Oa | ($st.D[$g.ai] // 0) as $Da | $g + {muA: $muA, muS: $muS, muN: $muN, Oh: $Oh, Dh: $Dh, Oa: $Oa, Da: $Da, n2h: $H.n, n2a: $A.n, xaph: ($muA + $Oh + $Da), xapa: ($muA + $Oa + $Dh), dsup: ($Dh + $Da), osl: ($Oh + $Oa), ixT: ($g.th * $g.ta), ch: $H.c, ca: $A.c, cx: (($H.c - $A.c) * ($g.th - $g.ta) / 2), sx: (($H.stf + $A.sta + $A.stf + $H.sta) / 2 - $muS), nx: (($H.nstf + $A.nsta + $A.nstf + $H.nsta) / 2 - $muN), stfh: $H.stf, stfa: $A.stf, stah: $H.sta, staa: $A.sta, schh: $H.sched, scha: $A.sched, pres: ($g.t40 - $g.P), r: (if $g.lined then $g.tot - $g.ou else null end)}] | reduce $day[] as $g (.; .L[$g.hi] += [{o: $g.ai, t: $g.t40, ao: $g.aph, ad: $g.apa, sf: $g.slh, sa: $g.sla, p: $g.ph, op: $g.pa, tv: $g.tvh, otv: $g.tva, res: ($g.t40 - $g.P), x: (($g.th - $g.ta) / 2)}] | .L[$g.ai] += [{o: $g.hi, t: $g.t40, ao: $g.apa, ad: $g.aph, sf: $g.sla, sa: $g.slh, p: $g.pa, op: $g.ph, tv: $g.tva, otv: $g.tvh, res: ($g.t40 - $g.P), x: (($g.ta - $g.th) / 2)}] | .sA += $g.aph + $g.apa | .nA += 2 | .sS += $g.slh + $g.sla | .sT += $g.tvh + $g.tva | .sP += $g.ph + $g.pa)) | . as $f | ($f.out[]), ($f.L | to_entries[] | .key as $i | .value as $g | {typ: "team", id: $i, n: ($g | length), O: ($f.O[$i] // 0), D: ($f.D[$i] // 0), rawT: (($g | map(.t) | add) / ($g | length)), stf: (($g | map(.sf) | add) / ($g | map(.op) | add)), sta: (($g | map(.sa) | add) / ($g | map(.p) | add)), nstf: (($g | map(.otv - .sf) | add) / ($g | map(.op) | add)), nsta: (($g | map(.tv - .sa) | add) / ($g | map(.p) | add))})' R/CLA-119_scripts/kt_rows.jsonl R/CLA-069_scripts/game_feats_2027.jsonl R/CLA-069_scripts/pbp_game_2027.jsonl > S/ts_feat.jsonl
```

Runs in a few seconds. Steals come from the play-by-play extract (`agg[team].sL`, possessions that began with that team's steal).

## Other passes (single `jq -s` programs; definitions)

Every standard error is clustered by date: the per-date sums of the score or of the centred difference are squared and added. `z` is the estimate divided by that standard error.

| Pass | Report section | Definition |
|---|---|---|
| Fidelity | 3.2 | Pearson correlation of team rows (6+ games) with the Dec 26 KenPom snapshot joined on `espn_id` (`CLA-051_scripts/kenpom_wide_2026-12-26.jsonl`) |
| Possession-length model | 4.1 | Two rows per game (offence against defence): realised length minus `muA` on `O`, on `D`, on `O + D`; the residual on `O * D` and on `D` within fast (`O < -0.5`) and slow (`O > 0.5`) offences |
| Residual slopes | 4.2, 5.1 | OLS of `pres`, `r`, `abs(r)` on each feature over the 1,414 games where both teams had 4+ earlier games |
| Walk-forward tails | 5.2 | Folds start at `dayn` 20786, 20793, 20800, 20807 (Nov 29, Dec 6, 13, 20); training = all earlier feature-set games. NO Over + k hits when `r <= k`; YES Over - k hits when `r >= -k`; k in 10, 15, 20, 25. Baseline = pooled training rate. Challenger = logistic `a + b*z`, ridge 4 on `b`, 12 Newton steps from `a = logit(rate)`, `b = 0`, feature standardised on the training rows |
| Kalshi total legs | 6.1 | `CLA-119_scripts/kal_tot2.jsonl` joined on `gid`; ask 90 cents or more; one leg per game and side = `group_by(.gid + .sd) | map(min_by(.soff))`; one-parameter logistic slope with offset `logit(mid)`, 8 Newton steps |
| Spread and moneyline legs | 6.2 | `CLA-090_scripts/legs_fl.jsonl`, `s == "ncaab"`, ask 90 cents or more, one leg per game and market (`min_by(.la)`); heavy favourites from `CLA-061_scripts/feat.jsonl` (`p >= 0.85`, win = `mres + sp > 0`) |
| Steal flag | 7 | Flag = `sx` at or above the 67th percentile of the training games (walk-forward) or at or above 0.10333, the 67th percentile of games before Dec 3 (real legs). Difference of hit rates with date-clustered error; half-month holdout fits the mid adjustment on Dec 3 to 13 and scores Dec 14 to 23 |
| Placed legs | 7.5 | `research/loss_autopsy/legs_all.jsonl`, `market == "KXNCAAMBTOTAL"`, graded hit or miss; event part of the ticker mapped to the ESPN id through `legs_fl.jsonl`; unique by ticker and side; game-clustered error |
| NCAAB player legs | 8.1 | `pl_rows.jsonl`: floors `pts >= ceil(0.5*mp)` and `ceil(0.35*mp)`, ceiling `pts <= floor(1.8*mp)`, rebounds likewise for `mr >= 6`. Market-controlled version: families from `CLA-069_scripts/legs_p_v3.jsonl` joined on game and athlete; stage 1 logistic on `imp_rel`, stage 2 one-parameter slope on the feature with the stage 1 score as offset, both fitted on the training folds only |
| NBA real legs | 8.2 | `CLA-053_scripts/nba_panel_box.jsonl` joined on `gid` to `CLA-085_scripts/nba_feat.jsonl` (both teams 5+ earlier games); opponent pace = opponent as-of pace minus the league mean; ask 90 cents or more; one leg per game, player and market (`min_by(.ask)`); slope with offset `logit(ask)` |
| NBA, NFL, NCAAF totals | 9 | `CLA-085_scripts/nba_feat.jsonl`; `CLA-086_scripts/nfl_feat.jsonl` (`pace`, 2020 to 2026); `CLA-086_scripts/cfb_team_plays.jsonl` with `CLA-062_scripts/gx.jsonl` (as-of mean plays run and plays faced, 2+ earlier games each) |
| Dabble | 9.4 | `CLA-088_scripts/legs_u.jsonl`, `lg == "nba"`, joined on `ev`; signed opponent pace; offset `logit(pf)` |

## Traps met

- `StlRate` in the KenPom `misc27.csv` is the defence's steals per opponent possession (0.998 with the twin's forced rate); `OppStlRate` is steals suffered (0.997 with the allowed rate). The names read the other way round at first sight.
- A raw tercile table made opponent suppression look like a 4-point effect on NCAAB player points floors. With the market-implied team total in the baseline the walk-forward gain is zero. Check any unpriced-leg effect against an implied team total before reporting it.
- A walk-forward logistic can miss an effect that a walk-forward flag shows, when the early training folds carry a slope near zero. Report both.
- `legs_all.jsonl` has a null `line` on 103 of 265 unique NCAAB total legs; parse it with `tonumber? // null`.
- Ticket-level and leg-level views of the placed legs disagree (section 7.5): flagged legs missed far more often per leg, yet the share of tickets with a miss is the same, because tickets held fewer flagged legs.
