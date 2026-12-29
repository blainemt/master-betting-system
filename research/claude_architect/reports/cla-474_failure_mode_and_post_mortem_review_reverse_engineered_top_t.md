# CLA-474: Failure-mode and post-mortem review, reverse-engineered top traders

Claude Architect worker 4, December 27, 2026, 11:12 PM PT onward. Research only. No bets, no RFQs, no production edits, no SQLite, no commits. Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Reverse-engineered top traders". Supporting programs, extracts and outputs: `research/claude_architect/reports/CLA-474_scripts/` (README holds every jq program with check values).

---

## 0. Verdict

The top-trader playbook in the gap audit has six rules: the 50–70c entry band, the under-30c exclusion, the Swisstony "sportsbook minus market ≥ 3 pp" buy, conviction-weighted stakes, probe-then-maker accumulation, and being the maker against YES-biased taker flow. I tested each as a two-sided counterfactual on our 277 placed Kalshi tickets (10,953 ticket-legs, Dec 3–26; Dec 27+ results sealed). Five of the six do not apply to our tickets or fail. The sixth explains our biggest failure mode, but the fix is one the sibling briefs already found.

1. **The one that matters: YES-taker selection.** Placed YES legs asked under 96c hit **4–15 pp below the ask** in every band (93–96c: 659 legs, 85.0% against 93.8c, −8.8 pp, date-clustered SE 1.9). Placed NO legs sit at the ask (93–96c: −1.2 pp, SE 1.3). On the tracked NBA universe the same YES classes are calibrated to the mid (±1 pp). So this is **our selection** of YES legs, not a market-wide YES-taker bias. Dropping every YES leg asked under 96c rescues **33 tickets against 11.7 for random drops** (2.8×; fold A 6 vs 2.8, fold B 27 vs 8.9). That rule equals the known *PROT-under-96c cut plus the known unprotected-YES cut, with no remainder. The top-trader framing adds a mechanism, not a new filter.
2. **Swisstony book edge: rejected, and the sign is wrong.** On 3,369 placed NBA prop legs joined to Odds API prices, legs where the book was 3+ pp above the ask went **20 of 31 (64.5% against an 81.5c ask, −17.0 pp, SE 7.3)**. The as-of subset was worse (22 legs, −23.1 pp). The book's Brier is worse than the ask's in every cell. The CLA-285 look-ahead lead ("*PROT YES with book close at or below ask − 3 pp misses") **disappears inside the 96c floor**: under 96c, fade legs hit 82.5% (760 legs) and non-fade legs 83.3% (240). At 96c+, fade legs went 64 of 64.
3. **The entry band is the wrong target for parlay legs.** No placed leg was asked under 50c, and only 164 were at 50–70c (−2.9 pp, SE 4.4). An 85c floor (BAND_LT85) rescues 24 tickets against a random 13.5 (1.8×) but empties 28 tickets. Its gain beyond the YES<96 drop is +22 rescues against +17.7 random, which is null. Below 85c, NO legs are at the ask (NO_LT85: 5 rescues against 7.9 random, worse than chance). The losses below 85c are the YES legs again.
4. **Conviction sizing is absent, and it would not have helped.** The top stake tercile holds $446.78 of $661.14 (67.6%), yet it went clean on 2 of 92 tickets, against 1 of 93 for the bottom tercile, with 6.17 against 6.29 misses per ticket. Our stake size carries no information about leg quality.
5. **We are always the taker on the combo.** Median Π ask ÷ fill price is **0.645**: we pay about 1.55× the product of leg asks. Against Π mid, the fill price is 2.4× at 21–40 legs and 3.4× at 41+ legs. The disk holds nothing to test the probe-then-maker cascade (CLA-195: no combo was quoted twice). The length cost is the measurable part.
6. **Calibration offsets do not transfer; vetoes do.** A side × class shift fit on Dec 3–17 and scored on Dec 18–26 loses to the raw ask: Brier 0.11611 against 0.11572 (+39×10⁻⁵, SE 26×10⁻⁵, 5,383 legs, 9 dates). The mid wins at 0.11496. Fold A has no *PROT legs at all (PROT begins Dec 20), so the *PROT gap cannot be fit forward. Use the veto, not a shift.

**Fixes that would have raised ticket hit rates, in order:**

