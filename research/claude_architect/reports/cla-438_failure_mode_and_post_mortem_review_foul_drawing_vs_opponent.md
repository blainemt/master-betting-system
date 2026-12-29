# CLA-438 — Failure-mode and post-mortem review: foul drawing vs opponent foul rate

**Worker:** Claude Architect, worker 5. **Written:** 2026-12-27, 22:16–22:50 PT. **Catalog rows:** NCAAB-01 (foul drawing vs opponent foul rate) and its NBA twin, NBA-10 (opponent free-throw drawing). NBA-09 (foul trouble) is included as the second mechanism of the same matchup.
**Mode:** research only. No bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite file was opened. The newest outcome read is slate date 2026-12-26. Nothing from the sealed Dec 27+ holdout was opened.
**Tooling:** this runner refuses `python3`, so every number below came from inline `jq` programs. Their bodies are in `CLA-438_scripts/README.md`. The Python in section 9 is a port that was **not executed**; the jq programs are the reference.

---

## 0. Bottom line

1. **Foul-matchup features do not explain why placed tickets lost.** There were 561 graded Kalshi tickets (Sep 23–Dec 26); 10 hit every leg. Across 6,480 unique placed NBA and NCAAB leg-sides, eight pre-registered foul rules together rescue **2 tickets**, worth **$46.90** of net payout. Each rescue rests on one leg, and in both cases the mechanism did not fire (section 5). A placebo rule with no foul mechanism rescues **5** tickets, so the foul rules do no better than chance.
2. **In the NBA, the opponent's foul rate does not predict a player's free throws.** Pre-game expected extra free-throw attempts (FTA) from the matchup correlate **r = 0.056** with the realised FTA surprise (1,130 player-games). The predictor's SD is 0.33 FTA; the outcome's is 2.80 FTA. Pre-game "headwind" legs were on the wrong side of the free-throw count 11.1% of the time; "tailwind" legs were wrong 13.1% of the time.
3. **The one weak cell is not about fouls.** Points/PRA YES legs against foul-stingy opponents (opponent FTA allowed ≤ −1.12 per game) hit **−10.0 ± 4.3 pp vs ask** (152 unique legs, 61 games). But:
   - It is +2.2 ± 5.5 in Oct–Nov and −15.3 ± 5.0 in December.
   - The same December dip shows on rebounds, assists and threes YES legs, which have no free-throw mechanism (−5.8 ± 2.3).
   - 11 of its 31 December misses came against Denver, including the DEN–LAC Dec 21 cluster already flagged by CLA-427.
   - The misses were not short on free throws: mean FTA surprise −0.24, and 1 of 21 misses was 3+ FTA short.
   - The cell's worst part is **Protected legs under 96c (−21.1 ± 8.9, 44 legs)**. The live 96c rule already removes these.
   - Walk-forward, every foul term **lowers** Brier skill against the ask: matchup −0.00035 ± 0.00026, opponent-only −0.0012 ± 0.00038, foul trouble −0.00033 ± 0.00016.
4. **Foul trouble is not a failure mode.** 12 of 185 graded NBA YES-prop misses had the player on 5+ fouls (6.5%), against 82 of 1,108 hits (7.4%). A pre-game trouble flag (player fouls per 36 ≥ 3.52 against an opponent that draws a lot of FTA) gives 5+ fouls 7.2% of the time vs 7.3% unflagged.
5. **NCAAB is where realised whistle really sinks legs, but it cannot be forecast and the sport is retired from live tickets.**
   - 54.5% of NCAAB total-leg misses had a whistle going the wrong way, against 28.2% of hits.
   - On NO Over legs, 11 of 15 misses came in games with 47+ FTA.
   - The pre-game expected-whistle index does predict whistle direction (wrong-way 46% when flagged HEAD vs 12% when TAIL), but HEAD legs missed *less* relative to their ask: 15.8% miss vs 13.4% implied, against 22.2% vs 16.4% for the rest.
   - The CLA-344 shadow lead (high expected whistle → NO Over safer) is neither confirmed nor refuted on 41 placed legs (−5.2 ± 6.8).
6. **The fixes that would have raised hit rates are the ones already found:** the Protected 96c floor (CLA-394 G1 gate), the cushion floor on points YES legs (CLA-424), and per-leg reuse caps (CLA-410/424/427). This topic adds **one post-mortem cause tag** and **two shadow-only diagnostics**, with promotion criteria in section 10. **Nothing is proposed for live code.**

---

## 1. Scope, data and leakage controls

