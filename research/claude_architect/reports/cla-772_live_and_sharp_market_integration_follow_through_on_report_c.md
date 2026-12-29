# CLA-772: Live and sharp-market integration of CLA-740 (follow-through on the Dec 28 03:00 PT nightly instruction review), pass 2

**Worker:** Claude Architect, Worker 8. **Written:** Dec 28, 2026, 10:06 to about 10:45 AM PT.
**Builds on:** `cla-740_failure_mode_and_post_mortem_review_follow_through_on_report.md` (pass 1, "CLA-740"). It also reuses two extracts built by sibling live-integration passes: the per-leg clocks in `CLA-765_scripts/l765.jsonl` (lead to start, tracker quote age, 60-minute steam, injury news in flight) and the fill table `CLA-740_scripts/tk740.jsonl`. It does not repeat CLA-765's lead, news-latency and supply tables. It applies them to **CLA-740's leg classes and ticket-price findings**, which no earlier pass had done.
**Scope and safety:** research, spec and prototype only. The research-only hold of Dec 27 applies. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, touched no daemon and changed no git state. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. Sports in the panel: NBA, NFL, NHL, NCAAB and NCAAF. MLB has no placed December legs. There is no soccer, tennis or UFC.
**Holdout:** every graded outcome is from a game on or before **Dec 26, 2026**. `tk740.jsonl` already drops the one ticket with 26DEC27 legs (CLA-740 §9.1). `l765.jsonl` covers games Dec 3–26. The 15 RFQ receipts in §4 are Dec 26 slates with Dec 26 legs only. No Dec 27+ result, settlement or fill was opened.
**Tools:** inline one-line `jq` only (this runner refuses `python3`). Programs and check values are in `CLA-772_scripts/README.md`. The Python prototype (§7) was written but **not executed**.

---

## 1. Summary

CLA-740 found three things that matter for winning tickets:
- Two leg classes carry all the excess misses: *PROT YES under 96c and NCAAB.
- Big posted multiples get filled at a fraction of the posted price.
- Ladder rungs are near-copies of each other.

It did not ask **when** a leg or ticket goes wrong relative to the live market: the game clock, quote age, sharp steam and injury news. This pass adds those clocks and asks a second question CLA-740 left open: is the maker's fill discount predictable before the RFQ, and does live state change it?

1. **The maker's fill discount is predictable from two numbers, and padding the posted multiple loses on both hit rate and value.**
   - Fit on Dec 1–22 (172 tickets): log(fill/posted) = 0.839 − 0.398·log(posted) + 0.184·log(legs).
   - Out of sample on Dec 23–26 (69 tickets), its RMSE is 0.432, against 0.465 for posted alone and 0.552 for a constant.
   - Net payout therefore grows only as about posted^0.60, while P(all legs hit) falls as 1/posted. Every leg added past the target cuts the hit probability by its full ask and gets back only part of that in payout.
   - For a 1000x target at 90c legs: posting at 1.0x target gives a 320x predicted fill at a 0.14% hit chance. Posting at 2.0x target (CLA-740's F2 ceiling) gives 494x at 0.07%. The hit chance halves for 1.54 times the payout, and EV at the ask goes from −$0.54 to −$0.63 per $1.
   - **The ceiling should be 1.0x target, not 2.0x**, and the receipt should show the predicted fill so Blaine sees the trade before the RFQ.
2. **Live state does not move the maker's discount in a stable way.** With posted multiple and leg count controlled, none of these held its sign from train to test:
   - in-play share (factor 0.86 overall, 1.02 on test)
   - news in flight (1.17, then 0.88)
   - re-buying after a price rise (0.85, then 1.04, posted-only model)
   - The only directional hint is stale leg quotes. A median leg-quote age over 90 minutes gave 0.93 overall and **0.76 on test** (n 16, SE 0.09), against 1.04 at 31–90 minutes, but train was flat.
   - So D26LATE's poor fills (r 0.19–0.60) come from size, not from being in play. Quote staleness is a shadow check on fills, not a rule.
3. **Maker depth collapses above about 250x.** On the 15 Dec 26 receipts that log every maker quote:
   - Tickets up to about 100x drew 6–11 quotes. On 9 of 10, the best and second-best payouts were within 4–18%.
   - Tickets ≥ 250x drew 5–7 quotes. On 4 of 5, the second best was 1.3–3.0 times worse.
   - The best quote on the 6,589x-posted D26_PROT_1000X paid 1,250x gross; the second paid 1,111x. A re-quote at big multiples depends on a single maker.
4. **CLA-740's residual leg pool stays calibrated through every pregame clock, so swaps are safe pregame.** These are legs that are neither *PROT YES under 96c nor NCAAB, counted contract-first and scored against the placer mid:
   - Lead > 180 min: +0.6 pp (n 1,000)
   - Lead 60–180 min: +1.3 (n 876)
   - Lead 0–60 min: +4.2 (n 952, t 2.35)
   - First 20 live minutes: −1.5 (n 156, t −0.75)
   - After 20 live minutes: +1.9 (n 294)
   - The *PROT YES under 96c class is worst in the first 20 live minutes (−12.3 pp, n 46, 6 games) and at 60–180 min (−5.5, n 100). It has **no tracker age or steam on any leg**, so neither the age gate nor the steam gate can see it. The only *PROT gates that work today are price and clock.
5. **The shared-NO effect is selection, not stale news.** These are NO legs under 95c, not NCAAB, contract-first. A leg on more than 20% of a slate's tickets (CLA-740's S1):
   - Train: −4.1 pp (n 234, 35 games). Test: −1.9 (n 32, 11 games).
   - The unshared NO legs hit **+3.7 (t 3.02) and +3.1 (t 2.24)** over the mid.
   - The contrast is −7.8 pp on train (z ≈ −2.4) and −5.0 on test (z ≈ −0.9).
   - The shared legs are almost all player ceiling NOs (252 of 266). The shortfall is no smaller when the quote was flat for an hour (−5.7, n 104), and only one shared leg had steam.
   - So the builder over-reuses the same few ceilings. Steam and news gates will not catch this. A reuse cap with a swap will.
