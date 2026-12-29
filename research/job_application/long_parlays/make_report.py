import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); R = json.load(open(os.path.join(HERE, 'results.json')))
o = []; w = o.append
P1 = R['part1']
w('# Long Kalshi parlays (30+ legs): real numbers\n')
w('Built Dec 10 2026 (PT) by `analyze.py` from read-only Kalshi API pulls (`raw/`) and the box ledgers. Nothing was placed, cancelled, or edited.\n')
w('## Conventions\n')
for k, v in R['conventions'].items(): w(f'- **{k}**: {v}')
w('- Dates are placement dates in Pacific time.')
w(f"- Excluded: {len(R['excluded_not_in_ledger'])} API-only 30+ leg tickets that are not in any ledger (Feb 3 2026 33-leg ${R['excluded_not_in_ledger'][1]['stake_allin']:.2f}; Sep 2 2026 30-leg ${R['excluded_not_in_ledger'][0]['stake_allin']:.2f}; both lost).")
w(f"- Unsettled (excluded from win/loss, misses, and leg stats): {P1['all_30plus']['unsettled']} tickets, all placed Dec 10, ${P1['all_30plus']['unsettled_staked']:.2f} staked.\n")
w('## 1. Tickets\n')
w('| Legs | Tickets (orders) | Distinct combos | Dates | Staked, all tickets | Settled | Staked, settled | Returned | Net P/L, settled | Wins | Unsettled (staked / max payout) |')
w('|---|---|---|---|---|---|---|---|---|---|---|')
for b in ['30-39', '40-49', '50-59', '60+', 'all_30plus']:
    x = P1[b]
    w(f"| {b} | {x['tickets']} | {x['distinct_combos']} | {x['first_day']} to {x['last_day']} | ${x['staked_allin_all']:.2f} | {x['settled']} | ${x['staked_allin_settled']:.2f} | ${x['returned_settled']:.2f} | ${x['net_pl_settled']:.2f} | {x['wins']} | {x['unsettled']}" + (f" (${x['unsettled_staked']:.2f} / ${x.get('unsettled_max_payout', 0):,.2f})" if x['unsettled'] else '') + ' |')
w(f"\nStakes include Kalshi fees (${P1['all_30plus']['fees_all']:.2f} of the total). Cross-check: for {R['settlement_crosscheck']['n_combos_checked']} settled combos the API settlement record's cost and revenue match these numbers exactly; 1 combo (Sep 23) predates the API settlement window, so its $0 return comes from the market result.\n")
P2 = R['part2']
w('## 2. How close\n')
w(f"Settled tickets: {P2['n_settled_tickets']} ({P2['n_distinct_settled_combos']} distinct combos). Excluded unsettled: {P2['n_excluded_unsettled_tickets']}.")
w(f"Leg results unknown: {P2['unknown_leg_instances']} leg instances on {P2['tickets_with_unknown_legs']} tickets settled as `scalar` (void or partial), so they're not counted as hits or misses.\n")
w('| Missed legs | Tickets | Distinct combos |'); w('|---|---|---|')
for k in P2['miss_distribution_tickets']: w(f"| {k} | {P2['miss_distribution_tickets'][k]} | {P2['miss_distribution_distinct_combos'][k]} |")
w(f"\nAverage missed legs per ticket: **{P2['avg_miss_per_ticket']}** (median {P2['median_miss_per_ticket']}); per distinct combo: {P2['avg_miss_per_distinct_combo']}.\n")
w('| Bucket | Settled tickets | Avg legs | Avg misses |'); w('|---|---|---|---|')
for b, x in P2['by_bucket_avg_miss'].items(): w(f"| {b} | {x['n']} | {x['avg_legs']} | {x['avg_miss']} |")
w('\n### Per settled ticket\n')
w('| Day | Order | Legs | Missed | Unknown | Stake | Missed legs |'); w('|---|---|---|---|---|---|---|')
for t in P2['per_ticket']:
    w(f"| {t['day']} | {t['order_id'][:13]} | {t['n_legs']} | {t['n_miss']} | {t['n_unknown']} | ${t['stake']:.2f} | " + '; '.join(m.split(' [')[0].split('-', 1)[-1] + ' ' + ('NO on ' if '[no]' in m else '') + m.split('] ')[-1] if '] ' in m else m for m in t['missed_legs']).replace('|', '/') + ' |')
