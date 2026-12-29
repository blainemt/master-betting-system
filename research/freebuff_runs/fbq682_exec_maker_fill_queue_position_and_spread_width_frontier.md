# FBQ-682: Maker-Fill Microstructure: Spread-Width & Orderbook-Depth Conditioning

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; strict dual-baseline F1/F2 pass=False; maker claim allowed (15+ ET dates)=True)

## Summary
- Hypothesis: passive maker adverse selection (`Delta_AS`) concentrates in 1c-2c tight-spread books, while 3c-5c wide books (especially NCAAB/NHL alt game-lines) yield positive fill-conditional net maker ROI strictly vs Kalshi mid.
- Result: tight-spread vs wide-spread maker adverse selection and fill-conditional ROI are reported by spread bucket, sport scope, limit style (bid / bid+1c), and depth asymmetry bucket; no arm passes BH q<=0.05 with clustered CIs in the positive direction unless listed in gates.

## Coverage & Guardrails
- F3 real Kalshi settled coverage: 57,456 ticker-sides, 28,844 tickers, 933 games, 20 ET slate dates (2026-12-03 00:00:00..2026-12-25 00:00:00); 15+ date / 23k+ leg gate=True.
- F3 T-60 dedup side panel: 55,788 rows / 28,107 tickers / 933 games / 20 ET dates; modeled rows=50,034.
- ET slate_date via America/New_York from `game_start_utc`; Nov 28-29 excluded; spread <= 0.05; exact ceil taker fees in ROI arms; DNP/scalar excluded (results scalar rows audited=365).
- `translated_main_fair` (synthetic zero-vig) rows audited=631,421, used=0; historical F1/F2 use real-vig sources only ({'NBA': 147886, 'NFL': 82076, 'NCAAB': 68286, 'NHL': 20302}).
- Maker simulation: full quote_time_log settled panel via `maker_fill_simulator.py` (18 ET dates >= 15 => maker_claim_allowed=True); `shadow_sim.parquet` diagnostic (10 ET dates < 15, not claim-eligible).
- Raw `shadow_quotes.db` not opened (offloaded); read-only SQLite audit only on `data/odds_hist.db` (`?mode=ro`); zero live wiring/bets/APIs/secrets.

## Historical F1/F2 Walk-Forward vs B1_market_close

| Sport | Fold | Model | n OOS | dBrier | CI gid | dBrier p | dLL | dLL p | Beat B1 |
|---|---|---|---:|---:|---|---:|---:|---:|---|
| NBA | F1 | RECAL_FAIR | 50,512 | -0.00025 | [-0.0005, +0.0000] | 0.0410 | -0.00053 | 0.0385 | YES |
| NBA | F1 | SPREAD_COND | 50,512 | -0.00020 | [-0.0005, +0.0001] | 0.0845 | -0.00042 | 0.0795 | YES |
| NBA | F1 | PBP_CAND | 50,512 | -0.00025 | [-0.0005, +0.0000] | 0.0425 | -0.00053 | 0.0405 | YES |
| NBA | F2 | RECAL_FAIR | 47,950 | -0.00027 | [-0.0005, -0.0000] | 0.0190 | -0.00055 | 0.0200 | YES |
| NBA | F2 | SPREAD_COND | 47,950 | -0.00026 | [-0.0005, +0.0000] | 0.0345 | -0.00052 | 0.0345 | YES |
| NBA | F2 | PBP_CAND | 47,950 | -0.00027 | [-0.0005, -0.0000] | 0.0220 | -0.00055 | 0.0235 | YES |
| NHL | F1 | RECAL_FAIR | 6,070 | +0.00012 | [-0.0012, +0.0014] | 0.5877 | +0.00031 | 0.6002 | NO |
| NHL | F1 | SPREAD_COND | 6,070 | +0.00014 | [-0.0012, +0.0016] | 0.5872 | +0.00034 | 0.5992 | NO |
| NHL | F1 | PBP_CAND | 6,070 | +0.00013 | [-0.0013, +0.0014] | 0.5812 | +0.00031 | 0.5987 | NO |
| NHL | F2 | RECAL_FAIR | 6,186 | -0.00102 | [-0.0019, -0.0001] | 0.0250 | -0.00217 | 0.0230 | YES |
| NHL | F2 | SPREAD_COND | 6,186 | -0.00124 | [-0.0022, -0.0002] | 0.0090 | -0.00261 | 0.0075 | YES |
| NHL | F2 | PBP_CAND | 6,186 | -0.00102 | [-0.0019, -0.0001] | 0.0185 | -0.00217 | 0.0155 | YES |
| NFL | F1 | RECAL_FAIR | 27,650 | +0.00010 | [-0.0001, +0.0003] | 0.8751 | +0.00021 | 0.8431 | NO |
| NFL | F1 | SPREAD_COND | 27,650 | +0.00006 | [-0.0002, +0.0003] | 0.7061 | +0.00012 | 0.6892 | NO |
| NFL | F1 | PBP_CAND | 27,650 | +0.00010 | [-0.0001, +0.0003] | 0.8846 | +0.00021 | 0.8576 | NO |
| NFL | F2 | RECAL_FAIR | 29,168 | +0.00001 | [-0.0000, +0.0000] | 0.7546 | +0.00002 | 0.7496 | NO |
| NFL | F2 | SPREAD_COND | 29,168 | -0.00006 | [-0.0002, +0.0000] | 0.1019 | -0.00012 | 0.1129 | YES |
| NFL | F2 | PBP_CAND | 29,168 | +0.00001 | [-0.0000, +0.0000] | 0.6992 | +0.00002 | 0.7006 | NO |
| NCAAB | F1 | NA (not estimable) | 0 | NA | NA | NA | NA | NA | NA |
| NCAAB | F2 | RECAL_FAIR | 33,944 | +0.00004 | [-0.0001, +0.0002] | 0.7101 | -0.00015 | 0.2799 | NO |
| NCAAB | F2 | SPREAD_COND | 33,944 | +0.00002 | [-0.0001, +0.0002] | 0.6282 | -0.00016 | 0.2834 | NO |
| NCAAB | F2 | PBP_CAND | 33,944 | +0.00004 | [-0.0001, +0.0002] | 0.7121 | -0.00014 | 0.2894 | NO |

