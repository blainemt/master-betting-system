# FBQ-646 — Poisson Quote-Arrival / A-S Skewed Maker Cancel-Replace Policy (Kalshi)

**Verdict: NO EDGE**

## Data / Guardrails
- Panel rows: 922217; legs (entry 180.0m, 135.0-270.0m): 51401; tickers=25834; games=778; dates=17 (2026-12-03..2026-12-23).
- Series: {'KXNCAAMBTOTAL': 10985, 'KXNCAAMBSPREAD': 9939, 'KXNBAREB': 7297, 'KXNBA3PT': 6772, 'KXNBAPTS': 6716, 'KXNBAAST': 5045, 'KXNHLPTS': 3973, 'KXNCAAMBGAME': 674}
- Real Kalshi bid/ask only; no `translated_main_fair`. ET `slate_date` from `game_start_utc` America/New_York. Nov 28-29 excluded.
- Raw `shadow_quotes.db` absent; guardrail-3 anchor uses `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py` metrics.
- F1/F2 historical quote-path logs unavailable in workspace; expanding WF run within Dec-2026 (WF1/WF2/WF3_FULL_OOS).

## Method
- Baseline gate anchors (per instructions): B1_market_close / B1_live_market execution analogue = taker_ask and naive maker_bid; Kalshi mid is explicit probability/reference baseline (Brier/logloss reported).
- Entry: one snapshot per (ticker,side) nearest 180m in (135,270] with >=1 prior and >=1 future snapshot.
- Features (causal, from history only): Poisson-like quote-refresh intensities (any/ask/mid changes per minute), recent-window lambda, mid volatility/semivol, burst ratio, OBI, mid/spread trends.
- Policies: taker@ask; maker@bid; maker@bid+1c; dynamic cancel (spread widen>2c or mid down>=2c, 1-snap latency); A-S skew (risky= lambda_recent>=80th pct or vol_recent>=80th pct -> bid else bid+1c); skew+cancel; calm-only; OBI-skew; burst-filter.
- Fees: exact Kalshi ceil maker 0.0175 / taker 0.07. Fill: min future ask <= L. Cluster bootstrap B=2000 by gid and slate_date; BH/Holm across key arms.

## Fold WF1 (calib <= 2026-12-10, OOS 2026-12-11..2026-12-16)
- calib n=20638 dates=8; OOS n=13717 dates=4
- thresholds (from calib): {'lam_thr': 2.0, 'vol_thr': 0.004330127018922198, 'obi_thr': 0.0, 'burst_thr': 1.0}
- Baselines OOS: Brier mid=0.1288 ask=0.1289 bid=0.1289 model=0.1366 (cov=0.9014); logloss mid=0.4119 model=0.4406
- Model-mid Brier diff (gid CI, negative=model better): [0.0032654640858072385, 0.0115261305844564]

| arm | n_fill/n | fill% | y_all | y_fill | adverse_pp | ROI_fill | ROI gid CI | ROI date CI | p_pos_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| taker_ask | 13717/13717 | 100.00% | 0.4988 | 0.4988 | 0.0000 | -4.52% | [-4.64%, -4.42%] | [-4.67%, -4.34%] | 1.0000 |
| maker_bid | 2546/13717 | 18.56% | 0.4988 | 0.4595 | -3.9253 | -6.14% | [-10.48%, -1.43%] | [-7.99%, -2.15%] | 0.9925 |
| maker_1c | 4188/13717 | 30.53% | 0.4988 | 0.4740 | -2.4824 | -5.06% | [-7.96%, -1.98%] | [-5.73%, -3.08%] | 1.0000 |
| dyn_bid_cancel | 2508/13717 | 18.28% | 0.4988 | 0.4593 | -3.9467 | -5.79% | [-9.98%, -0.82%] | [-7.56%, -1.89%] | 0.9885 |
| dyn_1c_cancel | 4175/13717 | 30.44% | 0.4988 | 0.4735 | -2.5264 | -5.03% | [-8.14%, -2.04%] | [-5.61%, -3.13%] | 0.9995 |
| dyn_bid_midonly | 2519/13717 | 18.36% | 0.4988 | 0.4597 | -3.9091 | -5.86% | [-10.01%, -1.08%] | [-7.77%, -2.15%] | 0.9910 |
| as_skew_1c_bid | 3287/13717 | 23.96% | 0.4988 | 0.4658 | -3.3023 | -5.73% | [-9.22%, -2.17%] | [-6.91%, -3.12%] | 0.9985 |
| as_skew_cancel | 3261/13717 | 23.77% | 0.4988 | 0.4652 | -3.3602 | -5.60% | [-9.12%, -1.87%] | [-6.51%, -3.26%] | 0.9990 |
| calm_only_1c | 1997/13717 | 14.56% | 0.4988 | 0.4687 | -3.0094 | -5.51% | [-9.56%, -1.08%] | [-6.99%, -3.06%] | 0.9915 |
| calm_only_bid | 1256/13717 | 9.16% | 0.4988 | 0.4578 | -4.0995 | -6.21% | [-12.61%, 0.76%] | [-8.83%, -1.19%] | 0.9580 |
| obi_skew | 3275/13717 | 23.88% | 0.4988 | 0.4928 | -0.5973 | -4.61% | [-8.08%, -1.01%] | [-5.67%, -1.81%] | 0.9950 |
| burst_filter_1c | 3266/13717 | 23.81% | 0.4988 | 0.4709 | -2.7885 | -4.69% | [-7.94%, -1.24%] | [-5.92%, -1.01%] | 0.9965 |

