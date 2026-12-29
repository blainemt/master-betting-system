# Round 573 report — NBA team style rates (prior offensive-rebound percentage, prior turnovers forced, prior free throws drawn) added to closing no-vig main-line prop probabilities

**Date:** 2026-12-27 PT (round started ~23:35 PT; report written ~23:50 PT)
**Sample id:** `nba_team_style_rates_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary — full-season multi-season walk-forward on the NBA closing no-vig main-line prop panel.

## Strongest counterargument (read first)

The comparator here is the sharp closing no-vig bookmaker consensus, **not a Kalshi ask and not an executable price**. The panel is reused and exposed (same 73,943-row / 1,297-game panel used by rounds 533, 536, 541–548, 552, 556–572). All 13 additive-logit looks on this panel in rounds 556–572 were null or slightly worse, and the three team style rates tested this round are public, slow-moving EWMAs (half-life 15 team games) that the closing consensus clearly already sees. So a null is the base-rate expectation and proves nothing about Kalshi prices or about any tradable edge. The result is a narrow negative calibration fact on a proxy panel only.

## What I tried

Three pre-registered additive-logit looks on the pooled 4-market main-line panel (`fs_nba_base.parquet`, sha256 `c19cd1c2…`; 73,943 rows / 1,297 games; seasons 2023-24 24,712, 2024-25 25,256, 2025-26 23,975; games 423 / 439 / 435; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255). Baseline per fold: `y ~ 1 + logit(nv_over) + line`, logistic MLE on training seasons only. Folds: 2023-24 → 2024-25 (25,256 test rows / 439 games) and 2023-24 + 2024-25 → 2025-26 (23,975 / 435); pooled test **49,231 rows / 874 games**.

Challenger per look: baseline plus one training-standardized factor (`data/nba_factors/player_features.pkl`, sha256 `d9ee10f7…`; 100% join coverage, 0 missing, 0 rows dropped; strictly prior as-of EWMAs over earlier team games, no target-game data):

1. **`look1_t_oreb_pct`** — own prior offensive-rebound percentage `t_oreb_pct` (mean 0.247754, sd 0.023538).
2. **`look2_t_tov_forced`** — own prior turnovers forced per 100 possessions `t_tov_forced` (mean 13.243194, sd 1.062038).
3. **`look3_t_fta_drawn`** — own prior free throws drawn per 100 possessions `t_fta_drawn` (mean 21.834784, sd 1.693160).

None of these three had been tested in any prior round (0 mentions across all `round_*/PREREG*.md` and `REPORT.md`), none is a column of `fs_nba_base.parquet`, and none is in round 533's 78-column GBDT list. Ledger showed 0 prior looks on the sample id. PREREG was written before extraction and before any fit (`PREREG.md`; preflight counts added after the outcome-free extraction). No pre-fit correction was needed (all three columns have full coverage and nonzero variance).

## Results (exposed bookmaker-close-proxy calibration; NOT real Kalshi)

Baseline reproduced rounds 560–572 exactly: pooled test Brier **0.24483912283404635**, log-loss **0.6826341884460666**, over hit rate **0.4772399504377323** vs mean baseline p **0.4741990701627862** and mean raw closing p **0.4929559229120991**. All 7 fits converged (0 clipped fits) with max |grad| **8.77e-13**.

| Look | Factor | Pooled test n / games | ΔBrier vs baseline [95% CI] | raw p | Holm p | Fold ΔBrier (1 / 2) | Slopes (fold 1 / 2) | Δlog-loss |
|---|---|---:|---|---:|---:|---|---|---:|
| 1 | `t_oreb_pct` | 49,231 / 874 | +0.00000186 [−0.00001269, +0.00001552] | 0.84158 | 0.84158 | +0.00000428 / −0.00000069 | +0.007635 / +0.003234 | +0.00000286 |
| 2 | `t_tov_forced` | 49,231 / 874 | +0.00001669 [−0.00000975, +0.00004498] | 0.24888 | 0.56372 | +0.00003236 / +0.00000019 | +0.013753 / +0.000101 | +0.00003353 |
| 3 | `t_fta_drawn` | 49,231 / 874 | −0.00002221 [−0.00005788, +0.00001021] | 0.18791 | 0.56372 | −0.00001780 / −0.00002685 | −0.012715 / −0.013692 | −0.00004456 |

(ΔBrier = mean[(p_chal − y)² − (p_base − y)²], negative = challenger better; 2,000-replicate game-clustered bootstrap, seed base 20261273.)

- **All 3 looks are null.** Every 95% CI crosses zero; Holm p values are 0.842 / 0.564 / 0.564 (α = 0.05). **No look meets the pre-registered shape criterion** (CI excludes 0 + Holm p < 0.05 + same fold sign + negative ΔBrier).
- By market (descriptive): look 1 assists +0.0000158, points +0.0000044, rebounds −0.0000182, threes +0.0000066; look 2 assists −0.0000144, points −0.0000092, rebounds +0.0000062, threes +0.0000900; look 3 assists +0.0000020, points −0.0000273, rebounds −0.0000354, threes −0.0000271.
- Terciles (descriptive): no meaningful monotone hit gradient. Look 1 hit low/mid/high 0.48010 / 0.47449 / 0.47712 vs mean raw p ~0.4924–0.4936; look 2 0.48228 / 0.47586 / 0.47358; look 3 0.48119 / 0.47758 / 0.47294. In every tercile the raw closing probability sits above realized over hit rate (the known ~1–2 pp closing over-bias, unchanged).
- **Verification:** independent local `verify_round573.py` re-derived counts, fold sizes, factor joins, baseline/challenger fits and predictions, Brier/log-loss arithmetic, bootstrap CI/raw-p, Holm and ledger rows: **254/254 checks PASS**.
- **Counts:** 147,693 pooled look-rows (49,231 per look), **0 real-Kalshi comparisons**, 0 prospective legs, **0 held-out OOS**, 0 clock snapshots, **0 promotions**. Production left untouched.

## Date and queue checks

- Reliability refresh for 2026-12-27 already exists as `../round_572/2026-12-27_RELIABILITY_REFRESH.md` (reproduces the verified 5,020-side / 2,304-hit / 16-game table; 0 newly scored sides; re-checked in `date_checks_573.json`, table arithmetic verified).
- Frozen live-clock paper test stays `blocked_no_eligible_join` (n=0, n_games=0, n_ask=0); no repeat source scan.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB p+ask capture stays sealed (not opened).
- No fresh settled real-Kalshi per-leg slice existed this round: at 23:46 PT `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) has 0 `26DEC27` lines, `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 2026-12-27 06:43 PT) ends at `26DEC26` (0 `26DEC27` lines), and `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) has 7,568 `26DEC27` pregame quote rows only.
- CURRENT 9 stays OPEN / WAITING (no unioned historical-tier ledger). CURRENT 10 stays OPEN / WAITING (no eligible live-clock capture). P1 is locked BLOCKED and was not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED.

