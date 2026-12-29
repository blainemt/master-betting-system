# CLA-238 Implementation Prototype: Referee Crew Whistle Rate

Claude Architect, Worker 5. Written Sunday, December 27, 2026 (Pacific time).
Scripts, fixtures and outputs: `research/claude_architect/reports/CLA-238_scripts/` (see its `README.md`).

## 1. Summary

**Recommendation: ship the crew whistle feature as a shadow tag with zero weight. Do not use it to price, gate or size any leg.** The prototype works end to end and its flags do predict whistles, but the effect on 90%+ legs is too small to improve calibration or Brier score.

What was built:

- A five-stage pipeline that turns ESPN summaries and the pregame officials snapshots in `research/context/` into two shadow files: one row per game and one row per leg.
- It covers NBA and NHL before tip. NCAAB is rated after the fact only, because no pregame NCAAB assignments are on disk. NFL, NCAAF and MLB get no rows (section 3).
- All stages ran as inline `jq` programs. Python is refused in this runner, so `crew_whistle.py` and its 32 unit tests are an unexecuted port. Run `python3 -m unittest test_crew_whistle -v` before relying on it.

What the tests show:

| Question | Answer | Evidence |
|---|---|---|
| Does a crew's past whistle rate predict the next game's whistles? | Yes, weakly. | One crew SD adds 0.90 fouls per 48 in the NBA (SE 0.11, 2,656 games), 1.35 fouls per 40 in NCAAB (SE 0.17, 1,257 games), 0.25 power-play chances in the NHL (SE 0.04, 2,970 games). |
| Does it move game totals? | NBA and NCAAB by about 1 point per crew SD. NHL not at all. | NBA +0.95 points (SE 0.31); NCAAB +1.11 (SE 0.42); NHL +0.04 goals (SE 0.04). |
| Does it improve leg probabilities? | No. | 1,832 out-of-sample NBA legs at 90c+: Brier 0.06535 with the mid, 0.06544 with the crew term added. Difference +0.00009 (SE 0.00016). The same holds on min(model, mid): 0.06536 against 0.06545. |
| Is there any leg-level signal? | A small one in the expected direction, not yet reliable. | Pooled signed slope +0.84 points of hit rate per crew SD on 2,914 legs (placebo SD 0.42; 3 of 83 placebo shifts were as large). |
| Do the crew vetoes already deployed in BP-88 protect anything? | No measured benefit. | NHL NO Over 9.5 hit 92.7% under high-whistle crews and 92.6% under neutral crews (454 and 1,947 games). |

Three things in this report are new relative to CLA-148 and CLA-156:

1. **The raw crew index carries a seasonal offset** (NBA mean about −0.3 to −0.5). Flags cut at ±1 SD of the raw index were lopsided: 3 high-whistle games against 26 low. The prototype centres and scales z on rated games strictly before each date, which gives 17% high and 16% low this NBA season.
2. **The pregame path is now exercised.** All 176 NBA and NHL crews in the December snapshots were fetched before tip. 59 of 60 pregame NBA crews matched the post-game crew, and pregame scoring reproduced the as-of rater to 0.00005.
3. **The whistle effect on NBA and NCAAB totals is measurable** (about 1 point per crew SD). That is worth roughly 1 point of probability on a 93% tail total at an extreme crew. It is not validated against market prices.

## 2. What ran and what did not

| Item | Status |
|---|---|
| `stage_a_games.jq`, `stage_b_rater.jq`, `stage_c0_context.jq`, `stage_c_shadow_games.jq`, `stage_d_shadow_legs.jq` | Ran inline. All numbers and output files in this report come from them. |
| `crew_whistle.py`, `test_crew_whistle.py` | Written, **never executed**. `python3 -c "print(1)"` was refused. |
| Fixtures in `tests/` | Golden outputs produced by the jq programs. The hand-computed values in section 9 were checked against them. |
| Parquet, DuckDB, any SQLite database | Not read. |
| Production code, daemons, bets, RFQs, git | Not touched. |

`jq --arg` and `jq -f` are also refused, so stage B reads the sport from its rows and stage C reads its clock from the input stream. The saved `.jq` files are the exact program bodies that ran.

## 3. Data and coverage

| Sport | Finished games with officials and whistles | Pregame assignments on disk | Prototype status |
|---|---|---|---|
| NBA | 4,004 games: 3,660 from `research/context/ref_history/nba_games_refs.csv` (2023-24 to 2025-26, via the CLA-148 extract) plus 344 from `data/raw/nba_v2/summary` (2026-27, to Dec 25) | 89 games on 12 dates, Dec 8 to Dec 26 (`research/context/<date>.json`, source official.nba.com) | Full pregame path |
| NHL | 4,354 games to Nov 28, 2026 (CLA-148 extract of the right-rail history) | 87 games on 11 dates, Dec 8 to Dec 26 (source scoutingtherefs.com) | Pregame path, scored from a rating state frozen on Nov 28 (`STATE_STALE`) |
| NCAAB | 2,696 games with two or more officials, from 2,754 finished summaries in `data/cbb/summaries` | None. The 437 NCAAB context rows read `not_covered_ncaab` | Post-game rating only; every pregame row is `CREW_MISSING` |
| NFL | Referee name in `data/raw/nfl_games.csv`; no penalty counts readable | None | No rows. CLA-148 found no persistence (r = −0.02) |
| NCAAF | ESPN summaries list no officials (0 of 314, CLA-148) | None | No rows |
| MLB | Umpire work is a separate feature, rejected in CLA-095, CLA-170, CLA-199 and CLA-216 | None | No rows |

