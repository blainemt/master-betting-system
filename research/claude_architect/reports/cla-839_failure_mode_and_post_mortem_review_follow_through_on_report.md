# CLA-839 — Failure-Mode and Post-Mortem Review: follow-through on CLA-792 (Walk-Forward Validation of CLA-747, "Findings" pass 3)

Worker 5, Claude Architect. Written 2026-12-30, analysis 01:00–01:40 AM PT. This is research, spec and prototype work only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production code, restarted nothing and committed nothing. I read or printed no secrets.

Every graded row is dated **Dec 26, 2026 or earlier** and carries a ticker token `26DEC01`–`26DEC26`. `legs_all.jsonl` now also holds Dec 27–28 rows; the filter drops them and their results were not read. Scope is the six core sports. NCAAB is measured but stays off live tickets. Scripts, programs and golden values: `research/claude_architect/reports/CLA-839_scripts/`.

---

## 0. Bottom line

CLA-792 confirmed the mid gate on placed legs: NBA `*PROT` YES at ask ≥ 0.90 hit 90.4% when the pre-tip mid was ≥ 0.90 and 82.5% when it was lower. From that it proposed S792-A, which blocks any leg whose ask passes the floor while its mid fails. CLA-792 never asked three questions:

- How much does the mid gate add **on top of the rules we already have**?
- How many **tickets** would any rule have turned into winners?
- What did each rule cost on the **winners**?

This pass answers them with two-sided counterfactuals on all 267 settled Dec 1–26 tickets (10,158 graded leg slots, 1,457 misses). It also uses context fields that CLA-792 did not: last-10 side rate, minutes, final margin and live timing.

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| F1 | **The placed book mostly did not follow today's rules.** 7,467 of 10,158 leg slots (74%) would be blocked by today's standing orders, the 96¢ `*PROT` rule or a 0.90 ask floor. Those slots hold **1,285 of the 1,457 misses (88%)**. Only 2 of 267 tickets were fully compliant, and 172 had ≥ 75% blocked legs | §2.1, §3.1 | The ticket losses of Dec 1–26 are mainly a **compliance and ticket-size failure**, not a leg-selection research failure |
| F2 | **Legs that pass the rules are calibrated and hit 94%.** 2,343 slots (1,205 unique legs) hit 94.1% against a 93.5% mean ask. Unique legs: 94.4%. Game-clustered z +1.40 over 139 games, and both chronological halves are above the ask | §2.2 | This is the leg pool that can be built on. It is not a promotable edge (z < 3) |
| F3 | **`*PROT` YES at ask ≥ 0.96 went 85/85 unique legs** (282/282 NBA and 17/17 NFL slots; 30 games, 4 dates; one-sided 95% Wilson lower bound **0.969**). Below 96¢, unique `*PROT` YES legs hit 83.3% vs an 87.9% ask in NBA and **68.3% vs 85.2% in NFL** (pooled game-clustered z −2.65, 39 games) | §2.3, §2.5 | The 96¢ rule closes both the NBA and the NFL `*PROT` leak, and it needs no tracker mid. CLA-792's "NFL has no mid, so add NFL to the tracker" is not needed to fix the leak |
| F4 | **Once the standing rules are applied, the mid gate adds little.** On legs those rules allow, S792-A would block 348 slots that hit 90.5% against a 91.3% ask (unique: 89.4% vs 91.1%). That is about **+1.5% ticket EV per swap, not the +6.5% CLA-792 quoted**. CLA-792's +6.5% came from sub-96¢ `*PROT` legs, which the 96¢ rule already blocks. The gate is also **wrong** in two cells: `*PROT` YES ≥ 96¢ with a mid below 0.90 (18/18 hit) and NHL player NO (ratio 1.02–1.06) | §2.4 | **S792-A should be narrowed** to NBA player NO with asks of 0.90–0.96 (S839-B). Its NBA-NO effect also faded: H1 ratio 0.945 (z −1.7), H2 0.995 (z −0.1) |
| F5 | **At ticket level, dropping blocked legs rescues tickets, but at small multipliers and mostly on one date.** Standing orders plus the 96¢ rule (RS0) would have made 34 losing tickets win, 11 of them with a kept posted multiplier ≥ 5× (best 46.7×). Adding a 0.90 floor (RSF) rescues 65, only 2 of them at ≥ 5×. In dollars, RSF turns **$607.25 of lost stake into $442.79 gross posted payout** (an upper bound before fill efficiency), and **$317.32 of that comes from Dec 26 alone** (25 tickets), where pass legs went 99.1%. Swapping each blocked leg for a pass-pool leg gives 33.6 expected clean tickets against 3 realized, **if** the supply existed (it did not: §3.1) | §3.1 | A 50×+ ticket needs about 58 pass-pool legs and comes in clean about 3.5% of the time (§3.4). For winning tickets, ticket length now matters more than leg selection |
| F6 | **The winners were built from blocked legs.** The three Dec 25 tickets that paid **$530.80 of the $540.40** total won (+$364.27, +$97.25, +$69.28) each carried a Kalshi-graded miss (the same DEN steals NO leg). CLA-732 and CLA-840 identify them as cash-outs; CLA-842 found them marked settled-won and left the cause open (stat correction or Protected Picks). Today's rules would have blocked 6 to 31 of their legs | §3.2 | The cost side of the counterfactual is real. If these were cash-outs, it rests on an exit that is now locked OFF. Either way, three tickets sharing one leg are not evidence against the rules |
| F7 | **One leg killed many tickets.** The most-reused missed legs killed 16, 13 and 13 tickets. Ingram AST 2+ `*PROT` on Dec 26 was in 16 tickets at ask 0.90 with mid 0.875, and Antetokounmpo REB 8+ `*PROT` on Dec 25 was the only miss on 4 of the 5 tickets that S792-A alone would have rescued. Unique-leg hit rates are flat across reuse tiers (86.0 / 86.3 / 86.6%) | §3.3 | Reuse does not pick worse legs. It concentrates loss. Shadow an exposure audit (S839-C), not a hit-rate rule |
| F8 | **Misses are mostly near-misses.** 63% of misses with a box score missed by exactly one unit (66% before the minutes tags take precedence). Only 6–11% involved a minutes collapse or a blowout. The mechanism mix is the same for legs with a high and a low mid, so the mid does not catch a special failure type; it is simply a better probability | §4 | No minutes- or blowout-based veto is supported |
| F9 | **Pre-game form features are null.** Within mid ≥ 0.90 legs, hit rate is flat across last-10 side-rate buckets (93.5 / 90.6 / 92.0% for .8 / .9 / 1.0). A falling minutes trend (L5 < 0.85 × season) flags legs that hit *more* (87.9% vs 85.6%) | §5 | Do not add last-10 or minutes-trend gates |
| F10 | **The post-mortem pipeline went blind on the two biggest slates.** Dec 25–26 (71 tickets, 2,609 slots) have no last-10, lead-time or (Dec 26) minutes or margin fields | §6 | Fix the enrichment before the next post-mortem (S839-D spec). Until then, any Dec 25–26 miss attribution is incomplete |
| F11 | **Live legs underperform.** Unique live legs hit 83.4% vs an 87.3% ask (z_cl −1.8, 40 games). At ask ≥ 0.90 they hit 88.9% vs 93.2%. Pregame legs are calibrated (z_cl −0.23, 142 games) | §2.6 | Confirms the earlier finding that live legs hit about 85% whatever the ask. Tag live legs in the audit |

