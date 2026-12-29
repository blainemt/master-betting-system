"""Registered final exposed historical NBA winner look; no outside writes."""
import collections, importlib.util, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
spec=importlib.util.spec_from_file_location('base',HERE.parent/'round_1462'/'score.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)

def make_features(df):
    df=df[(df.date >= '2023-10-24') & (df.date <= '2026-04-12')].copy()
    rows=base.features_and_labels(df)
    by_id={str(r['gid']):r for r in rows}
    neutral=df.neutral.eq(1)
    nominal=neutral & df.team.eq(df.groupby('gid').team.transform('min'))
    home=(df.home.eq(1)&~neutral)|nominal
    homes=df[home].copy()
    away=df[~home][['gid','team']].rename(columns={'team':'away_team'})
    games=homes.merge(away,on='gid',validate='one_to_one').sort_values(['date','gid'])
    elo=collections.defaultdict(lambda:1500.0)
    form=collections.defaultdict(lambda:collections.deque(maxlen=20))
    season=None
    for date,day in games.groupby('date',sort=True):
        s=day.season.iloc[0]
        if season is not None and s!=season:
            for team in elo: elo[team]=1500+.75*(elo[team]-1500)
        season=s; changes=collections.defaultdict(float); updates=[]
        for r in day.itertuples():
            h,a=r.team,r.away_team
            edge=0 if r.neutral else 65
            ep=float(expit(math.log(10)*(elo[h]-elo[a]+edge)/400))
            row=by_id[str(r.gid)]
            if not np.isclose(ep,row['elo'],atol=1e-12): raise ValueError('Elo mismatch')
            row['x'].append(sum(form[h])/(len(form[h])+5)-sum(form[a])/(len(form[a])+5))
            margin=float(r.pts-r.opp_pts)
            updates.append((h,margin+(elo[a]-1500)/28-edge/28))
            updates.append((a,-margin+(elo[h]-1500)/28+edge/28))
            d=20*(int(r.pts>r.opp_pts)-ep);changes[h]+=d;changes[a]-=d
        for t,d in changes.items():elo[t]+=d
        for t,value in updates:form[t].append(value)
    return rows

def loss(y,p):
    p=np.clip(np.asarray(p),1e-9,1-1e-9)
    return (-y*np.log(p)-(1-y)*np.log(1-p),(p-y)**2)

def bootstrap(d,rng,n,quantile):
    mean=float(np.mean(d)); sims=np.empty(n)
    for i in range(n): sims[i]=np.mean(d[rng.integers(0,len(d),len(d))])
    p=float((1+np.sum(np.abs(sims-mean)>=abs(mean)))/(n+1))
    return mean,np.quantile(sims,[quantile,1-quantile]).tolist(),p

def main():
    rows=make_features(pd.read_pickle(ROOT/'data/nba_factors/team_games.pkl'))
    x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); predicted=[]
    for date in sorted(set(dates)):
        tr=np.flatnonzero(dates<date); te=np.flatnonzero(dates==date)
        if len(tr)<500: continue
        mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        mod.fit(x[tr],y[tr])
        for i,p in zip(te,mod.predict_proba(x[te])[:,1]):
            predicted.append({'gid':str(rows[i]['gid']),'date':date,'season':rows[i]['season'],'y':int(y[i]),'elo':rows[i]['elo'],'candidate':float(p)})
    current=pd.DataFrame(predicted)
    prior=pd.read_csv(HERE.parent/'round_1463'/'predictions.csv',dtype={'gid':str})
    current=current.merge(prior[['gid','date','y','elo','model','extended']],on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'))
    if len(current)!=len(prior) or len(current)!=len(predicted) or not np.allclose(current.elo,current.elo_prior,atol=1e-12):raise ValueError('prior sample mismatch')
    yy=current.y.to_numpy(); losses={name:loss(yy,current[name]) for name in ['elo','model','extended','candidate']}
    # Reconstruct original seed and ordering, without reporting raw p-values.
    rng=np.random.default_rng(1462);oldps=[]
    for k in range(2): oldps.append(bootstrap(losses['model'][k]-losses['elo'][k],rng,5000,.00625)[2])
    rng=np.random.default_rng(1463);midps=[]
    for comp in ['elo','model']:
        for k in range(2):midps.append(bootstrap(losses['extended'][k]-losses[comp][k],rng,10000,.0025)[2])
    rng=np.random.default_rng(1464);out={};newps=[]
    for comp in ['elo','model','extended']:
        for k,metric in enumerate(['log_loss','brier']):
            mean,ci,p=bootstrap(losses['candidate'][k]-losses[comp][k],rng,10000,.05/(2*18))
            out[f'candidate_minus_{comp}_{metric}']={'difference':mean,'simultaneous95_bonferroni':ci};newps.append(p)
    allps=oldps+[1,1]+midps+[1,1]+newps+[1,1]
    adjusted=base.holm(allps)
    for entry,p in zip(out.values(),adjusted[10:16]):entry['holm_p_18_tests']=p
    pp=np.r_[current.candidate.to_numpy(),1-current.candidate.to_numpy()]; target=np.r_[yy,1-yy]; bins={}
    for lo,hi in [(.7,.8),(.8,.9)]:
        m=(pp>=lo)&(pp<hi);bins[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(pp[m].mean()) if m.any() else None,'hits':int(target[m].sum()),'hit_rate':float(target[m].mean()) if m.any() else None}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    result={'scope':'third exposed historical development look; sample CLOSED after this look','n_games':len(current),'date_min':str(current.date.min()),'date_max':str(current.date.max()),'scores':{n:base.scores(yy,current[n].to_numpy()) for n in ['candidate','model','extended','elo']},'comparisons':out,'prior_holm_p_18_tests':{'r1462_vs_elo_log_loss':adjusted[0],'r1462_vs_elo_brier':adjusted[1],'r1463_vs_elo_log_loss':adjusted[4],'r1463_vs_elo_brier':adjusted[5],'r1463_vs_r1462_log_loss':adjusted[6],'r1463_vs_r1462_brier':adjusted[7]},'calibration':bins,'market_inventory':markets,'market_comparison':'unavailable: no NBA game-moneyline in odds_hist.db','injury_inputs':'unavailable: authenticated historical pretip snapshots not established','paper_roi':'unavailable: no eligible Kalshi asks or fees','bootstrap_games':10000,'seed':1464,'season_scores':{}}
    for s,g in current.groupby('season'):result['season_scores'][str(s)]={'n':len(g),**{n:base.scores(g.y.to_numpy(),g[n].to_numpy()) for n in ['candidate','model','extended','elo']}}
    current.drop(columns=['elo_prior']).to_csv(HERE/'predictions.csv',index=False)
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