Coverage gaps that matter:

- **NBA box scores have holes.** 344 summaries are on disk against roughly 460 games played (count from the CLA-231 README). Referee game counts are therefore lower than true. The index is still strictly as-of.
- **Pregame snapshots are missing on some dates** (Dec 14, 15, 19, 20, 21, and no Dec 27 file existed at run time). 956 of 3,782 replay legs sit in games with no pregame crew row.
- **NHL referee history stops on Nov 28.** Every December NHL crew is scored from that state. Games after Dec 12 carry `STATE_STALE`.

## 4. Feature definitions

All quantities are computed per sport. A game on date *d* uses only games on dates before *d*: every game of a date is scored before any result of that date is added.

**Whistle measures per game**

| Symbol | NBA | NCAAB | NHL |
|---|---|---|---|
| `w` (whistles) | personal fouls, both teams, per 48 minutes | personal fouls per 40 minutes | power-play chances, both teams |
| `f` | free-throw attempts per 48 | free-throw attempts per 40 | penalty minutes |
| `t` | points per 48 | points per 40 | goals |

Minutes are regulation plus 5 per overtime period, counted from the ESPN line scores.

**League base** `lg(d)`: the season-to-date mean, blended with last season's mean at a weight of 30 games: `(sum + 30 × prior_mean) / (n + 30)`. With no prior season it is the plain season-to-date mean.

**Team adjustment**: each team's summed game deviation from the league base, shrunk by `Kt` games: `team_adj = sum_dev / (n + Kt)`. Teams reset each season.

**Game residual**: `e = w − lg − team_adj(home) − team_adj(away)`.

**Referee rating**: each referee's summed residual, shrunk by `K` games: `rating = sum_e / (n + K)`. At a season change both the sum and the count are multiplied by 0.6.

**Crew index**: `cw_idx = Σ rating` over the assigned referees (`cf_idx` and `ct_idx` likewise for `f` and `t`). `crew_n_min` is the smallest referee game count in the crew.

**Centred z**: `cw_z = (cw_idx − mu) / sd`, where `mu` and `sd` are the mean and SD of `cw_idx` over rated games of the current season before the date. Until the season has 100 rated games, last season's values are used. With neither, z is null (`STATE_UNSCALED`).

| Parameter | NBA | NHL | NCAAB |
|---|---|---|---|
| Referee shrinkage `K` (games) | 100 | 100 | 40 |
| Team shrinkage `Kt` (games) | 8 | 8 | 4 |
| Prior-season league weight (games) | 30 | 30 | 30 |
| Season carry-over | 0.6 | 0.6 | 0.6 |
| Rated crew: `crew_n_min` at least | 10 | 10 | 5 |
| Crew size expected | 3 | 2 | 3 |

`K`, the carry-over and the floors are those of CLA-148 and CLA-156, where a grid over K 25 to 200 changed the correlation by 0.01. They were not re-tuned here.

**Flags** (rated crews only for the first four)

| Flag | Rule |
|---|---|
| `HIGH_WHISTLE` / `LOW_WHISTLE` | `cw_z ≥ 1` / `cw_z ≤ −1` |
| `HIGH_FT_OR_PIM` / `LOW_FT_OR_PIM` | `cf_z ≥ 1` / `cf_z ≤ −1` |
| `STATE_STALE` | rating snapshot more than 14 days older than the slate |
| `FETCH_TIME_UNKNOWN` | crew present but no fetch time, or fetch and tip carry different UTC offsets |
| `UNKNOWN_REF` | a referee with no history |
| `PROD_INDEX_DISAGREES` | `cw_z` and the production whistle z have opposite signs and differ by 1 or more |
| `BP88_NHL_REF_VETO` | the deployed NHL rule would fire: production `pp_opp_z ≥ 1`, `pim_z ≥ 1`, power-play index above 0.15 or penalty-minute index above 0.75 |
| `BP88_NBA_FAST_PACE_VETO` | the deployed NBA rule would fire: production `pace_z ≥ 1` |

The two `BP88_*` flags copy the thresholds in `research/live_snipe/tail_total_boosters.py` lines 40 to 52 and the logic at lines 899 to 935 (file state at 6:40 AM today). They are logged so the audit can score those vetoes; this prototype does not apply them.

**Status** (first match wins)

| Status | Meaning | `usable_prebet` |
|---|---|---|
| `CREW_MISSING` | fewer than two officials listed | false |
| `STATE_MISSING` | no rating snapshot dated before the slate | false |
| `STATE_UNSCALED` | snapshot has no centre and scale yet | false |
| `CREW_POSTTIP` | assignment fetched at or after tip | false |
| `CREW_UNRATED` | `crew_n_min` below the floor | false |
| `RATED` | everything present | true only if the fetch time is known and before tip |

