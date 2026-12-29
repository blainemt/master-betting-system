# FBQ-822: BUM-style difficulty-adjusted umpire skill for MLB 2027 strikeout, walk and totals legs

**Verdict: INCONCLUSIVE.** EDGE=False; DEPLOYABLE_FIX=False. No profitable-ROI claim, no maker-ROI claim.

## Strongest counterargument first
The plate-umpire channel may already be priced by closing lines and by FBQ-529's simpler zone-expansion feature. On the only local real-quote MLB panel (seasonal 2026 KXMLBKS, not the required Dec-2026 panel), the league baseline, FBQ-529 `r_oz`, C10 SELL-chain and isolated C11 BUM all **lose to the real Kalshi midpoint** on Brier and log-loss, and all lose money after exact taker fees. The required F1/F2 real-vig `consensus_main` MLB baseline and Dec-2026 MLB Kalshi quote/results coverage are absent, so the mandated dual-baseline gate cannot be adjudicated for the full hypothesis.

## Data coverage and dual-baseline gate
- `fs_parlay_legs.parquet`: sports {'NBA': 779307, 'NFL': 82076, 'NHL': 20302, 'NCAAB': 68286}; MLB rows = 0.
- `data/odds_api_historical/event_odds`: sport dirs ['nba', 'ncaab', 'ncaaf', 'nfl', 'nhl']; no MLB directory.
- `data/odds_hist.db` (opened read-only only by the earlier coverage audit; not opened by this script): events/prop_lines contain NFL, NBA and NHL only; no MLB B1 close lines.
- `research/model_continuous/quote_time_log/log/manifest.jsonl`: 544 snapshots, rows by sport {'NBA': 1431408, 'NCAAB': 1201126, 'NFL': 147262, 'NHL': 345350}; MLB rows = 0.
- Dec-2026 global quote_time_log + results.jsonl panel reported by the source audit: {'available': True, 'rows': 53206, 'et_dates': 18, 'tickers': 26678, 'mlb_rows': 0, 'gate_15_dates_23k': True} (the 15-date/23k-leg global gate passes, but MLB rows are zero because MLB is in its off-season).
- Seasonal 2026 MLB KXMLBKS real pre-tip panel used as an F3 analogue: 16,868 side rows / 9,162 contracts / 2,375 games / 184 ET dates (2026-03-25 to 2026-09-27), spread <= 0.05, ask 35-70c, DNP excluded, ET slate_date mismatches = 0.
- **B1 real-vig F1/F2 MLB baseline:** ABSENT (0 rows). **Kalshi mid F3 Dec-2026 MLB baseline:** ABSENT (0 rows). The seasonal 2026 Kalshi panel is reported separately and is not substituted for the missing split.

## BUM / CALL / SELL rebuild and stability
- Per-season difficulty curve: signed ball-touch distance `d_in = 1.45in + signed distance to rounded 8.5in-half rulebook core [sz_bot, sz_top]`; 0.25in edge/side curves by batter-relative edge (top/bottom/inside/outside) and true ball/strike side; close = g < 0.90; misses weighted by `-ln(1-g)`; league centering enforced exactly per season.
- Umpire skill uses only games before the test decision date, empirical-Bayes shrunk, qualification >=300 close calls per umpire-season (900 pooled for F3 prior).
- Judgement taken-pitch coverage: 2023 = 352,377 final takes / 2,388 games / 90 qualified umps; 2024 = 346,513 / 2,391 / 87; 2025 = 348,533 / 2,395 / 84; 2026 = 352,135 / 2,399 / 88.
- 2026 original pre-challenge ABS calls are unavailable locally; 2026 uses observed Statcast calls and ABS attenuation is tested only as a separate candidate (C14).

| transition | shrunk BUM r | shrunk SELL r | raw CALL r | raw SELL r | raw accuracy r |
|---|---:|---:|---:|---:|---:|
| 2023_to_2024 | 0.71 | 0.543 | 0.684 | 0.518 | 0.647 |
| 2024_to_2025 | 0.69 | 0.473 | 0.612 | 0.462 | 0.578 |
| 2025_to_2026 | 0.627 | 0.425 | 0.55 | 0.439 | 0.589 |

The rebuilt YoY ordering reproduces the thread direction (BUM ~0.63-0.71 > CALL ~0.55-0.68 > raw accuracy ~0.58-0.65; SELL lower ~0.43-0.54), though 2026 ABS-era stability is weaker than the thread's 0.709-0.726 BUM range.

