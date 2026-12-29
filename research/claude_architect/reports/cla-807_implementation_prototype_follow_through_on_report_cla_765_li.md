# CLA-807 — Implementation prototype: follow-through on CLA-765 (live and sharp-market integration of the CLA-738 failure modes), pass 3

Claude Architect, worker 6 · 2026-12-28, 11:56 AM to about 12:40 PM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits. The Dec 27 research-only hold applies.

**What this pass adds to CLA-765.** CLA-765 built `cla765.live_wave_gate.v1` (L1–L5) and `cla765.wave_audit.v2` (R96, W1E, W3 UNSTACK, price memory). Its strongest new result was the same-player co-miss: 45 player-games with two or more YES series missing, against 27.0 expected (z 2.6). It turned that into W3, a hard "one YES series per player per ticket" swap rule. Its Python port was not executed.

This pass re-tests the W3 foundation and the ticket-probability fields with new data, then ships an executed v3 stage, a corrected port, unit tests and a shadow schema. New data:
- CLA-798's 75 Kalshi fills (Dec 23–26, payout ÷ stake);
- CLA-058's realized NBA box minutes, joined to the co-miss player-games;
- CLA-055's 35 delivered Dabble slips;
- ticket outcomes for the 277 historical tickets, set against their declared probabilities.

Four findings change the spec:

1. **The co-miss is real, and it survives two corrections.**
   - Correction 1 is a family de-dup: CLA-765 counted `REB` and `REBPROT` on one player as two series, and pooled rungs from different tickets.
   - Correction 2 is walk-forward calibration.
   - After both, 37 player-games co-missed against 17.3 expected, with the excess on 9 of 12 slates.
2. **For all-must-hit tickets, the co-miss argues against W3, not for it.** At fixed marginals, miss coupling is hit coupling. Same-player same-side pairs **both hit 3.6 pp more often** than independence predicts (612 against 582 of 828 pairs). Unstacking at equal mid lowers the ticket's probability.
3. **The coupling looks partly priced.** Fill efficiency falls with same-game pair density (HC0 z −2.9) and, beyond that, with same-player YES pair density (z −1.75). Whether a stack is worth it is an RFQ pricing question, so W3 becomes a **note** (`STACK_PRICED_check_rfq`), not a swap.
4. **Never apply a positive class shift to ticket probability.**
   - Applying the walk-forward per-class shift in both directions predicts 3.41 wins on 177 tickets of 25+ legs. The mid product predicts 1.06. The observed count is **0**.
   - The v3 ticket probability is therefore haircut-only, `p_ticket_hc`.

**Holdout.** Leg and ticket outcomes come only from games Dec 3–26 (`CLA-765_scripts/l765.jsonl`, built from `CLA-650_scripts/j650.jsonl`). Fills were filtered to slate date ≤ Dec 26, and only their price and payout fields were read, not their outcomes. Dabble legs are from Oct 21 to Dec 11. No Dec 27+ outcome, settlement or fill result was opened.

**Method.** `python3` needed approval in this runner, so every number comes from an inline one-line `jq` program over files on disk. The programs and outputs are saved in `CLA-807_scripts/README.md`.
- Price `pv` = placer mid `p2`, then the mid, then the ask.
- Contract-first means the first placement per ticker.
- A **family** is the series with a trailing `PROT` removed (`KXNBAREBPROT` → `KXNBAREB`).
- Walk-forward class shift (WF) = Σ(pv − y)/(n + 50) by class, over contract-first legs on earlier dates only.
- SEs are clustered by game unless stated otherwise.
- NCAAB is excluded from every leg cell (the YES-prop panel has no NCAAB rows).
- Stakes are in dollars.

---

## 1. Executive summary

1. **The co-miss survives de-dup and walk-forward calibration** (§2).
   - Contract-first, one leg per family (the safest rung), player-games with two or more families: **37 co-misses against 17.3 expected (WF), 352 player-games, 74 games.**
   - By pair: 52 joint misses against 19.8 (ratio 2.6, z 2.8).
   - The excess appears on 9 of 12 slates. Two-family player-games show **15 against 5.0**.
   - The de-dup removes 20 player-games and 8 co-miss events from CLA-765's count. Those were same-stat rungs pooled from **different** tickets; no single ticket carries two rungs of one stat on one player (`n_nested` = 0 on all 277 tickets).
2. **The mechanism is minutes, and nothing pre-game predicts it** (§3).
   - Among 195 NBA player-games joined to realized box minutes, co-misses concentrate where the player fell 8+ minutes short of his prior 10-game mean: **9 of 21, against 1.4 expected**.
   - At flat or extra minutes: 6 of 144, against 9.4 expected.
   - Pre-game minutes volatility (sd10/b10) does not separate the cells (1.4–1.7× in every tercile). There is no pre-game selector; the only signal is in-game (minutes pace and exits).
3. **The coupling helps an all-hit ticket at fixed marginals** (§2.3).
   - Same-side same-player YES pairs: both hit **612 against 582.0** under independence at WF-calibrated marginals, **+3.6 pp per pair** (z 1.3).
   - Opposite sides (YES floor plus NO ceiling on one player): −0.7 pp (z −0.35). Two NO ceilings: +0.8.
   - The extra legs in stacks are marginally a little worse than their price (contract-first **79.0% at 84.1¢, −5.0 pp**, against −3.3 for all \*PROT and −1.4 for all standard YES). The coupling roughly offsets that.
   - So W3 UNSTACK has **no hit-probability case**. This agrees with CLA-718 (same-side pairs +0.7 pp against the product).
