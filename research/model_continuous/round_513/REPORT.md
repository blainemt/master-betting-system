# Round 513 — full-season multi-season walk-forward test of NHL own-team penalty-drawing rate (`pens_drawn`) on skater points/SOG props

**Strongest counterargument (lead):** there is no signal to argue about here — every pre-registered market contrast is null and the fitted residual sign points the wrong way. Adding `pens_drawn` to a calibrated market-logit baseline makes pooled bookmaker-close Brier **worse** (`ΔBrier +0.0001062`, 95% CI `[−0.0002725, +0.0004872]`, cross 0, Holm p 1.000), and the residual coefficient is **negative in all three folds** (opposite the pre-registered positive direction) — if anything the closing market slightly *overprices* overs for teams that draw more penalties. `pens_drawn` is a public team trait correlated with team quality and pace (it also has only ~0.6 penalties/game SD), so closing prices already absorb what little it carries. The box-score contrasts are also null: points `ΔLL/row −0.0000087` (CI crosses 0, Holm p 1.000) and SOG `+0.0000113` (CI upper edge barely above 0, raw p 0.062, Holm p 0.187, and the 2024-25 fold is significantly *worse*). Prices are vig-free **bookmaker closing consensus**, not Kalshi asks. Confidence is **high** in the counts and arithmetic and in the "no edge on this panel" conclusion; confidence in any general claim is **moderate** because prices are bookmaker proxies.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; the rest of CURRENT and P1–P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS**; the round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2–17 slices with >20% leg overlap or zero newly settled dates, and requires either a genuinely new post-Dec-18 settled slice or a fresh full-season walk-forward factor. The post-Dec-18 forward tracker has **no new settled PT dates** since round 510: `research/forward_tracker/results.jsonl` has 28,327 unique settled tickers and the only settled ticker dated after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). That cannot reopen the prop shadow-validation increment. I therefore took the queue's allowed top primary: a **fresh full-season multi-season walk-forward factor test**.

**Factor (genuinely new at player-prop coefficient level):** own-team penalty-drawing rate `pens_drawn` — penalties taken by the team's opponents per game vs this team (i.e., power-play opportunities drawn by this team), EWMA hl=20, **PRIOR** clock (team games strictly before the target game; defined in `research/nhl_factors/FEATURES.md`). Pre-registered direction: **positive** residual (more penalties drawn → more PP time → more skater points/SOG than the closing market implies). Prior exposure disclosed: absent from `engine/`, from the full-season prop study feature list (`fs_nhl_eval.py`), and from rounds 511 (`pdo10`) and 512 (`pull_secs`); `models/nhl_situ` tested it only as an extracted game feature, not as an isolated player-prop factor or in the G/P lists; no `pens_drawn` row exists in `LOOK_LEDGER.jsonl`.

**Data (read-only parquet):** `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player points + SOG, `y=1` iff over hit, `market_p` = bookmaker closing over probability) and `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `y_points`, `y_sog`).

**Folds (strictly chronological; no test outcome enters a fit, sign or threshold):** train 2023-24 → test 2024-25; +2024-25 → test 2025-26; +2025-26 → test 2026-27 rows with `pens_drawn` present (box 2026-27 rows lacking `pens_drawn` are excluded).

**Models (pre-registered):** contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `pen1 = pens_drawn` (per +1 penalty drawn/game); box — Poisson GLM offset `log(rate60_prior × toi_prior / 60)`, challenger adds `pen1`. Three pre-registered looks under sample `nhl_pens_drawn_skater_fs_wf_2023_2026` (capacity check `existing 0, remaining 3`); 2,000-draw game-cluster bootstrap (seed 20261224); Holm across 3. Registered in `LOOK_LEDGER.jsonl` under round 513.

