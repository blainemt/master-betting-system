# CLA-740: Failure-mode and post-mortem review, follow-through on the nightly instruction review (Dec 28, 03:00 PT slot), pass 2

**Worker:** Claude Architect, Worker 7. **Written:** Dec 28, 2026, 08:47 to about 09:20 AM PT.
**Builds on:** `research/claude_architect/reports/llmr-nightly_instruction_review-20261228-0300.md` (below, "the review"). No earlier CLA follow-through on the review exists (no report in `reports/` cites it). So "pass 1" here means the review itself.
**Scope and safety:** research only. I placed no orders, sent no RFQs, touched no daemon or production file, and ran no git command. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app. Sports: NBA, NFL, NHL, NCAAB and NCAAF legs appear in the panel. MLB has no placed legs in December. There is no soccer, tennis or UFC.
**Holdout:** every outcome used is for a game on or before Dec 26, 2026. The review's own evidence covers Dec 27–28 tickets. Those settlements are sealed, so I tested the review's proposed rules on the **settled Dec 1–26 tickets** instead, with Dec 26 as the newest forward day. See §9.1 for one sealed-data defect found in a sibling extract and how I handled it.
**Tools:** inline `jq` only. Every program is saved in `CLA-740_scripts/README.md`. The Python prototype in §7 was written but **not executed**, because this runner refuses `python3`.

---

## 1. Summary

The review proposed 41 instruction changes, based on what the fleet did on Dec 27–28. Nine of them make a testable claim about **winning legs or tickets**: C3, C5, C6, C7, C8, G1, G8, S6, and the near-duplicate note in §5. I replayed each one on 264 settled placed Kalshi tickets from Dec 1–26: 10,157 ticket-legs, about 5,040 unique legs and $443 of stake on tickets with a full price record. Each test is two-sided. It counts the losing legs or tickets a rule removes and the winners it would have cost.

1. **Two leg classes account for every excess miss. The review's other leg rules find nothing.** Dropping *PROT YES legs priced under 96c (z −4.47) and NCAAB legs (z −2.17) leaves 3,767 unique legs that hit **0.5 pp above their ask** (z +0.97). The residual is positive in all three chronological periods: +0.5, +0.2 and +1.0 pp. On those residual legs, the review's other leg rules add no signal:
   - "no calibrated model p" (C5): +0.4 pp
   - "model 8+ pts above the ask" (C5, Nov 13 rule): +2.7 pp
   - "ask under 80c": +0.8 pp
   - "NO prop under 90c", a proxy for a non-extreme NO (C7): +1.0 pp
   - "player prop placed 3+ h before the start" (C8): −0.8 pp, z −0.58
2. **The model-gap veto points the wrong way.** On all 167 unique legs where the model was 8+ points above the ask, the legs hit **2.7 pp above the ask**, not below it. The review's §5 called these "the legs most likely to be the false positive". The settled data does not support that as an accuracy veto (n = 167, z +0.79).
3. **A short fill costs money, but it does not predict misses.** On 76 tickets with fill/posted under 0.50, the legs hit 1.3 pp under the ask. On the other 165 tickets they hit 0.9 pp under. The gap between the groups is 0.4 pp. The maker's discount carries almost no information about leg accuracy. The price cost is large, though. At ask-implied leg probabilities, the short-fill tickets were worth **−$93.77 on $132.68 staked (−71%)**, against −$64.64 on $310.23 (−21%) for the rest. Held wins were 0 against 0.30 expected. So the review's short-fill rule (C3) is right on **price** grounds, and killing these tickets would have cost essentially no wins.
4. **The discount grows with the posted multiple, and the pattern holds out of sample.** Median fill/posted by posted multiple:

   | Posted multiple | Median fill/posted, Dec 1–22 (n) | Median fill/posted, Dec 23–26 (n) | EV at ask per $1, Dec 1–22 | EV at ask per $1, Dec 23–26 |
   |---|---|---|---|---|
   | ≤ 50x | 0.87 (28) | 0.96 (18) | −$0.18 | −$0.15 |
   | > 1000x | 0.25 (45) | 0.33 (12) | −$0.69 | −$0.63 |

   Ten of the twelve Dec 23–26 tickets posted above 1000x filled under half their posted multiple. A 1000x rung built by stacking legs past about 1,000x posted mostly pays for legs the maker will not price.
5. **The ladder rungs are near-copies of each other.** Over Dec 21–26, 33 same-day ticket pairs share 60% or more of their legs (Jaccard), and 5 pairs share 90% or more. Examples: D26EVE_PROT_250X vs 500X (J 0.93, all 11 misses shared), D26W4_100X vs MAX99X (J 0.91, identical 85.02x fill), and D26_PROT_500X vs 1000X (J 0.90). A wave of five rungs is close to one bet, five times over. The review noted this for one Dec 27 pair; it is systematic.
6. **Ticket level: swapping flagged legs beats dropping them.** Correct each leg's ask by its class's observed miss rate (−5.7 pp for *PROT YES under 96c, −3.0 pp for NCAAB, +0.5 pp for everything else). On that basis the 251 fully priced tickets should have won 7.96 times. Replacing each flagged leg with a residual-class leg at the **same ask** keeps the multiple and raises expected wins to 9.33 (+17%). On tickets with 10 or more flagged legs, expected wins go from 0.39 to 0.97 (2.5x). Walk-forward on Dec 23–26, using only the Dec 12–22 class estimate, they go from 2.95 to 3.66 (+24%).
7. **The kept legs settle cleanly at the ask-implied rate.** After removing the flagged legs, 29 of the 242 remaining sub-tickets had no misses, against 22.4 expected. Game-level miss counts are over-dispersed (φ = 1.31 across 190 games), but ticket-level counts are not (φ = 1.01), because tickets spread legs over many games. On the evidence here, cross-leg correlation is not what loses tickets. Leg class and leg count are.
8. **Dec 26 forward day:**
   - The Dec 26 tickets with no *PROT leg were mostly the 20 model-free waves placed before the 2:05 PM "Protected Picks absolute" order. Their 136 unique legs hit 86.0% against an 85.6% ask, so they were calibrated.
   - The tickets carrying *PROT legs had 259 unique legs hitting 85.7% against an 89.2% ask (z −1.85). These were mostly the waves placed after 2:05 PM, plus D26_ELYH3Y at 11:45. Of those 259 legs, 170 were *PROT YES under 96c. Without those legs, the rest hit 0.3 pp under the ask.
   - The 4 audited D26LATE tickets had **every leg** blocked as `zero_closed_settled_started`, meaning the legs were on games already under way. All 17 of their misses were on those legs.
   - The audit's "cross-ticket contradiction" check flagged 8 unique legs. All 8 hit, against an 86% ask. That supports the review's T7 claim that this check is a false positive.
