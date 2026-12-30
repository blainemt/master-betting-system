"""Grade every ladder rung on both sides using lake box scores / schedules. Pre-holdout slates only (<2026-12-28).
Outputs research/creative/work/rungs_graded.parquet with one row per (ticker, side)."""
import pandas as pd, numpy as np, re, unicodedata, json, glob, os
def norm(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return ''
    s=unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
L=pd.read_parquet('research/creative/work/ladder_latest.parquet')
L=L[L.slate<'2026-12-28'].copy()
nba=pd.read_parquet('research/creative/work/nba_box.parquet')
nhl=pd.read_parquet('research/creative/work/nhl_box.parquet')
nbas=pd.read_parquet('research/creative/work/nba_sched.parquet')
nhls=pd.read_parquet('research/creative/work/nhl_sched.parquet')
nfl=pd.read_parquet('research/creative/work/nfl_box.parquet')
nflg=pd.read_parquet('research/creative/work/nfl_games.parquet')

# ---------- NBA team scores
nba_g=nbas.set_index('game_id')
# ---------- NHL mapping espn id -> nhl game id via scoreboard files
mp={}
for f in glob.glob('research/autopsy/work/espn/sb_nhl_2026*.json'):
    d=json.load(open(f))
    for e in d.get('events',[]):
        comp=e['competitions'][0]
        t={c['homeAway']:c['team']['abbreviation'] for c in comp['competitors']}
        mp[e['id']]=(e['date'], t.get('home'), t.get('away'))
ALIAS={'TB':'TBL','NJ':'NJD','LA':'LAK','SJ':'SJS','UTAH':'UTA'}
def al(x): return ALIAS.get(x,x)
nhls=nhls.copy(); nhls['t']=pd.to_datetime(nhls.game_time, utc=True, format='ISO8601')
espn2nhl={}
for eid,(dt,h,a) in mp.items():
    tt=pd.to_datetime(dt, utc=True)
    m=nhls[(nhls.t==tt)&(nhls.home.map(al)==al(h))]
    if len(m)==0:
        m=nhls[(nhls.t==tt)&(nhls.home.map(al)==al(h))]
    if len(m)>=1: espn2nhl[eid]=m.game_id.iloc[0]
nhl_events=L[L.league=='nhl'].event_id.unique()
print('nhl events', len(nhl_events), 'mapped', sum(e in espn2nhl for e in nhl_events))
nhl_g=nhls.set_index('game_id')

# ---------- NFL
nfl['pn']=nfl.athlete_name.map(norm)
nflg_by_espn=nflg.set_index('game_id')

# prior minutes features (NBA) from games strictly before
nba['gd']=pd.to_datetime(nba.game_date)
nba_sorted=nba.sort_values('gd')

rows=[]
STATCOL={('nba','prop_pts'):'points',('nba','prop_reb'):'rebounds',('nba','prop_ast'):'assists',('nba','prop_3pt'):'threes',('nba','prop_pra'):'pra',
         ('nhl','prop_pts'):'points',('nhl','prop_goal'):'goals',
         ('nfl','prop_recyds'):'receivingYards',('nfl','prop_rshyds'):'rushingYards',('nfl','prop_passyds'):'passingYards',('nfl','prop_rec'):'receptions'}
nba_idx={(g,p):i for i,(g,p) in enumerate(zip(nba.game_id,nba.pn))}
nhl=nhl.copy(); nhl['last']=nhl.player_name.map(lambda s: norm(str(s).split('. ',1)[-1])); nhl['fi']=nhl.player_name.str[0].str.lower()
nhl_by_game={g:df for g,df in nhl.groupby('game_id')}
nfl_by_game={g:df for g,df in nfl.groupby('game_id')}

def team_from_subj(subj, game_code):
    # subj starts with team code
    return subj

out=[]
for r in L.itertuples():
    rec=dict(ticker=r.ticker, league=r.league, slate=r.slate, event_id=r.event_id, series=r.series, mtype=r.mtype, prot=r.prot,
             player=r.player, pn=r.pn, game_code=r.game_code, subj=r.subj, yes_bid=r.yes_bid, yes_ask=r.yes_ask, no_bid=r.no_bid, no_ask=r.no_ask,
             fetch=r.fetch, start=r.start, k=None, actual=None, yes_win=None, played=None, minutes=None, starter=None, margin_team=None, blowout=None, status='ok')
    k=r.threshold if pd.notna(r.threshold) else None
    if r.mtype.startswith('prop'):
        k=float(r.threshold) if pd.notna(r.threshold) else float(r.ticker.split('-')[-1])
    elif r.mtype in ('total',):
        k=float(r.floor_strike) if pd.notna(r.floor_strike) else float(r.ticker.split('-')[-1])-0.5
    elif r.mtype=='spread':
        k=float(r.floor_strike)
    rec['k']=k
    actual=None
    if r.league=='nba':
        if r.event_id not in nba_g.index: rec['status']='no_game'; out.append(rec); continue
        g=nba_g.loc[r.event_id]
        if r.mtype.startswith('prop'):
            i=nba_idx.get((r.event_id,r.pn))
            if i is None:
                actual=0.0; rec['played']=False; rec['minutes']=0.0; rec['dnp']=True
            else:
                b=nba.iloc[i]
                played=bool(b.played)
                rec['played']=played; rec['minutes']=float(b.minutes) if pd.notna(b.minutes) else 0.0; rec['starter']=b.starter; rec['dnp']=not played
                actual=float(b[STATCOL[('nba',r.mtype)]]) if played else 0.0
                tm=b.team_score-b.opponent_team_score; rec['margin_team']=tm
        elif r.mtype=='total':
            actual=float(g.home_score+g.away_score)
        elif r.mtype=='spread':
            team=re.match(r'([A-Z]+)', r.subj).group(1)
            rec['team']=team
            NA={'NYK':'NY','GSW':'GS','SAS':'SA','NOP':'NO','UTA':'UTAH','WAS':'WSH'}
            t2=NA.get(team,team)
            if t2==g.home: m=g.home_score-g.away_score
            elif t2==g.away: m=g.away_score-g.home_score
            else: rec['status']='team_unmatched'; out.append(rec); continue
            actual=float(m)
    elif r.league=='nhl':
        nid=espn2nhl.get(r.event_id)
        if nid is None: rec['status']='no_game'; out.append(rec); continue
        g=nhl_g.loc[nid]
        if r.mtype.startswith('prop'):
            bg=nhl_by_game.get(nid)
            last=r.pn.split(' ')[-1]; fi=r.pn[:1]
            cand=bg[(bg.fi==fi)] if bg is not None else None
            hit=None
            if cand is not None:
                c2=cand[cand['last']==last]
                if len(c2)==0:
                    c2=cand[cand['last'].map(lambda s: s.replace(' ','')==r.pn.replace(' ','').replace(fi,'',1) or s in r.pn)]
                if len(c2)==1: hit=c2.iloc[0]
                elif len(c2)>1: hit=c2.iloc[0]
            if hit is None:
                actual=0.0; rec['played']=False; rec['dnp']=True
            else:
                rec['played']=True; rec['minutes']=str(hit.toi); rec['dnp']=False
                actual=float(hit[STATCOL[('nhl',r.mtype)]])
        elif r.mtype=='total':
            actual=float(g.home_score+g.away_score)
        elif r.mtype=='spread':
            team=re.match(r'([A-Z]+)', r.subj).group(1)
            rec['team']=team
            if al(team)==al(g.home): m=g.home_score-g.away_score
            elif al(team)==al(g.away): m=g.away_score-g.home_score
            else: rec['status']='team_unmatched'; out.append(rec); continue
            actual=float(m)
    elif r.league=='nfl':
        if r.event_id not in nflg_by_espn.index: rec['status']='no_game'; out.append(rec); continue
        g=nflg_by_espn.loc[r.event_id]
        if r.mtype.startswith('prop'):
            bg=nfl_by_game.get(r.event_id)
            hit=None
            if bg is not None:
                c2=bg[bg.pn==r.pn]
                if len(c2)==0:
                    # abbreviated 'N. Collins'
                    pass
                if len(c2)>=1:
                    col=STATCOL[('nfl',r.mtype)]
                    vals=c2[col].dropna()
                    hit=float(vals.max()) if len(vals) else 0.0
            if hit is None:
                actual=0.0; rec['played']=False; rec['dnp']=True
            else:
                actual=hit; rec['played']=True; rec['dnp']=False
        elif r.mtype=='total':
            actual=float(g.home_score+g.away_score)
        elif r.mtype=='spread':
            team=re.match(r'([A-Z]+)', r.subj).group(1)
            rec['team']=team
            NFLA={'LAR':'LA','JAC':'JAX','WSH':'WAS'}
            t2=NFLA.get(team,team)
            if t2==g.home_team: m=g.home_score-g.away_score
            elif t2==g.away_team: m=g.away_score-g.home_score
            else: rec['status']='team_unmatched:'+team; out.append(rec); continue
            actual=float(m)
    rec['actual']=actual
    if actual is not None:
        rec['yes_win']=bool(actual>=k) if r.mtype.startswith('prop') else bool(actual>k)
    out.append(rec)
G=pd.DataFrame(out)
print(G.status.value_counts())
print(G[G.status!='ok'].groupby(['league','mtype','status']).size())
G['minutes']=G['minutes'].astype(str)
G.to_parquet('research/creative/work/rungs_graded_raw.parquet')