**Leg direction.** `whistle_sign` is the stated direction of "more whistles" for a YES, over or more leg: +1 for NBA points and totals, NHL points, goals, assists, shots and totals, NCAAB points and totals; 0 for NBA rebounds, assists and threes. NO, under and less legs take the opposite sign. `x_signed = whistle_sign × cw_z`. `WHISTLE_TAILWIND` is `x_signed ≥ 1`, `WHISTLE_HEADWIND` is `x_signed ≤ −1`.

**Shadow probability.** `p_shadow = sigmoid(logit(p_base) + coef × x_signed)` with `coef = 0`, so `p_shadow = p_base` exactly. `p_base` is supplied by the caller; the replay uses min(model, mid), the house anchor from CLA-184.

## 5. Pipeline

```
A   ESPN summary                    -> {sp, gid, d, s, h, a, refs[], mins, pf, fta, pts, w, f, t}
B   game rows of one sport          -> per game: cw, cf, ct, zw, zf, zt, nmin, residuals
                                       per date (latest season, last 30): {kind: "snap", asof, K, zs, R}
                                       once: {kind: "state", L, P, M, MP, T, R}
C0  research/context/<date>.json    -> {src: "ctx", k, sp, slate, ev, tip, fa, refs[], prod}
C   snaps + ctx rows + clock        -> shadow game rows   cla238.crew_whistle.game.v1
D   game rows + leg requests        -> shadow leg rows    cla238.crew_whistle.leg.v1
```

Stage B, in pseudocode:

```
sort games by (date, game id); drop duplicate ids, games with < 2 officials, games with no whistle count
for each date D in order:
    if season changed: P = last season's league mean; reset league and teams;
                       referee sums and counts *= 0.6; MP = last season's index mean/SD (if >= 100 games)
    zs = this season's index mean/SD if >= 100 rated games else MP
    lg = blended league base
    for each game on D:                      # score every game first
        idx = sum over refs of sum_e / (n + K)
        z   = (idx - zs.mu) / zs.sd
        e   = w - lg - team_adj(home) - team_adj(away)
    for each game on D:                      # then update
        league += w; teams += (w - lg); refs += e
        if crew_n_min >= floor: index mean/SD accumulators += idx
    snapshot {asof: D, R, zs}
```

Stage C picks, for each pregame game, the latest snapshot with `asof < slate_date`. A snapshot dated on or after the slate is never used, which is what makes the replay honest.

**Daily run order** (proposed; nothing is scheduled): after the context builder writes `research/context/<date>.json`, run A (new summaries only), B, C0, C, then D against the builders' candidate legs. Each stage ran in seconds for NBA and NHL; stage A over the NBA summaries is the slowest step.

## 6. Shadow-output schema and consumer contract

### 6.1 Game rows: `cla238.crew_whistle.game.v1` (51 keys)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla238.crew_whistle.game.v1`, `ref_crew_whistle`, `shadow` |
| `generated_at_utc` | string | run clock |
| `sport`, `slate_date`, `game_key`, `event_id`, `home`, `away`, `tip_local` | string | `event_id` is the ESPN id; `game_key` is the context key, for example `NBA:POR@WSH:2026-12-26` |
| `crew_names`, `crew_keys` | string[] | names as published; letters-only lower-case keys |
| `crew_size`, `crew_expected` | int | officials listed; 3 for basketball, 2 for NHL referees |
| `crew_source`, `crew_fetched_at`, `crew_known_pretip` | string, string, bool or null | null when the fetch time is unknown |
| `state_asof`, `state_age_days`, `shrink_k` | string, int, number | snapshot used and its age |
| `z_ref_src`, `z_ref_n`, `z_ref_mu_w`, `z_ref_sd_w` | string, number | centre and scale behind `cw_z` (`season` or `prior`) |
| `ref_n` | number[] | decayed game count per referee |
| `crew_n_min`, `crew_n_avg` | number | |
| `cw_idx`, `cf_idx`, `ct_idx` | number or null | crew index on whistles, free throws or penalty minutes, points or goals |
| `cw_z`, `cf_z`, `ct_z` | number or null | centred z |
| `status`, `rated`, `usable_prebet` | string, bool, bool | section 4 |
| `flags` | string[] | section 4 |
| `prod_whistle_z`, `prod_index` | number, object | the production numbers found in the context snapshot |
| `bp88_nhl_ref_veto`, `bp88_nba_fast_pace_veto` | bool or null | whether the deployed veto would fire |
| `promoted`, `weight`, `p_shift`, `stake_delta_usd`, `action` | false, 0, 0, 0, `NONE` | fixed until promotion |
| `audit_status` | `INFO` or `WARN` | `WARN` for a rated crew with a whistle flag or a disagreement with production |
| `whistle_actual`, `whistle_resid`, `graded_utc` | null | filled by the grader after the game |

