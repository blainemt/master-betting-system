# FBQ-157: NBA same-game high-correlation pairs vs SLQ-012 Kalshi RFQ same-game tax

Verdict: **NO EDGE**. One archetype (same-player PTS x 3PM) clears the 1.1348x hurdle in both folds on its joint-hit lift, but the only prices available for it are proxies, and the one executable-ask check (Dec 2026 alt-line panel) shows no lift.

Pre-registration: `fbq157_prereg.md` (sha256 in JSON `prereg_sha256`), written before the first run.
Code: `fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax.py`. Numbers: `fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax.json`. Preds: `fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax_preds.csv`.

## 1. Hypothesis
Some NBA same-game pair archetype has out-of-sample joint-hit lift J = P(A&B) / (P(A) P(B)) above 1.1348 = exp(0.1262) (SLQ-012 RFQ tax per pair) in both walk-forward folds, with cluster-bootstrap 95% CI lower bound above 1.1348.

## 2. Data
- `fs_nba_base.parquet`: 73,943 NBA main-line props, 1,297 games, 2023-10-24 to 2026-04-12. Checks: `over == (actual > line)` for every row (0 mismatches).
- Leg market proxy: no-vig `nv_over` (Over) or `1 - nv_over` (Under). Proxy, not an executable quote.
- Leakage: features are only pace_game, blowout_proxy (train-only terciles). Actual outcomes are used only as labels.
- `fs_parlay_forward_legs.parquet` NBA slice: 7,280 Kalshi-ask legs, Dec 1-16 2026, alt-line (`alt_dist`) legs. Used as a secondary zero-refit check only.
- The workspace's real Kalshi RFQ combo log (1,398 fill rows, read-only, under data/): fill-level records with `legs_file` pointers, no per-leg prices. Not used.
- No 2026-27 full season exists in `fs_nba_base`. Rows dated 2026-11-28/29 are not in any fold.

## 3. Folds (strict chronological, zero gid overlap)
- F1: train 2023-24 -> test 2024-25 (437-438 test games per variant)
- F2: train 2023-24 + 2024-25 -> test 2025-26 (434-435 test games)
- Pooled: F1 test + F2 test, each row scored by its own fold's model.
- Tercile cuts from train only. F1: pace top third >= 101.40, blowout bottom third <= 4.60. F2: pace >= 101.05, blowout <= 4.45.

## 4. Archetypes (24 pre-registered variants)
- (a) same-player cross-stat, 6 pairs x {OO, UU}: (PTS,REB), (PTS,AST), (PTS,3PM), (REB,AST), (REB,3PM), (AST,3PM).
- (b) teammates: scorer (top PTS line) x guard (top AST line, not the scorer); rebounders R1 x R2 as OU and OO.
- (c) opponents: top scorer of each team, one pair per game, OO and UU, each with conditions {none, pace top tercile, blowout bottom tercile, both}. "both" was skipped in F1 (test n < 50).

## 5. Results: joint-hit lift J, test season [gid-cluster 95% CI]

