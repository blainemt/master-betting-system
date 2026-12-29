# Addendum 2 to PREREG_filters_2026-12-08.md — written Wed Dec 9 2026, 8:28 AM PT (from `date`), before any Dec 9 game starts

Owner: Loss Autopsy. Paper only, no live change.

## 1. Fresh out-of-sample window for S1–S15 (no change to any threshold)
- The Dec 8 slate (16 settled Kalshi combos: 13 with `missed_legs_final_regrade` rows + FW1–FW3, whose Results & Grading `leg_grades` rows are complete and which have a settlement but no final-regrade row) is scored as **FRESH OOS**. None of it was used to pick a threshold. TRAIN (Dec 1–3) thresholds are frozen exactly as in commit 587865659 (re-verified in code: identical thresholds and identical TRAIN/TEST metrics after the rebuild).
- Same pass bar as the original prereg: removed hit < removed mean ask, kept (hit − ask) better than the unfiltered baseline, and at least 10 removed distinct legs.
- Disclosure: the Dec 9 coach lesson in BLAINE_STANDING_ORDERS.md (market_fallback and live_ingame legs killed the Dec 8 FW/FX tickets) was read before this addendum. S1–S15 were fixed on Dec 8, before that.

## 2. New signals S16 and S17: post-hoc on Dec 8, forward test from the Dec 9 slate
These were written after seeing the Dec 8 FW/FX losses, so Dec 8 is **in-sample** for them and is reported as descriptive only.
- **S16 no_model_p:** drop any leg with no model probability (`p_source` is market_fallback or live_ingame, and model_p and cal_use are null).
- **S17 live_ingame:** drop any leg bought after its game started (`p_source` = live_ingame, or placement time after the ESPN/NHL event start).
- **Forward window:** slates Dec 9 through Dec 15 2026. Same pass bar (removed hit < removed ask, kept hit − ask better than the baseline, ≥ 10 removed distinct legs), plus tickets saved and winners touched.

## 3. Dabble
Dec 8 Dabble slips (6 slips, 8 real entries) are graded the way research/live_tracker/compute.py grades them (ESPN box score, stat ≥ line + 0.5). D1 (L10 side rate < 50%) and D2 (NBA threes More ≤ 1.5) stay candidates. They're scored on Dec 8+ slips as forward data, with no thresholds changed.
- **D3 (new, candidate):** drop Dabble legs with p_est < 0.60. This was seen on Dec 8 (slips C and D had mean p_est ≈ 0.50), so Dec 8 is in-sample. Forward window: Dec 9–15 Dabble slips. Pass if legs with p_est < 0.60 hit below their mean p_est and below the hit rate of legs with p_est ≥ 0.60, on ≥ 30 legs.
