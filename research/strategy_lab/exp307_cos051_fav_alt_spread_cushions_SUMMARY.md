# Exp 307 — CoS-051 favored-team positive alt-spread cushions (NHL +1.5, NBA, NFL, NCAAB) + daily $1 rollover baseline

Strategy Lab, Tue Dec 22 2026, 9:45 PM PT. Paper only, read-only. Claimed 2026-12-22T21:35:04-08:00.
Script: `exp307_cos051_fav_alt_spread_cushions.py` -> `exp307_cos051_fav_alt_spread_cushions.json`, `exp307_cos051_cells.csv`.
Inputs incorporated: NBA Specialist cc3b7e6b0 (`research/nba_specialist/2026-12-22_cos050_cos051_nba_inputs.md`, rows in `/workspace/ns4_cos/`), NHL Specialist 6673420e9 (`research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv`).

## Verdict
**No favored-team cushion shows a verified edge over real Kalshi asks after fees. NO EDGE / do not promote.** Confidence: moderate for NHL and NCAAB (real pregame asks), low for NBA and NFL (no historical Kalshi cushion asks on disk).

## Kalshi mechanics (verified)
- Spread tickers `KX{NHL|NBA|NFL|NCAAMB}SPREAD-<event>-<TEAM><N>`, strike = N-0.5, YES = that team wins by over strike. Favorite +X.5 = NO on the underdog's "wins by over X.5"; NO ask = 1 - underdog YES bid (100% match in NHL CSV and NBA live file).
- NHL: KXNHLSPREAD 3,488 settled markets / 435 events, Oct 23-Dec 22 2026; both teams list 1.5 in 435/435. OT/SO always end with a 1-goal margin: fav +1.5 hit 99/99 OT/SO games.
- NBA: KXNBASPREAD 693 open markets / 21 events; 14,090 settled / 420 events. Half-point strikes only (no pushes); OT counts; underdog ladder has gaps (7.5 listed in 170/325 games).

## NHL fav +1.5, real Kalshi pregame asks (435 games, 59 days, 2026-10-23..2026-12-22)
CSV checks: NO ask = 1 - dog YES bid 435/435; margin vs scores 435/435; hit vs settled result 435/435; width 1c in 404/435.
Fees: centicent = 0.07p(1-p) (current-era rule, Exp 133); ceil = ceil to cent per contract (conservative).

| Cell | n | days | hit [date CI] | mean NO ask | hit-ask [date CI] | P&L/contract centicent [CI] | P&L/contract ceil | ROI centicent [CI] | BH q |
|---|---|---|---|---|---|---|---|---|---|
| All | 435 | 59 | 0.8069 [0.7657, 0.8443] | 0.7818 | +0.0251 [-0.0157, +0.0640] | +0.0133 [-0.0284, +0.0505] | +0.0069 | +1.62% [-3.48%, +6.23%] | 0.99 |
| pfav >= 0.65 | 83 | 47 | 0.8554 [0.7683, 0.9351] | 0.8586 | -0.0031 [-0.0861, +0.0742] | -0.0116 [-0.0966, +0.0650] | -0.0136 | -1.48% [-11.20%, +7.39%] | 0.99 |
| pfav 0.65-0.70 | 49 | 36 | 0.8163 [0.7115, 0.9149] | 0.8404 | -0.0241 [-0.1291, +0.0786] | -0.0335 [-0.1448, +0.0659] | -0.0349 | -4.14% | 0.99 |
| pfav 0.55-0.60 | 121 | 48 | 0.8264 | 0.7731 | +0.0533 [-0.0038, +0.1028] | +0.0410 [-0.0183, +0.0891] | +0.0333 | +5.19% | 0.59 |
| ask 0.85-0.88 | 31 | 26 | 0.9677 | 0.8594 | +0.1084 [+0.0325, +0.1428] | +0.0999 [+0.0158, +0.1342] | +0.0984 | +11.53% | 0.09 (Holm 0.25) |
| first half (<Nov 22) | 207 | 29 | 0.7923 | 0.7784 | +0.0139 [-0.0420, +0.0606] | +0.0019 | -0.0045 | -0.02% | 0.99 |
| second half (>=Nov 22) | 228 | 30 | 0.8202 | 0.7850 | +0.0352 [-0.0240, +0.0897] | +0.0236 | +0.0173 | +3.10% | 0.99 |
| Nov 28-29 FLAGGED | 15 | 2 | 0.9333 | 0.7827 | +0.1507 | +0.1390 | +0.1333 | +17.1% | TOO SHORT |
| fav ML, all | 435 | 59 | 0.6115 | 0.5980 | +0.0135 | -0.0030 | -0.0065 | -0.69% | 0.99 |
| dog +1.5, all | 435 | 59 | 0.6230 | 0.6312 | -0.0083 | -0.0242 | -0.0283 | -4.36% | 0.81 |

Multiplicity over 25 NHL real-ask cells: 2 BH q<=0.05, both positive but degenerate/flagged (pfav>=0.80: n=3, 3 days; Nov 28-29: 2 days). Specialist numbers reproduce exactly (all: 0.807 vs 0.782, +0.007 ceil; >=65%: 0.855 vs 0.859, -0.014; 65-70%: 0.816 vs 0.840, -0.035). Correction to specialist brief: ceil fee is 2c, not 1c, at asks 0.70-0.82 (0.07p(1-p) > 0.01 below p~0.827); mean ceil fee over all 435 = 0.0181.

