"""Step 3: score per PREREG.md. Read-only. Uses frozen fit_params.json. Outputs results.json, results.txt."""
import json, os, sys, numpy as np, pandas as pd
from mixlib import *
from boxlib import box, stats, R, D
sys.path.insert(0,R)
from models.harness import norm_name
from engine import floor_cal, book_floor
from models.harness import nb_sf
B=2000; rng=np.random.default_rng(20261203)
FP=json.load(open(f'{D}/fit_params.json'))['params']; MIXP={g:(FP[g]['d'],FP[g]['c']) for g in FP}
log=[]
def pr(*a): s=' '.join(str(x) for x in a); print(s,flush=True); log.append(s)
rp=art_r('player_points')
# ---------------- holdout anchors
H=pd.read_pickle(f'{D}/hold_pts.pkl'); H=H[(H.line%1==.5)&H.p_over_nv.between(.02,.98)].copy()
H['r']=H.line.map(rp); H=H[H.r.notna()].copy(); H['g']=np.where(H.line<15,'role','star'); H=H.reset_index(drop=True); H['aid']=H.index
LM=pd.read_pickle(f'{D}/live_mu.pkl'); H=H.merge(LM[['event_id','player','mu_live','n_prior']],on=['event_id','player'],how='left')
pr('anchors',len(H),'games',H.gid.nunique(),H.groupby('g').size().to_dict(),'status',H.astat.value_counts().to_dict())
pr('share DNP/0-min of listed (role,star):',{g:round(float(H[H.g==g].astat.isin(['dnp','min0']).mean()),4) for g in ['role','star']},'nomatch/nobox excluded:',int(H.astat.isin(['nomatch','nobox']).sum()))
# arms: mu per arm
H['mu0']=solve(H.line.values,H.p_over_nv.values,H.r.values,0,1)
H['mu_mix']=np.nan; H['mu_ms']=np.nan
for g in ['role','star']:
    m=(H.g==g).values
    d,c=MIXP[g]; H.loc[m,'mu_mix']=solve(H.line.values[m],H.p_over_nv.values[m],H.r.values[m],d,c)
    d,c=SCOUT[g]; H.loc[m,'mu_ms']=solve(H.line.values[m],H.p_over_nv.values[m],H.r.values[m],d,c)
def gdc(g,which):
    return np.array([ (MIXP if which=='mix' else SCOUT)[x][0] for x in g]),np.array([(MIXP if which=='mix' else SCOUT)[x][1] for x in g])
FCV=json.load(open(f'{R}/data/iteration/floor_cal_v1.json'))['markets']; COEF=json.load(open(f'{R}/models/nba_coefficients.json'))['r']
def p_live(mu,line,p,k):
    if not (np.isfinite(mu) and np.isfinite(p)): return np.nan
    pf=floor_cal.probability('nba','points',int(k),float(mu),params=FCV)
    if pf is None: pf=nb_sf(k-.5,max(mu,.05),COEF['points'])
    pb=book_floor.book_floor_prob(float(line),float(p),float(k),'player_points','nba')
    return np.nan if pb is None else .5*pf+.5*pb
def arm_ps(df,k):
    """df rows (anchors) and thresholds k (arrays) -> dict arm->p"""
    r=df.r.values; g=df.g.values; out={}
    out['plain']=nsf(k,df.mu0.values,r)
    out['platt']=platt(np.clip(out['plain'],1e-9,1-1e-9),g)
    d,c=gdc(g,'mix'); out['mix']=msf(k,df.mu_mix.values,r,d,c)
    d,c=gdc(g,'scout'); out['mixs']=msf(k,df.mu_ms.values,r,d,c)
    return out
def outcome_cols(df,actual_col='pts'):
    st=df.astat.values; ya=np.full(len(df),np.nan)
    return st
# ---------------- synthetic alt legs
parts=[]
for off in range(1,13):
    t=H.copy(); t['off']=off; t['k']=np.floor(t.line)+1-off; t=t[t.k>=1].copy()
    ps=arm_ps(t,t.k.values)
    for a,v in ps.items(): t['p_'+a]=v
    live=np.full(len(t),np.nan); m=((t.line<10)&t.mu_live.notna()).values
    live[m]=[p_live(mu,l,p,k) for mu,l,p,k in zip(t.mu_live.values[m],t.line.values[m],t.p_over_nv.values[m],t.k.values[m])]; t['p_live']=live
    parts.append(t)