6. **Walk-forward ticket impact.** On the 84 Dec 23–26 tickets (3,436 leg copies), using only Dec 1–22 class gaps:

   | Basis | Expected held wins |
   |---|---|
   | Price | 3.56 |
   | Class-corrected | 3.50 |
   | Swap *PROT YES under 96c at equal price | 4.26 (+22%) |
   | Also swap shared-NO and live-0–20 legs | 5.33 (+52%) |

   The +22% replicates CLA-740's +24% on a different price basis (mid rather than ask). The extra +25% from shared-NO swaps is new, but it rests on a z ≈ −2.4 train contrast, so it is a **shadow** item.
7. **Deliverable.** `cla772.live_fill_gate.v1` has:
   - per-leg checks at the placement second: book re-read, injury feed age, teammate-Out hold, live 0–20 block, price memory, sharp reprice, the R1 swap, the wide-quote block, and the S1 label
   - per-ticket checks: posted ≤ 1.0x target, predicted fill, RFQ depth, wave Jaccard, same-player unstack
   - a shadow schema and promotion criteria

   **Nothing here goes live without Blaine's yes.**

---

## 2. What is new relative to CLA-740 and the sibling live passes

| Question | CLA-740 | CLA-765 / 766 | This pass |
|---|---|---|---|
| Is the fill discount predictable before the RFQ? | Bands by posted multiple (§4.2) | – | 2-regressor model, walk-forward RMSE (§3.1) |
| Does in-game state, news or staleness change the discount? | – | – | Residual factors with train/test (§3.2) |
| How deep is the maker book? | – | – | Quote count and best/second spread (§4) |
| Is CLA-740's residual (swap-target) pool safe at every clock? | Overall +0.5 vs ask | Lead table over all classes | Per CLA-740 class × lead, age, steam, news (§5) |
| Is shared-NO (S1) a steam or news effect? | Share sweep only | – | S1 × phase, steam, class, vs unshared (§6) |
| Ticket impact of combined live swaps, walk-forward | *PROT96 swap only (ask basis) | R96 placebo | 4-class swap on Dec 23–26 tickets (§6.3) |

Definitions used throughout:
- **r** = net fill multiple ÷ posted multiple. At ask-implied leg probabilities, EV per $1 = r − 1 (CLA-740 §3).
- **Posted** = 1 / Π(ask).
- **Placer mid `p2`** = the price the placer used (mid, then ask, then tracker mid; CLA-765 convention).
- Leg statistics are **contract-first** (each slate-contract once, at its first placement) to avoid copy inflation (CLA-715), with standard errors clustered by game.
- NCAAB stays off live tickets under the standing order whatever its calibration. It is shown only for completeness.

---

## 3. Multiplier efficiency: a pre-RFQ fill model

### 3.1 Model and walk-forward

Data: the 241 tickets in `tk740.jsonl` with a full price record. Train is Dec 1–22 (172 tickets), test is Dec 23–26 (69 tickets).

| Model (fit on train) | a | b (log posted) | c (log legs) | Test bias (log) | Test RMSE (log) |
|---|---|---|---|---|---|
| Constant (train mean) | – | – | – | +0.226 | 0.552 |
| f1: posted only | 1.314 | −0.369 | – | −0.009 | 0.465 |
| **f2: posted + legs** | **0.839** | **−0.398** | **+0.184** | −0.048 | **0.432** |