9. **Fixes that would have raised ticket hit rates, ranked by measured effect** (full list in §6):
   - (a) Replace, at equal ask, *PROT YES legs under 96c with protected legs at 96c or more, or with game-line legs. *PROT stays mandatory on every YES prop. NCAAB stays off live tickets.
   - (b) Cap the posted multiple near 2x target and re-quote when fill/posted is under 0.50.
   - (c) Limit leg overlap across a wave to a Jaccard of 0.5.
   - (d) Re-check game state at placement (G1).
   - Every other leg veto the review proposed should be dropped or kept as a label only. None goes live without Blaine's yes.

---

## 2. What the review claimed, and what this pass tests

| Review item | Claim relevant to winning legs/tickets | Test here (pre-placement fields only) | Section |
|---|---|---|---|
| C3 / G4 | Refuse fills under 50% of the posted multiple; flag fill/fair under 0.60 | Fill/posted band vs leg excess miss, held wins, EV at ask | §4.1 |
| §5 near-misses | 1000x rung duplicates the 500x rung; maker caps near ~492x | Discount by posted multiple, walk-forward; same-day Jaccard | §4.2, §4.6 |
| C5 | Leg p = min(model, tight mid); no-model-p, model-gap-8 and wide-quote legs barred | Drop/keep leg tests: `nomp`, `gap8`, `wide4`, `ask80` | §4.3 |
| C6 | *PROT YES under 96c is a promotion candidate | `prot96` (already known from CLA-276/296; re-measured as the base) | §4.3 |
| C7 | NO props only at extreme rungs | `no90` proxy (NO prop ask under 90c = market sees 10%+ chance) | §4.3 |
| C8 | Player props only after injury report / within 3 h of start | `early3h`, `early6h` | §4.3 |
| G8 | One NO leg on at most half a wave's tickets | `share50`, plus a walk-forward threshold sweep | §4.4 |
| G1 / T7 | BLOCK stops the order; contradiction check misfires | Dec 26 audit blocks joined to Dec 26 leg outcomes | §4.5 |
| S6 | Leg counts above 100 | Discount and misses by leg-count band | §4.2 |

I did not re-test what CLA-732 (the sibling "Findings" pass) already reported: cash-outs counted as wins and the Dec 25 Derrick Jones Jr. NO ceiling. I also did not re-test the prior-shift recalibrators. I reuse CLA-732's placed-leg panel and add the receipt, audit, fill-quality and overlap joins that it does not have.

---

## 3. Data and method

**Panel.** `reports/CLA-732_scripts/pl732.jsonl` holds one row per placed ticket-leg, Dec 1–26, built from `research/loss_autopsy/legs_all.jsonl`, the tracker paths and tl2 placement times. Fields used:
- ask `a`, result `y`
- raw model `mp_t`
- sport `s` and class `cls`
- `prot` (a `*PROT` market)
- placement time `pt`, start `tip`
- as-of quote `a1`/`b1`

Ticket stake and payout come from `tix732.jsonl`. **I removed every ticket that holds any leg whose ticker date token is 26DEC27 or later**, which dropped one ticket (§9.1). Result: `CLA-740_scripts/tk740.jsonl`, 264 tickets and 10,157 ticket-legs. It contains 2 held winners: a 6-leg ticket on Dec 1 and the 10-leg D26_COS089_10.

**Receipts.**
- `data/real_bets/2026-12-2[56]_*.json` (39 receipts) supply posted, fair, fill and target multiples, `owner_requested`, `protected_picks`, the audit verdict and the time. They are joined on the combo ticker.
- `research/preflight/receipts/2026-12-26/*.json` (26 audits of 5 tickets) supply per-leg block checks. I used the last audit per ticket.

**Definitions.**
- `fm` (net fill multiple) = payout ÷ all-in stake.
- `ap` = Π ask over the ticket's legs. The posted multiple is 1/ap. That matches the receipt `posted_mult` on Dec 26 to within 0.01–0.04: for example, D26_PROT_1000X computes to 0.18 here and 0.18 on the receipt.
- `r` = fm × ap = fill/posted. At ask-implied leg probabilities, a ticket's expected return per $1 is exactly r − 1. So r is the multiplier-efficiency number.
- **Leg tests use unique legs** (ticker + side, first copy), because one leg can sit on up to 20 tickets (copy inflation, CLA-715).
- Gap = mean(y − a) in pp.
- z = Σ(y − a) / √Σ a(1 − a).
- Brier = mean (a − y)².
- **Two-sided ticket counterfactual, per rule:**
  - "rescued" is a losing ticket whose misses are all on dropped legs.
  - "winners touched" is a held winner that loses at least one leg.
  - "one short after" counts tickets left with exactly one miss on kept legs.
- **Chronological splits:**
  - p1 = Dec 1–11 (before the Dec 11 short-fill coaching)
  - p2 = Dec 12–22
  - p3 = Dec 23–26
  - Threshold sweeps choose on p1+p2 and are scored once on p3.

---

## 4. Results

