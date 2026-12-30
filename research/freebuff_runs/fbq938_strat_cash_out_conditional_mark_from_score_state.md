# FBQ-938 — NBA conditional `p_rem` from score state/time remaining (sell vs hold on recorded close events)

**Verdict: NO EDGE**

Research only. Read-only inputs; no bets, no API calls, no live-model changes, no git commit. All artifacts under `research/freebuff_runs/`.

## 1. Question and pre-registered rule

Can a survival/hazard model of remaining PTS/REB/AST/3PM (and remaining team/game points) given score state and time remaining produce a conditional mark `p_rem` good enough to improve the recorded sell-vs-hold decision on Kalshi combo cash-outs?

Pre-registered rule (inherited from FBQ-AC1228-6): **sell only if** `p_rem_hat <= net_bid - max(0.005, 0.10 * bid)`; default **HOLD**. `net_bid = yes_price - fees/contracts`. `p_rem_hat` for a combo is the product of per-leg conditional probabilities (maximum-entropy / independence assumption); Fréchet bounds are reported as sensitivity.

## 2. Data and guardrails

- Checkpoint panel: 436005 rows x 32 cols over 4060 player-games, seasons ['2023-24', '2024-25', '2025-26', '2026-27'], checkpoints [24, 12, 6, 3, 1] (causal: built only from plays at or before the checkpoint; box finals used only for the *outcome*, never for features).
- Close events: 18 `event=='close'` rows; 3 evaluable (NBA, all undecided legs inside the PTS/REB/AST/3PM + team/game-total model family, full PBP with wallclock available).
- F3 Dec-2026 panel: 67455 rows, 22 ET dates (gate: >=15 dates and >=23,000 tickers for any ROI claim).
- Guardrails honored: `translated_main_fair` rows used = 0; every timestamp converted to America/New_York `slate_date`; real asks / real-vig consensus only; exact taker fee `ceil(7*p*(1-p)*100)/100`; Nov 28-29 2026 excluded from every fit; holdout seasons/dates never used for fitting; no DB opened; no maker ROI claimed.

## 3. Model

- Per-stat NB2 log-linear mean model (PoissonRegressor log-link + method-of-moments dispersion `alpha`), features: `log_rem_min, elapsed_min, cur, cur_rate, prior_rate, prior_min, margin_team, pace, fouls, recent_share, rest_days, b2b, starter, box_min, active_state`.
- Causal prior-game expanding rates are computed within season with the current game removed (no same-game leakage).
- Team-points and game-total remaining-count models use `log_rem_min, elapsed_min, cur_team, team_rate, prior_team_rate, prior_opp_rate, margin_team, pace, rest_days, b2b` / `log_rem_min, elapsed_min, cur_total, total_rate, prior_total_rate, pace, margin_abs`.
- Walk-forward folds (game-disjoint): train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26; train seasons < 2026-27 -> test 2026-27; Dec-2026 fixed split train 12-03..12-10, test 12-11..12-27.

## 4. Walk-forward calibration (look family F1, BH + Holm)

