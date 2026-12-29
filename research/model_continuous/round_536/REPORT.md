# Round 536 report — full-season multi-season walk-forward discrete Negative Binomial count decomposition vs the panel's Gaussian/Poisson alt-line proxy and empirical prior (NBA player props, bookmaker-close proxy)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1), remaining item — **discrete count/copula decomposition** on the multi-season NBA player-props panel (`research/freebuff_runs/fs_nba_base.parquet`; bookmaker-close no-vig proxy, not Kalshi asks), walk-forward train 2023-24 → test 2024-25 and train 2023-24..2024-25 → test 2025-26.
**Status:** PARTIAL — **558,506 alt-line observations / 874 games** across 2 chronological folds scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions**.

## Strongest counterargument to this result (lead)

This does **not** test Kalshi. There are no Kalshi alt-line asks in this panel: the comparator `p_implied_*` is a **synthetic Gaussian (or Poisson for threes) alt-line shape built from the same closing bookmaker main-line no-vig probability** plus the player's prior SD — not a market alt-line price. So the test only asks whether a per-market Negative Binomial count shape anchored at that same main-line probability beats the panel's existing parametric shape on realized alt-line outcomes; it says nothing about beating a Kalshi alt ask after spread or fee. The panel is already-exposed historical data (rounds 533/535 used it for main-line GBDT tests), a fixed per-market dispersion ignores player-specific variance, role and minutes (which is why the sign flips by market: NB is better for assists/rebounds but worse for points), and the 558,506 alt-line rows are strongly dependent (13–14 rungs per player-market row; the 874 game clusters are the real unit). The registered looks are all null; the descriptive log-loss gain is metric-driven (NB is less overconfident near 1 on NO tails while slightly worse on Brier there), and the only "significant" win is an **unregistered** row-equal-weight sensitivity of −0.00018 Brier (p 0.024) that was not in the pre-registered gate. The honest takeaway is narrow: **for this fixed NB spec anchored at the closing main line, the registered alt-line Brier looks show no significant difference vs the panel's Gaussian/Poisson proxy in either fold; the fixed specification is closed as null on this panel.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled.
- **Fresh real-Kalshi slices checked before scoring and aborted for overlap / anchor reasons (0 outcomes opened):**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT has 10,775 newly settled tickers (incl. 4,310 NBA prop tickers Dec 18/21/22/23), but chalk_capture only records high-ask "chalk" rungs (ask 0.88–0.99; `ask` percentiles 0.88–0.99) and has no ~50% main-line rung, so a main-line-anchored count distribution cannot be anchored there. Not scored.
  - `research/model_continuous/quote_time_log` Dec 18–23, 2026 PT has 4,994 settled NBA prop tickers with two-sided ladders, but **4,994/4,994 (100%) appear in `research/forward_tracker/log.jsonl`**, and rounds 510/521 already scored the forward-tracker Dec 19/21/22/23 prop legs; round 534 additionally scored 353 of those tickers. Scoring it would violate the 2026-12-22 HARD RULE (>20% overlap with prior scored legs). Aborted before scoring; not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed the non-linear GBDT residual tests on NFL/NBA/NHL props (all null); round 534 completed the microstructure quote-shock test; round 535's lead names a fresh pre-registered discrete count/copula model as the remaining multi-season option. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_536/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md) (written before any outcome metric; one pre-scoring correction noted in the PREREG: the look ledger caps a sample id at 3 looks, so the NB-vs-prior contrast moved from a registered look to a descriptive contrast before any outcome was opened — the first script run stopped at `check_planned_looks` before reading the panel):

- **Panel:** `fs_nba_base.parquet` — **73,943 rows**, 1,297 games, 3 seasons: 2023-24 (24,712 rows), 2024-25 (25,256), 2025-26 (23,975); markets `player_points` 19,347, `player_rebounds` 19,146, `player_assists` 18,195, `player_threes` 17,255; one row per `(gid, pid, market)` at the main half-integer line (`line` 0.5–37.5, 0 integer lines); `actual` complete integer counts; `nv_over` complete; `over = 1(actual > line)` matches on 73,943/73,943 rows. Alt-line columns `alt_line_{side}_k`, `hit_{side}_k`, `p_implied_{side}_k`, `prior_hit_{side}_k` for YES k=1..6 and NO k=1..8; `hit_*` equals the actual-vs-alt-line comparison on 100% of scored rows.
- **Folds (strictly chronological, game-disjoint):** Fold 1 train 2023-24 (24,712 rows / 423 games) → test 2024-25 (25,256 rows / 439 games); Fold 2 train 2023-24..2024-25 (49,968 / 862) → test 2025-26 (23,975 / 435). Test rows = **49,231 rows / 874 games**; train/test and test-test `gid` sets disjoint (asserted and verified).
- **Challenger (discrete count decomposition):** per-market **Negative Binomial** count distribution (`P(X=x) = Γ(x+r)/(Γ(r)x!)·(r/(r+μ))^r·(μ/(r+μ))^x`) with mean μ solved so the main-line probability equals the recorded closing `nv_over` (bisection, max anchor error 3.19e-14), and dispersion shape r fitted by maximum likelihood of realized counts on the fold's training seasons only:
  - points: r = 5.8127 (fold 1) / 5.7028 (fold 2)
  - rebounds: r = 18.8079 / 18.8166
  - assists: r = 19.5154 / 20.9106
  - threes: r = 15.1596 / 15.9768
