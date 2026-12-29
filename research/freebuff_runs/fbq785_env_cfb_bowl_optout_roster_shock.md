# FBQ-785: CFB Bowl Roster Shocks — Opt-Outs and Transfer-Portal Departures vs Bowl Spreads & Totals

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets/orders/APIs/secrets; no SQLite writes; no git commit/push.

## 0. Strongest Counterargument First
- Bowl closing lines are widely known to absorb opt-out and transfer-portal news before kickoff. The local data contain **no dated pre-bowl opt-out/portal source** (144 summary news items scanned, 0 pre-kickoff keyword-matched to bowl teams). Absences are inferred only **ex post** from bowl box scores, which also confounds opt-outs with in-game injuries, coach decisions and garbage-time usage.
- With F1/F2 historical seasons absent and F3 Kalshi coverage zero, the hypothesis cannot be evaluated on the fixed walk-forward split; the 2026 bowl diagnostic has 24 games on 9 ET dates and a single-book DK closing proxy.

## 1. Coverage Audit (fail-closed)
- `data/raw/cfb/games.jsonl`: rows=336, scored=313, seasons={'2026': 336}. Historical multi-season games present=False (path `/workspace/master-betting/research/historical_trends/data/games_cfb.parquet` absent).
- `quote_time_log`: total_rows=3125146, CFB rows=0, CFB ET dates=0 (gate needs >=15 dates / >=23k legs -> FAIL).
- `results.jsonl`: rows=31540, CFB tickers=0.
- `fs_parlay_legs.parquet`: rows=949971, CFB rows=0.
- `odds_hist.db` (mode=ro): CFB events=0, CFB prop rows=0.
- `shadow_sim.parquet`: rows=9989, CFB rows=0 -> no maker-ROI claim (guardrail 3).
- `odds_api_historical/sport=ncaaf/kind=close`: files=25, markets={'alternate_totals': 15349, 'alternate_spreads': 14862, 'player_reception_yds': 1593, 'player_rush_yds': 937, 'player_pass_yds': 323} (alternate lines only; no main spreads/totals, no pinnacle) -> DK close in games.jsonl is the real-vig B1 proxy.
- `players.jsonl`: rows=20992, events=314, Dec rows=2343; all 24 completed bowls have both-team player rows.

## 2. 2026 Bowl Sample & Roster-Shock Features
- Bowl identification: ESPN `header.season.type == 3`, completed, DK close spread/total present: n=24, ET dates=9 (2026-12-15..2026-12-26); Nov 28-29 excluded (none present).
- Spread sign audit: corr(spread, home_margin)=-0.603; negative spread = home favored, mu_home=-spread.
- Team-games=48; composite roster shock mean=0.211 (sd 0.177); prior primary QB missing in bowl: 8/48 team-games (16.7%); depth_hhi mean=24.09; layoff days mean=21.6.
- Shock definition: share of pre-bowl 2026 team usage (pass attempts, carries, receptions) held by players with prior usage share >=5% who record zero bowl usage in that category; composite = 0.40*pass + 0.30*rush + 0.30*rec.
- **Timing label absent**: 144 site-wide summary news articles scanned, 0 pre-kickoff opt-out/portal keyword articles matching bowl teams; timing is unavailable, so absence is ex post only.
- Invented candidate features: `depth_shock_hhi` (sum of squared shares of missing key contributors x100, depth concentration) and `layoff_x_shock` (bowl layoff days x composite shock, late-news/schedule window).

## 3. Market Pricing Check (Counterargument) & Residual Tests
- Bowls vs DK close: spread residual mean=+0.81, total residual mean=+4.88; home spread move (open->close) mean=+0.10, total move mean=-0.25.
- Counterargument evidence: the open->close home spread move is strongly positive on the ex-post shock differential (slope +12.49 pts per unit shock_diff, gid-cluster 95% CI [+8.41, +15.83], p=0.0010, q_BH=0.0172, q_Holm=0.0690): the closing line ALREADY moved against teams with more missing prior usage, consistent with the close pricing roster news. Ex-post residuals vs the close show no significant edge after BH/Holm.

