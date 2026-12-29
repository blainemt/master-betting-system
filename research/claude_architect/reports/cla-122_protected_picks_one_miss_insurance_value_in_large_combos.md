# CLA-122 — Protected Picks One-Miss Insurance Value in Large Combos

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research, spec and prototype only. No database opened, no production file edited, no order or RFQ sent, no git state changed.

## Executive summary

1. **The one-miss collection cannot hold a large combo.** `KXMVECROSSCATEGORY-1MISS-R` was recorded on Dec 9 with 1 allowed miss and **3 to 8 legs**; production places only into the standard collection. No quote or fill on the one-miss collection exists in any file I could read, so its real multiplier is unmeasured.
2. **With 90%+ legs it is a 1.01x–1.23x product.** Fair one-miss multiple for 8 legs at 90% is 1.23x (survival 81%) against 2.32x standard (survival 43%). A 250x one-miss ticket inside the 8-leg cap needs legs near 36% each, which contradicts the hit-probability priority.
3. **Same legs: the insurance softens leg mispricing.** In 223 walk-forward 8-leg replays (13 slates, legs hitting 1.7 points under their asks), $10 at ask-fair prices returned $8.79 standard and $9.43 one-miss.
4. **Same payout: the insurance makes it worse.** Buying back the payout needs 1.4 to 4 times as many legs (1.7 times at 10x), each carrying the same ask overcharge. Replays at about 1.3x: standard −3.8% (SE 2.1), one-miss −9.9% (SE 2.4). At about 3.4x: −11.2% (SE 15.0) against −37.3% (SE 12.4).
5. **Real tickets do not die by one leg.** Of 527 graded tickets, 10 had no miss, 39 exactly one, 49 exactly two; mean misses 5.4. Ask-implied "one miss or fewer" was calibrated (35.7 expected, 33 observed, 354 walk-forward tickets); "no miss" was overstated 2.5x (12.7 expected, 5 observed).
6. **What makes the protection valuable:** one isolated bad leg (it costs 8% instead of 22% on an 8-leg ticket), legs whose true rate is at or above the ask, one leg per player, tight books. Double-miss dependence is concentrated in same-player same-side pairs (2.4–2.6x expected) and NHL same-game NO pairs (1.5x); teammates, opponents and other games sit near 1.0x.
7. **Recommendation:** keep every large ticket in the standard collection with `*PROT` on all YES props. Run one-miss in shadow only (§9), and promote only after twin quotes show the maker charges 3% or less for the structure and the leg pool is within 0.5 points of its asks.

---

## 0. Labels, method and what was blocked

**[V]** verified in this session from files. **[K]** taken from an earlier repo report without recomputation. **[H]** hypothesis. **[U]** could not be verified.

- Every number marked [V] comes from single-line inline `jq` programs. I did not run Python: earlier sessions in this runner had it refused, and I did not retry. The prototype in `CLA-122_scripts/` is therefore **not executed**; its core formulas match the `jq` golden values listed in the README.
- Four `grep -o` calls with brace quantifiers were refused by the harness ("multiple operations"). I read the same files with `jq` instead.
- No web or API access, so collection parameters are as of the repo notes (Dec 9 and Dec 26), not live.
- Sources: `CLA-101_scripts/tickets.jsonl` (556 real Kalshi combo tickets, Sep 23 – Dec 25), `CLA-087_scripts/tracked.jsonl` (16,477 settled tracked leg-sides, NBA props and NHL points, Dec 3–25, last quote before the start), `research/discovery/gb145_rfq_experiments/`, `research/market_scout/sweep21_tennis_depth_2026-12-09.json`, `research/live_snipe/nov28_altparlay/mve_collection.json`, `scripts/place_combo.py`.
- Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Tickets with a women's college basketball leg were dropped (1 of 528). The tracked panel holds NBA and NHL only, so the replay evidence does not cover NFL, NCAAB, NCAAF or MLB.

---

## 1. What "one-miss Protected Picks" is, and is not

The repo uses "Protected Picks" for two different things. This brief is about the second; the standing rule is about the first.

| | `*PROT` leg series | `KXMVECROSSCATEGORY-1MISS-R` collection |
|---|---|---|
| What it is | A separate player-prop market per player and line (`KXNBAPTSPROT`, `KXNFLRECPROT`, …) | A separate combo collection where the ticket still pays if one leg misses |
| What it covers | One event: the player enters in the first half, never returns after halftime, and has not cleared the line (CLA-038 §2.1, verbatim rule) [K] | Any single leg miss |
| Leg count | Whatever the collection allows | `size_min` 3, `size_max` 8, `allowed_leg_misses` 1, opened Dec 4 (`sweep21_tennis_depth_2026-12-09.json`, key `combos.mve_collections_open_2026_12_09[3]`) [V for the Dec 9 record; U for today] |
| Standard collection, for contrast | `size_min` 2, `size_max` 0 (no cap), "only resolve to YES if every associated market resolves to YES. Scalar outcomes are multiplied (rounded down)" (`nov28_altparlay/mve_collection.json`) [V] | |
| Used by production | Yes. `PROTECTED_PICKS_YES_DEFAULT = True` (`scripts/place_combo.py:1109`) | No. `COLLECTION = "KXMVECROSSCATEGORY-R"` (`scripts/place_combo.py:126`), posted at `:2346` |
| Quoted in GB-145 | Base legs were `*PROT` | Not quoted. The script posts to `KXMVECROSSCATEGORY-R` (`rfq_experiment.py:22`) [V] |
| In fills and receipts | Many tickets | None [K: CLA-072, CLA-079, CLA-107] |

Other facts:

- On Dec 26 at 5:00 PM PT the open collections included `-1MISS-R` and a `-2MISS-R` variant, all listing the same 1,836 events (`all_sport_booster_universe.md:9`) [K]. That note calls the one-miss collection "i.e. Protected Picks"; the production code and CLA-038 use the name for `*PROT`. Blaine's Dec 26 32-pick ticket could not have been a one-miss ticket under an 8-leg cap.
- My repo-wide search for `1MISS|2MISS` returned many files. The three I opened matched only on team codes (`…DEC01MISSVT…`, Ole Miss). The rest look like the same false match; I did not open each one [partly V].
- **Not verified [U]:** today's `size_max`; whether the two-miss collection has a different cap; whether a one-miss ticket pays the same with zero or one miss; how a leg settled at a fair price (void, `*PROT` clause) counts toward the miss allowance; any maker's price.

**Reading used in this report.** "Protected Picks enabled on every Kalshi parlay" means `*PROT` on every YES player prop, which is what the placer enforces. The one-miss collection is evaluated as a separate, optional structure.

---

## 2. Survival and fair multiple as leg count grows

Independent legs with true hit probability `p_i`, `q_i = 1 − p_i`, `r_i = q_i / p_i`, `S = Σ r_i`, `E2 = (S² − Σ r_i²) / 2`.

```
P(no miss)            P0 = Π p_i                      fair standard multiple  M0 = 1 / P0
P(exactly one miss)   P1 = P0 · S
P(one miss or fewer)  W1 = P0 · (1 + S)               fair one-miss multiple  M1 = 1 / W1
P(two or fewer)       W2 = P0 · (1 + S + E2)          fair two-miss multiple  M2 = 1 / W2
fair ratio            M1 / M0 = 1 / (1 + S)
insurance value       IV = W1 − P0 = P0 · S           share of wins that used the miss = S / (1 + S)
lift from adding leg k to a one-miss ticket = 1 / (p_k + q_k / (1 + S_rest))
```

### 2.1 Equal-probability grid [V, computed]

| Leg p | Legs | P(no miss) | P(≤1 miss) | Standard fair multiple | One-miss fair multiple | One-miss ÷ standard |
|---|---|---|---|---|---|---|
| 0.90 | 3 | 0.729 | 0.972 | 1.37x | 1.029x | 0.750 |
| 0.90 | 4 | 0.656 | 0.948 | 1.52x | 1.055x | 0.692 |
| 0.90 | 6 | 0.531 | 0.886 | 1.88x | 1.129x | 0.600 |
| 0.90 | **8** | 0.430 | 0.813 | 2.32x | **1.230x** | 0.529 |
| 0.90 | 12 | 0.282 | 0.659 | 3.54x | 1.517x | 0.429 |
| 0.90 | 16 | 0.185 | 0.515 | 5.40x | 1.943x | 0.360 |
| 0.90 | 24 | 0.080 | 0.292 | 12.54x | 3.419x | 0.273 |
| 0.90 | 32 | 0.034 | 0.156 | 29.12x | 6.393x | 0.220 |
| 0.93 | 3 | 0.804 | 0.986 | 1.24x | 1.014x | 0.816 |
| 0.93 | 6 | 0.647 | 0.939 | 1.55x | 1.065x | 0.689 |
| 0.93 | **8** | 0.560 | 0.897 | 1.79x | **1.115x** | 0.624 |
| 0.93 | 16 | 0.313 | 0.690 | 3.19x | 1.449x | 0.454 |
| 0.93 | 32 | 0.098 | 0.334 | 10.20x | 2.992x | 0.293 |
| 0.95 | 3 | 0.857 | 0.993 | 1.17x | 1.007x | 0.864 |
| 0.95 | 6 | 0.735 | 0.967 | 1.36x | 1.034x | 0.760 |
| 0.95 | **8** | 0.663 | 0.943 | 1.51x | **1.061x** | 0.704 |
| 0.95 | 16 | 0.440 | 0.811 | 2.27x | 1.233x | 0.543 |
| 0.95 | 32 | 0.194 | 0.520 | 5.16x | 1.923x | 0.373 |
| 0.85 | 8 | 0.272 | 0.657 | 3.67x | 1.522x | 0.415 |
| 0.97 | 8 | 0.784 | 0.978 | 1.28x | 1.023x | 0.802 |

Rows with more than 8 legs are hypothetical under the Dec 9 cap. Two-miss at 0.90: 8 legs 0.962 (1.040x), 16 legs 0.789 (1.267x), 32 legs 0.367 (2.727x).

Reading, at 90% legs: the miss allowance roughly doubles survival at 8 legs (0.43 to 0.81) and multiplies it by 4.6 at 32 legs (0.034 to 0.156), and the fair payout falls by the same factor. In dollars, $10 on 8 legs at 90%: standard pays $23.23, one-miss pays $12.30.

### 2.2 Per-leg probability needed to reach a payout inside 8 legs [V, computed]

| Target multiple | Standard, 8 legs | One-miss, 8 legs | Two-miss, 8 legs |
|---|---|---|---|
| 1.5x | 0.951 | 0.853 | 0.745 |
| 2x | 0.917 | 0.799 | 0.679 |
| 5x | 0.818 | 0.670 | 0.538 |
| 10x | 0.750 | 0.594 | 0.462 |
| 50x | 0.613 | 0.457 | 0.334 |
| 100x | 0.562 | 0.410 | 0.293 |
| 250x | 0.501 | 0.356 | 0.247 |

An 8-leg one-miss ticket of legs at 85% or better cannot pay more than about 1.5x at fair value (1.52x at exactly 85%). At tickets priced 81¢–99¢, a maker margin or tick of 1–2¢ removes most of the payout.

