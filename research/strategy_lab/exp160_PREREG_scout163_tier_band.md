# Exp 160 prereg — scout-2026-12-02-163 (NBA 10+ pts tier base-rate band)
Frozen Dec 3 2026 ~4:15 AM PT, BEFORE any 2026-27 leg was scored. Paper/offline.

Data: data/nba_factors/player_features.pkl (seasons 2023-2025 = 2023-24..2025-26; read-only);
legs = research/mass_search/data/k_legs.parquet, KXNBAPTS threshold 10, y in {0,1} (scalar DNP rows dropped, disclosed).
Tier = player's PREVIOUS full-season ppg (games with min > 0, >= 10 games). Tiers: <10, 10-14, 14-18, 18-22, 22-26, 26+.
Band (fit only on 2023->2024 and 2024->2025 season pairs): P(pts >= 10 | played, prior-season tier).
Holdout: 2026-27 legs, tier from 2025-26 (season label 2025). Ticker player code -> pid via first initial + last name
(+ team) matched to athletes/*.json; ambiguous/unmatched dropped (count reported).
Primary window Nov 6-27; Nov 28-29 barred (show only). Early Nov 6-16 / late Nov 17-27.
Fee 0.07a(1-a). r = y - a - fee (per contract, $) ; $/$1 = r / a. Game-cluster bootstrap B=4000, seed 160.

Tests (m = 3):
H1 overconfidence audit: YES legs with model_p > band + .03 — mean (y - model_p); vs legs with |model_p - band| <= .03.
H2 cheap floors: YES legs with ask + fee < band - .03 — mean r. Mirror: NO legs where NO ask + fee < (1 - band) - .03.
H3 80% rule restriction: YES legs model_p >= .80: r for tier >= 18 vs tier < 18 (difference).
Pass = CI > 0 in primary AND same sign early and late AND Bonferroni over non-grid m (p < .05/m_total). Otherwise lead or fail.
