# CLA-545 — Cross-sport transfer: "By series, Dec 26 (tight liquidity)"

Claude Architect, Worker 5. Written 2026-12-28, 1:30–2:05 AM PT. Research only: no bets, no RFQs, no production edits, no SQLite, and no Dec 27+ results opened. Every number below came from inline `jq` runs on sibling extracts. `python3` was refused, so the Python in §8 has **not been executed**. Programs, outputs and check values: `research/claude_architect/reports/CLA-545_scripts/README.md`.

Personas: **Devon** built the transfer tests and the shadow stage. **Maya** audited them (clustering, multiple testing, overlap with earlier leads). **Sora** checked for an inverse or mirror effect in each sport.

---

## 0. Bottom line

1. **The idea transfers as a quote-quality rule, not as a series selector.** In every sport with graded quotes, a tight quote's mid is the calibrated leg probability, and the ask runs about half the width too high:
   - NBA tight: 9,564 legs in 117 games hit 87.72% against an 87.73c mid; the ask was 88.57c (gap −0.85 pp, game-clustered z −2.21).
   - NCAAB tight: 8,102 legs in 697 games hit 89.67% against an 89.59c mid; the ask was 90.68c (gap −1.01 pp, z −2.08).
   - NHL tight (points props only): 1,589 legs hit 89.18% against an 87.35c mid (+1.83 pp, z 1.76).
   - MLB 2026 (aggregate only): on spreads of 4c or less the mid was never beaten. Model minus mid Brier ran +0.0001 to +0.0007 over 1,164–1,900 rungs per series.
2. **Series identity carries no information in any sport.** Walk-forward offsets fit on earlier dates (by sport, by side × band, by series × side) tied or lost to the plain mid in NBA, NCAAB and NHL. None is better than the mid at |z| ≥ 1.3. The NBA sport-level offset is *worse* (z +2.19).
3. **The width effect transfers, but not quite as stated.** Across the whole board the mid stays calibrated through 7c of width in NBA and NCAAB. Only the ask's error grows with width: about −0.8 pp at 1c, −2.0 to −2.5 pp at 5–7c, and −4 to −6 pp at 8c+. On *placed* legs, wide standard NBA legs miss even the mid (−9.5 pp, z −2.34), which points to the picker selecting them on model edge. Empty books are broken in every sport (35–72% hit against 90–96c asks).
4. **Football (NFL, NCAAF) cannot be judged on this data.** Graded quotes cover 1 NFL game and 4 NCAAF bowls on Dec 26, plus 6–7 NFL games of placed legs. Nested ladder rungs fail together, so the effective sample is the number of games. NFL Protected YES tight legs went 23 of 30 (76.7%) against an 89.4c ask, but those 30 legs came from only 7 games (z −1.53). That is a watch item, not a rule.
5. **No promotions.** Three shadow leads remain and all of them overlap earlier leads: NHL KXNHLPTS NO tight (+1.8 pp vs mid, same lead as CLA-174), NBA tail-total NO tight on placed legs (+6.6 pp, z 2.10, same family as CLA-298), and NCAAB 95–98c tight (+1.0/+1.8 pp, excluded from live tickets). None reaches forward t ≥ 3.0, and about 110 cells were examined.

**What to do with it (shadow only, pending Blaine's yes):** in all six sports, use `p_use = mid` for TIGHT and WIDE_5_7C quotes and `min(model, mid)` for 8c+ quotes. Block empty or one-sided books. Rank by mid, never by ask. In football, cluster on the game and allow one rung per ladder. The stage is `CLA-545_scripts/xsport_stage.jq`, and its Dec 27 shadow output, which is ungraded, is `shadow_cla545_2026-12-27.jsonl`.

---

## 1. The idea being transferred

GB-145's table "By series, Dec 26 (tight liquidity)" (`research/discovery/all_sport_booster_universe.md` §2) counts market sides with an ask of 80–98c, a displayed size of at least 5 and a spread of 5c or less, per series. The earlier briefs on this topic turned it into four claims, all measured on NBA + NHL:

| Claim | Source brief | Status before this brief |
|---|---|---|
| C1. Tight-quote mid is the calibrated leg probability; ask is ~1c rich | CLA-174, CLA-264 | NBA+NHL pooled: 87.9% vs 87.7c mid (11,153 legs) |
| C2. Wide quotes miss vs ask; cliff at 8c+; empty books fail | CLA-174, CLA-453 | NBA+NHL pooled |
| C3. Series-level (and side) corrections do not beat the mid | CLA-174, CLA-359 | NBA+NHL pooled, 7 of 8 series |
| C4. Tight gate + mid rank helps selection (one-per-game, 16-leg) | CLA-264, CLA-303 | Mostly withdrawn at one build time (CLA-303) |

This brief tests each claim **per sport** across the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB), separately, and asks what each one means for winning a leg.

Quote classes are the CLA-264 classifier, unchanged:

- `NO_BID`: no two-sided quote.
- `OUT_OF_BAND`: ask below 80c or above 98c.
- `EMPTY_BOOK`: bid below 30c.
- `WIDE_BID_BACKED`: width of 8c or more.
- `WIDE_5_7C`: width of 5–7c.
- `TIGHT`: everything else, meaning width of 4c or less, bid of at least 30c and ask of 80–98c.

---

## 2. Data per sport

