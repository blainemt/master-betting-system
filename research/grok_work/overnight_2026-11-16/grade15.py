"""Nov 16 overnight: grade all Nov 15 real Kalshi tickets (pipeline orders) + pooled Nov 13-15 real-leg calibration.
Read-only: local placed.json files + public Kalshi market GETs. Paper only, no refits."""
import json, urllib.request, collections, sys, time, os
sys.path.insert(0, '.')
from analyze_lib import boot, ll
R = '/workspace/master-betting/research'
API = 'https://api.elections.kalshi.com/trade-api/v2'
cache = json.load(open('mkt_cache.json')) if os.path.exists('mkt_cache.json') else {}
def mkt(t):
    if t not in cache:
        for i in range(4):
            try:
                with urllib.request.urlopen(f'{API}/markets/{t}', timeout=30) as r: cache[t] = json.load(r)['market']; break
            except Exception as e: time.sleep(1 + i); err = str(e)
        else: cache[t] = {'error': err}
    return cache[t]
tickets = {}
for d in ('nov15_oneoff', 'nov15_big_X250', 'nov15_big_X500', 'nov15_big_X1000'):
    for k, v in json.load(open(f'{R}/live_snipe/{d}/placed.json')).items():
        if v.get('order_id') and isinstance(v.get('legs'), list): tickets[k] = v
out = {}; rows15 = []; seen = set()
def kind(tk):
    return 'TD' if 'KXNFLTD' in tk else 'SPREAD' if 'SPREAD' in tk else 'TEAMTOTAL' if 'TEAMTOTAL' in tk else 'TOTAL' if 'TOTAL' in tk else 'ML' if 'GAME' in tk else 'PROP'
for t, T in tickets.items():
    m = mkt(T['market']); legs = []
    for l in T['legs']:
        l = dict(l); l.setdefault('side', 'yes')  # GL1 legs carry no side; all YES
        mm = mkt(l['ticker']); res = mm.get('result')
        hit = int(res == l['side']) if res in ('yes', 'no') else None
        legs.append(dict(t=t, game=l['game'], leg=l['leg'], ticker=l['ticker'], side=l['side'], ask=l['market_ask'], p=l.get('model_p'), hit=hit, kind=kind(l['ticker'])))
        k = (l['ticker'], l['side'])
        if hit is not None and k not in seen and l.get('model_p') is not None:
            seen.add(k); rows15.append(dict(day='11-15', game='11-15 ' + l['game'], kind=kind(l['ticker']), side=l['side'], p=l['model_p'], ask=l['market_ask'], hit=hit,
                                         p_is_mid=t.startswith('TD')))
    won = None if m.get('result') not in ('yes', 'no') else m['result'] == 'yes'
    out[t] = dict(market=T['market'], order=T['order_id'], result=m.get('result'), status=m.get('status'), stake=T['stake'], payout_if_win=T['payout_if_win'],
                  mult=T['mult_all_in'], n_legs=len(legs), hits=sum(x['hit'] == 1 for x in legs), misses=sum(x['hit'] == 0 for x in legs),
                  unsettled=sum(x['hit'] is None for x in legs), exp_miss_ask=round(sum(1 - x['ask'] for x in legs), 2),
                  busted=[(x['game'], x['leg'], x['side'], x['ask'], x['p']) for x in legs if x['hit'] == 0],
                  games=sorted({x['game'] for x in legs}), ret=(T['payout_if_win'] if won else 0) if won is not None else None)
json.dump(cache, open('mkt_cache.json', 'w'))
st = sum(v['stake'] for v in out.values()); rt = sum(v['ret'] or 0 for v in out.values())
gm = collections.defaultdict(list)
for t, v in out.items():
    for g in v['games']: gm[g].append(t)
