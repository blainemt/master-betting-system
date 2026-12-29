# R1221 scoreboard — exposed, previously studied player-prop sides

Do not add these counts to prior rounds: the observations overlap R1219–R1220. The game counts below are ticker-derived event-day proxies. The fee is a hypothetical per-contract rounded quadratic proxy; execution and quote timing were not independently authenticated. All ROI uses one contract per fixed side at ask plus fee.

| Group | Sides / wins | Model / ask log loss | Hit / model / ask | Paper net / cost (ROI) |
|---|---:|---:|---:|---:|
| Raw >90%, all player props | 731 / 608 | .68481 / .41116 | 83.17% / 93.52% / 82.03% | −$0.90 / $608.90 (−0.15%) |
| NBA player props | 300 / 230 | 1.07053 / .47542 | 76.67% / 93.52% / 79.81% | −$13.14 / $243.14 (−5.40%) |
| NFL player props | 256 / 214 | .53841 / .44074 | 83.59% / 94.55% / 80.57% | +$4.02 / $209.98 (+1.91%) |
| NHL player points | 175 / 164 | .23773 / .25774 | 93.71% / 92.02% / 87.98% | +$8.22 / $155.78 (+5.28%) |
| Raw 70–90%, all props | 5,974 / 4,678 | .51881 / .50309 | 78.31% / 79.69% / 79.03% | −$137.38 / $4,815.38 (−2.85%) |

More granular market figures are in [results.json](results.json). No independent OOS legs or new 750x+ paper constructions, authenticated maker fills, proven positive-EV tickets, or hits. Ticket joint probabilities and actual fill haircut are unknown; 750x/1000x gross break-even is 0.1333%/0.1000% before costs. No promotion.
