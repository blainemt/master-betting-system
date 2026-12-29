# CLA-154 — Walk-forward validation: team and player penalty-drawing rate

Catalog row NHL-06 (`research/discovery/niche_micro_stats_catalog.md:76`). Written 2026-12-27, about 12:25 AM PT. Worker 5.

## 1. Verdict

**Reject** team and player penalty-drawing rate as a pre-game input for 90%+ legs, protected floors, NO ceilings, tail-total boosters, spread boosters and Dabble slips. No gate, veto, probability adjustment or ranking change is recommended.

Two things are worth keeping, both at $0.00 of stake:

1. **A post-mortem tag.** Realised power-play chances explain missed NO ceilings well after the fact. On real Kalshi NO legs priced 90¢ or higher, legs in games where the skater's team got four or more chances hit 86.0% against a 92.5¢ ask; with two or fewer they hit 95.7%. That is a description of what happened, not a forecast.
2. **A shadow log of one flag** (`PP_CHANCES_HIGH` on NO points legs, read separately for first-unit power-play skaters), with promotion and kill criteria fixed in section 12.

Why the reject, in four numbers:

| Question | Result |
|---|---|
| Can the features forecast tonight's power-play chances? | Weakly. Expected against realised chances: r = 0.148 on 926 team-games. Top third of expected chances got 3.13, bottom third 2.58 |
| Do they move tail totals? | No. Four seasons, 3,241 games: Over 9.5 at 6.3% / 8.1% / 7.4% by expected-chance tercile; Brier worse than the base rate on all five tail targets |
| Do they move skater legs against a model baseline? | No. 56 walk-forward cell tests on two baselines (a 20-game window model and production probabilities). The two clearest gains (z −2.4 and −2.1) do not repeat as gains on the other baseline or on real legs |
| Do they move real Kalshi legs against the ask? | Not detectably. 1,759 NO legs on 13 dates: flagged legs ran 3.75 points worse than unflagged, standard error 3.20; no Brier gain in any of 24 cell tests |

The mechanism is real but small. One extra realised chance costs a 90¢+ NO points leg about 2.3 points, and the forecast separates the top third of games from the rest by only 0.39 chances. That implies an effect near 1 point on the flagged third of legs. The real-leg sample can only resolve effects of about 8 points.

Nothing here changes the standing rules: Protected Picks stay enabled on every Kalshi parlay, *PROT stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player.

## 2. Scope, data and method limits

- **Sport.** The topic is an NHL statistic. The basketball analogues were tested in earlier briefs and also rejected (foul-trouble rate CLA-146, opponent free-throw allowance CLA-147, referee whistle CLA-148). NFL penalty counts are not readable on disk. Nothing outside the six core sports was touched.
- **Tools.** Python and DuckDB are refused in the research runner. Every number below came from inline `jq` over JSON, JSONL and CSV files. No SQLite database, parquet file or network source was opened. The Python prototype in the scripts folder was written but **not executed**.
- **Timing rule.** Every feature for a game uses only games dated before it. Realised penalty fields appear only in section 9 and are labelled as such.
- **Errors.** Standard errors are clustered by slate date unless stated. "z" is estimate over standard error.

| Source | Coverage | Used for |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29 – Dec 22 2026 | Penalty events, drawn-by and committed-by ids, power-play seconds |
| `.../phys/box/*.json` | same 600 games | Skater ice time, points, shots, PIM |
| `research/context/ref_history/nhl_games_refs_asof.csv` | 2023-24 to 2025-26 (3,935 games) plus 419 games of 2026-27 | Official power-play chances and exact totals for three earlier seasons; validation of the rebuilt counts |
| `CLA-083_scripts/nhl_legs.jsonl` | 9,875 skater-games, Nov 12 – Dec 22 | Ladder legs with a model baseline (shots 1+ to 7+, points 1+ to 3+, goals) |
| `CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` | 2,136 graded real Kalshi NHL points legs, Dec 3 – Dec 21 (14 dates) | Tests against the last pre-game ask |
| `CLA-089_scripts/dabble_nhl_states.jsonl` | 445 graded Dabble NHL legs | Dabble test |

Gaps that limit the conclusions:

- The Kalshi tracker panel holds NHL **points** markets only: NO 1+, NO 2+, NO 3+ and 62 YES 1+ legs. It has no shots, goals or assists legs and no protected NHL tickers. Protected star floors could only be tested on model-baseline ladder legs.
- Closing puck lines and moneylines sit in a parquet file that cannot be read here, so the spread table in section 5.2 has no price control.
- One season of play-by-play. Real legs cover 14 dates.

## 3. Feature definitions

### 3.1 Power-play chance count

Each penalty gets chance units `u`:

| Penalty | Units | Events in 600 games |
|---|---:|---:|
| Minor (2 minutes) | 1 | 3,874 |
| Double minor (4 minutes) | 2 | 45 |
| Bench minor | 1 | 131 |
| Major other than fighting, match penalty | 1 | 16 |
| Fighting major | 0 | 337 |
| Misconduct, game misconduct, penalty shot | 0 | 140 |

Penalties are grouped by their second of game time. A group gives the home side `max(0, away units − home units)` chances and the away side the mirror. A penalty is **coincidental** when both sides have units in its group; coincidental penalties are left out of player draw and take counts. This follows the catalog instruction to exclude coincidental and fighting penalties.

Validation of the rebuilt count:

| Check | Value |
|---|---|
| Penalty events / chance units / coincidental units | 4,543 / 4,111 / 604 (14.7% of units) |
| Net chances | 3,559 = 2.966 per team-game (SD 1.44) |
| Match with official chances (838 team-games of 2026-27) | exact 806 (96.2%), within one 835 (99.6%), mean difference +0.011 |
| Correlation with realised power-play seconds | 0.859 (raw count of 2+ minute penalties: 0.681) |
| Seconds of power play per chance | 104.5 |
| Drawn-by id present on non-coincidental eligible penalties | 3,167 of 3,462 (bench minors carry none) |

Chances fall through the season, which matters for any fixed threshold:

