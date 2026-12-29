# CLA-472 — Failure-Mode and Post-Mortem Review: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude (Chief Quant & Pre-Live Auditor), Dec 27, 2026, 23:07–23:40 PT. This is research only. No bets were placed and no RFQs were sent. No production code, database, parquet file or network source was touched. No result for a game on Dec 27, 2026 or later was read.

## Executive summary

1. **The leg-level picks-site ideas would not have won more legs.** I tested four on 277 settled Kalshi tickets (10,953 ticket-legs, 5,524 unique legs, Dec 3–26): the L5/L10/L20 traffic light, the model-vs-market edge grade, risk flags and a user-picked devig mode.
   - Red-light legs hit **+0.2 pp over the ask**. Dropping them rescues 1 ticket, against 1.99 by random drop.
   - Grade-A legs (model 5 pp or more over the mid) hit −1.9 pp vs the ask (z −0.74). Grade D/F legs hit −1.7 pp. Neither direction separates.
   - The mid beats the model on Brier (t 1.86). It ties the ask (t 0.75).
2. **Two features matter, and both are enforcement surfaces for rules we already have:**
   - **Worst acceptable price** (F10, the card price with the 6c Protected cut under 96c). Its leg flag at 4c or more over worst is almost exactly the *PROT YES under 96c rule. That rule covers 684 unique legs at −6.6 pp (z −2.8). It rescues 26 tickets against 8.85 by chance.
   - **Deep link to the exact placement ticker** (F12). 963 priced ticket-legs were unprotected YES props that had a *PROT twin. Under 96c they hit 80.7% against an 85.6c ask. That is a standing-order breach, and 260 misses came from it.
3. **The combo-level fair/worst multiple is the biggest gap the site could close.** All 229 fully priced tickets were posted below fair at the card price. The median EV ratio was 0.36, and 0.24 on tickets of 31+ legs. The expected number of all-hit tickets was 4.4; 1 happened (Poisson p ≈ 0.07). Leg misses were on the card: 1,343 realized against 1,336 expected. So tickets fail on length and same-player dependence, not on leg probabilities.
4. **Passed winners are real but scarce.** Offered 96c+ tight standard YES legs that we did not place hit **46 of 47**. On the same Protected dates, 682 placed *PROT legs under 96c hit 80.9%. But supply was 1–11 such legs per slate. On the Dec 28 pool, the 27 eligible slots make a **3.3x** fair ticket, and **88 legs** would be needed for 50x.
5. **Dabble (54 full 16-leg slips):** lights cover only 23% of slip legs and do not separate (green +7.2 pp, red +3.4 pp vs `pf`, both z < 1). The slips averaged 10.5 hits against 9.9 expected.
6. **Recommendation.** Build the site's pick card around one probability, `card_p`: the mid if the quote is 4c wide or less, otherwise the ask − 1c, with the 6c cut on Protected quotes under 96c. Show these as display-only:
   - light
   - grade
   - edge

   Use these as gates:
   - the *PROT placement ticker
   - the 96c Protected floor
   - the NCAAB block
   - a **ticket worst-acceptable multiple** (`posted × Πcard_p ≥ 0.70`)

   None of this is a new edge. Nothing here is promotable; the shadow writer and schema below are for forward logging.

---

## 1. Scope, data and method

**Topic source.** `research/discovery/external_models_gap_audit_2026-12-23.md` lines 38–43 list five UI ideas:
- (9) a pick card: model vs market, edge, grade, risk flags
- (10) fair and worst-acceptable price
- (11) L5/L10/L20 hit-rate traffic light
- (12) one-tap copy-bet / deep link to the exact market
- (13) user-selectable devig mode

These are display ideas. I tested the leg- or ticket-level decision rule each one implies on settled tickets. Earlier work covered the same five ideas:
- CLA-193: walk-forward on the tracked universe.
- CLA-283: a prototype card.

This brief is the post-mortem side: what each feature would have done to the tickets we actually placed, in both directions.

**What the site shows today (verified).** `scripts/push_command_center.py:27-50` (`normalize_ticket`) sends ticket-level fields only:
- stake, payout, filled multiple, status
- `hit_pct`, won/lost/open leg counts
- `protected_picks_count` (line 47)
- `danger_legs` (line 48)

It publishes no leg probability, fair price, worst price, light or placement ticker. So no placed ticket was chosen from site cards. Every counterfactual below asks what would have happened if those cards had gated placement.

