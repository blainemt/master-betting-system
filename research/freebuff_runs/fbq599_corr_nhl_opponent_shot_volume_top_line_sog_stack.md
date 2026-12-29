# FBQ-599 — NHL Same-Game Shot-Volume Pace & Dual-Skater SOG YES Stack

- Generated: 2026-12-25T19:29:15.706505-05:00 | Bootstrap: B=2000 | Verdict: **NO EDGE**
- Decision scope: same-team PP1/top-six proxy SOG pair only, evaluated as a component; the requested SOG-pair + game-total alt-OVER triple cannot be fully tested from available paired market/outcome data.

## Evidence and method

- Historical contract rows after real-vig filters: 5,745; joined player rows: 1,740; top-PP-TOI pair rows: 1,740; games: 290; seasons: `{"2023-24": 624, "2024-25": 570, "2025-26": 546}`.
- Historical price anchor is `consensus_main`/de-vigged `market_p` from `fs_nhl_contracts_features.parquet` (`books >= 2`, modal line). `translated_main_fair` was not read or used.
- Pair eligibility: both players are forwards in the top three of their team-game by strictly-prior PP TOI; historical primary mainline proxy is modal SOG line nearest 2.5. This is a role proxy, not verified line-combination identity.
- B1 pair probability = product of both real-vig closing probabilities. Residual logistic models are trained on the fold's historical seasons only; features are lagged PP/SOG/team-shot-volume/closing-total fields in the derived player panel.
- Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24 + 2024-25 -> test 2025-26. Each fold enforces zero `gid` overlap. Improvements are baseline loss minus model loss; positive is better. Game- and ET-date-clustered B=2000 bootstrap; BH/Holm across all formal fold × arm × metric × cluster cells.

## F1/F2 results vs B1_market_close

| Fold | Arm | n pairs | Games | ET dates | B1 Brier | Model Brier | Δ Brier (improvement) | Game CI | B1 log-loss | Model log-loss | Δ log-loss | Game CI | BH q (Brier / LL) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|
| F1 | PACE_ONLY | 570 | 95 | 95 | 0.17586 | 0.17452 | +0.00134 | [-0.00521, +0.00711] | 0.53595 | 0.53431 | +0.00164 | [-0.01864, +0.01931] | 0.9015492253873063 / 0.9015492253873063 |
| F1 | ROLE_PACE | 570 | 95 | 95 | 0.17586 | 0.17533 | +0.00054 | [-0.00691, +0.00715] | 0.53595 | 0.53800 | -0.00205 | [-0.02668, +0.01898] | 0.9015492253873063 / 0.9015492253873063 |
| F1 | CREATIVE_T2735U | 570 | 95 | 95 | 0.17586 | 0.17363 | +0.00223 | [-0.00501, +0.00890] | 0.53595 | 0.53234 | +0.00362 | [-0.01945, +0.02459] | 0.9015492253873063 / 0.9015492253873063 |
| F2 | PACE_ONLY | 546 | 91 | 91 | 0.18022 | 0.18109 | -0.00087 | [-0.00495, +0.00307] | 0.54512 | 0.54766 | -0.00255 | [-0.01423, +0.00878] | 0.9015492253873063 / 0.9015492253873063 |
| F2 | ROLE_PACE | 546 | 91 | 91 | 0.18022 | 0.18110 | -0.00088 | [-0.00530, +0.00326] | 0.54512 | 0.54842 | -0.00330 | [-0.01610, +0.00847] | 0.9015492253873063 / 0.9015492253873063 |
| F2 | CREATIVE_T2735U | 546 | 91 | 91 | 0.18022 | 0.18111 | -0.00090 | [-0.00661, +0.00420] | 0.54512 | 0.54908 | -0.00396 | [-0.02137, +0.01133] | 0.9015492253873063 / 0.9015492253873063 |

### High-event pace check (train-fold 75th percentile)

Descriptive only; high-event test cells are sparse and are not an ROI or edge claim.

| Fold | Train q75 pace cutoff | High-event pairs / games | Observed dual-hit | Mean B1 product | Excess joint | Other pairs / games | Other excess joint |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 31.1883 | 18 / 3 | 0.5000 | 0.2689 | 0.2311 | 552 / 92 | -0.0307 |
| F2 | 30.6111 | 30 / 5 | 0.2667 | 0.2390 | 0.0276 | 516 / 86 | -0.0186 |

## F3 and execution coverage

- Full Dec-2026 quote-time audit: 2,992,698 rows, 131,182 ticker-sides, 24 ET game dates (2026-12-03 00:00:00 through 2026-12-26 00:00:00). Joined to binary `results.jsonl`: 1,316,462 quote rows, 60,506 ticker-sides, 30,253 tickers over 20 ET dates (2026-12-03 00:00:00 through 2026-12-25 00:00:00). Full quote+results 15-date/23k-leg gate: **True**.
- NHL KXNHLSOG quote rows: **0**; NHL KXNHLPTS quote coverage: 16 ET dates. KXNHLSOG is absent, so no real SOG-YES F3 ask/mid or stack ROI is available. F1/F2 have no historical Kalshi-mid pair baseline in these derived panels; required BOTH-baseline gate cannot pass.
- Full NHL alt-total/SOG pair F3 execution is not inferred from individual component odds or `real_kalshi_combos.jsonl`; available NHL combo records span fewer than 15 ET dates and are not an eligible substitute.
- Required maker diagnostic ran via `maker_fill_simulator.py cell_stats; strict fill_at_L / min ask<=L` on `fbq404_work/shadow_sim.parquet`: 282 NHL KXNHLPTS YES rows over 6 ET dates; E[y|fill]=0.102, adverse-selection vs all=-12.9pp (game-cluster CI [-20.9, -3.9]pp, ET-date CI [-21.4, -3.5]pp). This unrelated single-leg diagnostic is not the proposed SOG+total stack and cannot support its ROI/EDGE claim.

## Gate decision

- **EDGE: FAIL / NO EDGE.** F1/F2 do not supply a Kalshi-mid comparison and the requested F3 real SOG asks/triple-stack price are unavailable; therefore the mandatory both-baselines plus real-ask/fill-conditional execution gate is not satisfied. Historical pair-level results are component diagnostics only.
- **DEPLOYABLE FIX: FAIL / NO EDGE.** No result establishes a statistically significant improvement against both B1_market_close and Kalshi mid in both folds, nor a qualifying F3 real-ask or maker adverse-selection improvement.
- No taker/maker ROI, edge, or stack-price claim is made from synthetic/zero-vig fair-as-ask rows or inferred component products.

## Guardrails and limitations

- All UTC game starts used for `slate_date` were timezone-converted to America/New_York; Nov 28-29 ET slates were excluded.
- SQLite databases were not opened. No live systems, APIs, bets, environment variables, or secrets were accessed.
- Maker adverse-selection inference used the reusable simulator and FBQ-404 shadow cache; the cache has fewer than 15 ET dates and covers KXNHLPTS, not KXNHLSOG or the target triple.
- `MASTER_FINDINGS.md` is git-tracked and was left untouched under the no-overwrite guard. A separate five-line versioned summary is in `fbq599_master_findings_append.md`.
- Artifacts: this script, matching `.json` metrics, this `.md` report, and `fbq599_master_findings_append.md`.
