# FBQ-763: Role-specific residual models over market logits

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Design and guardrails

- Panel: NBA YES-side player props, real-vig `consensus_main` only (73,146 eligible rows after real-vig ask/fair bounds from 73,943 aligned fs_nba_base rows; `translated_main_fair` never loaded), exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, Nov 28-29 excluded.
- Strict chronological walk-forward: F1 trains 2023-24 -> tests 2024-25; F2 trains 2023-24+2024-25 -> tests 2025-26; zero gid overlap asserted. F3 freezes all pre-2026-27 seasons and evaluates Dec-2026 NBA player-prop Kalshi quotes.
- Role-change flag is lagged from box scores only: |last-3 min mean - last-10 min mean| >= 4.0 minutes or starter-rate jump >= 0.5, with >= 4 prior games.
- All same-game box scores and PBP are lagged before the decision date; PBP and odds-hist joins use ET dates. odds_hist.db read only via SQLite URI mode=ro.
- No maker-ROI claim is made; no maker-priced outcome is presented. Historical Kalshi mid data is unavailable locally, so F1/F2 benchmark real-vig B1_market_close and a reproduced parent residual ensemble.

## Coverage

- Historical eligible rows: 73,146; seasons: {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}; markets: {'ast': 17994, 'pts': 19141, 'reb': 18938, 'tpm': 17073}.
- Feature bridge: box matched=1.0000; odds_hist matched=1.0000; PBP matched (2025-26)=0.9583.
- Full F3 coverage audit: 30,952 settled quote tickers over 20 ET dates (quote log 68,815 tickers / 25 ET dates); gate (15+ dates, 23k+ tickers)=True.
- Scored F3 NBA prop panel: 13,981 paired real-ask contracts over 17 ET dates; player-pid match share=1.0000.

## Primary walk-forward metrics

Lower Brier/log-loss is better. `d` values are model minus baseline; clustered 95% CIs are in the JSON. Parent = reproduced global residual rho blend on market features; main = role-aware + disagreement shrinkage.

| Fold | n | Model | Brier | LogLoss | Market Brier | d Brier vs market | d Brier vs parent |
|---|---:|---|---:|---:|---:|---:|---:|
| F1 | 25016 | parent | 0.244620 | 0.682130 | 0.244765 | -0.000146 | 0 |
| F1 | 25016 | main | 0.244901 | 0.682710 | 0.244765 | 0.000136 | 0.000282 |
| F1 | 25016 | role_aware | 0.244892 | 0.682686 | 0.244765 | 0.000127 | 0.000272 |
| F1 | 25016 | shrunk_global | 0.244764 | 0.682433 | 0.244765 | -0.000002 | 0.000144 |
| F2 | 23548 | parent | 0.245128 | 0.683285 | 0.245381 | -0.000254 | 0 |
| F2 | 23548 | main | 0.245212 | 0.683456 | 0.245381 | -0.000170 | 0.000084 |
| F2 | 23548 | role_aware | 0.245212 | 0.683456 | 0.245381 | -0.000170 | 0.000084 |
| F2 | 23548 | shrunk_global | 0.245179 | 0.683389 | 0.245381 | -0.000202 | 0.000052 |
| F3 | 13981 | parent | 0.135471 | 0.434069 | 0.134989 | 0.000481 | 0 |
| F3 | 13981 | main | 0.135232 | 0.432857 | 0.134989 | 0.000243 | -0.000239 |
| F3 | 13981 | role_aware | 0.135252 | 0.432916 | 0.134989 | 0.000263 | -0.000219 |
| F3 | 13981 | shrunk_global | 0.135231 | 0.432855 | 0.134989 | 0.000242 | -0.000239 |

## H1 role-change expert results

- F1: role_aware vs global dBrier=0.000144, q_BH=0.0341; role_expert vs global on role-change rows dBrier=0.000682, q_BH=0.0341.
- F2: role_aware vs global dBrier=0.000033, q_BH=0.3913; role_expert vs global on role-change rows dBrier=0.000163, q_BH=0.4494.
- F3: role_aware vs global dBrier=0.000001, q_BH=0.9970; role_expert vs global on role-change rows dBrier=0.000004, q_BH=0.9970.

## H2 disagreement-shrinkage results

