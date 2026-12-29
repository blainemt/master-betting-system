# CLA-237 prototype: NBA-10 opponent free-throw drawing and CTG usage

Built 2026-12-27 (PT). Shadow and post-mortem only: nothing here places, sizes, vetoes or re-prices a leg. Files in, JSONL out; no SQLite, no parquet, no network, no production import. Implements the specification in `../cla-147_walk_forward_validation_opponent_free_throw_drawing_and_ctg.md` (CLA-147, sections 3, 10 and 11).

## What ran and what did not

- **Ran:** the five jq programs (`stage1_games.jq`, `stage1b_ctg.jq`, `stage2_state.jq`, `stage3_shadow.jq`, `stage4_postmortem.jq`) on the real 2026-27 files and on the fixtures in `tests/`. Every number in the report comes from them. The runner refuses `jq -f`, so each program was run by pasting its one-line body inline; the `.jq` files are those bodies. They contain no apostrophes and no comment lines.
- **Did not run:** `ft_usage_shadow.py` (1,181 lines) and `test_ft_usage_shadow.py` (741 lines, 33 test methods: 7 helpers, 2 stage 1/1b, 5 stage 2, 12 stage 3, 4 stage 4, 3 on the real extracts). Both were written by a parallel fork of the worker session from the saved jq bodies. Every `python3 -c` form was refused in this session, and so was the fork's one `python3 -m unittest discover` attempt. Known differences from the jq (see report section 5.5): the port reads a missing ESPN stat as 0 and a null vendor usage as a null gap where the jq stops with an error; its number parser is stricter; it raises on a state file with no league row. The port mirrors the jq stages and its tests assert equality with the jq outputs in `tests/expected_*.jsonl`. Run the tests before any other use:

```
cd research/claude_architect/reports/CLA-237_scripts
python3 -m unittest test_ft_usage_shadow -v
```

## Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| 1 | `stage1_games.jq` (`jq -c`, per file) | `data/raw/nba_v2/summary/*.json` | `g237.jsonl`: one line per game, player box lines with FTM, FTA, TOV, PF |
| 1b | `stage1b_ctg.jq` (`jq -R -c`, per line of `grep -H ""`) | the two CTG CSVs named in the catalog | `ctg237_20261226.jsonl`: `ctg_player` and `ctg_team` rows |
| 2 | `stage2_state.jq` (`jq -s -c`) | `g237.jsonl` + one file whose `.date` is the cutoff and which has a `model_version` key (the forecast file, or `tests/cutoff_*.json`) | `state237_<cutoff>.jsonl`: 1 `league` row, 1 `team` row per team, 1 `player` row per player with 8+ games |
| 3 | `stage3_shadow.jq` (`jq -s -c`) | state + CTG rows + the CTG `manifest.json` + `data/predictions/nba_<slate>.json` + scoreboard files | `shadow_nba10_<slate>.jsonl`, schema `cla237.nba10.v1` |
| 4 | `stage4_postmortem.jq` (`jq -s -c`) | state whose cutoff is the settled date + `g237.jsonl` + the same cutoff file | `postmortem_nba10_<date>.jsonl`, schema `cla237.nba10.pm.v1` |

