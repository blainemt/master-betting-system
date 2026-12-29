# CM-22 Official Look 1 Report — NBA YES .973 haircut (`nba_yes_973_haircut_fwd_dec4_17`)

- **Scored at**: 2026-12-22 21:21:52 PT (unseal: 2026-12-18 07:00:00 PT)
- **Runner**: `run_official_addendum.py` (addendum `5a840c29b`+; skips 302 pre-window Nov 29–30 non-dict leg entries, asserts zero inside Dec 4–17; calls unmodified SHA256-verified frozen `score.py`)
- **Settlements**: `settlements_official.json` fetched live from public Kalshi GET `/trade-api/v2/markets` at 2026-12-22 21:21:52 PT
- **Look ledger**: 2 rows registered in `research/model_continuous/LOOK_LEDGER.jsonl` (`fwd_dec18_look1`, Look 1 of max 3)

## Verdict: **TOO SHORT**
Reason: `6 event dates with scored legs (< 8); no call`. Policy (`0.973 × ask` on NBA YES) remains unchanged. Paper only.

## Sample & Confirmatory Results
- Window: `[2026-12-04, 2026-12-17]` (scored dates: `2026-12-08` to `2026-12-17`)
- Population: **255** distinct NBA YES binary-settled legs, **43** games, **6** event dates
- Exclusions/counts: 655 tickets with legs, 1,904 tickers in event window (2,280 outside), 819 `not_nba`, 799 `not_yes`, 28 `no_ask`, 2 `scalar`, 1 `mixed_side`
- Hits: **221 / 255** (expected at ask **224.87**, expected at 0.973×ask **218.80**)
- `delta_vs_policy` (primary): **+0.00863** (z = +0.54, unadj 95% CI `[-0.0217, +0.0417]`, Holm 95% CI `[-0.0260, +0.0466]`, Holm p = **0.6824**)
- `delta_vs_ask` (secondary): **-0.01518** (z = -0.90, unadj 95% CI `[-0.0456, +0.0179]`, Holm 95% CI `[-0.0498, +0.0229]`, Holm p = **0.6824**)

## Descriptive Only (not in Holm family)
- Log loss: policy `0.38913` vs ask `0.39118` (Δ `-0.00206`, 95% CI `[-0.00956, +0.00573]`)
- Brier: policy `0.11467` vs ask `0.11488` (Δ `-0.00020`, 95% CI `[-0.00163, +0.00135]`)

Note: Even if the date gate had passed, both Holm 95% CIs span 0 comfortably (Holm p = 0.6824), so the result is indistinguishable from both policy and ask on this sample.
