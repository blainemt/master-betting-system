# Betting Courtroom - Prosecutor vs Defense vs Judge

Finalists examined: **66**. Gate: test ROI > 0, clustered 95% CI lower > 0, BH q <= 0.05, n >= 100.
Court has three checks per finalist: (1) leakage, (2) fees/vig, (3) multiple testing.

## Case docket summary
- PROMOTE (passes every gate): **0**
- FIX (positive test ROI but fails CI/q/n gate): **22**
- KILL (negative ROI, zero bets, or failed multiple-testing gate): **44**
- Leakage check pass: **66/66**
- Fees/vig check pass (min overround > 1): **66/66**
- Multiple-testing gate pass: **0/66**

## Prosecutor evidence (common to all cases)
1. **Leakage**: feature names are checked against banned outcome/price/ID/era/bug columns (`y`, `market_p`, `p_mkt_*`, `*odds*`, `alt_hit_*`, closing bug columns, etc.). Features were standardized with training-split statistics only; NaN filled with train mean; split is chronological by sport and test is the latest 20% of dates.
2. **Fees**: every bet is settled at real pregame sportsbook American odds with vig. No zero-vig, translated_main_fair, or synthetic quote was used. Dataset audits confirm two-way overround > 1.0 on valid rows.
3. **Multiple testing**: 165,000 variant evaluations were run; BH-FDR q-values are computed across all 66 frozen finalists; a finalist must pass n >= 100 and q <= 0.05 to be promoted.
4. **Selection risk**: finalists are selected on validation after 5,000 training-evaluated variants per evolution. Any surviving positive test ROI must overcome selection inflation via the BH gate and clustered CI.

## Defense arguments
- Frozen test evaluation: no test row influenced training, feature standardization, or finalist choice.
- Proxies are disclosed in every pod config and in the leaderboard; no claim is made for unavailable data fields.
- Paper only: $1,000 bankroll, $10 flat stake, no real orders, no external messages, no Kalshi fill/maker-ROI claim.

## Top cases by test ROI (full Prosecutor / Defense / Judge)

### `kai_NBA_TOTAL_g2_0074` - Kai | NBA TOTAL
- **Prosecutor:** test n=1, ROI=+90.50%, clustered CI low=+90.50%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0244); multiple-testing gate FAIL. Features=5 (min train coverage 0.987).
- **Defense:** validation ROI=+23.36% on n=198; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 1 test bets, bankroll <redacted>, P&L $9.05.

### `elena_NFL_SPREAD_g2_0368` - Elena | NFL SPREAD
- **Prosecutor:** test n=13, ROI=+39.62%, clustered CI low=-7.15%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0140); multiple-testing gate FAIL. Features=8 (min train coverage 1.0).
- **Defense:** validation ROI=+12.79% on n=123; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 13 test bets, bankroll <redacted>, P&L $51.50.

### `elena_NFL_SPREAD_g4_0037` - Elena | NFL SPREAD
- **Prosecutor:** test n=6, ROI=+35.17%, clustered CI low=-33.17%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0140); multiple-testing gate FAIL. Features=8 (min train coverage 1.0).
- **Defense:** validation ROI=+20.72% on n=68; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 6 test bets, bankroll <redacted>, P&L $21.10.

### `victor_NFL_SPREAD_g4_0157` - Victor | NFL SPREAD
- **Prosecutor:** test n=23, ROI=+28.38%, clustered CI low=-13.97%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0140); multiple-testing gate FAIL. Features=11 (min train coverage 0.8575).
- **Defense:** validation ROI=+24.37% on n=53; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 23 test bets, bankroll <redacted>, P&L $65.26.

### `victor_NBA_TOTAL_g2_0430` - Victor | NBA TOTAL
- **Prosecutor:** test n=14, ROI=+22.73%, clustered CI low=-31.82%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0244); multiple-testing gate FAIL. Features=12 (min train coverage 0.9999).
- **Defense:** validation ROI=+52.73% on n=25; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 14 test bets, bankroll <redacted>, P&L $31.82.

### `kai_NFL_SPREAD_g3_0432` - Kai | NFL SPREAD
- **Prosecutor:** test n=22, ROI=+18.19%, clustered CI low=-18.54%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0140); multiple-testing gate FAIL. Features=20 (min train coverage 0.8575).
- **Defense:** validation ROI=+25.65% on n=81; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 22 test bets, bankroll <redacted>, P&L $40.02.

### `marcus_NBA_SGP_g4_0000` - Marcus | NBA SPREAD+TOTAL
- **Prosecutor:** test n=37, ROI=+13.65%, clustered CI low=-7.22%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0238); multiple-testing gate FAIL. Features=80 (min train coverage 0.9879).
- **Defense:** validation ROI=+23.82% on n=37; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=False.
- **Judge:** **FIX** - 37 test bets, bankroll <redacted>, P&L $50.50.

