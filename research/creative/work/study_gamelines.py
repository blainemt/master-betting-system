import sys, json, glob, sqlite3; sys.path.insert(0,'research/creative/work')
from common import *
S=load()
G=S[S.mtype.isin(['spread','total'])].copy()
sims={}
for f in glob.glob('data/model_gate_cache/gamelines_*.json'):
    lg=f.split('gamelines_')[1].split('_')[0]
    d=json.load(open(f))
    for key,gm in d.get('games',{}).items():
        smp=np.array(gm.get('samples',[]), dtype=float)
        if len(smp): sims[(lg,str(gm.get('espn_id')))]=dict(smp=smp, home=gm['home'].get('kalshi'), away=gm['away'].get('kalshi'))
c=sqlite3.connect('file:data/game_lines.db?mode=ro',uri=True); c.execute('PRAGMA query_only=ON')
cl=pd.read_sql_query("select sport, game_date, event_key, home, away, market, line, fetched_at from game_lines where game_date>='2026-12-20' and game_date<='2026-12-27' and market in ('spread','total')", c)
cl['fetched']=pd.to_datetime(cl.fetched_at, utc=True, format='ISO8601')
# event start times
ev=G.drop_duplicates('event_id')[['event_id','league','start','game_code']].copy()
# map DK event to kalshi event via date + team names
names={}
import duckdb
d=duckdb.connect()
for lg,q in [('nba',"select distinct home_abbreviation ab, home_display_name nm from 'data/lake/sport=nba/table=schedule/season=2027/*.parquet'"),
             ('nhl',"select distinct home_team_abbr ab, home_team_name nm from 'data/lake/sport=nhl/table=schedule/season=2027/*.parquet'")]:
    t=d.sql(q).df()
    for r in t.itertuples(): names[(lg, r.nm.lower().replace(' ',''))]=r.ab
nflg=pd.read_parquet('research/creative/work/nfl_games.parquet')
# NFL DK names
def key_teams(ek):
    try:
        rest=ek.split(':',2)[2]; a,h=rest.split('@'); return a,h
    except: return None,None
cl[['a','h']]=cl.event_key.apply(lambda ek: pd.Series(key_teams(ek)))
# build per (league, date, home_ab, away_ab) closing lines using last fetch
out=[]
for r in cl.itertuples():
    lg=r.sport.lower()
    if lg=='nfl':
        continue
    h=names.get((lg,r.h)); a=names.get((lg,r.a))
    out.append((lg, r.game_date, h, a, r.market, r.line, r.fetched, r.h, r.a))
C=pd.DataFrame(out, columns=['league','game_date','home_ab','away_ab','market','line','fetched','h','a'])
print(C.home_ab.isna().mean(), C[C.home_ab.isna()][['league','h']].drop_duplicates().head(10))
C=C.dropna(subset=['home_ab'])
C=C.sort_values('fetched').groupby(['league','game_date','home_ab','away_ab','market']).tail(1)
# attach to kalshi events: event -> home/away from schedules
nbas=pd.read_parquet('research/creative/work/nba_sched.parquet'); nhls=pd.read_parquet('research/creative/work/nhl_sched.parquet')
