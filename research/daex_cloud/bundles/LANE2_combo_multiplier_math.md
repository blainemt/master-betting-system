# Lane 2 — Kalshi combo-multiplier math: CLA-122 & CLA-123

PERSONALITY: The Strategist — sees how legs and combo payouts move together and builds only on what truly helps.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

Read COMMON_RULES.md first. Do NOT work on CLA-107 (re-quote timing knee); it is owned elsewhere.

CLA-122 — Protected Picks one-miss insurance value in large combos:
- Model an N-leg combo where Protected Picks legs survive one miss (define the insurance rule explicitly and state assumptions).
- Derive combo win probability with and without insurance under independence and under positive same-game correlation (Gaussian copula or beta-binomial shared factor).
- Compute the insurance value as the change in expected payout multiple and EV after fees, as a function of N, leg probability floor (75/80/85/90%), and number of protected legs.

CLA-123 — Weakest-leg detection before placement using model, sharp and live signals:
- Define a weakest-leg score combining calibrated model p, sharp no-vig p, model-minus-market gap, and uncertainty.
- Account for the RFQ fill haircut: observed median fill/fair around 0.405 on one Dec 26 wave; fills must be >= 60% of fair.
- Show how removing or replacing the weakest leg changes combo survival probability and the achievable multiple after haircut.

Deliver: REPORT.md, `combo_insurance.py`, `weakest_leg.py`, and small CSV/JSON tables from simulation (keep < 1 MB). Include sensitivity tables and clear caveats.
