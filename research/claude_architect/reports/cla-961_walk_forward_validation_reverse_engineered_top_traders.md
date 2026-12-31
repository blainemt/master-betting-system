# CLA-961: Walk-forward validation, reverse-engineered top traders (pass 4)

Claude Architect, Worker 8. Written 2026-12-30, 07:12 to 07:30 AM PT.
Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 47–50 ("88M" wallet, Swisstony, Kalshi aggregate flow) and queue item EXT-003.
Earlier passes on this topic: CLA-195 (walk-forward), CLA-285 (prototype), CLA-383 (leg rules), CLA-474 (post-mortem), CLA-566 (cross-sport), CLA-659 (live and sharp), with follow-ups CLA-684 and CLA-885.

Scope and rules followed: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Research and shadow specification only. I placed no bets, sent no RFQs, opened no SQLite database or `-wal`/`-shm` file, edited no production file, restarted nothing and ran no git command. No result for a game dated December 27, 2026 or later was read; rows from December 27–30 contribute prices and stakes only. Python needs approval in this runner, so every number comes from single-line `jq` programs (saved in `CLA-961_scripts/README.md`), and the Python prototype in section 6 has **never been executed**. No heavy compute was needed, so nothing was sent to Agent37 or Runpod.

---

## 1. Verdict

**Reject. 0 promotions.** This pass tested the copied trader rules on two Kalshi panels that no earlier pass had: 66,975 NBA and NHL period markets (quarters, halves, periods; November 6 to December 26) and 25,995 MLB strikeout-ladder quotes (a full season, 184 dates). These are the first panels in our six sports where the 50–70c band and the under-30c band are well populated, and the MLB panel gives the topic its first long walk-forward (164 test dates against 9–24 before).

| # | Rule from the reference | New evidence in this pass | Result | Verdict |
|---|---|---|---|---|
| R1 | Enter at 50–70c ("88M": +15.2% and +31.1% return) | 34,663 taker sides at 50–70c in the two panels | Return after fees −3.1% to −6.8% in all 8 side × band cells and in both date folds. Date-level mean −4.9% (t −8.8, 49 dates) and −4.3% (t −8.5, 184 dates). No date reached +15% | **Reject** |
| R2 | Never buy under 30c | 54,700 taker sides under 30c | Return −6.9% to −18.0%. The mid is calibrated there (gap −0.7 to +0.7 pp), so the loss is spread plus fee. No forward-placed leg is under 30c | Already satisfied; no new rule |
| R3 | Buy when sportsbook − market ≥ 3 pp (Swisstony) | No new concurrent book and Kalshi data exists before December 27 | Status unchanged from CLA-885: the as-of book veto is unstable across slates, and the buy rule fails | **Reject** (unchanged) |
| R4 | Prefer NO; YES longshots are over-priced (Kalshi aggregate flow) | Band calibration, a fitted slope, the 5c cell and a walk-forward band shift on both panels | Slope 1.000 (SE 0.022) and 0.979 (SE 0.015). 5c YES contracts win 4.56% and 4.65% against asks of 4.74c and 4.55c. Band shifts lose to the mid in 25 of 28 arms. On MLB the sign is the opposite of the claim: NO ceilings at 90c+ hit 0.9 pp **under** the mid | **Reject** |
| R5 | Conviction-weighted stakes | Forward tickets, dollars only | Top 5% of 114 tickets hold 8.5% of $382.54 (the wallet: 51.5%). Stakes are flat, as CLA-195 and CLA-474 recommended | No change |
| R6 | Small probe, then resting orders at better prices | RFQ round logs, new on December 29–30 | Still no ticket quoted twice unchanged. Re-quote rounds swapped legs: fill ÷ fair rose 4.8–9.3 points while the paid multiple fell 10–22% | Not testable from disk |

Two things this pass adds beyond the rejection:

1. **A shadow lead in the veto direction, S961-1.** MLB strikeout NO ceilings with a mid of 90c or more hit 92.63% against a 93.52c mid and a 94.49c ask (4,502 legs; gap to mid −0.89 pp, date-clustered SE 0.44, z −2.0). The gap is negative in 7 of 7 months and in all three rung groups. A first-half haircut scored on the second half improves Brier by 10.5×10⁻⁵ (z −1.34), which is not significant. It supports the standing rule against player NO ceiling traps and contradicts the "be the NO maker in the tails" reading. It cannot be forward-tested until the 2027 MLB season.
2. **Four registered forward tests** (section 7) on 1,583 unique legs already placed for December 27–31, frozen from prices alone. The largest cell is the one that matters most: 424 of 490 forward `*PROT` YES legs (86.5%) were bought under 96c, the class that ran 7–9 pp under its ask before the holdout.

**The leg probability of record stays the tight Kalshi mid.** Across 92,970 quotes in the two new panels, every one of 20 price-band cells is within 2.1 standard errors of the mid, and nothing copied from the traders moves a 90%+ leg, a floor, a ceiling or a booster closer to its true hit rate.

Standing rules are unchanged: Protected Picks stays on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips have exactly 16 legs, a capped safer ceiling rung means switching player and never taking a tighter rung, and stakes are flat and in dollars.

---

## 2. What earlier passes settled, and what was open

Settled before this run (not repeated here):

