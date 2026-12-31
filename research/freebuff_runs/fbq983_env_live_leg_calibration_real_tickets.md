# FBQ-983: Live versus pregame leg calibration on real tickets at their actual asks

- Study: `FBQ-983` | generated: 2026-12-31T04:17:12Z | seed: 9832026 | B=2000
- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 246 | BH q<=0.05: 20 (beneficial 5) | Holm<=0.05: 0
- Pre-registered primary test: `excess_live_minus_pregame | side_ask>=0.8` (definition=union explicit-or-inferred; endpoint = mean(hit - ask))

## Bottom Line (strongest counterargument first)
- **Counterargument:** The market already prices in-game information: under the union definition the live hit rate at ask>=0.8 is only +1.6 points above ask before fees (and -5.5 points under strict field flags), the exact ceil taker fee (~1.5-2.5 cents on an 0.80-0.95 contract) plus any bid/ask spread eats that residual, and Blaine's fills are selected tickets rather than a random sample of live opportunities, so any positive live residual could be selection rather than mispricing.
- **Verdict basis:** INCONCLUSIVE. strict per-leg explicit live coverage is below the >=15 ET date threshold (reported sensitivity; the preregistered gate applies to the union definition); preregistered primary excess contrast lower CI <= 0; fee-adjusted OOS ROI at real asks not > 0 for every adequately sized live cell; model does not beat Kalshi mid on log-loss; model does not beat the real Kalshi ask on log-loss; primary-population live ET dates (union, graded, non-holdout, ask>=0.8) 12 < 15 (brief mandatory INCONCLUSIVE gate: live legs < 50 or < 15 ET dates); no Holm <=0.05.
- **Confidence:** high that the local live sample is underpowered for the 0.80+ hypothesis (primary population 12 ET dates / 1891 live legs vs the required 15 dates; field-flag definitions cover only 8-9 dates), and no significant live edge was detected under any definition or endpoint; low confidence in extrapolating either way from 12 nights

## Data, Coverage and Guardrails
- Raw `data/real_kalshi_combos.jsonl` read-only: rows=2881, tickers=697, leg_grades=674, event types={'settlement': 690, 'NONE': 390, 'missed_legs_final_regrade': 290, 'combo_fill': 219, 'accept_fill': 77, 'accept_fill_reconstructed': 47, 'leg_grades_update': 34, 'close': 19}.
- Ticket panel=674 (primary_ok=340, live known=213); leg panel=20783 rows; ET slate dates=51 (2026-10-21..2026-12-30); start_utc vs ticker-date audit={'start_vs_ticker_match': 11165, 'start_vs_ticker_mismatch': 371}.
- Prices: side_ask present=20,783; side_bid present=14,418 (share 0.694); recorded close present=8,922 (share 0.429); export audit={'exists': True, 'path': '/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv', 'rows': 24798, 'close_keys': 5326, 'fill_keys': 9772, 'brief_path_exists': False}.
- Guardrails: no SQLite opened; translated_main_fair/synthetic-ask rows used=0 (all prices are recorded real Kalshi side_ask on graded legs); exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; DNP/void outcomes excluded (outcome in hit/miss only); ET slate dates from America/New_York (UTC start converted before joining); Nov 28-29 2026 never fitted or evaluated; Dec 28-30 2026 reserve-excluded from primary; no maker-ROI claim; no bets/APIs.
- Brief export path `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` exists=False; alternate `research/claude_handoff/real_ticket_legs_export.csv` used read-only for recorded closing prices only.

## Live classification and mandatory sample gate
- Primary (preregistered) definition = `union`: per-leg explicit flag (`live`/`is_live`/`in_game`/`phase=='live'`/`live_note`) OR ticket-level live flag OR placement-inferred (placement UTC >= game start UTC). Pregame = at least one explicit False and no True; legs with no information are excluded.

