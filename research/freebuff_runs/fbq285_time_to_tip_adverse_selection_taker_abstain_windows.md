# FBQ-285 — Time-to-Tip Entry Windows: Where FBQ-253 Taker-vs-Abstain Selectivity Earns Positive Real-Ask Edge

**Verdict: NO EDGE**  
**Generated:** 2026-12-23T11:32:30.474925+00:00  
**Seeds:** 20261223; bootstrap B=1000; date- and gid-clustered 95% percentile CIs; BH + Holm across 130 tests.

## Hypothesis
FBQ-253's pure `TAKER vs ABSTAIN` selectivity (trade iff the conformal lower bound `p_low` clears the ask plus taker fee) beat static TAKER. This study tests whether conditioning that abstain rule on causal time-to-tip entry windows (`>12h`, `4-12h`, `1-4h`, `<1h`) separates profitable early/pre-tip entries from toxic stale-quote traps, and whether it interacts with FBQ-259 VETO30 dispersion.

## Data and method
- Read-only `data/odds_hist.db` via URI `?mode=ro` (prop_lines; NBA/NHL/NFL). `hours_to_tip = (commence_time - snapshot_ts)/3600`; 4 causal windows: `>12h`, `4-12h`, `1-4h`, `<1h`; Nov 28-29 excluded.
- Derived snapshot-window panel: 393,412 key-window-side rows. Per key-window-side: last snapshot in window (closest to tip) as the causal entry quote, consensus no-vig prob and cross-book dispersion; final `<1h` consensus for CLV.
- Legs: `fs_parlay_legs.parquet` zone panel exactly as FBQ-253 (`ask` and `p_prior` in [0.45, 0.80]); conformal gate model (`CatBoost + isotonic + one-sided 90% lower bound`) re-fit per fold with FBQ-253 seed; p_low = conservative lower bound.
- Entry matching: legs matched to odds_hist key-window-side on (sport, game date ET, market, player, line, side); side YES=over, NO=under. Zero gid overlap and strict chronological split asserted.
- Ask proxy per window: `ask_w = clip(window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup, 0.01, 0.99)`. Fees exact: taker `ceil(0.07*p*(1-p)*100)/100`.
- FBQ-253 abstain rule at window entry: trade iff `p_low - ask_w - fee_taker(ask_w) >= 0`. Time-agnostic comparator on the same opportunities: same rule at the leg's recorded ask.
- VETO30 interaction: abstain if window cross-book no-vig dispersion exceeds training-season sport q70. CLV = `(p_final - p_entry)*100`, fallback to leg fair when the exact-line final snapshot is absent.

## FBQ-253 reproduction (time-agnostic router on zone legs)
| Fold | zone n | router traded n | router ROI |
|---|---:|---:|---:|
| F1 | 118647 | 13445 | -1.16% |
| F2 | 117930 | 11583 | +0.21% |