- R1 band, R2 longshot, R4 side tilt and R5 sizing were null on tracked NBA props, NCAAB lines and NHL points, and on placed legs (CLA-195, CLA-474, CLA-566).
- R3 failed as a buy rule on NCAAB lines, NBA props and NHL points. The veto form (VT-659-1) reached z −3.3 on six slates, fell to z −2.78 under an expanding refit (CLA-684), and did not replicate on three earlier slates (CLA-885: vetoed 24 of 25 against kept 248 of 273), so it is logged as era-unstable.
- Placed YES legs under 96c hit 4–15 pp under their ask through December 26. That is our selection, since the tracked universe is calibrated (CLA-474).

Open before this run:

| Gap named by an earlier pass | Closed here? |
|---|---|
| "The band sits outside the 85%+ legs we build from", and only 2,513 tracked legs sat at 50–70c (CLA-195, CLA-566) | Yes: 34,663 taker sides at 50–70c (26,146 period, 8,517 MLB) |
| "MLB: no Kalshi quotes on disk" (CLA-566) | Yes: CLA-934 decoded a full-season strikeout ladder on December 30 |
| Walk-forwards had 9 to 24 test dates | Yes for MLB (164 test dates); 39 for period markets |
| "No combo was quoted twice" (CLA-195, R6) | No: the new round logs change legs between rounds |
| Forward evidence after December 26 | Sealed. Prices only; four tests registered |

---

## 3. Data and method

| Panel | Source file | Rows used | Dates | Quote time |
|---|---|---|---|---|
| Period markets (P) | `CLA-939_scripts/per939_raw.jsonl` (83,621 markets; 83,363 two-sided) | 66,975 with width ≤ 5c; 693 games. NBA spread 24,491, total 24,572, winner 4,886, team total 4,703; NHL total 3,122, winner 3,135, spread 2,066 | Nov 6–Dec 26 (49) | Last hourly candle at least 2 h before the game |
| MLB strikeout ladder (M) | `CLA-934_scripts/p934_legs.jsonl` (26,098 rung rows; 103 one-sided) | 25,995, all ≤ 5c wide; 4,075 pitcher starts; rungs 1+ to 14+ | Mar 25–Sep 27, 2026 (184) | Last pre-game quote |
| RFQ rounds | `CLA-942_scripts/rq942.jsonl` | 44 rounds, 18 fills, 13 tickets | Dec 29–30 | Prices only |
| Forward placed legs | `CLA-937_scripts/placed_fwd.jsonl`, `placed_fwd_meta.jsonl` | 114 tickets, 6,416 leg slots, 1,583 unique legs | Dec 27–31 | Prices and stakes only |

Saved here: `m961_per.jsonl`, `m961_mlb.jsonl` (normalised panels) and `wf961_per.jsonl`, `wf961_mlb.jsonl` (walk-forward shifts).

Definitions:

- Each market row carries the YES bid `b`, YES ask `a`, YES mid `m = (a+b)/2` and YES result `y`. A **YES taker** pays `a` and wins `y`. A **NO taker** pays `1−b` and wins `1−y`. The **own mid** of a NO side is `1−m`.
- **Tight**: `a − b ≤ 5c`, both sides quoted.
- **Fee**: `0.07 × price × (1 − price)` per contract, the convention of the earlier passes. I could not check it against Kalshi's current schedule in this runner. Per-order rounding up would make small orders slightly worse than shown.
- **Return** of a cell: `Σ(win − price − fee) ÷ Σ(price + fee)`.
- **SE**: clustered by game date. Rungs of one ladder and the three outcomes of a winner market are nested, and date clusters absorb that.
- **Walk-forward shift**: for each test date, `shift_cell = Σ(y − m) ÷ (n + 200)` over strictly earlier dates. The 200 pseudo-legs shrink small cells to zero. Prediction `clip(m + shift)`. Score is the paired Brier difference against the raw mid; SE = `sqrt(Σ_date (Σ Δ)²) ÷ N`. Positive means worse than the mid.
- Test folds: P from the 11th date (39 dates, 55,959 markets, first November 16); M from the 21st date (164 dates, 24,442 quotes, first April 14).
- Early and late folds split at the median date: December 1 for P, June 25 for M. The MLB half-season table in 4.6 uses July 1.

---

## 4. Results

### 4.1 Is the mid biased in any price band? No.

Hit rate against the YES mid, by band of the YES mid. Gap in pp, date-clustered SE.

| YES mid | P: n | hit | mid | gap (SE) | z | M: n | hit | mid | gap (SE) | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–10c | 9,141 | 7.17 | 6.61 | +0.55 (0.36) | 1.53 | 4,358 | 7.25 | 6.37 | +0.89 (0.43) | 2.07 |
| 10–20c | 11,462 | 14.49 | 14.36 | +0.13 (0.57) | 0.23 | 3,856 | 15.22 | 14.45 | +0.78 (0.59) | 1.32 |
| 20–30c | 9,667 | 24.53 | 24.97 | −0.44 (0.63) | −0.70 | 2,737 | 24.99 | 24.76 | +0.23 (0.85) | 0.27 |
| 30–50c | 17,272 | 38.05 | 38.61 | −0.56 (0.51) | −1.10 | 4,507 | 40.05 | 39.67 | +0.38 (0.75) | 0.51 |
| 50–60c | 5,494 | 53.42 | 54.52 | −1.10 (0.92) | −1.20 | 2,146 | 54.80 | 55.15 | −0.35 (1.10) | −0.32 |
| 60–70c | 3,964 | 64.08 | 64.62 | −0.55 (1.00) | −0.55 | 2,019 | 64.19 | 64.63 | −0.44 (1.10) | −0.40 |
| 70–85c | 4,922 | 79.01 | 77.91 | +1.11 (1.19) | 0.93 | 3,373 | 77.73 | 77.71 | +0.03 (0.69) | 0.04 |
| 85–90c | 2,254 | 89.22 | 87.48 | +1.74 (0.89) | 1.96 | 1,456 | 87.29 | 87.45 | −0.15 (0.95) | −0.16 |
| 90–95c | 2,635 | 92.11 | 91.96 | +0.15 (0.74) | 0.20 | 1,488 | 92.88 | 91.99 | +0.88 (0.62) | 1.42 |
| 95c+ | 164 | 92.68 | 95.52 | −2.84 (2.25) | −1.26 | 55 | 96.36 | 95.45 | +0.91 (2.56) | 0.36 |

