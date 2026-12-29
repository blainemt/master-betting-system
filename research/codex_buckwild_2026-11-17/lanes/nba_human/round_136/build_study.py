from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_135/study.py').read_text().split('d=pd.DataFrame(rows);assert')[0]
def replace(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
replace("'966585868:research/codex_buckwild_2026-11-17/lanes/nba_human/round_135/PREREG.md'", "'cbac1d2b4:research/codex_buckwild_2026-11-17/lanes/nba_human/round_136/PREREG.md'")
replace("return np.mean([v['margin'] for v in h]),b,travel,shift,min(streak,6)","return np.mean([v['margin'] for v in h]),b,travel,shift,min(streak,6),np.mean([abs(v['margin'])<=5 for v in h]),np.mean([v['margin']>=15 for v in h]),np.mean([v['margin']<=-15 for v in h])")
replace("hr=x[1]*x[4],ar=z[1]*z[4]", "hr=x[1]*x[4],ar=z[1]*z[4], hc=x[5],ac=z[5], hwins=x[6],awins=z[6],hloss=x[7],aloss=z[7]")
(p/'study.py').write_text(s+'''\n\nd=pd.DataFrame(rows);assert not d.gid.duplicated().any()
d.to_csv(P/'features.csv.gz',index=False,compression={'method':'gzip','mtime':0})
y=d.homewin.to_numpy();tr=d.season.isin(seasons[:2]).to_numpy();val=d.season.isin(seasons[2:]).to_numpy()
base=['hm','am','hb','ab','hd','ad','hz','az','hs','as_']
def fit(A):
 def obj(b):
  z=A@b;grad=A.T@(expit(z)-y[tr])/len(z);grad[1:]+=.02*b[1:]
  return np.mean(np.logaddexp(0,z)-y[tr]*z)+.01*np.dot(b[1:],b[1:]),grad
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000});err=float(np.max(abs(obj(r.x)[1])));assert err<1e-6
 return r.x,err
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def infer(v,den,group,seed):
 _,inv=np.unique(group,return_inverse=True);s=np.bincount(inv,weights=v);n=np.bincount(inv,weights=den);rng=np.random.default_rng(seed);boot=[];ext=0
 for _ in range(40):
  ix=rng.integers(0,len(s),(250,len(s)));boot.extend((s[ix].sum(axis=1)/n[ix].sum(axis=1)).tolist())
 for _ in range(80):ext+=int((np.abs(rng.choice([-1,1],(250,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return [float(q) for q in np.quantile(boot,[.025,.975])],(ext+1)/20001
archive=R/'lanes/nba_human/round_52/results.json';a=pd.DataFrame(json.loads(archive.read_text())['matched_rows']);a.date=pd.to_datetime(a.date).dt.normalize();keys=['date','home','away'];a=a[~a.duplicated(keys,keep=False)]
masks={s:d.season.eq(s).to_numpy() for s in seasons[2:]};masks['pooled']=val;masks['nov2025']=d.date.between('2025-11-01','2025-11-30').to_numpy()
out={'prereg_commit':'cbac1d2b4','source_sha256':hashes,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'source_counts':dict(counts),'training_games':int(tr.sum()),'tests':{},'economic':{}};ps=[];econ_ps=[]
for i,(name,hcol,acol) in enumerate([('close','hc','ac'),('win15','hwins','awins'),('loss15','hloss','aloss')]):
 d['hinter']=d[hcol]*d.hb;d['ainter']=d[acol]*d.ab
 cols=base+[hcol,acol,'hinter','ainter'];raw=d[cols].to_numpy(float);mu=raw[tr].mean(axis=0);sd=raw[tr].std(axis=0);assert (sd>0).all();X=np.column_stack([np.ones(len(d)),(raw-mu)/sd]);b0,g0=fit(X[tr,:-2]);b1,g1=fit(X[tr]);p0=np.clip(expit(X[:,:-2]@b0),.001,.999);p1=np.clip(expit(X@b1),.001,.999);delta=loss(y,p0)-loss(y,p1);metrics={}
 for label,m in masks.items():
  metrics[label]={'n':int(m.sum()),'dates':int(d.loc[m,'date'].nunique()),'active_games':int(((d.loc[m,'hinter']!=0)|(d.loc[m,'ainter']!=0)).sum()),'hit':float(y[m].mean()),'baseline_mean':float(p0[m].mean()),'challenger_mean':float(p1[m].mean()),'baseline_ll':float(loss(y[m],p0[m]).mean()),'challenger_ll':float(loss(y[m],p1[m]).mean()),'baseline_brier':float(np.mean((y[m]-p0[m])**2)),'challenger_brier':float(np.mean((y[m]-p1[m])**2)),'gain':float(delta[m].mean())}
 gc,gp=infer(delta[val],np.ones(val.sum()),d.loc[val,'gid'].to_numpy(),136000+100*i);dc,dp=infer(delta[val],np.ones(val.sum()),d.loc[val,'date'].astype(str).to_numpy(),136001+100*i)
 eligible=all(metrics[s]['n']>=200 and metrics[s]['dates']>=30 and metrics[s]['active_games']>=20 for s in seasons[2:]);pv=max(gp,dp) if eligible else 1.;ps.append(pv);metrics['pooled'].update(game_ci=gc,date_ci=dc,game_p=gp,date_p=dp,p=pv,eligible=eligible)
 out['tests'][name]={'metrics':metrics,'baseline_coef':b0.tolist(),'challenger_coef':b1.tolist(),'baseline_gradient':g0,'challenger_gradient':g1}
 u=d[d.season.eq('2025-26')].copy();u['p1']=p1[d.season.eq('2025-26')];u=u[~u.duplicated(keys,keep=False)];j=a.merge(u,on=keys,how='inner',validate='one_to_one');j=j[(j.homewin_x.astype(int)==j.homewin_y.astype(int))&(j.homeask>0)&(j.homeask<.99)&(j.awayask>0)&(j.awayask<.99)&(abs(j.hinter-j.ainter)>1e-12)].copy()
 for k,side in enumerate(['higher_interaction','opposite']):
  pick=(j.hinter>j.ainter).to_numpy();pick=pick if k==0 else ~pick;hit=np.where(pick,j.homewin_y,1-j.homewin_y).astype(float);ask=np.where(pick,j.homeask,j.awayask).astype(float);model=np.where(pick,j.p1,1-j.p1).astype(float);cost=ask+.07*ask*(1-ask);q=ask+.01;cost1=q+.07*q*(1-q);profit=hit-cost
  z={'n':len(j),'dates':int(j.date.nunique()),'p_two_sided':1.}
  if len(j):
   z.update(hits=int(hit.sum()),mean_ask=float(ask.mean()),mean_model=float(model.mean()),hit_rate=float(hit.mean()),ask_ll=float(loss(hit,ask).mean()),model_ll=float(loss(hit,model).mean()),ask_brier=float(np.mean((hit-ask)**2)),model_brier=float(np.mean((hit-model)**2)),roi=float(profit.sum()/cost.sum()),roi_plus_1c=float((hit-cost1).sum()/cost1.sum()))
   if len(j)>=2:
    z['roi_ci95_game'],pg=infer(profit,cost,j.gid.astype(str),1361000+100*i+k)
    if j.date.nunique()>=2:
     z['roi_ci95_date'],pd=infer(profit,cost,j.date.astype(str),1362000+100*i+k)
     if len(j)>=30 and j.date.nunique()>=20:z['p_two_sided']=max(pg,pd)
  econ_ps.append(z['p_two_sided']);out['economic'][name+'_'+side]=z
allps=np.array(ps+econ_ps);order=np.argsort(allps);n=len(allps)
def adj(f):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((allps[order]*n*f/np.arange(1,n+1))[::-1])[::-1]);return q.tolist()
out['multiplicity']={'predictive_tests':3,'economic_tests':6,'slots':n,'p':allps.tolist(),'BH':adj(1),'BY':adj(sum(1/i for i in range(1,n+1)))}
for i,name in enumerate(['close','win15','loss15']):
 z=out['tests'][name]['metrics'];z['pooled']['BH']=out['multiplicity']['BH'][i];z['pooled']['BY']=out['multiplicity']['BY'][i];out['tests'][name]['development_pass']=bool(z['pooled']['eligible'] and z['2024-25']['gain']>0 and z['2025-26']['gain']>0 and z['pooled']['game_ci'][0]>0 and z['pooled']['date_ci'][0]>0 and z['pooled']['BY']<.05)
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\\n');print(json.dumps(out,indent=2,allow_nan=False))
''')