Reading:
- At a fixed posted multiple, doubling the leg count raises r by 2^0.184 = **1.14x**. For the same payout target, a maker pays more for many high-ask legs than for a few low-ask legs.
- At ask-implied probabilities, P(hit) is the same either way, 1/posted. The calibration checks in CLA-740 §4.3 (`ask80`) and §5 below show high-ask residual legs are no worse calibrated. So, among equally calibrated legs, **build toward a target with 90c+ legs rather than 75–85c legs.**
- A test RMSE of 0.43 log units is a typical error of about 1.5x. The model sets expectations and flags outliers; it cannot promise a fill.
- Spot checks on Dec 26 receipts:

  | Ticket | Predicted r | Actual r |
  |---|---|---|
  | D26_PROT_1000X | 0.17 | 0.18 |
  | D26_PROT_500X | 0.32 | 0.56 |
  | D26W2_80_100X | 0.67 | 0.93 |

### 3.2 Does live state move the discount? (residual factor = exp(mean log residual))

Under f2 (`q5_fill_state_f2.json`). "All" uses residuals from the train fit, so it is partly in-sample; "Test" is Dec 23–26 only.

| State (ticket level) | All: n, factor (SE) | Test: n, factor (SE) | Stable? |
|---|---|---|---|
| Any in-play leg | 41, 0.86 (0.07) | 12, 1.02 (0.06) | No |
| Pregame only | 147, 1.04 (0.05) | 26, 0.87 (0.08) | No |
| Median leg quote age ≤ 30 min | 40, 1.06 (0.08) | 3, 1.08 (0.41) | n too small |
| Median leg quote age 31–90 min | 73, 0.99 (0.06) | 19, 1.04 (0.06) | – |
| Median leg quote age > 90 min | 65, 0.93 (0.08) | 16, **0.76 (0.09)** | Direction only; train flat (≈0.99) |
| Any injury news in flight (CLA-765 `nkall`) | 62, 1.17 (0.07) | 26, 0.88 (0.08) | No (flips) |
| *PROT YES under 96c ≥ 25% of legs | 53, 0.94 (0.07) | 28, 0.83 (0.09) | Direction only |
| ≥ 90% of matched legs TIGHT | 83, 0.93 (0.06) | 18, 0.94 (0.09) | No effect |

Conclusions:
- **Phase.** In-play legs do not get a systematically worse fill once size is controlled. CLA-740 F4 (block started games) stays justified by the *PROT live 0–20 accuracy result (§5) and by the standing preference for pregame tickets, not by fills.
- **Staleness.** A posted multiple built from asks more than 90 minutes old filled 24% under the model on Dec 23–26. That is consistent with the posted multiple overstating a market that had moved, which is the CLA-725 finding that build mids are not calibrated after moves. It is one test window, so it is a **shadow check (P1)**. It also costs nothing: re-read the book before computing the posted multiple.
- **News.** Not a fill signal.

### 3.3 The posted-multiple ceiling: 1.0x target beats 2.0x

Arithmetic from f2 (`q6_post_ceiling_tradeoff.jsonl`). Legs at a mean ask of 0.90. P(hit) uses CLA-740's residual gap of +0.5 pp per leg; EV at the ask alone is r − 1.

| Target | Posted = k × target | Legs | Predicted r | Predicted net fill | P(all hit) | EV per $1 (+0.5 pp legs) | EV per $1 at ask |
|---|---|---|---|---|---|---|---|
| 100x | 1.0 | 44 | 0.74 | 74x | 1.27% | −$0.06 | −$0.26 |
| 100x | 2.0 | 50 | 0.58 | 116x | 0.66% | −$0.24 | −$0.42 |
| 250x | 1.0 | 52 | 0.53 | 133x | 0.53% | −$0.29 | −$0.47 |
| 250x | 2.0 | 59 | 0.41 | 207x | 0.28% | −$0.43 | −$0.59 |
| 500x | 1.0 | 59 | 0.41 | 207x | 0.28% | −$0.43 | −$0.59 |
| 500x | 2.0 | 66 | 0.32 | 320x | 0.14% | −$0.54 | −$0.68 |
| 1000x | 1.0 | 66 | 0.32 | 320x | 0.14% | −$0.54 | −$0.68 |
| 1000x | 2.0 | 72 | 0.25 | 494x | 0.07% | −$0.63 | −$0.75 |

- Every row with k = 2 has about half the hit probability and lower EV than k = 1. Under this model, padding never pays.
- The cost of k = 1 is that **the realized multiple will usually come in under the target**: about 74x on a 100x target and 320x on a 1000x target. That is a product decision for Blaine, not a research promotion. The receipt should show `fill_hat` before the RFQ, so that "under target" is expected rather than discovered.
- The 95c-leg rows in the saved file show positive EV at k = 1 for 100–250x. **Do not use them.** They need 90–130 legs, beyond nearly all the data (only 5 tickets had 100+ legs), and they compound a +0.5 pp gap that is itself not significant (z +0.97, CLA-740 §4.4).

---

## 4. RFQ maker depth (15 Dec 26 receipts with `rfq_attempts`)