### 6.2 Leg rows: `cla238.crew_whistle.leg.v1` (34 keys)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode`, `generated_at_utc` | string | |
| `leg_key`, `platform`, `sport`, `slate_date`, `event_id`, `market`, `side`, `player`, `rung`, `ticker` | | copied from the leg request; `platform` is `kalshi` or `dabble` |
| `prot_required` | bool | true for every Kalshi YES player prop. A reminder only; the builder's own *PROT rule stays in force |
| `crew_status`, `crew_usable_prebet` | string, bool | `NO_GAME_ROW` when the game has no crew row |
| `cw_z`, `cf_z`, `game_flags` | | from the game row |
| `whistle_sign`, `x_signed`, `advisory` | int, number or null, string | `NONE`, `NEUTRAL`, `WHISTLE_TAILWIND`, `WHISTLE_HEADWIND` |
| `coef`, `p_base`, `ask`, `bid`, `p_shadow` | number | `coef` is 0 and `p_shadow` equals `p_base` |
| `p_shift`, `stake_delta_usd`, `promoted`, `action` | 0, 0, false, `NONE` | |
| `audit_status` | `INFO` or `WARN` | `WARN` on a headwind leg |
| `outcome` | 0, 1 or null | filled by the grader |

### 6.3 Consumer contract

- **Parlay builder (Kalshi).** Join on `event_id` or `leg_key`. Read only rows with `crew_usable_prebet = true`. While `promoted = false`, do not change probability, ranking, eligibility or stake. Protected Picks stays enabled and *PROT stays mandatory on every YES player prop regardless of this file. The exposure rule is unchanged: when a safer ceiling rung is at its cap, switch player; a crew tag is never a reason to take a tighter rung.
- **Dabble 16-leg builder.** Same join; `more` maps to YES and `less` to NO. The file never removes a leg and never changes the slip size of 16.
- **Pre-bet audit.** Print one line per ticket: the number of legs with `advisory = WHISTLE_HEADWIND`, any `PROD_INDEX_DISAGREES` game, and any game where a `BP88_*` veto fired. Informational; it does not block.
- **Post-mortem.** After grading, fill `whistle_actual` and `whistle_resid` from stage B's game row. Tag a bust `WHISTLE_SHOCK` when the realised NBA whistle residual is +10 fouls or more (about 1.5 SD of the 6.6 residual SD) and the busted leg is a NO ceiling on points or a NO-over total.

A missing file, a missing game or any status other than `RATED` means "no information". Nothing fails closed on this feature.

## 7. Does the index work?

### 7.1 Parity with earlier work

| Check | Result |
|---|---|
| NBA index vs CLA-148, 2023-24 to 2025-26 | 3,660 games, identical |
| NBA index vs CLA-148, 2026-27 | 344 games, largest gap 0.019. Stage A reads team foul totals; CLA-148 summed player lines, which differ in 5 games by at most 2 fouls |
| NHL index vs CLA-148 | 4,354 games, identical |
| NCAAB index vs CLA-148 | 2,696 games, correlation 0.984. Stage A uses Pacific dates and overtime minutes from line scores |
| Pregame crew vs post-game crew (NBA) | 59 of 60 games |
| Stage C z vs stage B z on those games | largest gap 0.00005 |
| Stage C z vs production z in the context snapshot | correlation 0.73 (NBA, 85 games), 0.93 (NHL, 77 games) |

### 7.2 Persistence, strictly as-of

Correlation between the as-of crew index and the game's realised residual, rated crews only:

| Sport | Block | Games | Whistles | Free throws or penalty minutes | Points or goals |
|---|---|---:|---:|---:|---:|
| NBA | 2023-24 (burn-in) | 861 | 0.13 | 0.06 | 0.07 |
| NBA | 2024-25 | 1,178 | 0.17 | 0.13 | 0.00 |
| NBA | 2025-26 | 1,172 | 0.05 | 0.01 | 0.02 |
| NBA | 2026-27 to Dec 25 | 306 | 0.18 | 0.13 | 0.01 |
| NHL | 2023-24 (burn-in) | 1,092 | 0.09 | 0.00 | −0.08 |
| NHL | 2024-25 | 1,271 | 0.09 | 0.05 | −0.01 |
| NHL | 2025-26 | 1,290 | 0.10 | 0.03 | −0.06 |
| NHL | 2026-27 to Nov 28 | 409 | 0.19 | 0.00 | 0.03 |
| NCAAB | Nov 2026 | 484 | 0.25 | 0.18 | 0.03 |
| NCAAB | Dec 2026 | 748 | 0.18 | 0.11 | 0.02 |

A crew's own points or goals history carries nothing. Its whistle history does.

### 7.3 What one crew SD is worth

Slopes on the centred z, NBA and NHL from 2024-25 onward:

| Sport | Games | Whistles per z | Free throws or penalty minutes per z | Points or goals per whistle z |
|---|---:|---:|---:|---:|
| NBA | 2,656 | +0.90 fouls (SE 0.11) | +1.08 attempts (SE 0.19) | +0.95 points (SE 0.31) |
| NCAAB | 1,257 | +1.35 fouls (SE 0.17) | +1.64 attempts (SE 0.30) | +1.11 points (SE 0.42) |
| NHL | 2,970 | +0.25 chances (SE 0.04) | +0.40 minutes (SE 0.23) | +0.04 goals (SE 0.04) |

By flag (mean realised residual):

