# scout-2026-12-16-375: SCH-P06 first on-disk test. Smooth normal(spread, sd) vs actual hit on NFL alt-spread legs in the 0.70-0.92 band, by rung (read-only, data/raw/nfl_games.csv)
import csv, math, collections
Phi=lambda z: 0.5*(1+math.erf(z/math.sqrt(2)))
G=[]
for x in csv.DictReader(open('data/raw/nfl_games.csv')):
    if x['game_type']!='REG' or not x['spread_line'] or x['result']=='': continue
    s=float(x['spread_line']); res=float(x['result'])
    if s==0: continue
    S=abs(s); M=res if s>0 else -res   # fav margin
    G.append((int(x['season']),S,M))
SD=12.7  # from scout373 2016-25 buckets (12.4-13.2)
def legs(rows):
    out=[]
    for yr,S,M in rows:
        for t in [k+0.5 for k in range(-25,26)]:
            pf=Phi((S-t)/SD)            # P(fav margin > t)
            if 0.70<=pf<=0.92: out.append(('fav>'+str(t), t, S, pf, 1 if M>t else 0))
            pd=1-pf                     # P(fav margin < t) = dog +t (t>0) leg
            if 0.70<=pd<=0.92: out.append(('fav<'+str(t), t, S, pd, 1 if M<t else 0))
    return out
for lab,(lo,hi) in {'2006-20':(2006,2020),'2021-26':(2021,2026)}.items():
    L=legs([g for g in G if lo<=g[0]<=hi])
    n=len(L); print(lab,'legs',n,'mean p',round(sum(l[3] for l in L)/n,4),'hit',round(sum(l[4] for l in L)/n,4))
    # key crossing: does the leg's cushion (between t and S) include 3 or 7?
    by=collections.defaultdict(list)
    for nm,t,S,p,h in L:
        side=nm[:4]
        lo_,hi_=sorted((t,S))
        keys=sum(1 for k in (3,7,10) if lo_<k<hi_ or lo_<-k<hi_)
        by[(side,'keys='+str(keys))].append(h-p)
    for k in sorted(by): v=by[k]; m=sum(v)/len(v); print('  ',k,'n',len(v),'hit-p',round(m,4))
    # specific rungs, fav side
    rb=collections.defaultdict(list)
    for nm,t,S,p,h in L:
        if nm.startswith('fav>') and t in (-6.5,-3.5,-2.5,0.5,1.5,2.5,3.5): rb[t].append(h-p)
    print('   fav>t by t',{t:(len(v),round(sum(v)/len(v),4)) for t,v in sorted(rb.items())})
