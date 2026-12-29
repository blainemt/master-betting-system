# Round 502 — Scout #349 log-opinion-pool check (cal_p vs Kalshi mid) on the Dec 17, 2026 PT near-tip increment (exposed, no edge shown)

The strongest counterargument is decisive for interpretation: this is a single-night, exposed diagnostic on already-settled outcomes, not held-out OOS. Scout #349 explored many pool-weight fits by sport and probability band on Dec 3–13 forward-tracker legs, its own note says it overlaps #285–287 and #337, and rounds 494/496/498/500 already examined overlapping near-tip forward-tracker legs (same leg construction, different dates and questions). The Dec 17 PT increment is small: 670 sides in 26 games, and the NBA arm has only **3 game clusters**, so its game-cluster bootstrap interval is not usable evidence. A negative result here does not overturn the scout's exploratory Dec 3–13 pattern, and a positive one would not justify a rule. Confidence is **high** in the counts, arithmetic, and null CBB+NHL interval; confidence in any general claim about cal_p versus the mid is **low**, and the NBA interval is reported only to record the arithmetic.

## What was tried

No OPEN `## CURRENT` item was scoreable this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live-clock capture, CURRENT 13 is under CURRENT 16's no-new-final gate, CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked, CURRENT 15 is BLOCKED, CURRENT 19 is DONE, and P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 499 timed out with no files or findings (`freebuff.log` = `timeout`), so there was no partial work to finish. Rounds 500 and 501 are complete. The December 17 printed Model % reliability refresh already exists (round 497) and the frozen live-clock audit remains at 0 eligible snapshots in 0 games and 0 timed asks; neither was repeated. The November 29 holdout adds **0 qualifying held-out OOS comparisons**, and the round 450 sealed capture was not reopened.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #349** (`scout-2026-12-11-349`, logged in `research/scout/FINDINGS.md`; script `research/web_scout/scout349_log_pool_weight.py`). It fit `p = sigmoid(w*logit(cal_p) + (1-w)*logit(mid))` on near-tip forward-tracker legs and reported that the Kalshi mid absorbs `cal_p` in CBB and NHL (walk-forward high-band log loss cal 0.3820 vs mid 0.3666 vs pool 0.3687; CBB cal 0.3758 vs mid 0.3463, NHL 0.4240 vs 0.4212, NBA 0.3773 vs mid 0.3745). Its test-only rule: near tip, rate CBB/NHL legs on the mid for the 80% floor; NBA keeps a small cal weight (~0.3).

I scored it on the fresh Dec 17, 2026 PT near-tip forward-tracker increment: 0 overlap with the scored ticker-sides in rounds 494, 496, 498 and 500. The chalk_capture archive scored in round 501 and the CBB shadow archive scored in round 498 were not used.

Frozen selection in [PREREG.md](PREREG.md): settled result in `{yes, no}`; side in `{yes, no}`; `0 < ask < 1`, `ask > bid > 0`, `0 <= cal_p <= 1`; `0 < (tip - logged_at) <= 3` hours; keep the row with the smallest positive lead (ties: earliest log appearance); tip US/Pacific date 2026-12-17; exclude scored ticker-sides from rounds 494/496/498/500; one row per `(ticker, side)`; cluster by `game_id` else `event`.

Two registered looks (Holm over these two only): primary = CBB+NHL (`ncaab`+`nhl`) mean `Brier(cal_p) - Brier(mid)` (positive means cal_p is worse than mid, supporting "mid absorbs cal_p"); secondary = NBA mean `Brier(cal_p) - Brier(mid)` (negative means cal_p is better than mid, supporting a cal weight in NBA). Uncertainty: 2,000-draw percentile bootstrap resampling whole `game_id` clusters, seed `502349`. Both looks were preflighted and registered under sample ID `scout349_log_pool_dec17_2026`; [verification.json](verification.json) independently recomputes both contrasts from the saved rows and passes.

## Results (exposed, not held-out OOS)

Eligible cohort: **670** settled real-Kalshi near-tip ticker-sides in **26 games**, tip date 2026-12-17 PT: NBA 313 sides / 3 games, NCAAB 232 / 15, NHL 125 / 8. CBB+NHL = 357 sides / 23 games. Midpoint `mid = (ask + bid)/2`; outcome `y = 1` if the settled result equals the quoted side.

Registered contrasts:

- **Primary, CBB+NHL `Brier(cal_p) - Brier(mid)` = −0.001700** (n=357, 23 games; 95% game-cluster bootstrap CI **−0.016304 to +0.011151**; raw p 0.795, Holm p **0.795**). The point estimate is slightly negative — cal_p slightly better than the mid, the *opposite* of Scout #349's direction — and the interval crosses zero comfortably.
- **Secondary, NBA `Brier(cal_p) - Brier(mid)` = +0.000847** (n=313, 3 games; bootstrap CI **+0.000608 to +0.001063**; Holm p 7.2e-12). The positive sign also goes against keeping a cal weight, but the arm has only **3 game clusters**, so the resampled bootstrap has very few distinct configurations and this interval is not meaningful evidence. Treat it as a recorded arithmetic result, not a finding.

