# Leg correlation study (DRAFT v2, refreshed through the Dec 8 slate) — Correlation Analyst, Dec 9 2026 (PT)

Paper analysis only. No live DB was opened; no orders; nothing sent. Machine-readable rules: `correlation_rules.json`. v1 -> v2 changes are marked in the table below (`compare.py` lists every rule whose phi flipped or whose recommendation/confidence changed).
Work files/scripts run from `/workspace/correlation_work/` (copies of the scripts are here for the record; they read `legs.csv` built by `build_legs2.py`).

## Data used (all graded; sample sizes)
| Source | What | Size |
|---|---|---|
| Forward Tracker (`research/forward_tracker/log.jsonl` last pre-tip snapshot; results from `results.jsonl` plus public Kalshi settled results) | NBA pts/reb/ast/threes, NHL points (almost all NO), NCAAB ML/spread/total, Dec 1–8 slates | 8,523 graded unique legs |
| Real Kalshi tickets (`data/real_kalshi_combos.jsonl`: per-leg `leg_grades` rows for all tickets + accept_fill leg lists; leg results cached in `/workspace/correlation_work/kalshi_results_extra.jsonl`, 2,019 public Kalshi market results) | Blaine / Bet Placer tickets Dec 1–8 | 79 tickets (all settled, 1 won), 2,154 leg slots, 530 unique graded NBA/NHL/NCAAB legs not in the tracker; plus 2,941 legs from older (Oct–Nov) tickets as the `legacy` group |
| Dabble (`data/iteration/dabble_2026-11-30/dabble_ledger.csv`, the graded ledger from `grade_dabble.py`; `research/dabble_tracking/picks_log.jsonl` has frozen picks but no results) | NBA/NHL/NFL props, Oct 21–Nov 29, 89% "less" legs, no market price | 993 rows -> 737 unique win/loss legs after de-dup (voids/unresolved dropped) |

Not covered: NFL/CFB/MLB legs; Kalshi data is only ~8 slates, so everything below is still an early read. Legacy-group pairs are mostly cross-family (team totals, PRA) and too thin to turn into rules.

## Method (short)
- Pair = two legs in the same game (one rung per player/stat/side; nested ladders kept in their own groups). Group = sport | relation | leg-type pair (e.g. `nhl|teammates|pts_no+pts_no`).
- Per group: n pairs, actual joint hit rate, independence product (mean A x mean B), lift = joint / product, phi, and `lift_vs_ask` = joint / mean(ask_a x ask_b) (Kalshi only; this one includes vig/miscalibration).
- 95% CI = bootstrap resampling whole games (pairs in one game are not independent). Controls = same-date different-game pairs.
- Out of sample: Kalshi fit <= Dec 5, test Dec 6–8; legacy Oct–Nov real-ticket legs form a separate replication group (different markets: NBA team totals, PRA; no overlap with the Kalshi keys above, so no replication was possible); Dabble fit <= Oct 30, test later. 104 groups testable: corr(phi fit, phi test) 0.92 over all; for |phi| >= 0.10, 18 of 21 keep the sign (corr 0.96); for |phi| >= 0.20, 12 of 12 (corr 0.96).
- **firm** = n >= 100 pairs, >= 10 games, same-sign phi in both halves. Everything else is **tentative**.
- Control check: unrelated same-date pairs give lift_vs_ask 0.98–1.00 and phi within about +/-0.05 (CIs cover 0), so the method does not manufacture dependence. Lift vs the group's own marginals carries a +2% to +8% baseline from price heterogeneity (controls show it), so read `lift_vs_ask` for Kalshi.

