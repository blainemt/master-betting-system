from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT=Path('/workspace/master-betting'); OUT=Path(__file__).resolve().parent
TARGETS=(960,720,480,240)

def seconds(s):
    try:
        m,s=s.split(':'); m=int(m); s=float(s)
        return m*60+s if m>=0 and 0<=s<60 else None
    except (AttributeError,TypeError,ValueError): return None

def states(plays):
    out=[]
    for target in TARGETS:
        c=[]
        for i,p in enumerate(plays):
            if p.get('period',{}).get('number')!=2: continue
            t=seconds(p.get('clock',{}).get('displayValue'))
            try: h=int(p['homeScore']); a=int(p['awayScore'])
            except (KeyError,ValueError,TypeError): continue
            if t is not None and target<=t<=1200 and h>=0 and a>=0: c.append((t,-i,h+a))
        if c:
            t,_,points=min(c); out.append((target,t,points))
    return out

def features(points,line,target):
    x=points/100; z=line/100; t=target/2400
    return [x,z],[x,z,t,x*t,z*t]

def training_rows(df, date):
    cutoff=pd.Timestamp(date,tz='UTC')
    return df[(df.date<date)&(df.final_time<cutoff)]

def load():
    schedule=pd.read_parquet(ROOT/'data/cbb/games.parquet',columns=['game_id','start_utc'])
    schedule=schedule[(schedule.start_utc>=pd.Timestamp('2026-11-01',tz='UTC'))&(schedule.start_utc<pd.Timestamp('2026-11-25',tz='UTC'))]
    lines=pd.read_parquet(ROOT/'data/cbb/closing_lines.parquet',columns=['game_id','phase','total'])
    lines=lines[(lines.phase=='explicit_close')&lines.total.notna()&((lines.total%1)==.5)]
    lines=lines[~lines.game_id.duplicated(keep=False)]
    games=schedule.merge(lines,on='game_id',validate='one_to_one').sort_values(['start_utc','game_id'])
    rows=[]; skips={}
    def skip(k): skips[k]=skips.get(k,0)+1
    for g in games.itertuples(index=False):
        path=ROOT/'data/cbb/summaries'/f'{g.game_id}.json'
        if not path.exists():skip('missing_summary');continue
        if path.stat().st_size>50_000_000:skip('oversize');continue
        try:
            d=json.loads(path.read_text()); c=d['header']['competitions'][0]
            if str(c['id'])!=str(g.game_id) or pd.Timestamp(c['date'])!=g.start_utc:skip('identity_or_start');continue
            if not c['status']['type']['completed']:skip('not_final');continue
            h=int(next(x for x in c['competitors'] if x['homeAway']=='home')['score'])
            a=int(next(x for x in c['competitors'] if x['homeAway']=='away')['score']);plays=d['plays']
            if h==a or not plays or (int(plays[-1]['homeScore']),int(plays[-1]['awayScore']))!=(h,a):skip('final_mismatch');continue
            end=pd.to_datetime(plays[-1].get('wallclock'),utc=True,errors='coerce')
            if pd.isna(end) or end<g.start_utc:skip('missing_final_wallclock');continue
            snaps=states(plays)
            if not snaps:skip('no_state');continue
            for target,actual,points in snaps:
                b,v=features(points,float(g.total),target)
                rows.append(dict(game_id=str(g.game_id),date=g.start_utc.strftime('%Y-%m-%d'),final_time=end,y=int(h+a>g.total),base=b,clock=v))
        except (KeyError,ValueError,TypeError,StopIteration,IndexError,json.JSONDecodeError):skip('malformed')
    return rows,skips,len(games)

def evaluate(rows):
    df=pd.DataFrame(rows); preds=[]; folds=[]
    for date in sorted(df.date.unique()):
        if date<'2026-11-08':continue
        train=training_rows(df,date); test=df[df.date==date]
        if train.game_id.nunique()<100 or train.y.nunique()<2:continue
        assert (train.date<date).all() and (train.final_time<pd.Timestamp(date,tz='UTC')).all()
        assert not set(train.game_id)&set(test.game_id)
        weights=1/train.groupby('game_id').game_id.transform('size').to_numpy()
        ps=[]
        for col in ('base','clock'):
            mod=LogisticRegression(C=1.,solver='lbfgs',max_iter=1000)
            mod.fit(np.stack(train[col]),train.y,sample_weight=weights)
            ps.append(mod.predict_proba(np.stack(test[col]))[:,1])
        preds.extend(zip(test.game_id,test.y,*ps))
        folds.append(dict(date=date,training_games=int(train.game_id.nunique()),test_games=int(test.game_id.nunique()),max_training_date=str(train.date.max()),max_training_final=str(train.final_time.max())))
    if not preds:return {'status':'insufficient_training_or_states','folds':folds}
    a=pd.DataFrame(preds,columns=['game','y','base','clock'])
    for name in ('base','clock'):
        p=a[name].clip(1e-12,1-1e-12)
        a[name+'_brier']=(p-a.y)**2
        a[name+'_logloss']=-(a.y*np.log(p)+(1-a.y)*np.log(1-p))
    g=a.groupby('game')[[f'{n}_{m}' for n in ('base','clock') for m in ('brier','logloss')]].mean()
    rng=np.random.default_rng(20261209);n=len(g);idx=rng.integers(0,n,(5000,n));out={}; pvals=[]
    for metric in ('brier','logloss'):
        base=g['base_'+metric].to_numpy();clock=g['clock_'+metric].to_numpy();d=clock-base;delta=float(d.mean());boot=d[idx].mean(axis=1);null=boot-delta
        p=min(1.,2*min((np.count_nonzero(null<=-delta)+1)/5001,(np.count_nonzero(null>=-delta)+1)/5001));pvals.append(p)
        out[metric]=dict(baseline=float(base.mean()),clock=float(clock.mean()),difference=delta,ci95=np.quantile(boot,[.025,.975]).tolist(),p=p)
    order=np.argsort(pvals);adj=[0.,0.];prev=0.
    for rank,i in enumerate(order):prev=max(prev,min(1.,pvals[i]*(2-rank)));adj[i]=prev
    for m,p in zip(('brier','logloss'),adj):out[m]['holm_p']=float(p)
    return dict(status='scored',games=n,snapshots=len(a),scores=out,folds=folds)

def main():
    rows,skips,n=load(); result=evaluate(rows) if rows else {'status':'no_eligible_states'}
    result.update(eligible_games=n,input_games=len({r['game_id'] for r in rows}),input_states=len(rows),exclusions=skips,draws=5000,seed=20261209)
    (OUT/'metrics.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
