# CLA-452 — Failure-Mode and Post-Mortem Review: By Sport

**Worker 4 · December 27, 2026, 10:39–11:10 PM PT · Research only.** No bets, RFQs or production edits were made. No daemons were touched and nothing was committed.

**Personas:** Devon (Builder) proposes fixes in §6 and §9. Maya (Red-Team) audits them in §10.

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Every game is dated Dec 26, 2026 or earlier. No Dec 27+ result was opened, because of the holdout lock in `CLAUDE_HANDOFF_DEC27_TO_DEC29.md`.

**Tooling:** inline `jq` only, because Python and DuckDB are refused in this runner. Extracts and programs are in `research/claude_architect/reports/CLA-452_scripts/` (see its `README.md`).

---

## 0. Bottom line

1. **Losses by sport mostly come from leg classes, not from the sport itself.** Unique placed legs sit within ±3 pp of their ask in 12 of 18 sport × class × side cells. Three of the other six have fewer than 60 legs: both NCAAF cells and NFL game-line YES.
   - **Exception 1: protected YES floors (`*PROT` YES) under 96c.** NBA: 623 legs, −5.3 pp. NFL: 76 legs, −17.8 pp.
   - **Exception 2: NCAAB YES game lines.** 324 legs, −3.9 pp. NCAAB is already off live tickets.
   - The by-sport shift is null again, as CLA-263 and CLA-295 found.
2. **Ticket level, 215 fully priced tickets from Dec 1–25.**
   - One ticket settled clean, against 6.9 expected at the ask.
   - Missed legs exceed the ask-implied count by sport as follows: NBA +76.7 (+1.6 pp per leg), NCAAB +33.7 (+2.9 pp), NFL +2.5 (+0.7 pp), NHL +5.0 (+0.3 pp).
   - Decomposed by value factor (VF = hits / Σask), the average ticket keeps only **0.49** of its at-ask expected value. Shares of the net log-EV loss of −0.709 (they sum to more than 100% because positive cells offset part of it):
     - **58%** comes from sub-96c `*PROT` YES floors (NBA −0.306, NFL −0.107 log-EV per ticket);
     - **35%** from NBA standard (non-PROT) YES props (−0.248);
     - **26%** from NCAAB lines (−0.184).
   - NBA NO ceilings, NHL NO ceilings, NFL NO ceilings and every core game-line class are within ±0.03.
3. **The 16,928 "passed winners" in `counterfactuals_all.jsonl` are one-sided and show no missed edge.**
   - The two-sided offered panel has 14,251 tracker legs at 85–99c (NBA props, NCAAB lines, NHL points). Every cell hit 0.3–2.3 pp *below* its ask.
   - Legs the model filter rejected (`cal_p < ask`) hit at the same rate as legs it accepted.
   - Passing on those legs cost nothing. The selection failures are on the placed side.
4. **Fixes that would have raised ticket hit rates**, replayed on all 215 tickets with no fitting:
   - The fixed rules are: drop sub-96c `*PROT` YES and NCAAB legs. Clean tickets go from **1 to 19**, tickets with at most one miss from **19 to 52**, and the expected clean count at the ask from 6.9 to 15.1.
   - The median multiple falls from 193x to 52x.
   - On the Dec 16–25 half (107 tickets), clean tickets go from 0 to 14 against 7.3 expected.
   - **This is not out-of-sample for the 96c cut.** The cut was found on Dec 21–26 legs (CLA-276 and CLA-296), so it needs the sealed Dec 27+ forward check.
5. **Leg reuse is an NBA failure mode.** Hit−ask falls with the number of tickets carrying the same leg: 1 ticket −0.1 pp, 2–3 tickets −0.9 pp, 4–6 tickets −2.8 pp, 7+ tickets −4.5 pp.
   - Excluding sub-96c PROT legs, 4+ uses still cost −2.6 pp.
   - By sport, 4+ uses cost NBA −5.1 pp (214 legs), NCAAB −3.3 pp and NHL +0.5 pp.
   - Production caps from Dec 26 (BP-87: NO legs on at most 1 ticket per slate, YES legs on at most 2) already bind here. Keep them.
6. **Booster lead: independent extreme tail-total NO legs at 85c+ in NBA, NHL and NFL.**
   - Record: 103 of 107 against a 0.896 mean ask (+6.7 pp, binomial z 2.3).
   - It holds in both halves: 46 of 48 to Dec 15 and 57 of 59 after.
   - Not promotable: t is below 3.0.
   - **Alt-spread NO at 85c+ fails forward:** 41 of 45 early, then 55 of 66 late (−5.5 pp). Keep spreads out of the booster tier.
7. **Dabble, 902 graded 16-slip legs (Oct 21–Dec 11).** Legs are calibrated to the logged probability in every sport: NBA 63.6% against 64.6%, NHL 70.1% against 69.5%, NFL 71.1% against 72.9%.
   - Sport is not a selection signal once legs are ranked by probability.
   - The "more" side beat its probability (NBA +5.9 pp on 95 legs, NHL +6.7 pp on 88). This is a lead only.
8. **Promotion: nothing promoted.**
   - F1 (no YES player prop under 96c) is the only fix with a large, mechanism-backed, two-sport effect. Its strongest cell reaches z −2.8 under game clustering, below the t 3.0 bar.
   - The record of 96c+ PROT legs is 88 of 88, but the exact binomial tail at the 0.974 mean ask is only p = 0.10.
   - **Blaine decision needed:** F1 would change how live tickets are built. It stays in shadow (§9) until Blaine signs off.

---

## 1. Data, scope and constraints

