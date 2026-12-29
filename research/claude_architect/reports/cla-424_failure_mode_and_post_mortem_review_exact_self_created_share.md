# CLA-424: Failure-mode and post-mortem review of exact self-created share of all shot attempts (catalog NBA-08)

Claude Architect, Worker 4. Written 2026-12-27, about 21:54 to 22:30 PT. Research only: no bets, no RFQs, no production edits, no commits, no daemon restarts. No SQLite database or `-wal`/`-shm` file was opened. Results for Dec 27 and later were not read; the ticket ledger used here ends on Dec 26 and the box scores end on Dec 25.

Programs, extracts and pass outputs: `research/claude_architect/reports/CLA-424_scripts/` (the README there has every program as run). `python3` was refused in this runner, so everything was computed with inline `jq`. The Python in section 9 is a port that has never been run.

---

## 0. Verdict

**The self-created share of a player's shot attempts does not explain why our December NBA tickets lost. No veto built from it would have turned a single losing ticket into a winner without giving back more winning legs than it saved.** This is the fifth brief to find the same thing. It agrees with CLA-145 (twin null), CLA-235 (prototype null) and CLA-329/330 (leg rules null except two leads).

What the review shows:

1. **Ticket set.** 244 real Kalshi tickets with at least one NBA leg, Dec 3–26. They carried 10,096 legs (median 36 legs a ticket) and 1,452 misses (median 6 a ticket). 4 tickets were clean and 18 had at most one miss. 6,361 of the legs were NBA player props.
2. **Calibration by creation tier.** On 2,539 unique placed NBA YES and NO prop legs with an ask and a tier, no tier cell differs from its ask by 2.5 date-clustered standard errors. Tier effects flip sign between markets and between date halves.
3. **Ticket-level counterfactuals.** Six rules built from the topic flagged 927 ticket-legs on 214 tickets. They would have removed 151 misses and 776 winners. Together they would have made 1 ticket clean (19 legs, $2.50 stake), and only through rule V3, which is harmful overall: its legs hit 4.6 points **above** their ask. On 3 of the 4 clean tickets they would have cut winning legs.
4. **Universe check.** On the 2,862-row box-score feature panel (no prices), creation tier does not change points-floor hit rates at a fixed SD cushion (93.7%, 94.3% and 94.5% at a 1.5 SD cushion). High self-created three-point share *raises* the 1+ threes rate rather than lowering it (85.8% vs 79.7%).
5. **Walk-forward.** Tier-specific ask adjustments fitted on Dec 3–16 and tested on Dec 17–26 (609 unique YES legs, 7 dates) score Brier 0.13599. A single global haircut scores 0.13587 and the raw ask 0.13723. The tier adds nothing.

What did cost these tickets: the same three failure modes earlier briefs named, re-measured on this ticket set (section 6):

- **`*PROT` YES legs under 96c.** 2,010 NBA ticket-legs hit 83.4% against an 89.1% ask, 96 misses more than the ask implied. On 14 tickets every miss was such a leg and at least two legs would have been left.
- **Thin points cushions.** 129 unique points YES legs with an SD cushion under 1.0 hit 76.7% against an 85.4% ask (z −1.86). The "low creator" cell (V1) is this same effect: above a 1.0 cushion low creators hit 81.3% against 84.6%.
- **Leg reuse.** 49 missed legs that each sat on 4 or more tickets account for 318 of the 774 missed NBA ticket-legs (41%).

**Recommendation.** Keep NBA-08 as a *tag only* field (R0, $0). Do not build the scraper for an exact self-created feed. Fold the two live leads into existing shadow rules:

- Prefer star-creator assist floors (R3). This replicates CLA-330 F3 on placed legs: 37 of 39 vs a 90.2% ask, z 2.2.
- Treat "creator out → teammate assist YES" as a shadow veto (R4). CLA-330 F2 points the same way here: 7 of 11, 3 dates.

The fixes that would actually have raised ticket hit rates are the cushion lint (C1, CLA-329) and the leg-reuse cap (CLA-410 R3). Both are shadow-only under the research hold, and neither depends on this topic.

---

## 1. Scope, data and hold compliance