### 2.3 The marginal leg is worth less on a one-miss ticket

A leg only costs the ticket when the allowance is already used. With `S_rest = 0.5`, a 95% leg lifts the fair payout by 1.7% instead of 5.3% (CLA-072 §6.2 [K], re-derived). Adding near-certain legs to a one-miss ticket buys almost nothing.

---

## 3. What the insurance is worth: three comparisons

Let asks be `a_i` and true rates `p_i = a_i − δ`. "EV ratio" is true win probability divided by priced win probability; 1.00 is fair. All values computed [V].

### 3.1 Same legs: the allowance dampens leg mispricing

Asks 0.92.

| Legs | δ = 1 pt: standard / one-miss | δ = 2 pts | δ = 6.5 pts |
|---|---|---|---|
| 4 | 0.957 / 0.991 | 0.916 / 0.981 | 0.746 / 0.929 |
| 8 | 0.916 / 0.968 | 0.839 / 0.934 | 0.556 / 0.773 |
| 16 | 0.840 / 0.907 | 0.704 / 0.817 | 0.310 / 0.481 |
| 32 | 0.705 / 0.776 | 0.495 / 0.596 | 0.096 / 0.163 |

Reason: on a standard ticket each leg's sensitivity is `1/p`; on a one-miss ticket it is `P(exactly one other miss) / W1`, which is about 0.46 against 1.11 for 8 legs at 90%.

### 3.2 Same payout: the allowance amplifies leg mispricing

To pay the same multiple, the one-miss ticket needs more legs. Asks 0.92, legs solved as real numbers.

| Target | Legs: standard / one-miss / two-miss | EV ratio, δ = 1.7 pts | EV ratio, δ = 6.5 pts | EV ratio, true 1 pt **above** ask |
|---|---|---|---|---|
| 1.25x | 2.7 / 10.4 / 19.4 | 0.951 / 0.916 / 0.887 | 0.822 / 0.677 / 0.562 | 1.029 / 1.048 / 1.061 |
| 2x | 8.3 / 20.6 / 33.1 | 0.856 / 0.783 / 0.730 | 0.544 / 0.355 / 0.245 | 1.094 / 1.142 / 1.178 |
| 5x | 19.3 / 36.4 / 52.3 | 0.698 / 0.598 / 0.531 | 0.243 / 0.119 / 0.067 | 1.232 / 1.331 / 1.407 |
| 10x | 27.6 / 47.2 / 64.8 | 0.597 / 0.493 / 0.426 | 0.132 / 0.056 / 0.028 | 1.348 / 1.485 / 1.592 |
| 250x | 66.2 / 92.7 / 115.5 | 0.291 / 0.215 / 0.170 | 0.008 / 0.002 / 0.001 | 2.046 / 2.397 / 2.694 |

δ = 1.7 points is the measured tracker gap (§5.1); 6.5 points is the placed `*PROT` YES gap (CLA-101 [K]; my walk-forward class offset was −5.1 points [V]).

**A miss allowance is leverage on leg calibration at a fixed payout.** It pays when legs beat their asks and costs when they trail them. The program's legs trail them.

### 3.3 One isolated bad leg: the case the allowance is built for

One leg priced 0.92 with a true rate of 0.72 (unpriced injury news, blowout benching, role change); the others exact.

| Legs | Standard EV ratio | One-miss EV ratio |
|---|---|---|
| 4 | 0.783 | 0.958 |
| 8 | 0.783 | 0.922 |

The allowance absorbs a single idiosyncratic error. It does not absorb a bias shared by every leg.

---

## 4. Evidence A — real tickets

527 graded tickets, Sep 23 – Dec 25, 66 slate dates, $1,292.15 staked. Graded legs are hits and misses; voids are dropped. [V]

### 4.1 Miss counts by ticket length

| Graded legs | Tickets | Mean legs | Mean misses | No miss | Exactly 1 | Exactly 2 | Staked | Face payout of no-miss tickets |
|---|---|---|---|---|---|---|---|---|
| 2–8 | 26 | 5.2 | 1.73 | 3 | 8 | 10 | $101.11 | $34.77 |
| 9–16 | 125 | 12.8 | 4.37 | 2 | 9 | 15 | $471.46 | $11.57 |
| 17–32 | 149 | 23.7 | 5.27 | 4 | 14 | 6 | $327.95 | $58.63 |
| 33+ | 227 | 49.3 | 6.44 | 1 | 8 | 18 | $391.62 | $96.44 |
| **All** | **527** | 31.2 | 5.39 | **10** | **39** | **49** | $1,292.15 | $201.41 |

A one-miss allowance would have rescued 39 tickets (7.4%); a two-miss allowance 88 (16.7%). 429 of 527 tickets (81%) had three or more misses.

"Face payout" is `contracts` on tickets with no graded miss; it ignores void scaling and cash-outs, so it is not the account P&L.

### 4.2 Forecast test: ask-implied survival, chronological walk-forward

Forecasts use only asks recorded at placement. Test set: tickets on the sixth slate date onward (Nov 1 on) with an ask on every graded leg: **354 tickets, 38 dates**. "Adjusted" adds a class offset (`*PROT` YES, other YES, NO) fitted on unique legs of earlier dates only, shrunk by 200 pseudo-legs.

