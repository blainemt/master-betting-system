# CLA-742 — Failure-mode and post-mortem review: follow-through on CLA-706 (marginal add, best quote, live/sharp), pass 2

Claude Architect, Worker 8. Written 2026-12-28. Personas: **Devon** built, **Maya** red-teamed (inline *Maya:* notes, collected in §15), **Sora** explored (§16).

Research, spec and shadow prototype only:
- I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file).
- I made no network call and sent no order, quote or RFQ.
- I edited no production file, restarted nothing and ran no git command.

Every graded outcome comes from a Kalshi ticker dated 26DEC03 to 26DEC26 (I checked all 10,772 leg tokens), so the Dec 27+ holdout stays sealed. Dec 27–28 fill rows were extracted with the ledger but never joined to outcomes.

python3 was refused in this worker session. Every number comes from inline jq programs, recorded in `CLA-742_scripts/cla742_jq_stages.md`. The prototype `cla742_add_ranker.py` is **not executed**. **0 promotions.**

## Executive summary

1. **G706's marginal-add meter cannot accept any leg.**
   - Its rule is ADD when p̂ ≥ need, with p̂ the tight mid and need = ask^(1−e). Since mid ≤ ask < need, no leg is ever ADD.
   - At the December slope (e = 0.32) it rejects **97.8% of placed legs** (4,372 of 4,469 unique legs).
   - The rejected legs hit **exactly at their mid** (86.0% vs 85.9%, z 0.07). The meter states a price fact and carries no accuracy information.
   - As a builder gate it would make every rung Blaine asks for unreachable. It has to become a ranking (§3, §12).
2. **CLA-706's open Protected Picks question closes.**
   - In the ledger, `protected_picks_count` equals the number of `*PROT` legs on 12 of 12 tickets checked.
   - All 134 Dec 21–26 settlements recorded $0.00 revenue on every lost ticket.
   - So Protected Picks is per-leg protection. There is no one-miss payout to add to the split comparison (§4.1).
3. **Ledger trap: settlement `n_missed` is written at the first miss.**
   - On Dec 26, 20 of 39 settlement rows say "1 miss", all marked incomplete, with 4–60 legs still unfinalized.
   - Full leg grading shows **1 of 35** Dec 26 tickets lost by exactly one leg. The median was 5 misses.
   - Any "near-miss" count taken from settlement rows is wrong (§4.2).
4. **Standing-order breach on Dec 26.**
   - **20 of 37 Dec 26 receipts had Protected Picks off** ("standard markets only", under an older bot rule).
   - 18 of them settled: $89.67 of stake, built entirely from player NO ceilings and unprotected YES props. All of these are banned by today's standing orders.
   - On a ticket-leg basis those tickets ran 82 misses against 75.0 expected (§4.3).
5. **Out-of-time length tax on Dec 26 real fills (new; CLA-706 could not grade Dec 26).**
   - EV per $ at the mid falls with the posted multiple: 0.66 under 30x, 0.55–0.56 at 30–300x, 0.30 at 300–1,000x and 0.16 above 1,000x.
   - **The ask-over-mid half-spread is 36–64% of the EV lost**, about 1.1–1.4% per leg. The maker markup is the rest. Leg count is the dominant cost (§5).
6. **The K-way split replay replicates out of time.**
   - Panel: 188 complete priced tickets, Dec 3–26, $371.53 of stake. Parts are priced from each ticket's own fill and floored at P/A ≥ 1.05.
   - Realized: $6.66 as placed, $210.24 split in two, $209.19 in three and $232.60 in four. EV per $ at the mid: 0.42 / 0.64 / 0.72 / 0.76.
   - The gain over K = 1 is **day-clustered z 2.33 / 2.67 / 2.61 over 15 days**, with 14 of 15 days positive for K3. Dec 26 alone: $0 as placed against $58–69 split.
   - It is still below the forward t ≥ 3.0 bar, and every structure is EV-negative (§6).
7. **CLA-706's closed-form split table overstates gains.**
   - Without the P/A ≥ 1.05 floor, the same power law gives EV per $ of **1.88 on Dec 26 at K4, e = 0.32**. That is impossible when mid ≤ ask.
   - 53–91% of split parts hit the floor (§6.3).
8. **Same-game coupling is sport-specific.**
   - Across different players in the same game: NBA ρ ≈ 0 (D 0.97, z −0.15), NHL ρ 0.05 (z 1.87), NFL 0.08 (z 1.48), NCAAB 0.29 (z 2.6).
   - Same-player legs: ρ 0.12 (z 2.68).
   - GB-145's +6c same-game surcharge is therefore a pure tax on NBA cross-player adds (§7).
9. **Add ordering, two-sided.** Rebuild each ticket to half its multiple at the same stake:
   - **Ordering by κ̂ = ln mid / ln ask gives the highest ex-ante EV:** $259.71 vs $225.36 for "safest legs first", positive on 15 of 15 days, using 15 legs instead of 22.
   - Wins track ΣP in every ordering (|z| ≤ 1.04).
   - Realized dollars favour "safest first" ($228 vs $130), but at z −0.66 that is noise.
   - κ̂ ordering goes to shadow (§9).
10. **Best-quote execution is clean.** On 15 of 15 Dec 26 receipts with quote lists, the chosen quote was the best quote (§10).
11. **The mid stays the leg probability.**
    - Walk-forward test, Dec 18–26: 2,464 unique legs, hit 0.870 vs mid 0.869, Brier 0.1082.
    - A wide-quote (5–8c) haircut fitted on Dec 3–17 makes the test Brier worse (0.1288 → 0.1423).
    - A sub-80c haircut helps negligibly (0.2029 → 0.2014) (§8).

