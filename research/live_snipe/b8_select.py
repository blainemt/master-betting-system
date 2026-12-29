exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math
from statistics import NormalDist
N=NormalDist()
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-21.jsonl'
rows=[json.loads(l) for l in open('/workspace/master-betting/data/live_snipe/scans_2026-10-21.jsonl')]
ts=max(r['scan_ts'] for r in rows); S={r['ticker']:r for r in rows if r['scan_ts']>=ts-120}
print('scan age s',round(time.time()-ts))
SKIP_PLAYERS={'Stephen Curry'}  # blowout-bench risk, ask <.55 earlier
cand=[]
for t,r in S.items():
    pass
    e=r['est']; ya=r['ask']; yb=r['bid']; mid=(ya+yb)/2; gl=r.get('kind')=='game_line'; w=0.75 if gl else 0.6
    if r['stat']=='KXNBATOTAL':
        mu=r['cur']+r['pre_total']*r['rem_game']/48; sd=(19*math.sqrt(r['rem_game']/48)+2)*1.2; e=1-N.cdf((r['strike']-mu)/sd)
    sides=[('yes',ya,w*mid+(1-w)*e)]+([('no',1-yb,w*(1-mid)+(1-w)*(1-e))] if gl else [])
    for side,a,sh in sides:
        if 0.55<=a<=0.88 and sh>=a and r.get('who') not in SKIP_PLAYERS: cand.append([t,side,r,e])
# refresh live
best={}
for t,side,r,e in cand:
    s,j=req('GET',f'/trade-api/v2/markets/{t}'); m=j['market']
    if m['status']!='active': continue
    ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars']); mid=(ya+yb)/2; w=0.75 if r.get('kind')=='game_line' else 0.6
    if side=='yes': a=ya; sh=w*mid+(1-w)*e
    else: a=1-yb; sh=w*(1-mid)+(1-w)*(1-e)
    if not (0.55<=a<=0.90 and sh>=a): continue
    ev='-'.join(t.split('-')[:2]) if r.get('kind')=='game_line' else t.rsplit('-',1)[0]
    # one leg per event (per player-stat for props); game: only one spread-ish leg per game too
    kk=(r['game'],r['stat'],r.get('who') if r.get('kind')!='game_line' else '')
    leg=dict(ticker=t,side=side,who=r['who'],stat=r['stat'],strike=r['strike'],game=r['game'],cur=r['cur'],mins=r.get('mins'),fouls=r.get('fouls'),period=r['period'],clock=r['clock'],margin=r['margin'],est=round(e,4),ask=a,shrunk=round(sh,4),edge=round(sh-a,4))
    if kk not in best or a<best[kk]["ask"]: best[kk]=leg
# one prop per player
byp={}
for k,l in best.items():
    pk=(l['game'],l['who']) if l['stat'] not in ('KXNBASPREAD','KXNBATOTAL') else k
    if pk not in byp or l['ask']<byp[pk]['ask']: byp[pk]=l
L=sorted(byp.values(),key=lambda l:l['ask'])
for l in L: print(l['game'],l['who'],l['stat'],l['strike'],l['side'],'cur',l['cur'],'ask',l['ask'],'sh',l['shrunk'],l['period'],l['clock'],'m',l['margin'],'min',l['mins'],'f',l['fouls'])
json.dump(L,open('/tmp/b8_sel.json','w'))
