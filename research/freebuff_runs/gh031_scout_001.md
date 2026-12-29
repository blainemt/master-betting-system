# GH-031 — Injury status-change and news-arrival features vs Kalshi ask drift

**Verdict: NO EDGE** · Research only · Walk-forward OOS · No bets, no trading APIs, no SQLite writes.

## Hypothesis

Quote snapshots taken after a starter is ruled out / after a news timestamp carry systematically different Kalshi ask probabilities than quotes taken before the information arrives. Encoding `injury_churn_6h`, `any_starter_out_at_quote`, `news_to_quote_minutes`, and `lineup_confirmed_flag` should reduce Brier/logloss vs the ask-anchored baseline out-of-sample.

## Data and guardrails

- **Quotes:** `kalshi_pregame_snapshots.parquet` (NBA pregame only; 3,028,906 rows total). Filters: spread ≤ 0.05, ask ∈ [0.05, 0.97], settled, ET slate_date 2026-12-03..12-27 → **528,345 legs / 14,965 tickers / 18 settled ET dates** (≥15-date gate met). Series present with finalized results: KXNBA3PT, KXNBAREB, KXNBAPTS, KXNBAAST (props only).
- **Outcomes:** `research/forward_tracker/results.jsonl`, finalized only (33,913 tickers). KXNBAGAME/KXNBASPREAD/KXNBATOTAL have **zero** finalized entries in this file, so team-market legs could not be settled and are excluded (documented, not imputed).
- **Injury/news (Tabularium-analog local archive):** `data/raw/nba_v2/injuries/*.json` — 179 readable timestamped snapshots, 18,123 athlete rows. ESPN statuses are sticky in-window (0 pure status changes; per-athlete injury_date never changes), so churn events are **injured-list presence flips** (athlete enters/leaves list between consecutive snapshots) unioned with status changes → **2,854 events**. Tabularium REST was not called (no secrets/API keys per hard rules); this derived archive is the local equivalent.
- **Features (as-of quote_time, `slate_date` = ET date of game_start):** `injury_churn_6h` (mean 2.04), `any_starter_out_at_quote` = contracted player Out at quote AND starter in box history (mean 1.05% of legs; raw player-Out 1.53%), `news_to_quote_minutes` = minutes since latest flip for either team (mean 728, capped 1440), `lineup_confirmed_flag` from `data/raw/lineups/runs/` started_at (mean 2.4% — near-degenerate post-slate scrape). Contracted player parsed from Kalshi code TEAM+initial+LASTNAME+jersey; DNP legs excluded via box (n=65).
- **odds_hist.db (read-only check):** `basketball_nba` prop_lines end **2026-04-12**; Dec-2026 rows = 0. The contemporaneous book-odds validation arm is therefore infeasible with local files and is reported as such (no numbers invented).
- **Fees:** exact taker `ceil(0.07·p·(1−p))`. No `translated_main_fair` rows. **No maker ROI claimed**; FBQ-400 `shadow_sim.parquet` adverse selection reported descriptively only (fill@L: E[y|fill]−E[y] = +2.13pp, n_fill=1,260/9,989; fill@L+1c: −0.33pp).

## Walk-forward design

Train ET 2026-12-03..12-10 (7 dates, 194,158 legs) → test ET 2026-12-11..12-27 (11 dates, 334,187 legs). Logistic recalibration on `logit(ask)` (ask-only baseline) vs baseline + each pre-registered feature and full model. Date-clustered bootstrap (B=1000) 95% CIs; BH/Holm over the 5-model grid; time-matched placebo (features permuted within ET-date × minutes-to-tip decile, 100 reps).

## Results (test, OOS)

| Model | Brier | Logloss | Δlogloss vs ask-only [95% CI] | BH q | Holm p |
|---|---|---|---|---|---|
| Raw ask | 0.136923 | 0.437710 | — | — | — |
| Ask-only recal. | 0.136849 | 0.437406 | ref | — | — |
| + churn_6h | 0.136862 | 0.437438 | +0.000033 [+0.000005, +0.000068] | 0.114 | 0.213 |
| + starter_out | 0.136849 | 0.437406 | −0.000000 [−0.000042, +0.000000] | 0.114 | 0.255 |
| + news_minutes | 0.136850 | 0.437408 | +0.000002 [−0.000016, +0.000065] | 0.367 | 0.587 |
| + lineup_flag | 0.136849 | 0.437406 | −0.000000 [−0.000010, +0.000004] | 0.483 | 0.587 |
| Full | 0.136862 | 0.437438 | +0.000033 [+0.000002, +0.000070] | 0.114 | 0.255 |

- **Every feature addition worsens or leaves unchanged OOS logloss.** The full model is *worse* by +3.25e-05 logloss / +1.36e-05 Brier; magnitudes (~1e-5) are economically zero and no test survives BH ≤ 0.05 or Holm ≤ 0.05.
- **Placebo null:** permuted-feature full-model logloss 0.437438 (mean) vs true-feature 0.437438 — no signal beyond ask.
- **Taker ROI:** recalibrated p never exceeds ask + fee breakeven (0 bets selected under either model); always-buy-contracted-side ROI = **−4.50%**. No positive ROI cell exists to disqualify.
- **Drift (descriptive):** mean |Δask| to next same-side snapshot is slightly higher just after news (≤30m: 0.0048, n=33,694) vs stale (>360m: 0.0034, n=311,466); medians are 0. This is a volatility fact, not a tradeable calibration gain — it does not survive into OOS proper scores.

## Verdict rationale

**NO EDGE.** The panel clears the coverage gates (18 settled ET dates, 528k legs, all four features have real variance except the lineup flag), the walk-forward is strictly chronological, and the pre-registered features fail cleanly: point effects ≈ 0 to slightly negative, multiplicity-adjusted p-values ≥ 0.11, placebo identical to true features, and no fee-clearing taker cell. The result is not merely under-powered — with 334k test legs, effects of economic size (≥1e-3 logloss) are excluded by the CIs.

Caveats for any revisit: (1) local ESPN injury archive is a Tabularium *analog* — true Tabularium news timestamps/lineup confirmations could sharpen event timing (current flips are snapshot-cadence-bound); (2) team-market (GAME/SPREAD/TOTAL) legs lack finalized outcomes in forward_tracker, so the test is prop-only; (3) `lineup_confirmed_flag` is near-degenerate in local data and effectively untested.

## Artifacts

- Script: `research/freebuff_runs/scout001_gh031.py` (Agent37 batch `0968db78e0704c139e9bdf2ae21266d8`, 8 GB, succeeded; inputs in `gh031_work/input_clean/`, ≤11 MB)
- Metrics: `research/freebuff_runs/gh031_scout_001.json`
- This report: `research/freebuff_runs/gh031_scout_001.md`
- `preds_csv_kept=False`; no tracked report overwritten; no git commit/push.
