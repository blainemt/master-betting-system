# FBQ-749 - Teammate shot allocation and passer-shooter dependence

**Verdict: INCONCLUSIVE** (no EDGE or deployment claim).

## Scope and guardrails
- Derived teammate OOS panel: 57635 rows, 972 games, 337 dates; F1/F2 are chronological and F3 is secondary.
- Parent probabilities and market probabilities are evaluated separately; no `translated_main_fair` rows are used.
- Three leakage-safe box-score candidates were screened: prior FGA HHI, prior top-shooter FGA share, and prior AST HHI.
- Exact paired RFQ prices are absent. Independent products and nth-root markup are not substituted, so fee-adjusted ROI is not claimed.

## OOS metrics
| fold | market | arm | model | n | brier | logloss |
|---|---|---|---|---:|---:|---:|
| F1 | ast | NN | candidate | 775 | 0.197974 | 0.585199 |
| F1 | ast | NN | candidate_prior_ast_hhi | 775 | 0.196531 | 0.581137 |
| F1 | ast | NN | candidate_prior_fga_hhi | 775 | 0.196863 | 0.582327 |
| F1 | ast | NN | candidate_prior_top_fga_share | 775 | 0.196897 | 0.582299 |
| F1 | ast | NN | creative | 775 | 0.196949 | 0.582212 |
| F1 | ast | NN | market | 775 | 0.196701 | 0.581645 |
| F1 | ast | NN | parent | 775 | 0.196794 | 0.581881 |
| F1 | ast | YY | candidate | 775 | 0.156873 | 0.492836 |
| F1 | ast | YY | candidate_prior_ast_hhi | 775 | 0.156299 | 0.491063 |
| F1 | ast | YY | candidate_prior_fga_hhi | 775 | 0.156415 | 0.491510 |
| F1 | ast | YY | candidate_prior_top_fga_share | 775 | 0.156369 | 0.491379 |
| F1 | ast | YY | creative | 775 | 0.162645 | 0.507855 |
| F1 | ast | YY | market | 775 | 0.158346 | 0.496813 |
| F1 | ast | YY | parent | 775 | 0.158116 | 0.496182 |
| F1 | pts | NN | candidate | 1557 | 0.192378 | 0.572956 |
| F1 | pts | NN | candidate_prior_ast_hhi | 1557 | 0.191957 | 0.571855 |
| F1 | pts | NN | candidate_prior_fga_hhi | 1557 | 0.191961 | 0.571875 |
| F1 | pts | NN | candidate_prior_top_fga_share | 1557 | 0.192145 | 0.572351 |
| F1 | pts | NN | creative | 1557 | 0.191701 | 0.571191 |
| F1 | pts | NN | market | 1557 | 0.191785 | 0.571366 |
| F1 | pts | NN | parent | 1557 | 0.191777 | 0.571345 |
| F1 | pts | YY | candidate | 1557 | 0.160431 | 0.501607 |
| F1 | pts | YY | candidate_prior_ast_hhi | 1557 | 0.160356 | 0.501334 |
| F1 | pts | YY | candidate_prior_fga_hhi | 1557 | 0.160464 | 0.501643 |
| F1 | pts | YY | candidate_prior_top_fga_share | 1557 | 0.160560 | 0.501958 |
| F1 | pts | YY | creative | 1557 | 0.163287 | 0.509319 |
| F1 | pts | YY | market | 1557 | 0.162548 | 0.507419 |
| F1 | pts | YY | parent | 1557 | 0.162586 | 0.507519 |
| F1 | reb | NN | candidate | 775 | 0.180743 | 0.547459 |
| F1 | reb | NN | candidate_prior_ast_hhi | 775 | 0.180433 | 0.546349 |
| F1 | reb | NN | candidate_prior_fga_hhi | 775 | 0.180178 | 0.545738 |
| F1 | reb | NN | candidate_prior_top_fga_share | 775 | 0.180292 | 0.545978 |
| F1 | reb | NN | creative | 775 | 0.181921 | 0.549907 |
| F1 | reb | NN | market | 775 | 0.180289 | 0.545876 |
| F1 | reb | NN | parent | 775 | 0.180396 | 0.546167 |
| F1 | reb | YY | candidate | 775 | 0.169551 | 0.522334 |
| F1 | reb | YY | candidate_prior_ast_hhi | 775 | 0.168101 | 0.518719 |
| F1 | reb | YY | candidate_prior_fga_hhi | 775 | 0.168065 | 0.518586 |
| F1 | reb | YY | candidate_prior_top_fga_share | 775 | 0.168465 | 0.519649 |
| F1 | reb | YY | creative | 775 | 0.169159 | 0.521443 |
| F1 | reb | YY | market | 775 | 0.168207 | 0.518885 |
| F1 | reb | YY | parent | 775 | 0.168413 | 0.519458 |
| F1 | tpm | NN | candidate | 777 | 0.183419 | 0.551901 |
| F1 | tpm | NN | candidate_prior_ast_hhi | 777 | 0.183189 | 0.551262 |
| F1 | tpm | NN | candidate_prior_fga_hhi | 777 | 0.183166 | 0.551248 |
| F1 | tpm | NN | candidate_prior_top_fga_share | 777 | 0.183223 | 0.551330 |
| F1 | tpm | NN | creative | 777 | 0.183304 | 0.551581 |
| F1 | tpm | NN | market | 777 | 0.183044 | 0.550882 |
| F1 | tpm | NN | parent | 777 | 0.183062 | 0.550940 |
| F1 | tpm | YY | candidate | 777 | 0.156043 | 0.490217 |
| F1 | tpm | YY | candidate_prior_ast_hhi | 777 | 0.156203 | 0.490566 |
| F1 | tpm | YY | candidate_prior_fga_hhi | 777 | 0.156113 | 0.490390 |
| F1 | tpm | YY | candidate_prior_top_fga_share | 777 | 0.156235 | 0.490671 |
| F1 | tpm | YY | creative | 777 | 0.159805 | 0.500123 |
| F1 | tpm | YY | market | 777 | 0.157863 | 0.495235 |
| F1 | tpm | YY | parent | 777 | 0.157981 | 0.495559 |
| F2 | ast | NN | candidate | 760 | 0.172707 | 0.529016 |
| F2 | ast | NN | candidate_prior_ast_hhi | 760 | 0.172523 | 0.528538 |
| F2 | ast | NN | candidate_prior_fga_hhi | 760 | 0.171600 | 0.526191 |
| F2 | ast | NN | candidate_prior_top_fga_share | 760 | 0.171615 | 0.526229 |
| F2 | ast | NN | creative | 760 | 0.171386 | 0.525368 |
| F2 | ast | NN | market | 760 | 0.171009 | 0.524385 |
| F2 | ast | NN | parent | 760 | 0.170963 | 0.524247 |
| F2 | ast | YY | candidate | 760 | 0.184900 | 0.557172 |
| F2 | ast | YY | candidate_prior_ast_hhi | 760 | 0.184311 | 0.555549 |
| F2 | ast | YY | candidate_prior_fga_hhi | 760 | 0.183766 | 0.553898 |
| F2 | ast | YY | candidate_prior_top_fga_share | 760 | 0.183802 | 0.554057 |
| F2 | ast | YY | creative | 760 | 0.183621 | 0.553550 |
| F2 | ast | YY | market | 760 | 0.183178 | 0.552303 |
| F2 | ast | YY | parent | 760 | 0.183164 | 0.552262 |
| F2 | pts | NN | candidate | 1519 | 0.191826 | 0.572536 |
| F2 | pts | NN | candidate_prior_ast_hhi | 1519 | 0.191164 | 0.570898 |
| F2 | pts | NN | candidate_prior_fga_hhi | 1519 | 0.190411 | 0.568938 |
| F2 | pts | NN | candidate_prior_top_fga_share | 1519 | 0.190168 | 0.568167 |
| F2 | pts | NN | creative | 1519 | 0.190287 | 0.568485 |
| F2 | pts | NN | market | 1519 | 0.190133 | 0.568092 |
| F2 | pts | NN | parent | 1519 | 0.190132 | 0.568092 |
| F2 | pts | YY | candidate | 1518 | 0.179259 | 0.545793 |
| F2 | pts | YY | candidate_prior_ast_hhi | 1518 | 0.176762 | 0.538556 |
| F2 | pts | YY | candidate_prior_fga_hhi | 1518 | 0.176726 | 0.538425 |
| F2 | pts | YY | candidate_prior_top_fga_share | 1518 | 0.176650 | 0.538207 |
| F2 | pts | YY | creative | 1518 | 0.177060 | 0.539302 |
| F2 | pts | YY | market | 1518 | 0.176971 | 0.539087 |
| F2 | pts | YY | parent | 1518 | 0.176969 | 0.539080 |
| F2 | reb | NN | candidate | 763 | 0.215817 | 0.625822 |
| F2 | reb | NN | candidate_prior_ast_hhi | 763 | 0.215339 | 0.623991 |
| F2 | reb | NN | candidate_prior_fga_hhi | 763 | 0.214353 | 0.621991 |
| F2 | reb | NN | candidate_prior_top_fga_share | 763 | 0.215987 | 0.626274 |
| F2 | reb | NN | creative | 763 | 0.214085 | 0.620913 |
| F2 | reb | NN | market | 763 | 0.215232 | 0.623963 |
| F2 | reb | NN | parent | 763 | 0.214879 | 0.622977 |
| F2 | reb | YY | candidate | 762 | 0.162997 | 0.508211 |
| F2 | reb | YY | candidate_prior_ast_hhi | 762 | 0.162970 | 0.508144 |
| F2 | reb | YY | candidate_prior_fga_hhi | 762 | 0.161690 | 0.504559 |
| F2 | reb | YY | candidate_prior_top_fga_share | 762 | 0.161542 | 0.504150 |
| F2 | reb | YY | creative | 762 | 0.164947 | 0.512949 |
| F2 | reb | YY | market | 762 | 0.163366 | 0.508904 |
| F2 | reb | YY | parent | 762 | 0.163706 | 0.509803 |
| F2 | tpm | NN | candidate | 759 | 0.202683 | 0.595303 |
| F2 | tpm | NN | candidate_prior_ast_hhi | 759 | 0.202467 | 0.594578 |
| F2 | tpm | NN | candidate_prior_fga_hhi | 759 | 0.202134 | 0.593804 |
| F2 | tpm | NN | candidate_prior_top_fga_share | 759 | 0.201843 | 0.592969 |
| F2 | tpm | NN | creative | 759 | 0.200581 | 0.589331 |
| F2 | tpm | NN | market | 759 | 0.201414 | 0.591509 |
| F2 | tpm | NN | parent | 759 | 0.201347 | 0.591334 |
| F2 | tpm | YY | candidate | 759 | 0.158398 | 0.493778 |
| F2 | tpm | YY | candidate_prior_ast_hhi | 759 | 0.158140 | 0.493515 |
| F2 | tpm | YY | candidate_prior_fga_hhi | 759 | 0.158080 | 0.492807 |
| F2 | tpm | YY | candidate_prior_top_fga_share | 759 | 0.157697 | 0.491840 |
| F2 | tpm | YY | creative | 759 | 0.159168 | 0.497209 |
| F2 | tpm | YY | market | 759 | 0.158550 | 0.495332 |
| F2 | tpm | YY | parent | 759 | 0.158656 | 0.495646 |

## Why no stronger verdict
- The fixed prediction panel supports probability evaluation, but it does not contain exact teammate-combo asks, fills, or fee inputs.
- Therefore the required 50-bet fee-adjusted ROI gate and maker adverse-selection simulation cannot be satisfied without inventing a price baseline.
- Candidate-variable rows and compact predictions are retained for audit; no deployment recommendation is made.

## Artifacts
- `fbq749_corr_teammate_shot_allocation_assist_networks.json`
- `fbq749_corr_teammate_shot_allocation_assist_networks_preds.csv`
- `fbq749_corr_teammate_shot_allocation_assist_networks.py`
