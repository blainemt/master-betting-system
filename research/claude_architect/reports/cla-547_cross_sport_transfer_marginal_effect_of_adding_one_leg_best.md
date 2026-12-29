# CLA-547: Does the "marginal effect of adding one leg" carry over to all six core sports?

Claude Architect, worker 3. Written 2026-12-28, 01:47 to about 02:20 AM PT. Research only: no bets, no RFQs, no production edits, no database opened, no Dec 27+ outcomes read. Programs and the one new extract are in `research/claude_architect/reports/CLA-547_scripts/` (see its `README.md`, programs P0–P6). Python was refused in this runner, so every number comes from single-line jq programs run on saved sibling extracts.

Source idea: GB-145 table "Marginal effect of adding one leg (best quote)" in `research/discovery/all_sport_booster_universe.md` §3. An independent 85–99c leg added to a Kalshi combo was paid about 99–101% of its standalone 1/ask (NHL tail totals, an NCAAF spread, other-game NBA totals). Same-game adds got 92–96%. Earlier briefs in this family were CLA-175/176/177 (walk-forward), CLA-266/302 (prototype, dollar floor), CLA-361/404 (leg rules) and CLA-455/487 (post-mortems). This brief asks whether the idea depends on sport.

---

## 1. Answer first

1. **The price side is the same in every sport.** Once the ticket's ask product `A` is known, the paid price follows `P ≈ A + f`, with `f` a dollar floor of about $0.0016 per contract. An added leg's credit is `c = A/(A+f)`. That depends on how big the ticket already is, not on the sport of the leg. Fill residuals against a walk-forward floor do not differ by dominant sport: NBA +0.17, NHL +0.20, NFL +0.12 log units, all |z| ≤ 1.52. The number of sports on a ticket shows no gradient either. So the GB-145 finding that a cross-sport leg is paid at full value is really a finding about small bases (below about 20x posted). It holds for any sport at that size and fails for every sport above it.
2. **The accuracy side depends on leg class, not sport, except for NCAAB.** On live-eligible classes (`*PROT` YES 96c+, tail NO, total YES, team YES), placed legs in NBA, NHL, NFL and NCAAF hit their ask: +0.4 pp, z 0.29, n 808 legs, 236 games. In a walk-forward test, adding a sport offset to the ask improves Brier by 0.00006 (0.10234 to 0.10228, n 4,477 December legs). That is nothing.
3. **"Independent" (solo-game) adds are not more accurate than stacked adds in any sport except two, and both are already handled.** NCAAB solo legs ran −5.2 pp (z −2.05; −6.3 in December). NCAAB is already off live tickets. NHL solo **player NO** ceilings ran +8.1 pp (z 3.32, 73 legs, but only 8 slates with 4 misses). That class is banned on live tickets, and the cell fails a multiple-testing correction. It stays a shadow note only: S547-1.
4. **Within-game correlation is positive or zero in every sport. No sport shows a negative same-game dependence that would penalise a same-game add's hit rate.** NBA game–game pairs: covariance +18e-3, z 3.0. NBA same-player: +15e-3, z 3.7. NFL game–game: +55e-3, z 3.0. NCAAB game–game: +31e-3, z 2.9. NHL teammates: +10e-3, z 2.8. NHL game–game: about 0 (z 0.4). The GB-145 same-game haircut is a maker pricing choice. CLA-175/176 found no such surcharge on real fills.
5. **The decision rule that carries over is the same in all six sports: add a leg only if its probability clears `need = c·a + 1 − c`.** In the leave-one-out panel, legs added at credit below 0.60 needed 96.6% and hit 87.0% (z −3.21, n 4,880). That pattern holds in NBA (−8.8 pp), NHL (−8.4), NFL (−15.4) and NCAAB (−9.4). At credit 0.90 or more, need is roughly the ask, and NBA (+0.3), NFL (+2.2) and NHL (−2.8, z −1.58) are all within noise.
6. **Dabble:** a 16-leg slip has fixed per-leg odds, so the add-one-leg question becomes which leg fills the 16th slot. By league, the in-house model ran 5–8 pp above the realized hit rate in NBA, NHL and NFL (z −0.7 to −1.3). NHL "less" legs ran −12.5 pp (z −1.42). No sport is reliable enough to justify a sport-specific swap rule.
7. **MLB:** no placed Kalshi combo legs and no Dabble legs are on disk (9 unpriced legs from Sep 23). The transfer cannot be tested until the 2027 season. A plan is in §7.6.

