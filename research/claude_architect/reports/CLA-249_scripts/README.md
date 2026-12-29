# CLA-249 scripts: NCAAB-01 foul-matchup shadow prototype

Python 3 standard library only, except `multiseason249.py` (pandas + pyarrow). Everything here **ran** on 2026-12-27. No database is opened; inputs are JSON, JSONL and parquet files. Run from this folder.

## Commands

```
python3 foul_matchup.py extract    --summaries ../../../../data/cbb/summaries --out games249.jsonl      # 16 s
python3 -m unittest -v test_foul_matchup.py                                                             # 29 tests
python3 backtest249.py            # writes feat249.jsonl and backtest249.json, prints the cell table
python3 multiseason249.py         # reads data/cbb/*.parquet, writes multiseason249.json
python3 pm_summary249.py          # season post-mortem replay, writes pm_summary249.json
python3 print_cal249.py           # reliability bins and season counts
python3 foul_matchup.py state      --games games249.jsonl --cutoff 2026-12-27 --out team_state_20261227.jsonl
python3 foul_matchup.py feed       --games games249.jsonl --slate-date 2026-12-23 --generated-at-utc 2026-12-23T15:00:00Z --out shadow_ncaab01_20261223.jsonl
python3 foul_matchup.py feed       --games games249.jsonl --slate-date 2026-12-28 --slate slate_example_20261228.jsonl --generated-at-utc 2026-12-28T17:00:00Z --out shadow_ncaab01_example_20261228.jsonl
python3 foul_matchup.py postmortem --feed shadow_ncaab01_20261223.jsonl --games games249.jsonl --out postmortem_ncaab01_20261223.jsonl
```

## Row formats

- `games249.jsonl`: `id`, `day` (Eastern date), `tip_utc`, `neutral`, `final`, `ot`, `d1`, `home{id,abbr,name,d1,score}`, `away{…}`, `close_total`, `close_spread_home` (negative = home favoured), `line_provider`, `box{team_id: {fga,fgm,fta,ftm,orb,tov,pf}}`, `players{team_id: [{aid,name,st,min,pts,fta,ftm,pf}]}`.
- `feat249.jsonl`: game keys plus the matchup block (`ft_add_*`, `ft_mult_*`, `foul_add_*`, `gfoul`, `gft`, `dft_home`, `exp_ftr_*`, `exp_fta_*`, `gfoul_tercile`, `gfoul_cuts`, `home{…}`, `away{…}`) and `act` (realised box and points per side).
- Shadow feed and post-mortem: see the report, section 6. `foul_matchup.validate_row(row)` returns a list of schema problems.
- `backtest249.json`: `meta`, `parity`, `stage_one`, `player_stage_one`, `cells[]` (`fam`, `n`, `days`, `hit`, `p0`, `p1`, `ter[]`, `d31`, `h1`, `h2`, `brier`, `cal_p0`, `cal_p1`), `promotion_dry_run`.
- `multiseason249.json`: `seasons`, `cells[]` with `by_season` keyed by season, `all` and `pre2027`.

## Notes

- The slate date is the cutoff: `feed` builds its state from games dated strictly before `--slate-date`.
- Without `--slate`, `feed` replays the games of that date found in the games file. With `--slate`, it reads upcoming games from a JSONL (ESPN team ids).
- The team-state file lets any consumer compute a pairing without re-reading summaries: `ft_add(S,O) = S.ftr_o + O.ftr_d − league_ftr`, `foul_add(S,O) = S.dfr + O.pfr − league_pfr`.
- Shell notes from this run: a Python heredoc containing braces and quotes was refused, and so was `cd … && cmd > file`; write helper scripts with the file tool and run them by name.