No cell reaches |z| 2.1, against a bar of about 3.0 for 20 cells. The 88M band (50–70c) is slightly *under* the mid in all four cells. The one cell near z 2 is MLB YES longshots hitting **more** often than priced, which is the reverse of the over-priced longshot that R4 assumes.

### 4.2 What a taker earns by side and price (R1, R2)

Return after fees, by the taker's own price. All 32 cells are negative, and so is every one of the 64 fold cells.

| Taker price | P YES: n | vs ask pp (SE) | return | early / late | P NO: n | vs ask pp (SE) | return | early / late |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| under 30c | 28,621 | −1.32 (0.45) | −13.2% | −14.9 / −11.8 | 9,377 | −2.21 (0.87) | −18.0% | −11.3 / −22.7 |
| 30–50c | 17,946 | −1.76 (0.54) | −8.5% | −10.5 / −6.7 | 8,804 | −0.66 (0.88) | −5.5% | −3.7 / −7.1 |
| **50–60c** | 5,687 | −2.07 (0.94) | **−6.8%** | −7.5 / −6.2 | 6,581 | −0.70 (0.70) | **−4.3%** | −3.6 / −4.9 |
| **60–70c** | 4,157 | −1.95 (0.94) | **−5.4%** | −7.0 / −3.9 | 9,721 | −0.44 (0.62) | **−3.1%** | −2.8 / −3.3 |
| 70–85c | 4,679 | −0.36 (1.28) | −2.0% | −4.6 / −0.1 | 14,680 | −1.27 (0.62) | −3.2% | −2.4 / −3.9 |
| 85–90c | 2,156 | −0.42 (0.98) | −1.4% | −2.6 / −0.6 | 5,669 | −1.36 (0.55) | −2.4% | −3.1 / −2.0 |
| 90–95c | 2,748 | −0.82 (0.72) | −1.5% | −3.8 / −0.1 | 7,185 | −1.83 (0.44) | −2.5% | −3.5 / −1.9 |
| 95c+ | 981 | −2.15 (0.96) | −2.6% | −3.3 / −1.6 | 4,958 | −1.75 (0.42) | −2.1% | −2.6 / −1.6 |

| Taker price | M YES: n | vs ask pp (SE) | return | early / late | M NO: n | vs ask pp (SE) | return | early / late |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| under 30c | 10,636 | −0.23 (0.45) | −6.9% | −9.3 / −4.9 | 6,069 | −1.03 (0.55) | −11.1% | −14.5 / −8.8 |
| 30–50c | 4,628 | −0.31 (0.75) | −4.8% | −4.8 / −4.7 | 4,241 | −0.84 (0.80) | −6.0% | −9.1 / −3.3 |
| **50–60c** | 2,075 | −0.55 (1.09) | **−4.0%** | −2.2 / −5.8 | 2,107 | −0.24 (1.04) | **−3.5%** | −2.7 / −4.2 |
| **60–70c** | 2,036 | −1.91 (1.11) | **−5.3%** | −4.9 / −5.7 | 2,299 | −0.69 (1.02) | **−3.5%** | −5.2 / −1.9 |
| 70–85c | 3,261 | −0.53 (0.76) | −2.2% | −2.7 / −1.9 | 4,231 | −2.03 (0.70) | −4.1% | −3.6 / −4.5 |
| 85–90c | 1,391 | −1.86 (1.01) | −3.0% | −0.7 / −4.7 | 2,020 | −0.93 (0.72) | −2.0% | −2.9 / −1.2 |
| 90–95c | 1,595 | −0.20 (0.69) | −0.8% | −1.4 / −0.4 | 2,708 | −1.84 (0.56) | −2.5% | −2.5 / −2.6 |
| 95c+ | 373 | −1.26 (1.20) | −1.6% | −0.2 / −3.1 | 2,320 | −1.80 (0.49) | −2.1% | −1.8 / −2.5 |

Date-level return of the whole 50–70c band (both sides pooled):

| Panel | Dates | Mean return | SD | t | Dates above zero | Best date | Dates at +15% or more |
|---|---:|---:|---:|---:|---:|---:|---:|
| P | 49 | −4.93% | 3.93 | −8.78 | 2 | +2.9% | 0 |
| M | 184 | −4.34% | 6.97 | −8.45 | 48 | +13.1% | 0 |

The wallet's +15% and +31% came from maker fills in tennis against stale quotes. A taker in our sports loses about the half-spread plus the fee in that band, every week of the sample. These two t-values are the only results in this pass that clear a multiple-testing bar, and they are rejections.

