# Round 532 report — zero-refit real-ask shadow validation of `engine/shadow_fixes.py` on the new Dec 25, 2026 PT forward-tracker settled slice

**Date:** 2026-12-26 PT
**Work item:** Priority queue (a)/(3) — prospective post-Dec-23 real-ask shadow validation of `engine/shadow_fixes.py` (`GH-008`, `GH-010`, `FBQ-029/048/092/128/159/188/190/191/196/197/202`) on the newly settled **Dec 25, 2026 PT** slice (fresh post-Dec-23 increment; `results.jsonl` updated 02:05 PT Dec 26).
**Status:** PARTIAL — 725 newly scored exposed real-Kalshi leg comparisons on the Dec 25 PT slice, **0 promotions**.

## Strongest counterargument to this result (lead)

This is an **exposed** diagnostic, not held-out OOS: all 725 legs settled on 2026-12-25 PT, **before** this preregistration was written on 2026-12-26 PT, and the rules were frozen by MR-60 on Dec 3–18 data. It is also **one PT date**, **all NBA**, and only **5 game clusters** (Christmas Day slate), so date-cluster CIs are null (1 date), game-cluster CIs are wide, and the NCAAB slice is **0 legs** (GH-010 untestable here). Quotes are recorded forward-tracker `ask` values with fee proxies, not fills, and tracker floor/gap filters pre-select the legs. Overall ROI after fee was **negative** (−3.33%). So this slice proves nothing about whether the shadow fixes work in general; it only adds a third consecutive fresh slice in which the prior apparent wins do not replicate cleanly and the only positive ROI numbers are small with CIs that cross zero.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The 2026-12-26 PT HARD RULE pivots Round 532+ away from narrow NHL skater linear-logit residuals; option (3) — **prospective post-Dec-23 real-ask shadow validation as soon as `results.jsonl` is unblocked** — is now newly scoreable.

`research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) now has **741 settled `26DEC25` ticker rows**; round 531 saw only 3 Dec 25 PT ticker-sides and could not score it. No prior round scored any 2026-12-25 PT leg. Overlap with MR-60's Dec 3–18 panel, round 510's Dec 19/21/22 panel and round 521's Dec 23 panel = **0 by date construction**.

Method: exact copy of round 521's `score_round521.py` (itself an exact copy of `scripts/score_shadow_fixes_real_ask.py`, MR-60) with the date filter changed from `2026-12-23` to `2026-12-25`; zero refit on Dec 2026; same frozen GH-008 gate fit on `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26); same metrics and 2,000-draw game-cluster bootstrap (seed 20261222). `scripts/score_shadow_fixes_real_ask.py` and `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`) were not modified.

