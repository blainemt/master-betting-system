# CLA-910 — Walk-Forward Validation: Self-Created Shot Creation and Efficiency (catalog NBA-07), pass 4

Claude Architect, Worker 2. Written 2026-12-30, about 4:35 AM PT. Research, spec and prototype only: no bet placed, no RFQ, no production code edited, no daemon touched, no SQLite database opened, nothing committed or pushed, $0 at risk. The newest graded game is 2026-12-26; no outcome for a game on or after 2026-12-27 was read.

Personas: **Devon** built the panel and the tests. **Maya** wrote the red-team section (§8). Every number below was computed with inline `jq` over files in `research/claude_architect/reports/CLA-910_scripts/` (programs and golden values in its `README.md`). The Python shadow writer in that folder was written but **not executed**, because `python3` needs approval in this runner. No heavy compute was needed, so nothing was submitted to Runpod or Agent37.

Earlier reports on this topic, which this pass builds on and does not repeat: CLA-144 (walk-forward, pass 1), CLA-234 (prototype), CLA-329 (leg rules), CLA-423 (post-mortem), CLA-515 (cross-sport), CLA-608 (live and sharp-market integration). All six ended in "reject, shadow only". CLA-608 left one open lead, low-creator points NO ceilings (`LC_NO`), with the instruction to match it on cushion before re-testing.

---

## 0. Bottom line

1. **Verdict: REJECT for promotion, fourth pass in a row, on all four leg classes** (90%+ legs, Protected floors, NO ceilings, tail-total and spread boosters). Self-creation tier and self-created efficiency do not improve hit rate, calibration or Brier score beyond the Kalshi mid in a chronological walk-forward. Nothing here should change a live leg, gate, price or stake.
2. **New panel, five times larger than any earlier one for this topic.** 12,845 graded Kalshi NBA prop legs (points, rebounds, assists, threes; 117 games, 18 slate dates, Dec 3–26), each joined to the player's as-of creation tier. Earlier passes had points legs only (2,563) and stopped at Dec 25. This panel adds three other stat families, the dates Dec 22, 23 and 26, and 2,450 unique placed legs including Protected series.
3. **The mid is calibrated; tier offsets make it worse.** At mid 90c+ (2,890 walk-forward test legs, 15 test dates) legs hit 93.8% against a 93.2% mid. Brier: mid 0.05824, mid + side × tier offset 0.05846 (t −2.06 by date), mid + series × side × tier offset 0.05836 (t −1.26). The tier's own increment over a tier-free offset is t −0.74 to −0.88. No subset favours the tier model.
4. **The one open lead is retired.** `LC_NO` (low-creator points NO ceilings beat the mid) replicates exactly on the legs CLA-608 had already seen (+2.8 ± 1.3 pp, 620 legs) and **reverses on the 210 legs it had not seen** (−6.8 ± 3.4 pp; Dec 22, 23, 25, 26). On the full panel it is +0.4 ± 1.4. Matched on cushion it is +1.2 ± 2.0 (2,083 legs). On the Dec 26 forward day it is −7.1 ± 10.2 (47 legs).
5. **Protected floors: the 96c rule already does the work.** Placed Protected YES legs at ask 96c+ went **69 of 69** with an as-of tier (H 26/26, M 21/21, L 22/22). The tier adds nothing where the rule already holds. Under 96c the misses are not ordered by creation: H 86.1% (115 legs), M 75.5% (49), L 94.6% (56).
6. **Learned creation vetoes lower the hit rate.** A walk-forward veto of cells with a negative earlier offset removed 210 to 370 of 2,890 legs at 90c+; the removed legs hit 94.1–95.2%, above the legs that were kept (93.7%).
7. **Efficiency is null again.** The self-created efficiency split moves no 90c+ cell by 2 standard errors and loses to the mid in walk-forward (t −0.25 at 85c+, −0.35 at 90c+).
8. **Two post-hoc patterns go to the log-only shadow feed; neither is a creation effect and neither meets t ≥ 3 in walk-forward.**
   - `REB_LC_90`: rebound legs of low-creator players (bigs and finishers) at mid 90c+ hit 96.8% against a 92.8% mid (317 legs, +4.0 ± 1.0 pp, positive on 16 of 18 dates). Walk-forward Brier gain t = 2.26. On 61 placed Protected rebound floors the same players hit 95.1% against a 94.2% ask, which is at price.
   - `YES_H_FLOOR_90`: YES floors of high creators at mid 90c+ hit 90.7% against 92.4% (453 legs); low creators 95.1% against 92.4% (185 legs). Paired by date, L minus H is +7.2 pp, t = 2.59. Dropping high-creator YES legs helps no more than dropping all YES legs (t 2.04 against 2.37).