## Key findings (Kalshi, full sample; n = pairs / games)
Genuine, non-structural dependence (the part that matters for pricing):
| Pair | n / games | joint vs product | phi (95% CI) | OOS phi fit -> test | v1 (Dec 8 AM) phi, n -> change |
|---|---|---|---|---|---|
| NBA same player: points YES + threes YES | 201 / 45 | lift 1.111 (1.060–1.167) | +0.46 (+0.30 to +0.62) | +0.48 -> +0.45 | +0.51, n 147 -> weaker |
| NBA same player: points NO + threes NO | 284 / 42 | lift 1.060 (1.032–1.092) | +0.38 (+0.22 to +0.53) | +0.53 -> +0.22 | +0.37, n 228 -> same |
| NBA same player: assists YES + rebounds YES | 250 / 63 | lift 1.023 (0.998–1.049) | +0.13 (-0.01 to +0.26) | +0.05 -> +0.20 | +0.22, n 152 -> weaker |
| NBA same player: points YES + rebounds YES | 274 / 53 | lift 1.021 (0.999–1.041) | +0.11 (-0.01 to +0.22) | +0.04 -> +0.16 | +0.16, n 183 -> weaker |
| NBA same player: points YES + threes NO | 203 / 29 | lift 0.958 (0.940–0.975) | -0.21 (-0.25 to -0.16) | -0.18 -> -0.23 | -0.22, n 171 -> same |
| NBA same player: points NO + threes YES | 195 / 29 | lift 0.967 (0.952–0.979) | -0.18 (-0.22 to -0.15) | -0.18 -> -0.18 | -0.19, n 173 -> same |
| NBA same player: rebounds YES + threes NO | 251 / 39 | lift 0.975 (0.965–0.984) | -0.16 (-0.19 to -0.13) | -0.14 -> -0.17 | -0.17, n 203 -> same |
| NBA same player: points YES + rebounds NO | 211 / 24 | lift 0.968 (0.947–0.988) | -0.16 (-0.23 to -0.07) | -0.13 -> -0.18 | -0.17, n 184 -> same |
| NBA teammates: assists NO + assists NO | 659 / 38 | lift 0.981 (0.968–0.991) | -0.10 (-0.14 to -0.06) | -0.09 -> -0.10 | -0.11, n 524 -> same |
| NBA teammates: assists YES + points NO | 1,022 / 39 | lift 0.986 (0.975–0.997) | -0.07 (-0.12 to -0.02) | -0.09 -> -0.06 | -0.08, n 888 -> same |
| NBA teammates: rebounds NO + rebounds NO | 829 / 40 | lift 0.990 (0.983–0.997); vs ask 0.94 (0.87–1.00) | -0.05 (-0.08 to -0.01) | -0.08 -> -0.03 | -0.06, n 699 -> same |
| NCAAB spread NO + total YES (the pair Bet Placer builds) | 9,540 / 241 | lift 0.992 (0.982–1.005); vs ask 0.92 (0.85–0.98) | -0.04 (-0.08 to +0.02) | -0.01 -> -0.09 | -0.03, n 7763 -> same |
| NCAAB spread NO + total NO | 8,892 / 240 | lift 0.995 (0.988–1.003); vs ask 1.01 (0.96–1.06) | -0.04 (-0.09 to +0.03) | -0.08 -> +0.03 | -0.05, n 7300 -> same |
| NCAAB ML YES + total YES | 852 / 160 | lift 1.030 (0.986–1.085); vs ask 0.95 (0.84–1.05) | +0.11 (-0.05 to +0.28) | +0.14 -> +0.05 | +0.10, n 687 -> same |
| NCAAB ML YES + total NO | 739 / 148 | lift 0.998 (0.978–1.019); vs ask 1.03 (0.94–1.13) | -0.01 (-0.13 to +0.12) | -0.08 -> +0.10 | +0.00, n 584 -> same (sign change is noise around 0) |

NBA teammates/opponents prop pairs are otherwise ~independent: nearly all |phi| < 0.08 and OOS signs flip, i.e. noise. Opposing-team NBA props: no stable dependence.

