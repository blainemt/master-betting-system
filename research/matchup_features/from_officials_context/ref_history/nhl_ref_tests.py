"""NHL referee-crew tests. Train = seasons 2023,2024; holdout = seasons 2025,2026 (2025-26 + first weeks of 2026-27).
Ref assignments + PP opps from api-web.nhle.com right-rail (nhl_rightrail_slim/). Prices/outcomes: repo cache nhl_points_scored.pkl (read-only)."""
import pandas as pd, numpy as np, json, glob, os
from collections import defaultdict
rng=np.random.default_rng(5); K=30; BASE_N=300
C='/workspace/master-betting/data/projection_cache/'
rows=[]
for f in glob.glob('nhl_rightrail_slim/*.json'):
    j=json.load(open(f))
    if j.get('missing') or not j.get('teamGameStats') or len(j.get('referees',[]))<2: continue
    t={x['category']:x for x in j['teamGameStats']}
    try:
        pa,ph=t['powerPlay']['awayValue'],t['powerPlay']['homeValue']
        (ga,oa),(gh,oh)=[tuple(map(int,s.split('/'))) for s in (pa,ph)]
        rows.append(dict(gid=j['gid'],refs='|'.join(j['referees']),pp_opp_a=oa,pp_opp_h=oh,ppg_a=ga,ppg_h=gh,pim_a=t['pim']['awayValue'],pim_h=t['pim']['homeValue']))
    except Exception: pass
r=pd.DataFrame(rows)
tg=pd.read_pickle(C+'nhl_situ/team_games.pkl'); tg['gid']=tg.gid.astype(str)
gm=tg[tg.home==True][['gid','date','season','team','opp','gf','ga','ot','so']].rename(columns={'team':'home_team','opp':'away_team'})
r['gid']=r.gid.astype(str)
# games after cache end (2026 games not in team_games): date from gid ordering is unavailable -> only keep those with date via team_games; others handled below
r=r.merge(gm,on='gid',how='left')
# fill missing dates for 2026 later games via NHL schedule not available => use max known date + order by gid
r['pp_opp']=r.pp_opp_a+r.pp_opp_h; r['pim']=r.pim_a+r.pim_h; r['ppg']=r.ppg_a+r.ppg_h
r['seas_n']=r.gid.str[:4].astype(int)
r=r.sort_values('gid').reset_index(drop=True)
# games w/o date (post Oct-20-2026): pseudo date by interpolation not needed for as-of ordering; ordering by gid is chronological within a season
r['date']=r.date.fillna('2026-12-31')
METR=['pp_opp','pim','ppg']
S={m:defaultdict(float) for m in METR}; N=defaultdict(int); hist={m:[] for m in METR}; idx={m:[] for m in METR}
r['refl']=r.refs.str.split('|')
# process in date blocks (ties by gid); games on same date are processed together using prior-only state
keys=list(zip(r.date,r.seas_n))
i=0
while i<len(r):
    j=i
    while j<len(r) and r.date[j]==r.date[i] and r.date[i]!='2026-12-31': j+=1
    if j==i: j=i+1   # undated rows processed one at a time in gid order
    blk=r.iloc[i:j]
    for _,x in blk.iterrows():
        for m in METR:
            idx[m].append(np.mean([S[m][o]/(N[o]+K) for o in x.refl]) if len(hist[m])>=100 else np.nan)
    for _,x in blk.iterrows():
        for m in METR:
            if len(hist[m])>=100:
                b=np.mean(hist[m][-BASE_N:])
                for o in x.refl: S[m][o]+=x[m]-b
        for o in x.refl: N[o]+=1
    for _,x in blk.iterrows():
        for m in METR: hist[m].append(x[m])
    i=j
for m in METR: r['crew_'+m]=idx[m]
r.drop(columns=['refl']).to_csv('nhl_games_refs_asof.csv',index=False)
rows=[dict(referee=o,games=N[o],**{f'{m}_dev_shrunk':S[m][o]/(N[o]+K) for m in METR},**{f'{m}_dev_raw':(S[m][o]/N[o]) for m in METR}) for o in N]
pd.DataFrame(rows).sort_values('games',ascending=False).to_csv('nhl_referee_index.csv',index=False)
R={'coverage':dict(games_with_refs_and_pp=int(len(r)),by_season=r.groupby('seas_n').size().to_dict(),referees=len(N)),
   'baseline_last300':{m:float(np.mean(hist[m][-BASE_N:])) for m in METR}}