| Source | Rows used | Dates (game) | Role |
|---|---|---|---|
| `research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl` (`kind=leg`) | 7,272 unique placed legs (ask, outcome `y`, game key `gk`, sport, class) | Nov 8 – Dec 26 | Placed-side calibration, game-clustered |
| `research/loss_autopsy/legs_all.jsonl` → `tickets.jsonl` | 224 tickets / 8,440 ticket-legs (215 fully priced, 8,241 graded ticket-legs) | Dec 1 – Dec 25 | Ticket-level attribution and replay |
| `research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl` | 14,251 offered legs at ask 0.85–0.99 (of 25,712) | Dec 3 – Dec 25 | Two-sided offered universe ("passed" side) |
| `research/loss_autopsy/counterfactuals_all.jsonl` | 2,900 Kalshi missed legs, 602 Dabble missed legs, 16,928 passed winners | Oct – Dec 26 | Root-cause tags; one-sided passed-winner list |
| `research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl` | 902 graded in-slip Dabble legs, 74 slips | Oct 21 – Dec 11 | Dabble 16-leg accuracy by sport |
| `research/discovery/all_sport_booster_universe.md` | — | Dec 26 | Booster mechanics. Independent legs are paid 99–101% of 1/ask. No NHL `*PROT` series exists. |

**Per-sport coverage gaps:**
- **MLB:** zero graded legs. It is the offseason; the three MLB rows in the counterfactual file are tagged `model_market_disagreement` and carry no usable ask.
- **NCAAF:** 43 unique placed legs plus a cluster of Nov 28 moneyline misses.
- **NFL:** 784 unique placed legs from only about 40 games.
- **Tracker panel:** covers NBA props, NCAAB lines and NHL points only. NHL and NBA game totals have no offered-side panel.

**Constraints observed:**
- No SQLite database was opened.
- Dec 27+ ledger rows were not read at all. `wf_plc` ends at Dec 26 games.
- Every walk-forward split is chronological: legs with games on or before Dec 15 are "early"; games from Dec 16 to Dec 26 are "late".

---

## 2. Placed legs by sport (unique legs, game-clustered)

`res_placed_cells.jsonl`. Δ = hit − mean ask in percentage points. z is clustered by game (G = games).

| Sport \| class \| side | n | G | hit | ask | Δ pp | z | 90c+ (n, Δ, z) | ≤Dec 15 (n, Δ) | Dec 16–26 (n, Δ) |
|---|---|---|---|---|---|---|---|---|---|
| NBA game line NO | 279 | 78 | .857 | .850 | +0.7 | 0.26 | 49, +5.7, 2.05 | 121, +1.7 | 158, −0.1 |
| NBA game line YES | 227 | 76 | .833 | .817 | +1.6 | 0.39 | 34, −7.1, −0.99 | 146, +2.9 | 81, −0.8 |
| NBA NO ceiling | 2,030 | 142 | .894 | .888 | +0.6 | 0.68 | 1083, +0.1, 0.08 | 917, −0.0 | 1113, +1.0 |
| **NBA `*PROT` YES floor** | **705** | 43 | .843 | .887 | **−4.4** | **−2.36** | 354, −4.5, −2.23 | 14, −16.6 | 691, −4.2 |
| NBA std YES prop | 1,257 | 156 | .851 | .855 | −0.3 | −0.29 | 517, −0.4, −0.36 | 883, +0.7 | 374, −2.8 |
| NCAAB game line NO | 330 | 167 | .858 | .877 | −1.9 | −0.91 | 158, +0.5 | 229, −0.3 | 101, −5.4 |
| **NCAAB game line YES** | 324 | 139 | .793 | .832 | **−3.9** | −1.13 | 109, −5.4, −1.48 | 286, −4.4 | 38, 0.0 |
| NCAAF game line NO | 19 | 18 | .789 | .875 | −8.6 | −0.89 | 8, −15.5 | 13, −12.8 | 6, +0.5 |
| NCAAF game line YES | 24 | 21 | .958 | .861 | +9.7 | 2.13 | 11, +9.1 | 19, +9.9 | 5, +8.8 |
| NFL game line NO | 19 | 7 | .842 | .838 | +0.4 | 0.06 | 4, +9.5 | — | 19, +0.4 |
| NFL game line YES | 56 | 24 | .750 | .697 | +5.3 | 0.68 | 6, +4.8 | 45, +8.9 | 11, −9.6 |
| NFL NO ceiling | 504 | 40 | .837 | .859 | −2.2 | −1.42 | 189, −0.3 | 371, −2.8 | 133, −0.3 |
| **NFL `*PROT` YES floor** | 84 | 7 | .702 | .861 | **−15.8** | −1.54 | 25, −5.7 | — | 84, −15.8 |
| NFL std YES prop | 121 | 38 | .760 | .737 | +2.4 | 0.51 | 12, +5.4 | 79, +3.8 | 42, −0.2 |
| NHL game line NO | 148 | 71 | .804 | .828 | −2.4 | −0.69 | 37, +1.8 | 82, −3.6 | 66, −0.9 |
| NHL game line YES | 39 | 25 | .769 | .787 | −1.8 | −0.26 | 4, +6.3 | 9, −2.9 | 30, −1.5 |
| NHL NO ceiling | 1,073 | 111 | .871 | .859 | +1.2 | 0.90 | 365, +1.4 | 794, +0.9 | 279, +2.1 |
| NHL std YES prop | 33 | 13 | .606 | .598 | +0.8 | 0.14 | 1 | 32, +0.7 | 1 |

**Reading by sport:**
- **NBA:** only `*PROT` YES fails. NO ceilings are exactly at their ask in every band (85–90c +1.2, 90–95c +0.1, 95c+ −0.2 pp).
- **NFL:** `*PROT` YES fails badly (7 games). NO ceilings are mildly short early (−2.8) and flat late.
- **NHL:** every cell is on its ask, and NO ceilings are slightly positive.
- **NCAAB:** YES lines are short in both halves of the early sample.
- **NCAAF:** too few legs to call.

### 2.1 `*PROT` YES by ask band (`res_placed_bands.jsonl`)

| Sport | Ask band | n | G | hit | ask | VF | Δ pp | z (game) |
|---|---|---|---|---|---|---|---|---|
| NBA | < 90c | 351 | 39 | .795 | .838 | 0.949 | −4.3 | −1.63 |
| NBA | 90–96c | 272 | 37 | .857 | .923 | 0.928 | −6.6 | −2.46 |
| NBA | ≥ 96c | 82 | 31 | 1.000 | .974 | 1.026 | +2.6 | degenerate |
| NFL | < 90c | 59 | 7 | .627 | .828 | 0.757 | −20.1 | −1.69 |
| NFL | 90–96c | 17 | 6 | .824 | .921 | 0.895 | −9.7 | −0.86 |
| NFL | ≥ 96c | 8 | 3 | 1.000 | .973 | 1.028 | +2.8 | degenerate |

