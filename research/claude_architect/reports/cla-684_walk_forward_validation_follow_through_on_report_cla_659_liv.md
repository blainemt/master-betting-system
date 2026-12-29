# CLA-684: Walk-forward validation of CLA-659 (live and sharp-market integration, reverse-engineered top traders), pass 2

Author: Claude Architect, worker 2. Written 2026-12-28, 07:09 to about 07:40 PT.
Builds on CLA-659 (same topic, pass 1: `cla-659_live_and_sharp_market_integration_reverse_engineered_top_tra.md`). I do not repeat its tests. I extend it with an expanding-window refit, new leg populations, Brier and calibration of the veto as a probability, a game-cluster bootstrap, a ticket replay under the refit labels, and the two hypotheses CLA-659 left untested (H-659-2 tail totals, H-659-4 NHL props).
Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. This is research only:
- I placed no bets and sent no RFQs.
- I opened no SQLite database or `-wal`/`-shm` file, edited no production file, restarted nothing, and ran no git command.
- I read no secret.
- I read no result for a game on or after Dec 27, 2026. Every input ends Dec 26.

Tooling: `python3` needed approval in this runner, so every number below comes from inline `jq` (programs in `CLA-684_scripts/README.md`). My jq NB inversion matches CLA-659's scipy `pinv` on all 8,307 legs to within 1.2e-5.

---

## Executive summary

1. **VT-659-1 survives a true walk-forward refit, but just below the t = 3 bar.** CLA-659 fitted the NB dispersion and side shifts once (Dec 16–18) and froze them. I refit them on an expanding window before each test date. The rule is placed `*PROT` YES at 90–96c, vetoed when `pinv ≤ ask − 0.03`. Vetoed legs hit **59 of 80 (73.8%, ask 92.1c)**; kept legs hit **145 of 160 (90.6%, ask 92.5c)**. The gap is **−16.9 pp, game-clustered z −2.78**; the game-block bootstrap 95% CI is **−27.4 to −6.3 pp**, and 0 of 2,000 resamples reached 0. With the frozen parameters the gap is −17.9 pp (z −3.27). Refitting moved 17 legs from vetoed to kept; 14 of the 17 hit.
2. **The parameters are stable, apart from the NO shift.** Dispersion r stays at points 8, rebounds 32–48, assists 256–512 and threes 512 in every window. The YES shift stays between −0.17 and −0.25. The NO shift falls from +0.27 to +0.12 as Dec 21–26 legs enter training.
3. **New: the veto does nothing on placed NO ceilings or placed standard YES legs.** Placed NO ceilings at 90–96c: vetoed 32 of 35 (91.4%), kept 154 of 166 (92.8%), z −0.29. Placed standard YES: 13 of 15 against 15 of 17, z −0.13. Bootstrap CI for placed non-`*PROT` legs: −12.9 to +5.4 pp. On tracked tight legs the effect is still there: NO ceilings 40 of 50 against 493 of 526 (z −2.40), standard YES 38 of 49 against 266 of 287 (z −2.07). Vetoed tracked NO ceilings are mostly points rungs (34 of 41). **The NO-ceiling part of VT-659-1 does not hold up on the legs we actually placed.**
4. **The veto is a filter, not a better probability.** Walk-forward Brier gains are zero or negative:
   - Placed `*PROT` 90c+: min(ask, book) − ask = **+0.0019** (SE 0.0043), and the book alone +0.0019.
   - Placed non-`*PROT`: min(ask, book) = **+0.0118** (SE 0.0050, t 2.4), clearly worse.
   - Tracked 90c+ (mid as reference): min(mid, book) − mid = −0.00026 (SE 0.00029), null.

   The book ranks legs correctly inside the `*PROT` band, but its level is not calibrated. **The Kalshi mid, or the ask where there is no bid, stays the leg probability of record.**
5. **It does fix calibration on `*PROT` floors.** Across 90–96c the filter moves placed `*PROT` YES from −7.4 pp against the ask to −2.0 pp (section 5.2). All placed `*PROT` YES legs at 93–96c ran **−9.1 pp** against the ask (84.7% hit, 111 legs). Kept legs ran **−1.5 pp** (92.4%, 79 legs), and vetoed legs **−28.1 pp** (65.6%, 32 legs). At 90–93c the figures are −6.0 (all), −2.5 (kept) and −11.8 (vetoed). At 96c+ the book would have vetoed 25 placed and 10 tracked legs, and **all 35 hit**, so the 96c cap on the veto is confirmed walk-forward.
6. **No ticket is rescued.** I re-ran the attribution with the refit labels on the 72 settled Kalshi tickets from Dec 21–25:
   - 28 tickets carried a vetoed leg ($42.48 staked); 0 won. Of the 44 without one, 4 won.
   - **On no ticket were the vetoed legs the only misses.**
   - On 6 tickets a single miss killed the ticket, and in every case that miss was not a vetoed leg.