- **Alt-line long table:** 689,234 alt-line observations from the 49,231 test rows; complete-case scoring set **558,506** (YES 166,090; NO 392,416) / 874 games where `hit`, `p_implied` and `prior_hit` were all non-null; 130,728 dropped (129,296 YES — deep alt lines absent or no prior history; 1,432 NO).
- **Baseline A (panel shape proxy):** `p_implied_{side}_k` — Gaussian with player prior SD for points/rebounds/assists, Poisson for threes, from the same main-line `nv_over`.
- **Baseline B (empirical prior):** `prior_hit_{side}_k` — strictly-prior player empirical hit rate at the same cushion.
- **Registered looks (3, Holm; positive ΔBrier = NB worse):** NB vs proxy on (1) all alt-line rows, (2) YES alt rows only, (3) NO alt rows only. 2,000-draw game-cluster bootstrap (seed 20261236), raw p from bootstrap SD, Holm across 3.

## Results (bookmaker-close proxy; 558,506 alt-line rows / 874 games)

All numbers are round-536 metrics verified by `verify_round536.py` (**96/96 checks PASS**, `verification.json`). Positive ΔBrier = NB (challenger) worse than baseline. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (seed 20261236).

### Registered looks (3, Holm)

| Look | n | games | Brier NB | Brier proxy | ΔBrier vs proxy [95% CI] | raw p | Holm p |
|---|---:|---:|---:|---:|---|---:|---:|
| `nb_vs_proxy_all_alt_dBrier` | 558,506 | 874 | 0.109830 | 0.109867 | **−0.000038 [−0.000177, +0.000106]** | 0.603 | **0.974** |
| `nb_vs_proxy_yes_alt_dBrier` | 166,090 | 874 | 0.160323 | 0.160606 | **−0.000283 [−0.000663, +0.000072]** | 0.133 | **0.399** |
| `nb_vs_proxy_no_alt_dBrier` | 392,416 | 874 | 0.088459 | 0.088392 | **+0.000066 [−0.000117, +0.000253]** | 0.487 | **0.974** |

- All three registered looks have CIs crossing 0 → **no demonstrated difference vs the panel's Gaussian/Poisson proxy**.
- Descriptive paired **Δlog-loss** (not a registered look): pooled **−0.003348 [−0.004186, −0.002549]** (NB better), YES −0.000581 [−0.002090, +0.000820] (null), NO **−0.004519 [−0.005664, −0.003431]** (NB better). This is a metric asymmetry: NB is less overconfident near 1 on NO tails (pooled NO hit 88.23%, mean NB 87.35% vs proxy 88.78%) while Brier is flat-to-slightly-worse there.
- Descriptive **NB vs empirical prior** (all alt rows): ΔBrier **−0.008150 [−0.008780, −0.007536]** (p 1.05e-139; Brier NB 0.109830 vs prior 0.117980; LL 0.344995 vs 0.410729). Proxy vs prior is similar (−0.008113 [−0.008714, −0.007526]), so both parametric shapes beat empirical prior history, and neither beats the other significantly on the registered looks.

### Descriptive slices

**Per market × fold (ΔBrier NB − proxy; CI excludes 0 where shown):**

| Market | Fold 1 ΔBrier [CI] | Fold 2 ΔBrier [CI] | Direction |
|---|---|---|---|
| assists | −0.000802 [−0.001050, −0.000556] | −0.000787 [−0.001027, −0.000548] | NB better both folds |
| rebounds | −0.000903 [−0.001163, −0.000638] | −0.000732 [−0.000997, −0.000467] | NB better both folds |
| points | **+0.000666 [+0.000159, +0.001147]** | **+0.001658 [+0.001137, +0.002210]** | NB worse both folds |
| threes | −0.000027 [−0.000108, +0.000053] | −0.000064 [−0.000133, +0.000004] | null, NB marginally better |

Signs are **mixed across markets** (points significantly worse; assists/rebounds significantly better; threes null), so there is no consistent model-level improvement.

**By cushion (ΔBrier NB − proxy):** NB is better at shallow alt cushions and worse at deep tails — YES c1 −0.000617 [−0.000888, −0.000333], c2 −0.000892 [−0.001304, −0.000464], c3 −0.000360 [−0.000877, +0.000122], c4 +0.000108 [−0.000512, +0.000749], c5 +0.000689 [+0.000018, +0.001352], c6 +0.000450 [−0.000235, +0.001118]; NO c1 −0.000344, c2 −0.000506, c3 −0.000384, c4 +0.000037, c5 +0.000276 [+0.000041, +0.000508], c6 +0.000392 [+0.000174, +0.000612], c7 +0.000437 [+0.000221, +0.000644], c8 +0.000622 [+0.000425, +0.000819].

