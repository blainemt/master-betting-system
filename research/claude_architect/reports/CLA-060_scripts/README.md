# CLA-060 helper notes

All work was read-only and ran from the repo root on 2026-12-26 PT. Python and DuckDB were refused in the worker session, so every program was an inline single-line `jq` call. No SQLite file, parquet file or network resource was opened.

The extract commands below are given in full. The analysis passes are described by their inputs, grouping and formulas, with the key output of each; they were not saved as files because `jq -f` is refused in this runner.

## Extracts

### `games.jsonl` (482 rows)

```
cat data/raw/nhl_box/*.json | jq -c '
def mins: if . == null then 0 else (split(":") | (.[0]|tonumber) + (.[1]|tonumber)/60) end;
def frac: if . == null then [0,0] else (split("/") | map(tonumber)) end;
def side($s; $o): . as $g | $g[$s] as $t | $g.playerByGameStats[$s] as $p
 | {t: $t.abbrev, score: $t.score, sog: $t.sog,
    gl: ($p.goalies | map({id: .playerId, n: .name.default, st: .starter, m: (.toi|mins),
         sa: (.shotsAgainst // 0), ga: (.goalsAgainst // 0),
         ppsa: (.powerPlayShotsAgainst|frac|.[1]), ppga: (.powerPlayGoalsAgainst // 0),
         evsa: (.evenStrengthShotsAgainst|frac|.[1]), evga: (.evenStrengthGoalsAgainst // 0),
         shsa: (.shorthandedShotsAgainst|frac|.[1]), shga: (.shorthandedGoalsAgainst // 0), dec: .decision})),
    sk: (($p.forwards + $p.defense) | map(select((.toi|mins) > 0)
         | {id: .playerId, n: .name.default, d: (if .position == "D" then 1 else 0 end),
            s: .sog, g: .goals, a: .assists, p: .points, ppg: .powerPlayGoals, pim: .pim,
            m: ((.toi|mins) * 100 | round / 100)}))};
select(.gameState == "OFF" or .gameState == "FINAL")
| {id, date: .gameDate, start: .startTimeUTC, a: side("awayTeam"; "homeTeam"), h: side("homeTeam"; "awayTeam")}'
```

Notes: game `2026020449` has no skater rows and is dropped by every pass. 28 of 964 sides have no `starter` flag; the starter is then the goalie with the most minutes. A team's power-play shots are the opposing goalies' `ppsa`.

### `sg.jsonl` (17,316 rows)

One row per skater-game from `games.jsonl`: `gid, date, team, opp, hm, id, n, d, s, g, a, p, ppg, pim, m`, team context `tg, tga, tsog, osog, pps, tppg, opim`, opposing starter `og, ogm, ogn`, the skater's season values `gp, sppg, r1, r2, r3, atoi, asog`, and `tier` (`A` sppg >= 0.9, `B` >= 0.6, `C` >= 0.35, `D` below, `x` under 10 games).

### `goalie_games.jsonl` (6,804 rows) and `gctx.jsonl` (5,968 rows)

`goalie_games.jsonl` flattens `research/nhl/goalie_features_cache/goalie_games_{20242025,20252026,20262027}.json` to `s, gid, d, id, n, t, o, hr, gs, ga, sa, toi`.

`gctx.jsonl` has one row per team-game with at least five earlier team games in the season:
- `st`: the goalie with `gs == 1`.
- `n1id`: most starts in the team's previous 10 games, ties to the most recent. `isn1 = (st == n1id)`.
- `b2b2`: the team's previous game was one day earlier.
- `qst`, `qn1`: `(GA_before + 600 * lg) / (SA_before + 600)` over all of that goalie's earlier rows in the three-season log, `lg` = total GA / total SA.

### `sc_sides.jsonl` (76 rows), `dfo_pages.jsonl` (61 rows)

`sc_sides.jsonl`: one row per team-side from `research/nhl/near_tip/nhl_near_tip_2026-12-{17,18,21,22,26}.json`, games with a pregame snapshot only: goalie `name`, `status`, `upd` (status timestamp), `start`, `snap`, `m` (minutes to puck drop at the snapshot), `b2b`, `flips`.