| | No miss | ≤ 1 miss | ≤ 2 misses |
|---|---|---|---|
| Observed tickets | 5 | 33 | 73 |
| Expected, raw asks | 12.67 | 35.72 | 70.95 |
| Expected, adjusted | 12.30 | 34.37 | 68.66 |
| Brier, raw asks | 0.0152 | 0.0456 | 0.0966 |
| Brier, adjusted | 0.0164 | 0.0474 | 0.0974 |
| Brier, constant base rate (in-sample) | 0.0139 | 0.0845 | 0.1637 |

By length (observed against raw expected, for no miss / ≤1 / ≤2): 2–8 legs (15 tickets) 2, 8, 13 against 5.68, 9.53, 11.89; 9–16 (51) 1, 7, 18 against 3.00, 9.05, 16.82; 17–32 (101) 2, 13, 19 against 2.33, 9.04, 20.46; 33+ (187) 0, 5, 23 against 1.66, 8.11, 21.78.

- The "one miss or fewer" and "two or fewer" forecasts are calibrated in aggregate and beat a constant forecast by a wide margin. Most of that skill is ticket length.
- The "no miss" forecast is 2.5x too high and has no skill. That is the fragility in §3.1.
- The class offset did not help. Last-date offsets: `*PROT` YES −5.1 points, other YES +0.1, NO −0.2 (7,691 unique placed legs).
- Tickets share legs within a slate (CLA-101 [K]), so the effective sample is closer to 38 dates than 354 tickets. The gap of 5 against 12.7 is suggestive, not established.

### 4.3 Counterfactual dollars at the ask-fair ratio

For the 381 tickets with a full ask record, scale each ticket's real filled payout by `1 / (1 + S_ask)` and pay it when the ticket had one miss or fewer. The real maker cut is kept.

| Graded legs | Tickets | Mean fair ratio | Staked | Standard face paid | One-miss counterfactual paid |
|---|---|---|---|---|---|
| 2–8 | 20 | 0.389 | $48.09 | $34.77 | $20.30 |
| 9–16 | 61 | 0.192 | $107.59 | $11.57 | $143.80 |
| 17–32 | 106 | 0.164 | $131.65 | $12.72 | $223.10 |
| 33+ | 194 | 0.141 | $289.46 | $0.00 | $69.11 |
| **All** | **381** | 0.169 | $576.78 | $59.06 | $456.32 |

- Only the first row was purchasable under an 8-leg cap, and there the one-miss version paid less ($20.30 against $34.77, 20 tickets).
- The other rows are not purchasable. A 250x standard ticket of this kind would be about a 35x–41x one-miss ticket.
- The $456 is heavy-tailed: four slate dates carry $3,475 of the $4,547 standard face value on all 39 one-miss tickets. Under ask-implied fair pricing both structures expect to return the stake, so 79% against 10% is one realisation; it is not evidence of an edge.

### 4.4 Which leg used the allowance

- 39 one-miss tickets, 23 dates, 34 distinct killing legs, $85.73 staked.
- Killing-leg class (tickets / distinct legs / mean ask): NBA YES standard 19 / 17 / 0.74; NHL NO 6 / 6 / 0.57; NBA YES `*PROT` 5 / 2 / 0.88; NBA NO 3 / 3 / 0.78; NCAAB 3 / 3; NFL 2 / 2; NCAAF 1 / 1.
- Among the 33 with a full ask record: the killer was the lowest-ask leg in 5 (15%) and in the bottom ask quartile in 14 (42%); mean rank 0.40 (0 = lowest ask). On tickets with two or more misses, 42% of misses came from the bottom ask quartile (811 of 1,937).
- So the allowance is usually spent on a weaker leg, but in 58% of cases the single miss came from outside the weakest quarter. Removing the weakest leg is not a substitute for the allowance, and the allowance is not a substitute for removing it.

---

## 5. Evidence B — walk-forward replays on tracked legs

Design (all [V]):

- Pool: `tracked.jsonl`, last quote before the start, 19 slates. Test slates are the 6th onward: **13 slates, Dec 8–25**.
- Calibrated probability: `p̂ = clip(ask + off[side, band]; 0.50; 0.995)`, with `off = Σ(y − ask) / (n + 200)` over earlier slates only. Bands: below 0.85, 0.85–0.90, 0.90–0.93, 0.93–0.96, 0.96 and up.
- Candidates: ask 0.85–0.97. One leg per player per game (highest `p̂`), ranked by `p̂`, cut into consecutive tickets of k legs ("one per player"). Two controls: one leg per game ("one per game") and all legs from one game ("same game").
- Pricing: both structures at the ask-implied fair multiple with no maker margin. Return = payout ÷ stake − 1; SE clustered by slate.

### 5.1 Leg-level calibration of the pool (1,836 legs, 13 slates)

| Cut | n | Mean ask | Hit rate | Hit − ask | Brier (ask) | Brier (`p̂`) |
|---|---|---|---|---|---|---|
| All | 1,836 | 0.9285 | 0.9112 | −1.73 pts | 0.0806 | 0.0804 |
| NBA props | 1,194 | 0.9431 | 0.9188 | −2.44 pts | 0.0741 | 0.0739 |
| NHL points | 642 | 0.9012 | 0.8972 | −0.40 pts | 0.0926 | 0.0925 |
| Spread ≤ 1¢ | 796 | 0.9228 | 0.9158 | −0.70 pts | 0.0764 | 0.0765 |
| Spread 2–3¢ | 727 | 0.9337 | 0.9202 | −1.35 pts | 0.0739 | 0.0735 |
| Spread > 3¢ | 313 | 0.9308 | 0.8786 | **−5.22 pts** | 0.1068 | 0.1063 |
| Production `cal_p` < ask − 3 pts | 15 | 0.9473 | 0.3333 | −61.4 pts | 0.5998 | 0.5805 |
| `cal_p` within 3 pts below ask | 1,284 | 0.9412 | 0.9260 | −1.51 pts | 0.0682 | 0.0681 |
| `cal_p` at or above ask | 537 | 0.8976 | 0.8920 | about −0.6 pts | — | — |
| NO, 0.93–0.96 | 529 | 0.9412 | 0.9244 | −1.68 pts | 0.0704 | 0.0703 |
| NO, 0.96–0.97 | 350 | 0.9659 | 0.9457 | −2.01 pts | 0.0514 | 0.0514 |
| YES, 0.93–0.96 | 221 | 0.9409 | 0.9231 | −1.78 pts | 0.0711 | 0.0710 |
| YES, 0.96–0.97 | 67 | 0.9660 | 0.8955 | −7.04 pts | 0.0982 | 0.0949 |

