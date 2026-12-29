# CLA-396 — Leg-Selection Rules: Follow-through on CLA-373 (Source status this run)

Claude Architect, Worker 4. Written 2026-12-27, 9:06–9:45 PM PT. This is research and spec only. No bets, no RFQs, no database opened, no production file edited, nothing committed.

- Every dollar figure is a historical stake or a model expectation on a placed ticket. None is a recommendation.
- `python3` was refused in this runner, so every number comes from inline `jq`. The programs are saved verbatim in `CLA-396_scripts/README.md` (P1–P11).
- The Python prototype in section 9 has **not** been run.

**Holdout.** For the Dec 27 slate I used only fill rows (`event == "combo_fill"`), pre-bet receipts and the 8:56 PM prewarm pool, all written before the games. One accidental exposure is disclosed in section 3.3, and that ticket is excluded from every table.

---

## 1. Verdict in one page

CLA-373 framed "source status" as one question: was every input behind a leg present, current and trustworthy when the leg was picked? Its answer was:
- the bid/ask midpoint is the leg probability;
- four status vetoes (started game, empty book, OUT/DOUBTFUL player, non-`*PROT` YES prop);
- an audit whose BLOCK fires on 100% of tickets and so carries no information.

It left six items open. This run closes four, corrects one, and finds one new problem that matters more than all of them.

**What follows through:**

1. **The audit catches started games, but nothing stops the placer.**
   - On Dec 26 the started-game check blocked 633 of 633 in-play legs correctly, using start times rather than the stale scoreboard state.
   - Four `D26LATE` tickets ($19.98) were placed anyway, carrying 77 legs from games already in progress. Those legs hit 60 of 77 (0.779) against an average ask of 0.818.
   - Receipt coverage rose from 5 of 40 placed tickets on Dec 26 to 28 of 28 on Dec 27, and no Dec 27 leg was placed after its start.
2. **The "contradiction" check is mislabelled.**
   - All 443 cross-ticket contradiction blocks on Dec 26–27 pair a YES floor with a NO ceiling on the **same player at different rungs**, on different tickets. None buys the same market on both sides.
   - Across tickets such a pair is a bracket (a hedge), not a contradiction.
   - **Correction to CLA-373 §3.4:** it said these blocks sat on unplaced `DN_` tickets. In fact 163 of them sit on placed Dec 27 tickets (the `NBA_NO90`, `NBA_YES90` and `PM_PROT` families). Its conclusion, zero same-market contradictions, stands.
3. **Under the corrected VETO/DATA_GAP split, the audit becomes informative.**
   - Dec 27 VETO falls from 32 of 32 receipts to 15 of 32. All 15 come from one rule: 28 legs quoted exactly 6c wide, which the width veto (SS-V6) blocks.
   - CLA-373's "VETO on 10% or fewer tickets" target fails only because the builder placed those 6c legs.
4. **The mid stays calibrated at every quote width, in both chronological halves of December** (2,815 placed pre-game legs; section 4.2).
   - Hit minus mid lies between −2.8 and +1.4 pp in all eight cells with 60 or more legs, and every one is within one SE of zero.
   - The mid's Brier score is no worse than the ask's in 7 of those 8 cells. The exception, H2 at 2c width, is worse by 0.0002.
   - So the half-spread on every leg is a real cost, not noise.

**The new finding: on long tickets, the spread cost is the dominant loss, and the source-status rules never measure it.**

5. **The 28 Dec 27 tickets ($80.88) have a mid-implied expected return of $18.02, or 22 cents per dollar.** By ladder:

   | Ladder | Mid-implied cents per $1 |
   |---|---:|
   | 50x | 43 |
   | 100x | 35 |
   | 250x | 22 |
   | 500x | 11 |
   | 1000x | 6 |

   Two separate leaks cause this:
   - **(a) The spread compounds over 40–129 legs.** Σ ln(ask/mid) averages 0.63 on 50x tickets and 1.63 on 1000x tickets, so filling at the ask product returns only e^−S of value at the mid. `*PROT` YES floors are the expensive class: they average 3.4c wide and give up 22% of their log-multiple to the spread, against 6–8% for game lines.
   - **(b) The quote stops far below the posted product.** Three 1000x tickets posted 21k–38k at the ask and filled at 492x. CLA-360 called this the wave's cap. CLA-394, written in parallel, shows that 492x is 19 ticks of $0.0001 plus the 7% fee, not a fixed ceiling: the NO-heavy 1000x ticket filled at 1,869x.
6. **Trimming each ticket in κ order, down to the multiple it actually filled at, roughly doubles the wave's mid-expected return ($18.02 → $35.65).**
   - On the three capped 1000x tickets, P(win) rises 129–147 times at the same payout.
   - This is a dominance result: removing legs that add no payout raises P(win) and loses nothing.
7. **Leg sharing across tickets cuts the chance of at least one winner.** The wave's expected wins are 0.054, but P(at least one ticket wins) is only guaranteed to be at least 0.034, a ratio of 0.62. This is the first quantitative footing for CLA-373's shadow per-player share cap, SS-X2.
8. **Ticket-level calibration (Dec 1–26) points the same way.**
   - 248 graded tickets had an expected 7.95 wins at the ask and won 2 (Poisson P ≤ 0.014, which is optimistic because tickets share legs).
   - Tickets with 20 or more legs expected 2.12 wins and won 0.

**New rules (all shadow until Blaine says yes):**
- **SS-V7**, a spread-waste leg veto;
- **SS-T1**, a mandatory mid-EV field on every ticket;
- **SS-T2**, a dominated-leg trim (veto);
- **SS-T3**, a ticket spread budget;
- **SS-T4**, a wave diversification metric;
- **SS-A1/A2**, the corrected audit split and a binding receipt requirement.

The CLA-373 rules stand unchanged otherwise. **Nothing is promoted.**

---

## 2. What CLA-373 left open, and what this run did

| CLA-373 open item | Status after CLA-396 |
|---|---|
| "BLOCK does not stop placement" (SS-V1 must bind) | **Confirmed** on Dec 26: four tickets placed with 77 started legs and a BLOCK receipt (4.1). Dec 27 had none |
| Audit VETO/DATA_GAP split replay (§9 criterion) | **Done** on all 58 receipts (4.1). Started-game legs caught 633/633. The VETO rate target fails on width legs only |
| Same market bought YES and NO across tickets | **Re-checked.** 0 same-market pairs; 443 same-player cross-rung pairs; attribution corrected (4.1) |
| SS-X2 per-player share cap had no evidence | **First evidence:** second-moment bound, ratio 0.62 on Dec 27 (4.6). Still shadow |
| Forward check on Castle/Murray/Miller and near-start legs | **Still sealed** (Dec 27 results). Not opened |
| NFL/NHL availability untested | **Still open.** `shadow_placed_ticket_legs_v4` has no availability tier for any of its 716 NFL or 1,773 NHL player rows; see limitations |
| (not raised) Ticket probability source | **New:** mid-implied EV of each ticket; spread compounding and cap waste (4.3–4.5) |