| Ticket | Legs | Posted | Quotes | Best (gross x) | Second (gross x) | Best / second payout | Net fill | r |
|---|---|---|---|---|---|---|---|---|
| D26W3_90_MAX | 27 | 10.2 | 8 | 10 | 10 | 1.07 | 9.7 | 0.95 |
| D26W2B_F85_15X | 23 | 14.9 | 8 | 15 | 14 | 1.08 | 14.2 | 0.95 |
| D26W2B_F80_17X | 24 | 17.2 | 6 | 17 | 15 | 1.16 | 16.2 | 0.94 |
| D26_80_50X | 35 | 55.0 | 9 | 53 | 48 | 1.11 | 49.2 | 0.90 |
| D26_85_50X | 34 | 55.2 | 8 | 53 | 50 | 1.05 | 49.2 | 0.89 |
| D26W3_80_MAX | 32 | 61.9 | 8 | 59 | 56 | 1.06 | 55.0 | 0.89 |
| D26W4_MAX99X | 41 | 98.4 | 7 | 91 | 83 | 1.09 | 85.0 | 0.86 |
| D26W3_85_MAX | 39 | 98.5 | 6 | 91 | 42 | 2.18 | 85.0 | 0.86 |
| D26W4_100X | 41 | 100.6 | 7 | 91 | 77 | 1.18 | 85.0 | 0.85 |
| D26W2_80_100X | 29 | 105.8 | 11 | 105 | 101 | 1.04 | 98.4 | 0.93 |
| D26W2_80_250X | 36 | 264.0 | 7 | 233 | 120 | 1.93 | 217.4 | 0.82 |
| D26_PROT_250X | 99 | 423.8 | 5 | 357 | 263 | 1.36 | 333.8 | 0.79 |
| D26W2_80_500X | 43 | 574.8 | 5 | 435 | 145 | 3.00 | 406.4 | 0.71 |
| D26_PROT_500X | 113 | 1,279 | 5 | 769 | 588 | 1.31 | 719.0 | 0.56 |
| D26_PROT_1000X | 126 | 6,589 | 5 | 1,250 | 1,111 | 1.13 | 1,168 | 0.18 |

Readings:
- **The best maker caps the payout.** Best gross over posted runs 0.98 → 0.88 → 0.76 → 0.60 → 0.19 as the posted multiple rises from 10x to 6,589x. The cap on Dec 26 was about 1,250x, consistent with the ~1,000–1,300x fills in CLA-740 §4.2.
- **Competition thins above about 250x.** At ≤ 100x, 9 of 10 tickets had a second quote within 18% of the best. At ≥ 250x, 4 of 5 had the second 31% to 200% worse. A re-quote at large multiples is a bet on one maker's mood, not on competition.
- **Identical fills across rungs** (85.02x on three tickets, 49.25x on two) mean the best maker returned the same price to near-duplicate ladders. That is CLA-740 F3's overlap problem seen from the maker's side: the maker treats them as one risk.
- This is a descriptive sample from a single day. The depth thresholds in §7 (≥ 6 quotes, best/second ≤ 1.15) are **shadow labels**.

---

## 5. CLA-740's leg classes × live clocks (contract-first, vs placer mid, game-clustered)

Source: `q3_class_state.json`, from `l765.jsonl` legs on games Dec 3–26. The NCAAB rows are informational only (the standing order keeps NCAAB off live tickets).

### 5.1 Lead to start (negative = in play)

| Class | > 180 min | 60–180 | 0–60 | Live 0–20 | Live > 20 | No start time |
|---|---|---|---|---|---|---|
| *PROT YES under 96c | −2.7 (302, 20 g, t −1.07) | **−5.5** (100, 20 g) | −1.4 (69) | **−12.3** (46, 6 g, t −1.69) | +3.7 (19, 2 g) | −1.8 (201) |
| Residual | +0.6 (1,000) | +1.3 (876) | **+4.2** (952, t 2.35) | −1.5 (156, t −0.75) | +1.9 (294) | +0.1 (260) |
| NCAAB (info) | +1.9 (232) | −5.9 (203, t −1.94) | +6.9 (73) | – | +28.5 (47) | – |

Hit rates for the key cells:
- *PROT YES under 96c, live 0–20: 73.9% hit against an 86.2% price.
- Residual, 0–60 min: 90.1% against 85.9%.
- Residual, live 0–20: 85.3% against 86.7%.

### 5.2 Quote age, steam and news

