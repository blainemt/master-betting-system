"""Second registered, exposed NBA winner look; no writes outside this round."""
import collections, importlib.util, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
spec=importlib.util.spec_from_file_location('r1462',HERE.parent/'round_1462'/'score.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

def make_features(df):
    df=df[(df.date >= '2023-10-24') & (df.date <= '2026-04-12')].copy()
    rows=old.features_and_labels(df)
    info={str(r['gid']):r for r in rows}
    history=collections.defaultdict(lambda:collections.deque(maxlen=20)); add={}
    for date,day in df.groupby('date',sort=True):
        for gid,game in day.groupby('gid',sort=True):
            if len(game)!=2: raise ValueError('bad team rows')
            home=game[(game.home.eq(1)&game.neutral.eq(0)) | (game.neutral.eq(1)&game.team.eq(game.team.min()))]
            if len(home)!=1: raise ValueError('bad orientation')
            h=home.iloc[0].team; a=game.loc[game.team.ne(h),'team'].iloc[0]
            def rating(team):
                hs=history[team]
                return ((sum(x[0] for x in hs)+5*112)/(len(hs)+5),(sum(x[1] for x in hs)+5*112)/(len(hs)+5))
            ho,hd=rating(h); ao,ad=rating(a)
            add[str(gid)]=[ho-ao,hd-ad]
        for gid,game in day.groupby('gid',sort=True):
            records={r.team:r for r in game.itertuples()}
            if len(records)!=2: raise ValueError('duplicate teams')
            for team,r in records.items():
                opp=records[r.opp]
                if np.isfinite([r.poss,opp.poss,r.pts,r.opp_pts]).all() and r.poss>0 and opp.poss>0:
                    history[team].append((100*r.pts/r.poss,100*r.opp_pts/opp.poss))
    if set(add)!=set(info): raise ValueError('game feature mapping mismatch')
    for r in rows:r['x']=r['x']+add[str(r['gid'])]
    return rows

def losses(y,p):
    p=np.clip(p,1e-9,1-1e-9)
    return (-y*np.log(p)-(1-y)*np.log(1-p),(p-y)**2)

def boot(d,rng,reps):
    n=len(d); mean=float(np.mean(d)); sims=np.empty(reps)
    for i in range(reps):sims[i]=np.mean(d[rng.integers(0,n,n)])
    return mean,np.quantile(sims,[.0025,.9975]).tolist(),float((1+np.sum(np.abs(sims-mean)>=abs(mean)))/(reps+1))

def main():
    rows=make_features(pd.read_pickle(ROOT/'data/nba_factors/team_games.pkl'))
    x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]);pred=[]
    for date in sorted(set(dates)):
        tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
        if len(tr)<500:continue
        mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        mod.fit(x[tr],y[tr])
        for i,p in zip(te,mod.predict_proba(x[te])[:,1]):pred.append({'gid':str(rows[i]['gid']),'date':date,'season':rows[i]['season'],'y':int(y[i]),'elo':rows[i]['elo'],'extended':float(p)})
    current=pd.DataFrame(pred); prior=pd.read_csv(HERE.parent/'round_1462'/'predictions.csv',dtype={'gid':str})
    current=current.merge(prior[['gid','date','y','elo','model']],on=['gid','date','y'],validate='one_to_one',suffixes=('','_prior'))
    if len(current)!=len(prior) or len(current)!=len(pred) or not np.allclose(current.elo,current.elo_prior,atol=1e-12):raise ValueError('prior mismatch')
    yy=current.y.to_numpy(); el=losses(yy,current.elo.to_numpy());base=losses(yy,current.model.to_numpy());ext=losses(yy,current.extended.to_numpy())
    # Reconstruct exactly the original R1462 RNG sequence for its two p-values.
    rngold=np.random.default_rng(1462); oldp=[]
    for k in range(2):
        d=base[k]-el[k]; mean=float(np.mean(d)); sims=np.empty(5000)
        for i in range(5000):sims[i]=np.mean(d[rngold.integers(0,len(d),len(d))])
        oldp.append(float((1+np.sum(np.abs(sims-mean)>=abs(mean)))/5001))
    rng=np.random.default_rng(1463);out={};newp=[]
    for name,d in [('extended_minus_elo_log_loss',ext[0]-el[0]),('extended_minus_elo_brier',ext[1]-el[1]),('extended_minus_r1462_log_loss',ext[0]-base[0]),('extended_minus_r1462_brier',ext[1]-base[1])]:
        mean,ci,p=boot(d,rng,10000);out[name]={'difference':mean,'simultaneous95_bonferroni':ci};newp.append(p)
    adjusted=old.holm(oldp+[1,1]+newp+[1,1])
    for o,p in zip(out.values(),adjusted[4:8]):o['holm_p_10_tests']=p
    scores={}
    for name,p in [('extended',current.extended),('r1462',current.model),('elo',current.elo)]: scores[name]=old.scores(yy,p.to_numpy())
    pp=np.r_[current.extended.to_numpy(),1-current.extended.to_numpy()]; oy=np.r_[yy,1-yy];cal={}
    for lo,hi in [(0.7,0.8),(0.8,0.9)]:
        m=(pp>=lo)&(pp<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(pp[m].mean()) if m.any() else None,'hits':int(oy[m].sum()),'hit_rate':float(oy[m].mean()) if m.any() else None}
    conn=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True);markets=conn.execute("select distinct market from prop_lines where sport='basketball_nba' order by market").fetchall();conn.close()
    result={'scope':'second exposed historical development look; not independent validation','n_games':len(current),'date_min':str(current.date.min()),'date_max':str(current.date.max()),'scores':scores,'comparisons':out,'r1462_adjusted_p_10_tests':{'log_loss':adjusted[0],'brier':adjusted[1]},'calibration':cal,'market_inventory':markets,'market_comparison':'unavailable: no NBA game-moneyline in odds_hist.db','injury_inputs':'unavailable: authenticated historical pretip snapshots not established','paper_roi':'unavailable: no eligible Kalshi asks or fees','bootstrap_games':10000,'seed':1463,'season_scores':{}}
    for season,g in current.groupby('season'):result['season_scores'][str(season)]={'n':len(g),'extended':old.scores(g.y.to_numpy(),g.extended.to_numpy()),'r1462':old.scores(g.y.to_numpy(),g.model.to_numpy()),'elo':old.scores(g.y.to_numpy(),g.elo.to_numpy())}
    current.drop(columns=['elo_prior']).to_csv(HERE/'predictions.csv',index=False)
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