---

## 3. Data and method

### 3.1 Sources

| Source | Use | Rows |
|---|---|---:|
| `research/preflight/receipts/2026-12-26/*.json`, `2026-12-27/*.json` | Audit receipts: blocks, per-leg checks, `ticket_snapshot` legs with bid/ask | 58 receipts (26 + 32); 3,304 receipt-legs |
| `data/real_kalshi_combos.jsonl`, `combo_fill` | Placed tickets: legs with `side_bid`/`side_ask`, `posted_mult`, `filled_mult`, stake, receipt path | Dec 26: 40 fills; Dec 27: 28 fills |
| Same file, `settlement` (slates before Dec 27 only) | Ticket outcome (`won`) | 591 rows; 48 joinable fills with complete leg prices |
| `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl` | Placed ticket-legs Dec 1–26 with ask paid, tracker bid/ask, phase, result (void-free) | 11,130 ticket-legs; 248 tickets with every ask present; 2,815 unique pre-game legs with a tracker quote |
| `CLA-373_scripts/d27_legs.jsonl` | Dec 27 placed ticket-legs, pre-bet fields only | 2,085 ticket-legs, 459 unique |
| `data/prewarm_pool/latest_pool.json` (generated 8:56 PM PT Dec 27) | Dec 28 candidate pool lint | 43 legs |

### 3.2 Definitions (frozen before any outcome was read)

| Quantity | Definition |
|---|---|
| `mid` | (side_bid + side_ask) / 2; if the bid is missing, the ask |
| `w_mid` (spread waste) | ln(ask / mid) / ln(1 / ask). It is CLA-374's waste metric with q = mid. It measures the probability cost per unit of log-multiple the leg adds. `mid = ask^(1 + w_mid)` |
| `S` (ticket spread cost) | Σ over legs of ln(ask / mid) = ln(mid-fair multiple / ask multiple) |
| `ask_mult` | Π 1/ask. Equals the placer's `posted_mult` on every Dec 27 fill |
| `mid_mult` | Π 1/mid: the fair multiple if the mid is calibrated |
| `fill_mult` | The placer's `filled_mult`: payout ÷ stake |
| `EV_mid` | fill_mult / mid_mult: expected return per $1 at the mid. A value of 1.0 is fair; 0.22 means 78 cents of every dollar is expected to be lost |
| κ-order | Rank legs by r = ln(mid)/ln(ask) = 1 + w_mid, ascending. This is the CLA-382/384 κ rank with the mid as probability |
| Second-moment bound | With independent legs at the mid, E[W] = Σᵢ Pᵢ and E[W²] = Σᵢ Σⱼ Π_{legs in i ∪ j} mid. Then P(W ≥ 1) ≥ E[W]² / E[W²] (Paley–Zygmund at θ = 0), and P(W ≥ 1) ≤ E[W] (union bound) |
| Game-clustered SE | Sum of residuals by game token (ticker field 2), sandwich form |

### 3.3 Holdout handling and one disclosed exposure

- The holdout rule seals results for games on Dec 27 or later. A `slate_date < 2026-12-27` filter is **not** enough to enforce it. Three fills dated to the Dec 26 slate carry legs on Dec 27–28 games:
  - `BOWL20_ML`: 12 such legs;
  - `BOWL20_SPREAD80`: 12;
  - `D26LATE_BIG_PROT_5`: 44 of 45.
- While I was inspecting `D26LATE_BIG_PROT_5`'s fill prices, a `grep` on its tag printed its settlement summary: not won, three missed legs named. I did not use it anywhere. All three fills are excluded from every outcome table (README P3).
- The CLA-300 shadow file has 0 rows with Dec 27+ date tokens.
- **Trap for other workers:** filter on the date tokens in leg tickers (`-26DEC2[7-9]`, `-26DEC3[01]`), not on `slate_date`.

---

## 4. Evidence

### 4.1 Pre-bet audit receipts, Dec 26 and Dec 27

**Coverage.**

| Slate | Placed fills | Fills with a receipt path | Receipts on disk | Verdict BLOCK |
|---|---:|---:|---:|---:|
| Dec 26 | 40 | 5 (all `D26LATE_*`) | 26 | 26 |
| Dec 27 | 28 | 28 | 32 | 32 |

On Dec 26, 35 of 40 placed tickets, including `D26_PROT_*` and `D26EVE_PROT_*` with 103 after-start legs between them (CLA-373 RED class), went out with no immutable pre-bet snapshot. Dec 27 met the standing order in full.

**Block checks by count.**

| Check | Dec 26 blocks (receipts) | Dec 27 blocks (receipts) | What it really detects |
|---|---|---|---|
| `calibrated_model_p` | 819 (26) | 2,485 (32) | No `cal_p` on file. Fires on every leg. DATA_GAP |
| `unscreened_price_proxy` | 819 (26) | 710 | Leg has no model probability. DATA_GAP when the mid is present |
| `zero_closed_settled_started` | 633 (25) | 0 | Game started at audit time. **True positives** (below) |
| `no_cross_ticket_contradictions` | 280 (22) | 163 (12) | Same player, YES floor on one ticket and NO ceiling on another at a different rung. 0 same-market pairs |
| `no_duplicate_no_legs_across_tickets` | 19 (13) | 381 (23) | NO leg reused on another ticket of the wave. Exposure, not validity |

**The started-game check was right, and the placer ignored it.**
- The `D26LATE` receipts were audited at 8:00–8:13 PM PT. Their legs belong to games starting at 7:00, 7:09 and 7:30 PM PT.
- Each leg's scoreboard block still said `state: pre`, from a snapshot taken at 7:20 PM. The check read the start time correctly and ignored that stale state.
- Four of those tickets were placed at 8:08–8:15 PM:

  | Ticket | Stake | Legs | Fill multiple | Mid-EV |
  |---|---:|---:|---:|---:|
  | `D26LATE_PROT_100X` | $5.00 | 16 | 9.5x | 0.27 |
  | `D26LATE_PROT_250X` | $5.00 | 15 | 9.9x | 0.45 |
  | `D26LATE_PROT_500X` | $5.00 | 21 | 18.4x | 0.23 |
  | `D26LATE_PROT_1000X` | $4.99 | 25 | 55.0x | 0.09 |

- All 77 of their legs were in play when bought. They hit 60 of 77 (0.779) against an average ask of 0.818, or −3.9 pp. These legs are already inside CLA-373's RED class (−2.8 pp, n 269), so this is not new hit-rate evidence. It does show that **the BLOCK verdict is advisory today**.

