import numpy as np, pandas as pd, json, math
from scipy import stats
SEED=98801
B=600

def cluster_boot_ci(d, clusters, B=B, seed=SEED):
    d=np.asarray(d,float)
    if len(d)<2: return None,None
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if C<2: return None,None
    sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    rng=np.random.default_rng(seed); sb=np.empty(B)
    for i in range(B):
        idx=rng.integers(0,C,size=C); den=cnts[idx].sum()
        sb[i]=sums[idx].sum()/den if den>0 else np.nan
    sb=sb[np.isfinite(sb)]
    if len(sb)==0: return None,None
    lo,hi=np.percentile(sb,[2.5,97.5]); return float(lo),float(hi)

def roi_bootstrap(profit, capital, clusters, B=B, seed=SEED):
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if C<2: return None,None,None
    num=np.bincount(codes,weights=profit,minlength=C); den=np.bincount(codes,weights=capital,minlength=C)
    rng=np.random.default_rng(seed); sb=np.empty(B)
    for i in range(B):
        idx=rng.integers(0,C,size=C); dn=den[idx].sum()
        sb[i]=num[idx].sum()/dn if dn>0 else np.nan
    sb=sb[np.isfinite(sb)]
    if len(sb)==0: return None,None,None
    lo,hi=np.percentile(sb,[2.5,97.5]); p_le0=float((np.sum(sb<=0)+1)/(len(sb)+1))
    return float(lo),float(hi),p_le0

def cluster_t_p(d, clusters):
    d=np.asarray(d,float)
    if len(d)<2: return {'mean':float(np.mean(d)) if len(d) else None,'t':None,'p':None,'n_clusters':0}
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if C<2: return {'mean':float(np.mean(d)),'t':None,'p':None,'n_clusters':C}
    mean=d.mean(); sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    T=sums-cnts*mean; var=float(np.sum(T**2)*(C/(C-1.0))/(len(d)**2))
    if not math.isfinite(var) or var<=0: return {'mean':float(mean),'t':0.0,'p':1.0,'n_clusters':C}
    se=math.sqrt(var); t=mean/se; p=float(2*stats.t.sf(abs(t),df=max(C-1,1)))
    return {'mean':float(mean),'t':float(t),'p':p,'n_clusters':C}

def bh_holm(pvals):
    p=np.asarray(pvals,float); m=len(p)
    if m==0: return p,p
    order=np.argsort(p); ranked=p[order]
    q_sorted=np.minimum.accumulate((ranked*m/(np.arange(m)+1.0))[::-1])[::-1]
    q_sorted=np.clip(q_sorted,0,1)
    h_sorted=np.clip(np.maximum.accumulate((m-np.arange(m))*ranked),0,1)
    q=np.empty(m); h=np.empty(m); q[order]=q_sorted; h[order]=h_sorted
    return q,h

def loss_vec(p,y,kind):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); y=np.asarray(y,float)
    return (p-y)**2 if kind=='brier' else -(y*np.log(p)+(1-y)*np.log(1-p))

