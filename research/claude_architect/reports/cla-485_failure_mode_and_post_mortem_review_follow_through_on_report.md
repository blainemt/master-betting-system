# CLA-485 — Follow-through on CLA-454 (Failure-mode and post-mortem review: §3 Live RFQ multiplier experiments)

Author: Claude Architect (Worker 2), Dec 27, 2026, 23:27–23:50 PT. Research only. No bet, quote, RFQ, order, database or production file was touched. Dec 27+ **results** stayed sealed: no `leg_grades` row and no outcome field dated Dec 27 or later was read. Dec 27 placement fills (price, posted multiple, leg count, stake) were read once as a forward pricing test; they carry no game outcome (§4.2).

## Executive summary

CLA-454 proposed six shadow rules. This follow-through re-tested its three load-bearing claims with sharper counterfactuals and with 22 fresh Dec 27 fill pairs. Two claims need correcting, one holds up, and one fix gets a cleaner form.

1. **CLA-454's realized "rescue" counts are not significant once tickets are clustered by slate.**
   - Re-tested on its own 302 tickets (36 slates), no rule's extra realized wins reach t = 3. V_PROT96 (+12 wins) has t = 1.58 and CAP_20 (+7) has t = 2.91.
   - All 12 V_PROT96 rescues came from collapsing a ticket to 1–20x posted, with a median of about 3x after the cut. None was a 100x+ ticket that survived.
   - The large t-stats CLA-454's table implies for the payout-neutral trims (expected $ back, t ≈ 4.5) are model-internal: curve × walk-forward leg p. They are not realized results.
2. **The like-for-like `*PROT` YES < 96c swap (R4′) is the real hit-rate fix, but it is about 5x on long tickets, not a rescue machine.**
   - Each R4 leg is replaced by a compliant same-slate leg at the same ask (±2c), which keeps the payout.
   - Dec 16–26: 85 tickets carried 1,898 R4 ticket-legs. They hit 82.2% against an 89.0% ask.
   - The compliant pool at matched asks hit 90.2%. The placebo (a random R4-class leg) hit 82.7%.
   - Counterfactual expected wins: **5.54 with the swap, 3.98 with the placebo, 0 actual.**
   - On tickets posted at 100x+ (the product Blaine asks for), the numbers are 0.57 against 0.11 and 0 (×5.2). Expected dollars are $474.84 against $28.22, on $129.19 staked. That figure is heavy-tailed: three tickets carry $350 of the $595 total.
   - Compliant legs at 80–96c were calibrated in both periods: +0.3 pp before Dec 16 (2,063 unique legs, 25 slates; Brier at ask 0.0998) and +0.5 pp after (1,577 legs; Brier 0.0942). R4 legs ran −6.1 pp (642 legs; Brier 0.148).
3. **CLA-454's R1 ("the 1,000x rung is dominated, payout plateaus near 816x") is wrong as a rung rule and right as a posted-multiple rule.**
   - In 30 nested rung pairs from the same wave (Dec 12–26), the higher rung paid a median 2.0x the lower rung's fill. All 16 steps into the 1,000x rung paid 1.33–3.0x more.
   - The Dec 27 forward fills agree. Where the 500x rung was posted at 1,800x or less, the 1,000x rung paid 1.78–3.40x as much.
   - The fill stayed flat only when both rungs were already **posted beyond about 3,000x**. In the three Dec 27 `PROT_A`/`PROT_B`/`PROT_C90` families, the 500x→1,000x step added 5–12 legs for a fill ratio of 0.84–1.05.
   - All 7 Dec 27 tickets posted above 3,000x filled at 467–1,038x net (median 492x = 19 ticks), at posted multiples of 5,000–38,000x.
   - **Fix R1′:** never build any rung past a posted knee K ≈ 3,000x. That includes the top rung, which today takes every eligible leg (`fast_parlay_placer.py:484-486`, unchanged since `c3203d137`).
4. **Every rung step up costs expected value, even though it raises payout.**
   - Walk-forward EV per $1 (walk-forward P(win) × real fill) fell at the higher rung in 25 of 30 pairs.
   - Mean ln ratio −0.35 (×0.71 per step); ×0.60 on the step into the 1,000x rung. Date-clustered t = −4.74 over 8 dates.
   - This is a cost of the ladder format Blaine chose, so it is reported, not acted on.