9. **Tail-total and spread boosters, Dabble:** no gradient on 138 placed NBA total and spread legs by game creation load; 62 Dabble legs have an as-of tier, which is too few to test.
10. **Test count:** 369 cells in 14 families; about 44 at |z| ≥ 2 against about 17 expected by chance. They collapse to the three patterns in items 4 and 8. Zero promoted.

**Recommendation:** close NBA-07 as a leg-selection family. Keep the tier as a logged field only. Spend the next brief in this slot on the rebound-role pattern (item 8) as a rebounds question, not as a creation question.

---

## 1. Data and joins (everything strictly as-of)

| Step | Source (read-only) | Output | Rows |
|---|---|---|---:|
| As-of creation features | CLA-608 `j1.jsonl` (carries CLA-145 `feat145` features built from games strictly before each date) | `tok910.jsonl` | 974 player-dates, 216 players, 15 dates |
| Tracker legs with decision quote | CLA-781 `g781.jsonl`: last quote at or before tip − 30 min, mid, width, outcome | `p910.jsonl` | 12,845 of 15,094 NBA legs with a mid (2,249 had no earlier feature row) |
| Walk-forward predictions | `p910.jsonl`, mid ≥ 0.85, width ≤ 5c | `wf910.jsonl` | 5,343 (2,890 at mid ≥ 0.90) |
| Placed legs | CLA-792 `P4_placed.jsonl`, first copy per ticker and side | `pl910.jsonl` | 2,450 unique NBA player legs with a tier |
| Dabble | CLA-423 `dabble423.jsonl` | `h1_dabble_tier.tsv` | 235 legs, 62 with an as-of tier |

Panel by series: points 3,343, rebounds 3,563, assists 2,556, threes 3,383. Width over 5c: 404 legs, dropped everywhere (the CLA-125 / CLA-781 execution guard).

**Join key.** The Kalshi player token inside the ticker (`KXNBAREB-26DEC26CHAATL-ATLNALEXANDERWALKER7-8` → `ATLNALEXANDERWALKER7`). A leg takes the last feature row dated on or before its slate date; a same-date row is still pre-game. Dec 22, 23 and 26 have no feature rows of their own, so those legs use a row that is 1 to 23 days old. Self-creation share repeats at 0.91 season to season (CLA-144), so age costs little.

**Join check.** On the 2,530 points legs present in both this panel and CLA-608's, outcomes agree on 2,530 of 2,530. The tip − 30 min mid differs from CLA-608's last pre-tip mid by 0.2c on average; 3.4% of legs moved 2c or more.

## 2. Exact feature definitions

All constants were fixed in earlier briefs, before any CLA-910 outcome was tabulated.

| Feature | Definition | Source of constants |
|---|---|---|
| `sc36` | self-created field-goal attempts per 36 minutes, last 20 games before the slate | CLA-145 twin (rank correlation 0.95 with the Basketball Index creation grade) |
| Tier | `H` if `sc36 ≥ 5.2`; `L` if `sc36 < 2.6`; else `M` | 33rd/67th percentiles of feature rows dated before Dec 3 (CLA-608) |
| Efficiency gap | `um − scm`: unassisted share of makes minus self-created share of misses. `ez = (um − scm + 0.014)/0.11`; `Ehi` if `ez ≥ 0.5`, `Elo` if `ez ≤ −0.5` | CLA-145 standardising constants |
| Points cushion | `sd = 1.6·√(m20 + 1)`; NO `z = (k − 0.5 − m20)/sd`; YES `z = (m20 − k + 0.5)/sd` | CLA-145 |
| Residual | `y − mid`, mid = (ask + bid)/2 at tip − 30 min | CLA-781 |
| Game creation load | sum over a game's listed players of `sc36 × min20 / 36` | this brief (boosters only) |

Standard errors are game-clustered unless a row says "by date". A cell in which every leg hit has a meaningless SE and is never counted as significant.

## 3. Test design

1. **Bucket tables** (§4): hit rate, mean mid, residual and Brier by series × side × tier and by price band × tier.
2. **Expanding-window walk-forward** (§5): 18 dates in order; the first 3 are burn-in; each later date is scored with offsets learned only from strictly earlier dates. Offset for a cell = Σ(y − mid)/(n + 200), added to the mid and clipped to [0.5, 0.995]. Four nested models: side; side × tier; series × side; series × side × tier. The tier's value is the Brier gain of a tier model over its tier-free twin. t-statistics are over per-date (and per-game) summed Brier gains.
3. **Veto-selection walk-forward** (§5.2): on each test date drop legs whose cell offset from earlier dates is below a threshold, and compare hit rate of kept legs with all legs, paired by date. This is the test that maps to "does it win more legs".
4. **Out-of-sample replication of earlier leads** (§6): split points legs into those CLA-608 had already graded ("seen") and those it had not ("unseen": Dec 22 = 83, Dec 23 = 387, Dec 25 = 109, Dec 26 = 207), plus a cushion-matched regression.
5. **Placed legs** (§7): Protected floors by tier and ask band; placed total and spread boosters by game creation load; Dabble.

