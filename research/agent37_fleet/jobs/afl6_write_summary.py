#!/usr/bin/env python3
import json, csv
ROOT = '/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps'
def L(s): return json.load(open(f'{ROOT}/shards/{s:03d}/result.json'))
led = [json.loads(l) for l in open(ROOT + '/multiple_testing_ledger.jsonl')]
elig = [r for r in led if r['eligible_family'] and r['p_conservative'] is not None]
def pos3(r):
    ts = [t for t in (r['t_game'], r['t_date']) if t is not None]
    return len(ts) > 0 and all(t >= 3 for t in ts)
def neg3(r):
    ts = [t for t in (r['t_game'], r['t_date']) if t is not None]
    return len(ts) > 0 and all(t <= -3 for t in ts)
ledger_summary = {'ledger_rows': len(led), 'eligible_hypotheses': len(elig),
    'eligible_positive_direction_t_ge_3': sum(pos3(r) for r in elig),
    'eligible_negative_direction_t_le_minus_3': sum(neg3(r) for r in elig),
    'positive_direction_bh_pass': sum(1 for r in elig if pos3(r) and r['bh_q'] is not None and r['bh_q'] <= 0.05),
    'positive_direction_bonf_pass': sum(1 for r in elig if pos3(r) and r['bonf_p'] is not None and r['bonf_p'] <= 0.05),
    'promoted': sum(r['promoted'] for r in led)}
near = sorted([r for r in elig if pos3(r)], key=lambda r: r['p_conservative'])
cands = {'promotion_bar': 'max_date <= 2026-12-26; >= 30 games and >= 5 dates; game- and date-clustered t >= 3 in the positive direction; BH q <= 0.05 and Bonferroni <= 0.05 across eligible hypotheses; not degenerate; not NCAAB shadow; strategy level net-of-cost result > 0; not driven by a single payout (top payout share <= 0.5 and EV excluding top payout > 0)',
         'promoted': [r for r in led if r['promoted']],
         'positive_direction_t_ge_3_not_promoted': near,
         'ledger_summary': ledger_summary}
json.dump(cands, open(ROOT + '/candidates.json', 'w'), indent=1, default=str)

r0 = L(0); T4 = {}
for s in range(26, 36): T4.update(L(s)['strategies'])
cells = []
for s in range(8, 17): cells += L(s)['cells']
def g(x, n=3):
    if x is None: return 'NA'
    if isinstance(x, float): return f'{x:.{n}f}'
    return str(x)
batch = json.load(open(ROOT + '/batch_main/summary.json'))
cost = sum(j.get('estimated_cost_usd', 0) for j in batch['jobs'])
meta = json.load(open('/workspace/master-betting/research/agent37_fleet/jobs/afl6_inputs/inputs_meta.json'))
summary = {'batch_id': batch['batch_id'], 'shards_ok': sum(1 for s in range(36) if L(s)['status'] == 'ok'), 'shards': 36,
           'parallel': 36, 'sandbox': '2 vCPU / 4 GB', 'wall_seconds': batch['runtime_seconds'], 'estimated_cost_usd': cost,
           'cleanup_errors': batch['cleanup_errors'], 'balance_usd_after': 55.624636,
           'inputs_meta': meta, 'rfq_haircut': L(0)['rfq_haircut'], 'ledger': ledger_summary,
           'track1_player_caps': r0['modes'], 'track1_paired': r0['paired_vs_uncapped'], 'track1_walk_forward': r0['walk_forward_selection'],
           'track1_reuse': {L(s)['track']: L(s)['caps'] for s in (1, 2, 3, 4, 5)}, 'track1_reuse_walk_forward': L(6).get('oos'),
           'track1_concentration': L(1)['concentration'], 'track2_cells': cells, 'track2_actual': L(17),
           'track3_legs': {L(s)['track']: L(s) for s in (18, 19, 20, 21, 22, 23, 25)}, 'track3_tickets': L(24), 'track4': T4}
json.dump(summary, open(ROOT + '/summary.json', 'w'), indent=1, default=str)