L=pd.concat(parts,ignore_index=True)
L['hit']=(L.pts>=L.k).astype(float)
L['y_b']=np.where(L.astat=='ok',L.hit,np.nan)
L['y_a']=np.where(L.astat=='ok',L.hit,np.where(L.astat.isin(['dnp','min0']),0.0,np.nan))
U=L[(L.p_plain.between(.5,.999,inclusive='neither'))&(L.p_platt.between(.5,.999,inclusive='neither'))&(L.p_mix.between(.5,.999,inclusive='neither'))].copy()
pr('legs',len(L),'U',len(U))
ARMS=['plain','platt','mix','mixs']
BANDS={'all':(0.8,1.01),'80-90':(0.8,0.9),'90-95':(0.9,0.95),'95+':(0.95,1.01)}
GR={'role':lambda d:d.g=='role','star':lambda d:d.g=='star','all':lambda d:d.g.notna()}
def build_gamefeat(Ux,ycol):
    """per-game sufficient statistics; returns (index games, matrix, colnames)"""
    cols={}; Ux=Ux[Ux[ycol].notna()].copy(); y=Ux[ycol]
    for a in ARMS:
        p=Ux['p_'+a].clip(1e-9,1-1e-9); cols[f'sq_{a}']=((p-y)**2); cols[f'll_{a}']=-(y*np.log(p)+(1-y)*np.log(1-p))
    cols['nU']=pd.Series(1.0,index=Ux.index)
    for a in ARMS+['live']:
        for gname,gf in GR.items():
            for bn,(lo,hi) in BANDS.items():
                m=(gf(Ux))&(Ux['p_'+a]>=lo)&(Ux['p_'+a]<hi)
                if a=='live': m=m&(Ux.line<10)&Ux.p_live.notna()
                pcol=Ux['p_'+a]
                cols[f'n|{a}|{gname}|{bn}']=m.astype(float); cols[f'e|{a}|{gname}|{bn}']=m*(y-pcol).fillna(0); cols[f'y|{a}|{gname}|{bn}']=m*y; cols[f'p|{a}|{gname}|{bn}']=m*pcol.fillna(0)
    # matched view: legs selected by PLAIN p>=.8, each arm scored on them
    for a in ARMS+['live']:
        for gname,gf in GR.items():
            m=(gf(Ux))&(Ux.p_plain>=.8)
            if a=='live': m=m&(Ux.line<10)&Ux.p_live.notna()
            pcol=Ux['p_'+a]; cols[f'n|{a}|{gname}|matched']=m.astype(float); cols[f'e|{a}|{gname}|matched']=m*(y-pcol).fillna(0)
    # live-vs-others on main<10 common legs with live available
    cm=(Ux.line<10)&Ux.p_live.notna()
    for a in ARMS+['live']:
        p=Ux['p_'+a].clip(1e-9,1-1e-9); cols[f'sqC_{a}']=cm*((p-y)**2).fillna(0); cols[f'llC_{a}']=cm*(-(y*np.log(p)+(1-y)*np.log(1-p))).fillna(0)
    cols['nC']=cm.astype(float)
    df=pd.DataFrame(cols); df['gid']=Ux.gid.values; G=df.groupby('gid').sum(); return G
def boot(G,B=B):
    Mx=G.values; n=len(G); idx=rng.integers(n,size=(B,n)); S=np.stack([Mx[idx[i]].sum(0) for i in range(B)]); return S,G.columns.tolist()
