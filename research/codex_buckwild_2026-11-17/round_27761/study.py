#!/usr/bin/env python3
"""One frozen paper-only, pre-Nov-25 NCAAB game-state look."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT=Path('/workspace/master-betting')
OUT=Path(__file__).resolve().parent
START=pd.Timestamp('2026-11-01',tz='UTC')
END=pd.Timestamp('2026-11-25',tz='UTC')
TARGETS=(960,720,480,240)

def seconds(clock):
    try:
        m,s=clock.split(':'); s=float(s); m=int(m)
        return 60*m+s if m>=0 and 0<=s<60 else None
    except (AttributeError,TypeError,ValueError): return None

def states(plays):
    # Only period two is needed for the four frozen targets. Select the last
    # sequential observation at the smallest clock still >= target.
    result=[]
    for target in TARGETS:
        candidates=[]
        for j,p in enumerate(plays):
            if p.get('period',{}).get('number')!=2: continue
            t=seconds(p.get('clock',{}).get('displayValue'))
            try: h=int(p['homeScore']); a=int(p['awayScore'])
            except (KeyError,ValueError,TypeError): continue
            if t is not None and target<=t<=1200 and h>=0 and a>=0:
                candidates.append((t,-j,h-a))
        if candidates:
            t,_,margin=min(candidates)
            result.append((target,margin,t))
    return result

def features(margin,spread,target):
    m=margin/10.; s=spread/10.; t=target/2400.
    return [m,s],[m,s,t,1.,m*t,s*t]

def load():
    # Select allowable IDs before opening any summary or final scores.
    schedule=pd.read_parquet(ROOT/'data/cbb/games.parquet',columns=['game_id','start_utc'])
    schedule=schedule[(schedule.start_utc>=START)&(schedule.start_utc<END)].copy()
    lines=pd.read_parquet(ROOT/'data/cbb/closing_lines.parquet',columns=['game_id','phase','home_spread'])
    lines=lines[(lines.phase=='explicit_close') & lines.home_spread.notna()]
    # Ambiguous duplicate historical closes are excluded, never selected by outcome.
    lines=lines[~lines.game_id.duplicated(keep=False)]
    games=schedule.merge(lines,on='game_id',validate='one_to_one').sort_values(['start_utc','game_id'])
    rows=[]; excluded={}
    def skip(k):excluded[k]=excluded.get(k,0)+1
    for g in games.itertuples(index=False):
        path=ROOT/'data/cbb/summaries'/f'{g.game_id}.json'
        if not path.exists(): skip('missing_summary');continue
        try:
            d=json.loads(path.read_text()); c=d['header']['competitions'][0]
            if int(c['id'])!=g.game_id or pd.Timestamp(c['date'])!=g.start_utc:skip('identity_or_start');continue
            if not c['status']['type']['completed']:skip('not_final');continue
            home=next(x for x in c['competitors'] if x['homeAway']=='home')
            away=next(x for x in c['competitors'] if x['homeAway']=='away')
            h,a=int(home['score']),int(away['score']); plays=d['plays']
            if h==a or not plays or (int(plays[-1]['homeScore']),int(plays[-1]['awayScore']))!=(h,a):skip('final_mismatch');continue
            snapshots=states(plays)
            if not snapshots:skip('no_valid_states');continue
            for target,margin,actual in snapshots:
                b,v=features(margin,float(g.home_spread),target)
                rows.append({'game_id':g.game_id,'date':g.start_utc.strftime('%Y-%m-%d'),'y':int(h>a),'base':b,'clock':v,'target':target,'state_clock':actual})
        except (KeyError,ValueError,TypeError,StopIteration,IndexError,json.JSONDecodeError):skip('malformed_summary')
    return rows,excluded,len(games)

def evaluate(rows):
    df=pd.DataFrame(rows); forecasts=[]
    for date in sorted(df.date.unique()):
        if date<'2026-11-08':continue
        train=df[df.date<date]; test=df[df.date==date]
        if train.game_id.nunique()<100 or train.y.nunique()<2:continue
        weights=1/train.groupby('game_id').game_id.transform('size').to_numpy()
        models=[]
        for col in ['base','clock']:
            model=LogisticRegression(C=1.,solver='lbfgs',max_iter=1000)
            model.fit(np.stack(train[col]),train.y,sample_weight=weights)
            models.append(model.predict_proba(np.stack(test[col]))[:,1])
        for gid,y,p,q in zip(test.game_id,test.y,*models):forecasts.append((gid,y,p,q))
    if not forecasts: return {'status':'insufficient_training_or_states'}
    a=pd.DataFrame(forecasts,columns=['game','y','base','clock'])
    for model in ['base','clock']:
        p=a[model].clip(1e-12,1-1e-12);a[model+'_brier']=(p-a.y)**2
        a[model+'_logloss']=-(a.y*np.log(p)+(1-a.y)*np.log(1-p))
    g=a.groupby('game')[['base_brier','clock_brier','base_logloss','clock_logloss']].mean()
    rng=np.random.default_rng(27761);n=len(g); indices=rng.integers(0,n,size=(5000,n)); out={}; ps=[]
    for metric in ['brier','logloss']:
        base=g['base_'+metric].to_numpy(); clock=g['clock_'+metric].to_numpy();d=clock-base;boot=d[indices].mean(axis=1);delta=float(d.mean())
        pv=min(1.,2*min((np.count_nonzero(boot-delta<=-delta)+1)/5001,(np.count_nonzero(boot-delta>=-delta)+1)/5001))
        out[metric]={'baseline':float(base.mean()),'clock':float(clock.mean()),'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()};ps.append(pv)
    order=np.argsort(ps); adjusted=[0.,0.];prev=0.
    for rank,i in enumerate(order):
        prev=max(prev,min(1.,ps[i]*(2-rank)));adjusted[i]=prev
    for metric,p in zip(['brier','logloss'],adjusted):out[metric]['holm_p']=float(p)
    return {'status':'scored','games':n,'snapshots':len(a),'first_date':min(df[df.game_id.isin(g.index)].date),'last_date':max(df[df.game_id.isin(g.index)].date),'scores':out}

def main():
    rows,excluded,eligible=load(); result=evaluate(rows) if rows else {'status':'no_eligible_states'}
    result.update({'eligible_schedule_with_unique_spread':eligible,'input_games':len(set(r['game_id'] for r in rows)),'input_states':len(rows),'excluded':excluded,'bootstrap_draws':5000,'seed':27761,'spread_custody':'retrospective explicit close, not verified pretip','possession':'not available','targets_seconds':TARGETS})
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