| Test | cluster | n | slope/delta | 95% CI | p | q_BH | q_Holm |
|---|---|---:|---:|---|---:|---:|---:|
| MKT|spread_move_vs_shock_diff|gid | gid | 24 | +12.4870 | [+8.4060, +15.8301] | 0.0010 | 0.0172 | 0.0690 |
| MKT|spread_move_vs_shock_diff|date | date | 24 | +12.4870 | [+9.7265, +14.9449] | 0.0010 | 0.0172 | 0.0690 |
| MKT|spread_move_vs_hhi_diff|gid | gid | 24 | +0.0607 | [+0.0441, +0.0804] | 0.0010 | 0.0172 | 0.0690 |
| MKT|spread_move_vs_hhi_diff|date | date | 24 | +0.0607 | [+0.0512, +0.0716] | 0.0010 | 0.0172 | 0.0690 |
| MKT|total_move_vs_shock_sum|gid | gid | 24 | -4.3226 | [-9.0563, +1.0418] | 0.0980 | 0.7356 | 1.0000 |
| MKT|total_move_vs_shock_sum|date | date | 24 | -4.3226 | [-9.0457, +2.1405] | 0.2419 | 0.7980 | 1.0000 |
| MKT|total_move_vs_hhi_sum|gid | gid | 24 | -0.0187 | [-0.0438, +0.0101] | 0.1919 | 0.7356 | 1.0000 |
| MKT|total_move_vs_hhi_sum|date | date | 24 | -0.0187 | [-0.0431, +0.0071] | 0.1469 | 0.7356 | 1.0000 |
| MKT|open_spread_resid_vs_shock_diff|date | date | 24 | +19.2106 | [-15.4550, +54.7546] | 0.4308 | 0.8987 | 1.0000 |
| MKT|total_move_vs_shock_sum_open|date | date | 24 | -1.3354 | [-10.6613, +4.8528] | 0.7436 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_shock_diff|gid | gid | 24 | +6.7236 | [-27.3706, +38.2471] | 0.6777 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_shock_diff|date | date | 24 | +6.7236 | [-27.7336, +42.2444] | 0.7936 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_hhi_diff|gid | gid | 24 | +0.0288 | [-0.1225, +0.1761] | 0.6777 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_hhi_diff|date | date | 24 | +0.0288 | [-0.1333, +0.1896] | 0.7846 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_layoff_x_shock_diff|gid | gid | 24 | +0.3071 | [-1.3850, +1.6134] | 0.7436 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_layoff_x_shock_diff|date | date | 24 | +0.3071 | [-1.2965, +1.7616] | 0.8406 | 0.8987 | 1.0000 |
| RES|spread_resid_vs_qb_missing_diff|gid | gid | 24 | +0.4628 | [-15.6079, +17.3249] | 0.9665 | 0.9895 | 1.0000 |
| RES|spread_resid_vs_qb_missing_diff|date | date | 24 | +0.4628 | [-16.0007, +17.6252] | 0.9895 | 0.9895 | 1.0000 |
| RES|total_resid_vs_shock_sum|gid | gid | 24 | -5.1106 | [-27.9157, +15.3500] | 0.5937 | 0.8987 | 1.0000 |
| RES|total_resid_vs_shock_sum|date | date | 24 | -5.1106 | [-39.1863, +16.0397] | 0.6887 | 0.8987 | 1.0000 |
| RES|total_resid_vs_hhi_sum|gid | gid | 24 | -0.0192 | [-0.1351, +0.0995] | 0.7766 | 0.8987 | 1.0000 |
| RES|total_resid_vs_hhi_sum|date | date | 24 | -0.0192 | [-0.1743, +0.0945] | 0.7446 | 0.8987 | 1.0000 |
| RES|total_resid_vs_layoff_x_shock_sum|gid | gid | 24 | -0.1107 | [-1.3706, +0.5885] | 0.7016 | 0.8987 | 1.0000 |
| RES|total_resid_vs_layoff_x_shock_sum|date | date | 24 | -0.1107 | [-2.4396, +0.5808] | 0.8466 | 0.8987 | 1.0000 |
| RES|total_resid_vs_pass_missing_sum|gid | gid | 24 | -3.0128 | [-14.8584, +9.2937] | 0.5967 | 0.8987 | 1.0000 |
| RES|total_resid_vs_pass_missing_sum|date | date | 24 | -3.0128 | [-19.9642, +9.0988] | 0.6107 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_shock|gid | gid | 48 | -6.7613 | [-40.6936, +29.5270] | 0.7066 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_shock|date | date | 48 | -6.7613 | [-53.0305, +33.1242] | 0.8166 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_hhi|gid | gid | 48 | -0.0317 | [-0.2112, +0.1587] | 0.7036 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_hhi|date | date | 48 | -0.0317 | [-0.2362, +0.1705] | 0.8176 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_layoff_x_shock|gid | gid | 48 | -0.2781 | [-1.7031, +1.3190] | 0.7746 | 0.8987 | 1.0000 |
| RES_TEAM|team_margin_resid_vs_layoff_x_shock|date | date | 48 | -0.2781 | [-2.1552, +1.5500] | 0.8336 | 0.8987 | 1.0000 |
| RES_GRP|team_margin_resid_qb_missing|gid | gid | 48 | -0.3000 | [-15.4143, +14.2389] | 0.9765 | 0.9895 | 1.0000 |
| RES_GRP|team_ats_cover_qb_missing|gid | gid | 48 | +0.1500 | [-0.2134, +0.4583] | 0.3828 | 0.8987 | 1.0000 |
| RES_GRP|team_margin_resid_high_shock|gid | gid | 48 | -2.5417 | [-11.8668, +5.9265] | 0.5777 | 0.8987 | 1.0000 |
| RES_GRP|team_ats_cover_high_shock|gid | gid | 48 | +0.0000 | [-0.2487, +0.2191] | 0.9665 | 0.9895 | 1.0000 |
| RES_GRP|total_under_rate_high_shock|gid | gid | 24 | +0.2500 | [-0.0833, +0.5833] | 0.2339 | 0.7980 | 1.0000 |

