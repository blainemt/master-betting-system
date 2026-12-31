# FBQ-979 — Team minutes conservation (240 total): teammate prop shifts

- Study: `FBQ-979` | generated: 2026-12-31T03:06:36Z | seed: 9792026 | B=2000
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, confidence=medium-high)
- Formal tests in global ledger: 124 | BH q<=0.05: 107 | Holm<=0.05: 0 | min BH q=+0.0012 | min Holm q=+0.1239

## Bottom Line (strongest counterargument first)
- **Counterargument:** the market already prices team-level 240-minute reallocations (books see injuries, starters and rotation news before props lock), and vig, spread and the 7% taker fee exceed any residual mispricing. Measured: historical fee-adjusted rule ROI -9.03% (ET-date CI [-0.10150490304505833, -0.07934968315927426], game CI [-0.10175648215862829, -0.07899544948859125], n=34929 bets/323 dates); the model's Brier change vs real-vig consensus close is +0.02928 and log-loss change +0.09874 — the conservation model does not beat the market.
- **Verdict basis:** h=71,203 real-vig historical rows over {'2023-24': 23190, '2024-25': 24689, '2025-26': 23324} and 470 ET dates; F3 real-Kalshi execution check 13,082 NBA rows / 17 ET dates. Gate components: {"roi_et_date_positive_ci_lo_gt_0": false, "roi_game_positive_ci_lo_gt_0": false, "bh_q_le_05": true, "holm_q_le_05": false, "n_bets_ge_50": true, "n_bet_dates_ge_15": true, "consistent_fold_direction": false, "model_beats_market_brier_logloss": false, "f3_beats_kalshi_mid_brier_logloss": false, "f3_beats_b1_close_brier_logloss": false, "f3_roi_et_date_positive_ci_lo_gt_0": false}.
- **Why no edge:** constrained minutes add real signal about teammate minutes but the predictive model does not beat the real-vig consensus fair probability on Brier/log-loss and the fee-adjusted rule after spread and exact ceil fees has no positive clustered-CI ROI; the market's closing consensus absorbs the conservation adjustment.

## Data & Fixed Split
- Parent reports: FBQ-959 (competing-risk live exits: NO EDGE, no live quotes) and FBQ-960 (coach first-substitution rotation: NO EDGE). Read first.
- Brief box path `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet` is absent; verified derived multi-season box used: `research/freebuff_runs/fbq_ac1229_1_work/inputs/nba_box.parquet` — rows=90,951, games=4,144, players=873, seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 11846}, range 2023-10-24..2026-12-26. This resolves the brief's 'limited multi-season player coverage' warning for NBA.
- Historical real-vig panel: `fs_nba_base.parquet` rows_raw=73,943, fair==ask synthetic dropped=0, spread<=0.05 rows=73,239, allocation join coverage=0.9772, base rows=71,203, games=1,279, dates=470, seasons={'2023-24': 23190, '2024-25': 24689, '2025-26': 23324}, po+pu-1 mean vig=0.0685; translated_main_fair used=0.
- 240-minute allocation: team-games=8,198, roster-player rows=130,671, players/team-game mean=15.9, constrained minutes sum mean=240.00 (min 240.0, max 240.0), max player minutes=44.0; own_trend mean=-0.00, peer_trend mean=-0.01.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26 (zero game overlap). F3 canonical FBQ-911 Design-B 3-fold rolling Origin on ET Dec-2026 (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27 capped 2026-12-26); fits only on each fold's earlier dates; Nov 28-29 never fitted.
- F3 coverage gate (quote_time_log-derived quotes_compact + results.jsonl): 29,269 legs / 29,269 tickers / 21 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); by sport=[{'sport': 'NBA', 'n_legs': 14654, 'dates': 18}, {'sport': 'NCAAB', 'n_legs': 12228, 'dates': 19}, {'sport': 'NHL', 'n_legs': 2387, 'dates': 15}]. NBA F3 panel rows=13,082, tickers=13,082, dates=17, games=109, close-mid coverage=1.0000; DNP/zero-min excluded=937.