| Class | Cell | n (games) | Hit | Price | Gap (pp) | t |
|---|---|---|---|---|---|---|
| Residual | Tracker quote age ≤ 30 min | 532 (98) | 84.0 | 86.2 | −2.2 | −1.14 |
| Residual | Age 31–90 | 770 (107) | 88.8 | 86.7 | +2.1 | +1.80 |
| Residual | Age 91–240 | 538 (97) | 87.4 | 86.4 | +1.0 | +0.68 |
| Residual | Age > 240 | 205 (71) | 89.3 | 86.2 | +3.0 | +1.38 |
| Residual | 60-min steam ≥ 3c against our side | 13 (9) | 69.2 | 82.1 | −12.8 | −0.89 |
| Residual | Steam ≥ 3c for our side | 16 (9) | 93.8 | 85.2 | +8.5 | +1.25 |
| Residual | Flat (no ≥ 3c steam) | 1,901 (120) | 87.3 | 86.3 | +1.0 | +1.11 |
| Residual | Injury news in flight (public, not yet in our snapshot) | 114 (21) | 87.7 | 86.8 | +1.0 | +0.28 |
| *PROT YES < 96c | News in flight | 60 (9) | 83.3 | 86.1 | −2.8 | −0.47 |
| *PROT YES < 96c | Tracker age / steam | – | – | – | – | none exists |

What this means for live integration:
1. **The swap target is safe pregame.** Residual legs are at or above the mid at every pregame lead and every quote age, so CLA-740's F1 swap (replace a *PROT YES under 96c with a residual-class leg at equal price) does not need an extra live gate pregame.
2. **The first 20 live minutes are where both classes go wrong.** It is the worst cell for *PROT YES under 96c (−12.3) and the only negative pregame-or-live cell for the residual (−1.5, not significant). This supports CLA-765's L3 block on *PROT YES and alt-spread NO, and CLA-740's F4 started-game block.
3. **The age gate cannot be an accuracy veto.** Fresh tracker quotes are *slightly worse* (−2.2): fresh quotes are mostly on in-play legs. The age check belongs on the **fill** side (§3.2), where a stale book inflates the posted multiple.
4. **Steam on the residual has the expected sign but tiny n** (13 against, 16 for). A ≥ 3c sharp move against the leg should **reprice it down** (p = min(mid_now, mid_now + move)), never raise it. That matches CLA-645, CLA-647 and CLA-765 (steam passes through to the mid).
5. ***PROT legs have no tracker path at all.** The Odds API sharp-book poll is the only route to steam on *PROT floors (§7.3). Until it is mapped, *PROT gates are price (≥ 96c) and clock (L3) only. No *PROT leg may be "boosted" by any live signal.

---

## 6. Shared NO legs, and the combined walk-forward ticket effect

### 6.1 S1 is selection, not stale information

NO legs under 95c, excluding *PROT YES under 96c and NCAAB, contract-first. Share = distinct tickets carrying the contract on that slate ÷ distinct tickets on that slate.

| Cell | n (games) | Hit | Price | Gap (pp) | t |
|---|---|---|---|---|---|
| S1 shared (share > 0.20), train Dec 3–22 | 234 (35) | 84.2 | 88.3 | **−4.1** | −1.39 |
| S1 shared, test Dec 23–26 | 32 (11) | 84.4 | 86.3 | −1.9 | −0.34 |
| Unshared, train | 1,674 (121) | 88.0 | 84.3 | **+3.7** | **+3.02** |
| Unshared, test | 607 (40) | 89.1 | 86.0 | **+3.1** | +2.24 |
| S1, flat 60-min quote | 104 (30) | 80.8 | 86.5 | −5.7 | −1.19 |
| S1, no tracker path | 161 (23) | 87.0 | 89.2 | −2.3 | −0.73 |
| S1, pregame > 60 min | 187 (33) | 84.0 | 87.7 | −3.8 | −1.08 |
| S1, in play | 27 (3) | 85.2 | 87.8 | −2.6 | −0.70 |
| S1, player ceiling NO | 252 (46) | 83.3 | 87.9 | −4.6 | −1.65 |
| S1, tail-total NO | 6 (5) | 100 | 92.2 | +7.8 | – |
| S1, alt-spread NO | 8 (8) | 100 | 89.2 | +10.8 | – |

Reading:
- The shortfall does not come from moving markets: only 1 of 266 shared legs had a ≥ 3c hourly move, and the flat-quote cell is the worst one.
- The shared legs are the same few player ceilings re-used across a slate, the ones the ranker likes most. This matches CLA-765's entity-reuse finding (one player on 28 of 38 Dec 26 tickets).
- **Fix:** a reuse cap with a swap to an *unshared* NO or a tail-total NO. Tail-total NO was 66 of 67 at mid ≥ 0.85 in CLA-765, and is +7.8 here (n 6). Waiting for a live signal would not fix it.
- **The contrast replicates in sign** (−7.8 pp train, −5.0 test) but not in significance on test (z ≈ −0.9). S1 stays shadow.
- The unshared-NO result (+3.1 to +3.7 over the mid, t 2.2–3.0) restates the CLA-740 residual finding with a mid basis. It does **not** license boosting NO legs: price is mid, and unshared NO ceilings are still subject to the "no NO ceiling traps" order.

### 6.2 Train class gaps (Dec 1–22, contract-first, vs placer mid)