| Sport | Flag | Games | Whistles | Free throws or penalty minutes | Points or goals |
|---|---|---:|---:|---:|---:|
| NBA | HIGH | 480 | +1.43 | +1.75 | +2.25 |
| NBA | MID | 1,660 | −0.31 | −0.25 | −0.01 |
| NBA | LOW | 516 | −1.37 | −1.22 | −0.41 |
| NCAAB | HIGH | 148 | +1.84 | +2.28 | +0.46 |
| NCAAB | MID | 767 | −1.14 | −1.53 | −1.02 |
| NCAAB | LOW | 342 | −2.95 | −3.96 | −3.13 |
| NHL | HIGH | 454 | +0.58 | +1.08 | +0.10 |
| NHL | MID | 1,947 | −0.07 | +0.05 | +0.05 |
| NHL | LOW | 569 | −0.34 | −1.00 | −0.02 |

The spread between extreme NBA crews is about 2.8 fouls, 3.0 free-throw attempts and 2.7 points per game. The NBA points slope matches free-throw arithmetic: 1.08 extra attempts at about 78% is 0.84 points.

The NCAAB rows are all shifted negative, and the NCAAB flag shares are uneven (12% high, 27% low). The as-of centre lags a foul rate that is still falling. The NBA shares were 24% and 17% in 2024-25, 12% and 23% in 2025-26, 17% and 16% this season.

## 8. Walk-forward backtest on real legs

Leg universe: the 13,215 graded Kalshi NBA legs of `CLA-053_scripts/nba_panel_box.jsonl` (Dec 3 to Dec 25), restricted to quotes under 5c wide with ask at 90c or more, in games with a rated crew: **2,914 legs, 84 games, 15 dates**. Standard errors are clustered by game.

### 8.1 Hit rate and calibration by side and crew flag (as-of index, post-game crew)

| Side | Flag | Legs | Games | Hit rate | Mean ask | Hit − ask | Hit − mid | Brier (mid) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES floors | HIGH | 119 | 11 | 94.1% | 92.7% | +1.5 (SE 1.6) | +2.3 (SE 1.6) | 0.0554 |
| YES floors | MID | 498 | 54 | 91.8% | 92.4% | −0.6 (SE 1.3) | +0.2 (SE 1.3) | 0.0753 |
| YES floors | LOW | 170 | 19 | 89.4% | 92.5% | −3.1 (SE 2.2) | −2.3 (SE 2.2) | 0.0957 |
| NO ceilings | HIGH | 280 | 11 | 90.7% | 93.8% | −3.1 (SE 1.8) | −2.2 (SE 1.7) | 0.0843 |
| NO ceilings | MID | 1,402 | 54 | 93.2% | 93.7% | −0.5 (SE 0.7) | +0.4 (SE 0.7) | 0.0624 |
| NO ceilings | LOW | 445 | 19 | 94.2% | 93.7% | +0.5 (SE 1.0) | +1.3 (SE 1.0) | 0.0547 |

All four extreme cells lean the expected way: more whistles help floors and hurt ceilings. None is two standard errors from zero, and the extreme cells rest on 11 and 19 games.

### 8.2 Pregame replay through stages C and D

Same legs, but the crew comes from the pregame snapshot and the leg must be `crew_usable_prebet`: **2,690 legs, 77 games, 11 dates (Dec 8 to Dec 25); 736 are *PROT YES legs**. Another 956 legs had no pregame crew row and 136 had an unrated crew. `p_base` is min(model, mid).

| Side | Flag | Legs | Games | Hit rate | Mean `p_base` | Hit − `p_base` | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| YES floors | HIGH | 76 | 7 | 93.4% | 91.6% | +1.8 (SE 2.0) | 0.0615 |
| YES floors | MID | 502 | 53 | 91.4% | 91.5% | 0.0 (SE 1.6) | 0.0785 |
| YES floors | LOW | 158 | 17 | 90.5% | 91.7% | −1.2 (SE 2.2) | 0.0862 |
| NO ceilings | HIGH | 194 | 7 | 88.7% | 93.0% | −4.3 (SE 1.9) | 0.1019 |
| NO ceilings | MID | 1,360 | 53 | 93.3% | 92.7% | +0.6 (SE 0.7) | 0.0618 |
| NO ceilings | LOW | 400 | 17 | 93.3% | 92.8% | +0.5 (SE 1.3) | 0.0625 |

The NO-ceiling shortfall under high-whistle crews is 4.3 points, but it is seven games.

### 8.3 Walk-forward crew term

Four chronological folds. Each fold fits one coefficient on all earlier dates (ridge penalty 2) and scores the next block: `p1 = sigmoid(logit(p_base) + c × side_sign × cw_z)`. Test set: **1,832 legs, 53 games, Dec 12 to Dec 25**. Fitted coefficients were 0.15 to 0.20 logit per z.

| Probability | Brier |
|---|---:|
| Ask | 0.06535 |
| Mid | 0.06535 |
| Production model | 0.06530 |
| min(model, mid) | 0.06536 |
| min(model, mid) + crew whistle term | 0.06545 |
| mid + crew whistle term | 0.06544 |
| mid + crew free-throw term | 0.06552 |

The test legs hit 92.90%. The mean mid was 92.52% and the mean of mid plus the crew term 92.53%. Paired difference, mid plus crew whistle term minus mid: **+0.00009 (SE 0.00016)**. The term was better in one fold of four.

Calibration by probability band (base = min(model, mid)):