def run_treatment(ycol,tag):
    G=build_gamefeat(U,ycol); S,cn=boot(G); ci={c:i for i,c in enumerate(cn)}; tot=G.sum().values
    def stat(name,fn):  # fn(vec)->value
        pt=fn(tot); bs=np.array([fn(S[i]) for i in range(B)]) if False else None
        return pt
    def vec(fn):
        return fn(tot),fn(S.T)
    def ratio(num,den): return lambda v: v[ci[num]]/np.maximum(v[ci[den]],1e-12)
    res={'treatment':tag,'nU_legs':int(tot[ci['nU']]),'games':int((G.nU>0).sum())}
    # Brier/LL
    for a in ARMS:
        res[f'brier_{a}']=float(tot[ci[f'sq_{a}']]/tot[ci['nU']]); res[f'logloss_{a}']=float(tot[ci[f'll_{a}']]/tot[ci['nU']])
    def diff(name,x,y_):
        f=lambda v: (v[ci[f'{x}']]-v[ci[f'{y_}']])/np.maximum(v[ci['nU']],1e-12)
        pt,bs=vec(f); lo,hi=np.percentile(bs,[2.5,97.5]); p=min(1,(2*min((bs>=0).sum(),(bs<=0).sum())+1)/(B+1)); res[name]=dict(diff=float(pt),lo=float(lo),hi=float(hi),p=float(p))
    diff('dBrier_mix_platt','sq_mix','sq_platt'); diff('dBrier_mix_plain','sq_mix','sq_plain'); diff('dBrier_platt_plain','sq_platt','sq_plain'); diff('dBrier_mixs_platt','sq_mixs','sq_platt')
    diff('dLL_mix_platt','ll_mix','ll_platt'); diff('dLL_mix_plain','ll_mix','ll_plain'); diff('dLL_mixs_platt','ll_mixs','ll_platt')
    # gaps
    gaps={}
    for a in ARMS+['live']:
        for gname in GR:
            for bn in list(BANDS)+['matched']:
                nk=f'n|{a}|{gname}|{bn}'; ek=f'e|{a}|{gname}|{bn}'
                n=tot[ci[nk]]
                if n<1: continue
                f=ratio(ek,nk); pt,bs=vec(f); bs=bs[np.isfinite(bs)]
                lo,hi=np.percentile(bs,[2.5,97.5]); pv=min(1,(2*min((bs>=0).sum(),(bs<=0).sum())+1)/(B+1))
                row=dict(n=int(n),games=int(((G[nk]>0)).sum()),gap=float(pt),lo=float(lo),hi=float(hi),p=float(pv))
                if bn!='matched': row['p_mean']=float(tot[ci[f'p|{a}|{gname}|{bn}']]/n); row['hit']=float(tot[ci[f'y|{a}|{gname}|{bn}']]/n)
                gaps[f'{a}|{gname}|{bn}']=row
    res['gaps']=gaps
    # common-leg main<10 comparison incl LIVE
    cm={}
    for a in ARMS+['live']:
        cm[a]=dict(brier=float(tot[ci[f'sqC_{a}']]/max(tot[ci['nC']],1)),ll=float(tot[ci[f'llC_{a}']]/max(tot[ci['nC']],1)))
    cm['n']=int(tot[ci['nC']]); res['main_lt10_common']=cm
    # Holm family F1
    fam=[('dBrier_mix_platt',res['dBrier_mix_platt']['p']),('dBrier_mix_plain',res['dBrier_mix_plain']['p']),('dLL_mix_platt',res['dLL_mix_platt']['p']),
         ('role_gap_mix',gaps['mix|role|all']['p']),('star_gap_mix',gaps['mix|star|all']['p']),('role_gap_platt',gaps['platt|role|all']['p']),('star_gap_platt',gaps['platt|star|all']['p'])]
    order=sorted(range(len(fam)),key=lambda i:fam[i][1]); prev=0; holm={}
    for rank,i in enumerate(order):
        prev=max(prev,min(1,(len(fam)-rank)*fam[i][1])); holm[fam[i][0]]=dict(p_raw=fam[i][1],p_holm=prev)
    res['holm_F1']=holm
    return res,G
