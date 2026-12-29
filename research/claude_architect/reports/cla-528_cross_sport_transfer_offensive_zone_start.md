# CLA-528 — Cross-Sport Transfer: Offensive-Zone Start % (catalog NHL-09)

Claude Architect, Worker 5. Written December 28, 2026, about 01:05–01:30 PT. This is research and spec work only. No bets, RFQs, production edits, daemon restarts or commits were made, and no SQLite database was opened. Every graded row used here is dated December 26, 2026 or earlier (PT). The 16 NFL team-game rows dated December 27 were dropped before any analysis, so the holdout stays sealed.

Personas used: **Devon** builds the feature and tests in each sport. **Maya** red-teams them in Section 5, which holds the mechanism-bound audit that rejects the one apparent lead. **Sora**'s open questions are in Section 10.

---

## 0. Verdict (read this first)

| Sport | Analog of "offensive-zone start %" | Tested here? | Result | Status |
|---|---|---|---|---|
| **NHL** (home sport) | OZ / (OZ + DZ) faceoff shift starts, 5v5, position-relative | Four earlier briefs (CLA-157, 247, 342, 436); not re-run | **Null four times** on floors, NO ceilings, right tails, Dabble and tail totals. It mostly restates scoring rate: next-season gain is about 1% of error. Team zone edge correlates 0.60 with the moneyline; the residual is null. Placed-leg tiers show no gradient. Kalshi has no NHL `*PROT` series, so NHL YES player props cannot go on a ticket at all | **Retired as a selector.** Keep only CLA-342's deployment-group grouping (same-tier forwards correlate 0.13–0.16) as an exposure/dependence tag |
| **NFL** | **Drive-start field position**: mean yards-to-go at drive start, and share of drives starting at the opponent 50 or closer ("short-field share") | **Yes, new test** on 89 ESPN games (Oct 22 – Dec 26) and 337 placed prop legs | Same-game mechanism is strong: −0.53 points vs the implied team total per yard of start (t −4.4). **Persistence is weak**: own-offense as-of start vs next start r 0.09. The opponent-side part is r 0.38 on 84 rows. Team-total residual: slope −0.55, t −1.35. Game total residual: t −2.9 on 42 games. That is **4× larger than the mechanism allows** (Section 5), it comes from December only, and it fails a 59-test correction | **Shadow-only watch** (tail-total over/under). Not usable for any player leg. The decisive test needs 2020–2025 nflverse drives (Section 7) |
| **NCAAF** | Same as NFL | **Yes, new test** on 314 ESPN games (Oct 27 – Dec 26) | Mechanism: −0.76 points per yard (t −10.8). **Persistence is nil**: r 0.05–0.08; opponent part −0.01. Team-total residual t −1.3. Game-total t −1.5. Walk-forward over-tail Brier 0.2126 → 0.2081 on 105 games, under-tail flat | **Null.** Starting field position in college is turnover and special-teams noise across a 2–4 game as-of window. Kalshi has no NCAAF player props |
| **NBA** | Possession-start type: live-ball (steal, defensive rebound) vs dead-ball starts; "transition-start share" | Earlier briefs (CLA-163, CLA-253); not re-run | Transition share is reliable at the team level (split-half 0.60). It is **null on every leg class**: 114 walk-forward Brier tests, 0 better by 2 SE. One shadow lead (opponent transition allowance on points legs, z 2.4, not significant at 90%+) | **Null.** No new test justified |
| **NCAAB** | Same as NBA | Earlier briefs (CLA-164, CLA-254) | Null; the prototype failed on an unseen slate | **Null.** NCAAB is also excluded from live tickets |
| **MLB** | **Base-out state at the start of a plate appearance**: share of a batter's PAs that begin with runners in scoring position (RISP); for relievers, inherited-runner entries | No backtest (off-season; one day of Statcast on disk). One-day mechanism table only | One day (890 PAs): a run scores in **38.4%** of PAs that start with RISP, **9.6%** with a runner on first only, and **4.7%** with bases empty. The start state is mostly set by lineup slot and the on-base rate of the hitters ahead, which books already price into RBI and runs lines | **Spec only** (Section 6) for RBI/runs floors in 2027. The expected edge is small next to PA volume |

**Bottom line.** "Where a player's or unit's turn begins" is a real same-game driver in every sport. In football it is worth about half a point to three-quarters of a point per yard of field position. But in no sport does the **pre-game, as-of** version carry information that the market and our models are missing. The NHL share is persistent but already priced: it is a proxy for scoring role. Football field position is barely persistent; college r is about 0.05. NBA and NCAAB possession-start type is persistent and priced. MLB start state is set by lineup slot, which is priced. The one apparent new lead, an NFL short-field game-total tilt, is four times larger than the field-position channel can carry. So it is almost certainly noise or a proxy for something else (Section 5).

**Multiple-testing ledger for this brief: 59 tests, 0 promotions, 1 shadow watch** (NFL game-total short-field tilt, $0 stake).

**Leg-class impact summary (what this means for winning parlay legs)**

| Leg class | Effect of the transferred idea | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | None measurable in any sport. NHL has no `*PROT` series. NFL as-of field position moves an implied team total by about ±0.5 points (1 SD), which is too small to move a 96c+ floor | No rule. Do not use as a floor selector |
| Right-tail breakouts | NHL: null (CLA-157). NFL: placed YES props on short-field team-games ran −0.5 pp vs price and long-field ones −5.9 pp. That is 13 team-games and two clusters dominate it | No rule |
| Independent extreme tail-total / spread boosters | NFL game-total tilt (shadow watch, t −2.9 on 42 games, fails the mechanism bound). NCAAF over-tail Brier −0.0045 on 105 games (not significant). NHL tail totals null | Log `fp_game_x` beside every NFL/NCAAF tail-total booster candidate, **ranking only, $0** |
| Dabble 16-leg accuracy | NHL Dabble tier gap came from the Oct–Nov model only (CLA-436). There is no football or MLB Dabble effect to test | No rule. Keep the NHL deployment-group same-slip pair tag from CLA-342 |
| Combo multiplier efficiency | Not affected: no leg's probability moves, so the price ladder is unchanged | None |
| Pre-bet / post-mortem audit | Useful as a **post-mortem label**: realized short-field share explains about 14% of team-points variance in both football leagues. A team-total or player-yardage miss on a long-field night (`dz` ≥ 0.35) is a game-script miss, not a model miss | Add `fp_realized`, `oz_realized`, `dz_realized` to the NFL/NCAAF post-mortem row (schema in Section 8.3) |