Mean `p̂` 0.9148; hit minus `p̂` −0.36 points (slate-clustered SE 0.58). Brier of production `cal_p` 0.0795. The `cal_p` at-or-above row combines two cells (535 and 2 legs); its Brier was not recomputed for the combined cell. The 15-leg `cal_p` cell is tiny and should be treated as a flag to investigate.

### 5.2 Ticket-level results, one leg per player

| Legs | Tickets | No miss: obs / exp(`p̂`) / exp(ask) | ≤1 miss: obs / exp(`p̂`) / exp(ask) | Fair multiple: std / one-miss | Return std (SE) | Return one-miss (SE) |
|---|---|---|---|---|---|---|
| 3 | 607 | 467 / 466.7 / 488.5 | 589 / 593.6 / 596.6 | 1.26x / 1.02x | −3.8% (2.1) | −1.3% (0.6) |
| 4 | 453 | 319 / 320.1 / 340.5 | 430 / 434.5 / 438.7 | 1.36x / 1.03x | −5.4% (3.0) | −2.0% (0.7) |
| 5 | 362 | 232 / 235.1 / 254.1 | 340 / 339.0 / 344.3 | 1.47x / 1.05x | −7.1% (3.3) | −1.3% (1.1) |
| 6 | 298 | 178 / 178.6 / 196.3 | 271 / 271.9 / 277.9 | 1.58x / 1.08x | −6.7% (4.7) | −2.5% (1.3) |
| **8** | 223 | 110 / 113.4 / 129.0 | 187 / 191.0 / 198.3 | 1.86x / 1.14x | −12.1% (6.5) | −5.7% (1.7) |
| 12 | 145 | 54 / 54.2 / 66.1 | 104 / 107.5 / 116.0 | 2.55x / 1.29x | −6.9% (11.8) | −9.9% (2.4) |
| 16 | 108 | 29 / 29.6 / 38.8 | 66 / 67.4 / 76.2 | 3.63x / 1.53x | −11.2% (15.0) | −11.3% (5.2) |
| 24 | 69 | 11 / 10.6 / 16.2 | 28 / 30.0 / 37.9 | 7.17x / 2.25x | +16.7% (48.5) | −20.6% (9.0) |
| 32 | 49 | 3 / 4.4 / 7.9 | 15 / 14.8 / 21.2 | 12.32x / 3.21x | −52.1% (26.0) | −37.3% (12.4) |

Rows of 12 legs and more are outside the Dec 9 cap. The rows reuse the same legs at different lengths, so they are not independent tests.

- **Independence plus a walk-forward calibrated leg probability predicts both counts well** at every length (8 legs: 110 against 113.4, 187 against 191.0; 32 legs: 3 against 4.4, 15 against 14.8).
- **Raw asks overstate "no miss" by 17% at 8 legs and 2.6x at 32 legs**; they overstate "one miss or fewer" by 6% at 8 legs and 41% at 32.
- Brier of the `p̂` forecast against a constant: 8 legs, ≤1 miss 0.1301 against 0.1354; 16 legs 0.2294 against 0.2377; 3 legs 0.0282 against 0.0288. Ticket-level skill is small because every ticket is built from similar legs.
- Same legs, 3 to 8: one-miss lost less at every length. No single row's difference is significant (8 legs: +6.4 points, SE 6.0).
- Dollars at 8 legs: $10 standard returned $8.79 on average and survived 49% of the time; $10 one-miss returned $9.43 and survived 84%, for a best case of about $11.40.

Controls: one leg per game, 8 legs, 13 tickets: no miss 8 (8.1 expected), ≤1 miss 13 (12.0 expected), leg ask 0.957, hit 0.952. Same game, 8 legs, 151 tickets: 80 (80.6 expected) and 135 (132.4 expected). Same game, 12 legs, 102 tickets: 34 (39.7) and 76 (78.0).

### 5.3 Equal-payout comparison from the same replays

| Payout class | Standard | One-miss |
|---|---|---|
| about 1.3x | 3 legs, 1.26x: −3.8% (2.1) | 12 legs, 1.29x: −9.9% (2.4) |
| about 1.5x | 5 legs, 1.47x: −7.1% (3.3) | 16 legs, 1.53x: −11.3% (5.2) |
| about 2.4x | 12 legs, 2.55x: −6.9% (11.8) | 24 legs, 2.25x: −20.6% (9.0) |
| about 3.4x | 16 legs, 3.63x: −11.2% (15.0) | 32 legs, 3.21x: −37.3% (12.4) |

The one-miss ticket was worse in all four classes. Theory for the first row with ask 0.93 and true 0.913 gives −5.4% and −9.7%; observed −3.8% and −9.9%. Only the first row is a clear separation; the others carry wide errors on the standard side.

---

## 6. Evidence C — do misses come in pairs?

