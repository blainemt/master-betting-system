# Round 503 — Scout #357 early-vs-late Kalshi mid timing check, Dec 14+, 2026 PT holdout (exposed)

## What I tried

Queue priority 5 (OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #357** (`scout-2026-12-15-357`). Its claim: Kalshi mids barely move between 4–8 hours before tip and within 1 hour of tip, so early placement costs no probability information (only a wider early ask). Its own stated holdout is legs tipping on/after 2026-12-14 PT, weekly re-run, keep if the early-vs-late Brier gap stays <=0.001 on 3,000+ new legs, kill if the late mid beats the early mid by >=0.002 Brier or NBA drift slope >=0.9 with down-drift legs above 5% of the floor pool.

Cohort (frozen in [PREREG.md](PREREG.md)): `research/forward_tracker/log.jsonl` rows (`src=live`, booked ≤6¢, `0<=lead<=8h`) paired by leg (`ticker:side`) into the largest-lead quote in 4–8h and the smallest-lead quote in <=1h, keeping early tip US/Pacific date >= 2026-12-14, with settlement from `results.jsonl` (`finalized`/`settled`, yes/no, conflicts fail). Result: **1,684 legs in 84 games**, PT dates 2026-12-16 (1,317) and 2026-12-17 (367); NBA 1,005, NCAAB 592, NHL 87 (Dec 14–15 had no linked early/late quote pairs).

## Strongest counterargument

This is an exposed diagnostic, not held-out OOS: every game settled before the preregistration, Scout #357 was logged Dec 15, and **1,504 of the 1,684 ticker-sides were already scored as exposed near-tip rows in rounds 496/500/502** (different questions, same outcomes seen). The clean non-overlapping remainder is only 180 legs in 26 games, all on Dec 16 (NBA 150, NCAAB 23, NHL 7; floor legs = 1), with a table-average hit rate of 71.7% (not a floor pool). Quotes are recorded Kalshi mids, not fills. With 1,684 legs (far under Scout's 3,000-new-leg bar), neither the keep nor the kill threshold can be adopted this round. The NBA slope rests on only 16 game clusters.

## Results (exposed, real Kalshi quotes vs settlement)

Primary registered look — `D = Brier(early mid) − Brier(late mid)` over all 1,684 legs (positive = late mid better):

- **D = +0.001141**, game-clustered 95% CI **[−0.000270, +0.002624]**, Holm p **0.113** (not significant).
- Brier early 0.126034, late 0.124893; mean |drift| 1.48¢; hit rate 83.97%, mean early mid 0.8240, mean late mid 0.8260. Hit−early ask +0.55 pp (game SE 1.16), hit−late ask +0.40 pp (game SE 1.12).
- By sport Brier early−late: NBA +0.000826 (n=1,005/16 games), NCAAB +0.001618 (n=592/56), NHL +0.001532 (n=87/12).

Secondary registered look — NBA-only OLS slope of `(y − early_mid)` on drift `(late_mid − early_mid)`:

- **slope = 1.266**, game-clustered 95% CI **[+0.435, +2.179]**, Holm p **0.0057** (rejects zero). The point estimate exceeds Scout #357's 0.9 kill threshold, but with 16 game clusters and the opposite-sport slopes (NCAAB 2.06 over 56 games, NHL 7.20 over 12) this is not stable evidence; the kill rule also requires down-drift legs above 5% of the floor pool.

Floor pool (`early_mid >= 0.80`), descriptive: n=1,078 in 84 games, hit 89.15%, mean early mid 0.8856, mean late mid 0.8860; hit−early ask −0.50 pp (SE 1.17), hit−late ask −0.45 pp (SE 1.13). Drift buckets: `<= −3¢` n=49 (4.55% of the floor pool), hit 81.63%; flat n=977 (90.6%), hit 89.56%; `>= +3¢` n=52 (4.82%), hit 88.46%. Down-drift share is **4.55%, below the 5% kill clause**.

Clean non-overlapping subcheck (descriptive, not a registered look): 180 legs / 26 games / Dec 16 only, `D = +0.000010`, game-clustered CI **[−0.002436, +0.002343]**, Brier early 0.194281 vs late 0.194271.

## What this means

- No new factor coefficient fitted; **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **exposed_n = 1,684**.
- The early-vs-late mid Brier difference is small (+0.00114) and its interval crosses zero. On this holdout the late mid is not clearly better than the early mid, which is consistent with Scout #357's "early is nearly free in information", but the sample is below its adoption bar and exposed.
- The NBA drift slope is above 1 and its clustered interval excludes zero, suggesting late mid moves in these two dates tracked outcomes more than the early mid. This contradicts the "late drift is noise" reading in NBA specifically. It is not adopted: only 16 NBA game clusters, two dates, and 89% of the rows were already exposed.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## Assigned checks this date

- Reliability refresh written: `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (reproduces the verified 5,020-side November 29 table; 0 newly scored sides, 0 new held-out comparisons).
- Frozen live-clock paper test: still WAITING (`live_clock_2026-11-29/output.json`: `blocked_no_eligible_join`, n=0, n_ask=0, 0 games); source scan not repeated.
- November 29 holdout: 0 qualifying held-out OOS; round 450 CBB capture not re-scored or opened.
- Round 499 timed out with no files or findings; nothing to finish.

## Next step

Do not rescore this cohort. Reopen #357 only on a prospectively frozen multi-date cohort with 3,000+ new paired legs and independent custody, and settle the NBA drift-slope question (slope > 1 at 16 game clusters) on a later, larger NBA-only set before trusting it.

Files: [PREREG.md](PREREG.md), [score_scout357_early_vs_late.py](score_scout357_early_vs_late.py), [scout357_early_vs_late_result.json](scout357_early_vs_late_result.json), [look_preflight.json](look_preflight.json), [verification_holm.json](verification_holm.json), [verify_round503.py](verify_round503.py), [verification.json](verification.json), and [2026-12-18_REFRESH.md](../reliability_2026-11-29/2026-12-18_REFRESH.md).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 1,684 newly scored exposed real-Kalshi comparisons in the Dec 14+, 2026 PT Scout #357 early-vs-late mid holdout (84 games, Dec 16–17; early minus late Brier +0.001141 [−0.000270, +0.002624], Holm p 0.113; NBA drift slope 1.266 [+0.435, +2.179], Holm p 0.0057 over only 16 game clusters; 1,504/1,684 legs overlap prior exposed rounds; clean 180-leg subcheck +0.000010 [−0.002436, +0.002343]), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