| Sport | Graded quote source used | Legs / games | Window | Tier |
|---|---|---|---|---|
| NBA | tracker panel `CLA-264 panel_cls` (props: PTS, REB, AST, 3PT) + placed legs `CLA-453 legs453` (props, PROT, totals, spreads) | 15,313 tracker / 117 games; 3,097 unique placed | Dec 3–26 | A |
| NCAAB | tracker panel (GAME, SPREAD, TOTAL) + placed legs | 14,626 / 697 games; 1,162 placed | Dec 3–23 | A (research only; live-excluded) |
| NHL | tracker panel (KXNHLPTS only) + placed legs (props, totals, spreads) | 2,429 / 110 games; 2,018 placed | Dec 3–26 | A for points props, B for lines |
| NFL | placed legs only (6–7 games with quotes) + one Dec 26 ladder snapshot (WAS@MIN) | 857 placed (301 tight); 144 ladder sides / 1 game | Dec 6–26 | B |
| NCAAF | Dec 26 ladder snapshot, 4 bowls in the graded pre-game set | 698 sides / 4–5 games | Dec 26 | C |
| MLB | `research/mlb_specialist/backtests/REPORT.md` 2026 Kalshi summary (candle folders empty on disk) | 1,164–2,462 rungs per series | 2026 season | D (aggregate only) |

Gaps:

- No NHL game-line bids appear in the tracker.
- No NFL or NCAAF tracker exists.
- Kalshi MLB is out of season and absent from the combo collections (GB-145 §1).
- Dec 27+ NFL and NCAAF quote snapshots exist (`data/raw/weekend_football/20261226T1820`, the CLA-224 `rec_quotes.jsonl` and `td_quotes.jsonl` extracts), but their games are sealed by the holdout lock.

---

## 3. Results

### 3.1 C1/C2: class calibration by sport (tracker panel)

`p1_class_by_sport_tracker.json`. Gap = hit − anchor (pp). z values are game-clustered.

| Sport | Class | n | Games | Hit | Ask | Gap vs ask (z) | Mid | Gap vs mid (z) | Brier ask / mid |
|---|---|---|---|---|---|---|---|---|---|
| NBA | TIGHT | 9,564 | 117 | 87.72 | 88.57 | −0.85 (−2.21) | 87.73 | −0.00 (−0.01) | 0.1049 / 0.1049 |
| NBA | WIDE 5–7c | 313 | 70 | 87.22 | 89.68 | −2.46 (−1.36) | 86.89 | +0.33 (0.18) | 0.1104 / 0.1099 |
| NBA | WIDE 8c+ | 129 | 42 | 82.95 | 89.28 | −6.33 (−2.32) | 80.11 | +2.83 (1.12) | 0.1399 / 0.1327 |
| NBA | EMPTY_BOOK | 79 | 16 | 35.44 | 92.29 | −56.9 (−9.4) | 50.58 | −15.1 (−2.63) | 0.542 / 0.235 |
| NCAAB | TIGHT | 8,102 | 697 | 89.67 | 90.68 | −1.01 (−2.08) | 89.59 | +0.08 (0.17) | 0.0900 / 0.0899 |
| NCAAB | WIDE 5–7c | 911 | 329 | 89.79 | 91.84 | −2.04 (−1.33) | 89.01 | +0.78 (0.51) | 0.0909 / 0.0906 |
| NCAAB | WIDE 8c+ | 371 | 100 | 87.87 | 92.02 | −4.15 (−1.74) | 83.94 | +3.93 (1.59) | 0.1068 / 0.1076 |
| NCAAB | EMPTY_BOOK | 18 | 9 | 72.22 | 90.61 | −18.4 | 53.36 | +18.9 | 0.243 / 0.242 |
| NHL | TIGHT | 1,589 | 110 | 89.18 | 88.21 | +0.96 (0.93) | 87.35 | +1.83 (1.76) | 0.0963 / 0.0965 |
| NHL | WIDE 5–7c | 17 | 9 | 94.12 | 92.29 | +1.8 | 89.56 | +4.6 | — |
| NHL | WIDE 8c+ | 12 | 11 | 58.33 | 90.83 | −32.5 (−2.38) | 77.04 | −18.7 (−1.43) | 0.371 / 0.287 |
| NHL | EMPTY_BOOK | 17 | 6 | 52.94 | 96.41 | −43.5 | 50.00 | +2.9 | 0.434 / 0.246 |

How to read it:

- **C1 transfers to NCAAB exactly.** Tight NCAAB legs sit on the mid, and the ask is 1.0 pp rich, as it is in NBA.
- **In NHL the mid runs low.** The NHL tracker covers points props only, 99.7% of them NO, so this is the KXNHLPTS NO cell CLA-174 already flagged (§3.4).
- **C2 transfers in both directions.** Wide 8c+ quotes lose 4–6 pp against the ask in NBA and NCAAB, but the *mid* then runs **3–4 pp low**. The bid on a wide two-sided quote is stale or defensive, so the mid sits too far below the true price. Below 8c, the mid stays calibrated.
- **The mirror case (Sora):** a wide quote is not a sign that a leg will miss. It only means the ask overstates the probability.
- **Empty books fail against the ask everywhere** (35%, 72% and 53% hit against 90–96c asks). Their "mid" is meaningless.