The 96c+ legs went 90 of 90 across both sports, 88 of them in the late half. At a 0.974 mean ask, a clean run of 88 has probability 0.974^88 = 0.098. That is consistent with the ask and is not evidence of an edge.

**The finding is one-sided:** sub-96c protected floors lose about 5–18 pp, and 96c+ floors are fairly priced. The NBA 90–96c band is the worst NBA band, so the problem is not a few long-shot floors.

**Mechanism (from CLA-394):** the sub-96c gap is shared by standard YES legs matched on rung. It is a YES-floor regime effect, not a feature of protection.

**Production status:**
- `preplacement_gate.py:4133-4141` ranks `*PROT` YES legs first under the default `protected_yes_star_floor` strategy.
- `grep` found no 96c ask floor anywhere in `research/live_snipe/*.py`, checked at 10:46 PM PT.

---

## 3. Two-sided counterfactual: passed legs versus placed legs

### 3.1 The passed-winner list cannot measure missed edge

| Pass reason | NBA | NCAAB | NHL |
|---|---|---|---|
| `filtered_by_model_below_ask` | 5,567 | 6,993 | 455 |
| `not_selected_lower_rank_or_capacity` | 919 | 1,113 | 364 |
| `filtered_by_rule: conflict with 80% rule` | 412 | 176 | 19 |
| `STALE` / `UNCALIBRATED` / `UNMODELED` combos | 204 | 521 | 186 |

These are passed legs that *won*. Passed legs that lost are not logged, so the list has no denominator.

### 3.2 Offered universe at 85–99c (`res_offered_cells.jsonl`)

All offered legs are included, placed or not. Brier scores: bA uses the ask, bM the mid, bC the production `cal_p`.

| Sport \| family \| side | n | G | hit | ask | Δ pp | z | bA | bM | bC | cal_p<ask: n, Δ | cal_p≥ask: n, Δ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA assists NO | 878 | 104 | .908 | .917 | −0.9 | −0.95 | .0823 | .0822 | .0819 | 757, −2.0 | 121, +6.3 (z 2.9) |
| NBA assists YES | 419 | 104 | .895 | .912 | −1.7 | −1.20 | .0933 | .0933 | .0931 | 385, −2.1 | 34, +2.4 |
| NBA points NO | 1,104 | 104 | .901 | .909 | −0.8 | −0.96 | .0875 | .0875 | .0875 | 905, −0.6 | 199, −1.7 |
| NBA points YES | 353 | 104 | .870 | .887 | −1.7 | −0.92 | .1130 | .1129 | .1129 | 302, −1.6 | 51, −2.2 |
| NBA rebounds NO | 1,052 | 104 | .904 | .913 | −0.9 | −1.05 | .0852 | .0849 | .0850 | 883, −0.8 | 169, −1.6 |
| NBA rebounds YES | 702 | 104 | .899 | .901 | −0.3 | −0.26 | .0892 | .0891 | .0892 | 542, +0.4 | 160, −2.5 |
| NBA threes NO | 1,202 | 104 | .908 | .913 | −0.5 | −0.56 | .0822 | .0821 | .0822 | 944, −0.5 | 258, −0.6 |
| NBA threes YES | 343 | 103 | .901 | .891 | +1.0 | 0.57 | .0899 | .0901 | .0899 | 283, +0.9 | 60, +1.4 |
| NCAAB moneyline YES | 165 | 165 | .939 | .936 | +0.4 | 0.19 | .0543 | .0544 | .0615 | 125, +0.2 | 40, +0.9 |
| NCAAB spread NO | 3,042 | 640 | .930 | .942 | −1.2 | −1.93 | .0628 | .0627 | .0678 | 2171, −1.2 | 871, −1.2 |
| NCAAB spread YES | 421 | 195 | .957 | .940 | +1.8 | 1.53 | .0398 | .0402 | .0520 | 339, +1.9 | 82, +1.2 |
| NCAAB total NO | 1,818 | 604 | .906 | .917 | −1.0 | −0.84 | .0840 | .0840 | .0878 | 1536, −1.2 | 282, −0.2 |
| NCAAB total YES | 1,800 | 623 | .892 | .915 | −2.3 | −2.00 | .0948 | .0944 | .0967 | 902, −2.3 | 898, −2.4 |
| NHL points NO | 951 | 96 | .897 | .900 | −0.3 | −0.21 | .0923 | .0923 | .0923 | 295, −0.1 | 656, −0.3 |

**Findings:**
- **Passed legs earned their price and no more.** Every offered cell hit slightly *under* its ask. Pooled over 14,251 legs the shortfall is about −1.1 pp.
- **The ask is a slightly optimistic probability; the mid is calibrated.** Brier at the mid is lower than at the ask in 7 of 14 cells, equal to 4 decimals in 4, and higher in 3 (NBA threes YES, NCAAB moneyline, NCAAB spread YES). Every difference is ≤ 0.0004.
- **`cal_p` adds nothing.** It ties the mid on NBA and NHL and is clearly worse on NCAAB (bC .0678 against .0627 on spread NO; .0520 against .0402 on spread YES).
- **The model filter does not separate winners from losers.** In 11 of 14 cells, legs the filter rejects (`cal_p < ask`) and legs it accepts have Δ values within 2.4 pp of each other. The accepted group is better in 5 cells, worse in 8 and tied in 1, so there is no consistent sign. The three larger gaps are NBA assists NO (8.3 pp), NBA assists YES (4.5) and NBA rebounds YES (2.9, accepted group worse). The contrast that stands out most, NBA assists NO with `cal_p ≥ ask` (+6.3 pp, z 2.9, 121 legs), is 1 of 28 contrasts. It does not survive the multiple-testing ledger (§10).
  - So the 12,000+ legs filtered by "model below ask" were filtered on noise.
  - The cost of that filter is shrinkage of the candidate pool, which pushes the builder toward reusing legs (§5.3).