### 4.1 Short-fill rule (C3): a price problem, not an accuracy signal

**Tickets by fill/posted band** (241 tickets with a complete price record):

| fill/posted r | Tickets | Ticket-legs | Misses (exp. at ask) | Gap per copy | Held wins (exp. at ask) | Stake | EV at ask |
|---|---|---|---|---|---|---|---|
| < 0.30 | 36 | 2,090 | 316 (263.9) | −2.5 pp | 0 (0.03) | $64.19 | −$53.71 |
| 0.30–0.50 | 40 | 1,726 | 247 (216.1) | −1.8 pp | 0 (0.27) | $68.49 | −$40.05 |
| 0.50–0.60 | 32 | 1,118 | 196 (172.9) | −2.1 pp | 0 (0.16) | $51.92 | −$23.07 |
| 0.60–0.80 | 59 | 2,138 | 303 (264.7) | −1.8 pp | 0 (0.74) | $95.74 | −$29.45 |
| ≥ 0.80 | 74 | 2,354 | 294 (262.1) | −1.4 pp | 1 (6.40) | $162.57 | −$12.11 |

**Unique legs, short (r < 0.5) vs ok, by period:**

| Period | Group | Unique legs | Hit | Ask | Gap | z | Brier (ask) |
|---|---|---|---|---|---|---|---|
| p1 Dec 1–11 | ok | 1,387 | 84.4% | 85.2% | −0.8 | −0.86 | 0.1240 |
| p1 | short | 655 | 85.8% | 85.7% | +0.1 | +0.11 | 0.1135 |
| p2 Dec 12–22 | ok | 1,306 | 86.0% | 87.2% | −1.3 | −1.38 | 0.1143 |
| p2 | short | 895 | 84.7% | 87.1% | −2.4 | −2.18 | 0.1256 |
| p3 Dec 23–26 | ok | 939 | 89.7% | 90.2% | −0.5 | −0.56 | 0.0901 |
| p3 | short | 561 | 87.0% | 88.3% | −1.3 | −0.96 | 0.1117 |
| all | ok | 3,632 | 86.3% | 87.2% | −0.9 | −1.66 | 0.1118 |
| all | short | 2,111 | 85.6% | 86.9% | −1.3 | −1.82 | 0.1182 |

**Reading.**
- Short-fill legs are 0.4 pp worse overall. They were better in p1 and worse in p2 and p3. That is too small and too unstable to use the maker's discount as a leg-accuracy signal.
- The per-copy gap rises toward the short bands (−2.5 vs −1.4 pp) because short tickets carry more *PROT YES legs under 96c, not because the maker knows something.
- Price is the real effect. A short ticket gives back about 71% of its stake in expectation before any leg miscalibration is counted.
- Two-sided: killing the 76 short-fill tickets saves $132.68 of stake and costs 0.30 expected held wins (0 observed).

### 4.2 Multiplier efficiency: the discount rises with the posted multiple and the leg count

**By leg count** (241 tickets):

| Legs | Tickets | Median r | r < 0.5 |
|---|---|---|---|
| 1–19 | 45 | 0.86 | 3 |
| 20–39 | 104 | 0.61 | 36 |
| 40–59 | 54 | 0.70 | 14 |
| 60–99 | 33 | 0.39 | 20 |
| 100+ | 5 | 0.18 | 3 |

**By posted multiple, walk-forward** (train Dec 1–22, test Dec 23–26):

| Posted | Train n | Train median r | Train short | Train EV/$1 | Test n | Test median r | Test short | Test EV/$1 |
|---|---|---|---|---|---|---|---|---|
| ≤ 50x | 28 | 0.87 | 3 | −0.18 | 18 | 0.96 | 1 | −0.15 |
| 50–250x | 58 | 0.67 | 7 | −0.29 | 23 | 0.76 | 2 | −0.21 |
| 250–1000x | 41 | 0.61 | 14 | −0.38 | 16 | 0.51 | 8 | −0.41 |
| > 1000x | 45 | 0.25 | 31 | −0.69 | 12 | 0.33 | 10 | −0.63 |

Across all dates, tickets posted above 1000x had a median **net fill of 623x**. RFQ makers appear to cap payout in the high hundreds whatever the posted multiple. This is consistent with the ~492x and ~549x caps the review saw on Dec 27 and with the identical fills here: D26EVE_PROT_250X and 500X both filled at 549.8x, and three Dec 26 tickets filled at 85.02x.

Every leg added past the maker's cap lowers the ticket's hit probability by its ask and adds no payout. **A 1000x rung should be posted at about 1,000–1,300x, not 6,000x.** D26_PROT_1000X was posted at 6,589x with 125 legs and filled at 1,168x (r 0.18). D26EVE_PROT_1000X was posted at 6,325x and filled at 1,038x (r 0.16). At D26_PROT_1000X's mean leg ask of about 0.93, posting at 6,589x instead of about 1,000x took roughly 26 extra legs. Each one cut the ticket's hit probability by a factor of about 0.93, and none of them raised the fill.

### 4.3 Leg-drop rules: two-sided counterfactuals

Unique legs, Dec 1–26. "Drop" is the legs the rule removes; "keep" is the rest. Ticket columns count copies on the 264 tickets.

