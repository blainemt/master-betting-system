# CLA-629 scripts: CSW % (MLB-01) live and sharp-market integration

All programs ran inline in jq on 2026-12-28 (05:42–06:10 PT) in the parallel runner. `python3` was refused, so `csw629_live_sharp_gate.py` is an **unexecuted** port. `R` = `/workspace/master-betting/research/claude_architect/reports`. Absolute paths were used on both sides of every redirect.

## Files

| File | Rows | What |
|---|---|---|
| `k_path_2026.jsonl` | 28,034 | Decoded Kalshi `KXMLBKS` leg price path from `R/CLA-166_scripts/kalshi_k_legs_2026_c.parquet`: tip_ts, quote_ts, pre bid/ask, min pre bid/ask, ask at 60 min, bid/ask at 6 h, candle count, result. Decode: `README_decode_path.md`; checks: `k_path_decode_checks.txt` (every dictionary and page check true; nulls: 46 in `yes_ask_60m`, 870 in `yes_ask_6h` and `yes_bid_6h`, 0 elsewhere) |
| `legs629_rest.jsonl` | 26,098 | `R/CLA-350_scripts/legs350.jsonl` rows with an as-of reading, plus days of rest, expected batters, realized batters from `R/CLA-255_scripts/asof.jsonl` |
| `legs629_path.jsonl` | 26,076 | `legs629_rest` joined to `k_path_2026` on date, game, pitcher, rung (22 not matched; all 26,076 pass `chk` = pre ask and result identical in both sources) |
| `g629_steam.jsonl` | 4,560 | `R/CLA-444_scripts/g444.jsonl` (both starters as-of CSW, 2023–2025) joined through `R/CLA-352_scripts/g352.jsonl` (game_pk to date, runs, close total) to `R/CLA-046_scripts/sbr_clean.jsonl` (open total `tol`/`top`) on date, home runs, away runs, close total; keys seen twice in SBR dropped |
| `shadow_cla629_2026_replay.jsonl` | 26,076 | Stage S1 output, schema `cla629.mlb01.live_sharp.leg.v1`, graded (`y`) |
| `csw629_live_sharp_gate.py` | — | Python port of S1 plus the live re-price spec. Not executed |

## Programs (bodies as run)

**J1 rest join** → `legs629_rest.jsonl`

```
cat R/CLA-255_scripts/asof.jsonl R/CLA-350_scripts/legs350.jsonl | jq -n -c 'def days(a;b): (((a+"T00:00:00Z")|fromdateiso8601) - ((b+"T00:00:00Z")|fromdateiso8601))/86400; reduce inputs as $r ({a:{},l:[]}; if ($r|has("game_pk")) then (if $r.season == 2026 and $r.last_prior_date != null then .a[($r.game_pk|tostring)+"_"+($r.pitcher|tostring)] = {rest: days($r.game_date; $r.last_prior_date), bfe:$r.bf_exp, apa:$r.act_pa, nps:$r.n_prior_starts} else . end) else .l += [$r] end) | .a as $a | .l[] | . as $q | ($a[($q.gp|tostring)+"_"+($q.pid|tostring)]) as $x | select($x != null) | {d,gp,pid,r,y,mid,bid,ask,csw,sw,ks,bf,rest:$x.rest,bfe:$x.bfe,apa:$x.apa}'
```

**J2 path join** → `legs629_path.jsonl`: `cat k_path_2026.jsonl legs629_rest.jsonl | jq -n -c` with a `reduce` keyed on `date|game_pk|pitcher|rung` (duplicates marked and dropped), emitting each rest row plus `a6, b6, a60, qts, tip, minask, nc, chk`.

**J3 total join** → `g629_steam.jsonl`: `cat sbr_clean.jsonl g352.jsonl g444.jsonl | jq -n -c` with one `reduce` that dispatches on `has("mlc")` (SBR), `has("vn")` (g352) and `has("c2")` (g444); emits the g444 row plus `tol`, `top`.