7. **The untested hypotheses from CLA-659 come out null or untestable.**
   - **H-659-2 (tail-total veto) is null on NCAAB.** The walk-forward normal from the DraftKings open total was scored on 5,675 tight legs. At 90–96c vetoed legs hit 93.1% (217 legs) against 92.2% kept (z +0.41). At 85–90c: 88.2% against 86.5%. min(mid, book) Brier is +0.00045 (SE 0.00032).
   - **H-659-4 (NHL props) is untestable.** After the walk-forward NO shift, the veto fires on 0 of 54 NHL points legs at 90–96c.
8. **Verdict: REJECT promotion and KEEP SHADOW, with the scope narrowed** (sections 7 and 8).
   - VT-684-1 is the `*PROT` YES veto only. Its parameters are refit on an expanding window and frozen at the Dec 26 fit until Blaine unseals Dec 27+ results.
   - The NO-ceiling arm is split out as VT-684-2, which is weaker and contradicted on placed legs.
   - Standing rules are unchanged:
     - Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
     - Dabble slips have exactly 16 legs.
     - A capped safer ceiling rung means switching to a different player, never moving to a tighter rung.
     - Stakes are in dollars.

---

## 1. What was verified and what was not

| Claim | Status |
|---|---|
| Every number in sections 3–6 | **Verified**: produced by inline jq in this session from files under `research/claude_architect/reports/` (section 10) |
| jq NB inversion = CLA-659 `pinv` | **Verified**: max abs difference 1.2e-5 over 8,307 legs |
| Expanding-window refit uses only data from before each test date | **Verified by construction**: the training set for date D is the tracked tight legs with `d < D` |
| The as-of open book precedes each decision | **Inherited from CLA-659**: verified for placed Dec 21–25 legs and assumed for Dec 26 placed legs, which carry no ticket time |
| NCAAB DK open precedes the Kalshi H mid | **Assumed**: the ESPN pickcenter open is the opening line, and `hh ≥ 1` h means the H quote is at least an hour before tip. I did not check the open's timestamp |
| NHL points shift and veto | **Verified** on CLA-566's `nhl_book_legs.jsonl` (as-of flag true, width ≤ 5c) |
| Dabble effect | **Not measured.** There are no graded Dabble legs with an as-of book on disk for Dec 16–26; section 6.3 is arithmetic |
| Mechanism (tail shape or maker anchoring) | **Hypothesis**, as in CLA-659 section 4 |

---

## 2. What CLA-659 left open, and what this pass tests

| CLA-659 item | Open question | Test here |
|---|---|---|
| VT-659-1 parameters frozen from one fit window | Does the result depend on that single fit? | W1: expanding refit before each test date |
| The NO-ceiling arm was supported only by tracked legs | Does it hold on placed NO ceilings? | W2: placed NO and placed standard YES at 90–96c |
| The veto was scored only as a split | Does the book improve Brier or calibration as a probability? | W3: walk-forward Brier of min(ref, book) and a half-shrink; calibration by bucket |
| z from the clustered SE only | Is the result robust to the inference method? | W4: game-block bootstrap with 2,000 draws |
| E3 used frozen labels | Ticket attribution with refit labels | W5 |
| H-659-2 tail totals | Untested | W6: NCAAB, DraftKings open total |
| H-659-4 NHL props | Untested | W7: CLA-566 NHL points legs |

---

## 3. W1: expanding-window walk-forward refit

**Procedure** (exact; this is what the forward shadow should run):
1. Training set for decision date D: tracked NBA prop legs (`src` `trk` or `d26`) with a bid, width `a − b ≤ 0.05`, an as-of open main line, a graded result, and `d < D`.
2. For each family f in {points, rebounds, assists, threes}, set `r_f = argmin over G = {2, 4, 8, 16, 32, 48, 64, 128, 256, 512}` of the mean of `(y − p_raw(r))²` over training legs of family f. Here `p_raw` is the NB inversion from CLA-659 E1.
3. For each side s in {yes, no}, set `c_s` = the logistic offset that minimises log-loss of `σ(logit(p_raw) + c_s)`, found with 12 Newton steps from 0 over training legs of side s.
4. Score the test legs dated D with `pwf = σ(logit(clip(p_raw(r_f))) + c_s)`, where `clip` limits to [1e-6, 1 − 1e-6].

