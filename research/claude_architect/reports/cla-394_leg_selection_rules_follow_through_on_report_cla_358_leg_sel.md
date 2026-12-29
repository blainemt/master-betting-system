# CLA-394: Leg-selection rules, follow-through on CLA-358 (by sport)

Claude Architect, worker 3. Written Dec 27, 2026, about 9:05 to 9:35 PM PT. Research and specification only. No bets, no RFQs, no production edits, no database opened. Dec 27+ results stay sealed. Dec 27 data appear here only as pre-game quotes, fill receipts and pool snapshots.

Tags:

- **[R]**: I ran it in this session. The programs and golden values are in `CLA-394_scripts/README.md` (P1 to P10).
- **[C]**: cited from an earlier report and not re-run here.
- **[S]**: specification, not tested.

Python was refused in this runner, so every number comes from inline jq, and the prototype `CLA-394_scripts/cla394_rules.py` is unexecuted.

---

## 1. Verdict

CLA-358 left four open items:

- The 96c cliff for protected floors rested on six slates.
- The cause of the protected-floor shortfall was unresolved (a fair-price settlement convention, or a forecasting error).
- The "492x maker payout ceiling" was inferred from four receipts.
- The prototype had never been checked against the jq passes.

This follow-through tested all four against data outside CLA-358's window. Two of CLA-358's conclusions change.

1. **The protected-floor shortfall is not a protected-contract effect. It is a YES-floor regime that ran from Dec 16 to 26.**
   - On the same dates and in the same band (85–96c), NBA standard-series YES props under-hit as much as `*PROT` ones. Dec 21–26: standard −5.4 pp (92 legs, SE 3.8) against protected −4.9 pp (450 legs, SE 1.9) [R, P2].
   - Within the same 22 games, protected minus standard is **+0.4 pp (SE 5.2)** [R, P3].
   - NO ceilings in that band on the same dates were calibrated: +0.4 pp (450 legs, SE 1.5) [R, P2].
   - So the fair-price-settlement explanation CLA-358 left open is not needed.
2. **The 96c cliff does not replicate out of period.**
   - On Nov 8–Dec 15, NBA YES floors at 96c or higher went 45 of 48: 93.8% against a 96.9% ask, −3.2 pp, SE 3.4. That is 3 misses against 1.5 expected.
   - In the same period, YES floors at 85–96c were calibrated: +1.2, −0.3 and +2.6 pp by sub-band [R, P4].
   - The "100% at 96c+" record (86 of 86) belongs to the Dec 16–26 regime alone.
   - **A static 96c block would have removed 522 calibrated legs in November and early December.**
3. **Replacement rule: a walk-forward YES-floor regime gate.**
   - The gate is ON when YES floors at 85–96c on the previous 3 slates missed their asks by 2.5 pp or more (n ≥ 60). It uses only earlier slates.
   - Legs on ON dates: −3.3 pp (485 legs, SE 1.8, lneff −0.037). Legs on OFF dates: −0.9 pp (765 legs, SE 1.2, lneff −0.010) [R, P5].
   - Seven of nine parameter settings pick the same five ON dates [R, P6].
   - Its forward t is −1.8, so it is **not promotable**.
   - On data through Dec 26 the gate is **ON** for a Dec 28 build: −4.9 pp on 351 legs, SE 2.1 [R]. For the next slate it therefore gives the same answer as CLA-358's B6. It differs only once the regime ends.
4. **The 492x "payout ceiling" is a price grid plus a fee, and that makes over-long tickets pure waste.**
   - Every Dec 27 fill equals an integer number of $0.0001 ticks times (1 + 0.07 × (1 − P)) [R, P7].
   - "492x" is 19 ticks ($0.0019) plus the fee.
   - It was paid on four tickets whose fair price at the asks was 0.26 to 2.0 ticks. Those prices cannot be quoted at all.
   - 257 of 269 older receipts sit on the same grid [R].
   - Consequence: a ticket whose posted product is far above the price the maker will charge carries extra legs that add miss risk but no payout.
   - Counterfactual: trim the Dec 27 tickets to the posted product the maker actually priced (dropping 178 of 1,689 legs, the lowest mids first). Value at mid would rise from **$14.76 to $20.98** on $68.73 staked, and the 1000x tier from $0.74 to $3.22 [R]. This is valid **only if the maker keeps its price** on the shorter ticket, which needs an owner-authorized re-quote to test.
5. **The NBA game-line cap of 1 per game stands. The pair-type data argue against loosening it.**
   - Every main NBA pair type correlates positively: spread + total 0.19 (376 pairs), spread + team total 0.20, team total + team total 0.24, two rungs of one total ladder 0.49 [R, P8].
   - NHL spread + total is −0.14 (49 pairs), which supports NHL's cap of 2.
   - CLA-359's pooled "total + spread ≈ 0" most likely reflects pooling with NCAAB (−0.09 on 309 pairs here). I did not re-run CLA-359's sample. Either way it does not hold for NBA.