5. **R2 (payout-neutral re-quote trim) does not hold below the knee.**
   - In the 6 earlier pairs where the top ticket filled more than 20% under the curve, the trimmed sibling never kept 95% of the fill. It kept a median 0.50.
   - The trimmed sibling did raise walk-forward P(win) by a median ×3.7.
   - At the knee, R2 held on all 3 Dec 27 pairs, which is exactly R1′. **R2 is folded into R1′** and no longer stands as its own rule.
6. **The credit curve forecasts forward fills well enough to drive R1′ and R3.**
   - On 28 Dec 27 fills, fitted only on fills through Dec 26: MAE 0.326 log units against 1.033 for the product of asks.
   - On 22 within-wave pairs, the predicted fill ratio had MAE 0.175. Earlier pairs, in-sample: 0.19.
   - Below the knee, Dec 27 fills ran +0.22 log units (about 24%) richer than the curve, so the curve needs a daily refit.
7. **Reuse is why one bad leg sinks a wave.** On the 26 Dec 16–26 tickets lost only on R4 legs, 59 unique missed legs produced 144 ticket-misses. One `*PROT` rebound leg (Dec 25) sank 9 tickets. The swap does not fix this; the LPS-1 shared-leg cap does.
8. **Nothing is promoted.** Five new variants go into the multiple-testing ledger (§8). Dabble is untouched: this topic is Kalshi RFQ only, and Dabble slips stay at exactly 16 legs.

---

## 1. Scope, data, leakage controls

**What was followed through.** CLA-454 (`research/claude_architect/reports/cla-454_…md`) left four open items:
- the R4 collapse caveat ("swap each such leg for a different leg at the same ask": ×3.2, in-sample);
- the untested premise of R2 ("a re-quote of a trimmed ticket lands near the curve");
- the R1 plateau hypothesis;
- the ticket-independence caveat (62% of missed ticket-legs reused).

Each one is tested below.

**Data.**

| Source | Use | Rows |
|---|---|---|
| `CLA-454_scripts/legs454.jsonl` | ticket-legs, Sep 23 – Dec 26, with ask, class, outcome | 18,311 |
| `CLA-454_scripts/a4_tickets.jsonl` | CLA-454 per-rule counterfactuals | 302 tickets, 36 slates |
| `CLA-454_scripts/a5_target_trim.jsonl` | tickets with a logged `target_multiple`, walk-forward P(win) `pw0`, net fill `F0` | 176 |
| `CLA-454_scripts/a3_out.json` | full-sample net-fill curve `curve_full_beta` (fills through Dec 26) | 5 coefficients |
| `data/real_kalshi_combos.jsonl`, Dec 27 placement rows only → `CLA-485_scripts/d27_fills_only.jsonl` | forward pricing test | 29 rows (28 with posted multiple) |

**Leakage.**
- Leg outcomes come only from Dec 26 or earlier.
- The swap pool is drawn from the same slate as the replaced leg. That is a realized counterfactual ("what this alternative leg did that day"), not a forecast.
- The curve used on Dec 27 fills was fitted only on fills through Dec 26.
- G1 uses only the three slates strictly before the ticket's slate.
- The Dec 27 extract keeps placement fields and drops every row that has a `leg_grades` key.

**Fill units.** `F0`/`fillmult` in the CLA-454 extracts are net multiples (contracts ÷ all-in stake). `fill_multiple` on Dec 27 rows is gross (1 / YES price). For example, 526.3 = 1 / 0.0019 is 19 ticks. Dec 27 values are converted with net = gross / 1.07. That gives 492x, the same "492x" CLA-394 reported.

**Sports.** NBA, NFL, NHL, NCAAF, MLB. NCAAB (`cbb`) legs are never counted as R4 legs or swap candidates, and NCAAB stays off live tickets.

**Tooling.** `python3` needed approval in this worker, so every number comes from single-line `jq` programs, recorded in `CLA-485_scripts/passes.md`. The prototype `rfq485_shadow.py` implements the same logic but **was not executed here**.

## 2. Slate-clustered re-test of CLA-454's counterfactual table

