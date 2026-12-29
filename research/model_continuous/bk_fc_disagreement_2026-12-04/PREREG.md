# PREREG: IDEA-251 — is (BK − FC) disagreement a calibration feature once BK's dispersion is fixed? (written Fri Dec 4 2026 ~7:30 AM PT, before any scoring)
Paper only. Read-only on live code/data (DBs/pickles read-only, no daemons). No promotion, no live-code change. Commit this file BEFORE any scoring script runs.
Source: Ideas Bot IDEA-251 (via Grok Bot) on Strategy Lab Exp 191 Part C (research/strategy_lab/exp191_SUMMARY.txt), built on research/model_continuous/floor_path_rescore_2026-12-04/ (replica of scripts/daily_plan.py list_a; REPORT d9245a3fc).
What I have seen before writing this: only the Exp 191 summary numbers quoted in the task (mid bucket −3.90pp n 1,239; d≥+3 +0.16; BK −5.54 in d≥+3; d median +10.2pp). I have NOT scored any refit, recal arm, or bucket on my own build.

## 0. Counterarguments first (what would make the claim a mirage), and how each is checked
1. **Mechanical selection.** The pool is selected on LIVE ≥ .80 = ½FC + ½BK. Conditional on that, "FC close to BK" means FC is *high*, i.e. both components are high and the pool member is deep in the tail. The mid-bucket gap may just be "overconfidence rises with p" (a level effect), not disagreement. → arm B (Platt-type recal on logit FC, logit BK) already absorbs level; C must beat B, and I add reference arm B0 (Platt on logit LIVE only) and a p-band × d-bucket table.
2. **BK dispersion artifact.** BK is NB size 8 (points); Exp 191 itself found BK −5.54pp overconfident in the d≥+3 bulk. d = BK − FC inherits that: a too-fat BK tail shifts d. → BK is refit first (section 3) and d is recomputed from BK_fixed.
3. **No-book / fallback rows.** If the mid bucket were rows where BK is a stand-in for FC, d≈0 mechanically. In the replica every leg has a book anchor (contracts.pkl market_p; no fallback exists in the replica by construction), so exclusion cannot be done on model_source. Proxies: (a) number of books behind market_p (`books` in contracts.pkl): rerun excluding books ≤ 2; (b) in the live plan rows (Oct 29–Nov 5, with model_source) count how many rows are fallback ("model (no book line)") — those have book_nb=None so d is undefined, not ≈0.
4. **Role players.** Exp 183/underconf_band show points main <10 behaves differently (+2.66pp, control) from 10–20 (−3 to −6pp). → cross-tab by main-line bucket (pts_lt10, pts_10_15, pts_15_20, pts_ge20 = the underconf_band / Exp 183 arm definitions; I could not find a separate "MR-26" definition in the repo and use these; reb/ast/3PM are their own arms).
5. **Multiple looks / small buckets.** Mid bucket n 1,239 over ≤431 games; a CI [−6.0, −1.8] is not far from the edge once Holm and re-fits are counted. → Holm over the C-vs-B family; TOO THIN labels; temporal-stability split.
6. **Replica ≠ live.** Mean-devig anchor, mu from the pickle, no injury flags, no Kalshi asks. Fee-adjusted return cannot be computed on the OOS window (see §7).

## 1. Legs (must reproduce the replica)
Source: data/nba_factors/contracts.pkl (half-line mains, markets player_points/rebounds/assists/threes), alts d = 2..8 below main (alt line ≥ .5), anchor pmain = market_p (cross-book mean de-vig), k = alt_line + .5, y = actual ≥ k. mu from prior-only feats() (replica code, ≥3 prior games; others dropped and counted).
TRAIN = all legs with date ≤ 2025-06-30 (2023-24 + 2024-25). TEST (OOS) = date ≥ 2025-07-01 (2025-10-21..2026-04-12). No TEST outcome is used in any fit.
Reproduction check (reported, not hidden): rebuilt TEST points legs vs /tmp/floor_rescore_points_legs.pkl (FC_shipped, BK_shipped, LIVE_shipped, y equal on the merged keys); LIVE_shipped ≥ .80 pool should be n 14,452, mid |d|<3 n 1,239 gap −3.90pp.