5,876 tracked legs with ask 0.85–0.97, one per player and stat (highest ask). Expected double misses use the miss rate of each leg's sport, side and ask-band cell (in-sample, descriptive). "Lift" = observed ÷ expected double-miss pairs. [V]

| Relationship | Sides | Pairs | Double misses: observed / expected | Lift |
|---|---|---|---|---|
| NBA, same player, different stat | YES + YES | 435 | 9 / 3.4 | **2.62** |
| | NO + NO | 3,649 | 70 / 29.1 | **2.40** |
| | YES + NO | 2,014 | 8 / 16.2 | **0.49** |
| NBA teammates | YES + YES | 2,329 | 16 / 18.1 | 0.88 |
| | NO + NO | 28,026 | 246 / 228.9 | 1.07 |
| | YES + NO | 15,825 | 146 / 126.5 | 1.15 |
| NBA opponents, same game | YES + YES | 2,838 | 22 / 22.0 | 1.00 |
| | NO + NO | 31,306 | 212 / 256.0 | 0.83 |
| | YES + NO | 18,927 | 136 / 151.0 | 0.90 |
| NBA, different games, same slate | NO + NO | 514,171 | 4,041 / 4,229.5 | 0.96 |
| NHL, same game | NO + NO | 5,602 | 99 / 67.2 | **1.47** |
| NHL, different games | NO + NO | 46,224 | 528 / 557.7 | 0.95 |
| NBA with NHL | NO + NO | 214,681 | 2,146 / 2,135.5 | 1.00 |

No standard errors were computed for these lifts. Team membership uses the first three letters of the Kalshi player code, which is exact for NBA.

**How much this moves a one-miss ticket.** Swapping two independent legs for one pair with double-miss probability `c` changes survival by `(c − q₁q₂) · (R1 − R0)`, where `R0` and `R1` are the chances that the rest of the ticket has zero and exactly one miss.

- When `S_rest < 1` (always true for 8 or fewer legs at 88% or better), `R1 < R0`: clustered misses hurt, spread misses help.
- When `S_rest > 1` (long tickets, weaker legs), the sign flips and clustering helps, as on a standard parlay.
- Size, 8 legs at 0.92: independent survival 0.8702; with one pair at lift 2.5 it is 0.8675 (−0.3%); with one pair at lift 0.49 it is 0.8712 (+0.1%). On the standard ticket the same pairs move survival from 0.5132 to 0.5190 and 0.5112.

Dependence between different players is too small to matter. The GB-145 same-game surcharge of about 5.7% on the standard collection (CLA-076 [K]) is far larger than any survival gain from a hedged pair, so the hedge is not worth buying.

---

## 7. How to choose legs so the allowance is worth most

Rules for any ticket placed into the one-miss collection. Thresholds come from §4–§6.

| # | Rule | Threshold | Evidence |
|---|---|---|---|
| L1 | Use the walk-forward calibrated `p̂` for all ticket maths, never the raw ask | `off[side, band]`, 200 pseudo-legs | §5.2: raw asks overstate no-miss by 17% at 8 legs |
| L2 | Tight books only | spread ≤ 3¢ | §5.1: wider books ran 5.2 points under ask (n = 313) |
| L3 | Reject a leg the production model marks well below the ask | `cal_p < ask − 0.03` | §5.1: 5 of 15 hit; provisional |
| L4 | One leg per player | no second stat on the same player | §6: lift 2.4–2.6 same side; the 0.49 hedge is not worth its surcharge |
| L5 | One NHL skater NO leg per game | — | §6: lift 1.47 |
| L6 | Prefer one leg per game | at most 2 per game | §6: teammates and opponents are near 1.0, but same-game legs carry a maker surcharge [K] |
| L7 | Do not lengthen a ticket to recover the payout | fix the leg set first, then accept the lower multiple | §3.2, §5.3 |
| L8 | Accept a leg class only where it is within 0.5 points of its ask over 1,000+ legs and 15+ dates | hit − ask ≥ −0.5 pts, clustered SE ≤ 1 pt | §3.2: the allowance is leverage on calibration |
| L9 | Exposure cap reached on a safer rung: switch to a different player | never the tighter rung of the same player | CLA-101 [K]: tighter rung 73.9% against 92.1%, and it never survived a safer-rung miss, so it is a guaranteed double miss |
| L10 | `*PROT` stays on every YES player prop | — | standing rule; note it fails L8 today (−5 to −6.5 points) |

Where the allowance earns the most per dollar of payout given up:

1. **One opaque risk per ticket.** A single leg with idiosyncratic, hard-to-model miss risk (second-half injury, blowout benching, foul trouble, none of which `*PROT` covers) among well-calibrated legs: §3.3.
2. **Legs at or above their asks.** Only then does the equal-payout comparison favour the allowance. On Dec 8–25 the closest class was NHL points legs (−0.4 points, n = 642) and books 1¢ wide (−0.7 points, n = 796). No class was above its ask.
3. **Different players, different games.** This keeps the measured independence that makes the `p̂` forecast accurate.

Where it earns least: every leg sharing the same bias (the `*PROT` YES pool at current asks), two legs on one player, wide books, and any ticket lengthened to reach a payout rung.

---

## 8. Decision for large combos

| Goal | Structure | Why |
|---|---|---|
| 100x / 250x / 500x / 1000x rungs | **Standard collection, `*PROT` on YES props** | One-miss cannot hold the legs (cap 8 [U today]); if it could, a 250x leg set would pay about 35x–41x (§4.3), and rebuilding 250x needs about 40% more legs with worse expected value at current leg calibration (§3.2) |
| De-risk a fixed 3–8 leg set | One-miss, **shadow only** for now | Better than standard on the same legs (§5.2), still negative at ask-fair prices, and no maker price exists |
| Dabble slips | Unchanged: exactly 16 legs | Not a Kalshi collection. For scale, 16-leg replays had no miss in 29 of 108 and one miss or fewer in 66 of 108. Dabble's own payout table was not examined here |

