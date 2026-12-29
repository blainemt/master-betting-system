# CLA-698 — Walk-forward validation: follow-through on CLA-645 (Live and sharp-market integration: Gap context), pass 2

Claude (Chief Quant and pre-live auditor). Written 2026-12-28. This is research only. I placed no orders, sent no RFQs, opened no database, edited no production code, restarted nothing and committed nothing. I read no outcome for any game on or after 2026-12-27.

## Executive summary

1. **Verdict: promote to shadow as a process gate. It is not alpha.** At the placement re-quote, qualify every leg on the **mid** and price it at the mid. The production placer today admits on the **ask** with books up to 8c wide (`fast_parlay_placer.py:378`, `:380`, default `--max-spread 0.08` at `:1065`).
   - **Accuracy.** At a 90% floor, admitted legs hit **93.3%** with the placer rule and **94.3%** with the mid rule on Dec 17–26 (4,622 against 3,275 legs). On Dec 3–16 they hit **93.3%** against **94.0%**.
   - **Calibration.** The placer's stated probability, the ask, runs **−1.0 pp** high in both windows (SE 0.37 and 0.49). The mid is within **+0.1 and +0.4 pp** (SE 0.40 and 0.46).
2. **Where the gain comes from.** The legs the gate removes are 29–31% of what the placer admits. They hit **−2.0 pp** under their ask on test (−0.8 on train), and they hit their own mid. The gate shows the market's mid already knew they were weaker. It adds no information beyond the mid. Kept minus removed is **+3.5 pp** (game-cluster bootstrap z 3.5) on test and **+2.2 pp** (z 2.8) on train. The gate hit higher on **16 of 20** test and train days at a 90% floor and **20 of 21** at 85%.
3. **The mid basis does the work. The 5c width cap is second-order.** A threshold search on training dates only picked the mid basis at both floors. On the mid basis, tightening the width from 8c to 5c adds only +0.06 pp (train) and +0.21 pp (test). Keep the 5c cap as a half-spread price rule, not as an accuracy rule.
4. **Revision to CLA-675 R2: drop the NCAAB `min(cal_p, mid)` cap from the qualifier.**
   - At placement, the legs it removes on top of a mid floor hit **93.7%** against a 93.0 mid (995 legs, train) and **93.9%** against 93.0 (442 legs, test). They are calibrated legs thrown away.
   - Keep the cap as an audit flag only. NCAAB stays off live Kalshi.
5. **`*PROT` YES 96c band: keep it on the ask, and add the mid floor.** On the one slate with placement bids (Dec 26), legs with an ask of 96c or more hit **40 of 40**, including 24 whose mid was under 96c. Legs with an ask under 96c hit **86.8%** against an 89.5 ask. This is one slate: it supports the existing rule and is not new evidence.
6. **Parlays and Dabble.**
   - **Random 16-leg slips, one leg per game:** the realized all-hit rate rises from **32.5% to 40.1%** (test) and from **34.2% to 40.1%** (train). Π(mid) matches the realized rate: the ratio is 1.04–1.07. Π(ask) overstates it: the ratio is 0.81–0.86.
   - **Top-priced 16-leg slips** are unchanged (15.6 against 15.4 hits per slate, 19 slates). Those legs are already 97–99c and clean.
   - **Payout per leg** (hit ÷ ask, at a fixed leg count) is mixed: worse on train, better on test. The gate buys accuracy and honest ticket odds. It does not buy payout.
7. **Nulls.** There is no winner's curse from taking the top-priced leg in each game (−0.2 pp test, +0.5 train). On the same set of legs, mid against ask Brier differs by only −0.0003 (z −1.9).

**Ledger:** about 980 cells. No alpha is promoted. The gate (v3 prototype, `CLA-698_scripts/gate698.py`, unit-tested) needs Blaine's sign-off and a forward shadow on Dec 27+ before any live use.

---

## 1. What this pass adds (and does not repeat)

| Already established (do not re-derive) | Source |
|---|---|
| The mid is calibrated at the last quote in every steam bucket. Screened legs that steamed against lose about 5 pp against the screen ask. | CLA-645 §3.1–3.2 |
| The share of legs that steamed against grows with screen age. Rebuild the screen after 120 minutes (R9). | CLA-675 F1 |
| Legs in 6–8c books lose −4.3 pp against the ask. Legs with ask ≥ 90 and mid < 90 are 14.7% of what the placer admits. | CLA-675 F2 (pooled Dec 3–26, last quote) |
| Model–mid blend, model age, path memory and the NHL model edge are all null. | CLA-645, CLA-675 |

**New in this pass:**