| Month | Games | Chances per team-game | Power-play seconds | Coincidental share |
|---|---:|---:|---:|---:|
| Oct 2026 | 218 | 3.18 | 325 | 13.6% |
| Nov 2026 | 209 | 2.91 | 309 | 15.0% |
| Dec 2026 | 165 | 2.72 | 288 | 16.2% |

Home teams got 3.06 chances per game, away teams 2.87.

### 3.2 Team features (per game, strictly earlier games)

- `lo` = running league chances per team-game (3.0 until 40 team-games exist).
- `dr_T` = chances team T drew per game, `tk_T` = chances it conceded per game, each shrunk: `(sum + 10·lo) / (games + 10)`.
- **`xo`** (expected chances for a side) = `dr_own × tk_opp / lo`.
- **`xk`** (expected times short-handed) = the opponent's `xo`.
- Game-level `xo_h + xo_a` for totals; `xo_h − xo_a` for spreads.
- Eligibility: both teams have 8 earlier games (10 for totals).

### 3.3 Player features (per skater-game, strictly earlier games)

- `ldr`, `ltk` = running league penalties drawn and taken per skater-second.
- **`dr60`** = `(drawn + 12,000·ldr) / (ice seconds + 12,000) × 3,600`. **`tk60`** likewise for penalties taken. The prior weight is 200 minutes.
- Eligibility: 10 earlier games.

All four features, the prior weights and the eligibility counts were fixed before any leg outcome was read.

## 4. Do the features forecast their own target?

### 4.1 Team: expected against realised chances

926 team-games with both teams at 8+ earlier games.

| Statistic | Value |
|---|---|
| Mean expected / realised | 3.12 / 2.87 (the running league mean lags the seasonal decline) |
| SD of expected | 0.37 |
| Correlation, expected vs realised | 0.148 |
| Slope of realised on expected | 0.573 |
| Own draw rate alone / opponent take rate alone | r 0.102 / r 0.131 |
| Squared error, expected minus league mean | −0.0012 (SE 0.039): no gain as built |

| Expected-chance tercile | Team-games | Expected | Realised | Power-play seconds | 4+ chances | 0–1 chances |
|---|---:|---:|---:|---:|---:|---:|
| Low | 308 | 2.71 | 2.58 | 277 | 23.7% | 22.4% |
| Middle | 309 | 3.13 | 2.91 | 303 | 30.7% | 19.1% |
| High | 309 | 3.52 | 3.13 | 322 | 33.7% | 11.7% |

Cuts in this table are in-sample and it is descriptive. The forecast is real and small: 0.55 chances, or 45 seconds of power play, between the outer thirds.

### 4.2 Player: draw and take rates

14,072 skater-games with 10+ earlier games, 683 skaters. Base rates: draws at least one penalty 13.3%, takes at least one 14.0%.

| Quintile of `dr60` | Feature | Realised drawn per 60 | Drew 1+ | Predicted 1+ |
|---|---:|---:|---:|---:|
| 1 | 0.27 | 0.33 | 9.3% | 7.7% |
| 2 | 0.41 | 0.42 | 11.7% | 11.3% |
| 3 | 0.53 | 0.54 | 14.1% | 13.7% |
| 4 | 0.67 | 0.58 | 14.7% | 16.4% |
| 5 | 0.94 | 0.69 | 16.7% | 21.7% |

| Quintile of `tk60` | Feature | Realised taken per 60 | Took 1+ | Predicted 1+ |
|---|---:|---:|---:|---:|
| 1 | 0.30 | 0.39 | 10.9% | 8.2% |
| 2 | 0.45 | 0.50 | 13.7% | 12.2% |
| 3 | 0.56 | 0.57 | 14.7% | 14.6% |
| 4 | 0.68 | 0.52 | 13.3% | 16.9% |
| 5 | 0.92 | 0.70 | 17.2% | 21.7% |

Brier for "draws 1+ tonight", player rate against league rate: −0.00073 (SE 0.00033, z −2.2) on a base of 0.116. For "takes 1+": +0.00026 (SE 0.00028). The draw rate carries information; the 200-minute prior is too light at the top (the top quintile is predicted at 21.7% and lands at 16.7%).

### 4.3 How much signal is there to find?

| Unit | Split | Draw | Take |
|---|---|---:|---:|
| 32 teams (about 37 games each) | odd vs even games | r 0.42 | r 0.35 |
| 32 teams | first half vs second half | r 0.14 | r 0.20 |
| 549 skaters with 300+ minutes | odd vs even games | r 0.31 | r 0.20 |
| 549 skaters | first half vs second half | r 0.29 | r 0.18 |

Team rates are mostly noise over half a season, and what persists drifts. This agrees with the earlier inventory note (`research/nhl/cos050_cos051_nhl_inputs_2026-12-22.md:46-52`: ten-game persistence 0.12 taken, 0.07 drawn).

## 5. Tail-total and spread boosters

### 5.1 Game totals, four seasons

Feature: expected chances for both sides. Seasons 2023-24 to 2025-26 use the official chance counts; 2026-27 uses the rebuilt counts. Both teams have 10+ earlier games. Tercile cuts come from the 150 most recent earlier games of the same season, so the seasonal decline cannot unbalance the bins. Tercile rates for the Brier test are learned on earlier seasons and tested on 2024-25 to 2026-27.

| Tercile of expected chances | Games | Realised chances | Mean total | Over 9.5 | NO Over 9.5 hits | Over 8.5 | Over 7.5 | Total ≤ 3 | Total ≤ 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 1,296 | 5.27 | 6.10 | 6.3% | 93.7% | 17.1% | 24.4% | 14.4% | 23.8% |
| Middle | 1,063 | 5.68 | 6.26 | 8.1% | 91.9% | 17.1% | 24.6% | 11.9% | 19.3% |
| High | 882 | 5.78 | 6.23 | 7.4% | 92.6% | 18.6% | 26.2% | 13.2% | 21.3% |
| High minus low (SE) | | | | +1.0 (1.1) | | +1.5 (1.7) | +1.8 (1.9) | −1.3 (1.5) | −2.5 (1.8) |

