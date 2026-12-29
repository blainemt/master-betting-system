# CLA-339 — Leg-selection rules: team and player penalty-drawing rate (catalog NHL-06)

Claude Architect worker 3, December 27, 2026, 4:39–5:20 PM PT. Research, specification and prototype only. No bet was placed, no production file was edited, no database was opened, and no result of a game played on December 27 or later was read.

Markers: **[M]** measured in this brief, **[C]** carried from an earlier brief (cited), **[P]** proposal that needs Blaine's yes.

---

## 1. Summary

**The statistic does not move a leg.** Expected power-play chances, built only from earlier games, were tested on the NHL legs that are actually on today's tickets (team over 1.5 YES, team over 4.5 / 5.5 NO, spread NO, game winner, Over 9.5 NO). Against the DraftKings close on 317 games, no slope reaches |z| 1.4 and walk-forward Brier does not improve on any of the six leg types. On 122 real placed NHL game legs, the legs the flag called adverse hit 93.5% against an 84.4% ask, which is the wrong direction. Two earlier briefs found the same on player legs and tail totals (CLA-154, CLA-244).

**So the rule set is mostly about what the statistic must not do,** plus three things this work found that do matter:

1. **No NHL YES player prop can go on a Kalshi ticket.** Protected Picks are mandatory on YES player props, and the series table has 18 Protected series, all NBA or NFL. There is no NHL Protected series. Penalty drawing therefore cannot promote any NHL "protected star floor". **[M]**
2. **Same-game NHL leg pairs are not independent, and the sign depends on the pair.** Measured on 611 games this season and repeated on three earlier seasons: "team over 1.5 YES" with "opponent wins by 3+ NO" hits together 5.9 points more often than the product; both teams over 1.5 hit together 1.5 points less often; the two spread NO legs of one game 4.0 points less often. The rule set allows the first kind and lints the others. **[M]**
3. **Today one NHL leg carries 49% of the day's stake.** `KXNHLSPREAD-26DEC27OTTNYI-NYI3` NO is on 14 of 28 tickets, $39.30 of $80.88. A 25% per-leg cap would have moved $19.08 to other legs. This is a concentration finding, not a penalty finding, but the lint that produced it is part of the prototype. **[M]**

**Rules in one table** (full text in section 4):

| # | Rule | Status |
|---|---|---|
| E1 | NHL YES player props are ineligible for Kalshi tickets until an NHL Protected series exists | Follows from standing orders **[M]** |
| E2 | NHL player NO legs stay off tickets (standing order: no player NO ceiling traps) | Standing order |
| I1 | Penalty features set no inclusion threshold; `prob_adjustment = 0`; the leg probability stays the market mid | **[M]** |
| V1 | No penalty veto. Missing penalty data never blocks a leg | **[M]** |
| D1–D5 | Same-game pair lint: allow positive pairs, warn on negative and nested pairs, treat different games as independent | **[M]**, lint is **[P]** |
| X1–X3 | Exposure: one NHL leg at most 25% of a day's dollars, one NHL game at most 35% | **[P]** |
| S1 | At a cap, switch to another game or sport. Never a tighter rung of the same team | Standing order applied |
| DB1–DB4 | Dabble 16-leg slips: no penalty picks, no "enforcer" veto, first-unit teammates counted as one cluster | **[M]** / **[C]** |
| A1–A3 | Pre-bet audit prints only; post-mortem tags `PP_CHANCE_GAME`, `PP_STARVED_GAME`, `PP_EDGE_GAME`, `MISCONDUCT_EXIT` | **[P]** |

**Decisions for Blaine.**

- Adopt the pair lint (D1–D5) as a print-only pre-bet line? It needs no model and no penalty data.
- Adopt the exposure caps (X1–X3), or name different numbers? Today's tickets are already placed; nothing here changes them.
- Two forward tests are registered (section 8). I expect the first to be killed at 30 slates; the second needs a multi-season closing-line join that this runner could not do.

---

## 2. Scope, data and method

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Penalty drawing in this catalog row is a hockey statistic, so every measured rule is NHL. The other five sports get the neutral rule (section 4.11).

**Inputs.** All are JSON, JSONL or CSV files. Nothing was read from any SQLite database.

| Input | Rows | Use |
|---|---:|---|
| `CLA-244_scripts/stage_b_asof.jsonl` | 611 games, Sep 29–Dec 26 | As-of expected power-play chances per team, realised chances, scores |
| `data/raw/grading/espn_nhl_40189*.json` | 317 games, Oct 28–Dec 26 | DraftKings closing moneyline and total (all 317 priced) |
| `research/context/ref_history/nhl_games_refs_asof.csv` | 3,935 games, 2023-24 to 2025-26 | Official power-play opportunities and scores |
| `data/real_kalshi_combos.jsonl` | 290 NHL game-leg instances | Placed legs with ticket-time ask; 122 unique legs graded through Dec 26 |
| same file, slate Dec 27 | 28 tickets, 2,085 legs | Today's tickets, pre-bet fields only |
| `CLA-244_scripts/shadow_nhl06_2026-12-27.jsonl` | 7 game rows | Today's pre-game indices (state through Dec 26) |
| `research/discovery/gb145_rfq_experiments/series_table.json` | 12 NHL series, 18 Protected series | Eligibility |
| `CLA-244_scripts/stage_b_asof.jsonl`, skater rows | 14,454 skater-games with 10+ earlier games | Penalty-minute exit risk |

**Feature definitions.** These are the CLA-154 / CLA-244 definitions, unchanged **[C]**.

- **Power-play chance.** Penalties grouped by timestamp. Fights, misconducts and penalty shots weigh 0, a double minor weighs 2, and same-second penalties on both sides cancel. This matches the official opportunity count exactly on 806 of 838 team-games **[C]**.
- **Team rates.** `draw_t = (chances drawn in earlier games + 10·L) / (games + 10)`, `take_t` likewise for chances conceded. `L` is the league mean per team-game over earlier dates of the season.
- **Expected chances.** `xo_t = draw_t × take_opp / L`.
- **Index.** `xi_t = xo_t / L`. 1.00 is league average.
- **Edge.** `pp_edge_t = xi_t − xi_opp`.
- **Game index.** `game_idx = (xi_home + xi_away) / 2`.
- **Usable.** Both teams have 10 or more earlier games this season. Otherwise the flag is `UNKNOWN`.

**Flags.** The `xi` cuts are CLA-244's. The edge and game cuts were set in this brief before any outcome was read.

| Feature | LOW | HIGH | Share LOW / HIGH (four seasons) |
|---|---|---|---|
| `xi` | ≤ 0.92 | ≥ 1.08 | 24.0% / 23.7% |
| `pp_edge` | ≤ −0.15 | ≥ +0.15 | 13.1% / 13.1% |
| `game_idx` | ≤ 0.94 | ≥ 1.06 | 29% / 26% (317 games) |