def cell_stats(d, cid):
    n=len(d)
    if n==0: return None
    profit=d.profit.values; cap=d.real_ask.values
    roi_pre=float((d.hit.values-cap).sum()/cap.sum()); roi_post=float(profit.sum()/cap.sum())
    lo_d,hi_d,p_d=roi_bootstrap(profit,cap,d.et_date.astype(str).values,seed=SEED+11)
    lo_g,hi_g,p_g=roi_bootstrap(profit,cap,d.game_cluster.astype(str).values,seed=SEED+12)
    lo_t,hi_t,p_t=roi_bootstrap(profit,cap,d.ticket.astype(str).values,seed=SEED+13)
    delta=d["div"].values; td=cluster_t_p(delta,d.et_date.astype(str).values); tg=cluster_t_p(delta,d.game_cluster.astype(str).values)
    pmean=max([x for x in [td['p'],tg['p']] if x is not None]) if (td['p'] is not None or tg['p'] is not None) else None
    dlo_d,dhi_d=cluster_boot_ci(delta,d.et_date.astype(str).values,seed=SEED+14)
    dlo_g,dhi_g=cluster_boot_ci(delta,d.game_cluster.astype(str).values,seed=SEED+15)
    return dict(cell_id=cid,n=int(n),n_dates=int(d.et_date.astype(str).nunique()),n_games=int(d.game_cluster.astype(str).nunique()),
                n_tickets=int(d.ticket.astype(str).nunique()),hit=float(d.hit.mean()),avg_ask=float(cap.mean()),avg_fair=float(d.fair_sel.mean()),
                div_mean=float(delta.mean()),div_t_date=td['t'],div_p_date=td['p'],div_t_game=tg['t'],div_p_game=tg['p'],div_p_used=pmean,
                div_ci_date=[dlo_d,dhi_d],div_ci_game=[dlo_g,dhi_g],
                roi_pre=roi_pre,roi_post=roi_post,
                roi_ci_date=[lo_d,hi_d],roi_ci_game=[lo_g,hi_g],roi_ci_ticket=[lo_t,hi_t],
                p_le0_date=p_d,p_le0_game=p_g,p_le0_ticket=p_t,p_used_roi=max([x for x in [p_d,p_g] if x is not None]) if (p_d is not None or p_g is not None) else None)

def placebo_perm(d, cid, sel='pos', Bp=600, seed=SEED+31):
    # shuffle fair_sel within et_date x market_type x source blocks; preserve pair structure of Kalshi/leg
    rng=np.random.default_rng(seed)
    d=d.copy().reset_index(drop=True)
    dd=d['div'].values
    if sel=='pos': mr=dd>0
    elif sel=='neg': mr=dd<=0
    elif sel.startswith('bucket:'):
        lo,hi=sel.split(':')[1].split(','); mr=(dd>float(lo))&(dd<=float(hi))
    else: mr=np.ones(len(d),bool)
    real = d[mr]
    real_roi = float(real.profit.sum()/real.real_ask.sum()) if len(real) else None
    blocks=[idx.index.values for _,idx in d.groupby([d.et_date.astype(str),d.market_type,d.source],sort=True)]
    vals=d.fair_sel.values; hit=d.hit.values; ask=d.real_ask.values; fee=d.fee.values; div_obs=d["div"].values
    cnt=0; ge=0; arr=[]
    for _ in range(Bp):
        fv=np.empty_like(vals)
        for idx in blocks:
            fv[idx]=rng.permutation(vals[idx])
        dv=fv-ask
        if sel=='pos':
            m=dv>0
        elif sel=='neg':
            m=dv<=0
        elif sel.startswith('bucket:'):
            lo,hi=sel.split(':')[1].split(','); lo=float(lo); hi=float(hi); m=(dv>lo)&(dv<=hi)
        else:
            m=np.ones(len(d),bool)
        if m.sum()==0: continue
        prof=hit[m]-ask[m]-fee[m]
        r=prof.sum()/ask[m].sum()
        arr.append(r); ge += (r>=real_roi) if real_roi is not None else 0; cnt+=1
    return real_roi, (float((ge+1)/(cnt+1)) if cnt else None), (float(np.mean(arr)) if arr else None), cnt

base=pd.read_parquet('research/freebuff_runs/fbq988_work/primary_with_b1_close.parquet')
base=base[(base.real_ask>0)&(base.real_ask<1)&(base.entry_bid>=0)&(base.entry_ask<=1.0000001)&(base.spread>=0)].copy()
base['hit']=base.hit.astype(float)
base['fee']=np.ceil(np.round(0.07*base.real_ask*(1-base.real_ask)*100,8))/100
base['profit']=base.hit-base.real_ask-base.fee
base['et_date']=base.et_date.astype(str)
print('base',len(base),'dates',base.et_date.nunique(),'games',base.game_cluster.nunique(),'tickets',base.ticket.nunique())
print('sports',base.sport.value_counts().to_dict()); print('markets',base.market_type.value_counts().to_dict())
print('ask range',base.real_ask.min(),base.real_ask.max(),'spread max',base.spread.max(),'fee mean',base.fee.mean())
print('dupe ticket+ticker',base.duplicated(['ticket','market_ticker','side']).sum())