- **(a)** A policy-level chronological walk-forward, Dec 3–16 train against Dec 17–26 test, plus a per-day comparison. It runs the placer rule against the gate at floors of **85% and 90%**, by leg class (protected-floor twins, NO ceilings, tail-total and spread NO boosters, game YES).
- **(b)** A threshold search run on training dates only, which separates the mid basis from the width cap.
- **(c)** A walk-forward of the NCAAB qualifier in three forms. CLA-675's v2 silently changed it from `min(cal_p, ask)` to `min(cal_p, mid)`.
- **(d)** Ticket-level tests: top-16 slips, random one-per-game slips, product calibration, and the hit ÷ ask value ratio.
- **(e)** A placed-leg panel with **placement-time bid and ask** from `data/real_bets/*.json`, covering `*PROT` YES, NFL and NCAAF legs that the tracker lacks.
- **(f)** A runnable, tested gate v3.

**Convergence with sibling briefs.** Their own descriptions are summarised here; I did not re-read those reports.

- CLA-652, CLA-664, CLA-685, CLA-688, CLA-692 and CLA-694 each found that the placer's ask floor admits legs whose mid is under the floor, and that a floor on a tight two-sided mid is calibrated.
- CLA-694 rated the mid floor **HOLD**. Its reasoning: the placer's 8c cap already absorbs most of the ask-only damage at a 90% floor, with placed fail − pass at −5.9 pp (z −3.02) at 90% and null at 85%.
- CLA-693 and CLA-696 found `*PROT` 96c+ legs hit 109 of 109.
- These all draw on the same Dec 3–26 tracker and placed data as this brief, so they are **not** independent confirmations.
- This brief agrees on direction. It adds four things the siblings did not cover:
  - the train-only basis-versus-width split (§3.3),
  - the NCAAB cap redundancy (§3.7),
  - ticket-product calibration (§3.6),
  - the observation that the removed legs are calibrated to their mid, which is the reason "HOLD/shadow" rather than "edge" is the right label.

## 2. Data and method

| Source | Rows | Use |
|---|---:|---|
| `CLA-645_scripts/e645.jsonl` | 32,356 graded legs (NBA 15,312, NCAAB 14,615, NHL 2,429), Dec 3–26 | First and last pre-tip quote: ask, bid, `cal_p`, outcome |
| `CLA-698_scripts/placed698.jsonl` (new) | 314 unique placed legs, 310 graded, 141 games; Dec 26, plus 15 NFL legs Dec 17–21 | Placement yes_ask/yes_bid from `data/real_bets/*.json`, joined to outcomes from `CLA-101_scripts/tickets.jsonl` and `CLA-295_scripts/wf_plc.jsonl` |

**Holdout.** Only legs whose ticker game date is before Dec 27 are kept, and that filter runs before any outcome is joined. The Dec 27 and later placement files were parsed for leg quotes only and then dropped by the same filter.

**Leg classes (tracker):**

| Class | Definition |
|---|---|
| `player_yes_floor` | NBA standard YES prop, the protected-floor twin. CLA-303 found the `*PROT` mid equals the standard mid. |
| `player_no_ceiling` | NBA and NHL player NO |
| `total_no_booster` | NCAAB total NO, the extreme tail-total booster at 90c+ |
| `spread_no_booster` | NCAAB spread NO |
| `total_yes`, `spread_yes`, `ml_yes` | NCAAB game YES |

**Policies**, at the last pre-tip quote (the placement proxy) unless marked otherwise:

| Policy | Admit rule | Stated `p_leg` |
|---|---|---|
| **PL** (placer today) | Side ask in [floor, 0.99] and ask − bid ≤ 0.08 | ask |
| **G2** (CLA-675 v2) | Width ≤ 0.05, bid ≥ 0.30, qualifier ≥ floor; NCAAB qualifier = `min(cal_p, mid)` | mid |
| **G2a** | As G2, NCAAB qualifier = `min(cal_p, ask)` (CLA-645 form) | mid |
| **G2m = v3** | As G2, NCAAB qualifier = mid (no model cap) | mid |
| **SCR** (stale screen) | PL rule applied at the first quote, never re-checked | first ask |

**Statistics.**

- Hit rate, mean stated p, gap (hit − p), and SEs clustered by game.
- Brier is computed within each policy's own set. A paired Brier on a common set is in §3.8.
- Kept-minus-removed differences use a 1,000-rep game-cluster bootstrap.
- Nothing was fitted on Dec 17–26.
- **Caveat.** The 5c and 0.30 thresholds were first proposed in CLA-637, CLA-645 and CLA-675 using pooled Dec 3–26 data, so the test window is not untouched for those two numbers. §3.3 re-derives them from training dates alone. The only fully untouched data is Dec 27 onward, which stays sealed.

## 3. Results

### 3.1 Policy walk-forward, pooled NBA, NCAAB and NHL (`r1_policy_cells.json`)