| Source | Rows used | Content |
|---|---:|---|
| `CLA-427_scripts/tl_all.jsonl` (built from `CLA-305_scripts/ticket_legs_rung.jsonl`) | 18,202 ticket-legs, 561 tickets | Every graded placed Kalshi ticket-leg, Sep 23–Dec 26: ask `a`, result `y`, stake, side, Protected flag. NBA 10,206; NCAAB 1,323; others 6,673 (kept so ticket outcomes use every leg) |
| `CLA-067_scripts/pg.jsonl` | 344 NBA games, 7,606 player boxes (Oct 20–Dec 25) | Team and player fouls, FTA, minutes and points |
| `CLA-344_scripts/g344.jsonl` | 1,730 NCAAB games (Nov 9–Dec 23) | As-of drawing and foul rates per team, expected whistle `w`, side gap, realised fouls and FTA |
| `CLA-344_scripts/kal_ncaab_src.jsonl` + `CLA-164_scripts/game_ptype_feats.jsonl` | 11,919 tracked legs; names | Kalshi NCAAB ticker → ESPN game id, and team side |
| `CLA-344_scripts/nba344.jsonl` | 344 NBA games | Game-level expected whistle `w` (fouls per game) |
| `CLA-055_scripts/legs_graded.jsonl` | 362 graded Dabble NBA legs (Oct 21–Dec 11) | Dabble slip legs |

**Leakage controls**
- Every feature uses games strictly before the leg's game date. NBA snapshots are rebuilt for each calendar date from games dated before it (`snap438.jsonl`). NCAAB features come from CLA-344's as-of build.
- Cut points come only from games before 2026-12-01 and were fixed before any outcome was read (section 2).
- No ESPN summary was read, because `data/cbb/summaries` already holds Dec 27 games. Every input is an extract saved by an earlier brief.

**Coverage**
- NBA props: 8,975 prop ticket-legs. 7,899 have player features. 9,536 legs have opponent features.
- NBA realised box: 5,057 legs. There is none for Nov 18–30, Dec 22, Dec 23 or Dec 26, because no ESPN summaries exist for those dates.
- NCAAB: 1,119 of 1,323 legs reach a game row. Only 338 legs resolve to a team side, so side legs are thin.
- Unresolvable name tokens were dropped: Jalen and Jaylin Williams both map to `JWILLIAMS` on OKC (2 legs).

**Join trap (fixed before any result was used).** Kalshi player tokens are the first initial plus the last name, so 13 pairs collide on a given date. Examples: Amen and Ausar Thompson (`ATHOMPSON`), Donovan and Davion Mitchell, Mikal and Miles Bridges. The first join keyed on date + token, so one twin's features overwrote the other's. The corrected join keys on date + Kalshi team + token, and legs with player features fell from 8,040 to 7,899. Every number below is from the corrected join.

---

## 2. Feature definitions (pre-registered)

All rates are per team-game or per player-game, as of strictly earlier games in the 2026-27 season. Team rates are shrunk toward the league mean with K = 5 games: `c = (sum + 5·L)/(g + 5) − L`.

| Name | Definition | Cut (pre-December quantiles) |
|---|---|---|
| `ftapg` | Player FTA per game, earlier games (≥ 60 minutes total) | HI ≥ 3.64 (top third); LO < 1.90 |
| `pf36` | Player personal fouls per 36 minutes | foul-prone ≥ 3.52 (top third); top decile 4.43 |
| `o_cfa` | Opponent FTA allowed per game, centred (league ≈ 24.6) | FOULY ≥ +0.75; STINGY ≤ −1.12; SD 2.16 |
| `o_cfd` | Opponent FTA drawn per game, centred | high drawer ≥ +0.73 |
| `mg` | Matchup FTA gain = `ftapg × o_cfa / L_fta` (expected extra FTA) | continuous; SD 0.33 |
| `xfta` | Expected FTA = `ftapg × (1 + o_cfa / L_fta)` | — |
| NCAAB `w` | Expected game whistle = `xh + xa − 2·Lp` (expected fouls drawn per possession, both teams, minus league) | HIGH ≥ 0.038; LOW < −0.0094 (CLA-344 terciles) |
| NCAAB `gtap` | Backed team's expected fouls drawn minus the opponent's | bad matchup ≤ −0.03 |
| NBA game `w` | Sum of shrunk team fouls committed and drawn, minus 4 × league (CLA-344 `nba344`) | ±2 fouls (≈ 0.85 SD) |

**Mechanism sign** (`sg`; +1 means more whistles help the leg):
- NBA PTS and PRA: YES +1, NO −1.
- NCAAB and NBA totals: YES Over +1, NO Over −1.
- Foul trouble: −1 for every YES player prop.
- REB, AST and 3PT have no free-throw mechanism and serve as **placebo classes**.

**Pre-game direction** (`pre.dir`):
- HEAD: PTS/PRA with `sg × o_cfa ≤ −1.12`; NCAAB totals with NO and `w` HIGH, or YES and `w` LOW.
- TAIL: the mirror image.
- NEUT: otherwise.

**Realised direction** (post-game, for attribution only, never a feature):
- NBA PTS/PRA: WRONG if `sg × (rfta − xfta) ≤ −3` FTA; RIGHT if ≥ +3.
- NCAAB totals: WRONG if NO with 47+ game FTA or YES with ≤ 35 (the pre-December top and bottom thirds); RIGHT for the mirror image.

---

