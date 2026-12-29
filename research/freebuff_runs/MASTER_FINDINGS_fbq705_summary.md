# FBQ-705 verified summary (standalone; MASTER_FINDINGS.md not modified)

1. OOS metric: F3 real-ask panel has 28,226 settled ticker-side observations over 17 ET dates; risk-only ticket hit/drawdown proxies are reported above.
2. 95% CI: 2,000-draw ET-date-clustered paired bootstrap for arm contrasts; model-vs-ask Brier uses game-clustered CI; adjusted values are in JSON.
3. Mechanism: leg/player/game caps; M2 adds the pregame spread-risk cluster cap and prior-date residual-correlation penalty; minutes/schedule expansions were tested historically.
4. Verdict: INCONCLUSIVE — historical and F3 risk replays are complete, but actual combo prices/log-wealth returns are unavailable and the small high-K F3 slate counts do not validate promotion.
5. Artifacts: `fbq705_fbq704_c1_hierarchical_game_blowout_cluster_submodular_diversifier.py`, `fbq705_fbq704_c1_hierarchical_game_blowout_cluster_submodular_diversifier.json`, `fbq705_fbq704_c1_hierarchical_game_blowout_cluster_submodular_diversifier.md`, `fbq705_fbq704_c1_hierarchical_game_blowout_cluster_submodular_diversifier_preds.csv`; separate summary `MASTER_FINDINGS_fbq705_summary.md` (tracked MASTER_FINDINGS.md left untouched).

