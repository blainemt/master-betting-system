"""Read cached public PBP; own outputs only. Sequential optional NFL fetch."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json,gzip,math,urllib.request,time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict,Counter
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';RAW=ROOT/'data/raw/matchup_E'
from engine.matchup.early_clinch import event_minute
PT=ZoneInfo('America/Los_Angeles')
def ptday(s):return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).date().isoformat()
def pid(x):return str(int(float(x))) if x is not None and str(x) not in ['nan','None',''] else ''
def clock(s):
    a=str(s).split(':');return float(a[0])+float(a[1])/60 if len(a)==2 else 0

def nba():
    from models.v2.nba_1q.data import inflate,extract
    paths={p.stem:p for p in (ROOT/'data/nba_factors/summary_slim').glob('*.json')}
    paths.update({p.stem:p for p in (ROOT/'data/raw/nba_v2/summary').glob('*.json')})
    paths.update({p.stem:p for p in (ROOT/'data/nba_1q/summary').glob('*.json')})
    paths.update({p.stem.removeprefix('nba_summary_'):p for p in RAW.glob('nba_summary_*.json')})
    result=[];audit=Counter()
    for p in paths.values():
        try:
            o=inflate(json.loads(p.read_text()));base=extract(o)
            # NBA franchise identity restriction: exclude All-Star/exhibition teams.
            if not base or any(not 1<=int(r['team_id'])<=30 for r in base):continue
            start=o['header']['competitions'][0]['date'];day=ptday(start);players={r['player_id']:r for r in base}
            vals=defaultdict(lambda:defaultdict(list));totals=defaultdict(lambda:defaultdict(float))
            for play in o.get('plays',[]):
                q=play.get('period',{}).get('number',0)
                if q<1:continue
                t=event_minute('nba',q,clock(play.get('clock',{}).get('displayValue','0:00')))
                ids=[str(a.get('athlete',{}).get('id')) for a in play.get('participants',[])];who=ids[0] if ids else ''
                typ=play.get('type',{}).get('text','');txt=play.get('text','').lower();points=int(play.get('scoreValue',0) or 0) if play.get('scoringPlay') else 0
                increments=[]
                if who in players:
                    if points:increments.append((who,'points',points))
                    if typ in ['Offensive Rebound','Defensive Rebound'] and 'team rebound' not in txt and 'deadball' not in txt:increments.append((who,'rebounds',1))
                    if points==3:increments.append((who,'threes',1))
                if points and 'assists)' in txt and len(ids)>1 and ids[1] in players:increments.append((ids[1],'assists',1))
                for who,stat,v in increments:
                    totals[who][stat]+=v;vals[who][stat].append([t,totals[who][stat]])
                    if stat in ['points','rebounds','assists']:
                        totals[who]['pra']+=v;vals[who]['pra'].append([t,totals[who]['pra']])
            good=all(totals[k]['points']==r['full_points'] for k,r in players.items())
            if not good:audit['points_game_mismatch']+=1;continue
            # Additional independent box totals for assists/threes.
            boxes={}
            for team in o['boxscore']['players']:
                for g in team.get('statistics',[])[:1]:
                    for a in g.get('athletes',[]):boxes[str(a['athlete']['id'])]=dict(zip(g.get('labels',[]),a.get('stats',[])))
            audit['games']+=1
            for stat in ['points','rebounds','assists','threes','pra']:
                expected={}
                for k,r in players.items():
                    b=boxes.get(k,{})
                    try:
                        ast=float(b['AST']);three=float(b['3PT'].split('-')[0])
                        expected[k]={'points':r['full_points'],'rebounds':r['full_rebounds'],'assists':ast,'threes':three,'pra':r['full_points']+r['full_rebounds']+ast}[stat]
                    except (KeyError,ValueError):expected[k]=None
                if any(expected[k] is None or totals[k][stat]!=expected[k] for k in players):audit[stat+'_market_game_mismatch']+=1;continue
                for k,r in players.items():
                    path=[[0.,0.]]+vals[k][stat]
                    cp=[next((v for t,v in reversed(path) if t<=c),0.) for c in [12,24,36]]
                    result.append(dict(sport='nba',game=str(o['header']['id']),date=day,start=start,player=k,name=r['player'],stat=stat,full=totals[k][stat],cp=cp,path=path,minutes=r['full_minutes'],starter=r['starter'],team=r['team']))
        except Exception as e:audit['error_'+type(e).__name__]+=1
    return result,dict(audit)

def nhl():
    result=[];audit=Counter()
    paths={p.name.split('.')[0]:p for p in (ROOT/'data/raw/nhl_pbp').glob('*.gz')}
    paths.update({p.stem.removeprefix('nhl_pbp_'):p for p in RAW.glob('nhl_pbp_*.json')})
    for p in paths.values():
        try:
            with (gzip.open(p,'rt') if p.suffix=='.gz' else p.open()) as f:o=json.load(f)
            if o.get('gameState') not in ['OFF','FINAL']:continue
            start=o['startTimeUTC'];day=ptday(start);game=str(o['id']);skaters={str(r['playerId']):r for r in o.get('rosterSpots',[]) if r['positionCode']!='G'}
            totals=defaultdict(lambda:defaultdict(float));paths=defaultdict(lambda:defaultdict(list))
            for play in o['plays']:
                if play.get('periodDescriptor',{}).get('periodType')=='SO':continue
                q=play['periodDescriptor']['number'];t=event_minute('nhl',q,clock(play.get('timeInPeriod','0:00')),postseason=str(o['id'])[4:6]=='03')
                d=play.get('details') or {};typ=play.get('typeDescKey');inc=[]
                if typ in ['shot-on-goal','goal']:inc.append((str(d.get('shootingPlayerId') or d.get('scoringPlayerId')),'shots',1))
                if typ=='goal':
                    for field in ['scoringPlayerId','assist1PlayerId','assist2PlayerId']:
                        if d.get(field):inc.append((str(d[field]),'points',1))
                for k,stat,v in inc:
                    totals[k][stat]+=v;paths[k][stat].append([t,totals[k][stat]])
            # Independent cached NHL boxes; no fabricated zeros for absent validation.
            bp=ROOT/'data/raw/nhl_box'/f'{game}.json'
            if not bp.exists():bp=RAW/f'nhl_box_{game}.json'
            if not bp.exists():audit['missing_box']+=1;continue
            box=json.loads(bp.read_text());ind={}
            for side in ['homeTeam','awayTeam']:
                for role in ['forwards','defense']:
                    for r in box.get('playerByGameStats',{}).get(side,{}).get(role,[]):ind[str(r['playerId'])]=r
            if not ind:audit['missing_box_skater_stats']+=1;continue
            audit['games']+=1
            for stat in ['shots','points']:
                def expected(r):return r.get('sog',0) if stat=='shots' else r.get('goals',0)+r.get('assists',0)
                if any(totals[k][stat]!=expected(r) for k,r in ind.items()):audit[stat+'_mismatch_game']+=1;continue
                for k,r in ind.items():
                    path=[[0.,0.]]+paths[k][stat];cp=[next((v for t,v in reversed(path) if t<=c),0.) for c in [20,40]];spot=skaters.get(k,{})
                    name=spot.get('firstName',{}).get('default','')+' '+spot.get('lastName',{}).get('default','')
                    result.append(dict(sport='nhl',game=game,date=day,start=start,player=k,name=name.strip(),stat=stat,full=totals[k][stat],cp=cp,path=path,minutes=clock(r.get('toi','0:00')),starter=None,team=str(spot.get('teamId',''))))
        except Exception as e:audit['error_'+type(e).__name__]+=1
    return result,dict(audit)

def fetch_nfl():
    RAW.mkdir(parents=True,exist_ok=True)
    for season in [2023,2024,2025,2026]:
        p=RAW/f'nfl_pbp_{season}.parquet'
        if p.exists():continue
        url=f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet'
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'matchup-research/1.0'})
            with urllib.request.urlopen(req,timeout=90) as r,p.with_suffix('.partial').open('wb') as f:
                while True:
                    b=r.read(1024*1024)
                    if not b:break
                    f.write(b)
            p.with_suffix('.partial').rename(p)
            (RAW/f'nfl_pbp_{season}.receipt.json').write_text(json.dumps(dict(url=url,downloaded=datetime.now().astimezone().isoformat(),bytes=p.stat().st_size)))
            print('cached',p.name,flush=True)
        except Exception as e:print('fetch blocked',season,str(e),flush=True)
        time.sleep(1.2)

def football(sport):
    import pyarrow.parquet as pq
    result=[];audit=Counter()
    # Independent CFB box/player dates; NFL nflverse game_date + scheduled kickoff.
    games={};boxes={};nfl_schedule={};snaps={}
    if sport=='nfl':
        from models.harness import norm_name
        for season in [2023,2024,2025,2026]:
            for r in pd.read_csv(ROOT/f'data/raw/nfl_v2/snap_counts_{season}.csv').to_dict('records'):
                if pd.notna(r.get('offense_pct')):
                    key=(str(r['game_id']),str(r['team']),norm_name(r['player']));snaps[key]=max(snaps.get(key,0),float(r['offense_pct']))
    if sport=='nfl':
        schedule=pd.read_csv(ROOT/'data/raw/nfl_games.csv').fillna('')
        nfl_schedule={r['game_id']:r for r in schedule.to_dict('records')}
        for season in [2023,2024,2025,2026]:
            for r in pd.read_csv(ROOT/f'data/raw/nfl_week_{season}.csv').fillna('').to_dict('records'):
                game=r.get('game_id')
                if not game:
                    game=next((g for g,v in nfl_schedule.items() if v['season']==r['season'] and v['week']==r['week'] and r.get('recent_team',r.get('team')) in [v['home_team'],v['away_team']]),None)
                if game:boxes[(str(game),str(r['player_id']))]=r
    if sport=='cfb':
        for s in (ROOT/'data/raw/cfb/games.jsonl').open():
            g=json.loads(s);games[str(g['event'])]=g
        for s in (ROOT/'data/raw/cfb/players.jsonl').open():
            r=json.loads(s);boxes[(str(r['event']),str(r['player_id']))]=r
    box_by_game=defaultdict(dict)
    for (bg,k),b in boxes.items():box_by_game[bg][k]=b
    for season in [2023,2024,2025,2026]:
        p=RAW/f'nfl_pbp_{season}.parquet' if sport=='nfl' else ROOT/f'data/raw/matchup_q/play_by_play_{season}.parquet'
        if not p.exists():continue
        names=pq.ParquetFile(p).schema_arrow.names
        cols=['game_id','play_id','game_play_number','game_date','qtr','period','time','clock.displayValue','play_type','play_type_nfl','penalty_no_play','play_deleted','two_point_attempt','two_point_conv_result','posteam','pos_team_id','rusher_player_id','rusher_player_name','passer_player_id','passer_player_name','receiver_player_id','receiver_player_name','rushing_yards','passing_yards','receiving_yards','yds_rushed','yds_receiving','complete_pass','completion','rush_attempt','rush','pass_attempt','pass','sack','yds_sacked','start_time','time_of_day']
        f=pq.read_table(p,columns=[c for c in cols if c in names]).to_pandas();f=f.where(pd.notna(f),None)
        for game,z in f.groupby('game_id',sort=False):
            game=pid(game) if sport=='cfb' else str(game);g=games.get(game)
            if sport=='cfb' and (not g or not g.get('completed')):continue
            first=z.iloc[0];day=g['date'] if g else str(first['game_date'])[:10];start=g.get('kickoff','') if g else ''
            if sport=='nfl' and game in nfl_schedule:
                sch=nfl_schedule[game]
                if sch.get('gametime'):
                    start=datetime.fromisoformat(str(sch['gameday'])+'T'+str(sch['gametime'])).replace(tzinfo=ZoneInfo('America/New_York')).astimezone(ZoneInfo('UTC')).isoformat();day=ptday(start)
            totals=defaultdict(lambda:defaultdict(float));paths=defaultdict(lambda:defaultdict(list));meta={};invalid=False
            order='game_play_number' if sport=='cfb' else 'play_id';z=z.sort_values(order)
            for r in z.to_dict('records'):
                q=r.get('period') if sport=='cfb' else r.get('qtr')
                if q is None or not np.isfinite(q):continue
                q=int(q);t=event_minute(sport,q,clock(r.get('clock.displayValue' if sport=='cfb' else 'time') or '0:00'),postseason=str(nfl_schedule.get(game,{}).get('game_type','REG'))!='REG',sequence=len(paths))
                if r.get('penalty_no_play') or r.get('play_deleted') or r.get('two_point_attempt'):continue
                inc=[]
                if sport=='nfl':
                    fields=[('rusher','rush_yds','rushing_yards'),('passer','pass_yds','passing_yards'),('receiver','reception_yds','receiving_yards')]
                    for role,stat,col in fields:
                        if r.get(col) is not None and r.get(role+'_player_id'):
                            inc.append((str(r[role+'_player_id']),stat,float(r[col]),r.get(role+'_player_name','')))
                    if r.get('receiver_player_id') and r.get('complete_pass')==1:inc.append((str(r['receiver_player_id']),'receptions',1,r.get('receiver_player_name','')))
                else:
                    if r.get('rush') and r.get('rusher_player_id'):
                        inc.append((pid(r['rusher_player_id']),'rush_yds',float(r.get('yds_rushed') or 0),r.get('rusher_player_name','')))
                    if r.get('completion'):
                        for role,stat in [('passer','pass_yds'),('receiver','reception_yds'),('receiver','receptions')]:
                            if r.get(role+'_player_id'):inc.append((pid(r[role+'_player_id']),stat,1 if stat=='receptions' else float(r.get('yds_receiving') or 0),r.get(role+'_player_name','')))
                    # NCAA rushing includes sacks; reconcile against boxes below.
                    if r.get('sack') and r.get('passer_player_id'):inc.append((pid(r['passer_player_id']),'rush_yds',-abs(float(r.get('yds_sacked') or 0)),r.get('passer_player_name','')))
                for k,stat,v,name in inc:
                    if k in ['nan','None',''] or not math.isfinite(v):audit['non_stat_or_invalid_increment_ignored']+=1;continue
                    totals[k][stat]+=v;paths[k][stat].append([t,totals[k][stat]]);meta[k]=dict(name=name,team=str(r.get('pos_team_id') or r.get('posteam') or ''))
            # NFL zeros for targeted receivers / incomplete passers / rush attempts.
            if sport=='nfl':
                for role,stats in [('rusher',['rush_yds']),('passer',['pass_yds']),('receiver',['reception_yds','receptions'])]:
                    for r in z.to_dict('records'):
                        k=r.get(role+'_player_id')
                        if k and str(k) not in ['nan','None']:
                            k=str(k);meta.setdefault(k,dict(name=r.get(role+'_player_name',''),team=str(r.get('posteam') or '')))
                            for stat in stats:totals[k][stat]+=0
            if sport=='cfb':
                for k,b in box_by_game[game].items():
                    for stat in ['rush_yds','pass_yds','reception_yds','receptions']:
                        if b.get('player_'+stat) is not None:
                            totals[k][stat]+=0;meta.setdefault(k,dict(name=b['display'],team=b['team']))
            audit['games']+=1
            for k,stats in totals.items():
                for stat,full in stats.items():
                    if not math.isfinite(full):audit['nonfinite_total']+=1;continue
                    if sport=='cfb':
                        independent=boxes.get((game,k),{}).get('player_'+stat)
                        if independent is None or not math.isfinite(float(independent)) or abs(float(independent)-full)>0.01:audit[stat+'_box_mismatch_or_missing']+=1;continue
                    if sport=='nfl':
                        b=boxes.get((game,k),{});col={'rush_yds':'rushing_yards','pass_yds':'passing_yards','reception_yds':'receiving_yards','receptions':'receptions'}[stat]
                        independent=b.get(col)
                        if independent in [None,''] or not math.isfinite(float(independent)) or abs(float(independent)-full)>0.01:audit[stat+'_box_mismatch_or_missing']+=1;continue
                        meta[k]['name']=b.get('player_display_name') or meta[k]['name']
                    path=[[0.,0.]]+paths[k][stat];cp=[next((v for t,v in reversed(path) if t<=c),0.) for c in [15,30,45]]
                    exposure=snaps.get((game,str(b.get('team',b.get('recent_team',''))),norm_name(meta[k]['name']))) if sport=='nfl' else None
                    audit['exposure_observed' if exposure is not None else 'exposure_missing']+=1
                    result.append(dict(sport=sport,game=game,date=day,start=start,player=k,stat=stat,full=full,cp=cp,path=path,minutes=None,exposure=exposure,exposure_kind='snap_fraction' if sport=='nfl' else 'unavailable',starter=None,**meta[k]))
        del f
    return result,dict(audit)

def main():
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--sport',choices=['nba','nhl','nfl','cfb'],required=True);a.add_argument('--fetch',action='store_true');args=a.parse_args()
    if args.fetch:fetch_nfl()
    r,audit=globals()[args.sport]() if args.sport in ['nba','nhl'] else football(args.sport)
    RAW.mkdir(parents=True,exist_ok=True);panel=pd.DataFrame(r).sort_values(['date','game','player','stat'])
    assert not panel.duplicated(['game','player','stat']).any(), 'Duplicate player-game-stat panel'
    assert np.isfinite(panel.full.to_numpy()).all(), 'Nonfinite full outcomes'
    panel.to_pickle(RAW/f'{args.sport}_panel.pkl.gz')
    report=dict(sport=args.sport,rows=len(r),games=len(set(x['game'] for x in r)),dates=len(set(x['date'] for x in r)),audit=audit)
    (OUT/f'E_{args.sport.upper()}_DATA.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
