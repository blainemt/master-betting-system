# CLA-073 extracts and jq definitions

Built 2026-12-26 with single-line `jq` only (Python and DuckDB were refused in the runner). Nothing here reads a database.

## Files

| File | Rows | Built from | Fields |
|---|---|---|---|
| `nfl.jsonl` | 7,504 | `data/raw/nfl_games.csv` (rows with score, spread and total) | `g` game id, `s` season, `gt` game type, `w` week, `d` date, `a`/`h` teams, `as`/`hs` scores, `loc`, `ot` 0/1, `sp` closing spread (positive = home favoured), `tl` closing total, `roof`, `temp`, `wind` (null when missing; game-time observations) |
| `nba27.jsonl` | 344 | `data/raw/nba_v2/summary/*.json` | `id`, `d` tip (UTC), `c[]` with `ha`, `ab`, `sc`, `ls` (period scores; more than 4 entries = overtime), `ou` DraftKings total, `sp` HOME spread (negative = home favoured), `hf` (often null; do not use) |
| `nhl_ga.jsonl` | 3,224 | `CLA-060_scripts/goalie_games.jsonl` | `gid`, `s` season start year, `d`, `home`, `away`, `ga_home` = goals allowed by home goalies (away goals excluding empty-net and shootout), `ga_away`, `toi_h`, `toi_a` goalie seconds (team max > 3610 = past regulation; ≥ 3895 = shootout) |
| `nhl26_actual.jsonl` | 600 | `CLA-068_scripts/games.jsonl` | `gid`, `d`, `h`, `a`, `hg`, `ag` final goals (shootout winner +1), `en_h`/`en_a` and `pp_h`/`pp_a` are SECONDS of empty-net and power-play time, not goals |
| `nhl_espn_odds.jsonl` | 163 | `data/raw/nhl_v2/espn/*.json` | `d`, `dt` start (UTC), `st`, `h`, `a` (ESPN codes: TB, SJ, LA, NJ map to TBL, SJS, LAK, NJD), `ou` DraftKings total, `det` |

Reused: `CLA-046_scripts/sbr_clean.jsonl` (MLB), `CLA-062_scripts/gx.jsonl` (NCAAF; `s` is the HOME spread, negative = home favoured), `CLA-060_scripts/gctx.jsonl`, `CLA-068_scripts/refs.jsonl`.

## Definitions

- Favourite margin `fm` and favourite spread `fs`: NFL `fm = (sp>=0 ? hs-as : as-hs)`, `fs = |sp|`. NBA and NCAAF use the home spread with the opposite sign convention (`sp<=0` means home favoured).
- Rung at integer offset `k` from anchor `x` (half-point Kalshi-style line):
  - ceiling (NO Over, NO favourite by more than): hits when `actual <= floor(x + k)`; `kmin = ceil(actual - x)`
  - floor (YES Over): hits when `actual >= floor(x - k) + 1`; `kmin = floor(x - actual) + 1`
  - a leg at offset `k` hits iff `k >= kmin`
- Implied team totals: `(total + fs)/2` favourite, `(total - fs)/2` underdog.
- NHL empty-net goals in 2026-27: `eng = hg + ag - (ga_home + ga_away) - shootout`. Applied to earlier seasons as weights on `base = ga_home + ga_away + shootout`:
  - Over 9.5: 1 if base ≥ 10; 0.151 if base = 9; 0.019 if base = 8
  - Over 10.5: 1 if base ≥ 11; 0.171 if base = 10; 0.038 if base = 9
  - Over 8.5: 1 if base ≥ 9; 0.415 if base = 8; 0.018 if base = 7
  - Under 2.5: 1 if base = 0; 0.929 if base = 1; 0.417 if base = 2

## Calibration function (paste inline; one line)

```
def cal($K): . as $all | ($all|map(select(.tr))) as $tr | ($all|map(select(.tr|not))) as $te | ($tr[0].km|keys) as $F | [ $F[] as $f | $K[] as $k | {f:$f,k:$k,p:(($tr|map(select(.km[$f] <= $k))|length)/($tr|length))} | select(.p>=0.9) ] as $R | [ {lo:0.90,hi:0.95}, {lo:0.95,hi:0.98}, {lo:0.98,hi:1.01} ] | map(. as $b | ($R|map(select(.p>=$b.lo and .p<$b.hi))) as $rb | select(($rb|length)>0) | ($te | map(. as $g | ($rb|map((if $g.km[.f] <= .k then 1 else 0 end) - .p)|add))) as $s | (($rb|length)*($te|length)) as $N | (($rb|map(.p)|add)/($rb|length)) as $pm | {bin:$b.lo, rungs:($rb|length), games:($te|length), legs:$N, pred:($pm*10000|round/100), real:(($pm + (($s|add)/$N))*10000|round/100), diff_pp:((($s|add)/$N)*10000|round/100), se_pp:(((($s|map(.*.)|add)|sqrt)/$N)*10000|round/100)});
```

Input rows are `{tr: true|false, km: {family: kmin, ...}}`. The error is clustered by game.

## Slate-independence function

```
def disp(key; bust): (map(select(bust))|length) as $b | ($b/length) as $p | (group_by(key) | map({n:length, x:(map(select(bust))|length)})) as $G | {slates:($G|length), legs:length, p_bust:($p*10000|round/100), dispersion:((($G|map((.x-.n*$p)*(.x-.n*$p))|add) / ($G|map(.n*$p*(1-$p))|add))*1000|round/1000)};
```

## Traps met

- A jq program whose text contains a field named `env` (so the string dot-env appears) is refused by the runner. Use another field name.
- `en_h` / `en_a` in `CLA-068_scripts/games.jsonl` are seconds, not goals.
- The Dec 26 GB-145 universe snapshot (5:00 PM PT) includes games already in play (starts 3:00 and 4:00 PM PT). Filter on start time before comparing an ask with a pre-game hit rate.
- ESPN `pickcenter` lines have no capture timestamp.
