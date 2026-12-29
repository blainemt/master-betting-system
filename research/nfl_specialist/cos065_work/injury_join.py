import pandas as pd, numpy as np, sqlite3, re, unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r"[^a-z ]","",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",s); return " ".join(s.split())
U=pd.read_pickle('/tmp/cos065_U2.pkl')
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True)
N=pd.read_sql("select player,status,first_seen from news_log where lower(league)='nfl' and kind='injury'",c)
N['k']=N.player.map(norm); N['fs']=pd.to_datetime(N.first_seen,utc=True,format='mixed')
Gm=pd.read_csv('data/raw/nfl_games.csv'); Gm=Gm[Gm.season==2026][['game_id','gameday','gametime']]
U=U.merge(Gm,on='game_id',how='left')
# kickoff ET -> UTC
k=pd.to_datetime(U.gameday+' '+U.gametime.fillna('13:00'),errors='coerce')
U['kick_utc']=k.dt.tz_localize('America/New_York',ambiguous='NaT',nonexistent='NaT').dt.tz_convert('UTC')
U['k']=U.player.map(norm)
Ng={kk:g.sort_values('fs') for kk,g in N.groupby('k')}
def tag(r):
    g=Ng.get(r.k)
    if g is None or pd.isna(r.kick_utc): return None
    cut=r.kick_utc-pd.Timedelta(minutes=5)
    gg=g[(g.fs<cut)&(g.fs>cut-pd.Timedelta(days=6))]
    return gg.status.iloc[-1] if len(gg) else None
U['inj_pre']=U.apply(tag,axis=1)
print(U.inj_pre.value_counts(dropna=False))
U.to_pickle('/tmp/cos065_U3.pkl')