| Rule (review item) | Drop: unique legs | Drop: misses (exp.) | Drop gap | Drop z | Drop Brier | Keep gap | Keep Brier | Miss copies removed / 1,396 | Rescued tickets | Winners touched | Tickets touched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `prot96` *PROT YES under 96c (C6) | 642 | 116 (79.2) | **−5.7** | **−4.47** | 0.1480 | 0.0 | 0.1078 | 310 | 26 | 0 | 78 |
| `ncaab` (standing exclusion) | 634 | 112 (93.2) | −3.0 | −2.17 | 0.1379 | −0.4 | 0.1096 | 194 | 10 | 0 | 102 |
| `nomp` no model p (C5) | 1,895 | 269 (243.3) | −1.4 | −1.81 | 0.1162 | −0.4 | 0.1110 | 566 | 73 | 0 | 92 |
| `wide4` as-of spread over 4c (C5) | 58 | 10 (6.5) | −6.0 | −1.48 | 0.1361 | −0.6 | 0.1127 | 23 | 1 | 0 | 56 |
| `share50` NO under 95c on over half the day's tickets (G8) | 51 | 9 (5.4) | −7.0 | −1.66 | 0.1425 | −0.7 | 0.1130 | 40 | 1 | 0 | 30 |
| `ask80` ask under 80c | 695 | 207 (199.8) | −1.0 | −0.61 | 0.2070 | −0.7 | 0.0988 | 376 | 27 | 0 | 109 |
| `early3h` prop placed 3+ h before start (C8) | 825 | 129 (124.0) | −0.6 | −0.50 | 0.1275 | −0.6 | 0.1096 | 218 | 15 | 0 | 103 |
| `early6h` | 163 | 24 (28.4) | +2.7 | +0.93 | 0.1380 | −0.7 | 0.1119 | 49 | 1 | 0 | 43 |
| `no90` NO prop under 90c (C7 proxy) | 1,435 | 238 (243.3) | +0.4 | +0.38 | 0.1326 | −1.2 | 0.1057 | 467 | 29 | 0 | 199 |
| `gap8` model 8+ pts above ask (C5, Nov 13) | 167 | 41 (45.4) | **+2.7** | +0.79 | 0.1825 | −0.8 | 0.1107 | 82 | 1 | 0 | 88 |

Notes:
- "Rescued" overstates the value of the broad rules. `nomp` removes 38% of all ticket-legs, so a "rescued" ticket is a different, much smaller ticket. The calibration columns are the fair comparison.
- No rule touches either held winner. That is a property of the two winners, not a strength of the rules: both are small tickets with no flagged class.
- A high drop Brier (`ask80` 0.207, `gap8` 0.183) reflects lower asks, not worse calibration. Compare the gaps instead.

### 4.4 Stacking: what is left after the two existing blocks

Remove `prot96` ∪ `ncaab`. The remaining **3,767 unique legs hit +0.5 pp above the ask** (467 misses against 486.4 expected, z +0.97). By period: p1 +0.5 (n 1,239), p2 +0.2 (n 1,521), p3 +1.0 (n 1,007).

**Incremental rules on that residual:**

| Rule | Drop: unique legs | Drop gap | z | Misses (exp.) | Keep gap |
|---|---|---|---|---|---|
| `nomp` | 1,303 | +0.4 | +0.48 | 156 (161.6) | +0.6 |
| `gap8` | 98 | +2.7 | +0.60 | 25 (27.6) | +0.4 |
| `ask80` | 496 | +0.8 | +0.38 | 142 (145.8) | +0.4 |
| `no90` | 1,276 | +1.0 | +0.97 | 204 (216.8) | +0.2 |
| `early3h` | 608 | −0.8 | −0.58 | 93 (88.1) | +0.9 |
| `unprotyes` (non-*PROT YES prop) | 841 | +0.1 | +0.12 | 135 (136.2) | +0.6 |
| `wide4` | 41 | −5.4 | −1.10 | 7 (4.8) | +0.6 |
| `share50` | 26 | **−17.0** | **−2.95** | 7 (2.6) | +0.6 |

**Stability by period** (whole panel, before stacking):

| Rule | p1 Dec 1–11 | p2 Dec 12–22 | p3 Dec 23–26 |
|---|---|---|---|
| `prot96` | (none placed) | −6.9 (n 303, z −3.56) | −4.7 (n 339, z −2.76) |
| `ncaab` | −2.9 (n 490) | −3.1 (n 144) | (excluded) |
| `nomp` | +0.8 (281) | −1.6 (1,440) | −2.5 (174) |
| `share50` | +3.4 (25) | −17.0 (26) | (none) |
| `wide4` | −7.1 (17) | −12.8 (13) | −2.3 (28) |
| `gap8` | +3.6 (133) | (none) | −1.0 (34) |
| `early3h` | −1.2 (587) | −0.7 (201) | +8.9 (37) |

The `nomp` drift toward negative in p2 and p3 comes from *PROT legs, which mostly carry no model p. It disappears once `prot96` is removed (+0.4 on the residual).

**Shared-NO threshold sweep (G8), walk-forward.** Residual NO legs under 95c, by the share of that day's tickets carrying the leg:

| Share > h | Train p1+p2: n, gap, z | Test p3: n, gap, z, misses (exp.) |
|---|---|---|
| 0.15 | 793, −1.3, −1.12 | 67, −3.3, −0.85, 10 (7.8) |
| **0.20** (best on train) | 229, −5.2, **−2.49** | 28, −6.2, −1.02, 5 (3.3) |
| 0.25 | 202, −4.4, −2.03 | 18, +0.3, +0.04 |
| 0.30 | 155, −3.2, −1.27 | 5, +11.2 |
| 0.50 | 26, −17.0, −2.95 | 0 |

The train-chosen threshold of 0.20 keeps its sign out of sample, but only 1.7 excess misses are at stake and z is −1.0. That is a shadow candidate, not a rule. The review's 0.5 threshold never fired on Dec 23–26. It would have missed the Dec 25 Derrick Jones Jr. ceiling that CLA-732 traced, because that leg sat on fewer than half of that day's tickets.

### 4.5 Ticket level: why tickets lose, and swap vs drop

**Expected held wins on the 251 fully priced tickets:**

| Basis | All tickets | Dec 23–26 (walk-forward class estimates) | Tickets with 10+ flagged legs |
|---|---|---|---|
| Ask product | 8.55 | 3.34 | n/a |
| Class-corrected (*PROT YES under 96c −5.7 pp, NCAAB −3.0 pp, other +0.5 pp) | 7.96 | 2.95 | 0.39 |
| Swap each flagged leg for a residual leg at the same ask | **9.33** | **3.66** | **0.97** |
| Observed held wins | 2 | 1 | 0 |

