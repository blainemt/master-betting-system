"""Incremental, idempotent refresh of the NHL forward caches owned by the NHL Specialist.
  python3 research/nhl/refresh_forward.py [--since YYYY-MM-DD] [--dry-run]
Steps:
 1. NHL schedule (api-web.nhle.com/v1/schedule/<day>) from --since-10d (default 2026-12-08 -> from Nov 28) through yesterday (PT);
    a game counts as COMPLETED only if gameState is OFF/FINAL and gameType 2.
 2. Per-game goalie rows (api.nhle.com stats REST goalie/summary, isGame) for completed games -> goalie_features_cache/goalie_games_<season>.json
    merged by (gameId, playerId) key (new rows replace old; nothing duplicated).
 3. Per-game skater TOI split + skater summary (points/goals/assists/shots/ppGoals), same API, same completed-game filter
    -> goalie_features_cache/nhl_games.pkl, same 17-column schema as research/matchup_features/scratch_nhl_games.pkl
    (p2_role_nhl.g). History before the refresh window is seeded from that Matchup file (read-only).
 4. Rebuild goalie_features_cache/team_goalie_flags.pkl with goalie_flags.team_flags() (every flag uses games on strictly earlier
    dates, so adding completed games never changes an earlier row's flag).
Fallback (Dec 17 2026): api.nhle.com stats REST began returning HTTP 400 "Unsupported request (GAME_OR_PLAYER_ID/SEASON/GAME_TYPE)"
 for every filtered query. When it fails, rows are rebuilt from api-web.nhle.com/v1/gamecenter/<id>/boxscore (same completed-game filter):
 goalie rows carry the fields goalie_flags uses (+source='boxscore'); skater rows carry toi/pts/g/a/sog/ppg, but the boxscore has no
 EV/PP TOI split, so ev/pp/pp_share/ev_rank are NaN for those rows (honest missing, never imputed). Full names come from api-web rosters.
Leakage: no in-progress/pregame game is written. Schedule published pregame carries no outcome. Writes only under research/nhl/goalie_features_cache/ (git-ignored).
Strategy Lab consumers (read-only check): exp209_ledger_272.py and exp209_addendum1_ledger_280.py load team_goalie_flags.pkl (refreshed here),
but take player->team and pp_z from research/matchup_features/scratch_nhl_games.pkl via p2_role_nhl (another lane; not written by this script)."""
import argparse,json,sys,time,urllib.request,datetime,os
from pathlib import Path
import pandas as pd
H=Path(__file__).resolve().parent;C=H/'goalie_features_cache';C.mkdir(exist_ok=True)
M=H.parent/'matchup_features'
DONE={'OFF','FINAL'}
def jget(u):
    for k in range(4):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8.5.0'}),timeout=60))
        except Exception as e:
            if k==3:raise
            time.sleep(2*(k+1))
def atomic_json(obj,p):
    t=p.with_suffix(p.suffix+'.tmp');json.dump(obj,open(t,'w'));os.replace(t,p)
def atomic_pkl(df,p):
    t=p.with_suffix(p.suffix+'.tmp');df.to_pickle(t);os.replace(t,p)
def completed_games(start,end):
    out={};d=start
    while d<=end:
        s=jget(f'https://api-web.nhle.com/v1/schedule/{d.isoformat()}')
        for wk in s.get('gameWeek',[]):
            for g in wk.get('games',[]):
                if g.get('gameType')==2: out[int(g['id'])]=dict(date=wk['date'],state=g.get('gameState'))
        nxt=s.get('nextStartDate');d=datetime.date.fromisoformat(nxt) if nxt and datetime.date.fromisoformat(nxt)>d else d+datetime.timedelta(days=7)
    return {k:v for k,v in out.items() if v['state'] in DONE}
def stats_rows(report,ids):
    rows=[];ids=sorted(ids)
    for i in range(0,len(ids),40):
        chunk=ids[i:i+40];exp='gameId%20in%20('+'%2C'.join(map(str,chunk))+')';s=0
        while True:
            d=jget(f'https://api.nhle.com/stats/rest/en/{report}?isAggregate=false&isGame=true&start={s}&limit=500&sort=%5B%7B%22property%22:%22gameId%22,%22direction%22:%22ASC%22%7D,%7B%22property%22:%22playerId%22,%22direction%22:%22ASC%22%7D%5D&cayenneExp={exp}')['data']
            rows+=d;s+=len(d)
            if len(d)<100:break   # API caps a page at 100 rows
            time.sleep(.3)
    return rows
import urllib.error
_ROST={}
def full_names(team):
    if team not in _ROST:
        m={}
        try:
            d=jget(f'https://api-web.nhle.com/v1/roster/{team}/20262027')
            for grp in d.values():
                for p in grp:m[int(p['id'])]=f"{p['firstName']['default']} {p['lastName']['default']}"
        except Exception:pass
        _ROST[team]=m
    return _ROST[team]
def _sec(t):
    m,s=(t or '0:0').split(':');return int(m)*60+int(s)
