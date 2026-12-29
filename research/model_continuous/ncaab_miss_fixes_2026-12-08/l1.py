"""L1: historical games. Fit seasons 2024-26, score 2027 (Nov 1-28 2026). Synthetic rungs on a k-sd grid around the model mean."""
import json,numpy as np,pandas as pd,sys
from lib import *
D='/workspace/master-betting/'
f=pd.read_parquet(D+'research/cbb_track_2026-11-30/data/forecasts.parquet'); f=f[(f.final==True)&f.total.notna()&f.margin.notna()].copy()
f['game']=f.game_id
# closing lines
cl=pd.read_parquet(D+'data/cbb/closing_lines.parquet'); cl=cl.sort_values(['game_id','priority']).drop_duplicates('game_id')
f=f.merge(cl[['game_id','total','home_spread']].rename(columns={'total':'cl_total','home_spread':'cl_hs'}),on='game_id',how='left')
f['cl_margin']=-f.cl_hs
out={}
MODE=sys.argv[1] if len(sys.argv)>1 else 'served'   # served = mean_* (what live pricing uses); sens = new_mean_*
mt,mm=('mean_total','mean_margin') if MODE=='served' else ('new_mean_total','new_mean_margin')
f['mt']=f[mt]; f['mm']=f[mm]
fit=f[f.season<=2026]; te=f[f.season==2027]
print(MODE,'fit games',len(fit),'test games',len(te),'closing lines fit/test',fit.cl_total.notna().sum(),te.cl_total.notna().sum())
# ---- residual sd report
rep=[]
for name,gp in [('2024',f[f.season==2024]),('2025',f[f.season==2025]),('2026',f[f.season==2026]),('2027 Nov',te)]:
    rt=gp.total-gp.mt; rm=gp.margin-gp.mm
    zt=rt/gp.sd_total; zm=rm/gp.sd_margin
    from scipy.stats import kurtosis
    row=dict(set=name,n=len(gp),sd_total_resid=round(rt.std(),2),sd_total_used=round(gp.sd_total.mean(),2),bias_total=round(rt.mean(),2),sd_margin_resid=round(rm.std(),2),sd_margin_used=round(gp.sd_margin.mean(),2),bias_margin=round(rm.mean(),2),
             kurt_t=round(kurtosis(rt),2),kurt_m=round(kurtosis(rm),2))
    for k in (2,2.5,3): row[f'tot_z<-{k}']=round(float((zt<-k).mean()),4); row[f'tot_z>{k}']=round(float((zt>k).mean()),4)
    for k in (2,2.5,3): row[f'mar_|z|>{k}']=round(float((zm.abs()>k).mean()),4)
    c=gp.dropna(subset=['cl_total'])
    if len(c): row.update(n_cl=len(c),sd_total_vs_close=round((c.total-c.cl_total).std(),2),bias_vs_close=round((c.total-c.cl_total).mean(),2),sd_margin_vs_close=round((c.margin-c.cl_margin).std(),2),model_minus_close_total_sd=round((c.mt-c.cl_total).std(),2))
    rep.append(row)
print(pd.DataFrame(rep).T.to_string())
out['residual_report']=rep
print('normal expected tails: z<-2 %.4f, <-2.5 %.4f, <-3 %.4f'%(norm.cdf(-2),norm.cdf(-2.5),norm.cdf(-3)))
# ---- rungs
KS=np.arange(-2.5,2.51,.25)
def rungs(g,mean_t,sd_t,mean_m,sd_m,tag=''):
    R=[]
    for k in KS:
        X=np.floor(mean_t+k*sd_t)+.5
        R.append(pd.DataFrame(dict(game=g.game_id.values,fam='total',k=k,X=X,mean=mean_t,sd=sd_t,yes=(g.total.values>X).astype(int),fav=1)))
        fav=np.sign(g.mm.values); fav[fav==0]=1
        Xm=np.floor(np.abs(g.mm.values)+k*sd_m)+.5
        ok=Xm>=1.5
        d=pd.DataFrame(dict(game=g.game_id.values,fam='spread',k=k,X=Xm,mean=np.abs(g.mm.values),sd=sd_m,yes=((fav*g.margin.values)>Xm).astype(int),fav=1))
        R.append(d[ok])
    return pd.concat(R,ignore_index=True)
def mk(g):
    R=rungs(g,g.mt.values,g.sd_total.values,g.mm.values,g.sd_margin.values)
    gi=g.set_index('game_id')
    R['cl_total']=R.game.map(gi.cl_total); R['cl_margin']=R.game.map(gi.cl_margin)
    R['fav']=np.where(R.fam=='spread',np.sign(R.game.map(gi.mm)),1)
    R['cl_margin']=R.cl_margin*np.where(R.fam=='spread',R.fav,1)   # to favorite orientation
    # long format: YES leg and NO leg
    ties=(R.fam=='spread').values
    R['p_yes']=np.where(ties,gtn(R['mean'],R.sd,R.X,True),gtn(R['mean'],R.sd,R.X,False))
    return R
