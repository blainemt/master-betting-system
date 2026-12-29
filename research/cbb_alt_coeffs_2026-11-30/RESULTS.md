# NCAAB alt-line coefficient tests (paper only)

Generated 2026-11-30T22:41:00.948702-08:00 (America/Los_Angeles). PREREG frozen first in `PREREG.md`. Seed 20261130, 1000 game-clustered bootstrap draws.

Official features rebuilt with `research/cbb/model.py --through 2026-12-01` and `evaluate.py` from the `0e0f4245f` data rebuild. Historical 2025–26 `raw_margin` matches the stale file to ~1e-11 (leak-free logic unchanged).

**Promotion status: NON-EVIDENCE.** This official model's probability was not captured with a Kalshi ask before start (T0 n_ask=0). Retrospective last-pregame asks and DraftKings closes are reported honestly and cannot promote a factor.

`late_game_fouling` was not constructed (no historical PBP / end-game FTA splits).

## Honest summary (read this first)

**Promotion status remains NON-EVIDENCE.** T0 n_ask=0: this official model's `p` was never captured with a live Kalshi ask before start.

- **No factor beat DraftKings closing prices** in 2025, 2026, or 2027. In every window the 95% CI for (Brier adj − Brier DK de-vig close) has an upper bound ≥ 0. Most are strictly worse. DK main-line de-vig probabilities sit near 0.5 (typical −110/−110), so Brier_close ≈ 0.25; the adjusted model is at ~0.25–0.28.
- **No factor beat the 2027 Kalshi last pregame yes-ask** (the denser sample: ~16 alt contracts/game, ask Brier ~0.14–0.17). All 2027 vs-ask CIs are positive (adj worse than the ask).
- Table rows labeled "Beats price OOS" are **2026 Kalshi last asks only**. That sample is thin (one total or spread contract per game, n_ask ≈ 750–956), 21.8% of 2026 last total asks are ≥ $0.90, and ask Brier is ~0.25–0.27. The official *baseline* already beats those wide asks by a similar margin. That is not a factor edge and cannot promote.

What is new and scored, versus actuals (not prices):

- **coaching_pace** is the cleanest association: last-5 combined prior tempo has a positive OOS slope on totals (2026: +0.35 [0.27, 0.43], n=6,109; 2027: +0.40 [0.25, 0.55], n=1,541) and lowers RMSE vs the official baseline in all three windows. It still does not beat DK closes or 2027 Kalshi asks.
- **fatigue_rest** has a real but **opposite-sign** association vs the pre-registered "more rest helps" hypothesis (2026 slope −0.27 [−0.35, −0.20]; 2027 −0.30 [−0.40, −0.20]), same confound noted on the earlier cbb_track. RMSE vs baseline improves in 2026/2027; prices are not beaten.
- **form_l3** shows a small positive continuation slope vs actuals in all windows; 2027 RMSE is worse than baseline; prices are not beaten.
- **late_game_fouling** is NON-EVIDENCE (not constructible): no historical PBP or late-game FTA splits.
- Blowout-rest, B2B, travel, foul-tendency, and 3-point matchup do not have a stable OOS RMSE improvement *and* a vs-price win. Travel miles are missing for 21.9% of rows (gazetteer gaps).


## Results