---

## 1. What CLA-706 left open, and what this pass does

| CLA-706 open item or claim | This pass |
|---|---|
| G706 `decide()` meter: ADD / ADD_COSTED / REJECT_COST on p̂ vs need | Replayed on 4,469 graded placed legs at 4 slopes (§3) |
| "Protected Picks one-miss payouts are still excluded; no file states the rule" | Ledger audit of `protected_picks_count` and 134 settlements (§4.1) |
| Dec 26 ledger grading unusable (230 of 1,673 legs) | Dec 26 graded from CLA-713/735's full leg panel (1,542 ticket-legs, 35 tickets). Settlement first-miss trap documented (§4.2) |
| K = 1..4 partition replay on Dec 4–25 only | Extended to Dec 26 with real fills; floored part prices; luck vs EV split (§6) |
| Closed form M^(e(1−1/K)) displayed for Blaine | Tested against the floor (§6.3) |
| Same-game surcharge `need_sg` +6c (GB-145, one 1.3x base) | Realized within-game coupling by sport on placed legs (§7) |
| Best quote: second-best costs 15.5% | Checked that the placer took the best quote (§10) |
| "Mid is leg p", U85 shadow | Walk-forward Brier on the two weakest calibration cells (§8) |

Not repeated here: CLA-735's standing-rule attribution of the 37 near-miss tickets, its strict G7 mirror, its re-quote test and its Dabble 16 table. I reuse its leg panel `pl735b.jsonl`.

---

## 2. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-735_scripts/pl735b.jsonl` | 10,772 placed ticket-legs, 273 tickets, Dec 3–26; 4,469 unique valid-book legs in 334 games | Leg outcomes, quotes (ask, bid, width), family, game, entity |
| `CLA-640_scripts/t640.jsonl` | 157 complete Dec 1–25 tickets with all-in P | Ticket prices |
| `data/real_kalshi_combos.jsonl` | `combo_fill`/`accept_fill` (241 rows), 134 Dec 21–26 settlements | Dec 26 prices (P = stake/contracts), Protected Picks flags, settlement revenue |
| `data/real_bets/2026-12-26_*.json` | 37 receipts | Quote lists, chosen quote, Protected Picks flag |

**Definitions.**
- Valid book (CLA-713): bid ≥ 0.30 and width ≤ 8c.
- **p̂ = (ask + bid)/2 on a valid book, ask − 1c otherwise.**
  - *Trap:* the panel's `p` on invalid books is (ask + bid)/2 with the bid near 0, a median **37c under the ask**. A first draft of §6 used it and understated EV. Every table below uses the corrected p̂.
- A = Π ask over the ticket's legs. It matches the ticket's recorded ask product to 1e-12 on all 229 priced tickets, so the leg panel is complete for those tickets.
- r = P/A (all-in, fee included). posted = 1/A.
- κ̂ = ln p̂ / ln ask. η = κ̂ − 1 + e, the EV-per-$ loss per unit of ln(multiplier) (§9).
- A **unique leg** is the first occurrence of each ticker:side (CLA-735 convention). Game-clustered z = Σ(y − p̂)/√Σ_game(Σ(y − p̂))². Day-clustered z is the same with day clusters.

**Price of a split part:** P_i = A_i · max(1.05, r · (A/A_i)^e).
- It anchors on the ticket's own fill level and applies the CLA-706 slope e (0.19, the Dec 26 fills; 0.32, the December OLS).
- The 1.05 floor is the short-ticket all-in level: fee 1.069 × quote/A ≈ 0.98 at about 1.3x (CLA-706 §1 and §4).

---

## 3. F1 — The G706 meter rejects almost everything, and the rejected legs hit at their mid

G706 (`cla706_marginal_add.py`, §9.2): ADD if p̂ ≥ need; ADD_COSTED if 1 − p̂/need ≤ 2%; else REJECT_COST. Under the power law, need = ask^(1−e) regardless of the base.

Unique valid placed legs, Dec 3–26 (4,469 legs, 334 games):

| e | Action | Legs | Games | Mid | Hit | Hit − mid | z |
|---|---|---:|---:|---:|---:|---:|---:|
| 0.09 | ADD_COSTED | 1,758 | 239 | 0.906 | 0.914 | +0.8 pp | 1.12 |
| 0.09 | REJECT_COST | 2,711 | 318 | 0.833 | 0.828 | −0.4 pp | −0.49 |
| 0.19 | ADD_COSTED | 385 | 116 | 0.943 | 0.938 | −0.5 pp | −0.40 |
| 0.19 | REJECT_COST | 4,084 | 334 | 0.854 | 0.855 | +0.1 pp | 0.17 |
| 0.32 | ADD_COSTED | 97 | 32 | 0.971 | 0.979 | +0.8 pp | 0.62 |
| 0.32 | REJECT_COST | **4,372** | 334 | 0.859 | 0.860 | **0.0 pp** | 0.07 |
| 0.415 | ADD_COSTED | 72 | 25 | 0.976 | 1.000 | +2.4 pp | (4.15)* |
| 0.415 | REJECT_COST | 4,397 | 334 | 0.860 | 0.860 | 0.0 pp | 0.03 |
| any | **ADD** | **0** | | | | | |

\* With 72 of 72 hits, the clustered z is meaningless. The exact probability of 72/72 at p = 0.976 is 0.976^72 = 0.17, not significant.