### 3.2 Width gradient (bid ≥ 30c, in band)

`p3_width_gradient_by_sport.json`. Gap vs mid / gap vs ask, in pp. n is in brackets.

| Width | NBA | NCAAB | NHL |
|---|---|---|---|
| 1c | −0.29 / −0.79 [5,068] | +0.09 / −0.41 [2,227] | +1.63 / +1.13 [764] |
| 2c | +0.39 / −0.61 [2,893] | −0.37 / −1.37 [3,080] | +2.74 / +1.74 [545] |
| 3–4c | +0.19 / −1.44 [1,603] | +0.58 / −1.09 [2,795] | +0.59 / −1.00 [280] |
| 5–7c | +0.33 / −2.46 [313] | +0.78 / −2.04 [911] | +4.56 / +1.82 [17] |
| 8c+ | +2.83 / −6.33 [129] | +3.93 / −4.15 [371] | −18.7 / −32.5 [12] |

In NBA and NCAAB the mid's error stays flat from 1c to 7c. That means a 4c cap versus a 5c cap does not matter for calibration, only for price: the ask costs about half the width. The 8c+ row is where the anchors stop agreeing. NHL has too few wide quotes (29 legs) to estimate any width gradient.

### 3.3 Tight reliability by band and side

`p2_tight_band_side_by_sport.json`. Gap vs mid in pp (game-clustered z).

| Sport | Side | 80–85c | 85–90c | 90–95c | 95–98c |
|---|---|---|---|---|---|
| NBA | NO | −1.71 (−1.62) [1,820] | +0.70 (1.04) [1,933] | +0.28 (0.44) [1,883] | −0.14 (−0.19) [746] |
| NBA | YES | −0.72 (−0.63) [1,222] | **+1.97 (2.02)** [1,077] | +0.09 (0.09) [793] | −0.41 (−0.19) [90] |
| NCAAB | NO | +1.49 (1.22) [967] | +0.23 (0.22) [1,323] | −0.43 (−0.55) [1,705] | +0.95 (1.96) [1,201] |
| NCAAB | YES | −0.85 (−0.55) [739] | −1.60 (−1.07) [710] | −0.35 (−0.33) [1,076] | **+1.76 (2.39)** [381] |
| NHL | NO | **+4.78 (2.46)** [499] | −0.06 (−0.04) [549] | +0.84 (0.64) [505] | +1.23 (0.38) [31] |

The targets of 85%+ and 90%+ legs are met at the mid in every sport. Tight legs priced 90–95c hit 92.5% (NBA NO), 92.1% (NBA YES), 91.9% (NCAAB, both sides) and 92.9% (NHL NO). Three of 22 cells reach |z| > 2, against about one expected by chance at 5%. None reaches the z ≈ 3.3 Bonferroni bar for about 110 cells (§7), and none repeats in the walk-forward (§3.5).

### 3.4 Series × side, and split halves (tight only)

`p7_series_halves.json`.

- **NBA:** every series × side cell is within ±2 pp of the mid. The largest is KXNBA3PT YES at +1.84 (z 1.43, 687 legs). The first half (before Dec 15) ran −0.66 pp and the second half +0.49 pp.
- **NCAAB:** SPREAD YES +1.84 (z 1.24), TOTAL NO +1.29 (1.11), TOTAL YES −1.03 (−0.87), SPREAD NO −0.16, GAME YES −0.40. The halves ran +0.33 and −0.30.
- **NHL:** the whole panel is KXNHLPTS NO (1,584 legs), at +1.78 (z 1.70). The halves ran +1.16 (z 0.90, 1,116 legs) and +3.39 (z 2.03, 473 legs). The sign is the same in both halves, which is the one stable cell, but it is the same lead CLA-174 reported (+1.8, z 1.9) on overlapping rows. It is not new evidence.

### 3.5 C3: walk-forward offsets by sport

`p6_wf_rows.jsonl`, `p6_wf_summary.json`. TIGHT legs; each test date uses only earlier dates. Offsets are shrunk by n/(n+300). Values are the Brier difference (variant minus mid), with game-clustered SE; negative means the variant is better.

| Sport | Test legs / dates | Ask | Sport offset | Side × band offset | Series × side offset | Days the sport offset beat the mid |
|---|---|---|---|---|---|---|
| NBA | 8,028 / 13 | +0.000080 (z 0.98) | +0.000059 (z **+2.19**) | +0.000012 (0.12) | +0.000094 (1.85) | 4 of 13 |
| NCAAB | 5,833 / 15 | +0.000100 (0.74) | +0.000030 (1.40) | +0.000122 (1.12) | +0.000217 (1.17) | 8 of 15 |
| NHL | 1,055 / 10 | −0.000292 (−1.38) | −0.000282 (−1.21) | −0.000125 (−0.26) | −0.000264 (−1.18) | 6 of 10 |

C3 transfers. No sport-, band- or series-level correction beats the mid out of sample. In NBA, correcting the mid makes Brier *worse*. NHL leans the other way (both the ask and the offset beat the mid by about 0.0003), which matches §3.4, but at z −1.2 it is far from the 3.0 bar.

### 3.6 Placed legs: does the class rule hold where we actually bet?

`p4_placed_class_by_sport.json`, `p10_placed_family_by_sport.json`. Unique placed contract × side, Dec 3–26, quoted at placement. Gap in pp (game-clustered z).

