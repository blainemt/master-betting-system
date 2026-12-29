# Loss Autopsy leg-filter pre-registration — written Tue Dec 8 2026, 4:26 PM PT (from `date`), before any filter is scored on a test split

Owner: Loss Autopsy. Paper only. No live change. Nothing here goes to Bet Placer as a rule until it passes the test below **and** a forward window (Dec 9+ slates) confirms it.

## Pre-seen disclosure (honest)
Before writing this I computed, on ALL dates pooled (no split): per sport×market×side hit rates of the real ticket legs (e.g. NBA REB YES .699, AST YES .688, PTS YES .571, NHL PTS NO .837, CBB TOTAL YES .812 on ticket-legs), the distinct-leg hit rate by ask band (hit ≈ ask in every band), and the 1-leg / 2-leg loss counts. I also read teammates' Dec 3 findings (Results & Grading, Correlation Analyst, Strategy Lab Exp 208), which were computed on Dec 3. No signal below has been scored on the test split.

## Data
- Real tickets: every combo with a `missed_legs_final_regrade` row in data/real_kalshi_combos.jsonl (63 tickets, latest regrade row per ticker). Unit = distinct leg per game date (ticker+side), so a leg reused on 13 tickets counts once for hit-rate metrics; ticket metrics use every ticket.
- TRAIN = slate dates Dec 1–3 (54 tickets). TEST = slate dates Dec 4–7 (9 tickets: 7 on Dec 4, Q5COT2EIU NFL Dec 6, J7A2Q2TVG Dec 7). TEST is small; results there are directional only.
- Second, larger paper test (tracker): research/forward_tracker/log.jsonl last pre-tip snapshot per leg, graded with research/forward_tracker/results.jsonl. Population = cal_p ≥ 0.70 and 0.50 ≤ ask ≤ 0.97 (builder-like pool). TRAIN tips Dec 3–5 PT, TEST tips Dec 6–8 PT. Only signals computable from tracker fields are tested there (S1, S2, S3 via proj_min, S6, S7, S8, S11).

## Threshold rule (fixed now)
For each signal, pick the threshold from its grid on TRAIN that maximises S = Σ over removed distinct legs of (ask − hit), requiring ≥ 8 removed distinct legs; ties → fewer legs removed. Freeze it, then score once on TEST.

## Pass bar (TEST)
A signal "passes" only if on TEST: (a) removed legs' hit rate is below their mean ask (S > 0), (b) kept legs' (hit − ask) is better than the unfiltered baseline, and (c) at least 10 removed distinct legs. Report removed n, missed legs removed, hitting legs removed, tickets saved (every missed leg removed and ≥1 leg left), winning tickets touched, game-clustered bootstrap 95% CI (2000 draws, seed 20261208) of removed-leg (hit − ask). With ~13 signals tested, any single pass is treated as a candidate, not a result (no multiple-testing correction will make n this small significant).

## Signals and grids (Bet Placer-applicable)
- S1 cal_edge: drop leg if cal_use − side_ask < m; m ∈ {−0.02, −0.01, 0, +0.01, +0.02}.
- S2 nba_yes_prop: drop NBA player-prop YES legs with cal_use − ask < m; m ∈ {all, 0, +0.02, +0.05}.
- S3 nba_yes_min: drop NBA prop YES where last-5-game average minutes < X; X ∈ {18, 22, 26, 30} (tracker: proj_min).
- S4 no_line_at_typical: drop player-prop NO legs where the player reached the line in ≥ r of his last 10 games; r ∈ {0.2, 0.3, 0.4, 0.5}.
- S5 l10_rate_gap: drop prop legs whose last-10 side rate < ask − d (≥ 5 prior games); d ∈ {0, 0.1, 0.2, 0.3}.
- S6 gap: drop if model_p − ask ≥ g; g ∈ {0.05, 0.08, 0.12}.
- S7 nhl_pts_no_band: drop NHL points-NO with ask in band; bands ∈ {[.60,.80), [.70,.80), [.74,.78), [.80,.90)}.
- S8 cbb_total_over: drop CBB total-over legs with cal_use − ask < m; m ∈ {all, 0, +0.02}.
- S9 stale_price: drop legs placed more than H hours before tip; H ∈ {12, 24, 48}.
- S10 nhl_star_no: drop NHL points-NO where last-5 TOI ≥ T minutes; T ∈ {18, 20, 22}.
- S11 calib_shrink: drop if model_p − cal_use ≥ s; s ∈ {0.04, 0.08, 0.12}.
- S12 (ticket structure) same-team NHL points-NO cap: keep at most 1 per team per ticket (drop later legs in ticket order).
- S13 (ticket structure) leg reuse cap: a leg may appear on at most k tickets per slate, k ∈ {2, 3}; tickets past the cap are dropped (Correlation Analyst capsim method).
S12/S13 don't change leg hit rates; they're scored on tickets saved vs tickets lost/dropped.