| Band | Legs | Hit rate | Mean base | Mean with crew term | Brier base | Brier with crew term |
|---|---:|---:|---:|---:|---:|---:|
| below 92% | 839 | 90.7% | 90.1% | 90.1% | 0.0843 | 0.0847 |
| 92% to 95% | 611 | 93.5% | 93.3% | 93.3% | 0.0613 | 0.0611 |
| 95% and up | 382 | 96.9% | 96.2% | 96.2% | 0.0303 | 0.0301 |

In the extreme-crew cells of the test set the term moved probabilities toward the outcome in three of four cells and overshot in the fourth:

| Side | Flag | Legs | Games | Hit rate | Base | With crew term |
|---|---|---:|---:|---:|---:|---:|
| NO | HIGH | 153 | 6 | 89.5% | 93.0% | 91.3% |
| NO | LOW | 280 | 12 | 93.9% | 92.9% | 94.6% |
| YES | HIGH | 73 | 6 | 93.2% | 91.6% | 93.3% |
| YES | LOW | 115 | 12 | 90.4% | 91.5% | 88.8% |

### 8.4 Slope, placebo and date blocks

Slope of (outcome − mid) on z, in points of hit rate per crew SD. The placebo reassigns each game another game's z (83 cyclic shifts, step 1).

| Leg set | Legs | Games | Slope | Placebo SD | Placebo shifts as extreme | Dec 3–13 | Dec 16–25 | Same slope, asks 75c+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All legs, signed by side | 2,914 | 84 | +0.84 | 0.42 | 3.6% | +1.10 | +0.54 | +0.84 (7,859 legs) |
| YES floors | 787 | 84 | +0.96 | 0.96 | 28.9% | +1.94 | +0.04 | +0.70 |
| NO ceilings | 2,127 | 84 | −0.80 | 0.49 | 10.8% | −0.85 | −0.73 | −1.00 |
| Points YES | 128 | 69 | +5.19 | 2.68 | 4.8% | +8.47 | +2.44 | +1.58 (710 legs) |
| Points NO | 530 | 84 | −0.86 | 0.93 | 37.3% | −1.14 | −0.54 | −0.46 |

My reading:

- The pooled signed slope is positive in both halves and on the wider set, at about two placebo SDs. It is a candidate, not a result: five sets were tested and 84 games is one month.
- The points-floor slope of +5.2 does not survive. It falls to +1.6 on the 75c+ set, and free-throw arithmetic allows about +0.3 (one crew SD adds roughly 0.1 points to a star's line; a 90% floor has a density of about 2.5 points of probability per point scored).
- A slope of 0.84 can explain at most `0.0084² ≈ 0.00007` of Brier score. That is below the 0.00016 standard error of the comparison in 8.3, so Brier alone cannot settle this feature on any sample we will have this season.

## 9. Unit-test examples

Fixtures and golden outputs are in `tests/`. These hand calculations equal the jq golden rows; `test_crew_whistle.py` asserts each of them.

**Stage A** (`fixture_a_summaries.jsonl`). An NBA final with five line scores, fouls 25 + 28, free throws "20-28" and "22-25", score 121–118, tip `2026-12-21T03:30Z`:

- `mins = 48 + 5 = 53`, `w = 53 × 48 / 53 = 48`, `f = 48`, `t = 239 × 48 / 53 = 216.4528`.
- `d = 2026-12-20` (03:30 UTC is the previous Pacific evening). `refs = ["zachzarba", "jtorr", "cheflores"]`.
- A scheduled game and a game with one team's box are dropped. The NCAAB game keeps 40 minutes and ESPN team ids.

**Stage B** (`fixture_b_games.jsonl`, NBA parameters):

| Game | Setup | Expected |
|---|---|---|
| g1, g2 (first date) | no history; whistles 40 and 44 | league base 42 (day mean); index 0; residuals −2 and +2 |
| g3 (next date) | crew r1 (one game at −2), r4 and r5 (one game at +2) | `cw = −2/101 + 2/101 + 2/101 = 0.019802`; residual +4 |
| g4 (new season) | histories decay by 0.6: r1 n 1.2, sum 1.2; r2 n 0.6, sum −1.2; r6 n 0.6, sum 1.2 | league base 130/3 = 43.3333; `cw = 1.2/101.2 − 1.2/100.6 + 1.2/100.6 = 0.011858`; `nmin = 0.6` |
| g5 (same date as g4) | crew r3, r4, r5 | `cw = −1.2/100.6 + 2 × 3.6/101.2 = 0.059218`; unchanged if g4 is deleted |
| g6 | given as 53 fouls in 53 minutes; crew r1, r4 and new r7 | `w = 48`; league base `(86 + 30 × 43.3333)/32 = 43.3125`; `cw = (−4.1333 + 8.2667)/102.2 = 0.040444`; residual `4.6875 − 0.5185 + 0.5926 = 4.7616`; `nmin = 0` |
| duplicate g6, one-official g7, null-whistle g8 | | dropped |

Property tests: input order does not matter; adding later games changes no earlier row; a game never sees a same-date result.

**Stage C** (`fixture_c_inputs.jsonl`). Snapshot of Dec 20: Ref A `{n 50, sum 60}`, Ref B `{20, −12}`, Ref C `{100, 40}`, centre −0.3, SD 0.6.

| Case | Expected |
|---|---|
| Crew A, B, C, fetched 8:30 AM for a 4:00 PM tip; production whistle z −0.5, pace z 1.2 | `cw_idx = 60/150 − 12/120 + 40/200 = 0.5`; `cw_z = 0.8/0.6 = 1.3333`; `RATED`; flags `HIGH_WHISTLE`, `PROD_INDEX_DISAGREES`, `BP88_NBA_FAST_PACE_VETO`; `usable_prebet` true |
| Crew with Ref D (5 games) | `CREW_UNRATED` |
| Same crew fetched 4:05 PM for a 4:00 PM tip | `CREW_POSTTIP`, not usable |
| One official listed | `CREW_MISSING` |
| Slate Dec 18 with snapshots of Dec 18 and Dec 20 | `STATE_MISSING` (no snapshot before the slate) |
| Slate Dec 19 | uses the Dec 18 snapshot: `cw_idx = 49/149 − 0.1 + 0.2 = 0.4289`, `cw_z = 1.2148` |
| NHL crew, snapshot Nov 28, slate Dec 21, production `pp_opp_z` 1.61 | `cw_idx = 36/180 + 22/220 = 0.3`; `cw_z = 1.35`; flags `HIGH_WHISTLE`, `STATE_STALE` (23 days), `BP88_NHL_REF_VETO` |
| Unknown referee | `CREW_UNRATED` with `UNKNOWN_REF` |
| No fetch time | `RATED` but `usable_prebet` false, flag `FETCH_TIME_UNKNOWN` |
| Snapshot with no scale | `STATE_UNSCALED` |
| MLB row | no output |

**Stage D** (`fixture_d_legs.jsonl`), on the 1.3333 game:

| Leg | Expected |
|---|---|
| Kalshi points YES | `x_signed = +1.3333`, `WHISTLE_TAILWIND`, `prot_required` true, `p_shadow = p_base = 0.93` |
| Kalshi points NO | `x_signed = −1.3333`, `WHISTLE_HEADWIND`, audit `WARN`, `p_shadow = 0.95` |
| Kalshi rebounds YES | `whistle_sign = 0`, `x_signed = 0`, `NEUTRAL` |
| Dabble points more | `+1.3333`, `prot_required` false |
| Legs on the post-tip crew, the unknown game and the unknown-fetch-time crew | `crew_usable_prebet` false, `x_signed` null, advisory `NONE` |
| With `coef = 0.2` (test only) | the YES leg rises above 0.93, the NO leg falls below 0.95, unusable legs do not move |

## 10. Reading by priority area

**Protected star floors (*PROT YES).** No action. YES floors under low-whistle crews ran 1.2 to 3.1 points under their price on 158 to 170 legs, within noise. The points-floor cell that looked like a 15-point shortfall is 20 legs and does not hold on the wider sample.

**Right-tail breakouts (NO ceilings).** The most consistent lean in the data: NO ceilings in high-whistle games hit 88.7% to 90.7% against prices near 93%, the slope is negative in both halves and on the wider set. It is still 7 to 11 games and a placebo matches it about one time in nine. Log it; do not veto on it.

**Tail-total boosters.**

- NBA: one crew SD moves the total by about 0.95 points against a residual SD near 18. At a 93% tail rung that is about 0.7 points of probability per z, so about 1 point at a typical flagged crew (|z| near 1.6). On the CLA-085 walk-forward tail legs (2,208 legs, 138 games, baseline = training-sample rate, not a market price) the direction agrees: NO-over hit 90.8% under HIGH crews (76 legs, 19 games), 94.0% under MID, 98.4% under LOW (128 legs, 32 games); YES-over hit 98.7%, 97.7% and 88.3%. Those gaps are larger than arithmetic allows and each rests on 19 to 32 games.
- NHL: nothing. Total goals move +0.04 per z (SE 0.04). NO Over 9.5 hit 92.7% under HIGH crews, 92.6% under MID, 93.7% under LOW.
- NCAAB: same direction and same size as the NBA (NO-over 92.8% HIGH, 94.0% MID, 93.5% LOW on 4,664 NO-over legs and 1,166 games), but no pregame assignment source exists, so it cannot be used before tip.

**Dabble 16-leg accuracy.** Nothing usable. On 326 graded NBA Dabble legs (97 games, Oct 21 to Dec 25) both sides did worse under high-whistle crews: "less" 50.0% (48 legs) against 59.4% neutral (175 legs); "more" 45.5% (11 legs) against 64.3% (42 legs). An effect that hurts both sides is not a whistle effect.

**Combo multiplier efficiency.** The crew is one shared factor for every leg in a game. If the NO-ceiling lean is real, stacking several NO ceilings from one high-whistle game adds correlated risk that the product of asks does not show. The audit line in 6.3 counts headwind legs per ticket so this can be measured. No sizing change is proposed.

**Size of the stake at issue.** A one-point change on one leg of a five-leg ticket of 93% legs moves the ticket's win probability from 69.6% to 68.8%. On a $50 stake at a fair payout of $71.87, that is $0.54 of expected return.

## 11. Audit of the crew vetoes already deployed

BP-88 (`research/live_snipe/tail_total_boosters.py`) vetoes NHL tail totals under high-penalty crews, failing closed when the crew is missing, and vetoes NBA tails when crew pace z is 1 or more. The shadow file logs both decisions.

| Check | Vetoed | Kept |
|---|---|---|
| NHL December pregame games | 13 of 87 (15%) | |
| ... with outcomes on disk (76 games): NO Over 9.5 lost | 1 of 11 | 4 of 57 (8 more had no production index) |
| ... mean goals | 7.09 | 6.14 |
| ... penalties per game | 9.9 | 7.1 |
| NHL three seasons, HIGH flag vs MID: NO Over 9.5 hit rate | 92.7% (454 games) | 92.6% (1,947 games) |
| NBA December pregame games, fast-pace veto | 7 of 89 | |
| ... with a box on disk: mean points | 231.8 (5 games) | 223.6 (55 games) |

The NHL veto does identify games with more penalties. It does not identify games where NO Over 9.5 loses more often, on three seasons or in December. It costs about 15% of NHL candidates. This agrees with CLA-148 (93.3% vetoed against 92.7% kept on 3,042 games).

**Decision for the owner of BP-88:** keep the NHL referee veto as a hard, fail-closed gate, or demote it to a logged tag. The evidence here supports demoting it. I have not changed it. The NBA fast-pace veto concerns pace, not whistles, and five games cannot judge it.

## 12. Promotion criteria and kill rule

The feature stays at `weight = 0`, `coef = 0` until every item below holds on data after December 27, 2026.

| # | Criterion | Threshold |
|---|---|---|
| P1 | Forward sample | at least 200 NBA games with `usable_prebet` and 4,000 legs at 90c+ with quotes under 5c wide (about four weeks of slates if a snapshot is written every day) |
| P2 | Pooled signed slope on the forward sample alone | at least +0.5 points per z, and no more than 5% of step-1 placebo shifts as extreme |
| P3 | Stability | same sign in both halves of the forward window and on the 75c+ set |
| P4 | Calibration | with the coefficient fitted before the window, Brier no worse than min(model, mid), and the shadow probability closer to the hit rate than the base in at least three of the four extreme side-by-flag cells |
| P5 | Coverage | a pregame snapshot on at least 90% of slates; NHL referee history refreshed to within 14 days before any NHL use |

Why 200 games: the placebo SD of the slope is 0.42 on 84 games, so about 0.27 on 200. A true slope of 0.84 would then stand three standard errors clear. A true slope at the arithmetic size (about 0.3) would need roughly 1,500 games, and an effect that small is not worth pricing.

If promoted, the use is bounded:

- Coefficient capped at 0.10 logit per z (about 0.7 points at 93c).
- Downside only: `p_use = min(p_base, p_shadow)`. A tailwind never raises a probability and never unlocks a leg the price anchor rejects.
- Never a veto, never a stake increase, no change to Protected Picks, *PROT or the exposure-cap rule.

**Kill rule:** if the forward slope is zero or negative at 200 games, retire the leg-level term and keep only the game tags for post-mortems.

## 13. Limits

- **Python is unverified.** The port has never run. Its parity tests against the real December outputs exist but are untested themselves.
- **One month of legs.** Every leg-level number rests on 53 to 84 NBA games in December 2026.
- **No market tail-total quotes by crew.** The tail-total evidence is against a training-rate baseline, not against Kalshi asks.
- **Thin referee histories this season.** About a quarter of this season's NBA box scores are missing, and NHL history ends Nov 28.
- **Fixed UTC−8 slate date.** Correct for the current schedule; a tip between midnight and 1:00 AM Pacific during daylight time would be labelled a day early.
- **Name matching is letters-only.** Two officials with the same letters-only name would merge. None was seen among 94 NBA referees.
- **Not done:** NHL history refresh, NBA box backfill, a pregame NCAAB assignment source, grader fill-in of `whistle_actual`. Each is a prerequisite for P5 or for the post-mortem tag.

## 14. Files

All under `research/claude_architect/reports/CLA-238_scripts/`:

| File | Purpose |
|---|---|
| `README.md` | commands, golden values, traps |
| `stage_a_games.jq`, `stage_b_rater.jq`, `stage_c0_context.jq`, `stage_c_shadow_games.jq`, `stage_d_shadow_legs.jq` | the programs that ran |
| `crew_whistle.py`, `test_crew_whistle.py` | Python port and unit tests (never executed) |
| `tests/` | fixtures and jq golden outputs for all four stages |
| `ga_nba_2026.jsonl`, `ga_ncaab_2026.jsonl` | stage A outputs |
| `crew_nba.jsonl`, `crew_nhl.jsonl`, `crew_ncaab.jsonl` | stage B outputs (game rows, snapshots, state) |
| `pregame_crews.jsonl`, `clock_run.json` | stage C inputs |
| `shadow_crew_games_dec2026.jsonl` (613 rows), `shadow_crew_games_2026-12-26.jsonl` (19 rows) | shadow game rows |
| `leg_requests_dec2026.jsonl`, `shadow_crew_legs_dec2026.jsonl` (3,782 rows) | leg requests and shadow leg rows for the replay |