### `elena_NBA_SPREAD_g0_0837` - Elena | NBA SPREAD
- **Prosecutor:** test n=86, ROI=+13.23%, clustered CI low=-6.76%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0238); multiple-testing gate FAIL. Features=32 (min train coverage 0.9869).
- **Defense:** validation ROI=+20.91% on n=60; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 86 test bets, bankroll <redacted>, P&L $113.80.

### `kai_NCAAB_SPREAD_g4_0222` - Kai | NCAAB SPREAD
- **Prosecutor:** test n=54, ROI=+11.79%, clustered CI low=-13.73%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0122); multiple-testing gate FAIL. Features=17 (min train coverage 0.4125).
- **Defense:** validation ROI=+28.88% on n=56; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 54 test bets, bankroll <redacted>, P&L $63.68.

### `kai_NCAAB_SPREAD_g4_0033` - Kai | NCAAB SPREAD
- **Prosecutor:** test n=144, ROI=+11.12%, clustered CI low=-3.94%, BH q=1.0000. Leakage check PASS; fees check PASS (min overround=1.0122); multiple-testing gate FAIL. Features=17 (min train coverage 0.4125).
- **Defense:** validation ROI=+29.05% on n=53; frozen test verdict=INCONCLUSIVE; real sportsbook odds; proxy=True.
- **Judge:** **FIX** - 144 test bets, bankroll <redacted>, P&L $160.19.

## Full docket

