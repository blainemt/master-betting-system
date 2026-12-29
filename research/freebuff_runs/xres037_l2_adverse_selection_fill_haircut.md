# XRES-037 - Kalshi L2 Fill Realism & Post-Fill Adverse-Selection Haircut Audit

Source: X Alpha Scanner (@samuelbelo, @0xyanni). Research only. Read-only parquet/jsonl inputs; no SQLite opened; no bets, APIs, live wiring, or git commit/push.

**VERDICT: NO EDGE.** Literal gate (beat B1_market_close AND Kalshi mid, clustered CI, BH q<=0.05): 6/13 candidate cells pass, but every literal pass has negative or CI-straddling absolute OOS EV. Strict gate (plus absolute OOS EV CI>0 and sign-stable F2 and F3): 0/13.

## 1. Data and coverage
- Quote archive: 2,995,618 real Kalshi yes/no quote rows (no translated_main_fair rows; dropped 0).
- Settled pregame rows: 1,293,346. ET slate dates 2026-12-03 to 2026-12-25 (20 dates, multi-date, 15+ gate met). Slate date = America/New_York date of game_start_utc (never UTC[:10]).
- Entries (spread <= 5c, one per ticker-side per time-to-tip stratum): 159,398 across 18 ET dates. Folds: F1 = Dec 3-10, F2 = Dec 11-17, F3 = Dec 18-25 (Nov 28-29 excluded, none present).
- Sport x market covered: NBA props (assists, points, rebounds, threes), NHL points, NCAAB moneyline/spread/total.
- NOT estimable: NBA/NHL game lines and all NFL (no settled rows in results.jsonl); live regime (archive is pregame-only); 15-minute stratum (no snapshot within 22.5 min of tip).
- Cadence: snapshots ~30 min apart (median). The requested 15s/30s/60s post-fill markouts cannot be measured from this archive. Markouts below use the nearest snapshot at or after +5m, +30m, +60m (realized median gap ~30 min).

## 2. Fill models (all entries, spread <= 5c)
| Model | Definition | Fill rate | n fills | EV c/contract (fill) |
|---|---|---|---|---|
| A naive paper | immediate fill at mid, all entries | 1.0000 | 159,398 | -1.00 |
| B touch-cross | resting at bid, fills if a later snapshot ask <= bid | 0.1133 | 18,061 | -2.34 |
| B1c touch at bid+1c | passive at min(bid+1c, ask-1c), touch | 0.2095 | 33,394 | -2.25 |
| C strict-through | fills only if later ask <= bid-1c | 0.0335 | 5,333 | -4.37 |

Model C does not model queue depletion (no trade tape). It is the strict-through bound only.

## 3. Selective fill and post-fill markouts (Model B fills)
- Win rate filled 0.4644 vs unfilled 0.5026: fills win -3.82pp less. This supports the @samuelbelo finding that the book fills you when you are wrong.
- Fill adverse selection (hit - mid, filled minus all): -2.01c.
- Post-fill mid markout (mid_h - fill price, cents): next >=5m -0.11; >=30m -0.26; >=60m -0.33; to settlement -1.34.
- Mid moves little in 30-60 min, so the adverse selection shows up at settlement, not as a short-horizon mid move.

## 4. Haircut schedule (sport x market x price band; mid-price bands)
Haircut = paper EV at mid on all entries minus realistic EV at bid on Model B fills (cents per contract, positive = realistic worse). EV% = haircut / mean mid. CI = game-clustered 95% bootstrap.