| Factor | Window | n (games) | n_DK | n_ask | OOS Brier adj / base / price | OOS logloss adj / price | RMSE diff (adj−base) | Vs-actuals slope [95% CI] | Verdict |
|---|---|---:|---:|---:|---|---|---|---|---|
| coaching_pace | 2026 | 6109 | 5732 | 956 | 0.2579 / 0.2606 / 0.2500 | 0.7103 / 0.6932 | -0.1235 | +0.3506 [+0.2705, +0.4278] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| coaching_pace | 2027 | 1541 | 1301 | 1163 | 0.2534 / 0.2561 / 0.2499 | 0.7015 / 0.6930 | -0.2337 | +0.3987 [+0.2535, +0.5540] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| coaching_pace | 2025 | 6012 | 5758 | 0 | 0.2564 / 0.2594 / 0.2499 | 0.7065 / 0.6929 | -0.1284 | +0.3077 [+0.2333, +0.3847] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| coaching_blowout_rest_margin | 2026 | 6197 | 5713 | 852 | 0.2705 / 0.2720 / 0.2500 | 0.7392 / 0.6932 | +0.0056 | -0.0827 [-0.7516, +0.6382] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| coaching_blowout_rest_margin | 2027 | 1591 | 1302 | 1112 | 0.2780 / 0.2777 / 0.2496 | 0.7588 / 0.6924 | +0.0915 | -0.9312 [-2.1995, +0.3282] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| coaching_blowout_rest_margin | 2025 | 6164 | 5760 | 0 | 0.2628 / 0.2660 / 0.2499 | 0.7216 / 0.6929 | +0.0934 | +0.5169 [-0.1293, +1.1795] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| coaching_blowout_rest_total | 2026 | 6197 | 5733 | 956 | 0.2597 / 0.2606 / 0.2500 | 0.7140 / 0.6932 | +0.0181 | +0.4363 [-0.4294, +1.2850] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| coaching_blowout_rest_total | 2027 | 1591 | 1302 | 1164 | 0.2560 / 0.2560 / 0.2499 | 0.7068 / 0.6930 | +0.0342 | -0.0090 [-1.6180, +1.5367] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| coaching_blowout_rest_total | 2025 | 6164 | 5760 | 0 | 0.2584 / 0.2594 / 0.2499 | 0.7108 / 0.6929 | -0.0180 | +0.8664 [-0.0252, +1.7024] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| coaching_foul_tendency | 2026 | 6109 | 5732 | 956 | 0.2596 / 0.2606 / 0.2500 | 0.7139 / 0.6932 | +0.0217 | -11.9124 [-17.0622, -6.8815] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| coaching_foul_tendency | 2027 | 1541 | 1301 | 1163 | 0.2571 / 0.2561 / 0.2499 | 0.7092 / 0.6930 | +0.0582 | -7.3670 [-17.4613, +3.1400] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| coaching_foul_tendency | 2025 | 6012 | 5758 | 0 | 0.2583 / 0.2594 / 0.2499 | 0.7105 / 0.6929 | -0.0173 | -6.5295 [-12.2178, -1.4023] | Association vs actuals only; not an edge / not a promotion |
| fatigue_b2b | 2026 | 6300 | 5714 | 852 | 0.2733 / 0.2720 / 0.2500 | 0.7457 / 0.6932 | +0.0033 | -0.7135 [-2.6489, +1.4013] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| fatigue_b2b | 2027 | 1645 | 1302 | 1112 | 0.2777 / 0.2777 / 0.2496 | 0.7577 / 0.6924 | -0.0814 | +3.9219 [-1.8966, +9.7648] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| fatigue_b2b | 2025 | 6292 | 5762 | 0 | 0.2659 / 0.2661 / 0.2499 | 0.7285 / 0.6929 | -0.0028 | +1.7911 [-0.0433, +3.6583] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| fatigue_rest | 2026 | 6197 | 5713 | 852 | 0.2691 / 0.2720 / 0.2500 | 0.7364 / 0.6932 | -0.1078 | -0.2695 [-0.3481, -0.1979] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| fatigue_rest | 2027 | 1591 | 1302 | 1112 | 0.2775 / 0.2777 / 0.2496 | 0.7589 / 0.6924 | -0.1144 | -0.3003 [-0.4014, -0.1970] | Association vs actuals only; not an edge / not a promotion |
| fatigue_rest | 2025 | 6164 | 5760 | 0 | 0.2635 / 0.2660 / 0.2499 | 0.7241 / 0.6929 | +0.0225 | -0.2248 [-0.3029, -0.1432] | Association vs actuals only; not an edge / not a promotion |
| fatigue_travel | 2026 | 4975 | 4943 | 751 | 0.2651 / 0.2716 / 0.2501 | 0.7276 / 0.6934 | -0.1377 | +0.0001 [-0.0003, +0.0006] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| fatigue_travel | 2027 | 1112 | 1109 | 947 | 0.2801 / 0.2794 / 0.2496 | 0.7667 / 0.6923 | +0.2784 | +0.0005 [-0.0003, +0.0013] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| fatigue_travel | 2025 | 4978 | 4972 | 0 | 0.2611 / 0.2660 / 0.2499 | 0.7181 / 0.6930 | -0.0876 | +0.0006 [+0.0002, +0.0010] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| form_l3 | 2026 | 6012 | 5711 | 852 | 0.2668 / 0.2719 / 0.2500 | 0.7311 / 0.6932 | -0.0056 | +0.0732 [+0.0423, +0.1028] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| form_l3 | 2027 | 1488 | 1301 | 1111 | 0.2790 / 0.2779 / 0.2496 | 0.7624 / 0.6924 | +0.2547 | +0.1233 [+0.0640, +0.1795] | Association vs actuals only; not an edge / not a promotion |
| form_l3 | 2025 | 5907 | 5757 | 0 | 0.2616 / 0.2661 / 0.2499 | 0.7195 / 0.6929 | +0.0836 | +0.0365 [+0.0060, +0.0671] | Association vs actuals only; not an edge / not a promotion |
| matchup_three | 2026 | 6109 | 5732 | 956 | 0.2597 / 0.2606 / 0.2500 | 0.7141 / 0.6932 | +0.0256 | +2.6847 [-7.0562, +12.8353] | Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0) |
| matchup_three | 2027 | 1541 | 1301 | 1163 | 0.2564 / 0.2561 / 0.2499 | 0.7076 / 0.6930 | +0.0552 | +9.7826 [-13.0620, +31.7381] | NON-EVIDENCE (no OOS improvement; T0 n_ask=0) |
| matchup_three | 2025 | 6012 | 5758 | 0 | 0.2582 / 0.2594 / 0.2499 | 0.7104 / 0.6929 | -0.0239 | +11.4283 [+1.3457, +20.9996] | Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0) |
| late_game_fouling | 2026 | 0 | 0 | 0 | — | — | — | — | NON-EVIDENCE (not constructible) |
| late_game_fouling | 2027 | 0 | 0 | 0 | — | — | — | — | NON-EVIDENCE (not constructible) |
| late_game_fouling | 2025 | 0 | 0 | 0 | — | — | — | — | NON-EVIDENCE (not constructible) |