Rf=mk(fit); Rt=mk(te)
print('rungs fit/test',len(Rf),len(Rt))
def legs(R,p_yes):
    Y=R.assign(side='yes',p=p_yes,y=R.yes); N=R.assign(side='no',p=1-p_yes,y=1-R.yes)
    return pd.concat([Y,N],ignore_index=True)
# ---- arm (a): fat tails fit on z
fits={}
for fam,col_res,col_sd,col_mean,src in [('total','total','sd_total','mt',fit),('spread','margin','sd_margin','mm',fit)]:
    z=((src[col_res]-src[col_mean])/src[col_sd]).values
    best=None; tab=[]
    for nu in (4,6,10,20,1000):
        if nu>=500: f_=lambda s: -np.sum(norm.logpdf(z/s)-np.log(s))
        else: f_=lambda s: -np.sum(tdist.logpdf(z/s,nu)-np.log(s))
        r=minimize_scalar(f_,bounds=(.5,2.5),method='bounded'); tab.append((nu,round(r.x,4),round(-r.fun,1)))
        if best is None or -r.fun>best[2]: best=(nu,r.x,-r.fun)
    # bias too (location)  -- location kept 0 per prereg
    fits[fam]=dict(nu=int(best[0]),s=float(best[1]),table=tab); print('arm a fit',fam,tab,'-> best',best[:2])
def p_a(R):
    p=np.empty(len(R))
    for fam in ('total','spread'):
        m=(R.fam==fam).values; ft=fits[fam]
        p[m]=gtt(R['mean'][m].values,R.sd[m].values,R.X[m].values,ft['s'],ft['nu'],fam=='spread')
    return p
# ---- arm (b): tail multiplier m on 1-p for p>=.75 sides
def side_ll_b(m,L):
    q=1-np.minimum(1,m*(1-L.p)); return ll(L.y,q).mean()
Lf=legs(Rf,Rf.p_yes); mfit={}
for fam in ('total','spread'):
    s_=Lf[(Lf.fam==fam)&(Lf.p>=.75)]
    r=minimize_scalar(lambda m: side_ll_b(m,s_),bounds=(1,6),method='bounded'); mfit[fam]=float(r.x); print('arm b fit m',fam,r.x,'n',len(s_))
def p_b_side(L):
    q=L.p.values.copy(); 
    for fam in ('total','spread'):
        m=((L.fam==fam)&(L.p>=.75)).values; q[m]=1-np.minimum(1,mfit[fam]*(1-L.p.values[m]))
    return q
# ---- arm (c): shifts
dfit={}
def p_shift(L,d_o,d_u,d_s):
    q=L.p.values.copy()
    sh=np.zeros(len(L)); 
    sh[((L.fam=='total')&(L.side=='yes')).values]=d_o
    sh[((L.fam=='total')&(L.side=='no')).values]=d_u
    sh[((L.fam=='spread')&(L.side=='yes')).values]=d_s
    ap=sh!=0
    mean=L['mean'].values+sh
    py=np.where((L.fam=='spread').values,gtn(mean,L.sd.values,L.X.values,True),gtn(mean,L.sd.values,L.X.values,False))
    q=np.where(L.side.values=='yes',py,1-py)
    return np.where(ap,q,L.p.values)
for name,mask,idx in [('o',((Lf.fam=='total')&(Lf.side=='yes')&(Lf.p>=.75)),0),('u',((Lf.fam=='total')&(Lf.side=='no')&(Lf.p>=.75)),1),('s',((Lf.fam=='spread')&(Lf.side=='yes')&(Lf.p>=.75)),2)]:
    s_=Lf[mask]
    def obj(d):
        a=[0,0,0]; a[idx]=d; return ll(s_.y,p_shift(s_,*a)).mean()
    r=minimize_scalar(obj,bounds=(-12,12),method='bounded'); dfit[name]=float(r.x); print('arm c fit delta',name,r.x,'n',len(s_))
# ---- arm (f): market-anchored mean using closing lines
ffit=fit.dropna(subset=['cl_total','cl_margin']); wfit={}
for fam,res_,mean_,cl_ in [('total','total','mt','cl_total'),('spread','margin','mm','cl_margin')]:
    best=None
    for w in np.arange(0,1.21,.05):
        mu=ffit[cl_]+w*(ffit[mean_]-ffit[cl_]); s=(ffit[res_]-mu).std(); L_=-(norm.logpdf((ffit[res_]-mu)/s)-np.log(s)).sum()
        if best is None or L_<best[0]: best=(L_,w,s)
    wfit[fam]=dict(w=float(best[1]),sd=float(best[2])); print('arm f fit',fam,best)