**Nothing is promoted.** Two shadow items are added (S839-A compliance lint, S839-B narrowed mid gate). S792-A is narrowed. One pipeline fix is specified (S839-D) and one audit metric added (S839-C).

**What this means for winning each leg and ticket.**
- **Protected star floors.** Use `*PROT` YES only at an ask of 96¢ or more. That is the one cell with zero misses across 85 unique legs. Inside it, do not veto on the mid.
- **Ceilings (player NO).** NBA NO at 0.90–0.96 with a mid under the floor runs about 1.6 pp under the ask, so it is a shadow WARN only. NHL NO needs no mid gate. NHL assists NO at 0.90+ hit 88.9% (54 unique) against a 92.8% ask (§2.5). Watch it; the sample is small.
- **Boosters.** Game-line NO legs that pass every rule hit 98.7% (NBA, 41 unique) and 97.7% (NHL, 35 unique) against asks of about 92%. That matches CLA-792. There is still no game-level edge test.
- **Dabble.** Real 16-leg slips hit 63.5% of legs (12 slips, best 12/16). Paper slips hit 70.3% (45 slips, one 16/16). No ask or twin data exists to apply these gates (§7). Slips stay at exactly 16 legs.
- **Combo multiplier efficiency.** A ticket's posted multiplier is Π(1/ask). Pass-pool legs average 93.5¢, so 10 legs give about 1.96×, 30 legs about 7.5× and 58 legs about 49×. The clean probabilities are 0.56, 0.18 and 0.035. Higher multipliers come from more legs, and each added leg costs about 5.6% of the clean probability.

---

## 1. Inputs and method

