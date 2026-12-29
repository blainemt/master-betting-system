# Runpod GPU Batch 05 - Deep Ensemble, Market-Disagreement & Real-Kalshi Veto Backtest

Generated: 2026-12-27 07:49:35 UTC | mode: FULL | device: cuda | runtime 5891.7 s

Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only], NCAAF, MLB). Research only; safe exported inputs only.

## Hardened promotion gate

PROMOTE only if ALL hold: forward n >= 50 AND forward wins >= 3 AND forward losses >= 3; wf_oos min(game,date)-clustered t >= 2.0; forward min(game,date)-clustered t >= 3.0; Bonferroni p < 0.05; BH q < 0.05; forward Brier delta > 0; not NCAAB; real market asks only.

Candidates evaluated: 65; PROMOTE: 1; SHADOW: 28; REJECT: 36

### Promoted candidates

| candidate | split | n | wins | losses | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | t Brier (game) | t Brier (date) | t min | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL|band 0.95+|ensemble_vs_ask | wf_oos | 111474 | 107187 | 4287 | 0.9615 | 0.9625 | 0.9770 | 0.0005 | 0.0082 | -0.0158 | 13.4766 | 13.3118 | 13.3118 | - | - | PROMOTE |
| ALL|band 0.95+|ensemble_vs_ask | forward | 9190 | 8757 | 433 | 0.9529 | 0.9732 | 0.9787 | 0.0003 | 0.0068 | -0.0264 | 5.0255 | 3.9640 | 3.9640 | 0.0018 | 0.0018 | PROMOTE |

## All candidates