- Historical Kalshi mid is absent locally (quote_time_log starts 2026-12-03), so the strict dual-baseline (BOTH B1_market_close AND Kalshi mid) cannot be certified on F1/F2. Historical B1_market_close BH pass cells=none.

## F3 Dec-2026 Score vs Kalshi Mid (real Kalshi quotes)

| Model | Scope | n | Brier model | Brier mid | dBrier | CI gid | dLL | pBrier | pLL |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| MODEL_P | ALL | 50,034 | 0.13444 | 0.12863 | +0.00581 | [+0.0042, +0.0074] | +0.01938 | 1.0000 | 1.0000 |
| MODEL_P | NBA | 26,294 | 0.13853 | 0.13471 | +0.00382 | [+0.0023, +0.0053] | +0.01135 | 1.0000 | 1.0000 |
| MODEL_P | NHL | 4,145 | 0.13691 | 0.13437 | +0.00254 | [-0.0003, +0.0054] | +0.00797 | 0.9595 | 0.9520 |
| MODEL_P | NCAAB | 19,595 | 0.12843 | 0.11926 | +0.00916 | [+0.0057, +0.0126] | +0.03256 | 1.0000 | 1.0000 |
| MODEL_P | NCAAB_GAME | 19,595 | 0.12843 | 0.11926 | +0.00916 | [+0.0055, +0.0129] | +0.03256 | 1.0000 | 1.0000 |
| MODEL_P | NCAAB_ALT | 18,429 | 0.12290 | 0.11539 | +0.00751 | [+0.0047, +0.0104] | +0.02840 | 1.0000 | 1.0000 |
| MODEL_P | NCAAB_MAIN | 452 | 0.30612 | 0.24986 | +0.05625 | [+0.0218, +0.0911] | +0.14425 | 1.0000 | 1.0000 |
| MODEL_P | SPREAD_1c | 25,308 | 0.15313 | 0.14578 | +0.00735 | [+0.0050, +0.0100] | +0.02301 | 1.0000 | 1.0000 |
| MODEL_P | SPREAD_2c | 14,580 | 0.12371 | 0.11874 | +0.00497 | [+0.0032, +0.0068] | +0.01699 | 1.0000 | 1.0000 |
| MODEL_P | SPREAD_3-5c | 10,146 | 0.10323 | 0.10008 | +0.00315 | [+0.0014, +0.0050] | +0.01374 | 1.0000 | 1.0000 |
| WF_MID_RECAL | ALL | 53,545 | 0.12890 | 0.12865 | +0.00025 | [+0.0001, +0.0004] | +0.00092 | 0.9995 | 0.9995 |
| WF_MID_RECAL | SPREAD_1c | 26,208 | 0.14645 | 0.14615 | +0.00030 | [+0.0001, +0.0005] | +0.00096 | 1.0000 | 1.0000 |
| WF_MID_RECAL | SPREAD_2c | 15,946 | 0.11753 | 0.11733 | +0.00020 | [+0.0000, +0.0004] | +0.00071 | 0.9860 | 0.9770 |
| WF_MID_RECAL | SPREAD_3-5c | 11,391 | 0.10445 | 0.10425 | +0.00021 | [-0.0000, +0.0005] | +0.00114 | 0.9535 | 0.9700 |
| WF_MP_MID | ALL | 47,858 | 0.12925 | 0.12895 | +0.00031 | [+0.0000, +0.0006] | +0.00113 | 0.9960 | 0.9905 |
| WF_MP_MID | SPREAD_1c | 24,362 | 0.14571 | 0.14537 | +0.00034 | [-0.0000, +0.0007] | +0.00114 | 0.9985 | 0.9990 |
| WF_MP_MID | SPREAD_2c | 13,926 | 0.11945 | 0.11922 | +0.00023 | [-0.0001, +0.0006] | +0.00079 | 0.9295 | 0.9100 |
| WF_MP_MID | SPREAD_3-5c | 9,570 | 0.10161 | 0.10130 | +0.00032 | [-0.0001, +0.0007] | +0.00157 | 0.9480 | 0.9205 |
| WF_MICRO_COND | ALL | 47,858 | 0.12943 | 0.12895 | +0.00049 | [+0.0002, +0.0008] | +0.00190 | 1.0000 | 0.9990 |
| WF_MICRO_COND | SPREAD_1c | 24,362 | 0.14586 | 0.14537 | +0.00049 | [+0.0001, +0.0009] | +0.00149 | 1.0000 | 0.9995 |
| WF_MICRO_COND | SPREAD_2c | 13,926 | 0.11970 | 0.11922 | +0.00049 | [+0.0000, +0.0010] | +0.00199 | 0.9855 | 0.9840 |
| WF_MICRO_COND | SPREAD_3-5c | 9,570 | 0.10179 | 0.10130 | +0.00049 | [-0.0001, +0.0011] | +0.00283 | 0.9810 | 0.9735 |