md = []
A = md.append
A('# AFL-6 — Ticket structure, exposure caps, pregame gate, and RFQ-aware multi-leg economics')
A('')
A('Research/paper only. No live-model or parlay-builder edits, no git push, no real bets, no protected DBs opened.')
A('')
A('## Verdict')
A('')
A(f"**0 candidates promoted.** Ledger: {ledger_summary['ledger_rows']} rows, {ledger_summary['eligible_hypotheses']} eligible hypotheses. {ledger_summary['eligible_positive_direction_t_ge_3']} eligible hypotheses reach t >= 3 in the positive direction on both clusters and pass BH, but **none pass Bonferroni** ({ledger_summary['positive_direction_bonf_pass']} Bonferroni passes). Every one of those is an *improvement versus a losing baseline*; none has a significantly positive net result of its own.")
A('')
A('**Is there any leg count K and correlation-cap combination with positive net EV after the real RFQ fill haircut? No robust one.** 22 of 1,620 grid cells are positive after the haircut, and they collapse to 5 distinct ticket sets (the other cap settings produced identical tickets). All are K = 12 or 16 with max 1 leg per game, on 11–22 dates, with |t| < 1.5. The best, K16 highest-ask, max 1 per game, excluding NCAAB, is +13.3% (63 tickets, 11 dates, t_date 0.67); the pregame K16 version is +9.0% (104 tickets, 17 dates, t_date 0.42) and turns −1.9% without its top payout. Every K from 2 to 10 is negative after the haircut in every pool and policy (best cell per K between −9.8% and −16.8%).')
A('')
A('## Batch telemetry')
A('')
A('| Batch ID | Shards | Parallel | Sandbox | Wall | Est. cost | Deleted | cleanup_errors |')
A('|---|---|---|---|---|---|---|---|')
A(f"| `{batch['batch_id']}` | 36/36 ok | 36 | 2 vCPU / 4 GB (144 GB) | {batch['runtime_seconds']:.1f} s | ${cost:.5f} | 36/36 | `{batch['cleanup_errors']}` |")
A('')
A('Agent37 balance after the batch (Dec 27 ~00:40 PT): **$55.624636**. Four sandboxes from other fleet batches were running at that check and were not touched. No AFL-6 sandbox remains.')
A('')
A('## Data and cutoff')
A('')
A(f"- Source: already-staged safe AFL-5 research exports (`jobs/afl5_inputs/`), copied to `jobs/afl6_inputs/` (424 KB): ticket legs {meta['ticket_legs_rows']} rows / {meta['tickets']} tickets, {meta['ticket_legs_min_date']} → {meta['ticket_legs_max_date']}; RFQ rows {meta['rfq_rows']}, max slate {meta['rfq_max_date']}.")
A('- Staging dropped 0 rows dated >= 2026-12-27 and 4 non-core leg rows. Every shard asserted max game_date <= 2026-12-26 and reported 0 rows dated >= 2026-12-27. Final holdout (Dec 28 2026 – Feb 25 2027): 0 rows.')
A('- Zero gid overlap: 0 of 1,269 (sport, game) pairs span more than one game_date. Walk-forward selections use only dates before the scored date.')
A('- Core 6 only. NCAAB is shadow-only and excluded from promotion.')
A('- Pricing: reconstructed and counterfactual tickets are priced at the product of leg asks (independence posted price) times the empirical RFQ fill ratio for the posted-multiplier band. `filled_allin_mult` is treated as all-in; extra-fee sensitivities are reported alongside.')
hc = L(0)['rfq_haircut']
A('- RFQ haircut (filled/posted, n ' + str(hc['n']) + '): ' + ', '.join(f"{k} {v:.3f}" for k, v in hc['median_ratio_by_band'].items()) + f". Overall median {hc['overall_median_ratio']:.3f}.")
A('- Caveat: short tickets at 1.1–7x fall in the <50x band, but that band has only 6 RFQ rows at <= 10x (median ratio ~0.90–1.01) and is dominated by 20–50x rows. Applying 0.859 to 2–5 leg rollover tickets may overstate the haircut; the sample is too small to re-estimate it.')
A('- Leg universe: distinct legs that appeared on real Kalshi combo tickets (selected legs, not the full Kalshi board).')
A('')
A('## Track 1 — Same-player caps and cross-ticket leg-reuse caps')
A('')
A('| Real tickets, counterfactual | tickets | mean legs | win | indep implied | EV posted | EV after RFQ | EV excl. top payout | top payout share | wins |')
A('|---|---|---|---|---|---|---|---|---|---|')
for mname, s in r0['modes'].items():
    A(f"| {mname} | {s['tickets']} | {g(s['mean_legs'],1)} | {g(s['win_rate'])} | {g(s['indep_implied'])} | {g(s['ev_posted'])} | {g(s['ev_after_rfq'])} | {g(s.get('ev_after_rfq_ex_top_payout'))} | {g(s.get('top_payout_share'),2)} | {s['wins']} |")
