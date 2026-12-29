#!/usr/bin/env python3
"""Strategy Lab Exp 18 (IDEA-2026-11-29-40): Kalshi Liquidity Incentive Program (LIP) vs our series. PAPER/DOCS ONLY.
No orders, no resting bids, no authenticated calls. Inputs:
  exp18_cache/incentive_programs_by_series.json      (exp18_lip_series.py: public GET /incentive_programs?series_ticker=S&status=all)
  exp18_cache/incentive_programs_active_upcoming.json (exp18_lip_active.py: public GET status=active / upcoming)
  paper-trial days/2026-11-28/supp_ladder_capture.json.gz (top-of-book sizes at the 11 AM PT capture)
  exp12_idea33_results.json (maker P&L and adverse selection)
  data/real_kalshi_combos.jsonl (latest real balance_after), rolling_50_100/bankroll.json (paper bankroll)
Units: period_reward is in centi-cents (/10,000 = $), per the Kalshi IncentiveProgram schema."""
import json, gzip, os, statistics as st, datetime as dt, collections
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL))
CD = os.path.join(SL, 'exp18_cache')
P = lambda x: dt.datetime.fromisoformat(x.replace('Z', '+00:00'))
BS = json.load(open(os.path.join(CD, 'incentive_programs_by_series.json')))
AU = json.load(open(os.path.join(CD, 'incentive_programs_active_upcoming.json')))
OUR = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNHLPTS', 'KXNHLGOAL', 'KXNFLRECYDS', 'KXNFLREC', 'KXNFLRSHYDS', 'KXNFLPASSYDS', 'KXNFLTD',
       'KXNBASPREAD', 'KXNBATOTAL', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNFLSPREAD', 'KXNFLTOTAL', 'KXMVECROSSCATEGORY']
res = dict(paper_only=True, no_orders=True, no_auth=True, exp='Exp 18', idea='IDEA-2026-11-29-40',
           fetched_by_series_at=BS['fetched_at'], fetched_active_upcoming_at=AU['fetched_at'], our_series=OUR, by_series={})
act_series = collections.Counter(p['series_ticker'] for p in AU['active']); up_series = collections.Counter(p['series_ticker'] for p in AU['upcoming'])
for s in OUR + [k for k in BS['by_series'] if k not in OUR]:
    progs = BS['by_series'].get(s, [])
    r = dict(n_programs_all_time=len(progs), n_active_now=act_series.get(s, 0), n_upcoming=up_series.get(s, 0))
    if progs:
        r.update(first_start=min(p['start_date'] for p in progs), last_end=max(p['end_date'] for p in progs),
                 types=dict(collections.Counter(p['incentive_type'] for p in progs)),
                 any_overlap_nov6_27=any(P(p['start_date']) < P('2026-11-28T08:00:00Z') and P(p['end_date']) > P('2026-11-06T08:00:00Z') for p in progs),
                 reward_usd_range=[min(p['period_reward'] for p in progs) / 1e4, max(p['period_reward'] for p in progs) / 1e4],
                 target_sizes=sorted({p.get('target_size_fp') for p in progs if p.get('target_size_fp')}))
    res['by_series'][s] = r