| Floor | Policy | Window | Legs | Games | Hit % | Stated p % | Hit − p, pp (SE) | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 0.90 | PL | train | 7,407 | 634 | 93.30 | 94.31 (ask) | **−1.00 (0.37)** | 0.06185 |
| 0.90 | PL | test | 4,622 | 318 | 93.27 | 94.30 (ask) | **−1.03 (0.49)** | 0.06243 |
| 0.90 | G2 | train | 5,097 | 624 | 93.98 | 93.92 (mid) | +0.06 (0.40) | 0.05585 |
| 0.90 | G2 | test | 3,275 | 299 | **94.29** | 93.92 (mid) | +0.37 (0.46) | 0.05348 |
| 0.90 | G2m (v3) | train | 6,092 | 626 | 93.93 | 93.76 | +0.16 (0.38) | 0.05637 |
| 0.90 | G2m (v3) | test | 3,717 | 305 | **94.24** | 93.82 | +0.43 (0.45) | 0.05391 |
| 0.90 | SCR | train | 3,930 | 525 | 92.44 | 94.59 (first ask) | −2.14 (0.44) | 0.06926 |
| 0.90 | SCR | test | 3,391 | 295 | 93.19 | 94.36 | −1.17 (0.56) | 0.06270 |
| 0.85 | PL | train | 10,846 | 636 | 91.14 | 92.01 | −0.88 (0.36) | 0.07924 |
| 0.85 | PL | test | 6,729 | 318 | 90.93 | 92.04 | −1.11 (0.46) | 0.08088 |
| 0.85 | G2 | train | 8,392 | 628 | 91.97 | 91.58 | +0.39 (0.36) | 0.07261 |
| 0.85 | G2 | test | 5,233 | 303 | 91.86 | 91.62 | +0.24 (0.46) | 0.07342 |
| 0.85 | G2m (v3) | train | 9,752 | 630 | 91.68 | 91.36 | +0.32 (0.35) | 0.07491 |
| 0.85 | G2m (v3) | test | 5,852 | 312 | 91.78 | 91.49 | +0.29 (0.45) | 0.07407 |
| 0.85 | SCR | train | 5,910 | 545 | 90.27 | 92.08 | −1.81 (0.45) | 0.08645 |
| 0.85 | SCR | test | 5,016 | 296 | 91.05 | 92.00 | −0.95 (0.50) | 0.07978 |

**By sport, 90% floor (hit %, with the gap in brackets):**

| Sport | Window | PL (against ask) | G2 (against mid) | SCR (against first ask) |
|---|---|---|---|---|
| NBA | train | 92.28 (−1.11) | 92.80 (−0.43) | 91.84 (−1.92) |
| NBA | test | 93.18 (−0.31) | 93.91 (+0.73) | 92.52 (−1.07) |
| NCAAB | train | 94.06 (−0.94) | 95.18 (+0.52) | 94.35 (−1.98) |
| NCAAB | test | 93.15 (−2.03) | 94.38 (−0.64) | 94.09 (−1.66) |
| NHL | train | 91.30 (−1.09) | 91.18 (−0.88) | 90.36 (−3.62) |
| NHL | test | 95.70 (+2.57) | 98.00 (+5.12; 150 legs, 27 games) | 94.97 (+0.48) |

**Expected misses per 16 legs** (= 16 × miss rate of admitted legs):

| Floor | Window | PL | G2 | Saved |
|---|---|---:|---:|---:|
| 0.90 | test | 1.08 | 0.91 | 0.16 |
| 0.90 | train | 1.07 | 0.96 | 0.11 |
| 0.85 | test | 1.45 | 1.30 | 0.15 |
| 0.85 | train | 1.42 | 1.28 | 0.13 |

At independence, P(16/16) on the test window moves from about 32.8% (0.9327¹⁶) to about 39.0% (0.9429¹⁶). The random-slip replay in §3.6 confirms this.

### 3.2 By leg class, 90% floor (hit %, with hit − stated p in pp and its SE)

| Class | Window | PL legs | PL hit (gap vs ask) | v3 legs | v3 hit (gap vs mid) | SCR hit (gap vs first ask) |
|---|---|---:|---|---:|---|---|
| Protected-floor twin (NBA YES) | train | 596 | 91.44 (−0.91, 1.10) | 426 | 92.02 (−0.40, 1.33) | 90.79 (−1.90, 1.29) |
| Protected-floor twin (NBA YES) | test | 625 | 91.52 (−1.15, 1.45) | 472 | **92.80 (+0.33, 1.30)** | 91.02 (−1.75, 1.61) |
| Player NO ceiling | train | 2,279 | 92.28 (−1.16, 0.62) | 1,873 | 92.63 (−0.53, 0.64) | 91.74 (−2.29, 0.59) |
| Player NO ceiling | test | 1,762 | 94.04 (+0.29, 0.64) | 1,451 | **94.69 (+1.32, 0.68)** | 93.31 (−0.65, 0.72) |
| NCAAB total NO booster | train | 1,117 | 92.93 (−0.93, 1.37) | 784 | 94.01 (+0.67, 1.48) | 89.36 (−4.93, 3.20) |
| NCAAB total NO booster | test | 460 | 91.09 (−2.38, 2.19) | 322 | 91.93 (−0.90, 2.50) | 88.61 (−4.42, 3.68) |
| NCAAB spread NO booster | train | 1,996 | 95.14 (−0.99, 0.60) | 1,822 | 95.50 (+0.41, 0.58) | 96.06 (−1.27, 0.91) |
| NCAAB spread NO booster | test | 1,090 | 94.31 (−2.04, 0.94) | 922 | **95.44 (−0.08, 0.90)** | 96.26 (−0.94, 1.00) |
| NCAAB total YES | test | 466 | 92.49 (−1.27, 1.87) | 353 | 93.20 (+0.24, 1.77) | 92.15 (−2.29, 2.49) |

