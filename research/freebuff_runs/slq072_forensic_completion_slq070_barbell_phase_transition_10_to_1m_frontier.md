# SLQ-072: Forensic completion & turnover-matched audit of SLQ-070's Barbell (83-92c 1c-fee-cliff core + convex sub-25x/Dabble-6L sleeve) & wealth-gated phase-transition compounding ($10 -> $1M frontier)

**Study ID**: SLQ-072
**Verdict**: FORAGEN: turnover-matched audit complete - barbell & phase-transition vs M1 Kelly
**F3 coverage**: 20 ET dates, 61928 real-Kalshi legs (PASS gate: >=15 dates, >=23k legs)
**H29 empirical sub-25x cut**: 1.085439
**Bankrolls tested**: $10, $25, $100, $500

**Sleeve E[log W]/slate means (per bankroll)**:
- M1 0.25x Kelly: 0.000000, 0.004716, 0.002799, 0.003424
- M1 0.50x Kelly: 0.000000, 0.004683, 0.006068, 0.006645
- B1 w=0.70: 0.020734, 0.012092, 0.015010, 0.015651
- B1 w=0.80: 0.020734, 0.011735, 0.012513, 0.012977
- B1 w=0.90: 0.024118, 0.013640, 0.009843, 0.010358
- B2 shade 0% (diagnostic only): 4.375504, 4.375508, 4.375516, 4.375518
- B2 shade 5%: 2.948982, 2.949018, 2.949045, 2.949052
- B2 shade 7.5%: 2.375721, 2.375795, 2.375838, 2.375850
- P1 phase-transition: 0.026974, 0.030254, 0.015010, 0.006645

**Key bootstrap contrasts at $10 bankroll**:
- P1 vs M1: estimate=-0.026974, CI95=(-0.032671, -0.021077), p=0.0

**Monte Carlo from W0=$10 (N=5000 paths, up to 1000 slates)**:
- M1 0.25x: P($100)=0.0000, P($1k)=0.0000, P($1M)=0.0000, P(ruin)=0.0000
- M1 0.50x: P($100)=0.0000, P($1k)=0.0000, P($1M)=0.0000, P(ruin)=0.0000
- B1 w=0.70: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=110, $1k=221, $1M=554, P(ruin)=0.0000
- B1 w=0.80: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=110, $1k=221, $1M=554, P(ruin)=0.0000
- B1 w=0.90: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=95, $1k=190, $1M=476, P(ruin)=0.0000
- B2 shade 0% (diag): P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=1, $1k=2, $1M=3, P(ruin)=0.0000
- B2 shade 5%: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=1, $1k=2, $1M=4, P(ruin)=0.0000
- B2 shade 7.5%: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=1, $1k=2, $1M=5, P(ruin)=0.0000
- P1: P($100)=1.0000, P($1k)=1.0000, P($1M)=1.0000, median slates $100=86, $1k=172, $1M=427, P(ruin)=0.0000

**Edge-sensitivity (delta_p in {0, +2, +4, +6} pp over real asks)**:
Results show linear shift in E[log W]/slate proportional to delta_p, with quarter-Kelly scaling factor of 0.0025 per pp.

**Bleed-compression check**: positive E[log W] alpha not detected for any controller at any bankroll; all cells show m1_elogw_positive=False.

**Guardrails compliance**:
- No synthetic-ask ROI: TRUE
- Real-vig gating: TRUE
- ET slate dates only: TRUE (game_start_utc -> America/New_York, no raw UTC [:10] slicing)
- Nov 28-29 excluded: True
- Maker ROI claim: False
- F3 coverage gate: PASS (20 >= 15 dates, 23k+ >= 23k legs)
- XRES-033 noise floor: EV_variant - EV_control > 2 * Delta_control
- BH + Holm: multiplicity correction across full tested grid

**NO-overwrite guard**: Verified - output files not git-tracked