# Model upgrade candidates (research only)

Nothing here is wired into live production models. A candidate may be proposed for wiring only if it shows
positive exact-cent-fee post-fee ROI with a game/date-clustered 95% CI lower bound > 0 on REAL Kalshi asks,
passes `verify_study_evidence.py`, and `blind_recompute.py` exits PROMOTE_OK.

## MU-001 — NBA YES stat-aware market calibrator (2026-12-16 ~23:10 PT)

- Code: `nba_yes_stat_calibrator.py`; outputs: `mu001/` (raw prediction CSVs, claims JSON, frozen-eval results, manifest with fitted coefficients).
- Motivation: in the frozen-evaluator audit of tonight's studies, FBQ-002 NBA YES kept-10% was the only leg-level cell with positive exact post-fee ROI (+0.28%, game CI [-0.09%, +0.67%]), on translated fair proxy prices. Its stat split is stable historically: REB/AST YES legs hit above the translated price, 3PT YES below.
- Method: walk-forward logistic recalibration of logit(price) with stat dummies (+ log line and a 3PT 0.5-line flag). Folds: train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26. Pre-registered selection: keep a leg iff calibrated p > price + ceil(0.07*p*(1-p)) fee. Forward holdout: fit on 2023-24..2025-26, score real Dec 1-16 2026 Kalshi NBA YES asks (0.80-0.98 band) from `fs_parlay_forward_legs.parquet`.
- Historical proxy OOS (platt_stat_line selected): n=21,875, Brier skill vs price +0.0100, pre-fee ROI +3.58%, exact post-fee ROI +2.09%, game CI [+1.61%, +2.68%]; 2024-25 +1.68% [+0.89%, +2.44%], 2025-26 +2.48% [+1.75%, +3.18%]; Bonferroni/BH significant within the 17-variant family.
- Real-ask forward holdout (platt_stat_line selected): n=422, Brier skill -0.0164, pre-fee -2.08%, exact post-fee ROI -3.45%, game CI [-7.30%, +0.07%]. platt_stat selected: n=607, post-fee -3.46% [-7.23%, -0.18%]. All NBA YES 0.80-0.98 forward legs: n=1,555, post-fee -2.54% [-4.53%, -0.59%].
- Why it failed: the historical REB/AST YES premium vs translated fair reverses on real Kalshi asks (forward gap vs ask: AST -2.59 pp, REB -1.57 pp, 3PT -0.54 pp, PTS +0.74 pp).
- Blind recompute: PROMOTE_OK on historical selected and both forward selected files (claims reproduce exactly). blind_recompute confirms the numbers, not the edge.
- Verdict: **NO EDGE / DO NOT WIRE.** Proxy-price lift does not transfer to executable Kalshi asks. Useful as a negative control: translated-fair results must not be promoted without a real-ask forward check.