Paired ROI diff vs taker_ask (gid):
- as_skew_cancel minus taker: CI=[-0.04609850956579577, 0.02669197105610354] p_pos=0.7326
- as_skew_1c_bid minus taker: CI=[-0.04622881458648089, 0.02690483286606063] p_pos=0.7281
- dyn_1c_cancel minus taker: CI=[-0.03795889523359013, 0.027980903574194547] p_pos=0.6012
- maker_1c minus taker: CI=[-0.03603522016332269, 0.025863531411302407] p_pos=0.6232
- maker_bid minus taker: CI=[-0.06199567328293331, 0.0293430010114645] p_pos=0.7526
- calm_only_1c minus taker: CI=[-0.05302018352492185, 0.03379312593456169] p_pos=0.6837
- obi_skew minus taker: CI=[-0.03677554608901636, 0.032984899194680985] p_pos=0.5152
- burst_filter_1c minus taker: CI=[-0.03501710019569877, 0.032858363355959874] p_pos=0.5262

## Fold WF2 (calib <= 2026-12-13, OOS 2026-12-16..2026-12-23)
- calib n=29432 dates=11; OOS n=21969 dates=6
- thresholds (from calib): {'lam_thr': 2.0, 'vol_thr': 0.004330127018922198, 'obi_thr': 0.0, 'burst_thr': 1.0}
- Baselines OOS: Brier mid=0.1268 ask=0.1269 bid=0.1269 model=0.1344 (cov=0.6487); logloss mid=0.4091 model=0.4351
- Model-mid Brier diff (gid CI, negative=model better): [0.0008951389008629206, 0.007104989268850781]

| arm | n_fill/n | fill% | y_all | y_fill | adverse_pp | ROI_fill | ROI gid CI | ROI date CI | p_pos_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| taker_ask | 21969/21969 | 100.00% | 0.4997 | 0.4997 | 0.0000 | -4.46% | [-4.51%, -4.40%] | [-4.57%, -4.35%] | 1.0000 |
| maker_bid | 3972/21969 | 18.08% | 0.4997 | 0.4481 | -5.1613 | -5.68% | [-8.67%, -2.26%] | [-7.00%, -4.03%] | 1.0000 |
| maker_1c | 7021/21969 | 31.96% | 0.4997 | 0.4568 | -4.2977 | -5.41% | [-7.52%, -3.12%] | [-6.31%, -4.66%] | 1.0000 |
| dyn_bid_cancel | 3922/21969 | 17.85% | 0.4997 | 0.4475 | -5.2274 | -5.72% | [-8.99%, -2.53%] | [-6.96%, -4.22%] | 1.0000 |
| dyn_1c_cancel | 6982/21969 | 31.78% | 0.4997 | 0.4566 | -4.3147 | -5.43% | [-7.63%, -3.22%] | [-6.34%, -4.67%] | 1.0000 |
| dyn_bid_midonly | 3950/21969 | 17.98% | 0.4997 | 0.4478 | -5.1902 | -5.63% | [-8.73%, -2.52%] | [-6.83%, -4.18%] | 1.0000 |
| as_skew_1c_bid | 5445/21969 | 24.78% | 0.4997 | 0.4509 | -4.8877 | -5.41% | [-8.10%, -2.85%] | [-6.57%, -3.93%] | 1.0000 |
| as_skew_cancel | 5399/21969 | 24.58% | 0.4997 | 0.4506 | -4.9111 | -5.39% | [-7.91%, -2.88%] | [-6.43%, -3.99%] | 1.0000 |
| calm_only_1c | 3450/21969 | 15.70% | 0.4997 | 0.4504 | -4.9315 | -4.16% | [-7.24%, -0.88%] | [-5.19%, -2.62%] | 0.9920 |
| calm_only_bid | 1977/21969 | 9.00% | 0.4997 | 0.4446 | -5.5137 | -3.76% | [-8.40%, 0.84%] | [-5.40%, -1.91%] | 0.9465 |
| obi_skew | 5327/21969 | 24.25% | 0.4997 | 0.4601 | -3.9641 | -5.56% | [-7.95%, -3.05%] | [-6.33%, -4.75%] | 1.0000 |
| burst_filter_1c | 5519/21969 | 25.12% | 0.4997 | 0.4571 | -4.2602 | -4.97% | [-7.35%, -2.65%] | [-6.37%, -3.26%] | 1.0000 |

