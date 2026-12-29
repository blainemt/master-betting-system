# SLQ-083: Capital-velocity compounding: time-to-settlement-aware Kelly and intraday staged rollovers vs bet-all-at-open ($10->$1M on real F3 asks)

Authored by Strategy Lab, 2026-12-27T14:25:33Z. Runtime 94.7 s. Research only. Read-only inputs; no SQLite opened.

## Bottom line
- **Verdict:** NO EDGE (`edge_true=False`, 0 EDGE cells of 180 replay cells). Deployable=false.
- **Confidence:** high on delta_p=0 fee drag & zero-edge no-Kelly bets; moderate-to-low on staging contrast magnitudes (15 OOS ET dates, F3 only, injected delta_p); low on $10->$1M time projections (injected-edge conditional, not a measured edge).
- **Summary:** No EDGE cell (CI>0 in both clusterings + Holm q<0.05 + n_days>=14) in the full tested grid (252 tests; Holm<=0.05=0). At delta_p=0, Kelly policies (T0/T1/T2/WF) bet zero (dp0_kelly_zero=True) because p=ask < ask+fee; mechanical T3/T3s bleed fee drag (mean E[logW]/day=-0.00362681). At assumed edge stress delta_p=+4pp (resampled outcomes at p=ask+0.04; NOT a measured edge), max P($1M)=0.1561 (dp=4pp|W0=100|T1_f0.50); staging contrasts at +4pp: 1 positive significant (both CIs>0), 0 negative significant (both CIs<0) out of 18. Velocity multiplies the edge sign; it does not create alpha at zero/negative edge. Bankroll below $1 (no-bet rule; min contract cost ~$0.37) cannot stage; see bankroll_staging_thresholds for the fractional-Kelly floor.
- **Accounting:** SLQ-076 ported tests 21 pass=True; simulator tests 33 pass=True; all_passed=True.

## Strongest counterargument tested head-on
> Every compounding study so far measures growth per bet or per slate, but wealth compounds per unit of time and capital is locked until settlement. Hypothesis: staging singles by start time and reinvesting settled proceeds same-day raises E[log W] per calendar day enough to shorten time-to-$1M; per-hour Kelly prefers earlier-settling legs. STRONGEST COUNTERARGUMENT: at delta_p=0 (real-ask fee break-even) every sizing rule has negative E[log W]; recycling capital faster only bleeds faster because velocity multiplies the sign, not the alpha; same-day outcomes are correlated; Kalshi settlement has a real lag; and $1 granularity makes staging impossible below a bankroll floor.

### Counterargument results
- **delta_p=0 (zero edge):** Kelly policies (T0/T1/T2/WF) bet zero on every OOS date (fk<=0 because p=ask < cost=ask+exact fee); they equal HOLD (E[logW]/day=0, ruin=0). Mechanical T3/T3s bleed fee drag: W0=$100 E[logW]/day={'T3_flat1': -0.00052876, 'T3s_flat1_staged': -0.0008656}; mean over T3/T3s W0 cells=-0.00362681. Counterargument supported=True.
- **delta_p=+1pp:** mathematically no positive-Kelly leg (fee>=1c), so Kelly policies also bet zero; nominal differences are only mechanical/zero.
- **delta_p=+2pp/+4pp:** positive Kelly legs exist only where delta_p > per-contract fee (cliff legs, fee=1c at high asks; +4pp also unlocks 2c-fee legs). Any $1M probabilities there are conditional on the ASSUMED injected edge, not an established edge.
- **Velocity multiplies the sign:** same-day staging only reallocates the timing of a negative/zero edge at delta_p<=0; positive growth appears only under injected delta_p>=+2pp, and even then staging contrasts and drawdowns are reported below.
- **Key conditional stress cells (injected edge, NOT real edge):**
  - dp=2pp|W0=100|T1_f0.25: E[logW]/day=0.00901533, CI_date=[0.00080692, 0.01772829], CI_game=[0.001213, 0.01577562], holm_q=1.0, n_bets=137, util%=2.2779.
  - dp=4pp|W0=10|T0_f0.25: E[logW]/day=0.0112599, CI_date=[0.00419423, 0.01832557], CI_game=[0.00011106, 0.01713412], holm_q=0.6356, n_bets=36, util%=8.2189.
  - dp=4pp|W0=10|T1_f0.25: E[logW]/day=0.01080792, CI_date=[0.00368095, 0.01793239], CI_game=[-0.00040376, 0.01671337], holm_q=1.0, n_bets=35, util%=2.9747.
  - dp=4pp|W0=100|T0_f0.25: E[logW]/day=-0.0002739, CI_date=[-0.01708175, 0.01596859], CI_game=[-0.02640653, 0.02256758], holm_q=1.0, n_bets=75, util%=15.5556.
  - dp=4pp|W0=100|T1_f0.25: E[logW]/day=0.01744478, CI_date=[0.00290308, 0.03486438], CI_game=[-0.01340494, 0.04528194], holm_q=1.0, n_bets=206, util%=9.3313.
  - dp=4pp|W0=100|T2_f0.25: E[logW]/day=0.01575048, CI_date=[0.00092667, 0.03280937], CI_game=[-0.01444821, 0.04280025], holm_q=1.0, n_bets=203, util%=9.0749.
  - MC max P($1M) over all cells = 0.1561 at dp=4pp|W0=100|T1_f0.50 (median days to $1M given hit=339.0, P(maxDD>50%)=0.6387, util%=13.5323); P($1M)=0 at delta_p=0/+1/+2pp.
- **Paired staging contrasts significant in BOTH clusterings (no Holm pass):** [('dp=2pp|W0=100|T1_f0.10_vs_T0_f0.10', 0.00125352, 1.0), ('dp=2pp|W0=100|T2_f0.10_vs_T0_f0.10', 0.00125352, 1.0), ('dp=4pp|W0=100|T2_f0.10_vs_T0_f0.10', 0.00817297, 0.0504)]

## Data coverage, settlement lag and guardrails
- F3 real two-sided quote panel: ET dates 2026-12-03 .. 2026-12-25, n_days=18, dedup legs n=859 (bands {'Z_mid': 246, 'Z_fav': 257, 'Z_cliff': 356}); joined all-sports legs=58,490; coverage gate (>=15 dates, >=23k legs)=**True**.
- Quote audit: rn1 quote legs=120,534; matched binary finalized/determined=58,490; unmatched/no binary result=62,044; matched missing settled=0; bad timestamps=0; non-positive lag=0; DNP/Out excluded=0; void/scalar results=387.
- Walk-forward: first 3 ET dates used only to fit lags/window/f; OOS evaluation dates=15 (2026-12-06 .. 2026-12-25); n_days>=14 (not TOO SHORT).
- Settlement lag = settled - game_start_utc (includes game duration + Kalshi settlement; no game_end timestamp). Empirical medians/p90 per sport (dedup panel, {'NBA': {'n': 109, 'lag_median_h': 2.59, 'lag_p90_h': 2.959, 'lock_median_h': 3.422, 'lock_p90_h': 3.8}, 'NCAAB': {'n': 651, 'lag_median_h': 2.229, 'lag_p90_h': 2.555, 'lock_median_h': 3.098, 'lock_p90_h': 3.454}, 'NHL': {'n': 99, 'lag_median_h': 2.944, 'lag_p90_h': 3.164, 'lock_median_h': 3.814, 'lock_p90_h': 4.083}}); all joined rows: {'NBA': {'n': 28494, 'lag_median_h': 2.726, 'lag_p90_h': 3.053, 'lock_median_h': 3.581, 'lock_p90_h': 3.891}, 'NCAAB': {'n': 25750, 'lag_median_h': 2.241, 'lag_p90_h': 2.564, 'lock_median_h': 3.113, 'lock_p90_h': 3.482}, 'NHL': {'n': 4246, 'lag_median_h': 2.943, 'lag_p90_h': 3.159, 'lock_median_h': 3.803, 'lock_p90_h': 4.087}}.
- translated_main_fair_used=0; ET slate_date from game_start_utc via America/New_York; Nov 28-29 excluded; no maker-priced ROI claims; RFQ/H29 cut not used; no live APIs; SQLite opened=no.
- Fees: exact ceil(0.07*p*(1-p)*100)/100. Entry: nearest T-60m pregame two-sided ask_valid snapshot; size cap=quoted ask_size (yes: yes_ask_size; no: yes_bid_size).
- F1/F2 audit: real-vig consensus_main/book rows exist (no game_start/settled timestamps); not used for the velocity panel: {'consensus_main': {'n': 147886, 'date_min': '2023-10-24', 'date_max': '2026-04-12', 'n_dates': 476, 'fair_eq_ask_frac': 0.0, 'used_in_velocity_panel': False}, 'book_contract': {'n': 102378, 'date_min': '2023-09-07', 'date_max': '2026-04-16', 'n_dates': 381, 'fair_eq_ask_frac': 0.0, 'used_in_velocity_panel': False}, 'book_game_contract': {'n': 68286, 'date_min': '2024-11-04', 'date_max': '2026-04-06', 'n_dates': 298, 'fair_eq_ask_frac': 0.0, 'used_in_velocity_panel': False}, 'translated_main_fair': {'n': 631421, 'date_min': '2023-10-24', 'date_max': '2026-04-12', 'n_dates': 476, 'fair_eq_ask_frac': 1.0, 'used_in_velocity_panel': False}}.

