import sys,json,hashlib,urllib.request
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True
sys.path.insert(0,'/workspace/master-betting')
from spec_helpers import history,canon,kalshi,dt,read,ROOT
from models.sport_priors.team_scores import panel,means,score_samples
PT=ZoneInfo('America/Los_Angeles')
_ap=ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'; art=json.load(open(_ap)) if _ap.exists() else None
sched={};fc={}
for sport,path in (('nfl','football/nfl'),('nba','basketball/nba'),('nhl','hockey/nhl')):
    url=f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261126'
    p=json.load(urllib.request.urlopen(url,timeout=30));cap=datetime.now(timezone.utc).isoformat()
    json.dump(p,open(f'espn_{sport}_20261126.json','w'))
    targets=[]
    for e in p['events']:
        c=e['competitions'][0];t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        h,a=canon(sport,t['home']),canon(sport,t['away'])
        day=dt(e['date']).astimezone(PT).date().isoformat()
        g=dict(sport=sport,event_id=e['id'],home=h,away=a,game=f'{a} @ {h}',date=day,start_utc=e['date'],start_pt=dt(e['date']).astimezone(PT).isoformat(),state=e['status']['type']['state'],schedule_url=url,captured_at=cap)
        sched[sport+'|'+kalshi(sport,a)+kalshi(sport,h)]=g
        targets.append(dict(gid=e['id'],date=day,season=2026,home=h,away=a,home_score=None,away_score=None))
    if sport=='nfl' or art is None: continue  # NFL: schedule only; NFL game lines not used (model ~52% on alts)
    hist=[dict(r,home=canon(sport,r['home']),away=canon(sport,r['away'])) for r in history(sport) if r['date']<'2026-11-26' and r.get('home_score') is not None]
    print(sport,'hist',len(hist),'max date',max(r['date'] for r in hist),'targets',len(targets))
    for r in panel(hist+targets,sport):
        if r['date']<'2026-11-26':continue
        mu=means(r,art[sport]);fc[sport+':'+r['gid']]=dict(home_mean=mu[0],away_mean=mu[1],features_asof=r['features_asof'],history_n=len(hist),max_hist_date=max(x['date'] for x in hist))
json.dump(sched,open('schedules.json','w'),indent=1);json.dump(fc,open('game_forecasts.json','w'),indent=1)
for k,g in sched.items():print(k,g['start_pt'],g['state'],fc.get(g['sport']+':'+g['event_id'],{}).get('home_mean'),fc.get(g['sport']+':'+g['event_id'],{}).get('away_mean'))