Each leg class reads the flag in the direction the mechanism implies. A flag is `FAVOURABLE` when it should help the leg hit, `ADVERSE` when it should hurt, `NEUTRAL` in the middle:

| Leg class | Feature | Hypothesised adverse state |
|---|---|---|
| Team over 1.5 YES (team floor) | `xi` of the team | LOW: few power plays, fewer goals |
| Team over 4.5 / 5.5 NO (team ceiling) | `xi` of the team | HIGH |
| Spread NO ("team wins by 3+" NO) | `pp_edge` of the named team | HIGH |
| Game winner YES | `pp_edge` of the team | LOW |
| Over 9.5 NO | `game_idx` | HIGH |
| Total YES floors (Over 4.5 and similar) | `game_idx` | LOW |

**Method.**

- *Price-controlled test.* A logistic baseline on the closing no-vig moneyline log-odds and the closing total, fitted per leg type. Then a one-parameter slope on the penalty feature with the baseline as offset, standard error clustered by date. Walk-forward: three test blocks (Nov 15–28, Nov 29–Dec 11, Dec 12–26), each scored with a baseline and slope fitted on all earlier priced games.
- *Four-season test.* Same design with a baseline of as-of expected goals for and against (shrunk 10 games), because no closing line was readable for earlier seasons. Walk-forward by season.
- *Real legs.* Unique placed legs graded from final scores, residual = hit − ticket-time ask, clustered by date.
- *Pair dependence.* Outcome arithmetic only: joint hit rate minus the product of the two hit rates.

**What ran.** Every number came from single-line inline `jq` on real files. `python3` is refused in this runner, so the Python port in the scripts folder was not executed. Programs, extracts and result files are in `CLA-339_scripts/` (section 10).

**Looks taken.** About 83 slopes, cells and fold comparisons (section 3.10). Promotions: 0.

---

## 3. Evidence

### 3.1 Which legs the statistic can touch [M]

The series table lists 12 NHL series: `KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXNHLTEAMTOTAL`, `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST`, `KXNHLFIRSTGOAL`, `KXNHLF10G` and three first-period series. Its 18 Protected series are ten NBA and eight NFL series. None is NHL.

Today's 28 tickets hold 43 NHL leg instances, all game-level and all pre-game at ticket time:

| Leg | Class | Tickets | Dollars | Ask |
|---|---|---:|---:|---:|
| `KXNHLSPREAD-26DEC27OTTNYI-NYI3` NO | NY Islanders win by 3+ : NO | 14 | $39.30 | 0.90 |
| `KXNHLSPREAD-26DEC27DALMTL-MTL3` NO | Montreal win by 3+ : NO | 6 | $14.71 | 0.85 |
| `KXNHLSPREAD-26DEC27COLANA-ANA3` NO | Anaheim win by 3+ : NO | 5 | $12.31 | 0.87–0.88 |
| `KXNHLSPREAD-26DEC27EDMCBJ-CBJ3` NO | Columbus win by 3+ : NO | 5 | $12.31 | 0.89 |
| `KXNHLSPREAD-26DEC27BOSNJ-BOS3` NO | Boston win by 3+ : NO | 5 | $12.29 | 0.89 |
| `KXNHLTEAMTOTAL-26DEC27BOSNJ-NJ2` YES | New Jersey over 1.5 | 4 | $9.79 | 0.90 |
| `KXNHLTEAMTOTAL-26DEC27COLANA-COL2` YES | Colorado over 1.5 | 4 | $9.79 | 0.91 |

So the leg types that matter are the spread NO and the team-total floor. Sections 3.3 to 3.6 test those first.

### 3.2 How large can the effect be? [M] [C]

| Step | Number | Source |
|---|---|---|
| Expected against realised chances, correlation | 0.15 | CLA-154, CLA-244 **[C]** |
| Realised chances, HIGH flag minus LOW flag | 3.02 − 2.59 = 0.42 chances | 7,750 team-games, four seasons **[M]** |
| Team over 1.5 hit rate per realised chance | +1.5 points (79.3% at 0–2 chances, 83.9% at 4+) | same **[M]** |
| Team over 4.5 NO hit rate per realised chance | −2.4 points (81.8% to 74.5%) | same **[M]** |
| Goals per realised chance | +0.115 | same **[M]** |
| Realised chance edge, edge-HIGH minus edge-LOW | ±0.25 chances | same **[M]** |

Multiplying through: a pre-game HIGH-versus-LOW flag can move a team over 1.5 floor by about 0.6 points and a team over 4.5 NO by about 1.0 point. Anything larger in a cell is team strength or noise. A 90-cent leg has a standard deviation of 30 points, so resolving a 0.6-point gap at t = 3 needs about 45,000 legs per arm, and even the 1.3 points seen over four seasons (section 3.4) needs about 11,000.

### 3.3 Price-controlled test, 317 games [M]

634 team-games (317 for the game total). Baseline: DraftKings closing moneyline and total. Effect per SD is in points of hit rate at the mean.

| Leg type | Base rate | Feature (SD) | Slope z | Effect per SD | Walk-forward Brier, baseline | With feature | Difference (SE) |
|---|---:|---|---:|---:|---:|---:|---:|
| Team over 1.5 YES | 82.5% | `xi` (0.118) | +1.39 | +2.1 | 0.14518 | 0.14517 | −0.00001 (0.00147) |
| Team over 4.5 NO | 76.5% | `xi` | −0.91 | −1.9 | 0.16777 | 0.16765 | −0.00012 (0.00158) |
| Team over 5.5 NO | 89.7% | `xi` | −0.15 | −0.2 | 0.09859 | 0.09882 | +0.00023 (0.00034) |
| Team wins by 3+ : NO | 81.1% | `pp_edge` (0.143) | −0.79 | −1.4 | 0.14818 | 0.14997 | +0.00179 (0.00146) |
| Team wins YES | 50.0% | `pp_edge` | +0.76 | +2.5 | 0.23366 | 0.23334 | −0.00032 (0.00256) |
| Over 9.5 NO | 90.9% | `game_idx` (0.094) | +0.51 | +0.8 | 0.09390 | 0.09385 | −0.00005 (0.00010) |

Walk-forward test sets: 412 team-games (206 games). No Brier difference is as large as its standard error except the spread NO row, which is worse.

Flag cells, hit rate against the baseline's mean prediction (residual ± SE):

| Leg type | LOW | MID | HIGH |
|---|---|---|---|
| Team over 1.5 YES (`xi`) | 156: 77.6% vs 80.4% (−2.9 ± 3.2) | 329: 83.0% vs 83.0% | 149: 86.6% vs 83.5% (+3.1 ± 2.5) |
| Team over 4.5 NO (`xi`) | 156: 82.1% vs 80.0% (+2.0 ± 3.0) | 329: 75.7% vs 75.7% | 149: 72.5% vs 74.7% (−2.2 ± 4.1) |
| Team over 5.5 NO (`xi`) | 156: 90.4% vs 91.2% (−0.8 ± 2.1) | 329: 89.7% vs 89.4% | 149: 89.3% vs 89.1% (+0.2 ± 3.0) |
| Wins by 3+ : NO (`pp_edge`) | 109: 87.2% vs 85.0% (+2.1 ± 3.9) | 416: 80.8% vs 81.1% | 109: 76.1% vs 76.9% (−0.8 ± 4.0) |
| Over 9.5 NO (`game_idx`) | 92: 88.0% vs 90.9% (−2.8 ± 3.1) | 141: 92.2% vs 90.9% | 84: 91.7% vs 90.8% (+0.9 ± 3.2) |