R_={}
for ycol,tag in [('y_b','b_void'),('y_a','a_all_listed')]:
    R_[tag],G=run_treatment(ycol,tag)
    r=R_[tag]; pr('\n==== treatment',tag,'legs U',r['nU_legs'],'games',r['games'])
    pr('Brier:',{a:round(r[f'brier_{a}'],5) for a in ARMS},' LL:',{a:round(r[f'logloss_{a}'],5) for a in ARMS})
    for k in ['dBrier_mix_platt','dBrier_mix_plain','dBrier_platt_plain','dBrier_mixs_platt','dLL_mix_platt','dLL_mix_plain','dLL_mixs_platt']:
        v=r[k]; pr(f'  {k}: {v["diff"]*1e4:+.2f}e-4 [{v["lo"]*1e4:+.2f},{v["hi"]*1e4:+.2f}] p={v["p"]:.4f}')
    pr('  Gap hit-p at own p>=.80 (pp):')
    for a in ARMS+['live']:
        for gname in ['role','star','all']:
            v=r['gaps'].get(f'{a}|{gname}|all')
            if v: pr(f'   {a:6s} {gname:5s} n={v["n"]:6d} games={v["games"]:3d} p={v["p_mean"]:.4f} hit={v["hit"]:.4f} gap={v["gap"]*100:+.2f} [{v["lo"]*100:+.2f},{v["hi"]*100:+.2f}]')
    pr('  Holm F1:',{k:(round(v['p_raw'],4),round(v['p_holm'],4)) for k,v in r['holm_F1'].items()})
    pr('  main<10 common legs (LIVE available):',r['main_lt10_common'])
# ---------------- decision rule
dec={}
for tag in R_:
    r=R_[tag]; br={a:r[f'brier_{a}'] for a in ['plain','platt','mix']}; best=min(br,key=br.get)
    rg=r['gaps']['mix|role|all']; sg=r['gaps']['mix|star|all']
    promote=(best=='mix') and abs(rg['gap'])<=.01 and abs(sg['gap'])<=.01
    kill=(rg['gap']<-.015) and rg['games']>=150
    dec[tag]=dict(best_brier=best,role_gap=rg['gap'],star_gap=sg['gap'],role_games=rg['games'],promote=bool(promote),kill=bool(kill),
                  verdict='PROMOTE-TO-LAB' if promote else ('KILL' if kill else 'INDETERMINATE'),
                  ci_supported=bool(promote and R_[tag]['holm_F1']['dBrier_mix_platt']['p_holm']<.05 and R_[tag]['dBrier_mix_platt']['hi']<0))
    pr('DECISION',tag,dec[tag])
# confound: gain retention
a_,b_=R_['a_all_listed'],R_['b_void']; conf={}
for nm in ['dBrier_mix_plain','dBrier_mix_platt']:
    ga,gb=-a_[nm]['diff'],-b_[nm]['diff']
    conf[nm]=dict(gain_a=ga,gain_b=gb,retention=(gb/ga if ga>0 else None),b_ci_excludes0=bool(b_[nm]['hi']<0 or b_[nm]['lo']>0),a_ci_excludes0=bool(a_[nm]['hi']<0 or a_[nm]['lo']>0),
                  vanishes_in_b=bool(not (b_[nm]['hi']<0) or (ga>0 and gb/ga<.5)))
pr('CONFOUND',conf)
# ---------------- Kalshi rungs
Lad=pd.read_pickle(f'{D}/ladder.pkl'); Lad=Lad[(Lad.market=='PROP:player_points')&Lad.yes_ask.notna()].copy()
Lad['pn']=Lad.player.map(norm_name); Lad['ts']=pd.to_datetime(Lad.fetched_at,utc=True,format='ISO8601')
H['pn']=H.player.map(norm_name); H['ts_a']=pd.to_datetime(H.fetched_at,utc=True,format='ISO8601'); H['tip']=pd.to_datetime(H.start,utc=True)
Lg={k:v for k,v in Lad.groupby(['event_id','pn'])}
rows=[]; nmatch=0
for a_row in H.itertuples():
    g=Lg.get((a_row.event_id,a_row.pn))
    if g is None: continue
    g=g[(g.ts<a_row.tip)]
    if g.empty: continue
    dt=(g.ts-a_row.ts_a).abs(); tmin=dt.min()
    if tmin>pd.Timedelta(minutes=20): continue
    ts_pick=g.ts[dt.idxmin()] if False else g.loc[dt.idxmin(),'ts']
    s=g[g.ts==ts_pick].drop_duplicates('threshold'); nmatch+=1
    for t in s.itertuples(): rows.append(dict(aid=a_row.aid,k=float(t.threshold),ask=float(t.yes_ask),bid=float(t.yes_bid) if t.yes_bid==t.yes_bid else np.nan,dt_min=tmin.total_seconds()/60))
