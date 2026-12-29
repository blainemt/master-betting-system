# FBQ-441 — Dynamic Cancel-on-Steam & Spread-Widening Toxicity Gate for Passive Kalshi Maker Execution

**Verdict: NO EDGE** | EDGE=false DEPLOYABLE_FIX=false | B=2000 game+date clustered bootstrap, BH+Holm (5-test OOS family)

## Strongest counterargument (tested head-on)

- **Snapshot cadence is too slow to outrun informed flow.** Median per-(ticker,side) snapshot gap is 30.1 min (mean 46.1); after the ~180m entry there are only ~5 future snapshots. Toxicity and crossing therefore usually land in the same observed snapshot, and with the mandated 1-snapshot latency the cancel cannot rescue those fills. The gate below prices this in rather than assuming instant reaction.
- **Trigger (c) as stated (cross-book consensus) is untestable on Dec-2026 F3.** Read-only diagnostics: `fs_parlay_legs` real-vig max date = 2026-04-16; `odds_hist.prop_lines` max snapshot = 2026-10-21T01:00:36Z. No Dec-2026 sportsbook consensus time series exists; trigger (c) is therefore implemented as the Kalshi-side mid-move proxy (own-side mid falls >=2c from entry) and labelled as such everywhere. No synthetic (`translated_main_fair`) price is used anywhere.
- **Calibration does not transfer.** Blind T-30/T-60 arms in SLQ-045 and the parents' fill sims show adverse selection is date-regime dependent (guardrail band -0.81pp to -2.19pp; XRES-029 thin AS -0.69pp). This run therefore freezes prompt thresholds (2c / 0.50 / 2c) a priori, uses the first half of ET dates only descriptively plus a secondary calib-selected grid, and judges strictly on the second-half OOS dates with leave-one-date-out ranges.

## Protocol & guardrails

