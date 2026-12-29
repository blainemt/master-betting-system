# CLA-532 scripts: cross-sport transfer of bench-depth minutes stability

Built 2026-12-28 (about 01:10 to 01:45 PT) by Claude Architect worker 6. Research only. Every number came from a single-line inline `jq` program run from the repo root. `cla532_rotation_stability_shadow.py` is a prototype that has **not been executed**, because `python3` needed approval in this runner. Run its `--selftest` first.

No SQLite file, `-wal`/`-shm` file, network source or production file was opened. Nothing was committed.

**Holdout.** NHL boxes end 2026-12-22 and the production-pmf legs end 2026-12-21. NFL 2026 is cut at week 15, the last game being MNF on Dec 21. The placed NFL legs join only through week-15 snaps. NCAAF is filtered to `d < 2026-12-27`. MLB covers the 2023–2026 regular seasons. No result from Dec 27 or later was read.

`S` = `research/claude_architect/reports`. Type the path in full, because the runner rejects shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl_team532.jsonl` | 1,200 | NHL team-games (2026-27, to Dec 22): `nF`, `nD`, `b6` (TOI share of forwards ranked 7+), `d3` (TOI share of D ranked 5+), `n10` (skaters 10:00+), `ot`. `pre` holds the as-of team window over the last 8 games (`b6m`, `b6s`, `d3m`, `d3s`, `n10m`, `alt` = games not dressing 12F). `pl[]` holds each skater with as-of last-10 TOI `pn`, `tm`, `ts` |
| `out_nhl_mech.json` | 1 | Persistence: level vs volatility, team split-half, player TOI SD vs tonight's absolute deviation |
| `out_nhl_legs.json` | 1 | Production-pmf legs (`CLA-517_scripts/nhl_joined.jsonl` `sp`/`pp`) by flag: SOG YES 85%+, SOG NO 85%+, points YES 60%+; walk-forward additive-shift Brier |
| `nfl532.jsonl` | 6,332 | NFL RB/WR/TE player-games, 2023 through 2026 wk15, where the player has 4+ earlier games and an as-of mean snap share of 0.5+. Window `a` holds the last 6 games: `mo`, `so` (snap SD), `lo` (min), `ms`/`ss` (main yards), `mt` (touches/targets) |
| `out_nfl.json` | 1 | Snap-volatility persistence and synthetic floor/ceiling legs against an expanding base rate per position |
| `out_nfl_placed.json` | 1 | Flag on placed, priced NFL receiving legs (`CLA-412_scripts/legs_mech.jsonl`), unique by ticker+side |
| `mlb532.jsonl` | 16,063 | MLB appearances of 50+ pitches (2023–2026) with an as-of same-season window over the last 6 starts: `pm`, `ps` (pitch SD), `pam`, `pas`, `pmin` |
| `out_mlb.json` | 1 | Per-season leash persistence and short-start effect; real 2026 Kalshi K ladders (`CLA-351_scripts/starters351.jsonl`) by flag |
| `ncaaf_rush.jsonl` | 3,452 | NCAAF rushing lines from 311 ESPN summaries, with carry share `cs`. ESPN gives no position |
| `out_ncaaf.json` | 1 | Lead-back carry-share volatility persistence (mechanism only) |
| `cla532_rotation_stability_shadow.py` | — | Unexecuted shadow tagger, schema `cla532.rotation.v1` |

## Shared jq definitions

```
def q($p): sort | .[((length - 1) * $p | floor)];
def b(c): if c then 1 else 0 end;
def r4: . * 10000 | round / 10000;
def sd(a): (a|length) as $n | if $n < 2 then null else ((a|add)/$n) as $m | ((a|map((.-$m)*(.-$m))|add)/($n-1)|sqrt) end;
def corr(a): ...Pearson r on [[x,y],...]... (as in CLA-517 M2);
def dck(fl; v): flagged-minus-unflagged mean of v, SE clustered by .d (CLA-517 README);
def wf(fl): on each date, add the mean residual (y - cp) of flagged legs from EARLIER dates (once 50 exist) to flagged legs' cp, clip [0.005, 0.995]; report Brier b0 (unshifted) and b1, and z of the per-date summed Brier difference (negative = shift helps).
```

## Builders as run

NHL team/player as-of table:
```
jq -s -c '<sd, mean>; group_by(.gid + "|" + .T) | map(. as $G | ($G|map(select(.pos=="F"))|sort_by(-.toi)) as $F | ($G|map(select(.pos=="D"))|sort_by(-.toi)) as $Dd | {gid: $G[0].gid, d: $G[0].d, T: $G[0].T, O: $G[0].O, nF: ($F|length), nD: ($Dd|length), b6: ((($F[6:]|map(.toi)|add) // 0) / ($F|map(.toi)|add)), d3: ((($Dd[4:]|map(.toi)|add) // 0) / ($Dd|map(.toi)|add)), n10: ($G|map(select(.toi >= 600))|length), ot: $G[0].ot, pl: ($G|map({p, pos, toi, sog, pts}))}) | sort_by(.d) | group_by(.d) | reduce .[] as $Day ({tm: {}, pl: {}, out: []}; .tm as $TM | .pl as $PL | .out += ($Day | map(. as $g | ($TM[$g.T] // []) as $h | {..., pre: {n: ($h|length), b6m: mean($h|map(.b6)), b6s: sd($h|map(.b6)), d3m: ..., d3s: ..., n10m: ..., alt: ($h|map(select(.nF != 12))|length)}, pl: ($g.pl | map(. as $r | ($PL[$r.p|tostring] // []) as $ph | $r + {pn: ($ph|length), tm: mean($ph), ts: sd($ph)}))})) | reduce $Day[] as $g (.; .tm[$g.T] = (((.tm[$g.T] // []) + [{b6: $g.b6, d3: $g.d3, n10: $g.n10, nF: $g.nF}]) | .[-8:]) | reduce $g.pl[] as $r (.; .pl[$r.p|tostring] = (((.pl[$r.p|tostring] // []) + [$r.toi]) | .[-10:])))) | .out[]' S/CLA-517_scripts/nhl_sk.jsonl > S/CLA-532_scripts/nhl_team532.jsonl
```
A whole date is featurised before any of its rows updates the state, so a game never sees itself or a same-day game.

NFL: `cat S/CLA-517_scripts/nfl_wk.jsonl S/CLA-517_scripts/nfl_snap.jsonl | jq -c -n` joins weekly yards to snaps on `g|nm` and drops QBs. The main stat is rush+rec yards for RBs and rec yards for WR/TE; touches are carries+targets for RBs and targets for WR/TE. It then sorts by (y, w), groups by week and applies the same date-first reduce with a last-6 window per `y|nm|pos`. Output keeps `a.n >= 4 and a.mo >= 0.5`.

MLB: `cat S/CLA-255_scripts/pg_2023.jsonl ... pg_2026.jsonl | jq -c -n` selects `pitches >= 50`, groups by `game_date`, and keeps a last-6 `[pitches, pa]` window per `season|pitcher`. Output keeps `a.n >= 3`.

NCAAF: `cat data/raw/cfb/summary/4018*[0-9].json | jq -c` keeps games with `header.competitions[0].date < 2026-12-27` and writes one row per rushing athlete with `cs = car / team carries`.

## Leg constructions

- NHL (as CLA-517 N6): per player-game, the tightest SOG YES floor with production cp ≥ 0.85, the loosest SOG NO ceiling with cp ≥ 0.85, and the points YES rung with cp ≥ 0.60. Flags use expanding 80th-percentile cuts: `fV` TOI CV, `fT` team `b6s`, `fDD` team `d3s`, `fD` team `b6m` (deep rotation); `star` = as-of TOI ≥ 18:00.
- NFL synthetic: the yards floor is `floor(0.5 × as-of mean)` when 10+. The NO ceiling is `stat < ceil(1.6 × mean)` when the mean is 20+. The touch floor is `floor(0.5 × mean touches)` when the mean is 4+. `cp` is the expanding hit rate of the same kind and position on earlier weeks (0.85 until 100 exist). `fV` is an expanding 80th-percentile cut of snap SD; `fC` is a last-6 minimum snap share under 0.40.
- NFL placed: the cut is fixed at 0.1622, the 80th percentile over 2023–2025 rows. Legs join on 2026 `wk|name` and keep `m != null` and a settled result.
- MLB: the `tight`/`safe` K floors with mid ≥ 0.85 and the `csafe` NO ceilings with NO mid ≥ 0.85 (research only; NO ceilings are banned live). `fV` is the expanding 80th-percentile cut of the pitch-count SD over joined rows (once 300 exist); `fM` is a last-6 minimum under 70 pitches.

## Traps

- NHL `sog_no85` qualifies on every player-game (12,383). The loosest 85% ceiling always exists, so the cell is dominated by depth players with ceilings at 1–2 SOG.
- The production points pmf is miscalibrated low (points YES 60%+ hit 71.4% against cp 65.0%). Read the flag contrasts as differences between flagged and unflagged legs, not as absolute calibration.
- ESPN NCAAF summaries carry no athlete position and only about 5 games per team before bowls. `out_ncaaf.json` uses an in-sample cut, so it is a mechanism table only.
- `legs_mech.jsonl` has `m` null on many YES legs; only 85 YES and 161 NO legs are priced and join.
- A `$(...)` or `;` compound in Bash needs approval. Run one plain command per call.
