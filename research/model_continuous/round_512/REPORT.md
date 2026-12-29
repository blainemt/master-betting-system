# Round 512 — full-season multi-season walk-forward test of NHL own-team goalie-pull aggressiveness (`pull_secs`) on skater points/SOG props

**Strongest counterargument (lead):** even the small box-score signal here is not an edge against real prices, and the primary priced contrast fails in the wrong direction. Historical contract prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. Adding `pull_secs` to a calibrated market-logit baseline makes pooled Brier barely better (`ΔBrier −0.0000537`, 95% CI `[−0.0001413, +0.0000364]`, cross 0), and the fitted residual coefficient is **negative in all three folds** (opposite the pre-registered positive direction) — so if anything the closing market slightly *overprices* overs for teams that pull their goalie aggressively. `pull_secs` is also confounded with team quality: teams that trail more pull the goalie more, and closing prices already price team strength. The box-points association is tiny (`+0.0000446` log-likelihood/row; Holm p **0.0591**, fails the 0.05 gate) and its 2026-27 fold CI crosses 0; box SOG is mildly *worse* than baseline. Confidence is **high** in the counts and arithmetic and in the "no market edge" conclusion on this panel; confidence in any general claim is **moderate** because prices are bookmaker proxies and the factor family has some prior game-market exposure.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; CURRENT 4/8/14/15/19 and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The November 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward / genuinely new factor. The post-Dec-18 forward-tracker cohort is still the **same Dec 19/21/22 legs** scored by round 510; the only post-Dec-22 settled ticker is one NCAAB **game-line** contract (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`), which cannot reopen the prop shadow-validation increment. I therefore took the queue's top allowed alternative: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop level):** own-team goalie-pull aggressiveness `pull_secs` — seconds per game with own net empty while trailing in regulation P3, EWMA half-life 20, **PRIOR** clock (team games strictly before the target game; defined in `research/nhl_factors/FEATURES.md`). Pre-registered direction: positive residual (more aggressive pulling → more 6-on-5 time and empty-net scoring → own-team skater props over-priced low). Prior exposure disclosed: absent from `engine/`, from round 511's baseline, and from `models/nhl_situ` *player-prop* tests (P01–P15); nhl_situ used `pull_secs` only inside `fav_en_combo` on the **puck line** (G15). No `pull_secs` row exists in `LOOK_LEDGER.jsonl`.

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → 2025-26; +2025-26 → 2026-27 rows with `pull_secs` present (box 2026-27 rows lacking `pull_secs` are excluded).

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `pull_10 = pull_secs/10`; box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `pull_10`. Three pre-registered looks under sample `nhl_pull_secs_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261223); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 512.

## Results (all numbers from `result.json`; independently recomputed in `verify_round512.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Usable rows **14,235 / 387 games**; pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates Oct 7–20). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `pull_secs` **0.238359**.
- **ΔBrier (challenger − baseline) = −0.0000537**, 95% CI **[−0.0001413, +0.0000364]**, bootstrap SE 0.0000450, normal p **0.233**, **Holm p 0.233**. Δlogloss = −0.000110.
- Per-fold ΔBrier: 2024-25 **−0.0000434** [−0.0001823, +0.0000865]; 2025-26 **−0.0000967** [−0.0002585, +0.0000732]; 2026-27 **−0.0000291** [−0.0001811, +0.0001199]. All slightly negative but every CI crosses 0.
- Fitted residual β(`pull_10`) per +10s pull, log-odds on over: **−0.01498** (2024-25), **−0.01636** (2025-26), **−0.02146** (2026-27). **All negative** — the opposite of the pre-registered mean-reversion/positive direction.
- Descriptive by stat: points ΔBrier −0.0000723 [−0.0002040, +0.0000532], n=5,317; SOG −0.0000337 [−0.0001374, +0.0000755], n=4,958.
- Verdict: **no market edge** vs the closing bookmaker market; challenger not distinguishable from the calibrated baseline and the coefficient sign contradicts the hypothesis.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **+0.0000446**, 95% CI **[+0.0000062, +0.0000810]**, bootstrap SE 0.0000191, normal p **0.0197**, **Holm p 0.0591** (fails the 0.05 gate).
- Coefficients β(`pull_10`) per +10s, IRR: 2024-25 **+0.00501** (IRR 1.0050); 2025-26 **+0.00725** (1.0073); 2026-27 **+0.00913** (1.0092). All folds positive (~+0.5–0.9% expected points per +10s pull). Fold ΔLL/row: 2024-25 +0.0000315 [−0.0000156, +0.0000782]; 2025-26 +0.0000455 [−0.0000061, +0.0001011]; 2026-27 +0.0001518 [−0.0001181, +0.0004671]; 2026-27 uses only 148 games / 5,328 rows and its CI crosses 0.

Player shots on goal (`y_sog`, n=**99,766** / 2,772 games):

- Pooled mean per-row log-likelihood gain = **−0.0000135**, 95% CI **[−0.0000252, −0.0000020]**, normal p **0.0232**, **Holm p 0.0591**; negative = challenger slightly *worse* than baseline.
- Coefficients β(`pull_10`): +0.00192 / +0.00085 / +0.00034 (IRR 1.0003–1.0019), near zero. No usable SOG signal.

## What this means

- Team goalie-pull aggressiveness is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is −0.0000537 (CI crosses 0, Holm p 0.233), and the residual sign is negative in all three folds — the wrong direction for the pre-registered hypothesis.
- In box scores `pull_secs` has a tiny positive association with points (~+0.5–0.9% expected points per +10s; ~+0.7% per SD ~15s) that does **not** survive Holm across the 3-look family (Holm p 0.0591) and is null for SOG (slightly worse than baseline). The 2026-27 box fold is early-season only (148 games through Oct 20; ~14k box rows lack `pull_secs`).
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `pull_secs` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. If pursued at all, any NHL skater-prop factor (including `pull_secs`) should next be tested on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round512.py](score_round512.py), [result.json](result.json), [verify_round512.py](verify_round512.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_pull_secs_skater_fs_wf_2023_2026` (3 looks, round 512).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team goalie-pull aggressiveness (`pull_secs`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `pull_secs` to a calibrated market-logit baseline changed pooled Brier by −0.0000537 [95% CI −0.0001413, +0.0000364], Holm p 0.233 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238359; residual β negative in all 3 folds, opposite the pre-registered sign), while on 99,766 box skater-game test rows (2,772 games) it showed only a tiny points association (mean log-likelihood gain +0.0000446 [+0.0000062, +0.0000810], Holm p 0.0591; β +0.0050/+0.0073/+0.0091 per +10 s, IRR 1.005–1.009) and was null/slightly worse for SOG (−0.0000135 [−0.0000252, −0.0000020], Holm p 0.0591); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: moderate
