# Round 510 — zero-refit real-ask shadow validation of `engine/shadow_fixes.py` on the new post-Dec-18, 2026 PT forward-tracker settled slice (exposed, mixed replication)

The strongest counterargument is decisive for interpretation: these **5,239** legs all settled on Dec 19, 21 and 22 PT, **before** this preregistration was written, so this is an **exposed** real-Kalshi diagnostic, not held-out OOS under the November 29 holdout rule. The rules themselves (GH-008, GH-010, FBQ-188/202, FBQ-191, FBQ-029, FBQ-048, FBQ-190, FBQ-197, blockers) were frozen by MR-60 earlier on Dec 3–18, and they come from Fix/Edge research already tuned on 2026-12 data, so a positive replication is at best stability of a shadow calibration/risk filter. The slice is small and thin on clusters: 3 PT dates, only 96 NHL legs in 4 games (1 date) and 1,529 NBA legs in 13 games (2 dates); date-cluster bootstrap CIs are null for almost every cell, so only game-cluster CIs are usable. Quotes are recorded forward-tracker `ask` values with fee proxies, not fills, and the tracker's floor/gap filters pre-select the legs. ROI is negative for every fix on this slice. Confidence is **high** in the counts, arithmetic and the mixed replication pattern; confidence in any general claim about these fixes is **low**.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED/locked; CURRENT 15 BLOCKED; CURRENT 19 DONE; P2 DONE for paper replay, BLOCKED for production enable). The December 18 reliability refresh already exists (round 503); the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

Chosen work is the top item of the 2026-12-22 PT HARD RULE priority queue: **prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`**. It also obeys the same-day FORBIDDEN rule: the panel is the genuinely new post-Dec-18 settled slice (tip PT date >= 2026-12-19), with **0 overlap** with MR-60's Dec 3–18 panel (`research/model_researcher/shadow_fixes_real_ask_2026-12-22.json`, `n=20,665`) and 0 overlap with any earlier 2026-12 model_continuous cohort (rounds 494–509 used Dec 2–17 chalk_capture or Dec 3–17 forward-tracker legs).

Method: exact copy of `scripts/score_shadow_fixes_real_ask.py` with one added date filter (`tip[:10] >= 2026-12-19`), zero refit on Dec 2026, same frozen GH-008 gate fit on `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26), same metrics and 2,000-draw game-cluster bootstrap (seed 20261222). `scripts/score_shadow_fixes_real_ask.py` and `engine/shadow_fixes.py` were not modified.

Cohort: **5,239 deduped pre-tip settled ticker-sides** across Dec 19 (1,244), Dec 21 (2,079), Dec 22 (1,916) PT — NCAAB 3,614, NBA 1,529, NHL 96; 194 distinct games in the FBQ-188 pooled view, 13 NBA games, 177 NCAAB games, 4 NHL games. Result rows for 28,182 tickers; 1 bad results line and 3 bad log lines skipped. The live forward tracker appended rows between the metadata-only preflight (28,116 results lines / 195,298 log lines) and the run (28,182 / 195,482); deduped pre-tip leg count was identical (5,239) in preflight, run and verification.

**Process note (blunt):** the first `look_ledger.check_planned_looks` call used `planned=8`, which exceeded the ledger's per-sample cap of 3 and raised, so the capacity check failed even though the new sample ID had 0 existing looks (the run command continued in the same shell line and the script executed before the look was registered). After the run, `check_planned_looks({sample_id: 3})` returned `existing: 0, remaining: 3`, and the three headline comparisons below were registered in `research/model_continuous/LOOK_LEDGER.jsonl` under sample `shadow_fixes_post_dec19_22_2026` (round 510). This is a sequencing error, not a look-limit breach on an existing family.

## Results (exposed, real Kalshi quotes vs settlement; MR-60 Dec 3–18 shown for comparison)

All numbers below are round-510 metrics; the MR-60 comparison values are from `research/model_researcher/shadow_fixes_real_ask_2026-12-22.json`. CIs are 2,000-draw game-cluster bootstrap 95% intervals.

