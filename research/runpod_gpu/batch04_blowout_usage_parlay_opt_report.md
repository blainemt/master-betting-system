# Runpod GPU Batch 04 - Blowout-Minutes / Vacated-Usage Regime Models + 10M-Trial CUDA Kalshi Floor-Test Grid Optimizer

Generated 2026-12-27 06:46:11 PT. Research only; safe exported files only; core 6 sports (NCAAB shadow-only).

Device: NVIDIA GeForce RTX 4090 | torch 2.8.0+cu128 | Stage B trials simulated: 9999360

## Stage A - regime model scores (Brier delta vs market ask; positive = model better)

| split | sport | dim | segment | n | hit | ask | ask Brier | resid-MLP dBrier | XGB dBrier | CatB dBrier | LGB(cpu) dBrier | Ens dBrier | EnsShrink dBrier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| walkforward_oos | ALL | all | all | 716140 | 0.7021 | 0.7139 | 0.17094 | -0.00198 | 0.00085 | 0.00109 | 0.00083 | 0.00099 | 0.00082 |
| walkforward_oos | ALL | blowout | blowout=14plus | 93177 | 0.7359 | 0.7423 | 0.16244 | -0.00242 | 0.00084 | 0.00080 | 0.00079 | 0.00074 | 0.00066 |
| walkforward_oos | ALL | blowout | blowout=4_8.5 | 203156 | 0.7026 | 0.7160 | 0.17356 | -0.00074 | 0.00090 | 0.00131 | 0.00091 | 0.00127 | 0.00098 |
| walkforward_oos | ALL | blowout | blowout=9_13.5 | 121862 | 0.7235 | 0.7354 | 0.16491 | -0.00214 | 0.00063 | 0.00088 | 0.00066 | 0.00078 | 0.00070 |
| walkforward_oos | ALL | blowout | blowout=lt4 | 226439 | 0.6853 | 0.6997 | 0.18191 | -0.00074 | 0.00102 | 0.00130 | 0.00100 | 0.00125 | 0.00095 |
| walkforward_oos | ALL | blowout | blowout=unknown | 71506 | 0.6734 | 0.6794 | 0.15013 | -0.00859 | 0.00054 | 0.00051 | 0.00041 | 0.00006 | 0.00042 |
| walkforward_oos | ALL | prot | prot=non_prop | 116800 | 0.6061 | 0.6201 | 0.17530 | -0.01714 | 0.00054 | 0.00056 | 0.00050 | -0.00057 | 0.00036 |
| walkforward_oos | ALL | prot | prot=non_prot | 531509 | 0.6984 | 0.7123 | 0.18030 | 0.00100 | 0.00089 | 0.00124 | 0.00089 | 0.00133 | 0.00094 |
| walkforward_oos | ALL | prot | prot=prot_style | 67831 | 0.8967 | 0.8881 | 0.09008 | 0.00077 | 0.00105 | 0.00082 | 0.00093 | 0.00104 | 0.00073 |
| walkforward_oos | ALL | usage | usage=high_usage | 194466 | 0.7236 | 0.7324 | 0.16856 | 0.00005 | 0.00036 | 0.00058 | 0.00029 | 0.00063 | 0.00055 |
| walkforward_oos | ALL | usage | usage=low_usage | 200375 | 0.7190 | 0.7337 | 0.17104 | 0.00164 | 0.00141 | 0.00186 | 0.00146 | 0.00194 | 0.00129 |
| walkforward_oos | ALL | usage | usage=mid_usage | 203987 | 0.7203 | 0.7307 | 0.17055 | 0.00119 | 0.00095 | 0.00111 | 0.00092 | 0.00131 | 0.00089 |
| walkforward_oos | ALL | vacated | vacated=no_regular_absent | 15232 | 0.7250 | 0.7373 | 0.16705 | 0.00073 | 0.00007 | 0.00045 | 0.00020 | 0.00072 | 0.00060 |
| walkforward_oos | ALL | vacated | vacated=regular_absent | 584108 | 0.7207 | 0.7320 | 0.17017 | 0.00098 | 0.00093 | 0.00121 | 0.00091 | 0.00131 | 0.00092 |
| walkforward_oos | ALL | favdog | favdog=favorite_side | 10478 | 0.7388 | 0.7570 | 0.17301 | -0.06411 | 0.00004 | 0.00027 | 0.00025 | -0.00343 | 0.00021 |
| walkforward_oos | ALL | favdog | favdog=pickem | 24338 | 0.5000 | 0.5236 | 0.25052 | -0.02596 | 0.00038 | 0.00040 | 0.00046 | -0.00170 | -0.00001 |
| walkforward_oos | ALL | favdog | favdog=underdog_side | 10478 | 0.2612 | 0.3033 | 0.17471 | -0.00797 | 0.00133 | 0.00152 | 0.00143 | 0.00060 | 0.00094 |
| walkforward_oos | ALL | blowout_x_side | blowout=14plus|side=NO | 54804 | 0.7670 | 0.7709 | 0.14750 | -0.00174 | 0.00062 | 0.00053 | 0.00058 | 0.00051 | 0.00042 |
| walkforward_oos | ALL | blowout_x_side | blowout=14plus|side=YES | 38373 | 0.6914 | 0.7013 | 0.18378 | -0.00339 | 0.00115 | 0.00118 | 0.00109 | 0.00107 | 0.00099 |
| walkforward_oos | ALL | blowout_x_side | blowout=4_8.5|side=NO | 117085 | 0.7287 | 0.7398 | 0.16021 | 0.00017 | 0.00055 | 0.00096 | 0.00059 | 0.00100 | 0.00072 |
| walkforward_oos | ALL | blowout_x_side | blowout=4_8.5|side=YES | 86071 | 0.6671 | 0.6837 | 0.19172 | -0.00198 | 0.00139 | 0.00178 | 0.00133 | 0.00164 | 0.00133 |
| walkforward_oos | ALL | blowout_x_side | blowout=9_13.5|side=NO | 71351 | 0.7457 | 0.7588 | 0.15263 | -0.00056 | 0.00026 | 0.00051 | 0.00026 | 0.00045 | 0.00038 |
| walkforward_oos | ALL | blowout_x_side | blowout=9_13.5|side=YES | 50511 | 0.6921 | 0.7023 | 0.18226 | -0.00438 | 0.00114 | 0.00142 | 0.00123 | 0.00125 | 0.00115 |
| walkforward_oos | ALL | blowout_x_side | blowout=lt4|side=NO | 129270 | 0.7180 | 0.7287 | 0.16811 | -0.00110 | 0.00050 | 0.00075 | 0.00047 | 0.00064 | 0.00053 |
| walkforward_oos | ALL | blowout_x_side | blowout=lt4|side=YES | 97169 | 0.6418 | 0.6610 | 0.20026 | -0.00027 | 0.00172 | 0.00203 | 0.00171 | 0.00207 | 0.00150 |
| walkforward_oos | ALL | blowout_x_side | blowout=unknown|side=NO | 11496 | 0.4960 | 0.5233 | 0.25066 | -0.02230 | 0.00091 | 0.00140 | 0.00082 | 0.00020 | 0.00107 |
| walkforward_oos | ALL | blowout_x_side | blowout=unknown|side=YES | 60010 | 0.7073 | 0.7093 | 0.13086 | -0.00597 | 0.00047 | 0.00034 | 0.00033 | 0.00003 | 0.00030 |
| walkforward_oos | NBA | all | all | 530266 | 0.7496 | 0.7581 | 0.16028 | 0.00034 | 0.00064 | 0.00057 | 0.00058 | 0.00074 | 0.00058 |
| walkforward_oos | NBA | blowout | blowout=14plus | 86901 | 0.7529 | 0.7579 | 0.15806 | 0.00041 | 0.00083 | 0.00071 | 0.00076 | 0.00089 | 0.00064 |
| walkforward_oos | NBA | blowout | blowout=4_8.5 | 164994 | 0.7495 | 0.7586 | 0.16045 | 0.00021 | 0.00052 | 0.00045 | 0.00046 | 0.00062 | 0.00053 |
| walkforward_oos | NBA | blowout | blowout=9_13.5 | 109780 | 0.7481 | 0.7578 | 0.16109 | 0.00040 | 0.00051 | 0.00061 | 0.00051 | 0.00070 | 0.00055 |
| walkforward_oos | NBA | blowout | blowout=lt4 | 168591 | 0.7489 | 0.7579 | 0.16074 | 0.00039 | 0.00076 | 0.00058 | 0.00065 | 0.00081 | 0.00062 |
| walkforward_oos | NBA | prot | prot=non_prot | 462435 | 0.7280 | 0.7390 | 0.17058 | 0.00028 | 0.00058 | 0.00053 | 0.00053 | 0.00070 | 0.00056 |
| walkforward_oos | NBA | prot | prot=prot_style | 67831 | 0.8967 | 0.8881 | 0.09008 | 0.00077 | 0.00105 | 0.00082 | 0.00093 | 0.00104 | 0.00073 |
| walkforward_oos | NBA | usage | usage=high_usage | 171966 | 0.7528 | 0.7584 | 0.15859 | -0.00018 | 0.00016 | 0.00028 | 0.00008 | 0.00035 | 0.00038 |
| walkforward_oos | NBA | usage | usage=low_usage | 177499 | 0.7472 | 0.7595 | 0.16139 | 0.00074 | 0.00109 | 0.00086 | 0.00102 | 0.00112 | 0.00080 |
| walkforward_oos | NBA | usage | usage=mid_usage | 180289 | 0.7492 | 0.7567 | 0.16070 | 0.00044 | 0.00067 | 0.00055 | 0.00062 | 0.00075 | 0.00056 |
| walkforward_oos | NBA | vacated | vacated=no_regular_absent | 13964 | 0.7454 | 0.7559 | 0.16006 | 0.00007 | -0.00020 | -0.00023 | -0.00020 | 0.00016 | 0.00029 |
| walkforward_oos | NBA | vacated | vacated=regular_absent | 516302 | 0.7497 | 0.7581 | 0.16029 | 0.00035 | 0.00067 | 0.00059 | 0.00060 | 0.00076 | 0.00059 |
| walkforward_oos | NBA | blowout_x_side | blowout=14plus|side=NO | 51666 | 0.7861 | 0.7887 | 0.14291 | -0.00003 | 0.00061 | 0.00044 | 0.00056 | 0.00058 | 0.00040 |
| walkforward_oos | NBA | blowout_x_side | blowout=14plus|side=YES | 35235 | 0.7042 | 0.7126 | 0.18028 | 0.00105 | 0.00116 | 0.00109 | 0.00106 | 0.00134 | 0.00099 |
| walkforward_oos | NBA | blowout_x_side | blowout=4_8.5|side=NO | 98004 | 0.7815 | 0.7894 | 0.14661 | 0.00006 | 0.00024 | 0.00020 | 0.00020 | 0.00036 | 0.00030 |
| walkforward_oos | NBA | blowout_x_side | blowout=4_8.5|side=YES | 66990 | 0.7025 | 0.7136 | 0.18069 | 0.00042 | 0.00094 | 0.00082 | 0.00083 | 0.00101 | 0.00086 |
| walkforward_oos | NBA | blowout_x_side | blowout=9_13.5|side=NO | 65310 | 0.7762 | 0.7891 | 0.14836 | 0.00003 | 0.00020 | 0.00034 | 0.00019 | 0.00036 | 0.00028 |
| walkforward_oos | NBA | blowout_x_side | blowout=9_13.5|side=YES | 44470 | 0.7068 | 0.7119 | 0.17979 | 0.00094 | 0.00096 | 0.00101 | 0.00097 | 0.00121 | 0.00095 |
| walkforward_oos | NBA | blowout_x_side | blowout=lt4|side=NO | 100346 | 0.7809 | 0.7889 | 0.14655 | -0.00010 | 0.00031 | 0.00018 | 0.00022 | 0.00034 | 0.00029 |
| walkforward_oos | NBA | blowout_x_side | blowout=lt4|side=YES | 68245 | 0.7019 | 0.7122 | 0.18162 | 0.00111 | 0.00141 | 0.00117 | 0.00129 | 0.00150 | 0.00110 |
| walkforward_oos | NFL | all | all | 56818 | 0.5000 | 0.5332 | 0.24571 | 0.00718 | 0.00327 | 0.00692 | 0.00370 | 0.00645 | 0.00400 |
| walkforward_oos | NFL | blowout | blowout=14plus | 1788 | 0.5000 | 0.5334 | 0.24829 | 0.00697 | 0.00254 | 0.00623 | 0.00310 | 0.00626 | 0.00379 |
| walkforward_oos | NFL | blowout | blowout=4_8.5 | 23404 | 0.5000 | 0.5333 | 0.24654 | 0.00871 | 0.00372 | 0.00762 | 0.00416 | 0.00732 | 0.00447 |
| walkforward_oos | NFL | blowout | blowout=9_13.5 | 5276 | 0.5000 | 0.5333 | 0.24567 | 0.00551 | 0.00268 | 0.00657 | 0.00356 | 0.00630 | 0.00399 |
| walkforward_oos | NFL | blowout | blowout=lt4 | 26350 | 0.5000 | 0.5332 | 0.24481 | 0.00618 | 0.00304 | 0.00642 | 0.00337 | 0.00572 | 0.00360 |
| walkforward_oos | NFL | prot | prot=non_prot | 56818 | 0.5000 | 0.5332 | 0.24571 | 0.00718 | 0.00327 | 0.00692 | 0.00370 | 0.00645 | 0.00400 |
| walkforward_oos | NFL | usage | usage=high_usage | 18412 | 0.5000 | 0.5333 | 0.24533 | 0.00250 | 0.00185 | 0.00317 | 0.00198 | 0.00307 | 0.00208 |
| walkforward_oos | NFL | usage | usage=low_usage | 18878 | 0.5000 | 0.5332 | 0.24666 | 0.01063 | 0.00445 | 0.01135 | 0.00560 | 0.00980 | 0.00596 |
| walkforward_oos | NFL | usage | usage=mid_usage | 19528 | 0.5000 | 0.5332 | 0.24516 | 0.00826 | 0.00348 | 0.00619 | 0.00349 | 0.00640 | 0.00391 |
| walkforward_oos | NFL | vacated | vacated=no_regular_absent | 1268 | 0.5000 | 0.5336 | 0.24397 | 0.00799 | 0.00294 | 0.00789 | 0.00460 | 0.00682 | 0.00406 |
| walkforward_oos | NFL | vacated | vacated=regular_absent | 55550 | 0.5000 | 0.5332 | 0.24575 | 0.00716 | 0.00328 | 0.00690 | 0.00368 | 0.00644 | 0.00400 |
| walkforward_oos | NFL | blowout_x_side | blowout=14plus|side=NO | 894 | 0.5101 | 0.5424 | 0.24821 | 0.00832 | 0.00285 | 0.00639 | 0.00274 | 0.00675 | 0.00393 |
| walkforward_oos | NFL | blowout_x_side | blowout=14plus|side=YES | 894 | 0.4899 | 0.5244 | 0.24838 | 0.00561 | 0.00223 | 0.00606 | 0.00345 | 0.00577 | 0.00366 |
| walkforward_oos | NFL | blowout_x_side | blowout=4_8.5|side=NO | 11702 | 0.5195 | 0.5419 | 0.24587 | 0.00780 | 0.00260 | 0.00704 | 0.00340 | 0.00636 | 0.00383 |
| walkforward_oos | NFL | blowout_x_side | blowout=4_8.5|side=YES | 11702 | 0.4805 | 0.5247 | 0.24722 | 0.00962 | 0.00484 | 0.00820 | 0.00491 | 0.00828 | 0.00510 |
| walkforward_oos | NFL | blowout_x_side | blowout=9_13.5|side=NO | 2638 | 0.5455 | 0.5416 | 0.24325 | 0.00257 | 0.00065 | 0.00409 | 0.00100 | 0.00349 | 0.00235 |
| walkforward_oos | NFL | blowout_x_side | blowout=9_13.5|side=YES | 2638 | 0.4545 | 0.5250 | 0.24809 | 0.00845 | 0.00472 | 0.00905 | 0.00613 | 0.00910 | 0.00563 |
| walkforward_oos | NFL | blowout_x_side | blowout=lt4|side=NO | 13175 | 0.5193 | 0.5421 | 0.24414 | 0.00508 | 0.00247 | 0.00577 | 0.00267 | 0.00489 | 0.00308 |
| walkforward_oos | NFL | blowout_x_side | blowout=lt4|side=YES | 13175 | 0.4807 | 0.5243 | 0.24549 | 0.00727 | 0.00362 | 0.00708 | 0.00406 | 0.00655 | 0.00412 |
| walkforward_oos | NHL | all | all | 12256 | 0.5000 | 0.5331 | 0.24373 | -0.00047 | 0.00150 | 0.00153 | 0.00154 | 0.00139 | 0.00103 |
| walkforward_oos | NHL | blowout | blowout=lt4 | 12256 | 0.5000 | 0.5331 | 0.24373 | -0.00047 | 0.00150 | 0.00153 | 0.00154 | 0.00139 | 0.00103 |
| walkforward_oos | NHL | prot | prot=non_prot | 12256 | 0.5000 | 0.5331 | 0.24373 | -0.00047 | 0.00150 | 0.00153 | 0.00154 | 0.00139 | 0.00103 |
| walkforward_oos | NHL | usage | usage=high_usage | 4088 | 0.5000 | 0.5331 | 0.24178 | -0.00090 | 0.00186 | 0.00171 | 0.00174 | 0.00152 | 0.00113 |
| walkforward_oos | NHL | usage | usage=low_usage | 3998 | 0.5000 | 0.5332 | 0.24254 | -0.00087 | 0.00125 | 0.00143 | 0.00137 | 0.00107 | 0.00083 |
| walkforward_oos | NHL | usage | usage=mid_usage | 4170 | 0.5000 | 0.5331 | 0.24677 | 0.00035 | 0.00140 | 0.00144 | 0.00150 | 0.00156 | 0.00113 |
| walkforward_oos | NHL | vacated | vacated=regular_absent | 12256 | 0.5000 | 0.5331 | 0.24373 | -0.00047 | 0.00150 | 0.00153 | 0.00154 | 0.00139 | 0.00103 |
| walkforward_oos | NHL | blowout_x_side | blowout=lt4|side=NO | 6128 | 0.5352 | 0.5445 | 0.24216 | -0.00207 | -0.00006 | 0.00003 | 0.00003 | -0.00016 | 0.00006 |
| walkforward_oos | NHL | blowout_x_side | blowout=lt4|side=YES | 6128 | 0.4648 | 0.5217 | 0.24529 | 0.00114 | 0.00306 | 0.00302 | 0.00304 | 0.00294 | 0.00200 |
| forward_2026_27 | ALL | all | all | 59271 | 0.7593 | 0.7729 | 0.15312 | -0.07893 | -0.00020 | -0.00019 | -0.00012 | -0.00538 | -0.00074 |
| forward_2026_27 | ALL | blowout | blowout=14plus | 10441 | 0.8094 | 0.8262 | 0.11669 | -0.00003 | 0.00005 | 0.00008 | -0.00002 | 0.00011 | 0.00010 |
| forward_2026_27 | ALL | blowout | blowout=4_8.5 | 3479 | 0.7085 | 0.7175 | 0.16841 | -0.00002 | -0.00008 | -0.00012 | -0.00020 | -0.00005 | 0.00006 |
| forward_2026_27 | ALL | blowout | blowout=9_13.5 | 3256 | 0.7506 | 0.7649 | 0.14437 | 0.00017 | 0.00027 | 0.00005 | 0.00031 | 0.00026 | 0.00021 |
| forward_2026_27 | ALL | blowout | blowout=lt4 | 3211 | 0.6892 | 0.7018 | 0.17969 | 0.00011 | 0.00014 | 0.00002 | -0.00007 | 0.00010 | 0.00013 |
| forward_2026_27 | ALL | blowout | blowout=unknown | 38884 | 0.7569 | 0.7701 | 0.16007 | -0.12032 | -0.00034 | -0.00031 | -0.00017 | -0.00826 | -0.00119 |
| forward_2026_27 | ALL | prot | prot=non_prop | 51183 | 0.7491 | 0.7632 | 0.15554 | -0.00052 | 0.00004 | -0.00012 | -0.00004 | 0.00000 | 0.00007 |
| forward_2026_27 | ALL | prot | prot=non_prot | 6909 | 0.8169 | 0.8266 | 0.14157 | -0.54545 | -0.00185 | -0.00069 | -0.00069 | -0.03907 | -0.00600 |
| forward_2026_27 | ALL | prot | prot=prot_style | 1179 | 0.8643 | 0.8791 | 0.11564 | -0.74865 | -0.00070 | -0.00014 | -0.00018 | -0.04181 | -0.00522 |
| forward_2026_27 | ALL | usage | usage=high_usage | 2202 | 0.8229 | 0.8340 | 0.13882 | -0.68406 | -0.00245 | -0.00110 | -0.00142 | -0.04602 | -0.00673 |
| forward_2026_27 | ALL | usage | usage=low_usage | 2252 | 0.8237 | 0.8326 | 0.13735 | -0.68636 | -0.00175 | -0.00057 | -0.00043 | -0.04710 | -0.00700 |
| forward_2026_27 | ALL | usage | usage=mid_usage | 2295 | 0.8275 | 0.8337 | 0.13697 | -0.69048 | -0.00202 | -0.00051 | -0.00061 | -0.04836 | -0.00746 |
| forward_2026_27 | ALL | blowout_x_side | blowout=14plus|side=NO | 9436 | 0.8199 | 0.8378 | 0.11089 | 0.00000 | 0.00007 | 0.00013 | 0.00002 | 0.00015 | 0.00012 |
| forward_2026_27 | ALL | blowout_x_side | blowout=14plus|side=YES | 1005 | 0.7104 | 0.7171 | 0.17115 | -0.00035 | -0.00012 | -0.00033 | -0.00042 | -0.00027 | -0.00003 |
| forward_2026_27 | ALL | blowout_x_side | blowout=4_8.5|side=NO | 2134 | 0.7404 | 0.7455 | 0.16895 | -0.00024 | -0.00037 | -0.00033 | -0.00055 | -0.00032 | -0.00009 |
| forward_2026_27 | ALL | blowout_x_side | blowout=4_8.5|side=YES | 1345 | 0.6580 | 0.6731 | 0.16754 | 0.00033 | 0.00038 | 0.00023 | 0.00036 | 0.00037 | 0.00029 |
| forward_2026_27 | ALL | blowout_x_side | blowout=9_13.5|side=NO | 2398 | 0.7848 | 0.7904 | 0.13244 | -0.00007 | -0.00005 | -0.00038 | 0.00000 | -0.00006 | 0.00005 |
| forward_2026_27 | ALL | blowout_x_side | blowout=9_13.5|side=YES | 858 | 0.6550 | 0.6936 | 0.17771 | 0.00084 | 0.00113 | 0.00125 | 0.00118 | 0.00114 | 0.00067 |
| forward_2026_27 | ALL | blowout_x_side | blowout=lt4|side=NO | 1682 | 0.7015 | 0.7098 | 0.18376 | -0.00015 | -0.00005 | -0.00030 | -0.00052 | -0.00019 | -0.00003 |
| forward_2026_27 | ALL | blowout_x_side | blowout=lt4|side=YES | 1529 | 0.6756 | 0.6929 | 0.17521 | 0.00038 | 0.00036 | 0.00038 | 0.00043 | 0.00043 | 0.00030 |
| forward_2026_27 | ALL | blowout_x_side | blowout=unknown|side=NO | 20867 | 0.7715 | 0.7799 | 0.15467 | -0.14509 | -0.00064 | -0.00070 | -0.00046 | -0.01037 | -0.00137 |
| forward_2026_27 | ALL | blowout_x_side | blowout=unknown|side=YES | 18017 | 0.7400 | 0.7588 | 0.16633 | -0.09163 | 0.00001 | 0.00015 | 0.00015 | -0.00582 | -0.00098 |
| forward_2026_27 | NBA | all | all | 7230 | 0.8210 | 0.8337 | 0.13993 | -0.64283 | -0.00178 | -0.00049 | -0.00061 | -0.04397 | -0.00653 |
| forward_2026_27 | NBA | blowout | blowout=unknown | 7230 | 0.8210 | 0.8337 | 0.13993 | -0.64283 | -0.00178 | -0.00049 | -0.00061 | -0.04397 | -0.00653 |
| forward_2026_27 | NBA | prot | prot=non_prot | 6051 | 0.8126 | 0.8249 | 0.14467 | -0.62221 | -0.00199 | -0.00056 | -0.00069 | -0.04439 | -0.00678 |
| forward_2026_27 | NBA | prot | prot=prot_style | 1179 | 0.8643 | 0.8791 | 0.11564 | -0.74865 | -0.00070 | -0.00014 | -0.00018 | -0.04181 | -0.00522 |
| forward_2026_27 | NBA | usage | usage=high_usage | 2202 | 0.8229 | 0.8340 | 0.13882 | -0.68406 | -0.00245 | -0.00110 | -0.00142 | -0.04602 | -0.00673 |
| forward_2026_27 | NBA | usage | usage=low_usage | 2252 | 0.8237 | 0.8326 | 0.13735 | -0.68636 | -0.00175 | -0.00057 | -0.00043 | -0.04710 | -0.00700 |
| forward_2026_27 | NBA | usage | usage=mid_usage | 2295 | 0.8275 | 0.8337 | 0.13697 | -0.69048 | -0.00202 | -0.00051 | -0.00061 | -0.04836 | -0.00746 |
| forward_2026_27 | NBA | blowout_x_side | blowout=unknown|side=NO | 4650 | 0.8249 | 0.8424 | 0.13689 | -0.64841 | -0.00183 | -0.00029 | -0.00057 | -0.04499 | -0.00586 |
| forward_2026_27 | NBA | blowout_x_side | blowout=unknown|side=YES | 2580 | 0.8140 | 0.8181 | 0.14542 | -0.63278 | -0.00169 | -0.00087 | -0.00069 | -0.04212 | -0.00773 |
| forward_2026_27 | NHL | all | all | 990 | 0.8424 | 0.8384 | 0.12318 | -0.00349 | -0.00066 | -0.00131 | -0.00049 | -0.00128 | -0.00038 |
| forward_2026_27 | NHL | blowout | blowout=unknown | 990 | 0.8424 | 0.8384 | 0.12318 | -0.00349 | -0.00066 | -0.00131 | -0.00049 | -0.00128 | -0.00038 |
| forward_2026_27 | NHL | prot | prot=non_prop | 132 | 0.8106 | 0.8327 | 0.14550 | 0.00048 | 0.00068 | 0.00063 | 0.00062 | 0.00067 | 0.00044 |
| forward_2026_27 | NHL | prot | prot=non_prot | 858 | 0.8473 | 0.8392 | 0.11974 | -0.00410 | -0.00086 | -0.00161 | -0.00066 | -0.00158 | -0.00050 |
| forward_2026_27 | NHL | blowout_x_side | blowout=unknown|side=NO | 891 | 0.8575 | 0.8544 | 0.11653 | -0.00357 | -0.00058 | -0.00147 | -0.00039 | -0.00128 | -0.00037 |
| forward_2026_27 | NHL | blowout_x_side | blowout=unknown|side=YES | 99 | 0.7071 | 0.6943 | 0.18301 | -0.00281 | -0.00137 | 0.00008 | -0.00142 | -0.00129 | -0.00049 |
| forward_real_kalshi | ALL | all | all | 5151 | 0.8594 | 0.8696 | 0.11546 | -0.43519 | 0.00006 | -0.00017 | 0.00004 | -0.02901 | -0.00437 |
| forward_real_kalshi | ALL | blowout | blowout=unknown | 5151 | 0.8594 | 0.8696 | 0.11546 | -0.43519 | 0.00006 | -0.00017 | 0.00004 | -0.02901 | -0.00437 |
| forward_real_kalshi | ALL | prot | prot=non_prop | 4462 | 0.8651 | 0.8671 | 0.11077 | -0.50270 | -0.00006 | -0.00036 | -0.00011 | -0.03374 | -0.00517 |
| forward_real_kalshi | ALL | prot | prot=prot_ticker | 689 | 0.8229 | 0.8856 | 0.14582 | 0.00203 | 0.00086 | 0.00108 | 0.00100 | 0.00159 | 0.00085 |
| forward_real_kalshi | ALL | blowout_x_side | blowout=unknown|side=NO | 3212 | 0.8795 | 0.8776 | 0.10124 | -0.54053 | -0.00012 | -0.00055 | -0.00013 | -0.03677 | -0.00562 |
| forward_real_kalshi | ALL | blowout_x_side | blowout=unknown|side=YES | 1939 | 0.8262 | 0.8563 | 0.13902 | -0.26070 | 0.00036 | 0.00045 | 0.00032 | -0.01616 | -0.00229 |
| forward_real_kalshi | NBA | all | all | 3358 | 0.8696 | 0.8782 | 0.10939 | -0.50207 | 0.00000 | -0.00025 | 0.00001 | -0.03312 | -0.00477 |
| forward_real_kalshi | NBA | blowout | blowout=unknown | 3358 | 0.8696 | 0.8782 | 0.10939 | -0.50207 | 0.00000 | -0.00025 | 0.00001 | -0.03312 | -0.00477 |
| forward_real_kalshi | NBA | prot | prot=non_prop | 2703 | 0.8772 | 0.8760 | 0.10295 | -0.62389 | -0.00014 | -0.00052 | -0.00016 | -0.04140 | -0.00606 |
| forward_real_kalshi | NBA | prot | prot=prot_ticker | 655 | 0.8382 | 0.8873 | 0.13597 | 0.00066 | 0.00061 | 0.00084 | 0.00069 | 0.00105 | 0.00058 |
| forward_real_kalshi | NBA | blowout_x_side | blowout=unknown|side=NO | 1876 | 0.8918 | 0.8864 | 0.09367 | -0.63428 | -0.00021 | -0.00074 | -0.00023 | -0.04274 | -0.00613 |
| forward_real_kalshi | NBA | blowout_x_side | blowout=unknown|side=YES | 1482 | 0.8414 | 0.8677 | 0.12929 | -0.33472 | 0.00028 | 0.00036 | 0.00030 | -0.02094 | -0.00304 |
| forward_real_kalshi | NFL | all | all | 259 | 0.8301 | 0.8589 | 0.13632 | -0.00072 | 0.00046 | -0.00001 | 0.00042 | 0.00040 | 0.00033 |
| forward_real_kalshi | NFL | blowout | blowout=unknown | 259 | 0.8301 | 0.8589 | 0.13632 | -0.00072 | 0.00046 | -0.00001 | 0.00042 | 0.00040 | 0.00033 |
| forward_real_kalshi | NFL | prot | prot=non_prop | 225 | 0.8756 | 0.8598 | 0.10619 | -0.00510 | -0.00031 | -0.00089 | -0.00056 | -0.00134 | -0.00052 |
| forward_real_kalshi | NFL | blowout_x_side | blowout=unknown|side=NO | 187 | 0.8770 | 0.8695 | 0.10447 | -0.00423 | -0.00017 | -0.00075 | -0.00025 | -0.00097 | -0.00034 |
| forward_real_kalshi | NFL | blowout_x_side | blowout=unknown|side=YES | 72 | 0.7083 | 0.8314 | 0.21902 | 0.00840 | 0.00212 | 0.00192 | 0.00217 | 0.00398 | 0.00206 |
| forward_real_kalshi | NHL | all | all | 848 | 0.8538 | 0.8498 | 0.11767 | -0.65515 | -0.00017 | -0.00046 | -0.00020 | -0.04590 | -0.00820 |
| forward_real_kalshi | NHL | blowout | blowout=unknown | 848 | 0.8538 | 0.8498 | 0.11767 | -0.65515 | -0.00017 | -0.00046 | -0.00020 | -0.04590 | -0.00820 |
| forward_real_kalshi | NHL | prot | prot=non_prop | 848 | 0.8538 | 0.8498 | 0.11767 | -0.65515 | -0.00017 | -0.00046 | -0.00020 | -0.04590 | -0.00820 |
| forward_real_kalshi | NHL | blowout_x_side | blowout=unknown|side=NO | 801 | 0.8614 | 0.8589 | 0.11353 | -0.68102 | -0.00013 | -0.00040 | -0.00014 | -0.04743 | -0.00831 |
| forward_real_kalshi | ALL | realized_margin_expost_diagnostic | realized=14plus | 1229 | 0.8731 | 0.8817 | 0.10927 | -0.45620 | 0.00006 | 0.00006 | 0.00005 | -0.02917 | -0.00369 |
| forward_real_kalshi | ALL | realized_margin_expost_diagnostic | realized=4_8.5 | 1427 | 0.8711 | 0.8558 | 0.10288 | -0.48922 | -0.00034 | -0.00108 | -0.00047 | -0.03586 | -0.00653 |
| forward_real_kalshi | ALL | realized_margin_expost_diagnostic | realized=9_13.5 | 666 | 0.8829 | 0.8808 | 0.09829 | -0.60083 | -0.00012 | -0.00051 | -0.00013 | -0.04163 | -0.00667 |
| forward_real_kalshi | ALL | realized_margin_expost_diagnostic | realized=lt4 | 999 | 0.8488 | 0.8588 | 0.12360 | -0.58638 | -0.00000 | -0.00013 | 0.00000 | -0.03633 | -0.00504 |
| forward_real_kalshi | ALL | realized_margin_expost_diagnostic | realized=unknown | 830 | 0.8133 | 0.8791 | 0.15021 | 0.00369 | 0.00097 | 0.00127 | 0.00106 | 0.00195 | 0.00103 |
| forward_real_kalshi | NBA | realized_margin_expost_diagnostic | realized=14plus | 902 | 0.8847 | 0.8922 | 0.10107 | -0.62135 | 0.00005 | -0.00017 | 0.00003 | -0.03997 | -0.00520 |
| forward_real_kalshi | NBA | realized_margin_expost_diagnostic | realized=4_8.5 | 986 | 0.8702 | 0.8546 | 0.10269 | -0.56837 | -0.00036 | -0.00108 | -0.00043 | -0.04016 | -0.00681 |
| forward_real_kalshi | NBA | realized_margin_expost_diagnostic | realized=9_13.5 | 563 | 0.8952 | 0.8865 | 0.09128 | -0.71082 | -0.00030 | -0.00079 | -0.00032 | -0.04949 | -0.00804 |
| forward_real_kalshi | NBA | realized_margin_expost_diagnostic | realized=lt4 | 273 | 0.8571 | 0.8794 | 0.12195 | -0.61105 | 0.00005 | 0.00039 | 0.00016 | -0.03195 | -0.00232 |
| forward_real_kalshi | NBA | realized_margin_expost_diagnostic | realized=unknown | 634 | 0.8297 | 0.8871 | 0.14231 | 0.00304 | 0.00076 | 0.00113 | 0.00087 | 0.00163 | 0.00086 |
| forward_real_kalshi | NFL | realized_margin_expost_diagnostic | realized=4_8.5 | 111 | 0.9550 | 0.8682 | 0.05231 | -0.01341 | -0.00159 | -0.00335 | -0.00216 | -0.00470 | -0.00213 |
| forward_real_kalshi | NFL | realized_margin_expost_diagnostic | realized=unknown | 140 | 0.7571 | 0.8544 | 0.18562 | 0.00671 | 0.00162 | 0.00218 | 0.00188 | 0.00342 | 0.00178 |
| forward_real_kalshi | NHL | realized_margin_expost_diagnostic | realized=4_8.5 | 190 | 0.8737 | 0.8526 | 0.10205 | -0.71919 | -0.00041 | -0.00102 | -0.00055 | -0.05959 | -0.01329 |
| forward_real_kalshi | NHL | realized_margin_expost_diagnostic | realized=lt4 | 658 | 0.8480 | 0.8490 | 0.12218 | -0.63666 | -0.00010 | -0.00030 | -0.00010 | -0.04195 | -0.00673 |