**Inputs.** All are JSONL extracts from earlier briefs, read-only. Details are in `CLA-472_scripts/README.md`.
- `CLA-453_scripts/legs453.jsonl`: 10,953 placed ticket-legs from 277 tickets, slates Dec 3–26, with the bid and ask at placement.
- `CLA-441_scripts/tk441.jsonl`: ticket stake and payout.
- `CLA-193_scripts/placed_lights*.jsonl`: as-of NBA lights, using box scores before 15:00Z on the slate date.
- `CLA-283_scripts/cards_v2.jsonl`: 14,480 graded offered legs, used for the passed-winner checks.
- `CLA-088_scripts/legs_all.jsonl` and `CLA-283_scripts/in_dabble.jsonl`: Dabble.

**Sealing.** `prep_legs()` drops any leg whose ticker date token or slate is Dec 27 or later. The maximum game date in the panel is 2026-12-26. Dec 26 is reported separately as a holdout.

**Sports.** The placed panel is NBA 6,903, NHL 2,018, NCAAB 1,162, NFL 857 and NCAAF 13 ticket-legs. It has no MLB, and nothing outside the core 6.

**Method.**
- **Unique-leg cells.** Hit rate vs the ask, with a game-clustered z: `mean(y − ask) / (sqrt(Σ_g R_g²)/n)`.
- **Two-sided ticket counterfactuals.** For each rule, drop the flagged legs from every ticket and count:
  - tickets **rescued** (every miss was flagged)
  - rescued tickets left with fewer than 4 legs ("emptied")
  - **flagged hits passed** (winners thrown away)
  - winning tickets that carried flagged legs
- **Null control.** Rescues are compared with a hypergeometric random-drop null, `Σ C(m,k)/C(n,k)`, because any drop rule rescues some tickets by chance.
- **Incremental runs.** Every rule is re-run on top of the already-adopted bundle: PROT YES < 96c, NCAAB, and unprotected YES with a twin.
- **Forward split.** ≤ Dec 15 vs Dec 16–26.
- **Calibration and Brier.** By anchor.

---

## 2. Inventory

| Item | Value |
|---|---|
| Tickets / ticket-legs / unique legs | 277 / 10,953 / 5,524 |
| Clean (all legs hit) / at most one miss | **4 / 20** |
| Classes (ticket-legs) | NO ceiling 4,922; PROT YES 2,626; std YES 1,318; alt-spread NO 684; tail-total NO 561; total floor YES 505; ML YES 202; spread YES 79; ML NO 56 |
| Anchor source | tight mid 7,659; ask − 1c 1,822; no ask 1,472 |
| Light coverage (NBA props with 10 prior games) | green 1,153; yellow 2,088; red 1,181; none 6,531 |
| Grade coverage (`model − anchor`) | A 991, B 1,489, C 4,913, D 1,169, F 919, none 1,472 |

The definitions follow CLA-283 Stage A:
- **Light:** green = 5/5, 10/10 and L20 ≥ 95%; red = L10 ≤ 8 or L5 ≤ 3; otherwise yellow.
- **Grade:** A ≥ +5 pp, B ≥ +2, C ≥ 0, D ≥ −2, F below.
- **`max_ask_c`:** the largest cent P with `P/100 + 0.07·P/100·(1−P/100) ≤ card_p`.

---

## 3. Feature-by-feature post-mortem (placed legs and tickets)

### 3.1 Leg cells: unique placed legs, flagged vs the ask (`results.json` p1)

| Rule (feature) | n | hit | ask | Δ pp | z | ≤Dec 15 Δ | Dec 16–25 Δ | Dec 26 Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F9a grade A (model ≥ mid + 5 pp) | 375 | 0.781 | 0.801 | −1.9 | −0.74 | −3.2 | +1.6 | −3.1 |
| F9b grade D/F (model under mid) | 1,129 | 0.877 | 0.894 | −1.7 | −1.45 | −1.7 | −1.2 | −3.9 |
| F9c risk flag: ask only (no bid) | 226 | 0.823 | 0.866 | −4.3 | −1.40 | +3.3 (n 11) | −3.5 | −5.8 |
| F9d risk flag: wide (5c+) | 691 | 0.832 | 0.888 | −5.5 | −2.95 | +2.5 | −8.1 | −0.2 |
| F10a ask ≥ 4c over worst acceptable | 736 | 0.814 | 0.872 | −5.8 | −2.90 | +0.8 (n 11) | −6.2 | −5.2 |
| F10b ask ≥ 2c over worst acceptable | 4,491 | 0.860 | 0.872 | −1.2 | −1.91 | −1.1 | −1.1 | −2.6 |
| F11a light red | 555 | 0.854 | 0.852 | **+0.2** | 0.10 | −0.5 | +0.3 | +1.2 |
| F11b light not green | 1,508 | 0.858 | 0.872 | −1.4 | −1.25 | −2.6 | −0.7 | −1.2 |
| F12 unprotected YES with a *PROT twin | 645 | 0.843 | 0.868 | −2.4 | −1.46 | −2.1 | −2.4 | −4.7 |
| REF PROT YES < 96c | 684 | 0.809 | 0.874 | −6.6 | −2.83 | — | −6.9 | −5.5 |
| REF NCAAB | 550 | 0.827 | 0.854 | −2.6 | −1.34 | −2.2 | −3.9 | — |
| REF adopted bundle (union of the three) | 1,879 | 0.826 | 0.866 | −4.0 | −3.25 | −2.2 | −4.9 | −5.4 |
| *Unflagged by the bundle* | 2,872 | — | — | **+0.5** | 0.68 | | | |