| Item | Value |
|---|---|
| Sport | NBA only. The topic is a basketball shot-creation stat; NCAAB legs are excluded from live tickets by standing order. No soccer, tennis or UFC. |
| Ticket source | `CLA-269_scripts/audit_legs_replay.jsonl`: 10,953 real placed ticket-legs, fully priced tickets, Dec 3–26 |
| NBA-bearing tickets | 244 (10,096 legs, 1,452 misses; 4 clean, 18 with at most one miss) |
| NBA prop ticket-legs | 6,361 (PTS 1,496; 3PT 1,227; AST 1,049; REB 2,182; PRA 303; STL 86; BLK 18) |
| Box and feature source | `CLA-145_scripts/pg145.jsonl` (box, Oct 20 – Dec 25), `feat145.jsonl` (2,862 strictly-prior feature rows), `CLA-330_scripts/rows330.jsonl` (primary creator in/out, spread) |
| Same-game box join | 3,494 of 6,361 ticket-legs. No box exists on disk for Dec 22, Dec 23 or Dec 26, and only 2 of the Dec 25 games are on disk. |
| Features | 3,322 legs have a same-game feature row. 2,528 more use the player's most recent earlier feature row (carry-forward, at least one game stale). 511 legs have no feature row. |
| Holdout | Dec 27+ results sealed. Nothing from Dec 27 or later was opened. |

**Join.** The ticker player token is the third dash part minus its three-letter team prefix, with digits removed (`MIAGANTETOKOUNMPO7` → `GANTETOKOUNMPO`). It is matched to `date | first initial + rest of name, letters only, upper case` (fallback: first initial + last word, suffixes Jr./Sr./II/III/IV removed). Collisions such as Jalen and Jaylin Williams resolve to whichever row was written last; CLA-329 and CLA-330 documented the same trap.

**Unit of analysis.** "Ticket-legs" count a leg once per ticket. "Unique legs" collapse copies of the same market ticker and side, with the ask averaged across copies. Hit-rate and calibration claims use unique legs; ticket counterfactuals use ticket-legs. Standard errors cluster by slate date, which is conservative, because legs on one slate share news and game script.

---

## 2. Exact feature definitions

All features are strictly prior to the game: they are computed from the player's earlier games only, by CLA-145's stages, and parity with CLA-235 is checked.

| Name | Definition |
|---|---|
| `scs` (twin of exact self-created share) | Σ over the player's earlier field-goal attempts (makes **and** misses) of the as-of league unassisted share of makes for that ESPN shot type, ÷ total attempts. The league table uses earlier dates only. This is the catalog's "self-created attempts / all attempts, including misses", with each miss scored by its shot type. |
| `um` (free proxy) | Unassisted makes ÷ makes, over earlier games. r = 0.97–0.98 with `scs` (CLA-145). |
| `sc36` | Self-created attempts per 36 minutes, over earlier games. |
| `sc3s` | Self-created share of three-point attempts (pull-up and step-back types). |
| `t_sc` (realised; **post-game only**) | Self-created attempts in the graded game. Used only to label failure modes, never as a predictor. |
| Tier | `LOW` if scs < 0.20, `MID` if 0.20 ≤ scs < 0.35, `HIGH` if scs ≥ 0.35. The Nov 4 – Dec 2 terciles at 15+ minutes were 0.206 and 0.351, and CLA-330's tiers break at 0.19 and 0.34. |
| Star | Tier `HIGH` and last-20 points mean ≥ 20. |
| SD cushion `cz` (points YES) | (m20 − k + 0.5) ÷ max(sd20, 0.30 × m20), where k is the rung (CLA-329). |
| `sc3s` top tercile | sc3s ≥ 0.194 (Nov 4 – Dec 2 tercile at tp20 ≥ 1, 15+ minutes). |
| Creator out | From rows330: the team's as-of primary creator (most self-created attempts per game over the previous six team games) did not play. This is a **realised** absence; no as-of injury files exist for past slates. |

---

## 3. Placed-leg calibration by creation tier

### 3.1 By class (ticket-legs, `p1_class_tier.json`)

| Class | Ticket-legs | Hit | Ask | Gap (pp) | z | LOW | MID | HIGH | Star |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Prop NO ceilings | 2,443 | 88.3 | 88.5 | −0.2 | −0.2 | −1.4 | +0.1 | +0.8 | +3.2 |
| `*PROT` YES floors | 1,829 | 87.4 | 90.5 | −3.0 | −1.9 | +3.1 | −6.1 | −4.0 | −3.6 |
| Standard YES floors | 855 | 82.2 | 86.8 | −4.6 | −1.7 | −6.7 | −3.4 | −4.0 | −0.2 |

The protected cell covers 5 slate dates (Dec 21–26). The LOW protected cell (+3.1) is mostly rebound legs for bigs (section 3.2), so it is a market mix, not a creation effect.

### 3.2 Unique legs by market, side and tier (`p3_unique_legs.json`)

Cells show unique legs, hits, hit %, ask %, gap and z.

