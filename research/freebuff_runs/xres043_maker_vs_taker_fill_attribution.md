# XRES-043 — Maker-vs-Taker Fill Attribution — Resting-Limit Entry, Rebate/Fee Net Edge & Conditional-on-Fill Adverse Selection on Kalshi Sports

Source: https://x.com/SharpWallets/status/2136937295005753750 | https://x.com/helicerat0x/status/2136886967048516048 | related lead-lag: https://x.com/HiddenTerps/status/2136952075145838812

Mode: research only. Read-only derived parquet/jsonl inputs (no SQLite opened or written); no bets, trading APIs, live wiring, recorders, daemons, secrets, or git commit/push. All new files are under `research/freebuff_runs/`.

**VERDICT: NO EDGE** (`EDGE=False`, `deployable_edge=False`). No resting-limit variant, cancel rule, or segment reaches positive OOS net edge with game-clustered `t >= 3`. The served calibrated `model_p` is worse than the real Kalshi ask on this panel, and passive fills are adversely selected after the mandated fill-conditional haircut. **Recommendation: taker only / do not deploy passive maker execution.** Fee savings and hypothetical rebates are real cost reductions (~0.5–0.8 c/contract standard maker fee; ~1.3–2.2% of notional), but they do not overcome a −1.5 to −2.6 c negative edge.

## 1. Bottom line (verified numbers)