**GH-010 (NCAAB zero-refit prior-fit calibration transfer) — direction replicates, no edge:**
- `p>=0.80`: n=**2,663** legs / 177 games / 3 dates; hit 89.19% vs mean ask 89.79%; mean model p 0.9110, shadow p 0.8656; **dBrier −0.002322 [−0.005301, +0.000475]**, dLL −0.015745; ROI ceil **−1.96% [−4.18%, +0.20%]** (continuous −1.31%). MR-60: n=7,265, dBrier −0.003201 [−0.005132, −0.001453].
- `p>=0.90`: n=**1,556** / 177 games; hit 92.03% vs ask 93.68%; **dBrier −0.002415 [−0.004780, −0.000112]**, dLL −0.022017; ROI ceil **−2.86% [−4.95%, −0.75%]**. MR-60: n=4,074, dBrier −0.002744 [−0.004561, −0.001151].
- All NCAAB: n=3,614; dBrier −0.002862 [−0.006145, +0.000289]; ROI ceil −1.57%.
- Verdict: calibration improvement in model-p space replicates, but the interval now includes 0 at `p>=0.80`, and the strategy still loses to the ask after fee.

**FBQ-188 / FBQ-202 (prior-fit transfer, 80–99% legs) — direction replicates, CI now crosses 0:**
- Pooled: n=**3,458** / 194 games / 3 dates; hit 88.52% vs ask 89.14%; **dBrier −0.001587 [−0.003432, +0.000205]**, dLL −0.010008; ROI ceil **−1.99% [−3.85%, −0.14%]**. MR-60: n=13,196, dBrier −0.001356 [−0.002256, −0.000542].
- By sport: NCAAB n=2,512 dBrier −0.002031 [−0.004426, +0.000238]; NBA n=876 dBrier −0.000212 [−0.002462, +0.001438]; NHL n=70/4 games dBrier −0.002843 (no CI, 4 clusters).

**GH-008 (NBA ast/reb Venn-Abers conformal gate) — still not validated:**
- `p>=0.95` primary band: **n=1** (ast; reb n=0) — no evidence.
- `0.90–0.95` unfiltered: n=**147** / 13 games / 2 dates; hit **95.92%** vs ask 93.43%; ROI ceil +1.55% [−1.60%, +4.56%]; shadow p is worse than model p: dBrier **+0.002334 [+0.000966, +0.003493]**, dLL +0.014161.
- Gated (`ceil`): n=**2** legs / 2 games (hit 2/2, ask 0.71, ROI +36.99%, no CI). MR-60 gated: n=6.
- Still underpowered and no real-ask edge.

**FBQ-191 (+5pp inverse adverse-selection veto) — risk-filter win did NOT replicate:**
- NCAAB kept n=2,734 ROI ceil **−1.52% [−3.43%, +0.29%]** vs vetoed n=880 ROI **−1.77% [−9.49%, +5.66%]** → difference **+0.25 pp** (MR-60: +3.57 pp). Vetoed NCAAB legs hit 70.11% vs mean ask 69.57% — on this slice they were fairly priced.
- Pooled kept n=4,143 ROI −1.36% [−2.89%, +0.05%] vs vetoed n=1,096 ROI −1.69% [−8.04%, +4.98%] → **+0.33 pp** (MR-60: +1.53 pp). NBA kept −0.73% vs vetoed −0.93% (+0.20 pp; MR-60 was null/opposite); NHL kept −6.34% vs vetoed −5.36% (veto slightly worse).

**FBQ-029 (static per-sport shadow calibration) — harm replicates:** NBA n=1,529 dBrier **+0.002541 [+0.001221, +0.003636]**, dLL +0.007202; NCAAB n=3,614 dBrier +0.002435 [−0.000332, +0.005093], dLL +0.002622; NHL n=96 dBrier −0.002133 (no CI). Same direction as MR-60 (NBA +0.001768, NCAAB +0.001345, NHL −0.000658).

**FBQ-048 (date-latent probit copula) — same failure, uncalibrated marginals:** K=5, 120 pseudo-tickets / 3 dates: realized hit **56.67%** vs mean p_ind 75.94%, p_copula 76.32%; copula worse Brier +0.001696, LL +0.004333. K=10, 120 tickets: realized hit **30.83%** vs p_ind 57.38%, p_copula 58.66%; copula worse Brier +0.007000, LL +0.014452.