**Contradiction parse (README P6).**

| Slate | Blocks | Unique pairs | Same market, opposite side | Same player, other rung |
|---|---:|---:|---:|---:|
| Dec 26 | 280 | 10 | 0 | 10 pairs* |
| Dec 27 | 163 | 27 | 0 | 163 |

\*The Dec 26 pairs mix `KXNBAPTSPROT` and `KXNBAPTS` series, which the regex does not treat as one player. Their unique detail strings, such as LAC `BINGRAM7` points 10+ YES (`*PROT`) against 25+ NO, show they are the same pattern.

An example from Dec 27:
- `D27_NBA_NO90_1000X` carries Wendell Carter Jr. rebounds 14+ **NO**.
- `D27_PROT_B_1000X` carries Carter rebounds 6+ **YES**.
- Both win when Carter takes 6–13 rebounds. Each ticket is scored on its own, so across tickets the pair narrows the wave's exposure to Carter's tails.

Inside a single ticket the same pair would be anti-aligned and costly (CLA-380). There were **0** such in-ticket brackets on Dec 27's 28 tickets.

**VETO/DATA_GAP replay (README P5).**
- VETO set: started, exact-same-market contradiction, width > 5c, empty book, non-`*PROT` YES prop, or Protected Picks off.
- DATA_GAP: `calibrated_model_p` and `unscreened_price_proxy`.
- EXPOSURE (telemetry only): duplicate-NO reuse and cross-ticket brackets.

| Slate | Receipts | VETO (corrected split) | Driver | DATA_GAP only |
|---|---:|---:|---|---:|
| Dec 26 | 26 | 26 | 25 started, plus 234 width > 5c legs on all 26 (in-play books) | 0 |
| Dec 27 | 32 | 15 | Width > 5c only: 28 legs, all exactly 6c | 17 |

- Empty book, non-`*PROT` YES prop and Protected Picks off: **0** on both days.
- Receipt-legs with a mid of 98c or more: **0**.

### 4.2 The mid is calibrated at every width (chronological walk-forward halves)

The sample is unique placed pre-game legs with a tracker bid and ask, Dec 1–26 (README P8). H1 covers Dec 1–15 and H2 covers Dec 16–26. SE is clustered by game.

| Half | Width | Legs | Games | Hit | Mid | Ask | Hit − mid (pp) | SE | Brier mid | Brier ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H1 | ≤1c | 661 | 112 | 0.849 | 0.853 | 0.858 | −0.4 | 1.2 | 0.1220 | 0.1221 |
| H1 | 2c | 389 | 122 | 0.851 | 0.848 | 0.858 | +0.2 | 2.2 | 0.1199 | 0.1200 |
| H1 | 3c | 162 | 92 | 0.840 | 0.855 | 0.870 | −1.5 | 3.2 | 0.1346 | 0.1353 |
| H1 | 4–5c | 62 | 48 | 0.839 | 0.867 | 0.888 | −2.8 | 4.4 | 0.1320 | 0.1338 |
| H2 | ≤1c | 849 | 107 | 0.869 | 0.868 | 0.873 | +0.2 | 1.5 | 0.1087 | 0.1087 |
| H2 | 2c | 459 | 106 | 0.889 | 0.875 | 0.885 | +1.4 | 1.4 | 0.0964 | 0.0962 |
| H2 | 3c | 153 | 76 | 0.863 | 0.873 | 0.888 | −1.0 | 3.0 | 0.1196 | 0.1201 |
| H2 | 4–5c | 63 | 34 | 0.873 | 0.879 | 0.900 | −0.6 | 4.9 | 0.1039 | 0.1052 |
| H1+H2 | 6c+ | 17 | 10 | 0.94 | 0.81 | 0.86 | too few | — | — | — |

Reading:
- Hit tracks the mid within about 1.5 pp wherever there are 150 or more legs, in both halves. The wide cells (3–5c) sit at or slightly below the mid, never above it, so wide legs show no hidden value.
- At 3–5c the ask overstates the hit rate by 1.5–4.9 pp. That matches CLA-384 (ask +1.7–2.2 pp at 3–5c) and CLA-275/369 (the mid is the leg probability).
- **Consequence:** every leg bought at the ask gives up about half its quote width in true probability. That loss is the input to sections 4.3–4.5.

### 4.3 Where the spread cost sits on Dec 27 (placed legs, prices only)

Waste is the ticket-leg-weighted Σ ln(ask/mid) ÷ Σ ln(1/ask) (README P9).

| Leg class | Unique legs | Ticket-legs | Mean width | Mean ask | Waste `w_mid` | Cost per ticket-leg (log) |
|---|---:|---:|---:|---:|---:|---:|
| Game line, NO | 70 | 315 | 1.2c | 0.900 | 0.058 | 0.0065 |
| Game line, YES | 52 | 194 | 1.8c | 0.910 | 0.082 | 0.0079 |
| `*PROT` NO (ceiling) | 84 | 180 | 3.0c | 0.916 | 0.177 | 0.0161 |
| `*PROT` YES (floor) | 253 | 1,396 | 3.4c | 0.911 | 0.222 | 0.0184 |

`*PROT` YES waste by ask band:

| Band | Legs | Waste | Mean width |
|---|---:|---:|---:|
| Under 90c | 89 | 0.146 | 3.5c |
| 90–93c | 96 | 0.206 | 3.3c |
| 94–96c | 48 | 0.349 | 3.4c |
| 97c+ | 20 | **1.086** | 4.1c |

- **41 unique legs (193 ticket-legs, all `*PROT`) had `w_mid` ≥ 0.5, and 53 ticket-legs had `w_mid` ≥ 1.** A leg with w ≥ 1 costs more in probability than it adds in multiple, relative to a fair leg.
- The `*PROT` YES 96c+ class, which CLA-359/363/369 propose as the only admissible Protected floor (not promoted), is thin and wide on Dec 27:
  - 34 unique legs, of which 1 is 2c or less wide (widths: 2c ×1, 3c ×10, 4c ×17, 5c ×3, 6c ×3);
  - 219 of 253 placed `*PROT` YES legs (1,206 of 1,396 ticket-legs) were under 96c.

### 4.4 Ticket-level mid EV and the cap: Dec 27 (prices only)

By target multiple (README P1):

| Target | Tickets | Stake | Mean legs | Mean S | Mean EV at ask | Mean EV at mid | Mid-expected return |
|---|---:|---:|---:|---:|---:|---:|---:|
| 50x | 4 | $10.96 | 43 | 0.63 | 0.81 | 0.43 | $4.69 |
| 100x | 6 | $17.92 | 55 | 0.83 | 0.78 | 0.35 | $6.32 |
| 250x | 6 | $17.66 | 70 | 1.06 | 0.59 | 0.22 | $3.94 |
| 500x | 6 | $17.24 | 91 | 1.49 | 0.43 | 0.11 | $2.08 |
| 1000x | 6 | $17.10 | 103 | 1.63 | 0.27 | 0.06 | $0.99 |
| **All** | **28** | **$80.88** | | | | | **$18.02** |