**Fitted parameters by test date** (`w1_params.json`):

| Test date D | Train legs | Points/Reb/Ast/3s train | r points | r reb | r ast | r 3s | c_yes | c_no |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | 1,972 | 529/572/378/493 | 8 | 48 | 256 | 512 | −0.2472 | +0.2737 |
| Dec 22 | 2,843 | 763/805/550/725 | 8 | 48 | 512 | 512 | −0.2513 | +0.2407 |
| Dec 23 | 3,143 | 845/890/611/797 | 8 | 48 | 512 | 512 | −0.1740 | +0.1510 |
| Dec 25 | 4,452 | 1200/1258/864/1130 | 8 | 32 | 512 | 512 | −0.1832 | +0.1072 |
| Dec 26 | 4,904 | 1314/1379/966/1245 | 8 | 48 | 512 | 512 | −0.2027 | +0.1170 |
| **Dec 27 (v2 forward params)** | 5,665 | 1529/1602/1090/1444 | **8** | **32** | **512** | **512** | **−0.1755** | **+0.1240** |

The Dec 21 row reproduces CLA-659's training counts exactly (529/572/378/493). Its parameters are within 0.0013 of the frozen shifts; only assists differs (r 256 against 512, both nearly Poisson). The points dispersion (r = 8), which drives most vetoes, never moves.

**Placed `*PROT` YES legs, one row per unique leg.** The difference is vetoed minus kept, with a game-clustered z.

| Band | Parameters | Vetoed | Kept | Difference | z | Games with a vetoed leg |
|---|---|---|---|---:|---:|---:|
| 90c+ | Frozen (CLA-659 replication) | 89 of 113 (78.8%), ask 93.1 | 184 of 196 (93.9%), ask 93.8 | −15.1 | −3.37 | 30 |
| 90c+ | **Walk-forward** | 75 of 96 (78.1%), ask 93.0 | 198 of 213 (93.0%), ask 93.8 | −14.8 | **−2.93** | 30 |
| 90–96c | Frozen | 68 of 92 (73.9%), ask 92.0 | 134 of 146 (91.8%), ask 92.5 | −17.9 | −3.27 | 30 |
| 90–96c | **Walk-forward** | **59 of 80 (73.8%), ask 92.1** | **145 of 160 (90.6%), ask 92.5** | **−16.9** | **−2.78** | 29 |

Seventeen legs change label under the refit, all from vetoed to kept, because the smaller later NO and YES shifts raise `pwf` slightly; 14 of the 17 hit. The refit therefore removes borderline vetoes, and the kept set gives up 1.2 pp of hit rate (91.8% to 90.6%) in exchange.

**By slate, walk-forward, 90–96c** (vetoed against kept):

| Date | Vetoed | Kept | Difference |
|---|---|---|---:|
| Dec 21 | 25 of 34 (73.5%) | 57 of 60 (95.0%) | −21.5 |
| Dec 22 | 4 of 5 | none kept | n/a |
| Dec 23 | 14 of 20 (70.0%) | 43 of 49 (87.8%) | −17.8 |
| Dec 25 | 1 of 2 | 15 of 17 | −38.2 |
| Dec 26 (forward day) | 15 of 19 (78.9%) | 30 of 34 (88.2%) | −9.3 (z −0.87) |

The sign is negative on 4 of 4 slates that have both groups, and on 3 of 3 slates with at least 5 vetoed legs and a kept group. The Dec 26 forward day is the weakest slate. Dec 22 had no kept `*PROT` leg in 90–96c among placed legs, so switching players on that slate would have needed a 96c+ leg or a leg from outside the placed set.

**Family split, walk-forward, placed `*PROT` 90–96c:**

| Family | Vetoed | Kept |
|---|---|---|
| Points | 30 of 39 (76.9%) | 7 of 7 |
| Rebounds | 17 of 21 (81.0%) | 73 of 83 (88.0%) |
| Assists | 6 of 12 (50.0%) | 27 of 29 (93.1%) |
| Threes | 6 of 8 (75.0%) | 36 of 39 (92.3%) |
| **Without points** | **29 of 41 (70.7%)** | **136 of 151 (90.1%)** |