### 3.3 Selection gap: placed minus offered, same sport and side, 85c+

The tracker families map onto placed classes. The selection gap is the placed Δ minus the offered Δ, ask-weighted over bands.

| Sport, class | Placed 85c+: n, Δ | Offered 85c+: Δ | Selection gap |
|---|---|---|---|
| NBA NO ceiling | 1,681, +0.45 pp | ≈ −0.8 pp | **+1.2 pp** |
| NHL NO ceiling (points) | 723, +1.5 pp | −0.3 pp | **+1.8 pp** |
| NBA std YES | 849, −0.3 pp | ≈ −0.6 pp | +0.3 pp |
| NCAAB YES lines | 176, −4.7 pp | +0.4 to +1.8 (ML/spread), −2.3 (total) | **−3 to −6 pp** |

Selection adds a little on NO ceilings (about +1 to +2 pp, not significant on its own) and destroys value on NCAAB YES lines. NCAAB is already off live tickets.

---

## 4. Ticket-level attribution by sport

### 4.1 Missed legs against the ask (215 fully priced tickets, `res_ticket_sport.json`)

| Sport | Ticket-legs | Tickets with sport | Misses | Expected at ask | Excess | Excess per leg | One-miss tickets where this sport was the miss |
|---|---|---|---|---|---|---|---|
| NBA | 4,898 | 191 | 669 | 592.3 | **+76.7** | +1.6 pp | 14 of 18 |
| NCAAB | 1,173 | 102 | 194 | 160.3 | **+33.7** | +2.9 pp | 2 |
| NFL | 372 | 42 | 56 | 53.5 | +2.5 | +0.7 pp | 0 |
| NHL | 1,798 | 116 | 255 | 250.0 | +5.0 | +0.3 pp | 2 |

- Held to settlement, 1 of 215 tickets was clean, against 6.9 expected at the ask. 19 tickets had at most one miss.
- Three Dec 25 "wins" were cash-outs with a missed leg and are counted as losses here.
- The ticket-leg Δ can differ from §2 because reused legs count once per ticket (§5.3).

### 4.2 Value factor and EV drag per ticket (`res_ticketleg_cells.jsonl`)

- **VF** = Σhits / Σask over ticket-legs in the cell.
- **Drag** = n_cell × ln(VF) / 215 is the cell's average contribution to ln(ticket EV ÷ at-ask EV). If legs are independent and paid at full odds (the booster universe shows 99–101%), a ticket's EV is the product of its legs' VF.

| Cell | Ticket-legs | Per ticket | hit | ask | VF | Drag (log-EV/ticket) |
|---|---|---|---|---|---|---|
| **NBA `*PROT` YES < 96c** | 1,047 | 4.9 | .834 | .888 | **0.939** | **−0.306** |
| **NBA std YES prop** | 973 | 4.5 | .800 | .845 | **0.947** | **−0.248** |
| **NCAAB game line** | 1,173 | 5.5 | .835 | .863 | **0.967** | **−0.184** |
| **NFL `*PROT` YES < 96c** | 40 | 0.2 | .475 | .846 | **0.561** | **−0.107** |
| NHL NO ceiling | 1,589 | 7.4 | .862 | .865 | 0.997 | −0.023 |
| NHL game line | 169 | 0.8 | .840 | .859 | 0.978 | −0.018 |
| NFL game line | 39 | 0.2 | .872 | .852 | 1.024 | +0.004 |
| NHL std YES prop | 26 | 0.1 | .654 | .608 | 1.075 | +0.009 |
| NBA `*PROT` YES ≥ 96c | 98 | 0.5 | 1.000 | .976 | 1.024 | +0.011 |
| NFL NO ceiling | 250 | 1.2 | .888 | .872 | 1.018 | +0.021 |
| NBA NO ceiling | 2,410 | 11.2 | .889 | .887 | 1.002 | +0.027 |
| NFL std YES prop | 43 | 0.2 | .953 | .778 | 1.226 | +0.041 |
| NBA game line | 337 | 1.6 | .902 | .866 | 1.042 | +0.064 |

- The drags sum to −0.709 per ticket, so the average ticket returned **e^−0.709 = 0.49** of its at-ask EV before any fill markup.
- Sub-96c `*PROT` YES alone accounts for −0.413, a factor of 0.66.
- NBA std YES and NCAAB account for a further 0.78 × 0.83.
- Every class that is legal under the current standing orders (NO ceilings, game lines, 96c+ PROT floors) has VF ≥ 0.98 in every core sport.

**NBA std YES caveat:** this cell looks much worse ticket-weighted (−4.5 pp) than as unique legs (−0.3 pp in §2). The difference is leg reuse (§5.3), not a bad cell. Standard YES player props are no longer allowed, because the standing orders make *PROT mandatory on every YES player prop.

### 4.3 Which cells killed near-miss tickets

| Cell | Sole miss on 1-miss tickets | Misses on 2-miss tickets |
|---|---|---|
| NBA NO ceiling | 5 | 15 |
| NBA `*PROT` YES < 96c | 5 | 2 |
| NBA std YES | 4 | 5 |
| NCAAB line | 2 | 3 |
| NHL NO ceiling | 2 | 17 |
| NFL NO ceiling / NFL line / NHL line / NHL std YES | 0 | 2 / 1 / 1 / 2 |

NO ceilings miss in proportion to their volume (11.2 NBA and 7.4 NHL legs per ticket) at fair prices. A rescue rule aimed at them would only shorten tickets. It would not raise value per dollar, because their VF is about 1.0.

---

## 5. Failure modes by sport

### 5.1 NBA (191 tickets, 3,008 unique legs)

