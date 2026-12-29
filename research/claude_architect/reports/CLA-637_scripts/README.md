# CLA-637 scripts — Live and Sharp-Market Integration: By sport

All numbers in the report were produced by the inline `jq` programs below, run from `/workspace/master-betting`.
`python3 script.py` needed approval in this runner, so `cla637_by_sport_live_gate.py` is an **unexecuted** standard-library port.
No SQLite database was opened. Every input row has a game date before Dec 27, 2026 (holdout sealed).

## Files

| File | What it is |
|---|---|
| `rows.jsonl` | 220,855 pre-tip tracker quote rows from `research/forward_tracker/log.jsonl` with `tip < 2026-12-27` and `logged_at < tip`. Fields: `l` leg (`ticker:side`), `s` sport, `mk` market, `g` ESPN game id, `tip`/`t` epoch seconds (PT clock written as Z, consistent offset), `a` ask, `b` bid, `cp` production `cal_p`. |
| `legs637.jsonl` | 32,356 settled legs (NBA 15,312, NCAAB 14,615, NHL the rest): first and last pre-tip quote (`t0,a0,b0`, `t1,a1,b1,cp1`), quote count `n`, side `sd`, outcome `y` from `results.jsonl` (`finalized`, result yes/no). |
| `res_t1_quote_age.json` | T1: hit − last mid by quote-age bucket of the last pre-tip quote, by sport, all 80–99¢ and 85¢+. |
| `res_t1b_dropout_vs_outage.json` | T1b: stale legs split into "dropout" (leg stopped being quoted while its game kept updating) and "whole game stale". |
| `res_t1c_dropout_splits.json` | T1c: dropout legs by side, lag (60–180 / 180+ min behind the game's newest quote) and market. |
| `res_t1d_prop_gate.json` | T1d: pooled NBA+NHL prop gate G_DROP (age > 90 and game-lag > 180 min), stability halves, 85¢+/96¢+ cells, and the 13 NHL YES dropouts. |
| `res_t1e_prop_gate_tight.json` | T1e: G_DROP restricted to width ≤ 5¢ (−1.18 pp, z −1.33), by sport, 96¢+ cell. |
| `res_t1f_width_robustness.json` | T1f: wide-quote counts by sport; age buckets on tight quotes; wide-quote residuals; NHL drift buckets on tight quotes. |
| `res_t1g_wide_split.json` | T1g: wide quotes split into one-sided (bid < 0.30, anchor = ask), 5–10¢ and > 10¢. |
| `res_t2_drift_buckets.json` | T2: Kalshi mid drift (last − first pre-tip mid) buckets, hit − first mid and hit − last mid, Brier of each. |
| `res_t2b_drift_wf.json` | T2b: walk-forward momentum coefficient λ (prior dates only) and OOS ΔBrier vs last mid. |
| `res_t3_ncaab_total_steam.json` | T3: NCAAB DraftKings total open→close move vs final − close residual (2,233 games). |
| `res_t3_nfl_total_steam.json` | T3: NFL Odds API total open→close move vs residual (801 games, 2024–2026). |
| `cla637_by_sport_live_gate.py` | Unexecuted prototype of the by-sport gate table and shadow writer (§6 of the report). |

## Programs

Mid convention everywhere: `mid(a;b) = (a+b)/2 if b >= 0.30 else a` (standing CLA-470 anchor). Game-clustered SE = sqrt(Σ_g (Σ residual)²)/n.

Extract (one pass, about 1 minute):

```
jq -c 'select(.tip < "2026-12-27") | {l:.leg, s:.sport, mk:.market, g:.game_id, tip:(.tip[0:19]+"Z"|fromdateiso8601), t:(.logged_at[0:19]+"Z"|fromdateiso8601), a:.ask, b:.bid, cp:.cal_p} | select(.t < .tip)' research/forward_tracker/log.jsonl > rows.jsonl
```

Per-leg panel with outcomes:

```
cat research/forward_tracker/results.jsonl rows.jsonl | jq -n -c 'reduce inputs as $r ({R:{},L:{}}; if $r.ticker then (if $r.status=="finalized" and ($r.result=="yes" or $r.result=="no") then .R[$r.ticker]=$r.result else . end) else (.L[$r.l] as $o | if $o == null then .L[$r.l]={l:$r.l,s:$r.s,mk:$r.mk,g:$r.g,tip:$r.tip,n:1,t0:$r.t,a0:$r.a,b0:$r.b,t1:$r.t,a1:$r.a,b1:$r.b,cp1:$r.cp} else .L[$r.l] = ($o | .n += 1 | if $r.t < .t0 then .t0=$r.t|.a0=$r.a|.b0=$r.b else . end | if $r.t >= .t1 then .t1=$r.t|.a1=$r.a|.b1=$r.b|.cp1=$r.cp else . end) end) end) | .R as $R | .L[] | (.l|split(":")) as $p | select($R[$p[0]] != null) | .sd=$p[1] | .y=(if $R[$p[0]]==$p[1] then 1 else 0 end)' > legs637.jsonl
```

T1 / T1b / T1c / T1d / T2 / T2b / T3 programs are the single-line `jq -s` programs recorded verbatim in the session; their structure:

- T1: `map(.m1=mid(.a1;.b1) | .age=((.tip-.t1)/60)) | select 0.80 <= m1 <= 0.99 | bucket age at 30/90/240 min | group_by(sport) | stats`.
- T1b: add `glag = (max t1 over the game's legs − t1)/60`; class `fresh` (age ≤ 90), `dropout_game_fresh` (age > 90 and glag > 60), `whole_game_stale` (age > 90, glag ≤ 60).
- T1d: gate `G_DROP = age > 90 and glag > 180`, NBA+NHL only; halves split at Dec 14 (PT game date = `(tip − 28800)|todate[0:10]`); date-clustered SE as well as game-clustered.
- T2: legs with age ≤ 90 and span `t1 − t0` ≥ 120 min; drift `d = m1 − m0` buckets at ±1¢ and ±3¢.
- T2b: for each PT date D with at least 3 prior dates in the sport, `λ_D = Σ_prior (y − m1)·d / Σ_prior d²`; `p = clip(m1 + λ_D·d, 0.01, 0.995)`; ΔBrier = mean[(y − p)² − (y − m1)²], game-clustered.
- T3: `x = close − open` total, `r = final − close`; OLS slope of r on x with its t; tail shares of r ≥ +15 / ≤ −15 (NCAAB).
