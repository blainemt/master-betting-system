# CLA-548 — Cross-Sport Transfer: "Findings" (GB-145 combo multiplier findings)

Worker 7, Claude Architect. Written 2026-12-28, 01:52–02:20 PT. Research, spec and prototype only. I placed no bets, sent no RFQs, opened no SQLite database, changed no production code and committed nothing. Every input row is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed. Scripts and outputs: `research/claude_architect/reports/CLA-548_scripts/`.

Scope is the six core sports only: NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB is measured for transfer only. It stays off live Kalshi tickets.

---

## 0. Bottom line

The "Findings" block of `research/discovery/all_sport_booster_universe.md` (GB-145) makes five claims. Three of them have a hit-probability side that can be tested without RFQs. Here is how each one transfers across the six sports.

1. **"Independent legs are paid at full standalone odds." This transfers to all six sports on the outcome side, but full credit does not make a leg good.**
   - Different-game, same-slate leg outcomes are independent in every sport. On research tail tables (85–98% legs, 2000–2026), the cross-game correlation is |ρ| ≤ 0.007 everywhere. The largest is MLB at ρ = 0.0022 (z 1.78, 424 slates). So the product of leg probabilities is the right joint hit for cross-game legs.
   - On 235 real Kalshi fills, adding a game costs nothing. The within-date coefficient is −1.1% (SE 0.7%) on quote ÷ product.
   - Full credit is still not edge. Near-certain legs at **95–97¢ hit about 2 pp below their ask** in every Kalshi sport with data: NBA −1.8 (z −1.96, n 761), NCAAB −2.1 (z −2.58, n 1,025), NHL −1.8 (n 91), and placed NBA legs −2.1 (n 136). Rank and size boosters by mid, never by "it's paid in full".
2. **"Same-game legs are haircut." This transfers on price. The haircut is larger than the real dependence in every sport, so the "avoid same-game" rule holds for a cost reason, not an accuracy reason.**
   - On real fills, each same-game extra leg raises quote ÷ product by **+2.0%** (ln 0.0202, SE 0.0021, z 9.8). This holds within date and with the number of games held fixed.
   - The measured same-game dependence between different players on 85¢+ Kalshi legs is φ ≈ 0: NBA teammates 0.004 and opponents −0.002, NFL 0.009 / 0.010, NHL 0.029 / 0.025. The fair credit is 0.997–1.000. Same-player pairs are φ 0.11 (fair credit 0.990) and ladders φ 0.19 (0.982). The maker charges 4–8% per same-game leg in GB-145 and about 2% per leg on real fills. Either way it is more than the dependence justifies.
3. **New, and the main hit-probability result: in a Protected Picks (1-miss) ticket, what matters inside a game is whether the misses cluster, and that differs by sport.**
   - **Tail-total NO × margin NO in the same game** has misses that cluster in **MLB** and **NHL**. These are shootout blowouts. In the walk-forward test half, **MLB had 53 double misses against 23.8 expected under independence (FA+TN, Poisson z ≈ 6.0), and 58 against 29.8 (DN+TN, z ≈ 5.2). NHL had 24 against 9.4 (AN+TA, z ≈ 4.8) and 24 against 12.4 (HN+TA, z ≈ 3.3).** The φ sign was stable across both chronological halves. NFL is weak (FN+TN 20 against 15.4, z 1.2), and NBA, NCAAB and NCAAF are unstable or zero.
   - **"Bracket" pairs** cannot both miss by construction: NO Over high plus YES Over low on one game total, or NO on both teams' big margins. They had **0 double misses in every sport** (independence predicts 4.5–28 per test half). On a 1-miss ticket a bracket pair uses at most one miss. Combo eligibility for such pairs is untested, so this is a shadow lead only (L548_BR).
4. **"99–100¢ legs can drive away the best maker." The hit side is clean. The cost is entirely on the maker side, which this worker cannot test.** 99¢ placed legs hit 58 of 58 (NBA 56). 97–99¢ tracker legs: NBA −1.5 pp (z −1.71), NCAAB 0.0, NHL 22 of 22. The payout gain is about 1%, so a 99¢ leg is only worth adding if a follow-up RFQ study shows the best maker still quotes.
5. **Maker behaviour and tick rounding do not depend on the sport.** No outcome data bears on them. Test plans are in §6.