1. **Sub-96c `*PROT` YES floors.** −5.3 pp on 623 unique legs. Worst band is 90–96c (−6.6 pp, z −2.5). The cell drags ticket log-EV by 0.306.
2. **Leg reuse.** Hit−ask by number of uses: 1 use +0.3 pp, 2–3 uses −0.4 pp, 4+ uses **−5.1 pp** (214 legs, 1,090 ticket-legs). One leg appeared on 15 tickets.
3. **Root-cause tags on 1,336 NBA missed legs:**
   - variance: 644;
   - model–market disagreement: 427;
   - ref, goalie or pace: 145;
   - injury: 64;
   - blowout benching: 40;
   - projection error: 16.

   Because "disagreement" is the second-largest tag, the model's own disagreement with the market (§3.2) shows up as a miss cause.
4. **No-fix zone.** NO ceilings at 85c+ are fair in every band. CLA-423, 424, 438, 439, 440 and 441 found no micro-stat rescue.

### 5.2 NFL (42 tickets, 220 unique legs, about 40 games)

1. **`*PROT` YES floors under 90c: 37 of 59** against an ask of 0.828. The NFL cell has the worst VF in the study (0.561 on ticket-legs). The legs come from 7 games over Dec 21–26: yardage floors on quarterback-bust and script-dependent games (CLA-410, CLA-321).
2. **NO ceilings** are short early (−2.8 pp, 371 legs) and on their ask late. They are not a fix target.
3. **Root-cause tags:** model–market disagreement 408, variance 189. Disagreement leads here, which is consistent with the NFL model trailing the market on yardage.

### 5.3 Leg reuse across all sports (`res_reuse*.json`)

| Times a leg appeared | Unique legs | Ticket-legs | hit | ask | Δ pp | Ticket-legs missed |
|---|---|---|---|---|---|---|
| 1 | 3,037 | 3,037 | .862 | .864 | −0.1 | 418 |
| 2–3 | 1,142 | 2,727 | .867 | .876 | −0.9 | 371 |
| 4–6 | 365 | 1,705 | .858 | .885 | −2.8 | 236 |
| 7+ | 82 | 725 | .817 | .862 | −4.5 | 149 |

- **By period:** 4+ uses cost −2.7 pp to Dec 15 and −3.5 pp after.
- **Without sub-96c PROT:** 4+ uses cost −2.6 pp.
- **Among sub-96c PROT legs:** 2–3 uses cost −10.3 pp.
- **By sport:** NBA 4+ uses −5.1, NCAAB −3.3, NHL +0.5, NFL 4+ uses 5 legs at −27.1.

**Mechanism:** a heavily reused leg is the builder's most confident pick, so when it misses it kills many tickets at once. The pattern is that this confidence was not justified by the price.

**Example:** on Nov 28 (NCAAF rivalry week), five favourites' moneyline YES legs (ORE, PITT, ALA, SMU, SCAR) were each reused on 3–6 tickets, and all were tagged `model_market_disagreement` misses.

The production caps from Dec 26 (BP-87: NO legs on at most 1 ticket per slate, YES legs on at most 2) cap reuse at the level where Δ is still about 0. **Keep them.**

### 5.4 NHL (116 tickets, 764 unique legs)

- The healthiest sport. Ticket-legs are within 0.3 pp of their ask.
- NO ceilings are +1.2 pp unique and +1.5 pp at 85c+ (z 0.9–1.1).
- Game-line NO legs are −2.4 pp; the tail-total subset is positive (§6.2) and the spread subset negative.
- Root-cause tags: variance 302, ref/goalie/pace 133.
- No NHL `*PROT` series exists, so NHL can supply only NO ceilings and game lines.

### 5.5 NCAAB (102 tickets; excluded from live tickets)

- YES lines −3.9 pp unique and −4.7 pp at 85c+.
- In the offered panel, total YES is −2.3 pp (z −2.0) and `cal_p` Brier is worse than the mid on every family.
- The exclusion is justified by these numbers. **Do not use `--include-ncaab`.**

### 5.6 NCAAF (43 unique placed legs)

- YES lines went 23 of 24 against a 0.861 ask; NO lines (alt spreads) went 15 of 19 against 0.875.
- The counterfactual file adds the Nov 28 moneyline cluster described in §5.3.
- The sample is too small for a rule. The reuse cap already covers that cluster.

### 5.7 MLB

No graded Kalshi or Dabble MLB legs exist for this window, because it is the offseason. The by-sport rules below carry an MLB placeholder: tail totals keyed on park factor and the starter, with no threshold until spring data exist.

---

## 6. Fixes, two-sided counterfactuals and chronological checks

### 6.1 F1 + NCAAB exclusion: ticket replay (`res_ticket_fix_replay.json`)

**Rule:** drop every leg that is a sub-96c `*PROT` YES floor or NCAAB. In live use the rule would *switch* to a different player or game, never to a tighter rung of the same player. The replay simply removes those legs.

| Window | Tickets | Clean before → after | ≤1 miss before → after | Expected clean at ask before → after | Legs/ticket | Median multiple | Gross $ back at 1/Πask ($1 per ticket) |
|---|---|---|---|---|---|---|---|
| All, Dec 1–25 | 215 | 1 → **19** | 19 → **52** | 6.93 → 15.10 | 38.3 → 27.7 | 193x → 52x | $1.89 → $145.40 |
| ≤ Dec 15 | 108 | 1 → 5 | 9 → 26 | 4.50 → 7.82 | 33.4 → 23.9 | 176x → 52x | $1.89 → $26.03 |
| Dec 16–25 | 107 | 0 → 14 | 10 → 26 | 2.43 → 7.28 | 43.3 → 31.6 | 336x → 54x | $0.00 → $119.37 |

**Two-sided reading:**
- Removing the flagged legs rescues 26 tickets: every miss on them was a flagged leg. 7 of those were pure-NCAAB or pure-flagged tickets that would not have existed.
- After the fix, realized clean tickets (19) are close to the at-ask expectation (15.1). The fix brings tickets back to fair; it does not create edge.
- The gross return is an **upper bound**. It prices each counterfactual ticket at 1/Πask and ignores the combo fill-to-fair markup (CLA-295: value ratio = Π(mid/ask) × fill_to_fair). The dollar figure is dominated by a handful of long tickets. Report hit counts, not dollars, as the result.
- **Leakage warning:** the 96c cut was found on Dec 21–26 legs (CLA-276 and CLA-296), which are inside the late window. The early window has only 12 sub-96c PROT legs, so this replay is not an out-of-sample test of F1. The Dec 27 tickets carry the pre-registered forward check, and they stay sealed.