| Variant | F1 J [CI] | F2 J [CI] | Pooled J [CI] |
|---|---|---|---|
| a_ptstpm_OO | 1.5603 [1.5294, 1.5918] | 1.5773 [1.5427, 1.6142] | 1.5687 [1.5459, 1.5935] |
| a_ptstpm_UU | 1.4393 [1.4162, 1.4648] | 1.4650 [1.4395, 1.4897] | 1.4517 [1.4341, 1.4702] |
| a_ptsreb_OO | 1.1553 [1.1324, 1.1824] | 1.1588 [1.1331, 1.1855] | 1.1569 [1.1392, 1.1759] |
| a_ptsreb_UU | 1.1376 [1.1164, 1.1627] | 1.1389 [1.1163, 1.1620] | 1.1382 [1.1216, 1.1552] |
| a_ptsast_OO | 1.0677 [1.0401, 1.0946] | 1.0894 [1.0620, 1.1173] | 1.0781 [1.0588, 1.0970] |
| a_ptsast_UU | 1.0588 [1.0348, 1.0839] | 1.0784 [1.0531, 1.1040] | 1.0681 [1.0513, 1.0857] |
| a_rebast_OO | 1.1061 [1.0824, 1.1314] | 1.1188 [1.0923, 1.1464] | 1.1121 [1.0931, 1.1320] |
| a_rebast_UU | 1.0928 [1.0719, 1.1157] | 1.1013 [1.0794, 1.1244] | 1.0969 [1.0805, 1.1145] |
| a_rebtpm_OO | 1.0674 [1.0374, 1.0958] | 1.0685 [1.0365, 1.1018] | 1.0679 [1.0472, 1.0890] |
| a_rebtpm_UU | 1.0531 [1.0294, 1.0756] | 1.0524 [1.0276, 1.0774] | 1.0528 [1.0364, 1.0700] |
| a_asttpm_OO | 1.0558 [1.0273, 1.0836] | 1.0655 [1.0331, 1.0986] | 1.0604 [1.0395, 1.0837] |
| a_asttpm_UU | 1.0437 [1.0211, 1.0659] | 1.0506 [1.0258, 1.0761] | 1.0470 [1.0302, 1.0643] |
| b_scorer_guard_OO | 1.0560 [0.9774, 1.1333] | 1.0312 [0.9604, 1.1036] | 1.0437 [0.9911, 1.0956] |
| b_scorer_guard_UU | 1.0396 [0.9835, 1.0969] | 1.0273 [0.9652, 1.0904] | 1.0343 [0.9929, 1.0762] |
| b_reb_OU | 1.0757 [1.0101, 1.1453] | 0.9586 [0.8906, 1.0293] | 1.0181 [0.9692, 1.0669] |
| b_reb_OO | 0.9241 [0.8542, 0.9910] | 1.0449 [0.9689, 1.1198] | 0.9811 [0.9316, 1.0310] |
| c_OO_uncond | 1.0549 [0.9475, 1.1705] | 1.0636 [0.9671, 1.1547] | 1.0606 [0.9939, 1.1334] |
| c_OO_pace | 0.9730 [0.6984, 1.2387] | 1.0197 [0.8750, 1.1664] | 1.0074 [0.8814, 1.1247] |
| c_OO_blow | 1.0201 [0.8627, 1.1810] | 1.0733 [0.9419, 1.2147] | 1.0381 [0.9362, 1.1475] |
| c_OO_both | skipped (n<50) | 1.1343 [0.9143, 1.3694] (n=72) | n/a |
| c_UU_uncond | 1.0406 [0.9585, 1.1260] | 1.0654 [0.9669, 1.1621] | 1.0528 [0.9954, 1.1127] |
| c_UU_pace | 0.9771 [0.7383, 1.2000] | 1.0197 [0.8718, 1.1576] | 1.0071 [0.8885, 1.1249] |
| c_UU_blow | 1.0196 [0.8664, 1.1844] | 1.0995 [0.9179, 1.2994] | 1.0438 [0.9250, 1.1720] |
| c_UU_both | skipped (n<50) | 1.1505 [0.8930, 1.4400] (n=72) | n/a |

Hurdle 1.1348. Variants clearing it with gid-CI lower bound in BOTH folds: `a_ptstpm_OO`, `a_ptstpm_UU`. `a_ptsreb_OO` is close but fails: its gid-CI lower bounds are 1.1324 (F1) and 1.1331 (F2), both below the hurdle. Only its pooled CI clears (lower bound 1.1392). The date-clustered CIs for the PTS x 3PM variants are similar (`a_ptstpm_OO` F1 [1.5278, 1.5978], F2 [1.5448, 1.6133]).

## 6. Copulas (fit on train, scored on test)
Joint outcome = both legs hit. Independence = m_A x m_B.

| Headline variant | Fold | Indep joint log-loss | Best copula (train LL) | Best copula log-loss | Delta (copula - indep) |
|---|---|---|---|---|---|
| a_ptstpm_OO | F1 | 0.6626 | clayton (theta 1.95) | 0.6351 | -0.0274 |
| a_ptstpm_OO | F2 | 0.6736 | t (rho 0.72, nu 3, at grid bound) | 0.6428 | -0.0308 |
| a_ptstpm_UU | F1 | 0.7193 | gumbel | 0.6705 | -0.0488 |
| a_ptstpm_UU | F2 | 0.7223 | gumbel | 0.6709 | -0.0515 |
| a_ptsreb_OO | F1 | 0.5840 | gumbel | 0.5839 | -0.0001 |
| a_ptsreb_OO | F2 | 0.5835 | gumbel | 0.5829 | -0.0007 |

Copulas improve joint log-loss on the PTS x 3PM archetypes. The gain is small, and the PTS x REB gain is negligible. Every copula family gives nearly the same log-loss. The Student-t nu hit its lower grid bound (3).

## 7. Economics (PROXY ONLY)
- Proxy combo price a = min(0.99, m_A x m_B x 1.1348) (RFQ-tax proxy, not an observed quote). Taker fee = ceil(7 a (1-a)) / 100 per contract.
- Spec ROI formula, all rows, headline `a_ptstpm_OO`: F1 +17.9% (n=5,897), F2 +19.8% (n=5,573).
- Frozen evaluator, pooled headline (flat $1 stake): post-fee ROI +21.3%, cluster CI [0.1844, 0.2394], hit 0.348, n=11,470. Trade rule (`p_model >= proxy price`) selects every row.
- Proxy ROI cannot earn EDGE (pre-registered rule). It is recorded only to show the size of the gap a real quote would have to close.

