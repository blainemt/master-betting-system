# SLQ-053 — Dynamic Spread-Compression (Wide->Tight <=2c) & Late-Window Passive Maker-vs-Taker Router: Forensic De-Biasing of FBQ-481's +29.7pp Late AS Sign-Flip & Unfilled-Order Fallback Policy

**Verdict: NO EDGE / NO DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: HIGH on both counterarguments (cadence survivorship and unfilled-order selection trap); MODERATE on the sign and magnitude of D_mid maker adverse selection; LOW/UNKNOWN on any genuine late retail-flow edge because late fills are structurally right-censored in quote_time_log and shadow_sim has only 10 ET dates.

## 0. Strongest counterarguments tested head-on

**C1 — Snapshot-cadence survivorship artifact: CONFIRMED (with nuance).** The +26.19pp Late AS is genuinely positive *within* the surviving cohort (game-clustered 95% CI [+11.90pp, +44.12pp], ROI [-0.71pp, +75.30pp], 10 game clusters / 2 date clusters; game LODO +23.7pp..+33.3pp, so not a single-outlier-contract artifact), but that cohort is **selected by a non-causal look-ahead filter**: only ticker-sides with a strictly later pre-tip poll can be scored as fills. Exact FBQ-481 reproduction gives 21 fills on **only 2 ET dates (2026-12-05: 11, 2026-12-08: 10) and 10 games**; 2026-12-12 had 16 Late entries but zero fills, and the other 16 of 19 ET dates had zero Late fills because the final poll lands T-18..T-26m with no subsequent quote. The 2 dates with fills had extra near-tip polls (T-2.2m/T-3.9m), pure clock-alignment cadence luck; date-level clusters=2 give no out-of-sample date power, and on the full 17-date D_mid universe (99.5% future-quote coverage) fill-conditional AS is negative in every regime (-2.5pp..-5.0pp). Date LODO AS: 2026-12-05: +30.0pp, 2026-12-08: +22.7pp. Cross-check on `shadow_sim.parquet` via `maker_fill_simulator.py`: late tight<=2c bid AS +3.31% (date CI [+0.69pp, +6.22pp], gid CI [-0.33pp, +6.70pp]), fill ROI +1.38% under maker fee but +0.03% under taker-fee stress; **n_days=10 <14 → TOO SHORT**, and Early-vs-Late is not estimable.

**C2 — Unfilled-order selection trap: CONFIRMED.** On the full 17-date primary candidate universe (`D_mid`, tight<=2c, n=41,202), P1/P2 abstain deploy only 12.8%/22.7% of capital and still lose -5.27%/-5.12% on deployed capital. P3 hybrid maker-to-taker fallback deploys 100%, but unfilled legs are the winners (y_unfilled=0.5066 vs y_fill=0.4554, AS=-5.12%) and pay +0.49c mean / +2.0c p90 runaway slippage; P3 ROI -4.49% is worse than P0 taker -4.14%. With the sanctioned CoS-064 fill-conditional AS haircut (-0.81pp..-2.19pp), P1/P2 deployed ROI falls to -7.46%..-6.08% / -7.31%..-5.93%.

## 1. Coverage, split and hygiene

- Full F3 coverage gate: **True** — 485 quote files, 1,292,510 settled pregame quote rows, 30,221 tickers, 19 ET slate dates (2026-12-03..2026-12-23); settled binary results 30,423, 22 dates.
- ET slate_date derived via `America/New_York(game_start_utc)`; raw UTC `[:10]` slicing never used; Nov 28-29 excluded rows = 0; non-final/void excluded = 376; `translated_main_fair` rows used = 0; real Kalshi bid/ask only; exact cent-rounded Kalshi ceil fees.
- Chronological split: train 11 dates (2026-12-03, 2026-12-04, 2026-12-05..2026-12-13), holdout OOS 6 dates, expanding daily WF OOS 16 dates. Primary OOS universe n=41,202, n_days=17.

## 2. FBQ-481 Late fill forensic ledger (21 fills)