The table's Brier/logloss 'price' column is the **DK main-line de-vig close**. 'Beats price OOS' in the verdict column is the pre-registered Kalshi last-ask rule and, as the summary says, occurs only on the 2026 wide-ask sample — it does **not** mean the DK close was beaten. Synthetic alt-line Brier vs actuals (unpriced official grid) and Kalshi vs-ask CIs are in `results.json`.

## Caveats
- T0 n_ask=0 for the official rebuilt model: no pre-start capture of this model's p against a live Kalshi ask.
- DraftKings closes in closing_lines.parquet are retrospective provider-labeled closes, not proven last-tradable Kalshi prices.
- Kalshi comparison uses the last pregame yes-ask candle (horizon=last), which ends at or before tip but is still a retrospective join.
- Synthetic alt rows share games; they are an unpriced official grid, not offered alt markets.
- Travel miles depend on a GeoNames city gazetteer and can miss small-campus venues; missing travel is dropped, not zero-filled.
- fatigue_rest previously showed a confounded opposite-sign association on an earlier track; this study still uses the pre-registered 'more rest helps' sign and reports the measured slope honestly.
- Early-season 2026-27 samples have short form/pace histories; missing priors are dropped (can shrink n).
- Coefficients are isolated (one factor at a time) and may be confounded with quality, scheduling, or already-in-ratings style.
- No bets. Paper only.