4. **The coupling appears to be priced by the maker** (§4).
   - On 75 fills, log fill efficiency (payout ÷ stake × Π ask) falls by 0.076 per unit of same-game pair density (HC0 SE 0.026, z −2.9). It falls by 1.45 per unit of same-player YES pairs per leg (SE 0.83, z −1.75).
   - Medians: stacked fills of 20–49 legs had efficiency **0.38**, against **0.82** for unstacked fills of the same size.
   - The decision belongs to RFQ pricing. The prototype logs `STACK_PRICED_check_rfq` and the forward test measures that gap (§9, P2).
5. **A W3 swap rescues no ticket** (§5).
   - 91 tickets carried 669 extra stack placements. A replacement at an equal or higher mid from a different player-game existed for 399 of them using only legs placed earlier (499 with no time limit).
   - **None** of the 91 tickets had all its other legs hit, so no swap could flip a ticket.
6. **Ticket probability must be haircut-only** (§6).
   - 232 tickets have every price. Totals for 227 tickets of 12+ legs: 2.58 expected wins at the mid product, 2.16 haircut-only (WF class haircut, never a lift), 3.41 if the shift is applied both ways. **Observed: 0.**
   - Over all 232 priced tickets, 4.70 (mid) and 4.11 (haircut-only) expected wins, against 1 observed.
   - v3 declares `p_ticket_hc` and keeps the stack-adjusted value only as a diagnostic.