6. **Dabble: no change.**
   - On 31 graded 16-leg slips, the anchor predicted hits well: 10.94 against 10.90 expected [R, P9].
   - Only 3 of the 31 slips met CLA-358 §5.6 (12 or more legs at an anchor of 0.80 or higher). The other 28 averaged 0.9 such legs.
   - The rule is untested in practice rather than refuted.
7. **The prototype has two parity defects, both fixed in `cla394_rules.py` [R, static review]:**
   - Tie order on equal mids: jq kept the last, Python the first.
   - A missing bid crashed Python, while jq silently halved the mid.

**What changes if Blaine approves (nothing goes live without his yes):**

- (a) Replace CLA-358 B6 (static `*PROT` YES < 96c BLOCK) with the regime gate G1. It is ON now, so the Dec 28 behaviour is identical.
- (b) Add ticket rules T1 and T2: posted product no more than 1.25× the ladder target, and fair price at least 5 ticks.
- (c) Add a shadow trim-after-quote report on 250x and larger tickets.
- (d) Keep the game-line caps, and add the pair rule "never two rungs of one total ladder; NHL may pair spread with total".
- (e) Use the fee-aware value formula in the pre-bet audit.

None of these is a probability model change.

---

## 2. What was run and what was not

- **Ran [R]:**
  - Ten inline jq passes, P1 to P10.
  - Inputs: CLA-295's placed-leg panel (7,272 unique legs, Nov 8–Dec 26), the Dec 27 ticket receipts (23 tickets, no outcomes), the combo ledger (269 receipts with cost and contract counts), CLA-088's graded Dabble legs (74 slips), and the prewarm pool generated at 8:56 PM PT (GET-only snapshot).
- **Chronological discipline:**
  - Period A (Nov 8–Dec 15) is entirely before CLA-358 chose the 96c threshold on Dec 21–26, so it is a true out-of-period check of that threshold.
  - The regime gate uses strictly earlier slates for each date.
  - Dec 27 outcomes were not opened. The gate excludes Dec 27 until the holdout is released.
- **Not run:**
  - Python (refused).
  - Any RFQ or re-quote. The trim counterfactual needs one, and research workers may not send RFQs [C: GB-145].
  - MLB (out of season).
  - Ticket-level replay of the regime gate. Tickets on one slate share legs, so a slate-level leg panel is the honest unit here.
- **Information timing:** each placed leg's ask is its placement ask. The pool's mid and width come from the last pre-game quote at pool time. Fill fields are known at fill time, before any outcome.

---

## 3. Feature definitions (additions to CLA-358 §3)

| Name | Definition |
|---|---|
| `yes_floor` | YES on a player series: `prot_floor_yes` or `std_prop_yes`. Under the standing order only `prot_floor_yes` is live-eligible. Both enter the gate statistic. |
| `gate_window(d)` | The last K = 3 slates before build date d (and before 2026-12-27 while the holdout is sealed) that have graded NBA `yes_floor` legs with 0.85 ≤ ask < 0.96. |
| `gate_gap(d)` | Mean of (y − ask) over the legs in `gate_window(d)`. |
| `G1` | ON if the window has n ≥ 60 and `gate_gap` ≤ −0.025. While ON, a `prot_floor_yes` leg needs ask ≥ 0.96. While OFF, the standard mid ≥ 0.85 floor applies. |
| `tick` | $0.0001, the combo price grid. |
| `all_in(P)` | P × (1 + 0.07 × (1 − P)), the combo price plus fee per $1 of payout. `filled_mult` = 1 / all_in(P). |
| `posted` | Π (1/ask) over the ticket's legs. |
| `fair_ticks` | 10,000 / `posted`: the fair combo price at the asks, in ticks. |
| `quoted_ticks` | 10,000 / (`filled_mult` × 1.07): the maker's price in ticks, ignoring the (1 − P) term. That term is at most 0.13 tick at 50x. |
| `excess_nats` | ln(`posted`) − ln(`filled_mult` × 1.07): the multiplier carried but not paid. |
| `trim` | Drop legs in ascending mid order while ln(`posted`) stays ≥ ln(`filled_mult` × 1.07 / 0.80). The 0.80 is the Dec 27 fill-to-posted ratio at 50–100x. |
| `waste w` | ln(ask / q) / ln(1 / ask) [C: CLA-374], with q the realized hit rate of a leg set. |
| `pair rho` | Same-game residual correlation for a pair type: Σ r_i r_j over same-game pairs of that type, divided by (pairs × mean r²), with r = y − ask. Pair-level, not game-clustered. |

---

## 4. Evidence

### 4.1 Same dates, same band: protected and standard YES fail together [R, P1–P3]

NBA YES player props, Dec 16–26, ask 85–96c:

| Class | Legs | Games | Hit | Ask | Gap (SE) | Brier |
|---|---|---|---|---|---|---|
| `*PROT` YES | 450 | 36 | 85.3% | 90.2% | −4.9 (1.9) | 0.1277 |
| Standard YES | 278 | 47 | 87.8% | 89.8% | −2.1 (2.3) | 0.1071 |

By date, 85–96c, protected / standard:

| Date | `*PROT` n, gap | Standard n, gap |
|---|---|---|
| Dec 16 | — | 61, −3.5 |
| Dec 18 | — | 125, +1.1 |
| Dec 21 | 171, −5.2 | 11, −5.3 |
| Dec 23 | 121, −5.1 | 52, −6.4 |
| Dec 25 | 39, −5.3 | 15, −3.5 |
| Dec 26 | 110, −4.1 | 14, −4.1 |

- On the four dates where both series were placed, the standard YES legs ran −5.4 pp (92 legs, SE 3.8). The protected legs ran −4.9.
- In the 22 games that carried both, **protected minus standard = +0.4 pp (SE 5.2)**.
- Other classes on Dec 21–26, 85–96c:

| Class | Legs | Gap (SE) |
|---|---|---|
| NBA NO ceilings | 450 | +0.4 (1.5) |
| NBA game-line NO | 85 | +3.1 (3.5) |
| NHL NO ceilings | 166 | +1.5 (2.5) |
| NFL NO ceilings | 85 | +0.2 (0.8) |

- NFL protected floors were the worst cell at −13.0 pp (42 legs, 6 games, SE 9.8). That is consistent with CLA-358's "yardage floors carry the misses" note, but too small to read.

So the shortfall belongs to **YES floors on those dates**. It is not specific to the protected contract and not market-wide.

By stat (Dec 16–26, 85–96c):

| Stat | `*PROT` n, gap (SE) | Standard n, gap (SE) |
|---|---|---|
| PTS | 105, **−8.5 (4.2)** | 55, +1.5 (3.7) |
| AST | 72, −7.2 (4.7) | 37, −3.5 (6.1) |
| REB | 167, −3.4 (2.2) | 116, −1.5 (2.6) |
| 3PT | 81, −0.3 (3.5) | 60, −2.8 (4.3) |
| PRA | 25, −8.0 (7.9) | 10, −17.7 (12.6) |

Protected points floors are the one cell where protected and standard diverge (−8.5 against +1.5; difference about 10 pp, SE about 5.6, t about 1.8). This matches the earlier "Protected points under-hit" note [C: NBA micro-stat sub-index]. It becomes a shadow flag, not a rule.

### 4.2 The 96c cliff out of period [R, P4]

NBA YES player props by period and ask band:

| Band | A: Nov 8–Dec 15, n (gap, SE) | B: Dec 16–26, n (gap, SE) |
|---|---|---|
| 85–90 | 207 (+1.2, 2.0) | 306 (−2.2, 2.0) |
| 90–94 | 214 (−0.3, 2.0) | 323 (−4.8, 2.3) |
| 94–96 | 101 (**+2.6**, 1.6) | 99 (−5.4, 3.4) |
| **96+** | 48 (**−3.2**, 3.4): 3 misses vs 1.5 expected | 86 (+2.7, 0.5): 0 misses vs 2.3 expected |
| < 85 | 327 (+0.3, 2.8) | 251 (−5.6, 4.3) |

- In period A, all YES props were standard-series. In the 85–96c band, protected legs appear in this panel only from Dec 21.
- The cliff reverses in period A: 94–96c was the best band and 96c+ the worst.
- Neither period-A deviation is significant. The 96c+ sample is small (1.5 expected misses), so "96c+ is safe" rests on about 4 expected misses across both periods.
- What *is* stable: in period A, YES floors at 85–96c sat within ±3 pp of their ask (522 legs, all three sub-bands within 1.6 SE).
- **So a static 96c floor buys nothing in a calm regime and removes most YES-floor capacity.** In Dec 27-type pools, protected floors are 364 of 732 legs [C: CLA-358 §4.7].

### 4.3 Walk-forward regime gate [R, P5–P6]

Rule G1 (K = 3, n ≥ 60, gap ≤ −2.5 pp), evaluated on NBA YES floors 85–98.5c:

| Gate state | Band | Legs | Dates | Hit | Ask | Gap (SE) | lneff | Waste w |
|---|---|---|---|---|---|---|---|---|
| OFF | 85–96 | 765 | 20 | 89.3% | 90.2% | −0.9 (1.2) | −0.010 | 0.10 |
| **ON** | **85–96** | **485** | **5** | **86.8%** | **90.1%** | **−3.3 (1.8)** | **−0.037** | **0.36** |
| OFF | 96+ | 52 | 9 | 96.2% | 96.6% | −0.4 (2.7) | −0.004 | — |
| ON | 96+ | 59 | 4 | 100% | 97.0% | +3.0 (0.7) | +0.030 | — |