- "EV at ask" is the fill relative to the ask product. Short NO90 tickets filled at the ask product (EV at ask 0.99–1.02), so the RFQ adds no extra markup there.
- The loss below 1.0 at the ask comes from the fill cap and RFQ credit (CLA-360: credit 90% below 300x, 73% at 300–1,000x, 27% above 3k).
- The loss between "at ask" and "at mid" is the spread, e^−S.

**κ-order trim to the multiple actually filled (README P7).** For each ticket, keep legs in κ order (lowest `w_mid` first) until the ask product reaches the fill multiple, and drop the rest. The payout is held at the observed fill.

| Ticket | Legs | Fill | Legs kept | Ask mult kept | P(win) gain | EV at mid, full → trimmed |
|---|---:|---:|---:|---:|---:|---|
| `D27_PROT_A_1000X` | 73 | 492x | 42 | 510x | ×147 | 0.004 → 0.62 |
| `D27_PROT_B_1000X` | 88 | 492x | 47 | 573x | ×146 | 0.003 → 0.49 |
| `D27_PROT_C90_1000X` | 124 | 492x | 69 | 519x | ×129 | 0.003 → 0.41 |
| `D27_PROT_C90_500X` | 116 | 467x | 69 | 476x | ×42 | 0.009 → 0.38 |
| `D27_PROT_A_500X` | 68 | 492x | 46 | 523x | ×16 | 0.034 → 0.56 |
| `D27_NBA_YES90_1000X` | 129 | 1,038x | 81 | 1,086x | ×15 | 0.021 → 0.32 |
| `D27_PROT_B_500X` | 76 | 584x | 52 | 589x | ×9 | 0.043 → 0.38 |
| `D27_NBA_YES90_500X` | 110 | 584x | 78 | 600x | ×6 | 0.065 → 0.38 |
| `D27_NBA_YES90_250X` | 97 | 312x | 68 | 323x | ×5 | 0.088 → 0.44 |
| 19 others | 38–114 | — | ≥ 82% kept | — | ×1–3 | e.g. NO90 100x/250x/500x unchanged |

- **Wave total:** expected wins 0.054 → 0.081, and mid-expected return $18.02 → $35.65 on the same $80.88.
- Caveat: the trimmed tickets were not quoted. The trim holds the payout at the observed fill. CLA-360's credit table implies a trimmed 500x ask would fill at about 0.73× its ask product, around 370–420x. That would still be a 100×+ P(win) gain on the capped tickets at 75–85% of the payout. The dominance holds either way.
- Even after trimming, EV at mid is only 0.32–0.62. The cap loss can be removed; the spread loss on 40–80 legs cannot.

**Reconciliation with CLA-394**, a sibling brief finished during this run:
- CLA-394 trims 23 receipt-matched Dec 27 tickets ($68.73) to the price the maker actually quoted, dropping the **lowest-mid** legs first. Value at the mid moves from $14.76 to $20.98.
- This brief trims all 28 fills ($80.88) in **κ order** (highest spread waste first). Value moves from $18.02 to $35.65.
- The two agree on direction and on the mechanism: over-long tickets carry legs that add risk but no payout.
- κ order gains more because it drops the wide `*PROT` floors and keeps the 1–2c game lines. Lowest-mid order drops 85–88c game lines, which are the cheapest legs to carry. This matches CLA-382/384 (κ rank about 2× P(win) against mid rank).
- I did not re-run CLA-394's subset, so the $14.76 against $18.02 gap on the untrimmed tickets is unexplained beyond the 5-ticket difference in coverage.

### 4.5 Ticket-level calibration (Dec 1–26, graded)

At the ask, using CLA-300's void-free shadow (README P4): of 248 tickets with every ask present, 2 won, against an expected 7.95.

| Legs | Tickets | Expected wins at ask | Won |
|---|---:|---:|---:|
| < 20 | 47 | 5.83 | 2 |
| 20–39 | 106 | 1.72 | 0 |
| 40–69 | 71 | 0.39 | 0 |
| 70+ | 24 | 0.02 | 0 |

- Poisson P(≤ 2 wins | 7.95) = 0.014. P(0 | 2.12) for 20+ legs = 0.12.
- Shared legs inflate the variance, so the true p-values are larger. Read this as consistent with the asks overstating ticket probability, not as proof.

At the mid (48 Dec 25–26 fills with full bid/ask, README P3; the three fills with Dec 27+ legs excluded):
- 0 won, against an expected 1.69 at the mid, 2.02 at the ask and 2.24 at the fill price. P(0 | 1.69) = 0.18.
- Too small to separate the mid from the ask; included for completeness.

### 4.6 Wave diversification: Dec 27 (prices only)

Second-moment calculation over 28 tickets, 784 ordered pairs, legs independent at the mid (README P2):

| Quantity | Value |
|---|---:|
| E[W] (expected winning tickets) | 0.0542 |
| E[W²] | 0.0875 |
| Lower bound on P(≥ 1 win), E[W]²/E[W²] | 0.0336 |
| Upper bound, E[W] | 0.0542 |
| Largest single-ticket P | 0.0082 (`D27_PROT_B_50X`) |

- If the 28 tickets shared no legs, P(≥ 1 win) would be about 0.053. Sharing can cut it by up to 38%, while expected wins stay the same.
- The best tickets share a lot: the ladders are built from nested pools, and CLA-373 found 50 of 148 players on 14 or more of the 28 tickets.
- This is variance, not expected value. It matters only if Blaine values "at least one winner per slate". Under the mid, a 60% share cap cannot raise E[W]. It can only raise P(≥ 1 win), and it does so at a capacity cost the pool may not carry (section 4.7).

### 4.7 Dec 28 pool lint (8:56 PM PT Dec 27 prewarm, prices only)

| Check | Legs |
|---|---:|
| Pool | 43 (NHL 21, NBA 11, NCAAF 6, NFL 5; 1 `*PROT` YES) |
| Width > 5c (SS-V6) | 9 |
| Ask 98c+ (CLA-363) | 9 |
| Empty book | 0 |
| Start within 15 min of generation | 0 (first start 844 min later) |
| `start_utc` against Odds API commence, differs by more than 30 min (SS-I4) | 0 |
| NCAAB / non-`*PROT` player YES | 0 / 0 |
| **Pass** | **28 legs in 11 games** (NHL 18, NCAAF 5, NFL 3, NBA 2) |

