import sys,json,math,re
from datetime import datetime,timezone,timedelta
sys.dont_write_bytecode=True;sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import canon,key,dt,ROOT
from research.codex_nov4_kalshi.score import calibrate
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from research.codex_nov5_best_mix.sources import PROP,GAME
art=json.load(open(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'))
cal=json.load(open(ROOT/'data/iteration/cal_blend_v1.json'))
S=json.load(open('schedules.json'));F=json.load(open('game_forecasts.json'))
pred={s:json.load(open(ROOT/f'data/predictions/{s}_2026-11-10.json')) for s in ('nba','nhl')}
players={s:{key(p['display']):p for p in d['players'].values()} for s,d in pred.items()}
M=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'markets_raw.json'))
now=datetime.now(timezone.utc);sims={};rows=[]
for m in M:
    series=m['ticker'].split('-')[0];sport=next((s for s in ('nba','nhl') if series.startswith('KX'+s.upper())),None)
    if not sport:continue
    fx=m['event_ticker'].split('-')[1][7:];g=S.get(sport+'|'+fx)
    if not g or g['date']!='2026-11-10':continue
    if g['state']!='pre' or dt(g['start_utc'])<now+timedelta(minutes=30):continue
    kind=GAME.get(series);prop=PROP.get(series);line=m.get('floor_strike');ask=float(m.get('yes_ask_dollars') or 0)
    team=canon(sport,re.sub(r'\d+$','',m['ticker'].split('-')[-1]))
    r=dict(ticker=m['ticker'],event=m['event_ticker'],series=series,sport=sport,event_id=g['event_id'],game=g['game'],start_utc=g['start_utc'],tip_pt=g['start_pt'],
           leg=m['title'],line=line,selection='yes',price=ask,ask_now=ask,ask_size=float(m.get('yes_ask_size_fp') or 0),status=m['status'],kind='GAME' if kind else 'PROP',market=kind or prop,certified=False,
           probability_status='SPECULATIVE model estimate; NOT certified',rej=[])
    if prop:
        name=m['title'].split(':')[0].strip();pl=players[sport].get(key(name))
        if not pl or prop not in pl['markets']:continue
        if canon(sport,pl['team']) not in (g['home'],g['away']):r['rej'].append('team_mismatch')
        if str(pl.get('event_id'))!=g['event_id']:r['rej'].append('game_mismatch')
        pmf=pl['markets'][prop].get('pmf')
        if not pmf:continue
        raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])));p=calibrate(raw,cal['platt']['over|'+sport])
        r.update(player=name,team=canon(sport,pl['team']),raw_p=raw,p=p,injury=pl.get('injury_status'),cold_start=pl.get('cold_start'),proj_min=pl.get('projected_minutes_adjusted'),
                 probability_source='production '+pred[sport]['model_version']+' exact pmf + cal_blend_v1 Platt; no price input')
        if str(pl.get('injury_status','Not listed')).lower() not in ('not listed','active','probable'):r['rej'].append('injury')
        if pl.get('cold_start') or (pl.get('projected_minutes_adjusted') or 0)<25:r['rej'].append('minutes')
    else:
        mk=sport+':'+g['event_id']
        if mk not in F:continue
        if mk not in sims:sims[mk]=score_samples([F[mk]['home_mean'],F[mk]['away_mean']],art[sport])
        if kind=='TOTAL':side='over';r['team']=g['game'];r['player']='Game total'
        else:
            if team not in (g['home'],g['away']):r['rej'].append('unknown_team');continue
            side='home' if team==g['home'] else 'away';r['team']=team;r['player']=team
        kw=dict(selection='over' if kind in ('TOTAL','TEAM_TOTAL') else side)
        if kind=='TEAM_TOTAL':kw['team']=side;r['player']=team+' team total'
        raw=masses(sims[mk],kind,-float(line) if kind=='SPREAD' else float(line or 0),**kw)
        mp=calibrated_masses(raw,art[sport]['calibrators'][kind]);p=min(raw['win'],mp['win'])
        r.update(raw_p=raw['win'],p=p,probability_source='joint-team-scores-recovery-v1 exact YES; min(raw, historical CDF); no price input',forecast=F[mk])
        if raw['push']>0:r['rej'].append('push')
    r['edge']=r['p']-ask
    if m['status']!='active':r['rej'].append('inactive')
    if not .55<=ask<=.97:r['rej'].append('ask_range')
    if r['p']<.60:r['rej'].append('p<.60')
    if ask>r['p']:r['rej'].append('ask>p')
    if r['edge']>.15:r['rej'].append('gap>15pp')
    if r['ask_size']<1:r['rej'].append('size')
    r['eligible']=not r['rej'];rows.append(r)
json.dump(rows,open('scored.json','w'),indent=1)
E=[r for r in rows if r['eligible']]
print('scored',len(rows),'eligible',len(E))
for r in sorted(E,key=lambda r:(r['game'],-r['p'])):print(r['game'],r['tip_pt'][11:16],r['leg'][:55],r['price'],round(r['p'],3),round(r['edge'],3))
