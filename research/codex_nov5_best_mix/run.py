"""Single cross-sport evidence pool; model probabilities never use asks.

Adapts Nov 5 score_spec/build_spec. No placement imports or private account GETs.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import sys
sys.dont_write_bytecode=True
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import milp,Bounds,LinearConstraint
from sources import ROOT,BASE,DEST,Sources,PROP,GAME,save
sys.path.insert(0,str(ROOT))
from research.codex_nov5_spec_alts.score_spec import key,canon,kalshi,dt
from research.codex_nov4_kalshi.score import calibrate
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from models.v2.runtime import participation_review
from engine import leg_floor

PT=ZoneInfo('America/Los_Angeles')
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def setup(evidence):
    schedules={};roles={};injuries={}
    for sport in ('nba','nfl','nhl'):
        for day,w in evidence[sport].items():
            if day=='injuries':continue
            for e in w['payload']['events']:
                c=e['competitions'][0];teams={t['homeAway']:canon(sport,t['team']['abbreviation']) for t in c['competitors']}
                home,away=teams['home'],teams['away']
                g=dict(sport=sport,event_id=e['id'],home=home,away=away,game=f'{away} @ {home}',
                    date=dt(e['date']).astimezone(PT).date().isoformat(),start_utc=e['date'],
                    state=e['status']['type']['state'],neutral=c.get('neutralSite',False),
                    schedule_url=w['url'],schedule_captured_at=w['captured_at'])
                schedules[sport,kalshi(sport,away)+kalshi(sport,home)]=g
        injuries[sport]={}
        for t in evidence[sport]['injuries']['payload']['injuries']:
            for i in t['injuries']:
                k=key(i['athlete']['displayName'])
                if i.get('date') and dt(i['date'])>datetime.now(timezone.utc):continue
                prior=injuries[sport].get(k)
                if prior is None or (i.get('date') or '')>(prior.get('date') or ''):injuries[sport][k]=i
        if sport in ('nba','nfl'):
            for d in evidence['depths'][sport]:
                if not d.get('team'):continue
                for a in d['roles']:
                    if sport=='nfl' and a['position'] not in ('qb','rb','fb','te','wr1','wr2','wr3'):continue
                    k=(sport,key(a['name']));r=dict(a,team=canon(sport,d['team']),source=d['url'],
                        captured_at=d['captured_at'],role='Current ESPN depth chart',
                        limitation='Published depth role; final game-day active lineup can change')
                    if k not in roles or r['rank']<roles[k]['rank']:roles[k]=r
    for r in read(ROOT/'research/codex_nov5_spec_alts/capture/nhl_roles.json'):
        if r.get('source_date')=='2026-11-05':roles['nhl',key(r['player'])]=r
    return schedules,roles,injuries

def models():
    paths=[ROOT/'data/iteration/cal_blend_v1.json',ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json',
           ROOT/'research/codex_nov5_spec_alts/game_model_forecasts.json']
    pred={}
    for sport in ('nba','nfl','nhl'):
        p=ROOT/f'data/predictions/{sport}_2026-11-05.json';paths.append(p);pred[sport,'2026-11-05']=read(p)
    for day in ('2026-11-08','2026-11-09'):
        p=BASE/f'forecast_nfl_{day}.json'
        if not p.exists():raise RuntimeError('Future NFL comparison not completed: '+day)
        paths.append(p);pred['nfl',day]=read(p)
    hashes={str(p.relative_to(ROOT)):sha(p) for p in paths}
    save(BASE/'model_hashes.json',hashes)
    artifacts=read(paths[1]);forecasts=read(paths[2]);cal=read(paths[0])
    old_hash=read(ROOT/'research/codex_nov5_spec_alts/model_hashes.json')
    assert hashes[str(paths[1].relative_to(ROOT))]==old_hash[str(paths[1].relative_to(ROOT))]
    players={k:{key(p['display']):p for p in d['players'].values()} for k,d in pred.items()}
    return pred,players,artifacts,forecasts,cal

def score(markets,evidence):
    now=datetime.now(timezone.utc)
    schedules,roles,injuries=setup(evidence)
    pred,players,artifacts,forecasts,cal=models()
    sims={k:score_samples([m['home_mean'],m['away_mean']],artifacts[k.split(':')[0]]) for k,m in forecasts.items()}
    rows=[];skip=Counter();offered=Counter();scored=Counter();reasons=defaultdict(Counter)
    for m in markets:
        series=m['ticker'].split('-')[0];sport=next(s for s in ('nba','nfl','nhl') if series.startswith('KX'+s.upper()))
        kind=GAME.get(series);prop=PROP.get(series);family=kind or prop;cohort=f'{sport}|{family}'
        offered[cohort]+=1
        fixture=m['event_ticker'].split('-')[1][7:];g=schedules.get((sport,fixture))
        if not g:skip[cohort+'|no_verified_schedule']=1+skip[cohort+'|no_verified_schedule'];continue
        if g['state']!='pre' or dt(g['start_utc'])<now+timedelta(minutes=25):
            skip[cohort+'|started_or_less_than_25min']+=1;continue
        line=m.get('floor_strike');ask=float(m.get('yes_ask_dollars') or 0)
        if line is None and kind!='ML':skip[cohort+'|missing_strike']+=1;continue
        team=canon(sport,re.sub(r'\d+$','',m['ticker'].split('-')[-1]))
        r=dict(ticker=m['ticker'],event=m['event_ticker'],series=series,sport=sport,
            event_id=g['event_id'],game=g['game'],start_utc=g['start_utc'],pregame_state=g['state'],
            player='Game total' if kind=='TOTAL' else team,team=team,leg=m['title'],market=family,
            kind='GAME' if kind else 'PROP',line=line,selection='yes',price=ask,ask_now=ask,
            ask_size=float(m.get('yes_ask_size_fp') or 0),status=m['status'],captured_at=m['captured_at'],
            event_size_max=m['event_size_max'],certified=False,probability_status='SPECULATIVE_MODEL_ESTIMATE_NOT_CERTIFIED',
            schedule_url=g['schedule_url'],schedule_captured_at=g['schedule_captured_at'],rejection_reasons=[])
        reject=r['rejection_reasons']
        if prop:
            name=m['title'].split(':')[0].strip();pl=players.get((sport,g['date']),{}).get(key(name))
            if not pl or prop not in pl['markets']:skip[cohort+'|no_exact_date_player_model']+=1;continue
            if canon(sport,pl['team']) not in (g['home'],g['away']):skip[cohort+'|model_team_mismatch']+=1;continue
            if sport=='nba' and str(pl.get('event_id'))!=g['event_id']:skip[cohort+'|model_game_mismatch']+=1;continue
            if sport=='nfl':
                model_fixture=pl.get('event_id','').split('_')[-2:]
                if [canon(sport,t) for t in model_fixture]!=[g['away'],g['home']]:skip[cohort+'|model_game_mismatch']+=1;continue
            mod=pl['markets'][prop];pmf=mod.get('pmf');q=mod.get('quantiles')
            if pmf:
                if abs(sum(pmf)-1)>.003:skip[cohort+'|invalid_model_pmf']+=1;continue
                raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])))
            elif q:raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=line for v in q)+.5)/(len(q)+1)))
            else:skip[cohort+'|no_exact_distribution']+=1;continue
            p=calibrate(raw,cal['platt']['over|'+sport])
            news=injuries[sport].get(key(name),{});status=news.get('status','Not listed');role=roles.get((sport,key(name)))
            r.update(player=name,team=canon(sport,pl['team']),raw_p=raw,p=p,model_p=p,
                model_date=g['date'],model_generated=pred[sport,g['date']]['generated'],family=mod['family'],
                features_asof=mod.get('features_asof'),training_cutoff=mod.get('training_cutoff'),
                probability_source='Existing '+sport+' production exact YES distribution + existing model-only Platt; no price input',
                calibration_fitted_at=cal['fitted_at'],injury_status=status,injury_comment=news.get('shortComment'),
                injury_captured_at=evidence[sport]['injuries']['captured_at'],role_evidence=role,
                projected_minutes=pl.get('projected_minutes_adjusted'),sample_n=mod.get('sample_n'))
            if str(status).lower() not in ('not listed','active','probable'):reject.append('injury_'+str(status).lower().replace(' ','_'))
            headline=(news.get('shortComment') or '').lower()
            if re.search(r'\b(out|inactive|doubtful|questionable)\b',headline) and not re.search(r'\b(available|will play|cleared)\b',headline):reject.append('injury_headline_unresolved')
            if any(w in json.dumps(news).lower() for w in ('minutes restriction','minutes limit','minute restriction','minute limit')):reject.append('minutes_restriction')
            if not role:reject.append('role_unconfirmed')
            elif canon(sport,role['team'])!=r['team']:reject.append('role_team_mismatch')
            elif role.get('injury_status'):reject.append('injury_on_role_source')
            if sport=='nba':
                participation=participation_review(sport,g['date'],name,prop,payload=pred[sport,g['date']])
                if participation and not participation['resolved']:reject.append('participation_model_abstention')
                if pl.get('cold_start') or (pl.get('projected_minutes_adjusted') or 0)<25:reject.append('insufficient_stable_minutes')
                if role and role['rank']!=1:reject.append('not_depth_starter')
            if sport=='nfl':
                f=mod.get('serving_receipt',{}).get('features',{})
                snap=f.get('snap3',pl.get('role_model_inputs',{}).get('snap_pct_L3'))
                workload=f.get('attempts3' if prop=='player_pass_yds' else 'carries3' if prop=='player_rush_yds' else 'targets3')
                r.update(role_snap_L3=snap,role_workload_L3=workload,model_features_sha256=mod.get('serving_receipt',{}).get('features_sha256'))
                if role and role['rank']>2:reject.append('low_depth_role')
                if prop=='player_pass_yds' and (not role or role['rank']!=1 or not workload or workload<15):reject.append('qb_starter_or_volume_unconfirmed')
                if prop!='player_pass_yds' and (snap is None or snap<.5):reject.append('insufficient_recent_snap_role')
                if prop in ('player_receptions','player_reception_yds') and (workload is None or workload<3):reject.append('insufficient_recent_target_role')
                if prop=='player_rush_yds' and (workload is None or workload<8):reject.append('insufficient_recent_carry_role')
                if mod.get('unconfirmed'):reject.append('model_family_unconfirmed')
        else:
            model_key=sport+':'+g['event_id']
            if model_key not in sims:skip[cohort+'|no_exact_game_model']+=1;continue
            if kind=='TOTAL':side='over';r['team']=g['away']+'/'+g['home']
            else:
                if team not in (g['home'],g['away']):skip[cohort+'|unknown_game_team']+=1;continue
                side='home' if team==g['home'] else 'away'
            kw=dict(selection='over' if kind in ('TOTAL','TEAM_TOTAL') else side)
            if kind=='TEAM_TOTAL':kw['team']=side;r['player']=team+' team total'
            raw=masses(sims[model_key],kind,-float(line) if kind=='SPREAD' else float(line or 0),**kw)
            mapped=calibrated_masses(raw,artifacts[sport]['calibrators'][kind]);p=min(raw['win'],mapped['win'])
            r.update(p=p,model_p=p,raw_p=raw['win'],model_cdf_p=mapped['win'],
                probability_source='Existing joint-team-scores-recovery-v1 exact YES; min(raw, historical CDF); no price input',
                injury_status='team_market',role_evidence='team_market',**forecasts[model_key])
            if kind=='ML':r['leg']=team+' moneyline'
            if raw['push']>0:reject.append('nonzero_push_mass')
        scored[cohort]+=1;r['edge']=r['p']-ask
        if m['status']!='active':reject.append('market_not_active')
        if not .55<=ask<=.97:reject.append('ask_outside_55_97c')
        if r['p']<.60:reject.append('below_existing_kalshi_60pct_floor')
        if ask>r['p']+1e-12:reject.append('ask_above_model_p')
        if r['edge']>.15+1e-12:reject.append('model_market_gap_over_15pp_requires_more_evidence')
        if r['ask_size']<1:reject.append('no_displayed_ask_size')
        r['eligible']=not reject
        for reason in reject:reasons[cohort][reason]+=1
        rows.append(r)
    summary=dict(scored_at=now.isoformat(),offered_by_cohort=dict(offered),scored_by_cohort=dict(scored),
        skipped_by_cohort_reason=dict(skip),exclusions_by_cohort={k:dict(v) for k,v in reasons.items()},
        eligible_by_cohort=dict(Counter(r['sport']+'|'+r['market'] for r in rows if r['eligible'])))
    near=[]
    for sport,market in sorted({(r['sport'],r['market']) for r in rows if r['kind']=='PROP'}):
        cohort=[r for r in rows if r['sport']==sport and r['market']==market and .55<=r['price']<=.97]
        near.extend(sorted(cohort,key=lambda r:(not r['eligible'],-r['edge'],-r['p']))[:6])
    save(BASE/'near_miss_summary.json',near)
    save(DEST/'exclusion_summary.json',summary)
    print('Scored',len(rows),'eligible',sum(r['eligible'] for r in rows),'by cohort',summary['eligible_by_cohort'],flush=True)
    return rows,summary

def refresh(source,rows):
    by={};now=datetime.now(timezone.utc);drops=Counter()
    for start in range(0,len(rows),70):
        d,at=source.get('/trade-api/v2/markets?'+urlencode(dict(tickers=','.join(r['ticker'] for r in rows[start:start+70]),limit=1000)))
        for m in d.get('markets',[]):by[m['ticker']]=(m,at)
    out=[]
    for r in rows:
        item=by.get(r['ticker'])
        if not item:drops['missing_live_market']+=1;continue
        m,at=item;ask=float(m.get('yes_ask_dollars') or 0)
        if (m['status']!='active' or m.get('floor_strike')!=r['line'] or m['event_ticker']!=r['event'] or
            not .55<=ask<=.97 or ask>r['p']+1e-12 or r['p']-ask>.15+1e-12 or
            float(m.get('yes_ask_size_fp') or 0)<1 or dt(r['start_utc'])<now+timedelta(minutes=25)):
            drops['final_refresh_gates']+=1;continue
        out.append(dict(r,price=ask,ask_now=ask,edge=r['p']-ask,captured_at=at,ask_size=float(m['yes_ask_size_fp'])))
    save(BASE/'refresh_summary.json',dict(refreshed_at=now.isoformat(),before=len(rows),eligible=len(out),dropped=dict(drops)))
    return out

def solve(rows,target):
    n=len(rows);games=sorted({(r['sport'],r['event_id']) for r in rows});constraints=[];lo=[];hi=[]
    constraints.append([-math.log(r['price']) for r in rows]);lo.append(math.log({100:150,250:375,500:750}[target]));hi.append(np.inf)
    for game in games:
        constraints.append([int((r['sport'],r['event_id'])==game) for r in rows]);lo.append(0);hi.append(1)
    # Negative log(p) is an additive marginal evidence cost; no joint hit chance.
    costs=np.array([-math.log(r['p'])+.005+i*1e-10 for i,r in enumerate(rows)])
    result=milp(costs,integrality=np.ones(n),bounds=Bounds(np.zeros(n),np.ones(n)),
        constraints=LinearConstraint(np.array(constraints),lo,hi),options=dict(time_limit=20,mip_rel_gap=.001))
    if result.x is None:return None,dict(status=int(result.status),message=result.message)
    legs=[rows[i] for i in range(n) if result.x[i]>.5]
    return legs,dict(status=int(result.status),gap=float(result.mip_gap),objective=float(result.fun),
        objective_definition='sum -log(existing model p)+0.005/leg; marginal ranking only; no joint probability',max_legs_per_game=1)

def main():
    if any((DEST/f'chosen_B{t}.json').exists() for t in (100,250,500)):
        raise RuntimeError('Chosen inputs are sealed after publication; never rebuild consumed tickets. Use a separately named diagnostic run.')
    source=Sources();evidence=read(BASE/'public_evidence.json');markets=source.markets()
    college_markets=[m for m in markets if m['ticker'].startswith(('KXNCAAF','KXNCAAMB'))]
    from college import score as score_college
    college_rows=score_college(college_markets,source)
    rows,summary=score([m for m in markets if not m['ticker'].startswith(('KXNCAAF','KXNCAAMB'))],evidence)
    rows+=college_rows
    eligible=refresh(source,[r for r in rows if r['eligible']]);eligible.sort(key=lambda r:(-r['edge'],-r['p'],r['ticker']))
    save(DEST/'cands_eligible.json',eligible)
    summaries=[];solvers={};built=datetime.now(timezone.utc)
    for target,floor in ((100,100/.7),(250,360),(500,720)):
        legs,meta=solve(eligible,target);solvers[str(target)]=meta
        if legs is None:
            save(DEST/f'chosen_B{target}.blocked.json',dict(status='BLOCKED',target=target,reason='Honest unified model-scored pool cannot meet target with one leg/game',solver=meta));continue
        legs.sort(key=lambda r:(r['start_utc'],r['game'],r['ticker']))
        prod=math.prod(r['price'] for r in legs);assert 1/prod>=floor and .7/prod>=target
        assert max(Counter((r['sport'],r['event_id']) for r in legs).values())==1
        assert not leg_floor.check_slip([dict(r,model_prob=r['p']) for r in legs],'kalshi')
        assert all(r['eligible'] and r['price']<=r['p'] and dt(r['start_utc'])>=built+timedelta(minutes=25) for r in legs)
        p=DEST/f'chosen_B{target}.json';save(p,dict(prod_ask=prod,legs=legs))
        summaries.append(dict(target=target,file=str(p.relative_to(ROOT)),sha256=sha(p),posted_multiplier=1/prod,
            multiplier_at_70pct_quote=.7/prod,suggested_MIN_MULT=target,max_stake_dollars=1.50,
            legs=len(legs),physical_games=len(legs),minimum_leg_model_p=min(r['p'] for r in legs),
            selected_types=dict(Counter(r['sport']+'|'+r['market'] for r in legs)),
            selection_expires_utc=min((dt(r['start_utc'])-timedelta(minutes=25)).isoformat() for r in legs)))
        print('READY B'+str(target),round(1/prod,2),'x',len(legs),'games',summaries[-1]['selected_types'],flush=True)
    save(BASE/'construction.json',solvers)
    save(BASE/'ticket_summary.json',dict(built_at=built.isoformat(),tickets=summaries,
        max_total_stake_dollars=4.50,authorization='Blaine t842u: three NEW speculative tickets, maximum $1.50 each',
        certification='Empty megaparlay pool; no certified joint hit chance available',
        nesting='Each target optimized independently in the identical pool; overlap follows evidence, no forced sport quotas'))
    save(BASE/'get_receipts.json',source.receipts)

if __name__=='__main__':main()
