"""Registered historical price-free NBA winner backtest. No database writes."""
import collections, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent

def features_and_labels(df):
    df=df[(df.date >= '2023-10-24') & (df.date <= '2026-04-12')].copy()
    neutral=df.neutral.eq(1)
    nominal=neutral & df.team.eq(df.groupby('gid').team.transform('min'))
    home_mask=(df.home.eq(1) & ~neutral) | nominal
    homes=df[home_mask].copy()
    away=df[~home_mask][['gid','team','rest_days','b2b','travel_miles']].rename(columns={'team':'away_team','rest_days':'away_rest','b2b':'away_b2b','travel_miles':'away_travel'})
    g=homes.merge(away,on='gid',validate='one_to_one').sort_values(['date','gid'])
    if g.gid.duplicated().any() or not (g.opp==g.away_team).all(): raise ValueError('game mapping invalid')
    elo=collections.defaultdict(lambda:1500.0); form=collections.defaultdict(lambda:collections.deque(maxlen=10)); rows=[]; season=None
    for date, day in g.groupby('date',sort=True):
        ss=day.season.unique()
        if len(ss)!=1: raise ValueError('multiple seasons on same date')
        if season is not None and season!=ss[0]:
            for t in elo: elo[t]=1500+.75*(elo[t]-1500)
        season=ss[0]; changes=collections.defaultdict(float); margins=[]
        for r in day.itertuples():
            h,a=r.team,r.away_team; adv=0 if r.neutral else 65
            ep=float(expit(math.log(10)*(elo[h]-elo[a]+adv)/400))
            def avg(t): return sum(form[t])/(len(form[t])+5)
            def rest(v): return 4.0 if pd.isna(v) else float(np.clip(v,0,7))
            def trav(v): return 0.0 if pd.isna(v) else float(v)/1000
            x=[(elo[h]-elo[a])/100,avg(h)-avg(a),rest(r.rest_days),rest(r.away_rest),int(r.b2b),int(r.away_b2b),trav(r.travel_miles),trav(r.away_travel),int(pd.isna(r.travel_miles)),int(pd.isna(r.away_travel)),int(r.neutral)]
            y=int(r.pts>r.opp_pts)
            if r.pts==r.opp_pts or not np.isfinite([*x,r.pts,r.opp_pts]).all(): raise ValueError('invalid game')
            rows.append({'gid':str(r.gid),'date':date,'season':int(r.season),'y':y,'elo':ep,'x':x})
            d=20*(y-ep); changes[h]+=d;changes[a]-=d;margins.append((h,a,float(r.pts-r.opp_pts)))
        for t,d in changes.items(): elo[t]+=d
        for h,a,m in margins: form[h].append(m);form[a].append(-m)
    return rows

def paired_boot(d,rng,n=5000):
    nrows=len(d); val=float(np.mean(d)); sims=np.empty(n)
    for j in range(n): sims[j]=np.mean(d[rng.integers(0,nrows,nrows)])
    ci=np.quantile(sims,[.00625,.99375]).tolist()
    p=(1+np.sum(np.abs(sims-val)>=abs(val)))/(n+1)
    return {'difference':val,'ci95_familywise_bonferroni':ci,'p_raw_internal':float(p)}

def holm(ps):
    result=[1.]*len(ps); cur=0.
    for rank,i in enumerate(sorted(range(len(ps)),key=lambda k:ps[k])):
        cur=max(cur,min(1.,(len(ps)-rank)*ps[i]));result[i]=cur
    return result

def scores(y,p):
    p=np.clip(p,1e-9,1-1e-9)
    return {'log_loss':float(np.mean(-y*np.log(p)-(1-y)*np.log(1-p))),'brier':float(np.mean((p-y)**2))}

def main():
    df=pd.read_pickle(ROOT/'data/nba_factors/team_games.pkl'); rows=features_and_labels(df)
    x=np.array([r['x'] for r in rows]); y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); preds=[]
    for day in sorted(set(dates)):
        tr=np.flatnonzero(dates<day); te=np.flatnonzero(dates==day)
        if len(tr)<500: continue
        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        model.fit(x[tr],y[tr]); prob=model.predict_proba(x[te])[:,1]
        preds.extend([{**{k:v for k,v in rows[i].items() if k!='x'},'model':float(p),'n_train':len(tr)} for i,p in zip(te,prob)])
    res=pd.DataFrame(preds); yy=res.y.to_numpy(); mp=res.model.to_numpy(); ep=res.elo.to_numpy()
    def losses(p): return -yy*np.log(p)-(1-yy)*np.log(1-p),(p-yy)**2
    ml,mb=losses(mp);el,eb=losses(ep); rng=np.random.default_rng(1462)
    comps={'model_minus_elo_log_loss':paired_boot(ml-el,rng),'model_minus_elo_brier':paired_boot(mb-eb,rng)}
    ps=[v.pop('p_raw_internal') for v in comps.values()]+[1.,1.];adj=holm(ps)
    for v,p in zip(comps.values(),adj): v['holm_p']=p
    bins={}
    pp=np.concatenate([mp,1-mp]); outcomes=np.concatenate([yy,1-yy])
    for lo,hi in [(0.7,0.8),(0.8,0.9)]:
        sel=(pp>=lo)&(pp<hi); bins[f'{lo:.1f}-{hi:.1f}']={'n':int(sel.sum()),'mean_p':float(pp[sel].mean()) if sel.any() else None,'hits':int(outcomes[sel].sum()),'hit_rate':float(outcomes[sel].mean()) if sel.any() else None}
    con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
    markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
    out={'scope':'exposed historical development, not promotion evidence','n_games':len(res),'date_min':res.date.min(),'date_max':res.date.max(),'scores':{'model':scores(yy,mp),'elo':scores(yy,ep)},'comparisons':comps,'calibration':bins,'season_scores':{},'odds_hist_nba_markets':markets,'closing_moneyline_comparison':'unavailable: no game moneyline market in NBA prop_lines','injury_features':'unavailable: no authenticated historical pretip injury snapshots joined','paper_roi':'unavailable: no Kalshi asks, fees or selection','bootstrap_games':5000,'seed':1462}
    for s,g in res.groupby('season'):
        out['season_scores'][str(s)]={'n':len(g),'model':scores(g.y.to_numpy(),g.model.to_numpy()),'elo':scores(g.y.to_numpy(),g.elo.to_numpy())}
    res.to_csv(OUT/'predictions.csv',index=False)
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