def p_f(R,fam_only=None):
    p=np.full(len(R),np.nan)
    for fam,clc,mean_ in [('total','cl_total',None),('spread','cl_margin',None)]:
        m=((R.fam==fam)&R[clc].notna()).values
        mu=R[clc][m].values+wfit[fam]['w']*(R['mean'][m].values-R[clc][m].values)
        p[m]=gtn(mu,wfit[fam]['sd'],R.X[m].values,fam=='spread')
    return p
# ---- assemble test legs and arms
Lt=legs(Rt,Rt.p_yes)
Lt['pa']=legs(Rt,p_a(Rt)).p.values
Lt['pb']=p_b_side(Lt)
Lt['pc']=p_shift(Lt,dfit['o'],dfit['u'],dfit['s'])
pf=legs(Rt,p_f(Rt)).p.values; Lt['pf']=pf
base=Lt.p
S=Lt[(Lt.p>=.75)].copy()
print('L1 test legs',len(Lt),'S75',len(S),'games',S.game.nunique())
res={}
pvals={}; 
for a,col in [('a','pa'),('b','pb'),('c','pc'),('f','pf')]:
    s_=S.dropna(subset=[col]).copy() if a=='f' else S.copy()
    s_['dll']=ll(s_.y,s_[col])-ll(s_.y,s_.p); s_['dbr']=br(s_.y,s_[col])-br(s_.y,s_.p)
    m,lo,hi,bs=cboot(s_,'dll'); mb,lob,hib,_=cboot(s_,'dbr')
    res[a]=dict(n=len(s_),games=int(s_.game.nunique()),dLL=m,lo=lo,hi=hi,dBrier=mb,dBr_lo=lob,dBr_hi=hib,p=pval(bs),base_LL=float(ll(s_.y,s_.p).mean()),arm_LL=float(ll(s_.y,s_[col]).mean()),
        base_bands=bands(s_,'p'),arm_bands_on_armp=bands(s_.assign(p=s_[col]),'p') ,hit_gap_base_pp=round(100*float((s_.y-s_.p).mean()),2),hit_gap_arm_pp=round(100*float((s_.y-s_[col]).mean()),2))
    # by fam/side
    sub={}
    for (fam,side),gp in s_.groupby(['fam','side']):
        gp=gp.copy(); gp['dll']=ll(gp.y,gp[col])-ll(gp.y,gp.p); mm_,l_,h_,_=cboot(gp,'dll'); sub[f'{fam}-{side}']=dict(n=len(gp),dLL=round(mm_,5),lo=round(l_,5),hi=round(h_,5),base_gap_pp=round(100*float((gp.y-gp.p).mean()),2),arm_gap_pp=round(100*float((gp.y-gp[col]).mean()),2))
    res[a]['by_fam_side']=sub
    pvals[a]=res[a]['p']
ks=list(pvals); adj=holm([pvals[k] for k in ks])
for k,a_ in zip(ks,adj): res[k]['holm_p']=float(a_)
base_bands=bands(S,'p'); 
print('base hit-p by band (S75):',base_bands)
for a in res:
    r=res[a]; print(a,'n',r['n'],'dLL %.5f [%.5f,%.5f] holm_p %.3f'%(r['dLL'],r['lo'],r['hi'],r['holm_p']),'dBr %.5f [%.5f,%.5f]'%(r['dBrier'],r['dBr_lo'],r['dBr_hi']),'base gap %.2fpp arm gap %.2fpp'%(r['hit_gap_base_pp'],r['hit_gap_arm_pp']))
    for k,v in r['by_fam_side'].items(): print('    ',k,v)
# survivors for each arm under floor .75 re-gate (arm p<.75 dropped)
for a,col in [('a','pa'),('b','pb'),('c','pc'),('f','pf')]:
    s_=S.dropna(subset=[col]); keep=s_[s_[col]>=.75]; drop=s_[s_[col]<.75]
    print(a,'regate: dropped',len(drop),'(%.1f%%) drop hit %.4f keep hit %.4f base hit %.4f; misses removed %.1f%% hits removed %.1f%%'%(100*len(drop)/len(s_),drop.y.mean() if len(drop) else float('nan'),keep.y.mean(),s_.y.mean(),100*(1-drop.y).sum()/(1-s_.y).sum(),100*drop.y.sum()/s_.y.sum()))
    res[a]['regate']=dict(dropped=len(drop),drop_hit=float(drop.y.mean()) if len(drop) else None,keep_hit=float(keep.y.mean()),base_hit=float(s_.y.mean()),miss_removed=float((1-drop.y).sum()/(1-s_.y).sum()),hit_removed=float(drop.y.sum()/s_.y.sum()))
out.update(dict(mode=MODE,fits=fits,mfit=mfit,dfit=dfit,wfit=wfit,test=res,base_bands=base_bands))
json.dump(out,open(f'results_L1_{MODE}.json','w'),indent=1,default=float)
