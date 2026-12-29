# Round 574 report — NBA opponent defensive-profile rates (opponent 3PA allowed, opponent defensive rebound percentage, opponent block rate) added to closing no-vig main-line prop probabilities

**Date:** 2026-12-28 PT (round started ~00:21 PT; report written ~00:45 PT)
**Sample id:** `nba_opponent_defense_profile_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary — full-season multi-season walk-forward on market-aligned NBA closing no-vig main-line prop panels.

## Strongest counterargument (read first)

The comparator is the sharp closing no-vig bookmaker consensus, **not a Kalshi ask and not an executable price**. The panel is reused and exposed (same 73,943-row / 1,297-game panel used by rounds 533, 536, 541–548, 552, 556–573). All prior additive-logit looks on this panel in rounds 556–573 were null or slightly worse, and the three opponent defensive-profile rates are public, slow-moving EWMAs (half-life 15 games) that the closing consensus clearly already sees. So a null is the base-rate expectation and proves nothing about Kalshi prices or any tradable edge. The result is a narrow negative calibration fact on a proxy panel only.

## What I tried

Three pre-registered additive-logit looks, each on the market-aligned single-market panel of `fs_nba_base.parquet` (sha256 `c19cd1c2…`; 73,943 rows / 1,297 games; seasons 2023-24 24,712, 2024-25 25,256, 2025-26 23,975; games 423 / 439 / 435; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255). Baseline per fold: `y ~ 1 + logit(nv_over) + line`, logistic MLE on that market panel's training seasons only. Folds: 2023-24 → 2024-25 and 2023-24 + 2024-25 → 2025-26.

Challenger per look: baseline plus one training-standardized factor (`data/nba_factors/player_features.pkl`, sha256 `d9ee10f7…`; 100% join coverage, 0 missing, 0 rows dropped; strictly prior as-of EWMAs over earlier team games, no target-game data):

1. **`look1_ot_opp3pa_rate`** — player_threes; opponent prior 3PA allowed per 100 possessions `ot_opp3pa_rate` (mean 35.8086, sd 2.2060).
2. **`look2_ot_dreb_pct`** — player_rebounds; opponent prior defensive rebound percentage `ot_dreb_pct` (mean 0.7509, sd 0.01638).
3. **`look3_ot_blk_rate`** — player_points; opponent prior block rate `ot_blk_rate` (mean 0.05590, sd 0.00708).

None of these three had been tested in any prior round (0 mentions across all `round_*/PREREG*.md` and `REPORT.md`), none is a column of `fs_nba_base.parquet` (verified from its 167-column schema), and none is in round 533's 78-column GBDT list. Ledger showed 0 prior looks on the sample id. PREREG was written before extraction and before any fit (`PREREG.md`; preflight counts added after the outcome-free extraction). No pre-fit correction was needed (all three columns have full coverage and nonzero variance).

## Results (exposed bookmaker-close-proxy calibration; NOT real Kalshi)

Baselines reproduce round 561 exactly on the rebounds and points market subsets (rebounds Brier **0.2466143**, LL **0.6863381**, hit **0.481956** vs mean baseline p **0.468812**; points Brier **0.2493183**, LL **0.6918006**, hit **0.486301** vs mean baseline p **0.483942**). The threes single-market baseline is Brier **0.2385577**, LL **0.6695400**, hit **0.457982** vs mean baseline p **0.459215**. All fits converged (0 clipped fits) with max |grad| **1.895e-12**.

| Look | Market / Factor | Test n / games | ΔBrier vs baseline [95% CI] | raw p | Holm p | Fold ΔBrier (1 / 2) | Slopes (fold 1 / 2) | Δlog-loss |
|---|---|---:|---|---:|---:|---|---|---:|
| 1 | threes / `ot_opp3pa_rate` | 11,507 / 873 | +0.00013659 [−0.00031165, +0.00054450] | 0.53873 | 1.000 | +0.00048914 / −0.00023776 | +0.121427 / +0.077418 | +0.00029586 |
| 2 | rebounds / `ot_dreb_pct` | 12,719 / 872 | −0.00000477 [−0.00004124, +0.00003130] | 0.78561 | 1.000 | −0.00001181 / +0.00000251 | −0.005585 / −0.011028 | −0.00000989 |
| 3 | points / `ot_blk_rate` | 12,957 / 874 | +0.00003911 [−0.00000444, +0.00008371] | 0.08496 | 0.25487 | +0.00006865 / +0.00000882 | −0.018035 / +0.002541 | +0.00007962 |

(ΔBrier = mean[(p_chal − y)² − (p_base − y)²], negative = challenger better; 2,000-replicate game-clustered bootstrap, seed base 20261274.)

- **All 3 looks are null.** Every 95% CI crosses zero; Holm p values are 1.000 / 1.000 / 0.25487 (α = 0.05). **No look meets the pre-registered shape criterion** (CI excludes 0 + Holm p < 0.05 + same fold sign + negative ΔBrier).
- Look 3 has the smallest raw p (0.08496) but its sign is **worse** (positive ΔBrier, challenger slightly worse in both folds), and the within-fold slopes differ in sign.
- Terciles (descriptive): look 1 hit over low/mid/high 0.44430 / 0.45196 / 0.47771 vs mean raw p ~0.4803–0.4822 (monotone-up hit gradient, but not significant and fold signs oppose); look 2 0.48066 / 0.47738 / 0.48784; look 3 0.48993 / 0.48276 / 0.48622. In every tercile the raw closing probability sits above realized over hit rate in looks 1 and 2; look 3 gap is small.
- **Verification:** independent local `verify_round574.py` re-derived counts, fold sizes, factor joins, baseline/challenger fits and predictions, Brier/log-loss arithmetic, bootstrap CI/raw-p, Holm and ledger rows: **288/288 checks PASS**.
- **Counts:** 37,183 pooled look-rows (11,507 / 12,719 / 12,957), **0 real-Kalshi comparisons**, 0 prospective legs, **0 held-out OOS**, 0 clock snapshots, **0 promotions**. Production left untouched.

## Date and queue checks

- Reliability refresh for 2026-12-27 already exists as `../round_572/2026-12-27_RELIABILITY_REFRESH.md` (reproduces the verified 5,020-side / 2,304-hit / 16-game table; 0 newly scored sides; re-checked in `date_checks_574.json`).
- Frozen live-clock paper test stays `blocked_no_eligible_join` (n=0, n_games=0, n_ask=0); no repeat source scan.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB p+ask capture stays sealed (not opened).
- No fresh settled real-Kalshi per-leg slice existed this round: at 00:39 PT on 2026-12-28 `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) has 0 `26DEC27` lines, `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 2026-12-27 06:43 PT) has 0 `26DEC27` lines, and `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) has 7,568 `26DEC27` pregame quote rows only.
- CURRENT 9 stays OPEN / WAITING (no unioned historical-tier ledger). CURRENT 10 stays OPEN / WAITING (no eligible live-clock capture). P1 is locked BLOCKED and was not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED.

