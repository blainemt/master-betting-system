import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit, ndtr, ndtri, logsumexp
from scipy.optimize import minimize
from numpy.polynomial.hermite_e import hermegauss

OUT=Path('research/quant_models_2026-11-30/results')
def save(name, obj):
    (OUT / (name+'.json')).write_text(json.dumps(obj, indent=2, allow_nan=False, default=lambda x: x.item() if isinstance(x,np.generic) else str(x))+'\n')
def read():
    d=pd.read_parquet('research/mass_search/data/k_legs.parquet', filters=[('day','>=','2026-11-06'),('day','<=','2026-11-27')])
    d=d[(d.y.isin([0,1])) & d.ask.gt(0) & d.ask.le(.90) & d.model_p.notna() & d.tts_h.gt(0)].copy()
    d['prop']=d.family.str.startswith('player_')
    d['cell']=d.league+'|'+np.where(d.prop,'prop','game')
    d['m']=np.where(d.model_p.lt(.95),d.model_p,d.ask)
    w=np.where(d.prop & d.league.eq('nba'),.13,np.where(d.prop & d.league.eq('nhl'),.35,0))
    d['prod']=d.ask+w*(d.m-d.ask)
    return d

def losses(p,y):
    p=np.clip(np.asarray(p),1e-12,1-1e-12)
    return np.column_stack((-(y*np.log(p)+(1-y)*np.log1p(-p)),(y-p)**2))
def bootstrap(df, vals, seed):
    # Fixed resamples shared across comparisons; cluster totals preserve row weighting.
    sums=pd.DataFrame(vals).groupby(df.game.to_numpy(), sort=True).sum().to_numpy()
    counts=df.groupby('game',sort=True).size().to_numpy()
    rng=np.random.default_rng(seed); ids=rng.integers(len(counts),size=(2000,len(counts)))
    avg=sums.sum(axis=0)/counts.sum()
    samples=sums[ids].sum(axis=1)/counts[ids].sum(axis=1)[:,None]
    ci=np.quantile(samples,[.025,.975],axis=0)
    return [{'mean':float(a),'ci95':[float(b),float(c)]} for a,b,c in zip(avg,*ci)]
def metrics(d,p,seed):
    y=d.y.to_numpy(); L=losses(p,y); vals=np.column_stack([L-losses(d.ask,y),L-losses(d['prod'],y)])
    z=bootstrap(d,vals,seed)
    return dict(zip(['logloss_vs_ask','brier_vs_ask','logloss_vs_rprod','brier_vs_rprod'],z))
def passgate(m): return all(x['ci95'][1]<0 for x in m.values())
def bands(d, seed):
    out={}
    cuts={'0.05-0.50':d.ask.ge(.05)&d.ask.lt(.50),'0.50-0.70':d.ask.ge(.50)&d.ask.lt(.70),'0.70-0.80':d.ask.ge(.70)&d.ask.lt(.80),'0.80-0.90 inclusive':d.ask.ge(.80)&d.ask.le(.90),'overall':d.ask.notna()}
    cuts.update({str(k):d.cell.eq(k) for k in sorted(d.cell.unique())})
    cuts.update({str(lg)+'|'+str(fam):(d.league.eq(lg)&d.family.eq(fam)) for lg,fam in sorted(set(zip(d.league,d.family)))})
    for k,mask in cuts.items():
        x=d[mask]
        if len(x):
            v=(x.y-x.ask).to_numpy()*100; fee=v-7*(x.ask*(1-x.ask)).to_numpy()
            z=bootstrap(x,np.column_stack([v,fee]),seed)
            out[k]={'n':len(x),'hit_minus_ask_pp':z[0], 'fee_adjusted_pp':z[1]}
    return out