- F3 score cells beating Kalshi mid on BOTH Brier & log-loss with BH q<=0.05: none.

## F3 Real-Ask Taker ROI Arms (exact ceil taker fees)

| Arm | n | dates | hit | mean ask | ROI | CI gid | CI date | p |
|---|---:|---:|---:|---:|---:|---|---|---:|
| TAKER|ALL|1c|ALL_SIDES | 27,174 | 20 | 0.5000 | 0.5050 | -3.89% | [-3.91%, -3.88%] | [-3.94%, -3.85%] | 1.0000 |
| TAKER|ALL|2c|ALL_SIDES | 16,610 | 19 | 0.5000 | 0.5100 | -4.51% | [-4.53%, -4.49%] | [-4.55%, -4.47%] | 1.0000 |
| TAKER|ALL|3-5c|ALL_SIDES | 12,004 | 19 | 0.4898 | 0.5070 | -5.76% | [-5.98%, -5.51%] | [-6.03%, -5.53%] | 1.0000 |
| TAKER|NBA|1c|ALL_SIDES | 15,844 | 17 | 0.5000 | 0.5050 | -3.85% | [-3.87%, -3.83%] | [-3.88%, -3.82%] | 1.0000 |
| TAKER|NBA|2c|ALL_SIDES | 7,134 | 16 | 0.5000 | 0.5100 | -4.58% | [-4.60%, -4.55%] | [-4.61%, -4.54%] | 1.0000 |
| TAKER|NBA|3-5c|ALL_SIDES | 3,316 | 16 | 0.4943 | 0.5106 | -5.81% | [-6.19%, -5.38%] | [-6.16%, -5.37%] | 1.0000 |
| TAKER|NBA_PROPS|1c|ALL_SIDES | 15,844 | 17 | 0.5000 | 0.5050 | -3.85% | [-3.87%, -3.83%] | [-3.88%, -3.82%] | 1.0000 |
| TAKER|NBA_PROPS|2c|ALL_SIDES | 7,134 | 16 | 0.5000 | 0.5100 | -4.58% | [-4.60%, -4.55%] | [-4.61%, -4.55%] | 1.0000 |
| TAKER|NBA_PROPS|3-5c|ALL_SIDES | 3,316 | 16 | 0.4943 | 0.5106 | -5.81% | [-6.20%, -5.40%] | [-6.15%, -5.34%] | 1.0000 |
| TAKER|NHL|1c|ALL_SIDES | 2,226 | 14 | 0.5000 | 0.5050 | -3.82% | [-3.88%, -3.77%] | [-3.90%, -3.75%] | 1.0000 |
| TAKER|NHL|2c|ALL_SIDES | 1,324 | 14 | 0.5000 | 0.5100 | -4.62% | [-4.68%, -4.55%] | [-4.71%, -4.52%] | 1.0000 |
| TAKER|NHL|3-5c|ALL_SIDES | 670 | 12 | 0.5015 | 0.5159 | -5.30% | [-5.73%, -4.83%] | [-5.81%, -4.65%] | 1.0000 |
| TAKER|NCAAB|1c|ALL_SIDES | 9,104 | 19 | 0.5000 | 0.5050 | -3.99% | [-4.02%, -3.96%] | [-4.10%, -3.88%] | 1.0000 |
| TAKER|NCAAB|2c|ALL_SIDES | 8,152 | 19 | 0.5000 | 0.5100 | -4.43% | [-4.45%, -4.40%] | [-4.49%, -4.37%] | 1.0000 |
| TAKER|NCAAB|3-5c|ALL_SIDES | 8,018 | 19 | 0.4869 | 0.5048 | -5.78% | [-6.07%, -5.47%] | [-6.13%, -5.48%] | 1.0000 |
| TAKER|NCAAB_GAME|1c|ALL_SIDES | 9,104 | 19 | 0.5000 | 0.5050 | -3.99% | [-4.02%, -3.96%] | [-4.10%, -3.88%] | 1.0000 |
| TAKER|NCAAB_GAME|2c|ALL_SIDES | 8,152 | 19 | 0.5000 | 0.5100 | -4.43% | [-4.45%, -4.40%] | [-4.49%, -4.37%] | 1.0000 |
| TAKER|NCAAB_GAME|3-5c|ALL_SIDES | 8,018 | 19 | 0.4869 | 0.5048 | -5.78% | [-6.09%, -5.46%] | [-6.16%, -5.48%] | 1.0000 |
| TAKER|NCAAB_ALT|1c|ALL_SIDES | 7,792 | 19 | 0.5000 | 0.5050 | -3.95% | [-3.98%, -3.92%] | [-4.06%, -3.84%] | 1.0000 |
| TAKER|NCAAB_ALT|2c|ALL_SIDES | 8,056 | 19 | 0.5000 | 0.5100 | -4.41% | [-4.44%, -4.39%] | [-4.48%, -4.36%] | 1.0000 |
| TAKER|NCAAB_ALT|3-5c|ALL_SIDES | 7,983 | 19 | 0.4869 | 0.5047 | -5.76% | [-6.08%, -5.46%] | [-6.12%, -5.49%] | 1.0000 |
| TAKER|NCAAB_MAIN|1c|ALL_SIDES | 524 | 19 | 0.5000 | 0.5050 | -4.76% | [-4.76%, -4.76%] | [-4.76%, -4.76%] | 1.0000 |
| TAKER|NCAAB_MAIN|2c|ALL_SIDES | 66 | 16 | 0.5000 | 0.5100 | -5.66% | [-5.66%, -5.66%] | [-5.66%, -5.66%] | 1.0000 |