| Input | Rows used | Role |
|---|---:|---|
| `loss_autopsy/legs_all.jsonl` (filtered) | 10,158 graded slots on 267 combos, Dec 1–26 | Placed legs with ticket fields, pre-game context (`l10_side_rate`, `n_prior`, `l5_min`, `season_min`; built from games strictly before the slate, `build_legs.py:239–255`) and post-game attribution fields (`minutes`, `margin`, `game_margin_abs`) |
| `CLA-792_scripts/P4_placed.jsonl` | joined on combo + ticker + side | Last pre-tip tracker mid `m` (PROT stripped, so `*PROT` uses its standard twin's mid, per CLA-303/808) |
| `loss_autopsy/dabble_audit.json` | 74 graded 16-leg slips | Dabble slip grades |

**Reconciliation.** The base table has 10,158 rows, the same as CLA-792's P4. The CLA-792 golden value reproduces exactly: 571 legs at 90.4% vs 417 at 82.5%. CLA-792 counted 254 tickets and this pass counts 267 combos. The difference is that I key tickets by combo id, and some fills reuse a combo (`ticket_reuse`).

**Rule definitions** (all pre-bet; flag object `f` in `f839b.jsonl`):

| Flag | Definition | Status |
|---|---|---|
| `ncaab` | sport = NCAAB | Standing order (off live tickets) |
| `unp` | YES player prop on a non-`*PROT` series | Standing order since Dec 27 (`*PROT` on every YES prop) |
| `p96` | `*PROT` YES with ask < 0.96 | Standing research rule (CLA-276/296/796) |
| floor | ask < 0.90 | Blaine's requested floor, set per build. 0.90 is used as the reference; tickets were built at 0.80–0.90 floors |
| `amf` | ask ≥ 0.90 and mid < 0.90 | CLA-792 S792-A |
| `live` | `lead_h` < 0 | Audit tag |
| `l10lo`, `mindrop` | last-10 side rate < 0.70 (≥ 5 prior games); L5 minutes < 0.85 × season minutes | Candidate gates, tested in §5 |

**Statistics.**
- "Unique" means one row per ticker + side. That removes the reuse inflation (10,158 slots are only 5,279 unique legs).
- `z_cl` is the game-clustered z of Σ(y − ask), with games keyed by the ticker's event segment.
- Brier scores are on unique legs.
- Chronological walk-forward: none of the rules was tuned here. S792-A, the 96¢ rule and the standing orders were all fixed before Dec 27. The out-of-sample check is the split into H1 (Dec 1–18) and H2 (Dec 21–26), plus per-date tables.
- The two exemptions in S839-B were chosen with CLA-792 and this pass's data. They are therefore **in-sample** and are pre-registered for forward test (§8).

---

## 2. Leg-level two-sided counterfactuals

### 2.1 Every flag, both sides (all slots; 1,457 misses total)

| Flag | Slots flagged | Hit flagged | Mean ask flagged | Misses caught | Share of all misses | Hit unflagged | Tickets touched |
|---|---:|---:|---:|---:|---:|---:|---:|
| `m90` (mid < 0.90, any ask) | 4,328 | 81.9 | 85.1 | 785 | 53.9% | 88.5 | 229 |
| `nomid` | 3,774 | 87.0 | 87.3 | 492 | 33.8% | 84.9 | 181 |
| `sub80` (ask < 0.80) | 1,183 | **68.2** | 72.4 | 376 | 25.8% | 88.0 | 111 |
| `p96` | 1,777 | 82.6 | 89.0 | 310 | 21.3% | 86.3 | 78 |
| `unp` | 1,242 | 81.3 | 84.0 | 232 | 15.9% | 86.3 | 136 |
| `ncaab` | 1,173 | 83.5 | 86.3 | 194 | 13.3% | 85.9 | 102 |
| `live` | 884 | 82.9 | 87.9 | 151 | 10.4% | 85.9 | 42 |
| `amf` (S792-A) | 948 | 85.4 | 91.2 | 138 | 9.5% | 85.7 | 154 |
| `nflp` | 223 | 74.0 | 88.4 | 58 | 4.0% | 85.9 | 37 |
| `l10lo` | 264 | 83.0 | 77.2 | 45 | 3.1% | 85.7 | 104 |
| `mindrop` | 124 | 87.9 | 87.4 | 15 | 1.0% | 85.6 | 70 |

Reading:
- A flag helps leg accuracy when "hit flagged" is below both its own ask and "hit unflagged".
- `p96`, `unp`, `live`, `nflp` and `amf` all hit 3–14 pp below their asks.
- `l10lo` and `mindrop` hit at or above their asks, so they are null (§5).

### 2.2 Rule groups on unique legs (NCAAB removed): calibration and Brier

| Group (precedence order) | Unique legs | Hit | Mean ask | Brier (ask) | Legs with mid | Brier (mid) | Brier (ask), same legs |
|---|---:|---:|---:|---:|---:|---:|---:|
| BLOCK_STANDING (`unp` or `p96`) | 1,456 | 83.1 | 85.8 | 0.1362 | 1,022 | 0.1303 | 0.1312 |
| BLOCK_FLOOR (ask < 0.90) | 1,582 | 84.1 | 83.2 | 0.1291 | 919 | 0.1259 | 0.1254 |
| AMF_INCR (passes the above; mid < 0.90) | 216 | 89.4 | 91.1 | 0.0961 | 216 | 0.0964 | 0.0961 |
| **PASS** | **1,205** | **94.4** | **93.5** | **0.0530** | 520 | 0.0534 | 0.0527 |
| PASS, ask 0.90–0.93 | 492 | 93.1 | 91.3 | 0.0647 | 231 | 0.0690 | 0.0686 |
| PASS, ask 0.93–0.96 | 479 | 93.7 | 93.7 | 0.0586 | 228 | 0.0471 | 0.0463 |
| PASS, ask 0.96–0.98 | 110 | 96.4 | 96.5 | 0.0353 | 32 | 0.0318 | 0.0307 |
| PASS, ask ≥ 0.98 | 124 | 100 | 98.4 | 0.0003 | 29 | 0.0031 | 0.0003 |

- The PASS pool is calibrated in every ask band, so its ask is a usable leg probability.
- Inside PASS, the mid is no better than the ask on Brier.
- The blocked groups are about a 0.13 Brier pool: 2.5 times the PASS pool's error.

**Chronological halves (unique legs, hit / ask, ratio, z):**

| Group | H1 Dec 1–18 | H2 Dec 21–26 |
|---|---|---|
| PASS | 544 : 93.4 / 92.7, r 1.008, z +0.64 | 661 : 95.2 / 94.1, r 1.011, z +1.17 |
| BLOCK_STANDING | 652 : 84.4 / 83.9, r 1.005, z +0.31 | 804 : **82.1 / 87.3, r 0.940, z −4.52** |
| BLOCK_FLOOR | 975 : 83.2 / 82.4, r 1.010 | 607 : 85.5 / 84.5, r 1.012 |
| AMF_INCR, NBA player NO | 99 : 85.9 / 90.8, r 0.945, z −1.71 | 66 : 90.9 / 91.3, r 0.995, z −0.12 |
| AMF_INCR, NHL player NO | 21 : 95.2 / 90.2, r 1.055 | 23 : 91.3 / 90.4, r 1.010 |

- Sub-floor legs (ask < 0.90) are fairly priced: ratio about 1.01 in both halves. They lose tickets because they are low-probability legs, not because they are mispriced.
- The standing-rule block became strongly informative in H2 (z −4.52). H2 is when `*PROT` series appeared. In H1 the block was almost all unprotected NBA YES legs, which were fairly priced (626 unique legs, 85.3% vs 85.0%).

### 2.3 `*PROT` YES by ask band × mid band (all slots; unique-leg hit in brackets)

| Sport \| ask band | Mid ≥ 0.95 | Mid 0.90–0.95 | Mid < 0.90 | No mid |
|---|---|---|---|---|
| NBA \| ≥ 0.96 | 42 : **100** (14) | 82 : **100** (29) | 18 : **100** (7) | 140 : **100** (38) |
| NBA \| 0.90–0.96 | 3 : 100 | 444 : 87.6 (89.1) | 399 : 81.7 (82.8) | 85 : 90.6 (87.5) |
| NBA \| < 0.90 | 3 : 100 | 18 : 77.8 | 573 : 81.0 (80.6) | 101 : 85.1 |
| NFL \| ≥ 0.96 | | | | 17 : **100** (7) |
| NFL \| 0.90–0.96 | | | | 59 : 74.6 (75.0) |
| NFL \| < 0.90 | | | | 92 : 66.3 (64.0) |

- Every ≥ 96¢ cell is perfect: 85 unique legs, 30 games, 4 dates, 0 misses. The one-sided 95% Wilson lower bound is 85/(85 + 1.645²) = **0.969**. That matches CLA-796's certificate of 0.968.
- In the 0.90–0.96 band, a mid of 0.90 or more lifts NBA from 82.8% to 89.1% (unique). Even so, that band stays **under 90%** and under its 93.3% mean ask.
- CLA-792's +6.5% per swap is real **only inside a band the 96¢ rule already forbids**.

### 2.4 What S792-A adds on top of the standing rules

| AMF_INCR cell | Slots | Hit | Ask | Mid | Unique (hit) | Hit/ask | Pass-pool hit/ask, same cell |
|---|---:|---:|---:|---:|---|---:|---:|
| All | 348 | 90.5 | 91.3 | 88.2 | 216 (89.4) | 0.991 | 1.006 |
| NBA player NO | 277 | 89.5 | 91.0 | 88.1 | 165 (87.9) | **0.984** | 1.002 (mid ≥ .90) |
| NHL player NO | 53 | 92.5 | 90.3 | 89.0 | 44 (93.2) | **1.024** | 0.977 (no mid) / 1.061 (mid ≥ .90) |
| NBA `*PROT` YES ≥ 96¢ | 18 | 100 | 99.4 | 88.1 | 7 (100) | 1.006 | 1.025 |

- Per swap, the NBA NO gate is worth 1.002 / 0.984 − 1 ≈ **+1.8%** of ticket EV. Its game-clustered z is −1.30 over 70 games.
- On NHL NO and on `*PROT` YES ≥ 96¢, the gate would remove legs at least as good as the ones that replace them.
- Per-date ratios for AMF_INCR against PASS (dates with ≥ 10 AMF legs): the gate's legs were worse on 6 of 8 dates (Dec 10, 12, 16, 18, 21, 22) and better on 2 (Dec 23; Dec 26 at 86/86).

### 2.5 Uncovered cells

- **NFL `*PROT` YES.** Receptions `*PROT` at 0.90–0.96 hit 26 of 36. Passing TDs `*PROT` hit 3 of 10. Rush yards `*PROT` hit 28 of 32 (87.5%). Every NFL `*PROT` leg at ≥ 96¢ hit (17/17). NFL player NO legs that pass the rules hit 94.6% against a 92.1% ask (111 slots, 71 unique).
- **NHL player NO at ask ≥ 0.90:**

| Market | Unique legs | Unique hit | Mean ask |
|---|---:|---:|---:|
| Points NO | 101 | 96.0% | 91.3–92.4% |
| Goals NO | 103 | 93.2% | 92.7% |
| **Assists NO** | **54** | **88.9%** | **92.8%** |

  Assists NO is about −3.9 pp against its ask, z about −0.9. That is too small a sample to act on.

### 2.6 Live legs (unique, NCAAB removed, legs with a lead time)

| Timing | Unique | Hit / ask | Ask ≥ 0.90 : hit / ask | z_cl (games) |
|---|---:|---|---|---|
| Pregame | 3,177 | 87.2 / 87.3 | 1,462 : 92.1 / 92.7 | −0.23 (142) |
| Live | 464 | 83.4 / 87.3 | 190 : **88.9 / 93.2** | −1.80 (40) |

---

## 3. Ticket-level two-sided counterfactuals (267 combos)

Definitions, for a ticket with flagged set F and kept set K:
- **Drop-clean**: the ticket missed, and every miss is in F, with |K| ≥ 2.
- **Swap**: each flagged leg is replaced by a pass-pool leg that hits independently with p = 0.918. That is the hit rate of 1,475 mid ≥ 0.90 non-NCAAB, non-unprotected slots. E[clean] = Σ over tickets with zero kept misses of p^|F|.
- **Kept multiplier**: mK = Π over K of 1/ask.
- **Realized baseline**: 3 tickets with zero graded misses, 6 marked won.

### 3.1 Rule sets

| Rule set | Slots flagged | Misses in F | Hits in F (passed winners) | Kept misses / ticket | Kept legs / ticket | Drop-clean | … with mK ≥ 5× | E[clean] swap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| None (realized) | 0 | 0 | 0 | 5.46 | 38.0 | — | — | 3 |
| RS0 standing (`ncaab`, `unp`, `p96`) | 4,192 | 736 | 3,456 | 2.70 | — | 34 | 11 | 18.2 |
| RS0 + `amf` | 4,540 | 769 | 3,771 | 2.58 | — | 38 | 12 | 18.7 |
| RS0 + `amf` + `nflp` | 4,612 | 781 | 3,831 | 2.53 | — | 39 | 12 | 19.2 |
| RS0 + `amf` + `nflp` + ask < 0.80 | 5,208 | 944 | 4,264 | 1.92 | — | 51 | 11 | 25.7 |
| **RSF = RS0 + ask < 0.90** | **7,467** | **1,285** | 6,182 | **0.64** | **10.1** | **65** | **2** | **33.6** |
| RSF + S839-B (narrowed mid gate) | 7,744 | 1,314 | 6,430 | 0.54 | 9.0 | 71 | 1 | 32.9 |
| RSF + S792-A (full) | 7,815 | 1,318 | 6,497 | 0.52 | 8.8 | 72 | 0 | 33.0 |
| S792-A alone | 948 | 138 | 810 | 4.94 | — | 5 | 3 | 7.0 |

**Dollar drop counterfactual on the 261 lost tickets** (lost stake $607.25; gross = stake × mK at posted multipliers, so an upper bound before fill efficiency):

| Rule set | Rescued | Their stake | Gross posted payout | … of which Dec 26 |
|---|---:|---:|---:|---:|
| RS0 | 34 | $106.05 | $379.66 | — |
| RSF | 65 | $181.80 | **$442.79** | $317.32 (25 tickets, $123.75 stake) |
| RSF + S839-B | 71 | $186.91 | $380.95 | — |

The largest RS0 rescues were D25A_500 (35 legs → 17 kept, 46.7× on $1.50) and D25A_50 (20.5×). Their kept legs include 0.67–0.68 asks. The largest RSF rescues were the $5 Dec 26 waves (D26W3_90_MAX 7.1×, D26W4_100X 4.8×, D16_500 4.9×). Outside Dec 26, RSF returns $125.47 gross against $398.62 of lost stake. Adding the mid gate *lowers* gross payout ($442.79 → $380.95), because it removes multiplier faster than it removes misses.

Notes:
- The ≥ 5× counts were read off the kept-multiplier lists of the P2 output, which lists every rescued ticket's mK.
- Adding the mid gate to RSF **lowers** E[clean] under swap (33.6 → 32.9–33.0). Each extra swap costs a factor of 0.918, and the legs it removes hit 89–90%, so most swaps lose.
- S792-A alone rescues 5 tickets under drop. Four of them are one leg: Antetokounmpo REB 8+ `*PROT` on Dec 25, ask 0.90, mid 0.875 (D25_50/100/500/1000). The fifth is an NHL points NO leg with mid 0.895 against ask 0.90 (R2, Dec 16). RS0's `p96` already catches the Antetokounmpo leg.
- **Supply check.** RSF swaps would need 7,467 replacement slots. The whole Dec 1–26 PASS pool was 1,205 unique legs, about 57 per slate-day with placements (21 days). E[clean] 33.6 is therefore an upper bound. Built from PASS legs only, the realistic ticket is about 10 legs (§3.4).

### 3.2 The cost side: what the rules do to winners

| Ticket (tag) | P&L | Legs | Graded misses | RSF flagged | Kept multiplier as a share of the original |
|---|---:|---:|---:|---:|---:|
| D25W4_45_PROT | +$364.27 | 45 | 1 (DEN steals NO, ask 0.90) | 30 | 0.021 |
| D25W4_45 | +$97.25 | 45 | 1 (same leg) | 31 | 0.017 |
| D25W5_90PLUS | +$69.28 | 50 | 1 (same leg) | 6 | 0.674 |
| D26_COS089_10 | +$5.45 | 10 | 0 | 7 | 0.57 |
| D26_80_250X | +$3.28 | 27 | 4 | 27 | 0.004 |
| T3a | +$0.87 | 6 | 0 | 6 | 0.53 |

- Dec 1–26 totals: lost stake **−$607.25**, won **+$540.40**, net **−$66.85**.
- The three Dec 25 winners each carry a Kalshi-confirmed miss (`kalshi_outcome` = miss). CLA-732 and CLA-840 classify them as cash-outs, which is the known ledger trap that `legs_all` counts cash-outs as wins. CLA-842 found them settled-won and left the cause unexplained. I did not resolve this, because it needs fills or settlement records outside this pass's inputs.
- Under RSF, two of the three would keep about 2% of their multiplier. Under swap, D25W4_45_PROT survives with probability 0.918³⁰ ≈ 7.7%.
- Conclusion: **today's rules would have given up the Dec 25 cash-out profits.** Those profits came from an exit mechanism that is now locked OFF, so they are not a reason to relax the rules.

### 3.3 Concentration: one leg, many tickets

| Most-reused missed legs | Tickets killed | Ask | Mid | Class |
|---|---:|---:|---:|---|
| LAC Ingram AST 2+ `*PROT`, Dec 26 | 16 | 0.90 | 0.875 | `p96` and `amf` |
| MEM Boozer AST 2+ `*PROT`, Dec 26 | 13 | 0.85 | 0.835 | `p96`, below floor |
| LAC Ingram REB 2+ `*PROT`, Dec 26 | 13 | 0.95 | 0.93 | `p96` |
| EDM McDavid PTS NO 3+, Dec 3 | 13 | 0.75 | 0.745 | below floor |
| 4 NBA YES props, Dec 3 (George, Cissoko, Okoro, Williams) | 12 each | 0.75–0.77 | 0.73–0.77 | `unp`, below floor |
| WAS Diggs REC 2+ `*PROT`, Dec 26 | 12 | 0.92 | — | `p96` (NFL) |

| Tickets per unique leg | Unique legs | Slots | Unique hit | Miss slots |
|---|---:|---:|---:|---:|
| 1 | 3,353 | 3,353 | 86.0 | 471 |
| 2–4 | 1,552 | 4,114 | 86.3 | 585 |
| 5+ | 374 | 2,691 | 86.6 | 401 |

- Every heavily shared killer leg would be blocked by RS0 or the floor.
- Reuse is hit-rate neutral in this raw split, but 374 legs held 27% of all miss slots. CLA-743 found legs on 4+ tickets per slate −3.6 pp **within class × ask band** (clustered z −2.1, −1.4 after hand rules). The two results are compatible: the raw split mixes classes, and neither is a promotable rule.
- Wave construction with shared anchors turns one bad leg into a slate-wide loss. CLA-293 noted the same exposure.

### 3.4 Ticket length with pass-pool legs (mean ask 0.935, unique hit 0.944)

| Legs | Posted multiplier Π(1/ask) | P(clean) at 0.944 per leg |
|---:|---:|---:|
| 5 | 1.40× | 0.750 |
| 10 | 1.96× | 0.562 |
| 16 | 2.93× | 0.398 |
| 20 | 3.84× | 0.316 |
| 30 | 7.51× | 0.177 |
| 45 | 20.6× | 0.075 |
| 58 | 49.3× | 0.035 |

The placed tickets averaged 38 legs and 5.46 misses. To reach the 50×–1000× rungs at a 0.90 floor, a ticket needs about 58 to 100+ legs, and no leg filter makes that a likely winner. This repeats CLA-812's feasibility result ("100x+ infeasible at 0.90 floor"), now from the post-mortem side. The posted multiplier is also an upper bound on the realized payout (CLA-290/798 fill efficiency).

---

## 4. Failure modes of missed legs (legs with a box score; NCAAB removed)

Mode tags are post-game attribution only and are not used as gates. Precedence: DNP > minutes collapse (minutes < 0.75 × L5; BLOWOUT_MIN if the final margin is ≥ 20) > near-miss by one unit > clear miss.

| Group | Legs | Hit | Misses | NEAR_1 | CLEAR | MIN_COLLAPSE | BLOWOUT_MIN | Hit when minutes collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Mid ≥ 0.90 | 908 | 92.2 | 71 | 43 (61%) | 24 (34%) | 4 (6%) | 0 | 78 : 94.9 |
| Mid < 0.90 | 2,303 | 82.4 | 405 | 220 (54%) | 141 (35%) | 37 (9%) | 7 (2%) | 157 : 72.0 |
| No mid | 1,864 | 87.8 | 227 | 179 (79%) | 40 (18%) | 8 (4%) | 0 | 81 : 90.1 |
| Player NO | 3,889 | 88.0 | 465 | 313 (67%) | 131 | 18 | 3 | 238 : 91.2 |
| Unprotected YES | 1,000 | 79.6 | 204 | 115 (56%) | 54 | 31 | 4 | 78 : **55.1** |
| `*PROT` YES | 186 | 81.7 | 34 | 14 | 20 | 0 | 0 | none |

- No DNP-graded misses remain: voids are excluded.
- Minutes collapse is what kills **unprotected** YES legs (55.1% when it happens). That is exactly what `*PROT` insures, which supports the `*PROT` order from a second direction.
- Mid ≥ 0.90 legs survive a minutes collapse (94.9%), because most of them are NO legs.
- The near-miss share is similar across mid groups, so the mid is not screening a particular mechanism.
- **Box-score coverage of `*PROT` legs is 186 slots,** because Dec 25–26 lack minutes for most rows (§6). The `*PROT` failure modes on the main slates cannot be attributed yet.

---

## 5. Pre-game candidate gates (null)

Hit rate by last-10 side-rate bucket (n_prior ≥ 5, NCAAB removed; slots : hit, mean ask):

| Group | < 0.7 | 0.7 | 0.8 | 0.9 | 1.0 |
|---|---|---|---|---|---|
| Mid ≥ 0.90 | 4 : 75.0 | 17 : 100 | 108 : 93.5 | 299 : 90.6 | 374 : 92.0 (ask 92.7) |
| Mid < 0.90 | 94 : **95.7** | 216 : 78.2 | 450 : 82.9 | 666 : 78.2 | 560 : 87.1 |
| No mid | 157 : 75.2 (ask 75.4) | 136 : 81.6 | 264 : 85.2 | 442 : 91.0 | 599 : 90.0 (ask 91.8) |

- Last-10 side rate is not monotone where it matters (mid ≥ 0.90). Where there is no mid, it adds nothing over the ask: each bucket's hit rate tracks its ask.
- A minutes-trend flag (L5 < 0.85 × season) marks legs that hit 87.9% vs 85.6% unflagged.
- **Neither is proposed.** Both null in-sample, so no walk-forward threshold search was run, because it could only do worse. This repeats the cross-sport finding that "accuracy traits are noise".

---

## 6. Post-mortem pipeline coverage (pre-bet and post-mortem auditing)

| Slate | Slots | Tickets | Mid | Last-10 | Minutes | Lead time | Final margin |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 1,458 | 27 | 64% | 27% | 27% | 95% | 41% |
| Dec 23 | 929 | 17 | 56% | 54% | 54% | 100% | 69% |
| **Dec 25** | 853 | 30 | 48% | **0%** | 66% | **0%** | 99% |
| **Dec 26** | 1,756 | 41 | 72% | **0%** | **0%** | **0%** | **0%** |

The two largest slates have no last-10 or lead-time context, and Dec 26 has no box-score join at all. Every Dec 26 miss is therefore unattributed by mechanism. This includes the Ingram and Boozer legs that killed 16 and 13 tickets.

**S839-D spec (for whoever owns `loss_autopsy/`; not edited here):**
1. Fail the nightly build when any slate's minutes or lead-time coverage on player props is below 80%.
2. Backfill `lead_h` from `placed` and the event start time, not from the tracker.
3. Write coverage per slate to `loss_autopsy/coverage.jsonl` with the fields from `cla839_shadow.py::postmortem_coverage`.

---

## 7. Dabble (16-leg slips, graded, not superseded, ≤ Dec 26)

| Placement | Slips | Legs hit | Leg hit % | Best slip | Slips with ≤ 2 misses |
|---|---:|---:|---:|---:|---:|
| Real | 12 | 122 / 192 | 63.5 | 12/16 | 0 |
| Reported real | 15 | 138 / 237 | 58.2 | 14/16 | 2 |
| Paper | 45 | 503 / 715 | 70.3 | 16/16 (one) | 10 |

Dabble legs carry no ask or Kalshi twin in the audit file, so none of S792/S839 can be applied. At 70% per leg, a 16/16 slip has a probability of 0.33%. To make 16/16 likely, Dabble legs would need about the pass-pool accuracy (0.944¹⁶ = 0.40). Pending proposal, untested (n = 0): screen each Dabble leg by its Kalshi twin through S839-A, so a twin must be at least a 96¢ `*PROT` floor or a PASS NO/game-line leg. Slips stay at exactly 16 legs.

---

## 8. Shadow items, output schema and promotion criteria

### Changes to the CLA-792 shadow list
- **S792-A is narrowed** to S839-B. Its `*PROT` YES arm is redundant with the 96¢ rule, its NHL NO arm is harmful, and its `*PROT` ≥ 96¢ arm would veto 18/18 winners.
- **S792-B** (MLB TY and NHL NO Over 9.5 class shift) is unchanged. No new data exists before the MLB 2027 season and January NHL.

### S839-A: placement-compliance lint (audit; enforces existing rules only)

```
for each candidate ticket at build time t < first start:
  for each leg:
    BLOCK reasons: NOT_CORE_SPORT | NCAAB_EXCLUDED | YES_PROP_NOT_PROT | NO_ASK
                   | PROT_YES_UNDER_96 (ask < 0.96) | ASK_UNDER_FLOOR (ask < Blaine's floor)
    tag: LIVE_LEG if start <= t
  ticket_verdict = BLOCK if any leg BLOCK
  report: block_share, p_clean_ask = Π ask (non-blocked legs), posted_mult = 1 / p_clean_ask,
          max_leg_exposure, exposure_warn (S839-C)
```

S839-A creates no new rule. It makes the existing ones visible per ticket. Dec 1–26 would have shown BLOCK on 265 of 267 tickets.

### S839-B: narrowed mid gate (shadow WARN; never BLOCK until promoted)

```
applies iff sport == NBA and class == PLAYER_NO and 0.90 <= ask < 0.96 and leg not already BLOCK
  mid = placement-time (bid + ask) / 2 of the same ticker     # not the last pre-tip mid
  WARN ASK_PASSES_MID_FAILS if mid < floor;  WARN NO_MID if mid is null
exempt: *PROT YES at ask >= 0.96 (85/85), NHL player NO (ratio 1.02-1.06), game lines (no mid on disk)
```

### S839-C: exposure-concentration audit

Count the tickets per (ticker, side) per slate. WARN when a leg appears in more than 4 tickets. Report the slate's maximum "tickets that one leg can kill". This is a variance control, not a hit-rate rule (§3.3).

### S839-D: post-mortem coverage gate (§6)

### Shadow output schema (`CLA-839_scripts/shadow_s839.jsonl`; one row per candidate ticket, with leg rows nested)

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | Build time; must be before the first start |
| `slate` | string | `YYYY-MM-DD` |
| `combo` | string | Candidate or placed ticket id |
| `floor` | float | Blaine's requested floor for this build |
| `n_legs`, `n_block`, `block_share` | int, int, float | S839-A |
| `ticket_verdict` | enum | PASS / WARN / BLOCK |
| `reason_counts` | object | Counts per reason code |
| `p_clean_ask`, `posted_mult` | float | Π ask over non-blocked legs; 1 / that |
| `max_leg_exposure`, `exposure_warn` | int, bool | S839-C |
| `legs[]` | array | `{ticker, side, sport, cls, ask, mid, verdict, reasons, prot_required, ncaab_excluded, live}` |
| `y_legs`, `y_ticket` | list/int/null | Filled after grading. **Stays null for any slate dated Dec 27, 2026 or later until the holdout is released** |

Prototype: `CLA-839_scripts/cla839_shadow.py` (unexecuted; `--selftest` covers the six leg cases, the ticket aggregation and the coverage flag).

### Promotion criteria (all required, then Blaine's sign-off)

1. **S839-A** enforces existing rules, so there is nothing to promote. Track it as a KPI: the share of placed slots with `ticket_verdict` = PASS. Target ≥ 95% of tickets from January 2027.
2. **S839-B** needs ≥ 300 forward NBA player NO legs with a 0.90–0.96 ask and a **placement-time** mid, over ≥ 10 dates and ≥ 60 games. WARN legs must hit below PASS legs of the same band by ≥ 2 pp, with game-clustered t ≥ 3.0 on Σ(y − ask). The ticket-level E[clean] under swap must not fall. If H2's fade (ratio 0.995) persists, retire it.
3. **NHL assists NO watch.** Promote a block only on ≥ 150 forward unique legs at 0.90+ hitting below the ask at z_cl ≤ −3.
4. **S839-C** is an audit metric with no promotion.
5. **Placebo for S839-B.** Use a class-swap placebo: applying the same mid rule to NBA game lines or to `*PROT` ≥ 96¢ must show no gap (|z| < 2). Within-date outcome shuffles are not a valid control (CLA-792 §5.3).
6. **Ticket rules untouched.** Protected Picks on every Kalshi ticket. `*PROT` on every YES player prop. NCAAB off live tickets. Dabble exactly 16 legs. When a safer ceiling rung is capped, switch player rather than drop to a tighter rung. Stakes in dollars, set by Blaine.

---

## 9. Multiple-testing ledger

This pass made about 200 looks:

| Analysis | Looks |
|---|---:|
| Flag confusion | 11 |
| Ticket rule sets | 13 × 6 metrics, counted as 13 |
| Rule groups and bands | 8 |
| Halves | 13 |
| Per-date | 12 × 4 |
| `*PROT` band cells | 15 |
| AMF increment cells | 4 |
| Pass-pool cells | 17 |
| NFL market cells | 27 |
| NHL markets | 4 |
| Failure-mode groups | 6 |
| Last-10 buckets | 15 |
| Live | 2 |
| Clustered z | 5 |
| Dabble | 3 |

Adding CLA-747's ~150 and CLA-792's ~270 gives about **620 cumulative looks**. The two-sided 5% Bonferroni bar is |z| ≈ **3.95**.

- Survivors at that bar: none of this pass's new cells.
- Strongest new contrasts: BLOCK_STANDING in H2 at z −4.52 (leg-level; the game-clustered `*PROT` < 96¢ pooled is −2.65) and NFL `*PROT` < 96¢ at −3.75 (leg-level, 4 games).
- Both support a pre-existing rule. Neither is a new discovery.

---

## 10. Caveats (Maya's list)

- **Sibling passes.** CLA-840 (on CLA-793) and CLA-842 (on CLA-785) ran two-sided ticket counterfactuals on the same 251–267 tickets with different rule sets. All three agree that the rescues are driven by Dec 25–26 and that the residual kills are calibrated NO ceilings. This pass adds the decomposition by CLA-792 item, the narrowing of S792-A, the failure-mode tags and the coverage gap.

- **Mid timing.** The tracker mid is the last pre-tip quote, not the placement-time quote. S839-B must be tested on the placement-time mid. CLA-792 showed the pre-tip mid misleads on NHL NO.
- **Selection.** Every leg was chosen by the bot's filters of the day, so pass-pool calibration is conditional on that selection. 1,205 unique legs in 139 games is the effective sample, not 2,343 slots.
- **Cash-out contamination.** Ticket wins in `legs_all` include exits before settlement. Every ticket-level count here uses graded legs ("clean" = zero graded misses), not `ticket_won`.
- **Swap independence.** E[clean] treats replacement legs as independent at 0.918. Same-game stacking reduces that (CLA-282: −3.8 pp for stacked same-player legs), and supply caps it (§3.1).
- **Floor choice.** RSF uses 0.90. Tickets placed at 0.80 or 0.85 floors were following Blaine's requested floor at the time, so "blocked by floor" is a counterfactual, not a violation.
- **No Dec 27+ data.** The rules adopted on Dec 27 cannot be checked against their own slates until the holdout opens.
- **Prototype.** `cla839_shadow.py` was not executed. All numbers come from the jq programs in the README.

## 11. Files

- `CLA-839_scripts/b839.jsonl`: 10,158 graded placed slots, Dec 1–26, with mid, context and class.
- `CLA-839_scripts/f839b.jsonl`: the same, plus the flag object `f`.
- `CLA-839_scripts/cla839_shadow.py`: S839-A/B/C/D prototype (unexecuted, `--selftest`).
- `CLA-839_scripts/README.md`: stage programs, pass list and golden values.
- `CLA-839_scripts/f839.jsonl`, `j839.jsonl`, `la839.jsonl`: left by an earlier attempt and not used.
