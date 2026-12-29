# Pass 4 legs table, split by placer and pool

**Date:** 2026-12-01, America/Los_Angeles (Pacific Time)
**By:** Bet Placer, in response to Blindspots pass 6
  (`research/blindspots/2026-12-01_placers-never-enforce-beats-ask-gate.md`, commit 2e81f3354).
**Source of the pass 4 sample:** `/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl`
  (Exp 66 loader reused by Blindspots pass 4: 2,039 graded legs with a model p,
  64 tickets, 1,431 legs with a price). Price per leg is `ask.fillna(price).fillna(ask_now)`
  exactly as in the pass 4 memo. This is often a build-time price, not a strict fill ask
  (pass 4: 1,024 of 1,431 legs).
**Fee + 1¢ rule:** `p < price + exact taker fee + 0.01`, with
  `fee = ceil_to_centicent(C*P + 0.07*C*P*(1-P)) - C*P` at C=1, from
  `research/live_snipe/preplacement_check.py` / `scripts/placer_gate.py`.
**Not in this file:** no bets were placed, no Kalshi write endpoint was called,
  and the live scanner / 90/90 bar were not changed.

## 1. Pass 4 headline, reproduced, plus the 1¢ gate

| cut | legs | games | mean model p | mean price | hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| all legs with a price | 1,431 | 137 | 0.835 | 0.843 | 0.860 |
| model p **below** price | 534 (37%) | 62 | 0.785 | 0.865 | 0.891 |
| model p at/above price | 897 (63%) | 117 | 0.864 | 0.830 | 0.842 |
| p < ask + fee + 1¢ | 808 (56%) | 110 | 0.806 | 0.856 | 0.879 |

Reproduction check: 1,431 priced legs, 534 with model p below price (37%), 897 at or above price — matches the pass 4 memo.
Under the new placer gate (p < ask + fee + 1¢) the fail count on this same priced sample is **808 of 1,431 (56%)** across 110 games and 45 tickets. The fee-only cut (p < ask + fee, no 1¢ margin) is 635 of 1,431 (44%). The extra cent brings in 173 more legs that sit between ask+fee and ask+fee+1¢.

## 2. The same priced legs, split by placer

Attribution is the `research/live_snipe/<placer>/` directory whose placed/legs artifacts
contain 100% of that ticket's tickers (or the unique best 100% match when two dirs share
legs). Pool rule is what that placer actually enforced, from the Blindspots memo:

- **pool13_ceiling** — `pool13.py` / `pick22.py` (Nov 22 T1–T3) and the Nov 22 big
  tickets that reused `build13.py`: model p ≥ .75 and ask ≥ .75, **gap = p − ask < .08**
  (a ceiling on edge, no floor), spread ≤ 6¢. Tickets were then filled by ask.
- **no_per_leg_model_gate** — Oct 29 c1–c5 / b29 and Nov 29 `nov29_750x` (and the
  later Nov 29 placers in section 4): no per-leg p vs ask + fee check.
- **evmin_joint_only** — `nov30_tonight/place.py`: ticket-level
  `model_joint × contracts / all-in ≥ EVMIN` only. No tickets from this placer are in
  the pass 4 sample (see section 4).
- **other_builder** — night-specific builders that are not one of the named pool rules.

No Nov 13 ticket is in the pass 4 sample (no `*nov13*` legs file under `data/real_bets/`).