## 4. Bucket tables

### 4.1 Calibration of the mid by price band (width ≤ 5c, all series, both sides)

| Mid band | Legs | Hit % | Mid % | Hit − mid (pp) | Brier | Mean ask % |
|---|---:|---:|---:|---:|---:|---:|
| 85–90c | 2,648 | 88.8 | 87.4 | +1.4 ± 0.6 | 0.0998 | 88.2 |
| 90–93c | 1,646 | 92.6 | 91.5 | +1.1 ± 0.7 | 0.0688 | 92.3 |
| 93–96c | 984 | 94.4 | 94.4 | 0.0 ± 0.8 | 0.0527 | 95.3 |
| 96c+ | 474 | 96.8 | 96.7 | +0.2 ± 0.8 | 0.0307 | 97.7 |

The mid is the calibrated probability in every band; the ask overstates it by about 1 point from 93c up. This repeats CLA-781 on the tier-joined subset.

### 4.2 The same bands by creation tier (hit − mid, pp; legs in brackets)

| Mid band | H (high creators) | M | L (low creators) |
|---|---:|---:|---:|
| 85–90c | +2.3 ± 1.0 (1,041) | −0.4 ± 1.3 (761) | +1.7 ± 1.3 (846) |
| 90–93c | −0.5 ± 1.2 (692) | +2.6 ± 1.1 (423) | +2.1 ± 1.0 (531) |
| 93–96c | +0.3 ± 1.3 (301) | −1.0 ± 1.5 (306) | +0.6 ± 1.3 (377) |
| 96c+ | +2.6 ± 0.8 (131) | −2.6 ± 2.0 (133) | +0.4 ± 1.2 (210) |

No tier is ordered the same way in two adjacent bands. That is the signature of noise, not of a creation effect.

### 4.3 Mid 90c+ by series, side and tier (`a1_tier_cells.tsv`)

| Series | Side | Tier | Legs | Games | Hit % | Mid % | Hit − mid (pp) | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|
| PTS | YES | H | 81 | 59 | 85.2 | 91.6 | −6.4 ± 4.1 | 0.1305 |
| PTS | YES | M | 33 | 31 | 93.9 | 91.9 | +2.0 ± 4.0 | 0.0572 |
| PTS | YES | L | 8 | 8 | 100.0 | 91.5 | (all hit) | 0.0074 |
| PTS | NO | H | 99 | 61 | 88.9 | 92.0 | −3.1 ± 3.4 | 0.0984 |
| PTS | NO | M | 149 | 89 | 93.3 | 92.6 | +0.6 ± 2.1 | 0.0635 |
| PTS | NO | L | 300 | 107 | 93.3 | 93.7 | −0.4 ± 1.5 | 0.0623 |
| REB | YES | H | 120 | 77 | 90.8 | 92.2 | −1.3 ± 2.7 | 0.0833 |
| REB | YES | M | 61 | 52 | 91.8 | 93.0 | −1.1 ± 3.4 | 0.0756 |
| REB | YES | L | 137 | 81 | 97.1 | 92.4 | **+4.7 ± 1.4** | 0.0312 |
| REB | NO | H | 234 | 105 | 95.7 | 93.6 | +2.2 ± 1.4 | 0.0417 |
| REB | NO | M | 155 | 86 | 94.2 | 93.8 | +0.4 ± 1.8 | 0.0559 |
| REB | NO | L | 180 | 97 | 96.7 | 93.1 | **+3.5 ± 1.3** | 0.0336 |
| AST | YES | H | 181 | 100 | 93.4 | 93.3 | +0.1 ± 1.8 | 0.0604 |
| AST | YES | M | 59 | 42 | 94.9 | 93.8 | +1.1 ± 2.7 | 0.0476 |
| AST | YES | L | 15 | 15 | 80.0 | 93.8 | −13.8 ± 10.3 | 0.1777 |
| AST | NO | H | 144 | 87 | 93.1 | 93.3 | −0.2 ± 2.0 | 0.0645 |
| AST | NO | M | 163 | 88 | 94.5 | 94.0 | +0.4 ± 1.6 | 0.0515 |
| AST | NO | L | 196 | 96 | 95.4 | 94.2 | +1.2 ± 1.4 | 0.0435 |
| 3PT | YES | H | 71 | 54 | 90.1 | 91.3 | −1.2 ± 3.6 | 0.0890 |
| 3PT | YES | M | 22 | 19 | 86.4 | 91.6 | −5.2 ± 7.3 | 0.1237 |
| 3PT | YES | L | 25 | 25 | 92.0 | 92.1 | −0.1 ± 5.4 | 0.0728 |
| 3PT | NO | H | 194 | 96 | 96.4 | 93.0 | +3.4 ± 1.5 | 0.0353 |
| 3PT | NO | M | 220 | 98 | 94.5 | 93.3 | +1.2 ± 1.7 | 0.0523 |
| 3PT | NO | L | 257 | 107 | 94.2 | 93.5 | +0.7 ± 1.5 | 0.0546 |