What `*PROT` contributes to a large ticket, for contrast [K, CLA-102]: the clause paid on 2 of 255 placed player-games (0.8%), and on 0.33% of established-starter deep floors. A clause payment scales the payout by the pre-tip fair price; it does not forgive a stat miss. It is narrow per-leg cover, not a miss allowance.

---

## 9. Implementable spec

### 9.1 Feature definitions

| Field | Definition |
|---|---|
| `ask_i` | Side-specific ask at the snapshot (NO ask for NO legs) |
| `band_i` | 0: below 0.85; 1: 0.85–0.90; 2: 0.90–0.93; 3: 0.93–0.96; 4: 0.96 and up |
| `off[side, band]` | `Σ(y − ask) / (n + 200)` over unique settled legs of earlier slates only |
| `p_hat_i` | `clip(ask_i + off[side_i, band_i], 0.50, 0.995)` |
| `r_i`, `S`, `E2` | `(1 − p_hat_i) / p_hat_i`; `Σ r_i`; `(S² − Σ r_i²) / 2` |
| `P0`, `W1`, `W2` | `Π p_hat_i`; `P0·(1 + S)`; `P0·(1 + S + E2)` |
| `fair_ratio_1`, `fair_ratio_2` | `1 / (1 + S)`; `1 / (1 + S + E2)` |
| `iv_1` | `P0 · S` (survival points bought by the allowance) |
| `iv_share` | `S / (1 + S)` |
| `S_ask`, `W1_ask` | Same quantities with `ask_i` in place of `p_hat_i` |
| `ev_std`, `ev_1` | `P0 / Π ask_i`; `W1 / W1_ask` |
| `rho_quote` | Quoted one-miss multiple ÷ quoted standard multiple, same legs, same instant |
| `structure_edge_1` | `rho_quote · (1 + S) − 1`; positive means the allowance is priced below its calibrated value |
| `s_regime` | `"spread"` if `S − max r_i < 1`, else `"clump"` |
| Flags | `wide_spread` (> 3¢), `cal_p_below_ask_3`, `same_player`, `nhl_same_game_no_pair`, `n_out_of_range` (fewer than 3 or more than `size_max`) |
| Pair adjustment (optional) | For a flagged pair, `W1 += (lift − 1)·q_i·q_j·(R1 − R0)` with the rest of the ticket; exact for one pair |

### 9.2 Pseudocode

```
build_one_miss_shadow(ticket_legs, quotes, off, size_min=3, size_max=8):
    for leg in ticket_legs:
        leg.p_hat = clip(leg.ask + off[leg.side][band(leg.ask)], 0.50, 0.995)
        leg.flags = wide_spread, cal_p_below_ask_3
    row.std = survival(ticket_legs, k=0)          # P0, ev_std, fair multiple
    row.m1  = survival(ticket_legs, k=1)          # W1, ev_1, fair_ratio_1, iv_1, s_regime
    row.m2  = survival(ticket_legs, k=2)

    # the purchasable twin: best 3..8 leg subset under L2-L6
    pool = [l for l in ticket_legs if not l.flags]
    pool = one_per_player(pool); pool = cap_per_game(pool, 2); pool = one_nhl_no_per_game(pool)
    twin = top_k_by(pool, key=p_hat, k=min(size_max, len(pool)))
    if len(twin) >= size_min:
        row.twin = survival(twin, k=1) + legs + flags
    if quotes.one_miss and quotes.standard:      # filled only when an authorised job logged both
        row.rho_quote = quotes.one_miss.multiple / quotes.standard.multiple
        row.structure_edge_1 = row.rho_quote * (1 + row.m1.S) - 1
    return row

decide(row):                                      # advisory only until promotion
    if row.n_legs > size_max:           return "standard"        # one-miss cannot hold it
    if row.rho_quote is None:           return "shadow"
    if row.structure_edge_1 < 0.0:      return "standard"
    if row.ev_1 < 0.97:                 return "standard"        # leg pool too far under ask (L8)
    return "one_miss_candidate"
```

Prototype: `research/claude_architect/reports/CLA-122_scripts/cla122_one_miss_shadow.py` (stdlib only, **not executed**; `--selftest` holds the golden values). Tested `jq` programs and golden values: `CLA-122_scripts/README.md`.

### 9.3 Shadow-output schema

Proposed path `data/derived/one_miss_shadow/one_miss_shadow.jsonl`, one row per placed or drafted Kalshi combo, written from the pre-bet snapshot, never from a database.

```json
{
  "schema": "one_miss_shadow.v1",
  "ts_utc": "2026-12-27T01:45:02Z",
  "ticket_tag": "D27A_250",
  "collection_placed": "KXMVECROSSCATEGORY-R",
  "n_legs": 32, "n_yes_prot": 21, "n_no": 11,
  "offsets_asof": "2026-12-26", "offsets_n_legs": 7691,
  "std": {"P0_ask": 0.0041, "P0_hat": 0.0019, "ev_std": 0.46, "quoted_multiple": 212.4},
  "m1":  {"S_ask": 3.10, "S_hat": 3.84, "W1_ask": 0.0168, "W1_hat": 0.0092, "ev_1": 0.55,
          "fair_ratio_1": 0.207, "iv_1": 0.0073, "s_regime": "clump"},
  "m2":  {"W2_hat": 0.0221, "fair_ratio_2": 0.086},
  "twin": {"n_legs": 8, "legs": ["KXNHLPTS-…:no", "…"], "P0_hat": 0.52, "W1_hat": 0.88,
           "fair_multiple_1": 1.14, "flags": [], "one_per_player": true, "max_legs_per_game": 1},
  "quotes": {"one_miss_multiple": null, "two_miss_multiple": null, "rho_quote": null,
             "structure_edge_1": null, "quote_gap_ms": null, "maker": null},
  "decision": "standard",
  "decision_reason": "n_legs > size_max",
  "grade": {"n_miss": null, "survived_std": null, "survived_1": null, "survived_2": null,
            "twin_n_miss": null, "killing_leg": null, "killing_leg_ask_rank": null}
}
```