## 3. Placed-leg calibration by foul class (unique leg-sides, game-clustered SE)

### 3.1 NBA props (3,987 unique priced legs with features)

Values are hit minus ask in pp (n), ± clustered SE.

| Class | All | Opp FOULY | Opp STINGY | HI drawer | LO drawer | HI × STINGY | HI × FOULY |
|---|---|---|---|---|---|---|---|
| PTS YES | −4.5 ± 2.3 (390) | −3.4 ± 3.9 (113) | **−8.7 ± 4.3 (123)** | −7.2 ± 3.6 (172) | −6.8 ± 5.3 (81) | −12.7 ± 6.5 (58) | −3.2 ± 5.9 (43) |
| PTS NO | +1.2 ± 1.3 (503) | −1.6 ± 2.5 | +1.3 ± 2.5 | +3.5 ± 2.3 | −1.3 ± 2.3 | +4.5 ± 4.8 | +2.2 ± 4.2 |
| REB YES (placebo) | −0.4 ± 1.2 (810) | +1.0 ± 1.9 | −3.8 ± 2.6 | +0.9 ± 1.8 | −1.8 ± 2.2 | −1.3 ± 3.7 | +3.5 ± 2.8 |
| AST YES (placebo) | −0.2 ± 1.8 (419) | +1.2 ± 2.3 | −4.9 ± 3.9 | −0.8 ± 2.9 | +3.9 ± 3.8 | −4.9 ± 4.4 | +1.4 ± 4.0 |
| 3PT YES (placebo) | +0.2 ± 1.9 (425) | +1.2 ± 3.5 | +2.7 ± 2.8 | −2.6 ± 3.3 | +4.5 ± 3.3 | −5.4 ± 4.9 | +2.8 ± 5.4 |
| REB NO / AST NO / 3PT NO | +1.2 / −0.8 / +0.2 | | | | | | |

The STINGY − FOULY contrast on points YES is −5.3 ± 5.8 (z −0.9). The placebo classes show STINGY dips of the same sign (REB −3.8, AST −4.9). A stingy opponent hurts every YES floor a little, which is what a good defensive team does. Nothing in the table is specific to free throws.

### 3.2 NCAAB (536 unique priced legs, 158 games)

| Class | All | `w` HIGH | `w` MID | `w` LOW |
|---|---|---|---|---|
| TOTAL NO (Over) | −4.5 ± 4.8 (90) | −5.3 ± 6.8 (41) | −8.6 ± 9.0 (33) | +5.9 ± 6.5 (16) |
| TOTAL YES (Over) | −4.8 ± 4.7 (179) | −4.2 ± 8.6 (67) | −8.5 ± 7.6 (62) | −1.2 ± 7.7 (50) |
| SPREAD NO | −1.4 ± 2.5 (208) | −1.3 ± 3.6 | +0.3 ± 4.3 | −4.4 ± 5.3 |
| SPREAD YES / GAME YES / GAME NO | −0.4 (28) / +7.9 (21) / +8.3 (10) | | | |

The overall result is −2.4 ± 2.0 on unique legs (−2.8 ± 2.6 on ticket-legs). No whistle class differs from its neighbours by more than one SE of the contrast. The CLA-344 lead predicted HIGH-`w` NO Over legs would beat the rest; on placed legs they are −5.3 ± 6.8. That is unconfirmed, but not a refutation at n = 41.

### 3.3 Dabble (graded slip legs, Oct 21–Dec 11)

287 of 362 NBA Dabble legs join to features. Points-family legs:
- Under, FOULY opponent: 64.7% hit vs 52.7% priced (17 legs).
- Under, STINGY opponent: 58.8% vs 41.7% (17 legs).
- Over: 12 legs.

The placebo classes (threes, assists, rebounds) swing as much: under vs FOULY +6.8, under vs STINGY −15.2. Dabble NBA data is too thin for any foul rule. No graded Dabble NCAAB leg exists (CLA-344).

---

## 4. Failure attribution: what actually happened in the misses

### 4.1 NBA points/PRA (realised box available)

| Measure | Misses | Hits |
|---|---:|---:|
| YES legs (257) | 58 | 199 |
| … 3+ FTA short of expectation | 8 (13.8%) | 23 (11.6%) |
| … mean FTA surprise | −0.96 | +0.43 |
| Miss rate when 3+ FTA short / otherwise | 25.8% (8/31) | 22.1% (50/226) |
| NO legs (365): 3+ FTA above expectation | 10 of 43 misses (23%) | 28 of 322 hits (8.7%) |

- The 1.4-FTA gap between YES misses and hits is worth about 1.1 points: a minor contributor.
- On the NO side, free-throw surges explain about a quarter of points-ceiling misses. That supports the existing **ban on player NO ceilings**: those legs carry a right-tail exposure that pre-game features cannot see (next point).
- **Can the pre-game matchup see the surge?** No. Expected matchup FTA vs realised FTA surprise: slope 0.47, r = 0.056, n = 1,130. A perfect matchup estimate explains about 0.3% of the variance in free throws.

