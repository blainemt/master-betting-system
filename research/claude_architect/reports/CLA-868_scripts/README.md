# CLA-868 scripts: live and sharp-market integration, "Findings" pass 3

Claude Architect worker 8, 2026-12-30 PT. Research and shadow spec only.

- Every number comes from an inline, single-line `jq` program run from the repo root with absolute paths. `python3` needs approval in this runner, so `cla868_timing_shadow.py` is a specification. It has **not been executed**, and neither have its tests.
- I opened no SQLite database (including `data/odds_hist.db`), no `-wal`/`-shm` file, no parquet and no protected app. I made no network call, order or RFQ, edited no production file, touched no daemon and ran no git command.
- **Holdout.** The tracker rows come from `CLA-781_scripts/rows781.jsonl`, which keeps game-date tokens `26DECdd` with dd ≤ 26 *before* any result join. Ticket-legs come from `CLA-641_scripts/tl_lead.jsonl` (Dec 1–25) and `CLA-763_scripts/tl26_lead2.jsonl` (Dec 26). I read no outcome for Dec 27 or later.

Paths (type in full):
- `R781` = `/workspace/master-betting/research/claude_architect/reports/CLA-781_scripts/rows781.jsonl`
- `RES` = `/workspace/master-betting/research/forward_tracker/results.jsonl`
- `TL` = `/workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tl_lead.jsonl`
- `TL26` = `/workspace/master-betting/research/claude_architect/reports/CLA-763_scripts/tl26_lead2.jsonl`
- `FR` = `/workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/fills_rows.jsonl`
- `S` = this directory

## Files

| File | Rows | What |
|---|---:|---|
| `hz868.jsonl` | 32,356 | One row per settled tracker leg. Per horizon H ∈ {1080, 540, 270, 120, 60, 30, 10} min before tip it holds the last quote logged at or before tip − H: `a`, `b`, `inj`, `age` (min since that quote at the anchor), `c`. Also `injlast` = injury label on the last pre-tip quote and `y` |
| `a1_horizon_level_slope.jsonl` | 32 | Group × H: level at mid 0.85–0.99 (width ≤ 5c, age ≤ 120), plus a Platt slope on logit(mid), mid 0.50–0.99 |
| `b1_early_selection.jsonl` | 16 | Paired: legs with fresh tight quotes at both H and T−30, selected at mid_H 0.90–0.99. Columns: early vs own mid; same legs vs T−30 mid; legs still ≥ 0.90 at T−30 ("stay"), legs that fell below ("drop"); and legs whose injury label changed after H ("news") |
| `b2_steam_passthrough.jsonl` | 6 | Kalshi mid move from T−270 to T−30 (≤ −3c, flat, ≥ +3c): hit vs early and vs late mid |
| `b3_quote_age_T30.jsonl` | 8 | Calibration by tracker quote age at T−30 |
| `b4_paired_brier_by_date.json` | 6 | Per-date paired Brier(mid_H) − Brier(mid_T−30), date-clustered t |
| `c1_inplay_elapsed.json` | | In-play unique legs (earliest in-play copy) by elapsed fraction of the game: all, ask < 97c, ask ≥ 97c, and by sport |
| `c2_wf_inplay_offset.json` | 7 dates | Walk-forward in-play offsets (early vs later bucket, pooled, clip 0.95) vs ask, Brier |
| `c3_inplay_early_cells.json` | 8 cells | Early-game cell forward (Dec 17+), by `*PROT`, ask ≥ 90c, first 20 minutes |
| `multiple_testing_ledger.jsonl` | 10 families | Every cell tested in this brief |
| `cla868_timing_shadow.py` | | Shadow layer `cla868.timing_shadow.v1` (unexecuted) |

## Shared helper (every pass)

```
def st: length as $n | if $n == 0 then {n:0} else (map(.y - .p)|add/$n) as $r | (group_by(.g) | map(map(.y - .p - $r)|add)) as $c | {n:$n, g:($c|length), p:((map(.p)|add/$n)*1000|round/1000), hit:((map(.y)|add/$n)*1000|round/1000), res_pp:($r*1000|round/10), se_pp:(((($c|map(.*.)|add)|sqrt)/$n)*1000|round/10), brier:((map((.y-.p)*(.y-.p))|add/$n)*10000|round/10000)} end;
```

`res_pp` = mean(y − p) in pp, and `se_pp` is clustered by game key `g`. Unique ticket-legs are `group_by(.m+":"+.s)`.

## Programs

