"""Second registered exposed NBA historical look; no writes outside this round."""
import collections, datetime as dt, hashlib, importlib.util, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('r1473',D.parent/'round_1473'/'features.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

def make_features(df):
    rows=old.make_features(df); by_id={str(x['gid']):x for x in rows}; prev={}
    for date,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
        today=dt.date.fromisoformat(date); updates=[]
        for g in day.itertuples():
            h,a=g.home,g.away;s=int(g.season)
            venue=None if g.neutral else ((40.81,-74.07) if h=='BRK' and s<=2010 else ((40.73,-74.17) if h=='BRK' and s<=2012 else old.base.C[h]))
            def direction(t):
                p=prev.get(t)
                if p is None or p[1] is None or venue is None:return 0.,0
                return (venue[1]-p[1][1])/15.,int((today-p[0]).days==1)
            hd,hb=direction(h);ad,ab=direction(a)
            if not g.neutral:
                row=by_id[str(g.game_id)];assert row['x'][4]==hb and row['x'][5]==ab
                row['x'] += [hd,ad,hd*hb,ad*ab]
            updates += [(h,(today,venue)),(a,(today,venue))]
        prev.update(updates)
    assert all(len(r['x'])==16 for r in rows)
    return rows

def boot(d,rng,quantiles):
    n=len(d);obs=float(np.mean(d));sims=np.empty(10000)
    for i in range(10000): sims[i]=np.mean(d[rng.integers(n,size=n)])
    return obs,np.quantile(sims,quantiles).tolist(),float((1+np.sum(np.abs(sims-obs)>=abs(obs)))/10001)

def main():
    source=D.parent/'round_1473'/'games_2008_2013.csv'
    df=pd.read_csv(source,dtype={'game_id':str,'date':str});end={2009:'2009-04-15',2010:'2010-04-14',2011:'2011-04-13',2012:'2012-04-26',2013:'2013-04-17'}
    df=df.loc[[s in end and date<=end[s] for s,date in zip(df.season,df.date)]].copy()
    df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
    rows=make_features(df);x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]);dates=np.array([r['date'] for r in rows]);out=[]
    for date in sorted(set(dates)):
        tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
        if len(tr)<500:continue
        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        model.fit(x[tr],y[tr]); ps=model.predict_proba(x[te])[:,1]
        out.extend({'gid':str(rows[i]['gid']),'date':date,'y':int(y[i]),'elo':rows[i]['elo'],'candidate':float(p)} for i,p in zip(te,ps))
    cur=pd.DataFrame(out);prior=pd.read_csv(D.parent/'round_1473'/'predictions.csv',dtype={'gid':str})
    cur=cur.merge(prior,on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'))
    assert len(cur)==len(out)==len(prior) and np.allclose(cur.elo,cur.elo_prior,atol=1e-12)
    yy=cur.y.to_numpy(); losses={name:old.loss(yy,cur[name]) for name in ['candidate','model','elo']}
    rng=np.random.default_rng(1473);oldp=[]
    for k in range(2):oldp.append(boot(losses['model'][k]-losses['elo'][k],rng,[.00625,.99375])[2])
    rng=np.random.default_rng(1474);pnew=[];res={}
    for name in ['model','elo']:
        for k,metric in enumerate(['log_loss','brier']):
            diff,ci,p=boot(losses['candidate'][k]-losses[name][k],rng,[.0025,.9975]);pnew.append(p)
            res[f'candidate_minus_{name}_{metric}']={'difference':diff,'simultaneous_95_ci':ci}
    adjusted=old.base.holm(oldp+[1,1]+pnew+[1,1])
    for result,p in zip(res.values(),adjusted[4:8]): result['holm_p']=p
    q=np.r_[cur.candidate.to_numpy(),1-cur.candidate.to_numpy()];outcomes=np.r_[yy,1-yy];cal={}
    for lo,hi in [(.7,.8),(.8,.9)]:
        m=(q>=lo)&(q<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(q[m].mean()) if m.any() else None,'hits':int(outcomes[m].sum())}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    result={'sample_id':'NBA-R1473-2008-2013-HOME-WIN','n_games':len(cur),'first_date':cur.date.min(),'last_date':cur.date.max(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'scores':{name:{'log_loss':float(v[0].mean()),'brier':float(v[1].mean())} for name,v in losses.items()},'comparisons':res,'prior_holm_p_10_tests':{'log_loss':adjusted[0],'brier':adjusted[1]},'calibration':cal,'nba_odds_markets':markets,'market_comparison':'unavailable: no verified game moneyline close','injury_inputs':'unavailable: no authenticated pre-tip injury records','kalshi_ask_fee_roi':'unavailable','bootstrap_replicates':10000,'seed':1474}
    cur.drop(columns='elo_prior').to_csv(D/'predictions.csv',index=False)
    (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
