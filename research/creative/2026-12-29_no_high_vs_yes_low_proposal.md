# Proposal for Blaine: NO on a high number vs YES on a low number for low-minute-risk props

Research only. Nothing changes live until Blaine approves. Data: NBA player-prop ladder legs priced 0.85–0.95, pre-holdout slates Dec 23–27, 2026.

## What the data shows
- Minutes collapse (played under 15 minutes or DNP) is where the two shapes differ. Across all NBA props, NO-high hit 1.000 (n=128) in collapsed games, while YES-low hit 0.167 (n=66). 31% of YES-low misses came from collapse; 0% of NO-high misses did.
- Low-role players (last-5 average under 20 minutes):
  - YES-low: hit 0.826 vs price 0.895 (n=69), collapse rate 0.261.
  - NO-high: hit 0.880 vs price 0.905 (n=233), collapse rate 0.193.
  - When the low-role player collapsed: YES-low hit 0.500 (n=18); NO-high hit 1.000 (n=45).
- Rotation and secure players (last-5 average 20+ minutes): YES-low hit 0.852 vs 0.899 (n=1161); NO-high hit 0.884 vs 0.902 (n=1902).
- High minutes volatility: YES-low gap −0.048, NO-high gap −0.009.
- PROT markets: YES-low gap −0.065 [−0.128, −0.002]; NO-high gap −0.032.

## Proposal (for approval, not live)
When two candidate legs sit in the same price band and one is a YES on a low number for a player with low-minute risk (last-5 average under 20 minutes, high minutes volatility, bench role, or a recent missed game), prefer the NO on a high number instead, as long as it clears the same 85% floor on ask and model_p and passes the minutes/role gate.
- Keep YES-low legs for secure starters (last-5 average 28+ minutes) when the model supports them.
- This is a tiebreak, not a proven edge: the NO-high advantage is consistent in direction but does not survive multiple-testing correction (best BH q around 0.43 at 0.85–0.95).
- Suggest shadow-tracking it alongside the side-first shadow log before any live use.
