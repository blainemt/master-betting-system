# FBQ-474: Distributional Residual-over-Market-Logit GBDT (Location + Scale + Tail-df) for NBA & NCAAB Alt-Line Pricing

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates detail:** hist matched specs=24 (all NBA `DIST_GBDT_CORE`; NCAAB passes F2-only specs but none in both folds; F1 any=True, F2 any=True); tail-bust matched=True; |Delta_AS| both-cluster pass=False (n=0); F3 taker ROI both-cluster pass=0; F3 maker pass=0
- **F3 readout:** model beats B1 anchor on 19 score cells but beats MARKET_MID on 0; taker ROI arms are net negative overall (ALL all_pos_ev ROI -1.97%, 95% CI gid/date below 0); maker fill-conditional cells use 10 ET dates (<15 gate) so diagnostic only (bid ROI +0.75% CI crosses 0; bid+1c ROI -1.16% CI crosses 0); EDGE=False.
- **Multiplicity:** tests=444 (with p=444); BH<=0.05=181; Holm<=0.05=0
- **F3 coverage:** quote_time_log legs=65,093, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; scored F3 legs=24985 across series; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil taker fees; DNP excluded via ET slate_date box join (settled NBA panel rows=12,972, DNP/unmatched=0).

## 1. Data & Fixed Split
- Read-only inputs: `fs_parlay_legs.parquet` (NBA real-vig `consensus_main` only; NCAAB real-vig `book_game_contract`/closing lines; **zero `translated_main_fair` rows used**), `data/cbb/*` team/player box + games + closing lines, 2026-27 NBA box JSONs (UTC->America/New_York ET `slate_date`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py`. Read-only SQLite not opened; no DB writes/live/API/secrets.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap asserted in folds.

## 2. Method
- Student-t distribution over the continuous outcome residual around the market anchor line. `B1_CLOSING_CONST_T` is the constant Student-t centered at the closing/consensus line (FBQ-457/469 construction); NBA historical B1 location is shifted per row to match real-vig `consensus_main` fair at the main line and F3 NBA uses the real Kalshi ladder-implied anchor. `PRIOR_LINEAR_T` is the FBQ-457 linear log-sigma constant-df baseline.
- `DIST_GBDT_T2735U` / `DIST_GBDT_CORE` predict three heads by Newton-style boosting: location residual `mu_residual`, `log_sigma`, and tail degrees of freedom `nu_df` (df=2+exp(eta)); NCAAB uses `FEAT_KEEP` (FBQ-469 t2735u) + new `xt_*` player-box rotation-depth/star/bench-share/pace-proxy features; NBA F3-compatible `NBA_CORE` uses pre-tip box priors, rest/B2B, line/prior stats and stat dummies (FULL adds historical-only team/spread features as diagnostic).

## 3. Historical F1/F2 OOS
- NCAAB summaries:
| sport | group | fold | n_train | n_test | sig_b1 | df_b1 | brier_model | brier_b1 | ll_model | ll_b1 |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 5443 | 5761 | 14.18 | 6.56 | 0.179789 | 0.17992 | 0.53915 | 0.539521 |
| NCAAB | total | F2 | 11204 | 5703 | 14.032 | 6.52 | 0.186688 | 0.186967 | 0.555515 | 0.556432 |
| NCAAB | spread | F1 | 5443 | 5761 | 9.722 | 6.66 | 0.164907 | 0.164855 | 0.502458 | 0.502277 |
| NCAAB | spread | F2 | 11204 | 5703 | 9.688 | 6.62 | 0.166738 | 0.166913 | 0.506274 | 0.506912 |
| NBA | pts | F1 | 6390 | 6560 | 5.204 | 5.45 | 0.195871 | 0.19693 | 0.575788 | 0.57941 |
| NBA | pts | F2 | 12950 | 6397 | 5.219 | 5.83 | 0.194849 | 0.195642 | 0.573552 | 0.576429 |
| NBA | reb | F1 | 6427 | 6468 | 2.137 | 6.08 | 0.103665 | 0.105091 | 0.331082 | 0.3391 |
| NBA | reb | F2 | 12895 | 6251 | 2.144 | 6.08 | 0.104273 | 0.105853 | 0.331885 | 0.340875 |
| NBA | ast | F1 | 6147 | 6302 | 1.602 | 5.37 | 0.076607 | 0.078396 | 0.247905 | 0.258903 |
| NBA | ast | F2 | 12449 | 5746 | 1.586 | 5.56 | 0.079282 | 0.08086 | 0.257337 | 0.267379 |
| NBA | tpm | F1 | 5748 | 5926 | 1.155 | 5.77 | 0.056032 | 0.057171 | 0.18427 | 0.189876 |
| NBA | tpm | F2 | 11674 | 5581 | 1.159 | 5.81 | 0.05671 | 0.057721 | 0.186175 | 0.191587 |

## 4. F3 Real-Ask Scoring & Taker ROI
- Per-group F3 summary:
| group | n | games | dates | mid_mean | model_mean | brier_model | brier_mid | brier_b1 |
|---|---|---|---|---|---|---|---|---|
| NBA_AST | 2540 | 104 | 16 | 0.393 | 0.399 | 0.12658 | 0.12675 | 0.12875 |
| NBA_PTS | 3435 | 104 | 16 | 0.391 | 0.39 | 0.14418 | 0.14374 | 0.14574 |
| NBA_REB | 3629 | 104 | 16 | 0.435 | 0.435 | 0.13524 | 0.13481 | 0.13644 |
| NBA_TPM | 3368 | 104 | 16 | 0.362 | 0.355 | 0.1348 | 0.13404 | 0.13544 |
| NCAAB_SPREAD | 5491 | 625 | 17 | 0.249 | 0.242 | 0.10643 | 0.10704 | 0.10659 |
| NCAAB_TOTAL | 6522 | 624 | 17 | 0.519 | 0.517 | 0.12722 | 0.12751 | 0.12718 |
- Top taker ROI arms (real asks, exact ceil 0.07 fee, spread<=0.05):
| arm | n | dates | avg_px | hit | ROI | 95% CI gid | 95% CI date |
|---|---|---|---|---|---|---|---|
| NBA|band35_65_pos_ev | 207 | 16 | 0.542 | 0.575 | 0.0226 | [-0.0902771700787759, 0.12835673890461594] | [-0.053143121626370346, 0.09437239325514482] |
| NCAAB_TOTAL|alt_pos_ev | 656 | 17 | 0.362 | 0.38 | 0.0129 | [-0.08532010049230754, 0.11475981036156961] | [-0.1354335875801879, 0.10531658610324757] |
| NBA_TPM|alt_pos_ev | 1365 | 16 | 0.844 | 0.856 | 0.0001 | [-0.021415913476911914, 0.019587684230203607] | [-0.02245522097692316, 0.019530424496609456] |
| NCAAB|all_pos_ev | 1884 | 17 | 0.587 | 0.593 | -0.0141 | [-0.05612857882530469, 0.02312926687144878] | [-0.06707644027227636, 0.02958256517433618] |
| NCAAB|alt_pos_ev | 1824 | 17 | 0.591 | 0.596 | -0.0146 | [-0.05295074115452516, 0.024059510662373395] | [-0.06259504023585133, 0.028720296562578112] |
| ALL|alt_pos_ev | 5449 | 17 | 0.718 | 0.718 | -0.0183 | [-0.03445029587914875, -0.0030532226742511544] | [-0.033950471425656985, -0.0030319108642282797] |
| NBA|alt_pos_ev | 3625 | 16 | 0.781 | 0.779 | -0.0196 | [-0.03491838942953872, -0.00476560775885926] | [-0.03574062320059986, -0.0037506802268625432] |
| ALL|all_pos_ev | 6143 | 17 | 0.686 | 0.686 | -0.0197 | [-0.03482589922860604, -0.004384347040422865] | [-0.03556817893635641, -0.0038834315297545754] |
| NBA|all_pos_ev | 4259 | 16 | 0.73 | 0.727 | -0.0217 | [-0.03695152983275374, -0.0065703507265989615] | [-0.038519352315626594, -0.006303427278099189] |
| NCAAB_SPREAD|alt_pos_ev | 1168 | 17 | 0.72 | 0.718 | -0.0225 | [-0.06301452626236036, 0.019650248754808416] | [-0.05847820002231845, 0.015805828838473823] |
| NBA_PTS|alt_pos_ev | 669 | 16 | 0.79 | 0.783 | -0.0254 | [-0.05929155418609458, 0.006140798826542958] | [-0.05343385639966569, 0.0005391043739130932] |
| NBA_REB|alt_pos_ev | 946 | 16 | 0.686 | 0.678 | -0.0335 | [-0.07157277356908158, 0.0019235190685506537] | [-0.0721464484247628, -0.0027495156105961016] |

## 5. Maker Fill-Conditional Audit (G3)
- `fbq404_work/shadow_sim.parquet` rows=9425 dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); matched to FBQ-474 F3 predictions=8818 rows / 10 dates.
- `ALL_MATCHED|bid`: n=8818, fill=0.122, E[y|fill]=0.5459610027855153, AS=4.19 pp, fill ROI=0.007453096890259558, game CI=[-0.04789981328626518, 0.06317566363955704], date CI=[-0.033730551922458704, 0.05955102437184155].
- `ALL_MATCHED|bid_plus_1c`: n=8818, fill=0.251, E[y|fill]=0.5182679296346414, AS=1.42 pp, fill ROI=-0.011646911074027566, game CI=[-0.04289760204022727, 0.023347609357147015], date CI=[-0.03718607943960056, 0.02145525602931177].

## 6. Verification & Limits
- frozen_evaluator: rows=24985, variant=F3_NBA_NCAAB_DIST_GBDT_PRIMARY, metrics={"n": 24985, "brier": 0.12710511971286986, "brier_model": 0.12710511971286986, "brier_market": 0.1272459155493296, "brier_skill_vs_market": 0.0011064860970343426, "log_loss": 0.4097013623640404, "ece_10bin": 0.008353993207248145, "roi_pre_fee": -0.06906293100404626, "roi_post_fee": -0.11053509972814853, "hit_rate": 0.3957574544726836, "p_value_roi_post_fee_le0": 1.0}; blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 24985, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 24985, "claimed": 24985.0, "units": "count", "recomputed": 24985, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.12710511971286986, "claime
- No opening-line panel exists in derived `data/cbb/closing_lines.parquet` (closing only) so opening-market B1 is not separately benchmarked for NCAAB; F3 NBA props lack a local consensus main line, so the Kalshi ladder-implied anchor is used for B1/model anchor (market mid is also benchmarked).
- Historical NBA F1/F2 uses real-vig `consensus_main` main-line anchors only and evaluates constructed alt rung grids (zero synthetic zero-vig ROI/EDGE claims); actual historical alt asks are not present in real-vig form. NCAAB historical alt-rung quotes are not present locally in F1/F2, so historical scoring uses closing-line-centered rung grids vs B1 const Student-t.
- Maker shadow cache covers 10 ET dates (<15 gate) so shadow maker cells are diagnostic; the fill-conditional simulator (strict min ask <= L pre-tip at bid/bid+1c) is reported with B=2000 game and ET-date clustered CIs.
- Limitations: NBA F3 main-line anchor is estimated from the settled real-Kalshi mid ladder; DNP/unmatched rows removed; tail-df head is regularized/clipped (df in [2.1, 35.1]).

## 7. Artifacts
- Script: `fbq474_ml_distributional_ngboost_student_t_residual.py`; Metrics: `fbq474_ml_distributional_ngboost_student_t_residual.json`; Report: `fbq474_ml_distributional_ngboost_student_t_residual.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.