- Swapping keeps the posted multiple fixed, so it raises hit probability at no cost to payout, as long as a residual-class leg exists at that ask. Dropping instead shrinks the multiple; mean legs fall from 39.0 to 27.2.
- Observed wins (2) are still under the corrected expectation (7.96). Poisson P(≤ 2 | 7.96) is about 0.014. Most of the expected count comes from very small tickets (76 tickets with no flagged leg: 4.31 expected, 2 observed, P ≈ 0.20). The "1–9 flagged legs" group had 3.25 expected and 0 observed (P ≈ 0.04). The shortfall is real but spread thin, and with two wins it cannot be split further.
- **Sub-tickets made of the residual legs alone** are clean at or above the ask-implied rate:

  | Residual legs per ticket | Sub-tickets | Clean (no miss), observed | Clean, expected |
  |---|---|---|---|
  | 1–9 | 29 | 11 | 9.15 |
  | 10–19 | 66 | 13 | 7.36 |
  | 20+ | 147 | 5 | 5.89 |

- **Correlation check** (residual unique legs):
  - Game-level miss counts are over-dispersed, φ = 1.31 over 190 games.
  - Same-game, same-side pairs both missed 690 times against 660.3 expected (+4.5%).
  - Opposite-side pairs both missed 284 times against 335.2 expected (−15%), a natural hedge.
  - Ticket-level φ = 1.01.
  - So same-game stacking adds variance, but within tickets it nets out. This agrees with CLA-104 and CLA-348.

**One-short tickets.** 21–41 tickets per rule end with exactly one kept miss ("one short after" in §4.3). On Dec 26 the closest call was D26W3_90_MAX: 27 legs, 1 miss. The miss was Ausar Thompson 4+ rebounds YES at 93c (model 0.936, non-*PROT, placed before 2:05 PM). No rule in the review or in this pass flags it. It is an unforced miss at a fair price, the kind a 27-leg ticket is expected to suffer: P(all 27 hit at ask) = 1/10.2.

### 4.6 Dec 26 forward day, ticket by ticket

The 40 Dec 26 tickets with no sealed legs, grouped by wave. r is from the receipts.

| Wave (time PT) | Tickets | Legs | Misses per ticket | Misses that are *PROT YES under 96c | fill/posted r | Notes |
|---|---|---|---|---|---|---|
| D26_COS089 10/15/20/25 (09:16–09:18) | 4 | 10–25 | 0, 3, 3, 3 | 0 | 0.90–1.00 | non-*PROT; **COS089_10 won** |
| D26_80 100/250/500/1000X (09:19–09:21) | 4 | 24–27 | 4, 4, 7, 8 | 0 | 0.88, 0.80, 0.68, 0.55 | 500X/1000X Jaccard 0.82 |
| D26W2 / W2B (10:51–11:13) | 5 | 23–43 | 5, 4, 7, 4, 4 | 0 | 0.71–0.95 | W2B pair J 0.81 |
| D26W3 (11:22–11:24) | 3 | 27–39 | **1**, 5, 6 | 0 | 0.86–0.95 | 90_MAX one short (§4.5) |
| D26_ELYH3Y (11:45) | 1 | 46 | 7 | 7 | 0.47 (calc) | not owner-requested |
| D26W4 100X / MAX99X (12:44–12:45) | 2 | 41 | 4, 4 | 0 | 0.85, 0.86 | J 0.91, same 85.02x fill |
| D26_80_50X / 85_50X (13:55–13:56) | 2 | 34–35 | 5, 5 | 0 | 0.90, 0.89 | J 0.82, same 49.25x fill |
| D26_PROT 250/500/1000X (14:16–14:20) | 3 | 98–125 | 10, 10, 14 | 10, 10, 14 | 0.79, 0.56, **0.18** | owner-requested; all misses *PROT under 96c |
| D26EVE_PROT (16:31–16:50) | 5 | 51–92 | 5, 7, 11, 11, 11 | all | 0.76, 0.89, 0.28, 0.41, 0.16 | 250X/500X J 0.93, all 11 misses shared |
| D26LIVE_PROT (receipt incomplete) | 3 | 53–65 | 6, 12, 13 | 3, 8, 9 | n/a | 500X/1000X J 0.89 |
| D26LATE_PROT 100/250/500/1000X (20:08–20:15) | 4 | 15–25 | 4, 3, 4, 6 | 2, 3, 2, 2 | 0.40, 0.60, 0.36, 0.19 | audit BLOCK; every leg on a started game |
| No receipt match | 4 | 32–52 | 6–10 | 0 | n/a | |

What the forward day says about the review's rules:
- **Protected Picks.** The 20 receipts with `protected_picks: false` were all placed between 09:16 and 13:56, before the 2:05 PM order, so they did not breach it. Tickets with no *PROT leg had 136 unique legs, hitting 86.0% against an 85.6% ask (z +0.16). Tickets with any *PROT leg had 259 unique legs, hitting 85.7% against an 89.2% ask (z −1.85); 170 of those legs were *PROT YES under 96c. Without those, the rest hit 0.3 pp under the ask. *PROT stays mandatory. The fix is which *PROT legs are chosen (rung price 96c or more, or a different player), not whether *PROT is used.
- **G1, BLOCK stops the order.** Every non-sealed leg on the four D26LATE tickets carried `zero_closed_settled_started`, and all 17 misses were on those legs. Their hit rate (81.0% against 81.8% ask, 42 unique legs, z −0.15) says in-play legs are priced about right. The case for the block is the fill: r 0.19–0.60, $19.98 staked. Two-sided: G1 would have cost no held win on Dec 26.
- **T7, contradiction check.** The 8 unique legs flagged `no_cross_ticket_contradictions` all hit (ask 86.1%, z +1.18). One `no_duplicate_no_legs_across_tickets` leg in 3 missed (ask 78%). The samples are tiny, but they lean the review's way: the contradiction check flags compatible bands.
- **S6, more than 100 legs.** The two Dec 26 tickets above 100 legs filled at r 0.56 and 0.18 and carried 10 and 14 misses, all *PROT YES under 96c.