Ticket outcomes on the same slate are not independent: legs are reused, and one bad leg sinks a wave. P1 recomputes each rule's gain over ACTUAL as a per-slate difference. The t-stat is the mean slate difference over its standard error (S = 36 slates, 302 tickets).

| Rule (CLA-454 name) | Extra realized wins | t (realized wins) | Extra expected wins | t (expected wins) | Extra E[$ back], $1 per ticket | t (E[$]) |
|---|---|---|---|---|---|---|
| CAP_20 | +7 | 2.91 | +14.43 | 6.91 | +45.79 | 3.13 |
| V_PROT96 | +12 | **1.58** | +4.65 | 2.17 | +1.54 | 0.23 |
| V_SGPROT | +9 | 1.27 | +2.93 | 2.20 | +0.82 | 0.12 |
| V_INDTAIL | +7 | 1.36 | +4.43 | 3.07 | −0.98 | −0.36 |
| PN_low | +3 | 1.36 | +1.80 | 3.15 | +39.70 | 4.53 |
| PN_waste | +1 | 1.00 | +1.79 | 3.11 | +39.55 | 4.46 |
| PN_build | +2 | 1.43 | +1.77 | 3.08 | +36.94 | 4.31 |
| CAP_100 | +1 | 1.00 | +1.87 | 6.09 | +38.63 | 2.89 |
| CAP_300 | +1 | 1.00 | +0.39 | 4.96 | +39.09 | 3.65 |
| V_NC | +1 | 1.00 | +0.22 | 1.70 | −7.22 | −1.24 |

**Reading.**
- *Realized wins.* No rule's realized gain survives clustering at t ≥ 3.
- *V_PROT96.* Its 12 rescues sit on 4 slates: 7 on Dec 25, 3 on Dec 21, 1 on Nov 27 and 1 on Dec 26. Each one cut the ticket to 2–13 legs and 1–20x posted, with a median of about 3x after the cut. For example, `D21_PROT80_250` went from 46 legs at 366x to 2 legs at 1.5x. These are "short tickets win" results (CLA-456), not evidence that the rule saves 100x+ tickets.
- *Expected-value columns.* These are model quantities (walk-forward leg p × fitted curve). A high t there means the model consistently predicts a gain, not that the gain was realized.
- *The payout-neutral trims (PN_\*).* Their E[$] gain rests on the premise that the trimmed ticket keeps its fill. §4.3 shows that premise fails below the knee.

## 3. Like-for-like swap of `*PROT` YES < 96c legs (R4′)

### 3.1 Why a swap rather than a drop

Dropping R4 legs (V_PROT96) changes the product: a 300x ticket becomes a 3x ticket. Blaine asks for ladders at fixed multiples, so the payout-preserving fix is to **replace** each R4 leg with a leg that passes today's standing rules on its own, at the same ask. The posted multiple then stays within ±2c per leg. The question is whether the replacement legs hit more often than the R4 legs did.

**Definitions (P2).**
- **R4 leg:** class `PROT_YES`, side ask < 0.96, sport not NCAAB.
- **Compliant swap candidate:** a unique (market, side) leg placed on any ticket on the same slate date, not already on the ticket, not NCAAB, and one of:
  - `PROT_YES` at ask ≥ 0.96;
  - `NO_CEIL`;
  - `TAIL` (game totals, spreads, win margins);
  - `ML`.

  Unprotected YES player props are never candidates.
- **Ask matching:** candidates within ±2c of the replaced leg's ask, widened to ±4c and then ±6c until at least 5 candidates exist. q_swap is the candidates' mean outcome.
- **Placebo:** the same draw from R4-class legs, a random `*PROT` YES < 96c at the same ask. It measures what any leg of the same class would have done.
- **base_ok:** every non-R4 leg on the ticket hit or voided. P_swap = base_ok × Π q_swap. If base_ok fails, the ticket loses under any swap.

By linearity of expectation, summed expected wins are unbiased even though legs are reused across tickets. Only the variance is understated.

### 3.2 Results

**Leg level, unique legs at 80–96c ask** (two-sided calibration check of the swap pool):

