
## 2026-11-05 — from RotoBot (@rotobot_ai) review (research/rotobot_review_2026-11-05.md)
- [TEST] NBA play-type matchup features: opponent defensive PPP rank by play type (PnR BH, iso, roll man, cut, spot-up, transition) x player's play-type frequency, used to adjust per-minute pts/ast rates. OOS calibration by line distance; expect small mean shifts, so judge mainly on near-median legs.
- [TEST] NFL coverage-shell matchup: defense man/zone/Cover-2/3/4 rates x receiver per-coverage yards/route; adjust rec yds/receptions means. Backtest 2024-2026.
- [TEST] Agreement gate: certify an 85%+ leg only if the sim p AND the player's season and L10 hit rate on the exact line both clear the threshold. Measure the change in Wilson-lower-bound hit rate vs volume lost.
- [TEST] Sim-vs-market-vs-public-money flag: sim p minus no-vig p >= 5pp with public money (%handle) on the other side. Track OOS ROI per segment.
- [TEST] Low-line NBA assist Unders (U2.5/U3.5 on non-primary handlers and bigs): RotoBot's leans went 5-1 (tiny sample). Cross-check with our assists-Less segment and Dabble Less pricing.
- [CHECK] Auto re-sim on late scratches using the last game's actual rotation as the minutes prior early in the season.
- [NO] Raising sim count alone (they use 2k-150k inconsistently; props still 25-17 vs ~69% claimed). Sim count only controls Monte Carlo error, not bias.