### 6.2 F3: independent extreme tail-total NO boosters (`res_rules_wf.json`, `res_placed_bands.jsonl`)

**Selection:** placed game-total and team-total NO legs at ask ≥ 85c in NBA, NHL, NFL and NCAAF.

| Window | n | G | hit | ask | Δ pp | z (game) |
|---|---|---|---|---|---|---|
| ≤ Dec 15 | 48 | 31 | .958 | .901 | +5.7 | 1.53 |
| Dec 16–26 | 59 | 35 | .966 | .891 | +7.6 | 2.44 |
| **Pooled** | **107** | ~66 | **.963** | **.896** | **+6.7** | ≈ 2.3 (binomial) |

- **By series:** NBA TOTAL 41/43, NBA TEAMTOTAL 26/27, NHL TOTAL 28/29, NHL TEAMTOTAL 2/2, NFL TOTAL 4/4, NFL TEAMTOTAL 1/1, NCAAF TOTAL 1/1.
- **Offered-side check:** the only tracked offered total is NCAAB total NO, at −1.0 pp. The NBA/NHL/NFL lead cannot be checked two-sided, and NCAAB totals do not share it.
- The 80–85c tail-total band flips sign between halves (−10.7 then +7.7 pp, n 31 and 39). Keep the band at 85c+.
- **Booster arithmetic:** a 92c leg with VF 1.075 raises a ticket's EV by 7.5%. Shrunk halfway toward VF 1.0, the gain is about +3.7%. A dead leg (VF 0.94, the sub-96c PROT figure) costs 6%. Replacing one sub-96c PROT floor with one tail-total NO leg is therefore worth roughly +10–14% EV per swap in-sample.
- **Verdict:** shadow lead. It agrees with CLA-298 (z 1.9) and CLA-344 (whistle NO Over lead, z 2.4), but every look is below t 3.0. Filters per the standing order (goalies, xG and referees for NHL) are not testable on these 107 legs.

### 6.3 Negative control: alt-spread NO at 85c+ (non-NCAAB)

| Window | n | hit | ask | Δ pp | z |
|---|---|---|---|---|---|
| ≤ Dec 15 | 45 | .911 | .900 | +1.1 | 0.24 |
| Dec 16–26 | 66 | .833 | .888 | −5.5 | −1.07 |

- The late losses are NBA 1H spreads (3/5), NFL spreads (3/5) and NHL spreads (10/13).
- **Do not treat alt spreads as boosters.** Spread tails are script-dependent and correlated with same-game player legs. Totals NO are less so.
- This agrees with CLA-397 ("totals NO +5.6 pp, not spreads").

### 6.4 Other candidate rules checked chronologically (all null)

| Rule | ≤ Dec 15 (n, Δ) | Dec 16–26 (n, Δ) | Verdict |
|---|---|---|---|
| NO ceilings 85c+, all core sports | 1,449, +0.8 | 1,243, +0.5 | Fair. Keep as the backbone; no change |
| Std YES props (any sport) | 994, +1.0 | 417, −2.6 | Already disallowed (*PROT mandatory) |
| Game-line YES 90c+ (non-NCAAB) | 31, +0.7 | 24, −4.5 | Null, small |
| Sport-cell gate (drop cells with early Δ ≤ −2 pp and n ≥ 30: NCAAB YES, NFL NO ceiling, NHL line NO) | — | Late Δ of the dropped cells: 0.0, −0.3, −0.9 | **Does not persist.** No sport-level gate |

---

## 7. Dabble 16-leg accuracy by sport (`res_dabble_sport.json`)

902 graded in-slip legs on 74 slips, Oct 21–Dec 11. `pf` is the logged leg probability; `q` is the Dabble no-vig, recorded on 562 legs.

| Sport | Legs | Slips | hit | pf | Δ vs pf | hit on q-rows | q |
|---|---|---|---|---|---|---|---|
| NBA | 462 | 61 | .636 | .646 | −0.9 | .682 | .646 |
| NHL | 402 | 47 | .701 | .695 | −0.1 (mean over rows with pf) | .709 | .696 |
| NFL | 38 | 3 | .711 | .729 | −1.8 | — | — |
| **All** | 902 | 74 | .669 | .671 | −0.6 | .698 | .675 |

| Sport \| side | n | hit | pf | Δ pp |
|---|---|---|---|---|
| NBA less | 367 | .638 | .661 | −2.4 |
| NBA more | 95 | .632 | .578 | **+5.9** |
| NHL less | 314 | .710 | .721 | −1.8 |
| NHL more | 88 | .670 | .595 | **+6.7** |

**Stat cells with n ≥ 25:**
- NBA double-double: 42 legs, +5.2 pp.
- NHL goals: 32 legs, +5.2 pp.
- NHL points: 116 legs, −5.6 pp.
- NBA threes: 186 legs, −4.0 pp.
- The rest are within ±4.5 pp.

**Period split:**
- NBA ran −5.1 pp through Nov 30 (pre-blend era), then +6.5 pp in December (174 legs).
- NHL ran −1.8 pp, then +1.7 pp.

**Findings:**
- At a 0.669 average leg, P(16 of 16) = 0.669^16 = **0.0016**. An all-NHL slip at 0.701 gives 0.0034.
- Dabble legs are calibrated in every sport, so sport is not a selector. The lever is the per-leg probability: rank by `p` (CLA-392; CLA-393 found Dabble mid ≥ 0.965 hits about 95%).
- The +6 pp "more" side result appears in both NBA and NHL, on 183 legs combined. It comes from one look of about 30 and is not walk-forward-tested. Log it as a **shadow lead**: count rank position by side and grade it forward.
- Dabble stays exactly 16 legs. NHL slates still wait for the 2:30 PM PT goalie and injury reports.

