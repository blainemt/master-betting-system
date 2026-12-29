# IDEA-251 — does (BK − FC) disagreement calibrate NBA points alt legs? REPORT (Fri Dec 4 2026, PT)
Paper only; nothing live touched; nothing pushed. PREREG `faf6dcd3a` (before scoring) → frozen scripts `a92577877` (build_legs.py, score.py, build_info.json) → this report. Scoring ~20 s; game-clustered bootstrap 2000 draws, seed 20261203; Holm over {C1,C2,C3 vs B}. Files: PREREG.md, build_legs.py, score.py, results.json, posthoc_composition.py, results_posthoc_composition.json.

## VERDICT: **FAIL** (pre-registered rule). Confidence: high (~90%) that the disagreement term adds nothing once BK's dispersion is fixed; moderate-high (~75%) that the Exp 191 "mid bucket" is a role-player (main < 10) + BK-dispersion artifact rather than a model-optimism signal.
- (i) log-loss gain C1 over B = +0.0001 [−0.0001, +0.0003] (Holm p .81): FAIL. C2 +0.0000 [−0.0002, +0.0002] (Holm .85); C3 +0.0005 [−0.0001, +0.0010] (Holm .27).
- (ii) mid-bucket gap within ±1pp: met by C1 (+0.04pp) — but arm B already has −0.02pp, so this is not the d-term's doing.
- (iii) d ≥ +3 no worse: C1 mean log-loss gain −0.0001 (needs ≥ 0): FAIL on the letter (noise-sized).

