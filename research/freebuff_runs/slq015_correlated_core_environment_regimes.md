# SLQ-015: Game-environment conditioning for FBQ-190 same-player correlated cores

## Strongest counterargument (lead)
Splitting FBQ-190 cores by game environment mechanically fragments samples into regime bins and creates a garden-of-forking-paths (core x pattern x fold x spread/total/fav-dog/dispersion = 96 tests). Sportsbooks set main lines with spread/total/game-script information, and FBQ-190 co-movement is largely within-player (shared minutes/usage/role) rather than pure game-script; therefore any apparent regime lift is likely sampling variance or a proxy artifact and should not survive date+game clustered CIs in BOTH F1 and F2 plus BH/Holm. NBA spread/total conditioning is especially suspect because `fs_nba_base.parquet` lacks total_line and its `spread_proxy_home` contains a pervasive 2.5 default artifact (spread/fav-dog bins partially mis-measured). NFL dispersion regimes unavailable (no player key in contracts parquet). A low-dispersion signal appears for NBA UUU but is pattern-asymmetric (OOO goes the wrong way), NBA-only, and based on train-fit tertiles with different thresholds across folds — exactly the kind of post-hoc slice the multiplicity gate is meant to block.

## Verdict
- **NO EDGE** (confidence: low-moderate).
- Strict deployable-fix criteria NOT met: no single named regime passed all criteria in both F1 and F2 as the same pre-registered bin. (Train-fit tertile thresholds differ by fold: F1 <=0.0136, F2 <=0.0163.)
- Hypothesis-generating only: NBA pts+reb+tpm UUU low-dispersion tertile shows consistent direction in both folds (F1 dH*=-0.082, date CI [-0.135,-0.045], gid CI [-0.138,-0.046], BH=0.0015, n=1094,n_days=156; F2 dH*=-0.096, date CI [-0.164,-0.033], gid CI [-0.167,-0.023], BH=0.0116, n=409,n_days=128). But OOO same core opposite direction (F1 dH*=+0.039, F2 dH*=+0.117), pts+tpm OO also opposite; NBA-only; dispersion is main-line cross-book no-vig std_p (may proxy liquidity/book-count) not a game-script environment variable; not pre-registered.
- Multiplicity family m=96 (BH/Holm over core x pat x fold x regime; ungated/known bins excluded).

## Data / leakage / limitations
- nba_spread_source: fs_nba_base.parquet spread_proxy_home (pre-game proxy; contains 2.5 default artifact for many early rows -> spread bins noisy; fav/dog sign also noisy). NO total_line available in NBA parquet.
- nfl_spread_total_source: fs_nfl_contracts_features.parquet spread_line/total_line/team_spread/abs_spread/is_favorite (pre-game closing lines).
- dispersion_source: data/odds_hist.db prop_lines read-only; cross-book std of no-vig over prob per (event_id,market,player) latest snapshot per book (per FBQ-197 method).
- nba_disp_match_rate: 0.9125385419920946
- nfl_disp_match_rate: 0.0
- nfl_disp_note: NFL dispersion not joined (no player name in contracts parquet); NFL dispersion regimes unavailable - reported as limitation.
- leakage: all regime thresholds (total tertiles, dispersion tertiles) fit on train fold only; spread/favdog bins are fixed ex-ante definitions.
- walk_forward: F1 train 2023-24->test 2024-25 (NBA) / 2023->2024 (NFL); F2 train 2023-24..2024-25->test 2025-26 (NBA) / 2023+2024->2025 (NFL).
- nov28_29_excluded: True
- proxy_note: Prices are no-vig de-vigged sportsbook over/under decimals from fs_* panels (proxy). No executable Kalshi same-player core quotes; FBQ-190 H* break-even is the decision object. Proxy cannot certify live EDGE.
- Real Kalshi RFQ/ticket fill data exists only from 2026-10-21 onward. This study uses **proxy** sportsbook no-vig prices from fs_* panels and FBQ-190 H* math only; it does NOT certify live executable EDGE.
- F3 (2026-27 YTD) not available (NBA 2023-24..2025-26, NFL 2023..2025 present).
- Bootstrap CIs for 8 NBA disp-low rows were patched after fixing a quadratic-root-selection bug in the fast H* bootstrap; point estimates unchanged. Other regime H* CIs in the full table were produced by the original fast approximation and should be treated as approximate (directional); J CIs unaffected. See notes_on_patch in JSON.

