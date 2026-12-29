"""Exact college-game comparators from existing, unmodified repo artifacts."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import sys
import re
from sources import ROOT,BASE,GAME,save
sys.path.insert(0,str(ROOT))
from models.sport_priors.team_scores import panel,means,score_samples,masses,calibrated_masses

def dt(x):return datetime.fromisoformat(str(x).replace('Z','+00:00'))

def score(markets,source):
    import pandas as pd
    sys.path.insert(0,str(ROOT/'research/overnight_nov3/cbb_round_4'))
    from cbb4_common import ROUND3,HERE
    from absence_experiment import incumbent,apply_absence
    from score_kalshi import resolve_game,contract_probability,team_direction
    from models import gamelines_certified as rebuilt
    now=datetime.now(timezone.utc);public={};paths=[];counts=Counter();rows=[]
    for sport,path in [('cfb','football/college-football'),('cbb','basketball/mens-college-basketball')]:
        url=f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261105&limit=1000&groups=50'
        d,at=source.public(url)
        public[sport]=dict(url=url,captured_at=at,events=[dict(id=e['id'],date=e['date'],status=e['status'],shortName=e.get('shortName'),
            teams=[dict(homeAway=t['homeAway'],id=t['team']['id'],abbreviation=t['team']['abbreviation'],displayName=t['team']['displayName']) for t in e['competitions'][0]['competitors']]) for e in d.get('events',[])])
    save(BASE/'college_live_schedule.json',public)
    cal_path=HERE/'evaluation/paper_calibration.json';paths.append(cal_path)
    cal=json.loads(cal_path.read_text())
    rotation=pd.read_parquet(HERE/'features/rotation.parquet')
    frames={name:pd.read_parquet(ROUND3/f'features_final/{name}.parquet',filters=[('season','==',2027),('game_day','==','2026-11-05')]).merge(rotation,on='game_id',validate='one_to_one') for name in ('equal_weight','decay_60d')}
    preds=apply_absence(incumbent(frames['equal_weight'],frames['decay_60d'],cal['incumbent_calibrations']),cal['absence_calibration'])
    # Existing second model provides an independently fitted, deflated CDF.
    # Retain the lower existing-model estimate rather than invent a hair-cut.
    rebuilt_path=ROOT/'research/gamelines_rebuild_2026_11_04/production_artifacts.json';paths.append(rebuilt_path)
    prior=json.loads((ROOT/'research/gamelines_rebuild_2026_11_04/history_snapshot.json').read_text())['cbb']
    prior=[r for r in prior if r['date']<'2026-11-05']
    cols0=['game_id','home_id','away_id','season','raw_margin','raw_total','predicted_tempo','min_games']
    base_features=pd.read_parquet(ROOT/'data/cbb/features.parquet',columns=cols0,filters=[('game_day','==','2026-11-05')])
    targets=[dict(gid=str(r.game_id),home=str(r.home_id),away=str(r.away_id),date='2026-11-05',season=int(r.season),
        raw_margin=float(r.raw_margin),raw_total=float(r.raw_total),predicted_pace=float(r.predicted_tempo),min_games=int(r.min_games),home_score=None,away_score=None)
        for r in base_features.itertuples()]
    rebuilt_panels={r['gid']:r for r in rebuilt.panel(prior+targets,'cbb') if r['date']=='2026-11-05'}
    save(BASE/'cbb_rebuild_panel_receipt.json',list(rebuilt_panels.values()))
    live_cbb={e['id']:e for e in public['cbb']['events']}
    # Retain only today's live-source-matched scalar forecasts, not features.
    compact=preds[preds.game_id.astype(str).isin(live_cbb)].copy()
    cols=['game_id','game_day','home_abbr','away_abbr','home_name','away_name','home_display','away_display','mean_margin','sd_margin','mean_total','sd_total','p_home_win','home_prior_games','away_prior_games']
    save(BASE/'college_model_forecasts.json',json.loads(compact[[c for c in cols if c in compact]].to_json(orient='records')))
    artpath=ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json';paths.append(artpath)
    artifact=json.loads(artpath.read_text())['cfb']
    historical={}
    with (ROOT/'data/raw/cfb/games.jsonl').open() as f:
        for line in f:
            g=json.loads(line)
            if g.get('completed') and g['date']<'2026-11-05' and len(g['teams'])==2:historical[g['event']]=g
    from models.v2.cfb.data import parse_summary
    for p in (ROOT/'research/codex_allsports_2026-11-02/sources/cfb_summary').glob('*.json'):
        if '.receipt.' in p.name:continue
        gs,_=parse_summary(json.loads(p.read_text()))
        for g in gs:
            if g.get('completed') and g['date']<'2026-11-05' and len(g['teams'])==2:historical[g['event']]=g
    history=[]
    for g in historical.values():
        h=next(t for t in g['teams'] if t['home']);a=next(t for t in g['teams'] if not t['home'])
        history.append(dict(gid=g['event'],date=g['date'],season=int(g['season']),home=h['id'],away=a['id'],home_score=h['score'],away_score=a['score']))
    fixtures={};targets=[]
    for e in public['cfb']['events']:
        tt={t['homeAway']:t for t in e['teams']};h,a=tt['home'],tt['away'];fixtures[a['abbreviation']+h['abbreviation']]=e
        targets.append(dict(gid=e['id'],date='2026-11-05',season=2026,home=h['id'],away=a['id'],home_score=None,away_score=None))
    cfb={}
    for g in panel(history+targets,'cfb'):
        if g['date']!='2026-11-05':continue
        mu=means(g,artifact);cfb[g['gid']]=(score_samples(mu,artifact),dict(home_mean=mu[0],away_mean=mu[1],features_asof=g['features_asof']))
    groups=defaultdict(list)
    for m in markets:groups[m['event_ticker']].append(m)
    for event,mm in groups.items():
        sport='cbb' if event.startswith('KXNCAAMB') else 'cfb';g=None
        if sport=='cbb':
            try:g=resolve_game(event,mm,preds);e=live_cbb.get(str(g.game_id))
            except ValueError:counts['cbb|no_unambiguous_model_game']+=len(mm);continue
        else:e=fixtures.get(event.split('-')[1][7:])
        if not e:counts[sport+'|no_live_schedule_match']+=len(mm);continue
        if e['status']['type']['state']!='pre' or dt(e['date'])<now+timedelta(minutes=25):counts[sport+'|started_or_less_than_25min']+=len(mm);continue
        teams={t['homeAway']:t for t in e['teams']};home,away=teams['home']['abbreviation'],teams['away']['abbreviation']
        for m in mm:
            kind=GAME[m['ticker'].split('-')[0]];reject=[]
            if sport=='cbb':
                if kind!='TEAM_TOTAL':
                    try:retained,_=contract_probability(m,g)
                    except ValueError:counts['cbb|unsupported_contract_semantics']+=1;continue
                else:retained=1.
                team=home if kind=='TOTAL' else re.sub(r' (?:wins|over|under).*$', '',m.get('yes_sub_title') or m['title'],flags=re.I)
                if kind!='TOTAL':
                    try:team=home if team_direction(team,g)==1 else away
                    except ValueError:counts['cbb|team_mapping']+=1;continue
                row=rebuilt_panels.get(str(g.game_id))
                if row is None:counts['cbb|no_rebuild_panel']+=1;continue
                side='home' if team==home else 'away';kw=dict(team=side) if kind=='TEAM_TOTAL' else {}
                result=rebuilt.forecast('cbb','2026-11-05',dict(panel_row=row),kind,
                    'over' if kind in ('TOTAL','TEAM_TOTAL') else side,
                    -float(m['floor_strike']) if kind=='SPREAD' else float(m.get('floor_strike') or 0),**kw)
                p=min(retained,result['raw_prob'],result['prob'])
                if result['push']>1e-8:reject.append('nonzero_push_mass')
                meta=dict(probability_source='Existing gamelines-rebuild-v2 CBB; min(raw, calibrated, retained-round4 when supported); no price input',
                    features_asof=result['features_asof'],raw_p=result['raw_prob'],model_cdf_p=result['prob'],
                    retained_round4_p=retained,home_mean=result['home_mean'],away_mean=result['away_mean'],covariance=result['covariance'])
            else:
                if e['id'] not in cfb:counts['cfb|no_exact_game_model']+=1;continue
                sim,meta=cfb[e['id']];team=re.sub(r'\d+$','',m['ticker'].split('-')[-1]);kw=dict(selection='over')
                if kind in ('ML','SPREAD','TEAM_TOTAL'):
                    if team not in (home,away):counts['cfb|team_mapping']+=1;continue
                    side='home' if team==home else 'away'
                    if kind=='TEAM_TOTAL':kw['team']=side
                    else:kw['selection']=side
                raw=masses(sim,kind,-float(m['floor_strike']) if kind=='SPREAD' else float(m.get('floor_strike') or 0),**kw)
                mapped=calibrated_masses(raw,artifact['calibrators'][kind]);p=min(raw['win'],mapped['win'])
                if raw['push']>0:reject.append('nonzero_push_mass')
                meta=dict(meta,raw_p=raw['win'],model_cdf_p=mapped['win'],probability_source='Existing CFB joint-team-scores-recovery-v1; min(raw,historical CDF); no price input')
            ask=float(m.get('yes_ask_dollars') or 0)
            if m['status']!='active':reject.append('market_not_active')
            if not .55<=ask<=.97:reject.append('ask_outside_55_97c')
            if p<.60:reject.append('below_existing_kalshi_60pct_floor')
            if p<ask:reject.append('ask_above_model_p')
            if p-ask>.15+1e-12:reject.append('model_market_gap_over_15pp_requires_more_evidence')
            if float(m.get('yes_ask_size_fp') or 0)<1:reject.append('no_displayed_ask_size')
            rows.append(dict(ticker=m['ticker'],event=event,series=m['ticker'].split('-')[0],sport=sport,event_id=e['id'],game=f'{away} @ {home}',
                start_utc=e['date'],pregame_state='pre',player='Game total' if kind=='TOTAL' else team,team=away+'/'+home if kind=='TOTAL' else team,
                leg=m.get('yes_sub_title') or m['title'],market=kind,kind='GAME',line=m.get('floor_strike'),selection='yes',price=ask,ask_now=ask,
                p=p,model_p=p,edge=p-ask,ask_size=float(m.get('yes_ask_size_fp') or 0),status=m['status'],captured_at=m['captured_at'],
                event_size_max=m['event_size_max'],certified=False,probability_status='SPECULATIVE_MODEL_ESTIMATE_NOT_CERTIFIED',
                injury_status='team_market',role_evidence='team_market',schedule_url=public[sport]['url'],schedule_captured_at=public[sport]['captured_at'],
                rejection_reasons=reject,eligible=not reject,**meta))
    save(BASE/'college_comparison.json',dict(scored_by_cohort=dict(Counter(r['sport']+'|'+r['market'] for r in rows)),
        skipped=dict(counts),eligible_by_cohort=dict(Counter(r['sport']+'|'+r['market'] for r in rows if r['eligible'])),
        exclusion_reasons=dict(Counter(x for r in rows for x in r['rejection_reasons'])),
        source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        top_considered=[dict(ticker=r['ticker'],p=r['p'],ask=r['price'],reasons=r['rejection_reasons']) for r in sorted(rows,key=lambda r:-r['p'])[:15]]))
    print('College comparisons scored',len(rows),'eligible',sum(r['eligible'] for r in rows),flush=True)
    return rows