def box_rows(comp):
    """Fallback: goalie + skater per-game rows from api-web boxscores (completed games only)."""
    G=[];S=[]
    for gid in sorted(comp):
        b=jget(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore');time.sleep(.2)
        if b.get('gameState') not in DONE:continue
        for side,opp,hr in (('awayTeam','homeTeam','R'),('homeTeam','awayTeam','H')):
            tm=b[side]['abbrev'];op=b[opp]['abbrev'];fn=full_names(tm);pg=b['playerByGameStats'][side]
            for g in pg.get('goalies',[]):
                toi=_sec(g.get('toi'))
                if toi<=0:continue
                G.append(dict(gameId=gid,gameDate=b['gameDate'],playerId=int(g['playerId']),goalieFullName=fn.get(int(g['playerId']),g['name']['default']),
                    teamAbbrev=tm,opponentTeamAbbrev=op,homeRoad=hr,gamesPlayed=1,gamesStarted=int(bool(g.get('starter'))),
                    shotsAgainst=g.get('shotsAgainst'),saves=g.get('saves'),goalsAgainst=g.get('goalsAgainst'),timeOnIce=toi,decision=g.get('decision'),source='boxscore'))
            for grp in ('forwards','defense'):
                for p in pg.get(grp,[]):
                    S.append(dict(gameId=gid,date=b['gameDate'],playerId=int(p['playerId']),name=fn.get(int(p['playerId']),p['name']['default']),team=tm,
                        positionCode=p.get('position'),toi=_sec(p.get('toi'))/60,pts=p.get('points'),g=p.get('goals'),a=p.get('assists'),sog=p.get('sog'),ppg=p.get('powerPlayGoals')))
    return G,S
def key(r):return (int(r['gameId']),int(r['playerId']))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--since',default='2026-12-08');ap.add_argument('--dry-run',action='store_true');a=ap.parse_args()
    today=datetime.date.today();since=datetime.date.fromisoformat(a.since);end=today   # include today; only OFF/FINAL games are kept
    win_start=since-datetime.timedelta(days=10)   # re-check the last 10 days so late-final games are picked up
    comp=completed_games(win_start,max(end,win_start))
    rep=dict(run_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),since=a.since,schedule_window=[win_start.isoformat(),max(end,win_start).isoformat()],completed_games_in_window=len(comp))
    # 2. goalies
    season='20262027';gf=C/f'goalie_games_{season}.json';old=json.load(open(gf)) if gf.exists() else []
    src='stats_rest';bs=None
    try:new=stats_rows('goalie/summary',comp)
    except urllib.error.HTTPError as e:
        src=f'boxscore_fallback (stats REST HTTP {e.code})';G,S=box_rows(comp);new=G;bs=S
    rep['source']=src
    newg={int(r['gameId']) for r in new}
    missing=sorted(set(comp)-newg)
    merged={key(r):r for r in old}
    for r in new:
        if bs is not None and key(r) in merged:continue   # fallback never overwrites existing stats-REST rows
        merged[key(r)]=r
    goal=list(merged.values())
    gd=pd.DataFrame(goal);rep['goalie_cache']=dict(rows_before=len(old),rows_after=len(goal),games_after=int(gd.gameId.nunique()),max_date=str(gd.gameDate.max()),completed_games_without_goalie_rows=missing)
    # 3. skater games
    nf=C/'nhl_games.pkl';seed=pd.read_pickle(nf) if nf.exists() else pd.read_pickle(M/'scratch_nhl_games.pkl')
    if bs is not None:
        toi=pd.DataFrame();t=pd.DataFrame(bs)
        if len(t):t=t[~t.gameId.isin(seed.gameId.unique())]   # only games missing from the cache
        if len(t):
            t['fwd']=t.positionCode.isin(['C','L','R']).astype(int)
            for c in ('ev','pp','pp_share','ev_rank'):t[c]=float('nan')
            t=t[['gameId','date','playerId','name','team','positionCode','fwd','toi','ev','pp','pp_share','ev_rank','pts','g','a','sog','ppg']]
            ng=pd.concat([seed[~seed.gameId.isin(t.gameId.unique())],t],ignore_index=True)
        else:ng=seed
    else:
        toi=pd.DataFrame(stats_rows('skater/timeonice',comp));summ=pd.DataFrame(stats_rows('skater/summary',comp))
    if bs is not None:pass
    elif len(toi):
        b=summ[['gameId','playerId','points','goals','assists','shots','ppGoals']].rename(columns={'points':'pts','goals':'g','assists':'a','shots':'sog','ppGoals':'ppg'})
        t=toi.merge(b,on=['gameId','playerId'],how='left')
        t['toi']=t.timeOnIce/60;t['ev']=t.evTimeOnIce/60;t['pp']=t.ppTimeOnIce/60
        tp=t.groupby(['gameId','teamAbbrev']).pp.transform('max');t['pp_share']=(t.pp/tp.where(tp>0)).fillna(0)
        t['fwd']=t.positionCode.isin(['C','L','R']).astype(int)
        t['ev_rank']=t.groupby(['gameId','teamAbbrev','fwd']).ev.rank(ascending=False,method='first')
        t=t.rename(columns={'gameDate':'date','skaterFullName':'name','teamAbbrev':'team'})
        t=t[['gameId','date','playerId','name','team','positionCode','fwd','toi','ev','pp','pp_share','ev_rank','pts','g','a','sog','ppg']]
        ng=pd.concat([seed[~seed.gameId.isin(t.gameId.unique())],t],ignore_index=True)
    else:ng=seed
    rep['nhl_games_cache']=dict(rows_before=len(seed),rows_after=len(ng),games_after=int(ng.gameId.nunique()),max_date=str(ng.date.max()),
        dates_added=sorted(set(ng.date)-set(seed.date)),pts_coverage_by_date={k:round(float(v),3) for k,v in ng[ng.date>='2026-12-05'].groupby('date').pts.apply(lambda s:s.notna().mean()).items()})
    if not a.dry_run:
        atomic_json(goal,gf);atomic_pkl(ng,nf)
        sys.path.insert(0,str(H));import goalie_flags as GF
        f,_=GF.team_flags();atomic_pkl(f,C/'team_goalie_flags.pkl')
        rep['team_goalie_flags']=dict(team_games=len(f),games=int(f.gameId.nunique()),max_date=str(f.date.max().date()))
    rep['dry_run']=a.dry_run;print(json.dumps(rep,indent=1,default=str))
if __name__=='__main__':main()
