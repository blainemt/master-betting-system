#!/usr/bin/env python3
"""Exp 122; paper only. Spec is written to output before loading outcomes."""
import os,json,sys,importlib.util
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'exp122_scout142_results.json'; B=2000
spec={'experiment':'Exp 122 / scout-2026-12-02-142','status':'preregistered before computation','paper_only':True,'seed':122,'B':B,'split':'first 60% of non-barred graded dates train; remaining later dates test; Nov 28-29 separately, never train or primary test','calibrated_pool':'test predictions from train-only isotonic, descriptive; not assumed perfectly calibrated','bias':'2000 independent row resamples without replacement from calibrated test pool; ECE 10 equal width and equal count; ICI is a 20-grid Gaussian kernel smoother bandwidth 0.10; full-pool metric is empirical reference','correction':'reconstruction, not published Global Inversion: invert quadrature approximation sqrt(max(raw² - E_null(metric²),0)) using Bernoulli(p) simulations on same p; comparator max(raw - E_null(metric),0). Both are heuristics, not validated estimators.','bootstrap':'2000 game-cluster resamples, percentile 95%; fixed fitted calibrators','murphy':'10 equal-width forecast bins; reliability=sum n_b/n*(pbar_b-ybar_b)^2; resolution=sum n_b/n*(ybar_b-ybar)^2; coarsened decomposition, not exact for continuous forecasts','logloss_clip':'[0.001,0.999] for all methods','kill_rule':'KILL iff for every n>=60 raw-minus-corrected ECE 95% resampling interval includes zero AND interpolated isotonic minus beta holdout log-loss 95% game-bootstrap CI lower bound > 0; otherwise INCONCLUSIVE unless evidence clearly supports lead. Interpret CI excludes zero with direction required to establish does not beat beta.','limits':'No 2021-25 frozen historical leg forecasts established; same-season chronological split is substitute, not the requested prior-seasons training test.'}
OUT.write_text(json.dumps({'preregistration':spec},indent=2))
sp=importlib.util.spec_from_file_location('exp80',H/'exp80_scout113_selection_calib.py'); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
_load_json=m.load_json
def optional_candidates(path):
 if not os.path.exists(path): return {}
 return _load_json(path)
m.load_json=optional_candidates
rows,src=m.load(); rng=np.random.default_rng(122)
rows=[r for r in rows if r['day'] not in ('2026-11-28','2026-11-29')]+[r for r in rows if r['day'] in ('2026-11-28','2026-11-29')]
days=sorted({r['day'] for r in rows if r['day'] not in ('2026-11-28','2026-11-29')}); cut=round(.6*len(days)); td=set(days[:cut]); vd=set(days[cut:])
train=[r for r in rows if r['day'] in td]; test=[r for r in rows if r['day'] in vd]; barred=[r for r in rows if r['day'] in ('2026-11-28','2026-11-29')]
def arr(rs,k):return np.array([r[k] for r in rs])
def info(rs):
 d=sorted({r['day'] for r in rs});return dict(n=len(rs),date_min=d[0] if d else None,date_max=d[-1] if d else None,n_days=len(d),n_games=len({r['game'] for r in rs}),sufficiency='TOO SHORT' if len(d)<14 else 'sufficient by IDEA-56')
