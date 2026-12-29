"""Score exact YES strikes with existing repo models, without certification writes.

Game-only history readers stream one source file at a time to bound memory.
Prices never enter a probability computation. No order/RFQ/placement imports.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
from models.sport_priors.team_scores import panel, means, score_samples, masses, calibrated_masses
from research.catchup_recovery_2026_11_03.game_models import nba_games
from research.codex_nov4_kalshi.score import calibrate
from models.v2.runtime import participation_review

BASE = ROOT / 'research/codex_nov5_spec_alts'
CAP = BASE / 'capture'
DEST = ROOT / 'research/live_snipe/nov5/spec_alts'
PT = ZoneInfo('America/Los_Angeles')
PROPS = {'KXNBAPTS':'player_points', 'KXNBAREB':'player_rebounds',
         'KXNBAAST':'player_assists', 'KXNBA3PT':'player_threes',
         'KXNBAPRA':'player_points_rebounds_assists', 'KXNHLPTS':'player_points',
         'KXNHLSOG':'player_shots_on_goal', 'KXNHLSHOTS':'player_shots_on_goal',
         'KXNFLPASSYDS':'player_pass_yds', 'KXNFLRECYDS':'player_reception_yds',
         'KXNFLRSHYDS':'player_rush_yds', 'KXNFLREC':'player_receptions'}
GAME_SUFFIX = {'GAME':'ML', 'SPREAD':'SPREAD', 'TOTAL':'TOTAL', 'TEAMTOTAL':'TEAM_TOTAL'}

def read(p):
    if p.exists(): return json.loads(p.read_text())
    with gzip.open(str(p)+'.gz','rt') as f: return json.load(f)
def save(p, value):
    p.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
def dt(x): return datetime.fromisoformat(x.replace('Z', '+00:00'))
def key(x): return ''.join(c.lower() for c in unicodedata.normalize('NFKD', x) if c.isalnum())
def canon(sport, team):
    aliases = {'nba':{'NY':'NYK','SA':'SAS','NO':'NOP','GS':'GSW','UTAH':'UTA','WAS':'WSH'},
               'nhl':{'LA':'LAK','SJ':'SJS','NJ':'NJD','TB':'TBL','UTAH':'UTA'},
               'nfl':{'JAC':'JAX','WSH':'WAS','LA':'LAR'}}
    return aliases[sport].get(team, team)
def kalshi(sport, team):
    return {'nba':{'WSH':'WAS'}, 'nhl':{'LAK':'LA','SJS':'SJ','NJD':'NJ','TBL':'TB'},
            'nfl':{'JAX':'JAC','WSH':'WAS'}}[sport].get(team, team)

def history(sport):
    if sport == 'nba': return nba_games()
    rows = {}
    if sport == 'nhl':
        for folder in ('data/raw/nhl_v2/box', 'data/raw/nhl_box'):
            for p in sorted((ROOT / folder).glob('*.json')):
                d = read(p)
                if d.get('playerByGameStats') and d.get('gameDate') and d.get('gameState') in ('OFF','FINAL'):
                    gid = str(d['id'])
                    rows[gid] = dict(gid=gid, date=d['gameDate'], season=int(gid[:4]),
                        home=d['homeTeam']['abbrev'], away=d['awayTeam']['abbrev'],
                        home_score=d['homeTeam']['score'], away_score=d['awayTeam']['score'])
    else:
        with (ROOT / 'data/raw/nfl_games.csv').open() as f:
            for g in csv.DictReader(f):
                if int(g['season']) < 2020 or not g['home_score'] or not g['away_score']: continue
                rows[g['game_id']] = dict(gid=g['game_id'],date=g['gameday'],season=int(g['season']),
                    home=g['home_team'],away=g['away_team'],home_score=float(g['home_score']),
                    away_score=float(g['away_score']))
    return list(rows.values())

def main():
    now = datetime.now(timezone.utc)
    inputs = read(BASE / 'model_inputs.json')
    cal = inputs['data/iteration/cal_blend_v1.json']
    artifacts = inputs['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    assert dt(cal['fitted_at']) <= now
    schedules = {}; game_models = {}; forecasts = {}; players = {}; injuries = {}; roles = {}
    for sport in ('nba','nhl','nfl'):
        pred = inputs[f'data/predictions/{sport}_2026-11-05.json']
        players[sport] = {key(p['display']):p for p in pred['players'].values()}
        inj = read(CAP / f'injuries_{sport}.json')['payload']
        injuries[sport] = {key(i['athlete']['displayName']):i for t in inj.get('injuries',[]) for i in t.get('injuries',[])}
        targets = []
        for source in sorted(CAP.glob(f'espn_{sport}_*.json')):
            wrapper = read(source)
            for e in wrapper['payload'].get('events',[]):
                c=e['competitions'][0]; teams={t['homeAway']:t['team'] for t in c['competitors']}
                home,away = (canon(sport,teams[s]['abbreviation']) for s in ('home','away'))
                day=dt(e['date']).astimezone(PT).date().isoformat()
                g=dict(sport=sport,event_id=e['id'],home=home,away=away,game=f'{away} @ {home}',
                    date=day,start_utc=dt(e['date']).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    state=e['status']['type']['state'],neutral=c.get('neutralSite',False),
                    schedule_url=wrapper['url'],schedule_captured_at=wrapper['captured_at'],
                    espn_url=f'https://www.espn.com/{sport}/game/_/gameId/{e["id"]}')
                fixture=kalshi(sport,away)+kalshi(sport,home)
                schedules[sport,fixture]=g
                targets.append(dict(gid=e['id'],date=day,season=2026,home=home,away=away,home_score=None,away_score=None))
        hist=[dict(r, home=canon(sport,r['home']),away=canon(sport,r['away'])) for r in history(sport)
              if r['date']<'2026-11-05' and r.get('home_score') is not None and r.get('away_score') is not None]
        hist_hash=hashlib.sha256(json.dumps(sorted(hist,key=lambda r:(r['date'],r['gid'])),sort_keys=True).encode()).hexdigest()
        for r in panel(hist+targets,sport):
            if r['date']<'2026-11-05': continue
            assert r['features_asof']<'2026-11-05'
            mu=means(r,artifacts[sport]); sim=score_samples(mu,artifacts[sport])
            meta=dict(home_mean=mu[0],away_mean=mu[1],features_asof=r['features_asof'],
                      history_n=len(hist),history_sha256=hist_hash,residual_samples=len(sim),
                      model_training_cutoff=artifacts[sport]['training_cutoff'],
                      model_cdf_cutoff=artifacts[sport].get('calibration_cutoff'))
            game_models[sport,r['gid']]=(sim,meta)
            forecasts[sport+':'+r['gid']]=dict(meta,features=r['x'])
        print(sport,'history games',len(hist),'forecasts',len(targets),flush=True)
    for p in CAP.glob('depth_nba_*.json'):
        d=read(p);team=canon('nba',d['payload']['team']['abbreviation'])
        for chart in d['payload'].get('depthchart',[]):
            for pos in chart.get('positions',{}).values():
                athletes=pos.get('athletes',[])
                if athletes: roles['nba',key(athletes[0]['displayName'])]=dict(
                    team=team,role='first on current ESPN position depth chart',source=d['url'],
                    source_timestamp=d['payload'].get('timestamp'),
                    limitation='Depth chart confirms established role; official game starting five not yet announced')
    if (CAP/'nhl_roles.json').exists():
        for role in read(CAP/'nhl_roles.json'):
            roles['nhl',key(role['player'])]=role
    save(BASE/'schedules.json',list(schedules.values()))
    save(BASE/'game_model_forecasts.json',forecasts)
    rows=[];rejects=Counter(); markets=read(CAP/'markets.json')
    for m in markets:
        series=m['ticker'].split('-')[0]; base=series.removesuffix('PROT')
        sport=next((s for s in ('nba','nhl','nfl') if series.startswith('KX'+s.upper())),None)
        if not sport: continue
        kind=GAME_SUFFIX.get(series[len('KX'+sport.upper()):]); prop=PROPS.get(base)
        if not kind and not prop: rejects['unsupported_no_existing_exact_model']+=1;continue
        fixture=m['event_ticker'].split('-')[1][7:]
        g=schedules.get((sport,fixture))
        if not g:rejects['no_verified_schedule_mapping']+=1;continue
        line=m.get('floor_strike'); ask=float(m.get('yes_ask_dollars') or 0)
        if line is None and kind!='ML': rejects['missing_strike']+=1;continue
        team=canon(sport,re.sub(r'\d+$','',m['ticker'].split('-')[-1]))
        r=dict(ticker=m['ticker'],event=m['event_ticker'],price=ask,ask_now=ask,
            player='Game total' if kind=='TOTAL' else team,team=team,leg=m['title'],
            game=g['game'],start_utc=g['start_utc'],sport=sport,event_id=g['event_id'],
            series=series,line=line,selection='yes',status=m['status'],kind='GAME' if kind else 'PROP',
            market=kind or prop,captured_at=m['_capture_utc'],schedule_url=g['schedule_url'],
            schedule_captured_at=g['schedule_captured_at'],espn_url=g['espn_url'],
            event_size_max=m['_combo_rules'].get('size_max'),ask_size=float(m.get('yes_ask_size_fp') or 0),
            certified=False,probability_status='SPECULATIVE_MODEL_ESTIMATE_NOT_CERTIFIED',flags=[],
            rejection_reasons=[],pregame_state=g['state'])
        if prop:
            name=m['title'].split(':')[0].strip();pl=players[sport].get(key(name))
            if not pl or prop not in pl['markets']:rejects['prop_no_matching_model']+=1;continue
            if canon(sport,pl['team']) not in (g['home'],g['away']):rejects['wrong_player_team']+=1;continue
            if sport=='nba' and str(pl.get('event_id'))!=g['event_id']:rejects['wrong_player_game']+=1;continue
            # Daily NFL export is TNF only: never reuse it for Nov 8/9 props.
            if sport=='nfl' and g['date']!='2026-11-05':rejects['future_nfl_prop_no_date_model']+=1;continue
            mod=pl['markets'][prop];pmf=mod.get('pmf');q=mod.get('quantiles')
            if pmf:
                if abs(sum(pmf)-1)>.003:rejects['invalid_pmf']+=1;continue
                raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])))
            elif q:
                raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=line for v in q)+.5)/(len(q)+1)))
            else:rejects['no_exact_distribution']+=1;continue
            p=calibrate(raw,cal['platt'][f'over|{sport}'])
            news=injuries[sport].get(key(name),{}); status=news.get('status','Not listed')
            role=roles.get((sport,key(name)))
            r.update(player=name,team=canon(sport,pl['team']),p=p,model_p=p,raw_p=raw,
                probability_source=f'{sport} daily production {mod["family"]} exact YES distribution; existing model-only Platt {cal["fitted_at"]}; no price input',
                model_generated=inputs[f'data/predictions/{sport}_2026-11-05.json']['generated'],
                features_asof=mod.get('features_asof'),family=mod['family'],
                injury_status=status,injury_comment=news.get('shortComment'),role_evidence=role,
                projected_minutes=pl.get('projected_minutes_adjusted'),sample_n=mod.get('sample_n'))
            if status.lower() not in ('not listed','active','probable'):r['rejection_reasons'].append('injury_not_clear')
            if any(w in json.dumps(news).lower() for w in ('minutes restriction','minutes limit','minute restriction','minute limit')):r['rejection_reasons'].append('minutes_restriction')
            if not role:r['rejection_reasons'].append('role_unconfirmed')
            elif role.get('injury_status'):
                r['rejection_reasons'].append('injury_on_role_source')
            if role and canon(sport,role['team'])!=canon(sport,pl['team']):
                r['rejection_reasons'].append('role_team_mismatch')
            if sport=='nba':
                participation=participation_review(sport,'2026-11-05',name,prop,payload=inputs['data/predictions/nba_2026-11-05.json'])
                if participation and not participation['resolved']:r['rejection_reasons'].append('participation_model_abstention')
                if pl.get('cold_start') or (pl.get('projected_minutes_adjusted') or 0)<25:r['rejection_reasons'].append('insufficient_stable_minutes')
            if series.endswith('PROT'):r['rejection_reasons'].append('protected_duplicate_not_selected')
        else:
            sim,meta=game_models[sport,g['event_id']]
            if kind=='TOTAL': side='over';r['team']=g['away']+'/'+g['home']
            else:
                if team not in (g['home'],g['away']):rejects['unknown_game_team']+=1;continue
                side='home' if team==g['home'] else 'away'
            kw=dict(selection='over' if kind in ('TOTAL','TEAM_TOTAL') else side)
            if kind=='TEAM_TOTAL': kw['team']=side;r['player']=team+' team total'
            raw=masses(sim,kind,-float(line) if kind=='SPREAD' else float(line or 0),**kw)
            mapped=calibrated_masses(raw,artifacts[sport]['calibrators'][kind])
            # Existing model CDF correction may inflate some tails. Use its
            # deflated estimate only; otherwise retain the existing raw model.
            p=min(raw['win'],mapped['win'])
            r.update(p=p,model_p=p,raw_p=raw['win'],model_cdf_p=mapped['win'],
                probability_source='existing joint-team-scores-recovery-v1 exact YES; min(raw mass, existing historical model CDF map); no price input',
                injury_status='not_applicable_team_market',role_evidence='not_applicable_team_market',**meta)
            if kind=='ML':r['leg']=team+' moneyline'
            if raw['push']>0:r['rejection_reasons'].append('nonzero_push_mass')
            if g['neutral']:r['flags'].append('neutral_site_not_explicit_model_feature')
            if kind=='SPREAD':r['rejection_reasons'].append('hard_winning_margin_alt_not_soft_yes')
        r['edge']=r['p']-ask
        if m['status']!='active':r['rejection_reasons'].append('market_not_active')
        if not .55<=ask<=.97:r['rejection_reasons'].append('ask_outside_55_97c')
        if g['state']!='pre' or dt(g['start_utc'])<now+timedelta(minutes=20):r['rejection_reasons'].append('pregame_20min_buffer')
        if r['p']<.60:r['rejection_reasons'].append('below_kalshi_model_floor_60pct')
        if r['p']<ask-1e-12:r['rejection_reasons'].append('ask_above_model_p')
        if r['edge']>.15+1e-12:r['rejection_reasons'].append('model_market_disagreement_over_15pp')
        if r['ask_size']<1:r['rejection_reasons'].append('no_displayed_ask_size')
        r['eligible']=not r['rejection_reasons']
        rows.append(r)
    rows.sort(key=lambda r:(r['start_utc'],r['game'],-r['p'],r['ticker']))
    save(DEST/'cands.json',rows)
    eligible=[r for r in rows if r['eligible']]
    save(BASE/'scoring_summary.json',dict(scored_at=now.isoformat(),scored=len(rows),eligible=len(eligible),
        skipped=dict(rejects),rejection_reasons=dict(Counter(x for r in rows for x in r['rejection_reasons'])),
        probability_status='SPECULATIVE, no certified selected-leg or joint hit probability'))
    print('scored',len(rows),'eligible',len(eligible),'skipped',dict(rejects),flush=True)
    for game in sorted({r['game'] for r in eligible}):
        rr=[r for r in eligible if r['game']==game]
        print(game,'n',len(rr),'best',[(r['ticker'],round(r['p'],4),r['price']) for r in sorted(rr,key=lambda r:-r['p'])[:4]],flush=True)

if __name__=='__main__': main()