- F3 taker ROI arms passing BH q<=0.05 (CI>0, 15+ dates): 0; any dates=0.

## Maker Fill-Conditional Simulation & Adverse Selection (full quote_time_log panel)

- Panel: 157,680 resting-order entries, 27,807 tickers, 18 ET dates (2026-12-03..2026-12-25); strict fill rule `min future ask <= L` strictly later pre-tip; maker fee ceil 0.0175 rate.

| Arm | n | fill | fill rate | y_fill | Delta_AS | CI gid | fill ROI | ROI CI gid | ROI CI date | edge vs mid |
|---|---:|---:|---:|---:|---:|---|---:|---|---|---:|
| MAKER|ALL|1c|bid | 75,560 | 13,432 | 0.1778 | 0.4594 | -0.04045 | [-0.0529, -0.0279] | -4.69% | [-6.77%, -2.57%] | [-6.27%, -2.94%] | -0.02761 |
| MAKER|ALL|1c|bid1c | 75,560 | 13,432 | 0.1778 | 0.4594 | -0.04045 | [-0.0529, -0.0279] | -4.69% | [-6.76%, -2.54%] | [-6.24%, -2.88%] | -0.02761 |
| MAKER|ALL|2c|bid | 45,009 | 3,219 | 0.0715 | 0.4750 | -0.02469 | [-0.0495, +0.0004] | -5.07% | [-9.08%, -1.11%] | [-7.92%, -1.68%] | -0.03539 |
| MAKER|ALL|2c|bid1c | 45,009 | 15,292 | 0.3398 | 0.4704 | -0.02930 | [-0.0387, -0.0192] | -4.72% | [-6.14%, -3.18%] | [-6.50%, -3.10%] | -0.02329 |
| MAKER|ALL|3-5c|bid | 37,111 | 1,248 | 0.0336 | 0.4920 | +0.00046 | [-0.0362, +0.0386] | -4.75% | [-11.17%, 1.50%] | [-13.76%, 4.39%] | -0.04089 |
| MAKER|ALL|3-5c|bid1c | 37,111 | 4,444 | 0.1197 | 0.4890 | -0.00255 | [-0.0235, +0.0175] | -3.66% | [-7.09%, -0.22%] | [-6.44%, -0.55%] | -0.02478 |
| MAKER|NBA_PROPS|1c|bid | 48,189 | 8,939 | 0.1855 | 0.4401 | -0.05961 | [-0.0749, -0.0443] | -6.59% | [-9.01%, -4.15%] | [-9.14%, -4.54%] | -0.03606 |
| MAKER|NBA_PROPS|1c|bid1c | 48,189 | 8,939 | 0.1855 | 0.4401 | -0.05961 | [-0.0746, -0.0459] | -6.59% | [-8.92%, -4.39%] | [-9.05%, -4.34%] | -0.03606 |
| MAKER|NBA_PROPS|2c|bid | 20,108 | 1,645 | 0.0818 | 0.4468 | -0.05264 | [-0.0821, -0.0240] | -6.64% | [-11.24%, -1.80%] | [-10.19%, -2.54%] | -0.04179 |
| MAKER|NBA_PROPS|2c|bid1c | 20,108 | 7,527 | 0.3743 | 0.4642 | -0.03526 | [-0.0477, -0.0221] | -4.40% | [-6.16%, -2.57%] | [-5.77%, -2.92%] | -0.02137 |
| MAKER|NBA_PROPS|3-5c|bid | 8,869 | 500 | 0.0564 | 0.4880 | -0.00642 | [-0.0583, +0.0460] | -5.22% | [-13.61%, 3.93%] | [-16.05%, 4.54%] | -0.04335 |
| MAKER|NBA_PROPS|3-5c|bid1c | 8,869 | 1,525 | 0.1719 | 0.5193 | +0.02493 | [-0.0031, +0.0541] | -3.45% | [-7.23%, 0.24%] | [-7.54%, 0.39%] | -0.02470 |
| MAKER|NHL|1c|bid | 6,279 | 794 | 0.1265 | 0.4484 | -0.05156 | [-0.0986, -0.0001] | -0.50% | [-8.04%, 6.69%] | [-8.68%, 9.71%] | -0.00724 |
| MAKER|NHL|1c|bid1c | 6,279 | 794 | 0.1265 | 0.4484 | -0.05156 | [-0.1001, +0.0017] | -0.50% | [-8.16%, 7.19%] | [-8.52%, 9.00%] | -0.00724 |
| MAKER|NHL|2c|bid | 4,011 | 134 | 0.0334 | 0.4851 | -0.01480 | [-0.1240, +0.1135] | -8.78% | [-25.96%, 10.49%] | [-18.79%, 1.46%] | -0.05672 |
| MAKER|NHL|2c|bid1c | 4,011 | 1,201 | 0.2994 | 0.4796 | -0.02028 | [-0.0574, +0.0184] | -2.83% | [-8.33%, 2.73%] | [-8.10%, 2.53%] | -0.01396 |
| MAKER|NHL|3-5c|bid | 1,901 | 29 | 0.0153 | 0.6552 | +0.15649 | [-0.0976, +0.3586] | 18.16% | [-7.41%, 37.38%] | [-1.91%, 37.86%] | +0.08466 |
| MAKER|NHL|3-5c|bid1c | 1,901 | 188 | 0.0989 | 0.5532 | +0.05451 | [-0.0510, +0.1497] | -5.03% | [-16.70%, 4.97%] | [-12.99%, 4.03%] | -0.03487 |
| MAKER|NCAAB_GAME|1c|bid | 21,092 | 3,699 | 0.1754 | 0.5082 | +0.00825 | [-0.0161, +0.0329] | -1.27% | [-5.70%, 3.11%] | [-5.78%, 2.09%] | -0.01156 |
| MAKER|NCAAB_GAME|1c|bid1c | 21,092 | 3,699 | 0.1754 | 0.5082 | +0.00825 | [-0.0174, +0.0306] | -1.27% | [-5.72%, 2.96%] | [-5.93%, 2.18%] | -0.01156 |
| MAKER|NCAAB_GAME|2c|bid | 20,890 | 1,440 | 0.0689 | 0.5062 | +0.00639 | [-0.0335, +0.0465] | -3.08% | [-9.66%, 3.51%] | [-8.11%, 2.72%] | -0.02610 |
| MAKER|NCAAB_GAME|2c|bid1c | 20,890 | 6,564 | 0.3142 | 0.4758 | -0.02408 | [-0.0417, -0.0071] | -5.41% | [-8.08%, -2.74%] | [-8.43%, -2.51%] | -0.02720 |
| MAKER|NCAAB_GAME|3-5c|bid | 26,341 | 719 | 0.0273 | 0.4882 | -0.00186 | [-0.0540, +0.0545] | -5.41% | [-14.54%, 4.08%] | [-15.07%, 5.25%] | -0.04425 |
| MAKER|NCAAB_GAME|3-5c|bid1c | 26,341 | 2,731 | 0.1037 | 0.4676 | -0.02244 | [-0.0513, +0.0055] | -3.68% | [-8.87%, 1.70%] | [-7.92%, 1.28%] | -0.02412 |
| MAKER|NCAAB_ALT|1c|bid | 17,600 | 3,090 | 0.1756 | 0.5142 | +0.01424 | [-0.0121, +0.0403] | -0.43% | [-5.07%, 3.96%] | [-5.22%, 2.96%] | -0.00721 |
| MAKER|NCAAB_ALT|1c|bid1c | 17,600 | 3,090 | 0.1756 | 0.5142 | +0.01424 | [-0.0114, +0.0405] | -0.43% | [-4.88%, 3.82%] | [-5.03%, 3.03%] | -0.00721 |
| MAKER|NCAAB_ALT|2c|bid | 20,718 | 1,404 | 0.0678 | 0.5057 | +0.00584 | [-0.0352, +0.0455] | -3.28% | [-9.78%, 3.19%] | [-8.17%, 2.53%] | -0.02717 |
| MAKER|NCAAB_ALT|2c|bid1c | 20,718 | 6,465 | 0.3120 | 0.4747 | -0.02515 | [-0.0424, -0.0079] | -5.62% | [-8.17%, -3.00%] | [-8.76%, -2.51%] | -0.02826 |
| MAKER|NCAAB_ALT|3-5c|bid | 25,969 | 709 | 0.0273 | 0.4866 | -0.00745 | [-0.0605, +0.0475] | -5.54% | [-14.24%, 4.17%] | [-15.28%, 5.95%] | -0.04475 |
| MAKER|NCAAB_ALT|3-5c|bid1c | 25,969 | 2,705 | 0.1042 | 0.4688 | -0.02529 | [-0.0539, +0.0037] | -3.66% | [-8.89%, 1.66%] | [-7.96%, 1.51%] | -0.02401 |
| MAKER|NCAAB_MAIN|1c|bid | 1,412 | 401 | 0.2840 | 0.4738 | -0.02618 | [-0.0946, +0.0385] | -6.38% | [-19.98%, 6.44%] | [-21.58%, 5.67%] | -0.03729 |
| MAKER|NCAAB_MAIN|1c|bid1c | 1,412 | 401 | 0.2840 | 0.4738 | -0.02618 | [-0.0919, +0.0409] | -6.38% | [-19.41%, 6.76%] | [-21.88%, 5.33%] | -0.03729 |
| MAKER|NCAAB_MAIN|2c|bid | 140 | 35 | 0.2500 | 0.5143 | +0.01429 | [-0.1765, +0.2037] | 1.81% | [-35.57%, 38.13%] | [-25.38%, 25.87%] | -0.00086 |
| MAKER|NCAAB_MAIN|2c|bid1c | 140 | 83 | 0.5929 | 0.5904 | +0.09036 | [-0.0063, +0.1914] | 15.10% | [-3.89%, 34.43%] | [-6.11%, 34.18%] | +0.07747 |
| MAKER|NCAAB_MAIN|3-5c|bid | 372 | 10 | 0.0269 | 0.6000 | +0.39032 | [+0.0039, +0.6937] | 2.56% | [-52.84%, 38.47%] | [-100.00%, 26.47%] | -0.00850 |
| MAKER|NCAAB_MAIN|3-5c|bid1c | 372 | 26 | 0.0699 | 0.3462 | +0.13648 | [-0.0599, +0.3803] | -5.96% | [-46.43%, 30.10%] | [-35.62%, 32.99%] | -0.03635 |