- **ON dates:** Dec 18, 22, 23, 25 and 26. Dec 21 is OFF because its trailing window (Dec 12, 16, 18) was only −1.1 pp, and Dec 21 itself ran −5.2. The gate is a lagging detector: it misses the first day of a regime.
- **Waste:** in the OFF state the 85–96c YES floors have a waste of 0.10. That matches the 85–94c tracked baseline of 0.02–0.13 [C: CLA-374] and sits under the 0.20 waste cap [C: CLA-381]. In the ON state the waste is 0.36, which breaks the cap. That is the economic reason to block them while ON.
- **Sensitivity (9 versions):**
  - K ∈ {2, 3, 5} with thresholds −2.0 or −2.5 pp, plus K = 2 at −3.0, all give the same split. (K = 2 at −3.0 drops Dec 22: ON 476 legs at −3.3, OFF 774 at −0.9.)
  - K = 3 at −3.0: ON Dec 18, 25, 26 at −2.1 (2.4); OFF −1.8 (1.1).
  - K = 5 at −3.0: ON Dec 22, 25, 26 at −4.2 (2.9); OFF −1.4 (1.1).
  - The default sits on a plateau. It is not a tuned peak.
- **Honest limit:** all five ON dates fall inside the one regime this panel contains. The gate has never been seen switching OFF after a regime ends, which is where it would earn back capacity. That needs the forward test in §9.
- **State for a Dec 28 build:** the window is Dec 23, 25 and 26 (Dec 27 is sealed). 351 legs, −4.9 pp, SE 2.1, so **ON**. YES floors need ask ≥ 0.96, the same as CLA-358 B6.

### 4.4 Combo prices sit on a $0.0001 grid with a 7%·P(1−P) fee [R, P7]

Each Dec 27 fill decomposed as filled = 1 / (k × 0.0001 × (1 + 0.07 × (1 − P))):

| Ticket(s) | Posted | Fair ticks | Quoted ticks k | Filled |
|---|---|---|---|---|
| `D27_PROT_A_1000X`, `PROT_B_1000X`, `PROT_C90_1000X`, `PROT_A_500X` | 5,007–38,301x | 0.26–2.00 | **19** | 491.9x |
| `D27_PROT_C90_500X` | 7,385x | 1.35 | 20 | 467.3x |
| `D27_NBA_YES90_500X`, `PROT_B_500X` | 1,787x, 3,001x | 5.6, 3.3 | 16 | 584.2x |
| `D27_NBA_NO90_500X` | 538x | 18.6 | 17 | 549.8x |
| `D27_NBA_YES90_1000X` | 6,167x | 1.62 | 9 | 1,038.5x |
| `D27_NBA_NO90_1000X` | 2,853x | 3.51 | 5 | 1,869.2x |
| `D27_PROT_A_100X` | 144x | 69.5 | 93 | 100.6x (0.0093 × 1.06935 = 0.009945 ✓) |
| `D27_PROT_A_50X` | 70x | 143 | 170 | 55.0x (0.0170 × 1.06881 = 0.018170 ✓) |

- All 23 fills fit the formula.
- The ten fills under 21 ticks are exact integers.
- The thirteen larger fills sit 0.01–0.2 tick below an integer under a flat 1.07 factor. The (1 − P) term closes that gap (checked by hand on the two rows shown).
- In the older ledger, 257 of 269 receipts have cost per contract on the same grid.

**Consequences for ladder rules:**

1. **Granularity:**

   | Ladder | Ticks | Change in multiplier per tick |
   |---|---|---|
   | 100x | 100 | 1% |
   | 500x | 20 | 5% |
   | 1000x | 10 | 10% |

   Fair prices under 1 tick (posted > 10,000x) cannot be quoted at all.
2. **Fee:** the fee costs about 6.5–7% of multiplier on every ticket, whatever its size. CLA-358's value-at-mid figures already include it (`filled_mult` is payout ÷ all-in).
3. **The "492x ceiling" is not a ceiling.** The ledger shows fills up to 2,000x (Oct 21, Oct 28 and Nov 27), and on Dec 27 the NO-heavy 1000x ticket filled at 1,869x.
   - What the four PROT tickets share is a maker price of 19 ticks on tickets whose fair price was 0.26–2 ticks. That is 10–73 times fair.
   - Whether 19 ticks is a maker floor, or the maker's own probability (with correlation priced in), cannot be told from receipts.
   - Either way, the legs past the paid price bought nothing.

### 4.5 Trim counterfactual [R, P7]

