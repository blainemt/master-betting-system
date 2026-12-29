# R4 — 2025-26 Kalshi NBA points/3PM/rebounds/assists + NHL points: hit vs ask (paper only)

PREREG 9d0fa4208 + A1 3e2658453; scorer 44d3b7205 (unchanged). Sample `r4_kx_props_2526` (fresh; 72 looks registered: 67 Holm family + 5 descriptive floor bands).
Fetch 100% complete: 122,501 markets (574 unmatched to ESPN, excluded), 3,995 scalar/DNP excluded, 133,615 sides.
TRAIN before 2026-03-01: 52,144 sides / 826 games; TEST from 2026-03-01: 81,471 sides / 804 games / 100 dates. Game-clustered bootstrap 2000, seed 20261203.
No model p exists for this season; everything is ask calibration (model edge: non-evidence).

## Headline (TEST)
- **Floor: all sides ask >= .825: hit 3.2 pts under the ask, -3.24 [-3.85, -2.64], n 15,640 / 641 games, Holm < .001.** Replicates R2 forward (-2.72) and is worse than MR-19's ~1 pt.
- NBA-only bands (descriptive, floor_descriptive.csv): ask .80-.825 hit .787 (-2.3 [-3.8, -0.7]); **.825-.85 hit .823 (-1.2 [-3.0, +0.9])**; .85-.875 hit .836 (-2.3); .875-.90 hit .862 (-2.3); .90-.95 hit .902 (-1.9). Median quoted spread 3c.
  So an NBA prop leg at ask .825 realised ~.82; at ask .80-.825 it realised .787 (below the 80% floor).
- **Avoid (Holm < .05, CI below 0, train same sign):** NHL points NO .90-.98 -10.5 [-13.5, -7.5] (n 850); NHL points YES .70-.825 -12.6 [-18.0, -7.0]; NBA assists NO .90-.98 -5.6 [-7.7, -3.5];
  NBA rebounds NO .90-.98 -3.7 [-5.4, -2.1]; NBA 3PM YES .90-.98 -4.6 [-7.5, -2.1]; NBA assists YES .90-.98 -4.0 [-6.3, -1.8]; NBA rebounds YES .90-.98 -3.0 [-4.8, -1.2]; 3PM YES .50-.70 -5.9; assists YES .50-.70 -5.4.
- **Least wrong (CI includes 0, n >= 500):** NBA points NO .825-.90 +0.0 [-1.8, +1.9] (n 1,161); NBA points NO .50-.70 +0.0; NBA 3PM NO .825-.90 -1.0 [-3.4, +1.5]; NBA 3PM NO .70-.825 +1.1; NBA assists NO .825-.90 -1.5 [-4.2, +1.0];
  NBA points YES .825-.90 -1.6 [-4.5, +1.5]; NBA points NO .90-.98 -1.1 [-2.3, -0.1] (just excludes 0, not Holm).
- Calibrator C_lin (fit on train, scored on test): makes NO sides WORSE in every NBA family (3PM NO dBrier +0.010 [+0.008, +0.013]); YES sides ~0. Train-half biases do not transfer: persistence slope 0.18 [0.11, 0.24]
  (a cell's train bias predicts only ~18% of its test bias). Train half (Nov-Feb) biases were much larger (e.g. -10 to -48 pts in .90+ NO cells); markets got better calibrated over the season. Do not fit per-cell offsets on old data.
- Same-player pairs (A1 b, NBA, rung nearest .85 in [.70, .98], TEST): NN 0.988 [0.966, 1.010] (n 8,852 pairs), YY 0.952 [0.926, 0.979], YN 0.928 [0.910, 0.946] (Holm < .001). Train: NN 0.876, YY 0.916, YN 0.848.
  **Does not replicate Exp 132's NN 1.060 / YY 1.053 lift**; only the YN < 1 direction replicates. Ratios are vs the ask product, so they include the spread/overround (~3c/leg).
- #162/#163 (A1 c) NBA points 10+ rung YES: ask >= .90 -0.8 [-4.3, +2.6] (n 196); ask >= .95 -4.0 [-10.5, +1.6] (n 86). No edge vs the ask; "high-ppg starter at 10+" is priced.
## Caveats
Last hourly candle quote, not an executable fill; historical spreads included. NHL points thin above .825 YES. Season-level drift is large; TEST (Mar-Jun incl. playoffs) is the relevant half.
Files: out/results.csv, out/meta.json, out/calibrated_p.csv, out/floor_descriptive.csv, out_score.log. Cache (candles) not committed (rebuildable with build_and_fetch.py).