- The passing legs reach 16.1x at the ask with no cap, and 13.5x with at most 3 legs per game.
- With the cap, the mid product is 0.0495 (fair 20.2x), so EV at mid at an ask-product fill is 0.67.
- No 50x+ rung is buildable from this pool. That agrees with CLA-374, which found 3.15x under stricter rules on the 8:29 PM pool. Dec 28 player props were not yet in the pool.

---

## 5. Leg-selection rules (SS v2)

The ID prefixes:
- **SS-I**, SS-V and SS-S: CLA-373's leg rules, kept;
- **SS-V7**: new leg veto;
- **SS-T**: ticket rules;
- **SS-W**: wave rules;
- **SS-A**: audit rules;
- **SS-D**: Dabble.

"Hard" means never placed, "Shadow" means logged and not binding, and "Telemetry" means logged only.

### 5.1 Unchanged from CLA-373

SS-I1 to SS-I5, SS-V1 to SS-V6, SS-S1 to SS-S4, SS-X1, SS-X3, SS-X5 and SS-D1 to SS-D4 stand as written in CLA-373 §4. Three clarifications:

- **SS-V1 source.** "Started" is decided from `start_utc` (Odds API commence, or the Kalshi event if earlier), **never** from scoreboard `state`. On Dec 26 the scoreboard block said `pre` 30–70 minutes after the start.
- **SS-V1 binding.** A VETO leg on a pre-game ticket stops the order. A live (in-play) ticket needs Blaine's explicit request and a `--live-ticket` style flag, and its legs are priced and logged as live.
- **SS-X4 wording.** It applies to the **same market ticker** bought YES on one ticket and NO on another. Same-player, different-rung pairs fall under SS-W2.

### 5.2 New leg rule

| ID | Rule | Threshold | Status | Evidence |
|---|---|---|---|---|
| SS-V7 | Spread-waste veto on ladder legs | `w_mid = ln(ask/mid)/ln(1/ask)` ≥ 0.50 → drop the leg. If it is a `*PROT` floor, switch player (SS-S2); never take a tighter rung on the same player | **Shadow** | Mid calibrated at every width (4.2), so the half-spread is pure cost. Dec 27: 41 unique legs (193 ticket-legs) at w ≥ 0.5, all `*PROT`; `*PROT` YES at 97c+ had w = 1.09 |

The waste ceiling maps to a maximum width that depends on the ask: width_max = 2·ask·(1 − ask^w) (README P11).

| Ask | Max width at w ≤ 0.50 | at w ≤ 0.35 | at w ≤ 0.20 |
|---:|---:|---:|---:|
| 0.85 | 13.3c (SS-V6 binds at 5c) | 9.4c | 5.4c |
| 0.90 | 9.2c (SS-V6 binds) | 6.5c | 3.8c |
| 0.93 | 6.6c (SS-V6 binds) | 4.7c | 2.7c |
| 0.95 | 4.8c | 3.4c | 1.9c |
| 0.96 | 3.9c | 2.7c | 1.6c |
| 0.97 | 2.9c | 2.1c | 1.2c |
| 0.98 | 2.0c | 1.4c | 0.8c |

So SS-V7 only bites at 95c and above, which is exactly where the `*PROT` 96c+ floor rule pushes Protected legs. The two rules together read: **a `*PROT` YES floor needs an ask of 96c or more and a width of 3c or less (2c or less at 98c).** On Dec 27 that combination held 11 unique legs (1 at 2c, 10 at 3c). That is the real capacity of the Protected anchor class.

### 5.3 Ticket rules (Kalshi protected combos: 100x, 250x, 500x, 1000x)

| ID | Rule | Threshold | Status |
|---|---|---|---|
| SS-T1 | Every ticket card and receipt carries `EV_mid = quote_mult × Π mid`, `S = Σ ln(ask/mid)`, `ask_mult` and `mid_mult` | Required field. Flag `LOW_EV_MID` below 0.35 | **Telemetry now**; replaces `calibrated_model_p` as the audit's probability check |
| SS-T2 | Dominated-leg trim: if `ask_mult` > 1.15 × the best quote's multiple, the extra legs add risk and no payout. Drop legs in descending `w_mid` (reverse κ) until `ask_mult` ≤ 1.15 × quote, then re-quote | 1.15 | **Shadow; proposed VETO** on the untrimmed ticket. Dec 27: three 1000x and three 500x tickets fail; P(win) ×9 to ×147 at the same payout |
| SS-T3 | Spread budget per ticket | S ≤ 0.50 (EV_mid ≥ 0.61 at an ask-product fill) at every rung. The builder adds legs by κ and stops before the budget. If the rung cannot be reached within budget, build the highest rung that can | **Shadow** |
| SS-T4 | Leg count is a consequence, not a target. Report the legs needed for each rung at the pool's κ-weighted mean ask | — | Telemetry |

What SS-T3 means in practice:

| Leg profile | 100x | 1000x |
|---|---|---|
| 90c asks, 1c wide | 44 legs, EV_mid 0.78 | 66 legs, EV_mid 0.69 |
| 90c asks, 2c wide | 44 legs, EV_mid 0.61 | 66 legs, EV_mid 0.48 |
| 95c asks, 3c wide | 90 legs, EV_mid 0.24 | 135 legs, EV_mid 0.12 |
| 97c asks, 4c wide | 152 legs, EV_mid 0.04 | — |

- Within budget, a 1000x ticket must be built from 85–92c legs that are 1–2c wide (game lines, tail-total and spread boosters). Wide `*PROT` floors can make up only a minority of its legs.
- That does **not** remove `*PROT` from tickets. Every YES player prop on a ticket is still `*PROT` (SS-V4). The budget decides how many wide Protected floors a ticket can afford.

### 5.4 Wave rules

| ID | Rule | Threshold | Status |
|---|---|---|---|
| SS-W1 | Report the second-moment diversification for every wave: E[W], LB = E[W]²/E[W²], and LB/E[W] | Flag below 0.5 | Telemetry. Dec 27: 0.62 |
| SS-W2 | Cross-ticket brackets (same player, YES floor on one ticket, NO ceiling on another): log as `CROSS_TICKET_BRACKET` | — | Telemetry (not a veto; a hedge) |
| SS-W3 | In-ticket same-player YES floor + NO ceiling (anti-aligned): VETO | — | Already CLA-380. Dec 27: 0 |
| SS-W4 | Duplicate leg reuse across a wave: log the share of tickets per leg and per player. Keep CLA-373's SS-X2 60% per-player share cap in shadow | ≤ 60% | Shadow. No hit-rate effect; P(≥1) effect up to −38% on Dec 27 |

### 5.5 Audit rules

