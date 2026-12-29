"""One registered retrospective college team-total coefficient study, paper only."""
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
COLS = ['game_id','season','season_type','game_date','team_id','opponent_team_id','team_score','opponent_team_score']
TERMS = ('b2b','form','matchup','coaching')
SAMPLE = 'NCAAB-EARLY-2026-NOV01-24-TEAM-TOTAL'


def prepare(frame):
    d=frame[COLS].copy()
    for c in COLS:
        if c!='game_date': d[c]=pd.to_numeric(d[c],errors='coerce')
    d['game_date']=pd.to_datetime(d.game_date,errors='coerce')
    numeric=[c for c in COLS if c!='game_date']
    good=np.isfinite(d[numeric]).all(axis=1) & d.game_date.notna() & d.season_type.eq(2)
    good &= (d[numeric]>=0).all(axis=1) & (d[numeric]==np.floor(d[numeric])).all(axis=1)
    good &= (d[['game_id','team_id','opponent_team_id']]>0).all(axis=1) & d.team_id.ne(d.opponent_team_id)
    d['valid']=good
    g=d.groupby('game_id',dropna=False)
    d=d[g.valid.transform('all') & g.game_id.transform('size').eq(2) & g.game_date.transform('nunique').eq(1) & g.season.transform('nunique').eq(1)].copy()
    other=d[['game_id','team_id','opponent_team_id','team_score','opponent_team_score']].rename(columns={'team_id':'other_id','opponent_team_id':'other_opp','team_score':'other_score','opponent_team_score':'other_opp_score'})
    d=d.merge(other,on='game_id',validate='many_to_many')
    d=d[(d.team_id==d.other_opp)&(d.opponent_team_id==d.other_id)&(d.team_score==d.other_opp_score)&(d.opponent_team_score==d.other_score)].copy()
    d=d[d.groupby('game_id').game_id.transform('size').eq(2)].copy()
    conflicts=d.loc[d.duplicated(['team_id','game_date'],keep=False),'game_id'].unique()
    d=d[~d.game_id.isin(conflicts)].sort_values(['game_date','game_id','team_id']).copy()
    return d, len(conflicts)


def team_features(games):
    """Per-team prior-only state, with an explicit two-calendar-day score lag."""
    histories={}; output=[]
    for row in games.itertuples(index=False):
        day=row.game_date.date(); team=row.team_id
        hist=histories.setdefault(team,[])
        before=[h for h in hist if (day-h[0]).days>=2][-10:]
        rec={'game_id':row.game_id,'team_id':team,'b2b':float(any((day-h[0]).days==1 for h in hist)), 'mean':np.nan,'sd':np.nan,'form':np.nan,'allowed':np.nan}
        if len(before)>=5:
            vals=np.array([h[1] for h in before],float); allowed=np.array([h[2] for h in before],float)
            mean=float(vals.mean()); ew=float(vals[0]); alpha=1-2**(-1/3)
            for x in vals[1:]: ew=(1-alpha)*ew+alpha*x
            rec.update(mean=mean,sd=max(float(vals.std(ddof=1)),10.),form=float(np.clip(np.log((ew+1)/(mean+1)),-1,1)),allowed=float(allowed.mean()))
        output.append(rec)
        hist.append((day,float(row.team_score),float(row.opponent_team_score)))
    return pd.DataFrame(output)


def assemble(games):
    x=team_features(games)
    own=games.merge(x,on=['game_id','team_id'],validate='one_to_one')
    opp=x[['game_id','team_id','allowed']].rename(columns={'team_id':'opponent_team_id','allowed':'opp_allowed'})
    own=own.merge(opp,on=['game_id','opponent_team_id'],validate='one_to_one')
    own['matchup']=np.clip((own.opp_allowed-70)/20,-2,2)
    own=own.dropna(subset=['mean','sd','form']).copy()
    parts=[]
    for threshold in (65,80):
        q=own.copy(); q['threshold']=threshold
        q['p']=np.clip(1-ndtr((threshold-.5-q['mean'])/q['sd']),.001,.999)
        q['y']=(q.team_score>=threshold).astype(int)
        q['coaching']=np.nan
        parts.append(q)
    return pd.concat(parts,ignore_index=True)


def fit(df,term,weights=None):
    x,y,offset=df[term].to_numpy(float),df.y.to_numpy(float),logit(df.p.to_numpy(float))
    w=np.ones(len(y)) if weights is None else np.asarray(weights,float)
    mask=w>0
    if w.sum()<=0 or np.unique(y[mask]).size<2 or np.std(x[mask])<1e-12: raise ValueError('degenerate fit')
    def obj(beta):
        z=offset+x*beta[0]
        return (np.dot(w,np.logaddexp(0,z)-y*z)/w.sum()+.005*beta[0]**2,np.array([np.dot(w*x,expit(z)-y)/w.sum()+.01*beta[0]]))
    r=minimize(obj,np.zeros(1),jac=True,method='L-BFGS-B',options={'maxiter':1000,'ftol':1e-12,'gtol':1e-9})
    if not r.success or not np.isfinite(r.x).all(): raise ValueError('optimization failure')
    return float(r.x[0])