---

## 1. The mechanism being transferred

In hockey, a skater's offensive-zone start share is `OZ / (OZ + DZ)` over the faceoff shift starts they are on the ice for. The catalog claim (NHL-09) is that a forward who starts more shifts in the offensive zone gets more shot attempts and points per minute than their per-game rate suggests. If the market prices players off season per-game rates, a high-OZ forward's floor would then be underpriced.

General form, the **start-state hypothesis**:

> For a unit or player *i*, let `S_i` be the share of *i*'s opportunities that begin in a favourable state (close to the scoring area, with possession, or with runners on). If the as-of `S_i` (a) persists from game to game and (b) shifts the outcome per opportunity beyond what the price and the production model already use, then it predicts leg hit probability.

Both conditions are needed. The expected leg effect is roughly:

`Δ(leg outcome) ≈ persistence(S) × mechanism(S → outcome) × (1 − share already priced)`

Section 5 uses this product as Maya's bound: an observed effect much larger than it is not flowing through the start state.

| Sport | "Favourable start" | Opportunity unit | Who controls the start state |
|---|---|---|---|
| NHL | Offensive-zone faceoff | Shift beginning on a faceoff (39% of 5v5 shift starts; 61% begin on the fly) | Coach (deployment) plus the previous whistle location |
| NFL / NCAAF | Drive starting in plus territory (yards-to-go ≤ 50) | Drive | Opponent's offense ending point, punt/kick coverage, own takeaways, return team |
| NBA / NCAAB | Live-ball possession start (steal, defensive rebound) | Possession | Own defence plus opponent's shot and turnover profile |
| MLB | PA beginning with RISP | Plate appearance | Lineup slot plus on-base rate of the hitters ahead |

The control column matters. Only NHL deployment is a **coach decision about a specific player**, which is why it persists (year-to-year r 0.64–0.70). In football and basketball the start state is mostly a by-product of the other team's possessions and of turnovers, which are close to random. In MLB it is set by the lineup card, which is public before first pitch and already used by every RBI pricing model.

---

## 2. What earlier briefs already established (NHL; not re-derived)

- **CLA-157 (walk-forward).** A play-by-play twin matches MoneyPuck 5v5 zone-start share at r 0.88 (forwards) and 0.81 (defence). Year-to-year r 0.64–0.70. The share correlates 0.44–0.47 with points per 60: coaches give OZ faceoffs to scorers. Beyond the player's own rate, out-of-sample gain is about 1% of residual error. Production legs showed no gain on 90%+ shots floors, NO ceilings, right tails or star points floors. Real Kalshi NO legs at 90c+ on low-index forwards ran −3.6 ± 2.2, entirely from Dec 3–9; +0.3 ± 2.9 on Dec 10–21. Team zone edge: raw gradient 8.1% vs 32.6% on "home loses by 3+", but r 0.60 with the Kalshi moneyline; residual −4.8 ± 3.2.
- **CLA-247 (prototype).** Shadow feed `cla247.nhl09.v1`. The S1 watch (low-tier forward points NO at 90c+) was −5.3 ± 2.1 on Dec 3–21 and +1.3 on Dec 26 (15 of 16 hit). 64% of production YES floors are top-tercile, so the index cannot rank floors.
- **CLA-342 (leg rules).** The tier is a **line proxy**: same-tier forward teammates have points-residual correlation 0.13–0.16 against 0.06 for high + low pairs. At 90%+ NO legs the tier adds only 0.02 ± 0.02. Kalshi lists no NHL `*PROT` series.
- **CLA-436 (post-mortem).** 1,084 placed NHL NO legs show no tier gradient (+2.3 / +0.8 / +1.2 vs ask). The best veto is +0.9 expected ticket wins, all from one $2.50 ticket. Near misses come from leg reuse, not tier.

The NHL lesson that transfers: **a persistent start-state share is usually a proxy for role, and role is already in the price.** A non-persistent share cannot be priced, but it cannot be predicted either.

---

## 3. New test: NFL and NCAAF drive-start field position

### 3.1 Data

| Source | Games | Dates (PT) | Fields used |
|---|---:|---|---|
| `data/raw/grading/espn_nfl_*.json` | 89 (81 after the seal: the 8 Dec 27 games, 16 team-game rows, are dropped) | Oct 22 – Dec 26 | `drives.previous[]` (start yardLine, team, result, isScore), competitors, `pickcenter[0]` DraftKings spread and total |
| `data/raw/cfb/summary/4*[0-9].json` | 314 | Oct 27 – Dec 26 | Same |

Coverage gaps: ESPN NFL files are missing Dec 13–15 and Dec 19–21 (weeks 15–16), and there is nothing before Oct 22. The repo's multi-season NFL team file (`data/raw/nfl_v2/v3/pbp_teams.csv`, 2020–2026) has EPA and plays but no drive starts. The nflverse play-by-play that has `drive_start_yard_line` is gzip or zstd parquet, which this runner cannot read (Section 7 gives the plan).

`pickcenter` is ESPN's DraftKings line captured after the game. It is close to the closing line but not audited. CLA-062 found that two bowl "closes" (events 401874408 and 401874410) were contaminated by 3 points, and both are in this file. The NCAAF file includes 25 bowl games from Dec 15–26 (50 team-game rows). Robustness checks (one extra pass): game-total slope without the two contaminated games is −0.55 (t −1.68, n 159). Without any game from Dec 13 on, it is −0.50 (t −1.39, n 136), and the team-total slope is −0.25 (t −1.14, n 272). The verdict does not change. Bowl as-of features also mix layoffs of 2–4 weeks with opt-outs, which is another reason not to use them.