## Model
- Strictly-prior box state per team-game: last-5 team-game decayed (0.7) minute weights w5, last-3 w3, last-10 mean/minutes CV/per-minute rates; roster = players with any minutes in prior 10 team games. Allocated 240 regulation minutes across the roster proportional to w5, capped at 48 minutes with proportional redistribution.
- Expected stat mean μ = c_stat × m_cons × ((sum_stat_prior10 + 100×r_global)/(sum_min_prior10 + 100)), where c_stat (scale) and NB2 dispersion α_stat are fitted per fold on training dates only; r_global from training box seasons only.
- p_model_over = 1 − NB2 CDF(floor(line); size=1/α, p=size/(size+μ)); under = 1 − over. Market baseline = real-vig consensus fair nv_over (historical B1 close proxy at ~9 min pre-tip) and Kalshi mid/fair_yes plus closing Kalshi mid (F3).
- Rule: both-side spread<=0.05, ask in [0.05,0.97), DNP/void excluded; edge = p_side − ask − ceil(0.07×ask×(1−ask)×100)/100; bet side with larger positive edge; profit = y − ask − fee; ROI = sum(profit)/sum(ask). No maker claim.

## Primary Historical Results (pooled F1+F2, real-vig consensus)
| Fold | n_test | n_bets | bet_dates | Brier model | Brier market | ΔBrier (model−market) | Δlogloss | ROI | ROI ET-date CI | ROI game CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| F1 | 24,689 | 18034 | 162 | 0.27562 | 0.24533 | +0.03029 | +0.10170 | -9.23% | [-0.10576983802907103, -0.07813529150688046] | [-0.10670751577661212, -0.07716182313605037] |
| F2 | 23,324 | 16895 | 161 | 0.27395 | 0.24574 | +0.02821 | +0.09562 | -8.82% | [-0.10593854663725531, -0.07130625684537507] | [-0.10417125317231019, -0.07197341085240523] |
| **Pooled** | 48,013 | 34929 | 323 | 0.27481 | 0.24553 | +0.02928 | +0.09874 | -9.03% | [-0.10150490304505833, -0.07934968315927426] | [-0.10175648215862829, -0.07899544948859125] |

- Clustered bootstrap (B=2000): ΔBrier ET-date [+0.02717,+0.03130] p=0.0010; game [+0.02726,+0.03136] p=0.0010. Δlogloss ET-date [+0.09100,+0.10621] p=0.0010; game [+0.09150,+0.10597] p=0.0010.
- ROI ET-date p=0.0010, q_bh=0.0012, q_holm=0.1239; game p=0.0010, q_bh=0.0012, q_holm=0.1239. Price-matched placebo: {"n_bets": 34929, "realized_roi": -0.09033638032330359, "placebo_mean_roi": -0.10124770689565736, "placebo_p95_roi": -0.09394921022783666, "p_beats_placebo": 0.024875621890547265}.

### Per-stat pooled cells
| Stat | n | n_bets | Brier model | Brier market | ΔBrier | Δlogloss | ROI | ROI ET-date CI | ROI game CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| PTS | 12,762 | 9592 | 0.28637 | 0.24932 | +0.03706 | +0.13502 | -9.17% | [-0.11095064867701716, -0.07170928535761466] | [-0.11069236889876147, -0.07170150941772548] |
| REB | 12,521 | 9415 | 0.27978 | 0.24645 | +0.03333 | +0.11334 | -9.47% | [-0.11178076019721597, -0.07799667488074062] | [-0.1145299383945019, -0.07597230990102627] |
| AST | 11,682 | 8560 | 0.26851 | 0.24489 | +0.02363 | +0.07765 | -7.17% | [-0.08968395457588181, -0.05150689063709519] | [-0.09100801940188945, -0.05342081202381726] |
| 3PT | 11,048 | 7362 | 0.26246 | 0.24078 | +0.02168 | +0.06260 | -10.48% | [-0.12557251669322167, -0.08387470816955343] | [-0.125610720040984, -0.08287882128077406] |

