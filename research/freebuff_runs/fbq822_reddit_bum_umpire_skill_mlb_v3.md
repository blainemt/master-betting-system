# FBQ-822 v3: BUM-style umpire skill for MLB K / walk / total legs (coverage audit)

**Verdict: INCONCLUSIVE.** No EDGE, no DEPLOYABLE FIX, no ROI or EDGE claim.

## Strongest counterargument
The BUM-style umpire signal may be real but already priced: closing lines and the FBQ-529 zone feature (NO EDGE) cover the same plate-umpire channel. This study cannot test that, because the market side of the dual baseline does not exist for MLB in any local source. Any BUM result without it would be an outcome-only diagnostic, not a market edge.

## Dual-baseline inventory (read-only, verified 2026-12-27)
| Source | MLB rows / dirs | Result |
|---|---|---|
| `research/freebuff_runs/fs_parlay_legs.parquet` (949,971 rows) | sports NBA, NCAAB, NFL, NHL; MLB = 0 | no translated or real-vig MLB legs |
| `data/odds_api_historical/event_odds/sport=*` | nba, ncaab, ncaaf, nfl, nhl; no mlb | no MLB close/open lines |
| `data/odds_hist.db` (opened `?mode=ro`) | events and prop_lines: NFL, NBA, NHL only | no MLB B1 lines |
| `research/model_continuous/quote_time_log/log/manifest.jsonl` (544 snapshots) | NBA, NHL, NCAAB, NFL; MLB absent | no Dec-2026 MLB Kalshi quotes for F3 |
| `research/forward_tracker/results.jsonl` | no sport key | cannot assign MLB results |

Therefore:
- **F1/F2 real-vig B1_market_close (MLB):** unavailable. F1/F2 cannot be scored against the market.
- **F3 Kalshi mid/ask (MLB, 15+ ET dates, joined to results.jsonl):** unavailable.
- Real-vig `consensus_main` MLB rows: 0. `translated_main_fair` rows were not used (CoS-064 guardrail 1).
- Maker-ROI: not claimed. No fill-conditional simulation is required without a maker-priced claim. `shadow_sim.parquet` was not used for MLB.

## Pitch-level rebuild (prior run, reused)
Taken-pitch rows from the earlier BUM rebuild (`research/freebuff_runs/fbq822_work/takes_<season>.parquet`): 2023 = 374,385; 2024 = 366,873; 2025 = 368,845; 2026 = 371,385. Per-season BUM/CALL/SELL stability (prior run): shrunk BUM r 0.71, 0.69, 0.627; SELL r 0.543, 0.473, 0.425; CALL raw r 0.684, 0.612, 0.55 (2023-24, 2024-25, 2025-26). These are outcome-geometry diagnostics only; they reproduce the thread's direction, not its reliability level, and 2026 original pre-challenge ABS calls are not available.

## Pass/fail gate
- **EDGE:** fails. No B1 real-vig MLB baseline, no Kalshi-mid MLB panel for F3, no fee-adjusted MLB ROI.
- **DEPLOYABLE FIX:** fails. Dual-baseline predictive, calibration or risk improvement cannot be shown.
- **INCONCLUSIVE:** applies because coverage of both baselines is zero for MLB.

## What would change the verdict
1. An MLB real-vig close source (odds_api historical MLB close or equivalent) covering F1 2024-25 and F2 2025-26.
2. Dec-2026 MLB Kalshi quotes in quote_time_log, at least 15 ET dates, joined to results.jsonl for F3.
3. Plate-umpire assignments and original pre-challenge calls for 2026.

## Artifacts
- Audit script: `research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_v3.py` (lightweight, read-only, rc=0)
- Metrics: `research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_v3.json`
- OOS predictions: `research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_v3_preds.csv` (header-only: no rows, because no valid p_market, ask or outcome panel exists)
- Earlier FBQ-822 outputs (`fbq822_reddit_bum_umpire_skill_mlb.*`, `*_reconciled_v2.*`) were not modified.

## Safety
No SQLite write. `odds_hist.db` opened read-only only. No secrets or environment variables read. No bets, RFQs, or trading or live Kalshi calls. No recorder, daemon, port 8787 or live model touched. No git commit or push.

## Compute note
Local available memory was about 1-2 GiB during this run, below the 3 GiB control-plane floor. The audit read only three parquet columns and used no heavy joins. The BUM rebuild was not repeated, because it cannot change the verdict without the missing market data. A rebuild, if ever needed, should go to Agent37 per CoS-108.
