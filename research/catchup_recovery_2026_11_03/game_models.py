"""Fit official-score game models and test on fixed and actually captured lines."""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys
from zoneinfo import ZoneInfo

import numpy as np

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from models.sport_priors.data import load
from models.sport_priors.team_scores import panel,fit,means,score_samples,masses,calibrated_masses
from models.sport_priors.core import fit_cdf
from models.sport_priors.validation import metrics,cluster_interval

HERE=Path(__file__).resolve().parent


def save(name,value):
    with (HERE/name).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def nba_games():
    games={}
    paths=list((ROOT/'data/raw/nba_v2/scoreboard').glob('*.json'))+list((ROOT/'data/raw/nba_v2/scoreboard_updates').glob('*.json'))
    paths+=list((ROOT/'data/raw/games_v2').glob('espn_nba_*.json'))
    for p in sorted(paths):
        for e in json.loads(p.read_text()).get('events',[]):
            c=e['competitions'][0]
            if not c.get('status',e.get('status',{})).get('type',{}).get('completed') or e.get('season',{}).get('type') not in (2,3):continue
            cs={r['homeAway']:r for r in c['competitors']}
            if set(cs)!= {'home','away'}:continue
            day=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
            games[str(e['id'])]=dict(gid=str(e['id']),date=day,season=int(e['season']['year'])-1,
               home=cs['home']['team']['abbreviation'],away=cs['away']['team']['abbreviation'],
               home_score=float(cs['home']['score']),away_score=float(cs['away']['score']))
    return sorted(games.values(),key=lambda r:(r['date'],r['gid']))


def summary(rows):
    if not rows:return {'n':0}
    resolved=[r for r in rows if r['outcome']!='push']
    if not resolved:return dict(n=0,pushes=len(rows))
    p=np.array([r['win']/(r['win']+r['loss']) for r in resolved]);y=np.array([int(r['outcome']=='win') for r in resolved])
    base=np.full(len(p),.5)
    def ll(x):x=np.clip(x,1e-6,1-1e-6);return -y*np.log(x)-(1-y)*np.log1p(-x)
    result=dict(before=metrics(base,y),model=metrics(p,y),pushes=len(rows)-len(resolved),
       independent_dates=len({r['date'] for r in rows}),logloss_gain_date_95=cluster_interval(ll(base)-ll(p),[r['date'] for r in resolved]))
    if all('raw_win' in r for r in resolved):
        raw=np.array([r['raw_win']/(r['raw_win']+r['raw_loss']) for r in resolved])
        result['raw_model']=metrics(raw,y)
        result['calibration_logloss_gain_date_95']=cluster_interval(ll(raw)-ll(p),[r['date'] for r in resolved])
    return result


def truth(h,a,market,line,team=None):
    actual=h-a+line if market in ('ML','SPREAD') else h+a-line if market=='TOTAL' else (h if team=='home' else a)-line
    return 'win' if actual>0 else 'loss' if actual<0 else 'push'


