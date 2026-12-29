# Sweep 9 findings — H13: safe legs logged by the combo builder, ask vs settlement

**Written:** Wednesday, December 2, 2026, ~4:20 PM PT. Prereg: `prereg_2026-12-02_sweep9_H13_safe_legs.md` (committed 2fb52e403 before any settlement was fetched). Scripts: `sweep9_H13_legs.py` (extract), `sweep9_H13_score.py` (score). Per-leg output: `sweep9_H13_results.json`. Settlement: public Kalshi GET /markets, 985/985 tickers fetched; 901 scored (66 still active, 7 scalar, 11 asks at 0.01/0.99 excluded). No bets, no orders.

## Primary (H13): safe legs (ask ≥ 0.75) as singles at the logged ask, after fee
- **ROI −0.89%, 95% event-clustered CI [−3.90%, +2.01%], n = 654 leg-sides / 129 events.** Hit rate 0.890 vs mean ask 0.886. Halves disagree (−3.97% / +2.18%).
- Verdict: **no edge either way. The legs Blaine's builder picks are priced about fair at their own ask** (hit − ask ≈ +0.4 pp; the fee is what makes it slightly negative). Confidence: LOW (CI spans 0; halves split).

## H13b: does the model's "value" flag (p − ask − fee ≥ 2¢) pick better legs?
- Value: +3.3% (n=54, 29 events, CI [−11.9%, +17.7%]); not-value: +1.5% (n=451). Difference +1.9%, CI [−14.2%, +18.0%]. **No evidence the flag adds value. LOW** (n=54 is far too small).

## Descriptive (not tested)
| bucket | n | ROI after fee | hit | mean ask |
|---|---|---|---|---|
| [0.75, 0.90) | 317 | −1.97% | 0.826 | 0.829 |
| [0.90, 0.95) | 182 | +0.08% | 0.934 | 0.923 |
| [0.95, 1.00) | 155 | −0.05% | 0.968 | 0.958 |
| safe YES | 335 | +0.74% | 0.901 | 0.883 |
| safe NO | 319 | −2.58% | 0.878 | 0.889 |
| safe NBA | 324 | 0.00% | 0.898 | 0.886 |
| safe NFL | 325 | −1.58% | 0.883 | 0.885 |
- Calibration on legs with ask ≥ 0.90 and a model prob (n=160): **model p 0.911, ask 0.934, hit 0.944.** In this set the model was *less* confident than the market and the market was closer. That is the opposite of the "NBA 95%+ overconfidence" worry, but n=160 from mostly one session.

## What it means
- Combined with sweep 6 (makers quote chalk combos at ≈ the product of leg asks) and sweep 8b (all props ≈ −1.4% to −2.8% at 75¢+ NO), the cost of Blaine's safe-leg combos is **the spread + fee on every leg, not legs that lose more than their price**. The selected legs themselves were close to fair. Each leg at ~0.89 costs roughly 1% in fee drag. There is no hidden leak in leg selection to fix, and no edge to scale either.
- Nothing here passes the medium bar, so no handoff. Not added to NEGATIVE_RESULTS (null, not negative).
