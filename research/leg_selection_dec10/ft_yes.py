import json,re,collections,statistics as st,math
FT='/workspace/master-betting/research/forward_tracker/'
res={}
for l in open(FT+'results.jsonl'):
    r=json.loads(l)
    if r['result'] in('yes','no'): res[r['ticker']]=r['result']
last={}
for l in open(FT+'log.jsonl'):
    r=json.loads(l)
    if r['sport']!='nba' or r['market'] not in('player_points','player_rebounds','player_assists','player_threes'): continue
    if r['logged_at']>=r['tip']: continue
    k=(r['ticker'],r['side'])
    if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
def fee(a): return 0.07*a*(1-a)
Y=[]
for (t,side),r in last.items():
    if t not in res: continue
    hit=(res[t]==side)
    Y.append(dict(r,hit=hit,thr=r['threshold']))
print(len(Y))
def rep(rs,label,minn=20):
    if len(rs)<minn: return
    a=st.mean(r['ask'] for r in rs);h=st.mean(r['hit'] for r in rs);f=st.mean(fee(r['ask']) for r in rs)
    print(f'{label:46s} n={len(rs):4d} hit {h:.3f} ask {a:.3f} hit-ask {h-a:+.3f} EV/$ incl fee {h/(a+f)-1:+.3f}')
yes=[r for r in Y if r['side']=='yes' and 0.80<=r['ask']<0.96]
no=[r for r in Y if r['side']=='no' and 0.80<=r['ask']<0.96]
LOW={'player_threes':1,'player_rebounds':2,'player_assists':2,'player_points':10}
print('--- YES, ask .80-.96 by market x lowest-rung')
for mk,l in LOW.items():
    rep([r for r in yes if r['market']==mk and r['thr']<=l],f'{mk} YES thr<={l}')
    rep([r for r in yes if r['market']==mk and r['thr']>l],f'{mk} YES thr>{l}')
    rep([r for r in no if r['market']==mk],f'{mk} NO any rung')
print('--- YES low-rung NBA (3PM1,reb2,ast2) by proj_min')
lowyes=[r for r in yes if (r['market']=='player_threes' and r['thr']<=1) or (r['market'] in('player_rebounds','player_assists') and r['thr']<=2)]
rep(lowyes,'ALL low-rung YES')
for lo,hi in [(0,22),(22,26),(26,30),(30,34),(34,60)]:
    rep([r for r in lowyes if r.get('proj_min') is not None and lo<=r['proj_min']<hi],f'  proj_min [{lo},{hi})',15)
print('--- by spread (ask-bid)')
for lo,hi in [(0,0.03),(0.03,0.08),(0.08,0.2),(0.2,1)]:
    rep([r for r in lowyes if r.get('spread') is not None and lo<=r['spread']<hi],f'  spread [{lo},{hi})',15)
print('--- by ask')
for lo,hi in [(0.80,0.85),(0.85,0.90),(0.90,0.96)]:
    rep([r for r in lowyes if lo<=r['ask']<hi],f'  ask [{lo},{hi})',15)
print('--- by cal_p-ask edge')
for lo,hi in [(-1,-0.03),(-0.03,0),(0,0.03),(0.03,1)]:
    rep([r for r in lowyes if r.get('cal_p') is not None and lo<=r['cal_p']-r['ask']<hi],f'  cal-ask [{lo},{hi})',15)
print('--- injury tag')
rep([r for r in lowyes if r.get('injury') in('Not listed',None,'')],'  injury not listed',15)
rep([r for r in lowyes if r.get('injury') not in('Not listed',None,'')],'  injury listed',5)
json.dump([{k:v for k,v in r.items() if k in('ticker','side','market','thr','ask','hit','proj_min','spread','cal_p','model_p','tip')} for r in Y],open('ft_all_nba_prop.json','w'))