**S1 shadow stage** → `shadow_cla629_2026_replay.jsonl` (one line; precedence REQUOTE > SKIP_ROLE > SHADOW_NO_READING > ELIGIBLE_AT_PRE_MID):

```
jq -c '((.tip - .qts)/60) as $age | (if .a6 != null and .b6 != null then ((.mid - (.a6+.b6)/2)*100|round) else null end) as $mv | (.rest) as $rest | ((.d[5:7] == "09") or (.d[5:7] == "10")) as $sept | (.mid >= 0.85) as $yf | (.mid <= 0.15) as $nc | {schema:"cla629.mlb01.live_sharp.leg.v1", slate_date:.d, game_pk:.gp, pitcher_id:.pid, rung:.r, side:(if $nc then "no" else "yes" end), p_leg:(if $nc then (1 - .mid) else .mid end), mid_pre:.mid, bid:.bid, ask:.ask, width_c:(((.ask - .bid)*100)|round), mid_6h:(if .a6 != null and .b6 != null then ((.a6+.b6)/2) else null end), move_6h_c:$mv, quote_age_min:$age, rest_days:$rest, csw_asof:.csw, swstr_asof:.sw, k_rate_asof:.ks, bf_exp:.bf, flags:([(if $age > 90 then "STALE_QUOTE" else empty end), (if $mv != null and ($mv|fabs) >= 4 then "STEAM_4C" else empty end), (if $rest != null and $rest >= 15 and $rest <= 60 then "IL_RETURN" else empty end), (if $rest != null and $rest <= 4 then "OPENER_OR_BULLPEN" else empty end), (if $sept then "SEPTEMBER" else empty end), (if .sw == null then "NO_CSW_READING" else empty end)]), action:(if $age > 90 then "REQUOTE" elif ($rest != null and $rest <= 4) then "SKIP_ROLE" elif .sw == null then "SHADOW_NO_READING" else "ELIGIBLE_AT_PRE_MID" end), csw_live_weight_cap:0.04, prot_status:"NO_MLB_PROT_K_SERIES_SHADOW_ONLY", y:.y}' legs629_path.jsonl
```

## Analysis passes (all `jq -s -c` over one file)

| Pass | Input | What |
|---|---|---|
| A1 day-form CSW | asof | Var(act_csw − csw_s) against mean binomial variance csw_s(1−csw_s)/pitches; starts with 50+ pitches; by season and by prior-start count; lag-1 residual correlation within pitcher-season |
| A2 slopes | asof | same-start slope of (K/PA − k_s) on (CSW − csw_s); cross-sectional slope of k_s on csw_s |
| A3 day-form K | asof | the A1 calculation on K/PA (15+ batters, 6+ prior starts); share of K excess variance carried by CSW excess times 1.28² |
| A4 rest outcomes | asof | short-outing rate (batters < expected − 6), batters gap, pitches, K residual by days of rest |
| B1 rest vs mid | legs629_rest | hit against mid by rest bucket for all rungs, YES at mid ≥ 0.85, NO at mid ≤ 0.15; date-clustered z |
| B2 miss attribution | legs629_rest | YES mid ≥ 0.85 misses and hits by realized batters faced |
| C1 pass-through | legs629_path | β = Σ(y − m6h)(mid − m6h)/Σ(mid − m6h)²; by move bucket hit against pre mid and 6 h mid; by half-season |
| C2 SwStr × steam | legs629_path | SwStr terciles (cuts from slates before June 1), move direction (±2c), high-minus-low residual against pre mid, two-group z |
| C3 timing | legs629_path | Brier of mid 6 h, ask 60 min, ask/mid pre; YES floor cost at each time; calibration by last-quote age and by candle count |
| D1 totals × CSW × steam | g629_steam | combined-CSW terciles (2023 cuts), total move ±0.5 run, over rate against close no-vig, residual net of the pooled over bias, high-minus-low z |
| S2 replay summary | shadow | by action and by flag, all rungs / YES 85 / NO 85, date-clustered z; stale-quote concentration by date, game, month, half |

Date-clustered z everywhere: sum residuals within slate date, z = Σ_d r_d / sqrt(Σ_d r_d²).