A('')
A('- `max1_first` shows +3.6% EV after RFQ, but one 368x payout (Nov 29) is 80% of its total payout; without it EV is −78.9%. t_date 0.04. Not an edge.')
A('- Paired vs uncapped (EV after RFQ): max1_first +0.877 (t_date 1.06), max1_highest_ask +0.438 (t_date 1.26), max1_lowest_ask +0.022 (t_date 0.42). Win-rate deltas +0.7, +1.1, +0.2 pts, all t < 2.3.')
wf = r0['walk_forward_selection']
A(f"- Walk-forward selection among the four player-cap modes (from the 9th slate on): chose max1_first {wf['choice_counts'].get('max1_first',0)} dates and max1_highest_ask {wf['choice_counts'].get('max1_highest_ask',0)} dates. OOS EV after RFQ {g(wf['oos'].get('ev_after_rfq'))} vs uncapped {g(wf['oos_uncapped'].get('ev_after_rfq'))}; OOS excluding top payout {g(wf['oos'].get('ev_after_rfq_ex_top_payout'))}.")
A(f"- On the {r0['tickets_with_same_player_repeat']} tickets that actually had a same-player repeat, max1_first EV after RFQ is +2.31 but −0.51 excluding the top payout; max1_highest_ask +0.81 but −0.29 excluding the top payout.")
A('- Dec 26: all four player-cap modes identical (40 tickets, win 2.5%, EV after RFQ −0.872). Dec 1–26: uncapped −0.949, max1_first −0.855, max1_highest_ask −0.868.')
A('')
A('| Cross-ticket reuse cap | tickets kept | win | EV after RFQ | slate Sharpe | slate CVaR10 |')
A('|---|---|---|---|---|---|')
for s, lab in [(1, 'drop ticket, combo order'), (2, 'drop ticket, highest mean ask first'), (3, 'drop legs, combo order'), (5, 'player cap then drop ticket')]:
    for cap, v in L(s)['caps'].items():
        A(f"| {lab} / {'uncapped' if cap=='999' else 'max '+cap} | {v['tickets']} | {g(v['win_rate'])} | {g(v['ev_after_rfq'])} | {g(v['slate_roi_sharpe'],2)} | {g(v['slate_roi_cvar10'])} |")
A('')
c = L(1)['concentration']
A(f"- Reuse concentration: {c['bust_leg_slate']} distinct bust leg-slates produced {c['bust_occurrences']} bust occurrences ({c['bust_occurrences_per_distinct_bust']:.2f} per bust). Legs reused on >= 3 tickets caused {c['share_bust_occurrences_from_legs_reused_ge3']*100:.1f}% of bust occurrences. Dec 26 (all asks, all sports): {c['dec26']['distinct_bust_legs']} distinct bust legs, {c['dec26']['bust_occurrences']} occurrences. Top reused bust legs: LAC Brandon Ingram AST-PROT yes Dec 26 (16 tickets, ask 0.90) and REB-PROT yes (13 tickets, ask 0.95).")
A('- Dropping whole tickets that reuse a leg makes results worse or unchanged (−0.92 to −0.94 vs −0.84 uncapped). Removing reused legs (leg-drop, max 1) lifts win rate 2.7% → 15.9% and EV after RFQ −0.84 → −0.43, still far from zero. Walk-forward reuse-cap selection picked uncapped on all 34 OOS dates.')
A('')
A('## Track 2 — RFQ-aware leg count × anti-correlation grid')
A('')
A('1,620 cells: K in {2,3,4,5,6,8,10,12,16} × max_per_game {1,2,unlimited} × max_per_player {1,unlimited} × max_per_team {1,2,unlimited} × pools {all, hp80, hp90, pregame hp80, ex-NCAAB hp80} × policies {random, highest ask}. 300-draw within-band bootstrap of the RFQ curve.')
A('')
A('| K | hp80 random uncapped: win / EV posted / EV after RFQ | break-even fill ratio | per-leg edge needed | hp80 random max1 game+player EV after RFQ | hp80 highest-ask uncapped EV after RFQ | hp80 highest-ask max1 game+player EV after RFQ |')
A('|---|---|---|---|---|---|---|')
def cell(K, pool, pol, mg, mp, mt):
    return [c for c in cells if c['K']==K and c['pool']==pool and c['policy']==pol and c['max_per_game']==mg and c['max_per_player']==mp and c['max_per_team']==mt][0]