| Sport | Market | Band (c) | n | fill B | paper EV A | realistic EV B | haircut c | haircut CI (game) | EV% of mid | adverse sel c | spread capture c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | prop_assists | 0-20 | 5041 | 0.105 | -0.50 | -2.27 | 1.77 | [-1.55, 4.70] | 16.32 | -2.38 | 0.61 |
| NBA | prop_assists | 20-40 | 2468 | 0.218 | -5.03 | -12.96 | 7.93 | [3.90, 11.73] | 29.29 | -8.56 | 0.62 |
| NBA | prop_assists | 40-60 | 241 | 0.253 | -0.92 | -4.16 | 3.25 | [-8.22, 18.03] | 6.53 | -3.87 | 0.62 |
| NBA | prop_assists | 60-80 | 2422 | 0.188 | 3.18 | -2.93 | 6.11 | [1.09, 11.11] | 8.40 | -6.74 | 0.63 |
| NBA | prop_assists | 80-100 | 5078 | 0.088 | -1.54 | -2.63 | 1.09 | [-2.54, 4.42] | 1.22 | -1.75 | 0.66 |
| NBA | prop_points | 0-20 | 5923 | 0.157 | -0.98 | -2.43 | 1.45 | [-0.97, 3.75] | 11.90 | -2.06 | 0.61 |
| NBA | prop_points | 20-40 | 4108 | 0.221 | -0.56 | -3.00 | 2.44 | [-1.38, 5.87] | 9.09 | -3.07 | 0.63 |
| NBA | prop_points | 40-60 | 391 | 0.269 | -0.97 | -9.36 | 8.39 | [-3.16, 19.28] | 16.83 | -8.99 | 0.60 |
| NBA | prop_points | 60-80 | 4006 | 0.196 | -1.49 | -5.86 | 4.37 | [0.42, 8.25] | 5.99 | -5.00 | 0.63 |
| NBA | prop_points | 80-100 | 6016 | 0.132 | -0.99 | -2.04 | 1.05 | [-2.34, 4.42] | 1.20 | -1.69 | 0.64 |
| NBA | prop_rebounds | 0-20 | 6836 | 0.119 | -1.10 | -2.95 | 1.85 | [-0.84, 4.47] | 15.95 | -2.48 | 0.63 |
| NBA | prop_rebounds | 20-40 | 4066 | 0.214 | -2.90 | -5.53 | 2.64 | [-0.68, 5.79] | 9.79 | -3.26 | 0.63 |
| NBA | prop_rebounds | 40-60 | 319 | 0.248 | -1.19 | 5.94 | -7.12 | [-19.51, 5.75] | -14.33 | 6.49 | 0.64 |
| NBA | prop_rebounds | 60-80 | 3973 | 0.163 | 1.04 | 2.59 | -1.55 | [-5.84, 2.84] | -2.13 | 0.94 | 0.61 |
| NBA | prop_rebounds | 80-100 | 6912 | 0.096 | -0.91 | -0.06 | -0.85 | [-3.73, 2.21] | -0.96 | 0.21 | 0.64 |
| NBA | prop_threes | 0-20 | 6266 | 0.120 | -1.83 | -3.64 | 1.81 | [-0.94, 4.33] | 15.37 | -2.39 | 0.59 |
| NBA | prop_threes | 20-40 | 3944 | 0.172 | -1.08 | -2.41 | 1.33 | [-2.38, 5.19] | 4.98 | -1.98 | 0.65 |
| NBA | prop_threes | 40-60 | 151 | 0.238 | -0.87 | -23.67 | 22.80 | [5.29, 36.72] | 46.02 | -23.37 | 0.57 |
| NBA | prop_threes | 60-80 | 3840 | 0.152 | -0.78 | 0.65 | -1.44 | [-5.73, 3.33] | -1.97 | 0.80 | 0.63 |
| NBA | prop_threes | 80-100 | 6354 | 0.088 | -0.30 | -3.01 | 2.71 | [-1.34, 6.27] | 3.08 | -3.37 | 0.66 |
| NCAAB | moneyline | 0-20 | 579 | 0.052 | -0.61 | -4.17 | 3.55 | [-10.15, 12.81] | 43.99 | -4.05 | 0.50 |
| NCAAB | moneyline | 20-40 | 353 | 0.153 | -6.75 | -1.11 | -5.64 | [-22.19, 9.55] | -19.08 | 5.14 | 0.50 |
| NCAAB | moneyline | 40-60 | 256 | 0.203 | -1.00 | 6.15 | -7.15 | [-23.79, 10.93] | -14.31 | 6.64 | 0.51 |
| NCAAB | moneyline | 60-80 | 353 | 0.105 | 4.75 | -11.65 | 16.40 | [-2.20, 35.37] | 23.27 | -16.90 | 0.50 |
| NCAAB | moneyline | 80-100 | 579 | 0.062 | -1.39 | -2.61 | 1.23 | [-10.95, 17.95] | 1.33 | -1.73 | 0.50 |
| NCAAB | spread | 0-20 | 11239 | 0.047 | -1.19 | -1.85 | 0.67 | [-3.00, 3.99] | 8.55 | -1.35 | 0.68 |
| NCAAB | spread | 20-40 | 3289 | 0.116 | -1.14 | 1.13 | -2.27 | [-8.02, 3.51] | -7.92 | 1.63 | 0.64 |
| NCAAB | spread | 40-60 | 2231 | 0.227 | -1.19 | 0.20 | -1.40 | [-7.76, 5.96] | -2.80 | 0.86 | 0.53 |
| NCAAB | spread | 60-80 | 3240 | 0.154 | -0.80 | 0.65 | -1.45 | [-6.95, 4.18] | -2.04 | 0.81 | 0.65 |
| NCAAB | spread | 80-100 | 11217 | 0.062 | -0.78 | -0.87 | 0.09 | [-2.91, 3.20] | 0.10 | -0.81 | 0.72 |
| NCAAB | total | 0-20 | 12051 | 0.042 | -0.89 | 0.22 | -1.11 | [-6.08, 3.32] | -10.41 | 0.11 | 1.00 |
| NCAAB | total | 20-40 | 5082 | 0.157 | -3.06 | -4.85 | 1.79 | [-3.23, 6.79] | 6.51 | -2.64 | 0.84 |
| NCAAB | total | 40-60 | 1663 | 0.271 | -1.15 | -1.78 | 0.64 | [-7.66, 9.29] | 1.28 | -1.25 | 0.61 |
| NCAAB | total | 60-80 | 4945 | 0.151 | 1.24 | -1.69 | 2.94 | [-2.63, 8.53] | 4.07 | -3.79 | 0.85 |
| NCAAB | total | 80-100 | 11698 | 0.047 | -1.13 | 0.01 | -1.15 | [-5.64, 3.77] | -1.29 | 0.11 | 1.04 |
| NHL | prop_points | 0-20 | 3878 | 0.074 | -2.55 | -2.69 | 0.14 | [-4.79, 5.33] | 1.15 | -0.71 | 0.57 |
| NHL | prop_points | 20-40 | 2178 | 0.111 | -0.44 | -1.68 | 1.24 | [-5.78, 8.18] | 4.45 | -1.84 | 0.60 |
| NHL | prop_points | 40-60 | 147 | 0.150 | -0.59 | -2.59 | 2.00 | [-30.93, 36.79] | 4.06 | -2.59 | 0.59 |
| NHL | prop_points | 60-80 | 2133 | 0.087 | -1.79 | 0.42 | -2.22 | [-10.10, 6.14] | -3.08 | 1.59 | 0.62 |
| NHL | prop_points | 80-100 | 3932 | 0.057 | 0.63 | 2.70 | -2.07 | [-6.95, 3.90] | -2.36 | 1.43 | 0.64 |