| Period | Group | n unique | Mean ask | Hit | Hit − ask | Brier at ask |
|---|---|---|---|---|---|---|
| Sep 23 – Dec 15 (25 slates) | compliant pool | 2,063 | 88.1 | 88.4 | +0.3 | 0.0998 |
| | unprotected YES props | 954 | 88.4 | 89.4 | +1.0 | 0.0924 |
| | R4 (`*PROT` YES < 96c) | 8 | 84.9 | 75.0 | (n too small) | 0.1872 |
| Dec 16 – Dec 26 | compliant pool | 1,577 | 88.7 | 89.2 | +0.5 (SE 0.8) | 0.0942 |
| | unprotected YES props | 364 | 88.2 | 85.7 | −2.5 (SE 1.8) | 0.1202 |
| | **R4** | **642** | 88.3 | **82.2** | **−6.1 (SE 1.5)** | **0.1479** |

The SEs are binomial; slate-clustered SEs would be wider. The compliant pool is calibrated at its asks in both periods. The R4 shortfall belongs to the Dec 16–26 YES-floor regime (CLA-394). The unprotected YES props share it at half the size and are already illegal on live tickets.

**Ticket level, Dec 16–26** (85 tickets with at least one R4 leg; 0 of them won):

| Subset | Tickets | Staked | R4 ticket-legs (hit / ask) | base_ok tickets | E[wins] swap | E[wins] placebo | E[$ back] swap | E[$ back] placebo |
|---|---|---|---|---|---|---|---|---|
| All | 85 | $176.10 | 1,898 (82.2% / 89.0%) | 26 | **5.54** | 3.98 | $595.46 | $92.67 |
| Posted < 100x | 23 | $46.92 | 290 (82.8% / 89.9%) | 11 | 4.97 | 3.87 | $120.62 | $64.46 |
| **Posted ≥ 100x** | 62 | $129.19 | 1,608 (82.2% / 88.8%) | 15 | **0.57** | **0.11** | **$474.84** | $28.22 |
| G1 ON slates only (Dec 22, 23, 25, 26) | 58 | $136.30 | — | 21 | 5.49 | 3.97 | $587.54 | $91.90 |

- The swap raises expected wins 1.39x over placebo on the full set (dominated by short tickets) and 5.2x on 100x+ tickets. The median per-ticket ratio of P_swap / P_placebo is 11.8.
- Expected dollars are concentrated: the top 3 tickets carry $349.97 of $595.46. These are long Dec 25–26 tickets with P_swap of 0.04–0.10 at 357–769x fills.
- CLA-454's ×3.2 magnitude for a 16-leg ticket is about right for that length. Long tickets carry 26 R4 legs on average (1,608 / 62), so the multiplier there is larger, but from a tiny base.
- Before Dec 16 the class barely existed (24 ticket-legs on 4 tickets; pool too thin to score). The fix matters only in the regime where G1 is on.
- **Passed winners (two-sided).** No ticket that carried an R4 leg won, so the swap costs no realized winner. At leg level it removes 1,561 hits and 337 misses, and brings in legs expected to miss 9.8%, about 186 misses.

**Realized against placebo.** On the 26 base_ok tickets the placebo predicts 3.98 wins and 0 happened. That reflects reuse, not worse-than-class legs: ticket-weighted R4 hit (82.2%) equals unique-leg R4 hit (82.7%). The 26 tickets' 144 R4 misses came from only 59 unique legs. One leg, `KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8` (90c), missed on 9 tickets, and 23 of the 59 missed legs sat on two or more of these tickets. Under that clustering, 0 of 3.98 is a plausible draw.

### 3.3 Walk-forward gate: placed-leg G1

CLA-394's G1 regime gate is ON when the three slates strictly before the ticket's slate pool to n ≥ 60 unique YES floors at 85–96c and hit − ask ≤ −2.5 pp. Recomputed on placed legs (P3):

| Slate | Legs that day | Trailing n | Trailing gap (pp) | G1 |
|---|---|---|---|---|
| Dec 12 | 42 | 110 | −1.5 | off |
| Dec 16 | 61 | 133 | −1.7 | off |
| Dec 18 | 125 | 113 | −4.2 | **ON** |
| Dec 21 | 199 | 228 | −1.1 | off |
| Dec 22 | 10 | 385 | −3.5 | **ON** |
| Dec 23 | 173 | 334 | −3.4 | **ON** |
| Dec 25 | 75 | 382 | −5.8 | **ON** |
| Dec 26 | 149 | 258 | −4.3 | **ON** |

