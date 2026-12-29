import json,re,collections,statistics as st,math
FT='/workspace/master-betting/research/forward_tracker/'
res={}
for l in open(FT+'results.jsonl'):
    r=json.loads(l)
    if r['result'] in('yes','no') and r['status'] in('finalized','settled','determined'): res[r['ticker']]=r['result']
last={}
for l in open(FT+'log.jsonl'):
    r=json.loads(l)
    if r['sport'] not in('nba','nhl') or not r.get('threshold') and r.get('threshold')!=0: continue
    if r['market'] not in('player_points','player_rebounds','player_assists','player_threes'): continue
    if r['logged_at']>=r['tip']: continue   # strictly pre-tip (isoformat same tz assumed)
    k=(r['ticker'],r['side'])
    if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
print(len(last),len(res))
STEP={'player_points':5,'player_rebounds':2,'player_assists':2,'player_threes':1}
def fee(a): return 0.07*a*(1-a)
rows=[]
for (t,side),r in last.items():
    if side!='no': continue
    m=re.match(r'^(KX[A-Z0-9]+)-(\w+?)-(\w+?)-(\d+)$',t)
    if not m: continue
    n=int(m.group(4)); s=STEP[r['market']]
    t2=f'{m.group(1)}-{m.group(2)}-{m.group(3)}-{n+s}'
    t3=f'{m.group(1)}-{m.group(2)}-{m.group(3)}-{n+2*s}'
    if t not in res: continue
    p2=last.get((t2,'no')); p3=last.get((t3,'no'))
    rows.append(dict(t=t,mk=r['market'],thr=n,ask=r['ask'],hit=res[t]=='no',game=m.group(2),
        ask2=p2['ask'] if p2 else None,hit2=(res.get(t2)=='no') if p2 and t2 in res else None,
        ask3=p3['ask'] if p3 else None,hit3=(res.get(t3)=='no') if p3 and t3 in res else None, date=r['tip'][:10], cal_p=r.get('cal_p')))
print(len(rows),'NO legs w/ result; with next rung:',sum(1 for r in rows if r['hit2'] is not None))
json.dump(rows,open('ft_no_rows.json','w'))
def rep(rs,label):
    rs=[r for r in rs if r['hit2'] is not None]
    if len(rs)<15: return
    a=st.mean(r['ask'] for r in rs);h=st.mean(r['hit'] for r in rs);a2=st.mean(r['ask2'] for r in rs);h2=st.mean(r['hit2'] for r in rs)
    f1=st.mean(fee(r['ask']) for r in rs);f2=st.mean(fee(r['ask2']) for r in rs)
    k=(1-a2)/(1-a)
    # EV per $ incl fee
    ev1=h/(a+f1)-1; ev2=h2/(a2+f2)-1
    # edge/ln-mult incl fee
    e1=math.log(h/(a+f1))/(-math.log(a+f1)); e2=math.log(h2/(a2+f2))/(-math.log(a2+f2))
    print(f'{label:28s} n={len(rs):4d} rungN: ask {a:.3f} hit {h:.3f} EV/$ {ev1:+.3f} | rungN+1: ask {a2:.3f} hit {h2:.3f} EV/$ {ev2:+.3f} | k={k:.2f} | edge/ln-mult {e1:+.3f} -> {e2:+.3f}')
rep(rows,'ALL')
for lo,hi in [(0.70,0.80),(0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,0.99)]:
    rep([r for r in rows if lo<=r['ask']<hi],f'ask {lo}-{hi}')
for mk in STEP:
    rep([r for r in rows if r['mk']==mk and 0.85<=r['ask']<0.95],f'{mk} ask .85-.95')
for d in sorted({r['date'] for r in rows}):
    rep([r for r in rows if r['date']==d and 0.85<=r['ask']<0.95],f'{d} ask .85-.95')