P3 = R['part3']
w('\n## 3. Expected vs actual misses\n')
a, m = P3['ask'], P3['model_p']
w(f"Price used: the leg's own side **ask** recorded when the ticket was built (the `side_ask` field in the ledger's leg_grades rows). Asks include the bid/ask spread, so vig is included and no de-vigging was done. This is not the RFQ combo fill price.")
w(f"- Ask coverage: {a['leg_instances_with_p']}/{a['leg_instances_known']} settled leg instances ({a['coverage']*100:.1f}%). Asks for tickets from Sep 23 to Oct 25 (except Oct 21) are **unknown**.")
w(f"- Model coverage (`model_p` recorded at placement): {m['leg_instances_with_p']}/{m['leg_instances_known']} ({m['coverage']*100:.1f}%). The model is **unknown** for every ticket before Nov 13, and for some legs after that.\n")
w('| Basis | Tickets fully covered | Expected misses/ticket | Actual misses/ticket | Covered leg instances: expected vs actual misses |'); w('|---|---|---|---|---|')
w(f"| Kalshi ask | {a['tickets_fully_covered']} | {a['full_tickets_expected_misses_per_ticket']} | {a['full_tickets_actual_misses_per_ticket']} | {a['covered_expected_misses']} vs {a['covered_actual_misses']} |")
w(f"| Model p | {m['tickets_fully_covered']} | {m['full_tickets_expected_misses_per_ticket']} | {m['full_tickets_actual_misses_per_ticket']} | {m['covered_expected_misses']} vs {m['covered_actual_misses']} |")
for key, lab in [('significance_ask', 'Market (ask)'), ('significance_model_p', 'Model'), ('significance_ask_on_model_covered_legs', 'Market (ask), only legs that also had a model p')]:
    s = P3[key]
    w(f"\n**{lab}.** Distinct legs: {s['distinct_legs']} across {s['games']} games. Expected misses {s['expected_misses']}, actual {s['actual_misses']} (z = {s['z']}). Exact Poisson-binomial two-sided p = {s['p_two_sided']}. Hit rate {s['hit_rate']*100:.2f}% vs mean p {s['mean_p']*100:.2f}%, a difference of {s['edge_pp']:+.2f} pp. 95% CI from a game-cluster bootstrap: [{s['edge_pp_95ci_game_cluster_bootstrap'][0]:+.2f}, {s['edge_pp_95ci_game_cluster_bootstrap'][1]:+.2f}] pp.")
    if 'ticket_instance' in s:
        ti = s['ticket_instance']
        w(f"Counting a leg every time it appears on a ticket ({ti['leg_instances']} instances): expected {ti['expected_misses']}, actual {ti['actual_misses']}. A shared-leg simulation gives a 95% range of {ti['sim_95_range']}, P(misses <= actual) = {ti['p_sim_fewer_or_equal']} and P(misses >= actual) = {ti['p_sim_more_or_equal']}.")
b = P3['legs_with_both_ask_and_model']
w(f"\nOn the {b['n']} leg instances that had both an ask and a model p, the hit rate was {b['hit_rate']*100:.2f}%, the average ask {b['avg_ask']*100:.2f}%, and the average model p {b['avg_model']*100:.2f}%. The model was above the ask on {b['share_model_above_ask']*100:.1f}% of them.")
w('\n**Method.** (a) Each distinct leg (market + side) is counted once, with its average recorded ask. The exact Poisson-binomial distribution of the total miss count gives the p-value. (b) To keep within-game correlation, whole games are resampled with replacement (4,000 draws) to get the CI on hit rate minus average price. (c) To handle legs shared across tickets, each distinct leg is drawn once per simulation (20,000 runs) and that one outcome is applied to every ticket that holds it. All three tests treat the recorded price as the true probability (the null hypothesis).\n')
P4 = R['part4']
def row(lab, x):
    i, d = x['instances'], x['distinct']
    f = lambda v: v if isinstance(v, str) else f'{v*100:.1f}%'
    return f"| {lab} | {i['n']} | {f(i['hit_rate'])} | {i['n_ask']} | {f(i['hit_rate_on_ask_legs'])} vs {f(i['avg_ask'])} | {i['n_model']} | {f(i['hit_rate_on_model_legs'])} vs {f(i['avg_model'])} | {d['n']} | {f(d['hit_rate'])} | {f(d['hit_rate_on_ask_legs'])} vs {f(d['avg_ask'])} |"
w('## 4. Leg accuracy on 30+ leg tickets\n')
w('Columns: leg instances (n), hit rate on all of them, priced legs (n), hit rate vs average ask on priced legs, model legs (n), hit rate vs average model p on model legs, then the same for distinct legs (each counted once per group).\n')
hdr = '| Group | Inst n | Hit | Ask n | Hit vs ask | Model n | Hit vs model | Distinct n | Distinct hit | Distinct hit vs ask |\n|---|---|---|---|---|---|---|---|---|---|'
w(hdr); w(row('All settled', P4['overall']))
w('\n### By day\n'); w(hdr)
for d, x in P4['by_day'].items(): w(row(d, x))
w('\nPer-day significance at ask (distinct legs; edge in pp with 95% game-cluster CI):\n')
for d, s in P4['by_day_significance_ask'].items():
    w(f"- {d}: " + (s if isinstance(s, str) else f"{s['hit_rate']*100:.1f}% vs {s['mean_p']*100:.1f}%, {s['edge_pp']:+.2f} pp [{s['edge_pp_95ci_game_cluster_bootstrap'][0]:+.1f}, {s['edge_pp_95ci_game_cluster_bootstrap'][1]:+.1f}], p two-sided {s['p_two_sided']}"))
