# CLA-417 — Failure-mode and post-mortem review: rebound-chance conversion %

**Worker:** Claude Architect, worker 6 · **Written:** 2026-12-27, 21:42–22:20 PT · **Catalog item:** NBA-01 (`research/discovery/niche_micro_stats_catalog.md:55`)
**Status:** research only. Nothing here is promoted. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database and no Dec 27+ result was opened.
**Scripts and extracts:** `research/claude_architect/reports/CLA-417_scripts/` (`README.md` has every program as run; `cla417_reb_postmortem.py` is a port that was **never executed** because `python3` is refused in this runner).

---

## 0. Bottom line

1. **Conversion % does not explain our rebound failures in a way we could have seen before the bet.** I took all 916 distinct rebound legs placed on Kalshi tickets from Dec 1 to Dec 26 (103 misses). Every pre-bet conversion feature I tested missed the forward bar by a wide margin: low or high conversion versus position, hot or cold last-5 conversion, and cushion. Their |z| ran 0.1 to 1.3 against the ask (section 5.1). Not one of them would have turned a single lost ticket into a winner (section 5.2).
2. **The misses are conversion draws that happen inside the game.** I split each placed miss exactly into minutes, chance volume and conversion. Conversion accounts for 68% of the shortfall on standard YES floors, 80% on *PROT YES floors and 71% of the excess on NO-ceiling busts. Chance volume accounts for only 3–15%, because players were on the floor for about the usual 65 chances per 36 minutes. Prior conversion does not carry into tonight's conversion (CLA-138: r = −0.016), so this part of the miss can't be predicted from the stat.
3. **Rebound legs are not where tickets die.** On Dec 1–25 they were 17.2% of placed ticket-legs but 15.0% of misses. On Dec 26 they were 39.7% of legs and 36.7% of misses. An oracle that deleted every missed rebound leg would have flipped only **11 of 258 lost tickets**, because the rest also missed non-rebound legs.
4. **Three fixes would have raised ticket hit rates. None of them is a conversion feature:**
   - **F1, the protected price band (already known; reaffirmed).** *PROT rebound YES floors at a protected ask of 90–96c hit 85.3% against 92.4% (−7.1 ± 2.9 pp, 109 legs, game-clustered). They were under the ask on 5 of 5 dates. They caused the only rebound-only ticket losses of Dec 1–25: the four D25 ladder tickets that died on Antetokounmpo 8+ at 90c. Moving to a 96c+ Protected rung, or switching to another player, flips those 4 tickets. This is the CLA-394 G1 gate. Conversion features don't sharpen it (section 6.1).
   - **F2, wave exposure.** Six of the 38 Dec 26 tickets lost **only** to the same five standard NO rebound ceilings at 84–87c. Each of those five legs sat on 8–11 of the 34 priced tickets. One bad cell (NO 85–90c went 11 of 17 against 0.869) sank the whole wave.
   - **F3, stale-model NO ceilings.** On Dec 26 every rebound feature was at least 5 days stale (5–6 days for almost every player), because no box scores were on disk for Dec 22, 23 or 26. NO ceilings that the stale ladder rated at least 5 pp safer than the ask went 22 of 29 (ask 0.842, −8.3 pp) and carried 45 missed ticket-legs. On Dec 3–25 tracker legs the same "model safer" NO class hit at its ask (−1.2 ± 1.5). The model's extra confidence was never an edge. It was a stale-role signal, and ranking by it put these legs on many tickets.
5. **Deliverables:**
   - a three-way miss tag (`CONVERSION_DRAW / MINUTES_SHOCK / EARLY_EXIT / CHANCE_VOLUME`) to replace the generic "variance" label in the post-mortem ledger;
   - a pre-bet shadow schema (`cla417.reb.prebet.v1`) that carries F1–F3 and logs the conversion features without acting on them;
   - promotion rules: forward t ≥ 3.0 on data opened only after Blaine approves, with Dec 27+ kept sealed as the untouched holdout.

---

## 1. Scope, data and leakage controls

**Sport scope.** NBA only. Rebound-chance conversion is an NBA tracking stat. The other five core sports have no rebound market, so tail totals are covered only through prior team-level nulls (section 7.3). No soccer, tennis or UFC data was touched.

| Source | What it gave | Rows used |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | every placed ticket-leg Dec 1–25 (ask, result, actual, ticket miss count) | 8,440 ticket-legs, 222 tickets with graded legs |
| `data/real_kalshi_combos.jsonl` `leg_grades` | Dec 26 tickets; last grading row per tag; any ticket with a Dec 27+ leg dropped by **ticker date token** (not `slate_date`, see CLA-396) | 1,727 ticket-legs, 38 tickets |
| `CLA-138_scripts/legs138x.jsonl` | as-of conversion features per leg, built from games strictly before the leg date (tracker legs Dec 3–25 and placed *PROT legs Dec 21–25) | 3,932 legs |
| `CLA-228_scripts/fwd_dec26.jsonl` | the same features for Dec 26 legs, built from games through Dec 25 | 118 legs |
| `CLA-228_scripts/hist228.jsonl` | realised on-floor seconds, rebound chances and rebounds per player-game (Oct 20–Dec 25; Dec 22–24 missing) | 7,605 player-games |
| `research/loss_autopsy/counterfactuals_all.jsonl` | the pipeline's own missed-leg and passed-winner rows | 303 rebound missed legs, 1,983 passed winners |
| `CLA-228_scripts/dabble_reb_legs.jsonl` | graded Dabble rebound legs | 59 legs |