The team-total rows point the way the mechanism says, at four to nine times the size it allows (section 3.2), and each cell is within about one standard error of zero. The Over 9.5 row points the wrong way.

### 3.4 Four-season test against a goal-rate baseline [M]

7,750 team-games with 10+ earlier games for both teams (2023-24: 2,292; 2024-25: 2,286; 2025-26: 2,288; 2026-27 to Dec 26: 884). There is no market price in this table. The baseline is as-of goals for and against, which is a weaker measure of team strength than a closing line.

| Leg type | Base rate | Slope z | Effect per SD | LOW residual | HIGH residual | Walk-forward Brier difference (SE), 5,458 test rows | Slope z by season |
|---|---:|---:|---:|---:|---:|---:|---|
| Team over 1.5 YES | 80.6% | +0.98 | +0.4 | −0.6 ± 0.9 | +0.7 ± 0.8 | +0.00004 (0.00006) | +0.9, −0.4, +0.6, +1.2 |
| Team over 4.5 NO | 79.2% | −1.99 | −0.9 | +1.3 ± 0.8 | −1.1 ± 0.9 | −0.00006 (0.00011) | −1.2, −1.1, −1.0, −0.6 |
| Team wins by 3+ : NO | 79.8% | −0.98 | −0.5 | +1.1 ± 1.2 | −0.3 ± 1.3 | −0.00002 (0.00002) | 0.0, −0.4, −0.7, −1.1 |
| Team wins YES | 50.0% | +2.87 | +2.4 | −4.4 ± 1.6 | +4.4 ± 1.6 | −0.00053 (0.00038) | +1.2, +1.3, +2.2, +0.5 |

What this adds:

- **Team over 1.5.** The 6-point HIGH-minus-LOW gap of section 3.3 shrinks to 1.3 points (± 1.2) on twelve times the sample. That is about twice the mechanism bound and not significant.
- **Team over 4.5 NO.** The sign is the same in all four seasons and the pooled slope is z −2.0, worth about 1 point each side. Walk-forward Brier gain is half its standard error. It is the right size for the mechanism. It has not been tested against a price.
- **Game winner.** The penalty edge predicts winning beyond goal rates (z +2.9, about 4 points each side for the 13% of team-games at either extreme). Teams that draw more penalties than they take have the puck more, so this is a team-strength reading that a 10-game goal rate misses. Against the closing line the point estimate is the same (+2.5 points per SD) with a standard error of 3.3, so the 317 priced games cannot say whether the market already has it. That needs about 4,700 priced games (section 8, FT-2).

### 3.5 Real placed legs against the ask [M]

122 unique NHL game legs from placed tickets, eight slate dates, Dec 8–26, graded from final scores. Overall: hit 83.6%, mean ask 83.8% (−0.2 ± 2.6), Brier at the ask 0.1272.

| Flag | Legs | Hit | Mean ask | Hit − ask (SE) | At ask ≥ 85c: legs, hit, ask |
|---|---:|---:|---:|---:|---|
| ADVERSE | 31 | 93.5% | 84.4% | +9.2 (4.1) | 17, 100%, 89.9% |
| NEUTRAL | 55 | 78.2% | 84.4% | −6.2 (6.7) | 30, 86.7%, 91.3% |
| FAVOURABLE | 36 | 83.3% | 82.3% | +1.0 (3.4) | 15, 93.3%, 90.7% |

Signed slope against the ask: −0.14 per SD (SE 0.21), z −0.7. The sign is opposite to the hypothesis. A veto on ADVERSE legs would have removed 31 legs that lost twice.

By class: spread NO 43 legs, 76.7% against 82.9%; Over NO 39 legs, 92.3% against 86.4%; total YES floors 17 legs, 88.2% against 83.8%; game winner YES 9 legs, 66.7% against 76.9%; team-total YES 6 legs, 83.3% against 85.8%; team-total NO 4 legs, 75% against 83.3%; game NO 4 legs, 4 hits.

December 26, the most recent graded day (31 legs): hit 83.9%, ask 83.6%. ADVERSE 11 legs 90.9% against 84.5%; FAVOURABLE 8 legs 87.5% against 82.0%; NEUTRAL 12 legs 75.0% against 83.8%. This is not a registered forward test, because the edge and game cuts were set today.

Caveat: 240 of the 290 leg instances carry no `phase` field, so some of these legs may have been bought in play. The ask is the ticket-time ask.

### 3.6 Same-game dependence between NHL game legs [M]

Outcomes only, no features. 611 games of 2026-27 (1,222 team rows), then the same table on 3,935 games of 2023-24 to 2025-26 as an out-of-sample check. "Gap" is the joint hit rate minus the product of the two hit rates, in points.

Hit rates this season: team over 1.5 82.2%, team over 5.5 NO 90.2%, team over 4.5 NO 77.4%, wins-by-3+ NO 80.1%, Over 9.5 NO 92.1%.

| Pair in one game | Joint | Product | Gap 2026-27 | Gap, three earlier seasons | By season | Class |
|---|---:|---:|---:|---:|---|---|
| Team A over 1.5 YES + team B wins by 3+ : NO | 71.8% | 65.9% | **+5.9** | +6.9 | +6.9, +7.1, +6.6 | POS |
| Team over 5.5 NO + Over 9.5 NO | 86.6% | 83.1% | +3.5 | +3.2 | +3.3, +3.2, +3.1 | POS (near-duplicate) |
| Wins by 3+ : NO + Over 9.5 NO | 74.4% | 73.8% | +0.6 | +0.3 | +0.4, +0.2, +0.4 | NEUTRAL |
| Team A over 1.5 YES + team B over 5.5 NO | 74.0% | 74.2% | −0.2 | −0.5 | −0.5, −0.4, −0.5 | NEUTRAL |
| Team A over 1.5 YES + Over 9.5 NO | 74.4% | 75.8% | −1.4 | −1.4 | −1.4, −1.5, −1.2 | NEG |
| Both teams over 1.5 YES | 66.1% | 67.6% | −1.5 | −2.5 | −2.5, −2.8, −2.2 | NEG |
| Team A over 1.5 YES + team A over 5.5 NO | 72.4% | 74.2% | −1.7 | −1.8 | −1.8, −1.9, −1.7 | NEG |
| Team A over 1.5 YES + team A wins by 3+ : NO | 62.4% | 65.9% | −3.5 | −3.9 | −4.0, −4.1, −3.7 | NEG |
| Both teams' wins-by-3+ : NO | 60.2% | 64.2% | **−4.0** | −4.1 | −4.3, −4.0, −3.9 | NEG |
| Team A wins YES + team A over 1.5 YES | 49.2% | 41.1% | +8.1 | +9.1 | +9.0, +9.5, +8.7 | POS |
| Team A wins YES + team B wins by 3+ : NO | 50.0% | 40.1% | +9.9 | — | — | NESTED (A winning already implies it) |