| live definition | live legs | pregame legs | live ET dates | live legs ask>=0.80 | live ask>=0.80 dates | gate>=15 dates |
|---|---:|---:|---:|---:|---:|---|
| strict_explicit | 810 | 6,557 | 8 | 793 | 8 | FAIL |
| ticket_level | 6,537 | 2,611 | 9 | 6,302 | 8 | FAIL |
| union_primary | 7,149 | 9,302 | 16 | 6,897 | 15 | PASS |
- Explicit-vs-inferred leg agreement: n=5636, agree=5319 (94.4%).
- Gate (primary union): **True**; gate (strict explicit): **False**; gate (ticket level): **False**.
- Brief mandatory gate on the **primary test population** (union, graded, non-holdout, ask>=0.8): live legs=1891 (PASS vs 50), live ET dates=12 (FAIL vs 15) -> verdict = INCONCLUSIVE when either fails (panel-wide union gate above passes because it also counts legs excluded from the primary test: void/incomplete tickets and holdout dates).
- Gate reasons: ['strict_explicit: live ET dates 8 < 15', 'ticket_level: live ET dates 9 < 15']

## Reliability by ask band and class (all asks)
| class | ask_band | n | dates | hit_rate | ask_mean | excess | Brier | log-loss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| live | a<0.50 | 9 | 2 | 0.6667 | 0.3644 | +0.3022 | 0.3047 | 0.8449 |
| pregame | a<0.50 | 7 | 2 | 0.2857 | 0.4243 | -0.1386 | 0.1980 | 0.5860 |
| live | a0.50-0.70 | 71 | 6 | 0.5352 | 0.6335 | -0.0983 | 0.2584 | 0.7113 |
| pregame | a0.50-0.70 | 235 | 16 | 0.6255 | 0.6218 | +0.0037 | 0.2286 | 0.6492 |
| live | a0.70-0.80 | 172 | 9 | 0.7384 | 0.7520 | -0.0136 | 0.1929 | 0.5738 |
| pregame | a0.70-0.80 | 878 | 21 | 0.7130 | 0.7589 | -0.0459 | 0.2039 | 0.5972 |
| live | a0.80-0.90 | 1,410 | 14 | 0.8340 | 0.8632 | -0.0291 | 0.1391 | 0.4522 |
| pregame | a0.80-0.90 | 4,200 | 30 | 0.8562 | 0.8580 | -0.0018 | 0.1218 | 0.4067 |
| live | a0.90-0.95 | 4,152 | 15 | 0.9273 | 0.9173 | +0.0100 | 0.0677 | 0.2622 |
| pregame | a0.90-0.95 | 3,489 | 27 | 0.9031 | 0.9199 | -0.0168 | 0.0879 | 0.3208 |
| live | a>=0.95 | 1,335 | 13 | 0.9618 | 0.9654 | -0.0036 | 0.0367 | 0.1653 |
| pregame | a>=0.95 | 493 | 20 | 0.9635 | 0.9665 | -0.0030 | 0.0349 | 0.1523 |

## Preregistered primary test (side_ask >= 0.80, real asks)
### strict_explicit
- n_live=299 (6 ET dates), n_pregame=2,901 (6 ET dates)
- live hit=0.8495 vs ask=0.9044 -> excess=-0.0549; pregame hit=0.9173 vs ask=0.9064 -> excess=+0.0109
- unmatched excess diff (live-pregame)=-0.0658 date CI [-0.18107283291668322, -0.025607460362179174] p=0.0110; game CI [-0.15670688294294685, -0.027843462474124878] p=0.0030
- matched (ask band x n_legs bin) diff=-0.0698 date CI [-0.1182, +0.0400] p=0.1559; game CI [-0.2157, -0.0251] p=0.0210 (strata=9, live=299, pregame=2901)
- multiplicity: BH q=0.6849432426643821, Holm=1.0
- price-matched placebo (permute class within strata): obs=-0.0698, perm_mean=+0.0002, p=0.0010 (n_perm=1000)

### ticket_level
- n_live=1,552 (5 ET dates), n_pregame=1,476 (11 ET dates)
- live hit=0.9465 vs ask=0.9175 -> excess=+0.0290; pregame hit=0.8780 vs ask=0.8797 -> excess=-0.0017
- unmatched excess diff (live-pregame)=+0.0307 date CI [-0.1398572206290258, 0.05254751245681307] p=0.3582; game CI [-0.009848158270720707, 0.062013216416592576] p=0.1449
- matched (ask band x n_legs bin) diff=-0.0042 date CI [-0.1112, +0.0237] p=0.4669; game CI [-0.0413, +0.0281] p=0.7786 (strata=12, live=1552, pregame=1476)
- multiplicity: BH q=0.8374073832648893, Holm=1.0
- price-matched placebo (permute class within strata): obs=-0.0042, perm_mean=-0.0004, p=0.7612 (n_perm=1000)