## Results (all numbers from `result.json`; independently recomputed in `verify_round513.py` — all checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Usable rows **14,235 / 387 games**; pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates Oct 7–20). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `pens_drawn` **0.238519**.
- **ΔBrier (challenger − baseline) = +0.0001062**, 95% CI **[−0.0002725, +0.0004872]**, bootstrap SE 0.0001916, normal p **0.580**, **Holm p 1.000**. Δlogloss = **+0.0002143** (also worse).
- Per-fold ΔBrier: 2024-25 **−0.0001382** [−0.0011740, +0.0009914]; 2025-26 **+0.0006373** [+0.0000509, +0.0012031] (significantly worse); 2026-27 **−0.0001111** [−0.0002767, +0.0000626]. Mixed, pooled CI crosses 0.
- Fitted residual β(`pen1`) per +1 penalty drawn/game, log-odds on over: **−0.1091** (2024-25), **−0.0934** (2025-26), **−0.0498** (2026-27). **All negative** — the opposite of the pre-registered positive direction.
- Descriptive by stat: points ΔBrier **−0.0000873** [−0.0006065, +0.0004188], n=5,317; SOG **+0.0003136** [−0.0001497, +0.0007942], n=4,958.
- Verdict: **no market edge** vs the closing bookmaker market; challenger not distinguishable from the calibrated baseline and the coefficient sign contradicts the hypothesis.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **−0.000008678**, 95% CI **[−0.00004961, +0.00003362]**, bootstrap SE 0.00002152, normal p **0.687**, **Holm p 1.000**.
- Coefficients β(`pen1`) per +1 penalty drawn/game, IRR: 2024-25 **+0.01033** (IRR 1.0104); 2025-26 **+0.00402** (1.0040); 2026-27 **+0.00505** (1.0051). All folds slightly positive (~+0.4–1.0% expected points per +1 penalty drawn/game) but tiny and pooled ΔLL CI crosses 0. Fold ΔLL/row: 2024-25 −0.0000219 [−0.0001077, +0.0000645]; 2025-26 +0.0000029 [−0.0000180, +0.0000233]; 2026-27 +0.0000060 [−0.0000576, +0.0000693].

Player shots on goal (`y_sog`, n=**99,766** / 2,772 games):

- Pooled mean per-row log-likelihood gain = **+0.00001127**, 95% CI **[−0.000000771, +0.00002320]**, normal p **0.0624**, **Holm p 0.187** (CI lower edge touches 0).
- Coefficients β(`pen1`): **−0.000557** / **+0.003430** / **+0.005683** (IRR 0.9994–1.0057); the 2024-25 fold is significantly *worse* than baseline (ΔLL/row −0.0000102 [−0.0000158, −0.0000043]), 2025-26 +0.0000291 [+0.0000074, +0.0000522], 2026-27 +0.0000436 [−0.0000420, +0.0001307]. No usable SOG signal.

## What this means

- Team penalty-drawing rate is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.0001062 (CI crosses 0, Holm p 1.000), and the residual sign is negative in all three folds — the wrong direction for the pre-registered hypothesis.
- In box scores `pens_drawn` is null for points (pooled ΔLL CI crosses 0, Holm p 1.000) and at best marginal for SOG (+0.0000113/row, raw p 0.062, Holm p 0.187, with a significantly negative 2024-25 fold). No effect survives multiplicity.
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `pens_drawn` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested next on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round513.py](score_round513.py), [result.json](result.json), [verify_round513.py](verify_round513.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_pens_drawn_skater_fs_wf_2023_2026` (3 looks, round 513).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team penalty-drawing rate (`pens_drawn`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `pens_drawn` to a calibrated market-logit baseline changed pooled Brier by +0.0001062 [95% CI −0.0002725, +0.0004872], Holm p 1.000 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238519; residual β per +1 penalty drawn/game negative in all 3 folds −0.1091/−0.0934/−0.0498, opposite the pre-registered positive sign), while on 99,766 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain −0.000008678 [−0.00004961, +0.00003362], Holm p 1.000) and only marginal for SOG (+0.00001127 [−0.000000771, +0.00002320], raw p 0.0624, Holm p 0.187, 2024-25 fold significantly worse); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