**Calibration by NB predicted probability band (n / realized hit / mean NB / mean proxy / mean prior):**

| Band | n | hit | mean NB | mean proxy | mean prior |
|---|---:|---:|---:|---:|---:|
| 0.50–0.70 | 111,580 | 0.6385 | 0.6256 | 0.6413 | 0.6324 |
| 0.70–0.80 | 89,825 | 0.7605 | 0.7501 | 0.7650 | 0.7481 |
| 0.80–0.85 | 45,708 | 0.8256 | 0.8255 | 0.8309 | 0.8097 |
| 0.85–0.90 | 48,974 | 0.8696 | 0.8754 | 0.8759 | 0.8551 |
| 0.90–0.95 | 60,190 | 0.9193 | 0.9263 | 0.9234 | 0.9060 |
| 0.95–1.00 | 202,083 | 0.9850 | 0.9871 | 0.9858 | 0.9806 |

In the 0.80–0.85 floor band NB is nearly perfectly calibrated (0.8255 predicted vs 0.8256 hit) where the proxy overstates by +0.53 pp; in 0.85–0.90 and 0.90–0.95 both overstate realized hit by ~+0.4–0.7 pp.

**Unregistered row-equal-weight sensitivity (94,080 row-sides / 874 games):** ΔBrier vs proxy **−0.000182 [−0.000343, −0.000023]**, raw p 0.0238; vs prior −0.007165 [−0.007843, −0.006523]. This small NB improvement is **not** a pre-registered look, is driven by giving each row-side equal weight instead of each alt-line observation (YES alt rows weight up; deep NO tails weight down), and does not meet the PREREG decision rule (registered look CI < 0 and Holm p ≤ 0.05 with consistent market × fold signs).

## Decision

- **No promotion.** No model, calibrator, blend, threshold or production file was changed. This is an exposed **bookmaker-close proxy** panel, not real Kalshi asks and not held-out OOS.
- PREREG decision rule: paper-only shape result requires a registered look with ΔBrier CI strictly below 0, Holm p ≤ 0.05, and consistent market × fold + row-equal signs. **Not met** (all 3 registered CIs cross 0; points are significantly worse in both folds). The fixed NB specification is **closed as null on this panel**.
- Counts: **558,506 exposed historical alt-line rows / 874 games** scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions**.

## What to do next

1. **Do not rerun this fixed NB spec on this panel.** Registered looks are null and market × fold signs are mixed (assists/rebounds better, points worse). The look ledger row family is closed at 3 looks under `nba_count_decomp_altline_fs_wf_2023_2026`.
2. **Only follow-up lead (needs a fresh pre-registered sample on real Kalshi alt asks):** the cushion pattern is consistent across sides — NB beats the Gaussian/Poisson proxy at shallow cushions (YES c1–c3, NO c1–c3) and loses at deep tails (NO c5–c8, YES c5). If revisited, pre-register it on fresh Kalshi NBA prop ladders with both-side asks (player-specific dispersion, one observation per row and game-clustered inference); this bookmaker-close panel cannot show an ask-minus-fee edge.
3. **Prospective post-Dec-23 real-ask shadow validation remains blocked** until `results.jsonl` has newly settled Dec 26+ dates; round 532 already scored Dec 25 PT. Check again next round for a post-Dec-25 settled increment.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked. The fresh chalk_capture Dec 18–25 chunk (10,775 settled tickers) remains unused by model_continuous for a count test because it has no main-line rung; a future small-cap test would need a pre-registered anchor from its own rung structure.

Files: [PREREG.md](PREREG.md), [score_round536.py](score_round536.py), [result.json](result.json), [verify_round536.py](verify_round536.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nba_count_decomp_altline_fs_wf_2023_2026` (3 looks, round 536).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward NBA player-props discrete Negative Binomial count-decomposition looks scored on 558,506 bookmaker-close-proxy alt-line rows / 874 games (folds 2023-24→2024-25 and 2023-24..24-25→2025-26; bookmaker-close proxy, not Kalshi asks) and 0 promotions; all 3 registered looks show no significant difference vs the panel's Gaussian/Poisson alt-line proxy — pooled ΔBrier −0.000038 [−0.000177, +0.000106], raw p 0.603, Holm p 0.974 (Brier NB 0.109830 vs proxy 0.109867), YES alt n=166,090 ΔBrier −0.000283 [−0.000663, +0.000072], Holm p 0.399, NO alt n=392,416 ΔBrier +0.000066 [−0.000117, +0.000253], Holm p 0.974; descriptive Δlog-loss pooled −0.003348 [−0.004186, −0.002549] favors NB, NB beats empirical prior ΔBrier −0.008150 [−0.008780, −0.007536], per-market×fold signs mixed (assists −0.000802/−0.000787 and rebounds −0.000903/−0.000732 NB better; points +0.000666/+0.001658 NB worse; threes −0.000027/−0.000064), unregistered row-equal-weight sensitivity −0.000182 [−0.000343, −0.000023], 96/96 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and null registered looks for this fixed specification; low in any general claim beyond the bookmaker-close proxy panel)