**Promotions: 0.** One shadow note (S547-1) and one spec (the sport-blind marginal-add gate, §8) for Blaine to review. NCAAB stays excluded from live tickets. `*PROT` stays on every YES player prop. Protected Picks stays on. Dabble stays at exactly 16 legs.

---

## 2. Data and definitions

| Input | Rows | Window | What it gives |
|---|---|---|---|
| `CLA-487_scripts/legs_a.jsonl` + `legs_b.jsonl` | 13,076 + 1,449 ticket-legs | Sep 23 – Dec 26 | placed legs: sport, class, ask, outcome, game, player |
| `CLA-547_scripts/ul.jsonl` (new, P0) | 8,014 unique legs (6,568 at 80–99.5c) | same | one row per ticker:side, `kgmax` = most legs from that game on any ticket carrying it |
| `CLA-487_scripts/pairs.jsonl` | 106,942 pairs | same | same-game pairs, residual product `r = (y1−a1)(y2−a2)` |
| `CLA-455_scripts/loo_legs.jsonl` | 13,076 | Oct 21 – Dec 25 | leave-one-out credit `c = A/(A+f)` using only earlier-day floors |
| `CLA-079_scripts/obs.jsonl` | 672 fills (407 all-core fills with `A` and an earlier-day floor) | Oct – Dec 26 | paid price `P`, ask product `A`, log-multiple by sport |
| `CLA-055_scripts/legs_graded.jsonl` | 704 legs, 44 slips | Oct 21 – Dec 11 | Dabble legs: league, side, model `pm`, hit |

Definitions:
- **Added leg / independent add:** `kgmax == 1`, meaning the leg was the only leg from its game on every ticket that carried it. **Stacked** means at least one other leg from the same game was on a ticket.
- **Credit** `c = A/(A+f)`: the share of the leg's standalone multiplier 1/a that the fill actually pays. `A` is the ask product before the leg and `f` is the walk-forward dollar floor (CLA-266: median of P − A at 20x+ posted on earlier days; about $0.0016 entering late December).
- **Break-even need** `= (A·a + f)/(A + f) = c·a + 1 − c`. A leg improves ticket EV only if its true probability exceeds this.
- **Leg probability:** the ask in this panel. Earlier briefs showed the mid is the better anchor and the ask sits about 1 pp high at 90c+. The forward plan uses `p_hat = mid`.
- **z values:** clustered by game for leg accuracy and covariance, and by slate day for leave-one-out and fill tests.
- **Sealed holdout:** nothing from Dec 27 onward was read. Dec 26 rows are the last forward day.

---

## 3. Price side: is the multiplier credit sport-specific?

**P4. Fill residual against the walk-forward floor model, `res = ln P − ln(A + f_prior)`.** Positive means the fill paid less multiple than the model predicted.

| Dominant sport (largest share of ln multiple) | Fills | Days | Mean residual | z (day-clustered) | Residual vs full credit `ln P − ln A` |
|---|---|---|---|---|---|
| NBA | 240 | 17 | +0.166 | 0.68 | +0.733 |
| NHL | 62 | 9 | +0.199 | 1.52 | +0.760 |
| NFL | 49 | 5 | +0.120 | 1.52 | +0.818 |
| NCAAB | 26 | 7 | −0.182 | −1.36 | +0.238 |
| NCAAF | 2 | 1 | −0.890 | −1.00 | +0.369 |

By posted region, NBA, NHL and NFL fills track the floor model below 20x (NBA +0.012, NHL −0.027). Above 20x the residuals vary in both directions with |z| < 1.7 in every cell. By number of sports on the ticket, the residual is +0.25 (1 sport, n 149), +0.02 (2, n 141), +0.19 (3, n 78) and −0.27 (4, n 11). There is no monotone pattern and every |z| < 1.75.

**Reading.** The full-credit residual (+0.73 to +0.82 log units, meaning fills paid about 44–48% of the posted multiple) is the same size in NBA, NHL and NFL. Nothing about a leg's sport moves the price once `A` and `f` are known. NCAAB-led tickets filled closer to full credit because they were smaller, not because of the sport: 13 of their 26 fills were at 20–300x.

**Transfer verdict, price side.** The GB-145 cross-sport credit figures (99–101%) carry over to every sport, but only at the GB-145 base size of about 1.3x. At the posted sizes actually placed (median a few hundred x), credit is `A/(A+f)` for every sport. A 92c NHL tail NO and a 92c NBA tail NO added to the same 500x base get the same roughly 0.4 credit.

