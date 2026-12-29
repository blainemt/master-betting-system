# Edge Lab R3 results

Frozen prereg: [HYPOTHESES_R3.md](HYPOTHESES_R3.md) (commit 7497c2c), registered before any R3 computation. Runner: `python3 -m edge_lab.r3` → `results_r3.json`.

**27 registered tests, one BH pass at q = .10: 0 survivors** (smallest raw p = .349; every q = 1.00). 13 rejected (powered, failed), 14 underpowered (N < 300, < 30 games, or no fit possible). No paper angles from the historical tests.

Protocol: R2 modal contracts, lower observed median same-strike decimal price with vig, pushes refund; 9,999 game-cluster bootstrap draws, seed 21021; features as of earlier UTC days; every learned index, cutoff, tercile, dispersion and ridge coefficient from strictly earlier seasons. $0: no network, no Odds API credits. 2025+ (season start ≥ 2025) is previously examined history, not a blind holdout.

| Test | N / games | Hit − implied | Median ROI [95% CI] | Best ROI | 2025+ N / ROI | p | q | Verdict |
|---|---|---|---|---|---|---|---|---|
| A1-over | 613/44 | -1.4% | -8.7% [-14.6%, -2.5%] | -5.5% | 359 / -9.5% | 0.999 | 1.00 | rejected |
| A1-under | 1807/128 | +0.1% | -7.2% [-11.0%, -3.5%] | -4.4% | 830 / -6.5% | 1.000 | 1.00 | rejected |
| A1-off-e03 | 84/15 | +4.0% | +3.2% [-11.1%, +20.0%] | +5.1% | 84 / +3.2% | 1.000 | 1.00 | underpowered |
| A1-off-e05 | 0/0 | — | — — | — | 0 / — | 1.000 | 1.00 | underpowered |
| A2-over | 15/14 | -10.4% | -26.9% [-72.7%, +21.2%] | -23.8% | 0 / — | 1.000 | 1.00 | underpowered |
| A2-under | 14/13 | +28.7% | +46.6% [+6.9%, +86.2%] | +51.5% | 0 / — | 1.000 | 1.00 | underpowered |
| A2-off-e03 | 0/0 | — | — — | — | 0 / — | 1.000 | 1.00 | underpowered |
| A2-off-e05 | 0/0 | — | — — | — | 0 / — | 1.000 | 1.00 | underpowered |
| A4-over | 2503/203 | -3.7% | -15.3% [-21.1%, -9.7%] | -13.9% | 1892 / -14.3% | 1.000 | 1.00 | rejected |
| A4-under | 1626/158 | +0.5% | -4.9% [-10.3%, +0.8%] | -3.6% | 992 / -0.8% | 0.960 | 1.00 | rejected |
| A4-off-e03 | 1509/142 | +0.3% | -6.6% [-12.7%, -0.3%] | -4.9% | 1509 / -6.6% | 0.983 | 1.00 | rejected |
| A4-off-e05 | 953/91 | -0.3% | -8.1% [-15.8%, -0.1%] | -6.3% | 953 / -8.1% | 0.978 | 1.00 | rejected |
| A5-rec-under | 198/86 | +2.7% | -1.2% [-14.5%, +12.5%] | +2.8% | 65 / +0.7% | 0.562 | 1.00 | underpowered |
| A5-yds-under | 199/86 | +2.4% | -2.1% [-15.0%, +10.8%] | +0.1% | 65 / +1.1% | 0.620 | 1.00 | underpowered |
| A5-rb-rec-over | 149/97 | -1.4% | -9.3% [-24.4%, +6.4%] | -5.8% | 58 / -30.5% | 0.887 | 1.00 | underpowered |
| A6-e03 | 112/86 | +2.3% | -3.2% [-20.6%, +14.7%] | -0.0% | 112 / -3.2% | 0.641 | 1.00 | underpowered |
| A6-e05 | 30/26 | -3.7% | -14.0% [-48.4%, +20.6%] | -10.8% | 30 / -14.0% | 1.000 | 1.00 | underpowered |
| A8-fav-rb1_rush-over | 131/131 | +1.6% | -3.5% [-19.2%, +12.2%] | -1.3% | 52 / -9.9% | 0.671 | 1.00 | underpowered |
| A8-fav-rb1_rush-under | 131/131 | -1.6% | -9.9% [-25.7%, +5.9%] | -7.3% | 52 / -2.1% | 0.884 | 1.00 | underpowered |
| A8-fav-wr_rec-under | 435/143 | -1.8% | -11.0% [-19.6%, -2.5%] | -7.5% | 177 / -1.2% | 0.994 | 1.00 | rejected |
| A8-fav-wr_rec-over | 435/143 | +1.8% | -4.0% [-12.9%, +5.2%] | -0.4% | 177 / -13.2% | 0.804 | 1.00 | rejected |
| A8-dog-wr_rec-over | 410/142 | -3.4% | -13.4% [-22.4%, -4.4%] | -9.9% | 158 / -27.1% | 0.998 | 1.00 | rejected |
| A8-dog-wr_rec-under | 410/142 | +3.4% | -0.3% [-8.8%, +8.3%] | +3.3% | 158 / +15.5% | 0.525 | 1.00 | rejected |
| A8-dog-rb1_rush-under | 129/129 | +5.1% | +3.0% [-13.0%, +18.8%] | +5.3% | 50 / -6.4% | 0.349 | 1.00 | underpowered |
| A8-dog-rb1_rush-over | 129/129 | -5.1% | -16.2% [-32.0%, -0.2%] | -14.0% | 50 / -6.5% | 0.979 | 1.00 | underpowered |
| A10-pts-over | 1149/291 | -1.8% | -10.4% [-16.1%, -4.8%] | -7.6% | 324 / -1.8% | 1.000 | 1.00 | rejected |
| A10-reb-over | 1130/290 | -3.2% | -13.1% [-18.7%, -7.7%] | -10.5% | 300 / -12.0% | 1.000 | 1.00 | rejected |