**X1, horizon panel (about 1 minute)**
```
cat R781 RES | jq -n -c 'reduce inputs as $r ({P:{}, R:{}}; if ($r|type) == "array" then .P[$r[0]] += [[$r[6],$r[7],$r[8],$r[11],$r[5],$r[1],$r[2],$r[3],$r[12],$r[13]]] elif ($r.status == "finalized" and ($r.result == "yes" or $r.result == "no")) then .R[$r.ticker] = $r.result else . end) | . as $A | $A.P | to_entries[] | .key as $l | (.value|sort_by(.[0])) as $p | ($p[0]) as $f | ($l|split(":")) as $ks | ($A.R[$ks[0]]) as $res | select($res != null) | ($f[4]) as $tip | {l:$l, s:$f[5], mk:$f[6], side:$f[7], g:$f[8], d:("2026-12-"+($f[8][5:7])), tip:$tip, y:(if $res == $ks[1] then 1 else 0 end), h: ([1080,540,270,120,60,30,10] | map(. as $H | ($p|map(select(.[0] <= ($tip - $H*60)))) as $pre | if ($pre|length)>0 then ($pre[-1]) as $q | {H:$H, a:$q[1], b:$q[2], inj:$q[3], age:((($tip - $H*60 - $q[0])/60)|round), c:$q[9]} else {H:$H, a:null} end)), injlast: ([$p[]|select(.[0] < $tip)|.[3]]|last)}' > S/hz868.jsonl
```
Golden: 32,356 rows. There are no in-play tracker quotes; every `logged_at` is before `tip`.

**A1.** Group = `s + "_prop_" + side` for `player_*` markets, else `s + "_line"`. Quote filter: `b > 0`, `age ≤ 120`. Level: mid 0.85–0.99 and width ≤ 0.05, using `st`. Slope: a 2-parameter logistic regression of y on logit(mid) (mid clipped to [0.01, 0.99]), mid 0.50–0.99, width ≤ 0.05, 30 Newton steps from (0, 1). Golden: `nba_prop_yes` H = 540 slope 0.806; `ncaab_line` H = 30 level −0.3 pp on 5,529.

**B1.** `q($H)` = the quote at H with `b > 0`, `age ≤ 120` and width ≤ 0.05, giving its mid. Keep legs with both `q(H)` and `q(30)`, and `0.90 ≤ mid_H ≤ 0.99`. `news` = `inj` at H ≠ `injlast`. Golden: `nba_prop_no` H = 270: 1,159 legs, hit 0.940 vs 0.932; 57 drops.

**B2.** The same filter at H = 270 and 30, with mid_270 in 0.85–0.99. Move buckets ≤ −0.03, ≥ +0.03, else flat.

**B3.** The H = 30 quote with no age filter, mid 0.85–0.99, width ≤ 0.05, bucketed by `age` (≤ 30, 30–120, 120–360, > 360).

**B4.** For each group and H ∈ {540, 270, 120}, take per-date means of (y − mid_H)² − (y − mid_30)² on dates with ≥ 20 paired legs. Report the mean, the date-clustered t and the count of dates where the early quote was worse.

**C1.** Input: `TL` + `TL26`. Keep `sp != "cbb"`, `lead < 0` and non-null `hit` and `a`; group by `m:s`; keep `max_by(.lead)`, which is the earliest in-play copy. Elapsed fraction `fr = −lead / D[sp]`, with D = {nba: 140, nhl: 150, nfl: 195} wall-clock minutes. Buckets: < 0.25, 0.25–0.5, 0.5–0.75, 0.75–0.9, ≥ 0.9. Golden: 599 legs, 47 games, −4.3 pp; `fr < 0.25`: 256 legs, −8.4 pp, SE 2.3.

**C2.** Same legs as C1. Dates are sorted, with 2 burn-in dates. For each later test date, fit offsets on strictly earlier dates as Σ(y − a)/(n + 50) for the early (`fr < 0.25`) and later buckets, plus a pooled offset. The calibrated value is `clip(a + off, 0.5, 0.995)`; `clip95` is `min(a, 0.95)`. Golden: pooled Brier ask 0.1332, bucket 0.1314, pooled offset 0.1321, clip 0.1332; bucket wins 3 of 7 dates.

**C3.** Same legs. Cells: `d ≥ 2026-12-17 and fr < 0.25`; the same with `fr ≥ 0.25`; `*PROT` / non-`*PROT` splits; ask ≥ 0.90; `lead > −20`.

**D1, fill ratio vs time to first start.** Join `FR` rows (`mve`) to `TL` + `TL26` ticket ids (`tk`). `minlead` = min leg `lead`, keeping fills with ≥ 80% of legs timed and no in-play legs. `res = ln r − 0.2834 · ln post`, where 0.2834 is CLA-641's day-FE slope. Compare buckets (< 60 min, 60–240, 240+) pooled and within day. Golden: pooled residual for the 240+ bucket is +0.30 above the others, but within day it is null (Dec 3: −0.66 / −1.02 / −0.93; Dec 21: −0.24 / −1.17 / −0.81).