## Counterarguments first (what they found)
1. **BK dispersion is the artifact.** BK_clean (size 5.7) is −3.52pp [−4.28, −2.76] on TEST legs with BK ≥ .80; the shipped size-8 BK is −5.5 in the Exp 191 bulk. Refit on ≤ 2025-06-30 by main-line bucket (points: lt10 → size 2, 10–15 → 5, 15–20 → 6, ≥20 → 10; pooled 4): BK_fixed on TEST BK ≥ .80 = −0.05pp [−0.77, +0.62] (TRAIN −0.15). After the fix **median d falls from +10.2 (shipped, replica) / +8.7 (clean) to +2.7pp** — the "usual +10pp" gap was mostly BK overconfidence. (Live plan rows Oct 29–Nov 5: median d = +3.5pp, 294 rows; the replica's +10 is not what live sees.)
2. **Mid bucket = role players.** On the fixed-d pool, 5,849 of the 5,881 mid legs (99.5%) are points main < 10. In Exp 191's shipped mid bucket (n 1,239), 1,028 (83%) are main < 10; main < 10 as a whole is −2.66pp [−3.77, −1.59] under LIVE_shipped. Outside main < 10 the mid bucket is the *opposite* sign (15–20: +5.5pp, n 159). So −3.90 mixes a role-player overconfidence with an underconfident small remainder. d is largely a main-line proxy (median d fixed: lt10 +0.6pp vs 10–20 +11.5/+12.4pp).
3. **Fallback / thin book.** The replica has no fallback rows (every leg has a cross-book market_p), so model_source cannot be used; proxy = number of books. Mid-bucket A gap with books ≥ 3: −1.85pp [−3.17, −0.57] n 5,245 (B +0.18, C1 +0.24); books ≤ 2: A −3.67 [−7.33, −0.46] n 636 (B −1.65, C1 −1.56, CIs include 0). The gap is not driven by thin-book rows (thin rows are 54% mid vs 44% for ≥ 3 books). Live plan rows (counts only): 5 rows "model (no book line)", 33 with no model_source, 38 without book_nb — for those d is undefined, not ≈ 0.
4. **Level effect.** A plain level recal B0 (Platt on logit LIVE) cuts mid −2.05 → −1.39 only; B (FC and BK_fixed fitted separately) gets −0.02, so the useful move is "weight BK_fixed .46 vs FC .14 (z-units)", not a disagreement term.

## Main table (pool = TEST 2025-26 legs with LIVE_clean ≥ .80; n 13,060, 431 games, 143 dates; d = BK_fixed − FC; cells = hit − p in pp [game-clustered 95% CI])
| d bucket | n (games) | hit | A LIVE | B0 level | B (FC, BKfix) | C1 +(d−med) | C2 +1[d<3] | C3 +|d−med| |
|---|---|---|---|---|---|---|---|---|
| ALL | 13,060 (431) | .8922 | +0.18 | −0.19 | −0.21 | −0.25 | −0.25 | −0.28 |
| d ≤ −3 | 830 (239) | .8145 | −6.33 [−9.89, −2.83] | −7.02 | −3.49 [−7.04, −0.02] | −3.39 [−6.93, +0.07] | −3.42 | −1.86 [−5.35, +1.58] |
| mid | 5,881 (425) | .9027 | −2.05 [−3.24, −0.90] | −1.39 | −0.02 [−1.22, +1.12] | +0.04 [−1.15, +1.19] | +0.16 | −0.12 |
| d ≥ +3 | 6,349 (430) | .8926 | +3.10 [+2.02, +4.14] | +1.81 | +0.04 [−1.04, +1.08] | −0.10 [−1.19, +0.94] | −0.21 | −0.22 |
Log loss on pool: A .34149, B0 .33709, B .33421, C1 .33414, C2 .33419, C3 .33375. Gains (LL_a − LL_b, + = b better): A→B **+0.0073 [+0.0043, +0.0102]**, B0→B +0.0029 [+0.0009, +0.0049], B→C1 +0.0001 [−0.0001, +0.0003]. Whole TEST universe (all p): A→B +0.0161 [+0.0116, +0.0205], B→C1 +0.0002 [−0.0000, +0.0004].
Reproduction of the claim (my rebuild of the replica; shipped constants, d = BK_shipped − FC_shipped): pool n 14,452, mid n 1,239 **−3.90pp [−6.05, −1.89]**, d ≥ +3 n 13,116 +0.16, d ≤ −3 n 97 −3.33 — exact match to Exp 191 (components equal the replica pickle to 0.0).
Residual: the d ≤ −3 bucket stays −3.5pp [−7.0, 0.0] under B (n 830, 239 games) and C1 does not move it; only the unregistered-in-spirit C3 shrinks it (−1.86 [−5.35, +1.58], gain not significant). Worth a watch, not a finding.

## Cross-tabs and checks (descriptive, frozen models)
- **Main bucket (pool P):** pts_lt10 n 8,575 (66% of pool): mid A −2.11 [−3.32, −0.95] → B −0.06 → C1 +0.00; G(B→C1) within lt10 +0.0002 [0.0000, 0.0004] (post-hoc, unadjusted, economically nil). 10–15 mid n 18, 15–20 mid n 14 (too thin); excl. lt10 mid n 32.
- **p band × bucket (A):** mid .95+ A −3.62 [−4.67, −2.62] n 2,495 → B −1.50 [−2.56, −0.49] (B over-corrects .90–.95: +1.79). Linear-logit B is not perfect by band.
- **Time:** Oct–Dec A mid −2.85 [−4.76, −1.22], G(B→C1) +0.0003 [+0.0001, +0.0006]; Jan–Apr A mid −1.40 [−2.96, +0.11], G −0.0001 [−0.0004, +0.0001]. Not stable; April mid is +2.1.
- **TRAIN in-sample:** A mid −1.88 [−2.73, −1.06] n 11,285 → B +0.15; d ≤ −3 A −3.27 → B −0.52. The pattern is in A in both windows and B removes it in both.
- **Platt-on-BK alternative (sensitivity):** G(B→C1) +0.0006 [−0.0000, +0.0012], C2 +0.0005 [−0.0002, +0.0012], C3 +0.0006 [−0.0004, +0.0017]. Closest thing to a hint, 1/12 the size of A→B, CI includes 0 — not a pass.
- **Own-selection (each arm's own p ≥ .80, descriptive):** B n 20,122 gap +0.23 [−0.48, +0.91]; C1 n 19,665 +0.29 [−0.42, +0.98] (arms select different legs, so not paired).

## V-251a (secondary, labelled; same pipeline, pool LIVE_clean ≥ .80)
| market | pool n | A mid gap | A d≥+3 | A→B | B→C1 | B→C3 (Holm) | result |
|---|---|---|---|---|---|---|---|
| rebounds | 15,475 | +0.43 [−0.12, +0.93] | +2.90 | +0.0039 [+0.0024, +0.0054] | −0.0000 [−0.0001, +0.0001] | −0.0001 (.11) | FAIL, no mid overconfidence |
| assists | 7,717 | +1.48 [+0.60, +2.34] | +3.62 | +0.0061 [+0.0025, +0.0095] | −0.0002 [−0.0004, 0.0000] | −0.0003 (.20) | FAIL |
| 3PM | 1,706 | +1.97 [+0.29, +3.58] | +0.52 | +0.0019 [−0.0007, +0.0044] | −0.0004 | −0.0010 (.35) | FAIL (pool ≥ 300 met) |
For all three the mid bucket is *under*confident, so the points claim does not generalise; recal B (BK size refit + FC/BK reweight) helps A modestly everywhere.

## Fee-adjusted return — NOT COMPUTABLE
Kalshi ask history in the repo starts 2026-11-06; the OOS window is 2025-10-21..2026-04-12 and the replica inputs (player_features) end 2026-10-20, so no 2025-26 leg has an ask and no 2026-27 leg has mu/book anchor in the replica. I give no substitute number. (The live logger now stores book_nb/model_incumbent/model_source/ts_quote — commit 7e908f350 — so a forward Kalshi-priced test becomes possible after graded nights accrue.)

## Deviations / limits
- "MR-26 arm definitions": not found in the repo; I used the underconf_band / Exp 183 buckets (pts_lt10, 10_15, 15_20, ge20; reb; ast; 3PM).
- C3 uses |d − median_d| rather than raw |d| (|d| ≈ d is collinear with C1; stated in PREREG).
- Replica ≠ live: mean-devig anchor, mu from pickle, no injury/quote-age flags, not Kalshi-priced; LIVE_clean refit constants (floor r points 3, coef r 2, book size 5.7) differ from shipped; BK_fixed sizes are fit on the same ≤2025-06-30 window (few parameters). Pool is selected on A, which is built from FC and BK.
- Post-hoc items (composition, lt10-only gain, Platt-BK variant) are labelled and not part of the pass rule. Look ledger: look 1; no variant added after results.
- Side finding, not promoted: B (BK size refit by main bucket + learned FC/BK weights) beats A by +0.0073 LL on 13,060 pool legs, CI excludes 0, gap by d bucket flat — a candidate for its own pre-registered paper test; it needs a Kalshi-priced check before any live use.

## One-line takeaway
The "mid bucket overconfidence" is mostly role players (main < 10) on a too-narrow book-NB; refit the book dispersion and the model's own FC/BK weights and it vanishes, and a disagreement term adds nothing — so do not build a d feature, and the more useful move is the BK refit/reweight itself (paper-test next).