### 3.2 Exact feature definitions

For each team-game *(t, g)* and each offensive drive *k* of team *t* with a non-null start:

- `tg_k` = yards to the opponent goal at drive start. With ESPN's convention: `tg = 100 − yardLine` if *t* is home, else `tg = yardLine`.
- `fp(t,g) = mean_k tg_k`. Lower is better. League means: NFL 69.7, NCAAF 70.5.
- `oz(t,g) = share of drives with tg ≤ 50` ("short-field share", the direct analog of OZ start %). League means: NFL 10.7%, NCAAF 11.5%.
- `dz(t,g) = share of drives with tg ≥ 80` ("backed-up share", the DZ analog). League means: NFL 27.1%, NCAAF 25.1%.
- `itt(t,g) = total/2 − spread_t/2`, with `spread_t` in the team's view (negative = favoured).

As-of features use strictly earlier dates (`d < game date`), shrunk with 2 pseudo-games at the league mean and centred:

- `a_fp_off` = team *t*'s own prior `fp` (offense).
- `a_fp_def` = prior `fp` of offenses that faced tonight's opponent. This captures the opponent's punting, coverage and where its offense ends drives.
- `x(t,g) = a_fp_off + a_fp_def`: the expected start for *t*'s offense tonight, in yards relative to the league.
- `fp_game_x(g) = x(home) + x(away)`.

Rows are used only when both `n_off ≥ 2` and `n_def ≥ 2`: NFL 84 team-games or 42 games; NCAAF 322 team-games or 161 games.

### 3.3 Results: mechanism, persistence, residual

OLS slopes with HC0 (heteroskedasticity-robust) standard errors. "res" = points minus implied team total.

| Quantity | NFL | NCAAF |
|---|---|---|
| Same-game mechanism: res on realized `fp` (points per yard) | **−0.526** (SE 0.119, t −4.41, n 162) | **−0.757** (SE 0.070, t −10.78, n 628) |
| Same-game: res on realized `oz` (points per unit share) | +20.7 (t 3.22) | +37.1 (t 9.44) |
| r(realized fp, points) | −0.369 | −0.374 |
| r(implied team total, realized fp): market sees it coming | −0.274 | −0.081 |
| **Persistence**: r(a_fp_off, fp) | 0.093 | 0.082 |
| Persistence: r(a_fp_def, fp) | **0.377** | −0.014 |
| Persistence: r(x, fp) | 0.366 (slope 0.93, t 3.91, n 84) | 0.051 (slope 0.11, t 0.90, n 322) |
| Persistence: r(as-of oz, oz) | 0.205 | 0.045 |
| r(x, implied team total): market already partly prices x | −0.237 | −0.178 |
| **Predictive**: res on x (pre-game) | −0.546 (SE 0.404, **t −1.35**, n 84) | −0.268 (SE 0.203, **t −1.32**, n 322) |
| Predictive: res on a_fp_off only | −0.211 (t −0.38) | −0.448 (t −1.58) |
| Predictive: res on as-of oz | +18.7 (t 0.96) | +9.2 (t 0.90) |
| Predictive, first half of dates / second half | −0.38 (t −0.70) / −0.70 (t −1.11) | −0.31 (t −1.09) / −0.22 (t −0.76) |
| SD of residual (points) | 8.79 | 10.76 |
| SD of x (yards) | 2.19 | 2.69 |

Reading:
1. **The mechanism is real and large.** Each yard of better average start is worth about half a point (NFL) to three-quarters of a point (NCAAF). Realized short-field share explains about 14% of team-points variance (r ≈ −0.37).
2. **It does not persist from a team's own offense.** In both leagues r ≈ 0.08–0.09. A team's starting field position is set mostly by the other side's drives and by turnovers.
3. In the NFL only, the opponent component (`a_fp_def`) persists at r 0.38. That is plausibly punter and coverage quality plus the opponent offense's habit of ending drives deep. It is 84 rows; NCAAF shows nothing (−0.01).
4. **The pre-game residual slopes have the expected sign but are not significant** (t −1.3 in both leagues). One SD of x moves the expected team total by about 1.2 points (NFL) or 0.7 points (NCAAF) before shrinkage. The walk-forward-fitted correction has SD 0.95 and 0.78 points.

### 3.4 Results: walk-forward team-total tails (leg proxy)

Protocol: for each date after the first 30% of dates, fit `res = a + b·x` on all earlier dates, then predict that date. The leg proxies are "team scores 10+ over its implied total" (right tail) and "team scores more than implied − 10" (floor; NFL base rate 83%, NCAAF 84%). Probabilities come from a normal model with SD fitted on the training dates. Baseline = the market (b = 0).

| League | n (walk-forward team-games) | MSE market → with x | Right-tail rate | Brier right tail market → x | Floor rate | Brier floor market → x |
|---|---:|---|---:|---|---:|---|
| NFL | 46 | 73.6 → 72.9 | 10.9% | 0.0976 → **0.0959** | 82.6% | 0.1457 → 0.1475 (worse) |
| NCAAF | 210 | 106.4 → 104.8 | 20.0% | 0.1627 → 0.1628 (flat) | 83.8% | 0.1360 → 0.1368 (worse) |

**Floors get worse in both leagues.** The right tail is flat in college and improves 0.0017 on 46 NFL rows. Nothing here supports a team-total floor or a player-floor overlay.

### 3.5 Results: game totals (tail-total booster proxy)

`fp_game_x` = sum of both teams' x; y = actual total minus the closing total.