Under 30c the mid is calibrated on both sides (gap −0.73 to +0.66 pp), so the −7% to −18% return is the cost of crossing a spread that is large relative to the price. That matches CLA-195 on a sample 1.9 times as large.

### 4.3 Walk-forward: a band or side shift against the raw mid (R1, R2, R4 in probability form)

A shift keyed on the YES-mid band lets YES longshots be over-priced, favourites under-priced and the 50–70c band cheap, all at once. Cell-level arms add sport × market type (P) or rung group (M). Brier difference ×10⁻⁵, positive = worse than the mid.

| Scored subset | P: n | band shift (z) | cell shift (z) | M: n | band shift (z) | cell shift (z) |
|---|---:|---:|---:|---:|---:|---:|
| All quotes | 55,959 | +12.0 (1.73) | +18.3 (2.12) | 24,442 | +11.6 (1.79) | +17.5 (2.88) |
| Favoured side 90c+ | 10,188 | +4.2 (0.67) | +8.1 (0.84) | 5,611 | −2.5 (−0.54) | +0.1 (0.02) |
| YES favoured 90c+ | 2,344 | +15.6 (1.13) | +22.6 (1.73) | 1,497 | +0.7 (0.07) | +1.6 (0.17) |
| NO favoured 90c+ | 7,844 | +0.8 (0.11) | +3.7 (0.29) | 4,114 | −3.7 (−0.73) | −0.4 (−0.09) |
| YES mid 30–70c | 21,996 | +17.5 (1.23) | +24.7 (1.67) | 7,979 | +22.5 (1.27) | +31.2 (2.10) |
| YES mid 50–70c | 7,682 | +44.6 (1.32) | +41.8 (1.55) | 3,845 | +28.0 (1.16) | +31.0 (1.64) |
| YES mid under 30c | 25,519 | +4.2 (1.18) | +8.5 (0.98) | 10,331 | +3.5 (0.65) | +9.3 (1.64) |

25 of 28 arms are worse than the mid. The three that are better are all MLB 90c+ cells, none beyond z −0.73.

Used as a gate, the shifts point the wrong way on later dates:

| Gate (from earlier dates) | P: n | forward YES gap vs mid (SE) | M: n | forward YES gap vs mid (SE) |
|---|---:|---:|---:|---:|
| Band shift ≥ +1 pp ("buy YES") | 8,056 | −0.50 (0.76) | 1,392 | −1.83 (1.06) |
| Band shift ≤ −1 pp ("fade YES") | 6,300 | −0.10 (0.85) | 1,126 | +1.09 (2.38) |
| Cell shift ≥ +1.5 pp | 7,471 | −0.38 (0.77) | 522 | −2.25 (2.06) |
| Cell shift ≤ −1.5 pp | 6,141 | −0.32 (0.84) | 676 | +2.51 (2.94) |

Cells that looked cheap went on to hit below the mid in both panels. Cells that looked rich hit above the mid in MLB and at the mid in period markets. The sign is wrong in 6 of 8 replays, so band gaps do not persist.

### 4.4 The favourite-longshot slope (R4, one parameter)

Fit `P(yes) = sigmoid(α + β · ln(m/(1−m)))`. β above 1 would mean favourites are under-priced and longshots over-priced.

| Panel | Full-sample β (clustered SE) | α | First-half fit (α, β) | Second half, all: ΔBrier ×10⁻⁵ (z) | Second half, 90c+ | Second half, 30–70c |
|---|---:|---:|---|---:|---:|---:|
| P | 1.0003 (0.0216) | −0.005 | −0.050, 0.969 | +14.5 (1.28), n 37,240 | +7.1 (1.52), n 6,950 | +6.0 (0.37) |
| M | 0.9791 (0.0146) | +0.017 | +0.033, 0.996 | +2.7 (0.36), n 14,135 | −5.4 (−1.97), n 3,133 | +10.4 (0.72) |

There is no favourite-longshot bias in the period panel (β = 1.000). In MLB β is 1.4 SE *below* 1, the reverse direction. The one favourable test cell (MLB 90c+, z −1.97) comes from the intercept, which lifts YES longshots slightly; that is the NO-ceiling shortfall of section 4.6 again, seen through a second arm.

### 4.5 The 5c contract and wide books (Kalshi aggregate flow)

The reference says 5c contracts win 4.18%, and that makers selling them do well.

| Cell | P: n | win | mean ask | mean bid | win − ask (SE) | M: n | win | mean ask | mean bid | win − ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| YES ask ≤ 5c | 1,118 | 4.56% | 4.74c | 2.82c | −0.18 (0.72) | 731 | 4.65% | 4.55c | 2.81c | +0.11 (0.80) |

In our sports a 5c YES wins at its ask. A NO order resting at `1 − ask` would earn +0.18 pp (P) and −0.11 pp (M) before any adverse selection, which is nothing. The NO taker at `1 − bid` pays about 97.2c for a 95.4% leg.

Wide period books (width 6–20c, 15,768 markets, excluded everywhere else) are also calibrated at the mid: 0–10c −0.35 pp (SE 0.42, n 3,110), 10–30c −0.02 (0.57), 30–70c −0.60 (1.19), 70–90c +0.74 (1.44), 90c+ −1.08 (1.48, n 844). The MLB extract has no wide quotes.

