# CLA-522 main-thread programs (NBA, NCAAB)

All inline single-line jq, run from the parallel runner (python3 refused). Games dated 2026-12-27 or later are excluded. MLB, NFL and NCAAF programs are in `README_fork.md`.

## Extracts
- `nba_g2026.jsonl`: `cat data/nba_factors/summary_slim/*.json | jq -c` builds one row per game: venue `v`, home/away ids, and play-text counts. FG makes are " makes " excluding free throws; assisted makes match "assists)"; also " blocks ", "steals)" and non-team rebounds. Kept if FGA > 100.
- `nba_g2027.jsonl`: same parse on `data/raw/nba_v2/summary/*.json` (`.plays[].text`, `.team.id`), plus a `bx` box cross-check and the neutralSite flag.
- `ncaab_g.jsonl`: `data/cbb/summaries/*.json` team box (fgm, fga, ast, stl, blk, reb, to) for home `H` and away `A`, venue id and the neutral flag.
- `nba_asof_venue.jsonl`: for each 2026-27 date D from Nov 20, the venue sums of `ch`, `cv`, `cb` and n over games before D, with team road means also taken from games before D (at least 3 road games each).
- `nba_legs522.jsonl`: `cat nba_g2027 nba_asof_venue CLA-053 nba_panel_box | jq -n reduce inputs` dispatching on `has("market")` first (panel rows also carry `st`). `fs` = side component / (n + 10).

## Key definitions
- `ch = share_H − mean(H road shares)` and `cv = share_A − mean(A road shares)`, where share = assisted FGM / FGM.
- The first `res_nba_arena.json` tilt (`r_tilt`) used `eh = mean of .hs over H's road games`. That is the host's share, not H's, so the field is a bug; use `res_nba_tilt.json`.
- Leg residual: `yov − pov`, where pov is the over-side mid ((ask + bid)/2 mapped to the over side). Slopes are OLS with SEs clustered by gid. In the walk-forward, the slope is refit on legs before each date (at least 300) and applied to that date, with p clamped to [0.005, 0.995].
- NCAAB tilt: regress the home-minus-visitor stat on the home-minus-visitor FG%, separately for true-home and neutral games, with SEs clustered by home team. The tilt is the intercept difference. Rebounds are the placebo.
- `res_ncaab_venue.json`: the SE fields are invalid (jq `add|sqrt/length` precedence: the length of a number is its absolute value). Use only the `split_*` correlations.
