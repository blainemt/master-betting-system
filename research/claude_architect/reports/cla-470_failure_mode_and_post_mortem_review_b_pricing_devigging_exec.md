# CLA-470 — Failure-Mode and Post-Mortem Review: B. Pricing, Devigging & Execution

Claude Architect, worker 3. Written December 27, 2026, 11:06 PM to about 11:45 PM PT.

**Scope and safety.** This is research only. No bets, RFQs, orders, production-code edits, daemon restarts, commits or pushes. No SQLite database was opened. Every graded leg is from a game on or before December 26, 2026, so the December 27+ holdout stays sealed. Sports are the core six; NCAAB is reported separately because it is already excluded from live tickets. `python3` was refused in this runner, so every number below came from inline single-line `jq` programs. They are saved or described in `CLA-470_scripts/README.md`. `CLA-470_scripts/cla470_pricing_exec_shadow.py` is an unexecuted port.

**Reference input.** Section B of `research/discovery/external_models_gap_audit_2026-12-23.md` has two items:
- item 5, median-to-mean inversion for alt rungs;
- item 7, the maker "optimism tax" against YES-biased taker flow.

Earlier briefs already tested both on the offered universe: CLA-188, CLA-191 and CLA-463. This brief asks a different question. On the tickets we actually placed, where did pricing, devigging and execution cost us hits or dollars? And which fixes would have helped, once the legs they would have blocked are counted too?

---

## 0. Summary for Blaine

1. **Execution was a bigger loss than leg accuracy.** On 223 fully priced December tickets ($415.85 staked), the RFQ fill paid a median 118x. The same legs were fair at 218x at the ask and 414x at the mid.
   - Stake-weighted expected return at the mid was **$0.41 per $1** before any leg missed. At the ask it was $0.645.
   - On tickets of 12 legs or fewer it was $0.84–$0.95. On tickets of 41+ legs it was $0.26.
   - On tickets whose fair price at the mid was under 5 ticks ($0.0005), it was $0.02–$0.15.
   - The live accept check (`fast_parlay_placer.py:805`) compares the quote only with the rung target × 0.5. It never compares the quote with fair value, and it never checks the tick floor.
2. **The maker charges a fixed haircut plus a charge for each leg class.** A regression of log(fill price ÷ fair price) on leg-class counts, over 179 tickets of 5+ fair ticks, gives:
   - a fixed **0.40 log-points per ticket** (×0.67 payout; SE 0.08). About 0.07 of that is the Kalshi fee.
   - per-leg charges: sub-96c `*PROT` YES +0.027 (z 5.6), tail-total NO +0.035 (z 4.5), NO ceiling +0.011 (z 4.3), game lines **−0.062** (z −2.35).
   - The maker's markup does **not** predict our misses (correlation 0.009, t 0.11). It is a pure cost, not a signal to skip a ticket.
3. **Devigging choice is not the failure.** On 3,866 unique placed legs with a real bid:
   - The tight mid is calibrated (−0.4 pp, z −0.5). Proportional and power devigs, the engine `p_engine`, a side-specific devig chosen walk-forward (z −1.29), and the CLA-463 micro-price are all within noise of the mid.
   - The ask is 1.5 pp high (z −2.1). `cal_p` is worst (paired Brier z +3.01).
4. **There is one real pricing bug: the empty-book mid.** When the leg's own bid is under 30c, the naive mid ((bid + ask) ÷ 2) is not a probability.
   - On 120 such placed legs, the naive mid averaged 50.0. The legs hit 93.3%, and their ask averaged 91.1.
   - Anchor rule "mid if bid ≥ 30c, else ask" beats the naive mid (paired Brier z −3.08) and the ask (z −2.42).
   - All 120 legs are from December 15 or earlier, so this has no forward test yet.
5. **Two-sided book-state findings (unique legs, ask ≥ 80c, NCAAB excluded):**
   - **Tail-total NO** beat its price in every book state: 129 legs hit 93.8% against an 87.2c ask (z 3.1), on 67 games, in both halves of December.
     - The empty-book subset went 32/33 at a 90c ask. The live 8c max-spread rule (`fast_parlay_placer.py:380`, default `--max-spread 0.08`) blocks those legs. These are the brief's "passed winners", but the binomial p is only about 0.14.
   - **Standard YES with a 5c+ spread** went 65.2% against an 86.1c ask (z −3.25). The current placer already blocks standard YES props, because every YES prop must be `*PROT`.
   - **Sub-96c `*PROT` YES** missed by 5–7 pp in every book state. Spread width does not explain it, and the 96c rule from earlier briefs covers it.
6. **Combo multiplier efficiency.** Net per-leg value is the leg's realized log(hit ÷ anchor) minus its maker charge (December, NCAAB excluded):

   | Class | Net per leg |
   |---|---|
   | tail-total NO | **+0.047** |
   | `*PROT` YES 96c+ | **+0.036** |
   | NO ceiling | +0.007 |
   | standard YES | −0.017 |
   | total floor YES | −0.026 |
   | alt-spread NO | −0.066 |
   | sub-96c `*PROT` YES | **−0.074** |

   - Game lines show +0.08, but on only 22 legs.
   - A walk-forward keep/drop rule built on these values kept legs at +1.5 pp versus the anchor (z 1.64) and dropped legs at −1.3 pp. That is not promotable.
   - Even the in-sample best rebuild (drop the negative-value classes, then price each fill with the fitted maker model) returns only **$0.65 per $1**. So the fixed 0.40 maker haircut needs a per-ticket leg edge that December legs did not have.