**Band-matched check (p1b).**
- Inside 90–96c, wide legs are −6.9 pp (z −2.5) against −0.5 pp for tight legs.
- At 96c+, wide legs are −0.8 pp; they are almost all Protected.
- Red light inside 90–96c is −4.3 pp (z −1.6), while at 80–90c it is +0.4. The sign is unstable across bands.
- Grade A shows no band where it separates.

**Readings.**
- **Light (F11): null on placed legs.** Red-light legs met their ask. "Not green" is −1.4 pp, but its forward half shrinks to −0.7.
- **Grade/edge (F9a/F9b): null in both directions.** The model and the mid disagree in both directions and neither side wins. This matches CLA-453: model 5c+ over the mid hit 77.6% against a 78.9% mid.
- **Risk flags (F9c/F9d)** are price-quality flags. They are mostly negative, but the forward sign flips (early +2.5, late −8.1, holdout −0.2 for wide). CLA-453 says the mid already prices wide legs correctly, so they belong on the card as flags. The probability shown should be the mid; no extra haircut.
- **Worst acceptable price (F10a)** is the useful leg gate. It is negative in both forward periods. But it is the PROT < 96c rule plus wide quotes, re-expressed (see §3.2 incremental).
- **Deep link (F12)** finds a real compliance failure (§3.4).

### 3.2 Ticket counterfactuals: drop the flagged legs (p2, p2b)

| Rule | Rescued | Random-drop null | Ratio | Rescued but emptied (< 4 legs left) | Flagged misses | Flagged hits passed |
|---|---:|---:|---:|---:|---:|---:|
| F9a grade A | 9 | 7.29 | 1.23 | 3 | 230 | 761 |
| F9b grade D/F | 6 | 5.37 | 1.12 | 3 | 280 | 1,808 |
| F9c ask only | 6 | 6.19 | 0.97 | 6 | 45 | 280 |
| F9d wide 5c+ | 11 | 6.61 | 1.66 | 3 | 244 | 1,253 |
| **F10a ≥ 4c over worst** | **26** | 10.05 | **2.59** | 4 | 362 | 1,684 |
| F10b ≥ 2c over worst | 217 | 205.31 | 1.06 | 201 | 1,357 | 7,827 |
| F11a light red | 1 | 1.99 | **0.50** | 0 | 186 | 995 |
| F11b not green | 14 | 18.26 | 0.77 | 3 | 514 | 2,755 |
| F12 unprotected YES with twin | 12 | 10.19 | 1.18 | 8 | 260 | 1,025 |
| REF PROT < 96c | 26 | 8.85 | **2.94** | 4 | 337 | 1,540 |
| REF NCAAB | 10 | 9.80 | 1.02 | 6 | 183 | 979 |
| REF bundle | 48 | 29.63 | 1.62 | 18 | 780 | 3,544 |

**Incremental, on top of the bundle (p2b).** I removed the bundle's legs first and then applied each site rule. No picks-site rule beats random drop:

| Rule | Rescued | Null | Ratio |
|---|---:|---:|---:|
| grade A | 15 | 12.44 | 1.21 |
| grade D/F | 7 | 6.39 | 1.10 |
| ask only | 5 | 5.00 | 1.00 |
| wide | 8 | 7.92 | 1.01 |
| ≥ 4c over worst | 0 | 0.91 | 0 |
| light red | 1 | 2.99 | 0.33 |
| not green | 21 | 17.68 | 1.19 |

So F10a's leg-level value is entirely the PROT < 96c rule. A worst-acceptable-price display is worth building as the **visible form of that rule**, not as a second rule.