The numbers in this example are illustrative, not measured. `grade` is filled after settlement. Every field above `grade` is frozen at write time.

### 9.4 Measurements still needed (for an API-authorised owner; none sent by this report)

1. **Collection parameters.** One public read of the collection list: `size_min`, `size_max`, `allowed_leg_misses`, `functional_description` for `-1MISS-R` and `-2MISS-R`, and the wording on scalar (fair-price) legs. Store with a text hash.
2. **Twin quotes.** The same 4, 6 and 8 legs quoted in `-R`, `-1MISS-R` and `-2MISS-R` within 5 seconds; 30 or more triplets over 5 or more dates; include `*PROT` YES legs, NO ceilings and game-level tails. Record `rho_quote · (1 + S_ask)`: 1.00 means the maker prices by independence from the asks. Research workers may not send RFQs (`research/freebuff_runs/HARNESS_CONTRACT.md` §2 [K]).
3. **One settled one-miss ticket with exactly one miss**, to confirm the payout is not reduced.

### 9.5 Promotion criteria

| Stage | Gate | Pass condition |
|---|---|---|
| 0. Shadow (now) | — | Schema rows written for every Kalshi combo; no behaviour change |
| 1. Parameters | §9.4 item 1 | Cap and settlement wording captured; `n_out_of_range` uses the live `size_max` |
| 2. Price | §9.4 item 2 | Median `rho_quote · (1 + S_ask)` ≥ 0.97 across 30+ triplets and 5+ dates, and the best maker quotes at least 80% of requests |
| 3. Legs | Walk-forward leg panel | For each admitted class: hit − ask ≥ −0.5 points with slate-clustered SE ≤ 1 point, n ≥ 1,000 legs, 15+ dates; Brier(`p̂`) ≤ Brier(ask) |
| 4. Paper | 100+ shadow twins, 15+ dates | Observed share with one miss or fewer within 1.5 SE of the `p̂` forecast; Brier of that forecast ≤ constant-rate Brier; return at quoted multiples ≥ −2% with a slate-clustered lower bound above −8%; no worse than the standard ticket of equal payout |
| 5. Live, small | Blaine's sign-off | $1.00–$2.50 per ticket, at most $10 per slate, review after 50 tickets |
| Kill | Any time | Two consecutive weeks with the one-miss survival rate more than 2 SE below forecast, or an admitted class at −2 points or worse against its ask, or a rule-text hash change |

Large tickets stay in the standard collection at every stage unless the live `size_max` changes and stages 2–4 pass at the larger size.

---

## 10. Standing rules check

- Scope is the six core sports; no soccer, tennis or UFC leg appears in any table.
- Every Kalshi parlay keeps Protected Picks on, and `*PROT` stays mandatory on every YES player prop (L10). Nothing here switches it off.
- Dabble slips stay at exactly 16 legs.
- Exposure cap reached on a safer ceiling rung: switch player, never tighten (L9).
- Leg hit probability and calibration rank above quote value: every gate in §9.5 is a calibration gate before a price gate matters.
- Stakes are in dollars. No bet, RFQ, daemon restart, commit or push was made.

---

## 11. Limitations and unverified items

- **No one-miss price exists.** All multipliers are fair values from asks or `p̂`. A maker margin of 2–3¢ would erase the payout of any 90%+ one-miss ticket of 8 legs or fewer.
- **Cap and payout rule are from a Dec 9 note.** If `size_max` has been raised, §2.1 and §3.2 still apply and §8 should be re-read with the new cap.
- **Tracked panel is one month, NBA props and NHL points only.** 13 test slates. NFL, NCAAB, NCAAF and MLB legs are untested here.
- **Real tickets share legs within a slate**, so ticket counts overstate the sample; the zero-miss shortfall (5 against 12.7) is not established at the slate level.
- **Counterfactual dollars are heavy-tailed** and not purchasable above 8 legs.
- **Double-miss lifts have no standard errors** and use in-sample cell miss rates.
- **`cal_p` rule L3 rests on 15 legs.**
- **Real-ticket asks** are the logged `side_ask`; CLA-101 notes that `*PROT` asks were not checked against a quote tape.
- **Prototype Python was not executed.**

---

## Appendix — files written

| File | Content |
|---|---|
| `CLA-122_scripts/ticket_miss.jsonl` | 527 rows: per-ticket graded legs, misses, stake, contracts, ask-implied `p0` and `S`, killing leg for one-miss tickets |
| `CLA-122_scripts/wf_tickets.jsonl` | 4,240 walk-forward replay tickets: policy, length, slate, misses, `p0h`/`Sh` (calibrated), `p0a`/`Sa` (ask) |
| `CLA-122_scripts/README.md` | The exact `jq` programs and golden values |
| `CLA-122_scripts/cla122_one_miss_shadow.py` | Prototype of §9.1–§9.3, not executed |