for K in [2,3,4,5,6,8,10,12,16]:
    u = cell(K,'hp80','random',99,99,99); c1 = cell(K,'hp80','random',1,1,99); h = cell(K,'hp80','highest_ask',99,99,99); h1 = cell(K,'hp80','highest_ask',1,1,99)
    A(f"| {K} | {g(u['win_rate'])} / {g(u['ev_posted'])} / {g(u['ev_after_rfq'])} | {g(u['breakeven_flat_fill_ratio'])} | {g(u['leg_edge_threshold_after_rfq'],4)} | {g(c1['ev_after_rfq'])} | {g(h['ev_after_rfq'])} | {g(h1['ev_after_rfq'])} |")
A('')
A('Positive-after-haircut cells (distinct ticket sets):')
A('')
A('| cell | tickets | dates | win | indep | EV posted | EV after RFQ | excl. top payout | bootstrap 5–95% | t_date | t_game |')
A('|---|---|---|---|---|---|---|---|---|---|---|')
seen=set()
for c in sorted([c for c in cells if c['ev_after_rfq']>0], key=lambda c:-c['ev_after_rfq']):
    sig=(c['K'],c['pool'],c['policy'],c['tickets'],round(c['ev_after_rfq'],6))
    if sig in seen: continue
    seen.add(sig)
    A(f"| K{c['K']} {c['pool']} {c['policy']} g{c['max_per_game']} p{c['max_per_player']} t{c['max_per_team']} | {c['tickets']} | {c['dates']} | {g(c['win_rate'])} | {g(c['indep_implied'])} | {g(c['ev_posted'])} | {g(c['ev_after_rfq'])} | {g(c.get('ev_after_rfq_ex_top_payout'))} | {g(c['boot_ev_rfq_p05'])} to {g(c['boot_ev_rfq_p95'])} | {g(c['ev_rfq_t_date'],2)} | {g(c['ev_rfq_t_game'],2)} |")
A('')
A('- Short tickets: at K=2 (hp80 random) the posted-price EV is about −3% and the RFQ haircut (0.859) takes it to about −17%. Break-even needs a fill ratio of ~1.03, i.e. no haircut at all, or roughly +7 pts of per-leg probability edge. For highest-ask K=2 the fill payout after haircut is below 1 even if both legs hit on many tickets, so no per-leg edge can break even.')
A('- Caps help mainly at long K: max 1 per game moves K16 hp80 random from −36.0% to −12.1%, and K16 highest-ask from −20.7% to −4.4%. At K 2–8 caps change EV after RFQ by only a few points.')
r17 = L(17)
A(f"- Actual receipts: {r17['receipts']['tickets']} tickets, stake ${r17['receipts']['stake']:.2f}, pnl ${r17['receipts']['pnl']:.2f}, ROI {r17['receipts']['roi']*100:.1f}%.")
for k, s in r17['actual_tickets_capped'].items():
    A(f"- Actual tickets with caps {k}: {s['tickets']} tickets, mean legs {s['mean_legs']:.1f}, win {s['win_rate']:.3f}, EV after RFQ {s['ev_after_rfq']:.3f} (excl. top payout {s.get('ev_after_rfq_ex_top_payout', float('nan')):.3f}).")
    break