| date | fills | games | hit | AS vs 0.5 | ROI fill | subsequent poll mtt (min) |
|---|---:|---:|---:|---:|---:|---|
| 2026-12-05 | 11 | 5 | 72.7% | +22.73pp | +24.03% | 2.2, 4.49, 25.0 |
| 2026-12-08 | 10 | 5 | 80.0% | +30.00pp | +38.65% | 17.61, 22.15 |

Per-game LODO AS: 26DEC05KENTTOL:+25.0pp, 26DEC05NMSUUNM:+23.7pp, 26DEC05SMCOKST:+33.3pp, 26DEC05TNSTFAMU:+26.5pp, 26DEC05UTRGVUNO:+25.0pp, 26DEC08HOUALA:+27.8pp, 26DEC08IUINKSU:+28.9pp, 26DEC08NWSTGC:+23.7pp, 26DEC08UGADUKE:+23.7pp, 26DEC08WAGSJU:+25.0pp

## 3. Dynamic spread-compression trigger (D_mid, 17 ET dates, 99.5% future-quote coverage)

| regime | n | fills | fill rate | AS vs all | ROI fill (maker) | uncond posted EV | P0 taker ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1_always_tight | 8,010 | 1,058 | 13.2% | -2.46% | -1.63% (gid CI [-6.77pp, +3.61pp]) | -0.21% | -4.03% |
| R2_compressed | 33,192 | 4,234 | 12.8% | -4.96% | -6.18% (gid CI [-9.55pp, -2.93pp]) | -0.75% | -4.16% |
| R2_sharp | 421 | 90 | 21.4% | -19.48% | -34.82% (gid CI [-53.62pp, -15.57pp]) | -7.01% | -4.21% |
| R2_gradual | 32,771 | 4,144 | 12.6% | -4.65% | -5.56% (gid CI [-8.87pp, -2.12pp]) | -0.67% | -4.16% |
| R3a_widened_from_tight | 6,744 | 254 | 3.8% | -3.15% | -14.93% (gid CI [-24.94pp, -4.10pp]) | -0.63% | -5.62% |
| R3b_always_wide | 7,608 | 133 | 1.7% | -3.38% | -7.24% (gid CI [-24.11pp, +6.64pp]) | -0.13% | -5.75% |

- Full R1/R2/R3 x price_band(15-40/40-70/70-90) x sport(NCAAB/NBA/NHL) x tier(game_line/prop) grid on D_mid: **26 cells**, positive point fill-ROI cells = 6 (of which with both gid+date CI>0 and n_fills>=20: **0**), max point fill ROI = +233.33% (1-fill cell), median = -4.10%. Best populated positive cell: R1_always_tight 70-90 NBA prop (n_fills=281, ROI +3.54%, AS +1.22pp); none clear multiplicity. Compression is common (59.7% of D_mid), hence R2 is not a selective edge.
- D_trigger (first observed wide->tight<=2c compression event, causal, n=43,884, 17 dates): fill rate 19.7%, AS -3.11%, fill ROI -3.20% — still negative.

## 4. Unfilled-order fallback policy shootout (exact same candidate universe)

| universe | n | dates | P0 taker ROI | P1 bid+abstain ROI / deploy | P2 bid+1c+abstain ROI / deploy | P3 hybrid ROI |
|---|---:|---:|---:|---:|---:|---:|
| PRIMARY_D_mid_tight_le2c | 41,202 | 17 | -4.14% | -5.27% / 12.8% | -5.12% / 22.7% | -4.49% |
| D_mid_all_spreads | 55,554 | 17 | -4.54% | -5.81% / 10.2% | -5.26% / 19.4% | -4.61% |
| D_trigger_R2_compressed | 43,884 | 17 | -4.20% | -3.20% / 19.7% | -3.63% / 35.1% | -4.38% |
| D_late_tight_le2c_all_candidates | 41,380 | 17 | -4.16% | +11.38% / 0.2% | +7.12% / 0.2% | -4.25% |
| D_late_tight_le2c_future_only | 850 | 14 | -4.28% | +11.38% / 7.9% | +7.12% / 12.0% | -8.71% |
| D_final_tight_le2c_future_only | 682 | 15 | -4.33% | -4.98% / 8.4% | -4.07% / 12.0% | -10.08% |

