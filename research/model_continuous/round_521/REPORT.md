# Round 521 report — zero-refit real-ask shadow validation of `engine/shadow_fixes.py` on the new Dec 23, 2026 PT forward-tracker settled slice (exposed, no replication of the prior wins)

**Date:** 2026-12-24 PT
**Work item:** Priority queue (a) top item — prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py` (2026-12-22 PT HARD RULE; fresh post-Dec-22 settled slice with 0 overlap).
**Status:** PARTIAL — 2,116 newly scored exposed real-Kalshi post-Dec-18 leg comparisons, **0 promotions**.

## Strongest counterargument to this result (lead)

This is an **exposed** diagnostic, not held-out OOS: all 2,116 legs settled on one PT date (2026-12-23) **before** this preregistration was written on 2026-12-24 PT, and the rules were frozen by MR-60 on Dec 3–18 data. It is also **one date and 24 game clusters** (NBA 15 games, NCAAB 9 games), so every interval is wide, date-cluster CIs are degenerate (null), and the NCAAB slice (236 legs; 170 at `p>=0.80`, 110 at `p>=0.90`) is tiny. The quotes are recorded forward-tracker asks with fee proxies, not fills, and tracker floor/gap filters pre-select the legs. ROI is **negative** on the kept strategies for every fix on this slice. So the negative/unstable pattern here does not prove the fixes fail in general; it proves that **none of the prior shadow "wins" is stable enough to promote**: GH-010 NCAAB `p>=0.80` CI now spans zero by a wide margin (−0.004524 [−0.019073, +0.006580]), GH-010 `p>=0.90` flipped to slightly worse (+0.000438 [−0.007699, +0.006314]), FBQ-188 pooled 80–99% CI spans zero (−0.000557 [−0.002467, +0.001000]), the FBQ-191 veto **flipped sign** (kept-minus-vetoed ROI gap **−7.04 pp** vs +0.25 pp in round 510 and +3.57 pp in MR-60), FBQ-029 NBA harm persisted (+0.001478 [−0.000085, +0.002788]), GH-008 gated **0 legs** (still unvalidated), and FBQ-197 was flat/negative. Confidence is **high** in the counts and arithmetic (verified 9/9 checks PASS) and **low** in any general claim about the fixes from a single date.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED/locked; CURRENT 15 BLOCKED; CURRENT 19 DONE; P2 DONE for paper replay, BLOCKED for production enable). The December 18 reliability refresh already exists (round 503); the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

Chosen work is the top item of the 2026-12-22 PT HARD RULE priority queue: **prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`**, on the genuinely new post-Dec-22 settled slice (tip PT date **2026-12-23**). This obeys the same-day FORBIDDEN rule: **0 overlap** with MR-60's Dec 3–18 panel (`research/model_researcher/shadow_fixes_real_ask_2026-12-22.json`, `n=20,665`) and **0 overlap** with round 510's Dec 19/21/22 panel (`n=5,239`) by tip-date disjointness, and 1 newly settled PT date with 2,116 new legs.

Method: exact copy of round 510's `score_shadow_post_dec18.py` (itself an exact copy of `scripts/score_shadow_fixes_real_ask.py`, MR-60) with the date filter changed from `date >= 2026-12-19` to `date == 2026-12-23`; zero refit on Dec 2026; same frozen GH-008 gate fit on `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26); same metrics and 2,000-draw game-cluster bootstrap (seed 20261222). `scripts/score_shadow_fixes_real_ask.py` and `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`) were not modified.

