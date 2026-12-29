# CLA-651 scripts: Dec 24 discovery "Verdict" × live/sharp/in-game state

Every analysis pass was one inline `jq` program run from `research/claude_architect/reports/` (A5 from `data/prewarm_pool/odds_cache/`). `python3` and `zcat` needed approval in this runner, so neither was used. `cla651_verdict_gate.py` is an **unexecuted** stdlib-only prototype of the shadow gate; it calls no API and reads no database.

Holdout: every graded row is from games before Dec 27, 2026. In-game Kalshi quotes are Dec 9–13 (`live_sides.jsonl`). Pregame tracker legs are Dec 3–26 (`st635.jsonl`). The Dec 28 04:31 PT odds cache was read for **quote timestamps only**. The `research/live_game/forward/dec27_*` folder was not opened.

## Inputs reused (no new extracts)

| File | From | Used for |
|---|---|---|
| `CLA-638_scripts/live_sides.jsonl` | CLA-638 (CLA-075 `kq_join` both sides, width class) | A1, A1b, A1c, A1d, A2 |
| `CLA-635_scripts/st635.jsonl` | CLA-635 (tracker legs with F/H/L quotes) | A4 |
| `research/live_game/forward/dec2{3,5,6}_*/tables.md` | Live-Game Model candle-grid grading (NBA) | A3 (read-only table lookup) |
| `data/prewarm_pool/odds_cache/game_{nba,nhl,nfl,ncaaf}.json` | prewarm 04:31 PT Dec 28 | A5 |
| `data/prewarm_pool/pool_20261226T1919.json`, `latest_pool.json` | prewarm | `sharp_info`/phase counts |

## Programs (exact bodies)

Shared definitions used in A1–A2. Note: `sr` is full-game regulation seconds remaining.

```
def reg: if .=="nba" then 2880 elif .=="ncaab" then 2400 else 3600 end;
def tb: if .sr == null then null elif .sr <= 0 then "e_ot0" elif .sr <= 300 then "d_last5" elif .sr <= 600 then "c_5to10" elif (.sr / (.l|reg)) <= 0.5 then "b_10toHalf" else "a_firstHalf" end;
def st($k): length as $n | (map(.y - .[$k])|add/$n) as $r | (group_by(.g)|map(map(.y - .[$k] - $r)|add)) as $c | {n:$n, g:($c|length), p:((map(.[$k])|add/$n*1000|round)/1000), hit:((map(.y)|add/$n*1000|round)/1000), res:(($r*1000|round)/10), se:(((($c|map(.*.)|add)|sqrt)/$n*1000|round)/10), br:((map(pow(.y-.[$k];2))|add/$n*100000|round)/100000), gm:(map(select(.y==0)|.g)|unique|length)};
```

**A1** (time-to-expiry calibration, mid and ask):
```
jq -s -c '<defs> map(select(.mid >= 0.85 and .mid <= 0.995 and .y != null) | . + {tb:tb}) | map(select(.tb != null)) | sort_by(.t) | group_by([.tk,.s,.tb]) | map(.[0]) | group_by(.tb) | map({tb:.[0].tb, mid:st("mid"), ask:st("a")})' CLA-638_scripts/live_sides.jsonl
```
Unit = first observation of each (ticker, side) inside each time bucket.

**A1b**: same filter with `late10` = `sr <= 600`, grouped by `[.l,.tb]`, `[.tb, price band]`, `[.m,.tb]`.

**A1c**: NHL only, grouped by `[.m,.tb]` and by date half (`t < 1797120000`), plus `exp_miss = Σ(1−mid)` and observed misses.

**A1d** (game-level, A1 filter without OT/zero): per league × bucket, observed games with ≥1 miss against `Σ_g (1 − min mid_g)` (perfect within-game correlation) and `Σ_g (1 − Π mid_g)` (independence).

**A2** (walk-forward): train = slate dates ≤ Dec 11, test = Dec 12–13. Offset per league × bucket = `Σ(y − mid)/(n + 50)` (ridge 50). Test arm `clip(mid + off, 0.5, 0.995)` vs mid. Brier delta with game-clustered SE.

**A4** (pregame last quote vs minutes to tip):
```
jq -s -c '<st def> map(select(.lm >= 0.85 and .lm <= 0.995 and .lw < 0.0501 and .lmin >= 0) | . + {lb:(if .lmin <= 10 then "a<=10" elif .lmin <= 30 then "b10-30" elif .lmin <= 60 then "c30-60" else "d60+" end)}) | group_by([.s,.lb]) | map({s:.[0].s, lb:.[0].lb} + st("lm")) | .[]' CLA-635_scripts/st635.jsonl
```

**A5** (per-book Odds API line age at fetch, fetch = 2026-12-28T12:31:01Z):
```
jq -c '("2026-12-28T12:31:01Z"|fromdateiso8601) as $f | [.[] | .commence_time as $ct | .sport_key as $sk | .bookmakers[] | .key as $bk | .markets[] | {sk:$sk, bk:$bk, mk:.key, age:(($f - (.last_update|fromdateiso8601))/60), lead_h:((($ct|fromdateiso8601) - $f)/3600)}] | {sk:(.[0].sk), rows:length, books:(map(.bk)|unique|length), age_p50:(map(.age)|sort|.[length/2|floor]), age_p90:(map(.age)|sort|.[(length*0.9)|floor]), age_max:(map(.age)|max), over30:(map(select(.age>30))|length)}' game_nba.json game_nhl.json game_nfl.json game_ncaaf.json
```

## Check values

- A1: first-obs sides 85–99.5c: 1,102 / 855 / 384 / 229 (first half / 10 min to half / 5–10 / last 5). Last-5 mid residual 0.0 pp (SE 2.9, 24 games).
- A1d NHL late10: 20 games, 1 with a miss; expected 2.2 (correlated) to 5.2 (independent).
- A2: train 1,240 sides / 27 games; test 1,223 / 25; Brier mid 0.071161, offset 0.071839, Δ +0.000677 (SE 0.000922).
- A4 NBA 10–30 min: n 1,360, hit 0.910 vs mid 0.906.
- A5 NHL: 606 market rows, 33 books, max age 6.9 min (betclic_fr).