- **F1 (exists in research, not wired live):** no YES leg under 96c ask. This covers the *PROT floor (Protected Picks stays on; *PROT stays mandatory) and unprotected YES. In-sample it gives 33 rescued tickets on $79.70 of stake, an estimated $229 payout at a 0.645 fill haircut, and a median rescued multiplier of about 2.1×.
- **F2 (new):** **fail closed on unpriced YES legs.** 952 placed YES legs had no ask at placement, and they missed 218 times (77.1% hit). Today they slip past any ask-based gate.
- **F3:** do not add any sportsbook-edge or entry-band rule. Log both in shadow only.
- **F4:** cap ticket length at the point where the fill haircut overtakes the extra multiplier. This is shadow only; the evidence is in §6.

Nothing here is ready for promotion. F1 already has sibling forward evidence (CLA-394/396/457/467) and waits on Blaine. F2 is a lint and audit gate, not a model change.

---

## 1. Scope, data and rules followed

| Item | Value |
|---|---|
| Sports | NBA, NHL, NFL, NCAAB, NCAAF placed legs (6,903 / 2,018 / 857 / 1,162 / 13). No MLB legs were placed in the window. No other sports |
| Placed panel | `CLA-465_scripts/legs465b.jsonl`: 10,953 ticket-legs, 277 tickets, Dec 3–26, ask on 9,481 legs |
| Holdout | 0 legs carry a ticker date token of 26DEC27–31. No Dec 27+ result was read |
| Book prices | `CLA-285_scripts/legs_book_nba.jsonl` (Odds API power-devig our-side probability, open about 12 h before tip on main lines, close about 4 min before tip on alt ladders). 3,872 placed NBA prop legs joined; 650 have a book number timed before placement |
| Universe control | 13,215 tracked NBA prop legs (`src = trk`, Dec 3–25) |
| Dabble | `CLA-269_scripts/shadow_dabble16_replay.jsonl`: 30 built 16-leg slates, 480 legs |
| Tools | `python3` needed approval, so every number comes from inline jq. The Python in §9 is unexecuted |
| Folds | A = Dec 3–17, B = Dec 18–26. SEs are clustered by slate date |

Ledger traps I respected: cash-outs are not wins (the three sold Dec 15 tickets count as clean on legs only); the `pp` field in `tk457` folds false into absent and was not used; `mid` is null or stale on some game-line rows, so mid gaps are quoted only for cells of 100+ legs.

---

## 2. Top-trader rules mapped to our failure modes

| Top-trader rule (source) | What it would mean on our tickets | Test here | Result |
|---|---|---|---|
| 50–70c entry band (88M wallet) | Put mid-band legs on parlays, or drop legs outside the band | P1, P4 BAND_LT70/LT85 | Only 164 legs in the band. Dropping legs below 85c is null beyond F1 |
| Below 30c loses (88M) | Never take a longshot leg | P1 | 0 placed legs below 50c. Nothing to fix |
| Book − market ≥ 3 pp, hold to settlement (Swisstony) | Add or keep legs the book likes more than Kalshi | P3, P4 BOOK_BUY_GE3 | 20/31, −17 pp. Rejected |
| Conviction stakes (88M top 5% = 51.5% of capital) | Bigger stakes on better tickets | P5 | Top 5% hold 22.7% of our dollars. No outcome difference by tercile |
| Taker probe, then maker cascade (88M) | Probe the RFQ, then rest better prices | P6 | Not testable from disk. We pay 1.55× Π ask |
| Be the maker against YES-biased takers (Becker/CEPR) | Stop paying YES asks where takers overpay | P1, P2, P7, P4 YES_TAKER_LT96 | Placed YES is 4–15 pp under the ask; the universe is calibrated. Our selection is the bias. The veto passes its control |

---

## 3. Leg level: where placed misses sit

### 3.1 Band × side (P1, 9,481 priced placed legs, 1,374 misses)

| Ask band | NO legs | NO hit − ask (SE) | YES legs | YES hit − ask (SE) | Share of all misses |
|---|---|---|---|---|---|
| 50–70c | 98 | −1.6 (6.0) | 66 | −4.8 (4.6) | 4.6% |
| 70–80c | 484 | −0.4 (2.1) | 333 | **−15.3 (3.0)** | 18.3% |
| 80–85c | 661 | +0.2 (2.7) | 552 | **−7.1 (1.8)** | 18.6% |
| 85–90c | 1,864 | −0.8 (2.0) | 950 | −1.3 (1.1) | 28.3% |
| 90–93c | 1,335 | +0.6 (2.0) | 881 | **−4.2 (1.1)** | 16.4% |
| 93–96c | 1,040 | −1.2 (1.3) | 659 | **−8.8 (1.9)** | 13.0% |
| 96–98c | 137 | −4.4 (1.9) | 147 | +3.6 (0.1) | 0.8% |
| 98c+ | 84 | +1.6 (0.1) | 190 | +1.4 (0.1) | 0% |