The gate raises the hit rate in every class in both windows. The stated probability moves to within about ±1 pp of the outcome in every class. NO ceilings on the test window are the only cell where the mid runs about 1.3 pp **under** the outcome (SE 0.68), so they are under-priced if anything.

The stale-screen policy (SCR) is worst on **tail-total NO boosters**: −4.4 to −4.9 pp against the first ask in both windows. A booster screened in the morning must be re-qualified at placement.

### 3.3 Threshold selection on training dates only (`r5_threshold_wf.json`)

The grid covers basis {ask, mid} × width cap {1, 2, 3, 4, 5, 6, 8c} × bid floor {0, 0.30, 0.50}. The objective, fixed before scoring, is the highest training hit rate among rules that keep at least 60% of the placer's training volume.

- **Selected at 90%:** mid basis, 5c width, bid floor 0. That is the same rule as G2, because at a 90c floor a 5c book already implies a bid of at least 0.30. On test it gives 3,275 legs at 94.29% (+0.37 against mid), against 93.27% for the placer.
- **Selected at 85%:** mid basis, **8c** width. On test it gives 5,518 legs at 91.81% (+0.15), against 90.93% for the placer.

Test hit rate by width cap at a 90% floor:

| Width cap | Ask basis: legs | Ask basis: hit (gap vs ask) | Mid basis: legs | Mid basis: hit (gap vs mid) |
|---|---:|---|---:|---|
| 2c | 3,253 | 93.97 (−0.04) | 2,531 | 94.47 (+0.61) |
| 5c | 4,299 | 93.49 (−0.69) | 3,275 | 94.29 (+0.37) |
| 8c (placer) | 4,622 | 93.27 (−1.03) | 3,480 | 94.08 (+0.15) |

**Reading:** on the ask basis, a tighter width only helps because it pulls the ask toward the mid. On the mid basis, width is nearly irrelevant to accuracy: 8c → 5c adds +0.06 pp on train and +0.21 pp on test. So the CLA-675 F2 fix is mostly "floor on the mid". Keep the 5c cap because each leg's half-spread, ln(ask/mid), comes straight out of the multiple (CLA-295: 1.8–2.1% per protected floor).

### 3.4 What the gate removes (`r2_removed_vs_kept.json`)

These are the legs the placer admits and G2 rejects:

| Floor | Window | Removed (share) | Hit | Their ask | Hit − ask (SE) | Their mid | Hit − mid (SE) | Kept − removed, pp (boot SE, z) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.90 | train | 2,310 (31%) | 91.82 | 92.64 | −0.82 (0.68) | 91.14 | +0.68 (0.69) | +2.16 (0.77, 2.8) |
| 0.90 | test | 1,347 (29%) | 90.79 | 92.83 | **−2.03 (1.00)** | 91.21 | −0.42 (0.99) | **+3.50 (0.99, 3.5)** |
| 0.85 | train | 2,454 (23%) | 88.30 | 89.78 | −1.48 (0.78) | 88.36 | −0.05 (0.79) | +3.66 (0.80, 4.6) |
| 0.85 | test | 1,496 (22%) | 87.70 | 90.15 | **−2.45 (1.02)** | 88.50 | −0.80 (1.01) | +4.16 (0.99, 4.2) |

By class at 90%, test:

- **Protected-floor twins:** 153 removed legs hit 87.6% against a 90.6 ask, which fails the 90% floor.
- **NO ceilings:** 311 removed legs hit 91.0% against 91.0.
- **Spread NO boosters:** 326 removed legs hit 92.6% against 95.2. Of those, the 6–8c-book legs hit 89.6% against a 96.8 ask (134 legs).

**Daily walk-forward** (`r3_daily_wf.json`):

| Floor | Window | Days G2 hit higher | Days G2 Brier lower | Mean daily gain |
|---|---|---:|---:|---:|
| 0.90 | test | 6 / 8 | 7 / 8 | +0.79 pp |
| 0.90 | train | 10 / 12 | 11 / 12 | +0.58 pp |
| 0.85 | test | 8 / 8 | 8 / 8 | +1.03 pp |
| 0.85 | train | 12 / 13 | 12 / 13 | +0.89 pp |

