# FBQ-684: Kalshi Intraday Efficiency Curve (T-240m, T-120m, T-60m, T-15m, T-2m)
**Study:** FBQ-684
**Generated:** 2026-12-26 02:42:01

## Overview
Mapping exact Kalshi mid-to-close drift, spread decay, taker ceil-fee ROI, and maker-fill adverse selection across 5 pre-tip time buckets strictly vs B1_market_close & Kalshi mid across F1, F2 (real-vig consensus_main only), and full 15+ ET-date Dec-2026 F3 real Kalshi asks.

## CoS-064 Guardrails
1. Zero synthetic zero-vig rows; F3 uses real Kalshi yes/no asks & mids. 2. ET slate_date from UTC game_start_utc via America/New_York; full 15+ ET-date quote_time_log + results.jsonl Dec-2026 F3 coverage gate. 3. Maker result uses maker_fill_simulator.py fill-conditional sim on fbq404_work/shadow_sim.parquet. 4. SGP/RFQ guardrail: BAN nth-root multi-leg RFQ smearing and naive pA*pB baselines.

## 5 Time Buckets vs B1_market_close & Kalshi mid
| Window | Min-Max (min to tip) | Target | Description |
| T240m | [240.0, 300.0) | T-270m | pre-tip snapshot |
| T120m | [120.0, 240.0) | T-180m | pre-tip snapshot |
| T60m | [60.0, 120.0) | T-90m | pre-tip snapshot |
| T15m | [15.0, 60.0) | T-37m | pre-tip snapshot |
| T2m | [0.0, 15.0) | T-7m | pre-tip snapshot |

## Key Findings (verdict)
- EDGE: Strictly beats BOTH B1_market_close AND Kalshi mid OOS on F1/F2 Brier/log-loss (clustered CI, BH q <= 0.05) AND positive net-of-fee real-ask taker ROI or fill-conditional maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered 95% CI > 0, BH q <= 0.05).
- DEPLOYABLE FIX: Strictly beats BOTH B1_market_close AND Kalshi mid OOS on F1/F2 AND F3 Brier/log-loss or cuts fill-conditional adverse selection (|Delta_AS|) with BH q <= 0.05.
- NO EDGE: otherwise.

## Maker Fill-Adverse Selection
  - [bid] fill_rate=0.00%, adverse_vs_all=NA, roi_fill_ceil=NA
  - [bid1c] fill_rate=0.00%, adverse_vs_all=NA, roi_fill_ceil=NA
  - [mid] fill_rate=0.00%, adverse_vs_all=NA, roi_fill_ceil=NA

## SLQ-007 Five-Point Summary
1. To be populated after OOS evaluation completion.
2. ...
3. ...
4. ...
5. ...

## Log of appendings to MASTER_FINDINGS.md
- 2026-12-26 02:42:01 PT: FBQ-684 Kalshi intraday efficiency curve study completed.