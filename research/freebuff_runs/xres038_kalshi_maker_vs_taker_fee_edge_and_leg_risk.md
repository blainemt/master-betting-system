# XRES-038 — Kalshi Maker vs. Taker Fee Swing Against Sharp Consensus & Resting-Leg Adverse Repricing Stress Test (Walk-Forward)

**Authored by:** X Alpha Scanner | **Source:** https://x.com/PinacleTerminal/status/2136571539885625795 | https://x.com/HiddenTerps/status/2136639630455763397
**Verdict: NO EDGE** (EDGE=False). Generated 2026-12-26T07:53:38.149496+00:00.

Research only. Read-only quote/results/derived inputs; no database writes, no bets, no trading APIs, no credential reads. All new artifacts under `research/freebuff_runs/`.

## 1. Bottom line (verified numbers)

- **Fee schedule (exact ceil):** taker `ceil_cent(0.07*P*(1-P))`, maker `ceil_cent(0.0175*P*(1-P))`. At mid prices (P=0.50) these are 2c taker vs 1c maker; at P<=~0.22 or >=~0.78 the 1-cent ceil floor makes taker and maker fees equal (1c) despite the 4x rate ratio.
- **Guardrail-3 empirical maker fill / adverse selection (`shadow_sim.parquet`, 9,989 rows, 10 ET dates Dec 8-21 2026, 60s pre-tip buffer):** passive bid fill rate 12.61% (n_fill 1260), E[y|fill]=0.5270 vs E[y|all]=0.5057 -> adverse +2.13pp; fill-conditional maker ROI -0.97%. Passive bid+1c: fill 25.11%, adverse +0.47pp, ROI -1.78%.
- **F3 real-Kalshi prop panel (Dec 2026, quote_time_log + results.jsonl):** 118,962 settled entry rows across 18 ET dates; multi-book consensus-matched at T-60m: 1,135 entries across 11 dates; any-book matched: 4,067.
- **F3 multi-book T-60 primary OOS (signal cons_shin - mid >= 1c, n=259):** naive taker ROI -9.30% (CI_gid [-0.21020073002824669, 0.03812020218823031]), t=-1.7561792443913202; maker bid+1c empirical-fill ROI -32.24% (CI_gid [-0.6130038841448334, -0.027404189322528593]), fill 19.69%, adverse -13.92pp.
- **F3 extended consensus (>=1 book) T-60 primary OOS (n=623):** naive taker ROI -14.55%, maker bid+1c empirical-fill ROI -38.71% (fill 14.13%).
- **F3 moneyline secondary (DraftKings single-book consensus, T-60, n=43):** taker ROI +4.17%; maker bid+1c empirical ROI -21.26%.
- **Historical NBA sharp_legs walk-forward (real-vig multi-book consensus, 1c model-consensus threshold):** F1 n=18,930 taker -6.15% / maker(cancel f=.50, adv 1pp) +5.11%; F2 n=17,607 taker -6.45% / maker(cancel f=.50, adv 1pp) +4.71%.
- **Promotion gate:** F3 multi-book maker all-fold pass = False (F3 OOS n=259; every OOS fold also has n<200 and negative net ROI); historical NBA proxy maker all-fold pass = True (proxy only, not EDGE-eligible; turns negative at 5pp adverse selection). **NO EDGE.**

## 2. Guardrails and methodology