| Market / side | All | LOW | MID | HIGH | Star |
|---|---|---|---|---|---|
| PTS YES | 255: 80.8 vs 87.1, −6.3, z −1.9 | 45: 71.1 vs 83.5, −12.4, z −1.7 | 96: 80.2 vs 87.3, −7.1, z −1.2 | 114: 85.1 vs 88.3, −3.2, z −1.2 | 54: 83.3 vs 88.9, z −0.8 |
| 3PT YES | 267: 87.6 vs 87.4, +0.2 | 57: 91.2 vs 85.6, +5.6, z 1.4 | 90: 90.0 vs 87.3, +2.7, z 1.3 | 120: 84.2 vs 88.4, −4.3, z −1.1 | 53: 86.8 vs 88.6 |
| AST YES | 203: 84.2 vs 88.9, −4.7, z −2.1 | 7: 4 of 7 | 79: 81.0 vs 87.4, −6.4, z −1.3 | 117: 88.0 vs 90.3, −2.2, z −1.0 | **39: 94.9 vs 90.2, +4.7, z 2.2** |
| PRA YES | 50: 74.0 vs 86.3 (4 dates) | 14: 85.7 vs 86.1 | 21: 57.1 vs 84.5 | 15: 86.7 vs 89.2 | 5 |
| REB YES | 455: 87.9 vs 89.6, −1.7 | 174: 92.0 vs 90.2, +1.8 | 152: 83.6 vs 89.3, −5.7, z −1.4 | 129: 87.6 vs 89.2 | 58 |
| PTS NO | 393: 88.3 vs 87.9, +0.4 | 138: 90.6 vs 88.9, +1.7 | 118: 83.1 vs 88.3, −5.3, z −1.4 | **137: 90.5 vs 86.5, +4.0, z 1.4** | 37: 94.6 vs 85.4 |
| 3PT NO | 331: 90.3 vs 90.3, 0.0 | 121: 89.3 vs 90.3 | 99: 86.9 vs 90.9, −4.0 | 111: 94.6 vs 89.7, +4.9, z 1.7 | 38 |
| AST NO | 246: 89.4 vs 89.9 | 83: 92.8 vs 90.8 | 79: 93.7 vs 90.7 | 84: 82.1 vs 88.3, −6.2, z −1.1 | 22: 81.8 vs 88.7 |
| REB NO | 339: 90.9 vs 88.6, +2.2 | 139: 88.5 vs 88.4 | 94: 91.5 vs 88.2 | 106: 93.4 vs 89.3, +4.1, z 1.7 | 33 |

How to read this:

- **No cell reaches |z| = 2.5.** The largest are the star assist YES floors (+4.7, z 2.2) and the market-level AST YES gap (−4.7, z −2.1), which does not depend on tier.
- **The patterns are not monotone in creation.** For PTS YES, LOW < MID < HIGH, which fits "low creators depend on teammates". For 3PT YES the order reverses (HIGH worst) and REB YES is worst in MID. A real creation mechanism would not flip like this between markets.
- **Right-tail breakouts are not a NO-ceiling trap for self-creators.** HIGH-tier points NO ceilings hit 4.0 points **above** the ask. The market already shades those asks down: 86.5% against 88.9% for LOW. CLA-145 found the same once ask and rung are controlled.

### 3.3 Date-half stability (unique legs, `p6_rule_stability.json`)

| Cell | Dec 3–16 | Dec 17–26 |
|---|---|---|
| LOW PTS/PRA YES (V1) | 7 legs, 57.1 vs 81.3 | 52 legs, 76.9 vs 84.5, z −1.3 |
| sc3s top-tercile 3PT YES (V2) | 45 legs, 91.1 vs 89.1, **+2.0** | 84 legs, 83.3 vs 88.8, −5.5 |
| HIGH 3PT YES (V2b) | 43 legs, 88.4 vs 88.7, −0.3 | 77 legs, 81.8 vs 88.3, z −1.4 |
| HIGH PTS/PRA NO (V3) | 67 legs, 86.6 vs 87.8, −1.2 | 80 legs, 93.8 vs 84.2, **+9.6** |
| HIGH AST NO (V4) | 40 legs, 75.0 vs 88.5, **−13.5** | 44 legs, 88.6 vs 88.2, **+0.4** |

Every topic cell either flips sign between halves or lives in the half with 5 protected-era dates (Dec 21–26), where all YES floors ran short (section 6.1).

---

## 4. Failure-mode attribution of misses (two-sided)

Each unique leg with a same-game box and feature row (Dec 3–21 plus part of Dec 25) gets a mode from its realised box. The mode is checked in this order:

- **YES legs:**
  1. `minutes`: minutes < 0.75 × last-20 mean.
  2. `sc_collapse`: self-created attempts per minute < 0.6 × the as-of rate.
  3. `other_volume`: FGA < 0.75 × last-20.
  4. `efficiency`: anything else.
