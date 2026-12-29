<!-- FBQ-822 reconciled v2 five-line verified summary; standalone because tracked MASTER_FINDINGS.md already has uncommitted edits -->
1. **Verdict: INCONCLUSIVE**; the isolated C11 BUM candidate lacks F1/F2 real-vig B1 and direct F3 market-price scoring, so the dual-baseline gate cannot be adjudicated.
2. The supplemental 2026 Kalshi panel has 16,868 real-quote sides across 2,375 games and 184 ET dates; MLB-specific Dec-2026 quote/results rows are zero.
3. The market-scored variant is C10 SELL-chain (despite upstream `p_model_bum` label): midpoint-minus-model Brier gain -0.02736 (date CI [-0.03127,-0.02333]); log-loss gain -0.07607 ([-0.08976,-0.06269]); selected taker ROI -8.21% (n=7,142).
4. Prior-BUM high-ask tail high-minus-low success is -0.70 pp (date CI [-2.32,+0.84] pp); no tail risk fix passed; no totals market-tail data or maker claim.
5. No translated_main_fair used; ET slate dates, exact taker fee, DNP exclusion, no DB writes/bets/APIs/secrets/live touches/git commit/push; full reconciliation in `fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2.md`.