A('')
A('## Track 3 — Pregame-only gate and weak-slice exclusions (distinct legs, ask >= 0.80)')
A('')
r18 = L(18)
ig = r18['in_game_flag']
A(f"- In-game placed legs: n {ig['in_game']['n']}, bust {ig['in_game']['bust_rate']*100:.1f}%, hit − ask {ig['in_game']['hit_minus_ask']*100:.2f} pts, t_game {ig['in_game']['gap_t_game']:.2f}, t_date {ig['in_game']['gap_t_date']:.2f}, net ROI {ig['in_game']['roi_net']*100:.2f}%. Not in-game: n {ig['not_in_game']['n']}, gap {ig['not_in_game']['hit_minus_ask']*100:.2f} pts, net ROI {ig['not_in_game']['roi_net']*100:.2f}%.")
A('')
A('| scope | rule | kept n | bust | kept net ROI | kept ROI t_game / t_date | kept − all ROI | delta t_game / t_date | BH q | Bonf p |')
A('|---|---|---|---|---|---|---|---|---|---|')
led_idx = {(r['shard'], r['hypothesis']): r for r in led}
for s, scope in [(18,'ALL'),(19,'NBA'),(20,'NFL'),(21,'NHL'),(22,'NCAAB shadow'),(25,'ALL known timing')]:
    rr = L(s)
    for rn, e in rr['rules'].items():
        if rn in ('excl_ask_lt_0.85','pregame_gate+excl_ask_0.80_0.85') or e.get('n',0)==0: continue
        lr = led_idx.get((s, f"{L(s)['track'].replace('T3_legs_','').replace('_shadow','')} | {rn} | kept minus all net ROI"))
        A(f"| {scope} | {rn} | {e['n']} | {g(e['bust_rate'])} | {g(e['roi_net'],4)} | {g(e['roi_t_game'],2)} / {g(e['roi_t_date'],2)} | {g(e.get('delta_roi_kept_minus_all'),4)} | {g(e.get('droi_t_game'),2)} / {g(e.get('droi_t_date'),2)} | {g(lr['bh_q'],4) if lr else ''} | {g(lr['bonf_p'],3) if lr else ''} |")
A('')
A('- Note: within the ask >= 0.80 universe, `excl_ask_lt_0.85` is the same rule as `excl_ask_0.80_0.85` (duplicates removed from the ledger).')
A('- Best leg rule: pregame gate + exclude ask < 0.85 + exclude NBA PROT yes + exclude NBA PTS yes. ALL: kept ROI +0.15% (t 0.28 / 0.41), improvement +1.66 pts (t_game 4.16, t_date 3.89, BH q 0.0007, Bonferroni 0.46). NBA: kept ROI +0.66% (t 1.02 / 1.72), improvement +1.91 pts (t 3.66 / 3.59, Bonferroni 1.0). The improvement is real-looking but the kept legs are only about break-even, and it fails Bonferroni.')
A('- NHL: pregame gate lifts kept ROI to +1.2% (t < 1). NCAAB shadow: pregame gate hurts (−0.65 pts).')
A('')
r24 = L(24)
A('Ticket level (real tickets, counterfactual leg removal):')
A('')
A('| rule | tickets | mean legs | win | EV posted | EV after RFQ | excl. top payout | paired EV delta vs baseline | t_game / t_date |')
A('|---|---|---|---|---|---|---|---|---|')
for rn, v in r24['rules'].items():
    p = r24['paired_vs_baseline'].get(rn, {}).get('ev_after_rfq', {})
    A(f"| {rn} | {v.get('tickets')} | {g(v.get('mean_legs'),1)} | {g(v.get('win_rate'))} | {g(v.get('ev_posted'))} | {g(v.get('ev_after_rfq'))} | {g(v.get('ev_after_rfq_ex_top_payout'))} | {g(p.get('delta')) if p else ''} | {g(p.get('t_game'),2) if p else ''} / {g(p.get('t_date'),2) if p else ''} |")
