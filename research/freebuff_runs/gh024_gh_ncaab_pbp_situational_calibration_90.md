# GH-024: NCAAB PBP situational calibration at 90%+

## Verdict

**INCONCLUSIVE**. The permitted derived inputs do not satisfy the mandatory F3 coverage gate, and the available PBP descriptors are realized same-game outcomes rather than pre-tip features. No edge, deployable fix, ROI claim, or `EDGE=True` claim is made.

## Coverage

- PBP source: `research/ideas/data_dig/clean/ncaab_espn_pbp_2026-11-01_2026-11-28.parquet`; 768,199 play rows, 1,498 games, 27 ET dates after excluding Nov 28-29.
- ET conversion used `America/New_York` from UTC event timestamps; no raw UTC `[:10]` join was used.
- Joined to `research/freebuff_runs/ncaab_legs.parquet`: 34,996 NOV legs across 1,149 games and 27 dates.
- Required F3 `quote_time_log` plus `results.jsonl` coverage was not present: required 15+ dates and 23k+ legs, observed 0 qualifying F3 panel.
- Translated-main-fair/synthetic ask rows were not used; the ask comparison uses the real-ask columns already present in the derived legs file.

## Diagnostic result

For the available NOV sample with raw model `p >= 0.90`, n=6,715, the raw probability hit rate was 0.9200 against mean p 0.9414. The gap was -0.0214 with date-clustered 95% CI [-0.0326, -0.0100]. Model Brier was 0.073835; real ask Brier was 0.070309. Fee-adjusted ask return was -2.333 cents per $1 payout.

The JSON contains descriptive splits by first-half event rate, early fouls, maximum first-half lead, and late-clock event rate. They cannot establish predictive value because each descriptor is computed from the same game's PBP after play began. Using them to score that game's pre-tip leg would be leakage.

## Reproducibility and limits

The analysis is implemented in `gh024_gh_ncaab_pbp_situational_calibration_90.py` and uses only derived parquet files. It does not open SQLite, call APIs, touch live processes, or use maker/synthetic-ask evidence. A valid follow-up requires historical pre-tip team/player PBP aggregates from prior games plus the complete F3 quote-time/results panel, then season/date walk-forward fits with isotonic and Venn-Abers calibration and date/game clustered bootstrap.