| ID | Rule |
|---|---|
| SS-A1 | Split the audit's single verdict into three lists. **VETO** (binds): SS-V1 to SS-V7 (V7 once promoted), SS-X4 (exact same market), SS-W3, SS-T2 (once promoted), Protected Picks off, sport. **DATA_GAP** (never binds): `calibrated_model_p`, `unscreened_price_proxy` when the mid is present, `sharp_consensus`, `player_status` with no snapshot, NHL goalies, officials, pace, weather, RFQ log. **EXPOSURE** (telemetry): duplicate-NO reuse, cross-ticket brackets, share per player |
| SS-A2 | Every live ticket must carry an immutable receipt whose VETO list is empty. The placer refuses to send the order otherwise. Dec 26 coverage was 5 of 40 tickets; Dec 27 was 28 of 28 |
| SS-A3 | The audit reads the leg's own `start_utc`, `side_bid`, `side_ask`, `injury_status`, `sharp_p` and `protected` fields before declaring anything UNVERIFIED |

### 5.6 Dabble 16-leg slips (Blaine places them)

SS-D1 to SS-D4 are kept: exactly 16 legs, finalise after the NHL goalie and injury reports with an NBA snapshot no more than 60 minutes old, and report P(all 16 stand). Added:

| ID | Rule |
|---|---|
| SS-D5 | Rank and report Dabble legs by the Kalshi mid of the twin market, never the ask. At Dec 27 `*PROT` widths (3.4c on a 91c ask), each leg's ask overstates its probability by 1.8%, so P(16 of 16) from asks is too high by a factor of e^(16 × 0.0183) = 1.34 |
| SS-D6 | The slip card shows P(16 of 16) = Π min(mid, 0.955) × Π(1 − void_p). The 0.955 ceiling is CLA-393's shadow D2: mids of 0.965 or more hit 95.1% against 97.0%. At a 0.93 mid per leg that is 0.313 before voids, or 0.279 with 16 not-listed players |

Spreads do not apply to Dabble's own payout. The mid is used only as the probability estimate.

---

## 6. Impact by leg type

| Leg type | What changes | Rules |
|---|---|---|
| Protected star floors (`*PROT` YES) | Still mandatory on every YES prop. Their 3.4c average width makes them the main spread cost. Admit at 96c or more and 3c or less wide; otherwise switch player | SS-V4, SS-V7, SS-S2, SS-T3 |
| Right-tail breakouts / `*PROT` NO ceilings | 3.0c wide, waste 0.18. No new veto below 95c. Cross-ticket brackets with the same player's floor are a hedge, not an error | SS-W2, SS-W3 |
| Tail-total and spread boosters | The cheapest legs to carry (1.2–1.8c, waste 0.06–0.08). Under SS-T3 they fund most of a 500x or 1000x ticket's multiple. Game-level start time still applies (SS-I4, SS-V1) | SS-T3 |
| Dabble 16-leg accuracy | Rank by mid; P(16/16) from asks is overstated by 1.34x at Protected widths | SS-D5, SS-D6 |
| Combo multiplier efficiency | The two leaks are the spread (e^−S) and the cap. Trimming to the fill multiple roughly doubled the Dec 27 mid-expected return | SS-T1, SS-T2, SS-T3 |
| Pre-bet and post-mortem audit | VETO/DATA_GAP/EXPOSURE split; VETO binds; receipt required | SS-A1 to SS-A3 |

---

## 7. Worked examples

### 7.1 A 1000x ticket quoted at 492x (19 ticks) (`D27_PROT_A_1000X`, $2.42 staked)

- The ticket had 73 legs, an ask product of 38,301x and a mid product of 116,671x. It filled at 491.9x, so P(win) at the mid was 8.6 × 10⁻⁶ and EV at the mid was $0.004 per $1.
- **SS-T2** fires because 38,301 > 1.15 × 492. Dropping legs from the highest-waste end leaves 42 legs with an ask product of 510x.
- P(win) rises 147 times, to 1.26 × 10⁻³, and EV at the mid becomes 0.62.
- If the trimmed ticket filled at only 75% of 492x (about 369x), EV at the mid would still be 0.47 instead of 0.004.
- All 31 dropped legs are `*PROT` YES floors under 94c, averaging 3.7c wide, with `w_mid` of 0.12 or more. These are the same legs the proposed `*PROT` under-96c veto (CLA-359/369) would remove.

### 7.2 A 250x ticket over its spread budget (`D27_PROT_B_250X`, $2.48 staked)

- The ticket had 56 legs with an average width of 2.8c. S = ln(1,306/537) = 0.89, so even a fill at the ask product would return only e^−0.89 = 0.41 at the mid. It filled at 246x against a 537x ask product, for an EV at the mid of 0.19.
- **SS-T3** (S ≤ 0.50) tells the builder to swap the widest `*PROT` floors for 1–2c game lines or boosters, by κ, until S ≤ 0.50.
- If a safer rung on a Protected player is at its cap, the builder switches to another player (SS-S2), never to a tighter rung.
- If 250x cannot be reached within the budget, the builder posts the highest rung that can be reached, and Blaine decides.

### 7.3 A 100x ticket built from game lines (`D27_NBA_NO90_100X`, $3.48 staked)

- The ticket had 49 legs, 2.2c average width and S = 0.61. It filled at 119.9x against a 118.8x ask product (EV at ask 1.01), for an EV at the mid of 0.55.
- This is the best-shaped ticket of the wave. SS-T3 would still trim about 10 of the widest legs, or swap them for 1c lines, to reach S ≤ 0.50.

### 7.4 An in-play wave with an advisory BLOCK (`D26LATE_PROT_1000X`, $4.99 staked)

- The ticket had 25 legs, all from games that started at 7:00–7:30 PM PT. It was audited at 8:04 PM and filled at 8:08 PM at 55x.
- The receipt said BLOCK (`game already started`) and the placer sent the order anyway.
- Under **SS-A2** the order is refused unless Blaine asked for a live ticket. Its 4.2c average width (S = 0.71) would also have failed SS-T3.

### 7.5 A pre-game ticket on thin books (`D26LATE_BIG_PROT_5`, $4.98, prices only)

- The ticket had 45 legs, 28 of them 15–32c wide (pre-game books on next-day games). Its ask product was 152x and its mid product 9,561x. It filled at 115x, for an EV at the mid of 0.012.
- **SS-V6** removes the 28 wide legs. The remaining 17 cannot reach 100x, so the builder waits for the books to fill in or posts a lower rung.

### 7.6 A cross-ticket bracket is not a contradiction

- Carter rebounds 6+ YES (`D27_PROT_B_1000X`) and 14+ NO (`D27_NBA_NO90_1000X`) are on different tickets.
- **SS-W2** logs them as `CROSS_TICKET_BRACKET` and nothing is blocked.
- If both sat on one ticket, **SS-W3** would veto the pair (anti-aligned, CLA-380).

### 7.7 A Dabble slip