## Mechanism: teammate-of-rising-minutes & market residuals
- Historical: `teammate_of_riser` rows=41,382; market residual mean(y_over − nv_over) on those rows=-0.01362; peer_trend vs market residual corr=+0.0029.
- When a teammate's projected minutes rise (`peer_trend>0`), the conservation model lowers the target player's over probability; tests in ledger under `mech_hist_*` report market residual (negative = over overpriced) and rule ROI by group, all included in BH/Holm.
- F3 market line moves (entry fair_yes -> closing Kalshi mid): {"n": 11272, "close_mid_coverage": 1.0, "close_minus_entry_mean_abs": 2.3515414046243445e-19, "mean_mkt_move": -2.3515414046243445e-19, "corr_mkt_move_vs_model_dev": 0.0009750906998203529, "teammate_of_riser_n": 9481, "teammate_of_riser_mean_mkt_move": -2.2688082588453124e-19, "other_mean_mkt_move": -2.789505086997881e-19}. The market's closing move is not systematically aligned with the conservation model deviation (corr above); this is diagnostic, not an EDGE claim.

## F3 Dec-2026 Real Kalshi Design-B Execution Check
| Fold | test dates | train/test | n_test | n_bets | bet_dates | ΔBrier vs mid | Δlogloss vs mid | ΔBrier vs close | Δlogloss vs close | ROI | ROI ET-date CI | ROI game CI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 2026-12-07..2026-12-13 | 1810/4263 | 4,263 | 3413 | 6 | +0.01493 | +0.05486 | +0.01493 | +0.05486 | -4.77% | [-0.07512479375226697, -0.016413080895008612] | [-0.08464473991025805, -0.009129780513457647] |
| 2 | 2026-12-14..2026-12-19 | 6073/3152 | 3,152 | 2481 | 3 | +0.01906 | +0.06200 | +0.01906 | +0.06200 | -6.86% | [-0.21146263182026603, -0.03579409087147225] | [-0.10945117085918071, -0.026735672824824065] |
| 3 | 2026-12-21..2026-12-26 | 9225/3857 | 3,857 | 3007 | 4 | +0.01598 | +0.05603 | +0.01598 | +0.05603 | -5.94% | [-0.10750498310078864, -0.03144567103377173] | [-0.09971581422698461, -0.021014881719206378] |
| **Pooled** | all | 11,272 | 11,272 | 8901 | 13 | +0.01644 | +0.05726 | +0.01644 | +0.05726 | -5.71% | [-0.08051939927879741, -0.039258153287029564] | [-0.07935091791710991, -0.035554342620961445] |

- F3 asks are executable real Kalshi asks (yes_ask/no_ask) at the recorded entry snapshot (15.7-54.5 min pre-tip); B1_market_close = last recorded Kalshi mid from quotes_compact. Close-mid equals entry mid (mean abs diff=+0.00000) because the quote log's latest pre-tip snapshot is ~15.7 min before tip, so the close baseline collinear with mid; reported as a limitation. Kalshi mid is not executable; it is a baseline only. F3 pooled conservation model beats mid=False, beats close=False.