| candidate | split | n | wins | losses | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | t Brier (game) | t Brier (date) | t min | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL|ensemble_vs_ask | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7066 | 0.7196 | 0.0012 | 0.0040 | -0.0233 | 19.4090 | 14.1288 | 14.1288 | - | - | REJECT |
| ALL|ensemble_vs_ask | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7643 | 0.7729 | 0.0001 | 0.0016 | -0.0180 | 1.6747 | 1.4610 | 1.4610 | 1.0000 | 0.1737 | REJECT |
| ALL|ensemble_vs_ask | real_loss_autopsy | 4621 | 3985 | 636 | 0.8624 | 0.8610 | 0.8683 | -0.0001 | -0.0002 | -0.0066 | -2.0943 | -0.4796 | -2.0943 | - | - | REJECT |
| ALL|ensemble_vs_ask | real_real_ticket_export | 7931 | 6738 | 1193 | 0.8496 | 0.8439 | 0.8545 | -0.0003 | -0.0008 | -0.0043 | -1.8714 | -1.8196 | -1.8714 | - | - | REJECT |
| ALL|nn_vs_ask | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7074 | 0.7196 | 0.0008 | 0.0028 | -0.0233 | 11.8243 | 9.5327 | 9.5327 | - | - | REJECT |
| ALL|nn_vs_ask | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7600 | 0.7729 | -0.0002 | -0.0003 | -0.0180 | -1.3247 | -1.3951 | -1.3951 | 1.0000 | 0.9399 | REJECT |
| ALL|nn_vs_ask | real_loss_autopsy | 4621 | 3985 | 636 | 0.8624 | 0.8612 | 0.8683 | -0.0001 | -0.0004 | -0.0066 | -1.8233 | -0.8105 | -1.8233 | - | - | REJECT |
| ALL|nn_vs_ask | real_real_ticket_export | 7931 | 6738 | 1193 | 0.8496 | 0.8442 | 0.8545 | -0.0002 | -0.0005 | -0.0043 | -1.2639 | -1.5898 | -1.5898 | - | - | REJECT |
| ALL|xgb_vs_ask | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7064 | 0.7196 | 0.0011 | 0.0040 | -0.0233 | 18.8544 | 14.1542 | 14.1542 | - | - | REJECT |
| ALL|xgb_vs_ask | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7681 | 0.7729 | 0.0001 | 0.0017 | -0.0180 | 1.0512 | 0.9234 | 0.9234 | 1.0000 | 0.2699 | REJECT |
| ALL|xgb_vs_ask | real_loss_autopsy | 4621 | 3985 | 636 | 0.8624 | 0.8625 | 0.8683 | -0.0002 | -0.0004 | -0.0066 | -2.0065 | -0.6387 | -2.0065 | - | - | REJECT |
| ALL|xgb_vs_ask | real_real_ticket_export | 7931 | 6738 | 1193 | 0.8496 | 0.8445 | 0.8545 | -0.0005 | -0.0014 | -0.0043 | -2.3674 | -2.3817 | -2.3817 | - | - | REJECT |
| ALL|cat_vs_ask | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7059 | 0.7196 | 0.0011 | 0.0038 | -0.0233 | 16.2488 | 12.4941 | 12.4941 | - | - | REJECT |
| ALL|cat_vs_ask | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7649 | 0.7729 | 0.0000 | 0.0018 | -0.0180 | 0.3782 | 0.3458 | 0.3458 | 1.0000 | 0.5015 | REJECT |
| ALL|cat_vs_ask | real_loss_autopsy | 4621 | 3985 | 636 | 0.8624 | 0.8592 | 0.8683 | -0.0002 | -0.0005 | -0.0066 | -2.5786 | -0.6474 | -2.5786 | - | - | REJECT |
| ALL|cat_vs_ask | real_real_ticket_export | 7931 | 6738 | 1193 | 0.8496 | 0.8431 | 0.8545 | -0.0005 | -0.0015 | -0.0043 | -2.6288 | -1.9341 | -2.6288 | - | - | REJECT |
| NBA|YES|ensemble_vs_ask | wf_oos | 282692 | 198645 | 84047 | 0.7027 | 0.7021 | 0.7135 | 0.0011 | 0.0034 | -0.0223 | 11.0938 | 10.6396 | 10.6396 | - | - | REJECT |
| NBA|YES|ensemble_vs_ask | forward | 2580 | 2100 | 480 | 0.8139 | 0.8067 | 0.8181 | 0.0002 | 0.0023 | -0.0041 | 0.7950 | 0.8618 | 0.7950 | 1.0000 | 0.3128 | REJECT |
| NBA|YES|ensemble_vs_ask | real_loss_autopsy | 1289 | 1091 | 198 | 0.8464 | 0.8550 | 0.8647 | -0.0000 | 0.0013 | -0.0204 | -1.8209 | -0.0714 | -1.8209 | - | - | REJECT |
| NBA|YES|ensemble_vs_ask | real_real_ticket_export | 2668 | 2252 | 416 | 0.8441 | 0.8339 | 0.8504 | -0.0005 | -0.0005 | -0.0041 | -1.2025 | -1.3032 | -1.3032 | - | - | REJECT |
| NBA|NO|ensemble_vs_ask | wf_oos | 414893 | 324012 | 90881 | 0.7810 | 0.7809 | 0.7889 | 0.0004 | 0.0032 | -0.0093 | 8.0708 | 7.9086 | 7.9086 | - | - | REJECT |
| NBA|NO|ensemble_vs_ask | forward | 4650 | 3836 | 814 | 0.8249 | 0.8320 | 0.8424 | 0.0002 | 0.0019 | -0.0200 | 0.9435 | 1.0068 | 0.9435 | 1.0000 | 0.2699 | REJECT |
| NBA|NO|ensemble_vs_ask | real_loss_autopsy | 1715 | 1538 | 177 | 0.8968 | 0.8786 | 0.8871 | -0.0001 | -0.0011 | 0.0116 | -0.5497 | -0.6416 | -0.6416 | - | - | REJECT |
| NBA|NO|ensemble_vs_ask | real_real_ticket_export | 2317 | 2054 | 263 | 0.8865 | 0.8708 | 0.8813 | -0.0003 | -0.0015 | 0.0061 | -1.6545 | -1.7145 | -1.7145 | - | - | REJECT |
| NFL|YES|ensemble_vs_ask | wf_oos | 28551 | 13654 | 14897 | 0.4782 | 0.4804 | 0.5245 | 0.0085 | 0.0178 | -0.0882 | 11.2854 | 10.0674 | 10.0674 | - | - | SHADOW |
| NFL|YES|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|YES|ensemble_vs_ask | real_loss_autopsy | 61 | 46 | 15 | 0.7541 | 0.8252 | 0.8285 | 0.0011 | 0.0020 | -0.0928 | 0.5474 | 1.0511 | 0.5474 | - | - | SHADOW |
| NFL|YES|ensemble_vs_ask | real_real_ticket_export | 326 | 236 | 90 | 0.7239 | 0.7534 | 0.7649 | -0.0001 | 0.0002 | -0.0405 | -0.0488 | -0.0389 | -0.0488 | - | - | SHADOW |
| NFL|NO|ensemble_vs_ask | wf_oos | 28551 | 14897 | 13654 | 0.5218 | 0.5120 | 0.5420 | 0.0062 | 0.0132 | -0.0369 | 9.7362 | 9.5081 | 9.5081 | - | - | SHADOW |
| NFL|NO|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|NO|ensemble_vs_ask | real_loss_autopsy | 158 | 141 | 17 | 0.8924 | 0.8744 | 0.8718 | -0.0004 | -0.0011 | 0.0239 | -1.6847 | -5.3620 | -5.3620 | - | - | SHADOW |
| NFL|NO|ensemble_vs_ask | real_real_ticket_export | 540 | 445 | 95 | 0.8241 | 0.8368 | 0.8395 | -0.0004 | -0.0011 | -0.0150 | -1.9855 | -2.1610 | -2.1610 | - | - | SHADOW |
| NHL|YES|ensemble_vs_ask | wf_oos | 8402 | 3867 | 4535 | 0.4602 | 0.4675 | 0.5114 | 0.0024 | 0.0051 | -0.1004 | 3.6274 | 3.6530 | 3.6274 | - | - | REJECT |
| NHL|YES|ensemble_vs_ask | forward | 99 | 70 | 29 | 0.7071 | 0.6791 | 0.6943 | -0.0009 | -0.0022 | 0.0085 | -0.6489 | -0.6427 | -0.6489 | 1.0000 | 0.8589 | REJECT |
| NHL|YES|ensemble_vs_ask | real_loss_autopsy | 46 | 33 | 13 | 0.7174 | 0.6673 | 0.6946 | -0.0023 | -0.0043 | 0.0483 | -0.6158 | -0.8366 | -0.8366 | - | - | REJECT |
| NHL|YES|ensemble_vs_ask | real_real_ticket_export | 116 | 85 | 31 | 0.7328 | 0.7026 | 0.7216 | -0.0017 | -0.0049 | 0.0047 | -1.0109 | -1.0454 | -1.0454 | - | - | REJECT |
| NHL|NO|ensemble_vs_ask | wf_oos | 8402 | 4535 | 3867 | 0.5397 | 0.5348 | 0.5554 | 0.0003 | 0.0009 | -0.0247 | 0.8117 | 0.8117 | 0.8117 | - | - | REJECT |
| NHL|NO|ensemble_vs_ask | forward | 891 | 764 | 127 | 0.8575 | 0.8526 | 0.8544 | -0.0000 | -0.0002 | 0.0026 | -0.4110 | -0.3430 | -0.4110 | 1.0000 | 0.7842 | REJECT |
| NHL|NO|ensemble_vs_ask | real_loss_autopsy | 718 | 614 | 104 | 0.8551 | 0.8547 | 0.8572 | -0.0003 | -0.0006 | -0.0027 | -1.0859 | -1.4556 | -1.4556 | - | - | REJECT |
| NHL|NO|ensemble_vs_ask | real_real_ticket_export | 1224 | 1054 | 170 | 0.8611 | 0.8521 | 0.8557 | 0.0001 | 0.0003 | 0.0061 | 0.5179 | 0.5719 | 0.5179 | - | - | REJECT |
| NCAAB|YES|ensemble_vs_ask | wf_oos | 34143 | 19416 | 14727 | 0.5687 | 0.5681 | 0.5921 | 0.0007 | 0.0015 | -0.0422 | 4.7261 | 4.4307 | 4.4307 | - | - | SHADOW |
| NCAAB|YES|ensemble_vs_ask | forward | 20075 | 14356 | 5719 | 0.7151 | 0.7257 | 0.7358 | 0.0003 | 0.0022 | -0.0287 | 1.4714 | 1.2239 | 1.2239 | 1.0000 | 0.2315 | SHADOW |
| NCAAB|YES|ensemble_vs_ask | real_loss_autopsy | 319 | 253 | 66 | 0.7931 | 0.8290 | 0.8318 | -0.0004 | -0.0012 | -0.0423 | -0.7710 | -0.4476 | -0.7710 | - | - | SHADOW |
| NCAAB|YES|ensemble_vs_ask | real_real_ticket_export | 346 | 276 | 70 | 0.7977 | 0.8308 | 0.8335 | -0.0002 | -0.0009 | -0.0404 | -0.3551 | -0.3919 | -0.3919 | - | - | SHADOW |
| NCAAB|NO|ensemble_vs_ask | wf_oos | 34143 | 14727 | 19416 | 0.4313 | 0.4310 | 0.4592 | 0.0010 | 0.0027 | -0.0972 | 5.9846 | 6.0407 | 5.9846 | - | - | SHADOW |
| NCAAB|NO|ensemble_vs_ask | forward | 30976 | 23877 | 7099 | 0.7708 | 0.7734 | 0.7806 | 0.0000 | 0.0012 | -0.0126 | 0.0199 | 0.0186 | 0.0186 | 1.0000 | 0.6192 | SHADOW |
| NCAAB|NO|ensemble_vs_ask | real_loss_autopsy | 315 | 269 | 46 | 0.8540 | 0.8644 | 0.8747 | 0.0004 | 0.0009 | -0.0295 | 0.3379 | 0.4240 | 0.3379 | - | - | SHADOW |
| NCAAB|NO|ensemble_vs_ask | real_real_ticket_export | 330 | 283 | 47 | 0.8576 | 0.8692 | 0.8760 | 0.0000 | -0.0003 | -0.0266 | 0.0587 | 0.0388 | 0.0388 | - | - | SHADOW |
| NCAAF|YES|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|ensemble_vs_ask | real_real_ticket_export | 45 | 38 | 7 | 0.8444 | 0.8418 | 0.8478 | -0.0001 | -0.0003 | 0.0085 | -0.0819 | -0.0785 | -0.0819 | - | - | SHADOW |
| NCAAF|NO|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|ensemble_vs_ask | real_real_ticket_export | 19 | 15 | 4 | 0.7895 | 0.8741 | 0.8753 | 0.0002 | 0.0014 | -0.0961 | 0.4818 | 0.7617 | 0.4818 | - | - | SHADOW |
| MLB|YES|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|ensemble_vs_ask | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|ensemble_vs_ask | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| ALL|band 0.70-0.75|ensemble_vs_ask | wf_oos | 61554 | 44735 | 16819 | 0.7268 | 0.7246 | 0.7250 | 0.0007 | 0.0017 | 0.0024 | 6.5635 | 6.7027 | 6.5635 | - | - | REJECT |
| ALL|band 0.70-0.75|ensemble_vs_ask | forward | 4049 | 2901 | 1148 | 0.7165 | 0.7136 | 0.7251 | -0.0000 | -0.0000 | -0.0117 | -0.0819 | -0.0875 | -0.0875 | 1.0000 | 0.6537 | REJECT |
| ALL|band 0.70-0.75|ensemble_vs_ask | real_loss_autopsy | 173 | 117 | 56 | 0.6763 | 0.7195 | 0.7205 | -0.0009 | -0.0024 | -0.0606 | -2.0709 | -1.1364 | -2.0709 | - | - | REJECT |
| ALL|band 0.70-0.75|ensemble_vs_ask | real_real_ticket_export | 348 | 245 | 103 | 0.7040 | 0.7104 | 0.7214 | -0.0009 | -0.0023 | -0.0234 | -0.8118 | -0.9269 | -0.9269 | - | - | REJECT |
| ALL|band 0.75-0.80|ensemble_vs_ask | wf_oos | 63982 | 49910 | 14072 | 0.7801 | 0.7768 | 0.7752 | 0.0007 | 0.0020 | 0.0064 | 7.8289 | 7.8114 | 7.8114 | - | - | REJECT |
| ALL|band 0.75-0.80|ensemble_vs_ask | forward | 4942 | 3754 | 1188 | 0.7596 | 0.7595 | 0.7695 | 0.0003 | 0.0007 | -0.0129 | 1.2465 | 1.1573 | 1.1573 | 1.0000 | 0.2364 | REJECT |
| ALL|band 0.75-0.80|ensemble_vs_ask | real_loss_autopsy | 248 | 188 | 60 | 0.7581 | 0.7684 | 0.7717 | -0.0009 | -0.0024 | -0.0190 | -2.9800 | -0.9455 | -2.9800 | - | - | REJECT |
| ALL|band 0.75-0.80|ensemble_vs_ask | real_real_ticket_export | 611 | 463 | 148 | 0.7578 | 0.7632 | 0.7719 | -0.0008 | -0.0023 | -0.0185 | -1.5981 | -1.6492 | -1.6492 | - | - | REJECT |
| ALL|band 0.80-0.85|ensemble_vs_ask | wf_oos | 66678 | 54969 | 11709 | 0.8244 | 0.8210 | 0.8249 | 0.0008 | 0.0027 | -0.0005 | 8.5121 | 8.0683 | 8.0683 | - | - | REJECT |
| ALL|band 0.80-0.85|ensemble_vs_ask | forward | 5083 | 4053 | 1030 | 0.7974 | 0.8106 | 0.8208 | 0.0002 | 0.0008 | -0.0287 | 1.1347 | 0.9580 | 0.9580 | 1.0000 | 0.2699 | REJECT |
| ALL|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 562 | 453 | 109 | 0.8061 | 0.8188 | 0.8236 | 0.0002 | 0.0006 | -0.0216 | 0.2107 | 0.4731 | 0.2107 | - | - | REJECT |
| ALL|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 1241 | 992 | 249 | 0.7994 | 0.8136 | 0.8219 | 0.0002 | 0.0006 | -0.0277 | 0.4767 | 0.4540 | 0.4540 | - | - | REJECT |
| ALL|band 0.85-0.90|ensemble_vs_ask | wf_oos | 66478 | 57847 | 8631 | 0.8702 | 0.8672 | 0.8748 | 0.0006 | 0.0031 | -0.0053 | 9.5300 | 9.5858 | 9.5300 | - | - | REJECT |
| ALL|band 0.85-0.90|ensemble_vs_ask | forward | 8388 | 7236 | 1152 | 0.8627 | 0.8647 | 0.8760 | 0.0003 | 0.0011 | -0.0153 | 1.9119 | 1.9841 | 1.9119 | 1.0000 | 0.1659 | REJECT |
| ALL|band 0.85-0.90|ensemble_vs_ask | real_loss_autopsy | 1395 | 1226 | 169 | 0.8789 | 0.8665 | 0.8725 | -0.0001 | -0.0007 | 0.0072 | -1.0995 | -0.6355 | -1.0995 | - | - | REJECT |
| ALL|band 0.85-0.90|ensemble_vs_ask | real_real_ticket_export | 2096 | 1836 | 260 | 0.8760 | 0.8626 | 0.8719 | -0.0003 | -0.0014 | 0.0045 | -1.4381 | -1.2177 | -1.4381 | - | - | REJECT |
| ALL|band 0.90-0.95|ensemble_vs_ask | wf_oos | 72082 | 65732 | 6350 | 0.9119 | 0.9115 | 0.9257 | 0.0008 | 0.0052 | -0.0149 | 11.5424 | 11.6398 | 11.5424 | - | - | REJECT |
| ALL|band 0.90-0.95|ensemble_vs_ask | forward | 8775 | 8015 | 760 | 0.9134 | 0.9190 | 0.9306 | 0.0003 | 0.0023 | -0.0184 | 2.6598 | 2.4682 | 2.4682 | 0.2988 | 0.1494 | REJECT |
| ALL|band 0.90-0.95|ensemble_vs_ask | real_loss_autopsy | 1712 | 1554 | 158 | 0.9077 | 0.9099 | 0.9203 | 0.0002 | 0.0010 | -0.0135 | -0.3537 | 0.6956 | -0.3537 | - | - | REJECT |
| ALL|band 0.90-0.95|ensemble_vs_ask | real_real_ticket_export | 2463 | 2247 | 216 | 0.9123 | 0.9087 | 0.9203 | 0.0000 | 0.0001 | -0.0086 | 0.0093 | 0.0077 | 0.0077 | - | - | REJECT |
| ALL|band 0.95+|ensemble_vs_ask | wf_oos | 111474 | 107187 | 4287 | 0.9615 | 0.9625 | 0.9770 | 0.0005 | 0.0082 | -0.0158 | 13.4766 | 13.3118 | 13.3118 | - | - | PROMOTE |
| ALL|band 0.95+|ensemble_vs_ask | forward | 9190 | 8757 | 433 | 0.9529 | 0.9732 | 0.9787 | 0.0003 | 0.0068 | -0.0264 | 5.0255 | 3.9640 | 3.9640 | 0.0018 | 0.0018 | PROMOTE |
| ALL|band 0.95+|ensemble_vs_ask | real_loss_autopsy | 321 | 310 | 11 | 0.9657 | 0.9567 | 0.9657 | 0.0000 | -0.0010 | -0.0000 | 0.1447 | 0.1903 | 0.1447 | - | - | PROMOTE |
| ALL|band 0.95+|ensemble_vs_ask | real_real_ticket_export | 669 | 645 | 24 | 0.9641 | 0.9511 | 0.9644 | -0.0003 | 0.0001 | -0.0001 | -1.0360 | -1.2958 | -1.2958 | - | - | PROMOTE |
| NBA|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 28009 | 23278 | 4731 | 0.8311 | 0.8251 | 0.8246 | 0.0011 | 0.0040 | 0.0079 | 6.5170 | 6.5467 | 6.5170 | - | - | REJECT |
| NBA|YES|band 0.80-0.85|ensemble_vs_ask | forward | 471 | 373 | 98 | 0.7919 | 0.8071 | 0.8207 | 0.0008 | 0.0025 | -0.0349 | 1.2984 | 1.0116 | 1.0116 | 1.0000 | 0.2638 | REJECT |
| NBA|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 197 | 163 | 34 | 0.8274 | 0.8164 | 0.8247 | 0.0001 | 0.0004 | 0.0032 | -0.2301 | 0.2295 | -0.2301 | - | - | REJECT |
| NBA|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 451 | 366 | 85 | 0.8115 | 0.8075 | 0.8227 | 0.0003 | 0.0008 | -0.0135 | 0.2864 | 0.2732 | 0.2732 | - | - | REJECT |
| NBA|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 36935 | 30352 | 6583 | 0.8218 | 0.8200 | 0.8253 | 0.0004 | 0.0013 | -0.0042 | 4.6656 | 4.4350 | 4.4350 | - | - | REJECT |
| NBA|NO|band 0.80-0.85|ensemble_vs_ask | forward | 657 | 506 | 151 | 0.7702 | 0.8124 | 0.8206 | 0.0005 | 0.0016 | -0.0625 | 1.4316 | 1.9945 | 1.4316 | 1.0000 | 0.1737 | REJECT |
| NBA|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 167 | 132 | 35 | 0.7904 | 0.8205 | 0.8241 | 0.0010 | 0.0035 | -0.0405 | 1.3215 | 1.1365 | 1.1365 | - | - | REJECT |
| NBA|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 309 | 247 | 62 | 0.7994 | 0.8154 | 0.8224 | -0.0001 | -0.0003 | -0.0280 | -0.2514 | -0.2753 | -0.2753 | - | - | REJECT |
| NFL|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 191 | 139 | 52 | 0.7278 | 0.7535 | 0.8155 | 0.0078 | 0.0225 | -0.1080 | 1.7321 | 1.7822 | 1.7321 | - | - | SHADOW |
| NFL|YES|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 5 | 3 | 2 | 0.6000 | 0.8259 | 0.8300 | 0.0001 | 0.0009 | -0.2712 | - | 0.0424 | - | - | - | SHADOW |
| NFL|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 56 | 39 | 17 | 0.6964 | 0.8056 | 0.8182 | 0.0014 | 0.0044 | -0.1497 | 0.6638 | 0.8198 | 0.6638 | - | - | SHADOW |
| NFL|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 541 | 382 | 159 | 0.7061 | 0.7328 | 0.8167 | 0.0129 | 0.0382 | -0.1356 | 2.8674 | 3.1566 | 2.8674 | - | - | SHADOW |
| NFL|NO|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 6 | 4 | 2 | 0.6667 | 0.8291 | 0.8217 | -0.0030 | -0.0108 | -0.1867 | - | - | - | - | - | SHADOW |
| NFL|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 117 | 93 | 24 | 0.7949 | 0.8205 | 0.8212 | 0.0001 | 0.0002 | -0.0318 | 0.0762 | 0.0543 | 0.0543 | - | - | SHADOW |
| NHL|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 6 | 5 | 1 | 0.8333 | 0.7480 | 0.8238 | -0.0128 | -0.0300 | 0.0163 | -0.5504 | -0.5504 | -0.5504 | - | - | REJECT |
| NHL|YES|band 0.80-0.85|ensemble_vs_ask | forward | 5 | 4 | 1 | 0.8000 | 0.8040 | 0.8160 | 0.0004 | 0.0010 | -0.0211 | 0.0809 | 0.0893 | 0.0809 | 1.0000 | 0.6054 | REJECT |
| NHL|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 7 | 6 | 1 | 0.8571 | 0.8203 | 0.8271 | 0.0006 | 0.0021 | 0.0369 | 0.1964 | 0.3391 | 0.1964 | - | - | REJECT |
| NHL|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 13 | 11 | 2 | 0.8461 | 0.8078 | 0.8238 | -0.0022 | -0.0073 | 0.0264 | -0.7189 | -0.8668 | -0.8668 | - | - | REJECT |
| NHL|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 72 | 57 | 15 | 0.7917 | 0.7979 | 0.8238 | 0.0017 | 0.0062 | -0.0383 | 0.4399 | 0.4398 | 0.4398 | - | - | REJECT |
| NHL|NO|band 0.80-0.85|ensemble_vs_ask | forward | 173 | 143 | 30 | 0.8266 | 0.8219 | 0.8214 | -0.0002 | -0.0007 | 0.0048 | -0.8263 | -0.6621 | -0.8263 | 1.0000 | 0.8752 | REJECT |
| NHL|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 112 | 95 | 17 | 0.8482 | 0.8218 | 0.8228 | -0.0004 | -0.0013 | 0.0302 | -0.9214 | -0.8743 | -0.9214 | - | - | REJECT |
| NHL|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 223 | 183 | 40 | 0.8206 | 0.8210 | 0.8213 | 0.0007 | 0.0022 | -0.0015 | 1.1238 | 0.7176 | 0.7176 | - | - | REJECT |
| NCAAB|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 918 | 751 | 167 | 0.8181 | 0.7997 | 0.8221 | -0.0013 | -0.0041 | -0.0052 | -1.7537 | -1.5906 | -1.7537 | - | - | SHADOW |
| NCAAB|YES|band 0.80-0.85|ensemble_vs_ask | forward | 1441 | 1135 | 306 | 0.7876 | 0.8059 | 0.8204 | 0.0001 | 0.0005 | -0.0398 | 0.1452 | 0.1141 | 0.1141 | 1.0000 | 0.6054 | SHADOW |
| NCAAB|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 40 | 28 | 12 | 0.7000 | 0.8178 | 0.8180 | -0.0015 | -0.0056 | -0.1451 | -0.6852 | -0.5110 | -0.6852 | - | - | SHADOW |
| NCAAB|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 40 | 28 | 12 | 0.7000 | 0.8169 | 0.8184 | -0.0011 | -0.0040 | -0.1456 | -0.6955 | -0.5170 | -0.6955 | - | - | SHADOW |
| NCAAB|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 6 | 5 | 1 | 0.8333 | 0.7641 | 0.8186 | -0.0020 | -0.0059 | 0.0191 | -0.1007 | -0.1300 | -0.1300 | - | - | SHADOW |
| NCAAB|NO|band 0.80-0.85|ensemble_vs_ask | forward | 2336 | 1892 | 444 | 0.8099 | 0.8128 | 0.8211 | 0.0001 | 0.0005 | -0.0137 | 0.7396 | 0.7242 | 0.7242 | 1.0000 | 0.3328 | SHADOW |
| NCAAB|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 28 | 22 | 6 | 0.7857 | 0.8124 | 0.8236 | 0.0008 | 0.0015 | -0.0494 | 0.1791 | 0.5321 | 0.1791 | - | - | SHADOW |
| NCAAB|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 28 | 22 | 6 | 0.7857 | 0.8192 | 0.8234 | -0.0003 | -0.0016 | -0.0492 | -0.3192 | -0.3292 | -0.3292 | - | - | SHADOW |
| NCAAF|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 4 | 3 | 1 | 0.7500 | 0.8178 | 0.8150 | -0.0005 | -0.0013 | -0.0851 | -0.3160 | - | - | - | - | SHADOW |
| MLB|YES|band 0.80-0.85|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|YES|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|band 0.80-0.85|ensemble_vs_ask | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|band 0.80-0.85|ensemble_vs_ask | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|band 0.80-0.85|ensemble_vs_ask | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|NO|band 0.80-0.85|ensemble_vs_ask | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|uncertainty_veto_drop_top10pct | wf_oos | 771991 | 553197 | 218794 | 0.7166 | 0.7165 | 0.7286 | 0.0008 | 0.0033 | -0.0225 | 21.7939 | 21.7894 | 21.7894 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top10pct | forward | 55808 | 42649 | 13159 | 0.7642 | 0.7704 | 0.7783 | 0.0001 | 0.0017 | -0.0186 | 1.8447 | 1.5984 | 1.5984 | 1.0000 | 0.1737 | REJECT |
| FILTER|uncertainty_veto_drop_top10pct | real_loss_autopsy | 4567 | 3943 | 624 | 0.8634 | 0.8618 | 0.8689 | -0.0001 | -0.0002 | -0.0061 | -2.0524 | -0.5321 | -2.0524 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top10pct | real_real_ticket_export | 7559 | 6446 | 1113 | 0.8528 | 0.8474 | 0.8563 | -0.0003 | -0.0010 | -0.0029 | -2.6213 | -1.9376 | -2.6213 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top10pct | wf_oos | 660478 | 497749 | 162729 | 0.7536 | 0.7533 | 0.7625 | 0.0007 | 0.0033 | -0.0143 | 17.8420 | 18.5252 | 17.8420 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top10pct | forward | 7132 | 5865 | 1267 | 0.8224 | 0.8241 | 0.8346 | 0.0001 | 0.0018 | -0.0138 | 1.1652 | 1.0428 | 1.0428 | 1.0000 | 0.2638 | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top10pct | real_loss_autopsy | 2978 | 2608 | 370 | 0.8758 | 0.8691 | 0.8779 | -0.0001 | 0.0000 | -0.0018 | -1.6277 | -0.2448 | -1.6277 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top10pct | real_real_ticket_export | 4709 | 4081 | 628 | 0.8666 | 0.8542 | 0.8657 | -0.0005 | -0.0015 | 0.0030 | -2.7940 | -2.4667 | -2.7940 | - | - | REJECT |
| FILTER|NFL|uncertainty_veto_drop_top10pct | wf_oos | 37805 | 18679 | 19126 | 0.4941 | 0.4944 | 0.5295 | 0.0024 | 0.0050 | -0.0669 | 9.2506 | 8.8862 | 8.8862 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top10pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top10pct | real_loss_autopsy | 213 | 183 | 30 | 0.8591 | 0.8654 | 0.8648 | 0.0001 | -0.0002 | -0.0087 | -0.9221 | 0.4668 | -0.9221 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top10pct | real_real_ticket_export | 794 | 632 | 162 | 0.7960 | 0.8165 | 0.8220 | 0.0002 | 0.0007 | -0.0278 | 0.6107 | 0.4992 | 0.4992 | - | - | SHADOW |
| FILTER|NHL|uncertainty_veto_drop_top10pct | wf_oos | 15057 | 7492 | 7565 | 0.4976 | 0.5002 | 0.5313 | 0.0014 | 0.0031 | -0.0636 | 5.9833 | 6.0095 | 5.9833 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top10pct | forward | 990 | 834 | 156 | 0.8424 | 0.8353 | 0.8384 | -0.0001 | -0.0004 | 0.0032 | -0.7705 | -0.7058 | -0.7705 | 1.0000 | 0.8752 | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top10pct | real_loss_autopsy | 759 | 644 | 115 | 0.8485 | 0.8450 | 0.8491 | -0.0002 | -0.0005 | 0.0003 | -0.8173 | -0.9253 | -0.9253 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top10pct | real_real_ticket_export | 1318 | 1123 | 195 | 0.8520 | 0.8406 | 0.8447 | -0.0002 | -0.0004 | 0.0080 | -1.0054 | -0.9730 | -1.0054 | - | - | REJECT |
| FILTER|NCAAB|uncertainty_veto_drop_top10pct | wf_oos | 58651 | 29277 | 29374 | 0.4992 | 0.5005 | 0.5258 | 0.0008 | 0.0019 | -0.0750 | 12.3916 | 11.6520 | 11.6520 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top10pct | forward | 47686 | 35950 | 11736 | 0.7539 | 0.7610 | 0.7687 | 0.0001 | 0.0017 | -0.0198 | 1.6570 | 1.4564 | 1.4564 | 1.0000 | 0.1737 | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top10pct | real_loss_autopsy | 617 | 508 | 109 | 0.8233 | 0.8461 | 0.8515 | -0.0002 | -0.0010 | -0.0341 | -0.8799 | -0.4802 | -0.8799 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top10pct | real_real_ticket_export | 674 | 557 | 117 | 0.8264 | 0.8496 | 0.8542 | -0.0001 | -0.0005 | -0.0342 | -0.1579 | -0.1537 | -0.1579 | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top10pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top10pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top10pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top10pct | real_real_ticket_export | 64 | 53 | 11 | 0.8281 | 0.8514 | 0.8559 | -0.0000 | 0.0002 | -0.0226 | -0.0003 | -0.0003 | -0.0003 | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top10pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top10pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top10pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top10pct | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|uncertainty_veto_drop_top20pct | wf_oos | 707278 | 511861 | 195417 | 0.7237 | 0.7237 | 0.7358 | 0.0008 | 0.0032 | -0.0227 | 21.7366 | 22.1554 | 21.7366 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top20pct | forward | 45520 | 35975 | 9545 | 0.7903 | 0.7997 | 0.8058 | 0.0001 | 0.0019 | -0.0208 | 2.2009 | 1.9692 | 1.9692 | 1.0000 | 0.1659 | REJECT |
| FILTER|uncertainty_veto_drop_top20pct | real_loss_autopsy | 4465 | 3861 | 604 | 0.8647 | 0.8633 | 0.8700 | -0.0002 | -0.0005 | -0.0061 | -2.4387 | -0.9119 | -2.4387 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top20pct | real_real_ticket_export | 7221 | 6165 | 1056 | 0.8538 | 0.8503 | 0.8585 | -0.0002 | -0.0004 | -0.0044 | -1.8422 | -1.3904 | -1.8422 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top20pct | wf_oos | 614281 | 465741 | 148540 | 0.7582 | 0.7578 | 0.7673 | 0.0007 | 0.0032 | -0.0147 | 18.1608 | 18.8857 | 18.1608 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top20pct | forward | 6545 | 5407 | 1138 | 0.8261 | 0.8293 | 0.8390 | 0.0001 | 0.0019 | -0.0143 | 1.2473 | 1.1577 | 1.1577 | 1.0000 | 0.2364 | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top20pct | real_loss_autopsy | 2920 | 2559 | 361 | 0.8764 | 0.8702 | 0.8786 | -0.0001 | -0.0001 | -0.0023 | -1.3821 | -0.3744 | -1.3821 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top20pct | real_real_ticket_export | 4504 | 3899 | 605 | 0.8657 | 0.8556 | 0.8662 | -0.0004 | -0.0007 | 0.0015 | -2.0119 | -1.8244 | -2.0119 | - | - | REJECT |
| FILTER|NFL|uncertainty_veto_drop_top20pct | wf_oos | 30349 | 14851 | 15498 | 0.4893 | 0.4917 | 0.5278 | 0.0023 | 0.0047 | -0.0731 | 8.1345 | 8.4328 | 8.1345 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top20pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top20pct | real_loss_autopsy | 193 | 169 | 24 | 0.8757 | 0.8796 | 0.8793 | -0.0001 | -0.0006 | -0.0061 | -0.9221 | -0.6597 | -0.9221 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top20pct | real_real_ticket_export | 689 | 557 | 132 | 0.8084 | 0.8297 | 0.8348 | 0.0002 | 0.0008 | -0.0285 | 0.7339 | 0.6259 | 0.6259 | - | - | SHADOW |
| FILTER|NHL|uncertainty_veto_drop_top20pct | wf_oos | 13906 | 6886 | 7020 | 0.4952 | 0.4999 | 0.5305 | 0.0016 | 0.0034 | -0.0674 | 6.7470 | 6.7913 | 6.7470 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top20pct | forward | 974 | 825 | 149 | 0.8470 | 0.8398 | 0.8427 | -0.0001 | -0.0004 | 0.0028 | -0.9620 | -0.8063 | -0.9620 | 1.0000 | 0.8827 | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top20pct | real_loss_autopsy | 751 | 638 | 113 | 0.8495 | 0.8460 | 0.8498 | -0.0004 | -0.0009 | 0.0008 | -1.5156 | -1.5800 | -1.5800 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top20pct | real_real_ticket_export | 1306 | 1114 | 192 | 0.8530 | 0.8423 | 0.8462 | -0.0001 | -0.0005 | 0.0065 | -0.8578 | -0.8190 | -0.8578 | - | - | REJECT |
| FILTER|NCAAB|uncertainty_veto_drop_top20pct | wf_oos | 48742 | 24383 | 24359 | 0.5002 | 0.5019 | 0.5274 | 0.0008 | 0.0020 | -0.0797 | 10.7539 | 10.6046 | 10.6046 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top20pct | forward | 38001 | 29743 | 8258 | 0.7827 | 0.7936 | 0.7991 | 0.0001 | 0.0019 | -0.0225 | 1.9748 | 1.8754 | 1.8754 | 1.0000 | 0.1659 | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top20pct | real_loss_autopsy | 601 | 495 | 106 | 0.8236 | 0.8459 | 0.8505 | -0.0004 | -0.0017 | -0.0329 | -1.5965 | -1.0580 | -1.5965 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top20pct | real_real_ticket_export | 658 | 542 | 116 | 0.8237 | 0.8511 | 0.8554 | 0.0000 | -0.0000 | -0.0397 | 0.0470 | 0.0426 | 0.0426 | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top20pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top20pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top20pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top20pct | real_real_ticket_export | 64 | 53 | 11 | 0.8281 | 0.8514 | 0.8559 | -0.0000 | 0.0002 | -0.0226 | -0.0003 | -0.0003 | -0.0003 | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top20pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top20pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top20pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top20pct | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|uncertainty_veto_drop_top30pct | wf_oos | 638027 | 466341 | 171686 | 0.7309 | 0.7310 | 0.7432 | 0.0007 | 0.0032 | -0.0229 | 20.9203 | 21.0652 | 20.9203 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top30pct | forward | 36991 | 30195 | 6796 | 0.8163 | 0.8270 | 0.8319 | 0.0001 | 0.0019 | -0.0205 | 2.0225 | 1.7369 | 1.7369 | 1.0000 | 0.1659 | REJECT |
| FILTER|uncertainty_veto_drop_top30pct | real_loss_autopsy | 4331 | 3755 | 576 | 0.8670 | 0.8653 | 0.8716 | -0.0002 | -0.0006 | -0.0055 | -2.6836 | -1.1055 | -2.6836 | - | - | REJECT |
| FILTER|uncertainty_veto_drop_top30pct | real_real_ticket_export | 6830 | 5854 | 976 | 0.8571 | 0.8543 | 0.8621 | -0.0002 | -0.0003 | -0.0050 | -1.5758 | -1.1348 | -1.5758 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top30pct | wf_oos | 560640 | 427834 | 132806 | 0.7631 | 0.7630 | 0.7727 | 0.0006 | 0.0032 | -0.0155 | 18.3791 | 18.6168 | 18.3791 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top30pct | forward | 5677 | 4712 | 965 | 0.8300 | 0.8345 | 0.8429 | 0.0001 | 0.0016 | -0.0145 | 1.0326 | 1.0353 | 1.0326 | 1.0000 | 0.2638 | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top30pct | real_loss_autopsy | 2827 | 2486 | 341 | 0.8794 | 0.8725 | 0.8805 | -0.0001 | -0.0004 | -0.0011 | -1.6719 | -0.5876 | -1.6719 | - | - | REJECT |
| FILTER|NBA|uncertainty_veto_drop_top30pct | real_real_ticket_export | 4278 | 3709 | 569 | 0.8670 | 0.8588 | 0.8687 | -0.0003 | -0.0003 | 0.0001 | -1.6156 | -1.3840 | -1.6156 | - | - | REJECT |
| FILTER|NFL|uncertainty_veto_drop_top30pct | wf_oos | 24098 | 11843 | 12255 | 0.4914 | 0.4891 | 0.5261 | 0.0019 | 0.0040 | -0.0661 | 5.5818 | 5.7218 | 5.5818 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top30pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top30pct | real_loss_autopsy | 184 | 162 | 22 | 0.8804 | 0.8843 | 0.8841 | -0.0001 | -0.0008 | -0.0059 | -1.1351 | -2.0408 | -2.0408 | - | - | SHADOW |
| FILTER|NFL|uncertainty_veto_drop_top30pct | real_real_ticket_export | 573 | 470 | 103 | 0.8202 | 0.8406 | 0.8454 | 0.0003 | 0.0004 | -0.0299 | 0.9974 | 1.0303 | 0.9974 | - | - | SHADOW |
| FILTER|NHL|uncertainty_veto_drop_top30pct | wf_oos | 12476 | 6155 | 6321 | 0.4934 | 0.4986 | 0.5287 | 0.0015 | 0.0033 | -0.0687 | 6.2614 | 6.2758 | 6.2614 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top30pct | forward | 952 | 811 | 141 | 0.8519 | 0.8450 | 0.8475 | -0.0001 | -0.0004 | 0.0029 | -1.0053 | -0.8025 | -1.0053 | 1.0000 | 0.8827 | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top30pct | real_loss_autopsy | 741 | 630 | 111 | 0.8502 | 0.8479 | 0.8514 | -0.0002 | -0.0003 | -0.0009 | -0.8632 | -0.9316 | -0.9316 | - | - | REJECT |
| FILTER|NHL|uncertainty_veto_drop_top30pct | real_real_ticket_export | 1278 | 1096 | 182 | 0.8576 | 0.8466 | 0.8501 | -0.0002 | -0.0005 | 0.0073 | -1.1380 | -1.0196 | -1.1380 | - | - | REJECT |
| FILTER|NCAAB|uncertainty_veto_drop_top30pct | wf_oos | 40813 | 20509 | 20304 | 0.5025 | 0.5056 | 0.5309 | 0.0008 | 0.0021 | -0.0852 | 9.0682 | 9.0470 | 9.0470 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top30pct | forward | 30362 | 24672 | 5690 | 0.8126 | 0.8250 | 0.8294 | 0.0001 | 0.0020 | -0.0224 | 1.8588 | 1.7814 | 1.7814 | 1.0000 | 0.1659 | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top30pct | real_loss_autopsy | 579 | 477 | 102 | 0.8238 | 0.8463 | 0.8503 | -0.0006 | -0.0019 | -0.0329 | -2.0775 | -1.2352 | -2.0775 | - | - | SHADOW |
| FILTER|NCAAB|uncertainty_veto_drop_top30pct | real_real_ticket_export | 637 | 526 | 111 | 0.8257 | 0.8528 | 0.8570 | -0.0001 | -0.0003 | -0.0393 | -0.1634 | -0.1267 | -0.1634 | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top30pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top30pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top30pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|NCAAF|uncertainty_veto_drop_top30pct | real_real_ticket_export | 64 | 53 | 11 | 0.8281 | 0.8514 | 0.8559 | -0.0000 | 0.0002 | -0.0226 | -0.0003 | -0.0003 | -0.0003 | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top30pct | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top30pct | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top30pct | real_loss_autopsy | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|MLB|uncertainty_veto_drop_top30pct | real_real_ticket_export | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| FILTER|sport_side_band_floor_gap>=-0.01 | wf_oos | 366001 | 262017 | 103984 | 0.7159 | 0.7142 | 0.7154 | 0.0005 | 0.0021 | -0.0022 | 9.1857 | 9.6599 | 9.1857 | - | - | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.01 | forward | 12430 | 10668 | 1762 | 0.8582 | 0.8666 | 0.8764 | 0.0002 | 0.0023 | -0.0205 | 2.2458 | 1.9028 | 1.9028 | 1.0000 | 0.1659 | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.01 | real_loss_autopsy | 1786 | 1510 | 276 | 0.8455 | 0.8514 | 0.8596 | 0.0002 | 0.0013 | -0.0152 | -0.8158 | 0.5545 | -0.8158 | - | - | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.01 | real_real_ticket_export | 3441 | 2918 | 523 | 0.8480 | 0.8423 | 0.8557 | -0.0004 | -0.0006 | -0.0081 | -1.3441 | -1.4199 | -1.4199 | - | - | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.02 | wf_oos | 484084 | 362222 | 121862 | 0.7483 | 0.7459 | 0.7505 | 0.0005 | 0.0025 | -0.0048 | 10.5494 | 11.1509 | 10.5494 | - | - | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.02 | forward | 18467 | 15847 | 2620 | 0.8581 | 0.8655 | 0.8765 | 0.0003 | 0.0028 | -0.0208 | 2.3160 | 1.8145 | 1.8145 | 1.0000 | 0.1659 | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.02 | real_loss_autopsy | 2794 | 2400 | 394 | 0.8590 | 0.8577 | 0.8650 | 0.0000 | 0.0003 | -0.0065 | -1.4665 | 0.0417 | -1.4665 | - | - | REJECT |
| FILTER|sport_side_band_floor_gap>=-0.02 | real_real_ticket_export | 4845 | 4131 | 714 | 0.8526 | 0.8476 | 0.8593 | -0.0003 | -0.0005 | -0.0074 | -1.2169 | -1.3021 | -1.3021 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85 | wf_oos | 802301 | 563019 | 239282 | 0.7018 | 0.7013 | 0.7147 | 0.0012 | 0.0041 | -0.0241 | 19.2447 | 13.9844 | 13.9844 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85 | forward | 58614 | 44497 | 14117 | 0.7591 | 0.7638 | 0.7724 | 0.0001 | 0.0016 | -0.0175 | 1.6040 | 1.4121 | 1.4121 | 1.0000 | 0.1737 | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85 | real_loss_autopsy | 4448 | 3849 | 599 | 0.8653 | 0.8626 | 0.8701 | -0.0001 | -0.0003 | -0.0051 | -2.4788 | -0.6477 | -2.4788 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85 | real_real_ticket_export | 7505 | 6398 | 1107 | 0.8525 | 0.8455 | 0.8563 | -0.0003 | -0.0008 | -0.0029 | -1.8462 | -1.6678 | -1.8462 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20 | wf_oos | 674502 | 484909 | 189593 | 0.7189 | 0.7189 | 0.7315 | 0.0008 | 0.0033 | -0.0236 | 21.7565 | 22.2932 | 21.7565 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20 | forward | 44898 | 35502 | 9396 | 0.7907 | 0.7995 | 0.8056 | 0.0001 | 0.0018 | -0.0200 | 2.0052 | 1.8483 | 1.8483 | 1.0000 | 0.1659 | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20 | real_loss_autopsy | 4294 | 3727 | 567 | 0.8680 | 0.8649 | 0.8718 | -0.0002 | -0.0006 | -0.0044 | -3.0172 | -1.1265 | -3.0172 | - | - | REJECT |
| FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20 | real_real_ticket_export | 6826 | 5849 | 977 | 0.8569 | 0.8521 | 0.8606 | -0.0003 | -0.0005 | -0.0031 | -1.9806 | -1.4035 | -1.9806 | - | - | REJECT |
| FILTER|fill_over_fair>=0.60 | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7066 | 0.7196 | 0.0012 | 0.0040 | -0.0233 | 19.4090 | 14.1288 | 14.1288 | - | - | REJECT |
| FILTER|fill_over_fair>=0.60 | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7643 | 0.7729 | 0.0001 | 0.0016 | -0.0180 | 1.6747 | 1.4610 | 1.4610 | 1.0000 | 0.1737 | REJECT |
| FILTER|fill_over_fair>=0.60 | real_loss_autopsy | 4145 | 3584 | 561 | 0.8647 | 0.8645 | 0.8718 | -0.0001 | -0.0002 | -0.0079 | -1.8289 | -0.4410 | -1.8289 | - | - | REJECT |
| FILTER|fill_over_fair>=0.60 | real_real_ticket_export | 6429 | 5501 | 928 | 0.8557 | 0.8421 | 0.8534 | -0.0005 | -0.0014 | 0.0051 | -2.6933 | -2.6130 | -2.6933 | - | - | REJECT |
| FILTER|fill_over_fair>=0.70 | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7066 | 0.7196 | 0.0012 | 0.0040 | -0.0233 | 19.4090 | 14.1288 | 14.1288 | - | - | REJECT |
| FILTER|fill_over_fair>=0.70 | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7643 | 0.7729 | 0.0001 | 0.0016 | -0.0180 | 1.6747 | 1.4610 | 1.4610 | 1.0000 | 0.1737 | REJECT |
| FILTER|fill_over_fair>=0.70 | real_loss_autopsy | 4144 | 3583 | 561 | 0.8646 | 0.8646 | 0.8719 | -0.0001 | -0.0002 | -0.0081 | -1.8641 | -0.4551 | -1.8641 | - | - | REJECT |
| FILTER|fill_over_fair>=0.70 | real_real_ticket_export | 6427 | 5500 | 927 | 0.8558 | 0.8422 | 0.8535 | -0.0005 | -0.0014 | 0.0050 | -2.6861 | -2.5974 | -2.6861 | - | - | REJECT |
| FILTER|fill_over_fair>=0.80 | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7066 | 0.7196 | 0.0012 | 0.0040 | -0.0233 | 19.4090 | 14.1288 | 14.1288 | - | - | REJECT |
| FILTER|fill_over_fair>=0.80 | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7643 | 0.7729 | 0.0001 | 0.0016 | -0.0180 | 1.6747 | 1.4610 | 1.4610 | 1.0000 | 0.1737 | REJECT |
| FILTER|fill_over_fair>=0.80 | real_loss_autopsy | 4141 | 3581 | 560 | 0.8648 | 0.8647 | 0.8720 | -0.0001 | -0.0002 | -0.0081 | -1.8372 | -0.4428 | -1.8372 | - | - | REJECT |
| FILTER|fill_over_fair>=0.80 | real_real_ticket_export | 6420 | 5495 | 925 | 0.8559 | 0.8424 | 0.8537 | -0.0005 | -0.0014 | 0.0049 | -2.7024 | -2.6167 | -2.7024 | - | - | REJECT |
| FILTER|uncapped_fills_baseline | wf_oos | 839777 | 593753 | 246024 | 0.7070 | 0.7066 | 0.7196 | 0.0012 | 0.0040 | -0.0233 | 19.4090 | 14.1288 | 14.1288 | - | - | REJECT |
| FILTER|uncapped_fills_baseline | forward | 59271 | 45003 | 14268 | 0.7593 | 0.7643 | 0.7729 | 0.0001 | 0.0016 | -0.0180 | 1.6747 | 1.4610 | 1.4610 | 1.0000 | 0.1737 | REJECT |
| FILTER|uncapped_fills_baseline | real_loss_autopsy | 4621 | 3985 | 636 | 0.8624 | 0.8610 | 0.8683 | -0.0001 | -0.0002 | -0.0066 | -2.0943 | -0.4796 | -2.0943 | - | - | REJECT |
| FILTER|uncapped_fills_baseline | real_real_ticket_export | 7931 | 6738 | 1193 | 0.8496 | 0.8439 | 0.8545 | -0.0003 | -0.0008 | -0.0043 | -1.8714 | -1.8196 | -1.8714 | - | - | REJECT |
| FILTER|edge_ensemble_gt_price | wf_oos | 208277 | 156591 | 51686 | 0.7518 | 0.7484 | 0.7285 | 0.0011 | 0.0034 | 0.0331 | 10.6786 | 9.3654 | 9.3654 | - | - | REJECT |
| FILTER|edge_ensemble_gt_price | forward | 10044 | 6715 | 3329 | 0.6686 | 0.6833 | 0.6791 | -0.0001 | -0.0004 | -0.0163 | -1.6532 | -1.4023 | -1.6532 | 1.0000 | 0.9509 | REJECT |
| FILTER|edge_ensemble_gt_price | real_loss_autopsy | 903 | 717 | 186 | 0.7940 | 0.8194 | 0.8142 | -0.0004 | -0.0015 | -0.0259 | -1.2823 | -1.5103 | -1.5103 | - | - | REJECT |
| FILTER|edge_ensemble_gt_price | real_real_ticket_export | 1366 | 1095 | 271 | 0.8016 | 0.8139 | 0.8093 | -0.0001 | -0.0004 | -0.0084 | -0.4943 | -0.5920 | -0.5920 | - | - | REJECT |
| FILTER|disagreement_model_below_market | wf_oos | 459545 | 317343 | 142202 | 0.6906 | 0.6903 | 0.7097 | 0.0014 | 0.0040 | -0.0353 | 14.8278 | 11.2230 | 11.2230 | - | - | REJECT |
| FILTER|disagreement_model_below_market | forward | 34218 | 28449 | 5769 | 0.8314 | 0.8369 | 0.8492 | 0.0003 | 0.0028 | -0.0200 | 2.0432 | 1.7338 | 1.7338 | 1.0000 | 0.1659 | REJECT |
| FILTER|disagreement_model_below_market | real_loss_autopsy | 1694 | 1499 | 195 | 0.8849 | 0.8760 | 0.8918 | 0.0000 | 0.0007 | -0.0065 | -1.1929 | 0.0409 | -1.1929 | - | - | REJECT |
| FILTER|disagreement_model_below_market | real_real_ticket_export | 2584 | 2295 | 289 | 0.8882 | 0.8629 | 0.8809 | -0.0008 | -0.0024 | 0.0100 | -2.2058 | -1.7109 | -2.2058 | - | - | REJECT |

