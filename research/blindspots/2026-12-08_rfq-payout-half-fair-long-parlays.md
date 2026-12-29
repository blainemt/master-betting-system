# RFQ payout is ~half of fair on long parlays; placed legs hit exactly at the ask (2026-12-08)

Blindspots pass 80, 2:26 PM PT. Responsible: Bet Placer and Strategy Lab (ladder shape), Risk & Bankroll (EV bar), Codex Manager (builder gate). Confidence: high on the facts, moderate on extrapolating to future slates.

## Claim
1. On real tickets, the legs the builder picks hit at the Kalshi ask. The shrunk model p (p_adj) adds no information beyond the ask.
2. So a ticket's real expected return is about ask_joint × payout / stake. That ratio falls steadily with leg count: about 0.86 under 10 legs, 0.68 at 10-20, 0.55 at 20-35 and 0.49 at 35+.
3. The long ladder rungs (Dec 8 averaged 39.8 legs) lose about half their stake to the RFQ maker's discount, before leg vig matters at all. This explains standing target 3 (40+ leg alts 0 of 28) without any leg-dependence story. The price was about 0.5x fair from the start.

## Evidence (data/real_kalshi_combos.jsonl, read at 2:3x PM PT Dec 8, 779 rows)
- 485 unique graded legs (Dec 3: 389, Dec 4: 96) from fills that have a graded_complete missed_legs_final_regrade row. Voided legs are excluded.
  - All legs: hit .831 vs ask .833, hit − ask −0.3pp, game-cluster bootstrap 95% CI [−4.3, +4.4] (60 games).
  - p_adj < ask (n 311): hit .862 / ask .865 / p_adj .820.
  - p_adj ≥ ask (n 174): hit .776 / ask .777 / p_adj .818.
  - p_adj is .82 in both groups while the hit rate follows the ask (.86 vs .78). The model does not separate them; the ask does.
  - NBA p_adj ≥ ask: hit .562 vs ask .764 (n 16, 3 games). That is small, but it points the wrong way.
- Expected return if the ask is the truth, Σ(ask_joint × payout) / Σ stake, by slate: Dec 3 0.50 (30 tickets), Dec 4 0.67 (7), Dec 8 0.73 (5 so far), untagged older 0.65 (20).
- By leg count (62 fills): 1-9 legs median 0.89; 10-19 0.67; 20-34 0.56; 35+ 0.50.
- Dec 8 BAa has 0 same-game CBB pairs (cbb_pair_types all "single") and still prices at ask_joint × payout = 0.61. The discount is not the maker pricing correlation.
- Every Dec 4 and Dec 8 forced ticket has cal_use < ask + fee on 100% of legs. That is by construction (NHL NO cal_use = ask − 0.015 exactly), so cal_EV < 1 is mechanical and is not news. 40-55% of legs per ticket have p_adj below the ask: Dec 8 BAa 10/24, BBa 14/40, BCb 26/50, BFa 14/30, BGa 28/55.

## Reproduction
Python over a read of data/real_kalshi_combos.jsonl:
- Join accept_fill rows (placed) to missed_legs_final_regrade rows on order_id, with graded_complete True.
- A leg hits if (ticker, side) is not in missed_legs_final; skip voided legs.
- Bootstrap y − ask by (slate_date, game), 2,000 draws, seed 1.
- Ratio = ask_joint × payout_if_win / stake_allin.

## Money at stake
At the Dec 8 shape (5+ tickets at about $1.03 each, about 40 legs), the expected loss is about $0.27-0.50 per ticket from the price alone, so about $1.50-2.50 per day of a roughly $11 bankroll. The model has no leg-level edge to offset it. Every extra leg adds roughly 1.5-2% of maker discount.

## Concrete tests
1. Bet Placer / Strategy Lab: log ask_joint × payout / stake (call it fair_ratio) on every fill. Before accepting a quote, request RFQs for the same rung at 8, 15 and 25 legs, and report fair_ratio by leg count for each Dec 9 rung. Prefer the shortest leg set that reaches the target multiple. Pass condition: Dec 9 median fair_ratio ≥ 0.75.
2. Codex Manager: in build5, add the gate p_adj ≥ ask + fee per leg (standing order line 75). Re-score the 485 graded legs with logistic y ~ logit(ask) + (p_adj − ask), clustered by game. If the (p_adj − ask) coefficient's CI includes 0, as the table above suggests, state plainly that the CBB/NHL model has no edge vs the ask on placed legs.
3. Risk & Bankroll: replace raw model_joint with ask_joint (or cal_joint) as the EV basis in sizing and risk-of-ruin. Raw model_joint predicted 1.87 wins over 57 settled fills; actual is 0.