Pooled over series at 90c+:

| Side | H | M | L |
|---|---:|---:|---:|
| YES floors | 90.7% vs 92.4 mid, −1.7 ± 1.5 (453) | 92.6% vs 92.9, −0.3 ± 2.1 (175) | 95.1% vs 92.4, +2.7 ± 1.5 (185) |
| NO ceilings | 94.3% vs 93.1, +1.2 ± 1.0 (671) | 94.2% vs 93.5, +0.7 ± 1.1 (687) | 94.6% vs 93.6, +1.0 ± 0.8 (933) |

NO ceilings are flat across tiers. The only tier spread is on YES floors, and §5 and §6 show it does not survive walk-forward.

## 5. Walk-forward results

### 5.1 Brier score against the mid (`b1_wf_summary.tsv`; 15 test dates, Dec 6–26)

Positive t means the model on the right beats the model on the left.

| Subset | Legs | Hit % | Mid % | Brier: mid | + side | + side × tier | + series × side | + series × side × tier | t mid → side × tier (date / game) | t tier increment over side | t tier increment over series × side |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All, 85c+ | 5,343 | 91.6 | 90.5 | 0.07657 | 0.07660 | 0.07668 | 0.07658 | 0.07663 | −1.04 / −0.94 | −1.02 | −0.94 |
| All, 90c+ | 2,890 | 93.8 | 93.2 | 0.05824 | 0.05839 | 0.05846 | 0.05830 | 0.05836 | −2.06 / −1.69 | −0.88 | −0.74 |
| YES floors, 90c+ | 760 | 91.7 | 92.5 | 0.07573 | 0.07629 | 0.07626 | 0.07614 | 0.07612 | −2.24 / −1.53 | +0.10 | +0.12 |
| NO ceilings, 90c+ | 2,130 | 94.5 | 93.4 | 0.05200 | 0.05200 | 0.05211 | 0.05193 | 0.05202 | −0.81 / −0.84 | −0.95 | −0.87 |
| Points, 90c+ | 625 | 91.7 | 92.8 | 0.07628 | 0.07668 | 0.07696 | 0.07651 | 0.07663 | −2.23 / −2.39 | −1.95 | −0.76 |
| Points YES, 90c+ | 118 | 88.1 | 91.7 | 0.10592 | 0.10769 | 0.10810 | 0.10707 | 0.10713 | −2.14 / −2.03 | −0.66 | −0.19 |
| Points NO, 90c+ | 507 | 92.5 | 93.1 | 0.06938 | 0.06946 | 0.06971 | 0.06940 | 0.06953 | −1.11 / −1.27 | −1.30 | −0.65 |

Reading: every offset model is at or behind the plain mid on every 90c+ subset, and the tier never adds to its tier-free twin (best case +0.12). This is the same answer as CLA-781's class offsets and CLA-792's class shift, now with the tier added.

### 5.2 Veto selection on 90c+ legs (`v1_veto_selection_wf.tsv`)

| Rule (learned on earlier dates unless marked fixed) | Kept | Kept hit % | Vetoed | Vetoed hit % | Vetoed mid % | Kept − all (pp, mean by date) | t by date |
|---|---:|---:|---:|---:|---:|---:|---:|
| No veto | 2,890 | 93.8 | – | – | – | – | – |
| Veto cell (series × side × tier) with offset ≤ −1.0 pp | 2,680 | 93.7 | 210 | 95.2 | 92.7 | −0.2 | −1.59 |
| Veto cell with offset ≤ −0.5 pp | 2,520 | 93.7 | 370 | 94.1 | 92.9 | −0.3 | −0.89 |
| Veto side × tier with offset ≤ −0.5 pp | 2,732 | 93.5 | 158 | 98.1 | 93.1 | −0.8 | −1.59 |
| Control: veto series × side (no tier) ≤ −0.5 pp | 2,777 | 93.7 | 113 | 94.7 | 93.4 | −0.2 | −0.67 |
| Fixed, post hoc: drop H-tier YES | 2,461 | 94.4 | 429 | 90.4 | 92.3 | +1.1 | 2.04 |
| Fixed control: drop all YES | 2,130 | 94.5 | 760 | 91.7 | 92.5 | +1.3 | 2.37 |
| Fixed, post hoc: drop H-tier points NO, mean 20+ | 2,865 | 93.9 | 25 | 76.0 | 91.3 | +0.2 | 1.59 |

Every learned veto removed legs that then hit **above** their mid. A cell that ran cold on earlier dates did not stay cold. The post-hoc "drop high-creator YES" rule is beaten by the tier-free control "drop all YES", so what it measures is the YES side (91.7% against a 92.5% mid at 90c+), not creation. Within YES legs only, keeping low creators scores 94.7% against 90.8% for the rest (t 2.40 by date, post hoc).

