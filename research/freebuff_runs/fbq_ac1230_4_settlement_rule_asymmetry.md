# FBQ-AC1230-4 — Settlement-Rule Asymmetry Locks (CoS-058 Hidden Lock Detector)

**Verdict: NO EDGE.** `DEPLOYABLE_FIX=False`. The hypothesis's mechanical premise is **refuted by the cached official Kalshi rules**: DNP / inactive / never-takes-court props settle to a **fair price (scalar)**, not NO; once a player enters the game Kalshi settles on recorded stats; protected `*PROT` 1H-only exit protection settles scalar `p0`, which strictly **hurts** NO. In the full Dec-2026 settled real-Kalshi panel there are **0** quoted DNP prop legs, **0** `*PROT` legs, and **0** postponements, so the posited DNP-lock population is empty. All 16 pre-tip test cells in the 35–70c and 80–95c bands have **zero** BH/Holm-significant positive game- and date-clustered net edges; every hypothesized NO-side cell is negative after exact taker fee + 1c RFQ haircut. Research only: no bets, no live order APIs, no SQLite opened, no protected processes touched, `translated_main_fair` used = 0, maker ROI claims = 0.

## 1. Official rule-diff table (on-disk cached `rules_primary` / `rules_secondary` + contract terms)

| ID | Series | Event | Kalshi rule (cached wording) | Standard book rule | Asymmetry / beneficiary | Dec panel n (OOS n) |
|---|---|---|---|---|---|---:|
| R1 | `KXNBAPTS/REB/AST/3PT` | Player inactive, DNP, or active but never takes court | "If a player is inactive, or active but never takes the court, the market settles to a fair price. Once a player enters the game the market settles based on the player's [stat] recorded." | Void + refund | Kalshi **resolves at scalar**, not NO. For 80–95c NO (high YES ask), DNP **harms** NO (NO settles ~`1-p0`). | **0 (0)** |
| R2 | `KXNBA*PROT` | Enters 1H, never enters 2H/OT, misses line | "Settles scalar at pre-tip fair `p0`; YES gains `p0`, NO loses `p0`; NO can never benefit" (`fbq742` verified rule) | Grades recorded stats | YES-only protection; NO strictly dominated | **0 (0)** |
| R3 | `KXNBAPTS/REB/AST/3PT` | Plays, then exits early injured | "Once a player enters the game the market settles based on the player's [stat] recorded." | Grades recorded stats | **No diff** — 'leaves injured → NO wins' is false | 390 (355) |
| R4 | `KXNBASPREAD/TOTAL/GAME`, `KXNCAAMB*`, `KXNFL*` | Full-game OT | "Statistics recorded during regulation time and overtime periods shall count toward the Underlying, unless <time period> specifies otherwise" (`BASKETBALLSPREADS`) | Includes OT | **No diff** | 2,623 (1,900) |
| R5 | `KXNHLSPREAD/TOTAL/GAME` | Full-game OT + shootout | "Full duration ... comprises regulation, any overtime period, and any shootout"; SO winner credited +1 goal (`NHLSPREADS.pdf`) | Includes OT + SO | **No diff** | 1,408 (1,069) |
| R6 | All traded series | Cancelled / not started within 48h of scheduled start | "Postponed but begins within 48h ... resolves on official final result. If cancelled or not started within 48h, all markets resolve to a fair price." | Void + refund | Scalar resolution, **not NO**; symmetric around ~50c | **0 (0)** |
| R7 | `KXNBA` props | Stat correction after game end, before Expiration | "Statistics are considered final as of Expiration. If official stats are corrected after the game ends but before Expiration, the contract will settle on the corrected figures." | Official final at book cutoff | Possible timing diff; no correction timestamps on disk | 0 (0) labeled |
| R8 | `KXNBA1HSPREAD/1HTOTAL`, `KXNCAAMB1HSPREAD/1HTOTAL` | 2nd-half market in OT game | "2nd half markets are inclusive of overtime." | 2H lines generally exclude OT | YES on 2H over/team spread benefits in OT | 0 (not in panel) |
| R9 | `KXNBA1Q*`, `KXNHL1P*` | 4Q / 3P market in OT game | "4th quarter / 3rd period markets do not include overtime." | Excludes OT | **No diff** | 0 (not in panel) |