| | NFL | NCAAF |
|---|---|---|
| Games | 42 | 161 |
| Slope of y on fp_game_x (points per yard) | **−2.01 (t −2.90)** | −0.50 (t −1.53) |
| Offense part only / opponent part only | −1.27 (t −1.61) / −1.15 (t −1.47) | −0.51 (t −1.39) / −0.18 (t −0.48) |
| Before Dec 1 / Dec 1–26 | −0.87 (t −0.98, n 20) / **−2.98 (t −2.78, n 22)** | −0.52 (t −1.41, n 125) / −0.44 (t −0.65, n 36) |
| Leave-one-team-out t range | −3.35 to −2.26 | −1.92 to −1.16 |
| Placebo: \|margin + spread\| on fp_game_x | +0.30 (t 0.73) | +0.07 (t 0.28) |
| Does the closing total move with fp_game_x? | +0.12 (t 0.38) | +0.23 (t 1.26) |

Tercile table (short field = lowest fp_game_x):

| League | Tercile | n | mean fp_game_x (yd) | Mean total residual | Over by 14+ | Under by 14+ |
|---|---|---:|---:|---:|---:|---:|
| NFL | short | 14 | −3.3 | **+5.4** | 3 | 0 |
| NFL | mid | 14 | −0.6 | +0.1 | 3 | 2 |
| NFL | long | 14 | +2.2 | **−6.2** | 1 | 5 |
| NCAAF | short | 53 | −3.7 | +3.2 | 11 | 8 |
| NCAAF | mid | 54 | −0.1 | +1.3 | 7 | 9 |
| NCAAF | long | 54 | +3.3 | +1.1 | 11 | 7 |

Game-level walk-forward (same protocol; tail = 10+ over or under the closing total):

| League | Walk-forward games | MSE market → x | Overs 10+ | Brier over market → x | Unders 10+ | Brier under market → x |
|---|---:|---|---:|---|---:|---|
| NFL | 23 | 182.6 → 151.5 | 4 | 0.1485 → 0.1465 | 5 | 0.1710 → **0.1356** |
| NCAAF | 105 | 204.0 → 197.1 | 31 | 0.2126 → **0.2081** | 28 | 0.1971 → 0.1973 |

### 3.6 Placed NFL legs (real Kalshi tickets)

`legs453.jsonl` holds 860 placed NFL ticket-legs. 550 have a price (mid, or ask when the mid is null). Only **337 prop legs across 13 team-games** (7 games) join to an as-of row, because the ESPN files skip weeks 15–16. Over-direction residual = (y − p) for YES legs and (p − y) for NO legs.

| Cell | Legs | Team-games | Hit | Mean price | Over-direction residual |
|---|---:|---:|---:|---:|---:|
| Short field (x below mean) | 195 | 7 | 86.2% | 84.1% | −0.5 pp |
| Long field (x at or above mean) | 142 | 6 | 79.6% | 85.8% | −5.9 pp |

The direction matches the mechanism, but there are 13 clusters. WSH on Dec 26 (x +4.4, 49 legs, −22 pp) and CHI on Dec 25 (x −2.5, 18 legs, −47 pp) carry opposite signs. **This is not evidence either way.**

---

## 4. NBA / NCAAB (possession-start type; not re-run)

Analog: the share of a team's possessions that begin live-ball (steal or defensive rebound with the first action inside 8 s) is the basketball version of "starting in the offensive zone". CLA-163 rebuilt 344 NBA games of possessions; reconstructed points match the final score in every team-game. Facts:

- Transition share is 15.9% of possessions; team split-half reliability is 0.60, and player transition-scoring share 0.40. Unlike football, it **does persist**, because it is a style trait (pace, gambling defence).
- Expected possession length correlates −0.76 with the NBA closing total and +0.07 with its residual: **priced**.
- 114 walk-forward Brier tests: 0 better by 2 SE, 18 worse. Rejected for floors, NO ceilings, tail totals and Dabble.
- NCAAB (CLA-164/254): the possession-type twin was null, and the prototype failed on the unseen slate.

Running a fourth basketball possession-start test would not change the verdict. **No new test was run.**

---

## 5. Maya's red-team audit

**M1. The NFL game-total lead breaks the mechanism bound.** The chain from pre-game x to points has two links, both measured on the same rows:

- Persistence slope: realized fp on x = 0.93 yards per yard (NFL), 0.11 (NCAAF).
- Mechanism: points per yard of realized fp = −0.53 (NFL), −0.76 (NCAAF).

