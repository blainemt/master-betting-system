# Forensic volume-matched audit of SLQ-063 epistemic-discounted Kelly controllers

**Verdict: HOLD (moderate confidence).** The strongest counterargument was tested with exact turnover-matched M1/M2 controls.
Historical coverage: 40747 real-vig legs over 268 ET dates; F3: 30253 real-Kalshi-ask legs over 20 ET dates; Nov-28/29 excluded.
All controller results below are absolute dollar-budget compounding results; E[log W] < 0 means bleed compression, not positive alpha.

## Results

### V2_K3_C3_k2.0
- C3_or_C4: E[log W]/slate=0.0300069; ROI=66.13%; staked=$21689.96; avg/slate=$238.35; win=0.2874015748031496; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=91.
- M1_turnover_matched_constant_kelly: E[log W]/slate=0.0302919; ROI=67.98%; staked=$21689.96; avg/slate=$238.35; win=0.2874015748031496; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=91.
- M2_per_slate_dollar_matched_equal_weight: E[log W]/slate=0.0300617; ROI=66.48%; staked=$21689.96; avg/slate=$238.35; win=0.2874015748031496; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=91.
### V3_hedge_n6_shade5pct_C3_k5.0
- C3_or_C4: E[log W]/slate=0.0343585; ROI=182%; staked=$21153.35; avg/slate=$197.69; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
- M1_turnover_matched_constant_kelly: E[log W]/slate=0.0356228; ROI=209.1%; staked=$21153.35; avg/slate=$197.69; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
- M2_per_slate_dollar_matched_equal_weight: E[log W]/slate=0.0343585; ROI=182%; staked=$21153.35; avg/slate=$197.69; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
### V3_hedge_n6_shade5pct_C3_k2.0
- C3_or_C4: E[log W]/slate=0.0358625; ROI=193.8%; staked=$23423.22; avg/slate=$218.91; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
- M1_turnover_matched_constant_kelly: E[log W]/slate=0.0365554; ROI=209.1%; staked=$23423.22; avg/slate=$218.91; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
- M2_per_slate_dollar_matched_equal_weight: E[log W]/slate=0.0358625; ROI=193.8%; staked=$23423.22; avg/slate=$218.91; win=0.6074766355140186; P(ruin)=0.0; compounds positively (E[log W] > 0); n_days=107.
### F3_V1_C4
- C3_or_C4: E[log W]/slate=-0.006787; ROI=-4.635%; staked=$860.97; avg/slate=$143.49; win=0.4444444444444444; P(ruin)=0.0; bleeds slower (E[log W] < 0); n_days=6 TOO SHORT.
- M1_turnover_matched_constant_kelly: E[log W]/slate=-0.006787; ROI=-4.635%; staked=$860.97; avg/slate=$143.49; win=0.4444444444444444; P(ruin)=0.0; bleeds slower (E[log W] < 0); n_days=6 TOO SHORT.
- M2_per_slate_dollar_matched_equal_weight: E[log W]/slate=-0.00542285; ROI=-3.718%; staked=$860.97; avg/slate=$143.49; win=0.4444444444444444; P(ruin)=0.0; bleeds slower (E[log W] < 0); n_days=6 TOO SHORT.
- M3 random gate B=500: mean random-minus-controller E[log W] delta=0.005201757013573139; CI95=[0.003889006269175877, 0.0066125555314108615].

## Multiplicity and Maker Guard
- Paired circular 5-day bootstrap B=2000; BH and Holm were applied across 8 audit contrasts.
- Maker simulator ran on shadow_sim.parquet; claim=false. Diagnostic: `{"claim":false,"source":"research/freebuff_runs/fbq404_work/shadow_sim.parquet","fill_conditional":{"point":{"n":9989,"n_fill":1260,"fill_rate":0.12613875262789068,"y_all":0.5056562218440285,"y_fill":0.526984126984127,"y_unfilled":0.5025776148470615,"adverse_vs_all":0.021327905140098524,"adverse_vs_unfilled":0.02440651213706546,"mean_ask":0.5140915006507158,"mean_p_cal":0.5047916813510652,"n_p_cal":9362,"p_cal_coverage":0.9372309540494544,"realized_hit_rate":0.5056562218440285,"realized_minus_ask":-0.008435278806687358,"tail_bust_rate":0.4943437781559715,"roi_uncond_ceil":-0.002454857675528264,"roi_fill_ceil":-0.009738565015733835,"roi_fill_ceil_07":-0.022767745448658536,"roi_fill_exact":0.0031441691972662307,"roi_fill_fee0":0.009225905491465661,"n_games":435,"n_dates":10,"close_price":0.4969005906497147,"edge_cents_fill":0.020083536334412296},"ci_gid":{"n_clusters":435,"fill_rate":[0.11637988337059314,0.1364453301041914],"y_fill":[0.49083289870046426,0.5593384340209507],"y_all":[0.5042739067896682,0.5073318559893146],"adverse_vs_all":[-0.015264718479202525,0.05306964445173265],"adverse_vs_unfilled":[-0.017337073061180944,0.060700103599307435],"realized_minus_ask":[-0.008779872455947477,-0.008100095891452988],"tail_bust_rate":[0.4926681440106854,0.49572609321033173],"roi_fill_ceil":[-0.061481352998909805,0.04075624718127043],"roi_uncond_ceil":[-0.0031168425016804544,-0.0018099310983895076],"p_roi_fill_pos":0.6753246753246753,"p_rma_two":0.001998001998001998},"ci_date":{"n_clusters":10,"fill_rate":[0.11381729372482875,0.1463598034901777],"y_fill":[0.4992218155475095,0.5566651682078061],"y_all":[0.5023531674164186,0.5097673433214669],"adverse_vs_all":[-0.006494633612170425,0.051515735919574916],"adverse_vs_unfilled":[-0.007356247362438273,0.05974610517008936],"realized_minus_ask":[-0.00903270639597785,-0.007872347650803857],"tail_bust_rate":[0.4902326566785331,0.49764683258358144],"roi_fill_ceil":[-0.04817209834641824,0.03151937967343606],"roi_uncond_ceil":[-0.003494513456418176,-0.0015284084221644607],"p_roi_fill_pos":0.6743256743256744,"p_rma_two":0.001998001998001998}},"n_rows":9989,"n_dates":10}`

Reproduce with `python3 research/freebuff_runs/slq064_slq063_epistemic_kelly_volume_matched_bleed_compression_audit.py`.
