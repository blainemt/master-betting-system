"""Exp 28 = IDEA-53 (Strategy Lab Cycle 19, Nov 29 2026 ~22:50 PT). PAPER, QUOTE-ONLY. No network, no RFQs, no fills.
E[misses] = sum(1 - quote-time ask) over a variant's legs (linearity of expectation; no independence assumption).
Asks >= 0.99 may be capped, which understates E[misses]; their count is reported.
Qualifying logs = per-leg ask fetched from /markets at RFQ time (verified in each rfq.py):
  research/live_snipe/{nov29_750x (rfqs.json + rfqs_round1..4), nov29_today250x_two, nov29_today500_250, nov29_live500x, nov29_live40plus}/rfqs.json  (leg key live_ask)
  research/live_snipe/nov28_scan/nfl1000x/q_*.json (leg key ask, fetched in rfq.py right before the RFQ POST) and place_*.json (live_ask)
Non-qualifying: older live_snipe/*/placed.json (market_ask only), c1_rfq_quotes.json / rfq_quotes.json (no per-leg asks; mean_ask from
legs files that mix ask_drafted/market_ask). Nov 29 settlements are not used. Descriptive only; variants share legs (not independent).
"""
import json, glob, os, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..'); LS = os.path.join(R, 'research/live_snipe')
def rows_from(path, key):
    d = json.load(open(path)); out = []
    for tag, v in d.items():
        if not isinstance(v, dict) or not isinstance(v.get('legs'), list): continue
        asks = [l.get(key) for l in v['legs']]
        if not asks or any(a is None for a in asks): continue
        out.append(dict(file=os.path.relpath(path, R), tag=tag, n_legs=len(asks), E=round(sum(1 - float(a) for a in asks), 3),
                        mean_ask=round(float(np.mean(asks)), 4), n_ge099=sum(1 for a in asks if float(a) >= 0.99),
                        posted=v.get('posted_mult'), quoted=v.get('quoted_mult'), allin_est=v.get('allin_mult') or v.get('allin_mult_est')))
    return out
def summ(rs, label):
    if not rs: return dict(label=label, n=0)
    q = [r for r in rs if r['quoted'] and r['quoted'] >= 250]
    E = [r['E'] for r in rs]; n = [r['n_legs'] for r in rs]
    lo = min(rs, key=lambda r: r['E'])
    o = dict(label=label, n=len(rs), legs=[min(n), max(n)], E=[min(E), max(E)], legs_total=sum(n), n_ge099=sum(r['n_ge099'] for r in rs),
             quoted=[min((r['quoted'] for r in rs if r['quoted']), default=None), max((r['quoted'] for r in rs if r['quoted']), default=None)],
             n_quoted_ge250=len(q), E_quoted_ge250=[min(r['E'] for r in q), max(r['E'] for r in q)] if q else None,
             lowest_E=dict(tag=lo['tag'], E=lo['E'], n_legs=lo['n_legs'], quoted=lo['quoted'], allin_est=lo['allin_est'], mean_ask=lo['mean_ask']))
    if len(set(n)) > 2:
        sl, ic = np.polyfit(n, E, 1); o['ols_E_on_nlegs'] = [round(float(sl), 4), round(float(ic), 3)]
        rk = lambda x: np.argsort(np.argsort(x)); o['spearman_n_E'] = round(float(np.corrcoef(rk(n), rk(E))[0, 1]), 3)
    return o
OUT = {}; ALL = {}
for d in ('nov29_750x', 'nov29_today250x_two', 'nov29_today500_250', 'nov29_live500x', 'nov29_live40plus'):
    ALL[d] = rows_from(os.path.join(LS, d, 'rfqs.json'), 'live_ask')
    OUT[d] = summ(ALL[d], d)
OUT['nov29_750x_rounds'] = {}
for f in sorted(glob.glob(os.path.join(LS, 'nov29_750x/rfqs_round*.json'))):
    rs = rows_from(f, 'live_ask'); ALL[os.path.basename(f)] = rs; OUT['nov29_750x_rounds'][os.path.basename(f)] = summ(rs, f)