The rule is not just "no points floors". Without points the gap is −19.4 pp, and the bootstrap CI is −30.9 to −6.5 (section 5).

---

## 4. W2: new leg populations at 90–96c (walk-forward `pwf`, veto `pwf ≤ ask − 0.03`)

Placed legs use the ask, because they have no bid. Tracked legs must be tight (width ≤ 5c).

| Population | Vetoed | Kept | Vetoed mid | Kept mid | Difference | z | Games with a vetoed leg |
|---|---|---|---:|---:|---:|---:|---:|
| Placed `*PROT` YES | 59 of 80 (73.8%) | 145 of 160 (90.6%) | ask 92.1 | ask 92.5 | −16.9 | −2.78 | 29 |
| **Placed NO ceiling** | **32 of 35 (91.4%)** | **154 of 166 (92.8%)** | ask 92.2 | ask 92.3 | **−1.3** | **−0.29** | 15 |
| Placed standard YES | 13 of 15 (86.7%) | 15 of 17 (88.2%) | ask 92.0 | ask 92.1 | −1.6 | −0.13 | 8 |
| Tracked NO ceiling | 40 of 50 (80.0%) | 493 of 526 (93.7%) | 90.7 | 91.6 | −13.7 | −2.40 | 29 |
| Tracked standard YES | 38 of 49 (77.6%) | 266 of 287 (92.7%) | 90.6 | 91.4 | −15.1 | −2.07 | 23 |

**Placed against tracked NO ceilings, by overlap** (unique ticker and side):

| Set | Vetoed | Kept | Vetoed by family |
|---|---|---|---|
| Placed only | 24 of 27 | 51 of 55 | points 11, threes 6, assists 5, rebounds 5 |
| Placed and tracked | 8 of 8 | 103 of 111 | points 8 |
| Tracked only | 31 of 41 | 391 of 416 | points 34, rebounds 6, threes 1 |
| **Union** | **63 of 76 (82.9%)** | **545 of 582 (93.6%)** | |

The NO-ceiling effect comes from tracked-only points NO ceilings, rungs the bot did not choose. On the NO ceilings the bot did place, the veto is null. A plausible reading, not tested, is that the bot's own selection already removes most of these legs. Either way, **the NO-ceiling arm does not earn a place in a live veto from this data**. The standing "no player NO ceiling traps" rule already keeps them off Kalshi tickets. The arm matters for Dabble candidate screening only.

---

## 5. W3 and W4: probability quality, calibration and bootstrap

### 5.1 Walk-forward Brier, 90c+ (reference = ask for placed legs, mid for tracked legs)

ΔBrier is the alternative minus the reference; negative is better. SEs are game-clustered.

| Population | Legs | Games | Hit | Reference | Brier ref | Brier book | min(ref, book) − ref | min(ref, (ref+book)/2) − ref | book − ref |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| Placed `*PROT` YES | 309 | 34 | 88.3% | 93.6 | 0.10320 | 0.10509 | +0.00190 (0.00428) | −0.00091 (0.00149) | +0.00189 (0.00428) |
| Placed NO and standard YES | 315 | 35 | 92.7% | 93.6 | 0.06752 | 0.07993 | **+0.01183 (0.00497), t 2.38** | +0.00257 (0.00199) | +0.01241 (0.00503) |
| Tracked tight, non-`*PROT` | 959 | 41 | 92.8% | 93.1 | 0.06677 | 0.06662 | −0.00026 (0.00029) | −0.00018 (0.00015) | −0.00015 (0.00038) |

**Reading.** On placed `*PROT` legs the book's level is too low for kept legs (they hit 93% at a 93.8c ask), and still too high for vetoed legs (78% against `pwf` around 0.88). The gains and losses cancel. The book carries ranking information only. This agrees with CLA-184's "min(model, mid)" result and with CLA-659 E1. **Do not feed `pwf` into `best_p`, `rank_p` or any ticket probability.**

### 5.2 Calibration buckets, 90c+ (hit − reference, in pp)

The veto (90–96c only) uses the walk-forward `pwf`.

