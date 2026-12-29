# REPORT MR-37: used-leg fixes (every losing leg is a model failure) — Tue Dec 8 2026 (PT)
PREREG 9985c123a, ADDENDUM_1 849d9321e (arms 3-5, committed before those arms were scored). Game-clustered bootstrap B 2000, seed 20261203, Holm. Paper only. Code commit aa33417fa (Fix 2, below). Nothing pushed.

## Bottom line
- **Fix 1 (big-gap shrink): FAILS. Not promoted.** TOO SHORT (27 treated test legs / 21 games). Confidence it is not worth shipping: high (~85%).
- **Fix 2 (NBA role-points flat cut): PASSES the preregistered OOS bar on the Book-NB construct. PROMOTED narrowly** into `daily_plan` (Book-NB half only, kill switch `NBA_ROLE_PTS_CUT=0`). It does NOT touch the Bet Placer ticket path (see 2.4). Confidence the Book-NB half is ~2.6pp overconfident for role legs at p ≥ .80: high (~90%). Confidence it improves the served daily_plan p: moderate (~65%).
- **Arms 3-5: none pass, all TOO SHORT.** CBB totals show a direction asymmetry worth a sealed Dec 8+ look; NHL 2+ NO .74-.77 and the ask<.60 rule are not supported.
- **Autopsy: 0 of 37 missed NBA legs were scratches** (box-verified); misses are model/price, not availability.

## 1. Fix 1: big-gap shrink (tracker, fit Dec 3-5, test Dec 6-7)
Build reproduced Exp 202 exactly (7,280 graded; 3,320 one-rung non-seed legs / 257 games). USED = cal ≥ .75: n 2,570 (train 1,517, test 1,053 / 69 games). Fit by log loss: g = .05, w = .5.
| Test fold (Dec 6-7) | pooled | NBA | NCAAB | NHL |
|---|---|---|---|---|
| n | 1,053 | 731 (11 games) | 167 (48 games) | 155 (10 games) |
| treated legs (cal−ask ≥ .05) | 27 (21 games) | 0 | 26 | 1 |
| dLL per leg (cal − shrink; + = better) | +0.0017 [−0.0003, +0.0044] | 0 | +0.0109 [−0.0021, +0.0247] | −0.0003 |
| Holm-adjusted p | .196 | 1.0 | .196 | 1.0 |
Treated test legs hit 22.5pp below cal (n 27); untreated +1.3. LODO: 3 of 5 days positive, pooled dLL +0.0002 [−0.0017, +0.0020]; fitted w jumps 0 to .7 across folds (unstable).
Band gaps (hit − p, pp), pooled test, before → after: .75-.80 −0.01 → +0.81; .80-.85 +0.88 → +1.29; .85+ +0.83 → +0.98. Sport before→after: NCAAB .75-.80 −13.9 → −10.7, .80-.85 −10.4 → −7.1, .85+ −1.3 → −0.5 (n 37/33/97); NBA unchanged (+3.8/+2.3/+2.0); NHL unchanged (+0.3/+3.6/−2.0).
p ≥ .80 legs: 855 before (hit .890, p .882); **4 dropped below .80** (hit .50); 851 survive (hit .892): survivors − pre = +0.18pp [−0.04, +0.56]. The ±2pp band criterion holds trivially (post gap +1.08 [−1.31, +3.22]) because almost nothing changed.
Sensitivities: all rungs (treated 119 legs / 37 games): w = .1, dLL +0.0042 [−0.0016, +0.0111], Holm .30, LODO dLL +0.0043 [+0.0002, +0.0091], 4/5 days; model_p-gap definition: dLL +0.0022 [−0.0004, +0.0056], Holm .14. Not a pass on any definition.
**Where the signal is (post hoc, all Dec 3-7, not in any Holm family):** cal − ask ≥ .05 is a CBB phenomenon: NCAAB n 104 / 75 games hit .750 vs cal .867, −11.7pp [−21.0, −3.7]; NBA and NHL have essentially no such legs (their cal is already an ask-anchored blend). NCAAB legs with cal ≥ ask: −8.9 [−14.1, −3.8] vs cal (n 257), but only −2.6 [−8.1, +2.6] vs the ask, so the market price is about right and the CBB cal is simply too high where it exceeds the ask. NCAAB moneyline USED legs: −10.9 [−21.0, −1.1] vs cal (n 67).
**Verdict:** failed (CI includes 0, Holm .196, TOO SHORT, w unstable). Counter: the sign is consistent with the Exp 202 finding and the effect is real-looking in CBB, so a CBB-only rule (cap cal at the ask) deserves the sealed Dec 8+ look; I did not fit it.