| Class (assigned in this order) | n | Gap (pp) |
|---|---|---|
| A *PROT YES under 96c | 310 | −4.3 |
| B NCAAB (off live tickets regardless) | 558 | +2.0 |
| C Live 0–20 *PROT or alt-spread NO | 0 (no train contract) | not corrected |
| D Shared NO (share > 0.20, < 95c) | 233 | −4.2 |
| E Residual | 2,298 | +2.7 |

### 6.3 Walk-forward expected held wins, Dec 23–26 (84 tickets, 3,436 copies)

Flagged copies on the test tickets: 1,325 of class A, 1 of B, 13 of C and 303 of D.

| Basis | Expected wins | vs class-corrected |
|---|---|---|
| Price product | 3.56 | – |
| Class-corrected (train gaps) | 3.50 | 1.00 |
| Swap A for E at equal price (CLA-740 F1) | 4.26 | **+22%** |
| Swap A, C and D for E at equal price | 5.33 | **+52%** |

Caveats (Maya):
- **Supply.** The swaps assume a residual-class leg exists at the same price. CLA-765 §7 found a median of only 2–6 compliant 96c+ *PROT players per pool, peaking 3–6 h before start. So the A-swap will often have to use a game line or a tail-total NO rather than another *PROT floor.
- **Optimistic in absolute terms.** The residual's +2.7 pp is compounded over about 40 legs. The **ratios** are the fair comparison.
- **The D-swap gain (+25% on top of A) rests on S1.** Its train contrast is z ≈ −2.4 and it was not significant on test, so it gets no credit until §8's criteria are met.

---

## 7. Specification: `cla772.live_fill_gate.v1` (shadow only)

Prototype: `CLA-772_scripts/cla772_live_fill_gate.py` (stdlib, **not executed**). It adds to CLA-740's R1–R7 and CLA-765's L1–L5, and uses their names where a rule is inherited.

### 7.1 Timing (all clocks from the Odds API or ESPN start time, never the Kalshi fallback start, which runs 3 h late: CLA-649)

| Window | What runs | Why |
|---|---|---|
| T−6 h to T−3 h | Build pool; apply R1 swaps and R2 (NCAAB off); choose swap legs | Compliant 96c+ *PROT supply peaks here (CLA-765) |
| T−3 h to T−30 min | Wait for injury news on NHL and NBA slates (goalies ~2:30 PM PT); the teammate-Out hold (L2) can fire | Kalshi lags ESPN 10–20 min (CLA-114); our snapshot lags public news by a median 53 min (CLA-765) |
| T−90 to T−0 | **Preferred placement**; final re-read (P1) | Residual 0–60 min +4.2 pp; pregame tickets per standing order |
| Placement second | All leg and ticket checks below; RFQ; depth label | – |
| T+0 to T+20 | **Block** *PROT YES and alt-spread NO (L3); F4 blocks any started game unless Blaine asked for a live ticket in-session | *PROT YES < 96c −12.3 pp live 0–20 |
| After fill | Log `r`, `r_hat`, depth, verdict; grade once after settlement | Post-mortem |

### 7.2 Exact features and thresholds

| ID | Feature (exact definition) | Threshold → action | Status |
|---|---|---|---|
| R1 | `is_prot_yes` = side yes and series ends `PROT`; `p_leg` = min(mid_now, first-wave mid, mid_now + sharp_move if ≤ −3c), in integer cents | `p_leg` < 96 → **SWAP** to another player's 96c+ *PROT, or a game line or tail-total NO at a similar price; never a tighter rung on the same player | CLA-740 F1; needs Blaine's yes |
| R2 | Series starts `KXNCAAMB`/`KXNCAAB` | Remove (standing order) | Existing |
| P1 | `quote_age` = now − time of the Kalshi GET book read used for this leg's ask | > 30 min → re-read the book before computing the posted multiple | **New**, shadow (fill-side) |
| L1 | Injury feed age = now − last successful pull | > 10 min → re-pull before placement | CLA-765 |
| L2 | Teammate Out first seen < 20 min ago | Hold that leg 20 min | CLA-765 |
| L3 | Live minute = now − start, if started | 0–20 and (*PROT YES or alt-spread NO) → block | CLA-765 / this pass §5.1 |
| F4 | Scoreboard state ≠ pre, or start ≤ now | Block, unless Blaine requested a live ticket in this session | CLA-740 |
| SH | `sharp_move` = change in the de-vigged sharp consensus (Pinnacle/Circa/BookMaker where present) toward our side over the last 60 min, cents. Age = time since the price **last changed** between polls, not the API `last_update` (that is the poll stamp) | ≤ −3c → reprice down (never up); no sharp input → label `NO_SHARP_INPUT` | **New** spec; label only |
| R7 | Spread = ask − bid (cents) | ≥ 5 → remove | CLA-740 |
| S1 | `slate_share` = tickets in slate carrying the contract (incl. candidate) ÷ tickets in slate | NO leg, ask < 95c, share > 0.20 → label `S1_SWAP_SHADOW`; preferred swap = unshared NO or tail-total NO | Shadow |
| F2′ | Posted = 1/Π ask | Posted > **1.0** × target → trim legs (weakest-calibrated class first) | **New** (CLA-740 used 2.0x); product decision for Blaine |
| FH | `r_hat` = exp(0.839 − 0.398 ln posted + 0.184 ln legs); `fill_hat` = r_hat × posted | Show on the receipt before the RFQ; `r_hat` < 0.50 → label `EXPECT_SHORT_FILL` | **New** |
| R4 | Realized fill / posted | < 0.50 → re-quote at most twice with fewer legs; at ≥ 250x expect a single competitive maker | CLA-740 + §4 |
| DP | Maker quotes on the RFQ; best/second payout | < 6 quotes or best/second > 1.15 → label `RFQ_THIN` | **New**, shadow |
| R5 | Max Jaccard to earlier wave tickets | > 0.50 → rebuild from a different pool slice | CLA-740 |
| W3 | Two YES series on the same player-game in one ticket | Keep the safest one; swap the other to a different player | CLA-765 |