### union_primary
- n_live=1,891 (12 ET dates), n_pregame=5,768 (25 ET dates)
- live hit=0.9307 vs ask=0.9150 -> excess=+0.0157; pregame hit=0.8830 vs ask=0.8902 -> excess=-0.0072
- unmatched excess diff (live-pregame)=+0.0230 date CI [-0.06569488781559449, 0.04270225732568227] p=0.5847; game CI [-0.00962283507637116, 0.04799577458135619] p=0.1629
- matched (ask band x n_legs bin) diff=+0.0261 date CI [-0.0611, +0.0468] p=0.6117; game CI [-0.0044, +0.0523] p=0.1049 (strata=12, live=1891, pregame=5768)
- multiplicity: BH q=0.8854416722274701, Holm=1.0
- price-matched placebo (permute class within strata): obs=+0.0261, perm_mean=+0.0002, p=0.0030 (n_perm=1000)

## Fee-adjusted single-leg ROI at real asks (exact ceil taker fee)
| class | band | n | dates | wins | excess_before_fee | sum_pnl_$ | sum_stake_$ | ROI(agg) | ROI date CI | ROI game CI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| live | ALL | 2,007 | 13 | 1842 | +0.0150 | 8.33 | 1833.67 | +0.0045 | [-0.07132199766124829, 0.027364686176572187] | [-0.024142273935532945, 0.03132553665890239] |
| pregame | ALL | 6,593 | 25 | 5656 | -0.0117 | -155.71 | 5811.71 | -0.0268 | [-0.039198213342105354, -0.014103044021109571] | [-0.049432283194534986, -0.007789367132854355] |
| live | a0.70-0.80 | 84 | 7 | 61 | -0.0270 | -3.95 | 64.95 | -0.0608 | [-0.22362485885932848, 0.26678430657568025] | [-0.2308283157585792, 0.1133179241999765] |
| pregame | a0.70-0.80 | 633 | 18 | 444 | -0.0566 | -48.47 | 492.47 | -0.0984 | [-0.1493683177272523, -0.002579105160012706] | [-0.22536013959442666, 0.013645518274525505] |
| live | a0.80-0.90 | 305 | 11 | 250 | -0.0342 | -14.02 | 264.02 | -0.0531 | [-0.15538570244936314, 0.01140630530740465] | [-0.1285182907059604, -0.0036314910922520213] |
| pregame | a0.80-0.90 | 3,045 | 25 | 2598 | -0.0048 | -49.51 | 2647.51 | -0.0187 | [-0.041128451824015845, 0.0038468336928360438] | [-0.043096158446639464, 0.005130923832519858] |
| live | a0.90-0.95 | 1,202 | 12 | 1129 | +0.0235 | 16.24 | 1112.76 | +0.0146 | [-0.10997976714280948, 0.023566624309031045] | [-0.02221914513962236, 0.04104820596659412] |
| pregame | a0.90-0.95 | 2,323 | 24 | 2108 | -0.0116 | -50.09 | 2158.09 | -0.0232 | [-0.04432543297520915, 0.005963502491043221] | [-0.04834473083923882, 0.0005550825715869714] |
| live | a>=0.95 | 384 | 9 | 381 | +0.0311 | 8.11 | 372.89 | +0.0217 | [-0.022733600058118753, 0.031734094176564656] | [0.009412371775900062, 0.03120832931284887] |
| pregame | a>=0.95 | 400 | 17 | 387 | -0.0006 | -4.23 | 391.23 | -0.0108 | [-0.04237834871067992, 0.003345514360085312] | [-0.03460920784657253, 0.00862700973448617] |
- live vs pregame ROI contrast: diff=+0.0350 date CI [-0.04615477008041828, 0.059838022952468886] p=0.3708; game CI [-0.0022247041913355694, 0.06701601143373874] p=0.0690