## Promotion gate (hardened)

PROMOTE only if ALL: forward_n >= 50 AND forward_wins >= 3 AND forward_losses >= 3; walk-forward OOS min(game,date)-clustered t >= 2.0 AND forward min(game,date)-clustered t >= 3.0; forward Bonferroni p < 0.05; forward BH q < 0.05; forward Brier delta vs ask > 0; positive EV after fee in both; sport not NCAAB; real market asks only (synthetic/p0 baselines capped at SHADOW).

Candidates evaluated: 1420; status counts: {"REJECT": 1417, "SHADOW": 3}

| status | segment | sport | rule | WF n | WF EV | WF min t | Fwd n | Fwd W/L | Fwd EV | Fwd min t | Bonf p | BH q | Fwd Brier delta | reasons |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SHADOW | side=NO | ALL | ens_shrink|edge>0.00 | 23171 | 0.0358 | 5.17 | 68 | 65/3 | 0.1057 | 2.73 | 1.0000 | 0.4437 | -0.00115 | forward min clustered t 2.734 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00115 <= 0 |
| SHADOW | side=NO | NBA | ens_shrink|edge>0.00 | 20522 | 0.0150 | 2.11 | 68 | 65/3 | 0.1057 | 2.73 | 1.0000 | 0.4437 | -0.00594 | forward min clustered t 2.734 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00594 <= 0 |
| SHADOW | side=NO | ALL | torch_resid|edge>0.02 | 30726 | 0.0261 | 4.78 | 85 | 81/4 | 0.1035 | 2.61 | 1.0000 | 0.2217 | -0.11993 | forward min clustered t 2.608 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.11993 <= 0 |
| REJECT | blowout=4_8.5 | ALL | xgboost_cuda|edge>0.00 | 34540 | 0.0146 | 3.92 | 12 | 12/0 | 0.1363 | 95.16 | 0.0000 | 0.0000 | -0.00008 | forward_n 12 < 50; forward_losses 0 < 3; forward Brier delta vs ask -8e-05 <= 0 |
| REJECT | blowout=4_8.5 | NCAAB | xgboost_cuda|edge>0.00 | 139 | -0.0669 | -1.91 | 12 | 12/0 | 0.1363 | 95.16 | 0.0000 | 0.0000 | -0.00008 | forward_n 12 < 50; forward_losses 0 < 3; wf min clustered t -1.914 < 2.0; forward Brier delta vs ask -8e-05 <= 0; wf EV after fee <= 0; NCAAB shadow-only |
| REJECT | blowout=4_8.5|side=NO | ALL | xgboost_cuda|edge>0.00 | 15048 | 0.0087 | 1.19 | 10 | 10/0 | 0.1354 | 87.23 | 0.0000 | 0.0000 | -0.00037 | forward_n 10 < 50; forward_losses 0 < 3; wf min clustered t 1.193 < 2.0; forward Brier delta vs ask -0.00037 <= 0 |
| REJECT | all | ALL | ens_shrink|edge>0.02 | 8466 | 0.0896 | 10.87 | 6 | 6/0 | 0.3145 | 64.42 | 0.1710 | 0.0023 | -0.00103 | forward_n 6 < 50; forward_losses 0 < 3; forward Bonferroni p >= 0.05; forward Brier delta vs ask -0.00103 <= 0 |
| REJECT | all | NBA | ens_shrink|edge>0.02 | 7265 | 0.0629 | 8.25 | 6 | 6/0 | 0.3145 | 64.42 | 0.1710 | 0.0023 | -0.00597 | forward_n 6 < 50; forward_losses 0 < 3; forward Bonferroni p >= 0.05; forward Brier delta vs ask -0.00597 <= 0 |
| REJECT | side=NO | ALL | ensemble|edge>0.02 | 15747 | 0.0455 | 5.08 | 26 | 26/0 | 0.2193 | 38.74 | 0.0269 | 0.0007 | -0.00841 | forward_n 26 < 50; forward_losses 0 < 3; forward Brier delta vs ask -0.00841 <= 0 |
| REJECT | side=NO | NBA | ensemble|edge>0.02 | 13256 | 0.0154 | 1.65 | 26 | 26/0 | 0.2193 | 38.74 | 0.0269 | 0.0007 | -0.04434 | forward_n 26 < 50; forward_losses 0 < 3; wf min clustered t 1.654 < 2.0; forward Brier delta vs ask -0.04434 <= 0 |
| REJECT | ceiling_no_ask80plus | ALL | ensemble|edge>0.02 | 1484 | 0.0207 | 1.78 | 12 | 12/0 | 0.1737 | 32.49 | 0.0455 | 0.0008 | -0.01125 | forward_n 12 < 50; forward_losses 0 < 3; wf min clustered t 1.779 < 2.0; forward Brier delta vs ask -0.01125 <= 0 |
| REJECT | ceiling_no_ask80plus | NBA | ensemble|edge>0.02 | 1481 | 0.0204 | 1.75 | 12 | 12/0 | 0.1737 | 32.49 | 0.0455 | 0.0008 | -0.04709 | forward_n 12 < 50; forward_losses 0 < 3; wf min clustered t 1.749 < 2.0; forward Brier delta vs ask -0.04709 <= 0 |
| REJECT | side=NO | NCAAB | torch_resid|edge>0.02 | 1041 | 0.0916 | 5.55 | 12 | 12/0 | 0.1931 | 8.36 | 0.2850 | 0.0035 | -0.00033 | forward_n 12 < 50; forward_losses 0 < 3; forward Bonferroni p >= 0.05; forward Brier delta vs ask -0.00033 <= 0; NCAAB shadow-only |
| REJECT | all | ALL | ensemble|edge>0.02 | 42816 | 0.0468 | 12.27 | 49 | 46/3 | 0.1419 | 2.64 | 1.0000 | 0.4437 | -0.00727 | forward_n 49 < 50; forward min clustered t 2.644 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00727 <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | all | NBA | ensemble|edge>0.02 | 39813 | 0.0368 | 9.86 | 49 | 46/3 | 0.1419 | 2.64 | 1.0000 | 0.4437 | -0.04053 | forward_n 49 < 50; forward min clustered t 2.644 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.04053 <= 0 |
| REJECT | side=NO | ALL | ensemble|edge>0.00 | 46881 | 0.0197 | 4.56 | 73 | 69/4 | 0.0887 | 1.85 | 1.0000 | 0.7505 | -0.00841 | forward min clustered t 1.853 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00841 <= 0 |
| REJECT | side=NO | NBA | torch_resid|edge>0.02 | 24574 | 0.0077 | 1.24 | 73 | 69/4 | 0.0887 | 1.85 | 1.0000 | 0.7505 | -0.64434 | wf min clustered t 1.241 < 2.0; forward min clustered t 1.853 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.64434 <= 0 |
| REJECT | side=NO | NBA | ensemble|edge>0.00 | 43120 | 0.0089 | 2.03 | 73 | 69/4 | 0.0887 | 1.85 | 1.0000 | 0.7505 | -0.04434 | forward min clustered t 1.853 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.04434 <= 0 |
| REJECT | side=NO | NBA | torch_resid|edge>0.00 | 66956 | -0.0006 | -0.18 | 79 | 75/4 | 0.0834 | 1.82 | 1.0000 | 0.7505 | -0.64434 | wf min clustered t -0.179 < 2.0; forward min clustered t 1.823 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.64434 <= 0; wf EV after fee <= 0 |
| REJECT | blowout=lt4|side=YES | ALL | torch_resid|edge>0.00 | 26931 | 0.0138 | 3.28 | 270 | 263/7 | 0.0109 | 1.26 | 1.0000 | 0.8553 | 0.00038 | forward min clustered t 1.26 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05 |
| REJECT | blowout=lt4|side=YES | NCAAB | torch_resid|edge>0.00 | 118 | -0.0375 | -0.84 | 270 | 263/7 | 0.0109 | 1.26 | 1.0000 | 0.8553 | 0.00038 | wf min clustered t -0.845 < 2.0; forward min clustered t 1.26 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; wf EV after fee <= 0; NCAAB shadow-only |
| REJECT | ceiling_no_ask80plus | ALL | ens_shrink|edge>0.00 | 4653 | 0.0134 | 1.98 | 54 | 51/3 | 0.0661 | 1.25 | 1.0000 | 1.0000 | -0.00134 | wf min clustered t 1.976 < 2.0; forward min clustered t 1.245 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00134 <= 0 |
| REJECT | ceiling_no_ask80plus | NBA | ens_shrink|edge>0.00 | 4645 | 0.0131 | 1.94 | 54 | 51/3 | 0.0661 | 1.25 | 1.0000 | 1.0000 | -0.00561 | wf min clustered t 1.935 < 2.0; forward min clustered t 1.245 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00561 <= 0 |
| REJECT | ceiling_no_ask80plus | ALL | torch_resid|edge>0.02 | 5063 | 0.0107 | 1.65 | 66 | 62/4 | 0.0589 | 1.09 | 1.0000 | 1.0000 | -0.16699 | wf min clustered t 1.653 < 2.0; forward min clustered t 1.092 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.16699 <= 0 |
| REJECT | side=YES | ALL | xgboost_cuda|edge>0.02 | 30742 | 0.0409 | 11.88 | 518 | 426/92 | 0.0145 | 0.97 | 1.0000 | 1.0000 | 0.00011 | forward min clustered t 0.972 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | side=YES | NBA | xgboost_cuda|edge>0.02 | 29763 | 0.0417 | 11.92 | 517 | 425/92 | 0.0139 | 0.93 | 1.0000 | 1.0000 | -0.00097 | forward min clustered t 0.931 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00097 <= 0 |
| REJECT | all | ALL | ens_shrink|edge>0.00 | 76929 | 0.0345 | 13.90 | 136 | 123/13 | 0.0405 | 0.84 | 1.0000 | 1.0000 | -0.00103 | forward min clustered t 0.837 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00103 <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | all | NBA | ens_shrink|edge>0.00 | 66515 | 0.0287 | 10.88 | 136 | 123/13 | 0.0405 | 0.84 | 1.0000 | 1.0000 | -0.00597 | forward min clustered t 0.837 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00597 <= 0 |
| REJECT | all | NBA | torch_resid|edge>0.00 | 138229 | 0.0093 | 5.01 | 150 | 136/14 | 0.0337 | 0.83 | 1.0000 | 1.0000 | -0.59819 | forward min clustered t 0.827 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.59819 <= 0 |
| REJECT | ceiling_no_ask80plus | NBA | torch_resid|edge>0.00 | 23344 | -0.0005 | -0.15 | 65 | 61/4 | 0.0457 | 0.77 | 1.0000 | 1.0000 | -0.69534 | wf min clustered t -0.155 < 2.0; forward min clustered t 0.769 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.69534 <= 0; wf EV after fee <= 0 |
| REJECT | all | NBA | ensemble|edge>0.00 | 106979 | 0.0187 | 9.40 | 142 | 128/14 | 0.0339 | 0.76 | 1.0000 | 1.0000 | -0.04053 | forward min clustered t 0.763 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.04053 <= 0 |
| REJECT | all | NBA | torch_resid|edge>0.02 | 63100 | 0.0224 | 8.26 | 141 | 127/14 | 0.0340 | 0.76 | 1.0000 | 1.0000 | -0.59819 | forward min clustered t 0.76 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.59819 <= 0 |
| REJECT | ceiling_no_ask80plus | ALL | ensemble|edge>0.00 | 10123 | 0.0085 | 1.85 | 59 | 55/4 | 0.0485 | 0.75 | 1.0000 | 1.0000 | -0.01125 | wf min clustered t 1.85 < 2.0; forward min clustered t 0.751 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.01125 <= 0 |
| REJECT | ceiling_no_ask80plus | NBA | torch_resid|edge>0.02 | 5032 | 0.0105 | 1.61 | 59 | 55/4 | 0.0485 | 0.75 | 1.0000 | 1.0000 | -0.69534 | wf min clustered t 1.615 < 2.0; forward min clustered t 0.751 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.69534 <= 0 |
| REJECT | ceiling_no_ask80plus | NBA | ensemble|edge>0.00 | 10110 | 0.0083 | 1.80 | 59 | 55/4 | 0.0485 | 0.75 | 1.0000 | 1.0000 | -0.04709 | wf min clustered t 1.802 < 2.0; forward min clustered t 0.751 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.04709 <= 0 |
| REJECT | blowout=lt4 | ALL | torch_resid|edge>0.00 | 47598 | 0.0089 | 2.75 | 398 | 388/10 | 0.0060 | 0.68 | 1.0000 | 1.0000 | 0.00011 | forward min clustered t 0.676 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05 |
| REJECT | blowout=lt4 | NCAAB | torch_resid|edge>0.00 | 405 | -0.0334 | -1.80 | 398 | 388/10 | 0.0060 | 0.68 | 1.0000 | 1.0000 | 0.00011 | wf min clustered t -1.804 < 2.0; forward min clustered t 0.676 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; wf EV after fee <= 0; NCAAB shadow-only |
| REJECT | side=YES | ALL | ensemble|edge>0.02 | 27069 | 0.0475 | 13.55 | 23 | 20/3 | 0.0544 | 0.55 | 1.0000 | 1.0000 | -0.00544 | forward_n 23 < 50; forward min clustered t 0.545 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00544 <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | side=YES | NBA | ensemble|edge>0.02 | 26557 | 0.0475 | 13.34 | 23 | 20/3 | 0.0544 | 0.55 | 1.0000 | 1.0000 | -0.03439 | forward_n 23 < 50; forward min clustered t 0.545 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.03439 <= 0 |
| REJECT | blowout=9_13.5|side=NO | ALL | xgboost_cuda|edge>0.00 | 10469 | -0.0033 | -0.37 | 13 | 12/1 | 0.0438 | 0.53 | 1.0000 | 1.0000 | -0.00005 | forward_n 13 < 50; forward_losses 1 < 3; wf min clustered t -0.369 < 2.0; forward min clustered t 0.532 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -5e-05 <= 0; wf EV after fee < |
| REJECT | floor_yes_ask80plus | ALL | ensemble|edge>0.02 | 14564 | 0.0469 | 17.02 | 17 | 15/2 | 0.0374 | 0.49 | 1.0000 | 1.0000 | -0.00767 | forward_n 17 < 50; forward_losses 2 < 3; forward min clustered t 0.486 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00767 <= 0; synthetic/p0 baseline prices in selection -> cap |
| REJECT | floor_yes_ask80plus | NBA | ensemble|edge>0.02 | 14110 | 0.0469 | 16.95 | 17 | 15/2 | 0.0374 | 0.49 | 1.0000 | 1.0000 | -0.03343 | forward_n 17 < 50; forward_losses 2 < 3; forward min clustered t 0.486 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.03343 <= 0 |
| REJECT | blowout=14plus|side=YES | ALL | xgboost_cuda|edge>0.00 | 10558 | 0.0238 | 3.98 | 13 | 12/1 | 0.0400 | 0.46 | 1.0000 | 1.0000 | -0.00012 | forward_n 13 < 50; forward_losses 1 < 3; forward min clustered t 0.46 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00012 <= 0 |
| REJECT | blowout=4_8.5 | ALL | torch_resid|edge>0.00 | 50485 | 0.0112 | 3.60 | 242 | 234/8 | 0.0066 | 0.44 | 1.0000 | 1.0000 | -0.00002 | forward min clustered t 0.442 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -2e-05 <= 0 |
| REJECT | blowout=4_8.5 | NCAAB | torch_resid|edge>0.00 | 184 | -0.0316 | -1.03 | 242 | 234/8 | 0.0066 | 0.44 | 1.0000 | 1.0000 | -0.00002 | wf min clustered t -1.033 < 2.0; forward min clustered t 0.442 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -2e-05 <= 0; wf EV after fee <= 0; NCAAB shadow-only |
| REJECT | blowout=4_8.5|side=YES | ALL | torch_resid|edge>0.00 | 25120 | 0.0090 | 2.07 | 240 | 232/8 | 0.0065 | 0.43 | 1.0000 | 1.0000 | 0.00033 | forward min clustered t 0.431 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05 |
| REJECT | blowout=4_8.5|side=YES | NCAAB | torch_resid|edge>0.00 | 94 | -0.0249 | -0.71 | 240 | 232/8 | 0.0065 | 0.43 | 1.0000 | 1.0000 | 0.00033 | wf min clustered t -0.71 < 2.0; forward min clustered t 0.431 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; wf EV after fee <= 0; NCAAB shadow-only |
| REJECT | prot=non_prot | ALL | lightgbm_cpu|edge>0.00 | 73557 | 0.0165 | 5.44 | 295 | 224/71 | 0.0039 | 0.16 | 1.0000 | 1.0000 | -0.00069 | forward min clustered t 0.158 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00069 <= 0 |
| REJECT | prot=non_prot | NBA | lightgbm_cpu|edge>0.00 | 71709 | 0.0131 | 4.41 | 295 | 224/71 | 0.0039 | 0.16 | 1.0000 | 1.0000 | -0.00069 | forward min clustered t 0.158 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00069 <= 0 |
| REJECT | prot=non_prot | ALL | xgboost_cuda|edge>0.02 | 30769 | 0.0231 | 5.04 | 334 | 247/87 | 0.0024 | 0.10 | 1.0000 | 1.0000 | -0.00185 | forward min clustered t 0.104 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00185 <= 0 |
| REJECT | prot=non_prot | NBA | xgboost_cuda|edge>0.02 | 30109 | 0.0215 | 4.77 | 334 | 247/87 | 0.0024 | 0.10 | 1.0000 | 1.0000 | -0.00199 | forward min clustered t 0.104 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00199 <= 0 |
| REJECT | prot=non_prot | ALL | lightgbm_cpu|edge>0.02 | 29811 | 0.0305 | 6.27 | 45 | 33/12 | 0.0062 | 0.10 | 1.0000 | 1.0000 | -0.00069 | forward_n 45 < 50; forward min clustered t 0.098 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00069 <= 0 |
| REJECT | prot=non_prot | NBA | lightgbm_cpu|edge>0.02 | 28947 | 0.0251 | 5.24 | 45 | 33/12 | 0.0062 | 0.10 | 1.0000 | 1.0000 | -0.00069 | forward_n 45 < 50; forward min clustered t 0.098 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00069 <= 0 |
| REJECT | side=YES | ALL | catboost_gpu|edge>0.00 | 79074 | 0.0207 | 8.90 | 705 | 584/121 | 0.0014 | 0.08 | 1.0000 | 1.0000 | 0.00021 | forward min clustered t 0.084 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | side=YES | NBA | catboost_gpu|edge>0.00 | 64481 | 0.0209 | 7.92 | 705 | 584/121 | 0.0014 | 0.08 | 1.0000 | 1.0000 | -0.00042 | forward min clustered t 0.084 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00042 <= 0 |
| REJECT | all | ALL | ensemble|edge>0.00 | 127108 | 0.0221 | 12.01 | 185 | 158/27 | 0.0028 | 0.07 | 1.0000 | 1.0000 | -0.00727 | forward min clustered t 0.072 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00727 <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | all | ALL | xgboost_cuda|edge>0.02 | 47507 | 0.0307 | 9.62 | 606 | 483/123 | 0.0001 | 0.01 | 1.0000 | 1.0000 | -0.00018 | forward min clustered t 0.006 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00018 <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | all | ALL | lightgbm_cpu|edge>0.02 | 45237 | 0.0354 | 10.21 | 54 | 40/14 | -0.0026 | -0.05 | 1.0000 | 1.0000 | -0.00010 | forward min clustered t -0.047 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.0001 <= 0; forward EV after fee <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |
| REJECT | all | NBA | lightgbm_cpu|edge>0.02 | 43182 | 0.0316 | 8.99 | 54 | 40/14 | -0.0026 | -0.05 | 1.0000 | 1.0000 | -0.00041 | forward min clustered t -0.047 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward Brier delta vs ask -0.00041 <= 0; forward EV after fee <= 0 |
| REJECT | side=YES | ALL | catboost_gpu|edge>0.02 | 23278 | 0.0438 | 10.72 | 255 | 198/57 | -0.0026 | -0.10 | 1.0000 | 1.0000 | 0.00021 | forward min clustered t -0.105 < 3.0; forward Bonferroni p >= 0.05; forward BH q >= 0.05; forward EV after fee <= 0; synthetic/p0 baseline prices in selection -> capped at SHADOW |