A('')
A('- Removing in-game legs changed 23 tickets but every one of them still lost on other legs, so ticket EV did not change (degenerate paired delta of exactly 0).')
A('- Closest ticket-level result: drop in-game legs + drop legs with ask < 0.88 → EV after RFQ −0.9% (300 tickets, EV posted +22.2%), but −19.6% excluding the top payout; paired improvement t 3.04 / 3.21, Bonferroni fails. These counterfactuals shorten tickets, so part of the gain is simply fewer legs.')
A('')
A('## Track 4 — $1 daily rollover vs multi-ticket allocation')
A('')
A('Pregame legs only. Multi-leg tickets priced after the RFQ haircut; single leg pays 1/(ask + 0.07·ask·(1−ask)). Compound = start $1 and reinvest the full bankroll each slate; flat = $1 per slate, no compounding.')
A('')
A('| strategy | slates | hit rate | EV per $1 after costs | EV per $1 posted | compound ending bankroll | flat $1/slate total pnl | t_date |')
A('|---|---|---|---|---|---|---|---|')
for n in sorted(T4):
    v = T4[n]
    if v.get('days',0)==0: continue
    A(f"| {n} | {v['days']} | {g(v['hit_rate'])} | {g(v['ev_per_dollar'])} | {g(v.get('ev_per_dollar_posted'))} | {v['compound_ending_bankroll_from_1']:.4g} | {g(v['flat_1usd_daily_total_pnl'],2)} | {g(v['ev_t_date'],2)} |")
A('')
A('- Every strategy loses money per dollar. The least-bad is the single-leg highest-ask bet: −4.9% after taker fee (43 slates, hit 90.7%, t_date −1.02). Best multi-leg rollover: 3-leg highest-ask, −7.4% after RFQ (+7.7% at posted prices). Lottery allocations (6–16 legs) run −15.5% to −21.1%. The actual tickets, split equally per slate, run −79.5%.')
A('- Compounding drives every rollover to ~0 because at least one slate loses the whole bankroll (single-leg highest ask lost on 4 of 43 slates). Random-ticket strategies show tiny nonzero compounded values only because their daily return is an average over random tickets.')
A('')
A('## Nearest misses (positive direction, t >= 3 on both clusters, not promoted)')
A('')
A('| hypothesis | effect | level | t_game | t_date | BH q | Bonf p | why not promoted |')
A('|---|---|---|---|---|---|---|---|')
for r in near:
    why = []
    if r['bonf_p'] is None or r['bonf_p'] > 0.05: why.append('Bonferroni')
    if not r['positive_level']: why.append('level not positive')
    if r['family'].endswith('delta_roi') or 'paired' in r['family']: why.append('improvement vs losing baseline')
    A(f"| {r['hypothesis']} | {g(r['effect'],4)} | {g(r['level_effect'],4)} | {g(r['t_game'],2)} | {g(r['t_date'],2)} | {g(r['bh_q'],4)} | {g(r['bonf_p'],3)} | {', '.join(why)} |")
A('')
A('## Recommendation for AFL-7')
A('')
A('1. **Short-ticket RFQ fill curve.** The <50x band ratio (0.859) is estimated mostly from 20–50x tickets; only ~6 RFQ rows are at <= 10x. Before rejecting 2–5 leg rollover structures, estimate the fill ratio for low multipliers from safe RFQ/receipt exports (and fee treatment of combo fills), with bootstrap bands. At posted prices the 3-leg highest-ask rollover is +7.7%, so the conclusion for short tickets depends on the true short-ticket haircut.')
A('2. **Pre-register and stress the two near-breakeven structures** without re-sweeping: (a) K12/K16 highest-ask, max 1 per game, pregame, and (b) real tickets with in-game legs and ask < 0.88 removed. Test date stability (first vs second half), leave-one-date-out, payout concentration, and dependence on the haircut band. Both are currently |t| < 1 or fragile to the top payout.')
A('3. **Leg-level exclusion combo as a paper watch only**: pregame + ask >= 0.85 + no NBA PROT yes + no NBA PTS yes improves ROI by ~1.7–1.9 pts with t ~3.6–4.2 but leaves kept legs at about break-even and fails Bonferroni. Carry it forward as a logged candidate, no live change.')
A('')
A('## Files')
A('')
for f in ['summary.md','summary.json','candidates.json','multiple_testing_ledger.csv','multiple_testing_ledger.jsonl']:
    A(f'- `{ROOT}/{f}`')
A(f'- Shards: `{ROOT}/shards/000`..`035/result.json`; batch: `{ROOT}/batch_main/`')
A('- Scripts: `jobs/afl6_worker.py`, `jobs/afl6_aggregate.py`, `jobs/afl6_write_summary.py`, manifest `jobs/afl6_manifest.json`, inputs `jobs/afl6_inputs/`')
open(ROOT + '/summary.md', 'w').write('\n'.join(md) + '\n')
print('written', len(md))