## Walk-forward calibration model on the real-ticket leg panel
| fold | n_train | n_test | dates | Brier_ask | Brier_model | d(LL model-ask) | d(LL model-mid) | d(LL model-close) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WF1 | 3,034 | 2,166 | 7 | 0.1285 | 0.1290 | +0.0012 | +0.0025 | +0.0000 |
| WF2 | 5,200 | 1,737 | 7 | 0.1258 | 0.1259 | -0.0002 | +0.0048 | -0.0055 |
| WF3 | 6,937 | 4,586 | 7 | 0.0930 | 0.0936 | +0.0039 | +0.0030 | -0.0067 |
- pooled OOS n=8,489 dates=21: Brier ask=0.1088 model=0.1092 (d=+0.0004); log-loss ask=0.3645 model=0.3669 (d=+0.0024)
- vs Kalshi mid: n=8,073 dLL=+0.0033 (date CI +0.0006, +0.0054 p=0.0200); dBrier=+0.0009
- vs recorded close (clv_ledger/postmortem close mid, B1_market_close analog): n=4,114 dLL=-0.0035 (date CI -0.0089, +0.0011 p=0.1549); dBrier=-0.0013
- fee-adjusted rule ROI (OOS, p_model > ask + fee): n=117 dates=5 ROI=0.040668218540325846 date CI=[-0.1907902342189556, 0.11823334105515913] game CI=[-0.08982119820639119, 0.17234450948422705]

## Mandatory feature discovery (strict WF OOS, all candidates in BH/Holm)
| candidate | coverage | cells | median dBrier | median dLL | share improve Brier | min p (date) |
|---|---:|---:|---:|---:|---:|---:|
| pbp_q1_stint_sec_prior20 | 0.671 | 10 | 8.223849156897575e-06 | 1.65958124574757e-05 | 0.3 | 0.14592703648175911 |
| pbp_foul_exit_rate_prior20 | 0.671 | 10 | 1.7716975118903563e-05 | 3.697726815641341e-05 | 0.3 | 0.001999000499750125 |
| pbp_reentry_rate_prior20 | 0.671 | 10 | -2.2379845635205555e-06 | -8.84445868467273e-06 | 0.5 | 0.09095452273863068 |
| pbp_close_min_share_prior20 | 0.563 | 10 | 3.1459009203764403e-05 | 6.24553972270519e-05 | 0.4 | 0.20889555222388806 |
| pbp_scoring_rate_prior20 | 0.812 | 10 | 2.9019815027170016e-05 | 5.850772469445531e-05 | 0.4 | 0.07296351824087956 |
| mkt_move_vol | 1.000 | 10 | -7.744827368738098e-08 | 3.8463740067755545e-07 | 0.5 | 0.0009995002498750624 |
| mkt_move_dir | 1.000 | 10 | -6.606154050320335e-08 | 8.56622898171062e-08 | 0.5 | 0.0009995002498750624 |
| sched_rest_adv | 0.986 | 10 | 4.27958139011603e-06 | 8.64128098609006e-06 | 0.5 | 0.04297851074462768 |
| sched_fatigue_stack | 1.000 | 10 | -3.7978528829725154e-06 | -7.425085009046329e-06 | 0.5 | 0.01899050474762619 |
| mkt_vig_total | 1.000 | 10 | -4.124519061586698e-07 | -2.5619920934809553e-06 | 0.5 | 0.0069965017491254375 |

- Verified source columns: verified local columns: fs_nba_base max_span/open_lead/rest_adv/po+pu vig/b2b/three_in_four/four_in_six/travel_miles/games_last7 + fbq959 landmarks/transitions PBP (Q1 stint, foul-exit rate, re-entry rate, close-min share, scoring rate; all shift(1) prior-20 rolling, no same-game leakage)
- F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26; negative delta = model better than market-recalibrated baseline.

## Dec-2026 F3 secondary execution check
- Coverage audit: quote_time_log files=653, results.jsonl lines=38257, full pregame join rows=734149, ET dates=20; f3_fresh={'n': 66208, 'uniq': 66208, 'dates': 23, 'd0': '2026-12-03', 'd1': '2026-12-28', 'settled': 66208}; coverage gate(15 dates / 23k legs)=True
- quote_time_log pregame audit: {'n': 3774400, 'n_pregame': 3774400, 'n_live_tickers': 0} (quote_time_log is pregame-only, so F3 cannot test a live-vs-pregame contrast).
- Design B pooled OOS: n=28,324 dates=15; Brier mid=0.1370 model=0.1371 (d=+0.0000); log-loss mid=0.4377 model=0.4380 (d=+0.0003)
- B1 close subset: n=1,836 dates=8; Brier B1=0.2216 vs mid=0.2216; log-loss B1=0.6348 vs mid=0.6345
- fee-adjusted ROI rule: n=0 dates=0 ROI=None date CI=None