## Headline ungated baselines (this run, proxy)
| sport | core | pat | fold | n | n_days | J_model | H*_taker | H*_maker | ROI_taker@0.75 |
| NFL | rec+recyds | OO | F1 | 2116 | 49 | 1.553 | 0.6792 | 0.6611 | 0.0983 |
| NFL | rec+recyds | OO | F2 | 2355 | 48 | 1.5476 | 0.682 | 0.6636 | 0.0939 |
| NFL | rec+recyds | UU | F1 | 2116 | 49 | 1.6051 | 0.6554 | 0.6388 | 0.1363 |
| NFL | rec+recyds | UU | F2 | 2355 | 48 | 1.6951 | 0.6186 | 0.6039 | 0.2006 |
| NBA | pts+tpm | OO | F1 | 5842 | 160 | 1.4334 | 0.7403 | 0.7186 | 0.0124 |
| NBA | pts+tpm | OO | F2 | 5476 | 159 | 1.4569 | 0.7275 | 0.7065 | 0.0291 |
| NBA | pts+tpm | UU | F1 | 5842 | 160 | 1.5538 | 0.6771 | 0.6599 | 0.1019 |
| NBA | pts+tpm | UU | F2 | 5476 | 159 | 1.5788 | 0.6661 | 0.6493 | 0.119 |
| NBA | pts+reb+tpm | UUU | F1 | 5777 | 160 | 1.79 | 0.6056 | 0.5835 | 0.2372 |
| NBA | pts+reb+tpm | UUU | F2 | 5400 | 159 | 1.8575 | 0.5829 | 0.5615 | 0.2836 |
| NBA | pts+reb+tpm | OOO | F1 | 5777 | 160 | 1.5834 | 0.6863 | 0.667 | 0.0947 |
| NBA | pts+reb+tpm | OOO | F2 | 5400 | 159 | 1.5892 | 0.6834 | 0.6642 | 0.0988 |

