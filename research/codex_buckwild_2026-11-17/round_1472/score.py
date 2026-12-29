"""Registered final historical look. Writes only to this round; prices read-only."""
import importlib.util, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
D=Path(__file__).resolve().parent; ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('r1471',D.parent/'round_1471'/'score.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

def make_features(df):
    rows=old.make_features(df)
    for r in rows:
        x=r['x']; assert len(x)==12
        r['x']=x+[x[4]*x[6],x[5]*x[7]]
    return rows

def boot(d,rng):
    n=len(d); obs=float(np.mean(d)); sims=np.empty(10000)
    for j in range(10000): sims[j]=np.mean(d[rng.integers(n,size=n)])
    p=float((1+np.sum(np.abs(sims-obs)>=abs(obs)))/10001)
    return obs,np.quantile(sims,[.05/36,1-.05/36]).tolist(),p

def main():
    source=D.parent/'round_1470'/'historical_2013_2018.csv'
    df=pd.read_csv(source,dtype={'game_id':str,'date':str})
    remove=(df.season.eq(2014)&df.date.gt('2014-04-16')) | (df.season.eq(2015)&df.date.gt('2015-04-15')) | (df.season.eq(2016)&df.date.gt('2016-04-13')) | (df.season.eq(2017)&df.date.gt('2017-04-12')) | (df.season.eq(2018)&df.date.gt('2018-04-11'))
    rows=make_features(df.loc[~remove].copy())
    x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]);dates=np.array([r['date'] for r in rows]);pred=[]
    for day in sorted(set(dates)):
        tr=np.flatnonzero(dates<day);te=np.flatnonzero(dates==day)
        if len(tr)<500:continue
        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'));model.fit(x[tr],y[tr])
        for i,p in zip(te,model.predict_proba(x[te])[:,1]): pred.append({'gid':str(rows[i]['gid']),'date':day,'y':int(y[i]),'elo':rows[i]['elo'],'candidate1472':float(p)})
    cur=pd.DataFrame(pred);prior=pd.read_csv(D.parent/'round_1471'/'predictions.csv',dtype={'gid':str})
    cur=cur.merge(prior,on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'))
    assert len(cur)==len(pred)==len(prior) and np.allclose(cur.elo,cur.elo_prior,atol=1e-12)
    yy=cur.y.to_numpy();ls={name:old.loss(yy,cur[name]) for name in ['candidate1472','candidate','model','elo']}
    rng=np.random.default_rng(1470);p1=[old.boot(ls['model'][k]-ls['elo'][k],rng)[2] for k in range(2)]
    rng=np.random.default_rng(1471);p2=[]
    for name in ['model','elo']:
        for k in range(2):p2.append(old.boot(ls['candidate'][k]-ls[name][k],rng)[2])
    rng=np.random.default_rng(1472);res={};p3=[]
    for name in ['candidate','model','elo']:
        for k,metric in enumerate(['log_loss','brier']):
            mean,ci,p=boot(ls['candidate1472'][k]-ls[name][k],rng);p3.append(p);res[f'candidate1472_minus_{name}_{metric}']={'difference':mean,'simultaneous_95_ci':ci}
    adjusted=old.base.holm(p1+[1,1]+p2+[1,1]+p3+[1,1])
    for item,p in zip(res.values(),adjusted[10:16]):item['holm_p_18_tests']=p
    pp=np.r_[cur.candidate1472.to_numpy(),1-cur.candidate1472.to_numpy()];outcomes=np.r_[yy,1-yy];cal={}
    for lo,hi in [(0.7,0.8),(0.8,0.9)]:
        m=(pp>=lo)&(pp<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(pp[m].mean()) if m.any() else None,'hits':int(outcomes[m].sum())}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    tables=con.execute("select name from sqlite_master where type='table' order by name").fetchall();markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    result={'n_games':len(cur),'first_date':cur.date.min(),'last_date':cur.date.max(),'scores':{name:{'log_loss':float(loss[0].mean()),'brier':float(loss[1].mean())} for name,loss in ls.items()},'comparisons':res,'prior_look1_holm_p_18_tests':adjusted[:2],'prior_look2_holm_p_18_tests':adjusted[4:8],'calibration':cal,'odds_db_tables':tables,'nba_odds_markets':markets,'market_comparison':'unavailable: no verified NBA game moneyline close in odds_hist.db','injury_inputs':'unavailable: authenticated historical pre-tip injury records not established','kalshi_ask_fee_roi':'unavailable','bootstrap_replicates':10000,'seed':1472}
    cur.drop(columns='elo_prior').to_csv(D/'predictions.csv',index=False)
    (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