Ticket translation: a learned veto costs 0.2 to 0.8 points per leg (mean by date), which is about 2% to 7% of the win probability of an 8-leg ticket ((1 − 0.002/0.938)^8 ≈ 0.983 to (1 − 0.008/0.938)^8 ≈ 0.934). It buys nothing in exchange.

### 5.3 Efficiency (`f1_efficiency_and_matched.tsv`)

| Points legs | Ehi (efficient self-creator) | Emid | Elo |
|---|---:|---:|---:|
| YES, mid 85c+ | +0.6 ± 2.7 (137) | −3.0 ± 3.4 (114) | +5.6 ± 2.6 (85) |
| YES, mid 90c+ | −3.9 ± 4.2 (57) | −4.4 ± 5.1 (40) | +0.3 ± 5.5 (25) |
| NO, mid 85c+ | −0.7 ± 1.9 (242) | −2.0 ± 1.5 (362) | +1.2 ± 1.3 (401) |
| NO, mid 90c+ | −2.2 ± 2.6 (114) | −1.9 ± 2.0 (193) | +1.3 ± 1.4 (241) |

Walk-forward side × efficiency offsets: Brier 0.08944 against 0.08939 for the mid at 85c+ (t −0.25), 0.07634 against 0.07628 at 90c+ (t −0.35). Among high creators, where efficiency should matter most, only 14 legs fall in `Elo`, so the efficiency tier is mostly a second label for the creation tier. Efficiency stays rejected, as in CLA-144 §5.4 (where the season-snapshot version was shown to leak).

## 6. Earlier leads, re-tested out of sample

### 6.1 `LC_NO`: low-creator points NO ceilings (CLA-608)

| Test | Legs | Hit − mid (pp) |
|---|---:|---:|
| CLA-608 as reported (last pre-tip mid, Dec 3–25) | 659 | +2.6 ± 1.3 |
| Same legs in this panel, CLA-608 mid | 649 | +2.8 ± 1.3 |
| Same legs, tip − 30 min mid | 649 | +2.9 ± 1.3 |
| Same legs, width ≤ 5c | 620 | +2.8 ± 1.3 |
| **Unseen legs** (Dec 22, 23, parts of 25, and 26), width ≤ 5c | 210 | **−6.8 ± 3.4** |
| All legs, width ≤ 5c | 830 | +0.4 ± 1.4 |
| Dec 26 only (forward day) | 47 | −7.1 ± 10.2 |
| Cushion-matched regression, all prices (L indicator, bin fixed effects) | 2,083 | +1.2 ± 2.0 |
| Cushion-matched regression, mid 85c+ | 1,005 | +0.3 ± 1.9 |

The lead reproduces to the decimal on the legs it was found on, so the reversal is not a join or quote-time artefact. Relative to other tiers the sign also flips: L minus M/H is about +4.2 pp on seen legs and about −7.3 pp on unseen legs.

Cushion bins show no stable ordering either (NO legs, all prices): z 1–1.5: L +3.1 ± 2.0 (232) against M/H −2.6 ± 1.7 (408); z 1.5–2: L −3.2 ± 2.3 (201) against M/H +2.2 ± 2.1 (181); z 2–3: L +1.1 ± 2.0 (112) against M/H +0.1 ± 4.2 (56).

**Decision: retire `LC_NO` as a pregame lead.** Its halftime variants (CLA-608 §0 item 3) were not re-tested here and stay in shadow under that brief's criteria.

### 6.2 All points tier cells, seen against unseen (`s1_seen_unseen.tsv`; all prices, width ≤ 5c)

| Side | Tier | Seen legs | Seen hit − mid | Unseen legs | Unseen hit − mid |
|---|---|---:|---:|---:|---:|
| NO | H | 511 | −0.3 ± 2.2 | 161 | +2.7 ± 3.4 |
| NO | M | 445 | −2.6 ± 2.0 | 136 | −2.0 ± 4.0 |
| NO | L | 620 | +2.8 ± 1.3 | 210 | −6.8 ± 3.4 |
| YES | H | 374 | −1.2 ± 2.2 | 125 | −8.0 ± 3.7 |
| YES | M | 245 | +1.4 ± 2.6 | 75 | −3.1 ± 4.6 |
| YES | L | 247 | −3.2 ± 2.7 | 79 | +1.9 ± 4.3 |

Four of six cells change sign between the two halves. On unseen legs as a whole the mid ran a little rich (NO −2.5 ± 2.2, YES −3.9 ± 2.6; 786 legs, 29 games, 4 dates), which is a slate-level shortfall and not a tier effect.

### 6.3 Star NO ceilings (CLA-144 §6.4)