## Sport x time-to-tip window results (FBQ-253 abstain rule at window ask)
### F1 test season
| Sport | Window | n_opp | n_traded | ROI | ROI date 95% CI | ROI gid 95% CI | BH q date | BH q gid | CLV (c) | CLV date 95% CI | Sharpe | VETO30 n | VETO30 ROI |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---:|
| NBA | >12h | 784 | 190 | +0.22% | [-0.1730, +0.1679] | [-0.1493, +0.1692] | 0.645 | 0.653 | +5.31c | [+4.5057, +6.1237] | -0.04 | 143 | +0.44% |
| NBA | 4-12h | 1264 | 259 | +5.02% | [-0.0824, +0.1686] | [-0.0951, +0.1762] | 0.412 | 0.412 | +4.49c | [+3.6083, +5.4899] | 1.77 | 184 | +2.75% |
| NBA | 1-4h | 188 | 16 | +17.05% | [+0.1587, +0.1806] | [+0.1587, +0.1806] | 0.004 | 0.004 | +3.16c | [+2.4539, +3.7036] | 54.66 | 10 | +14.77% |
| NBA | <1h | 37476 | 4201 | +0.13% | [-0.0230, +0.0252] | [-0.0228, +0.0276] | 0.633 | 0.628 | +0.00c | [+0.0000, +0.0000] | -0.34 | 2922 | +1.52% |
| NHL | >12h | 332 | 8 | +17.15% | [-0.3627, +0.7000] | [-0.3680, +0.7000] | 0.430 | 0.430 | +8.61c | [+5.6545, +10.9035] | 4.24 | 8 | +17.15% |
| NHL | 4-12h | 389 | 3 | +32.02% | [-1.0000, +1.0119] | [-1.0000, +1.0119] | 0.413 | 0.413 | +6.18c | [+4.8209, +8.0812] | 4.50 | 3 | +32.02% |
| NHL | 1-4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | 0 | NA |
| NHL | <1h | 3342 | 8 | +46.95% | [-0.4345, +1.0102] | [-0.3865, +1.0103] | 0.294 | 0.292 | +0.00c | [+0.0000, +0.0000] | 7.37 | 6 | +29.73% |
| NFL | >12h | 71 | 10 | +6.12% | [-0.4359, +0.8973] | [-0.4651, +0.8973] | 0.412 | 0.472 | +2.24c | [+1.9013, +2.7539] | 1.52 | 7 | +0.15% |
| NFL | 4-12h | 171 | 9 | -1.16% | [-1.0000, +0.8179] | [-0.7374, +0.6191] | 0.794 | 0.751 | +1.57c | [-0.3302, +2.9528] | -0.70 | 5 | -30.67% |
| NFL | 1-4h | 213 | 10 | +6.93% | [-0.0874, +0.2911] | [-0.0874, +0.2911] | 0.412 | 0.426 | -0.02c | [-0.0516, +0.0297] | 4.35 | 5 | -27.21% |
| NFL | <1h | 12150 | 811 | +10.79% | [+0.0225, +0.1939] | [+0.0266, +0.1849] | 0.016 | 0.016 | +0.00c | [+0.0000, +0.0000] | 5.08 | 507 | +12.23% |

### F2 test season
| Sport | Window | n_opp | n_traded | ROI | ROI date 95% CI | ROI gid 95% CI | BH q date | BH q gid | CLV (c) | CLV date 95% CI | Sharpe | VETO30 n | VETO30 ROI |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---:|
| NBA | >12h | 1288 | 370 | +11.73% | [+0.0191, +0.2090] | [+0.0226, +0.2138] | 0.040 | 0.036 | +6.12c | [+5.4032, +6.9745] | 4.93 | 332 | +9.46% |
| NBA | 4-12h | 2569 | 793 | +8.51% | [+0.0246, +0.1398] | [+0.0319, +0.1433] | 0.007 | 0.014 | +4.36c | [+3.7976, +4.8654] | 5.73 | 710 | +9.01% |
| NBA | 1-4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | 0 | NA |
| NBA | <1h | 42594 | 7051 | +0.97% | [-0.0102, +0.0299] | [-0.0101, +0.0312] | 0.382 | 0.356 | +0.00c | [+0.0000, +0.0000] | 0.49 | 6394 | +1.17% |
| NHL | >12h | 597 | 4 | -53.15% | [-1.0000, +0.4588] | [-1.0000, +0.4588] | 1.000 | 1.000 | +3.75c | [-0.4222, +7.3619] | -8.19 | 4 | -53.15% |
| NHL | 4-12h | 668 | 2 | -7.82% | [-1.0000, +1.0161] | [-1.0000, +1.0161] | 0.908 | 0.908 | +0.69c | [-0.0418, +1.4179] | 0.03 | 1 | -100.00% |
| NHL | 1-4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | 0 | NA |
| NHL | <1h | 3427 | 11 | +25.17% | [-0.4190, +0.8371] | [-0.3576, +0.8449] | 0.412 | 0.412 | +0.00c | [+0.0000, +0.0000] | 4.17 | 6 | -3.84% |
| NFL | >12h | 3223 | 192 | +12.19% | [-0.0513, +0.2651] | [-0.0581, +0.2787] | 0.174 | 0.205 | +1.94c | [+1.5231, +2.5004] | 3.59 | 126 | +15.56% |
| NFL | 4-12h | 4052 | 203 | +10.87% | [-0.0964, +0.2714] | [-0.0516, +0.2671] | 0.323 | 0.230 | +1.14c | [+0.8205, +1.5813] | 2.90 | 134 | +12.49% |
| NFL | 1-4h | 244 | 6 | +30.96% | [+0.2699, +0.3860] | [+0.2699, +0.3860] | 0.004 | 0.004 | -0.04c | [-0.0634, +0.0000] | 17.77 | 5 | +22.68% |
| NFL | <1h | 13992 | 838 | +15.30% | [+0.0685, +0.2377] | [+0.0589, +0.2370] | 0.004 | 0.007 | +0.00c | [+0.0000, +0.0000] | 7.53 | 570 | +15.37% |