cells=[]
def add(d,cid): 
    s=cell_stats(d,cid)
    if s: cells.append(s)
add(base,'ALL')
pos=base[base["div"]>0]; add(pos,'DIV_GT_0_PRIMARY')
neg=base[base["div"]<=0]; add(neg,'DIV_LE_0')
# divergence buckets
buckets=[('DIV_GT_0_LE_1C',0,0.01),('DIV_GT_1C_LE_2C',0.01,0.02),('DIV_GT_2C_LE_3C',0.02,0.03),('DIV_GT_3C',0.03,9)]
for cid,lo,hi in buckets[:3]: add(base[(base["div"]>lo)&(base["div"]<=hi)],cid)
add(base[base["div"]>0.03],'DIV_GT_3C')
add(base[base["div"]<-0.01],'DIV_LT_NEG1C')
add(base[(base["div"]>=-0.01)&(base["div"]<=0)],'DIV_NEG1C_TO_0')
# market/sport/source cells
for m in sorted(base.market_type.unique()):
    add(base[base.market_type==m],f'ALL_MKT_{m}')
    add(base[(base.market_type==m)&(base["div"]>0)],f'POS_MKT_{m}')
for sp in sorted(base.sport.unique()):
    add(base[base.sport==sp],f'ALL_SPORT_{sp}')
    add(base[(base.sport==sp)&(base["div"]>0)],f'POS_SPORT_{sp}')
for src in sorted(base.source.unique()):
    add(base[base.source==src],f'ALL_SRC_{src}')
    add(base[(base.source==src)&(base["div"]>0)],f'POS_SRC_{src}')
# date-level records for table
dates=base.groupby('et_date').agg(n=('hit','size'),hit=('hit','mean'),ask=('real_ask','mean'),div=('div','mean'),roi_post=('profit',lambda p: np.nan)).reset_index()
dates['roi_post']=[base[base.et_date==dt].profit.sum()/base[base.et_date==dt].real_ask.sum() for dt in dates.et_date]
dates['game_src']=[base[base.et_date==dt].groupby('source').size().to_dict() for dt in dates.et_date]
print('\nDATE TABLE'); print(dates.to_string())

# multiplicity over ROI cells (cells list) using p_used_roi? Use p_used_roi for ROI; also add div mean cells? We'll ledger all with primary metric p_used_roi for ROI cells.
led=[]
for c in cells:
    led.append({'cell_id':c['cell_id']+'_roi','kind':'roi','family':'primary_roi','p':c['p_used_roi'],'n':c['n'],'estimate':c['roi_post']})
pvals=[x['p'] for x in led if x['p'] is not None]
q,h=bh_holm(pvals)
it=iter(zip(q,h))
for x in led:
    if x['p'] is not None: qq,hh=next(it); x['q_bh']=qq; x['p_holm']=hh; x['sig']=bool(x['p']<=0.05 and qq<=0.05 and hh<=0.05)
    else: x['q_bh']=None; x['p_holm']=None; x['sig']=False
lmap={x['cell_id']:x for x in led}
for c in cells:
    m=lmap[c['cell_id']+'_roi']; c.update(q_bh=m['q_bh'],p_holm=m['p_holm'],sig_bh_holm=m['sig'])

print('\nROI CELLS')
def fm(x,n=4):
    return 'NA' if x is None else (f'{x:.{n}f}' if isinstance(x,float) else str(x))
for c in cells:
    print(f"{c['cell_id']:35s} n={c['n']:3d} d={c['n_dates']} g={c['n_games']:3d} hit={fm(c['hit'])} ask={fm(c['avg_ask'])} div={fm(c['div_mean'])} roipre={fm(c['roi_pre'])} roipost={fm(c['roi_post'])} CIg={c['roi_ci_game']} CId={c['roi_ci_date']} p={fm(c['p_used_roi'],3)} q={fm(c['q_bh'],3)} holm={fm(c['p_holm'],3)} sig={c['sig_bh_holm']}")

