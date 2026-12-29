# CLA-583 — Follow-through on CLA-545: cross-sport transfer of "By series, Dec 26 (tight liquidity)"

Claude Architect, Worker 7. Written 2026-12-28 (Pacific Time). Research only: no bets, no RFQs, no production edits, no SQLite databases, and no results from Dec 27 or later opened. Every number below came from inline `jq` runs on sibling extracts. `python3` scripts, `jq -f` and `jq -L` were all refused, so the Python prototype in §8 has **not been executed**. Programs, outputs and check values: `research/claude_architect/reports/CLA-583_scripts/README.md`.

Personas:
- **Devon** built the four new tests: the width law moved across sports and over time, the lead-time and strike splits, and same-game dependence. He also built the Dec 27 shadow stage.
- **Maya** audited them for overlap with CLA-174, CLA-340 and CLA-545, for a mean-shift confound in the pair test, and for multiple testing.
- **Sora** ran the mirror and inverse checks and the cross-sport mechanism map.

---

## 0. Bottom line

1. **The mid rule now holds up when moved across sports and across time.** Devon fit the CLA-545 rule (leg p = ask − k × width, where k = 0.5 is the mid) in two ways:
   - **Across sports:** fit k on two sports and test on the third.
   - **Across time:** fit k on earlier dates and test on later ones.

   The fitted k came out at 0.24–0.44. That is a stable value, between the ask and the mid, and it is the same in every sport. But it never beat the parameter-free mid. Pooled over 14,879 test legs on 15 test dates, fitted k minus mid Brier was +0.000009 (z 0.17), and ask minus mid was +0.000226 (z 1.48; NBA alone z 1.97). **Keep `p_use = mid`.** No sport needs its own width coefficient.
2. **How early the quote was taken does not matter.** Tight legs whose last quote came 6 h or more before the start hit the mid in NBA (−1.6 pp, z −0.97), NCAAB (+1.25, z 0.95) and NHL (+1.1, z 0.37). That fits the standing preference for early pregame placement.
3. **The one sport-specific lead from CLA-545 is narrower than reported.** The NHL points NO lead (+1.8 pp vs mid) sits entirely on the **2+ points rung**: 1,301 legs in 110 games hit 89.3% against an 86.8c mid (+2.5 pp, z 2.28). It is positive in both halves and in all four December weeks. The 3+ rung runs −1.5 pp. This is still below t 3.0, and it reuses CLA-174's rows. It is also a player NO ceiling, so the standing order and the BP-87 NO-leg gate still decide whether it can be used at all.
4. **New finding: dependence transfers by mechanism, not by market.** Outcome residuals (y − mid) of different players in the same game:

   | Sport | Pairs | Correlation | z | Both miss, relative to independence |
   |---|---|---|---|---|
   | NHL teammates (points NO) | 4,931 | **0.13** | **4.58** | **1.63×** |
   | NHL opponents | 5,669 | −0.01 | −0.53 | — |
   | NBA teammates | 4,188 | 0.006 | 0.32 | — |
   | NBA opponents | 5,227 | −0.009 | −0.75 | — |

   The NHL result replicates on unique placed legs (0.109, z 2.42). The mechanism is shared scoring credit: one NHL goal credits up to three skaters, while NBA scoring is spread over about 100 possessions. CLA-340 found the same direction on its own NHL extract, so this is **confirmation in quote-residual space**, not an independent discovery.

   What changes in practice is exposure, not leg probability:
   - Same-team NHL points legs fail together.
   - In placed tickets, units of two or more NHL teammates had 14 multi-miss events against 9.9 expected if independent.
5. **Placed-ticket accounting by sport.** Placed legs miss in line with the mid, not the ask: 1,321 observed misses against 1,270.5 expected at the mid and 1,105.7 at the ask, over 223 fully quoted tickets. The extra misses come from reuse, not calibration:
   - NBA unique legs ran **below** the mid on misses (385 vs 405.5).
   - The same NBA legs weighted by tickets ran above it (804 vs 757.1).
   - NHL is the one sport where the ask fits better (251 observed misses vs 245.4 at the ask and 309.5 at the mid).
6. **No promotions.** Roughly 140 cells were examined (§7), so the Bonferroni bar is |z| ≈ 3.4. Only the NHL teammate correlation clears it, and it duplicates CLA-340 on overlapping rows and is an exposure fact, not a leg-probability rule. Football and MLB still cannot be tested on graded quotes. The only pre-Dec 27 NFL evidence is 9–10 games of placed legs, which show positive same-game correlation for teammates and opponents (0.08 and 0.13, both |z| < 1.5).

