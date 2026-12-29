# Round 575 report — NBA player skill-profile / split factors (prior 3PA share, padded free-throw percentage, back-to-back rebound split) added to closing no-vig main-line prop probabilities

**Date:** 2026-12-28 PT (round started ~01:45 PT; report written ~02:50 PT)
**Sample id:** `nba_player_skill_splits_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary — full-season multi-season walk-forward on market-aligned NBA closing no-vig main-line prop panels.

## Strongest counterargument (read first)

The comparator is the sharp closing no-vig bookmaker consensus, **not a Kalshi ask and not an executable price**. The panel is reused and exposed (same 73,943-row / 1,297-game panel used by rounds 533, 536, 541–548, 552, 556–574). Every additive-logit look on this panel in rounds 556–574 was null or slightly worse, and the three factors are public, slow-moving player-history summaries (cumulative shot profile, padded career FT%, shrunk prior B2B rebound split) that the closing consensus clearly already prices. `p_tpa_share` is also missing for 13.6% of 2023-24 rows (players with <200 prior minutes), so fold-1 training imputes 783 of 5,748 rows to z = 0 — that adds noise to the fold-1 slope, not signal. A null is the base-rate expectation and proves nothing about Kalshi prices or any tradable edge. The result is a narrow negative calibration fact on a proxy panel only.

## What I tried

Three pre-registered additive-logit looks, each on the market-aligned single-market panel of `fs_nba_base.parquet` (sha256 `c19cd1c2…`; 73,943 rows / 1,297 games; seasons 2023-24 24,712, 2024-25 25,256, 2025-26 23,975; games 423 / 439 / 435; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255). Baseline per fold: `y ~ 1 + logit(nv_over) + line`, logistic MLE on that market panel's training seasons only. Folds: 2023-24 → 2024-25 and 2023-24 + 2024-25 → 2025-26.

Challenger per look: baseline plus one training-standardized factor (`data/nba_factors/player_features.pkl`, sha256 `d9ee10f7…`; joined on `(gid, pid)`, all 73,943 panel rows kept, missing → z = 0 using training-season mean/sd only):

1. **`look1_p_tpa_share`** — player_threes; prior cumulative 3PA/FGA `p_tpa_share` (requires ≥200 prior minutes; mean 0.4480, sd 0.1616; overall missing 5.280% of threes panel = 911 rows; fold 1 train 783 imputed, fold 1 test 58, fold 2 train 841, fold 2 test 70; 128 test rows imputed overall).
2. **`look2_p_ft_long`** — player_points; padded prior free-throw percentage `p_ft_long` = (prior FTM + 100×0.78)/(prior FTA + 100) (mean 0.7815, sd 0.0455; 0 missing, 0 imputed).
3. **`look3_split_b2b_reb`** — player_rebounds; player-specific back-to-back per-minute rebound split `split_b2b_reb` (shrunk with k = 15, prior games only; mean −0.0064, sd 0.0795; overall missing 0.533% of rebounds panel = 102 rows; fold 1 train 96 imputed, fold 1 test 1, fold 2 train 97, fold 2 test 5; 6 test rows imputed overall).

None of these three had been tested in any prior round (0 mentions across all `round_*/PREREG*.md` and `REPORT.md`), none is a column of `fs_nba_base.parquet` (verified from its 167-column schema), and none is in round 533's 78-column GBDT list. Ledger showed 0 prior looks on the sample id. PREREG was written before extraction and before any fit (`PREREG.md`; preflight counts added after the outcome-free extraction). No pre-fit correction was needed.

## Results (exposed bookmaker-close-proxy calibration; NOT real Kalshi)

All three baselines reproduce prior rounds (threes exactly reproduces round 574 look 1; points and rebounds exactly reproduce round 574 look 2/3 and round 561). All fits converged (0 clipped fits) with max |grad| **1.895e-12**.

| Look | Market / Factor | Test n / games | Baseline Brier / LL / hit vs mean baseline p | ΔBrier vs baseline [95% CI] | raw p | Holm p | Fold ΔBrier (1 / 2) | Slopes (fold 1 / 2) | Δlog-loss |
|---|---|---:|---|---:|---:|---:|---|---|---:|
| 1 | threes / `p_tpa_share` | 11,507 / 873 | 0.238558 / 0.669540 / 0.457982 vs 0.459215 | −0.00000273 [−0.00002864, +0.00002582] | 0.87456 | 0.87456 | +0.00001559 / −0.00002219 | −0.007109 / +0.008378 | −0.00000518 |
| 2 | points / `p_ft_long` | 12,957 / 874 | 0.249318 / 0.691801 / 0.486301 vs 0.483942 | +0.00014546 [−0.00000460, +0.00029853] | 0.05797 | 0.17391 | +0.00019668 / +0.00009293 | −0.037768 / −0.012403 | +0.00029497 |
| 3 | rebounds / `split_b2b_reb` | 12,719 / 872 | 0.246614 / 0.686338 / 0.481956 vs 0.468812 | +0.00007312 [−0.00006282, +0.00020731] | 0.29885 | 0.59770 | +0.00013763 / +0.00000637 | +0.034485 / +0.011274 | +0.00015033 |

(ΔBrier = mean[(p_chal − y)² − (p_base − y)²], negative = challenger better; 2,000-replicate game-clustered bootstrap, seed base 20261275 → per-look seeds 20261276 / 20261277 / 20261278.)

- **All 3 looks are null, and two are nominally worse.** Every 95% CI crosses zero; Holm p values are 0.87456 / 0.17391 / 0.59770 (α = 0.05). **No look meets the pre-registered shape criterion** (CI excludes 0 + Holm p < 0.05 + same fold sign + negative ΔBrier).
- Look 2 has the smallest raw p (0.05797) but its sign is **worse** (positive ΔBrier, challenger slightly worse in both folds; both fold slopes negative). Look 3 is also worse in both folds (positive ΔBrier, slopes positive).
- Look 1 has opposite fold slopes (−0.0071 / +0.0084) and opposite fold ΔBrier signs; its ~13.6% 2023-24 missingness (imputed z = 0) makes the fold-1 slope noisy.
- Terciles (descriptive): look 1 hit over low/mid/high 0.43027 / 0.47245 / 0.47192 vs mean raw p 0.46337 / 0.49205 / 0.48907 (no monotone gradient; missing n=128 hit 0.4375); look 2 0.49155 / 0.48091 / 0.48645 vs raw 0.49983 / 0.50040 / 0.49963; look 3 0.48112 / 0.48171 / 0.48230 vs raw 0.49322 / 0.49406 / 0.49556 (tiny upward gradient, raw above realized in every tercile; missing n=6). In every tercile the raw closing probability sits above realized over hit rate.
- **Verification:** independent `verify_round575.py` (run on Agent37 because local MemAvailable was below the CoS-108 3 GiB floor) re-derived counts, fold sizes, factor joins, baseline/challenger fits and predictions, Brier/log-loss arithmetic, bootstrap CI/raw-p, Holm and ledger rows: **294/294 checks PASS** (`verification.json`).
- **Counts:** 37,183 pooled look-rows (11,507 / 12,957 / 12,719), **0 real-Kalshi comparisons**, 0 prospective legs, **0 held-out OOS**, 0 clock snapshots, **0 promotions**. Production left untouched. Off-box cost: $0.00042 scoring + $0.00022 verification (Agent37).

## Date and queue checks

- **Reliability refresh for 2026-12-28** is written as `2026-12-28_RELIABILITY_REFRESH.md` under this round folder (same 5,020-side / 2,304-hit / 16-game table as the 2026-12-27 and 2026-12-18 refreshes; 0 newly scored sides; outcomes not reopened; arithmetic checked in `date_checks_575.json`).
- Frozen live-clock paper test stays `blocked_no_eligible_join` (n=0, n_games=0, n_ask=0); no repeat source scan.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB p+ask capture stays sealed (not opened).
- **Fresh settled Dec 27 real-Kalshi slice appeared mid-round.** At PREREG time (~01:55 PT) `research/forward_tracker/results.jsonl` had 0 `26DEC27` lines. At 02:08 PT 2026-12-28 the file was updated and now has **1,578 `26DEC27` finalized settled lines** (and 0 `26DEC28`); `chalk_capture` `settled.jsonl` still has 0 `26DEC27` lines; `forward_tracker/log.jsonl` (mtime 17:11 PT Dec 27) has 7,568 `26DEC27` pregame quote rows. This slice was **not scored this round** (it appeared after PREREG and after the walk-forward fit; one focus per round). Recorded in `date_checks_575.json`.
- CURRENT 9 stays OPEN / WAITING (no unioned historical-tier ledger). CURRENT 10 stays OPEN / WAITING (no eligible live-clock capture). P1 is locked BLOCKED and was not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED.

## What to do next

1. **Next round: score the fresh settled `26DEC27` forward-tracker slice** (1,578 finalized lines at 02:08 PT Dec 28) under a fresh sample id with frozen `engine/shadow_fixes.py` zero-refit exposed diagnostics (FBQ-188 / FBQ-029 / GH-008 / etc., same design as rounds 549–551), or a quote-log residual slice if needed. Exposed diagnostics, not held-out OOS.
2. Do **not** add `p_tpa_share`, `p_ft_long` or `split_b2b_reb` as additive main-line closing calibration features. Do not rescore `nba_player_skill_splits_calib_fs_wf_2023_2026` (3 of 3 looks used).
3. A genuine cross-book dispersion / open-to-close timing test still needs the 2026-27 `research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet` tape with an event→box-score outcome join first.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 remains locked BLOCKED and is never picked.

**Confidence:** high in the counts, fit arithmetic and verification; moderate in this slice-specific null claim; low in any general or tradable-edge claim.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA player skill-profile / split factors (prior 3PA share `p_tpa_share` on threes, padded prior FT% `p_ft_long` on points, player-specific back-to-back rebound split `split_b2b_reb` on rebounds) added to market-aligned closing no-vig main-line logit baselines on 11,507 / 12,957 / 12,719 exposed bookmaker-close-proxy test rows across 873 / 874 / 872 games (panel 73,943 rows / 1,297 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.238558 / 0.249318 / 0.246614, exactly reproducing round 574/561) — all 3 looks null, 0 promotions — look 1 ΔBrier −0.00000273 [−0.00002864, +0.00002582] (raw p 0.87456, Holm p 0.87456; folds +0.00001559/−0.00002219; slopes −0.007109/+0.008378; 128 test rows imputed z=0), look 2 ΔBrier +0.00014546 [−0.00000460, +0.00029853] (raw p 0.05797, Holm p 0.17391, worse sign; folds +0.00019668/+0.00009293; slopes −0.037768/−0.012403; 0 imputed), look 3 ΔBrier +0.00007312 [−0.00006282, +0.00020731] (raw p 0.29885, Holm p 0.59770, worse sign; folds +0.00013763/+0.00000637; slopes +0.034485/+0.011274; 6 test rows imputed z=0), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 1.895e-12, 294/294 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving player-history summaries from the NS1 feature store and follow 15 null/worse additive-logit looks on this panel; `p_tpa_share` has 13.6% 2023-24 missingness; a fresh 26DEC27 forward-tracker slice of 1,578 settled lines appeared at 02:08 PT Dec 28 after PREREG and was not scored this round — a narrow negative calibration fact on a proxy panel, not proof about Kalshi prices; confidence: moderate).
