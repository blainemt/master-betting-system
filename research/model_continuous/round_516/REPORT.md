# Round 516 — full-season multi-season walk-forward test of own-team power-play goals for per game (`ppg_for`) on NHL skater points/SOG props

**Strongest counterargument (lead):** this is a clean null, not an edge. The primary bookmaker-close test got slightly **worse** when adding `ppg_for` to a calibrated market-logit baseline (pooled ΔBrier **+0.00001828**, 95% CI `[−0.00003062, +0.00006668]`, Holm p 0.478), and the residual coefficient is **negative in all three folds** (`−0.06328 / −0.04199 / −0.02905` per +1.0 PP goal for per game), opposite the pre-registered positive direction. On box outcomes both points (`ΔLL/row −0.000006737`, CI crosses 0, Holm p 0.478) and SOG (`ΔLL/row −0.000001057`, CI crosses 0, Holm p 0.478) are null with slightly negative point estimates and fold coefficients of mixed sign. Own-team power-play scoring is a persistent, public team trait; closing player-prop prices already embed team quality and PP1 deployment, so no residual edge appears. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. Confidence is **high** in the counts and arithmetic and in the "no edge on this panel" conclusion; confidence in any general claim is **moderate** because prices are bookmaker proxies.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; the rest of CURRENT and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward factor. The post-Dec-18 forward tracker has **no new settled PT dates** since round 510: `research/forward_tracker/results.jsonl` has 28,327 unique settled tickers and the only settled ticker dated after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). That cannot reopen the prop shadow-validation increment. I therefore took the queue's allowed top primary: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop coefficient level):** own-team power-play goals for per game `ppg_for` (team's own PP goals scored per game, EWMA half-life 20, PRIOR-only clock; merged read-only from the team table by `research/freebuff_runs/fs_nhl_build.py`). Values in the contracts panel: mean 0.708, SD 0.330, range 0–3.798; box panel mean 0.685, SD 0.300, range 0–4.0. Model variable `ppgf = ppg_for − 0.70`: per **+1.0 PP goal for per game** above the ~0.70 panel mean. Pre-registered direction: **positive** residual (a more productive power play → more skater points/SOG than the closing prop market implies). Prior exposure disclosed: absent from `engine/`, from the full-season prop study feature list (`fs_nhl_eval.py`), and from `fs_gbdt_nhl.py`; `models/nhl_situ` *game-market* G23 tests only the combined `st_sum = ppg_for + ppg_against` on the total market; its **player-prop** tests P01–P15 do not include PP scoring rate; not tested in rounds 511–515 (`pdo10`, `pull_secs`, `pens_drawn`, `fo_pct`, `close_tot`); it appears only as a data field/covariate in unrelated scripts and the exploratory Scout #361 PP-regime note. No `ppg_for` row existed in `LOOK_LEDGER.jsonl` (new sample id `nhl_ppg_for_skater_fs_wf_2023_2026`).

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability; 14,235 usable rows / 387 games) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`; 146,415 usable rows / 4,071 games).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → test 2025-26; +2025-26 → test 2026-27 rows with `ppg_for` present.

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `ppgf`; box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `ppgf`. Three pre-registered looks under sample `nhl_ppg_for_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261225); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 516.

## Results (all numbers from `result.json`; independently recomputed in `verify_round516.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `ppg_for` **0.238431**.
- **ΔBrier (challenger − baseline) = +0.00001828**, 95% CI **[−0.00003062, +0.00006668]**, bootstrap SE 0.00002510, normal p **0.466**, **Holm p 0.478**. Δlogloss = **+0.00003555** (also slightly worse).
- Per-fold ΔBrier: 2024-25 **+0.00003979** [−0.00010654, +0.00018245]; 2025-26 **+0.00003299** [−0.00001622, +0.00008378]; 2026-27 **−0.00000843** [−0.00004395, +0.00002908]. Pooled CI crosses 0; point estimates tiny.
- Fitted residual β(`ppgf`) per +1.0 PP goal for per game, log-odds on over: **−0.06328** (2024-25), **−0.04199** (2025-26), **−0.02905** (2026-27). Negative in all three folds, opposite the pre-registered positive direction.
- Descriptive by stat: points ΔBrier **−0.00001293** [−0.00008984, +0.00005856], n=5,317; SOG **+0.00005175** [−0.00000658, +0.00011470], n=4,958. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger is not distinguishable from the calibrated baseline.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **−0.000006737**, 95% CI **[−0.00001612, +0.000002734]**, bootstrap SE 0.000004786, normal p **0.159**, **Holm p 0.478**.
- Coefficients β(`ppgf`) per +1.0 PP goal for per game, IRR: 2024-25 **+0.01055** (IRR 1.0106); 2025-26 **−0.00130** (0.9987); 2026-27 **−0.00537** (0.9946). Fold ΔLL/row: 2024-25 −0.00001394 [−0.00003490, +0.00000583]; 2025-26 +0.00000073 [−0.00000108, +0.00000259]; 2026-27 −0.00000907 [−0.00003246, +0.00001314]. Pooled CI crosses 0.

Player shots on goal (`y_sog`, n=**99,766** / 2,772 games):

- Pooled mean per-row log-likelihood gain = **−0.000001057**, 95% CI **[−0.000002665, +0.000000431]**, bootstrap SE 0.000000783, normal p **0.177**, **Holm p 0.478**.
- Coefficients β(`ppgf`): **−0.00145** / **−0.000063** / **+0.000195** (IRR 0.9986 / 0.9999 / 1.0002); fold ΔLL/row 2024-25 **−0.000002253** [−0.000005551, +0.000000891]; 2025-26 −0.0000000196 [−0.0000001335, +0.0000000966]; 2026-27 +0.000000337 [−0.000000716, +0.000001415]. Pooled CI crosses 0.

## What this means

- Team power-play scoring rate is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.00001828 (CI crosses 0, Holm p 0.478), and the residual sign is negative in all three folds, opposite the pre-registered direction.
- In box scores `ppg_for` is null for points and SOG (both pooled CIs cross 0, Holm p 0.478) with mixed-sign fold coefficients.
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `ppg_for` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested next on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round516.py](score_round516.py), [result.json](result.json), [verify_round516.py](verify_round516.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_ppg_for_skater_fs_wf_2023_2026` (3 looks, round 516).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team power-play goals for per game (`ppg_for`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `ppg_for` to a calibrated market-logit baseline changed pooled Brier by +0.00001828 [95% CI −0.00003062, +0.00006668], Holm p 0.478 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238431; residual β per +1.0 PP goal/game negative in all 3 folds −0.06328/−0.04199/−0.02905, opposite the pre-registered positive sign), while on 99,766 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain −0.000006737 [−0.00001612, +0.000002734], Holm p 0.478) and SOG (−0.000001057 [−0.000002665, +0.000000431], Holm p 0.478); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
