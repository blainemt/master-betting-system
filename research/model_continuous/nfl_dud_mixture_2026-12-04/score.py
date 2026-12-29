"""MR-32 step 3: score 2025 (primary, played-only; S-DNP sensitivity), V-254a favorites, and 2026 descriptive. Frozen fit_params.json. Run from repo root."""
import sys,json,warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'.'); sys.path.insert(0,'research/model_continuous/nfl_dud_mixture_2026-12-04')
import numpy as np,pandas as pd
from models.harness import norm_name
from nlib import *
FP=json.load(open(D+'fit_params.json'))
B=2000; SEED=20261203
def lg(x): return float(x)
rng_cache={}
def boot_idx(G):
    if G not in rng_cache: rng_cache[G]=np.random.default_rng(SEED).integers(0,G,size=(B,G))
    return rng_cache[G]
def cstat(df,num,den='one',key='gid'):
    g=df.groupby(key).agg(a=(num,'sum'),b=(den,'sum')); a=g.a.values;b=g.b.values;G=len(g)
    pt=a.sum()/b.sum() if b.sum()>0 else np.nan
    if G<2: return dict(pt=pt,lo=np.nan,hi=np.nan,p2=np.nan,G=G,n=int(b.sum()))
    idx=boot_idx(G); bs=a[idx].sum(1)/np.maximum(b[idx].sum(1),1e-12)
    lo,hi=np.percentile(bs,[2.5,97.5]); ple=max((bs<=0).mean(),1/(B+1)); pge=max((bs>=0).mean(),1/(B+1))
    return dict(pt=float(pt),lo=float(lo),hi=float(hi),p2=float(min(1,2*min(ple,pge))),G=G,n=int(b.sum()),ple=float(ple))
def holm(ps):
    items=sorted([(p,k) for k,p in ps.items() if p is not None and np.isfinite(p)]); m=len(items); out={}; run=0
    for i,(p,k) in enumerate(items): run=max(run,min(1,(m-i)*p)); out[k]=run
    return out
def ll(p,y):
    p=np.clip(p,1e-4,1-1e-4); return -np.where(y==1,np.log(p),np.log(1-p))
ARMCOL=dict(ARMS)
def prep(L):
    L=L.copy(); L['one']=1.0
    for a,c in ARMS: L['ll_'+a]=ll(L[c].values,L.y.values); L['br_'+a]=(L[c].values-L.y.values)**2
    return L
def sel(L,col,lo=.8,hi=.999): return L[(L[col]>=lo)&(L[col]<hi)]
def gapcell(L,col):
    h=sel(L,col)
    if not len(h): return dict(n=0)
    h=h.assign(e=h.y-h[col],one=1.0); s=cstat(h,'e'); return dict(n=len(h),games=int(h.gid.nunique()),p=round(float(h[col].mean()),4),hit=round(float(h.y.mean()),4),gap=round(s['pt'],4),lo=round(s['lo'],4),hi=round(s['hi'],4),p2=s['p2'])
def Cset(L,cols=('pP','pF','pM','pD')):
    anyhi=np.zeros(len(L),bool)
    for c in cols: anyhi|=(L[c].values>=.8)
    return L[anyhi&(L.pP<.999)&(L.pM<.999)]
def U50(L): return L[(L.pP>=.5)&(L.pP<.999)&(L.pM>=.5)&(L.pM<.999)]
def distcell(L,mk,col):
    h=sel(L,col); out={}
    if mk=='player_receptions': groups={f'off{o}':h[h.off==o] for o in (1,2,3,4)}
    else: groups={'<=10':h[h.off<=10],'15-20':h[(h.off>=15)&(h.off<=20)],'>=25':h[h.off>=25]}
    for k,g in groups.items(): out[k]=gapcell(g,col)
    return out
def bandcell(L,col): return {f'{lo}-{hi}':gapcell(L[(L[col]>=lo)&(L[col]<hi)],col) for lo,hi in [(.8,.85),(.85,.9),(.9,.95),(.95,.999)]}
def full_table(L,mk):
    """L has arms. returns dict of descriptive tables"""
    out=dict(gap={},bands={},dist={},pos={})
    for a,c in ARMS:
        out['gap'][a]=gapcell(L,c); out['bands'][a]=bandcell(L,c); out['dist'][a]=distcell(L,mk,c)
        out['pos'][a]={g:gapcell(L[L.grp==g],c) for g in sorted(L.grp.unique())}
    C=prep(Cset(L)); U=prep(U50(L)); out['nC']=len(C); out['gC']=int(C.gid.nunique()); out['nU']=len(U)
    out['loss_C']={a:dict(ll=float(C['ll_'+a].mean()),br=float(C['br_'+a].mean())) for a,_ in ARMS}
    out['loss_U']={a:dict(ll=float(U['ll_'+a].mean()),br=float(U['br_'+a].mean())) for a,_ in ARMS}
    pairs=[('MIX','FLAT2'),('MIXD','FLAT2'),('MIX','PLAIN'),('MIX','PLAIN_D'),('MIXD','PLAIN_D'),('FLAT2','PLAIN'),('MIX','MIXD')]
    out['paired']={}
    for nm,S in (('C',C),('U50',U)):
        for x,y in pairs:
            S2=S.assign(dll=S['ll_'+x]-S['ll_'+y],dbr=S['br_'+x]-S['br_'+y])
            out['paired'][f'{nm}|{x}-{y}']=dict(ll=cstat(S2,'dll'),br=cstat(S2,'dbr'))
    return out,C