r4 = sorted((r['tag'], r['E']) for r in ALL.get('rfqs_round4.json', [])); r0 = sorted((r['tag'], r['E']) for r in ALL['nov29_750x'])
OUT['nov29_750x_rfqs_equals_round4'] = r4 == r0
q = []
for f in sorted(glob.glob(os.path.join(LS, 'nov28_scan/nfl1000x/q_*.json'))): q += rows_from(f, 'ask')
ALL['nfl1000x_q'] = q; OUT['nfl1000x_q_files'] = summ(q, 'nov28_scan/nfl1000x q_*.json (Nov 29 ~00:57-01:08 PT)')
pl = []
for f in sorted(glob.glob(os.path.join(LS, 'nov28_scan/nfl1000x/place_*.json'))):
    v = json.load(open(f)); a = [l['live_ask'] for l in v['legs']]
    pl.append(dict(file=os.path.basename(f), tag=v.get('tag'), n_legs=len(a), E=round(sum(1 - x for x in a), 3), n_ge099=sum(1 for x in a if x >= 0.99),
                   posted=v.get('posted_mult'), quoted=v.get('quoted_mult'), allin_est=v.get('allin_mult_est'), placed=v.get('placed'), filled_allin=v.get('filled_allin_mult')))
OUT['nfl1000x_place_files'] = pl
F = []
for f in sorted(glob.glob(os.path.join(R, 'data/real_bets/kalshi_nov29_NFL1000x_T*_legs.json'))):
    d = json.load(open(f)); legs = d['legs'] if isinstance(d, dict) else d; a = [float(l['live_ask']) for l in legs]
    F.append(dict(file=os.path.basename(f), n_legs=len(a), E=round(sum(1 - x for x in a), 2), n_ge099=sum(1 for x in a if x >= 0.99)))
OUT['NFL1000x_fills_legs_files'] = F
fills = []
for f in sorted(glob.glob(os.path.join(LS, 'nov29_*/placed_*.json'))):
    v = json.load(open(f)); a = [float(l['live_ask']) for l in v['legs']]
    fills.append(dict(file=os.path.relpath(f, LS), n_legs=len(a), E=round(sum(1 - x for x in a), 3), n_ge099=sum(1 for x in a if x >= 0.99),
                      posted=v.get('posted_mult'), quoted=v.get('quoted_mult'), filled_allin=v.get('filled_allin_mult'), allin_over_posted=v.get('allin_pct_of_posted')))
OUT['nov29_placed_files'] = fills
lp = {r['tag']: r for r in ALL['nov29_live40plus']}
OUT['live40plus_rows'] = sorted([(r['tag'], r['n_legs'], r['mean_ask'], r['E'], r['quoted'], r['allin_est']) for r in ALL['nov29_live40plus']], key=lambda x: x[3])
OUT['today250x_two_lowest5'] = sorted([(r['tag'], r['n_legs'], r['E'], r['quoted'], r['allin_est']) for r in ALL['nov29_today250x_two']], key=lambda x: x[2])[:5]
pooled = ALL['nov29_750x'] + ALL['nov29_today250x_two'] + ALL['nov29_today500_250'] + ALL['nov29_live500x'] + ALL['nov29_live40plus']
OUT['pooled_nov29_rfqs_json'] = summ(pooled, 'five nov29 rfqs.json pooled (descriptive)')
pooled_pre = ALL['nov29_750x'] + ALL['nov29_today250x_two'] + ALL['nov29_today500_250']
OUT['pooled_nov29_pregame_like'] = summ(pooled_pre, '750x + today250x_two + today500_250 (today250x_two partly live legs)')
# Mechanical link: ln(posted) = sum(-ln ask) >= sum(1-ask) = E. Report E / ln(posted) on all qualifying rows with posted.
import math
lk = [(r['E'], math.log(r['posted'])) for k_, rs in ALL.items() if k_ != 'rfqs_round4.json' for r in rs if r.get('posted')]
rat = [e / l for e, l in lk]
OUT['E_vs_ln_posted'] = dict(n=len(lk), ratio_min=round(min(rat), 3), ratio_median=round(float(np.median(rat)), 3), ratio_max=round(max(rat), 3),
                             corr=round(float(np.corrcoef([e for e, _ in lk], [l for _, l in lk])[0, 1]), 3))
OUT['all_rows'] = ALL
json.dump(OUT, open(os.path.join(H, 'exp28_idea53_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items():
    if k not in ('all_rows',): print(k, json.dumps(v, default=str)[:900])