| Agent | Pod | Sport | Market | n | ROI | CI low | BH q | Leakage | Fees vig | MT gate | Judge |
|---|---|---|---|---:|---:|---:|---:|---|---|---|---|
| `elena_NBA_SPREAD_g0_0837` | elena | NBA | SPREAD | 86 | +13.23% | -6.76% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `elena_NBA_SPREAD_g2_0474` | elena | NBA | SPREAD | 27 | -43.20% | -71.69% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NBA_TOTAL_g1_0073` | elena | NBA | TOTAL | 231 | -9.10% | -21.51% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NBA_TOTAL_g2_0330` | elena | NBA | TOTAL | 43 | -6.76% | -33.40% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NCAAB_SPREAD_g2_0324` | elena | NCAAB | SPREAD | 138 | +8.20% | -7.54% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `elena_NCAAB_SPREAD_g4_0082` | elena | NCAAB | SPREAD | 118 | -19.95% | -36.84% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NCAAB_TOTAL_g0_0294` | elena | NCAAB | TOTAL | 127 | -14.10% | -30.61% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NCAAB_TOTAL_g3_0080` | elena | NCAAB | TOTAL | 23 | -8.15% | -49.66% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NFL_SPREAD_g2_0368` | elena | NFL | SPREAD | 13 | +39.62% | -7.15% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `elena_NFL_SPREAD_g4_0037` | elena | NFL | SPREAD | 6 | +35.17% | -33.17% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `elena_NFL_TOTAL_g0_0393` | elena | NFL | TOTAL | 66 | -15.84% | -38.98% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `elena_NFL_TOTAL_g4_0406` | elena | NFL | TOTAL | 40 | +0.38% | -28.70% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `kai_NBA_SPREAD_g3_0433` | kai | NBA | SPREAD | 54 | -22.13% | -46.87% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NBA_SPREAD_g4_0188` | kai | NBA | SPREAD | 0 | +0.00% | +0.00% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NBA_TOTAL_g2_0074` | kai | NBA | TOTAL | 1 | +90.50% | +90.50% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `kai_NBA_TOTAL_g4_0475` | kai | NBA | TOTAL | 0 | +0.00% | +0.00% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NCAAB_SPREAD_g4_0033` | kai | NCAAB | SPREAD | 144 | +11.12% | -3.94% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `kai_NCAAB_SPREAD_g4_0222` | kai | NCAAB | SPREAD | 54 | +11.79% | -13.73% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `kai_NCAAB_TOTAL_g3_0255` | kai | NCAAB | TOTAL | 34 | -21.29% | -49.71% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NCAAB_TOTAL_g4_0111` | kai | NCAAB | TOTAL | 40 | -8.63% | -37.59% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NFL_SPREAD_g3_0432` | kai | NFL | SPREAD | 22 | +18.19% | -18.54% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `kai_NFL_SPREAD_g4_0210` | kai | NFL | SPREAD | 52 | -7.11% | -33.17% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NFL_TOTAL_g3_0194` | kai | NFL | TOTAL | 122 | -1.00% | -18.01% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `kai_NFL_TOTAL_g4_0384` | kai | NFL | TOTAL | 36 | -9.37% | -41.14% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `marcus_NBA_SGP_g4_0000` | marcus | NBA | SPREAD+TOTAL | 37 | +13.65% | -7.22% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `marcus_NBA_SGP_g4_0496` | marcus | NBA | SPREAD+TOTAL | 43 | -4.50% | -24.54% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `marcus_NCAAB_SGP_g4_0079` | marcus | NCAAB | SPREAD+TOTAL | 34 | -15.14% | -40.55% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `marcus_NCAAB_SGP_g4_0355` | marcus | NCAAB | SPREAD+TOTAL | 57 | +2.67% | -14.98% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `marcus_NFL_SGP_g0_0035` | marcus | NFL | SPREAD+TOTAL | 60 | -0.88% | -19.98% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `marcus_NFL_SGP_g4_0227` | marcus | NFL | SPREAD+TOTAL | 257 | -8.97% | -16.73% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NBA_SPREAD_g3_0413` | nadia | NBA | SPREAD | 60 | -4.47% | -29.92% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NBA_SPREAD_g4_0460` | nadia | NBA | SPREAD | 49 | -14.27% | -41.47% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NBA_TOTAL_g3_0318` | nadia | NBA | TOTAL | 31 | -7.62% | -38.42% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NBA_TOTAL_g3_0329` | nadia | NBA | TOTAL | 38 | -14.55% | -44.71% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NCAAB_SPREAD_g2_0363` | nadia | NCAAB | SPREAD | 34 | +2.14% | -31.55% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `nadia_NCAAB_SPREAD_g4_0100` | nadia | NCAAB | SPREAD | 59 | -5.15% | -30.81% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NCAAB_TOTAL_g1_0295` | nadia | NCAAB | TOTAL | 49 | -29.53% | -53.24% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NCAAB_TOTAL_g4_0240` | nadia | NCAAB | TOTAL | 38 | -14.81% | -44.82% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NFL_SPREAD_g3_0306` | nadia | NFL | SPREAD | 148 | -2.24% | -18.06% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NFL_SPREAD_g3_0349` | nadia | NFL | SPREAD | 37 | +5.54% | -26.24% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `nadia_NFL_TOTAL_g3_0250` | nadia | NFL | TOTAL | 72 | -4.33% | -25.71% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `nadia_NFL_TOTAL_g4_0149` | nadia | NFL | TOTAL | 155 | -3.87% | -19.83% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NBA_SPREAD_g1_0498` | theo | NBA | SPREAD | 99 | +4.24% | -15.09% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `theo_NBA_SPREAD_g3_0175` | theo | NBA | SPREAD | 55 | -9.76% | -34.09% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NBA_TOTAL_g0_0976` | theo | NBA | TOTAL | 55 | -13.20% | -37.51% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NBA_TOTAL_g4_0325` | theo | NBA | TOTAL | 146 | -11.11% | -25.54% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NCAAB_SPREAD_g0_0889` | theo | NCAAB | SPREAD | 46 | -20.62% | -49.28% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NCAAB_SPREAD_g2_0126` | theo | NCAAB | SPREAD | 53 | -23.74% | -49.03% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NCAAB_TOTAL_g2_0395` | theo | NCAAB | TOTAL | 20 | +5.52% | -33.17% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `theo_NCAAB_TOTAL_g4_0292` | theo | NCAAB | TOTAL | 61 | -3.08% | -27.90% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NFL_SPREAD_g1_0247` | theo | NFL | SPREAD | 79 | -17.02% | -36.85% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NFL_SPREAD_g4_0053` | theo | NFL | SPREAD | 39 | +2.71% | -27.05% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `theo_NFL_TOTAL_g1_0035` | theo | NFL | TOTAL | 116 | -4.62% | -21.25% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `theo_NFL_TOTAL_g4_0080` | theo | NFL | TOTAL | 99 | +10.18% | -8.85% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NBA_SPREAD_g3_0342` | victor | NBA | SPREAD | 62 | +1.57% | -23.05% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NBA_SPREAD_g4_0417` | victor | NBA | SPREAD | 154 | +5.47% | -9.42% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NBA_TOTAL_g2_0430` | victor | NBA | TOTAL | 14 | +22.73% | -31.82% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NBA_TOTAL_g4_0255` | victor | NBA | TOTAL | 25 | +6.91% | -31.27% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NCAAB_SPREAD_g2_0303` | victor | NCAAB | SPREAD | 142 | -19.00% | -34.03% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NCAAB_SPREAD_g3_0312` | victor | NCAAB | SPREAD | 139 | -16.40% | -31.71% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NCAAB_TOTAL_g4_0243` | victor | NCAAB | TOTAL | 90 | -6.20% | -27.55% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NCAAB_TOTAL_g4_0357` | victor | NCAAB | TOTAL | 150 | -11.65% | -26.97% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NFL_SPREAD_g4_0129` | victor | NFL | SPREAD | 21 | -16.97% | -54.20% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NFL_SPREAD_g4_0157` | victor | NFL | SPREAD | 23 | +28.38% | -13.97% | 1.0000 | PASS | PASS | FAIL | **FIX** |
| `victor_NFL_TOTAL_g1_0088` | victor | NFL | TOTAL | 16 | -4.03% | -52.01% | 1.0000 | PASS | PASS | FAIL | **KILL** |
| `victor_NFL_TOTAL_g4_0284` | victor | NFL | TOTAL | 137 | -16.39% | -32.99% | 1.0000 | PASS | PASS | FAIL | **KILL** |