---

## 5. Verdict on each review proposal (on settled Dec 1–26 data)

| Review item | Verdict | Evidence | What to change in the proposal |
|---|---|---|---|
| **C3/G4** short-fill rule | **Support, on price** | Short tickets: EV at ask −71% vs −21%; 0 held wins vs 0.30 expected; leg accuracy almost the same (−0.4 pp) | Keep the three ratios. Add a posted-multiple ceiling (F2) so fewer tickets reach a short quote at all |
| **§5** 1000x duplicates 500x | **Support, systematic** | 33 same-day pairs with J ≥ 0.6, 5 with J ≥ 0.9, Dec 21–26; same fills | Add a wave-overlap cap (F3) |
| **C5** min(model, tight mid) | **Partly support** | Mid is the right base: residual legs calibrated to the ask (+0.5 pp). "No calibrated p" is not an accuracy problem (+0.4 pp on the residual) | Keep "leg p = tight mid". **Drop** "no model p bars the leg" as a hard veto; keep it as a receipt label |
| **C5 / Nov 13** model 8+ above mid | **Reject as an accuracy veto** | +2.7 pp (n 167); +2.7 pp on the residual (n 98) | Label only (`MODEL_GAP`), no block |
| **C5** tight mid (spread ≤ 4c) | **Weak support** | `wide4` −6.0 pp (n 58, z −1.48); −5.4 pp on the residual (n 41) | Keep as a hard veto at 5c+; that matches CLA-645/725 width findings |
| **C6** *PROT YES under 96c | **Strong support** (already known) | −5.7 pp, z −4.47; p2 −6.9, p3 −4.7; every Dec 26 *PROT miss | Needs Blaine's yes. Implement as **switch to a 96c+ rung or a different player**, never as a tighter rung |
| **C7** NO only at extreme rungs | **Reject the price proxy** | NO props under 90c hit +0.4 pp (n 1,435) | Keep the text rule (no NO ceiling traps); do not add an ask-based NO veto |
| **C8** props only after the injury report / within 3 h | **No accuracy evidence** before Dec 27 | `early3h` −0.6 pp (z −0.5); `early6h` +2.7 pp | Keep for injury-risk reasons only, with no accuracy claim. Watch the CLA-649 start-clock trap (fallback start 3 h late) before enforcing |
| **G1** BLOCK stops the order | **Support** | Dec 26 D26LATE: every leg on a started game, r 0.19–0.60, no wins lost | Fix the misfiring checks first (T7) so BLOCK is rare and meaningful |
| **G8** shared NO legs ≤ 0.5 of a wave | **Shadow only** | 0.5 never fired in p3; best train threshold 0.20 gives −6.2 pp test (n 28, z −1.0) | Shadow-log at 0.20 for 14 slates |
| **S6** leg-count cap | **Support, via F2** | 100+ legs: median r 0.18 | Cap through the posted multiple, not the leg count |
| **T7** contradiction check misfires | **Leans support** | 8 flagged legs, 8 hits | Fix the audit check |

---

## 6. Fixes ranked by measured effect on winning legs and tickets

| # | Fix | Leg/ticket effect measured here | Dollars | Status |
|---|---|---|---|---|
| F1 | **Swap, don't drop**, *PROT YES legs under 96c: replace each with a *PROT YES leg at 96c+ on another player, or a protected game-line leg at a similar ask. NCAAB stays off live tickets | Expected wins at fixed multiple +17% (all), +24% (Dec 23–26 walk-forward), 2.5x on tickets with 10+ flagged legs; removes 36.8 of the panel's ~36 excess unique-leg misses | No payout loss if a swap leg exists | Research; needs Blaine's yes (C6) |
| F2 | **Posted-multiple ceiling**: stop adding legs once the posted multiple passes 2.0x the target (1,000x target → post at most about 2,000x). Then re-quote with fewer legs whenever r < 0.50 | Posted > 1000x tickets had r 0.25–0.33 and EV/$1 −0.63 to −0.69. Each leg removed raises ticket hit probability by 1/ask (about 1.1x per leg) | Short tickets lost $93.77 of $132.68 in expectation | Matches the review's C3; part of the short-fill rule |
| F3 | **Wave-overlap cap**: any two tickets in one wave share at most 50% of legs (Jaccard ≤ 0.5); over that, rebuild the rung from a different pool slice | Does not change the per-ticket hit rate. It raises the chance that **at least one** ticket in a wave wins, by making the bets independent | 5 pairs at J ≥ 0.9 were effectively one $10 bet each | Matches Rule 11 ("never near-duplicates") |
| F4 | **Started-game hard block** at placement (`zero_closed_settled_started`), unless Blaine asked for a live ticket in that session | In-play legs about calibrated (−0.8 pp); the gain is price (r 0.19–0.60) | $19.98 on Dec 26 | G1 |
| F5 | **Wide-quote veto** at spread ≥ 5c | −6.0 pp (n 58) | Small | Already supported by CLA-645/725 |
| F6 | **Shared-NO shadow flag** at share > 0.20 of the day's tickets | −5.2 pp train, −6.2 pp test (n 28) | About 2 misses per 4 slates | Shadow only |
| F7 | **Retire as accuracy vetoes:** `gap8`, `nomp`, `ask80`, the `no90` proxy, `early3h` | Zero or positive gaps on the residual | Each would cut a large share of the leg pool for no gain | Keep as receipt labels |