| Sport | Type | Class | n / games | Hit | Ask | Gap vs ask | Mid | Gap vs mid |
|---|---|---|---|---|---|---|---|---|
| NBA | PROT YES | TIGHT | 256 / 36 | 86.72 | 89.70 | −2.98 (−1.51) | 88.12 | −1.40 (−0.72) |
| NBA | PROT YES | WIDE 5–7c | 266 / 34 | 86.09 | 89.27 | −3.18 (−1.40) | 86.50 | −0.41 (−0.18) |
| NBA | PROT YES | WIDE 8c+ | 55 / 18 | 74.55 | 88.93 | −14.4 (−2.49) | 84.38 | −9.8 (−1.70) |
| NBA | standard | TIGHT | 2,069 / 94 | 89.56 | 89.12 | +0.44 (0.61) | 88.29 | +1.27 (1.76) |
| NBA | standard | WIDE 5–7c | 113 / 31 | 76.11 | 88.46 | −12.35 (**−3.04**) | 85.58 | −9.47 (−2.34) |
| NBA | standard | WIDE 8c+ | 47 / 17 | 80.85 | 86.26 | −5.40 (−1.08) | 81.20 | −0.35 (−0.07) |
| NCAAB | standard | TIGHT | 366 / 149 | 85.25 | 89.03 | −3.78 (−1.71) | 88.06 | −2.81 (−1.27) |
| NFL | PROT YES | TIGHT | 30 / 7 | 76.67 | 89.43 | −12.77 (−1.53) | 87.90 | −11.23 (−1.33) |
| NFL | PROT YES | WIDE 5–7c | 19 / 5 | 68.42 | 85.58 | −17.2 (−1.11) | 82.68 | −14.3 |
| NFL | standard | TIGHT | 137 / 6 | 87.59 | 87.85 | −0.26 (−0.09) | 87.06 | +0.53 (0.19) |
| NHL | standard | TIGHT | 549 / 62 | 90.16 | 88.35 | +1.82 (1.09) | 87.53 | +2.63 (1.57) |
| NHL | standard | WIDE (5c+) | 22 / 13 | 77.3 | 87.9 | — | 83.6 | — |

By leg family, tight placed legs only (P10, cells of at least 20 legs):

| Sport | Family | n / games | Hit | Mid | Gap vs mid (z) |
|---|---|---|---|---|---|
| NBA | Tail-total NO | 76 / 31 | 92.11 | 85.46 | **+6.64 (2.10)** |
| NBA | Prop ceiling NO | 1,322 / 93 | 90.62 | 88.98 | +1.64 (1.80) |
| NBA | Standard prop YES | 517 / 77 | 88.20 | 87.87 | +0.34 (0.22) |
| NBA | Alt-spread NO | 87 / 34 | 82.76 | 85.17 | −2.41 (−0.53) |
| NBA | Total floor YES | 53 / 20 | 83.02 | 85.92 | −2.91 (−0.34) |
| NHL | Prop ceiling NO | 495 / 57 | 90.51 | 87.68 | +2.83 (1.62) |
| NHL | Alt-spread NO | 22 / 19 | 72.73 | 85.84 | −13.1 (−1.31) |
| NCAAB | Total floor YES | 112 / 74 | 80.36 | 87.50 | −7.15 (−1.31) |
| NCAAB | Tail-total NO | 56 / 42 | 85.71 | 88.69 | −2.97 (−0.52) |
| NFL | Prop ceiling NO | 97 / 6 | 88.66 | 87.80 | +0.86 (0.56) |

Maya's notes:

- (a) **Wide standard NBA legs that were actually placed miss the mid as well** (−9.5 pp), while the same class across the universe sits on the mid (§3.1). The difference is selection. The picker took wide legs where its model was above the market, and CLA-453 found that model-over-mid legs hit 77.6%. So the live rule should be "a wide quote means you must not trust your own model", not "a wide quote means a lower probability".
- (b) Within Protected YES, width hardly matters below 8c (−1.4 against −0.4 vs mid), which agrees with CLA-453. The price band is the signal: CLA-359's "*PROT YES under 96c" rule.
- (c) The NBA tail-total NO cell (+6.6, z 2.10) is the same family as the CLA-298 lead (z 1.9) and the post-mortem sub-index lead "tail-total NO 85c+". It is the same placements, so it does not add independent evidence.
- (d) The NFL Protected YES tight cell (−11 pp) rests on 7 games. A 23-of-30 record at 88c has a binomial tail of about 0.04 if legs were independent, but the legs cluster within games.

### 3.7 Football ladders (Dec 26 snapshot, 10:20 AM PT)

`p5_football_ladder_class.json`:

- NCAAF tight: 114 sides in 4 pre-game bowls (50 spread, 36 team-total, 28 total sides) hit 76.3% against an 88.1c mid (−11.7 pp, z −1.28).
- NFL tight: 31 sides, all in WAS@MIN, hit 71.0% against a 90.0c mid. With one game there is no usable SE.
- CLA-264's one-per-game reductions: one side per game went 4 of 5, one per game and family 13 of 15, and mid 95c+ went 15 of 15.

The lesson that transfers is a dependence lesson rather than a calibration one. A ladder fails as a single block: Illinois won as an underdog and ten NO spread rungs missed together. The football test has to be run on games, not on rungs.