def main():
    save('game_model_protocol_v2.json',dict(training='season <= 2023; per-market monotone CDF fitted on season 2024 only',final_tests=[2025,2026],
       model='Ridge 100 on strictly prior team score/rest history; paired integer residual distribution',
       fixed_contracts='home ML, home +1.5 NHL/+3.5 other spread; total 6.5 NHL/220.5 NBA/46.5 NFL/56.5 CFB; team 3.5/110.5/23.5/28.5',
       benchmark='0.5 resolved outcomes, explicitly weak; captured paired no-vig separately',
       promotion='No serving promotion from fixed lines. Actual entry-time quote and selected-region validation required.'))
    con=sqlite3.connect((ROOT/'data/game_lines.db').resolve().as_uri()+'?mode=ro',uri=True);con.row_factory=sqlite3.Row
    captured=[dict(r) for r in con.execute("select l.*,e.source_event_id from game_lines l join game_events e using(event_key) where l.sport in ('NBA','NHL','NFL') and l.closing_status='observed_pregame' order by fetched_at")]
    results={};artifacts={};captured_results={};audits=[]
    for sport in ['nba','nhl','nfl','cfb']:
        games=nba_games() if sport=='nba' else load(sport)[1]
        games=[r for r in games if r['home_score'] is not None and r['away_score'] is not None and r['date']<='2026-11-03']
        rows=panel(games,sport);training=[r for r in rows if r['season']<=2023]
        if len(training)<100:
            results[sport]={'status':'insufficient historical training','train_n':len(training)};continue
        artifact=fit(training,sport);artifacts[sport]=artifact
        thresholds={'nba':(3.5,220.5,110.5),'nhl':(1.5,6.5,3.5),'nfl':(3.5,46.5,23.5),'cfb':(3.5,56.5,28.5)}[sport]
        tests=defaultdict(list);mapping={r['gid']:r for r in rows}
        alias={'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL','WSH':'WSH','UTAH':'UTA'}
        canon=lambda s:alias.get(s,s)
        byfixture={(r['date'],canon(r['home']),canon(r['away'])):r for r in rows}
        samples={}
        for r in rows:
            if r['season']<=2023:continue
            sim=score_samples(means(r,artifact),artifact);samples[r['gid']]=sim
            for market,line,team in [('ML',0.,None),('SPREAD',thresholds[0],None),('TOTAL',thresholds[1],None),('TEAM_TOTAL',thresholds[2],'home'),('TEAM_TOTAL',thresholds[2],'away')]:
                side='home' if market in ('ML','SPREAD') else 'over'
                p=masses(sim,market,line,team=team,selection=side)
                tests[(r['season'],market,team)].append(dict(p,date=r['date'],outcome=truth(r['home_score'],r['away_score'],market,line,team)))
        calibrators={}
        for market in ['ML','SPREAD','TOTAL','TEAM_TOTAL']:
            cal=[r for (s,m,t),rs in tests.items() if s==2024 and m==market for r in rs if r['outcome']!='push']
            calibrators[market]=fit_cdf([r['win']/(r['win']+r['loss']) for r in cal],[int(r['outcome']=='win') for r in cal])
        artifact['calibrators']=calibrators
        artifact['calibration_cutoff']=max((r['date'] for r in rows if r['season']==2024),default=None)
        for (s,m,t),rs in tests.items():
            if s<=2024:continue
            for r in rs:
                raw=dict(r)
                r.update(calibrated_masses(raw,calibrators[m]),raw_win=raw['win'],raw_loss=raw['loss'])
        results[sport]={f'{s}:{m}:{t or "full"}':summary(rs) for (s,m,t),rs in sorted(tests.items(),key=lambda x:str(x[0])) if s>2024}
        chosen={};exclusions=defaultdict(int)
        for q in captured:
            if q['sport'].lower()!=sport:continue
            r=mapping.get(str(q['source_event_id'])) or byfixture.get((q['game_date'],canon(q['home']),canon(q['away'])))
            if not r or r['season']<=2023:exclusions['no_completed_official_match']+=1;continue
            try:notes=json.loads(q['notes']);start=datetime.fromisoformat(notes['start_utc'].replace('Z','+00:00'));issue=datetime.fromisoformat(q['fetched_at'].replace('Z','+00:00'))
            except (ValueError,TypeError,KeyError):exclusions['no_timing']+=1;continue
            if issue>=start or issue.date().isoformat()>r['date']:exclusions['not_pregame']+=1;continue
            key=(q['event_key'],q['market'])
            # Exactly one first observed entry per game/market; do not make
            # repeated captures or opening and current rows independent bets.
            chosen.setdefault(key,(q,r))
        comparisons=defaultdict(list)
        for q,r in chosen.values():
            m={'moneyline':'ML','spread':'SPREAD','total':'TOTAL'}[q['market']];line=q['line'] or 0.
            if q['price_assumed']:exclusions['missing_actual_paired_prices']+=1;continue
            pa,pb=(q['over_price'],q['under_price']) if m=='TOTAL' else (q['home_price'],q['away_price'])
            if pa is None or pb is None:exclusions['missing_actual_paired_prices']+=1;continue
            implied=lambda a:100/(a+100) if a>0 else -a/(100-a)
            a,b=implied(pa),implied(pb);raw=masses(samples[r['gid']],m,line,selection='over' if m=='TOTAL' else 'home')
            p=calibrated_masses(raw,calibrators[m])
            outcome=truth(r['home_score'],r['away_score'],m,line)
            row=dict(p,raw_win=raw['win'],raw_loss=raw['loss'],sport=sport,event=r['gid'],date=r['date'],market=m,line=line,outcome=outcome,market_nv=a/(a+b),
               captured_at=q['fetched_at'],source_url=q['source_url'],features_asof=r['features_asof'],entry_price=pa)
            comparisons[m].append(row);audits.append(row)
        captured_results[sport]={'exclusions':dict(exclusions),'markets':{}}
        for m,rs in comparisons.items():
            result=summary(rs);rr=[r for r in rs if r['outcome']!='push']
            result['paired_price_benchmark']=metrics([r['market_nv'] for r in rr],[int(r['outcome']=='win') for r in rr])
            result['status']='paper; small recent capture cohort; no promotion'
            captured_results[sport]['markets'][m]=result
        print(sport,'train',len(training),'fixed_tests',len(tests),'captured',len(chosen),flush=True)
    save('game_model_artifacts_v2.json',artifacts)
    save('game_model_results_v2.json',dict(fixed_tests=results,captured_tests=captured_results))
    save('game_model_captured_rows_v2.json',audits)


if __name__=='__main__':main()