Reading:
- **Failure mode F1:** with p̂ = mid there is no edge, so every add is EV-negative after the markup. The meter only says how negative.
  - At the regime-dependent slope it keeps 2% (e = 0.32) to 39% (e = 0.09) of legs. The cut is driven by ask level and quote width.
  - Applied as a gate, it would leave a 50x–1,000x request unbuildable.
- **Two-sided check:** the rejected set contains 3,758 hits and 614 misses at e = 0.32, in exact proportion to its mid. Rejecting would remove winners and losers at the price rate. It would not raise leg accuracy.
- **Fix (G742):** keep G706's BLOCK and REQUOTE gates. Replace accept/reject with an ordering by η (§9), and fill to the multiple Blaine requested. `cost_pct` stays a display field.

*Maya:* the replay uses the submit-time quote recorded on the placed leg, not a pool snapshot. For pool legs that were never placed, the ADD_COSTED share could differ. The conclusion does not depend on it: ADD is impossible by construction.

---

## 4. Protected Picks and settlement audit

### 4.1 Protected Picks pays nothing on one miss (closes CLA-706 §6 / Maya 3)

- `protected_picks_count` equals the number of `*PROT` tickers in the leg list on all 12 combo fills checked (D23_LOCK_A 4/4 … D23L_500 43/43). The flag counts protected *legs*.
- Dec 21–26 settlements: **134 tickets, 0 won, 0 with revenue above $0.00**. These include every ticket that later graded with a single miss (D26W3_90_MAX).
- Kalshi settles a combo NO at its first missed leg (§4.2), so a one-miss rebate cannot appear after settlement.
- **Consequence:** CLA-706's partition comparison needs no Protected Picks one-miss adjustment. Long tickets get no hidden one-miss value. The split result in §6 stands without it.
- The per-leg protection itself (what a `*PROT` leg does if the player is out) was not tested. 23 of the 205 Dec 3–26 settlements that record `n_void` have void legs; I did not check whether those were `*PROT` legs voided by a player being out. That is the next audit (Sora H742-4).

### 4.2 Trap: settlement `n_missed` is a first-miss count

| Dec 26 | Settlement rows (`n_missed`) | Full leg grading (pl735b) |
|---|---:|---:|
| Tickets lost by exactly 1 leg | 20 of 39 | **1 of 35** (D26W3_90_MAX) |
| Median misses | 1 | 5 |
| `graded_complete` | false on all 20 one-miss rows, with 4–60 legs unfinalized | — |

Earlier tickets show the same pattern ("Misses so far; other legs not yet final", Dec 16). **Rule for post-mortems:** read `n_missed` only when `graded_complete` is true and `n_unfinalized` is 0 (`usable_miss_count()` in the prototype). Otherwise join leg grades.

### 4.3 Standing-order breach: Protected Picks off on 20 of 37 Dec 26 receipts

| Dec 26 receipts | Receipts | Settled stake | Leg families (ticket-legs) | Misses vs expected (ticket-legs) |
|---|---:|---:|---|---|
| Protected Picks **off** (`D26W*`, `D26_80_*`, `D26_85_*`, `D26_COS089_*`) | 20 | $89.67 (18 settled) | player NO ceiling 413, unprotected YES prop 129 | 69 vs 56.7 (NO ceilings), 13 vs 18.3 (YES props) |
| Protected Picks on | 17 | $70.28 (14 settled and matched by tag)† | `*PROT` YES 796, other 34 (13 tickets in the leg panel) | 95 vs 84.5 (`*PROT` YES) |

† The 3 `D26LIVE_*` receipts carry no `tag` field and are not in the CLA-713 leg panel, so they are counted as receipts only.

- The receipts' `protection_note` cites bot rules (CoS-085C/086/094) that denied `*PROT` YES legs. Blaine's Dec 27 standing order overrides exactly that.
- Under today's rules every one of these 20 tickets is blocked whole: player NO ceilings and unprotected YES props are both banned.
- **Two-sided:** across December, CLA-735 found player NO ceilings at +1.5 pp over the mid (2,284 legs). Dec 26 was a bad night for them (copy-weighted −3 pp). The ban is a standing order, not an accuracy claim, and this pass does not argue either way.
- **Audit fix:** the pre-bet audit must tag `PP_OFF_VIOLATES_STANDING_ORDER` and refuse to stage a live ticket with `protected_picks != true` (`protected_picks_audit()`). This enforces an existing order. It is not a research promotion.

---

## 5. F2 — Out-of-time length tax on real fills, and where it comes from

188 complete priced tickets (157 Dec 3–25 from t640, 31 Dec 26 from fills). EV per $ = Σ Π p̂ × payout / Σ stake.

| Posted band | Tickets (Dec 26) | Stake | Median legs | Median r = P/A | EV per $ at mid | Σ P(win) | Wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 30x | 27 (7) | $67.70 | 18 | 1.04 | 0.705 | 3.80 | 1 |
| 30–100x | 39 (8) | $78.00 | 35 | 1.47 / 1.16 (Dec 26) | 0.518 | 0.50 | 0 |
| 100–300x | 38 (5) | $65.85 | 32 | 1.59 / 1.13 | 0.483 | 0.17 | 0 |
| 300–1,000x | 39 (4) | $74.90 | 45 | 1.73 / 1.48 | 0.304 | 0.05 | 0 |
| ≥ 1,000x | 45 (7) | $85.10 | 39 | 4.13 / 2.44 | 0.160 | 0.01 | 0 |