| Population | Ask bin | All: n, hit, gap | Kept: n, hit, gap | Vetoed: n, hit, gap |
|---|---|---|---|---|
| Placed `*PROT` YES | 90–93c | 127, 85.0%, −6.0 | 79, 88.6%, −2.5 | 48, 79.2%, −11.8 |
| Placed `*PROT` YES | 93–96c | 111, 84.7%, **−9.1** | 79, 92.4%, **−1.5** | 32, 65.6%, **−28.1** |
| Placed `*PROT` YES | 96c+ | 71, 100%, +2.4 | 71, 100%, +2.4 | 0 (25 would fire; 25 of 25 hit) |
| Placed NO and standard YES | 90–93c | 135, 92.6%, +1.4 | 104, 92.3%, +1.2 | 31, 93.5%, +2.3 |
| Placed NO and standard YES | 93–96c | 96, 90.6%, −3.1 | 77, 92.2%, −1.6 | 19, 84.2%, −9.3 |
| Placed NO and standard YES | 96c+ | 84, 95.2%, −2.2 | 84, 95.2%, −2.2 | 0 |
| Tracked tight (reference = mid) | 90–93c | 491, 91.2%, +1.1 | 423, 93.6%, +3.5 | 68, 76.5%, −13.3 |
| Tracked tight (reference = mid) | 93–96c | 421, 92.4%, −0.6 | 390, 93.1%, +0.1 | 31, 83.9%, −8.6 |
| Tracked tight (reference = mid) | 96c+ | 251, 94.4%, −1.5 | 251, 94.4%, −1.5 | 0 (10 would fire; 10 of 10 hit) |

**Effect on calibration of `*PROT` floors.** In-sample, filtering 90–96c `*PROT` YES legs through the veto moves their miscalibration from −7.4 pp (238 legs, 84.9% against 92.3c) to −2.0 pp (158 legs, 90.5% against 92.5c). This table dedups after the 90c+ filter, so 2 legs placed at several asks land in a different band than in section 3 (238 against 240 legs). The CLA-296 result that `*PROT` under 96c runs about −6 pp is largely the vetoed subset. A 96c+ cap on the veto is right: the book would have cut 35 legs that all hit.

### 5.3 Game-block bootstrap (2,000 resamples of games; Park–Miller generator, seed 12345)

| Population at 90–96c | Games | Median gap | 95% CI | Share of draws ≥ 0 |
|---|---:|---:|---|---:|
| Placed `*PROT` YES | 33 | −16.6 | −27.4 to −6.3 | 0.0000 |
| Placed `*PROT` YES without points | 33 | −19.0 | −30.9 to −6.5 | 0.0025 |
| Placed NO and standard YES | 35 | −2.2 | −12.9 to +5.4 | 0.306 |
| Tracked tight non-`*PROT` | 41 | −14.6 | −23.5 to −5.9 | 0.0000 |

---

## 6. W5 to W7: tickets, tail totals, NHL, Dabble

### 6.1 W5: ticket attribution with walk-forward labels (`CLA-177_scripts/tl.jsonl`, Dec 21–25, settlement style; cash-outs not modelled)

| Item | Value |
|---|---:|
| Settled tickets | 72 |
| Tickets carrying a vetoed placed `*PROT` leg (90–96c) | 28, $42.48 staked, **0 won** |
| Tickets without one | 44, 4 won |
| Vetoed ticket-legs (legs repeat across waves) | 160, of which 46 missed |
| Tickets lost only by vetoed legs | **0** |
| Tickets lost to exactly one miss, which was not a vetoed leg | 6 |

The veto alone rescues no ticket in this window. The 0 of 28 against 4 of 44 contrast has a one-sided Fisher p of about 0.13 (C(44,4)/C(72,4)), which is weak. Ticket-level value comes from compounding leg accuracy, not from rescues. Replacing one vetoed `*PROT` leg with a kept leg at the same ask multiplies ticket hit probability by 0.906 / 0.738 ≈ 1.23 under the walk-forward rates. This is arithmetic, not a measured rescue.

### 6.2 W6: H-659-2 tail-total veto, NCAAB (`CLA-643_scripts/nc643.jsonl`)

**Model.** Walk-forward by date, I fit `P(total ≥ k) = 1 − Φ((k − 0.5 − (open_total + m_D)) / s_D)`. Here `m_D` and `s_D` are the mean and SD of `final − DK open` over games before date D (at least 60 games). Testing starts Dec 6, so 16 dates and 5,675 legs; the last fit is m 0.36, s 16.7. Tight legs only: H width ≤ 5c, H quote at least 1 h before tip. The veto is `p_book ≤ mid_H − 0.03`.