Sources: `series_rules.json` / `series_rules_secondary.json` extracted from 1,141 cached market-metadata files under `research/live_snipe/`, `research/grok_work/`, `research/results_grading/leg_grades_market_cache/`; `research/nba_specialist/2026-12-22_cos050_cos051_nba_inputs.md:106`; `research/nhl/cos050_cos051_nhl_inputs_2026-12-22.md:85-88`; `research/freebuff_runs/fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.md`.

## 2. Data, ET dates, and coverage audit

- **Panel:** `research/freebuff_runs/fbq_ac1230_3_work/dec_legs.parquet` — **81,181** settled real-Kalshi legs, **21 ET dates** (`2026-12-03..2026-12-27`), 17 series, 4 sports, derived from `f3_dec2026_legs.parquet` (**37,485** F3 legs / **20 ET dates**) + `entry_panel.parquet`, consistent with `quote_time_log` (21 dates) and `results.jsonl` (38,257 settlement rows). Never a single-date `real_kalshi_combos.jsonl`.
- **Strict ET slate_date:** `et_date` matches `game_start_utc` converted to `America/New_York` **100.0%** where non-null (44.8% of rows; remainder carry the same `game_date_et` as `et_date`, 100% agreement); naive `utc[:10]` slicing matches only **28.7%**. No raw UTC slicing used.
- **Walk-forward split:** warm-up `Dec 3–9` (**7 ET dates**, 25,538 legs) — used only to compute the OT-likelihood close-spread 33rd percentile per sport (NBA 3.5, NCAAB 4.5, NFL 3.5, NHL 1.5) — then **strictly held-out OOS `Dec 10–27` (14 ET dates, 55,643 legs, 553 game clusters)**. No fit on test dates. Held-out gate (>=15 game clusters and >=14 ET dates) **passes** at study level.
- **Pre-tip proxies only:** Q/D/GTD from strictly pre-tip as-of injury reports (`injuries_et.parquet`, `report_ts <= snapshot_ts_utc`, else `<= game_start_utc`) + `injury_status`; B2B from strictly prior team game dates (`rest_days <= 1`); minutes-restriction/early-exit-risk = Q/D/GTD OR prior-10-game mean minutes <= 20 (strictly `< et_date`); OT-likelihood = projected-close `|home_spread| <= warm-up p33`.
- **Affected event populations (full / OOS):** `prop_dnp` 0 / 0; `*PROT` 0 / 0; postponement 0 / 0; `prop_early_exit_box` 390 / 355 (20 / 18 games, 11 / 9 dates); `fullgame_ot` 4,031 / 2,969 (67 / 48 games, 17 / 10 dates); `q_dtd_prop` 481 / 441 (21 / 19 games, 13 / 11 dates); `b2b_prop` 1,589 / 1,589 (15 / 15 games, 4 / 4 dates); `min_restrict_prop` 1,857 / 1,552 (66 / 53 games, 19 / 13 dates); `ot_likely_fullgame` 27,164 / 17,255 (397 / 240 games, 20 / 13 dates).
- **Caveat:** pre-tip injury-report join covers only 1.60% of NBA prop rows (309 Q/D/GTD report rows; 481 total Q/D/GTD incl. `injury_status`), so the Q/D/GTD sub-cells are thin.

## 3. Cost, inference, and multiple-testing protocol

- Real Kalshi asks only; `fee = ceil(0.07*p*(1-p)*100)/100`; 1c RFQ haircut on cost; `net_edge = hit - ask - fee - 0.01`; `ROI = sum(hit - ask - fee - 0.01) / sum(ask + fee + 0.01)`.
- **2,000-draw game-cluster and ET-date-cluster percentile bootstrap** CIs on mean net edge and ROI ratio; two-sided cluster-bootstrap p-values.
- BH q and Holm p over the **16 pre-tip primary cells** and separately over **9 pre-tip contrast tests**. Realized-event cells (OT games, box early exits) are labeled `descriptive_posttip` and excluded from the tradable family — they are post-tip outcomes, not tradeable signals.
- Placebo = matched non-risk / non-event legs (`~QDTD`, `~B2B`, `~MINRISK`, wide spread, regulation) in the same bands.

## 4. Held-out primary cells (OOS Dec 10–27, 14 ET dates, 553 games)

`net` and CIs in cents per $1 contract after exact taker fee + 1c RFQ haircut.