- **NO legs:** `minutes` (minutes > 1.15 × last-20), then `sc_spike` (self-created rate > 1.5 × as-of), then `other_volume` (FGA > 1.3 × last-20), then `efficiency`.

The same labels are applied to **hits** so the base rate of each mode is visible (`p4_failure_modes.json`).

| Leg group | Misses | Misses by mode | Same mode among hits |
|---|---:|---|---|
| PTS YES (155 legs) | 30 | minutes 8, **sc_collapse 8**, other volume 4, efficiency 10 | minutes 8, sc_collapse 17, other volume 7, efficiency 93 (125 hits) |
| 3PT YES (190) | 20 | minutes 5, other volume 1, **efficiency 14** (10 of them HIGH tier) | sc_collapse 34 of 170 hits |
| AST YES (114) | 21 | minutes 6, sc_collapse 3, other volume 1, efficiency 11 | sc_collapse 17 of 93 |
| PRA YES (15) | 6 | minutes 2, sc_collapse 1, efficiency 3 | |
| PTS NO (275) | 34 | **minutes 14**, sc_spike 3, other volume 9, efficiency 8 | sc_spike 26 of 241 hits |
| 3PT NO (214) | 21 | minutes 11, sc_spike 3, efficiency 5, other volume 2 | sc_spike 25 of 193 |
| AST NO (140) | 23 | minutes 7, sc_spike 2, other volume 4, efficiency 10 | |

What the attribution says:

1. **A collapse in self-created volume is a real but minor failure mode for points floors.** It shows up in 27% of misses against 14% of hits, but it is only visible after the game. Pre-game tier does not predict it: the 8 collapse misses split LOW 4, MID 3, HIGH 1. Lost minutes and shooting variance explain the rest.
2. **Threes floors die on shooting variance.** 14 of 20 3PT YES misses had normal minutes and volume. High creators supply 10 of the 14, which is where the V2b hypothesis came from. Section 5.2 shows it fails on the universe.
3. **Points NO-ceiling misses are mostly minutes spikes (14 of 34), not a self-created spike (3 of 34).** Nothing in this topic forecasts a minutes spike.
4. **The topic accounts for about 12 of 77 PTS/3PT/AST/PRA YES-floor misses** (sc_collapse 8 + 0 + 3 + 1) and 8 of 79 PTS/3PT/AST/PRA NO misses (sc_spike). Even those labels are realised, not predicted.

---

## 5. Counterfactual rules: missed legs vs passed winners

### 5.1 Ticket level (`p5_ticket_counterfactuals.json`; 244 tickets)

- **Excess misses** = Σ(1 − y) − Σ(1 − ask) over flagged ticket-legs. Positive means the flagged legs missed more than their price implied, so removing them helps.
- **Rescued clean** = tickets whose every miss is flagged.
- **To ≤1 miss** = tickets with 2+ misses where all but at most one are flagged (relevant if a Protected ticket tolerates one miss; those payout terms are not on disk).
- **Clean or ≤1-miss tickets touched** = passed winners at ticket level: tickets that were clean (or ≤1 miss) and carry a flagged leg.

| Rule | Definition (pre-game) | Ticket-legs (unique) | Misses removed | Winners removed | Hit vs ask | Excess misses | Rescued clean | To ≤1 miss | Clean / ≤1-miss tickets touched |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| V1 | PTS/PRA YES, tier LOW | 139 (83) | 39 | 100 | 68.0 vs 84.0 | +16.5 | 0 | 1 | 0 / 2 |
| V2 | 3PT YES, sc3s ≥ 0.194 | 289 (138) | 44 | 245 | 84.5 vs 89.6 | +13.2 | 0 | 0 | 0 / 0 |
| V2b | 3PT YES, tier HIGH | 250 (129) | 43 | 207 | 82.4 vs 89.4 | +15.5 | 0 | 0 | 0 / 1 |
| V3 | PTS/PRA NO, tier HIGH | 289 (166) | 27 | 262 | 90.7 vs 85.6 | **−13.1** | 1 | 0 | 3 / 12 |
| V4 | AST NO, tier HIGH | 157 (95) | 30 | 127 | 80.3 vs 87.3 | +10.0 | 0 | 1 | 1 / 7 |
| V5 | AST YES, creator out, not the creator | 36 (19) | 8 | 28 | 73.9 vs 90.7 | +3.9 | 0 | 0 | 0 / 0 |
| **Any V** | union | 927 (514) | 151 | 776 | 83.2 vs 87.2 | +31.5 | **1** | 2 | 3 / 13 |
| C1 (comparator) | PTS YES, SD cushion < 1.0 | 320 (171) | 69 | 251 | 76.4 vs 85.9 | +23.4 | 2 | 0 | 0 / 4 |
| C2 (comparator) | NBA `*PROT` YES, ask < 0.96 | 2,010 (736) | 335 | 1,675 | 83.4 vs 89.1 | **+96.1** | 16 (14 with ≥ 2 legs left) | 20 | 0 / 5 |

