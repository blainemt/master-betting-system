"""Nov 15 overnight: Nov 14 real-ticket near-miss forensics + pooled Nov 13-14 real-ticket leg calibration vs Kalshi ask.
Read-only: local settlement caches + public Kalshi GETs for the 3 Nov 14 combo markets. Paper only, no refits."""
import json, urllib.request, collections, math, sys
sys.path.insert(0, '.')
from analyze_lib import boot, ll
R = '/workspace/master-betting/research'
API = 'https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    with urllib.request.urlopen(u, timeout=30) as r: return json.load(r)
P14 = json.load(open(f'{R}/live_snipe/nov14_oneoff/placed.json'))
S14 = json.load(open(f'{R}/grok_work/daily_panel/grade_2026-11-14/hspread/settle_nov14.json'))
P13 = json.load(open(f'{R}/live_snipe/nov13_oneoff/placed.json'))
S13 = {k: v['result'] for k, v in json.load(open(f'{R}/grok_work/ticket_forensics_2026-11-14/settlements.json'))['markets'].items()}
out = {'nov14_tickets': {}}
gameset = collections.defaultdict(set)
for t in ('T1', 'T2', 'T3'):
    T = P14[t]; m = get(f"{API}/markets/{T['market']}")['market']
    legs = []
    for l in T['legs']:
        res = S14.get(l['ticker']); hit = None if res not in ('yes', 'no') else int(res == l['side'])
        gameset[l['game']].add(t)
        gap = l['model_p'] - l['market_ask']; isgame = not any(s in l['ticker'] for s in ('PTS', 'REB', 'AST', '3PT', 'GOAL', 'SOG', 'PTS-')) and any(s in l['ticker'] for s in ('TOTAL', 'SPREAD', 'GAME', 'TEAMTOTAL'))
        comp = l['model_p'] >= .75 and l['market_ask'] >= .75 and gap < .08 and not (isgame and gap > .05)
        legs.append(dict(t=t, game=l['game'], leg=l['leg'], ticker=l['ticker'], side=l['side'], ask=l['market_ask'], p=l['model_p'], gap=round(gap, 4), hit=hit, compliant=comp))
    miss = [x for x in legs if x['hit'] == 0]
    out['nov14_tickets'][t] = dict(result=m.get('result'), status=m.get('status'), settlement=m.get('settlement_value_dollars'),
        stake=T['stake'], payout_if_win=T['payout_if_win'], mult=T['mult_all_in'], n_legs=len(legs), hits=sum(x['hit'] == 1 for x in legs),
        misses=len(miss), unsettled=sum(x['hit'] is None for x in legs), exp_misses_at_ask=round(sum(1 - x['ask'] for x in legs), 2),
        exp_misses_model=round(sum(1 - x['p'] for x in legs), 2), noncompliant=[x['leg'] for x in legs if not x['compliant']], busted=miss)
    out.setdefault('_legs14', []).extend(legs)
out['games_on_multiple_tickets'] = {g: sorted(v) for g, v in gameset.items() if len(v) > 1}
# pooled real-ticket legs Nov 13-14 (unique ticker+side per day; Nov 13 superset tickets dedup)
rows = []
for day, P, S, tags in (('11-13', P13, S13, ('T50', 'T100', 'T250', 'T500', 'T1000')), ('11-14', P14, S14, ('T1', 'T2', 'T3'))):
    seen = set()
    for t in tags:
        for l in P[t]['legs']:
            k = (l['ticker'], l['side'])
            if k in seen: continue
            seen.add(k); res = S.get(l['ticker'])
            if res not in ('yes', 'no'): continue
            tk = l['ticker']; kind = 'SPREAD' if 'SPREAD' in tk else 'TOTAL' if ('TOTAL' in tk and 'TEAM' not in tk) else 'TEAMTOTAL' if 'TEAMTOTAL' in tk else 'PROP'
            rows.append(dict(day=day, game=day + ' ' + l['game'], kind=kind, side=l['side'], p=l['model_p'], ask=l['market_ask'], hit=int(res == l['side'])))
def summ(rs):
    if not rs: return {'n': 0}
    n = len(rs); h = sum(r['hit'] for r in rs) / n; a = sum(r['ask'] for r in rs) / n; p = sum(r['p'] for r in rs) / n
    return dict(n=n, games=len({r['game'] for r in rs}), hit=round(h, 4), ask=round(a, 4), model=round(p, 4),
                hit_minus_ask=round(h - a, 4), hit_minus_ask_ci=boot(rs, lambda s: sum(r['hit'] - r['ask'] for r in s) / len(s)),
                hit_minus_model=round(h - p, 4), hit_minus_model_ci=boot(rs, lambda s: sum(r['hit'] - r['p'] for r in s) / len(s)),
                ll_model=round(ll(rs, 'p'), 4), ll_ask=round(ll(rs, 'ask'), 4),
                ll_model_minus_ask_ci=boot(rs, lambda s: ll(s, 'p') - ll(s, 'ask')))
out['pooled'] = {'all': summ(rows), 'by_day': {d: summ([r for r in rows if r['day'] == d]) for d in ('11-13', '11-14')},
                 'by_kind': {k: summ([r for r in rows if r['kind'] == k]) for k in ('PROP', 'SPREAD', 'TOTAL', 'TEAMTOTAL')},
                 'by_side': {s: summ([r for r in rows if r['side'] == s]) for s in ('yes', 'no')}}
# OOS check of a candidate "trust ask" blend: weight w fit on Nov 13, scored on Nov 14
def blend(rs, w): return [dict(r, b=w * r['p'] + (1 - w) * r['ask']) for r in rs]
tr = [r for r in rows if r['day'] == '11-13']; te = [r for r in rows if r['day'] == '11-14']
w = min((x / 20 for x in range(21)), key=lambda w: ll(blend(tr, w), 'b'))
teb = blend(te, w)
out['blend_oos'] = dict(w_fit_nov13=w, test_nov14_n=len(te), ll_blend=round(ll(teb, 'b'), 4), ll_ask=round(ll(te, 'ask'), 4),
                        blend_minus_ask_ci=boot(teb, lambda s: ll(s, 'b') - ll(s, 'ask')))
json.dump(out, open('forensics.json', 'w'), indent=1)
o = dict(out); o.pop('_legs14')
for t, v in o['nov14_tickets'].items(): print(t, {k: v[k] for k in v if k != 'busted'}); [print('   BUST', b['game'], b['leg'], b['ask'], b['p'], b['compliant']) for b in v['busted']]
print('multi', o['games_on_multiple_tickets']); print(json.dumps(o['pooled'], indent=0)); print(o['blend_oos'])
