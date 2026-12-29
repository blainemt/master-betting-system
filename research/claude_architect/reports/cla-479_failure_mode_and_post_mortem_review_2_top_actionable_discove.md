# CLA-479: Failure-mode and post-mortem review, "2. Top actionable discoveries across the harvest"

Claude Architect worker 6. Written Dec 27, 2026, about 11:20 to 11:55 PM PT. This is research only: no bets, no RFQs, no production edits, and no database opened. Every graded row is dated Dec 26, 2026 or earlier; the Dec 27+ holdout stays sealed.

## 0. Bottom line

**What the topic is.** The topic is the heading of `research/discovery/reddit_alpha/catalog.md:56-96`. It is a 35-row index of Reddit, GitHub and paper ideas, not one hypothesis. I mapped every row onto our settled Kalshi tickets and Dabble slips.

- 8 rows are out of scope: not core-6 (soccer, tennis, crypto), not leg-level (LLM forecasting, data tooling), or NCAAB-only, and NCAAB is excluded from live tickets.
- 10 rows are MLB, and no MLB leg was placed in December.
- 7 rows were already tested on placed or universe legs by earlier briefs.
- 10 rows were tested here: 6 as pre-bet leg flags and 4 as method or audit checks.

**Results.**

1. **No harvest-derived rule rescues tickets beyond the random-drop null once the standing cuts are applied.** The standing cuts, called S3 here, are: drop *PROT YES legs under 96c, unprotected standard YES props, and NCAAB.
   - On 223 complete placed tickets (Dec 3–26), S3 alone rescues 31 tickets against an exact random-drop null of 12.1.
   - On top of S3, the extra rules scored as follows:

     | Rule (catalog row) | Rescued | Random-drop null |
     |---|---:|---:|
     | Favourites-only ask ≥ 85c (#15) | 22 | 16.6 |
     | Pre-placement steam against the bet side (#6) | 0 | 0.22 |
     | In-play placement drop (#7) | 1 | 0.63 |
     | 12 h+ early-placement drop (#7) | 4 | 2.57 |
     | Isotonic "model says lower" veto (#8) | 0 | 0.05 |

   - The favourites-only rule also shortens 21 of the 32 tickets whose S3-trimmed remainder was clean, and cuts their median multiplier from 21.8x to 7.6x. §5.
2. **The mid is already calibrated in every price band.** Recalibration makes it worse.
   - On the tracked universe (26,950 tight legs), hit minus mid is within ±0.9 pp in every ask band from under 85c to 98c+ (§3.3).
   - Walk-forward isotonic recalibration (#8) **raises** Brier: universe 0.12624 → 0.12648 (z 2.5 worse), placed legs 0.11142 → 0.11153, Dabble 0.20677 → 0.21208.
   - A walk-forward band offset on compliant placed legs changes Brier by −0.00001 (z −0.08). §4.
3. **The "selling longshots" finding (#15) is already in our book.** Placed compliant legs at 85–96c hit +0.1 to +1.7 pp above the **ask** (96–98c: −1.5; 98c+: +1.5), so we are the favourite-side taker that thread says breaks even.
   - The cost we pay is the half-spread: 1.0c per compliant leg, or −0.0119 in log multiplier. That is about 11% of a 10-leg ticket's multiplier.
   - This is not recoverable by posting bids. Kalshi combos are priced by RFQ (CLA-456/473: credit share 0.88), and CLA-194 found that filled single-leg bids hit 1.8 pp less.
4. **Line moves (#6, #34) carry no leg information beyond the current mid.**
   - Universe moves from first to last quote do not continue (every bin within ±1.8 pp, |z| ≤ 1.1).
   - Post-placement CLV is an anti-signal on compliant placed legs: legs whose mid fell 2c+ after placement hit **+7.1 pp** over the mid.
   - Use CLV only as an audit diagnostic, never as a leg or ticket grade.
5. **What actually kills tickets is unchanged from the CLA-452–473 post-mortems.**
   - S3 legs: they hit 82.5% against an 85.1% mid, −2.6 pp, z −2.2.
   - **Leg reuse.** 358 legs placed on 5+ tickets are 7.7% of unique legs but cause 375 of 1,329 ticket kills (28%). Their miss rate (14.0%) is ordinary; the damage is the copies.
   - The harvest adds no new leg-accuracy fix. Its useful contribution is **audit hygiene** (catalog #4, #7, #10): an as-of check on every leg probability, a flag for probabilities that are just the ask, an in-play leg flag, a reuse counter, and Brier-first grading. §7 specifies these as shadow-only lints.
6. **Dabble 16-leg.** Isotonic recalibration of the Dabble model probability overcorrects.
   - The Oct–Nov overconfidence it learns from was gone by December: Dec legs hit 64.2% against 60.3% model.
   - Full 16-leg slips average 10.85 hits against 10.85 expected. The 16-leg failure is leg-level, as CLA-466 found; keep the raw `pf`.

**Recommendation.** Nothing in the harvest is promotable.
- Keep S3 and the reuse cap work (CLA-455 V4, CLA-457) as the live-facing priorities. Blaine has to sign off on those.
- Log the five §7 shadow flags from tomorrow's pool onward.
- Re-test BUM/umpire rows (#1, #2, #18–#25) only when MLB legs exist (late March 2027).

## 1. Scope, data and method

### 1.1 Inputs

All inputs are re-used, read-only extracts. Programs and checks are in `CLA-479_scripts/README.md`.

| Source | Rows | Use |
|---|---:|---|
| `CLA-473_scripts/pl473.jsonl` | 9,481 placed ticket-legs, 232 tickets, Dec 3–26 | Ask, bid, mid, class, result, post-placement move |
| `CLA-466_scripts/plc_late.jsonl` | 7,363 | Hours from placement to start (negative = in play) |
| `CLA-465_scripts/legs465b.jsonl` | 10,953 | Last tracker quote before placement, giving the pre-placement move `pmv` |
| `CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 tracked legs | Passed-winner universe: first/last quote, outcome |
| `CLA-088_scripts/legs_u.jsonl` | 902 graded in-16 Dabble legs (655 scorable walk-forward) | Dabble 16-leg calibration |

### 1.2 Sport coverage of placed legs

| Sport | Legs | Tickets |
|---|---:|---:|
| NBA | 6,003 | 207 |
| NHL | 1,838 | 130 |
| NCAAB | 1,084 | 93 |
| NFL | 550 | 60 |
| NCAAF | 6 | 3 |
| MLB | 0 | 0 |

No soccer, tennis or UFC rows were used anywhere.

### 1.3 Method

- **Leg calibration.** Unique placed legs (earliest placement), restricted to two-sided books (`bid ≥ 30c`, the CLA-473 empty-book trap). Hit minus mid, with game-clustered SE, and Brier at the mid. Folds are Dec 3–15 and Dec 16–26.
- **Walk-forward.** Every fitted object (isotonic step function, band offset) uses only dates strictly before the test date.
- **Ticket counterfactuals** are two-sided:
  - *rescued*: dropping the flagged legs leaves a non-empty, all-hit remainder;
  - *passed-winner cost*: flagged legs that hit, and clean tickets shortened.
  - Each is compared with the exact random-drop null Π_{i<M}(k−i)/(n−i), which is the expected number of rescues if the same number of legs were dropped at random.
  - Each rule is run raw and **after S3** (incremental).
- **Tools.** Inline `jq` only, because the runner refused `python3`. The Python shadow writer beside this report is unexecuted (§7.6).

## 2. Scorecard: the 35 harvest rows against our settled tickets

Status key:
- **T** = tested here on placed legs.
- **P** = previously tested on placed or universe legs (brief cited).
- **0** = no core-6 placed legs exist.
- **X** = out of scope (not core-6, or not leg-level).

| # | Discovery | Status | Result on our legs | Action |
|---|---|---|---|---|
| 1 | MLB BUM/CALL/SELL umpire skill | 0 / P | No MLB legs Dec 3–26; CLA-199 rejected on history | Spring-2027 shadow only |
| 2 | ABS challenge EV, umpire miss-zone maps | 0 | No MLB legs | Spring-2027 shadow only |
| 3 | NBA crew-chief O/U tendency | P | CLA-200: chief year-over-year r −0.24, extremes are noise. CLA-427 post-mortem: 42 of 1,155 placed NBA/NHL misses (3.6%) were whistle-consistent, and ticket rules rescue at most 4 | Rejected; `NBA_FAST_PACE_Z` veto unsupported |
| 4 | Leakage audit (trace features to availability time; shuffled-feature test) | T (audit) | Our gap: `cal_p` equals the ask on 39% of placed legs (CLA-473), and slate_date leaks Dec 27+ legs (CLA-396) | §7 lints L1, L2 |
| 5 | Soccer market-residual framework | X | — | Pattern (market baseline + residual) already standard |
| 6 | Dropping odds predict outcomes (CLV sample) | T | Universe: no continuation (§3.2). Placed: steam-against 58 legs −5.9 pp (z −1.2); rescues 0 vs 0.22 | Shadow flag H6 only |
| 7 | Grade only pre-kickoff logged picks | T + P | In-play placed legs −1.0 pp vs mid (z −0.5). 25 tickets, $40.68, held an in-play leg. Dropping them rescues 1 vs 0.63 after S3. CLA-466: horizon drops rescue at the null | Audit flag H7 only |
| 8 | Isotonic calibration on leg probabilities | T | Worse in universe (z 2.5), on placed legs and on Dabble (§4) | Rejected |
| 9 | NBA props: 10–20 game windows, drop days-rest, scrub NBA Cup | P | CLA-200: Cup scrub rejected (blowout minutes −0.72, SE 0.96). CLA-440: 40% of misses are minutes swings no window sees | Rejected |
| 10 | Optimize log-loss, date-cut replay | T (method) | Adopted: every test here is Brier / date-cut | Already aligned |
| 11 | ~1,000 NN configs fail out-of-sample | T (corollary) | Mid calibrated in every band; recalibration hurts | Supports the mid-as-probability rule |
| 12 | 15M odds comparisons, no edge | T (corollary) | Same | Same |
| 13 | Ten ways to beat Polymarket fail | X / corollary | — | Calibration reference |
| 14 | LLMs do not beat markets | X | — | — |
| 15 | Selling 1–10c longshots | T | We already buy the favourite side; compliant 85c+ legs +0.1 to +1.7 pp over ask; half-spread 1.0c per leg; favourites-only drop after S3 rescues 22 vs 16.6 and cuts multipliers 3x | Rejected as a drop rule; taker cost noted |
| 16 | Cross-venue price comparison | P | CLA-284: book prop prices lose to the Kalshi mid; CLA-195 book-vs-Kalshi join null | Rejected |
| 17 | Kalshi BTC as option | X | — | — |
| 18–25 | MLB pitcher suppression, ELO, pitch type, deception, fatigue, bullpen, tooling, pitch sim | 0 | No MLB legs | Spring-2027 shadow only |
| 26 | NBA TRV+ per-touch creation | P | CLA-329/330: self-creation tier null | Rejected |
| 27 | NBA PRISM impact | P | CLA-330 creator-out teammate leads only | Shadow (existing) |
| 28 | NCAAB C-ARC | X (live) | NCAAB excluded from live tickets; S3 drops NCAAB (−2.6 pp class) | Research only |
| 29 | Shrink early-season NFL ratings | P | CLA-105: NFL floors fail late season (not early) | No action in December |
| 30 | NFL OT strategy and OT total tails | T | 14 unique placed NFL game/team-total legs, 14 hit; no OT-caused miss to fix | No action (n too small) |
| 31 | nflfastpy pipelines | X | Tooling | — |
| 32 | Tennis | X | Not core-6 | — |
| 33 | Pinnacle power devig | P | CLA-188: power devig calibrates on live legs. CLA-281: tight mid beats devig arms | Already covered by mid |
| 34 | CLV grading | T | Post-placement move is an anti-signal on compliant legs (+7.1 pp when the mid fell) | Audit diagnostic only (§3.1) |
| 35 | NBA data tooling | X | — | — |

## 3. Leg-level calibration on placed and passed legs

### 3.1 Placed legs by flag

Unique placed legs with a two-sided book, Dec 3–26.
- "Compliant" means the leg survives S3. Gaps are hit minus mid in percentage points.
- "Gap vs ask" is hit minus ask.

| Flag | All legs: n | All: hit | All: mid | All: gap | All: z | Compliant: n | Compliant: hit | Compliant: gap vs mid | Compliant: gap vs ask | Compliant: z | Compliant: Brier | Compliant Dec 3–15 gap | Compliant Dec 16–26 gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 4,545 | 86.0 | 86.1 | −0.1 | −0.1 | 2,763 | 88.3 | +1.6 | +0.5 | 2.21 | 0.09838 | +0.4 | +2.1 |
| ask < 85c | 1,211 | 75.6 | 77.2 | −1.6 | −1.1 | 681 | 78.0 | +0.4 | −0.5 | 0.23 | 0.16784 | −4.0 | +2.5 |
| 85–90c | 1,351 | 87.4 | 86.0 | +1.4 | 1.6 | 833 | 89.0 | +2.7 | +1.7 | 2.54 | 0.09834 | +3.0 | +2.5 |
| 90–94c | 1,330 | 89.8 | 90.4 | −0.6 | −0.7 | 779 | 91.7 | +1.1 | +0.1 | 1.10 | 0.07625 | +0.1 | +1.5 |
| 94–96c | 422 | 93.1 | 92.9 | +0.3 | 0.2 | 250 | 95.2 | +2.1 | +1.0 | 1.46 | 0.04614 | +3.8 | +1.5 |
| 96–98c | 110 | 95.5 | 94.5 | +0.9 | 0.5 | 100 | 95.0 | +0.5 | −1.5 | 0.26 | 0.04531 | — | +0.5 |
| 98c+ | 121 | 100 | 96.7 | +3.3 | (all hit) | 120 | 100 | +3.3 | +1.5 | — | 0.00127 | — | +3.3 |
| Steam for, pmv ≥ +2c | 134 | 89.6 | 89.2 | +0.4 | 0.2 | 92 | 92.4 | +3.1 | +1.7 | 1.05 | 0.07095 | +11.3 (15 legs) | +1.4 |
| Steam against, pmv ≤ −2c | 58 | 77.6 | 83.5 | −5.9 | −1.2 | 26 | 76.9 | −6.9 | −9.6 | −0.94 | 0.1789 | −11.8 (4 legs) | −6.0 |
| No pre-move, pmv = 0 | 1,635 | 86.4 | 85.9 | +0.5 | 0.5 | 1,014 | 88.0 | +1.8 | +1.1 | 1.53 | 0.1031 | +0.7 | +2.9 |
| CLV up 2c+ (look-ahead) | 207 | 82.6 | 83.9 | −1.2 | −0.5 | 132 | 85.6 | +0.5 | −0.7 | 0.18 | 0.12133 | −3.4 | +1.8 |
| CLV down 2c+ (look-ahead) | 170 | 85.9 | 86.0 | −0.1 | 0.0 | 103 | 93.2 | +7.1 | +5.6 | 2.43 | 0.06800 | +15.4 | +4.7 |
| In play at placement (Dec 3–15 in-play placements all had bids under 30c, so the early fold is empty) | 340 | 84.4 | 85.4 | −1.0 | −0.5 | 211 | 84.4 | −0.7 | −2.1 | −0.27 | 0.12978 | — | −0.7 |
| 12 h+ before start | 140 | 77.1 | 80.7 | −3.6 | −1.2 | 81 | 82.7 | +1.9 | −0.6 | 0.35 | 0.13800 | — | +1.9 |
| 0–12 h before start | 3,424 | 86.9 | 86.5 | +0.4 | 0.5 | 2,080 | 89.1 | +1.8 | +1.0 | 2.15 | 0.09280 | +0.4 | +2.8 |

The S3 legs themselves: 1,782 legs, hit 82.5% against an 85.1% mid, −2.6 pp, z −2.21. The S3 share is the 12 h+ cell's whole deficit: S3 legs there hit 69.5% against 80.6%.

How to read the table:
- **No favourite–longshot slope among compliant legs.** Every band from 85c up is at or above the mid. The +1.6 pp compliant excess is concentrated in Dec 16–26 (+2.1) and is not a band effect.
- **The 98c+ legs all hit.** That has probability 0.018 at the mid and 0.155 at the ask. Their mid sits 1.8c under the ask because these books are wide on the bid side, so the ask is the better probability there. Each such leg adds only about 1.02x to the multiplier, so this is the CLA-473 efficiency point (V1), not a leak.
- **Steam against (pmv ≤ −2c).** This is the only directional pre-bet move cell: −5.9 pp on 58 legs over 15 games, SE 7.3 on the compliant subset. It is too thin to act on, hence shadow only.
- **CLV is not a grade of leg quality here.** Compliant legs whose mid fell after placement hit more often. Keep CLV for market-timing audits, not for selecting or grading legs (catalog #34).

### 3.2 Passed-winner side, catalog #6: do pre-close moves continue in the universe?

Tight tracked legs with a last mid of 85–99c. The move is last mid minus first mid, in cents. Calibration is against the last mid.

| Move | n | hit | mid | gap | z | Excluding NCAAB: n, gap, z |
|---|---:|---:|---:|---:|---:|---|
| ≤ −5c | 46 | 84.8 | 86.6 | −1.8 | −0.36 | 31, −2.8, −0.44 |
| −4 to −2c | 1,431 | 88.5 | 89.2 | −0.6 | −0.69 | 707, +1.1, +1.01 |
| −1 to +1c | 9,869 | 92.2 | 91.8 | +0.4 | 1.12 | 4,921, +0.5, +1.12 |
| +2 to +4c | 2,224 | 90.7 | 90.7 | 0.0 | 0.03 | 1,181, +0.2, +0.27 |
| ≥ +5c | 197 | 90.9 | 89.9 | +1.0 | 0.44 | 111, +0.3, +0.11 |

The last mid absorbs the move. There is no leg the pool passed over that a steam rule would have added at a better hit rate.

### 3.3 Passed-winner side, catalog #15: universe calibration by ask band

| Last-ask band | n | hit | mid | hit − mid | hit − ask | z (vs mid) |
|---|---:|---:|---:|---:|---:|---:|
| < 85c | 12,070 | 74.2 | 73.3 | +0.9 | +0.1 | 1.76 |
| 85–90c | 4,906 | 86.1 | 86.2 | 0.0 | −1.0 | −0.07 |
| 90–94c | 4,600 | 90.7 | 90.5 | +0.2 | −0.8 | 0.44 |
| 94–96c | 2,007 | 93.4 | 93.4 | 0.0 | −1.0 | 0.07 |
| 96–98c | 1,680 | 95.9 | 95.4 | +0.5 | −0.6 | 1.08 |
| 98c+ | 1,687 | 97.1 | 97.2 | −0.1 | −1.4 | −0.21 |

- The mid is fair in every band.
- The favourite-side taker loses 0.6–1.4 pp to the half-spread, the same "taker roughly breaks even" result as the thread, before Kalshi's combo pricing.
- The non-NCAAB 98c+ universe cell (292 legs) runs −2.1 pp, z −1.7. This is a reason **not** to treat 98c+ legs as free beyond what §3.1 shows.

## 4. Walk-forward recalibration tests (catalog #8, #15)

### 4.1 Isotonic regression (PAV) on the mid

- Fit on 1c bins of tight universe legs from strictly earlier dates, with at least 2,000 training legs.
- Scored on the next date.
- ΔBrier = Brier(new) − Brier(mid); positive is worse. SE is clustered by date.

| Panel | n | Test days | Brier at mid | Brier isotonic | ΔBrier | z | Isotonic shrunk (w=100): ΔBrier, z |
|---|---:|---:|---:|---:|---:|---:|---|
| Universe | 22,466 | 18 | 0.12624 | 0.12648 | +0.00024 | 2.51 | +0.00013, 2.36 |
| Placed (unique, two-sided) | 4,044 | 14 | 0.11142 | 0.11153 | +0.00011 | 0.91 | +0.00011, 1.03 |

Where the isotonic map disagrees by 2c or more, the mid is right:
- Universe "iso down" legs (926) hit 65.2% at a 64.7% mid; iso said 60.1%.
- "Iso up" legs (1,884) hit 74.7% at 75.4%; iso said 78.2%.
- On placed legs the "iso down" cell is only 15 unique legs. They appear 147 times because of reuse, which is why that rule's ticket counts in §5 look dramatic and mean nothing.

### 4.2 Walk-forward band offset on compliant placed legs

- Model: mid + shrunk past gap per ask band, with weight 200 and at least 300 training legs.
- 2,426 test legs over 12 days: Brier 0.09293 at the mid, 0.09292 with the offset, ΔBrier −0.00001, z −0.08.
- The +1.6 pp compliant excess does not forecast forward by band.

## 5. Ticket counterfactuals, two-sided

### 5.1 Results

There are 223 complete placed tickets, Dec 3–26; one of them won. "Rescued" means dropping the flagged legs leaves a non-empty, all-hit ticket. The null is the expected number of rescues from dropping the same number of random legs.

**Alone (raw):**

| Rule | Tickets affected | Legs dropped | Misses dropped | Expected misses (mid) | Hits dropped | Rescued | Random null | Median multiplier kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S3 (standing cuts) | 209 | 3,725 | 668 | 543.4 | 3,057 | **31** | 12.1 | 21.8x (from 218.2x) |
| Ask < 85c (#15) | 158 | 2,144 | 553 | 489.4 | 1,591 | 24 | 13.41 | 23.5x |
| Steam against ≤ −2c (#6) | 58 | 114 | 24 | 28.2 | 90 | 0 | 0.26 | 189x |
| In play (#7) | 24 | 631 | 100 | 110.5 | 531 | 0 | 0.32 | 179x |
| 12 h+ early (#7) | 8 | 218 | 52 | 39.9 | 166 | 2 | 1.06 | 180.6x |
| Isotonic down 2c+ (#8) | 69 | 147 | 46 | 22.1 | 101 | 0 | 0.07 | 187.7x |
| Width ≥ 5c (reference) | 105 | 1,370 | 236 | 232.1 | 1,134 | 7 | 2.58 | 114.7x |
| CLV down 2c+ (look-ahead) | 135 | 320 | 66 | 42.9 | 254 | 0 | 0.87 | 162.2x |

**After S3 (incremental).** 214 non-empty tickets; 32 have an all-hit S3-trimmed remainder.

| Rule | Tickets affected | Emptied | Misses dropped | Expected misses (mid) | Hits dropped | Rescued | Random null | Clean tickets shortened | Median multiplier kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ask < 85c | 140 | 39 | 270 | 273.7 | 936 | 22 | 16.6 | 21 | 7.6x (from 21.8x) |
| Steam against | 32 | 0 | 9 | 9.4 | 40 | 0 | 0.22 | 1 | 21.1x |
| In play | 22 | 9 | 67 | 65.1 | 316 | 1 | 0.63 | 1 | 19.8x |
| 12 h+ early | 8 | 0 | 27 | 23.3 | 98 | 4 | 2.57 | 0 | 20.5x |
| Isotonic down | 59 | 0 | 32 | 16.1 | 74 | 0 | 0.05 | 8 | 21.1x |
| Width ≥ 5c | 72 | 3 | 56 | 86.9 | 419 | 2 | 2.09 | 12 | 19.8x |
| CLV down (look-ahead) | 82 | 0 | 23 | 24.4 | 166 | 1 | 0.69 | 9 | 18.3x |

### 5.2 Reading

- **S3 is the only rule that clearly beats its null**, at 31 rescues against 12.1. Everything else is either subsumed by it (favourites-only; width ≥ 5c, raw 7 against 2.58 but 2 against 2.09 after S3) or at the null.
- **Favourites-only after S3** rescues 22 against 16.6. It drops exactly the expected number of misses (270 against 273.7 at the mid), so it has **no accuracy content**. It works only by shortening tickets, and it shortens 21 of the 32 clean remainders on the way.
- **Isotonic down after S3** drops 32 misses against 16.1 expected, but on 15 unique legs: one bad reused leg, counted many times. It rescues 0 tickets.

### 5.3 What would have raised ticket hit rates

Ranked by ticket rescues beyond the random-drop null on Dec 3–26:

1. **S3 cuts:** +18.9 rescues over the null (31 against 12.1). These are already the research standing rules (CLA-452/455/457/473). The live wiring gap is documented in CLA-467.
2. **Reuse cap.** The table below shows that legs placed on 5+ tickets are 7.7% of unique legs but 28% of ticket kills, with an ordinary miss rate of 14.0%.

   | Placements per leg | Unique legs | Placements | Missed legs | Ticket kills |
   |---|---:|---:|---:|---:|
   | 1 | 2,850 | 2,850 | 377 | 377 |
   | 2–4 | 1,457 | 3,849 | 217 | 577 |
   | 5+ | 358 | 2,457 | 50 | 375 |

   A cap does not raise any leg's hit probability; it spreads exposure. It cannot be replayed as a drop rule, so CLA-455 V4 / CLA-457 remain the spec.
3. **Nothing from the harvest.** Every catalog-derived rule is at or below its null after S3.

### 5.4 Audit counts tied to catalog #7 (pre-kickoff only)

- 25 placed tickets ($40.68 stake) held at least one leg placed after its game started.
- Those legs hit at the mid: −0.7 pp on compliant legs, z −0.3. So in-play placement is an **audit and reporting** problem (the pre-bet snapshot is not "pre-game"), not a hit-rate problem. This matches CLA-459 and CLA-466.

### 5.5 Combo multiplier efficiency (catalog #15)

- The mean taker cost on compliant legs is 1.0c, or −0.0119 log-multiplier per leg. A 10-leg ticket therefore gives up about 11% of its fair multiplier at the leg-ask level, before the RFQ combo credit share (median 0.881, CLA-473).
- The catalog's maker result does not transfer. Combos are RFQ-priced, and maker fills on single legs are adversely selected (CLA-194: filled bids hit 1.8 pp less).
- **No rule change.**

## 6. Dabble 16-leg check (catalog #8)

Program, single line, run on `CLA-088_scripts/legs_u.jsonl`:

```
jq -s -c 'def fix: ...(as in README stage)...; def pav: ...; def look($B; $c): ...; map(select(.in16 == true and .hit != null and .pf != null and .pf > 0 and .pf < 1)) | map(. + {c:((.pf*50)|floor)}) as $L | ($L|map(.date)|unique) as $D | [$D[] as $d | ($L|map(select(.date < $d))) as $tr | select(($tr|length) >= 150) | ($tr|group_by(.c)|map({lo:.[0].c, hi:.[0].c, w:length, s:(map(.hit)|add)})|pav) as $B | $L[] | select(.date == $d) | look($B; .c) as $b | ($b.s/$b.w) as $iso | (($b.w*$iso + 50*.pf)/($b.w + 50)) as $isb | {d:.date, slip, y:.hit, p:.pf, iso:([[$iso,0.99]|min,0.01]|max), isb:$isb, era}] as $R | ... Brier, date-clustered z, December subset, per-slip sums ...' > CLA-479_scripts/p5_dabble_isotonic.json
```

| Panel | n | Hit | Model p | Isotonic | Brier at p | Brier isotonic | Brier shrunk |
|---|---:|---:|---:|---:|---:|---:|---:|
| All walk-forward (32 days, 50 slips) | 655 | 67.8 | 67.5 | 63.5 | 0.20677 | 0.21208 (z 1.75 worse) | 0.20792 |
| December only | 344 | 64.2 | 60.3 | 57.3 | 0.22973 | 0.23644 | — |
| 26 complete 16-leg slips | 416 legs | 10.85 hits per slip | 10.85 expected | 10.21 expected | — | — | — |

- Isotonic learns the Oct–Nov overconfidence that CLA-466 measured (80–90 band −31 pp). It then applies that correction to a December model that was not overconfident.
- The best slip hit 15 of 16. No slip reached 16.
- The fix is per-leg accuracy and the 0.92 floor from CLA-466, not recalibration. Dabble slips stay exactly 16 legs; nothing here changes slip construction.

## 7. Implementable output: shadow flags, lints, schema, promotion

None of these may change a live ticket until Blaine says yes. All are **shadow-only**.

### 7.1 Feature definitions (exact)

| Key | Definition | Source at prediction time |
|---|---|---|
| `mid` | (bid + ask)/2 on the bet side; null when bid < 0.30 | Pool quote at build time |
| `pmv_c` | round(100 × (mid − (tl_ask + tl_bid)/2)), where `tl_*` is the last tracker quote strictly before placement | Tracker log (`legs465b` logic) |
| `hrs_to_start` | (start_ts − placed_ts) in hours; negative = in play | Pool `start_utc`. Correct the +3 h pool trap from CLA-303 first |
| `reuse_n` | Count of tickets in the slate's planned wave set holding the same (ticker, side) | Wave plan |
| `prob_is_ask` | `cal_p` present and equal to the ask to 1e-9 | Pool row |

### 7.2 Flags and thresholds

| Flag | Rule | Catalog row | Evidence | Disposition |
|---|---|---|---|---|
| `H6_STEAM_AGAINST` | `pmv_c ≤ −2` | #6 | −5.9 pp on 58 legs, z −1.2; universe null | Log; count forward |
| `H7_INPLAY` | `hrs_to_start < 0` | #7 | At mid; 25 tickets | Audit lint L3 (label the snapshot "in-play", do not veto) |
| `H7_H12` | `hrs_to_start ≥ 12` | #7 | After S3 4 vs 2.57 | Log |
| `H15_B98_EFFICIENCY` | ask ≥ 0.98 | #15 | 121/121 hit, ≈1.02x each | Log (multiplier efficiency only) |
| `H4_PROB_IS_ASK_PROXY` | `prob_is_ask` | #4 | 39% of placed legs | Audit lint L2 |
| `REUSE_WARN` | `reuse_n ≥ 5` | — (post-mortem) | 28% of ticket kills | Audit lint L4 (see CLA-455 V4 for the cap) |

### 7.3 Pre-bet and post-mortem audit lints (catalog #4, #7, #10)

- **L1 as-of check.** For every leg probability field, record its source timestamp. BLOCK the audit record (not the bet) if any timestamp is ≥ the placement time. Also check that no input result row is on a sealed date (≥ Dec 27, 2026, for research).
- **L2 proxy probability.** Report the share of legs whose probability equals the ask. A prob-floor check on such legs is a price check, not a probability check (CLA-460 G3).
- **L3 in-play.** Label every leg with `hrs_to_start < 0`. The pre-bet snapshot of such a ticket is not a pre-game snapshot.
- **L4 reuse.** Print `reuse_n` per leg and the top 5 most-reused legs per wave.
- **L5 Brier-first grading.** Grade each night on leg Brier at the mid, plus hit rate and sample size. Never grade on realized ROI or CLV alone (catalog #10, #34).

### 7.4 Pseudocode

```
for leg in slate_candidates_or_placed:
    leg.mid = mid(bid, ask)  # null if bid < 0.30
    leg.pmv_c = round(100 * (leg.mid - mid(last_tracker_quote_before(leg.placed_ts))))
    leg.hrs_to_start = hours(leg.start_ts - leg.placed_ts)
    leg.standing_s3 = [PROT_LT96 if cls == PROT_FLOOR_YES and ask < 0.96,
                       STD_YES if cls == STD_PROP_YES,
                       NCAAB if sport == ncaab]
    leg.harvest_flags = thresholds of section 7.2
    write shadow row (schema 7.5), verdict SHADOW_LOG_ONLY
nightly (after settlement, research dates only):
    for flag in harvest flags:
        leg calibration vs mid (game-clustered), Brier delta, n
        ticket counterfactual after S3 with exact random-drop null
    append every run to the multiple-testing ledger
```

### 7.5 Shadow-output schema

`cla479.harvest_flags.leg.v1`, one row per leg:

```
{schema, slate_date, ticket_id, ticker, side, sport, cls, ask, bid, mid, p_leg (= mid),
 pmv_c, hrs_to_start, reuse_n, reuse_warn, standing_s3: [..], harvest_flags: [..],
 shadow_only: true, sealed: bool}
```

`cla479.harvest_flags.ticket.v1`, one row per ticket:

```
{schema, ticket_id, n_legs, n_standing_s3, n_harvest_flagged, n_reuse_warn, n_inplay,
 p_all_mid, mult_ask, verdict: "SHADOW_LOG_ONLY"}
```

### 7.6 Prototype

`CLA-479_scripts/cla479_harvest_flags_shadow.py` implements 7.1–7.5:
- the leg and ticket writers;
- the exact random-drop null;
- a sealed-holdout guard that raises if a Dec 27+ row enters a research counterfactual;
- a self-test.

It was **not executed**, because the runner refused `python3`. Run `--selftest` first. The jq programs in the README are the reference.

### 7.7 Promotion criteria (all required)

1. Forward-only data from the first logged slate after this report, with no Dec 27+ results opened for research before Backtest 05 clears them.
2. At least 300 flagged unique legs and 30 affected tickets.
3. Flagged-leg gap vs mid with |t| ≥ 3.0, game-clustered.
4. After-S3 ticket rescues exceed the exact random-drop null with a one-sided binomial p < 0.01, and the passed-winner count (clean tickets shortened) is at most half the rescues.
5. A placebo (same count of random legs per ticket) fails.
6. Walk-forward Brier improves in at least 3 of 4 folds.
7. Every version is counted in the ledger (`CLA-479_scripts/multiple_testing_ledger.jsonl`, 18 entries here), with one untouched holdout.
8. Blaine reviews and says yes.

Under these criteria nothing in this brief is close. The best candidate, `H6_STEAM_AGAINST`, has 26 compliant legs and needs more than 10x the sample.

## 8. Limitations

- **Placed-ticket sample.** 223 complete tickets with 1 real win. Rescue counts are small integers, and the exact null handles that, but do not read them as precise.
- **`pmv` coverage.** It exists for 4,617 of 9,481 placements, where the tracker saw the leg before placement. `hrs` covers 7,363.
- **Selection.** Placed legs were selected by the bot's rules, so a flag can look different on placed legs than in the universe (CLA-468). I report both sides wherever the universe has the field.
- **NFL OT (#30).** 14 unique total legs, all hit, so OT effects are untestable here.
- **MLB rows.** Untestable until the 2027 season.
- **Reference files.** All inputs are sibling extracts written earlier today. No production file was read for line numbers, so there are no line references to go stale.

## 9. Reproducibility

- **Programs.** Every program, with its check values, is in `research/claude_architect/reports/CLA-479_scripts/README.md`.
- **Outputs:**
  - `p479.jsonl` and `p479i.jsonl` (panel)
  - `iso_rows.jsonl`
  - `p1_flag_calibration.jsonl`
  - `p2_isotonic_walkforward.json`
  - `p3_universe_move_band.json`
  - `p4_ticket_counterfactuals.jsonl`
  - `p5_dabble_isotonic.json`
  - `p6_reuse_inplay_nfl.json`
  - `p7_band_wf_b98_taker.json`
- **Multiple-testing ledger:** `multiple_testing_ledger.jsonl` (18 versions).