| H mid band | Vetoed: n, hit, mid, book | Kept: n, hit, mid, book | Difference | z |
|---|---|---|---:|---:|
| 85–90c | 212, 88.2%, 87.1, 82.1 | 790, 86.5%, 87.6, 88.7 | +1.8 | +0.60 |
| 90–96c | 217, 93.1%, 92.7, 88.4 | 1,179, 92.2%, 92.2, 91.9 | +0.9 | +0.41 |
| 96c+ | 19, 100%, 96.7, 92.8 | 201, 97.5%, 97.1, 97.0 | +2.5 | n/a |

At 90c+ (1,616 legs, 491 games), Brier mid is 0.06378, book 0.06414, and min(mid, book) 0.06424 (Δ +0.00045, SE 0.00032). **H-659-2 is closed for NCAAB:** the tail-total mid already absorbs the opening total, as CLA-643 found for book moves. NCAAB is off live Kalshi tickets anyway. NBA, NFL, NHL and MLB tail totals stay untested; no as-of open total per leg is extracted for them.

### 6.3 W7: H-659-4 NHL points props (`CLA-566_scripts/nhl_book_legs.jsonl`)

Of 347 tight as-of legs, 346 are NO. The test is walk-forward: a logistic NO shift fitted on earlier dates (+0.705 for Dec 21, +0.561 for Dec 26), scored on 216 test legs.

| Slice | Result |
|---|---|
| 90–96c, veto `pwf ≤ ask − 0.03` | **0 legs vetoed**; kept 52 of 54 |
| 90c+ | 60 legs, hit 96.7%, mid 91.9; Brier mid 0.03385, book 0.03112 |
| All bands | 216 legs; Brier mid 0.12528, book 0.12908 |

The veto cannot fire: after calibration the NHL book sits above the NHL points NO mid, which is the known NHL points-NO underpricing (CLA-566). **H-659-4 is closed as inert.** I make no claim from the 90c+ Brier edge; it rests on 60 legs and 2 dates, and the NHL-NO lead belongs to other briefs.

### 6.4 Dabble 16-leg slips (arithmetic only)

There are no graded Dabble legs with an as-of book for Dec 16–26. If a 16-leg slip holds k NBA prop legs at 90–96c that the veto would fire on, swapping each for a kept leg multiplies the slip's hit probability by about 0.936 / 0.829 ≈ 1.13 per swap (union NO-ceiling rates). For a `*PROT`-style floor the factor is 0.906 / 0.738 ≈ 1.23. The slip must stay exactly 16 legs, so a swap replaces a leg and never drops one. These factors are in-sample, and the placed-NO null (section 4) argues for the lower factor or none at all.

---

## 7. Verdict

| Item | Verdict | Reason |
|---|---|---|
| VT-659-1 as pre-registered (`*PROT` YES **and** NO, frozen parameters) | **Reject as specified; replace with VT-684-1 and VT-684-2** | The NO arm is null on placed legs (z −0.29). The frozen parameters are superseded by the expanding refit |
| **VT-684-1**: `*PROT` YES, 90–96c, walk-forward `pwf ≤ ask − 0.03` | **Keep as shadow; not promoted** | In sample: −16.9 pp, z −2.78, bootstrap CI excludes 0. It fails criterion 1 (80 of 120 vetoed legs needed) and criterion 2 (t ≤ −3.0). The Dec 26 forward slate alone gives −9.3 pp |
| **VT-684-2**: NO ceilings and standard YES, 90–96c (Dabble screening only) | **Keep as shadow, lower priority** | Tracked z −2.4 and −2.1, but placed z −0.29 and −0.13 |
| Book as a probability (min, blend or replace) | **Reject** | Brier is null or worse in every population |
| H-659-2 tail-total veto, NCAAB | **Reject and close** | z +0.41 at 90–96c on 1,396 legs |
| H-659-4 NHL props | **Close as inert** | 0 fires |
| Swisstony boost, 50–70c band, steam boost | Stay closed | CLA-195, CLA-566, CLA-659 |

Promotion criteria from CLA-659 section 8.1, checked on in-sample data with walk-forward parameters for VT-684-1:

