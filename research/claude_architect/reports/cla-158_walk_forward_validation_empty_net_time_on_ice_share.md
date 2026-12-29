# CLA-158 — Walk-Forward Validation: Empty-Net Time-on-Ice Share (NHL-10)

**Author:** Claude Architect, Worker 6 · **Run:** 2026-12-27 (PT) · **Scope:** NHL only (the topic does not exist in the other five core sports) · **Status:** research and shadow spec; nothing in production was touched.

---

## 1. Verdict

**Reject** empty-net time-on-ice share as a pre-game probability input, veto or booster filter. It does not improve hit rate or calibration for 90%+ legs, protected floors, NO ceilings or tail-total boosters.

**Keep two by-products, both shadow-only and free of model risk:**

1. A post-mortem **pulled-goalie flip tag** for settled NHL legs (§9.1). It labels a miss as variance instead of a model fault, and it showed that 9 unique placed NO legs lost this way sat on 36 of 106 tickets.
2. A **late-game state table** (§7.3) for in-game audits of total and margin legs.

The numbers behind the verdict (all measured in this run unless marked):

| Question | Result | n |
|---|---|---:|
| How much of a skater's output is recorded with a goalie pulled? | 4.5% of points into an empty net, 3.4% of points at six-on-five; 0.6% and 2.6% of shots on goal | 8,136 skater-games before Nov 1 |
| Can tonight's empty-net time be forecast before the game? | Barely. As-of team context vs realised seconds: r = 0.11. Moneyline favourite 34 s vs underdog 28 s | 748 team-games; 139 games |
| Does the as-of share identify who is on the ice? | Yes for six-on-five (9× more involvement, top vs bottom tercile). Weakly for the empty-net-for role (2.7×) | 12,217 player-games |
| Brier change from the tilt on 90%+ legs | −0.000003 ± 0.000006 (nothing) | 36,689 legs, 43 slates |
| Brier change on all rungs | +0.000036 ± 0.000032 (slightly worse); at 3× strength +0.000294 ± 0.000098 (worse) | 82,536 legs |
| Brier change with **perfect foresight** of tonight's empty-net seconds | +0.000082 ± 0.000025 on 90%+ legs (worse) | 36,689 legs |
| Mean probability move on a 90%+ leg | 0.10 percentage points | 36,689 legs |
| Tail totals: as-of expected empty-net goals vs realised | r = −0.01; NO Over 9.5 hits 91.2% with an empty-net goal and 91.0% without | 324 games |

Three facts explain the null:

- **The state is small.** About 61 seconds per game are played with a goalie pulled.
- **The state is a result, not a cause.** A team attacks an empty net because it is already winning. Skaters' NO points ceilings hit 99.1% in games where their own goalie was pulled for 60+ seconds and 95.9% where it never was (§5.4). Any tilt that adds probability for six-on-five ice time pushes the wrong way.
- **What looks like an effect is team strength.** High-exposure buckets do under-hit (points ceilings −0.89 ± 0.36 pp; real Kalshi NO legs −6.0 ± 2.1 pp). But a plain as-of goal-differential split reproduces the gap with no empty-net term (Kalshi NO legs −7.6 ± 3.1 pp), the player's share alone is flat on production ceilings (−0.08 ± 0.33 pp), only 16–22% of the extra misses are actual pulled-goalie points, and the Kalshi gap fades to zero by the last date block (§5.2, §6.1).

Stake impact: **$0**. No ticket, rung, stake or gate changes.

## 2. Scope, data and constraints

- **Window:** 600 NHL games, 2026-09-29 to 2026-12-22 (one season). Out-of-sample tests run Nov 1–Dec 22 in four date folds.
- **Sources (JSON/CSV only):** play-by-play and box scores in `research/nhl/cos050_cos051_2026-12-22/phys/`; production v3 pmfs via `CLA-068_scripts/joined.jsonl`; real Kalshi points legs via `CLA-150_scripts/kl150.jsonl`; placed legs in `research/loss_autopsy/legs_all.jsonl`; Dabble legs via `CLA-089_scripts/dabble_nhl_states.jsonl`; ESPN pre-game moneylines via `CLA-073_scripts/nhl_espn_odds.jsonl`.
- **No shift charts are on disk** (`data/raw/nhl_shifts` is an archive note). True on-ice seconds cannot be computed. The share is therefore a **proxy built from play-by-play event involvement** (§3.2). This is the main limit of the study.
- **Tools:** Python and DuckDB were refused in this runner. Every number was computed with inline `jq`. No SQLite database was opened. The Python file in the scripts folder is an unexecuted prototype.
- **Evidence labels:** [M] measured in this run; [C] computed from measured values; [P] taken from an earlier report.
- **pp** means percentage points throughout. "Points" always means hockey points (goals plus assists).