---

## 4. Accuracy side: does an added leg's sport change its hit probability?

### 4.1 All placed legs, 80–99.5c (P1)

| Sport | Legs | Games | Mean ask | Hit | Hit − ask (pp) | z | Brier at ask |
|---|---|---|---|---|---|---|---|
| NBA | 4,336 | 251 | 89.3 | 88.8 | −0.4 | −0.77 | 0.0968 |
| NHL | 1,073 | 161 | 88.2 | 89.5 | +1.3 | 1.14 | 0.0926 |
| NFL | 589 | 62 | 88.3 | 85.2 | −3.1 | −1.75 | 0.1215 |
| NCAAB (research only) | 525 | 209 | 89.4 | 87.0 | −2.3 | −1.30 | 0.1100 |
| NCAAF | 45 | 21 | 90.8 | 86.7 | −4.1 | −0.88 | 0.1186 |
| MLB | 0 | – | – | – | – | – | – |

The NFL shortfall comes from `*PROT` YES legs priced under 96c: −14.4 pp over 72 legs in 7 games. That class is already vetoed (CLA-276/296). On live-eligible classes alone (P1d), NFL is −1.4 pp (n 41).

### 4.2 Live-eligible classes only (P1d): `*PROT` YES 96c+, `TAIL_NO`, `TOTAL_YES`, `TEAM_YES`

| Sport | Legs | Games | Ask | Hit | Hit − ask | z |
|---|---|---|---|---|---|---|
| NBA | 559 | 116 | 87.9 | 89.3 | +1.3 | 0.70 |
| NHL | 163 | 86 | 86.8 | 85.9 | −0.9 | −0.34 |
| NFL | 41 | 13 | 89.3 | 87.8 | −1.4 | −0.21 |
| NCAAF | 45 | 21 | 90.8 | 86.7 | −4.1 | −0.88 |
| NCAAB (excluded live) | 525 | 209 | 89.4 | 87.0 | −2.3 | −1.30 |
| **All except NCAAB** | **808** | **236** | 87.9 | 88.4 | **+0.4** | **0.29** |

### 4.3 Independent (solo-game) adds vs stacked adds (P1, P1c)

| Sport | Solo n (games) | Solo hit − ask | z | Stacked n | Stacked hit − ask | z |
|---|---|---|---|---|---|---|
| NBA | 111 (75) | +0.6 | 0.18 | 4,225 | −0.5 | −0.80 |
| NHL | 134 (78) | **+4.8** | **2.07** | 939 | +0.8 | 0.62 |
| NFL | 21 (14) | −0.3 | −0.05 | 568 | −3.2 | −1.80 |
| NCAAB | 289 (164) | **−5.2** | **−2.05** | 236 | +1.1 | 0.53 |
| NCAAF | 1 | – | – | 44 | −4.4 | −0.91 |

By era: NCAAB solo legs were −6.3 pp in December (z −2.24, n 256) and +3.5 in Sep–Nov (n 33). That matches CLA-176 (solo −4.6, all of it NCAAB) and the NCAAB exclusion. NHL solo legs were +5.6 in December (z 2.16, n 94) and +2.8 in Sep–Nov (n 40).

**Where the NHL solo gain sits (P1b/P1c).** It is all in player NO ceilings (`KXNHLPTS` 58, `KXNHLGOAL` 10 in December). Those legs were +8.1 pp (z 3.32 game-clustered, 73 legs, 40 games) over 8 slates with 4 misses in total. Dec 3 (14 legs), Dec 8 (23) and Dec 26 (17) carry most of the weight. Stacked NHL player NO legs were +1.1 (n 836). NHL solo tail NO legs were −4.0 (n 27) and solo total YES +4.6 (n 34), both noise.

**Multiple-testing correction.** This brief made about 175 looks: P1–P6 cells and arms. A Bonferroni two-sided 5% bar at 175 looks is |z| ≥ 3.6. Only NBA same-player covariance (z 3.71, already known from CLA-487) clears it. The NHL solo-NO cell (z 3.32, 8 slates) does not, and with slate clustering its effective sample is 8. It is logged as **S547-1, shadow only**. It cannot be used live anyway, because player NO ceilings are banned on live Kalshi tickets ("no player NO ceiling traps"). Its only possible use is as a Dabble "less" ranking input. But Dabble NHL "less" legs ran −12.5 pp against the in-house model (§6), so even that is unsupported.

