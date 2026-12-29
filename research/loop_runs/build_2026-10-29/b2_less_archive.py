"""Fixed offline B2 experiment. Database connections are URI read-only; no live writes.
Logistic archive calibration: intercept + nonnegative slope*logit(book Under),
unpenalized intercept, identity-centered slope ridge=1, fit seasons 2023/2024.
All choices fixed before evaluation. Positive loss deltas mean worse.
"""
import sys, json, pickle, sqlite3, hashlib, importlib.util
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from scripts import fit_cal_blend as live, best20
OUT=Path(__file__).parent
spec=importlib.util.spec_from_file_location('x3',ROOT/'research/loop_runs/wave30_2026-10-29/x3_recalibrate.py')
x3=importlib.util.module_from_spec(spec);spec.loader.exec_module(x3)
PT=ZoneInfo('America/Los_Angeles')
def season(date):
    y,m=map(int,date[:7].split('-'));return y if m>=8 else y-1

def logistic(p,w):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return 1/(1+np.exp(-np.clip(w[0]+w[1]*np.log(p/(1-p)),-35,35)))

def fit_curve(p,y):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
    X=np.column_stack((np.ones(len(p)),np.log(p/(1-p))))
    def fun(w):
        z=X@w;return np.logaddexp(0,z).sum()-y@z+.5*(w[1]-1)**2
    def jac(w):return X.T@(logistic(p,w)-y)+np.array([0,w[1]-1])
    fit=minimize(fun,[0.,1.],jac=jac,bounds=[(None,None),(0,None)],method='L-BFGS-B')
    if not fit.success:raise RuntimeError(fit.message)
    return fit.x.tolist()

def cap(candidate,book_cal,model,book,c):
    return min(candidate,book_cal+c) if model-book>=.10-1e-12 else candidate

def earlier(r,h,cutoff):
    return r['slate']<h and bool(r.get('graded')) and datetime.fromisoformat(r['graded'])<datetime.fromisoformat(cutoff)

def ci_values(values,games):
    values=np.asarray(values,float)
    if values.ndim==1:values=values[:,None]
    u,inv=np.unique(np.asarray(games,str),return_inverse=True)
    if len(u)<2:return None
    sums=np.array([values[inv==i].sum(axis=0) for i in range(len(u))]);n=np.bincount(inv)
    ix=np.random.default_rng(102902).integers(0,len(u),(5000,len(u)))
    draws=sums[ix].sum(axis=1)/n[ix].sum(axis=1)[:,None]
    return np.quantile(draws,[.025,.975],axis=0).T.tolist()

def score(rows,name,baseline='base'):
    if not rows:return dict(n=0,games=0)
    y=np.array([r['y'] for r in rows]);p=np.array([r[name] for r in rows]);b=np.array([r[baseline] for r in rows]);g=[r['event'] for r in rows]
    loss=x3.losses(p,y);bl=x3.losses(b,y);diff=loss-bl
    return dict(n=len(rows),games=len(set(g)),stated=float(p.mean()),hit=float(y.mean()),loss=loss.mean(0).tolist(),baseline_loss=bl.mean(0).tolist(),delta=diff.mean(0).tolist(),ci95=ci_values(diff,g),hit_minus_stated_ci95=ci_values(y-p,g))

def history_before(c,h,cutoff):
    """best20's UNDER evidence, same dedup/cohort rules; strict date + grade embargo.
    Over ledger rows cannot enter any Under cohort and are intentionally not read.
    Read official snapshot selection directly to avoid daily_top50.ensure's writes.
    """
    out={};audit={'pick_log':0,'list':0}
    def add(r,source):
        st=r.get('st'); shown=r.get('cap'); graded=r.get('graded')
        if not st or not shown or not shown<st or not graded:return
        d=datetime.fromisoformat(st).astimezone(PT).date().isoformat()
        if not earlier(dict(slate=d,graded=graded),h,cutoff):return
        if r.get('p') is None or r.get('result') not in ('win','loss'):return
        key=(r.get('league'),r.get('event_id'),r.get('player') or '',r.get('market'),r.get('line'))
        if key in out:return
        out[key]=(r.get('league'),best20.stat_of(r.get('market')),'under',r.get('venue') or '?',r['p'],int(r['result']=='win'));audit[source]+=1
    for v in c.execute("""select p.*,coalesce(p.start_utc,e.start_utc) st from pick_log p left join events e using(event_id)
        where selection='under' and result in ('win','loss') and model_prob is not null order by shown_at,p.id"""):
        r=dict(v)
        if 'placed_in_game' in (r.get('flags') or ''):continue
        add(dict(r,p=r['model_prob'],cap=r['shown_at'],graded=r['graded_at']),'pick_log')
    snaps=[dict(r) for r in c.execute("select * from list_snapshots where tag like 'list:%' and version=1 order by list_date,tag")]
    have={(s['tag'],s['list_date']) for s in snaps if '"market_source"' in s['rows_json']}
    for r in c.execute("""select * from list_snapshots where (tag like 'list:top50_props:%' or tag like 'list:top100_all:%')
        and version>1 and rows_json like '%"market_source"%' order by list_date,tag,version"""):
        if (r['tag'],r['list_date']) not in have:
            have.add((r['tag'],r['list_date']));snaps.append(dict(r))
    for snap in sorted(snaps,key=lambda s:s['created_at']):
        grades={r['idx']:dict(r) for r in c.execute('select * from list_grades where snapshot_id=?',(snap['id'],))}
        for i,r in enumerate(json.loads(snap['rows_json'])):
            if r.get('selection')!='under' or i not in grades:continue
            g=grades[i]
            add(dict(r,p=r.get('hit_prob'),result=g['result'],graded=g['graded_at'],st=r.get('start_utc'),cap=r.get('frozen_at') or r.get('shown_at') or snap['created_at']),'list')
    return best20.cohort_table(out.values()),audit

