# scout241: near-tip Kalshi YES vs NO side calibration at >=0.70 (is buying NO systematically cheaper?) read-only, exploratory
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
        last[k]=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk][0]==r.get('side') else 0,res[tk][1][:10],r.get('game_id') or r.get('event'),r.get('side'))
rows=[x for x in last.values() if (x[1]+x[2])/2>=0.70]
P('near-tip legs mid>=0.70:',len(rows),'yes',sum(x[8]=='yes' for x in rows),'no',sum(x[8]=='no' for x in rows))
def rep(v,label):
    if len(v)<40: P(f'  {label:34s} n={len(v)} (too few)'); return
    y=np.array([x[5] for x in v],float); a=np.array([x[1] for x in v]); m=np.array([(x[1]+x[2])/2 for x in v])
    d={}
    for x,mm in zip(v,m): d.setdefault(x[7],[]).append(x[5]-mm)
    se=np.sqrt(sum(sum(z)**2 for z in d.values()))/len(v)
    P(f'  {label:34s} n={len(v):5d} games={len(d):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} ask {100*a.mean():5.1f} | hit-mid {100*(y.mean()-m.mean()):+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y.mean()-a.mean()):+5.1f}')
mid=lambda x:(x[1]+x[2])/2
for lo,hi in [(0.70,0.80),(0.80,0.90),(0.90,1.0)]:
    for s in ('yes','no'): rep([x for x in rows if x[8]==s and lo<=mid(x)<hi],f'{s} mid[{lo:.2f},{hi:.2f})')
P('by sport/market x side:')
for sm in sorted(set((x[3],x[4]) for x in rows),key=str):
    for s in ('yes','no'): rep([x for x in rows if (x[3],x[4])==sm and x[8]==s],f'{sm[0]}/{sm[1]} {s}')
days=sorted(set(x[6] for x in rows)); h=len(days)//2
for s in ('yes','no'):
    rep([x for x in rows if x[8]==s and x[6]<days[h]],f'{s} first half'); rep([x for x in rows if x[8]==s and x[6]>=days[h]],f'{s} second half')
open('research/web_scout/scout241_yes_no_side.out.txt','w').write('\n'.join(out)+'\n')

P('per settle day, ncaab/total and nba/player_threes, NO minus YES hit-mid:')
for sm in [('ncaab','total'),('nba','player_threes')]:
    for dd in days:
        v={s:[x for x in rows if (x[3],x[4])==sm and x[8]==s and x[6]==dd] for s in ('yes','no')}
        f=lambda w: (np.mean([x[5]-mid(x) for x in w])*100, len(w)) if w else (float('nan'),0)
        (ny,cy),(nn,cn)=f(v['yes']),f(v['no'])
        P(f'  {sm[0]}/{sm[1]} {dd}: yes {ny:+5.1f} (n={cy})  no {nn:+5.1f} (n={cn})')
open('research/web_scout/scout241_yes_no_side.out.txt','w').write('\n'.join(out)+'\n')


P('CBB totals slate-level scoring shock: per game u_g = mean over legs of (hit-mid)*(+1 NO/under, -1 YES/over); per-day mean across games')
gm={}
for x in rows:
    if (x[3],x[4])!=('ncaab','total'): continue
    gm.setdefault((x[6],x[7]),[]).append((x[5]-mid(x))*(1 if x[8]=='no' else -1))
byday={}
for (dd,g),v in gm.items(): byday.setdefault(dd,[]).append(np.mean(v))
allu=[u for v in byday.values() for u in v]; mu=np.mean(allu); sd=np.std(allu)
chi=0
for dd in days:
    v=np.array(byday.get(dd,[]))
    if len(v)<5: P(f'  {dd}: games={len(v)} (too few)'); continue
    se=v.std(ddof=1)/np.sqrt(len(v)); z=(v.mean()-mu)/(sd/np.sqrt(len(v))); chi+=z*z
    P(f'  {dd}: games={len(v):3d} under-shock {100*v.mean():+5.1f} pp (se {100*se:.1f}) z vs pooled {z:+.1f}')
P(f'  pooled mean {100*mu:+.1f} pp over {len(allu)} games; sum z^2 = {chi:.1f} on ~{sum(1 for d in days if len(byday.get(d,[]))>=5)-1} df (expect ~df if no slate shock)')
open('research/web_scout/scout241_yes_no_side.out.txt','w').write('\n'.join(out)+'\n')