# --------------------------------------------------------------- 2025
T=train_frames(); DNP=pd.read_pickle(D+'dnp2025.pkl')
RES={'y2025':{},'dnp':{},'fav':{},'y2026':{},'meta':{}}
Cpool={'prim':[],'dnp':[]}
def legs2025(mk,dnp=False,P2=None):
    P=FP['t2324'][mk]; te=T[mk][T[mk].season==2025]
    if dnp:
        dd=DNP[DNP.market==mk]; te=pd.concat([te,dd],ignore_index=True)
    L=build_legs(te,mk,'t2324',P2 or P)
    return add_arms(L,P['insample']['delta_mix'],P['insample']['delta_plain'])
for mk in MKS:
    L=legs2025(mk); tab,C=full_table(L,mk); RES['y2025'][mk]=tab; Cpool['prim'].append(C.assign(mk=mk))
    Ld=legs2025(mk,dnp=True); tabd,Cd=full_table(Ld,mk); RES['dnp'][mk]=tabd; Cpool['dnp'].append(Cd.assign(mk=mk))
    RES['meta'][mk]=dict(test_player_games=int(len(T[mk][T[mk].season==2025])),games=int(T[mk][T[mk].season==2025].gid.nunique()),dnp_rows=int((DNP.market==mk).sum()),delta=FP['t2324'][mk]['insample'])
    # V-254a
    Pf=dict(groups={},all=FP['t2324'][mk]['fav'])
    te=T[mk][T[mk].season==2025]; Lf2=build_legs(te,mk,'t2324',Pf)[['gid','pid','off','pM']].rename(columns={'pM':'pMF'})
    Lm=L.merge(Lf2,on=['gid','pid','off'],how='inner')
    fv={}
    for side in ('fav','dog','pickem'):
        S=Lm[Lm.fav==side]
        if len(S)==0: continue
        t_,C_=full_table(S,mk)
        # MIX_FAV
        S2=S.assign(pMF=S.pMF); gcell=gapcell(S2,'pMF')
        C2=S2[((S2[['pP','pF','pM','pD','pMF']]>=.8).any(axis=1))&(S2.pP<.999)&(S2.pM<.999)&(S2.pMF<.999)].copy(); C2['one']=1.0
        C2['ll_F']=ll(C2.pF.values,C2.y.values); C2['ll_MF']=ll(C2.pMF.values,C2.y.values); C2['ll_M']=ll(C2.pM.values,C2.y.values)
        pr={}
        for nm,x,y in (('MIXFAV-FLAT2','ll_MF','ll_F'),('MIX-FLAT2','ll_M','ll_F')): pr[nm]=cstat(C2.assign(d=C2[x]-C2[y]),'d')
        fv[side]=dict(tab=t_,mixfav_gap=gcell,paired=pr,nC=len(C2),games=int(S.gid.nunique()))
    RES['fav'][mk]=fv
    print('2025',mk,'done',flush=True)
# pooled across markets (set C union)
for nm in ('prim','dnp'):
    C=pd.concat(Cpool[nm]); C['one']=1.0; out={}
    for x,y in [('MIX','FLAT2'),('MIXD','FLAT2'),('MIX','PLAIN'),('MIXD','PLAIN_D'),('FLAT2','PLAIN')]:
        out[f'{x}-{y}']=cstat(C.assign(d=C['ll_'+x]-C['ll_'+y]),'d')
    RES['y2025'].setdefault('pooled',{})[nm]=out
# Holm family F (primary)
hp={}
for mk in MKS:
    t=RES['y2025'][mk]
    for nm in ('MIX-FLAT2','MIXD-FLAT2','MIX-PLAIN'): hp[f'{mk}|ll {nm}']=t['paired'][f'C|{nm}']['ll']['p2']
    hp[f'{mk}|gap MIX']=t['gap']['MIX'].get('p2'); hp[f'{mk}|gap MIXD']=t['gap']['MIXD'].get('p2')