### 3.8 C4: selection replay per sport (Dabble-style 16 legs)

`p9_dabble16_replay.json`. Each slate: rank, cap legs per game, one leg per entity, keep slates that fill exactly 16 legs.

| Pool | Slips | Legs hit (tight + mid rank) | Clean slips | Expected clean (product of mids) | Legs hit (any class, ask rank) | Clean | Expected |
|---|---|---|---|---|---|---|---|
| NBA (4 per game) | 11 | 165 / 176 | 4 | 6.58 | 165 / 176 | 3 | 5.78 |
| NHL (4 per game) | 14 | 209 / 224 | 5 | 4.56 | 207 / 224 | 5 | 4.27 |
| NCAAB (1 per game) | 13 / 14 | 205 / 208 | 10 | 8.00 | 219 / 224 | 10 | 7.57 |
| NBA + NHL (3 per game) | 15 | 228 / 240 | 7 | 8.19 | 224 / 240 | 4 | 7.26 |

The tight gate plus mid ranking adds 0 to 4 leg hits per 240 legs and 0 to 3 clean slips. That is directionally right and not significant, consistent with CLA-303's withdrawal of the CLA-264 claim. The NBA slips ran below expectation (4 clean against 6.6 expected), and the mid-ranked NBA list averaged a 96.8c mid. That is the same pattern as CLA-264's "16-leg lists hit 94.5% at a 96.2c mid": correlated misses on big slates, not a calibration failure.

Dabble slips stay at exactly 16 legs, and Dabble prices are not Kalshi prices. The transfer to Dabble is only this: use the tight Kalshi mid as the reference probability for each Dabble leg, and do not count a leg without a tight or 5–7c Kalshi twin as 90%+.

### 3.9 Supply per slate (tight, pre-game tracker)

`p8_supply_by_sport.json`.

| Sport | Slates | Tight legs at mid ≥ 85 / ≥ 90 / ≥ 95 per slate | Games per slate | Entities at ≥ 90 per slate (min) |
|---|---|---|---|---|
| NBA | 18 | 362 / 195 / 46 | 6.5 | 79 (13) |
| NCAAB | 20 | 320 / 218 / 79 | 34.9 | 218 (3) |
| NHL (points props only) | 15 | 72 / 36 / 2.1 | 7.3 | 36 (9) |
| NFL / NCAAF | GB-145 Dec 26: 253 / 65 sides at 80%+ (1 game / 2 bowls), mostly in play at the pull | — | — | — |

Supply is not the constraint at 85–90c in NBA or NCAAB. It is tight in NHL, where only points NO legs are tracked; NHL totals, spreads and goals have no tracker bids. CLA-453 already showed that tight 93c+ legs, one per player and at most three per game, fund only about 2.8x per slate. That holds across sports: large multipliers force 80–90c and Protected <96c filler, whatever the sport.

### 3.10 MLB (aggregate only)

From `research/mlb_specialist/backtests/REPORT.md` (2026 Kalshi, last pre-game hourly candle):

- **Batter props, tight spreads (≤ 4c):** model minus mid Brier was +0.0001 for hits (1,542 rungs), +0.0002 for total bases (1,216), +0.0005 for HR (1,900) and +0.0007 for H+R+RBI (1,164). The mid is unbeaten.
- **All spreads:** the model beats the mid by up to −0.0026 (H+R+RBI, average spread 6.5c, SE 0.0012). That advantage "vanishes on tight-spread markets". This is the same structure as §3.1: a wide mid is noisy, and a tight mid is the price to beat.
- **K ladders:** the ask ran slightly high (0.81 → 0.79 hit, 0.93 → 0.92). Pre-game Brier was 0.1598 for the mid against 0.162 for the model (2,462 rungs).
- **Depth:** only about 1 in 5 batter rungs had a two-sided quote 3–6 h before first pitch.

So MLB supports C1 and C2 at aggregate level. The cell-level and walk-forward tests in §3.5 cannot be rerun, because the candle parquet folders (`research/mlb_specialist/data/kalshi/candles2/*`) are empty on disk.

---

## 4. Per-sport transfer cards

Each card gives the analog, data, expected effect on leg hit probability, and a test plan. "Expected effect" is the change in the probability we *assign* to a leg, which is what decides whether we take the winning side.

### NBA
- **Analog:** the original (props, `*PROT` floors, totals, spreads, 1H/1Q).
- **Data:** tier A (§2).
- **Effect:** using the mid instead of the ask removes about 0.85 pp of overconfidence per tight leg, about 2.5 pp per 5–7c leg and about 6 pp per 8c+ leg. On a 10-leg ticket of tight 90c legs, the ask-implied clean probability is 0.90^10 = 34.9%, against 0.891^10 = 31.5% at the mid. For `*PROT` floors, the twin standard mid is the probability (CLA-303), and the price band (under 96c) matters more than the width.
- **Test plan:** forward replay of §3.1/§3.5 on Dec 27+ once unsealed. Gate: tight hit − mid within ±1.5 pp at game-clustered |z| < 2, and ask − mid Brier > 0.