- **Coverage / F3 gate:** 18 ET slate dates (`2026-12-03`..`2026-12-25`), 60,470 settled ticker-sides, 30,235 tickers, 1,293,346 settled pregame quote rows; 159,398 spread ≤ 5c entries. **Model-positive legs (`model_p > real Kalshi ask`): 59,433 entries / 22,672 unique tickers / 18 dates** (post-fee subset 47,089). **F3 coverage gate = True** (≥15 ET dates and ≥23,000 settled legs). `translated_main_fair` used = 0. Sports in settled panel: NBA / NCAAB / NHL. NFL settled rows = 0; MLB/WNBA off-season absent. NO live rows (`pregame=True` only). Quote cadence median 30.03 min (p10 24.68 / p90 36.52; gap ≤ 5 min fraction 0.000).
- **Chronological split:** IS = 9 ET dates `2026-12-03..2026-12-11` (26,821 entries); OOS = 9 ET dates `2026-12-12..2026-12-25` (32,612 entries); game overlap = 0.
- **Taker baseline (real Kalshi ask, exact ceil taker fee 0.07):** n = 59,433; hit rate 44.87%; mean ask 45.50 c; mean taker fee 1.46 c; realized net edge **−2.09 c/contract**; **ROI −4.46%**; game-clustered `t = −5.22` (date `t = −5.52`), 95% gid CI [−2.88, −1.31] c; `P(bad | filled)` = **55.13%** (32,765 losing fills); close CLV −0.79 c; next-snapshot markout −0.84 c; +30 m entry markout −0.84 c; +60 m −0.82 c. Model-expected net edge was **+4.10 c/posted order** — the model is overconfident relative to realized outcomes.
- **Best maker variant (raw, no cancel):** `fair-3c` fill 20.69%, `y_fill` 44.51%, adverse vs all −0.46 pp, net edge −1.50 c, ROI −3.27%, `t = −1.97`; haircut-adjusted net edge −2.80 c, ROI −6.09%. `bid+1c`: fill 20.08%, `y_fill` 44.24%, adverse −0.63 pp, net edge −1.64 c, ROI −3.57%, `t = −2.23`; haircut-adjusted −3.00 c / −6.55%. **Every variant has negative OOS and IS net ROI; 0/22 segment walk-forward cells passes the t≥3 gate.**
- **Guardrail 3 (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`, 9,989 rows / 10 ET dates < 15-date formal gate):** `bid` fill 12.61%, `y_fill` 0.5270 vs `y_all` 0.5057, adverse vs all **+2.13 pp**, maker ceil ROI −0.97%; `bid+1c_passive` fill 25.11%, `y_fill` 0.5104, adverse **+0.47 pp**, ROI −1.78%. `E[y | ask_crosses_bid_pretip=1]` = 0.5270 (n=1,260) vs `=0` 0.5026 (n=8,729). The mandated CoS-064 negative adverse-selection haircut (**0.81–2.19 pp** by fill-rate bucket) was applied to every maker cell; raw shadow 10-date AS is positive, so the mandated haircut is conservative.
- **Fee economics:** standard ceil maker fee (rate 0.0175) saves **0.49–0.80 c/contract** vs taker (1.34–2.18% of notional) across variants; zero-maker-fee stress saves 6.4–7.0% of notional. At current recorded execution volume ($3,139.27 stake over 94 days → **$12,190/yr**), standard-fee savings are **$164–$265/yr**; per $1M notional **$13.4k–$21.8k/yr**; hypothetical 0.5 c/contract rebate is $124–$137/yr at current volume ($10.1k–$11.2k per $1M). Fee savings are far smaller than the negative edge.

## 2. Data and method

- **Inputs (read-only):** `research/freebuff_runs/xres037_work/panel_entries.parquet` and `panel_settled.parquet` (real Kalshi two-sided quotes from `quote_time_log` + settled `results.jsonl`; ET slate date from `game_start_utc` via `America/New_York`; Nov 28-29 excluded; void/scalar excluded; `model_source` translated rows dropped = 0); `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; `research/freebuff_runs/maker_fill_simulator.py`.
- **Universe:** model-positive = served calibrated `model_p` present and `model_p > real Kalshi ask` at the entry snapshot (naive pre-fee positive model edge, matching XRES-041 convention). Primary filters: pregame, `ask_valid`, 0 < bid ≤ ask < 1, spread ≤ 5c, at least one later pre-tip snapshot. Entry strata: nearest snapshot to T−180/90/60/30 min (entries span T−32.8 to T−266.8 min; all pregame > 30 m).
- **Fill model:** passive buy limit at cent-tick `L`; filled when strict future minimum ask ≤ L over strictly later snapshots before tip (same rule as `maker_fill_simulator.py`). Midpoint/microprice: `P_micro = (Bid*AskSize + Ask*BidSize)/(BidSize+AskSize)`; `micro−k` / `fair−k` use floor-to-cent minus k cents, capped at `ask − 1c` to stay passive.
- **Variants:** `bid`, `bid+1c/2c/3c/5c` (passive cap `min(bid+k, ask−1c)`), `micro−1c/2c/3c/5c`, `fair−1c/2c/3c/5c`.
- **Cancel rules:** `none`; `cancel_T5m` (fill only at future snapshots with `minutes_to_tip > 5`); `cancel_adv_micro1c` (cancel if future microprice falls ≥ 1 c below entry microprice before the first ask-crossing snapshot; same-snapshot crossing counts as fill, conservative).
- **Fees:** exact Kalshi ceil fee `ceil(rate*p*(1-p)*100)/100`; taker rate 0.07; maker standard rate 0.0175 (= 0.07/4, FBQ-400/CoS-064); zero-maker-fee and exact-no-ceil stresses reported. No maker rebate is paid by Kalshi in this model; rebate scenarios are hypothetical only.
- **Net edge / bad trade:** realized net edge = `hit − fill_price − fee` (cents/contract); net ROI = sum(`hit − (price+fee)`) / sum(`price+fee`) on fills; `P(bad | filled)` = losing fills / total fills (`bad = hit=0`). Model net edge = `model_p − L − fee`.
- **t-stat gate:** cluster-robust mean/SE/t with game (`gid`) and ET-date clusters; gate = OOS fill-conditional net edge > 0, net ROI > 0, game-clustered t ≥ 3, and uncond posted net edge > 0.
- **Markout limitation:** requested **+30s and +120s markouts are NOT ESTIMABLE**: the quote archive cadence is ~30 min and `shadow_sim` retains only pre-tip minimum ask (no post-entry quote series). Reported proxies: next snapshot after fill (≈30 min cadence), +30 m and +60 m entry-based mid markouts, and close CLV. **Sharp-book close per ticker is NOT ESTIMABLE** in the allowed Dec-2026 archive; CLV uses last pregame real Kalshi mid (`mid_close`). **True cross-venue Kalshi-led-Polymarket flag is NOT ESTIMABLE** (no minute-level Polymarket tape; FBQ-731 found zero timestamp overlap); a causal Kalshi own-tape prior-snapshot move proxy (`mid_entry − prev_mid ≥ 1 c`) is reported. Live regime and pre-combo resting-limit entry are NOT ESTIMABLE (quote archive pregame-only; combo RFQ fills have no resting book series).

## 3. Headline execution attribution (pooled model-positive, no cancel rule)

`P(bad|all)` = 55.13% for this universe. Offsets 1/2/3/5 c above bid raise `P(bad|filled)` to **55.76% / 56.24% / 56.09% / 56.19%** (bad fills 6,654 / 8,424 / 9,027 / 9,201 respectively). Source example 10/100 → 10/28 is directionally analogous: conditioning on fill increases the bad-trade share, but here the lift is small (+0.6 to +1.1 pp) because the model-positive universe already has a ~55% loss rate.

| Variant | Fill % | P(bad\|fill) | y_fill | AS vs all (pp) | Net edge (c) | Haircut-adj edge (c) | ROI fill | ROI haircut | t_gid | Uncond edge (c/posted) | Missed realized (c/posted) | Missed model EV (c/posted) | CLV close (c) | Markout next (c) | +30m (c) | +60m (c) | TTF median (min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Taker at ask | 100.0% | 55.13% | 0.4487 | 0.00 | −2.09 | −2.09 | −4.46% | −4.46% | −5.22 | −2.09 | 0.00 | 0.00 | −0.79 | −0.84 | −0.84 | −0.82 | 0 |
| bid | 11.28% | 55.17% | 0.4483 | −0.05 | −1.71 | −3.90 | −3.67% | −8.38% | −1.75 | −0.19 | −1.69 | +3.51 | −0.93 | −0.84 | −0.29 | −0.32 | 55.9 |
| bid+1c | 20.08% | 55.76% | 0.4424 | −0.63 | −1.64 | −3.00 | −3.57% | −6.55% | −2.23 | −0.33 | −1.43 | +3.16 | −0.81 | −0.72 | −0.41 | −0.40 | 38.2 |
| bid+2c | 25.20% | 56.24% | 0.4376 | −1.11 | −1.83 | −2.64 | −4.01% | −5.79% | −2.75 | −0.46 | −1.24 | +3.00 | −0.87 | −0.80 | −0.55 | −0.53 | 37.0 |
| bid+3c | 27.08% | 56.09% | 0.4391 | −0.96 | −1.80 | −2.61 | −3.94% | −5.71% | −2.80 | −0.49 | −1.20 | +2.95 | −0.92 | −0.86 | −0.63 | −0.61 | 36.6 |
| bid+5c | 27.55% | 56.19% | 0.4381 | −1.06 | −1.74 | −2.55 | −3.81% | −5.59% | −2.71 | −0.48 | −1.21 | +2.93 | −0.94 | −0.89 | −0.66 | −0.64 | 36.6 |
| micro−1c | 4.82% | 54.20% | 0.4580 | +0.65 | −2.64 | −4.83 | −5.46% | −9.98% | −1.75 | −0.13 | −1.82 | +3.83 | −1.06 | −1.07 | −0.03 | −0.08 | 61.1 |
| micro−2c | 1.72% | 52.05% | 0.4795 | +2.23 | −2.35 | −4.54 | −4.67% | −9.02% | −0.99 | −0.04 | −2.00 | +4.02 | −1.29 | −1.51 | +0.43 | +0.31 | 65.8 |
| fair−3c | 20.69% | 55.49% | 0.4451 | −0.46 | −1.50 | −2.80 | −3.27% | −6.09% | −1.97 | −0.31 | −1.45 | +2.91 | −0.95 | −0.92 | −0.62 | −0.60 | 37.0 |

Notes:
- **Missed-edge cost:** because the model is overconfident, the model-EV of unfilled legs is positive (+2.9 to +4.0 c/posted order), but the **realized** taker P&L of unfilled legs is negative (−1.2 to −2.0 c/posted order; e.g. bid+1c unfilled realized −1.78 c/leg). Not filling avoided realized losses; the missed model EV is not real money at this hit rate.
- **Cancel rules:** `cancel_T5m` removes almost no fills (bid 6,706→6,696; bid+1c 11,933→11,918) and slightly improves edge (bid −1.71→−1.67 c; bid+1c −1.64→−1.60 c; still negative). `cancel_adv_micro1c` removes ~8–10% of fills (bid 6,706→6,128; bid+1c 11,933→11,172) and moves edge only slightly (bid −1.68 c, bid+1c −1.55 c, bid+3c −1.84 c; all negative). None clears t≥3.
- **+30s/+120s not estimable**; next-snapshot/adverse markouts are negative for every variant, and close CLV is −0.81 to −1.29 c (worse for microprice offsets).
- **Time-to-fill** is snapshot-resolution: median 36.6–55.9 min for bid offsets, 61–66 min for microprice offsets; this is a lower-bound resolution, not intraday seconds.

## 4. Mandatory Guardrail 3 — maker_fill_simulator on shadow_sim

`fbq404_work/shadow_sim.parquet`: 9,989 rows, 10 ET dates (`2026-12-08`..`2026-12-21`), **10 dates < 15-date formal gate → diagnostic only, no maker-claim allowed from this cache alone**.

| Policy | n | fills | fill rate | y_all | y_fill | AS vs all (pp) | AS vs unfilled (pp) | ROI maker fee | ROI taker-fee stress | gid 95% CI | date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| bid | 9,989 | 1,260 | 12.61% | 0.5057 | 0.5270 | +2.13 | +2.44 | −0.97% | −2.28% | [−5.86%, +4.14%] | [−5.10%, +3.25%] |
| bid+1c_passive | 9,989 | 2,508 | 25.11% | 0.5057 | 0.5104 | +0.47 | +0.63 | −1.78% | −2.89% | [−5.14%, +1.50%] | [−4.58%, +1.14%] |
| mid | 9,989 | 2,613 | 26.16% | 0.5057 | 0.5086 | +0.30 | +0.40 | −2.24% | −3.33% | [−5.49%, +0.92%] | [−5.10%, +0.57%] |

- `E[y | ask_crosses_bid_pretip=1]` = **0.52698** (n=1,260) vs `=0` **0.50258** (n=8,729); strict crossing `min ask <= L` at bid and bid+1c.
- Shadow model-positive subset (n=4,047, 10 dates): bid fill 11.51% (466 fills), y_fill 0.5429 vs y_all 0.4618 (AS +8.11 pp), maker ROI +2.03%; bid+1c fill 22.44% (908), y_fill 0.4901, AS +2.83 pp, ROI −0.93%. Diagnostic only (10 dates).
- Shadow offset curve (all rows): fill rate 12.61/25.11/30.50/32.60/32.87% and maker ROI −0.97/−1.78/−2.48/−2.21/−2.30% for offsets 0/1/2/3/5 c above bid; AS vs all +2.13/+0.47/+0.47/+0.60/+0.49 pp.
- **Mandated adverse-selection haircut:** CoS-064 0.81–2.19 pp range applied to every maker cell (bid 2.19 pp, bid+1c 0.81 pp, linear/clamped by fill rate). The raw shadow 10-date cache shows positive AS, so applying the negative haircut is conservative. Quote-panel consistency via `maker_fill_simulator`: bid 6,706 fills / 11.28% / ROI −3.67%; bid+1c 11,933 / 20.08% / ROI −3.57%, matching the custom replay exactly.

## 5. Segment stratification and optimal resting offset (walk-forward)

Walk-forward choice: select variant/cancel on IS by highest unconditional posted net edge (IS `n_fill ≥ 30` and `fill_rate ≥ 10%`), then evaluate once on OOS. Deployment gate requires positive OOS fill-cond net ROI, `t_gid ≥ 3`, and positive uncond net edge. **0/22 cells pass.** Counts: 14 `taker_only_adverse_selection_or_no_improvement`, 5 `rest_improves_vs_taker_no_EDGE_t3_not_met`, 1 `taker_only_insufficient_oos_fills`.

| Segment | Taker OOS ROI | IS-selected resting rule | OOS fills | OOS fill % | y_fill | AS vs all (pp) | OOS net edge (c) | Haircut-adj edge (c) | OOS ROI | OOS t_gid | Recommendation |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Overall | −4.64% | bid / cancel_adv_micro1c | 3,361 | 10.3% | 0.425 | −1.0 | −2.91 | −5.10 | −6.42% | −2.36 | taker only |
| NBA | −7.11% | bid / none | 2,582 | 13.0% | 0.344 | −1.9 | −4.68 | −6.83 | −11.98% | −3.90 | taker only |
| NCAAB | −3.11% | bid+1c / cancel_adv_micro1c | 2,072 | 18.5% | 0.535 | +2.0 | −0.61 | −2.14 | −1.13% | −0.30 | rest improves vs taker, no EDGE (t<3, ROI<0) |
| NHL | +3.68% | fair−5c / none | 138 | 8.6% | 0.790 | +0.9 | +7.68 | +5.49 | +10.77% | +1.73 | taker only — t<3, n small; no EDGE |
| player_prop | −5.66% | bid / none | 2,681 | 12.5% | 0.360 | −3.3 | −4.09 | −6.28 | −10.19% | −3.48 | taker only |
| total | −1.03% | bid+1c / cancel_adv_micro1c | 1,013 | 18.3% | 0.503 | −2.6 | −1.16 | −2.72 | −2.26% | −0.34 | taker only |
| spread | −5.13% | bid+1c / cancel_T5m | 1,079 | 20.6% | 0.567 | +6.3 | −0.02 | −1.33 | −0.04% | −0.01 | rest improves vs taker, no EDGE |
| moneyline | −6.09% | bid / none | 36 | 9.1% | 0.500 | +5.1 | −8.11 | −10.30 | −13.96% | −1.08 | rest per-posted improves (few fills), fill-cond worse, no EDGE |
| <60c | −12.62% | bid / cancel_adv_micro1c | 1,963 | 10.5% | 0.218 | +5.3 | −2.16 | −4.35 | −9.02% | −1.66 | rest improves vs taker, no EDGE |
| 60–85c | −1.47% | bid / cancel_T5m | 1,190 | 14.1% | 0.681 | −6.5 | −3.62 | −5.65 | −5.05% | −1.50 | taker only |
| >85c | −3.04% | bid+1c / none | 841 | 15.6% | 0.851 | −3.6 | −4.30 | −6.17 | −4.81% | −2.22 | taker only |
| lead-lag proxy: flat/down | −4.74% | bid / cancel_T5m | 3,280 | 10.9% | 0.421 | −0.9 | −3.04 | −5.23 | −6.74% | −2.32 | taker only |
| lead-lag proxy: prior up ≥1c | −3.29% | bid+1c / cancel_adv_micro1c | 621 | 26.4% | 0.461 | −3.8 | −0.92 | −1.73 | −1.95% | −0.47 | taker only |
| lead-lag proxy: unknown | −8.26% | bid+3c / cancel_adv_micro1c | 63 | 29.9% | 0.460 | +2.9 | +2.83 | +2.02 | +6.54% | +0.42 | rest improves, no EDGE (t<3, n=63) |
| side YES | −6.48% | bid / cancel_adv_micro1c | 1,712 | 10.3% | 0.331 | −0.4 | −3.31 | −5.50 | −9.09% | −2.06 | taker only |
| side NO | −3.42% | bid / cancel_T5m | 1,790 | 11.2% | 0.526 | −1.3 | −2.35 | −4.54 | −4.28% | −1.27 | taker only |

Horizon detail (not all in table): T−180 taker OOS −4.06%, chosen bid/cancel_adv_micro1c OOS −4.69% (t −1.59); T−90 taker −4.74%, chosen bid/cancel_adv −7.79% (t −2.38); T−60 taker −4.99%, chosen bid+1c/cancel_T5m −7.22% (t −2.26); T−30 OOS only 17 entries/5 fills → insufficient. **Market-type note:** “player-floor YES” is represented by the player-prop YES side; the player-prop YES OOS taker ROI is −6.48% and the best maker rule is −9.09% (t −2.06), so it is taker only, not a maker candidate. **Lead-lag flag:** true Kalshi-led-Polymarket repricing is not observable; the Kalshi own-tape proxy shows no segment passing the gate (prior-up segment bid+1c OOS ROI −1.95%, t −0.47).

## 6. Fee savings / rebate capture at current volume

Current recorded execution volume basis: `data/real_kalshi_combos.jsonl` stake sum = $3,139.27 over 2026-09-24..2026-12-27 (94 days) → **$12,189.72/yr** run-rate; results scale linearly with actual live notional (also shown per $1M).

| Variant | Fee saving (c/contract) | Saving % notional | Annual at $12.2k/yr (standard fee) | Annual per $1M notional | Zero-maker-fee stress per $1M | Hypothetical 0.5c/contract rebate per $1M |
|---|---:|---:|---:|---:|---:|---:|
| bid | 0.640 | 1.73% | $210.5 | $17,268 | $60,996 | $10,981 |
| bid+1c | 0.561 | 1.53% | $186.7 | $15,313 | $67,072 | $11,142 |
| bid+2c | 0.511 | 1.40% | $171.0 | $14,031 | $69,785 | $11,214 |
| bid+3c | 0.491 | 1.35% | $165.2 | $13,550 | $69,710 | $11,184 |
| bid+5c | 0.485 | 1.34% | $163.8 | $13,437 | $69,850 | $11,224 |
| micro−1c | 0.685 | 1.89% | $229.8 | $18,851 | $59,592 | $10,539 |
| micro−2c | 0.795 | 2.18% | $265.2 | $21,753 | $54,422 | $10,142 |
| fair−3c | 0.546 | 1.48% | $180.1 | $14,777 | $67,229 | $11,109 |

Exact-no-ceil maker fee stress at current volume: $555–$733/yr (bid+1c $700/yr, bid $627/yr). Rebate scenarios are hypothetical: Kalshi does not pay a maker rebate in this model; the source wallet’s Polymarket LP rewards are not transferable to Kalshi. Fee savings alone cannot turn the negative realized edge positive: standard-fee saving 0.5–0.8 c/contract is less than the −1.5 to −2.6 c negative edge across variants.

## 7. Verdict, counterargument, and recommendation

- **Verdict:** **NO EDGE** (`EDGE=False`, `deployable_edge=False`). The strongest counterargument is that convert-to-maker should turn 2–3 c of taker fee/spread into maker fee/spread capture and lift net edge; tested head-on, passive fills only capture 0.5–0.8 c of fee saving, lose 0.5–2.2 c of adverse selection, and the underlying model-positive universe has a −2.09 c taker net edge because `model_p` is miscalibrated (model expected +4.10 c vs realized −2.09 c). After the mandated 0.81–2.19 pp AS haircut, every maker variant is −2.5 to −4.8 c net edge. No segment or cancel rule reaches positive OOS t≥3.
- **Recommendation:** **stay taker only / do not alter the live executor or cash-out logic for passive maker entries.** If execution cost is optimized later after model recalibration, bid+1c with T−5m cancel is the least-bad fee-capture shape (fee saving 0.56 c, fill 20.1%), but it still loses money here and must not be deployed as an edge. Revisit only after the served model beats the Kalshi ask out-of-sample and with higher-cadence live quotes (to measure the requested +30s/+120s markouts, true sharp close, and cross-venue lead-lag flag).

## 8. Artifacts and hygiene

- Script: `research/freebuff_runs/xres043_maker_vs_taker_fill_attribution.py` (ran on Agent37 Tier 2, 8 GB; job 43 s).
- Result JSON: `research/freebuff_runs/xres043_maker_vs_taker_fill_attribution.json` (compact eval JSON; full grid, segment grid, optimal-offset table, guardrail output).
- Report: `research/freebuff_runs/xres043_maker_vs_taker_fill_attribution.md`.
- Intermediate work files, input copies, local smoke JSON, and Agent37 logs deleted per non-winner disk hygiene; shared input parquets untouched; no existing git-tracked report overwritten (targets verified untracked); read-only parquet/jsonl inputs only; no SQLite opened/written; no bets/APIs/secrets/live wiring/git commit/push.