RES['holm']=holm(hp); RES['holm_raw']=hp
# verdict rule
def passrule(tabs,arm):
    out={}
    for mk in MKS:
        t=tabs[mk]; pl=t['paired'][f'C|{arm}-FLAT2']['ll']; g=t['gap'][arm]
        out[mk]=dict(ll_diff=pl['pt'],ll_hi=pl['hi'],gap=g['gap'],clause_i=bool(pl['hi']<0),clause_ii=bool(abs(g['gap'])<=0.01))
        out[mk]['pass']=out[mk]['clause_i'] and out[mk]['clause_ii']
    return out
for nm,tabs in (('primary',{mk:RES['y2025'][mk] for mk in MKS}),('S-DNP',{mk:RES['dnp'][mk] for mk in MKS})):
    for arm in ('MIX','MIXD'): RES.setdefault('verdict',{}).setdefault(nm,{})[arm]=passrule(tabs,arm)
# ---------------------------------------------------------------- 2026 descriptive
A0=pd.read_pickle(R+'/research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_anchors.pkl'); R0=pd.read_pickle(R+'/research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_rungs.pkl')
W=weekly(); W['nm']=W.player_display_name.fillna('').map(norm_name); pos_by_name=W.sort_values(['season','week']).groupby('nm').position.last().to_dict()
G=gmap()
def prep26(A):
    A=A[A.actual.notna()].copy(); A['pid']=A.pnorm; A['season']=2026; A['position']=A.pnorm.map(pos_by_name)
    A['fav']=[fav_flag(g,t,G) for g,t in zip(A.gid,A.team)]; return A
def arm_at(df,mk,P,thr):
    """arm probabilities at given thresholds for anchor-table rows df"""
    df=df.reset_index(drop=True); r=r_for(df.line.values,mk,'t2325'); mu0=solve(df.line.values,df.p.values,r,0.0,1.0)
    dv,cv=params_for(df,mk,P); mu1=solve(df.line.values,df.p.values,r,dv,cv); t=np.maximum(thr,1)
    L=pd.DataFrame(dict(pP=nsf(t,mu0,r),pM=msf(t,mu1,r,dv,cv)))
    L['ok']=~np.isnan(mu0)&~np.isnan(mu1); return add_arms(L,P['insample']['delta_mix'],P['insample']['delta_plain'])
FEE=lambda a: 0.07*a*(1-a)
for vname,asrc in (('primary',['box']),('S-DNP',['box','dnp0'])):
    RES['y2026'][vname]={}
    for mk in MKS:
        P=FP['t2325'][mk]; A=prep26(A0[(A0.market==mk)&A0.asrc.isin(asrc)]); A['grp']=pos_group(A.position,mk)
        L=build_legs(A,mk,'t2325',P); L=add_arms(L,P['insample']['delta_mix'],P['insample']['delta_plain'])
        tab,C=full_table(L,mk)
        favcells={}
        for side in ('fav','dog'):
            S=L[L.fav==side]
            if len(S): favcells[side]={a:gapcell(S,c) for a,c in ARMS}
        # rungs
        Rr=R0[(R0.market==mk)&R0.actual.notna()&R0.asrc.isin(asrc)].copy(); Rr['y']=(Rr.actual>=Rr.thr).astype(int)
        Rr=Rr.merge(A[['event_id','market','pnorm','line','p','grp']].drop_duplicates(['event_id','market','pnorm']),on=['event_id','market','pnorm'],how='inner')
        pr=arm_at(Rr,mk,P,Rr.thr.values); Rr=pd.concat([Rr.reset_index(drop=True),pr],axis=1); Rr=Rr[Rr.ok&(Rr.ask<.995)]
        rg={}
        for a,c in ARMS:
            f=Rr[(np.minimum(Rr[c],Rr.ask)>=.8)&(Rr.ask>=.825)].copy()
            if len(f):
                f['R']=f.y-f.ask-FEE(f.ask); f['one']=1.0; f['ea']=f.y-f.ask; s=cstat(f,'R'); s.update(hit=float(f.y.mean()),ask=float(f.ask.mean()),p=float(f[c].mean()),hit_minus_ask=cstat(f,'ea'),games=int(f.gid.nunique()),n=len(f)); rg[a]=s
        f=Rr[(Rr.ask>=.825)].copy()
        if len(f):
            f['R']=f.y-f.ask-FEE(f.ask); f['one']=1.0; s=cstat(f,'R'); s.update(hit=float(f.y.mean()),ask=float(f.ask.mean()),n=len(f),games=int(f.gid.nunique())); rg['ASK_ONLY']=s
        RES['y2026'][vname][mk]=dict(tab=tab,fav=favcells,rungs=rg,anchors=int(len(A)),games=int(A.gid.nunique()),rung_rows=int(len(Rr)))
        print('2026',vname,mk,flush=True)
json.dump(RES,open(D+'results.json','w'),indent=1,default=lambda o: float(o) if isinstance(o,(np.floating,np.integer)) else (bool(o) if isinstance(o,np.bool_) else str(o)))
print('done')
