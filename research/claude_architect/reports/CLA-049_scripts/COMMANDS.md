# CLA-049 command log

All commands were run from the repo root on 2026-12-26 PT. They are read-only. `python3`, `duckdb`, `awk`, `jq -f` and `jq --rawfile` were refused by the worker sandbox, so each `jq` program was passed inline on one line.

Paths:

```
GAR  = data/_guardian_paid_feeds/evolving_hockey/2026-12-26/EH_gar_sk_stats_regular_2026-12-26.csv
RAPM = data/_guardian_paid_feeds/evolving_hockey/2026-12-26/EH_rapm_sk_stats_ev_regular_2026-12-26.csv
GL   = data/_guardian_paid_feeds/evolving_hockey/2026-12-26/EH_gar_gl_stats_regular_2026-12-26.csv
```

The commands below write `GAR`, `RAPM`, `GL` for brevity. The real runs used the full literal paths, because shell variables were also refused.

Shared prelude used by every CSV program (the CSVs have no embedded commas, so a plain split is safe; `sections` splits the concatenated stream at each header line):

```jq
def sections: split("\n") | map(select(length > 0) | gsub("\""; "") | split(","))
  | reduce .[] as $l ([]; if $l[0] == "Player" then . + [[]] else .[-1] += [$l] end);
def n(i): .[i] | tonumber;
def r(d): . * d | round / d;
def mean: add / length;
def q(p): sort | .[((length - 1) * p | floor)];
def corr(f; g): (map(f) | mean) as $mx | (map(g) | mean) as $my
  | (map((f - $mx) * (g - $my)) | add) as $sxy | (map((f - $mx) * (f - $mx)) | add) as $sxx
  | (map((g - $my) * (g - $my)) | add) as $syy
  | {n: length, r: ($sxy / (($sxx * $syy) | sqrt)), slope: ($sxy / $sxx), sdx: (($sxx / length) | sqrt), sdy: (($syy / length) | sqrt)};
```

Column indexes (0-based): GAR `0 Player, 2 Team, 3 Position, 4 GP, 5 TOI_All, 6 EVO, 7 EVD, 8 PPO, 9 SHD, 10 Take, 11 Draw, 12 Off, 13 Def, 14 Pens, 15 GAR, 16 WAR, 17 SPAR`; RAPM `4 GP, 5 TOI, 6 G±, 7 xG±, 8 C±, 9 GF, 10 GA, 11 xGF, 12 xGA, 13 CF, 14 CA`; GL `4 GP, 5 TOI_EV, 6 TOI_SH, 7 FA_EV, 8 FA_SH, 9 EVD, 10 SHD, 11 Take, 12 Draw, 13 GAR`.

## q01 profile

`cat GAR RAPM GL | jq -R -s -c '<prelude> sections as $s | ...'`

Counts, widths, positions, teams, duplicate names, non-ASCII names (`explode | any(. > 126)`), names with `( . - '`, quantiles of `GP`, `TOI_All`, `TOI_All/GP`, the four zero/non-zero classes of `PPO_GAR` and `SHD_GAR`, RAPM quantiles, key differences between GAR and RAPM on `Player|Team`, goalies per team. File form: `q01_profile.jq`.

## q02 team aggregates

`cat GAR RAPM GL | jq -R -s -r '<prelude> ...'`

Per team: `G = max skater GP`; goalie sums of `GP, TOI_EV, TOI_SH, FA_EV, FA_SH, EVD_GAR, SHD_GAR`; skater sums of `TOI_All`, RAPM `TOI`, `TOI_All − TOI` (joined rows only), `PPO_GAR, SHD_GAR, EVO_GAR, EVD_GAR`; `5 · Σ TOI·x / Σ TOI` for `xGF, xGA, CF, CA, GF, GA`. Plus a league row.

Key output: league `G 1200, goalie GP 1263, TOI_EV 59540, TOI_SH 5665, FA_EV 39718, FA_SH 7165, fa60_ev 40.02, fa60_sh 75.89, skater non-EV minutes 59444, Σ goalie EVD_GAR 234.5, Σ goalie SHD_GAR 29.2`.

## q03 skater roles and correlations

`cat GAR RAPM | jq -R -s -c '<prelude> ...'`

Join on `Player|Team`. `stpg = (TOI_All − TOI)/GP`, `evpg = TOI/GP`, class from the signs of `PPO_GAR` and `SHD_GAR`. Quantiles of `stpg` by class and by class × position group; counts per team; top 12 by `stpg`; correlations on rows with `TOI ≥ 200` (n = 617).

Key output: class medians `both 3.64, pp 2.63, pk 1.94, none 0.30`; `corr(EVO_GAR·60/TOI, GF/60) = 0.917`; `corr(EVD_GAR·60/TOI, xGA/60) = −0.925`; `corr(xGF/60, CF/60) = 0.763`; `corr(xGF/60, GF/60) = 0.558`; `corr(xGA/60, GA/60) = 0.452`.

## q04 goalie quality

`cat GL | jq -R -s -c '...'`

`c_ev = Σ EVD_GAR / Σ FA_EV`; FA-weighted variance of `EVD_GAR/FA_EV − c_ev`; the same for the penalty kill; correlation of the two for `FA_EV ≥ 300`; per team, goalies sorted by `TOI_EV` with raw value per 1,000 shots.