## Panel diagnostics
- Bands: {'Z_mid': {'n': 246, 'n_days': 18, 'ask_median': 0.46, 'fee_median': 0.02, 'empirical_hit_rate': 0.4024, 'lag_median_h': 2.257, 'lock_median_h': 3.116}, 'Z_fav': {'n': 257, 'n_days': 18, 'ask_median': 0.67, 'fee_median': 0.02, 'empirical_hit_rate': 0.6459, 'lag_median_h': 2.304, 'lock_median_h': 3.184}, 'Z_cliff': {'n': 356, 'n_days': 18, 'ask_median': 0.84, 'fee_median': 0.01, 'empirical_hit_rate': 0.8118, 'lag_median_h': 2.291, 'lock_median_h': 3.17}}
- Sports: {'NCAAB': 651, 'NBA': 109, 'NHL': 99}; fee counts: {'0.02': 661, '0.01': 198}; start hour ET: 12.0 .. 23.983; games/day: {'min': 5, 'median': 41.0, 'max': 125}.
- Intra-date residual correlation (hit-ask, pairwise within ET date): 0.0053 over 28339 pairs (~0 -> independent outcome resampling at p_true is appropriate; block bootstrap preserves day composition/ordering).

## Accounting unit tests
- SLQ-076 ported tests: 21 pass=True (alloc_sum_eq_Wt, wealth_conservation_single_loss, all_lose_gross_zero, all_lose_reduces_wealth, all_lose_never_negative, all_lose_full_cost_zeroes, two_sub_alloc_sum, two_sub_conservation ...).
- Simulator tests: 33 pass=True (alloc<=W, size cap, wealth conservation, all-lose gross=0, fee exactness incl panel-wide, zero-edge E[logW]<=0, no bet W<$1, utilization in [0,1]).

## Policies
- **T0_f:** bet-all-at-open fractional Kelly f: at ET-day open allocate across up to K=5 top-fk legs of the whole day; target_i=f*fk_i*W; scaled so total<=W; integer $1-min contracts; size cap=quoted ask_size; no intraday recycling
- **T1_f:** staged fractional Kelly f: only games starting in current ET clock window (width selected walk-forward); top K=5 fk>0 legs per window; expected settled proceeds recycled into later same-day windows; same sizing/integer/fee rules
- **T2_f:** staged per-hour Kelly f: same staging as T1, but rank legs within window by full-Kelly expected log growth / expected_hours_locked (g*(p,c)/H_i); same sizing/integer/fee rules
- **T3_flat1:** 1 contract on highest-ask leg per ET day at open (mechanical, no edge gate)
- **T3s_flat1_staged:** 1 contract on highest-ask leg in each window, recycling settled proceeds (mechanical staged baseline; width walk-forward)
- **T4_hold:** never bet
- **WF_T0:** walk-forward choice of f in {0.10,0.25,0.50} per OOS date on strictly prior ET dates for T0
- **WF_T1:** walk-forward choice of (f, window_width) in 3x3 per OOS date on strictly prior ET dates for T1
- **WF_T2:** walk-forward choice of (f, window_width) in 3x3 per OOS date on strictly prior ET dates for T2
- K=5; grids={'f': [0.1, 0.25, 0.5], 'window_widths_h': [2.0, 3.0, 4.0], 'window_anchor_hour_et': 11.0}; fees=per contract ceil(0.07*p*(1-p)*100 - 1e-12)/100; no RFQ/H29 haircut (RFQ not used).

## Method notes
- **entry:** nearest T-60m pregame two-sided ask_valid snapshot; ask_size cap = yes_ask_size (yes) / yes_bid_size (no)
- **settlement_timing:** expected_settle = game_start_utc + walk-forward prior-date sport median (settled - game_start); no outcome info used in timing; actual settled timestamps used only for the lag measurement
- **windows:** ET clock windows anchored at 11:00 ET; window width in [2.0, 3.0, 4.0] h selected walk-forward on strictly prior ET dates; proceeds available at first later window whose start >= expected_settle (otherwise next ET day)
- **end_of_day:** end-of-day wealth includes all of that ET date's settled outcomes (overnight settlement rolls into next day's opening cash)
- **duration_note:** settled - game_start_utc includes game duration plus Kalshi settlement delay; no separate game_end timestamp exists in the tracker
- **outcome_resampling:** independent Bernoulli at p_true=clip(ask+delta_p); measured intra-date residual corr ~0.005 so no extra same-day outcome copula imposed; 5-day block bootstrap preserves same-day leg set and intraday ordering
- **utilization:** time-weighted locked capital per ET day = sum(contract_cost * hours_from_decision_to_expected_settle)/(W_start*24); reported as mean percent
- **t2_ranking:** legs ranked within each window by g*(p,c)/expected_hours_locked, where g*(p,c) is full-Kelly expected log growth and expected_hours_locked = expected_settle - entry snapshot time

## Bankroll staging feasibility
- No-bet rule: W<$1.0; min contract cost=$0.37; max contract cost=$0.93; absolute floor=$1.0.
- Below W=$1 the simulator places no bets ($1 granularity gate); below the minimum contract cost no contract can be bought at all. Staged thresholds below are the smallest integer bankroll where >=50% of OOS ET dates admit at least two active windows under deterministic fractional-Kelly arithmetic using each date's walk-forward window width (one contract min per window, win-case recycling; no outcome luck needed).
  - dp=0pp:
    - T1_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T1_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T1_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - mechanical_two_window_floor_usd: $1.0
  - dp=1pp:
    - T1_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T1_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T1_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - T2_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': None, 'n_oos_dates_with_2_eligible_windows': 0, 'n_oos_dates': 15}
    - mechanical_two_window_floor_usd: $1.0
  - dp=2pp:
    - T1_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 82.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - T1_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 33.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - T1_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 17.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - T2_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 82.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - T2_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 33.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - T2_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 17.0, 'n_oos_dates_with_2_eligible_windows': 14, 'n_oos_dates': 15}
    - mechanical_two_window_floor_usd: $1.0
  - dp=4pp:
    - T1_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 28.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - T1_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 11.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - T1_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 6.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - T2_f0.10: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 28.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - T2_f0.25: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 11.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - T2_f0.50: {'min_W_for_2_windows_50pct_oos_dates_kelly_usd': 6.0, 'n_oos_dates_with_2_eligible_windows': 15, 'n_oos_dates': 15}
    - mechanical_two_window_floor_usd: $1.0