Reading:

- **No topic rule rescues a ticket except V3, and V3 is a bad rule.** The one rescue is ticket tag R1 (Dec 16, 19 legs, 1 miss, $2.50 stake). V3 removes legs that beat their ask by 5 points and touches 3 of the 4 clean tickets.
- **The positive excess on V1, V2, V2b and V4 is real money, but not real signal.**
  - V1 is the cushion effect (section 5.3).
  - V2 and V2b fail the universe check (section 5.2) and flip between date halves (section 3.3).
  - V4 is a 40-leg first half (−13.5) followed by a priced second half (+0.4).
  - None reaches |z| = 2 on unique legs.
- **Multiplier cost.** Removing a leg at ask *a* divides the posted multiple by 1/*a*. On these tickets the topic-flagged legs have a mean ask of 0.87, so each removal costs about 13% of the multiple. Where a rule does not raise P(clean) by more than that, it loses money even when it removes misses.
- **The comparators dwarf the topic.**
  - C2, the existing `*PROT` under 96c gap (CLA-276, CLA-296, CLA-394), carries three times the excess misses of all six topic rules combined. It is the only rule here that would have flipped tickets: 14 tickets had every miss among their NBA `*PROT` legs under 96c, with 2 or more legs left over.
  - C1 (CLA-329's cushion) carries 23.4 excess misses on its own.

### 5.2 Universe check without prices (`p7_universe_floors.json`)

2,862 strictly-prior feature rows (Nov 4 – Dec 25) with last-20 minutes ≥ 15. Each row is scored against its own realised box, with no ask, so the topic's mechanism can be tested away from the 13-slate ticket sample.

| Test | LOW / lo | MID / mid | HIGH / hi |
|---|---|---|---|
| Points floor at a 1.5 SD cushion, all dates | 94.5% (273) | 94.3% (547) | 93.7% (700) |
| … Nov 4 – Dec 2 / Dec 3 – Dec 25 | 92.8 / 95.7 | 93.8 / 94.8 | 94.4 / 93.0 |
| Points floor at 1.0 SD, pre / post | 88.1 / 87.0 | 85.0 / 86.8 | 85.8 / 87.9 |
| Points floor at 2.0 SD, pre / post | 91.5 / 96.9 | 98.6 / 98.8 | 96.4 / 97.9 |
| 1+ threes, tp20 1.5–2.5, by sc3s tercile | 79.7% (359) | 83.0% (401) | **85.8%** (324) |
| 2+ threes, tp20 2.5–3.5, by sc3s tercile | 71.4% (42) | 79.7% (64) | 73.5% (189) |
| 2+ threes, tp20 2.5–3.5, by tier | 78.6% (42) | 73.8% (80) | 74.0% (173) |

- At a fixed cushion, creation tier moves points floors by under one point and without a consistent sign. That is the dependence hypothesis behind V1 rejected again, as in CLA-145, CLA-235 and CLA-330.
- High self-created three-point share goes with a *higher* 1+ threes rate at the same volume (mean tp20 2.03 against 1.88). That is the variance hypothesis behind V2 rejected: V2's ticket cell was slate noise.

### 5.3 V1 is the cushion effect

Unique LOW-tier PTS/PRA YES legs (59) split by CLA-329's SD cushion. The 14 PRA legs carry no cushion, so the two rows sum to 45:

| Cushion | Legs | Hit | Ask | Gap |
|---|---:|---:|---:|---:|
| ≥ 1.0 | 16 | 81.3 | 84.6 | −3.3 (z −0.4) |
| < 1.0 | 29 | 65.5 | 82.8 | −17.3 (z −1.7) |

All PTS YES with cushion < 1.0, every tier (C1): 129 legs, 76.7 vs 85.4, z −1.86. Both halves are negative (Dec 3–16: 16 legs, −10.8; Dec 17–26: 113 legs, −8.3). Low creators simply have low points means, so their rungs sit closer to the mean in SD units.

### 5.4 Walk-forward Brier (`p10_walkforward_brier.json`)

Unique YES PTS/3PT/AST/PRA legs. Offsets are fitted on Dec 3–16 (166 legs, shrunk with 20 pseudo-legs at zero) and tested on Dec 17–26 (609 legs, 7 dates; test hit rate 83.1% against an 87.6% ask).

| Arm | Test Brier |
|---|---:|
| Ask as probability | 0.13723 |
| Ask + one global offset | **0.13587** |
| Ask + market × tier offset | 0.13599 |

The tier arm is worse than one global offset. The whole improvement over the ask comes from the regime-level YES-floor shortfall that CLA-394 described, not from creation.

---

## 6. What actually killed these tickets

### 6.1 `*PROT` YES under 96c and the YES-floor regime

NBA `*PROT` YES legs under 96c: 2,010 ticket-legs (736 unique), 83.4% against an 89.1% ask, all on Dec 21–26. The dollars at stake on the 103 flagged tickets were $244.98. This is the existing CLA-276/296 finding; CLA-394 showed that matched standard YES legs share the gap. Nothing in the creation tier sorts it: by tier, protected floors ran LOW +3.1, MID −6.1 and HIGH −4.0, and the order follows market mix.

### 6.2 Thin points cushions

C1 removes 69 misses for 251 winners, with 23.4 excess misses. Its 2 rescues are both real tickets with legs left over. The rule is already specified in CLA-329 (`cz < 1.0` labels a floor "weak", and its class rate is 77.6% on the box panel).

### 6.3 Leg reuse (`p9_leg_reuse.json`)

2,861 unique NBA prop legs had an ask; 355 of them missed, and those misses appear 774 times across tickets.

| Copies of a missed leg | Missed legs | Missed ticket-legs |
|---|---:|---:|
| 1–3 | 306 | 456 |
| 4–9 | 37 | 185 |
| 10+ | 12 | 133 |

The worst single legs:

- B. Ingram AST YES `*PROT`, Dec 26: 13 tickets.
- K. George AST YES, Dec 3: 12 tickets.
- S. Cissoko PTS YES, Dec 3: 12 tickets.
- I. Okoro and P. Williams REB YES, Dec 3: 12 tickets each.
- B. Ingram REB YES `*PROT`, Dec 26: 11 more tickets.

Leg reuse costs more ticket-legs than any creation rule could save. The cap is CLA-410's R3 (one leg on at most 40% of a wave), shadow-only.

### 6.4 Mapping to the brief's priorities

| Priority | What this review found |
|---|---|
| Protected star floors | Star creators' points floors: 54 unique, 83.3% vs 88.9% (z −0.8), priced. Star **assist** floors: 39 unique, 94.9% vs 90.2% (z 2.2). This replicates CLA-330 F3 (98 of 101 on the plain series) and is the one topic-linked lead with two independent samples. Still in-sample class; it needs forward t ≥ 3. |
| Right-tail breakouts | Self-creators' points NO ceilings beat the ask by 4.0 (z 1.4). The breakout risk is already in the price, so a breakout veto is wrong-signed. Points NO misses are minutes spikes (14 of 34). |
| Extreme tail-total / spread boosters | No link. CLA-145's team self-created contrast was t 1.1 across 30 teams. This brief has no team-total booster leg tied to the topic. |
| Dabble 16-leg accuracy | 25 graded Dabble NBA points legs (CLA-235 `dabble_points_check.json`): by tier, high 3 of 8, mid 7 of 9, low 2 of 8. That is too small to read, and Dabble points lines sit within 0.75 SD of the mean, where a floor model has no region. No Dabble rule. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | Each topic veto costs about 13% of the multiple per leg removed and buys back less than that in P(clean). Only C2 and C1 pay for themselves on this sample. |
| Pre-bet / post-mortem auditing | Add the NBA-08 tag and the realised `sc_collapse` / `sc_spike` mode to the post-mortem record (schema in section 8), so a future slate can test whether collapses cluster by opponent. Do not add a pre-bet block. |

---

## 7. Fixes (all shadow-only under the research hold)

| ID | Rule | Effect on this sample | Status |
|---|---|---|---|
| R0 | Write `scs`, `tier`, `sc3s` as tags on every NBA player-prop leg. No block. | $0 | Recommend (tag only) |
| R1 | Cushion lint: label PTS YES with `cz < 1.0` as WEAK. Never use a WEAK leg as an anchor; prefer switching players over dropping a rung. | −69 misses, −251 winners, +23.4 excess, 2 rescues | Already specified by CLA-329. Needs a forward test. |
| R2 | Leg-reuse cap: one unique leg on at most 40% of a wave's tickets. | Touches the 49 multi-copy missed legs (318 missed ticket-legs) | CLA-410 R3. Shadow. |
| R3 | Star-creator assist preference: when filling a protected assist slot, rank star creators (tier HIGH, m20 ≥ 20) first. | 37 of 39 placed unique legs | Lead. Needs a forward test on the `*PROT` series. |
| R4 | Creator-out assist veto: no AST YES on a teammate when the as-of primary creator is listed out. | 7 of 11 (3 dates); CLA-330 F2 43 of 52 | Lead. Needs a live listed-out feed, because the backtest absence is realised. |
| — | V1, V2, V2b, V3, V4 | | **Rejected** (sections 3.3, 5.1–5.3) |
| — | Exact NBA-08 scraper | | **Not worth building.** The twin is r 0.96 with the paid creation grade and 0.97 with the free proxy, and both are null. |

The existing rules keep applying unchanged: Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, and switching player rather than tightening a rung when a safer rung is capped. Nothing here changes the YES 96c protected floor rule.

---

## 8. Shadow-output schema (`cla424.nba08.postmortem.v1`)

One JSON line per NBA player-prop ticket-leg, written by the post-mortem job after grading and never read by the placer.

```json
{
  "schema": "cla424.nba08.postmortem.v1",
  "slate_date": "2026-12-21",
  "ticket": "S2026…",
  "tag": "D21_PROT80_100",
  "market_ticker": "KXNBAPTSPROT-26DEC21CHIMIA-MIAXXXX7-15",
  "side": "yes",
  "market": "PTS",
  "protected": true,
  "rung": 15,
  "ask": 0.92,
  "copies_on_wave": 6,
  "feature_src": "same_game | carry | none",
  "scs": 0.31, "um": 0.29, "sc36": 5.1, "sc3s": 0.18,
  "tier": "MID", "star": false,
  "cz": 1.12,
  "creator_out": false,
  "flags_pre": ["C2_prot_yes_lt96"],
  "result": 0,
  "box": {"min": 22, "min20": 31, "fga": 9, "fga20": 14, "t_sc": 2},
  "mode": "minutes | sc_collapse | other_volume | efficiency | sc_spike | unknown",
  "ticket_misses": 6,
  "ticket_legs": 36,
  "rescue_if_flagged_removed": false
}
```

Constraints:

- `flags_pre` must be computable from data stamped before the earliest order time on the ticket. Use UUIDv7 order ids for untracked tickets (CLA-407).
- `mode` is `unknown` when no box is on disk (Dec 22, 23 and 26 in this sample).
- `result` and `box` are filled only after settlement.

---

## 9. Prototype (Python port of the jq stages; **never executed**)

```python
"""cla424_nba08_postmortem.py: unexecuted port of CLA-424 stages 2-4 and P4/P5.
Inputs are JSONL rows shaped like legs424.jsonl and audit_legs_replay.jsonl."""
import json, math
from collections import defaultdict

SUFFIX = {"Jr.", "Jr", "Sr.", "Sr", "II", "III", "IV"}

def name_keys(full):
    w = [x for x in full.split(" ") if x not in SUFFIX]
    k1 = "".join(c for c in (w[0][:1] + "".join(w[1:])).upper() if c.isalpha())
    k2 = "".join(c for c in (w[0][:1] + w[-1]).upper() if c.isalpha())
    return {k1, k2}

def tier(scs):
    if scs is None: return None
    return "HIGH" if scs >= 0.35 else ("MID" if scs >= 0.20 else "LOW")

def cushion(m20, sd20, k):
    if None in (m20, sd20, k): return None
    return (m20 - k + 0.5) / max(sd20, 0.30 * m20)

def flags(l):
    f, mk, sd = [], l["mk"], l["sd"]
    if mk in ("PTS", "PRA") and sd == "yes" and l.get("tier") == "LOW": f.append("V1")
    if mk == "3PT" and sd == "yes" and (l.get("sc3s") or 0) >= 0.194: f.append("V2")
    if mk == "3PT" and sd == "yes" and l.get("tier") == "HIGH": f.append("V2b")
    if mk in ("PTS", "PRA") and sd == "no" and l.get("tier") == "HIGH": f.append("V3")
    if mk == "AST" and sd == "no" and l.get("tier") == "HIGH": f.append("V4")
    if mk == "AST" and sd == "yes" and l.get("pc_played") is False and l.get("nm") != l.get("pc_nm"): f.append("V5")
    if mk == "PTS" and sd == "yes" and l.get("cz") is not None and l["cz"] < 1.0: f.append("C1")
    if sd == "yes" and l.get("prot") and l.get("a") is not None and l["a"] < 0.96: f.append("C2")
    return f

def mode(l):
    if l.get("min20") is None or l.get("sc36") is None or l.get("min") is None: return "unknown"
    er = l["sc36"] / 36.0
    rr = (l["t_sc"] / l["min"]) if l["min"] > 0 else 0.0
    if l["sd"] == "yes":
        if l["min"] < 0.75 * l["min20"]: return "minutes"
        if rr < 0.6 * er: return "sc_collapse"
        if (l.get("fga") or 0) < 0.75 * l["fga20"]: return "other_volume"
        return "efficiency"
    if l["min"] > 1.15 * l["min20"]: return "minutes"
    if rr > 1.5 * er: return "sc_spike"
    if (l.get("fga") or 0) > 1.3 * l["fga20"]: return "other_volume"
    return "efficiency"

def carry_forward(leg, hist_by_token):
    """Latest feature row strictly before the leg date (jq stage 2)."""
    rows = [r for r in hist_by_token.get(leg["tok"], []) if r["d"] < leg["d"]]
    return max(rows, key=lambda r: r["d"]) if rows else None

def ticket_counterfactual(tickets, rule):
    """tickets: {id: [leg dicts with y, a, f]}; returns P5 fields for one rule."""
    out = dict(miss_removed=0, hits_removed=0, rescued_clean=0, rescued_le1=0,
               clean_touched=0, excess=0.0)
    for legs in tickets.values():
        miss = sum(1 for l in legs if l["y"] == 0)
        fl = [l for l in legs if rule in l.get("f", [])]
        fm = sum(1 for l in fl if l["y"] == 0)
        out["miss_removed"] += fm
        out["hits_removed"] += len(fl) - fm
        out["excess"] += sum((1 - l["y"]) - (1 - l["a"]) for l in fl if l.get("a") is not None)
        if miss > 0 and miss == fm: out["rescued_clean"] += 1
        if miss > 1 and miss - fm <= 1: out["rescued_le1"] += 1
        if miss == 0 and fl: out["clean_touched"] += 1
    return out

def date_clustered_z(rows):
    """rows: unique legs with d, y, a. z of sum(y - a) with date clusters."""
    by = defaultdict(float)
    for r in rows: by[r["d"]] += r["y"] - r["a"]
    v = sum(x * x for x in by.values())
    s = sum(by.values())
    return s / math.sqrt(v) if v > 0 else None
```

Expected parity, if someone runs it: on `legs424c.jsonl` plus `tk424.jsonl`, `ticket_counterfactual(..., "V3")` should return miss_removed 27, hits_removed 262, rescued_clean 1, clean_touched 3, and "C2" should return 335, 1,675, 16, 0 (`p5_ticket_counterfactuals.json`).

---

## 10. Promotion criteria

Under the research hold, nothing is promoted. Blaine must see and approve any change first.

| Candidate | Needed before any live use |
|---|---|
| R0 tag | Approval only. It carries no decision weight. |
| R3 star-creator assist preference | A forward sample of ≥ 60 unique **`*PROT`** star-creator AST YES legs across ≥ 8 slate dates. Hit rate − ask ≥ +3 points with date-clustered t ≥ 3.0. Both halves of the forward window the same sign. Logged in the multiple-testing ledger as one of the roughly 420 creation looks counted by CLA-330, plus this brief's 9 rules. |
| R4 creator-out veto | A live as-of listed-out feed (not realised absence). ≥ 40 forward unique legs with t ≤ −3.0 for (hit − ask). |
| R1 cushion lint, R2 reuse cap | Already owned by CLA-329 and CLA-410. Use their criteria. |
| V1–V5 | Rejected. Re-open only if a new season reproduces the universe effect in section 5.2 at a fixed cushion (|Δ| ≥ 3 points, t ≥ 3). |

The untouched holdout stays Dec 27 onward. This brief made no forecast against it.

---

## 11. Limitations

- Thirteen slate dates. The protected series appears on only 5 of them (Dec 21–26), and asks cluster within slates, so date-clustered z values are rough. Nothing here reaches z 2.5, and no rule is close to the forward t ≥ 3 bar.
- Dec 22, 23 and 26 have no box on disk. Features on those dates are carried forward from the player's previous feature game (stale by at least one game), and failure modes there are `unknown`.
- Leg timing (pre-game vs in-game) was not split. Some placed legs were bought in play (CLA-407 found 18% on the NFL side).
- The twin scores a missed shot by the league unassisted share of its ESPN type. It is a twin of the catalog's exact feed, not the feed itself. CLA-145 measured it at r 0.957 with the paid Basketball Index creation grade.
- "Creator out" is a realised absence.
- `ticket_won` style fields were not used. Hit rates count leg results, so cash-outs do not count as wins.
- Name-token collisions (two players with the same initial and surname on one slate) resolve to one row. CLA-329 saw one such pair.