**Nothing is promoted.** Two shadow items are specified: **W548_TM**, a warning on MLB/NHL tail × margin same-game pairs on Protected tickets, and **L548_BR**, the bracket-pair lead. There is also a ticket-level **P(≤1 miss) pair-adjusted lint**. Promotion criteria are in §7.

---

## 1. Inputs, tools and what was not used

| Input | Rows | Dates | Used for |
|---|---|---|---|
| `research/discovery/all_sport_booster_universe.md` | — | GB-145, Dec 26 | The claims under test |
| `CLA-104_scripts/pairs2.jsonl` | 102,784 same-game pairs (55,742 with both asks 85–99.9¢) | Dec 1–25, 2026 | Kalshi same-game dependence by sport × relation (T1) |
| `CLA-543_scripts/legs_{mlb,nba,ncaab,ncaaf,nfl,nhl}.jsonl` | 152,000+ rung rows, of which 51,098 are one-per-game×class picks | MLB 2023-06 – 2025-08; NFL 2000–2026-12-25; NHL 2024-03 – 2026-12-22; NBA/NCAAB/NCAAF 2026-11 – 2026-12-26 | Six-sport cross-game and within-game dependence (T2, T5). These are walk-forward model probabilities (`p`) for tail totals and alt margins, not Kalshi asks |
| `CLA-264_scripts/panel_cls.jsonl` | 32,368 tracker legs | Dec 3–26 | Near-certain band calibration (T3) |
| `CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs | Dec 3–26 | Near-certain placed legs (T3b) |
| `CLA-080_scripts/fills.jsonl` | 235 priced fills, 20 dates | Oct 21 – Dec 26 | Real quote ÷ product of asks vs same-game legs (T4) |
| `CLA-076_scripts/haircut_seed_obs.jsonl` | 31 GB-145 RFQ observations | Dec 26 | Leg-state caveat (§5) |

- **Tools.** `python3` needed approval in this runner, so every number comes from inline `jq`. The Python prototype was never executed.
- **Not available.**
  - No RFQs: research workers may not create them (GB-145 control rule). Maker-side claims (3, 4 and 5) are therefore untestable here.
  - No MLB Kalshi combo data exists before the 2027 season. MLB appears only through research tail tables.
  - NFL and NCAAF have too few 95¢+ tight tracker legs for T3 (NFL 21 placed, NCAAF 0).

---

## 2. The idea under transfer

GB-145 measured how a combo quote responds to an added leg:
- An independent leg (other sport or other game) is credited at 99–101% of 1/ask.
- A same-game leg is credited at 92–96%, and sometimes the quote falls.
- A 99–100¢ leg can make the best maker stop quoting.
- Makers differ, and ticks sit on a 0.1¢ grid.

The idea is about **price**. This brief asks what the idea implies for **winning each leg and each ticket** in each sport. Four questions follow:

- (a) Is "independent" really independent in outcome, in every sport? If so, the product of leg probabilities is the right joint hit, and full credit is fair.
- (b) Is the same-game haircut justified by real outcome dependence, and does that dependence differ by sport and pair type?
- (c) Under Protected Picks, which same-game structures make double misses more or less likely?
- (d) Do the near-certain legs that "add +1–5% at full credit" actually hit at their price?

---

## 3. Per-sport analog, data, expected effect and test plan

| Sport | Analog of the finding | Data available (pre-Dec 27) | Expected effect on leg/ticket hit probability | Test plan / status |
|---|---|---|---|---|
| **NBA** | Cross-game boosters (NO extreme totals, NO alt spreads) at full credit; same-game `*PROT` floors haircut | Kalshi pairs (18k opp, 17k teammate), tracker 95¢+ (1,326), placed 95¢+ (303), fills | Cross-game ρ −0.007 (z −1.3): independent. Different-player same-game φ ≈ 0, same player 0.11. Tail × margin unstable (train 0.24, test 0.03, n 126 test games). 95–97¢ −1.8 pp vs ask | Done (T1–T5). Shadow: same-player cap only; no NBA tail × margin warning |
| **NFL** | Cross-game NO extreme totals/spreads; same-game `*PROT` receiving floors | Research tails 2000–2026 (6,998 games), Kalshi pairs (2,037 opp, 1,791 teammate, 42 games), 21 placed 95¢+ | Cross-game ρ −0.0007: independent. Tail × margin FN+TN φ +0.014 / +0.040 (20 double misses vs 15.4); DN+TN negative. Brackets: 0 double misses. Different-player φ ≈ 0.01 | Done. No NFL warning (z 1.2). Bracket lead L548_BR |
| **NHL** | Cross-game NO Over 9.5 stacks (GB-145's headline boosters), same-game tail + spread NO | Research tails 2024–26 (3,531 games), Kalshi pairs (2.5k opp, 2.5k teammate), tracker 95¢+ (113) | Cross-game ρ −0.003: the 3× NHL NO Over stack is a true independent stack. **Tail × margin clusters**: HN+TA φ 0.078 (z 3.6) and AN+TA 0.080 (z 3.45) in-sample; test half 24 vs 9.4/12.4 double misses. Different-player φ 0.025–0.029 (not significant) | Done. **W548_TM shadow warning**: no NO Over 9.5 and big-margin NO from the same NHL game on a Protected ticket |
| **NCAAB** (research only) | Same as NBA | Research tails (1,933 games), tracker 95¢+ (2,296), Kalshi pairs (cbb, 151 ladder / 283 tg) | Cross-game ρ 0.0002. Tail × margin φ ≈ 0. Brackets 0 double misses. 95–97¢ −2.1 pp (z −2.58), the strongest near-certain overpricing | Measured only. Stays off live tickets |
| **NCAAF** | Bowl-season alt spread NO + total NO | Research tails (231 games), 17 Kalshi tg pairs | Cross-game ρ 0.003. Tail × margin DN+TN negative (train −0.10, test −0.04). Too small for any rule | Done; underpowered. Re-test after the bowl season (n ≥ 200 test games) |
| **MLB** | 2027: run-line NO + total NO boosters; cross-game stacks | Research tails 2023–25 (5,348 games, 424 slates) | Cross-game ρ 0.0022 (z 1.78), the largest of the six; a possible run-environment slate factor (weather, ball), watch only. **Tail × margin clusters most strongly**: FA+TN φ 0.158 (z 7.9), DN+TN 0.106 (z 6.0); test half 53 vs 23.8 and 58 vs 29.8 double misses | Done on research tables. W548_TM applies from Opening Day 2027. Re-test the slate factor with a temperature/wind split once MLB Kalshi data exists |

---

## 4. Results

### 4.1 T1: Kalshi same-game pairs, both legs ≥ 85¢ (real placed legs, Dec 1–25)

Residuals are against the mid (calibrated per CLA-103) and centred within each sport × relation cell. Relations come from CLA-104:
- `tm` = teammates
- `opp` = opponents
- `same` = same player, different stat
- `ladder` = same player and stat
- `pg` = player with game line
- `tg` = team line with game line
- `own`/`oth` = player with own or other team's team line

| Sport | Relation | Pairs | Games | Joint hit | Product of mids | φ | z | Fair credit |
|---|---|---|---|---|---|---|---|---|
| NBA | tm | 16,564 | 191 | 0.821 | 0.827 | 0.004 | 0.47 | 0.9996 |
| NBA | opp | 18,467 | 178 | 0.815 | 0.826 | −0.002 | −0.16 | 1.0001 |
| NBA | same | 2,482 | 149 | 0.818 | 0.827 | **0.109** | **3.45** | 0.9899 |
| NBA | ladder | 439 | 100 | 0.870 | 0.817 | 0.189 | 2.76 | 0.9815 |
| NBA | pg | 2,595 | 34 | 0.810 | 0.815 | −0.056 | −1.30 | 1.0058 |
| NBA | tg | 360 | 32 | 0.850 | 0.802 | 0.048 | 1.05 | 0.9946 |
| NFL | tm | 1,791 | 42 | 0.763 | 0.808 | 0.009 | 0.31 | 0.9990 |
| NFL | opp | 2,037 | 35 | 0.762 | 0.807 | 0.010 | 0.62 | 0.9989 |
| NFL | same | 138 | 6 | 0.732 | 0.798 | 0.095 | (6 games) | 0.9895 |
| NHL | tm | 2,476 | 80 | 0.824 | 0.823 | 0.029 | 1.32 | 0.9971 |
| NHL | opp | 2,557 | 73 | 0.803 | 0.822 | 0.025 | 1.05 | 0.9975 |
| NHL | pg | 441 | 23 | 0.893 | 0.808 | 0.041 | 1.10 | 0.9956 |
| NCAAB | tg | 283 | 108 | 0.841 | 0.798 | −0.086 | −2.25 | 1.0097 |
| NCAAB | ladder | 151 | 68 | 0.828 | 0.798 | 0.771 | 2.87 | 0.9193 |

Notes:
- Joint hit below the product (NBA, NFL) is mostly legs missing their own mids, not dependence. CLA-104 found the same: −2.4 pp marginal, +0.2 pp dependence.
- NFL `oth`/`own` z values of 8–10 come from 3 games and mean nothing.
- **Transfer verdict:** between different players in one game, dependence is zero within error in NBA, NFL and NHL. The fair same-game credit is 99.7–100%, against the 92–96% that GB-145 makers paid. The haircut is a maker margin, not a correlation price.

### 4.2 T2: six-sport independence on research tail tables (85–98% legs, one rung per game × class)

Class codes come from CLA-543:
- `TN` = NO Over (line + k): "not a shootout"
- `TY` = YES Over (line − k): "not a dud"
- `FN`/`DN` (`FA` in MLB) = NO on favourite/underdog winning by k+
- NHL: `TA` = NO Over 8–10 goals, `YA` = YES Over 2–3, `HN`/`AN` = NO home/away winning by 3+

| Sport | Legs | Games | Slates | Hit | p | Cross-game ρ | z |
|---|---|---|---|---|---|---|---|
| MLB | 21,392 | 5,348 | 424 | 0.908 | 0.905 | 0.0022 | 1.78 |
| NBA | 934 | 237 | 34 | 0.928 | 0.911 | −0.0071 | −1.30 |
| NCAAB | 7,732 | 1,933 | 46 | 0.926 | 0.929 | 0.0002 | 0.21 |
| NCAAF | 924 | 231 | 19 | 0.934 | 0.916 | 0.0027 | 1.07 |
| NFL | 27,992 | 6,998 | 678 | 0.926 | 0.923 | −0.0007 | −0.57 |
| NHL | 14,124 | 3,531 | 453 | 0.931 | 0.931 | −0.0027 | −1.36 |

**Cross-game independence transfers to all six sports.** This extends CLA-087 (NBA/NHL props, −0.001) to game-level tail legs and adds MLB, NFL history and NCAAF.

Within-game class pairs (full sample; φ, z, both-miss count of games):

| Sport | Bracket: TN+TY / TA+YA | Bracket: margin NO both sides | Tail × margin (positive cluster) |
|---|---|---|---|
| MLB | φ −0.095 (z −16.6), **0 both-miss** | DN+FA −0.103, 0 | **FA+TN +0.158 (z 7.9), 118 both-miss; DN+TN +0.106 (z 6.0), 112** |
| NFL | −0.079 (z −17.5), 0 | DN+FN −0.075, 0 | FN+TN +0.026 (z 2.0), 43; DN+TN −0.020 |
| NHL | TA+YA −0.055, 0 | AN+HN −0.095, 0 | **HN+TA +0.078 (z 3.6), 46; AN+TA +0.080 (z 3.45), 39** |
| NBA | −0.063 (z −2.8), 0 | DN+FN −0.077, 0 | DN+TN +0.126 (z 1.4), 4; FN+TN −0.018 |
| NCAAB | −0.072 (z −8.2), 0 | DN+FN −0.092, 0 | FN+TN +0.011, DN+TN −0.014 |
| NCAAF | −0.047, 0 | DN+FN −0.078, 0 | FN+TN +0.018, DN+TN −0.062 |

The mechanism is the same everywhere. A blowout is usually a high-scoring game in MLB and NHL: the trailing side keeps scoring, or in the NHL pulls its goalie and gives up empty-netters. In basketball and football, garbage time and pace compression break the link. The two bracket families have structurally exclusive misses.

### 4.3 T3: near-certain legs (tight tracker, ask 95–99.9¢; placed legs)

| Sport | Band | n | Games | Hit | Ask | Mid | Misses | Hit − ask (pp) | z |
|---|---|---|---|---|---|---|---|---|---|
| NBA tracker | 95–97 | 761 | 117 | 0.937 | 0.955 | 0.946 | 48 | −1.8 | −1.96 |
| NBA tracker | 97–99 | 565 | 115 | 0.959 | 0.974 | 0.963 | 23 | −1.5 | −1.71 |
| NCAAB tracker | 95–97 | 1,025 | 544 | 0.934 | 0.955 | 0.944 | 68 | −2.1 | −2.58 |
| NCAAB tracker | 97–99 | 1,271 | 550 | 0.976 | 0.976 | 0.965 | 31 | 0.0 | −0.05 |
| NHL tracker | 95–97 | 91 | 50 | 0.934 | 0.953 | 0.942 | 6 | −1.8 | −0.70 |
| NHL tracker | 97–99 | 22 | 17 | 1.000 | 0.971 | 0.957 | 0 | +2.9 | — |
| NBA placed | 95–97 | 136 | 46 | 0.934 | 0.955 | — | 9 | −2.1 | −1.17 |
| NBA placed | 97–99 | 111 | 31 | 0.973 | 0.976 | — | 3 | −0.3 | −0.21 |
| NBA placed | 99 | 56 | 19 | 1.000 | 0.990 | — | 0 | +1.0 | — |
| NHL placed | 95–97 | 41 | 12 | 0.951 | 0.953 | — | 2 | −0.2 | −0.07 |
| NHL placed | 97–99 | 6 | 2 | 0.833 | 0.970 | — | 1 | −13.7 | (2 games) |
| NFL placed | 95–99 | 21 | 7 | 1.000 | 0.96 | — | 0 | +4 | — |

- In the 95–97¢ band, the hit rate sits about **0.9 pp below the mid** and about **2 pp below the ask** in all three sports with data.
- An "independent 95¢ booster at full credit" therefore adds +5.3% to the multiplier but costs about 2.1% in hit probability. Its log value is about −19 per mille against the ask, which is about break-even after the spread.
- The mid is the honest leg probability, consistent with CLA-103, CLA-184 and CLA-274.
- 99¢ legs are clean on outcome (58 of 58 placed). Their whole risk is the maker effect GB-145 reported.

### 4.4 T4: real fills, quote ÷ product of asks (235 fills, 20 dates)

Within-date OLS of ln(P/A):
- **+0.0202 per same-game extra leg (SE 0.0021)**
- **−0.0111 per additional game (SE 0.0070)**

Buckets (pooled, median ln P/A): 0 extra legs 0.163 (n 10), 3–5 extra 0.318 (n 19), 6+ extra 0.444 (n 204).

The GB-145 conclusion, priced on real fills, is that **same-game legs cost about 2% each and independent games are free.** No sport split is possible: fill rows do not carry sport, and about 90% are NBA-heavy. The per-leg charge (2%) is smaller than GB-145's 4–8% single-leg RFQ haircut, probably because long tickets spread a fixed markup. That is a hypothesis, not tested. Sibling briefs agree: CLA-546 finds full live independent credit and an NHL-on-ticket fill markup of +0.37 log (t 2.4, shadow), and CLA-547 finds the fill price sport-blind beyond the ask.

### 4.5 T5: chronological walk-forward of same-game φ (train first half of dates, test second half)

Split dates: MLB 2024-07-09, NFL 2014-09-14, NHL 2025-10-26, NBA 2026-12-02, NCAAB 2026-11-29, NCAAF 2026-11-21. Columns: φ train → φ test; realized double misses vs independence forecast vs φ-adjusted forecast; joint-hit Brier change (×1e−5, negative = overlay better) with z.

| Sport | Pair | Test games | φ train → test | Double misses: real / indep / adj | ΔBrier joint (z) |
|---|---|---|---|---|---|
| MLB | FA+TN | 2,684 | 0.177 → 0.138 | **53 / 23.8 / 64.4** | −0.36 (−1.67) |
| MLB | DN+TN | 2,684 | 0.096 → 0.117 | **58 / 29.8 / 54.1** | −0.20 (−1.44) |
| MLB | TN+TY | 2,684 | −0.072 → −0.115 | 0 / 28.1 / 10.4 | −0.10 (−0.99) |
| MLB | DN+FA | 2,684 | −0.114 → −0.091 | 0 / 24.7 / 0 | +0.18 (1.23) |
| NHL | HN+TA | 1,772 | 0.063 → 0.094 | **24 / 12.4 / 21.0** | −0.12 (−1.45) |
| NHL | AN+TA | 1,772 | 0.043 → 0.117 | **24 / 9.4 / 14.6** | −0.02 (−0.40) |
| NHL | AN+HN | 1,772 | −0.098 → −0.092 | 0 / 12.1 / 0 | −0.05 (−0.37) |
| NHL | TA+YA | 1,772 | −0.055 → −0.055 | 0 / 4.5 / 0.4 | −0.01 (−0.28) |
| NFL | FN+TN | 3,506 | 0.014 → 0.040 | 20 / 15.4 / 18.4 | −0.03 (−3.50) |
| NFL | TN+TY | 3,506 | −0.085 → −0.073 | 0 / 22.0 / 0.4 | +0.11 (1.44) |
| NFL | DN+FN | 3,506 | −0.088 → −0.062 | 0 / 17.8 / 0 | +0.12 (1.77) |
| NBA | DN+TN | 126 | 0.241 → 0.027 | 1 / 1.1 / 3.6 | −0.91 (−0.72) |
| NCAAB | all six | 986 | ≈ 0 except brackets (−0.07 / −0.10) | brackets 0 / 5.0–5.1 | |Δ| ≤ 0.05 |
| NCAAF | all six | 160 | signs flip on 3 of 6 | brackets 0 / 1.0–1.2 | n too small |

Reading:
- **Joint-hit Brier barely moves.** The overlay does not improve "both hit" forecasts in a way that matters, confirming CLA-104's null.
- **Double-miss counts move a lot,** and those are what decide a Protected Picks ticket. In MLB and NHL the sign held across both halves, and the test-half excess over independence is 29 and 28 games (MLB) and 15 and 12 games (NHL).
- **Brackets: zero double misses in every sport and both halves,** as the construction implies.

---

## 5. What this means for each priority

**Protected star floors (`*PROT` YES).**
- Different-player same-game φ is about 0. Stacking two stars' floors from one game does not raise the ticket's miss risk; it only costs the maker's ~2% markup.
- The same-player different-stat pair (φ 0.11, z 3.45) is the one same-game structure that clusters misses. Keep the existing one-leg-per-player cap.
- `*PROT` YES at 96¢+ (CLA-296/CLA-306 rule) is unaffected.

**Right-tail breakouts.** This brief has nothing new for them. Positive same-game dependence for breakouts is CLA-282's −3.8 pp stacked same-player result.

**Independent extreme tail-total/spread boosters.**
- Cross-game independence holds in all six sports, so a 3× NHL NO Over 9.5 stack on different games is a true independent stack.
- **Do not pair a tail-total NO with a big-margin NO from the same MLB or NHL game on a Protected ticket.** Double misses run 2–2.5× independence.
- Example (six legs at 0.92, pair-adjusted with φ 0.137): P(≤1 miss) falls from 0.9227 to 0.9180 (−0.47 pp). The expected double-miss count from that pair rises from 0.0064 to 0.0165 per ticket.

**Bracket lead L548_BR** (shadow only):
- With exclusive misses, the same six-leg ticket has P(≤1 miss) 0.9257 (+0.29 pp).
- Under an all-or-nothing payout, though, P(all hit) drops by |cov| ≈ 0.6 pp per pair.
- Combo eligibility of two strikes from one total event, and the maker's price for it, are unknown. GB-145 credited same-game legs at 92–96%, which would wipe out the +0.29 pp.
- This stays a lead until a Blaine-authorized RFQ study prices it.

**Dabble 16-leg accuracy.**
- Cross-game independence means a 16-leg slip's hit is the product of mids. The CLA-545 P9 replay agrees (NBA+NHL tight-mid 228 of 240 legs).
- Dabble pays all-or-nothing (no protection), so the mirror (EE² inverse) applies:
  - Bracket pairs **lower** the slip's hit rate (negative φ). Never use both ends of one game in a Dabble 16.
  - Positively clustered pairs (MLB/NHL tail × margin) raise joint hit by about +2 pp per pair (MLB FA+TN joint 0.8375 vs product 0.817) if Dabble prices them independently.
  - That is a Dabble-specific shadow hypothesis (S548-DB). It is unverified because Dabble's correlated-leg rules are not in our data, and MLB legs are not available until 2027.

**Combo multiplier efficiency.**
- Rank boosters by fair log value per unit of miss probability using the **mid**, not the ask. 95–97¢ legs run 2 pp under the ask.
- Prefer new games to new legs in old games: about 2% markup per same-game extra leg, and no fair reason for it.

**Pre-bet / post-mortem auditing.** Add the pair-lint rows (§6.2) to the pre-bet snapshot. In post-mortems, tag every two-miss ticket with whether its misses shared a game and what the pair class was. That is the forward test for W548_TM.

**Leg-state caveat on GB-145 itself.** In `haircut_seed_obs.jsonl`, 6 of the 14 cross-sport credit observations were **in-play** NHL legs. The 6 pre-game ones credited 0.9993–1.0. The full-credit finding therefore holds pre-game too, which is how we bet.

---

## 6. Deliverable

### 6.1 Feature definitions

| Feature | Definition |
|---|---|
| `leg_kind` | `TOTAL_NO_OVER` (series contains TOTAL, not TEAMTOTAL or period, side NO); `TOTAL_YES_OVER` (same, side YES); `MARGIN_NO` (SPREAD/WINMARGIN, side NO); `PLAYER`; `OTHER` |
| `pair_class` | For two legs on one game: `BRACKET` if {NO Over hi, YES Over lo} with lo < hi, or `MARGIN_NO` on both teams; `TAILxMARGIN` if {TOTAL_NO_OVER, MARGIN_NO}; `LADDER` (same player and stat); `SAME_PLAYER` (same player, other stat); `DIFF_PLAYER`; `OTHER` |
| `phi_used` | Fixed table: MLB TAILxMARGIN 0.137; NHL 0.053; NFL, NBA, NCAAB and NCAAF 0; SAME_PLAYER 0.109; LADDER 0.19; DIFF_PLAYER 0; BRACKET → P(both miss) = 0 |
| `dbl_miss_adj` | `clip((1−p1)(1−p2) + φ·√(p1q1p2q2), 0, min(q1,q2))`, with p = **mid** |
| `p_le1_adj` | Ticket P(≤1 miss): games independent; within a game, first-order pairwise move of the excess double-miss mass from P0/P1 into P2 (exact for ≤ 2 legs per game) |
| `same_game_extra_legs` | legs − distinct games |
| `expected_fill_markup_ln` | 0.0202 × `same_game_extra_legs` (price-side expectation; audit only) |
| Flags | `W548_TM` (TAILxMARGIN in MLB/NHL), `W548_SP` (SAME_PLAYER/LADDER), `L548_BR` (BRACKET, lead) |

### 6.2 Pseudocode (shadow, beside the placer; the placer is not changed)

```
for ticket in candidate_tickets:                      # dry-run candidates only
    legs = [leg with p = mid, game, sport, kind, strike, team, player]
    rows = []
    for game, gl in group_by(legs, game):
        for a, b in pairs(gl):
            cls = pair_class(a, b)
            rows.append(pair_row(a, b, cls, phi_used(sport, cls)))
    s0, s1 = p_le1(legs, adjust=False), p_le1(legs, adjust=True)
    emit ticket_row(s0, s1, flags=union(row.flag))
    # advisory only: if W548_TM present, suggest swapping the margin NO for an
    # independent-game booster of equal or higher mid (switch game, never tighten the rung)