A walk-forward R4′ would have fired on Dec 22–26 and kept 5.49 of the 5.54 expected wins. It would have missed Dec 21, a −6.3 pp slate, whose contribution was 0.05 expected wins. G1 was off for every slate before Dec 18. This placed-leg variant flickers once (Dec 18 on, Dec 21 off), whereas CLA-394's universe version "has never been seen switching OFF". Use CLA-394's universe gate live and this one as a cross-check.

## 4. Payout side: rung pairs, the posted knee and R2

### 4.1 Within-wave nested rung pairs, Dec 12–26 (in-sample curve, walk-forward leg p)

The placer grows nested rungs safest-first. Each lower rung is therefore an independently quoted trimmed copy of the next rung: a natural experiment for both R1 and R2. P4 paired adjacent target levels inside each labelled wave family: 30 pairs on 8 dates.

| Metric | Value |
|---|---|
| Median fill ratio, higher ÷ lower rung | **2.00** |
| Pairs into the 1,000x rung | 16; fill ratio 1.33–3.00; **0 of 16 within 1.05x of the lower rung** |
| Median fill slope d ln F / d ln M | 0.75 |
| Mean ln posted ratio / mean ln fill ratio | 0.93 / 0.64 |
| Pairs where walk-forward EV per $1 is lower at the higher rung | **25 of 30** |
| Mean ln(EV ratio) per step (SD) | −0.346 (0.412); ×0.71 per step |
| Step into the 1,000x rung | ×0.60 |
| t, pair-level / date-clustered (8 dates) | −4.60 / **−4.74** |
| Realized wins in any of the 30 pairs' tickets | 0 |

Examples:

| Wave | 500x rung: posted → fill | 1,000x rung: posted → fill | Fill ratio |
|---|---|---|---|
| D18_80P | 728 → 425 | 2,278 → 850 | 2.00 |
| D17_LAD | 1,089 → 623 | 2,560 → 1,335 | 2.14 |
| D25W3 | 831 → 292 | 5,527 → 668 | 2.29 |
| D21_ALL85 | 8,870 → 584 | 24,114 → 779 | 1.33 (both above the knee) |

CLA-454's R1 promotion test asked whether the top rung's fill is at most 1.05x the next rung's. It fails on 16 of 16 historical pairs. The pooled-curve "plateau" is a feature of posted multiple, not of rungs.

### 4.2 Forward check on Dec 27 placement fills (no outcomes)

**Curve forecast**, fitted only on fills through Dec 26:

| Set | n | MAE, log units | Bias |
|---|---|---|---|
| All Dec 27 fills | 28 | **0.326** | +0.067 |
| Product of asks | 28 | 1.033 | — |
| Posted ≤ 3,000x | 21 | 0.284 | **+0.217** (fills about 24% richer than the curve) |
| Posted > 3,000x | 7 | net fills 1,038, 584, 492, 492, 492, 492, 467 | — |

**Nested rung pairs on Dec 27** (22 pairs, 6 families): predicted ln(F_hi/F_lo) = ln g(M_hi) − ln g(M_lo), MAE **0.175**, bias −0.04. The 500x→1,000x steps:

| Family | Posted ratio | Fill ratio | Legs added | Curve-predicted fill ratio |
|---|---|---|---|---|
| NBA_NO90 | 5.31 | **3.40** | 15 | 2.82 |
| NBA_YES90 | 3.45 | 1.78 | 19 | 1.38 |
| PM_PROT | 2.28 | 1.87 | 11 | 1.67 |
| PROT_A (500x rung already posted at 5,007x) | 7.65 | **1.00** | 5 | 1.00 |
| PROT_B (3,001x) | 11.32 | **0.84** | 12 | 1.00 |
| PROT_C90 (7,385x) | 2.87 | **1.05** | 8 | 1.00 |