## Stage B - Floor-Test Grid (payout derived from each ticket combined leg price; Kalshi fee included)

Feasible ticket configs: 315; infeasible target/floor combos: 35.

| target | floor | regime | df | stress | legs | gross mult | net mult (hc .90) | p_win | indep true | corr uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | 0.7 | div_props_core | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.00857 | 0.00738 | 1.161 | -0.6350 | 0.0000 |
| 50 | 0.7 | div_props_core | inf | -0.06 | 11 | 50.57 | 42.59 | 0.00302 | 0.00738 | 0.410 | -0.8712 | 0.0000 |
| 50 | 0.7 | div_props_core | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.03377 | 0.01977 | 1.708 | 0.4384 | 0.0105 |
| 50 | 0.7 | div_props_core | inf | 0.0 | 11 | 50.57 | 42.59 | 0.01663 | 0.01977 | 0.841 | -0.2915 | 0.0000 |
| 50 | 0.7 | mixed_props_team | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.01109 | 0.00738 | 1.503 | -0.5277 | 0.0000 |
| 50 | 0.7 | mixed_props_team | inf | -0.06 | 11 | 50.57 | 42.59 | 0.01260 | 0.00738 | 1.708 | -0.4633 | 0.0000 |
| 50 | 0.7 | mixed_props_team | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.03427 | 0.01977 | 1.733 | 0.4599 | 0.0111 |
| 50 | 0.7 | mixed_props_team | inf | 0.0 | 11 | 50.57 | 42.59 | 0.01865 | 0.01977 | 0.943 | -0.2057 | 0.0000 |
| 50 | 0.7 | mlb_team_2pg | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.02167 | 0.00738 | 2.937 | -0.0769 | 0.0000 |
| 50 | 0.7 | mlb_team_2pg | inf | -0.06 | 11 | 50.57 | 42.59 | 0.01109 | 0.00738 | 1.503 | -0.5277 | 0.0000 |
| 50 | 0.7 | mlb_team_2pg | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.04284 | 0.01977 | 2.167 | 0.8248 | 0.0198 |
| 50 | 0.7 | mlb_team_2pg | inf | 0.0 | 11 | 50.57 | 42.59 | 0.03024 | 0.01977 | 1.529 | 0.2881 | 0.0069 |
| 50 | 0.7 | nba_only_div | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.01311 | 0.00738 | 1.776 | -0.4418 | 0.0000 |
| 50 | 0.7 | nba_only_div | inf | -0.06 | 11 | 50.57 | 42.59 | 0.00806 | 0.00738 | 1.093 | -0.6565 | 0.0000 |
| 50 | 0.7 | nba_only_div | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.03427 | 0.01977 | 1.733 | 0.4599 | 0.0111 |
| 50 | 0.7 | nba_only_div | inf | 0.0 | 11 | 50.57 | 42.59 | 0.02319 | 0.01977 | 1.173 | -0.0125 | 0.0000 |
| 50 | 0.7 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.00958 | 0.00738 | 1.298 | -0.5921 | 0.0000 |
| 50 | 0.7 | ncaab_team_2pg_shadow | inf | -0.06 | 11 | 50.57 | 42.59 | 0.00403 | 0.00738 | 0.546 | -0.8283 | 0.0000 |
| 50 | 0.7 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.03226 | 0.01977 | 1.631 | 0.3740 | 0.0090 |
| 50 | 0.7 | ncaab_team_2pg_shadow | inf | 0.0 | 11 | 50.57 | 42.59 | 0.01462 | 0.01977 | 0.739 | -0.3774 | 0.0000 |
| 50 | 0.7 | props_2pg_core | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.01361 | 0.00738 | 1.844 | -0.4204 | 0.0000 |
| 50 | 0.7 | props_2pg_core | inf | -0.06 | 11 | 50.57 | 42.59 | 0.00554 | 0.00738 | 0.751 | -0.7638 | 0.0000 |
| 50 | 0.7 | props_2pg_core | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.03831 | 0.01977 | 1.937 | 0.6316 | 0.0152 |
| 50 | 0.7 | props_2pg_core | inf | 0.0 | 11 | 50.57 | 42.59 | 0.01663 | 0.01977 | 0.841 | -0.2915 | 0.0000 |
| 50 | 0.7 | props_3pg_core | 3.0 | -0.06 | 11 | 50.57 | 42.59 | 0.01411 | 0.00738 | 1.913 | -0.3989 | 0.0000 |
| 50 | 0.7 | props_3pg_core | inf | -0.06 | 11 | 50.57 | 42.59 | 0.00504 | 0.00738 | 0.683 | -0.7853 | 0.0000 |
| 50 | 0.7 | props_3pg_core | 3.0 | 0.0 | 11 | 50.57 | 42.59 | 0.04032 | 0.01977 | 2.039 | 0.7175 | 0.0173 |
| 50 | 0.7 | props_3pg_core | inf | 0.0 | 11 | 50.57 | 42.59 | 0.01966 | 0.01977 | 0.994 | -0.1627 | 0.0000 |
| 50 | 0.75 | div_props_core | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01159 | 0.00554 | 2.091 | -0.4521 | 0.0000 |
| 50 | 0.75 | div_props_core | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00454 | 0.00554 | 0.818 | -0.7856 | 0.0000 |
| 50 | 0.75 | div_props_core | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.04839 | 0.01782 | 2.716 | 1.2868 | 0.0278 |
| 50 | 0.75 | div_props_core | inf | 0.0 | 14 | 56.12 | 47.26 | 0.01714 | 0.01782 | 0.962 | -0.1901 | 0.0000 |
| 50 | 0.75 | mixed_props_team | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01613 | 0.00554 | 2.909 | -0.2377 | 0.0000 |
| 50 | 0.75 | mixed_props_team | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00706 | 0.00554 | 1.273 | -0.6665 | 0.0000 |
| 50 | 0.75 | mixed_props_team | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.05847 | 0.01782 | 3.281 | 1.7633 | 0.0381 |
| 50 | 0.75 | mixed_props_team | inf | 0.0 | 14 | 56.12 | 47.26 | 0.02268 | 0.01782 | 1.273 | 0.0720 | 0.0016 |
| 50 | 0.75 | mlb_team_2pg | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01865 | 0.00554 | 3.363 | -0.1186 | 0.0000 |
| 50 | 0.75 | mlb_team_2pg | inf | -0.06 | 14 | 56.12 | 47.26 | 0.01109 | 0.00554 | 2.000 | -0.4759 | 0.0000 |
| 50 | 0.75 | mlb_team_2pg | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.06048 | 0.01782 | 3.394 | 1.8586 | 0.0402 |
| 50 | 0.75 | mlb_team_2pg | inf | 0.0 | 14 | 56.12 | 47.26 | 0.02823 | 0.01782 | 1.584 | 0.3340 | 0.0072 |
| 50 | 0.75 | nba_only_div | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01512 | 0.00554 | 2.727 | -0.2854 | 0.0000 |
| 50 | 0.75 | nba_only_div | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00353 | 0.00554 | 0.636 | -0.8333 | 0.0000 |
| 50 | 0.75 | nba_only_div | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.04536 | 0.01782 | 2.546 | 1.1439 | 0.0247 |
| 50 | 0.75 | nba_only_div | inf | 0.0 | 14 | 56.12 | 47.26 | 0.01915 | 0.01782 | 1.075 | -0.0948 | 0.0000 |
| 50 | 0.75 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.00806 | 0.00554 | 1.454 | -0.6189 | 0.0000 |
| 50 | 0.75 | ncaab_team_2pg_shadow | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00403 | 0.00554 | 0.727 | -0.8094 | 0.0000 |
| 50 | 0.75 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.04788 | 0.01782 | 2.687 | 1.2630 | 0.0273 |
| 50 | 0.75 | ncaab_team_2pg_shadow | inf | 0.0 | 14 | 56.12 | 47.26 | 0.01311 | 0.01782 | 0.736 | -0.3806 | 0.0000 |
| 50 | 0.75 | props_2pg_core | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01109 | 0.00554 | 2.000 | -0.4759 | 0.0000 |
| 50 | 0.75 | props_2pg_core | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00454 | 0.00554 | 0.818 | -0.7856 | 0.0000 |
| 50 | 0.75 | props_2pg_core | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.04889 | 0.01782 | 2.744 | 1.3107 | 0.0283 |
| 50 | 0.75 | props_2pg_core | inf | 0.0 | 14 | 56.12 | 47.26 | 0.02268 | 0.01782 | 1.273 | 0.0720 | 0.0016 |
| 50 | 0.75 | props_3pg_core | 3.0 | -0.06 | 14 | 56.12 | 47.26 | 0.01159 | 0.00554 | 2.091 | -0.4521 | 0.0000 |
| 50 | 0.75 | props_3pg_core | inf | -0.06 | 14 | 56.12 | 47.26 | 0.00302 | 0.00554 | 0.545 | -0.8571 | 0.0000 |
| 50 | 0.75 | props_3pg_core | 3.0 | 0.0 | 14 | 56.12 | 47.26 | 0.04083 | 0.01782 | 2.291 | 0.9295 | 0.0201 |
| 50 | 0.75 | props_3pg_core | inf | 0.0 | 14 | 56.12 | 47.26 | 0.01260 | 0.01782 | 0.707 | -0.4045 | 0.0000 |
| 50 | 0.8 | div_props_core | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02066 | 0.00443 | 4.667 | -0.0340 | 0.0000 |
| 50 | 0.8 | div_props_core | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00302 | 0.00443 | 0.683 | -0.8586 | 0.0000 |
| 50 | 0.8 | div_props_core | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.07762 | 0.01801 | 4.309 | 2.6285 | 0.0575 |
| 50 | 0.8 | div_props_core | inf | 0.0 | 18 | 55.51 | 46.75 | 0.01915 | 0.01801 | 1.063 | -0.1046 | 0.0000 |
| 50 | 0.8 | mixed_props_team | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02066 | 0.00443 | 4.667 | -0.0340 | 0.0000 |
| 50 | 0.8 | mixed_props_team | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00454 | 0.00443 | 1.024 | -0.7879 | 0.0000 |
| 50 | 0.8 | mixed_props_team | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.07762 | 0.01801 | 4.309 | 2.6285 | 0.0575 |
| 50 | 0.8 | mixed_props_team | inf | 0.0 | 18 | 55.51 | 46.75 | 0.01411 | 0.01801 | 0.783 | -0.3403 | 0.0000 |
| 50 | 0.8 | mlb_team_2pg | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02520 | 0.00443 | 5.692 | 0.1781 | 0.0039 |
| 50 | 0.8 | mlb_team_2pg | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00504 | 0.00443 | 1.138 | -0.7644 | 0.0000 |
| 50 | 0.8 | mlb_team_2pg | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.09425 | 0.01801 | 5.232 | 3.4061 | 0.0745 |
| 50 | 0.8 | mlb_team_2pg | inf | 0.0 | 18 | 55.51 | 46.75 | 0.03125 | 0.01801 | 1.735 | 0.4608 | 0.0101 |
| 50 | 0.8 | nba_only_div | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02066 | 0.00443 | 4.667 | -0.0340 | 0.0000 |
| 50 | 0.8 | nba_only_div | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00454 | 0.00443 | 1.024 | -0.7879 | 0.0000 |
| 50 | 0.8 | nba_only_div | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.06905 | 0.01801 | 3.833 | 2.2280 | 0.0487 |
| 50 | 0.8 | nba_only_div | inf | 0.0 | 18 | 55.51 | 46.75 | 0.02066 | 0.01801 | 1.147 | -0.0340 | 0.0000 |
| 50 | 0.8 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02419 | 0.00443 | 5.464 | 0.1310 | 0.0029 |
| 50 | 0.8 | ncaab_team_2pg_shadow | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00302 | 0.00443 | 0.683 | -0.8586 | 0.0000 |
| 50 | 0.8 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.07006 | 0.01801 | 3.889 | 2.2751 | 0.0497 |
| 50 | 0.8 | ncaab_team_2pg_shadow | inf | 0.0 | 18 | 55.51 | 46.75 | 0.00857 | 0.01801 | 0.476 | -0.5994 | 0.0000 |
| 50 | 0.8 | props_2pg_core | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.02218 | 0.00443 | 5.009 | 0.0367 | 0.0008 |
| 50 | 0.8 | props_2pg_core | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00252 | 0.00443 | 0.569 | -0.8822 | 0.0000 |
| 50 | 0.8 | props_2pg_core | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.07006 | 0.01801 | 3.889 | 2.2751 | 0.0497 |
| 50 | 0.8 | props_2pg_core | inf | 0.0 | 18 | 55.51 | 46.75 | 0.01865 | 0.01801 | 1.035 | -0.1282 | 0.0000 |
| 50 | 0.8 | props_3pg_core | 3.0 | -0.06 | 18 | 55.51 | 46.75 | 0.01361 | 0.00443 | 3.074 | -0.3638 | 0.0000 |
| 50 | 0.8 | props_3pg_core | inf | -0.06 | 18 | 55.51 | 46.75 | 0.00202 | 0.00443 | 0.455 | -0.9058 | 0.0000 |
| 50 | 0.8 | props_3pg_core | 3.0 | 0.0 | 18 | 55.51 | 46.75 | 0.07308 | 0.01801 | 4.057 | 2.4165 | 0.0528 |
| 50 | 0.8 | props_3pg_core | inf | 0.0 | 18 | 55.51 | 46.75 | 0.01815 | 0.01801 | 1.007 | -0.1518 | 0.0000 |
| 50 | 0.85 | div_props_core | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.03175 | 0.00276 | 11.511 | 0.5548 | 0.0116 |
| 50 | 0.85 | div_props_core | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00101 | 0.00276 | 0.365 | -0.9506 | 0.0000 |
| 50 | 0.85 | div_props_core | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.11290 | 0.01720 | 6.565 | 4.5282 | 0.0944 |
| 50 | 0.85 | div_props_core | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01714 | 0.01720 | 0.997 | -0.1609 | 0.0000 |
| 50 | 0.85 | mixed_props_team | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.02974 | 0.00276 | 10.780 | 0.4561 | 0.0095 |
| 50 | 0.85 | mixed_props_team | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00302 | 0.00276 | 1.096 | -0.8519 | 0.0000 |
| 50 | 0.85 | mixed_props_team | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.11391 | 0.01720 | 6.624 | 4.5775 | 0.0954 |
| 50 | 0.85 | mixed_props_team | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01764 | 0.01720 | 1.026 | -0.1362 | 0.0000 |
| 50 | 0.85 | mlb_team_2pg | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.03679 | 0.00276 | 13.338 | 0.8016 | 0.0167 |
| 50 | 0.85 | mlb_team_2pg | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00454 | 0.00276 | 1.645 | -0.7779 | 0.0000 |
| 50 | 0.85 | mlb_team_2pg | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.11391 | 0.01720 | 6.624 | 4.5775 | 0.0954 |
| 50 | 0.85 | mlb_team_2pg | inf | 0.0 | 25 | 58.15 | 48.96 | 0.02369 | 0.01720 | 1.377 | 0.1599 | 0.0033 |
| 50 | 0.85 | nba_only_div | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.03427 | 0.00276 | 12.425 | 0.6782 | 0.0141 |
| 50 | 0.85 | nba_only_div | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00353 | 0.00276 | 1.279 | -0.8272 | 0.0000 |
| 50 | 0.85 | nba_only_div | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.12954 | 0.01720 | 7.532 | 5.3426 | 0.1114 |
| 50 | 0.85 | nba_only_div | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01512 | 0.01720 | 0.879 | -0.2596 | 0.0000 |
| 50 | 0.85 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.03780 | 0.00276 | 13.704 | 0.8509 | 0.0177 |
| 50 | 0.85 | ncaab_team_2pg_shadow | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00151 | 0.00276 | 0.548 | -0.9260 | 0.0000 |
| 50 | 0.85 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.12248 | 0.01720 | 7.122 | 4.9971 | 0.1042 |
| 50 | 0.85 | ncaab_team_2pg_shadow | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01562 | 0.01720 | 0.908 | -0.2349 | 0.0000 |
| 50 | 0.85 | props_2pg_core | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.02974 | 0.00276 | 10.780 | 0.4561 | 0.0095 |
| 50 | 0.85 | props_2pg_core | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00151 | 0.00276 | 0.548 | -0.9260 | 0.0000 |
| 50 | 0.85 | props_2pg_core | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.13609 | 0.01720 | 7.913 | 5.6634 | 0.1181 |
| 50 | 0.85 | props_2pg_core | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01613 | 0.01720 | 0.938 | -0.2103 | 0.0000 |
| 50 | 0.85 | props_3pg_core | 3.0 | -0.06 | 25 | 58.15 | 48.96 | 0.03579 | 0.00276 | 12.973 | 0.7522 | 0.0157 |
| 50 | 0.85 | props_3pg_core | inf | -0.06 | 25 | 58.15 | 48.96 | 0.00353 | 0.00276 | 1.279 | -0.8272 | 0.0000 |
| 50 | 0.85 | props_3pg_core | 3.0 | 0.0 | 25 | 58.15 | 48.96 | 0.11189 | 0.01720 | 6.506 | 4.4788 | 0.0934 |
| 50 | 0.85 | props_3pg_core | inf | 0.0 | 25 | 58.15 | 48.96 | 0.01663 | 0.01720 | 0.967 | -0.1856 | 0.0000 |
| 50 | 0.9 | div_props_core | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05443 | 0.00133 | 41.046 | 1.5121 | 0.0335 |
| 50 | 0.9 | div_props_core | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00101 | 0.00133 | 0.760 | -0.9535 | 0.0000 |
| 50 | 0.9 | div_props_core | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.21825 | 0.01825 | 11.960 | 9.0718 | 0.2009 |
| 50 | 0.9 | div_props_core | inf | 0.0 | 38 | 54.80 | 46.15 | 0.01361 | 0.01825 | 0.746 | -0.3720 | 0.0000 |
| 50 | 0.9 | mixed_props_team | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05595 | 0.00133 | 42.186 | 1.5819 | 0.0350 |
| 50 | 0.9 | mixed_props_team | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00151 | 0.00133 | 1.140 | -0.9302 | 0.0000 |
| 50 | 0.9 | mixed_props_team | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.19960 | 0.01825 | 10.938 | 8.2112 | 0.1819 |
| 50 | 0.9 | mixed_props_team | inf | 0.0 | 38 | 54.80 | 46.15 | 0.01815 | 0.01825 | 0.994 | -0.1626 | 0.0000 |
| 50 | 0.9 | mlb_team_2pg | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05494 | 0.00133 | 41.426 | 1.5354 | 0.0340 |
| 50 | 0.9 | mlb_team_2pg | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00101 | 0.00133 | 0.760 | -0.9535 | 0.0000 |
| 50 | 0.9 | mlb_team_2pg | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.23034 | 0.01825 | 12.623 | 9.6301 | 0.2133 |
| 50 | 0.9 | mlb_team_2pg | inf | 0.0 | 38 | 54.80 | 46.15 | 0.02319 | 0.01825 | 1.271 | 0.0700 | 0.0015 |
| 50 | 0.9 | nba_only_div | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05393 | 0.00133 | 40.666 | 1.4889 | 0.0330 |
| 50 | 0.9 | nba_only_div | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00101 | 0.00133 | 0.760 | -0.9535 | 0.0000 |
| 50 | 0.9 | nba_only_div | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.20766 | 0.01825 | 11.380 | 8.5834 | 0.1901 |
| 50 | 0.9 | nba_only_div | inf | 0.0 | 38 | 54.80 | 46.15 | 0.02016 | 0.01825 | 1.105 | -0.0696 | 0.0000 |
| 50 | 0.9 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05242 | 0.00133 | 39.526 | 1.4191 | 0.0314 |
| 50 | 0.9 | ncaab_team_2pg_shadow | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00151 | 0.00133 | 1.140 | -0.9302 | 0.0000 |
| 50 | 0.9 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.21018 | 0.01825 | 11.518 | 8.6997 | 0.1927 |
| 50 | 0.9 | ncaab_team_2pg_shadow | inf | 0.0 | 38 | 54.80 | 46.15 | 0.01361 | 0.01825 | 0.746 | -0.3720 | 0.0000 |
| 50 | 0.9 | props_2pg_core | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05645 | 0.00133 | 42.566 | 1.6052 | 0.0355 |
| 50 | 0.9 | props_2pg_core | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00050 | 0.00133 | 0.380 | -0.9767 | 0.0000 |
| 50 | 0.9 | props_2pg_core | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.20262 | 0.01825 | 11.104 | 8.3508 | 0.1850 |
| 50 | 0.9 | props_2pg_core | inf | 0.0 | 38 | 54.80 | 46.15 | 0.01411 | 0.01825 | 0.773 | -0.3487 | 0.0000 |
| 50 | 0.9 | props_3pg_core | 3.0 | -0.06 | 38 | 54.80 | 46.15 | 0.05645 | 0.00133 | 42.566 | 1.6052 | 0.0355 |
| 50 | 0.9 | props_3pg_core | inf | -0.06 | 38 | 54.80 | 46.15 | 0.00151 | 0.00133 | 1.140 | -0.9302 | 0.0000 |
| 50 | 0.9 | props_3pg_core | 3.0 | 0.0 | 38 | 54.80 | 46.15 | 0.20464 | 0.01825 | 11.214 | 8.4438 | 0.1870 |
| 50 | 0.9 | props_3pg_core | inf | 0.0 | 38 | 54.80 | 46.15 | 0.01512 | 0.01825 | 0.829 | -0.3022 | 0.0000 |
| 100 | 0.7 | div_props_core | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00403 | 0.00302 | 1.334 | -0.6497 | 0.0000 |
| 100 | 0.7 | div_props_core | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00202 | 0.00302 | 0.667 | -0.8249 | 0.0000 |
| 100 | 0.7 | div_props_core | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.01714 | 0.00969 | 1.769 | 0.4887 | 0.0057 |
| 100 | 0.7 | div_props_core | inf | 0.0 | 13 | 103.21 | 86.87 | 0.01109 | 0.00969 | 1.145 | -0.0367 | 0.0000 |
| 100 | 0.7 | mixed_props_team | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00958 | 0.00302 | 3.169 | -0.1681 | 0.0000 |
| 100 | 0.7 | mixed_props_team | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00403 | 0.00302 | 1.334 | -0.6497 | 0.0000 |
| 100 | 0.7 | mixed_props_team | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.02319 | 0.00969 | 2.393 | 1.0141 | 0.0118 |
| 100 | 0.7 | mixed_props_team | inf | 0.0 | 13 | 103.21 | 86.87 | 0.01109 | 0.00969 | 1.145 | -0.0367 | 0.0000 |
| 100 | 0.7 | mlb_team_2pg | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00857 | 0.00302 | 2.835 | -0.2557 | 0.0000 |
| 100 | 0.7 | mlb_team_2pg | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00605 | 0.00302 | 2.001 | -0.4746 | 0.0000 |
| 100 | 0.7 | mlb_team_2pg | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.03024 | 0.00969 | 3.121 | 1.6271 | 0.0190 |
| 100 | 0.7 | mlb_team_2pg | inf | 0.0 | 13 | 103.21 | 86.87 | 0.01512 | 0.00969 | 1.561 | 0.3135 | 0.0037 |
| 100 | 0.7 | nba_only_div | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00655 | 0.00302 | 2.168 | -0.4308 | 0.0000 |
| 100 | 0.7 | nba_only_div | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00252 | 0.00302 | 0.834 | -0.7811 | 0.0000 |
| 100 | 0.7 | nba_only_div | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.02016 | 0.00969 | 2.081 | 0.7514 | 0.0088 |
| 100 | 0.7 | nba_only_div | inf | 0.0 | 13 | 103.21 | 86.87 | 0.00907 | 0.00969 | 0.936 | -0.2119 | 0.0000 |
| 100 | 0.7 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00353 | 0.00302 | 1.167 | -0.6935 | 0.0000 |
| 100 | 0.7 | ncaab_team_2pg_shadow | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00202 | 0.00302 | 0.667 | -0.8249 | 0.0000 |
| 100 | 0.7 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.01815 | 0.00969 | 1.873 | 0.5762 | 0.0067 |
| 100 | 0.7 | ncaab_team_2pg_shadow | inf | 0.0 | 13 | 103.21 | 86.87 | 0.00806 | 0.00969 | 0.832 | -0.2995 | 0.0000 |
| 100 | 0.7 | props_2pg_core | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00706 | 0.00302 | 2.335 | -0.3870 | 0.0000 |
| 100 | 0.7 | props_2pg_core | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00454 | 0.00302 | 1.501 | -0.6059 | 0.0000 |
| 100 | 0.7 | props_2pg_core | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.01663 | 0.00969 | 1.717 | 0.4449 | 0.0052 |
| 100 | 0.7 | props_2pg_core | inf | 0.0 | 13 | 103.21 | 86.87 | 0.01109 | 0.00969 | 1.145 | -0.0367 | 0.0000 |
| 100 | 0.7 | props_3pg_core | 3.0 | -0.06 | 13 | 103.21 | 86.87 | 0.00302 | 0.00302 | 1.001 | -0.7373 | 0.0000 |
| 100 | 0.7 | props_3pg_core | inf | -0.06 | 13 | 103.21 | 86.87 | 0.00151 | 0.00302 | 0.500 | -0.8686 | 0.0000 |
| 100 | 0.7 | props_3pg_core | 3.0 | 0.0 | 13 | 103.21 | 86.87 | 0.01663 | 0.00969 | 1.717 | 0.4449 | 0.0052 |
| 100 | 0.7 | props_3pg_core | inf | 0.0 | 13 | 103.21 | 86.87 | 0.01159 | 0.00969 | 1.196 | 0.0070 | 0.0001 |
| 100 | 0.8 | div_props_core | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01260 | 0.00179 | 7.023 | 0.1498 | 0.0017 |
| 100 | 0.8 | div_props_core | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00353 | 0.00179 | 1.966 | -0.6781 | 0.0000 |
| 100 | 0.8 | div_props_core | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.04839 | 0.00922 | 5.246 | 3.4153 | 0.0378 |
| 100 | 0.8 | div_props_core | inf | 0.0 | 21 | 108.42 | 91.25 | 0.00857 | 0.00922 | 0.929 | -0.2181 | 0.0000 |
| 100 | 0.8 | mixed_props_team | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01562 | 0.00179 | 8.709 | 0.4258 | 0.0047 |
| 100 | 0.8 | mixed_props_team | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00202 | 0.00179 | 1.124 | -0.8160 | 0.0000 |
| 100 | 0.8 | mixed_props_team | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.05544 | 0.00922 | 6.011 | 4.0592 | 0.0450 |
| 100 | 0.8 | mixed_props_team | inf | 0.0 | 21 | 108.42 | 91.25 | 0.01260 | 0.00922 | 1.366 | 0.1498 | 0.0017 |
| 100 | 0.8 | mlb_team_2pg | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.02218 | 0.00179 | 12.361 | 1.0237 | 0.0113 |
| 100 | 0.8 | mlb_team_2pg | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00353 | 0.00179 | 1.966 | -0.6781 | 0.0000 |
| 100 | 0.8 | mlb_team_2pg | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.06603 | 0.00922 | 7.159 | 5.0251 | 0.0557 |
| 100 | 0.8 | mlb_team_2pg | inf | 0.0 | 21 | 108.42 | 91.25 | 0.01865 | 0.00922 | 2.022 | 0.7017 | 0.0078 |
| 100 | 0.8 | nba_only_div | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01159 | 0.00179 | 6.461 | 0.0578 | 0.0006 |
| 100 | 0.8 | nba_only_div | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00353 | 0.00179 | 1.966 | -0.6781 | 0.0000 |
| 100 | 0.8 | nba_only_div | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.05091 | 0.00922 | 5.519 | 3.6453 | 0.0404 |
| 100 | 0.8 | nba_only_div | inf | 0.0 | 21 | 108.42 | 91.25 | 0.00857 | 0.00922 | 0.929 | -0.2181 | 0.0000 |
| 100 | 0.8 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01210 | 0.00179 | 6.742 | 0.1038 | 0.0011 |
| 100 | 0.8 | ncaab_team_2pg_shadow | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00101 | 0.00179 | 0.562 | -0.9080 | 0.0000 |
| 100 | 0.8 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.05645 | 0.00922 | 6.120 | 4.1512 | 0.0460 |
| 100 | 0.8 | ncaab_team_2pg_shadow | inf | 0.0 | 21 | 108.42 | 91.25 | 0.00806 | 0.00922 | 0.874 | -0.2641 | 0.0000 |
| 100 | 0.8 | props_2pg_core | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01159 | 0.00179 | 6.461 | 0.0578 | 0.0006 |
| 100 | 0.8 | props_2pg_core | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00000 | 0.00179 | 0.000 | -1.0000 | 0.0000 |
| 100 | 0.8 | props_2pg_core | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.04839 | 0.00922 | 5.246 | 3.4153 | 0.0378 |
| 100 | 0.8 | props_2pg_core | inf | 0.0 | 21 | 108.42 | 91.25 | 0.00605 | 0.00922 | 0.656 | -0.4481 | 0.0000 |
| 100 | 0.8 | props_3pg_core | 3.0 | -0.06 | 21 | 108.42 | 91.25 | 0.01109 | 0.00179 | 6.180 | 0.0118 | 0.0001 |
| 100 | 0.8 | props_3pg_core | inf | -0.06 | 21 | 108.42 | 91.25 | 0.00252 | 0.00179 | 1.405 | -0.7700 | 0.0000 |
| 100 | 0.8 | props_3pg_core | 3.0 | 0.0 | 21 | 108.42 | 91.25 | 0.05746 | 0.00922 | 6.230 | 4.2432 | 0.0470 |
| 100 | 0.8 | props_3pg_core | inf | 0.0 | 21 | 108.42 | 91.25 | 0.00857 | 0.00922 | 0.929 | -0.2181 | 0.0000 |
| 100 | 0.85 | div_props_core | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02621 | 0.00107 | 24.394 | 1.4571 | 0.0157 |
| 100 | 0.85 | div_props_core | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00151 | 0.00107 | 1.407 | -0.8582 | 0.0000 |
| 100 | 0.85 | div_props_core | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.09425 | 0.00898 | 10.499 | 7.8362 | 0.0845 |
| 100 | 0.85 | div_props_core | inf | 0.0 | 29 | 111.39 | 93.75 | 0.00554 | 0.00898 | 0.618 | -0.4802 | 0.0000 |
| 100 | 0.85 | mixed_props_team | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02066 | 0.00107 | 19.233 | 0.9373 | 0.0101 |
| 100 | 0.85 | mixed_props_team | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00101 | 0.00107 | 0.938 | -0.9055 | 0.0000 |
| 100 | 0.85 | mixed_props_team | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.09778 | 0.00898 | 10.892 | 8.1670 | 0.0881 |
| 100 | 0.85 | mixed_props_team | inf | 0.0 | 29 | 111.39 | 93.75 | 0.01260 | 0.00898 | 1.404 | 0.1813 | 0.0019 |
| 100 | 0.85 | mlb_team_2pg | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.03175 | 0.00107 | 29.554 | 1.9769 | 0.0213 |
| 100 | 0.85 | mlb_team_2pg | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00151 | 0.00107 | 1.407 | -0.8582 | 0.0000 |
| 100 | 0.85 | mlb_team_2pg | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.12903 | 0.00898 | 14.373 | 11.0966 | 0.1196 |
| 100 | 0.85 | mlb_team_2pg | inf | 0.0 | 29 | 111.39 | 93.75 | 0.01411 | 0.00898 | 1.572 | 0.3231 | 0.0035 |
| 100 | 0.85 | nba_only_div | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02520 | 0.00107 | 23.455 | 1.3626 | 0.0147 |
| 100 | 0.85 | nba_only_div | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00050 | 0.00107 | 0.469 | -0.9527 | 0.0000 |
| 100 | 0.85 | nba_only_div | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.09980 | 0.00898 | 11.117 | 8.3560 | 0.0901 |
| 100 | 0.85 | nba_only_div | inf | 0.0 | 29 | 111.39 | 93.75 | 0.00605 | 0.00898 | 0.674 | -0.4330 | 0.0000 |
| 100 | 0.85 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02470 | 0.00107 | 22.986 | 1.3154 | 0.0142 |
| 100 | 0.85 | ncaab_team_2pg_shadow | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00000 | 0.00107 | 0.000 | -1.0000 | 0.0000 |
| 100 | 0.85 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.10534 | 0.00898 | 11.734 | 8.8757 | 0.0957 |
| 100 | 0.85 | ncaab_team_2pg_shadow | inf | 0.0 | 29 | 111.39 | 93.75 | 0.01008 | 0.00898 | 1.123 | -0.0550 | 0.0000 |
| 100 | 0.85 | props_2pg_core | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02671 | 0.00107 | 24.863 | 1.5044 | 0.0162 |
| 100 | 0.85 | props_2pg_core | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00050 | 0.00107 | 0.469 | -0.9527 | 0.0000 |
| 100 | 0.85 | props_2pg_core | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.09778 | 0.00898 | 10.892 | 8.1670 | 0.0881 |
| 100 | 0.85 | props_2pg_core | inf | 0.0 | 29 | 111.39 | 93.75 | 0.01008 | 0.00898 | 1.123 | -0.0550 | 0.0000 |
| 100 | 0.85 | props_3pg_core | 3.0 | -0.06 | 29 | 111.39 | 93.75 | 0.02218 | 0.00107 | 20.641 | 1.0791 | 0.0116 |
| 100 | 0.85 | props_3pg_core | inf | -0.06 | 29 | 111.39 | 93.75 | 0.00202 | 0.00107 | 1.876 | -0.8110 | 0.0000 |
| 100 | 0.85 | props_3pg_core | 3.0 | 0.0 | 29 | 111.39 | 93.75 | 0.09980 | 0.00898 | 11.117 | 8.3560 | 0.0901 |
| 100 | 0.85 | props_3pg_core | inf | 0.0 | 29 | 111.39 | 93.75 | 0.00554 | 0.00898 | 0.618 | -0.4802 | 0.0000 |
| 100 | 0.9 | div_props_core | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04335 | 0.00047 | 93.040 | 2.7620 | 0.0322 |
| 100 | 0.9 | div_props_core | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00000 | 0.00047 | 0.000 | -1.0000 | 0.0000 |
| 100 | 0.9 | div_props_core | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.17691 | 0.00970 | 18.243 | 14.3543 | 0.1673 |
| 100 | 0.9 | div_props_core | inf | 0.0 | 44 | 103.12 | 86.79 | 0.00857 | 0.00970 | 0.884 | -0.2563 | 0.0000 |
| 100 | 0.9 | mixed_props_team | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04839 | 0.00047 | 103.858 | 3.1995 | 0.0373 |
| 100 | 0.9 | mixed_props_team | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00050 | 0.00047 | 1.082 | -0.9563 | 0.0000 |
| 100 | 0.9 | mixed_props_team | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.19657 | 0.00970 | 20.270 | 16.0603 | 0.1872 |
| 100 | 0.9 | mixed_props_team | inf | 0.0 | 44 | 103.12 | 86.79 | 0.01260 | 0.00970 | 1.299 | 0.0936 | 0.0011 |
| 100 | 0.9 | mlb_team_2pg | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04536 | 0.00047 | 97.367 | 2.9370 | 0.0342 |
| 100 | 0.9 | mlb_team_2pg | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00202 | 0.00047 | 4.327 | -0.8250 | 0.0000 |
| 100 | 0.9 | mlb_team_2pg | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.19405 | 0.00970 | 20.010 | 15.8416 | 0.1847 |
| 100 | 0.9 | mlb_team_2pg | inf | 0.0 | 44 | 103.12 | 86.79 | 0.01210 | 0.00970 | 1.247 | 0.0499 | 0.0006 |
| 100 | 0.9 | nba_only_div | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04839 | 0.00047 | 103.858 | 3.1995 | 0.0373 |
| 100 | 0.9 | nba_only_div | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00050 | 0.00047 | 1.082 | -0.9563 | 0.0000 |
| 100 | 0.9 | nba_only_div | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.18649 | 0.00970 | 19.230 | 15.1854 | 0.1770 |
| 100 | 0.9 | nba_only_div | inf | 0.0 | 44 | 103.12 | 86.79 | 0.01311 | 0.00970 | 1.351 | 0.1374 | 0.0016 |
| 100 | 0.9 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04940 | 0.00047 | 106.022 | 3.2869 | 0.0383 |
| 100 | 0.9 | ncaab_team_2pg_shadow | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00050 | 0.00047 | 1.082 | -0.9563 | 0.0000 |
| 100 | 0.9 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.16532 | 0.00970 | 17.047 | 13.3482 | 0.1556 |
| 100 | 0.9 | ncaab_team_2pg_shadow | inf | 0.0 | 44 | 103.12 | 86.79 | 0.00907 | 0.00970 | 0.935 | -0.2126 | 0.0000 |
| 100 | 0.9 | props_2pg_core | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04889 | 0.00047 | 104.940 | 3.2432 | 0.0378 |
| 100 | 0.9 | props_2pg_core | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00202 | 0.00047 | 4.327 | -0.8250 | 0.0000 |
| 100 | 0.9 | props_2pg_core | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.18347 | 0.00970 | 18.919 | 14.9230 | 0.1739 |
| 100 | 0.9 | props_2pg_core | inf | 0.0 | 44 | 103.12 | 86.79 | 0.00907 | 0.00970 | 0.935 | -0.2126 | 0.0000 |
| 100 | 0.9 | props_3pg_core | 3.0 | -0.06 | 44 | 103.12 | 86.79 | 0.04889 | 0.00047 | 104.940 | 3.2432 | 0.0378 |
| 100 | 0.9 | props_3pg_core | inf | -0.06 | 44 | 103.12 | 86.79 | 0.00000 | 0.00047 | 0.000 | -1.0000 | 0.0000 |
| 100 | 0.9 | props_3pg_core | 3.0 | 0.0 | 44 | 103.12 | 86.79 | 0.18548 | 0.00970 | 19.127 | 15.0979 | 0.1760 |
| 100 | 0.9 | props_3pg_core | inf | 0.0 | 44 | 103.12 | 86.79 | 0.00806 | 0.00970 | 0.832 | -0.3001 | 0.0000 |
| 250 | 0.7 | div_props_core | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00151 | 0.00079 | 1.909 | -0.6172 | 0.0000 |
| 250 | 0.7 | div_props_core | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00151 | 0.00079 | 1.909 | -0.6172 | 0.0000 |
| 250 | 0.7 | div_props_core | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.01059 | 0.00332 | 3.185 | 1.6796 | 0.0067 |
| 250 | 0.7 | div_props_core | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00302 | 0.00332 | 0.910 | -0.2344 | 0.0000 |
| 250 | 0.7 | mixed_props_team | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00101 | 0.00079 | 1.272 | -0.7448 | 0.0000 |
| 250 | 0.7 | mixed_props_team | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00101 | 0.00079 | 1.272 | -0.7448 | 0.0000 |
| 250 | 0.7 | mixed_props_team | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.00857 | 0.00332 | 2.578 | 1.1692 | 0.0046 |
| 250 | 0.7 | mixed_props_team | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00202 | 0.00332 | 0.607 | -0.4896 | 0.0000 |
| 250 | 0.7 | mlb_team_2pg | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00454 | 0.00079 | 5.726 | 0.1484 | 0.0006 |
| 250 | 0.7 | mlb_team_2pg | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00252 | 0.00079 | 3.181 | -0.3620 | 0.0000 |
| 250 | 0.7 | mlb_team_2pg | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.01663 | 0.00332 | 5.005 | 3.2107 | 0.0127 |
| 250 | 0.7 | mlb_team_2pg | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00958 | 0.00332 | 2.882 | 1.4244 | 0.0056 |
| 250 | 0.7 | nba_only_div | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00302 | 0.00079 | 3.817 | -0.2344 | 0.0000 |
| 250 | 0.7 | nba_only_div | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00050 | 0.00079 | 0.636 | -0.8724 | 0.0000 |
| 250 | 0.7 | nba_only_div | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.00958 | 0.00332 | 2.882 | 1.4244 | 0.0056 |
| 250 | 0.7 | nba_only_div | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00302 | 0.00332 | 0.910 | -0.2344 | 0.0000 |
| 250 | 0.7 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00101 | 0.00079 | 1.272 | -0.7448 | 0.0000 |
| 250 | 0.7 | ncaab_team_2pg_shadow | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00050 | 0.00079 | 0.636 | -0.8724 | 0.0000 |
| 250 | 0.7 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.00907 | 0.00332 | 2.730 | 1.2968 | 0.0051 |
| 250 | 0.7 | ncaab_team_2pg_shadow | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00403 | 0.00332 | 1.213 | 0.0208 | 0.0001 |
| 250 | 0.7 | props_2pg_core | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00151 | 0.00079 | 1.909 | -0.6172 | 0.0000 |
| 250 | 0.7 | props_2pg_core | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00000 | 0.00079 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.7 | props_2pg_core | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.01159 | 0.00332 | 3.488 | 1.9347 | 0.0077 |
| 250 | 0.7 | props_2pg_core | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00302 | 0.00332 | 0.910 | -0.2344 | 0.0000 |
| 250 | 0.7 | props_3pg_core | 3.0 | -0.06 | 16 | 300.91 | 253.15 | 0.00202 | 0.00079 | 2.545 | -0.4896 | 0.0000 |
| 250 | 0.7 | props_3pg_core | inf | -0.06 | 16 | 300.91 | 253.15 | 0.00000 | 0.00079 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.7 | props_3pg_core | 3.0 | 0.0 | 16 | 300.91 | 253.15 | 0.01059 | 0.00332 | 3.185 | 1.6796 | 0.0067 |
| 250 | 0.7 | props_3pg_core | inf | 0.0 | 16 | 300.91 | 253.15 | 0.00151 | 0.00332 | 0.455 | -0.6172 | 0.0000 |
| 250 | 0.8 | div_props_core | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00958 | 0.00054 | 17.800 | 1.1327 | 0.0051 |
| 250 | 0.8 | div_props_core | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00000 | 0.00054 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.8 | div_props_core | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.04032 | 0.00378 | 10.673 | 7.9798 | 0.0360 |
| 250 | 0.8 | div_props_core | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00302 | 0.00378 | 0.800 | -0.3265 | 0.0000 |
| 250 | 0.8 | mixed_props_team | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00806 | 0.00054 | 14.989 | 0.7960 | 0.0036 |
| 250 | 0.8 | mixed_props_team | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00101 | 0.00054 | 1.874 | -0.7755 | 0.0000 |
| 250 | 0.8 | mixed_props_team | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.03427 | 0.00378 | 9.072 | 6.6328 | 0.0299 |
| 250 | 0.8 | mixed_props_team | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00454 | 0.00378 | 1.201 | 0.0102 | 0.0001 |
| 250 | 0.8 | mlb_team_2pg | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.01311 | 0.00054 | 24.358 | 1.9184 | 0.0086 |
| 250 | 0.8 | mlb_team_2pg | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00101 | 0.00054 | 1.874 | -0.7755 | 0.0000 |
| 250 | 0.8 | mlb_team_2pg | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.04637 | 0.00378 | 12.274 | 9.3267 | 0.0421 |
| 250 | 0.8 | mlb_team_2pg | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00806 | 0.00378 | 2.135 | 0.7960 | 0.0036 |
| 250 | 0.8 | nba_only_div | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00706 | 0.00054 | 13.116 | 0.5715 | 0.0026 |
| 250 | 0.8 | nba_only_div | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00000 | 0.00054 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.8 | nba_only_div | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.04183 | 0.00378 | 11.073 | 8.3165 | 0.0375 |
| 250 | 0.8 | nba_only_div | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00252 | 0.00378 | 0.667 | -0.4388 | 0.0000 |
| 250 | 0.8 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00655 | 0.00054 | 12.179 | 0.4592 | 0.0021 |
| 250 | 0.8 | ncaab_team_2pg_shadow | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00000 | 0.00054 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.8 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.04738 | 0.00378 | 12.541 | 9.5512 | 0.0431 |
| 250 | 0.8 | ncaab_team_2pg_shadow | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00101 | 0.00378 | 0.267 | -0.7755 | 0.0000 |
| 250 | 0.8 | props_2pg_core | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00706 | 0.00054 | 13.116 | 0.5715 | 0.0026 |
| 250 | 0.8 | props_2pg_core | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00000 | 0.00054 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.8 | props_2pg_core | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.03629 | 0.00378 | 9.606 | 7.0818 | 0.0319 |
| 250 | 0.8 | props_2pg_core | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00151 | 0.00378 | 0.400 | -0.6633 | 0.0000 |
| 250 | 0.8 | props_3pg_core | 3.0 | -0.06 | 25 | 264.70 | 222.70 | 0.00655 | 0.00054 | 12.179 | 0.4592 | 0.0021 |
| 250 | 0.8 | props_3pg_core | inf | -0.06 | 25 | 264.70 | 222.70 | 0.00000 | 0.00054 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.8 | props_3pg_core | 3.0 | 0.0 | 25 | 264.70 | 222.70 | 0.04839 | 0.00378 | 12.808 | 9.7757 | 0.0441 |
| 250 | 0.8 | props_3pg_core | inf | 0.0 | 25 | 264.70 | 222.70 | 0.00554 | 0.00378 | 1.468 | 0.2347 | 0.0011 |
| 250 | 0.85 | div_props_core | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01663 | 0.00033 | 50.310 | 2.5132 | 0.0120 |
| 250 | 0.85 | div_props_core | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00000 | 0.00033 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.85 | div_props_core | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.08367 | 0.00398 | 21.005 | 16.6724 | 0.0793 |
| 250 | 0.85 | div_props_core | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00202 | 0.00398 | 0.506 | -0.5742 | 0.0000 |
| 250 | 0.85 | mixed_props_team | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01512 | 0.00033 | 45.736 | 2.1938 | 0.0104 |
| 250 | 0.85 | mixed_props_team | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00000 | 0.00033 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.85 | mixed_props_team | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.07913 | 0.00398 | 19.866 | 15.7142 | 0.0747 |
| 250 | 0.85 | mixed_props_team | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00504 | 0.00398 | 1.265 | 0.0646 | 0.0003 |
| 250 | 0.85 | mlb_team_2pg | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01613 | 0.00033 | 48.785 | 2.4067 | 0.0115 |
| 250 | 0.85 | mlb_team_2pg | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00101 | 0.00033 | 3.049 | -0.7871 | 0.0000 |
| 250 | 0.85 | mlb_team_2pg | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.08921 | 0.00398 | 22.397 | 17.8434 | 0.0849 |
| 250 | 0.85 | mlb_team_2pg | inf | 0.0 | 34 | 251.05 | 211.22 | 0.01008 | 0.00398 | 2.531 | 1.1292 | 0.0054 |
| 250 | 0.85 | nba_only_div | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01764 | 0.00033 | 53.359 | 2.7261 | 0.0130 |
| 250 | 0.85 | nba_only_div | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00050 | 0.00033 | 1.524 | -0.8935 | 0.0000 |
| 250 | 0.85 | nba_only_div | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.07510 | 0.00398 | 18.854 | 14.8626 | 0.0707 |
| 250 | 0.85 | nba_only_div | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00554 | 0.00398 | 1.392 | 0.1711 | 0.0008 |
| 250 | 0.85 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01865 | 0.00033 | 56.408 | 2.9390 | 0.0140 |
| 250 | 0.85 | ncaab_team_2pg_shadow | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00000 | 0.00033 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.85 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.08266 | 0.00398 | 20.752 | 16.4595 | 0.0783 |
| 250 | 0.85 | ncaab_team_2pg_shadow | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00202 | 0.00398 | 0.506 | -0.5742 | 0.0000 |
| 250 | 0.85 | props_2pg_core | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01512 | 0.00033 | 45.736 | 2.1938 | 0.0104 |
| 250 | 0.85 | props_2pg_core | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00000 | 0.00033 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.85 | props_2pg_core | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.07812 | 0.00398 | 19.613 | 15.5013 | 0.0737 |
| 250 | 0.85 | props_2pg_core | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00605 | 0.00398 | 1.518 | 0.2775 | 0.0013 |
| 250 | 0.85 | props_3pg_core | 3.0 | -0.06 | 34 | 251.05 | 211.22 | 0.01663 | 0.00033 | 50.310 | 2.5132 | 0.0120 |
| 250 | 0.85 | props_3pg_core | inf | -0.06 | 34 | 251.05 | 211.22 | 0.00050 | 0.00033 | 1.524 | -0.8935 | 0.0000 |
| 250 | 0.85 | props_3pg_core | 3.0 | 0.0 | 34 | 251.05 | 211.22 | 0.08266 | 0.00398 | 20.752 | 16.4595 | 0.0783 |
| 250 | 0.85 | props_3pg_core | inf | 0.0 | 34 | 251.05 | 211.22 | 0.00454 | 0.00398 | 1.139 | -0.0419 | 0.0000 |
| 250 | 0.9 | div_props_core | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.03679 | 0.00010 | 379.297 | 7.2394 | 0.0325 |
| 250 | 0.9 | div_props_core | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | div_props_core | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.16633 | 0.00376 | 44.271 | 36.2464 | 0.1626 |
| 250 | 0.9 | div_props_core | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00202 | 0.00376 | 0.537 | -0.5485 | 0.0000 |
| 250 | 0.9 | mixed_props_team | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.03881 | 0.00010 | 400.080 | 7.6908 | 0.0345 |
| 250 | 0.9 | mixed_props_team | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | mixed_props_team | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.16431 | 0.00376 | 43.734 | 35.7950 | 0.1606 |
| 250 | 0.9 | mixed_props_team | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00403 | 0.00376 | 1.073 | -0.0971 | 0.0000 |
| 250 | 0.9 | mlb_team_2pg | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.03881 | 0.00010 | 400.080 | 7.6908 | 0.0345 |
| 250 | 0.9 | mlb_team_2pg | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | mlb_team_2pg | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.16129 | 0.00376 | 42.929 | 35.1178 | 0.1575 |
| 250 | 0.9 | mlb_team_2pg | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00756 | 0.00376 | 2.012 | 0.6930 | 0.0031 |
| 250 | 0.9 | nba_only_div | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.03831 | 0.00010 | 394.884 | 7.5780 | 0.0340 |
| 250 | 0.9 | nba_only_div | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | nba_only_div | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.15575 | 0.00376 | 41.454 | 33.8762 | 0.1520 |
| 250 | 0.9 | nba_only_div | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00504 | 0.00376 | 1.341 | 0.1287 | 0.0006 |
| 250 | 0.9 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.02974 | 0.00010 | 306.555 | 5.6592 | 0.0254 |
| 250 | 0.9 | ncaab_team_2pg_shadow | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.17691 | 0.00376 | 47.088 | 38.6167 | 0.1732 |
| 250 | 0.9 | ncaab_team_2pg_shadow | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00202 | 0.00376 | 0.537 | -0.5485 | 0.0000 |
| 250 | 0.9 | props_2pg_core | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.03679 | 0.00010 | 379.297 | 7.2394 | 0.0325 |
| 250 | 0.9 | props_2pg_core | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | props_2pg_core | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.16079 | 0.00376 | 42.795 | 35.0049 | 0.1570 |
| 250 | 0.9 | props_2pg_core | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00353 | 0.00376 | 0.939 | -0.2099 | 0.0000 |
| 250 | 0.9 | props_3pg_core | 3.0 | -0.06 | 53 | 266.16 | 223.93 | 0.04234 | 0.00010 | 436.451 | 8.4809 | 0.0380 |
| 250 | 0.9 | props_3pg_core | inf | -0.06 | 53 | 266.16 | 223.93 | 0.00000 | 0.00010 | 0.000 | -1.0000 | 0.0000 |
| 250 | 0.9 | props_3pg_core | 3.0 | 0.0 | 53 | 266.16 | 223.93 | 0.16028 | 0.00376 | 42.661 | 34.8920 | 0.1565 |
| 250 | 0.9 | props_3pg_core | inf | 0.0 | 53 | 266.16 | 223.93 | 0.00202 | 0.00376 | 0.537 | -0.5485 | 0.0000 |
| 500 | 0.7 | div_props_core | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00050 | 0.00032 | 1.553 | -0.7396 | 0.0000 |
| 500 | 0.7 | div_props_core | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00000 | 0.00032 | 0.000 | -1.0000 | 0.0000 |
| 500 | 0.7 | div_props_core | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00403 | 0.00163 | 2.476 | 1.0830 | 0.0021 |
| 500 | 0.7 | div_props_core | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00151 | 0.00163 | 0.929 | -0.2189 | 0.0000 |
| 500 | 0.7 | mixed_props_team | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00101 | 0.00032 | 3.106 | -0.4793 | 0.0000 |
| 500 | 0.7 | mixed_props_team | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00050 | 0.00032 | 1.553 | -0.7396 | 0.0000 |
| 500 | 0.7 | mixed_props_team | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00806 | 0.00163 | 4.952 | 3.1660 | 0.0061 |
| 500 | 0.7 | mixed_props_team | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00252 | 0.00163 | 1.548 | 0.3019 | 0.0006 |
| 500 | 0.7 | mlb_team_2pg | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00151 | 0.00032 | 4.660 | -0.2189 | 0.0000 |
| 500 | 0.7 | mlb_team_2pg | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00151 | 0.00032 | 4.660 | -0.2189 | 0.0000 |
| 500 | 0.7 | mlb_team_2pg | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00655 | 0.00163 | 4.024 | 2.3849 | 0.0046 |
| 500 | 0.7 | mlb_team_2pg | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00302 | 0.00163 | 1.857 | 0.5622 | 0.0011 |
| 500 | 0.7 | nba_only_div | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00101 | 0.00032 | 3.106 | -0.4793 | 0.0000 |
| 500 | 0.7 | nba_only_div | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00101 | 0.00032 | 3.106 | -0.4793 | 0.0000 |
| 500 | 0.7 | nba_only_div | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00706 | 0.00163 | 4.333 | 2.6452 | 0.0051 |
| 500 | 0.7 | nba_only_div | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00202 | 0.00163 | 1.238 | 0.0415 | 0.0001 |
| 500 | 0.7 | ncaab_team_2pg_shadow | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00151 | 0.00032 | 4.660 | -0.2189 | 0.0000 |
| 500 | 0.7 | ncaab_team_2pg_shadow | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00151 | 0.00032 | 4.660 | -0.2189 | 0.0000 |
| 500 | 0.7 | ncaab_team_2pg_shadow | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00554 | 0.00163 | 3.405 | 1.8641 | 0.0036 |
| 500 | 0.7 | ncaab_team_2pg_shadow | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00151 | 0.00163 | 0.929 | -0.2189 | 0.0000 |
| 500 | 0.7 | props_2pg_core | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00050 | 0.00032 | 1.553 | -0.7396 | 0.0000 |
| 500 | 0.7 | props_2pg_core | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00000 | 0.00032 | 0.000 | -1.0000 | 0.0000 |
| 500 | 0.7 | props_2pg_core | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00605 | 0.00163 | 3.714 | 2.1245 | 0.0041 |
| 500 | 0.7 | props_2pg_core | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00202 | 0.00163 | 1.238 | 0.0415 | 0.0001 |
| 500 | 0.7 | props_3pg_core | 3.0 | -0.06 | 18 | 614.10 | 516.58 | 0.00101 | 0.00032 | 3.106 | -0.4793 | 0.0000 |
| 500 | 0.7 | props_3pg_core | inf | -0.06 | 18 | 614.10 | 516.58 | 0.00050 | 0.00032 | 1.553 | -0.7396 | 0.0000 |
| 500 | 0.7 | props_3pg_core | 3.0 | 0.0 | 18 | 614.10 | 516.58 | 0.00806 | 0.00163 | 4.952 | 3.1660 | 0.0061 |
| 500 | 0.7 | props_3pg_core | inf | 0.0 | 18 | 614.10 | 516.58 | 0.00101 | 0.00163 | 0.619 | -0.4793 | 0.0000 |
| 500 | 0.75 | div_props_core | 3.0 | -0.06 | 22 | 560.60 | 471.59 | 0.00101 | 0.00028 | 3.538 | -0.5246 | 0.0000 |
| 500 | 0.75 | div_props_core | inf | -0.06 | 22 | 560.60 | 471.59 | 0.00000 | 0.00028 | 0.000 | -1.0000 | 0.0000 |
| 500 | 0.75 | div_props_core | 3.0 | 0.0 | 22 | 560.60 | 471.59 | 0.01562 | 0.00178 | 8.759 | 6.3685 | 0.0135 |
| 500 | 0.75 | div_props_core | inf | 0.0 | 22 | 560.60 | 471.59 | 0.00101 | 0.00178 | 0.565 | -0.5246 | 0.0000 |
| 500 | 0.75 | mixed_props_team | 3.0 | -0.06 | 22 | 560.60 | 471.59 | 0.00252 | 0.00028 | 8.846 | 0.1885 | 0.0004 |
| 500 | 0.75 | mixed_props_team | inf | -0.06 | 22 | 560.60 | 471.59 | 0.00101 | 0.00028 | 3.538 | -0.5246 | 0.0000 |
| 500 | 0.75 | mixed_props_team | 3.0 | 0.0 | 22 | 560.60 | 471.59 | 0.01815 | 0.00178 | 10.172 | 7.5570 | 0.0161 |
| 500 | 0.75 | mixed_props_team | inf | 0.0 | 22 | 560.60 | 471.59 | 0.00353 | 0.00178 | 1.978 | 0.6639 | 0.0014 |