## What to do next

1. Do **not** add `ot_opp3pa_rate`, `ot_dreb_pct` or `ot_blk_rate` as additive main-line closing calibration features. Do not rescore `nba_opponent_defense_profile_calib_fs_wf_2023_2026` (3 of 3 looks used).
2. Wait for a fresh settled Dec 27+ PT real-Kalshi slice (forward-tracker results or quote-log residual) and score frozen `engine/shadow_fixes.py` and served `model_p` prospectively; if none is settled at round start, pick the next genuinely new full-season walk-forward factor family on the same panel.
3. A genuine cross-book dispersion / open-to-close timing test still needs the 2026-27 `research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet` tape with an event→box-score outcome join first.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 remains locked BLOCKED and is never picked.

**Confidence:** high in the counts, fit arithmetic and verification; moderate in this slice-specific null claim; low in any general or tradable-edge claim.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA opponent defensive-profile rates (opponent prior 3PA allowed `ot_opp3pa_rate` on threes, opponent prior defensive rebound percentage `ot_dreb_pct` on rebounds, opponent prior block rate `ot_blk_rate` on points) added to market-aligned closing no-vig main-line logit baselines on 11,507 / 12,719 / 12,957 exposed bookmaker-close-proxy test rows across 873 / 872 / 874 games (panel 73,943 rows / 1,297 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.238558 / 0.246614 / 0.249318, with rebounds and points exactly reproducing round 561) — all 3 looks null, 0 promotions — look 1 ΔBrier +0.00013659 [−0.00031165, +0.00054450] (raw p 0.53873, Holm p 1.000; folds +0.00048914/−0.00023776; slopes +0.121427/+0.077418; Δlog-loss +0.00029586), look 2 ΔBrier −0.00000477 [−0.00004124, +0.00003130] (raw p 0.78561, Holm p 1.000; folds −0.00001181/+0.00000251; slopes −0.005585/−0.011028; Δlog-loss −0.00000989), look 3 ΔBrier +0.00003911 [−0.00000444, +0.00008371] (raw p 0.08496, Holm p 0.25487, worse sign; folds +0.00006865/+0.00000882; slopes −0.018035/+0.002541; Δlog-loss +0.00007962), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 1.895e-12, 288/288 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving opponent team EWMAs from the NS1 feature store and follow 14 null/worse additive-logit looks on this panel; the 2026-12-27 reliability refresh already exists in round 572 with 0 new sides and the frozen live-clock test stays n=0 — a narrow negative calibration fact on a proxy panel, not proof about Kalshi prices; confidence: moderate).