# validity
def slope(d,m):
    base=pd.Series(hist[m]).rolling(BASE_N,min_periods=100).mean().shift(1).loc[d.index]
    y=(d[m]-base).values; x=d['crew_'+m].values; ok=~np.isnan(y)&~np.isnan(x); y,x=y[ok],x[ok]
    b=np.cov(x,y)[0,1]/np.var(x,ddof=1); res=y-y.mean()-b*(x-x.mean()); se=np.sqrt(np.sum((x-x.mean())**2*res**2))/np.sum((x-x.mean())**2)
    return dict(n=int(ok.sum()),slope=float(b),se=float(se),sd_index=float(x.std()),corr=float(np.corrcoef(x,y)[0,1]),effect_per_1sd=float(b*x.std()),game_sd=float(y.std()))
dated=r[r.date!='2026-12-31']
trg=dated[dated.seas_n<=2024]; hog=dated[dated.seas_n>=2025]
R['validity']={m:{'train':slope(trg,m),'holdout':slope(hog,m)} for m in METR}
# priced player-points props
p=pd.read_pickle(C+'nhl_points_scored.pkl'); p=p[p.modal].copy(); p['gid']=p.gid.astype(str)
p=p.merge(r[['gid','seas_n','crew_pp_opp','crew_pim','crew_ppg']],on='gid',how='inner').dropna(subset=['crew_pp_opp'])
p['pp_share']=p.pp_toi_ewm5  # as-of PP TOI proxy (seconds)
R['props_coverage']=dict(n=int(len(p)),by_season=p.groupby('seas_n').size().to_dict(),with_pp_toi=int(p.pp_share.notna().sum()))
def logit(q): return np.log(q/(1-q))
def fit(X,y,off,l2=1e-6):
    b=np.zeros(X.shape[1])
    for _ in range(60):
        z=off+X@b; q=1/(1+np.exp(-z)); W=q*(1-q); H=X.T@(X*W[:,None])+l2*np.eye(len(b)); st=np.linalg.solve(H,X.T@(y-q)-l2*b); b+=st
        if abs(st).max()<1e-9: break
    return b
def ll(y,z): q=np.clip(1/(1+np.exp(-z)),1e-9,1-1e-9); return -(y*np.log(q)+(1-y)*np.log(1-q))
def boot(v,g,n=2000):
    d=pd.DataFrame({'v':v,'g':g}).groupby('g').v.agg(['sum','count']); s=d['sum'].values;k=d['count'].values
    o=[s[ix].sum()/k[ix].sum() for ix in (rng.integers(0,len(s),len(s)) for _ in range(n))]; return [float(np.percentile(o,2.5)),float(np.percentile(o,97.5))]
ptr=p[p.seas_n<=2024]; pho=p[p.seas_n>=2025]
R['logit']={}
for m in ['pp_opp','pim']:
    sd=ptr['crew_'+m].std(); ppm=ptr.pp_share.mean(); pps=ptr.pp_share.std()
    for name,use in [('crew_only',False),('crew_x_ppshare',True)]:
        a=ptr.dropna(subset=['pp_share']) if use else ptr; b_=pho.dropna(subset=['pp_share']) if use else pho
        def X(d):
            z=d['crew_'+m].values/sd; cols=[np.ones(len(d)),z]
            if use: cols.append(z*(d.pp_share.values-ppm)/pps)
            return np.column_stack(cols)
        co=fit(X(a),a.y.values.astype(float),logit(a.market_p.values)); c0=fit(np.ones((len(a),1)),a.y.values.astype(float),logit(a.market_p.values))
        zb=logit(b_.market_p.values)+c0[0]; zm=logit(b_.market_p.values)+X(b_)@co; dl=ll(b_.y.values,zb)-ll(b_.y.values,zm)
        R['logit'][f'{m}:{name}']=dict(n_train=len(a),n_holdout=len(b_),coef=co.tolist(),gain_per_row=float(dl.mean()),gain_ci95=boot(dl,b_.gid.values))