## Time-conditioned vs time-agnostic abstain threshold (paired on matched opportunities)
| Fold | Conditioned n traded | Conditioned ROI | Agnostic n traded | Agnostic ROI | ΔROI | ΔROI date 95% CI | ΔROI gid 95% CI | BH q date | BH q gid | ΔLW date 95% CI |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| F1 | 5525 | +2.07% | 3380 | -1.29% | +3.36% | [+0.0118, +0.0567] | [+0.0117, +0.0555] | 0.007 | 0.014 | [+0.0000, +0.0000] |
| F2 | 9470 | +3.53% | 4007 | +0.73% | +2.79% | [-0.0019, +0.0588] | [+0.0032, +0.0575] | 0.094 | 0.051 | [+0.0000, +0.0001] |

## Gates and verdict
- **EDGE gate** (one sport x window with ROI date & gid CI>0, BH q<=0.05 in BOTH F1 and F2, positive CLV, n_traded>=50): **False**; cells: []
- **DEPLOYABLE FIX gate** (time-conditioned abstain beats time-agnostic router by >=+50 bps ROI in both folds, BH q<=0.05): **False**
  - F1 conditioned-vs-agnostic diff=0.0336 CI_date=[0.011789536029646129, 0.05666265279835407] CI_gid=[0.01171952701049193, 0.05547378532340002] q_bh_date=0.007 q_bh_gid=0.014 ok=True
  - F2 conditioned-vs-agnostic diff=0.0279 CI_date=[-0.0019073373186657872, 0.05884775200015333] CI_gid=[0.003197052335707182, 0.057472493893517766] q_bh_date=0.094 q_bh_gid=0.051 ok=False
- **F3 / Dec 2026:** Zero-refit Dec 2026 real-ask legs cannot be conditioned on time-to-tip: odds_hist.db has no pre-tip snapshots for Dec 2026 (max snapshot 2026-10-21). FBQ-253 F3 reference: TAKER n=774 ROI=+0.14%, DYNAMIC_ROUTER n_traded=253 ROI=+0.61%.
- **Multiplicity family size:** 130 tests (BH + Holm applied across all sport x window x fold cells, CLV, VETO30, and paired contrast).
- **Frozen evaluator headline cell F2|NFL|<1h:** n=838, hit=0.6467780429594272, brier=0.21901572725106694, one-contract post-fee ROI=0.1530090336477406.
- **Blind recompute:** result=PROMOTE_OK (split CLEAN); comparisons=[{'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'hit_rate', 'claimed': 0.6467780429594272, 'recomputed': 0.6467780429594272, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'brier', 'claimed': 0.21901572725106694, 'recomputed': 0.21901572725106694, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'roi_post_fee', 'claimed': 0.1529525101758417, 'recomputed': 0.1530090336477406, 'status': 'MATCH', 'diff': 5.6523471898911604e-05}, {'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}]

## Limitations
- odds_hist multi-snapshot (pre-tip) coverage starts Jan-2025 and is sparse in F1 (2024-25 test) and for the 1-4h window; F1 train season 2023-24 has zero multi-window snapshots, so no time-conditioned thresholds are fitted in F1.
- Historical asks are price proxies from consensus no-vig probabilities plus recorded Kalshi markup, not executable Kalshi order-book asks.
- p_low is replicated from FBQ-253's model (which uses leg-level ask/fair as features); when applied to an early window this is a model-feature caveat, not a trade-time quote.
- F3 Dec 2026 real-ask legs have no odds_hist pre-tip snapshots; time-to-tip conditioning cannot be evaluated there.
- VETO30 thresholds are training-season cross-book dispersion quantiles per sport; F1 train season has only <1h snapshots.

Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.
