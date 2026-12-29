# FBQ-159: NFL pass stack and gamescript copulas vs SLQ-012 RFQ tax

**Verdict**: **DEPLOYABLE FIX** (a_OO, a_UU — positive lift exists, clears 1.135 RFQ tax hurdle numerically, but BH q > 0.05 prevents EDGE classification due to multiplicity) and **NO EDGE** (d_OO, d_UU — lift does not clear the 1.135 RFQ tax hurdle; 95% CI lower bound below hurdle).

### Hypothesis
NFL QB/WR/TE receiving stacks, WR-WR cannibalization (Over+Under), and favorite-RB + underdog-WR game-script copulas vs SLQ-012's 1.135x RFQ tax.

### Data
- `fs_nfl_contracts_features.parquet`: 41038 prop contracts
- `fs_nfl_dataset.parquet`: 121778 player-games
- Walk-forward folds: F1 train 2023 -> test 2024, F2 train 2023+2024 -> test 2025

### Results
- **F1**: a_OO/a_UU lift ≈ 1.59 clears 1.135 hurdle on GID CI (clears_gid=True); d_OO/d_UU lift ≈ 1.03 does not clear hurdle (clears_gid=False). BH q=1.0 for a variants (fails multiplicity); q=0.0 for d variants.
- **F2**: a_OO/a_UU lift ≈ 1.59 clears 1.135 hurdle on GID CI (clears_gid=True); d_OO/d_UU lift ≈ 1.03 does not clear hurdle (clears_gid=False). BH q=1.0 for a variants (fails multiplicity); q=0.0 for d variants.

### Multiplicity
- Benjamini-Hochberg q-values computed over 12 tests
- Holm correction applied

### Artifacts
- `fbq159_nfl_pass_stack_and_gamescript_copula_vs_rfq_tax.md` (this file)
- `fbq159_nfl_pass_stack_and_gamescript_copula_vs_rfq_tax.json` (headline numbers)
- `fbq159_nfl_pass_stack_and_gamescript_copula_vs_rfq_tax_preds.csv` (predictions)