def coefficient_interval(df,term,draws=500,seed=11101):
    idx,ids=pd.factorize(df.game_id,sort=True); n=len(ids); rng=np.random.default_rng(seed); betas=[]
    for _ in range(draws):
        weights=rng.multinomial(n,np.full(n,1/n))[idx]
        try: betas.append(fit(df,term,weights))
        except ValueError: pass
    return {'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=450 else None}


def holm(ps):
    p=np.asarray(ps,float); order=np.argsort(p); out=np.empty(len(p)); prev=0.
    for rank,i in enumerate(order):
        prev=max(prev,(len(p)-rank)*p[i]);out[i]=min(1.,prev)
    return out


def compare(df,beta,term,draws=5000,seed=11102):
    y=df.y.to_numpy(float); base=df.p.to_numpy(float)
    cand=np.clip(expit(logit(base)+beta*df[term].to_numpy(float)),.001,.999)
    ids,games=pd.factorize(df.game_id,sort=True); n=len(games); counts=np.bincount(ids,minlength=n)
    rng=np.random.default_rng(seed); metrics=[]
    for metric in ('log_loss','brier'):
        if metric=='brier': a=(base-y)**2; b=(cand-y)**2
        else:
            a=-y*np.log(base)-(1-y)*np.log1p(-base);b=-y*np.log(cand)-(1-y)*np.log1p(-cand)
        diff=b-a; sums=np.bincount(ids,weights=diff,minlength=n); obs=float(diff.mean()); boots=[]
        for start in range(0,draws,100):
            w=rng.multinomial(n,np.full(n,1/n),size=min(100,draws-start))
            boots.extend((w@sums/(w@counts)).tolist())
        boots=np.array(boots)
        metrics.append({'metric':metric,'base':float(a.mean()),'candidate':float(b.mean()),'delta':obs,'ci95':np.quantile(boots,[.025,.975]).tolist(),'_p':float((1+np.count_nonzero(np.abs(boots-obs)>=abs(obs)))/(draws+1))})
    return metrics


def main():
    if (HERE/'results.json').exists(): raise RuntimeError('already scored')
    records=[json.loads(s) for s in LEDGER.read_text().splitlines() if s.strip()]
    if sum(r.get('sample_id')==SAMPLE and r.get('status')=='PLANNED_EXPLORATORY' for r in records)!=1: raise RuntimeError('missing or duplicate planned look')
    if any(r.get('sample_id')==SAMPLE and str(r.get('status','')).startswith('SCORED') for r in records): raise RuntimeError('look already consumed')
    frames=[]; source_hashes={}
    for year in (2023,2024,2027):
        path=Path(f'data/cbb/team_box_{year}.parquet')
        filters=[('game_date','<',dt.date(2026,11,25))] if year==2027 else None
        data=pq.read_table(path,columns=COLS,filters=filters).to_pandas()
        if year==2027 and not data.empty and not (data.game_date < dt.date(2026,11,25)).all(): raise RuntimeError('date filter failure')
        # Only selected rows are hashed, never the sealed-period records in the source file.
        source_hashes[str(path)]=hashlib.sha256(pd.util.hash_pandas_object(data,index=False).values.tobytes()).hexdigest()
        frames.append(data)
    raw=pd.concat(frames,ignore_index=True); games,conflicts=prepare(raw); rows=assemble(games)
    train=rows[rows.season.isin([2023,2024])]; test=rows[(rows.season==2027)&(rows.game_date>=pd.Timestamp('2026-11-01'))&(rows.game_date<pd.Timestamp('2026-11-25'))]
    result={'source_selected_rows_sha256':source_hashes,'raw_rows':len(raw),'valid_team_games':len(games),'conflicting_games_removed':conflicts,'train_events':len(train),'train_games':int(train.game_id.nunique()),'evaluation_events':len(test),'evaluation_games':int(test.game_id.nunique()),'families':{}}
    allmetrics=[]
    for term in TERMS:
        if term=='coaching': result['families'][term]={'status':'unavailable: no dated coaching history'};allmetrics.extend([None,None]);continue
        a=train.dropna(subset=[term]);b=test.dropna(subset=[term])
        f={'train_events':len(a),'train_games':int(a.game_id.nunique()),'evaluation_events':len(b),'evaluation_games':int(b.game_id.nunique())}
        if len(a)<100 or a.game_id.nunique()<20 or len(b)<100 or b.game_id.nunique()<20 or a.y.nunique()<2 or a[term].nunique()<2:
            f['status']='unavailable: minimum or variation';result['families'][term]=f;allmetrics.extend([None,None]);continue
        beta=fit(a,term);f.update(status='scored',coefficient=beta,coefficient_bootstrap=coefficient_interval(a,term),metrics=compare(b,beta,term))
        result['families'][term]=f;allmetrics.extend(f['metrics'])
    adjusted=holm([1. if m is None else m['_p'] for m in allmetrics])
    for m,p in zip(allmetrics,adjusted):
        if m is not None: del m['_p'];m['holm_p']=float(p)
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
