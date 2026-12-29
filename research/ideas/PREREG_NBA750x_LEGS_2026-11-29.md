# PREREG: Nov 29 NBA 750x-attempt legs (83 unique legs), forward scoring

- Frozen: 2026-11-29 12:12:50 PST, before the first tip (12:30 PM PT). Written by Ideas Bot run 10. Paper scoring only; nothing is placed or changed.
- Legs file: PREREG_NBA750x_LEGS_2026-11-29_legs.csv (sha1[:12] 18bcf9b4d870). 83 unique YES legs from the five real tickets kalshi_nov29_NBA750x_T1..T5 (data/real_bets/kalshi_nov29_NBA750x_*.json), 10 games, live_ask 0.52-0.83, model_p as stored at placement. 22 legs have model_p >= live_ask, 61 have model_p < live_ask.
- Settle source: Kalshi market result for each ticker (or the paper-trial leg grades for Nov 29, whichever lands first; note which).

## Primary (descriptive, non-promoting: one night, 10 games)
- P1: mean(hit - live_ask) over all 83 legs, game-cluster bootstrap 95% CI (2,000 draws, seed 1). DNP/void legs excluded and counted.

## Secondary (the actual question)
- S1: mean(hit - live_ask) for model_ge_ask (n=22) minus model_lt_ask (n=61), game-cluster bootstrap CI.
- Prediction written before games (Ideas Bot, low-moderate confidence): no difference. In-sample check on research/strategy_lab/real_legs_graded.json pregame NBA legs (872 unique, 18 dates): p<ask hit-ask +1.92 pts [-0.57, +4.40]; p>=ask +0.84 [-3.72, +4.29]; model p averaged 2.53 pts below ask while hits ran 1.46 above ask. That data is in-sample and mixes sources (rules_eval_hist etc.).
- S2: per ticket, report won/lost and the number of legs missed.

## Rules
- Do not add, drop or re-bucket legs after the freeze. Pool with later nights only under this exact rule and a new frozen file per night.
- No promotion from this file alone (standing order Nov 29: promotion needs a forward prereg scored only on games that settle after it, plus enough nights).