## Walk-forward outcome diagnostics (F1/F2/F3)
- The pre-declared outcome family has 48 tests in one BH/Holm family (ET slate_date cluster bootstrap B=1000): 3 BH improvements, 2 Holm improvements, and 21 BH-significant harms.
- Isolated **C11 BUM -> K**: F1 gain +0.001342 (CI [-0.000069,+0.002788], p=0.064, BH q=0.118); F2 gain -0.000473 (CI [-0.001980,+0.001026], p=0.530, BH q=0.652); F3 gain +0.000195 (CI [-0.001030,+0.001536], p=0.738, BH q=0.787). No fold survives BH/Holm.
- **C10 SELL -> K**: F1 gain +0.000949 (CI [+0.000453,+0.001492], BH q=0.004, Holm=0.048); F2 gain +0.000148 (CI [-0.000318,+0.000628], BH q=0.663, Holm=1.000); F3 gain +0.000194 (CI [-0.000221,+0.000595], BH q=0.511, Holm=1.000). The F1 improvement does not replicate in F2/F3.
- **FBQ-529 `r_oz` analogue -> K** (C1): harms every fold significantly (BH q=0.004, Holm=0.048; F1/F2/F3 gains -0.098, -0.106, -0.121), reconfirming FBQ-529 NO EDGE with the true geometry.
- **Pitcher deception (C3)**: F1 gain -0.001229 (BH q=0.004); F2 gain -0.000027 (BH q=0.974); F3 gain -0.002870 (BH q=0.004). It harms F1/F3 significantly and is null in F2.
- **Discovery candidates:** C12 outside-tilt x pitch-mix: no fold significant (F1 +0.000193, F2 -0.000258, F3 -0.000403, all BH q>=0.29/Holm=1); C13 SELL x night: F1 +0.001079 (BH q=0.004, Holm=0.048) but F2 +0.000145 and F3 +0.000201 not significant; C14 post-2026-07-16 ABS-era attenuation: F3 +0.000175, not significant (q=0.522). Catcher framing is INCONCLUSIVE (no catcher identifiers in derived tables).
- **Walks:** C15 SELL -> BB F1 +0.000675 (not survival at q=0.065/Holm 0.816), F2 +0.000217, F3 +0.000772 (BH q=0.011, Holm=0.136); no fold passes both corrections. C5 `r_oz` harms all folds.
- **Totals / SBR real-vig consensus (F1 2,365 games; F2 1,672 through 2025-08-16):** C16 SELL total and C7 run-environment are worse than SBR consensus on Brier/log-loss in both folds; e.g. C16 vs SBR F1 Brier gain -0.004498 (BH q=0.011), F2 -0.006088 (q=0.011); no BEY/EDGE claim from scoring-only SBR.

## F3 real-Kalshi market audit (seasonal 2026 KXMLBKS analogue)
Gain = score(real Kalshi midpoint) - score(model); positive favors model. Fee = exact `ceil(7 p (1-p))/100`; taker selection `p_model > side ask + fee`; two-sided YES/NO panel, no lookahead side choice.

| candidate | Brier gain | date-cluster 95% CI | log-loss gain | date-cluster 95% CI | selected n | stake | P/L | ROI |
|---|---:|---|---:|---|---:|---:|---:|---:|
| base (league count mean) | -0.02736 | [-0.03152, -0.02328] | -0.07605 | [-0.08920, -0.06325] | 7,152 | $3,853.12 | $-310.12 | -8.05% |
| C1 FBQ-529 r_oz | -0.04116 | [-0.04686, -0.03562] | -0.12059 | [-0.13854, -0.10338] | 7,531 | $4,076.81 | $-271.81 | -6.67% |
| C10 SELL-chain | -0.02736 | [-0.03130, -0.02334] | -0.07607 | [-0.08890, -0.06293] | 7,142 | $3,846.91 | $-315.91 | -8.21% |
| C11 isolated BUM | -0.02736 | [-0.03173, -0.02317] | -0.07605 | [-0.09001, -0.06408] | 7,153 | $3,851.96 | $-310.96 | -8.07% |

- Buy-all band (n=16,868): stake $9,159.59, P/L $-472.59, ROI -5.16%.
- Isolated C11 BUM selected taker arm: n=7,153, stake $3,851.96, P/L $-310.96, ROI -8.07%; date-cluster 95% CI [-0.1067, -0.0546]; gid-cluster 95% CI [-0.1086, -0.0534].
- All 8 market score gains are negative, with date-cluster 95% CIs entirely below zero (e.g. C11 Brier gain -0.02736, CI [-0.03173, -0.02317]; log-loss -0.07605, CI [-0.09001, -0.06408]). This means the real Kalshi midpoint beats the candidate, not the reverse.
- Multiplicity across 15 F3 market/tail tests: date-BH positive tests = []; date-Holm positive = []. All tests have one-sided improvement p>=0.79 and q=1.0.

### High-price tail check (85c+ K legs)
- Mapped prior-only BUM terciles (n=10,989 of 11,155 85-99c sides; 184 ET dates; overall bust rate 10.00%).
- High-minus-low success: -0.0070 (date CI [-0.0244, +0.0088], gid CI [-0.0228, +0.0087]), i.e. high-BUM did not reduce busts (point estimate slightly worse, not significant). No tail-leg DEPLOYABLE FIX.
- Extreme total-leg tail test: not testable, no local permitted MLB total/total-alt market quotes or outcomes.

## Pass/fail gate
- **EDGE:** fails. Beat-both-baselines, positive post-fee ROI, positive clustered CIs and BH q<=0.05 cannot be met; on available F3 real quotes every candidate loses, and F1/F2 B1 is missing.
- **DEPLOYABLE FIX:** fails. No significant multi-fold predictive/calibration/risk improvement under the dual-baseline and multiplicity rules; no tail bust reduction at equal/higher coverage; no total tail market data.
- **NO EDGE on available market-covered subset; overall INCONCLUSIVE** because required F1/F2 real-vig MLB `consensus_main` and Dec-2026 MLB Kalshi quote/results coverage are absent. No ROI, EDGE, or maker claim is made.

## Artifacts and safety
- Script: `fbq822_reddit_bum_umpire_skill_mlb.py`; metrics: `fbq822_reddit_bum_umpire_skill_mlb.json`; report: `fbq822_reddit_bum_umpire_skill_mlb.md`; OOS predictions: `fbq822_reddit_bum_umpire_skill_mlb_preds.csv` (20,905 rows = 16,868 F3 real-Kalshi K-rung side rows + 4,037 F1/F2 SBR total-over rows).
- No `translated_main_fair` / synthetic fair==ask rows used; no SQLite read or write in this script; no network, trading API, live process, recorder, secrets or env vars; no maker-ROI claim because no maker-priced claim is made; no git commit or push; all new outputs under `research/freebuff_runs/`.