**Leakage controls.**
- Features come from earlier games only, using the CLA-138 rule.
- Outcomes are used only to grade.
- The rules are frozen from CLA-138, CLA-228 and CLA-323, except for two new cuts that I declared before running them: ±0.2 on log conversion versus position, and rung / mean < 1.5 for NO. Both are counted in the multiple-testing ledger (section 11).
- Chronological checks: Dec 3–15 against Dec 16–25 on tracker legs, and Dec 26 as a forward day after Dec 1–25.
- Dec 26 is not a clean holdout: CLA-228 and CLA-323 already examined two of these flags on it.
- No game on or after Dec 27 was opened.

**Join coverage.** 648 of 916 placed legs matched a feature row.
- *PROT: 240 of 248.
- Standard: 368 of 668.
- Unmatched legs are mostly Dec 1–2 (before the feature panel starts) and legs whose tracker row failed the 5c width rule.
- Unmatched legs are never flagged, so every rule result here is conservative about how many legs it touches.

**Box-score coverage.** 582 placed legs on Dec 1–25 have a realised box row. Dec 22–23 and Dec 26 have none on disk.

---

## 2. Failure inventory: where tickets actually died

| | Dec 1–25 | Dec 26 |
|---|---|---|
| Tickets with graded legs | 222 | 38 |
| …with at least one rebound leg | 168 | 36 |
| Won at settlement (no missed leg) | 2 | 0 |
| Lost with at least one rebound miss | 114 | 32 |
| Lost **only** to rebound misses | 4 | 7 |
| …of which single-miss | 4 | 1 |
| Ticket-legs total / rebound | 8,440 / 1,455 (17.2%) | 1,727 / 685 (39.7%) |
| Misses total / rebound | 1,203 / 180 (15.0%) | 248 / 91 (36.7%) |
| Mean legs per ticket / rebound legs per ticket | 38.7 / 6.8 | 45.5 / 19.1 |
| Median share of ticket log-probability (from asks) on rebound legs | 12.8% | 44.6% |
| Mean ticket probability from the product of asks | 3.26% | 2.15% |

A rebound leg misses no more often than the average leg. What changed on Dec 26 is how much of each ticket was rebounds: 19 legs per ticket, carrying 45% of the ticket's priced risk. The four rebound-only losses on Dec 1–25 are the same leg on four ladder tickets (section 6.1). Of the seven on Dec 26, six were the same NO-ceiling cluster (section 6.2).

`legs_all.jsonl` `ticket_won` counts cash-outs as wins (memory note on ledger traps). Every count above uses leg results instead.

---

## 3. Calibration of placed rebound legs by class and price band (Dec 1–26, unique legs)

Game-clustered standard errors. `tk legs` = ticket-legs carrying the class.

| Class | Ask band | n | tk legs | Hit | Ask | Hit − ask (pp) | SE | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| *PROT YES | 96c+ | 49 | 174 | 1.000 | 0.976 | +2.4 | 0.6 | 0.0007 |
| *PROT YES | 90–96c | 113 | 424 | 0.858 | 0.924 | **−6.5** | 3.1 | 0.1257 |
| *PROT YES | 85–90c | 48 | 156 | 0.896 | 0.873 | +2.3 | 4.2 | 0.0939 |
| *PROT YES | <85c | 38 | 65 | 0.842 | 0.812 | +3.0 | 7.2 | 0.1377 |
| std NO | 96c+ | 21 | 38 | 0.952 | 0.976 | −2.4 | 4.5 | 0.0445 |
| std NO | 90–96c | 175 | 333 | 0.954 | 0.921 | +3.4 | 1.7 | 0.0450 |
| std NO | 85–90c | 124 | 343 | 0.895 | 0.872 | +2.3 | 2.6 | 0.0937 |
| std NO | <85c | 73 | 135 | 0.753 | 0.784 | −3.1 | 5.8 | 0.1838 |
| std YES | 90–96c | 137 | 179 | 0.912 | 0.922 | −0.9 | 2.3 | 0.0803 |
| std YES | 85–90c | 85 | 134 | 0.859 | 0.873 | −1.4 | 3.4 | 0.1208 |
| std YES | <85c | 51 | 110 | 0.765 | 0.775 | −1.0 | 6.6 | 0.1651 |

(Two std YES legs at 96c+ both hit.) This table reproduces CLA-324's protected-band numbers: 0.96+ went 48 of 48 there and 49 of 49 here; 0.90–0.96 was −6.5 there and −6.5 here. Only one placed rebound class runs significantly under its ask, and it is a **price-band** class, not a conversion class. Standard NO ceilings at 85–96c beat their asks by 2–3 pp over the period, yet the Dec 26 losses came from that family (section 6.2).

