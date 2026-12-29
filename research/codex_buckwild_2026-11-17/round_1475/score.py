"""Final registered look on exposed 2008–13 NBA home-win data."""
import collections,datetime as dt,hashlib,importlib.util,json,sqlite3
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

def altitude_transition(previous,current):
    return int(previous is not None and current is not None and current in ('DEN','UTA') and previous not in ('DEN','UTA'))

def make_features(df):
    rows=old.make_features(df);by_id={str(r['gid']):r for r in rows};prev={}
    for date,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
        today=dt.date.fromisoformat(date);updates=[]
        for g in day.itertuples():
            venue=None if g.neutral else g.home
            def state(team):
                prev_state=prev.get(team)
                if not prev_state:return 0,0
                return altitude_transition(prev_state[1],venue),int((today-prev_state[0]).days==1)
            h,hb=state(g.home);a,ab=state(g.away)
            if not g.neutral:
                row=by_id[str(g.game_id)];assert row['x'][4]==hb and row['x'][5]==ab
                row['x'] += [h,a,h*hb,a*ab]
            updates.extend([(g.home,(today,venue)),(g.away,(today,venue))])
        prev.update(updates)
    assert all(len(r['x'])==16 for r in rows)
    return rows

def boot(d,rng):
    n=len(d);obs=float(np.mean(d)); sims=np.empty(10000)
    for i in range(10000):sims[i]=np.mean(d[rng.integers(n,size=n)])
    p=float((1+np.sum(np.abs(sims-obs)>=abs(obs)))/10001)
    return obs,np.quantile(sims,[.05/32,1-.05/32]).tolist(),p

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
        model.fit(x[tr],y[tr]);ps=model.predict_proba(x[te])[:,1]
        out.extend({'gid':str(rows[i]['gid']),'date':date,'y':int(y[i]),'elo':rows[i]['elo'],'candidate':float(p)} for i,p in zip(te,ps))
    cur=pd.DataFrame(out)
    prior=pd.read_csv(D.parent/'round_1473'/'predictions.csv',dtype={'gid':str})
    cur=cur.merge(prior,on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'))
    assert len(cur)==len(out)==len(prior) and np.allclose(cur.elo,cur.elo_prior,atol=1e-12)
    direction=pd.read_csv(D.parent/'round_1474'/'predictions.csv',dtype={'gid':str})[['gid','date','y','candidate']].rename(columns={'candidate':'direction'})
    cur=cur.merge(direction,on=['gid','date','y'],validate='one_to_one');assert len(cur)==len(prior)
    yy=cur.y.to_numpy();losses={name:old.loss(yy,cur[name]) for name in ['candidate','direction','model','elo']}
    rng=np.random.default_rng(1473);prior1=[boot(losses['model'][k]-losses['elo'][k],rng)[2] for k in range(2)]
    rng=np.random.default_rng(1474);prior2=[boot(losses['direction'][k]-losses[other][k],rng)[2] for other in ['model','elo'] for k in range(2)]
    rng=np.random.default_rng(1475);new=[];comparisons={}
    for name in ['model','elo']:
        for k,metric in enumerate(['log_loss','brier']):
            diff,ci,p=boot(losses['candidate'][k]-losses[name][k],rng);new.append(p)
            comparisons[f'candidate_minus_{name}_{metric}']={'difference':diff,'simultaneous_95_ci':ci}
    adjusted=old.base.holm(prior1+[1,1]+prior2+[1,1]+new+[1,1]);assert len(adjusted)==16
    for result,p in zip(comparisons.values(),adjusted[10:14]):result['holm_p']=p
    q=np.r_[cur.candidate.to_numpy(),1-cur.candidate.to_numpy()];outcomes=np.r_[yy,1-yy];cal={}
    for lo,hi in [(.7,.8),(.8,.9)]:
        m=(q>=lo)&(q<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(q[m].mean()) if m.any() else None,'hits':int(outcomes[m].sum())}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    result={'sample_id':'NBA-R1473-2008-2013-HOME-WIN','n_games':len(cur),'first_date':cur.date.min(),'last_date':cur.date.max(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'scores':{name:{'log_loss':float(v[0].mean()),'brier':float(v[1].mean())} for name,v in losses.items()},'comparisons':comparisons,'prior_holm_p_16_tests':adjusted[:10],'calibration':cal,'nba_odds_markets':markets,'market_comparison':'unavailable: no verified game moneyline close','injury_inputs':'unavailable: no authenticated historical pre-tip injury records','kalshi_ask_fee_roi':'unavailable','bootstrap_replicates':10000,'seed':1475}
    (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