High-creator points NO at mid 90c+ for players averaging 20+: 26 legs, 73.1% against a 91.3% mid (−18.2 ± 8.5) on Dec 3–25. That is the same period CLA-144 used, seen at a different quote time, so it is confirmation of the earlier count and not new evidence. High creators averaging under 20: 65 legs, 95.4% against 92.2% (+3.2 ± 2.6). Dec 26 added one star leg (it hit) and seven others. CLA-144's criteria ask for 30 new dates and 400 new legs; one date has arrived. Kalshi tickets carry no player NO ceilings under the standing orders, so the cell matters only as a Dabble "Less" caution.

### 6.4 Dec 26 forward day, points legs (all prices)

| Side | H | M | L |
|---|---:|---:|---:|
| NO | 77.3% vs 78.6, −1.4 ± 5.0 (44) | 90.0% vs 82.7, +7.4 ± 6.1 (40) | 78.7% vs 85.9, −7.1 ± 10.2 (47) |
| YES | 81.8% vs 82.9, −1.1 ± 6.3 (33) | 76.2% vs 80.3, −4.1 ± 5.4 (21) | 81.8% vs 78.2, +3.7 ± 9.9 (22) |

Eight games. No cell is distinguishable from zero and none points the way its earlier lead did.

## 7. Placed legs, boosters and Dabble

### 7.1 Placed Protected YES floors by tier and ask band (`e1_placed_prot.tsv`; unique legs, 5 slate dates)

| Ask band | H | M | L |
|---|---:|---:|---:|
| 96c+ | 26 of 26 (100%) | 21 of 21 (100%) | 22 of 22 (100%) |
| 90–95c | 99 of 115 (86.1% vs 92.3 ask, −6.3 ± 4.0) | 37 of 49 (75.5% vs 92.1, −16.6 ± 7.0) | 53 of 56 (94.6% vs 92.6, +2.1 ± 2.9) |
| under 90c | 74 of 92 (80.4% vs 83.9, −3.5 ± 4.8) | 76 of 98 (77.6% vs 84.6, −7.1 ± 3.8) | 68 of 80 (85.0% vs 83.5, +1.5 ± 3.9) |

Points Protected floors alone at 90–95c: H 17 of 22, M 10 of 12, L 4 of 4. At 96c+ only four points floors were placed (all hit).

Reading:
- **At 96c+ the tier is irrelevant** (69 of 69). This is the "Protected YES needs 96c+" finding (CLA-781, CLA-808) again, on legs with a tier.
- Below 96c the worst tier is the middle one, so the shortfall is not a creation gradient. The low tier's 90c+ Protected legs are 78% rebound floors (61 of 78), which is the §7.2 pattern, not a creation effect.
- By series at ask 90c+: rebound Protected floors H 39 of 42, M 22 of 27, L 58 of 61 (95.1% against a 94.2% ask, +0.9 ± 2.6). At price.

### 7.2 The rebound-role pattern `REB_LC_90` (post hoc)

| Rebound legs, mid 90c+, low creators | Legs | Hit % | Mid % | Hit − mid (pp) |
|---|---:|---:|---:|---:|
| Both sides | 317 | 96.8 | 92.8 | +4.0 ± 1.0 |
| YES, Dec 3–13 | 49 | 100.0 | 92.3 | (all hit) |
| YES, Dec 16–26 | 88 | 95.5 | 92.4 | +3.0 ± 2.1 |
| NO, Dec 3–13 | 70 | 92.9 | 93.4 | −0.5 ± 2.9 |
| NO, Dec 16–26 | 110 | 99.1 | 93.0 | +6.1 ± 0.9 |
| Other tiers, both sides (H 354, M 216) | 570 | 93.9 | 93.3 | H +1.0 ± 1.3, M 0.0 ± 1.5 |

- Per-date mean residual: +4.3 pp, t 3.56, positive on 16 of 18 dates. L minus M/H paired by date: +3.6 pp, t 3.42, 14 of 18 dates.
- Walk-forward (offset learned on earlier dates only): Brier 0.03417 against 0.03482 for the mid on 293 test legs, **t 2.26**, better on 11 of 15 dates. YES alone t 1.99; NO alone t 1.58.
- It was found by scanning 60 cells, the sides disagree in the early half, and placed Protected rebound floors for the same players sit at their ask (§7.1). A low creator is a big or a finisher, so the mechanism, if any, is rebounding role and minutes, not shot creation.

Status: log-only shadow flag. It does not meet walk-forward t ≥ 3 and it has no forward day.

### 7.3 Tail-total and spread boosters (`t1_placed_boosters_load.tsv`)

138 unique placed NBA total, spread and team-total legs sit in games with a creation load (27 games); 104 more are in games outside the feature panel.

