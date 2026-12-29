"""L2: live tracked panel Dec 3-8 (rung-level, both sides). Params from L1 fit (primary), Dec3-5 fit (secondary), leave-one-day-out (secondary)."""
import json,sys,numpy as np,pandas as pd
from scipy.optimize import minimize_scalar
from lib import *
L1=json.load(open('results_L1_served.json'))
T=pd.read_csv('panel_tracked.csv')
T=T[(T.date>='2026-12-03')&(T.date<='2026-12-08')&T.p_cal.notna()].copy()
# --- Kalshi-implied market lines (from yes mids, last quote >=30m pre tip)
def interp_half(pts):
    pts=sorted(pts); xs=[a for a,b in pts]; ps=[b for a,b in pts]
    for i in range(len(pts)-1):
        if ps[i]>=.5>=ps[i+1] and ps[i]>ps[i+1]: return xs[i]+(ps[i]-.5)/(ps[i]-ps[i+1])*(xs[i+1]-xs[i])
    return None
Y=T[T.side=='yes']
mm_mkt={}
for gid,g in Y.groupby('game'):
    pts=[]
    for r in g[g.fam=='spread'].itertuples():
        if r.mid is None or np.isnan(r.mid): continue
        if r.dirn==1: pts.append((r.strike,r.mid))           # P(M>X)
        else: pts.append((-r.strike,1-r.mid))                 # P(M<-X)=1-P(away wins by >X)
    for r in g[g.fam=='winner'].itertuples():
        if r.mid is None or np.isnan(r.mid): continue
        pts.append((0.0,r.mid if r.dirn==1 else 1-r.mid))
    mm_mkt[gid]=interp_half(pts) if len(pts)>=2 else None
T['mkt_margin_home']=T.game.map(mm_mkt)
print('games with implied margin line',T.drop_duplicates('game').mkt_margin_home.notna().sum(),'of',T.game.nunique())
G=T.drop_duplicates('game')[['game','date','tot','mar','mean_total','sd_total','mean_margin','sd_margin','mkt_total','mkt_margin_home']]
print('implied-vs-model total gap sd',(G.mean_total-G.mkt_total).std(),'margin',(G.mean_margin-G.mkt_margin_home).std())
# line oriented to rung: totals -> mkt_total ; spread/winner -> dirn*mkt_margin_home
T['line']=np.where(T.fam=='total',T.mkt_total,T.dirn*T.mkt_margin_home)
T=T[T.fam!='winner'].copy()   # arms are defined for totals/spreads (ML kept in tracked csv for the record)
T['ties']=(T.fam=='spread')
def pf_(T,w,sd):
    out=np.full(len(T),np.nan)
    for fam in ('total','spread'):
        m=((T.fam==fam)&T.line.notna()).values
        mu=T.line[m].values+w[fam]*(T['mean'][m].values-T.line[m].values)
        py=gtn(mu,sd[fam],T.strike[m].values,fam=='spread'); 
        out[m]=py
    return out   # yes-side p
def arms(T,par):
    """return dict arm-> side p (aligned to T rows)"""
    A={}
    yes=(T.side=='yes').values
    def flip(py): return np.where(yes,py,1-py)
    # a
    pa=np.empty(len(T))
    for fam in ('total','spread'):
        m=(T.fam==fam).values; pa[m]=gtt(T['mean'][m].values,T.sd[m].values,T.strike[m].values,par['a'][fam]['s'],par['a'][fam]['nu'],fam=='spread')
    A['a']=flip(pa)
    # b : miss multiplier on side p_model>=.75
    pm=T.p_model.values; mb=np.where(T.fam=='total',par['b']['total'],par['b']['spread'])
    A['b']=np.where(pm>=.75,1-np.minimum(1,mb*(1-pm)),pm)
    # c : shifts
    sh=np.zeros(len(T)); 
    sh[((T.fam=='total')&(T.side=='yes')).values]=par['c']['o']; sh[((T.fam=='total')&(T.side=='no')).values]=par['c']['u']; sh[((T.fam=='spread')&(T.side=='yes')).values]=par['c']['s']
    pc=np.where((T.fam=='spread').values,gtn(T['mean'].values+sh,T.sd.values,T.strike.values,True),gtn(T['mean'].values+sh,T.sd.values,T.strike.values,False))
    A['c']=np.where(sh!=0,flip(pc),pm)
    A['f']=flip(pf_(T,{k:par['f'][k]['w'] for k in('total','spread')},{k:par['f'][k]['sd'] for k in('total','spread')}))
    return A
