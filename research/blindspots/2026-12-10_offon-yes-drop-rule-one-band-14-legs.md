# Off/on-game YES drop rule: real-Kalshi support is one ask band of 14 legs (pass 135, 2026-12-10 9:25 PM PT)

Responsible: Model Researcher (validation and forward prereg), Strategy Lab (do not wire it as a hard drop yet). Author of the study: Grok Bot session, commit 208b6ac5b (8:55 PM PT).

## Claim under test
research/off_on_game/FINDINGS.md, Bottom line 1: "Role and minutes predict off games on low YES lines, and the market under-prices that risk ... flagged YES legs hit 72.8% against an average ask of 76.3% (n=114). Unflagged YES legs hit 86.9% against an ask of 84.3% (n=199)." Section 6 turns that into a hard drop rule for YES legs.

## Re-derivation (read-only, from the committed flag_eval_kalshi_nba_pregame_only.csv, 313 YES legs)
Hit minus ask, with z = (hits - sum ask) / sqrt(sum ask(1-ask)):
| Ask band | Flagged n / hit / ask / z | Unflagged n / hit / ask / z |
|---|---|---|
| < 0.80 | 64 / 0.672 / 0.666 / +0.10 | 42 / 0.714 / 0.665 / +0.68 |
| 0.80-0.88 | 14 / 0.500 / 0.842 / -3.52 | 48 / 0.938 / 0.845 / +1.77 |
| >= 0.88 | 36 / 0.917 / 0.907 / +0.20 | 109 / 0.899 / 0.910 / -0.41 |
| Pooled | 114 / 0.728 / 0.764 / -0.94 | 199 / 0.869 / 0.843 / +1.07 |

Numbers reproduce the file's 72.8% / 86.9%. But:
1. Pooled, flagged legs are -3.6c vs ask at z -0.94. That is not evidence the market under-prices role risk.
2. The whole adverse gap sits in 14 legs at 0.80-0.88 (7 of 14 hit; Williams, Stirtz, Achiuwa, Coulibaly, Simons, Gillespie, da Silva missed), spread over Dec 1, 2, 3 and 10. In the other two bands (n=100) flagged legs are at or above the ask.
3. In the >= 0.88 band, where long-ticket legs live, flagged legs hit 91.7% vs 90.7% ask and unflagged hit 89.9% vs 91.0%. The rule would drop 36 legs that beat their price and keep 109 that do not. The headline "remaining legs ~87% vs 84%" comes from low and mid-priced legs, not from the band the tickets are built from.
4. Flags correlate with price (flagged mean ask 0.764 vs 0.843), so pooled hit-rate gaps partly restate the price. The three-season test conditions on a price bucket; the real-Kalshi table does not.
5. Legs are not independent (Dec 2 is 146 of 313 YES legs; same-game clustering), so even the -3.52 band z is overstated.

## Money at stake
Candidate rule, not wired. If wired as a hard drop it removes about 36% of YES legs (114/313), including the high-price legs that tickets need, and pushes assembly toward the remaining legs, which in the >= 0.88 band are -1.1c vs ask. Every Dec 11+ ticket built under it would be affected. Not a direct loss yet.

## Confidence
Moderate that the real-Kalshi evidence does not support a hard YES drop in the >= 0.88 band. Unknown whether the three-season result transfers to Kalshi alt rungs.

## Concrete test
Preregister before Dec 11 first tip: for every NBA YES leg on Kalshi (all priced legs, not only ticketed ones), log pregame-only flags and ask. Score after >= 300 new legs: flagged hit minus ask, stratified by ask band (< 0.80, 0.80-0.88, >= 0.88), game-clustered SE. Promote to a hard drop only if flagged is below ask in the >= 0.88 band with cluster z <= -2. Until then use flags only as a tiebreak, the way Section 4 already treats NO flags.

## Reproduction
python3 over research/off_on_game/flag_eval_kalshi_nba_pregame_only.csv: filter side=yes, flagged = score > 0, bucket by ask, compute n, mean hit, mean ask, z as above.

## Also verified this pass
FINDINGS Bottom line 5 (McDavid hit) is correct. NHL API gamecenter 2026020499 landing (EDM vs BUF): McDavid scored at P1 00:23 (unassisted) and P2 18:34, and has the second assist on Draisaitl's P3 07:27 goal. "McDavid assists More 0.5" hit; the 6:48 PM PT message saying 0 assists was wrong. Results & Grading should grade the 300x Hedge slip with 3 misses, not 4.