- Sixteen legs have Kalshi twins at an average 91c ask and 3.4c width. Ranked by ask, the card would show P(16/16) = 0.91¹⁶ = 0.221.
- At the mid (0.893) the true figure is 0.164, which is 1.34 times lower.
- **SS-D5** ranks by mid, and SS-D6 prints 0.164 × Π(1 − void_p). The slip stays at exactly 16 legs, and Blaine places it.

---

## 8. Pre-bet audit and post-mortem: spec changes

**Pre-bet receipt (additions to CLA-373 §7):**
- `ticket.ask_mult`, `ticket.mid_mult`, `ticket.S`, `ticket.quote_mult` (from the chosen RFQ quote) and `ticket.EV_mid` (SS-T1);
- `ticket.dominated = ask_mult > 1.15 × quote_mult` (SS-T2);
- `veto[]`, `data_gap[]` and `exposure[]` lists in place of the single `blocks[]` (SS-A1);
- `placer_may_send = (len(veto) == 0)` (SS-A2).

**Post-mortem, for each settled ticket (never for sealed slates in research):**
- realized outcome against P_mid and P_ask;
- the running sum over all tickets of (won − P_mid), with the Poisson tail;
- the number of VETO legs placed (should be 0);
- the post-hoc S budget breach;
- for each missed leg, its `w_mid` and whether SS-T2 would have trimmed it.

---

## 9. Prototype (Python, NOT executed; the jq programs in the README did run)

```python
# cla396_ticket_rules.py -- shadow only; never places orders, never sends RFQs
import math

def mid(leg):
    a, b = leg.get("side_ask"), leg.get("side_bid")
    if a is None:
        return None
    return a if b is None else (a + b) / 2

def w_mid(leg):
    a, m = leg["side_ask"], mid(leg)
    if a is None or m is None or a >= 1 or m <= 0:
        return None
    return math.log(a / m) / math.log(1 / a)

def leg_v7(leg, w_cap=0.50):
    w = w_mid(leg)
    return {"w_mid": None if w is None else round(w, 4),
            "SS_V7": bool(w is not None and w >= w_cap)}

def ticket_metrics(legs, quote_mult=None):
    priced = [l for l in legs if l.get("side_ask")]
    la = sum(math.log(l["side_ask"]) for l in priced)
    lm = sum(math.log(mid(l)) for l in priced)
    ask_mult, mid_mult = math.exp(-la), math.exp(-lm)
    S = la - lm                     # = sum ln(ask/mid) >= 0
    out = {"n_legs": len(legs), "n_unpriced": len(legs) - len(priced),
           "ask_mult": ask_mult, "mid_mult": mid_mult, "S": S,
           "quote_mult": quote_mult,
           "EV_mid": None if quote_mult is None else quote_mult / mid_mult}
    out["dominated"] = bool(quote_mult and ask_mult > 1.15 * quote_mult)
    return out

def kappa_trim(legs, target_mult, keep=lambda l: False):
    """Keep legs in ascending w_mid until ask product reaches target_mult.
    keep(l) True = mandatory (never dropped, counted first)."""
    must = [l for l in legs if keep(l)]
    rest = sorted((l for l in legs if not keep(l)),
                  key=lambda l: (w_mid(l) if w_mid(l) is not None else 9.0))
    out, la = [], 0.0
    for l in must + rest:
        if -la >= math.log(target_mult) and not keep(l):
            break
        out.append(l)
        la += math.log(l["side_ask"])
    return out

def spread_budget_build(pool_sorted_by_kappa, rung_mult, S_max=0.50, per_game_cap=3):
    """Greedy: add legs by kappa until rung reached; stop if S would exceed S_max."""
    chosen, la, S, by_game = [], 0.0, 0.0, {}
    for l in pool_sorted_by_kappa:
        if l.get("veto"):
            continue
        g = l.get("game_key")
        if by_game.get(g, 0) >= per_game_cap:
            continue
        c = math.log(l["side_ask"] / mid(l))
        if S + c > S_max:
            continue
        chosen.append(l); la += math.log(l["side_ask"]); S += c
        by_game[g] = by_game.get(g, 0) + 1
        if -la >= math.log(rung_mult):
            return {"legs": chosen, "reached": True, "ask_mult": math.exp(-la), "S": S}
    return {"legs": chosen, "reached": False, "ask_mult": math.exp(-la), "S": S}

def wave_second_moment(tickets):
    """tickets: list of {leg_key: mid}. Independent legs at the mid."""
    logs = [{k: math.log(v) for k, v in t.items()} for t in tickets]
    s = [sum(d.values()) for d in logs]
    EW = sum(math.exp(x) for x in s)
    EW2 = 0.0
    for i, a in enumerate(logs):
        for j, b in enumerate(logs):
            shared = sum(v for k, v in a.items() if k in b)
            EW2 += math.exp(s[i] + s[j] - shared)
    return {"EW": EW, "EW2": EW2, "LB": EW * EW / EW2, "ratio": EW / EW2}

def audit_split(receipt):
    veto, gap, expo = [], [], []
    for b in receipt.get("blocks", []):
        c, d = b["check"], b.get("detail", "")
        if c == "zero_closed_settled_started":
            veto.append(b)
        elif c == "no_cross_ticket_contradictions":
            parts = d.split(" ")
            same_market = len(parts) >= 4 and parts[0] == parts[3]
            (veto if same_market else expo).append(b)
        elif c == "no_duplicate_no_legs_across_tickets":
            expo.append(b)
        elif c in ("calibrated_model_p", "unscreened_price_proxy"):
            gap.append(b)
        else:
            veto.append(b)          # unknown checks stay binding
    for i, l in enumerate(receipt["ticket_snapshot"]["legs"]):
        a, bd = l.get("side_ask"), l.get("side_bid")
        if a is not None and bd is not None and a - bd > 0.0501:
            veto.append({"check": "SS_V6_WIDE", "leg_index": i})
        if (bd is None or bd < 0.30) and ((a or 1) - (bd or 0)) >= 0.0799:
            veto.append({"check": "SS_V2_EMPTY_BOOK", "leg_index": i})
        if l.get("side") == "yes" and l.get("player") and not l.get("protected"):
            veto.append({"check": "SS_V4_NOT_PROT", "leg_index": i})
    if receipt["ticket_snapshot"].get("protected_picks") is not True:
        veto.append({"check": "SS_V4_PP_OFF"})
    return {"schema": "cla396.audit_split.v1", "veto": veto, "data_gap": gap,
            "exposure": expo, "placer_may_send": len(veto) == 0,
            "action": "none", "stake_usd": 0}
```

In `ticket_metrics`, `la` = Σ ln ask and `lm` = Σ ln mid, so `S = la − lm` = ln(mid_mult) − ln(ask_mult) = Σ ln(ask/mid). Check value from README P1: S = 1.114 for `D27_PROT_A_1000X`.

