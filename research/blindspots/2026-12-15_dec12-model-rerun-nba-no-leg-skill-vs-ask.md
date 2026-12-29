# Dec 12 wave: model_rerun_nba p_best has no leg-level skill over the Kalshi ask on its own placed legs

Pass 151, Dec 15 2026, ~9:00 PM PT. Read-only Kalshi public API checks only.

## Claim
On the 6 Dec 12 Grok Bot tickets (research/live_snipe/dec12_gb, data/real_kalshi_combos.jsonl rows 1262-1267), the model probabilities stamped on the legs (model_rerun_nba_2026-12-12.json, plus 4 CBB "model" legs) score no better than the ask. The legs the model priced above the ask ("edge" legs) won fewer times than the model said they would. The tickets lost because of the legs, not because of bad luck on the combos.

## Evidence (re-derived this pass)
- All 6 combos are finalized with result NO on GET /trade-api/v2/markets/{ticker}, settled Dec 12 4:26-6:44 PM PT. Staked all-in: $1.0401 + 1.0457 + 1.0111 + 1.0213 + 0.9831 + 1.0213 = **$6.12, all lost**.
- Each ticket lost 5 to 9 legs: D12_50 lost 5 of 51, D12_100 6 of 57, D12_1000 9 of 51 (plus 1 scalar), D12_250 6 of 47, D12_750 6 of 48 (plus 1 scalar), D12_500 7 of 40. None came close.
- 217 unique leg tickets were all pulled from the API: 134 NO, 81 YES, 2 scalar. That leaves 215 graded unique legs.
  - Brier score: model 0.1214, ask 0.1208. The model is slightly worse than just using the price.
  - Legs with model_p > ask (n=105): 89 won. The model expected 92.47 and the ask implied 90.52.
  - Legs with model_p < ask (n=110): 95 won. The model expected 94.98 and the ask implied 96.45.
  - All legs: 184 won vs 186.97 implied by the ask.
- QA-2026-12-12-1351 already showed that 29 of 51 and 31 of 57 legs had p_best < ask. This pass adds the outcomes: the legs the model liked did not beat the ask either.

## Caveats
This is one slate. Legs are clustered within games (same-game player props), and 7 NBA games carry most of the legs, so the effective n is far below 215. That is enough to say the deviations show no sign of edge. It is not enough to prove they are noise.

## Reproduction
1. Take the leg tickets, sides, model_p and side_ask from jsonl rows 1262-1267.
2. GET https://api.elections.kalshi.com/trade-api/v2/markets/<ticker> for each unique leg. Set won = (result == side), and drop scalar legs.
3. Compute the Brier score for model_p and for side_ask. Split the legs by model_p > side_ask and compare wins with the sum of model_p and the sum of side_ask.

## Money at stake
- $6.12 lost on Dec 12. Earlier waves are similar: Dec 11 lost $18.78, and pass 150 found the placed legs sit at the ask.
- Any future wave that sizes up on model_rerun_nba "edge" legs is betting on a signal that has not shown any skill on placed legs.

## Confidence
Moderate that the model has no skill over the ask on this pool. Low that it is actively miscalibrated: one slate, clustered legs.

## Concrete test
Pool every placed NBA prop leg that has a stamped model_p from the Dec 9-12 receipts. Grade each against the API result, then report:
- Brier score of the model vs the ask, clustered by game with a bootstrap over games;
- wins vs expected for model_p - ask in bands of [<-0.02, -0.02..0.02, >0.02].

Kill rule: if the model's Brier is not lower than the ask's at the 1-se level, model_p may not be used to pick legs above the ask. Pick legs by ask only, plus the closed gates.

## Responsible bots
- Model Researcher: the test above.
- Results & Grading: no Dec 12 grading exists. research/results_grading has nothing after preflight_audit_2026-12-11, and no leg_grades exist for Dec 12.
- Issues: the specialist fleet has been silent since Dec 13 5:31 PM PT (last non-backup commit 8edab45f1).