### 4.4 Walk-forward: does knowing the sport improve the leg probability? (P2)

Method: legs are processed in date blocks. Each leg gets an additive offset equal to the shrunk mean `(y − a)` of earlier dates in its cell (shrinkage k = 200, clamped to 0.01–0.995). Test window Dec 1–26.

| Arm | Brier, n 4,477 | NBA (3,115) | NHL (647) | NFL (228) | NCAAB (487) |
|---|---|---|---|---|---|
| Ask alone | 0.10234 | 0.09991 | 0.09096 | 0.14156 | 0.11463 |
| + sport offset | 0.10228 | 0.09995 | 0.09092 | 0.14038 | 0.11445 |
| + sport × class | 0.10226 | 0.09985 | 0.09103 | 0.14054 | 0.11466 |
| + sport × solo/stacked | 0.10225 | 0.09995 | 0.09087 | 0.14036 | 0.11418 |
| + sport × class × solo | 0.10223 | 0.09981 | 0.09102 | 0.14048 | 0.11465 |

The best arm gains 0.00011 in Brier overall. The only visible gain is NFL (0.0012 over 228 legs in 8 December games), and it is the `*PROT` <96c effect that the existing veto already removes. **The sport of an added leg carries no information beyond its price.** This is the same conclusion as CLA-176 for the solo/stacked split, now checked by sport.

---

## 5. Correlation side: is a same-game add worse in some sports? (P3)

Residual covariance of same-game pairs, `cov = mean[(y1−a1)(y2−a2)]` (×1000), clustered by game:

| Sport | Pair type | Pairs | Games | cov ×1000 | z | Strict-compliant pairs cov / z |
|---|---|---|---|---|---|---|
| NBA | game–game (tail/total/team) | 2,434 | 118 | +18.4 | 3.01 | +18.6 / 3.03 |
| NBA | same player | 4,911 | 190 | +14.5 | 3.71 | +14.1 / 3.01 |
| NBA | teammates | 29,420 | 219 | +1.3 | 1.21 | +0.6 / 0.50 |
| NBA | opponents | 33,224 | 205 | +0.5 | 0.59 | +1.7 / 1.29 |
| NBA | player–game | 14,024 | 93 | 0.0 | 0.00 | −1.2 / −0.51 |
| NFL | game–game | 116 | 30 | +54.7 | 3.03 | +54.7 / 3.03 |
| NFL | same player | 509 | 44 | +31.1 | 1.99 | +18.1 / 2.25 |
| NFL | opponents | 7,302 | 68 | +1.8 | 0.66 | −3.2 / −1.95 |
| NHL | teammates | 3,198 | 112 | +10.0 | 2.77 | +10.4 / 2.84 |
| NHL | game–game | 248 | 64 | +3.6 | 0.42 | +3.6 / 0.42 |
| NHL | player–game | 1,557 | 49 | −3.0 | −0.87 | −3.5 / −1.03 |
| NCAAB | game–game | 1,135 | 168 | +31.1 | 2.92 | (excluded) |
| NCAAF | game–game | 27 | 25 | +13.7 | 0.64 | +13.7 / 0.64 |

**Reading.**
- Positive covariance means two legs from the same game are more likely to hit together than the product of their asks implies. So a same-game add costs less survival than an independent add at the same ask. Correlation therefore cannot explain the GB-145 same-game haircut. That haircut is the maker's pricing, and on real fills it did not show up (CLA-175/176: −0.2% ± 2.1% on 24 short stacked tickets).
- NBA and NFL game-level pairs are the most correlated. Typical pairs are a tail NO plus a total YES on the same game, or two team totals, and both move with game script. NHL game-level pairs are close to independent, which fits NHL scoring being close to Poisson.
- One negative cell is worth noting: NFL strict-compliant opponent pairs (−3.2e-3, z −1.95). These are almost all floor-versus-floor across the two offences. It is consistent with CLA-487's one real negative pair (floor plus ceiling on the same player). It is a reason not to pair opposing-offence NFL floors, but it is a shadow observation, not a rule.
- Cross-game covariance was zero in all sports (CLA-087), so "independent" for pricing and for survival means another game, whatever the sport. A second sport adds no extra independence beyond a second game.

---

## 6. Ticket value: does an added leg pay for itself? (P5) And Dabble (P6)