- Panel: 922,039 real-Kalshi quote rows, 19 ET dates (2026-12-03..2026-12-23), 28,841 tickers joined to settled `results.jsonl`. ET `slate_date` from `game_start_utc` (America/New_York); Nov 28-29 excluded. Guardrail-2 coverage (15+ dates, 23k+ legs): **true**.
- Entries: one per (ticker,side), snapshot in (135,270] min-to-tip closest to 180m: n=51,401 legs, 17 ET dates, 778 games, median entry 171m, median future snapshots 5. Entry spread <=0.05; settled only (voids/DNP excluded by construction).
- Split: calib 2026-12-03..2026-12-11 (9 dates) -> strict OOS 2026-12-12..2026-12-23 (8 dates). `train_seasons`/`test_seasons` logged in JSON + preds parquet.
- Arms on the IDENTICAL entry cohort: (a) taker @ask (fill=1, taker fee ceil 0.07); (b) naive maker @bid (maker fee ceil 0.0175, fill iff later pre-tip ask<=L); (c) blind T-60 (fill iff crossing snapshot minutes_to_tip>60); (d) dynamic (spread widening >2c vs entry OR own-OBI drop >=0.50 OR own-mid drop >=2c proxy; 1-snapshot latency: fills at trigger and trigger+1 count, cancelled from trigger+2).
- Trigger ever-fire rates (full panel at primary thresholds): spread 4.0%, OBI 40.6%, mid-proxy 8.7%, any 47.8%.
- Guardrail 3: `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded, absent); dynamic gate cannot run there (no quote path) — anchor only, §3.

## 1. Primary arms — calib & strict OOS (B=2000, gid- & date-clustered 95% CIs)

| Split|Arm|n|fill n (rate)|E[y\|fill]|AS vs all (pp)|Fill-ROI [gid CI] [date CI]|
|---|---|---:|---:|---:|---:|---|
| calib|taker|21557|21557 (100.0%)|0.4969|0.00|-4.68% [-4.81%, -4.57%] [-4.86%, -4.50%]|
| calib|naive_bid|21557|3533 (16.4%)|0.4970|0.01|-1.20% [-4.34%, +2.08%] [-3.16%, +0.51%]|
| calib|blind_t60|21557|1885 (8.7%)|0.5103|1.34|-3.11% [-7.48%, +1.38%] [-6.29%, -0.26%]|
| calib|dynamic_bid|21557|3066 (14.2%)|0.5007|0.37|-1.30% [-4.69%, +2.17%] [-3.67%, +0.39%]|
| oos|taker|29844|29844 (100.0%)|0.4994|0.00|-4.50% [-4.56%, -4.44%] [-4.62%, -4.38%]|
| oos|naive_bid|29844|5341 (17.9%)|0.4522|-4.72|-5.93% [-8.88%, -3.11%] [-7.17%, -4.70%]|
| oos|blind_t60|29844|2829 (9.5%)|0.4556|-4.37|-5.99% [-9.68%, -2.24%] [-10.57%, -2.21%]|
| oos|dynamic_bid|29844|4592 (15.4%)|0.4501|-4.92|-5.48% [-8.38%, -2.61%] [-7.43%, -3.67%]|

- OOS dynamic−taker ROI diff: gid CI [-3.89%, +1.92%], date CI [-3.00%, +0.92%].
- OOS AS improvement (dynamic − naive, E[y|fill]−E[y|all]): point -0.20pp (gate needs >= +2.00pp); gid CI [-0.86%, +0.43%], date CI [-0.76%, +0.49%] (CI values in pp).

## 2. Secondary arms (OOS point + CIs)

| Arm|fill rate|AS vs all (pp)|Fill-ROI [gid CI] [date CI]|
|---|---:|---:|---|
| dynamic_bid_instant|13.8%|-4.90|-5.47% [-8.53%, -2.38%] [-7.88%, -3.39%]|
| naive_1c|31.3%|-3.76|-5.43% [-7.40%, -3.50%] [-6.09%, -4.90%]|
| dynamic_1c|27.7%|-3.91|-5.18% [-7.27%, -3.23%] [-6.27%, -4.40%]|
| dyn_spread_only|17.8%|-4.75|-5.96% [-8.88%, -3.08%] [-7.11%, -4.77%]|
| dyn_obi_only|15.5%|-4.91|-5.56% [-8.43%, -2.67%] [-7.63%, -3.65%]|
| dyn_mid_only|17.8%|-4.72|-5.83% [-8.65%, -2.96%] [-7.04%, -4.68%]|
| dyn_spread_obi|15.5%|-4.91|-5.54% [-8.46%, -2.67%] [-7.49%, -3.67%]|

### Calibration grid (calib only; mid=2c proxy fixed) & calib-selected arm on OOS

- Calib-selected arm: **none** — no grid cell reached the calib fill>=15% eligibility floor (max calib fill 14.7%); the toxicity gate already cancels too much flow on the calibration half to be deployable at higher fill. The prompt-fixed thresholds above remain the primary (ineligible-by-fill on calib too: 14.2%).
| spread thr|OBI thr|calib fill|calib AS pp|calib ROI|
|---:|---:|---:|---:|---:|
| 0.01|0.30|13.2%|0.52|-0.91%|
| 0.01|0.50|13.8%|0.61|-1.00%|
| 0.01|0.70|14.3%|0.58|-0.90%|
| 0.02|0.30|13.6%|0.33|-1.18%|
| 0.02|0.50|14.2%|0.37|-1.30%|
| 0.02|0.70|14.7%|0.39|-1.17%|
| 0.03|0.30|13.6%|0.22|-1.27%|
| 0.03|0.50|14.3%|0.29|-1.38%|
| 0.03|0.70|14.7%|0.32|-1.23%|

### Leave-one-date-out (OOS dates, dynamic vs naive)

| excluded date|dyn ROI|dyn fill|dyn AS pp|naive ROI|naive AS pp|
|---|---:|---:|---:|---:|---:|
| 2026-12-12|-6.10%|15.9%|-5.61|-6.07%|-5.11|
| 2026-12-13|-4.96%|15.1%|-4.87|-5.60%|-4.72|
| 2026-12-16|-5.40%|15.0%|-4.72|-5.59%|-4.62|
| 2026-12-17|-5.49%|15.3%|-4.66|-5.92%|-4.51|
| 2026-12-18|-5.56%|15.5%|-4.55|-5.98%|-4.29|
| 2026-12-21|-5.85%|15.5%|-4.91|-6.26%|-4.63|
| 2026-12-22|-5.61%|15.4%|-5.08|-6.29%|-5.00|
| 2026-12-23|-4.90%|15.3%|-5.02|-5.72%|-4.90|
- LODO dynamic OOS ROI range: -6.10% .. -4.90% (point OOS -5.48%). Widest single-date influence identifies date-regime fragility.

## 3. Guardrail-3 shadow anchor (`fbq404_work/shadow_sim.parquet`, FBQ-400 simulator)

| Band\|limit|n|fill rate|AS vs all (pp)|AS vs unfilled (pp) [date CI]|maker ROI filled [gid CI] [date CI]|
|---|---:|---:|---:|---|---|
| ALL|bid|9989|0.126|2.13|2.44 [-0.74%, +5.85%]|-0.97% [-6.04%, +4.23%] [-5.01%, +3.29%]|
| ALL|bid1c|9989|0.251|0.47|0.63 [-2.54%, +3.86%]|-1.78% [-4.98%, +1.59%] [-4.62%, +1.12%]|
| 40-65|bid|1345|0.212|0.37|0.47 [-8.94%, +10.14%]|-0.87% [-15.53%, +11.94%] [-14.36%, +12.64%]|
| 40-65|bid1c|1345|0.300|-0.23|-0.34 [-7.64%, +7.00%]|-2.92% [-13.30%, +6.65%] [-12.10%, +5.93%]|
| 65-90|bid|2903|0.150|-1.87|-2.20 [-5.25%, +0.87%]|-0.12% [-4.98%, +4.48%] [-3.77%, +3.06%]|
| 65-90|bid1c|2903|0.277|0.10|0.13 [-1.86%, +2.56%]|+0.62% [-2.63%, +4.02%] [-1.78%, +3.39%]|
- Shadow panel has no quote path, so the dynamic cancel cannot be simulated there; it anchors the naive fill-conditional AS (-0.81pp to -2.19pp guardrail band) that the gate must overcome.

## 4. Multiplicity (OOS 5-test family)

| Test|p (gid)|BH q (gid)|Holm (gid)|p (date)|BH q (date)|Holm (date)|
|---|---:|---:|---:|---:|---:|---:|
| oos_dynamic_roi>0|1.0000|1.0000|1.0000|1.0000|1.0000|1.0000|
| oos_naive_roi>0|1.0000|1.0000|1.0000|1.0000|1.0000|1.0000|
| oos_t60_roi>0|0.9995|1.0000|1.0000|1.0000|1.0000|1.0000|
| oos_taker_roi>0|1.0000|1.0000|1.0000|1.0000|1.0000|1.0000|
| oos_dyn_minus_taker>0|0.7316|1.0000|1.0000|0.8316|1.0000|1.0000|

## 5. Verdict

- OOS dynamic (strict bid, 1-snap latency): fill 15.4% (gate >=20%), fill-ROI -5.48% vs taker -4.50% (gate: >taker and >0), AS vs all -4.92pp vs naive -4.72pp (AS gain -0.20pp; DEPLOYABLE_FIX needs >=2.00pp). BH q / Holm (gid family): dynamic 1.0000/1.0000, diff 1.0000/1.0000 (gate <=0.05), gid CI [-8.38%, -2.61%], date CI [-7.43%, -3.67%] (both must exclude 0).
- **Verdict: NO EDGE.** EDGE conditions are not met on the strict OOS half; see §1/§4.
- Limitations: (i) ~30m snapshot cadence — fills/triggers inside an interval are unobserved, latency modelled discretely (trigger+1); (ii) trigger (c) is a Kalshi-mid proxy (no Dec-2026 sportsbook consensus series exists — diagnosed above); (iii) OBI uses yes bid/ask sizes as logged (noisy, fires often); (iv) both YES and NO legs of a ticker enter as separate legs (parents' convention; gid/date clustering accounts for dependence); (v) DNP/void tickers are excluded via settled-only join; (vi) single ~180m entry horizon (later entries have less runway to observe steam — the 60m sensitivity in parents is worse).
- Next step if pursued: sub-minute quote/order-book capture with queue position; a 30m-cadence cancel cannot reliably beat informed flow to a resting bid.

Artifacts: `fbq441_toxic_flow_cancel_on_steam_maker_gate.py/.json/.md`, `fbq441_toxic_flow_cancel_on_steam_maker_gate_oos_preds.parquet` (per-row fills + `train_seasons`/`test_seasons`).