### 4.6 The legs we build from: 90c+ floors, NO ceilings and boosters

Favoured side with own mid of 90c or more. Gap is hit minus own mid.

**Period markets (tail-total and spread boosters, period winners):**

| Cell | n | hit | own mid | ask | gap pp (SE) |
|---|---:|---:|---:|---:|---:|
| All NO-favoured | 9,746 | 92.63 | 93.18 | 94.59 | −0.55 (0.36) |
| All YES-favoured | 2,799 | 92.14 | 92.17 | 93.73 | −0.03 (0.77) |
| NBA spread NO | 5,113 | 92.02 | 93.02 | 94.42 | −1.00 (0.64) |
| NBA total NO | 2,204 | 93.19 | 92.37 | 93.96 | +0.83 (0.61) |
| NBA total YES | 2,180 | 92.48 | 92.50 | 94.08 | −0.02 (0.95) |
| NBA winner NO | 1,596 | 95.11 | 95.58 | 96.88 | −0.47 (0.59) |
| NBA team total NO | 127 | 92.91 | 90.96 | 92.55 | +1.95 (2.32) |
| NBA team total YES | 154 | 94.81 | 91.18 | 92.64 | +3.63 (1.90) |
| NHL spread NO | 706 | 89.66 | 91.81 | 93.00 | −2.15 (1.13) |
| NHL total YES | 465 | 89.68 | 90.95 | 92.46 | −1.28 (1.27) |

By price: 90–93c −0.53 (0.43, n 6,218); 93–95c −0.06 (0.40, n 3,568); 95–97c −0.77 (0.50, n 2,582); 97c+ +0.59 (1.03, n 177). NO minus YES is −0.52 pp (SE 0.85). No cell is significant, and the side tilt has the wrong sign for R4.

**MLB strikeout ladder (the only new floor and ceiling evidence):**

| Cell | n | hit | own mid | ask | gap pp (SE) | z |
|---|---:|---:|---:|---:|---:|---:|
| YES floors (low rung, mid 90c+) | 1,543 | 93.00 | 92.12 | 93.28 | +0.89 (0.61) | 1.46 |
| NO ceilings (high rung, mid 90c+) | 4,502 | 92.63 | 93.52 | 94.49 | −0.89 (0.44) | −2.02 |
| NO minus YES | | | | | −1.78 (0.75) | −2.37 |

| NO ceilings, split | n | gap pp (SE) |
|---|---:|---:|
| First half (to June 30) | 2,390 | −0.64 (0.59) |
| Second half (from July 1) | 2,112 | −1.18 (0.65) |
| Own mid 90–93c | 1,676 | −1.59 (0.76) |
| 93–95c | 1,601 | −0.27 (0.58) |
| 95–97c | 1,053 | −0.84 (0.64) |
| 97c+ | 172 | −0.23 (1.23) |
| Rung 5–7 | 635 | −0.69 (1.07) |
| Rung 8–9 | 2,423 | −1.09 (0.58) |
| Rung 10+ | 1,444 | −0.65 (0.71) |

By month the ceiling gap is −4.96 (March, 35 legs), −0.35, −1.17, −0.17, −0.79, −1.32 and −1.50: negative in 7 of 7. Floors: first half +1.59 (0.85, n 693), second half +0.31 (0.86, n 850); at 90–93c +1.57 (0.75), at 93–95c −1.00 (1.24).

Walk-forward check of the ceiling gap: a haircut of −0.63 pp fitted on dates before June 25, applied to the 2,287 ceilings from June 25 on, improves Brier by 10.5×10⁻⁵ (z −1.34). At date level it is not a steady effect: of 171 dates with 10 or more ceilings, 81 are below the mid. The shortfall comes from a few large breakout days, which is what a right tail looks like.

Reading for our leg types:

- **Right-tail breakouts are under-priced at the mid, not over-priced.** High strikeout rungs priced under 10c hit 7.25% against a 6.37c mid. The YES taker still loses 6.9% after spread and fee, so this is not a buy.
- **NO ceilings pay for that.** At 90c+ the NO ceiling taker is 1.8 pp under the ask (return −2.1% to −2.5%), the worst of the four 90c+ classes in the MLB panel. This agrees with CLA-083 and CLA-321 (NO ceilings are vetoes only) and with the standing rule.
- **Floors sit at or slightly above the mid** (+0.89 pp, z 1.46; return −0.8% at 90–95c, the best taker cell in either panel). That is in line with CLA-931's low-leash floor lead and is not a new edge.

### 4.7 Sixteen-leg selection

Per slate, favoured legs with own mid 0.90–0.97, at most one per game (P) or per start (M), up to 16 legs, ranked by the plain mid or by mid plus the walk-forward cell shift (the "trader tilt"). Test folds only.

| Panel | Slates | Ranking | Legs | Hits | Hit rate | Mean mid | Clean slates |
|---|---:|---|---:|---:|---:|---:|---:|
| P | 38 | Mid | 496 | 460 | 92.7% | 94.7c | 15 |
| P | 38 | Tilted | 496 | 464 | 93.5% | 94.4c | 16 |
| M | 133 | Mid | 2,128 | 2,003 | 94.1% | 94.8c | 47 |
| M | 133 | Tilted | 2,128 | 2,000 | 94.0% | 94.7c | 44 |