The YES deficit holds in both folds. Pooled over sides, 93–96c runs −3.2 pp in fold A and −5.0 in B, and 70–80c runs −7.3 in A and −4.4 in B.

### 3.2 Class × band (P2; cells with 100+ legs)

| Class | Band | Legs | Misses | Ask | Hit − ask (SE) |
|---|---|---|---|---|---|
| PROT_FLOOR_YES | <85 | 320 | 94 | 0.808 | −10.2 (3.1) |
| PROT_FLOOR_YES | 85–90 | 519 | 84 | 0.872 | −3.4 (1.7) |
| PROT_FLOOR_YES | 90–93 | 587 | 85 | 0.912 | −5.7 (1.0) |
| PROT_FLOOR_YES | 93–96 | 451 | 74 | 0.938 | **−10.3 (1.8)** |
| PROT_FLOOR_YES | 96+ | 319 | 0 | 0.977 | +2.3 (0.2) |
| STD_PROP_YES | <85 | 318 | 117 | 0.777 | **−14.5 (7.0)** |
| STD_PROP_YES | 85–96 | 632 | 66 | 0.89 | about −0.1 |
| TOTAL_FLOOR_YES | <85 | 224 | 61 | 0.780 | −5.2 (10.0) |
| PROP_CEILING_NO | every band | 4,536 | 575 | – | −2.9 to +0.7 |
| ALT_SPREAD_NO | 85–90 | 176 | 33 | 0.873 | −6.0 (4.1) |
| ALT_SPREAD_NO | 90–96 | 227 | 8 | 0.925 | +3.9 |
| TAIL_TOTAL_NO | 85–96 | 406 | 47 | 0.900 | about −1.6 |

NO ceilings are calibrated in every band. Under the "no player NO ceiling traps" rule, then, the ceilings we did place were not the problem.

### 3.3 Market bias or our selection? (P7, tracked NBA universe)

| Universe class | Band | Legs | Hit − ask (SE) | Hit − mid | Brier ask / mid |
|---|---|---|---|---|---|
| std_yes | <85 | 2,699 | −1.3 (0.9) | −0.1 | 0.1850 / 0.1845 |
| std_yes | 85–90 | 913 | +0.6 (1.1) | +1.6 | 0.1077 / 0.1070 |
| std_yes | 90–93 | 612 | −1.0 (1.3) | +0.3 | 0.0911 / 0.0883 |
| std_yes | 93–96 | 355 | −2.1 (1.3) | −0.9 | 0.0752 / 0.0739 |
| no_ceiling | 85–96 | 3,710 | −0.1 to −1.5 | −0.2 to +1.0 | mid wins each |

Across the tracked universe, YES is as calibrated as NO, to the mid. The Becker effect is the half-spread at 85c+ (about 1 pp), not a 4–15 pp YES penalty. The placed YES gap is **selection on a noisy model**: we choose the YES legs our model rates above the ask, and those are the ones the ask has right. This matches CLA-460 ("NCAAB overconfidence = selection on noisy model, mid right"). The top-trader lesson that carries over is "don't be the taker where your signal is noise", not "don't buy YES".

---

## 4. Swisstony rule on placed legs (P3)

The edge is power-devig book probability minus the Kalshi ask on our side. Classes are *PROT YES, standard YES and NO ceilings.

| Book snapshot | Group | Legs | Hit | Ask | Book | Hit − ask (SE) | Brier ask | Brier book |
|---|---|---|---|---|---|---|---|---|
| Close (look-ahead) | buy ≥ +3 | 31 | 0.645 | 0.815 | 0.882 | **−17.0 (7.3)** | 0.2257 | 0.2579 |
| Close | neutral | 1,141 | 0.853 | 0.867 | 0.848 | −1.4 (1.2) | 0.1189 | 0.1188 |
| Close | fade ≤ −3 | 2,197 | 0.878 | 0.899 | 0.833 | −2.1 (0.9) | 0.1053 | 0.1128 |
| Close, placed before tip | buy | 12 | 0.583 | 0.764 | 0.821 | −18.1 (11.7) | 0.2269 | 0.2378 |
| As-of (book ≤ placement) | buy | 22 | 0.591 | 0.822 | 0.891 | **−23.1 (10.0)** | 0.2536 | 0.3019 |
| As-of | fade | 335 | 0.848 | 0.887 | 0.721 | −3.9 (2.2) | 0.1302 | 0.1766 |