## 2. Fix 2: NBA role-player points flat cut
Role = main line < 15. Flat cut δ fit on 2023-25 role points legs at p_tc ≥ .80 (n 62,510 / 1,291 games): **δ = −2.60pp**; LOSO δ −2.5 to −2.7, and the held-out season gap goes −2.4/−2.5/−2.9 → +0.3/+0.2/−0.4.
### 2.1 2026-27 synthetic (Oct 21-Dec 3; NOT blind in aggregate, MR-32 saw −3.54; the cut itself is OOS)
Played-only, role, p_tc ≥ .80: n 9,173 / 256 games. Gap before −3.54 [−4.73, −2.38]. dLL +0.0094 [+0.0047, +0.0144] (Holm-adjusted p .0015), dBrier +0.0012 [+0.0006, +0.0018]. Legs dropped below .80: 754 (hit .764); survivors 8,419 hit .898 vs .887 before (+1.10pp [+0.86, +1.34]); survivors' gap after −0.81 [−1.96, +0.32] (within ±2pp). δ75 variant: same (dLL +0.0093, survivors gap −0.99).
Control: stars ≥ .80 gap +0.20 [−1.55, +1.84] (n 4,883, no cut). Role .75-.80 band gap −3.98 [−6.25, −1.73] (n 1,312, uncut). By month role gap: Oct −7.4, Nov −2.8, Dec −2.8.
**Scratches matter more than the cut:** counting a non-playing role player as a loss (Kalshi's likely settlement, unverified) the gap is −6.77 [−8.27, −5.35] and the cut leaves survivors at −4.1 (dLL +0.026). About 3.6% of role legs ≥ .80 did not play.
### 2.2 Forward tracker NBA points legs, served cal_p (Dec 3-7), role = model-mean < 15 proxy (validated vs book main line on Dec 3 overlap: concordance 94.0%, corr .91, n 249)
YES legs, role, cal ≥ .80: n 30 / 15 games, hit .733 vs .833, gap −9.9 [−25.8, +4.2]; cut dLL +0.014 [−0.010, +0.041] (p .117). model_p: n 25, −8.5 [−25.4, +6.1]. Role .75-.80: +6.1 [−5.9, +15.4] (n 37). Stars ≥ .80: +5.7 [−0.4, +11.2]. TOO SHORT and inconclusive, but same direction as the synthetic test and not already within ±2pp, so the served path is not shown to absorb it.
### 2.3 Does the live blend absorb it?
Cannot be scored at the blend level: daily_plan plans exist only Oct 29-Nov 5 and only 9 NBA points soft floors there are graded. Evidence: the cut was measured on Book-NB; blend = .5·incumbent + .5·Book-NB; the incumbent half is unmeasured (tracker model_p role gap −8.5, n 25). So I cut the Book-NB half only (−1.3pp at blend level): conservative relative to the evidence.
### 2.4 What shipped, and what it does not do
Commit aa33417fa: `engine/book_floor.role_points_cut` and `scripts/daily_plan.py` apply δ = −0.02604 to book_nb for NBA points with anchor line < 15 and book_nb ≥ .80, kill switch `NBA_ROLE_PTS_CUT=0`; row fields `pre_fix_p`, `role_pts_cut`; row `book_nb` stays raw. 3 new tests pass; the same 5 unrelated tests fail before and after (test_book_floor ×2, test_dabble_less_slips ×2, test_gap_m_hooks ×1); the full suite was not completed (too slow here), only the 7 test files that touch daily_plan/book_floor (103 pass).
**It does not change Bet Placer tickets.** Those legs come from `research/live_snipe/<date>_hp/build5.py` with `shrink.adj` multipliers on raw model_p (per-family hit/mean_p); neither uses daily_plan's blend. For the next ticket someone must apply a role-points term in Bet Placer's shrink step; the tracker evidence for that path is TOO SHORT (n 25-30).

## 3. Loss autopsy (placed tickets, Dec 2-4; 67 receipts, 1,856 leg instances, 505 distinct graded legs with p ≥ .75, 98 misses; 361 not yet graded)
**Correction:** my first autopsy pass used the YES ask for NO legs; fixed (side ask) and everything below is the corrected run. Exp 207 reconciles (section 5).
Hit .806 vs mean p .839. By sport: NBA 73.6% (37 missed, −9.0pp), CBB 81.7% (36, −3.8), NHL 85.1% (25, +2.1). By market: NBA rebounds 61.0% (16 missed, −22.3), NBA assists 69.6% (7, −12.2), NBA points 73.7% (10, −8.3), CBB totals 79.3% (23, −7.0), CBB ML 78.6% (3), NBA 3PT 89.5%, NHL points 85.1%, CBB spread 86.1%.
Role (NBA points): role legs 20 (6 missed, 70.0%), stars 18 (4 missed, 77.8%): tiny n.
Model−ask gap bin (model_p − ask): <0: 179 legs hit .872 (+3.3); 0-.04: 172, .797 (−4.5); .04-.08: 107, .720 (−11.8); ≥ .08: 47, .787 (−4.5). **Legs where served p ≥ ask (the model finds them cheap): 189 legs, 62 of the 98 misses, hit .672 vs p .843 (−17.1pp); legs where p < ask: 316, hit .886 (+5.0).** By date this is dominated by Dec 2 (44 legs, hit 29.5%, −56.6pp), Dec 3 −2.2pp, Dec 4 −13.5pp; by sport CBB −15.0, NBA −46.0 (35 legs), NHL −3.0. Post hoc, 3 days, correlated tickets: low confidence, direction only.
Scratches: all 37 missed NBA legs were box-verified as played (0 scratches); NHL (25 misses) cannot be box-mapped (ids not ESPN); 36 CBB team legs n/a.
Share of misses removed vs hits removed (distinct legs; Dec 2-4):
| rule | misses removed | hits removed | removed hit rate |
|---|---|---|---|
| Fix 1 (g .05, w .5) | 4/98 = 4.1% | 9/407 = 2.2% | 69% |
| Fix 2 (role points, −2.6pp) | 0/98 | 0/407 | n/a (only 3 role YES legs; −2.6pp rarely crosses the .75 floor) |
| gap8 model_p − placement ask ≥ .08 | 10.2% | 9.1% | 78.7% |
| post hoc: drop served p ≥ ask | 62/98 = 63% | 127/407 = 31% | 67% |
| NHL 2+ NO .74-.77 | 1/98 | 6/407 | 86% |
| NHL 2+ NO .62-.89 | 23.5% | 28.3% | 83% |
| CBB total overs | 23.5% | 21.6% | 79% |
| ask < .60 | 0/98 | 1/407 | n/a (1 leg) |
Ticket-instance weighted numbers are in results_arms345.json (same picture).

## 4. Arms 3-5 (Results & Grading); all TOO SHORT unless stated
**Arm 3: CBB game-total overs vs unders.** One-rung USED, all days: overs by cal band hit−cal: .75-.80 −0.9 (n 26), .80-.85 −7.0 (24), .85-.90 −9.3 (47), .90+ −0.6 (72); unders +13.0, +7.3, +4.0, −0.5 (n 33/28/50/55). All rungs (n 938 overs / 843 unders, ~200 games each): overs −5.1 [−9.8, −0.7], unders +4.2 [−0.0, +7.9], over minus under −9.2 [−16.2, −3.0]; overs negative on 4 of 5 days (+6.9, −18.5, −6.7, −1.7, −4.0 for Dec 3-7). Overs hit vs ask: −3.6 to −4.7 per band (CIs touch 0). Overs-specific shrink to ask (fit Dec 3-5, w .9): test n 39 legs, dLL +0.0019 [−0.0037, +0.0083], p .28, LODO 1/5 days positive: **FAIL / TOO SHORT** (the Dec 4 −18.5 day is in the fit). Placed overs: 111 legs, hit .793 vs p .863 (23 misses = 23.5% of misses vs 21.6% of hits). Reading: the CBB total cal looks symmetric but results are direction-asymmetric (overs about −5, unders about +4, post hoc); worth a direction-specific sealed look on Dec 8+, not a shrink toward the ask.
**Arm 4: NHL 2+ NO.** Tracker USED (n 525, 38 games) hit − ask by NO-ask band: .70-.74 hit .444 (n 9); **.74-.77 hit .739 vs ask .752, −1.3pp [−23.0, +17.0] (n 23 / 17 games)**; .77-.82 +9.7 [+3.6, +15.8] (n 81); .82-.89 +2.6 [−3.1, +8.1] (n 207); ≥ .89 −4.6 [−10.4, +0.6] (n 205). Placed receipts: .74-.77 7 legs, 1 miss; the Dec 4 .70-.74 band has 4 misses of 6. Exclusion of .74-.77: removes 8.5% of misses vs 3.7% of hits (6/71 vs 17/454), but the band is priced about right, so it is noise-level. Exclusion of the whole .62-.89: 74.6% of misses vs 64.8% of hits, survivors hit .899 vs .865, but the removed set's hit − ask is +1.6 [−3.6, +6.4] (priced right): this just selects higher prices. Shrink: w = 0, dLL −0.0049 [−0.0157, +0.0079], LODO 0/5. **Not supported.** The Dec 4 NHL cluster is not a stable mispriced band on 5 days.
**Arm 5: ask < .60.** Only 7 USED tracker legs (all CBB; 3 hit) and 1 placed leg; the edge-over-ask rule is vacuous (cal ≥ .75 with ask < .60 is automatically a ≥ .15 gap) so it removes 0 legs and "drop all" removes 3/345 misses vs 4/2,225 hits. **TOO SHORT, unscoreable.** CBB moneyline USED legs overall: ask .75-.85 hit .714 vs ask .796 (−8.1 [−28.0, +10.8], n 21), .85+ −9.8 [−21.6, +0.7] (n 33): the ML cal is over-confident, which is the better lead than a price floor.

## 5. Reconciliation with Exp 207
Exp 207: gap8 exclusion drops 18.8% of misses / 7.7% of hits. My corrected receipts, gap8 (model_p − ask ≥ .08) measured at the **tracker's last pre-tip snapshot** gives 18.8% / 8.7% on Dec 3-4 distinct legs (28.1% / 9.0% instance-weighted): same result. Measured at the **placement-time ask** the same flag gives 10.9% / 9.2%, i.e. almost no discrimination. So gap8 as a selection rule is mostly a pre-tip price-drift signal (the market moves away from the model after placement), not something the builder can see at placement. My first autopsy table (47%/65%) was a bug (NO-leg ask), not a conflict.

## 6. Verdicts and next ticket
| item | verdict | confidence |
|---|---|---|
| Fix 1 big-gap shrink | FAILED, TOO SHORT, not promoted | high |
| Fix 2 role-points cut | PASS on Book-NB OOS; shipped in daily_plan only; served-path check TOO SHORT | high (Book-NB), moderate (served) |
| Arm 3 CBB overs shrink | FAILED / TOO SHORT; direction asymmetry flagged | low-moderate |
| Arm 4 NHL 2+ NO band | not supported | moderate |
| Arm 5 ask < .60 | unscoreable (n 7) | n/a |
Promoted: Fix 2 only (daily_plan, kill switch). Nothing in Bet Placer's path changed.
Sealed looks queued (frozen now): Fix 1 w/g on Dec 8+ tip dates; CBB total overs/unders direction gap; CBB cal ≥ ask legs. Run when the tracker grades Dec 8.
How this helps the next ticket win: the misses cluster in legs the model likes more than the market (CBB, esp. overs and moneylines) and in NBA role/rebound legs near .80, not in scratches; skip or cap CBB legs where cal > ask, require ask ≥ model on CBB totals overs, and add the role-points term to Bet Placer's shrink step.
Files: PREREG.md, PREREG_ADDENDUM_1.md, fix1.py, fix2a.py, fix2b.py, autopsy.py, addendum_arms.py, recon207.py, posthoc_bands.py, posthoc_askrule.py, results_*.json. Not committed: autopsy_*.csv.
