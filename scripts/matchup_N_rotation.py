"""Announced role-OUT and Q1 on/off OOS extension; no production writes."""
import json
import os
from pathlib import Path
import sqlite3
import sys
from collections import defaultdict,Counter
from datetime import timedelta,datetime
from zoneinfo import ZoneInfo
import resource
import hashlib

import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_N_run import OUT,RAW,load_boxes,score,stamp,ptday
from engine.matchup.nba_rotation import Rotation,GROUPS,apply
from engine.matchup.nba_granular import STATS,ordinal
from scripts import fit_cal_blend as fc
PT=ZoneInfo('America/Los_Angeles');ET=ZoneInfo('America/New_York')


def q1_store():
    digest=hashlib.sha256()
    with (OUT/'N_Q1_STINTS.jsonl').open('rb') as file:
        for block in iter(lambda:file.read(1024*1024),b''):digest.update(block)
    path=RAW/('N_q1_stints_'+digest.hexdigest()[:12]+'.db')
    if not path.exists():
        # This is N's OWN new staging DB, never a production database.
        c=sqlite3.connect(path)
        c.execute('create table stints(day text,event text primary key,payload text)')
        for line in (OUT/'N_Q1_STINTS.jsonl').open():
            r=json.loads(line);c.execute('insert into stints values(?,?,?)',(r['date'],r['event'],line))
        c.execute('create index stints_day on stints(day)');c.commit();c.close()
    return sqlite3.connect(f'file:{path}?mode=ro',uri=True)