**No winner hurt.** Only 4 tickets were clean, and none carried a leg flagged by F9a, F9d, F10a, F11 or F12. One clean ticket (9 legs) carried both 5 D/F-graded legs and 2 NCAAB legs. So "winners hurt" is about multiples given up, not wins lost.

### 3.3 Protected star floors (*PROT YES) by light and grade (p3)

| Cell | n | hit | ask | Δ pp | z |
|---|---:|---:|---:|---:|---:|
| green, < 96c | 72 | 0.778 | 0.903 | **−12.5** | −2.36 |
| yellow, < 96c | 182 | 0.857 | 0.883 | −2.6 | −1.19 |
| red, < 96c | 179 | 0.793 | 0.845 | −5.2 | −1.10 |
| no light, < 96c | 251 | 0.793 | 0.880 | −8.7 | −2.06 |
| green / yellow / red / none, ≥ 96c | 25 / 13 / 10 / 46 | **1.000** each | 0.972–0.978 | +2.2 to +2.8 | — |

A green light does not save a sub-96c protected floor. Green sub-96c legs did **worst** of all (77.8%), probably because a 5/5 streak gets bought at a sub-96c price when the market knows something the streak does not. The price band is the whole signal: 94 of 94 at 96c+, whatever the light. Grade inside the protected class is negative in every cell (A −7.8, B −9.9, C −5.5, D −3.7, F −5.4 pp). **For Protected floors, the card must lead with `card_p` and the 96c floor, and the light must never be shown as a reason to take one.**

### 3.4 Deep link / copy-bet (F12): the placement-ticker failure

- 1,285 ticket-legs were standard-contract YES props in a family that has a *PROT twin: NBA PTS/REB/AST/3PT/PRA/STL/BLK; NFL passing, receiving and rushing yards, receptions, TD. That breaks the standing order that every YES player prop be *PROT. It happened on 16 of the panel's slates, including 138 ticket-legs on Dec 26.
- By price:
  - Under 96c: **948 priced ticket-legs hit 80.7% against an 85.6c ask** (183 misses).
  - At 96c+: 15 of 15.
- Two-sided:
  - **What the fix would not do.** In `research/loss_autopsy/legs_all.jsonl`, 0 of the 204 misses on these legs were DNPs (2 DNP rows in all, 5 voids). Routing to the *PROT twin would not have turned misses into voids.
  - **What it would do.** Moving them to the twin puts them under the 96c floor, which would have cut the 948 sub-96c legs.
  - **Cost.** 1,025 flagged hits passed. Ticket rescues were 12 against 10.2 by chance, so it is not a ticket-winning rule by itself.
- **Fix.** The card's `placement_ticker` must be the *PROT twin (series + `PROT`, same suffix; verified on Dec 26 tickers in CLA-283). The site's "copy bet" should copy only that ticker. A YES prop with no *PROT series has no copy button and shows a NO_PROT_SERIES block; all NHL YES props are in this case.

### 3.5 Devig / anchor selector (F13) (p4)

These are 3,834 unique placed legs with a tight two-sided placement quote and a logged model probability.

| Anchor | All: mean | All: Δ pp (hit − anchor) | All: Brier | ≤ Dec 15 Brier | Dec 16–25 Brier | Dec 26 Brier |
|---|---:|---:|---:|---:|---:|---:|
| ask | 0.872 | −0.34 | **0.10884** | 0.12214 | **0.10027** | 0.11115 |
| ask − 1c | 0.862 | +0.66 | 0.10887 | 0.12195 | 0.10045 | **0.11107** |
| mid | 0.863 | +0.56 | 0.10894 | 0.12196 | 0.10047 | 0.11201 |
| model | 0.876 | −0.77 | 0.10997 | 0.12415 | 0.10072 | 0.11358 |
| min(model, mid) | 0.859 | +0.99 | 0.10910 | **0.12183** | 0.10074 | 0.11290 |
| card_p | 0.858 | +1.02 | 0.10892 | 0.12196 | 0.10041 | 0.11226 |

Paired, game-clustered Brier differences:
- mid − ask: +0.00010 (t 0.75)
- model − mid: +0.00103 (t 1.86)
- min(model, mid) − mid: +0.00017 (t 1.09)

**Market anchors tie each other, and the model is the worst arm.** A user-selectable devig mode changes nothing on Kalshi legs. CLA-193 found the only real devig split is on sportsbook prices: proportional devig beats power devig on DraftKings NCAAB favourites, and NCAAB is not a live leg. **Fix:** one anchor (`card_p`) and no selector; the model is shown as context only.