**NHL player-points NO + teammates (requested test)** — the tracker logs NHL points almost only as NO, so this is the only well-sampled NHL cell:
- teammates points NO + points NO: n 4,721 pairs / 105 games (v1: 3,125 / 39), joint 0.699 vs product 0.678 -> lift 1.031 (1.016–1.048), phi +0.14 (+0.08 to +0.20; firmer, CI tighter). OOS: phi +0.18 (fit) -> +0.10 (test): same sign, magnitude shrinks. Versus ask-implied independence the lift is 0.986 (0.917–1.051), so there is **no pricing edge**, just mild positive dependence (the NOs tend to hit or fail together with the game's scoring). It is NOT negative overlap.
- opponents points NO + points NO: n 4,979 / 104, lift 0.994 (0.984–1.002), phi -0.03 (-0.07 to +0.01): independent.
- teammates points NO + points YES: n 193 / 14 games (v1: 157 / 11), lift 0.951 (0.914–0.984), phi -0.22 (-0.29 to -0.13), OOS -0.21 -> -0.23. Now firm by the n/games/OOS criteria (still only 14 games, few YES legs): do not pair a teammate YES against a NO.
- same-player nested points rungs NO+NO: n 137 / 53 games: nested/redundant, phi +0.45 (+0.20 to +0.63).
- Dabble NHL (points/assists/goals/shots "less" legs, all tentative): teammates roll-up lift vs class 0.99 (0.79–1.16), n 109 pairs / 51 games; opponents 1.12 (0.91–1.31), n 137; control 1.04 (0.85–1.24). Nothing distinguishable from independence; teammate-specific cells have n <= 32 and cannot be read.

**Structural/redundant pairs** (one leg largely implies the other; not "correlation" to exploit): NCAAB two thresholds of the same total (phi +0.60 both directions; total YES + total NO phi -0.17), same-team spread ladders (spread YES+YES phi +0.65, NO+NO +0.44), ML YES + same-team spread YES (+0.81), ML YES + opposing-team spread NO (+0.60), same-team ML YES + spread NO (-0.20), same-team spread NO + spread YES (-0.21), NBA same-player rungs (phi +0.37 to +0.46) and same-player YES/NO window pairs (phi -0.18 to -0.23). All held OOS. Their lift vs the product is only 1.04–1.2 because the legs are priced high, but the true joint is essentially the harder leg alone, so counting both as separate probability is wrong.

## Past tickets (Dec 1–8): joint hit probability vs naive product
`ticket_joint.csv` has one row per ticket (79; all settled; 1 won, 78 lost). The v1 README counted 66 tickets (58 settled) because tickets without an accept_fill leg list were missed; the per-leg `leg_grades` rows in `data/real_kalshi_combos.jsonl` now give all of them. The winner is T3a (Dec 1, 6 legs, stake $1.02, payout $1.89, pnl +$0.87); T1a and T2a (6 legs each) lost by one leg. Method: naive = product of each leg's calibrated probability (`cal_use`/`cal_p`, else model p, else ask); adjusted = naive x product over same-game leg pairs of (1 + phi x sqrt(q_a q_b/(p_a p_b))) using the firm group phis. This is a first-order pairwise approximation; for tickets with 100+ same-game pairs it is unreliable, so use the low/high columns.
- Net effect is small: over the 76 tickets with a calibrated/model p on every leg the expected wins are 3.19 naive vs 3.21 adjusted; actual wins 1. Ticket ratios range 0.82–2.09 (median 1.05), the extremes being 33–51 leg tickets (LLa 2.09, APa 1.81, Bd 1.53 — treat as unreliable). Lowest: Fa (Dec 2, 15 legs) 0.82, FW1 (Dec 8, 42 legs) 0.83, Eb 0.89, Cb 0.89. The sample (79 tickets over about six slates, only 1 win) is too small to prove or disprove an edge.
- What sank the tickets: see `DIAGNOSIS.md`, `missed_legs.csv`, `concentration_by_day.json`. On Dec 3, six shared legs missed in every ticket that carried them: McDavid points 3+ NO (13 of 13 tickets), and O'Reilly points 2+ NO, Cissoko points 5+ YES, P. Williams rebounds 2+ YES, Okoro rebounds 2+ YES and K. George assists 4+ YES (12 of 12 each). Sixteen of that day's 30 tickets carried at least one of them (11 carried all six). Concentration spread the damage: Dec 3 used 30 tickets built from 390 distinct legs and had only 5.1 effective independent tickets (Dec 2: 12.9 of 18), so one missed leg killed up to 13 tickets. By calibrated p none of the six had an edge over its ask, and no pre-game signal tested (model-vs-ask gap, ask drift, recent form, projected minutes) flagged them and held up on the other legs (the lineup/TOI feed in `LINEUP_TOI_FEED_SPEC.md` is the next test). Individually the legs were priced about right, so the fixes are structural: cap each leg at 3 tickets per slate, build fewer tickets instead of reusing legs when the distinct pool runs out, apply a calibrated-p edge test before a leg enters a stack, and forward-test the last-5-games filter.
- Dec 8: nine tickets before 3:42 PM PT (344 priced legs: 279 hit vs 299 expected at ask; 65 misses vs 44.9 expected) and seven after (QBa, FW1–3, FX1–3; 292 priced legs: 29 misses vs 29.7 expected at ask). All sixteen lost. Compliance with the 3-per-leg cap and the p-beats-ask rule for the seven post-cut tickets: `COMPLIANCE.md`.
- Tickets containing at least one materially negative pair (phi <= -0.05, CI excludes 0), `flags` column: Dec 2: Sa, AAa, BBa, LLa; Dec 3: GCa, GFa, GJa, HAa, HCa, IBa; Dec 8: HAa, FX1–3, FW1–3 (one negative pair each, in 42–77 leg tickets). All are small effects (phi -0.05 to -0.11): teammate assists NO + assists NO, teammate assists YES + points NO, teammate rebounds NO + rebounds NO.
- Only three tickets contained a structural/redundant pair (FX1 two); the others avoided same-ladder and ML+spread overlaps.

## RULES FOR BET PLACER (Kalshi) — draft
1. Never put two rungs of the same player/stat, or a YES on one rung with a NO on another rung of that stat, in one ticket (nested; joint ≈ harder leg, phi +0.37 to +0.46 / -0.18 to -0.23). Same for two thresholds of the same game total, two spread thresholds on one team, or ML + spread on the same team / ML + opposing-team spread: treat as one leg.
2. NBA same player, different stats: AVOID mixing directions that fight each other: points YES + threes NO, points NO + threes YES, points YES + rebounds NO, rebounds YES + threes NO (joint 2.5–4% below product, held OOS and in the Dec 8 refresh). If the ticket needs the player twice, use the aligned pairs only: points YES + threes YES (+11% lift, strongest, phi +0.46) and points NO + threes NO (+6%). Assists YES + rebounds YES and points YES + rebounds YES weakened to phi +0.13 / +0.11 with CIs that now include 0: treat as mild/tentative, not as an edge. Price these jointly, but note Kalshi combo RFQ pricing may already include them (untested here).
3. NBA teammates: do not stack more than 2 "assists NO" legs from the same team (phi -0.10, CI -0.14 to -0.06, vs-ask 0.92; weakened slightly) and avoid teammate assists YES + points NO (phi -0.07) as co-legs; teammate rebounds NO + rebounds NO is now only -0.05 (CI -0.08 to -0.01), a mild caution; otherwise teammate/opponent NBA props can be treated as independent.
4. NHL points NO: stacking teammates' points NO is fine (positive phi +0.14, CI +0.08 to +0.20, n 4,721 pairs / 105 games, OOS +0.18 -> +0.10; not negative); do not give it extra credit (lift vs price 0.99). Never pair a teammate's points YES against points NO (phi -0.22, CI -0.29 to -0.13, n 193 / 14 games, OOS -0.21 -> -0.23; now firm). Opposing-team points NO legs are independent (phi -0.03, CI -0.07 to +0.01).
5. NCAAB spread NO + total YES/NO in the same game: independent within error (phi -0.03/-0.05, lift 0.993); this data does not support a ban on the pair (a pair ban is not needed), but do not combine the same market's multiple thresholds (rule 1).
6. Ticket math: use `adj_joint` columns / copula only for pairs marked firm; for 25+ same-game pairs do not trust the multiplicative adjustment, cap correlation credit at 1.0 (no extra credit) and apply only the negative-pair penalties.
7. Standing process rules from the Dec 3 diagnosis (checked in `COMPLIANCE.md`): at most 3 tickets per distinct leg per slate; a leg enters a stack only if its calibrated p is above its ask; log calibrated p and ask for every leg of every ticket (the Dec 8 `pp3.py` tickets FW/FX logged ask but not calibrated p, so the p-beats-ask rule could not be audited on 263 of 292 post-cut legs).
8. Log `legs` with game, team side and player id so these pair types can be re-estimated.

## RULES FOR DABBLE PICKS — draft (all tentative)
Dabble evidence is thin: 737 legs, ~89% "less", no prices, and cell sizes of 1–35 pairs. Roll-ups (lift vs class marginals, CI over games): NBA teammates 0.89 (0.64–1.24), n 329; NBA opponents 0.77 (0.57–1.03), n 418; NHL teammates 0.99 (0.79–1.16); NHL opponents 1.12 (0.91–1.31); NFL ~0.9–1.05, n < 70; same-date unrelated controls 0.99 (NBA), 1.04 (NHL). None excludes 1.
1. Until more data exists, apply the Kalshi structural rule: at most one leg per player, never two rungs of the same stat.
2. NBA unders in the same game (teammates and opponents) are the only suggestive negative (point estimates 0.77–0.89): spread unders across games; max 2 NBA legs from one game per slip as a precaution. This is tentative, not a proven penalty.
3. NHL: stacking teammates' points/assists "less" legs shows no extra hit-together effect (0.99); Kalshi NHL points NO data (rule 4 above) says teammate NOs are mildly positive, so do not penalize them.
4. Never combine "less" and "more" on teammates' points (Kalshi NHL analogue, tentative, phi -0.21).
5. To get firm Dabble rules we need roughly 300+ pairs and 30+ games per cell: grade 4–6 more weeks of slips with game/team ids and opening prices, and log both sides of each line.

## Files
`correlation_rules.json` (365 rules incl. `pairing_rules`; n, lift, CI, phi, OOS, recommendation, confidence), `pair_stats.csv` (818 groups incl. `legacy` replication groups), `oos_stats.csv`, `rollup_stats.csv`, `ticket_joint.csv` (79 tickets), `COMPLIANCE.md` (post Dec 8 3:42 PM PT check), `STATUS.md`, `LINEUP_TOI_FEED_SPEC.md`, scripts (`build_legs2.py` = current builder, `build_legs.py` = v1, `pairs.py`, `stats.py`, `rollups.py`, `oos.py`, `tickets.py`, `rules.py`, `compare.py`, `compliance2.py`, `fetch_results.py`, `fetch_results2.py`).

## What would fix the gaps
More Kalshi slates with NHL points YES legs and NBA/NHL game lines (to test favorite + over, player over + team total, and game-script pairs, which were NOT testable: the tracker logs no NBA/NHL game lines and NCAAB has no props); price-at-fill per leg on every ticket; per-leg settled results written into the ticket log; older `real_bets/*_legs.json` graded legs; 4+ weeks more Dabble slips.
