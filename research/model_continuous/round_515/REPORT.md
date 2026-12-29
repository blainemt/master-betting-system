# Round 515 — full-season multi-season walk-forward test of closing game total environment (`close_tot`) on NHL skater points/SOG props

**Strongest counterargument (lead):** this is a null-to-negative result, not an edge. The primary bookmaker-close test got slightly **worse** when adding `close_tot` to a calibrated market-logit baseline (pooled ΔBrier **+0.000409**, 95% CI `[−0.000249, +0.001073]`, Holm p 0.442), and the residual coefficient is **negative in all three folds** (`−0.2995 / −0.2004 / −0.1118` per +1.0 goal), opposite the pre-registered positive direction. On box outcomes, points are null (`ΔLL/row −0.0000237`, CI crosses 0, Holm p 0.585) and SOG is **significantly worse** pooled (`ΔLL/row −0.0000697` `[−0.0001174, −0.0000245]`, Holm p 0.0112), though the harm comes mainly from the 2024-25 fold. The factor is also coarse (three game-level values 5.5/6.0/6.5 in the contracts panel) and shared by every skater in a game, so the effective sample is only 284 test games. Closing game totals are public market information and player prop closes already embed game environment; any cross-market lag appears to be already priced. Historical prices are vig-free **bookmaker closing consensus**, not Kalshi asks. Confidence is **high** in the counts and arithmetic and in the "no edge on this panel" conclusion; confidence in any general claim is **moderate** because prices are bookmaker proxies.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; the rest of CURRENT and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward factor. The post-Dec-18 forward tracker has **no new settled PT dates** since round 510: `research/forward_tracker/results.jsonl` has 28,327 unique settled tickers and the only settled ticker dated after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). That cannot reopen the prop shadow-validation increment. I therefore took the queue's allowed top primary: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop coefficient level):** closing game total environment `close_tot` (game-level closing consensus total line carried in both full-season panels; contracts values 5.5/6.0/6.5, box 5.5–7.5). Model variable `tot1 = close_tot − 6.0`: per **+1.0 goal** of closing game total. Pre-registered direction: **positive** residual (higher closing total → more scoring/pace → more skater points/SOG than the closing prop market implies). Prior exposure disclosed: absent from `engine/`, from the full-season prop study feature list (`fs_nhl_eval.py`), from `fs_gbdt_nhl.py`, from the Oct 21 NHL factor study prop tests P01–P15, and from rounds 511–514; it appears only as one covariate in exposed Dec-2026 research feature lists (`fbq002_tail_risk.py`, `fbq003_nhl_same_game_stacks.py`). No `close_tot` row exists in `LOOK_LEDGER.jsonl`.

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability; 14,298 usable rows / 389 games) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`; 146,862 usable rows / 4,080 games).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → test 2025-26; +2025-26 → test 2026-27 rows with `close_tot` present.

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `tot1`; box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `tot1`. Three pre-registered looks under sample `nhl_close_tot_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261225); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 515.

## Results (all numbers from `result.json`; independently recomputed in `verify_round515.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238398**; challenger + `close_tot` **0.238807**.
- **ΔBrier (challenger − baseline) = +0.000409**, 95% CI **[−0.000249, +0.001073]**, bootstrap SE 0.000334, normal p **0.221**, **Holm p 0.442**. Δlogloss = **+0.000846** (also worse).
- Per-fold ΔBrier: 2024-25 **+0.00000827** [−0.001922, +0.001904]; 2025-26 **+0.000801** [−0.000236, +0.001849]; 2026-27 **+0.000411** [−0.0000319, +0.000855]. Pooled CI crosses 0; all three folds slightly worse.
- Fitted residual β(`tot1`) per +1.0 goal closing total, log-odds on over: **−0.2995** (2024-25), **−0.2004** (2025-26), **−0.1118** (2026-27). Negative in all three folds, opposite the pre-registered positive direction.
- Descriptive by stat: points ΔBrier **+0.000670** [−0.000198, +0.001547], n=5,317; SOG **+0.000130** [−0.000666, +0.000946], n=4,958.
- Verdict: **no market edge** vs the closing bookmaker market; challenger is not distinguishable from the calibrated baseline.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,784** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **−0.0000237**, 95% CI **[−0.0001094, +0.0000609]**, bootstrap SE 0.0000434, normal p **0.585**, **Holm p 0.585**.
- Coefficients β(`tot1`) per +1.0 goal, IRR: 2024-25 **−0.02727** (IRR 0.973); 2025-26 **−0.02077** (0.979); 2026-27 **−0.01178** (0.988). Fold ΔLL/row: 2024-25 −0.0000002; 2025-26 −0.0000321; 2026-27 −0.0001575. Pooled CI crosses 0.

Player shots on goal (`y_sog`, n=**99,784** / 2,772 games):

- Pooled mean per-row log-likelihood gain = **−0.0000697**, 95% CI **[−0.0001174, −0.0000245]**, bootstrap SE 0.0000240, normal p **0.00373**, **Holm p 0.0112** (challenger significantly worse).
- Coefficients β(`tot1`): **−0.01425** / **+0.00203** / **+0.00559** (IRR 0.986 / 1.002 / 1.006); fold ΔLL/row 2024-25 **−0.0001618** [−0.0002573, −0.0000666]; 2025-26 +0.0000085; 2026-27 +0.0000534. The negative pooled result is driven by the 2024-25 fold; the later two folds are tiny and slightly positive.

## What this means

- The closing game total is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.000409 (CI crosses 0, Holm p 0.442), and the residual sign is negative in all three folds, opposite the pre-registered direction.
- In box scores `close_tot` is null for points (pooled ΔLL CI crosses 0, Holm p 0.585) and **significantly negative for SOG** pooled (Holm p 0.0112), with the harm concentrated in 2024-25.
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,784 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `close_tot` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested next on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round515.py](score_round515.py), [result.json](result.json), [verify_round515.py](verify_round515.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_close_tot_skater_fs_wf_2023_2026` (3 looks, round 515).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL closing game total environment (`close_tot`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `close_tot` to a calibrated market-logit baseline changed pooled Brier by +0.000409 [95% CI −0.000249, +0.001073], Holm p 0.442 (raw bookmaker Brier 0.238629, baseline 0.238398, challenger 0.238807; residual β per +1.0 goal negative in all 3 folds −0.2995/−0.2004/−0.1118, opposite the pre-registered positive sign), while on 99,784 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain −0.0000237 [−0.0001094, +0.0000609], Holm p 0.585) and significantly worse for SOG (−0.0000697 [−0.0001174, −0.0000245], Holm p 0.0112); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