| placer | pool rule | tickets | priced legs | games | p < price | p < ask+fee+1¢ | mean p | mean price | hit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| oct29_b29 | no_per_leg_model_gate | 4 | 125 | 14 | 78 (62%) | 103 (82%) | 0.838 | 0.835 | 0.920 |
| oct29_c1 | no_per_leg_model_gate | 1 | 31 | 9 | 18 (58%) | 25 (81%) | 0.880 | 0.877 | 1.000 |
| oct29_c2 | no_per_leg_model_gate | 1 | 0 | 0 | — | — | — | — | — |
| oct29_c3 | no_per_leg_model_gate | 1 | 26 | 4 | 14 (54%) | 21 (81%) | 0.881 | 0.887 | 0.962 |
| oct29_c4 | no_per_leg_model_gate | 1 | 20 | 4 | 14 (70%) | 18 (90%) | 0.901 | 0.908 | 0.850 |
| oct29_c5 | no_per_leg_model_gate | 1 | 15 | 4 | 5 (33%) | 7 (47%) | 0.910 | 0.882 | 0.733 |
| oct30 | other_builder | 5 | 59 | 9 | 10 (17%) | 25 (42%) | 0.702 | 0.672 | 0.780 |
| nov20_50x | other_builder | 3 | 0 | 0 | — | — | — | — | — |
| nov21_50x | other_builder | 3 | 80 | 17 | 19 (24%) | 36 (45%) | 0.856 | 0.842 | 0.838 |
| nov21_500x | other_builder | 2 | 95 | 14 | 24 (25%) | 58 (61%) | 0.849 | 0.839 | 0.800 |
| nov21_win | other_builder | 3 | 0 | 0 | — | — | — | — | — |
| nov21_t9 | other_builder | 2 | 50 | 3 | 25 (50%) | 39 (78%) | 0.857 | 0.852 | 0.820 |
| nov22_nfl | pool13_ceiling | 3 | 65 | 11 | 64 (98%) | 65 (100%) | 0.774 | 0.935 | 0.985 |
| nov22_big | pool13_ceiling | 3 | 213 | 14 | 168 (79%) | 179 (84%) | 0.800 | 0.895 | 0.873 |
| nov25_altparlay | other_builder | 4 | 128 | 15 | 0 (0%) | 15 (12%) | 0.889 | 0.850 | 0.867 |
| nov26_thanks | other_builder | 1 | 4 | 1 | 0 (0%) | 0 (0%) | 0.911 | 0.765 | 0.250 |
| nov27_altparlay | other_builder | 4 | 213 | 17 | 5 (2%) | 60 (28%) | 0.878 | 0.847 | 0.854 |
| nov27_NBA2DPROT_untracked | other_builder | 1 | 10 | 5 | 9 (90%) | 10 (100%) | 0.420 | 0.636 | 0.500 |
| nov27_NBAPRA_untracked | other_builder | 1 | 0 | 0 | — | — | — | — | — |
| nov28_altparlay | other_builder | 4 | 129 | 13 | 0 (0%) | 42 (33%) | 0.879 | 0.846 | 0.922 |
| nov28_big | other_builder | 3 | 0 | 0 | — | — | — | — | — |
| nov28_altgames | other_builder | 2 | 0 | 0 | — | — | — | — | — |
| nov28_glonly | other_builder | 2 | 0 | 0 | — | — | — | — | — |
| nov28_eve | other_builder | 1 | 47 | 24 | 0 (0%) | 9 (19%) | 0.941 | 0.904 | 0.957 |
| nov29_GL_7leg_untracked | other_builder | 1 | 7 | 7 | 0 (0%) | 1 (14%) | 0.965 | 0.929 | 0.857 |
| nov29_750x | no_per_leg_model_gate | 5 | 114 | 10 | 81 (71%) | 95 (83%) | 0.708 | 0.726 | 0.728 |

A row with tickets > 0 and 0 priced legs means those tickets are in the Exp 66
sample (they have a stored model p) but the stored legs have no ask, price, or
ask_now, so they cannot be scored on the pass 4 price cuts.

## 3. Rolled up by pool rule (pass 4 sample only)

| placer | pool rule | tickets | priced legs | games | p < price | p < ask+fee+1¢ | mean p | mean price | hit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| pool13_ceiling | pool13_ceiling | 6 | 278 | 21 | 232 (83%) | 244 (88%) | 0.794 | 0.905 | 0.899 |
| no_per_leg_model_gate | no_per_leg_model_gate | 13 | 331 | 24 | 210 (63%) | 269 (81%) | 0.808 | 0.812 | 0.852 |
| other_builder | other_builder | 28 | 822 | 94 | 92 (11%) | 295 (36%) | 0.859 | 0.834 | 0.850 |

The pool13-ceiling tickets (Nov 22 T1–T6) are the densest fail cluster: almost every
priced leg is below the price and below ask + fee + 1¢, which is the pattern the
Blindspots memo called out on T1–T3 (64 of 65 legs below price) and that
`tests/test_placer_gate.py` now refuses on `nov22_nfl/legs_T2.json`.

## 4. Named placers from the Blindspots finding, against the pass 4 sample

Zeros mean that placer's tickets were not in Exp 66's 64-ticket set — usually because
the combo row had no `legs_file` when Exp 66 ran, not because the ticket did not exist.