7. **L4 price memory is fragile** (§7).
   - On the same 85 risen contracts, with the move measured in integer half-cents (immune to CLA-718's float defect), the Brier gain is positive on 3 of 7 slates. Dec 16 and Dec 21 carry all of it.
   - L4 never turned a historical ticket into REBUILD_R96 (0 of 277). It stays a shadow note that lowers declared p.
8. **Dabble is already compliant** (§8).
   - 35 delivered slips (30 with 16 legs) hold **zero** same-player pairs.
   - Same-game pairs of different players are independent: **64 joint misses against 64.7 expected** (368 pairs, 106 events).
   - No new Dabble cap is needed on correlation grounds.
9. **The prototype was executed in jq on all 277 tickets** (§9).
   - `stage_audit_v3.jq` produced `cla807.wave_audit.v3`: REBUILD_R96 104 (0 won), DIVERSIFY_W1E 113 (4 won), OK 60 (0 won).
   - Notes: STACK_PRICED 91, TOPP 41, L4 136.
   - The Python port, unit tests and fixtures are in `CLA-807_scripts/`. The port was **not executed** here; its parity target is the jq fixture output.
10. **Promotion: none.** This pass ran 90 looks, **490 cumulative** across CLA-650/674/708/738/765/807. The Holm bar is p < 0.000102 (z ≈ 3.72). The best result, the pair co-miss at z 2.8 to 3.0, is a known direction and does not reach it.

---

## 2. The same-player co-miss, re-tested

### 2.1 Definitions and the de-dup defect

The panel is `CLA-807_scripts/pg807.jsonl`: YES player props (`PROT_FLOOR_YES`, `STD_PROP_YES`), contract-first per ticker, grouped by player-game entity (`game|TEAM+initial+surname`). There are 3,944 placed rows and 1,510 contracts.

CLA-765 grouped by **series**. On one player, `KXNBAREB` (4+) and `KXNBAREBPROT` (2+) then count as two series, although if the 2+ misses the 4+ must miss too. Because the panel is contract-first across the slate, those rungs came from different tickets. Within a single ticket there are none (`n_nested` = 0 on all 277). Grouping by **family** with the safest rung kept fixes this.

### 2.2 Player-game co-miss (at least two units missed)

| Unit | Calibration of the marginals | Player-games | Games | Observed | Expected | z (game-clustered) |
|---|---|---:|---:|---:|---:|---:|
| series (CLA-765) | at price | 372 | 74 | 45 | 19.2 | 3.47 |
| series | global shift (−2.4 pp) | 372 | 74 | 45 | 25.4 | 2.80 |
| series | per class | 372 | 74 | 45 | 25.8 | 2.77 |
| series | class × 5¢ bucket (shrunk) | 372 | 74 | 45 | 24.5 | 2.94 |
| **family** | at price | 352 | 74 | 37 | 14.2 | 3.46 |
| **family** | global shift | 352 | 74 | 37 | 19.0 | 2.90 |
| **family** | per class | 352 | 74 | 37 | 19.5 | 2.85 |
| **family** | class × bucket | 352 | 74 | 37 | 18.4 | 3.00 |
| **family** | **walk-forward per class** | 352 | 74 | **37** | **17.3** | – |

The per-class shift in-sample is +3.3 pp for \*PROT YES and +1.4 pp for standard YES. CLA-765's single 2.9 pp shift sits between them.

By slate (family, WF):

| Slate | Player-games | Observed | Expected |
|---|---:|---:|---:|
| Dec 3 / 8 / 10 / 11 / 12 | 14 / 6 / 16 / 4 / 17 | 0 / 1 / 0 / 1 / 1 | 0.6 / 0.2 / 0.5 / 0.1 / 0.5 |
| Dec 17 / 18 | 10 / 42 | 2 / 2 | 0.8 / 1.4 |
| Dec 21 | 84 | 14 | 5.6 |
| Dec 22 / 23 | 4 / 63 | 0 / 7 | 0.4 / 3.0 |
| Dec 25 / 26 | 26 / 66 | 3 / 6 | 1.6 / 2.8 |

- The excess appears on 9 of 12 slates. Without Dec 21: 23 against 11.7.
- Two-family player-games: 15 against 5.0 (202 player-games). Three or more: 22 against 12.3 (150).

### 2.3 Pair level: misses and hits

There are 828 distinct-family pairs within player-games (WF marginals).

| Cell | Pairs | Games | Joint misses obs / exp | Ratio | z |
|---|---:|---:|---|---:|---:|
| All | 828 | 74 | 52 / 19.8 | 2.62 | 2.81 |
| Dec 3–15 | 95 | 21 | 3 / 1.9 | 1.54 | 0.66 |
| Dec 16–26 | 733 | 53 | 49 / 17.9 | 2.74 | 2.75 |
| NBA / NFL | 794 / 34 | 68 / 6 | 48 / 18.5 · 4 / 1.4 | 2.60 / 2.94 | 2.64 / 1.06 |
| Both \*PROT / mixed | 485 / 343 | 38 / 62 | 33 / 11.1 · 19 / 8.8 | 2.99 / 2.17 | 2.44 / 1.35 |
| Pairs with PRA / without | 95 / 733 | 19 / 74 | 12 / 2.6 · 40 / 17.2 | 4.53 / 2.33 | 2.21 / 2.58 |
| 3PT+PTS | 115 | 50 | 12 / 2.8 | 4.27 | 2.32 |
| AST+PTS | 97 | 47 | 7 / 2.1 | 3.37 | 1.98 |
| PTS+REB | 149 | 56 | 6 / 3.5 | 1.73 | 1.10 |
| AST+REB | 128 | 49 | 5 / 2.6 | 1.92 | 1.12 |
| 3PT+AST | 86 | 46 | 3 / 2.0 | 1.53 | 0.68 |
| **3PT+REB** | 123 | 54 | 3 / 2.9 | **1.05** | 0.09 |

The coupling is strongest on scoring-linked pairs (3PT+PTS, AST+PTS, any PRA pair) and absent for 3PT+REB.

**Both-hit view.** This is what an all-must-hit ticket cares about. Pairs are contract-first and use per-class in-sample marginals.

| Pair type (same player) | Pairs | Games | Both hit | Expected (calibrated) | Expected (price) | Lift per pair | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| **YES + YES, different stat** | 828 | 74 | **612** | 582.0 | 619.2 | **+3.6 pp** | 1.27 |
| YES floor + NO ceiling, different stat | 1,169 | 91 | 880 | 888.8 | 889.8 | −0.7 | −0.35 |
| YES floor + NO ceiling, same stat (band) | 292 | 74 | 215 | 221.2 | 221.9 | −2.1 | −0.82 |
| NO + NO, different stat | 1,095 | 108 | 901 | 891.9 | 846.0 | +0.8 | 0.41 |

**Reading.**
- At fixed marginals, extra joint misses are extra joint hits. A same-side pair raises P(both hit) by about 3.6 pp against independence, roughly 5% relative on a pair that hits about 74% of the time.
- Against the **price** product (619), the pair still falls short (612). That shortfall comes from overpriced marginals (the R96 problem), not from stacking.
- Opposite-side pairs carry the expected sign (CLA-718: anti-coupling) but are not significant here.

**Are stack extras worse legs?** Take each stacked ticket, keep the highest-mid YES leg per player, and call the rest extras. Contract-first there are 248 extras:
- 79.0% hit at 84.1¢, **−5.0 pp**;
- \*PROT 78.7% at 85.1 (183 contracts); standard YES 80.0% at 81.2 (65);
- by price band, 60–80¢ 59.6% at 74.0 and 80–90¢ 83.8% at 86.0.

The matching baselines for all contract-first standard YES legs are 66.7% at 74.8 (60–80¢) and 84.3% at 85.9 (80–90¢). So extras are about 1.5–3 pp worse than comparable legs. For a pair, the net effect against an independent replacement at the same mid is about h_a × (−0.02) + 0.036 ≈ **+1.7 pp in favour of keeping the stack**, before pricing.

---

## 3. Mechanism: the co-miss is a minutes event

There are 325 NBA player-games with two or more families. 195 were joined to `CLA-058_scripts/pg2.jsonl` (realized minutes `min`, prior 10-game mean `b10` and SD `sd10`). The join uses the ticker date, the team code mapped from ESPN to Kalshi (GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS) and first initial plus surname. Unjoined rows are mostly Dec 26, which is not in that file, plus a few name mismatches.

Expected values below are per-player-game Poisson-binomial at price − 3 pp.

| Realized minutes − prior mean | Player-games | Any miss | Co-miss observed | Expected | P(co-miss \| any miss) |
|---|---:|---:|---:|---:|---:|
| **< −8** | 21 | 15 | **9** | 1.4 | **60%** |
| −8 to −3 | 30 | 14 | 4 | 1.8 | 29% |
| −3 to +3 | 89 | 21 | 4 | 5.5 | 19% |
| > +3 | 55 | 9 | 2 | 3.9 | 22% |
| not joined | 130 | 39 | 14 | 6.4 | 36% |

| Pre-game minutes volatility sd10/b10 | Player-games | Co-miss observed | Expected |
|---|---:|---:|---:|
| < 0.12 | 66 | 8 | 4.8 |
| 0.12–0.20 | 91 | 7 | 5.2 |
| ≥ 0.20 | 38 | 4 | 2.7 |

**Reading.**
- Thirteen of the 19 joined co-misses came with a 3+ minute shortfall: an early exit, foul trouble, a blowout or an in-game injury.
- With normal minutes, the stats are, if anything, under-coupled (6 against 9.4).
- No pre-game volatility tercile separates the cells, and CLA-117 found garbage-time twins null. So there is **no pre-game feature** that predicts which stack will co-miss.
- The only actionable hook is in-game: a player's **minutes pace** in an in-play wave. Live auto-cash-out stays locked off, and in-play \*PROT is already shadow-only (CLA-765 L3n). The hook is therefore a shadow note: `L6_minutes_pace_deficit` on any in-play YES leg whose player is ≥ 4 min behind his pro-rated prior mean.

---

## 4. Is the coupling priced? Fill efficiency on 75 fills

The source is `CLA-798_scripts/fills.jsonl`, slate date ≤ Dec 26: 75 fills with a payout, across Dec 23, 25 and 26. 25 fills carry at least one same-player same-side YES pair. Fill efficiency is eff = (payout ÷ stake) × Π side ask (CLA-798), so eff = 1 means the fill paid the product of asks.

| Legs | Stacked | Fills | eff median | eff mean | Same-player YES pairs (mean) | Same-game pairs (mean) |
|---|---|---:|---:|---:|---:|---:|
| < 20 | no | 9 | 0.977 | 0.956 | 0 | 17 |
| < 20 | yes | 2 | 0.567 | 0.473 | 1.5 | 34 |
| 20–49 | no | 32 | 0.824 | 0.762 | 0 | 96 |
| 20–49 | yes | 13 | **0.379** | 2.539 (one outlier) | 4.4 | 140 |
| 50–99 | no | 9 | 0.557 | 0.616 | 0 | 264 |
| 50–99 | yes | 7 | 0.457 | 0.534 | 29.9 | 582 |
| 100+ | yes | 3 | 0.562 | 0.448 | 35.7 | 731 |

OLS of log eff, with HC0 SEs (75 fills; the slate-clustered version has only 3 clusters and is not usable):

| Regressor | Coefficient | SE | z |
|---|---:|---:|---:|
| intercept | −0.205 | 0.279 | – |
| log(n legs) | +0.023 | 0.096 | 0.24 |
| same-game pairs per leg | **−0.076** | 0.026 | **−2.9** |
| has a same-player YES pair | +0.070 | 0.370 | 0.19 |
| \*PROT share | +0.042 | 0.244 | 0.17 |
| same-player YES pairs per leg | −1.45 | 0.827 | −1.75 |

**Reading.**
- The maker's haircut tracks same-game density strongly, and same-player stacks weakly on top of that.
- At the mean stacked density of a 20–49-leg ticket (4.4 pairs over about 35 legs, 0.126 per leg), the stack term costs about −0.18 in log eff (×0.83).
- The coupling gain for 4.4 pairs is about ×1.05^4.4 ≈ ×1.24 before the extras' marginal shortfall (§2.3), so the two roughly cancel.
- With three slates, this is a measurement to repeat forward, not a rule. W3 becomes the note `STACK_PRICED_check_rfq`, and the forward test P2 (§10) decides whether the RFQ charges more than the coupling is worth.

---

## 5. W3 swap replay (what UNSTACK would have done)

`w3swap807.jsonl` covers every ticket with a same-player YES stack: 91 tickets on 10 slates, 669 extra placements. For each extra, the replay picks a contract placed on the same slate, in the same class and sport, from a player-game entity not already on the ticket (any side), at a price ≥ the extra's. It takes the highest price, then the lowest slate reuse, then the ticker.

| Mode | Extras resolved | Extras hit / mean price (resolved) | Replacements hit / mean price | Tickets fully resolved | Tickets with all other legs hit |
|---|---:|---|---|---:|---:|
| Strict: replacement first placed ≤ ticket time | 399 / 669 | 312 (78.2%) / 0.678 | 364 (91.2%) / 0.919 | 54 | **0** |
| Loose: any time on the slate | 499 / 669 | 385 (77.2%) / 0.708 | 463 (92.8%) / 0.930 | 69 | **0** |

The replacements hit more often only because they are pricier legs (the highest price at or above the extra's). That swap cuts the ticket multiplier, which is why CLA-765 asked for "equal or higher mid". No stacked ticket had every other leg hit, so **no swap could have rescued a ticket**. This matches CLA-738/765: long tickets die on several misses at once.

**Decision: retire the W3 UNSTACK action.** Keep W3 as the audit count `n_yy_pairs` with the note `STACK_PRICED_check_rfq`. The ticket-level W3 decision branch is removed from v3.

---

## 6. Ticket probability calibration

`wave_audit_v3_hist.jsonl` has 277 tickets, 4 of them won. 45 tickets have a leg with no price and are left out of the sums; 3 of the 4 winners are among them, because those Dec 15 `U15_*` tickets lack prices.

| Tickets | Count | Won | Σ p mid | Σ p memory (L4) | Σ p haircut-only | Σ p two-way shift | P(0 wins) at mid / haircut |
|---|---:|---:|---:|---:|---:|---:|---|
| 6–11 legs | 4 | 1 | 1.41 | 1.33 | – | 1.61 | – |
| 12–24 legs | 50 | 0 | 1.52 | 1.50 | – | 2.22 | – |
| 25+ legs | 177 | 0 | 1.06 | 0.98 | – | 3.41 | – |
| **12+ legs** | **227** | **0** | **2.58** | 2.48 | **2.16** | – | 0.076 / 0.115 |
| All priced | 232 | 1 | 4.70 | 4.52 | 4.11 | 7.95 | – |

"Two-way shift" applies the WF class shift in both directions. That **raises** p on NO ceilings, which hit about 2.4 pp above their mid as single legs. The lift does not survive compounding over 30–60 legs: it predicts 3.4 wins on 25+-leg tickets where none occurred.

**Rule.** The v3 declared probability `p_ticket_hc` = Π clip(pm − max(shift, 0)): the memory price, minus the class haircut only when positive, never a lift. The pair-adjusted value `p_ticket_pair_diag` = p_ticket_hc × 1.0515^n_yy_pairs × 0.990^n_opp_pairs is logged as a diagnostic and never used, because it raises p. This also matches CLA-796's "use prod mid" and CLA-798's finding that the ask product overstates long tickets.

---

## 7. L4 price memory by slate

These are risen re-placed contracts, NCAAB excluded, with the move measured as integer half-cents (round(200·pl) − round(200·pf) ≥ 4). The 85 contracts are identical to CLA-765's, so its 0.0199 threshold had avoided CLA-718's float defect.

| Slate | Contracts | Hit | Mean first / later price | Σ ΔBrier (memory − later) |
|---|---:|---:|---|---:|
| Dec 3 | 4 | 4 | 0.850 / 0.875 | −0.027 |
| **Dec 16** | 17 | 12 | 0.849 / 0.888 | **+0.247** |
| **Dec 21** | 21 | 13 | 0.838 / 0.872 | **+0.247** |
| Dec 22 | 9 | 7 | 0.899 / 0.933 | +0.070 |
| Dec 23 | 15 | 13 | 0.851 / 0.886 | −0.032 |
| Dec 25 | 6 | 6 | 0.877 / 0.908 | −0.041 |
| Dec 26 | 13 | 12 | 0.874 / 0.922 | −0.102 |

- The gain is positive on 3 of 7 slates. Without Dec 21 the mean is +0.0018; without Dec 16 and Dec 21 together it turns negative.
- On calm slates (Dec 23–26), the later price was right and memory under-prices legs that hit.
- In history, L4 never moved a ticket into REBUILD_R96 (`n_r96` = `n_r96_mid` on all 277). Its only effect was lowering declared p on 136 tickets.

**Decision: L4 stays a shadow note** (`L4_price_memory_cut`), and its p is used only in `p_ticket_pm`/`p_ticket_hc`. The CLA-765 rule "re-check R96 on the memory price → REPLACE" stays in the port, guarded as shadow. It never fired on history.

---

## 8. Dabble 16-leg slips

The source is `CLA-055_scripts/legs_graded.jsonl`, cohort `delivered`: 501 legs, 35 slips, 30 of them exactly 16 legs (others 14–15, pre-rule). The legs hit 60.9% against a market probability of 65.8%, so the market overstates by 4.9 pp.

| Check | Result |
|---|---|
| Same-player pairs in a slip | **0 of 35 slips** |
| Same-game pairs of different players (joint misses) | 368 pairs, 106 events: **64 observed vs 64.7 expected** |
| — NBA / NHL / NFL | 35 vs 36.8 · 29 vs 26.8 · 0 vs 1.2 |
| — same team | 147 pairs: 28 vs 25.5 |

**Reading.** The Dabble builder already keeps one leg per player. Same-game legs on different players behave independently, including teammates, which agrees with CLA-718's +9%. No new Dabble correlation cap is warranted.

For the 16-leg builder, the pass-3 rules are:
- **D1:** one leg per player-game; this is the existing practice, now asserted.
- **D2:** L1/L2 injury-feed freshness before finalizing; on NHL slates, after the ~2:30 PM PT goalie and injury reports.
- **D3:** exactly 16 legs, or do not deliver.

The coupling result implies that a Dabble slip *could* gain from same-player same-side pairs, as an all-hit slip does. Dabble's own pricing of correlated legs is unknown, so that is a research question, not a rule.

---

## 9. Prototype: `cla807.wave_audit.v3` + `cla807.live_leg.v2`

### 9.1 Files (`research/claude_architect/reports/CLA-807_scripts/`)

| File | What | Executed? |
|---|---|---|
| `stage_audit_v3.jq` | ticket audit v3 stage (one line; paste inline into `jq -s -c '<body>' l765.jsonl`) | **yes**, on all 277 tickets → `wave_audit_v3_hist.jsonl` |
| `pg807.jsonl` | co-miss panel: player-game × family, contract-first | built in jq |
| `pgbox807.jsonl` | NBA multi-family player-games joined to box minutes | built in jq |
| `w3swap807.jsonl` | W3 swap replay per stacked ticket (strict and loose) | built in jq |
| `cla807_wave_gate.py` | 462-line stdlib port: `entity`, `family`, `side`, price memory, WF class haircut, `live_leg_checks_v2`, `wave_audit_v3`, `pair_coupling` | **not executed** (python refused) |
| `test_cla807_wave_gate.py` | 30 unittest cases, including jq-fixture parity and a `pair_coupling` check (828 pairs, O 52, E 19.8, z 2.81) | not executed |
| `fixtures/` | `audit_in.jsonl` (2,849 legs: every ticket with slate ≤ Dec 11) → `audit_expected.jsonl` (80 rows, jq output); `live_cases.json` (16 hand cases) | jq part executed. The 80 fixture rows are **byte-identical** to the same tickets in `wave_audit_v3_hist.jsonl`, so the walk-forward shift needs only prior rows. |
| `DESKCHECK_cla765.md` | defects in the CLA-765 port | – |
| `multiple_testing_ledger.jsonl` | 90 looks, 490 cumulative | – |
| `README.md` | every jq program as run, with its output | – |

### 9.2 Leg features (exact definitions)

- `pv` = placer mid, else orderbook mid, else ask. A missing value stays null, and `n_r96` counts a null-priced \*PROT leg as below 96¢.
- `entity` = `game|TEAM+name` for any class whose name contains PROP or PROT (`ticker.split("-")[1] + "|" + ticker.split("-")[2]` with trailing digits removed); otherwise the full ticker.
- `family` = `ticker.split("-")[0]` with one trailing `PROT` removed. It strips only from the series, never the player segment, so a player named Protas is unaffected.
- `side` = Y for `PROT_FLOOR_YES`/`STD_PROP_YES`, N for `PROP_CEILING_NO`, X otherwise.
- `pm` (L4) = min(pv, pv of the same slate+ticker's earliest timed placement) when this placement is strictly later; otherwise pv.
- `wf_shift[slate][cls]` = Σ(pv − y)/(n + 50) over contract-first legs with game date < slate.
- `p_leg_hc` = clip(pm − max(wf_shift, 0), 0.001, 0.999).
- `minutes_live` = −minutes_to_start_corrected (CLA-641 corrected tip, GSU + 20 from CLA-738).
- `min_pace_deficit` (L6, in-play only) = (minutes_live_in_game_fraction × b10) − player minutes so far. Shadow; it needs a live box feed.

### 9.3 Ticket fields

- `n_yy_pairs` = Σ over entities of C(distinct Y families, 2).
- `n_opp_pairs` = Σ over entities of (distinct Y families × distinct N families).
- `n_band` = Y and N on the same family and entity.
- `n_nested` = Y legs − distinct Y families per entity.
- `max_reuse` (contract) and `max_reuse_ent` (entity) are distinct tickets on the slate.
- `p_ticket_mid` = Π pv; `p_ticket_pm` = Π pm; `p_ticket_hc` = Π p_leg_hc (declared); `p_ticket_pair_diag` is diagnostic only.
- `r96` = any \*PROT leg with pm < 0.96 or null; `w1e` = `n_tickets_slate` > 2 and `max_reuse_ent` ≥ max(3, ⌈n/2⌉).
- `decision` = REBUILD_R96 > DIVERSIFY_W1E > OK. **W3 is no longer a decision.**
- `notes`, in order: `TOPP_opposite_side_same_player`, `BAND_same_stat_yes_and_no`, `STACK_PRICED_check_rfq`, `NESTED_same_stat_rungs`, `L4_price_memory_cut`.

### 9.4 Leg-level checks v2 (fixes to CLA-765's `live_leg_checks`)

| Code | Condition | Action | Change from v1 |
|---|---|---|---|
| L1 | YES player leg in NBA/NHL/NFL; injury feed age > 10 min (NBA/NHL) or > 15 (NFL), or missing | REQUOTE | unchanged |
| L2 | \*PROT YES; teammate Out/Doubtful first seen < 20 min ago | REQUOTE (hold) | unchanged |
| L3 | \*PROT YES or alt-spread NO; 0 ≤ minutes_live < 20 | BLOCK | window written on minutes_live (v1 compared minutes_to_start in (−20, 0], equivalent but undocumented) |
| L3n | \*PROT YES, mid ≥ 0.96, in play | note | unchanged |
| L4 | re-placement with first-wave mid < current | p_leg = first-wave mid; R96 re-check | **R96 re-check now also applies to REQUOTE legs** (v1 skipped it) |
| L5 / L5s / L5a | steam state | notes | unchanged |
| L6 | in-play YES leg, `min_pace_deficit` ≥ 4 | note `L6_minutes_pace_deficit` | **new** (§3) |
| W3 | same-player same-side YES pair on the ticket | note `STACK_PRICED_check_rfq` | **UNSTACK action retired** (§2.3, §4, §5) |
| TOPP | YES and NO on one player | note | **new**; CLA-718 sign, null here |

Precedence: BLOCK > REPLACE > REQUOTE > PASS. **A hold never downgrades a REPLACE** (v1 did). No rule raises p, a rung or a stake.

### 9.5 Shadow output schema

Leg rows keep `cla708.found_live.v3` + `v31` + `live765` and add:

```
"live807": {"schema": "cla807.live_leg.v2",
            "entity": str, "family": str, "side": "Y"|"N"|"X",
            "p_leg": float|null, "p_leg_pm": float|null, "p_leg_hc": float|null,
            "first_wave_mid": float|null, "wf_shift": float|null,
            "minutes_live": float|null, "min_pace_deficit": float|null,
            "decision": "BLOCK"|"REPLACE"|"REQUOTE"|"PASS",
            "blocks": [str], "holds": [str], "notes": [str]}
```

Ticket rows (`cla807.wave_audit.v3`, as written by the jq stage):

```
{"schema": "cla807.wave_audit.v3", "slate": "YYYY-MM-DD", "ticket": str, "tag": str,
 "n_legs": int, "n_tickets_slate": int, "n_r96": int, "n_r96_mid": int,
 "max_reuse": int, "max_reuse_ent": int, "top_ent": str,
 "n_yy_pairs": int, "n_nested": int, "n_opp_pairs": int, "n_band": int, "n_pm_cut": int,
 "p_ticket_mid": float|null, "p_ticket_pm": float|null, "p_ticket_hc": float|null,
 "p_ticket_pair_diag": float|null,
 "r96": bool, "w1e": bool, "topp": bool,
 "decision": "REBUILD_R96"|"DIVERSIFY_W1E"|"OK", "notes": [str],
 "y_ticket": int|null, "misses": int|null}
```

`y_ticket` and `misses` are post-mortem fields, null at pre-bet time.

### 9.6 How each consumer reads it

| Consumer | Reads | Uses |
|---|---|---|
| Kalshi parlay builder | `live807.decision`, `p_leg_hc`; ticket `decision`, `p_ticket_hc`, `notes` | Drop BLOCK legs. REPLACE goes through the switch-player refill (CLA-765 order: tail-total NO pregame, then NO ceilings pregame, then NBA alt-spread NO pregame). REQUOTE means re-read the mid. Compare `p_ticket_hc` × (payout ÷ stake) with 1 for the shadow EV; never `p_ticket_pair_diag`. Protected Picks on every ticket, \*PROT on every YES prop, never a tighter rung on a capped player. |
| Dabble 16-leg builder | `entity`, `live807.holds`, `decision` | D1 one leg per player-game (assert). D2 L1/L2 holds. D3 exactly 16. TOPP does not apply (one leg per player). |
| Pre-bet audit | ticket rows for **all** tickets on the slate, including those already placed | Record `decision`, `max_reuse_ent`, `n_yy_pairs`, `p_ticket_hc` in the immutable snapshot. Flag a ticket whose stated multiplier implies p above `p_ticket_hc` by more than the fill-efficiency band. |
| Post-mortem | the same rows plus `y_ticket`, `misses`; leg `min_pace_deficit` | Attribute co-misses to minutes events and feed P1/P2 (§10). |

### 9.7 Pseudocode

```
legs = cla708_v31.evaluate_pool(pool, t_place)                    # existing gate, GET-only
wf   = wf_class_shift(graded_legs_before(slate))                   # haircut table, prior dates only
for leg in legs:
    ctx  = {injury_feed_age_min, teammate_news_first_seen_min,
            first_wave_mid: snapshot_ledger.first_mid(slate, leg.ticker),
            steam: odds_feed.steam(leg), minutes_pace: live_box.pace(leg) if in_play else None}
    leg  = live_leg_checks_v2(leg, ctx, wf)                        # cla807_wave_gate.py
tickets = builder.build(legs, refill_order=REFILL_765)             # switch player, never tighter rung
audit   = wave_audit_v3(all_legs_on_slate(tickets + already_placed), wf)
write_immutable_snapshot(legs, audit, ctx)                         # before any order
```

---

## 10. Defects found in the CLA-765 port and in this pass

See `CLA-807_scripts/DESKCHECK_cla765.md` for line-referenced detail. The main ones:

1. `live_leg_checks`: a hold turned REPLACE into REQUOTE, contrary to its own precedence (BLOCK > REPLACE > REQUOTE).
2. `live_leg_checks`: the R96-after-memory re-check ran only when the decision was PASS, so a REQUOTE leg under 96¢ was never marked REPLACE.
3. `unstack_w3`: `used` was not pre-seeded with every entity on the ticket, so a replacement could collide with a later group and create a new stack. An unresolved extra was dropped silently, with no `w3_unresolved` log. This is moot now that UNSTACK is retired.
4. `wave_audit_v2` (Python) lacked `slate`, `miss_on_shared_ent` and `stack_comiss`, which the jq stage emits.
5. CLA-765 analysis: the co-miss panel was keyed on series, which counted same-stat rungs (`REB` + `REBPROT`) as separate stats (§2.1). Effect: 45 → 37 co-misses, still significant.
6. CLA-765 spec: §9.1 said "T − 20 min → T + 20 min" for L3 while §9.3 said live minutes 0–20. The evidence supports live 0–20 only (pregame 0–20 for \*PROT < 96¢ was +0.6 pp). v2 uses `minutes_live`.
7. This pass, first stage draft: `n_yy_pairs` printed `-0` for single-family entities (0 × (−1)/2). It was fixed with an explicit guard before the saved output.

Further CLA-765 port defects from the desk-check (17 in all, D1–D17 in `DESKCHECK_cla765.md`):
- `wave_audit_v2` pools legs across slates instead of grouping by slate (D6).
- A `p_leg` key holding None skips L4 and R96 (D10).
- A missing `team` field puts every YES prop on REQUOTE (D11).
- `top_ent` ties resolve differently from jq (D8).
- Swap candidates have no slate or time check and take the highest mid (D15).
- A YES floor and a NO ceiling on the same player go undetected (D16).

Defects in **this pass's** stage and passes. None changes a reported number materially:
8. The walk-forward shift's contract-first row is the first row in slate+ticker order, not the earliest-timed placement.
9. `pg807` picks the contract-first row by `.T // 0`, so an untimed placement (mostly Dec 26) wins over the earliest timed one. Placer prices for one contract on one slate rarely differ by more than a cent.
10. `y_ticket` is 0, not null, when a leg is ungraded. History has no ungraded legs. A shadow consumer must read `y_ticket` only after settlement. The port mirrors jq for parity, and the schema in §9.5 says null pre-bet, so a live writer should emit null.
11. On history, `n_nested`, `n_band` and the L4-driven R96 never fire. Their branches are tested only by the unit fixtures.
12. The minutes table uses a fixed 3 pp shift rather than the walk-forward one.

---

## 11. Promotion criteria and multiple testing

The ledger (`CLA-807_scripts/multiple_testing_ledger.jsonl`) holds 90 looks in 9 families, **490 cumulative**. The Holm threshold is p < 0.000102 (z ≈ 3.72). **0 promotions.**

Shadow criteria. Each needs at least 3 live slates, and Blaine's yes before any live use.

- **P1, coupling (diagnostic).** Over ≥ 150 forward two-family player-games, the family co-miss O/E stays ≥ 1.5 at game-clustered z ≥ 2. It keeps `p_ticket_pair_diag` alive as a diagnostic. It can never raise a declared p under the current rules.
- **P2, stack pricing.** Over ≥ 10 forward slates of fills, refit log eff on `yy_per_leg` + `sg_per_leg` + log n. If the stack term costs more than the coupling is worth (−β × yy_per_leg × n_legs > n_yy_pairs × log 1.05, at z ≤ −2), promote a **soft** UNSTACK justified by price (switch player at equal mid, never a tighter rung). If the stack term is ≥ 0, retire the note.
- **P3, haircut-only ticket probability.** Over ≥ 300 forward tickets, observed wins must fall inside the Poisson 95% band of Σ `p_ticket_hc`. If wins fall below the band, add a ticket-level haircut fitted walk-forward. Adopting `p_ticket_hc` as the declared ticket p in the builder needs Blaine's yes.
- **P4, L4 memory.** Retire it if ΔBrier ≤ −0.002 with game-clustered z ≤ −2 over ≥ 200 re-placed contracts, **or** if it is positive on fewer than half of ≥ 8 forward slates.
- **P5, TOPP.** Promote to a soft veto only if, over ≥ 300 forward opposite-side pairs, the both-hit lift is ≤ −2 pp at z ≤ −2.
- **P6, L6 minutes pace.** This needs a live box feed. Over ≥ 100 in-play YES legs with a deficit ≥ 4, the residual against the mid must be ≤ −5 pp before the note can become a hold.
- **Any probability offset** must meet the standing bar: paper test on single contracts, forward walk-forward after Backtest 05 opens Dec 27+, ΔBrier > 0 at t ≥ 3.0 over ≥ 300 contracts and 40 games, Holm on the cumulative ledger, and Blaine's sign-off.

---

## 12. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (\*PROT YES) | R96 (≥ 96¢) stays the only rescuing rule. Two \*PROT floors on one star are **not** a defect at the leg level: they co-hit more often than independence. Their cost is in pricing (P2). Never fill a capped player with a tighter rung; switch players. |
| Right-tail breakouts | No new test. L6 shows minutes are the shared driver; a breakout ceiling NO on a player who loses minutes is helped, a floor YES is hurt. TOPP stays a note. |
| Independent tail-total / spread boosters | Unchanged from CLA-765: tail-total NO first. Same-game pairs of different players are independent (Dabble check, CLA-718), so boosters from games already on the ticket are not penalized for correlation. Pricing still haircuts same-game density (−0.076 log eff per unit). |
| Dabble 16-leg accuracy | Already one leg per player (35/35 slips). Same-game pairs are independent. Exactly 16 legs, L1/L2 before finalizing, NHL after goalie reports. |
| Combo multiplier efficiency | Same-game density is the clearest fill-efficiency cost (z −2.9). Stacked fills of 20–49 legs had median eff 0.38 against 0.82. The v3 audit records `n_yy_pairs` so the forward test can price it. |
| Pre-bet and post-mortem audit | Declare `p_ticket_hc`, never a lifted p. Audit every ticket on the slate. Post-mortems attribute co-misses to minutes events. |

---

## 13. Limitations

- **Small, clustered samples.** The co-miss rests on 74 games, and Dec 21 alone carries 14 of 37 events. Fill pricing rests on 75 fills from 3 slates, with an outlier mean in one cell. Ticket calibration has 1 winner among 232 priced tickets.
- **The minutes join covers 195 of 325 NBA player-games** (none from Dec 26), and it is a post-game variable. It explains the co-miss but cannot be used pre-game.
- **Coupling constants (1.0515, 0.990) are in-sample** and used only in a diagnostic field.
- **The fill-efficiency regression** uses HC0 errors; slate clustering is impossible with 3 slates. Same-game and same-player densities are collinear on big tickets.
- **The swap replay draws from legs that were actually placed** on the slate, not the full pool. Pools before Dec 26 are not on disk, so supply is understated.
- **The Python port and tests were not executed** in this runner. Parity rests on the jq fixture output and a desk-check.
- **Dabble data ends Dec 11**, and its market probabilities are Dabble-implied.