## OOS replay (15 ET dates; outcomes resampled at p_true=ask+delta_p)
| delta_p | W0 | policy | n_days | n_bets | E[logW]/day | E[logW]/hr | CI95 date | CI95 game | p_date | p_game | holm_q | terminal_W | maxDD | ruin | util% |
|---:|---:|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 10 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T0_f0.10 | 15 | 56 | 0.00247996 | 0.000103332 | [0.00148374, 0.00322424] | [0.00107545, 0.00323512] | 0.0002 | 0.006 | 0.0504 | 103.79 | 0.005326 | 0 | 1.4453 |
| 4.0 | 10 | T0_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 4.0 | 25 | T0_f0.10 | 15 | 29 | 0.00557371 | 0.000232238 | [0.00357667, 0.00756165] | [0.00543216, 0.00571991] | 0.0002 | 0.0002 | 0.0504 | 27.18 | 0.0 | 0 | 2.8379 |
| 4.0 | 100 | T0_f0.10 | 15 | 73 | -0.00016688 | -6.953e-06 | [-0.00679339, 0.00641352] | [-0.01008259, 0.00812189] | 0.9108 | 0.9904 | 1.0 | 99.75 | 0.060644 | 0 | 5.8262 |
| 0.0 | 10 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T0_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T0_f0.25 | 15 | 68 | 0.00508751 | 0.00021198 | [-0.00222639, 0.01159629] | [-0.00156144, 0.00983293] | 0.084 | 0.122 | 1.0 | 107.93 | 0.033036 | 0 | 4.8023 |
| 4.0 | 10 | T0_f0.25 | 15 | 36 | 0.0112599 | 0.000469163 | [0.00419423, 0.01832557] | [0.00011106, 0.01713412] | 0.0028 | 0.0388 | 0.6356 | 11.84 | 0.042846 | 0 | 8.2189 |
| 4.0 | 25 | T0_f0.25 | 15 | 68 | -0.00053548 | -2.2312e-05 | [-0.01522817, 0.0146887] | [-0.02381896, 0.01839678] | 0.9456 | 0.988 | 1.0 | 24.8 | 0.136531 | 0 | 12.517 |
| 4.0 | 100 | T0_f0.25 | 15 | 75 | -0.0002739 | -1.1412e-05 | [-0.01708175, 0.01596859] | [-0.02640653, 0.02256758] | 0.9576 | 0.9856 | 1.0 | 99.59 | 0.152552 | 0 | 15.5556 |
| 0.0 | 10 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T0_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T0_f0.50 | 15 | 67 | 0.00688522 | 0.000286884 | [-0.00595088, 0.01856948] | [-0.00358976, 0.0150744] | 0.2844 | 0.1944 | 1.0 | 27.72 | 0.05752 | 0 | 7.4573 |
| 2.0 | 100 | T0_f0.50 | 15 | 68 | 0.01110206 | 0.000462586 | [-0.00274796, 0.02407069] | [-0.00114697, 0.02059783] | 0.072 | 0.076 | 1.0 | 118.12 | 0.058633 | 0 | 10.0947 |
| 4.0 | 10 | T0_f0.50 | 15 | 68 | 0.00344288 | 0.000143453 | [-0.02375718, 0.02692674] | [-0.03567707, 0.03634139] | 0.762 | 0.8284 | 1.0 | 10.53 | 0.219492 | 0 | 23.8238 |
| 4.0 | 25 | T0_f0.50 | 15 | 73 | -0.01175066 | -0.000489611 | [-0.04726453, 0.02454129] | [-0.0664628, 0.03530607] | 0.51 | 0.6852 | 1.0 | 20.96 | 0.330074 | 0 | 29.2616 |
| 4.0 | 100 | T0_f0.50 | 15 | 75 | -0.00704626 | -0.000293594 | [-0.04598424, 0.03109361] | [-0.06492417, 0.04285408] | 0.7344 | 0.8544 | 1.0 | 89.97 | 0.329189 | 0 | 32.2409 |
| 0.0 | 10 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T1_f0.10 | 15 | 76 | 0.00373348 | 0.000155562 | [0.0019037, 0.00560517] | [0.0022978, 0.00450711] | 0.0002 | 0.0002 | 0.0504 | 105.76 | 0.006411 | 0 | 0.6871 |
| 4.0 | 10 | T1_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 4.0 | 25 | T1_f0.10 | 15 | 28 | 0.00537719 | 0.00022405 | [0.00354693, 0.00716804] | [0.00523592, 0.00551913] | 0.0002 | 0.0002 | 0.0504 | 27.1 | 0.0 | 0 | 1.0401 |
| 4.0 | 100 | T1_f0.10 | 15 | 179 | 0.00725098 | 0.000302124 | [0.0006866, 0.01517339] | [-0.0037697, 0.01724618] | 0.02 | 0.1988 | 1.0 | 111.49 | 0.039019 | 0 | 3.5979 |
| 0.0 | 10 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T1_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T1_f0.25 | 15 | 137 | 0.00901533 | 0.000375639 | [0.00080692, 0.01772829] | [0.001213, 0.01577562] | 0.016 | 0.028 | 1.0 | 114.48 | 0.021467 | 0 | 2.2779 |
| 4.0 | 10 | T1_f0.25 | 15 | 35 | 0.01080792 | 0.00045033 | [0.00368095, 0.01793239] | [-0.00040376, 0.01671337] | 0.0056 | 0.1112 | 1.0 | 11.76 | 0.050081 | 0 | 2.9747 |
| 4.0 | 25 | T1_f0.25 | 15 | 138 | 0.00966438 | 0.000402683 | [-0.00862898, 0.03042835] | [-0.01565116, 0.03197319] | 0.2988 | 0.4144 | 1.0 | 28.9 | 0.110065 | 0 | 7.022 |
| 4.0 | 100 | T1_f0.25 | 15 | 206 | 0.01744478 | 0.000726866 | [0.00290308, 0.03486438] | [-0.01340494, 0.04528194] | 0.0104 | 0.2516 | 1.0 | 129.91 | 0.111044 | 0 | 9.3313 |
| 0.0 | 10 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T1_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T1_f0.50 | 15 | 115 | 0.01580836 | 0.000658682 | [0.00263427, 0.02983542] | [0.0025105, 0.02609335] | 0.014 | 0.0168 | 1.0 | 31.69 | 0.02672 | 0 | 3.4875 |
| 2.0 | 100 | T1_f0.50 | 15 | 138 | 0.0187105 | 0.000779604 | [0.00439531, 0.03532362] | [0.00166134, 0.03298123] | 0.0002 | 0.034 | 0.0504 | 132.4 | 0.037931 | 0 | 4.6751 |
| 4.0 | 10 | T1_f0.50 | 15 | 109 | 0.01137242 | 0.000473851 | [-0.02273346, 0.03777687] | [-0.03405807, 0.05056646] | 0.4712 | 0.5932 | 1.0 | 11.86 | 0.228328 | 0 | 11.3644 |
| 4.0 | 25 | T1_f0.50 | 15 | 189 | 0.02427249 | 0.001011354 | [0.00535899, 0.04519522] | [-0.02764527, 0.06933244] | 0.0072 | 0.3232 | 1.0 | 35.98 | 0.141558 | 0 | 15.099 |
| 4.0 | 100 | T1_f0.50 | 15 | 205 | 0.0323877 | 0.001349487 | [0.0120379, 0.05582921] | [-0.02230522, 0.0805033] | 0.0016 | 0.2228 | 0.3664 | 162.55 | 0.143025 | 0 | 16.567 |
| 0.0 | 10 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T2_f0.10 | 15 | 76 | 0.00373348 | 0.000155562 | [0.0019236, 0.00563231] | [0.00225034, 0.00450998] | 0.0002 | 0.0004 | 0.0504 | 105.76 | 0.006411 | 0 | 0.6835 |
| 4.0 | 10 | T2_f0.10 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 4.0 | 25 | T2_f0.10 | 15 | 28 | 0.00537719 | 0.00022405 | [0.00355518, 0.0072538] | [0.00523647, 0.00551792] | 0.0002 | 0.0002 | 0.0504 | 27.1 | 0.0 | 0 | 1.0018 |
| 4.0 | 100 | T2_f0.10 | 15 | 186 | 0.0080061 | 0.000333587 | [0.00081388, 0.01698602] | [-0.0039889, 0.01821566] | 0.0124 | 0.1656 | 1.0 | 112.76 | 0.038729 | 0 | 3.5679 |
| 0.0 | 10 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T2_f0.25 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 2.0 | 100 | T2_f0.25 | 15 | 140 | 0.00945066 | 0.000393778 | [0.00095219, 0.01855998] | [0.00145507, 0.01603291] | 0.0144 | 0.0224 | 1.0 | 115.23 | 0.021491 | 0 | 2.1625 |
| 4.0 | 10 | T2_f0.25 | 15 | 35 | 0.01080792 | 0.00045033 | [0.00352794, 0.01783201] | [-0.00040818, 0.01670794] | 0.006 | 0.1192 | 1.0 | 11.76 | 0.050081 | 0 | 2.9247 |
| 4.0 | 25 | T2_f0.25 | 15 | 137 | 0.00927107 | 0.000386295 | [-0.00963121, 0.02893777] | [-0.01600172, 0.03109353] | 0.3492 | 0.4496 | 1.0 | 28.73 | 0.110065 | 0 | 6.9368 |
| 4.0 | 100 | T2_f0.25 | 15 | 203 | 0.01575048 | 0.00065627 | [0.00092667, 0.03280937] | [-0.01444821, 0.04280025] | 0.0144 | 0.2832 | 1.0 | 126.65 | 0.098621 | 0 | 9.0749 |
| 0.0 | 10 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | T2_f0.50 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | T2_f0.50 | 15 | 116 | 0.01568201 | 0.000653417 | [0.00191775, 0.03014641] | [0.00307157, 0.02620665] | 0.0196 | 0.0152 | 1.0 | 31.63 | 0.026769 | 0 | 3.3133 |
| 2.0 | 100 | T2_f0.50 | 15 | 140 | 0.01946652 | 0.000811105 | [0.00421808, 0.03756452] | [0.00233632, 0.0336951] | 0.0002 | 0.0284 | 0.0504 | 133.91 | 0.037519 | 0 | 4.5476 |
| 4.0 | 10 | T2_f0.50 | 15 | 104 | 0.00506898 | 0.000211207 | [-0.02514974, 0.03304129] | [-0.04628812, 0.04824206] | 0.738 | 0.804 | 1.0 | 10.79 | 0.23101 | 0 | 11.2275 |
| 4.0 | 25 | T2_f0.50 | 15 | 183 | 0.02114292 | 0.000880955 | [0.00392372, 0.04274488] | [-0.03298326, 0.06623173] | 0.0188 | 0.4196 | 1.0 | 34.33 | 0.136787 | 0 | 14.5325 |
| 4.0 | 100 | T2_f0.50 | 15 | 199 | 0.02335365 | 0.000973069 | [0.0016883, 0.05049554] | [-0.03575078, 0.07653076] | 0.01 | 0.4124 | 1.0 | 141.95 | 0.155279 | 0 | 16.1658 |
| 0.0 | 10 | T3_flat1 | 15 | 15 | -0.00548635 | -0.000228598 | [-0.02022851, 0.00900196] | [-0.0265539, 0.00913504] | 0.636 | 0.7828 | 1.0 | 9.21 | 0.158621 | 0 | 4.1555 |
| 0.0 | 25 | T3_flat1 | 15 | 15 | -0.00214067 | -8.9195e-05 | [-0.00775157, 0.00336918] | [-0.01032256, 0.00345668] | 0.6364 | 0.7752 | 1.0 | 24.21 | 0.064016 | 0 | 1.5784 |
| 0.0 | 100 | T3_flat1 | 15 | 15 | -0.00052876 | -2.2032e-05 | [-0.0018994, 0.0008208] | [-0.00252733, 0.00083445] | 0.626 | 0.7716 | 1.0 | 99.21 | 0.016076 | 0 | 0.3852 |
| 1.0 | 10 | T3_flat1 | 15 | 15 | -0.01314881 | -0.000547867 | [-0.02744452, 0.00140327] | [-0.0352198, 0.00807506] | 0.1692 | 0.344 | 1.0 | 8.21 | 0.191133 | 0 | 4.1555 |
| 1.0 | 25 | T3_flat1 | 15 | 15 | -0.00495284 | -0.000206368 | [-0.01038509, 0.00050095] | [-0.0132131, 0.00310164] | 0.146 | 0.3152 | 1.0 | 23.21 | 0.077137 | 0 | 1.5784 |
| 1.0 | 100 | T3_flat1 | 15 | 15 | -0.00120414 | -5.0173e-05 | [-0.00253367, 0.00011983] | [-0.0032113, 0.00075907] | 0.1664 | 0.352 | 1.0 | 98.21 | 0.019371 | 0 | 0.3852 |
| 2.0 | 10 | T3_flat1 | 15 | 15 | 0.0013855 | 5.7729e-05 | [-0.01052221, 0.00758312] | [-0.01079102, 0.00771464] | 0.5268 | 0.52 | 1.0 | 10.21 | 0.07852 | 0 | 3.6245 |
| 2.0 | 25 | T3_flat1 | 15 | 15 | 0.00055766 | 2.3236e-05 | [-0.00433874, 0.00310702] | [-0.00445523, 0.00317215] | 0.5288 | 0.5296 | 1.0 | 25.21 | 0.033359 | 0 | 1.4957 |
| 2.0 | 100 | T3_flat1 | 15 | 15 | 0.00013985 | 5.827e-06 | [-0.00111133, 0.00078413] | [-0.00113836, 0.00080832] | 0.5248 | 0.5536 | 1.0 | 100.21 | 0.008607 | 0 | 0.3801 |
| 4.0 | 10 | T3_flat1 | 15 | 15 | 0.0013855 | 5.7729e-05 | [-0.0103575, 0.00760444] | [-0.01074923, 0.00773175] | 0.498 | 0.5124 | 1.0 | 10.21 | 0.07852 | 0 | 3.6245 |
| 4.0 | 25 | T3_flat1 | 15 | 15 | 0.00055766 | 2.3236e-05 | [-0.00434446, 0.00309716] | [-0.00444154, 0.00317339] | 0.5408 | 0.4932 | 1.0 | 25.21 | 0.033359 | 0 | 1.4957 |
| 4.0 | 100 | T3_flat1 | 15 | 15 | 0.00013985 | 5.827e-06 | [-0.00111097, 0.00078352] | [-0.00113784, 0.00080335] | 0.5176 | 0.5316 | 1.0 | 100.21 | 0.008607 | 0 | 0.3801 |
| 0.0 | 10 | T3s_flat1_staged | 15 | 58 | -0.00920755 | -0.000383648 | [-0.02807292, 0.01319257] | [-0.04897419, 0.02652939] | 0.3924 | 0.6424 | 1.0 | 8.71 | 0.228544 | 0 | 5.1142 |
| 0.0 | 25 | T3s_flat1_staged | 15 | 58 | -0.00353193 | -0.000147164 | [-0.01078017, 0.00475974] | [-0.0182542, 0.00979489] | 0.4072 | 0.6624 | 1.0 | 23.71 | 0.093417 | 0 | 1.9354 |
| 0.0 | 100 | T3s_flat1_staged | 15 | 58 | -0.0008656 | -3.6066e-05 | [-0.00262028, 0.00110658] | [-0.00447049, 0.0023791] | 0.39 | 0.6508 | 1.0 | 98.71 | 0.023613 | 0 | 0.4718 |
| 1.0 | 10 | T3s_flat1_staged | 15 | 57 | -0.02368316 | -0.000986798 | [-0.05805028, 0.00124002] | [-0.0653381, 0.01486073] | 0.072 | 0.2332 | 1.0 | 7.01 | 0.316764 | 0 | 4.9064 |
| 1.0 | 25 | T3s_flat1_staged | 15 | 57 | -0.00849193 | -0.00035383 | [-0.02106494, 0.00086054] | [-0.02465548, 0.00576511] | 0.078 | 0.2744 | 1.0 | 22.01 | 0.128662 | 0 | 1.9045 |
| 1.0 | 100 | T3s_flat1_staged | 15 | 57 | -0.00202374 | -8.4323e-05 | [-0.0048877, 0.00012831] | [-0.00585438, 0.00154443] | 0.0688 | 0.2784 | 1.0 | 97.01 | 0.032416 | 0 | 0.4695 |
| 2.0 | 10 | T3s_flat1_staged | 15 | 71 | 0.02171334 | 0.000904723 | [0.01278591, 0.03162823] | [-0.00436315, 0.04438421] | 0.0002 | 0.0948 | 0.0504 | 13.85 | 0.085205 | 0 | 4.099 |
| 2.0 | 25 | T3s_flat1_staged | 15 | 71 | 0.00954894 | 0.000397873 | [0.0050904, 0.01374625] | [-0.00204041, 0.02037664] | 0.0002 | 0.0996 | 0.0504 | 28.85 | 0.0428 | 0 | 1.8363 |
| 2.0 | 100 | T3s_flat1_staged | 15 | 71 | 0.00251849 | 0.000104937 | [0.00131871, 0.00363756] | [-0.00077554, 0.00536731] | 0.0002 | 0.1296 | 0.0504 | 103.85 | 0.012269 | 0 | 0.49 |
| 4.0 | 10 | T3s_flat1_staged | 15 | 57 | 0.00598938 | 0.000249558 | [-0.00243385, 0.01382177] | [-0.02727318, 0.03602911] | 0.168 | 0.6876 | 1.0 | 10.94 | 0.084519 | 0 | 4.0957 |
| 4.0 | 25 | T3s_flat1_staged | 15 | 57 | 0.00246069 | 0.000102529 | [-0.0008467, 0.00573199] | [-0.01109762, 0.01521006] | 0.1672 | 0.7064 | 1.0 | 25.94 | 0.037477 | 0 | 1.7304 |
| 4.0 | 100 | T3s_flat1_staged | 15 | 57 | 0.00062374 | 2.5989e-05 | [-0.0002708, 0.0015178] | [-0.00295471, 0.00390725] | 0.1876 | 0.7308 | 1.0 | 100.94 | 0.009907 | 0 | 0.4453 |
| 0.0 | 10 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 1 | 0.0 |
| 0.0 | 25 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 1 | 0.0 |
| 0.0 | 100 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 1 | 0.0 |
| 1.0 | 10 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 1 | 0.0 |
| 1.0 | 25 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 1 | 0.0 |
| 1.0 | 100 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 1 | 0.0 |
| 2.0 | 10 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 1 | 0.0 |
| 2.0 | 25 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 1 | 0.0 |
| 2.0 | 100 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 1 | 0.0 |
| 4.0 | 10 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 1 | 0.0 |
| 4.0 | 25 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 1 | 0.0 |
| 4.0 | 100 | T4_hold | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 1 | 0.0 |
| 0.0 | 10 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | WF_T0 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | WF_T0 | 15 | 40 | 0.00184101 | 7.6709e-05 | [-0.01085531, 0.01294212] | [-0.00797674, 0.00933] | 0.7604 | 0.6948 | 1.0 | 25.7 | 0.054984 | 0 | 4.0645 |
| 2.0 | 100 | WF_T0 | 15 | 64 | 0.00672269 | 0.000280112 | [-0.00832649, 0.02072416] | [-0.0033111, 0.0146669] | 0.384 | 0.1672 | 1.0 | 110.61 | 0.055236 | 0 | 6.665 |
| 4.0 | 10 | WF_T0 | 15 | 61 | -0.00313944 | -0.00013081 | [-0.03656684, 0.02494769] | [-0.04300604, 0.03042535] | 0.8904 | 0.9344 | 1.0 | 9.54 | 0.25339 | 0 | 22.259 |
| 4.0 | 25 | WF_T0 | 15 | 68 | -0.01454373 | -0.000605989 | [-0.05285324, 0.01835336] | [-0.06705411, 0.03013859] | 0.4228 | 0.594 | 1.0 | 20.1 | 0.329063 | 0 | 26.8138 |
| 4.0 | 100 | WF_T0 | 15 | 74 | -0.01315693 | -0.000548205 | [-0.05839085, 0.02611224] | [-0.07279575, 0.03667933] | 0.5572 | 0.6724 | 1.0 | 82.09 | 0.350988 | 0 | 30.2245 |
| 0.0 | 10 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | WF_T1 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | WF_T1 | 15 | 115 | 0.01580836 | 0.000658682 | [0.00263514, 0.02996649] | [0.00285386, 0.02618152] | 0.0136 | 0.02 | 1.0 | 31.69 | 0.02672 | 0 | 3.4875 |
| 2.0 | 100 | WF_T1 | 15 | 138 | 0.0187105 | 0.000779604 | [0.004412, 0.03532362] | [0.00180958, 0.03311653] | 0.0002 | 0.0272 | 0.0504 | 132.4 | 0.037931 | 0 | 4.6751 |
| 4.0 | 10 | WF_T1 | 15 | 109 | 0.01137242 | 0.000473851 | [-0.02321249, 0.03738831] | [-0.03461384, 0.05110429] | 0.478 | 0.6044 | 1.0 | 11.86 | 0.228328 | 0 | 11.3644 |
| 4.0 | 25 | WF_T1 | 15 | 189 | 0.02427249 | 0.001011354 | [0.0046641, 0.04520435] | [-0.02780638, 0.07017744] | 0.0116 | 0.3352 | 1.0 | 35.98 | 0.141558 | 0 | 15.099 |
| 4.0 | 100 | WF_T1 | 15 | 205 | 0.0323877 | 0.001349487 | [0.01186358, 0.0551833] | [-0.02472357, 0.08190088] | 0.0008 | 0.2324 | 0.184 | 162.55 | 0.143025 | 0 | 16.567 |
| 0.0 | 10 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 0.0 | 25 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 0.0 | 100 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 1.0 | 10 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 1.0 | 25 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 25.0 | 0.0 | 0 | 0.0 |
| 1.0 | 100 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 100.0 | 0.0 | 0 | 0.0 |
| 2.0 | 10 | WF_T2 | 15 | 0 | 0.0 | 0.0 | [0.0, 0.0] | [0.0, 0.0] | 1.0 | 1.0 | 1.0 | 10.0 | 0.0 | 0 | 0.0 |
| 2.0 | 25 | WF_T2 | 15 | 116 | 0.01568201 | 0.000653417 | [0.00223547, 0.03057854] | [0.00320043, 0.02633628] | 0.0128 | 0.0208 | 1.0 | 31.63 | 0.026769 | 0 | 3.3133 |
| 2.0 | 100 | WF_T2 | 15 | 140 | 0.01946652 | 0.000811105 | [0.00421808, 0.03738286] | [0.0023602, 0.03371664] | 0.0002 | 0.026 | 0.0504 | 133.91 | 0.037519 | 0 | 4.5476 |
| 4.0 | 10 | WF_T2 | 15 | 104 | 0.00506898 | 0.000211207 | [-0.02514974, 0.03268122] | [-0.04722026, 0.04677171] | 0.7316 | 0.7944 | 1.0 | 10.79 | 0.23101 | 0 | 11.2275 |
| 4.0 | 25 | WF_T2 | 15 | 183 | 0.02114292 | 0.000880955 | [0.00355347, 0.04274488] | [-0.03325806, 0.06851116] | 0.0148 | 0.4068 | 1.0 | 34.33 | 0.136787 | 0 | 14.5325 |
| 4.0 | 100 | WF_T2 | 15 | 199 | 0.02335365 | 0.000973069 | [0.00169184, 0.05049554] | [-0.03492626, 0.07548345] | 0.0132 | 0.4024 | 1.0 | 141.95 | 0.155279 | 0 | 16.1658 |