| placer | pool rule | tickets | priced legs | games | p < price | p < ask+fee+1¢ | mean p | mean price | hit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nov13 / pool13.py (no tickets in pass 4 sample) | pool13_ceiling | 0 | 0 | 0 | — | — | — | — | — |
| nov22_nfl | pool13_ceiling | 3 | 65 | 11 | 64 (98%) | 65 (100%) | 0.774 | 0.935 | 0.985 |
| nov22_big | pool13_ceiling | 3 | 213 | 14 | 168 (79%) | 179 (84%) | 0.800 | 0.895 | 0.873 |
| nov29_750x | no_per_leg_model_gate | 5 | 114 | 10 | 81 (71%) | 95 (83%) | 0.708 | 0.726 | 0.728 |
| nov29_live40plus | no_per_leg_model_gate | 0 | 0 | 0 | — | — | — | — | — |
| nov29_live500x | no_per_leg_model_gate | 0 | 0 | 0 | — | — | — | — | — |
| nov29_today250x_two | no_per_leg_model_gate | 0 | 0 | 0 | — | — | — | — | — |
| nov29_today500_250 | no_per_leg_model_gate | 0 | 0 | 0 | — | — | — | — | — |
| nov30_tonight | evmin_joint_only | 0 | 0 | 0 | — | — | — | — | — |

## 5. Supplementary: named-placer tickets missing from Exp 66

These eight receipts are real placed tickets from the named Nov 29 / Nov 30 placers.
They have `model_p` and `live_ask` on the receipt. They are **not** part of the 1,431
pass 4 legs, so they are not mixed into sections 1–3. Hit rate is omitted (no re-grade;
this script does not call the Kalshi API). `kalshi_nov29_today250x_73leg_ME6K2CDXL.json`
is the 73-leg `nov29_today500_250` B_600 ticket (the filename says today250x, but every
ticker matches `nov29_today500_250/placed_B_600.json`).

| placer | pool rule | tickets | priced legs | games | p < price | p < ask+fee+1¢ | mean p | mean price | hit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nov29_live40plus | no_per_leg_model_gate | 1 | 43 | 6 | 17 (40%) | 18 (42%) | 0.880 | 0.842 | — |
| nov29_live500x | no_per_leg_model_gate | 1 | 13 | 3 | 2 (15%) | 4 (31%) | 0.708 | 0.616 | — |
| nov29_today250x_two | no_per_leg_model_gate | 2 | 89 | 3 | 72 (81%) | 80 (90%) | 0.825 | 0.871 | — |
| nov29_today500_250 | no_per_leg_model_gate | 2 | 153 | 6 | 119 (78%) | 138 (90%) | 0.901 | 0.920 | — |
| nov30_tonight | evmin_joint_only | 2 | 58 | 3 | 20 (34%) | 42 (72%) | 0.901 | 0.896 | — |

Per ticket:

| placer | ticket | priced legs | p < price | p < ask+fee+1¢ | mean p | mean price |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| nov29_live40plus | E2_p80hit | 43 | 17 (40%) | 18 (42%) | 0.880 | 0.842 |
| nov29_live500x | F_ne_trim | 13 | 2 (15%) | 4 (31%) | 0.708 | 0.616 |
| nov29_today250x_two | B1_s1300 | 47 | 38 (81%) | 41 (87%) | 0.829 | 0.873 |
| nov29_today250x_two | B2n_mix380 | 42 | 34 (81%) | 39 (93%) | 0.821 | 0.868 |
| nov29_today500_250 | A_1800 | 80 | 63 (79%) | 73 (91%) | 0.898 | 0.917 |
| nov29_today500_250 | B_600 | 73 | 56 (77%) | 65 (89%) | 0.904 | 0.922 |
| nov30_tonight | A14 | 14 | 1 (7%) | 7 (50%) | 0.944 | 0.927 |
| nov30_tonight | BIG44 | 44 | 19 (43%) | 35 (80%) | 0.887 | 0.885 |

Supplementary total: 356 priced legs on 8 tickets; 282 (79%) fail p < ask + fee + 1¢.

## 6. How to wire the gate (existing placers were not edited)

New or future placers should call `scripts.placer_gate.assert_placeable` before an RFQ.
The module refuses any ticket with a leg where calibrated p < fill ask + exact fee + 1¢,
refuses legs with no model p (no market fallback), caps a **safe** ticket at two
same-game legs, and appends each refusal to `research/bankroll_scaling/placer_refusals.jsonl`.
See also `research/live_snipe/PREPLACEMENT_CHECK.md` for how to point old scripts at the
committed `research/live_snipe/kq.py` instead of `/tmp/kq.py`.

