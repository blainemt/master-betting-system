"""NHL Specialist OOS checkpoint (Dec 23 2026). Zero DB. Read-only inputs:
  data/predictions/nhl_<date>.json (canonical; _rerun/provenance ignored), research/nhl/goalie_features_cache/nhl_games.pkl.
Preregistered before outcomes were computed (written into this docstring first):
 Part A - forward confirmation of the Dec 17 candidate: served NHL points-NO (P(pts<=line), lines 0.5/1.5/2.5) at raw model p 0.80-0.97
   is overconfident. Dec 17 found holdout (Dec 1-16) -2.0 pts (CI -3.5..-0.5). Forward period = slates Dec 17, 18, 21 (only dates with
   canonical prediction files after Dec 16; no files for Dec 19, 20, 22). Also residual after planner shrink p_cal = 0.9863*model_p,
   in p_cal bands. PROMOTE a recalibration only if forward bias < 0 with game-clustered 95% CI excluding 0 AND the p_cal<0.88 residual
   is negative in discovery, holdout and forward.
 Part B - SOG calibration: model P(SOG<=line) for lines 0.5..4.5 (SOG under / 'NO' side) and the over side. Check bias by band in
   discovery (Oct 21-Nov 30), holdout (Dec 1-16), forward (Dec 17-21). PROMOTE only if a band shows |bias|>=2 pts with the same sign in
   all three periods and CIs excluding 0 in holdout and forward.
 Part C - H_stale: points-NO band rows whose features_asof is >=3 days before the slate date are worse calibrated (more negative bias)
   than rows with fresher features. Discovery/holdout/forward as above. PROMOTE only if stale-minus-fresh bias difference is negative
   in all three periods and the forward game-clustered CI excludes 0.
 Outcomes only for players with toi>0 (model conditional on playing). Bootstrap 1000 reps clustered by game, seed 23."""
import json,glob,os,numpy as np,pandas as pd,datetime as dt
from pathlib import Path
R=Path('/workspace/master-betting');C=R/'research/nhl/goalie_features_cache';O=Path(__file__).parent
g=pd.read_pickle(C/'nhl_games.pkl');g=g[g.toi>0][['gameId','playerId','pts','sog','toi']]
rows=[]
for p in sorted(glob.glob(str(R/'data/predictions/nhl_2026-*.json'))):
    b=os.path.basename(p)
    if 'rerun' in b or 'provenance' in b:continue
    d=json.load(open(p));date=d.get('date')
    if date>'2026-12-22':continue
    for k,v in d.get('players',{}).items():
        for mk,col in (('player_points','pts'),('player_shots_on_goal','sog')):
            m=(v.get('markets') or {}).get(mk)
            if not m or not m.get('pmf'):continue
            cdf=np.cumsum(m['pmf']);fa=m.get('features_asof')
            stale=(dt.date.fromisoformat(date)-dt.date.fromisoformat(fa)).days if fa else None
            lines=(0.5,1.5,2.5) if col=='pts' else (0.5,1.5,2.5,3.5,4.5)
            for line in lines:
                i=int(line-0.5)
                if i<len(cdf):rows.append(dict(date=date,market=col,gameId=int(v['event_id']),playerId=int(v['athlete_id']),team=v.get('team'),line=line,p_under=float(cdf[i]),features_asof=fa,stale_days=stale))
X=pd.DataFrame(rows).merge(g,on=['gameId','playerId'],how='inner')
X['under']=np.where(X.market=='pts',X.pts<=X.line-0.5,X.sog<=X.line-0.5).astype(float)
PER={'discovery':('2026-10-21','2026-11-30'),'holdout':('2026-12-01','2026-12-16'),'forward':('2026-12-17','2026-12-22')}
def sl(D,m,y='under',pc='p_under',diff=None):
    D=D[m];n=len(D)
    if n<30:return dict(n=int(n))
    a=D[y].values;pp=D[pc].values;bias=a.mean()-pp.mean()
    rng=np.random.default_rng(23);ug=D.gameId.unique();grp=D.groupby('gameId').indices;bs=[];bd=[]
    dv=D[diff].values if diff else None
    for _ in range(1000):
        ii=np.concatenate([grp[u] for u in rng.choice(ug,len(ug))])
        bs.append(a[ii].mean()-pp[ii].mean())
        if diff is not None:
            s1=dv[ii]==1;s0=dv[ii]==0
            if s1.sum() and s0.sum():bd.append((a[ii][s1].mean()-pp[ii][s1].mean())-(a[ii][s0].mean()-pp[ii][s0].mean()))
    out=dict(n=int(n),games=int(len(ug)),hit=round(float(a.mean()),4),p=round(float(pp.mean()),4),bias_pts=round(100*float(bias),2),
             ci=[round(100*float(np.percentile(bs,2.5)),2),round(100*float(np.percentile(bs,97.5)),2)],
             brier=round(float(np.mean((a-pp)**2)),4))
    if diff is not None and bd:
        s1=dv==1;s0=dv==0
        out['stale']=dict(n=int(s1.sum()),bias_pts=round(100*float(a[s1].mean()-pp[s1].mean()),2)) if s1.sum() else dict(n=0)
        out['fresh']=dict(n=int(s0.sum()),bias_pts=round(100*float(a[s0].mean()-pp[s0].mean()),2)) if s0.sum() else dict(n=0)
        out['stale_minus_fresh_pts']=round(100*float((a[s1].mean()-pp[s1].mean())-(a[s0].mean()-pp[s0].mean())),2) if s1.sum() and s0.sum() else None
        out['diff_ci']=[round(100*float(np.percentile(bd,2.5)),2),round(100*float(np.percentile(bd,97.5)),2)]
    return out