## Paired contrasts T1/T2 vs T0 (same f), ET-date block + game-cluster bootstrap B=5000
| delta_p | W0 | contrast | diff E[logW]/day | CI95 date | CI95 game | p_date | p_game | BH q | Holm q | n_days |
|---:|---:|---|---:|---|---|---:|---:|---:|---:|---:|
| 0.0 | 10 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 10 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 10 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 10 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 10 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 10 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 25 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 0.0 | 100 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 10 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 25 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 1.0 | 100 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 10 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 10 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 25 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 25 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 100 | T1_f0.10 vs T0_f0.10 | 0.00125352 | [9.073e-05, 0.00246132] | [0.0007432, 0.00178953] | 0.0364 | 0.0002 | 0.183456 | 1.0 | 15 |
| 2.0 | 100 | T2_f0.10 vs T0_f0.10 | 0.00125352 | [9.073e-05, 0.00246132] | [0.00073482, 0.00178832] | 0.0364 | 0.0002 | 0.183456 | 1.0 | 15 |
| 2.0 | 10 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 10 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 25 | T1_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 25 | T2_f0.25 vs T0_f0.25 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 100 | T1_f0.25 vs T0_f0.25 | 0.00392782 | [0.00036769, 0.00826455] | [-0.00118907, 0.00815876] | 0.0324 | 0.1152 | 0.1701 | 1.0 | 15 |
| 2.0 | 100 | T2_f0.25 vs T0_f0.25 | 0.00436315 | [0.00062674, 0.00931006] | [-0.00081494, 0.00867605] | 0.018 | 0.0872 | 0.103091 | 1.0 | 15 |
| 2.0 | 10 | T1_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 10 | T2_f0.50 vs T0_f0.50 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 2.0 | 25 | T1_f0.50 vs T0_f0.50 | 0.00892313 | [0.00256161, 0.01582526] | [-0.00152749, 0.01814896] | 0.0032 | 0.0808 | 0.0288 | 0.7232 | 15 |
| 2.0 | 25 | T2_f0.50 vs T0_f0.50 | 0.00879679 | [0.00255352, 0.016094] | [-0.00150633, 0.01794943] | 0.002 | 0.0872 | 0.02016 | 0.456 | 15 |
| 2.0 | 100 | T1_f0.50 vs T0_f0.50 | 0.00760844 | [-0.00135802, 0.01669899] | [-0.00346402, 0.0171125] | 0.096 | 0.1636 | 0.424421 | 1.0 | 15 |
| 2.0 | 100 | T2_f0.50 vs T0_f0.50 | 0.00836446 | [-0.00134921, 0.01853729] | [-0.00368372, 0.01796003] | 0.092 | 0.156 | 0.414 | 1.0 | 15 |
| 4.0 | 10 | T1_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 4.0 | 10 | T2_f0.10 vs T0_f0.10 | 0.0 | [0.0, 0.0] | [None, None] | 1.0 | None | 1.0 | 1.0 | 15 |
| 4.0 | 25 | T1_f0.10 vs T0_f0.10 | -0.00019651 | [-0.00060237, 1.457e-05] | [-0.00060837, 1.219e-05] | 0.6168 | 0.7164 | 1.0 | 1.0 | 15 |
| 4.0 | 25 | T2_f0.10 vs T0_f0.10 | -0.00019651 | [-0.00060237, 1.457e-05] | [-0.00060833, 1.276e-05] | 0.6168 | 0.7152 | 1.0 | 1.0 | 15 |
| 4.0 | 100 | T1_f0.10 vs T0_f0.10 | 0.00741786 | [0.00448873, 0.00982869] | [-0.00023274, 0.01381856] | 0.0002 | 0.0556 | 0.002291 | 0.0504 | 15 |
| 4.0 | 100 | T2_f0.10 vs T0_f0.10 | 0.00817297 | [0.00469975, 0.0116462] | [0.00033298, 0.01457274] | 0.0002 | 0.0376 | 0.002291 | 0.0504 | 15 |
| 4.0 | 10 | T1_f0.25 vs T0_f0.25 | -0.00045198 | [-0.00140216, 7.555e-05] | [-0.00279721, 0.00152778] | 0.5444 | 0.7552 | 1.0 | 1.0 | 15 |
| 4.0 | 10 | T2_f0.25 vs T0_f0.25 | -0.00045198 | [-0.00140216, 7.555e-05] | [-0.00279726, 0.00152621] | 0.5444 | 0.7552 | 1.0 | 1.0 | 15 |
| 4.0 | 25 | T1_f0.25 vs T0_f0.25 | 0.01019986 | [0.00404814, 0.01723856] | [-0.00565375, 0.02323915] | 0.0002 | 0.1816 | 0.002291 | 0.0504 | 15 |
| 4.0 | 25 | T2_f0.25 vs T0_f0.25 | 0.00980655 | [0.00342322, 0.01718479] | [-0.00654596, 0.02289763] | 0.0002 | 0.2008 | 0.002291 | 0.0504 | 15 |
| 4.0 | 100 | T1_f0.25 vs T0_f0.25 | 0.01771868 | [0.00924204, 0.02490441] | [-0.00318271, 0.03540611] | 0.0002 | 0.0928 | 0.002291 | 0.0504 | 15 |
| 4.0 | 100 | T2_f0.25 vs T0_f0.25 | 0.01602437 | [0.00573133, 0.02567204] | [-0.00307451, 0.0329303] | 0.0032 | 0.0976 | 0.0288 | 0.7232 | 15 |
| 4.0 | 10 | T1_f0.50 vs T0_f0.50 | 0.00792954 | [-0.01406315, 0.02917558] | [-0.02680462, 0.04015971] | 0.4628 | 0.5988 | 1.0 | 1.0 | 15 |
| 4.0 | 10 | T2_f0.50 vs T0_f0.50 | 0.0016261 | [-0.01792265, 0.02601344] | [-0.03584932, 0.03566467] | 0.9476 | 0.896 | 1.0 | 1.0 | 15 |
| 4.0 | 25 | T1_f0.50 vs T0_f0.50 | 0.03602316 | [0.01815001, 0.05535948] | [-0.00084512, 0.07095599] | 0.0002 | 0.056 | 0.002291 | 0.0504 | 15 |
| 4.0 | 25 | T2_f0.50 vs T0_f0.50 | 0.03289358 | [0.01491746, 0.05419199] | [-0.00638785, 0.07119649] | 0.0002 | 0.096 | 0.002291 | 0.0504 | 15 |
| 4.0 | 100 | T1_f0.50 vs T0_f0.50 | 0.03943396 | [0.01830238, 0.0607308] | [-0.00218934, 0.08143297] | 0.0002 | 0.0632 | 0.002291 | 0.0504 | 15 |
| 4.0 | 100 | T2_f0.50 vs T0_f0.50 | 0.03039991 | [0.01171899, 0.05313943] | [-0.01190697, 0.07256048] | 0.0002 | 0.156 | 0.002291 | 0.0504 | 15 |