## What to do next

1. Do **not** add `t_oreb_pct`, `t_tov_forced` or `t_fta_drawn` as additive main-line closing calibration features. Do not rescore `nba_team_style_rates_calib_fs_wf_2023_2026` (3 of 3 looks used).
2. Wait for a fresh settled Dec 27+ PT real-Kalshi slice (forward-tracker results or quote-log residual) and score frozen `engine/shadow_fixes.py` and served `model_p` prospectively; if none is settled at round start, pick the next full-season walk-forward factor family on the same panel.
3. A genuine cross-book dispersion / open-to-close timing test still needs the 2026-27 `research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet` tape with an event→box-score outcome join first.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 remains locked BLOCKED and is never picked.

**Confidence:** high in the counts, fit arithmetic and verification; moderate in this slice-specific null claim; low in any general or tradable-edge claim.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA team style rates (own prior offensive-rebound percentage `t_oreb_pct`, own prior turnovers forced `t_tov_forced`, own prior free throws drawn `t_fta_drawn`) added to a pooled closing no-vig main-line logit baseline on 49,231 exposed bookmaker-close-proxy test rows / 874 games (panel 73,943 rows / 1,297 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199, exactly reproducing rounds 560–572) — all 3 looks null, 0 promotions — look 1 ΔBrier +0.00000186 [−0.00001269, +0.00001552] (raw p 0.84158, Holm p 0.84158; folds +0.00000428/−0.00000069; slopes +0.007635/+0.003234; Δlog-loss +0.00000286), look 2 ΔBrier +0.00001669 [−0.00000975, +0.00004498] (raw p 0.24888, Holm p 0.56372; folds +0.00003236/+0.00000019; slopes +0.013753/+0.000101; Δlog-loss +0.00003353), look 3 ΔBrier −0.00002221 [−0.00005788, +0.00001021] (raw p 0.18791, Holm p 0.56372; folds −0.00001780/−0.00002685; slopes −0.012715/−0.013692; Δlog-loss −0.00004456), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 8.77e-13, 254/254 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving team style EWMAs from the NS1 feature store and follow 13 null/worse additive-logit looks on this panel; the 2026-12-27 reliability refresh already exists in round 572 with 0 new sides and the frozen live-clock test stays n=0 — a narrow negative calibration fact on a proxy panel, not proof about Kalshi prices; confidence: moderate).