# rules with baseline lift
def pay(d,side): return np.where(side=='over',np.where(d.y==1,d.over_decimal-1,-1.0),np.where(d.y==0,d.under_decimal-1,-1.0))
def lift(d,mask,side,n=3000):
    rr=pd.Series(pay(d,side),index=d.index); m=mask.reindex(d.index).fillna(False)
    df=pd.DataFrame({'g':d.gid,'r':rr,'m':m}); a=df.groupby('g').apply(lambda x:pd.Series({'sr':x.r[x.m].sum(),'sn':x.m.sum(),'ar':x.r.sum(),'an':len(x)}))
    if a.sn.sum()==0: return dict(n=0)
    sr,sn,ar,an=a.sr.values,a.sn.values,a.ar.values,a.an.values; o=[]
    for _ in range(n):
        ix=rng.integers(0,len(a),len(a)); o.append(sr[ix].sum()/max(sn[ix].sum(),1)-ar[ix].sum()/an[ix].sum())
    s=d[m]; hit=float((s.y==(1 if side=='over' else 0)).mean()); imp=float((s.market_p if side=='over' else 1-s.market_p).mean())
    return dict(n=int(sn.sum()),games=int(s.gid.nunique()),hit=hit,implied=imp,roi=float(sr.sum()/sn.sum()),baseline_roi=float(ar.sum()/an.sum()),lift=float(sr.sum()/sn.sum()-ar.sum()/an.sum()),lift_ci95=[float(np.percentile(o,2.5)),float(np.percentile(o,97.5))])
sdo=ptr.crew_pp_opp.std(); sdp=ptr.crew_pim.std(); hi_pp=ptr.pp_share.quantile(.67); lo_pp=ptr.pp_share.quantile(.33)
RU={}
specs=[('PP1 over | high-PP-TOI player & crew_pp_opp>=+1SD',lambda d:(d.pp_share>=hi_pp)&(d.crew_pp_opp>=sdo),'over'),
 ('PP2 under | low-PP-TOI player & crew_pp_opp<=-1SD',lambda d:(d.pp_share<=lo_pp)&(d.crew_pp_opp<=-sdo),'under'),
 ('PP3 over | any player & crew_pp_opp>=+1SD',lambda d:d.crew_pp_opp>=sdo,'over'),
 ('PP4 under | any player & crew_pp_opp<=-1SD',lambda d:d.crew_pp_opp<=-sdo,'under'),
 ('PP5 over | high-PP-TOI & crew_pp_opp>=+0.5SD',lambda d:(d.pp_share>=hi_pp)&(d.crew_pp_opp>=.5*sdo),'over'),
 ('PM1 over | high-PP-TOI & crew_pim>=+1SD',lambda d:(d.pp_share>=hi_pp)&(d.crew_pim>=sdp),'over'),
 ('PM2 under | low-PP-TOI & crew_pim<=-1SD',lambda d:(d.pp_share<=lo_pp)&(d.crew_pim<=-sdp),'under')]
for nme,f,side in specs: RU[nme]={'train':lift(ptr,f(ptr),side),'holdout':lift(pho,f(pho),side)}
R['rules']=RU
# unpriced: PP points (actual) vs player's as-of ewm among high PP-TOI players, by crew pp_opp index
q=p.dropna(subset=['pp_points_ewm5','pp_points']).copy(); q['resid']=q.pp_points-q.pp_points_ewm5
R['unpriced_pp_points']={}
for lab,d in [('train',q[q.seas_n<=2024]),('holdout',q[q.seas_n>=2025])]:
    for sub,dd in [('all',d),('high_ppTOI',d[d.pp_share>=hi_pp])]:
        x=dd.crew_pp_opp.values; y=dd.resid.values; b=np.cov(x,y)[0,1]/np.var(x,ddof=1)
        res=y-y.mean()-b*(x-x.mean()); cl=pd.DataFrame({'x':x-x.mean(),'r':res,'g':dd.gid.values}); cl['s']=cl.x*cl.r; se=np.sqrt((cl.groupby('g').s.sum()**2).sum())/np.sum(cl.x**2)
        R['unpriced_pp_points'][f'{lab}:{sub}']=dict(n=len(dd),slope=float(b),se_cluster=float(se),per_1sd=float(b*x.std()),mean_resid=float(y.mean()))
json.dump(R,open('nhl_ref_results.json','w'),indent=1,default=float)
print(json.dumps(R,indent=1,default=float)[:12000])