---

## 4. Passed winners (offered legs we did not place) (p6, p6b)

**Offered universe**, from the tracked cards (14,480 graded, Dec 3–26, tight quotes):

| Cell | n | hit | mid | Δ pp |
|---|---:|---:|---:|---:|
| std YES 90–96c, green / yellow / red | 285 / 353 / 130 | 0.919 / 0.921 / 0.915 | 0.926 / 0.920 / 0.916 | −0.7 / +0.1 / 0.0 |
| std YES 90–96c, placed / passed | 289 / 499 | 0.917 / 0.920 | 0.917 / 0.925 | 0.0 / −0.5 |
| std YES 96c+, placed / **passed** | 12 / **47** | 1.000 / **0.979** | 0.965 / 0.967 | +3.5 / +1.1 |
| player NO 90c+, green / yellow / red | 998 / 1,105 / 379 | 0.948 / 0.936 / 0.924 | 0.941 / 0.931 / 0.925 | +0.7 / +0.4 / −0.2 |

Lights do not separate in the universe either: red ≈ mid in both YES and NO. The one robust passed-winner pool is **96c+ tight YES props, 46 of 47 passed legs hit**. Placed through their *PROT twin, these would have counted as compliant Protected floors.

**Per slate on Protected dates:**

| Slate | Placed *PROT < 96c | Hit | 96c+ YES offered | Passed (hit) |
|---|---:|---:|---:|---:|
| Dec 21 | 285 | 225 (78.9%) | 7 | 7 (7) |
| Dec 22 | 18 | 16 | 2 | 1 (1) |
| Dec 23 | 141 | 115 (81.6%) | 11 | 5 (5) |
| Dec 25 | 73 | 60 (82.2%) | 2 | 1 (1) |
| Dec 26 | 165 | 136 (82.4%) | 5 | 1 (1) |

The two-sided picture:
- We placed 682 sub-96c Protected legs at 80.9%.
- We passed 15 of 15 winners at 96c+.
- But the 96c+ pool was 2–11 legs per slate. The miss was **ticket structure, not leg choice**: there were never enough near-certain legs to fill a 50x–1,000x ticket.

---

## 5. Miss attribution (p9)

Each of the 1,648 ticket-leg misses gets the first matching flag, in this order:
1. NCAAB
2. PROT < 96c
3. unprotected YES with twin
4. wide
5. ask only
6. red light
7. grade A

| First flag | Misses | Excess misses vs ask |
|---|---:|---:|
| PROT YES < 96c | 337 | **+129.7** |
| unprotected YES with twin | 260 | +46.2 |
| NCAAB | 183 | +29.5 |
| wide 5c+ | 63 | +17.6 |
| grade A | 99 | +7.4 |
| ask only | 17 | +0.5 |
| red light | 59 | **−24.9** |
| no flag | 630 | +13.1 |

- Of the misses beyond what the asks implied, 205 of 219 sit in the three adopted-rule cells.
- The 630 unflagged misses ran about at the ask (+13 on 3,854 priced ticket-legs).
- Red-light legs missed **25 fewer** times than their asks implied.

None of the new picks-site flags explains misses beyond the adopted rules.

---

## 6. Combo multiplier efficiency: the ticket-level fair/worst price (F10 at combo level) (p5)

The 229 tickets here have every leg priced and a recorded payout. Posted multiple = payout ÷ stake. Fair multiple = 1/Π`card_p`. EV ratio = posted × Π`card_p`.

| Legs | Tickets | Median EV ratio | Max EV ratio | Median posted | Median fair (card) | Expected clean | Clean | ≤ 1 miss | Expected misses | Misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ≤ 6 | 1 | 0.954 | 0.954 | 1.35x | 1.41x | 0.71 | 0 | 1 | 0 | 1 |
| 7–15 | 15 | 0.733 | 0.954 | 6.9x | 11.5x | 1.95 | **1** | 6 | 39 | 35 |
| 16–30 | 59 | 0.484 | 0.929 | 96x | 216x | 0.93 | 0 | 6 | 279 | 311 |
| 31+ | 154 | **0.238** | 0.863 | 187x | 1,013x | 0.79 | 0 | 1 | 1,018 | 996 |
| **All** | **229** | **0.36** | 0.954 | | | **4.38** | **1** | 14 | 1,336 | 1,343 |

