"""Offline NBA matchup study. Writes NEW N_* files only, SQLite mode=ro.

OPENBLAS_NUM_THREADS=1 python3 scripts/matchup_N_run.py [--reuse]
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
import sqlite3
import resource
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.matchup.nba_granular import State,STATS,GROUPS,VARIANTS,ordinal,shifted_probability
from models.harness import norm_name
from scripts import fit_cal_blend as fc
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
RAW=ROOT/'data/raw/matchup_N'
PT=ZoneInfo('America/Los_Angeles')
SEED=103031


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def stamp(s):
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('timestamp needs timezone')
    return d


def ptday(s):return stamp(s).astimezone(PT).date().isoformat()


def collect_inputs(completed_override=()):
    from scripts.model_reliability import model_source
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    c.execute('BEGIN')
    events={str(r['event_id']):dict(r) for r in c.execute("select * from events where league='nba'")}
    completed_override=tuple(str(e) for e in completed_override)
    for eid in completed_override:
        if eid not in events:raise ValueError('No canonical event for final override')
        events[eid]['completed']=True  # Research view ONLY; production DB remains read-only.
    unique={};excluded=Counter();live=Counter()
    def add(r,route,p,capture,result,graded_at):
        event=events.get(str(r['event_id']))
        if not event or not event.get('completed'):return
        market=(r.get('market') or '').removeprefix('PROP:');side=r.get('selection');start=r.get('start_utc') or event['start_utc']
        if not market.startswith('player_') or side not in ('over','under') or not r.get('player'):return
        if p is None or not 0<=float(p)<=1 or not capture or stamp(capture)>=stamp(start):excluded['missing_or_nonpregame']+=1;return
        day=ptday(start)
        if day>'2026-10-30':return
        live[(route,day,str(result))]+=1
        key=(route,str(r['event_id']),norm_name(r['player']),market,r.get('line'),side)
        if key not in unique:
            m=r.get('market_nv')
            if m is None:m=r.get('fair_prob')
            if m is None:m=r.get('market_prob')
            unique[key]=dict(route=route,league='nba',date=day,event_id=str(r['event_id']),player=norm_name(r['player']),market=market,line=r.get('line'),side=side,p=float(p),m=float(m) if m is not None and 0<m<1 else None,capture=capture,graded_at=graded_at,y=int(result=='win') if result in ('win','loss') else None,model_version=r.get('model_version'),id=r.get('id'),game_complete=True)
        elif result in ('win','loss') and unique[key]['y'] is None:
            unique[key].update(y=int(result=='win'),graded_at=graded_at)
    terminal='e.completed=1'
    if completed_override:terminal+=' or e.event_id in ('+','.join('?' for _ in completed_override)+')'
    query="select p.* from pick_log p join events e using(event_id) where p.league='nba' and ("+terminal+") and p.market like '%player_%' and ifnull(p.flags,'') not like '%placed_in_game%' order by p.shown_at,p.id"
    for rr in c.execute(query,completed_override):
        r=dict(rr)
        if model_source(r):add(r,'pick_log_raw',r.get('model_prob'),r.get('shown_at'),r.get('result'),r.get('graded_at'))
    for snap in c.execute("select * from list_snapshots where tag like 'list:top100_all:%' or tag like 'list:top50_props:%' or tag like 'list:alt50:%' or tag like 'list:unders%' order by created_at,id"):
        grades={r['idx']:dict(r) for r in c.execute('select * from list_grades where snapshot_id=?',(snap['id'],))}
        route=snap['tag'].rsplit(':',1)[0] if snap['tag']!='list:unders' else 'list:unders'
        for i,r in enumerate(json.loads(snap['rows_json'])):
            if r.get('league')!='nba' or r.get('prob_source')!='model' or r.get('calibration')=='market_blend':continue
            g=grades.get(i,{})
            if not g and r.get('pick_log_id'):
                rr=c.execute('select result,graded_at from pick_log where id=?',(r['pick_log_id'],)).fetchone();g=dict(rr) if rr else {}
            r['id']=f"list:{snap['id']}:{i}"
            add(r,route,r.get('hit_prob'),r.get('frozen_at') or r.get('shown_at') or snap['created_at'],g.get('result') or r.get('result'),g.get('graded_at') or r.get('graded_at'))
    for rr in c.execute("select * from forecasts where league='nba' and status='graded' and y is not null order by locked_at,id"):
        r=dict(rr);r['selection']='over'
        add(r,'forecast:'+r['model'],r.get('prob'),r.get('locked_at'),'win' if r['y']==1 else 'loss',r.get('graded_at'))
    c.close();allrows=list(unique.values());rows=[r for r in allrows if r['y'] is not None]
    # Explicit own freeze, independent of future recorder settlements.
    result=dict(extracted_at=datetime.now(timezone.utc).isoformat(),rows=rows,allrows=allrows,excluded=dict(excluded),live=[dict(route=k[0],date=k[1],result=k[2],n=v) for k,v in live.items()],collector='NBA-only streaming read-only snapshot; earliest receipt dedup')
    (OUT/'N_CONTRACTS.json').write_text(json.dumps(result,indent=1))
    return result


def load_boxes(include_pbp=True):
    # Reuse previously audited canonical schedule guard, not its older raw-union features.
    sys.path.insert(0,str(ROOT/'research/loop_runs/form_audit_2026-10-30'))
    from b_features import regular_event,CITY
    schedule={}
    paths=[]
    for folder in ('scoreboard','scoreboard_updates'):
        paths.extend((ROOT/'data/raw/nba_v2'/folder).glob('*.json'))
    paths.extend(RAW.glob('scoreboard_*.json'))
    for p in sorted(paths):
        for e in json.loads(p.read_text()).get('events',[]):
            if not regular_event(e):continue
            c=e['competitions'][0]
            if not c['status']['type'].get('completed'):continue
            teams={t['team']['displayName']:t['homeAway'] for t in c['competitors']}
            schedule[str(e['id'])]=dict(start=e['date'],teams=teams,home=next(t for t,v in teams.items() if v=='home'))
    games={};errors=Counter();files={}
    boxpaths=list((ROOT/'data/raw/nba_v2/box').glob('*.json'))+list((ROOT/'data/raw/nba_box').glob('*.json'))+list(RAW.glob('summary_*.json'))
    for path in boxpaths:
        d=json.loads(path.read_text());gid=str(d.get('id') or d.get('header',{}).get('id'))
        event=schedule.get(gid)
        if not event:continue
        if 'boxscore' in d:
            if not d.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed'):continue
            players=d['boxscore'].get('players',[])
        else:players=d.get('players',[])
        rows=[]
        for t in players:
            team=t['team']['displayName']
            if team not in event['teams']:continue
            opp=next(k for k in event['teams'] if k!=team)
            for s in t.get('statistics',[])[:1]:
                for a in s.get('athletes',[]):
                    vals=dict(zip(s.get('keys',[]),a.get('stats',[])))
                    def number(k):
                        v=str(vals.get(k,'0'))
                        try:
                            if ':' in v:
                                x,y=v.split(':');return float(x)+float(y)/60
                            return float(v)
                        except (ValueError,TypeError):return 0.
                    def pair(k,i):
                        try:return float(str(vals.get(k,'0-0')).split('-')[i])
                        except (ValueError,TypeError,IndexError):return 0.
                    minutes=number('minutes')
                    if a.get('didNotPlay') or minutes<=0:continue
                    athlete=a['athlete'];pos=athlete.get('position',{}).get('abbreviation','unknown')
                    # Keep full source position if supplied; G/F broad labels are not invented PG/SG.
                    broad='C' if 'C' in pos else 'G' if 'G' in pos else 'F' if 'F' in pos else 'unknown'
                    r=dict(gid=gid,pid=str(athlete['id']),name=athlete['displayName'],team=team,opponent=opp,
                        home=event['teams'][team]=='home',venue=event['home'],start=event['start'],date=ptday(event['start']),
                        position=broad,source_position=pos,starter=int(a.get('starter',False)),minutes=minutes,
                        points=number('points'),rebounds=number('rebounds'),assists=number('assists'),
                        threes=pair('threePointFieldGoalsMade-threePointFieldGoalsAttempted',0),
                        tpa=pair('threePointFieldGoalsMade-threePointFieldGoalsAttempted',-1),
                        fga=pair('fieldGoalsMade-fieldGoalsAttempted',-1),fgm=pair('fieldGoalsMade-fieldGoalsAttempted',0),
                        fta=pair('freeThrowsMade-freeThrowsAttempted',-1),pf=number('fouls'),blocks=number('blocks'),
                        orb=number('offensiveRebounds'),turnovers=number('turnovers'))
                    r['pra']=r['points']+r['rebounds']+r['assists'];rows.append(r)
        if rows and len({r['team'] for r in rows})==2:
            games[gid]=dict(event,rows=rows);files[gid]=str(path.relative_to(ROOT))
        else:errors['invalid_box']+=1
    from engine.matchup.nba_pbp import shot_counts,q1_stints
    pbp=Counter();seen=set()
    summary_paths=(list((ROOT/'data/raw/nba_v2/summary').glob('*.json'))+list(RAW.glob('summary_*.json'))) if include_pbp else []
    import contextlib
    with ((OUT/'N_Q1_STINTS.jsonl').open('w') if include_pbp else contextlib.nullcontext(None)) as stints:
        for path in summary_paths:
            d=json.loads(path.read_text());gid=str(d.get('id') or d.get('header',{}).get('id'))
            if gid in seen or gid not in games:continue
            seen.add(gid);rr=games[gid]['rows'];shots=shot_counts(d)
            n=sum(sum(v for k,v in values.items() if k.endswith('_a')) for values in shots.values())
            fga=sum(r['fga'] for r in rr)
            if fga>0 and .95<=n/fga<=1.02:
                for r in rr:r.update(shots.get(r['pid'],{}),pbp_measured=True)
                pbp['measured_games']+=1;pbp['measured_player_games']+=len(rr)
            else:pbp['shot_count_coverage_rejected']+=1
            q=q1_stints(d,rr)
            if q['valid'] and q.get('scoreboard_checks')!=2:q=dict(valid=False,reason='missing_quarter_scoreboard')
            pbp['q1_'+('valid' if q['valid'] else q['reason'])]+=1
            if q['valid']:stints.write(json.dumps(dict(event=gid,date=rr[0]['date'],**q))+'\n')
    flat=sorted([r for g in games.values() for r in g['rows']],key=lambda r:(r['date'],r['gid'],r['pid']))
    return flat,games,CITY,dict(files=files,errors=errors,pbp=dict(pbp),source_positions=dict(Counter(r['source_position'] for r in flat)))


def build():
    frozen=OUT/'N_CONTRACTS.json'
    inputs=json.loads(frozen.read_text()) if frozen.exists() else collect_inputs()
    rows,games,cities,inventory=load_boxes()
    byname=defaultdict(set)
    for r in rows:byname[norm_name(r['name'])].add(r['pid'])
    outcomes={(r['gid'],r['pid']):r for r in rows}
    requests=defaultdict(list);ex=Counter();supported={'player_'+s:s for s in STATS if s!='pra'}
    supported['player_points_rebounds_assists']='pra'
    for r0 in inputs['allrows']:
        r=dict(r0)
        if r['league']!='nba' or r['route']=='pick_log' or r['market'] not in supported:continue
        # pick_log_raw primary, saved lists separate. No duplicated calibrated arm.
        if r['line'] is None:continue
        ids=byname[r['player']]
        if len(ids)!=1:ex['identity_missing_or_ambiguous']+=1;continue
        pid=next(iter(ids));g=games.get(r['event_id']);box=outcomes.get((r['event_id'],pid))
        if not g or not box:ex['missing_completed_box']+=1;continue
        stat=supported[r['market']];value=box[stat]
        if value==r['line']:ex['push_grade_excluded']+=1;continue
        y=int(value>r['line']) if r['side']=='over' else int(value<r['line'])
        if r['y'] is None:
            r.update(y=y,graded_at=inputs['extracted_at'],grade_source='N_completed_final_box')
            ex['pending_receipt_independently_graded']+=1
        elif y!=r['y']:ex['grade_box_disagreement']+=1;continue
        else:r['grade_source']='saved_terminal_agrees_box'
        cut=min(r['date'],ptday(r['capture']))
        requests[cut].append(dict(r,pid=pid,stat=stat,cut=cut,actual=value,team=box['team']))
    byday=defaultdict(list)
    for r in rows:byday[r['date']].append(r)
    state=State(cities);train=[];pred=[]
    latest_publication=None
    for day in sorted(set(byday)|set(requests)):
        for r in requests[day]:
            if latest_publication and latest_publication>stamp(r['capture']):
                ex['prior_box_four_hour_embargo']+=1;continue
            g=games[r['event_id']];team=r['team'];opp=next(t for t in g['teams'] if t!=team)
            f=state.make(r['pid'],team,opp,team==g['home'],day)
            if not f:ex['short_history_or_team_change']+=1;continue
            assert f['asof']<day and f['prior_date']<day
            pred.append(dict(r,features=f))
        ff={}
        for r in byday[day]:
            f=state.make(r['pid'],r['team'],r['opponent'],r['home'],day)
            if f:
                ff[(r['gid'],r['pid'])]=f
                train.append(dict(date=day,start=r['start'],event=r['gid'],pid=r['pid'],features=f,
                                  actual=[r[s] for s in STATS]))
        state.update_day(byday[day],ff)
        if byday[day]:latest_publication=max(stamp(r['start'])+timedelta(hours=4) for r in byday[day])
        if day.endswith('-01'):print('N features',day,len(train),len(pred),'max_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    inventory.update(n_boxes=len(games),n_box_rows=len(rows),n_train=len(train),n_pred=len(pred),
                     exclusions=dict(ex),routes=dict(Counter(r['route'] for r in pred)),
                     raw_first=min(byday),raw_last=max(byday),
                     extracted_at=inputs['extracted_at'])
    # Source hashes certify which frozen input panel and code produced each replay.
    inventory['prereg_sha256']=hashlib.sha256((OUT/'N_PREREG.md').read_bytes()).hexdigest()
    inventory['max_rss_kib_build']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    data=dict(train=train,pred=pred,inventory=inventory)
    with (OUT/'N_INPUTS.pkl').open('wb') as file:pickle.dump(data,file,protocol=4)
    (OUT/'N_INVENTORY.json').write_text(json.dumps(inventory,indent=1))
    return data


def fit(train,cuts,shuffle=False):
    dates=np.array([r['date'] for r in train]);x=np.asarray([r['features']['x'] for r in train]);mu=np.asarray([r['features']['mu'] for r in train]);y=np.clip((np.asarray([r['actual'] for r in train])-mu)/np.maximum(mu,1),-3,3)
    result={}
    for cut in cuts:
        fold_time=datetime.fromisoformat(cut).replace(tzinfo=PT)
        mask=(dates<cut)&np.array([stamp(r['start'])+timedelta(hours=4)<fold_time for r in train])
        # Four hours after tip AND earlier PT date. Monthly folds are earlier still.
        assert all(d<cut for d in dates[mask])
        xx=x[mask];yy=y[mask].copy();dd=dates[mask]
        if shuffle:yy=yy[np.random.default_rng(SEED).permutation(len(yy))]
        weight=np.array([2**(-(ordinal(cut)-ordinal(d))/365) for d in dd])
        fits={}
        for group,cols in GROUPS.items():
            fitstat=[]
            for j in range(5):
                a=xx[:,j][:,cols];b=yy[:,j]
                fitstat.append(np.linalg.solve(a.T@(a*weight[:,None])+200*np.eye(len(cols)),a.T@(b*weight)).tolist())
            fits[group]=fitstat
        result[cut]=dict(weights=fits,n=int(mask.sum()),last_train=max(dd),first_train=min(dd))
    return result


def predict(data):
    pred=data['pred'];cuts=sorted({r['cut'][:7]+'-01' for r in pred});params=fit(data['train'],cuts)
    # Earlier-only cal_blend refit. Fits never use tests' features/outcomes.
    calrows=[dict(r,slate=r['date'],event=r['event_id']) for r in pred if r['route']=='pick_log_raw']
    folds=[]
    for day in sorted({r['date'] for r in pred}):
        tests=[r for r in pred if r['date']==day];capture=min(stamp(r['capture']) for r in tests)
        old=[r for r in calrows if r['date']<day and r.get('graded_at') and stamp(r['graded_at'])<capture]
        cp=fc.fit(old);folds.append(dict(date=day,n=len(old),max_date=max((r['date'] for r in old),default=None),capture=capture.isoformat(),max_grade=max((r['graded_at'] for r in old),default=None)))
        for r in tests:
            f=r['features'];j=STATS.index(r['stat']);cut=r['cut'][:7]+'-01'
            assert params[cut]['last_train']<cut<=r['cut']
            r['recipe_incumbent']=fc.apply(cp,r);r['candidate_raw']={};r['candidate_recipe']={}
            for group in VARIANTS:
                os.environ['NBA_MATCHUP_N_'+group.upper()]='1'
                cols=GROUPS.get(group,())
                delta=float(np.dot(np.asarray(f['x'][j])[list(cols)],params[cut]['weights'][group][j])) if cols else 0.
                p=shifted_probability(r['p'],f['mu'][j],r['line'],r['stat'],r['side'],group,delta,f['mixture'])
                r['candidate_raw'][group]=p;r['candidate_recipe'][group]=fc.apply(cp,dict(r,p=p))
            r['model_incumbent']=r['p']
    (OUT/'N_FITS.json').write_text(json.dumps(dict(count_fits=params,calibration=folds),indent=1))
    (OUT/'N_PREDICTIONS.json').write_text(json.dumps(pred,indent=1))
    return pred


def loss(y,p):
    p=np.clip(p,1e-6,1-1e-6)
    return -y*np.log(p)-(1-y)*np.log1p(-p)


def cluster_ci(events,values,draws=5000):
    events=np.asarray(events);values=np.asarray(values)
    ids,ix=np.unique(events,return_inverse=True)
    if len(ids)<2:return None
    n=np.bincount(ix);s=np.bincount(ix,weights=values);rng=np.random.default_rng(SEED);out=[]
    for k in range(0,draws,200):
        d=rng.integers(len(ids),size=(min(200,draws-k),len(ids)))
        out.extend((s[d].sum(axis=1)/n[d].sum(axis=1)).tolist())
    return np.quantile(out,[.025,.975]).tolist()


def reliability(y,p,events,dates):
    bins=[]
    for lo,hi in [(k/10,(k+1)/10) for k in range(10)]:
        ix=(p>=lo)&(p<hi if hi<1 else p<=hi)
        bins.append(dict(lo=lo,hi=hi,n=int(ix.sum()),mean_p=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None))
    tiers={}
    for name,lo,hi in [('60_70',.60,.70),('70_85',.70,.85),('85_plus',.85,1.00001),('63_85',.63,.85)]:
        ix=(p>=lo)&(p<hi)
        tiers[name]=dict(n=int(ix.sum()),games=len(set(events[ix])),dates=sorted(set(dates[ix])),mean_p=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None)
    return dict(ece=sum(b['n']*abs(b['mean_p']-b['hit']) for b in bins if b['n'])/max(1,len(y)),deciles=bins,tiers=tiers)


def top10(rows,a,b):
    selected=[]
    for p in (a,b):
        ids=[]
        for day in sorted({r['date'] for r in rows}):
            ix=[i for i,r in enumerate(rows) if r['date']==day]
            ids+=sorted(ix,key=lambda i:(-p[i],str(rows[i]['id']),rows[i]['market'],rows[i]['line']))[:10]
        selected.append(ids)
    games=sorted({rows[i]['event_id'] for ids in selected for i in ids});mat=np.zeros((len(games),4));lookup={g:i for i,g in enumerate(games)}
    for arm,ids in enumerate(selected):
        for i in ids:mat[lookup[rows[i]['event_id']],arm*2:arm*2+2]+=[rows[i]['y'],1]
    v=mat.sum(axis=0);rng=np.random.default_rng(SEED);vals=[];attempts=0
    while len(vals)<5000 and attempts<100:
        d=mat[rng.integers(len(mat),size=(200,len(mat)))].sum(axis=1);good=(d[:,1]>0)&(d[:,3]>0)
        vals.extend((d[good,2]/d[good,3]-d[good,0]/d[good,1]).tolist());attempts+=1
    return dict(n_before=int(v[1]),n_after=int(v[3]),hit_before=float(v[0]/v[1]),hit_after=float(v[2]/v[3]),
                hit_gain_ci=np.quantile(vals[:5000],[.025,.975]).tolist() if len(games)>1 and vals else None,draws=min(len(vals),5000))


def score(rows,group,recipe=False):
    a=np.array([r['recipe_incumbent' if recipe else 'p'] for r in rows]);b=np.array([r['candidate_recipe' if recipe else 'candidate_raw'][group] for r in rows]);y=np.array([r['y'] for r in rows]);ev=np.array([r['event_id'] for r in rows]);dates=np.array([r['date'] for r in rows])
    br=(a-y)**2-(b-y)**2;ll=loss(y,a)-loss(y,b)
    tiers={}
    for name,lo,hi in [('60_70',.60,.70),('70_85',.70,.85),('85_plus',.85,1.00001),('63_85',.63,.85)]:
        ix=(a>=lo)&(a<hi)
        tiers[name]=dict(n=int(ix.sum()),mean_before=float(a[ix].mean()) if ix.any() else None,
            mean_after=float(b[ix].mean()) if ix.any() else None,hit_before=float(y[ix].mean()) if ix.any() else None,
            hit_after=float(y[ix].mean()) if ix.any() else None,
            brier_gain=float(br[ix].mean()) if ix.any() else None,brier_ci=cluster_ci(ev[ix],br[ix]) if ix.any() else None,
            logloss_gain=float(ll[ix].mean()) if ix.any() else None,logloss_ci=cluster_ci(ev[ix],ll[ix]) if ix.any() else None)
    return dict(n=len(rows),games=len(set(ev)),dates=sorted(set(dates)),brier_gain=float(br.mean()),brier_ci=cluster_ci(ev,br),
        logloss_gain=float(ll.mean()),logloss_ci=cluster_ci(ev,ll),brier_before=float(np.mean((a-y)**2)),brier_after=float(np.mean((b-y)**2)),
        logloss_before=float(loss(y,a).mean()),logloss_after=float(loss(y,b).mean()),before=reliability(y,a,ev,dates),after=reliability(y,b,ev,dates),fixed_incumbent_tiers=tiers,top10=top10(rows,a,b))


def evaluate(pred):
    results={}
    for group in VARIANTS:
        panels={}
        for route in sorted({r['route'] for r in pred}):
            rows=[r for r in pred if r['route']==route and abs(r['candidate_raw'][group]-r['p'])>1e-10]
            if not rows:continue
            for recipe in (False,True):
                if recipe and route!='pick_log_raw':continue
                prefix=route+('/recipe' if recipe else '/saved_raw')
                cohorts={'all':rows,**{side:[r for r in rows if r['side']==side] for side in ('over','under')}}
                if route=='pick_log_raw':
                    cohorts.update({s:[r for r in rows if r['stat']==s] for s in STATS})
                    cohorts.update({d:[r for r in rows if r['date']==d] for d in sorted({r['date'] for r in rows})})
                for name,rs in cohorts.items():
                    if rs:panels[prefix+'/'+name]=score(rs,group,recipe)
        primary=panels.get('pick_log_raw/recipe/all',{})
        gate=bool(primary.get('brier_ci') and min(primary['brier_ci'])>0 and min(primary['logloss_ci'])>0)
        results[group]=dict(promoted=False,joint_loss_gate=gate,current_incumbent_certified=False,panels=panels,
            decision='NOT PROMOTED: current exact serving incumbent provenance not certified; joint loss and ranking gates also required.')
        print('N scored',group,'joint',gate,'Brier',primary.get('brier_gain'),flush=True)
    (OUT/'N_RESULTS.json').write_text(json.dumps(dict(draws=5000,seed=SEED,variants=results),indent=1))
    return results


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    if '--reuse' in sys.argv:
        with (OUT/'N_INPUTS.pkl').open('rb') as file:data=pickle.load(file)
    else:data=build()
    pred=predict(data);evaluate(pred)
    print(f'N: {len(VARIANTS)} granular NBA candidates tested; none promoted; max RSS KiB {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}; see N_RESULTS.json.',flush=True)