**Reading.**
- Whether the next rung pays depends on whether the lower rung is already past about 3,000x posted.
- The `*PROT`-heavy families crossed 3,000x posted at the 500x rung. From there, makers quoted a near-fixed 16–19 ticks, about 490–590x net, however many legs were added. Every leg added past that point is survival cost with no payout.
- `NBA_NO90` (NBA NO legs at 90c+) got 2,000x gross on 2,853x posted, a credit of about 0.65 net. Makers price a NO-heavy ticket much closer to its product than a `*PROT`-heavy one. This is consistent with CLA-470's per-class maker markup (`*PROT` < 96c +0.027 per leg).

### 4.3 R2 (payout-neutral trim) premise

R2 trims a ticket whose quote came in under the curve, expecting the trimmed re-quote to keep at least 95% of the fill.

| Pair set | Pairs with the top rung > 20% under the curve | Trimmed sibling kept ≥ 0.95 of the fill | Median fill kept | Median P(win) gain |
|---|---|---|---|---|
| Dec 12–26 (in-sample curve) | 6 | **0 of 6** | 0.50 | ×3.67 |
| Dec 27 (forward) | 3 (PROT_A, B, C90; all above the knee) | 3 of 3 | 1.00–1.19 | — (no leg p used for Dec 27) |

Below the knee, R2's payout-neutral premise fails: makers pay about half as much for the trimmed ticket. It still raises EV (×3.67 P(win) × 0.5 fill ≈ ×1.8), but it changes the product, like CAP rules do. Above the knee, R2 and R1′ are the same rule. **R2 is retired as a separate rule and folded into R1′.**

## 5. Failure-mode ledger after this follow-through

| CLA-454 failure mode / rule | Status after CLA-485 | Evidence |
|---|---|---|
| Credit collapses above 20x (finding 1 out of range) | **Holds**, now as a posted knee near 3,000x | §4.1–4.2; forward MAE 0.326 |
| R1 DOMINATED_TARGET (1,000x rung ≤ plateau) | **Rejected as stated**; replaced by R1′ KNEE_CAP | 0/16 pairs within 1.05x; Dec 27 dominance only above 3,000x posted |
| R2 payout-neutral re-quote trim | **Retired**; above the knee it equals R1′ | 0/6 in-sample, 3/3 forward at the knee |
| R3 target-aware posted targets | Holds; curve passes forward MAE ≤ 0.35 on 28 of the 100 fills required | §4.2; +0.22 bias below the knee, refit daily |
| R4 YES under 96c | **Holds as swap R4′** (not drop), gated by G1 | §3: ×5.2 on 100x+ tickets, compliant pool calibrated in both periods |
| R5 booster gate | Not re-tested (CLA-451/452/458 cover it); unchanged | — |
| R6 filler efficiency / ADD_LEG_FAIL | Superseded by R1′ for the > 3,000x region; unchanged below | — |
| Leg reuse (correlation caveat) | **Confirmed** as the dominant variance source | 59 unique legs → 144 misses on 26 tickets |

## 6. Fixes: exact definitions, thresholds, pseudocode (shadow only)

Standing rules are preserved in every rule:
- Protected Picks stays on for every Kalshi parlay, and `*PROT` stays on every YES player prop.
- No NCAAB legs on live tickets.
- When a safer ceiling rung is at its exposure cap, switch to a different player, never a tighter rung on the same player.
- Dabble stays at 16 legs and is out of scope here.
- Stakes are in dollars.
- Nothing enters live code without Blaine's yes.

**R1′ KNEE_CAP (replaces R1 and R2).**
- `K` is the smallest posted M at which the walk-forward curve's local slope d ln g / d ln M falls below 0.25. It is refitted daily on fills from earlier slates only. Default: 3,000x, where the current fit's slope drops from 0.62 to −0.004.
- Every rung, **including the top rung**, stops adding legs before posted M would exceed K.
- If a rung's net target T exceeds 0.9 × g(K) (about 735x net on the current curve), build it at K, label it `KNEE_CAPPED`, and report its curve-predicted fill to Blaine instead of silently under-delivering.
- Expected effect: on Dec 27, the three `PROT` families' 500x and 1,000x tickets would both have stopped near 3,000x posted. That drops the 5–12 survival-only legs each 1,000x ticket added over its 500x sibling, plus the legs the 500x rungs bought past 3,000x, at an unchanged ~492x net.