def shrink_ensemble(d):
    tr=d[d.day.le('2026-11-21')]; ev=d[d.day.ge('2026-11-22')]
    grid=np.arange(101)/100
    def select(x,kind):
        y=x.y.to_numpy(); a=x.ask.to_numpy(); m=x.m.to_numpy()
        ps=(a[:,None]+(m-a)[:,None]*grid) if kind=='linear' else expit(logit(a)[:,None]+(logit(np.clip(m,1e-6,1-1e-6))-logit(a))[:,None]*(1-grid))
        ls=-(y[:,None]*np.log(np.clip(ps,1e-12,1))+(1-y[:,None])*np.log(np.clip(1-ps,1e-12,1))).mean(axis=0)
        return float(grid[np.argmin(ls)])
    def fitted(kind,percell):
        global_weight=select(tr,kind); weights={'global':global_weight}
        if percell:
            for c,x in tr.groupby('cell'):
                if len(x)>=200: weights[c]=select(x,kind)
        v=np.array([weights.get(c,global_weight) for c in ev.cell]); a=ev.ask.to_numpy(); m=ev.m.to_numpy()
        p=a+v*(m-a) if kind=='linear' else expit(logit(a)+(1-v)*(logit(np.clip(m,1e-6,1-1e-6))-logit(a)))
        met=metrics(ev,p,20261133)
        return {'weights':weights,'metrics':met,'status':'survived' if passgate(met) else 'failed','n_ask':len(ev)}
    out={'n_train':len(tr),'n_eval':len(ev),'eval_games':ev.game.nunique(),'ask_prior':'timed ask, not classically de-vigged','S_beta':{'status':'blocked-no-data','reason':'No authenticated model pseudo-count n_m joined; ratio alone duplicates S1.'},'bands':bands(ev,20261133)}
    for name,kind,pc in [('S1','linear',False),('S2','linear',True),('S3','logit',False),('S4','logit',True)]: out[name]=fitted(kind,pc)
    out['baselines']={k:{'logloss':float(losses(ev[k],ev.y.to_numpy())[:,0].mean()),'brier':float(losses(ev[k],ev.y.to_numpy())[:,1].mean())} for k in ['ask','prod','m','model_p']}
    save('shrinkage',out)
    arr=tr[['m','ask','prod']].to_numpy(); y=tr.y.to_numpy(); best=None
    for i in range(21):
        for j in range(21-i):
            w=np.array([i,j,20-i-j])/20
            loss=losses(arr@w,y)[:,0].mean()
            if best is None or loss<best[0]: best=(loss,w)
    p=ev[['m','ask','prod']].to_numpy()@best[1]; met=metrics(ev,p,20261136)
    X=np.column_stack([np.ones(len(tr)),logit(np.clip(tr.m,1e-6,1-1e-6)),logit(tr.ask)])
    def objective(b):
        z=X@b; return float(np.mean(np.logaddexp(0,z)-y*z))
    fit=minimize(objective,[0,0,1],jac=lambda b:X.T@(expit(X@b)-y)/len(y),method='BFGS', options={'gtol':1e-10,'maxiter':1000})
    Xe=np.column_stack([np.ones(len(ev)),logit(np.clip(ev.m,1e-6,1-1e-6)),logit(ev.ask)]); p2=expit(Xe@fit.x)
    corr=float(np.corrcoef(X[:,1],X[:,2])[0,1]); met2=metrics(ev,p2,20261136)
    save('ensemble',{'n_train':len(tr),'n_eval':len(ev),'bands':bands(ev,20261136),'E1':{'weights_model_ask_rprod':best[1].tolist(),'metrics':met,'status':'survived' if passgate(met) else 'failed','n_ask':len(ev)},'E2':{'coefficients':fit.x.tolist(),'optimizer_success':bool(fit.success),'optimizer_message':str(fit.message),'train_logit_correlation':corr,'unstable':abs(corr)>.995,'metrics':met2,'status':'non-evidence','reason':'overlaps shrinkage; no independent survivor','n_ask':len(ev)}})

def dedup(d,target,yes=False):
    x=d[d.prop & d.player.notna()].copy()
    # k_legs player is often blank; ticker's third segment is the player-series identifier.
    x['person']=x.ticker.str.split('-').str[2].fillna('')
    x=x[x.person.ne('')]
    if yes: x=x[(x.league=='nba') & (x.side=='yes') & x.ask.ge(.70) & x.ask.lt(.85)]
    else: x=x[x.ask.ge(.60)]
    x['distance']=(x.ask-target).abs()
    x=x.sort_values(['distance','ticker','side'],kind='stable').drop_duplicates(['game','person','family'])
    return x.sort_values(['game','person','family','ticker','side']).reset_index(drop=True)
def dispersion(x,group,seed):
    a=x.ask.to_numpy(); y=x.y.to_numpy(); p=np.clip(a+y.mean()-a.mean(),.01,.99)
    _,g=np.unique(group,return_inverse=True); ng=g.max()+1
    eg=np.bincount(g,weights=1-p,minlength=ng); vg=np.bincount(g,weights=p*(1-p),minlength=ng); den=vg.sum()
    obs=float(((np.bincount(g,weights=1-y,minlength=ng)-eg)**2).sum()/den)
    rng=np.random.default_rng(seed); sims=[]
    for _ in range(2000):
        miss=rng.random(len(p))>=p
        sims.append(float(((np.bincount(g,weights=miss,minlength=ng)-eg)**2).sum()/den))
    return {'n_legs':len(x),'n_groups':ng,'D':obs,'null_5_95':np.quantile(sims,[.05,.95]).tolist(),'p_ge':float(np.mean(np.array(sims)>=obs)),'mean_ask':float(a.mean()),'mean_hit':float(y.mean()),'seed':seed,'B':2000}