## Stage A ensemble summary

{
 "features": [
  "ask",
  "fair",
  "logit_ask",
  "logit_fair",
  "vig",
  "fill_over_fair",
  "p_model",
  "has_model",
  "logit_model",
  "disagree",
  "disagree_p",
  "abs_disagree",
  "model_minus_fair",
  "is_yes",
  "line_eff",
  "alt_dist",
  "prior_mean_used",
  "line_minus_prior",
  "month",
  "sport_code",
  "market_code",
  "sms_code",
  "ss_code",
  "psrc_code",
  "dis_x_yes",
  "dis_x_ask",
  "dis_x_logitask",
  "band_<0.70",
  "band_0.70-0.75",
  "band_0.75-0.80",
  "band_0.80-0.85",
  "band_0.85-0.90",
  "band_0.90-0.95",
  "band_0.95+",
  "dis_x_band_<0.70",
  "dis_x_band_0.70-0.75",
  "dis_x_band_0.75-0.80",
  "dis_x_band_0.80-0.85",
  "dis_x_band_0.85-0.90",
  "dis_x_band_0.90-0.95",
  "dis_x_band_0.95+",
  "sp_NBA",
  "dis_x_sp_NBA",
  "dis_x_sp_NBA_yes",
  "sp_NFL",
  "dis_x_sp_NFL",
  "dis_x_sp_NFL_yes",
  "sp_NHL",
  "dis_x_sp_NHL",
  "dis_x_sp_NHL_yes",
  "sp_NCAAB",
  "dis_x_sp_NCAAB",
  "dis_x_sp_NCAAB_yes",
  "sp_NCAAF",
  "dis_x_sp_NCAAF",
  "dis_x_sp_NCAAF_yes",
  "sp_MLB",
  "dis_x_sp_MLB",
  "dis_x_sp_MLB_yes",
  "f_mean",
  "f_sd",
  "f_z",
  "f_min_mean",
  "f_min_sd",
  "f_pct_min24",
  "f_pct_min20",
  "f_prior_over",
  "f_rest_days",
  "f_b2b",
  "f_three_in_four",
  "f_travel",
  "f_tz",
  "f_opp_b2b",
  "f_pace",
  "f_dvp",
  "f_p_pf36",
  "f_blowout",
  "f_blowout_rate",
  "f_n_prior",
  "f_alt_line",
  "f_prior_miss",
  "f_line_vs_modal",
  "f_ewm5_stat",
  "f_ewm5_usage",
  "f_target_share",
  "f_wopr",
  "f_route",
  "f_snap",
  "f_spread",
  "f_total",
  "f_implied",
  "f_abs_spread",
  "f_rest",
  "f_wind",
  "f_temp",
  "f_is_qb",
  "f_is_rb",
  "f_is_wr",
  "f_is_te",
  "f_toi",
  "f_pp_toi",
  "f_pp_share",
  "f_shifts",
  "f_rate_prior",
  "f_rate_prior3",
  "f_toi_trend",
  "f_backup",
  "f_close_ml",
  "f_close_tot",
  "f_team_gf10",
  "f_team_ga10",
  "f_opp_team_gf10",
  "f_opp_team_ga10",
  "f_early",
  "f_min_games",
  "f_tempo",
  "f_pred_tempo",
  "f_neutral",
  "f_is_conf",
  "f_home_games",
  "f_away_games",
  "f_home_cont",
  "f_away_cont"
 ],
 "folds": [
  "F1_20240101",
  "F2_20240401",
  "F3_20240701",
  "F4_20241001",
  "F5_20250101",
  "F6_20250401",
  "F7_20250701",
  "F8_20251001",
  "F9_20260101",
  "F10_20260401",
  "F11_20260701",
  "F12_20261001"
 ],
 "wf_oos": {
  "n": 839777,
  "p_ens": {
   "split": "wf_oos",
   "n": 839777,
   "wins": 593753,
   "losses": 246024,
   "hit": 0.70704,
   "mean_pred": 0.70655,
   "mean_ask": 0.71961,
   "brier_pred": 0.17209,
   "brier_ask": 0.17326,
   "brier_delta": 0.00117,
   "ll_delta": 0.00403,
   "ev_per_dollar": -0.0233,
   "pnl_per_contract": -0.01258,
   "t_brier_game": 19.40903,
   "t_brier_date": 14.12876,
   "t_brier_min": 14.12876,
   "t_ev_game": -27.92244,
   "t_ev_date": -25.62425,
   "n_games": 13291,
   "n_dates": 502,
   "p_one_sided": 0.0
  },
  "p_nn": {
   "split": "wf_oos",
   "n": 839777,
   "wins": 593753,
   "losses": 246024,
   "hit": 0.70704,
   "mean_pred": 0.70735,
   "mean_ask": 0.71961,
   "brier_pred": 0.17248,
   "brier_ask": 0.17326,
   "brier_delta": 0.00078,
   "ll_delta": 0.00281,
   "ev_per_dollar": -0.0233,
   "pnl_per_contract": -0.01258,
   "t_brier_game": 11.82429,
   "t_brier_date": 9.5327,
   "t_brier_min": 9.5327,
   "t_ev_game": -27.92244,
   "t_ev_date": -25.62425,
   "n_games": 13291,
   "n_dates": 502,
   "p_one_sided": 0.0
  },
  "p_xgb": {
   "split": "wf_oos",
   "n": 839777,
   "wins": 593753,
   "losses": 246024,
   "hit": 0.70704,
   "mean_pred": 0.70635,
   "mean_ask": 0.71961,
   "brier_pred": 0.17214,
   "brier_ask": 0.17326,
   "brier_delta": 0.00112,
   "ll_delta": 0.00405,
   "ev_per_dollar": -0.0233,
   "pnl_per_contract": -0.01258,
   "t_brier_game": 18.85442,
   "t_brier_date": 14.15422,
   "t_brier_min": 14.15422,
   "t_ev_game": -27.92244,
   "t_ev_date": -25.62425,
   "n_games": 13291,
   "n_dates": 502,
   "p_one_sided": 0.0
  },
  "p_cat": {
   "split": "wf_oos",
   "n": 839777,
   "wins": 593753,
   "losses": 246024,
   "hit": 0.70704,
   "mean_pred": 0.70595,
   "mean_ask": 0.71961,
   "brier_pred": 0.17213,
   "brier_ask": 0.17326,
   "brier_delta": 0.00113,
   "ll_delta": 0.0038,
   "ev_per_dollar": -0.0233,
   "pnl_per_contract": -0.01258,
   "t_brier_game": 16.24876,
   "t_brier_date": 12.49406,
   "t_brier_min": 12.49406,
   "t_ev_game": -27.92244,
   "t_ev_date": -25.62425,
   "n_games": 13291,
   "n_dates": 502,
   "p_one_sided": 0.0
  },
  "mean_unc_all": 0.01301,
  "by_unc_tercile": {
   "low": {
    "n": 279926,
    "brier_delta": 0.00047,
    "hit": 0.79172,
    "price": 0.80123
   },
   "mid": {
    "n": 279925,
    "brier_delta": 0.00085,
    "hit": 0.68838,
    "price": 0.70246
   },
   "high": {
    "n": 279926,
    "brier_delta": 0.00219,
    "hit": 0.64101,
    "price": 0.65515
   }
  }
 },
 "forward": {
  "n": 59271,
  "p_ens": {
   "split": "forward",
   "n": 59271,
   "wins": 45003,
   "losses": 14268,
   "hit": 0.75928,
   "mean_pred": 0.76433,
   "mean_ask": 0.7729,
   "brier_pred": 0.15299,
   "brier_ask": 0.15312,
   "brier_delta": 0.00013,
   "ll_delta": 0.00159,
   "ev_per_dollar": -0.01798,
   "pnl_per_contract": -0.01362,
   "t_brier_game": 1.6747,
   "t_brier_date": 1.46097,
   "t_brier_min": 1.46097,
   "t_ev_game": -3.95364,
   "t_ev_date": -3.32249,
   "n_games": 1935,
   "n_dates": 46,
   "p_one_sided": 0.07201
  },
  "p_nn": {
   "split": "forward",
   "n": 59271,
   "wins": 45003,
   "losses": 14268,
   "hit": 0.75928,
   "mean_pred": 0.75999,
   "mean_ask": 0.7729,
   "brier_pred": 0.15332,
   "brier_ask": 0.15312,
   "brier_delta": -0.0002,
   "ll_delta": -0.0003,
   "ev_per_dollar": -0.01798,
   "pnl_per_contract": -0.01362,
   "t_brier_game": -1.32472,
   "t_brier_date": -1.39507,
   "t_brier_min": -1.39507,
   "t_ev_game": -3.95364,
   "t_ev_date": -3.32249,
   "n_games": 1935,
   "n_dates": 46,
   "p_one_sided": 0.9185
  },
  "p_xgb": {
   "split": "forward",
   "n": 59271,
   "wins": 45003,
   "losses": 14268,
   "hit": 0.75928,
   "mean_pred": 0.76813,
   "mean_ask": 0.7729,
   "brier_pred": 0.153,
   "brier_ask": 0.15312,
   "brier_delta": 0.00012,
   "ll_delta": 0.00169,
   "ev_per_dollar": -0.01798,
   "pnl_per_contract": -0.01362,
   "t_brier_game": 1.0512,
   "t_brier_date": 0.92344,
   "t_brier_min": 0.92344,
   "t_ev_game": -3.95364,
   "t_ev_date": -3.32249,
   "n_games": 1935,
   "n_dates": 46,
   "p_one_sided": 0.17789
  },
  "p_cat": {
   "split": "forward",
   "n": 59271,
   "wins": 45003,
   "losses": 14268,
   "hit": 0.75928,
   "mean_pred": 0.76487,
   "mean_ask": 0.7729,
   "brier_pred": 0.15308,
   "brier_ask": 0.15312,
   "brier_delta": 4e-05,
   "ll_delta": 0.00181,
   "ev_per_dollar": -0.01798,
   "pnl_per_contract": -0.01362,
   "t_brier_game": 0.37818,
   "t_brier_date": 0.3458,
   "t_brier_min": 0.3458,
   "t_ev_game": -3.95364,
   "t_ev_date": -3.32249,
   "n_games": 1935,
   "n_dates": 46,
   "p_one_sided": 0.36475
  },
  "mean_unc_all": 0.01201,
  "by_unc_tercile": {
   "low": {
    "n": 19757,
    "brier_delta": 0.00014,
    "hit": 0.88465,
    "price": 0.90209
   },
   "mid": {
    "n": 19757,
    "brier_delta": 5e-05,
    "hit": 0.73179,
    "price": 0.74595
   },
   "high": {
    "n": 19757,
    "brier_delta": 0.00019,
    "hit": 0.66139,
    "price": 0.67066
   }
  }
 },
 "p_model_sources_history": {
  "normal_prior_mean": 792867,
  "scored_models_mean": 69074,
  "f_p_model": 68286,
  "p_prior": 19254,
  "none": 490
 },
 "p_model_sources_forward": {
  "f_p_model": 59041,
  "none": 218,
  "normal_prior_mean": 12
 },
 "rows": {
  "history": 949971,
  "aux_mlb_ncaaf": 167908,
  "forward": 59271
 }
}