## Portfolio (best sizing per horizon by median final bankroll, haircut 0.90)

| horizon | regime | df | stress | sizing | median final | p05 final | p(loss) | p(ruin) | median maxDD | p(any hit) | median slates to first hit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 | div_props_core | 3.0 | -0.06 | quarter_kelly_cap2pct | 9242738.00 | 26152.70 | 0.0000 | 0.0000 | 0.4321 | 1.0000 | 1.0 |
| 30 | div_props_core | 3.0 | 0.0 | pct_1 | 206813395592045705132496650240.00 | 53145129628275457761738752.00 | 0.0000 | 0.0000 | 0.0188 | 1.0000 | 1.0 |
| 30 | div_props_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.7738 | 10.0 |
| 30 | div_props_core | inf | 0.0 | quarter_kelly_cap2pct | 98.70 | 98.70 | 0.8328 | 0.0000 | 0.0130 | 0.9999 | 3.0 |
| 30 | mixed_props_team | 3.0 | -0.06 | quarter_kelly_cap2pct | 42122724.00 | 65774.31 | 0.0000 | 0.0000 | 0.4572 | 1.0000 | 1.0 |
| 30 | mixed_props_team | 3.0 | 0.0 | pct_1 | 333798321442524683371884314624.00 | 99875081186897129031860224.00 | 0.0000 | 0.0000 | 0.0188 | 1.0000 | 1.0 |
| 30 | mixed_props_team | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.8771 | 9.0 |
| 30 | mixed_props_team | inf | 0.0 | quarter_kelly_cap2pct | 102.80 | 87.25 | 0.4115 | 0.0000 | 0.0791 | 1.0000 | 2.0 |
| 30 | mlb_team_2pg | 3.0 | -0.06 | pct_1 | 74564792.00 | 8352.35 | 0.0060 | 0.0038 | 0.8381 | 1.0000 | 1.0 |
| 30 | mlb_team_2pg | 3.0 | 0.0 | pct_1 | 31648343303406137243198812061696.00 | 13893693318716714661795856384.00 | 0.0000 | 0.0000 | - | 1.0000 | 1.0 |
| 30 | mlb_team_2pg | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9648 | 7.0 |
| 30 | mlb_team_2pg | inf | 0.0 | quarter_kelly_cap2pct | 167.78 | 78.37 | 0.1396 | 0.0000 | 0.2171 | 1.0000 | 2.0 |
| 30 | nba_only_div | 3.0 | -0.06 | quarter_kelly_cap2pct | 31444556.00 | 60471.13 | 0.0000 | 0.0000 | 0.4549 | 1.0000 | 1.0 |
| 30 | nba_only_div | 3.0 | 0.0 | pct_1 | 1261726485922799088969025847296.00 | 378998945425461047233347584.00 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0 |
| 30 | nba_only_div | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.8298 | 10.0 |
| 30 | nba_only_div | inf | 0.0 | quarter_kelly_cap2pct | 99.66 | 92.58 | 0.5270 | 0.0000 | 0.0427 | 0.9999 | 3.0 |
| 30 | ncaab_team_2pg_shadow | 3.0 | -0.06 | quarter_kelly_cap2pct | 13913015.00 | 33893.68 | 0.0000 | 0.0000 | 0.4390 | 1.0000 | 1.0 |
| 30 | ncaab_team_2pg_shadow | 3.0 | 0.0 | pct_1 | 435998681275765519329003569152.00 | 128686608033766308671651840.00 | 0.0000 | 0.0000 | 0.0188 | 1.0000 | 1.0 |
| 30 | ncaab_team_2pg_shadow | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.7249 | 11.0 |
| 30 | ncaab_team_2pg_shadow | inf | 0.0 | quarter_kelly_cap2pct | 96.92 | 96.92 | 0.8065 | 0.0000 | 0.0308 | 0.9997 | 3.0 |
| 30 | props_2pg_core | 3.0 | -0.06 | quarter_kelly_cap2pct | 8576379.00 | 26427.38 | 0.0000 | 0.0000 | 0.4331 | 1.0000 | 1.0 |
| 30 | props_2pg_core | 3.0 | 0.0 | pct_1 | 485464639047324067884911558656.00 | 125677990192204465076961280.00 | 0.0000 | 0.0000 | 0.0188 | 1.0000 | 1.0 |
| 30 | props_2pg_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.7761 | 10.0 |
| 30 | props_2pg_core | inf | 0.0 | quarter_kelly_cap2pct | 99.03 | 96.47 | 0.6018 | 0.0000 | 0.0237 | 1.0000 | 3.0 |
| 30 | props_3pg_core | 3.0 | -0.06 | quarter_kelly_cap2pct | 26609472.00 | 53588.51 | 0.0001 | 0.0000 | 0.4468 | 1.0000 | 1.0 |
| 30 | props_3pg_core | 3.0 | 0.0 | pct_1 | 983082080454187921462880370688.00 | 281023491496530454117351424.00 | 0.0000 | 0.0000 | 0.0188 | 1.0000 | 1.0 |
| 30 | props_3pg_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.7528 | 11.0 |
| 30 | props_3pg_core | inf | 0.0 | quarter_kelly_cap2pct | 99.01 | 96.72 | 0.6308 | 0.0000 | 0.0279 | 0.9999 | 3.0 |
| 180 | div_props_core | 3.0 | -0.06 | flat_1usd | 26451.02 | 0.00 | 0.1850 | 0.1850 | 0.4500 | 1.0000 | 1.0 |
| 180 | div_props_core | 3.0 | 0.0 | flat_1usd | 178475.53 | 162722.02 | 0.0000 | 0.0000 | 0.0013 | 1.0000 | 1.0 |
| 180 | div_props_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9999 | 14.0 |
| 180 | div_props_core | inf | 0.0 | quarter_kelly_cap2pct | 100.21 | 92.47 | 0.4927 | 0.0000 | 0.0615 | 1.0000 | 3.0 |
| 180 | mixed_props_team | 3.0 | -0.06 | flat_1usd | 31302.29 | 0.00 | 0.1489 | 0.1490 | 0.4500 | 1.0000 | 1.0 |
| 180 | mixed_props_team | 3.0 | 0.0 | flat_1usd | 180404.84 | 164841.34 | 0.0000 | 0.0000 | 0.0012 | 1.0000 | 1.0 |
| 180 | mixed_props_team | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 10.0 |
| 180 | mixed_props_team | inf | 0.0 | quarter_kelly_cap2pct | 127.42 | 79.82 | 0.2044 | 0.0000 | 0.1889 | 1.0000 | 2.0 |
| 180 | mlb_team_2pg | 3.0 | -0.06 | flat_1usd | 31873.05 | 0.00 | 0.1161 | 0.1162 | 0.3225 | 1.0000 | 1.0 |
| 180 | mlb_team_2pg | 3.0 | 0.0 | flat_1usd | 205794.34 | 188987.97 | 0.0000 | 0.0000 | 0.0006 | 1.0000 | 1.0 |
| 180 | mlb_team_2pg | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 7.0 |
| 180 | mlb_team_2pg | inf | 0.0 | quarter_kelly_cap2pct | 2663.69 | 369.39 | 0.0023 | 0.0000 | 0.3871 | 1.0000 | 2.0 |
| 180 | nba_only_div | 3.0 | -0.06 | flat_1usd | 29352.11 | 0.00 | 0.1539 | 0.1539 | 0.4500 | 1.0000 | 1.0 |
| 180 | nba_only_div | 3.0 | 0.0 | flat_1usd | 188220.64 | 172275.58 | 0.0000 | 0.0000 | 0.0010 | 1.0000 | 1.0 |
| 180 | nba_only_div | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9999 | 12.0 |
| 180 | nba_only_div | inf | 0.0 | quarter_kelly_cap2pct | 107.44 | 83.22 | 0.3595 | 0.0000 | 0.1191 | 1.0000 | 3.0 |
| 180 | ncaab_team_2pg_shadow | 3.0 | -0.06 | flat_1usd | 28463.13 | 0.00 | 0.1780 | 0.1780 | 0.4500 | 1.0000 | 1.0 |
| 180 | ncaab_team_2pg_shadow | 3.0 | 0.0 | flat_1usd | 182446.48 | 166624.25 | 0.0000 | 0.0000 | 0.0012 | 1.0000 | 1.0 |
| 180 | ncaab_team_2pg_shadow | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9994 | 16.0 |
| 180 | ncaab_team_2pg_shadow | inf | 0.0 | quarter_kelly_cap2pct | 117.94 | 83.35 | 0.3576 | 0.0000 | 0.1204 | 1.0000 | 3.0 |
| 180 | props_2pg_core | 3.0 | -0.06 | flat_1usd | 26206.50 | 0.00 | 0.1833 | 0.1834 | 0.4500 | 1.0000 | 1.0 |
| 180 | props_2pg_core | 3.0 | 0.0 | flat_1usd | 183031.17 | 167167.47 | 0.0000 | 0.0000 | 0.0011 | 1.0000 | 1.0 |
| 180 | props_2pg_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9999 | 14.0 |
| 180 | props_2pg_core | inf | 0.0 | quarter_kelly_cap2pct | 101.85 | 88.92 | 0.4264 | 0.0000 | 0.0727 | 1.0000 | 3.0 |
| 180 | props_3pg_core | 3.0 | -0.06 | flat_1usd | 27747.87 | 0.00 | 0.1758 | 0.1759 | 0.4500 | 1.0000 | 1.0 |
| 180 | props_3pg_core | 3.0 | 0.0 | flat_1usd | 187009.16 | 170907.31 | 0.0000 | 0.0000 | 0.0011 | 1.0000 | 1.0 |
| 180 | props_3pg_core | inf | -0.06 | quarter_kelly_cap2pct | 100.00 | 100.00 | 0.0000 | 0.0000 | 0.0000 | 0.9997 | 15.0 |
| 180 | props_3pg_core | inf | 0.0 | quarter_kelly_cap2pct | 102.66 | 87.47 | 0.4088 | 0.0000 | 0.0823 | 1.0000 | 3.0 |

