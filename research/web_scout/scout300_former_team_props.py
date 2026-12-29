import pandas as pd, numpy as np
FILES=['nba_points','nba_rebounds','nba_assists','nba_threes','nhl_sog','nhl_points']
def cse(df):
    r=df.y-df.market_p
    g=df.assign(r=r).groupby('gid').r.sum()
    n=len(df)
    return r.mean(), np.sqrt((g**2).sum())/n if n>1 else np.nan, n, df.gid.nunique()
out=[]
for f in FILES:
    d=pd.read_pickle(f'data/projection_cache/{f}_scored.pkl')
    if not {'team','opp','pid','gid'}.issubset(d.columns):
        print(f,'missing cols',[c for c in ['team','opp','pid','gid'] if c not in d.columns]); continue
    d=d.dropna(subset=['team','y','market_p']).copy()
    d['date']=pd.to_datetime(d.date)
    d['team']=d.team.astype(str)
    gt=d.groupby('gid').team.agg(lambda s: sorted(set(s)))
    d['opp']=[next((t for t in gt[g] if t!=tm), None) for g,tm in zip(d.gid,d.team)]
    print(f, 'rows with opp found', d.opp.notna().mean().round(3))
    # team history per player from all rows (props) of any prior date
    hist=d[['pid','date','team']].drop_duplicates().sort_values('date')
    first={}  # (pid,team)-> first date seen
    last={}
    for p,dt,t in hist.itertuples(index=False):
        first.setdefault((p,t),dt); last[(p,t)]=dt
    teams_by_pid={}
    for (p,t),dt in first.items(): teams_by_pid.setdefault(p,[]).append((t,dt))
    def former(row):
        for t,dt in teams_by_pid.get(row.pid,[]):
            if t!=row.team and t==row.opp and last[(row.pid,t)]<row.date: return True
        return False
    d['former']=[former(r) for r in d[['pid','team','opp','date']].itertuples(index=False)]
    # days since leaving (last date with old team)
    def since(row):
        if not row.former: return np.nan
        return (row.date-last[(row.pid,row.opp)]).days
    d['since']=[since(r) for r in d[['pid','opp','date','former']].itertuples(index=False)]
    base=cse(d[~d.former]); fm=cse(d[d.former])
    print(f"{f}: base rm {base[0]:+.4f} (se {base[1]:.4f}, n={base[2]}) | former-team rm {fm[0]:+.4f} (se {fm[1]:.4f}, n={fm[2]}, games {fm[3]}, players {d[d.former].pid.nunique()})")
    if d.former.sum()>=40:
        x=d[d.former]
        for lab,m in [('away (at old arena)',x.home==0),('home',x.home==1),('<=365d since leaving',x.since<=365),('>365d',x.since>365)]:
            s=cse(x[m]); print(f"   {lab}: rm {s[0]:+.4f} (se {s[1]:.4f}, n={s[2]})")
        # >=0.80 side legs: over legs with market_p>=0.8 or under legs with 1-market_p>=0.8 -- report count only
        hi=x[(x.market_p>=0.7)|(x.market_p<=0.3)]
        print(f"   legs with either side >=0.70: n={len(hi)}")
    out.append(d.assign(file=f)[['file','gid','pid','date','former','y','market_p']])
a=pd.concat(out)
nba=a[a.file.str.startswith('nba')]
s0=cse(nba[~nba.former]); s1=cse(nba[nba.former])
print(f"NBA pooled: base {s0[0]:+.4f} (se {s0[1]:.4f}, n={s0[2]}) former {s1[0]:+.4f} (se {s1[1]:.4f}, n={s1[2]}) diff {s1[0]-s0[0]:+.4f}")
for yr in sorted(nba.date.dt.year.unique()):
    m=nba.date.dt.year==yr; s=cse(nba[m&nba.former]); print(f"   NBA former by calendar year {yr}: rm {s[0]:+.4f} (se {s[1]:.4f}, n={s[2]})")