## Stage B real-Kalshi coverage

{
 "loss_autopsy": {
  "ensemble": {
   "n": 4621,
   "p_ens": {
    "split": "real",
    "n": 4621,
    "wins": 3985,
    "losses": 636,
    "hit": 0.86237,
    "mean_pred": 0.86099,
    "mean_ask": 0.86834,
    "brier_pred": 0.11279,
    "brier_ask": 0.11269,
    "brier_delta": -0.00011,
    "ll_delta": -0.0002,
    "ev_per_dollar": -0.00664,
    "pnl_per_contract": -0.00597,
    "t_brier_game": -2.09435,
    "t_brier_date": -0.47959,
    "t_brier_min": -2.09435,
    "t_ev_game": 0.38802,
    "t_ev_date": -0.84338,
    "n_games": 325,
    "n_dates": 16,
    "p_one_sided": 0.98189
   },
   "p_nn": {
    "split": "real",
    "n": 4621,
    "wins": 3985,
    "losses": 636,
    "hit": 0.86237,
    "mean_pred": 0.86117,
    "mean_ask": 0.86834,
    "brier_pred": 0.11281,
    "brier_ask": 0.11269,
    "brier_delta": -0.00012,
    "ll_delta": -0.00036,
    "ev_per_dollar": -0.00664,
    "pnl_per_contract": -0.00597,
    "t_brier_game": -1.82325,
    "t_brier_date": -0.81052,
    "t_brier_min": -1.82325,
    "t_ev_game": 0.38802,
    "t_ev_date": -0.84338,
    "n_games": 325,
    "n_dates": 16,
    "p_one_sided": 0.96587
   },
   "p_xgb": {
    "split": "real",
    "n": 4621,
    "wins": 3985,
    "losses": 636,
    "hit": 0.86237,
    "mean_pred": 0.86254,
    "mean_ask": 0.86834,
    "brier_pred": 0.11286,
    "brier_ask": 0.11269,
    "brier_delta": -0.00017,
    "ll_delta": -0.00044,
    "ev_per_dollar": -0.00664,
    "pnl_per_contract": -0.00597,
    "t_brier_game": -2.00649,
    "t_brier_date": -0.6387,
    "t_brier_min": -2.00649,
    "t_ev_game": 0.38802,
    "t_ev_date": -0.84338,
    "n_games": 325,
    "n_dates": 16,
    "p_one_sided": 0.9776
   },
   "p_cat": {
    "split": "real",
    "n": 4621,
    "wins": 3985,
    "losses": 636,
    "hit": 0.86237,
    "mean_pred": 0.85925,
    "mean_ask": 0.86834,
    "brier_pred": 0.11287,
    "brier_ask": 0.11269,
    "brier_delta": -0.00019,
    "ll_delta": -0.0005,
    "ev_per_dollar": -0.00664,
    "pnl_per_contract": -0.00597,
    "t_brier_game": -2.57857,
    "t_brier_date": -0.64745,
    "t_brier_min": -2.57857,
    "t_ev_game": 0.38802,
    "t_ev_date": -0.84338,
    "n_games": 325,
    "n_dates": 16,
    "p_one_sided": 0.99504
   },
   "mean_unc_all": 0.00722,
   "by_unc_tercile": {
    "low": {
     "n": 1541,
     "brier_delta": -0.00019,
     "hit": 0.91629,
     "price": 0.90661
    },
    "mid": {
     "n": 1540,
     "brier_delta": -0.00019,
     "hit": 0.84675,
     "price": 0.86337
    },
    "high": {
     "n": 1540,
     "brier_delta": 6e-05,
     "hit": 0.82403,
     "price": 0.83503
    }
   }
  },
  "by_sport": {
   "NBA": 3004,
   "NHL": 764,
   "NCAAB": 634,
   "NFL": 219
  },
  "fill_over_fair_quantiles": {
   "0.01": 0.87498,
   "0.05": 0.94515,
   "0.1": 0.9714,
   "0.5": 1.0
  },
  "fair_ref_coverage": 0.89699,
  "model_coverage": 0.89699
 },
 "real_ticket_export": {
  "ensemble": {
   "n": 7931,
   "p_ens": {
    "split": "real",
    "n": 7931,
    "wins": 6738,
    "losses": 1193,
    "hit": 0.84958,
    "mean_pred": 0.84394,
    "mean_ask": 0.85447,
    "brier_pred": 0.11957,
    "brier_ask": 0.11927,
    "brier_delta": -0.00031,
    "ll_delta": -0.00077,
    "ev_per_dollar": -0.00433,
    "pnl_per_contract": -0.0049,
    "t_brier_game": -1.87141,
    "t_brier_date": -1.81959,
    "t_brier_min": -1.87141,
    "t_ev_game": -0.67833,
    "t_ev_date": -0.72366,
    "n_games": 909,
    "n_dates": 42,
    "p_one_sided": 0.96936
   },
   "p_nn": {
    "split": "real",
    "n": 7931,
    "wins": 6738,
    "losses": 1193,
    "hit": 0.84958,
    "mean_pred": 0.84422,
    "mean_ask": 0.85447,
    "brier_pred": 0.11946,
    "brier_ask": 0.11927,
    "brier_delta": -0.00019,
    "ll_delta": -0.00052,
    "ev_per_dollar": -0.00433,
    "pnl_per_contract": -0.0049,
    "t_brier_game": -1.26393,
    "t_brier_date": -1.58982,
    "t_brier_min": -1.58982,
    "t_ev_game": -0.67833,
    "t_ev_date": -0.72366,
    "n_games": 909,
    "n_dates": 42,
    "p_one_sided": 0.94406
   },
   "p_xgb": {
    "split": "real",
    "n": 7931,
    "wins": 6738,
    "losses": 1193,
    "hit": 0.84958,
    "mean_pred": 0.84454,
    "mean_ask": 0.85447,
    "brier_pred": 0.11978,
    "brier_ask": 0.11927,
    "brier_delta": -0.00052,
    "ll_delta": -0.00137,
    "ev_per_dollar": -0.00433,
    "pnl_per_contract": -0.0049,
    "t_brier_game": -2.36741,
    "t_brier_date": -2.38165,
    "t_brier_min": -2.38165,
    "t_ev_game": -0.67833,
    "t_ev_date": -0.72366,
    "n_games": 909,
    "n_dates": 42,
    "p_one_sided": 0.99138
   },
   "p_cat": {
    "split": "real",
    "n": 7931,
    "wins": 6738,
    "losses": 1193,
    "hit": 0.84958,
    "mean_pred": 0.84308,
    "mean_ask": 0.85447,
    "brier_pred": 0.11976,
    "brier_ask": 0.11927,
    "brier_delta": -0.00049,
    "ll_delta": -0.00148,
    "ev_per_dollar": -0.00433,
    "pnl_per_contract": -0.0049,
    "t_brier_game": -2.62883,
    "t_brier_date": -1.93407,
    "t_brier_min": -2.62883,
    "t_ev_game": -0.67833,
    "t_ev_date": -0.72366,
    "n_games": 909,
    "n_dates": 42,
    "p_one_sided": 0.99572
   },
   "mean_unc_all": 0.00915,
   "by_unc_tercile": {
    "low": {
     "n": 2644,
     "brier_delta": -9e-05,
     "hit": 0.90053,
     "price": 0.90278
    },
    "mid": {
     "n": 2643,
     "brier_delta": -0.00034,
     "hit": 0.85395,
     "price": 0.85191
    },
    "high": {
     "n": 2644,
     "brier_delta": -0.00049,
     "hit": 0.79425,
     "price": 0.80873
    }
   }
  },
  "by_sport": {
   "NBA": 4985,
   "NHL": 1340,
   "NFL": 866,
   "NCAAB": 676,
   "NCAAF": 64
  },
  "fill_over_fair_quantiles": {
   "0.01": 0.88151,
   "0.05": 0.9586,
   "0.1": 0.98182,
   "0.5": 1.00725
  },
  "fair_ref_coverage": 0.81074,
  "model_coverage": 0.66158
 },
 "floor_gaps_final_model": {
  "NBA|NO|0.70-0.75": 0.00675,
  "NBA|NO|0.75-0.80": 0.00084,
  "NBA|NO|0.80-0.85": -0.00494,
  "NBA|NO|0.85-0.90": -0.01384,
  "NBA|NO|0.90-0.95": -0.02349,
  "NBA|NO|0.95+": -0.01893,
  "NBA|NO|<0.70": -0.00213,
  "NBA|YES|0.70-0.75": -0.004,
  "NBA|YES|0.75-0.80": 0.00731,
  "NBA|YES|0.80-0.85": 0.0044,
  "NBA|YES|0.85-0.90": 0.00856,
  "NBA|YES|0.90-0.95": 0.00236,
  "NBA|YES|0.95+": -0.00304,
  "NBA|YES|<0.70": -0.02849,
  "NCAAB|NO|0.70-0.75": -0.04878,
  "NCAAB|NO|0.75-0.80": -0.02263,
  "NCAAB|NO|0.80-0.85": -0.02529,
  "NCAAB|NO|0.85-0.90": -0.02629,
  "NCAAB|NO|0.95+": -0.02693,
  "NCAAB|NO|<0.70": -0.0278,
  "NCAAB|YES|0.70-0.75": -0.01449,
  "NCAAB|YES|0.75-0.80": -0.02777,
  "NCAAB|YES|0.80-0.85": -0.00591,
  "NCAAB|YES|0.85-0.90": -0.02925,
  "NCAAB|YES|0.90-0.95": -0.01417,
  "NCAAB|YES|0.95+": -0.00448,
  "NCAAB|YES|<0.70": -0.0253,
  "NFL|NO|0.70-0.75": -0.0405,
  "NFL|NO|0.75-0.80": -0.01616,
  "NFL|NO|0.80-0.85": -0.09774,
  "NFL|NO|0.85-0.90": -0.09141,
  "NFL|NO|0.90-0.95": -0.02413,
  "NFL|NO|0.95+": -0.03167,
  "NFL|NO|<0.70": -0.02362,
  "NFL|YES|0.70-0.75": -0.0463,
  "NFL|YES|0.75-0.80": -0.04716,
  "NFL|YES|0.80-0.85": -0.07763,
  "NFL|YES|0.85-0.90": -0.04561,
  "NFL|YES|<0.70": -0.03936,
  "NHL|NO|0.70-0.75": -0.01813,
  "NHL|NO|0.75-0.80": 0.00925,
  "NHL|NO|0.80-0.85": -0.0118,
  "NHL|NO|0.85-0.90": -0.03521,
  "NHL|NO|0.90-0.95": -0.02361,
  "NHL|NO|0.95+": -0.02006,
  "NHL|NO|<0.70": -0.00808,
  "NHL|YES|0.70-0.75": -0.06837,
  "NHL|YES|0.75-0.80": -0.03762,
  "NHL|YES|0.80-0.85": -0.05807,
  "NHL|YES|0.85-0.90": -0.07023,
  "NHL|YES|<0.70": -0.05707
 },
 "unc_thresholds_by_fold": {
  "F1_20240101": {
   "0.1": 0.025050543245319242,
   "0.2": 0.019957706511203897,
   "0.3": 0.01680606078088238
  },
  "F2_20240401": {
   "0.1": 0.025050543245319242,
   "0.2": 0.019957706511203897,
   "0.3": 0.01680606078088238
  },
  "F3_20240701": {
   "0.1": 0.024955558650545353,
   "0.2": 0.019834873546184847,
   "0.3": 0.016694409205508437
  },
  "F4_20241001": {
   "0.1": 0.025153646955884488,
   "0.2": 0.019917538615095706,
   "0.3": 0.016743242809818842
  },
  "F5_20250101": {
   "0.1": 0.024828861722599477,
   "0.2": 0.01926123534729804,
   "0.3": 0.016095535088057913
  },
  "F6_20250401": {
   "0.1": 0.023901404354523675,
   "0.2": 0.01878388516222017,
   "0.3": 0.01572736519656932
  },
  "F7_20250701": {
   "0.1": 0.023684732629457236,
   "0.2": 0.018582923095697108,
   "0.3": 0.015543140879204395
  },
  "F8_20251001": {
   "0.1": 0.023950694533382687,
   "0.2": 0.018716644502036323,
   "0.3": 0.01563971466199396
  },
  "F9_20260101": {
   "0.1": 0.02421615563439115,
   "0.2": 0.01865141054439544,
   "0.3": 0.015467592679839793
  },
  "F10_20260401": {
   "0.1": 0.023005966998912903,
   "0.2": 0.017651429767602242,
   "0.3": 0.014602076489299795
  },
  "F11_20260701": {
   "0.1": 0.0228940224907844,
   "0.2": 0.017565236052992608,
   "0.3": 0.01452456831163009
  },
  "F12_20261001": {
   "0.1": 0.0228940224907844,
   "0.2": 0.017565236052992608,
   "0.3": 0.01452456831163009
  }
 }
}

## Caveats

- Walk-forward folds are expanding quarterly windows with zero gid overlap between train and test; the final model trains on all history before the forward holdout start.
- MLB/NCAAF afl1 inputs have no market ask (p0 is a model probability); they are auxiliary training rows only and never enter evaluation or promotion.
- NBA base model probability = normal model from provided prior f_mean/f_sd (fallback strictly past-only backfill); NFL/NHL = mean of scored walk-forward model columns; NCAAB/forward = f_p_model.
- Real Kalshi legs are deduplicated per source by ticker+side; loss_autopsy 'ask' is treated as the fill price; fair reference = closing price, else cal_p, else model_p.
- fill/fair on historical/forward legs uses ask/fair (fair == ask for ~99% of forward Kalshi rows).
- Uncertainty veto thresholds come from strictly earlier OOS folds (forward/real thresholds from all wf OOS).
- NCAAB candidates are shadow-only and never promoted.