### Depth Asymmetry Conditioning (bid-heavy vs balanced vs ask-heavy)

| Arm | n | fill | fill rate | Delta_AS | ROI fill | ROI CI gid | edge vs mid |
|---|---:|---:|---:|---:|---:|---|---:|
| MAKER_DEPTH|ALL|BID_HEAVY|bid | 50,651 | 5,436 | 0.1073 | +0.00165 | -4.79% | [-7.76%, -1.91%] | -0.03212 |
| MAKER_DEPTH|ALL|BID_HEAVY|bid1c | 50,651 | 10,276 | 0.2029 | -0.00364 | -4.75% | [-6.91%, -2.54%] | -0.02760 |
| MAKER_DEPTH|ALL|BALANCED|bid | 22,386 | 2,017 | 0.0901 | -0.00306 | -2.12% | [-6.41%, 1.87%] | -0.01802 |
| MAKER_DEPTH|ALL|BALANCED|bid1c | 22,386 | 4,306 | 0.1924 | -0.01158 | -2.97% | [-5.73%, -0.20%] | -0.01745 |
| MAKER_DEPTH|ALL|ASK_HEAVY|bid | 84,201 | 10,436 | 0.1239 | -0.05885 | -5.30% | [-7.79%, -2.89%] | -0.03107 |
| MAKER_DEPTH|ALL|ASK_HEAVY|bid1c | 84,201 | 18,556 | 0.2204 | -0.04901 | -4.85% | [-6.38%, -3.20%] | -0.02578 |
| MAKER_DEPTH|NCAAB_ALT|BID_HEAVY|bid | 29,158 | 2,339 | 0.0802 | +0.03294 | -1.41% | [-6.21%, 3.26%] | -0.01552 |
| MAKER_DEPTH|NCAAB_ALT|BID_HEAVY|bid1c | 29,158 | 5,391 | 0.1849 | +0.00276 | -3.55% | [-6.76%, -0.19%] | -0.02122 |
| MAKER_DEPTH|NCAAB_ALT|BALANCED|bid | 12,911 | 927 | 0.0718 | +0.01569 | 1.55% | [-5.65%, 8.28%] | -0.00045 |
| MAKER_DEPTH|NCAAB_ALT|BALANCED|bid1c | 12,911 | 2,446 | 0.1895 | -0.01210 | -2.50% | [-6.37%, 1.43%] | -0.01481 |
| MAKER_DEPTH|NCAAB_ALT|ASK_HEAVY|bid | 22,218 | 1,937 | 0.0872 | -0.01882 | -4.20% | [-10.48%, 2.11%] | -0.02862 |
| MAKER_DEPTH|NCAAB_ALT|ASK_HEAVY|bid1c | 22,218 | 4,423 | 0.1991 | -0.03607 | -5.03% | [-8.82%, -1.15%] | -0.02697 |
| MAKER_DEPTH|NCAAB_GAME|BID_HEAVY|bid | 30,108 | 2,588 | 0.0860 | +0.02090 | -2.44% | [-7.54%, 2.60%] | -0.02064 |
| MAKER_DEPTH|NCAAB_GAME|BID_HEAVY|bid1c | 30,108 | 5,665 | 0.1882 | -0.00085 | -3.83% | [-7.29%, -0.52%] | -0.02265 |
| MAKER_DEPTH|NCAAB_GAME|BALANCED|bid | 13,480 | 1,017 | 0.0754 | +0.01240 | 1.67% | [-5.50%, 8.48%] | +0.00032 |
| MAKER_DEPTH|NCAAB_GAME|BALANCED|bid1c | 13,480 | 2,550 | 0.1892 | -0.01243 | -2.26% | [-6.29%, 1.53%] | -0.01367 |
| MAKER_DEPTH|NCAAB_GAME|ASK_HEAVY|bid | 24,370 | 2,245 | 0.0921 | -0.01037 | -3.73% | [-9.38%, 1.83%] | -0.02619 |
| MAKER_DEPTH|NCAAB_GAME|ASK_HEAVY|bid1c | 24,370 | 4,755 | 0.1951 | -0.03085 | -4.73% | [-8.36%, -1.13%] | -0.02585 |
| MAKER_DEPTH|NBA|BID_HEAVY|bid | 17,711 | 2,572 | 0.1452 | -0.02823 | -7.91% | [-11.28%, -4.71%] | -0.04686 |
| MAKER_DEPTH|NBA|BID_HEAVY|bid1c | 17,711 | 4,086 | 0.2307 | -0.01840 | -6.68% | [-9.19%, -4.39%] | -0.03748 |
| MAKER_DEPTH|NBA|BALANCED|bid | 7,110 | 893 | 0.1256 | -0.01399 | -5.27% | [-10.49%, 0.19%] | -0.03354 |
| MAKER_DEPTH|NBA|BALANCED|bid1c | 7,110 | 1,502 | 0.2113 | -0.01552 | -3.83% | [-7.65%, 0.11%] | -0.02210 |
| MAKER_DEPTH|NBA|ASK_HEAVY|bid | 52,274 | 7,617 | 0.1457 | -0.07002 | -6.17% | [-8.70%, -3.57%] | -0.03438 |
| MAKER_DEPTH|NBA|ASK_HEAVY|bid1c | 52,274 | 12,397 | 0.2372 | -0.05336 | -5.12% | [-6.90%, -3.24%] | -0.02707 |