Period slates average 13 legs because few dates have 16 games; MLB slates are full 16s. The tilt adds 4 hits in one panel and loses 3 in the other. For a 16-leg Dabble slip, ranking by the tight mid is as good as anything the trader rules produce. On the MLB slates 47 of 133 (35%) went clean, against 42% implied by the mids and 38% implied by the realized 94.1% leg rate.

### 4.8 Probe-then-maker (R6) and stake concentration (R5)

RFQ round logs exist from December 29 (prices only): 44 rounds on 18 fills, 13 distinct tickets, 7–17 makers quoting in round one.

- Rounds with no leg swap logged zero quotes after about 1.3 s, so no unchanged ticket was ever quoted twice. R6 in its pure form (same exposure, better price later) still has zero observations.
- Four rungs were re-quoted three times with two legs swapped per round:

| Rung | Best quote, rounds 1 → 3 | Posted fair, rounds 1 → 3 | Fill ÷ fair | Change in paid multiple |
|---|---|---|---|---:|
| 50X | 37.0 → 34.5 → 33.3 | 50.2 → 45.2 → 41.9 | 0.738 → 0.795 | −10.0% |
| 100X | 71.4 → 62.5 → 55.6 | 103.7 → 88.0 → 71.3 | 0.689 → 0.779 | −22.2% |
| 250X | 156.3 → 135.1 → 126.6 | 252.3 → 200.6 → 177.7 | 0.619 → 0.712 | −19.0% |
| 500X | 333.3 → 333.3 → 294.1 | 502.0 → 490.8 → 412.9 | 0.664 → 0.712 | −11.8% |

The logged `requote_improved = true` means the ratio to fair improved (by 7.2 points on average). The multiple actually offered fell by 15.8% on average, because the swapped-in legs were safer. That is a different ticket, not a better price for the same ticket. CLA-942 priced the same rounds as a marginal-add credit of about 0.60; the reading for R6 is that our re-quote loop trades multiple for fair-share and does not accumulate at improving prices.

Stake concentration on forward tickets (dollars only): 114 tickets, $382.54 in total, median $3.37, largest $7.42. The top 5% (6 tickets) hold 8.5% of the dollars, against 51.5% for the wallet. CLA-474 found our larger stakes carried no information, so flat is correct.

### 4.9 Forward exposure by audit tag (prices only, results sealed)

Unique legs with a ticker date of December 27–31 on tickets already placed (NBA 942, NCAAB 377, NHL 127, NFL 99, NCAAF 38).

| Tag | Unique legs | Ticket slots | Mean ask |
|---|---:|---:|---:|
| Under 30c | 0 | 0 | |
| 30–50c | 1 | 5 | 45.0c |
| 50–70c (the 88M band) | 33 | 78 | 61.1c |
| 70–85c | 109 | 312 | 78.8c |
| `*PROT` YES 85–96c | 424 | 2,306 | 90.6c |
| `*PROT` YES 96c+ | 66 | 421 | 97.3c |
| Other YES 85–96c (lines, winners, any unprotected prop; not split here) | 258 | 934 | 90.7c |
| Other YES 96c+ | 37 | 148 | 97.9c |
| NO 85–96c | 598 | 2,011 | 90.9c |
| NO 96c+ | 55 | 197 | 97.1c |
| YES with no ask at placement | 2 | 4 | |
| Total | 1,583 | 6,416 | |

Two audit facts, neither of which needs a result:

- **86.5% of forward `*PROT` YES legs (424 of 490; 2,306 of 2,727 slots) were bought under 96c.** Before the holdout that class hit 7–9 pp under its ask on five slates, while 96c+ went 85 of 85 (CLA-474, CLA-684, CLA-945). The research fix (no YES leg under a 96c ask) exists and waits on Blaine. Protected Picks and the `*PROT` requirement are not in question; the price floor inside `*PROT` is.
- Only 2 forward YES legs have no ask at placement. CLA-474 counted 952 unpriced YES ticket-legs before the holdout (its fix F2).

---

## 5. Impact on each leg type

| Leg type | Does any trader rule raise its hit rate or calibration? | What to use |
|---|---|---|
| Protected star floors (`*PROT` YES) | No. No new graded `*PROT` data exists before December 27. The MLB floor analogue is at the mid (+0.9 pp, z 1.5) | Tight mid as probability; the 96c ask floor decision is with Blaine; RT-961-1 will score the forward legs |
| Right-tail breakouts | No. High-rung YES under 10c hits above its mid (+0.9 pp) but loses 6.9% after costs | Do not buy tails for value; treat the tail as the reason NO ceilings miss |
| NO ceilings | The copied rule (prefer NO in the tails) is contradicted: −0.9 pp to mid, −1.8 pp to ask on MLB | Standing rule holds: no player NO ceiling traps; if a safer rung is capped, switch player |
| Tail-total and spread boosters | No. Period-market NO boosters at 90c+ are −0.55 pp to mid (SE 0.36); no cell differs from zero | Mid as probability; independence rules from CLA-939 |
| Dabble 16-leg accuracy | No. Tilted ranking ±4 hits in 2,624 legs | Rank by tight mid, one leg per game, exactly 16 legs |
| Combo multiplier efficiency | No. Re-quote rounds cut the multiple 10–22% to gain 5–9 points of fill ÷ fair | Judge a re-quote on the multiple for unchanged legs, not on fill ÷ fair |
| Pre-bet and post-mortem audit | Yes, as tags only | Section 6 schema; forward tag counts in 4.9 |

