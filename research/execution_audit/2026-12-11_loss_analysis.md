# Dec 11 2026 wave: settlement and loss analysis

Written 2026-12-11 ~10:05 PM PT by Kalshi Market Scout. Source: data/real_kalshi_combos.jsonl rows 1226-1243 (settlements) and 1244-1261 (leg grades, graded 2026-12-11 8:20 PM PT). Read-only.

## Result
All 18 tickets (GB250b, GB500, K10a, K10b, K12, K15, K20, K25, K30, K40, K50, K75b, K100b, GB250c, GB500b, GB1000b, GB750, GB1650; 18-111 legs) settled NO. Staked USD 18.78, P&L -USD 18.78. Every ticket had at least 1 finalized miss (1-11 each), so unfinalized legs change nothing.

## Legs (unique market+side across all 18 tickets)
- Unique legs 169; finalized 133: hit 117/133 = 88.0% vs mean side ask 89.7%.
- market_fallback legs (no model; p = ask): n=112, hit 90.2% vs ask 90.0%.
- Model legs with model_p < ask: n=14, hit 71.4% vs ask 87.9%.
- Model legs with model_p >= ask: n=7, hit 85.7% vs ask 87.4%.
- Leg instances across tickets: 648 finalized, 587 (90.6%) market_fallback; fallback instances missed 63, model instances 18.

## Missed legs (16 unique)
- NYR@DET (NHL), 7 misses, all NO on scoring props, all market_fallback (asks 0.85-0.94): Faulk goal 1+, Gavrikov goal 1+, Fox goal 1+, Compher goal 1+, Raymond ast 2+, Seider ast 2+, Lafreniere ast 2+. 17 of 18 tickets carried at least one NYR@DET miss.
- NYI@CAR (NHL), 2 misses, NO, fallback: Gostisbehere ast 2+ (ask 0.86), NYI Opalat... ticker KXNHLGOAL-26DEC11NYICAR-NYIOPALAT81-1 goal 1+ (ask 0.92).
- WYO@CSU (CBB total), 2 misses, NO, fallback: 167+ (ask 0.87) and 172+ (ask 0.93). Final total 172: the 172+ NO lost by landing exactly on the X+ line (same pattern as Dec 10, 5/14 NO misses on the line).
- SAS@BOS (NBA, model legs), 5 misses: Tatum pts 15+ YES (scored 14; model .905 < ask .92), Tatum 3PT 1+ YES (0; .917 < .93), Scheierman reb 6+ NO (9; .86 < .89), Tatum reb 12+ NO (15; .876 < .90), Vassell reb 6+ NO (6, on the line; .822 >= ask .78, the only model-edge miss).
- NHL NO scoring legs by game (n, hit, hit%, mean ask%): {'26DEC11CGYPHI': (20, 20, 100.0, 89.8), '26DEC11NYICAR': (24, 22, 91.7, 90.1), '26DEC11NYRDET': (26, 19, 73.1, 89.9)}

## Why it lost (blunt)
1. No edge on ~90% of legs. market_fallback legs are priced at the ask, so best-case EV is 1.0 per leg before the maker cut. A ticket built mostly from them has EV about equal to fill/fair, and the Dec 11 median fill/fair was 0.616 (2026-12-11.md). The wave was negative EV at placement; the loss is the expected outcome, not bad luck.
2. 4 of 5 NBA model-leg misses had model_p below the side ask; the H23 gate would have dropped them. But H23 as written would leave a median of 1 leg per ticket on this wave, because so few legs had model_p >= ask.
3. Correlation: one high-scoring NYR@DET game sank 7 NO-scoring legs together. Stacking same-game NO-scoring props is one bet on a quiet game, not many independent 90% legs.
4. On-the-line NO: 2 of 16 misses (WYO@CSU 172, Vassell 6 reb) landed exactly on the threshold.

## Proposed fixes (out-of-sample tests, not yet validated)
- F1: Keep market_fallback legs out of combos unless that leg type has a scored, positive hit-vs-ask record. Arithmetic, not a hypothesis: with no model, ticket EV <= fill/fair < 1.
- F2 (prereg H24): cap same-game NO-scoring props at 3 per game per ticket.
- F3: keep the H23 per-leg gate (model_p >= side_ask); score as preregistered on or after Dec 25.

## Prereg H24 (written 2026-12-11 before any post-Dec-11 outcomes)
Claim: same-game NO-scoring prop legs (NHL KXNHLGOAL/KXNHLAST NO; NBA KXNBAPTS/REB/AST/3PT NO) miss in clusters by game beyond independence.
Test: for every slate Dec 12-Dec 31 2026 with leg_grades rows in data/real_kalshi_combos.jsonl, count per-game misses of these legs; dispersion ratio = observed variance of per-game misses / sum of ask-implied Bernoulli variances. Success: ratio >= 1.5 with bootstrap 90% CI excluding 1.0, n >= 30 games. Score on or after Jan 1 2027. If supported, F2 becomes a builder rule.