7. **Dabble.** On 315 graded slip legs (20 slips, November 28 to December 11), Dabble's own implied probability (1 ÷ decimal) is calibrated: 63.1 implied versus 62.9% hit. It scored slightly better than our model `p` (Brier 0.2292 vs 0.2306, z −1.31). Shadow it as a tie-break only.

**What to change (all shadow-first, pending Blaine's yes):**
- **X1.** Use the book-state anchor (mid, or ask on empty books) for every floor, product and EV calculation.
- **X2.** Add an RFQ accept gate: fair ticks at the anchor ≥ 5 and fill efficiency (Π anchor ÷ quote price) ≥ 0.35.
  - In replay it skips 100 tickets and $181.96 of stake, gives up $0 of revenue, and drops no ticket with one miss or fewer.
- **X3.** Run a class-net-value lint that prefers tail-total NO and 96c+ `*PROT` legs and flags sub-96c `*PROT` and alt-spread NO legs.
- **X4.** Shadow-log empty-book tail-total NO legs at the ask instead of silently dropping them.

None meets the forward t ≥ 3.0 bar. §8 gives the promotion criteria.

---

## 1. Data and definitions

### 1.1 Sources (all reused extracts, all dated December 26 or earlier)

| File (under `research/claude_architect/reports/`) | Content | Built by |
|---|---|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 graded placed ticket-legs, Dec 3–26, 277 tickets. Fields: placement ask `a`, bid `b`, `mid`, `cp` (`cal_p`), `p_engine`, outcome `y`, class `cls`, `stake`, `contracts` | CLA-453 stage 2 |
| `CLA-470_scripts/tickets470.jsonl` | 277 tickets with fill price = stake ÷ contracts, Π ask, Π mid, Π bid, class counts | this brief, stage T1 |
| `CLA-470_scripts/tickets470b.jsonl` | The same tickets with the book-state anchor product and the number of empty-book legs | stage T2 |
| `CLA-055_scripts/legs_graded.jsonl` | 315 graded Dabble slip legs with Dabble decimal `d`, model `p` and `hit` | CLA-055 |

Notes on the ticket table:
- Fill price per contract is `stake ÷ contracts`. Its reciprocal is the paid multiple.
- 3 of 277 tickets have no contract count.
- 48 tickets lack an ask on at least one leg (the untracked `U_*` and `D26LIVE_*` tickets).
- So the priced ticket sets are 223 tickets (every leg has a mid) or 229 (every leg has an ask).

### 1.2 Definitions

- **Anchor `p_anchor`** (the book-state anchor, `moa` in the programs) is the mid `(a + b) ÷ 2` when `b ≥ 0.30`, and the ask `a` otherwise.
  - The variant `mid_book` replaces the mid with the proportional value `a ÷ (a + 1 − b)` when the spread `a − b` is 4.5c or more.
- **Naive mid** is `(a + b) ÷ 2` whenever `b > 0`. This is the form in `legs453.mid` and in `preplacement_gate.py:344–348`.
- **Proportional devig** of the two Kalshi asks (YES ask `a`, opposite ask `1 − b`) is `a ÷ (a + 1 − b)`.
- **Power devig** is `a^k`, where `k` solves `a^k + (1 − b)^k = 1` (40-step bisection).
- **Fair price at X** is `Π X_i` over a ticket's legs, and **fair ticks** are that product ÷ $0.0001. **Fill efficiency at X** is `Π X_i ÷ fill price`. It is also the expected return per $1 if X is the true leg probability and legs are independent.
- **Maker markup** is `ln(fill price) − Σ ln p_anchor_i`.
- Calibration is reported as hit − price in percentage points, with a z that clusters standard errors by game. Paired Brier differences are game-clustered too.
- "Early" means placed on December 3–15 and "late" December 16–26.

---

## 2. Execution: what the RFQ fill cost (P1, P9)

### 2.1 Fill efficiency by ticket length and fair-price ticks (223 tickets, $415.85)

| Cell | Tickets | Stake | Median paid × | Median fair × at ask | Median fair × at mid | EV at mid per $1 | EV at ask per $1 |
|---|---|---|---|---|---|---|---|
| All | 223 | $415.85 | 118 | 218 | 414 | **0.409** | 0.645 |
| ≤ 6 legs | 1 | $1.06 | 1 | 1 | 1 | 0.954 | 0.982 |
| 7–12 legs | 5 | $7.54 | 3 | 3 | 3 | 0.844 | 0.929 |
| 13–24 legs | 49 | $87.09 | 85 | 141 | 172 | 0.593 | 0.726 |
| 25–40 legs | 83 | $153.42 | 85 | 128 | 247 | 0.437 | 0.642 |
| 41+ legs | 85 | $166.74 | 282 | 457 | 1,077 | **0.263** | 0.591 |
| Fair < 1 tick at mid | 18 | $45.14 | 779 | 5,072 | 51,287 | **0.020** | 0.283 |
| 1–5 ticks | 35 | $52.09 | 550 | 1,580 | 3,937 | 0.154 | 0.407 |
| 5–20 ticks | 51 | $88.84 | 312 | 538 | 1,030 | 0.328 | 0.580 |
| 20–100 ticks | 63 | $107.90 | 96 | 142 | 216 | 0.498 | 0.774 |
| 100+ ticks | 56 | $121.88 | 17 | 25 | 39 | 0.641 | 0.815 |
| Early (Dec 3–15) | 81 | $92.95 | 106 | 176 | 244 | 0.461 | 0.673 |
| Late (Dec 16–26) | 142 | $322.90 | 146 | 302 | 613 | 0.394 | 0.637 |

How to read the table:
- "EV at mid" assumes the mid is the true leg probability and that legs are independent.
- CLA-463 showed that on long tickets Π mid is itself about 2x the realized clean rate, so real value was lower still.
- The fill pays about 0.63 of the ask-fair multiple and 0.38 of the mid-fair multiple. The gap grows with length, because each added leg adds both the ask's markup over the mid and the maker's per-leg charge (§3).
- On the 53 tickets whose fair price at the mid was under 5 ticks, the maker quoted 12–18 ticks regardless. CLA-394 described this tick grid. Those tickets carried 23% of priced stake and returned 2–15 cents of expected value per dollar.

Realized results:
- 1 of 223 priced tickets came back clean: `D16_LIVE_HI2`, 9 legs, paid 3x, $6.66 on $2.50.
- Three more clean tickets in the 277 are untracked `U15_*` tickets with no leg asks, so they cannot be priced.
- Settlement revenue for all 294 December tickets was $8.55 on $667.30 (CLA-463 §2.3). Cash-outs explain the difference from the leg-graded clean count.

### 2.2 The live accept rule

As read at 11:15 PM on December 27, `fast_parlay_placer.py` had 1,116 lines, last committed December 26 at 8:48 PM, with no working-tree diff. The relevant code:
- `DEFAULT_POSTED_TARGETS = {100: 220, 250: 650, 500: 1600}` (line 60). The builder already expects fills at 0.45, 0.38 and 0.31 of the posted ask product.
- `place_rung_live` (lines 760–812) accepts the best quote when `quote_multiple ≥ target_multiple × min_fill_ratio`, with `--min-fill-ratio` defaulting to 0.5 (line 1078).

So the only test is "did the quote reach half the rung target?" The code never asks whether the quote is fair for these legs, or whether the fair price sits under the $0.0001 tick at all.

### 2.3 Two-sided ticket skip rules (P9; 223 priced tickets)

Each rule is evaluated before acceptance, using only the placement-time quotes and the RFQ quote price.

| Rule | Skipped | Stake saved | Revenue lost | EV at mid forgone | Kept tickets with ≤ 1 miss | Skipped tickets with ≤ 1 miss |
|---|---|---|---|---|---|---|
| E1: fair ticks at mid < 5 | 53 | $97.22 | $0 | $8.89 | 13 | 0 |
| E2: efficiency at mid < 0.35 | 100 | $181.96 | $0 | $28.24 | 13 | 0 |
| E3: more than 24 legs | 168 | $320.16 | $0 | $110.90 | 12 | 1 |
| E4: more than 12 legs | 217 | $407.25 | $0 | $162.56 | 5 | 8 |

- E1 and E2 are the clean execution fixes. Each skips only tickets that expected to return under about $0.16 per $1 at the mid. Neither blocks the one winner or any of the 13 tickets that finished with at most one miss.
- E3 and E4 also skip valuable tickets (8 of the 13 one-miss tickets under E4). They are length rules, which sibling briefs cover (CLA-455, CLA-463).
- Caveat: almost every December ticket lost, so any skip rule "saves" money in hindsight. The fair comparison is the EV forgone column. E2 gives up $28 of expected value to avoid $182 of stake, so it removes tickets worth about $0.16 per $1 even on the optimistic mid.

---

## 3. What the maker charges, and whether its quote carries information (P2)

### 3.1 Markup regression (P2d)

The model is: markup = const + Σ β_class × (legs of that class). It is fitted by OLS with HC0 errors on tickets with 5+ fair ticks at the anchor, which keeps tick-floor tickets out.

| Term | All (179 tickets) β | SE | z | Late only (104) β | Late SE |
|---|---|---|---|---|---|
| constant (per ticket) | **0.401** | 0.081 | 4.96 | 0.333 | 0.108 |
| sub-96c `*PROT` YES | 0.0265 | 0.0047 | 5.60 | 0.0246 | 0.0053 |
| 96c+ `*PROT` YES | 0.0132 | 0.0106 | 1.24 | 0.0196 | 0.0107 |
| standard YES prop | 0.0040 | 0.0045 | 0.89 | 0.0092 | 0.0055 |
| NO ceiling | 0.0106 | 0.0025 | 4.28 | 0.0110 | 0.0033 |
| tail-total NO | 0.0349 | 0.0078 | 4.51 | 0.0399 | 0.0423 |
| alt-spread NO | 0.0149 | 0.0116 | 1.29 | 0.0557 | 0.0460 |
| total floor YES | 0.0196 | 0.0126 | 1.56 | 0.0142 | 0.0376 |
| game line (moneyline / spread YES) | **−0.0624** | 0.0266 | −2.35 | −0.0167 | 0.0663 |

Legs in the fit:

| Class | Legs |
|---|---|
| sub-96c `*PROT` YES | 739 |
| 96c+ `*PROT` YES | 122 |
| standard YES | 770 |
| NO ceiling | 3,011 |
| tail-total NO | 272 |
| alt-spread NO | 410 |
| total floor YES | 368 |
| game line | 125 |

Robustness checks:
- Excluding the 9 tickets with an empty-book leg leaves every coefficient within one SE.
- The first fit used the naive mid (P2a, R² 0.34–0.48) and gave tail-total NO +0.041. The empty-book mid inflates that figure, so the anchor version above is the one to use.

What it means:
- **Fixed cost.** e^(−0.40) = 0.67 of the fair multiple is lost on every ticket regardless of its legs. The Kalshi fee, about 7% × (1 − P) of the price (CLA-394), explains roughly 0.07 of this. The rest is maker margin plus tick rounding.
- **Per-leg costs.**
  - The maker charges the most for tail-total NO (3.5% per leg) and for sub-96c `*PROT` YES (2.7%).
  - It charges 1.1% per NO ceiling.
  - It *pays* about 6% per game-line leg, relative to the Kalshi mid. Two readings fit this. The maker may price game lines off a sportsbook fair value above the Kalshi mid. Or the game lines in these tickets may be negatively related to the rest of the ticket in the maker's model. With 125 legs the evidence is thin.
- **Same-game correlation** is a plausible reason for the tail-total and `*PROT` charges. A maker that sees positive dependence between a game's legs prices the joint above the product. CLA-457 measured same-player dependence at ρ 0.32.

### 3.2 Does the markup predict our misses? (P2b)

- **Method.** Take the residual of the markup after regressing it on leg count and Σ ln mid, over 170 tickets with 5+ ticks. Compare it with excess misses, M − Σ(1 − mid).
- **Result.** Correlation 0.009 (t 0.11).

| Markup tercile | Tickets | Misses | Expected at mid | Ratio | Tickets with ≤ 1 miss |
|---|---|---|---|---|---|
| Low | 56 | 303 | 277.6 | 1.09 | 3 |
| Middle | 57 | 244 | 240.3 | 1.02 | 8 |
| High | 57 | 306 | 281.8 | 1.09 | 2 |

**Verdict.** The maker's quote holds no ticket-level information about our misses beyond what length and fair price already show. A "skip if the maker shades hard" rule would be noise. Treat the markup purely as a cost, which is what X2 and X3 do.

---

## 4. Devigging on placed legs (P3, P5)

### 4.1 Arms on 3,866 unique placed legs with a real bid (bid ≥ 30c, ask > bid)

| Arm | Mean p | Hit | Gap pp | z | Brier | Paired Brier vs mid | z |
|---|---|---|---|---|---|---|---|
| ask | 87.1 | 85.6 | −1.5 | −2.10 | 0.11809 | +0.00071 | 2.49 |
| bid | 84.8 | 85.6 | +0.8 | 1.09 | 0.11715 | — | — |
| **mid** | 85.9 | 85.6 | −0.4 | −0.51 | 0.11738 | 0 | — |
| proportional | 85.1 | 85.6 | +0.4 | 0.59 | 0.11728 | −0.00010 | −0.66 |
| power | 86.4 | 85.6 | −0.9 | −1.19 | 0.11761 | +0.00023 | 1.98 |
| `p_engine` | 85.5 | 85.6 | +0.1 | 0.15 | 0.11740 | +0.00002 | 0.09 |
| `cal_p` | 86.7 | 85.6 | −1.1 | −1.50 | 0.11899 | +0.00161 | 3.01 |

Slices (gap pp, with z):

| Slice | n | ask | mid | proportional | power |
|---|---|---|---|---|---|
| mid ≥ 0.90 | 1,232 | −1.0 | +0.1 | +1.0 | −0.5 |
| late (Dec 16–26) | 2,767 | −1.4 | −0.1 | +0.8 | −0.6 |
| YES legs | 1,431 | −4.2 (−2.82) | −2.6 (−1.80) | **−1.6 (−1.10)** | −3.3 |
| NO legs | 2,435 | −0.0 | +1.0 | +1.6 (2.04) | +0.5 |
| spread ≥ 4.5c | 478 | −7.8 (−3.62) | −4.5 (−2.13) | **−2.5 (−1.16)** | −6.0 |

- At 90%+ legs, `p_engine` has the lowest Brier (0.06811 vs mid 0.06862), but the paired difference across all legs is nil (z 0.09).
- Proportional devig gives a haircut that grows with the spread (`a ÷ (1 + w)`). That is why it does best on YES legs and wide legs and worst on NO legs.
- On the offered universe of tight 90c+ legs, CLA-188 found proportional at +1.21 pp, the wrong way. The placed set has more wide YES legs, which is what flips it.

### 4.2 Walk-forward side-specific devig (P5)

- **Method.** For each test date from December 14 on, choose proportional or mid separately for each side, by Brier on earlier dates (at least 200 training legs per side).
- **Result.** 11 test dates, 3,150 legs: Brier 0.11088 against 0.11108 for the mid (d −0.0002, z −1.29). In the sampled test dates, YES had switched to proportional by December 20 and NO still used the mid on December 26.
- **Comparison.** CLA-463 p8's half-spread micro-price, fit before December 16, was null on the later legs too (d −0.00011, SE 0.00168).

**Verdict on devig (gap-audit items 5 and 7, placed-leg view).**
- No devig swap clears noise. The tight mid stays the leg probability.
- The YES shortfall is real: YES legs hit 2.6 pp under the mid. That matches the Becker/CEPR "taker optimism" pattern. But it lives in sub-96c `*PROT` YES and wide standard YES (§5), and class rules handle it better than a devig formula.
- The median-to-mean question (item 5) does not arise for placed legs. NO ceilings, the class it would affect, are calibrated at the anchor (+1.6 pp, §6), and CLA-191 measured the inversion directly on MLB and NFL.

---

## 5. Book state: the empty-book mid trap and the wide-YES trap (P6, P7, P8)

### 5.1 Anchor arms on all 4,261 unique placed legs with ask ≥ 80c (P8)

| Arm | Mean p | Hit | Brier |
|---|---|---|---|
| ask | 89.1 | 88.0 | 0.10323 |
| naive mid (any bid > 0) | 86.8 | 88.0 | 0.10792 |
| **anchor: mid if bid ≥ 30c, else ask** | 87.9 | 88.0 | **0.10267** |
| anchor + proportional on wide (`mid_book`) | 87.6 | 88.0 | 0.10253 |

Paired Brier differences (game-clustered):

| Comparison | d | z |
|---|---|---|
| naive mid − ask | +0.00469 | +2.71 |
| anchor − naive mid | −0.00525 | **−3.08** |
| anchor − ask | −0.00056 | **−2.42** |
| `mid_book` − anchor | −0.00014 | −1.40 |
| `mid_book` − anchor, late only | −0.00021 | −1.42 |

- **The 120 empty-book legs** (bid 1–29c): naive mid 50.0, ask 91.1, hit 93.3%. Their Brier is 0.25 at the naive mid and 0.063 at the ask.
- **Timing.** All 120 were placed on or before December 15. Late tickets carried no such legs, so this is a construction trap with no forward test yet.
- **Where it matters.** Any rule that reads `mid` from a leg with a bid under 30c, such as a probability floor, `min(model, mid)` or Π mid, will reject or underprice winners.
  - The one live naive-mid fallback found is `preplacement_gate.py:344–348`, which is used only for the NBA threes NO veto.
  - The pool builder records both bid and ask (`prewarm_pool.py:236–262`), so downstream code can compute the bad mid.
  - CLA-463's "mid beats ask" result used `legs453.mid` and so included these rows. Their conclusion survives the fix: the anchor still beats the ask.
  - **Independent cross-check.** Sibling brief CLA-471, finished during this run, traced an apparent miss variance ratio of 2.87 to the same empty-book mid. At clean mids it fell to 1.03. Sibling CLA-467 measured fill ratios of 0.64 at the ask for 21+ legs, which agrees with §2.1 (0.59–0.65).

### 5.2 Class × book state, NCAAB excluded, unique legs at ask ≥ 80c (P7)

| Class | Book state | n | Games | Hit | Ask | Gap vs ask | z | Late gap |
|---|---|---|---|---|---|---|---|---|
| tail-total NO | empty / no bid | 33 | 24 | 97.0 | 90.0 | +7.0 | 2.14 | +10.4 |
| tail-total NO | wide ≥ 4.5c | 5 | 5 | 100 | 85.6 | +14.4 | — | — |
| tail-total NO | tight | 91 | 44 | 92.3 | 86.3 | +6.0 | 2.17 | +5.5 |
| standard YES | wide ≥ 4.5c | 46 | 14 | **65.2** | 86.1 | **−20.9** | −3.25 | −20.9 |
| standard YES | tight | 537 | 82 | 88.1 | 88.6 | −0.5 | −0.35 | −0.1 |
| sub-96c `*PROT` YES | empty / no bid | 82 | 12 | 80.5 | 87.4 | −6.9 | −1.47 | −6.9 |
| sub-96c `*PROT` YES | wide | 305 | 39 | 81.6 | 88.1 | −6.4 | −2.50 | −6.4 |
| sub-96c `*PROT` YES | tight | 256 | 40 | 83.6 | 88.9 | −5.3 | −2.29 | −5.3 |
| 96c+ `*PROT` YES | all states | 90 | 31 | **100** | 97.5 | +2.5 | (all hit) | +2.5 |
| NO ceiling | wide | 134 | 36 | 82.1 | 88.5 | −6.4 | −1.68 | −6.4 |
| NO ceiling | tight | 1,914 | 156 | 90.7 | 89.6 | +1.1 | 1.49 | +1.6 |
| NO ceiling | empty | 95 | 5 | 89.5 | 90.6 | −1.1 | −0.43 | 0.0 |
| alt-spread NO | tight | 115 | 58 | 80.9 | 85.7 | −4.8 | −1.17 | −6.0 |
| total floor YES | tight | 71 | 35 | 85.9 | 86.6 | −0.7 | −0.11 | −0.7 |

What the table shows:
- **A wide quote means opposite things on the two sides.**
  - On a standard YES prop, a 5c+ spread means sellers will not meet the ask, and the leg underperforms badly.
  - On a tail-total NO, a wide or empty book means nobody trades the far tail. The resting NO ask is then a fair-to-cheap price. This matches the gap audit's item 7, where makers on the NO tail win.
- **Sub-96c `*PROT` YES** misses by the same 5–7 pp whatever the book state. Width tells us nothing inside Protected (CLA-453 agrees). The 96c rule is the fix, and the 96c+ cell went 90 of 90.
- **The binomial chance** of 32 or more hits in 33 at p = 0.90 is about 0.14. So the empty-book tail-total NO "passed winners" are a lead, not evidence.

### 5.3 Two-sided: drop every unanchored leg (bid < 30c or none) from its ticket (P6)

- 15 tickets affected; 580 legs dropped, of which 64 missed and **516 hit** (passed winners).
- 3 tickets were "rescued", all left at 1x.

This is a losing rule. Unanchored legs should be **priced at the ask**, not dropped.

---

## 6. Boosters and the live tail formula (P4)

Unique legs, all sports, with the engine probability `p_engine` (the live normal-tail or alt-line formula):

| Class and sport | n | Hit | Ask | Mid | `p_engine` | Gap vs `p_engine` |
|---|---|---|---|---|---|---|
| tail-total NO, NBA | 84 | 92.9 | 86.0 | 83.4 | 85.0 | +7.8 |
| tail-total NO, NHL | 39 | 89.7 | 85.6 | 72.7 | 84.6 | +5.1 |
| tail-total NO, NFL | 7 | 100 | 84.9 | 84.3 | 83.9 | +16.1 |
| tail-total NO, NCAAB (excluded live) | 93 | 83.9 | 87.9 | 75.3 | 86.9 | −3.1 |
| alt-spread NO, NBA | 92 | 81.5 | 85.7 | 84.2 | 84.7 | −3.2 |
| alt-spread NO, NHL | 40 | 75.0 | 82.2 | 76.5 | 81.2 | −6.2 |
| total floor YES, NBA | 57 | 82.5 | 86.1 | 85.2 | 85.1 | −2.7 |
| total floor YES, NHL | 19 | 89.5 | 84.2 | 83.3 | 83.2 | +6.3 |

Booster legs by the gap between `p_engine` and the naive mid:

| Engine − mid | n | Hit | Ask | Mid | Gap vs engine |
|---|---|---|---|---|---|
| engine 5c+ over mid | 65 | 93.8 | 89.8 | **50.4** | +5.0 |
| within 2c | 764 | 83.1 | 85.1 | 84.3 | −1.0 |

What this shows:
- The live normal-tail formula agrees with the mid on 764 of 836 booster legs. In that cell it is within 1 pp of the outcome.
- Every leg where "the engine sits far above the mid" is an empty-book leg (mid about 50). Those legs hit 93.8%. So the misfit is the mid, not the formula. CLA-188's −4.3 pp NHL ceiling finding for the normal curve concerned the offered universe; on placed NHL tail-total NO legs the formula ran 5 pp *under* the outcome.
- Alt-spread NO lost to its price in NBA and NHL (−3 to −6 pp against `p_engine`). CLA-452 found the same late-December fade (55/66). It is not a booster.
- By mid band, tail-total NO at 85–90c went 90.9% (66 legs) and at 90c+ went 92.9% (42). This agrees with CLA-452's 85c+ lead (103/107).

---

## 7. Combo multiplier efficiency: net value per leg class (P11b, P12, P13)

### 7.1 Net per-leg value (NCAAB excluded, unique legs at ask ≥ 80c)

Net = realized ln(hit ÷ anchor) − maker β (from §3.1). The expected value per $1 of a ticket at realized class rates is approximately exp(−0.40 + Σ net_i).

| Class | n | Hit | Anchor | Gap pp (z) | ln(hit ÷ anchor) | Maker β | **Net** |
|---|---|---|---|---|---|---|---|
| tail-total NO | 129 | 93.8 | 86.4 | +7.3 (3.42) | +0.082 | 0.035 | **+0.047** |
| 96c+ `*PROT` YES | 90 | 100 | 95.2 | +4.8 (all hit) | +0.050 | 0.013 | **+0.036** |
| game line | 22 | 86.4 | 84.6 | +1.7 (0.18) | +0.020 | −0.062 | +0.082 (thin) |
| NO ceiling | 2,143 | 90.1 | 88.5 | +1.6 (2.05) | +0.018 | 0.011 | +0.007 |
| total floor YES | 89 | 85.4 | 85.9 | −0.5 (−0.10) | −0.006 | 0.020 | −0.026 |
| standard YES | 590 | 86.3 | 87.4 | −1.1 (−0.75) | −0.013 | 0.004 | −0.017 |
| alt-spread NO | 135 | 81.5 | 85.7 | −4.2 (−1.11) | −0.051 | 0.015 | −0.066 |
| sub-96c `*PROT` YES | 643 | 82.3 | 86.2 | −4.0 (−2.34) | −0.047 | 0.027 | **−0.074** |

Notes:
- The 96c+ `*PROT` YES cell hit every leg. Its exact binomial p against the 97.5c ask is about 0.10, so quote that rather than a z.
- The break-even arithmetic is hard. To cover the 0.40 fixed charge, a ticket needs about ten legs at +0.04 net each. Only tail-total NO and 96c+ `*PROT` YES clear that rate, and CLA-453 found that tight 93c+ supply funds only about 3x per slate. So the arithmetic favours **fewer tickets, each built only from positive-net classes**, over many long ones.

### 7.2 Walk-forward keep/drop by trailing class net value (P12)

- **Method.** For each test date from December 16, a class is "keep" if its net on all earlier dates is above 0 (with at least 30 earlier legs). It is "drop" if the net is 0 or below, and "unknown" if it has fewer than 30 earlier legs. The maker β is the full-sample fit, which is a mild look-ahead.

| Verdict | Legs | Hit | Anchor | Gap pp | z |
|---|---|---|---|---|---|
| keep | 1,249 | 90.3 | 88.8 | +1.5 | 1.64 |
| drop | 1,219 | 86.0 | 87.3 | −1.3 | −0.96 |
| unknown | 360 | 86.1 | 86.5 | −0.4 | −0.15 |

- Keep held mostly NO ceilings (1,057), tail-total NO (66) and 96c+ `*PROT` YES (50).
- Drop held sub-96c `*PROT` YES (394), standard YES (372) and NO ceilings on dates when their trailing net was negative (340).
- The 2.8 pp spread between keep and drop is the right direction, but it is under the t ≥ 3 bar. Shadow only.

### 7.3 Two-sided ticket rebuild with model-priced fills (P13; 229 tickets with every ask)

- **Method.** Drop the listed classes from each ticket. Re-price the remainder with the fitted maker model: price = exp(0.401 + Σβ + Σ ln anchor). Keep only tickets with 5+ fair ticks.
- **Caveat.** This is an in-sample **upper bound**, because both the class choice and the β are fitted on the same December data.

| Rule | Tradable | Legs kept | Dropped misses | Dropped hits (passed winners) | Clean | Tickets with ≤ 1 miss | Stake | Revenue at model price | Per $1 | Median × |
|---|---|---|---|---|---|---|---|---|---|---|
| N0: no change | 179 | 6,218 | 0 | 0 | 1 | 14 | $339.86 | $4.71 | 0.014 | 89 |
| N1: drop negative-net classes | 215 | 4,858 | 673 | 3,131 | 40 | 65 | $401.93 | $261.95 | **0.65** | 12 |
| N2: N1 + NCAAB | 212 | 4,577 | 738 | 3,453 | 38 | 69 | $398.79 | $258.63 | 0.65 | 12 |
| N3: sub-96c `*PROT` + NCAAB only | 205 | 5,543 | 494 | 2,381 | 28 | 46 | $389.59 | $216.19 | 0.555 | 26 |

What the rebuild shows:
- Most "rescued" tickets end at 1–8x. Under N1, only 2 of the 40 clean tickets were above 10x (13x and 30x). That is consistent with CLA-452 and CLA-459: the fixes restore fair value, not edge.
- Even with hindsight, the best rule returns **$0.65 per $1**. The fixed maker haircut and the per-leg charges are why.
- Dropping negative-value legs is necessary, but it is not enough. Execution also has to change: fewer, shorter, positive-net tickets, plus the accept gate in X2.

---

## 8. Dabble (P10)

Data: 315 graded legs from 20 slips, November 28 to December 11, NBA and NHL, from `CLA-055_scripts/legs_graded.jsonl`.
- Graded legs per slip are 16 for 16 slips, 15 for 3 and 14 for 1. The missing legs are ungraded rows in that extract; they do not show that a slip was short.

| Cell | n | Hit | Model p | Dabble 1 ÷ d | Brier p | Brier 1 ÷ d | Brier blend |
|---|---|---|---|---|---|---|---|
| All | 315 | 62.9 | 63.7 | 63.1 | 0.2306 | **0.2292** | 0.2298 |
| Less | 203 | 63.5 | 65.6 | 64.5 | 0.2258 | 0.2245 | 0.2251 |
| More | 112 | 61.6 | 60.1 | 60.5 | 0.2392 | 0.2378 | 0.2384 |
| NBA | 106 | 61.3 | 61.7 | 61.0 | 0.2378 | 0.2371 | 0.2374 |
| NHL | 209 | 63.6 | 64.6 | 64.1 | 0.2269 | 0.2253 | 0.2260 |

- The paired Brier difference (1 ÷ d minus model p, clustered by event) is −0.0013 (SE 0.0010, z −1.31).
- Dabble's decimal is a calibrated probability: 63.1 implied against 62.9 hit. It runs slightly ahead of our model, mainly on "less" legs, where the model is 2.1 pp high.
- With 315 legs this is a shadow tie-break, not a rule. The Dabble 16-leg structure is unchanged.

---

## 9. Implementable output

### 9.1 X1 — book-state anchor (feature definition)

```
p_anchor(leg):
    a = side ask, b = side bid (same side as the leg)
    if a is None: return None                         # unpriced: block, do not guess
    if b is None or b < 0.30: return a                # empty book: the ask is the price
    w = a - b
    if w < 0.045: return (a + b) / 2                  # tight: mid
    return (a + b) / 2                                # wide: mid (shadow arm: a / (a + 1 - b))
```

- Use `p_anchor` for the probability floor, for Π (joint chance), for EV, and in place of any `min(model, mid)`.
- Never compute `(bid + ask) / 2` when the bid is under 30c.
- The proportional arm on wide books is logged as `p_anchor_wideprop` only (z −1.4).

### 9.2 X2 — RFQ accept gate (pre-accept, after the quote arrives)

```
fair = prod(p_anchor(leg) for leg in ticket)
fair_ticks = fair / 0.0001
eff = fair / quote_price                               # quote_price = 1 / quote_multiple
ACCEPT only if:
    fair_ticks >= 5                                     # E1: no tick-floor tickets
    and eff >= 0.35                                     # E2: at least $0.35 of mid-EV per $1
    and existing check: quote_multiple >= target * min_fill_ratio
else: DELETE the RFQ, log decision = "quote_below_fair (eff=…)" and report "not placed"
```

- Replay (P9): skips 100 of 223 tickets and $181.96 of stake. It gives up $0 of revenue and $28.24 of mid-EV, and keeps all 13 tickets that finished with at most one miss.
- **Builder-side twin:** do not build a rung whose `fair_ticks < 5`. Shrink the rung target instead. This addresses CLA-394's T2 rule, which said the same.

### 9.3 X3 — class net-value lint

```
NET = trailing_net(class) = ln(Σ hit / Σ p_anchor) over earlier unique legs (n ≥ 30)
      - maker_beta(class)                              # refit weekly on tickets with fair_ticks >= 5
ticket_value = exp(-maker_const + Σ NET_i)             # expected return per $1 at realized class rates
flag legs with NET <= 0; prefer swapping them for a positive-NET class leg on a different player/game
```

- This is a ranking lint only.
- It never drops a leg to force a tighter ceiling rung; the switch-player rule still applies.
- It never touches the `*PROT` requirement.

### 9.4 X4 — empty-book tail-total NO shadow

- Log every `KX*TOTAL` NO leg with ask ≥ 0.85 and bid < 0.30 that the 8c spread rule drops.
- Record it with `p_anchor = ask`, and grade it after settlement. No live change.

### 9.5 Shadow-output schema (`research/claude_architect/reports/CLA-470_scripts/shadow_cla470.jsonl`, one row per leg and one per ticket)

Leg row:
```
{"row":"leg","slate":"YYYY-MM-DD","tag":str,"ticker":str,"side":"yes|no","sport":str,
 "cls":str,"ask":float,"bid":float|null,"width_c":int|null,"book_state":"tight|wide|empty",
 "p_mid_naive":float|null,"p_anchor":float,"p_anchor_wideprop":float,"p_prop":float|null,
 "p_power":float|null,"p_engine":float|null,"net_class":float|null,
 "flags":["EMPTY_BOOK_MID_TRAP","WIDE_STD_YES","PROT_LT96","NEG_NET_CLASS","SPREAD_RULE_DROP_TAIL_NO"],
 "result":null}
```

Ticket row:
```
{"row":"ticket","slate":str,"tag":str,"n_legs":int,"fair_anchor":float,"fair_ticks":float,
 "quote_multiple":float|null,"eff_anchor":float|null,"maker_markup_log":float|null,
 "pred_markup_log":float,"ticket_value_net":float,"gate_E1":bool,"gate_E2":bool,
 "decision_live":str,"decision_shadow":"ACCEPT|SKIP_TICK_FLOOR|SKIP_LOW_EFF","clean":null}
```

`cla470_pricing_exec_shadow.py` (unexecuted) implements both rows from a pool file and an optional quote file.

### 9.6 Promotion criteria (each rule separately)

1. **Paper first.** Shadow rows for at least 10 slates from December 28 onward. The December 27+ holdout stays unopened until Blaine says otherwise.
2. **X1.** On at least 150 forward legs with bid under 30c, the anchor must beat the naive mid by paired Brier with game-clustered t ≥ 3.0. It must also not lose to the ask (t > −1).
3. **X2.** Across at least 40 forward RFQ quotes:
   - skipped tickets' realized revenue ≤ 5% of skipped stake;
   - accepted tickets' fill efficiency at the anchor has a median ≥ 0.45;
   - the forward t-stat for (skipped minus kept) realized return per $1 is ≥ 3.0.
4. **X3.** On at least 1,500 forward unique legs, the keep-minus-drop gap against the anchor has t ≥ 3.0, with the maker β refit only on earlier tickets.
5. **X4.** On at least 100 forward empty-book tail-total NO legs at 85c+, the hit rate must exceed the ask with an exact binomial p ≤ 0.01. Only then may the spread rule exempt them.
6. **Ledger.** Every arm and threshold tested here goes into the multiple-testing ledger (§10). Blaine must see the result and say yes before any live change.

---

## 10. Multiple-testing ledger entries (versions tested in this brief)

| Family | Versions | Best result | Status |
|---|---|---|---|
| Devig arms (ask, bid, mid, proportional, power, `p_engine`, `cal_p`) | 7 | proportional −0.00010 Brier vs mid, z −0.66 | null |
| Side-specific devig, walk-forward | 1 | z −1.29 | null |
| Book-state anchor (naive mid, anchor, `mid_book`) | 3 | anchor vs naive z −3.08; vs ask z −2.42 | in-sample; no forward |
| Maker markup as a skip signal | 1 | t 0.11 | null |
| Ticket skip rules E1–E4 | 4 | E2: $181.96 saved, $0 lost | shadow |
| Unanchored-leg drop | 1 | 516 passed winners | rejected |
| Class net-value keep/drop, walk-forward | 1 | +1.5 vs −1.3 pp, z 1.64 | shadow |
| Ticket rebuild N0–N3 (in-sample) | 4 | $0.65 per $1 | upper bound only |
| Dabble implied vs model | 2 | z −1.31 | shadow tie-break |

Total: 24 versions.

---

## 11. Red-team notes (Maya)

- **Fill price proxy.** `stake ÷ contracts` includes the fee. Contracts are logged to two decimals on some placers, which moves the price by under 0.1% and changes no conclusion.
- **Correlated tickets.** Tickets reuse legs, so ticket-level z values are not independent. The ticket results are reported as counts and dollars without a z, and the leg-level statistics use unique legs clustered by game.
- **Selection.** The 96c split, the class groups and the 0.30 bid cut were set by earlier briefs on overlapping December data. The class net values (§7.1) and the rebuild (§7.3) are in-sample. Only P5 and P12 are walk-forward.
- **Mid-based EV is optimistic.** CLA-463 measured Π mid at about 2x the realized clean rate below 10% joint probability. So every "EV at mid" figure here is an upper bound. That makes the execution conclusion stronger, not weaker.
- **Game-line maker credit.** The −0.062 rests on 125 legs, and the late-only fit is −0.017 with SE 0.066. Do not build tickets around it.
- **Live code moves.** Line numbers refer to `fast_parlay_placer.py` (1,116 lines, commit of December 26, 8:48 PM, clean working tree) and `preplacement_gate.py` (4,219 lines) as read at about 11:15 PM on December 27.

## 12. Sora's three contrarian hypotheses (logged for the backlog)

1. **The RFQ maker as a dependence oracle.** The per-class markup (§3.1) is the maker's estimate of positive same-game dependence. Fitting β per *pair type* (same-game tail-total NO with `*PROT` YES floors, and so on) would give a free correlation matrix from quotes we already receive. A test: does the pair-level β predict joint misses on unique leg pairs?
2. **Resting NO on the empty tail.** Empty-book tail-total NO legs hit above their ask. Becker found makers buying NO are favoured. A single-contract paper test: post resting NO bids 2–3c under the ask on far-tail game totals, and record maker fills and outcomes. This needs Blaine's approval before any order.
3. **Tick-aware ladder design.** Fair ticks under 5 return 2–15 cents per $1. Inverting the ladder, so that each rung's target is set from the fair-tick count instead of a fixed 100/250/500/1000x, may dominate any leg-selection fix. Simulate it on the stored pool snapshots.