## Regime slices (all)
| sport | core | pat | fold | regime | n | n_days | J | H*_taker | dJ | dH*_taker | dH* gid CI | dH* date CI | BH q(dH*) | Holm(dH*) | too_short |
| NFL | rec+recyds | OO | F1 | spread:tight_<=4.5 | 1143 | 38 | 1.4983 | 0.7054 | -0.0547 | 0.0261 | [-0.6624,-0.6621] | [-0.6624,-0.6621] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | spread:mid_4.5-8.5 | 756 | 29 | 1.6447 | 0.6393 | 0.0916 | -0.0399 | [-0.6624,-0.6620] | [-0.6624,-0.6620] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | spread:blowout_>=8.5 | 217 | 15 | 1.5207 | 0.6953 | -0.0323 | 0.0161 | [-0.6630,-0.6623] | [-0.6630,-0.6623] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | side:favorite | 1059 | 49 | 1.5161 | 0.6967 | -0.037 | 0.0175 | [-0.6625,-0.6621] | [-0.6624,-0.6622] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | side:underdog | 1057 | 49 | 1.5901 | 0.6626 | 0.0371 | -0.0167 | [-0.6624,-0.6621] | [-0.6624,-0.6622] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | total:low_<=41.0 | 472 | 20 | 1.6399 | 0.6415 | 0.0868 | -0.0377 | [-0.6625,-0.6621] | [-0.6626,-0.6621] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | total:mid_(41.0,44.5] | 801 | 33 | 1.4899 | 0.7096 | -0.0631 | 0.0304 | [-0.6625,-0.6621] | [-0.6624,-0.6621] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F1 | total:high_>44.5 | 843 | 32 | 1.5646 | 0.6739 | 0.0116 | -0.0053 | [-0.6624,-0.6621] | [-0.6624,-0.6621] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | spread:tight_<=4.5 | 1278 | 37 | 1.6453 | 0.6393 | 0.0976 | -0.0428 | [-0.6653,-0.6650] | [-0.6653,-0.6650] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | spread:mid_4.5-8.5 | 745 | 27 | 1.4904 | 0.7103 | -0.0572 | 0.0283 | [-0.6657,-0.6653] | [-0.6657,-0.6653] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | spread:blowout_>=8.5 | 332 | 13 | 1.299 | 0.8207 | -0.2486 | 0.1387 | [-0.6654,-0.6649] | [-0.6654,-0.6648] | 0.0015 | 0.0959 | True |
| NFL | rec+recyds | OO | F2 | side:favorite | 1172 | 48 | 1.5128 | 0.6986 | -0.0349 | 0.0166 | [-0.6654,-0.6651] | [-0.6654,-0.6651] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | side:underdog | 1183 | 48 | 1.5822 | 0.6663 | 0.0346 | -0.0157 | [-0.6654,-0.6651] | [-0.6654,-0.6651] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | total:low_<=41.5 | 587 | 21 | 1.5616 | 0.6756 | 0.014 | -0.0064 | [-0.6654,-0.6650] | [-0.6654,-0.6651] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | total:mid_(41.5,45.0] | 764 | 27 | 1.5017 | 0.7042 | -0.0459 | 0.0222 | [-0.6655,-0.6651] | [-0.6655,-0.6651] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | OO | F2 | total:high_>45.0 | 1004 | 36 | 1.5742 | 0.6698 | 0.0266 | -0.0122 | [-0.6654,-0.6650] | [-0.6654,-0.6650] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | spread:tight_<=4.5 | 1143 | 38 | 1.6152 | 0.6511 | 0.0101 | -0.0043 | [-0.6383,-0.6380] | [-0.6383,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | spread:mid_4.5-8.5 | 756 | 29 | 1.5723 | 0.6699 | -0.0328 | 0.0145 | [-0.6383,-0.6380] | [-0.6383,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | spread:blowout_>=8.5 | 217 | 15 | 1.6644 | 0.6302 | 0.0594 | -0.0252 | [-0.6380,-0.6375] | [-0.6380,-0.6376] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | side:favorite | 1059 | 49 | 1.6106 | 0.6531 | 0.0055 | -0.0023 | [-0.6383,-0.6380] | [-0.6383,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | side:underdog | 1057 | 49 | 1.5996 | 0.6577 | -0.0055 | 0.0023 | [-0.6382,-0.6380] | [-0.6382,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | total:low_<=41.0 | 472 | 20 | 1.5307 | 0.6888 | -0.0744 | 0.0335 | [-0.6383,-0.6379] | [-0.6383,-0.6378] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | total:mid_(41.0,44.5] | 801 | 33 | 1.6646 | 0.6308 | 0.0595 | -0.0246 | [-0.6383,-0.6380] | [-0.6383,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F1 | total:high_>44.5 | 843 | 32 | 1.5904 | 0.6618 | -0.0147 | 0.0064 | [-0.6383,-0.6380] | [-0.6383,-0.6380] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | spread:tight_<=4.5 | 1278 | 37 | 1.6347 | 0.6428 | -0.0604 | 0.0242 | [-0.6014,-0.6011] | [-0.6014,-0.6011] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | spread:mid_4.5-8.5 | 745 | 27 | 1.7129 | 0.6115 | 0.0178 | -0.0071 | [-0.6011,-0.6007] | [-0.6011,-0.6008] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | spread:blowout_>=8.5 | 332 | 13 | 1.8881 | 0.5529 | 0.193 | -0.0657 | [-0.6015,-0.6010] | [-0.6015,-0.6010] | 0.0015 | 0.0959 | True |
| NFL | rec+recyds | UU | F2 | side:favorite | 1172 | 48 | 1.6954 | 0.6185 | 0.0003 | -0.0001 | [-0.6013,-0.6010] | [-0.6013,-0.6011] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | side:underdog | 1183 | 48 | 1.6949 | 0.6187 | -0.0003 | 0.0001 | [-0.6013,-0.6010] | [-0.6013,-0.6010] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | total:low_<=41.5 | 587 | 21 | 1.7261 | 0.6069 | 0.031 | -0.0116 | [-0.6013,-0.6009] | [-0.6013,-0.6009] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | total:mid_(41.5,45.0] | 764 | 27 | 1.7439 | 0.6004 | 0.0487 | -0.0182 | [-0.6013,-0.6009] | [-0.6013,-0.6009] | 0.0015 | 0.0959 | False |
| NFL | rec+recyds | UU | F2 | total:high_>45.0 | 1004 | 36 | 1.6397 | 0.6406 | -0.0555 | 0.022 | [-0.6014,-0.6010] | [-0.6014,-0.6010] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | spread:tight_<=4.5 | 2059 | 101 | 1.4213 | 0.7469 | -0.0121 | 0.0067 | [-0.7237,-0.7234] | [-0.7237,-0.7234] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | spread:mid_4.5-8.5 | 1356 | 77 | 1.3529 | 0.7872 | -0.0805 | 0.0469 | [-0.7238,-0.7235] | [-0.7238,-0.7235] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | spread:blowout_>=8.5 | 2427 | 114 | 1.4885 | 0.7113 | 0.0551 | -0.029 | [-0.7237,-0.7234] | [-0.7237,-0.7234] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | side:favorite | 2819 | 160 | 1.4464 | 0.7335 | 0.013 | -0.0067 | [-0.7238,-0.7235] | [-0.7238,-0.7235] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | side:underdog | 2993 | 159 | 1.426 | 0.744 | -0.0074 | 0.0037 | [-0.7236,-0.7234] | [-0.7236,-0.7234] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | disp:low_<=0.0136 | 1102 | 156 | 1.3972 | 0.7605 | -0.0362 | 0.0202 | [-0.0502,0.0773] | [-0.0504,0.0752] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | disp:mid_(0.0136,0.0437] | 3535 | 160 | 1.4455 | 0.7339 | 0.0121 | -0.0063 | [-0.7238,-0.7236] | [-0.7238,-0.7236] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F1 | disp:high_>0.0437 | 1068 | 156 | 1.4117 | 0.7517 | -0.0217 | 0.0114 | [-0.7234,-0.7230] | [-0.7234,-0.7230] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | spread:tight_<=4.5 | 2110 | 105 | 1.4216 | 0.7467 | -0.0353 | 0.0191 | [-0.7109,-0.7106] | [-0.7109,-0.7106] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | spread:mid_4.5-8.5 | 1391 | 82 | 1.4896 | 0.7103 | 0.0327 | -0.0173 | [-0.7108,-0.7104] | [-0.7107,-0.7104] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | spread:blowout_>=8.5 | 1975 | 110 | 1.4714 | 0.7202 | 0.0145 | -0.0073 | [-0.7110,-0.7107] | [-0.7110,-0.7107] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | side:favorite | 2698 | 158 | 1.4578 | 0.7272 | 0.0009 | -0.0003 | [-0.7109,-0.7107] | [-0.7109,-0.7107] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | side:underdog | 2778 | 159 | 1.456 | 0.7279 | -0.0009 | 0.0003 | [-0.7108,-0.7106] | [-0.7108,-0.7106] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | disp:low_<=0.0163 | 423 | 129 | 1.4249 | 0.7445 | -0.0319 | 0.0169 | [-0.0758,0.1120] | [-0.0839,0.1146] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | disp:mid_(0.0163,0.0377] | 1181 | 156 | 1.5632 | 0.6767 | 0.1063 | -0.0509 | [-0.7115,-0.7112] | [-0.7115,-0.7111] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | OO | F2 | disp:high_>0.0377 | 3754 | 158 | 1.4212 | 0.7464 | -0.0356 | 0.0189 | [-0.7107,-0.7105] | [-0.7107,-0.7105] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | spread:tight_<=4.5 | 2059 | 101 | 1.5554 | 0.6764 | 0.0016 | -0.0007 | [-0.6591,-0.6588] | [-0.6592,-0.6588] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | spread:mid_4.5-8.5 | 1356 | 77 | 1.562 | 0.6733 | 0.0082 | -0.0038 | [-0.6591,-0.6588] | [-0.6591,-0.6587] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | spread:blowout_>=8.5 | 2427 | 114 | 1.5479 | 0.6798 | -0.0059 | 0.0027 | [-0.6591,-0.6588] | [-0.6591,-0.6588] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | side:favorite | 2819 | 160 | 1.5487 | 0.6792 | -0.0051 | 0.0021 | [-0.6590,-0.6587] | [-0.6590,-0.6587] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | side:underdog | 2993 | 159 | 1.5563 | 0.6761 | 0.0025 | -0.0009 | [-0.6592,-0.6590] | [-0.6592,-0.6589] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | disp:low_<=0.0136 | 1102 | 156 | 1.6651 | 0.6295 | 0.1113 | -0.0475 | [-0.0935,-0.0019] | [-0.0938,-0.0084] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | disp:mid_(0.0136,0.0437] | 3535 | 160 | 1.5061 | 0.6995 | -0.0477 | 0.0224 | [-0.6590,-0.6588] | [-0.6591,-0.6588] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F1 | disp:high_>0.0437 | 1068 | 156 | 1.5564 | 0.6766 | 0.0026 | -0.0005 | [-0.6595,-0.6591] | [-0.6595,-0.6591] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | spread:tight_<=4.5 | 2110 | 105 | 1.6042 | 0.655 | 0.0254 | -0.0111 | [-0.6483,-0.6480] | [-0.6483,-0.6480] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | spread:mid_4.5-8.5 | 1391 | 82 | 1.588 | 0.6623 | 0.0092 | -0.0038 | [-0.6485,-0.6482] | [-0.6485,-0.6482] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | spread:blowout_>=8.5 | 1975 | 110 | 1.5454 | 0.681 | -0.0333 | 0.0149 | [-0.6482,-0.6479] | [-0.6482,-0.6479] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | side:favorite | 2698 | 158 | 1.5958 | 0.6585 | 0.017 | -0.0076 | [-0.6482,-0.6480] | [-0.6482,-0.6480] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | side:underdog | 2778 | 159 | 1.5621 | 0.6737 | -0.0167 | 0.0076 | [-0.6484,-0.6482] | [-0.6484,-0.6482] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | disp:low_<=0.0163 | 423 | 129 | 1.6969 | 0.6175 | 0.1182 | -0.0486 | [-0.1203,0.0227] | [-0.1158,0.0230] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | disp:mid_(0.0163,0.0377] | 1181 | 156 | 1.5659 | 0.6707 | -0.0129 | 0.0046 | [-0.6479,-0.6475] | [-0.6479,-0.6475] | 0.0015 | 0.0959 | False |
| NBA | pts+tpm | UU | F2 | disp:high_>0.0377 | 3754 | 158 | 1.5732 | 0.669 | -0.0055 | 0.0029 | [-0.6485,-0.6483] | [-0.6485,-0.6483] | 0.0015 | 0.0959 | False |
| NBA | pts+reb+tpm | UUU | F1 | spread:tight_<=4.5 | 2038 | 101 | 1.8397 | 0.5888 | 0.0497 | -0.0169 | [-0.0676,0.0096] | [-0.0703,0.0118] | 0.0972 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F1 | spread:mid_4.5-8.5 | 1343 | 77 | 1.887 | 0.5733 | 0.097 | -0.0323 | [-0.0894,-0.0004] | [-0.0896,-0.0018] | 0.0278 | 0.5594 | False |
| NBA | pts+reb+tpm | UUU | F1 | spread:blowout_>=8.5 | 2396 | 114 | 1.6931 | 0.641 | -0.0968 | 0.0353 | [-0.0202,0.0606] | [-0.0237,0.0636] | 0.8264 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F1 | side:favorite | 2782 | 160 | 1.7275 | 0.6278 | -0.0624 | 0.0222 | [-0.0328,0.0464] | [-0.0329,0.0473] | 0.643 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F1 | side:underdog | 2968 | 159 | 1.8443 | 0.5874 | 0.0543 | -0.0183 | [-0.0645,0.0000] | [-0.0675,0.0023] | 0.0473 | 0.9091 | False |
| NBA | pts+reb+tpm | UUU | F1 | disp:low_<=0.0136 | 1094 | 156 | 2.0552 | 0.5237 | 0.2652 | -0.0819 | [-0.1380,-0.0457] | [-0.1354,-0.0452] | 0.0015 | 0.0959 | False |
| NBA | pts+reb+tpm | UUU | F1 | disp:mid_(0.0136,0.0438] | 3523 | 160 | 1.6991 | 0.6392 | -0.0908 | 0.0335 | [-0.0160,0.0546] | [-0.0195,0.0533] | 0.8264 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F1 | disp:high_>0.0438 | 1060 | 156 | 1.7929 | 0.6043 | 0.0029 | -0.0014 | [-0.0724,0.0525] | [-0.0804,0.0539] | 0.3672 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | spread:tight_<=4.5 | 2085 | 105 | 1.8849 | 0.5741 | 0.0274 | -0.0087 | [-0.0630,0.0182] | [-0.0606,0.0184] | 0.154 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | spread:mid_4.5-8.5 | 1376 | 82 | 1.8154 | 0.5967 | -0.0421 | 0.0139 | [-0.0503,0.0532] | [-0.0498,0.0455] | 0.5275 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | spread:blowout_>=8.5 | 1939 | 110 | 1.8578 | 0.5828 | 0.0003 | -0.0001 | [-0.0562,0.0291] | [-0.0548,0.0352] | 0.3067 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | side:favorite | 2662 | 158 | 1.9481 | 0.5547 | 0.0906 | -0.0281 | [-0.0731,-0.0044] | [-0.0749,-0.0088] | 0.0157 | 0.3297 | False |
| NBA | pts+reb+tpm | UUU | F2 | side:underdog | 2738 | 159 | 1.7689 | 0.613 | -0.0887 | 0.0301 | [-0.0227,0.0523] | [-0.0207,0.0579] | 0.8037 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | disp:low_<=0.0163 | 409 | 128 | 2.2038 | 0.4872 | 0.3463 | -0.0957 | [-0.1671,-0.0234] | [-0.1637,-0.0333] | 0.0116 | 0.2478 | False |
| NBA | pts+reb+tpm | UUU | F2 | disp:mid_(0.0163,0.0377] | 1168 | 155 | 1.9344 | 0.5577 | 0.0769 | -0.0252 | [-0.0889,0.0220] | [-0.0868,0.0188] | 0.1023 | 1.0 | False |
| NBA | pts+reb+tpm | UUU | F2 | disp:high_>0.0377 | 3720 | 158 | 1.7926 | 0.605 | -0.0649 | 0.0221 | [-0.0265,0.0381] | [-0.0277,0.0446] | 0.6584 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | spread:tight_<=4.5 | 2038 | 101 | 1.5887 | 0.6839 | 0.0053 | -0.0024 | [-0.0735,0.0442] | [-0.0787,0.0394] | 0.3067 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | spread:mid_4.5-8.5 | 1343 | 77 | 1.4032 | 0.7727 | -0.1802 | 0.0864 | [-0.0106,0.1657] | [-0.0021,0.1527] | 0.968 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | spread:blowout_>=8.5 | 2396 | 114 | 1.6796 | 0.647 | 0.0962 | -0.0392 | [-0.1050,-0.0047] | [-0.1091,0.0008] | 0.037 | 0.7283 | False |
| NBA | pts+reb+tpm | OOO | F1 | side:favorite | 2782 | 160 | 1.635 | 0.6644 | 0.0516 | -0.0219 | [-0.0827,0.0125] | [-0.0854,0.0139] | 0.0933 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | side:underdog | 2968 | 159 | 1.5367 | 0.707 | -0.0467 | 0.0208 | [-0.0443,0.0571] | [-0.0463,0.0548] | 0.5643 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | disp:low_<=0.0136 | 1094 | 156 | 1.4984 | 0.7251 | -0.085 | 0.0389 | [-0.0630,0.1126] | [-0.0523,0.1171] | 0.723 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | disp:mid_(0.0136,0.0438] | 3523 | 160 | 1.6225 | 0.67 | 0.0391 | -0.0162 | [-0.0762,0.0139] | [-0.0716,0.0090] | 0.0786 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F1 | disp:high_>0.0438 | 1060 | 156 | 1.504 | 0.722 | -0.0794 | 0.0358 | [-0.0509,0.1052] | [-0.0551,0.1122] | 0.7097 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | spread:tight_<=4.5 | 2085 | 105 | 1.5334 | 0.708 | -0.0558 | 0.0246 | [-0.0487,0.0687] | [-0.0498,0.0678] | 0.643 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | spread:mid_4.5-8.5 | 1376 | 82 | 1.6296 | 0.6668 | 0.0404 | -0.0166 | [-0.0938,0.0350] | [-0.0931,0.0292] | 0.193 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | spread:blowout_>=8.5 | 1939 | 110 | 1.6208 | 0.6698 | 0.0316 | -0.0136 | [-0.0847,0.0330] | [-0.0830,0.0250] | 0.1906 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | side:favorite | 2662 | 158 | 1.569 | 0.6923 | -0.0202 | 0.0089 | [-0.0588,0.0443] | [-0.0580,0.0529] | 0.4402 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | side:underdog | 2738 | 159 | 1.6087 | 0.6749 | 0.0195 | -0.0085 | [-0.0711,0.0220] | [-0.0718,0.0263] | 0.1868 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | disp:low_<=0.0163 | 409 | 128 | 1.3547 | 0.8004 | -0.2345 | 0.117 | [-0.0309,0.2832] | [-0.0416,0.3063] | 0.9106 | 1.0 | False |
| NBA | pts+reb+tpm | OOO | F2 | disp:mid_(0.0163,0.0377] | 1168 | 155 | 1.7599 | 0.6165 | 0.1707 | -0.0669 | [-0.1478,-0.0096] | [-0.1433,-0.0128] | 0.0268 | 0.5504 | False |
| NBA | pts+reb+tpm | OOO | F2 | disp:high_>0.0377 | 3720 | 158 | 1.546 | 0.7027 | -0.0432 | 0.0193 | [-0.0438,0.0444] | [-0.0426,0.0477] | 0.554 | 1.0 | False |

## Key observations
- Spread/total/fav-dog regimes: no consistent both-fold improvement. Signs flip across folds for most slices (e.g. NFL rec+recyds OO blowout F1 dH*=-0.0624 but F2 +0.0050; NFL rec+recyds UU underdog F1 -0.0183 but F2 +0.0208; NBA pts+reb+tpm UUU blowout F1 -0.0299 but F2 +0.0076).
- NBA low-dispersion tertile (train-fit): only potentially interesting pattern is UUU (both folds negative dH* with CIs excluding 0 after bootstrap fix), but OOO is opposite and pts+tpm OO opposite. This contradicts a simple "low-dispersion => better correlation" story and suggests a UUU-specific selection effect or noise; not deployable.
- NFL dispersion: unavailable (player-key join missing); cannot test.

## Conclusion
No deployable game-environment regime filter. The FBQ-190 ungated same-player cores remain the baseline. The only consistent cross-fold signal (NBA UUU low cross-book dispersion) is pattern-asymmetric, NBA-only, proxy-dependent, and not pre-registered; treat as hypothesis for a future pre-registered NBA-only dispersion x UUU test with fixed threshold and executable Kalshi quotes.