---

## 4. Why each placed rebound leg missed: exact three-way decomposition

For each missed leg with a realised box row I used the CLA-138 identity. Here `s` is realised on-floor seconds, `se` = as-of 20-game minutes × 60, `re` = 65/2160 chances per second, `ce` = as-of shrunk conversion `c20s`, `ra` = realised chances per second, and `ca` = realised conversion:

```
rebounds − expected = (s − se)·re·ce   [minutes]
                    + s·(ra − re)·ce   [chance volume]
                    + s·ra·(ca − ce)   [conversion]
```

| Placed misses (Dec 1–25, with box) | n (with features) | Minutes | Chance volume | Conversion | Realised conversion vs as-of | Chances / 36 | Seconds / expected |
|---|---|---|---|---|---|---|---|
| std YES floors | 30 (16) | −15.8 reb (29%) | −1.9 (3%) | −36.8 (68%) | 3.8% vs 9.5% | 64.4 | 0.83 |
| *PROT YES floors (Dec 21, 25) | 10 (10) | −5.0 (17%) | −1.1 (4%) | −23.8 (80%) | 2.6% vs 8.6% | 61.7 | 0.88 |
| std NO ceiling busts | 26 (17) | +12.1 (14%) | +12.6 (15%) | +59.0 (71%) | 15.7% vs 10.8% | 72.8 | 1.18 |

The same split by rule classifier (seconds ratio < 0.75 → minutes; else chances per 36 < 55 → chance volume; else conversion):

| | Conversion draw | Minutes shock | Chance volume |
|---|---|---|---|
| std YES misses (30) | 20 | 6 | 4 |
| *PROT YES misses (10) | 8 | 1 | 1 |
| NO busts (26) | 25 | 1 | 0 |

For comparison, hit legs show conversion close to as-of: YES hits realised 12.9% against 11.8% as-of, and *PROT YES hits 12.8% against 12.1%. A typical floor miss is a player who played his usual minutes and saw his usual ~65 chances per 36, then converted 2–4% of them where 8–10% was normal. Concrete *PROT cases from Dec 21:
- Brook Lopez 2+ at 94c: 0 rebounds on 71 chances per 36 in 20 minutes.
- Ryan Dunn (PHX) 2+ at 92c: about 1 rebound (3% conversion) in 18 minutes, exactly his expected minutes.
- Precious Achiuwa 4+ at 90c: 3.8 rebounds of the deficit came from conversion alone.

**What this means for Protection.** Only one of the ten *PROT misses had a minutes ratio under 0.75. None was an early exit (ratio < 0.5) of the kind Protection is meant to cover. This agrees with CLA-323, which found that 6 of 62 floor misses could at most be covered by Protection. Protection on rebound floors pays for itself on scratches and early exits. It does nothing against a cold conversion night, and that is the dominant failure.

**Why this can't be predicted from the stat.** CLA-138 showed three things. Rebounds given chances are close to binomial (dispersion 0.94). Last-5 conversion does not carry over (r = −0.016). Twin conversion correlates 0.995 with rebounds per 36. So the 68–80% conversion share is noise around a rate the ask already contains. Section 5 tests that directly on the placed legs.

---

## 5. Two-sided counterfactuals

### 5.1 Leg level: drop the flagged legs (joined placed legs, Dec 1–26)

**How to read this table:**
- "Saved" = flagged misses, the legs we would have avoided.
- "Passed winners" = flagged hits we would have given up.
- "tk" = ticket-legs.
- "Sole" = tickets on which that leg was the only miss.
- The gap is hit − ask on flagged legs, with a game-clustered SE.

| Rule (side) | Definition | Flagged n | Saved (tk) | Passed winners (tk) | Flagged hit / ask | Gap ± SE (pp) | Rest gap | Sole-miss tickets saved |
|---|---|---|---|---|---|---|---|---|
| THIN (any) | ask ≥ 0.90 and binomial ladder `pbs` < 0.90 | 41 | 7 (14) | 34 (106) | 0.829 / 0.925 | −9.5 ± 5.5 | +0.1 | 0 |
| LOWCONV (YES) | ln(c20s / pos conv) < −0.2 | 60 | 9 (36) | 51 (135) | 0.850 / 0.880 | −3.0 ± 4.6 | −1.8 | 0 |
| HICONV (NO) | ln(c20s / pos conv) > +0.2 | 56 | 8 (26) | 48 (144) | 0.857 / 0.864 | −0.7 ± 4.8 | +2.3 | 0 |
| COLD (YES) | ln(c5s / c20s) < −0.061 | 118 | 12 (22) | 106 (315) | 0.898 / 0.903 | −0.5 ± 2.9 | −2.7 | 0 |
| HOT (YES) | ln(c5s / c20s) ≥ 0.061 | 124 | 17 (43) | 107 (290) | 0.863 / 0.898 | −3.5 ± 3.2 | −1.2 | 1 |
| HOT (NO) | same, on ceilings | 77 | 9 (28) | 68 (203) | 0.883 / 0.881 | +0.2 ± 3.6 | +2.2 | 0 |
| CUSH < 2 (YES) | mean20 / rung < 2 | 216 | 28 (63) | 188 (505) | 0.870 / 0.881 | −1.0 ± 2.5 | −3.3 | 4 |
| CUSH < 3 (YES) | mean20 / rung < 3 | 353 | 44 (110) | 309 (879) | 0.875 / 0.897 | −2.2 ± 1.7 | +2.9 (13 legs) | 5 |
| TIGHT (NO) | rung / mean20 < 1.5 | 38 | 10 (34) | 28 (72) | 0.737 / 0.827 | −9.0 ± 8.8 | +3.5 | 0 |
| *reference:* PROT 90–96 | *PROT YES, protected ask 0.90–0.96 | 109 | 16 (62) | 93 (343) | 0.853 / 0.924 | **−7.1 ± 2.9** | +0.2 | 4 |

