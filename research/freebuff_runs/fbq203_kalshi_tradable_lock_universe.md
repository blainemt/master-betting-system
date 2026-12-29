# FBQ-203: Kalshi-tradable lock universe

## Verdict
**NO EDGE**. No cell is treated as deployable unless it passes both chronological folds, both cluster bootstrap lower bounds, and BH q <= 0.05.

## Data and mask
The Dec 1-21, 2026 zero-refit mask contains **60** distinct `(sport, stat, side, line_bucket)` cells from `fs_parlay_forward_legs.parquet`; available rows end on 2026-12-16. Nov 28-29 were excluded by rule. Historical evaluation uses 341,813 NBA alternate-rung rows from `fs_nba_base.parquet`. The NHL and NFL panels lack alternate-line side/rung columns, so no NHL/NFL historical cell scores are invented.

## Method
Each cell is evaluated only if it is in the observed Kalshi mask. F1 trains on 2023-24 and tests 2024-25; F2 trains on 2023-24 plus 2024-25 and tests 2025-26. Venn-Abers is fit chronologically, with a 20% chronological calibration slice used for a conservative 95% residual lower bound. Taker uses the exact requested fee formula. Maker uses the same formula at the observed ask minus one cent as a clearly labeled stress-test proxy. CIs are 1,000-replicate game- and date-clustered bootstrap intervals; BH and Holm corrections cover every non-empty cell/fold/variant test.

## Highest-ranked tested cells
| Fold | Variant | Cell | n | hit rate | ROI | date CI | game CI | BH q |
|---|---|---|---:|---:|---:|---|---|---:|
| F2 | taker_proxy | NBA/ast/NO/6 | 54 | 0.926 | -0.0285 | [-0.11359596920267291, 0.03266813832011958] | [-0.11124771399175203, 0.03319054488234165] | 0.8916 |
| F2 | maker_proxy | NBA/ast/NO/6 | 104 | 0.913 | -0.0403 | [-0.09281629194305738, 0.009509293344868688] | [-0.10400789457908738, 0.011393440653064947] | 1.0000 |
| F2 | taker_proxy | NBA/ast/NO/7 | 1 | 1.000 | 0.0789 | [None, None] | [None, None] | 1.0000 |
| F2 | maker_proxy | NBA/ast/NO/7 | 4 | 1.000 | 0.0541 | [0.040804316747123155, 0.07874701170080446] | [0.04053395881570971, 0.07874701170080446] | 0.0031 |
| F1 | maker_proxy | NBA/ast/NO/6 | 80 | 0.975 | 0.0388 | [-0.003498464774336969, 0.06729122968057141] | [-0.001618980396340931, 0.06745990813662855] | 0.0925 |
| F1 | taker_proxy | NBA/ast/NO/6 | 44 | 0.955 | 0.0163 | [-0.05741441488591466, 0.06700651764016617] | [-0.05866415710011733, 0.06709144230055163] | 0.4696 |
| F2 | taker_proxy | NBA/ast/NO/5 | 31 | 0.935 | 0.0270 | [-0.08755010371787474, 0.10295190190192953] | [-0.08247659555948351, 0.1019380291367349] | 0.4727 |
| F2 | maker_proxy | NBA/ast/NO/5 | 60 | 0.883 | -0.0302 | [-0.13037222180256505, 0.048814285059163326] | [-0.12682179326840448, 0.048139321451525774] | 0.8916 |
| F2 | taker_proxy | NBA/ast/YES/6 | 3 | 1.000 | 0.0872 | [0.06565845492233692, 0.11735091123812348] | [0.06565845492233692, 0.11735091123812348] | 0.0031 |
| F2 | maker_proxy | NBA/ast/YES/6 | 10 | 1.000 | 0.0812 | [0.07332335804318643, 0.09380732746550549] | [0.07325826120733157, 0.09252188496697626] | 0.0031 |
| F2 | maker_proxy | NBA/reb/NO/6 | 49 | 0.939 | 0.0575 | [-0.03836591098919491, 0.12696680344142072] | [-0.01995404221573616, 0.1248546271844772] | 0.1641 |
| F2 | taker_proxy | NBA/reb/NO/6 | 28 | 0.929 | 0.0427 | [-0.08464807384700147, 0.12605687909582422] | [-0.08028655869266035, 0.12813612849147718] | 0.3263 |
| F1 | maker_proxy | NBA/ast/YES/5 | 73 | 0.959 | 0.0690 | [0.012147660776571591, 0.11428652299667122] | [0.007677505875647522, 0.1148568203774039] | 0.0331 |
| F1 | taker_proxy | NBA/ast/YES/5 | 36 | 0.944 | 0.0544 | [-0.04416161593832502, 0.12035234199617609] | [-0.04257828670897778, 0.12101833742234507] | 0.2452 |
| F2 | maker_proxy | NBA/ast/YES/5 | 35 | 0.971 | 0.0837 | [0.012394334508160354, 0.12225390896625125] | [0.014710528542893902, 0.12169398944536995] | 0.0443 |

## Forward check
The zero-refit mask intersection has 7,490 rows, observed hit rate 0.8190921228304406, and mean observed ask 0.8322203159332275. This is a descriptive execution sanity check; it is not refit and is not used to select historical cells.

## Limitations
The supplied NHL and NFL datasets cannot support this exact rung-tier test. Historical book-implied probabilities are proxies, not executable Kalshi asks. The maker result assumes a one-cent price improvement and does not claim fill probability. No database was opened, and no live endpoint, recorder, model, or trading process was touched.

## Conclusion
The registered pass/fail result is **NO EDGE**. The highest-ranked mask-restricted cells are reported above with calibrated OOS hit rates, but none is an EDGE unless the full gate in the JSON is satisfied.