| fold | stat | n | nll | nll_clim | mae | brier | brier_clim | brier_const | cal_slope | cal_int | pit_ks_p | p_vs_const |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wf_2024-25 | pts | 131,155 | 1.6334 | 1.6747 | 1.6092 | 0.08453 | 0.09524 | 0.11714 | 0.7055 | -0.2188 | 0.0 | 0.0012484394506866417 |
| wf_2025-26 | pts | 132,825 | 1.6289 | 1.6713 | 1.5914 | 0.08427 | 0.09498 | 0.11524 | 0.7107 | -0.2 | 0.0 | 0.0012484394506866417 |
| wf_2026-27 | pts | 40,480 | 1.6097 | 1.6511 | 1.5729 | 0.08346 | 0.09398 | 0.11627 | 0.7023 | -0.2501 | 0.0 | 0.0012484394506866417 |
| dec2026 | pts | 11,380 | 1.5926 | 1.6455 | 1.535 | 0.08146 | 0.09248 | 0.11472 | 0.7112 | -0.1813 | 0.0 | 0.0012484394506866417 |
| wf_2024-25 | reb | 131,155 | 0.9857 | 1.043 | 0.6735 | 0.05473 | 0.06113 | 0.06657 | 0.9616 | -0.0157 | 0.0 | 0.0012484394506866417 |
| wf_2025-26 | reb | 132,825 | 0.9794 | 1.0357 | 0.6577 | 0.05446 | 0.06059 | 0.06568 | 1.0004 | 0.0646 | 0.0 | 0.0012484394506866417 |
| wf_2026-27 | reb | 40,480 | 0.9711 | 1.0211 | 0.6644 | 0.05413 | 0.0597 | 0.0652 | 0.9819 | -0.0434 | 0.0 | 0.0012484394506866417 |
| dec2026 | reb | 11,380 | 0.9371 | 0.9913 | 0.6192 | 0.05164 | 0.05734 | 0.06344 | 0.899 | 0.0462 | 0.0 | 0.0012484394506866417 |
| wf_2024-25 | ast | 131,155 | 0.6979 | 0.7338 | 0.4435 | 0.04302 | 0.04692 | 0.05304 | 0.9646 | 0.0036 | 0.0 | 0.0012484394506866417 |
| wf_2025-26 | ast | 132,825 | 0.6956 | 0.7343 | 0.4404 | 0.04287 | 0.04689 | 0.0523 | 0.985 | 0.0556 | 0.0 | 0.0012484394506866417 |
| wf_2026-27 | ast | 40,480 | 0.6805 | 0.7194 | 0.4312 | 0.04169 | 0.04586 | 0.05132 | 0.9848 | -0.0153 | 0.0 | 0.0012484394506866417 |
| dec2026 | ast | 11,380 | 0.691 | 0.727 | 0.4211 | 0.04172 | 0.04605 | 0.05169 | 0.9143 | -0.011 | 0.0 | 0.0012484394506866417 |
| wf_2024-25 | t3p | 131,155 | 0.4812 | 0.5063 | 0.2882 | 0.04061 | 0.04343 | 0.0461 | 1.0344 | 0.1407 | 0.0 | 0.0012484394506866417 |
| wf_2025-26 | t3p | 132,825 | 2.8664 | 3.1186 | 1.1513 | 0.24133 | 0.25196 | 0.2471 | -2801113.6292 | -45976487.5383 | 0.0 | 0.0012484394506866417 |
| wf_2026-27 | t3p | 40,480 | 0.5765 | 0.6385 | 0.4343 | 0.04988 | 0.05675 | 0.06489 | 0.9256 | -0.8266 | 0.0 | 0.0012484394506866417 |
| dec2026 | t3p | 11,380 | 0.4807 | 0.5068 | 0.2998 | 0.04037 | 0.04325 | 0.04619 | 0.9376 | -0.2059 | 0.0 | 0.0012484394506866417 |

- F1 paired model-vs-constant Brier: 16/16 looks improve on the constant-rate baseline; 16/16 survive BH q<=0.05 on the paired game-cluster bootstrap
- BH q<=0.05 in F1: 16 of 16 looks.

## 5. New candidate features (look family F2, BH + Holm)

| candidate | n | spearman(resid, x) | p | bh_q | holm | dir |
|---|---|---|---|---|---|---|
| recent_pace_dev | 1,217,840 | -0.0177 | 0.0 | 0.0 | 0.0 | -1 |
| blowout_damp | 1,217,840 | 0.0122 | 0.0 | 0.0 | 0.0 | 1 |
| min_expect | 1,217,840 | -0.1503 | 0.0 | 0.0 | 0.0 | -1 |
| momentum | 1,217,840 | -0.006 | 0.0 | 0.0 | 0.0 | -1 |

Signed Spearman between the out-of-sample residual `rem - mu_hat` and each new candidate, pooled over the three season-level folds (2024-25, 2025-26, 2026-27 test seasons).

## 6. F3 Dec-2026 coverage gate and in-game mark vs market

- Coverage: 67,455 rows, 22 ET dates (2026-12-03..2026-12-27), 33,736 tickers; NBA props: 16,567 tickers / 19 ET dates / 16,567 pregame-marked tickers.
- Date gate (>=15): True; leg gate (>=23,000 tickers): True.
- Join to checkpoint panel: {'n_rows': 144615, 'n_tickers': 14463, 'n_dates': 18}

| mark | n | brier | logloss |
|---|---|---|---|
| pregame market mid | 16,567 | 0.13441 | 0.43055 |
| pregame system model | 16,567 | 0.13873 | - |
| in-game mark @ 24 min left | 28,923 | 0.08774 | 0.27973 |
| market mid @ 24 (same rows) | 28,923 | 0.13483 | 0.4316 |
| in-game mark @ 12 min left | 28,923 | 0.05791 | 0.18969 |
| market mid @ 12 (same rows) | 28,923 | 0.13483 | 0.4316 |
| in-game mark @ 6 min left | 28,923 | 0.03835 | 0.12888 |
| market mid @ 6 (same rows) | 28,923 | 0.13483 | 0.4316 |
| in-game mark @ 3 min left | 28,923 | 0.02397 | 0.08575 |
| market mid @ 3 (same rows) | 28,923 | 0.13483 | 0.4316 |
| in-game mark @ 1 min left | 28,923 | 0.01261 | 0.05122 |
| market mid @ 1 (same rows) | 28,923 | 0.13483 | 0.4316 |

