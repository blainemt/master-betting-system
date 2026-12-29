# Sweep 12 findings: H16, Blaine's "model ≥ 80%, Kalshi may be 75%" leg rule (out-of-sample)

**Written:** Thursday, December 3, 2026, ~10:25 AM PT. Prereg: `prereg_2026-12-03_sweep12_H16_model80_rule.md` (committed before scoring). Script: `sweep12_H16_score.py`; per-leg output: `sweep12_H16_results.json`. Settlements from public Kalshi GET /markets: 305/305 fetched and settled yes/no. No orders.

## Extractor bug, caught before any conclusion (labeled; not a rule change)
- The first run showed rule-zone ROI of +358%, with a mean ask of 0.185 and a hit rate of 0.907. That is impossible, so I traced it.
- In the post-Dec-2-4 PM log lines, `ask_at_place`/`bid_at_place` hold the **YES** price on every leg. They do this by design: `research/live_snipe/dec02_*/place*.py` comments it as "YES prices (legacy meaning)". On NO legs, `ask_at_place` is the other side: it is 1 minus the NO price, roughly. The H13 extractor preferred `ask_at_place`, so it priced 131 NO legs at their YES ask.
- Fix: use the side-specific `ask` (equal to `live_ask` on all 320 rows checked), and use `ask_at_place` only for YES legs. **H13 is not affected.** Every pre-freeze row carrying `ask_at_place` is a YES leg (82/82).
- Caution for any reader of this log, including Strategy Lab scripts that read `ask_at_place`: on NO legs it is the YES price.
- The prereg's "97 legs in the rule zone" was miscounted from the bad field. The true count is **16**.

## Result (corrected)
| set | n | events | ROI after fee | 95% CI | hit | mean ask | mean model p |
|---|---|---|---|---|---|---|---|
| **R: p ≥ .80, ask < .80 (primary)** | 16 | 13 | **+4.8%** | [−20.8, +27.2] | 0.812 | 0.755 | 0.846 |
| agree: p ≥ .80, ask ≥ .80 | 204 | 63 | −1.5% | [−8.1, +4.1] | 0.892 | 0.895 | 0.891 |
| p − (ask+fee) ≥ 5¢ | 48 | 28 | −0.4% | [−19.6, +18.8] | 0.708 | 0.692 | 0.790 |
| all | 305 | 69 | −1.9% | [−9.2, +4.3] | 0.826 | 0.828 | 0.846 |
| all NBA props | 206 | 29 | +0.6% | [−6.7, +6.5] | 0.835 | 0.816 | 0.837 |
| all NCAAMB | 84 | 39 | −7.6% | [−25.4, +7.5] | 0.798 | 0.850 | 0.865 |

- **H16 primary: no edge claimed.** n = 16, CI spans 0. **Confidence: LOW.**
- **H16b calibration:** in the agree zone, model p (0.891), hit rate (0.892) and ask (0.895) are almost the same. The model adds nothing there, and the ask plus fee loses about 1.5%.
- The rule zone is rare. Only 16 of 305 builder legs (5%) had the model at 80%+ while Kalshi was under 80%. The model mostly agrees with the price, so the "Kalshi 75%" allowance in standing order #8 changes very few legs.
- Descriptive: on NCAAMB legs, model p was 0.865 against a 0.798 hit rate (n = 84, 39 events). That looks like overconfidence, but it is one slate and the CI spans 0. Watch it. Not claimed.

## What it means
- On one slate, out of sample: when the builder's legs are priced 80¢ or higher, they are fair at the ask, and the fee is the whole cost. This matches H13 (−0.9%) and H9.
- There is no evidence yet that the model's disagreement with Kalshi is worth money. It occurs too rarely to measure from one slate.
- Re-run H16 when the log holds at least 100 rule-zone legs across at least 5 slates. Keep `side`, the side-specific `ask`, and `cal_use` on every leg.
- No handoff. Null, not negative, so not added to NEGATIVE_RESULTS.