| Target | Test games | Base-rate Brier | Tercile model minus base (SE) |
|---|---:|---:|---:|
| Over 9.5 | 2,249 | 0.0676 | +0.00012 (0.00016) |
| Over 8.5 | 2,249 | 0.1442 | +0.00021 (0.00018) |
| Over 7.5 | 2,249 | 0.1884 | +0.00041 (0.00029) |
| Total ≤ 3 | 2,249 | 0.1140 | +0.00042 (0.00025) |
| Total ≤ 4 | 2,249 | 0.1696 | +0.00022 (0.00048) |

All five are worse than the base rate. Over 9.5 by season and tercile (low / middle / high): 2023-24 4.9% / 8.7% / 8.3%; 2024-25 6.2% / 7.9% / 6.8%; 2025-26 7.1% / 6.9% / 7.6%; 2026-27 9.6% / 11.8% / 5.3% (275 games). No ordering repeats across seasons. A second design, with cuts from earlier months of the same season, gave the same answer (2,956 games; Over 9.5 at 7.4% / 7.1% / 6.8%; all five Brier differences positive).

**Verdict: reject for NO Over, YES Over-floor and team-total boosters.** This matches CLA-120 (expected power-play goals) and CLA-148 (referee crew). The booster builder already vetoes on a crew penalty index (`research/live_snipe/tail_total_boosters.py:40-41, 901-934`, file at 1,281 lines when read); nothing here supports adding a team penalty term next to it.

### 5.2 Spread tails, 2026-27 only

463 games with both teams at 8+ earlier games. In-sample terciles; descriptive.

| Expected chance edge (home minus away) | Games | Mean edge | Home margin | Home wins by 3+ | Away wins by 3+ |
|---|---:|---:|---:|---:|---:|
| Away edge | 154 | −0.49 | −0.33 | 19.5% | 25.3% |
| Even | 154 | +0.01 | +0.27 | 23.4% | 15.6% |
| Home edge | 155 | +0.48 | +0.36 | 20.0% | 13.5% |

The edge correlates 0.13 with the final margin. Realised chance edge correlates 0.13 with margin and only 0.12 with the expected edge. A margin of 3+ in either direction occurred in 39.0% / 40.3% / 38.1% of games by tercile of absolute edge. Teams that draw more than they take are better teams, so the edge is a team-strength proxy, and the moneyline already carries team strength. With no readable closing line this cannot be separated.

**Verdict: no spread-booster use.** Not testable against price here; the tail rates by absolute edge are flat.

## 6. Skater legs against a model baseline