res=dict(coverage=dict(rows_joined=int(len(X)),dates=[X.date.min(),X.date.max()],n_dates=int(X.date.nunique()),
    forward_dates=sorted(X[X.date>='2026-12-17'].date.unique().tolist()),
    stale_days_by_date={d:{str(k):int(v) for k,v in s.stale_days.value_counts().items()} for d,s in X[X.date>='2026-12-10'].groupby('date')}))
P=X[X.market=='pts'];S=X[X.market=='sog']
band=P[(P.p_under>=0.80)&(P.p_under<=0.97)].copy();band['p_cal']=band.p_under*0.9863
res['A_points_no']={}
for nm,(a,b) in PER.items():
    D=band[(band.date>=a)&(band.date<=b)];r={'all_band':sl(D,np.ones(len(D),bool))}
    for lo,hi in ((0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,0.97)):r[f'p_{lo}-{hi}']=sl(D,((D.p_no if 'p_no' in D else D.p_under)>=lo).values&((D.p_under)<hi).values)
    for L in (0.5,1.5,2.5):r[f'line_{L}']=sl(D,(D.line==L).values)
    E=D.copy();E['p_under']=E.p_cal;rr={}
    for lo,hi in ((0.78,0.84),(0.84,0.88),(0.88,0.92),(0.92,0.96)):rr[f'pcal_{lo}-{hi}']=sl(E,((E.p_cal>=lo)&(E.p_cal<hi)).values)
    rr['pcal_lt_0.88']=sl(E,(E.p_cal<0.88).values);rr['all']=sl(E,np.ones(len(E),bool))
    r['after_shrink']=rr;res['A_points_no'][nm]=r
res['B_sog']={}
for nm,(a,b) in PER.items():
    D=S[(S.date>=a)&(S.date<=b)];r={}
    for lo,hi in ((0.05,0.20),(0.20,0.40),(0.40,0.60),(0.60,0.80),(0.80,0.97)):
        r[f'under_p_{lo}-{hi}']=sl(D,((D.p_under>=lo)&(D.p_under<hi)).values)
    for L in (0.5,1.5,2.5,3.5,4.5):r[f'line_{L}']=sl(D,(D.line==L).values)
    r['all']=sl(D,np.ones(len(D),bool));res['B_sog'][nm]=r
band['stale']=(band.stale_days>=3).astype(int)
res['C_stale_points_no']={}
for nm,(a,b) in PER.items():
    D=band[(band.date>=a)&(band.date<=b)]
    res['C_stale_points_no'][nm]=sl(D,np.ones(len(D),bool),diff='stale')
    res['C_stale_points_no'][nm]['stale_days_dist']={str(k):int(v) for k,v in D.stale_days.value_counts().items()}
# verdicts
A=res['A_points_no'];fw=A['forward']['all_band']
a_ok=('bias_pts' in fw and fw['bias_pts']<0 and fw['ci'][1]<0 and all(A[p]['after_shrink']['pcal_lt_0.88'].get('bias_pts',0)<0 for p in PER))
res['verdict_A']='PROMOTE (recommend)' if a_ok else 'NOT PROMOTED'
bv={}
for key in [k for k in res['B_sog']['discovery'] if k.startswith('under_p_')]:
    vals=[res['B_sog'][p][key] for p in PER]
    if any('bias_pts' not in v for v in vals):bv[key]='INSUFFICIENT';continue
    sgn=[np.sign(v['bias_pts']) for v in vals]
    ok=len(set(sgn))==1 and all(abs(v['bias_pts'])>=2 for v in vals) and all((v['ci'][0]>0 or v['ci'][1]<0) for v in vals[1:])
    bv[key]='PROMOTE (recommend)' if ok else 'NOT PROMOTED'
res['verdict_B']=bv
Cv=res['C_stale_points_no'];ds=[Cv[p].get('stale_minus_fresh_pts') for p in PER]
c_ok=all(d is not None and d<0 for d in ds) and Cv['forward'].get('diff_ci',[0,0])[1]<0
res['verdict_C']='PROMOTE (recommend)' if c_ok else 'NOT PROMOTED'
json.dump(res,open(O/'results.json','w'),indent=1,default=str)
band.to_csv(O/'points_no_band_rows.csv',index=False)
print(json.dumps(res,indent=1,default=str))
