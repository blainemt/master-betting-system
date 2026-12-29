# Exp 313 — Cross-Venue Sharp-Book (Pinnacle & FanDuel) vs Kalshi Pricing Dislocation & Lead-Lag

- **Spec SHA-256:** `44507aba34d62e1024decd7484b54e526b52a861d1cc30e245458edbef07b037` (hash-locked `exp313_spec.md`)
- **Coverage:** Pinnacle exact two-way matched = **298** (IS 175, OOS 123); FanDuel full-game NBA K+ matched = **1056** (IS 669, OOS 387).
- **IS-only FanDuel power de-vig:** `alpha = 1.03` (IS log-loss `0.44991 -> 0.44980`).
- **Formal OOS Verdict:** **0/24 WINNERS**, **0/24 LEAD_TOO_SHORT**.

## OOS Results Table (24 Formal Cells, Cent-Ceil Taker Fee)

| Cell | OOS n (g, d) | Hit | Ask | Book p | ROI ceil | ROI exact | Game 95% CI | Date 95% CI | BH q | Holm q | IS n / ROI | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|
| A1_PINN_YES_GE3c | 2 (2g, 2d) | 0.000 | 0.310 | 0.348 | -100.00% | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 0.000 | 0.000 | 5 / -51.22% | SIG_TRAP |
| A2_PINN_YES_GE5c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 1 / -100.00% | NO_EDGE |
| A3_PINN_NO_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| A4_PINN_NO_GE5c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| A5_PINN_NCAAB_YES_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| A6_PINN_NCAAB_NO_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| A7_PINN_PROP_YES_GE3c | 2 (2g, 2d) | 0.000 | 0.310 | 0.348 | -100.00% | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 0.000 | 0.000 | 5 / -51.22% | SIG_TRAP |
| A8_PINN_PROP_NO_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B1_FD_NO_BOUND_GE1c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B2_FD_NO_BOUND_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B3_FD_NO_DEVIG_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B4_FD_NO_DEVIG_GE5c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B5_FD_YES_DEVIG_GE3c | 163 (12g, 3d) | 0.742 | 0.750 | 0.795 | -5.83% | -5.21% | [-16.40%, +2.15%] | [-14.74%, -0.84%] | 1.000 | 1.000 | 322 / +0.25% | NO_EDGE |
| B6_FD_YES_DEVIG_GE5c | 50 (11g, 3d) | 0.800 | 0.773 | 0.831 | -3.60% | -3.02% | [-20.89%, +10.69%] | [-12.98%, +6.72%] | 1.000 | 1.000 | 118 / -0.99% | NO_EDGE |
| B7_FD_YES_PTS_GE3c | 63 (12g, 3d) | 0.635 | 0.707 | 0.752 | -14.84% | -14.30% | [-37.91%, -1.62%] | [-60.67%, -1.89%] | 0.168 | 0.462 | 84 / +0.64% | NO_EDGE |
| B8_FD_YES_3PT_GE3c | 44 (10g, 3d) | 0.886 | 0.822 | 0.867 | +5.55% | +6.22% | [-4.15%, +13.43%] | [-8.81%, +11.79%] | 1.000 | 1.000 | 100 / +1.31% | NO_EDGE |
| B9_FD_NO_PTS_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| B10_FD_NO_3PT_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| C1_FD_LEAD_YES_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| C2_FD_LEAD_YES_GE5c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| C3_FD_LEAD_NO_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| C4_FD_LEAD_NO_GE5c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA | NO_EDGE |
| C5_PINN_LEAD_YES_GE3c | 1 (1g, 1d) | 1.000 | 0.490 | 0.505 | +96.08% | +97.05% | [+96.08%, +96.08%] | [+96.08%, +96.08%] | 1.000 | 1.000 | 1 / -100.00% | NO_EDGE |
| C6_PINN_LEAD_NO_GE3c | 0 (0g, 0d) | NA | NA | NA | NA | NA | NA | NA | NA | NA | 1 / -100.00% | NO_EDGE |