Ladder legs from CLA-083: one row per skater-game and rung with a baseline probability `p0` (negative binomial for shots, Poisson for points and goals, from the skater's previous 20 games). The baseline knows nothing about tonight's opponent, so it is the easiest baseline for an opponent feature to beat. Test blocks 2 to 4 (Nov 23 – Dec 22); cuts and offsets come from earlier blocks.

### 6.1 Walk-forward terciles

Entries are **top tercile minus bottom tercile of `outcome − p0`, in points, with the date-clustered SE**. The Brier column is `p0 + tercile offset` against `p0 + global offset`; negative is better.

| Cell (YES outcome) | Legs | `xo` own chances | `xk` short-handed | `dr60` player draws | `tk60` player takes |
|---|---:|---:|---:|---:|---:|
| Shots 1+ floor, `p0` ≥ 0.90 | 510 | −2.1 (3.7) | −0.8 (2.5) | −2.6 (2.9) | +6.3 (3.5) |
| Shots 1+, `p0` 0.80–0.90 | 2,185 | +0.2 (2.0) | −0.9 (1.8) | −4.1 (1.8) | +2.3 (1.7) |
| Points 1+, first-unit skaters | 1,403 | −0.0 (3.9) | +0.0 (3.7) | +3.7 (2.9) | +4.9 (2.7) |
| Points 2+ breakout, first-unit skaters | 1,403 | +4.1 (2.9) | +2.5 (2.8) | +3.3 (2.6) | +2.5 (2.6) |
| Points 2+ NO ceiling, `p0` ≤ 0.10 | 4,731 | −0.2 (0.7) | −0.5 (1.0) | −0.8 (0.7) | −1.5 (0.7) |
| Points 3+ NO ceiling, `p0` ≤ 0.10 | 7,079 | −0.2 (0.5) | −0.3 (0.4) | −0.1 (0.3) | −0.7 (0.4) |
| Shots 4+ and 5+ NO ceiling, `p0` ≤ 0.10 | 11,049 | +0.5 (0.5) | −0.9 (0.5) | +0.3 (0.4) | −0.6 (0.4) |
| Goals 1+ NO ceiling, `p0` ≤ 0.10 | 2,482 | +0.2 (1.3) | −1.8 (1.5) | +1.6 (1.3) | −2.0 (1.1) |
| Shots 3+ and 4+ right tail | 4,738 | +1.2 (1.2) | −0.6 (1.3) | −0.4 (1.4) | −1.3 (1.2) |

| Cell | Brier change `xo` (SE) | `xk` | `dr60` | `tk60` |
|---|---:|---:|---:|---:|
| Shots 1+ floor, `p0` ≥ 0.90 | +0.00009 (0.00017) | +0.00001 (0.00011) | 0.00000 (0.00023) | +0.00021 (0.00013) |
| Shots 1+, `p0` 0.80–0.90 | +0.00003 (0.00004) | +0.00017 (0.00019) | −0.00017 (0.00008) | +0.00019 (0.00014) |
| Points 1+, first-unit | −0.00014 (0.00040) | +0.00025 (0.00060) | +0.00009 (0.00040) | +0.00005 (0.00045) |
| Points 2+ breakout, first-unit | −0.00046 (0.00019) | −0.00009 (0.00021) | −0.00009 (0.00015) | −0.00019 (0.00022) |
| Points 2+ NO ceiling | +0.00006 (0.00004) | +0.00002 (0.00006) | +0.00003 (0.00003) | +0.00001 (0.00002) |
| Points 3+ NO ceiling | +0.00001 (0.00002) | +0.00001 (0.00002) | 0.00000 (0.00001) | +0.00002 (0.00001) |
| Shots 4+/5+ NO ceiling | +0.00002 (0.00001) | −0.00001 (0.00002) | 0.00000 (0.00001) | +0.00002 (0.00002) |
| Goals 1+ NO ceiling | +0.00014 (0.00011) | +0.00005 (0.00007) | +0.00012 (0.00011) | +0.00002 (0.00008) |
| Shots 3+/4+ right tail | +0.00008 (0.00005) | +0.00008 (0.00011) | +0.00021 (0.00014) | +0.00011 (0.00014) |

Reading by leg class:

- **90%+ YES floors (shots 1+).** Hit rate by `xo` tercile 93.1% / 93.3% / 91.3% on 231 / 164 / 115 legs. No feature lowers Brier. Skaters who take many penalties hit the floor more often, not less, so a "time in the box" veto has the wrong sign.
- **Star floors (points 1+, first-unit skaters).** Expected chances do nothing: +0.0 points (SE 3.9).
- **NO ceilings.** Flat. Points 2+ NO ceilings hit 95.3% / 94.7% / 95.8% by `xo` tercile.
- **Right-tail breakouts.** The one cell with a Brier gain is points 2+ for first-unit skaters against own-team expected chances (−0.00046, z −2.4; top minus bottom +1.2, +5.4, +7.4 points in the three blocks). Section 6.2 shows it does not hold up as a slope, and section 7 shows it does not appear on real legs.

Four of 36 Brier tests reach |z| ≥ 2, two in each direction. Chance gives about 1.6.

### 6.2 Continuous slopes

Slope of `outcome − p0` per unit of the feature, in points, all four blocks. One unit of `xo` or `xk` is one expected chance (SD 0.38); one unit of `dr60` or `tk60` is one penalty per 60 (SD 0.24).

| Cell | Legs | `xo` | `xk` | `dr60` | `tk60` | Realised own chances (post hoc) |
|---|---:|---:|---:|---:|---:|---:|
| Shots 1+ floor, `p0` ≥ 0.90 | 709 | −2.7 (2.7) | −2.0 (2.8) | −4.1 (2.8) | +2.8 (5.0) | +0.8 (0.6) |
| Shots 1+, `p0` 0.80–0.90 | 2,918 | −0.2 (2.1) | −2.7 (1.6) | −5.9 (3.0) | −0.1 (2.9) | +1.1 (0.5) |
| Points 1+, first-unit | 1,911 | −2.7 (3.2) | −3.2 (3.5) | +6.0 (3.4) | +5.2 (4.2) | +4.8 (1.0) |
| Points 2+, first-unit | 1,911 | +2.5 (2.1) | −1.0 (2.5) | +3.8 (4.0) | +1.5 (4.0) | +2.7 (1.0) |
| Points 2+, other skaters | 7,829 | +0.3 (0.9) | −2.4 (0.8) | +0.4 (1.3) | −0.4 (1.0) | +0.7 (0.3) |
| Points 2+ NO ceiling | 6,243 | +0.1 (0.9) | −1.5 (1.0) | +0.3 (1.2) | −1.4 (1.0) | +0.3 (0.3) |
| Points 3+ NO ceiling | 9,424 | +0.5 (0.4) | −0.8 (0.5) | −0.5 (0.6) | +0.4 (0.8) | +0.4 (0.1) |
| Shots 4+/5+ NO ceiling | 14,627 | +0.5 (0.5) | −0.8 (0.5) | +1.0 (0.7) | −1.0 (0.7) | +0.2 (0.1) |

The last column is the after-the-fact effect of one realised chance. It is large for first-unit skaters (+4.8 points on points 1+, z 4.8) and small elsewhere. Multiply it by the 0.55 chances the forecast separates and the best case for a pre-game feature is +2.6 points on first-unit points 1+ and +1.5 on points 2+. The measured `xo` slopes for those cells are −2.7 (3.2) and +2.5 (2.1): neither confirms it.

### 6.3 The one coherent pattern: expected short-handed time

`xk` has a negative slope in all eight cells. The strongest is points 2+ for skaters outside the first unit: −2.4 points per expected chance (SE 0.8, z −2.9), about −0.9 points per SD. The reading is plausible: more time killing penalties leaves less even-strength time for skaters who do not kill penalties.

| Check | Result |
|---|---|
| Control for opponent even-strength defence (`oxa`, the live feature from CLA-120) | −2.0 (0.9), z −2.3. Correlation of `xk` with `oxa` is −0.18 |
| Split: opponent draw rate / own take rate, each with the control | −1.7 (1.3) / −2.3 (1.5) |
| By block, all points 2+ legs, with the control | −3.9 (2.1), +0.5 (1.5), −0.8 (2.1), −2.7 (2.1) |
| Real Kalshi NO 2+ legs, slope of `win − ask` (positive would agree) | +2.6 (3.3); with the control +1.3 (3.4) |
| Real Kalshi NO legs at 90¢+ | −3.6 (4.4); with the control −5.2 (4.5): wrong sign |

Three of four blocks have the expected sign and none is significant alone. The real-leg slope is a third of its error. At under one point per SD it could not change a leg decision even if true. It goes in the shadow log, nothing more.

### 6.4 The same test against production probabilities

`CLA-150_scripts/legs150.jsonl` carries the production v3 shots and points probabilities for 12,615 skater-games (Oct 21 – Dec 21). 101,187 rungs joined under the same eligibility rules. Blocks: Oct 21 – Nov 4 (training only), then Nov 5–19, Nov 20 – Dec 4 and Dec 5–21; cuts and offsets come from earlier blocks. Residual = outcome − production probability. Entries are top tercile minus bottom tercile, in points (SE).

| Cell (YES outcome) | Legs in cell / tested | `xo` | `xk` | `dr60` | `tk60` |
|---|---:|---:|---:|---:|---:|
| Shots YES floors, production ≥ 0.90 | 995 / 868 | −1.3 (2.0) | −3.0 (2.3) | −4.9 (2.9) | +2.0 (1.8) |
| Points 1+ star floors, production ≥ 0.60 | 686 / 578 | +2.5 (3.5) | −6.3 (4.8) | +5.8 (4.6) | +5.0 (4.3) |
| Points 2+ and 3+ NO ceilings, production ≤ 0.10 | 18,770 / 15,957 | +0.4 (0.5) | −0.4 (0.4) | −0.3 (0.4) | −0.1 (0.4) |
| Shots 3+ to 6+ NO ceilings, production ≤ 0.10 | 31,329 / 26,569 | −0.3 (0.3) | −0.2 (0.3) | +0.3 (0.3) | −0.2 (0.3) |
| Points 2+ breakout, production ≥ 0.15 | 2,063 / 1,799 | +4.2 (2.4) | +2.4 (3.4) | +3.2 (2.4) | +0.6 (2.5) |

| Cell | Brier of production + global offset | Change `xo` (SE) | `xk` | `dr60` | `tk60` |
|---|---:|---:|---:|---:|---:|
| Shots YES floors | 0.0659 | −0.00008 (0.00010) | −0.00018 (0.00013) | +0.00023 (0.00017) | +0.00001 (0.00010) |
| Points 1+ star floors | 0.2022 | +0.00161 (0.00098) | +0.00095 (0.00113) | +0.00137 (0.00099) | +0.00067 (0.00105) |
| Points NO ceilings | 0.0292 | −0.00002 (0.00002) | −0.00003 (0.00002) | −0.00001 (0.00001) | −0.00002 (0.00001) |
| Shots NO ceilings | 0.0294 | +0.00001 (0.00001) | +0.00001 (0.00001) | +0.00001 (0.00001) | +0.00001 (0.00001) |
| Points 2+ breakout | 0.1764 | −0.00024 (0.00049) | +0.00017 (0.00051) | −0.00009 (0.00048) | −0.00018 (0.00050) |

- **90%+ YES floors.** Hit rate by `xo` tercile 94.0% / 90.8% / 93.2% against production 92.7% / 92.7% / 93.1% (383 / 250 / 235 legs). No usable change: the best Brier movement on these floors is −0.00018 for `xk` (z −1.4) on a base of 0.066. On the two NO-ceiling cells the largest movement is 0.00003 on a base of 0.029.
- **Star floors.** Points 1+ legs hit 70.6% / 69.1% / 75.0% by `xo` tercile against production 64.3% / 64.6% / 66.3%. Production is about six points low in every tercile (the under-prediction for top power-play producers that CLA-155 reported), and the penalty features do not explain it: all four make Brier worse.
- **Breakouts.** Points 2+ by `xo` tercile 21.2% / 24.5% / 27.6% against production 21.1% / 21.6% / 23.3%; slope +3.1 points per expected chance (SE 2.6); realised slope +2.8 (1.0). The direction repeats section 6.1 on largely the same skater-games, and the walk-forward Brier does not improve. Still not established.
- Skaters who draw many penalties miss shots floors more often than either baseline expects (−4.9 here, −2.6 and −4.1 in section 6.1), but the walk-forward offset makes Brier worse (+0.00023), so the pattern is not stable across blocks.

## 7. Real Kalshi legs against the ask

Legs: graded NHL points legs with a bid above zero and a quote narrower than 5¢ (the quote-width filter from CLA-125), skater with 10+ earlier games, both teams with 8+. Residual = `win − last pre-game ask`. Cuts and offsets for each date come from earlier dates.

### 7.1 Walk-forward terciles

Top tercile minus bottom tercile of the residual, in points (SE). Brier is `ask + tercile offset` against `ask + global offset`.

| Cell | Legs in cell / tested | `xo` | `xk` | `dr60` | `tk60` |
|---|---:|---:|---:|---:|---:|
| All NO legs at 90¢+ | 589 / 409 | −4.4 (4.5) | −4.6 (4.6) | +0.8 (3.1) | +1.2 (2.2) |
| NO 2+ points, all prices | 1,521 / 1,341 | −1.0 (3.3) | +1.8 (3.0) | −1.4 (2.4) | −2.7 (2.5) |
| NO 2+ points at 90¢+ | 431 / 269 | −2.5 (3.5) | −4.2 (3.4) | −2.2 (3.4) | +2.8 (3.2) |
| NO 2+ points, first-unit skaters | 572 / 417 | +1.5 (6.5) | +1.6 (4.0) | −3.7 (4.0) | −4.7 (4.8) |
| NO 3+ points | 242 / 89 | −1.5 (13.6) | +11.3 (3.9) | −5.4 (8.4) | −1.4 (3.1) |
| NO 1+ points | 243 / 85 | +14.5 (4.4) | +20.1 (10.1) | +1.9 (7.9) | +3.7 (8.8) |

| Cell | Brier of ask | Change `xo` (SE) | `xk` | `dr60` | `tk60` |
|---|---:|---:|---:|---:|---:|
| All NO at 90¢+ | 0.0728 | +0.00004 (0.00026) | +0.00002 (0.00028) | −0.00041 (0.00036) | +0.00022 (0.00017) |
| NO 2+, all prices | 0.1243 | +0.00018 (0.00057) | +0.00038 (0.00038) | +0.00027 (0.00019) | −0.00029 (0.00019) |
| NO 2+ at 90¢+ | 0.0564 | −0.00017 (0.00011) | −0.00046 (0.00031) | 0.00000 (0.00024) | +0.00001 (0.00026) |
| NO 2+, first-unit | 0.1505 | −0.00121 (0.00101) | +0.00034 (0.00114) | +0.00030 (0.00065) | −0.00073 (0.00060) |
| NO 3+ | 0.0980 | −0.00139 (0.00074) | +0.00103 (0.00072) | −0.00002 (0.00067) | +0.00166 (0.00178) |
| NO 1+ | 0.1842 | −0.00141 (0.00101) | −0.00081 (0.00151) | −0.00142 (0.00243) | −0.00032 (0.00083) |

None of the 24 Brier changes reaches |z| 2. The two large tercile gaps sit in the NO 3+ and NO 1+ cells, which have under 90 tested legs on a handful of dates; a clustered error on that few dates is not reliable and neither gap comes with a Brier gain beyond z −1.4.

For the 90¢+ cell the hit rates by `xo` tercile were 92.9% / 94.5% / 88.1% against asks of 92.6¢ / 92.5¢ / 92.2¢ (154 / 146 / 109 legs).

### 7.2 Calibration by ask band, flagged against unflagged

Flag = `xo` at or above the two-thirds cut of earlier dates (cuts ran 3.18 to 3.30). 1,759 NO legs on 13 dates; 42 of 87 games carried a flagged side.

| Ask band | Flag | Legs | Hit rate | Mean ask | Hit − ask | Brier of ask |
|---|---|---:|---:|---:|---:|---:|
| Under 80¢ | no | 393 | 71.5% | 71.9¢ | −0.4 | 0.203 |
| Under 80¢ | yes | 143 | 67.1% | 70.7¢ | −3.6 | 0.219 |
| 80–90¢ | no | 499 | 87.8% | 84.9¢ | +2.9 | 0.109 |
| 80–90¢ | yes | 216 | 82.9% | 84.8¢ | −1.9 | 0.143 |
| 90–95¢ | no | 318 | 92.1% | 92.0¢ | +0.1 | 0.073 |
| 90–95¢ | yes | 115 | 89.6% | 91.7¢ | −2.1 | 0.095 |
| 95¢+ | no | 58 | 96.6% | 95.8¢ | +0.8 | 0.034 |
| 95¢+ | yes | 17 | 88.2% | 95.5¢ | −7.3 | 0.109 |

| Group | Flagged legs | Unflagged legs | Flagged residual | Unflagged residual | Gap (SE) | z |
|---|---:|---:|---:|---:|---:|---:|
| All NO legs | 491 | 1,268 | −2.7 | +1.1 | −3.8 (3.2) | −1.2 |
| NO legs at 90¢+ | 132 | 376 | −2.8 | +0.3 | −3.1 (3.7) | −0.8 |
| First-unit skaters | 202 | 492 | −5.2 | +2.7 | −7.9 (5.2) | −1.5 |
| Other skaters | 289 | 776 | −0.9 | +0.0 | −0.9 (3.2) | −0.3 |
| Placebo: `xk` flag, all NO legs | 478 | 1,281 | +0.8 | −0.2 | +1.0 (2.8) | +0.4 |

The flagged legs sit below their ask in all four bands and the gap is concentrated in first-unit skaters, which is the shape the mechanism predicts. It is also within 1.5 standard errors of zero everywhere, on 13 dates. The date-by-date gap for all NO legs, in points, was −1, −3, −2, +3, −17, −4, 0, 0, +8, +9, −6, −17, +2: two dates supply the result.

**This is the single item worth logging forward.** It is not evidence for a veto.

### 7.3 YES legs

41 YES 1+ points legs passed the width filter. They hit 82.9% against a 75.4¢ ask. The cell is too small to split and holds no protected tickers.

## 8. Dabble legs

437 of 445 graded NHL legs joined; 355 have a sharp anchor (26 dates, Nov 3 – Dec 17). Walk-forward on the 270 legs with 80+ earlier anchored legs. Overall the legs hit 1.9 points above the anchor (SE 2.8).

| Feature | Low tercile: legs, hit, anchor | Middle | High | Brier change vs anchor (SE) |
|---|---|---|---|---:|
| `tk60` | 93, 58.1%, 67.0% | 92, 73.9%, 66.9% | 85, 75.3%, 68.4% | −0.0015 (0.0021) |
| `xo` | 113, 71.7%, 66.9% | 78, 67.9%, 68.6% | 79, 65.8%, 66.9% | +0.0012 (0.0018) |
| `xk` | 116, 68.1%, 65.1% | 76, 67.1%, 69.7% | 78, 71.8%, 68.5% | +0.0010 (0.0025) |
| `dr60` | 101, 69.3%, 67.3% | 80, 65.0%, 66.7% | 89, 71.9%, 68.1% | +0.0026 (0.0011) |

Anchor Brier is 0.204. No feature improves it. Legs on skaters who rarely take penalties ran 9 points under the anchor on 93 legs, which looked interesting, but the same feature had the opposite sign on real Kalshi NO 2+ legs (−2.7, SE 2.5) and no Brier gain there. Treated as noise.

**Dabble 16-leg accuracy: no change.** Nothing here ranks one Dabble leg above another.

## 9. Post-mortem tables (realised values, never features)

Real Kalshi NO legs, quote under 5¢ wide:

| Class | Own-team chances in the game | Legs | Hit rate | Mean ask | Hit − ask |
|---|---|---:|---:|---:|---:|
| NO 2+ points | 0–1 | 356 | 91.9% | 84.7¢ | +7.1 |
| NO 2+ points | 2–3 | 771 | 84.6% | 83.8¢ | +0.8 |
| NO 2+ points | 4–5 | 342 | 77.8% | 84.5¢ | −6.7 |
| NO 2+ points | 6+ | 75 | 85.3% | 84.0¢ | +1.3 |
| NO 2+, first-unit skaters | 0–2 | 277 | 86.6% | 78.8¢ | +7.8 |
| NO 2+, first-unit skaters | 3 | 135 | 74.8% | 77.1¢ | −2.3 |
| NO 2+, first-unit skaters | 4+ | 160 | 74.4% | 79.2¢ | −4.8 |
| All NO at 90¢+ | 0–2 | 277 | 95.7% | 92.5¢ | +3.2 |
| All NO at 90¢+ | 3 | 148 | 90.5% | 92.5¢ | −2.0 |
| All NO at 90¢+ | 4+ | 172 | 86.0% | 92.5¢ | −6.4 |

- Slope of `win − ask` per realised chance: −2.3 points (SE 0.8) at 90¢+, −3.0 (0.8) on NO 2+, −4.0 (1.7) on first-unit NO 2+.
- Of 50 missed NO legs at 90¢+, 24 came in games with four or more own-team chances. Those games hold 28.8% of the legs, so about 10 of the 50 misses are in excess.
- The skater drawing a penalty himself adds nothing: NO 2+ residual +0.7 when he drew none (1,305 legs), +0.1 when he drew one or more (239).
- The skater taking a penalty adds nothing either: +0.8 (1,333 legs) against −0.5 (211).

Ladder legs:

| Cell | Realised state | Legs | Outcome rate | Baseline |
|---|---|---:|---:|---:|
| First-unit points 1+ | 0–1 own chances | 370 | 45.1% | 54.0% |
| First-unit points 1+ | 2–3 | 1,033 | 57.5% | 55.1% |
| First-unit points 1+ | 4–5 | 440 | 65.5% | 54.3% |
| First-unit points 1+ | 6+ | 68 | 72.1% | 57.3% |
| First-unit points 2+ | 0–1 | 370 | 11.9% | 19.7% |
| First-unit points 2+ | 4–5 | 440 | 26.6% | 19.9% |
| Shots 1+ floor (`p0` ≥ 0.80) | took no penalty | 3,116 | 86.8% | 86.3% |
| Shots 1+ floor | took one or more | 511 | 85.9% | 86.7% |
| Shots 1+ floor | 10+ penalty minutes | 13 | 69.2% | 85.7% |

Game totals (2,956 games, four seasons): Over 9.5 landed in 5.4% of games with 0–4 total chances, 6.8% with 5–6, 8.6% with 7–8 and 12.3% with 9+.

**Use in the post-mortem:** tag a missed NO points ceiling `PP_CHANCE_GAME` when the skater's team had four or more chances, and a missed floor `MISCONDUCT_EXIT` when the skater logged 10+ penalty minutes. Both are bad-luck labels. Neither is a reason to change a model, because neither is forecastable to a useful degree (section 4).

## 10. Combo multiplier and exposure

No feature moves a leg probability, so no combo price or multiplier changes.

One side result is relevant to stacking. Among NO 2+ points legs (1,544 legs, 99 games):

| Pair type | Pairs | Residual correlation | After removing the realised-chance bucket | Both miss | Product of miss rates |
|---|---:|---:|---:|---:|---:|
| Same team, same game | 5,574 | +0.155 | +0.140 | 4.3% | 2.4% |
| Opposing teams, same game | 5,930 | 0.000 | −0.010 | 2.1% | 2.2% |

Same-team NO ceilings miss together 1.8 times as often as independence implies. Realised power-play chances account for about a tenth of that dependence. The same-team exposure cap is the right control for it; a penalty feature is not.

## 11. Effect size and the sample needed

| Step | Number |
|---|---|
| Realised chances, flagged third minus the rest | 0.39 (3.13 against 2.74) |
| Cost of one realised chance to an NO leg at 90¢+ | 2.3 points |
| Implied pre-game effect on a flagged 90¢+ NO leg | about −0.9 points |
| Implied effect on all NO legs (2.8 per chance) | about −1.1 points |
| Implied effect on first-unit NO 2+ legs (4.0 per chance) | about −1.6 points |
| Standard error of the measured gap, all NO legs, 1,759 legs | 3.2 points |
| Legs needed to see −1.1 at z −2.5 | about 97,000, near 700 slate dates at the current flow |
| Legs needed if the true gap were the measured −3.8 | about 8,000, near 60 slate dates |

Player draw rate is smaller still. A top-quintile skater draws 0.69 per 60 against 0.33 for the bottom quintile. At 18 minutes that is 0.11 extra team chances per game, worth about half a point on his own points 1+ leg.

A 60-date shadow run therefore answers one question: is the real effect several times larger than the mechanism allows? If not, the flag is worth about one point on a third of NO legs and is not worth carrying.

## 12. Implementation: prototype, shadow schema, criteria

### 12.1 Prototype

`research/claude_architect/reports/CLA-154_scripts/cla154_penalty_draw_shadow.py` (not executed). `--selftest` rebuilds every game from the play-by-play files and must reproduce the jq-built chance counts and `xo` values for all 600 games and the 3,559 total.

```
build_state(before_date):
    for game in finished games sorted by (date, game id), date < before_date:
        events   = penalties outside the shootout
        units    = 0 fighting | duration/2 minor | 1 bench, major, match | 0 otherwise
        by second: chances_home += max(0, away_units - home_units); mirror for away
        coincidental = both sides have units in that second
        team[home] += (drawn = chances_home, taken = chances_away); mirror for away
        skater[id] += (ice seconds, non-coincidental penalties drawn, taken)
        league     += totals

features(home, away, skater):
    lo   = league chances per team-game            (3.0 until 40 team-games)
    dr_T = (drawn_T + 10*lo) / (games_T + 10);  tk_T likewise
    xo_home = dr_home * tk_away / lo;  xo_away = dr_away * tk_home / lo
    dr60 = (drawn + 12000*league_draw_per_sec) / (ice_sec + 12000) * 3600;  tk60 likewise

flags (labels only, stake $0.00):
    PP_CHANCES_HIGH   if xo_own / lo >= 1.08 and both teams have 8+ games
    PP_CHANCES_LOW    if xo_own / lo <= 0.93
    SHORTHANDED_HIGH  if xk_own / lo >= 1.08
    THIN_TEAM_HISTORY / THIN_PLAYER_HISTORY when under 8 team games / 10 skater games
```

The index cuts 1.08 and 0.93 approximate the outer thirds (tercile cuts of `xo` were near 2.95 and 3.30 against a league mean of 3.12). They were not tested as exact thresholds; the graded log, not the label, decides promotion. Dividing by `lo` keeps the flag stable as chances decline through the season.

Run once per slate after the candidate list is built, with `--slate-date` set so no game on or after the slate enters the state. It reads the play-by-play and box folders only.

### 12.2 Shadow-output schema

One JSON line per candidate NHL leg, appended to `research/claude_architect/shadow/cla154_penalty_draw.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `feature_version` | string | `cla154_v1` |
| `run_ts`, `slate_date`, `game_id` | string, string, int | When and what was scored |
| `team`, `player_id`, `player` | string, int, string | Skater |
| `market`, `side`, `rung` | string, string, number | For example `points`, `no`, 2 |
| `ask`, `bid`, `cal_p` | number | Last pre-game quote and production probability |
| `n_home_games`, `n_away_games`, `player_games` | int | History depth |
| `league_ppo`, `xo`, `xk`, `xo_idx`, `xk_idx` | number | Team features |
| `dr60`, `tk60` | number | Player features |
| `flags` | list of strings | Section 12.1 labels |
| `stake_usd`, `action` | number, string | Always `0.0` and `LOG_ONLY` |
| `result`, `own_ppo`, `own_pko`, `player_drawn`, `player_taken` | null until graded | Filled by the grader after the final |

### 12.3 Promotion criteria (fixed now)

Primary test: `PP_CHANCES_HIGH` on NO points legs with a quote under 5¢ wide, flagged against unflagged, residual = `win − ask`. Read first-unit skaters as a pre-declared secondary group.

Promote to a **selection tiebreak** (prefer the unflagged player when two NO ceilings are otherwise equal; never a veto, never a probability change) only if all of these hold:

1. At least 60 slate dates and 2,000 flagged legs.
2. Gap of −2.0 points or worse with date-clustered z ≤ −2.5.
3. Same sign in each third of the dates.
4. `ask + flag offset` beats `ask + global offset` on walk-forward Brier with z ≤ −2.
5. The `SHORTHANDED_HIGH` placebo and a one-step cyclic shift of game labels both show no gap.
6. The owner approves the change.

Kill the log at 30 dates if the gap is positive or |z| is under 1. A promoted tiebreak changes which player is chosen, not the dollars staked.

`SHORTHANDED_HIGH`, `dr60` and `tk60` are logged for completeness and have no promotion path from this brief.

### 12.4 Pre-bet and post-mortem auditing

- **Pre-bet audit:** no new blocker and no new warning. The audit may print `xo_idx` beside NHL NO points legs for information.
- **Post-mortem:** add `own_ppo`, `PP_CHANCE_GAME` (own-team chances ≥ 4 on a missed NO points ceiling) and `MISCONDUCT_EXIT` (skater PIM ≥ 10 on a missed floor). Both need only the play-by-play and box files already fetched for grading.

## 13. Verdict by use

| Use | Evidence | Verdict |
|---|---|---|
| 90%+ YES floors (shots) | 510 window-baseline and 868 production-baseline legs, no Brier gain; penalty-prone skaters hit more often | Reject |
| Protected star floors | Points 1+: +0.0 (3.9) on the window baseline, +2.5 (3.5) on production with Brier worse; no protected NHL legs on disk | Reject; untestable on real protected legs |
| NO ceilings | Both baselines flat (production: +0.4 (0.5) on 15,957 legs); real 90¢+ gap −3.1 (3.7) | Reject as veto; shadow log |
| Right-tail breakouts | Points 2+ for star skaters: +4.1 (2.9) and +4.2 (2.4) on overlapping skater-games, no walk-forward gain against production, absent on real legs | Not established |
| Tail-total boosters | Four seasons, Brier worse on five of five targets | Reject |
| Spread boosters | Flat tail rates; no price control available | Reject |
| Dabble 16-leg slips | 270 walk-forward legs, no gain | Reject |
| Combo multiplier | No probability change | No change |
| Pre-bet audit | Nothing forecastable enough to block on | No change |
| Post-mortem | Realised chances: −2.3 to −4.0 points per chance, z −3 to −4 | Adopt two tags |

## 14. Limits of this work

- One season of play-by-play (600 games to Dec 22). Real Kalshi legs cover 14 dates in December and points markets only.
- No protected NHL YES legs and no Kalshi shots, goals or assists legs were available, so floor conclusions rest on a simple window baseline, not on prices.
- Two model baselines were used: the CLA-083 window model (sections 6.1 to 6.3) and production v3 probabilities (section 6.4). They cover largely the same skater-games, so agreement between them is not independent confirmation.
- No closing puck line or moneyline was readable; section 5.2 is descriptive.
- Ice time is all-situations. Power-play ice time is not in the NHL box file, so the first-unit label comes from CLA-083 (power-play shot-attempt share ≥ 0.12). CLA-152 found exact power-play ice time in the ESPN grading summaries for about half the games; it was not joined here.
- A sibling brief, CLA-155 (catalog row NHL-07, penalty and power-play value), ran at the same time on the same play-by-play files with its own build. It reports the same forecast ceiling (expected against realised penalties r 0.15) and the same reject. The two builds were not reconciled line by line.
- The coincidental rule is timestamp-based and matches the official chance count on 96.2% of team-games.
- The running league mean lags the seasonal decline in penalties. Rolling cuts were used for totals and date-ordered cuts for legs; fixed thresholds on `xo` itself should not be used.
- The Python prototype was not run. Its self-test compares against the jq output and should be run before any use.
- About 140 cell-by-feature comparisons were made. Isolated results near |z| 2 to 3 are expected by chance and are reported as such.

## 15. Files

All under `research/claude_architect/reports/CLA-154_scripts/`; `README.md` there gives fields, the four build programs and the method for every table.

| File | Content |
|---|---|
| `pen.jsonl` | 600 games: every penalty with units, coincidental flag, ids; net chances and power-play seconds |
| `box.jsonl` | Skater ice time and box lines for the same games |
| `feat.jsonl` | 600 game rows and 21,599 skater-game rows with strictly earlier features and realised values |
| `legs154.jsonl` | 118,500 ladder legs joined to the features |
| `kl154.jsonl` | 2,136 real Kalshi NHL points legs with player id, game id, features and realised penalty fields |
| `legs_prod154.jsonl` | 101,187 production-probability rungs (from `CLA-150_scripts/legs150.jsonl`) joined to the features |
| `res_ladder.jsonl`, `res_prod.jsonl`, `res_kalshi.jsonl` | Raw output of the walk-forward tercile passes |
| `cla154_penalty_draw_shadow.py` | Prototype builder and shadow logger (not executed) |