| # | Criterion | In-sample value | Pass? |
|---|---|---|---|
| 1 | ≥ 120 vetoed legs, ≥ 25 games, ≥ 5 slates | 80 legs, 29 games, 5 slates | No |
| 2 | Difference ≤ −6 pp, game-clustered t ≤ −3.0 | −16.9 pp, z −2.78 | No (t) |
| 3 | Vetoed hit − ask ≤ −5 pp | 73.8 − 92.1 = −18.3 | Yes |
| 4 | Same sign on ≥ 70% of slates with ≥ 5 vetoed legs | 3 of 3 | Yes |
| 5 | Kept legs within ±2 pp of the ask | 90.6 − 92.5 = −1.9 | Yes, barely |
| 6 | Switching players does not lower ticket hit rate | 0 rescues, 0 harms measurable | Not testable on this window |
| 7 | Blaine reviewed and said yes | — | No |
| Kill | Difference > −2 pp after 60 vetoed legs | −16.9 | Not triggered |

---

## 8. Implementable spec (shadow only)

### 8.1 VT-684-1 rule

```
inputs per leg: sport, fam in {points, rebounds, assists, threes}, side, is_prot, ask, rung N,
                open main line (n0, p0 = power-devigged P(X >= n0)), book_main_ts, decision time now
params: P = params_for(date)   # expanding refit (section 3); until Dec 27+ results are unsealed,
                               # P is the frozen v2 row: r = {points 8, rebounds 32, assists 512, threes 512},
                               # c_yes = -0.1755, c_no = +0.1240 (fit through Dec 26)
eligible = sport == "NBA" and is_prot and side == "yes" and 0.90 <= ask < 0.96 and book_main_ts <= now
mu   = bisect(mu: NBsf(n0; mu, r_fam) == p0, lo 0.001, hi 3*n0 + 30, 44 steps)
praw = NBsf(N; mu, r_fam)                          # P(X >= N)
pwf  = sigmoid(logit(clip(praw, 1e-6, 1 - 1e-6)) + c_yes)
veto = eligible and pwf <= ask - 0.03
action (shadow): log only. If promoted later: switch to a different player at the same or a higher
                 ask band (96c+ allowed), never a tighter rung of the same player; keep Protected Picks on.
```

`NBsf(n; mu, r)` is `1 − Σ_{k<n} pmf(k)`, with `p = r/(r+mu)`, `pmf(0) = p^r` and `pmf(k+1) = pmf(k)·(k+r)/(k+1)·(1−p)`. This is the same code as `cla659_tt_live_gate.py`; only the parameter source and the scope change.

### 8.2 Refit job (nightly, research lane only)

```
for D in new decision dates (only once results before D are unsealed):
    T = tracked tight NBA prop legs, width <= 0.05, graded, as-of open line, d < D
    if per-family count < 300: reuse the previous params
    r_f = argmin_{r in G} Brier(T_f, p_raw(r))
    c_s = Newton logistic offset on T_s (12 steps)
    write params_D to research/.../vt684_params.jsonl {D, ntrain, nfam, r, sh, fitted_at}
```

### 8.3 Shadow output schema `cla684.vt_wf_leg.v1`