NHL multi-season hit rates (book closing no-vig ML, 4,084 games, 2023-10-10..2026-10-20; no historical price for fav +1.5): pfav>=0.65 fav +1.5 hit 0.8614 [0.8355, 0.8865], n=830, 402 days; by season 2023-24 0.8743, 2024-25 0.8421, 2025-26 0.8533, 2026-27 to Oct 20 0.9615 (n=26, 13 days, TOO SHORT). The 2026-27 Kalshi >=65% hit (0.8554) matches history; Kalshi priced it at 0.8586.

Placed NHL spread legs (real combos, graded, with ask): fav +k n=17, 9 days, hit 0.9412 vs ask 0.8700, ROI +6.67% (CI spans 0, TOO SHORT); dog +k n=27, 8 days, hit 0.7037 vs ask 0.7870, ROI -12.99%.

## NBA
- Specialist 325 games (Oct 23-Dec 21 2026) reproduced: residual mean -0.629, SD 14.035 (robust 13.343); fav +5.5 0.7692, +7.5 0.7969, +9.5 0.8462, +11.5 0.8862, +13.5 0.9077; 10+ pt favs +3.5 0.9298 (n=57). Live Dec 23 band reproduced: 53 legs, mean NO ask 0.9085, median width 3c, median depth 750, mean centicent fee 0.0058, BE 0.9142 (ceil fee would be 0.01 -> BE ~0.9185).
- Multi-season cross-check (closing spreads, 3,648 games, 2023-10-24..2026-04-12): residual SD 13.62 / 13.57 / 13.97 by season, mean -0.09 / -0.10 / -0.18. All games: +5.5 0.7961 (normal SD12.5 0.8255), +7.5 0.8355 (0.8620), +9.5 0.8692 (0.8929), +13.5 0.9213 (0.9392): 2-3pp below normal, milder than the specialist's 3-6pp 2026-27 gap. 10+ pt favorites +3.5: 0.9142 / 0.9179 / 0.8921 by season, pooled 0.9073 [0.8868, 0.9259], n=863 -> the 93.0% (n=57) does not hold up as higher than history.
- No pregame KXNBASPREAD asks archived -> NBA cushion edge vs Kalshi price is untestable historically.

## NFL / NCAAB historical hit rates (no alt-spread prices)
- NFL closing ML, 2021-2026, pfav>=0.65: n=780, 246 days: ML 0.7500, +3.5 0.8538 [0.8268, 0.8802], +6.5 0.9000, +7.5 0.9103, +10.5 0.9346.
- NCAAB book ML, 2024-25..2025-26, pfav>=0.65: n=6,816, 295 days: ML 0.8247, +4.5 0.9005, +6.5 0.9271, +10.5 0.9661.

## NCAAB real Kalshi asks (1,416 games, 41 days, 2026-11-01..2026-12-14)
Outcome bug fixed (khit is not the outcome; YES result derived from side + y).
- fav +k, pfav>=0.65: k 1.5-3.5 n=864 hit 0.7951 vs ask 0.8166, ROI -3.69% [-7.02%, -0.06%]; k 4.5-6.5 n=474 0.8418 vs 0.8686, ROI -3.79%; k 7.5-10.5 n=431 0.8910 vs 0.8985, ROI -1.86%; k 11.5-20.5 n=795 0.9535 vs 0.9575, ROI -1.24%.
- fav cushion ask 0.80-0.99: n=3,073 hit 0.8991 vs 0.9223, ROI -3.62% [-5.59%, -1.79%]; dog cushion same band n=4,156 ROI -2.94%; fav cushion 0.95-0.99 n=1,434 ROI -4.05%, BH q 0.019, Holm 0.038 (significantly negative).
- Multiplicity 75 priced cells: 7 BH q<=0.05, 3 positive (all tiny/near-certain: fav +k >=21.5 n=49 hit 1.0, ROI +1.78%; n=9 and n=40 subsets).

## Daily $1 rollover baseline
Expected wealth multiplier per day for all-in rollover = p_win * H / (price + fee). At zero edge it is below 1 for every target:
- 2x single: 0.9615 (ceil fee) / 0.9662 (centicent); break-even needs +2.0pp / +1.75pp leg edge. RFQ H=0.93: 0.8942; needs +5.91pp.
- 1.5x single: 0.9709 / 0.9772. 3x: 0.9434 / 0.9554. 5x: 0.9091 / 0.9470. 10x: 0.9091 / 0.9407.
- Best real-ask slices (forward legs, 59,095 unique, 45 days, Oct 28-Dec 16, Nov 28-29 excluded; 104 cells): NBA assists YES 0.60-0.70 n=46, 8 days, ROI +18.5% (TOO SHORT); NCAAB ML NO 0.98-1.0 n=166 ROI +0.47%; NCAAB ML YES 0.98-1.0 n=181 ROI +0.46%. No slice with >=14 days has a fee-adjusted ROI CI above 0 that survives BH/Holm.

## Queue
No new SLQ queued. Cushions = FBQ-242/243, rollover = FBQ-244, physicality = FBQ-240/241 (all queued by Ideas). Combined GH-008/GH-010/FBQ-159/maker test already run: FBQ-185 (completed), FBQ-215 (real-ask re-check, NO EDGE), FBQ-186 and GH-014 (maker, NO EDGE). SLQ-016 prompt file is orphaned (no queue.json entry since 10f3d789e).