### 4.2 Foul trouble (NBA YES props with a box, 1,293 legs)

- 5+ fouls: 12 of 185 misses (6.5%) vs 82 of 1,108 hits (7.4%).
- 6 fouls: 4 of 185 vs 15 of 1,108.
- The pre-game trouble flag (`pf36 ≥ 3.52` and `o_cfd ≥ 0.73`) covers 125 legs. They saw 5+ fouls 7.2% of the time vs 7.3% for the rest, and missed 12.8% (ask-implied 15.7%) vs 14.5% (14.3%).

Foul trouble neither causes misses nor can be forecast from the opponent's drawing rate. This matches CLA-344's NCAAB result: foul-drawing opponents raise 4+ foul games, but minutes do not fall.

### 4.3 NCAAB totals (275 legs with realised box)

| | Misses (55) | Hits (220) |
|---|---:|---:|
| Pre-game HEAD | 27.3% | 36.4% |
| Realised whistle WRONG | **54.5%** | 28.2% |
| NO Over legs: game FTA ≥ 47 | 11 of 15 | 19 of 75 |
| YES Over legs: game FTA ≤ 35 | 18 of 39 | 41 of 140 |
| Overtime | 2 of 54 | 9 of 215 |

- Miss rate by realised direction: WRONG 32.6%, NORMAL 19.8%, RIGHT 7.6%.
- Pre-game HEAD does predict realised WRONG (46.3% vs 12.0% for TAIL, 39.2% NEUT).
- Even so, HEAD legs missed 15.8% (ask-implied 13.4%) and the rest missed 22.2% (16.4%). **The market already prices the expected whistle, and the residual points the other way.**
- **Upper bound.** With perfect foresight of realised whistle direction, dropping every WRONG leg would remove 30 of 55 misses but also 62 of 220 winners. The pre-game index sees only a fraction of that direction, so this bound is far out of reach.

### 4.4 Cause tags over all placed misses (shadow rows, section 8)

| Sport | Cause | Missed leg-sides | Stake on those legs ($) |
|---|---|---:|---:|
| NBA | FOUL_CONSISTENT (pre-game headwind and realised wrong way) | 7 | 37.42 |
| NBA | FOUL_UNPREDICTED (realised wrong way, no pre-game flag) | 17 | 45.30 |
| NBA | FOUL_TROUBLE (YES prop, 5+ fouls) | 17 | 66.69 |
| NBA | PREDICTED_NOT_REALISED | 31 | 122.22 |
| NBA | NOT_FOUL (PTS/PRA, normal free throws) | 63 | 220.83 |
| NBA | NOSIGN (no free-throw mechanism; box seen) / NOSIGN_NO_BOX | 431 / 162 | 1,333.17 / 1,091.53 |
| NBA | NO_REALISED (PTS/PRA, no box) | 108 | 411.99 |
| NCAAB | FOUL_CONSISTENT | 14 | 45.86 |
| NCAAB | FOUL_UNPREDICTED | 16 | 57.89 |
| NCAAB | NOT_FOUL / PREDICTED_NOT_REALISED / NO_REALISED | 24 / 1 / 18 | 39.86 / 0.94 / 24.53 |
| NCAAB | NOSIGN (spreads, moneylines) | 49 | 76.81 |

"Stake on those legs" sums the stakes of every ticket carrying the leg, so a ticket counts once per leg it lost on.

**Reading.** Of 836 missed NBA leg-sides, 7 (0.8%) are foul-consistent and 41 (4.9%) involve free throws or fouls at all. Of 122 NCAAB misses, 30 involve the whistle and 14 were flagged pre-game. Those 14 are the topic's only real share of losses, and NCAAB legs are no longer allowed on live tickets.

---

## 5. Two-sided ticket counterfactuals (561 tickets)

Rule definitions:

| Rule | Removes |
|---|---|
| F1 | NBA PTS/PRA YES, HI drawer × STINGY opponent |
| F2 | NBA PTS/PRA YES, STINGY opponent |
| F3 | NBA YES props, foul-trouble flag |
| F4 | NCAAB TOTAL NO, `w` HIGH |
| F5 | NCAAB TOTAL YES, `w` LOW |
| F6 | NCAAB side legs, backed team's foul gap ≤ −0.03 |
| F7 | NBA PTS/PRA NO, HI × FOULY (player NO ceilings are banned live; included only for two-sidedness) |
| F8 | NBA game totals with game whistle against the side (NO with `w` ≥ +2 or YES with `w` ≤ −2) |
| P2 | Placebo: NBA REB/AST/3PT YES, STINGY opponent |

A ticket is *rescued* when it lost, every miss is flagged, and at least 2 legs remain. Net payout is the stake divided by the product of the remaining asks, minus the stake. Fees are ignored and a null ask counts as 1, so this is an upper bound.