**Dabble.** The topic report found no Dabble slips for Dec 27–28, and no new Dabble settlements are in scope here. The residual-class result (legs outside the two flagged classes hit at or above the mid) is the only transferable piece. For a 16-leg slip, Π(0.9) is 18.5% and Π(0.9 − 0.057) is 6.5%, so **one class rule decides whether a 16-leg slip is a 1-in-5 or a 1-in-15 shot.** This is a hypothesis for the Dabble graded table (CLA-088/111), not a tested result. Slips stay at exactly 16 legs.

---

## 7. Specification: features, thresholds, pseudocode, shadow schema and promotion

### 7.1 Feature definitions (all known before placement)

| Feature | Definition | Source field |
|---|---|---|
| `ask` | Side ask at quote time | receipt leg `side_ask` |
| `spread` | yes_ask − yes_bid at the as-of quote | receipt leg `yes_ask`, `yes_bid` |
| `is_prot_yes` | `side == "yes"` and the series suffix ends in `PROT` (test the series, not a substring: "Protas" trap, CLA-712) | ticker series |
| `is_ncaab` | Ticker series starts `KXNCAAMB` or `KXNCAAB` | ticker |
| `posted_mult` | 1 / Π ask over the ticket's legs | receipt legs |
| `fill_ratio` | filled net multiple / posted_mult (= expected return per $1 at the ask, + 1) | receipt `fill_multiple` / `posted_mult` |
| `target_ratio` | posted_mult / target_multiple | receipt |
| `game_started` | scoreboard state is not `pre`, or the start time ≤ now (Odds API or ESPN start, not the Kalshi fallback: CLA-649) | audit `scoreboard.state` |
| `share_day` | (tickets in the same slate carrying this leg, including the candidate) / (tickets in the slate, including the candidate) | `data/real_bets/<date>_*.json` |
| `jaccard_max` | max over earlier tickets in the wave of \|L∩L'\| / \|L∪L'\| | same |
| `model_gap` | model_p − mid (label only) | receipt leg `model_p` |

### 7.2 Thresholds

| Rule | Action | Threshold |
|---|---|---|
| R1 `prot96_swap` | Replace the leg (same or another player at 96c+, or a protected game line); never a tighter rung on the same player | `is_prot_yes` and ask < 0.96 |
| R2 `ncaab_off` | Remove (existing standing rule) | `is_ncaab` |
| R3 `posted_ceiling` | Stop adding legs | posted_mult > 2.0 × target |
| R4 `short_fill` | Re-quote up to 3 times with fewer legs; otherwise drop the ticket unless Blaine asked for it in-session | fill_ratio < 0.50 |
| R5 `wave_overlap` | Rebuild the rung from different legs | jaccard_max > 0.50 |
| R6 `started` | Block | `game_started` and not a session-requested live ticket |
| R7 `wide` | Remove | spread ≥ 0.05 |
| S1 `shared_no` (shadow) | Log only | side no, ask < 0.95, share_day > 0.20 |
| L1 `model_gap`, L2 `no_model_p`, L3 `early_prop` | Receipt label only | gap ≥ 0.08; p missing; start − now > 3 h |

### 7.3 Pseudocode

```
def evaluate_ticket(ticket, wave_tickets, now):
    out = {"ticket": ticket.tag, "rows": [], "ticket_actions": []}
    for leg in ticket.legs:
        flags = []
        if leg.is_prot_yes and leg.ask < 0.96: flags.append("R1_prot96_swap")
        if leg.is_ncaab:                       flags.append("R2_ncaab_off")
        if leg.game_started(now):              flags.append("R6_started")
        if leg.spread is not None and leg.spread >= 0.05: flags.append("R7_wide")
        if leg.side == "no" and leg.ask < 0.95 and share_day(leg, wave_tickets + [ticket]) > 0.20:
            flags.append("S1_shared_no_shadow")
        labels = label_only(leg)               # L1-L3, never block
        out["rows"].append(leg_row(leg, flags, labels))
    posted = 1 / prod(leg.ask for leg in ticket.legs)
    if posted > 2.0 * ticket.target:           out["ticket_actions"].append("R3_posted_ceiling")
    if ticket.fill_mult is not None and ticket.fill_mult / posted < 0.50:
        out["ticket_actions"].append("R4_short_fill")
    if max_jaccard(ticket, wave_tickets) > 0.50: out["ticket_actions"].append("R5_wave_overlap")
    out["p_ticket_ask"] = prod(l.ask for l in ticket.legs)
    out["p_ticket_class"] = prod(clip(l.ask + class_gap(l)) for l in ticket.legs)
    return out
```

`class_gap` uses the walk-forward class estimate from games settled before the slate date only. As of Dec 26: −0.057 for R1 legs, −0.030 for R2 legs, +0.005 for the rest. On each later run, refit it from games settled before that run's slate, never from the slate itself.

A runnable port is at `CLA-740_scripts/cla740_shadow.py`. It has **not been executed** (the runner refuses `python3`), so its tests are only written, not run. Every number in this report comes from the `jq` programs in the README.

### 7.4 Shadow output schema (`research/claude_architect/reports/CLA-740_scripts/shadow_<date>.jsonl`, one row per ticket-leg)

```json
{"schema":"cla740_shadow_v1","slate_date":"2026-12-29","ticket":"D29_PROT_250X","wave":"D29","ts_eval_pt":"...",
 "leg":"KX...:yes","sport":"nba","ask":0.93,"spread":0.02,"is_prot_yes":true,"is_ncaab":false,
 "flags":["R1_prot96_swap"],"labels":["L2_no_model_p"],"share_day":0.4,
 "ticket_posted_mult":1412.3,"ticket_target":250,"ticket_fill_ratio":null,"ticket_jaccard_max":0.91,
 "ticket_actions":["R3_posted_ceiling","R5_wave_overlap"],
 "p_ticket_ask":0.000708,"p_ticket_class":0.000211,"class_gap_asof":"2026-12-26",
 "outcome":null,"graded_at":null}
```