def clip(x):return np.clip(x,.001,.999)
def ece(y,p,kind='width'):
 if kind=='width': b=np.minimum((p*10).astype(int),9)
 else:
  order=np.argsort(p,kind='stable'); b=np.empty(len(p),int);b[order]=np.minimum(np.arange(len(p))*10//len(p),9)
 n=np.bincount(b,minlength=10); return np.abs(np.bincount(b,weights=y-p,minlength=10)).sum()/len(p)
def ici(y,p):
 grid=np.linspace(0,1,21); w=np.exp(-.5*((grid[:,None]-p)/.10)**2); w/=np.maximum(w.sum(axis=1,keepdims=True),1e-100); sm=w@(y-p);return np.mean(np.abs(np.interp(p,grid,sm)))
def nullstats(p,kind,n=128):
 yy=rng.binomial(1,p,size=(n,len(p)));return np.array([ici(y,p) if kind=='ici' else ece(y,p,kind) for y in yy])
def corrections(raw,ns):return max(0,raw-np.mean(ns)),np.sqrt(max(0,raw*raw-np.mean(ns*ns)))
def fit(rs):
 p=clip(arr(rs,'p')); y=arr(rs,'y'); lp=logit(p); X=np.column_stack([np.log(p),-np.log1p(-p)])
 def opt(x):
  def f(t):
   z=t[0]+x@t[1:]; return np.mean(np.logaddexp(0,z)-y*z)
  z=minimize(f,np.zeros(x.shape[1]+1),method='BFGS',options={'maxiter':1000}); return z.x
 a=opt(lp[:,None]);b=opt(X); iso=IsotonicRegression(out_of_bounds='clip').fit(p,y)
 def pred(rs):
  p=clip(arr(rs,'p')); xx=np.column_stack([np.log(p),-np.log1p(-p)]); ix=np.searchsorted(iso.X_thresholds_,p,side='right')-1; ix=np.clip(ix,0,len(iso.y_thresholds_)-1)
  return {'identity':p,'platt':clip(expit(a[0]+a[1]*logit(p))),'beta':clip(expit(b[0]+xx@b[1:])), 'isotonic_step':clip(iso.y_thresholds_[ix]),'isotonic_interpolated':clip(iso.predict(p)),'market_devig':clip(arr(rs,'m'))}
 return pred,{'platt':a.tolist(),'beta':b.tolist(),'isotonic_thresholds':len(iso.X_thresholds_)}
predict,params=fit(train)
def scores(y,p):
 b=np.minimum((p*10).astype(int),9); n=np.bincount(b,minlength=10); ps=np.bincount(b,weights=p,minlength=10); ys=np.bincount(b,weights=y,minlength=10); mask=n>0
 rel=np.sum((ps[mask]-ys[mask])**2/n[mask])/len(y);res=np.sum((ys[mask]/n[mask]-y.mean())**2*n[mask])/len(y)
 return dict(log_loss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),brier=float(np.mean((y-p)**2)),reliability=float(rel),resolution=float(res),ece_width=float(ece(y,p)))
def bake(rs):
 if not rs:return None
 y=arr(rs,'y'); preds=predict(rs); games=arr(rs,'game'); groups=[np.flatnonzero(games==g) for g in np.unique(games)]; names=list(preds); loss=np.stack([-y*np.log(preds[k])-(1-y)*np.log1p(-preds[k]) for k in names]); sums=np.stack([loss[:,i].sum(axis=1) for i in groups],axis=1); counts=np.array([len(i) for i in groups]); out={k:scores(y,preds[k]) for k in names}; boot=np.empty((B,len(names)))
 for i in range(B):
  ix=rng.integers(0,len(groups),len(groups)); boot[i]=sums[:,ix].sum(axis=1)/counts[ix].sum()
 for j,k in enumerate(names):
  for base in ('identity','beta'):
   diff=boot[:,j]-boot[:,names.index(base)]; out[k]['ll_minus_'+base]={'point':out[k]['log_loss']-out[base]['log_loss'],'ci95':np.quantile(diff,[.025,.975]).tolist()}
 return out