**Findings.**
- **Every conversion rule is null** (|z| ≤ 1.3; the largest is CUSH < 3 at −2.2 ± 1.7). The HOT/COLD pair also points the opposite way to the CLA-138 hypothesis on YES floors: hot legs ran −3.5 and cold legs −0.5. CLA-228 had already shown the hot flag fails at odd rungs and on Dec 26.
- **The two rules with large flagged gaps (THIN, TIGHT) cost more winners than they save.** THIN gives up 106 winning ticket-legs to remove 14 losing ones and saves no ticket. TIGHT's SE (8.8) is as large as its effect.
- **The cushion gate (CLA-323) behaves as CLA-323 said.** Placed YES legs almost never reach cushion 3 (13 of 366), and when they do they went 13 of 13. Using it as a veto gives up 309 winners to save 44 misses. It is a selection target ("look for the 2+ rung on a player expecting 6+"), not a veto on the legs we actually place.

### 5.2 Ticket level: replay every placed ticket with the flagged legs removed

The payout per $1 uses 1 / product of the remaining asks. That approximates the Kalshi combo price; it is not a fill.

| Rule | Tickets touched | Settled wins (base 2) | Loss → win flips | Payout per $1 on flipped tickets | Legs dropped / of which hits |
|---|---|---|---|---|---|
| none | 0 | 2 | 0 | — | 0 / 0 |
| THIN | 57 | 2 | 0 | — | 125 / 111 |
| LOWCONV (YES) | 95 | 2 | 0 | — | 175 / 137 |
| HICONV (NO) | 62 | 2 | 0 | — | 171 / 145 |
| TIGHT (NO) | 53 | 2 | 0 | — | 106 / 72 |
| **PROT 90–96 (F1)** | 67 | **6** | **4** (all D25) | $3.0, $7.9, $2.3, $5.8 | 438 / 373 |
| drop every rebound leg | 203 | 13 | 11 | $1.3–$6.2 | 2,120 / 1,849 |
| oracle: drop only missed rebound legs | 146 | 13 | 11 (4 Dec 25, 7 Dec 26) | $2.3–$54.4 | 271 / 0 |

Even the oracle that knew the outcomes flips only 11 tickets. None of the conversion rules flips any. **F1 is the only real-time rule that flips tickets.** It reaches 4 of the oracle's 11, all from one leg.

Removing legs is not free. On a fixed stake it lowers the multiplier, and in practice the slot is refilled with another leg. The defensible reading is narrower: F1 removes a class that is overpriced by 7 pp, so any refill at a calibrated price raises ticket probability. The conversion rules remove classes priced at their ask, so a refill gains nothing.

### 5.3 Passed winners: did we leave conversion-identified winners on the table?

Tracker legs from Dec 3–25 (width < 5c, ask ≥ 0.85), split into placed and passed, then by conversion class (date-clustered SE):

| Set | Side | Ask band | n | Hit − ask | Conversion subclasses (gap pp) |
|---|---|---|---|---|---|
| passed | NO | 90c+ | 507 | −1.2 ± 1.4 | HICONV −7.9 ± 4.5 (38) · LOWCONV +0.3 (191) · mid −1.4 (278) |
| passed | NO | 85–90c | 303 | −3.4 ± 1.3 | HICONV −3.3 · LOWCONV −1.6 · mid −4.4 |
| passed | YES | 90c+ | 268 | +0.6 ± 1.6 | HICONV +1.5 · LOWCONV +0.8 · mid +0.1 |
| passed | YES | 85–90c | 206 | +0.6 ± 2.0 | HICONV +1.9 · LOWCONV +1.9 · mid 0.0 |
| placed | NO | 90c+ | 141 | **+4.8 ± 1.1** | HICONV +8.1 (16) · LOWCONV −0.5 · mid +5.6 |
| placed | NO | 85–90c | 88 | +5.7 ± 3.2 | HICONV −3.1 · LOWCONV +12.6 (14) · mid +7.0 |
| placed | YES | 90c+ | 141 | +0.1 ± 1.4 | HICONV +1.6 · LOWCONV −1.5 · mid 0.0 |
| placed | YES | 85–90c | 82 | −4.2 ± 3.7 | HICONV −4.8 · LOWCONV −23.9 (8) · mid −0.8 |

