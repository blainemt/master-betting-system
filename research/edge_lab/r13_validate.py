"""Independent R13 raw-source, forecast, fit and whole-game inference audit.
Does not call the R13 runner, fitter, feature builder or inference routines.
"""
from pathlib import Path
from collections import defaultdict
from datetime import date
import sys,json,gzip,sqlite3
import numpy as np
from scipy import sparse
from scipy.special import expit,logit
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as common
ROOT=common.ROOT;RUN=ROOT/'research/loop_runs/edge_r13_2026-10-31'

def normalize(s):
    t=''.join(filter(str.isalnum,s.lower()))
    return dict(laclippers='losangelesclippers',lalakers='losangeleslakers').get(t,t)

def independent_history(regular,files,sport):
    history=defaultdict(list)
    for (sp,gid),p in files.items():
        if sp!=sport:continue
        d=json.loads(p.read_text());start=d['date'] if sport=='basketball_nba' else d['startTimeUTC']
        day=common.ev.utc(start).date().isoformat()
        if common.season(day)>2025:continue
        if sport=='basketball_nba':
            for team in d.get('players',[]):
                for group in team.get('statistics',[])[:1]:
                    for a in group.get('athletes',[]):
                        if a.get('didNotPlay'):continue
                        v=dict(zip(group.get('keys',[]),a.get('stats',[])))
                        parts=str(v.get('minutes','0')).split(':')
                        try:minutes=float(parts[0])+(float(parts[1])/60 if len(parts)>1 else 0)
                        except ValueError:continue
                        pid=str(a.get('athlete',{}).get('id',''))
                        if minutes>0 and pid:history[pid].append(dict(gid=gid,date=day,start=start,team=normalize(team['team']['displayName']),path=str(p.relative_to(ROOT))))
        else:
            for side in ['awayTeam','homeTeam']:
                team=d[side];name=normalize(' '.join([team.get('placeName',{}).get('default',''),team['commonName']['default']]))
                for group in ['defense','forwards']:
                    for a in d.get('playerByGameStats',{}).get(side,{}).get(group,[]):
                        if a.get('toi') not in [None,'0:00','00:00','0:00:00']:history[str(a['playerId'])].append(dict(gid=gid,date=day,start=start,team=name,path=str(p.relative_to(ROOT))))
    for v in history.values():v.sort(key=lambda x:(x['date'],x['gid']))
    return history

def model_matrix(rows,fit):
    # Independently build a COO design from saved category dictionaries.
    rr=[];cc=[];vv=[]
    for i,r in enumerate(rows):
        for j,v in enumerate([1.,float(np.clip((np.log(r['line']+.5)-fit['mean'])/fit['scale'],-5,5)),r['home']]):
            rr.append(i);cc.append(j);vv.append(v)
        offset=3
        for category,mapping in fit['maps'].items():
            key=r['pid']+'|'+r['opponent'] if category=='pair' else str(r[category])
            if key in mapping:rr.append(i);cc.append(offset+mapping[key]);vv.append(1.)
            offset+=len(mapping)
    return sparse.csr_matrix((vv,(rr,cc)),shape=(len(rows),len(fit['coefficients'])))

def bootstrap(values,events,seed):
    v=np.array(values,dtype=float);games=sorted(set(events))
    if not len(v):return dict(n=0,games=0,effect=None,ci=[None,None],p=1.,reason='empty')
    idx={g:i for i,g in enumerate(games)};n=np.zeros(len(games));s=np.zeros(len(games))
    for value,g in zip(v,events):s[idx[g]]+=value;n[idx[g]]+=1
    rng=np.random.Generator(np.random.PCG64(seed));means=[]
    for _ in range(9999):
        draw=rng.integers(len(games),size=len(games));means.append(s[draw].sum()/n[draw].sum())
    obs=float(v.mean());reason='underpowered' if len(games)<30 else 'constant' if np.ptp(v)<=1e-15 else 'measured'
    p=(1+sum(x-obs>=obs for x in means))/10000 if reason=='measured' else 1.
    return dict(n=len(v),games=len(games),effect=obs,ci=np.quantile(means,[.025,.975]).tolist(),p=p,reason=reason)

def read_rows(name):
    with gzip.open(RUN/(name+'.jsonl.gz'),'rt') as f:return [json.loads(l) for l in f]