Commands as run (repo root; `S` = this folder; `<stageN>` = the body of the matching `.jq` file in single quotes):

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage1>' > S/g237.jsonl
grep -H "" data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/players_offensive_overview_12_26_2026.csv data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/league_four_factors_12_26_2026.csv | jq -R -c '<stage1b>' > S/ctg237_20261226.jsonl
cat S/g237.jsonl data/predictions/nba_2026-12-27.json | jq -s -c '<stage2>' > S/state237_20261227.jsonl
cat S/state237_20261227.jsonl S/ctg237_20261226.jsonl data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/manifest.json data/predictions/nba_2026-12-27.json data/raw/nba_v2/scoreboard/2026-12-*.json | jq -s -c '<stage3>' > S/shadow_nba10_20261227.jsonl
cat S/g237.jsonl S/tests/cutoff_20261225.json | jq -s -c '<stage2>' > S/state237_20261225.jsonl
cat S/state237_20261225.jsonl S/g237.jsonl S/tests/cutoff_20261225.json | jq -s -c '<stage4>' > S/postmortem_nba10_20261225.jsonl
```

Python equivalents (unexecuted):

```
python3 ft_usage_shadow.py games data/raw/nba_v2/summary/*.json > g.jsonl
python3 ft_usage_shadow.py ctg --players <players csv> --teams <four factors csv> > ctg.jsonl
python3 ft_usage_shadow.py state --games g.jsonl --cutoff 2026-12-27 > state.jsonl
python3 ft_usage_shadow.py shadow --state state.jsonl --ctg ctg.jsonl --manifest <manifest.json> --pred data/predictions/nba_2026-12-27.json --scoreboard data/raw/nba_v2/scoreboard/2026-12-*.json > shadow.jsonl
python3 ft_usage_shadow.py postmortem --state state_20261225.jsonl --games g.jsonl --cutoff 2026-12-25 > pm.jsonl
```

## Files

| File | Rows | Content |
|---|---:|---|
| `g237.jsonl` | 344 | Stage 1 output. Byte-identical to `../CLA-147_scripts/g147.jsonl` (`cmp` clean) |
| `ctg237_20261226.jsonl` | 419 | 389 `ctg_player` rows (name key, CTG team code, minutes, usage, usage rank, PSA, TOV%) and 30 `ctg_team` rows (ESPN team code, offence and defence FT Rate with ranks). Five name keys occur twice (traded players) |
| `state237_20261227.jsonl` | 437 | 1 league, 30 team, 406 player rows; games through Dec 25 (none on disk for Dec 26) |
| `state237_20261226.jsonl`, `state237_20261225.jsonl` | 437, 436 | Same at earlier cutoffs (the Dec 26 state equals the Dec 27 state apart from the `cutoff` stamp, because no Dec 26 game is on disk) |
| `shadow_nba10_20261227.jsonl` | 424 | Shadow feed for the Dec 27 slate (12 games), 45 top-level keys |
| `postmortem_nba10_20261225.jsonl` | 36 | Post-mortem rows for the two Dec 25 games on disk |
| `fwd_dec26_raw.jsonl` | 3,812 | Graded Dec 26 Kalshi points, rebounds and assists ticket-legs from `leg_grades` rows of `data/real_kalshi_combos.jsonl` |
| `fwd_dec26_legs.jsonl` | 253 | The same as unique legs (median ask over tickets), joined to the Dec 26 state by Kalshi team code + player token; 251 joined |
| `tests/fixture_*.json(l)` | | Synthetic league: teams AAA and BBB, nine identical games (slate dates 2030-01-01 to 01-09), a settled tenth game `g10` on the fixture slate date, a slate file, a scoreboard with one AAA game missing from the state and one postponed game, a vendor file, and two manifests (captured before and after the forecast) |
| `tests/expected_state.jsonl`, `expected_shadow.jsonl`, `expected_shadow_late.jsonl`, `expected_postmortem.jsonl` | 8, 6, 6, 5 | jq outputs on the fixtures (golden values for the Python tests; shadow goldens have `generated_at_utc` removed) |
| `tests/state_parity_20261221.jsonl` | 426 | Stage 2 at a Dec 21 cutoff; reproduces the CLA-147 feature block on 128 player-opponent pairs |
| `tests/cutoff_2026122{1,5,6}.json` | | One-line cutoff files |

## Checks that ran

Parity of stage 2 against CLA-147 (`legs147x.jsonl`, legs dated 2026-12-21, unique player-opponent pairs):

```
cat S/tests/state_parity_20261221.jsonl ../CLA-147_scripts/legs147x.jsonl | jq -s -c 'def ad($a; $b): if $a == null and $b == null then 0 elif $a == null or $b == null then 999 else (($a - $b) | if . < 0 then 0 - . else . end) end; (map(select(.kind == "player")) | reduce .[] as $r ({}; .[$r.id] = $r)) as $P | (map(select(.kind == "team")) | reduce .[] as $r ({}; .[$r.team] = $r)) as $T | map(select(has("src") and .sd == "2026-12-21" and .um == null and .id != null)) | unique_by(.id + "|" + .opp) | map(. as $l | $P[$l.id] as $p | $T[$l.opp] as $t | select($p != null and $t != null) | {dep: ad($l.f.dep; $p.feat.ft_dep), pf36: ad($l.f.pf36; $p.feat.pf36), usg: ad($l.f.usg; $p.feat.usage_twin), ucv: ad($l.f.ucv; $p.feat.usage_cv), umu: ad($l.f.umu; $p.feat.umu), fpm: ad($l.f.fpm; $p.feat.mean_ftm_l20), pmin: ad($l.pmin; $p.feat.mean_min_l20), mup: ad($l.mup; $p.feat.mean_pts_l20), dfl: ad($l.f.dfl; ($t.ft_allow_idx | log)), dfl10: ad($l.f.dfl10; ($t.ft_allow_idx_l10 | log)), ofl: ad($l.f.ofl; ($t.ft_draw_idx | log))}) | {n_pairs: length, max: (reduce .[] as $r ({}; reduce ($r | to_entries[]) as $e (.; .[$e.key] = ([(.[$e.key] // 0), $e.value] | max))))}'
```

Result: 128 pairs; maximum absolute difference 0 on ten fields; `usage_cv` differs by up to 0.0013 because the state rounds per-game usage to three decimals (as `feat147.jsonl` does) and the leg table did not. The same check with `state237_20261225.jsonl` and `.sd == "2026-12-25"`: 72 pairs, maximum difference 0.

Team-quality check behind report section 10.2 (`state237_20261227.jsonl`, team rows): Pearson r of `ft_allow_idx` with `D.pts / D.n` (+0.39), with `(D.pts - D.ftm) / D.fga` (+0.40) and with `(O.pts - D.pts) / O.n` (−0.45).

Leak guard (fixture, manifest captured after the forecast): all six rows have `ctg: null`, and the rows are otherwise identical to the run with the earlier manifest.

## Analysis passes (report sections 8 to 10)

All are single-line `jq -s -c` programs over `../CLA-147_scripts/legs147x.jsonl`, `../CLA-147_scripts/feat147.jsonl` and `fwd_dec26_legs.jsonl`. Shared helpers:

```
def cs(f): length as $n | if $n == 0 then [null, null] else ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, (if $C > 1 then ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)] end;
def slope: (map(.x) | add / length) as $mx | (map(.y) | add / length) as $my | (map((.x - $mx) * (.x - $mx)) | add) as $sxx | ((map((.x - $mx) * (.y - $my)) | add) / $sxx) as $b | (group_by(.c) | map(map((.x - $mx) * ((.y - $my) - $b * (.x - $mx))) | add)) as $g | ($g | length) as $C | [$b, ((($g | map(. * .) | add) * $C / ($C - 1) | sqrt) / $sxx)];
```

- **Flag table on real legs.** Rows: `src == "panel"`, features present, `bid != null`, `ask - bid < 0.05`; `iD = exp(f.dfl)`, `iO = exp(f.ofl)`. Contrast = `slope` of `hit - ask` on the 0/1 flag with `c = sd`. Halves split at `sd <= "2026-12-12"`.
- **Walk-forward haircut.** For each slate date `d` with at least 100 flagged and 100 unflagged legs on earlier dates: `delta = mean(hit - ask | flagged, earlier) - mean(hit - ask | unflagged, earlier)`; flagged legs on `d` get `clip(ask + delta, 0.01, 0.99)`; Brier of that against Brier of the ask, paired difference through `cs`.
- **Walk-forward logistic (report 8.3b).** Rows as in the flag table with `0.7 <= ask <= 0.99`; offset `log(ask / (1 - ask))`; regressors `[1, F1 on points YES, F2 on points NO, F3 on points, F4 on YES]`; `fit($rows; $K; $lam)` = eight Newton steps with ridge 1 on the non-intercept terms, solved by the Gauss-Jordan `solve` from `../CLA-147_scripts/README.md` section 3; test dates are the unique slate dates from index 5 on, each fitted on `sd < d`. About 90 seconds in the foreground.
- **Date-cluster bootstrap (report 8.1).** Per-date sums of `hit - ask` and counts for flagged and unflagged legs; 4,000 resamples of the 17 dates drawn with the generator `x = (x * 48271) % 2147483647`, seed 20261227, index `x % 17`; contrast = difference of pooled means; 2.5th and 97.5th percentiles.
- **Post-mortem backtest.** `feat147.jsonl`, `rt == "pl"`, `FO.n >= 8`, `pmin >= 24`; the four components use the stage 4 formulas on the `W` block and tonight's line `y`; proxy floor = `5 * floor(0.6 * mean points / 5)`, kept when at least 5.
- **Pass-through.** `slope` of `y.ftm - (W.ftm / W.min) * y.min` on `(W.ftm / W.n) * (y.min / mean minutes) * (iD - 1)`.
- **Dec 26 join.** Ticker regex `^(?<ser>[A-Z0-9]+)-(?<gm>[0-9A-Z]+)-(?<tm>[A-Z]{3})(?<pl>[A-Z]+)(?<j>[0-9]*)-(?<k>[0-9]+)`; opponent = the other three-letter code in `gm[7:13]`, mapped back to ESPN codes; player = state row whose Kalshi team code + (initial + all surname words, or initial + last word) equals `tm + pl`, retried with a trailing `PG|SG|SF|PF` removed.

## Consumer example that ran (pre-bet audit line)

```
jq -r 'select(.status == "OK" and (.flags | index("FT_STINGY_OPP")) and any(.rungs[]; .region == "floor" and .prod_p >= 0.9)) | "FT-audit " + .slate_date + " " + .player_name + " (" + .team + " v " + .opponent + "): opp allows " + (.opp.ft_allow_idx | tostring) + "x league FTA rate [" + .opp.band + "], expected FT shift " + (.exp.ft_pts_shift | tostring) + " pts, pf36 " + (.player.pf36 | tostring) + ", usage twin " + ((.player.usage_twin * 1000 | round / 10) | tostring) + " vs CTG " + ((.ctg.usage // "na") | tostring) + " (" + (.ctg.age_days | tostring) + "d old), leg flags " + ([.leg_flags | to_entries[] | select(.value) | .key[0:2]] | join("+")) + (if (.team_games_missing + .opp_games_missing) > 0 then ", STALE " + (.team_games_missing | tostring) + "+" + (.opp_games_missing | tostring) + " games missing" else "" end) + " | shadow only, stake change 0 USD"' S/shadow_nba10_20261227.jsonl
```

Key-match checks: the Dec 26 Kalshi join (251 of 253 unique legs) is described under "Analysis passes"; the Dabble check keys every `lg == "nba"` player of `../CLA-088_scripts/legs_u.jsonl` with the letters-only lower-case name and its suffix-stripped form against the state's player names (210 of 210 players, 523 of 523 legs).

## Traps met

- The forecast file and the stage 1 game lines both have a `players` key. Stage 2 and 3 pick the forecast by `has("model_version")` and games by `has("teams")`; a cutoff file must therefore carry a `model_version` key.
- `data/raw/nba_v2/summary/` still holds 344 games: nothing for Nov 18–30 (93 games), most of Dec 22, 23 and 25, and none of Dec 26. On the Dec 27 slate 20 of 24 teams have one to three games missing from the state. The feed reports this per row (`team_games_missing`, `opp_games_missing`, flag `FT_STALE_STATE`).
- Pass every scoreboard file since the oldest team `last_d` to stage 3, or missing games are undercounted. Events are de-duplicated by id; postponed and cancelled events are not counted.
- The first stage 3 run emitted rungs for every player with a pmf (2,993 ceiling rows, mostly bench players). Rungs are now emitted only when `status == "OK"`.
- A first draft of the Dec 26 summary failed on 19 legs that carry neither an ask nor a calibrated probability. Those legs count toward hit rates and are left out of ask and Brier means (`n_priced`).
- CTG lists a traded player once per team. The join prefers the row whose CTG team code matches the forecast team (ESPN codes NY, UTAH, WSH, GS, NO, SA map to NYK, UTA, WAS, GSW, NOP, SAS), otherwise the row with more minutes, and sets `ctg.multi_row`.
- jq prints `-0` for a negative zero (`ft_pts_shift` of a player with no free throws). The Python comparer treats `-0` and `0` as equal.
- `usage_cv` of a constant series is about 2e-16, not exactly 0; compare with a tolerance.
- Kalshi player tokens: see `../CLA-228_scripts/kalshi_tokens_seen.json` and the notes in `../CLA-230_scripts/README.md`. The feed carries both spellings (`kalshi_player_key`, `kalshi_player_key_alt`); the Dec 26 join matched 251 of 253 unique legs with them.
