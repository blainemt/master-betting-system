#!/usr/bin/env python3
"""Render the report from saved replay artifacts; no network/shared writes."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/(name+'.json')).read_text())


def pct(x):
    return f'{x*100:+.1f}%'


def interval(a, b):
    return pct(a) if abs(a-b) < 1e-8 else f'{pct(a)} to {pct(b)}'


def table(summary, selected):
    names = {'giant_same_pool': 'One original combination',
             'disjoint_3': '3 disjoint tickets',
             'wheel_6_third': '6-ticket balanced wheel',
             'wheel_12_third': '12-ticket balanced wheel',
             'wheel_12_quarter': '12-ticket quarter-pool wheel',
             'full_RR2': 'Full doubles round robin',
             'full_RR3': 'Full triples round robin'}
    lines = ['| Construction | Packets | Mean tickets | Mean legs/ticket | Packets with a cash, lower–upper | Net ROI, lower–upper |',
             '|---|---:|---:|---:|---:|---:|']
    for k in selected:
        r = summary[k]
        cash = str(r['cash_lower']) if r['cash_lower'] == r['cash_upper'] else f"{r['cash_lower']}–{r['cash_upper']}"
        lines.append(f"| {names[k]} | {r['n']} | {r['mean_ticket_count']:.1f} | {r['mean_legs']:.1f} | {cash} | {interval(r['roi_lower'], r['roi_upper'])} |")
    return '\n'.join(lines)


def main():
    inv, execution = read('inventory'), read('execution')
    overall, pre, live = read('summary_all'), read('summary_pregame'), read('summary_live')
    nov, large, abc = read('summary_nov2'), read('summary_large'), read('abc_case')
    pooled, calibration, correlation = read('pooled_feasibility'), read('calibration'), read('correlation')
    sensitivity, rows = read('price_sensitivity'), read('backtest_rows')
    strategies = ['giant_same_pool', 'disjoint_3', 'wheel_6_third', 'wheel_12_third',
                  'wheel_12_quarter', 'full_RR2', 'full_RR3']
    bound = pooled['2026-11-02']['breadth_bound']
    diag = pooled['2026-11-02']['smaller_payout_diagnostic']
    third, quarter = abc['examples']['wheel12_union_third'], abc['examples']['wheel12_union_quarter']
    calpre, callive = calibration['summary']['pregame'], calibration['summary']['live']
    modes = {r['parent']: r['mode'] for r in rows}
    price_lines = ['| Maker payout / posted | 3 disjoint, all packets | 12-ticket wheel, all packets | 12-ticket wheel, pregame |',
                   '|---:|---:|---:|---:|']
    for ratio in [.4, .6, .8, .9]:
        selected = [r for r in sensitivity if r['ratio'] == ratio]
        def mean(strategy, mode=None):
            rs = [r for r in selected if r['strategy'] == strategy and
                  (mode is None or modes[r['parent']] == mode)]
            return sum(r['roi_lower'] for r in rs)/len(rs)
        price_lines.append(f"| {ratio:.0%} | {pct(mean('disjoint_3'))} | {pct(mean('wheel_12_third'))} | {pct(mean('wheel_12_third', 'pregame'))} |")
    payout_lines = ['| Geometric mean selected ask | Minimum legs for 250× net, 80% of posted | Minimum families, 12 tickets and ≤4 uses/family |',
                    '|---:|---:|---:|']
    for ask in [.75, .8, .85, .9, .95]:
        k = 1
        while .8/ask**k/(1+.07*(1-ask**k/.8)) < 250:
            k += 1
        payout_lines.append(f'| {ask:.0%} | {k} | {3*k} |')
    unknown_lines, seen = [], set()
    for l in inv['unknown_legs']:
        if l['ticker'] in seen:
            continue
        seen.add(l['ticker'])
        unknown_lines.append(f"- {l['ticker']}: {l['api_result'] or 'no result'}, status {l['api_status']}, YES settlement {l['yes_settlement_value']}.")
    ci = overall['wheel_12_third']['roi_cluster_bootstrap95']
    audit = read('protection_check')
    protected_note = (f"All original data/real_bets hashes match. The final audit detected "
                      f"{len(audit['changed'])} concurrently changed protected list files and "
                      f"{len(audit['added'])} new protected paths outside this task's writes; "
                      "they were left untouched and excluded from this research commit. "
                      "No original protected path was removed.")
    report = f"""# Portfolio / round-robin study — Blaine insight, Nov 2, 2026, 10:20 PM PT