# placebo for key selection cells
print('\nPLACEBO')
plac={}
for cid,sel in [('DIV_GT_0_PRIMARY','pos'),('DIV_GT_0_LE_1C','bucket:0,0.01'),('DIV_GT_1C_LE_2C','bucket:0.01,0.02'),('DIV_GT_2C_LE_3C','bucket:0.02,0.03'),('DIV_GT_3C','bucket:0.03,9'),('DIV_LE_0','neg')]:
    r,p,pm,cnt=placebo_perm(base,cid,sel=sel,Bp=600)
    plac[cid]=dict(real_roi_post=r,p_perm=p,placebo_mean_roi=pm,n_perm=cnt)
    print(cid,plac[cid])

# ticket-cluster sensitivity primary
c=next(x for x in cells if x['cell_id']=='DIV_GT_0_PRIMARY')
print('\nprimary ticket cluster CI/p',c['roi_ci_ticket'],c['p_le0_ticket'])

# calibration Brier/logloss: fair vs mid vs ask; paired cluster bootstrap on loss differences
cal={}
for name,d0 in [('ALL',base),('DIV_GT_0',pos),('B1_AVAIL',base[base.b1_fair_sel.notna()])]:
    d=d0.copy()
    if name=='DIV_GT_0': pass
    if name=='B1_AVAIL': d=d[d.b1_fair_sel.notna()]
    y=d.hit.values; f=d.fair_sel.values; mid=((d.entry_bid.values+d.entry_ask.values)/2.0); ask=d.real_ask.values
    b1=d.b1_fair_sel.values
    for kind in ['brier','logloss']:
        lf=loss_vec(f,y,kind); lm=loss_vec(mid,y,kind); la=loss_vec(ask,y,kind)
        comps=[('fair_minus_mid',lf-lm),('fair_minus_ask',lf-la),('mid_minus_ask',lm-la)]
        if name=='B1_AVAIL':
            lb1=loss_vec(b1,y,kind)
            comps += [('fair_minus_b1',lf-lb1),('mid_minus_b1',lm-lb1),('b1_minus_fair',lb1-lf)]
        for cid,delta in comps:
            td=cluster_t_p(delta,d.et_date.values); tg=cluster_t_p(delta,d.game_cluster.values)
            lo_d,hi_d=cluster_boot_ci(delta,d.et_date.values,seed=SEED+41); lo_g,hi_g=cluster_boot_ci(delta,d.game_cluster.values,seed=SEED+42)
            pv=max(td['p'],tg['p']) if (td['p'] is not None and tg['p'] is not None) else None
            rec=dict(sample=name,kind=kind,comparison=cid,n=int(len(d)),loss_fair=float(lf.mean()),loss_mid=float(lm.mean()),loss_ask=float(la.mean()),mean_delta=float(delta.mean()),ci_game=[lo_g,hi_g],ci_date=[lo_d,hi_d],t_date=td['t'],p_date=td['p'],t_game=tg['t'],p_game=tg['p'],p_used=pv)
            if name=='B1_AVAIL': rec['loss_b1']=float(lb1.mean())
            cal[f'{name}_{kind}_{cid}']=rec
print('\nCALIBRATION')
for k,v in cal.items(): print(k,{kk:(round(vv,5) if isinstance(vv,float) else vv) for kk,vv in v.items() if kk in ['loss_fair','loss_mid','loss_ask','loss_b1','mean_delta','ci_game','ci_date','p_used']})

# append calibration cells to multiplicity? keep separate ledger and combine ROI+cal for final BH ledger later
out={'sample':{'n':len(base),'dates':sorted(base.et_date.unique().tolist()),'n_dates':int(base.et_date.nunique()),'n_tickets':int(base.ticket.nunique()),'n_games':int(base.game_cluster.nunique()),'sports':base.sport.value_counts().to_dict(),'markets':base.market_type.value_counts().to_dict(),'sources':base.source.value_counts().to_dict()},
     'cells':cells,'placebo':plac,'calibration':cal,'date_table':dates.to_dict(orient='records'),'ledger_roi':led}
json.dump(out,open('research/freebuff_runs/fbq988_work/primary_eval.json','w'),indent=2,default=str)
print('\nsaved primary_eval.json')
