# Round 514 — full-season multi-season walk-forward test of NHL own-team faceoff win percentage (`fo_pct`) on skater points/SOG props

**Strongest counterargument (lead):** nothing here is a market edge or even a usable box-score signal. Adding `fo_pct` to a calibrated market-logit baseline makes pooled bookmaker-close Brier very slightly **worse** (`ΔBrier +0.00001447`, 95% CI `[−0.00007872, +0.00011525]`, cross 0, Holm p 1.000), the residual coefficient flips sign across folds (`+0.00114 / −0.00821 / −0.00584` per +1 pp), and the box-score contrasts are pure noise (points `ΔLL/row −0.00000548`, SOG `−0.00001019`, both CIs crossing 0, Holm p 1.000). Faceoff win percentage is a public, low-variance team trait; the closing market already prices team strength and possession, and the two prior team-trait factors on this same panel (`pull_secs`, `pens_drawn`) were also null. Prices are vig-free **bookmaker closing consensus**, not Kalshi asks. Confidence is **high** in the counts and arithmetic and in the "no edge on this panel" conclusion; confidence in any general claim is **moderate** because prices are bookmaker proxies.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; the rest of CURRENT and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward factor. The post-Dec-18 forward tracker has **no new settled PT dates** since round 510: `research/forward_tracker/results.jsonl` has 28,327 unique settled tickers and the only settled ticker dated after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). That cannot reopen the prop shadow-validation increment. I therefore took the queue's allowed top primary: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop coefficient level):** own-team faceoff win percentage `fo_pct` — team faceoff win % EWMA, **PRIOR** clock (team games strictly before the target game; defined in `research/nhl_factors/FEATURES.md`). Model variable `fo1 = (fo_pct − 0.50) × 100`: per +1 percentage point of faceoff win share. Pre-registered direction: **positive** residual (more faceoff wins → more possession → more skater points/SOG than the closing market implies). Prior exposure disclosed: absent from `engine/`, from the full-season prop study feature list (`fs_nhl_eval.py`), and from rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`); no `fo_pct` row exists in `LOOK_LEDGER.jsonl`.

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → test 2025-26; +2025-26 → test 2026-27 rows with `fo_pct` present (box 2026-27 rows lacking `fo_pct` are excluded).

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `fo1`; box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `fo1`. Three pre-registered looks under sample `nhl_fo_pct_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261224); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 514.

## Results (all numbers from `result.json`; independently recomputed in `verify_round514.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Usable rows **14,235 / 387 games**; pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `fo_pct` **0.238428**.
- **ΔBrier (challenger − baseline) = +0.00001447**, 95% CI **[−0.00007872, +0.00011525]**, bootstrap SE 0.00004829, normal p **0.764**, **Holm p 1.000**. Δlogloss = **+0.00002381** (also worse).
- Per-fold ΔBrier: 2024-25 **+0.00003179** [−0.000000396, +0.00006498]; 2025-26 **+0.00004832** [−0.00021461, +0.00031685]; 2026-27 **−0.00002346** [−0.00015465, +0.00010056]. Pooled CI crosses 0; two of three folds slightly worse.
- Fitted residual β(`fo1`) per +1 pp faceoff win share, log-odds on over: **+0.00114** (2024-25), **−0.00821** (2025-26), **−0.00584** (2026-27). Sign flips; not a stable positive direction.
- Descriptive by stat: points ΔBrier **+0.00000708** [−0.00012995, +0.00015185], n=5,317; SOG **+0.00002239** [−0.00007991, +0.00013377], n=4,958.
- Verdict: **no market edge** vs the closing bookmaker market; challenger not distinguishable from the calibrated baseline.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **−0.00000548**, 95% CI **[−0.00009016, +0.00007885]**, bootstrap SE 0.00004255, normal p **0.897**, **Holm p 1.000**.
- Coefficients β(`fo1`) per +1 pp, IRR: 2024-25 **+0.004259** (IRR 1.0043); 2025-26 **+0.004168** (1.0042); 2026-27 **+0.002958** (1.0030). Tiny and positive in slope (~+0.3–0.4% expected points per +1 pp faceoff win), but fold ΔLL/row: 2024-25 +0.00003026; 2025-26 −0.00004129; 2026-27 −0.00000477. Pooled CI crosses 0.

Player shots on goal (`y_sog`, n=**99,766** / 2,772 games):

- Pooled mean per-row log-likelihood gain = **−0.00001019**, 95% CI **[−0.00007664, +0.00005640]**, normal p **0.768**, **Holm p 1.000**.
- Coefficients β(`fo1`): **+0.002802** / **+0.002504** / **+0.001917** (IRR 1.0019–1.0028); fold ΔLL/row 2024-25 +0.00002512; 2025-26 −0.00003607; 2026-27 −0.00009362. Null.

## What this means

- Team faceoff win percentage is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.00001447 (CI crosses 0, Holm p 1.000), and the residual sign is unstable across folds.
- In box scores `fo_pct` is null for both points and SOG (pooled ΔLL CIs cross 0, Holm p 1.000); the positive slopes are tiny (~0.2–0.4% per +1 pp) and swamped by fold noise.
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `fo_pct` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested next on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round514.py](score_round514.py), [result.json](result.json), [verify_round514.py](verify_round514.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_fo_pct_skater_fs_wf_2023_2026` (3 looks, round 514).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team faceoff win percentage (`fo_pct`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `fo_pct` to a calibrated market-logit baseline changed pooled Brier by +0.00001447 [95% CI −0.00007872, +0.00011525], Holm p 1.000 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238428; residual β per +1 pp sign-flipped +0.00114/−0.00821/−0.00584), while on 99,766 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain −0.00000548 [−0.00009016, +0.00007885], Holm p 1.000) and SOG (−0.00001019 [−0.00007664, +0.00005640], Holm p 1.000); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