Descriptive (not additional registered looks). All 670 sides: hit rate **82.54%**, mean cal_p **84.44%**, mean mid **82.63%**, mean ask **83.55%**; hit−cal **−1.90 pp**, hit−mid **−0.09 pp**, hit−ask **−1.02 pp**; Brier cal **0.133098**, mid **0.133608**, ask **0.133492**; log loss cal **0.429857**, mid **0.427657**, ask **0.427354**. By sport:

| Sport | n | games | hit | mean cal_p | mean mid | mean ask | hit−cal | hit−mid | hit−ask | Brier cal | Brier mid | cal−mid Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 313 | 3 | 80.83% | 83.34% | 82.84% | 83.57% | −2.51 pp | −2.00 pp | −2.73 pp | 0.140480 | 0.139633 | +0.000847 |
| NCAAB | 232 | 15 | 81.90% | 86.01% | 82.29% | 83.54% | −4.11 pp | −0.40 pp | −1.64 pp | 0.143852 | 0.145733 | −0.001881 |
| NHL | 125 | 8 | 88.00% | 84.27% | 82.75% | 83.55% | +3.73 pp | +5.25 pp | +4.45 pp | 0.094653 | 0.096016 | −0.001363 |

High-band subsets: `cal_p >= 0.80` n=456 / 26 games — hit **88.60%**, mean cal 89.30%, mean mid 87.23%, mean ask 88.19%; hit−cal **−0.70 pp**, hit−mid **+1.37 pp**, hit−ask **+0.41 pp**; Brier cal 0.099862, mid 0.101164, ask 0.100754; log loss cal 0.351872, mid 0.348532. `mid >= 0.80` n=438 / 25 games — hit **89.27%**, mean cal 88.82%, mean mid 88.87%, mean ask 89.75%; hit−cal **+0.45 pp**, hit−mid **+0.40 pp**, hit−ask **−0.48 pp**; Brier cal 0.096004, mid 0.094972; log loss cal 0.343646, mid 0.335299. The high-band result is mixed by band: cal_p is slightly better on the `cal_p >= 0.80` subset (cal−mid Brier −0.001302) and slightly worse on the `mid >= 0.80` subset (+0.001032), so this night gives no consistent "mid absorbs cal_p" signal. Full tables are in [scout349_log_pool_dec17_result.json](scout349_log_pool_dec17_result.json).

## Overlap and limitations

- Exposed diagnostic on outcomes settled before preregistration; not held-out OOS and cannot certify anything.
- Single night: 26 games total, NBA only 3 games. Game-clustered intervals are wide, and the NBA bootstrap interval is degenerate with 3 clusters.
- Scout #349 fit pool weights on many sport/band cuts over Dec 3–13 and says it overlaps #285–287 and #337; this one-night check is a weak test of a selected exploratory rule.
- The Kalshi mid is not an ask and not a verified fill; no fee-adjusted return is claimed.
- No prior round scored these 670 ticker-sides (0 overlap with rounds 494/496/498/500), but the forward-tracker family overall has been examined many times on other dates.

## Decision and next step

No coefficients were fitted, nothing was promoted, and production is unchanged. Scout #349 is **DONE for this fixed exposed Dec 17 near-tip check and not adopted**: the CBB+NHL arm shows no significant cal_p-versus-mid gap in the scout's direction, and the NBA arm is too small to read. A future test would need a multi-night, prospectively frozen near-tip cohort with all overlapping looks accounted for; do not rescore this Dec 17 cohort. No bets, orders, RFQs, spending, Firecrawl, production edits, or live-database writes occurred.

Files: [PREREG.md](PREREG.md), [preflight_look_capacity.py](preflight_look_capacity.py), [score_scout349_log_pool.py](score_scout349_log_pool.py), [scout349_log_pool_dec17_result.json](scout349_log_pool_dec17_result.json), [verification.json](verification.json), [verification_holm.json](verification_holm.json), [look_preflight.json](look_preflight.json), [verify_round502.py](verify_round502.py).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 670 newly scored exposed real-Kalshi comparisons in the Dec 17, 2026 PT near-tip forward-tracker Scout #349 log-opinion-pool check (26 games; CBB+NHL n=357/23 games cal−mid Brier −0.001700 [−0.016304, +0.011151], Holm p 0.795; NBA n=313/3 games +0.000847 [+0.000608, +0.001063], Holm p 7.2e-12 but only 3 game clusters so not usable evidence), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