## Notes

- LightGBM runs on CPU only (device_type=cpu); no LightGBM CUDA probing. XGBoost (device=cuda), CatBoost (task_type=GPU) and PyTorch use the GPU.
- All Stage A models learn residuals from the market logit (base margin / init score / residual head), so predictions start at the market ask.
- Blowout regime uses pregame expected margin only: NBA f_blowout, NFL f_abs_spread, NHL |close_ml-0.5|*12 (scaled), NCAAB spread line or moneyline-prob scaled. Realized margins from legs_all are used only as an ex-post diagnostic bucket.
- Vacated-usage proxy: regulars (listed in >=3 of the previous 5 games of the same game-listing group) absent from the current listing, weighted by prior usage. NBA/NFL listings pool both teams (team labels unavailable) so this is a game-level proxy; NHL uses full dressed rosters with team labels from fs_nhl_dataset.
- Favorite/underdog is identifiable pregame only for NCAAB team markets; player props lack team labels, so fav_dog=unknown elsewhere.
- Forward fs_parlay_forward_legs lacks f_* features: NBA player state (f_mean, minutes, pace) carried from each player final historical state; blowout regime mostly unknown on forward fs rows.
- legs_all.jsonl real graded Kalshi legs (Dec 2026) are an additional forward set with true PROT tickers and real Kalshi asks.
- MLB (mlb_wf_legs p0) and NCAAF (ncaaf_oof p0) prices are treated as synthetic/p0 baselines: any candidate touching them is capped at SHADOW.
- PROT-style proxy on historical legs = player-prop YES, ask >= 0.80, line <= prior player mean (Batch 01/02 definition).
- Stage B pricing fix vs Batch 03: payout multiple = haircut / (P + 0.07*P*(1-P)) where P = prod(leg asks); a ticket maps to target T only when 1/P is in [T, 1.25T). No fixed target multiple is paired with unrelated legs.
- Stress: true leg hit probability = leg ask + stress (0, -2, -4, -6 pp); -6 pp matches the real PROT pattern of ~82% realized vs ~88% priced.
- Kalshi fee approximated as 0.07*P*(1-P) per $1-payout contract on the combined price.