par_L1=dict(a=L1['fits'],b=L1['mfit'],c=L1['dfit'],f=L1['wfit'])
def fit_L2(Tf):
    """same procedures as L1, on live panel rows Tf (rung level)"""
    Gf=Tf.drop_duplicates('game')
    par=dict(a={},b={},c={},f={})
    for fam,resc,sdc,mc in [('total','tot','sd_total','mean_total'),('spread','mar','sd_margin','mean_margin')]:
        z=((Gf[resc]-Gf[mc])/Gf[sdc]).values; best=None
        for nu in (4,6,10,20,1000):
            f_=(lambda s: -np.sum(norm.logpdf(z/s)-np.log(s))) if nu>=500 else (lambda s: -np.sum(tdist.logpdf(z/s,nu)-np.log(s)))
            r=minimize_scalar(f_,bounds=(.5,2.5),method='bounded')
            if best is None or -r.fun>best[2]: best=(nu,r.x,-r.fun)
        par['a'][fam]=dict(nu=int(best[0]),s=float(best[1]))
    for fam in ('total','spread'):
        s_=Tf[(Tf.fam==fam)&(Tf.p_model>=.75)]
        r=minimize_scalar(lambda m: ll(s_.y,1-np.minimum(1,m*(1-s_.p_model))).mean(),bounds=(1,6),method='bounded'); par['b'][fam]=float(r.x)
    for nm,mask,idx in [('o',(Tf.fam=='total')&(Tf.side=='yes'),0),('u',(Tf.fam=='total')&(Tf.side=='no'),1),('s',(Tf.fam=='spread')&(Tf.side=='yes'),2)]:
        s_=Tf[mask&(Tf.p_model>=.75)]
        def obj(d):
            p=par_c(s_,d,idx); return ll(s_.y,p).mean()
        r=minimize_scalar(obj,bounds=(-12,12),method='bounded'); par['c'][nm]=float(r.x)
    for fam,resc,mc,lc in [('total','tot','mean_total','mkt_total'),('spread','mar','mean_margin','mkt_margin_home')]:
        g=Gf.dropna(subset=[lc]); best=None
        for w in np.arange(0,1.21,.05):
            mu=g[lc]+w*(g[mc]-g[lc]); s=(g[resc]-mu).std(); Lk=-(norm.logpdf((g[resc]-mu)/s)-np.log(s)).sum()
            if best is None or Lk<best[0]: best=(Lk,w,s)
        par['f'][fam]=dict(w=float(best[1]),sd=float(best[2]))
    return par
def par_c(s_,d,idx):
    sh=np.zeros(len(s_))+d
    py=np.where((s_.fam=='spread').values,gtn(s_['mean'].values+sh,s_.sd.values,s_.strike.values,True),gtn(s_['mean'].values+sh,s_.sd.values,s_.strike.values,False))
    return np.where((s_.side=='yes').values,py,1-py)
def evaluate(T,A,label,base_col='p_cal'):
    S=T[T[base_col]>=.75]; res={}
    for a in ('a','b','c','f'):
        s_=S.copy(); s_['pa_raw']=A['a'].__class__(A[a])[S.index.map(lambda i:T.index.get_loc(i))] if False else pd.Series(A[a],index=T.index).loc[S.index].values
        s_['pfinal']=np.minimum(s_[base_col],s_.pa_raw.fillna(s_[base_col]))
        s_=s_[s_.pa_raw.notna()|(a!='f')]
        s_['dll']=ll(s_.y,s_.pfinal)-ll(s_.y,s_[base_col]); s_['dbr']=br(s_.y,s_.pfinal)-br(s_.y,s_[base_col])
        m,lo,hi,bs=cboot(s_,'dll'); mb,lb,hb,_=cboot(s_,'dbr')
        keep=s_[s_.pfinal>=.75]; drop=s_[s_.pfinal<.75]
        res[a]=dict(n=len(s_),games=int(s_.game.nunique()),dLL=m,lo=lo,hi=hi,dBr=mb,dBr_lo=lb,dBr_hi=hb,base_hit=float(s_.y.mean()),keep_hit=float(keep.y.mean()) if len(keep) else None,
           dropped=len(drop),drop_hit=float(drop.y.mean()) if len(drop) else None,miss_removed=float((1-drop.y).sum()/max((1-s_.y).sum(),1)),hit_removed=float(drop.y.sum()/s_.y.sum()),p=pval(bs),base_LL=float(ll(s_.y,s_[base_col]).mean()))
    return res
