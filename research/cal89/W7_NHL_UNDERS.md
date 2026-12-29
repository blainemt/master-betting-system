# NHL points unders — NOT-YET

Read-only offline exact-contract audit. Earliest capture before threshold/outcome filtering; later grades supply outcomes only. Conflicting and nonbinary grades excluded. All list freeze versions are diagnostic; source cohorts overlap and are never pooled. Joint means numeric model>=.89, ask<=.90, model-ask<=.15 only; lineup and other placement gates are not asserted. Ask is execution price, not no-vig probability. Post-start logged pregame models do not validate a live estimator. Wilson 95% intervals ignore game/date correlation; no locked forward test is claimed.

| Source | Timing | Filter | Wins/n | Hit | Wilson 95% | Mean model | Priced n | Mean ask |
|---|---|---|---:|---:|---|---:|---:|---:|
| pick_log | pregame | model_ge89 | 0/0 | — | — | — | 0 | — |
| pick_log | pregame | joint_89_90_15 | 0/0 | — | — | — | 0 | — |
| pick_log | post_start | model_ge89 | 0/0 | — | — | — | 0 | — |
| pick_log | post_start | joint_89_90_15 | 0/0 | — | — | — | 0 | — |
| pick_log | unknown | model_ge89 | 0/0 | — | — | — | 0 | — |
| pick_log | unknown | joint_89_90_15 | 0/0 | — | — | — | 0 | — |
| list_snapshots | pregame | model_ge89 | 18/19 | 94.7% | 75.4%–99.1% | 95.3% | 19 | 94.3% |
| list_snapshots | pregame | joint_89_90_15 | 0/0 | — | — | — | 0 | — |
| list_snapshots | post_start | model_ge89 | 0/0 | — | — | — | 0 | — |
| list_snapshots | post_start | joint_89_90_15 | 0/0 | — | — | — | 0 | — |
| list_snapshots | unknown | model_ge89 | 0/0 | — | — | — | 0 | — |
| list_snapshots | unknown | joint_89_90_15 | 0/0 | — | — | — | 0 | — |

List-freeze evidence spans 2 games on ['2026-10-21']. Model minus observed hit: 0.6%; observed hit minus paired ask: 0.5%. Point-estimate overconfidence flag: True; mean model above Wilson upper: False. Model–ask gaps >15 points: 0.

No independent forward calibration of surviving priced NHL points unders across multiple dates. Sparse or empty historical high-confidence cohorts cannot establish confident-leg reliability.

Model overconfidence flags, paired priced hit-minus-ask, >15-point disagreement counts, exact rows and coverage are in the JSON. Null means insufficient evidence, not a calibration pass.

Available local scans/finals are NBA only; no NHL live outcomes imputed.

No production settings, orders, or thresholds changed.