Key output: `c_ev 0.0059, c_sh 0.00408, weighted variance EV 1.2453e-4 (SD 0.01116), SH 1.0590e-3 (SD 0.03254), corr EV~SH 0.122 (n 60), FA/60 among FA ≥ 300: 31.3 / 40.1 / 50.0`.

## q05 team validation

`cat GAR RAPM GL | jq -R -s -c '<prelude> ...'`

Per team: `fa60 = 60·FA_EV/TOI_EV`, `fa60sh`, `pk_pg = TOI_SH/G`, `pp_pg = (ST − 4·TOI_SH − e·G)/5/G` with `e = (Σ ST − 9·Σ TOI_SH)/Σ G`, and the four RAPM sums. Correlations across the 32 teams.

Key output: `e 7.05; corr(ca, fa60) r 0.936 slope 0.917 sdx 2.998 sdy 2.939; corr(xga, fa60) 0.708; corr(cf, ca) −0.554; corr(cf, xgf) 0.863; SD xgf 0.214, xga 0.181, cf 3.825, ca 2.998, pk_pg 0.468, pp_pg 0.489, fa60sh 8.808; pk_pg range 4.05 / 4.71 / 5.69; pace range −6.99 / 0.56 / 8.68; corr(pk_pg, pp_pg) 0.061`.

## q06 samples and RAPM spread by minutes

`cat GAR RAPM | jq -R -s -c '<prelude> ...'`

SD of `xGF/60`, `CF/60`, `GF/60` and `EVO_GAR·60/TOI` in four `TOI` buckets; "both zero" skaters with `stpg ≥ 1.5`; the Edmonton skater table; named rows (McDavid, Fox, Matthews, MacKinnon, Larkin).

Key output: SD of `xGF/60` by bucket `0.067, 0.097, 0.117, 0.137`; SD of `EVO_GAR·60/TOI` `0.794, 0.485, 0.356, 0.336`; 16 "both zero" skaters at `stpg ≥ 1.5` (Necas 4.26, Hutson 4.10, Knies 3.48, Strome 2.92, McNabb 2.92, Fiala 2.72, ...).

## q07 identities

`cat GAR RAPM GL | jq -R -s -c '<prelude> ...'`

Largest absolute error of each identity in §2.1 of the report; `GAR/WAR` and `GAR/SPAR` ranges for `|GAR| ≥ 5`; TOI-weighted league means of the RAPM columns; `Σ FA² / (Σ FA)²`.

Key output: errors `0.001, 0.01, 0.001` (RAPM) and `0.1` (all GAR sums); `GAR/WAR 6.1–6.78`, `GAR/SPAR 3.18–3.35`; TOI-weighted means `xGF 0.0117, xGA −0.0052, CF 0.257, CA −0.079`; `Σ FA² / (Σ FA)² = 0.01608`; 54 goalies with `FA_EV ≥ 400`, median 650.

## q08 league rates from box scores

```
cat data/raw/nhl_box/*.json \
 | jq -c '{t: ([.awayTeam, .homeTeam] | map({score, sog})), gl: ([.playerByGameStats.awayTeam.goalies[], .playerByGameStats.homeTeam.goalies[]] | map({ev: .evenStrengthShotsAgainst, pp: .powerPlayShotsAgainst, sh: .shorthandedShotsAgainst, sa: .shotsAgainst, sv: .saves, st: .starter, toi: .toi}))}' \
 | jq -s -c '... sums of saves/shots parsed from the "saves/shots" strings, divided by 2 × games ...'
```

Key output: `games 482, team_games 964, goals 3.184, sog 27.52, EV sog against 22.58, EV goals against 2.245, EV sv% .9006, PK sog against 4.04, PK goals against 0.648, PK sv% .8396, goalie shots against 27.34, goalie goals against 2.953, goalies used 1022, starter flags 936` (all per team-game except the last two).

## q09 logged NHL legs

```
grep -h '"sport":"nhl"' research/forward_tracker/log.jsonl \
 | jq -s -c 'def med: sort | .[(length / 2 | floor)];
     {rows: length, tickers: (map(.ticker) | unique | length), games: (map(.game_id) | unique | length),
      first: (map(.logged_at) | min), last: (map(.logged_at) | max),
      by: (group_by([.threshold, .side]) | map({thr: .[0].threshold, side: .[0].side, rows: length,
           tickers: (map(.ticker) | unique | length),
           med_model_p: (map(.model_p | select(. != null)) | med), med_ask: (map(.ask | select(. != null)) | med)})),
      markets: (map(.market) | unique)}'
```

Key output (run at 15:14 PT; the log is still growing): `rows 11663, tickers 2448, games 110, 2026-12-03 to 2026-12-26, market player_points only; NO 2+: 8658 rows, 1756 tickers, median model_p 0.8782, median ask 0.86; NO 3+: 1408 / 281 / 0.9332 / 0.92; NO 1+: 1319 / 361 / 0.7271 / 0.70; YES 1+: 272 / 62 / 0.6828 / 0.75; NO 4+: 6 / 1`.

## Other read-only commands

- `sed -n`, `grep -n`, `head`, `cut | sort | uniq -c` on the reports, `as_of_join_helper.py`, `predict_daily.py`, `SNAPSHOT_SCHEMA.md`, the crosswalk CSV and one queue brief.
- `cat research/nhl/near_tip/latest.json | jq ...` to read goalie names and statuses (7 games).
- `cat research/freebuff_runs/queue/queue.json | jq ...` to read the last queue item's keys.

No SQLite database, parquet file, environment variable or network resource was opened.
