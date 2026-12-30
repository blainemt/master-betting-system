import pandas as pd, numpy as np, re, unicodedata, duckdb
def norm(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return ''
    s=unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
S=pd.read_parquet('research/creative/work/sides_base.parquet')
NBA_TEAMS=['ATL','BOS','BKN','CHA','CHI','CLE','DAL','DEN','DET','GSW','HOU','IND','LAC','LAL','MEM','MIA','MIL','MIN','NOP','NYK','OKC','ORL','PHI','PHX','POR','SAC','SAS','TOR','UTA','WAS']
def team_of(r):
    if not str(r.mtype).startswith('prop'): return None
    s=r.subj
    cands=[t for t in NBA_TEAMS if s.startswith(t)] if r.league=='nba' else []
    if cands: return max(cands,key=len)
    return s[:3]
S['pteam']=S.apply(team_of, axis=1)

# ---------- model forecasts (latest lock before start)
f=pd.read_parquet('research/creative/work/forecasts.parquet')
f['lock']=pd.to_datetime(f.locked_at, utc=True, format='ISO8601')
f['start_']=pd.to_datetime(f.start_utc, utc=True, format='ISO8601')
f=f[f.lock < f.start_]
f['pn']=f.player.map(norm)
MM={('nba','prop_pts'):['nba_points_v2','nba_points'],('nba','prop_reb'):['nba_rebounds_v2','nba_rebounds'],('nba','prop_ast'):['nba_assists_v2','nba_assists'],
    ('nba','prop_3pt'):['nba_threes_v2','nba_threes'],('nhl','prop_pts'):['nhl_points_v2'],
    ('nfl','prop_recyds'):['nfl_wr_yds_v2','nfl_wr_yds'],('nfl','prop_rec'):['nfl_wr_rec'],('nfl','prop_rshyds'):['nfl_rb_rush_yds_v2'],('nfl','prop_passyds'):['nfl_qb_yds_v2']}
f['event_id']=f.event_id.astype(str)
f=f.sort_values('lock')
S['model_mean']=np.nan; S['model_line']=np.nan; S['model_prob']=np.nan; S['model_name']=None
for (lg,mt),models in MM.items():
    for pr,mn in enumerate(models):
        ff=f[f.model==mn].groupby(['event_id','pn']).tail(1).set_index(['event_id','pn'])
        idx=S.index[(S.league==lg)&(S.mtype==mt)&S.model_mean.isna()]
        keys=list(zip(S.loc[idx,'event_id'].astype(str), S.loc[idx,'pn']))
        for i,kk in zip(idx,keys):
            if kk in ff.index:
                row=ff.loc[kk]
                S.at[i,'model_mean']=row['mean']; S.at[i,'model_line']=row['line']; S.at[i,'model_prob']=row['prob']; S.at[i,'model_name']=mn

# ---------- NBA baseline from prior games (player history), minutes
nba=pd.read_parquet('research/creative/work/nba_box.parquet')
nba['gd']=pd.to_datetime(nba.game_date)
nba=nba.sort_values('gd')
nba['played']=(nba.minutes.fillna(0)>0)
feat={}
for r in S[S.league=='nba'].drop_duplicates('grp').itertuples():
    pass
# game dates
S['gdate']=pd.to_datetime(S.start, utc=True).dt.tz_convert('America/Los_Angeles').dt.tz_localize(None).dt.normalize()
nba_pl=nba[nba.played]
def hist_feats(pn, team, gdate, stat):
    h=nba_pl[(nba_pl.pn==pn)&(nba_pl.gd<gdate)]
    if len(h)==0: return None
    l10=h.tail(10); l5=h.tail(5)
    out=dict(b_n=len(h), b_mean=h[stat].mean() if stat in h else np.nan, b_l10=l10[stat].mean() if stat in h else np.nan,
             b_sd=l10[stat].std() if stat in h else np.nan,
             min_l5=l5.minutes.mean(), min_l10=l10.minutes.mean(), min_sd=l10.minutes.std(), start_rate=l10.starter.astype(float).mean(),
             min_last=h.minutes.iloc[-1])
    # team games since player's last game -> missed games
    tg=nba[(nba.team==team)&(nba.gd<gdate)].gd.drop_duplicates().sort_values()
    out['team_games_since']=int((tg>h.gd.iloc[-1]).sum())
    # teammates: players on team with >=20 min avg who missed last game? skip
    return out
STAT={'prop_pts':'points','prop_reb':'rebounds','prop_ast':'assists','prop_3pt':'threes','prop_pra':'pra'}
rows=[]
for r in S[(S.league=='nba')&S.mtype.str.startswith('prop')].drop_duplicates('grp').itertuples():
    ft=hist_feats(r.pn, r.pteam, r.gdate, STAT[r.mtype]) or {}
    ft['grp']=r.grp; rows.append(ft)
Fb=pd.DataFrame(rows)
S=S.merge(Fb,on='grp',how='left')

# ---------- NHL baseline
nhl=pd.read_parquet('research/creative/work/nhl_box.parquet')
nhl['gd']=pd.to_datetime(nhl.game_date)
nhl['last']=nhl.player_name.map(lambda s: norm(str(s).split('. ',1)[-1])); nhl['fi']=nhl.player_name.str[0].str.lower()
def toi_min(x):
    try:
        m,s=str(x).split(':'); return int(m)+int(s)/60
    except: return np.nan
nhl['toi_min']=nhl.toi.map(toi_min)
rows=[]
for r in S[(S.league=='nhl')&S.mtype.str.startswith('prop')].drop_duplicates('grp').itertuples():
    last=r.pn.split(' ')[-1]
    h=nhl[(nhl.fi==r.pn[:1])&(nhl.gd<r.gdate)]
    h=h[h['last']==last]
    if len(h)==0:
        h2=nhl[(nhl.fi==r.pn[:1])&(nhl.gd<r.gdate)]
        h2=h2[h2['last'].map(lambda s: s in r.pn)]
        h=h2
    ft={'grp':r.grp}
    if len(h):
        h=h.sort_values('gd'); l10=h.tail(10)
        st='points' if r.mtype=='prop_pts' else 'goals'
        ft.update(b_n=len(h), b_mean=h[st].mean(), b_l10=l10[st].mean(), b_sd=l10[st].std(), min_l5=h.tail(5).toi_min.mean(), min_l10=l10.toi_min.mean(), min_sd=l10.toi_min.std())
    rows.append(ft)
S=S.merge(pd.DataFrame(rows), on='grp', how='left', suffixes=('','_nhl'))
for c in ['b_n','b_mean','b_l10','b_sd','min_l5','min_l10','min_sd']:
    if c+'_nhl' in S: S[c]=S[c].fillna(S[c+'_nhl']); S=S.drop(columns=[c+'_nhl'])

# ---------- NFL baseline
nfl=pd.read_parquet('research/creative/work/nfl_box.parquet')
nfl['pn']=nfl.athlete_name.map(norm)
nflg=pd.read_parquet('research/creative/work/nfl_games.parquet')
wk=nflg.set_index('game_id')
NS={'prop_recyds':'receivingYards','prop_rec':'receptions','prop_rshyds':'rushingYards','prop_passyds':'passingYards'}
rows=[]
for r in S[(S.league=='nfl')&S.mtype.str.startswith('prop')].drop_duplicates('grp').itertuples():
    w=wk.loc[r.event_id] if r.event_id in wk.index else None
    ft={'grp':r.grp}
    h=nfl[(nfl.pn==r.pn)&(nfl.week<16)]
    col=NS[r.mtype]
    h=h[h[col].notna()]
    if len(h):
        h=h.sort_values('week'); l5=h.tail(5)
        ft.update(b_n=len(h), b_mean=h[col].mean(), b_l10=h.tail(10)[col].mean(), b_sd=h.tail(10)[col].std())
    rows.append(ft)
S=S.merge(pd.DataFrame(rows), on='grp', how='left', suffixes=('','_nfl'))
for c in ['b_n','b_mean','b_l10','b_sd']:
    if c+'_nfl' in S: S[c]=S[c].fillna(S[c+'_nfl']); S=S.drop(columns=[c+'_nfl'])

# ---------- sharp book consensus main line (close) for NBA props
c=duckdb.connect()
b=c.sql("""select sport, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, player, point, price
 from 'data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet' where market in ('player_points','player_rebounds','player_assists','player_threes')""").df()
b['pn']=b.player.map(norm)
b['cd']=(pd.to_datetime(b.commence_time, utc=True)-pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
SHARP=['pinnacle','circasports','betonlineag','draftkings','fanduel']
ov=b[b.outcome=='Over'].copy()
cons=ov.groupby(['cd','pn','market']).agg(book_line=('point','median'), n_books=('bookmaker','nunique')).reset_index()
sharp=ov[ov.bookmaker.isin(['circasports','betonlineag'])].groupby(['cd','pn','market']).point.median().rename('sharp_line').reset_index()
cons=cons.merge(sharp,on=['cd','pn','market'],how='left')
BM={'prop_pts':'player_points','prop_reb':'player_rebounds','prop_ast':'player_assists','prop_3pt':'player_threes'}
S['bmarket']=S.mtype.map(BM)
S=S.merge(cons, left_on=['gdate','pn','bmarket'], right_on=['cd','pn','market'], how='left')
S.to_parquet('research/creative/work/sides.parquet')
g=S.drop_duplicates('grp')
print(g.groupby(['league','mtype']).agg(groups=('grp','size'), model=('model_mean','count'), base=('b_mean','count'), book=('book_line','count'), sharp=('sharp_line','count')).to_string())