## Multiplicity
- Full tested grid: 252 tests; BH<=0.05: 29; Holm<=0.05: 0. Scope: ALL OOS replay cells (policy x delta_p x W0 mean logW/day>0) + ALL paired contrasts T1/T2 vs T0 same f. Bootstrap: ET-date 5-day circular block bootstrap B=5000, 95% CIs; paired game-key cluster bootstrap B=5000.

## MC wealth paths (5-day circular block bootstrap of OOS ET dates; 10,000 paths x 365 calendar days)
- 5-day circular block bootstrap of OOS ET slate dates, 10000 paths x 365 calendar days (outcomes resampled at p_true=clip(ask+delta_p)); cells=180 / expected=180; shards=20.
| delta_p | W0 | policy | E[logW]/day | CI95 | med W | p10 W | p90 W | P($1M) | med days->$1M | P(ruin) | P(DD>50%) | util% |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 10 | T0_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T2_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | WF_T1 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T1_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T4_hold | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 25 | T1_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T3s_flat1_staged | -0.00023093 | [-0.0088882, 0.00442311] | 20.39 | 0.66 | 40.18 | 0.0 | None | 0.2692 | 0.6676 | 3.1202 |
| 4.0 | 100 | T0_f0.25 | 0.01141492 | [0.00642776, 0.01600382] | 6511.17 | 2015.695 | 20311.292 | 0.0 | None | 0.0 | 0.0718 | 16.3465 |
| 4.0 | 25 | T2_f0.50 | 0.02492044 | [0.01678346, 0.02928114] | 286759.56 | 46726.407 | 764487.204 | 0.0445 | 347.0 | 0.0 | 0.6988 | 14.1563 |
| 0.0 | 25 | T0_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T2_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | WF_T1 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T1_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | WF_T0 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T1_f0.10 | 0.00052337 | [-0.00016575, 0.00124647] | 120.72 | 102.338 | 144.051 | 0.0 | None | 0.0 | 0.0 | 0.7555 |
| 2.0 | 25 | T3s_flat1_staged | 0.0006725 | [-0.00363657, 0.0026018] | 36.805 | 18.398 | 55.161 | 0.0 | None | 0.0192 | 0.2265 | 1.8482 |
| 4.0 | 10 | T0_f0.50 | 0.01886275 | [0.00732113, 0.02661411] | 12320.6 | 995.688 | 86105.846 | 0.0 | None | 0.0 | 0.8233 | 30.2236 |
| 4.0 | 100 | T2_f0.50 | 0.02293504 | [0.01683219, 0.02618505] | 521465.02 | 139280.247 | 1062329.428 | 0.1447 | 338.0 | 0.0 | 0.653 | 13.0031 |
| 0.0 | 100 | T0_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T2_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | WF_T2 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T1_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | WF_T0 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T1_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T3s_flat1_staged | 0.00028124 | [-0.00051083, 0.0009195] | 111.83 | 93.41 | 130.251 | 0.0 | None | 0.0 | 0.0001 | 0.4786 |
| 4.0 | 25 | T0_f0.50 | 0.01919268 | [0.00974254, 0.02560437] | 35027.53 | 3331.817 | 164299.513 | 0.0 | None | 0.0 | 0.827 | 30.8596 |
| 4.0 | 10 | T3_flat1 | 0.00196628 | [0.00057161, 0.00286937] | 21.22 | 15.509 | 26.29 | 0.0 | None | 0.0001 | 0.0125 | 2.6778 |
| 0.0 | 10 | T0_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T2_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | WF_T2 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T2_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | WF_T0 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 25 | T1_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T4_hold | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T0_f0.50 | 0.018263 | [0.00977594, 0.02305934] | 99451.885 | 14465.381 | 300971.104 | 0.0 | None | 0.0 | 0.7993 | 29.2745 |
| 4.0 | 25 | T3_flat1 | 0.00097575 | [0.00026112, 0.00152064] | 36.2 | 30.51 | 41.26 | 0.0 | None | 0.0 | 0.0 | 1.2795 |
| 0.0 | 25 | T0_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T2_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | WF_T2 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T2_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | WF_T1 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T1_f0.25 | 0.00181187 | [-0.00024999, 0.00393595] | 192.285 | 117.95 | 322.202 | 0.0 | None | 0.0 | 0.0033 | 2.3568 |
| 2.0 | 25 | T4_hold | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 10 | T1_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T3_flat1 | 0.00028459 | [6.819e-05, 0.00046828] | 111.27 | 105.52 | 116.37 | 0.0 | None | 0.0 | 0.0 | 0.3628 |
| 0.0 | 100 | T0_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T2_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T0_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T2_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | WF_T1 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T1_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T4_hold | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 25 | T1_f0.10 | 0.00507708 | [0.00084858, 0.00808895] | 168.18 | 73.297 | 338.066 | 0.0 | None | 0.0 | 0.0 | 2.4558 |
| 4.0 | 10 | T3s_flat1_staged | 0.004032 | [0.00207668, 0.00533365] | 47.19 | 31.53 | 62.2 | 0.0 | None | 0.0118 | 0.1232 | 2.0424 |
| 0.0 | 10 | T0_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T2_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T0_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T2_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | WF_T1 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 25 | T1_f0.50 | 0.00265035 | [-0.00181917, 0.00696182] | 65.355 | 23.779 | 180.542 | 0.0 | None | 0.0 | 0.1548 | 3.6857 |
| 2.0 | 10 | WF_T0 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T1_f0.10 | 0.0083494 | [0.00572202, 0.01094017] | 2110.53 | 1124.628 | 3914.81 | 0.0 | None | 0.0 | 0.0 | 4.09 |
| 4.0 | 25 | T3s_flat1_staged | 0.00244246 | [0.0011964, 0.00335283] | 62.255 | 47.23 | 77.181 | 0.0 | None | 0.0 | 0.0032 | 1.1409 |
| 0.0 | 25 | T0_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T3_flat1 | -0.00251443 | [-0.0092641, 0.00138028] | 6.38 | 0.64 | 13.28 | 0.0 | None | 0.2534 | 0.6692 | 4.7958 |
| 1.0 | 100 | T0_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T2_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | WF_T2 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T1_f0.50 | 0.00333226 | [-0.00099586, 0.00765968] | 339.395 | 118.027 | 948.14 | 0.0 | None | 0.0 | 0.2984 | 4.7868 |
| 2.0 | 25 | WF_T0 | 0.00100658 | [-0.00130624, 0.00339794] | 35.94 | 21.32 | 62.742 | 0.0 | None | 0.0 | 0.0318 | 4.6838 |
| 4.0 | 10 | T1_f0.25 | 0.0123866 | [-0.00056382, 0.02128847] | 1927.47 | 8.45 | 10807.509 | 0.0 | None | 0.0 | 0.022 | 6.4135 |
| 4.0 | 100 | T3s_flat1_staged | 0.00085859 | [0.00035224, 0.00129692] | 137.32 | 122.12 | 152.27 | 0.0 | None | 0.0 | 0.0 | 0.3841 |
| 0.0 | 100 | T0_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T3_flat1 | -0.00053941 | [-0.00239504, 0.00063842] | 21.42 | 14.409 | 28.24 | 0.0 | None | 0.0003 | 0.0984 | 1.7165 |
| 1.0 | 10 | T0_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T2_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | WF_T2 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T2_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | WF_T0 | 0.00140575 | [-0.00141555, 0.00419262] | 166.31 | 85.618 | 328.856 | 0.0 | None | 0.0 | 0.1126 | 6.6927 |
| 4.0 | 25 | T1_f0.25 | 0.01784019 | [0.01181988, 0.02328958] | 17677.485 | 4040.805 | 66932.83 | 0.0 | None | 0.0 | 0.041 | 9.3027 |
| 4.0 | 10 | T4_hold | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T1_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T3_flat1 | -0.00010511 | [-0.0004356, 0.00017433] | 96.49 | 89.45 | 103.281 | 0.0 | None | 0.0 | 0.0 | 0.3896 |
| 1.0 | 25 | T0_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T2_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | WF_T2 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 25 | T2_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | WF_T1 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T1_f0.25 | 0.01816295 | [0.01262296, 0.02248378] | 82692.64 | 21455.761 | 235301.449 | 0.0002 | 352.0 | 0.0 | 0.0506 | 9.4758 |
| 4.0 | 25 | T4_hold | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T1_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T3s_flat1_staged | -0.00647 | [-0.01033496, 0.00152398] | 0.79 | 0.4 | 6.715 | 0.0 | None | 0.8661 | 0.9819 | 2.8734 |
| 1.0 | 100 | T0_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T2_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T0_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T2_f0.10 | 0.00052533 | [-0.00016982, 0.00124878] | 120.84 | 102.239 | 144.231 | 0.0 | None | 0.0 | 0.0 | 0.7524 |
| 2.0 | 25 | WF_T1 | 0.00266938 | [-0.00181699, 0.00681635] | 66.46 | 23.398 | 178.188 | 0.0 | None | 0.0 | 0.1519 | 3.6845 |
| 4.0 | 10 | T1_f0.50 | 0.02498026 | [0.01363593, 0.03091172] | 138208.395 | 11154.029 | 517061.696 | 0.0093 | 351.0 | 0.0 | 0.7014 | 14.8063 |
| 4.0 | 100 | T4_hold | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T1_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T3s_flat1_staged | -0.00502613 | [-0.01202756, 0.0007565] | 7.09 | 0.56 | 24.55 | 0.0 | None | 0.3988 | 0.8377 | 2.8754 |
| 1.0 | 10 | T0_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T2_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 25 | T0_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T2_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | WF_T1 | 0.00333353 | [-0.00105519, 0.00754663] | 340.14 | 119.434 | 955.438 | 0.0 | None | 0.0 | 0.2917 | 4.7866 |
| 4.0 | 25 | T1_f0.50 | 0.0249623 | [0.01695327, 0.02919403] | 295147.925 | 47718.4 | 766897.38 | 0.0396 | 347.0 | 0.0 | 0.683 | 14.7407 |
| 4.0 | 10 | WF_T0 | 0.01764225 | [0.00602837, 0.02573094] | 7619.43 | 630.923 | 56349.487 | 0.0 | None | 0.0 | 0.7901 | 28.1995 |
| 0.0 | 10 | T1_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T3s_flat1_staged | -0.00055588 | [-0.00154008, 0.00020654] | 82.71 | 65.978 | 99.15 | 0.0 | None | 0.0 | 0.0105 | 0.5199 |
| 1.0 | 25 | T0_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T3_flat1 | -0.00073421 | [-0.00804915, 0.00184232] | 10.25 | 2.378 | 16.4 | 0.0 | None | 0.0918 | 0.4231 | 4.1979 |
| 2.0 | 100 | T0_f0.10 | 0.00034996 | [-0.00017861, 0.00085128] | 114.08 | 100.299 | 127.63 | 0.0 | None | 0.0 | 0.0 | 1.426 |
| 2.0 | 25 | T2_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | WF_T2 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T1_f0.50 | 0.02304212 | [0.01690025, 0.02619074] | 538402.785 | 147895.545 | 1080343.967 | 0.1561 | 339.0 | 0.0 | 0.6387 | 13.5323 |
| 4.0 | 25 | WF_T0 | 0.01809243 | [0.00895262, 0.02470094] | 22692.495 | 2297.666 | 115733.498 | 0.0 | None | 0.0 | 0.7938 | 29.1513 |
| 0.0 | 25 | T1_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | T4_hold | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T0_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T3_flat1 | -5.63e-05 | [-0.0014849, 0.00090459] | 25.27 | 18.38 | 31.53 | 0.0 | None | 0.0001 | 0.0214 | 1.5635 |
| 2.0 | 10 | T0_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T2_f0.25 | 0.00184698 | [-0.00026412, 0.00395198] | 196.465 | 117.579 | 329.262 | 0.0 | None | 0.0 | 0.0036 | 2.2245 |
| 2.0 | 25 | WF_T2 | 0.00267258 | [-0.00181486, 0.00697752] | 66.13 | 23.979 | 180.926 | 0.0 | None | 0.0 | 0.1575 | 3.5845 |
| 4.0 | 10 | T2_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | WF_T0 | 0.01744579 | [0.00940188, 0.02240479] | 71656.215 | 10258.938 | 232630.118 | 0.0 | None | 0.0 | 0.7665 | 27.9498 |
| 0.0 | 100 | T1_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | T4_hold | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T1_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T3_flat1 | -4.67e-06 | [-0.00029995, 0.00024989] | 100.24 | 93.28 | 106.44 | 0.0 | None | 0.0 | 0.0 | 0.3826 |
| 2.0 | 25 | T0_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T2_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | WF_T2 | 0.00339936 | [-0.00100006, 0.00777475] | 347.08 | 120.155 | 1000.911 | 0.0 | None | 0.0 | 0.2951 | 4.6602 |
| 4.0 | 25 | T2_f0.10 | 0.0050731 | [0.00046995, 0.00816092] | 168.54 | 72.554 | 340.102 | 0.0 | None | 0.0 | 0.0 | 2.3914 |
| 4.0 | 10 | WF_T1 | 0.02495663 | [0.0133965, 0.03091296] | 138306.5 | 11141.92 | 518555.935 | 0.0101 | 352.0 | 0.0 | 0.6935 | 14.7929 |
| 0.0 | 10 | T1_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | T4_hold | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T1_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T3s_flat1_staged | -0.00387771 | [-0.00979603, 0.00307597] | 0.95 | 0.48 | 21.841 | 0.0 | None | 0.5742 | 0.8832 | 3.3319 |
| 2.0 | 100 | T0_f0.25 | 0.00109464 | [-0.00052306, 0.00275856] | 148.57 | 100.669 | 221.404 | 0.0 | None | 0.0 | 0.0013 | 4.6776 |
| 2.0 | 25 | T2_f0.50 | 0.00271867 | [-0.00181911, 0.0070538] | 66.85 | 24.128 | 191.281 | 0.0 | None | 0.0 | 0.1553 | 3.5817 |
| 4.0 | 10 | T0_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 4.0 | 100 | T2_f0.10 | 0.00852267 | [0.00588328, 0.01112881] | 2255.19 | 1197.859 | 4174.432 | 0.0 | None | 0.0 | 0.0 | 4.045 |
| 4.0 | 25 | WF_T1 | 0.02502531 | [0.01693481, 0.02922588] | 297852.72 | 50538.03 | 771126.614 | 0.0427 | 346.0 | 0.0 | 0.6764 | 14.7059 |
| 0.0 | 25 | T1_f0.50 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | WF_T0 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T1_f0.10 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T3s_flat1_staged | -0.0015562 | [-0.01045675, 0.00160309] | 21.0 | 0.98 | 36.941 | 0.0 | None | 0.1058 | 0.5281 | 2.3369 |
| 2.0 | 10 | T0_f0.50 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T2_f0.50 | 0.00337531 | [-0.0009299, 0.00775539] | 340.72 | 119.59 | 986.462 | 0.0 | None | 0.0 | 0.2956 | 4.6576 |
| 4.0 | 25 | T0_f0.10 | 0.00318916 | [0.00089581, 0.00500901] | 81.34 | 51.61 | 124.845 | 0.0 | None | 0.0 | 0.0 | 4.2588 |
| 4.0 | 10 | T2_f0.25 | 0.01217302 | [-0.00057056, 0.0210833] | 1846.02 | 8.44 | 10094.333 | 0.0 | None | 0.0 | 0.0231 | 6.2553 |
| 4.0 | 100 | WF_T1 | 0.02302624 | [0.01726461, 0.02618184] | 530240.095 | 145868.665 | 1068040.53 | 0.1537 | 340.0 | 0.0 | 0.639 | 13.5355 |
| 0.0 | 100 | T1_f0.50 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 25 | WF_T0 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T1_f0.25 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T3s_flat1_staged | -0.00014455 | [-0.00097096, 0.00051775] | 95.73 | 79.368 | 112.32 | 0.0 | None | 0.0 | 0.0002 | 0.482 |
| 2.0 | 25 | T0_f0.50 | 0.00167981 | [-0.00179791, 0.0049166] | 45.815 | 22.49 | 98.973 | 0.0 | None | 0.0 | 0.095 | 7.9835 |
| 2.0 | 10 | T3_flat1 | 0.00053414 | [-0.00307127, 0.00222902] | 13.61 | 7.28 | 19.56 | 0.0 | None | 0.0193 | 0.1981 | 3.556 |
| 4.0 | 100 | T0_f0.10 | 0.00458717 | [0.00270565, 0.00638459] | 534.225 | 340.476 | 833.749 | 0.0 | None | 0.0 | 0.0 | 6.1885 |
| 4.0 | 25 | T2_f0.25 | 0.01775006 | [0.01168483, 0.02321369] | 16931.445 | 3925.023 | 63173.986 | 0.0 | None | 0.0 | 0.0417 | 9.1326 |
| 4.0 | 10 | WF_T2 | 0.02507523 | [0.01368923, 0.03092286] | 139523.62 | 12424.755 | 526100.14 | 0.0099 | 349.0 | 0.0 | 0.7128 | 14.2465 |
| 0.0 | 10 | T2_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 100 | WF_T0 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T1_f0.25 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 10 | T4_hold | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T0_f0.50 | 0.00205644 | [-0.00148629, 0.00564437] | 211.235 | 91.399 | 499.765 | 0.0 | None | 0.0 | 0.2265 | 10.1549 |
| 2.0 | 25 | T3_flat1 | 0.00032712 | [-0.00081316, 0.00112184] | 28.66 | 22.289 | 34.62 | 0.0 | None | 0.0 | 0.003 | 1.4523 |
| 4.0 | 10 | T0_f0.25 | 0.00777752 | [-0.00057394, 0.01426737] | 267.81 | 8.45 | 972.4 | 0.0 | None | 0.0 | 0.0249 | 11.0504 |
| 4.0 | 100 | T2_f0.25 | 0.01810205 | [0.01242796, 0.02240803] | 81134.825 | 21009.729 | 229040.762 | 0.0001 | 344.0 | 0.0 | 0.0491 | 9.295 |
| 4.0 | 25 | WF_T2 | 0.02482578 | [0.01659278, 0.02917684] | 283356.66 | 42328.45 | 755864.612 | 0.0398 | 350.0 | 0.0 | 0.7063 | 14.1868 |
| 0.0 | 25 | T2_f0.10 | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 0.0 | 10 | WF_T1 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 100 | T1_f0.25 | 0.0 | [0.0, 0.0] | 100.0 | 100.0 | 100.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 1.0 | 25 | T4_hold | 0.0 | [0.0, 0.0] | 25.0 | 25.0 | 25.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 10 | T1_f0.10 | 0.0 | [0.0, 0.0] | 10.0 | 10.0 | 10.0 | 0.0 | None | 0.0 | 0.0 | 0.0 |
| 2.0 | 100 | T3_flat1 | 9.533e-05 | [-0.00017186, 0.00032853] | 103.63 | 97.43 | 109.71 | 0.0 | None | 0.0 | 0.0 | 0.3758 |
| 4.0 | 25 | T0_f0.25 | 0.01086534 | [0.00571848, 0.01565329] | 1356.68 | 389.46 | 4310.113 | 0.0 | None | 0.0 | 0.057 | 15.5516 |
| 4.0 | 10 | T2_f0.50 | 0.02499642 | [0.01372528, 0.03093811] | 139816.895 | 10592.224 | 526867.849 | 0.01 | 351.0 | 0.0 | 0.7156 | 14.2464 |
| 4.0 | 100 | WF_T2 | 0.02297735 | [0.01677986, 0.02617144] | 525879.435 | 143396.087 | 1081918.311 | 0.152 | 338.0 | 0.0 | 0.6502 | 12.9674 |