def main():
    cache=ROOT/'research/loop_runs/ideas_2026-10-29/cache_contracts.pkl';C=pickle.loads(cache.read_bytes())
    curves={};archive={}
    for sport,lg in [('basketball_nba','nba'),('icehockey_nhl','nhl')]:
        for m in sorted({r['market'] for r in C[sport]}):
            rows=[r for r in C[sport] if r['market']==m and r['actual']!=r['line']]
            tr=[r for r in rows if season(r['date']) in (2023,2024)]
            te=[r for r in rows if season(r['date'])==2025]
            w=fit_curve([1-r['market_p'] for r in tr],[1-r['y'] for r in tr]);curves[(lg,m)]=w
            z=[dict(event=lg+':'+str(r['event_id']),y=1-r['y'],base=1-r['market_p'],book_cal=float(logistic(1-r['market_p'],w))) for r in te]
            archive[lg+'|'+m]=dict(train_n=len(tr),train_games=len({r['event_id'] for r in tr}),train_max_date=max(r['date'] for r in tr),holdout_min_date=min(r['date'] for r in te),holdout_max_date=max(r['date'] for r in te),weights=w,score=score(z,'book_cal'))
    # Materialize/archive validation before touching saved October outcomes.
    (OUT/'B2_archive.json').write_text(json.dumps(archive,indent=2)+'\n')
    rows=x3.load();coverage={d:dict(saved_less=sum(r['slate']==d and r['side']=='under' for r in rows),explicit_nv_supported=sum(r['slate']==d and r['side']=='under' and r['nv'] is not None and 0<r['nv']<1 and (r['league'],r['market']) in curves for r in rows)) for d in sorted({r['slate'] for r in rows})};c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    venues=dict(c.execute('select id,venue from pick_log'));preds=[];folds=[]
    for h in sorted({r['slate'] for r in rows}):
        allte=[r for r in rows if r['slate']==h];cutoff=min(r['shown'] for r in allte)
        tr=[r for r in rows if earlier(r,h,cutoff)]
        te=[dict(r) for r in allte if r['side']=='under' and r['nv'] is not None and 0<r['nv']<1 and (r['league'],r['market']) in curves]
        if not tr:
            folds.append(dict(date=h,train_n=0,eligible_n=len(te),evaluated_n=0,reason='no earlier graded training; no OOS incumbent'));continue
        P=live.fit(tr);tab,ha=history_before(c,h,cutoff)
        for r in te:
            r['base']=live.apply(P,r);r['book_cal']=float(logistic(r['nv'],curves[(r['league'],r['market'])]))
            r['blend_archive']=live.apply(P,dict(r,m=r['book_cal']))
            r['honest'],r['honest_info']=best20.honest(tab,r['league'],best20.stat_of('PROP:'+r['market']),'under',venues.get(r['id']) or '?',r['p'],r['base'])
            r['gap']=r['p']-r['nv']
            for name in ['base','book_cal','blend_archive','honest']:
                for amount in (.05,.10):r[name+f'_cap{int(amount*100):02}']=cap(r[name],r['book_cal'],r['p'],r['nv'],amount)
        preds+=te;folds.append(dict(date=h,cutoff=cutoff,train_n=len(tr),train_max_date=max(r['slate'] for r in tr),evaluated_n=len(te),history=ha,params=P))
    c.close();names=['base','book_cal','blend_archive','honest']+[n+f'_cap{k:02}' for n in ['base','book_cal','blend_archive','honest'] for k in (5,10)]
    tables={};reliability={}
    for date in ['pooled']+sorted({r['slate'] for r in rows}):
        for scope in ['all','gap10','gap15']:
            z=[r for r in preds if (date=='pooled' or r['slate']==date) and (scope=='all' or r['gap']>=(.10 if scope=='gap10' else .15)-1e-12)]
            for name in names:
                key='|'.join((date,scope,name));tables[key]={b:score(z,name,b) for b in ['base','honest']}
                reliability[key]={f'{lo:.0%}-{hi:.0%}':score([r for r in z if lo<=r[name]<hi],name) for lo,hi in [(0,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,1.000001)]}
    result=dict(protocol=dict(curve='logistic logit book Under; nonnegative slope; identity-centered slope ridge 1; train seasons 2023/2024 frozen for forward',bootstrap_draws=5000,seed=102902,delta='candidate minus comparator; negative better',caps=[.05,.10],gap_trigger=.10,blend_archive='same date-refit coefficients with transformed book input; no holdout refit',honest='best20.honest exact Under cohorts; earlier PT date and grade before earliest capture; no Over ledger read'),cache_sha256=hashlib.sha256(cache.read_bytes()).hexdigest(),archive=archive,coverage=coverage,folds=folds,tables=tables,reliability=reliability)
    (OUT/'B2_results.json').write_text(json.dumps(result,indent=2)+'\n');(OUT/'B2_predictions.json').write_text(json.dumps(preds,indent=1)+'\n')
    for key,val in tables.items():
        if key.startswith('pooled|all|'):print(key,json.dumps(val['base']))
if __name__=='__main__':main()
