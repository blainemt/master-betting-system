"""Second registered look on older NBA winner sample; outputs only in this directory."""
import collections, importlib.util, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

D=Path(__file__).resolve().parent
ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('base',D.parent/'round_1470'/'score.py')
base=importlib.util.module_from_spec(spec); spec.loader.exec_module(base)

def make_features(df):
    rows=base.features(df)
    by_id={str(r['gid']):r for r in rows}
    elo=collections.defaultdict(lambda:1500.0)
    form=collections.defaultdict(lambda:collections.deque(maxlen=20))
    season=None
    for date,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
        s=int(day.season.iloc[0])
        if season is not None and s!=season:
            for team in elo: elo[team]=1500+.75*(elo[team]-1500)
        season=s; changes=collections.defaultdict(float); updates=[]
        for g in day.itertuples():
            h,a=g.home,g.away; edge=0 if g.neutral else 65
            ep=float(expit(math.log(10)*(elo[h]-elo[a]+edge)/400))
            if not g.neutral:
                row=by_id[str(g.game_id)]
                assert np.isclose(row['elo'],ep,atol=1e-12)
                row['x'].append(sum(form[h])/(len(form[h])+5)-sum(form[a])/(len(form[a])+5))
            margin=float(g.home_pts-g.away_pts)
            updates.extend([(h,margin+(elo[a]-1500)/28-edge/28),(a,-margin+(elo[h]-1500)/28+edge/28)])
            d=20*(int(margin>0)-ep); changes[h]+=d;changes[a]-=d
        for t,d in changes.items():elo[t]+=d
        for t,value in updates:form[t].append(value)
    assert all(len(r['x'])==12 for r in rows)
    return rows

def loss(y,p):
    p=np.asarray(p);return -y*np.log(p)-(1-y)*np.log1p(-p),(p-y)**2

def boot(d,rng):
    n=len(d); observed=float(np.mean(d)); sims=np.empty(10000)
    for i in range(10000):sims[i]=np.mean(d[rng.integers(n,size=n)])
    p=float((1+np.sum(np.abs(sims-observed)>=abs(observed)))/10001)
    return observed,np.quantile(sims,[.0025,.9975]).tolist(),p

def main():
    src=D.parent/'round_1470'/'historical_2013_2018.csv'
    df=pd.read_csv(src,dtype={'game_id':str,'date':str})
    remove=(df.season.eq(2014)&df.date.gt('2014-04-16')) | (df.season.eq(2015)&df.date.gt('2015-04-15')) | (df.season.eq(2016)&df.date.gt('2016-04-13')) | (df.season.eq(2017)&df.date.gt('2017-04-12')) | (df.season.eq(2018)&df.date.gt('2018-04-11'))
    rows=make_features(df.loc[~remove].copy())
    x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); preds=[]
    for day in sorted(set(dates)):
        tr=np.flatnonzero(dates<day);te=np.flatnonzero(dates==day)
        if len(tr)<500:continue
        mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        mod.fit(x[tr],y[tr]);prob=mod.predict_proba(x[te])[:,1]
        for i,p in zip(te,prob):preds.append({'gid':str(rows[i]['gid']),'date':day,'season':rows[i]['season'],'y':int(y[i]),'elo':rows[i]['elo'],'candidate':float(p)})
    cur=pd.DataFrame(preds)
    prior=pd.read_csv(D.parent/'round_1470'/'predictions.csv',dtype={'gid':str})
    cur=cur.merge(prior[['gid','date','y','elo','model']],on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'),sort=False)
    assert len(cur)==len(prior)==len(preds) and np.allclose(cur.elo,cur.elo_prior,atol=1e-12)
    yy=cur.y.to_numpy();losses={k:loss(yy,cur[k]) for k in ('candidate','model','elo')}
    rng=np.random.default_rng(1470);old=[]
    for k in range(2):old.append(boot(losses['model'][k]-losses['elo'][k],rng)[2])
    rng=np.random.default_rng(1471);out={};raw=[]
    for comp in ['model','elo']:
        for k,metric in enumerate(['log_loss','brier']):
            mean,ci,p=boot(losses['candidate'][k]-losses[comp][k],rng)
            out[f'candidate_minus_{comp}_{metric}']={'difference':mean,'simultaneous_95_ci':ci};raw.append(p)
    adjusted=base.holm(old+[1,1]+raw+[1,1])
    for o,p in zip(out.values(),adjusted[4:8]):o['holm_p_10_tests']=p
    q=np.r_[cur.candidate,1-cur.candidate];v=np.r_[yy,1-yy];cal={}
    for lo,hi in [(.7,.8),(.8,.9)]:
        sel=(q>=lo)&(q<hi);cal[f'{lo}-{hi}']={'n':int(sel.sum()),'mean_p':float(q[sel].mean()),'hits':int(v[sel].sum())}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    result={'n_games':len(cur),'date_min':cur.date.min(),'date_max':cur.date.max(),'scores':{name:{'log_loss':float(a.mean()),'brier':float(b.mean())} for name,(a,b) in losses.items()},'comparisons':out,'prior_look_holm_p_10_tests':{'log_loss':adjusted[0],'brier':adjusted[1]},'calibration':cal,'season_scores':{},'nba_odds_markets':markets,'market_comparison':'unavailable: no NBA game moneyline closes in odds_hist.db','injury_inputs':'unavailable: no authenticated historical pre-tip records','kalshi_ask_fee_roi':'unavailable','bootstrap_draws':10000,'seed':1471}
    for season,g in cur.groupby('season'):
        result['season_scores'][str(season)]={'n':len(g),**{k:float(loss(g.y.to_numpy(),g[k])[0].mean()) for k in ('candidate','model','elo')}}
    cur.drop(columns='elo_prior').to_csv(D/'predictions.csv',index=False)
    (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