`outcome` and `graded_at` are filled once, after settlement, by the preregistered grader only.

### 7.5 Promotion criteria (none of this binds until Blaine says yes)

1. **Preregister.** Commit this rule table and the class-gap fitting program before the first shadow slate. Log each looked-at variant in the multiple-testing ledger (§8).
2. **Shadow for at least 14 slates**, grading each slate once.
3. **R1:** on shadow-flagged *PROT YES legs under 96c, the forward gap is ≤ −3 pp with t ≤ −3.0, clustered by game. Also, at least 80% of flagged legs must have a 96c+ swap leg available at placement time. If no swap exists, the rule cannot raise hit rates without shrinking the multiple.
4. **R3/R4:** on forward tickets, posted > 2x target must give median fill_ratio < 0.5. Applying R3 must not lower the realized fill multiple below the target on more than 20% of tickets.
5. **R5:** effective independent tickets per wave (1 / mean pairwise Jaccard, capped at the wave size) must reach at least 3 for 5-rung waves.
6. **S1** promotes only if its forward gap reaches t ≤ −3.0 on at least 150 unique legs. At the current rate of about 7 legs a slate, that is unlikely before February.
7. **Holdout:** no rule here may be scored on games from Jan 15 to Feb 25, 2027 (the review's proposed final holdout window) until Blaine opens it.

---

## 8. Multiple-testing ledger (this brief)

| # | Look | Best z | Note |
|---|---|---|---|
| 1 | Short vs ok fill, unique legs | −1.82 (short group vs ask) | Contrast between groups −0.4 pp |
| 2–11 | 10 leg-drop rules (§4.3) | −4.47 (`prot96`) | Only `prot96` clears a 27-look Bonferroni (|z| ≥ 3.1 for two-sided α 0.05) |
| 12–19 | 8 incremental rules on the residual (§4.4) | −2.95 (`share50`, n 26) | Does not clear |
| 20–25 | 6 shared-NO thresholds, train/test | −2.49 train, −1.02 test | Does not clear |
| 26 | Game/ticket dispersion | φ 1.31 / 1.01 | Descriptive |
| 27 | Discount by posted band, train/test | Same sign and order in both splits | Price, not accuracy |

27 looks in total, saved as `CLA-740_scripts/multiple_testing_ledger.jsonl`. Only `prot96` survives a 27-look correction, and it was already a known finding (CLA-276, CLA-296), so it is not a fresh discovery.

---

## 9. Red-team (Maya) and limits

### 9.1 Sealed-data defect in the sibling extract

`CLA-732_scripts/pl732.jsonl` contains **44 rows whose tickers carry the 26DEC27 date token**. They are all on D26LATE_BIG_PROT_5, a ticket with a Dec 26 slate date and legs on Dec 27 games (the CLA-396 trap). CLA-732's report says every leg it used has a slate date of Dec 26 or earlier, which is true of the `slate_date` field but not of the games.

I caught this on my first ticket table. Before I caught it, one printed row showed that ticket's miss count. I have not used or reported that number, and I removed the ticket from every analysis here. My tables are computed on `tk740.jsonl`, which has 0 sealed legs (checked). CLA-732's own figures may include those 44 legs; its owner should re-check them by ticker date token.

### 9.2 Other checks

- **Copy inflation.** Every calibration figure is on unique legs. Per-copy gaps (§4.1, first table) are shown only for ticket bands and are labelled as such.
- **The class correction is in-sample in the "all" column.** The walk-forward column (Dec 23–26 tickets scored with Dec 12–22 class gaps) gives the same direction (+24%).
- **The swap counterfactual assumes a replacement leg exists at the same ask, with residual-class calibration.** The pool may not always hold one, especially at 90–95c on *PROT. Promotion criterion 3 checks this.
- **"Expected return at ask" treats the ask as the true probability.** Since the flagged classes hit below the ask, true returns are worse. The short-fill comparison is therefore conservative.
- **Start times.** `tip` comes from the tracker paths. CLA-649 found that the Kalshi fallback start runs 3 h late, which would inflate `early3h`. The rule showed no effect either way, so the conclusion stands. A fix to the clock could still change the count.
- **Two held winners** make ticket-level significance impossible. All ticket statements are expected-win arithmetic on calibrated leg classes, not observed win rates.
- **Not verified:** whether a 96c+ *PROT swap leg was actually on the board at each placement; the D26LIVE receipts (no fill fields); and Dabble.

---

## 10. Reproduction

All programs are in `research/claude_architect/reports/CLA-740_scripts/README.md`, in build order:

| File | Contents |
|---|---|
| `rb.jsonl` | Dec 25–26 receipt fields |
| `tk740.jsonl` | Ticket table, sealed tickets removed |
| `q1_shortfill_tickets.json`, `q1b_shortfill_legs.jsonl` | §4.1 |
| `q2_leg_rules.json` | §4.3 |
| `q3_stack_period.json` | §4.4 |
| `q4_dec25_26_tickets.jsonl` | §4.6. Includes D26LATE_BIG_PROT_5 with its sealed legs counted; do not use that row |
| `q5_base_ticket_cf.json` | Drop counterfactual |
| `q6_share_sweep.json` | §4.4 sweep |
| `q7_swap_expected_wins.json` | §4.5 |
| `q8_dispersion.json` | §4.5 correlation check |
| `q9_residual_clean_subtickets.json` | §4.5 sub-tickets |
| `q10_haircut_by_size.json`, `q11_haircut_wf.json` | §4.2 |
| `q12_near_dup_pairs.json` | §4.6 overlap pairs |
| `pf26_legs.jsonl` | Dec 26 audit blocks per leg |
| `cla740_shadow.py` | Unexecuted port |
| `multiple_testing_ledger.jsonl` | §8 |

File states: `pl732.jsonl` 10,202 rows and `tix732.jsonl` 265 rows, as of 08:45 PT Dec 28; receipts as on disk at 08:50 PT Dec 28.