| Ladder | Tickets | Staked | Legs | Mean excess nats | Legs trimmed | Value at mid as placed | Value at mid trimmed |
|---|---|---|---|---|---|---|---|
| 50x | 3 | $8.47 | 123 | 0.15 | 0 | $3.61 | $3.61 |
| 100x | 5 | $15.42 | 273 | 0.20 | 2 | $5.44 | $5.66 |
| 250x | 5 | $15.24 | 348 | 0.65 | 21 | $3.23 | $4.80 |
| 500x | 5 | $14.88 | 443 | 1.49 | 55 | $1.74 | $3.70 |
| 1000x | 5 | $14.72 | 502 | 2.85 | 100 | $0.74 | $3.22 |
| **All** | 23 | **$68.73** | 1,689 | — | 178 | **$14.76** | **$20.98** |

- The NO-heavy NBA tickets need no trim at 100–500x: quoted ticks are within 10% of fair, and excess nats are −0.06 to −0.09.
- The protected-heavy 500x and 1000x tickets carry 1.6–4.3 nats of unpaid multiplier, which is 9–34 legs each.
- **Assumption:** the maker charges the same ticks for the trimmed ticket.
  - If the 19-tick price is a floor, the assumption holds.
  - If it is the maker's own probability, trimming the weakest legs raises that probability and the price falls. The gain then lands between $14.76 and $20.98.
  - Even in the full-gain case, trimmed value is about 31¢ per $1. The half-spread and the fee dominate, and trimming does not make these tickets positive.

### 4.6 Game-line pair types [R, P8]

| Sport · pair | Pairs | rho |
|---|---|---|
| NBA spread + total | 376 | +0.19 |
| NBA spread + team total | 278 | +0.20 |
| NBA spread + spread | 134 | +0.23 |
| NBA team total + team total | 141 | +0.24 |
| NBA team total + total | 216 | +0.10 |
| NBA total + total (nested rungs) | 157 | **+0.49** |
| NBA 1H spread + full spread | 40 | +0.28 |
| NBA 1H total + full total / spread / team total | 39–45 | −0.19 to −0.27 |
| NCAAB total + total | 158 | **+0.96** |
| NCAAB moneyline + spread | 35 | +0.38 |
| NCAAB spread + total | 309 | −0.09 |
| NHL spread + total | 49 | −0.14 |

- Pairs within one game share that game's outcome, so the effective sample is the number of games (roughly 40–90 for the NBA rows). The SE on each rho is roughly ±0.1.
- The NBA main pairs are all positive and agree with CLA-358's game-line icc of 0.14 [C].
- The first-half rows are noisy and inconsistent in sign. Treat them as zero.
- **Rule:** one game line per NBA, NFL and NCAAF game. NHL may take two only as spread + total. Never two rungs of one total ladder in any sport.

### 4.7 Dabble 16-leg slips [R, P9]

| Set | Slips | Mean misses | Expected misses (anchor) | Won | Expected wins |
|---|---|---|---|---|---|
| All 16-leg slips | 31 | 5.06 | 5.10 | 0 | 0.81 |
| Meet §5.6 (all ≥ 0.75, ≥ 12 at ≥ 0.80) | 3 | 1.67 | 1.53 | 0 | — |
| Fail §5.6 | 28 | 5.43 | 5.49 | 0 | — |

- The anchor is calibrated at the slip level too.
- Zero wins against 0.81 expected has probability of about 0.44, so the record is uninformative.
- Historical slips averaged about a 0.68 anchor, so P(all 16) ≈ 0.68^16 = 0.2%. At 0.80 it is 2.8%, and at 0.85 it is 7.4%.
- CLA-358 §5.6 stands. Its main effect would be composition (8–14 more legs at 0.80 or higher per slip), not calibration.

### 4.8 Dec 28 pool at 8:56 PM PT [R, P10]

- 43 legs: NBA 11, NCAAF 6, NFL 5, NHL 21.
- Only 1 protected floor: player props for Dec 28 were not yet listed. There is 1 NHL tail-total NO.
- **24 legs pass the strict rules (11 games). Their uncapped product is 4.17x.**
- `KXNHLTOTAL` now appears in `series_scanned`, so CLA-358 proposal (e) is at least partly in place. I did not check when it was added.
- This agrees with CLA-374's 3.15x on the 8:29 PM pool [C]. An evening-before build cannot support any ladder. The capacity gate (§5.5) must report "not reachable" until props list.

### 4.9 Prototype static review (CLA-358 `by_sport_rules.py` against README §8)

| # | Defect | Effect | Fix in `cla394_rules.py` |
|---|---|---|---|
| 1 | Equal-mid tie order: jq `max_by` keeps the last row, Python the first | Different rung or leg on ties, so builds can diverge | `candidate_sort_key`: (−mid, ask − mid, ticker) |
| 2 | Missing bid: Python `float(None)` crashes; jq treats null as 0, so mid = ask/2 | Crash, or a silent drop | `W_no_bid` BLOCK |
| 3 | jq marks `gl` as `lty != prot_yes_floor`, so NO ceilings would count as game lines | Parity holds only on ceiling-free pools, which Dec 27 was | Classify by ticker suffix in both |
| 4 | NCAAF all-legs cap: 2 in Python, 4 in jq | No effect while the game-line cap of 1 binds | Use 2 |
| 5 | The B9 ceiling mid floor of 0.90 exists only in Python | Parity only on ceiling-free pools | Add it to jq |