Dec 26 alone: 0.662, 0.553, 0.557, 0.301 and 0.158 by band.

**Decomposition.** ln(EV per $) = Σ ln(p̂/ask) [spread] − ln r [markup]. Geometric means by band:

| Band | Spread factor Π(p̂/ask) | Markup factor 1/r | Spread share of the loss | Spread cost per leg |
|---|---:|---:|---:|---:|
| < 30x | 0.809 | 0.887 | **64%** | 1.09% |
| 30–100x | 0.696 | 0.670 | 48% | 1.06% |
| 100–300x | 0.653 | 0.675 | 52% | 1.16% |
| 300–1,000x | 0.557 | 0.520 | 47% | 1.19% |
| ≥ 1,000x | 0.452 | 0.236 | 36% | 1.38% |

Reading:
- **The half-spread costs about as much as the maker markup.** On short tickets it costs more. Every added leg pays about 1.1% of EV in spread before any markup.
- An 18-leg "safe" 20x ticket loses 19% to spread alone. That is why short tickets with r ≈ 1.04 still return only 0.70 per $.
- Marginal cost of one add: ln(ask/p̂) + e·ln(1/ask).
  - 90c leg with a 1c width: 0.56% + 0.19 × 10.5% = **2.6%**.
  - 96c `*PROT` with a 2c width: 1.05% + 0.19 × 4.1% = **1.8%**, but it delivers only 4.1% of ln-multiplier against 10.5%.
  - Per unit of multiplier, the 96c leg costs 0.45 and the 90c leg 0.25. This is CLA-735's kappa finding ("96c anchors cannot carry the multiplier") expressed as a pre-bet quantity.
- **As placed, the tickets won 1 against Σ P(win) = 4.53 (date z −2.10).** CLA-735 counts 4 wins across 273 tickets, but 3 of those have no fill price and fall outside this panel. With one win, this is a weak count signal. Maya's note below covers it.

*Maya:* P(≤ 1 win | Poisson 4.53) = 0.06, and 3.8 of the 4.53 sits in 27 short tickets (QDa, DEC09A, the D25_* wave). That wave is CLA-735's `*PROT`-under-96c failure. It is evidence for the existing 96c floor, not a new effect.

---

## 6. F3 — K-way split replay with Dec 26 added

Ticker-sorted contiguous parts, applied only when n ≥ 2K. Parts are priced as in §2. "Realized" sums the payouts of parts with no miss; "EV" uses Π p̂.

### 6.1 By era (e = 0.19, floored)

| Era | Tickets / stake | K1 realized / EV | K2 | K3 | K4 | Tickets with any winning part K2 / K3 / K4 |
|---|---|---|---|---|---|---|
| Dec 3–14 | 71 / $81.35 | $0 / $38.68 | $51.19 / $58.54 | $68.69 / $64.46 | $66.00 / $67.13 | 17 / 36 / 49 |
| Dec 15–25 | 86 / $135.21 | $6.66 / $47.07 | $100.72 / $79.83 | $79.92 / $91.32 | $98.07 / $97.00 | 13 / 31 / 53 |
| **Dec 26 (out of time)** | 31 / $154.97 | **$0 / $70.61** | **$58.33 / $100.30** | **$60.58 / $111.36** | **$68.53 / $117.86** | 4 / 13 / 15 |
| All | 188 / $371.53 | $6.66 / $156.36 | $210.24 / $238.67 | $209.19 / $267.14 | $232.60 / $281.99 | 34 / 80 / 117 |

- EV per $: 0.42 / 0.64 / 0.72 / 0.76.
- At e = 0.32 on Dec 26: K2 $59.91 / $104.80, K3 $66.19 / $117.13, K4 $77.47 / $123.96.

### 6.2 Day-clustered tests (15 days)

| Contrast | Sum | Days positive | z |
|---|---:|---:|---:|
| K2 − K1 realized | +$203.57 | 12 | 2.33 |
| K3 − K1 realized | +$202.52 | 14 | **2.67** |
| K4 − K1 realized | +$225.95 | 14 | 2.61 |
| K1 realized − EV (luck) | −$149.70 | | −2.00 |
| K2 / K3 / K4 realized − EV | −$28.44 / −$57.96 / −$49.37 | | −0.46 / −1.09 / −0.95 |

- **Ticket hit rate:** the share of tickets returning something goes from 1 of 188 (0.5%) as placed to 34 (18%), 80 (43%) and 117 (62%) under K = 2, 3, 4. This is the single largest hit-rate lever in this family.
- The realized gain partly reflects the as-placed tickets' bad luck (K1 luck z −2.00). The EV gain does not depend on luck: +$82 to +$126 on $371.53.
- **Still EV-negative everywhere** (0.76 per $ at best), and still a replay priced on a curve, not real quotes. Rung structure is Blaine's call. The display shows it beside the ticket he asked for.

### 6.3 Defect: the closed-form split table needs the floor

Same legs, same p̂; part price with and without the P/A ≥ 1.05 floor:

| Era | e | K | EV unfloored | EV floored | Parts at the floor |
|---|---:|---:|---:|---:|---:|
| Dec 3–14 | 0.32 | 4 | $163.61 (2.01 per $) | $70.55 | 259 of 278 |
| Dec 15–25 | 0.32 | 4 | $218.84 (1.62 per $) | $105.22 | 306 of 344 |
| Dec 26 | 0.32 | 4 | $291.59 (**1.88 per $**) | $123.96 | 113 of 124 |
| Dec 26 | 0.19 | 2 | $129.06 | $100.30 | 44 of 62 |

