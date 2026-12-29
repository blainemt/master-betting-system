# Exp 107 / 108 — IDEA-144 and IDEA-145 (2026-12-01 ~22:23 PT)

Paper only. Exploratory/unregistered. Nov 28-29 and Dec 1 not used for rule selection. No builder change.

## IDEA-144 (Exp 107) — INCONCLUSIVE, high confidence

IDEA-56 confirm: date_min=2026-11-20, date_max=2026-11-27, n_days=7, n_games=86, TOO SHORT.

Dec 1 stored cal_EV_filled claims CONFIRMED: T1a/T2a/T3a 0.982/0.979/0.982 and H50/H100/H250b 0.699/0.574/0.461. Independent prod(cal_p)×filled all-in (payout_if_win/stake or filled_allin_mult) = 0.98173/0.97914/0.98173 and 0.69936/0.57380/0.46111; stored values are 3-decimal rounding.

Formal cap cannot be scored on the confirmation window: **0/50 tickets have cal_EV_filled, cal_joint, or cal_p.** That field is what is missing. n_days=7 is a second, independent IDEA-56 blocker.

Dec 1 descriptive replay ($0.15 cap + 0.90 HP floor, not used to pick): floor blocks H50/H100/H250b, keeps T1a/T2a/T3a. Expected burn blocked $1.3159 / $1.3738 (95.8%). Realized: blocked −$3.1187, kept settled −$0.1427, wins removed 0 (T3a kept; T1a open).

## IDEA-145 (Exp 108) — INCONCLUSIVE, medium confidence. Do not adopt max-1-shared-game.

IDEA-56 matched confirm: date_min=2026-11-06, date_max=2026-11-27, n_days=16, n_games=171.

Equalization used eq_EV=prod(model_p)/prod(ask) because cal_p is not on paper-trial graded legs. P(≥1 hit): overlap 0.625 (10/16) vs disjoint 0.875 (14/16). Relative gain 0.40 (point ≥ 0.20) but night-clustered 95% CI ΔP [0.00, 0.50] and relative gain [0.00, 1.33] both include 0.

Dec 1 descriptive: 5 of 6 tickets share LACPHX and UTAGSW; only T2a is disjoint. T3a won; T2a and all three H lost; T1a open.

## Correction — 2026-12-02 ~12:12 AM PT (Exp 107 descriptive, not a new rule look)

Verified against `data/real_kalshi_combos.jsonl` (now 583 rows). T1a (`ref_id` `dec01_forced_T1a_01a233fc`) settled NO at 10:40:41 PM PT Dec 1 (America/Los_Angeles; `settled_time` 2026-12-02T06:40:41Z), `won=false`, `payout=$0`, `stake=$1.0145`, `pnl=−$1.0145`. The earlier kept-settled realized figure of −$0.1427 was T2a+T3a only (T1a was still open).

The three short forced tickets are now fully settled, 1 win and 2 losses: T3a +$0.8722, T2a −$1.0149, T1a −$1.0145, sum **−$1.1572** (exact). The 0.90 HP floor still blocks the three high-payout tickets (H50/H100/H250b, all settled losses, realized **−$3.1187**) and removes 0 wins. Expected-burn figures on Dec 1 are unchanged (they do not depend on T1a's outcome). This remains descriptive only and is still not enough to adopt the cap. Formal IDEA-144 verdict is unchanged: INCONCLUSIVE, high confidence (0/50 confirm tickets have cal_EV_filled; IDEA-56 confirm n_days=7, TOO SHORT).