## 8. Dec 2026 forward sanity (zero refit, executable Kalshi asks, alt-line legs)
- All NBA same-entity cross-market pairs: n=26,271 pairs, 72 games. Realized joint hit 0.6706 vs mean product of asks 0.6937. Ratio 0.9667 [0.9440, 0.9901].
- Same-player PTS x 3PM subset: n=4,740 pairs, 68 games. Ratio 0.9901 [0.9577, 1.0236]. Proxy RFQ-taxed combo ROI -14.5%.
- At executable asks, realized joint hits are at or below the product of asks. There is no evidence of a 1.135x lift. The panel is alt-line, so it is not a direct test of the main-line archetypes.

## 9. Multiplicity
- 298 tests: lift > hurdle, lift > 1, and copula-vs-independence per variant and fold, plus pooled hurdle tests. Bootstrap p-values are percentile-based.
- Benjamini-Hochberg q <= 0.05: 92 tests. Holm <= 0.05: 86 tests. Most of those are lift > 1 tests on the same-player archetypes.
- Headline `a_ptstpm_OO` lift > hurdle: BH q = 0.0 in F1, F2 and pooled.
- Frozen evaluator log: 26 FBQ-157 rows (24 variants + 2 headline slices), one per variant id. Log is append-only; the shared log also received rows from other studies during this run.

## 10. Verdict
**NO EDGE.**
- EDGE gate fails: no executable price exists for the lift-clearing archetype. The only evidence on executable asks (Dec 2026 panel) shows no lift.
- Blind recompute (`fbq157_work/blind_recompute_headline.json`): PROMOTE_OK on 12/12 scalar claims for `headline_selected_pooled`. This verifies arithmetic only. It does not make the proxy price executable.
- Verdict per variant: only `a_ptstpm_OO` and `a_ptstpm_UU` clear the hurdle in both folds with gid CI. Teammate and opponent archetypes do not clear it (CI lower bounds below 1.1348 in every fold).

## 11. Why it worked / failed
- Why the lift is real in-sample: PTS and 3PM share a mechanism. A made three adds 3 points and 1 three-pointer, so PTS over and 3PM over are linked by the scoring identity. This is the most likely source of the 1.44-1.58x lift. The mechanical link was not separated from genuine correlation (not tested).
- Why it failed: the 1.1348x hurdle is about a price, and we have no executable price for PTS x 3PM same-player combos. The proxy assumes the market prices the pair as independent and adds the RFQ tax. The sportsbook no-vig marginals (nv_over) are not the RFQ price.
- Why the others failed: PTS x REB is close (F1 CI LB 1.1324) and misses the both-folds rule. PTS x AST, REB x AST, and REB x 3PM are 1.04-1.12x. Teammate and opponent archetypes are about 1.0x with wide CIs (n < 900 test pairs per fold).

## 12. Limitations
- No 2026-27 full season in the base data. The Dec 2026 check is 16 days, alt-line only.
- Prices are no-vig proxies. There are no per-leg RFQ quotes for same-player PTS x 3PM in this workspace (the Kalshi RFQ combo log has fill-level rows with no per-leg prices).
- Copula MLE used a 20,000-row train subsample per fit (speed). Student-t nu hit the grid bound.
- Conditional archetypes (c_*_pace, c_*_blow, c_*_both) have small test samples (n=72-317 pairs).
- Lift vs tax: lift is compared with the 1.1348 hurdle directly. Economic value depends on the actual RFQ price, which was not observed.
- Pre-registration was written before the first run, and the analysis was not changed afterwards. The frozen-evaluator extraction was fixed, and the script was re-run deterministically with the same numbers (eval outputs reused, log not re-appended).

## 13. Five-line summary
1. Pooled OOS (F1+F2) joint-hit lift for same-player PTS x 3PM OVER is 1.5687 [gid CI 1.5459, 1.5935], above the 1.1348 SLQ-012 hurdle in both folds (F1 1.5603, F2 1.5773).
2. Mechanism is likely the scoring identity (3PM feeds PTS), not a hidden market tax; not separated from correlation.
3. Only proxy prices exist for the pair. The Dec 2026 executable-ask check shows realized/product 0.99 [0.96, 1.02] (no lift); proxy ROI is +21% and cannot earn EDGE.
4. Verdict NO EDGE; blind recompute PROMOTE_OK on arithmetic only; 298 tests, BH and Holm applied.
5. Artifacts: fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax.py, fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax.md, fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax.json, fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax_preds.csv, fbq157_prereg.md, fbq157_work/ (eval JSONs, per-variant preds).
