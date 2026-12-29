import pandas as pd, numpy as np, re, unicodedata
D=pd.read_pickle('/tmp/cos065_combo2.pkl')
R=pd.read_csv('/workspace/nfl_cos050_051/raw/roster_weekly_2026.csv',low_memory=False)
def clean(s): return unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()
def keys(r):
    team=r.team; j=int(r.jersey_number) if pd.notna(r.jersey_number) else None
    fi=clean(r.first_name)[:1]; ln=re.sub('[^A-Z]','',clean(r.last_name))
    out=set()
    if j is not None:
        out.add(f'{team}{fi}{ln}{j}')
    return out
R=R.dropna(subset=['gsis_id'])
m={}
for r in R.itertuples():
    for k in keys(r): m.setdefault(k,set()).add((r.gsis_id,r.full_name,r.position))
G=pd.read_csv('data/raw/nfl_games.csv'); G=G[G.season==2026].copy()
G['gd']=pd.to_datetime(G.gameday)
prop=~D.mtype.isin(['spread','moneyline','total','team_total'])
def mp(r):
    if not prop[r.name] or not isinstance(r.code,str): return pd.Series(dict(gsis=None,pname=None,pos=None,nmatch=0))
    c=m.get(r.code,set())
    # team alias check: code may use team abbr; if not found try
    if len(c)==1:
        g,n,p=list(c)[0]; return pd.Series(dict(gsis=g,pname=n,pos=p,nmatch=1))
    return pd.Series(dict(gsis=None,pname=None,pos=None,nmatch=len(c)))
D=pd.concat([D,D.apply(mp,axis=1)],axis=1)
print('prop legs',prop.sum(),'mapped',D[prop].gsis.notna().sum(),'ambig',(D[prop].nmatch>1).sum())
print(D[prop & D.gsis.isna()][['ticker','code','player_placed']].drop_duplicates('code').head(40).to_string())
# game mapping by date and teams
D['team_code']=None
def gm(r):
    d=r.dt; c=G[(G.gd-d).abs()<=pd.Timedelta(days=1)]
    for g in c.itertuples():
        a=g.away_team.replace('LA','LAR').replace('WAS','WSH') if False else g.away_team
        pass
    return None
D.to_pickle('/tmp/cos065_combo3.pkl')
