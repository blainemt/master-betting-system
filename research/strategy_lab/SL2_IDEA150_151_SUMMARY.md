# Exp 113 / 114 — IDEA-150 and IDEA-151 (2026-12-02 ~2:28 AM PT)

Paper only. Exploratory/unregistered. No builder/placer change. Nov 28-29 shown apart, not used to pick. Exp 109-112 were already taken; these are Exp 113 and 114.

## IDEA-150 (Exp 113) — INCONCLUSIVE, high confidence

IDEA-56 confirm: date_min=2026-11-21, date_max=2026-11-27, n_days=5, n_games=77, TOO SHORT.

Frozen 0.90 HP floor (Exp 107, no re-pick) scored with frozen Exp 83 MKTCAL Beta(1.074585270543078, 1.0621377661062896), train Nov 6-20, so Nov 21-30 is OOS. Proxy, not true cal_p. 56 Nov 21-30 tickets have a per-leg ask on every leg (Nov 20 excluded as train; 1 further ask was out of range).

Confirm (27 tickets, 18 HP): floor blocks 16, keeps 11. Realized blocked −$19.5306, kept −$1.802. Wins removed 0; wins kept 2 (nov22 T2/T3, non-HP). Two HP kept: nov27 T100 (proxy 1.093 vs ask_EV 0.8998) and nov27 NBA2DPROT 10-leg (proxy 6.515).

Barred Nov 28-29 (29 tickets, 26 HP): blocked 24, kept 5, realized blocked −$55.8057, kept −$4.6827, wins removed 0.

MKTCAL does not fully collapse to an ask-EV floor (2 disagreements, mean |proxy−ask_EV|=0.108), but it is still a market-ask recalibration. 16/18 confirm HP remain under 0.90. Do not adopt.

## IDEA-151 (Exp 114) — INCONCLUSIVE, high confidence

IDEA-56 complete-case: date_min=2026-11-11, date_max=2026-11-30, n_days=13, n_games=162, TOO SHORT.
IDEA-56 all 98 ex-barred rounds: date_min=2026-11-11, date_max=2026-12-01, n_days=14 (Dec 1 drops out of complete-case because 26 one-look MS rounds have ticker-only legs, so min_ask and hours_to_first are missing).

Descriptive fit on 68 complete cases, R^2=0.50. Only log_posted meets the predeclared ΔPCT>=0.05 bar with a CI excluding 0 (ΔPCT −0.189 [−0.297, −0.102] for +1 log posted). That is the known “bigger posted payout, worse PCT” effect, not a new mix lever. Sport-share coefficients are unstable. Other listed features have CIs including 0. Do not adopt a mix rule.

A +0.05 after-fee PCT lift leaves all 108 published Exp 109 grid *point* EVs below 1. The single CI-upper that crosses 1 is the already-best cell 250x / 16 legs @.708 / P2_2D / band-h: 0.774 [.618, .958] → 0.816, CI-upper 1.010.
