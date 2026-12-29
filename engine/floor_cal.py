"""Floor-only calibration. Shape selection and floor eligibility are independent OOS decisions."""
import json, math, os
from models.harness import nb_sf
PATH = os.path.join(os.path.dirname(__file__), '../data/iteration/floor_cal_v1.json')
GRID = (1, 2, 3, 4, 6, 8, 12, 20, 40, 100, 1000)
def load():
    try:
        with open(PATH) as f: return json.load(f)['markets']
    except (OSError, KeyError): return {}
def probability(league, stat, k, mu, params=None, raw=False):
    v = (load() if params is None else params).get(f'{league}:{stat}', {})
    if k not in v.get('floors', []) or v.get('r') is None: return None
    p = nb_sf(k-.5, max(mu,.05), v['r'])
    floor=v.get('posthoc',{}).get(str(k),{})
    return correct(p,floor) if not raw and floor.get('posthoc_live') else p
def fit_r(rows):
    def loss(r):
        return sum(-(math.lgamma(y+r)-math.lgamma(r)-math.lgamma(y+1)+r*math.log(r/(r+mu))+y*math.log(mu/(r+mu))) for _,mu,y in rows)
    return min(GRID, key=loss)
def metrics(ps, ys):
    n=len(ys)
    return dict(n=n, log_loss=-sum(math.log(max(1e-12,p if y else 1-p)) for p,y in zip(ps,ys))/n,
                brier=sum((p-y)**2 for p,y in zip(ps,ys))/n,
                buckets=[dict(lo=lo,hi=hi,n=len(ix),model=sum(ps[i] for i in ix)/len(ix),hit=sum(ys[i] for i in ix)/len(ix))
                         for lo,hi in ((.8,.9),(.9,.95),(.95,1.01)) if (ix:=[i for i,p in enumerate(ps) if lo<=p<hi])])
def evaluate(rows, floors, current_r, min_train=500, min_test=100):
    folds=[]; predictions={"v1": [], "candidate": []}
    for month in sorted({d[:7] for d,_,_ in rows}):
        tr=[x for x in rows if x[0][:7]<month]; te=[x for x in rows if x[0][:7]==month]
        if len(tr)<min_train or len(te)<min_test: continue
        r=fit_r(tr)
        for _,mu,y in te:
            for k in floors:
                predictions['v1'].append((k,nb_sf(k-.5,mu,current_r),int(y>=k),month))
                predictions['candidate'].append((k,nb_sf(k-.5,mu,r),int(y>=k),month))
        ys=[int(y>=k) for _,mu,y in te for k in floors]
        old=metrics([nb_sf(k-.5,mu,current_r) for _,mu,y in te for k in floors],ys)
        new=metrics([nb_sf(k-.5,mu,r) for _,mu,y in te for k in floors],ys)
        folds.append(dict(month=month,train_n=len(tr),test_games=len(te),r=r,v1=old,candidate=new))
    chosen=choose_shape(folds)
    eligibility={str(k): calibration([x for x in predictions[chosen] if x[0]==k]) for k in floors}
    posthoc={str(k): evaluate_posthoc([x for x in predictions[chosen] if x[0]==k]) for k in floors}
    for k in floors:
        if posthoc[str(k)]['posthoc_live']: eligibility[str(k)]=posthoc[str(k)]['after_calibration']
    return dict(posthoc=posthoc, live=any(x['eligible'] for x in eligibility.values()), chosen_shape=chosen,
                r=(fit_r(rows) if rows else None) if chosen=='candidate' else current_r,
                refit_r=fit_r(rows) if rows else None, v1_r=current_r, floors=floors,
                eligibility=eligibility,oos=folds,reason='Refit requires lower pooled log loss, majority fold wins including latest; eligibility uses chosen-shape pooled >=.90 contracts')