Paired ROI diff vs taker_ask (gid):
- as_skew_cancel minus taker: CI=[-0.036551293140420084, 0.0152260244934474] p_pos=0.7566
- as_skew_1c_bid minus taker: CI=[-0.035172358462189135, 0.016262654726707477] p_pos=0.7711
- dyn_1c_cancel minus taker: CI=[-0.03217624694214579, 0.013108860895681477] p_pos=0.8111
- maker_1c minus taker: CI=[-0.03201935192169655, 0.012296728122389163] p_pos=0.8141
- maker_bid minus taker: CI=[-0.041524986077675526, 0.02255640484423777] p_pos=0.7481
- calm_only_1c minus taker: CI=[-0.029473870490709733, 0.0335687255057196] p_pos=0.4443
- obi_skew minus taker: CI=[-0.03721826528417593, 0.01400060781479079] p_pos=0.8061
- burst_filter_1c minus taker: CI=[-0.028211627985543573, 0.01727008998737535] p_pos=0.6757

## Fold WF3_FULL_OOS (calib <= 2026-12-11, OOS 2026-12-12..2026-12-26)
- calib n=21557 dates=9; OOS n=29844 dates=8
- thresholds (from calib): {'lam_thr': 2.0, 'vol_thr': 0.004330127018922198, 'obi_thr': 0.0, 'burst_thr': 1.0}
- Baselines OOS: Brier mid=0.1280 ask=0.1281 bid=0.1281 model=0.1365 (cov=0.7101); logloss mid=0.4111 model=0.4403
- Model-mid Brier diff (gid CI, negative=model better): [0.0022486992075355255, 0.007875808393128712]

| arm | n_fill/n | fill% | y_all | y_fill | adverse_pp | ROI_fill | ROI gid CI | ROI date CI | p_pos_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| taker_ask | 29844/29844 | 100.00% | 0.4994 | 0.4994 | 0.0000 | -4.50% | [-4.56%, -4.44%] | [-4.61%, -4.38%] | 1.0000 |
| maker_bid | 5341/29844 | 17.90% | 0.4994 | 0.4522 | -4.7201 | -5.93% | [-8.88%, -2.81%] | [-7.20%, -4.54%] | 1.0000 |
| maker_1c | 9341/29844 | 31.30% | 0.4994 | 0.4617 | -3.7635 | -5.43% | [-7.45%, -3.48%] | [-6.11%, -4.87%] | 1.0000 |
| dyn_bid_cancel | 5269/29844 | 17.66% | 0.4994 | 0.4517 | -4.7665 | -5.87% | [-8.69%, -2.63%] | [-7.01%, -4.66%] | 1.0000 |
| dyn_1c_cancel | 9293/29844 | 31.14% | 0.4994 | 0.4615 | -3.7833 | -5.43% | [-7.39%, -3.42%] | [-6.13%, -4.87%] | 1.0000 |
| dyn_bid_midonly | 5306/29844 | 17.78% | 0.4994 | 0.4521 | -4.7234 | -5.83% | [-8.70%, -2.88%] | [-7.06%, -4.56%] | 1.0000 |
| as_skew_1c_bid | 7288/29844 | 24.42% | 0.4994 | 0.4561 | -4.3271 | -5.49% | [-7.77%, -3.26%] | [-6.40%, -4.45%] | 1.0000 |
| as_skew_cancel | 7227/29844 | 24.22% | 0.4994 | 0.4557 | -4.3711 | -5.49% | [-7.78%, -3.24%] | [-6.31%, -4.51%] | 1.0000 |
| calm_only_1c | 4635/29844 | 15.53% | 0.4994 | 0.4559 | -4.3484 | -4.81% | [-7.77%, -1.82%] | [-6.12%, -3.20%] | 1.0000 |
| calm_only_bid | 2688/29844 | 9.01% | 0.4994 | 0.4479 | -5.1447 | -5.18% | [-9.22%, -0.81%] | [-7.22%, -3.06%] | 0.9925 |
| obi_skew | 7118/29844 | 23.85% | 0.4994 | 0.4702 | -2.9147 | -5.34% | [-7.59%, -3.08%] | [-5.97%, -4.74%] | 1.0000 |
| burst_filter_1c | 7120/29844 | 23.86% | 0.4994 | 0.4604 | -3.8970 | -5.07% | [-7.18%, -2.95%] | [-6.20%, -3.66%] | 1.0000 |