**Leave-one-out, break-even need against realized hit, placed legs 80–99.5c:**

| Credit band | Sport | Ticket-legs | Slates | Need | Hit | Gap (pp) | z |
|---|---|---|---|---|---|---|---|
| < 0.60 | NBA | 2,823 | 28 | 96.3 | 87.5 | −8.8 | −2.89 |
| < 0.60 | NHL | 1,071 | 20 | 97.4 | 89.1 | −8.4 | −2.51 |
| < 0.60 | NFL | 576 | 13 | 96.1 | 80.7 | −15.4 | −2.20 |
| < 0.60 | NCAAB | 378 | 11 | 96.2 | 86.8 | −9.4 | −2.08 |
| < 0.60 | NCAAF | 32 | 1 | 98.3 | 90.6 | −7.7 | −1.00 |
| 0.60–0.90 | NBA | 2,453 | 29 | 92.1 | 89.3 | −2.8 | −2.11 |
| 0.60–0.90 | NHL | 703 | 18 | 90.1 | 89.9 | −0.2 | −0.15 |
| 0.60–0.90 | NFL | 224 | 11 | 91.9 | 88.4 | −3.5 | −1.27 |
| 0.60–0.90 | NCAAB | 314 | 10 | 91.3 | 86.6 | −4.7 | −1.80 |
| ≥ 0.90 | NBA | 1,267 | 26 | 90.6 | 90.9 | +0.3 | 0.32 |
| ≥ 0.90 | NHL | 509 | 13 | 89.4 | 86.6 | −2.8 | −1.58 |
| ≥ 0.90 | NFL | 112 | 9 | 91.6 | 93.8 | +2.2 | 0.65 |
| ≥ 0.90 | NCAAB | 288 | 11 | 91.0 | 86.1 | −4.9 | −1.31 |
| **All, < 0.60** | | 4,880 | | 96.6 | 87.0 | −9.6 | **−3.21** |
| **All, 0.60–0.90** | | 3,704 | | 91.6 | 89.1 | −2.5 | −2.40 |
| **All, ≥ 0.90** | | 2,179 | | 90.4 | 89.4 | −1.0 | −1.05 |

Across the whole panel, the realized-EV factor of an added leg (hit × c/a) matched the ask-implied factor (c) in every sport: NBA 0.613 against 0.615, NHL 0.559 against 0.557, NFL 0.472 against 0.484, NCAAB 0.644 against 0.668. Average credit was below 0.70 in all sports. On the placed tickets, the average added leg returned 47–67 cents per dollar of standalone multiplier.

**Dollar example (sport-blind).** Take a $2.50 ticket at 500x posted (`A` = 0.002) with `f` = $0.0016. It fills at 1/(A + f) ≈ 278x, so it pays about $694. Credit is `c` = 0.002/0.0036 ≈ 0.56. Adding a 92c leg makes the price A·a + f = 0.00344, about 291x, so the payout rises to about $727 (+$32). Need is 0.56·0.92 + 0.44 = 0.956. At a true 92% probability, expected payout falls by 1 − 0.92/0.956 ≈ 3.8%. The answer is the same whether the leg is an NHL Over 9.5 NO, an NBA total NO or an NFL team-total YES.

**Dabble (P6), 704 graded legs from 44 slips (34 of them exactly 16 legs; the median slip spans 9 games and its largest same-game block is 3 legs):**

| League | Side | Legs | Hit | Model `pm` | Hit − pm | z (date) |
|---|---|---|---|---|---|---|
| NBA | less | 262 | 57.6 | 63.0 | −5.3 | −0.68 |
| NBA | more | 29 | 62.1 | 62.6 | −0.6 | −0.07 |
| NHL | less | 214 | 59.3 | 71.9 | −12.5 | −1.42 |
| NHL | more | 57 | 66.7 | 57.9 | +8.8 | 1.12 |
| NFL | less | 24 | 70.8 | 85.0 | −14.1 | −1.41 |
| NFL | more | 16 | 62.5 | 55.3 | +7.2 | 1.00 |

Dabble pays a fixed payout for a 16-leg slip, so there is no credit term. The marginal cost of the 16th leg is just its miss probability. The transferable lesson is about the anchor, not the sport. The in-house model is overconfident on "less" legs in all three sports with data. "More" legs ran above the model in all three, though each cell is small. Ranking the 16th slot by a market anchor (Kalshi mid where a twin market exists) rather than the model is the cross-sport rule. A sport-specific swap rule is not supported: no |z| exceeds 1.42.

