#!/usr/bin/env python3
"""Quick read-only tests of 3 literature-derived hypotheses on existing last-pregame Kalshi ladder legs
(research/grok_work/edge_hunt_2026-11-22/legs_{nfl,nba,nhl}.json; built read-only from snapshots.db + public settlement).
No DB writes, no orders. Cluster bootstrap by game. Two-sided tests.
T1 YES/over bias: r = hit_yes - mid_yes per rung (mid from YES ask and 1-NO ask). Also FLB slope r ~ (mid-0.5).
T2 Primetime (national-TV) over bias, NFL: diff in mean r, primetime (kickoff >= 00:00Z) minus day games.
T3 Liquidity: longshot-side residual in tails (mid<=0.15 or >=0.85) by displayed YES-ask size tercile.
"""
import json, random, statistics as st, collections, math
SRC='/workspace/master-betting/research/grok_work/edge_hunt_2026-11-22/legs_%s.json'
FEE=lambda p:0.07*p*(1-p)
random.seed(20261122)
def rungs(lg):
    d=json.load(open(SRC%lg)); by=collections.defaultdict(dict)
    for x in d: by[x['ticker']][x['side']]=x
    out=[]
    for tk,s in by.items():
        if 'YES' not in s or 'NO' not in s: continue
        y,n=s['YES'],s['NO']
        if n['mins_before']>360: continue           # pregame within 6h only
        sp=y['ask']+n['ask']-1
        if sp<0 or sp>0.10: continue                # need a tight two-sided quote
        mid=(y['ask']+1-n['ask'])/2
        g=y['event'].split('-')[1]
        out.append(dict(lg=lg,game=g,mk=y['market'],prop=y['market'].startswith('PROP'),mid=mid,ya=y['ask'],na=n['ask'],
                        hit=y['hit'],size=y['size'] or 0.0,start=y['start'],r=y['hit']-mid))
    return out
def cboot(rows,f,B=2000):
    gs=collections.defaultdict(list)
    for r in rows: gs[r['game']].append(r)
    keys=list(gs); est=f(rows); bs=[]
    for _ in range(B):
        s=[r for k in random.choices(keys,k=len(keys)) for r in gs[k]]
        try: bs.append(f(s))
        except Exception: pass
    bs.sort(); lo,hi=bs[int(.025*len(bs))],bs[int(.975*len(bs))]
    p=2*min(sum(b<=0 for b in bs),sum(b>=0 for b in bs))/len(bs)
    return est,lo,hi,p,len(keys)
mean_r=lambda rs: st.fmean(r['r'] for r in rs)
def slope(rs):
    xs=[r['mid']-.5 for r in rs]; ys=[r['r'] for r in rs]; mx=st.fmean(xs); my=st.fmean(ys)
    return sum((a-mx)*(b-my) for a,b in zip(xs,ys))/sum((a-mx)**2 for a in xs)
def roi(rs,side):
    tot=0;cost=0
    for r in rs:
        p=r['ya'] if side=='YES' else r['na']; c=p+FEE(p); h=r['hit'] if side=='YES' else 1-r['hit']
        tot+=h-c; cost+=c
    return tot/cost
fmt=lambda t:f"{t[0]*100:+.2f} pts [95% CI {t[1]*100:+.2f}, {t[2]*100:+.2f}] p={t[3]:.3f} games={t[4]}"
out=[]
P=lambda s:(print(s),out.append(s))
allr={lg:rungs(lg) for lg in ['nfl','nba','nhl']}
P('# Quick tests (read-only), run '+__import__('datetime').datetime.now().isoformat(timespec='minutes')+' PT')
P('\n## T1 YES/over bias on Kalshi ladders (r = hit_yes - mid_yes; negative = YES/over overpriced)')
for lg,rs in allr.items():
    for lab,sub in (('props',[r for r in rs if r['prop']]),('game lines',[r for r in rs if not r['prop']])):
        if len(sub)<200: continue
        P(f"- {lg} {lab}: n={len(sub)} mean r {fmt(cboot(sub,mean_r))}; FLB slope {fmt(cboot(sub,slope))} (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee {roi(sub,'YES')*100:+.1f}%, NO {roi(sub,'NO')*100:+.1f}%")
    for band in ((0,.15),(.15,.4),(.4,.6),(.6,.85),(.85,1.01)):
        sub=[r for r in rs if r['prop'] and band[0]<=r['mid']<band[1]]
        if len(sub)<100: continue
        P(f"    {lg} props mid {band[0]:.2f}-{band[1]:.2f}: n={len(sub)} mean r {fmt(cboot(sub,mean_r,1000))}; ROI YES {roi(sub,'YES')*100:+.1f}% NO {roi(sub,'NO')*100:+.1f}%")
P('\n## T2 NFL primetime (kickoff >= 00:00Z, i.e. TNF/SNF/MNF) minus daytime, mean r on props')
nfl=[r for r in allr['nfl'] if r['prop']]
isp=lambda r: r['start'][11:13] in ('00','01','02')
pt=[r for r in nfl if isp(r)]; day=[r for r in nfl if not isp(r)]
P(f"- primetime n={len(pt)} games={len({r['game'] for r in pt})} mean r {mean_r(pt)*100:+.2f}; day n={len(day)} mean r {mean_r(day)*100:+.2f}")
diff=lambda rs: mean_r([r for r in rs if isp(r)])-mean_r([r for r in rs if not isp(r)])
P(f"- difference (primetime - day): {fmt(cboot(nfl,diff))}")
P('\n## T3 Liquidity: longshot-side residual in tails by displayed YES-ask size tercile (positive = longshot hits MORE than mid)')
for lg,rs in allr.items():
    tails=[r for r in rs if r['prop'] and (r['mid']<=.15 or r['mid']>=.85)]
    for r in tails: r['rl']=r['r'] if r['mid']<=.15 else -r['r']
    tails.sort(key=lambda r:r['size']); k=len(tails)//3
    terc=[tails[:k],tails[k:2*k],tails[2*k:]]
    f=lambda rs: st.fmean(r['rl'] for r in rs)
    for i,t in enumerate(terc):
        P(f"- {lg} size tercile {i+1} (size {t[0]['size']:.0f}-{t[-1]['size']:.0f}): n={len(t)} longshot residual {fmt(cboot(t,f,1000))}")
    lowhigh=lambda rs: (lambda s: st.fmean(r['rl'] for r in s[:len(s)//3])-st.fmean(r['rl'] for r in s[2*len(s)//3:]))(sorted(rs,key=lambda r:r['size']))
    P(f"  {lg} low-minus-high tercile: {fmt(cboot(tails,lowhigh,1000))}")
open('QUICK_TESTS_RESULTS.md','w').write('\n'.join(out)+'\n')