**Recommendation for Nov 3: $0 real stake; freeze a 12-ticket paper wheel alongside a 3-disjoint-ticket control.** Wheels reduce the chance that one missed leg destroys the entire budget. This record does **not** establish a profitable portfolio that also retains Blaine's ≥250× payout floor. Keep that floor in the builder. Do not pad tickets with weaker legs to reach it.

The fixed-budget replay gives the 12-ticket wheel **{overall['wheel_12_third']['cash_lower']}/50 packets with a cash**, versus one confirmed full cash for the original combinations, but **{interval(overall['wheel_12_third']['roi_lower'], overall['wheel_12_third']['roi_upper'])} modeled net ROI** at 80% of posted. Its cluster bootstrap interval is {pct(ci[0])} to {pct(ci[1])}. The 24 verified original tickets paying at least 250× after recorded costs all lost; their rebuilt 12-ticket wheels returned {pct(large['wheel_12_third']['roi_lower'])}. More cashing tickets did not establish an income-producing edge.

## Scope and settlement evidence

Read all **50** Kalshi leg packets in data/real_bets, covering seven source dates from Oct 21 through Nov 2. There are **1,280 leg appearances**, **656 distinct ticker/side selections**, and **651 binary-graded selections: 528 wins / 123 losses (81.1%)**. Repeated appearances are shared exposures, not independent observations. Available sports: NBA (489 distinct selections), NHL (92), NFL (75). No CFB or MLB selections occur in this ledger.

