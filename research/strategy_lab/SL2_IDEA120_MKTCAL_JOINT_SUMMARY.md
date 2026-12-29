# Exp 85 / IDEA-120: MKTCAL ticket joint vs ask product vs stored model_joint — DESCRIPTIVE (2026-12-01, ~14:10–14:25 PT)
No prereg. No builder or standing-order change. Frozen MKTCAL from Exp 83 (Beta 1.074585, 1.062138), train 11-06..11-20, no refit.
Exp 83 OOS included Nov 28; those train params do not. Nov 28–29 tickets are shown separately and were not used for the verdict.
Ticket = Exp 67 (ticker+side, last settlement, cash-outs excluded). Ticket-clustered bootstrap B 2000, seed 85.
Caveat: legs files and Exp 73 candles store only the traded-side ask, so a two-sided multiplicative devig (Exp 83: ask/(yes_ask+no_ask)) is impossible.
The "devigged-ask product" here is the **raw ask product**. Paired.jsonl ask fields include ask_now (659) and market_ask (373), which Exp 19b does not use.

## Coverage first
Round 225 `research/model_continuous/round_225/paired.jsonl`: 1,201 graded legs, 39 tickets, all settled, 0 cash-outs, all have per-leg asks.
Stored `model_joint` (typed_tickets): **38 of 39**. All 39 have settlement stake/pnl in the Exp 67 ledger.
That is not the earlier "2 tickets with model_joint and settlement dollars" cut; this is a recount, and the model_joint arm is not TOO THIN.
- Excl. Nov 28–29: 25 tickets (24 with model_joint), 2 wins, 6 nights (2026-10-28..2026-11-30), 62 games, **TOO SHORT**. n_legs: 23 are 16+, 2 are 6–15, 0 are ≤5.
- Barred, shown only: 14 tickets on Nov 28, 0 wins, 47 games.
Exp 73 join by ticket: 18 already in 225; 58 additional complete priced-binary tickets excl. barred (35 nights, 4 wins) but only 2 of those have stored model_joint. Combined excl. barred: 83 tickets, 39 nights, 6 wins, 355 games.

## Primary (round 225, excl. barred, 24 tickets with stored model_joint)
6 nights, 62 games, 2 wins, TOO SHORT. Fill-implied expected wins 2.08.
| Joint | Mean ticket log loss [95% CI] | Expected wins [95% CI] | E − actual (2) |
|---|---|---|---|
| ASK product | 0.1751 [0.0371, 0.3601] | 1.55 [0.74, 2.46] | −0.45 [−3.01, +1.47] |
| MKTCAL product | 0.1726 [0.0443, 0.3440] | 1.77 [0.88, 2.78] | −0.23 [−2.73, +1.70] |
| stored model_joint | 0.5073 [0.0231, 1.2057] | 0.87 [0.21, 1.80] | −1.13 [−4.27, +1.28] |

- MKTCAL − ASK: −0.0025 [−0.0201, +0.0109] (tie; CI covers 0).
- MKTCAL − MODEL: −0.3347 [−0.8707, +0.0287] (point favors MKTCAL, CI covers 0).
- The two wins (both 2026-11-21) have stored model_joint ≈ 0.004 against fill-implied p ≈ 0.24, which is why MODEL log loss is so high.
- 16+ band (23 tickets, 2 wins, same 6 nights): same qualitative result (MKTCAL − ASK −0.0048 [−0.0224, +0.0086]).
- 6–15 with model_joint is 1 ticket; uninformative.

**Win rule not met.** A tie with the ask product keeps the current standing-order basis (ask / fill-implied joint).

## Combined 225 + Exp 73 extras (ask vs MKTCAL; model_joint still thin outside 225)
Excl. barred: 83 tickets, 6 wins, 39 nights (2024-11-25..2026-11-30), 355 games, not TOO SHORT. Fill-implied expected 10.60.
- ASK LL 0.1754 [0.1095, 0.2568], E 9.25; MKTCAL LL 0.1774 [0.1126, 0.2576], E 9.66.
- MKTCAL − ASK: +0.0020 [−0.0036, +0.0068] (tie).
- By n_legs: ≤5 (18 tickets, 4 wins, 11 days, TOO SHORT) tie; **6–15 (31 tickets, 0 wins, 24 days) MKTCAL is worse: +0.0049 [+0.0021, +0.0090]**; 16+ (34, 2 wins, 12 days, TOO SHORT) tie.
Barred (15 tickets, Nov 28–29, 0 wins): MKTCAL also worse than ASK, +0.0067 [+0.0026, +0.0121]. Shown only.

**Verdict:** no win. MKTCAL does not beat the ask product (and on 6–15-leg tickets in the extended set it is worse). It does not beat stored model_joint with a CI that excludes 0. Keep the standing-order ask/fill-implied joint. Window for the model_joint arm is TOO SHORT (6 days, 2 wins). Confidence moderate on "no reason to switch," low on any ranking of MKTCAL vs ASK.