### Wide (3-5c) vs Tight (1-2c) Fill-ROI Difference

| Scope | Limit | n tight | n wide | fills t/w | ROI tight | ROI wide | diff | CI gid | p>0 |
|---|---|---:|---:|---|---:|---:|---:|---|---:|
| ALL | bid | 120,569 | 37,111 | 16651/1248 | -4.77% | -4.75% | 0.02% | [-6.20%, 6.33%] | 0.4823 |
| ALL | bid1c | 120,569 | 37,111 | 28724/4444 | -4.71% | -3.66% | 1.04% | [-2.19%, 4.35%] | 0.2669 |
| NCAAB_ALT | bid | 38,318 | 25,969 | 4494/709 | -1.33% | -5.54% | -4.21% | [-13.27%, 4.53%] | 0.8301 |
| NCAAB_ALT | bid1c | 38,318 | 25,969 | 9555/2705 | -3.91% | -3.66% | 0.25% | [-4.79%, 5.17%] | 0.4613 |
| NCAAB_GAME | bid | 41,982 | 26,341 | 5139/719 | -1.79% | -5.41% | -3.62% | [-12.06%, 5.28%] | 0.7706 |
| NCAAB_GAME | bid1c | 41,982 | 26,341 | 10263/2731 | -3.90% | -3.68% | 0.22% | [-5.00%, 5.10%] | 0.4743 |
| NBA | bid | 68,297 | 8,869 | 10584/500 | -6.60% | -5.22% | 1.38% | [-7.51%, 10.20%] | 0.3763 |
| NBA | bid1c | 68,297 | 8,869 | 16466/1525 | -5.57% | -3.45% | 2.12% | [-1.85%, 6.12%] | 0.1549 |