- EV per $ above 1 is impossible when p̂ ≤ ask and P/A ≥ 1. CLA-706 §6's display table M^(e(1−1/K)) (for example 4.44× at 500x, K4, e = 0.32) has the same flaw.
- Separately, its walk-forward `PriceCurve` anchors ln r at 0 for posted → 1x, which ignores the 6.9% fee on short parts.
- **Fix:** `split_display()` floors every part at 1.05. Replace the closed-form display with per-ticket floored numbers.

---

## 7. F4 — Same-game and same-player coupling on placed legs

Unique valid legs. Per group: misses m, E = Σ(1 − p̂), V = Σ p̂(1 − p̂). Dispersion D = Σ(m − E)²/ΣV (1 = independent). Implied mean pairwise correlation ρ = (Σ(m − E)² − ΣV)/Σ_{i≠j} σ_i σ_j.

| Grouping | Groups | Legs | D | ρ | z |
|---|---:|---:|---:|---:|---:|
| Same entity (player or team) in a game | 2,517 | 4,469 | 1.19 | **0.115** | 2.68 |
| Game, one leg per entity | 334 | 2,517 | 1.43 | 0.038 | 2.77 |
| — NBA | 94 | 1,254 | 0.97 | **−0.002** | −0.15 |
| — NHL | 62 | 641 | 1.67 | 0.052 | 1.87 |
| — NFL | 16 | 121 | 2.01 | 0.077 | 1.48 |
| — NCAAB | 162 | 501 | 1.82 | 0.288 | 2.60 |
| Game, all legs | 334 | 4,469 | 1.57 | 0.017 | 2.89 |

Overall misses: 616 against 618.7 expected. Levels are calibrated; the clustering is in the spread.

Reading for the parlay legs:
- **NBA cross-player legs are independent at the mid**, replicating CLA-104 and CLA-348 with Dec 26 added. GB-145's +6.1c same-maker same-game surcharge (CLA-706 §4), measured on NBA-heavy adds, buys nothing on NBA. A cross-game add at about ask + 0.7c is the cheaper way to add multiplier.
- **NHL and NFL legs couple weakly** (ρ 0.05–0.08). Positive coupling *raises* P(all hit) at a fixed price. With 5 same-game base legs at p 0.9, the linear bound on the lift is about +2.5c. The surcharge (6c) still exceeds the realized coupling value.
- **Same-player legs couple at ρ 0.12.** This is the mechanism behind "never a tighter rung on the same player": a second rung on one player is a correlated, priced duplicate. The prototype enforces one leg per entity (`entity_cap = 1`).
- NCAAB's ρ 0.29 is on few legs per game and is moot: no NCAAB legs on live tickets.
- **Dabble 16:** no RFQ surcharge applies, so coupling matters only for variance. Cap NHL same-game legs on a slip (Sora H742-2).

*Maya:* ρ for NHL/NFL rests on 62 and 16 games. The entity-level ρ includes a player's YES floor and NO ceiling in the same game (anti-correlated by construction when both exist), which would bias ρ down. The positive estimate is therefore conservative.

---

## 8. F5 — Do the meter's cost features carry accuracy? Calibration and walk-forward Brier

### 8.1 Unique valid legs by bin (Dec 3–26)

| Bin | Legs | Mid | Hit | Hit − mid | z |
|---|---:|---:|---:|---:|---:|
| Width ≤ 1c | 1,977 | 0.855 | 0.858 | +0.3 | 0.41 |
| Width 2c | 1,149 | 0.868 | 0.875 | +0.7 | 0.61 |
| Width 3–4c | 840 | 0.873 | 0.875 | +0.2 | 0.13 |
| Width 5–8c | 503 | 0.855 | 0.829 | **−2.6** | −1.36 |
| κ̂ < 1.03 | 418 | 0.740 | 0.725 | −1.5 | −0.72 |
| κ̂ 1.03–1.08 | 1,786 | 0.858 | 0.861 | +0.3 | 0.33 |
| κ̂ 1.08–1.15 | 1,059 | 0.877 | 0.892 | +1.5 | 1.57 |
| κ̂ ≥ 1.15 | 1,202 | 0.895 | 0.884 | −1.0 | −1.03 |
| Mid < 80c | 698 | 0.739 | 0.705 | **−3.4** | −1.69 |
| Mid 80–88c | 1,611 | 0.846 | 0.857 | +1.1 | 1.26 |
| Mid 88–93c | 1,791 | 0.905 | 0.908 | +0.3 | 0.41 |
| Mid 93–96c | 255 | 0.942 | 0.945 | +0.3 | 0.24 |
| Mid 96c+ | 114 | 0.971 | 0.991 | +2.0 | (2.11; 1 miss vs 3.3 expected, Poisson p 0.16) |

### 8.2 Walk-forward haircuts (train Dec 3–17, test Dec 18–26; unique legs, first occurrence)

| Cell | Train n / bias | Test n (games) | Test hit / mid | Brier: mid | Brier: mid + train bias | Test z |
|---|---|---|---|---:|---:|---:|
| Width ≥ 5c | 37 / −13.5 pp | 466 (53) | 0.839 / 0.856 | **0.1288** | 0.1423 (worse) | −0.88 |
| Mid < 80c | 395 / −3.0 pp | 303 (57) | 0.713 / 0.753 | 0.2029 | 0.2014 | −1.16 |
| Either | 424 / −3.6 pp | 681 (67) | 0.805 / 0.821 | 0.1486 | 0.1487 | −0.92 |
| All legs | 2,005 train | 2,464 test | 0.870 / 0.869 | 0.1082 (train 0.1186) | — | — |