---

## 7. Sport-by-sport transfer: analog, data, expected effect, test plan

Every sport uses the same pricing engine (`c = A/(A+f)`). What differs is which leg classes exist and how they correlate within a game.

### 7.1 NBA
- **Analog:** independent adds are other-game tail totals, team totals, 1H/1Q lines and `*PROT` star floors at 96c+. NBA is the only sport with a full `*PROT` ladder (PTS/REB/AST/3PT/PRA/…).
- **Data:** 4,336 unique placed legs, 2,434 game–game pairs, 6,543 leave-one-out rows. Rich.
- **Effect on leg hit probability:** none from sport or solo status (+0.6 solo, −0.5 stacked). Same-player and game–game pairs are positively correlated (z 3.7 and 3.0), so same-game game-script stacks survive slightly better than the product implies. The maker haircut (92–96% on GB-145 RFQs) is the cost, not hit rate.
- **Test plan:** forward-score `need` against the leg mid on single contracts across NBA slates (see §9). Gate: realized hit ≥ need on legs the gate would add, at credit ≥ 0.60.

### 7.2 NFL
- **Analog:** `*PROT` rec/rush/pass-yards floors as anchors, plus game total NO and team-total YES as boosters. The slate is concentrated (Sunday), so game–game correlation (+55e-3, z 3.0) is the strongest of any sport.
- **Data:** 589 legs over 62 games, but only 8 games of stacked legs in December.
- **Effect:** the −3.1 pp all-class gap is the `*PROT` <96c class (−14.4). Live-eligible classes are −1.4 (n 41). Strict opposing-offence floor pairs are slightly negative (z −1.95). That argues against pairing two opposing-offence floors as a "safe" stack.
- **Test plan:** in the shadow log, track floor-versus-opponent-floor pairs. Kill the observation if covariance over the next 30 games is ≥ 0. Add the rule only at |t| ≥ 3.0.

### 7.3 NHL
- **Analog:** NO Over 9.5/10.5 game totals and YES Over 2.5. These are the GB-145 boosters. There is **no NHL `*PROT` series**, so NHL contributes only game-level boosters to Kalshi tickets. NHL player NO ceilings are banned on live tickets.
- **Data:** 1,073 legs over 161 games, 248 game–game pairs. Goalie and xG vetoes are covered in CLA-110/120.
- **Effect:** live-eligible classes −0.9 pp (n 163). Game–game pairs are close to independent (z 0.4), so two NHL tail NOs from the same game cost survival like two independent legs. The S547-1 solo player-NO cell (+8.1, 8 slates) is shadow only.
- **Test plan:** track S547-1 forward as a pure observation: player NO legs that are the only leg from their game, 80–95c mid. Kill it if hit − mid is ≤ 0 over the next 10 slates. It has no live use while the ceiling ban stands.

### 7.4 NCAAB (research only; excluded from live tickets)
- **Analog:** tail totals and spreads across a very large slate.
- **Data:** 525 legs over 209 games.
- **Effect:** solo adds −5.2 pp (December −6.3, z −2.24). This is the one sport where an "independent" add is worse than its ask. It supports the existing exclusion.
- **Test plan:** none for live use. If Blaine ever revisits NCAAB, the earlier NCAAB price-cap rule (CLA-181/208) and this solo shortfall must both be re-tested first.

### 7.5 NCAAF
- **Analog:** bowl spreads and totals (2 bowls on Dec 26 per GB-145).
- **Data:** 45 legs over 21 games, 27 pairs, 3 leave-one-out slates. Too thin to say anything.
- **Effect:** −4.1 pp, z −0.88. That is noise. The ESPN bowl close-line contamination (CLA-029/062) should be checked before any bowl total is used as an anchor.
- **Test plan:** pool NCAAF with NFL game-level legs for the gate test. Report NCAAF separately but do not gate on it until n ≥ 200.

