"""Exact YES scoring from frozen repo models; prices are value checks only."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import Counter
import hashlib
import json
import math
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from models.sport_priors.team_scores import panel, means, score_samples, masses, calibrated_masses
from research.catchup_recovery_2026_11_03.game_models import nba_games
from models.sport_priors.data import load

BASE = ROOT/'research/codex_nov4_mega'
CAP = BASE/'capture'
PT = ZoneInfo('America/Los_Angeles')
SERIES = {'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds', 'KXNBAAST':'player_assists',
          'KXNHLPTS':'player_points'}
GAME_SERIES = {'KXNBAGAME':'ML','KXNBASPREAD':'SPREAD','KXNBATOTAL':'TOTAL','KXNBATEAMTOTAL':'TEAM_TOTAL',
               'KXNHLGAME':'ML','KXNHLSPREAD':'SPREAD','KXNHLTOTAL':'TOTAL'}
ALIASES = {'NY':'NYK','SA':'SAS','NO':'NOP','GS':'GSW','UTAH':'UTA', 'LA':'LAK','SJ':'SJS','NJ':'NJD','TB':'TBL'}

def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'kalshi_score', now)

def canon(x):return ALIASES.get(x,x)
def key(x):return ''.join(c.lower() for c in unicodedata.normalize('NFKD',x) if c.isalnum())
def read(p):return json.loads(Path(p).read_text())
def save(p,d):
    # Only this task's own derived files may be refreshed.
    with Path(p).open('w') as f:json.dump(d,f,indent=2,allow_nan=False);f.write('\n')
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def calibrate(p,coef):
    a,b=coef;p=max(1e-6,min(1-1e-6,p))
    return 1/(1+math.exp(-(a+b*math.log(p/(1-p)))))

def main():
    now=datetime.now(timezone.utc)
    paths=['data/iteration/cal_blend_v1.json','research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json',
           'data/predictions/nba_2026-11-04.json','data/predictions/nhl_2026-11-04.json']
    inputs={p:read(ROOT/p) for p in paths}
    save(BASE/'model_inputs.json',inputs)
    save(BASE/'model_hashes.json',{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths})
    cal=inputs[paths[0]];assert cal['live'] and cal['fitted_at'][:10]=='2026-11-04'
    artifacts=inputs[paths[1]]
    schedules={}; injuries={};players={};game_models={}
    for sport in ('nba','nhl'):
        pred=inputs[f'data/predictions/{sport}_2026-11-04.json']
        players[sport]={key(p['display']):p for p in pred['players'].values()}
        inj=read(CAP/f'injuries_{sport}.json')['payload']
        injuries[sport]={key(i['athlete']['displayName']):i for t in inj['injuries'] for i in t['injuries']}
        targets=[]
        for e in read(CAP/f'espn_{sport}.json')['events']:
            c=e['competitions'][0];teams={t['homeAway']:t['team'] for t in c['competitors']}
            home,away=(canon(teams[s]['abbreviation']) for s in ('home','away'))
            assert dt(e['date']).astimezone(PT).date().isoformat()=='2026-11-04'
            g=dict(sport=sport,event_id=e['id'],home=home,away=away,game=f'{away} @ {home}',
                   start_utc=dt(e['date']).strftime('%Y-%m-%dT%H:%M:%SZ'),state=e['status']['type']['state'],
                   espn_url=f'https://www.espn.com/{sport}/game/_/gameId/{e["id"]}',
                   espn_schedule_url=f'https://site.api.espn.com/apis/site/v2/sports/{"basketball/nba" if sport=="nba" else "hockey/nhl"}/scoreboard?dates=20261104&limit=1000')
            schedules[sport,away+home]=g
            targets.append(dict(gid=e['id'],date='2026-11-04',season=2026,home=home,away=away,home_score=None,away_score=None))
        history=nba_games() if sport=='nba' else load(sport)[1]
        history=[dict(r,home=canon(r['home']),away=canon(r['away'])) for r in history
                 if r['date']<'2026-11-04' and r.get('home_score') is not None and r.get('away_score') is not None]
        for r in panel(history+targets,sport):
            if r['date']!='2026-11-04':continue
            assert r['features_asof']<'2026-11-04'
            mu=means(r,artifacts[sport]);sim=score_samples(mu,artifacts[sport])
            game_models[sport,r['gid']]=(sim,dict(home_mean=mu[0],away_mean=mu[1],features_asof=r['features_asof']))
    save(BASE/'schedules.json',list(schedules.values()))
    save(BASE/'game_model_forecasts.json',{s+':'+eid:meta for (s,eid),(sim,meta) in game_models.items()})
    rows=[];rejections=Counter()
    for m in read(CAP/'markets.json'):
        series=m['ticker'].split('-')[0]
        if series not in SERIES and series not in GAME_SERIES:continue
        sport='nba' if series.startswith('KXNBA') else 'nhl'
        fixture=m['event_ticker'].split('-')[1][7:]
        # Kalshi and ESPN abbreviations differ; match by possible concatenations.
        def kalshi_code(team):
            return ({'WSH':'WAS'} if sport=='nba' else {'SJS':'SJ','LAK':'LA','NJD':'NJ','TBL':'TB'}).get(team,team)
        games=[g for (s,k),g in schedules.items() if s==sport and
               kalshi_code(g['away'])+kalshi_code(g['home'])==fixture]
        if len(games)!=1:rejections['schedule_mapping']+=1;continue
        g=games[0];ask=float(m.get('yes_ask_dollars') or 0)
        if m['status']!='active' or not 0<ask<1:rejections['quote_status']+=1;continue
        if g['state']!='pre' or dt(g['start_utc'])<now+timedelta(minutes=30):rejections['time']+=1;continue
        line=m.get('floor_strike');team=re.sub(r'\d+$','',m['ticker'].split('-')[-1]);team=({'WAS':'WSH'}.get(team,team) if sport=='nba' else canon(team))
        r=dict(ticker=m['ticker'],event=m['event_ticker'],price=ask,ask_now=ask,
               player='Game total' if GAME_SERIES.get(series)=='TOTAL' else team,team=team,
               leg=m['title'],game=g['game'],start_utc=g['start_utc'],sport=sport,event_id=g['event_id'],
               series=series,line=line,captured_at=m['_capture_utc'],event_size_max=m['_combo_rules'].get('size_max'),
               kind=GAME_SERIES.get(series,'PROP'),model_p=None,raw_p=None,injury_status=None,
               ask_size=float(m.get('yes_ask_size_fp') or 0),selection='yes',espn_url=g['espn_url'])
        if series in SERIES:
            name=m['title'].split(':')[0].strip();pl=players[sport].get(key(name));market=SERIES[series]
            if not pl or market not in pl['markets']:rejections['no_model']+=1;continue
            if canon(pl['team']) not in (g['home'],g['away']):rejections['wrong_team']+=1;continue
            # NBA native event IDs are authoritative; NHL native IDs differ from ESPN.
            if sport=='nba' and str(pl['event_id'])!=g['event_id']:rejections['wrong_game']+=1;continue
            status=injuries[sport].get(key(name),{}).get('status','Not listed')
            news=injuries[sport].get(key(name),{})
            if status.lower() not in ('not listed','active','probable'):rejections['injury']+=1;continue
            if any(w in (news.get('shortComment','')+' '+news.get('longComment','')).lower() for w in
                   ('minutes restriction','minutes limit','minute restriction','minute limit')):rejections['restriction']+=1;continue
            model=pl['markets'][market]
            if sport=='nba' and (pl.get('cold_start') or (model.get('sample_n') or 0)<25 or
                   (pl.get('projected_minutes_adjusted') or 0)<25):rejections['role']+=1;continue
            pmf=model.get('pmf');assert pmf and abs(sum(pmf)-1)<.003
            raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])))
            p=calibrate(raw,cal['platt'][f'over|{sport}'])
            r.update(player=name,team=canon(pl['team']),raw_p=raw,model_p=p,p=p,market=market,
                     probability_source=f'{sport} production selected PMF + Nov4 model-only Platt (market=None)',
                     family=model['family'],features_asof=model['features_asof'],injury_status=status,
                     model_generated=inputs[f'data/predictions/{sport}_2026-11-04.json']['generated'],
                     projected_minutes=pl.get('projected_minutes_adjusted'),sample_n=model.get('sample_n'),
                     player_key=key(name),injury_comment=news.get('shortComment'))
        else:
            market=GAME_SERIES[series];sim,meta=game_models[sport,g['event_id']]
            if market=='TOTAL':selected='over';r['team']=g['away']+'/'+g['home']
            else:
                if team not in (g['home'],g['away']):rejections['game_team_mapping']+=1;continue
                selected='home' if team==g['home'] else 'away'
            kwargs=dict(selection='over' if market in ('TOTAL','TEAM_TOTAL') else selected)
            if market=='TEAM_TOTAL':kwargs['team']=selected;r['player']=team+' team total'
            if market=='ML':r['leg']=team+' moneyline'
            raw=masses(sim,market,-float(line) if market=='SPREAD' else float(line or 0),**kwargs)
            p=calibrated_masses(raw,artifacts[sport]['calibrators'][market])
            assert p['push']<1e-8
            r.update(raw_p=raw['win'],model_p=p['win'],p=p['win'],market=market,
                     probability_source='joint-team-scores-recovery-v1, 2024-season monotone CDF; research-only exact YES',
                     calibration_status='research_only; selected Kalshi region not certified',**meta)
            from models.gamelines_certified import gate_leg
            r['certification'] = gate_leg(r)
            if not r['certification']['eligible']:
                rejections['uncertified_game_line'] += 1
                continue
        r['edge']=r['p']-ask
        if r['p']<ask-1e-12:rejections['no_value']+=1;continue
        floor=.55 if r['kind']=='PROP' else .65
        if r['p']<floor:rejections['below_family_floor']+=1;continue
        if r['edge']>.15:rejections['model_market_disagreement_over_15pp']+=1;continue
        if r['ask_size']<1:rejections['no_displayed_size']+=1;continue
        rows.append(r)
    rows.sort(key=lambda r:(r['start_utc'],r['game'],-r['p'],r['ticker']))
    rows, registry_rejected = registry_review(rows, now)
    save(BASE/'registry_rejected.json', registry_rejected)
    save(BASE/'candidates.json',rows)
    save(BASE/'scoring_summary.json',dict(scored_at=now.isoformat(),calibration_fitted_at=cal['fitted_at'],
         candidates=len(rows),rejections=dict(rejections),by_series=dict(Counter(r['series'] for r in rows)),
         above80=sum(r['p']>=.8 for r in rows)))
    print('candidates',len(rows),'above80',sum(r['p']>=.8 for r in rows),'by series',Counter(r['series'] for r in rows))
    for g in sorted({(r['start_utc'],r['game']) for r in rows}):
        rr=[r for r in rows if (r['start_utc'],r['game'])==g]
        print(g,'n',len(rr),'80+',sum(r['p']>=.8 for r in rr))
        for r in sorted(rr,key=lambda r:-r['p'])[:6]:print(' ',r['ticker'],r['leg'],'p',round(r['p'],4),'ask',r['price'])