### 4.10 Multiple-testing ledger (this brief) [R]

| Look | Versions |
|---|---|
| Same-date class × band cells (P1, P2) | 6 + 21 |
| Per-date cells (P1) | 11 |
| Matched-game difference (P3) | 1 |
| Stat × class cells (P3) | 10 |
| Period × sport × band cells (P4) | 16 |
| Regime gate (P5 default + P6 grid) | 9 |
| Trim counterfactual | 1 |
| Pair-type cells (P8) | 18 |
| Dabble slip split | 1 |
| Pool eligibility | 1 |

**Promotions: 0.** The B6 threshold is now counted as failed out of period. The CLA-358 ledger counted it twice (0.94 and 0.96). Add one more look for the period-A check.

---

## 5. The rulebook (v2, replacing the matching CLA-358 §5 items)

### 5.1 Scope by sport: unchanged from CLA-358 §5.1

- Core 6 sports only.
- No NCAAB on live tickets.
- Protected Picks on for every Kalshi ticket. Every YES player prop must be `*PROT`.
- No NHL YES props, because NHL has no `*PROT` series.
- Never soccer, tennis or UFC.

### 5.2 Inclusion thresholds (changes in bold)

| Class | Sport | Include if |
|---|---|---|
| `*PROT` YES floor | NBA | **G1 OFF: mid ≥ 0.85 (or Blaine's floor, if higher). G1 ON: ask ≥ 0.96 and mid ≥ 0.94.** Safest rung of that player-stat. Player active. |
| `*PROT` YES floor | NFL | **Same G1 state (NFL has too few legs for its own gate). Receptions before yardage; ≤ 1 yardage floor per offence.** |
| `*PROT` YES points floor | NBA | **Shadow flag `S1_prot_pts`. Annotation only.** |
| NO on a `*PROT` series | NBA, NFL | WARN until the owner decides [C: CLA-358 B8] |
| NO ceiling (standard series) | NBA, NHL, NFL | mid ≥ 0.90; safest rung; ≥ 1.5 SD cushion where the box model exists |
| Game-line YES / NO | NBA, NFL, NHL, NCAAF | mid ≥ 0.85 / 0.88 |
| NHL tail-total NO Over | NHL | mid ≥ 0.85; both goalies confirmed; xG and referee filters pass |
| Any leg | all | ask ≤ 0.985; width ≤ 5c; quote ≤ 15 min old; **bid present (`W_no_bid`)** |

The probability floor Blaine names is applied to the mid. While G1 is ON it never lowers the 0.96 ask floor.

### 5.3 Vetoes

These are CLA-358's vetoes 1–8, except that veto 3 becomes **G1**:

- `*PROT` YES with ask < 0.96 is BLOCK only while G1 is ON, and only with Blaine's yes. Until then it is WARN.
- While G1 is OFF there is no protected-specific price veto.

Unchanged: switch player rather than drop to a tighter rung. No game started. No player listed doubtful or out.

### 5.4 Exposure caps and independence (changes in bold)

| Cap | NBA | NFL | NHL | NCAAF | MLB |
|---|---|---|---|---|---|
| Game-line legs per game | 1 | 1 | **2, only as spread + total** | 1 | 1 |
| **Rungs of one total ladder** | **1** | **1** | **1** | **1** | **1** |
| `*PROT` YES per game | 3 | 2 | — | — | — |
| NO ceilings per game | 3 | 2 | 3 | — | — |
| All legs per game | 4 | 4 | 4 | 2 | 2 |
| Legs per player | 1 | 1 | 1 | — | — |

Each leg may appear on at most 2 tickets of a wave. Cross-game legs are treated as independent [C: CLA-087].

### 5.5 Ladders: tick- and fee-aware (new T-rules)

| Rule | Definition | Status |
|---|---|---|
| **T1 posted cap** | Stop adding legs once `posted` ≥ ladder M. BLOCK if `posted` > 1.25 × M. | Arithmetic. Needs Blaine's yes. |
| **T2 fair-price floor** | BLOCK if `fair_ticks` < 5, i.e. posted above 2,000x. WARN at 500x and above: one tick is ≥ 5% of the price there. | Arithmetic. Needs Blaine's yes. |
| **T3 trim-after-quote** | If `quoted_ticks` > 1.25 × `fair_ticks`, compute the trim (drop lowest mids until posted ≈ filled × 1.07 / 0.80). Report the dropped legs and the P(win) gain. A live session re-quotes the trimmed ticket and keeps whichever has the higher value at mid. | **Shadow only.** Research workers may not re-quote. |
| T4 value floor | Value at mid after fill: ≥ 0.30 per $1 at 100x. Print it on every rung. | CLA-358 §5.5, unchanged |
| T5 capacity gate | If the strict, capped pool cannot reach M, report "not reachable" and the closest multiplier. Never loosen silently. | CLA-358, unchanged |

The 500x and 1000x rungs remain owner-request only. Stakes are in plain dollars as Blaine requests; always pass `--stake`.

### 5.6 Dabble 16-leg slips

Unchanged from CLA-358 §5.6:

- Exactly 16 legs. Blaine places them himself.
- Rank by the anchor. Keep at least 12 legs at 0.80 or higher.
- At least 8 distinct games, at most 3 legs per game, at most 1 per player.
- On NHL slates, finalize after the ~2:30 PM PT goalie report.
- Print Π anchor next to Dabble's payout.

Addition: print the count of legs at 0.80 or higher. Historical slips averaged under 1.

### 5.7 Pre-bet audit and post-mortem (additions)

- **Pre-bet:**
  - Record the G1 state, its window, n and gap.
  - Record `posted`, `fair_ticks` and the T1/T2 verdicts.
  - After the quote, record `quoted_ticks`, `excess_nats` and the T3 trim proposal.
- **Post-mortem:**
  - Grade YES floors against the ask and update G1.
  - Report protected minus standard YES within the same games as a running check on §4.1.
  - Report the protected points-floor flag separately.

---

## 6. Worked examples

All use Dec 27 pre-game quotes or receipts. No outcomes.

**6.1 `D27_PROT_A_1000X` under T1–T3 [R].**

- 73 legs, posted 38,301x, `fair_ticks` 0.26. T1 fails (38× the 1000x target). T2 fails (under 5 ticks). Pre-bet verdict: **BLOCK**.
- Had it been quoted anyway: 19 ticks, filled 491.9x, `excess_nats` 4.29.
- The T3 trim drops the 25 lowest-mid legs, giving posted 715x (14 fair ticks).
- P(win) at mid goes from 8.6 × 10⁻⁶ to 7.1 × 10⁻⁴ (×82.5). Value per $1 at 492x goes from 0.004 to 0.35, if the maker keeps 19 ticks.
- On a $2.42 stake, value at mid goes from about $0.01 to about $0.84.

**6.2 `D27_NBA_NO90_500X` passes [R].**

- 73 legs, posted 538x (1.08 × target), `fair_ticks` 18.6, quoted 17 ticks (better than fair), filled 549.8x.
- T1 and T2 pass (T2 prints a WARN at 500x+), and T3 does not trigger.
- This is the shape to copy: a posted product close to target and legs the maker prices near fair.

**6.3 G1 for a Dec 28 build [R].**

- Window Dec 23, 25, 26: 351 YES-floor legs at 85–96c, gap −4.9 pp (SE 2.1). G1 is ON.
- Candidate `KXNBAREBPROT-…-6` at ask 0.97, mid 0.95: PASS.
- A sibling `*PROT` points floor at ask 0.93, mid 0.92: BLOCK G1 (it would be WARN until Blaine approves). It also carries the `S1_prot_pts` flag.
- If later slates bring the trailing gap above −2.5 pp, the same 0.93 leg passes on its mid. The builder then still prefers the switch-player rule over a tighter rung.

**6.4 NHL versus NBA game-line pairs [R].**

- NHL game X: spread NO plus total NO Over is allowed (rho −0.14).
- NHL game X: spread NO plus a team-total NO for the same team counts as two game lines that are not spread + total. The second is BLOCK; take the next game.
- NBA game Y: spread NO plus total NO is BLOCK (rho +0.19). Take the next game's leg.
- Two rungs of one total ladder are BLOCK in any sport (rho 0.49 NBA, 0.96 NCAAB).

**6.5 Evening-before capacity [R].** A 100x request against the 8:56 PM Dec 28 pool returns *not reachable*: 24 eligible legs, 4.17x uncapped, a single protected floor. The planner tells Blaine to rebuild after props list, and does not loosen the rules.

---

## 7. Prototype

`CLA-394_scripts/cla394_rules.py` is unexecuted. It contains:

- `yes_floor_regime_gate(graded_legs, build_date)`: the P5 logic, with the holdout start hard-coded at 2026-12-27.
- `yes_floor_verdict`, which emits `G1_yes_floor_below_096_regime_on`.
- `all_in_price`, `fair_ticks`, `multiplier_from_ticks` and `posted_cap_ok`, which carry the T1 and T2 reasons.
- `trim_to_price`, the P7 trim logic. Ties are broken by (mid, ask, ticker).
- `pair_allowed` and `GL_CAP`: the §5.4 pair rules.
- `candidate_sort_key` and `safe_enrich_bid`: the two parity fixes from §4.9.
- `ticket_shadow_row`: the schema below.

Core gate logic:

```python
window = sorted(dates_with_graded_yes_floors_before(build_date, holdout="2026-12-27"))[-3:]
res = [y - ask for leg in legs_in(window) if leg.nba and leg.yes_floor and 0.85 <= leg.ask < 0.96]
gate_on = len(res) >= 60 and mean(res) <= -0.025
if gate_on and leg.cls == "prot_floor_yes" and leg.ask < 0.96: reasons.append("G1")
```

Parity targets (README):

- P5: ON dates Dec 18, 22, 23, 25, 26; ON 485 legs at −3.3 pp.
- P7: `D27_PROT_A_1000X` trims 25 legs to 715x, with P(win) ×82.5.

## 8. Shadow-output schema `cla394.leg_rules_followthrough.v1`

Write to `research/shadow/cla394/<slate>.jsonl`, research-side. One row per ticket per build, plus one gate row per build:

```json
{"schema":"cla394.leg_rules_followthrough.v1","row":"gate","slate":"2026-12-28","build_ts":"…Z",
 "gate":"ON","window":["2026-12-23","2026-12-25","2026-12-26"],"n":351,"gap_pp":-4.9,"se_pp":2.1,
 "params":{"K":3,"min_n":60,"thr":-0.025,"band":[0.85,0.96]},"holdout_excluded_from":"2026-12-27"}
{"schema":"cla394.leg_rules_followthrough.v1","row":"ticket","slate":"2026-12-28","label":"…","ladder":250,
 "legs":52,"posted_mult":281.4,"fair_ticks":35.5,"posted_cap_ok":true,"posted_reasons":[],
 "yes_floor_gate":"ON","n_g1_block":0,"n_s1_prot_pts":2,"quoted_filled_mult":null,"quoted_ticks":null,
 "excess_nats":null,"trim":null,"value_at_mid_filled":null,"stake_usd":2.50}
```

Leg rows reuse `cla358.by_sport_rules.v1` and add `"g1":true|false` and `"s1_prot_pts":true|false`. Outcomes are filled in after settlement, from `data/real_bets/<slate>_<label>.json` and `data/real_kalshi_combos.jsonl` only.

## 9. Promotion and kill criteria

| Item | Kind | Promote (with Blaine's yes) | Kill |
|---|---|---|---|
| **G1 regime gate** (replaces static B6) | performance | Forward (Dec 28+, after the holdout release) on ≥ 8 slates, including ≥ 2 OFF and ≥ 2 ON slates. ON-state legs at 85–96c: gap ≤ −2.5 pp with game-clustered t ≤ −3.0. **And** OFF-state legs: gap ≥ −1.5 pp. | OFF-state gap ≤ −2.5 pp (the gate fails to protect), or ON-state gap ≥ −1.0 pp on ≥ 300 legs |
| Static B6 (CLA-358) | performance | — | **Killed as a static rule**: failed out of period (§4.2). Remains the ON-state behaviour of G1. |
| `S1_prot_pts` | performance | ≥ 200 forward protected points floors at 85–96c, with protected minus standard ≤ −5 pp and t ≤ −3.0 within the same games | difference > −2 pp |
| T1 / T2 | arithmetic | Blaine's yes | — |
| T3 trim | execution | Owner-authorized paired re-quotes on ≥ 10 tickets at 250x+: the trimmed ticket's value at mid beats the original in ≥ 8 | trimmed quoted ticks fall in proportion to the trimmed fair ticks (the maker reprices fully) on ≥ 5 of the first 10 |
| NHL spread + total pair | dependence | Forward pair rho ≤ 0.05 on ≥ 60 NHL games | rho ≥ 0.15 |
| NBA game-line cap 1 | dependence | Already the rule | Forward NBA main-pair rho < 0.05 on ≥ 60 games |

Every version in §4.10 goes in the multiple-testing ledger. Dec 27 stays the untouched holdout.

## 10. Limits

- The panel contains one YES-floor regime (Dec 16–26). G1 has been seen switching ON but never OFF.
- Period-A YES props were all standard-series. A protected/standard difference outside Dec 16–26 cannot be measured yet.
- The trim counterfactual assumes the maker keeps its price. The receipts cannot tell a maker floor from maker repricing.
- The fee formula is fitted to 23 fills and checked by hand on two of them. The exact rounding is not confirmed from Kalshi documentation, because web access is withheld in this runner.
- Pair rhos are not game-clustered. Their effective n is the number of games.
- Thirty-one Dabble 16-leg slips is small.
- No MLB data.

## 11. Files

`research/claude_architect/reports/CLA-394_scripts/`:

- `README.md`: every program (P1–P10) and its golden values.
- `dec27_tick_trim.jsonl`: per-ticket fair and quoted ticks, excess nats, and the trim counterfactual.
- `cla394_rules.py`: the unexecuted prototype.
