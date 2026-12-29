# CLA-749: Cross-sport transfer of CLA-721's leg-selection rules (follow-through, pass 2)

*Claude Architect, Dec 28, 2026, 09:06–09:30 PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, restarted no daemons, edited no production code, ran no state-changing git commands and opened no SQLite database. Every graded outcome is from a game on or before Dec 26, 2026; the Dec 27+ holdout stays sealed. The pool files used for supply (§4.6) contain quotes only, no results. Python was not used. Every number comes from inline `jq` over earlier briefs' saved extracts, the repo's NFL weekly box CSVs and the `data/prewarm_pool/pool_*.json` snapshots. Programs and outputs are in `CLA-749_scripts/` (README lists them). Personas: Devon builds (§4–§6), Maya red-teams (§8), Sora explores (§9).*

## Executive summary

CLA-721 turned CLA-692's "price on the two-sided mid" finding into ticket rules for NBA and NHL. Those rules are a spread-tax cap τ, a ticket-level κ veto, one leg per player (K7), an NHL teammate cap (K9) and Dabble caps. This pass tests whether each rule carries over to all 6 core sports. It uses 10,207 unique graded **placed** legs, 8,072 of them with an ask (Oct–Dec 26; NBA, NFL, NHL, NCAAB, NCAAF), 3 seasons of NFL box scores, 344 NBA box scores and 92 pool snapshots.

1. **The dependence numbers replicate across sports, but CLA-721 misread what they mean for a parlay.** On placed legs, same-player other-stat r is 0.116 (NBA, SE 0.028), the same figure as CLA-721's tracker. NHL teammates' points NOs give r 0.165 (SE 0.055). NFL box scores give QB pass yards vs his own receivers' yards r 0.36 (SE 0.03, stable in 2025). However, positive correlation *raises* P(every leg hits); it does not lower it. Same-player groups cleared at or above independence in every sport: NBA 842 vs 820, NFL 105 vs 94, NHL 69 vs 68. NHL teammate points-NO groups cleared 98 vs 83 (z 2.6; both halves positive). CLA-721's "23 vs 6.9 double misses" is the wrong metric for a ticket, which loses on its first miss.
2. **K7 (one leg per player) survives, for a different reason.** Stacked NBA legs hit below their own asks (Dec −0.8 pp cross-stat, −1.5 pp nested). Single-leg players hit +3.5 pp (pre-Dec: +1.6 / −2.8 vs +2.0). In December, stacked NBA groups cleared 585 against 599 expected at pre-Dec calibration. K7 is an exposure and selection rule, not a correlation rule. A walk-forward "correlation credit" made Brier worse (NBA +0.0057, SE 0.0028).
3. **K9 (NHL teammate points-NO cap) has no hit-probability basis.** Teammate stacks clear *more* often than independence predicts. Keep it only as an exposure seatbelt, and drop GOAL NO from the cap (teammate GOAL-NO r 0.004). It is moot for live tickets today, because the pools hold no NHL player props.
4. **Supply is the binding constraint in every sport.** Under the full rule set (*PROT YES ≥ 96¢ with width ≤ 2¢; boosters with mid ≥ 0.90, width ≤ 4¢, τ ≤ 1.25, one per series, ≤ 2 per game), the median pool supports **2.8×** (max 11×). 0 of 92 snapshots reach 25×. K3's 2¢ anchor-width cap removes every anchor (median 0; 96¢+ *PROT books are 3–5¢ wide). NFL adds a median 1.24×, NHL 1.09× and NCAAF 1.05×.
5. **New per-sport rules (shadow):** NFL "passing-game entity" tag (QB + own pass-catchers) for wave exposure; no mixed-side legs on one entity (NBA PTS-YES × 3PT-NO r −0.20); NCAAB spread-NO × total-YES "middle" veto replicated (r −0.136, SE 0.063); drop the anchor width cap. MLB and NCAAF have no priced player data on disk. Their analogs and frozen test plans are in §5. Nothing here is live, and nothing passes the t ≥ 3 forward bar yet.

---

## 1. Scope, and what this pass adds

The brief title chains three earlier briefs. CLA-692 ("Source status this run") showed that the two-sided mid is the calibrated leg probability. CLA-721 converted that into ticket rules K1–K12 and Dabble rules B1–B5, using NBA/NHL tracker legs (Dec 3–26) and 263 placed tickets (Dec 1–25). CLA-721's sources covered only NBA, NHL and NCAAB, so the cross-sport question is open. This pass does not re-run CLA-721's width-band calibration, ladder replay or width-cap walk-forward; those results are taken as given.

| CLA-721 (NBA/NHL tracker, Dec 3–26) | CLA-749 adds |
|---|---|
| Pair dependence on tracker quotes | The same pair test on **placed** legs in 5 sports, Oct–Dec 26 (§4.1), plus stat-pair detail (§4.2) |
| No box-score check | NBA box-score bridge (box z-correlation ≈ market residual correlation) and a 3-season NFL box panel (§4.3) |
| Double misses as the dependence metric | The parlay metric: P(all legs of a group hit) vs independence, with a walk-forward correlation credit (§4.4) |
| — | Whether RFQ fills charge more for stacked tickets (§4.4.3) |
| NCAAB booster width only | Game-line nested vs cross-series dependence by sport (§4.5) |
| Pool supply at one time (CLA-717) | 92 snapshots, by sport, with each rule switched off in turn (§4.6) |
| Dabble ranking proxy | Dabble graded-leg dependence by league (§4.7) |

## 2. Data and definitions

**Inputs** (all read-only, none a database):

