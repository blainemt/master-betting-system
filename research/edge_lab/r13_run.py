"""R13 fixed relational matchup experiment. Offline, read-only data sources."""
from pathlib import Path
from collections import defaultdict, Counter
from bisect import bisect_left
from datetime import date
import sys, json, math, sqlite3, subprocess, gzip
import numpy as np
from scipy import sparse
from scipy.special import expit, logit
from scipy.optimize import minimize
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
from edge_lab.stats import bh
ROOT=r5.ROOT
RUN=ROOT/'research/loop_runs/edge_r13_2026-10-31'
COMMIT='d0679a9'
CONFIG=[(21,'basketball_nba','player_points',None),(22,'basketball_nba','player_rebounds',None),
        (23,'basketball_nba','player_assists',None),(24,'basketball_nba','player_threes',None),
        (25,'basketball_nba','player_points_rebounds_assists',None),(26,'icehockey_nhl','player_shots_on_goal',None)]

def teamname(s):
    s=''.join(c for c in s.lower() if c.isalnum())
    return {'laclippers':'losangelesclippers','lalakers':'losangeleslakers'}.get(s,s)

def histories(regular,files,sport):
    hist=defaultdict(list)
    for sp,gid in sorted(regular):
        if sp!=sport:continue
        path=files[sp,gid];d=json.loads(path.read_text())
        start=d.get('date') if sport=='basketball_nba' else d['startTimeUTC']
        day=r5.ev.utc(start).date().isoformat()
        if r5.season(day)>2025:continue
        if sport=='basketball_nba':
            for team in d.get('players',[]):
                name=teamname(team['team']['displayName'])
                for group in team.get('statistics',[])[:1]:
                    for a in group.get('athletes',[]):
                        v=dict(zip(group.get('keys',[]),a.get('stats',[])))
                        try: minutes=sum(float(x)/60**i for i,x in enumerate(str(v.get('minutes','0')).split(':')))
                        except ValueError:continue
                        if a.get('didNotPlay') or minutes<=0:continue
                        pid=str(a.get('athlete',{}).get('id',''))
                        if pid:hist[pid].append(dict(gid=gid,date=day,start=start,team=name,path=str(path.relative_to(ROOT))))
        else:
            for side in ('homeTeam','awayTeam'):
                t=d[side];name=teamname(t.get('placeName',{}).get('default','')+' '+t['commonName']['default'])
                for group in ('forwards','defense'):
                    for a in d.get('playerByGameStats',{}).get(side,{}).get(group,[]):
                        if a.get('toi') in (None,'0:00','00:00','0:00:00'):continue
                        hist[str(a['playerId'])].append(dict(gid=gid,date=day,start=start,team=name,path=str(path.relative_to(ROOT))))
    for rows in hist.values():rows.sort(key=lambda r:(r['date'],r['gid']))
    return hist

def build(db,sport,regular,files,receipt):
    cfg=[c for c in CONFIG if c[1]==sport];r5.CONFIG=CONFIG
    original=r5.ev.contracts;source={}
    def capture(*args,**kwargs):
        contracts,modal,coverage=original(*args,**kwargs)
        for row in modal:source[row['event_id'],row['market'],row['pid']]=[q for q in row['quotes'] if r5.valid(q)]
        return contracts,modal,coverage
    r5.ev.contracts=capture
    try:panels,exclusions,cov=r5.panel(db,sport,[c[2] for c in cfg],[],regular)
    finally:r5.ev.contracts=original
    hist=histories(regular,files,sport)
    for number,_,target,_ in cfg:
        kept=[];exc=Counter(exclusions.get(str(number),{}))
        for r in panels.get(number,[]):
            qs=source[r['event_id'],target,r['pid']]
            cutoff=min([r['date']]+[r5.ev.utc(q['snapshot_ts']).date().isoformat() for q in qs])
            h=hist.get(r['pid'],[]);stop=bisect_left([v['date'] for v in h],cutoff);past=h[max(0,stop-2):stop]
            if len(past)<2:exc['short_membership_history']+=1;continue
            if past[0]['team']!=past[1]['team']:exc['unstable_membership']+=1;continue
            if (date.fromisoformat(cutoff)-date.fromisoformat(past[-1]['date'])).days>14:exc['stale_membership']+=1;continue
            teams={(teamname(q['home']),teamname(q['away'])) for q in qs}
            if len(teams)!=1:exc['conflicting_quote_teams']+=1;continue
            home,away=next(iter(teams));own=past[-1]['team']
            if (own==home)+(own==away)!=1:exc['unmatched_membership']+=1;continue
            opponent=away if own==home else home
            r.update(own_team=own,opponent=opponent,home=int(own==home),history_cutoff=cutoff)
            receipt.write(json.dumps(dict(hypothesis=f'R13-{number-20:02}',event_id=r['event_id'],pid=r['pid'],line=r['line'],
                quotes=qs,history=past,cutoff=cutoff))+'\n')
            kept.append(r)
        panels[number]=kept;exclusions[str(number)]=dict(exc)
    return panels,exclusions,cov