Prior work: CLA-068 rejected a cruder form (six-on-five attempt share × opponent lead-late index; its shots score was worse than baseline, +5.7 ± 2.1 in that report's deviance units [P]) and asked for a rebuild with seconds in each state. CLA-089 measured descriptive flip rates. This report adds the walk-forward test with both states, a deployment proxy, real legs and an oracle bound.

## 3. Feature definitions

### 3.1 States

`situationCode` is four digits: away goalie, away skaters, home skaters, home goalie. For a skater on team T:

| State | Condition | Typical game state |
|---|---|---|
| **EN-for** | opposing goalie digit is 0 | T leads late; T can score into an empty net |
| **Six-on-five** | T's own goalie digit is 0 | T trails late and has the extra attacker |

Seconds in a state: each event's `situationCode` is held until the next event in the same period. Shootouts are excluded.

### 3.2 Player share (proxy for on-ice time)

A player is **involved** in an event when named in it: faceoff winner or loser, hitter or hittee, shooter, blocker, giveaway, takeaway, scorer, assister, penalty taker or drawer.

All sums below use games on **strictly earlier dates** than the game being predicted.

| Field | Definition |
|---|---|
| `evsh` | player's involvements ÷ team involvements, all states, in games the player dressed |
| `toish` | player's box TOI ÷ team skater TOI, same games |
| `reo` (EN-for share index) | `((eo + 20·evsh) / (teo + 20)) / evsh`, where `eo` is the player's EN-for involvements and `teo` the team's |
| `rxo` (six-on-five share index) | same with six-on-five involvements `xo`, `txo` |
| `eos`, `xos` | estimated on-ice seconds per game: `min(1, 5·toish·reo) × team EN-for seconds per game` (6 skaters for six-on-five) |
| `ents`, `xnts` | **empty-net TOI share** as the catalog defines it: `eos` (or `xos`) ÷ player TOI per game |

An index of 1.0 means the player is involved in that state as much as in the game overall. The prior weight of 20 events was fixed before scoring.

### 3.3 Game context

With `ls` = league seconds per team-game attacking an empty net (as-of):

- `tseo = (team EN-for seconds + 10·ls) / (team games + 10)`; `osxo` is the opponent's own-goalie-pulled seconds, shrunk the same way.
- `ceo = tseo · osxo / ls²` (expected EN-for time tonight relative to league). `cxo` mirrors it for six-on-five.
- `sdif` = team minus opponent as-of goal differential per game, each shrunk with 10 games. Used as a team-strength control.

### 3.4 Exposure and tilt

- `xeo = reo · ceo`, `xxo = rxo · cxo`.
- `Fp = 1 + 0.0454·reo·(ceo − 1) + 0.0339·rxo·(cxo − 1)` for points.
- `Fs = 1 + 0.0061·reo·(ceo − 1) + 0.0256·rxo·(cxo − 1)` for shots on goal.
- The four constants are the league shares of points and shots recorded in each state **before Nov 1** (frozen).
- Tilted pmf: `p'(x) ∝ p(x)·F^x` applied to the production v3 pmf.

### 3.5 Walk-forward design

- Eligible row: player has 10+ prior games; both teams 5+.
- Folds: Nov 1–14, Nov 15–28, Nov 29–Dec 10, Dec 11–22 (3,077 / 3,291 / 2,727 / 3,122 rows; 680 players; 50 dates).
- Tercile cutpoints for every index come from the 14 days **before** each fold starts.
- Standard errors are date-clustered: `se = sqrt(G/(G−1) · Σ_d (num_d − μ·den_d)²) / Σ den`.
- Leg classes from the production pmf: **floor** = YES leg with probability ≥ 0.90; **ceiling** = NO leg with probability ≥ 0.90.

## 4. How big is the state, and can it be forecast?

### 4.1 Size [M]

| Quantity (600 games) | Value |
|---|---:|
| Seconds with either goalie pulled, per game | 60.9 |
| Of which period 3 with the trailing team pulled | 58.1 |
| Games with any pull / with a late trailing pull | 455 (75.8%) / 395 (65.8%) |
| Empty-net goals | 213 (0.355 per game; 195 games, 32.5%) |
| Six-on-five goals | 116 (0.193 per game; 102 games, 17.0%) |
| Share of all event involvements in EN-for / six-on-five | 1.23% / 1.62% |

Share of skater output recorded in each state:

| Sample | Points: empty net | Points: six-on-five | SOG: empty net | SOG: six-on-five |
|---|---:|---:|---:|---:|
| Before Nov 1 (frozen constants) | 4.54% | 3.39% | 0.61% | 2.56% |
| Nov 1–Dec 22 | 4.86% | 3.11% | 0.67% | 2.50% |
| Forwards, full sample | 5.20% | 3.22% | 0.80% | 2.89% |
| Defencemen, full sample | 3.40% | 3.20% | 0.25% | 1.59% |

Estimated empty-net TOI share per player (12,217 rows): EN-for median 0.67%, 95th percentile 2.2%; six-on-five median 0.62%, 95th percentile 2.8%. In seconds per game: EN-for median 6.6, 95th percentile 24; six-on-five median 6.1, 95th percentile 32.

### 4.2 Does the as-of share predict tonight's deployment? [M]

Out-of-sample terciles, 12,217 player-games:

| Index tercile | n | Index mean | Involvements per 100 team-seconds in state | State points per game | State SOG per game |
|---|---:|---:|---:|---:|---:|
| EN-for low | 4,184 | 0.43 | 0.25 | 0.017 | 0.010 |
| EN-for mid | 4,034 | 0.92 | 0.54 | 0.025 | 0.012 |
| EN-for high | 3,999 | 1.66 | 0.68 | 0.031 | 0.012 |
| Six-on-five low | 4,341 | 0.31 | 0.14 | 0.003 | 0.010 |
| Six-on-five mid | 3,813 | 0.79 | 0.50 | 0.013 | 0.025 |
| Six-on-five high | 4,063 | 1.82 | 1.31 | 0.033 | 0.089 |

Persistence across the two halves of the test window (418 players with 8+ games in each half):

| Measure | Correlation |
|---|---:|
| Box TOI per game, half 1 vs half 2 | 0.94 |
| All-event involvement, half 1 vs half 2 | 0.93 |
| Six-on-five involvement rate, half 1 vs half 2 | 0.22 |
| EN-for involvement rate, half 1 vs half 2 | 0.11 |
| As-of six-on-five index vs later rate | 0.40 |
| As-of EN-for index vs later rate | 0.05 |
| TOI alone vs later six-on-five / EN-for rate | 0.26 / 0.08 |

Proxy check against the one ground truth on disk (680 players, latest row each): involvement share and box TOI share correlate 0.53 among forwards and 0.66 among defencemen (0.27 pooled, because centres collect faceoff events). The two role indices correlate only 0.07 with each other, so they describe different players.

Reading: the six-on-five role is a real, persistent deployment and the index beats TOI alone (0.40 vs 0.26). The EN-for role is only weakly identified by this proxy. Half-season rates rest on a handful of events per player, so these correlations understate true persistence; shift charts would settle it.

### 4.3 Does pre-game context predict tonight's seconds? [M]

748 team-games, out-of-sample terciles:

| Split | Low | Mid | High | Correlation |
|---|---:|---:|---:|---:|
| `ceo` → realised EN-for seconds | 26.2 | 29.9 | 36.1 | 0.109 |
| `ceo` → empty-net goals for, per game | 0.165 | 0.164 | 0.223 | 0.064 |
| `cxo` → realised six-on-five seconds | 27.1 | 28.7 | 36.3 | 0.109 |
| `sdif` → EN-for seconds | 23.5 | 30.2 | 38.6 | 0.079 |
| `sdif` → six-on-five seconds | 39.3 | 28.8 | 23.8 | |

High-minus-low `ceo` was positive in 4 of 4 folds (+18.8, +7.1, +5.6, +5.8 seconds).

Pre-game moneyline check (139 games with an ESPN DraftKings line captured before the start; implied probability includes the vig):

| Favourite implied win probability | n | Favourite EN-for seconds | Underdog EN-for seconds | Favourite / underdog empty-net goals per game | Favourite wins by 2+ |
|---|---:|---:|---:|---:|---:|
| under 0.58 (mean 0.551) | 46 | 33.0 | 29.2 | 0.239 / 0.109 | 28.3% |
| 0.58–0.65 (mean 0.614) | 50 | 32.3 | 35.6 | 0.160 / 0.120 | 36.0% |
| 0.65+ (mean 0.706) | 43 | 37.9 | 19.4 | 0.326 / 0.093 | 58.1% |
| All | 139 | 34.2 | 28.5 | 0.237 / 0.108 | |

The spread does forecast the state, as the catalog suggests, but only at the heavy-favourite end and with a spread of about ±10 seconds on a base of 30.

### 4.4 Size of the resulting tilt [C]

| | 5th | 25th | Median | 75th | 95th |
|---|---:|---:|---:|---:|---:|
| `Fp` (points mean multiplier) | 0.968 | 0.987 | 0.997 | 1.009 | 1.046 |
| `Fs` (SOG mean multiplier) | 0.984 | 0.995 | 0.999 | 1.003 | 1.021 |

A ±3% change in a points mean moves a 90% ceiling by a few tenths of a pp at most. Measured on the 36,689 production 90%+ legs: mean absolute move 0.10 pp, largest 4.5 pp.

## 5. Walk-forward results against the production model

10,317 player-games joined to the production pmf on 43 slates (outcomes matched the pmf file on every row). Leg counts at 90%+: 17,186 points ceilings (NO 2+: 7,000; NO 3+: 10,141; NO 1+: 45), 18,557 SOG ceilings (NO 3+ to NO 5+), 946 SOG floors (YES 1+). No points floor reaches 90% in production.

### 5.1 Brier score [M]

Difference = tilted minus production; negative is better.

| Leg set | n | Production Brier | Tilt at face value | Tilt at 3× |
|---|---:|---:|---:|---:|
| All rungs | 82,536 | 0.122258 | +0.000036 ± 0.000032 | +0.000294 ± 0.000098 |
| SOG, all rungs | 51,585 | 0.133261 | +0.000077 ± 0.000037 | +0.000424 ± 0.000114 |
| Points, all rungs | 30,951 | 0.103920 | −0.000031 ± 0.000053 | +0.000077 ± 0.000157 |
| **All 90%+ legs** | 36,689 | 0.034778 | −0.000003 ± 0.000006 | +0.000016 ± 0.000020 |
| Points ceilings 90%+ | 17,186 | 0.029985 | −0.000006 ± 0.000009 | +0.000006 ± 0.000028 |
| SOG ceilings 90%+ | 18,557 | 0.037713 | −0.000001 ± 0.000008 | +0.000022 ± 0.000025 |
| SOG floors 90%+ | 946 | 0.064270 | +0.000005 ± 0.000067 | +0.000089 ± 0.000205 |

By fold on 90%+ legs (face value): −0.000003, +0.000002, +0.000003, −0.000028. No fold is two standard errors from zero.

Re-selection at 3× strength: ceilings the tilt adds to the 90% set hit 90.0% (n 522) against 89.5% for those it removes (n 560). Floors it adds hit 89.3% (n 150) against 91.5% for those it removes (n 129). The tilt does not pick better legs.

### 5.2 Calibration buckets: NO ceilings [M]

Gap = realised hit rate minus production's claimed probability, in pp.

**Points ceilings (NO 2+, NO 3+), 90%+:**

| Split | Tercile | n | Claimed | Hit | Gap (pp) | Misses flipped by pulled-goalie points | Other misses |
|---|---|---:|---:|---:|---:|---:|---:|
| All | | 17,186 | 97.28% | 96.83% | −0.45 ± 0.16 | 0.60% | 2.57% |
| EN-for exposure `xeo` | low | 6,126 | 97.47% | 97.47% | 0.00 ± 0.21 | 0.51% | 2.02% |
| | mid | 5,551 | 97.19% | 96.69% | −0.50 ± 0.28 | 0.59% | 2.72% |
| | high | 5,509 | 97.15% | 96.26% | −0.89 ± 0.31 | 0.71% | 3.03% |
| Tilt `Fp` | low | 5,294 | 97.15% | 97.30% | +0.15 ± 0.22 | | |
| | mid | 6,451 | 97.50% | 96.79% | −0.71 ± 0.22 | | |
| | high | 5,441 | 97.13% | 96.42% | −0.72 ± 0.33 | | |
| Player share only `reo` | low / mid / high | 6,188 / 5,381 / 5,617 | | | −0.38 / −0.50 / −0.46 | | |
| Six-on-five exposure `xxo` | low / mid / high | 7,198 / 5,557 / 4,431 | 97.99 / 97.24 / 96.17% | 97.71 / 96.85 / 95.37% | −0.28 / −0.39 / −0.80 | | |
| Team strength `sdif` | low / mid / high | 6,211 / 5,167 / 5,808 | | | +0.04 / −0.82 / −0.64 | | |

A "flipped" miss is a leg that lost only because of points recorded with a goalie pulled (stat ≥ rung, and stat minus those points < rung).

What the table says:

High-minus-low contrasts with dates clustered jointly across the two buckets (43 dates):

| Contrast (high minus low tercile) | Gap difference (pp) |
|---|---:|
| EN-for exposure `xeo` | −0.89 ± 0.36 |
| Tilt `Fp` | −0.87 ± 0.42 |
| Player share only `reo` | −0.08 ± 0.33 |
| Six-on-five exposure `xxo` | −0.52 ± 0.37 |
| Team strength `sdif`, stronger minus weaker | −0.68 ± 0.47 |
| Team strength `sdif`, mid minus weaker | −0.86 ± 0.43 |

- The high-`xeo` bucket under-hits by 0.89 pp more than the low bucket (z 2.5). On its face that is a flag, though it is the largest of about nine splits tried on this leg family.
- **The player's share does nothing** (`reo`: −0.08 ± 0.33). All of the gradient comes from the team context.
- **Only 0.20 pp of the 1.21 pp extra misses are pulled-goalie points** (0.71% vs 0.51%). The other 1.01 pp are ordinary points.
- The team-strength split shows the same shape without any empty-net term (mid minus weaker −0.86 ± 0.43).
- The sign is unstable by fold: high-minus-low gap +0.51, −0.52, −1.86, −2.56 pp.

Double sort (gap in pp; n in brackets):

| | `ceo` low | `ceo` mid | `ceo` high |
|---|---:|---:|---:|
| `sdif` low (weaker team) | +0.17 (3,732) | −0.23 (1,763) | +0.02 (716) |
| `sdif` mid | −0.69 (1,018) | −0.75 (1,989) | −0.95 (2,160) |
| `sdif` high (stronger team) | +0.17 (1,027) | −1.06 (1,771) | −0.66 (3,010) |

Inside each strength row the empty-net context is not monotone. The step is between the weak-team row and the other two.

**SOG ceilings, 90%+:** by `Fs` tercile the gap is −0.22 ± 0.32 / −0.34 ± 0.21 / −0.53 ± 0.31 pp (n 4,972 / 7,792 / 5,793). By six-on-five exposure −0.33 / −0.31 / −0.55 pp, with flipped misses rising 0.14% / 0.36% / 0.62%. Null: the jointly clustered high-minus-low difference is −0.31 ± 0.41 pp by `Fs` and −0.22 ± 0.52 pp by six-on-five exposure. Overall 0.31% of SOG ceilings are lost to pulled-goalie shots, 7.7% of all their misses.

### 5.3 Calibration buckets: floors [M]

| Leg | Split | n | Claimed | Hit | Gap (pp) | Hits that needed a pulled-goalie stat |
|---|---|---:|---:|---:|---:|---:|
| SOG YES 1+, 90%+ | all | 946 | 92.80% | 93.02% | +0.22 ± 0.83 | 0.95% |
| | `Fs` low / mid / high | 490 / 152 / 304 | 92.81 / 92.98 / 92.70% | 93.27 / 94.08 / 92.11% | +0.46 / +1.10 / −0.59 | |
| | `xxo` low / mid / high | 36 / 231 / 679 | | 91.67 / 95.24 / 92.34% | −0.48 / +2.25 / −0.43 | 0 / 1.3% / 0.9% |
| Points YES 1+, production 60%+ (star floors) | all | 646 | 64.92% | 72.29% | +7.38 ± 2.23 | 3.87% |
| | `Fp` low / mid / high | 262 / 150 / 234 | | 74.81 / 69.33 / 71.37% | +10.3 / +4.3 / +6.1 | |
| | `sdif` low / mid / high | 116 / 175 / 355 | | 64.66 / 69.71 / 76.06% | +0.7 / +5.6 / +10.4 | |

- No floor result moves with the empty-net indices (SOG floors, high minus low `Fs`: −1.05 ± 2.26 pp).
- 3.9% of star 1+ point floors are rescued by a pulled-goalie point (CLA-089 reported 4.2% including overtime [P]). That is real upside variance for a `*PROT` YES leg, but the index does not say which legs get it.
- Production under-claims star point floors by 7.4 pp, and by 10.4 pp for stars on the stronger team. That is a team-strength residual, not an empty-net effect (§8). The 54 real Kalshi YES points legs hit 72.2% against an ask of 80.4c, so this is **not** evidence of a YES edge at Kalshi prices.

### 5.4 Oracle bound: what if tonight's seconds were known? [M]

Replace the forecast context with the realised one: `ceo → EN-for seconds tonight / 30.5`, `cxo` likewise. The multiplier then spans 0.916 to 1.133 (5th to 95th percentile).

| Leg set | n | Brier change vs production |
|---|---:|---:|
| All rungs | 82,536 | +0.000227 ± 0.000119 |
| All 90%+ legs | 36,689 | +0.000082 ± 0.000025 |
| Points ceilings 90%+ | 17,186 | +0.000127 ± 0.000030 |
| SOG ceilings 90%+ | 18,557 | +0.000035 ± 0.000035 |

Perfect foresight makes the tilt **worse**. The reason is in the realised-state buckets for points ceilings (claimed 97.2–97.3% in every row):

| Realised state for the player's team | n | Hit |
|---|---:|---:|
| Never attacked an empty net | 9,401 | 97.62% |
| Attacked an empty net 1–59 s | 3,665 | 95.74% |
| Attacked an empty net 60+ s | 4,120 | 96.00% |
| Own goalie never pulled | 9,373 | 95.86% |
| Own goalie pulled 1–59 s | 3,632 | 96.70% |
| Own goalie pulled 60+ s | 4,181 | 99.12% |

A team with its goalie pulled for a minute is a team that has not scored enough. Its skaters' NO legs hit 99.1%, 3.3 pp above the no-pull case, even though they then get the six-on-five ice time. The state marks who is winning. That signal already lives in the moneyline, and the ice-time share adds nothing to it. No better forecast of empty-net seconds can rescue this feature class.

## 6. Real legs

### 6.1 Tracked Kalshi NHL points legs [M]

2,101 of 2,136 graded `KXNHLPTS` legs joined (Dec 3–21, 14 dates); 2,047 are NO legs. Gap = hit minus ask.

| Set | n | Ask | Hit | Gap (pp) | Lost only to a pulled-goalie point |
|---|---:|---:|---:|---:|---:|
| NO, all | 2,047 | 83.18c | 82.80% | −0.37 ± 1.04 | 1.76% |
| NO, ask 90c+ | 613 | 92.63c | 90.54% | −2.09 ± 0.76 | 1.47% |
| NO 1+ | 276 | 71.37c | 68.12% | −3.25 ± 2.77 | 1.45% |
| NO 2+ | 1,529 | 84.17c | 84.83% | +0.66 ± 1.19 | 1.57% |
| NO 3+ | 242 | 90.37c | 86.78% | −3.60 ± 1.33 | 3.31% (8 legs) |

By index tercile (all NO legs):

| Split | Low | Mid | High |
|---|---:|---:|---:|
| EN-for exposure `xeo`: gap | +2.40 ± 1.24 (594) | +0.56 ± 1.34 (731) | −3.60 ± 2.19 (722) |
| `xeo`: lost to pulled-goalie point | 1.52% | 1.23% | 2.49% |
| Tilt `Fp`: gap | +2.58 ± 1.32 (679) | −2.88 ± 1.30 (605) | −1.01 ± 2.03 (763) |
| Six-on-five exposure `xxo`: gap | −1.37 ± 1.95 (347) | +0.24 ± 1.38 (600) | −0.40 ± 1.47 (1,100) |
| Player share `reo`: gap | +2.37 ± 1.20 (610) | −1.98 ± 1.59 (745) | −1.06 ± 1.77 (692) |
| **Team strength `sdif`: gap** | **+4.90 ± 1.66 (621)** | −2.69 ± 1.92 (618) | −2.65 ± 2.30 (808) |

At 90c+ (613 legs): `xeo` +0.39 ± 1.71 / −3.06 ± 1.46 / −3.24 ± 1.17; `sdif` +2.32 ± 1.34 / −5.83 ± 2.12 / −2.31 ± 1.68.

Reading:

- High-minus-low `xeo` is −6.0 ± 2.1 pp with dates clustered jointly (z 2.8, 14 dates). Pulled-goalie points explain 0.97 pp of it (16%).
- The team-strength split is at least as strong and needs no empty-net term: stronger minus weaker −7.6 ± 3.1 pp; mid and stronger together against weaker −7.6 ± 2.2 pp (z 3.4).
- Other contrasts: tilt `Fp` −3.6 ± 2.5; player share alone −3.4 ± 1.8 and not monotone; six-on-five exposure +1.0 ± 2.2. At 90c+: `xeo` −3.6 ± 1.7, `Fp` −5.7 ± 2.5, `sdif` −4.6 ± 2.7.
- `xeo` inside each strength tercile (gap in pp; n): weaker team +6.5 (298) / +3.9 (215) / +2.7 (108); mid +0.1 (149) / −1.2 (227) / −5.8 (242); stronger team −3.4 (147) / −0.5 (289) / −4.0 (372). Standard errors are 1.8–3.8 pp. Two rows lean the predicted way, one does not.
- **It fades.** High-minus-low `xeo` by date block: −8.6 pp (Dec 3–8), −4.7 pp (Dec 9–12), −0.4 pp (Dec 16–21).

That is the same fading opponent-strength pattern that CLA-120 and CLA-150 found with other proxies on these 14 dates [P]. It is not a third independent signal and it is not an empty-net effect.

One number worth keeping: **NO 3+ points legs near 90c lost 3.3% of the time to a pulled-goalie point alone** (8 of 242), which equals almost the whole shortfall against the ask (−3.6 pp). Eight events is too few to act on. It goes on the forward watch list (§10).

### 6.2 Placed Kalshi legs: post-mortem attribution [M]

1,561 placed ticket-leg rows (points, assists, goals markets) joined to play-by-play on 10 dates, Dec 1–22, across 106 tickets. The recount agreed with the ledger grade on all 1,561 rows.

| Market, side | Rows | Unique legs | Mean ask | Row hit rate | Unique legs missed | Of those, lost only to a pulled-goalie stat | Tickets carrying such a leg |
|---|---:|---:|---:|---:|---:|---:|---:|
| Points NO | 733 | 383 | 82.6c | 84.2% | 62 | 5 | 21 |
| Assists NO | 219 | 67 | 91.5c | 84.9% | 9 | 3 | 13 |
| Goals NO | 583 | 172 | 89.9c | 91.4% | 15 | 1 | 7 |
| **All NO** | 1,535 | 622 | 86.6c | 87.0% | 86 | **9 (10.5%)** | **36 of 106** |
| NO at 90c+ | 606 | 234 | 92.5c | 91.7% (unique legs 93.2%) | 16 | 3 | 9 |
| Points YES | 26 | 25 | 60.9c | 65.4% | | 2 hits needed one | |

- Nine legs is 1.4% of the 622 unique NO legs, in line with the tracked panel (1.5–1.8%).
- Those nine legs appear as 44 missed ticket-leg rows on 36 tickets, because the same leg was reused across tickets. A ticket "carrying" such a leg may have had other misses too.
- The lesson for ticket building is about **duplication, not probability**: a rare, unforecastable flip is cheap on one ticket and expensive on five. This supports the standing exposure rule (§11).

### 6.3 Dabble NHL legs [M]

380 of 445 graded legs joined. Reference = anchor price when present, else the raw model.

| Set | n | Hit | Reference | Flipped by a pulled-goalie stat |
|---|---:|---:|---:|---:|
| Less, all | 288 | 71.9% | 71.1% | 2.4% |
| Less by tilt tercile, low / mid / high | 85 / 109 / 94 | 70.6 / 71.6 / 73.4% | 70.3 / 72.6 / 70.0% | 1.2 / 2.8 / 3.2% |
| Less by six-on-five exposure, low / mid / high | 73 / 90 / 125 | 74.0 / 84.4 / 61.6% | 76.0 / 73.1 / 66.7% | 1.4 / 1.1 / 4.0% |
| More, all | 92 | 66.3% | 60.4% | 3.3% |
| More by tilt tercile, low / mid / high | 40 / 18 / 34 | 70.0 / 66.7 / 61.8% | 61.8 / 59.8 / 58.9% | |

- By the tilt, Less legs go the wrong way (high bucket hits most).
- By six-on-five exposure the high bucket hits 61.6% against a reference of 66.7% (−5.1 pp, binomial standard error about 4.3 pp), but the middle bucket is +11.3 pp, so the pattern is not monotone.
- No Dabble rule follows. For a 16-leg slip the empty-net flip is a variance term of about 2–3% per NHL leg that is already inside the anchor (CLA-089 showed that subtracting it from an anchor double counts [P]).

## 7. Tail totals and spread boosters

### 7.1 Pre-game forecast [M]

324 games from Nov 8 (both teams 8+ prior games; tercile cuts from earlier games only). `xeng` = as-of expected empty-net goals from both teams' for and against rates; `xsec` = as-of expected pulled-goalie seconds.

Base rates: empty-net goal in 34.9% of games; Over 6.5 47.5%; Over 7.5 24.4%; NO Over 8.5 82.7%; NO Over 9.5 91.0%; margin of 2+ 57.1%; margin of 3+ 39.2%.

| Split | n | Empty-net goal | NO Over 8.5 | NO Over 9.5 | Margin 2+ | Margin 3+ |
|---|---:|---:|---:|---:|---:|---:|
| `xeng` low | 89 | 32.6% | 83.1% | 89.9% | 49.4% | 32.6% |
| `xeng` mid | 113 | 37.2% | 81.4% | 92.9% | 60.2% | 41.6% |
| `xeng` high | 122 | 34.4% | 83.6% | 90.2% | 59.8% | 41.8% |
| `xsec` low | 93 | 36.6% | 89.2% | 95.7% | 55.9% | 35.5% |
| `xsec` mid | 111 | 40.5% | 79.3% | 84.7% | 61.3% | 43.2% |
| `xsec` high | 120 | 28.3% | 80.8% | 93.3% | 54.2% | 38.3% |
| Strength gap low | 101 | 33.7% | 79.2% | 90.1% | 53.5% | 37.6% |
| Strength gap mid | 110 | 39.1% | 84.5% | 91.8% | 60.9% | 39.1% |
| Strength gap high | 113 | 31.9% | 84.1% | 91.2% | 56.6% | 40.7% |

Correlations: `xsec` with realised empty-net goals −0.010; `xeng` with realised empty-net goals −0.010; `xeng` with the total −0.020. Nothing is monotone. With about 29 Over 9.5 games in the sample, each tercile cell rests on 5–17 tail events, so the non-monotone cells are noise.

### 7.2 Even hindsight does not move the extreme tail [M]

| Realised | n | Mean total | Over 6.5 | Over 7.5 | NO Over 8.5 | NO Over 9.5 | Margin 2+ | Margin 3+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| No empty-net goal | 211 | 6.06 | 44.5% | 21.3% | 82.5% | 91.0% | 35.1% | 26.5% |
| One or more | 113 | 6.75 | 53.1% | 30.1% | 83.2% | 91.2% | 98.2% | 62.8% |

- An empty-net goal adds about 0.7 goals to the total and decides the two-goal margin (98.2% vs 35.1%).
- It does **not** change the NO Over 8.5 or 9.5 hit rate. Ten-goal games are built earlier; the late empty-netter lands mostly in 4–3 and 3–1 games.
- For the puck line the empty-net goal matters a great deal, but it cannot be forecast beyond the moneyline (§4.3), and no readable puck-line price series exists to test against. No booster rule follows.

### 7.3 Late-game state table (for live audit only) [M]

600 games; state taken at 55:00 of regulation. "Added goals" includes overtime and the shootout winner.

| Margin at 55:00 | n | Pull rate | Late pulled seconds | Empty-net goal | Six-on-five goal | P(0 added) | P(1 added) | P(2+ added) | Final margin 2+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tied | 114 | 28.1% | 18.7 | 11.4% | 6.1% | 0% | 85.1% | 14.9% | 11.4% |
| One goal | 203 | 92.6% | 76.5 | 34.5% | 25.1% | 34.0% | 27.1% | 38.9% | 37.4% |
| Two goals | 121 | 92.6% | 94.0 | 59.5% | 20.7% | 16.5% | 62.0% | 21.5% | 81.8% |
| Three or more | 162 | 38.9% | 36.1 | 24.7% | 11.7% | 50.6% | 30.9% | 18.5% | 97.5% |

Tail exposure at 55:00: with the total at 9 (n 30) the game reached 10+ in 53.3%; at 9 with a one- or two-goal margin (n 16) in 62.5%; at 8 (n 47) in 12.8%.

Use: a live NO Over leg that is one goal from losing at 55:00 in a one- or two-goal game is close to a coin flip, not a 90% leg. A tied game at 55:00 always adds at least one goal to the final total (someone wins). These are in-game audit facts; CLA-124 already showed Kalshi prices live cushions at 99.8–99.9c [P], so this is not a pricing claim.

## 8. Side finding: a team-strength residual in production

Not this brief's feature, but it explains every bucket gap above.

| Production residual by team-strength tercile (`sdif`) | Weaker | Mid | Stronger |
|---|---:|---:|---:|
| Points per skater-game, actual minus production mean | −0.013 ± 0.017 | +0.062 ± 0.018 | +0.064 ± 0.019 |
| SOG per skater-game, actual minus production mean | +0.011 ± 0.021 | +0.024 ± 0.021 | +0.055 ± 0.024 |
| Pulled-goalie points per skater-game | 0.031 | 0.047 | 0.041 |

- Production under-predicts points for skaters on the mid and stronger teams by about 0.06 per game (roughly 13% of a 0.46 mean). The difference from the weaker tercile is +0.077 ± 0.025.
- Pulled-goalie points differ by only 0.010–0.016 across the same terciles, so empty-net play carries at most a fifth of that residual.
- The same split separates points ceilings (§5.2), star floors (§5.3) and real Kalshi NO legs (§6.1).
- **Recommendation:** hand this to the owner of the NHL points model as a candidate shadow term (team and opponent goal differential, or the moneyline). It needs its own walk-forward test against the Kalshi mid; the real-leg evidence here covers 14 dates and fades by block, so it is not promotable from this report.

## 9. What to implement (shadow only)

### 9.1 Post-mortem pulled-goalie flip tag

Purpose: label a settled NHL player-prop miss as "lost only to a pulled-goalie stat" so the loss autopsy does not treat it as a model fault, and report how many tickets carried the leg.

Output: `research/shadow/nhl_en_flip/nhl_en_flip_<YYYY-MM-DD>.jsonl`, one row per settled ticket-leg, written after grading, read by no live path.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `"cla158.flip.v1"` |
| `date`, `game_id` | string, int | slate date, NHL game id |
| `ticker`, `combo_id`, `side`, `market`, `threshold` | | from the ledger; threshold is the ticker's last segment |
| `player`, `player_id` | string, int | |
| `stat_total` | int | recounted from play-by-play, shootout excluded |
| `stat_en_for` | int | part recorded with the opposing goalie pulled |
| `stat_6v5` | int | part recorded with own goalie pulled |
| `result` | string | ledger grade |
| `grade_agrees` | bool | recount agrees with the ledger |
| `flip_en_for`, `flip_6v5`, `flip_any` | bool | leg outcome would reverse without that part |
| `team_sec_en_for`, `team_sec_6v5` | int | team seconds in each state |
| `margin_at_55` | int | signed team margin at 55:00 |
| `n_tickets_with_leg`, `stake_usd_on_leg` | int, number | duplication and dollars at risk on this leg that slate |
| `generated_at`, `source_pbp` | string | provenance |

Flip rule: for a NO leg, `flip_any = stat_total >= k and stat_total − stat_en_for − stat_6v5 < k`. For a YES leg the same condition marks a hit that needed the state.

### 9.2 Index logger (optional, to build the Job B sample)

`research/shadow/nhl_en_share/nhl_en_share_<YYYY-MM-DD>.jsonl`, one row per skater per slate, written before the first puck drop:

`schema_version ("cla158.share.v1"), date, game_id, player_id, team, opp, n_prior_games, evsh, toish, reo, rxo, ceo, cxo, xeo, xxo, sdif, Fp, Fs, est_sec_en_for, est_sec_6v5, asof_max_game_date, generated_at`

It changes no probability. Its only use is to let a later test with shift charts compare the proxy with true on-ice seconds.

### 9.3 Pseudocode

```
# state extraction, per game
for play in plays (shootout excluded), in order:
    away_goalie, home_goalie = situationCode[0], situationCode[3]
    dur = next_play.time - play.time if same period else 0
    if away_goalie == "0": sec_en_for[home] += dur; sec_6v5[away] += dur
    if home_goalie == "0": sec_en_for[away] += dur; sec_6v5[home] += dur
    for pid in players_named(play):
        side = roster[pid].side
        en_for = (side == home and away_goalie == "0") or (side == away and home_goalie == "0")
        own    = (side == home and home_goalie == "0") or (side == away and away_goalie == "0")
        inv_all[pid] += 1; inv_en_for[pid] += en_for; inv_6v5[pid] += own
        credit goals, assists, shots to total / en_for / own parts

# as-of indices for a game on date d: use only games with date < d
evsh = inv_all[p] / team_inv_all_in_games_p_dressed
reo  = ((inv_en_for[p] + 20*evsh) / (team_inv_en_for + 20)) / evsh
rxo  = ((inv_6v5[p]   + 20*evsh) / (team_inv_6v5   + 20)) / evsh
ls   = league_sec_en_for / league_team_games
ceo  = ((T.sec_en_for + 10*ls)/(T.n + 10)) * ((O.sec_6v5 + 10*ls)/(O.n + 10)) / ls**2
cxo  = ((T.sec_6v5 + 10*ls)/(T.n + 10)) * ((O.sec_en_for + 10*ls)/(O.n + 10)) / ls**2
Fp   = 1 + 0.0454*reo*(ceo - 1) + 0.0339*rxo*(cxo - 1)      # logged, never applied

# flip tag for a settled leg (threshold k)
flip_any = stat_total >= k and stat_total - stat_en_for - stat_6v5 < k
```

A Python port of these three blocks is in `CLA-158_scripts/cla158_en_share_shadow.py`. It has **not been executed** (Python is refused in this runner). Run `python3 cla158_en_share_shadow.py --selftest` first; it checks the golden row below.

Golden row (game 2026020417, player 8481542, as-of Nov 28): prior counts `ev 306, tev 5223, eo 7, teo 63, xo 15, txo 122`; team `n 25, seo 550, sxo 1327`; opponent `n 25, seo 970, sxo 453`; league `seo 25563, n 828`. Expected: `evsh 0.058587, reo 1.680487, rxo 1.943869, ceo 0.560223, cxo 1.791400, Fp 1.018599`.

## 10. Promotion criteria

The pre-game tilt stays rejected. Reopen it only if **all** of these hold on new data:

1. **Data:** true shift-overlap seconds by state for at least two full seasons, and the play-by-play proxy correlates at least 0.6 with the true share. If the proxy fails this, rebuild the indices from the true seconds before testing.
2. **Forecast:** out-of-sample correlation of at least 0.30 between forecast and realised team EN-for seconds (0.11 here).
3. **Legs, model-relative:** at least 5,000 legs at 90%+ on 60+ slates; Brier change of −0.0002 or better with a date-clustered z of −2 or lower; same sign in at least 4 of 5 folds.
4. **Legs, price-relative:** at least 1,500 real Kalshi legs on 30+ dates; flagged-minus-unflagged gap against the **mid** of at least 2 pp; the gap survives the team-strength double sort and does not shrink across three date blocks.
5. **Floors:** no loss on `*PROT` YES floors (hit-rate change within one standard error of zero).

The oracle result in §5.4 makes criteria 3 and 4 unlikely to pass even with perfect data, so this is a low-priority reopen.

Forward watch (no action): the share of NO 3+ points legs lost only to a pulled-goalie point. Review when the flip tag has logged 1,000 such legs. Act only if the rate stays above 2.5% **and** the legs under-hit the mid by 2 pp or more; at the 3.3% seen here, 1,000 legs would give a standard error of about 0.6 pp.

The flip tag (§9.1) needs no promotion gate: it is descriptive, runs after settlement and feeds no decision. Acceptance check before use: recount agrees with the ledger grade on 99%+ of rows (100% of 1,561 here).

## 11. What this means for ticket construction

No rule changes. For the standing rules:

- **Protected Picks stay enabled on every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.** Pulled-goalie points help YES floors slightly (3.9% of star 1+ point hits needed one) and nothing here argues for dropping protection.
- **NO ceilings:** do not add an empty-net veto. About 1.5% of NO points, assists and goals legs are lost to a pulled-goalie stat, the ask already carries it, and the index cannot say which ones.
- **Exposure cap:** the placed-leg audit is direct support for the existing rule. Nine flipped legs reached 36 tickets through reuse. When a safer ceiling rung is at its cap, switch to a different player; do not tighten the rung and do not stack the same leg further.
- **Tail-total and spread boosters:** no empty-net input. The extreme total tail is unaffected even in hindsight.
- **Dabble:** slips stay at exactly 16 legs. Do not subtract an empty-net haircut from an anchored NHL leg.
- **Combo multiplier efficiency and stakes:** unchanged. Dollar impact of this report: $0 moved, $0 at risk.
- **Pre-bet audit:** nothing to add. **Post-mortem audit:** add the flip tag.

## 12. Limits

- **Proxy, not ice time.** Involvement counts stand in for on-ice seconds. The EN-for role is thinly measured (3,003 involvements in 600 games), so a true-share test could find more persistence than 0.05–0.11. The oracle bound does not depend on the proxy's context term, but it does use the proxy share.
- **One season, 43–50 slates; 14 dates of tracked Kalshi legs; 10 dates of placed legs.** The tail-total test has about 29 Over 9.5 games.
- **Seconds are held to the next event**, which misplaces a few seconds around each pull, and include short delayed-penalty pulls (60.9 s all, 58.1 s late and trailing).
- **Production 90%+ results are model-relative.** No Kalshi NHL shots market is on disk, and no readable puck-line or alt-total price series exists for NHL.
- **Tilt constants** were set a priori (prior weights 20 events and 10 games; state shares from before Nov 1). No strength was fitted; face value and 3× were both reported.
- **Standard errors.** The ± on each tercile row is that bucket's own date-clustered error. High-minus-low contrasts quoted in the text use a joint date-clustered estimator (`res_T13_*.json`). About nine splits were tried per leg family with no multiplicity correction, so a z of 2.5–2.8 is weak evidence.
- **Involvement share is a rough ice-time proxy** (r 0.53–0.66 with box TOI share within position). The indices are ratios of two involvement shares, which cancels a player's general event rate, but not role-specific event rates.
- **Tracked legs use the ask**, not the mid. Quote width was not filtered here; CLA-125 showed wide quotes distort ask-relative gaps [P].
- **The moneyline check** covers 139 games and uses a vig-inclusive implied probability.
- **Python and DuckDB were unavailable.** All numbers come from inline `jq`; the Python port is untested.

## Appendix A. Files

All under `research/claude_architect/reports/CLA-158_scripts/` (the README there lists the programs).

| File | Rows | Content |
|---|---:|---|
| `en_games.jsonl` | 600 | per game: pulled-goalie seconds by side (all, late and trailing), score at 55:00, per-skater involvement and stat parts by state |
| `box_toi.jsonl` | 21,600 | `[game id, player id, TOI seconds, plus-minus]` |
| `en_feat.jsonl` | 21,600 | per skater-game: tonight's outcomes plus strictly prior player, team, opponent and league sums |
| `en_lab.jsonl` | 12,217 | eligible test rows with derived indices, fold and out-of-sample tercile labels |
| `en_prod.jsonl` | 10,317 | the same joined to the production v3 SOG and points pmfs |
| `en_legs.jsonl` | 82,536 | rung legs with production, tilted and 3× tilted probabilities |
| `en_oracle.jsonl` | 82,536 | rung legs with the realised-seconds tilt |
| `kl158.jsonl` | 2,101 | tracked Kalshi points legs with indices and pulled-goalie point parts |
| `placed_nhl_rows.jsonl` | 1,829 | NHL rows of the loss-autopsy ledger (copy used for the join) |
| `res_T*.json` | | printed results for every table in this report |
| `cla158_en_share_shadow.py` | | unexecuted prototype with `--selftest` |

## Appendix B. Result file to section map

| Section | File |
|---|---|
| 4.1, 7.3 | `res_T11_live55.json` plus the game totals in the README |
| 4.1, 4.4 | `res_T0_dist.json` |
| 4.2 | `res_T1_validity.json`, `res_T1b_persistence.json`, `res_T1c_proxy.json` |
| 5.2, 5.3, 6.1 contrasts | `res_T13_contrasts_prod.json`, `res_T13_contrasts_kalshi.json` |
| 4.3 | `res_T2_context.json`, `res_T2b_moneyline.json` |
| 5.1 | `res_T5_brier.json` |
| 5.2, 5.3 | `res_T4_legs90.json`, `res_T6_flips.json` |
| 5.4 | `res_T10_oracle.json` |
| 6.1 | `res_T7_kalshi.json`, `res_T7b_kalshi_controls.json` |
| 6.2 | `res_T12_placed.json` |
| 6.3 | `res_T9_dabble.json` |
| 7.1, 7.2 | `res_T8_games.json` |
| 8 | `res_T3_residuals.json` |