Measured against the targets: the two new panels put a tight-mid 90c+ leg at 92.1–93.0% realized, and a 16-leg slate at 94.1% per leg with 35% clean. The gap to near-perfect alternate lines is the last 6 pp per leg, and none of it is recovered by copying these traders. What has moved hit rates in this repo is the quote-class work (tight width, the 96c floor on YES, the mid as probability), and that is where the next gains are.

---

## 6. Implementation (shadow only)

### 6.1 Feature definitions

For a leg with side `s`, YES bid `b` and YES ask `a` at decision time:

```
own_price = a          if s == yes else 1 - b
own_mid   = (a+b)/2    if s == yes else 1 - (a+b)/2
width     = a - b
tight     = b > 0 and a < 1 and width <= 0.05
fee       = 0.07 * own_price * (1 - own_price)
breakeven = own_price + fee                    # hit rate needed to break even as a taker
```

| Tag | Exact rule | Use |
|---|---|---|
| `TT_BAND_50_70` | `0.50 <= own_price < 0.70` | Audit only. Expected taker return −3% to −7% |
| `TT_LONGSHOT_LT30` | `own_price < 0.30` | Audit only. Expected −7% to −18% |
| `TT_YES_LT96` | `s == yes and own_price < 0.96` | Audit; counts toward RT-961-1 when the series ends in `PROT` |
| `TT_NO_TAIL` | `s == no and own_mid >= 0.90` on a player-prop ladder | Audit; shadow lead S961-1 on MLB strikeouts |
| `TT_UNPRICED` | `a` or `b` missing | Fail closed: status `NOT_EVALUATED`, never `PASS` |
| `TT_REQUOTE_MULT_DROP` | Paid multiple in round k under round 1 by more than 5% while `fill_over_fair` rose | Post-mortem flag on re-quote loops |

No tag changes a probability, a rank or a stake. `p_leg = own_mid` when `tight`, else `NOT_EVALUATED`.

### 6.2 Pseudocode

```
def audit_leg(leg):
    if leg.bid is None or leg.ask is None: return row(status="NOT_EVALUATED", tags=["TT_UNPRICED"])
    f = features(leg)                      # section 6.1
    tags = [t for t in RULES if RULES[t](leg, f)]
    return row(status="LOGGED", p_leg=f.own_mid if f.tight else None,
               breakeven=f.breakeven, tags=tags, s961_1=(leg.sport=="MLB" and "TT_NO_TAIL" in tags))

def audit_requote(rounds):                 # rounds: list of {round, best_fill_mult, fair_mult, swaps}
    r1 = rounds[0]
    for r in rounds[1:]:
        if r.best_fill_mult and r.best_fill_mult < 0.95 * r1.best_fill_mult \
           and r.best_fill_mult / r.fair_mult > r1.best_fill_mult / r1.fair_mult:
            yield flag("TT_REQUOTE_MULT_DROP", round=r.round,
                       mult_change=r.best_fill_mult / r1.best_fill_mult - 1, n_swaps=len(r.swaps))
```

The prototype is `CLA-961_scripts/cla961_top_trader_audit_shadow.py` (standard library only, **unexecuted**; the walk-forward shift function mirrors the jq in the README).

### 6.3 Shadow output schema `cla961.top_trader_audit.v1`