### NCAAB (research only; excluded from live Kalshi tickets)
- **Analog:** game lines (GAME, SPREAD, TOTAL).
- **Data:** tier A.
- **Effect:** the same as NBA (ask about 1.0 pp rich). The top band (95–98c) runs about 1–2 pp *above* the mid, but this does not survive multiple testing.
- **Test plan:** shadow-track `S545_NCAAB_TOP_BAND`. It is not usable live under the standing rule, so its only value is calibration evidence for other sports' extreme tails.

### NHL
- **Analog:** KXNHLPTS NO (tracked). Totals, spreads, team totals and goals have no tracked bids.
- **Data:** A for points props, B for lines.
- **Effect:** the tight points-NO mid runs about 1.8 pp low (both halves positive), so the *ask* is the better anchor here (walk-forward −0.0003). This is the one sport where `p = mid` is slightly pessimistic. It is safe in the direction that matters (no false 90%+ legs) and costs a little ranking.
- **Test plan:** add NHL totals and spreads quotes to the tracker or as-of snapshots, then repeat §3.1 per family. Forward gate for `S545_NHL_PTS_NO_TIGHT`: at least 1,000 new legs over at least 40 new games, gap vs mid ≥ +1.5 pp with forward t ≥ 3.0 against the mid. The NHL NO Over 9.5 booster rests on its own base rate (92.3–92.9%, CLA-174), not on this rule.

### NFL
- **Analog:** `*PROT` floors (REC, RECYDS, RSHYDS, PASSYDS, TD), prop NO ceilings, ladder totals, spreads and team totals.
- **Data:** tier B (6–7 games of quoted placements, plus one Dec 26 snapshot game).
- **Effect:** unknown. Standard tight NFL legs sat on the ask and mid (137 legs). Protected YES tight legs ran −11 pp on 7 games, which is a watch item.
- **Test plan:**
  1. When Blaine unseals Dec 27–28, grade the CLA-224 `rec_quotes.jsonl` (2,210 REC/RECYDS quotes with both sides), `td_quotes.jsonl` and the 580-rung rushing ladder `kx16.jsonl` from snapshot `20261226T1820` against `nfl_week_2026.csv`.
  2. Classify with `xsport_stage.jq` and cluster on the game.
  3. Pass condition: tight Protected YES hit − twin mid within ±3 pp over at least 12 games.
  4. Until then, `S545_NFL_PROT_FLOOR_WATCH` stays a flag only. The CLA-359 Protected <96c rule already covers most of these legs.