This extends `cla659.tt_live_leg.v1` (CLA-659 section 7). One row per candidate leg per evaluation.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla684.vt_wf_leg.v1` |
| `ticker`, `side`, `sport`, `fam`, `rung_n` | str/int | Leg identity |
| `arm` | str | `PROT_YES` (VT-684-1), `NO_CEIL` or `STD_YES` (VT-684-2), `OUT_OF_SCOPE` |
| `evaluated_at` | float | Epoch seconds (the gate's `now`) |
| `ask`, `bid`, `mid`, `width` | num | Quote at evaluation; `mid` is null if there is no bid |
| `book_n0`, `book_p0`, `book_main_ts` | num | Open main line; the stamp must be ≤ `evaluated_at` |
| `params_date`, `r_fam`, `c_side` | str/num | Parameter row used; `params_date` < leg date |
| `p_raw`, `pwf`, `pfrozen` | num | Raw NB, walk-forward calibrated, and CLA-659 frozen `pinv` (logged for comparison) |
| `book_gap` | num | `pwf − ask` |
| `veto_wf`, `veto_frozen` | bool | Veto under each parameter set |
| `veto_cap_96` | bool | True when ask ≥ 0.96 (never vetoed; logged so the 96c+ result can be re-checked) |
| `substitute_ticker`, `substitute_ask` | str/num or null | First kept candidate on the same slate from a different player at ask ≥ this ask − 0.01, or 96c+; null when none exists (the Dec 22 case) |
| `leg_p_of_record` | num | Mid, or ask if there is no bid. **Never `pwf`** |
| `missing` | list[str] | Absent inputs; any missing input means NOT_EVALUATED, never PASS |
| `result` | int or null | Filled only after the slate is unsealed |

### 8.4 Promotion criteria for VT-684-1 (replaces CLA-659 section 8.1 for this arm)

All must hold on forward rows (Dec 27+, scored only after Blaine unseals them):
1. At least 120 vetoed legs across at least 25 games and 5 slates. At the in-sample rate of about 16 vetoed legs per slate, that is roughly 8 slates.
2. Vetoed minus kept ≤ −6 pp, with game-clustered t ≤ −3.0 **and** a game-bootstrap 97.5th percentile below 0.
3. Vetoed hit − ask ≤ −5 pp; kept hit within ±2 pp of the ask.
4. The same sign on at least 70% of slates with 5 or more vetoed legs.
5. `veto_wf` and `veto_frozen` agree in sign. If only one passes, report both and do not promote.
6. Substitute supply: on at least 80% of slates, every vetoed leg has a `substitute_ticker`. A ticket replay with substitutes must not lower the ticket hit rate.
7. Blaine reviews and says yes.

Kill early if, after 60 forward vetoed legs, the difference is above −2 pp.

VT-684-2 (Dabble screening) needs the same criteria computed on **placed or Dabble-submitted** legs, not tracked legs. Tracked-only support is what failed in section 4.

---

## 9. Multiple-testing ledger (proposed; not appended to any shared ledger by this worker)

This brief took 31 looks:
- NCAAB tail-total bands 3, plus NCAAB Brier 1.
- Walk-forward refit splits: 90c+ 1, 90–96c 1.
- Populations: 5.
- Brier: 3 populations × 3 variants = 9.
- Calibration table 1, family split 1, 96c+ check 1.
- Bootstraps 4, ticket replay 1.
- NHL veto 1, NHL Brier 1, overlap split 1.

The cumulative count with CLA-659's 24 is 55.

For VT-684-1 (placed `*PROT`, 90–96c, walk-forward), the clustered-z p is about 0.0054. Holm across 31 looks gives about 0.17, so **it does not survive family-wise correction on the z test**. The bootstrap gives p below 0.001 (0 of 2,000 draws at or above 0, two-sided), which survives at about 0.03. The two methods disagree. I take the conservative one, and that agrees with the rule failing promotion criterion 2. This pass used no holdout: every input predates Dec 27, and the Dec 26 forward day had already been viewed by CLA-285 and CLA-659.

---

## 10. Limits

- NBA props only for the main result, over 5 graded dates and 33 games. The placed `*PROT` sample (309 unique legs) is small, and vetoed legs cluster in about 29 games.
- Placed legs carry no bid, so placed calibration is measured against the ask. Tracked legs show the ask about 1 pp above the mid at 90c+.
- The refit used tracked legs that partly overlap placed legs (the placed-and-tracked row in section 4). The labels do not leak, because training is strictly `d < D`, but it is the same market universe.
- One open poll per game, about 12 h before tip. A T−3 h poll might be absorbed by Kalshi more fully. That has to be measured forward.
- The NCAAB open-total timestamp was not checked; it is assumed to precede the H quote.
- The Dabble and ticket factors are arithmetic, not measured outcomes.
- I did not re-read `prewarm_pool.py` or `fast_parlay_placer.py` in this pass. CLA-659 section 6 describes their state at 06:45 PT, Dec 28.

---

## 11. Files (`research/claude_architect/reports/CLA-684_scripts/`)

| File | Content |
|---|---|
| `w1_pr.jsonl` | 8,307 legs from CLA-659 `e1_legs_asof.jsonl` with the raw NB rung probability for each r in the grid (`pr`), plus game key `g` |
| `w1_params.json` | Expanding-window parameters per test date (section 3) |
| `w1_wf.jsonl` | Test-date legs (Dec 21–26) with walk-forward `pwf` and frozen `pinv0` |
| `w5_ncaab_tail.jsonl` | 5,675 NCAAB tail-total legs with walk-forward DK-open normal `pbk` |
| `README.md` | The inline jq programs, in run order, with check values |