Every sign repeats in every season. These are properties of hockey scores, not of penalties.

How power-play chances feed this (realised values, 611 games):

| Total chances in the game | Games | Over 9.5 NO hits | Mean total goals | Both teams over 1.5 | Either side wins by 3+ |
|---|---:|---:|---:|---:|---:|
| 0–4 | 171 | 95.3% | 5.89 | 59.1% | 40.4% |
| 5–6 | 219 | 93.6% | 6.27 | 66.7% | 35.6% |
| 7 or more | 221 | 88.2% | 6.77 | 71.0% | 43.4% |

A whistle-heavy game lifts every scoring leg in that game together. It does nothing to another game. So NHL legs from different games can be treated as independent for this statistic, which agrees with the cross-game result of CLA-087 **[C]**.

### 3.7 Post-mortem states [M] [C]

Realised own-team chances, 1,222 team-games this season:

| Own-team chances | Team-games | Team over 1.5 | Team over 4.5 NO | Team over 5.5 NO | Opponent wins by 3+ : NO | Team wins |
|---|---:|---:|---:|---:|---:|---:|
| 0–2 | 494 | 78.5% | 81.0% | 93.5% | 77.7% | 46.6% |
| 3 | 331 | 81.3% | 77.9% | 89.1% | 81.3% | 52.6% |
| 4 or more | 397 | 87.7% | 72.5% | 86.9% | 82.1% | 52.1% |

On the 122 real legs, 20 missed. Six carry a power-play tag under the rules of section 4.10: 3 of 10 missed spread NO legs (`PP_EDGE_GAME`), the 1 missed team floor and both missed total YES floors (`PP_STARVED_GAME`). None of the 3 missed Over NO legs came in a game with 7+ chances.

Player legs **[C]** (CLA-154 section 9): NO points legs at 90c+ hit 95.7% with 0–2 own-team chances, 90.5% with 3 and 86.0% with 4+, against a 92.5c ask. One realised chance costs such a leg 2.3 points.

These tables describe what happened. They are bad-luck labels. None is forecastable enough to act on before the game (section 3.2).

### 3.8 Skater exit risk and Dabble legs [M] [C]

14,454 skater-games with 10+ earlier games:

| Penalty minutes in the game | Skater-games | Ice time vs own average | 1+ SOG | 2+ SOG | 1+ point |
|---|---:|---:|---:|---:|---:|
| 0 | 11,970 | 101% | 74.5% | 44.4% | 37.3% |
| 2–3 | 1,976 | 100% | 73.4% | 43.2% | 37.1% |
| 4–9 | 415 | 95% | 66.3% | 36.4% | 30.1% |
| 10 or more | 93 | 87% | 51.6% | 34.4% | 25.8% |

A 10-minute game happens in 0.64% of skater-games. By pre-game take rate it runs from 0.35% in the bottom fifth to 1.24% in the top tenth. Ice time is flat across take-rate groups (ratio 1.01 to 1.00). The top tenth's lower 1+ SOG rate (70.7% against 77.2%) goes with lower average ice time (16.0 against 17.4 minutes), which the line already reflects.

Rough cost to a 90% floor, using the 1+ SOG drop as the guide: 0.64% × 0.90 × (1 − 51.6/74.5) = 0.18 points. For a top-tenth penalty taker, 0.34 points. A veto buys 0.16 points per leg. One minor penalty (2–3 minutes) costs nothing measurable.

Dabble **[C]** (CLA-154 section 8): 270 walk-forward graded NHL legs against a sharp anchor with Brier 0.204. The four penalty features changed Brier by −0.0015 (SE 0.0021), +0.0012, +0.0010 and +0.0026. None ranks one Dabble leg above another.

### 3.9 Results carried from the two earlier briefs [C]

| Use | Result | Source |
|---|---|---|
| NO points legs, `PP_CHANCES_HIGH` flag | Gap −1.5 points (SE 3.0) on 15 dates; +8.8 on its forward day, the wrong sign | CLA-244 section 6.4 |
| Over 9.5 by expected-chance third, 3,241 games | 6.3% / 8.1% / 7.4%; Brier worse on five of five targets | CLA-154 section 5.1 |
| Skater ladders against two model baselines | 56 walk-forward cells, no repeatable gain | CLA-154 section 6 |
| Same-team NO 2+ points pairs | Residual correlation 0.155 (13 dates) and 0.090 (Dec 26); opposing teams 0.00 and −0.03 | CLA-154 section 10, CLA-244 section 6.6 |
| Player draw / take probability | Calibrated (12.6% predicted, 12.3% realised) but no market prices the event | CLA-244 section 6.3 |

### 3.10 Ledger of looks in this brief

| Pass | Looks | Beyond \|z\| 2 |
|---|---:|---|
| Price-controlled, 317 games: 6 slopes, 6 fold sets, 18 cells | 30 | None |
| Four seasons: 4 slopes, 4 fold sets, 16 season slopes, 12 cells | 36 | Game-winner slope +2.9 and its two mirrored cells; one season slope +2.2; team over 4.5 NO at −1.99 |
| Real legs: 1 slope, 6 flag cells, 7 class rows | 14 | ADVERSE cell +2.2, opposite to the hypothesis |
| Dec 26 cells | 3 | None |
| **Total** | **83** | About 4 expected by chance |

Rule-set versions tested: 1 (`cla339.v1`). Forward tests registered: 2. Promotions: 0. The Dec 27 onward holdout was not opened.

---

## 4. Rule set `cla339.v1`

### 4.1 What the statistic may and may not do

It may: label legs in the shadow log, feed the post-mortem tags, and supply the game key that the pair and exposure lints group on.

It may not: change a leg probability, admit a leg, veto a leg, change a stake, or change a multiplier. `prob_adjustment` is 0 and `action` is `LOG_ONLY` on every row.

### 4.2 Eligibility

- **E1. NHL YES player props are ineligible on Kalshi.** Every YES player prop must be a Protected market, and no NHL Protected series exists. Lint label `BLOCK_NO_PROT_SERIES`. The check passes automatically if a series whose name contains `PROT` appears. Consequence: there is no NHL protected star floor to select, with or without penalty data.
- **E2. NHL player NO legs stay off tickets.** Standing order: no player NO ceiling traps. Lint label `BLOCK_PLAYER_NO_CEILING`. If Blaine reopens them, the cap is one NO skater leg per team per ticket (same-team correlation 0.09–0.155 **[C]**), and the `PP_CHANCES_HIGH` flag stays log-only.
- **E3. Eligible NHL legs** are game-level: game winner YES, spread NO, Over NO, total YES floors, team-total YES floors and team-total NO ceilings, each subject to the price floor Blaine sets for the ticket (85% or 90%).