**Interpretation (Maya's audit).** The kept-minus-removed gap is partly mechanical, because kept legs carry higher mids. The decisive facts are that the removed legs hit their own mid and miss their ask. The gate does not find hidden weakness. It stops the ticket from stating a probability the market's mid already contradicts, and it stops sub-floor legs from entering a floor-90 ticket. That is a process gate, not an edge.

### 3.5 Reliability by stated-probability bin, test window, all classes (`r4_reliability.json`)

| Bin | PL legs | PL hit (gap vs ask) | G2 legs | G2 hit (gap vs mid) | SCR hit (gap vs first ask) |
|---|---:|---|---:|---|---|
| 0.85–0.88 | 1,188 | 83.42 (−2.57) | 1,032 | 86.14 (−0.27) | 83.72 (−2.27) |
| 0.88–0.90 | 919 | 88.90 (+0.38) | 798 | 89.10 (+0.28) | 90.51 (+1.99) |
| 0.90–0.92 | 983 | 90.44 (−0.08) | 892 | 92.26 (+1.41) | 89.03 (−1.48) |
| 0.92–0.94 | 1,045 | 92.06 (−0.46) | 884 | 93.21 (+0.43) | 91.47 (−1.03) |
| 0.94–0.96 | 952 | 93.07 (−1.38) | 686 | 93.44 (−1.29) | 93.15 (−1.33) |
| 0.96–0.98 | 739 | 94.59 (**−1.95**) | 733 | 97.54 (+0.79) | 94.97 (−1.51) |
| 0.98–1.00 | 903 | 96.90 (**−1.60**) | 208 | 98.08 (−0.13) | 97.85 (−0.67) |

The ask is most overstated where tickets use it most, at 96c and above. In the PL set, 903 legs sit at a 98–99c ask. Only 208 of them have a 98c+ mid inside a 5c book. Many 98–99c asks sit on wide or one-sided books, and their real hit rate is about 97%.

The training window shows the same pattern: PL is −1.4 to −1.9 pp in the 92–94 and 98–100 bins, and G2 is within ±0.9 pp in every bin.

### 3.6 Parlay and Dabble tickets (`r6_slips.json`, `r9_second_pass.json` §c)

**(i) Random one-per-game slips, 90% floor.** Each slip takes a random admitted leg from each of k random games, with 600 draws per slate:

| Policy | Window | k | Slates | Realized all-hit | Stated (Π p) | Realized ÷ stated |
|---|---|---:|---:|---:|---:|---:|
| PL (Π ask) | train | 16 | 12 | 34.2% | 39.7% | 0.86 |
| PL (Π ask) | test | 16 | 7 | 32.5% | 40.3% | **0.81** |
| G2 (Π mid) | train | 16 | 12 | **40.1%** | 37.5% | 1.07 |
| G2 (Π mid) | test | 16 | 7 | **40.1%** | 38.4% | 1.04 |
| PL | test | 8 | 7 | 57.7% | 63.4% | 0.91 |
| G2 | test | 8 | 7 | 62.8% | 61.8% | 1.02 |

G2's realized 16-leg all-hit rate beat PL's on **14 of 19 slates**: 6 of 7 on test and 8 of 12 on train.

**(ii) Top-priced 16, one per game** (the Dabble-style pick of the highest-priced leg per game):

| Window | Slates | PL hits per slate (expected) | G2 hits per slate (expected) | 16/16 slates, PL | 16/16 slates, G2 |
|---|---:|---|---|---:|---:|
| test | 7 | 15.57 (15.80) | 15.43 (15.65) | 5 | 3 |
| train | 12 | 15.83 (15.82) | 15.75 (15.67) | 10 | 9 |

The difference is null. The top-priced legs are 97–99c and mostly clean, so the gate barely changes them. In 19 slates the difference cannot be told from noise.

**No winner's curse.** Under G2, the top-mid leg in each game hits its mid: −0.22 pp (SE 0.98, 299 legs) on test and +0.51 (0.64, 624 legs) on train. Picking the highest-priced leg per game is safe.

**(iii) Payout per leg, hit ÷ ask (`r8_value_ratio.json`):**

| Floor | Policy | Train ln(hit/ask) per leg | Test ln(hit/ask) per leg | Test EV ratio, 30 legs |
|---|---|---:|---:|---:|
| 0.90 | PL | −0.0107 | −0.0110 | 0.72 |
| 0.90 | G2 | −0.0115 | −0.0065 | 0.82 |
| 0.85 | PL | −0.0096 | −0.0121 | 0.70 |
| 0.85 | G2 | −0.0076 | −0.0079 | 0.79 |

The results are mixed at a 90% floor. They favour G2 at 85% in both windows, but on a ratio with no SE. Do not claim a payout gain.

Total-NO boosters lose most per leg under every policy: test ln −0.026 (PL) and −0.030 (G2) at 90%. Their asks sit about 2 pp over their hit rate. This matches CLA-298: the tail-total NO lead has z 1.9 and is not promoted.

### 3.7 NCAAB qualifier: the cap is redundant once you floor on the mid (`r7_ncaab_qualifier.json`)

NCAAB is research and Dabble only, never live Kalshi.

| Floor | Window | Mid only (v3): legs, hit (gap) | `min(cal_p, mid)` (v2): legs, hit (gap) | `min(cal_p, ask)` (CLA-645): legs, hit (gap) |
|---|---|---|---|---|
| 0.90 | train | 3,793, 94.78 (+0.57) | 2,798, 95.18 (+0.52) | 2,988, 94.85 (+0.55) |
| 0.90 | test | 1,794, 94.26 (−0.27) | 1,352, 94.38 (−0.64) | 1,411, 93.83 (−0.94) |
| 0.85 | train | 5,325, 92.49 (+0.26) | 3,965, 93.37 (+0.40) | 4,095, 93.04 (+0.35) |
| 0.85 | test | 2,435, 92.28 (−0.38) | 1,816, 92.68 (−0.76) | 1,874, 92.48 (−0.67) |

Legs the v2 cap removes on top of the mid floor:

| Floor | Window | Legs | Games | Hit | Mid | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| 0.90 | train | 995 | 429 | 93.67 | 92.95 | +0.72 (0.98) |
| 0.90 | test | 442 | 183 | 93.89 | 93.03 | +0.86 (1.37) |
| 0.85 | train | 1,360 | 469 | 89.93 | 90.05 | −0.12 (1.04) |
| 0.85 | test | 619 | 210 | 91.11 | 90.40 | +0.72 (1.34) |

The cap throws away 26–34% of mid-qualified NCAAB legs, and those legs are calibrated. Removing it costs at most 0.1–0.4 pp of hit rate on the kept set and adds 33–36% volume.

The legs admitted by the CLA-645 `min(cal_p, ask)` form but rejected by v2 have a mid under the floor. They hit 90.0% (190 legs, train) and 81.4% (59 legs, test, SE 5.1). The mid floor drops them anyway.

**Revision.** CLA-645 G2 and the CLA-181 cap were right when legs were qualified on `cal_p` or the ask. At a placement mid they are redundant. Keep `NCAAB_CALCAP_WOULD_DROP` as an audit flag (§5).

### 3.8 Same-set Brier: ask against mid on every leg the placer admits

Mid Brier minus ask Brier, game-clustered:

| Floor | Window | Legs | Mid − ask Brier | z |
|---|---|---:|---:|---:|
| 0.90 | test | 4,622 | −0.00027 | −1.86 |
| 0.90 | train | 7,407 | −0.00008 | −0.70 |
| 0.85 | test | 6,729 | −0.00025 | −1.86 |
| 0.85 | train | 10,846 | −0.00006 | −0.57 |

The largest class effect is spread NO boosters on test: −0.00073 (z −2.06).

Re-labelling the probability barely changes Brier. The value lies in which legs cross the floor (§3.4) and in what the ticket's stated odds claim (§3.6), not in a sharper per-leg number.

### 3.9 Placed legs with placement-time bid and ask (`placed698.jsonl`, `r9` §e)

This is one slate. It is not a walk-forward. The panel has 310 graded unique legs in 141 games, almost all on Dec 26, plus 15 NFL legs on Dec 17–21. None was in play at placement.

| Cell | Legs | Hit | Ask | Mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| All placed | 310 | 86.45 | 87.89 | 86.03 | +0.42 (2.02) |
| `*PROT` YES floors | 169 | 89.94 | 91.44 | 88.92 | +1.02 (2.81) |
| `*PROT` YES, ask ≥ 96c | 40 | **100.0** | 97.72 | 94.95 | +5.05 |
| … of which mid < 96c | 24 | **100.0** | 97.08 | 93.35 | +6.65 |
| `*PROT` YES, ask < 96c | 129 | 86.82 | 89.50 | 87.05 | −0.23 (3.7) |
| Width > 5c | 28 | 89.29 | 91.36 | 84.07 | +5.2 (5.2) |
| Ask ≥ 90, mid < 90 | 53 | 90.57 | 91.30 | 87.81 | +2.75 (4.0) |
| Game NO boosters | 16 | 75.0 | 78.88 | 78.12 | −3.1 |

Reading:

- The `*PROT` 96c band holds on the **ask**. Moving it to a 96c mid would have dropped 24 legs that all hit.
- On this one slate, wide-book and ask-passes/mid-fails legs hit **above** their mid. That runs opposite to the tracker, but on 28 and 53 legs from one day.
- Protected contracts settle at the pre-game fair price on first-half-only appearances (CLA-295). That may be why protected floors sit above their mid.
- Verdict: keep R5 on the ask, require the mid floor as well, and do not generalize the mid basis to the `*PROT` band until the forward shadow has at least 100 `*PROT` YES legs on at least 5 dates.

## 4. Verdicts

| Item | Verdict | Evidence |
|---|---|---|
| V1. Qualify on the placement mid; `p_leg` = mid (all classes) | **PROMOTE to shadow, then Blaine sign-off** (process gate) | §3.1–3.6: +0.7 / +1.0 pp hit; stated p bias −1.0 pp → about +0.2 pp; 16/20 and 20/21 days; random 16-leg slips 32.5% → 40.1% |
| V2. Width ≤ 5c and bid ≥ 0.30 | **Keep as a price-quality rule.** Accuracy effect is second-order. | §3.3: +0.06 / +0.21 pp on the mid basis |
| V3. NCAAB `min(cal_p, ·)` cap in the qualifier | **REJECT at placement**; audit flag only | §3.7: removed legs hit +0.7 to +0.9 pp over their mid |
| V4. `*PROT` YES 96c band on the ask | **KEEP**, plus the mid floor | §3.9: one slate, 40/40 |
| V5. Stale screen without re-check (SCR) | **REJECT** (already a rule) | −1.2 to −2.1 pp; tail-total NO −4.4 to −4.9 pp |
| V6. "The gate improves top-priced 16-leg slips" | **NULL** | §3.6 (ii) |
| V7. "The gate improves payout per leg" | **NOT SHOWN** (mixed) | §3.6 (iii) |
| V8. Winner's-curse haircut on top-per-game picks | **NULL**, do not build | §3.6 |

None of these clears the alpha bar (a pre-registered offset with forward t ≥ 3.0). No offset is proposed.

## 5. Gate v3 specification (`cla698.gate_leg.v3`; prototype `CLA-698_scripts/gate698.py`, 8 unit-test groups pass)

**Order of evaluation.** The first rule that fires sets `action`:

| Id | Condition at the placement re-quote | Action |
|---|---|---|
| S0 | Sport not in {nba, nfl, nhl, ncaab, ncaaf, mlb} | `BLOCK_SPORT` |
| R0a | Tip source not ESPN or league | `HOLD_TIP` |
| R0 | now ≥ tip | `BLOCK_LIVE` |
| R0n | Live Kalshi ticket and sport = NCAAB | `BLOCK_SPORT` |
| R10 | Quote older than 300 s | `HOLD_REQUOTE` |
| R9 | Screen older than 120 min | `HOLD_RESCREEN` |
| R1a | ask − bid > 0.05 or bid < 0.30 | `DROP_BOOK` (price quality) |
| R6 | ESPN status change within 20 min and \|m − m_screen\| < 0.02 | `HOLD_NEWS` |
| R7 | Sharp book's own `last_update` ≤ 10 min, a move ≥ 4 pts against the leg, and Kalshi quiet | `HOLD_SHARP` |
| R5 | `*PROT` YES and **ask** < 0.96 | `DROP_PROT_BAND`. Switch player; never step to a tighter rung |
| **R1b (v3)** | **mid < floor, for every class. No NCAAB `cal_p` cap.** | `DROP_REQUOTE` |
| — | Otherwise | `KEEP` / `ADD_LATE` |

**Ticket rules.**

- `p_leg = mid`.
- Ticket probability = Π `p_leg`. Expected misses = Σ(1 − `p_leg`).
- A ticket is placeable only if no intended leg is in a `HOLD_*` or `BLOCK_*` state.
- Dabble finalization takes exactly 16 `KEEP`/`ADD_LATE` legs ranked by `p_leg`, and raises an error rather than padding.
- Stakes are in dollars.

**Audit flags** (they never change the action):

- `ASK_PASSES_MID_FAILS`: what the placer admits today.
- `NCAAB_CALCAP_WOULD_DROP`
- `STEAM_AGAINST`

**Placer change for Blaine to review.** This is not made in this brief.

- Today `standing_rule_problems` (`fast_parlay_placer.py:342–384`) checks `min_price <= side_ask` (line 378) and `spread <= max_spread` (line 380).
- v3 would add `(side_ask + side_bid)/2 >= min_price` and set `--max-spread` to 0.05 by default.
- For `*PROT` YES, `side_ask >= 0.96` stays as it is.
- The ladder builder sorts by `side_ask` (lines 480, 557). Sorting by mid would rank by the probability actually measured. That is a tie-break effect, since §3.6 found no top-pick bias.

**Shadow row `cla698.gate_leg.v3`.** Write it to `research/live_tracker/shadow/cla698_gate_<date>.jsonl` (proposed path; nothing written there). Fields:

- `schema`, `leg`, `sport`, `leg_class`
- `tip_ts`, `tip_source`
- `t_screen`, `t_place`, `screen_age_min`, `quote_age_s`
- `ask_screen`, `bid_screen`, `mid_screen`
- `ask_place`, `bid_place`, `mid_place`, `width_place`
- `floor`, `p_leg`, `cal_p_place`
- `action`, `flags[]`
- `placer_today_admits` (bool: ask ≥ floor and width ≤ 0.08)
- `news_age_min`, `sharp_move_pts`, `sharp_update_age_min`
- `y` (filled at grading only)

**Ticket row `cla698.gate_ticket.v3`:** `n_legs`, `placeable`, `p_all_mid`, `p_all_ask`, `exp_miss`, `stake_usd`, `sports`, `any_live`.

## 6. Promotion criteria for the forward shadow (pre-registered; run once Dec 27+ is unsealed for grading)

Run at least 7 slates and at least 1,500 graded candidate legs. Floors 0.85 and 0.90 are reported separately.

1. Legs with `ASK_PASSES_MID_FAILS` or `DROP_BOOK` hit at least 1.5 pp below their placement ask, with at least 300 legs.
2. `KEEP`/`ADD_LATE` legs hit within ±1.5 pp of `p_leg`, with SE ≤ 1.0, pooled and in each class that has at least 200 legs.
3. The v3 admitted set out-hits the placer-today set on at least 70% of slates.
4. `NCAAB_CALCAP_WOULD_DROP` legs hit within ±2 pp of their mid (at least 200 legs). If they fall more than 2 pp short, restore the cap.
5. `*PROT` YES with ask ≥ 96c and mid < 96c: at least 100 legs on at least 5 dates hit 94% or better. Otherwise, move R5 to require a 96c mid.
6. Random 16-leg slips: realized ÷ Π(mid) between 0.85 and 1.15. Report the bootstrap CI.

Then come Blaine's sign-off and a single-contract paper test before any live code change.

## 7. Impact on the brief's priorities

- **Protected star floors.**
  - The protected-floor twins gain +1.3 pp on test (91.5 → 92.8) and +0.6 pp on train.
  - The 153 twins removed on test hit 87.6%, which fails a 90% floor.
  - The `*PROT` band stays on the ask (≥ 96c), plus the mid floor.
  - If the safer rung is capped or under the band, switch player.
- **Right-tail breakouts.** No signal beyond the mid. There is no top-pick bias. Do not chase.
- **Extreme tail-total and spread boosters.**
  - Re-qualify at placement: the stale screen is −4.4 to −4.9 pp on total NO.
  - Spread NO boosters gain +1.1 pp under v3 (94.3 → 95.4).
  - Total NO still prices about 2 pp under its ask in the hit ÷ ask ratio. Keep it as a booster only on the existing CLA-298 evidence.
- **Dabble 16-leg accuracy.**
  - Top-priced slips are unchanged.
  - Slips that reach into 85–94c legs gain about 0.15 expected hits per 16 legs.
  - Use the CLA-675 R9 120-minute validity.
  - Always exactly 16 legs.
- **Combo multiplier efficiency.**
  - Π(mid) is the honest win probability (realized ÷ stated 1.04–1.07). Π(ask) overstates 16-leg win odds by 14–19%.
  - There is no proven payout-per-leg gain. The 5c cap removes half-spread cost.
- **Pre-bet and post-mortem audits.**
  - Store `placer_today_admits` and the flags on every row. A post-mortem can then separate a miss at a calibrated mid from a miss the placer would have stated about 2 pp too high.

## 8. Limits and traps

- **Placement proxy.** The last tracker quote stands in for placement, usually 1–3 h before tip. Inside T−60 min is unmeasured (CLA-675 §3.2).
- **Sports covered.** The tracker panel covers NBA, NCAAB and NHL only. NFL and NCAAF enter only through 15 + 24 + 5 placed legs. MLB has no December Kalshi legs.
- **Selected panel.** The tracker logs legs with model ≥ 0.70 that are not Out or Doubtful (CLA-637).
- **Placed panel.** It is effectively one slate (Dec 26), with leg outcomes from two extracts. Only bid/ask records from the Dec placer era exist, which is why only 1,218 of 12,328 placed leg rows have a bid.
- **Threshold provenance.** The 5c and 0.30 thresholds came from earlier passes over Dec 3–26 (§2). The mid basis was re-selected on training dates only. Slip results rest on only 19 slates.
- **Brier across policies.** Each policy is scored on its own set, so these numbers compare sets, not models. The paired comparison is §3.8.
- **`r7` ask-cap cell.** The cell labelled `ASKCAP_EXTRA_REMOVED` in `r7_ncaab_qualifier.json` is empty by construction, because min(cal, ask) ≥ min(cal, mid). The corrected cell is in `r9_second_pass.json` §a and is used in §3.7.
- **NHL test cells.** They are small: 150 legs in 27 games. Their +5 pp gaps are noise.

## 9. Multiple-testing ledger (this brief)

| Block | Cells |
|---|---:|
| r1 policy cells | 380 |
| r2 removed/kept | 31 |
| r3 days | 41 |
| r4 reliability | 204 |
| r5 grid | 84 |
| r6 slip summaries | about 36 |
| r7 | 80 |
| r8 | 60 |
| r9 | 61 |
| **Total** | **about 980** |

Nothing is promoted as alpha. The process-gate verdicts rest on the same-direction result in both windows plus the daily sign counts, not on any single cell's t-stat.

## 10. Reproduction

All programs are in `research/claude_architect/reports/CLA-698_scripts/`; see its `README.md`. Run them in this order:

1. `python3 -I build_placed_panel.py`
2. `python3 -I wf698.py`
3. `python3 wf698b.py`
4. `python3 -I gate698.py`

All four were executed in this session. Outputs: `r1`–`r9`, `placed698.jsonl`.