## Multiplicity
Global BH/Holm across all 246 formal p-value cells: BH q<=0.05 = 20 (beneficial 5), Holm<=0.05 = 0, min p = 0.0009995002498750624
- primary: n=3, BH<=0.05=0, Holm<=0.05=0, min_p=0.15592203898050974
- roi: n=33, BH<=0.05=5, Holm<=0.05=0, min_p=0.0009995002498750624
- leg_model: n=7, BH<=0.05=1, Holm<=0.05=0, min_p=0.001999000499750125
- feature_hist: n=200, BH<=0.05=14, Holm<=0.05=0, min_p=0.0009995002498750624
- f3_exec: n=3, BH<=0.05=0, Holm<=0.05=0, min_p=0.12093953023488256

## Pass/Fail gate
- Verdict: **INCONCLUSIVE**
  - strict per-leg explicit live coverage is below the >=15 ET date threshold (reported sensitivity; the preregistered gate applies to the union definition)
  - preregistered primary excess contrast lower CI <= 0
  - fee-adjusted OOS ROI at real asks not > 0 for every adequately sized live cell
  - model does not beat Kalshi mid on log-loss
  - model does not beat the real Kalshi ask on log-loss
  - primary-population live ET dates (union, graded, non-holdout, ask>=0.8) 12 < 15 (brief mandatory INCONCLUSIVE gate: live legs < 50 or < 15 ET dates)
  - no Holm <=0.05
- Deployable fix: False (deployable-fix criteria not met (union high-band live cells=3, strict=3, no_positive_contrast=False, verdict=INCONCLUSIVE))

## What Could Not Be Checked / Limitations
- Blaine's tickets are selected (protected picks / curated parlays), not a random sample of live opportunities: any live-vs-pregame gap mixes mispricing with selection.
- Strict per-leg explicit live flags cover only a handful of ET dates (below the >=15-date sensitivity threshold); the preregistered gate therefore applies to the union definition, and the strict-explicit result is reported as a coverage-limited sensitivity.
- Leg-level live flags are heterogeneous across row types (live / is_live / phase / live_note / ticket-level / placement-inferred); explicit-vs-inferred agreement is reported and all three definitions are scored as sensitivities.
- Recorded closing prices (B1_market_close analog) exist only for legs matched in research/claude_handoff/real_ticket_legs_export.csv; the brief's batch19 path does not exist.
- quote_time_log is pregame-only (verified by audit), so the Dec-2026 F3 panel cannot test a live-vs-pregame contrast; F3 is a secondary execution check of the calibration model only.
- No maker ROI: shadow_quotes.db is empty, so maker_fill_simulator was not run (CoS-064 G3).
- Historical feature discovery runs on fs_nba_base seasons 2023-24..2025-26 only (no 2026-27 rows in that parquet); Dec-2026 legs carry no PBP-derived features.
- Nov 28-29 2026 never fit or evaluated; Dec 28-30 2026 reserve-excluded from the primary test.

## Next Branches (if no edge)
1. Log synchronized per-leg in-game quote snapshots (entry bid/ask, timestamp, score state) for >=15 new ET dates so the primary test runs on a live quote panel instead of fill-time asks.
2. Extend the closing-price feed to every graded leg across all series and re-run the walk-forward leg model against ask, mid and close with equal coverage.
3. Test a live-only staleness rule (take the leg whose ask lags the current model fair by >5c) with a price-matched placebo once synchronized in-game quotes exist.
4. If live ROI stays significantly negative in every >=0.80 band, encode the avoidance rule as a pre-fill veto in the ticket builder and forward-test it on paper for >=15 ET nights.

Report: `research/freebuff_runs/fbq983_env_live_leg_calibration_real_tickets.md` | JSON: `research/freebuff_runs/fbq983_env_live_leg_calibration_real_tickets.json` | Script: `research/freebuff_runs/fbq983_env_live_leg_calibration_real_tickets.py` | Prereg: `research/freebuff_runs/fbq983_env_live_leg_calibration_real_tickets_prereg.json`