Cohort: **725 deduped pre-tip settled ticker-sides** on 2026-12-25 PT — all NBA: player_rebounds 207, player_points 199, player_threes 184, player_assists 135; **5 distinct games**; 1 date; NHL 0, NCAAB 0, NFL 0. Log lines 214,944; results valid yes/no 31,153; 0 bad lines skipped; 0 post-tip rows skipped. 3 looks registered under sample `shadow_fixes_post_dec25_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 532) after capacity check (`existing 0, planned 3`).

## Results (exposed, real Kalshi quotes vs settlement; round 521 / round 510 / MR-60 shown for comparison)

All numbers below are round-532 metrics (verified by `verify_round532.py`, all checks PASS; see [verification.json](verification.json)). CIs are 2,000-draw **game-cluster** bootstrap 95% intervals; date-cluster CIs are null (1 date).

**Overall slice (all 725 NBA legs):**
- hit **81.66%** (0.816552) vs mean ask **83.02%** (0.830179); mean model p **0.794230**, mean FBQ-029 shadow p 0.766823; ROI ceil **−3.33%**, continuous −2.72%; mean PnL ceil −0.02811.

**FBQ-188 / FBQ-202 (prior-fit transfer, 80–99% legs):**
- NBA = pooled (no NCAAB/NHL rows): n=**386** / 5 games / 1 date; hit 91.45% vs mean ask 88.75%; mean model p 0.877953, shadow p 0.855836; brier model 0.080121 vs shadow 0.081605; **dBrier +0.001484 [+0.000260, +0.002664]** — the shadow is **significantly WORSE than the live model** (CI excludes 0, positive = worse); ROI ceil **+1.72% [−1.39%, +4.98%]** (continuous +2.27%).
- Round 521: n=1,207, dBrier −0.000557 [−0.002467, +0.001000], ROI ceil −3.51%. MR-60: n=13,196, dBrier −0.001356 [−0.002256, −0.000542], ROI ceil negative. Round 510: n=3,458, dBrier −0.001587 [−0.003432, +0.000205], ROI ceil −1.96%.
- Verdict: the shadow's Brier improvement does not replicate on this slice; it is worse than the live model on Brier, while ROI after fee is slightly positive but its CI crosses zero.

**GH-010 (NCAAB zero-refit calibration transfer):**
- **0 NCAAB rows** on this all-NBA slice; `p>=0.80`, `p>=0.90` and all untestable. Registered as null effect, n=0.
- Round 521: `p>=0.80` n=170, dBrier −0.004524 [−0.019073, +0.006580]; `p>=0.90` n=110, +0.000438 [−0.007699, +0.006314].

**GH-008 (NBA ast/reb Venn-Abers conformal gate):**
- `p>=0.95`: **0 legs** on ast+reb pooled (0 on every stat).
- `0.90<=p<0.95` ast+reb pooled: n=**65** / 5 games; hit 95.38% vs mean ask 93.63%; **dBrier vs model +0.001491 [−0.000236, +0.002934]** (worse, CI crosses 0); ROI ceil +0.78% [−7.21%, +6.21%]; gated ceil **0 legs**, gated continuous **1 leg**.
- Overall ast+reb pooled: n=**342**; dBrier vs model +0.002474 [−0.000787, +0.005835]; ROI ceil −3.50% [−5.77%, −0.52%]; gated ceil **0**, gated continuous **1**. By stat overall: ast n=135 dBrier −0.001574 [−0.006618, +0.003336]; reb n=207 dBrier **+0.005113 [+0.002048, +0.008647]** (worse, CI excludes 0); pts n=199 +0.001596 [−0.002097, +0.004647]; tpm n=184 +0.001208 [−0.000127, +0.002391].
- Verdict: GH-008 still gates effectively **0 legs** (ceil) and remains unvalidated; gated-continuous has 1 leg.

**FBQ-029 (static per-sport shadow calibration vs live model_p):**
- NBA n=725: shadow p 0.766823 vs model p 0.794230; **dBrier vs model +0.001724 [+0.000781, +0.002926]** (significantly worse, CI excludes 0); ROI ceil −3.33%. Round 521 NBA harm persisted (+0.001478 [−0.000085, +0.002788]).
- Verdict: NBA shadow calibration harm replicates for a third fresh slice.

**FBQ-191 (+5pp inverse adverse-selection veto):**
- Kept n=**638**: ROI ceil **−3.69% [−6.73%, −0.07%]**; vetoed n=**87**: ROI ceil **−0.16% [−9.22%, +5.48%]** (continuous vetoed +0.54%). Kept-minus-vetoed ROI gap **−3.53 pp** (veto removed legs that did slightly better after fee). Round 521 gap −7.04 pp; round 510 +0.25 pp; MR-60 +3.57 pp.
- Verdict: veto remains unstable and again points the harmful way on this slice.

**FBQ-048 (date-latent copula vs independence on `model_p>=0.90` pseudo-tickets):**
- K=5: n=**10** pseudo-tickets / 1 date (5 games, sampling all 5 across games); realized joint hit 1.000; mean p_ind 0.658299 vs copula 0.664978; brier ind 0.116759 vs copula 0.112240 (dBrier **−0.00452**), dLL −0.010094. K=10: **0** (fewer than 10 games on the date).
- Verdict: descriptive only, tiny n, no promotion.

**FBQ-190 (NBA same-player pts+tpm main-line OO/UU):**
- OO n=**43** pairs / 5 games: empirical joint hit 65.12% vs independence ask product 62.84% (lift 1.0362); mean p_fbq190 0.753023; brier ind 0.222635 vs fbq190 0.232907 (worse). UU n=**59** / 5 games: empirical 59.32% vs 58.74% (lift 1.0100); mean p_fbq190 0.723275; brier ind 0.234450 vs fbq190 0.252840 (worse). 0 NFL rows (blocker unchanged).
- Verdict: descriptive only; the FBQ-190 joint probability overstates the empirical joint hit in both patterns; no promotion.

**FBQ-197 (Venn-Abers width q80 fallback; cross-book dispersion absent):**
- Kept n=**309**: dBrier vs model **+0.001491 [−0.001350, +0.003505]** (worse, CI crosses 0); ROI ceil **+1.42% [−1.32%, +4.31%]**. Abstained n=**77**: dBrier +0.001941, ROI ceil +2.87%.
- Verdict: flat/negative on Brier; ROI CIs cross zero.

**Blocked items unchanged:** FBQ-092/106/107/112/128/134/159/196 remain non-joinable (missing prior-5 TOI/rest covariates, NPMLE meta-label features, starter-PF history, NFL player props, live in-game states).

## What this means

- No new factor coefficient fitted; **exposed_n = 725** on the new Dec 25 PT slice (0 overlap with MR-60, round 510 or round 521), **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **0 clock snapshots**, **0 timed live-ask comparisons**, **0 promotions**.
- None of the shadow "wins" replicates as a real-ask edge: FBQ-188/202 prior-fit transfer is significantly worse than the live model on Brier here (while small positive ROI crosses zero); FBQ-029 NBA harm replicates; FBQ-191 veto gap is again negative; GH-008 still gates 0 legs (ceil); GH-010 is untestable (0 NCAAB rows); FBQ-197 and FBQ-190 remain flat/descriptive.
- **Nothing was promoted; production, blends, floors and models are unchanged.** `engine/shadow_fixes.py` and the scoring script under `scripts/` were not edited. No new idea lead was appended to the backlog (this round is a replication check, not a new hypothesis).

## What to do next

1. Do **not** rescore the Dec 19–23 or Dec 25 cohorts. The next useful shadow-validation increment should wait for a **multi-date post-Dec-25 week** (5–7+ PT dates with NBA/NHL prop games and NCAAB rows) so game- and date-cluster CIs have power; keep the bar of consistent direction across 3+ independent weekly increments before any shadow fix goes near production.
2. Keep all shadow fixes in paper mode; do not adopt any on the strength of MR-60, round 510, round 521 or this slice.
3. Under the 2026-12-26 PT pivot, the next full-season multi-season work (if fresh real-Kalshi data is thin) should be a discrete count/copula decomposition or a non-linear GBDT with inner-time-series tuning/early stopping and a raw-market comparator on the `fs_nfl_*` / `fs_nba_*` panels — not another narrow NHL skater linear-logit residual. Any GBDT must re-audit every feature for target-game leakage first (round 531's `route_proxy_prior` lesson).

Files: [PREREG.md](PREREG.md), [score_532.py](score_532.py), [shadow_fixes_post_dec25_result.json](shadow_fixes_post_dec25_result.json), [verify_round532.py](verify_round532.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `shadow_fixes_post_dec25_2026` (3 looks, round 532).

VERDICT_SUMMARY: PARTIAL with 725 newly scored exposed real-Kalshi post-Dec-23 leg comparisons on the single-date all-NBA Dec 25, 2026 PT forward-tracker slice (5 games; 0 overlap with prior panels) and 0 promotions; overall hit 81.66% vs mean ask 83.02% (ROI ceil −3.33%), FBQ-188/202 prior-fit transfer n=386 dBrier vs model +0.001484 [+0.000260, +0.002664] (shadow significantly worse) with ROI ceil +1.72% [−1.39%, +4.98%], GH-010 NCAAB untestable (0 rows), GH-008 ast/reb pooled p 0.90–0.95 n=65 dBrier +0.001491 [−0.000236, +0.002934] with 0 gated-ceil legs (p>=0.95 n=0; overall gated 0/1), FBQ-029 NBA shadow calibration harm replicates (+0.001724 [+0.000781, +0.002926]), FBQ-191 veto gap −3.53 pp, FBQ-048 K=5 10 pseudo-tickets, FBQ-190 OO 43 / UU 59 pairs descriptive, FBQ-197 kept n=309, 0 prospective real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high (in the counts and arithmetic; low in any general claim from a single 5-game date)