**Readings.**
- **Every ticket was posted below fair** at the card price (EV ratio < 1 for 229 of 229). The 10th, 50th and 90th percentiles are 0.022, 0.36 and 0.747. CLA-450's finding is consistent: filled ÷ posted falls by 0.169 per unit of log posted multiple. Long tickets give away three-quarters of fair value.
- **Leg probabilities are honest at the card price** (1,343 misses vs 1,336 expected), but **all-hit tickets were rarer than independence implies** (1 vs 4.38; Poisson P(X ≤ 1) ≈ 0.067). CLA-457 measured same-player dependence at ρ ≈ 0.32, and CLA-455 found ask products honest only to about 10 compliant legs. The site's P(clean) must not be the plain product.
- **Worst-acceptable multiple gate replay** (block if EV ratio < t):

| t | Tickets kept | Expected clean | Clean | ≤ 1 miss | Median legs | Median posted |
|---:|---:|---:|---:|---:|---:|---:|
| 0.50 | 67 | 3.85 | 1 | 11 | 27 | 52x |
| **0.70** | **28** | **3.08** | **1** | **10** | 20 | 14x |
| 0.85 | 6 | 1.46 | 0 | 4 | 18 | 11.6x |

At t = 0.70 the gate keeps 12% of tickets (28 of 229), but they hold 70% of the expected clean tickets (3.08 of 4.38), the only realized clean ticket and 10 of the 14 tickets with at most one miss. **Of all the picks-site features, this is the one that would have changed the ticket record**, because it filters ticket size. It does not raise leg hit probability. Promotion is blocked (§8): one clean ticket is not evidence.

---

## 7. Dabble 16-leg accuracy (p8)

These are the 73 graded slips of size 16; 54 have all 16 legs graded. Leagues: NBA, NHL, NFL.

| Light (L10 at the Dabble line; green ≥ 80%, red ≤ 50%) | Legs | Hit | `pf` | Δ pp | z |
|---|---:|---:|---:|---:|---:|
| green | 44 | 0.682 | 0.610 | +7.2 | 0.78 |
| yellow | 108 | 0.574 | 0.595 | −2.1 | −0.44 |
| red | 92 | 0.620 | 0.586 | +3.4 | 0.57 |
| no light (NHL, NFL, NBA without 10 games) | 796 | 0.662 | 0.684 | −2.2 | −0.95 |

- Hits per full slip ranged from 5 to 15 and never reached 16. The mean was **10.48 against 9.93** from `pf`.
- **Red-swap counterfactual.** Replacing each red leg with a leg that hits at the green rate gains 5.4 legs across 29 slips, about 0.19 per slip. The green-vs-red gap is 6 pp with an SE of about 8.7 pp, so this is noise.
- CLA-283 already found that blending L10 into the builder probability raises Brier (0.2378 to 0.2447).
- **Fix for Dabble:** keep the builder probability, rank by it, and keep exactly 16 legs. Lights are display-only. CLA-393 showed that a Dabble mid ≥ 0.965 hits about 95%, so supply of high-probability legs is the lever, not lights.

---

## 8. Fixes ranked by impact on winning legs and tickets

| # | Fix (site feature) | Evidence | Status |
|---|---|---|---|
| 1 | **Placement ticker = *PROT twin; the copy-bet button copies only that** (F12) | 1,285 non-compliant ticket-legs; < 96c at −4.9 pp; 0 DNP misses, so the gain comes from the 96c floor, not from voids | Compliance with standing orders; enforce now. Not an accuracy promotion |
| 2 | **Card probability = `card_p`, with the 96c Protected floor shown as worst acceptable price** (F10 leg level) | PROT < 96c: −6.6 pp, z −2.8, 26 rescues vs 8.85 null (2.9x), forward −6.9 / −5.5; 96c+ 94/94 | Already-adopted rule (CLA-450/452/457); the site makes it visible |
| 3 | **Ticket worst-acceptable multiple** (`posted × Πcard_p ≥ 0.70`), a dependence-adjusted P(clean), and "legs needed for target" (F10 combo level) | EV ratio median 0.36, 0.24 at 31+ legs; the 0.70 gate keeps 70% of expected clean tickets on 12% of tickets | **Shadow only**: 1 clean ticket; needs forward ticket counts |
| 4 | NCAAB block on cards | −2.6 pp; rescue ratio 1.02 | Standing order; keep |
| 5 | Wide / ask-only risk flags (F9c/F9d) | −5.5 pp overall but the forward sign flips; incremental null; the mid prices it | Display flag only; no haircut |
| 6 | Traffic light (F11) | red +0.2 pp; rescue ratio 0.50; green sub-96c PROT −12.5 pp | **Display only, with a "not a probability" label; never a veto or ranking key** |
| 7 | Edge / grade (F9a/F9b) | both directions negative, ratios 1.1–1.2, incremental null | Display only; never rank by edge |
| 8 | Devig selector (F13) | mid ≈ ask; model worst (t 1.86) | Do not build for Kalshi legs |