## 2. Constants and arm A
- Clean constants: refit on dates ≤ 2025-06-30 exactly as the replica's LIVE_clean (floor_cal.fit_r for FC r; coef-r grid; KA.fit_dispersion pooled mains for book size). FC = floor_cal.probability(...) (coef-r NB fallback off-floor), BK_clean = Book-NB at the clean size.
- **Arm A = LIVE 50/50 = ½FC + ½BK_clean** (live structure, clean constants). Shipped-constant version (A_shipped = replica LIVE_shipped, BK size 8) is reported for reproduction of the Exp 191 claim only.
- **Pool P (primary, fixed for every arm)** = TEST legs with has_mu and A ≥ .80. Every arm is scored on exactly these legs (paired). Own-selection tables (each arm's own p ≥ .80) are descriptive only.

## 3. BK dispersion fix (done BEFORE d is recomputed)
**BK_fixed (primary)**: NB size refit on TRAIN, keyed by market and (points only) main-line bucket {<10, 10–15, 15–20, ≥20}: choose size from grid {2,3,4,5,6,8,10,12,16,24,32,48,64,128} minimising TRAIN log loss of BK(size) on alt legs with has_mu and BK_clean ≥ .70 (tail-targeted; selection is on a covariate computed without y). Buckets with < 500 qualifying TRAIN legs fall back to the market-pooled size. mu_b is re-solved from (main, pmain) at the new size (same bisection as book_floor_prob). Arm-independent: BK_fixed is used inside B and C and for every d.
**BK_platt (sensitivity)**: Platt (intercept+slope on logit BK_clean, per market) fit on the same TRAIN subset. Reported as a sensitivity of arm C; not the primary.
Diagnostic reported: BK_fixed hit − p on TRAIN and TEST legs with BK_fixed ≥ .80 overall and in the d buckets, to show whether the dispersion artifact is gone. If BK_fixed still has |gap| > 2pp in the d≥+3 bulk on TEST, that is stated and C is labelled "dispersion not fully removed".
d := BK_fixed − FC (probability units; buckets in pp: d ≤ −3, mid −3 < d < +3, d ≥ +3). Raw-d (BK_clean − FC) buckets are also shown for comparability. median_d := median of d over TRAIN legs with A ≥ .80 and has_mu (fixed from TRAIN only).

## 4. Arms (per market; fit on TRAIN legs with has_mu and A ≥ .70, selection on a covariate only; unpenalised logistic regression, lbfgs, features z-scored by TRAIN stats; probabilities clipped to [1e-4, 1−1e-4] before logit)
- **A** LIVE 50/50 (no fit).
- **B0** reference: logit(y) ~ logit(A) (pure level recal).
- **B** logit(y) ~ logit(FC) + logit(BK_fixed).
- **C1 (primary C)** = B + (d − median_d).
- **C2** = C1 + 1[d < +3pp] (the "mid-or-below" indicator).
- **C3** = C2 + |d − median_d|. (Ideas Bot wrote "|d|"; because d>0 almost always, |d| ≈ d is collinear with C1's term, so the centred distance is the non-trivial reading. Stated deviation.)
Nothing else is added after seeing results (no spline, no interaction, no refit on TEST).

## 5. Primary metric and pass rule (points, pool P, fixed now)
- Log loss per leg for A, B0, B, C1–C3 on P. Gain G(C) = LL(B) − LL(C) (positive = C better). Game-clustered bootstrap (cluster = gid, 2000 draws, seed 20261203, fresh generator per comparison so draws are shared), two-sided p = 2·min(share ≤0, share ≥0) with +1 smoothing. Holm over the family {C1, C2, C3 vs B} (m=3).
- **PASS (all three, on C1 vs B):**
  (i) G(C1) 95% CI excludes 0 on the positive side AND Holm p ≤ .05;
  (ii) mid-bucket (d_fixed in (−3,+3)) point gap |mean(y − p_C1)| ≤ 1.0pp, bucket not TOO THIN (n ≥ 200 and ≥ 50 games), CI reported;
  (iii) d ≥ +3 bucket no worse: mean LL gain (B − C1) ≥ 0 and |mean(y − p_C1)| ≤ max(1.0pp, |mean(y − p_B)|).
- Otherwise FAIL (C2/C3 are exploratory reads; they cannot rescue a C1 fail but their gains are reported with Holm p). A "PASS" would only mean "candidate for a sealed forward log", never a live change.
- Also reported (not pass criteria): G(B vs A), G(C vs A), G(B0 vs A); the same G on the whole TEST universe with has_mu (all p) ; per-bucket Brier; hit − p by d bucket for A, B0, B, C1–C3 (n, games, dates, mean p, hit, gap, game-clustered CI); p-band (.80–.85, .85–.90, .90–.95, ≥.95 by A) × d bucket; by month; TRAIN in-sample view of the same bucket gaps.

## 6. Counter-checks (descriptive; frozen models, no refits)
a. books ≤ 2 vs ≥ 3 (contracts `books`): mid-bucket gap of A/B/C1 and G(C1 vs B) on P restricted to books ≥ 3 (the "exclude thin/fallback-like rows" check).
b. Live plan rows Oct 29–Nov 5 (research/plans/plan_*.json list_a_soft): counts by model_source, how many lack book_nb, d distribution for rows with both components. No outcomes → counts only.
c. Main-line cross-tab on P: pts_lt10 / 10_15 / 15_20 / ge20 × d bucket: n, share of mid bucket, gap for A/B/C1, G(C1 vs B). Also the mid bucket with pts_lt10 removed.
d. Time stability: G(C1 vs B) and mid gap for Oct–Dec vs Jan–Apr.
e. TRAIN window: mid-bucket gap of A (in-sample; shows whether the pattern exists outside TEST).

## 7. Asks / fee-adjusted return
Requested: y − ask − 0.07·ask·(1−ask) on legs with min(p, ask) ≥ .80 and ask ≥ .825 "where asks exist". Kalshi ask history in the repo starts 2026-11-06 (data U1 pickle: 2026-11-06..2026-12-03) while the OOS window is 2025-10-21..2026-04-12, and 2026-27 legs lack mu/book anchors in the replica inputs (player_features ends 2026-10-20). So the OOS fee-adjusted return is **not computable**; REPORT says so and gives no substitute number. (If a forward join is found feasible without touching live systems it is reported as a separate labelled descriptive; none is planned.)

## 8. V-251a (secondary, labelled): rebounds and assists (3PM only if pool P n ≥ 300 and ≥ 50 games), identical pipeline per market, own BK_fixed (market-pooled size) and own models. Reported separately; Holm over its own C-vs-B family; no PASS label that can affect the points verdict.

## 9. Reporting
REPORT.md leads with counterarguments; confidence labelled high/moderate/low; scripts, results.json committed. Look ledger: this is look 1 of the d-feature calibration test; no variant is added after results. Commit with `git commit --only <paths>`; never pushed.
