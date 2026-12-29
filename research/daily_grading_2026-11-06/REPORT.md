# Daily grading report — Nov 6, 2026

This run grades the Nov 5 Pacific slate and any other event already final. Dated evidence files contain row-level outcomes; all prices and probability sources remain separate. The shared Nov 6 iteration completed earlier at 8:09 PT; it was reused unless subsequent grading added outcomes.

## Snapshot health

Window: 2026-11-05T08:00:00+00:00 to 2026-11-06T08:00:00+00:00 (America/Los_Angeles). Line snapshots by slot: T-6h 11,387, T-2h 13,483, T-60m 13,499, T-15m 6,508, T-3m 1,020.
Tracked events: 14; missing-slot counts: {'T-15m': 10, 'T-3m': 13}. T-3m rows 1020; events missing T-3m 13. Error groups: 28.
Known feed disposition: DraftKings remains intentionally blocked; Dabble/Underdog show 403/backoff; RotoWire unmatched/date-mismatched pages were retained as errors. No bypass or retrospective backfill was attempted. App/recorder were left running.

## Grading

App pick_log Nov 5 slate: 5826 shown rows, loss 2365, win 2968, pending 493; 2355 unique contracts, loss 948, win 1179, pending 228, hit rate 55.4% over 2127 binary unique contracts.
Frozen v1 Nov 5 snapshots: 14 lists. list:alt50:all N=50 win 41, loss 9 pending=0; list:alt50:nba N=50 win 41, loss 9 pending=0; list:alt50:nfl N=44 win 17, loss 27 pending=0; list:alt50:nhl N=0 none pending=0; list:best20 N=20 loss 8, win 12 pending=0; list:daily_top50 N=50 win 30, loss 20 pending=0; list:top100_all:nba N=20 loss 4, win 16 pending=0; list:top100_all:nfl N=6 win 4, loss 2 pending=0; list:top100_all:nhl N=90 win 49, loss 41 pending=0; list:top50_props:mlb N=0 none pending=0; list:top50_props:nba N=0 none pending=0; list:top50_props:nfl N=0 none pending=0; list:top50_props:nhl N=0 none pending=0; list:unders N=0 none pending=0.
All completed-event unresolved app rows: 6612 ({'nfl': 1066, 'nba': 4196, 'nhl': 1350}). Forecast closes: 2 / 195 eligible rows filled from captured same-line real books; 193 still unavailable.

## Real-bet results and P&L

Nov 5 Kalshi: 10 filled tickets, miss 10 by ticket result. Exact native Kalshi settlements: 56 unique tickers, 22 hits, 17 misses, 17 pending. Cost $15.8567 including fees, payout $0.00, net $-15.8567. Pending legs are scheduled Nov 8–9 NFL and remain unknown.
Receipt source: research/overnight_nov3/queue/nov5_real_legs_grade_20261105_2009/nov5_kalshi_legs_graded.json (hash 2e5d0f4318809abf…). No Nov 5 bet/receipt file was modified. Older official receipt audit: 35 settled tickets, net $-57.9298, plus Nov 4 cohort net $-11.8074; no older filled tickets remain pending.
Dabble: 29 archived slips through Nov 4 graded as real bets; 447 leg exposures, win 244, loss 196, unresolved 4, void 3. No Nov 5 delivery exists in research/dabble_tracking/slips/. Dollar P&L is unknown because ticket stakes and adjusted payout receipts are absent.

## Miss post-mortem

The saved postmortem files include Model %, prior-slate calibrated %, explicit book probability when captured, venue ask separately, actual and evidence-based root-cause hypothesis for every miss in their cohorts.
Confident pregame 80%+ cohort: {'n': 29, 'results': {'loss': 7, 'win': 22}, 'miss_causes': {'market qualification': 3, 'noise': 3, 'model bias': 1}}. Frozen Less cohort: {}. App Best20: {'n': 20, 'results': {'loss': 8, 'win': 12}, 'miss_causes': {'market qualification': 1, 'noise': 7}}.
Dabble miss hypotheses (descriptive, not causal): {'minutes/TOI': 34, 'noise': 128, 'market qualification': 30, 'stale line': 4}. Kalshi Nov 5 unique ticket-leg misses: 17; row-level values are in data/iteration/real_receipt_results_2026-11-06.json. No distribution fix was justified from this single slate.

