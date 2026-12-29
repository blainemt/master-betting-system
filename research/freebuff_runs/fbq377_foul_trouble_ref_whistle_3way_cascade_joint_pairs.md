# FBQ-377: Market-Anchored 3-Way Foul-Trouble & Referee-Whistle Cascade

Generated: 2026-12-23T15:40:13 | seed=3772026 | B=1000

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Data audit
- target legs (starter pts/reb NO): 11500 total across folds
- pair records: F1=155, F2=1280
- features: n_games=1284, n_finite_f_risk=1251

## 2. OOS folds (marginal target legs; top-decile subset metrics in m_top)
### F1 (test 2024-25)
- n=6197; brier model=0.255291603756451 base=0.2552920838175444 dBrier=-4.800610933866275e-07
  dBrier gid CI=[-0.000002, 0.000001] date CI=[-0.000002, 0.000001]
  dLogLoss=-9.734197512795199e-07 gid CI=[-0.000004, 0.000002] date CI=[-0.000004, 0.000002]
- roi_gid: roi=-0.14582144346253306 ci95=[-0.203825, -0.087952]
- roi_date: roi=-0.14582144346253306 ci95=[-0.198066, -0.093922]

### F2 (test 2025-26)
- n=5303; brier model=0.2538397807980553 base=0.2538351130514272 dBrier=4.667746628144181e-06
  dBrier gid CI=[0.000001, 0.000008] date CI=[0.000001, 0.000008]
  dLogLoss=9.416693017895941e-06 gid CI=[0.000003, 0.000016] date CI=[0.000003, 0.000016]
- roi_gid: roi=-0.08206516716876402 ci95=[-0.146360, -0.017215]
- roi_date: roi=-0.08206516716876402 ci95=[-0.141232, -0.019429]

## 3. Pair lift (top-decile F_risk games vs baseline)
### F1 F1 top: L=0.33479090395019623 n_pairs=4 p_adj=0.33479090395019623
### F1 F1 base: L=0.5609116276190814 n_pairs=54
- joint brier top=0.21441060502057396 ind=0.19332488150372223 dBrier=0.021085723516851736
### F1 F2 top: L=4.066812571985502 n_pairs=44 p_adj=4.0
### F1 F2 base: L=4.071244772647527 n_pairs=389
- joint brier top=0.7748982381265843 ind=0.17717353374512326 dBrier=0.597724704381461
### F2 F1 top: L=0.7684141911380985 n_pairs=9 p_adj=0.7684141911380985
### F2 F1 base: L=0.6004387375806692 n_pairs=56
- joint brier top=0.03775047629722688 ind=0.06393397130455257 dBrier=-0.026183495007325683
### F2 F2 top: L=3.993975988710432 n_pairs=45 p_adj=3.993975988710432
### F2 F2 base: L=4.168393279722805 n_pairs=381
- joint brier top=0.6527896918043934 ind=0.21993107696666905 dBrier=0.43285861483772425

## 4. Tests (BH/Holm over full family)
- F1|marginal_all|dBrier_gid: p=0.2947052947052947 est=-4.800610933866275e-07 q_bh=1.0 q_holm=1.0
- F1|marginal_all|dBrier_date: p=0.28771228771228774 est=-4.800610933866275e-07 q_bh=1.0 q_holm=1.0
- F1|marginal_all|dLogLoss_gid: p=0.3026973026973027 est=-9.734197512795199e-07 q_bh=1.0 q_holm=1.0
- F1|marginal_all|dLogLoss_date: p=0.26373626373626374 est=-9.734197512795199e-07 q_bh=1.0 q_holm=1.0
- F1|roi|roi_gid: p=0.5005 est=-0.14582144346253306 q_bh=1.0 q_holm=1.0
- F1|roi|roi_date: p=0.5005 est=-0.14582144346253306 q_bh=1.0 q_holm=1.0
- F1|F1|joint|dBrier_gid: p=0.6873126873126874 est=0.021085723516851736 q_bh=1.0 q_holm=1.0
- F1|F1|joint|dBrier_date: p=0.6713286713286714 est=0.021085723516851736 q_bh=1.0 q_holm=1.0
- F1|F1|joint|dLogLoss_gid: p=0.6963036963036963 est=0.10386511059658943 q_bh=1.0 q_holm=1.0
- F1|F1|joint|dLogLoss_date: p=0.6673326673326674 est=0.10386511059658943 q_bh=1.0 q_holm=1.0
- F1|F2|joint|dBrier_gid: p=1.0 est=0.597724704381461 q_bh=1.0 q_holm=1.0
- F1|F2|joint|dBrier_date: p=1.0 est=0.597724704381461 q_bh=1.0 q_holm=1.0
- F1|F2|joint|dLogLoss_gid: p=1.0 est=10.619258322113653 q_bh=1.0 q_holm=1.0
- F1|F2|joint|dLogLoss_date: p=1.0 est=10.619258322113653 q_bh=1.0 q_holm=1.0
- F2|marginal_all|dBrier_gid: p=0.998001998001998 est=4.667746628144181e-06 q_bh=1.0 q_holm=1.0
- F2|marginal_all|dBrier_date: p=0.996003996003996 est=4.667746628144181e-06 q_bh=1.0 q_holm=1.0
- F2|marginal_all|dLogLoss_gid: p=1.0 est=9.416693017895941e-06 q_bh=1.0 q_holm=1.0
- F2|marginal_all|dLogLoss_date: p=0.998001998001998 est=9.416693017895941e-06 q_bh=1.0 q_holm=1.0
- F2|roi|roi_gid: p=0.4975 est=-0.08206516716876402 q_bh=1.0 q_holm=1.0
- F2|roi|roi_date: p=0.4975 est=-0.08206516716876402 q_bh=1.0 q_holm=1.0
- F2|F1|joint|dBrier_gid: p=0.000999000999000999 est=-0.026183495007325683 q_bh=0.006993006993006993 q_holm=0.027972027972027972
- F2|F1|joint|dBrier_date: p=0.000999000999000999 est=-0.026183495007325683 q_bh=0.006993006993006993 q_holm=0.027972027972027972
- F2|F1|joint|dLogLoss_gid: p=0.000999000999000999 est=-0.0752540817050412 q_bh=0.006993006993006993 q_holm=0.027972027972027972
- F2|F1|joint|dLogLoss_date: p=0.000999000999000999 est=-0.0752540817050412 q_bh=0.006993006993006993 q_holm=0.027972027972027972
- F2|F2|joint|dBrier_gid: p=1.0 est=0.43285861483772425 q_bh=1.0 q_holm=1.0
- F2|F2|joint|dBrier_date: p=0.997002997002997 est=0.43285861483772425 q_bh=1.0 q_holm=1.0
- F2|F2|joint|dLogLoss_gid: p=1.0 est=8.361998257587762 q_bh=1.0 q_holm=1.0
- F2|F2|joint|dLogLoss_date: p=1.0 est=8.361998257587762 q_bh=1.0 q_holm=1.0

## 5. Gates
- EDGE=False DEPLOYABLE_FIX=False VERDICT=NO EDGE

## 6. F3 Dec-2026 zero-refit
- n=45 roi=None note=read-only ledger has no per-leg ask/bid/outcome fields for Dec-2026

## 7. Artifacts
- /workspace/master-betting/research/freebuff_runs/fbq377_foul_trouble_ref_whistle_3way_cascade_joint_pairs.json
- /workspace/master-betting/research/freebuff_runs/fbq377_foul_trouble_ref_whistle_3way_cascade_joint_pairs.md