**Verdict:** the mid is calibrated out of sample. No cost feature from this family improves on it. Wide (5–8c) and sub-80c legs lean low in both halves, but a fitted haircut does not survive walk-forward. They stay **shadow tags** (`WIDE_5C`, `SUB80`). These are multiplier-efficiency problems (§9), not accuracy fixes.

---

## 9. F6 — Two-sided add-ordering counterfactual: which legs should carry the multiplier?

**Design.** 187 tickets with 4 or more legs ($370.48). For each ticket, keep legs in a given order until the kept legs reach **half the ticket's ln(posted)**. Price the subset from the ticket's fill (e = 0.19, floored) at the same stake. The kept set reaches roughly √posted.

| Order | Median legs | Wins | Σ P(win) | Wins − ΣP (z) | EV | Realized | Misses kept | Hits dropped | Dec 26 wins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **κ̂ ascending** (best multiplier per unit of probability) | 15 | 16 | 17.02 | −0.18 | **$259.71** | $130.00 | 514 | 3,631 | 1 |
| Highest p̂ first ("safest") | 22 | 16 | 15.34 | +0.16 | $225.36 | $228.37 | 551 | 2,144 | 5 |
| Ticker order (neutral) | 18 | 20 | 15.80 | +0.67 | $234.66 | $179.01 | 578 | 3,020 | 2 |
| Lowest ask first | 14 | 13 | 16.38 | −1.04 | $250.26 | $133.45 | 545 | 3,997 | 2 |
| κ̂ ascending, legs with p̂ ≥ 85c first | 18 | 12 | 16.50 | — | $250.72 | $89.09 | — | — | 2 |

Contrasts with "safest first" (15 days):
- κ̂ ordering: EV **+$34.35, positive on 15 of 15 days**; realized −$98.37 (z −0.66).
- Ticker order: EV +$9.29 (13 of 15 days); realized −$49.36 (z −0.40).
- Lowest ask: EV +$24.90 (15 of 15 days); realized −$94.93 (z −0.82).
- "Safest first" luck z +0.04; κ̂ luck z −1.20.

Reading:
- **Two-sided:** every ordering keeps about half of the 1,065 misses. The difference is how many hits each pays for in multiplier.
  - κ̂ reaches the same multiple with 15 legs instead of 22. That gives a higher P(win) (17.0 vs 15.3 summed) and 15% more EV.
  - "Safest first" uses many high-ask legs that carry little multiplier per leg. It drops the fewest hits but keeps more misses.
- **Realized dollars point the other way, but this is noise.** Wins match ΣP under every ordering, and the realized contrast is z −0.66. Realized dollars hang on which few tickets won.
- **The κ̂ advantage rests on the mid being the leg probability.** That holds walk-forward (§8), with one soft spot: κ̂ prefers tight low-ask legs, and κ̂ < 1.03 (mostly sub-80c) ran −1.5 pp. The ≥ 85c-first variant still has +$25 EV over "safest", but won 12 against 16.5 expected (Poisson p ≈ 0.15).
- **Fix candidate F6 (shadow):** inside Blaine's probability floor and every standing rule, order adds by η = κ̂ − 1 + e and stop at his requested multiple. Tie-break by cross-game first (§7). Show `p_win` and EV per $ for the κ̂ build beside the placed build. Never change his rung or floor.

*Maya:*
1. This is a within-ticket replay: the candidate set is limited to legs that were placed. A real κ̂ build draws from the whole pool, where more tight 85–92c legs exist.
2. Parts are priced on the ticket's own fill level, not real quotes.
3. κ̂ uses the same mid that scores EV, so the EV contrast is partly tautological. The test that matters is wins vs ΣP in the κ̂ arm, forward.

---

## 10. Best-quote execution audit (Dec 26 receipts)

| Receipts | With quote lists | Chosen = best quote | Quotes per RFQ |
|---:|---:|---:|---|
| 37 | 15 | **15 of 15** | 5–11 |

- The other 22 receipts store no maker quote list (only `chosen_quote`), so best-quote compliance cannot be audited there.
- **Audit fix:** every receipt must store the full `rfq_attempts[].quotes`, together with `n_quotes` and `second_over_best` (CLA-706 G706-Q).

---

## 11. Fixes ranked by impact on winning tickets (two-sided)

| # | Fix | Hit-rate effect (replay) | What it costs or passes up | Status |
|---|---|---|---|---|
| F1 | Enforce Protected Picks on every ticket in the pre-bet audit | Removes 20 of 37 Dec 26 tickets ($89.67 settled) built from banned families | Player NO ceilings ran +1.5 pp over the December mid (CLA-735). The ban passes those winners. Standing order. | **Existing order; audit check only** |
| F2 | Settlement-completeness guard in post-mortems | Stops a false "20 one-miss tickets" read on Dec 26 (truth: 1) | None | Audit tooling |
| F3 | Split display K = 2..4 beside the requested ticket, floored | Tickets returning something: 0.5% → 18% / 43% / 62%; EV per $ 0.42 → 0.64 / 0.72 / 0.76 | Smaller top prize per part; still EV-negative | Display only; Blaine decides rungs |
| F4 | Replace G706 accept/reject with η ordering to the requested multiple | +15% EV and +1.7 ΣP(win) at half the multiple; 15 vs 22 legs | Realized −$98 vs "safest" (noise, z −0.66); leans to low-ask legs | Shadow |
| F5 | One leg per entity; cross-game before same-game on NBA | Same-player ρ 0.12; NBA same-game ρ 0; surcharge +6c | None on NBA. NHL/NFL coupling is small and positive (a mild loss of a helpful correlation). | Standing rule (entity); cross-game tie-break shadow |
| F6 | Floor the split display (P/A ≥ 1.05) | Removes an impossible EV per $ of 1.6–2.0 from the display | None | Prototype fix |
| — | Wide-quote and sub-80c haircuts | No walk-forward Brier gain | — | Rejected; shadow tags only |