**Fixes that would have raised ticket hit rates.** On this panel, only #1–#4 (the adopted bundle) beat the random-drop null at the ticket level: 48 rescued vs 29.6, 30 of them left with 4+ legs. #3 changes which tickets get placed at all. Nothing in #5–#8 rescues a ticket beyond chance.

---

## 9. Implementable spec

### 9.1 Leg card: `cla472.pick_card.v1`

Exact definitions, implemented in `CLA-472_scripts/cla472_pick_card_shadow.py::build_card`:

```
cls        = PROT_YES if series endswith PROT and side=yes
             GAME_YES/GAME_NO if series matches (GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q)$
             STD_YES (side yes) / NO_CEIL (side no) otherwise
width_c    = round(100*(ask-bid)) if bid>0 else null
anchor_p   = (ask+bid)/2 if width_c <= 4 else ask-0.01
card_p     = anchor_p - 0.06 if cls==PROT_YES and anchor_p < 0.96 else anchor_p
max_ask_c  = max{c in 1..99 : c/100 + 0.07*(c/100)*(1-c/100) <= card_p}
over_worst_c = round(100*ask) - max_ask_c
placement_ticker = series+"PROT"-suffix for STD_YES, else ticker
slot_eligible = sport in {NBA,NFL,NHL,NCAAF,MLB}
                and ((cls==PROT_YES and anchor_p >= 0.96) or (cls in GAME_* and card_p >= 0.90))
flags      = OUT_OF_SCOPE, NCAAB_NOT_LIVE, UNPROTECTED_YES_ROUTE_TO_PROT, NO_CEIL_DISPLAY_ONLY,
             WIDE_QUOTE (w>=5), ASK_ONLY, PROT_UNDER_96, INJURY_LISTED,
             MODEL_OVER_MID_5PP_DISPLAY_ONLY
display_only = {light, grade_edge_pp}   # never read by slot_eligible or ranking
```

Field list:
- schema, `shadow_only`
- ticker, side, sport, cls, game_key, player
- ask, bid, width_c, anchor_p, p_src, card_p, model_p
- fair_c, max_ask_c, over_worst_c
- placement_ticker, prot_required, slot_eligible
- flags[], display_only{}
- pool_generated

**Slot picker** (`pick_slots`):
- Rank by `card_p`.
- One leg per player; at most 3 per game.
- If a player's safest rung is at its exposure cap, the caller removes the player, so the picker moves on to another player. It never takes a tighter rung of the same player.

### 9.2 Ticket card: `cla472.ticket_card.v1` (`ticket_card`)

```
p_clean_card_indep = Π card_p                       (display "independent"; see dependence note)
fair_mult          = 1 / p_clean_card_indep
worst_acceptable_mult = fair_mult / 0.70
ev_ratio           = posted_mult * p_clean_card_indep          (posted from the RFQ quote)
legs_needed_at_mean_card_p = ceil(ln(target_mult) / -ln(mean card_p))
verdict = BLOCK if any leg not slot_eligible, any NCAAB leg, or ev_ratio < 0.70
          PENDING_RFQ if no posted multiple yet; else PASS
```

- **Dependence note.** This panel shows 1 clean ticket against 4.38 expected. Until a dependence model is promoted, display `p_clean_card_indep × 0.25` as a "realized-rate" line, labelled empirical. The 0.25 factor is 1/4.38, a single-panel estimate. It is not promoted.
- **Dec 28 pool shadow run** (quotes only; generated 23:11 PT Dec 27):
  - 80 cards, 36 eligible, 27 slots
  - P(clean) 0.300, fair 3.34x, worst acceptable 4.77x
  - 88 legs needed for 50x
  - flags: WIDE_QUOTE 28, PROT_UNDER_96 29, INJURY_LISTED 3

  Files: `CLA-472_scripts/shadow_cards.jsonl` and `shadow_ticket.json`. That is the honest size of a fully compliant ticket on this slate.

### 9.3 Post-mortem rows (to log each settled ticket; schema `cla472.ticket_postmortem.v1`)

