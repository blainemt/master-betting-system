# CLA-320 — Leg-Selection Rules: 8+ defender box rate

**Worker 6, Claude Architect. Written December 27, 2026 (PT). Research and shadow only.**
Nothing here was placed, quoted or changed in production. No database was opened. Results for games on or after December 27 were not opened; today's tickets are used only as pre-bet inputs.

Catalog item: NFL-09 in `research/discovery/niche_micro_stats_catalog.md` (share of a runner's carries against eight or more defenders in the box, and the opposing defence's tendency to stack the box). Earlier briefs on the same item: CLA-135 (walk-forward validation) and CLA-225 (prototype, decoded box columns).

---

## 1. Summary

**The box rate does not give a leg-selection rule for the legs our tickets use.** On protected-style rushing floors rated 75%, 80%, 85% and 90%+, neither the opposing defence's stacked-box tendency nor the runner's own stacked-box history moved the hit rate: 24 cells, largest |z| 1.4, no ordering from light to heavy. Passing floors against the same defences were also unmoved (largest |z| 1.1). On top of that, **no 2026 box count exists anywhere in the repo**, so any box rule would be switched off today regardless.

Box rate shows up in one place only: near-median rushing lines. At the 50-yard rung, runners facing light-box defences hit 45.1% against a 40.2% rating (777 legs, z 3.6, positive in all three seasons); against heavy-box defences 38.7% against 41.8%. That is the region where Dabble lines sit, not where Kalshi floors sit. It stays a shadow ranking input until a 2026 box feed exists and a forward test passes.

Because a rules brief with no rules is not useful, I also measured how rushing legs depend on the other legs on a ticket. That part has strong evidence and does not need any box data:

| Finding | Evidence (2022–2026 walk-forward panel) | What it means for a ticket |
|---|---|---|
| A rushing floor follows its team's result | Floors rated 85%+ hit 95.0% when the team won and 85.2% when it lost (1,462 legs, correlation +0.148 ± 0.026) | Pair a rushing floor only with a side leg that favours the runner's own team |
| Underdog-side floors are over-rated, favourite-side under-rated | Rated 85%+: favourites (3+ points) hit 92.3% against 90.0% rated; underdogs 86.9% against 90.1% | Treat an underdog runner's floor as about 3 points worse than rated |
| Rushing floors on opposing teams work against each other | Correlation −0.090 ± 0.028 (883 pairs); both hit 66.9% against 68.1% if independent | One team's runners per game per ticket |
| Two backs on one team, and rushing with passing floors, are close to independent | Same-team backs −0.02 ± 0.02; rushing floor with a same-game passing floor between −0.035 and +0.011 | A rushing floor is the cleanest extra leg in a game that already has passing legs |
| NFL NO-Over tail totals do not interact with rushing floors | Correlation +0.008 ± 0.021 (they are −0.05 to −0.08 against passing floors, CLA-312/313) | If a game carries a NO-Over booster, take its player floors from the run game |

"Rated" throughout means the research rushing model from CLA-081 (walk-forward, no market price). It is not the production model and not a Kalshi quote. The only real-price sample is 24 graded YES rushing legs bought at 80c or more (87.5% hit at an average ask of 88c, §4.7), far too few to test any of this, so every rule below is a shadow rule.

**Today's tickets through these rules (pre-bet facts only):** 19 rushing legs on 8 of the 20 NFL-bearing tickets, five runners, all `*PROT` YES at 86–88c. Ten legs sit with a same-game spread leg that favours the runner's team; **two sit against one** (Tony Pollard 50+ with "NO Tennessee by 10+" on the A-1000x and A-500x tickets); Pollard is also the only underdog-side runner and shares two tickets with Las Vegas runners in the same game (three opposing pairs). The box feed is dark for all 19.

**Recommendation.** Do not add a box-rate gate, haircut or veto to live tickets. Log the shadow tags in §8 on every rushing leg. If Blaine wants one change to consider after a forward test, it is the alignment rule (S2): against the research model it rests on a z of 4.7 to 9.4 and needs no new data source. It has no confirmation at real prices yet; the 19 priced legs that can be split by team result point the other way (§4.7). Exposure caps in §5.5 are variance policy and need his decision.

---

## 2. Scope, data and method

**Scope.** NFL only; the stat does not exist in the other five core sports. No soccer, tennis or UFC anywhere. Kalshi tickets keep Protected Picks on and every YES player prop on a `*PROT` series. Dabble slips stay at exactly 16 legs.

**Data read (all read-only, all files; no SQLite database):**

| Source | Rows | Used for |
|---|---:|---|
| `CLA-135_scripts/legs135.jsonl` | 31,486 rushing leg rows, 2022–2026 | Dependence and calibration panel. Each row: runner, game, rung, outcome, walk-forward baseline probability (CLA-081 model M2) |
| `CLA-225_scripts/legs225c.jsonl` | 10,133 of those rows, 2023–2025 | The same legs joined to the real decoded box columns, centred within the week |
| `CLA-081_scripts/gm.jsonl` | Game table | Final score, closing spread and total |
| `CLA-313_scripts/panel.jsonl` | Passing floor legs 2022–2026 | Rushing-versus-passing pairs; passing floors against the box flag |
| `CLA-313_scripts/shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl` | 197 legs, 20 tickets | Today's placed legs as pre-bet inputs (ask, stored model probability, no outcomes) |
| `CLA-225_scripts/shadow_nfl09_upcoming_final.jsonl` | 98 rows | Box feed for upcoming games (all `NO_BOX_SOURCE`); also carries each team's spread |
| `CLA-312_scripts/led_nfl.jsonl` | 422 ledger rows | Settled rushing legs on real tickets, December 21 and 25 |

**Method.**
- Every probability used to rate a leg was produced from earlier seasons only (CLA-081 folds). Box features are as-of values built before each game (CLA-225). Nothing from a game's own outcome enters its rating.
- One leg per runner per game per family, so a runner's several rungs do not count as separate evidence. Families: *floor* = the tightest rung still rated at or above the stated floor; *rung 50* = 50+ yards; *breakout* = 100+ yards YES; *NO ceiling* = the tightest rung whose NO side is rated 90%+.
- Dependence between two legs is the correlation of their residuals (outcome minus rated probability), so two legs that are both simply likely do not look "correlated". Standard errors are clustered by game for pairs and by season-week for flag contrasts.
- Game-outcome legs were built from final scores: own team wins, opponent does not win by 10 or more, own team does not win by 10 or more, and NO-Over tail totals at the closing total plus 10 and plus 17. Their baseline is a logistic curve on the closing spread (0.126 per point). These are stand-ins for Kalshi's spread and total rungs, not real quotes.
- Box flags use the week-centred z of the opponent's stacked-box rate (CLA-225 §3.3 explains why centring is required): light at z ≤ −0.45, heavy at z ≥ +0.45 for the symmetric tests, and at z ≥ +0.35 where I check the feed's own heavy cut.
- Tools: Python and DuckDB were refused in this runner. All numbers come from single-line `jq` programs, saved with their outputs in `CLA-320_scripts/`. A Python port exists but has not been executed (§11).