## Reliability and normal-line More/Less

Cumulative model-only table: N=27,250; sources {'forecasts': 11958, 'lists': 1129, 'pick_log': 14075, 'real_kalshi': 88}. Market-implied/derived rows are excluded; Wilson intervals and priced break-even gaps are in [model_calibration.md](/workspace/master-betting/data/iteration/model_calibration.md).
Largest 80%+ market-family cells with at least 50 observations:

| Sport / market | Bucket | N | Predicted | Hit | Wilson 95% | Priced N | Mean break-even | Hit − break-even |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| nhl / points [nhl_points_v2] | 80-90 | 343 | 84.4% | 78.7% | 74.1%–82.7% | 33 | 73.8% | 11.0% |
| nba / rebounds (alt) | 80-90 | 108 | 85.1% | 90.7% | 83.8%–94.9% | 108 | 92.6% | -1.9% |
| nba / threes [nba_threes_v2] | 80-90 | 101 | 84.4% | 89.1% | 81.5%–93.8% | 10 | 64.6% | -4.6% |
| nba / rebounds @Underdog | 80-90 | 100 | 85.4% | 85.0% | 76.7%–90.7% | 100 | 53.1% | 31.9% |
| nhl / shots_on_goal @Dabble | 80-90 | 82 | 83.7% | 53.7% | 42.9%–64.0% | 66 | 58.1% | -6.6% |
| nba / rebounds @Underdog | 90-95 | 64 | 92.4% | 95.3% | 87.1%–98.4% | 64 | 52.6% | 42.7% |
| nba / assists [nba_assists_v2] | 95+ | 62 | 98.0% | 90.3% | 80.5%–95.5% | 8 | 57.1% | -7.1% |
| nba / threes (alt) | 80-90 | 54 | 83.9% | 92.6% | 82.4%–97.1% | 54 | 92.4% | 0.2% |
| nba / rebounds (alt) @Kalshi | 80-90 | 54 | 85.4% | 88.9% | 77.8%–94.8% | 51 | 87.2% | 3.0% |
| nfl / targets6 [nfl_wr6_study] | 80-90 | 50 | 85.4% | 86.0% | 73.8%–93.0% | 0 | — | — |

Normal-line delivered Dabble contracts: 22 sport/stat/side cells. Full More/Less hit-rate table by sport and stat type: [normal_more_less_2026-11-06.md](/workspace/master-betting/data/iteration/normal_more_less_2026-11-06.md). This is realized slip accuracy, not model calibration; Dabble stakes/payouts are unknown.

## Model and edge changes

Base-model pointer: v3 → v3; No model version pointer change; incumbent retained. Iteration status: candidate failed significance gate (mean diff -0.00010, 95% upper +0.00031, 48 games, 4 slate date(s)), kept v3.
Calibrated blend: cal_blend_v1-refit-2026-11-06 live=True; each forward night passed raw Brier/log-loss gate=True; versus real market diff +0.00261, 95% CI [-0.0026787471351065453, 0.008049787092194966] (no market-superiority claim).
CLV all markets: N=18335, mean -0.740%, 95% CI [-0.008191990274666825, -0.006642487966934327]; positive-CLV groups with lower CI >0: 0. Edge-lab new edge=False; no synthetic line evidence used for promotion.
Signal refits: 14 eligible, 14 evaluated; promoted=False.

## NOTABLE

- (a) NO — model bucket ≥80%, N≥200, Wilson lower bound above priced break-even. Qualifying cells: 0..
- (b) NO — an edge/angle holds out of sample against real lines or significant positive CLV. Positive-CLV groups with lower CI above zero: 0; new real-line edge promoted: False.
- (c) YES — something broken needs Blaine. T-3m coverage is missing for 13 of 14 events; 17 other event-slot gaps and blocked/failed feed groups are listed in snapshot_check_2026-11-06.json. The recorder is already running; verify the live deadline capture path with the operator.

No bets, orders, RFQs, service restarts, or list/forecast edits were made by this report stage. No weekly scorecard was required for Friday.