| Rule | Tickets touched | Legs flagged | Misses removed | Winners removed | Unique-leg hit − ask | Rescued | Rescue net ($) | Won-ticket payout lost ($) |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | 108 | 152 | 48 | 104 | −14.2 ± 7.3 (65) | 1 | 4.61 | 0 |
| F2 | 161 | 349 | 85 | 264 | −10.0 ± 4.3 (152) | 1 | 4.61 | 0 |
| F3 | 171 | 382 | 56 | 326 | −0.4 ± 2.5 (197) | 1 | 42.29 | 0.29 |
| F4 | 37 | 131 | 30 | 101 | −5.2 ± 6.8 (41) | 0 | 0 | 0 |
| F5 | 37 | 102 | 15 | 87 | −1.2 ± 7.7 (50) | 0 | 0 | 0 |
| F6 | 37 | 88 | 12 | 76 | −2.3 ± 5.7 (47) | 0 | 0 | 0 |
| F7 | 46 | 69 | 7 | 62 | +3.0 ± 4.1 (46) | 0 | 0 | 0 |
| F8 | 50 | 86 | 13 | 73 | +3.2 ± 5.4 (48) | 0 | 0 | 0 |
| **P2 placebo** | 222 | 1,031 | 152 | 879 | −2.2 ± 1.9 (532) | **5** | 318.72 | 0 |

**The two rescues**
- **F1/F2, Oct 31, $1.39 stake, 12 legs.** Amen Thompson points 10+ YES vs OKC (ask 0.89). FTA data for the game is not decisive. It is the only miss on the ticket.
- **F3, Dec 26, $5.00 stake, 27 legs.** Ausar Thompson rebounds 4+ YES vs CHI (ask 0.93). There is no Dec 26 box, so whether he was in foul trouble is unknown. The pre-game flag predicts 5+ foul games no better than chance (section 4.2).

**The placebo P2 rescues 5 tickets.** One is Nov 29 at $1.08 stake with a $306 upper-bound payout; four are Dec 25 tickets worth $1–6 each. So the placebo rescues more tickets and more dollars than every foul rule combined. One rescue in 160 touched tickets is what chance gives a rule that removes legs roughly in proportion to its miss rate.

**Stability of the only negative cell (F2)**

| Split | Hit − ask |
|---|---|
| Oct–Nov | +2.2 ± 5.5 (46) |
| December | −15.3 ± 5.0 (106) |
| December, STINGY vs not | −16.9 ± 5.7 (100) vs −5.3 ± 2.7 (218); contrast −11.6 ± 6.3 (z −1.8) |
| December, top 2 games (DEN–LAC Dec 21, DEN–LAL Dec 23) dropped | −10.4 ± 4.5; contrast z ≈ −1.0 |
| Protected under 96c, STINGY | **−21.1 ± 8.9 (44)** |
| Protected under 96c, not STINGY | −8.1 ± 3.6 (117) |
| Protected 96c+ (6 legs, both groups) | all hit |
| Standard YES, STINGY vs not | −7.7 ± 4.4 vs +0.8 ± 2.5 |
| Ask 80–90c band | −16.4 ± 6.3 (STINGY) vs −1.6 ± 2.9 (not) |
| Mediation | misses' mean FTA surprise −0.24; 1 of 21 misses 3+ FTA short |

The cell's shortfall therefore comes from Protected legs under 96c, the 80–90c band, a Denver defensive cluster and December. Free throws did not decide these legs.

---

## 6. Walk-forward (chronological, expanding window)

Blocks by game date: 1 ≤ Nov 30; 2 Dec 1–10; 3 Dec 11–18; 4 Dec 19–26. The model is a one-parameter offset logit on the ask, `p = σ(logit(ask) + c·x)`, fit by Newton steps on earlier blocks and scored on the next. Gain is Brier at the ask minus Brier with the term (positive = better), with game-clustered SE.

| Term `x` | Legs (test) | Games | Brier at ask | Fold coefficients c (k = 2, 3, 4) | Pooled gain |
|---|---:|---:|---:|---|---|
| `sg × mg` (matchup FTA gain), PTS/PRA | 779 | 104 | 0.13036 | +0.034, −0.430, −0.044 | **−0.00035 ± 0.00026** |
| `sg × o_cfa / 2.16` (opponent only), PTS/PRA | 779 | 104 | 0.13036 | +0.123, −0.186, −0.031 | **−0.00120 ± 0.00038** |
| `−sg × trouble flag`, PTS/PRA | 779 | 104 | 0.13036 | −0.068, +0.104, −0.263 | −0.00033 ± 0.00016 |
| Placebo: `sg × o_cfa / 2.16`, REB/AST/3PT | 2,030 | 110 | 0.10391 | −0.059, +0.013, +0.046 | −0.00001 ± 0.00010 |

The coefficient changes sign between folds for every foul term, and every term scores worse than the ask in every fold. Under the 3.0 forward t-stat rule nothing is close to promotion. The opponent-only term is significantly harmful (t −3.2). The ask is the leg probability again, consistent with CLA-184/273/274.

