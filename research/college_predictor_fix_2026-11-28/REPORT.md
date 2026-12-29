# College daily predictor repair — 2026-11-28 PT

## Results and limitations

- CFB runs end-to-end for the remaining November 28 slate. ESPN's queried FBS scoreboards showed unstarted games November 28, none November 29, five December 4, five December 5, and none December 6 at approximately 13:25 PT. The refresh horizon extended through December 12. `data/predictions/cfb_2026-11-28.json` contains 435 players, 1,134 player-market distributions and 436 abstentions. `data/predictions/cfb_games_2026-11-28.json` contains 14 unstarted games, all with a spread or total in the market context. Both were generated at 13:33:38 PT. Props remain NO GO and games MARKET ONLY; no promotion rules changed.
- CFB normalized data after enrichment: 3,802 games (3,750 final, including 3,737 before November 28 and 13 final on November 28 at collection), 237,791 player-game rows, latest November 28. Comparing the latest cached scoreboards with the final panel found zero scoreboard-final events missing or non-final in the panel. `models/v2/cfb/panel.pkl` contains 130,453 feature rows through November 28, including 12,267 new rows after the existing October 24 cutoff. Finals on the prediction date are deliberately excluded from that day's lagged features; the model uses earlier PT dates only. Results and schedules can change after the acquisition timestamp.
- CBB collection, preparation, feature generation, evaluation, and scorer ran for November 29. `data/cbb/current_predictions.parquet` has 1,634 current-season rows through November 29 ET, including 50 unplayed November 29 PT games. Current-season prepared data includes 1,533 finals, 1,531 with estimated possessions and 1,533 with first-half scores. The November 29 PT schedule has no extra November 30 ET games in the available schedule.
- Existing fitted CFB research artifacts remain frozen at October 24, 2026: new game results update lagged inputs but not fitted coefficients. The historical `train_eval.py` and `games.run` commands hardcode the October 31 training cutoff and rewrite historical evaluation/selection artifacts; they were not rerun or represented as a current retraining. Same-day final results are captured but excluded from same-day features. Roster membership does not establish active status. Weather is not newly fetched: this refresh uses free ESPN only; existing cached context is retained.
- No games on November 29 were returned by ESPN's CFB scoreboard at check time; championship opponents may still be TBD. Future CFB exports require another refresh closer to kickoff. Historical offload batches already staged before this change are not retroactively rewritten and must not be used to remove newly protected inputs.

## Repair

The original CFB daily inputs were offloaded despite being live predictor dependencies, and acquisition stopped at October 25 with a special October 31 probe. The former also cached pregame summary bodies as if final, and enrichment hardcoded October 31 rosters/weather. Acquisition now queries calendar dates dynamically through 14 days ahead, uses at most four ESPN workers, refreshes early/unfinished boards with timestamped immutable receipts, snapshots nonfinal summaries and final replacements without overwriting sources, and fails explicitly if summary fetches fail. The build prefers final snapshots and latest roster/odds snapshots. Enrichment uses current scheduled teams, public ESPN data and four workers. The daily predictor excludes games already started. Its feature builder computes only target-date output rows while still updating all historical state; tests compare with full-panel results. Missing-panel errors give a concrete verified-archive restore and refresh instruction. The offloader now protects `cfb`, `nba_box`, `nfl_v2`, `nhl_box`, and `games_v2` raw trees, in addition to its existing protections.

The CBB first scoring pass had 36 failed mappings, including known mismatches between ESPN and market team names. Added explicit aliases for the observed names; unknown or ambiguous matches still fail closed. This changes identity resolution only, not the probability model, eligibility thresholds or promotion rules. The daily evaluation recomputed the existing evidence gates; it did not change their rules.

## Consumer and format check

`scripts/weekend_football_slate.py:58` locates `data/predictions/{league}_{day}.json`, checks league/date/freshness, and reads the `players` mapping. Lines 410–419 separately attach `data/predictions/{league}_games_{day}.json` under `game_model_research`; they do not turn its research distributions into admitted game-contract probabilities. Both new files are in those locations. The game file has the same top-level and per-game keys as `cfb_games_2026-10-31.json`. Searches of `scripts/`, `engine/`, `daily_top50.py`, and `top_lists.py` found no additional direct consumer of these two CFB file names. No live betting or order code was run.

## Commands

Run from `/workspace/master-betting`. The data command was run twice; the second included the early-empty-scoreboard fix. Logs of this run are under `/tmp/*nov28.log`.

```sh
python3 -m models.v2.cfb.data
python3 -m models.v2.cfb.enrich_data
OPENBLAS_NUM_THREADS=1 python3 models/v2/cfb/predict_daily.py --date 2026-11-28
python3 research/cbb/collect.py --refresh-current --through 2026-11-29
python3 research/cbb/collect_current.py --through 2026-11-28
python3 research/cbb/prepare.py
OPENBLAS_NUM_THREADS=1 python3 research/cbb/model.py --through 2026-11-29
OPENBLAS_NUM_THREADS=1 python3 research/cbb/evaluate.py
python3 research/cbb/score_kalshi.py --date 2026-11-29
python3 -m pytest -q tests/test_cfb_wave_c.py research/cbb/test_cbb.py
```

The CFB feature panel was updated incrementally using the existing pre-October-25 panel and the same `core.build` history walk, materializing only output dates from October 25 onward:

```sh
OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
from models.v2.cfb.core import load, build
import pandas as pd
from pathlib import Path
path=Path('models/v2/cfb/panel.pkl')
old=pd.read_pickle(path)
cutoff=old.date.max()
games,players=load()
games=[g for g in games if 2023 <= g['season'] <= 2026]
new=build(games,players,output_start='2026-10-25')
new=new[new.date>cutoff]
panel=pd.concat([old,new],ignore_index=True)
tmp=path.with_suffix('.tmp')
panel.to_pickle(tmp)
tmp.replace(path)
print('prior',len(old),'through',cutoff,'new',len(new),'total',len(panel),'latest',panel.date.max(),flush=True)
PY
```

The first attempted simultaneous full-panel rebuild was interrupted to keep memory available, before writing the panel; the completed incremental build above preserved the old panel and atomically replaced it. ESPN checks used the free public football scoreboard endpoint with `groups=80&limit=300` for November 28–29 and December 4–6. Regression suite: 39 passed.

The final scorer capture is `research/cbb/scores_20261128T213618127041Z.json`, captured 13:36:18 PT for November 29: 125 events, 2,010 scored side rows, zero mapping/scoring errors, and zero eligible rows under the existing evidence gates. The earlier 1,862-row, 36-error capture is retained as an immutable record of the first pass. All scorer calls used public GET endpoints; market prices and eligibility can change.