**FBQ-190 (NBA same-player pts+tpm cores, descriptive):** OO n=92 pairs / 13 games / 2 dates, empirical joint hit 73.91% vs mean independence product 63.56% (**lift 1.163x**; MR-60 1.124x on n=488); Brier ind 0.196987 vs fbq190 0.188071. UU n=135 / 12 games, joint hit 68.89% vs product 59.22% (**lift 1.163x**; MR-60 1.080x on n=741); Brier ind 0.207700 vs fbq190 0.203526. Descriptive only, 2 dates.

**FBQ-197 (V_BOTH_Q80 fallback; cross-book dispersion still absent):** kept n=701 ROI ceil **−1.42% [−5.22%, +1.39%]** vs abstained n=175 ROI **−2.36% [−6.38%, +1.62%]**; dBrier kept +0.000987 [−0.001202, +0.002944]. Still ≈flat/mildly wrong sign vs MR-60 (kept −1.61%, abstained −1.64%).

**FBQ-092/106/107/112/128/134/159/196 blockers unchanged:** the forward log still lacks prior-5 TOI/rest covariates, meta-label features, player-game `starter_pf` history, NFL player props (0 rows) and live in-game states.

## What this means

- No new factor coefficient fitted; **exposed_n = 5,239** on the new slice (0 overlap with MR-60 / rounds 494–509), **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, 0 clock snapshots, 0 timed live-ask comparisons, **0 promotions**.
- Three of the four "wins" reported in MR-60 do not strengthen on the fresh slice: FBQ-191's NCAAB veto win collapses from +3.57 pp to +0.25 pp (and vetoed legs sit at the ask), FBQ-188's pooled dBrier CI now includes 0, and GH-010's `p>=0.80` CI includes 0 (though `p>=0.90` still excludes 0 at −0.0024 dBrier). The harms replicate: FBQ-029 hurts NBA/NCAAB, FBQ-048 needs calibrated marginals, GH-008 has essentially 0 gated legs, FBQ-197 is flat.
- Even the shadow calibration wins remain **negative ROI vs ask after fee** (GH-010 `p>=0.80` −1.96%, FBQ-188 pooled −1.99%). No shadow fix is shown to be a real-ask edge, and the Dec 22 MR-60 scoreboard statuses should be read as "weak, exposure-limited" — not as durable findings.
- **Nothing was promoted; production, blends, floors and models are unchanged.** `engine/shadow_fixes.py` and the scoring script under `scripts/` were not edited.

## Next step

Do not rescore this Dec 19–22 cohort. The only useful follow-up is more settled dates: rerun the same frozen zero-refit scoring on the next post-Dec-22 forward-tracker increment once at least 5–7 more PT dates settle (watch for a full week including more NHL/NBA games), and treat a consistent sign across 3+ independent weekly increments as the bar before any of these shadow fixes goes near production. FBQ-091/191's veto should not be adopted on the strength of MR-60 alone. FBQ-092/159/197 stay blocked until the forward logger records the named covariates (prior-5 TOI/rest, NFL props, cross-book dispersion).

Files: [PREREG.md](PREREG.md), [score_shadow_post_dec18.py](score_shadow_post_dec18.py), [shadow_fixes_post_dec18_result.json](shadow_fixes_post_dec18_result.json), [digest.json](digest.json), [verify_round510.py](verify_round510.py), [verification.json](verification.json), [score.out](score.out).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 5,239 newly scored exposed real-Kalshi post-Dec-18, 2026 PT forward-tracker leg comparisons (Dec 19/21/22; NCAAB 3,614, NBA 1,529, NHL 96; 0 overlap with MR-60's Dec 3–18 panel and rounds 494–509) in the zero-refit `engine/shadow_fixes.py` check: GH-010 NCAAB p>=0.80 dBrier −0.002322 [−0.005301, +0.000475] and p>=0.90 −0.002415 [−0.004780, −0.000112] (ROI ceil −2.86%); FBQ-188/202 pooled 80–99% dBrier −0.001587 [−0.003432, +0.000205]; GH-008 ast/reb 0.90–0.95 dBrier +0.002334 [+0.000966, +0.003493] with only n=2 gated and n=1 at 95%+; FBQ-191 NCAAB kept-vs-vetoed ROI gap shrank from MR-60's +3.57 pp to +0.25 pp; FBQ-029 harm replicated, FBQ-048 copula uncalibrated, FBQ-197 flat; 3 looks registered, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
