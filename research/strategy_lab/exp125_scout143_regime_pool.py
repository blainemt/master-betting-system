#!/usr/bin/env python3
"""Exp 125, paper-only. Writes preregistration before loading any outcome data."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
import json, gzip, glob, re, importlib.util
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import beta as beta_dist
H=Path(__file__).resolve().parent; ROOT=H.parent.parent; OUT=H/'exp125_scout143_results.json'; SUMMARY=H/'exp125_scout143_SUMMARY.txt'
spec={'experiment':'Exp 125 / scout-2026-12-02-143','paper_only':True,'registered_before_outcome_loading':True,'split':'train 2026-11-06..20; held-out 11-21..27; 11-28..29 barred descriptive only; no true 2021+ OOS','eligibility':'Exp80/122 paper trial grade/candidate join; win/loss; exclude if any available raw model_p or model_p_raw >=0.999, or invalid probability or ask. No imputation of raw saturation. Candidate absent permitted per Exp80, market ask fallback.','regimes':'fixed side ask bands [0,.20), [.20,.50), [.50,.80), [.80,1]; proxy for price level only, NOT actual liquidity; adjacent train bands with <500 rows merged based only on train counts. No volume fabricated.','model':'logit pooled p = a_r + b_r logit(devigged ask) + c_r logit(model); global logistic fit; regime coefficients penalized toward global fit by lambda/2 sum squared parameter differences, with loss averaged per regime. lambda in [0, .001, .01, .1, 1], selected by pooled chronological expanding train CV (first 4 train dates initial, subsequent dates in 3 contiguous blocks); smallest lambda on ties. Refit global separately inside every fold.','comparators':'devigged price = side ask / (yes ask + no ask) if available else side ask; global affine logit pool; Exp83 beta-transformed linear pool fit on train; raw model alone. All probabilities clipped to [0.001,0.999] for scoring.','metrics':'log loss, Brier. Held-out delta LL regime minus price and regime minus global; game-cluster percentile bootstrap B=2000 seed=125, fixed fitted models. Per-regime b,c 95% game-cluster sandwich Wald intervals conditional on fitted global and selected lambda; no multiplicity adjustment; intervals omit global-fit and selection uncertainty.','roi':'hypothetical each eligible quoted side with pooled p - side ask > .03, one $1 stake per side, fractional contracts 1/ask, profit (outcome - ask - .07*ask*(1-ask))/ask, game-cluster percentile bootstrap B=2000 seed 125; quoted ask assumed fully executable, no rounding; ROI=sum P&L / total stakes. Not an order or execution claim.','kill_rule':'KILL if held-out regime-minus-global LL CI upper >= 0 OR every regime c interval includes zero. Otherwise LEAD on proxies only. Actual thin/untraded claim UNSCOREABLE without verified activity.','limits':'Exposed/in-season data already studied; <14-day held-out window; mirrored correlated sides; no genuine prior-season training/current-season final OOS; preregistration is retrospective, not frozen before games.'}
OUT.write_text(json.dumps({'preregistration':spec},indent=2)+'\n')
# Exp 80/122 join adapted to retain un-clipped raw values and metadata.
D=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
def read(p):
 with (gzip.open(p,'rt') if str(p).endswith('.gz') else open(p)) as f:return json.load(f)
rows=[]; sources={}; drops={}
for daydir in sorted(D.iterdir()):
 day=daydir.name
 if not re.fullmatch(r'2026-11-(0[6-9]|[12][0-9])',day):continue
 fs=sorted(daydir.glob('leg_grades_*.json.gz'))
 if not fs:continue
 cp=daydir/'candidates.json.gz'
 if not cp.exists():cp=daydir/'candidates.json'
 cand={(x['ticker'],x['side']):x for x in (read(cp).get('candidates_included',[]) if cp.exists() else [])}
 grades=read(fs[-1]); n=0
 for r in grades:
  if r.get('grade') not in ('win','loss') or r.get('model_p') is None or r.get('ask') is None:continue
  c=cand.get((r['ticker'],r['side']),{}); p=float(r['model_p']); ask=float(r['ask'])
  vals=[p]+[float(o['model_p_raw']) for o in (r,c) if o.get('model_p_raw') is not None]+([float(c['model_p'])] if c.get('model_p') is not None else [])
  if any(not np.isfinite(v) or v>=.999 or v<0 for v in vals):drops[day]=drops.get(day,0)+1;continue
  if not 0<ask<1:continue
  ya,na=c.get('yes_ask'),c.get('no_ask'); paired=ya is not None and na is not None and float(ya)+float(na)>0
  m=ask/(float(ya)+float(na)) if paired else ask
  if not 0<m<=1:continue
  ev=c.get('event_id'); seg=r['ticker'].split('-')[1] if '-' in r['ticker'] else r['ticker']
  rows.append((day,day+'|'+str(ev if ev else seg),int(r['grade']=='win'),p,m,ask,paired));n+=1
 sources[day]={'grades':str(fs[-1].relative_to(ROOT)),'candidates':str(cp.relative_to(ROOT)) if cp.exists() else None,'raw_grades':len(grades),'eligible':n}
def data(rr):
 return {'day':np.array([r[0] for r in rr]),'game':np.array([r[1] for r in rr]),'y':np.array([r[2] for r in rr],float),'p':np.clip([r[3] for r in rr],.001,.999),'m':np.clip([r[4] for r in rr],.001,.999),'ask':np.array([r[5] for r in rr]),'paired':np.array([r[6] for r in rr])}
def info(d):
 ds=np.unique(d['day']);return {'n':len(d['y']),'date_min':str(ds[0]) if len(ds) else None,'date_max':str(ds[-1]) if len(ds) else None,'n_days':len(ds),'n_games':len(np.unique(d['game'])),'IDEA-56':'TOO SHORT' if len(ds)<14 else 'not too short','paired_devig_n':int(d['paired'].sum())}
tr=data([r for r in rows if '2026-11-06'<=r[0]<='2026-11-20']); te=data([r for r in rows if '2026-11-21'<=r[0]<='2026-11-27']); bar=data([r for r in rows if r[0] in ('2026-11-28','2026-11-29')]); all_data=data(rows)
bounds=[0,.2,.5,.8,1.00001]
while len(bounds)>2:
 counts=np.histogram(tr['ask'],bins=bounds)[0]; ix=np.where(counts<500)[0]
 if not len(ix):break
 i=int(ix[0]); del bounds[1 if i==0 else i]
R=len(bounds)-1
def rg(d):return np.clip(np.searchsorted(bounds,d['ask'],side='right')-1,0,R-1)
def X(d):return np.column_stack((np.ones(len(d['y'])),logit(d['m']),logit(d['p'])))
def fit(x,y,center=None,lam=0,weights=None):
 w=np.ones(len(y)) if weights is None else weights; w=w/w.sum(); center=np.zeros(3) if center is None else center
 def fg(t):
  z=x@t; p=expit(z);return np.sum(w*(np.logaddexp(0,z)-y*z))+.5*lam*np.sum((t-center)**2),x.T@(w*(p-y))+lam*(t-center)
 fit0=minimize(fg,center if lam else np.array([0.,1.,0.]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':200})
 if not fit0.success and np.linalg.norm(fit0.jac)>1e-5:raise RuntimeError('fit failed '+str(fit0.message))
 return fit0.x
def fitall(d,lam):
 x=X(d); y=d['y']; r=rg(d); g=fit(x,y); coeff=np.array([fit(x[r==i],y[r==i],g,lam) for i in range(R)]);return g,coeff
def loss(y,q):
 q=np.clip(q,.001,.999);return -y*np.log(q)-(1-y)*np.log1p(-q)
def pred(d,g,c):return np.clip(expit(np.sum(X(d)*c[rg(d)],axis=1)),.001,.999)
dates=np.unique(tr['day']); blocks=np.array_split(dates[4:],3); candidates=[0,.001,.01,.1,1.]; cvs=[]
for lam in candidates:
 total=0.; n=0
 for block in blocks:
  if not len(block):continue
  mask=tr['day']<block[0]; val=np.isin(tr['day'],block)
  a={k:v[mask] for k,v in tr.items()}; b={k:v[val] for k,v in tr.items()}
  # Fold bands with no data inherit global; no outcome information from validation enters training.
  x=X(a); r=rg(a); g=fit(x,a['y']); co=np.array([fit(x[r==i],a['y'][r==i],g,lam) if np.any(r==i) else g for i in range(R)])
  total+=loss(b['y'],pred(b,g,co)).sum();n+=len(b['y'])
 cvs.append(float(total/n))
lam=candidates[int(np.argmin(cvs))]; g,coef=fitall(tr,lam)
# Exp83 beta CDF pool, train-only, bounded weights and positive shape parameters.
def bp(t,d):
 w=expit(t[0]);return np.clip(beta_dist.cdf(np.clip(w*d['p']+(1-w)*d['m'],1e-6,1-1e-6),np.exp(t[1]),np.exp(t[2])),.001,.999)
opt=minimize(lambda t:loss(tr['y'],bp(t,tr)).mean(),[0,0,0],method='Nelder-Mead',options={'maxiter':3000,'xatol':1e-7,'fatol':1e-10})
if not opt.success:raise RuntimeError('beta pool failed '+str(opt.message))
# Conditional cluster sandwich, accounting for within-game correlation; penalty held fixed.
x=X(tr); y=tr['y']; rr=rg(tr); intervals=[]
for i in range(R):
 mask=rr==i; xx=x[mask]; yy=y[mask]; games=tr['game'][mask]; z=expit(xx@coef[i]); N=len(yy); uniq,inv=np.unique(games,return_inverse=True)
 bread=(xx.T@((z*(1-z))[:,None]*xx))/N+lam*np.eye(3)
 scores=np.column_stack([np.bincount(inv,weights=xx[:,j]*(yy-z),minlength=len(uniq)) for j in range(3)])/N
 cov=np.linalg.pinv(bread)@(scores.T@scores)@np.linalg.pinv(bread); se=np.sqrt(np.maximum(0,np.diag(cov)))
 intervals.append({'band':f'[{bounds[i]:.2f},{min(bounds[i+1],1):.2f})','n_train':int(mask.sum()),'n_games_train':len(uniq),'a':float(coef[i,0]),'b':float(coef[i,1]),'c':float(coef[i,2]),'b_ci95':(coef[i,1]+np.array([-1,1])*1.96*se[1]).tolist(),'c_ci95':(coef[i,2]+np.array([-1,1])*1.96*se[2]).tolist()})
rng=np.random.default_rng(125)
def evaluate(d):
 if not len(d['y']):return None
 y=d['y']; pp=pred(d,g,coef); qs={'price':d['m'],'global_pool':np.clip(expit(X(d)@g),.001,.999),'regime_pool':pp,'beta_pool':bp(opt.x,d),'model':d['p']}; games,inv=np.unique(d['game'],return_inverse=True); G=len(games)
 weights=rng.multinomial(G,np.full(G,1/G),size=2000); counts=np.bincount(inv,minlength=G); den=weights@counts
 out={'n':len(y),'n_games':G,'methods':{k:{'log_loss':float(loss(y,q).mean()),'brier':float(np.mean((y-q)**2))} for k,q in qs.items()}}
 for base in ('price','global_pool'):
  diff=loss(y,pp)-loss(y,qs[base]); vals=weights@np.bincount(inv,weights=diff,minlength=G)/den
  out['regime_minus_'+base]={'point':float(diff.mean()),'ci95':np.quantile(vals,[.025,.975]).tolist()}
 select=pp-d['ask']>.03; pnl=(y-d['ask']-.07*d['ask']*(1-d['ask']))/d['ask']; nsel=np.bincount(inv,weights=select,minlength=G); sums=np.bincount(inv,weights=pnl*select,minlength=G); bden=weights@nsel; num=weights@sums; good=bden>0
 out['paper_roi']={'selected_sides':int(select.sum()),'games':int(np.unique(d['game'][select]).size),'stake_dollars':int(select.sum()),'pnl_dollars':float(pnl[select].sum()),'roi':float(pnl[select].mean()) if select.any() else None,'ci95':np.quantile(num[good]/bden[good],[.025,.975]).tolist() if good.any() else None,'zero_selection_bootstraps':int((~good).sum()),'ci_interpretation':'UNINFORMATIVE: selected positions are concentrated in fewer than two games' if np.unique(d['game'][select]).size<2 else 'percentile CI conditional on at least one selected position'}
 return out
primary=evaluate(te); barred=evaluate(bar); gain=primary['regime_minus_global_pool']['ci95'][1]<0; allzero=all(v['c_ci95'][0]<=0<=v['c_ci95'][1] for v in intervals); verdict='LEAD_ON_PRICE_PROXIES_ONLY' if gain and not allzero else 'KILL_ON_PROXIES'
result={'preregistration':spec,'sources':sources,'cohorts':{'all':info(all_data),'train':info(tr),'test':info(te),'barred':info(bar)},'saturated_or_invalid_model_exclusions_by_day':drops,'regime_bounds':bounds,'chronological_cv':{'lambda_grid':candidates,'weighted_log_loss':cvs,'lambda_selected':lam,'validation_dates':[list(b) for b in blocks]},'global_coefficients':g.tolist(),'regimes':intervals,'beta_pool_parameters':{'weight_model':float(expit(opt.x[0])),'alpha':float(np.exp(opt.x[1])),'beta':float(np.exp(opt.x[2]))},'held_out':primary,'barred_descriptive':barred,'kill_rule':{'ci_clear_gain_over_global':gain,'c_ci_includes_zero_every_regime':allzero,'outcome':verdict,'actual_liquidity_hypothesis':'UNSCOREABLE: no verified activity tag at snapshot'},'limitations':['Price bands are not measures of liquidity or untraded status.','Conditional coefficient intervals ignore uncertainty of global center and CV selection and are not simultaneous.','Ask and model may be stale; execution, depth and independent decisions are not established.','Retrospective exposed/in-season analysis; no true 2021+ OOS.']}
OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
lines=['Exp 125 / scout-2026-12-02-143 — PAPER ONLY; exposed/in-season, not true 2021+ OOS.', 'Strongest counterargument: ask bands do not identify liquidity; short, previously studied holdout and correlated mirrored legs limit inference.',f'Sources: paper-trial graded legs and same-day candidates; {len(rows)} eligible sides; Exp 80/122 loader join; Exp 83 beta pool.',f'Raw saturation exclusions: {sum(drops.values())}; model_p_raw excluded when present, plus model_p >= .999.', 'No verified snapshot volume/open interest; ask level used as a price proxy, not proof of thin/untraded markets.']
for name,d in [('all',all_data),('train',tr),('test',te),('barred',bar)]:
 s=info(d);lines.append(f"IDEA-56 {name}: date_min={s['date_min']} date_max={s['date_max']} n_days={s['n_days']} n_games={s['n_games']} n={s['n']} {s['IDEA-56']}")
lines.append(f'Ridge lambda {lam}; chronological train CV; coefficient 95% cluster Wald CIs conditional on global fit and lambda.')
for q in intervals:lines.append(f"ask {q['band']} n={q['n_train']}: b={q['b']:.4f} [{q['b_ci95'][0]:.4f},{q['b_ci95'][1]:.4f}]; c={q['c']:.4f} [{q['c_ci95'][0]:.4f},{q['c_ci95'][1]:.4f}]")
lines.append('Held-out Nov 21–27: method | log loss | Brier')
for name,s in primary['methods'].items():lines.append(f"{name}: {s['log_loss']:.6f} | {s['brier']:.6f}")
for base in ('price','global_pool'):
 q=primary['regime_minus_'+base];lines.append(f"Held-out ΔLL regime − {base}: {q['point']:+.6f} [{q['ci95'][0]:+.6f},{q['ci95'][1]:+.6f}]; game bootstrap B=2000.")
q=primary['paper_roi'];lines.append(f"Paper ROI held-out: {q['selected_sides']} $1 side positions, P&L ${q['pnl_dollars']:+.2f}, ROI {q['roi']:+.2%} [{q['ci95'][0]:+.2%},{q['ci95'][1]:+.2%}], game bootstrap; fee and fractional contracts included." if q['roi'] is not None else 'Paper ROI: no qualifying sides; undefined.')
lines.append(f"ROI caveat: {q['games']} selected game(s); {q['zero_selection_bootstraps']}/2000 resamples had no positions. The conditional interval is uninformative if fewer than two games.")
lines.append(f"Kill rule: CI-clear gain over global={gain}; every c CI contains 0={allzero}; {verdict}.")
lines.append('Verdict: actual thin/untraded liquidity claim UNSCOREABLE (high confidence); proxy result '+verdict+' (moderate confidence).')
lines.append('Barred Nov 28–29 results descriptive only in JSON; no selection or training. No trades or live data writes.')
SUMMARY.write_text('\n'.join(lines)+'\n');print('\n'.join(lines),flush=True)