# pooled Nov 13-14 rows reproduced from previous overnight forensics logic
sys.path.insert(0, f'{R}/grok_work/overnight_2026-11-15')
P14 = json.load(open(f'{R}/live_snipe/nov14_oneoff/placed.json')); S14 = json.load(open(f'{R}/grok_work/daily_panel/grade_2026-11-14/hspread/settle_nov14.json'))
P13 = json.load(open(f'{R}/live_snipe/nov13_oneoff/placed.json')); S13 = {k: v['result'] for k, v in json.load(open(f'{R}/grok_work/ticket_forensics_2026-11-14/settlements.json'))['markets'].items()}
rows = []
for day, P, S, tags in (('11-13', P13, S13, ('T50', 'T100', 'T250', 'T500', 'T1000')), ('11-14', P14, S14, ('T1', 'T2', 'T3'))):
    sn = set()
    for t in tags:
        for l in P[t]['legs']:
            k = (l['ticker'], l['side'])
            if k in sn: continue
            sn.add(k); res = S.get(l['ticker'])
            if res not in ('yes', 'no'): continue
            rows.append(dict(day=day, game=day + ' ' + l['game'], kind=kind(l['ticker']), side=l['side'], p=l['model_p'], ask=l['market_ask'], hit=int(res == l['side']), p_is_mid=False))
def summ(rs):
    if not rs: return {'n': 0}
    n = len(rs); h = sum(r['hit'] for r in rs) / n; a = sum(r['ask'] for r in rs) / n; p = sum(r['p'] for r in rs) / n
    return dict(n=n, games=len({r['game'] for r in rs}), hit=round(h, 4), ask=round(a, 4), model=round(p, 4),
                hit_minus_ask=round(h - a, 4), hit_minus_ask_ci=boot(rs, lambda s: sum(r['hit'] - r['ask'] for r in s) / len(s)),
                hit_minus_model=round(h - p, 4), hit_minus_model_ci=boot(rs, lambda s: sum(r['hit'] - r['p'] for r in s) / len(s)),
                ll_model=round(ll(rs, 'p'), 4), ll_ask=round(ll(rs, 'ask'), 4), ll_model_minus_ask_ci=boot(rs, lambda s: ll(s, 'p') - ll(s, 'ask')))
r15m = [r for r in rows15 if not r['p_is_mid']]
rule15 = [r for r in r15m if r['p'] >= .75 and r['ask'] >= .75]  # rule-style legs (T1-T4 etc.)
allr = rows + rule15
res = dict(tickets=out, staked=round(st, 4), returned=round(rt, 2), net=round(rt - st, 2), games_multi={g: v for g, v in gm.items() if len(v) > 1},
           nov15_all_model=summ(r15m), nov15_rule=summ(rule15), nov15_by_kind={k: summ([r for r in rule15 if r['kind'] == k]) for k in ('PROP', 'SPREAD', 'TOTAL', 'TEAMTOTAL', 'ML')},
           nov15_td_mid=summ([r for r in rows15 if r['p_is_mid']]),
           nov15_lowp=summ([r for r in r15m if r['ask'] < .75]),
           pooled_1315=summ(allr), pooled_by_kind={k: summ([r for r in allr if r['kind'] == k]) for k in ('PROP', 'SPREAD', 'TOTAL', 'TEAMTOTAL', 'ML')},
           pooled_by_side={s: summ([r for r in allr if r['side'] == s]) for s in ('yes', 'no')},
           ceiling85={'ask>=.85 props': summ([r for r in allr if r['kind'] == 'PROP' and r['p'] >= .85]), 'ask<.85 props': summ([r for r in allr if r['kind'] == 'PROP' and r['p'] < .85])})
def blend(rs, w): return [dict(r, b=w * r['p'] + (1 - w) * r['ask']) for r in rs]
tr = rows; te = rule15
w = min((x / 20 for x in range(21)), key=lambda w: ll(blend(tr, w), 'b'))
res['blend_oos'] = dict(w_fit_nov13_14=w, test_nov15_n=len(te), ll_blend=round(ll(blend(te, w), 'b'), 4), ll_ask=round(ll(te, 'ask'), 4))
json.dump(res, open('grade15.json', 'w'), indent=1)
for t, v in out.items(): print(t, v['result'], v['status'], f"{v['hits']}/{v['n_legs']} uns={v['unsettled']} expmiss={v['exp_miss_ask']} stake={v['stake']} mult={v['mult']}"); [print('   BUST', *b) for b in v['busted']]
print('staked', st, 'returned', rt); print('multi', res['games_multi'])
for k in ('nov15_all_model', 'nov15_rule', 'nov15_by_kind', 'nov15_td_mid', 'nov15_lowp', 'pooled_1315', 'pooled_by_kind', 'pooled_by_side', 'ceiling85', 'blend_oos'): print(k, json.dumps(res[k]))