def main():
    result=json.loads((HERE/'results_r13.json').read_text())
    for f in result['source_files']:assert common.digest(ROOT/f['path'])==f['sha256'],f['path']
    for name in ('predictions','panels','quote_history_receipts'):assert common.digest(RUN/(name+'.jsonl.gz'))==result[name+'_sha256']
    import subprocess
    assert subprocess.check_output(['git','show',result['prereg_commit']+':research/edge_lab/HYPOTHESES_R13.md'],cwd=ROOT)==(HERE/'HYPOTHESES_R13.md').read_bytes()
    assert common.digest(HERE/'HYPOTHESES_R13.md')==result['protocol_sha256']
    assert common.digest(HERE/'r13_run.py')==result['runner_sha256']
    panels=defaultdict(list);pred=defaultdict(list)
    for r in read_rows('panels'):panels[r['hypothesis']].append(r)
    for r in read_rows('predictions'):pred[r['hypothesis']].append(r)
    receipts={(r['hypothesis'],r['event_id'],r['pid']):r for r in read_rows('quote_history_receipts')}
    assert len(receipts)==sum(map(len,panels.values()))
    regular,files=common.regular_games();common.ev.outcomes=common.safe_outcomes
    db=sqlite3.connect(f'file:{ROOT/"data/odds_hist.db"}?mode=ro',uri=True);db.row_factory=sqlite3.Row
    source_contracts={};hist={}
    for sport in ('basketball_nba','icehockey_nhl'):
        targets=[h['target'] for h in result['hypotheses'] if h['sport']==sport]
        assert 'player_points' not in targets if sport=='icehockey_nhl' else True
        _,modal,_=common.ev.contracts(db,ROOT/'data',sport,targets,include_quotes=True)
        for r in modal:source_contracts[sport,r['market'],r['event_id'],r['pid']]=r
        hist[sport]=independent_history(regular,files,sport)
    db.close();checked=0;fit_checks=0
    for h in result['hypotheses']:
        cohort=panels[h['id']]
        for r in cohort:
            checked+=1;rec=receipts[h['id'],r['event_id'],r['pid']];qs=rec['quotes'];sport=h['sport']
            contract=source_contracts[sport,h['target'],r['event_id'],r['pid']]
            assert qs==[q for q in contract['quotes'] if common.valid(q)]
            for key in ('gid','line','actual','y'):assert r[key]==contract[key]
            assert (sport,r['gid']) in regular and common.half(r['line'])
            assert r['season'] in (2023,2024,2025) and common.season(r['date'])==r['season']
            cutoff=min([r['date']]+[common.ev.utc(q['snapshot_ts']).date().isoformat() for q in qs])
            eligible=[v for v in hist[sport][r['pid']] if v['date']<cutoff];last=eligible[-2:]
            assert last==rec['history'] and len(last)==2 and last[0]['team']==last[1]['team']
            assert all(common.ev.utc(v['start']).date().isoformat()<cutoff for v in last)
            assert (date.fromisoformat(cutoff)-date.fromisoformat(last[-1]['date'])).days<=14
            assert r['history_cutoff']==rec['cutoff']==cutoff
            teams={(normalize(q['home']),normalize(q['away'])) for q in qs};assert len(teams)==1
            home,away=teams.pop();own=last[-1]['team'];assert (own==home)+(own==away)==1
            assert r['own_team']==own and r['home']==int(own==home) and r['opponent']==(away if own==home else home)
            assert len({q['book'] for q in qs})>=2
            assert all(q['line']==r['line'] and (common.ev.utc(q['commence_time'])-common.ev.utc(q['snapshot_ts'])).total_seconds()>=300 for q in qs)
            p0=float(np.median([common.ev.devig(q['over_price'],q['under_price']) for q in qs]));assert p0==r['p0']
            for side in ('over','under'):
                ordered=sorted(qs,key=lambda q:(common.ev.decimal(q[side+'_price']),q['book']));q=ordered[(len(ordered)-1)//2]
                assert r[side+'_decimal']==common.ev.decimal(q[side+'_price']) and r[side+'_book']==q['book'] and r[side+'_snapshot']==q['snapshot_ts']
        train=sorted([r for r in cohort if r['season']<2025],key=lambda r:(r['date'],r['event_id'],r['pid']))
        test=sorted([r for r in cohort if r['season']==2025],key=lambda r:(r['date'],r['event_id'],r['pid']))
        rows=pred[h['id']]
        if rows:
            assert len(train)>=500 and len({r['event_id'] for r in train})>=50
            assert max(r['date'] for r in train)<min(r['date'] for r in test)
            assert len(rows)==len(test)
            for saved,source in zip(rows,test):
                for key in source:assert source[key]==saved[key]
            for label in ('base','candidate'):
                f=h[label+'fit'];mean=np.mean([np.log(r['line']+.5) for r in train]);scale=max(np.std([np.log(r['line']+.5) for r in train]),1e-6)
                assert np.isclose(f['mean'],mean) and np.isclose(f['scale'],scale)
                for category in ('pid','own_team','opponent'):
                    assert f['maps'][category]=={k:i for i,k in enumerate(sorted({r[category] for r in train}))}
                if label=='candidate':
                    pairs=defaultdict(set)
                    for r in train:pairs[r['pid']+'|'+r['opponent']].add(r['event_id'])
                    assert f['maps']['pair']=={k:i for i,k in enumerate(sorted(k for k,v in pairs.items() if len(v)>=3))}
                else:assert 'pair' not in f['maps']
                beta=np.array(f['coefficients']);x=model_matrix(train,f);y=np.array([r['y'] for r in train]);eta=logit([r['p0'] for r in train])+x@beta
                objective=float(np.sum(np.logaddexp(0,eta)-y*eta)+10*np.dot(beta,beta))
                gradient=np.asarray(x.T@(expit(eta)-y)).ravel()+20*beta
                assert np.isclose(objective,f['objective'],atol=1e-8)
                assert np.max(np.abs(gradient))<.002, float(np.max(np.abs(gradient)))
                forecast=np.clip(expit(logit([r['p0'] for r in rows])+model_matrix(rows,f)@beta),1e-6,1-1e-6)
                assert np.allclose(forecast,[r[label] for r in rows],atol=1e-12);fit_checks+=1
            for r in rows:
                oe=r['candidate']*r['over_decimal']-1;ue=(1-r['candidate'])*r['under_decimal']-1
                side='over' if oe>=ue else 'under';selected=max(oe,ue)>=.03 and abs(r['candidate']-r['p0'])>=.03
                assert r['selected']==selected
                if selected:assert r['selected_side']==side and r['profit']==(r[side+'_decimal']-1 if bool(r['y'])==(side=='over') else -1)
        else:assert len(train)<500 or len({r['event_id'] for r in train})<50 or not test or 'unavailable' in h
        y=np.array([r['y'] for r in rows]);b=np.array([r['base'] for r in rows]);c=np.array([r['candidate'] for r in rows]);p=np.array([r['p0'] for r in rows])
        loss=lambda v:-(y*np.log(np.clip(v,1e-6,1-1e-6))+(1-y)*np.log1p(-np.clip(v,1e-6,1-1e-6)))
        values=dict(A=loss(p)-loss(c),B=loss(b)-loss(c),C=[r['profit'] for r in rows if r['selected']],D=(y-b)**2-(y-c)**2)
        for i,key in enumerate('ABCD',1):
            endpoint=h['endpoints'][key];seed=20261102+100*int(h['id'][-2:])+i;assert seed==endpoint['seed']
            rebuilt=bootstrap(values[key],[r['sport']+'|'+r['event_id'] for r in rows if key!='C' or r['selected']],seed)
            for k in ('n','games','p','reason'):assert rebuilt[k]==endpoint[k],(h['id'],key,k)
            if endpoint['effect'] is not None:
                assert np.isclose(rebuilt['effect'],endpoint['effect'],atol=1e-14)
                assert np.allclose(rebuilt['ci'],endpoint['ci'],atol=1e-12)
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD'];assert len(endpoints)==24
    order=np.argsort([e['p'] for e in endpoints]);q=np.ones(24);running=1.
    for rank in range(24,0,-1):
        j=order[rank-1];running=min(running,endpoints[j]['p']*24/rank);q[j]=running
    assert np.allclose(q,[e['q'] for e in endpoints])
    for h in result['hypotheses']:
        e=h['endpoints']['C'];go=e['n']>=200 and e['games']>=100 and all(x['q']<=.1 and x['ci'][0] is not None and x['ci'][0]>0 for x in h['endpoints'].values())
        assert h['go']==go and not h['promoted']
    audit=dict(status='PASS',identity_quote_outcome_rows=checked,oos_predictions=sum(map(len,pred.values())),fit_gradient_forecast_checks=fit_checks,endpoints=24,
        independent_source_histories=True,independent_whole_game_bootstrap=True,independent_bh=True,source_files=len(result['source_files']))
    (RUN/'validation.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))
if __name__=='__main__':main()
