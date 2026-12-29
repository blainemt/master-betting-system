# CLA-533 scripts

All work ran as inline `jq`, because `python3` needed approval in this parallel runner. Paths are relative to `research/claude_architect/reports/`. Nothing dated 2026-12-27 or later was read. No SQLite, parquet or DuckDB files were used.

## Builds

1. **NFL as-of table** → `nfl_pace533.jsonl`
   `cat CLA-086_scripts/nfl_team_plays.jsonl CLA-086_scripts/nfl_feat.jsonl | jq -c -n '<prog>'`
   Season-team state `{n, o (plays run), d (plays faced)}`, updated after each game in date order; `hO/hD/aO/aD` require 3 or more earlier games. Filter: `s >= 2020`, `d < "2026-12-27"`, `gt == "REG"`.
2. **NHL per-game attempts** → `nhl_tg_raw.jsonl`
   `jq -c '{id,d,h,a,hg,ag,st, hc:([.P[]|select(.t=="h")|.s+.m+.b]|add), ac:…, hs:…, as:…, en:(.T.en_h+.T.en_a)}' CLA-068_scripts/games_sorted.jsonl`
   Here `s` is SOG including goals, `m` missed, `b` the shooter's attempts that were blocked.
3. **NHL as-of** → `nhl_pace533.jsonl`
   Concatenate `CLA-073_scripts/nhl_espn_odds.jsonl` and `nhl_tg_raw.jsonl`. ESPN abbreviations are mapped `NJ→NJD, TB→TBL, LA→LAK, SJ→SJS, UTAH→UTA`. Team state `{n, cf, ca, sf, sa}` needs 5 or more games. A team plays at most once per date, so sequential updates are strict.
4. **NHL legs** → `nhl_sog_legs533.jsonl`
   `cat CLA-068_scripts/games_sorted.jsonl nhl_pace533.jsonl CLA-068_scripts/joined.jsonl | jq -c -n 'reduce inputs …'`.
   Trap: `joined.jsonl` rows also have a `.P` key (an object), so dispatch on `.sp` first and on `(.P|type) == "array"` second.
5. **NBA as-of possession length** → `nba_apl533.jsonl`
   Take `select(.r=="tg")` rows of `CLA-253_scripts/stage_b_nba.jsonl`, then `group_by(.slate)` and compute all rows of a slate from the state before updating. A row-by-row update leaked the current game into the opponent feature; it was rebuilt before use.

## Analysis passes (one inline program each; bodies as run)

- **Split-half persistence.** Group team-season rows sorted by date, then take means over odd and even indices and correlate them.
- **OLS with interaction.** The Gauss-Jordan helper is
  `def gj: reduce range(0; length) as $i (.; (.[$i][$i]) as $p | .[$i] = (.[$i] | map(. / $p)) | . as $M | reduce range(0; ($M|length)) as $k (.; if $k == $i then . else ($M[$k][$i]) as $f | .[$k] = [range(0; ($M[0]|length)) as $j | $M[$k][$j] - $f * $M[$i][$j]] end));`
  The matrix is augmented as `[XtX | I | Xty]`. Regressors are `[1, O−mean, D−mean, product]`, with homoskedastic SE.
- **NHL SOG cells.** Thirds are fixed on dates before Nov 8. Date-clustered gap SE is `sqrt(G/(G−1)·Σ(h−p−gap·n)²)/N`.
- **NHL walk-forward.** Offset-logit Newton steps (20 iterations), with A = intercept and B = intercept + slope on z(opponent SOG allowed). Splits are Nov 8 and Dec 1. Paired date-clustered z. Outputs `res_nhl_sog_wf.json` and `res_nhl_sog_wf_dec.json`.
- **NFL spread walk-forward.** E|miss| = a + b·(pace − μ) fitted on 2020–2023 by simple regression, and σ = E|miss|·1.2533. The Φ function uses the Abramowitz-Stegun erf. Both YES Over close−k and NO Over close+k are scored for k = 10 and 14. Output `res_nfl_pace_variance_wf.json`. Training pace has μ 253.859, SD 5.502, p90 260.75 (n 879).
- **NBA spread mirror.** `CLA-085_scripts/nba_feat.jsonl`, games with `H.g` and `A.g` of 5 or more; pace = `H.pace + A.pace`.
- **NCAAF.** Concatenate `CLA-086_scripts/cfb_team_plays.jsonl` and `CLA-062_scripts/gx.jsonl`; per-date state with 2 or more prior games.

The Python in report section 8.2 was never executed.