Daily capital-utilization-adjusted P&L (primary D_mid tight<=2c, $ per $1 notional per candidate): P0 -0.02158, P1 -0.00325, P2 -0.00560, P3 -0.02352. P1/P2 save spread on fills but abstain on ~77-87% of candidates; P3 re-enters those unfilled legs at the last pregame ask, so almost all spread savings are surrendered to adverse selection and runaway price.

## 5. Walk-forward OOS, LODO, multiplicity, noise floor

- Expanding daily WF OOS (16 dates): mean daily ROI P0 -4.13%, P1 -4.13%, P2 -4.21%, P3 -4.43%, causal router -3.44%; router choices {'P1': 14, 'P0': 2}; paired router-vs-P0 date-cluster delta -0.46% CI [-2.12pp, +0.94pp].
- Strict last-40% holdout (6 dates, TOO SHORT): P0: -4.11%, P1: -7.35%, P2: -6.95%, P3: -4.63%
- LODO (17 date exclusions): P1-P0 delta range -1.61%..-0.47%; exclusions with date-CI strictly negative for P1-P0 = 0/17, for P3-P0 = 17/17.
- Full-grid BH/Holm over 46 tests (with p-values 46): BH q<=0.05 = 15, Holm<=0.05 = 0, min BH q = 0.006796.
- XRES-033 start-date noise floor: F3-empirical Delta_control_p95 = 0.0470pp (2x = 0.0941pp), published F1F2 30d Delta_control_p95 = 411.29pp (2x = 822.59pp); P1-P0 delta = -1.130pp → clears both gates = False.
- Frozen evaluator on primary F3 diagnostic (n=5292 filled maker legs): {"n": 5292, "n_priced": 5292, "hit_rate": 0.45540438397581257, "roi_pre_fee": -0.03254424805404907, "roi_post_fee": -0.052669232190378126, "roi_one_contract_post_fee": -0.052669232190378126, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.16579194000760714, "brier_market": 0.15687791005291005, "brier_skill_vs_market": -0.05682144765754882}

## 6. Limitations and artifacts

- quote_time_log ~30m poll cadence makes T-45..T-5m fills observable on only 3 ET dates (260 entries, 21 fills on 2 dates / 10 games); this is unrecoverable right-censoring, not a tradable late regime.
- shadow_sim.parquet has 10 ET dates (<14 gate) and entries concentrated T-15..30m; Early-vs-Late AS is not estimable there.
- Both yes/no sides are pooled (maker_fill_simulator convention); y_all=0.5 exactly per matched market pair, so AS = E[y|fill]-0.5 mechanically.
- Fill rule is strict future_min_ask <= L over later pre-tip snapshots; unobservable future quote => conservative unfilled. In-between-poll fills are not observable.
- No zero-vig translated_main_fair rows used for any ROI/EDGE claim; odds_hist.db was not queried in this study (no Dec-2026 rows exist per FBQ-481).
- No live orders, RFQs, bets, recorder/daemon touches, database writes, secrets, or git commit/push.

Artifacts: research/freebuff_runs/slq053_work/{step1_forensic,step2_panel,step3_shadow,step4_analyze}.py, research/freebuff_runs/slq053_work/{panel.parquet,entries.parquet,cadence_by_date.csv,fbq481_late_fills.json,shadow_audit.json,panel_audit.json}, /workspace/master-betting/research/freebuff_runs/slq053_fbq481_spread_compression_trigger_late_maker_fallback_router_audit.md, /workspace/master-betting/research/freebuff_runs/slq053_fbq481_spread_compression_trigger_late_maker_fallback_router_audit.json

No live orders/RFQs/bets, no DB writes or forbidden DB/daemon touches, no secrets, no git commit/push; frozen_evaluator temp files deleted.