One JSON line per leg per build:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla961.top_trader_audit.v1` |
| `ts_utc`, `build_id` | string | Build time and pool build id |
| `ticker`, `side`, `sport`, `series` | string | Leg identity; sport must be one of the six |
| `bid`, `ask`, `own_price`, `own_mid`, `width` | number or null | Quote at build time |
| `tight` | bool | Width ≤ 5c and two-sided |
| `fee`, `breakeven` | number | Section 6.1 |
| `p_leg` | number or null | `own_mid` when tight, else null |
| `tags` | array of string | Section 6.1 |
| `is_prot` | bool | Series ends in `PROT` |
| `s961_1` | bool | MLB strikeout NO ceiling, own mid ≥ 0.90 |
| `status` | string | `LOGGED` or `NOT_EVALUATED` |
| `result` | null | Filled only by the grading job, never at build time |

Ticket-level companion row: `tag`, `n_legs`, counts per tag, `sum_own_price`, `requote_flags`.

---

## 7. Promotion criteria and registered forward tests

Nothing is proposed for promotion. For any tag to become a gate it must meet all of these:

1. Fitted only on dates before the scored dates, with parameters frozen and logged first.
2. At least 300 forward legs in the cell from at least 8 slates, game-clustered t of 3.0 or more in magnitude against the tight mid (or the ask, if stated in advance).
3. Same sign in at least two sports or two non-overlapping date blocks.
4. It survives the ledger in section 8 (Holm), and the untouched holdout is scored once.
5. Paper-tested on single contracts first, then Blaine's yes.

Registered now, from prices alone, to be scored once when Blaine unseals December 27+ results (file `CLA-961_scripts/sealed_forecast_dec27_31.json`). Hits are counted on unique legs with game-clustered SE.

| Test | Cell | n | Σ ask | Forecast A | Forecast B | Decision |
|---|---|---:|---:|---|---|---|
| RT-961-1 | `*PROT` YES 85–96c | 424 | 384.16 | Universe-calibrated: ask − 1.0 pp → 379.9 hits (89.6%) | Selection failure persists: ask − 7.4 pp → 352.8 hits (83.2%) | B is supported if the rate is at or under 86.4% and t against A ≤ −3. That would be forward evidence for the 96c floor. A is supported at 86.4% or more |
| RT-961-2 | 50–70c band | 33 | 20.16 | Mid-calibrated: ask − 1.5 pp → 19.7 hits (59.6%) | 88M return of +15% after fee → 23.8 hits (72.2%) | Descriptive only (33 legs cannot reach t 3) |
| RT-961-3 | NO 85–96c | 598 | 543.52 | Ask − 1.4 pp → 535.1 hits (89.5%) | None (R4 gives no number) | Compare with the YES cells; R4 needs NO minus YES of +3 pp or more with t ≥ 3 |
| RT-961-4 | `*PROT` YES 96c+ | 66 | 64.22 | At or above ask → 64 or more hits | | Fewer than 62 hits would reopen the 96c floor |

S961-1 (MLB NO ceilings) is frozen at a −0.89 pp haircut and is veto-direction only. Its forward test is the first 60 game dates of the 2027 MLB season: at least 1,500 ceilings at own mid 90c+, date-clustered t ≤ −3.0 against the mid. Until then it only reinforces a rule we already follow.

---

## 8. Multiple-testing ledger

File: `CLA-961_scripts/multiple_testing_ledger.jsonl`.

| Family | Looks | Largest \|z\| in favour of a rule | Clears the bar? |
|---|---:|---|---|
| Band calibration (4.1) | 20 | 2.07 (MLB longshots above the mid; opposite to R4) | No |
| Taker return cells and folds (4.2) | 32 cells, 64 fold cells | None positive | No |
| Date-level 50–70c return | 2 | t −8.78 and −8.45 **against** R1 | Yes, as rejections |
| Walk-forward shift arms (4.3) | 28 | 0.73 | No |
| Gate replays (4.3) | 8 | Wrong sign in 6 of 8 | No |
| Slope fits and second-half tests (4.4) | 8 | 1.97 (MLB 90c+, intercept) | No |
| 5c cell, 95c bid cell and wide books (4.5) | 9 | 0.8 | No |
| 90c+ cells (4.6) | 39 | 2.37 (MLB NO minus YES; opposite to R4) | No |
| 16-leg selection (4.7) | 2 | +4 and −3 hits | No |
| Stake and RFQ descriptives (4.8) | 2 | Descriptive | n/a |
| **Total this pass** | **about 150** | Bar is \|z\| ≈ 3.6 | Only the two rejections |

With the earlier passes (about 115 cells in CLA-566, 31 looks in CLA-684, and the CLA-195, CLA-383, CLA-474, CLA-659 and CLA-885 tables) the topic has had well over 350 looks. Nothing favourable to a copied rule has cleared its own pass's bar and then replicated.

---

## 9. What was verified and what was not

| Claim | Status |
|---|---|
| Every number in section 4 | **Verified**: produced by the inline jq programs in the README in this session |
| Row counts cross-foot | **Verified**: 90c+ period cells sum to 12,545 = 9,746 + 2,799; forward tag cells sum to 1,583 legs and 6,416 slots |
| No December 27+ result was read | **Verified by construction**: the two graded panels end December 26 and September 27; the forward extracts carry ticker, side, ask and stake only |
| The Python prototype | **Not executed** (Python needs approval in this runner) |
| Fee formula `0.07·p·(1−p)` | **Assumed** from earlier reports; not checked against Kalshi's current schedule |
| Quotes are executable at the stated size | **Not verified**: period quotes are hourly candle closes, MLB quotes are last pre-game snapshots; neither is a fill |
| The upstream extracts are correct | **Not re-derived**: I used CLA-939 and CLA-934 files as built, after checking counts against their READMEs (83,621 and 26,098 rows) |
| "Other YES 85–96c" contains unprotected player props | **Not checked**: the tag does not split lines from props |
| R3 on new data | **Not tested**: no new concurrent book and Kalshi quotes exist before December 27 |
| NFL and NCAAF | **Not tested here**: no Kalshi quote panel with results before December 27 beyond placed legs |

Limits worth keeping in mind: period quotes are taken 2 h or more before the game and MLB quotes at the last pre-game snapshot, so the two panels differ in lead time. Date clustering is conservative for nested ladders but leaves only 39 test dates for period markets. The MLB strikeout market is one stat family in a finished season.

---

## 10. Files

Under `research/claude_architect/reports/CLA-961_scripts/`:

| File | Rows | What |
|---|---:|---|
| `m961_per.jsonl` | 66,975 | Tight period markets: `src, d, g, sp, mt, per, m, b, a, y` |
| `m961_mlb.jsonl` | 25,995 | Tight MLB strikeout rungs: `src, d, g, sp, mt, rung, m, b, a, y` |
| `wf961_per.jsonl` | 66,975 | Same markets with date index `i`, band `k`, walk-forward band shift `dk` and cell shift `dc` |
| `wf961_mlb.jsonl` | 25,995 | Same for MLB (cell = rung group × band) |
| `README.md` | | Every jq program with check values |
| `cla961_top_trader_audit_shadow.py` | | Shadow tagger, unexecuted |
| `sealed_forecast_dec27_31.json` | | RT-961-1 to RT-961-4 and S961-1, frozen |
| `multiple_testing_ledger.jsonl` | 10 | Section 8 |