TEST=T[T.date>='2026-12-06'].copy()
out={}
print('L2 rows',len(T),'games',T.game.nunique(),'test rows',len(TEST),'test games',TEST.game.nunique())
print('baseline S75 (p_cal>=.75) all days: n',(T.p_cal>=.75).sum(),'hit-p bands:'); out['base_bands_all']=bands(T[T.p_cal>=.75],'p_cal'); [print('  ',b) for b in out['base_bands_all']]
print('baseline by fam/side (p_cal>=.75, Dec3-8):')
for (fam,side),g in T[T.p_cal>=.75].groupby(['fam','side']): print('  ',fam,side,len(g),'games',g.game.nunique(),'hit %.3f p_cal %.3f p_model %.3f gap(cal) %.1fpp'%(g.y.mean(),g.p_cal.mean(),g.p_model.mean(),100*(g.y.mean()-g.p_cal.mean())))
out['by_fam_side']={f'{k[0]}-{k[1]}':dict(n=len(g),hit=float(g.y.mean()),p_cal=float(g.p_cal.mean()),p_model=float(g.p_model.mean())) for k,g in T[T.p_cal>=.75].groupby(['fam','side'])}
# primary: L1 params, Dec 6-8
A=arms(TEST,par_L1); out['primary_L1params_Dec6-8']=evaluate(TEST,A,'L1params')
# raw (no p_cal) version: baseline p_model
TEST2=TEST.copy(); out['raw_L1params_Dec6-8_baseP_model']=evaluate(TEST2,A,'raw',base_col='p_model')
# all days with L1 params
Aall=arms(T,par_L1); out['L1params_Dec3-8']=evaluate(T,Aall,'all')
# secondary: Dec3-5 fit -> Dec 6-8
par35=fit_L2(T[T.date<='2026-12-05']); out['par_Dec3-5']=par35
out['Dec3-5params_Dec6-8']=evaluate(TEST,arms(TEST,par35),'d35')
# LODO
days=sorted(T.date.unique()); parts=[]
Alodo={k:np.full(len(T),np.nan) for k in 'abcf'}; lodo_pars={}
for d in days:
    tr=T[T.date!=d]; te=T[T.date==d]; p_=fit_L2(tr); lodo_pars[d]=p_; Ad=arms(te,p_)
    for k in 'abcf': Alodo[k][np.where((T.date==d).values)[0]]=Ad[k]
out['lodo_pars']=lodo_pars
out['LODO_Dec3-8']=evaluate(T,Alodo,'lodo')
for k in ('primary_L1params_Dec6-8','raw_L1params_Dec6-8_baseP_model','L1params_Dec3-8','Dec3-5params_Dec6-8','LODO_Dec3-8'):
    print('==',k)
    for a,r in out[k].items(): print('  ',a,'n',r['n'],'games',r['games'],'dLL %.5f [%.5f,%.5f]'%(r['dLL'],r['lo'],r['hi']),'base hit %.3f keep %s dropped %d (drop hit %s) miss_rm %.1f%% hit_rm %.1f%%'%(r['base_hit'],('%.3f'%r['keep_hit']) if r['keep_hit'] else None,r['dropped'],('%.3f'%r['drop_hit']) if r['drop_hit'] is not None else None,100*r['miss_removed'],100*r['hit_removed']))
print('par Dec3-5',json.dumps(par35)); print('par L1',json.dumps(par_L1))
json.dump(out,open('results_L2.json','w'),indent=1,default=float)
T.to_csv('panel_L2.csv',index=False)
