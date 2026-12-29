# Sweep 11 findings: H15, within-combo leg correlation

**Written:** Wednesday, December 2, 2026, ~10:30 PM PT. Prereg: `prereg_2026-12-02_sweep11_H15_leg_correlation.md`, committed before any compute. Scripts: `sweep11_H15_corr.py` (the preregistered run) and `sweep11_H15_corr_askproxy.py` (post-hoc addendum, see below). Settlements came from public Kalshi GET /markets.

## Preregistered result (legs with bid and ask, p = mid)
- 305 unique legs, 299 settled yes/no. All are Dec 2 legs from 30 games on 1 date. The 1,342 legs logged with key `t` and no `side` were excluded as ambiguous.
- Calibration: 246 hits vs Σp = 243.6, so mids are about fair (this agrees with H13).
- Mean residual product: same game, different player **+0.015** (3,330 pairs); same date, different game **−0.006** (40,897 pairs). **Δ = +0.022, 95% game-bootstrap CI [−0.031, +0.059].**
- The halves test could not run because there was only 1 date. **Confidence: LOW.**

## Post-hoc addendum (labeled; not the prereg spec)
- Legs logged with only an ask were added with bid = ask − 0.02. This adds the Nov 29 NFL legs: 627 settled legs, 40 games, 2 dates.
- **Δ = +0.024, CI [−0.017, +0.056].** The Nov 29 half gave +0.026 and the Dec 2 half +0.022, the same sign, but the CI still includes 0.
- By side: NO/NO +0.015, YES/YES +0.014, mixed +0.033.
- Pairs on the same player (excluded from the main test) correlate at **+0.34**, which is mechanical.
- Calibration: 523 hits vs Σp = 524.5.

## What it means
- Across different players in the same game, the dependence is small (around +0.02 per pair) and not significant. It is not the reason the 40+ leg alt parlays went 0 for 28. That result is pricing: the product of asks already implied near-zero odds (see LARGE_PARLAY_PRICING.md). If anything, a slight positive same-game dependence nudges all-hit odds up, not down.
- Ladders on the same player are strongly linked (+0.34). Two lines on one player count as roughly one leg's worth of risk diversification, not two. Treat them that way in ticket EV, and don't count them as separate "safe legs".
- **No edge after fees is claimed. This is a dependence measurement, not an ROI result.** To reach medium it needs at least 60 games and a CI clear of 0. Re-run once the requote log holds more dated legs with bid and ask, and keep `side` in every leg record.