| Split | Legs | Hit % | Ask % | Hit − ask (pp) |
|---|---:|---:|---:|---:|
| All boosters, low-load games | 74 | 94.6 | 86.1 | +8.5 ± 3.6 |
| All boosters, high-load games | 64 | 90.6 | 86.7 | +3.9 ± 3.5 |
| NO side at ask 85c+, low load | 40 | 92.5 | 88.7 | +3.8 ± 5.3 |
| NO side at ask 85c+, high load | 43 | 97.7 | 89.0 | +8.7 ± 2.4 |
| Game-total NO, low top-creator | 14 | 92.9 | 86.7 | +6.1 ± 7.1 |
| Game-total NO, high top-creator | 25 | 92.0 | 86.5 | +5.5 ± 5.7 |

The two load splits point in opposite directions and neither is 2 standard errors from the other. With CLA-144 §7 (72 tests on 2,352 legs at chance level) and CLA-515 (college totals within ±0.06 correlation), the booster answer is unchanged: no creation input. Placed NBA boosters as a class ran above their ask in this window, which belongs to the booster briefs, not to this one.

### 7.4 Dabble (`h1_dabble_tier.tsv`)

235 graded NBA points and threes legs; 62 have an as-of tier (slips from Dec 3). Largest as-of cell: threes "Less", low creators, 11 of 15. Using each player's latest tier for the 187 legs that match any feature row (look-ahead on a stable trait, descriptive only), threes "Less" hit 74.4% for L (39), 59.1% for H (44) and 47.5% for M (40). The order is not monotone and the counts are small. **No Dabble rule.** Slips stay at exactly 16 legs, ranked by the existing engine.

## 8. Maya's red-team notes

1. **Post-hoc selection.** `REB_LC_90` and the YES high/low split were chosen after the 60-cell table was read. A game-clustered z of 4.0 clears a 60-cell Bonferroni bar (about 3.3) and barely clears a 369-cell bar (about 3.8). The per-date t of 3.56 (17 degrees of freedom) does not clear either. The honest statistic is the walk-forward t of 2.26.
2. **Few date clusters.** 18 dates, 15 test dates. Game-clustered errors understate slate-level shocks; the unseen legs in §6.2 show a whole-slate shortfall of 2.5 to 3.9 points on four dates.
3. **Unseen is not random.** The unseen points legs are three whole dates plus 109 Dec 25 legs that the earlier join dropped. The reversal of `LC_NO` could be partly a slate effect. That is enough to say the lead did not replicate; it is not evidence of a negative effect.
4. **Tier is a role label.** `sc36` separates guards and wings from bigs. Any "tier" effect on rebounds or assists is a position effect. A fair test of creation holds position fixed, and none of the surviving patterns were tested that way.
5. **Feature coverage.** 2,249 legs (15%) have no feature row because the player had no earlier points leg in CLA-608's panel. Those are mostly fringe players; results apply to regularly quoted players.
6. **Feature age.** No age cap was applied in the backtest (oldest feature 23 days). The shadow writer caps age at 14 days; the cap is a guard, not a tested threshold.
7. **Standard series, not Protected.** The tracker panel is standard-series legs. CLA-808 found the Protected mid equals the standard twin mid within 1c on 74% of pairs, so results transfer as ranking evidence only. The Protected evidence here is the 2,450 placed legs in §7.1, on 5 dates.
8. **Period replication is not forward testing.** Everything through Dec 25 overlaps the data the earlier six briefs used. Only Dec 26 (952 tracker legs, 771 with a tier) and the unseen-leg split are new to this topic.
9. **Vendor snapshot not used.** The Dec 26 Basketball Index snapshot leaks (CLA-144 §3.3) and was not read.
10. **Extract loss.** `legs145`, `feat145`, `legs423` and `feat144` are no longer on disk. The feature table here is recovered from CLA-608 `j1`, which is why coverage is tied to players with points legs.

## 9. Shadow specification

### 9.1 Pseudocode

```
for each candidate NBA player leg at decision time (tip − 30 min):
    tok, series, k = parse(ticker)
    f = last feature row for tok with f.dt <= slate_date        # strictly as-of
    mid = (ask + bid) / 2;  width_c = round(100 * (ask − bid))
    tier = H if f.sc36 >= 5.2 else L if f.sc36 < 2.6 else M
    p_leg = mid                                                  # never shifted
    flags = []
    if tier and age(f) <= 14 days and width_c <= 5 and mid >= 0.90:
        if series in {REB, REBPROT} and tier == L:        flags += REB_LC_90
        if side == yes and tier == H:                     flags += YES_H_FLOOR_90
        if side == yes and tier == L:                     flags += YES_L_FLOOR_90
        if series == PTS and side == no and tier == H and f.m20 >= 20:  flags += STAR_NO_90
    write row (action = LOG_ONLY)
after settlement: fill y; score each flag per slate date against its control set
```

Prototype: `CLA-910_scripts/cla910_creation_tier_shadow.py` (unexecuted; `--selfcheck` holds four golden assertions taken from the jq run).

