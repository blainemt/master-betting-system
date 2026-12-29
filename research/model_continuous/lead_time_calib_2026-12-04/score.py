"""Step 2: score per PREREG.md. Read-only. Outputs results.json and results.txt."""
import json, glob, os, sys, math, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import brentq
R='/workspace/master-betting'; D=f'{R}/research/model_continuous/lead_time_calib_2026-12-04'; sys.path.insert(0,R)
from models.grade_evidence import statistic, explicit_dnp
B=2000; rng=np.random.default_rng(20261203)
PLATT={'role':(0.132,0.780),'star':(0.017,0.917)}
P=json.load(open(f'{R}/models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve_mu(line,p,r):
    k=int(np.floor(line))+1
    try: return brentq(lambda m: sf(k,m,r)-p,0.05,90)
    except ValueError: return np.nan
log=[]; 
def pr(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)

# ---------------- anchors + actuals
F=pd.read_pickle(f'{D}/anchors_F.pkl'); F=F[F.lead_h>=0].copy(); F['src']='F'
boxes={}
def box(e):
    if e in boxes: return boxes[e]
    for f in (f'{R}/data/raw/grading/espn_nba_{e}.json',f'{D}/box_cache/espn_nba_{e}.json'):
        if os.path.exists(f):
            b=json.load(open(f))
            comp=b.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed')
            boxes[e]=b if comp else None; return boxes[e]
    boxes[e]=None; return None
act={}; 
for (e,pl) in F[['event_id','player']].drop_duplicates().itertuples(index=False):
    b=box(e)
    if b is None: act[(e,pl)]=('nobox',np.nan); continue
    if explicit_dnp(b,'nba',pl): act[(e,pl)]=('dnp',np.nan); continue
    v=statistic(b,'nba',pl,[('PTS',)]); act[(e,pl)]=('ok',v) if v is not None else ('nomatch',np.nan)
F['astat']=[act[(e,p)][0] for e,p in zip(F.event_id,F.player)]; F['actual']=[act[(e,p)][1] for e,p in zip(F.event_id,F.player)]
F['gid']='F'+F.event_id; F['tip_pt']=pd.to_datetime(F.start,utc=True).dt.tz_convert('America/Los_Angeles').dt.hour
F['bucket']=F.slot.map({'T-6h':'F:T-6h','T-2h':'F:T-2h','T-60m':'F:T-60m','T-15m':'F:NC','T-3m':'F:T-3m'})
# NC: T-15m else T-3m for games lacking T-15m
has15=set(F[F.slot=='T-15m'].event_id); F.loc[(F.slot=='T-3m')&(~F.event_id.isin(has15)),'bucket']='F:NC'
F['season']=2026; F['early_class']=np.where(F.slot.isin(['T-6h','T-2h']),'EARLY',np.where(F.bucket=='F:NC','NC','other'))
pr('F anchors',len(F),'games',F.event_id.nunique(),'actual status',F.astat.value_counts().to_dict())

H=pd.read_pickle(f'{D}/anchors_H.pkl'); q=pd.read_pickle(f'{R}/data/engine/quotes_nba.pkl'); q=q[q.market=='player_points']
em=q.groupby('event_id').agg(season=('season','first'),commence=('commence','first')).reset_index()
am=q.groupby(['event_id','player']).agg(actual=('actual','first')).reset_index()
H=H.merge(em,on='event_id',how='inner').merge(am,on=['event_id','player'],how='left')
H['astat']=np.where(H.actual.notna(),'ok','nomatch'); H['gid']='H'+H.event_id
H['tip_pt']=pd.to_datetime(H.commence,utc=True).dt.tz_convert('America/Los_Angeles').dt.hour
H['bucket']=np.select([H.lead_h<=0.30,H.lead_h<=1.5,H.lead_h<=8],['H:NC','H:0.3-1.5h','H:1.5-8h'],'H:8-30h'); H['src']='H'
H['early_class']=np.where(H.lead_h>1.5,'EARLY',np.where(H.lead_h<=0.30,'NC','other'))
H=H[H.lead_h>=-0.1]
pr('H anchors',len(H),'games',H.event_id.nunique(),'by season',H.groupby('season').event_id.nunique().to_dict())

A=pd.concat([F[['src','gid','season','player','line','p_over_nv','lead_h','bucket','early_class','astat','actual','tip_pt','n_books']],H[['src','gid','season','player','line','p_over_nv','lead_h','bucket','early_class','astat','actual','tip_pt','n_books']]],ignore_index=True)
A=A[(A.p_over_nv>0.02)&(A.p_over_nv<0.98)].copy()
A['r']=A.line.map(rart); A=A[A.r.notna()].copy()
A['mu']=[solve_mu(l,p,r) for l,p,r in zip(A.line,A.p_over_nv,A.r)]; A=A[A.mu.notna()].copy()
pr('anchors after mu solve',len(A))

# ---------------- legs
out=[]
for off in range(1,13):
    t=A.copy(); t['off']=off; t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1].copy()
    t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t=t[(t.pm>0.5)&(t.pm<0.999)]; out.append(t)
L=pd.concat(out,ignore_index=True)
L['g']=np.where(L.line<15,'role','star'); z=np.log(L.pm/(1-L.pm))
a_=L.g.map(lambda g:PLATT[g][0]).values; b_=L.g.map(lambda g:PLATT[g][1]).values
L['pc']=1/(1+np.exp(-(a_+b_*z)))
L['y']=(L.actual>=L.thr).astype(float); L.loc[L.astat!='ok','y']=np.nan
L['y_dnp0']=L.y.copy(); L.loc[L.astat=='dnp','y_dnp0']=0.0
pr('legs',len(L))
def sel(col='pc'): return L[(L[col]>=0.80)]
S=sel('pc'); S_ok=S[S.y.notna()].copy()
pr('selected legs p_cal>=.80:',len(S),'with outcome',len(S_ok))

# ---------------- helpers
def gsum(x,pcol='pc',ycol='y'):
    x=x[x[ycol].notna()]
    return x.assign(e=x[ycol]-x[pcol]).groupby('gid').agg(e=('e','sum'),n=('e','size'))
def ci_single(x,pcol='pc',ycol='y'):
    gg=gsum(x,pcol,ycol)
    if len(gg)<2: return dict(n=int(gg.n.sum()) if len(gg) else 0,games=len(gg),gap=None,lo=None,hi=None)
    e=gg.e.values; n=gg.n.values; G=len(gg); idx=rng.integers(G,size=(B,G))
    v=e[idx].sum(1)/n[idx].sum(1)
    xx=x[x[ycol].notna()]
    return dict(n=int(n.sum()),games=G,p=round(float(xx[pcol].mean()),4),hit=round(float(xx[ycol].mean()),4),gap=round(float(e.sum()/n.sum()),4),lo=round(float(np.percentile(v,2.5)),4),hi=round(float(np.percentile(v,97.5)),4))
def contrast(x,early_mask,nc_mask,pcol='pc',ycol='y',games=None,label=''):
    x=x[x[ycol].notna()]
    ge=gsum(x[early_mask(x)],pcol,ycol); gn=gsum(x[nc_mask(x)],pcol,ycol)
    common=ge.index.intersection(gn.index)
    if games is not None: common=common.intersection(games)
    if len(common)<2: return dict(label=label,games=len(common),diff=None)
    e1,n1=ge.loc[common].e.values,ge.loc[common].n.values; e0,n0=gn.loc[common].e.values,gn.loc[common].n.values; G=len(common)
    idx=rng.integers(G,size=(B,G)); d=e1[idx].sum(1)/n1[idx].sum(1)-e0[idx].sum(1)/n0[idx].sum(1)
    ge_=e1.sum()/n1.sum(); gn_=e0.sum()/n0.sum(); lo,hi=np.percentile(d,[2.5,97.5]); p2=min(1,2*min((d>=0).mean(),(d<=0).mean()))
    return dict(label=label,games=G,n_early=int(n1.sum()),n_nc=int(n0.sum()),gap_early=round(float(ge_),4),gap_nc=round(float(gn_),4),diff=round(float(ge_-gn_),4),lo=round(float(lo),4),hi=round(float(hi),4),se=round(float(d.std()),4),p_boot=round(float(p2),4),mde=round(float(2.8*d.std()),4))
res={}
isE=lambda x:x.early_class=='EARLY'; isN=lambda x:x.early_class=='NC'
Sc=S_ok.copy()
# population for primary: F all, H season 2025 only
pop=Sc[(Sc.src=='F')|((Sc.src=='H')&(Sc.season==2025))]
# (1) primary
res['primary_F_H25']=contrast(pop,isE,isN,label='PRIMARY pooled F+H25 early(>1.5h) vs NC'); pr('PRIMARY',res['primary_F_H25'])
# (2) F only, (3) H25 only
res['F_only']=contrast(pop[pop.src=='F'],isE,isN,label='F only early(T-6h,T-2h) vs NC'); pr('F only',res['F_only'])
res['H25_only']=contrast(pop[pop.src=='H'],isE,isN,label='H25 only'); pr('H25 only',res['H25_only'])
# (4) per bucket F vs NC (Holm)
per=[]
for bk in ['F:T-6h','F:T-2h','F:T-60m']:
    per.append(contrast(Sc[Sc.src=='F'],lambda x,bk=bk:x.bucket==bk,lambda x:x.bucket=='F:NC',label=f'{bk} vs F:NC'))
ord_=sorted(range(3),key=lambda i:per[i]['p_boot'] if per[i].get('diff') is not None else 9); m=len(ord_); prev=0
for rank,i in enumerate(ord_):
    per[i]['p_holm']=round(max(prev,min(1,(m-rank)*per[i]['p_boot'])),4); prev=per[i]['p_holm']
res['per_bucket_F']=per
for r_ in per: pr('per-bucket',r_)
# (5) role, star pooled
for gname in ['role','star']:
    res[f'primary_{gname}']=contrast(pop[pop.g==gname],isE,isN,label=f'primary pooled F+H25 {gname}'); pr(gname,res[f'primary_{gname}'])
# (6) per-lead table
tab=[]
for src,bks in [('F',['F:T-6h','F:T-2h','F:T-60m','F:NC','F:T-3m']),('H',['H:8-30h','H:1.5-8h','H:0.3-1.5h','H:NC'])]:
    for bk in bks:
        for sub,msk in [('H25' if src=='H' else 'F',None)]:
            x=Sc[(Sc.bucket==bk)&((Sc.src=='F')|(Sc.season==2025))] if src=='H' else Sc[Sc.bucket==bk]
            c_=ci_single(x); c_.update(bucket=bk,pop='H25 (OOS)' if src=='H' else 'F 2026-27',mean_lead_h=round(float(x.lead_h.mean()),2) if len(x) else None); tab.append(c_)
        if src=='H':
            x=Sc[(Sc.bucket==bk)&(Sc.season==2024)]; c_=ci_single(x); c_.update(bucket=bk,pop='H24 (in-sample, descriptive)',mean_lead_h=round(float(x.lead_h.mean()),2) if len(x) else None); tab.append(c_)
res['per_lead_table']=tab
pr(pd.DataFrame(tab)[['pop','bucket','mean_lead_h','n','games','p','hit','gap','lo','hi']].to_string(index=False))
# c) p band split
for lo_,hi_ in [(0.80,0.90),(0.90,1.01)]:
    x=pop[(pop.pc>=lo_)&(pop.pc<hi_)]; res[f'primary_band_{lo_}']=contrast(x,isE,isN,label=f'primary band {lo_}-{hi_}'); pr('band',res[f'primary_band_{lo_}'])
# S1 raw pm selection
S1=L[(L.pm>=0.80)&L.y.notna()]; S1=S1[(S1.src=='F')|((S1.src=='H')&(S1.season==2025))]
res['S1_rawpm_primary']=contrast(S1,isE,isN,pcol='pm',label='S1 raw pm>=.80 primary'); pr('S1',res['S1_rawpm_primary'])
# e) S2 unmatched
def unmatched(x,label):
    e=x[isE(x)]; n=x[isN(x)]; ge=gsum(e); gn=gsum(n)
    if len(ge)<2 or len(gn)<2: return dict(label=label)
    i1=rng.integers(len(ge),size=(B,len(ge))); i0=rng.integers(len(gn),size=(B,len(gn)))
    d=ge.e.values[i1].sum(1)/ge.n.values[i1].sum(1)-gn.e.values[i0].sum(1)/gn.n.values[i0].sum(1)
    lo,hi=np.percentile(d,[2.5,97.5]); return dict(label=label,games_early=len(ge),games_nc=len(gn),gap_early=round(float(ge.e.sum()/ge.n.sum()),4),gap_nc=round(float(gn.e.sum()/gn.n.sum()),4),diff=round(float(ge.e.sum()/ge.n.sum()-gn.e.sum()/gn.n.sum()),4),lo=round(float(lo),4),hi=round(float(hi),4))
res['S2_unmatched']=unmatched(pop,'S2 unmatched pooled F+H25'); pr('S2',res['S2_unmatched'])
res['S2_unmatched_F']=unmatched(pop[pop.src=='F'],'S2 unmatched F'); pr('S2F',res['S2_unmatched_F'])
# S3 DNP as loss (F only, since H has no DNP evidence)
S3=L[(L.pc>=0.80)&L.y_dnp0.notna()&(L.src=='F')]
res['S3_dnp_loss_F']=contrast(S3,isE,isN,ycol='y_dnp0',label='S3 F explicit-DNP counted as loss'); pr('S3',res['S3_dnp_loss_F'])
# d) mechanism: line move & gate crossing, paired on (gid,player) F
def mech(src):
    a=A[(A.src==src)&((A.src=='F')|(A.season==2025))]
    e=a[a.early_class=='EARLY'].groupby(['gid','player']).agg(pe=('p_over_nv','mean'),line_e=('line','mean'),ne=('n_books','mean')).reset_index()
    n=a[a.early_class=='NC'].groupby(['gid','player']).agg(pn=('p_over_nv','mean'),line_n=('line','mean')).reset_index()
    m=e.merge(n,on=['gid','player']); 
    return dict(src=src,pairs=len(m),games=m.gid.nunique(),mean_line_move=round(float((m.line_n-m.line_e).mean()),3),mean_abs_line_move=round(float((m.line_n-m.line_e).abs().mean()),3),share_line_changed=round(float((m.line_n!=m.line_e).mean()),3),sd_dp_nv=round(float((m.pn-m.pe).std()),4))
res['mechanism']=[mech('F'),mech('H')]; pr('mech',res['mechanism'])
# gate crossing legs paired on (gid,player,off)
x=L[((L.src=='F')|(L.season==2025))]; ee=x[x.early_class=='EARLY'][['gid','player','off','thr','pc']]; nn=x[x.early_class=='NC'][['gid','player','off','thr','pc']]
mm=ee.merge(nn,on=['gid','player','thr'],suffixes=('_e','_n')); 
res['gate']=dict(pairs=len(mm),early_sel=int((mm.pc_e>=.8).sum()),nc_sel=int((mm.pc_n>=.8).sum()),both=int(((mm.pc_e>=.8)&(mm.pc_n>=.8)).sum()),early_only=int(((mm.pc_e>=.8)&(mm.pc_n<.8)).sum()),nc_only=int(((mm.pc_e<.8)&(mm.pc_n>=.8)).sum()),mean_pc_early=round(float(mm.pc_e.mean()),4),mean_pc_nc=round(float(mm.pc_n.mean()),4)); pr('gate',res['gate'])
# f) DNP / nomatch rates by bucket (anchors, F only for dnp)
rate=A.groupby('bucket').agg(n=('astat','size'),dnp=('astat',lambda s:round(float((s=='dnp').mean()),4)),nomatch=('astat',lambda s:round(float((s=='nomatch').mean()),4)),nobox=('astat',lambda s:round(float((s=='nobox').mean()),4))).reset_index()
res['status_rates']=rate.to_dict('records'); pr(rate.to_string(index=False))
# g) tip-hour mix
tm=A.drop_duplicates(['gid','bucket']).groupby('bucket').tip_pt.agg(lambda s:round(float((s>=18).mean()),3)).rename('share_tip_6pm_plus_PT'); res['tip_mix']=tm.to_dict(); pr(tm.to_string())
json.dump(res,open(f'{D}/results.json','w'),indent=1,default=str); open(f'{D}/results.txt','w').write('\n'.join(log))
