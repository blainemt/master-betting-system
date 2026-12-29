"""Read-only Nov 5 PT builder. No placement imports, account reads or mutations.

Keep only eligible candidates and count exclusions; never persist market dumps.
Existing model probabilities are computed separately from live quotes.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
sys.dont_write_bytecode = True
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
from urllib.parse import urlencode
import urllib.request
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint

ROOT = Path('/workspace/master-betting')
BASE = ROOT/'research/codex_nov5_today_only'
DEST = ROOT/'research/live_snipe/nov5/today_only'
OLD = ROOT/'research/codex_nov5_best_mix'
DAY = '2026-11-05'
PT = ZoneInfo('America/Los_Angeles')
PATHS = dict(nba='basketball/nba', nhl='hockey/nhl', nfl='football/nfl',
             cbb='basketball/mens-college-basketball', cfb='football/college-football')
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OLD))
import sources as old_sources
from research.codex_nov5_spec_alts.score_spec import key, canon, kalshi, dt
from models.sport_priors.team_scores import score_samples
from engine import leg_floor

def read(p): return json.loads(Path(p).read_text())
def stamp(): return datetime.now(timezone.utc).isoformat()
def save(p, value):
    assert p.parent in (BASE, DEST)
    with p.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

class Source:
    def __init__(self):
        self.receipts = []
        self.auth = {}
        exec(Path('/tmp/kq.py').read_text().split('import sys')[0], self.auth)
    def public(self, url):
        at = stamp()
        with urllib.request.urlopen(url, timeout=30) as f: data = json.load(f)
        self.receipts.append(dict(method='GET', url=url, captured_at=at, status=200))
        return data, at
    def get(self, path):
        assert path.startswith(('/trade-api/v2/markets?',
                               '/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R'))
        at = stamp()
        status, data = self.auth['req']('GET', path)
        self.receipts.append(dict(method='GET', path=path.split('?')[0], captured_at=at, status=status))
        if status != 200: raise RuntimeError(('GET failed', status))
        return data, at

def schedules(source):
    def pull(item):
        sport, path = item
        url = f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261105&limit=1000'
        if sport in ('cbb', 'cfb'): url += '&groups=50'
        data, at = source.public(url)
        return sport, data, at, url
    out = {}; evidence = {}; counts = Counter(); now = datetime.now(timezone.utc)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for sport, data, at, url in pool.map(pull, PATHS.items()):
            evidence[sport] = {'20261105': dict(url=url, captured_at=at, payload=data)}
            for e in data.get('events', []):
                c = e['competitions'][0]
                tt = {t['homeAway']:t['team'] for t in c['competitors']}
                home, away = [tt[s]['abbreviation'] for s in ('home', 'away')]
                if sport in ('nba', 'nhl', 'nfl'): home, away = canon(sport,home), canon(sport,away)
                local = dt(e['date']).astimezone(PT)
                state = e['status']['type']['state']
                g = dict(sport=sport,event_id=str(e['id']),home=home,away=away,game=f'{away} @ {home}',
                         date=local.date().isoformat(),start_utc=e['date'],tip_pt=local.isoformat(),
                         state=state,schedule_url=url,schedule_captured_at=at,
                         home_id=tt['home']['id'],away_id=tt['away']['id'])
                if g['date'] != DAY: counts[sport+'|same_day_filter'] += 1
                elif state != 'pre' or dt(e['date']) < now+timedelta(minutes=20):
                    counts[sport+'|started_or_under_20min'] += 1
                else: out[sport, str(e['id'])] = g
    print('Verified usable games', [(g['game'],g['tip_pt']) for g in out.values()], flush=True)
    return out, evidence, counts

def pro_evidence(source, evidence, games):
    def injuries(sport):
        url=f'https://site.api.espn.com/apis/site/v2/sports/{PATHS[sport]}/injuries?limit=1000'
        data, at=source.public(url)
        return sport,dict(url=url,captured_at=at,payload=data)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for sport, w in pool.map(injuries, ('nba','nhl','nfl')): evidence[sport]['injuries']=w
    teams=sorted({t for (s,_),g in games.items() if s=='nba' for t in (g['home_id'],g['away_id'])})
    def depth(tid):
        url=f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/depthcharts'
        data,at=source.public(url);roles=[]
        for chart in data.get('depthchart',[]):
            for pos,p in chart.get('positions',{}).items():
                for rank,a in enumerate(p.get('athletes',[])[:3]):
                    roles.append(dict(name=a['displayName'],athlete_id=a['id'],position=pos,rank=rank+1))
        return dict(team=data.get('team',{}).get('abbreviation'),url=url,captured_at=at,
                    source_timestamp=data.get('timestamp'),roles=roles)
    with ThreadPoolExecutor(max_workers=4) as pool: depths=list(pool.map(depth,teams))
    evidence['depths']=dict(nba=depths,nfl=[])

def models():
    paths=[ROOT/'data/iteration/cal_blend_v1.json',
           ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json',
           ROOT/'research/codex_nov5_spec_alts/game_model_forecasts.json']
    pred={};players={}
    for sport in ('nba','nhl'):
        p=ROOT/f'data/predictions/{sport}_{DAY}.json';paths.append(p)
        pred[sport,DAY]=read(p)
        players[sport,DAY]={key(p['display']):p for p in pred[sport,DAY]['players'].values()}
    save(BASE/'model_hashes.json',{str(p.relative_to(ROOT)):digest(p) for p in paths})
    return pred,players,read(paths[1]),read(paths[2]),read(paths[0])

def load_pro_scorer():
    # Reuse the exact scorer without modifying another run or its output paths.
    spec=importlib.util.spec_from_file_location('today_pro_score',OLD/'run.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.BASE=BASE;module.DEST=DEST;module.models=models
    module.save=lambda *args:None  # No near-miss rows or bulk captures.
    return module

def collect(source, games):
    data,at=source.get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    c=data.get('multivariate_contract',data);counts=Counter();events=[]
    # College aliases are date-specific, already forecast from strictly earlier inputs.
    college=read(OLD/'college_model_forecasts.json')
    fixtures=defaultdict(set)
    for (s,eid),g in games.items():
        if s in ('nba','nhl','nfl'): fixtures[s].add(kalshi(s,g['away'])+kalshi(s,g['home']))
        else:
            fixtures[s].add(g['away']+g['home'])
            for r in college:
                if str(r['game_id'])==eid: fixtures[s].add(r['away_abbr']+r['home_abbr'])
    for e in c['associated_events']:
        ticker=e['ticker'];series=ticker.split('-')[0]
        sport=next((s for s,p in [('nba','KXNBA'),('nhl','KXNHL'),('nfl','KXNFL'),('cbb','KXNCAAMB'),('cfb','KXNCAAF')] if series.startswith(p)),None)
        if not sport: continue
        token=ticker.split('-')[1]
        try: event_day=datetime.strptime(token[:7],'%y%b%d').date().isoformat()
        except ValueError: counts['unparseable_event_date']+=1;continue
        if event_day != DAY:
            counts['same_day_filter']+=1;counts[sport+'|same_day_filter']+=1
            if event_day>DAY: counts['future_day_rejected']+=1
            else: counts['past_day_rejected']+=1
            continue
        if token[7:] not in fixtures[sport]: counts[sport+'|no_usable_verified_fixture']+=1;continue
        if series not in old_sources.PROP and series not in old_sources.GAME:
            counts[sport+'|unsupported_exact_model_series']+=1;continue
        events.append(e)
    def pull(e):
        out=[];cursor=''
        while True:
            q=dict(event_ticker=e['ticker'],limit=1000)
            if cursor:q['cursor']=cursor
            data,at=source.get('/trade-api/v2/markets?'+urlencode(q))
            for m in data.get('markets',[]):
                assert m['event_ticker']==e['ticker']
                m.update(captured_at=at,event_size_max=e.get('size_max'));out.append(m)
            cursor=data.get('cursor')
            if not cursor:break
        return out
    with ThreadPoolExecutor(max_workers=4) as pool: markets=[m for rows in pool.map(pull,events) for m in rows]
    print('Market GETs complete:',len(markets),'markets in',len(events),'events; future events rejected',counts['future_day_rejected'],flush=True)
    return markets,counts,c.get('size_max')

def score_college(markets,games):
    import pandas as pd
    sys.path.insert(0,str(ROOT/'research/cbb'))
    from score_kalshi import resolve_game, contract_probability, team_direction
    from models import gamelines_certified as rebuilt
    preds=pd.DataFrame(read(OLD/'college_model_forecasts.json'))
    panels={r['gid']:r for r in read(OLD/'cbb_rebuild_panel_receipt.json')}
    grouped=defaultdict(list);rows=[];counts=Counter()
    for m in markets: grouped[m['event_ticker']].append(m)
    for event,mm in grouped.items():
        if not event.startswith('KXNCAAMB'):
            counts['cfb|no_remaining_pregame_model_fixture']+=len(mm);continue
        try:g=resolve_game(event,mm,preds)
        except ValueError:counts['cbb|no_unambiguous_model_game']+=len(mm);continue
        game=games.get(('cbb',str(g.game_id)));panel=panels.get(str(g.game_id))
        if not game or not panel:counts['cbb|no_same_day_verified_model']+=len(mm);continue
        for m in mm:
            kind=old_sources.GAME[m['ticker'].split('-')[0]];reasons=[]
            try:
                retained=1. if kind=='TEAM_TOTAL' else contract_probability(m,g)[0]
                title=m.get('yes_sub_title') or m['title']
                label=re.sub(r' (?:wins|over|under).*$', '',title,flags=re.I)
                side='home' if kind=='TOTAL' or team_direction(label,g)==1 else 'away'
                kw=dict(team=side) if kind=='TEAM_TOTAL' else {}
                result=rebuilt.forecast('cbb',DAY,dict(panel_row=panel),kind,
                    'over' if kind in ('TOTAL','TEAM_TOTAL') else side,
                    -float(m['floor_strike']) if kind=='SPREAD' else float(m.get('floor_strike') or 0),**kw)
            except ValueError:counts['cbb|unsupported_contract_semantics']+=1;continue
            p=min(retained,result['raw_prob'],result['prob']);ask=float(m.get('yes_ask_dollars') or 0)
            if result['push']>1e-8:reasons.append('nonzero_push_mass')
            if m['status']!='active':reasons.append('market_not_active')
            if not .55<=ask<=.97:reasons.append('ask_outside_55_97c')
            if p<.60:reasons.append('below_existing_kalshi_60pct_floor')
            if ask>p:reasons.append('ask_above_model_p')
            if p-ask>.15+1e-12:reasons.append('model_market_gap_over_15pp_requires_more_evidence')
            if float(m.get('yes_ask_size_fp') or 0)<1:reasons.append('no_displayed_ask_size')
            team=game[side] if kind!='TOTAL' else game['away']+'/'+game['home']
            rows.append(dict(ticker=m['ticker'],event=event,series=m['ticker'].split('-')[0],sport='cbb',
                event_id=game['event_id'],game=game['game'],start_utc=game['start_utc'],pregame_state='pre',
                player='Game total' if kind=='TOTAL' else team,team=team,leg=title,market=kind,kind='GAME',
                line=m.get('floor_strike'),selection='yes',price=ask,ask_now=ask,p=p,model_p=p,edge=p-ask,
                ask_size=float(m.get('yes_ask_size_fp') or 0),status=m['status'],captured_at=m['captured_at'],
                event_size_max=m['event_size_max'],certified=False,
                probability_status='SPECULATIVE_MODEL_ESTIMATE_NOT_CERTIFIED',
                probability_source='Existing gamelines-rebuild-v2; min(raw, calibrated, retained-round4 scalar forecast where supported); no quote inputs',
                features_asof=result['features_asof'],raw_p=result['raw_prob'],model_cdf_p=result['prob'],
                retained_round4_p=retained,home_mean=result['home_mean'],away_mean=result['away_mean'],covariance=result['covariance'],
                injury_status='team_market',role_evidence='team_market',schedule_url=game['schedule_url'],
                schedule_captured_at=game['schedule_captured_at'],rejection_reasons=reasons,eligible=not reasons))
    return rows,counts

def refresh(source,rows,games):
    by={};drops=Counter()
    for start in range(0,len(rows),70):
        data,at=source.get('/trade-api/v2/markets?'+urlencode(dict(tickers=','.join(r['ticker'] for r in rows[start:start+70]),limit=1000)))
        for m in data.get('markets',[]):by[m['ticker']]=(m,at)
    # Independently repeat the schedule GETs at selection, not just initial capture.
    current,_,_=schedules(source);out=[];now=datetime.now(timezone.utc)
    for r in rows:
        g=current.get((r['sport'],r['event_id']));item=by.get(r['ticker'])
        if not g or g['date']!=DAY: drops['schedule_not_same_day_pregame_20min']+=1;continue
        if not item:drops['missing_market']+=1;continue
        m,at=item;ask=float(m.get('yes_ask_dollars') or 0)
        if (m['status']!='active' or m.get('event_ticker')!=r['event'] or m.get('floor_strike')!=r['line'] or
            not .55<=ask<=.97 or ask>r['p']+1e-12 or r['p']-ask>.15+1e-12 or
            float(m.get('yes_ask_size_fp') or 0)<1):drops['live_quote_gates']+=1;continue
        out.append(dict(r,price=ask,ask_now=ask,edge=r['p']-ask,captured_at=at,
            ask_size=float(m['yes_ask_size_fp']),start_utc=g['start_utc'],tip_pt=g['tip_pt'],
            local_start_date=g['date'],schedule_url=g['schedule_url'],schedule_captured_at=g['schedule_captured_at']))
    return out,drops,current

def dependence(rows,games):
    """Allow only demonstrably weak game-market pairs; abstain on prop pairs.

    No player joint model is available, so no within-game prop pair is admitted.
    Game-market pair phi correlations use existing paired team-score residuals.
    """
    artifacts=read(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json')
    sims={};indicators={};pairs=[];incompatible=[]
    for i,r in enumerate(rows):
        if r['kind']!='GAME':continue
        k=(r['sport'],r['event_id']);g=games[k]
        if k not in sims:
            if r['sport']=='cbb':
                # Deterministic correlation screening only; no joint hit chance.
                sims[k]=np.maximum(0,np.rint(np.random.default_rng(20261105).multivariate_normal(
                    [r['home_mean'],r['away_mean']],r['covariance'],100000))).astype(np.int16)
            else:sims[k]=score_samples([r['home_mean'],r['away_mean']],artifacts[r['sport']])
        sim=sims[k];home=r['team']==g['home'];kind=r['market'];line=float(r['line'] or 0)
        if kind=='TOTAL':v=sim.sum(1)>line
        elif kind=='TEAM_TOTAL':v=sim[:,0 if home else 1]>line
        else:v=(sim[:,0]-sim[:,1])*(1 if home else -1)>(line if kind=='SPREAD' else 0)
        indicators[i]=v
    for i,a in enumerate(rows):
        for j in range(i+1,len(rows)):
            b=rows[j]
            if (a['sport'],a['event_id'])!=(b['sport'],b['event_id']):continue
            reason=None;rho=None
            if i not in indicators or j not in indicators:reason='no_joint_player_dependence_evidence'
            else:
                rho=float(np.corrcoef(indicators[i],indicators[j])[0,1])
                if not math.isfinite(rho) or abs(rho)>.20:reason='absolute_pair_phi_exceeds_0.20'
                elif a['market']==b['market']:reason='same_family_nested_or_opposing_outcomes'
            if reason:incompatible.append((i,j))
            else:pairs.append(dict(a=a['ticker'],b=b['ticker'],phi=rho,samples=len(indicators[i])))
    return incompatible,pairs

def solve(rows,target,cap,incompatible,fixed,max_size):
    n=len(rows)
    if not n:return None,dict(status='empty_pool')
    constraints=[[-math.log(r['price']) for r in rows]];lo=[math.log({100:150,250:375,500:750}[target])];hi=[np.inf]
    for game in sorted({(r['sport'],r['event_id']) for r in rows}):
        constraints.append([int((r['sport'],r['event_id'])==game) for r in rows]);lo.append(0);hi.append(cap)
    for i,j in incompatible:
        v=np.zeros(n);v[i]=v[j]=1;constraints.append(v);lo.append(0);hi.append(1)
    if max_size:
        constraints.append(np.ones(n));lo.append(0);hi.append(max_size)
    lower=np.array([int(r['ticker'] in fixed) for r in rows],dtype=float)
    result=milp(np.array([-math.log(r['p'])+.005+i*1e-9 for i,r in enumerate(rows)]),
        integrality=np.ones(n),bounds=Bounds(lower,np.ones(n)),
        constraints=LinearConstraint(np.array(constraints),lo,hi),options=dict(time_limit=12,mip_rel_gap=.002))
    meta=dict(status=int(result.status),message=result.message,max_legs_per_game=cap,
              objective='sum -log(model p)+0.005 per leg; ranking only; no joint probability')
    if result.x is None:return None,meta
    return [r for i,r in enumerate(rows) if result.x[i]>.5],meta

def main():
    assert not any(DEST.glob('chosen_T*')), 'Published chosen files are immutable; use a new diagnostic name.'
    source=Source();games,evidence,sched_counts=schedules(source)
    markets,event_counts,max_size=collect(source,games)
    pro_evidence(source,evidence,games)
    module=load_pro_scorer()
    # Filter before the reused scorer; it can never see a future-day market.
    pro=[m for m in markets if not m['ticker'].startswith('KXNCAA')]
    rows,summary=module.score(pro,evidence)
    colleges,college_counts=score_college([m for m in markets if m['ticker'].startswith('KXNCAA')],games)
    rows+=colleges
    eligible,drops,games=refresh(source,[r for r in rows if r['eligible']],games)
    eligible.sort(key=lambda r:(-r['edge'],-r['p'],r['ticker']))
    save(DEST/'cands_eligible.json',eligible)
    save(BASE/'schedule_verified.json',list(games.values()))
    exclude=dict(captured_at=stamp(),date=DAY,timezone='America/Los_Angeles',
        same_day_filter=event_counts['same_day_filter'],future_day_rejected=event_counts['future_day_rejected'],
        event_filter_counts=dict(event_counts),event_count_units='collection associated events, before market GETs',
        schedule_exclusions=dict(sched_counts),pro_scoring=summary,college_skipped=dict(college_counts),
        scored_by_cohort=dict(Counter(r['sport']+'|'+r['market'] for r in rows)),
        exclusions_by_cohort={c:dict(Counter(x for r in rows if r['sport']+'|'+r['market']==c for x in r['rejection_reasons']))
            for c in sorted({r['sport']+'|'+r['market'] for r in rows})},
        refresh_drops=dict(drops),eligible=len(eligible),
        eligible_by_cohort=dict(Counter(r['sport']+'|'+r['market'] for r in eligible)))
    save(DEST/'exclusion_summary.json',exclude)
    incompatible,pairs=dependence(eligible,games)
    save(BASE/'dependence_screen.json',dict(allowed_weak_game_pairs=pairs,
        blocked_pair_count=len(incompatible),max_absolute_phi=.20,
        limitation='Model-based pair correlations only; no calibrated joint chance. No same-game prop pairs without joint evidence.'))
    built=datetime.now(timezone.utc);tickets=[];fixed=set();solvers={}
    for target in (100,250,500):
        attempts=[];legs=None
        for cap in (1,2,3):
            legs,meta=solve(eligible,target,cap,incompatible,fixed,max_size);attempts.append(meta)
            if legs is not None:break
        solvers[str(target)]=attempts
        if legs is None:
            save(DEST/f'chosen_T{target}.blocked.json',dict(status='BLOCKED',target=target,suggested_MIN_MULT=target,
                minimum_posted={100:100/.7,250:360,500:720}[target],
                reason='No feasible honest same-day model-scored ticket with 20-minute buffer and evidenced weak within-game dependence. Future games and unsupported prop stacks are excluded.',
                eligible_candidates=len(eligible),physical_games=len({(r['sport'],r['event_id']) for r in eligible}),solver=attempts))
            print('BLOCKED T'+str(target),flush=True);continue
        legs.sort(key=lambda r:(r['start_utc'],r['game'],r['ticker']));fixed={r['ticker'] for r in legs}
        now=datetime.now(timezone.utc)
        assert all(r['local_start_date']==DAY and r['pregame_state']=='pre' and dt(r['start_utc'])>=now+timedelta(minutes=20) for r in legs)
        assert all(r['p']==r['model_p'] and r['price']<=r['p'] and now-dt(r['captured_at'])<timedelta(minutes=3) for r in legs)
        assert not leg_floor.check_slip([dict(r,model_prob=r['p']) for r in legs],'kalshi')
        prod=math.prod(r['price'] for r in legs);assert .7/prod>=target
        path=DEST/f'chosen_T{target}.json';save(path,dict(prod_ask=prod,legs=legs))
        tickets.append(dict(target=target,suggested_MIN_MULT=target,posted_multiplier=1/prod,
            file=str(path.relative_to(ROOT)),sha256=digest(path),legs=len(legs),
            physical_games=len({(r['sport'],r['event_id']) for r in legs}),
            mix=dict(Counter(r['kind'] for r in legs)),max_all_in_dollars=1.5,
            selection_expires_utc=min((dt(r['start_utc'])-timedelta(minutes=20)).isoformat() for r in legs)))
        print('READY T'+str(target),round(1/prod,2),'x',len(legs),'legs',flush=True)
    save(BASE/'construction.json',solvers)
    save(BASE/'ticket_summary.json',dict(built_at=built.isoformat(),tickets=tickets,
        max_all_in_per_ticket=1.5,max_extra_all_in_total=4.5,fees_included=True,
        probability_status='Speculative marginal model estimates; no calibrated joint chance available',
        authorization='Blaine t846u/t847u: three new same-day tickets; prior seven untouched',
        execution_requirement='Actual fill must independently clear MIN_MULT and $1.50 all-in including fees. Posted multiplier is indicative only; no RFQ or execution performed.'))
    save(BASE/'get_receipts.json',source.receipts)
    paths=[OLD/'college_model_forecasts.json',OLD/'cbb_rebuild_panel_receipt.json',
           ROOT/'research/gamelines_rebuild_2026_11_04/production_artifacts.json',OLD/'run.py',
           ROOT/'research/codex_nov5_spec_alts/capture/nhl_roles.json']
    save(BASE/'additional_input_hashes.json',{str(p.relative_to(ROOT)):digest(p) for p in paths})
    print('DONE',len(eligible),'eligible candidates',exclude['eligible_by_cohort'],flush=True)

if __name__=='__main__': main()