---

## 12. Prototype G742 (`CLA-742_scripts/cla742_add_ranker.py`, not executed)

### 12.1 Feature definitions

| Feature | Definition |
|---|---|
| `valid_book` | bid ≥ 0.30 and ask − bid ≤ 0.08 |
| `p_hat` | (ask + bid)/2 if valid, else ask − 0.01 |
| `kappa_hat` | ln(p_hat)/ln(ask); ∞ if ask ≥ 1 |
| `eta` | kappa_hat − 1 + e; e = 0.19 default, band 0.09–0.415 |
| `spread_cost` | ln(ask/p_hat) |
| `markup_cost` | e · ln(1/ask) |
| `cum_ln_posted` | Σ −ln(ask) over selected legs |
| Split part price | A_i · max(1.05, r · (A/A_i)^e), r = P/A of the quoted ticket or the curve |

### 12.2 Builder pseudocode (shadow)

```
inputs: candidate legs C (after G706 BLOCK/REQUOTE gates), Blaine's target multiple M and floor f, base legs B
for c in C: p = p_hat(c); tags: UNDER_BLAINE_FLOOR if p < f; PROT_YES_UNDER_96C; NO_VALID_BOOK
order C by (eta asc, cross-game before same-game for NBA, ticker)
selected = B; have = Σ -ln ask(B)
for c in order:
    if hard tag: skip
    if entity(c) already selected: tag ENTITY_CAP_SWITCH_PLAYER; skip      # never a tighter rung, switch player
    select c; have += -ln ask(c)
    stop when have >= ln M
if have < ln M: tag TARGET_SHORT (Blaine decides; never relax a floor or rule to reach it)
display: p_win = Π p_hat, EV per $ at the curve price, split_display K = 2..4 (floored)
pre-bet audit: protected_picks_audit(receipt) == [] else BLOCK staging; store full quote lists
post-mortem: usable_miss_count(settlement) or join leg grades; never read first-miss counts as final
Dabble: dabble_row -> exactly 16 legs or ABSTAIN; one leg per entity; NHL after ~2:30 PM PT reports
```

### 12.3 Constants

| Constant | Value | Basis |
|---|---|---|
| `E_DEFAULT`, `E_LO`, `E_HI` | 0.19, 0.09, 0.415 | CLA-706 §2.3 |
| `R_FLOOR` | 1.05 | Fee 1.069 × short-ticket quote/A ≈ 0.98 |
| `VALID_MIN_BID`, `VALID_MAX_WIDTH` | 0.30, 0.08 | CLA-713 |
| `INVALID_BOOK_HAIRCUT` | 0.01 | CLA-706 p̂ = ask − 1c |
| `PROT_YES_MIN_ASK` | 0.96 | Standing rule |
| `entity_cap` | 1 | Standing switch-player rule; ρ 0.12 (§7) |
| `DABBLE_LEGS` | 16 | Standing rule |

### 12.4 Shadow-output schemas