primary=bake(test); bar=bake(barred)
y=arr(test,'y');p=predict(test)['isotonic_interpolated']; bias={}; full={k:float(ici(y,p) if k=='ici' else ece(y,p,k)) for k in ('width','mass','ici')}
for n in (30,60,120,250):
 vals={k:[] for k in full}; dif={k:[] for k in full}; cor={k:[] for k in full}; sub={k:[] for k in full}
 for rep in range(B):
  ix=rng.choice(len(p),n,replace=False);pp=p[ix];yy=y[ix]
  for k in full:
   raw=ici(yy,pp) if k=='ici' else ece(yy,pp,k); ns=nullstats(pp,k,n=24); s,g=corrections(raw,ns); vals[k].append(raw);dif[k].append(raw-g);cor[k].append(g);sub[k].append(s)
 bias[str(n)]={k:{'full_pool':full[k],'mean_raw':float(np.mean(vals[k])),'raw_95_percentile':np.quantile(vals[k],[.025,.975]).tolist(),'bias_mean':float(np.mean(vals[k])-full[k]),'bias_95_percentile':(np.quantile(vals[k],[.025,.975])-full[k]).tolist(),'mean_reconstructed':float(np.mean(cor[k])),'mean_null_subtraction':float(np.mean(sub[k])),'raw_minus_reconstructed_95_percentile':np.quantile(dif[k],[.025,.975]).tolist()} for k in full}
 print('completed n',n,flush=True)
# Exp83's ECE was descriptive: its explicit verdict was determined by LL, not calibration error.
cond1=all(bias[str(n)][k]['raw_minus_reconstructed_95_percentile'][0]<=0<=bias[str(n)][k]['raw_minus_reconstructed_95_percentile'][1] for n in (60,120,250) for k in ('width','mass'))
ci=primary['isotonic_interpolated']['ll_minus_beta']['ci95']; cond2=ci[0]>0
result={'preregistration':spec,'sources':{'paper_trial':src,'inventory':'Exp80 loader: latest graded file per day with p and ask, joined to candidates; both sides retained; no exhaustive claim of largest on disk','real_legs_graded_bytes':(H/'real_legs_graded.json').stat().st_size,'historical':'No eligible 2021-25 frozen forecast set established; historical season transfer UNSCOREABLE'},'cohorts':{'all':info(rows),'train':info(train),'test':info(test),'barred':info(barred)},'fitted_parameters':params,'bias':bias,'bakeoff_primary':primary,'bakeoff_barred':bar,'flipped_calls':{'eligible_calls_found':0,'assessment':'No ECE/ICI-driven kill/promote/recalibrate verdict found in searched experiment log and model_continuous REPORT/RESULT files. Exp83 ECE was descriptive; its KILL used log-loss, so no correction-driven flip is defined. Exp80 used mean residual and log loss, Exp66 residual and Brier. No fabricated decision thresholds.','exp83':'HOLDS: original log-loss based KILL unaffected by ECE correction; original BLP-minus-LOGIT -0.00011 CI [-0.00035, 0.00013]','other_calls':'No qualifying ECE/ICI-driven verdict identified; exhaustive semantic audit not guaranteed.'},'kill_rule':{'raw_corrected_agree_all_n_ece':cond1,'interpolated_worse_than_beta_ci_excludes_zero':cond2,'interpolated_minus_beta_ci':ci,'outcome':'KILL' if cond1 and cond2 else 'INCONCLUSIVE'},'limitations':['Pool calibrated on earlier slice, but not necessarily calibrated on holdout; full pool metric itself is noisy.','Simulated Bernoulli null assumes independent outcomes; actual samples include correlated legs and mirrored sides.','Correction is an unvalidated reconstruction, not the published Global Inversion algorithm.','A sample-level raw-minus-corrected percentile interval is not an equivalence test.','The strict 2021-25 training to 2026-27 holdout is unscoreable with identified frozen forecasts; same-season results exploratory.','Market comparator uses ask/(yes_ask+no_ask) where available and ask otherwise, per Exp80; not closing price.','Null correction uses 24 Bernoulli simulations per subsample; Monte Carlo noise is material to individual corrected values.','Equal-mass bins split tied forecast values in stable order, so full-pool ECE can depend on tie ordering.']}
OUT.write_text(json.dumps(result,indent=2,allow_nan=False));print('done',flush=True)
