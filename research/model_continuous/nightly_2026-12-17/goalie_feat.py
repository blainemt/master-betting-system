"""Build skater-game rows with opposing starter goalie features (strictly prior games). Per prereg 365471d31."""
import json,gzip,collections,numpy as np,pandas as pd
G=[]
for s in (2023,2024,2025,2026):
    for g in json.load(gzip.open(f'nhl/box_{s}.json.gz','rt')):g['season']=s;G.append(g)
G.sort(key=lambda g:(g['start'],g['id']))
def toi(t):
    try:m,s=t.split(':');return int(m)+int(s)/60
    except Exception:return 0.
gsa=collections.Counter();gsv=collections.Counter();LSA=0;LSV=0
starts=collections.Counter();teamgames=collections.Counter()
ps=collections.defaultdict(lambda:[0,0]) # (season,pid)->[pts,gp]
posmean={}  # season -> {F:(pts,gp),D:...}
posacc=collections.defaultdict(lambda:[0,0])
rows=[]
for g in G:
    s=g['season'];LG=LSV/LSA if LSA else .905
    st={side:[x for x in g['g'] if x[3] and x[0]==side] for side in ('home','away')}
    feat={}
    for side in ('home','away'):
        team=g[side]
        if st[side]:
            pid=st[side][0][1];sh=(gsv[pid]+1500*LG)/(gsa[pid]+1500);GQ=100*(sh-LG)
            tg=teamgames[(s,team)];BK=int(tg>=5 and starts[(s,team,pid)]/tg<.5)
        else:GQ=np.nan;BK=0;pid=None
        feat[side]=(GQ,BK,pid)
    for x in g['sk']:
        side,pid,name,pos,go,a,pts,t,sog=x
        if toi(t)<=0 or pts is None:continue
        P,GP=ps[(s,pid)];grp='D' if pos=='D' else 'F'
        prv=ps.get((s-1,pid))
        if prv and prv[1]>=20:pr=prv[0]/prv[1]
        else:
            acc=posacc[(s-1,grp)] if posacc[(s-1,grp)][1]>0 else posacc[(s,grp)]
            pr=acc[0]/acc[1] if acc[1] else (.6 if grp=='F' else .35)
        if GP>=5:
            opp='away' if side=='home' else 'home';GQ,BK,gid_=feat[opp]
            rows.append(dict(season=s,game=g['id'],date=g['date'],start=g['start'],team=g[side],opp=g[opp],pid=pid,name=name,grp=grp,y=pts,lam0=(P+10*pr)/(GP+10),GQ=GQ,BK=BK,opp_goalie=gid_))
    # update after game
    for x in g['sk']:
        side,pid,name,pos,go,a,pts,t,sog=x
        if toi(t)>0 and pts is not None:
            ps[(s,pid)][0]+=pts;ps[(s,pid)][1]+=1;grp='D' if pos=='D' else 'F';posacc[(s,grp)][0]+=pts;posacc[(s,grp)][1]+=1
    for side in ('home','away'):
        team=g[side];teamgames[(s,team)]+=1
        if st[side]:starts[(s,team,st[side][0][1])]+=1
        for x in g['g']:
            if x[5] is not None and x[6] is not None:gsa[x[1]]+=x[5];gsv[x[1]]+=x[6];LSA+=x[5];LSV+=x[6]
D=pd.DataFrame(rows);D.to_csv('nhl/skater_rows.csv.gz',index=False,compression='gzip')
print(D.groupby('season').agg(n=('y','size'),games=('game','nunique'),pts=('y','mean'),lam0=('lam0','mean'),GQ=('GQ','mean'),GQsd=('GQ','std'),BK=('BK','mean'),GQna=('GQ',lambda v:v.isna().sum())))