---

## 8. Combo multiplier efficiency by sport

**Decision quantity per leg: VF = P(hit) / ask, using the mid as P (CLA-274/281).** The booster universe shows that independent legs are paid at 99–101% of 1/ask. Adding a leg therefore multiplies ticket EV by about VF × (fill factor), and it adds an expected miss of 1 − P.

**Rule:** a leg earns its place only if its as-of cell VF ≥ 1.00 and it is independent of the other legs (different game, or a pair shown independent at the mid; CLA-348).

As-of cell VF from §2 and §4.2, unique-leg basis:

| Tier | Cells (VF) |
|---|---|
| **Accept** | NBA NO ceiling (1.00–1.01); NHL NO ceiling (1.01–1.02 at 85–95c); NFL NO ceiling 85c+ (≈1.00); `*PROT` YES ≥ 96c, NBA and NFL (1.02–1.03, fair); tail-total NO 85c+ in NBA/NHL/NFL (1.07 in-sample, shadow) |
| **Neutral** | Core game-line YES 85–90c (≈1.00) |
| **Reject** | `*PROT` YES < 96c: NBA 0.93–0.95, NFL 0.76–0.90. Alt-spread NO 85c+, late window (0.94). All NCAAB (0.95–0.97, already excluded live) |

**Half-spread cost (CLA-295):** protected floors cost 1.8% (NBA) and 2.1% (NFL) of fair price per leg, against 0.7–1.3% for game lines. Even a perfectly calibrated sub-96c PROT floor starts about 1 pp behind a game-line booster.

---

## 9. Implementable spec (shadow only)

### 9.1 Feature definitions

| Feature | Definition (computed pre-bet from the quote snapshot used for the ticket) |
|---|---|
| `sport` | Lower-case league from the series prefix. `cbb` maps to `ncaab`, `cfb` to `ncaaf`. Reject any value outside {nba, nfl, nhl, ncaab, ncaaf, mlb} |
| `cls` | `prot_floor_yes` if the series contains PROT and side = yes. `game_line` if the series contains GAME, SPREAD, TOTAL, WINMARGIN, 1H or 1Q. `prop_no_ceiling` for other NO legs. `std_prop_yes` for other YES legs |
| `p_leg` | Executable mid `(bid + ask) / 2`, falling back to the ask. The model's `cal_p` is not used (§3.2) |
| `half_spread_cost` | `ln(ask / mid)` |
| `prot_yes_sub96` | `cls == prot_floor_yes and ask < 0.96` |
| `tail_total_no85` | `cls == game_line and side == no and "TOTAL" in series and ask >= 0.85 and sport != ncaab` (includes TEAMTOTAL) |
| `spread_no85` | `cls == game_line and side == no and series has SPREAD or WINMARGIN and ask >= 0.85` |
| `uses_on_slate` | 1 + number of earlier same-slate tickets holding the same PROT-stripped `ticker:side` |
| `reuse_over_cap` | `uses_on_slate > 2` for YES, `> 1` for NO (the BP-87 caps) |
| `vf_cell_asof` | (Σy + 20·VF₀) / (Σask + 20) over unique placed legs in the same `sport × cls × side × ask band`, using games strictly before the slate date. VF₀ = 1.0. The pseudo-count of 20 shrinks small cells |
| `ticket_exp_miss` | Σ(1 − `p_leg`) |
| `usd_back_per_usd` | posted multiple × Π`p_leg` (dollars back per $1 staked, all legs must hit) |

### 9.2 Shadow rules (log only; nothing blocks)

```
for each candidate ticket T on slate S (pre-bet, after injury checks):
  for each leg L in T:
    flags = {prot_yes_sub96, live_excluded_sport (ncaab), yes_prop_not_prot,
             reuse_over_cap, tail_total_no85, spread_no85}
    if non_core_sport or live_excluded_sport:          action = drop
    elif prot_yes_sub96 or yes_prop_not_prot or reuse_over_cap:
        action = switch
        # replace with, in order:
        #   (a) the same player on a 96c+ *PROT rung, only if it is a SAFER (lower) rung;
        #   (b) a different player's 96c+ *PROT floor;
        #   (c) an independent tail_total_no85 leg from an unused game;
        #   (d) a 85c+ NO ceiling on a different player.
        # Never a tighter rung on the same player. If the safer rung is capped, switch player.
    else: action = keep
  log leg rows (cla452.sport_leg_shadow.v1) and the ticket row (cla452.sport_ticket_shadow.v1)
  with counterfactual P(clean) and fair multiple after rules
```

The prototype is `CLA-452_scripts/by_sport_shadow.py`. It is standalone, imports nothing from production, and was not executed in this runner.

### 9.3 Shadow-output schemas

**`cla452.sport_leg_shadow.v1`** (one row per leg, written before placement):

```json
{"schema":"cla452.sport_leg_shadow.v1","slate_date":"YYYY-MM-DD","ticket":"<label or id>","ticker":"KX...","side":"yes|no",
 "sport":"nba","cls":"prot_floor_yes","series":"KXNBAPTSPROT","ask":0.93,"mid":0.925,"p_leg":0.925,
 "half_spread_cost":0.0054,"uses_on_slate_incl_this":1,"vf_cell_asof":0.951,
 "flags":{"non_core_sport":false,"live_excluded_sport":false,"prot_yes_sub96":true,"yes_prop_not_prot":false,
          "reuse_over_cap":false,"tail_total_no85":false,"spread_no85":false},
 "shadow_action":"switch","switch_candidate":{"ticker":"KXNHLTOTAL-...","side":"no","ask":0.92} ,
 "quote_ts":"ISO-8601","graded":null}
```

**`cla452.sport_ticket_shadow.v1`** (one row per ticket):