### 4.3 Inclusion thresholds

- **I1.** Penalty features set no threshold. A leg qualifies on its market probability alone: mid at or above the requested floor, quote under 5c wide, bid present. This is the standing anchor from earlier calibration work; nothing here beats it.
- **I2.** Both teams need 10 earlier games for a flag to be written. This is a data-quality rule for the log, not an inclusion rule.
- **I3. Shadow tiebreak (log only).** When two eligible legs of the same class and the same mid (within 1c) compete for one slot, the log records which one the signed index `tiebreak_s` would pick. The builder does not act on it.

### 4.4 Vetoes

- **V1.** No veto from any penalty flag. Evidence: sections 3.3 to 3.5.
- **V2.** Fail open. A missing game row, an unusable index or a stale state writes `UNKNOWN` and never blocks a leg. This is deliberately the opposite of the referee check in the booster builder, which fails closed.
- **V3.** No team-penalty term is added beside the existing referee veto in `tail_total_boosters.py` **[C]**.

### 4.5 Independence requirements

Applied per ticket to NHL legs that share a game key. Gaps are from section 3.6.

- **D1. Allowed pair (POS).** Team A over 1.5 YES with team B wins-by-3+ NO (+5.9). At most one such pair per game per ticket.
- **D2. Warn (NEG).** Both teams over 1.5 YES (−1.5); team over 1.5 YES with Over 9.5 NO (−1.4); team over 1.5 YES with the same team's wins-by-3+ NO (−3.5) or the same team's over 5.5 NO (−1.7); both teams' wins-by-3+ NO (−4.0). The ticket's true hit rate is below the product of its asks by the gap. Drop one leg of the pair and take a leg from another game.
- **D3. Warn (NESTED).** Two rungs of one market for one team, or game winner YES for A with wins-by-3+ NO for B. The second leg adds no independent event. Team over 5.5 NO with Over 9.5 NO (+3.5, correlation 0.44) is nearly the same bet: count it as one booster, not two.
- **D4. Game stack.** Three or more NHL legs from one game on one ticket is a warning regardless of pair class.
- **D5. Different games are independent** for this statistic. No cross-game haircut.

The gaps were measured at rung 2 for team floors, rung 6 for team ceilings, rung 3 for spreads and rung 10 for totals. On other rungs of those classes the lint keeps the class sign, prints no gap and writes `rungs_measured: false`. Team-total YES at rung 3 or higher and team-total NO at rung 4 or lower are separate classes with no measured pairs.

### 4.6 Exposure caps in dollars [P]

Let `D` be the total stake of the slate's tickets.

- **X1. Leg cap.** One NHL leg (ticker and side) may sit on tickets worth at most 25% of `D`.
- **X2. Game cap.** All tickets holding any leg of one NHL game may total at most 35% of `D`.
- **X3. Class note.** The caps count dollars at stake, not dollars at risk from that leg alone. They do not change the expected loss. They remove the case where one puck-line result ends half the day's tickets (section 5.2).

The 25% and 35% figures are proposals. They are not fitted to anything.

### 4.7 Switching at a cap

- **S1.** When a leg or game is at its cap, the next ticket takes a leg from a different game, or a different sport, at or above the ticket's probability floor. It never takes a tighter rung of the same team (for example `NYI2` NO in place of `NYI3` NO). If no replacement at the floor exists, the ticket carries one leg fewer. The cap never lowers the floor.

### 4.8 By product

**Kalshi protected combos (100x, 250x, 500x, 1000x).** The same rules at every multiplier. Higher rungs carry more legs (today 38 to 124), so they are more likely to hold two legs of one game; D1–D4 matter most on the 500x and 1000x tickets. Protected Picks stay on. No NHL YES player prop on any rung (E1).

**Dabble slips, always exactly 16 legs.**

- **DB1.** Penalty features change no pick (section 3.8).
- **DB2.** No veto for penalty-prone skaters. The exit risk is worth 0.2 to 0.3 points per floor.
- **DB3 [P].** At most two skaters from one team's first power-play unit on points, assists or goals legs in one slip, and count them as one cluster when estimating expected misses. Their legs rise and fall with the team's power-play chances (first-unit points 1+: 45.1% with 0–1 chances, 65.5% with 4–5 **[C]**). Shots-on-goal legs need no same-team cap from this statistic (CLA-334 **[C]**).
- **DB4.** On NHL slates wait for the 2:30 PM PT goalie and injury report as now. The penalty feed uses only earlier dates and adds no timing step.

### 4.9 Combo multiplier efficiency

No leg probability changes, so no multiplier changes. The pair table is the only efficiency content: a NEG pair gives up 1.4 to 4.0 points of true hit rate for the same quoted multiplier, and a NESTED pair adds a leg that cannot fail on its own. Whether a POS pair is paid in full depends on the quote; earlier work found same-game legs cost price rather than accuracy (CLA-268 **[C]**), so D1 is "allowed", not "preferred".

### 4.10 Pre-bet audit and post-mortem

- **A1. Pre-bet (print only).** One line per NHL leg: class, rung, `xi`, `pp_edge`, `game_idx`, flag, eligibility. One line per ticket: pair classes, lint `OK` or `WARN`. One line per leg and game: tickets, dollars, share of `D`, cap flag. No line blocks placement.
- **A2. Post-mortem tags (realised values).**

| Tag | Applies to a missed… | Condition |
|---|---|---|
| `PP_STARVED_GAME` | Team over 1.5 YES; total YES floor | Own-team chances ≤ 2; game chances ≤ 4 |
| `PP_CHANCE_GAME` | Team-total NO ceiling; Over NO; player NO ceiling | Own-team chances ≥ 4; game chances ≥ 7 |
| `PP_EDGE_GAME` | Spread NO | Winning team's chances minus the loser's ≥ 2 |
| `MISCONDUCT_EXIT` | Skater floor (Dabble) | Skater logged 10+ penalty minutes |

- **A3.** A tag is a description. It is never a reason to change a model or a rule.

### 4.11 The other five sports

NBA, NFL, NCAAB, NCAAF and MLB legs get no label, no lint and no adjustment from this rule set. The foul-drawing analogues have their own briefs (CLA-331 foul trouble, CLA-332 free-throw drawing, CLA-333 referee crews).

---

## 5. Worked examples

December 27 examples use only pre-game information: the state through Dec 26 and the tickets' own pre-bet fields.

### 5.1 Today's seven NHL legs, labelled [M]