**Reading.**
- On Dec 3–25 the existing NO-ceiling selector picked well. Placed NO legs beat their ask by about 5 pp, while the NO legs it passed on ran 1–3 pp under ask. The losers it dodged outnumber the winners it gave up.
- Conversion class does not mark passed winners. Passed YES legs are at their ask in every conversion cell.
- The one large passed cell (NO, high converter, 90c+, −7.9 ± 4.5) flips sign on placed legs (+8.1, 16 of 16). Pooled, it is about −3 pp, z under 1.
- **No passed-winner fix comes from this stat.**

### 5.4 Rung-to-mean ratio and model-vs-ask disagreement (tracker legs, ask ≥ 0.80)

| NO ceiling rung / mean20 | n | Gap ± SE | Dec 3–15 | Dec 16–25 |
|---|---|---|---|---|
| < 1.3 | 41 | −0.5 ± 6.3 | +4.6 | −3.7 |
| 1.3–1.5 | 175 | −4.1 ± 3.0 | −9.4 | +0.5 |
| 1.5–1.75 | 344 | +1.9 ± 1.4 | −0.4 | +3.8 |
| 1.75–2 | 272 | −0.4 ± 1.3 | −1.1 | +0.1 |
| 2+ | 508 | −1.7 ± 0.9 | −3.3 | −0.5 |

The 1.3–1.5 cell is not stable between halves. The "tight NO ceiling" trap is already in the price.

| Ladder side prob − ask | Placed NO | Placed YES | Tracker NO | Tracker YES |
|---|---|---|---|---|
| ≥ +5 pp (model safer) | 86, −0.4 ± 4.8 | 83, −1.5 ± 5.1 | 371, −1.2 ± 1.5 | 229, +1.5 ± 3.0 |
| within ±5 | 132, +2.7 ± 1.8 | 191, −2.9 ± 2.0 | 671, 0.0 ± 1.1 | 571, −1.2 ± 0.9 |
| ≤ −5 pp (model riskier) | 4, +15 | 33, −7.8 ± 5.4 | 91, −2.7 ± 5.0 | 93, −4.6 ± 4.5 |

When the conversion-based ladder says a leg is safer than the ask, the leg hits **at the ask**. That holds for both sides and both sets, and matches CLA-109's finding that where production `mp` beats the ask by 3+ points, legs hit the ask. When it says a YES floor is riskier, the sign is consistently negative, at about −5 pp with z under 1.5. That is the CLA-138 THIN flag again.

---

## 6. Forensic cases

### 6.1 Dec 25: Giannis Antetokounmpo *PROT 8+ at 90c (`KXNBAREBPROT-26DEC25…-MIAGANTETOKOUNMPO7-8`)

- Carried on 10 tickets, and it was the only miss on four of them (`D25_50`, `D25_100`, `D25_500`, `D25_1000`). Those are the only rebound-only losses of Dec 1–25.
- Pre-bet features: mean20 13.0 (rung/mean 0.62), shrunk conversion 0.209 (+0.63 log versus position), hot +0.02, binomial ladder 0.946. Every conversion feature said "safe". He finished with 7.
- Rule results: **only the price band (F1) catches it.** THIN does not (the ladder said 0.946), LOWCONV does not, and the cushion is under 2 (13 / 8 = 1.6), the same as hundreds of winners.
- With F1 in force, the same exposure could have gone through the 96c+ Protected rung on the same player. The standing rule is to switch players rather than drop to a tighter rung, and that rule would also have applied here.

### 6.2 Dec 26: the NO-ceiling cluster

Five standard NO rebound ceilings at 84–87c accounted for every miss on six tickets (`D26W2B_F80_17X`, `D26W2B_F85_15X`, `D26W3_80_MAX`, `D26W4_100X`, `D26W4_MAX99X`, `D26_COS089_20`):

| Leg | Ask | Tickets | Actual | Mean20 | Rung / mean | Ladder (NO side) | Ladder − ask | History stale |
|---|---|---|---|---|---|---|---|---|
| Dyson Daniels NO 12+ | 0.86 | 8 | 14 | 8.25 | 1.45 | 0.920 | +6.0 | 6 days (last game Dec 20) |
| Nic Claxton NO 10+ | 0.85 | 11 | 13 | 4.86 | 2.06 | 0.976 | +12.6 | 5 days (Dec 21) |
| Ace Bailey NO 8+ | 0.85 | 10 | 9 | 4.65 | 1.72 | 0.919 | +6.9 | 6 days (Dec 20) |
| Baba Miller NO 8+ | 0.87 | 10 | 10 | 3.06 | 2.62 | 0.993 | +12.3 | 5 days (Dec 21) |
| Wendell Carter Jr. NO 12+ | 0.86 | 10 | 12 | 8.85 | 1.36 | 0.832 | −2.8 | 5 days (Dec 21) |

