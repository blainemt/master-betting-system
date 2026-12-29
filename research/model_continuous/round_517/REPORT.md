# Round 517 — full-season multi-season walk-forward test of own-team process-vs-results shot-minus-goal share (`shot_minus_goal`) on NHL skater points/SOG props

**Strongest counterargument (lead):** a positive box-score points signal is **not** a market edge. Adding `shot_minus_goal` to a calibrated **market-logit** baseline on 9,888 bookmaker-close prop-contract test rows (276 games) **worsened** pooled Brier by **+0.00009973** (95% CI `[−0.00013073, +0.00035617]`, Holm p 0.839), and the residual coefficient is **negative in all three folds** (`−0.00725 / −0.01850 / −0.01042` per +1 pp), opposite the pre-registered positive direction. The box-score points gain (`ΔLL/row +0.0002719 [0.0001140, 0.0004296]`, Holm p 0.00229; IRR 1.006–1.010 per +1 pp) is an outcome-only result with no price attached: the baseline uses only prior player rates and TOI, so it can pick up team quality that closing player-prop prices already embed. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. Confidence is **high** in the counts and arithmetic and in "no edge on this panel"; confidence in any general claim is **moderate** because prices are bookmaker proxies.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; the rest of CURRENT and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward factor. The post-Dec-18 forward tracker has **no new settled PT dates** since round 510: `research/forward_tracker/results.jsonl` has 28,327 unique settled tickers and the only settled ticker dated after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). That cannot reopen the prop shadow-validation increment. I therefore took the queue's allowed top primary: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop coefficient level):** own-team process-vs-results shot-minus-goal share `shot_minus_goal` = season-to-date team shot share minus goal share, both shrunk — `(SF + 300)/(SF + SA + 600) − (GF + 30)/(GF + GA + 60)` — over the team's current-season games strictly before the target game (PRIOR clock). Contracts panel mean −0.0016, SD 0.0311, range −0.118 to +0.099; box panel mean 0.0000, SD 0.0315. Model variable `smg_pp = shot_minus_goal × 100`: per **+1 percentage point** of shot-minus-goal share (0 = balanced process vs results). Pre-registered direction: **positive** residual (stronger prior shot process than goal results → more skater points/SOG than the closing prop market implies). Prior exposure disclosed: absent from `engine/` (0 files), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES) and `fs_gbdt_nhl.py` FEATS; `models/nhl_situ` *game-market* G19 tests the home−away `shot_minus_goal` difference on the moneyline only, and its player-prop tests P01–P15 do not include it; not tested in rounds 511–516 (`pdo10`, `pull_secs`, `pens_drawn`, `fo_pct`, `close_tot`, `ppg_for`); appears only as a covariate in unrelated research scripts (`fbq149`, `fbq178`, `fbq205`, `fbq207`). No `shot_minus_goal` row existed in `LOOK_LEDGER.jsonl` (new sample id `nhl_shot_minus_goal_skater_fs_wf_2023_2026`).

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability; 13,783 usable rows / 377 games) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`; 140,098 usable rows / 3,915 games).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → test 2025-26; +2025-26 → test 2026-27 rows with `shot_minus_goal` present.

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `smg_pp`; box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `smg_pp`. Three pre-registered looks under sample `nhl_shot_minus_goal_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261225); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 517.