def matrix(rows,fit):
    z=np.clip((np.array([r['features'][0] for r in rows])-fit['mean'])/fit['scale'],-5,5)
    x=sparse.csr_matrix(np.column_stack([np.ones(len(rows)),z,[r['home'] for r in rows]]))
    for kind,mapping in fit['maps'].items():
        rr=[];cc=[]
        for i,r in enumerate(rows):
            key=r['pid']+'|'+r['opponent'] if kind=='pair' else str(r[kind])
            if key in mapping:rr.append(i);cc.append(mapping[key])
        x=sparse.hstack([x,sparse.csr_matrix((np.ones(len(rr)),(rr,cc)),shape=(len(rows),len(mapping)))],format='csr')
    return x

def fit_predict(train,test,number,candidate):
    vals=np.array([r['features'][0] for r in train]);maps={}
    for kind in ('pid','own_team','opponent'):
        maps[kind]={v:i for i,v in enumerate(sorted({r[kind] for r in train}))}
    if candidate:
        counts=defaultdict(set)
        for r in train:counts[r['pid']+'|'+r['opponent']].add(r['event_id'])
        maps['pair']={v:i for i,v in enumerate(sorted(k for k,v in counts.items() if len(v)>=3))}
    fit=dict(mean=float(vals.mean()),scale=max(float(vals.std()),1e-6),maps=maps)
    x=matrix(train,fit);y=np.array([r['y'] for r in train]);off=logit([r['p0'] for r in train])
    def fun(beta):
        eta=off+x@beta
        return float(np.sum(np.logaddexp(0,eta)-y*eta)+10*(beta@beta)),np.asarray(x.T@(expit(eta)-y)).ravel()+20*beta
    opt=minimize(fun,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':2000,'ftol':1e-12,'gtol':1e-7})
    if not opt.success:raise RuntimeError(f'Frozen fit failed: {opt.message}')
    fit.update(coefficients=opt.x.tolist(),success=True,objective=float(opt.fun),max_abs_gradient=float(np.abs(opt.jac).max()))
    p=np.clip(expit(logit([r['p0'] for r in test])+matrix(test,fit)@opt.x),1e-6,1-1e-6)
    return p,fit

def main():
    RUN.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output(['git','show',COMMIT+':research/edge_lab/HYPOTHESES_R13.md'],cwd=ROOT)==(HERE/'HYPOTHESES_R13.md').read_bytes()
    r5.self_checks();r5.ev.outcomes=r5.safe_outcomes;r5.fit_predict=fit_predict
    regular,files=r5.regular_games();dbpath=ROOT/'data/odds_hist.db'
    before=r5.digest(dbpath)
    db=sqlite3.connect(f'file:{dbpath}?mode=ro',uri=True);db.row_factory=sqlite3.Row
    # Only a read snapshot; WAL readers do not take a write lock.
    db.execute('BEGIN');panels={};exclusions={};coverage={}
    with gzip.open(RUN/'quote_history_receipts.jsonl.gz','wt',compresslevel=1) as receipt:
        for sport in sorted({c[1] for c in CONFIG}):
            p,e,c=build(db,sport,regular,files,receipt);panels.update(p);exclusions.update(e);coverage[sport]=c
            print(sport,{k:len(v) for k,v in p.items()},flush=True)
    db.close();after=r5.digest(dbpath)
    result=dict(prereg_commit=COMMIT,protocol_sha256=r5.digest(HERE/'HYPOTHESES_R13.md'),runner_sha256=r5.digest(Path(__file__)),
        source_db_sha256=before,source_db_sha256_after=after,bootstrap_reps=9999,family_size=24,bh_level=.1,coverage=coverage,hypotheses=[],
        live_comparison='unavailable: no timestamp-safe archived current-live forecasts on this cohort',flags='OFF; research only; no production flag created',
        limitations=['Exposed historical data; chronological OOS, not blind confirmation.','Last-known membership is a proxy; trades between listed teams can misidentify the opponent.',
        'Historical cache revision/as-issued vintage uncertified.','Closing proxy only; no independent later closing quote or measured CLV.',
        'Fixed-fit game bootstrap omits training parameter uncertainty.','Zero network/Odds API calls and zero spend.'])
    predictions=[]
    with gzip.open(RUN/'panels.jsonl.gz','wt',compresslevel=6) as f:
        for num,rows in panels.items():
            for r in rows:f.write(json.dumps(dict(hypothesis=f'R13-{num-20:02}',**r))+'\n')
    for num,sport,target,_ in CONFIG:
        cohort=panels.get(num,[])
        try:h,rows=r5.evaluate(num,cohort)
        except RuntimeError as error:
            h=dict(unavailable=str(error));rows=[]
        h.update(id=f'R13-{num-20:02}',sport=sport,target=target,exclusions=exclusions.get(str(num),{}),
            eligible_test_n=sum(r['season']==2025 for r in cohort),eligible_test_games=len({r['event_id'] for r in cohort if r['season']==2025}))
        h['endpoints']={}
        vals=dict(A=[r['ll_gain_nv'] for r in rows],B=[r['ll_gain_base'] for r in rows],C=[r['profit'] for r in rows if r['selected']],
            D=[(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in rows])
        for e,key in enumerate('ABCD',1):
            seed=20261102+100*(num-20)+e
            h['endpoints'][key]=dict(r5.infer(vals[key],[r['sport']+'|'+r['event_id'] for r in rows if key!='C' or r['selected']],seed),seed=seed)
        if rows:
            pairs=h['candidatefit']['maps']['pair'];h['seen_pair_test_n']=sum(r['pid']+'|'+r['opponent'] in pairs for r in rows)
        result['hypotheses'].append(h);predictions.extend(dict(hypothesis=h['id'],**r) for r in rows)
        print(h['id'],h['endpoints'],flush=True)
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    for e,q in zip(endpoints,bh([e['p'] for e in endpoints])):e['q']=q
    for h in result['hypotheses']:
        c=h['endpoints']['C'];h['roi_bh_discovery']=bool(c['q']<=.1 and c['effect'] is not None and c['effect']>0)
        h['go']=bool(c['n']>=200 and c['games']>=100 and all(e['q']<=.1 and e['ci'][0] is not None and e['ci'][0]>0 for e in h['endpoints'].values()))
        h['promoted']=False
    result['survivors']=[h['id'] for h in result['hypotheses'] if h['roi_bh_discovery']]
    result['go']=[h['id'] for h in result['hypotheses'] if h['go']]
    result['fdr_discoveries']=[dict(hypothesis=h['id'],endpoint=k,**e) for h in result['hypotheses'] for k,e in h['endpoints'].items() if e['q']<=.1 and e['effect'] is not None and e['effect']>0]
    # All prior-game files used to resolve identity, including unquoted appearances.
    sources=set(r5.REGULAR_METADATA_FILES)|{p for (sp,gid),p in files.items() if sp in {c[1] for c in CONFIG}}
    result['source_files']=[dict(path=str(p.relative_to(ROOT)),sha256=r5.digest(p)) for p in sorted(sources)]
    with gzip.open(RUN/'predictions.jsonl.gz','wt',compresslevel=6) as f:
        for r in predictions:f.write(json.dumps(r,default=lambda v:v.item())+'\n')
    for name in ('predictions','panels','quote_history_receipts'):result[name+'_sha256']=r5.digest(RUN/(name+'.jsonl.gz'))
    (HERE/'results_r13.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('FDR:',result['fdr_discoveries'],'GO:',result['go'],flush=True)
if __name__=='__main__':main()