- F1: lambda=32.0; disagreement sparse mean=0.110487 vs non-sparse=0.100284 (corr with log1p n_prior=-0.0826); shrunk vs unshrunk dBrier=0.000016 (q_BH=0.7963); sparse-only dBrier=0.000628 (q_BH=0.8018).
- F2: lambda=0.0; disagreement sparse mean=0.103309 vs non-sparse=0.096052 (corr with log1p n_prior=-0.0364); shrunk vs unshrunk dBrier=-0.000000 (q_BH=0.9970); sparse-only dBrier=0.000000 (q_BH=0.9970).
- F3: lambda=32.0; disagreement sparse mean=0.106471 vs non-sparse=0.108923 (corr with log1p n_prior=0.0194); shrunk vs unshrunk dBrier=-0.000020 (q_BH=0.5671); sparse-only dBrier=-0.002910 (q_BH=0.5549).

## Candidate variables (new, pregame, walk-forward tested)

Seven candidates span rotation microstructure, hidden box-score form/luck, shot-diet geometry, physicality/foul rate, and market microstructure. Each is a one-variable L2 residual correction on the prior fold training slice; all fold/metric tests enter global BH/Holm. PBP rim-share is frozen prior-season fit (2025-26 -> F3 Dec-2026); Dec-2026 odds-hist rows are unavailable so odds candidates are skipped in F3. No candidate survives Holm adjustment (all p_holm > 0.05).

| Candidate | Family | F1 dBrier vs mkt | F2 dBrier vs mkt | F3 dBrier vs mkt | min q_BH |
|---|---|---:|---:|---:|---:|
| c_min_shock | coach_rotation_microstructure | -0.000002 | -0.000002 | -0.000001 | 0.5671 |
| c_stat_form_z | opportunity_quality_hidden_luck | -0.000001 | 0.000001 | 0.000001 | 0.4951 |
| c_shot_diet | scheme_shot_diet_geometry | -0.000005 | 0.000000 | -0.000001 | 0.2442 |
| c_foul_rate | schedule_fatigue_physicality | -0.000003 | -0.000002 | -0.000000 | 0.5130 |
| c_mkt_dispersion | market_microstructure_disagreement | -0.000017 | -0.000039 | n/a | 0.0341 |
| c_mkt_staleness | market_microstructure_timing | -0.000039 | -0.000043 | n/a | 0.0341 |
| c_pbp_rim_share | pbp_shot_diet_geometry | n/a | n/a | 0.000000 | 0.9970 |

## Fee-adjusted execution / ROI

Taker selection uses `p_model - ask - fee >= 0.02`; fees are exact ceil `ceil(0.07*p*(1-p)*100)/100`. Historical uses real-vig consensus_main ask; F3 uses real Kalshi yes/no asks with spread <= 0.05.

- F1 main: n=0, ROI=n/a, game CI=None, date CI=None, profit=$0.00, staked=$0.00; parent-model n=0, ROI=n/a.
- F2 main: n=0, ROI=n/a, game CI=None, date CI=None, profit=$0.00, staked=$0.00; parent-model n=0, ROI=n/a.
- F3 main: n=9, ROI=0.1605, game CI=[-0.41179348451709463, 0.7014846672860252], date CI=[-0.5062032475825581, 0.6383579959658169], profit=$0.83, staked=$5.17; parent-model n=115, ROI=-0.2754.

## Counterargument and decision

Strongest counterargument: role experts and disagreement shrinkage may only relearn market calibration, overfit small role-change subsets, or exploit season-specific noise without executable edge. The fixed chronological folds, temporal-only selection, lagged box/PBP features, both game- and date-clustered CIs, global BH/Holm correction, and real-ask exact-fee evaluation test this directly. Historical Kalshi mid is absent, so F1/F2 dual-baseline certification is not available; F3 provides the real-venue execution check.

**Decision: NO EDGE**. Gate: coverage=True; prediction improves both folds vs market and parent (Brier)=False; (logloss)=False; F3 ROI gate=False; historical ROI gate=False; any primary BH q<=0.05 improvement=True; deployable-fix significant both-fold improvement=False.

## Artifacts

- Reproducible script: `fbq763_ml_residual_market_logit_role_experts.py`
- Metrics and audit: `fbq763_ml_residual_market_logit_role_experts.json`
- Report: `fbq763_ml_residual_market_logit_role_experts.md`
- Per-row OOS predictions: `fbq763_ml_residual_market_logit_role_experts_preds.csv` (columns: p_model, p_market, outcome, date, gid)
- Verified five-line summary appended to `MASTER_FINDINGS.md`.