Cohort: **2,116 deduped pre-tip settled ticker-sides** on 2026-12-23 PT — NBA 1,880, NCAAB 236; **24 distinct games** (NBA 15, NCAAB 9); NHL 0, NFL 0. Markets: NBA rebounds 544, points 490, threes 478, assists 368; NCAAB total 123, spread 109, moneyline 4. Result rows 30,434; log lines 206,751; 0 bad lines skipped. 3 looks registered under sample `shadow_fixes_post_dec23_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 521) after the capacity check (`existing 0, planned 3`).

## Results (exposed, real Kalshi quotes vs settlement; round 510 / MR-60 shown for comparison)

All numbers below are round-521 metrics (verified by `verify_round521.py`, 9/9 checks PASS); round 510 and MR-60 comparison values are from `research/model_continuous/round_510/REPORT.md` and `research/model_researcher/shadow_fixes_real_ask_2026-12-22.json`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals; date-cluster CIs are null (1 date).

**GH-010 (NCAAB zero-refit prior-fit calibration transfer) — direction on `p>=0.80` but CI spans zero; `p>=0.90` flips worse:**
- `p>=0.80`: n=**170** legs / 9 games / 1 date; hit 89.41% vs mean ask 88.12%; mean model p 0.9201, shadow p 0.8704; **dBrier −0.004524 [−0.019073, +0.006580]**, dLL −0.009867; ROI ceil **+0.06% [−9.82%, +7.99%]** (continuous +0.74%). Round 510: n=2,663, dBrier −0.002322 [−0.005301, +0.000475], ROI ceil −1.96%. MR-60: n=7,265, dBrier −0.003201 [−0.005132, −0.001453].
- `p>=0.90`: n=**110** / 9 games; hit 95.45% vs ask 92.55%; mean model p 0.9587, shadow p 0.9166; **dBrier +0.000438 [−0.007699, +0.006314]** (worse), dLL +0.009186; ROI ceil **+1.92% [−4.43%, +7.10%]**. Round 510: n=1,556, dBrier −0.002415 [−0.004780, −0.000112], ROI ceil −2.86%.
- All NCAAB: n=236; hit 83.47% vs ask 82.69%; dBrier −0.008491 [−0.025053, +0.006821]; ROI ceil −0.70%.
- Verdict: the shadow calibration improvement does **not** replicate cleanly; `p>=0.90` is now slightly worse, both CIs span zero widely, and ROI is within noise.

**FBQ-188 / FBQ-202 (prior-fit transfer, 80–99% legs) — CI spans zero; negative ROI persists:**
- Pooled: n=**1,207** / 24 games / 1 date; hit 87.16% vs ask 89.18%; mean model p 0.8816, shadow p 0.8582; **dBrier −0.000557 [−0.002467, +0.001000]**, dLL −0.001926; ROI ceil **−3.51% [−6.49%, −0.86%]** (continuous −2.97%). Round 510: n=3,458, dBrier −0.001587 [−0.003432, +0.000205], ROI ceil −1.99%. MR-60: n=13,196, dBrier −0.001356 [−0.002256, −0.000542].
- By sport: NBA n=1,054 / 15 games dBrier −0.000076 [−0.001386, +0.001089], ROI ceil −3.99% [−7.09%, −1.43%]; NCAAB n=153 / 9 games dBrier −0.003868 [−0.015542, +0.005300], ROI ceil −0.06% [−10.83%, +8.97%]; NHL n=0.
- Verdict: tiny direction on NCAAB, effectively zero on NBA; both CIs cross zero; kept strategy loses to ask after fee.

**GH-008 (Venn-Abers conformal gate, NBA ast/reb) — still unvalidated (0 gated legs):**
- `p>=0.95`: n=**0**.
- `p>=0.90`–`0.95` (ast+reb pooled): n=**190** / 15 games; hit 92.11% vs ask 94.21%; **dBrier −0.000088 [−0.001496, +0.001238]**; ROI ceil −3.26% [−6.41%, −0.26%]; **gated ceil n=0, gated cont n=0**.
- Overall ast+reb: n=912 / 15 games; hit 82.57% vs ask 84.61%; dBrier −0.000427 [−0.002665, +0.001861]; ROI ceil −3.98% [−7.46%, −1.04%].
- By stat (descriptive, not registered looks): tpm overall n=478 dBrier **−0.002474 [−0.004515, −0.000887]** (shadow p better than model on threes overall; ROI −2.60%), ast overall −0.001770 [−0.004491, +0.000818], reb overall +0.000481 [−0.002265, +0.003913], pts overall +0.001251 [−0.002320, +0.004481]; 0.90–0.95 bands ast +0.001026, reb −0.000990, pts +0.000033, tpm +0.000921 — all CIs cross 0.
- Verdict: GH-008 gates **zero** legs again on a 2,116-leg slice; the conformal gate remains unvalidated.

**FBQ-191 (+5pp inverse adverse-selection veto) — veto flips to harmful:**
- Pooled: 283 vetoed (13.37%). Kept n=1,833 / 24 games: hit 83.36% vs ask 86.02%, ROI ceil **−4.57% [−7.47%, −2.06%]**. Vetoed n=283: hit 73.14% vs ask 69.51%, ROI ceil **+2.48% [−7.60%, +12.94%]**. Kept-minus-vetoed ROI gap = **−7.04 pp** (round 510 +0.25 pp; MR-60 +3.57 pp).
- By sport: NCAAB kept n=145 ROI −2.98% [−10.20%, +3.33%] vs vetoed n=91 +4.17% [−24.19%, +26.21%] (gap −7.15 pp); NBA kept n=1,688 ROI −4.72% [−7.63%, −2.18%] vs vetoed n=192 +1.70% [−7.46%, +10.88%] (gap −6.42 pp).
- Verdict: the veto did **not** help on this slice; on both sports the vetoed legs returned better ROI than the kept legs (wide intervals). The MR-60 veto "win" is not replicated.

**FBQ-029 (static per-sport shadow calibration) — NBA harm persists:**
- NBA: n=1,880; dBrier **+0.001478 [−0.000085, +0.002788]** (worse; CI almost excludes 0), ROI ceil −4.16% [−7.30%, −1.44%].
- NCAAB: n=236; dBrier −0.001531 [−0.014135, +0.010049], ROI ceil −0.70% [−13.42%, +10.15%].
- Verdict: same direction as MR-60 and round 510 — static calibration hurts NBA.

**FBQ-048 (date-latent copula vs independence, NBA `model_p>=0.90` pseudo-tickets) — 1 date only:**
- K=5: n=40 pseudo-tickets / 1 date / 15 games; realized hit 0.85 vs mean p_ind 0.73998 vs copula 0.74431; dBrier cop−ind **−0.000609**, dLL −0.001929.
- K=10: n=40; realized hit 0.65 vs p_ind 0.54493 vs copula 0.55909; dBrier **−0.002789**, dLL −0.005699.
- Verdict: descriptive only (40 draws, one date); copula still depends on calibrated marginals.

**FBQ-190 (NBA same-player pts+tpm main-line OO/UU) — small positive empirical lift, 1 date:**
- OO: n=110 pairs / 15 games; empirical joint hit 71.82% vs ind ask product 63.14% (lift 1.1374); mean p_fbq190 0.76082; brier ind 0.209716 vs fbq190 0.203163.
- UU: n=161 pairs / 15 games; empirical joint hit 68.32% vs 61.47% (lift 1.1114); mean p_fbq190 0.74056; brier ind 0.210480 vs fbq190 0.208767.
- Verdict: descriptive only; no promotion; 0 NFL rows (blocker unchanged).

**FBQ-197 (Venn-Abers width q80 fallback, dispersion absent) — flat/negative:**
- Kept n=843 / 15 games: ROI ceil −3.71% [−7.69%, −0.49%], dBrier +0.001592 [−0.001017, +0.003672] (worse). Abstained n=211: ROI ceil −5.10%, dBrier −0.000972 [−0.003722, +0.001643].

**Blocked items unchanged:** FBQ-092/106/107/112/128/134/159/196 remain non-joinable (missing prior-5 TOI/rest covariates, NPMLE meta-label features, starter-PF history, NFL player props, live in-game states).

## What this means

- No new factor coefficient fitted; **exposed_n = 2,116** on the new slice (0 overlap with MR-60 / round 510), **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, 0 clock snapshots, 0 timed live-ask comparisons, **0 promotions**.
- None of the shadow fixes is shown to be a stable real-ask edge. The only prior "wins" that survived MR-60 (GH-010 calibration, FBQ-188 prior-fit transfer) now have CIs that span zero on two consecutive fresh slices, and the FBQ-191 veto flips from helpful to harmful here. GH-008 still gates 0 legs; FBQ-029 harm replicates; FBQ-197 is flat/negative; FBQ-048/190 are single-date descriptive.
- **Nothing was promoted; production, blends, floors and models are unchanged.** `engine/shadow_fixes.py` and the scoring script under `scripts/` were not edited.

## What to do next

1. Do **not** rescore the Dec 19–23 cohorts. The next useful shadow-validation increment should wait for a **multi-date post-Dec-23 week** (5–7+ PT dates with NBA/NHL prop games and at least several NHL/NFL rows) so game- and date-cluster CIs have power; treat a consistent direction across 3+ independent weekly increments as the bar before any shadow fix goes near production.
2. Keep FBQ-091/191's veto and all shadow fixes in paper mode; do not adopt any on the strength of MR-60. FBQ-092/159/196/197 stay blocked until the forward logger records prior-5 TOI/rest covariates, NFL props and cross-book dispersion.
3. If fresh real-Kalshi prop data is thin on a future date, the primary Dec 16 standing order still allows a full-season multi-season walk-forward factor test on the `fs_nhl_*` panel (remaining untested team traits: `opp_pdo10`, `opp_pull_secs`, `opp_en_ga`), but rounds 511–520 produced nine consecutive no-edge results there, so fresh real-Kalshi asks remain the better target.

Files: [PREREG.md](PREREG.md), [score_round521.py](score_round521.py), [shadow_fixes_post_dec23_result.json](shadow_fixes_post_dec23_result.json), [verify_round521.py](verify_round521.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `shadow_fixes_post_dec23_2026` (3 looks, round 521).

VERDICT_SUMMARY: PARTIAL with 2,116 newly scored exposed real-Kalshi post-Dec-18, 2026 PT forward-tracker leg comparisons (Dec 23 PT only; 24 games; NBA 1,880, NCAAB 236, NHL 0, NFL 0; 0 overlap with MR-60's Dec 3–18 panel and round 510's Dec 19–22 panel) in the frozen zero-refit `engine/shadow_fixes.py` check: GH-010 NCAAB p>=0.80 dBrier −0.004524 [−0.019073, +0.006580] (n=170/9 games; ROI ceil +0.06%) and p>=0.90 +0.000438 [−0.007699, +0.006314] (n=110; flipped worse), FBQ-188/202 pooled 80–99% dBrier −0.000557 [−0.002467, +0.001000] (n=1,207/24 games; ROI ceil −3.51% [−6.49%, −0.86%]), GH-008 ast/reb 0.90–0.95 dBrier −0.000088 [−0.001496, +0.001238] with 0 gated legs (p>=0.95 n=0), FBQ-191 veto kept ROI −4.57% vs vetoed +2.48% (gap −7.04 pp, flipped from round 510 +0.25 pp), FBQ-029 NBA harm +0.001478 [−0.000085, +0.002788], FBQ-197 flat/negative, FBQ-048/190 single-date descriptive only; 3 looks registered, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