res['eligible_now_in_our_series'] = sorted(s for s in OUR if act_series.get(s, 0) or up_series.get(s, 0))
liq = [p for p in AU['active'] if p['incentive_type'] == 'liquidity']
def hrs(p): return (P(p['end_date']) - P(p['start_date'])).total_seconds() / 3600
rew = sorted(p['period_reward'] / 1e4 for p in liq); per_day = sorted(p['period_reward'] / 1e4 / max(hrs(p) / 24, 1 / 24) for p in liq)
res['all_active_liquidity_programs'] = dict(n=len(liq), n_series=len({p['series_ticker'] for p in liq}), target_size_values=sorted({p['target_size_fp'] for p in liq}),
                                            period_reward_usd=dict(min=rew[0], median=rew[len(rew) // 2], max=rew[-1]),
                                            reward_per_day_usd=dict(min=round(per_day[0], 2), median=round(per_day[len(per_day) // 2], 2), max=round(per_day[-1], 2)),
                                            sports_like_series={s: n for s, n in act_series.items() if any(k in s for k in ('NBA', 'NHL', 'NFL', 'NCAA'))},
                                            note='sports-like active series are futures/season/novelty markets (e.g. KXNHLSEASONGOALS, KXNFLNEXTTEAM), not per-game props or game lines')
# bankroll
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
last = [r for r in rows if r.get('balance_after') is not None][-1]
br = json.load(open(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/rolling_50_100/bankroll.json')))
res['bankroll'] = dict(real_kalshi_cash_latest=dict(usd=last['balance_after'], after_order=last['id'], at=last.get('placed_at') or last.get('ts'), source='data/real_kalshi_combos.jsonl balance_after (cash after the order; open positions not included)'),
                       paper_rolling_illustrative=dict(current_bankroll_usd=br['current_bankroll_usd'], incl_pending_stake_usd=br['bankroll_incl_pending_stake_usd'], source='data/paper_trial_.../rolling_50_100/bankroll.json (paper only, not money)'),
                       memory_nov22='~$12.73 (Blaine profile note, Nov 22)')
cash = last['balance_after']
# share bound at bankroll-limited size (hypothetical: if one of our markets were eligible)
for price in (0.75,):
    n_contracts = cash / price  # all cash on one side; both sides required for the market to count, our share is per side
    T = 1000.0
    share_one_side_max = n_contracts / T  # we can be at most our size / qualifying size, qualifying size >= Target Size when the side counts
    snapshot_share_max = share_one_side_max / 2  # snapshot score is yes-share + no-share out of 2.0 total
    res['share_bound'] = dict(assumed_price=price, contracts_if_all_cash=round(n_contracts, 2), target_size=T, max_share_of_one_side=round(share_one_side_max, 5),
                              max_share_of_period_score=round(snapshot_share_max, 5),
                              reward_at_median_active_pool_usd=round(snapshot_share_max * rew[len(rew) // 2], 3),
                              reward_at_max_pool_usd=round(snapshot_share_max * rew[-1], 3),
                              pays_at_median_pool=bool(snapshot_share_max * rew[len(rew) // 2] >= 1.0),
                              per_contract_hour_bound_cents_median_program=round(100 * rew[len(rew) // 2] / 2 / T / st.median(hrs(p) for p in liq), 4),
                              note='upper bound: assumes full distance credit every snapshot, both sides always at Target Size, and qualifying depth exactly = Target Size. Real share is lower.')
# historical programs in our series: per contract-hour bound
hist = [p for s in OUR for p in BS['by_series'].get(s, []) if p['incentive_type'] == 'liquidity' and p.get('target_size_fp')]
if hist:
    v = sorted(100 * p['period_reward'] / 1e4 / 2 / float(p['target_size_fp']) / max(hrs(p), 1e-6) for p in hist)
    res['historical_our_series_liquidity_programs'] = dict(n=len(hist), series=sorted({p['series_ticker'] for p in hist}), dates=[min(p['start_date'] for p in hist), max(p['end_date'] for p in hist)],
                                                         per_contract_hour_bound_cents=dict(min=round(v[0], 4), median=round(v[len(v) // 2], 4), max=round(v[-1], 4)))
# book depth at our 11 AM capture (top of book only)
S = json.load(gzip.open(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-28/supp_ladder_capture.json.gz')))['rows']
dep = collections.defaultdict(list)
for r in S:
    if r.get('yes_bid_size') is not None: dep[r['series']].append(r['yes_bid_size'])
res['top_of_book_yes_bid_size_nov28'] = {s: dict(n=len(v), median=st.median(v), share_ge_1000=round(sum(x >= 1000 for x in v) / len(v), 3)) for s, v in sorted(dep.items())}
# Exp 12 numbers quoted from its JSON
E12 = json.load(open(os.path.join(SL, 'exp12_idea33_results.json')))['cells']
res['exp12_quoted'] = {k: dict(pnl_fee0_pts=round(100 * c['pnl_per_contract_maker_fee_0'], 2), pnl_fee0_ci_pts=[round(100 * x, 2) for x in c['pnl_ci_game_maker_fee_0']],
                                hit_gap_filled_minus_unfilled_pts=round(100 * c['hit_gap_filled_minus_unfilled'][0], 2), hit_gap_ci_pts=[round(100 * x, 2) for x in c['hit_gap_filled_minus_unfilled'][1]])
                       for k, c in E12.items()}
v = [x['pnl_fee0_pts'] for x in res['exp12_quoted'].values()]; g = [x['hit_gap_filled_minus_unfilled_pts'] for x in res['exp12_quoted'].values()]
res['exp12_summary'] = dict(maker_pnl_fee0_range_pts=[min(v), max(v)], hit_gap_range_pts=[min(g), max(g)], n_cells=len(v))
res['verdict'] = 'KILL' if not res['eligible_now_in_our_series'] else 'CHECK'
json.dump(res, open(os.path.join(SL, 'exp18_idea40_results.json'), 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('eligible_now_in_our_series', 'all_active_liquidity_programs', 'bankroll', 'share_bound', 'historical_our_series_liquidity_programs', 'top_of_book_yes_bid_size_nov28', 'exp12_summary', 'verdict')}, indent=1))
for s in OUR: print(s, res['by_series'][s])