K=pd.DataFrame(rows); pr('\nKalshi rung match: anchors matched',nmatch,'of',len(H),'rung rows',len(K))
K=K[(K.k>=1)&(K.ask>0)&(K.ask<1)].merge(H[['aid','gid','g','line','p_over_nv','r','mu0','mu_mix','mu_ms','mu_live','astat','pts']],on='aid')
ps=arm_ps(K,K.k.values)
for a,v in ps.items(): K['p_'+a]=v
K['p_live']=[p_live(mu,l,p,k) if l<10 else np.nan for mu,l,p,k in zip(K.mu_live,K.line,K.p_over_nv,K.k)]
K['hit']=(K.pts>=K.k).astype(float)
K['y_b']=np.where(K.astat=='ok',K.hit,np.nan); K['y_a']=np.where(K.astat=='ok',K.hit,np.where(K.astat.isin(['dnp','min0']),0.0,np.nan))
K['fee']=0.07*K.ask*(1-K.ask)
def rung_sets(Kx):
    s={}
    base=(Kx.ask>=.825)&(Kx.ask<=.995)
    s['ask_only']=base
    for a in ARMS+['live']:
        s[a]=base&(np.minimum(Kx['p_'+a],Kx.ask)>=.80)
    s['mix_not_plain']=s['mix']&~s['plain']; s['plain_not_mix']=s['plain']&~s['mix']; s['mix_not_platt']=s['mix']&~s['platt']; s['platt_not_mix']=s['platt']&~s['mix']
    return s
KR={}
for ycol,tag in [('y_b','b_void'),('y_a','a_all_listed')]:
    Kx=K[K[ycol].notna()].copy(); Kx['ret']=Kx[ycol]-Kx.ask-Kx.fee; sets=rung_sets(Kx); KR[tag]={}
    pr(f'\n==== Kalshi rungs ({tag}); legs with outcome {len(Kx)}, games {Kx.gid.nunique()}')
    for nm,m in sets.items():
        x=Kx[m]
        if nm=='live': x=x[x.line<10]
        if len(x)==0: KR[tag][nm]=dict(n=0); continue
        gg=x.groupby('gid').agg(n=('ret','size'),r=('ret','sum'),y=(ycol,'sum'),a=('ask','sum')); Mx=gg.values; G=len(gg); idx=rng.integers(G,size=(B,G))
        S=Mx[idx].sum(1); rr=S[:,1]/np.maximum(S[:,0],1); lo,hi=np.percentile(rr,[2.5,97.5])
        KR[tag][nm]=dict(n=int(len(x)),games=int(G),hit=float(x[ycol].mean()),ask=float(x.ask.mean()),ret=float(x.ret.mean()),lo=float(lo),hi=float(hi),p_mean={a:float(x['p_'+a].mean()) for a in ['plain','platt','mix']})
        v=KR[tag][nm]; pr(f'  {nm:14s} n={v["n"]:5d} games={v["games"]:3d} hit={v["hit"]:.3f} ask={v["ask"]:.3f} ret={v["ret"]*100:+.2f}% [{v["lo"]*100:+.2f},{v["hi"]*100:+.2f}]')
    pr('  (live restricted to main<10 legs; plain/platt/mix above are all main lines)')
    # same-legs comparison for main<10 rungs
    x=Kx[Kx.line<10]; sets2=rung_sets(x); KR[tag]['main_lt10']={}
    for nm in ['ask_only','plain','platt','mix','live']:
        z=x[sets2[nm]]
        if len(z): KR[tag]['main_lt10'][nm]=dict(n=int(len(z)),games=int(z.gid.nunique()),hit=float(z[ycol].mean()),ask=float(z.ask.mean()),ret=float(z.ret.mean()))
    pr('  main<10 rungs only:',{k:{kk:round(vv,4) if isinstance(vv,float) else vv for kk,vv in v.items()} for k,v in KR[tag]['main_lt10'].items()})
json.dump(dict(fit=MIXP,results=R_,decision=dec,confound=conf,kalshi=KR),open(f'{D}/results.json','w'),indent=1,default=float)
open(f'{D}/results.txt','w').write('\n'.join(log))
