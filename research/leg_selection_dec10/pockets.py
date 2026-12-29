import json,re,statistics as st,collections,math
FT='/workspace/master-betting/research/forward_tracker/'
res={}
for l in open(FT+'results.jsonl'):
    r=json.loads(l)
    if r['result'] in('yes','no'): res[r['ticker']]=r['result']
last={}
for l in open(FT+'log.jsonl'):
    r=json.loads(l)
    if r['logged_at']>=r['tip']: continue
    k=(r['ticker'],r['side'])
    if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
def fee(a): return 0.07*a*(1-a)
rows=[]
for (t,side),r in last.items():
    if t not in res or not (0.80<=r['ask']<0.97): continue
    thr=r.get('threshold')
    rung='lowest' if ((r['market']=='player_threes' and thr<=1) or (r['market'] in('player_rebounds','player_assists') and thr is not None and thr<=2) or (r['market']=='player_points' and thr is not None and thr<=10)) else 'higher'
    if r['market'] in('spread','total','moneyline'): rung='-'
    if r['sport']=='nhl': rung='-'
    rows.append(dict(sport=r['sport'],market=r['market'],side=side,rung=rung,ask=r['ask'],hit=res[t]==side,date=r['tip'][:10],game=r['game_id'] if 'game_id' in r else '',))
print(len(rows))
def stat(rs):
    a=st.mean(r['ask'] for r in rs);h=st.mean(r['hit'] for r in rs);f=st.mean(fee(r['ask']) for r in rs)
    return len(rs),h,a,h/(a+f)-1
g=collections.defaultdict(list)
for r in rows: g[(r['sport'],r['market'],r['side'],r['rung'])].append(r)
print('family | all n hit ask EV | TRAIN(<=Dec6) n EV | TEST(>=Dec7) n EV')
for k,v in sorted(g.items(),key=lambda x:-len(x[1])):
    if len(v)<60: continue
    n,h,a,ev=stat(v)
    tr=[r for r in v if r['date']<='2026-12-06']; te=[r for r in v if r['date']>='2026-12-07']
    s1=stat(tr) if len(tr)>=15 else None; s2=stat(te) if len(te)>=15 else None
    print(k,f'n={n} hit {h:.3f} ask {a:.3f} EV {ev:+.3f} |', f'tr n={s1[0]} EV {s1[3]:+.3f}' if s1 else 'tr -', '|', f'te n={s2[0]} EV {s2[3]:+.3f}' if s2 else 'te -')