### 7.3 Odds API 5M feed integration (cost and mapping)

- **Poll plan.** Poll at 5-minute cadence, only for events starting within 6 h and only on the core 6 sports (NCAAB is still polled for research but never placed). CLA-765 §9.5 costs this at about 4% of the 5M plan. Freshness is judged by price change between consecutive polls (the CLA-182 trap: `last_update` is the poll stamp).
- **Mapping.**
  - Game lines and tail totals map directly: Kalshi spread/total ↔ sharp spread/total, with the alt line probability from the sharp main line and a Normal or Skellam tail.
  - *PROT floors need a player-prop sharp line, which is not on disk today.
  - Until that mapping exists, SH is a label on *PROT legs and an active reprice only on game-line and tail-total legs. Those are exactly the boosters and swap targets.
- **Boosting.** No live signal may *raise* a leg's probability above the mid. Price memory, steam and staleness can only lower `p_leg` or force a swap. That is the asymmetry CLA-645, CLA-725 and CLA-765 all support.

### 7.4 Pseudocode (the prototype implements this)

```
for each ticket in wave (placement second, now):
    for leg in ticket.legs:
        p = mid_now(leg)                          # integer cents
        p = min(p, first_wave_mid(leg))           # price memory (CLA-765 L4)
        if sharp_move(leg) <= -3: p = min(p, mid_now(leg) + sharp_move(leg)); label STEAM_AGAINST
        if sharp_move(leg) is None: label NO_SHARP_INPUT
        if ncaab(leg): action R2
        if now - quote_ts(leg) > 30 min: action P1_REREAD_BOOK
        if inj_feed_age > 10 min: action L1;  if teammate_out_age < 20 min: action L2
        if started(leg): action F4; if live_min < 20 and (prot_yes(leg) or alt_spread_no(leg)): action L3
        if prot_yes(leg) and p < 96: action R1_SWAP (other player 96c+ / game line / tail-total NO)
        if spread(leg) >= 5: action R7
        if leg.side == no and ask < 95 and slate_share(leg) > 0.20: label S1_SWAP_SHADOW
    posted = 1 / prod(ask); r_hat = exp(0.839 - 0.398 ln posted + 0.184 ln n)
    if posted > 1.0 * target: action F2' (trim)
    if r_hat < 0.50: label EXPECT_SHORT_FILL
    if max_jaccard(ticket, wave) > 0.50: action R5;  if same-player YES stack: action W3
    after RFQ: log n_quotes, best_x, best/second; label RFQ_THIN if < 6 or > 1.15
    verdict = BLOCK (F4/L3) | REBUILD (R1/R2/R7/L1/L2/P1/ticket actions) | OK
```

### 7.5 Shadow output schema (one row per ticket; leg rows nested)

File: `research/claude_architect/reports/CLA-772_scripts/shadow_<slate_date>.jsonl`.

```json
{"schema":"cla772.live_fill_gate.v1","slate_date":"2026-12-29","ticket":"D29_PROT_250X","wave":"D29",
 "ts_eval":1798000000,"posted_mult":262.4,"target_mult":250,"r_hat":0.53,"fill_hat":139.1,
 "p_ticket_mid_mem":0.0041,"jaccard_max":0.31,
 "rfq_depth":{"n_quotes":7,"best_x":233,"best_over_second":1.93},
 "ticket_actions":["RFQ_THIN_SHADOW"],"verdict":"OK",
 "rows":[{"leg":"KXNBAPTSPROT-...:yes","p_leg_c":97,"actions":[],"labels":["NO_SHARP_INPUT"],"live_min":null},
         {"leg":"KXNHLTOTAL-...:no","p_leg_c":91,"actions":[],"labels":[],"live_min":null}],
 "r_realized":null,"outcome":null,"graded_at":null}
```