```json
{"schema":"cla452.sport_ticket_shadow.v1","ticket":"...","stake_usd":2.50,"n_legs":24,
 "legs_by_sport":{"nba":14,"nhl":8,"nfl":2},"n_prot_yes_sub96":5,"n_reuse_over_cap":0,"n_tail_total_no85":2,
 "exp_miss_mid":3.1,"p_clean_mid":0.041,"posted_multiple":21.4,"usd_back_per_usd_if_all_hit_mid":0.88,
 "cf_after_rules":{"n_legs":19,"p_clean_mid":0.072,"fair_multiple":13.9},"verdict_shadow":"WARN"}
```

Grading is appended later as `graded: {y, settled_ts}`, only once the holdout is released.

### 9.4 Promotion criteria (all must hold; Blaine signs off)

1. **Forward window.** At least 10 slates after the release of the Dec 27+ holdout. One untouched slate block stays sealed as a final holdout.
2. **F1.** On *unique* forward sub-96c `*PROT` YES legs (NBA and NFL pooled), hit − ask ≤ −3 pp with **game-clustered t ≤ −3.0**, and 96c+ PROT legs not below their ask (Δ ≥ −1 pp). Paper-test on single contracts first.
3. **F3.** Forward tail-total NO 85c+ legs with Δ ≥ +2 pp and game-clustered t ≥ 3.0, separately in NBA and NHL. NFL is pooled until it reaches 30+ games. NHL legs must also pass the goalie, xG and referee screen.
4. **Ticket level.** Shadow `usd_back_per_usd` after rules ≥ before rules on at least 60% of forward tickets. Realized clean tickets after rules must not fall below the at-mid expectation (binomial lower tail p > 0.05).
5. **Ledger.** Every variant is counted in the multiple-testing ledger. As of this brief that is about 340 looks (§10), so the Bonferroni-equivalent bar is about |z| 3.6. Forward t ≥ 3.0 on pre-registered rules is the operating bar.
6. **Order.** Backtest 05 stays first. No live use before Blaine says yes.

---

## 10. Maya's red-team audit

- **Multiple testing.** About 340 looks: 18 placed cells × 5 sub-panels, 15 offered cells × 6, 70 band cells, 8 rules × 4 windows, 25 reuse cells, about 30 Dabble cells and 3 replays.
  - No contrast clears |z| 3.6.
  - The degenerate z values (4.8–5.0) on 96c+ PROT come from all-hit cells. The exact binomial (p = 0.10) is the right number, and it is not significant.
- **Ticket-weighted z values are inflated.** Reused legs make tickets correlated, so `z_tk` in `res_ticketleg_cells.jsonl` is not a valid test. Use the unique-leg, game-clustered numbers in §2.
- **Leakage.** The 96c cut came from Dec 21–26 data, the same window where most PROT legs live (687 of 699 sub-96c legs are in the late window). F1 has no out-of-sample confirmation in this study. The tail-total lead holds in both halves, but the halves are not independent of how the builder chose totals.
- **Protected settlement.** Under `rules_secondary` (CLA-295), protected contracts resolve to the pre-game fair price on a first-half-only appearance. How `wf_plc` codes `y` for such legs is not verified here. If some were coded 0, the sub-96c gap is overstated. Verify this before promotion.
- **Selection bias in the offered panel.** The tracker covers NBA props, NCAAB lines and NHL points. It has no NBA or NHL game totals and no NFL legs, so the NBA/NHL tail-total two-sided check is missing.
- **Dollar figures in §6.1** are upper bounds at 1/Πask. Real combo fills price below fair (fill-to-fair of about 0.6–1.0). Use hit counts.
- **Proxy-price trap.** All leg Δ values are against the ask. Against the mid, which is better calibrated, cells move about +0.3 to +0.5 pp toward zero. That does not change any sign above.
- **Dabble.** NFL has 38 legs on 3 slips; NCAAF and NCAAB Dabble legs are not graded in CLA-088. The "more"-side lead could be a pre-December blend artifact: NBA was −5.1 pp in November and +6.5 pp in December.

---

## 11. Recommendations (research only; nothing changes without Blaine's yes)

1. **For Blaine's decision:** shadow-log F1 from the next slate. Every sub-96c `*PROT` YES floor gets `switch` (a different player's 96c+ floor, or an independent tail-total NO leg, or an 85c+ NO ceiling; never a tighter rung). Grade it when the holdout is released. In production, `preplacement_gate.py:4133` ranks `*PROT` YES first with no price floor.
2. **Keep the BP-87 reuse caps** (YES legs on at most 2 tickets per slate, NO legs on at most 1). Reuse at 4+ tickets cost −2.6 to −5.1 pp. This mostly matters for NBA.
3. **Keep NCAAB off live tickets.** It runs −2.9 pp per leg on tickets and −3 to −6 pp in selection.
4. **Queue for Devon:** a two-sided tail-total panel for NBA and NHL totals, meaning offered *and* placed legs from the prewarm pool archive through Dec 26, so F3 can be judged against the offered universe. **Queue for Maya:** verify how `wf_plc` codes `y` on protected-settlement legs.
5. **Drop the model-below-ask filter as a selection signal** (research recommendation; it is a live-model change, so it needs Blaine's yes). It rejects winners and losers at the same rate. Keep it only as a logged diagnostic.
6. **Dabble:** keep exactly 16 legs, ranked by probability (the mid where available), with no sport quota. Log rank by side to test the "more"-side lead forward.

---

## 12. Files

- Report: `research/claude_architect/reports/cla-452_failure_mode_and_post_mortem_review_by_sport.md`
- Extracts and results: `research/claude_architect/reports/CLA-452_scripts/`
  - `tickets.jsonl`
  - `res_placed_cells.jsonl`, `res_placed_bands.jsonl`, `res_rules_wf.json`
  - `res_offered_cells.jsonl`
  - `res_ticket_sport.json`, `res_ticketleg_cells.jsonl`
  - `res_reuse.json`, `res_reuse_split.json`
  - `res_ticket_fix_replay.json`
  - `res_dabble_sport.json`
  - `by_sport_shadow.py` (untested prototype)
  - `README.md` (programs and conventions)
- Production line numbers refer to `research/live_snipe/preplacement_gate.py` (4,219 lines) as read at 10:46 PM PT, Dec 27.
