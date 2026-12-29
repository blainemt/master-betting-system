# R7-05 statistical survivor — GO rule NOT met

**SURVIVOR_NOT_GO. No live change.** NHL points median-price ROI is +20.55% [4.24%,35.07%], p=.0024, BH q=.0516 across all 24 R7 endpoints; 66 bets/47 games, 52 wins/14 losses, all Unders. Raw-book LL also survives at q=.0516.

**Fails GO:** fewer than 200 bets and 100 games; incremental LL versus calibration −0.0002101 [−0.0004781,+0.0000123], Brier −0.0001017 [−0.0002319,+0.0000045], both q=1. All 66 selected contracts overlap R5-03’s exposed historical selections. This is not independent replication or an incremental forecasting win.

Exact frozen policy/model: HYPOTHESES_R7.md (`4c5d006`), R7-05. Same-book/same-time other-player points-menu log weight sum, HHI, log count; ridge20 market-logit offset plus strike. Train 2023/2024 only, completed 2025 OOS. Actual lower observed median offered price; EV>=3%, probability gap>=3pp. 9,999 whole-game draws, seed20261533. No retuning.

No paired timestamp-safe current-live comparison or independent later-close evidence. No live promotion, paper GO or modification to frozen R5-03 replication. See RESULTS_R7.md and results_r7.json.