Lead-time split (30/60/90/180 min) is in the CSV listed in the JSON.

## 5. Walk-forward stability (haircut sign)
- F1: n=64,577, dates=8, fill B=0.108, haircut=0.46c, adverse sel=-1.13c
- F2: n=48,000, dates=5, fill B=0.118, haircut=2.38c, adverse sel=-3.04c
- F3: n=46,821, dates=5, fill B=0.115, haircut=1.38c, adverse sel=-2.07c
- train F1 -> test F2: sign agrees in 14/30 cells (near chance); corr -0.06. Segment haircuts do not carry out of sample.
- train F1 -> test F3: sign agrees in 16/28 cells (near chance); corr 0.21. Segment haircuts do not carry out of sample.
- train F2 -> test F3: sign agrees in 16/26 cells (near chance); corr 0.30. Segment haircuts do not carry out of sample.

## 6. Candidate gate (model_p - mid >= 5c; buy at bid on fills)
Benchmarks on the same fills: B1_market_close = buy at last pre-tip ask with taker fee; Kalshi mid = buy at mid with maker fee. Gate uses OOS F2+F3.

| Sport | Market | Model | n OOS fills | OOS EV c | CI (game) | EV F1 | EV F2 | EV F3 | literal | strict |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | prop_assists | B_touch_at_bid | 275 | -9.95 | [-16.76, -2.45] | 10.13 | -12.11 | -7.31 | pass | no |
| NBA | prop_assists | C_strict_through_1c | 108 | -15.94 | [-27.01, -3.10] | 0.73 | -18.13 | -13.19 | no | no |
| NBA | prop_points | B_touch_at_bid | 414 | -5.05 | [-9.91, 0.20] | -3.46 | -1.70 | -7.95 | pass | no |
| NBA | prop_points | C_strict_through_1c | 155 | -13.35 | [-20.80, -5.85] | -4.75 | -14.52 | -12.61 | no | no |
| NBA | prop_rebounds | B_touch_at_bid | 343 | 4.00 | [-3.23, 11.32] | -3.16 | 4.35 | 3.57 | pass | no |
| NBA | prop_rebounds | C_strict_through_1c | 137 | 7.28 | [-4.71, 19.55] | -7.75 | 5.04 | 9.90 | no | no |
| NBA | prop_threes | B_touch_at_bid | 184 | -8.43 | [-14.19, -1.54] | -1.52 | -10.51 | -6.61 | pass | no |
| NBA | prop_threes | C_strict_through_1c | 39 | -11.38 | [-32.40, 9.14] | -2.97 | -35.47 | 3.67 | no | no |
| NCAAB | spread | B_touch_at_bid | 410 | 3.48 | [-6.82, 13.08] | -8.13 | 6.82 | -2.20 | pass | no |
| NCAAB | spread | C_strict_through_1c | 98 | 3.37 | [-14.72, 18.54] | -13.71 | 13.07 | -11.31 | no | no |
| NCAAB | total | B_touch_at_bid | 426 | -1.55 | [-12.86, 9.87] | -3.55 | -9.81 | 7.96 | no | no |
| NCAAB | total | C_strict_through_1c | 190 | -2.63 | [-17.48, 12.02] | -7.46 | -14.96 | 9.44 | no | no |
| NHL | prop_points | B_touch_at_bid | 68 | 4.88 | [-12.09, 19.87] | 3.14 | 6.55 | -31.33 | pass | no |