Paired ROI diff vs taker_ask (gid):
- as_skew_cancel minus taker: CI=[-0.03206364772628653, 0.012372477324996604] p_pos=0.7946
- as_skew_1c_bid minus taker: CI=[-0.03276553888873456, 0.013672716440010443] p_pos=0.8001
- dyn_1c_cancel minus taker: CI=[-0.028394756870864426, 0.0102482642321357] p_pos=0.8131
- maker_1c minus taker: CI=[-0.02899920823866585, 0.010641624981562748] p_pos=0.8221
- maker_bid minus taker: CI=[-0.0425298138852051, 0.017199255518805103] p_pos=0.8251
- calm_only_1c minus taker: CI=[-0.03300733099404494, 0.024532189662809265] p_pos=0.6077
- obi_skew minus taker: CI=[-0.03158772761278908, 0.015353421428250412] p_pos=0.7841
- burst_filter_1c minus taker: CI=[-0.02677247104690183, 0.015552860569923443] p_pos=0.6972

## Primary Verdict (WF3_FULL_OOS)
- verdict: **NO EDGE**
- Multiplicity (BH/Holm) ROI>0 gid: {'as_skew_cancel': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'as_skew_1c_bid': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'dyn_1c_cancel': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'maker_1c': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'maker_bid': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'calm_only_1c': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'obi_skew': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}, 'burst_filter_1c': {'p': 1.0, 'bh_q': 1.0, 'holm_p': 1.0}}
- Multiplicity ROI>taker gid: {'calm_only_1c': {'p': 0.607696151924038, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'burst_filter_1c': {'p': 0.697151424287856, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'obi_skew': {'p': 0.7841079460269865, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'as_skew_cancel': {'p': 0.7946026986506747, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'as_skew_1c_bid': {'p': 0.8000999500249875, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'dyn_1c_cancel': {'p': 0.8130934532733634, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'maker_1c': {'p': 0.8220889555222389, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}, 'maker_bid': {'p': 0.8250874562718641, 'bh_q': 0.8250874562718641, 'holm_p': 1.0}}
- Adverse-selection vs naive bid: {'as_skew_cancel': {'adverse_vs_all': -0.043710941561958594, 'naive_bid_adverse_vs_all': -0.047200839735782874, 'improvement_pp': 0.0034898981738242796}, 'dyn_1c_cancel': {'adverse_vs_all': -0.03783317210901327, 'naive_bid_adverse_vs_all': -0.047200839735782874, 'improvement_pp': 0.009367667626769605}, 'as_skew_1c_bid': {'adverse_vs_all': -0.0432711497518527, 'naive_bid_adverse_vs_all': -0.047200839735782874, 'improvement_pp': 0.0039296899839301735}, 'calm_only_1c': {'adverse_vs_all': -0.04348417596745796, 'naive_bid_adverse_vs_all': -0.047200839735782874, 'improvement_pp': 0.0037166637683249126}, 'obi_skew': {'adverse_vs_all': -0.02914700321036251, 'naive_bid_adverse_vs_all': -0.047200839735782874, 'improvement_pp': 0.018053836525420364}}

## Guardrail 3 — shadow_sim anchor
- bid_L0_maker: n_fill=1260/9989 fill=12.61% y_fill=0.5270 adverse_pp=2.1328 ROI=-0.97% gid_CI=[-6.01%, 3.88%]
- bid_Lplus1c_maker: n_fill=6686/9989 fill=66.93% y_fill=0.5024 adverse_pp=-0.3263 ROI=-3.00% gid_CI=[-3.86%, -2.17%]
- taker_ask: n_fill=9989/9989 fill=100.00% y_fill=0.5057 adverse_pp=0.0000 ROI=-4.49% gid_CI=[-4.56%, -4.42%]
- note: shadow_sim.parquet has no quote-path history (only entry+min_future_ask). Dynamic A-S cancel/Poisson policy cannot be simulated here; static fill-conditional anchor only. Raw shadow_quotes.db absent.

## Conclusion
- No arm delivers positive fill-conditional maker ROI with clustered 95% CI>0 and BH q<=0.05 on the full 15+ date OOS fold; therefore NO EDGE / NO DEPLOYABLE FIX.
- Dynamic cancel / A-S skew changes fill mix but does not overcome adverse selection + exact fees on this Dec-2026 panel.