`{ticket, slate, n_legs, posted_mult, fair_mult, ev_ratio, p_clean_indep, misses, exp_misses_card, clean, misses_by_flag{PROT_UNDER_96, UNPROT_YES_TWIN, NCAAB, WIDE, ASK_ONLY, LIGHT_RED, GRADE_A, NONE}, rescued_by_bundle, rescued_by_random_null, flagged_hits_passed}`

The ticket pass of `cla472_postmortem.py::ticket_cf` produces every field.

### 9.4 Promotion criteria

- **Leg gates #1, #2 and #4** are standing orders or adopted rules. They need enforcement, not promotion.
- **Ticket gate #3 (EV ratio ≥ 0.70)** stays shadow until all of the following hold:
  - ≥ 60 forward tickets placed under the current rules after Dec 28, with the Dec 27 holdout untouched;
  - kept tickets' clean-plus-one-miss count beats blocked tickets' at a one-sided forward t ≥ 3.0 (ticket-clustered by slate);
  - the expected-clean ratio (realized ÷ Σ p_clean_indep × 0.25) is between 0.5 and 2 on kept tickets;
  - Blaine signs off.
- **Lights, grade, edge and the devig selector** are not candidates. Re-open only if a forward panel of ≥ 1,000 unique placed props shows a band-matched flagged-cell Δ beyond 3 SE against the mid, with the same sign in both halves.

---

## 10. Multiple-testing ledger (versions tested in this brief)

| # | Version | Result |
|---|---|---|
| 1 | F9a grade A veto | null (ratio 1.23; incremental 1.21) |
| 2 | F9b grade D/F veto | null (1.12; 1.10) |
| 3 | F9c ask-only veto | null (0.97; 1.00) |
| 4 | F9d wide-5c veto | null forward (sign flip; incremental 1.01) |
| 5 | F10a ≥ 4c over worst | = PROT < 96c (incremental 0 vs 0.91) |
| 6 | F10b ≥ 2c over worst | null (1.06), drops 82% of legs |
| 7 | F11a red-light veto | null / inverse (0.50) |
| 8 | F11b green-only | null (0.77) |
| 9 | F12 route unprotected YES to *PROT | compliance; ratio 1.18 |
| 10–12 | Ticket EV-ratio gate at 0.50 / 0.70 / 0.85 | shadow; 1 clean ticket |
| 13 | Dabble red-light swap | null (z ≈ 0.7) |

All 13 versions count toward the program ledger. **None is promoted.**

---

## 11. Verified vs hypotheses, and what I could not check

**Verified, by running the scripts on the files named:**
- every count and rate in §2–§7
- the sealing guard (max game date 2026-12-26)
- 0 DNP misses among the 204 ledger misses on unprotected YES-with-twin legs (`legs_all.jsonl`, Dec 1–25)
- the push payload fields (`scripts/push_command_center.py:27-50`)
- the shadow writer's selftest and its Dec 28 output

**Hypotheses, not established:**
- That green-light sub-96c Protected legs fail *because* the market prices news the streak cannot see. The cell is 72 legs at z −2.4, and the mechanism is untested.
- That the gap between 4.38 expected and 1 realized clean tickets is same-player dependence. It is consistent with CLA-457, but the 0.25 factor comes from one panel.
- That the EV-ratio gate selects better tickets out of sample. It needs forward tickets.

**Not verified:**
- **The live site.** I did not fetch the site; web access is outside this brief's rules. I could not check what it renders today beyond the push payload. Whether it shows `danger_legs` per leg is unknown.
- **What Protected Picks does on a DNP.** I could not confirm this from the repo. "Routing to *PROT changes no miss" rests on 0 DNP misses, not on contract rules.
- **The *PROT deep-link URL format.** CLA-283's `deep_link` points to the series page and is marked unverified.
- **Ticket payouts.** `contracts` in `tk441.jsonl` is used as the payout if won. Three tickets lack it. In all, §6 drops 48 of 277 tickets (those 3 plus tickets with any unpriced leg).
- **Same-game pair dependence for boosters.** This brief did not test it; see CLA-451.

---

## 12. Files

All files are in `research/claude_architect/reports/CLA-472_scripts/`; the README has the inputs, outputs and golden values.
- `cla472_postmortem.py`: every analysis pass. It writes `results.json`, `legs472.jsonl` and `p5_ticket_rows.jsonl`.
- `cla472_pick_card_shadow.py`: leg card, ticket card and slot picker, with a selftest. It writes `shadow_cards.jsonl` and `shadow_ticket.json` from a quote-only pool.
- `README.md`: inputs, outputs and golden values.