def choose_shape(folds):
    if not folds: return 'v1'
    wins=[f['candidate']['log_loss']<f['v1']['log_loss'] for f in folds]
    pooled=lambda shape: sum(f[shape]['log_loss']*f[shape]['n'] for f in folds)/sum(f[shape]['n'] for f in folds)
    return 'candidate' if wins[-1] and sum(wins)>len(wins)/2 and pooled('candidate')<pooled('v1') else 'v1'

def calibration(rows):
    selected=[(x[1],x[2]) for x in rows if x[1]>=.90]; n=len(selected)
    mean=sum(p for p,y in selected)/n if n else None
    hit=sum(y for p,y in selected)/n if n else None
    z=1.959963984540054
    lb=(hit+z*z/(2*n)-z*math.sqrt(hit*(1-hit)/n+z*z/(4*n*n)))/(1+z*z/n) if n else None
    return dict(n=n,mean_model=mean,hit=hit,wilson_lb=lb,eligible=bool(n>=200 and hit>=mean-.02))

def stack_eligible(league,stat,k,params=None):
    if league=='nhl' and stat=='points': return False
    v=(load() if params is None else params).get(f'{league}:{stat}',{})
    return v.get('eligibility',{}).get(str(k),{}).get('eligible',False)


def correct(p, params):
    p=min(1-1e-9,max(1e-9,p))
    z=params.get('slope',1)*math.log(p/(1-p))+params.get('intercept',0)
    return 1/(1+math.exp(-max(-35,min(35,z))))

def fit_posthoc(rows, ridge=10.):
    """Monotone Platt; summed likelihood with fixed ridge toward identity."""
    import numpy as np
    from scipy.optimize import minimize
    x=np.array([math.log(min(1-1e-9,max(1e-9,r[1]))/(1-min(1-1e-9,max(1e-9,r[1])))) for r in rows])
    y=np.array([r[2] for r in rows])
    def objective(w):
        z=w[0]*x+w[1]
        return float(np.logaddexp(0,z).sum()-y@z+ridge*((w[0]-1)**2+w[1]**2)/2)
    fit=minimize(objective,[1.,0.],bounds=[(0.01,10),(-10,10)],method='L-BFGS-B')
    if not fit.success: return dict(slope=1.,intercept=0.,ridge=ridge)
    return dict(slope=float(fit.x[0]),intercept=float(fit.x[1]),ridge=ridge)

def evaluate_posthoc(rows, min_train=200):
    folds=[]; before=[]; after=[]
    for month in sorted({r[3] for r in rows}):
        tr=[r for r in rows if r[3]<month]; te=[r for r in rows if r[3]==month]
        if len(tr)<min_train: continue
        params=fit_posthoc(tr)
        raw=[r[1] for r in te]; ps=[correct(p,params) for p in raw]; ys=[r[2] for r in te]
        old=metrics(raw,ys); new=metrics(ps,ys)
        folds.append(dict(month=month,train_n=len(tr),params=params,before=old,after=new,
                          improves=new['log_loss']<old['log_loss'] and new['brier']<old['brier']))
        before.extend((r[0],r[1],r[2]) for r in te)
        after.extend((r[0],p,r[2]) for r,p in zip(te,ps))
    old=metrics([r[1] for r in before],[r[2] for r in before]) if before else None
    new=metrics([r[1] for r in after],[r[2] for r in after]) if after else None
    cal=calibration(after)
    live=bool(len(folds)>=2 and folds[-1]['improves'] and sum(f['improves'] for f in folds)>len(folds)/2
              and new['log_loss']<old['log_loss'] and new['brier']<old['brier'] and cal['eligible'])
    return dict(**(fit_posthoc(rows) if rows else dict(slope=1.,intercept=0.)),posthoc_live=live,
                before=old,after=new,before_calibration=calibration(before),after_calibration=cal,oos=folds,
                reason='Both pooled losses improve; majority joint fold wins including latest; >=.90 bucket n>=200 and hit>=mean-.02; minimum two correction folds')