So the field-position channel can carry at most `0.93 × −0.53 ≈ −0.49` points of team total per yard of x in the NFL. At the game level (sum of both teams' x, both channels) it is again about −0.5 points per yard of `fp_game_x`. NCAAF: `0.11 × −0.76 ≈ −0.08`.

| | Mechanism bound | Observed | Ratio |
|---|---:|---:|---:|
| NFL team total | −0.49 | −0.55 | 1.1× (consistent, but t −1.35) |
| NFL game total | about −0.5 | **−2.01** | **4×** |
| NCAAF team total | −0.08 | −0.27 | 3× (t −1.3) |
| NCAAF game total | about −0.08 | −0.50 | 6× (t −1.5) |

The team-level NFL slope sits right at the bound, which is what a real but small channel looks like. The game-level slope is four times the bound. If it is real, it is not flowing through field position. More likely it is 42-game noise: the December half carries it (t −2.78 on 22 games vs −0.98 on 20). Treat it as an unexplained correlation, not a field-position edge.

**M2. Multiple testing.** This brief ran 59 tests (Section 9). The Bonferroni two-sided 5% threshold is |z| ≥ 3.18. The largest statistic, NFL game total t −2.90, fails it. The walk-forward under-tail Brier gain (0.171 → 0.136) rests on **5 events in 23 games**.

**M3. The closing total ignores x** (t 0.38 NFL). That could mean the books miss it, or that there is nothing to miss. With r(x, fp) only 0.37 on 84 rows in the NFL and 0.05 in college, the second reading is more likely.

**M4. Leakage checks passed.** As-of rows use `d < game date` strictly. Every row's market is the same game's pickcenter line, and no realized-game field enters x. The spread-sign check is negative as required. The holdout seal was applied before the as-of build: the 16 NFL Dec 27 rows never enter a training window.

**M5. Pickcenter is not an audited close.** If ESPN captured a line before late movement, the residual carries market noise that is uncorrelated with x. That widens the SEs but does not bias the slopes. A real-close re-run needs the Odds API parquet (zstd), which this runner cannot read.

**M6. Proxy trap (repeat of NHL).** In NHL, team zone edge "worked" until the moneyline was controlled (r 0.60). Here x correlates −0.24 with the implied team total (NFL), so part of x is team quality. The residual test already controls for the market. The leftover is the t −1.35 above.

**Maya's verdict:** nothing promotable. One shadow watch, the NFL game-total tilt, is logged with the explicit expectation that it will shrink toward the −0.5 bound.

---

## 6. MLB spec (off-season): start state of a plate appearance

**Analog.** For a batter, the share of plate appearances that start with RISP: `risp_share = PA with runner on 2B or 3B at first pitch / PA`. For a reliever, the share of appearances that begin mid-inning with inherited runners.

**One-day mechanism table** (`CLA-070_scripts/sc_slim.jsonl`, July 4, 2025, 890 PAs with a following PA in the same half-inning; runs counted as the batting score change to the next PA, so this includes wild pitches and errors):

| Start state | PAs | Share | P(run scores during PA) | Mean runs |
|---|---:|---:|---:|---:|
| Bases empty | 557 | 62.6% | 4.7% | 0.047 |
| Runner on 1B only | 156 | 17.5% | 9.6% | 0.167 |
| RISP | 177 | 19.9% | 38.4% | 0.514 |

**Expected leg effect.** An "RBI 1+" leg is mostly a count of RISP PAs × conversion. Slot 3–5 hitters get about 25% RISP starts and slot 9 about 17% (league-typical; not measured here). That gap is set by the lineup card, and every RBI line uses the lineup card, so the residual edge is small. The possible gap is **opponent pitcher-specific traffic**: a starter with a high walk rate raises RISP share for slots 3–6. That is a second-order effect of opponent OBP allowed, already in most run-total models.

**Test plan (2027 season, pre-registered):**
1. Data: Statcast pitch-level (`on_2b`, `on_3b`, `outs_when_up`, `at_bat_number`, `bat_score`, `post_bat_score`), daily lineups, and Kalshi/DK RBI and runs props with timestamps.
2. Feature: `risp_exp(i,g) = Σ_slots P(slot) × E[RISP share | slot, opponent starter BB%+H%, park]`, fitted on 2024–2026 only.
3. Baseline: the book's no-vig RBI 1+ probability at T−60 min.
4. Walk-forward by month, clustered by game. Report hit rate, Brier, reliability buckets at 60–70% and 85%+ (RBI floors rarely reach 85%).
5. Pass bar: ΔBrier ≤ −0.002 with forward t ≥ 3.0 on ≥ 2,000 player-games, and the effect within the bound `ΔRISP share × 0.34 run-conversion gap`.

MLB is not on any current ticket (off-season). Cost now: $0.

---

## 7. NFL/NCAAF decisive test plan (offline, when the parquet is readable)

The 42-game NFL watch cannot be settled on 2026 data. The right test uses 2020–2025 nflverse play-by-play (`drive_start_yard_line`, `fixed_drive`, `posteam`, `game_id`, `spread_line`, `total_line`): about 1,600 games and 3,200 team-games.

1. Build `fp`, `oz`, `dz` per team-game exactly as in Section 3.2. Use `drive_start_yard_line` converted to yards-to-go, and drop kneel-only end-of-half drives.
2. As-of features with a rolling 6-game window and the same 2-pseudo-game shrinkage.
3. Persistence by season: r(x, fp). The pass bar for continuing is r ≥ 0.25 in at least 4 of 6 seasons.
4. Residual vs `total_line` and the implied team total, season-blocked walk-forward (train 2020..k, test k+1).
5. Report hit rate, Brier and reliability for team total ±7/±10 tails and game total ±10/±14 tails.
6. **Bound check**: the fitted slope must sit within 2 SE of `persistence × mechanism`, both measured on the training seasons. A slope beyond the bound is labelled "proxy, not field position" and fails.
7. Decompose x into a turnover-driven part (starts after INT or fumble), a punt/kick part and a "drive-ending location" part. The prior is that only the punt/coverage part persists.
8. Execution: Agent37 or DAEX (CPU only, under $1). The parquet decoder exists (`CLA-255_scripts/decode_zstd_parquet.jq`), or use plain pandas on a cloud box.

---

## 8. Implementable output

### 8.1 Thresholds (shadow only; none change a live leg)

| Tag | Rule | Use |
|---|---|---|
| `FP_SHORT_GAME` | NFL `fp_game_x ≤ −2.5` yd with both teams at `n ≥ 3` as-of games | Shadow-log beside NFL tail-total **NO Under** and total-floor candidates. Ranking only; never upsizes or adds legs |
| `FP_LONG_GAME` | NFL `fp_game_x ≥ +2.0` yd | Shadow-log beside NFL tail-total **NO Over** candidates |
| `FP_BACKED_UP` (post-mortem) | Realized `dz ≥ 0.35` for the team | Label a team-total or player-yardage YES miss as `GAME_SCRIPT_FIELD` |
| NHL `DEPLOY_GROUP` | CLA-342 tier group (`FL/FM/FH/D`) | Exposure: at most one same-group forward pair per NHL game per ticket (CLA-342 rule). Unchanged |

There is no floor threshold, no veto and no NCAAF, NBA, NCAAB or MLB tag, by design.

### 8.2 Prototype (Python, unexecuted: the runner refused `python3`; the jq in Appendix A is the executed reference)

```python
"""cla528_fp_shadow.py: drive-start field-position shadow tags (research only).

Input: ESPN summary JSON files (NFL or NCAAF) dated strictly before the slate,
plus tonight's schedule [(game_id, home, away)].
Output: one shadow row per game (schema cla528.fp.v1). Never writes to live paths.
"""
import json, glob, statistics as st
from collections import defaultdict

SHRINK_GAMES = 2
SHORT_GAME, LONG_GAME = -2.5, 2.0

def drive_rows(summary):
    comp = summary["header"]["competitions"][0]
    side = {c["homeAway"]: c["team"]["abbreviation"] for c in comp["competitors"]}
    out = defaultdict(list)
    for d in summary.get("drives", {}).get("previous", []) or []:
        yl = (d.get("start") or {}).get("yardLine")
        if yl is None:
            continue
        tm = d["team"]["abbreviation"]
        tg = 100 - yl if tm == side["home"] else yl      # ESPN yardLine is from the home goal line
        out[tm].append(tg)
    rows = []
    for s, o in (("home", "away"), ("away", "home")):
        x = out.get(side[s], [])
        if len(x) > 3:
            rows.append({"tm": side[s], "op": side[o], "fp": st.mean(x),
                         "oz": sum(t <= 50 for t in x) / len(x),
                         "dz": sum(t >= 80 for t in x) / len(x)})
    return comp["date"], rows

def build_state(files, cutoff_iso):
    off, dfn, allfp = defaultdict(list), defaultdict(list), []
    for f in files:
        s = json.load(open(f))
        date, rows = drive_rows(s)
        if date >= cutoff_iso:           # strictly before the slate; also enforces the holdout seal
            continue
        for r in rows:
            off[r["tm"]].append(r["fp"]); dfn[r["op"]].append(r["fp"]); allfp.append(r["fp"])
    lf = st.mean(allfp)
    shr = lambda v: (sum(v) + SHRINK_GAMES * lf) / (len(v) + SHRINK_GAMES) - lf
    return {"lf": lf, "off": {k: (shr(v), len(v)) for k, v in off.items()},
            "def": {k: (shr(v), len(v)) for k, v in dfn.items()}}

def team_x(state, tm, op):
    a_off, n_off = state["off"].get(tm, (0.0, 0))
    a_def, n_def = state["def"].get(op, (0.0, 0))
    return a_off + a_def, min(n_off, n_def)

def shadow_row(state, game_id, home, away, league, slate_date):
    xh, nh = team_x(state, home, away)
    xa, na = team_x(state, away, home)
    gx = xh + xa
    ok = min(nh, na) >= 3
    tag = ("FP_SHORT_GAME" if ok and gx <= SHORT_GAME else
           "FP_LONG_GAME" if ok and gx >= LONG_GAME else "NONE")
    return {"schema": "cla528.fp.v1", "league": league, "slate_date": slate_date,
            "game_id": game_id, "home": home, "away": away,
            "x_home": round(xh, 2), "x_away": round(xa, 2), "fp_game_x": round(gx, 2),
            "n_min": min(nh, na), "tag": tag, "stake_usd": 0.0,
            "live_effect": "NONE_SHADOW_ONLY"}
```

Self-check against the jq (to do when Python is allowed): on the CLA-528 files with cutoff `2026-12-26T08:00Z`, `fp_game_x` for every NFL game with `n ≥ 2` must equal the jq `asof528.jsonl` sums to 1e-9.

### 8.3 Shadow-output schema

`cla528.fp.v1` (pre-game, one row per game):

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla528.fp.v1` |
| `league` | str | `NFL` or `NCAAF` |
| `slate_date` | str | PT date |
| `game_id` | str | ESPN event id |
| `home`, `away` | str | ESPN abbreviations (Kalshi map: JAX→JAC, WSH→WAS) |
| `x_home`, `x_away` | float | Expected drive-start yards-to-go vs league, as-of, shrunk (negative = shorter field) |
| `fp_game_x` | float | Sum |
| `n_min` | int | Fewest prior games behind any component |
| `tag` | str | `FP_SHORT_GAME`, `FP_LONG_GAME` or `NONE` |
| `close_total`, `close_spread_home` | float | Market at log time |
| `stake_usd` | float | Always 0.0 |
| `live_effect` | str | Always `NONE_SHADOW_ONLY` |

`cla528.fp.pm.v1` (post-game, one row per team-game): `game_id`, `team`, `fp_realized`, `oz_realized`, `dz_realized`, `pts`, `itt`, `res = pts − itt`, `x_pre`, `label ∈ {GAME_SCRIPT_FIELD, NONE}`, `placed_legs_missed` (list of tickers).

### 8.4 Promotion criteria (all required; Blaine's sign-off on top)

1. Offline 2020–2025 test (Section 7) passes persistence r ≥ 0.25 in at least 4 of 6 seasons, **and** the residual slope lies within the mechanism bound.
2. Forward shadow on ≥ 150 new NFL games (realistically the 2027 season; only one or two 2026 regular-season weekends remain after the seal) with forward t ≥ 3.0 on the game-total residual and ΔBrier ≤ −0.003 on the 10+ tail events. Every version counts in the ledger.
3. Effect on Kalshi tail-total NO legs at 85c+: hit vs mid by tag, clustered by game, ≥ 60 games per tag.
4. Paper-test on single contracts first, then a one-untouched-holdout check.
5. No change to `*PROT` floors, Dabble 16-leg construction or the NCAAB exclusion is implied by any outcome of this watch.

---

## 9. Multiple-testing ledger (59 tests)

| Block | Tests per league | Leagues | Total |
|---|---:|---:|---:|
| Mechanism (res on fp, res on oz) | 2 | 2 | 4 |
| Persistence (off, comb, oz, def-only, opp-off, own-def, slope) | 7 | 2 | 14 |
| Predictive residual (comb, off, oz) | 3 | 2 | 6 |
| Half splits | 2 | 2 | 4 |
| Team-total walk-forward (MSE, right, floor) | 3 | 2 | 6 |
| Game total (full, off part, def part, placebo, total-moves, pre-Dec, Dec, terciles, leave-one-team-out) | 9 | 2 | 18 |
| Game-total walk-forward (MSE, over, under) | 3 | 2 | 6 |
| Placed NFL legs split | 1 | 1 | 1 |
| **Total** | | | **59** |

Three NCAAF robustness re-runs (Section 3.1: no contaminated closes, no bowls at game level and at team level) are refits of tests already counted and are listed here for completeness. Counting them separately gives 62; the Bonferroni bar moves from 3.18 to 3.20, and no verdict changes.

The descriptive correlations r(fp, pts), r(itt, fp) and r(x, itt) and the MLB table are not counted as tests. Promotions: 0. Shadow watches: 1 (`FP_SHORT_GAME` / `FP_LONG_GAME`, NFL only).

---

## 10. Sora: open questions and contrarian angles

- **Punter/coverage persistence is the only football start-state component with signal** (NFL r 0.38 on the opponent side). A "hidden yards" model from punt net average and coverage could be the real feature. It would be tested against the total, not against player legs.
- **Mirror:** backed-up (`dz`) nights are where QB passing-yard floors and RB rushing floors fail, because offenses play conservatively inside their own 10. That is a post-mortem label to count now, and a pre-game tag only if `dz` persists (it does not here: r 0.21 for as-of `oz`).
- **NHL second-order book reaction:** books already shade lines for deployment (role). If a coach changes deployment mid-season, CLA-342 found the 8-game shift predicts the next game's deployment at r 0.25, but it was null on six leg classes. A deployment change only matters when it changes the line, which shows up first in line-rush data, not in faceoffs.
- **Dead end recorded:** basketball possession-start type has now failed in three briefs (CLA-163, 164, 254) and is not worth a fourth.

---

## 11. Files

`research/claude_architect/reports/CLA-528_scripts/`: `fp_nfl.jsonl`, `fp_cfb.jsonl`, `asof528.jsonl`, `nfl_legs528.jsonl`, `README.md` (field conventions, traps, build programs). The analysis programs are in Appendix A.

Reused sibling extracts: `CLA-453_scripts/legs453.jsonl` (placed ticket-legs), `CLA-070_scripts/sc_slim.jsonl` (one day of Statcast). NHL and NBA results are cited from CLA-157, 163, 164, 247, 253, 254, 342 and 436 and were not re-run.

---

## Appendix A: analysis programs (as run, single-line jq, from the repo root)

A1. Mechanism, persistence and residual (Section 3.3):

```
jq -s -c 'def corr($xs; $ys): ($xs|length) as $n | (($xs|add)/$n) as $mx | (($ys|add)/$n) as $my | ([range(0;$n)] | map(($xs[.] - $mx) * ($ys[.] - $my)) | add) as $sxy | ($xs|map((. - $mx)*(. - $mx))|add) as $sxx | ($ys|map((. - $my)*(. - $my))|add) as $syy | ($sxy / (($sxx*$syy)|sqrt) * 1000 | round / 1000); def ols($xs; $ys): ($xs|length) as $n | (($xs|add)/$n) as $mx | (($ys|add)/$n) as $my | ($xs|map((. - $mx)*(. - $mx))|add) as $sxx | (([range(0;$n)] | map(($xs[.] - $mx) * ($ys[.] - $my)) | add) / $sxx) as $b | (([range(0;$n)] | map((($ys[.] - $my) - $b*($xs[.] - $mx)) as $e | ($xs[.] - $mx)*($xs[.] - $mx)*$e*$e) | add | sqrt) / $sxx) as $se | {b: ($b*1000|round/1000), se: ($se*1000|round/1000), t: ($b/$se*100|round/100), n: $n}; group_by(.lg)[] | . as $A | (map(select(.n_off > 1 and .n_def > 1))) as $B | {lg: .[0].lg, n_all: length, n_asof: ($B|length), mech_fp_res: ols(map(.fp); map(.pts - .itt)), mech_oz_res: ols(map(.oz); map(.pts - .itt)), r_fp_pts: corr(map(.fp); map(.pts)), persist_r_off: corr($B|map(.a_fp_off); $B|map(.fp)), persist_r_comb: corr($B|map(.a_fp_off + .a_fp_def); $B|map(.fp)), persist_r_oz: corr($B|map(.a_oz_off + .a_oz_def); $B|map(.oz)), r_itt_fp: corr(map(.itt); map(.fp)), r_asof_itt: corr($B|map(.a_fp_off + .a_fp_def); $B|map(.itt)), pred_comb_res: ols($B|map(.a_fp_off + .a_fp_def); $B|map(.pts - .itt)), pred_off_res: ols($B|map(.a_fp_off); $B|map(.pts - .itt)), pred_oz_res: ols($B|map(.a_oz_off + .a_oz_def); $B|map(.pts - .itt)), pred_comb_fp: ols($B|map(.a_fp_off + .a_fp_def); $B|map(.fp)), sd_res: ((map((.pts - .itt)*(.pts - .itt))|add/length)|sqrt), mean_res: (map(.pts - .itt)|add/length)}' research/claude_architect/reports/CLA-528_scripts/asof528.jsonl
```

A2. Team-total walk-forward (Section 3.4):

```
jq -s -c 'def phi($z): (if $z < 0 then -1 else 1 end) as $s | (($z|fabs)/1.4142135623730951) as $x | (1/(1+0.3275911*$x)) as $t | (1 - (((((1.061405429*$t - 1.453152027)*$t) + 1.421413741)*$t - 0.284496736)*$t + 0.254829592)*$t*((0 - $x*$x)|exp)) as $e | 0.5*(1 + $s*$e); def fit($R): ($R|length) as $n | (($R|map(.x)|add)/$n) as $mx | (($R|map(.y)|add)/$n) as $my | ($R|map((.x - $mx)*(.x - $mx))|add) as $sxx | (($R|map((.x - $mx)*(.y - $my))|add)/$sxx) as $b | {a: ($my - $b*$mx), b: $b, sd: (($R|map((.y)*(.y))|add/$n)|sqrt)}; group_by(.lg)[] | map(select(.n_off > 1 and .n_def > 1) | {d, x: (.a_fp_off + .a_fp_def), y: (.pts - .itt)}) as $B | ($B|map(.d)|unique) as $D | ($D|length) as $nd | [ $D[(($nd*0.3)|floor):][] as $dd | ($B|map(select($dd > .d))) as $T | select(($T|length) > 20) | fit($T) as $f | $B[] | select(.d == $dd) | . + {p: ($f.a + $f.b*.x), sd: $f.sd} | . + {hi: (if .y > 10 then 1 else 0 end), lo: (if .y > -10 then 1 else 0 end), pbh: (1 - phi(10/.sd)), pmh: (1 - phi((10 - .p)/.sd)), pbl: (1 - phi(-10/.sd)), pml: (1 - phi((-10 - .p)/.sd))} ] as $W | {n_wf: ($W|length), mse_base: ($W|map(.y*.y)|add/length), mse_mod: ($W|map((.y - .p)*(.y - .p))|add/length), hi_rate: ($W|map(.hi)|add/length), brier_hi_base: ($W|map((.pbh - .hi)*(.pbh - .hi))|add/length), brier_hi_mod: ($W|map((.pmh - .hi)*(.pmh - .hi))|add/length), lo_rate: ($W|map(.lo)|add/length), brier_lo_base: ($W|map((.pbl - .lo)*(.pbl - .lo))|add/length), brier_lo_mod: ($W|map((.pml - .lo)*(.pml - .lo))|add/length), sd_x: (($B|map(.x)|add/length) as $m | $B|map((.x - $m)*(.x - $m))|add/length|sqrt), sd_p: (($W|map(.p)|add/length) as $m | $W|map((.p - $m)*(.p - $m))|add/length|sqrt)}' research/claude_architect/reports/CLA-528_scripts/asof528.jsonl
```

A3. Game-level slopes, terciles, stability (Section 3.5). These are the two programs printed in the session: the `game_tot_res`/`terc` pass and the `full/off_part/def_part/placebo/x_vs_tot/before_dec/dec/loto_t_range` pass. Both use the `ols($xs; $ys)` helper from A1 over `group_by(.gid) | map(select(length == 2 and all(.[]; .n_off > 1 and .n_def > 1)) | {d: .[0].d, tms: map(.tm), x: (map(.a_fp_off + .a_fp_def)|add), xo: (map(.a_fp_off)|add), xd: (map(.a_fp_def)|add), y: ((.[0].pts + .[0].opts) - .[0].tot), tot: .[0].tot, ms: (((.[0].pts - .[0].opts) + .[0].sp) | fabs)})`. The leave-one-team-out pass is `[$T[] as $tm | ($G|map(select(.tms|index($tm)|not))) as $H | ols($H|map(.x); $H|map(.y)).t] | [min, max]`.

A4. Game-level walk-forward (Section 3.5): the A2 program with rows `{d: .[0].d, x: (map(.a_fp_off + .a_fp_def)|add), y: ((.[0].pts + .[0].opts) - .[0].tot)}` built per game as in A3, a training minimum of 10 games, and tails at +10 (`1 − phi((10 − p)/sd)`) and −10 (`phi((−10 − p)/sd)`).

A5. Placed-leg join (Section 3.6):

```
cat research/claude_architect/reports/CLA-528_scripts/asof528.jsonl research/claude_architect/reports/CLA-453_scripts/legs453.jsonl | jq -c -n 'def kc: {"JAX":"JAC","WSH":"WAS"}[.] // .; reduce inputs as $r ({A: {}, L: []}; if $r.lg == "NFL" then .A[($r.d) + "|" + ($r.tm|kc)] = $r elif $r.sport == "nfl" then .L += [$r] else . end) | .A as $A | .L[] | ("2026-12-" + (.dt[5:7])) as $dd | (.unit | split("|")[1]) as $pt | (.game[7:]) as $gs | ($gs|length) as $gl | ([$A[$dd + "|" + ($gs[0:2])], $A[$dd + "|" + ($gs[0:3])], $A[$dd + "|" + ($gs[($gl - 2):])], $A[$dd + "|" + ($gs[($gl - 3):])]] | map(select(. != null)) | map(select(((.tm|kc) + (.op|kc)) == $gs or ((.op|kc) + (.tm|kc)) == $gs))) as $C | ($C | map(. as $c | select($pt | startswith($c.tm|kc))) | first) as $me | {tk, sd, cls, d: $dd, gm: .game, y, p: (.mid // .a), me_tm: $me.tm, n_off: $me.n_off, n_def: $me.n_def, x: (if $me == null then null else ($me.a_fp_off + $me.a_fp_def) end), itt: $me.itt, found_game: (($C|length) > 0), gx: (if ($C|length) > 0 then ($C[0].a_fp_off + $C[0].a_fp_def + $C[0].o_fp_off + $C[0].o_fp_def) else null end), gres: (if ($C|length) > 0 then ($C[0].pts + $C[0].opts - $C[0].tot) else null end)}' > research/claude_architect/reports/CLA-528_scripts/nfl_legs528.jsonl
```

Summary: `jq -s -c 'map(select(.p != null and .x != null and (.cls | test("PROP|PROT")))) | map(. + {o: (if .sd == "yes" then .y - .p else .p - .y end), tg: (.d + .me_tm)}) | …'`, which splits at the mean x and groups by `tg`.

A6. MLB one-day start-state table (Section 6):

```
jq -s -c 'map(select(.pn == "1")) | map(. + {k: (.gp + .tb + .inn), abn: (.ab|tonumber), bsn: (.bs|tonumber)}) | group_by(.k) | map(sort_by(.abn) | . as $P | [range(0; length - 1) as $i | {st: (if $P[$i].r2 != "" or $P[$i].r3 != "" then "RISP" elif $P[$i].r1 != "" then "R1_only" else "empty" end), runs: ($P[$i+1].bsn - $P[$i].bsn), o: $P[$i].o}]) | flatten | . as $A | {pa: length, by_state: (group_by(.st) | map({st: .[0].st, n: length, share: (length / ($A|length) * 1000 | round / 1000), p_run_in_pa: ((map(select(.runs > 0))|length) / length * 1000 | round / 1000), mean_runs: (map(.runs)|add/length*1000|round/1000)}))}' research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl
```
