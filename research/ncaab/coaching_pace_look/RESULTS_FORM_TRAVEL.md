# form_l3 (hot streaks) and fatigue_travel vs real pre-tip Kalshi asks — Dec 16 2026, ~3:55 PM PT

Paper only. No bets. Prereg: ../PREREG_FACTORS_VS_KALSHI_ASK.md. Same custody, coefficient rule (fit on 2024–26 finals),
seed 20261201 and 2,000 game-clustered bootstrap draws as RESULTS.md. Sign: candidate minus benchmark; negative = candidate better.

## Factor rebuild

- form_l3 was unscored at the 1:55 PM PT look because data/cbb/features.parquet stops at 2026-12-01, so December raw_margin
  (needed for prior-game residuals) was missing. Used research/ncaab/capture/forecast_scratch/features.parquet instead
  (the frozen model's own feature build from the forecast loop; snapshot copied before use).
- Check: scratch raw_margin and raw_total match data/cbb/features.parquet on all 26,842 overlapping games (0 mismatches).
- Reproduction vs frozen Nov 30 factor_frame: form_l3 0 mismatches / 20,480; coaching_pace 0 / 20,480.
- December coverage of form_l3 after rebuild: 96–98% of games most days (e.g. Dec 12: 100/102, Dec 15: 39/45), vs the
  incomplete earlier frame (Dec 12: 51/102, Dec 15: 6/45).
- fatigue_travel: frozen Nov 30 construction (fit_eval.build_travel, schedules + gazetteer), missing stays missing.
  Reproduction: 7 mismatches / 20,480, all 2027 games involving Green Bay, differences 0.7–3.6 miles (likely a schedule
  venue/coordinate revision since Nov 30). Same missing count (4,473). Small; noted, not corrected.
- Pipeline check: fatigue_rest spread re-scored through this path reproduces the recorded look exactly
  (+0.0124 [+0.0072, +0.0174], 6,749 contracts, 560 games, 14 dates, FAIL).

## Results

| Factor | Market | Role | Contracts / games / dates | c | adj − ask Brier [95% CI] | adj − ask log loss [95% CI] | adj − official Brier | vs-actuals slope [95% CI] | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| form_l3 | spread | primary | 6,738 / 559 / 14 | +0.067 | +0.0126 [+0.0073, +0.0180] | +0.0346 [+0.0201, +0.0497] | +0.0005 [-0.0011, +0.0020] | -0.016 [-0.113, +0.072] | FAIL |
| form_l3 | winner | primary | 1,022 / 511 / 13 | +0.067 | +0.0105 [+0.0015, +0.0193] | +0.0346 [+0.0121, +0.0581] | -0.0006 [-0.0024, +0.0012] | -0.060 [-0.154, +0.026] | NOT TRIGGERED (13 dates; no Dec 16 winner asks in sample) |
| form_l3 | total | secondary | 9,289 / 559 / 14 | +0.070 | +0.0051 [+0.0012, +0.0088] | +0.0113 [-0.0002, +0.0219] | -0.0006 [-0.0015, +0.0003] | +0.003 [-0.112, +0.111] | FAIL |
| fatigue_travel | spread | companion | 5,855 / 475 / 13 | +0.0005 | +0.0120 [+0.0065, +0.0173] | +0.0335 [+0.0183, +0.0483] | +0.0021 [-0.0005, +0.0045] | +0.0003 [-0.0008, +0.0015] | NOT TRIGGERED (13 dates) |
| fatigue_travel | winner | companion | 888 / 444 / 13 | +0.0005 | +0.0096 [+0.0012, +0.0180] | +0.0314 [+0.0104, +0.0528] | -0.0013 [-0.0037, +0.0009] | +0.0003 [-0.0008, +0.0015] | NOT TRIGGERED (13 dates) |

## Reading

- **form_l3 spread: FAIL** on the primary market at 14 dates. The form-adjusted spread is worse than the ask by about
  1.3 Brier points and is no better than the official model. The vs-actuals slope is ~0 and slightly negative, so the
  small positive continuation slope seen earlier does not repeat on this sample (CI includes 0). Confidence: high that
  form_l3 does not beat the spread ask here.
- form_l3 winner points the same way (worse than ask, CI above 0) but has only 13 dates, so it stays NOT TRIGGERED.
- **fatigue_travel: NOT TRIGGERED** (13 dates; missing coordinates drop ~85 games, and Dec 16 adds no travel-covered date).
  The fitted coefficient is ~0 (+0.0005 per mile), so the adjustment barely moves the official probability; both cells are
  worse than the ask with CIs above 0. Descriptive only until 14 dates.
- Nothing here beats the ask. No promotion.

Files: build_form_travel.py, factor_frame_form_travel.parquet, form_travel_build_check.json, score_form_travel.py, form_travel_results.json.