| Source | What | Rows |
|---|---|---|
| `CLA-461_scripts/tl3.jsonl` | Graded placed ticket-legs from `leg_grades` (voids dropped here), Oct 9–Dec 26 | 18,336 ticket-legs |
| `CLA-749_scripts/u749.jsonl` (built here) | Unique legs per (market, side). Ask = mean ask over the tickets that held the leg. | NBA 5,771 (5,077 with ask), NFL 1,459 (887), NHL 1,904 (1,373), NCAAB 709 (680), NCAAF 351 (55), MLB 9 (0) |
| `data/raw/nfl_week_2023..2025.csv` | NFL weekly box, regular season, QB/RB/WR/TE | 17,702 player-games → 4,832 with z-scores |
| `CLA-067_scripts/pg.jsonl` | 344 NBA 2026-27 box scores | — |
| `CLA-055_scripts/legs_graded.jsonl` | Graded Dabble legs, Nov 28–Dec 11 | 537 unique |
| `CLA-577_scripts/ticket_px.jsonl` | Combo fill price per contract | 443 tickets |
| `data/prewarm_pool/pool_*.json` | Pool snapshots, Dec 26 19:19 – Dec 28 08:52 PT (quotes only) | 92 snapshots |

**Definitions.**
- `player` = ticker token 3 (e.g. `DENJMURRAY27`). `stat` = series with `PROT` removed.
- `team side` = A/H, by matching the player token's prefix to the game token's team codes (handles 4-, 5- and 6-character tokens).
- Residual `e = y − ask`. The pair correlation is `r = Σe₁e₂ / √(Σe₁² Σe₂²)`, with a game-clustered SE.
- Box z = (stat − prior in-season mean) / prior SD, using only earlier games of the same season (≥ 4), so it is leak-free. Eligibility: QB pass ≥ 180 yds, RB rush ≥ 40, WR/TE rec yds ≥ 35, receptions ≥ 3. NBA: pts ≥ 10, reb ≥ 4, ast ≥ 3, 3PM ≥ 1.5.
- Group all-hit = every leg of a player (or of a team's PTS-NO set) in one game hit. "Expected" = Π(ask × c), where c = the sport's hit/ask ratio.
- τ = ln(mid)/ln(ask); κ = Σ ln mid / Σ ln ask (CLA-721 §2).

**The parlay identity this pass rests on.** For two legs, P(both hit) = p₁p₂ + r·√(p₁q₁p₂q₂). Positive r makes double misses more likely *and* zero misses more likely, because single misses become rarer. A Kalshi combo pays only on zero misses. Legs that correlate positively and are priced as independent (CLA-080/311: fills ≈ product of asks × markup) therefore help the buyer. Counting double misses, as CLA-721 §3.3 did, measures the wrong event.

## 3. Results at a glance

| # | Test | Result | Verdict |
|---|---|---|---|
| R1 | Placed pair r, same player other stat | NBA 0.116 (0.028); NFL 0.079 (0.054); NHL 0.093 (0.081) | Replicates CLA-721 (NBA) |
| R2 | Placed pair r, same player same stat (nested) | NBA 0.161 (0.051); NFL **0.429 (0.088)**; NHL 0.157 (0.232) | Nested rungs correlate in every sport |
| R3 | Placed teammates | NBA 0.011 (0.009); NFL 0.019 (0.017); NHL **0.089 (0.027)**; NHL PTS-NO × PTS-NO **0.165 (0.055)**; NHL GOAL-NO × GOAL-NO 0.004 (0.034) | NHL points only |
| R4 | NFL box: QB pass yds × own WR rec yds | r **0.363 (0.030)**, 2025 alone 0.363. Low-tail co-miss 1.7×, high-tail 2.4×. TE 0.284; teammate WR × WR 0.014; RB rush × own QB −0.101 | Strong, stable |
| R5 | NBA box bridge | Same-player box r 0.12–0.18 (PTS×3PM 0.65) vs placed market residual 0.116 (PTS×3PT 0.43–0.58) | Box ≈ market residual (ratio ~0.7–1.0) |
| R6 | Same-player group all-hit vs independence | NBA 842 vs 819.6 (z 1.45); NFL 105 vs 93.6 (1.88); NHL 69 vs 68.1 (0.21) | Correlation does not hurt tickets |
| R7 | NHL teammate PTS-NO group all-hit | 98 vs 82.6 (z 2.56); pre-Dec 50 vs 42.5, Dec 48 vs 40.1 | Stacks clear *more* often |
| R8 | Marginal hit − ask, stacked vs single | NBA Dec: single +3.5, cross-stat −0.8, nested −1.5. Pre-Dec: +2.0 / +1.6 / −2.8 pp | NBA selection penalty on stacks |
| R9 | Walk-forward correlation credit (fit pre-Dec, test Dec) | Brier change: NBA **+0.0057 (0.0028), worse**; NFL +0.063 (0.039), worse; NHL same-player +0.0091 (0.0071); NHL teammates −0.0008 (0.0069) | REJECT the credit |
| R10 | RFQ markup vs stacking | Log markup per leg: 0.0137 unstacked, 0.0141 at ≤ 20% stacked, 0.0155 at > 20% (median; 237/24/57 tickets) | Makers charge little or nothing for stacks (unverified) |
| R11 | Game lines, same series vs cross series | Same series: NBA 0.323, NCAAB 0.538, NFL 0.723, NHL 0.211. Cross series: NBA 0.080, NCAAB −0.020, NFL 0.147, NHL −0.024. NCAAB spread-NO × total-YES **−0.136 (0.063)** | One per series per game; middle veto replicates |
| R12 | Pool supply under the rules (92 snapshots) | Median **2.8×**, max 11×, 0 reach 25× | Supply binds in every sport |
| R13 | Dabble legs, same game | NBA teammates +0.108 (0.052, 39 games); others n < 300 | Small sample |

## 4. Detail

### 4.1 Placed-leg pair dependence by sport (`p1_placed_pair_dependence.jsonl`)

Unique legs with an ask, all within-game pairs:

| Sport | Relation | Pairs | Games | r | SE | Double misses obs / indep |
|---|---|---|---|---|---|---|
| NBA | same player, same stat | 668 | 115 | 0.161 | 0.051 | 26 / 10.6 |
| NBA | same player, other stat | 4,356 | 186 | **0.116** | 0.028 | 150 / 74.4 |
| NBA | teammate | 29,962 | 219 | 0.011 | 0.009 | 639 / 513.7 |
| NBA | opponent | 33,908 | 206 | 0.003 | 0.007 | 696 / 584.7 |
| NBA | game line, same series | 733 | 90 | 0.323 | 0.093 | 46 / 21.3 |
| NBA | game line, cross series | 1,750 | 102 | 0.080 | 0.034 | 61 / 45.8 |
| NBA | game line × prop | 14,442 | 95 | 0.000 | 0.014 | 279 / 251.8 |
| NFL | same player, same stat | 241 | 25 | **0.429** | 0.088 | 19 / 7.7 |
| NFL | same player, other stat | 364 | 29 | 0.079 | 0.054 | 22 / 12.5 |
| NFL | teammate | 4,964 | 60 | 0.019 | 0.017 | 204 / 137 |
| NFL | opponent | 5,596 | 57 | 0.016 | 0.015 | 220 / 160.9 |
| NFL | game line, same series | 42 | 18 | 0.723 | 0.134 | 6 / 3 |
| NFL | game line × prop | 2,084 | 21 | 0.057 | 0.032 | 110 / 71.1 |
| NHL | same player, same stat | 39 | 21 | 0.157 | 0.232 | 1 / 1.2 |
| NHL | same player, other stat | 78 | 19 | 0.093 | 0.081 | 2 / 1.4 |
| NHL | teammate | 3,841 | 112 | **0.089** | 0.027 | 103 / 69.5 |
| NHL | opponent | 4,059 | 108 | 0.013 | 0.020 | 74 / 72.5 |
| NCAAB | game line, same series | 435 | 114 | 0.538 | 0.163 | 57 / 10.3 |
| NCAAB | game line, cross series | 701 | 151 | −0.020 | 0.050 | 14 / 15.5 |
| NCAAF | game line, cross series | 39 | 22 | 0.171 | 0.245 | 2 / 0.5 |

The double-miss column runs above independence even for cross-player pairs with r ≈ 0 (NBA teammates 639 vs 514). That is a level effect: placed asks overstate the hit rate in NFL (hit/ask 0.970), NCAAB (0.968) and NCAAF (0.952). It is not dependence, and it is one reason a raw double-miss count overstates dependence (Maya, §8).

### 4.2 Which stat pairs carry the dependence

**NBA, same player** (placed; ≥ 60 pairs):
- Same side: PTS-YES × 3PT-YES **0.576 (0.143)**; PTS-NO × 3PT-NO 0.433 (0.129); AST-YES × PTS-YES 0.284 (0.099); PTS-YES × REB-YES 0.161 (0.107).
- Opposite sides are hedges: PTS-YES × 3PT-NO −0.196 (0.070); AST-NO × REB-YES −0.138 (0.056); PTS-NO × REB-YES −0.118 (0.057).

**NFL, teammates** (placed; few games, so read with §4.3):
- PASSYDS-NO × RECYDS-NO 0.302 (0.132, 17 games); PASSYDS-YES × RECYDS-YES 0.477 (0.336).
- RECYDS-NO × RECYDS-NO 0.049 (0.050); RECYDS-NO × RSHYDS-NO −0.125 (0.057).

**NHL, teammates:**

| Pair | Pairs (games) | r (SE) | pre-Dec / Dec |
|---|---|---|---|
| PTS-NO × PTS-NO | 1,841 (94) | **0.165 (0.055)** | 0.079 / 0.228 |
| AST-NO × PTS-NO | 218 (8) | 0.258 (0.132) | Dec only |
| GOAL-NO × GOAL-NO | 575 (20) | 0.004 (0.034) | Dec only |
| GOAL-NO × PTS-NO | 536 (15) | −0.087 (0.065) | Dec only |
| All teammate pairs | 3,841 (112) | 0.089 (0.027) | 0.065 / 0.096 |

The NHL mechanism is the one CLA-721 named: one goal credits a scorer and up to two assisters on the same team. A goal NO covers one player's shot outcome, so teammates' goal NOs are close to independent. **The cap belongs on PTS/AST NO, not GOAL NO.**

### 4.3 Box-score evidence

**NBA bridge** (`nba_box_pairs.jsonl`, 344 games, leak-free in-season z):

| Same player | n | box r (SE) | Placed market r (same side) |
|---|---|---|---|
| PTS × 3PM | 1,643 | 0.648 (0.038) | 0.43–0.58 |
| PTS × REB | 1,562 | 0.184 (0.024) | 0.04 / 0.16 |
| AST × PTS | 1,326 | 0.123 (0.029) | −0.01 / 0.28 |
| AST × REB | 992 | 0.140 (0.031) | −0.05 / 0.06 |
| Teammates PTS × PTS | 4,597 | −0.028 (0.014) | ~0 |
| Opponents PTS × PTS | 5,427 | 0.007 (0.011) | ~0 |

Box z-correlation lands close to the market-residual correlation; the market absorbs at most about a third of it. That justifies using box panels as priors in sports where priced legs are thin.

**NFL panel** (`nfl_box_pairs.jsonl`, 2023–2025 regular season; game-clustered SE; low-/high-tail = P(both z < −1) or P(both z > 1) ÷ product of marginals):

| Relation | n | r (SE) | 2025 only | Low-tail | High-tail |
|---|---|---|---|---|---|
| Same WR: receptions × rec yds | 1,867 | 0.713 (0.042) | 0.707 | 3.21 | 3.52 |
| Same TE: receptions × rec yds | 578 | 0.722 (0.059) | 0.672 | 3.66 | 3.48 |
| Same RB: rush yds × rec | 377 | −0.005 (0.046) | −0.042 | 1.10 | 0.53 |
| QB pass yds × own WR rec yds | 1,706 | **0.363 (0.030)** | 0.363 | 1.70 | 2.42 |
| QB pass yds × own TE rec yds | 484 | 0.284 (0.050) | 0.282 | 1.76 | 1.86 |
| QB pass yds × own RB receptions | 294 | 0.205 (0.053) | 0.334 | 1.42 | 1.39 |
| QB pass yds × own RB rush yds | 913 | −0.101 (0.041) | −0.117 | 0.80 | 0.68 |
| Own WR × WR rec yds | 1,124 | 0.014 (0.028) | 0.025 | 1.04 | 1.09 |
| Own RB rush × WR rec yds | 1,977 | −0.057 (0.023) | −0.045 | 0.76 | 0.86 |
| Opposing QB × QB pass yds | 362 | 0.073 (0.048) | 0.068 | 1.13 | 1.51 |
| Opposing QB × WR rec yds | 1,609 | 0.111 (0.028) | 0.135 | 1.15 | 1.40 |
| Opposing RB × RB rush yds | 541 | −0.152 (0.042) | −0.257 | 0.80 | 0.55 |

Reading:
- The NFL analog of "one player's stats move together" is the **passing game**: a QB and each of his pass-catchers. Two receivers on the same team do not compete for the ceiling (r ≈ 0).
- High-tail co-occurrence (2.4×) is larger than low-tail (1.7×). QB + WR YES stacks are the right-tail breakout correlation, and Kalshi prices them leg by leg.
- The game-script hedges are negative: RB rush vs own QB, and opposing RBs.

### 4.4 The parlay test: does dependence cost tickets?

#### 4.4.1 Group all-hit vs independence (`p2_same_player_group_allhit.json`)

| Group | Groups | Mean legs | All-hit observed | Expected (ask × c) | z |
|---|---|---|---|---|---|
| NBA same player | 1,219 | 3.1 | 842 | 819.6 | +1.45 |
| NFL same player | 170 | 2.8 | 105 | 93.6 | +1.88 |
| NHL same player | 95 | 2.1 | 69 | 68.1 | +0.21 |
| NHL teammates PTS-NO (≥ 2 players) | 165 | 4.7 | 98 | 82.6 | **+2.56** |
| — pre-Dec / Dec | 81 / 84 | — | 50 / 48 | 42.5 / 40.1 | +1.76 / +1.86 |
| NFL QB + own pass-catcher NO groups | 21 | — | 13 | 11.1 | — |

Correlated groups clear at or above the independence forecast in every sport. The NHL teammate cap (K9) removes legs whose joint behaviour *helps* a parlay at independent prices.

#### 4.4.2 Why K7 still holds in the NBA: stacked legs are worse legs

Hit − ask in pp (naive SE):

| Sport | Half | Single-leg player | Stacked cross-stat | Stacked nested (same stat) |
|---|---|---|---|---|
| NBA | pre-Dec | +2.0 (1.6), n 419 | +1.6 (1.2), n 631 | −2.8 (2.5), n 226 |
| NBA | Dec | **+3.5 (1.8)**, n 271 | −0.8 (0.9), n 1,363 | −1.5 (0.9), n 1,529 |
| NFL | pre-Dec | −5.0 (2.3) | +2.6 (4.3) | −0.6 (2.9) |
| NFL | Dec | −8.1 (7.0) | −5.0 (6.3) | −4.9 (2.9) |
| NHL | pre-Dec | +1.9 (1.6) | n 2 | +7.0 (4.9) |
| NHL | Dec | +0.7 (1.5) | −2.3 (3.1) | +2.9 (6.0) |

In the NBA, legs on stacked players are priced worse than legs on singles, in both halves for nested rungs and in December for cross-stat legs. This matches CLA-282's "stacked same-player legs −3.8 pp". The likely mechanism is selection: the placer stacks players with many listed lines, and those lines are the ones Kalshi prices tightest. NFL and NHL show no consistent stacking penalty.

#### 4.4.3 Walk-forward: should κ get a correlation credit?

I fit the sport's calibration c and the pair r on pre-Dec groups. I then forecast December group all-hit with the pairwise approximation P ≈ Π p · Π_{i<j}(1 + r√(q_i q_j / p_i p_j)) and compared it with independence.

| Group | r (pre-Dec) | Dec groups | Observed | Independent | Credit | Brier independent | Brier credit | Δ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA same player | 0.169 | 871 | 585 | 599.3 | 649.3 | 0.2078 | 0.2135 | **+0.0057 (0.0028)** |
| NFL same player | 0.303 | 60 | 35 | 32.5 | 43.9 | 0.2219 | 0.2853 | +0.063 (0.039) |
| NHL same player | 0.554 | 74 | 52 | 56.9 | 61.1 | 0.2096 | 0.2187 | +0.0091 (0.0071) |
| NHL teammates PTS-NO | 0.079 | 84 | 48 | 44.9 | 49.3 | 0.2195 | 0.2188 | −0.0008 (0.0069) |

**The correlation credit fails walk-forward** for same-player groups. December NBA stacks cleared *less* often than independence (585 vs 599), because the stacking selection penalty (§4.4.2) outweighs the correlation. The pairwise product also over-credits groups of 3+ legs. For NHL teammates the credit is a wash.

So:
- Do not add a correlation term to κ or to any leg probability.
- Do not cap NHL teammate legs on probability grounds.
- Keep one leg per player because of the selection penalty and exposure, not because of correlation.

**RFQ markup vs stacking** (`ticket_px` × `tl3`; 318 tickets with every ask known and ≥ 4 legs). Median log markup per leg, ln(px) − Σ ln ask over n:
- 0.0137 with no stacked legs (237 tickets, mean 30 legs);
- 0.0141 with up to 20% stacked (24 tickets, 44 legs);
- 0.0155 with more than 20% stacked (57 tickets, 49 legs).
- OLS slope 0.0041 per unit stacked share.

At 30% stacked on 49 legs that is about 6% on price. It is confounded with leg count and is not significant on its own. Makers do not obviously price same-player correlation.

### 4.5 Game-line boosters by sport

- **Same series in one game correlates strongly:** NCAAB 0.538, NFL 0.723, NBA 0.323, NHL 0.211 (§4.1). These are mostly alternate strikes of one spread or total. Rule: one leg per series per game. CLA-705 already caps non-prop legs at 2 per game.
- **Cross-series pairs:**
  - NCAAB spread-NO × total-YES −0.136 (0.063, 90 games). This is the "middle" CLA-717 found (−0.112) on a different extract: a replication.
  - NBA team-total-YES × game-total-YES 0.283 (0.135) is near-nested.
  - NBA spread × total and NHL spread × total are null (|r| < 0.05 or SE ≥ 0.12).
- **Boosters across games** were independent at the mid in CLA-087; not re-tested.

### 4.6 Spread-tax supply by sport (`pool_supply_by_sport.jsonl`)

**Unique pregame two-sided legs with mid ≥ 0.90**, latest quote per ticker across 92 snapshots:

| Sport | Kind | Legs at mid ≥ .90 | Width ≤ 1¢ / 2¢ / 3–4¢ / 5¢+ | Median τ | Pass K4+K5 | Ask ≥ 96¢ |
|---|---|---|---|---|---|---|
| NBA | *PROT prop | 234 | 28 / 31 / 106 / 69 | 1.41 | 78 | 104 |
| NBA | spread | 92 | 49 / 19 / 8 / 16 | 1.25 | 18 | 92 |
| NBA | team total | 64 | 27 / 11 / 20 / 6 | 1.34 | 24 | 45 |
| NFL | *PROT prop | 28 | 2 / 6 / 16 / 4 | 1.31 | 10 | 7 |
| NFL | spread | 22 | 18 / 4 / 0 / 0 | 1.09 | 19 | 5 |
| NFL | team total | 34 | 13 / 10 / 10 / 1 | **1.76** | 1 | 34 |
| NFL | game total | 6 | 6 / 0 / 0 / 0 | 1.09 | 6 | 0 |
| NHL | team total | 21 | 7 / 7 / 2 / 5 | 1.21 | 12 | 9 |
| NHL | spread | 7 | 4 / 0 / 1 / 2 | 1.30 | 3 | 2 |
| NCAAF | spread | 12 | 6 / 5 / 1 / 0 | 1.17 | 11 | 6 |
| NCAAF | team total | 10 | 5 / 1 / 4 / 0 | 1.50 | 2 | 8 |

The pools hold no NHL or NCAAF player props, no NCAAB (excluded by order) and no MLB (off-season). One-sided books were already absent from the pools (0 rows with bid < 0.30).

τ grows as the ask nears 1: a 99/98 book has τ ≈ 1.5. NFL team totals at 99¢ are cheap in risk but pay almost no multiplier, so K5 drops them. That is correct for multiplier efficiency.

**Multiplier available per snapshot** (anchors: *PROT YES, the safest rung per player; boosters: best τ per series, ≤ 2 per game):

| Variant | Median multiplier | Note |
|---|---|---|
| Anchors, K3 as written (ask ≥ 96¢, width ≤ 2¢) | **1.00×** (0 anchors) | The 2¢ cap removes every anchor |
| Anchors, ask ≥ 96¢, any width | 1.33× (12 anchors) | Each anchor buys only ~0.03 of log-price |
| Boosters, full K rules | 2.78× | NBA 1.41×, NFL 1.24×, NHL 1.09×, NCAAF 1.05× |
| Boosters, no τ cap | 4.43× | — |
| Boosters, no τ cap, no game cap | 4.6× | — |
| **K rules (anchor width cap dropped)** | 25×+ on 8 of 92 snapshots | — |
| All relaxed (*PROT ≥ 90¢ any width + all boosters) | 50×; 100×+ on 34 of 92 | Breaks G5 (*PROT < 96¢ −6.9 pp, CLA-695) |

**Cross-sport conclusion.** Adding sports does not fix supply: NFL, NHL and NCAAF together add about 1.4× at the median. A 100×+ rung under the standing orders needs legs the pool does not carry: standard-series player NO ceilings, which are Blaine's call under "no player NO ceiling traps" (CLA-717). CLA-734 ("count is the failure") and CLA-705 (PASS-only median 10×) reached the same point by other routes.

### 4.7 Dabble (`legs_graded.jsonl`, 537 unique legs, Nov 28–Dec 11)

| League | Relation | Pairs (games) | r (SE) |
|---|---|---|---|
| NBA | teammates | 251 (39) | 0.108 (0.052) |
| NBA | opponents | 280 (35) | −0.079 (0.061) |
| NHL | teammates | 160 (57) | 0.022 (0.087) |
| NHL | opponents | 206 (51) | 0.105 (0.080) |
| NFL | all | < 50 | — |

Dabble legs sit at p ≈ 0.62–0.73, far below Kalshi 90¢ legs, and mix "more" and "less" sides. The NBA teammate +0.108 is a small-sample signal unlike Kalshi's 0, possibly a usage-sharing effect of mixed sides. It does not change the B-rules. On a 16-leg all-or-nothing slip, positive correlation again raises P(16/16), so the per-game cap B3 is a variance control, not an accuracy rule.

## 5. Per-sport transfer

| Sport | Analog of CLA-721 idea | Data on disk | Expected effect on leg/ticket hit | Test plan |
|---|---|---|---|---|
| **NBA** | Direct. Mid pricing, τ, one leg per player, no teammate cap. | Tracker (Dec 3–26), placed 5,771 unique legs, 344 box scores, pools | τ ranking: ticket P(win) ×2.2 at 100× vs ask-ranking (CLA-721, cost side). K7: +3 to +4 pp per replaced stacked leg (Dec) through selection. Correlation itself neutral. | Forward: stacked − single hit − ask, game-clustered, t ≥ 3 over ≥ 3,000 legs. Ticket κ_real ≤ 1.15 over 30 dry-run tickets. |
| **NFL** | Same-player rec × rec-yds is mechanical (r 0.71). Cross-player dependence is the **passing-game entity** (QB + own pass-catchers, r 0.28–0.36). Teammate WRs independent. Game-script hedges negative. | Placed 1,459 unique legs (887 with ask; 25–60 games per cell); weekly box 2020–2025 + 2026; pools (*PROT props, spreads, totals); no tracker, so no width history | Ticket: QB + WR same-side stacks clear more often than independence (box high-tail 2.4×). No probability credit (walk-forward fails). Spreads τ 1.09 are the cheapest NFL boosters; 99¢ team totals τ 1.76 are wasteful. | Shadow-tag `pass_game_entity` on every NFL ticket. Forward over ≥ 40 games with same-side QB/receiver pairs: market residual r, lower 95% bound > 0. Group all-hit vs independence. Width/τ logged at T_refresh to build the missing tracker history. |
| **NHL** | Teammate PTS/AST NO correlate (0.165); GOAL NO do not (0.004). Same-player sample tiny. | Tracker NHL points (Dec), placed 1,904 unique legs, pools (no player props since Dec 26) | K9 cap removes legs whose joint clearing is *above* independence (98 vs 83). Remove as a probability rule; keep ≤ 3 per team as exposure only. Team totals τ 1.21 are usable boosters. Tail-total NO Over 9.5 keeps goalie/xG/referee filters. | Forward: teammate PTS-NO group all-hit vs independence over ≥ 150 groups. Re-check K4's 2¢ NHL width cap (CLA-721: 85–90 band at 3¢+ −8.8 pp, n 76). |
| **NCAAB** | Research only (live excluded). Nested same series r 0.54; spread-NO × total-YES middle −0.136; τ booster pattern (CLA-721 §3.1). | Tracker to Dec 23, placed 709 unique legs, ESPN summaries with DK lines | Not live. The middle veto would apply if Blaine ever re-admits NCAAB. | None live. Keep as research evidence; the frozen middle veto is tested on the opened holdout. |
| **NCAAF** | Game lines only: one per series per game, ≤ 2 per game; τ ranking. | Placed 351 unique legs, only 55 with ask; pools (12 spreads, 10 team totals at mid ≥ .90); `data/raw/cfb` scoreboard/summary (untested here) | Spreads τ 1.17 usable; team totals τ 1.50 mostly dropped. Supply ~1.05×; bowl season only. | Bowl/CFP slates: log τ and width at T_refresh. Spread × total residual r from `data/raw/cfb/summary` with DK lines, if present (unverified). |
| **MLB** | Batter hits × total bases is mechanical (NFL rec × rec-yds analog). Teammates' hits/RBI/runs share the lineup run environment (NHL-points analog). Pitcher K vs opposing team total is negative (hedge). | 9 placed legs (Sep 23), no asks, no pool rows (off-season), no MLB box panel in `data/raw`. CLA-710: same-game pitcher K r 0.043. | Expected NHL-like teammate r ~0.1–0.2 on hits/runs props, so the same conclusion: no cap on probability grounds, entity tag for exposure. | Freeze `cla749.leg_rules.v2` before Opening Day 2027. First 30 slates: tracker quotes for hits/TB/K props with bid/ask; pair r by relation; group all-hit vs independence; τ supply. |

## 6. Rules: `cla749.leg_rules.v2` (Devon), as amendments to CLA-721 v1

Standing orders override everything here: Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, no NCAAB on live tickets, Core 6 only, Dabble exactly 16, switch player rather than take a tighter rung.

| # | v1 (CLA-721) | v2 (this pass) | Type | Status |
|---|---|---|---|---|
| K3 | *PROT anchors at ask ≥ 96¢, width ≤ 2¢ | **Ask ≥ 96¢; no width cap on anchors.** Rank by mid, then τ. Log width. | BLOCK under 96¢, ORDER | SHADOW. The 2¢ cap removed every anchor in 92 of 92 snapshots; 96¢+ *PROT hit 75/75 (CLA-695). |
| K7 | One leg per player: correlation | One leg per player across all stats (NBA, NFL, NHL). **Rationale changed** to selection (NBA stacked legs −0.8 to −1.5 pp vs singles +3.5, Dec) and exposure. Correlation is not a reason. | BLOCK → switch player | PROMOTE-CANDIDATE unchanged (exposure rule, only removes legs) |
| K7b | — | No opposite-side legs on one player or one passing-game entity (NBA PTS-YES × 3PT-NO r −0.20; NFL RB rush × own QB r −0.10) | BLOCK | SHADOW. Already implied by K7 for players; new for NFL entities. |
| K9 | NHL points NO ≤ 2 per team (correlation) | **≤ 3 per team, PTS/AST NO only, as an exposure cap.** GOAL NO not counted. No probability adjustment. | BLOCK (exposure) | SHADOW |
| K13 | — | NFL `pass_game_entity` = QB + his pass-catchers (WR/TE/RB receiving legs). Same-side legs allowed on a ticket. Wave exposure per entity ≤ 40% of wave stake, the CLA-370 player cap. | Exposure ledger | SHADOW |
| K14 | — | Game lines: one leg per (game, series). NCAAB/NCAAF/NFL: no spread-NO with total-YES in one game (middle). | BLOCK | Middle: SHADOW (r −0.136, CLA-717 −0.112). Series cap: compliance with CLA-705. |
| K15 | — | No correlation credit in κ or leg p | — | REJECTED as a probability input (walk-forward §4.4.3) |
| K5/K10 | τ ≤ 1.25, κ ≤ 1.15 | Unchanged, applied to boosters in every sport. NFL 99¢ team totals fail τ (median 1.76): correct. | BLOCK | As CLA-721 |
| B3 | ≤ 3 legs per game, 1 per player | Unchanged; also 1 per NFL passing-game entity per side (variance) | — | SHADOW |

### 6.1 Prototype (Python, unexecuted; mirrors the jq used here)

```python
import math
from collections import defaultdict

NFL_PASS = ("KXNFLPASSYDS", "KXNFLRECYDS", "KXNFLREC", "KXNFLPASSCOMP", "KXNFLPASSTDS")

def stat(series):
    return series.replace("PROT", "")

def player_key(ticker):
    p = ticker.split("-")
    return p[2] if len(p) >= 4 else None

def team_side(game_token, pk):
    tm = game_token[7:]                       # strip YYMMMDD
    if len(tm) == 6:
        return "A" if pk.startswith(tm[:3]) else "H"
    if len(tm) == 4:
        return "A" if pk.startswith(tm[:2]) else "H"
    if pk.startswith(tm[2:]):
        return "H"
    if pk.startswith(tm[3:]) and not pk.startswith(tm[:3]):
        return "H"
    return "A"

def entities(leg, sport, qb_of_team):
    """Exposure entities a leg belongs to. qb_of_team: {(game, side): qb_pk} from the pool roster."""
    t, s, sd = leg["ticker"], stat(leg["series"]), leg["side"]
    g = t.split("-")[1]
    pk = player_key(t)
    out = []
    if pk:
        out.append(("player", pk))
        side = team_side(g, pk)
        if sport == "NFL" and s.startswith(NFL_PASS):
            out.append(("pass_game", g + ":" + side, sd))
        if sport == "NHL" and sd == "no" and s in ("KXNHLPTS", "KXNHLAST"):
            out.append(("nhl_team_pts_no", g + ":" + side))
    else:
        out.append(("game_series", g + ":" + s))
    return out

def lint_ticket(legs, sport_of, qb_of_team, wave_entity_stake=None, stake=None):
    """Lint one ticket. sport_of maps a leg to its sport code ("NBA", "NFL", ...)."""
    seen = defaultdict(list)
    for L in legs:
        for e in entities(L, sport_of(L), qb_of_team):
            seen[e[:2]].append((L, e[2] if len(e) > 2 else L["side"]))
    v = []
    for (kind, key), items in seen.items():
        sides = {sd for _, sd in items}
        if kind == "player" and len(items) > 1:
            v.append(("DUP_PLAYER", key))                                       # K7
        if kind in ("player", "pass_game") and len(sides) > 1:
            v.append(("MIXED_SIDE_ENTITY", key))                                # K7b
        if kind == "nhl_team_pts_no" and len(items) > 3:
            v.append(("NHL_TEAM_PTS_NO_CAP", key))                              # K9 v2
        if kind == "game_series" and len(items) > 1:
            v.append(("DUP_SERIES_IN_GAME", key))                               # K14
    by_game = defaultdict(dict)                                                  # K14 middle
    for L in legs:
        if player_key(L["ticker"]) is None:
            g = L["ticker"].split("-")[1]
            by_game[g][stat(L["series"])] = L["side"]          # e.g. KXNCAAFSPREAD, KXNFLTOTAL
    for g, d in by_game.items():
        sp = next((x for k, x in d.items() if k.endswith("SPREAD") and "1H" not in k), None)
        tot = next((x for k, x in d.items()
                    if k.endswith("TOTAL") and "TEAM" not in k and "1H" not in k), None)
        if sp == "no" and tot == "yes":
            v.append(("SPREAD_NO_TOTAL_YES_MIDDLE", g))
    kappa = sum(math.log(L["mid"]) for L in legs) / sum(math.log(L["ask"]) for L in legs)
    return {"violations": v, "kappa": kappa,
            "p_win_ind": math.prod(L["mid"] for L in legs)}
```

### 6.2 Shadow output schema (`cla749.dependence_audit.v1`, one row per dry-run ticket)

```json
{"schema":"cla749.dependence_audit.v1","ticket_label":"D29_…","slate":"2026-12-29","target_mult":100,
 "n_legs":49,"sports":{"NBA":31,"NFL":12,"NHL":6},
 "kappa":1.08,"p_win_ind":0.0072,"expected_misses":4.6,
 "anchors":{"n":9,"min_ask":0.96,"max_width_c":5},
 "entities":[{"kind":"player","key":"DENJMURRAY27","legs":1},
             {"kind":"pass_game","key":"26DEC29WASMIN:H","legs":2,"sides":["yes"]},
             {"kind":"nhl_team_pts_no","key":"26DEC29SJSEA:A","legs":3}],
 "violations":[],"n_dup_player":0,"n_mixed_side":0,"nhl_team_pts_no_max":3,"pass_game_max":2,
 "middle_pairs":0,"dup_series_in_game":0,
 "wave_entity_share_max":0.31,"supply_mult_available":2.8,
 "postmortem":{"misses":null,"miss_entities":null,"group_allhit_vs_ind":null}}
```

Post-mortem, per settled ticket: misses by entity kind. Per slate, group all-hit observed vs independence for each entity kind (player, pass_game, nhl_team_pts_no), cumulated. Alert if any kind runs below independence by more than 2 SE over 100+ groups.

## 7. Promotion criteria

| Item | Verdict | Before any live use |
|---|---|---|
| K7 with the new rationale | PROMOTE-CANDIDATE (unchanged) | Blaine's yes. Forward stacked − single hit − ask in NBA, t ≥ 3 (≥ 3,000 forward legs at the observed 3–4 pp gap and ~1 pp SE). |
| K3 anchor width cap dropped | SHADOW, high priority | Blaine's yes. Forward: 96¢+ *PROT YES hit ≥ ask over ≥ 200 unique forward legs, with width logged. |
| K9 relaxed to ≤ 3, GOAL NO excluded | SHADOW | ≥ 150 forward teammate PTS-NO groups: all-hit ≥ independence (lower 95% bound of obs/exp ≥ 0.95) |
| K13 NFL pass-game entity | SHADOW (exposure only) | ≥ 40 forward NFL games: market residual r for same-side QB/receiver pairs with lower bound > 0; entity stake share logged |
| K14 middle veto | SHADOW | Replicated twice (CLA-717, CLA-749). Live use is moot while NCAAB is excluded. NFL/NCAAF analog: ≥ 100 forward spread × total pairs. |
| K15 correlation credit | REJECTED | Re-open only with a copula fit that beats independence on walk-forward Brier at t ≥ 3 |
| MLB / NCAAF rules | Frozen spec | Opening Day 2027 and bowl slates per §5 |

Paper-test on single contracts first. Every version tested counts in the ledger. The Dec 27+ holdout stays sealed, and promotion needs a forward t ≥ 3.0.

## 8. Red team (Maya)

1. **Double misses were the wrong metric, and CLA-721 used them.** Its K7/K9 rationale ("stops paying for correlated legs at independent prices") has the sign backwards for a buyer: correlated legs at independent prices are a buyer's gift. Its 23 vs 6.9 player-day count also compared "any ticket had ≥ 2 misses" against the maximum pair-sum expectation (`CLA-721_scripts/README.md`, Q6c program), which inflates the observed side across waves. The correct test is group all-hit (§4.4.1), and it shows no harm.
   CLA-752 (running in parallel, from CLA-720) reached the same conclusion for a teammate-absence cap: "a cap can't raise P(win); positive ρ helps parlays". CLA-748 measured opposing-RB rush ρ −0.077 (here −0.152 box, −0.257 in 2025). I learned of both only from the memory index after the analysis was done, so treat them as independent agreement.
2. **But the "gift" did not show up walk-forward either.** December NBA stacks cleared below independence. Either the selection penalty dominates, or makers price some stacking (markup 0.0155 vs 0.0137 per leg; confounded with leg count). Do not chase correlated stacks for multiplier on this evidence.
3. **Residuals use the ask, not the mid.** Placed legs have no bid in `tl3`. A level bias in the ask shifts mean residuals by ~1–3 pp. That moves r by at most ~0.01 at these variances, but it does inflate double-miss counts (§4.1 note).
4. **NFL placed cells are small** (17–60 games), and many legs come from a few heavy tickets (one OPP REC × REC cell has 4 games). The NFL dependence conclusions rest on the 3-season box panel. The NBA bridge says box ≈ market for same-player pairs; that has not been checked for cross-player NFL pairs.
5. **The pairwise multiplicative credit is crude** for groups of 4+ legs (NHL teams average 4.7). A Gaussian copula (CLA-055 showed jq can run one) is the right instrument before any credit is re-opened.
6. **The supply result depends on pool composition.** The pools omit standard-series player NO ceilings and NHL props. Dec 26–28 had NFL week 17 and a thin NHL slate. Different slates will move the medians, not the conclusion that anchors are worth about 0.03 log each.
7. **Multiple testing.** About 210 cells were inspected (`CLA-749_scripts/README.md`); Holm's first step needs |z| > ~3.7. These survive:
   - NFL box QB × WR (t 12) and QB × TE (t 5.7);
   - the mechanical same-player box pairs;
   - NBA placed same-player other stat (t 4.1);
   - NFL placed nested same stat (t 4.9);
   - NBA PTS-YES × 3PT-YES (t 4.0).

   These do not: NHL teammate PTS-NO (t 3.0); the group all-hit z (max 2.56); the walk-forward NBA Brier gap (t 2.0); the middle veto (t 2.2).

## 9. Exploration log (Sora)

Not appended to `research/alpha_scanner/EXPLORATION_LOG.md`, because this brief writes only its report.

- **Testable: nested same-direction rungs.** NO Over 9.5 and NO Over 10.5 on one total, or YES 20+ and 25+ on one player: if the tighter leg hits, so does the looser one, so P(both) = P(tighter). If RFQ makers price combos as a product of asks, the looser leg adds multiplier at zero added risk. Paper check on existing fills: markup per leg on tickets with nested same-direction pairs vs without. Kalshi may also refuse such combos; that is unverified (no web access). It would need Blaine's sign-off: it touches the "never a tighter rung on the same player" order only in spirit, since both rungs are held.
- **Testable: NFL right-tail breakout stacks.** QB pass YES floor + his WR1 rec-yds YES floor co-occur at 2.4× independence in the high tail (box, 3 seasons). If Kalshi prices them independently, a `*PROT` QB anchor + `*PROT` WR anchor pair beats two unrelated anchors at the same multiplier. Forward test: pair all-hit vs Π ask over ≥ 40 games.
- **Dead end: a correlation credit in κ.** Walk-forward Brier was worse (§4.4.3). The selection effect, not the dependence, decides stacked tickets.
- **Inverse side (EE² mirror):** game-script hedges (RB rush vs own QB −0.10, opposing RBs −0.15, NBA PTS-YES × 3PT-NO −0.20) cost a parlay multiplier for no gain. They belong on Dabble only if a payout pays partial credit, which the 16-leg format here does not.
- **Contrarian hypothesis (game theory):** if RFQ makers start pricing stacked same-player and same-entity legs, the selection penalty becomes the only effect, and K7 strengthens. Track the per-leg markup vs stacked share monthly (one jq pass on new fills) as a zero-cost monitor.

## 10. Limitations

- Placed legs carry the ask only. Their decision time is the placement, not the tracker's T_refresh. Leg selection was not random (the placer's own choices).
- No NFL, NCAAF or MLB width history at decision time. τ for those sports comes from pools only (Dec 26–28).
- MLB is off-season with no priced data. NCAAF has asks on only 55 placed legs.
- I did not open the CFB ESPN summaries or any MLB statcast extract; those are listed as untested.
- One-sided-book handling is taken from CLA-692/695 and not re-tested here (the pools had none).
- The RFQ markup check is confounded by leg count and ticket date.

## 11. Files (`research/claude_architect/reports/CLA-749_scripts/`)

| File | What |
|---|---|
| `u749.jsonl` | 10,207 unique graded placed legs (market × side), Oct 9–Dec 26, with player, team side, stat, mean ask, result |
| `p1_placed_pair_dependence.jsonl` | §4.1 table |
| `p2_same_player_group_allhit.json` | §4.4.1 same-player rows |
| `nfl_pg.jsonl`, `nfl_z.jsonl`, `nfl_box_pairs.jsonl` | NFL box extract, leak-free z, pair table (§4.3) |
| `nba_box_pairs.jsonl` | NBA box bridge (§4.3) |
| `pool_supply_by_sport.jsonl` | Per-snapshot anchor and booster supply by sport (§4.6) |
| `README.md` | Programs, inline-jq notes, and the look count |