## Mandatory Autonomous Feature Discovery (11 candidates, all in BH/Holm)
| Candidate | Verified source columns | n | ΔBrier (with−base) | Δlogloss (with−base) | p (date) | q_bh | q_holm |
|---|---|---:|---:|---:|---:|---:|---:|
| box_shot_diet_3pt_share10 | nba_box strictly prior last-10 team games: 3*tpm/pts share | 48,013 | -0.00003 | -0.00007 | 0.0670 | 0.0741 | 0.9375 |
| box_min_trend_5v10 | nba_box strictly prior: decayed last-5 minutes minus last-10 mean minutes | 48,013 | -0.00002 | -0.00004 | 0.6557 | 0.6664 | 1.0000 |
| box_peer_min_trend | nba_box strictly prior team roster: sum of teammates (own recent-baseline minute trend) | 48,013 | -0.00003 | -0.00005 | 0.4278 | 0.4420 | 1.0000 |
| sched_rest_x_min_cv | nba_box team schedule rest days x prior-10 team-game minutes CV | 48,013 | +0.00052 | +0.00204 | 0.1959 | 0.2131 | 1.0000 |
| market_vig | fs_nba_base real-vig consensus_main po+pu-1 (odds_hist derived) | 48,013 | +0.00002 | +0.00003 | 0.1999 | 0.2137 | 1.0000 |
| market_line_vs_prior_mean | fs_nba_base line minus prior-10 mean_stat (odds_hist derived) | 47,866 | -0.00016 | -0.00032 | 0.0460 | 0.0528 | 0.7816 |
| pbp_q1_min_share_prior | feature_mart/pbp nba_player_box q1_minutes/minutes_box, prior PBP dates only | 683 | +0.00121 | +0.00322 | 0.0010 | 0.0012 | 0.1239 |
| pbp_q4_min_share_prior | feature_mart/pbp nba_player_box q4_minutes/minutes_box, prior PBP dates only | 683 | +0.00092 | +0.00306 | 0.0010 | 0.0012 | 0.1239 |
| pbp_usage_per_min_prior | feature_mart/pbp nba_player_box usage_proxy_per_min, prior PBP dates only | 683 | -0.00021 | -0.00054 | 0.0010 | 0.0012 | 0.1239 |
| pbp_stint_rate_prior | feature_mart/pbp nba_stints duration_sec count/minutes, prior PBP dates only | 683 | +0.00107 | +0.00252 | 0.0010 | 0.0012 | 0.1239 |
| inj_out_teammates_prior | nba_injury_snapshots status=Out count, strictly prior ET day, pid->box team | 11,272 | +0.00015 | +0.00035 | 0.2769 | 0.2934 | 1.0000 |

- PBP audit: files `research/feature_mart/pbp/nba_player_box.parquet` (1,306 rows, 51 games, dates ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']) and `nba_stints.parquet` (3,890 rows). PBP candidates use strictly earlier PBP dates: train 12-21..23 -> test 12-25..26 (only 2 test ET dates; limited power, reported transparently).
- Every invented candidate test is in the global BH/Holm ledger; none reduces Brier/log-loss with significance except where shown (check q columns).

## Multiplicity & Guardrails
- Global ledger: 124 tests; groups={'f3_roi': 6, 'feature_discovery_f3': 2, 'feature_discovery_hist': 12, 'feature_discovery_pbp': 8, 'mechanism': 20, 'model_vs_market': 56, 'primary_model_vs_market': 4, 'primary_roi': 4, 'roi': 12}; BH q<=0.05: 107; Holm<=0.05: 0; min BH q=+0.0012; min Holm q=+0.1239.
- Real-vig consensus_main historical and real Kalshi asks F3 only; translated_main_fair synthetic rows used=0 (verified fair==ask dropped=0 in historical; F3 uses recorded Kalshi asks). Exact ceil taker fee applied. Spread<=0.05 on both sides. DNP/void excluded.
- ET slate dates from America/New_York; no raw UTC [:10] joins on box/box-score JSONs; Nov 28-29 excluded from all fits; zero game overlap across folds.
- No maker-ROI claim: `research/strategy_lab/shadow_quotes.db` is 0 bytes (verified). No SQLite opened in this study; all inputs are derived parquet/JSONL. No bets, no APIs, no live processes touched.
- No independent SGP product baseline used; products of single-leg asks not treated as executable combo ROI.

## Next Branches (if NO EDGE)
1. **Within-team line-move timing test:** use intraday prop snapshots (quotes_compact) around injury/starting-lineup news releases to measure whether teammate lines move after a star's line moves; only feasible with high-frequency pregame snapshots (F3 has them; historical has ~1 snapshot).
2. **Joint team-total constraint with explicit injury/availability state:** combine 240-minute allocation with nba_injury_snapshots (Out/Day-To-Day) and coach rotation features (FBQ-960) in a joint model; test whether team-level prop errors (not individual props) are exploitable via cross-player spreads/totals rather than single-leg props.

## Artifacts
- Report: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.md`
- Metrics: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.json`
- Script: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.py`
- Prereg: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift_prereg.json` (sha256=7f070a2b5e2845bbda8958b29d83385992770c7fdc140377578b835777fe6fee)
- OOS predictions CSV: not kept (verdict is not EDGE or DEPLOYABLE FIX)