d8 = P4['dec8_check']; nm = d8['no_model_legs']['distinct']
w(f"\n**Dec 8 check.** The 93.4% vs 91.3% figure comes from research/loss_autopsy/autopsies/autopsy_2026-12-09.md, line 14. It covers only the legs that had **no model p** (n 122, distinct, the whole slate). On Dec 8 30+ leg tickets those legs hit {nm['hit_rate']*100:.1f}% vs an average ask of {nm['avg_ask']*100:.1f}% (n {nm['n']} distinct), which reproduces the figure. On all Dec 8 30+ legs, distinct legs hit {d8['all_legs']['distinct']['hit_rate']*100:.1f}% vs an average ask of {d8['all_legs']['distinct']['avg_ask']*100:.1f}%. On legs that did have a model p, they hit {d8['with_model_legs']['distinct']['hit_rate']*100:.1f}% vs an ask of {d8['with_model_legs']['distinct']['avg_ask']*100:.1f}% and a model of {d8['with_model_legs']['distinct']['avg_model']*100:.1f}%. So 93.4% vs 91.3% is a favorable subset, not Dec 8 as a whole, and not typical.\n")
w('### By sport\n'); w(hdr)
for sp, x in P4['by_sport'].items(): w(row(sp, x))
w('')
for sp, s in P4['by_sport_significance_ask'].items():
    w(f"- {sp}: " + (s if isinstance(s, str) else f"{s['hit_rate']*100:.1f}% vs ask {s['mean_p']*100:.1f}%, {s['edge_pp']:+.2f} pp [{s['edge_pp_95ci_game_cluster_bootstrap'][0]:+.1f}, {s['edge_pp_95ci_game_cluster_bootstrap'][1]:+.1f}], p two-sided {s['p_two_sided']}"))
P5 = R['part5']
w('\n## 5. Near misses\n')
w(f"Tickets that missed by exactly 1 leg: **{P5['n_tickets_missed_by_1']}** ({P5['n_distinct_combos_missed_by_1']} distinct combos). None of them had an unknown leg. Combined, they would have paid **${P5['would_have_paid_total']:,.2f}** (contracts x $1).\n")
w('| Day | Order | Legs | Stake | Would have paid | Missed leg |'); w('|---|---|---|---|---|---|')
for x in P5['detail']: w(f"| {x['day']} | {x['order_id'][:8]} | {x['n_legs']} | ${x['stake']:.2f} | ${x['would_have_paid']:,.2f} | {'; '.join(x['missed'])} |")
w(f"\nMissed by exactly 2 legs: {P5['missed_by_2']['n']} tickets, would have paid ${P5['missed_by_2']['would_have_paid_total']:,.2f}.")
sg = P5['same_game']
w(f"\nSame-game misses: of {sg['total_missed_leg_instances']} missed legs on settled tickets, **{sg['missed_instances_in_games_with_2plus_misses_on_same_ticket']} ({sg['share']*100:.1f}%)** were in a game that had 2 or more misses on the same ticket. {sg['tickets_with_any_multi_miss_game']} of {P2['n_settled_tickets']} tickets had at least one such game. On distinct combos it was {P5['same_game_distinct_combos']['in_multi_miss_games']}/{P5['same_game_distinct_combos']['missed']} ({P5['same_game_distinct_combos']['share']*100:.1f}%). A game is defined by the date and teams code in the leg's Kalshi event ticker.\n")
w('## 6. One-line summary\n')
s = P3['significance_ask']
w(f"On {s['distinct_legs']} distinct priced legs, the long-parlay legs **matched the market**. They hit {s['hit_rate']*100:.1f}% against an average ask of {s['mean_p']*100:.1f}% ({s['edge_pp']:+.1f} pp, 95% CI [{s['edge_pp_95ci_game_cluster_bootstrap'][0]:+.1f}, {s['edge_pp_95ci_game_cluster_bootstrap'][1]:+.1f}], p = {s['p_two_sided']}), with no evidence of an edge. All {P1['all_30plus']['settled']} settled tickets lost, for net ${P1['all_30plus']['net_pl_settled']:.2f}.\n")
w('## Sources\n- Kalshi API (read-only GET): /portfolio/fills, /portfolio/settlements, /historical/fills, /markets/{combo}, /markets/{leg} -> raw/*.json\n- Ledger: /workspace/master-betting/data/real_kalshi_combos.jsonl (membership; leg_grades rows give side_ask and model_p; leg outcomes agree with the API ' + f"{R['leg_result_crosscheck_vs_ledger_grades']['agree']}/{R['leg_result_crosscheck_vs_ledger_grades']['agree']+R['leg_result_crosscheck_vs_ledger_grades']['disagree']})" + '\n- Ledger: /workspace/master-betting/data/real_bets/ (membership)\n- Reproduce: `python3 pull_api.py && python3 pull_markets.py && python3 pull_legs.py && python3 analyze.py && python3 make_report.py`\n- Outputs: results.json, tickets.csv, legs.csv, REPORT.md')
open(os.path.join(HERE, 'REPORT.md'), 'w').write('\n'.join(o) + '\n')
print('ok')