| Cell | n | games | dates | hit | mean ask | net | ROI | date 95% CI | game 95% CI | BH q (date) | Holm p (date) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| QDTD_PROP_YES_35_70 | 13 | 10 | 7 | .6923 | .5331 | **+12.92c** | +22.95% | [-18.91,+32.23] | [-13.08,+32.71] | 0.455 | 1.000 |
| QDTD_PROP_NO_35_70 | 18 | 13 | 9 | .3889 | .5883 | -22.94c | -37.11% | [-44.00,+2.19] | [-44.45,+3.54] | 0.166 | 0.770 |
| QDTD_PROP_YES_80_95 | 50 | 18 | 11 | .8800 | .8718 | -1.32c | -1.48% | [-12.16,+6.72] | [-11.18,+6.82] | 0.776 | 1.000 |
| QDTD_PROP_NO_80_95 | 81 | 19 | 11 | .8642 | .8786 | -3.56c | -3.95% | [-14.77,+5.70] | [-12.81,+3.93] | 0.524 | 1.000 |
| B2B_PROP_YES_35_70 | 74 | 15 | 4 | .4054 | .4804 | -10.50c | -20.57% | [-22.17,+4.81] | [-27.00,+9.90] | 0.449 | 1.000 |
| B2B_PROP_NO_35_70 | 93 | 15 | 4 | .6989 | .6069 | +6.20c | +9.74% | [-5.86,+19.64] | [-10.41,+20.21] | 0.452 | 1.000 |
| B2B_PROP_YES_80_95 | 186 | 15 | 4 | .8280 | .8701 | -6.41c | -7.19% | [-11.35,-0.55] | [-14.62,+1.12] | 0.156 | 0.507 |
| B2B_PROP_NO_80_95 | 296 | 15 | 4 | .8649 | .8762 | -3.30c | -3.68% | [-7.54,+0.08] | [-10.70,+2.75] | 0.166 | 0.800 |
| MINRISK_PROP_YES_35_70 | 83 | 36 | 12 | .4819 | .4920 | -4.01c | -7.69% | [-7.98,+2.74] | [-14.33,+6.98] | 0.277 | 1.000 |
| MINRISK_PROP_NO_35_70 | 101 | 41 | 12 | .5446 | .5839 | -6.93c | -11.29% | [-14.66,+0.02] | [-17.72,+2.99] | 0.166 | 0.624 |
| MINRISK_PROP_YES_80_95 | 119 | 43 | 12 | .8487 | .8619 | -3.56c | -4.03% | [-10.15,+2.99] | [-11.43,+3.17] | 0.428 | 1.000 |
| MINRISK_PROP_NO_80_95 | 309 | 53 | 13 | .8511 | .8800 | -5.00c | -5.55% | [-12.09,+0.52] | [-9.74,-0.66] | 0.166 | 0.800 |
| OTLIKE_FULL_YES_35_70 | 2,567 | 239 | 13 | .4780 | .4879 | -4.00c | -7.71% | [-7.18,-0.60] | [-6.98,-0.76] | 0.104 | 0.195 |
| OTLIKE_FULL_NO_35_70 | 2,836 | 239 | 13 | .5508 | .5539 | -3.31c | -5.67% | [-6.49,-0.45] | [-6.20,-0.54] | 0.123 | 0.322 |
| OTLIKE_FULL_YES_80_95 | 759 | 232 | 13 | .8577 | .8821 | -4.60c | -5.09% | [-9.61,+0.53] | [-8.96,-0.43] | 0.167 | 0.800 |
| OTLIKE_FULL_NO_80_95 | 2,662 | 236 | 13 | .8727 | .8826 | -3.14c | -3.47% | [-5.47,-0.98] | [-5.39,-0.98] | 0.096 | 0.096 |

**0 / 16** primary cells pass `sig+` (positive date- and game-clustered 95% CIs with BH q <= 0.05 and Holm p <= 0.05). Notably, `OTLIKE_FULL_NO_80_95` and `OTLIKE_FULL_NO_35_70` are significantly **negative** (after fee+RFQ), so close-spread / OT-likelihood legs offer no under-pricing.

### Placebo contrast (QDTD / risk vs non-risk, OOS)