## Empirical real-outcome diagnostic (delta_p=0, actual settled outcomes, real asks; no injection)
- {'T0_f0.25': {'10': {'E_logW_per_day': 0.0, 'terminal_W': 10.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '25': {'E_logW_per_day': 0.0, 'terminal_W': 25.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '100': {'E_logW_per_day': 0.0, 'terminal_W': 100.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}}, 'T1_f0.25': {'10': {'E_logW_per_day': 0.0, 'terminal_W': 10.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '25': {'E_logW_per_day': 0.0, 'terminal_W': 25.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '100': {'E_logW_per_day': 0.0, 'terminal_W': 100.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}}, 'T2_f0.25': {'10': {'E_logW_per_day': 0.0, 'terminal_W': 10.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '25': {'E_logW_per_day': 0.0, 'terminal_W': 25.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}, '100': {'E_logW_per_day': 0.0, 'terminal_W': 100.0, 'max_drawdown': 0.0, 'ruined': 0, 'n_bets': 0}}, 'T3_flat1': {'10': {'E_logW_per_day': -0.00548635, 'terminal_W': 9.21, 'max_drawdown': 0.157365, 'ruined': 0, 'n_bets': 15}, '25': {'E_logW_per_day': -0.00214067, 'terminal_W': 24.21, 'max_drawdown': 0.066332, 'ruined': 0, 'n_bets': 15}, '100': {'E_logW_per_day': -0.00052876, 'terminal_W': 99.21, 'max_drawdown': 0.017042, 'ruined': 0, 'n_bets': 15}}, 'T3s_flat1_staged': {'10': {'E_logW_per_day': -0.02659908, 'terminal_W': 6.71, 'max_drawdown': 0.391107, 'ruined': 0, 'n_bets': 58}, '25': {'E_logW_per_day': -0.00940686, 'terminal_W': 21.71, 'max_drawdown': 0.165642, 'ruined': 0, 'n_bets': 58}, '100': {'E_logW_per_day': -0.00223023, 'terminal_W': 96.71, 'max_drawdown': 0.042665, 'ruined': 0, 'n_bets': 58}}, 'T4_hold': {'10': {'E_logW_per_day': 0.0, 'terminal_W': 10.0, 'max_drawdown': 0.0, 'ruined': 1, 'n_bets': 0}, '25': {'E_logW_per_day': 0.0, 'terminal_W': 25.0, 'max_drawdown': 0.0, 'ruined': 1, 'n_bets': 0}, '100': {'E_logW_per_day': 0.0, 'terminal_W': 100.0, 'max_drawdown': 0.0, 'ruined': 1, 'n_bets': 0}}}

## Guardrails
- translated_main_fair_used: 0
- real_kalshi_asks_only: True
- et_slate_date: True
- nov_28_29_excluded: True
- f3_coverage_gate_pass: True
- maker_priced_roi_claims: 0
- rfq_h29_cut_used: False
- sqlite_opened: False
- no_live_bets: True
- no_secrets: True
- strict_walk_forward: True
- delta_p_interpretation: calibrated stress grid: p_true=clip(ask+delta_p); NOT an observed edge claim