Literal passes are benchmark-relative. The maker fill at bid captures roughly half the spread against mid, and the close benchmark is taker-priced, so both are beaten by construction. No literal pass has a positive absolute OOS EV CI, and none is positive in both F2 and F3 with a CI above zero. Therefore no cell clears the gate.

Model signal check: model_p Brier score is worse than Kalshi mid in every segment (see `diag.py` output in the work dir), so the candidate rule has no skill beyond the market.

## 7. CoS-064 G3: fill-conditional maker simulation (maker_fill_simulator.py)
- Full ET-correct archive panel (reusable simulator, 18 entry dates, 159,398 entries): ask-crosses-bid-pretip rate 0.1133, bid fill 0.1133, bid+1c fill 0.2095.
- Fill-conditional adverse selection (y_fill - y_unfilled, pp) at the bid (by sport and horizon; ask-band splits are in the JSON):

| Sport | Horizon (min) | n | E[y|cross] | E[y|no cross] | bid fill | adverse pp (game CI) |
|---|---|---|---|---|---|---|
| NBA | 60 | 26,278 | 0.427 | 0.505 | 0.074 | -7.82 [-10.10, -5.20] |
| NBA | 90 | 26,237 | 0.430 | 0.511 | 0.134 | -8.05 [-10.28, -5.67] |
| NBA | 180 | 25,840 | 0.458 | 0.512 | 0.224 | -5.45 [-7.48, -3.29] |
| NCAAB | 30 | 679 | 0.704 | 0.489 | 0.040 | 21.44 [5.48, 40.06] |
| NCAAB | 60 | 23,410 | 0.507 | 0.496 | 0.057 | 1.10 [-2.57, 4.62] |
| NCAAB | 90 | 23,041 | 0.517 | 0.494 | 0.080 | 2.25 [-0.97, 5.60] |
| NCAAB | 180 | 21,645 | 0.494 | 0.497 | 0.124 | -0.31 [-3.31, 2.39] |
| NHL | 60 | 4,151 | 0.378 | 0.506 | 0.045 | -12.74 [-20.97, -4.82] |
| NHL | 90 | 4,144 | 0.454 | 0.504 | 0.074 | -4.94 [-12.10, 2.67] |
| NHL | 180 | 3,973 | 0.493 | 0.501 | 0.118 | -0.80 [-6.80, 4.88] |

