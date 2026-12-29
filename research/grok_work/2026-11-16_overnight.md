# Overnight 2026-11-16 (~1:20-2:00 AM PT), Grok Bot, no Codex, paper only
Files: `research/grok_work/overnight_2026-11-16/{grade15.py, grade15.json, cluster.py, cluster.json, mkt_cache.json}`. These scripts are read-only: they use local placed.json files plus public Kalshi market GETs. Bootstrap is by game cluster (4,000 draws). No refits, no live changes. No Codex process was running.

## Nov 15 real Kalshi tickets (16 pipeline orders): all lost
| Ticket | Mult | Stake | Legs hit (unsettled) | Exp. misses at ask | Busts |
|---|---|---|---|---|---|
| T1 | 62.4x | $0.95 | **55/56** | 4.51 | Parker Washington NOT 150+ rec yds (ask .97) |
| T2 | 77.9x | $0.94 | 48/63 (8) | 4.70 | 5 legs on LAL@PHX: Grimes x3, Gillespie x2; plus Mumpfield 80+, Marshall 3+ threes |
| T3 | 62.4x | $0.95 | 49/55 | 4.78 | EDM by 2.5 NO, Pickens 140+ NO, Trae 10+ pts YES, Garland/Lopez/J.Smith NO |
| T4 | 62.4x | $0.95 | 45/53 (3) | 4.38 | Chase 160+ NO, Burrow 400+ NO, VAN@VGK o8.5 NO, Wemby 4+ 3s NO, Tucker 10+ |
| TDY / TDY2 / TDY3 (TD YES) | 62x / 1558x / 623x | $1.84 / $1.71 / $1.89 | 4/7, 7/13, 7/12 | 3.2 / 5.9 / 5.5 | J.Taylor, K.Williams, Chase, Ja.Williams, Jefferson, Marks |
| TDN / TDN3 (no-TD) | 72x / 492x | $1.85 / $1.80 | 29/36 (1), 25/37 | 4.2 / 7.6 | 6 and 12 scorers |
| GL1 NFL spread/ML | 492x | $1.36 | 8/11 | 5.38 | HOU -3.5, IND -4.5, GB -2.5 |
| GL2 / GL3 all-sport | 208x / 228x | $1.84 / $1.99 | 20/25, 20/25 | 6.7 / 9.7 | totals, spreads, VGK and NSH ML |
| PAO1 alt-overs | 322x | $1.94 | 7/13 | 5.88 | Olave, Booker, K.Williams, Bowers, Lamb, Eichel |
| B250 / B500 / B1000 | 120x / 39x / 151x | $1.89 / $1.90 / $1.88 | 62/71, 42/50 (6), 59/67 (5) | 5.8 / 4.0 / 5.6 | the same busts as T1-T4 |
Total staked $25.66, returned $0, **net -$25.66**. The manual T1/T2/T3/T4 fills (~9:08 and 9:33 PT) are excluded. Every ticket missed by about as many legs as its asks predicted. T1 was the one true near-miss: 1 leg off, on a .97 NO leg. **The one-game-per-ticket rule was broken heavily** across the 16 on-request tickets (e.g. PIT@CIN appeared on 9 tickets), so the Chase/Burrow/Perine/Meyers/Chase-TD busts in PIT@CIN sank 7 tickets at once.

## Calibration (rule-style legs, model >= .75 and ask >= .75, unique ticker+side per day)
- Nov 15: n=230 / 25 games. Hit 90.9% vs ask 91.7% vs model 79.1%. Hit-ask -0.008 [-0.055, +0.031]. Hit-model +0.118 [+0.069, +0.157]. LL model-ask +0.06 [+0.021, +0.099].
- **Pooled Nov 13-15: n=473 / 48 games. Hit 89.6% vs ask 90.6% vs model 79.8%. Hit-ask -0.009 [-0.048, +0.025]. Hit-model +0.098 [+0.056, +0.133]. LL model 0.375 vs ask 0.313 (+0.062 [+0.040, +0.084]).** Asks are calibrated. The model is underconfident on the legs it picks, and the market beats it on log loss.
- OOS blend (weight fit on Nov 13-14, scored on Nov 15): w=0 (pure ask) again.
- TD NO legs (p = Kalshi mid): n=79, hit 72.2% vs 78.4% (-0.062 [-0.160, +0.036]), null. Legs with ask < .75 (GL/PAO/TD YES): hit 77.6% vs ask 63.6% (+0.14 [+0.01, +0.25]), exploratory only (n=58).

## Pending tests
- **H_SPREAD** (real-ticket spread legs, pooled): n=37 / 28 games, hit 75.7% vs ask 82.8%, -0.071 [-0.242, +0.084]. Nov 15 real spread legs went 10/11. The pre-registered panel pool (Nov 14-15 n=57 / 16 games, -0.102) is still under the 30-game minimum. The Nov 16 slate decides it.
- **85% prop ceiling:** props with model >= .85: n=12, 12/12 hit (ask .95). Props with model < .85: n=361, hit-ask -0.011. Null, so no ceiling.
- **NFL QB pass yds vs summed receiver lines:** no forward prereg was frozen before the Nov 15 kickoffs, so it was not tested. A prereg needs to be frozen before the next NFL slate (Thu Nov 19).
- **New near-miss forensic, same-player stacking** (`cluster.py`, exploratory): 113 player-days had 2+ rule legs (271 legs). 3 player-days had 2+ misses vs 1.12 expected under independence (MC p=0.10): Grimes 3/4 and Gillespie 2/3 for PHX on Nov 15, Castle 2/2 on Nov 13. But player-days with **any** miss came in at 17 vs 18.7 expected. Stacking a player's legs concentrates misses without raising the chance of busting the ticket, so no cap is justified.

## Decision
No rule change. No candidate improved OOS calibration against the ask. Reaffirmed: (1) Nov 15 broke the one-game-per-ticket rule, which made the shared-game busts correlated across tickets. Multi-ticket on-request nights should still split games. (2) Report joint chances at Kalshi prices. The Nov 15 joints were all under 2%, and 0/16 is consistent with that.