| Contrast | n (A / B) | Δ net (A−B) | date 95% CI | game 95% CI | BH q | Holm p |
|---|---:|---:|---|---|---:|---:|
| QDTD_YES vs non-QDTD YES 35–70 | 13 / 525 | +5.53c | [+1.34,+9.14] | [+0.91,+10.32] | 0.0158 | 0.0420 |
| QDTD_NO vs non-QDTD NO 35–70 | 18 / 653 | +1.85c | [-1.72,+6.06] | [-2.41,+6.01] | 0.339 | 0.792 |
| QDTD_YES vs non-QDTD YES 80–95 | 50 / 1,783 | +2.78c | [+1.29,+4.58] | [+1.20,+4.45] | 0.0000 | 0.0000 |
| QDTD_NO vs non-QDTD NO 80–95 | 81 / 3,202 | +2.79c | [+1.87,+3.99] | [+1.36,+4.37] | 0.0000 | 0.0000 |
| MINRISK_YES vs non-MIN YES 35–70 | 83 / 455 | +3.67c | [+0.07,+6.80] | [-0.36,+7.55] | 0.0828 | 0.230 |
| MINRISK_NO vs non-MIN NO 80–95 | 309 / 2,974 | +2.02c | [+1.00,+3.16] | [+0.54,+3.67] | 0.0060 | 0.0140 |
| OTLIKE_NO vs wide NO 80–95 | 2,662 / 2,753 | +0.53c | [-1.07,+1.80] | [-0.96,+2.08] | 0.539 | 0.958 |
| OTLIKE_NO vs wide NO 35–70 | 2,836 / 3,155 | +0.67c | [-2.13,+3.12] | [-1.92,+3.17] | 0.684 | 0.958 |

The Q/D/GTD relative contrasts are positive and BH/Holm-significant **for both YES and NO** in 80–95c (≈ +2.8c each), while their absolute net edges are both negative (−1.32c YES, −3.56c NO). A simultaneous YES and NO advantage versus placebo is a mild price/calibration anomaly, **not** a settlement-rule asymmetry: scalar DNP resolution cannot benefit both sides. The only positive absolute cell (`QDTD_PROP_YES_35_70`, +12.92c) has **13 legs / 10 games / 7 ET dates**, below the 15-game / 14-date sufficiency bar, and wide CIs crossing zero → **INCONCLUSIVE**, not deployable.

### Descriptive post-tip event populations (NOT tradeable)

| Event-flagged population | n | games | dates | hit | mean ask | net | date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| `EARLYEXIT_PROP_NO_80_95` | 79 | 18 | 9 | 1.0000 | .8844 | +9.39c | [+8.60,+10.00] |
| `EARLYEXIT_PROP_YES_80_95` | 27 | 12 | 8 | .2593 | .8544 | -61.78c | [-75.26,-36.21] |
| `OTGAME_FULL_NO_35_70` | 454 | 48 | 10 | .4824 | .5496 | -9.73c | [-16.20,-0.94] |
| `OTGAME_FULL_NO_80_95` | 464 | 47 | 10 | .8750 | .8832 | -2.96c | [-7.69,+2.47] |

These confirm the rule reading: early-exit legs settle on recorded stats (NO wins at 100% in 80–95c, i.e. **no** scalar NO rescue), and OT full-game NO legs show no positive edge.

## 5. Verdict, Bet Placer impact, and forward-shadow plan

- **Verdict: NO EDGE** for the posited settlement-rule asymmetry lock. Secondary tag **INCONCLUSIVE** for the rule-implied Q/D/GTD prop YES 35–70c direction (10 games, 7 ET dates in held-out).
- **No Bet Placer filter change, no deployable fix, no forward-shadow deployment.** Specifically **do not** add "prefer prop NO / avoid prop YES for Q/GTD or minutes-restricted players": the cached rules show NO is the *harmed* side under scalar DNP / `*PROT` early-exit settlement, and empirically every Q/D/GTD and minutes-restriction NO cell is negative after fee + 1c RFQ haircut.
- Revisit only if (a) Kalshi series rules change to NO-on-DNP, or (b) a >=15-game, >=14-ET-date held-out sample of Q/D/GTD prop YES 35–70c legs reproduces a positive game- and date-clustered CI surviving BH/Holm.

## 6. Reproducibility

- Work dir: `research/freebuff_runs/fbq_ac1230_4_work/` (`extract_rules.py`, `extract_rules_secondary.py`, `prep_bundle.py`, `study.py`, `make_final_json.py`, `input/`, `agent37_out_v5/000/output/study_results.json`).
- Heavy compute offloaded to Agent37 (`8 GB`, `numpy/pandas/pyarrow`, batch `cd1807638fb54e039b682f707e6354b4`); local Python used only for small JSON/MD formatting. All new files inside `research/freebuff_runs/`.