## Notes per idea

- **A1 assist scorekeeper.** The arena index is real and stable: split-half r = 0.56 (2023 vs 2024, 29 arenas; 2024 vs 2025 r = 0.57), so the kill rule did not trigger. Most generous arenas (2025 index): DEN, CHI, LAL, UTAH, NO. It is **priced**: overs in generous arenas lost −8.7% and unders in stingy arenas −7.2%; hit − implied ≈ 0. Caveat: the odds-history panel is thin for Western home games (e.g. DEN 16–62 assist contracts per season vs CHA ~500), so the generous-arena cell is only 44 games. Offset model (2025 only, trained on 2024) improves log loss by +0.00044/contract, game-clustered 95% CI [−0.00034, +0.00128]: includes zero (descriptive, not a registered test).
- **A2 referee crew.** Cached ESPN officials exist only for 2023-24 and 2024-25 (+1 game), so only season 2024 is testable and the offset models have no earlier-season training features (N = 0). Players with prior-season FT share ≥ 25% are only 2.2% of points contracts, so the fixed rules have 14–15 bets. Cannot meet the 2025+ gate. Not evidence either way; it would need 2025-26 summaries (free ESPN fetch, not done in this $0 cached round).
- **A4 opposing goalie.** Overs vs backups/bottom-tercile starters lost −15.3% (N 2,503; hit − implied −3.7%), so the market already prices weak goalies, and slightly over-prices them. Unders vs top-tercile starters lost −4.9% (2025+ −0.8%). The offset model is worse than the close on log loss (0.6532 vs 0.6518). Descriptive SOG control: overs −14.2%, unders −5.2%, the same pattern, which suggests the rule picks skaters the market already marks down rather than a goalie effect.
- **A5 QB change.** 108 team-games with props. WR/TE unders −1.2% / −2.1% (hit − implied +2.7 / +2.4 pts, but under the vig), RB receptions over −9.3%. Underpowered by declaration.
- **A6 rebound channels.** φ = 1.48. The model's log loss beats the close by +0.00055/contract in 2025, game-clustered CI [−0.00008, +0.00118]: includes zero (descriptive). Only 112 / 30 contracts clear the e03 / e05 edge + EV gates, with ROI −3.2% / −14.0%.
- **A8 spread script.** All 8 cells failed. The predicted direction (fav RB1 over, fav WR under, dog WR over, dog RB1 under) went −3.5%, −11.0%, −13.4%, +3.0%. The best descriptive buckets (dog ≥10 WR receptions under +9.2%, N 154 / 54 games; fav ≥10 RB1 over +6.7%, N 51) are small, not in the BH family, and would need a new prereg.
- **A10 blowout bench.** 294 proxy-blowout games of 1292. Bench points overs −10.4%, rebounds overs −13.1%; hit − implied is negative (−1.8 / −3.2 pts). The mirror of rejected C1 is also wrong; bench garbage-time minutes are priced or overestimated.

## Idea 3: Dabble vs Pinnacle coverage (not in BH; forward only)

Recorder `line_snapshot`, day one (2026-10-21, slot T-6h; 8 NBA + 2 NHL events): 1005 Dabble two-sided legs, 237 with a Pinnacle two-sided quote at the identical event/market/player/strike within 10 minutes, and **74 where Pinnacle power-devig fair ≥ 58%** on one side (all offered on Dabble). By market: player_rebounds 5, player_assists 27, player_goals 24, player_points 11, player_shots_on_goal 7. That clears the frozen usability bar (≥ 10/day), so **forward paper angle `paper:pinnacle_vs_dabble` is live** (`pinnacle_dabble_paper.py`, hooked into the app tick, pregame-only via `edge_log.log_legs`, graded by `models/pick_tracking.py`).

**Strongest counterargument (high confidence it matters):** ≥ 58% legs are mostly **lopsided markets**, e.g. NHL goals under 0.5 at Pinnacle ~78–86%. Dabble also displays its own two-sided per-leg prices with near-zero hold (e.g. goals 0.5 over +396 / under −385). If Dabble pays by leg price rather than a flat multiplier, the 57.74% flat 2-leg break-even is the wrong comparator, and the real test is Pinnacle fair × Dabble payout. On day one, 153 of 237 matched legs show EV > 0 using Dabble's displayed prices. That is implausibly high, so treat it as a sign the displayed prices are not what is paid until the payout mechanics are verified. The angle records both prices; its review grades hit rate vs 57.74% (frozen gate: game-clustered CI lower bound > 57.74%) and calibration vs the Pinnacle fair probability. It is one day of data and N = 0 graded.

## Bottom line

Zero survivors across 27 new real-closing-line tests, which brings the repo to roughly 0 of ~900. The two models that are directionally informative on log loss (A1 arena assists, A6 rebound channels) are about +0.0005 nats per contract, with CIs touching zero, far below what is needed to clear about 4.5% of vig. They are candidates to add as features to the projection blend under a new prereg, not standalone angles.