- Shadow sim (fbq404_work/shadow_sim.parquet, slate_date recomputed in ET; 9 rows differed from the original UTC dates): 9,989 rows, 10 dates, ask-crosses-bid fill 0.1261 (bid+1c 0.2511), coverage gate 15+ = False. Secondary only; fill-conditional adverse-selection signs are inconsistent across sport/series (e.g., NCAAB spread positive, NHL points negative), so it is not used for any claim.
- No maker-ROI claim is made. Archive G3 shows fill-conditional adverse selection of about 5-8pp for NBA (60-180 min, CIs exclude 0 at 60 and 90 min) and negative for NHL at 60 min. NCAAB 60-180 min is near zero with CIs straddling 0; the NCAAB 30-min cell (+21pp) rests on 27 crossing entries and is not meaningful.

## 8. Recommended haircut usage
- Apply the haircut column (cents/contract) from section 4 before any maker/limit strategy. NBA props show the largest fill-conditional adverse selection (G3 sim roughly 5-8pp at the bid; haircut 1-8c by band).
- Do not deploy any maker/limit strategy on these archives: no segment clears the strict gate.

## 9. Caveats
- Touch-cross fills are detected only at snapshot times (~30 min apart): fill rates are lower bounds on true touch fills.
- Model C is implemented as strict-through-by->=1c (fut_min_ask <= bid-1c). Top-of-book depth depletion needs a trade tape and is not modeled.
- model_p is not better than Kalshi mid in any segment (Brier model > mid), so the model-signal candidate rule is noise, not an edge source.
- Archive grows live; counts reflect the build-time snapshot (raw rows 2,995,618 at final build).
- shadow_sim.parquet slate_date was UTC-derived (9 rows differ from ET); recomputed in ET; only 10 dates (fails 15+ coverage), secondary only.
- Data is live-growing; re-run build_panel.py -> analysis.py -> sim_g3.py -> gate_strict.py -> make_outputs.py for an updated count.

## 10. Reproduction and artifacts
Work dir: research/freebuff_runs/xres037_work/ (build_panel.py, analysis.py, sim_g3.py, gate_strict.py, diag.py, make_outputs.py, panel_entries.parquet, panel_settled.parquet, CSVs, JSON).
Identical report/JSON pairs are written to both the header names (research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut.md/.json) and the Output Artifacts names (research/freebuff_runs/xres037_l2_adverse_selection_fill_haircut_backtest.md/.json).

## 11. Safety
No SQLite database or WAL was opened or written (quote_time_log parquet, results.jsonl, and fbq404 parquet only). No translated_main_fair rows. No live daemons, recorders, bets, trading APIs, secrets, or git commit/push.