### 9.2 Shadow-output schema `cla910.nba07.tier_shadow.v1` (one row per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla910.nba07.tier_shadow.v1` |
| `leg_id` | string | `ticker:side` |
| `slate_date` | date | game date, Pacific |
| `series`, `side`, `k` | string, string, number | PTS / REB / AST / 3PT (or Protected twin), yes / no, rung |
| `mid`, `ask`, `width_c` | number | decision quote |
| `p_leg` | number | equals `mid`; this module never changes it |
| `tier`, `sc36`, `eff_gap` | string, number, number | creation tier, self-created attempts per 36, `um − scm` |
| `feature_date`, `feature_age_days`, `feature_stale` | date, int, bool | as-of provenance |
| `m20`, `z_cushion` | number | last-20 points mean; cushion (points legs only) |
| `flags` | list | any of `REB_LC_90`, `YES_H_FLOOR_90`, `YES_L_FLOOR_90`, `STAR_NO_90` |
| `retired_flags` | list | `["LC_NO"]` |
| `action` | string | always `LOG_ONLY` |
| `y` | 0 / 1 / null | filled by the grader |

### 9.3 Promotion criteria (fixed now, before any Dec 27+ outcome is opened)

All must hold on slate dates from 2026-12-27 on, and only after Blaine opens the holdout:

| Flag | Comparison (per date, paired) | Minimum sample | Pass | Retire |
|---|---|---|---|---|
| `REB_LC_90` | mean(y − mid) on flagged legs minus mean(y − mid) on other-tier rebound legs at mid 90c+ | 20 dates, 300 flagged legs | difference ≥ +2.0 pp with date-clustered t ≥ 3.0; holds on YES and NO separately (each ≥ +1.0 pp); walk-forward offset beats the mid on Brier on ≥ 70% of dates; still ≥ +2.0 pp among centres and forwards only | difference under +1.0 pp after 20 dates |
| `YES_H_FLOOR_90` vs `YES_L_FLOOR_90` | L minus H, YES legs at mid 90c+ | 20 dates, 300 H and 150 L legs | ≥ +3.0 pp, t ≥ 3.0, and still ≥ +2.0 pp with rebound legs removed | under +1.5 pp after 20 dates |
| `STAR_NO_90` | CLA-144 §10.4 criteria, unchanged | 30 dates, 400 legs | as written there | as written there |
| `LC_NO` | – | – | – | retired today |

Power: the per-date standard deviation of the `REB_LC_90` paired difference is about 5 pp, so 20 dates give a standard error near 1.1 pp. A true +4 pp effect would reach t ≥ 3 in about 15 dates; a true +2 pp effect would not reach it in 20. Any pass would only make the flag a ranking input for Protected rebound floors at 96c+ and a Dabble ordering input. It would not open sub-96c Protected legs, and it would need Blaine's sign-off.

## 10. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | 96c+ went 69 of 69 in every tier; below 96c the misses are not ordered by creation | Keep the 96c floor. No creation input |
| 90%+ legs, calibration | Mid calibrated in every band (+1.1, 0.0, +0.2 pp at 90–93, 93–96, 96+); tier offsets raise Brier | Keep "select on the mid" (CLA-781). No offset |
| NO ceilings | Flat across tiers at 90c+ (+1.2, +0.7, +1.0 pp). `LC_NO` retired | None; Kalshi tickets carry no player NO ceilings |
| Right-tail breakouts | High creators went through 90c+ points ceilings 11.1% of the time against 8.0% priced (99 legs, −3.1 ± 3.4); the shortfall sits in 26 star legs from the CLA-144 period | Log `STAR_NO_90`; no rule |
| Tail-total and spread boosters | No gradient by game creation load (138 placed legs) | None |
| Dabble 16-leg accuracy | 62 legs with an as-of tier | None; untestable |
| Combo multiplier efficiency | Tier changes no leg price. Learned vetoes would cost 2% to 7% of an 8-leg ticket's win probability | None |
| Pre-bet and post-mortem auditing | Tier is cheap to log; `feature_stale` and `width_c` are the useful audit fields | Add the shadow row to the audit log only |

EE² check: horizontal transfer was tested in CLA-515 (null in NHL, NFL, college basketball); the mirror side is in every table above (YES and NO); the book already prices creation (the mid is calibrated in every tier × band cell within noise); automation is limited to the log-only feed in §9.

## 11. Files

`research/claude_architect/reports/CLA-910_scripts/`: `README.md` (programs, definitions, golden values), `tok910.jsonl`, `p910_all.jsonl`, `p910.jsonl`, `wf910.jsonl`, `pl910.jsonl`, the result tables `a1_`, `k1_`, `b1_`, `c1_`, `f1_`, `r1_`, `s1_`, `v1_`, `q1_`, `q2_`, `e1_`, `h1_`, `t1_` (`.tsv`), `multiple_testing_ledger.jsonl` (369 cells, 14 families), `cla910_creation_tier_shadow.py` (unexecuted).