## Results (all numbers from `result.json`; independently recomputed in `verify_round517.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **9,888 rows / 276 games** (2024-25 2,869/91; 2025-26 2,971/89; 2026-27 4,048/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238707**; calibrated market-only baseline **0.238550**; challenger + `shot_minus_goal` **0.238650**.
- **ΔBrier (challenger − baseline) = +0.00009973**, 95% CI **[−0.00013073, +0.00035617]**, bootstrap SE 0.00012359, normal p **0.4197**, **Holm p 0.8393**. Δlogloss = **+0.00020442** (also slightly worse).
- Per-fold ΔBrier: 2024-25 **−0.0002492** [−0.0005637, +0.0000587]; 2025-26 **+0.0003533** [−0.0001718, +0.0008658]; 2026-27 **+0.0001610** [−0.0001670, +0.0005085]. Pooled CI crosses 0; point estimates tiny.
- Fitted residual β(`smg_pp`) per +1 pp, log-odds on over: **−0.00725** (2024-25), **−0.01850** (2025-26), **−0.01042** (2026-27). Negative in all three folds, opposite the pre-registered positive direction.
- Descriptive by stat: points ΔBrier **−0.0000341** [−0.0003649, +0.0003203], n=5,126; SOG **+0.0002437** [−0.0000109, +0.0005003], n=4,762. Both CIs cross 0 (SOG slightly worse).
- Verdict: **no market edge** vs the closing bookmaker market; challenger is not distinguishable from the calibrated baseline.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**94,600** test rows / 2,646 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **+0.00027190**, 95% CI **[+0.00011400, +0.00042958]**, bootstrap SE 0.00008077, normal p **0.000762**, **Holm p 0.00229** (positive and significant).
- Coefficients β(`smg_pp`), IRR: 2024-25 **+0.00608** (1.0061); 2025-26 **+0.00820** (1.0082); 2026-27 **+0.00969** (1.0097) — positive in all 3 folds. Fold ΔLL/row: 2024-25 **+0.0002123** [+0.0000070, +0.0004243]; 2025-26 **+0.0002942** [+0.0000553, +0.0005430]; 2026-27 **+0.0007436** [−0.0005022, +0.0020077] (3,600 rows / 107 games, narrow).

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **−0.00001190**, 95% CI **[−0.00008148, +0.00005360]**, bootstrap SE 0.00003564, normal p **0.7385**, **Holm p 0.8393**.
- Coefficients β(`smg_pp`): **−0.00270** / **−0.00184** / **−0.00192** (IRR 0.9973 / 0.9982 / 0.9981); fold ΔLL/row 2024-25 **−0.0000224** [−0.0001442, +0.0001055]; 2025-26 +0.0000285 [−0.0000461, +0.0000988]; 2026-27 **−0.0003900** [−0.0006530, −0.0001312]. Pooled CI crosses 0; null/slightly negative.

## What this means

- The team process-vs-results `shot_minus_goal` share shows a **small positive box-score signal for skater points** (Holm p 0.00229; β positive in all 3 folds; IRR 1.006–1.010 per +1 pp, i.e. about 2–3% higher expected points per +3.1 pp ≈ 1 SD, or ~0.01 points against a ~0.44 expected-points baseline), and is **null for SOG**.
- It is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.00009973 (CI crosses 0, Holm p 0.839), and the residual coefficient is negative in all three folds, opposite the pre-registered direction.
- **No production, policy, blend, or model was changed; 0 promotions.** This sample closes at 3 of 3 registered looks; do not rescore it.
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 9,888 contract-proxy rows (276 games) and 94,600 box skater-game rows (2,646 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `shot_minus_goal` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested next on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round517.py](score_round517.py), [result.json](result.json), [verify_round517.py](verify_round517.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_shot_minus_goal_skater_fs_wf_2023_2026` (3 looks, round 517).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team process-vs-results shot-minus-goal share (`shot_minus_goal`) contrasts registered and 0 promotions; on 9,888 bookmaker-close prop-contract test rows (276 games) adding `shot_minus_goal` to a calibrated market-logit baseline changed pooled Brier by +0.00009973 [95% CI −0.00013073, +0.00035617], Holm p 0.839 (raw bookmaker Brier 0.238707, baseline 0.238550, challenger 0.238650; residual β per +1 pp negative in all 3 folds −0.00725/−0.01850/−0.01042, opposite the pre-registered positive sign), while on 94,600 box skater-game test rows (2,646 games) it was positive and significant for points (mean log-likelihood gain +0.00027190 [+0.00011400, +0.00042958], Holm p 0.00229; β +0.00608/+0.00820/+0.00969 per +1 pp, IRR 1.0061/1.0082/1.0097) and null for SOG (−0.00001190 [−0.00008148, +0.00005360], Holm p 0.839); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