def build():
    sys.path.insert(0,str(ROOT/'research/loop_runs/form_audit_2026-10-30'))
    from b_features import injury
    rows,games,cities,inv=load_boxes(include_pbp=False)
    archive,snaps=injury.reports({r['team'] for r in rows});status=injury.Status(archive,snaps)
    pred=json.loads((OUT/'N_PREDICTIONS.json').read_text());requests=defaultdict(list);byday=defaultdict(list)
    for r in pred:requests[r['cut']].append(r)
    for r in rows:byday[r['date']].append(r)
    state=Rotation(cities);train=[];out=[];coverage=Counter();q1=q1_store()
    status_cache={}
    def features(pid,team,g,day,decision):
        targetday=stamp(g['start']).astimezone(ET).date().isoformat()
        key=(targetday,team,decision)
        if key not in status_cache:status_cache[key]=status.at(targetday,team,decision)
        ss,known,sources=status_cache[key]
        f=state.make(pid,team,day,ss,known)
        if f:
            f['report_decision']=decision.isoformat();f['report_sources']=sorted(sources)
        return f
    for day in sorted(set(byday)|set(requests)):
        status_cache.clear()
        for r in requests[day]:
            g=games[r['event_id']];team=r['features']['team']
            f=features(r['pid'],team,g,day,stamp(r['capture']))
            if f:
                assert f['asof']<day
                out.append(dict(r,features=f))
                coverage['posted_known_report']+=f['known_report'];coverage['posted_with_out']+=bool(f['outs']);coverage['posted_named_q1_pair']+=bool(f['named_pairs'])
        ff={}
        for r in byday[day]:
            f=features(r['pid'],r['team'],games[r['gid']],day,stamp(r['start'])-timedelta(minutes=30))
            if f:
                ff[(r['gid'],r['pid'])]=f
                train.append(dict(date=day,start=r['start'],event=r['gid'],pid=r['pid'],features=f,actual=[r[s] for s in STATS]))
                coverage['train_known_report']+=f['known_report'];coverage['train_with_out']+=bool(f['outs']);coverage['train_named_q1_pair']+=bool(f['named_pairs'])
        qgames=[json.loads(r[0]) for r in q1.execute('select payload from stints where day=?',(day,))]
        state.update(byday[day],ff,qgames)
        if day.endswith('-01'):print('N rotation features',day,len(train),len(out),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    q1.close()
    coverage.update(n_train=len(train),n_pred=len(out),n_archive_injury=len(archive),n_snapshot_injury=len(snaps),max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (OUT/'N_ROTATION_COVERAGE.json').write_text(json.dumps(dict(coverage),indent=2))
    return train,out,dict(coverage)


def run():
    train,pred,coverage=build();dates=np.array([r['date'] for r in train]);x=np.array([r['features']['x'] for r in train]);mu=np.array([r['features']['mu'] for r in train]);y=np.clip((np.array([r['actual'] for r in train])-mu)/np.maximum(mu,1),-3,3)
    params={}
    for cut in sorted({r['cut'][:7]+'-01' for r in pred}):
        at=datetime.fromisoformat(cut).replace(tzinfo=PT)
        mask=(dates<cut)&np.array([stamp(r['start'])+timedelta(hours=4)<at for r in train])
        w=np.array([2**(-(ordinal(cut)-ordinal(d))/365) for d in dates[mask]])
        fits={}
        for group,cols in GROUPS.items():
            fits[group]=[]
            for j in range(5):
                a=x[mask,j][:,cols];b=y[mask,j]
                fits[group].append(np.linalg.solve(a.T@(a*w[:,None])+200*np.eye(len(cols)),a.T@(b*w)).tolist())
        params[cut]=dict(n=int(mask.sum()),last_date=max(dates[mask]),weights=fits)
    # Reproduce identical earlier-only cal_blend fits from the ORIGINAL frozen primary panel.
    original=json.loads((OUT/'N_PREDICTIONS.json').read_text());calrows=[r for r in original if r['route']=='pick_log_raw'];cp={}
    for day in sorted({r['date'] for r in pred}):
        capture=min(stamp(r['capture']) for r in original if r['date']==day)
        old=[r for r in calrows if r['date']<day and r.get('graded_at') and stamp(r['graded_at'])<capture]
        cp[day]=fc.fit(old)
    maxparity=0
    for r in pred:
        f=r['features'];j=STATS.index(r['stat']);cut=r['cut'][:7]+'-01';r['candidate_raw']={};r['candidate_recipe']={}
        maxparity=max(maxparity,abs(fc.apply(cp[r['date']],r)-r['recipe_incumbent']))
        for group,cols in GROUPS.items():
            os.environ['NBA_MATCHUP_N_'+group.upper()]='1'
            delta=float(np.dot(np.array(f['x'][j])[list(cols)],params[cut]['weights'][group][j]))
            p=apply(r['p'],f['mu'][j],r['line'],r['stat'],r['side'],group,delta)
            r['candidate_raw'][group]=p;r['candidate_recipe'][group]=fc.apply(cp[r['date']],dict(r,p=p))
    results={}
    for group in GROUPS:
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
        p=panels.get('pick_log_raw/recipe/all',{})
        gate=bool(p.get('brier_ci') and min(p['brier_ci'])>0 and min(p['logloss_ci'])>0)
        results[group]=dict(promoted=False,joint_loss_gate=gate,current_incumbent_certified=False,panels=panels,decision='NOT PROMOTED; exploratory role-conditioned extension; full gate and serving parity required.')
        print('N rotation scored',group,p.get('n'),p.get('brier_gain'),p.get('brier_ci'),flush=True)
    coverage.update(recipe_baseline_max_abs_difference=maxparity,strict_asof_all=all(r['features']['asof']<r['cut'] and r['features']['prior_date']<r['cut'] for r in pred),
                    max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    assert maxparity<1e-12 and coverage['strict_asof_all']
    (OUT/'N_ROTATION_COVERAGE.json').write_text(json.dumps(coverage,indent=2))
    (OUT/'N_ROTATION_FITS.json').write_text(json.dumps(params,indent=1))
    (OUT/'N_ROTATION_PREDICTIONS.json').write_text(json.dumps(pred,indent=1))
    (OUT/'N_ROTATION_RESULTS.json').write_text(json.dumps(dict(draws=5000,seed=103031,variants=results,coverage=coverage),indent=1))
    print('N rotation: three additional candidates tested; no promotion; max RSS KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=='__main__':run()