### 7.6 MLB (off-season)
- **Analog:** the natural independent adds are cross-game team-total YES floors and extreme game total NO. Pitcher K floors would sit behind `*PROT` if Kalshi lists a protected MLB series (none is listed today). Within-game, expect a starter's K floor and game total NO to be positively correlated (a dominant start suppresses runs) and a hitter's floor and game total NO to be negatively correlated.
- **Data:** none on Kalshi combos (9 unpriced September legs). The MLB specialist K/outs walk-forward backtests (`research/mlb_specialist/backtests/*.json`) give leg-level calibration, but not combo pricing.
- **Expected effect:** pricing should follow the same `A + f` floor (it is sport-blind elsewhere). Leg accuracy should be calibrated to the mid, as in all other sports.
- **Test plan (spring 2027):** (1) confirm MLB series are combo-eligible. (2) Run the §8 gate in shadow on every MLB leg offered. (3) Check `P ≈ A + f` on the first 30 MLB-containing fills (kill if the MLB-dominant residual |z| ≥ 2). (4) Measure within-game covariance for K floor × total NO and hitter floor × total NO before allowing any MLB same-game stack.

---

## 8. Spec: sport-blind marginal-add gate (prototype; not executed, not wired)

### 8.1 Features

| Name | Definition | Source at decision time |
|---|---|---|
| `A` | product of the asks of legs already on the ticket | pool / pre-bet audit |
| `f` | walk-forward dollar floor: median of `P − A` over fills from earlier days at posted ≥ 20x; shrink same-day toward the prior (CLA-266) | `data/real_kalshi_combos.jsonl` fills strictly before today |
| `a` | added leg's ask (side) | live book |
| `mid` | added leg's mid; for a `*PROT` leg use its own mid (within 0.45c of the standard twin, CLA-302) | live book |
| `width` | ask − bid | live book |
| `c` | `A / (A + f)` | derived |
| `need` | `c·a + 1 − c` | derived |
| `p_hat` | `mid` (the mid is the leg probability; do not take `min(mid, model)`) | derived |
| `same_game` | another leg on the ticket shares this game's event key | ticket |
| `sport` | from series prefix (`KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAF`, `KXMLB`; `KXNCAAMB` = NCAAB) | ticker |

### 8.2 Rules (order matters)

1. **Eligibility (standing orders):** sport ∈ {NBA, NFL, NHL, NCAAF, MLB}. NCAAB is blocked unless Blaine changes the rule. A YES player prop must be `*PROT` with `mid ≥ 0.96`. No player NO ceilings on Kalshi. One leg per player. If the safer rung on a player is capped, switch players rather than taking a tighter rung.
2. **Quote quality:** block if `width > 0.05` or `a ≥ 0.98` (CLA-404: the 98c+ inefficiency, t 14).
3. **Value:** add only if `p_hat ≥ need + 0.005`. The 0.5 pp margin covers mid error at 90c+.
4. **Same-game:** allowed. Positive or zero covariance in every sport means no survival penalty. Flag `NFL_OPP_FLOORS` (two opposing-offence floors) as a shadow warning only.
5. **Maker check:** after the add, re-read all quotes. If the best quote's multiple falls, drop the leg (GB-145 finding 3).

No rule depends on sport beyond eligibility. That is the main point of this brief.

### 8.3 Prototype Python (written against the jq in `CLA-547_scripts/README.md`; **not executed**)

```python
from dataclasses import dataclass

ALLOWED_LIVE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}  # NCAAB excluded by standing order

def sport_of(ticker: str) -> str:
    t = ticker.upper()
    if t.startswith("KXNCAAMB") or t.startswith("KXNCAAB"):
        return "NCAAB"
    for p, s in (("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"), ("KXNFL", "NFL"),
                 ("KXNHL", "NHL"), ("KXMLB", "MLB")):
        if t.startswith(p):
            return s
    return "OTHER"

@dataclass
class Leg:
    ticker: str
    side: str          # "yes" / "no"
    ask: float
    bid: float
    is_player_prop: bool
    is_prot: bool
    player_key: str | None
    game_key: str

def marginal_add(A: float, f: float, leg: Leg, players_on_ticket: set, games_on_ticket: set) -> dict:
    sp = sport_of(leg.ticker)
    mid = (leg.ask + leg.bid) / 2.0
    width = leg.ask - leg.bid
    c = A / (A + f) if (A + f) > 0 else 0.0
    need = c * leg.ask + 1.0 - c
    reasons = []
    if sp not in ALLOWED_LIVE:
        reasons.append("SPORT_BLOCKED")
    if leg.is_player_prop and leg.side == "yes" and not leg.is_prot:
        reasons.append("YES_PROP_NOT_PROT")
    if leg.is_player_prop and leg.side == "yes" and mid < 0.96:
        reasons.append("PROT_MID_LT96")
    if leg.is_player_prop and leg.side == "no":
        reasons.append("PLAYER_NO_CEILING")
    if leg.player_key and leg.player_key in players_on_ticket:
        reasons.append("PLAYER_REUSE_SWITCH_PLAYER")
    if width > 0.05:
        reasons.append("WIDE_QUOTE")
    if leg.ask >= 0.98:
        reasons.append("ASK_98_PLUS")
    if mid < need + 0.005:
        reasons.append("BELOW_NEED")
    return {
        "schema": "cla547.marginal_add.v1", "sport": sp, "A": A, "f": f,
        "credit": round(c, 4), "need": round(need, 4), "p_hat": round(mid, 4),
        "edge_pp": round((mid - need) * 100, 2), "same_game": leg.game_key in games_on_ticket,
        "verdict": "ADD" if not reasons else "SKIP", "reasons": reasons,
    }
```

