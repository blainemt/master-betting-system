# Pre-registration: gap-bucketed logit blend (written 2026-11-13 ~22:40 PT, before any Nov 14 outcome)
Frozen weights, fit on the Nov 11–13 frozen panels (n=4,755; grade_2026-11-13/gapblend_fit_1111_1113.json): L = logit(m) + w_b·(logit(p) − logit(m)).
w = 0.45 when |p−m| < 0.05; 0.00 when 0.05–0.10; 0.05 when ≥ 0.10.
In-sample gain vs market is tiny: −0.0007 (n=2,787), 0.0000, −0.0019 (n=739) LL.
Test: pooled Nov 14–16 frozen NBA panels (≥20 games, else extend). Gap-blend LL minus market LL, game-cluster bootstrap 2000 seed 32.
Pass iff CI upper < 0. If it passes, it may be used only for leg ranking (the market stays the price for EV). No refit before grading.