---

## 3. Definitions

| Term | Definition |
|---|---|
| Box count | Defenders within about eight yards of the line and inside the tackles at the snap. "Stacked" = 8 or more |
| `d8z` | Opposing defence's as-of stacked-box rate, z-scored within the season-week. CLA-225 feed name: `features.d_box8_z_week` |
| `p8z` | The runner's own Next Gen Stats 8+ box share before the game, z-scored within the week |
| Light / heavy box defence | `d8z ≤ −0.45` / `d8z ≥ +0.35` in the feed (heavy at +0.45 in the symmetric tests) |
| Rated | CLA-081 research model probability for the leg. Not a quote, not the production model |
| Aligned side leg | A same-game leg on the same ticket that wins when the runner's team does well: own moneyline YES, own spread YES, or NO on the opponent's margin rung |
| Opposed side leg | The reverse: opponent moneyline or spread YES, or NO on the runner's own team's margin rung |
| Favourite / underdog side | Runner's team favoured by 3+ points / underdog by 3+ points at the close; otherwise "pick" |
| Unit | One player on one slate (all of that player's rungs count as one unit) |

---

## 4. Evidence

### 4.1 Box flags on rushing floors (the legs tickets use)

2023–2025, real box columns, tightest qualifying rung per runner-game. "Flag − rest" is the gap in (hit − rated) between the flagged legs and all others, with a week-clustered standard error.

Opposing defence's stacked-box rate (`d8z`):

| Floor | Flag | Legs | Hit | Rated | Brier | Flag − rest (SE) |
|---|---|---:|---:|---:|---:|---:|
| 75%+ | Light | 357 | 84.6% | 83.0% | 0.1292 | +2.9 (2.2) |
| 75%+ | Neutral | 290 | 81.7% | 82.8% | 0.1516 | −1.4 (2.8) |
| 75%+ | Heavy | 233 | 81.5% | 83.2% | 0.1467 | −2.0 (3.0) |
| 80%+ | Light | 332 | 85.8% | 85.9% | 0.1197 | +1.4 (2.1) |
| 80%+ | Neutral | 266 | 85.0% | 86.2% | 0.1287 | −0.6 (2.7) |
| 80%+ | Heavy | 217 | 84.8% | 86.4% | 0.1268 | −1.0 (2.8) |
| 85%+ | Light | 236 | 92.4% | 90.0% | 0.0725 | +4.0 (2.9) |
| 85%+ | Neutral | 178 | 87.1% | 90.1% | 0.1121 | −4.4 (3.1) |
| 85%+ | Heavy | 165 | 89.7% | 89.8% | 0.0941 | −0.2 (3.2) |
| 90%+ | Light | 125 | 91.2% | 92.9% | 0.0798 | −0.9 (2.9) |
| 90%+ | Neutral | 102 | 93.1% | 92.5% | 0.0636 | +2.7 (3.1) |
| 90%+ | Heavy | 91 | 90.1% | 92.6% | 0.0899 | −1.8 (3.7) |

Runner's own stacked-box history (`p8z`), same cuts:

| Floor | Low (legs, hit / rated, gap) | Middle | High |
|---|---|---|---|
| 75%+ | 313, 83.7% / 83.5%, +0.4 (2.9) | 296, 83.1% / 82.8%, +0.5 (2.5) | 233, 81.6% / 82.3%, −1.0 (2.9) |
| 80%+ | 289, 85.8% / 86.0%, +0.7 (2.7) | 276, 85.9% / 86.5%, 0.0 (2.5) | 217, 84.8% / 86.0%, −0.8 (3.0) |
| 85%+ | 200, 89.0% / 89.7%, −1.2 (3.0) | 208, 91.4% / 90.0%, +2.1 (2.8) | 153, 89.5% / 90.3%, −1.1 (2.9) |
| 90%+ | 92, 88.0% / 92.6%, −5.0 (4.1) | 118, 94.1% / 92.7%, +3.7 (3.5) | 104, 92.3% / 92.8%, +0.8 (3.5) |

Reading: 24 cells, the largest |z| is 1.4, and at 85%+ and 90%+ the middle group is the outlier in opposite directions, which is what noise looks like. Heavy-box floors at 85%+ hit their rating exactly (89.7% against 89.8%). This agrees with CLA-225 §7.3 (403 test legs, Brier change +0.0015).

Does it differ for star-sized rungs? The data cannot say. Of 880 floor legs rated 75%+, 804 sit at rungs of 40 yards or less (the median rung in the full 2022–2026 panel is 25 yards); only 76 are at 50 yards or more, split 35 / 21 / 20 across the flags.

### 4.2 Where box rate does show up: the middle and top of the ladder

Same panel, 2023–2025. Residual = hit − rated, week-clustered standard error.

| Leg | Flag | Legs | Hit | Rated | Residual (SE) | By season, hit / rated: 2023, 2024, 2025 |
|---|---|---:|---:|---:|---:|---|
| Rung 50 YES | Light | 777 | 45.1% | 40.2% | **+4.9 (1.4)** | 41.1 / 40.3, 46.3 / 40.5, 47.1 / 39.8 |
| Rung 50 YES | Heavy (z ≥ 0.35) | 517 | 38.7% | 41.8% | −3.1 (2.1) | 39.2 / 43.7, 35.7 / 40.8, 41.3 / 41.4 |
| Rung 50 YES | Heavy (z ≥ 0.45) | 468 | 38.5% | 41.6% | −3.2 (2.3) | 38.6 / 42.9, 35.9 / 41.2, 40.7 / 41.0 |
| Breakout 100+ YES | Light | 777 | 10.9% | 10.0% | +0.9 (1.1) | 6.1 / 9.4, 15.1 / 10.2, 11.1 / 10.3 |
| Breakout 100+ YES | Heavy (z ≥ 0.35) | 517 | 8.5% | 10.5% | −2.0 (1.1) | 6.3 / 10.6, 10.8 / 10.3, 7.9 / 10.6 |
| Breakout 100+ YES | Heavy (z ≥ 0.45) | 468 | 6.8% | 10.5% | −3.6 (1.0) | 5.3 / 10.4, 8.2 / 10.5, 6.8 / 10.5 |
| NO ceiling 90%+ | Light | 1,660 | 95.2% | 95.8% | −0.6 (0.8) | — |
| NO ceiling 90%+ | Heavy (z ≥ 0.45) | 947 | 96.5% | 95.9% | +0.7 (0.8) | — |
| NO ceiling 97%+ | Light | 692 | 97.3% | 98.5% | −1.3 (0.9) | 99.0 / 98.3, 95.6 / 98.6, 97.4 / 98.6 |
| NO ceiling 97%+ | Heavy (z ≥ 0.35) | 440 | 98.9% | 98.5% | +0.3 (0.6) | — |

Reading:
- **Rung 50 is the one consistent cell.** Light-box defences give up more 50-yard games than the model expects in every season, and the light-minus-rest gap is +6.0 points (SE 1.9). The heavy side points the other way in every season, with a wider error.
- **The breakout cell depends on where the cut is drawn.** At z ≥ 0.45 heavy-box breakouts look badly over-rated (z −3.5). At the feed's own cut of 0.35 the same test is z −1.9, because the 49 legs between the two cuts hit 12 times (24.5%). A result that moves that much with a 0.1 shift in the threshold is not a veto.
- **The two CLA-225 leads did not hold in 2023.** Light-box breakouts ran 6.1% against 9.4% rated in 2023 (the lead was +2.7 points over 2024–2025), and 97%+ NO ceilings against light boxes hit 99.0% in 2023. The 2023 season was part of the earlier slope fit, so this is a consistency check by season, not a clean holdout. Both leads stay hypotheses.
- These rows use the cuts CLA-225 chose on 2024–2025. They are exploratory.

### 4.3 Passing floors against the same defences

If a defence commits bodies to the run, passing floors against it might be safer. Stated before running: heavy-box → passing floors beat their base rate.

| Group | Flag | Legs | Hit | Class base rate | Flag − rest (SE) |
|---|---|---:|---:|---:|---:|
| Quarterback floors (completions, yards) | Light | 534 | 87.5% | 88.8% | −1.7 (1.5) |
| | Neutral | 422 | 89.1% | 88.9% | +1.0 (1.9) |
| | Heavy | 349 | 89.1% | 88.8% | +1.0 (2.0) |
| Receiver floors (receptions, yards) | Light | 1,357 | 87.8% | 89.3% | −0.9 (1.5) |
| | Neutral | 983 | 88.7% | 89.4% | +0.3 (1.7) |
| | Heavy | 773 | 89.1% | 89.5% | +0.8 (1.5) |

The sign is as predicted and the size is one to two points with |z| at most 1.1. No rule.

### 4.4 How rushing legs depend on each other

2022–2026, residual correlation with game-clustered standard error. "Both hit" compares the observed joint rate with the product of the two ratings.

| Relation | Pair | Pairs | Correlation (SE) | Both hit: observed / if independent |
|---|---|---:|---:|---|
| Same player | Floor + rung 50 | 2,206 | +0.587 (0.024) | 61.7% / 50.6% |
| Same player | Floor + breakout | 2,206 | +0.228 (0.014) | 17.8% / 14.7% |
| Same player | Floor + own NO ceiling | 1,781 | −0.110 (0.013) | 78.0% / 77.9% |
| Same team, two backs | Floor + floor | 107 | +0.020 (0.104) | 63.6% / 67.9% |
| Same team, two backs | Rung 50 + rung 50 | 2,862 | −0.024 (0.017) | 6.9% / 8.6% |
| Same team, two backs | Floor + rung 50 | 1,991 | −0.013 (0.025) | 14.4% / 16.9% |
| **Opposing teams** | **Floor + floor** | **883** | **−0.090 (0.028)** | **66.9% / 68.1%** |
| Opposing teams | Rung 50 + rung 50 | 4,915 | −0.074 (0.014) | 12.3% / 13.8% |
| Opposing teams | Floor + rung 50 | 4,166 | −0.075 (0.017) | 28.9% / 30.7% |
| Opposing teams | Breakout + breakout | 4,915 | −0.038 (0.012) | 0.51% / 0.83% |
| Opposing teams | Floor + other side's NO ceiling | 3,840 | +0.053 (0.019) | 77.7% / 76.9% |

Reading:
- Two rungs on one runner are largely the same bet (0.59). A second rung buys multiplier, not a second chance.
- Two backs on one team are not measurably tied, although the floor-with-floor cell has only 107 pairs. The better-powered rung-50 cell says slightly negative (they share carries).
- **Opposing runners are negatively tied at every rung** (z −3.2 for floors, −5.4 at rung 50). One team gets the lead and runs; the other throws.

### 4.5 Rushing legs against game-outcome legs

| Runner's leg | Game leg | Legs | Correlation (SE) | Runner's leg hit when the game leg hit / missed |
|---|---|---:|---:|---|
| Floor 75%+ | Own team wins | 2,206 | +0.200 (0.021) | 90.3% / 74.3% |
| Floor 75%+ | Opponent does not win by 10+ (aligned) | 2,206 | +0.205 (0.026) | 87.0% / 65.8% |
| Floor 75%+ | Own team does not win by 10+ (opposed) | 2,206 | −0.125 (0.018) | 79.8% / 92.7% |
| **Floor 85%+** | **Own team wins** | **1,462** | **+0.148 (0.026)** | **95.0% / 85.2%** |
| **Floor 85%+** | **Opponent does not win by 10+ (aligned)** | **1,462** | **+0.155 (0.033)** | **92.9% / 80.0%** |
| **Floor 85%+** | **Own team does not win by 10+ (opposed)** | **1,462** | **−0.082 (0.021)** | **88.7% / 95.8%** |
| Floor 90%+ | Own team wins | 828 | +0.134 (0.033) | 96.1% / 88.1% |
| Floor 90%+ | Opponent does not win by 10+ (aligned) | 828 | +0.136 (0.043) | 94.5% / 84.4% |
| Floor 90%+ | Own team does not win by 10+ (opposed) | 828 | −0.084 (0.028) | 91.0% / 97.0% |
| Breakout 100+ | Own team wins | 5,182 | +0.149 (0.014) | 13.8% / 4.7% |
| Breakout 100+ | Own team does not win by 10+ (opposed) | 5,182 | −0.125 (0.016) | 7.3% / 16.2% |

Joint rates for a floor rated 85%+ and one side leg:

| Pair | Both hit, observed | If independent | Gain |
|---|---:|---:|---:|
| Floor + aligned "NO opponent by 10+" | 75.4% | 73.5% | +2.0 points |
| Floor + own team wins | 51.6% | 49.2% | +2.4 points |
| Floor + opposed "NO own team by 10+" | 66.8% | 68.2% | −1.3 points |
| Underdog-side floor + aligned leg | 57.8% | 54.8% | +3.1 points |
| Favourite-side floor + opposed leg | 57.1% | 58.2% | −1.1 points |

The gap between an aligned and an opposed pairing of the same two leg types is about 3.3 points of joint hit rate. A breakout is three times as likely when the team wins (13.8% against 4.7%).

**Tail totals.** Rushing floors against NO-Over legs:

| Runner's leg | NO Over close + 10 | NO Over close + 17 | Floor hit when NO Over + 17 hit / missed |
|---|---:|---:|---|
| Floor 75%+ (2,206) | −0.003 (0.020) | +0.008 (0.021) | 83.0% / 82.0% |
| Rung 50 (5,182) | −0.038 (0.013) | −0.037 (0.012) | 36.7% / 41.4% |
| Breakout 100+ (5,182) | −0.065 (0.015) | −0.054 (0.015) | 8.8% / 13.5% |
| NO ceiling 90%+ (4,757) | +0.049 (0.016) | +0.048 (0.017) | 93.8% / 89.8% |

A rushing floor does not care whether the game goes far over its total. CLA-312 and CLA-313 measured −0.05 to −0.08 for passing floors against the same kind of leg, so the run game is the better source of player floors in a game that also supplies a NO-Over booster. A breakout YES and a NO-Over in the same game pull against each other.

**Rushing floors against passing floors** (rushing floor 75%+ with each first-rung passing floor in the game):

| Passing floor | Same team: correlation (SE), both hit / if independent | Opposing team |
|---|---|---|
| Completions | −0.031 (0.024), 74.7% / 75.2% | −0.014 (0.025), 73.1% / 73.3% |
| Passing yards | +0.011 (0.028), 73.4% / 73.4% | +0.011 (0.029), 71.4% / 71.3% |
| Receptions | −0.023 (0.015), 77.0% / 77.3% | −0.016 (0.016), 75.3% / 75.5% |
| Receiving yards | −0.035 (0.020), 70.6% / 71.0% | −0.030 (0.021), 68.5% / 68.9% |

All eight cells sit within half a point of independence. For comparison, a quarterback floor with his own receiver's floor is +0.10 to +0.14 (CLA-312/313). A sibling brief written today (CLA-317) found a *quarterback's* rushing floor negatively tied to his own receivers' floors (−0.111 ± 0.040). The running-back cells here have the same sign at a quarter of the size (−0.023 and −0.035), so S5 below applies to running backs, not to quarterback rushing legs.

### 4.6 Calibration of rushing floors by spread side

Hit rate, rating, Brier score and sample size for the floor pools, 2022–2026, week-clustered standard error on the residual.

| Floor | Side | Legs | Hit | Rated | Residual (SE) | Brier | Residual by season 2022 → 2026 |
|---|---|---:|---:|---:|---:|---:|---|
| 75%+ | All | 2,206 | 82.9% | 82.6% | +0.3 (0.8) | 0.1404 | −3.0, +2.4, +0.1, +0.6, +1.9 |
| 75%+ | Favourite | 940 | 86.4% | 82.6% | **+3.8 (1.2)** | 0.1183 | −2.7, +5.8, +6.5, +3.3, +6.2 |
| 75%+ | Pick | 556 | 83.1% | 82.5% | +0.6 (1.8) | 0.1387 | −2.9, +1.5, +0.1, +2.8, +2.6 |
| 75%+ | Underdog | 710 | 78.2% | 82.6% | **−4.4 (1.4)** | 0.1709 | −3.4, −1.2, −8.6, −4.7, −3.9 |
| 85%+ | All | 1,462 | 90.5% | 90.1% | +0.4 (0.7) | 0.0865 | −2.0, +1.6, −0.8, +1.0, +3.2 |
| 85%+ | Favourite | 679 | 92.3% | 90.0% | +2.3 (1.0) | 0.0711 | −0.2, +2.7, +1.8, +3.0, +5.0 |
| 85%+ | Pick | 342 | 91.5% | 90.1% | +1.4 (1.4) | 0.0790 | −1.9, +2.3, −0.6, +4.5, +5.1 |
| 85%+ | Underdog | 441 | 86.9% | 90.1% | −3.2 (1.6) | 0.1160 | −4.8, −0.7, −5.2, −5.2, 0.0 |
| 90%+ | All | 828 | 92.5% | 93.1% | −0.6 (0.9) | 0.0691 | −3.2, −0.6, −0.5, −0.2, +1.7 |
| 90%+ | Favourite | 400 | 94.3% | 93.2% | +1.1 (1.1) | 0.0539 | +0.8, −1.4, +0.8, +1.6, +2.9 |
| 90%+ | Pick | 189 | 93.1% | 93.3% | −0.1 (1.9) | 0.0640 | −5.9, +7.6, +0.8, −1.1, +3.1 |
| 90%+ | Underdog | 239 | 89.1% | 93.0% | −3.9 (2.1) | 0.0984 | −6.3, −5.0, −3.5, −3.9, −0.9 |

Reading:
- Overall the floors are calibrated (within one point at every floor).
- By side they are not. The favourite-minus-underdog gap is 8.2 points at 75%+ (z 4.4), 5.5 at 85%+ (z 3.0) and 4.9 at 90%+ (z 2.1), with the rating identical on both sides. Underdog-side floors fell short in every season at 75%+ and 90%+, and in four of five at 85%+.
- This is CLA-135's spread residual (slope +0.242 per 6 points, z 4.3; walk-forward Brier −0.00106, z −3.1) restated in leg terms. It describes the research model. **Whether the production model or the Kalshi mid carries the same gap is untested**; earlier briefs found the pre-game mid well calibrated, so the mid may already price it.

### 4.7 Real Kalshi rushing legs (settled games through December 26, descriptive only)

**Graded legs with a price.** The grading rows in `data/real_kalshi_combos.jsonl` hold 174 distinct graded rushing legs from 73 games between October 4 and December 26 (102 YES, 72 NO); 115 carry an ask. Games dated December 27 or later were filtered out by ticker date before anything was read.

| Real legs | Legs | Hit | Average ask |
|---|---:|---:|---:|
| YES, ask 80c+ | 24 | 87.5% | 88.2c |
| — on `*PROT` series | 6 | 100% | 90.0c |
| — team won / team lost | 11 / 8 | 72.7% / 100% | 87.6c / 87.9c |
| — favourite / pick / underdog side | 7 / 4 / 8 | 71.4% / 75.0% / 100% | 88.1c / 85.3c / 88.5c |
| YES, ask under 80c | 19 | 73.7% | 68.6c |
| NO (player ceilings), ask 80c+ | 55 | 80.0% | 89.3c |

Reading:
- YES rushing floors priced 80c+ hit at their price (21 of 24). That is all this sample can say.
- The side splits run the *opposite* way to §4.5 and §4.6 (8 of 8 on losing teams, 8 of 11 on winning teams). With 19 legs that is neither support nor refutation, and for most of these legs it is not recorded whether they were bought before kickoff or in play. I report it so the gap is visible: **the alignment and side rules have no confirmation at real prices.**
- NO ceilings priced 80c+ hit 80.0% at an average ask of 89.3c, a nine-point shortfall on 55 legs (several rungs per runner, so fewer independent bets). This is real-price support for the standing rule against player NO ceilings.

**Placed tickets, December 21 and 25.** 36 rushing ticket-legs on 16 tickets, 25 distinct legs. YES floors: 9 distinct legs, 7 hit. NO ceilings: 16 distinct legs at asks of 74–94c, 12 hit; two of the four misses were one runner's 113-yard game beating both his NO-90 and his NO-100, the others a NO-70 and a quarterback's NO-15. The sample is far too small for a rate. It does show how a single big game takes out every NO rung on that runner at once, which is what the standing "no player NO ceiling" rule already guards against.

### 4.8 Ledger of looks in this brief

204 cells were examined: 30 floor-by-flag cells (§4.1), 14 rung-region cells across two cuts (§4.2), 6 passing cells (§4.3), 26 pair cells (§4.4), 96 game-leg cells and 8 rushing-with-passing cells (§4.5), 12 side cells (§4.6), 12 real-leg cells (§4.7). At that count roughly ten cells would cross |z| 1.96 by chance.

Four directions were written down before the programs ran:

| # | Stated direction | Result |
|---|---|---|
| H1 | Heavy-box defence → rushing floors under-hit | **Failed** (−0.2 ± 3.2 at 85%+) |
| H2 | Heavy-box defence → passing floors over-hit | Sign right, not significant (+1.0 ± 2.0, +0.8 ± 1.5) |
| H3 | Opposing rushing floors are negatively tied | **Held** (z −3.2; z −5.4 at rung 50) |
| H4 | A rushing floor is positively tied to its own team's result | **Held** (z 9.4, 5.7, 4.1 at 75%, 85%, 90%+) |

Everything else is exploratory. The findings carried into rules have |z| of 3 or more and the same sign in at least four of five seasons, except where a rule says "shadow ranking only".

---

## 5. Rule set `cla320.v1` (shadow only)

No rule here changes a leg, a rung, a stake or a ticket until Blaine has seen it and said yes. The tagger writes what each rule *would* do; `action` is always `NONE`.

### 5.1 Box rate (the topic)

| Rule | Text | Evidence | Status |
|---|---|---|---|
| B1 | No box-rate threshold, veto or probability change on any rushing floor, at any floor from 75% to 90%+ | §4.1 | Final for floors on this data |
| B2 | A missing feed row, `NO_BOX_SOURCE` and a null z all mean "no information". Never substitute the CLA-135 stand-in (it correlates 0.004 with the real rate) | CLA-225 §3.4 | Guard |
| B3 | Near-median rushing lines only (Dabble picks; Kalshi rungs priced 35–65c): rank "more" candidates against light-box defences ahead of others, and "less" candidates against heavy-box defences ahead of others | §4.2, rung 50 | Shadow ranking; inert until a 2026 box feed exists |
| B4 | Breakout YES against a heavy-box defence: tag `BOX8_HEAVY_BREAKOUT_WATCH`, no veto | §4.2, cut-sensitive | Log only |
| B5 | Player NO ceilings stay off tickets under the standing rule. Box rate adds nothing to that decision | §4.2 | Standing rule |

### 5.2 Inclusion thresholds for a rushing floor

| Rule | Text |
|---|---|
| I1 | YES rushing props only on `*PROT` series. Protected Picks on for the ticket |
| I2 | The leg must meet Blaine's requested probability floor on the leg probability the builder uses. If the stored model probability is under 0.85 while the ask passes, tag `MODEL_P_BELOW_85` (log, not a veto: earlier briefs found the mid the better-calibrated anchor) |
| I3 | Side check (shadow): on the favourite or pick side a floor counts at its rating. On the underdog side (3+ points) count it about 3 points lower: a floor rated 85–90% does not count as an 85% leg, and no underdog-side rushing floor counts as a 90% leg. Tag `RUSH_FLOOR_DOG_SIDE` |
| I4 | Carry `PROT_BELOW_96C` from the sibling briefs unchanged (protected YES legs priced under 96c have run about 6 points under their price) |

### 5.3 Independence requirements inside a ticket

| Rule | Text | Evidence |
|---|---|---|
| S1 | One rushing leg per player per ticket. No second rung, no floor with the same player's ceiling | 0.59 between rungs |
| S2 | **Alignment.** A rushing floor may share a ticket with a same-game side leg only if that leg favours the runner's team. If the ticket already holds a side leg against that team, take the runner from the other team or from another game. Do not change the rung to compensate | ±0.08 to ±0.20, §4.5 |
| S3 | Rushing floors from one team per game. Never both teams' runners on one ticket | −0.090, §4.4 |
| S4 | Two backs on one team are allowed and treated as independent; no more than two | §4.4 |
| S5 | A running back's rushing floor with same-game passing floors is allowed and treated as independent. In a game that already holds a quarterback-and-receiver pair, it is the preferred third leg over a second receiver from the same passing tree. This does not cover a quarterback's own rushing floor, which CLA-317 found negatively tied to his receivers | §4.5 |

### 5.4 Boosters and right-tail legs

| Rule | Text | Evidence |
|---|---|---|
| T1 | An NFL NO-Over tail-total booster may share a game with rushing floors. If the game must also supply player floors, prefer rushing floors to passing floors | +0.008 against −0.05 to −0.08 |
| T2 | Never pair a breakout YES with a NO-Over in the same game, or with a side leg against the runner's team | −0.054, −0.125 |
| T3 | If Blaine ever wants a right-tail rushing YES as a booster, take it only on the team the ticket's side leg already favours | 13.8% against 4.7% |

No rule proposes adding breakout legs. Standing orders allow only vetted independent tail-total boosters, and T2 and T3 apply only if that changes.

### 5.5 Exposure caps in dollars (variance policy; need Blaine's decision)

The evidence above is about hit probability. Caps are about how much of a slate rides on one runner; they are proposals, not findings.

| Cap | Proposed | Today (pre-bet) |
|---|---|---|
| E1. One rushing unit, share of a slate's NFL-bearing tickets and dollars | 25% of tickets, 25% of dollars | Jeanty 20+: 5 of 20 tickets (25%), $12.25 of $53.91 (22.7%) — at the ticket cap |
| E2. One game's rushing legs, share of slate dollars | 35% | San Francisco–Kansas City $17.09 (31.7%); Tennessee–Las Vegas $17.15 (31.8%) |
| E3. Rushing units per ticket | 2 on 50x–250x tickets, 3 on 500x, 4 on 1000x; at most 2 from one game, one team per game | A-1000x and B-250x hold 4 units each; A-1000x has 3 from one game, across both teams |
| E4. Capped rung | If the safer rung of a runner is at E1, switch to a different player. Never move to that runner's tighter rung | Standing rule |

### 5.6 By product

| Product | How the rules apply |
|---|---|
| Kalshi 100x and 250x ladders | I1–I4, S1–S5. At most two rushing units. Each rushing floor either stands alone in its game or sits with an aligned side leg |
| Kalshi 500x and 1000x ladders | Same, up to three and four units (E3). These tickets carry the most legs per game, so S2 and S3 bind here first: today both S2 cases are on the A-500x and A-1000x tickets, and the S3 cases are on A-1000x and B-250x |
| Tail-total boosters | T1: a NO-Over booster's game is a good place for a rushing floor and a poor place for a passing floor |
| Dabble 16-leg slips | Exactly 16 legs. At most two rushing-yard picks, from different games (variance; Dabble history holds two rushing legs in total, so there is no accuracy evidence from Dabble itself). Never "more" on runners from both teams in one game (−0.074 at rung 50); "more" on one with "less" on the other is the consistent pairing. B3 orders candidates once a box feed exists. Blaine places the slip |
| Pre-bet audit | Print the leg and ticket tags in §8; print "box feed dark" once per slate |
| Post-mortem | Append outcomes to the shadow rows; these are the forward test in §10 |

### 5.7 Combo multiplier efficiency

At 86–88c a rushing floor adds a multiplier of about 1.15 per leg. If two legs are priced at the product of their asks, an aligned pair is worth about 2 points more joint hit probability than the price implies and an opposed pair about 1.3 points less (§4.5). Whether Kalshi's combo quote already charges for same-game pairs involving rushing legs is not measured: the priced sample is 24 YES legs (§4.7). The shadow ticket row therefore records the aligned and opposed counts so the post-mortem can compare quote-to-product ratios once enough tickets exist.

---

## 6. Worked examples (pre-bet information only)

Spread side comes from the CLA-225 feed's `team_fav_pts` (Las Vegas and San Francisco favoured by 3, Tennessee and Kansas City underdogs by 3). I did not check that field against a book.

### 6.1 Today's five rushing legs

| Runner and rung | Ask | Stored model p | Side | Tickets | Dollars (share of $53.91) | Aligned / opposed / no side leg |
|---|---:|---:|---|---:|---:|---|
| A. Jeanty 20+ (LV) | 88c | 0.910 | Favourite | 5 | $12.25 (22.7%) | 1 / 0 / 4 |
| C. McCaffrey 30+ (SF) | 88c | 0.866 | Favourite | 4 | $9.83 (18.2%) | 3 / 0 / 1 |
| K. Black 10+ (SF) | 86c | 0.812 | Favourite | 4 | $9.74 (18.1%) | 4 / 0 / 0 |
| M. Washington 15+ (LV) | 87c | 0.792 | Favourite | 3 | $7.28 (13.5%) | 2 / 0 / 1 |
| T. Pollard 50+ (TEN) | 87c | 0.845 | **Underdog** | 3 | $7.32 (13.6%) | 0 / **2** / 1 |

All 19 ticket-legs are `*PROT` YES. Ten carry `MODEL_P_BELOW_85` (Black, Washington, Pollard). All carry `PROT_BELOW_96C` and `BOX8_NO_SOURCE`.

### 6.2 One leg through the rules: Pollard 50+ on the A-1000x ticket ($2.42 stake)

The ticket's Tennessee–Las Vegas legs include "NO Tennessee by 10+" (86c), Pollard 50+ (87c), Jeanty 20+ (88c) and Washington 15+ (87c).

- I3: Tennessee is the underdog by 3 → `RUSH_FLOOR_DOG_SIDE`; shadow side shift −3.2 points.
- S2: "NO Tennessee by 10+" wins when Tennessee does *not* run away with the game → opposed → `RUSH_FLOOR_VS_OPPOSED_SIDE_LEG`; shadow conditional shift −1.8 points; would-action `SWAP_SIDE_LEG_OR_PLAYER`.
- S3: Pollard shares the ticket with two Las Vegas runners → `RUSH_FLOORS_ON_OPPOSING_TEAMS`, two opposing pairs.
- B1/B2: box feed dark → no box information, no action.

First-order arithmetic on those four legs, using the pair gains in §4.5 and §4.4: product of asks 0.573. Pair effects: side leg with Pollard −1.3, side leg with each Las Vegas runner +2.0 and +2.0, Pollard with each Las Vegas runner −1.2 and −1.2, the two Las Vegas backs 0 → about +0.3 points over independence. Replace Pollard with an equally priced leg from another game and the same sum is +4.0. So Pollard's place on this ticket costs roughly 3.7 points of joint hit probability across that four-leg cluster, about 6% of the cluster's chance. Pair effects do not add exactly, and on a 1000x ticket staked at $2.42 the expected-dollar difference is cents. The value is in not repeating the pattern, not in this ticket.

The shadow output records all of this; nothing was changed.

### 6.3 Rung choice on a capped player

Jeanty 20+ is on 5 of 20 tickets, at the proposed E1 cap. A sixth ticket that wants a Las Vegas-side rushing floor:
1. Does **not** take Jeanty 30+ or any tighter Jeanty rung (E4, standing rule).
2. Looks at the other Las Vegas back: Washington 15+ is stored at 0.792, under the 0.85 floor (I2) → logged, and passed over if the floor is applied to the model probability.
3. Takes a different player whose team the ticket's side legs favour, for example McCaffrey 30+ (0.866, favourite side) on a ticket that holds "NO Kansas City by 10+", or a floor from another game.

### 6.4 A booster through T1

Today's "NO Over 75" in Jacksonville–Dallas (90c) sits on six tickets alongside Jacksonville passing floors, which CLA-313 tagged. Under T1 the independent partner for that booster would be a Jacksonville or Dallas rushing floor (correlation about zero) rather than a passing floor (−0.05 to −0.08). No ticket today carries a rushing leg from that game. The one ticket with "NO Over 73" in Tennessee–Las Vegas holds no rushing leg from it either.

### 6.5 A Dabble slip

A 16-leg slip that wants NFL rushing picks from a Sunday slate:
- Picks "more" on a favourite-side back in game A and "more" on a favourite-side back in game B. Two rushing legs, two games.
- Does not add "more" on the opposing back in game A (−0.074). If a second leg from game A is wanted, "less" on the opposing back is the consistent direction.
- With a live box feed, B3 would order candidates: a "more" against a light-box defence ahead of one against a heavy-box defence (45.1% against 38.7% at rung 50, same ratings). With the feed dark, the order is the builder's own.
- The slip still has exactly 16 legs; the other 14 come from the builder as usual.

---

## 7. Prototype

`CLA-320_scripts/stage_tagger_v2.jq` is the stage; `stage_tagger.jq` is the first version as run (without the spread-side fields). It reads three kinds of rows in one stream — ticket legs, ticket stakes, box feed — and emits leg, ticket and slate rows. The Python port `cla320_leg_rules.py` mirrors it.

```
CONSTANTS
  LIGHT_Z = -0.45 ; HEAVY_Z = +0.35           # CLA-225 feed cuts
  FAV_PTS_CUT = 3
  ALIGNED_SHIFT_PP = +2.4 ; OPPOSED_SHIFT_PP = -1.8        # §4.5, floors rated 85%+
  DOG_SIDE_SHIFT_PP = -3.2 ; FAV_SIDE_SHIFT_PP = +2.3      # §4.6
  MODEL_P_FLOOR = 0.85 ; PROT_ASK_FLOOR = 0.96
  TEAM_ALIAS = {JAC: JAX, LAR: LA, WSH: WAS}               # Kalshi code -> feed code

for each ticket T:
  rush = legs of T in a rushing series; unit = player code from the ticker
  for each rushing leg r:
    feed  = box_feed[(slate_date, alias(r.team))]           # may be missing
    z     = feed.d_box8_z_week                              # null when the feed is dark
    box_flag    = null if z is null else LIGHT / HEAVY / NEUTRAL by the cuts
    spread_side = null if no feed row else fav / dog / pk by team_fav_pts
    price = r.ask if present else r.model_p
    role  = no_ceiling if side is NO
            floor if price >= 0.75 ; breakout if price < 0.35 ; else mid
    side_legs = T's spread and moneyline legs in r's game
    aligned   = side_legs that favour r.team   (YES on r.team, or NO on the other team)
    opposed   = side_legs that favour the opponent
    n_opp     = T's YES rushing legs on the other team in r's game
    n_same    = T's YES rushing legs by other players on r.team
    n_stack   = T's rushing legs on r's unit
    n_tail    = T's NO game-total legs in r's game
    tags      = see §8
    would_action = VETO_STANDING_RULE          if role is no_ceiling
                   SWAP_SIDE_LEG_OR_PLAYER     if floor, opposed and not aligned
                   NONE                        otherwise
    action = NONE ; leg_adjust_pp = 0 ; stake_change_usd = 0   # always, while shadow
  emit one ticket row (counts, union of tags)
emit one slate row (per-unit and per-game tickets, dollars and shares; box feed LIVE or DARK)
```

The stage never drops, adds or reorders a leg. It needs no outcome and no price history, so it can run inside the pre-bet audit as it is.

---

## 8. Shadow-output schema

Files (written from today's pre-bet inputs): `CLA-320_scripts/shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`, `shadow_slate_2026-12-27.jsonl`. Proposed production location: `research/nfl_specialist/shadow_logs/cla320_<slate>.jsonl`.

**Leg row, `cla320.leg.v1`** (one per rushing ticket-leg)

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `ticket`, `ticker`, `side`, `series`, `game_key`, `team` | string | Copied from the ticket receipt |
| `unit`, `rung` | string, int | Player code and yardage rung parsed from the ticker |
| `role` | string | `floor`, `mid`, `breakout`, `no_ceiling`, `unknown` |
| `ask`, `model_p`, `is_prot` | number, number, bool | As stored at placement |
| `box_status`, `box_def_z_week`, `box_flag` | string, number, string | From the CLA-225 feed; `NO_BOX_ROW` when no row joins |
| `team_fav_pts`, `spread_side` | number, string | From the feed; `fav`, `dog`, `pk` or null |
| `side_link` | string | `ALIGNED`, `OPPOSED`, `BOTH`, `NONE` |
| `aligned_legs`, `opposed_legs` | array | Tickers of the same-game side legs |
| `n_opp_team_rush_floors`, `n_same_team_rush_floors`, `n_same_player_rush_legs`, `n_same_game_no_over` | int | Structure counts on the ticket |
| `tags` | array | Below |
| `shadow_cond_shift_pp` | number | +2.4 with an aligned leg, −1.8 with an opposed leg, summed; floors only |
| `shadow_side_shift_pp` | number | −3.2 underdog side, +2.3 favourite side; floors only |
| `would_action` | string | What the rule would ask for |
| `action`, `leg_adjust_pp`, `stake_change_usd` | string, number, number | Always `NONE`, 0, $0 |
| `y`, `actual`, `settled_at` | int, number, string | Added by the post-mortem pass |

Tags: `RUSH_FLOOR_WITH_ALIGNED_SIDE_LEG`, `RUSH_FLOOR_VS_OPPOSED_SIDE_LEG`, `RUSH_FLOORS_ON_OPPOSING_TEAMS`, `RUSH_FLOOR_DOG_SIDE`, `RUSH_SAME_PLAYER_STACK`, `STANDING_RULE_PLAYER_NO_CEILING`, `BREAKOUT_WITH_SAME_GAME_NO_OVER`, `MODEL_P_BELOW_85`, `MODEL_P_MISSING`, `PROT_BELOW_96C`, `YES_PROP_NOT_PROT`, `BOX8_NO_SOURCE`, `BOX8_DEF_HEAVY`, `BOX8_DEF_LIGHT`, `BOX8_HEAVY_BREAKOUT_WATCH`.

**Ticket row, `cla320.ticket.v1`**: `slate_date`, `ticket`, `stake_usd`, `n_rush_legs`, `n_rush_units`, `n_aligned`, `n_opposed`, `n_dog_side_floors`, `n_opposing_floor_pairs`, `n_same_player_stacks`, `n_model_p_below_85`, `n_box_flagged`, `tags`, `action` (`NONE`), `stake_change_usd` (0).

**Slate row, `cla320.slate.v1`**: `slate_date`, `n_tickets`, `slate_stake_usd`, `rush_ticket_legs`, `rush_tickets`, `box_feed` (`LIVE` or `DARK`), `units[]` (unit, team, game, rungs, ask, model_p, tickets, stake_usd, ticket_share, stake_share, aligned, opposed), `games[]` (game, units, tickets, stake_usd, stake_share).

Today's slate row: 20 tickets, $53.91, 19 rushing ticket-legs on 8 tickets, box feed `DARK`.

---

## 9. Pre-bet audit and post-mortem use

**Pre-bet audit** (prints, never blocks):
1. One line per rushing leg: unit, rung, ask, stored model probability, spread side, side link, tags.
2. One line per ticket with any of `RUSH_FLOOR_VS_OPPOSED_SIDE_LEG`, `RUSH_FLOORS_ON_OPPOSING_TEAMS`, `RUSH_SAME_PLAYER_STACK`.
3. One line per unit over a proposed cap in §5.5.
4. "Box feed dark" once per slate when every row is `NO_BOX_SOURCE`.

**Post-mortem** (after settlement, and only for slates Blaine has opened for research):
1. Append `y`, `actual`, `settled_at` to each leg row.
2. For every ticket that missed, report whether a tagged rushing leg was among the misses and whether its same-game side leg hit. That splits "the runner had a bad day" from "the ticket was built against itself".
3. Keep running tables of hit rate by `side_link` and by `spread_side`, against both the ask and the pre-game mid. These are the forward tests below.
4. When a box feed exists, keep the rung-50 table of §4.2 by flag.

---

## 10. Promotion criteria

Standing bar: forward t-statistic of 3.0 or more, single-contract paper test first, every tested version counted in the multiple-testing ledger, one untouched holdout, and Blaine's yes. Results for December 27 onward stay sealed until he opens them. The four candidates and what each needs:

| Candidate | Forward statistic | Sample needed for t = 3 | Realistic time | Drop it if |
|---|---|---|---|---|
| S2 alignment and S3 opposing floors | Residual correlation between each pre-game `*PROT` rushing floor priced 85c+ and each same-game side leg priced 85c+, residuals taken against the pre-game mid; sign as in §4.5 | About 375 independent pairs at the measured 0.155; roughly double with game clustering | 50–90 pairs a week from the candidate pool, so 9–15 NFL weeks: most of the 2027 season | The sign is wrong at t ≤ −1 after 300 pairs |
| I3 underdog-side haircut | Hit rate minus pre-game mid for underdog-side `*PROT` rushing floors | About 790 legs at −3.2 points | More than one season; the mid may already price it, in which case the rule is a no-op and is dropped | The gap against the mid is inside ±1 point after 400 legs |
| B3 box ranking at near-median lines | Residual of rung-50-type legs against light-box defences, against the mid | About 910 flagged legs at +4.9 points | Two seasons **after** a 2026+ box source is delivered into the repo | No box source by the 2027 opener, or the sign flips after 300 legs |
| B4 heavy-box breakout watch | Not a promotion candidate | — | — | Already log-only |

To gather pairs faster than tickets allow, the forward test should score every candidate leg in the pre-game pool, not only placed legs. That needs only public quotes and final scores.

Nothing here is ready for a paper test on single contracts today: S2 and S3 are statements about pairs, and the single-contract candidates (I3, B3) lack either a price history or a data source.

---

## 11. What was verified, what was not, and limits

**Run in this session** (single-line `jq`; programs and outputs in `CLA-320_scripts/`): every table in §4, the tagger on today's 197 legs and 20 tickets, and the slate exposure figures. A second pass re-ran the ten saved analysis programs and compared them with the first outputs: no value differed.

**Not run:** the Python port and its 25 unit tests. Python was refused in this runner, so `cla320_leg_rules.py` and `test_cla320_leg_rules.py` are unexecuted; the `jq` outputs in `fixtures/` are the reference they must match.

**Defects found in the tagger and fixed:**
- Before the first published run: the player unit was read from the input rows, where it is null for rushing legs, so every runner looked like the same player. The unit is now parsed from the ticker; that output was discarded.
- Found by constructed fixtures and fixed in `stage_tagger_v2.jq` (the first version is kept as run): a crash on an empty slate (`fx_d1_empty_slate`); a crash when the stake table is missing or a unit's tickets have no stake (`fx_d2_no_stake_table`, `fx_d2b_unstaked_unit`); a crash on a ticker without a rung token (`fx_d3_rung_token`); a crash on a rushing leg with a null team (`fx_d4_null_team`); a rushing NO leg counted as half an opposing pair, and a spread leg with a null team read as aligned (`fx_d5_wrong_values`).
- None of the six changed any of today's rows: with the new spread-side fields removed, the v2 output for December 27 is byte-identical to the first version's.

**Limits:**
1. **Ratings are a research model's, not prices.** The only priced sample is the 24 YES and 55 NO legs in §4.7, and its side splits do not agree with the model panel. A rule that beats the research model may be worth nothing against the mid.
2. **No 2026 box data.** All box results are 2023–2025, from a decoded column with a known level break (handled by centring within the week). Box rules are inert until a feed exists.
3. **Game legs are stand-ins.** The side and tail-total legs were built from final scores with a logistic spread baseline, not from Kalshi rungs or quotes. The 9.5-point margin matches today's "by 10+" rungs; other rungs would give different sizes.
4. **Floors in the panel are small-rung floors** (median 25 yards). Star-sized floors at 50+ yards are 76 legs in the box sample; §4.1 cannot speak for them.
5. **Pair effects were measured two legs at a time.** The four-leg arithmetic in §6.2 adds pair effects, which is an approximation.
6. **Spread side in the examples** comes from the CLA-225 feed, not a book.
7. **204 cells** were examined; only pre-stated or |z| ≥ 3 results became rules.
8. **Team codes.** The alias table covers three known differences between Kalshi and feed codes. An unmapped code joins to no feed row and is reported as `NO_BOX_ROW`, which is safe but silent.
9. **Dabble.** There is no Dabble rushing history to test (two legs). Dabble rules are transferred from the Kalshi-rung panel.
10. **Caps are policy.** Nothing in the evidence says 25% is better than 30%.
11. **Position is not in the receipt.** The tagger treats every leg on a rushing series alike, so a quarterback's rushing leg gets running-back rules. The evidence panel is running backs only.
12. **Tagger behaviours to know.** The box flag reads the week z alone and does not re-apply the feed's 60-charted-runs guard; a rushing leg with a null ticker would still stop the `jq` stage. The README lists the rest.

---

## 12. Files

All under `research/claude_architect/reports/CLA-320_scripts/`.

| File | Content |
|---|---|
| `README.md` | File table, inputs, how each program is run, reference values, defects found |
| `a1_floor_pools_box_flag.jq`, `a1b_floor_rung_split.jq` | §4.1 |
| `a5_flag_cells_by_season.jq`, `a5b_flag_contrasts.jq`, `a5c_flag_contrasts_feed_cut.jq` | §4.2 |
| `a4_pass_floor_box_flag.jq` | §4.3 |
| `a2_rush_pair_corr.jq` | §4.4 |
| `a3_rush_vs_game_legs.jq`, `a3b_floor_vs_side.jq`, `a6_rush_vs_pass_floors.jq` | §4.5 |
| `a7_floor_calibration_by_side.jq`, `.jsonl` | §4.6 |
| `b1_rush_graded_rows.jq`, `b2_rush_graded_legs.jq`, `b3_rush_graded_summary.jq`, `rush_graded_rows.jsonl`, `rush_graded_legs.jsonl` | §4.7: graded Kalshi rushing legs, games through December 26 only |
| `stage_tagger.jq`, `stage_tagger_v2.jq` | The rule tagger (first version as run; v2 adds spread side) |
| `shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`, `shadow_slate_2026-12-27.jsonl` | Today's shadow rows (no outcomes) |
| `fixtures/` | Constructed tagger inputs and expected outputs |
| `cla320_leg_rules.py`, `test_cla320_leg_rules.py` | Python port and tests, **not executed** |

Inputs reused from earlier briefs: `CLA-081_scripts/gm.jsonl`, `CLA-135_scripts/legs135.jsonl`, `CLA-225_scripts/legs225c.jsonl`, `CLA-225_scripts/shadow_nfl09_upcoming_final.jsonl`, `CLA-312_scripts/led_nfl.jsonl`, `CLA-313_scripts/panel.jsonl`, `CLA-313_scripts/shadow_legs_2026-12-27.jsonl`, `CLA-313_scripts/shadow_tickets_2026-12-27.jsonl`.