| Leg | Class | `xi` team | `xi` opp | `pp_edge` | Flag | Action |
|---|---|---:|---:|---:|---|---|
| `BOS3` NO (BOS at NJ) | Spread NO | 0.879 | 1.155 | −0.276 | FAVOURABLE | Log only |
| `ANA3` NO (COL at ANA) | Spread NO | 0.988 | 1.151 | −0.163 | FAVOURABLE | Log only |
| `NYI3` NO (OTT at NYI) | Spread NO | 0.965 | 1.076 | −0.111 | NEUTRAL | Log only |
| `CBJ3` NO (EDM at CBJ) | Spread NO | 0.863 | 0.942 | −0.078 | NEUTRAL | Log only |
| `MTL3` NO (DAL at MTL) | Spread NO | 1.047 | 1.026 | +0.021 | NEUTRAL | Log only |
| `NJ2` YES (BOS at NJ) | Team floor | 1.155 | 0.879 | +0.276 | FAVOURABLE | Log only |
| `COL2` YES (COL at ANA) | Team floor | 1.151 | 0.988 | +0.163 | FAVOURABLE | Log only |

No leg is ADVERSE. No ticket holds two legs of one game, so all 18 NHL-bearing tickets lint `OK`. Nothing would have been blocked or changed. Reading: the flags are a log entry; the evidence says not to act on them in either direction.

### 5.2 Concentration on one leg [M]

| | Tickets | Dollars | Share of $80.88 |
|---|---:|---:|---:|
| `NYI3` NO | 14 of 28 | $39.30 | 48.6% → `LEG_SHARE_OVER_CAP` |
| Game OTT at NYI | 14 | $39.30 | 48.6% → `GAME_SHARE_OVER_CAP` |
| Game BOS at NJ (`BOS3` NO, `NJ2` YES on different tickets) | 9 | $22.09 | 27.3% |
| Game COL at ANA | 9 | $22.10 | 27.3% |
| Game DAL at MTL | 6 | $14.71 | 18.2% |
| Game EDM at CBJ | 5 | $12.31 | 15.2% |

At a 90c ask, the leg fails about one time in ten, and when it does $39.30 of stake is gone on one result. Spread over three independent 90c legs of $13.10 each, the expected stake lost to those legs is the same $3.93, but the chance that all $39.30 goes at once falls from 10% to 0.1%. The chance that at least one third goes rises to 27.1%. The cap trades one large event for several small ones.

### 5.3 Cap and switch, in dollars [P]

Leg cap: 25% × $80.88 = $20.22. Game cap: 35% × $80.88 = $28.31. `NYI3` NO is $19.08 over.

Replay of what the lint would have asked for at build time:

| Ticket | Stake | `NYI3` NO replaced by | Check |
|---|---:|---|---|
| `D27_PROT_C90_100X` | $3.48 | `COL2` YES at 0.91 | Leg $9.79 → $13.27; game COL at ANA $22.10 → $25.58, under $28.31 |
| `D27_PROT_C90_250X` | $3.45 | `NJ2` YES at 0.90 | Leg $9.79 → $13.24; game BOS at NJ $22.09 → $25.54 |
| `D27_PROT_C90_50X`, `_500X`, `_1000X` | $3.49, $3.40, $3.39 | A non-NHL leg at 90c+ | The other NHL legs are priced 0.85–0.89, below these tickets' 90% floor |
| `D27_PM_PROT_1000X` | $2.38 | A non-NHL leg at 90c+ | It already holds `COL2` and `NJ2` |

`NYI3` NO falls to $39.30 − $17.20 − $2.38 = $19.72, under $20.22. Not used: `NYI2` NO, the tighter rung of the same team; and a second ticket on `COL2` or `NJ2`, which would push those games past $28.31. The game cap, not the leg cap, is what stops the NHL block from absorbing the overflow, so most of it moves to another sport.

### 5.4 Pair lint, three constructed tickets

| Ticket holds | Pair class | Gap | Lint |
|---|---|---:|---|
| `NJ2` YES + `BOS3` NO | POS (team floor + opponent spread NO) | +5.9 | `OK` |
| `NJ2` YES + `BOS2` YES (both teams over 1.5) | NEG | −1.5 | `WARN`: drop one, take a floor from another game |
| `BOS3` NO + `NJ3` NO | NEG (both spread NO) | −4.0 | `WARN`: at illustrative asks of 0.89 and 0.90 the product is 80.1%; the joint rate is about 4 points lower |
| `NJ` game YES + `BOS3` NO | NESTED | — | `WARN`: the spread leg cannot fail if the winner leg hits |

### 5.5 A blocked leg

A candidate `KXNHLPTS-…-1` YES ("1+ points") for a first-unit star on a HIGH-flag team is the classic "protected star floor". It is labelled `BLOCK_NO_PROT_SERIES` and never reaches a ticket, whatever its price or flag. The NO side of the same market is labelled `BLOCK_PLAYER_NO_CEILING`.

### 5.6 The NHL block of a 16-leg Dabble slip

Suppose the slip has five NHL skater legs: three shots-on-goal legs and two points legs, both points legs on first-unit teammates. DB3 counts the two points legs as one cluster in the miss estimate and allows both. A third first-unit teammate on a points leg would be replaced by a skater from another team. No leg is added or removed because of a team's or player's penalty rate, and a skater in the top tenth of penalty takers is not excluded (0.34 points of floor risk).

### 5.7 Post-mortem, December 26 [M]

Utah at Los Angeles ended 0–4. Los Angeles had 3 power-play chances, Utah 1. Four placed legs missed in that one game:

| Leg | Ask | Tag |
|---|---:|---|
| `LA3` NO (LA wins by 3+) | 0.84 | `PP_EDGE_GAME` |
| `LA2` NO (LA wins by 2+) | 0.61 | `PP_EDGE_GAME` |
| `UTA2` YES (Utah over 1.5) | 0.85 | `PP_STARVED_GAME` |
| `LA4` NO (LA over 3.5) | 0.71 | none (3 chances, under the 4 needed) |

Two things to read from it. Three of the four misses are one event (a shutout by three or more), which is what D2 and X2 are for. And the pre-game flags mostly did not see it: `UTA2` YES and both spread legs were NEUTRAL. Only `LA4` NO carried an ADVERSE flag.

---

## 6. Prototype

### 6.1 What ran

| Piece | Status |
|---|---|
| `stage_r_rules.jq` (rule and lint stage, first version) | Ran inline on today's 7 game rows and 28 tickets; output `shadow_cla339_2026-12-27.jsonl` (7 leg rows, 18 ticket rows, 5 game-exposure rows, 1 summary) |
| `stage_r_rules_fixed.jq` (corrected stage, the reference) | Ran inline on the fixtures and on today's inputs; output `shadow_cla339_2026-12-27_fixed.jsonl` |
| Analysis passes P1–P8 | Ran inline; result files `res_P*.json(l)`. P3 and P8 were re-run from the saved bodies and matched byte for byte; the other saved bodies were not re-run |
| Fixtures | `tests/`: 3 game rows, 3 ticket files, stage outputs for both versions |
| `cla339_penalty_draw_leg_rules.py` and its test file | Written as a port; **not executed** (`python3` is refused in this runner) |