- Maker arms passing BH q<=0.05 (AS<0 or ROI>0 or edge>0): ['MAKER|ALL|1c|bid1c|AS', 'MAKER|ALL|1c|bid|AS', 'MAKER|ALL|2c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid|AS', 'MAKER|NBA_PROPS|2c|bid1c|AS', 'MAKER|NBA|1c|bid1c|AS', 'MAKER|NBA|1c|bid|AS', 'MAKER|NBA|2c|bid1c|AS', 'MAKER|NCAAB_GAME|2c|bid1c|AS'].

### shadow_sim parquet diagnostic (10 ET dates < 15; not claim-eligible)

| Arm | n | fill | fill rate | Delta_AS | CI gid | fill ROI | ROI CI gid |
|---|---:|---:|---:|---:|---|---:|---|
| SHADOW|ALL|1c|bid | 5,320 | 1,025 | 0.1927 | +0.02660 | [-0.0123, +0.0624] | 1.29% | [-4.50%, 6.79%] |
| SHADOW|ALL|1c|bid1c | 5,320 | 1,025 | 0.1927 | +0.02660 | [-0.0135, +0.0631] | 1.29% | [-4.36%, 6.95%] |
| SHADOW|ALL|2c|bid | 2,865 | 176 | 0.0614 | +0.06138 | [-0.0211, +0.1406] | -2.70% | [-13.85%, 8.51%] |
| SHADOW|ALL|2c|bid1c | 2,865 | 1,214 | 0.4237 | -0.00763 | [-0.0364, +0.0194] | -2.99% | [-7.05%, 1.04%] |
| SHADOW|ALL|3-5c|bid | 1,804 | 59 | 0.0327 | -0.16933 | [-0.2840, -0.0584] | -34.81% | [-55.19%, -15.55%] |
| SHADOW|ALL|3-5c|bid1c | 1,804 | 269 | 0.1491 | -0.02504 | [-0.0840, +0.0399] | -8.09% | [-16.57%, 0.51%] |
| SHADOW|NBA|1c|bid | 2,651 | 529 | 0.1995 | +0.04197 | [-0.0114, +0.0867] | -0.85% | [-7.70%, 5.27%] |
| SHADOW|NBA|1c|bid1c | 2,651 | 529 | 0.1995 | +0.04197 | [-0.0146, +0.0895] | -0.85% | [-7.67%, 5.66%] |
| SHADOW|NBA|2c|bid | 1,666 | 108 | 0.0648 | +0.08093 | [-0.0258, +0.1776] | -3.39% | [-17.74%, 9.20%] |
| SHADOW|NBA|2c|bid1c | 1,666 | 744 | 0.4466 | +0.00298 | [-0.0384, +0.0432] | -2.46% | [-8.12%, 2.55%] |
| SHADOW|NBA|3-5c|bid | 1,219 | 40 | 0.0328 | -0.17213 | [-0.3089, -0.0223] | -40.75% | [-63.97%, -17.74%] |
| SHADOW|NBA|3-5c|bid1c | 1,219 | 203 | 0.1665 | -0.01437 | [-0.0791, +0.0661] | -10.07% | [-19.72%, 0.30%] |
| SHADOW|NHL|1c|bid | 316 | 82 | 0.2595 | -0.15854 | [-0.2600, -0.0555] | -16.09% | [-34.90%, 0.74%] |
| SHADOW|NHL|1c|bid1c | 316 | 82 | 0.2595 | -0.15854 | [-0.2590, -0.0505] | -16.09% | [-34.96%, 1.55%] |
| SHADOW|NHL|2c|bid | 168 | 13 | 0.0774 | -0.11538 | [-0.3889, +0.2146] | -12.59% | [-69.89%, 49.25%] |
| SHADOW|NHL|2c|bid1c | 168 | 81 | 0.4821 | -0.05556 | [-0.1528, +0.0341] | -4.33% | [-19.28%, 10.22%] |
| SHADOW|NHL|3-5c|bid | 80 | 2 | 0.0250 | +0.00000 | [-0.5000, +0.5000] | -5.66% | [-100.00%, 31.58%] |
| SHADOW|NHL|3-5c|bid1c | 80 | 16 | 0.2000 | +0.18750 | [+0.0000, +0.5000] | 25.00% | [6.19%, 38.34%] |
| SHADOW|NCAAB|1c|bid | 2,353 | 414 | 0.1759 | +0.04443 | [-0.0157, +0.1056] | 6.89% | [-3.56%, 17.48%] |
| SHADOW|NCAAB|1c|bid1c | 2,353 | 414 | 0.1759 | +0.04443 | [-0.0149, +0.1060] | 6.89% | [-3.89%, 17.86%] |
| SHADOW|NCAAB|2c|bid | 1,031 | 55 | 0.0533 | +0.06678 | [-0.0720, +0.1961] | 0.47% | [-21.64%, 23.32%] |
| SHADOW|NCAAB|2c|bid1c | 1,031 | 389 | 0.3773 | -0.01632 | [-0.0644, +0.0275] | -3.77% | [-11.26%, 3.42%] |
| SHADOW|NCAAB|3-5c|bid | 505 | 17 | 0.0337 | -0.18369 | [-0.3845, +0.0294] | -21.88% | [-61.62%, 14.95%] |
| SHADOW|NCAAB|3-5c|bid1c | 505 | 50 | 0.0990 | -0.11663 | [-0.2458, +0.0118] | -11.32% | [-30.49%, 7.09%] |

