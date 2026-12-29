# scout240: near-tip Kalshi legs priced 0.65-0.85: do they hit above mid/ask (can a 0.75-0.80 mid leg qualify as a >=80% leg)? read-only, exploratory
import json, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled',''))
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]:
        last[k]=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('game_id') or r.get('event'),r.get('side'),r.get('cal_p'))
rows=list(last.values())
P('near-tip legs (<=3h, last logged):',len(rows),'days',len(set(x[6] for x in rows)))
def rep(v,label):
    if len(v)<40: P(f'  {label:36s} n={len(v)} (too few)'); return
    y=np.array([x[5] for x in v],float); a=np.array([x[1] for x in v]); m=np.array([(x[1]+x[2])/2 for x in v])
    d={}
    for x,mm in zip(v,m): d.setdefault(x[7],[]).append(x[5]-mm)
    se=np.sqrt(sum(sum(z)**2 for z in d.values()))/len(v)
    roi=(y/a-1).mean()
    P(f'  {label:36s} n={len(v):5d} games={len(d):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} ask {100*a.mean():5.1f} | hit-mid {100*(y.mean()-m.mean()):+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y.mean()-a.mean()):+5.1f} ROI@ask(pre-fee) {100*roi:+5.1f}%')
mid=lambda x:(x[1]+x[2])/2
bands=[(0.60,0.65),(0.65,0.70),(0.70,0.75),(0.75,0.80),(0.80,0.85),(0.85,0.90)]
for lo,hi in bands: rep([x for x in rows if lo<=mid(x)<hi],f'ALL mid[{lo:.2f},{hi:.2f})')
P('by sport/market, mid 0.70-0.80:')
for sm in sorted(set((x[3],x[4]) for x in rows),key=str):
    rep([x for x in rows if (x[3],x[4])==sm and 0.70<=mid(x)<0.80],f'{sm[0]}/{sm[1]}')
P('yes vs no side, mid 0.70-0.80:')
for s in ('yes','no'): rep([x for x in rows if x[8]==s and 0.70<=mid(x)<0.80],f'side={s}')
days=sorted(set(x[6] for x in rows)); h=len(days)//2
P('split half mid 0.70-0.80:',days[0],days[h-1],'|',days[h],days[-1])
rep([x for x in rows if 0.70<=mid(x)<0.80 and x[6]<days[h]],'first half'); rep([x for x in rows if 0.70<=mid(x)<0.80 and x[6]>=days[h]],'second half')
P('mid 0.75-0.80 where cal_p>=0.80 vs not:')
rep([x for x in rows if 0.75<=mid(x)<0.80 and x[9] is not None and x[9]>=0.80],'cal_p>=0.80'); rep([x for x in rows if 0.75<=mid(x)<0.80 and x[9] is not None and x[9]<0.80],'cal_p<0.80')
open('research/web_scout/scout240_mid70s_near_tip.out.txt','w').write('\n'.join(out)+'\n')

P('--- promotion/veto grid (near tip): cal_p vs mid around 0.80 ---')
for lab,f in [('cal>=.80 & mid .70-.80 (model promotes)',lambda x:x[9] is not None and x[9]>=0.80 and 0.70<=mid(x)<0.80),
              ('cal>=.80 & mid>=.80 (both agree)',lambda x:x[9] is not None and x[9]>=0.80 and mid(x)>=0.80),
              ('cal<.80 & mid>=.80 (market promotes)',lambda x:x[9] is not None and x[9]<0.80 and mid(x)>=0.80),
              ('cal<.80 & mid .80-.85',lambda x:x[9] is not None and x[9]<0.80 and 0.80<=mid(x)<0.85),
              ('cal>=.80 & mid .80-.85',lambda x:x[9] is not None and x[9]>=0.80 and 0.80<=mid(x)<0.85)]:
    rep([x for x in rows if f(x)],lab)
    rep([x for x in rows if f(x) and x[6]<days[h]],'   first half'); rep([x for x in rows if f(x) and x[6]>=days[h]],'   second half')
    for s in ('nba','ncaab','nhl'): rep([x for x in rows if f(x) and x[3]==s],'   '+s)
open('research/web_scout/scout240_mid70s_near_tip.out.txt','w').write('\n'.join(out)+'\n')

