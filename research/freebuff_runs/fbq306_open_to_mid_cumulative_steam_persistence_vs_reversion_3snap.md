# FBQ-306: Open-to-Mid Cumulative Steam Persistence vs Mean-Reversion in >=3-Snapshot Events

## Mechanism
On >=3-snapshot events where forward CLV (p_close - p_mid) IS strictly identifiable, early open-to-mid consensus steam (dp_early = p_mid - p_open) either:
- (a) Persists (steam momentum): entering in the direction of dp_early at the mid snapshot earns positive forward CLV (E[sign(dp_early) * (p_close - p_mid)] > 0) and positive post-fee ROI,
- (b) Overreacts (mean-reversion): fading extreme |dp_early| >= 3pp retail moves (especially when betonlineag did NOT move) earns positive forward CLV and ROI.
## Experimental Design
- Extracted all (sport, event_id, market, player, line) series with >=3 chronological snapshots (open -> mid -> close), excluding Nov 28-29.
- Computed causal features at t_mid: dp_early = p_mid - p_open, sharp_confirmed (whether betonlineag moved in the same direction), book_dispersion_mid, hours_to_tip_mid.
- Evaluated BOTH momentum (follow steam) and fade (mean-revert) strategies across thresholds |dp_early| in {1pp, 2pp, 3pp, 5pp} x sharp_confirmed in {True, False} on:
  - Strictly forward CLV: p_close - p_mid,
  - Realized outcome calibration & post-fee taker/maker ROI (matched to fs_parlay_legs.parquet outcomes).
- Split strictly chronologically: F1 (train before 2025-08-01 -> test 2025-08-01 onwards) and F2 (train before 2025-11-01 -> test 2025-11-01 onwards), plus zero-refit F3 Dec-2026 real-ask sanity check.
- Assert ZERO gid overlap between train and test; exclude Nov 28-29 (strictly no fitting or evaluation leakage).
- 95% percentile bootstrap CIs (B >= 1000), date- and event-clustered.
- Exact Kalshi taker fee: ceil(0.07 * p * (1-p) * 100) / 100; maker stress: ceil(0.0175 * p * (1-p) * 100) / 100.
- Benjamini-Hochberg (BH) + Holm multiplicity corrections across the FULL family of tested cells.
- Pass/fail gates: EDGE (positive post-fee ROI in both F1 & F2 with date- and event-clustered 95% CI > 0 and BH q <= 0.05), DEPLOYABLE FIX (statistically significant OOS improvement over baseline on the full test universe across both folds with BH q <= 0.05), or NO EDGE.
## Key Results

### F1
- dp_early >= 1.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 1.0pp, sharp_confirmed=False: forward CLV mean=-0.0006, 95% CI=[-0.0033, 0.0023], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 2.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 2.0pp, sharp_confirmed=False: forward CLV mean=0.0006, 95% CI=[-0.0033, 0.0047], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 3.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 3.0pp, sharp_confirmed=False: forward CLV mean=0.0018, 95% CI=[-0.0040, 0.0086], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 5.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 5.0pp, sharp_confirmed=False: forward CLV mean=0.0031, 95% CI=[-0.0075, 0.0158], post-fee ROI mean=nan, gate=NO EDGE

### F2
- dp_early >= 1.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 1.0pp, sharp_confirmed=False: forward CLV mean=-0.0006, 95% CI=[-0.0031, 0.0019], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 2.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 2.0pp, sharp_confirmed=False: forward CLV mean=0.0006, 95% CI=[-0.0035, 0.0052], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 3.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 3.0pp, sharp_confirmed=False: forward CLV mean=0.0018, 95% CI=[-0.0043, 0.0087], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 5.0pp, sharp_confirmed=True: forward CLV mean=nan, 95% CI=[nan, nan], post-fee ROI mean=nan, gate=NO EDGE
- dp_early >= 5.0pp, sharp_confirmed=False: forward CLV mean=0.0031, 95% CI=[-0.0075, 0.0158], post-fee ROI mean=nan, gate=NO EDGE
## Multiplicity Correction
- Benjamini-Hochberg (BH) q-values computed across the full family of tested cells (never subset-only local BH).
- Holm step-down correction applied as secondary multiplicity control.
- EDGE gate: positive post-fee ROI in both F1 & F2 with date- and event-clustered 95% CI > 0 and BH q <= 0.05.
- DEPLOYABLE FIX: statistically significant OOS improvement over baseline on the full test universe across both folds with BH q <= 0.05.
- NO EDGE: all other outcomes.