- Dec 26 standard NO 85–90c went 11 of 17 (0.647 against an ask of 0.869) across 134 ticket-legs. Over Dec 1–25 the same cell was +2.3 pp. Pooled over Dec 1–26 it is about at its ask, so the class is not mispriced. What hurt was the draw combined with the concentration.
- Four of the five killers were legs where the **stale** ladder rated the ceiling 6–13 pp safer than the ask. On Dec 26, NO legs in that "model safer" state went 22 of 29 against an ask of 0.842 and carried 170 ticket-legs, 45 of them missed. NO legs where the model agreed with the ask went 12 of 13.
- Baba Miller's ceiling sat at 2.6× his 20-game mean, and the market still priced it at only 87c. A market that rates a 2.6× ceiling at 87c is pricing a change in role. Every Dec 26 feature window ended Dec 20–21 (no box scores for Dec 22, 23 or 26), so the conversion feature had no way to see that change.
- Same-player brackets appeared across tickets: Daniels *PROT YES 10+ alongside NO 12+, Ausar Thompson YES 4+ alongside NO 12+, and Miller YES 2+/4+ alongside NO 8+. CLA-396 has already logged these cross-ticket contradictions. A YES floor plus a NO ceiling on the same player is a band bet, and its two misses are mutually exclusive. The joint risk is a little worse than the product of the two, by p_miss1 · p_miss2, which is small. It is not a conversion problem.
- Ausar Thompson YES 4+ at 93c (actual 3) was the single miss on `D26W3_90_MAX`, with a ladder value of 0.985. It was a cold-conversion draw of the same kind as 6.1, and no rule here catches it.

---

## 7. By pipeline

### 7.1 Protected star floors (*PROT YES)
- The price band matters and conversion does not.
  - 96c+: 49 of 49 placed.
  - 90–96c: −6.5 to −7.1 pp, under the ask on 5 of 5 dates (Dec 21 −1.4, Dec 22 −26.7 on 3 legs, Dec 23 −8.5, Dec 25 −3.7, Dec 26 −10.9).
- Inside the 90–96c band no conversion cut separates the misses. High converters ran −11.7 (26 legs) and low converters −11.5 (11), against −4.7 for the mid group. THIN was −11.9 (25) against −5.6. Hot was −2.2 (31) against −9.0 (78). Rung ≤ 2 was −8.3 and rung 3–4 was −7.8; only rung 5+ was flat (+0.3, 14 legs). Every within-band contrast has z under 1.3.
- **Rule:** keep every YES rebound prop Protected (standing order). Only take the Protected rung whose protected ask is 96c or higher. If that rung is at its exposure cap, switch to another player and never take a tighter rung on the same player. Treat THIN as a log-only lead.

### 7.2 Right-tail breakouts and NO ceilings
- Ceiling busts are 71% conversion spikes, with realised conversion 15.7% against 10.8% as-of. Minutes and chance volume add about 15% each. That is the sign of a role change, and it shows up when windows go stale.
- The standing order bans player NO ceiling traps. This review gives the trap a measurable definition that survives a check: **a NO ceiling where the as-of ladder disagrees with the ask by ≥ 5 pp in the "safer" direction while the history is more than 3 days stale.** A ratio-only definition (rung / mean < 1.5) did not survive the half split.
- Nothing here supports buying conversion-identified YES breakouts. Passed YES legs are at their ask in every conversion class.

### 7.3 Independent extreme tail-total and spread boosters
- No rebound-conversion booster. CLA-138 section 7.2 tested team-level expected offensive-rebound environment against NBA tail totals and found nothing.
- Prior notes say rebound floors are independent within and across games (CLA-323: teammates r = −0.004). Rebound legs therefore do not undermine the independence assumption behind tail-total boosters.
- I found no new booster evidence.

### 7.4 Dabble 16-leg accuracy
- 59 graded Dabble rebound legs (Oct 21–Dec 25):
  - "less" side: 27 of 44 (61.4%) against a mean model probability of about 0.59;
  - "more" side: 11 of 15 against about 0.56.
- The pipeline's 45 rebound missed-leg rows are tagged "variance" 25, model-market disagreement 18, pace 2.
- Dabble main lines sit at X.5 between the median and the mean + 2. That is where binomial conversion noise is largest and where no reference ladder value exists (CLA-228: only 15 of 44 fell in a ladder region).
- **Rule:** in a 16-leg slip, take a rebound main line only when its mid is at least 0.965 (CLA-393). Otherwise give the slot to a less noisy stat. Slips stay exactly 16 legs.

### 7.5 Combo multiplier efficiency
On Dec 26, rebound legs took 44.6% of each ticket's log-probability, against 12.8% on Dec 1–25. A cluster of correlated misses then spreads across the whole wave: the 17 Dec 26 NO 85–90c legs sat on 134 ticket-legs. The expected value of each ticket stays the same, but the chance that **at least one** ticket in the wave cashes falls. The fix is the wave exposure cap (F2), not a probability change.

