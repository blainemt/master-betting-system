#!/usr/bin/env python3
"""Preregistered historical schedule-join and coverage gate; never accesses current season."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
from pathlib import Path
from collections import Counter, defaultdict
import hashlib, json, sqlite3, subprocess
import pandas as pd
import numpy as np
R=Path('/workspace/master-betting')
P=Path(__file__).resolve().parent
S=R/'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50'
rel=(P/'PREREG.md').relative_to(R).as_posix()
assert subprocess.check_output(['git','show',f'd47fda5a9:{rel}'],cwd=R)==(P/'PREREG.md').read_bytes()
seasons=['2022-23','2023-24','2024-25','2025-26']
manifest={v['season']:v['sha256'] for v in json.loads((S/'sources.json').read_text())}
names={'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA','Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN','Detroit Pistons':'DET','Golden State Warriors':'GSW','Houston Rockets':'HOU','Indiana Pacers':'IND','Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA','Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NOP','New York Knicks':'NYK','Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX','Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SAS','Toronto Raptors':'TOR','Utah Jazz':'UTA','Washington Wizards':'WAS'}
alias={'SAN':'SAS','PHO':'PHX','NO':'NOP','GS':'GSW','BRK':'BKN','UTAH':'UTA'}
validteams=set(names.values())
with sqlite3.connect('file:'+str(R/'data/odds_hist.db')+'?mode=ro',uri=True,timeout=20) as db:
    events=db.execute("SELECT event_id,commence_time,home,away FROM events WHERE sport=? AND commence_time>=? AND commence_time<?",('basketball_nba','2022-10-01T00:00:00Z','2026-07-01T00:00:00Z')).fetchall()
keys=defaultdict(list); evcount=Counter()
for event_id,ts,home,away in events:
    h=names.get(home); a=names.get(away)
    time=pd.to_datetime(ts,utc=True,errors='coerce')
    if h is None or a is None:evcount['unknown_name']+=1;continue
    if pd.isna(time):evcount['unparseable_time']+=1;continue
    day=time.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
    keys[(day,h,a)].append((event_id,time))
evcount['rows']=len(events);evcount['duplicate_keys']=sum(len(v)>1 for v in keys.values())
out={'prereg_commit':'d47fda5a9','event_metadata':dict(evcount),'seasons':{},'executed_predictive_tests':0,'economic_tests':0,'priced_cells':0}
for season in seasons:
    path=S/f'game_logs_{season}.parquet'; sha=hashlib.sha256(path.read_bytes()).hexdigest()
    if sha!=manifest[season]:
        out['stop']='source hash mismatch'; break
    d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','minutes'])
    d.game_id=d.game_id.astype('string');d.player_id=d.player_id.astype('string')
    d['date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
    d['m']=pd.to_numeric(d.minutes,errors='coerce');d['p']=pd.to_numeric(d.pts,errors='coerce')
    invalid=(d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['date','player_id'],keep=False)|d[['game_id','player_id','team','opponent','home','date','m','p']].isna().any(axis=1)|~d.season.eq(season)|~d.game_id.str.fullmatch(r'002\d{7}',na=False)|~d.date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30')|~d.home.isin([0,1,False,True])|(d.m<=0)|(d.m>63)|(d.p<0)|(d.p!=np.floor(d.p)))
    badids=set(d.loc[invalid,'game_id'].dropna()); c=Counter(raw_rows=len(d),invalid_rows=int(invalid.sum())); games=[]
    for gid,g in d.groupby('game_id',sort=False):
        c['source_games']+=1; ok=gid not in badids and g.date.nunique()==1 and g.team.nunique()==2;sides=[]
        for team,q in g.groupby('team'):
            minutes=float(q.m.sum());pts=float(q.p.sum())
            if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 230<=minutes<=280 or not 30<=pts<=200:ok=False
            team=alias.get(team,team); opp=alias.get(q.opponent.iloc[0],q.opponent.iloc[0])
            if team not in validteams or opp not in validteams:ok=False
            sides.append({'team':team,'opp':opp,'home':bool(q.home.iloc[0]),'pts':pts})
        if len(sides)!=2:ok=False
        elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:ok=False
        if ok:games.append({'gid':str(gid),'date':g.date.iloc[0],'sides':sides})
        else:c['invalid_games']+=1
    bydate=defaultdict(list)
    for g in games:bydate[g['date']].append(g)
    hist=defaultdict(list); seen=set()
    for day in sorted(bydate):
        batch=bydate[day];counts=Counter(s['team'] for g in batch for s in g['sides']);good=[g for g in batch if all(counts[s['team']]==1 for s in g['sides'])]
        c['ambiguous_games']+=len(batch)-len(good);c['valid_games']+=len(good)
        for g in good:
            home=next(s for s in g['sides'] if s['home']);away=next(s for s in g['sides'] if not s['home'])
            matches=keys.get((str(day.date()),home['team'],away['team']),[])
            g['tip']=matches[0][1] if len(matches)==1 else None
            if len(matches)==1:
                c['unique_matched_games']+=1
                if matches[0][0] in seen:raise AssertionError('event reused')
                seen.add(matches[0][0])
            elif len(matches)>1:c['duplicate_key_games']+=1
            else:c['unmatched_games']+=1
            hh=hist[home['team']];ah=hist[away['team']]
            if min(len(hh),len(ah))<10:continue
            if any(sum(int(v['home']) for v in h[-10:])<2 or sum(not v['home'] for v in h[-10:])<2 for h in (hh,ah)):continue
            c['eligible_prior_history']+=1
            if g['tip'] is None or any(h[-1]['tip'] is None for h in (hh,ah)):
                c['missing_current_or_predecessor_tip']+=1;continue
            intervals=[(g['tip']-h[-1]['tip']).total_seconds()/3600 for h in (hh,ah)]
            if not all(0<x<=240 for x in intervals):c['interval_out_of_range']+=1;continue
            c['eligible_joined_games']+=1;c['eligible_dates_set_'+str(day.date())]=1
        for g in good:
            for side in g['sides']:hist[side['team']].append({'home':side['home'],'tip':g['tip']})
    c['eligible_dates']=sum(k.startswith('eligible_dates_set_') for k in c)
    c={k:v for k,v in c.items() if not k.startswith('eligible_dates_set_')}
    c['invalid_games']=c.get('invalid_games',0);c['ambiguous_games']=c.get('ambiguous_games',0)
    c['unique_matched_games']=c.get('unique_matched_games',0);c['eligible_joined_games']=c.get('eligible_joined_games',0)
    c['match_fraction']=c['unique_matched_games']/c['valid_games'] if c['valid_games'] else 0
    c['exclusion_fraction']=1-c['valid_games']/c['source_games'] if c['source_games'] else 1
    c['sha256']=sha;out['seasons'][season]=c
if len(out['seasons'])==4:
    fails=[]
    for s,v in out['seasons'].items():
        if v['valid_games']<1100:fails.append(f'{s}: <1100 reconstructed games')
        if v['exclusion_fraction']>.05:fails.append(f'{s}: >5% exclusion')
        if v['match_fraction']<.90:fails.append(f'{s}: <90% match')
        if s in seasons[2:] and (v['eligible_joined_games']<200 or v['eligible_dates']<30):fails.append(f'{s}: <200 eligible games or <30 dates')
    out['gate_failures']=fails
    out['stop']='coverage gate failed before model fitting' if fails else 'coverage passed; modeling remains to be implemented'
(P/'coverage.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
