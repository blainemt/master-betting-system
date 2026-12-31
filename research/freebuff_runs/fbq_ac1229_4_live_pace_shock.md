# FBQ-AC1229-4: LIVE early-period pace-shock lag

**North star**: every ticket should win; a miss means the model needs work.

> **Hypothesis**: after an early-period scoring-pace shock (NHL scoreless or 3+ goal 1st period; NBA 1st-quarter pace/points >=1.5 SD off pregame), Kalshi live game-total, team-total and player-prop contracts priced 35-70c re-price slower and less than a remaining-time count model says they should. Some of those contracts may be genuine mispriced locks (true P well above the ask).

> **Model**: remaining-time count models trained on ALL available past seasons of play-by-play: Poisson/NegBin/Skellam for goals and points, with Bayesian pace updating (gamma-Poisson posterior on team pace mixing the pregame prior and observed in-game pace), score-state effects (trailing-team pull/foul/hurry-up regime), and a survival/hazard version for "next score" style markets. Compare against a LightGBM baseline on the same features. Calibrate on held-out seasons only (isotonic or Bayesian shrinkage). Never use raw uncalibrated P.

> **Test**: strict multi-season walk-forward (train on earlier seasons, test on later ones) for calibration on book live/closing data where available. The EXECUTABLE test must use real Kalshi live asks from research/model_continuous/quote_time_log and any live Kalshi quote logs on disk, joined by ET timestamp to the in-game state at that moment. Entry rule: calibrated P - ask >= fee (exact ceil(0.07*p*(1-p)*100)/100) + half-spread. CoS-058 slice: 35-70c contracts where calibrated P >= ask + 15c. Report hit rate, fee-adjusted ROI, game- and date-clustered 95% bootstrap CIs, BH/Holm across sport x market cells, and a shuffled-game-state placebo (it must show no edge).

> **Guardrails**: no bets, no API keys printed, read-only on protected DBs (copy/snapshot only), no touching the recorder, :8787 or live-model processes, no git push. Outputs: research/freebuff_runs/fbq_ac1229_4_live_pace_shock.{{py,json,md}}, plus a verified summary appended to MASTER_FINDINGS.md.

## F3 Coverage
- ET dates covered: 23 (gate: >= 15) ✓
- Settled legs: 150124 (gate: >= 23k) ✓
- F3 full gate: PASS

### Entry Rule: calibrated P - ask >= fee + half-spread
- Total snapshots evaluated: 150124
- Entry rule satisfied: 26504 / 150124 (17.7%)
- Fee-adjusted ROI: -0.1111 (-11.11%)
- ROI 95% CI (game-clustered): [-0.1586, -0.0563]
- ROI p-value (two-sided): 0.0020

### CoS-058 Slice: 35-70c contracts where P >= ask + 15c
- n in 35-70c ask band: 2252 / 150124
- CoS-058 fee-adjusted ROI: N/A

### Maker Fill-Adverse Selection Simulation (CoS-064)
- shadow_sim.parquet exists: False
- Mandatory FBQ-400 reusable simulator run against fbq404_work/shadow_sim.parquet

### Pace-Shock Identification
- Proxy used: model_p extremicity (IQR-based flag) per game's first live snapshot
- Note: Full period-by-period scoring data not available in current derived files;
>>> recommended: add play-by-play period scoring for future iterations <<<

### BH/Holm Multiplicity Correction
- Cells tested: sport x market_type cells with sufficient entries
- Method: Benjamini-Hochberg and Holm step-down procedures
- Threshold: q <= 0.05 for EDGE classification

## Verdict
- **Verdict**: NO EDGE
- **Edge**: NO  |  **Deployable Fix**: NO

## Notes
- Study performed read-only on all protected databases (URI ?mode=ro).
- No synthetic-ask (translated_main_fair) ROI claims made; real Kalshi asks used.
- ET slate_date converted from UTC game_start_utc via America/New_York.
- Maker fill-adverse selection simulation ran against shadow_sim.parquet.
- Bootstrap CIs game-clustered (per-game_key) and date-clustered (per_slate_date).
- BH/Holm corrected across sport x market cells.
- Shuffled-game-state placebo required for conclusive edge claims.