### 7.6 Pre-bet and post-mortem auditing
- The post-mortem ledger tags rebound misses as "variance", "unexplained_residual" or "blowout_without_confirmed_benching". The decomposition in section 4 replaces those tags with an exact, testable label, and adds a `protection_coverable` flag that separates the misses Protection can fix from the ones it can't.
- The pre-bet audit has no feature-freshness gate. On Dec 26 all 117 joined rebound legs had features at least 5 days stale, and nothing in the audit flagged it.

---

## 8. Fixes, with exact definitions

**F1: protected price band (reaffirmation of CLA-394 G1; awaiting Blaine's decision)**
```
for each *PROT rebound YES leg L:
    if 0.90 <= L.protected_ask < 0.96:
        try_rungs = [r for r in same_player_protected_rungs if r.protected_ask >= 0.96 and r.rung < L.rung]
        if try_rungs and not at_exposure_cap(try_rungs[0]): replace L with try_rungs[0]
        else: replace L with best 96c+ Protected rebound floor on a DIFFERENT player   # never a tighter rung
```
Evidence: −7.1 ± 2.9 pp (109 legs), 5 of 5 dates, 4 ticket flips. It is not yet forward-validated at t ≥ 3, so it stays a shadow gate until Blaine approves.

**F2: wave exposure cap per leg (shadow)**
`exposure(L) = tickets in the wave carrying L / tickets in the wave`. Flag `WAVE_EXPOSURE` when exposure > 0.25 on any leg priced under 0.90. On Dec 26, 17 NO 85–90c legs averaged 7.9 tickets each across 34 tickets (0.23), and the five killers averaged 9.8 (0.29). This builds on the CLA-293/305 wave-allocator work. I can't backtest it on hit rate, because the leg that would replace a capped one is unknown.

**F3: stale-model NO ceiling (shadow)**
```
stale_days = slate_date − last on-disk game date for the player
model_gap  = ladder_side_prob − ask
flag NO_MODEL_SAFER_STALE  if side == NO and model_gap >= 0.05 and stale_days > 3
action (shadow): rank by mid only (CLA-204); never let model_gap lift the leg's rank; count toward F2 exposure
```
Evidence:
- Dec 26: 22 of 29 against an ask of 0.842, −8.3 pp, 45 missed ticket-legs.
- Dec 3–25, model-safer NO legs where history was mostly fresh: −1.2 ± 1.5 (tracker) and −0.4 ± 4.8 (placed). That shows no edge, and it is all the rule needs to justify rank-by-mid.
- One dated cluster is not proof that staleness causes the miss.

**F4: post-mortem tag (audit, no betting impact)**
The decomposition and classifier are in section 4. Thresholds:

| Threshold | Value |
|---|---|
| `EARLY_EXIT` | seconds ratio < 0.50 |
| `MINUTES_SHOCK` | < 0.75 |
| `CHANCE_VOLUME` | chances per 36 < 55 |
| otherwise | `CONVERSION_DRAW` |

It also reports `dominant_term` = argmax |d·|. Implemented in `cla417_reb_postmortem.py` (`decompose`, `miss_class`, `postmortem_row`). The identity is exact: the residual is zero by construction.

**F5: what not to do.** Do not add LOWCONV, HICONV, HOT, COLD, CUSH or TIGHT as live vetoes. Each one costs 3–10 winners per miss saved and flips no tickets.

---

## 9. Shadow-output schemas

`cla417.reb.prebet.v1`: one row per candidate rebound leg, inert.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla417.reb.prebet.v1"` |
| `slate_date` | date | US slate date |
| `ticker`, `side`, `protected`, `rung` | | Kalshi leg identity |
| `ask` | float | leg-side ask (protected ask for *PROT) |
| `leg_p_booked` | float | = ask/mid; the probability used in any ticket product |
| `ladder_p_side` | float | binomial or reference ladder probability on the leg side (log only) |
| `conv_shrunk_20` | float | `(reb20 + 60·pos_conv) / (chances20 + 60)` |
| `conv_vs_position_log` | float | `ln(conv_shrunk_20 / pos_conv)` |
| `conv_hot_log` | float | `ln(c5s / c20s)` with `c5s = (reb5 + 30·c20s) / (chances5 + 30)` |
| `cushion_mean_over_rung` | float | 20-game mean rebounds / rung |
| `stale_days` | int | slate date − last on-disk game date |
| `tickets_carrying` | int | wave tickets carrying the leg (filled at ticket build) |
| `flags` | list | any of `PROT_YES_90_96`, `THIN_BINOMIAL`, `NO_MODEL_SAFER`, `NO_MODEL_SAFER_STALE`, `STALE_HISTORY`, `WAVE_EXPOSURE`, `LOG_LOWCONV_YES`, `LOG_HICONV_NO`, `NO_ASK` |
| `promoted` / `action` / `stake_usd` | | always `false` / `"NONE"` / `0.0` |

`cla417.reb.postmortem.v1`: one row per graded leg with a box row. Fields: `ticker, side, protected, rung, ask, result, rebounds, chances, minutes_box, expected, d_minutes, d_chances, d_conversion, residual, minutes_ratio, chances_per36, conversion_real, miss_class, dominant_term, protection_coverable, tickets_carrying, sole_miss_tickets`.

Join keys follow CLA-228/229:
- Kalshi player token = team + first initial + surname, with both multi-word spellings tried.
- A jersey number or position code follows the token.
- Use the player id plus slate date for box joins, because `legs_all` *PROT rows mostly lack `event_id`/`player_id` (87 of 493 have them).

---

## 10. Promotion criteria and forward test

Nothing is promoted by this review. A rule moves to live only when Blaine has seen it and said yes, **and** all of the following hold:

1. **Forward data only.** Legs graded after the rule was frozen, on slates that are opened for research only once Blaine allows it. Dec 27+ results stay sealed as the untouched holdout. The first look at them is a single pre-registered pass of the frozen rules in section 8.
2. **Effect.** Flagged-leg hit − ask has the predicted sign with **t ≥ 3.0**, clustered by game. It must also be robust to clustering by date.
3. **Two-sided cost.** On the forward window, (missed ticket-legs removed) / (winning ticket-legs removed) must exceed the breakeven ratio implied by the asks: about (1 − ask) / ask, which is 0.087 at 92c. **And** the ticket replay must show more loss → win flips than win → reduced-payout cases per $100 staked.
4. **Stability.** The same sign in each forward week, and no single player above 25% of the flagged misses.
5. **Ledger.** Every version tested here is counted in the multiple-testing ledger (section 11). Any re-cut of a threshold resets the forward count.

**Power.** At ask 0.92 the per-leg SD of y − ask is 0.27. With a design effect of about 1.5, t = 3 needs:
- about **200 flagged legs** for a 7 pp effect (F1). At the Dec 21–26 rate of about 22 placed *PROT 90–96c legs per slate, that is about 9 slate days;
- about **620** for 4 pp (THIN-type), which is 6–8 weeks at the current flag rate.

Conversion-feature rules with |effect| ≤ 2 pp are not worth forward-testing.

**Futility stops.**
- F3: stop if after 100 forward NO_MODEL_SAFER_STALE legs the gap is ≥ 0.
- THIN: stop if after 150 flagged legs the gap is above −1 pp.

---

## 11. Multiple-testing ledger (this brief)

| Family | Looks | Best \|z\| |
|---|---|---|
| Leg-level rule table (5.1) | 10 | 2.4 (PROT 90–96, the reference gate) |
| *PROT 90–96 within-band splits (cvp, hot, thin, rung, date) | 5 | < 1.3 |
| Dec 26 rule replays | 5 | n/a (n 8–27, no SE) |
| Passed vs placed × conversion class (5.3) | 24 | 1.8 (passed NO high converters) |
| Rung / mean bins (NO 5, YES 4) × all / two halves (5.4) | 27 | 1.9 (NO 2+ cell, −1.7 ± 0.9) |
| Model-vs-ask disagreement (5.4) | 12 | 1.4 |
| Dec 26 disagreement × staleness (6.2) | 5 | not clustered (one date) |
| Ticket replays (5.2) | 8 | descriptive |
| **Total** | **~96** | Bonferroni 0.05 / 96 implies \|z\| ≥ 3.3; nothing qualifies |

---

## 12. Limitations

- One partial season. The placed *PROT history covers five dates (Dec 21–26), and Dec 22–23 have no box score, so the *PROT decomposition rests on 10 misses from Dec 21 and Dec 25.
- 268 of 916 placed legs have no feature row, mostly standard legs on Dec 1–2 and legs that failed the width rule. Rules never flag them, so flagged counts are lower bounds.
- "Chances" are play-by-play on-floor rebound chances (CLA-138 twin), not NBA tracking `reboundChances*`. True tracking data is still not on disk (catalog NBA-01 calls for the Stats API). The twin's conversion is rebounds per minute under another name, so a null for the twin is not proof of a null for the tracking stat. The decomposition result (that misses are in-game conversion) does not depend on that distinction.
- The ticket payout uses the product of asks, not the Kalshi combo tick grid (CLA-394). Flipped-ticket dollar figures are approximate and per $1 staked.
- Dec 26 was examined by CLA-228 and CLA-323 for THIN and HOT, so it is not a clean holdout for those flags.
- F3 rests on one date. Its Dec 3–25 support shows only that the model-safer state has no edge, not that it has negative edge.
- `cla417_reb_postmortem.py` and its selftest were never run. The jq programs in `README.md` produced every number.

---

## Appendix A. Reproduction

Every extract and analysis program is in `CLA-417_scripts/README.md` as run: E1–E4 for extracts, A1–A8 for analyses. Order: E1 → E2 → E3 → E4, then any of A1–A8. Each program is a single inline `jq` call over the files listed. A full re-run takes under five minutes.