### NCAAF
- **Analog:** bowl ladders (spread, total, team total).
- **Data:** tier C (4 graded bowls).
- **Effect:** not measurable. Nested rungs make the effective sample four games.
- **Test plan:**
  1. Snapshot every bowl ladder 3 h and 30 min before kickoff, from the prewarm pool with `start_source` checked (CLA-303's +3 h trap).
  2. Keep one rung per ladder: the safest rung, ordered by mid or strike, never by a haircut price.
  3. Judge on at least 20 bowls once unsealed. The test is one-per-game hit against the mid.

### MLB
- **Analog:** K and outs ladders, plus batter H/TB/HR/HRR.
- **Data:** tier D.
- **Effect:** the tight mid is the price to beat (§3.10). Expect the same "ask ≈ +1–2c" premium.
- **Test plan:** for 2027, re-pull candles (`scripts/pull_kalshi_candles2.py`) for the first 30 days of the season. Run §3.1–3.5 with game clustering on the player-game. Check whether Kalshi adds MLB to the combo collections before building any booster logic.

---

## 5. Impact on each leg type (priority list from the brief)

| Leg type | What transfers | Action (shadow) |
|---|---|---|
| Protected star floors (`*PROT` YES) | Width is not the signal; price band is. The twin standard mid is the probability (NBA). NFL is unproven | Keep `*PROT` on every YES prop. `p_use` = twin mid. The CLA-359 <96c flag stays as shadow. Watch NFL |
| Right-tail breakouts | Not covered by tight-quote data: deep YES rungs are mostly out of band | No change |
| Independent extreme tail-total / spread boosters | Tight mid is calibrated where it is measured (NCAAB lines, NBA placed). NBA tail-total NO runs above the mid (same family as CLA-298) | Booster p = mid. Football boosters one rung per ladder per game. No new booster rule |
| Dabble 16-leg accuracy | Tight mid ranking adds +0–4 hits per 240 legs | Use the Kalshi tight mid as the Dabble reference p. Keep exactly 16 legs |
| Combo multiplier efficiency | The ask premium (1.0–1.4c tight, 2–3c wide) is paid on every leg | Prefer tight legs for equal mid: about 1c of multiplier per leg. Do not drop to a tighter ceiling rung when a safer rung is capped; switch players |
| Pre-bet / post-mortem audit | Class, width and `p_anchor` per leg make wide-leg model overrides visible | Add the §6 fields to the pre-bet snapshot and post-mortem joins (shadow only) |

---

## 6. Shadow-output schema: `cla545.xsport_quote_quality.v1`

One row per candidate leg (contract × side). Produced by `CLA-545_scripts/xsport_stage.jq` from any CLA-264/CLA-303 row.

| Field | Type | Definition |
|---|---|---|
| `schema`, `rule_version` | str | `cla545.xsport_quote_quality.v1`, `cla545-v1` |
| `ticker`, `side`, `sport`, `series`, `family` | str | from the quote row |
| `game_key`, `ladder_key`, `rung_rank` | str / int | cluster keys; `rung_rank` = rank by mid within the ladder (1 = safest) |
| `ask`, `bid`, `width_c`, `mid`, `model_p` | num | own-side quote in dollars; width = round((ask − bid)×100) |
| `quote_class` | enum | CLA-264 classes (§1) |
| `data_tier` | enum | `A_TRACKED` (NBA), `A_RESEARCH_ONLY` (NCAAB), `A_PROPS_ONLY` (NHL), `B_PLACED_ONLY` (NFL), `C_FEW_GAMES` (NCAAF), `D_AGGREGATE_ONLY` (MLB) |
| `p_anchor`, `p_use` | num / null | mid for TIGHT and WIDE_5_7C; min(model_p, mid) for WIDE_BID_BACKED; null otherwise |
| `p_source` | enum | `mid`, `min_model_mid`, `none` |
| `ask_premium_c` | num | (ask − mid) × 100, one decimal |
| `blocks` | list | `empty_or_one_sided_book`, `width_8c_plus`, `ask_out_of_band`, `ncaab_live_excluded`, `football_nested_rung` (NFL or NCAAF line with `rung_rank` > 1) |
| `shadow_flags` | list | `S545_NHL_PTS_NO_TIGHT`, `S545_NBA_TAIL_TOTAL_NO` (tight, mid ≥ 0.85), `S545_NCAAB_TOP_BAND` (tight, mid ≥ 0.95), `S545_NFL_PROT_FLOOR_WATCH` (NFL `*PROT` YES). Flags never change `p_use` |

Dec 27 demo (`shadow_cla545_summary_2026-12-27.json`, 1,883 rows, quotes to 8:05–8:15 AM PT, **ungraded**):

| Sport | Rows | TIGHT | `p_anchor` set | `p_anchor` ≥ 0.90 | Mean tight ask premium | Blocks | Flags |
|---|---|---|---|---|---|---|---|
| NBA | 1,549 | 1,066 | 1,126 | 427 | 0.99c | out of band 423, 8c+ 1 | tail-total NO 2 |
| NHL | 141 | 102 | 118 | 35 | 1.32c | out of band 23, 8c+ 1 | NHL points NO 77 |
| NFL | 188 | 113 | 180 | 41 | 1.44c | nested rung 10, 8c+ 8, out of band 8 | PROT watch 151 |
| NCAAF | 5 | 4 | 4 | 3 | 1.13c | nested rung 1, out of band 1 | — |

The premiums sit where the panel predicts: about 1c in NBA, and 1.3–1.4c in NHL and NFL, which have wider books. Grading these rows waits for Blaine to unseal Dec 27+.

---

## 7. Promotion criteria and multiple-testing ledger

**Ledger for this brief:** about 110 cells examined:

- P1: 12 cells × 2 anchors.
- P2: 22 cells.
- P3: 15 cells × 2 anchors.
- P4: 17 cells.
- P5: 4 cells.
- P6: 12 variants.
- P7: 16 cells.
- P9: 8 variants.
- P10: 18 cells.

At a 5% family-wise rate, the Bonferroni bar is |z| ≈ 3.3. The largest |z| against the mid in a non-degenerate cell was 2.46 (NHL 80–85c NO), so there are **0 promotions**. Record all three `S545_*` leads as versions in the multiple-testing ledger. They are not independent of CLA-174 (NHL points NO) or CLA-298 (tail-total NO).

**Promotion of any part of this brief requires all of the following:**
1. **Blaine has seen it and said yes.** Until then nothing touches live tickets, Dabble slips or live model code.
2. **Forward evidence only:** slates after the rule's freeze date, from the untouched holdout (Dec 27+ stays sealed until Blaine opens it), with game-clustered **t ≥ 3.0** against the incumbent anchor (the mid).
3. **Sample floors:** at least 1,000 legs and 40 games per sport for calibration claims, and at least 20 games for football ladder claims.
4. **Paper-tested on single contracts first** (no combo exposure), with a ticket-level replay showing no rise in same-game exposure.
5. **Standing rules unchanged:** Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no NCAAB on live tickets, Dabble exactly 16 legs, switch players rather than tighten a ceiling rung, and stakes in dollars.

**Kill criteria for the shadow flags:** drop a flag if, after 40 new games, its gap against the mid has the opposite sign or |z| < 1.

---

## 8. Prototype (Python port of the jq stage — **not executed**; `python3` refused)

```python
"""cla545 cross-sport quote-quality tagger. Port of CLA-545_scripts/xsport_stage.jq.
Not executed (python3 refused in this runner). Parity test: run on
CLA-303_scripts/shadow_series_tight_v2_2026-12-27.jsonl and compare with
CLA-545_scripts/shadow_cla545_2026-12-27.jsonl field by field."""
import json, sys

TIER = {"nba": "A_TRACKED", "ncaab": "A_RESEARCH_ONLY", "nhl": "A_PROPS_ONLY",
        "nfl": "B_PLACED_ONLY", "ncaaf": "C_FEW_GAMES", "mlb": "D_AGGREGATE_ONLY"}
LINE_WORDS = ("TOTAL", "SPREAD", "GAME", "WINMARGIN")

def tag(r):
    qc = r.get("quote_class") or "UNCLASSIFIED"
    mid, ask, sport, series = r.get("mid"), r.get("ask"), r.get("sport"), r.get("series") or ""
    if qc in ("TIGHT", "WIDE_5_7C"):
        pa = mid
    elif qc == "WIDE_BID_BACKED":
        mp = r.get("model_p")
        pa = min(mp if mp is not None else mid, mid)
    else:
        pa = None
    is_fb = sport in ("nfl", "ncaaf")
    is_line = any(w in series for w in LINE_WORDS)
    blocks = []
    if qc in ("EMPTY_BOOK", "NO_BID"): blocks.append("empty_or_one_sided_book")
    if qc == "WIDE_BID_BACKED": blocks.append("width_8c_plus")
    if qc == "OUT_OF_BAND": blocks.append("ask_out_of_band")
    if sport == "ncaab": blocks.append("ncaab_live_excluded")
    if is_fb and is_line and (r.get("rung_rank") or 1) > 1: blocks.append("football_nested_rung")
    flags = []
    m = mid or 0
    if sport == "nhl" and series == "KXNHLPTS" and r.get("side") == "no" and qc == "TIGHT":
        flags.append("S545_NHL_PTS_NO_TIGHT")
    if sport == "nba" and series.startswith("KXNBATOTAL") and r.get("side") == "no" and qc == "TIGHT" and m > 0.8499:
        flags.append("S545_NBA_TAIL_TOTAL_NO")
    if sport == "ncaab" and qc == "TIGHT" and m > 0.9499:
        flags.append("S545_NCAAB_TOP_BAND")
    if sport == "nfl" and "PROT" in series and r.get("side") == "yes":
        flags.append("S545_NFL_PROT_FLOOR_WATCH")
    prem = round((ask - mid) * 1000) / 10 if (mid is not None and ask is not None) else None
    return {"schema": "cla545.xsport_quote_quality.v1", "rule_version": "cla545-v1",
            "ticker": r.get("ticker"), "side": r.get("side"), "sport": sport, "series": r.get("series"),
            "family": r.get("family"), "game_key": r.get("game_key"), "ladder_key": r.get("ladder_key"),
            "rung_rank": r.get("rung_rank"), "ask": ask, "bid": r.get("bid"), "width_c": r.get("width_c"),
            "mid": mid, "model_p": r.get("model_p"), "quote_class": qc, "data_tier": TIER.get(sport, "UNKNOWN"),
            "p_anchor": pa, "ask_premium_c": prem, "blocks": blocks, "shadow_flags": flags,
            "p_use": pa, "p_source": "none" if pa is None else ("min_model_mid" if qc == "WIDE_BID_BACKED" else "mid")}

if __name__ == "__main__":
    for line in sys.stdin:
        if line.strip():
            print(json.dumps(tag(json.loads(line)), separators=(",", ":")))
```

Known parity points to check when the port is run:
- jq `round` and Python `round` differ at exact .5 (Python rounds half to even). Use `math.floor(x + 0.5)` if a diff appears in `ask_premium_c`.
- A row whose `mid` is null and whose class is WIDE_BID_BACKED raises in Python (`min` with None), while jq returns null. The classifier never emits that combination, but guard it anyway.

**Forward monitor (pseudocode)**, run per slate after Blaine unseals results:
```
for sport in core6:
    rows = graded shadow rows for sport with quote_class in {TIGHT, WIDE_5_7C}
    cell gap = mean(y - p_use); se = game-clustered; also ask − mid Brier
    alarm if |gap| > 1.5 pp and |z| > 2 over the trailing 300 legs / 5 dates (alarm only; CLA-264 monitor rule)
    for each S545 flag: update the forward t against the mid; promote-eligible only at t >= 3.0 and the sample floors in §7
```

---

## 9. Limitations

- **NHL tracker = points props only;** NBA tracker = four prop series only. Line-type calibration rests on NCAAB plus placed legs, and placed legs are model-selected (§3.6a).
- **Placed legs overlap tracker legs and earlier briefs' panels.** The §3.6 cells are not independent confirmation of §3.1.
- **Football:** 1 to 7 games per cell. Every football number is descriptive.
- **MLB:** aggregate tables from an earlier specialist report, so the clustering and walk-forward cannot be redone here.
- **Timing:** the tracker quotes are the last pre-tip rows, while the placed quotes are at placement time. CLA-303 showed that one-build-time results shrink selection gains, and that applies to §3.8 as well.
- **The Dec 27 shadow file is ungraded** (holdout lock).

## 10. Files

- Report: `research/claude_architect/reports/cla-545_cross_sport_transfer_by_series_dec_26_tight_liquidity.md`.
- Scripts and outputs: `research/claude_architect/reports/CLA-545_scripts/`:
  - `README.md` (programs, check values)
  - `p1_class_by_sport_tracker.json`
  - `p2_tight_band_side_by_sport.json`
  - `p3_width_gradient_by_sport.json`
  - `p4_placed_class_by_sport.json`
  - `p5_football_ladder_class.json`
  - `p6_wf_rows.jsonl`
  - `p6_wf_summary.json`
  - `p7_series_halves.json`
  - `p8_supply_by_sport.json`
  - `p9_dabble16_replay.json`
  - `p10_placed_family_by_sport.json`
  - `xsport_stage.jq`
  - `shadow_cla545_2026-12-27.jsonl`
  - `shadow_cla545_summary_2026-12-27.json`