- The rule's buy side fails in both folds (A: 7 legs, −11.6; B: 24 legs, −18.6). It fails in every class (NO ceilings 14 legs −27.9; standard YES 8 legs −37.6).
- "Fade" is the majority only because at 90c+ the book posts one-sided alt Overs whose vig understates our side by about 3 pp (CLA-285). A raw 3 pp threshold mostly measures book vig.
- **The *PROT book-fade lead is closed on placed legs.** Under 96c, fade legs went 627/760 (82.5%) and non-fade 200/240 (83.3%). At 96c+, fade legs went 64/64. The 96c floor already holds the whole split.

---

## 5. Ticket counterfactuals, two-sided (P4)

"Rescued" means the dropped legs include every miss and at least one leg is kept. "Random" is the hypergeometric expectation of rescues if the same number of legs per ticket were dropped at random. "Dropped winners" counts the passed winners each rule would have given up.

| Rule | Fold | Tickets touched | Legs dropped | Dropped misses / winners | Rescued | Random | Ratio | Emptied | ≤1 miss after |
|---|---|---|---|---|---|---|---|---|---|
| YES_TAKER_LT96 (= PROT<96 ∪ unprot YES<96) | all | 208 | 3,441 | 645 / 2,796 | **33** | 11.72 | 2.8× | 4 | 70 |
| | A | 91 | 866 | 198 / 668 | 6 | 2.79 | 2.2× | 1 | 26 |
| | B | 117 | 2,575 | 447 / 2,128 | 27 | 8.93 | 3.0× | 3 | 44 |
| PROT_LT96 (known) | B | 85 | 1,877 | 337 / 1,540 | 23 | 5.85 | 3.9× | 3 | 33 |
| UNPROT_YES_LT96 (known) | all | 172 | 1,564 | 308 / 1,256 | 9 | 4.34 | 2.1× | 1 | 39 |
| BAND_LT85 | all | 165 | 2,194 | 570 / 1,624 | 24 | 13.50 | 1.8× | 28 | 88 |
| BAND_LT85 + YES<96 | all | 216 | 4,684 | 918 / 3,766 | 55 | 29.42 | 1.9× | 37 | 133 |
| NO_LT85 | all | 150 | 1,243 | 273 / 970 | 5 | 7.87 | 0.6× | 3 | 40 |
| BAND_LT70 | all | 39 | 164 | 63 / 101 | 2 | 1.28 | 1.6× | 0 | 27 |
| BOOK_BUY_GE3 | all | 22 | 31 | 11 / 20 | 0 | 0.05 | – | 0 | 20 |
| BOOK_FADE_PROT (look-ahead) | B | 69 | 824 | 133 / 691 | 7 | 2.16 | 3.2× | 0 | 11 |
| WIDE_GE4 (taker pays ≥ 4c spread) | all | 156 | 2,231 | 334 / 1,897 | 14 | 7.74 | 1.8× | 2 | 41 |
| ALL_YES (NO-only tilt) | all | 246 | 4,730 | 863 / 3,867 | 31 | 16.31 | 1.9× | 32 | 95 |

Before any rule, 20 of 277 tickets had at most one miss.

What the table says:

- YES<96 is the only top-trader-derived rule that beats its control by more than 2× in both folds. Adding BAND_LT85 on top adds 22 rescues against 17.7 by chance and empties 33 more tickets, so it is not worth it.
- BOOK_FADE_PROT's 7 rescues sit inside PROT_LT96 (§4), so it is redundant.
- WIDE_GE4 outside YES<96 covers 908 legs that hit 91.1% against a 91.6c ask, which is calibrated. Width adds nothing once F1 is in.
- ALL_YES (pure NO tilt) is ruled out by construction. It empties 32 tickets and drops the 96c+ *PROT floors, which went 319/319.

### 5.1 What is left after F1 (P8)

| | Value |
|---|---|
| Legs kept | 7,512 (1,003 misses) |
| Priced classes, hit − ask | ALT_SPREAD_NO −0.7, PROP_CEILING_NO −0.4, TAIL_TOTAL_NO −1.5, PROT_YES 96c+ +2.3 |
| By sport, hit − ask | NBA −0.1, NHL −0.2, NFL −0.2, NCAAB −1.7 (NCAAB already excluded live) |
| **Unpriced legs kept** | **1,472 legs, 274 misses**: 952 of them YES legs (218 misses, 77.1% hit) |
| Tickets after | 273: 37 clean, 66 with ≤1 miss, 113 with ≤2; mean 27.5 legs, 3.67 misses |

Once F1 is applied, the priced legs are calibrated against the ask. What still costs tickets is (a) **unpriced YES legs**, which an ask gate cannot see, and (b) **length**: 27.5 calibrated legs at about 0.88 average gives roughly 3 expected misses. Hence F2 and F4.