**Multiple-testing ledger.** This brief tested 9 ticket rules, 4 walk-forward terms, about 40 table cells, 1 Dabble split and 1 NCAAB 2×2 attribution. No result survives a family-wise correction; the largest single |z| is 3.2, on the harmful term.

---

## 7. Fixes that would have raised ticket hit rates

These are ranked by placed-ticket impact. None is new to this topic; the topic only confirms where the losses sit.

1. **Protected YES legs need 96c+** (CLA-394 G1 gate, on from Dec 28). In the one negative foul cell, Protected legs under 96c hit −21.1 pp vs ask; the 6 at 96c+ all hit. Keep the gate. No foul refinement is needed on top.
2. **Points YES cushion floor** (CLA-424 SD-cushion rule). Points YES is the weakest placed class here: −4.5 ± 2.3 overall, −7.2 for high-FTA drawers, whose lines sit closer to their means. Prefer `cz ≥ 1` before any opponent feature.
3. **Per-leg and per-game reuse caps** (CLA-410/424/427).
   - Each of the two "rescued" tickets lost on one reused leg.
   - The DEN–LAC Dec 21 and DEN–LAL Dec 23 games put 10 STINGY-cell misses onto many tickets at once.
   - A per-game dollar cap of 10–15% of a wave limits that damage whatever its cause.
4. **No player NO ceilings** (standing order). Points-ceiling misses are 2.6 times as likely as hits to involve a free-throw surge (23% vs 8.7%), and pre-game features cannot see the surge (r 0.056). This is one more reason the ban is correct.
5. **NCAAB stays off live tickets** (standing order). The whistle drives NCAAB total misses (54.5% vs 28.2%), the expected-whistle index is already priced, and placed NCAAB legs ran −2.4 ± 2.0 overall. If NCAAB is ever re-opened, start from the CLA-344 shadow lead (HIGH-`w` NO Over at close + 20). Do not use a whistle veto.

**Rejected as fixes** (all fail walk-forward, placebo or rescue count):
- Stingy-opponent veto on points YES (F1/F2).
- Foul-trouble veto (F3).
- NCAAB whistle vetoes (F4/F5) and side-gap veto (F6).
- NBA game-whistle total veto (F8).
- Any matchup offset to leg probabilities.

**Effect on the deliverable classes**

| Class | Effect |
|---|---|
| Protected star floors | No foul rule; use the 96c gate |
| Right-tail breakouts | Free-throw surges are a right-tail driver, but not forecastable from opponent foul rate (r 0.056). No rung change |
| Independent extreme tail-total boosters | NBA game whistle (F8) +3.2 ± 5.4: no veto. NHL is covered by CLA-341 (crew only) |
| Dabble 16-leg | Too thin (34 points-family legs); no rule. Keep ranking Dabble legs by mid probability |
| Combo multiplier efficiency | No foul rule changes payout: won-ticket payout lost under any rule is ≤ $0.29 |
| Pre-bet and post-mortem audit | Add the cause tag of section 8 to post-mortems. No pre-bet gate |

---

## 8. Shadow post-mortem output (written, research-only)

**File:** `CLA-438_scripts/shadow_pm438_legs_through_20261226.jsonl`. It has 6,480 rows, one per unique placed NBA or NCAAB leg-side (NBA 5,771, of which 836 missed; NCAAB 709, of which 122 missed).

**Schema `cla438.foul_matchup.pm_leg.v1`:**

```json
{
  "schema": "cla438.foul_matchup.pm_leg.v1",
  "sport": "nba | cbb",
  "leg_key": "<market ticker>|<side>",
  "market": "KXNBAPTS-26DEC21DENLAC-...-20",
  "side": "yes | no",
  "cls": "PTS | PRA | REB | AST | 3PT | TOTAL | SPREAD | GAME | ...",
  "slate_date": "YYYY-MM-DD (game date from ticker)",
  "game": "26DEC21DENLAC",
  "ask": 0.88,
  "y": 0,
  "n_ticketlegs": 7,
  "stake_on_leg": 21.43,
  "feat": {"ftapg": 6.1, "pf36": 2.9, "o_cfa": -2.4, "o_cfd": 0.3, "mg": -0.6, "w": null, "gtap": null},
  "pre":  {"dir": "HEAD | TAIL | NEUT | NOSIGN | UNK", "trouble": false},
  "real": {"fta": 4, "xfta": 5.5, "dir": "WRONG | RIGHT | NORMAL | null", "pf": 2, "min": 34, "ot": null},
  "cause": "HIT | FOUL_CONSISTENT | FOUL_UNPREDICTED | FOUL_TROUBLE | PREDICTED_NOT_REALISED | NOT_FOUL | NOSIGN | NOSIGN_NO_BOX | NO_REALISED"
}
```