The in-game mark sees live score state; the pregame market/system marks do not, so the comparison is diagnostic of information content, not a trading edge. No ROI is claimed from this table.

## 7. Recorded close events — state reconstruction and `p_rem`

| tag | ET date | legs | hit@close | open@close | unsupported open | p_rem | thr | decision | won final | revenue | hold | rule | rule-hold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D26_COS089_10 | 2026-12-26 | 10 | 8 | 2 | 0 | 0.064886 | 0.83532 | **sell** | True | 10.447 | 11.25 | 10.447 | -0.803 |
| D27_NBA_YES90_250X | 2026-12-27 | 97 | 69 | 28 | 0 | 0.117787 | 0.2214 | **sell** | True | 262.4968 | 1060.6 | 262.4968 | -798.1032 |
| D27_NBA_YES90_100X | 2026-12-27 | 77 | 56 | 21 | 0 | 0.47959 | 0.5013 | **sell** | True | 260.8182 | 466.66 | 260.8182 | -205.8418 |

Not evaluable (documented exclusions): `api_backfill_20261201__KXMVECROSSCATEGORY-S20264754BE877A7-D02F86A98D2` (game_not_indexed); `api_backfill_20261201__KXMVECROSSCATEGORY0-S2026WHOALVHSGR7KUCVE-JK3T26WY4` (game_not_indexed); `api_backfill_20261201__KXMVECROSSCATEGORY0-S2026LSLK3ZAAFON3PE3Z-ULH7RUT6N` (game_not_indexed); `api_backfill_20261201__KXMVECROSSCATEGORY0-S2026AOJEH6CS3BYA7GQB-T7FWFBLSZ` (game_not_indexed); `blaine_nov28_cfb_25leg_20261128` (game_not_indexed); `blaine_nov26_cfb_23leg_AVY7GW3C5` (game_not_indexed); `blaine_nov28_cfb_29leg_20261128` (game_not_indexed); `blaine_nov26_cfb_19leg_DAZW37GH3` (game_not_indexed); `U15_352PKOKQD` (game_not_indexed); `U15_W2OOXWOEE` (game_not_indexed); `U15_EF3OT736F` (game_not_indexed); `D25W4_45_PROT` (game_not_indexed); `D25W5_90PLUS` (game_not_indexed); `D25W4_45` (game_not_indexed); `D26_80_250X` (state_failed)

State at cash-out is reconstructed from the full ESPN play-by-play (`wallclock` <= close time): per-player PTS/REB/AST/3PM to date, fouls, team scores, pace, 6-minute window shares, rest/b2b/starter, then fed through the same causal feature pipeline used in training.

## 8. Sell vs hold dollars

- Evaluable events: 3 across 2 ET dates; undecided modelable legs: 51 (leg-level gate n>=50: True, date gate >=15: False).
- Pre-registered rule: 3 sell / 0 hold / 0 ambiguous; rule total $533.762; always-hold $1538.51; always-sell $533.762.
- Rule minus always-hold: $-1004.748 (cluster bootstrap by ET date: {'est': -334.916, 'ci_low': -501.9725, 'ci_high': -0.803, 'p_two': 0.0004997501249375312, 'n': 3, 'n_clusters': 2}).
- Rule minus always-sell: $0.0.
- Leg-level in-game Brier on undecided legs: 0.0301 (n=None); pregame side-ask Brier on the same legs: 0.00538 (n=51); paired p: {'est': -0.024725, 'ci_low': -0.427969, 'ci_high': -0.002466, 'p_two': 0.0004997501249375312, 'n_obs': 51, 'n_clusters': 3}.

## 9. Multiple testing and looks registry

- Registered looks: ['F1: walk-forward Brier/NLL of base mark vs constant-rate and climatology baselines, 4 stats x 4 folds (BH+Holm)', 'F2: signed Spearman of OOS residual vs 4 new candidate features (BH+Holm)', 'F3: F3 Dec-2026 pregame + 5 in-game checkpoints, ours vs market mid (BH+Holm)', 'F4: close-event leg-level in-game Brier vs pregame side ask; pre-registered rule dollars vs always-hold / always-sell (cluster bootstrap)']
- F1 16/16 BH-significant; F2 4/4 BH-significant; F3/F4 reported with paired p-values

## 10. Verdict

**NO EDGE** — the pre-registered rule loses $1004.75 versus always-hold on the 3 evaluable recorded cash-outs ($533.76 vs $1538.51); no ROI gate can be met on 2 ET dates

Artifacts: `fbq938_strat_cash_out_conditional_mark_from_score_state.json`, `fbq938_strat_cash_out_conditional_mark_from_score_state.md` (no `_preds.csv`: verdict is not EDGE/DEPLOYABLE FIX).
