import pandas as pd, numpy as np, re, unicodedata
D=pd.read_pickle('/tmp/cos065_combo2.pkl').drop(columns=[],errors='ignore')
R=pd.read_csv('/workspace/nfl_cos050_051/raw/roster_weekly_2026.csv',low_memory=False).dropna(subset=['gsis_id'])
def clean(s): return unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()
TMAP={'LA':'LAR','JAX':'JAC','WAS':'WAS'}
m={}
for r in R.itertuples():
    if pd.isna(r.jersey_number): continue
    team=TMAP.get(r.team,r.team); j=int(r.jersey_number)
    ln=re.sub('[^A-Z]','',clean(r.last_name))
    for fn in {clean(r.first_name), clean(r.football_name) if isinstance(r.football_name,str) else '', clean(r.full_name).split(' ')[0]}:
        if fn: m.setdefault(f'{team}{fn[:1]}{ln}{j}',set()).add((r.gsis_id,r.full_name,r.position))
        if len(fn)>1: m.setdefault(f'{team}{fn[:2]}{ln}{j}',set()).add((r.gsis_id,r.full_name,r.position))
prop=~D.mtype.isin(['spread','moneyline','total','team_total'])
def mp(r):
    if not prop[r.name] or not isinstance(r.code,str): return pd.Series(dict(gsis=None,pname=None,pos=None,nmatch=0))
    c=m.get(r.code,set())
    if len(c)>1 and isinstance(r.player_placed,str):
        cc={x for x in c if clean(x[1]).replace('.','')[:3]==clean(r.player_placed).replace('.','')[:3]}
        if len(cc)==1: c=cc
    if len(c)==1:
        g,n,p=list(c)[0]; return pd.Series(dict(gsis=g,pname=n,pos=p,nmatch=1))
    return pd.Series(dict(gsis=None,pname=None,pos=None,nmatch=len(c)))
D=pd.concat([D,D.apply(mp,axis=1)],axis=1)
print('prop legs',prop.sum(),'mapped',D[prop].gsis.notna().sum(),'ambig',(D[prop].nmatch>1).sum())
U=D[prop & D.gsis.isna()][['ticker','code','player_placed','nmatch']].drop_duplicates('code')
print(len(U)); print(U.to_string())
D.to_pickle('/tmp/cos065_combo3.pkl')
