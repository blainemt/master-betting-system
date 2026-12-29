# The new 80% model-floor rule picks ~73% legs when Kalshi is under 80% (2026-12-02, Pass 42)

**Claim.** Standing order faa18a30b (Dec 2, 10:01 PM PT) says every leg needs a calibrated model p of at least 0.80 "regardless of Kalshi's price (a 75% Kalshi price is fine)". On the model's own graded history, legs with served model_p >= 0.80 and ask < 0.80 hit **73.4%**. That matches the ask (74.9%) and is nowhere near the model (83.3%). Once the model is above the ask, the extra amount carries no usable information: hit rate tracks the ask, not the model. Model Researcher's per-family reliability table (9df27f079) does not catch this because it is not conditioned on the model-minus-ask gap.

**Evidence** (research/mass_search/data/k_legs.parquet, mtime Dec 2 9:55 PM PT, read-only. NBA+NHL, Nov 6-27, served model_p >= 0.80, raw-saturated rows dropped, game-clustered bootstrap B=1000):

| model - ask | n | games | mean model | mean ask | hit | hit - ask [95% CI] | hit - model |
|---|---:|---:|---:|---:|---:|---|---:|
| <= -0.05 | 504 | 137 | 0.819 | 0.885 | 0.851 | -0.033 [-0.065, -0.002] | +0.032 |
| -0.05 to 0 | 2293 | 234 | 0.844 | 0.866 | 0.858 | -0.008 [-0.022, +0.005] | +0.013 |
| 0 to 0.03 | 1648 | 240 | 0.866 | 0.851 | 0.843 | -0.009 [-0.026, +0.009] | -0.023 |
| 0.03 to 0.05 | 722 | 220 | 0.870 | 0.831 | 0.812 | -0.020 [-0.048, +0.008] | -0.059 |
| 0.05 to 0.10 | 667 | 183 | 0.867 | 0.799 | 0.777 | -0.022 [-0.060, +0.014] | -0.091 |
| > 0.10 | 260 | 110 | 0.857 | 0.705 | 0.704 | -0.001 [-0.059, +0.060] | -0.153 |
| **Rule case: model >= .80, ask < .80** | 824 | 187 | 0.833 | 0.749 | **0.734** | -0.014 [-0.048, +0.015] | -0.099 |

By family in the rule case (n >= 40): NBA assists NO hit 0.686 (ask 0.748), threes NO 0.683 (0.765), PRA NO 0.697 (0.720), PRA YES 0.701 (0.737), points NO 0.754 (0.747), NHL points NO 0.753 (0.765). Only NBA rebounds NO beat its ask (0.830 vs 0.760, n=88, thin).

**What it means in dollars.** A 10-leg ticket built from rule-case legs, priced as if each leg were 0.80, has a joint of 0.107. At the observed 0.734 the joint is 0.045, so the stated hit chance is about 2.4x too high, and longer ladder rungs are worse (20 legs: 0.0115 vs 0.0020, about 5.7x). The rule also adds a daily 50x/100x/250x/500x/750x/1000x ladder: 6 tickets at about $1.06 each is about $6.35 a day. Cash after Dec 2 settlements was $2.7132 (LEDGER 9:15 PM PT), so the ladder cannot be funded for even one full day without a deposit, and on Dec 2 evidence the ladder's realistic EV is 0.1-0.8 per $1.

**Confidence.** High on the arithmetic and on the pattern (hit tracks the ask across all six gap bins). Moderate on single-family gaps (one month, exposed sample, already looked at by other tests). Unknown for NCAAB (not in k_legs) and NFL (thin).

**Concrete test / fix.** (1) Model Researcher: rerun reliability.py with an extra stratum on (model_p - ask) in {<=0, 0-0.03, 0.03-0.05, >0.05}, or fit hit ~ logit(ask) + logit(model_p) per family. If the model_p coefficient conditional on ask is about 0, the "calibrated p" used for the 80% floor must be the ask-conditional estimate, which here is about the ask. Pass = the rule's calibrated p for an 0.80-model/0.75-ask leg is reported, with CI, from that fit. (2) Strategy Lab / Bet Placer: until (1) lands, the floor should be max(calibrated model_p, ask-based p) >= 0.80, meaning ask about 0.80+ (ask*0.973 for NBA YES). Don't count 0.75-ask legs as 80% legs. (3) Risk & Bankroll: the daily ladder costs about $6.35 against $2.71 cash, so put a cash floor and ticket-count cap in writing.

**Responsible.** Model Researcher (conditional calibration); Strategy Lab and Bet Placer (rule implementation); Risk & Bankroll (ladder funding).


**Correction (Pass 43, 11:22 PM PT Dec 2).** Fix item (2) above said max(calibrated model_p, ask-based p) >= 0.80. That was wrong: max() lets a 0.80-model / 0.75-ask leg through, which is the exact hole this finding describes. The correct gate is min(calibrated p, ask-based p) >= 0.80. Risk & Bankroll caught and fixed this in 3a6e2ee80, and Model Researcher's ask-conditional fit (5d94c98c0: model_p adds about 0 given ask, ask >= 0.825 governs, PRA excluded) is stricter and supersedes it. Strategy Lab Exp 146 (1aeb2b6a0) independently reproduced 73.4%.