## 4. Walk-Forward Binary-Leg Diagnostic vs B1_market_close
- Legs: n=86 across 24 games / 9 ET dates (half-point spreads + totals; DK close no-vig real-vig baseline). B1 Brier=0.2507, logloss=0.6946.

| Scheme | Variant | n | Brier | Brier B1 | dBrier | Logloss | Logloss B1 | dLogloss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LODO | SHOCK | 86 | 0.2714 | 0.2507 | +0.0207 | 0.7405 | 0.6946 | +0.0460 |
| LODO | SHOCK_HHI | 86 | 0.2827 | 0.2507 | +0.0320 | 0.7645 | 0.6946 | +0.0699 |
| LODO | SHOCK_LAYOFF | 86 | 0.2861 | 0.2507 | +0.0354 | 0.7802 | 0.6946 | +0.0857 |
| LODO | SHOCK_QB | 86 | 0.2810 | 0.2507 | +0.0303 | 0.7639 | 0.6946 | +0.0693 |
| CHRONO(test>=12-23) | SHOCK | 36.0 | 0.2636 | 0.2484 | +0.0153 | 0.7212 | 0.6898 | +0.0314 |
| CHRONO(test>=12-23) | SHOCK_HHI | 36.0 | 0.2582 | 0.2484 | +0.0099 | 0.7102 | 0.6898 | +0.0204 |
| CHRONO(test>=12-23) | SHOCK_LAYOFF | 36.0 | 0.2833 | 0.2484 | +0.0350 | 0.7664 | 0.6898 | +0.0766 |
| CHRONO(test>=12-23) | SHOCK_QB | 36.0 | 0.2559 | 0.2484 | +0.0076 | 0.7054 | 0.6898 | +0.0156 |

- Score tests with gid- and ET-date-clustered bootstrap CIs are in the metrics JSON; no diagnostic variant beat B1_market_close at BH<=0.05 (global family).
- Stakes/P&L in dollars: **INCONCLUSIVE** — no real CFB Kalshi asks/mid exist locally; no ROI or maker claim is made; zero bets.

## 5. Multiplicity, Frozen Evaluator & Blind Recompute
- Global formal tests=69; BH<=0.05=4; Holm<=0.05=0.
- frozen_evaluator (LODO diagnostic panel, variant DIAG_LODO_SHOCK, rows=86): n=86, brier_model=0.271430878014987, brier_market=0.25070784412133357, brier_skill_vs_market=-0.08265809937571889, log_loss=0.7405324485350304, roi_post_fee=-0.03699840507608974 (diagnostic only; no CFB Kalshi asks).
- blind_recompute: result=REPRO_OK_NO_EDGE, label_sanity=SKIPPED, reproduction_ok=True, promotion_edge=FAIL (reproduction only; no promotion claimed).

## 6. Verdict & Why
- **Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- Gate failures:
  - F1/F2 historical multi-season CFB games/odds (2023-24..2025-26) absent locally; only 2026 season in data/raw/cfb/games.jsonl
  - F3 quote_time_log CFB rows=0 ET dates=0; results.jsonl CFB tickers=0 (<15 dates, <23k legs)
  - no dated pre-kickoff opt-out/portal news source for bowls (0 keyword-matched pre-kickoff articles); absence is ex-post only, so timing/market-underreaction cannot be tested
  - 2026 bowl diagnostic uses ex-post participation (postgame box score) with n=24 bowls / 9 ET dates < 15 and single-book DK close proxy (not real-vig consensus_main)
  - no CFB Kalshi asks/mid in quote_time_log or ladder for the official source; stakes/P&L INCONCLUSIVE (no real CFB asks)
- The CFB bowl roster-shock hypothesis remains untestable at promotion quality on local data. No dual-baseline OOS win exists; no real-ask ROI is computable; the ex-post shock is not a pregame feature. Fail-closed INCONCLUSIVE.

## 7. Artifacts
- Script: `fbq785_env_cfb_bowl_optout_roster_shock.py`; Metrics: `fbq785_env_cfb_bowl_optout_roster_shock.json`; Report: `fbq785_env_cfb_bowl_optout_roster_shock.md`.
- OOS prediction panel: `fbq785_env_cfb_bowl_optout_roster_shock_preds.csv` (rows=86, promotion_eligible=0) — written for frozen_evaluator/blind_recompute then deleted per non-EDGE disk hygiene (verdict INCONCLUSIVE; no winner to retain).
- 5-line verified summary appended to `MASTER_FINDINGS.md` (duplicate-guarded).