**`cla742.add_rank.v1`** (one line per candidate leg per build):

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticker`, `side`, `cls`, `game`, `entity` | str | Identity; `cls` from the ticker (CLA-706 `classify`) |
| `ask`, `bid`, `width_c`, `p_hat`, `valid_book` | float, float/null, int/null, float, bool | Quote |
| `kappa_hat`, `eta`, `spread_cost`, `markup_cost`, `total_cost`, `e_used` | float/null | Efficiency |
| `rank`, `selected`, `cum_ln_posted`, `target_ln_posted` | int, bool, float, float | Build trace |
| `same_game_as_selected` | bool | Shadow tie-break input |
| `tags` | list | `UNDER_BLAINE_FLOOR`, `PROT_YES_UNDER_96C`, `NO_VALID_BOOK`, `ENTITY_CAP_SWITCH_PLAYER`, `TARGET_SHORT`, plus G706 reasons |

**`cla742.ticket_audit.v1`** (one row per staged or placed ticket):
- `ticket_label`, `n_legs`, `posted`, `target_multiple`, `p_win_mid`, `ev_per_dollar_mid`.
- `spread_factor` (Π p̂/ask), `markup_factor` (1/r).
- `splits` [{K, ev_per_dollar, p_any_win, parts_floored}].
- `protected_picks`, `pp_tags`.
- `n_quotes`, `chosen_is_best`, `second_over_best`.
- Post-mortem fields: `settlement_complete`, `misses_final` (from leg grades), `misses_at_settlement`.

**`cla742.dabble16.v1`:** `label`, `action` (`SLIP_16` / `ABSTAIN`), `legs[16]`, `p_all`, `exp_misses`, `n_eligible`.

---

## 13. Promotion criteria (nothing reaches live tickets without Blaine's yes)

| Gate | Shadow minimum | Promote to Blaine if |
|---|---|---|
| **G742-AUDIT** (Protected Picks check, quote-list storage, settlement guard) | None: these enforce existing standing orders and fix audit tooling | Show Blaine; it changes no bet selection |
| **G742-K** (η ordering) | 15 slates of shadow builds from the full prewarm pool at Blaine's actual rungs and floors | (a) wins vs Σ P(win) in the κ̂ build |z| < 2; (b) forward EV per $ at real quote-only RFQ prices above the placed build in each of 3 weeks (RFQs by Blaine/Grok only; research workers may not send them); (c) realized κ̂ − placed day-clustered t ≥ 3.0 |
| **G742-S** (split display, floored) | 15 slates | Same as G706-T, using floored prices; display only |
| **G742-SG** (NBA cross-game tie-break) | Needs G706-SG's forward RFQ experiment | Same-game surcharge ≥ 3c at t ≥ 3.0 on ≥ 50x bases and NBA cross-player ρ within ±0.02 forward |
| Haircuts (wide, sub-80c) | Rejected (§8.2) | — |

**Holdout:** Dec 27+ stays sealed. On first unseal, score G742-K wins vs ΣP and the K = 2..4 floored replay once, as pre-registered here, before any refit.

---

## 14. Multiple-testing ledger (this brief)

| Test | Looks |
|---|---:|
| §3 meter cells (4 slopes × 2 actions) | 8 |
| §6 split (3 eras × 8 cells, 3 gain z, 4 luck z, 1 wins-vs-ΣP z) | 32 |
| §6.3 floor comparison | 12 |
| §7 coupling (3 groupings + 4 sports + 2 game-level views) | 9 |
| §8.1 calibration bins | 13 |
| §8.2 walk-forward haircuts | 3 |
| §9 orderings (4 arms × 3 statistics + 3 contrasts + 1 floor variant) | 16 |
| **Total** | **93** |

That is on top of about 335 in CLA-640/670/706. The largest |z| values are the split gain (2.67), game-level miss clustering (2.89) and same-entity coupling (2.68). None survives Holm, and all are replays. **Promotions: 0.**

---

## 15. Maya's red-team summary

1. **Panel provenance.** Leg outcomes come from CLA-713's placed-leg file (built from tracker and settlement joins) via CLA-735. Dec 26 tickets carrying 26DEC27 legs have those legs absent, so their miss counts are lower bounds. That never turns a loss into a win.
2. **Copy-sharing.** Tickets share legs across waves (CLA-735 S735-2), so ticket outcomes are not independent within a day. All ticket-level z values are day-clustered for that reason. Leg-level z values use unique legs.
3. **Curve pricing.** Split parts and half-multiplier subsets are priced from each ticket's fill with an assumed slope and a 1.05 floor, not real quotes. The floor binds on most parts, so results are sensitive to it.
4. **The κ̂ EV advantage is computed with the same mid it ranks on.** Only the forward wins-vs-ΣP test can show it is real.
5. **The Protected Picks reading is from ledger rows.** Revenue $0.00 on lost tickets is what Kalshi reported, as relayed by the grader. A partial rebate paid as a separate transfer would not appear in these rows. Confirm with Blaine or the Kalshi rulebook before treating the per-leg reading as settled.
6. **Two-sided reminder:** the Dec 26 Protected-Picks-off tickets lost on banned families, but those families were not worse than the mid across December. The standing order, not this evidence, is why they stay banned.

---

## 16. Sora: exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there, because this brief is report-only)

- **H742-1 (for Maya): quote width is the hidden length tax.** About 1.1% per leg goes to the half-spread before any maker markup. Test: on the prewarm pool, rank legs by η and measure how many legs a 100x build needs at floor 85c versus the placed builds. A spread-aware build could cut leg count by about 30% at the same multiple (15 vs 22 here).
- **H742-2: NHL same-game coupling for Dabble 16.** ρ ≈ 0.05 across NHL players in a game means a slip with 4+ legs from one NHL game has fatter miss tails. Test on CLA-713 Dabble replays: P(16/16) and P(≥ 2 misses) by maximum legs per game.
- **H742-3: maker midpoint vs Kalshi mid.** If makers price combos off their own leg mids rather than the ask, the "markup" partly refunds the half-spread on tight legs. Test: regress ln(P/Π mid) instead of ln(P/A) on ln posted in CLA-706's fills. If the slope falls toward 0, need = mid^(1−e′) with e′ small, and the meter becomes meaningful for tight legs.
- **H742-4: what `*PROT` actually protects.** 23 of 205 December settlements record void legs. Join their `missed_legs`/leg grades to tickers to see whether voids fall on `*PROT` legs whose player was out, and how the ticket price was re-struck. This is the remaining Protected Picks unknown.
- **Dead end:** using the meter's cost or width features as accuracy predictors. The mid absorbs them walk-forward (§8).

---

## 17. Files (`CLA-742_scripts/`)

| File | What |
|---|---|
| `cla742_add_ranker.py` | Prototype G742 (not executed) |
| `cla742_jq_stages.md` | jq programs for every table |
| `README.md` | Inputs and traps |
| `combos742.jsonl`, `tprice_t640.jsonl`, `tprice_d26.jsonl` | Price tables |
| `settle742.jsonl` | Dec 21–26 settlements |
| `tickets742.jsonl` | 273-ticket table |
| `ksplit742.jsonl` | Split replay (188 tickets) |
| `halftrim742.jsonl` | Ordering replay (187 tickets) |
| `receipts_d26_audit.jsonl` | Dec 26 receipt audit |