The stage reads two inputs: the NHL-06 game rows of the CLA-244 feed (`row_type: "game"`), and tickets or candidate lists as `{tag, stake, tm, legs: [{ticker, side, ask, bid}]}`.

### 6.2 Logic

```
for each leg:
    parse ticker -> series, game_key, team, rung
    if not NHL: skip
    class = TEAM_FLOOR_YES (YES, rung <= 2) | TEAM_TAIL_YES (YES, rung >= 3)
          | TEAM_CEILING_NO (NO, rung >= 5) | TEAM_LOW_NO (NO, rung <= 4)
          | SPREAD_NO | SPREAD_YES | TOTAL_NO | TOTAL_YES
          | GAME_YES | GAME_NO | PLAYER_YES | PLAYER_NO | OTHER
    eligibility = UNCLASSIFIED_SERIES     if OTHER
                  BLOCK_NO_PROT_SERIES    if PLAYER_YES and series has no "PROT"
                  BLOCK_PLAYER_NO_CEILING if PLAYER_NO
                  ELIGIBLE                otherwise
    game = games[game_key]                       # missing -> flags UNKNOWN, never a block
    usable = both teams have 10+ earlier games
    feature, cuts = xi (0.92, 1.08)       for TEAM_* and PLAYER_*
                    pp_edge (-0.15, 0.15) for SPREAD_* and GAME_*
                    game_idx (0.94, 1.06) for TOTAL_*
    raw = LOW | MID | HIGH | UNKNOWN
    pp_flag = NEUTRAL if MID; FAVOURABLE if (raw is HIGH) == (side is YES); else ADVERSE
    tiebreak_s = sign(side) * (feature - centre) / sd        # sd 0.118, 0.143, 0.094
    prob_adjustment = 0; action = LOG_ONLY

for each ticket:
    for each pair of NHL legs with the same game_key:
        key = sorted(class_a, class_b) + (same team ? ":S" : ":D")
        pair_class, gap = PAIR_TABLE.get(key, ("UNMEASURED", null))
        gap = null unless both legs sit on a measured rung
    lint = WARN if any blocked or unclassified leg, NEG / NESTED / CONTRADICTORY pair,
                   duplicate leg, or 3+ legs of one game; else OK

for the slate:
    D = sum of ticket stakes
    per leg:  dollars = sum of stakes of tickets holding it; LEG_SHARE_OVER_CAP if dollars/D > 0.25
    per game: dollars = sum of stakes of tickets holding any leg of it; GAME_SHARE_OVER_CAP if > 0.35
```

### 6.3 Defects found in the first stage, and the corrected stage

A packaging pass built constructed fixtures (three games; tickets covering each pair class, blocked legs, unknown games, null and zero stakes, duplicate legs, odd rungs) and read the first stage against them. It found 13 behaviours worth fixing. The corrected stage is `stage_r_rules_fixed.jq`, schema version `v1.1`.

| # | First stage | Evidence | Corrected stage |
|---|---|---|---|
| 1 | Team-total class ignored the rung: "over 4.5 YES" was called a floor and "over 1.5 NO" a ceiling, so the pair table gave them measured gaps and a false NEG | Fixture ticket T06 | New classes `TEAM_TAIL_YES` (YES, rung 3+) and `TEAM_LOW_NO` (NO, rung 4 or lower); their pairs are `UNMEASURED` |
| 2 | A measured gap was printed for pairs at unmeasured rungs | T06 | `joint_gap_pp` is null when `rungs_measured` is false |
| 3 | Unknown NHL series (first goal, first period) passed as `ELIGIBLE` | T11 | `UNCLASSIFIED_SERIES`, lint `WARN` |
| 4 | A missing or upper-case `side` was mis-classified | Edge tickets E01, E02 | Defaults to yes; lower-cased |
| 5 | The same leg twice on one ticket was counted twice and paired with itself | E03 | De-duplicated; `duplicate_legs` count; `WARN` |
| 6 | A slate with zero total stake aborted (division by zero) | Probe | Shares are null and no cap flag is raised. I re-ran the corrected stage on the zero-stake fixture: six rows, no error |
| 7 | An input with no tickets aborted | Probe | Guarded; checked by reading only, not run |
| 8 | Both teams to win on one ticket passed | E05 | `CONTRADICTORY`, `WARN` |
| 9 | The `side_ask` field name was ignored | E04 | Read as the ask |
| 10 | A null stake was silently counted as $0 | T08 | `stake_missing` on the ticket; count on the summary |
| 11 | `tiebreak_s` could print `-0` | T06 | Prints 0 |
| 12 | A non-numeric rung would abort | Reading only | Guarded |
| 13 | Two legs with no game key would be paired | Reading only | Guarded |

On today's real inputs the corrected stage writes the same 31 rows as the first stage once the version string and the four added fields are dropped (compared byte for byte). Every number in sections 3.1 and 5 stands.

### 6.4 Known gaps

- The stage labels and lints. It does not choose replacement legs; section 5.3 was worked by hand.
- The pair table covers game-level classes at four rungs. Other rungs keep the sign and are marked unmeasured.
- The feed's state must be rebuilt each morning from the previous day's penalties (CLA-244 stages A2 and B). This brief did not do that for December 28, because it would mean reading December 27 results.

---

## 7. Shadow-output schema `cla339.nhl06_rules.v1.1`

One JSONL file per slate, four row types. Every row has `schema_version`, `row_type`, `slate_date`. Version `v1.1` (the corrected stage) adds `stake_missing`, `duplicate_legs` and `contradictory_pairs` to ticket rows and `stake_missing_tickets` to the summary; everything else is as in `v1`.

| Row type | Fields |
|---|---|
| `leg` | `leg` (ticker:side), `ticker`, `side`, `series`, `leg_class`, `rung`, `team`, `game_key`, `game_known`, `eligibility`, `xi_team`, `xi_opp`, `pp_edge`, `game_idx`, `pp_raw`, `pp_flag`, `tiebreak_s`, `prob_adjustment` (always 0), `action` (always `LOG_ONLY`), `tickets`, `dollars`, `share_of_day`, `ask_min`, `ask_max`, `cap_flag`, `over_cap_dollars` |
| `ticket` | `tag`, `stake`, `target_multiple`, `n_legs`, `n_nhl_legs`, `nhl_legs`, `blocked_legs`, `same_game_pairs` (each: `a`, `b`, `pair_class`, `joint_gap_pp`, `rungs_measured`), `neg_pairs`, `nested_pairs`, `game_stack`, `adverse_legs`, `lint`, `action`, `stake_change_usd` (always 0) |
| `game_exposure` | `game_key`, `tickets`, `dollars`, `share_of_day`, `cap_flag` |
| `summary` | `tickets`, `day_dollars`, `nhl_tickets`, `leg_cap_share`, `game_cap_share`, `leg_cap_dollars`, `game_cap_dollars` |

After grading, the post-mortem adds to each `leg` row: `result`, `own_chances`, `opp_chances`, `game_chances`, `pm_tag`.

Example leg row from today's file:

```json
{"schema_version":"cla339.nhl06_rules.v1.1","row_type":"leg","slate_date":"2026-12-27",
 "leg":"KXNHLSPREAD-26DEC27OTTNYI-NYI3:no","leg_class":"SPREAD_NO","rung":3,"team":"NYI",
 "eligibility":"ELIGIBLE","xi_team":0.965,"xi_opp":1.0758,"pp_edge":-0.1108,"game_idx":1.0204,
 "pp_flag":"NEUTRAL","tiebreak_s":0.7748,"prob_adjustment":0,"action":"LOG_ONLY",
 "tickets":14,"dollars":39.3,"share_of_day":0.486,"cap_flag":"LEG_SHARE_OVER_CAP","over_cap_dollars":19.08}
```

---

## 8. Promotion criteria

Standing rules apply to everything below: Blaine sees it and says yes first; single-contract paper test before any ticket use; forward t-statistic of 3.0 or more; every version counted; the holdout of games from December 27 onward stays untouched until a registered test reads it.

**FT-1, team-floor flag (registered today, starts with the Dec 28 slate).**
Population: `KXNHLTEAMTOTAL` over 1.5 YES legs with a pre-game mid of 0.85 or more and a quote under 5c wide. Statistic: (hit − mid) on FAVOURABLE legs minus (hit − mid) on ADVERSE legs, clustered by game.

| # | Criterion |
|---|---|
| 1 | 60 slates and 300 legs in each arm |
| 2 | Gap of +3.0 points or more with t ≥ 3.0 |
| 3 | Same sign in each third of the slates |
| 4 | Mid plus a flag offset beats the mid on walk-forward Brier, z ≤ −2 |
| 5 | Blaine's approval; use limited to the I3 tiebreak, never a stake or probability change |

Kill at 30 slates if the gap is under +1.0 or t is under 1. The mechanism allows about 0.6 points (section 3.2), so I expect the kill.

**FT-2, penalty edge on the game winner.**
Needs NHL closing moneylines for 2023-24 to 2025-26 joined to `g4.jsonl` (a job for a worker with Python and the odds archive). Criteria: slope on `pp_edge` with the close as offset at z ≥ 3.0 on the pooled priced games (at the size seen here that takes about 4,700 games: the three past seasons plus this one into spring 2027); positive in every season; walk-forward Brier better than the close at z ≤ −2. If it fails any of these the lead is closed. If it passes, the use is narrow: which side a game-winner leg takes, on the few NHL games where a side is priced at 85c or more.

**Pair lint (D1–D5).** No statistical test is needed to print it: the table is outcome arithmetic that repeats in four seasons. Moving it from a printed line to a builder constraint needs Blaine's yes and a replay showing fewer multi-miss tickets with no drop in leg hit rate.

**Exposure caps (X1–X3).** A sizing decision for Blaine. Nothing to test.

**Team over 4.5 NO lead.** Not registered. It is z −2.0 on 83 looks, about 1 point, and untested against a price. If team-total NO ceilings become a regular ticket leg, add it to FT-1 as a second population with the same criteria.

**Player flags and tags.** CLA-244's criteria stand unchanged **[C]**.

---

## 9. Limits and what was not verified

- **One priced season.** The closing lines are DraftKings values as stored in ESPN summaries for 317 games. They were not audited against a second book.
- **No price in the four-season test.** Its baseline is a goal-rate model, so its one significant row (game winner) may be fully priced by the market.
- **Real legs are few.** 122 unique legs on eight dates; most carry no phase field, so some may have been bought in play.
- **Team-total settlement.** NHL final scores add one goal for a shootout win. Whether Kalshi team totals count that goal was not checked. It matters for a rung-2 floor in a game tied after overtime.
- **Pair table.** Measured on outcomes at four rungs, not on same-ticket fills. Whether quotes already pay for these dependencies was not measured; no real ticket today holds a same-game NHL pair.
- **Caps.** 25% and 35% are round proposals.
- **Dabble.** No new graded Dabble NHL legs were on disk; section 3.8 relies on CLA-154.
- **December 27.** Outcomes were not opened. The candidate pool file on disk now holds in-play quotes for today's early games; this brief used only ticket-time pre-game fields.
- **Python port.** Not executed. The corrected jq stage is the reference. Its guard for an input with no tickets was checked by reading only.
- **Sibling work.** A sibling brief the same afternoon (CLA-343, empty-net share) also graded Kalshi NHL game-line legs and reports that the pool's margin formula rates NO over-2.5 spread legs above the mid. I did not check that result; it concerns the same leg type as today's five spread NO legs and should be read beside section 5.2.
- **Other sports.** No NBA, NFL, NCAAB, NCAAF or MLB analysis was done here; the statistic is hockey-only.

---

## 10. Files

All under `research/claude_architect/reports/CLA-339_scripts/`.

| File | Content |
|---|---|
| `README.md` | Run order, file table, what ran, defect list |
| `stage_r_rules.jq`, `stage_r_rules_fixed.jq` | Rule and lint stage as first run, and the corrected stage |
| `pass_*.jq` | Bodies of the analysis passes |
| `analysis_extracts.md` | Extraction one-liners and the small passes not saved as `.jq` files |
| `chk_P3.json`, `chk_P8.json` | Re-runs of two passes from the saved bodies (identical to the result files) |
| `espn_ml.jsonl` | 317 DraftKings closes from ESPN summaries |
| `g_rows.jsonl`, `gm339.jsonl` | 611 as-of game rows; the same joined to closes |
| `raw_a.jsonl`, `raw_b.jsonl`, `g4.jsonl` | Four-season game rows and the as-of table (4,546 games) |
| `tk_nhl_game_legs.jsonl`, `la_nhl_game_legs.jsonl` | NHL game-leg instances from placed tickets and from the autopsy table |
| `real_game_legs_graded.jsonl` | 122 unique graded legs with features and flags |
| `tickets_2026-12-27.jsonl`, `nhl06_games_2026-12-27.jsonl` | Stage inputs for today |
| `shadow_cla339_2026-12-27.jsonl` (and `_fixed`) | Stage output for today |
| `res_P1_price_controlled.jsonl` | Section 3.3 |
| `res_P2_real_game_legs.json`, `res_P8_postmortem_real_legs.json` | Sections 3.5, 3.7, 5.7 |
| `res_P3_pair_dependence.json`, `res_P3b_pair_dependence_3seasons.json` | Section 3.6 |
| `res_P4_four_season.jsonl` | Section 3.4 |
| `res_P6_skater_exit.json` | Section 3.8 |
| `cla339_penalty_draw_leg_rules.py`, `test_cla339_penalty_draw_leg_rules.py` | Port and tests, not executed |
| `tests/` | Constructed fixtures and stage outputs |

Earlier briefs relied on: CLA-154 (walk-forward validation), CLA-244 (prototype feed), CLA-087 (cross-game dependence), CLA-268 (same-game pricing), CLA-334 (shots-on-goal leg rules).