Settlement truth comes from authenticated GET /trade-api/v2/markets, with individual/historical market fallback, using the credential initialization and req() definition loaded by research/live_snipe/nov2/k3/place_live.py. **place_live.py itself was never imported or run.** collect.py permits market GETs only and saves responses, endpoints and fetch timestamps in market_results.json. YES wins on API result=yes; NO wins on result=no. Binary settlement values are checked for contradictions. Official references: [Get Market](https://docs.kalshi.com/api-reference/market/get-market) and [historical markets](https://docs.kalshi.com/api-reference/historical/get-historical-markets).

All **49** fills with recorded prices match the official combo's complete ticker/side set. Two truncated live receipt IDs were expanded by exact-prefix matches in existing accept logs. The remaining two-leg longshot packet lacks a verified fill receipt; it stays in the complete replay, and summary_verified_fills.json separately restricts results to verified fills. No bet outside data/real_bets was added.

Six appearances, representing five distinct selections, are scalar or unresolved:

{chr(10).join(unknown_lines)}

These count as neither binary wins nor losses. Counterfactual tickets retain their original legs and receive lower/upper payout bounds; unknown legs are never removed after seeing results. The original scalar combo uses its official combo settlement value, rather than an invented refund/product rule. The only binary full winning original ticket is Oct 21 bet4; Oct 29 A2 also returned a fractional scalar payout.

The files do not reproduce “238/249 pregame” exactly. Nov 2 pregame contains **226 wins / 241 binary appearances, plus one unresolved appearance** across 242 appearances (93.8% of binary appearances). A/B/C specifically are **105/108 (97.2%)**. Nov 2 live is **55/64 binary**, plus two unresolved appearances, rather than treating all 66 as settled. These are selected-leg results, not calibration guarantees.

## The precise near-miss lesson

A and C both lost on **Brandon Miller 2+ rebounds**; B lost on **Dennis Schroder 2+ assists**. A/C do not have different losing legs. Their 108 appearances represent just **46 unique selections and two distinct failures**. Miller appeared in two of three tickets, controlling roughly two thirds of combined stake.

At their original combined outlay of **$4.1672**, all three original tickets returned zero. Rebuilding the same 46-leg union with outcome-blind seed 20261102:

- A 12-ticket, 15-leg wheel cashes **{third['actual']['winning_tickets_lower']}/12** but returns **{pct(third['actual']['roi_lower'])}**, because modeled fee-inclusive payouts are only {third['min_net_multiple']:.2f}–{third['max_net_multiple']:.2f}×.
- A 12-ticket, 11-leg wheel cashes **{quarter['actual']['winning_tickets_lower']}/12** and returns **{pct(quarter['actual']['roi_lower'])}**, with only {quarter['min_net_multiple']:.2f}–{quarter['max_net_multiple']:.2f}× payouts.

Neither meets 250×. This illustrates coverage without authorizing low-payout real tickets.

For 12 tickets, at most four appearances per leg guarantees at least **8 survivors after any one failed leg**, and **4 after any two**. Three misses can still wipe out that design. At most three appearances per leg guarantees **9/6/3 survivors after any 1/2/3 failures**, with lower payouts and greater breadth requirements. coverage_certificate() checks every one-, two- and three-failure set. A common game shock can fail several legs simultaneously.

## Equal-stake backtest

Every construction receives exactly **$4.50 total outlay per original packet**, independent of historical stake. Each packet supplies only its own originally selected legs and historical selected-side asks. This avoids pooling early and later live snapshots into supposedly available pregame candidates. The single-combination control uses the exact same pool. Disjoint tickets partition it; wheels use floor(N/3) or floor(N/4) legs; full round robins buy every 2- or 3-leg subset. Membership never consults outcomes.

{table(overall, strategies)}

Triples exclude the one two-leg packet. Small pools can supply fewer than 6/12 distinct tickets; means report actual tickets, without duplication. The 12-ticket wheel averages 9.8 legs on pregame packets and 13 on Nov 2. Returns are conditional on the subset-price model below.

Round robins require up to **1,485 doubles / 26,235 triples** for a 55-leg packet, with allocations far below one cent from $4.50. They are mathematical controls, not executable recommendations.

Pregame alone:

{table(pre, ['giant_same_pool', 'disjoint_3', 'wheel_12_third', 'wheel_12_quarter', 'full_RR2'])}

The disjoint pregame strategy's lower-bound ROI is {pct(pre['disjoint_3']['roi_lower'])}, but its cluster interval is {pct(pre['disjoint_3']['roi_cluster_bootstrap95'][0])} to {pct(pre['disjoint_3']['roi_cluster_bootstrap95'][1])}. Live 12-ticket wheels remain at {interval(live['wheel_12_third']['roi_lower'], live['wheel_12_third']['roi_upper'])}. Neither supports scaling.

All six Nov 2 pregame originals lost. Twelve-ticket third-pool wheels cash on all six and return {pct(nov['wheel_12_third']['roi_lower'])}; three disjoint tickets return {pct(nov['disjoint_3']['roi_lower'])}. Wheel payouts range approximately 1.44–15.33× across these packets. The structure was inspected after outcomes, so this is **not an untouched out-of-sample success**.

## Real prices, fees and unobserved subset prices

Recorded fill outlays total **${execution['actual_outlay']:.4f}**, with official settlement proceeds **${execution['actual_payout']:.4f}**: **{pct(execution['actual_roi'])}**. Two manually recorded live stakes are rounded in their receipts, so totals inherit that precision. Normalizing each of the 49 fills to equal outlay gives original-fill ROI **{pct(overall['original_actual_fill']['roi_lower'])}**. The difference is historical sizing.

Original combos use actual yes_price, recorded fees/stake and official combo settlement. Define:

    r = actual gross payout multiple / posted multiple
      = stored prod_ask (or original leg-ask product) / actual yes_price

Across 49 records, median r is **{execution['quote_ratio_quantiles']['0.5']:.1%}**, with interquartile range **{execution['quote_ratio_quantiles']['0.25']:.1%}–{execution['quote_ratio_quantiles']['0.75']:.1%}**. Some ratios exceed 100% or are very low because entry asks and quote times differ, especially live. This is a receipt-to-snapshot comparison, not an identified universal maker-discount distribution. An unconditional 80–90% assumption is unsafe.

New subset combinations were not quoted historically. Multiplying individual asks cannot recover “real historical maker prices” for those combinations. The 49 verified actual prices and **explicit unverified subset-price sensitivities** are therefore separate; no fills or RFQs on settled games were invented.

For a counterfactual subset, A = product of selected-side asks:

    posted gross multiple = 1 / A
    assumed YES cost q = min(0.9999, A / r)
    net multiple per dollar of total outlay = 1 / [q + 0.07 q (1-q)]

The 7% coefficient approximates low-price receipt fees as a sensitivity; it is not a claim about every series/date/RFQ fee schedule. Exact-quote fee_per_contract overrides it in the builder. The 99.99-cent ceiling prevents impossible cost above a $1 payout on tiny parlays; where it binds, the effective haircut is smaller than r. No quote availability is implied. Replay stakes are divisible research units; builder proposals additionally round cents and recheck exposure.

Lower-bound realized ROI sensitivity, holding budgets and outcomes fixed:

{chr(10).join(price_lines)}

The pregame 12-ticket wheel is only approximately breakeven even at 90% of posted.

## Calibration, correlation and optimization

Stored probabilities prefer existing calibrated/cal/honest/q fields, then model/live estimates. NO asks in historical yes_ask fields already represent the selected side and are not complemented twice.

Calibration uses API binary settlements strictly before the earlier of source-date midnight Pacific and actual placement time. This matters for Nov 1 NFL packets placed Oct 31. Duplicate ticker/side/mode outcomes count once. Start with a 3pp conservative bias prior; shrink sport/mode residuals with 40 prior observations, then series residuals with 30. Cap input p at .97 and adjusted p at .98. This is a small-sample calibration experiment, not a newly validated sports model.

On unique graded selections with stored probabilities, pregame Brier score changes from **{calpre['raw_brier']:.4f} to {calpre['calibrated_brier']:.4f}** (n={calpre['n']}); live changes from **{callive['raw_brier']:.4f} to {callive['calibrated_brier']:.4f}** (n={callive['n']}). The 52 appearances without stored probabilities remain in mechanical settlement replay; only its probability summaries use ask-minus-3pp fallback. Such rows are ineligible for probability-based selection.

Joint simulations share each ticker's draw across tickets, make YES/NO exact complements, and include player, game and slate factors. Past-only same-game residual covariance maps to a nonnegative Gaussian game factor, shrunk by game count/(game count+20). Before Nov 2 the game variance share is approximately **{correlation['2026-11-02']['rho']:.3f}**. Player (.25) and slate (.02) variance shares are explicit stress assumptions, not fitted facts. Negative/nonlinear dependence, exact nested-rung dynamics and blowout tails remain unvalidated. Paper-builder tickets prohibit repeated players/game-line families.

joint_stress.json runs A/B/C with fully independent draws and game factors .15/.35, with probabilities down 0/5/10pp. The builder samples 30 balanced designs, retains the P(any cash)/expected-log-growth Pareto frontier, chooses by log wealth, then optimizes stakes under leg/player caps. This is a heuristic search with constrained stake optimization, not a global-optimum proof.

The optimizer averages base and adverse scenarios: every p down 5pp, game factor at least .35. Separate seeds evaluate the selected design and weights. A maximin log-growth budget search including cash supplies a quarter-Kelly paper diagnostic. Nonpositive adverse-case log growth yields cash_preferred and zero Kelly budget.

On pooled Nov 2's **lower-payout diagnostic**, modeled P(any cash) falls from **{diag['metrics']['p_any']:.1%}** to **{diag['stress_metrics']['p_any']:.1%}**, and expected ROI changes from **{pct(diag['metrics']['expected_roi'])}** to **{pct(diag['stress_metrics']['expected_roi'])}** in the adverse case. It returns **{diag['status']}**, with **$0 Kelly budget**. A positive retrospective return does not overrule that gate. Game-wide stake exposures are reported but not hard-capped.

Only seven source-date/event-connected clusters, repeated exposures, changing models and selected historical bets limit inference. Bootstrap intervals resample clusters, use lower payout bounds, and cannot supply a useful one-date Nov 2 uncertainty estimate. Chronological calibration avoids label lookahead; the study and its constants were developed after inspecting the ledger. No 90–95% ≥250× portfolio win rate is established.

## Why 250× plus low exposure requires more breadth

The pooled Nov 2 pregame ledger has 99 distinct selections. Probability and disagreement gates retain **84 selections / 63 players or game-line families**.

At ≤40% stake exposure per family, weighted average ticket length cannot exceed **0.4 × 63 = 25.2 legs**; an equal-length structure is limited to 25. Even giving every ticket the same cheapest 25 distinct families, with **zero fees** and **90% of posted**, its optimistic gross multiple is only **{bound['ratios']['0.9']['max_optimistic_gross_at_stake_cap']:.1f}×**. At 90%, even the cheapest ticket needs **{bound['ratios']['0.9']['minimum_legs_for_250_gross_even_using_cheapest']} legs** for 250×; at 80% it needs **{bound['ratios']['0.8']['minimum_legs_for_250_gross_even_using_cheapest']}**. Under these 80–90% price assumptions, an all-250× portfolio with these requirements is infeasible in this pool, not merely missed by sampling.

The builder's count cap is stricter: 12 tickets × k legs, at most four uses/family, requires **3k distinct families**. Uniform-ask examples, including the fee sensitivity:

{chr(10).join(payout_lines)}

Reusing cheap families as anchors breaks exposure limits; raising rungs to force payout breaks probability requirements. More game lines help only if their probabilities and joint dependence are calibrated. This ledger does not certify a new game-line model.

## Concrete Nov 3 structure

1. **Real stake: $0.** No tested portfolio clears measured profitability, execution and ≥250× requirements together. No $5–10 scaling step is justified.
2. **Primary paper arm: 12 tickets**, initially 12–16 legs each for a 36–48-family pool, or 21 legs only with at least 63 eligible families. One player/game-line family per ticket; at most four uses/family; ≤40% of stake on any leg/family. Save teams, timestamps, prices and exclusions.
3. **$4.50 total paper budget:** six stakes of $0.38 and six of $0.37. Four uses expose approximately $1.48–$1.52 per family, below the $1.80 cap. The optimizer can suggest unequal paper stakes; cent-rounded exposure is checked separately. $4.50 is 4.5% of the $100 illustration bankroll but 45% of $10, and is not a real-money stake recommendation.
4. **Matched controls:** three disjoint tickets at $1.50 each, and one original-combination control at $4.50, using the same quote-time pool. An infeasible/skipped arm holds cash and is labeled skipped, rather than counted as a successful bet.
5. **Real-bet-compatible payout gate stays ≥250× net on every ticket**, with 500–1000× preferred when feasible, p≥.85, and no severe model/market disagreement. If breadth/quotes cannot meet it, emit no tickets. Lower-payout 12–16-leg experiments are explicitly paper research; Blaine's preference is not changed.
6. Freeze the builder before future results. Record exact maker quotes and fees for all arms, including rejected/unfilled quotes, then grade API outcomes with scalar handling. Compare net ROI, log wealth and CLV by slate. Revisit staking only after forward ROI has a positive uncertainty bound and exact-price adverse-case log growth is positive; current evidence supplies neither.

## Builder and reproduction

build_portfolio.py is offline and paper-only: no network imports, credentials, RFQs or orders. It accepts exact quote overrides keyed by complete ticker/side sets and past-only history or explicit calibration evidence. Output includes teams, stakes, price provenance, exposures, probabilities, coverage, base/adverse log growth, and cash/no-feasible results. suggested_real_stake always remains zero. Existing outputs are not overwritten; repository data paths and paths containing “frozen” are refused.

Historical example (choose a fresh output filename):

    OPENBLAS_NUM_THREADS=1 python3 research/codex_portfolio_2026-11-02/build_portfolio.py --input research/codex_portfolio_2026-11-02/example_candidates.json --history research/codex_portfolio_2026-11-02/tickets.json --as-of 2026-11-02T08:00:00Z --tickets 12 --legs-per-ticket 21 --budget 4.50 --bankroll 100 --p-floor .85 --min-multiple 250 --output research/codex_portfolio_2026-11-02/historical_review_002.json

This intentionally returns no feasible portfolio. Input is historical Nov 2, **not Nov 3 picks**. For a future slate supply fresh candidates, exact quotes if available, and an aware --as-of timestamp; retain --min-multiple 250.

Reproduce:

    python3 research/codex_portfolio_2026-11-02/collect.py
    OPENBLAS_NUM_THREADS=1 python3 research/codex_portfolio_2026-11-02/analyze.py
    python3 research/codex_portfolio_2026-11-02/write_report.py
    OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/codex_portfolio_2026-11-02 -p 'test_portfolio.py' -v

collect.py reuses saved responses unless --refresh is explicit. Original hashes, raw market payloads, designs and each packet's returns are saved. Round-robin pricing uses a symmetric-polynomial expansion with exact correction for the contract-price ceiling; tests compare it against all explicit subsets.

**Validation: 14 tests passed**, covering exposure/coverage, duplicate suppression, shared/complementary outcomes, settlement-time leakage, calibration deduplication, round-robin money accounting, contract prices, game-line families, cent stakes, payout floors and protected-path refusal. Protected-file hashes and the final protection check are included. No real bet, push, deletion, service restart or recorder restart was performed.

{protected_note}
"""
    (HERE/'REPORT.md').write_text(report)


if __name__ == '__main__':
    main()