```

The prototype is `CLA-548_scripts/cla548_pair_lint.py` (unexecuted; `--selftest` checks 0.92271 and 0.92570).

### 6.3 Shadow-output schema `cla548.pair_lint.v1`

Pair rows: `schema, ticket_id, game, sport, leg_a, leg_b, pair_class, phi_used, p_a, p_b, dbl_miss_indep, dbl_miss_adj, dbl_miss_excess, flag`.

Ticket row: `schema, ticket_id, row="ticket", n_legs, n_games, same_game_extra_legs, p_le1_indep, p_le1_adj, delta_pp, expected_fill_markup_ln, flags[], live_effect="none (shadow only)"`.

Post-settlement fields to append: `n_miss, miss_games[], two_miss_same_game (bool), two_miss_pair_class`.

### 6.4 Test plan for the untested claims (needs Blaine's say-so for RFQs)

1. **Bracket eligibility and price.** Run an RFQ-only study on 10 base tickets. Add (i) NO Over hi + YES Over lo from one NHL/NBA/NFL game and (ii) both teams' margin NO. Record best-quote credit and maker presence. L548_BR has value only if the credit is ≥ 99.5%.
2. **99–100¢ maker dropout by sport.** Add one 99¢ leg from each of NBA, NHL, NFL and NCAAF to 10 bases each. Measure how often the best maker drops out, by series.
3. **Maker × sport map.** Log `best_maker` per RFQ with the sport mix of the ticket. GB-145 suggests 91e827a3 is NHL-heavy. The test: maker identity ~ sport share, chi-square, 100+ quotes.
4. **MLB slate factor (ρ 0.0022, z 1.78).** Split MLB slates by mean game-time temperature terciles once weather is joined, and re-test cross-game ρ. If z ≥ 3, cap MLB booster legs per slate.

---

## 7. Promotion criteria (nothing promoted)

- **W548_TM (warning).** Forward, on Dec 27+ settled tickets only after Blaine unseals them:
  - at least 150 MLB or NHL same-game TAILxMARGIN pairs placed or shadow-tracked;
  - double-miss excess over independence with Poisson t ≥ 3.0;
  - φ sign the same as the train half.
  - Then propose it to Blaine as a pre-bet lint. It would be a warning, not a block.
- **L548_BR (lead).** Requires §6.4 (1) credit ≥ 99.5%, and a forward 1-miss ticket survival lift with t ≥ 3.0 over at least 300 tickets. Without both, it is closed.
- **S548-DB (Dabble positive pairs).** Requires Dabble rules allowing it, plus forward slip-hit lift t ≥ 3.0. MLB only, so 2027 at the earliest.
- **Multiple-testing ledger (this brief).** 39 Kalshi relation cells (T1), 6 cross-game and 36 within-game cells (T2), 17 near-certain cells (T3), 2 fill coefficients (T4) and 36 walk-forward cells (T5): **136 looks.** The MLB and NHL tail × margin results (z 3.3–6.0 forward, sign-stable) survive a Bonferroni bar of z ≈ 3.6 only for MLB FA+TN, MLB DN+TN and NHL AN+TA. NHL HN+TA (z 3.3) does not. That is why W548_TM is shadow-only.

---

## 8. Red-team (Maya)

- **Model p, not Kalshi prices, in T2/T5.** Residuals are against CLA-543 walk-forward probabilities, not asks. If the market already prices the tail × margin dependence into the same-game haircut, the warning saves nothing on price. It still saves double misses, which is a hit-probability effect regardless of price.
- **Rung choice.** One rung per class nearest 92% means TN and FN strikes differ by game. The bracket "0 double misses" result is structural only when lo < hi (TN/TY) or both margin strikes ≥ 1.5, which always holds here.
- **NFL sample from 2000** is a different scoring era. The split at 2014 keeps both halves comparable, but NFL results describe the long run, not 2026.
- **Fill regression** has no sport field and is NBA-dominated. Leg count and same-game extra legs are collinear (r high at 6+). The two-factor fit is identified by within-date variation from only 20 dates.
- **φ-to-ticket mapping** uses a first-order pairwise approximation for games with 3+ legs. It is exact for ≤ 2 legs per game, which is the Protected booster case.
- **Holdout.** No Dec 27+ outcome was read. NFL 2026 week 16 (Dec 24–28) rows end at Dec 25 in the CLA-543 table.
- **Near-certain bias** is consistent with CLA-103 (the ask runs about 1 pp high) and is not new. What is new is that it holds in each of NBA, NCAAB and NHL separately.

## 9. Exploration log (Sora, 15% slot)

Three non-consensus takeaways for `research/alpha_scanner/EXPLORATION_LOG.md`. I did not edit that file: it is outside this brief's write scope.
1. Protected Picks turns "correlation" from a price question into a **miss-geometry** question. What matters is the joint distribution of misses, not of hits. The bracket structure is an options-style "strangle" on the game total.
2. MLB/NHL "shootout blowouts" are a hazard-model story: the trailing side's scoring intensity rises (pulled goalie, bullpen collapse). That points to a tail-copula booster veto, which should be checked against NHL empty-net extracts (CLA-529).
3. The fill markup is about 2% per same-game leg, while the fair dependence is about 0.3%. A maker who mispriced the dependence in the other direction would be offering free brackets, which is the §6.4 RFQ test.

## 10. Files

- `research/claude_architect/reports/cla-548_cross_sport_transfer_findings.md` (this report)
- `research/claude_architect/reports/CLA-548_scripts/README.md`
- `research/claude_architect/reports/CLA-548_scripts/t1_kalshi_same_game_pairs.jsonl`
- `research/claude_architect/reports/CLA-548_scripts/t2_research_independence.jsonl`
- `research/claude_architect/reports/CLA-548_scripts/t3_near_certain_tracker.jsonl`
- `research/claude_architect/reports/CLA-548_scripts/t3b_near_certain_placed.jsonl`
- `research/claude_architect/reports/CLA-548_scripts/t4_fill_same_game_markup.json`
- `research/claude_architect/reports/CLA-548_scripts/t4b_fill_two_factor.json`
- `research/claude_architect/reports/CLA-548_scripts/t5_wf_same_game_pairs.jsonl`
- `research/claude_architect/reports/CLA-548_scripts/cla548_pair_lint.py` (unexecuted prototype)