- **No synthetic-ask ROI claims:** `translated_main_fair` rows are excluded from every ROI/EDGE gate (dropped rows reported below). All F3 ROI/EDGE uses real Kalshi `yes_bid/yes_ask/no_bid/no_ask`; historical uses real-vig `consensus_main`/`book_contract` consensus and is explicitly labelled proxy (never certifies EDGE).
- **ET slate dates:** `slate_date` = America/New_York date of `game_start_utc` on quote_time_log; raw UTC `[:10]` slicing is never used. Nov 28-29 excluded.
- **Guardrail 3:** mandatory `maker_fill_simulator.cell_stats` run on `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded by Backup Bot; not searched). Strict fill rule: future minimum ask <= limit L (and <= L+1c passive). Adverse selection reported as E[y|fill]-E[y|all] and E[y|fill]-E[y|unfilled].
- **F3 sportsbook consensus:** Dec-2026 quotes read read-only from `data/master.db` (URI mode=ro) into a local parquet; books Bovada/Underdog/Dabble/DraftKings/FanDuel/Pinnacle for props. Per book two-sided Shin de-vig at quoted line, else logit-linear interpolation between bracketing lines (gap <=6 pts) in the last 12h; median across books. Power and simple de-vig reported as sensitivity. QTL-Kalshi rung lines often exceed sportsbook alt-line coverage, so consensus-matched subset is main/quoted rungs only (documented coverage below).
- **Fees:** exact ceil schedule as stated. ROI = sum PnL / sum cost; fill-conditional maker uses filled legs; grid/drift policies use deterministic expected-fill weighting f on all signals. Adverse drift on unfilled is cost d cents (chase at ask+d + taker fee); cancel-on-timeout leaves unfilled PnL/cost = 0.
- **Inference:** game-clustered (`gid`) and ET-date-clustered bootstrap B=1000 (400-800 in subgrids), 95% percentile CI; t-stat = mean per-trade net return / (sd/sqrt(n)); daily annualized Sharpe x sqrt(252); max drawdown on cumulative $1-stake returns. Walk-forward splits are strictly chronological with zero lookahead.
- **F3 coverage detail:** QTL settled prop entry rows across 4 horizons (spread<=5c) 118,962, dates 2026-12-03..2026-12-25 (18 dates), sports {'NBA': 102826, 'NHL': 16136}, markets {'prop_points': 43122, 'prop_rebounds': 28903, 'prop_threes': 26898, 'prop_assists': 20039}.
- **Consensus matched (T-60):** any-book 4,067, multi-book 1,135 across 11 dates. NFL props are absent from quote_time_log; NFL only appears in historical proxy panel and Dec-2026 single-book ML. Multi-season moneylines with real Kalshi quotes are not available (results.jsonl contains only props; Dec-2026 ML settled from events scores with DraftKings single-book consensus only).

## 3. Guardrail-3 empirical maker fill / adverse selection (shadow_sim.parquet)

Rows 9,989; dates 10; games 435; sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}; median minutes_to_tip 21.4; 60s polling late window (T-~20m to tip).

| Variant | n | fills | fill rate | E[y\|fill] | E[y\|all] | adverse vs all | adverse vs unfilled | ROI fill-cond (ceil maker) | ROI fill-cond (taker rate stress) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| passive bid | 9989 | 1260 | 12.61% | 0.5270 | 0.5057 | +2.13pp | +2.44pp | -0.97% | -2.28% |
| bid+1c passive | 9989 | 2508 | 25.11% | 0.5104 | 0.5057 | +0.47pp | +0.63pp | -1.78% | -2.89% |

Band and sport breakdowns are in JSON (`guardrail3_shadow_sim.cells`). The 60-second cache shows positive raw fill-selection overall but negative adverse selection in 65-80c (-0.95pp) and 35-65c (-0.13pp) and negative fill-conditional maker ROI for both passive variants. Guardrail-3 is priced in every maker-priced claim below.

## 4. F3 real-Kalshi prop panel: fee swing, empirical fills, adverse repricing

### 4.1 QTL empirical fill-through and adverse selection by horizon (real Kalshi quotes, strict future-ask rule)

| Horizon | n entries | with future quote | dates | bid fill | bid adverse vs all | bid fill-cond ROI | bid+1c fill | bid+1c adverse | bid+1c fill-cond ROI | next-quote median dt (s) | mean next-ask drift (c) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T-30m | 29,738 | 0 | 18 | 0.00% | +0.00pp | n/a | 0.00% | +0.00pp | n/a | 0 | +0.00 |
| T-60m | 30,445 | 29,337 | 18 | 7.06% | -7.57pp | -7.89% | 12.63% | -5.76pp | -6.25% | 1821 | +0.18 |
| T-90m | 29,358 | 29,223 | 17 | 12.35% | -7.27pp | -7.75% | 21.25% | -5.94pp | -6.21% | 1738 | +0.02 |
| T-180m | 29,421 | 29,421 | 17 | 20.86% | -3.97pp | -4.95% | 33.50% | -2.49pp | -4.26% | 1813 | -0.04 |

**Resting-leg timing limitation:** quote_time_log snapshots are ~30 min apart (median next-quote dt in table); 30s/60s/120s/300s tick windows do not exist in this archive, so the requested short-window empirical drift is not estimable. The 60s shadow_sim buffer (Section 3) is the only sub-minute fill evidence; the parametric grid below supplies the requested sensitivity.

### 4.2 F3 multi-book consensus T-60: primary policies, OOS

IS dates ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07'] (n=422); OOS dates ['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-16', '2026-12-17', '2026-12-23'] (n=713); primary signal cons_shin - mid >= 1c gives OOS n=259 across 6 dates. Calibrated book weights: {'bf_Bovada': 0.42084183514116386, 'bf_Dabble': 0.6535710126273412, 'bf_DraftKings': -0.22133072592400743, 'bf_Pinnacle': 0.30227018045086157, 'bf_Underdog': -0.3030137391389287}; shrink lambda=0.9.

| Policy | n signals / fills | fill rate | adverse vs all | net ROI | CI_gid 95% | t-stat | Sharpe (daily) | max DD | fee drag bps | mean fee c |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| naive taker @ ask | 259 / 259 | 100.00% | +0.00pp | -9.30% | [-0.21020073002824669, 0.03812020218823031] | -1.76 | -6.26 | 47.865 | 549.6 | 2.0 |
| maker bid empirical fill | 259 / 38 | 14.67% | -16.40pp | -39.71% | [-0.7094320086981062, -0.013111433244127375] | -2.19 | -8.2 | 19.281 | 287.0 | 1.0 |
| maker bid+1c empirical fill | 259 / 51 | 19.69% | -13.92pp | -32.24% | [-0.6130038841448334, -0.027404189322528593] | -2.11 | -7.54 | 18.334 | 284.2 | 1.0 |

**Threshold grid (OOS, edge vs mid >= t):**

| Threshold | n OOS | dates | naive taker ROI | maker bid+1c empirical ROI | maker fill | maker adverse vs all |
|---|---:|---:|---:|---:|---:|---:|
| >= 0c | 356 | 6 | -8.00% | -14.10% | 17.13% | -8.74pp |
| >= 1c | 259 | 6 | -9.30% | -32.24% | 19.69% | -13.92pp |
| >= 2c | 187 | 6 | -9.15% | -48.98% | 19.79% | -19.08pp |
| >= 3c | 143 | 5 | -12.36% | -51.69% | 23.08% | -17.02pp |
| >= 5c | 109 | 5 | -15.21% | -41.45% | 25.69% | -10.58pp |

**Break-even fill rate by edge bucket (primary OOS, cumulative thresholds):**

| Edge bucket | n | empirical fill | y\|fill | EV taker c | EV maker per filled c | break-even fill vs taker | break-even fill zero EV |
|---|---:|---:|---:|---:|---:|---|---|
| 1c_plus | 259 | 19.69% | 0.2353 | -3.84c | -11.20c | never (maker fill EV<=0) | never (maker fill EV<=0) |
| 2c_plus | 187 | 19.79% | 0.1622 | -3.56c | -15.57c | never (maker fill EV<=0) | never (maker fill EV<=0) |
| 3c_plus | 143 | 23.08% | 0.1515 | -4.54c | -16.21c | never (maker fill EV<=0) | never (maker fill EV<=0) |
| 5c_plus | 109 | 25.69% | 0.1786 | -5.10c | -12.64c | never (maker fill EV<=0) | never (maker fill EV<=0) |

Disjoint edge buckets and detailed cells are in JSON under `f3_props_multi_book_T60.primary_policies_OOS.breakeven_by_edge_bucket`.

### 4.3 Parametric resting-leg sensitivity grid (F3 multi-book OOS, signal >=1c)

| Limit | fill_rate | drift c | policy | net ROI | EV c/contract | CI_gid |
|---|---:|---:|---|---:|---:|---|
| bid | 0.30 |  | cancel | -3.67% | -0.43c | [-0.16479290696092133, 0.07360002145903552] |
| bid | 0.30 | 0 | chase | -7.68% | -3.12c | [-0.18546476255229055, 0.05600013659991146] |
| bid | 0.30 | 2 | chase | -10.76% | -4.52c | [-0.21327116383526776, 0.020532018216758437] |
| bid | 0.30 | 4 | chase | -13.64% | -5.92c | [-0.23924153587010943, -0.01227830913061062] |
| bid | 0.50 |  | cancel | -3.67% | -0.71c | [-0.1647929069609213, 0.07360002145903553] |
| bid | 0.50 | 0 | chase | -6.57% | -2.64c | [-0.17552424037591924, 0.06958707946946648] |
| bid | 0.50 | 2 | chase | -8.85% | -3.64c | [-0.19606816654796644, 0.043352893184061804] |
| bid | 0.50 | 4 | chase | -11.01% | -4.64c | [-0.2156130503896859, 0.018364620005557948] |
| bid | 0.70 |  | cancel | -3.67% | -1.00c | [-0.1647929069609213, 0.07360002145903553] |
| bid | 0.70 | 0 | chase | -5.44% | -2.15c | [-0.16533779979826793, 0.0835243134690385] |
| bid | 0.70 | 2 | chase | -6.85% | -2.75c | [-0.178095562674018, 0.06710961936361075] |
| bid | 0.70 | 4 | chase | -8.22% | -3.35c | [-0.19046914055224368, 0.051184860164722054] |
| bid | 0.85 |  | cancel | -3.67% | -1.21c | [-0.16479290696092133, 0.07360002145903552] |
| bid | 0.85 | 0 | chase | -4.56% | -1.79c | [-0.157531037642696, 0.09395275710889489] |
| bid | 0.85 | 2 | chase | -5.29% | -2.09c | [-0.16407943889475285, 0.08552340654761668] |
| bid | 0.85 | 4 | chase | -6.00% | -2.39c | [-0.1705268104140346, 0.07722296965189371] |
| bid1c | 0.30 |  | cancel | -4.41% | -0.52c | [-0.17115304995930228, 0.0672488944087711] |
| bid1c | 0.30 | 0 | chase | -7.89% | -3.21c | [-0.18720262419515718, 0.053118302949922966] |
| bid1c | 0.30 | 2 | chase | -10.95% | -4.61c | [-0.2148924162337596, 0.017840181357355066] |
| bid1c | 0.30 | 4 | chase | -13.82% | -6.01c | [-0.24075753483099066, -0.014730735908993929] |
| bid1c | 0.50 |  | cancel | -4.41% | -0.86c | [-0.1711530499593023, 0.0672488944087711] |
| bid1c | 0.50 | 0 | chase | -6.92% | -2.78c | [-0.17848762799837817, 0.0646688943315378] |
| bid1c | 0.50 | 2 | chase | -9.18% | -3.78c | [-0.1988858354749398, 0.03867236630847287] |
| bid1c | 0.50 | 4 | chase | -11.33% | -4.78c | [-0.21829549156845784, 0.013915270420328793] |
| bid1c | 0.70 |  | cancel | -4.41% | -1.21c | [-0.17115304995930233, 0.0672488944087711] |
| bid1c | 0.70 | 0 | chase | -5.93% | -2.36c | [-0.1695835705947739, 0.07647569270597986] |
| bid1c | 0.70 | 2 | chase | -7.33% | -2.96c | [-0.18221273216262784, 0.060375211133675874] |
| bid1c | 0.70 | 4 | chase | -8.68% | -3.56c | [-0.19446346507525306, 0.04474931311666866] |
| bid1c | 0.85 |  | cancel | -4.41% | -1.47c | [-0.1711530499593023, 0.06724889440877112] |
| bid1c | 0.85 | 0 | chase | -5.17% | -2.04c | [-0.16277772190790094, 0.08550409884419276] |
| bid1c | 0.85 | 2 | chase | -5.89% | -2.34c | [-0.16924504770161147, 0.07725707666155043] |
| bid1c | 0.85 | 4 | chase | -6.59% | -2.64c | [-0.1756132088658093, 0.069134438614032] |

(a) cancel-on-timeout leaves unfilled PnL=0; (b) chase-as-taker-on-timeout buys at ask + drift cents with taker fee. Full 2 limits x 4 fill rates x (1 cancel + 5 drift) grid is in JSON.

### 4.4 F3 extended consensus (>=1 book) and threshold grid

IS dates ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10'] (n=2505); OOS dates ['2026-12-16', '2026-12-17', '2026-12-23'] (n=1562); OOS n=623.

| Policy | n | net ROI | CI_gid | t-stat | fee drag bps |
|---|---:|---:|---|---:|---:|
| naive taker | 623 | -14.55% | [-0.27247953594182783, -0.02486219525559486] | -1.99 | 725.8 |
| maker bid empirical | 53 | -53.94% | [-0.8181838833588039, -0.21962845911845413] | -4.55 | 569.7 |
| maker bid+1c empirical | 88 | -38.71% | [-0.6547825564674832, -0.09227404291418542] | -1.85 | 531.3 |

Threshold grid (OOS, edge vs mid >= t) is in JSON (`f3_props_extended_consensus_T60.threshold_grid_OOS` and `f3_props_multi_book_T60.threshold_grid_OOS`).

### 4.5 F3 moneyline secondary (DraftKings single-book; settlement from events scores)

Dec-2026 master.db ML quotes have only DraftKings (n_books=1); multi-book ML consensus is unavailable except 3 days in `snapshots.line_snapshot`. This panel is secondary and excluded from EDGE certification.

Coverage: 632 matched entries, 13 dates, sports {'NHL': 288, 'NBA': 264, 'NFL': 80}. Primary OOS n=43: naive taker ROI +4.17%, maker bid+1c empirical ROI -21.26% (fill 20.93%).

## 5. Multi-season historical real-vig consensus walk-forward (proxy quotes)

### 5.1 Historical NBA sharp_legs (real multi-book consensus, avg 4.7-6.5 books, 2023-24..2025-26)

Legs n=139,755; market breakdown {'player_points': 36614, 'player_rebounds': 36192, 'player_assists': 34366, 'player_threes': 32583}; seasons {'2024-25': 50070, '2025-26': 47398, '2023-24': 42287}. Implied Kalshi quote: ask=consensus ask, bid=2*fair-ask; maker cancel f=0.50 with 1pp adverse-selection stress (documented proxy grid; no EDGE certification).

**Fold F1: train ['2023-24'] -> test 2024-25** (train n=42,287, test n=50,070, lambda=1.00)

| Threshold (p_cal - fair) | n | naive taker ROI | maker f=.50 cancel ROI | maker chase 2c ROI | taker t | maker t | fee swing c | fee drag swing bps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 25,027 | -6.57% | +4.60% | -3.16% | -11.84 | 7.02 | 1.00 | 161.5 |
| 0.01 | 18,930 | -6.15% | +5.11% | -2.67% | -9.74 | 7.1 | 1.00 | 157.6 |
| 0.02 | 10,058 | -5.96% | +5.42% | -2.37% | -7.28 | 5.58 | 0.99 | 151.8 |
| 0.03 | 3,592 | -5.21% | +6.36% | -1.50% | -3.89 | 4.08 | 0.99 | 147.1 |
| 0.05 | 317 | +1.18% | +13.64% | +5.14% | 0.28 | 2.64 | 1.00 | 151.1 |
Baseline simple shrunk consensus prior: zero qualifying OOS signals.

Maker adverse-selection stress (primary 1c threshold; f=0.50 cancel; proxy implied bid): delta 0pp -> ROI +7.07% (t=9.86); delta 1pp -> ROI +5.11% (t=7.1); delta 2pp -> ROI +3.15% (t=4.34); delta 3pp -> ROI +1.18% (t=1.58); delta 5pp -> ROI -2.74% (t=-3.94). Proxy positive ROI shrinks to ~+0.8-1.2% at 3pp adverse selection and turns negative at 5pp; QTL real-Kalshi OOS signal fills show 6.7-13.9pp adverse selection, so this proxy result is not deployable and cannot certify EDGE.

**Fold F2: train ['2023-24', '2024-25'] -> test 2025-26** (train n=92,357, test n=47,398, lambda=1.00)

| Threshold (p_cal - fair) | n | naive taker ROI | maker f=.50 cancel ROI | maker chase 2c ROI | taker t | maker t | fee swing c | fee drag swing bps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 23,696 | -6.97% | +4.09% | -3.61% | -12.14 | 6.03 | 1.00 | 162.6 |
| 0.01 | 17,607 | -6.45% | +4.71% | -3.02% | -9.97 | 6.13 | 1.00 | 158.6 |
| 0.02 | 8,572 | -5.82% | +5.54% | -2.25% | -6.59 | 5.2 | 1.00 | 152.7 |
| 0.03 | 2,646 | -3.53% | +8.28% | +0.24% | -2.22 | 4.57 | 1.00 | 149.1 |
| 0.05 | 144 | -19.05% | -9.72% | -16.18% | -2.63 | -1.15 | 1.00 | 152.8 |
Baseline simple shrunk consensus prior: zero qualifying OOS signals.

Maker adverse-selection stress (primary 1c threshold; f=0.50 cancel; proxy implied bid): delta 0pp -> ROI +6.68% (t=8.8); delta 1pp -> ROI +4.71% (t=6.13); delta 2pp -> ROI +2.74% (t=3.47); delta 3pp -> ROI +0.77% (t=0.81); delta 5pp -> ROI -3.17% (t=-4.52). Proxy positive ROI shrinks to ~+0.8-1.2% at 3pp adverse selection and turns negative at 5pp; QTL real-Kalshi OOS signal fills show 6.7-13.9pp adverse selection, so this proxy result is not deployable and cannot certify EDGE.

### 5.2 Historical all-sport real-vig consensus fee swing (NBA consensus_main / NFL+NHL book_contract)

Real-vig rows n=250,264; translated_main_fair rows dropped=631,421 (never used). Proxy quotes: ask=consensus ask, bid=2*fair-ask.

| Sport | Season | n | mean ask | mean hit | fee taker c | fee maker c | fee swing c | taker net ROI | maker f=.50 cancel (adv 1pp) ROI | fee drag swing bps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 2023-24 | 49,424 | 0.5345 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.82% | +0.92% | 166.8 |
| NBA | 2024-25 | 50,512 | 0.5342 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.78% | +0.87% | 167.0 |
| NBA | 2025-26 | 47,950 | 0.5341 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.77% | +0.85% | 167.1 |
| NFL | 2023-24 | 25,258 | 0.5335 | 0.5000 | 1.96 | 1.00 | 0.96 | -9.61% | +0.72% | 173.1 |
| NFL | 2024-25 | 27,650 | 0.5334 | 0.5000 | 1.99 | 1.00 | 0.99 | -9.63% | +0.69% | 171.4 |
| NFL | 2025-26 | 29,168 | 0.5331 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.61% | +0.64% | 166.7 |
| NHL | 2023-24 | 8,046 | 0.5336 | 0.5000 | 1.91 | 1.00 | 0.91 | -9.53% | +0.78% | 157.4 |
| NHL | 2024-25 | 6,070 | 0.5330 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.57% | +0.61% | 171.2 |
| NHL | 2025-26 | 6,186 | 0.5333 | 0.5000 | 2.00 | 1.00 | 1.00 | -9.63% | +0.67% | 171.4 |

These are proxy fee-schedule counterfactuals on real-vig consensus, not executable Kalshi quotes; they cannot certify EDGE. Historical moneylines with real-vig multi-book consensus across 2023-2026 are not available (game_lines has only DraftKings 2026 and nflverse spread/total; odds_hist/master quotes cover props or 2026 only).

## 6. Promotion gate & verdict

- Rule: PASS requires positive net OOS ROI in every OOS fold with t>=2.0 and >=200 qualifying trades. EDGE=True only from real-Kalshi + real-vig F3 folds; proxy panels never certify EDGE.
- F3 multi-book maker fold pass: [{'fold': 'F3_OOS_A', 'n': 117, 'n_fill': 27, 'net_roi': -0.33847850055126794, 't_stat': -1.6353835571162947, 'pass': False}, {'fold': 'F3_OOS_B', 'n': 142, 'n_fill': 24, 'net_roi': -0.3055555555555556, 't_stat': -1.31106200482458, 'pass': False}]; all-pass=False.
- F3 OOS primary signals n=259 (multi-book matched subset is limited by sportsbook alt-line coverage; OOS fold n may be <200, which itself fails the gate sample floor).
- Historical NBA maker fold pass: [{'fold': 'F1', 'n': 18930, 'net_roi': 0.051091965400735344, 't_stat': 7.100818288812629, 'pass': True}, {'fold': 'F2', 'n': 17607, 'net_roi': 0.04709336294089073, 't_stat': 6.134075709405418, 'pass': True}]; all-pass=True.
- **Verdict: NO EDGE** (EDGE=False). EDGE only permitted from real-Kalshi + real-vig consensus F3 folds; historical proxy panel can never certify EDGE. Promotion gate requires positive net ROI in every OOS fold with t>=2.0 and >=200 qualifying trades.

## 7. Why the fee swing did not certify an edge

- **Ceil fee compression:** the 4x rate advantage (0.0175 vs 0.07) collapses to 1 cent vs 2 cents at mid prices under the mandatory ceil-cent schedule, and to 0 cents at high/low prices where both round to the same 1-cent minimum. Realized fee-drag swing is therefore ~1c per contract at mid prices, not the ~1.25c continuous-rate difference.
- **Spread + adverse selection:** crossing the ask pays the full spread plus 2c taker fee; posting at bid saves the spread and ~1c fee but fills selectively (QTL empirical fill rates ~10-20%, and fill-conditional hit rates differ from all signals; shadow_sim 60s buffer shows negative fill-conditional maker ROI overall and negative adverse selection in mid/high price bands). Fill rates are far below the break-even fill rate needed to match taker EV in most edge buckets.
- **Consensus calibration:** real-vig sportsbook consensus is well calibrated to realized hits in the F3 matched subset; after exact fees and spread there is no statistically robust positive net ROI across chronological OOS folds; historical proxy folds are proxy-only (implied bid = 2*fair-ask) and turn negative under 5pp adverse selection; they cannot certify EDGE.
- **Coverage limits (honest):** Kalshi ladder rungs beyond sportsbook alt-line coverage, absence of NFL props in quote_time_log, absence of settled moneyline results in results.jsonl (ML settled from events scores, DraftKings single-book only), and ~30-min QTL cadence preventing 30-300s markout measurement. These limits are documented, not hidden.

## 8. Artifacts

- JSON: `research/freebuff_runs/xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk.json`
- Markdown: `research/freebuff_runs/xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk.md`
- Script: `research/freebuff_runs/xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk.py`
- Work scripts: `research/freebuff_runs/xres038_work/`