**Cause precedence** (first match wins):
1. HIT if `y = 1`.
2. FOUL_TROUBLE if a YES player prop and realised fouls ≥ 5.
3. NOSIGN, or NOSIGN_NO_BOX, if the class has no mechanism.
4. NO_REALISED if no box exists.
5. FOUL_CONSISTENT if HEAD and WRONG.
6. FOUL_UNPREDICTED if WRONG.
7. PREDICTED_NOT_REALISED if HEAD.
8. NOT_FOUL otherwise.

**Live use: none.** The file is a post-mortem aid. A post-mortem should cite the cause tag before blaming a foul or whistle story for a loss.

---

## 9. Prototype (Python port of the feature, flag and cause logic — not executed)

```python
"""cla438_foul_matchup.py: research-only port of the CLA-438 jq stages (not executed; jq is the reference)."""
from collections import defaultdict
from datetime import date

K_SHRINK = 5
CUTS = dict(o_cfa_fouly=0.75, o_cfa_stingy=-1.12, o_cfd_hi=0.73, fta_hi=3.64, fta_lo=1.90,
            pf36_prone=3.52, w_hi=0.038, w_lo=-0.0094, fta_shock=3.0, cbb_fta_hi=47, cbb_fta_lo=35)
ESPN_TO_KALSHI = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS"}

def name_token(full_name: str) -> str:
    parts = [p for p in "".join(c for c in full_name.upper() if c.isalpha() or c == " ").split() if p]
    return parts[0][:1] + "".join(parts[1:]) if len(parts) > 1 else (parts[0] if parts else "")

def snapshot(games, as_of: date):
    """Team and player foul state from games strictly before as_of. games: dicts with date, teams, players."""
    prior = [g for g in games if g["date"] < as_of]
    team_rows, players = [], defaultdict(lambda: dict(g=0, min=0.0, fta=0, pf=0, pts=0, team=None, name=None))
    for g in prior:
        codes = [t["a"] for t in g["teams"]]
        for t in codes:
            o = [c for c in codes if c != t][0]
            pf = sum(p.get("pf") or 0 for p in g["players"] if p["t"] == t)
            fta = sum(p.get("fta") or 0 for p in g["players"] if p["t"] == t)
            opf = sum(p.get("pf") or 0 for p in g["players"] if p["t"] == o)
            ofta = sum(p.get("fta") or 0 for p in g["players"] if p["t"] == o)
            team_rows.append((ESPN_TO_KALSHI.get(t, t), pf, fta, opf, ofta))
        for p in g["players"]:
            s = players[p["id"]]
            s["g"] += 1; s["min"] += p.get("min") or 0; s["fta"] += p.get("fta") or 0
            s["pf"] += p.get("pf") or 0; s["pts"] += p.get("pts") or 0
            s["team"] = ESPN_TO_KALSHI.get(p["t"], p["t"]); s["name"] = p["n"]
    n = len(team_rows) or 1
    L_pf = sum(r[1] for r in team_rows) / n
    L_fta = sum(r[2] for r in team_rows) / n
    by_team = defaultdict(list)
    for r in team_rows:
        by_team[r[0]].append(r)
    def shrink(total, games_n, league):
        return (total + K_SHRINK * league) / (games_n + K_SHRINK) - league
    teams = {t: dict(g=len(rs),
                     cpf=shrink(sum(r[1] for r in rs), len(rs), L_pf),   # fouls committed
                     cfd=shrink(sum(r[2] for r in rs), len(rs), L_fta),  # FTA drawn
                     cdr=shrink(sum(r[3] for r in rs), len(rs), L_pf),   # fouls drawn
                     cfa=shrink(sum(r[4] for r in rs), len(rs), L_fta))  # FTA allowed
             for t, rs in by_team.items()}
    pl = {}
    for pid, s in players.items():
        if s["min"] < 60:
            continue
        key = (s["team"], name_token(s["name"]))
        row = dict(id=pid, g=s["g"], ftapg=s["fta"] / s["g"], pf36=s["pf"] * 36 / s["min"],
                   mpg=s["min"] / s["g"], ptspg=s["pts"] / s["g"])
        pl[key] = None if key in pl else row  # same team + token twice: ambiguous, drop
    return dict(L_pf=L_pf, L_fta=L_fta, teams=teams, players=pl)

def pre_direction(cls, side, ftapg, o_cfa, w=None, sport="nba"):
    sg = 1 if side == "yes" else -1
    if sport == "nba" and cls in ("PTS", "PRA"):
        if ftapg is None or o_cfa is None:
            return "UNK"
        x = sg * o_cfa
        return "HEAD" if x <= CUTS["o_cfa_stingy"] else "TAIL" if x >= CUTS["o_cfa_fouly"] else "NEUT"
    if sport == "cbb" and cls == "TOTAL":
        if w is None:
            return "UNK"
        if (side == "no" and w >= CUTS["w_hi"]) or (side == "yes" and w < CUTS["w_lo"]):
            return "HEAD"
        if (side == "yes" and w >= CUTS["w_hi"]) or (side == "no" and w < CUTS["w_lo"]):
            return "TAIL"
        return "NEUT"
    return "NOSIGN"

def trouble_flag(cls, side, pf36, o_cfd):
    return (side == "yes" and cls in ("PTS", "PRA", "REB", "AST", "3PT", "BLK", "STL")
            and (pf36 or 0) >= CUTS["pf36_prone"] and (o_cfd if o_cfd is not None else -9) >= CUTS["o_cfd_hi"])

def realised_direction(cls, side, sport, rfta=None, xfta=None, game_fta=None):
    sg = 1 if side == "yes" else -1
    if sport == "nba" and cls in ("PTS", "PRA") and rfta is not None and xfta is not None:
        d = sg * (rfta - xfta)
        return "WRONG" if d <= -CUTS["fta_shock"] else "RIGHT" if d >= CUTS["fta_shock"] else "NORMAL"
    if sport == "cbb" and cls == "TOTAL" and game_fta is not None:
        if (side == "no" and game_fta >= CUTS["cbb_fta_hi"]) or (side == "yes" and game_fta <= CUTS["cbb_fta_lo"]):
            return "WRONG"
        if (side == "no" and game_fta <= CUTS["cbb_fta_lo"]) or (side == "yes" and game_fta >= CUTS["cbb_fta_hi"]):
            return "RIGHT"
        return "NORMAL"
    return None

def cause(y, is_prop, side, rpf, pre, real, has_box):
    if y == 1:
        return "HIT"
    if is_prop and side == "yes" and (rpf or 0) >= 5:
        return "FOUL_TROUBLE"
    if pre == "NOSIGN":
        return "NOSIGN_NO_BOX" if is_prop and not has_box else "NOSIGN"
    if real is None:
        return "NO_REALISED"
    if pre == "HEAD" and real == "WRONG":
        return "FOUL_CONSISTENT"
    if real == "WRONG":
        return "FOUL_UNPREDICTED"
    if pre == "HEAD":
        return "PREDICTED_NOT_REALISED"
    return "NOT_FOUL"
```