A note for implementers: `kappa_trim` applies `keep()` before the stopping test, so a mandatory leg is never cut even after the target is reached. The jq trim in README P7 has no mandatory set.

### 9.1 Shadow-output schemas

**`cla396.leg_rules.v2`** extends `cla373.leg_rules.v1` with: `mid, w_mid, ss_v7 (bool), kappa_rank`.

**`cla396.ticket_rules.v1`**: `asof_utc, wave, ticket_tag, venue, target_multiple, n_legs, ask_mult, mid_mult, S, quote_mult|null, EV_mid|null, dominated (bool), trim_k|null, trim_ask_mult|null, trim_p_gain|null, n_veto, n_data_gap, n_exposure, flags[] (LOW_EV_MID, SS_T2_DOMINATED, SS_T3_OVER_BUDGET, SS_V7_LEGS), verdict (OK|VETO), action:"none", stake_usd:0`.

**`cla396.wave_rules.v1`**: `asof_utc, wave, n_tickets, EW, EW2, LB, ratio, max_player_share, n_cross_ticket_brackets, n_dup_leg_reuse, action:"none", stake_usd:0`.

**`cla396.postmortem.v1`**: `ticket_tag, won, p_mid, p_ask, cum_won_minus_p_mid, poisson_tail, n_veto_placed, S, missed_legs[] {ticker, w_mid, trimmed_by_T2 (bool)}`.

---

## 10. Promotion and retirement criteria

Promotion means "binds the placer", and Blaine decides. Forward tests use slates after the holdout opens.

| Rule | Promote if | Retire if |
|---|---|---|
| SS-A2 receipt binding, SS-V1 binding | Standing order already (immutable pre-bet snapshots; pre-game tickets). Needs only Blaine's yes to wire into the placer | — |
| SS-A1 split | Replay done: every started-game leg caught (633/633). Target "VETO on 10% or fewer of pre-game tickets" once the builder respects SS-V6; Dec 27 was 15/32 on width alone | A VETO check fires on more than 50% of compliant tickets for two slates (it has become noise again) |
| SS-T2 dominated trim | Dominance argument plus a check over the next 20 quoted tickets: the trimmed ticket fills at 0.70 × the untrimmed fill multiple or better | Trimmed tickets fill under 0.5× on 10+ quotes (credit too thin to keep the payout) |
| SS-V7 spread-waste veto | The premise holds forward: on the next 300 placed legs with ask 95c+ and width 3c+, hit − mid ≤ +1 pp (wide legs not secretly better than mid), game-clustered | Those legs hit above the mid by +2 pp or more (z ≥ 2): then the spread is not all cost |
| SS-T3 spread budget | The premise holds (as for SS-V7), and over the next 150 graded tickets the realized wins stay at or below Σ P_mid + 2√(Σ P_mid). Then the budget is a calibration-correct way to size tickets | Realized wins exceed Σ P_ask over 150+ tickets (the asks were right after all) |
| SS-W1/W4 diversification and share cap | Remain telemetry unless Blaine states that P(≥ 1 winner per slate) is an objective. Then the second-moment LB becomes the wave objective | — |
| SS-D5/D6 | Dabble graded slips: mid-based P(16/16) Brier ≤ ask-based on 30+ slips | Ask-based wins on 30+ slips |

**Forward checks registered (sealed until the holdout opens):**
- (a) Dec 27 wave: Σ P_mid = 0.054 expected winning tickets. The prior is that P(no Dec 27 ticket wins) ≥ 0.946.
- (b) The 28 Dec 27 legs at exactly 6c width: hit − mid, prior within ±3 pp.
- (c) The 41 Dec 27 legs with `w_mid` ≥ 0.5: hit − mid, prior ≤ +1 pp.
- (d) CLA-373's Castle/Murray/Miller legs and its 238 near-start legs, unchanged.

**Multiple-testing ledger (this brief):**
- 10 width × half calibration cells;
- 4 leg-count ticket-calibration bins;
- 4 leg classes and 4 `*PROT` ask bands for waste;
- 1 trim counterfactual (one ordering, κ);
- 1 second-moment wave calculation;
- 1 pool lint;
- 2 receipt-split replays (core and full).

None of these selects legs on outcomes; all are descriptive or design checks. None is a promotion candidate on t-stat grounds.

---

## 11. Limitations

- **Ticket outcomes are sparse.** There were 2 wins in 248 tickets at the ask and 0 in 48 at the mid. Ticket-level calibration is suggestive (P = 0.014 at the ask, optimistic under shared legs), not decisive. The ticket rules rest on leg-level calibration (4.2, and CLA-275/369/384), not on ticket wins.
- **The trim counterfactual is not quoted.** Trimmed tickets were never sent for quotes. Holding the payout at the observed fill is an assumption; CLA-360's credit table suggests 0.73× in the 300–1,000x range. Either way the capped tickets gain over 100× in P(win).
- **Protected settlement is not modelled separately.** Voids settle scalar and protected exits settle at the pre-game fair price. Both are assumed priced into the mid. Neither is modelled separately in EV_mid.
- **Independence.** Legs are treated as independent at the mid for P(win) and the second moment. CLA-374 measured same-game line correlation at 0.10–0.17 (props about 0). Positive same-game correlation would raise both E[W] and E[W²] a little, but would not change the spread or cap results.
- **NFL/NHL availability (CLA-373 open item) is untested.** `shadow_placed_ticket_legs_v4` carries no availability tier for any of its 716 NFL or 1,773 NHL player rows. A real test needs NFL `injuries_current_*` snapshots (50 on disk) joined to box-score played flags, which is a separate extract.
- **The Dec 28 pool was early.** The lint uses the 8:56 PM pool, more than 14 hours before the first start and before player props were listed.
- **The calibration table depends on tracker coverage.** It uses tracker bid and ask at the last look, not the placer's own bid at fill. It covers the 2,815 unique placed legs with a tracker quote, out of 5,123 with an ask.

---

## 12. Files

All in `research/claude_architect/reports/CLA-396_scripts/`:
- `README.md`: programs P1–P11 verbatim, with check values;
- `fills_d26_d27_mult.jsonl`: 68 Dec 26–27 fills with ask, mid and fill multiples (prices only);
- `fill_settle_pre27.jsonl`: fills and settlements for slates before Dec 27;
- `receipt_split.jsonl`: 58 receipts, block counts and snapshot-derived veto counts;
- `trim_counterfactual_d27.json`: the per-ticket κ trim and wave totals.

CLA-373's extracts (`CLA-373_scripts/d27_legs.jsonl`) and CLA-300's (`shadow_placed_ticket_legs_v4.jsonl`) were reused unchanged.