```
ordered = sorted(pool, key=(-side_ask, ticker))          # placer order, :480
K = knee_posted(curve_wf(as_of=slate_start))             # default 3000
for rung in ladder:
    chosen = []
    for leg in ordered:
        if len(chosen) >= 2 and posted(chosen + [leg]) > K:
            flag(rung, "KNEE_CAP"); break
        chosen.append(leg)
        if rung != top and len(chosen) >= 2 and posted(chosen) >= target_posted[rung]:
            break
    rungs[rung] = chosen                                 # never quotes; shadow writes plan only
```

**R4′ YES_FLOOR_SWAP (replaces R4's drop).**

While G1 is ON (CLA-394 universe version; the placed-leg version in §3.3 is the cross-check), every `*PROT` YES leg with side ask < 0.96 is replaced, in safest-first order, by the highest-q_wf candidate from:
- **candidates:** same-slate legs that pass every placer rule on their own (`*PROT` YES ≥ 96c, NO ceiling, tail total or spread, moneyline YES; never NCAAB; never unprotected YES);
- **ask band:** within ±2c of the replaced leg's ask (widen to ±4c, then ±6c, until ≥ 5 candidates);
- **exclusions:** not already on the ticket; not the same player as any leg on the ticket (team + name-token key, CLA-438); and not raising any leg's wave reuse above the LPS-1 cap (≤ 2 unless edge ≥ 5 pp).

If no candidate exists, drop the leg (`R4_UNSWAPPABLE`) and let R3 refill to the target. The swap must not place a tighter rung on the same player.

**Leg-reuse reminder.** The LPS-1 shared-leg cap is already in `fast_parlay_placer.py` (commit `c3203d137`, Dec 26, 20:48 PT). The Dec 25 tickets predate it; whether each Dec 26 ticket did was not checked. It is the fix for the 9-ticket single-leg wipeout, and it works on variance, not on expected wins.

**Advisory only: RUNG_EV_COST.** Report to Blaine with each ladder: "each step up costs about 29% of expected value per $1 on the walk-forward model (×0.60 into the 1,000x rung)". Do not change rungs without his request.

## 7. Prototype and shadow output

- `CLA-485_scripts/rfq485_shadow.py` contains `ln_g`, `local_slope`, `knee_posted`, `build_rung_with_knee`, `is_r4_leg`, `is_compliant_swap`, `swap_candidates`, `g1_gate` and `shadow_row`, plus `__main__` self-checks.
  - It is pure Python with no I/O, and it never quotes or places.
  - **It was not executed in this session** (python3 needed approval). Run `python3 rfq485_shadow.py` and expect `ok` before any use.
- `CLA-485_scripts/passes.md` holds the exact jq programs behind every table.
- Extracts in `CLA-485_scripts/`:
  - `swap485.jsonl`: 89 tickets with R4 legs, carrying q_swap, q_placebo, P_swap, P_placebo and base_ok;
  - `d27_fills_only.jsonl`: Dec 27 placement fills, no outcomes.

**Shadow schema `cla485_rfq_followthrough_v1`** (one row per candidate ticket, written before the RFQ):

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticket`, `slate`, `label` | str | identity |
| `n_legs`, `posted` | int, float | leg count, product of side asks |
| `pred_fill_net`, `local_slope`, `knee` | float | curve at `posted`, slope there, K |
| `flags.KNEE_CAP`, `flags.KNEE_CAPPED_TARGET` | bool | R1′ |
| `flags.G1_ON` | bool | regime gate (universe version; `g1_placed` alongside) |
| `flags.R4_LEGS`, `flags.R4_UNSWAPPABLE` | int | R4′ |
| `swaps[]` | list | per R4 leg: `m`, `a`, `n_cand`, `best`, `best_a`, `best_cls` |
| `p_win_before`, `p_win_after_swap` | float | Π q_wf |
| `quote_fill_gross` | float | best quote (live placer only; research workers never request quotes) |
| `stake` | float | dollars |
| `rung_ev_ratio_vs_lower` | float | walk-forward EV per $1 relative to the next lower rung, same wave |
| `outcome.*` | dict | **after settlement only**: `won_actual`, `legs_hit`, `r4_legs_hit`, `swap_legs_hit` (graded from the same slate's markets) |

## 8. Promotion criteria and multiple-testing ledger

Standing orders apply: forward t ≥ 3.0, every tested version counted, one untouched holdout, and Blaine's sign-off.

- **R1′ KNEE_CAP:** at least 20 forward rung pairs where the higher rung is posted above K, with paired t ≥ 3 on ln(fill_hi / fill_lo) ≤ ln 1.10. The Dec 27 fills give 3 such pairs (ratios 1.00, 0.84, 1.05). Kill R1′ if 30% or more of the pairs above K pay at least 1.25x the lower rung.
- **R4′ YES_FLOOR_SWAP:** on G1-ON slates, at least 300 unique swapped-out R4 legs and their matched candidates over at least 5 slates. Paper-grade both and require (candidate hit − R4 hit) ≥ +3 pp with slate-clustered t ≥ 3. Also require the candidate pool's hit − ask ≥ −1 pp, so that it stays calibrated and the gain does not come from a weaker ask.
- **R3 curve:** forward MAE ≤ 0.35 on at least 100 fills (28 so far at 0.326). Refit daily, and refit at once if the below-knee bias exceeds ±0.15 over a trailing 20 fills (it is +0.22 now).
- **RUNG_EV_COST:** advisory only; no promotion path without a request from Blaine.

**Multiple-testing ledger.** This brief adds 5 tested variants:
1. `SWAP_LFL` (R4′ like-for-like swap, with its placebo control);
2. `G1_PLACED` (placed-leg gate variant);
3. `RUNG_EV` (within-wave EV per step);
4. `KNEE_CAP_3000` (R1′);
5. `R2_PAIR_ACCEPT` (R2 premise check).

The slate-clustered re-test of CLA-454's 12 variants re-scores existing entries and adds none. The forward R3 MAE check was pre-registered by CLA-454. Holdout: every slate from Dec 27, 2026 onward stays sealed for outcomes. Only placement prices from Dec 27 were read, and they are now used up as the forward pricing sample for R1′/R3: count them as such, and draw the next pricing test from Dec 28 onward.

## 9. Verified, hypotheses, not verifiable

**Verified from files in this run:** every table in §§2–4 and the placer state. `fast_parlay_placer.py` is unchanged since `c3203d137`:
- `DEFAULT_POSTED_TARGETS = {100: 220, 250: 650, 500: 1600}` at `:60`;
- the top rung takes every eligible leg at `:484-486`;
- `best = qs[0]` at `:800`;
- the `--min-fill-ratio` default is 0.5 at `:1078`.

**Hypotheses:**
- K ≈ 3,000x is a maker-side floor of about 16–19 ticks on `*PROT`-heavy tickets. NO-heavy tickets may have a higher knee, as `NBA_NO90` suggests from one pair, so K may need a per-composition fit.
- The ×5.2 R4′ gain on 100x+ tickets is a same-slate counterfactual, not a forecast.
- Expected-value gains assume the walk-forward leg p is right. CLA-463 found the mid is calibrated and the ask runs about 1 pp high.

**Not verifiable here:**
- maker identities;
- whether a 99–100c leg drives a maker away (GB-145 finding 3);
- per-leg start times (in-play quoting);
- why the R4 class shortfall appeared on Dec 16 (CLA-394 points to a YES-floor regime);
- realized outcomes of any Dec 27+ ticket (sealed).

## 10. Files

| File | Content |
|---|---|
| `research/claude_architect/reports/cla-485_failure_mode_and_post_mortem_review_follow_through_on_report.md` | this report |
| `CLA-485_scripts/passes.md` | exact jq programs P1–P5 |
| `CLA-485_scripts/swap485.jsonl` | swap replay, one row per ticket with an R4 leg |
| `CLA-485_scripts/d27_fills_only.jsonl` | Dec 27 placement fills (tag, target, posted, gross fill, legs, stake); no outcomes |
| `CLA-485_scripts/rfq485_shadow.py` | prototype module (not executed in this session) |
| `CLA-485_scripts/p0_check.py` | unexecuted schema probe (python3 needed approval); not used |