**Port caveats**
- jq's `group_by` on players keeps the team from the last row in id order, not date order. A player traded mid-season could carry a stale team code; none was seen among placed legs.
- The NCAAB side join resolves only 338 of 1,323 legs, through exact ESPN names. A port should use a maintained Kalshi-code-to-ESPN-id table.
- The Python's `pl` ambiguity marker differs from jq's `{amb: true}` stub, but both drop the leg.

---

## 10. Promotion criteria (nothing qualifies now)

A foul-matchup feature may move beyond post-mortem tagging only if **all** of these hold:

1. **Mechanism check.** On at least 1,500 new player-games, pre-game `mg` must predict realised FTA surprise with r ≥ 0.15. Today r = 0.056.
2. **Placebo.** The same cell on REB/AST/3PT YES legs must show less than half the PTS/PRA effect. Today the placebo dips with the same sign.
3. **Forward test.** A single-contract paper test on legs dated after the sealed holdout opens must reach forward t ≥ 3.0, with game-clustered SE and at least 400 unique legs across 40+ games. The test must count every version tried (this brief adds 13 versions to the ledger).
4. **Brier.** Walk-forward gain over the mid or ask must be positive in at least 3 of 4 folds, with pooled gain > 2 SE.
5. **Ticket check.** On the 561-ticket ledger or its successor, the rule must rescue more tickets than the P2 placebo and cost less than $1 of won-ticket payout per rescue.
6. **Standing orders.** No player NO ceilings, Protected Picks on every YES prop, and no NCAAB legs on live tickets unless Blaine changes that. Blaine's sign-off is required before anything touches live parlays, Dabble slips or model code.

**Shadow plan (zero live effect).**
- Keep writing `cla438.foul_matchup.pm_leg.v1` rows in post-mortems.
- Recompute item 1 when 1,500 new NBA player-games with boxes exist (about 3 weeks of slates).
- Stop the lane if item 1 still reads r < 0.10. Log the family as dead in `hypothesis_families.jsonl` if items 1 and 2 both fail again.

---

## 11. Maya (red-team) notes on this report

- **Ask vs mid.** Placed-leg asks are fill asks, so cells use hit − ask. CLA-103/274 found the ask about 1 pp above the mid, so all cells are about 1 pp worse than they would read against the mid. Contrasts between cells are unaffected.
- **Leg reuse.** Ticket-leg counts overweight reused legs. Every calibration figure is on unique leg-sides, and all SEs are clustered by game.
- **Missing boxes.** Attribution covers only dates with a box. Dec 22, 23 and 26 (Protected-heavy slates) are absent, and the Dec 26 rescue cannot be audited.
- **Token collisions.** The first join mixed up 13 name pairs, and every pass was re-run after the fix. Any future join of Kalshi player tokens must key on team + token.
- **Thresholds.** All cuts were fixed from pre-December data before outcomes were read. The F8 cut (±2 fouls) was set at about 0.85 SD without a quantile pass, and F8 is null either way.
- **No holdout read.** No Dec 27+ outcome was opened.