`dfo_pages.jsonl`: `grep -H -o '{"props".*}' <saved html> | jq -R 'capture("^(?<f>[^:]+):(?<l>.*)") ...'` over the eight saved pages in `research/nhl/pregame_*/`; fields are the page file, teams, game time, each goalie's name, strength and news timestamp.

### `ft_legs.jsonl` (2,461), `ft_rows.jsonl` (11,663), `ft_results.jsonl` (2,149)

`grep -h '"sport":"nhl"' research/forward_tracker/log.jsonl`, reduced to ticker, side, threshold, team, teams, tip, logged time, model and calibrated probability, ask and bid. `ft_legs.jsonl` groups by ticker and side and keeps the first row and the last row logged before tip. `ft_results.jsonl` is `grep -h 'KXNHL' research/forward_tracker/results.jsonl`, last row per ticker.

Tracker times end in `-08:00`. To compare with UTC stamps, parse them as if UTC and add 28,800 seconds.

## Passes and key outputs

| Pass | Inputs | Method | Key output |
|---|---|---|---|
| P1 status grading | `sc_sides`, `games` | Join on game id and team; compare last names of the named goalie and the box starter | Confirmed 40/40, Likely 13/14, Unconfirmed 6/6. One false mismatch from an accent (Merilainen) was corrected by reading. Lead hours listed per status |
| P2 starter rule | `goalie_games` | Rolling No.1 as above; rates by back-to-back position and by the No.1's share of the last 10 | 55.9% all, 62.1% no back-to-back, 29.4% second leg; goals charged 2.823 vs 2.923 |
| P3 team correlations | `games` | Pearson correlations over 962 team-games | Table in report §5.1 |
| P4 tier rates | `sg` | Rates and residuals by tier and bucket | Report §1.2, §5.2 |
| P5 pairs | `sg` | All teammate and opponent pairs per game; ratio and phi as defined in report §1.2 | Report §5.3 |
| P5b clustered errors | `sg` | Per-game sums d_g of (joint − r1·r2); SE = sqrt(G · var(d_g)) / Σ sqrt(r1(1−r1)r2(1−r2)) | Teammates phi 0.168 ± 0.029; opponents −0.045 ± 0.024 |
| P6 goalie context | `gctx`, `sg` | Join on game id and opposing team; residuals with game-clustered errors | Report §3.2 |
| P7 tracker timing | `ft_legs`, `ft_results` | Hit rate, first and last ask, log loss of mid; paired subset first >= 6h and last <= 3h | Ask change −3.51 ± 0.40 points on 876 legs |
| P8 status and flips | `ft_legs`, `ft_results`, `sc_sides` | Join on date and opposing team | Report §4.2, §4.3 |
| P9 clustering | `sg` | Variance of the count of 2+ skaters per team-game against Σ r(1−r) | Ratio 1.88 team, 1.77 game |
| P10 predictability | `sg` | Correlation of game value with the team's leave-one-out mean | Power-play shots 0.10, shots 0.24 |
| P11 power-play unit proxy | Evolving-Hockey GAR and RAPM CSVs, `sg` | Top five per team by (TOI_All − EV TOI)/GP, halved if SHD_GAR is non-zero and PPO_GAR is non-zero, zero if only SHD_GAR is non-zero; join on team, first initial and last name | Both on unit phi 0.189 ± 0.033 |
| P12 copula | none | Abramowitz-Stegun normal CDF, bisection inverse, Simpson integration for the bivariate tail and the one-factor stack | Report §5.3 rho column and §6 |
| P13 sensitivity | P4 output | Poisson(3.184) weights on forward differences of the by-team-goals rates | Report §3.3 |

## Pitfalls met

- Inside `$q[(length / 3 | floor)]`, `length` is the length of the current input, not of `$q`. The goalie-quality cut points in report §3.2 therefore sit at the 47th and 94th percentile, and the report says so.
- A whole-season "No.1" label and a whole-season save rate both include the game being scored. They produced effects two to four times larger than the pre-game versions (report §3.5).
- In a slurped stream that mixes `games.jsonl` and `sg.jsonl`, `.a` is an object in one and the assists count in the other. Select game rows with `has("h")` and skater rows with `has("tier")`.
- Evolving-Hockey team codes `L.A`, `N.J`, `S.J`, `T.B` map to `LAK`, `NJD`, `SJS`, `TBL`.