## Multiplicity, Verification & Gates
- Formal tests=383, tested=383, BH q<=0.05=10, Holm p<=0.05=0.
- F3 real-ask taker ROI BH pass with 15+ ET dates: 0; any dates: 0.
- Maker claim allowed=True; maker BH pass arms: ['MAKER|ALL|1c|bid1c|AS', 'MAKER|ALL|1c|bid|AS', 'MAKER|ALL|2c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid|AS', 'MAKER|NBA_PROPS|2c|bid1c|AS', 'MAKER|NBA|1c|bid1c|AS', 'MAKER|NBA|1c|bid|AS', 'MAKER|NBA|2c|bid1c|AS', 'MAKER|NCAAB_GAME|2c|bid1c|AS'].
- frozen_evaluator ran=True rc=0 n=50034 metrics={"brier": 0.13443729939160529, "brier_market": 0.12863200723508014, "brier_skill_vs_market": -0.04513100806952153, "date_max": "2026-12-25 00:00:00+00:00", "date_min": "2026-12-03 00:00:00+00:00", "ece_10bin": 0.01352866202153867, "hit_rate": 0.49814126394052044, "log_loss": 0.43306181652856457, "n": 50034, "p_value_roi_post_fee_le0": 1.0, "roi_post_fee": -0.052828197446788454, "roi_post_fee_boot95_cluster": [-0.07397312017011003, -0.030533355769522687]}.
- blind_recompute result=REPRO_OK_NO_EDGE (numeric reproduction check only); temp prediction dumps deleted.
- Reasons: Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts 2026-12-03 (same structural gap as prior FBQ studies).; Against B1_market_close alone, historical models passing BH q<=0.05 on both Brier and log-loss: none.; F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): none; F3 taker ROI pass BH with 15+ ET dates: 0; any dates: 0.; Maker fill-conditional sim on full quote_time_log panel (dates=18, claim_eligible=True): maker BH pass arms=['MAKER|ALL|1c|bid1c|AS', 'MAKER|ALL|1c|bid|AS', 'MAKER|ALL|2c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid1c|AS', 'MAKER|NBA_PROPS|1c|bid|AS', 'MAKER|NBA_PROPS|2c|bid1c|AS', 'MAKER|NBA|1c|bid1c|AS', 'MAKER|NBA|1c|bid|AS', 'MAKER|NBA|2c|bid1c|AS', 'MAKER|NCAAB_GAME|2c|bid1c|AS']; ROI/edge pass BH with 15+ dates=0; AS<0 pass BH with 15+ dates=10.

## Artifacts & Limits
- Script: `research/freebuff_runs/fbq682_exec_maker_fill_queue_position_and_spread_width_frontier.py`; metrics: `research/freebuff_runs/fbq682_exec_maker_fill_queue_position_and_spread_width_frontier.json`; report: `research/freebuff_runs/fbq682_exec_maker_fill_queue_position_and_spread_width_frontier.md`; shared inputs read-only: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`.
- Limits: historical F1/F2 panels carry real-vig closing fair only (no historical Kalshi mid/bid/ask or quoted spread/depth), so historical spread-width conditioning uses a vig-based effective-spread proxy; F3 microstructure uses real Kalshi quoted spread and posted size. Maker fills are simulated with the strict pre-tip ask-crossing rule, not queue-position or partial-fill data. No live wiring, no bets, no trading API calls, no credential reads, no git push.