### 5.2 Dollar view of F1 (in-sample; no forward claim)

The 33 rescued tickets staked **$79.70**. Their kept legs average 13.1 per ticket, and every one is priced. At the measured fill efficiency of 0.645 × Π ask, their payout would have been about **$229.45** (median rescued multiplier about 2.1×). The other 244 tickets ($581.44) still lose under F1. For comparison, December's realized return on all 277 tickets was $74.98 on $661.14 (CLA-465). F1 lifts the clean count from 4 to 37 but does not make the December book profitable in-sample.

---

## 6. Conviction sizing and multiplier efficiency (P5, P6)

### 6.1 Stakes (277 tickets, $661.14)

| Stake tercile | Tickets | Dollars | Median stake | Legs | Misses / ticket | Clean | ≤1 miss | Untracked |
|---|---|---|---|---|---|---|---|---|
| Low | 93 | $93.65 | $1.00 | 37.6 | 6.29 | 1 | 7 | 9 |
| Mid | 92 | $120.71 | $1.46 | 38.3 | 5.38 | 1 | 7 | 6 |
| High | 92 | $446.78 | $4.90 | 42.7 | 6.17 | 2 | 6 | 30 |

The top 5% of tickets hold 22.7% of dollars and the top 10% hold 33.3% (the 88M wallet's top 5% hold 51.5%). The high tercile is longer, has more untracked fills and does no better. Our stakes follow Blaine's request sizes, not leg conviction. A conviction rule needs a conviction signal, and none of the leg features tested here predicts ticket outcomes beyond the ask. **No sizing change is proposed.** Stakes stay as Blaine requests them, in dollars.

### 6.2 Fill price against fair (153 tickets with fill price and full asks)

| Legs | Tickets | Median Π ask / fill | Median Π mid / fill | Σ fill price (fill-implied expected clean) | Σ Π ask | Σ Π mid | Clean |
|---|---|---|---|---|---|---|---|
| ≤10 | 2 | 1.001 | 0.972 | 1.088 | 1.071 | 1.018 | 1 |
| 11–20 | 23 | 0.684 | 0.568 | 0.564 | 0.534 | 0.459 | 0 |
| 21–40 | 70 | 0.644 | 0.409 | 1.269 | 0.895 | 0.635 | 0 |
| 41+ | 58 | 0.629 | 0.298 | 0.277 | 0.204 | 0.113 | 0 |
| All | 153 | 0.645 | – | 3.199 | 2.703 | 2.225 | 1 |

Against the mid, the RFQ maker takes about 43% of fair value at 11–20 legs, 59% at 21–40 and 70% at 41+. This is the combo-level form of the "be the maker" lesson. On the leg we can only take the ask, but the multiplier haircut grows with length. Realized clean was 1 against 2.2 expected from Π mid, which is within noise for 153 tickets but in the direction CLA-455 reported (the ask product is honest to about 10 compliant legs). The probe-then-maker cascade cannot be tested, because no combo on disk was quoted twice.

---

## 7. Walk-forward calibration (P9)

A side × class additive shift (NO / *PROT YES / unprotected YES × under or over 96c) was fit on fold A (3,169 NO legs under 96c, shift −0.6 pp; 852 unprotected YES under 96c, shift −6.9 pp; 66 NO at 96c+, shift −5.5 pp; no *PROT legs in A) and scored on fold B.

| Fold B (Dec 18–26) | Legs | Hit | Mean ask | Brier |
|---|---|---|---|---|
| Ask | 5,383 | 0.861 | 0.887 | 0.11572 |
| Mid (ask where mid is null) | 5,383 | | | **0.11496** |
| Ask + fold-A side shift | 5,383 | | | 0.11611 (+39×10⁻⁵, SE 26×10⁻⁵, 9 dates) |

| Fold B group | Legs | Hit | Ask | Shifted p | ΔBrier ×10⁵ |
|---|---|---|---|---|---|
| NO <96 | 2,313 | 0.876 | 0.877 | 0.870 | +3 |
| NO 96+ | 155 | 0.968 | 0.974 | 0.919 | +237 |
| *PROT YES <96 | 1,877 | 0.820 | 0.890 | 0.890 (no fit) | 0 |
| *PROT YES 96+ | 308 | 1.000 | 0.977 | 0.977 | 0 |
| Unprotected YES <96 | 712 | 0.836 | 0.853 | 0.785 | +231 |

The fold-A unprotected YES gap (−6.9 pp) shrank to −1.7 pp in fold B, so the shift overcorrected. The fold-B *PROT gap (−7.0 pp) had no fold-A data to learn from. Both point the same way: a probability haircut on the ask is unstable, while a **hard veto below 96c** keeps working across both regimes (§5). For leg probability the mid stays the anchor (CLA-274/463).

---

## 8. Dabble 16-leg accuracy

Dabble legs sit inside the top-trader 50–70c band by construction. In 30 replayed slates (480 legs):

| Model p band | Legs | Hits | Hit | Mean p |
|---|---|---|---|---|
| <0.70 | 349 | 221 | 0.633 | 0.620 |
| 0.70–0.80 | 82 | 66 | 0.805 | 0.761 |
| 0.80–0.85 | 11 | 10 | 0.909 | 0.814 |
| 0.85–0.90 | 11 | 7 | 0.636 | 0.879 |
| 0.90+ | 27 | 27 | 1.000 | 0.918 |

The bulk is calibrated (+1.3 pp under 0.70). A 16-leg slate at about 0.63 per leg expects about 10 hits, so the Dabble failure mode is leg level, as CLA-466 found. The top-trader band rule cannot improve it. The Swisstony analogue for Dabble (builder 3+ pp above Dabble no-vig) went 47.4% against 65.3% in CLA-195, so it is rejected. Every slate stays at exactly 16 legs. Ranking stays by calibrated p, and the mid-0.965 floor from CLA-393 remains the Dabble lead.

---

## 9. Implementable output (research and shadow only)

### 9.1 Feature definitions

| Feature | Definition | Timing |
|---|---|---|
| `ask_asof` | Kalshi YES-side ask on our side (for a NO leg, 1 − YES bid), from the last quote at or before the placement timestamp; else the last tracker row with `logged_at` < placement; else null | before placement |
| `yes_taker_lt96` | `side == "yes" and ask_asof != null and ask_asof < 0.96` | before placement |
| `yes_unpriced` | `side == "yes" and ask_asof == null` | before placement |
| `book_edge_pp` | 100 × (power-devig book probability on our side − ask_asof), only when the book snapshot epoch ≤ placement epoch | shadow only |
| `fill_eff` | Π(ask_asof over legs) ÷ RFQ YES price per contract | at the RFQ quote |
| `len_bucket` | ≤10, 11–20, 21–40, 41+ legs | build time |

### 9.2 Thresholds

- F1: block if `yes_taker_lt96`. *PROT legs at 96c+ and standard YES at 96c+ pass. Protected Picks stays on.
- F2: block if `yes_unpriced`. NO legs with a null ask get an audit WARN only, because missing-evidence NO legs are not losers (CLA-465).
- F3: compute `book_edge_pp` and log it. It never changes the ticket.
- F4 (shadow): log `fill_eff` and the Π mid ÷ fill price by `len_bucket`. Flag tickets where `len > 20` and `fill_eff < 0.65`.
- Exposure: when a 96c+ rung is at its exposure cap, switch players. Never step down to a tighter rung or to a sub-96c rung.

### 9.3 Pseudocode

```
for leg in candidate_ticket.legs:
    a = ask_asof(leg, placement_ts)            # quote row <= ts, else tracker row < ts, else None
    if leg.side == "yes":
        if a is None:            flag(leg, "F2_YES_UNPRICED", action="BLOCK")
        elif a < 0.96:           flag(leg, "F1_YES_TAKER_LT96", action="BLOCK")
        if is_player_prop(leg) and not leg.ticker_series.endswith("PROT"):
            flag(leg, "PROT_REQUIRED", action="BLOCK")    # standing order
    b = book_prob_asof(leg, placement_ts)      # None if snapshot newer than ts
    log_shadow(leg, book_edge_pp = None if (a is None or b is None) else 100*(b-a))
ticket_shadow(fill_eff = prod(asks)/rfq_price if all asks else None, len_bucket = bucket(len(legs)))
replacement: for each BLOCKed leg, pick a different player/market at ask >= 0.96 under exposure caps;
             never a tighter rung on the same player.
```

### 9.4 Prototype Python (unexecuted: `python3` needed approval in this runner)

```python
"""cla474_top_trader_lint.py: shadow lint for YES-taker selection (research only, unexecuted)."""
from __future__ import annotations
import json, math, sys
from dataclasses import dataclass, asdict
from typing import Optional

SCHEMA_LEG = "cla474.tt_leg.v1"
SCHEMA_TICKET = "cla474.tt_ticket.v1"
YES_FLOOR = 0.96
BOOK_EDGE_PP = 3.0

@dataclass
class LegOut:
    schema: str
    ticket: str
    ticker: str
    side: str
    cls: str
    ask_asof: Optional[float]
    book_p_asof: Optional[float]
    book_edge_pp: Optional[float]
    f1_yes_taker_lt96: bool
    f2_yes_unpriced: bool
    prot_required_fail: bool
    action: str          # PASS | BLOCK
    reasons: list

def is_player_prop(ticker: str) -> bool:
    series = ticker.split("-")[0]
    return any(k in series for k in ("PTS", "REB", "AST", "3PT", "SOG", "RUSH", "REC", "PASS"))

def lint_leg(ticket: str, leg: dict) -> LegOut:
    a = leg.get("ask_asof")
    side = leg.get("side", "yes")
    tk = leg["ticker"]
    reasons = []
    f1 = side == "yes" and a is not None and a < YES_FLOOR
    f2 = side == "yes" and a is None
    prot_fail = side == "yes" and is_player_prop(tk) and not tk.split("-")[0].endswith("PROT")
    if f1: reasons.append("F1_YES_TAKER_LT96")
    if f2: reasons.append("F2_YES_UNPRICED")
    if prot_fail: reasons.append("PROT_REQUIRED")
    b = leg.get("book_p_asof")
    edge = None if (a is None or b is None) else round(100.0 * (b - a), 2)
    return LegOut(SCHEMA_LEG, ticket, tk, side, leg.get("cls", ""), a, b, edge,
                  f1, f2, prot_fail, "BLOCK" if reasons else "PASS", reasons)

def lint_ticket(t: dict) -> dict:
    legs = [lint_leg(t["ticket"], g) for g in t["legs"]]
    asks = [g.ask_asof for g in legs]
    priced = all(x is not None and x > 0 for x in asks)
    prod_ask = math.exp(sum(math.log(x) for x in asks)) if priced else None
    rfq = t.get("rfq_yes_price")
    fill_eff = (prod_ask / rfq) if (prod_ask is not None and rfq) else None
    n = len(legs)
    bucket = "le10" if n <= 10 else "11_20" if n <= 20 else "21_40" if n <= 40 else "41up"
    return {"schema": SCHEMA_TICKET, "ticket": t["ticket"], "n_legs": n, "len_bucket": bucket,
            "n_block": sum(g.action == "BLOCK" for g in legs),
            "n_f1": sum(g.f1_yes_taker_lt96 for g in legs), "n_f2": sum(g.f2_yes_unpriced for g in legs),
            "prod_ask": prod_ask, "rfq_yes_price": rfq, "fill_eff": fill_eff,
            "f4_len_haircut_flag": bool(fill_eff is not None and n > 20 and fill_eff < 0.65),
            "verdict": "BLOCK" if any(g.action == "BLOCK" for g in legs) else "PASS",
            "legs": [asdict(g) for g in legs]}

def _selftest() -> None:
    t = {"ticket": "T", "rfq_yes_price": 0.5, "legs": [
        {"ticker": "KXNBAPTSPROT-26DEC20AAABBB-AAAXPLAYER1-20", "side": "yes", "ask_asof": 0.97},
        {"ticker": "KXNBAPTSPROT-26DEC20AAABBB-AAAYPLAYER2-25", "side": "yes", "ask_asof": 0.94},
        {"ticker": "KXNBAPTS-26DEC20AAABBB-AAAZPLAYER3-15", "side": "yes", "ask_asof": None},
        {"ticker": "KXNBAREB-26DEC20AAABBB-AAAWPLAYER4-12", "side": "no", "ask_asof": 0.91}]}
    out = lint_ticket(t)
    acts = [g["action"] for g in out["legs"]]
    assert acts == ["PASS", "BLOCK", "BLOCK", "PASS"], acts
    assert out["legs"][2]["reasons"] == ["F2_YES_UNPRICED", "PROT_REQUIRED"]
    assert out["n_f1"] == 1 and out["n_f2"] == 1 and out["prod_ask"] is None and out["verdict"] == "BLOCK"
    print("selftest ok")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _selftest()
    else:
        for line in sys.stdin:
            print(json.dumps(lint_ticket(json.loads(line))))
```

### 9.5 Shadow output schema

`cla474.tt_leg.v1` (one row per candidate leg): `ticket, ticker, side, cls, ask_asof, book_p_asof, book_edge_pp, f1_yes_taker_lt96, f2_yes_unpriced, prot_required_fail, action, reasons[]`, plus graded fields appended after settlement: `y, settled_ts`.

`cla474.tt_ticket.v1` (one row per candidate or placed ticket): `ticket, n_legs, len_bucket, n_block, n_f1, n_f2, prod_ask, rfq_yes_price, fill_eff, f4_len_haircut_flag, verdict, legs[]`, plus after settlement: `n_miss, clean, stake_usd, payout_usd, cash_out_usd` (cash-outs booked at realized revenue, never at max payout).

Write path for a future shadow writer: `research/claude_architect/reports/CLA-474_scripts/shadow/<date>.jsonl`. It is not wired; nothing runs live.

---

## 10. Promotion criteria (written after the tables; not pre-registered)

| Fix | Gate before Blaine sees it | Forward test | Promotion threshold |
|---|---|---|---|
| F1 YES<96 veto | Already in research (CLA-394/457/467). Count this brief's 14 versions in the ledger | Next 10 slates after Dec 26 placed or paper tickets; measure blocked YES<96 legs' hit − mid and the rescue ratio against the random-drop control | Forward t ≥ 3.0 on (blocked-leg hit − ask) **and** rescue ratio ≥ 2.0× in the forward window; Blaine says yes |
| F2 unpriced YES block | Audit/lint gate | Count unpriced YES legs per ticket; grade them | Unpriced YES hit − as-of class baseline ≤ −3 pp at t ≥ 3.0, or Blaine approves as an audit rule (it blocks missing evidence, not a model output) |
| F3 book edge | Shadow only | Need an as-of alt-ladder book snapshot at placement (only 650 of 3,872 placed legs have one) | No promotion path until 500+ as-of buy-side legs exist |
| F4 length haircut | Shadow only | Log `fill_eff` by length on paper single-contract RFQ quotes (no RFQs from research workers) | Out of scope for research workers |

Holdout: Dec 27+ stays sealed for this family until Backtest 05 has run. Single-contract paper tests come first.

---

## 11. Red-team (Maya) and limits

- **Overlap, not novelty.** F1 is identical leg-for-leg to PROT_LT96 ∪ UNPROT_YES_LT96 (3,441 = 1,877 + 1,564). Do not count it as a new discovery in the ledger. It counts as one more test of an existing rule.
- **Regime split.** *PROT legs exist only from Dec 20. The *PROT half of F1 has a single fold, and fold A's 6 rescues come entirely from unprotected YES.
- **Selection inside the rescue count.** A rescued ticket is shorter, its multiplier falls by e^1.75 ≈ 5.8× on average, and the RFQ price for the shorter ticket is unobserved. The $229 figure assumes the measured 0.645 efficiency carries over (11–20-leg tickets measured 0.684).
- **Book join coverage.** Only NBA props have book prices on disk. 650 of 3,872 placed legs have an as-of book number, and the buy side is 31 legs. The rejection rests on a sign that is consistent across folds and classes, not on power.
- **Mid quality.** `mid` is stale on some game-line rows, and P9 falls back to the ask where `mid` is null, which favours the ask.
- **Not tested.** The probe-then-maker cascade (no repeat quotes on disk), and MLB (no placed legs in the window).
- **Sora note (exploration).** Placed legs are calibrated except where *we* chose YES. A cheap next check is a symmetric "selection gap" monitor: the placed-minus-universe hit gap by class each slate, alerting when it passes −3 pp. It needs no model and catches the next noisy-selection family early. Logged as a hypothesis only. No EXPLORATION_LOG edit was made, because this was a scheduled brief, not an exploration slot.

---

## 12. Multiple-testing ledger

Fourteen versions were tested in this brief (`CLA-474_scripts/multiple_testing_ledger.jsonl`): T01 BAND_LT85, T02 BAND_LT70, T03 NO_LT85, T04 YES_TAKER_LT96, T05 UNPROT_YES_LT96, T06 PROT_LT96 (control), T07 BOOK_BUY_GE3, T08 BOOK_FADE_PROT, T09 WIDE_GE4, T10 ALL_YES, T11 BAND_LT85 + YES<96, T12 side × class shift (walk-forward), T13 stake terciles, T14 as-of Swisstony cells. With 14 looks, a nominal 2× rescue ratio in one fold is not evidence. Only T04/T06, which replicate across folds and sibling briefs, survive.

## 13. Reproducibility

Every number above comes from the programs in `CLA-474_scripts/README.md`, run from the repo root. Outputs: `p1_band_calibration.json`, `p2_class_band.jsonl`, `p3_swisstony_placed.json`, `p4_ticket_cf.json`, `p5_conviction_sizing.json`, `p6_fill_efficiency.json`, `p7_universe_nba_side.jsonl`, `p8_residual_after_yes96.json`, `p9_side_shift_walkforward.json`. Extracts: `legs_book_placed.jsonl`, `legs474.jsonl`, `tickets474.jsonl`. The overlap checks in §4 and §5 and the §5.2 dollar estimate were one-off jq prints and are reproduced from `legs474.jsonl` with the selectors described in the text.