`r_realized` is filled from the receipt after the fill. `outcome` and `graded_at` are filled once, after settlement, by the preregistered grader only.

---

## 8. Promotion criteria (nothing binds until Blaine says yes)

1. **Preregister.** Commit (by an authorized session, not this worker) the threshold table in §7.2, the f2 coefficients and the class-gap program before the first shadow slate. Count every variant in the multiple-testing ledger.
2. **Shadow for at least 14 slates.** Grade each slate once. Keep the review's Jan 15 – Feb 25, 2027 window untouched.
3. **FH fill model.**
   - Forward RMSE of log r beats posted-only and a constant on at least 60 new tickets.
   - Refit monthly on settled-before data only.
   - Once it does, `fill_hat` goes on receipts as information. No accuracy promotion is needed, because it changes no leg.
4. **F2′ (1.0x ceiling).** This is a payout-versus-hit-rate choice. Show Blaine the §3.3 table refreshed with forward fills; he decides. Research supports it only if forward k ≤ 1.0 tickets show r at least 1.3x that of k > 1.5 tickets at a matched target.
5. **P1 staleness.** Forward tickets with median leg quote age > 90 min must show an f2 residual factor ≤ 0.85 with t ≤ −3.0 (or re-reads must cut posted-vs-fill misses by 20%). Otherwise keep it as hygiene with no claimed effect.
6. **S1 swap.** Forward contrast (shared minus unshared NO, contract-first, game-clustered) ≤ −4 pp with t ≤ −3.0 on at least 150 shared contracts, *and* at least 70% of S1 legs have an unshared NO or tail-total NO swap at ±2c in the same pool.
7. **R1 / L3.** These follow CLA-740 criterion 3 and CLA-765 L3. A forward *PROT YES under-96c gap ≤ −3 pp with t ≤ −3.0 is required; R1 also needs a swap available on ≥ 80% of flags. L3 needs ≥ 100 live 0–20 *PROT contracts before any change from shadow.
8. **DP depth.** Descriptive only until 60 RFQs with quote logs exist. Then test whether `RFQ_THIN` tickets have lower r at fixed `r_hat`.
9. **Dabble (exactly 16 legs).**
   - Dabble pricing has no maker discount, so FH, F2′ and DP do not apply.
   - Leg checks R1/R2/R7/L1–L3/S1 apply as written: no NCAAB, exactly 16 legs, NHL slips after goalie and injury reports.
   - At a 0.90 mid per leg, a slip hits 18.5% of the time (0.9^16).
   - Each shared-NO leg kept at its train gap (−4.2 pp) multiplies that by about 0.953. Four such legs bring it to 15.3%, so the S1 swap matters as much on Dabble.
   - Promotion needs the CLA-088/111 graded Dabble table to show the same contrast. No Dabble settlement was in scope here.

---

## 9. Multiple-testing ledger and limits

**Ledger.** `CLA-772_scripts/multiple_testing_ledger.jsonl` has 25 look families (about 120 cells). A 25-look Bonferroni at two-sided α 0.05 needs |z| ≥ 3.1.
- Nothing new clears it as an **accuracy** finding.
- The unshared-NO train cell (t 3.02) is a restatement of the CLA-740 residual, not a new rule.
- The leg-count term in the fill model is the one structural finding. It is validated by out-of-sample RMSE, not by a z.

**Limits (Maya).**
- **Fill sample.** There are 241 tickets and only 69 test tickets, and fill is a maker decision that can change overnight. Refit before trusting coefficients beyond two weeks.
- **In-play coverage.** 41 tickets had an in-play leg, spread over 8 slates. The "no phase effect on fills" result has low power.
- **Lead clock.** `l765.lead` is null for 2,310 of 10,953 legs. Where it exists it comes from the tracker or placer start times; CLA-649's 3 h fallback trap may misplace a few legs between buckets.
- **RFQ depth** is one day and 15 tickets.
- **The *PROT class has no steam or age path**, so every live statement about *PROT is about clock and price only.
- **The ticket walk-forward is expected-win arithmetic.** The test window has 1 observed held win (CLA-740), so no observed-win comparison is possible.
- **Not verified:** that a sharp-book player-prop line exists for *PROT floors in the Odds API plan (the repo notes say not on disk), and swap-leg availability at each historical placement second.

---

## 10. Reproduction

Every number above comes from the programs in `CLA-772_scripts/README.md`, run on the input files as they stood on disk at 10:06–10:20 AM PT, Dec 28:
- `tk740.jsonl`: 264 rows
- `l765.jsonl`: 10,953 rows
- the 15 Dec 26 receipts with `rfq_attempts`

Outputs: `tkj772.jsonl`, `q1`–`q8`, the unexecuted prototype `cla772_live_fill_gate.py`, and the ledger.