**Shadow actions (pending Blaine's yes):**
- Keep `p_use = mid` in all six sports.
- Replace `S545_NHL_PTS_NO_TIGHT` with the narrower `S583_NHL_PTS2_NO_TIGHT`.
- Add `teammate_unit` and `S583_NHL_TEAMMATE_STACK` to the pre-bet snapshot as an exposure count. Proposed shadow cap: one NHL points leg per team per ticket, and per team per wave when legs are reused.
- Watch football teammate stacks with `S583_FOOTBALL_TEAMMATE_STACK_WATCH`.

The Dec 27 shadow file is `CLA-583_scripts/shadow_cla583_2026-12-27.jsonl`. It has 1,883 rows and is **ungraded**.

---

## 1. What was carried forward from CLA-545, and what was left open

CLA-545 concluded that, in every sport with graded quotes, the tight-quote mid is the calibrated leg probability and the ask is about half the width rich. Series and sport offsets add nothing out of sample. It left five items open, and this brief takes each one:

| Open item in CLA-545 | Test here | Section |
|---|---|---|
| Is "ask − half width" a universal law, or does each sport need its own width coefficient? | Width law fit on some sports or dates and tested on others (T2, T2b) | §3.1 |
| Placement timing: does the mid stay calibrated far from the start? | Lead-time strata (T3) | §3.2 |
| The NHL KXNHLPTS NO +1.8 pp lead: where does it live? | Split by strike, stability, Poisson-ladder check (T4, T4b, T5) | §3.3 |
| Ladder dependence ("rungs fail together") beyond football | Design effect, same-game pairs, teammate vs opponent (T6, T7, T7b, T10) | §3.4 |
| What the quote rule means at ticket level | Ticket miss accounting by sport mix, and reuse (T8, T8b, T9) | §3.5 |

The data are unchanged from CLA-545:
- Tracker panel (`CLA-264_scripts/panel_cls.jsonl`, Dec 3–26):
  - NBA: 15,313 legs in 117 games.
  - NCAAB: 14,626 legs in 697 games.
  - NHL: 2,429 legs in 110 games (points props only).
- Placed legs (`CLA-453_scripts/legs453.jsonl`): 10,953 rows.
- Gaps:
  - No NFL, NCAAF or MLB tracker rows. A search of `research/forward_tracker/log.jsonl` found 0 rows for those sports.
  - MLB candle folders are empty.
  - The Dec 27+ football snapshots stay sealed.

---

## 2. Method notes (Maya)

- **Clustering.** Every SE is clustered on the game, and the pair tests cluster pairs on their game. Ladder rungs and teammates are not independent, which is exactly what §3.4 measures.
- **Chronological walk-forward.** In T2b, each test date (Dec 10–26) fits k only on earlier dates from all sports. In T2, held-out sports are used for the cross-sectional transfer. Neither design uses information after the prediction time. The mid itself has no parameters.
- **Metrics.** For each cell: hit rate, mean anchor, gap (hit − anchor, pp), game-clustered z, and Brier difference against the mid.
- **Mean-shift confound in the pair test.** NHL points NO legs hit 1.75 pp above the mid on average, so raw residual products are inflated by μ². The correlations in T7b and T10 use residuals with the sport's mean removed. "Both miss, relative to independence" is reported as well, because it is the quantity that matters for exposure.
- **The holdout stays sealed.** The Dec 27 file is quotes only. No Dec 27+ outcome was read.

---

## 3. Results

### 3.1 The width law, moved across sports and across time

The model is p = ask − k·(width/100). k = 0 is the ask, k = 0.5 is the mid, k1 is a single fitted k, and k2 fits separate k for widths of 7c or less and of 8c or more. The universe is in-band quotes (ask 80–98c) with a bid of 30c or more.

**Leave one sport out** (`t2_loso_width_law.json`):

| Held out | Test legs / games | k fit on the other sports (all / ≤7c / 8c+) | k fit on its own data | Ask − mid Brier (z) | k1 − mid (z) | k2 − mid (z) |
|---|---|---|---|---|---|---|
| NBA | 10,006 / 117 | 0.312 / 0.337 / 0.298 | 0.409 | +0.000180 (1.63) | +0.000001 (0.04) | 0.000000 (0.01) |
| NCAAB | 9,384 / 733 | 0.438 / 0.352 / 0.492 | 0.287 | +0.000084 (0.37) | −0.000052 (−1.74) | −0.000014 (−0.34) |
| NHL | 1,618 / 110 | 0.329 / 0.412 / 0.281 | 0.623 | +0.000405 (0.98) | +0.000077 (0.58) | +0.000179 (1.13) |

**Chronological walk-forward** (`t2b_chrono_width_law.json`): 14,879 test legs over 15 dates; k fitted each day fell in 0.235–0.413.

| Sport | Test legs / games | Ask − mid (z) | k1 − mid (z) | k2 − mid (z) |
|---|---|---|---|---|
| NBA | 8,215 / 97 | +0.000249 (**1.97**) | +0.000022 (0.55) | +0.000032 (0.74) |
| NCAAB | 5,770 / 450 | +0.000165 (0.49) | −0.000033 (−0.29) | +0.000023 (0.20) |
| NHL | 894 / 59 | +0.000416 (0.61) | +0.000163 (0.62) | −0.000089 (−0.48) |
| Pooled | 14,879 | +0.000226 (1.48) | +0.000009 (0.17) | +0.000022 (0.41) |

How to read it:
- **The width discount transfers.** A k of about 0.3–0.45 is what every sport's data prefers, and k fit on the other sports or on earlier dates is never worse than the mid by more than noise.
- **It also never beats the mid** (best case NCAAB k1, z −1.74). The mid is the simplest rule that sits inside the k band, so it stays.
- The earlier finding that "8c+ mid runs 3–4 pp low" (CLA-545 §3.1) does not justify a separate wide k out of sample: k2 ties k1.
- **Sora's mirror check.** NHL's own k is 0.62 overall but negative inside 7c. In NHL, the narrow-quote ask is the better anchor, which is the same NHL exception as §3.3. Its wide quotes (29 legs) dominate the overall fit, so NHL needs no rule of its own.

### 3.2 How early the quote was taken (TIGHT only)

`t3_lead_time_by_sport.json`. `lead` = minutes from the last pre-start quote to the start.

| Sport | <30 min | 30–90 | 90–360 | 360+ |
|---|---|---|---|---|
| NBA gap vs mid (z) [n] | −0.58 (−0.60) [1,637] | +0.27 (0.51) [4,596] | +0.02 (0.02) [2,311] | −1.61 (−0.97) [385] |
| NBA gap vs ask | −1.67 (−1.74) | −0.62 (−1.19) | −0.61 (−0.82) | −2.14 (−1.29) |
| NCAAB gap vs mid | −0.63 (−0.40) [734] | −0.21 (−0.35) [4,726] | +0.73 (0.98) [2,268] | +1.25 (0.95) [374] |
| NCAAB gap vs ask | −1.64 (−1.03) | −1.32 (**−2.16**) | −0.37 (−0.49) | +0.25 (0.19) |
| NHL gap vs mid | +3.52 (0.69) [68] | +2.01 (1.52) [686] | +1.24 (0.87) [543] | +1.13 (0.37) [113] |

- No lead bucket moves the mid by a significant amount in any sport. An early pregame quote is as good an anchor as a late one.
- **Caveat:** the field is the time of the *last* tracker quote, not of a placement. A 6h+ value means the market stopped updating, often because it went out of band. The real placement test is the CLA-453 placed-quote panel, which agrees (early placement safe; see the `source-status` memory line).

### 3.3 Where the NHL points NO lead lives

`t4_no_by_strike.json`, `t4b_nhl_pts2_no_stability.json`. TIGHT NO legs, by strike.

| Cell | n / games | Hit | Mid | Ask | Gap vs mid (z) |
|---|---|---|---|---|---|
| KXNHLPTS NO, strike 2 (player held to 0–1 points) | 1,301 / 110 | 89.32 | 86.82 | 87.70 | **+2.50 (2.28)** |
| KXNHLPTS NO, strike 3 | 274 / 101 | 88.7 | 90.2 | — | −1.51 (−0.67) |
| Strike 2, before Dec 15 | 920 / 79 | 88.80 | 86.78 | — | +2.02 (1.53) |
| Strike 2, Dec 15–26 | 381 / 31 | 90.55 | 86.90 | — | +3.65 (1.86) |
| Strike 2 by week (Dec 3–9, 10–16, 17–23, 24–26) | 588 / 383 / 192 / 138 | — | — | — | +0.97, +4.06, +4.32, +2.15 |
| Strike 2, mid 80–85c | 465 / 108 | 87.31 | 81.99 | — | +5.32 (2.72) |
| Strike 2, mid 85–90c | 461 / 110 | 86.98 | 87.43 | — | −0.44 (−0.25) |
| Strike 2, mid 90–98c | 375 / 107 | 94.67 | 92.06 | — | +2.61 (2.19) |
| Strike 2, one per game (lowest mid) | 110 / 110 | 87.27 | 80.34 | — | +6.93 (2.20) |

Cross-sport mirror (Sora): the NBA second-rung analog, threes NO at strike 2, is −0.28 (95 legs). No NBA strike cell in the same table reaches |z| 2 (largest: KXNBAPTS strike 10, +5.8, z 1.91, 91 legs). In NCAAB totals, strike 175 reaches z 2.91 among 20 total strikes, which is noise at that count. So **the effect is not "second rung of a ladder"**. It is specific to NHL 2+ points.

Poisson-ladder check (`t5_nhl_poisson_ladder.json`). If the 1+ rung's NO mid m₁ = P(0 points), Poisson implies P(<2) = m₁(1 − ln m₁). Only 61 player-games have both rungs quoted. The Poisson price did not beat the mid (Brier 0.02062 vs 0.01934). This is a dead end on present data.

Maya's verdict:
- This is the same lead as CLA-174 (+1.8, z 1.9) and CLA-545 (+1.83, z 1.76), now localised.
- It uses the same tracker rows, so it adds no independent evidence.
- The non-monotone band pattern (+5.3, −0.4, +2.6) does not fit a smooth mispricing, which counts against a structural story.
- At the current per-game variance, **reaching z 3 needs about 190 games**, about 80 more than now, or roughly 11 NHL slates of forward data.

### 3.4 Same-game dependence by sport

**Design effect of (y − mid), TIGHT legs** (`t6_design_effect_tracker.json`):

| Sport | Legs / games | Design effect, all legs | With one leg per player (or per game × series in NCAAB) | ICC |
|---|---|---|---|---|
| NBA | 9,564 / 117 | 1.34 | **0.98** | ≈ 0 |
| NCAAB | 8,102 / 697 | 2.11 | 2.11 (rungs of one line) | 0.104 |
| NHL | 1,589 / 110 | 1.79 | 1.78 | 0.059 |

In NBA all of the dependence comes from several rungs on the same player. Once there is one leg per player, NBA legs are independent, as CLA-326 and CLA-348 found. In NHL the dependence survives one leg per player.

**Teammates vs opponents** (`t7b_pairs_team_split.json`). Tracker legs, highest-mid leg per player. The team is parsed from the game key, which handles NJ, LA, SJ and TB.

| Sport | Pair type | Pairs / games | Residual correlation | z | Both miss ÷ independent expectation |
|---|---|---|---|---|---|
| NHL | Teammates | 4,931 / 110 | **0.130** | **4.58** | **1.63** |
| NHL | Opponents | 5,669 / 110 | −0.010 | −0.53 | 0.62 |
| NBA | Teammates | 4,188 / 117 | 0.006 | 0.32 | 1.30 |
| NBA | Opponents | 5,227 / 117 | −0.009 | −0.75 | 0.88 |

**Replication on unique placed legs** (`t10_placed_teammate_pairs_by_sport.json`). These include NHL props other than points, and they overlap the tracker rows in part.

| Sport | Teammates: correlation (z) / pairs / games | Opponents: correlation (z) |
|---|---|---|
| NHL | **0.109 (2.42)** / 1,919 / 51 | 0.027 (0.77) |
| NBA | −0.022 (−1.38) / 2,373 / 93 | −0.006 (−0.44) |
| NFL | 0.079 (0.86) / 225 / 9 | 0.126 (1.42) / 276 / 10 |

Interpretation (Devon and Sora):

- **Mechanism.** In NHL a goal credits a scorer and up to two assisters on the same team. A team's goal count therefore drives all of its skaters' points, and their NO-ceiling outcomes co-move. Opponents' points are not linked, because NHL scoring does not trade off between teams the way possessions do. In NBA a basket credits at most two players out of about 100 team possessions, so the link disappears.
- **Transfer rule.** Teammate coupling grows with (players credited per scoring event) ÷ (scoring events per game).
  - NHL: about 2.7 credits ÷ about 6 goals. **Strong.**
  - NFL: a touchdown credits the QB plus the receiver or rusher, and there are about 5 touchdowns. **Expect strong for QB↔WR yardage and TD props.**
  - NCAAF: the same structure as NFL with more scoring. **Expect moderate.**
  - MLB: a run credits R, RBI and often an H to 2–3 batters, at about 4.5 runs per team. **Expect moderate to strong for teammates' H+R+RBI.**
  - NCAAB and NBA: about 0.
- **Maya's caveat on ticket probability.** The pair correlation predicts teammates' P(both hit) about 1.5 pp above opponents'. Measured, the excess over the product of mids was +3.89 pp for teammates and +3.62 pp for opponents. Both are dominated by the 1.75 pp mean shift, and the gap between them is only +0.27 pp. **The dependence is real for misses, but its effect on a ticket's clean probability is not validated.** The shadow `p_dep` in §8 is for monitoring only and must not price anything.

### 3.5 Ticket-level accounting on placed legs

`t8_ticket_mix_calibration.json`: 223 of 277 tickets with a mid on every leg.

| Sport mix | Tickets | Legs | Misses observed | Expected at mid | Expected at ask | Clean | Expected clean at mid / ask |
|---|---|---|---|---|---|---|---|
| NBA | 56 | 2,420 | 260 | 287.0 | 255.3 | 0 | 1.77 / 2.18 |
| NBA+NCAAB+NHL | 51 | 1,910 | 300 | 306.8 | 240.4 | 1 | 0.90 / 1.23 |
| NBA+NHL | 34 | 1,222 | 174 | 161.6 | 149.2 | 0 | 0.58 / 0.74 |
| NBA+NFL | 32 | 1,551 | 254 | 224.2 | 189.6 | 0 | 0.06 / 0.14 |
| NCAAB+NHL | 18 | 581 | 111 | 98.2 | 93.2 | 0 | 0.06 / 0.09 |
| NBA+NCAAB+NFL+NHL | 11 | 485 | 84 | 70.3 | 64.6 | 0 | 0.05 / 0.05 |
| NBA+NFL+NHL | 10 | 538 | 78 | 73.8 | 67.6 | 0 | 0.03 / 0.05 |
| Other (NCAAB; NBA+NCAAB; NFL) | 11 | 320 | 60 | 48.6 | 45.8 | 0 | 1.21 / 1.30 |
| **All** | **223** | **9,027** | **1,321** | **1,270.5** | **1,105.7** | **1** | **4.66 / 5.78** |

By sport (`t8b_placed_by_sport_ticket_weighted.json`):

| Sport | Ticket-weighted misses: observed / mid / ask | Unique legs: observed / mid / ask | Unique gap vs mid, pp (z) |
|---|---|---|---|
| NBA | 804 / 757.1 / 655.0 | 385 / 405.5 / 354.7 | +0.66 (0.85) |
| NCAAB | 177 / 190.3 / 147.3 | 95 / 104.3 / 80.3 | +1.70 (0.78) |
| NFL | 97 / 77.5 / 70.7 | 54 / 46.5 / 42.9 | −2.78 (−0.73) |
| NHL | 251 / 309.5 / 245.4 | 110 / 138.3 / 110.4 | +3.69 (1.94) |

What this shows:
- **The ask under-predicts misses by about 215 over 223 tickets.** The mid is within 4%. Pricing ticket risk from asks is the larger error.
- **The excess misses over the mid come from reuse.** NBA unique legs beat the mid; the same legs weighted by tickets miss 6% more than it. The legs that missed were on more tickets, which is the "reuse is the leftover cost" lesson from the post-mortem index, now visible per sport.
- **NHL is the exception in every view.** The ask is the better anchor (tracker +1.8, strike 2 +2.5, placed +3.7 pp vs mid). That is consistent but overlapping, and it is not promotable.
- **NFL placed legs run 2.8 pp under the mid** (16 games). That is a watch item, the same as CLA-545's Protected YES note.
- **The clean count is 1 against 4.66 expected at the mid.** P(≤1 | 4.66) ≈ 0.054 if tickets were independent, but tickets share legs, so this is not evidence of miscalibration.

NHL teammate units on placed tickets (`t9_placed_nhl_teammate_units.json`):
- 187 ticket × team units held two or more NHL teammate points legs (452 legs, 60 distinct game × team units).
- **Any miss:** 52 units, against 67.4 expected if independent at the mid. This follows from the NHL mean shift.
- **Two or more misses:** 14 units, against 9.9 expected. This is the dependence.
- Units broke less often than expected, but when they broke they broke harder.

---

## 4. Per-sport transfer cards (follow-through)

Each card: the analog, the data, the expected effect on leg hit probability (the probability we assign), and a test plan. Every plan grades only slates after the freeze date, and only after Blaine unseals them.

### NBA
- **Analog:** tight-quote props, `*PROT` floors, totals, spreads.
- **Data:** tier A. 8,215 walk-forward test legs.
- **Effect:**
  - `p = mid` removes about 0.6–1.0 pp of ask overconfidence per tight leg, and the mid stays calibrated at every lead time.
  - Teammate legs are independent at one leg per player, so the dependence rule adds nothing in NBA.
  - The only NBA dependence comes from several rungs on one player, which the one-entity rule already handles.
- **Test plan:** forward replay of T2b. Pass if ask − mid Brier stays > 0 and fitted k − mid stays within ±1 SE. **The mid-over-ask comparison needs about 225 games for z 3** (97 × (3/1.97)²), roughly 35 more slates.

### NCAAB (research only; excluded from live Kalshi tickets)
- **Analog:** game lines.
- **Data:** tier A.
- **Effect:**
  - The mid is calibrated, and no lead bucket deviates.
  - The NCAAB "both miss" lift between spread and total in one game is 1.76, but the correlation is 0.05 (z 0.94). That is not significant, and CLA-563 already set the brackets for total × margin.
- **Test plan:** calibration evidence only. No live use.

### NHL
- **Analog:** KXNHLPTS NO 2+ (tracked). Lines are untracked.
- **Data:** tier A for points props, B for lines.
- **Effect:**
  - On 2+ points NO, the mid runs about 2.5 pp low and the ask is the better anchor. That makes `p = mid` conservative, never optimistic.
  - **Same-team points legs are positively coupled** (ρ 0.13). Two NHL teammates' NO legs on one ticket are about 1.6× as likely to both miss as independence implies.
  - On reused waves, one high-scoring team breaks several tickets at once.
- **Standing-order check:** points NO legs are player NO ceilings. Nothing here overrides the standing order against player NO ceiling traps or the BP-87 NO-leg gate.
- **Test plan:**
  - (a) `S583_NHL_PTS2_NO_TIGHT`: needs at least 80 new games (to about 190 total) and forward t ≥ 3.0 against the mid.
  - (b) Teammate correlation: forward replication needs about 47 games for z 3 at the current effect, roughly 7 slates. Pass if ρ is between 0.06 and 0.20 with z ≥ 3, and opponent ρ within ±0.05.
  - (c) Mirror (Sora): for teammates' **YES 1+ point** star floors the same coupling should *raise* the chance both hit. There are only 5 tight NHL YES points legs on file, and NHL has no `*PROT` series (CLA-340), so this stays a hypothesis.

### NFL
- **Analog:** `*PROT` floors (REC, RECYDS, RSHYDS, PASSYDS, PASSTDS) and ladders.
- **Data:** tier B. 269 unique placed legs in 16 games. No tracker.
- **Effect:**
  - The mechanism predicts **strong teammate coupling**: QB passing yards with WR receiving yards, and QB TDs with receiver TDs. The sign is positive for same-side YES floors, which is good for clean probability and bad for exposure.
  - Placed pairs show ρ 0.08 for teammates and 0.13 for opponents on 9–10 games. The opponent value suggests a shared game-script (pace) factor as well.
  - Unique placed legs run −2.8 pp vs the mid.
- **Test plan:**
  1. When Blaine unseals Dec 27–28, grade the CLA-224 `rec_quotes.jsonl` and `td_quotes.jsonl` and snapshot `20261226T1820`.
  2. Run T7b on QB–WR pairs, with team parsed by `team($gk; $pc)`.
  3. Pass condition: at least 20 games, teammate ρ with z ≥ 3. About 27 games are needed to bring the Protected YES tight cell (−11 pp, z −1.53, 7 games) to z 3.
  4. Until then, `S583_FOOTBALL_TEAMMATE_STACK_WATCH` is a flag only. On Dec 27 there were 52 rows in 14 units.

### NCAAF
- **Analog:** bowl ladders. No player props on file.
- **Data:** tier C.
- **Effect:** not measurable. The dependence that matters here is between rungs of one ladder, which CLA-545 already handles with one rung per ladder.
- **Test plan:** the same as CLA-545, at least 20 bowls judged one per game. There are 5 NCAAF rows on Dec 27, all game lines.

### MLB
- **Analog:** batter H, TB, HRR; pitcher K and outs.
- **Data:** tier D (aggregate only; candle folders empty).
- **Effect:**
  - Run events credit 2–3 batters, so expect teammates' H+R+RBI floors to couple about as strongly as NHL.
  - Expect pitcher K ↔ opposing batters' hits to be **negative** (the opponent mirror).
  - CLA-563 already found MLB the most coupled sport for total × margin (0.42).
- **Test plan:** in 2027, pull candles for the first 30 days, then run T2b, T6 and T7b. Gate the teammate rule on at least 40 games with z ≥ 3 before any MLB booster or floor stacking.

---

## 5. Impact on each leg type

| Leg type | What the follow-through adds | Shadow action |
|---|---|---|
| Protected star floors (`*PROT` YES) | Width coefficient unnecessary; mid at every lead time. NFL same-team floors are expected to couple (QB↔WR) but are untested | `p_use` = twin mid. Keep `*PROT` on every YES prop. Flag NFL same-team floor stacks (watch) |
| Right-tail breakouts | No new evidence; deep rungs are out of band | No change |
| Independent extreme tail-total / spread boosters | Independence holds across games. In NHL, a team-total or game-total booster shares its driver with that team's points legs (a goal is both) | Do not pair an NHL tail-total NO booster with the same game's points NO legs without counting them as one exposure (consistent with CLA-563) |
| Dabble 16-leg accuracy | NBA legs independent at one per player; NHL teammates are not | On a 16-leg Dabble slip, prefer at most one NHL points leg per team (shadow). Slips stay exactly 16 legs |
| Combo multiplier efficiency | The ask premium is paid on every leg: at 10 tight legs priced 90c with an 89c mid, the true clean probability is (0.89/0.90)^10 = 0.894 of what the ask implies, an expected-value cost of about 10.6%, or about $0.27 on a $2.50 ticket. With a 1.3c premium (NHL/NFL books) it is about 13.5%, about $0.34 | Rank by mid and prefer tight legs at equal mid. If a safer ceiling rung is at its exposure cap, switch to another player, never to a tighter rung |
| Pre-bet / post-mortem audit | Ticket risk from asks misses about 16% of observed misses (1,105.7 expected vs 1,321 observed). Reuse, not calibration, explains the remainder | Add `teammate_unit`, `coupling_class` and a per-wave count of reused game × team units to the pre-bet snapshot; post-mortems report ticket-weighted and unique-leg misses side by side |

Note: Kalshi combos are priced by RFQ, not as a product of leg asks. The leg ask here is a proxy for what the maker's price embeds.

---

## 6. Shadow-output schema: `cla583.xsport_quote_dependence.v1`

The stage extends every `cla545.xsport_quote_quality.v1` row (all CLA-545 fields kept) with the fields below. Program: README step 1 and step 2. Port: `cla583_dependence_stage.py`.

| Field | Type | Definition |
|---|---|---|
| `schema`, `rule_version`, `parent_schema` | str | `cla583.xsport_quote_dependence.v1`, `cla583-v1`, `cla545.xsport_quote_quality.v1` |
| `strike` | num / null | last ticker segment as a number |
| `player_code` | str / null | third ticker segment for player props (series matches `PTS|REB|AST|3PT|REC|RSH|PASS|TD` or family `PLAYER_PROP`) |
| `team` | str / null | longest 4/3/2-char prefix of `player_code` that starts or ends `game_key[7:]` |
| `teammate_unit` | str / null | `game_key|team` |
| `coupling_class` | enum | `NHL_TEAMMATE_SCORING`, `NBA_PROP_INDEPENDENT`, `FOOTBALL_SAME_TEAM_UNTESTED`, `MLB_RUN_EVENT_UNTESTED`, `GAME_LINE` |
| `rho_teammate`, `rho_opponent` | num / null | measured residual correlations: NHL points 0.13 / 0.0, NBA props 0.0 / 0.0; null means untested |
| `needs_no_leg_gate` | bool | player prop on the NO side; the BP-87 gate and the standing order decide eligibility |
| `teammate_unit_tight85_count` | int / null | distinct players in the unit with TIGHT quotes and `p_use` ≥ 0.85 |
| `cla583_flags` | list | `S583_NHL_PTS2_NO_TIGHT`, `S583_NHL_TEAMMATE_STACK` (count ≥ 2, the leg TIGHT at 85c+), `S583_FOOTBALL_TEAMMATE_STACK_WATCH`. Flags never change `p_use` |

Ticket-level shadow fields (from `ticket_clean_p` in §8; not written for Dec 27 because no tickets were built):
- `p_indep` = ∏ `p_use`.
- `p_dep` = `p_indep` × (1 + Σ ρᵢⱼ·√(qᵢqⱼ/(pᵢpⱼ))) over same-game pairs with a measured ρ. The sign is negative for opposite-side pairs in one unit.
- `untested_pairs` counts same-game prop pairs with ρ = null.

For two NHL teammates at 87c, the pair factor is 1 + 0.13 × 0.13/0.87 = 1.019. **`p_dep` is unvalidated (§3.4): monitor only.**

Dec 27 demo (`shadow_cla583_summary_2026-12-27.json`, 1,883 rows, **ungraded**):

| Sport | Rows | Prop rows | Coupling classes | Units with 2+ tight 85c+ players | Most players in one unit | Flags | NO-gate rows |
|---|---|---|---|---|---|---|---|
| NBA | 1,549 | 1,476 | independent 1,476, line 73 | 25 | 7 | — | 744 |
| NHL | 141 | 109 | teammate scoring 109, line 32 | 13 | 6 | PTS2 NO tight 65, teammate stack 46 | 106 |
| NFL | 188 | 151 | same-team untested 151, line 37 | 14 | 5 | stack watch 52 | 0 |
| NCAAF | 5 | 0 | line 5 | 0 | 0 | — | 0 |

---

## 7. Multiple-testing ledger and promotion criteria

**Cells examined in this brief (about 140):**

| Test | Cells |
|---|---|
| T2 | 9 |
| T2b | 12 |
| T3 | 14 × 2 anchors |
| T4 | 46 strike cells |
| T4b | 11 |
| T5 | 3 |
| T6 | 12 |
| T7 / T7b | 7 |
| T8 / T8b | 14 |
| T9 | 2 |
| T10 | 6 |

The Bonferroni bar at 5% family-wise is |z| ≈ 3.4.

| Lead | Max z | Independent of earlier briefs? | Verdict |
|---|---|---|---|
| NHL teammate residual correlation 0.13 | 4.58 (tracker), 2.42 (placed) | No: confirms CLA-340 (teammates 0.05 on 2+ points, 0.21 for power-play pairs) on overlapping rows | **Exposure fact, not a probability rule.** Shadow cap proposal only |
| `S583_NHL_PTS2_NO_TIGHT` +2.5 pp | 2.28 | No: same rows as CLA-174 and CLA-545 | Shadow; replaces `S545_NHL_PTS_NO_TIGHT` |
| NCAAB total strike 175 +7.4 pp | 2.91 | Yes, but 1 of 20 total strikes; NCAAB excluded live | Noise; logged |
| NBA mid beats ask, walk-forward | 1.97 | Partly (CLA-453 −0.00066, z 2.4 on placed) | Incumbent rule; no promotion needed |

Record all versions (k1, k2, lead buckets, strike cells, pair splits) in the multiple-testing ledger. **0 promotions.**

**Promotion of any part requires all of:**
1. Blaine has seen it and said yes. Until then nothing touches live tickets, Dabble slips or live model code.
2. Forward evidence only, from the untouched holdout (Dec 27+ stays sealed until Blaine opens it), with **game-clustered t ≥ 3.0** against the incumbent (the mid for probability claims; independence for dependence claims).
3. Sample floors:
   - Probability claims: at least 1,000 legs and 40 games per sport.
   - Dependence claims: at least 40 games and 1,000 pairs.
   - Football: at least 20 games.
4. Paper tests on single contracts first. Exposure rules are replayed at ticket level: no increase in same-game or same-unit dollars per wave, and the multi-miss count per unit within the independence band ±2 SE once the cap is applied.
5. Standing rules unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no NCAAB on live tickets, Dabble exactly 16 legs, switch players rather than tighten a ceiling rung, no player NO ceiling traps, stakes in dollars.

**Kill criteria:**
- `S583_NHL_PTS2_NO_TIGHT`: drop after 40 new games if the gap vs mid has the opposite sign or |z| < 1.
- Teammate cap: drop if forward teammate ρ < 0.04, or if it is no larger than opponent ρ, over 40 games.

---

## 8. Prototype

**Python port:** `CLA-583_scripts/cla583_dependence_stage.py`, **not executed**.
- It provides `tag()` (row fields), `add_unit_counts()` (distinct players per unit, flags) and `ticket_clean_p()` (`p_indep`, `p_dep`, `untested_pairs`).
- Parity target: the jq output `shadow_cla583_2026-12-27.jsonl` (flag counts in the README).
- Known parity points:
  - Integer strikes print as `2` in both.
  - Non-numeric last segments give null in jq (`tonumber?`) and None in Python.
  - The team parse must use bound parameters (the jq filter-parameter trap is in the README).

**Forward monitor** (pseudocode; run per slate after Blaine unseals results):
```
for sport in [nba, nhl, nfl, ncaaf, mlb, ncaab]:
    rows = graded cla583 rows, quote_class in {TIGHT, WIDE_5_7C}
    # 1. width law, walk-forward (T2b): k_t = fitk(rows with date < t); log Brier(k_t) - Brier(mid), Brier(ask) - Brier(mid)
    # 2. lead buckets (T3): alarm if any bucket |gap vs mid| > 2 pp with |z| > 2 over trailing 300 legs (alarm only)
    # 3. flag cells: S583_NHL_PTS2_NO_TIGHT forward t vs mid
    # 4. dependence: one leg per player; residuals minus sport mean; pairs split by teammate_unit equality;
    #    corr, game-clustered z, both-miss ratio; football pairs split by position pair (QB-WR, RB-WR, ...)
    # 5. tickets: per wave, count tickets per teammate_unit; report multi-miss units vs independence
promote-eligible only when section 7 criteria 1-5 all hold
```

**Exposure rule (shadow pseudocode, for the pre-bet snapshot):**
```
for each candidate ticket T:
    units = group legs of T by teammate_unit where coupling_class == NHL_TEAMMATE_SCORING
    if any unit has > 1 leg: shadow_warn("S583_NHL_TEAMMATE_STACK", unit)   # proposal: keep 1, switch the other to a different team's player
for each wave W:
    reuse[unit] = number of tickets in W holding a leg from unit
    log max(reuse) and dollars per unit (stake in $)
```

---

## 9. Limitations

- **NHL tracker = points props only**, 99.7% NO. The NHL dependence result is about points NO ceilings, not lines or star floors.
- **Placed-leg replications overlap tracker rows** and CLA-340's extract, so the z values are not independent confirmations.
- **`lead` is the last-quote time**, not the placement time.
- **Football: 9–16 games**, and MLB has no quotes. Every football and MLB card is a mechanism prediction with a test plan, not a measurement.
- **The ticket-level `p_dep` correction is not validated** (§3.4 caveat), and the ticket counts share legs heavily, so the clean counts have no simple SE.
- **The Dec 27 shadow file is ungraded** (holdout lock).

## 10. Files

- Report: `research/claude_architect/reports/cla-583_cross_sport_transfer_follow_through_on_report_cla_545_cross.md`.
- `research/claude_architect/reports/CLA-583_scripts/`:
  - `README.md`: programs and check values.
  - Width law: `t2_loso_width_law.json`, `t2b_chrono_width_law.json`.
  - Lead time: `t3_lead_time_by_sport.json`.
  - NHL strike split: `t4_no_by_strike.json`, `t4b_nhl_pts2_no_stability.json`, `t5_nhl_poisson_ladder.json`.
  - Dependence: `t6_design_effect_tracker.json`, `t7_same_game_pairs.json`, `t7b_pairs_team_split.json`, `t10_placed_teammate_pairs_by_sport.json`.
  - Tickets: `t8_ticket_mix_calibration.json`, `t8b_placed_by_sport_ticket_weighted.json`, `t9_placed_nhl_teammate_units.json`.
  - Shadow stage: `shadow_cla583_2026-12-27.jsonl`, `shadow_cla583_summary_2026-12-27.json`, `cla583_dependence_stage.py` (not executed).