### 8.4 Shadow output schema `cla547.marginal_add.v1` (one row per candidate leg per build)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla547.marginal_add.v1` |
| `ts_decision` | ISO time | build time; must be before the earliest game start on the ticket |
| `slate_date` | date | |
| `ticket_label` | str | wave label |
| `leg` | str | `ticker:side` |
| `sport` | str | from the series prefix |
| `A`, `f` | float | as defined in §8.1 |
| `credit`, `need`, `p_hat`, `edge_pp` | float | |
| `width` | float | |
| `same_game` | bool | |
| `nfl_opp_floors` | bool | shadow warning |
| `verdict` | ADD / SKIP | |
| `reasons` | list | eligibility and value codes |
| `y` | int / null | filled after settlement only; never read before the holdout is released |

Write rows to `research/claude_architect/reports/CLA-547_scripts/shadow/` (or wherever Blaine assigns). Do not wire this into `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 9. Promotion criteria and ledger

**What would be promoted:** the sport-blind gate (rule 3 plus the credit computation) as a pre-bet audit warning. It is not a placer change.

Promotion requires all of:
1. **Paper first.** Score the gate on single contracts: every candidate leg, taken alone, at its mid. At least 300 gate-ADD and 300 gate-SKIP legs over at least 10 slates, in at least 3 of NBA/NFL/NHL.
2. **Forward t ≥ 3.0** on the contrast `(hit − need)` between gate-ADD and gate-SKIP legs, clustered by slate, measured only on data after Blaine releases the Dec 27+ holdout.
3. **Calibration:** Brier of `p_hat` on ADD legs is no worse than the mid alone, and no sport has a hit − p_hat gap with |z| ≥ 2 (this checks the sport-blind assumption).
4. **Price check:** on at least 30 new fills, the floor-model residual by dominant sport has |z| < 2 in every sport. A sport-specific `f` is introduced only if this fails.
5. Blaine has seen it and said yes.

**Kill conditions:** the ADD − SKIP contrast is ≤ 0 after 10 slates; or any sport's residual |z| ≥ 3 (sport-blindness fails, so split `f` by sport); or a `*PROT` leg is ever recommended below a 96c mid.

**Multiple-testing ledger entries (CLA-547):** about 175 looks. Sport and solo/stacked accuracy cells (P1–P1d), about 73. Walk-forward arms (P2), 25. Pair covariance cells (P3), 33. Fill residual cells (P4), 20. Leave-one-out credit bands (P5), 18. Dabble cells (P6), 6. Bonferroni bar |z| ≥ 3.6. One cell cleared it (NBA same-player covariance, already known). S547-1 (z 3.32) did not clear it.

**Holdout:** untouched. Dec 26 was the last day read. No Dec 27+ outcome was opened.

---

## 10. What this changes

- **Retire** the reading of GB-145 that "a leg from another sport adds full odds." The full-odds result is about base size (below about 20x), not about the leg being from another sport. For build planning, a second sport is no more independent than a second game.
- **Keep** the build lever that matters in every sport: credit. Below credit 0.60, every sport's added legs lost about 8–15 pp against need. Size tickets so added legs keep `c ≥ 0.60`, which in practice means posted at or below about 1/(1.5·f) ≈ 400x at the current floor. That is CLA-302/404's cap result, confirmed sport by sport.
- **No sport-specific offsets** on added legs. NCAAB stays out. NFL `*PROT` <96c stays vetoed. NHL boosters stay game-level only.
- **Open items:** S547-1 (NHL solo player-NO observation, shadow), the NFL opposing-floor pair warning (shadow), and the MLB 2027 plan (§7.6).