def joint(d):
    ds=dedup(d,.775,True); dispersion_out={}
    for name,sel in [('train',ds.day.le('2026-11-21')),('eval',ds.day.ge('2026-11-22')),('pooled',ds.day.notna())]:
        x=ds[sel]; dispersion_out[name]={'game':dispersion(x,x.game,20261130),'game_team':dispersion(x,x.game+':'+x.person.str[:3],20261130)}
    gh,gw=hermegauss(60); gw=gw/gw.sum(); loggw=np.log(gw)
    x=dedup(d,.85); tr=x[x.day.le('2026-11-21')]; ev=x[x.day.ge('2026-11-22')]
    groups=[g for _,g in tr.groupby('game') if len(g)>=2]
    rhos=np.arange(241)*.0025
    def fit(gs):
        scores=np.zeros(len(rhos))
        for g in gs:
            q=ndtri(g.ask.to_numpy()); y=g.y.to_numpy(); sign=2*y-1
            for j,r in enumerate(rhos):
                probs=ndtr(sign[:,None]*(q[:,None]-np.sqrt(r)*gh[None,:])/np.sqrt(1-r))
                scores[j]+=logsumexp(loggw+np.log(np.clip(probs,1e-300,1)).sum(axis=0))
        i=int(np.argmax(scores)); return float(rhos[i]),float(scores[i])
    rho, ll=fit(groups); leagues={}
    for league in ['nba','nhl','nfl']:
        gs=[g for g in groups if g.league.iloc[0]==league]
        leagues[league]={'rho':fit(gs)[0] if gs else None,'games':len(gs)}
    rng=np.random.default_rng(20261131); rows=[]
    for game,g in ev.groupby('game',sort=True):
        for k in [2,3,4,5,6,8,10]:
            if len(g)<k: continue
            for _ in range(30):
                ix=rng.choice(len(g),size=k,replace=False); h=g.iloc[ix]
                rows.append((game,k,h.league.iloc[0],h.y.to_numpy(),h.ask.to_numpy(),h['prod'].to_numpy()))
    records=[]
    def calc(q,r):
        if r==0: return float(np.prod(q))
        z=(ndtri(q)[:,None]-np.sqrt(r)*gh[None,:])/np.sqrt(1-r)
        return float(np.dot(gw,np.prod(ndtr(z),axis=0)))
    for game,k,lg,ys,a,p in rows:
        row={'game':game,'k':k,'y':int(np.prod(ys))}
        for label,q in [('ask',a),('rprod',p)]:
            row[label+'_I']=float(np.prod(q)); row[label+'_C1']=calc(q,rho); row[label+'_C2']=calc(q,leagues[lg]['rho'] or 0)
            if k==2:
                v=q[0]*q[1]+rho*np.sqrt(q[0]*(1-q[0])*q[1]*(1-q[1])); row[label+'_P']=float(np.clip(v,max(0,q.sum()-1),min(q)))
        records.append(row)
    b=pd.DataFrame(records)
    def score(t,label,model):
        y=t.y.to_numpy(); p=t[label+'_'+model].to_numpy(); base=t[label+'_I'].to_numpy(); dif=losses(base,y)-losses(p,y)
        z=bootstrap(t,dif,20261132)
        # Calibration logistic MLE; failures are recorded rather than invented.
        zz=logit(np.clip(p,1e-12,1-1e-12)); X=np.column_stack([np.ones(len(t)),zz])
        opt=minimize(lambda v:float(np.mean(np.logaddexp(0,X@v)-y*(X@v))),[0,1],jac=lambda v:X.T@(expit(X@v)-y)/len(y),method='BFGS')
        return {'n':len(t),'n_games':int(t.game.nunique()),'logloss_I_minus_candidate':z[0],'brier_I_minus_candidate':z[1],'mean_predicted':float(p.mean()),'observed':float(y.mean()),'calibration_logistic':{'intercept':float(opt.x[0]),'slope':float(opt.x[1]),'converged':bool(opt.success)}}
    result={'sample_definition':'NBA YES ask [0.70,0.85), binary outcomes, ticker segment 3 player identity, one closest to .775 per game/player/family; ticker lexical tie-break; team first three characters of player ticker','barred_nov_28_29_excluded':True,'dispersion':dispersion_out,'fit_sample':'priced props ask >= .60; one rung nearest .85 per game/player/family; favored priced side aligned to y; ties ticker then side','train_legs':len(tr),'train_games':tr.game.nunique(),'eval_legs':len(ev),'eval_games':ev.game.nunique(),'rho_C1':rho,'train_log_likelihood_C1':ll,'rho_C2':leagues,'n_ask':len(ev),'metrics':{},'tickets':{'status':'not_scored','reason':'See kelly.json for legal ticket data audit.'}}
    for label in ['ask','rprod']:
        result['metrics'][label]={}
        for model in ['I','C1','C2','P']:
            result['metrics'][label][model]={}
            for name,t in [('pooled',b)]+[(str(k),b[b.k==k]) for k in [2,3,4,5,6,8,10]]:
                if model=='P' and name!='2': continue
                if len(t): result['metrics'][label][model][name]=score(t,label,model)
    for model,rr in [('C1',[rho]),('C2',[v['rho'] for v in leagues.values() if v['rho'] is not None])]:
        z=result['metrics']['ask'][model]['pooled']; passed=all(z[k]['ci95'][0]>0 for k in ['logloss_I_minus_candidate','brier_I_minus_candidate']) and all(0<r<.6 for r in rr)
        result[model+'_status']='survived' if passed else 'failed'
    save('joint_copula',result)

if __name__=='__main__':
    d=read(); print('legal',len(d),'train',sum(d.day.le('2026-11-21')),'eval',sum(d.day.ge('2026-11-22')),flush=True)
    joint(d); print('joint complete',flush=True)
    shrink_ensemble(d); print('shrinkage and ensemble complete',flush=True)
