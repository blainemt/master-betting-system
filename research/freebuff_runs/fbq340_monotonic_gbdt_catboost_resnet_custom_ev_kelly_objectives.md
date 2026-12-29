# FBQ-340: Diverse Model Family & Custom Objective Shootout
**Verdict:** EDGE
**Study:** FBQ-340 | **Seed:** 3402026 | **Bootstrap B:** 1000
**Excluded dates:** ['11-28', '11-29']
**Folds:** F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (Dec-2026 zero-refit)
**Groups:** ['NBA', 'NHL', 'NFL', 'POOLED']
**Families:** ['f1_mono_lgbm', 'f2_mono_cb', 'f3_resnet_mlp']
**Objectives:** ['o1_bce', 'o2_focal', 'o3_ev_kelly']
**Calibrators:** ['temperature', 'platt', 'beta', 'isotonic', 'venn_abers']
**Bands:** ['all', 'p>=0.80', 'p<=0.20', '0.40-0.60']
**Fees:** ['taker', 'maker_stress']

## EDGE Gate
EDGE cells: 33
  - f1_mono_lgbm/o1_bce/temperature/all/taker: F1 ROI=0.03763945555846815, F2 ROI=0.037721690795512026
  - f1_mono_lgbm/o1_bce/platt/all/taker: F1 ROI=0.0347398909871719, F2 ROI=0.03192831412541679
  - f1_mono_lgbm/o1_bce/venn_abers/all/taker: F1 ROI=0.03941200826785315, F2 ROI=0.018020768268636984
  - f1_mono_lgbm/o2_focal/temperature/all/taker: F1 ROI=0.03763945555846815, F2 ROI=0.037721690795512026
  - f1_mono_lgbm/o2_focal/platt/all/taker: F1 ROI=0.0347398909871719, F2 ROI=0.03192831412541679

## DEPLOYABLE_FIX Gate
DEPLOYABLE_FIX cells: 0
  No DEPLOYABLE_FIX cells satisfied the gate.

## F3 Dec-2026 Zero-Refit Sanity Check
  - NBA/f1_mono_lgbm/o1_bce/temperature: ROI=-0.0329, n=1532, CI95=[-0.0501, -0.0138]
  - NBA/f1_mono_lgbm/o1_bce/platt: ROI=-0.0331, n=1626, CI95=[-0.0475, -0.0134]
  - NBA/f1_mono_lgbm/o1_bce/beta: ROI=-0.0386, n=3545, CI95=[-0.0551, -0.0221]

## Top Ensembles (GBDT + ResNet-MLP)
Ensemble blend of best-performing GBDT (F1/F2) and ResNet-MLP (F3) cells under each objective/calibrator band.

