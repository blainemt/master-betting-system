# Nov 29 12:45 AM PT Sunday NFL TD / receiving-yards / game-line 90/90 scan: placed nothing

Requested by Grok Bot at 12:40 AM PT for Blaine (NFL anytime TDs, receiving yards, big-payout tickets). The bar was not loosened.

Live account (Kalshi API, 12:43 AM PT): cash <redacted>, all on index 1 (indexes 0/2/3 $0). Portfolio value <redacted>. 0 resting orders. 4 open positions.
The last combo was 01a225e8 at 10:05 PM PT, so the 30-minute duplicate guard was clear.

## Certification check (NFL props)
- **Anytime TD (KXNFLTD):** no model exists. data/predictions/nfl_2026-11-29(_v4).json has no TD market; it covers only receptions, reception_yds, rush_yds, pass_yds and targets.
- **Receiving yards:** nfl-p0-cv-selected model, p0_v2 glm/ensemble quantiles, trained through Oct 19. forecast_status = "research-paper; NFL market-level weekend gate has not passed", v4_promoted False.
- **Calibrator:** alt_ladder_v1 leg_prob nfl|prop weight = 0, so the "calibrated" p equals the ask and can never beat ask+fee (research/calib_replication_2026-11-28).
- **Scoreboard:** NFL props+games scores +0.0223 Brier worse than the ask (OPEN).
- **Round 26:** the NFL 0.80-0.90 bucket hit 0.717, against model 0.850 and ask 0.723 (exposed, not a certificate).
- **Game lines:** models/gamelines_certified registry is gamelines-rebuild-v2. It was valid only Nov 5-6 (expired), has 0 of 96 cells certified and live_supported False.
- **Conclusion:** no NFL prop or game-line market is certified. None can count as a 90/90 leg.

## Closest listed candidates
Model p comes from the paper model's quantiles. The ask is live at 12:45 AM PT. Injury status is from ESPN NFL, captured 12:40 AM PT.

Receiving yards, NO side (model and ask both 0.97-0.98, so the fee eats the edge):
- Meyers 170+/160+/150+ NO: 0.995/0.986/0.982 vs 0.98
- Higgins 150+ NO: 0.977 vs 0.98 (Questionable, hamstring; drop)
- Jennings 90+ NO: 0.976 vs 0.98
- Gesicki 80+ NO: 0.974 vs 0.97
- Chase 180+ NO: 0.970 vs 0.97
- Jefferson 180+ NO: 0.981 vs 0.97

Receiving yards, YES side:
- Fannin 15+: 0.942 vs 0.94
- Strange 10+: 0.891 vs 0.91
- N. Collins 25+: 0.907 vs 0.89
- Likely 20+: 0.916 vs 0.87
- Tate 20+: 0.949 vs 0.87
- London 30+: 0.941 vs 0.87

Anytime TD (top YES asks, no model):
- C. Rodriguez Jr. 0.61
- McCaffrey 0.57
- Skattebo 0.56
- Chase 0.55
- Henry 0.54
- Bijan 0.52
- C. Brown 0.49
- Jefferson 0.49
- (Higgins 0.46, Questionable)

There are 137 rec-yd sides with model and ask both at 0.90 or higher, and none of them qualifies, because the model is uncertified.

## NBA / NHL game lines
The scan.py rerun matches the 12:40 AM scan. The same injury kills apply to ORL@DET, LAL@MEM, MIN@SAC, MIA@CLE and DEN@TOR, and the NBA game-line model is OPEN and uncertified. Only LAC@GSW and PHX@UTA remain, and a ticket on just those two would be a near-subset of 01a225e8.

No RFQ was sent. Nothing was placed. Full candidate list: nfl_props_cands_0045.json.
